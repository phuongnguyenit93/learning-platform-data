# Tạo dữ liệu giả lập có lỗi nhưng không làm lộ dữ liệu nhạy cảm

## 1. Bài toán: kiểm thử chất lượng dữ liệu mà không mượn dữ liệu thật

Một nhóm xây pipeline **DATA_QUALITY** cần kiểm thử các quy tắc: khóa đơn hàng không trùng, khách hàng tồn tại, email đúng định dạng, số lượng và giá hợp lệ, tổng tiền nhất quán, sự kiện không đến quá muộn. Thử ngay trên dữ liệu sản xuất nghe có vẻ thuận tiện vì “giống thực tế”, nhưng việc sao chép một phần cơ sở dữ liệu sang môi trường phát triển có thể làm lộ **tên, email, địa chỉ, số điện thoại, số tài khoản, hành vi giao dịch hoặc dữ liệu nghiệp vụ bí mật**. Chỉ đổi tên vài cột hoặc băm một định danh không làm bộ dữ liệu tự động an toàn.

Hướng tiếp cận của bài này là **tạo dữ liệu tổng hợp hoàn toàn từ hợp đồng nghiệp vụ**, cài một số lỗi được biết trước, chạy validator trên đó và đối chiếu **actual findings** với một **test oracle** độc lập. Không cần đọc, tải hoặc sao chép bản ghi khách hàng thật.

Ví dụ một testcase:

```json
{
  "caseId": "C08",
  "orderId": "O-SYN-008",
  "customerId": "C-SYN-008",
  "email": "t08@example.invalid",
  "quantity": 0,
  "unitPrice": 5000,
  "declaredTotal": 0,
  "currency": "VND",
  "eventDate": "2026-12-09"
}
```

Giá trị email thuộc miền dành cho ví dụ `example.invalid`; ID có tiền tố `SYN`; số lượng 0 được **cố ý** cài để rule `NON_POSITIVE_QUANTITY` thất bại. Mẫu này có **một nhãn kỳ vọng** và không thuộc về người hay đơn hàng thật. Có thể dùng để kiểm thử một nhánh xử lý lỗi mà không cần lộ PII.

Bài thuộc chương **Kiểm thử chất lượng**, phù hợp mục tiêu module đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng profiling, quy tắc, chỉ số, phát hiện bất thường, xử lý lỗi và giám sát pipeline với SQL/Java. **Đầu vào có vẻ hợp lệ về cú pháp** không có nghĩa đúng nghiệp vụ; ngược lại, một testcase cố ý sai phải được validator phát hiện đúng rule, đúng lý do, đúng phạm vi.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **synthetic-from-scratch**, **masked**, **pseudonymized**, **sampled**, **anonymized** và **differentially private synthetic data**; giải thích rủi ro rò rỉ và liên kết lại.
2. Viết hợp đồng dữ liệu, danh mục rule và **ma trận testcase dương/âm**, bao gồm boundary, missing/null, uniqueness, reference, consistency, timeliness và tình huống nhiều lỗi.
3. Tạo fixture có **ID giả, miền email không nhận thư, ngày quy chiếu cố định và seed có version**, không dựa trên bản ghi nhạy cảm.
4. Xây bộ **16 testcase/11 expected findings**, kiểm chứng bằng SQL PostgreSQL và Java 17 thuần, với expected oracle và lỗi đối chiếu chính xác.
5. Tách **giá trị sai có chủ đích** khỏi **sai sót của generator**, cũng như tách test pass rate khỏi quality rate của production.
6. Thiết kế **privacy gates, CI/CD gates, provenance, deterministic replay, negative testing và hạn chế leak qua log/artifact/test report**.
7. Xử lý đúng các tình huống không thể kết luận, giới hạn synthetic fidelity và khi nào cần kiểm định quyền riêng tư bổ sung.

## 2. “Giả lập” không đồng nghĩa “không thể lộ thông tin”

### 2.1. Các nguồn dữ liệu kiểm thử và mức rủi ro

| Loại dữ liệu | Cách hình thành | Rủi ro cần hiểu |
|---|---|---|
| **Synthetic từ đầu, theo schema/logic giả** | Tự dựng ID, email, quantity, price, event time, quan hệ khóa; không lấy row thật. | Rủi ro thấp hơn về tái tiết lộ row thật nhưng vẫn có thể lộ schema/quy tắc/bí mật nội bộ qua metadata, log hoặc dữ liệu được vô tình chèn vào. |
| **Masked copy** | Copy dữ liệu thật rồi che hoặc thay một số trường. | Có thể giữ quasi-identifiers, cấu trúc hiếm, quan hệ liên bảng và dữ liệu chưa che. |
| **Pseudonymized/tokenized** | Thay định danh bằng mã, vẫn có thể liên kết hoặc đảo qua bảng ánh xạ. | Vẫn có thể là dữ liệu cá nhân; phải bảo vệ secret/map và mục đích xử lý. |
| **Hash identifiers** | Băm email/ID thật. | Với không gian nhỏ hoặc định dạng đoán được có thể brute-force/dictionary; hash không tự là ẩn danh. |
| **Statistical generative synthetic** | Học phân bố/mối tương quan từ dữ liệu thật, rồi phát sinh records. | Có nguy cơ memorization, membership/attribute inference, tái tạo bản ghi hiếm; cần kiểm chứng và governance. |
| **Differentially private synthetic** | Cơ chế huấn luyện/generate có bảo đảm riêng tư được định lượng. | Bảo đảm phụ thuộc threat model, epsilon/delta, composition, implementation và phạm vi tham số; không phải giấy phép bỏ kiểm soát truy cập. |
| **Public/demo fixtures** | Mẫu đã được phép dùng công khai, dữ liệu invented. | Phải kiểm tra license, provenance, không giả định một dataset gắn nhãn “public” là không có PII. |

**Khuyến nghị cho bài học:** dùng **fully invented fixtures from scratch**. Không đọc production, không copy hàng đã “mask”, không trích top customers, không dùng tên người thật hay tạo email tới domain có thể nhận thư. Nếu tổ chức buộc dùng phân bố sản xuất để kiểm thử độ sát thực tế, đó là **quy trình khác** cần phê duyệt, đánh giá nguy cơ rò rỉ, giới hạn nguồn/đặc trưng, kiểm tra privacy và quản trị quyền truy cập.

### 2.2. Nguy cơ rò rỉ không chỉ là email

Những dấu hiệu vẫn có thể nhận dạng hoặc tiết lộ bí mật:

- **Direct identifiers:** email thật, điện thoại, mã định danh, tài khoản ngân hàng, địa chỉ chính xác.
- **Quasi-identifiers:** kết hợp ngày sinh + vùng nhỏ + nghề + timestamp đặc biệt có thể tìm ngược người.
- **Rare outliers:** giao dịch giá trị rất lớn/nhỏ, tổ hợp thuộc tính hiếm, chuỗi thời gian đặc biệt.
- **Relationship graph:** cùng một token giả giữ tương quan với hồ sơ thật qua bảng mapping hoặc các nguồn khác.
- **Operational secrets:** token API, mật khẩu, key material, endpoint nội bộ, tên khách hàng chiến lược trong logs/fixtures.
- **Inference attacks:** dữ liệu được mô hình sinh có thể lộ dấu vết training examples ngay cả khi không copy nguyên dòng.
- **Artifacts ngoài code:** snapshots thử nghiệm, test failures, attachments, debugger dumps, CI logs, screenshots, crash reports và backups.

**Độ giống dữ liệu thật không phải mục tiêu cao nhất** nếu phải đánh đổi bằng rủi ro riêng tư. Chọn realism **đủ để kiểm tra semantics đã nêu**, không cần mô phỏng toàn bộ cuộc sống/người dùng thật.

### 2.3. Nguyên tắc xây fixture an toàn

1. **Nguồn sinh độc lập:** khởi tạo từ schema và quy tắc đã duyệt, không sample records thật.
2. **Dấu hiệu nhận biết:** `SYN` trong ID, `example.invalid` cho email, nguồn `SYNTHETIC_ORDER_API`.
3. **Không có khả năng gửi đi ngoài ý muốn:** disable SMTP/SMS/payment/webhook, route đến sandbox hoặc stub.
4. **Dữ liệu chỉ ở môi trường phù hợp:** namespace/bucket/schema test riêng, TTL và access policy.
5. **Không trộn nhầm vào sản xuất:** `synthetic=true`, fixture dataset ID, source allowlist và sink publication guard.
6. **Không xuất raw quá mức:** CI report ghi case IDs, rule IDs, expected/actual reasons; không dump toàn payload khi lỗi.
7. **Dùng seed cố định chỉ để tái hiện test**, không dùng pseudo-random generator để tạo bí mật.
8. **Review chính output đã sinh:** generator có thể bị sửa hoặc được truyền nhầm đầu vào nhạy cảm.

Một địa chỉ `t01@example.invalid` **không phải email deliverable**, và không cần thử gửi thư để “xác minh”. Với các bài test notification phải dùng **fake transport/inbox** chứ không đổi sang domain thật.

### 2.4. Threat model ngắn trước khi tạo dataset

| Câu hỏi | Câu trả lời trong bài |
|---|---|
| Ai có thể thấy fixture? | Developer, tester và CI trong workspace được cấp quyền. |
| Có input thật không? | **Không**; sinh bằng schema/logic giả được định nghĩa công khai trong bài. |
| Có thể chứa gì nhạy cảm? | Không cố ý có PII; nhưng source code/log/metadata có thể vô tình chứa secrets. |
| Có network side effects không? | **Không**; SQL chỉ trên CTE, Java chỉ tính trong bộ nhớ, không gửi email/payment. |
| Khi nào bị coi là privacy failure? | Xuất hiện dữ liệu ngoài allowlist, dấu hiệu copy real record, raw secret/PII, gọi external sink, hoặc không chứng minh được nguồn. |
| Ai quyết định dùng ngoài môi trường học? | Data/security/privacy owner của tổ chức theo chính sách hiện hành. |

## 3. Thiết kế từ hợp đồng dữ liệu và test oracle

### 3.1. Hợp đồng nghiệp vụ minh họa

Mỗi đơn hàng thuộc nguồn **SYNTHETIC_ORDER_API**, tenant `training`, một phiên bản event `v1`. Trong phạm vi bài:

| Field | Kiểu mong đợi | Quy tắc |
|---|---|---|
| `case_id` | String | Nhận dạng testcase, **không phải business order key**. |
| `order_id` | String | Unique trong batch; có prefix `O-SYN-`. |
| `customer_id` | String không null | Phải hiện diện trong **bảng khách hàng giả** độc lập. |
| `email` | String | Chỉ nhận mẫu email giả `name@example.invalid` để không liên lạc ra ngoài. |
| `quantity` | Integer | `quantity > 0`. |
| `unit_price` | Decimal | `unit_price >= 0`, đơn vị VND theo contract. |
| `declared_total` | Decimal | `quantity × unit_price`, **không tự sửa** khi sai. |
| `currency` | String | `VND` (chỉ theo fixture contract này). |
| `event_date` | Date | `as_of - 7 ngày ≤ event_date ≤ as_of`. |

`as_of = DATE '2026-12-10'` là **ngày quy chiếu cố định của test**, không lấy ngày hệ thống hiện tại. Nếu chạy lại ở năm khác, expectation vẫn giống nhau. Số tiền **đơn vị VND giả**, không phải số liệu doanh thu có thật; không lấy phân bố từ khách hàng hay đối tác.

### 3.2. Rule và dimension

| Rule ID | Dimension | Lỗi cố ý |
|---|---|---|
| `DQ-CUSTOMER-REQUIRED` | Completeness | `MISSING_CUSTOMER_ID` |
| `DQ-EMAIL-SYNTHETIC` | Validity + privacy test guard | `INVALID_SYNTHETIC_EMAIL` |
| `DQ-QUANTITY` | Validity | `NON_POSITIVE_QUANTITY` |
| `DQ-UNIT-PRICE` | Validity | `NEGATIVE_UNIT_PRICE` |
| `DQ-LINE-TOTAL` | Consistency | `TOTAL_MISMATCH` |
| `DQ-CUSTOMER-REF` | Referential consistency | `UNKNOWN_CUSTOMER_ID` |
| `DQ-EVENT-DATE` | Timeliness/validity | `STALE_EVENT` hoặc `FUTURE_EVENT` |
| `DQ-ORDER-UNIQUE` | Uniqueness | `DUPLICATE_ORDER_ID` |
| `DQ-CURRENCY` | Domain validity | `INVALID_CURRENCY` |

**Accuracy** ở production cần đối chiếu nguồn có thẩm quyền (ví dụ bảng giá, ledger, địa chỉ xác thực) và cutoff. Một testcase `TOTAL_MISMATCH` mới chứng minh validator phát hiện **sự không nhất quán số học**; không tự chứng minh mọi giá trị **chính xác** về mặt thực tế. Nếu reference chưa có thì rule phụ thuộc có thể **NOT_EVALUATED**, không mặc định thành FAIL accuracy.

### 3.3. Negative testing không phải phép đo chất lượng thật

Đặt ra số lượng nhất định các cases FAIL khiến test fixture **cố tình chứa nhiều lỗi**. Tỷ lệ FAIL trên fixture **không phải tỷ lệ FAIL của production**, và không dùng để đưa ra quyết định nghiệp vụ.

Mục tiêu của fixture là:

- **Sensitivity của test ở từng rule**: cài lỗi nào, validator phải phát hiện lỗi ấy.
- **Specificity ở các cases sạch**: không báo FAIL khi input hợp lệ theo contract.
- **Độ chính xác của reason/location**: không chỉ phát hiện “có gì đó sai”.
- **Idempotency**: chạy lại/nhận lại fixture không làm nhân logical findings.
- **Privacy safety**: dữ liệu đầu vào/đầu ra không chứa record thật, không thoát sang sink ngoài.

Test oracle phải được định nghĩa **độc lập với kết quả mà validator trả về**. Không lấy bảng actual findings rồi gắn chính nó thành expected; đó là một bài test luôn PASS ngay cả khi rule bị xóa.

## 4. Chiến lược cài lỗi có kiểm soát

### 4.1. Bắt đầu từ positive baseline

Tạo các đơn hàng hợp lệ với:

```text
source=SYNTHETIC_ORDER_API
tenant=training
order_id=O-SYN-001..O-SYN-016
customer_id=C-SYN-001..C-SYN-016
email=t01@example.invalid..t16@example.invalid
currency=VND
quantity >=1
unit_price >=0
declared_total=quantity * unit_price
event_date=2026-12-09
```

Các customer references dùng fixture giả `C-SYN-001..C-SYN-020`. Không kết nối một CRM hay bảng customer production nào. Mọi negative case được tạo bằng **mutation nhỏ có chủ đích**, còn các thuộc tính khác giữ hợp lệ để validator không phát ra lỗi ngoài expectation.

### 4.2. Các lớp lỗi cần có

| Lớp | Mutation | Rủi ro test cần bắt |
|---|---|---|
| Missing/null | `customer_id = NULL` | Không lầm missing thành unknown reference. |
| Invalid format | `email = 'broken-address'` | Không vô tình sử dụng domain thực; kiểm format/allowlist. |
| Lower boundary | `quantity = 0` | Rule positive integer FAIL chính xác. |
| Negative numeric | `unit_price = -5000` | Không biến giá âm thành giá 0. |
| Cross-field mismatch | `declared_total ≠ qty×price` | Không sửa totals trước khi test. |
| Foreign key | `customer_id=C-SYN-999` không có trong ref fixture | Phải phát hiện orphan key. |
| Stale event | `event_date=2026-11-30` | So với fixed as_of, không so `CURRENT_DATE`. |
| Duplicate key | Hai cases có cùng `order_id` | Dedupe/uniqueness theo **business key**, không theo `case_id`. |
| Domain invalid | `currency=USD` | Contract demo chỉ chấp nhận VND. |
| Future event | `event_date=2026-12-12` | Không bỏ qua clock/time domain. |

**Lưu ý:** duplicate key là một **quan hệ giữa hai rows**, không thể bảo đảm mỗi negative row là một lỗi duy nhất nếu vô tình tạo thêm duplicate khác. Khi mutation ảnh hưởng arithmetic, cần duy trì declared total phù hợp nếu mục tiêu là chỉ test `NEGATIVE_UNIT_PRICE`; nếu không sẽ phát sinh thêm `TOTAL_MISMATCH`. Cần xác định **oracle cả ở mức row và tập dữ liệu**.

### 4.3. One-fault-at-a-time và fault interaction

- **One-fault-at-a-time:** một case chỉ bị cài một loại lỗi để khoanh đúng rule và reason; quan trọng cho unit tests.
- **Multi-fault:** một case có nhiều lỗi độc lập để kiểm xem validator không dừng sau lỗi đầu, và document FAIL chỉ đếm **một document** dù nhiều findings.
- **Dependency-blocked:** parent sai schema/field required vắng khiến child rule không thể đánh giá; ghi `NOT_EVALUATED_DUE_TO_PARENT` thay vì bịa thêm lỗi.
- **Metamorphic:** thay đổi không ảnh hưởng business semantics (đảo thứ tự rows, retry cùng event, đổi seed nhưng giữ rule constraints) phải giữ cùng **loại kết luận** sau khi normalize IDs.
- **Boundary pair:** `quantity=0` FAIL và `quantity=1` PASS; `unit_price=-1` FAIL và `0` PASS; event date đúng cutoff PASS, trước cutoff một ngày FAIL.

Nên có cả positive controls với `unit_price=0` và event date đúng boundary: nếu mọi case đều FAIL, một validator “luôn trả lỗi” có thể vượt qua test dương/âm kém thiết kế.

### 4.4. Không dùng production values để tạo tính “thực tế”

Không sao chép danh sách họ tên, postcode hiếm, IP, thiết bị, session trace, API key hoặc chuỗi đặt hàng từ dữ liệu thật. Có thể giả lập:

```text
O-SYN-001, O-SYN-002, O-SYN-DUP-001
C-SYN-001, C-SYN-999
t01@example.invalid
2026-12-09
unit_price = 5000 VND giả lập
```

Nếu cần thử nhiều ngôn ngữ/Unicode, dùng **các chuỗi invented** như `"mẫu-thử-đơn-A"` hoặc những tên field/chuỗi trung tính. Nếu cần case đặc biệt (đầu số, tài khoản, thẻ) phải dùng **test identifiers được nhà cung cấp dành riêng** và giới hạn môi trường; không tự sinh số trông giống thật rồi gửi dịch vụ bên ngoài.

## 5. Golden dataset: 16 trường hợp, 11 findings kỳ vọng

### 5.1. Bảng testcase

Mỗi hàng bên dưới là **một record giả**, không phải một người thật. Email không lỗi đều thuộc `example.invalid`, IDs có tiền tố `SYN`, ngày được cố định. Khách hàng hợp lệ nằm trong tập giả `C-SYN-001` đến `C-SYN-020`. Bản ghi C11 cố ý trỏ tới `C-SYN-999` không có trong tập đó.

| Case | Order ID | Customer ID | Email | Qty | Unit price | Declared total | Currency | Event date |
|---|---|---|---|---:|---:|---:|---|---|
| C01 | O-SYN-001 | C-SYN-001 | t01@example.invalid | 2 | 10.000 | 20.000 | VND | 2026-12-09 |
| C02 | O-SYN-002 | C-SYN-002 | t02@example.invalid | 1 | 15.000 | 15.000 | VND | 2026-12-09 |
| C03 | O-SYN-003 | C-SYN-003 | t03@example.invalid | 3 | 7.000 | 21.000 | VND | 2026-12-09 |
| C04 | O-SYN-004 | C-SYN-004 | t04@example.invalid | 1 | 0 | 0 | VND | 2026-12-09 |
| C05 | O-SYN-005 | C-SYN-005 | t05@example.invalid | 2 | 8.000 | 16.000 | VND | 2026-12-09 |
| C06 | O-SYN-006 | **NULL** | t06@example.invalid | 2 | 5.000 | 10.000 | VND | 2026-12-09 |
| C07 | O-SYN-007 | C-SYN-007 | **broken-address** | 1 | 5.000 | 5.000 | VND | 2026-12-09 |
| C08 | O-SYN-008 | C-SYN-008 | t08@example.invalid | **0** | 5.000 | 0 | VND | 2026-12-09 |
| C09 | O-SYN-009 | C-SYN-009 | t09@example.invalid | 2 | **−5.000** | **−10.000** | VND | 2026-12-09 |
| C10 | O-SYN-010 | C-SYN-010 | t10@example.invalid | 2 | 10.000 | **19.999** | VND | 2026-12-09 |
| C11 | O-SYN-011 | **C-SYN-999** | t11@example.invalid | 1 | 3.000 | 3.000 | VND | 2026-12-09 |
| C12 | O-SYN-012 | C-SYN-012 | t12@example.invalid | 1 | 4.000 | 4.000 | VND | **2026-11-30** |
| C13 | **O-SYN-DUP-001** | C-SYN-013 | t13@example.invalid | 2 | 9.000 | 18.000 | VND | 2026-12-09 |
| C14 | **O-SYN-DUP-001** | C-SYN-014 | t14@example.invalid | 1 | 6.000 | 6.000 | VND | 2026-12-09 |
| C15 | O-SYN-015 | C-SYN-015 | t15@example.invalid | 2 | 4.000 | 8.000 | **USD** | 2026-12-09 |
| C16 | O-SYN-016 | C-SYN-016 | t16@example.invalid | 1 | 1.000 | 1.000 | VND | **2026-12-12** |

**Giải thích chủ đích:**

- C01–C05 là **positive controls**. C04 kiểm tra ranh giới `unit_price=0` phải PASS theo contract.
- C06–C12 mỗi hàng cài một lỗi độc lập. Với C09, declared total được tính **−10.000** đúng phép nhân để không có lỗi total phụ.
- C13 và C14 có **cùng business order ID**, nên uniqueness rule FAIL ở **cả hai hàng**. `case_id` khác nhau để vẫn nhận diện từng testcase.
- C15 có currency ngoài domain fixture; C16 có event date sau ngày quy chiếu. Không gửi các giá trị này tới dịch vụ xử lý tiền/timestamp bên ngoài.

### 5.2. Oracle độc lập theo case

| Case | Kết quả mong đợi | Reason code chính xác |
|---|---|---|
| C01–C05 | PASS | Không có finding. |
| C06 | FAIL | `MISSING_CUSTOMER_ID` |
| C07 | FAIL | `INVALID_SYNTHETIC_EMAIL` |
| C08 | FAIL | `NON_POSITIVE_QUANTITY` |
| C09 | FAIL | `NEGATIVE_UNIT_PRICE` |
| C10 | FAIL | `TOTAL_MISMATCH` |
| C11 | FAIL | `UNKNOWN_CUSTOMER_ID` |
| C12 | FAIL | `STALE_EVENT` |
| C13 | FAIL | `DUPLICATE_ORDER_ID` |
| C14 | FAIL | `DUPLICATE_ORDER_ID` |
| C15 | FAIL | `INVALID_CURRENCY` |
| C16 | FAIL | `FUTURE_EVENT` |

Tổng kỳ vọng:

```text
physical testcase rows       = 16
distinct case IDs            = 16
distinct business order IDs  = 15
PASS testcases               = 5
FAIL testcases               = 11
expected finding occurrences = 11
distinct reason codes        = 10
expected missing findings    = 0
unexpected findings          = 0
```

\[
\mathrm{FixturePositiveCaseShare} = \frac{5}{16} = 31{,}25\%.
\]

\[
\mathrm{FixtureNegativeCaseShare} = \frac{11}{16} = 68{,}75\%.
\]

Hai tỷ lệ này chỉ là **phân bố được thiết kế cho kiểm thử**, không phải data quality KPI của nguồn thực. Nếu dùng chúng để dự đoán tần suất lỗi ngoài production, ta sẽ mắc lỗi **selection bias** do chính mình chủ động tạo 11 lỗi.

### 5.3. Test oracle phải kiểm “đúng lỗi”, không chỉ “có lỗi”

Giả sử C08 cố ý sai quantity, nhưng validator báo `INVALID_CURRENCY`. Bài test không được PASS chỉ vì `C08` có một dòng FAIL. Phải so khớp ít nhất:

```text
(case_id, rule_id, reason_code, expected outcome)
```

Trong bài này, mỗi negative row có đúng một finding kỳ vọng, nên có thể so exact list of reason codes. Trong test có nhiều lỗi/row, cần so **multiset of findings** để không bỏ qua duplicate occurrences hoặc lỗi ngoài dự kiến.

**Lỗi thiếu**: oracle kỳ vọng `TOTAL_MISMATCH` mà actual không có. **Lỗi thừa**: actual sinh thêm `NEGATIVE_UNIT_PRICE` cho một row giá dương. **Lỗi sai loại**: oracle `UNKNOWN_CUSTOMER_ID` nhưng actual `MISSING_CUSTOMER_ID`. Ba nhóm này đều là test failures.

### 5.4. Reference fixture phải độc lập với bảng đang kiểm

Nếu FK rule tạo tập valid customers bằng `SELECT DISTINCT customer_id FROM orders`, C11 sẽ **tự được xem là hợp lệ** vì `C-SYN-999` có ngay trong orders. Đó là một **test oracle sai**. Tập reference customers `C-SYN-001..020` phải được dựng **độc lập** và không tự mở rộng khi input xuất hiện ID mới.

Tương tự, expected order keys hoặc control totals phải đến từ hợp đồng giả lập được xác định trước, không lấy từ output rồi gọi là expected.

## 6. Khung kiểm thử gồm hai cổng: tính đúng và an toàn riêng tư

### 6.1. Đường đi của fixture

```mermaid
flowchart TD
    A["Approved schema + synthetic-only policy"] --> B["Generate positive baselines"]
    B --> C["Inject deliberate defect mutations"]
    A --> D["Independent expected findings oracle"]
    C --> E["Privacy/source preflight"]
    E --> F{"No real data / safe sink?"}
    F -->|"BLOCK"| G["Stop; purge restricted artifacts; incident"]
    F -->|"PASS"| H["Run DATA_QUALITY validator"]
    H --> I["Compare exact actual findings vs oracle"]
    D --> I
    I --> J{"Oracle matched?"}
    J -->|"No"| K["TEST_FAIL + minimal evidence"]
    J -->|"Yes"| L["TEST_PASS"]
    L --> M["Report rule coverage + privacy gate"]
    K --> M
```

**Hai cổng độc lập:**

- **Privacy/source gate:** kiểm tra fixture chỉ lấy từ nguồn được phép, không chứa dữ liệu nhạy cảm, không gọi external sinks. Nếu FAIL, **không** tiếp tục lưu/chia sẻ payload test để debug một cách công khai.
- **DQ behavior gate:** so với oracle, phát hiện đúng lỗi và không phát hiện lỗi giả. Nếu FAIL, pipeline có thể có bug kể cả dữ liệu giả hoàn toàn an toàn.

Một test run chỉ được xem **đạt cả hai yêu cầu** nếu *privacy gate PASS* và *behavior gate PASS*. **Không** bỏ privacy gate chỉ vì các unit tests có kết quả xanh.

### 6.2. Fixture manifest cần giữ gì?

```yaml
fixture_id: SYNTHETIC-QUALITY-011
fixture_version: v1
source_classification: GENERATED_FROM_SCHEMA_ONLY
environment: TEST_ISOLATED
generator_version: synthetic-order-v1
generator_seed: 20261210
rule_set_version: order-quality-v1
as_of_date: '2026-12-10'
expected_input_cases: 16
expected_positive_cases: 5
expected_negative_cases: 11
expected_issue_occurrences: 11
expected_distinct_order_ids: 15
external_network_calls_allowed: false
production_data_sources_allowed: false
```

Đây là **minh họa manifest** để người học hiểu provenance, **không** phải một file cần tạo trong workspace. Production nên còn có artifact digest, generation job ID, policy approver, environment ID, retention, owner và danh sách rule/expected findings cụ thể.

### 6.3. Seed không phải secret và không chứng minh an toàn

Seed cố định giúp phát lại testcase và tái hiện bug:

```text
seed = 20261210
generator_version = synthetic-order-v1
fixture_version = v1
```

Nhưng:

- `Random`/`SplittableRandom` với fixed seed **không** bảo vệ token/mật khẩu và không làm dữ liệu giả “private”.
- Nếu generator dùng dữ liệu thật làm input, fixed seed vẫn có nguy cơ lộ thông tin training.
- Nếu đổi generator version hoặc thứ tự gọi PRNG, cùng seed có thể tạo kết quả khác.
- Cần **oracle/version/digest** của artifact, không dùng seed một mình để làm chứng cứ.

**Tái lập tốt** = cùng code/version, config, seed, timezone, nguồn fixture và expected oracle. **Riêng tư tốt** = không có hoặc không làm rò dữ liệu nhạy cảm theo threat model; đây là hai thuộc tính khác nhau.

### 6.4. Có thể kiểm privacy “100% an toàn” bằng regex không?

Không. Regex/email/secret scanners, allowlist domains và ID prefixes chỉ phát hiện **một số loại rủi ro**, không thể chứng minh tuyệt đối không có tái nhận dạng. Privacy assurance là kết hợp **nguồn sinh**, data flow isolation, code review, quyền truy cập, scanner, DLP, sink controls và kiểm tra khi cần.

Một regex cho 16 chữ số cũng có thể nhầm số tiền/ID giả với số thẻ; ngược lại, một dữ liệu nhạy cảm không khớp regex vẫn có thể lộ. Vì vậy privacy findings cần được **triage** và **không bỏ qua** chỉ vì không thấy mẫu thường gặp.

## 7. PostgreSQL: tạo và đối chiếu 16 trường hợp không cần bảng thật

Đoạn SQL dưới đây **tự chứa**, chỉ dùng `VALUES`, `generate_series` và CTE trên PostgreSQL. Không đọc cơ sở dữ liệu người dùng, không tạo/cập nhật bảng thật và không yêu cầu kết nối một nguồn production nào. Có thể dùng nó làm bài thực hành xác minh oracle ở mục 5.

### 7.1. Tạo fixture, chạy các rule và so với expected

```sql
WITH
settings(as_of, max_age_days) AS (
    VALUES (DATE '2026-12-10', 7::integer)
),
synthetic_customers(customer_id) AS (
    SELECT 'C-SYN-' || lpad(n::text, 3, '0')
    FROM generate_series(1,20) AS g(n)
),
fixtures(
    case_id, order_id, customer_id, email,
    quantity, unit_price, declared_total,
    currency, event_date
) AS (
    VALUES
        ('C01'::text,'O-SYN-001'::text,'C-SYN-001'::text,
         't01@example.invalid'::text,2::integer,10000::numeric,
         20000::numeric,'VND'::text,DATE '2026-12-09'),
        ('C02','O-SYN-002','C-SYN-002',
         't02@example.invalid',1,15000,15000,'VND',
         DATE '2026-12-09'),
        ('C03','O-SYN-003','C-SYN-003',
         't03@example.invalid',3,7000,21000,'VND',
         DATE '2026-12-09'),
        ('C04','O-SYN-004','C-SYN-004',
         't04@example.invalid',1,0,0,'VND',
         DATE '2026-12-09'),
        ('C05','O-SYN-005','C-SYN-005',
         't05@example.invalid',2,8000,16000,'VND',
         DATE '2026-12-09'),
        ('C06','O-SYN-006',NULL::text,
         't06@example.invalid',2,5000,10000,'VND',
         DATE '2026-12-09'),
        ('C07','O-SYN-007','C-SYN-007',
         'broken-address',1,5000,5000,'VND',
         DATE '2026-12-09'),
        ('C08','O-SYN-008','C-SYN-008',
         't08@example.invalid',0,5000,0,'VND',
         DATE '2026-12-09'),
        ('C09','O-SYN-009','C-SYN-009',
         't09@example.invalid',2,-5000,-10000,'VND',
         DATE '2026-12-09'),
        ('C10','O-SYN-010','C-SYN-010',
         't10@example.invalid',2,10000,19999,'VND',
         DATE '2026-12-09'),
        ('C11','O-SYN-011','C-SYN-999',
         't11@example.invalid',1,3000,3000,'VND',
         DATE '2026-12-09'),
        ('C12','O-SYN-012','C-SYN-012',
         't12@example.invalid',1,4000,4000,'VND',
         DATE '2026-11-30'),
        ('C13','O-SYN-DUP-001','C-SYN-013',
         't13@example.invalid',2,9000,18000,'VND',
         DATE '2026-12-09'),
        ('C14','O-SYN-DUP-001','C-SYN-014',
         't14@example.invalid',1,6000,6000,'VND',
         DATE '2026-12-09'),
        ('C15','O-SYN-015','C-SYN-015',
         't15@example.invalid',2,4000,8000,'USD',
         DATE '2026-12-09'),
        ('C16','O-SYN-016','C-SYN-016',
         't16@example.invalid',1,1000,1000,'VND',
         DATE '2026-12-12')
),
order_key_counts AS (
    SELECT order_id, COUNT(*) AS key_count
    FROM fixtures
    WHERE order_id IS NOT NULL
    GROUP BY order_id
),
actual_findings AS (
    SELECT
        f.case_id,'DQ-CUSTOMER-REQUIRED'::text AS rule_id,
        'MISSING_CUSTOMER_ID'::text AS reason_code
    FROM fixtures AS f
    WHERE f.customer_id IS NULL

    UNION ALL
    SELECT f.case_id,'DQ-EMAIL-SYNTHETIC',
           'INVALID_SYNTHETIC_EMAIL'
    FROM fixtures AS f
    WHERE f.email IS NULL
       OR f.email !~ '^[a-z0-9._%+-]+@example[.]invalid$'

    UNION ALL
    SELECT f.case_id,'DQ-QUANTITY','NON_POSITIVE_QUANTITY'
    FROM fixtures AS f
    WHERE f.quantity IS NOT NULL AND f.quantity <= 0

    UNION ALL
    SELECT f.case_id,'DQ-UNIT-PRICE','NEGATIVE_UNIT_PRICE'
    FROM fixtures AS f
    WHERE f.unit_price IS NOT NULL AND f.unit_price < 0

    UNION ALL
    SELECT f.case_id,'DQ-LINE-TOTAL','TOTAL_MISMATCH'
    FROM fixtures AS f
    WHERE f.quantity IS NOT NULL
      AND f.unit_price IS NOT NULL
      AND f.declared_total IS NOT NULL
      AND f.declared_total <> f.quantity * f.unit_price

    UNION ALL
    SELECT f.case_id,'DQ-CUSTOMER-REF','UNKNOWN_CUSTOMER_ID'
    FROM fixtures AS f
    WHERE f.customer_id IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM synthetic_customers AS c
          WHERE c.customer_id = f.customer_id
      )

    UNION ALL
    SELECT f.case_id,'DQ-EVENT-DATE','STALE_EVENT'
    FROM fixtures AS f
    CROSS JOIN settings AS s
    WHERE f.event_date < s.as_of - s.max_age_days

    UNION ALL
    SELECT f.case_id,'DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'
    FROM fixtures AS f
    JOIN order_key_counts AS k
      ON k.order_id = f.order_id
    WHERE k.key_count > 1

    UNION ALL
    SELECT f.case_id,'DQ-CURRENCY','INVALID_CURRENCY'
    FROM fixtures AS f
    WHERE f.currency IS DISTINCT FROM 'VND'

    UNION ALL
    SELECT f.case_id,'DQ-EVENT-DATE','FUTURE_EVENT'
    FROM fixtures AS f
    CROSS JOIN settings AS s
    WHERE f.event_date > s.as_of
),
expected_findings(case_id,rule_id,reason_code) AS (
    VALUES
        ('C06'::text,'DQ-CUSTOMER-REQUIRED'::text,
         'MISSING_CUSTOMER_ID'::text),
        ('C07','DQ-EMAIL-SYNTHETIC','INVALID_SYNTHETIC_EMAIL'),
        ('C08','DQ-QUANTITY','NON_POSITIVE_QUANTITY'),
        ('C09','DQ-UNIT-PRICE','NEGATIVE_UNIT_PRICE'),
        ('C10','DQ-LINE-TOTAL','TOTAL_MISMATCH'),
        ('C11','DQ-CUSTOMER-REF','UNKNOWN_CUSTOMER_ID'),
        ('C12','DQ-EVENT-DATE','STALE_EVENT'),
        ('C13','DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'),
        ('C14','DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'),
        ('C15','DQ-CURRENCY','INVALID_CURRENCY'),
        ('C16','DQ-EVENT-DATE','FUTURE_EVENT')
),
actual_by_case AS (
    SELECT
        case_id,
        COUNT(*) AS actual_issue_n,
        string_agg(
            rule_id || ':' || reason_code, ','
            ORDER BY rule_id,reason_code
        ) AS actual_signature
    FROM actual_findings
    GROUP BY case_id
),
oracle_by_case AS (
    SELECT
        case_id,
        COUNT(*) AS expected_issue_n,
        string_agg(
            rule_id || ':' || reason_code, ','
            ORDER BY rule_id,reason_code
        ) AS expected_signature
    FROM expected_findings
    GROUP BY case_id
),
compared AS (
    SELECT
        f.case_id,f.order_id,
        COALESCE(o.expected_issue_n,0) AS expected_issue_n,
        COALESCE(a.actual_issue_n,0) AS actual_issue_n,
        COALESCE(o.expected_signature,'PASS') AS expected_signature,
        COALESCE(a.actual_signature,'PASS') AS actual_signature,
        CASE WHEN
            COALESCE(a.actual_signature,'PASS') =
            COALESCE(o.expected_signature,'PASS')
        THEN 'MATCH' ELSE 'MISMATCH' END AS oracle_check
    FROM fixtures AS f
    LEFT JOIN actual_by_case AS a ON a.case_id=f.case_id
    LEFT JOIN oracle_by_case AS o ON o.case_id=f.case_id
)
SELECT
    case_id,order_id,
    expected_issue_n,actual_issue_n,
    expected_signature,actual_signature,
    oracle_check,
    COUNT(*) OVER () AS fixture_case_n,
    COUNT(*) FILTER (
        WHERE actual_issue_n=0
    ) OVER () AS actual_pass_case_n,
    COUNT(*) FILTER (
        WHERE actual_issue_n>0
    ) OVER () AS actual_fail_case_n,
    SUM(actual_issue_n) OVER () AS actual_issue_occurrences,
    COUNT(*) FILTER (
        WHERE oracle_check='MISMATCH'
    ) OVER () AS mismatched_case_n
FROM compared
ORDER BY case_id;
```

### 7.2. Kết quả mong đợi

| Case | Expected issues | Actual issues | Oracle check |
|---|---:|---:|---|
| C01 | 0 | 0 | MATCH |
| C02 | 0 | 0 | MATCH |
| C03 | 0 | 0 | MATCH |
| C04 | 0 | 0 | MATCH |
| C05 | 0 | 0 | MATCH |
| C06 | 1 | 1 | MATCH |
| C07 | 1 | 1 | MATCH |
| C08 | 1 | 1 | MATCH |
| C09 | 1 | 1 | MATCH |
| C10 | 1 | 1 | MATCH |
| C11 | 1 | 1 | MATCH |
| C12 | 1 | 1 | MATCH |
| C13 | 1 | 1 | MATCH |
| C14 | 1 | 1 | MATCH |
| C15 | 1 | 1 | MATCH |
| C16 | 1 | 1 | MATCH |

Các cột thống kê được **lặp trên 16 dòng**:

```text
fixture_case_n          = 16
actual_pass_case_n      = 5
actual_fail_case_n      = 11
actual_issue_occurrences= 11
mismatched_case_n       = 0
```

**Không SUM các cột window statistics trên 16 dòng.** Chúng mô tả toàn fixture, không phải số đo riêng từng case. `expected_signature` và `actual_signature` chứa `rule_id:reason_code` để tránh một validator báo sai rule nhưng vẫn có một FAIL được xem là đúng.

### 7.3. Vì sao uniqueness phải dùng toàn dataset?

`C13` và `C14` có cùng `order_id='O-SYN-DUP-001'`. Nếu chạy validator **mỗi row tách biệt** rồi cho từng row kiểm `COUNT(*)=1`, cả hai đều PASS sai. `order_key_counts` phải nhóm **toàn phạm vi khóa được định nghĩa**, trong ví dụ là batch. Production cần scope `source,tenant,order_id` theo hợp đồng; không gộp hai tenants nếu ID chỉ unique trong tenant.

Với hai row cùng key, query trả hai findings `DUPLICATE_ORDER_ID` (mỗi row một). **Một duplicate key group** khác với **hai affected rows** và khác với **một extra row beyond first**. Muốn đo duplicate surplus, phải định nghĩa representative source version/idempotency policy; không tự coi row đến đầu tiên là đúng.

### 7.4. Vì sao C09 không sinh thêm lỗi total?

`quantity=2`, `unit_price=-5000` và `declared_total=-10000`. Mặc dù giá âm **không hợp lệ**, đẳng thức `declared_total=quantity×unit_price` vẫn đúng. Rule `DQ-LINE-TOTAL` kiểm **tính nhất quán số học**, còn `DQ-UNIT-PRICE` kiểm **miền hợp lệ**. Một field có thể FAIL validity nhưng PASS arithmetic consistency; không gộp mọi rule thành một cờ “sai toàn bộ”.

Nếu một rule tính tổng chỉ được **phép** đánh giá khi quantity/price đã PASS, thì tại C09 rule total phải **NOT_EVALUATED_DUE_TO_DEPENDENCY**, không phải PASS. Điều này phụ thuộc **rule applicability contract**; truy vấn mẫu cố ý minh họa kiểm đẳng thức thuần và **không** dùng kết quả đó làm chứng nhận invoice.

### 7.5. Kiểm boundary dates bằng fixed as-of

Với `as_of = 2026-12-10` và `max_age_days=7`, ngày sớm nhất còn đúng SLA trong fixture là **2026-12-03**. Thêm case:

```text
2026-12-03 -> PASS timeliness
2026-12-02 -> STALE_EVENT
2026-12-10 -> PASS (đúng ngày as_of)
2026-12-11 -> FUTURE_EVENT
```

Không dùng `CURRENT_DATE` nếu bài test phải tái lập lâu dài. Không dùng `event_date` thay cho `ingested_at` để đo network/processing latency ngoài thực tế; bài này đang kiểm **miền ngày sự kiện theo cutoff đã định**.

### 7.6. Giới hạn của ví dụ SQL

Truy vấn `VALUES` không thể tự bảo đảm rằng các chương trình ngoài SQL sẽ **không kết nối tới production**. Khi áp vào CI/CD thật, cần:

- Database test account không có quyền SELECT production.
- Dataset/schema test cô lập và source allowlist.
- Không copy data thật vào CTE/temporary tables hoặc test snapshots.
- Không log raw row khi assertion fail; xuất `case_id,rule,reason`.
- Xóa fixture theo TTL và tránh backup/debug dump chứa các đầu vào không được kiểm duyệt.

**Quan trọng:** đoạn SQL trên kiểm tra behavior của bộ rules mẫu. Nó **không chứng minh không có PII** chỉ vì email thuộc `example.invalid`; privacy gate phụ thuộc nguồn sinh và toàn bộ dữ liệu/metadata đã xuất ra.

## 8. Java 17: generator với seed cố định, cài lỗi và xác nhận oracle

Để tách **generator** khỏi **validator**, Java 17 sau dùng `SplittableRandom` để thay đổi số lượng/giá *chỉ trong miền giả lập*, rồi chủ động inject các lỗi theo `case_id`. Không có parser bên ngoài, database, email, HTTP hay network call. `SplittableRandom` được chọn cho test reproducibility, **không phải** để sinh secret/token.

Khác với SQL ở mục 7, các giá trị quantity/price trong **positive baseline của Java** có thể khác giá trị hard-coded của SQL; **cùng oracle về loại lỗi và số lượng findings**, không khẳng định hai bộ raw row giống byte-for-byte. Nếu bài kiểm tra yêu cầu *exact payload parity*, phải cố định cả manifest/bytes cùng một generator, không chỉ dùng cùng rule labels.

### 8.1. Chương trình `SyntheticQualityFixture.java`

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class SyntheticQualityFixture {
    private static final LocalDate AS_OF =
        LocalDate.parse("2026-12-10");
    private static final long SEED = 20261210L;

    public record OrderCase(
        String caseId,
        String orderId,
        String customerId,
        String email,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal declaredTotal,
        String currency,
        LocalDate eventDate
    ) {}

    public record Finding(
        String caseId,
        String ruleId,
        String reasonCode
    ) {}

    private SyntheticQualityFixture() {}

    private static String code(String prefix, int n) {
        return prefix + String.format(Locale.ROOT, "%03d", n);
    }

    private static String caseId(int n) {
        return String.format(Locale.ROOT, "C%02d", n);
    }

    // TẠO TỪ ĐẦU: không đọc file, không gọi production,
    // không dùng danh sách tên/email thật.
    public static List<OrderCase> generate(long seed) {
        SplittableRandom random = new SplittableRandom(seed);
        List<OrderCase> out = new ArrayList<>();
        for (int n = 1; n <= 16; n++) {
            String testCaseId = caseId(n);
            String orderId = code("O-SYN-", n);
            String customerId = code("C-SYN-", n);
            String email = String.format(
                Locale.ROOT,"t%02d@example.invalid",n);
            int quantity = 1 + random.nextInt(3);
            BigDecimal price = BigDecimal.valueOf(
                1000L * (1 + random.nextInt(20)));
            LocalDate eventDate =
                LocalDate.parse("2026-12-09");
            String currency = "VND";

            // Positive boundary: free item được cho phép.
            if (n == 4) price = BigDecimal.ZERO;

            // Inject một lỗi chủ đích per negative case.
            switch (n) {
                case 6 -> customerId = null;
                case 7 -> email = "broken-address";
                case 8 -> quantity = 0;
                case 9 -> price = price.negate();
                case 11 -> customerId = "C-SYN-999";
                case 12 -> eventDate =
                    LocalDate.parse("2026-11-30");
                case 13, 14 -> orderId = "O-SYN-DUP-001";
                case 15 -> currency = "USD";
                case 16 -> eventDate =
                    LocalDate.parse("2026-12-12");
                default -> { /* positive hoặc C10 */ }
            }

            // Tính nhất quán arithmetic từ inputs đã mutate.
            BigDecimal total = price.multiply(
                BigDecimal.valueOf(quantity));
            if (n == 10) {
                total = total.subtract(BigDecimal.ONE);
            }
            out.add(new OrderCase(
                testCaseId,orderId,customerId,email,
                quantity,price,total,currency,eventDate));
        }
        return List.copyOf(out);
    }

    public static Set<String> syntheticCustomerReferences() {
        Set<String> ids = new HashSet<>();
        for (int n = 1; n <= 20; n++) {
            ids.add(code("C-SYN-", n));
        }
        return Set.copyOf(ids);
    }

    private static void add(
        List<Finding> out,
        OrderCase row,
        String rule,
        String reason
    ) {
        out.add(new Finding(row.caseId(),rule,reason));
    }

    public static List<Finding> validate(
        List<OrderCase> rows,
        Set<String> referenceCustomers,
        LocalDate asOf
    ) {
        Map<String, Long> orderIdCounts = new HashMap<>();
        for (OrderCase row : rows) {
            if (row.orderId() != null) {
                orderIdCounts.merge(
                    row.orderId(),1L,Long::sum);
            }
        }

        List<Finding> findings = new ArrayList<>();
        for (OrderCase row : rows) {
            if (row.customerId() == null) {
                add(findings,row,"DQ-CUSTOMER-REQUIRED",
                    "MISSING_CUSTOMER_ID");
            }
            if (row.email() == null ||
                !row.email().matches(
                  "[a-z0-9._%+-]+@example[.]invalid")) {
                add(findings,row,"DQ-EMAIL-SYNTHETIC",
                    "INVALID_SYNTHETIC_EMAIL");
            }
            if (row.quantity() <= 0) {
                add(findings,row,"DQ-QUANTITY",
                    "NON_POSITIVE_QUANTITY");
            }
            if (row.unitPrice().signum() < 0) {
                add(findings,row,"DQ-UNIT-PRICE",
                    "NEGATIVE_UNIT_PRICE");
            }
            BigDecimal expectedTotal = row.unitPrice()
                .multiply(BigDecimal.valueOf(row.quantity()));
            if (row.declaredTotal()
                    .compareTo(expectedTotal) != 0) {
                add(findings,row,"DQ-LINE-TOTAL",
                    "TOTAL_MISMATCH");
            }
            // Missing customer ID là lỗi completeness;
            // không tiếp tục gọi là unknown reference.
            if (row.customerId() != null &&
                !referenceCustomers.contains(row.customerId())) {
                add(findings,row,"DQ-CUSTOMER-REF",
                    "UNKNOWN_CUSTOMER_ID");
            }
            if (row.eventDate().isBefore(asOf.minusDays(7))) {
                add(findings,row,"DQ-EVENT-DATE",
                    "STALE_EVENT");
            }
            if (orderIdCounts.getOrDefault(
                    row.orderId(),0L) > 1) {
                add(findings,row,"DQ-ORDER-UNIQUE",
                    "DUPLICATE_ORDER_ID");
            }
            if (!"VND".equals(row.currency())) {
                add(findings,row,"DQ-CURRENCY",
                    "INVALID_CURRENCY");
            }
            if (row.eventDate().isAfter(asOf)) {
                add(findings,row,"DQ-EVENT-DATE",
                    "FUTURE_EVENT");
            }
        }
        findings.sort(
            Comparator.comparing(Finding::caseId)
                .thenComparing(Finding::ruleId)
                .thenComparing(Finding::reasonCode));
        return List.copyOf(findings);
    }

    // Oracle KHÔNG được lấy từ validate(): khai báo riêng
    // theo testcase requirements đã định nghĩa ở mục 5.
    private static Map<String,String> expectedOracle() {
        return Map.ofEntries(
            Map.entry("C06",
                "DQ-CUSTOMER-REQUIRED:MISSING_CUSTOMER_ID"),
            Map.entry("C07",
                "DQ-EMAIL-SYNTHETIC:INVALID_SYNTHETIC_EMAIL"),
            Map.entry("C08",
                "DQ-QUANTITY:NON_POSITIVE_QUANTITY"),
            Map.entry("C09",
                "DQ-UNIT-PRICE:NEGATIVE_UNIT_PRICE"),
            Map.entry("C10",
                "DQ-LINE-TOTAL:TOTAL_MISMATCH"),
            Map.entry("C11",
                "DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_ID"),
            Map.entry("C12",
                "DQ-EVENT-DATE:STALE_EVENT"),
            Map.entry("C13",
                "DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID"),
            Map.entry("C14",
                "DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID"),
            Map.entry("C15",
                "DQ-CURRENCY:INVALID_CURRENCY"),
            Map.entry("C16",
                "DQ-EVENT-DATE:FUTURE_EVENT")
        );
    }

    // Format guard chỉ là một phần của privacy gate.
    // Không có phép kiểm chuỗi nào chứng minh tuyệt đối không PII.
    public static void guardFixtureFormat(
        List<OrderCase> rows
    ) {
        Set<String> caseIds = new HashSet<>();
        for (OrderCase row : rows) {
            if (!caseIds.add(row.caseId()) ||
                !row.caseId().matches("C[0-9]{2}") ||
                !row.orderId().startsWith("O-SYN-") ||
                (row.customerId() != null &&
                 !row.customerId().startsWith("C-SYN-"))) {
                throw new IllegalStateException(
                    "SYNTHETIC_ID_GUARD_FAIL");
            }
            // Email có @ chỉ được nằm trong miền .invalid.
            // broken-address không có @ là test format âm.
            if (row.email() != null &&
                row.email().contains("@") &&
                !row.email().matches(
                    "[a-z0-9._%+-]+@example[.]invalid")) {
                throw new IllegalStateException(
                    "EXTERNAL_EMAIL_DOMAIN_GUARD_FAIL");
            }
        }
    }

    private static String signature(List<Finding> findings) {
        if (findings.isEmpty()) return "PASS";
        return findings.stream()
            .map(f -> f.ruleId() + ":" + f.reasonCode())
            .sorted()
            .collect(Collectors.joining(","));
    }

    public static void main(String[] args) {
        List<OrderCase> fixtures = generate(SEED);
        guardFixtureFormat(fixtures);
        List<Finding> actual = validate(
            fixtures,syntheticCustomerReferences(),AS_OF);
        Map<String,List<Finding>> byCase =
            actual.stream().collect(
                Collectors.groupingBy(Finding::caseId));
        Map<String,String> oracle = expectedOracle();

        int casesMatched = 0;
        int passed = 0;
        int failed = 0;
        for (OrderCase row : fixtures) {
            String actualSignature = signature(
                byCase.getOrDefault(row.caseId(),List.of()));
            String expectedSignature = oracle.getOrDefault(
                row.caseId(),"PASS");
            if (!actualSignature.equals(expectedSignature)) {
                throw new IllegalStateException(
                    "ORACLE_MISMATCH: " + row.caseId()
                    + " expected=" + expectedSignature
                    + " actual=" + actualSignature);
            }
            casesMatched++;
            if ("PASS".equals(actualSignature)) passed++;
            else failed++;
            // Không in raw customer/email/amount vào CI logs.
            System.out.println(
                row.caseId() + " -> " + actualSignature);
        }

        long distinctOrderIds = fixtures.stream()
            .map(OrderCase::orderId).distinct().count();
        if (fixtures.size() != 16 || casesMatched != 16 ||
            passed != 5 || failed != 11 ||
            actual.size() != 11 || distinctOrderIds != 15) {
            throw new IllegalStateException(
                "FIXTURE_CONTROL_TOTAL_MISMATCH");
        }
        System.out.println(
            "PASS: cases=16, clean=5, defective=11,"
            + " findings=11, distinctOrders=15");
    }
}
```

### 8.2. Chạy và đọc kết quả

Trong môi trường Java 17:

```text
javac SyntheticQualityFixture.java
java SyntheticQualityFixture
```

Kết quả kỳ vọng (rút gọn):

```text
C01 -> PASS
C02 -> PASS
C03 -> PASS
C04 -> PASS
C05 -> PASS
C06 -> DQ-CUSTOMER-REQUIRED:MISSING_CUSTOMER_ID
C07 -> DQ-EMAIL-SYNTHETIC:INVALID_SYNTHETIC_EMAIL
C08 -> DQ-QUANTITY:NON_POSITIVE_QUANTITY
C09 -> DQ-UNIT-PRICE:NEGATIVE_UNIT_PRICE
C10 -> DQ-LINE-TOTAL:TOTAL_MISMATCH
C11 -> DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_ID
C12 -> DQ-EVENT-DATE:STALE_EVENT
C13 -> DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID
C14 -> DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID
C15 -> DQ-CURRENCY:INVALID_CURRENCY
C16 -> DQ-EVENT-DATE:FUTURE_EVENT
PASS: cases=16, clean=5, defective=11, findings=11, distinctOrders=15
```

Đây là **kết quả dự kiến theo logic mã minh họa**, không phải lời xác nhận Java đã được thực thi trong quy trình viết bài này. Các test thực thi và đánh giá chuyên môn sẽ do bước QA chuyên biệt thực hiện.

### 8.3. Phân tích những quyết định quan trọng

**Tạo baseline trước, inject lỗi sau:** C09 đổi giá thành âm **trước** khi tính `total` nên không sinh `TOTAL_MISMATCH`. C10 cố tình làm sai `total` **sau** khi tính chuẩn để chỉ sinh một lỗi consistency.

**Kiểm tra uniqueness sau khi sinh toàn bộ 16 rows:** C13/C14 cùng business key, cả hai FAIL; không thay `case_id` để tạo duplicate vì `case_id` phải vẫn duy nhất để xác định oracle.

**Reference data là fixture độc lập:** `syntheticCustomerReferences()` sinh 20 IDs giả hợp lệ. C11 trỏ C-SYN-999 nên FK rule FAIL. C06 customer null chỉ FAIL required; không chạy unknown-reference rule vô điều kiện.

**Dùng BigDecimal cho tiền:** `unitPrice` và `declaredTotal` giữ kiểu decimal, không dùng `double` để so bằng tuyệt đối gây false mismatch do biểu diễn số thực.

**Giữ oracle dưới dạng constants riêng:** expected map viết từ yêu cầu test, không gọi `validate()` để tự tạo expected. Tuy nhiên một lập trình viên vẫn có thể sửa cả generator, validator và oracle cùng lúc; vì vậy trong dự án thật nên review/version-control oracle riêng, bổ sung mutation tests và test độc lập.

**Privacy guard chỉ là một lớp:** kiểm prefix và domain không chứng minh nguồn sinh an toàn hoặc không có secrets trong code/log. Cần code review, môi trường cô lập, deny external egress và kiểm soát artifacts.

### 8.4. Giới hạn Java demo

- `quantity` là `int`, nên ví dụ **không thể biểu diễn field JSON quantity bị thiếu/null/sai kiểu**. Để test schema/parser, cần dùng raw JSON fixture và validator stage riêng hoặc `Integer` với presence flag rõ.
- `unitPrice` và `declaredTotal` trong record được giả định non-null sau schema preflight; production phải kiểm required/type trước khi tính `BigDecimal`.
- Java code chấm các điều kiện theo một **rule semantics được chọn**; nếu reference service không sẵn, phải dùng `NOT_EVALUATED` thay vì coi missing reference snapshot là mọi customer unknown.
- Không có external side effects; công cụ production cần transaction/idempotency và sandbox destinations.
- Cùng seed nhưng đổi `generate()` có thể đổi baseline amounts; không dùng một seed duy nhất để xác nhận byte-level parity với SQL.
- `caseId` là ID thử nghiệm, không phải order/business identity; không dùng nó để dedupe production orders.
- Rule email yêu cầu **miền giả cụ thể**, không phải một validator email tổng quát cho mọi domain thật.

### 8.5. Mở rộng bằng metamorphic tests

Kiểm tra những bất biến nên đúng:

| Transformation | Kỳ vọng |
|---|---|
| Đảo thứ tự 16 rows. | Same set of findings theo case/rule/reason; không phụ thuộc thứ tự input. |
| Chạy lại cùng seed + generator version. | Same fixture; actual và oracle khớp. |
| Đổi seed, giữ fault-injection policy. | Có thể khác positive numeric values, nhưng **cùng case-level reasons**. |
| Thêm verified transport retry của C01 trong input ingestion. | Physical receipts tăng, **logical cases** không tăng nếu có source-event idempotency. |
| Sửa riêng quantity C08 từ 0→1 và cập nhật total theo phép nhân. | Finding C08 mất; nếu còn, test fail. |
| Sửa customer ID C11 thành C-SYN-011. | `UNKNOWN_CUSTOMER_ID` biến mất, những case khác không đổi. |
| Đổi currency C04 sang USD. | C04 FAIL `INVALID_CURRENCY` dù các quantity/price hợp lệ. |
| Gỡ uniqueness rule. | C13/C14 không còn bị báo; oracle mismatch cả hai. |
| Thay email C02 bằng một domain thật. | Privacy/source format guard phải BLOCK trước khi test hành vi. |
| Thay as-of bằng ngày hiện tại. | Golden test mất tính tái lập; phải giữ fixed date. |

**Mutation testing** có thể cố tình vô hiệu một nhánh rule và xác nhận suite báo FAIL, nhưng không đồng nghĩa được phép truyền một payload chứa PII cho hệ thống test. Negative testing kiểm **behavior**; privacy gate kiểm **data handling**.

## 9. Kiểm tra rò rỉ và dữ liệu nhạy cảm trong cả vòng đời fixture

### 9.1. Các lớp kiểm soát không thay thế nhau

| Lớp | Câu hỏi | Bằng chứng mong đợi |
|---|---|---|
| **Nguồn sinh** | Fixture có thực sự không lấy từ production/CRM/warehouse không? | Generator source được review, no source connectors, policy và provenance. |
| **Giá trị giả** | ID/email/account fields có nằm trong test domain/allowlist không? | Prefixed IDs, reserved domains, approved test values. |
| **Quan hệ và đặc trưng** | Tập dữ liệu có vô tình sao chép cá thể hiếm/mối quan hệ thật không? | Không sample raw records; kiểm provenance, outliers/uniqueness nếu học từ nguồn thật. |
| **Môi trường chạy** | CI/test có thể truy cập production network/secrets không? | Isolated credentials, deny egress, fixture-only database grants. |
| **Output & logs** | Test failure có dump raw payload, headers, tokens không? | Structured minimal logs, redaction, artifact allowlist, retention. |
| **Storage/backups** | Fixture có bị lưu ngoài ý muốn vào bucket dùng chung? | Test namespace, TTL, access reviews, delete/backups policy. |
| **Bảo đảm riêng tư** | Mức rủi ro còn lại có phù hợp mục đích không? | Threat-model review, data owner/security sign-off nếu cần. |

**Scanner là lưới an toàn, không phải chứng cứ duy nhất**. Một generator nhìn toàn ID giả có thể vẫn gọi `SELECT ... FROM production` để lấy amounts thật. Cần kiểm tra **luồng dữ liệu vào** và **quyền mạng/database** trước tiên.

### 9.2. Privacy preflight dưới dạng pseudocode

```text
assert generator_inputs are approved schema, seed and test config
assert no production or customer data connector is enabled
assert test DB account has no read access to production
assert SMTP/SMS/payment/webhook paths point to stub or disabled sinks

generate fixtures in isolated namespace
check fixture provenance and approved synthetic markers
check reserved email domains / token patterns / secret scanning
check source links and logs for accidentally copied raw content
if any check fails:
    BLOCK publication / stop external side effects
    preserve minimal secure evidence and notify owner
else:
    run DATA_QUALITY behavior validation against fixed oracle
```

Đây là mô tả **policy**, không phải một API đã được triển khai hoặc bằng chứng tuyệt đối mọi chuỗi đều vô hại. Ví dụ scanner có thể phát hiện ký tự giống thẻ thanh toán nhưng không biết chắc nó là thẻ thật; conversely tên file/attachment có thể lộ bí mật không khớp regex nào.

### 9.3. Mẫu kiểm domain trong PostgreSQL (độc lập)

Ba rows sau đều **được tự bịa ra**, kể cả `sample.test` là một miền ví dụ dành cho kiểm thử. Row P01 là **privacy-negative case**: nó dùng miền ngoài **allowlist riêng của bộ fixture** (`example.invalid`), chứ không phải một email của người thật.

```sql
WITH candidate(case_id, email) AS (
    VALUES
      ('P00'::text, 't00@example.invalid'::text),
      ('P01', 't01@sample.test'),
      ('P02', 'broken-address')
)
SELECT
    case_id,
    CASE
        WHEN email LIKE '%@%'
         AND email !~ '^[a-z0-9._%+-]+@example[.]invalid$'
            THEN 'BLOCK_DOMAIN_NOT_ALLOWED'
        WHEN email NOT LIKE '%@%'
            THEN 'FORMAT_NEGATIVE_CASE'
        ELSE 'ALLOWED_SYNTHETIC_EMAIL'
    END AS fixture_guard_result
FROM candidate
ORDER BY case_id;
```

Kết quả:

```text
P00 ALLOWED_SYNTHETIC_EMAIL
P01 BLOCK_DOMAIN_NOT_ALLOWED
P02 FORMAT_NEGATIVE_CASE
```

**Không coi `FORMAT_NEGATIVE_CASE` là email hợp lệ.** Đây là một input cố ý sai để kiểm rule email nhưng không thể gửi thư. Nếu một testcase cần kiểm “email syntactically valid nhưng domain ngoài chính sách”, dùng một **miền test dành riêng**, stub network và gắn nhãn `expected_privacy_gate=BLOCK`. Không gửi thử đến bất kỳ domain lạ nào.

### 9.4. Vì sao “xáo dữ liệu thật” vẫn có thể lộ?

Giả sử lấy 1.000 rows production rồi:

1. Thay tên bằng chuỗi random.
2. Giữ nguyên ngày giao dịch, tuổi, địa điểm và amounts.
3. Xáo vị trí các rows.

Tổ hợp các thuộc tính còn lại có thể **đặc trưng riêng** cho một người/giao dịch, và một người có auxiliary information có thể liên kết ngược. Mô hình sinh thống kê được huấn luyện từ rows thật cũng có thể nhớ những điểm dữ liệu hiếm.

Vì vậy không gọi các bước trên là **anonymization được chứng minh**. Nếu cần đánh giá một kỹ thuật tạo synthetic từ dữ liệu thật, phải làm bài toán riêng: **threat model, membership/attribute inference evaluation, nearest-neighbor/replication checks, rare-record handling, access controls** và cơ chế bảo vệ riêng tư phù hợp. Các phép kiểm tương đồng thống kê chỉ có thể cung cấp **bằng chứng bổ trợ**, không tự chứng minh an toàn tuyệt đối.

### 9.5. Pseudonymization và dictionary attack

Không nên:

```text
synthetic_email = sha256(real_email)
synthetic_customer_id = md5(real_customer_id)
```

Các không gian đầu vào như email, mã khách hàng, mã vùng có thể bị **đoán và băm so sánh** nếu không gian đủ nhỏ. Nếu dùng HMAC/tokenization có secret/mapping, nguy cơ đã thay đổi nhưng **data có thể vẫn liên kết tới cá nhân** và secret/map cần quản trị như tài sản nhạy cảm; không biến nó thành dữ liệu được phép phát tán công khai.

Đối với bài này, giải pháp đơn giản hơn và an toàn theo threat model là:

```text
synthetic_customer_id = "C-SYN-" + sequential_test_number
```

Không có hàm ánh xạ nào từ khách hàng thật sang customer giả, nên không tồn tại secret mapping để đảo. Đây là lựa chọn phù hợp khi mục tiêu là kiểm **logic, boundary và failure handling** chứ không tái tạo phân bố cá thể thật.

### 9.6. Ngăn test fixture gây tác động thật

Ngay cả khi fixture không chứa PII, một testcase có `amount=-5000`, `currency='USD'` hoặc duplicate IDs vẫn có thể gây thiệt hại nếu vô tình được gửi vào hệ thống vận hành:

- **Email/SMS:** disable send, dùng fake inbox và allowlist recipient nội bộ được phép.
- **Payments:** sandbox credentials, zero real money movement, deny production endpoints.
- **Inventory/fulfillment:** stub stock/booking/shipping, không tạo reservation thật.
- **CRM/analytics:** tách dataset bằng `synthetic=true` và source tag, deny ingest vào production aggregates.
- **Notifications/incident alerts:** route tới test channel, tránh kích hoạt paging thật bằng bad fixtures.
- **Privacy/audit logs:** giữ incident-test namespace để không làm bẩn báo cáo compliance.

**Dấu `SYN` không đủ làm firewall.** Khi test job có production credentials, một cấu hình sai vẫn có thể đưa payload giả vào nguồn thật. Cần **quyền và network guard** ở nơi nhận, không chỉ convention đặt tên.

## 10. Chứng nhận fixture theo coverage và độ tái lập

### 10.1. Năm cấp kiểm thử khác nhau

| Cấp | Ví dụ | Điều chứng minh |
|---|---|---|
| **Unit rule** | Quantity0 ⇒ `NON_POSITIVE_QUANTITY`. | Một rule hoạt động trên giá trị/kiểu cụ thể. |
| **Cross-field** | Declared19999 thay vì 20000. | Consistency rule và arithmetic semantics. |
| **Cross-record** | Hai rows cùng order ID. | Khóa duy nhất theo scope của tập dữ liệu. |
| **Pipeline/e2e** | Quarantine, replay, retry, sink idempotency. | Logic tổng thể không làm mất/nhân bản ghi. |
| **Security/privacy** | Không prod access, no egress, no PII in output. | Dữ liệu giả không vượt ranh giới được phép theo threat model. |

Một bộ 16 rows đủ để **minh họa và regression những rule đã chọn**, không thể chứng minh toàn bộ pipeline chuẩn cho mọi schema, mọi input và mọi tấn công.

### 10.2. Coverage phải nêu rõ denominator

Đối với golden dataset:

\[
\mathrm{NegativeCaseDetection}
=\frac{\text{negative cases có đúng expected findings}}
{\text{negative cases được thiết kế}}.
\]

Trong phiên bản đúng:

\[
\mathrm{NegativeCaseDetection}=\frac{11}{11}=100\%.
\]

\[
\mathrm{PositiveCaseRejectionRate}
=\frac{\text{positive cases bị báo FAIL sai}}
{\text{positive cases được thiết kế}}
=\frac{0}{5}=0\%.
\]

\[
\mathrm{ExactOracleCaseAgreement}
=\frac{16}{16}=100\%.
\]

**Không gọi** `11/11` là “ML recall trên toàn population” hoặc “dữ liệu sản xuất hoàn toàn chính xác”: bộ negative cases do chính nhóm test chọn, không phải nhãn ground truth đại diện cho mọi tình huống ngoài production. Chỉ số này chứng minh **suite hiện tại** phát hiện đúng những lỗi đã cài.

### 10.3. Phân biệt expected issues, observed issues và affected documents

| Khái niệm | Số liệu trong golden dataset | Ý nghĩa |
|---|---:|---|
| Physical testcase rows | 16 | Đơn vị đầu vào test. |
| Distinct business order IDs | 15 | Có một duplicate key group. |
| Designed negative cases | 11 | 11 rows được kỳ vọng FAIL. |
| Designed positive cases | 5 | 5 rows được kỳ vọng PASS. |
| Expected issue occurrences | 11 | Một finding trên mỗi negative row. |
| Distinct reason codes | 10 | Duplicate reason lặp ở C13/C14. |
| Actual issue occurrences (khi đúng) | 11 | Validator tạo đúng 11 findings. |
| Missing/unexpected findings (khi đúng) | 0 / 0 | So exact oracle. |

Nếu ngày mai thêm một case có **hai lỗi**, total issues có thể tăng 2 nhưng failed-case count chỉ tăng1. Không lấy tổng findings chia cho số rows rồi gọi “tỷ lệ rows lỗi”; đó là **finding density**.

### 10.4. Một fixture có nhiều trường hợp dương là cần thiết

Một validator đơn giản:

```text
validate(anything) -> FAIL
```

có thể phát hiện đủ mọi negative case nếu test chỉ kiểm **có FAIL**. Nhưng nó tạo false positives ở C01–C05. Vì vậy:

1. Giữ positive controls độc lập.
2. So chính xác rule/reason, không chỉ boolean FAIL.
3. Có boundary positives (quantity1, price0, event_date cutoff).
4. Kiểm **not-applicable**/dependency-blocked để tránh cascade errors.
5. Thử mutation xóa rule để kiểm test suite thật sự phát hiện regression.

### 10.5. Test “expected failure” có thể gây hiểu nhầm trong báo cáo

Trong CI, một testcase âm **PASS** nếu validator **đúng kỳ vọng trả FAIL** cho input đó:

```text
Input C08: quantity=0
Validator outcome: FAIL/NON_POSITIVE_QUANTITY
Oracle comparison: MATCH
CI testcase status: PASS
```

Do đó phải có các cột riêng:

```text
expected_data_quality_outcome
actual_data_quality_outcome
oracle_comparison_status
ci_test_status
```

Không gửi một event `CI_PASS` vào báo cáo production quality để ngụ ý data C08 đạt quy tắc quantity. **PASS của bài kiểm thử** và **PASS của dữ liệu được kiểm** là hai khái niệm khác nhau.

### 10.6. Các tham số cần version hóa

```text
fixture_id / fixture_version
generator_source_version / artifact digest
seed / PRNG implementation
schema_id / schema_version
rule_set_id / rule_versions
reference_fixture_version
as_of_date / timezone
expected_oracle_version
privacy_policy_version
target test environment / sink policy
```

Nếu test chạy đêm nay trên v1 rule nhưng sáng mai v2 đã thay `price>=0` thành `price>0`, case C04 phải đổi expected hoặc được duy trì trong suite v1. **Không âm thầm sửa oracle để làm build xanh** mà không nêu rule contract đổi.

### 10.7. Chặn mẫu dữ liệu “ảo” quá dễ

Để tránh validator chỉ pass các patterns quá đơn giản, có thể bổ sung **các trường hợp giả nhưng thực dụng**:

- Tên field Unicode, khoảng trắng, escaped JSON characters, long strings, nested arrays, null vs missing.
- Số decimal có scale khác nhau, ±0, rounding policy được chỉ rõ.
- 0 rows, 1 row, large batch, multiple source partitions.
- Out-of-order arrivals, retries, duplicate business key và duplicate transport receipt (hai khái niệm khác nhau).
- Snapshot reference stale/missing, NOT_EVALUATED, exception/waiver.
- Quasi-cyclic time windows, source liveness và manifest gaps.

Những cases này vẫn nên **tạo từ schema/logic invented**, không mượn một trace sản xuất đã “ẩn tên”. Khi tăng kích thước stress tests, cần giới hạn môi trường và resource budgets để test không ảnh hưởng dịch vụ thật.

## 11. Tính chính xác của “dữ liệu giống thật” và giới hạn khả năng suy rộng

### 11.1. Ba trục chất lượng của synthetic fixture

1. **Validity theo hợp đồng:** Các positive cases thỏa schema/business rules; negative cases sai đúng điều được cài.
2. **Utility cho mục tiêu test:** Cases bao phủ boundary/interaction/pipeline paths cần kiểm; oracle bắt regression.
3. **Privacy/security:** Không dùng bản ghi thật, không lộ secrets, môi trường và output được kiểm soát.

**Không tối ưu một trục bằng cách bỏ hai trục còn lại.** Một fixture rất giống production nhưng copy hành vi khách hàng thật có thể thiếu an toàn. Một fixture an toàn nhưng mọi order đều quantity1/price1000 có thể không phát hiện lỗi rounding và data drift. Cần thêm **synthetic edge cases** thay vì copy trường hợp hiếm của người thật.

### 11.2. Lỗi đặc trưng khi đánh giá distribution

Nếu một batch test có 11/16 cases cố tình sai, các phân bố:

```text
quantity = 0 ở C08
unit_price < 0 ở C09
currency != VND ở C15
event_date outside SLA ở C12/C16
```

là **phân bố của bài test**, không phải bằng chứng **data drift**. Không dùng histogram fixture này làm baseline production để so cảnh báo thống kê. Để thử drift detector, xây **bộ synthetic distributions riêng** theo mô hình được duyệt (ví dụ baseline distribution A, shifted distribution B) và oracle về mức shift, sample size, expected detection/false alarms.

**Không phóng đại độ chính xác:** một test drift trên data giả từ một giả định đơn giản không bảo đảm detector sẽ hoạt động giống hệt trên nguồn thật có seasonality, source mix, dependence và missingness khác.

### 11.3. Sửa sai trong generator: nguy cơ “test luôn đúng”

Ví dụ sai:

```text
actual_findings = validate(fixtures)
expected_findings = actual_findings
assert actual_findings == expected_findings
```

Đây là vòng lặp tự xác nhận. Một lỗi tệ hơn là generator tự sửa negative case qua `COALESCE(NULL,'C-SYN-001')` hoặc `ABS(price)` **trước khi validator nhìn thấy**, khiến testcase bị vô hiệu.

Quy trình đúng:

1. Khai báo oracle theo test requirements.
2. Sinh baseline clean.
3. Inject lỗi **sau** normalization cần thiết.
4. Khóa snapshot fixture và output digest.
5. Chạy validator.
6. So **oracle vs actual**, fail nếu thiếu/thừa/khác reason.
7. Chỉ sửa oracle khi requirement có version/review.

### 11.4. Có phải nhất thiết phải dùng data thật để test accuracy?

Không phải cho mọi mục tiêu. Bạn có thể tạo **hai nguồn giả độc lập có known truth**:

```text
Synthetic authoritative price catalog:
  SKU-SYN-A -> 10000 VND
  SKU-SYN-B -> 15000 VND

Synthetic order line:
  SKU-SYN-A, observed_unit_price=11000 VND

Expected finding:
  PRICE_REFERENCE_MISMATCH
```

Đó là một **accuracy test theo oracle giả**: biết giá chuẩn 10.000 VND từ catalog fixture độc lập. Nó kiểm chương trình so sánh đúng, không chứng minh catalog sản xuất đúng.

Nếu một organization cần xác minh kết quả trên tình huống thật, nên đặt công việc đó trong **môi trường được phê duyệt** với quyền dữ liệu, retention, anonymization/privacy review và tiêu chí độc lập; không tự đưa records thật vào fixture chia sẻ qua repository.

## 12. Pipeline kiểm thử: từ fixture đến CI/CD và báo cáo

### 12.1. Ba tầng test data không được trộn lẫn

| Tầng | Mục đích | Cách quản trị |
|---|---|---|
| **Unit fixtures** | Một vài rows cho một rule, nhanh, deterministic. | Lưu trong repository nếu đã review không có dữ liệu nhạy cảm. |
| **Integration fixtures** | Nhiều nguồn giả, DB refs, transaction, Kafka/message simulation. | Tách namespace, service stubs, cleanup, secrets test-only. |
| **Load/chaos fixtures** | Phát sinh nhiều events, retry, backpressure, crash và recovery. | Sandbox có quota, no real sinks, synthetic source contract. |

**Không lấy data từ staging một cách mặc định**, vì staging có thể chứa records thật theo một số tổ chức. Một tên môi trường “test” không tự bảo đảm data ở đó an toàn.

### 12.2. Ví dụ một cấu hình test-only

```yaml
fixture:
  id: SYNTHETIC-QUALITY-011
  mode: GENERATED_FROM_SCHEMA_ONLY
  seed: 20261210
  version: v1
  asOfDate: '2026-12-10'
privacy:
  noProductionSources: true
  allowedEmailDomain: example.invalid
  forbidExternalNetwork: true
  redactPayloadInLogs: true
  failClosedOnUnknownProvenance: true
qualityOracle:
  expectedCases: 16
  expectedCleanCases: 5
  expectedDefectiveCases: 11
  expectedIssueOccurrences: 11
outputs:
  sink: TEST_STUB
  persistRawPayload: false
  reportFields:
    - caseId
    - ruleId
    - reasonCode
    - oracleComparison
```

Đây là **mẫu ý tưởng**, không phải cấu hình của một framework cụ thể. Việc ghi `forbidExternalNetwork: true` vào YAML không tự tắt network; phải có **network policy/ACL/credentials** thực sự được cấu hình. Tương tự, `persistRawPayload: false` phải được thực thi trên logging, snapshot, crash dump và artifact collectors.

### 12.3. CI pipeline được khuyến nghị

```mermaid
flowchart TD
    A["Review fixture schema / code + oracle"] --> B["Static secret/privacy scan"]
    B --> C["Generate synthetic fixtures isolated"]
    C --> D["Input/source allowlist + no-egress checks"]
    D --> E{"Privacy gate"}
    E -->|"BLOCK"| F["Do not publish payload; secure incident"]
    E -->|"PASS"| G["Validate fixture structure + expected counts"]
    G --> H["Execute SQL/Java DQ rules"]
    H --> I["Compare exact expected vs actual findings"]
    I --> J{"Behavior gate"}
    J -->|"FAIL"| K["Minimal CI report + block promotion"]
    J -->|"PASS"| L["Regression/edge test suite"]
    L --> M["Artifact privacy scan + retention check"]
    M --> N{"Final release gate"}
    N -->|"PASS"| O["Report signed fixture manifest + status"]
    N -->|"FAIL"| F
```

Nếu CI log ghi raw fake payload có chứa token/credential accidentally inserted, privacy gate cuối vẫn phải FAIL. Không để “test pass” tạo quyền upload artifact chưa review.

### 12.4. Kết quả CI nên tách bốn trạng thái

```json
{
  "fixtureId": "SYNTHETIC-QUALITY-011",
  "fixtureVersion": "v1",
  "privacyGate": "PASS",
  "sourceProvenance": "GENERATED_FROM_SCHEMA_ONLY",
  "oracleComparison": "MATCH",
  "positiveCases": 5,
  "negativeCases": 11,
  "expectedFindings": 11,
  "actualFindings": 11,
  "unexpectedFindings": 0,
  "missingFindings": 0,
  "ciStatus": "PASS"
}
```

Đây là **expected report của golden dataset**. Khi hệ thống thật chạy, nó phải điền trạng thái theo **bằng chứng đã thực thu**, không hard-code tất cả fields `PASS`. Nếu không kiểm được quyền truy cập/egress hoặc nguồn provenance, trạng thái có thể là `NOT_VERIFIED` và CI promotion gate phải xử lý **fail closed** theo policy.

### 12.5. Tại sao không ghi raw row khi assertion FAIL?

Một thông báo như:

```text
FAIL C08 expected DQ-QUANTITY:NON_POSITIVE_QUANTITY
         actual   PASS
generatorVersion=synthetic-order-v1
fixtureDigest=<approved digest>
```

đã đủ để xác định lỗi logic, và có thể mở lại fixture trong môi trường test được cấp quyền. Không nhất thiết in toàn bộ `email,customer_id,address,payload,credentials` vào CI log. Nếu cần debug chi tiết, lưu artifact được phân quyền với TTL và review; fixture **có thể** đang nhiễm secret do lỗi upstream dù ban đầu được thiết kế an toàn.

### 12.6. Không để CI test phá số liệu vận hành

Nếu hệ thống thật dùng broker và topic cho DQ metrics:

- Gửi vào **test topic/namespace**, không trộn production metrics.
- Gắn `synthetic=true` và source tag trong envelope; consumer production từ chối nếu không thuộc allowlist.
- Các alerts/SLO tách test events khỏi real events, không làm tăng false incident counts.
- Quarantine/DLQ có nơi dành riêng; synthetic test không làm cạn quotas của người dùng thật.
- Cleanup/TTL cho raw topic, test DB, outbox, object storage và screenshots.
- Khi replay, giữ stable synthetic event identity để duplicate receipts không biến thành business orders mới.

**Một bộ test cố tình có nhiều giao dịch lỗi** không nên khiến dashboard nghiệp vụ tuyên bố quality production giảm 68,75%.

### 12.7. Retry và deterministic replay

Giả sử C13 được broker giao hai lần do ack timeout:

```text
source event: SYN-EVT-C13 / v1
receipt A:  transport attempt 1
receipt B:  transport attempt 2
logical order ID: O-SYN-DUP-001
```

Hai receipts là **cùng một logical event**; duplicate transport **khác** lỗi uniqueness của C13 và C14 vì C13/C14 là **hai events khác nhau** cùng business order ID. Pipeline phải:

1. Dedupe receipts theo source event/version (không chỉ order ID).
2. Sau đó kiểm uniqueness theo business order ID trên canonical events.
3. Báo C13 và C14 là affected rows nếu policy yêu cầu.
4. Không thêm dòng finding thứ ba chỉ vì C13 retry.

Nếu dedupe theo `order_id` trước khi kiểm uniqueness, C13 hoặc C14 có thể bị loại bỏ và **che mất duplicate business key** — lỗi logic nghiêm trọng.

## 13. Runbook khi fixture làm lộ dữ liệu, oracle lệch hoặc pipeline hỏng

### 13.1. Khi nghi có PII/secret trong fixture

1. **Stop/quarantine** fixture và chặn tiếp tục phát qua network, artifact upload hoặc test output.
2. Không gửi raw payload vào chat, issue tracker hoặc email thông thường để xin giúp đỡ.
3. Xác định **nguồn sinh**: code, input connectors, seed/config, asset đính kèm và dependency.
4. Phân loại dữ liệu có thể bị lộ; kiểm ai đã truy cập, CI logs, buckets, caches, backups và retention.
5. Hạn chế quyền, thu hồi/rotate credentials nếu có secret, xử lý theo quy trình security/privacy incident của tổ chức.
6. Xóa/khắc phục artifacts theo policy và lưu **evidence tối thiểu** trong hệ thống bảo mật.
7. Sửa generator để phát sinh từ schema/logic invented; bổ sung regression test và deny production data access.
8. Chỉ mở lại test job khi privacy owner/quality owner đã duyệt và các điều kiện kỹ thuật đủ.

**Không công bố “đã ẩn danh” chỉ bằng cách bỏ email khỏi file** nếu các thuộc tính khác có thể liên kết lại. Với exposure thực tế, đánh giá phải theo phạm vi dữ liệu/luồng và quy định áp dụng, không dựa trên một kiểm thử regex đơn lẻ.

### 13.2. Khi oracle mismatch nhưng fixture an toàn

Ví dụ C10 expected `TOTAL_MISMATCH` nhưng actual PASS:

1. Xác minh fixture version, as-of, seed và generator version.
2. Kiểm giá trị generated C10 **trong môi trường test bảo mật**; xác nhận `declared_total ≠ quantity×unit_price`.
3. Kiểm rule `DQ-LINE-TOTAL` có được chạy đúng applicability và không bị disable.
4. Kiểm numeric semantics: `BigDecimal`, currency/scale, tolerance, null preconditions.
5. Kiểm validator output đã được ghi bền vững và không bị sink/serialization lọc.
6. So actual findings với oracle **theo case+rule+reason**, tránh chỉ xem total count.
7. Sửa **bug rule/generator** hoặc cập nhật requirement có phê duyệt, không sửa oracle chỉ để green build.

Nếu C09 actual có thêm `TOTAL_MISMATCH`, kiểm xem generator có làm declared total không còn khớp sau khi đổi unit price âm hay không. Đó là **generator mutation bug** hoặc một rule semantics khác với oracle.

### 13.3. Khi duplicate transport làm tăng findings

Nếu sau replay một case C13 bị lưu hai lần:

- Xem source event ID/version, broker offsets/attempts, checkpoint/dedupe state.
- Đảm bảo source event idempotency được áp trước khi chấm/business uniqueness aggregate.
- Đếm physical receipts và distinct logical cases riêng.
- Kiểm final rule result key có `run,case_id,rule_id,rule_version,reason` và idempotent upsert/unique constraint.
- So với oracle expected findings11; bất kỳ finding surplus nào do replay là test FAIL.
- Kiểm sink/alert không gửi cảnh báo/ticket hai lần cho cùng logical issue.

Không chữa bằng cách `SELECT DISTINCT reason_code` toàn batch: C13/C14 đều có reason `DUPLICATE_ORDER_ID` nhưng là **hai affected cases hợp lệ**, phải giữ cả hai.

### 13.4. Khi source reference fixture sai

Nếu người viết test vô tình thêm C-SYN-999 vào `syntheticCustomerReferences()`:

- C11 không còn orphan ⇒ actual `UNKNOWN_CUSTOMER_ID` biến mất.
- Oracle phải báo mismatch; **không nên sửa oracle thành PASS** nếu testcase được thiết kế kiểm orphan.
- Khôi phục reference fixture độc lập, khóa version và review mutation.
- Với nhiều tenants, đảm bảo reference membership kiểm cùng `tenant_id` và snapshot, tránh cross-tenant accidental match.

Đây là minh họa: **test fixture không chỉ gồm bảng đang kiểm**. Reference datasets, manifests và expected totals cũng phải được quản lý như first-class test assets.

### 13.5. Khi CI có lỗi do môi trường chứ không do dữ liệu

Một service bị tắt có thể khiến các rule phụ thuộc reference **không được đánh giá**:

```text
Data-level:
  VALIDITY: PASS / FAIL / NOT_EVALUATED

Execution-level:
  TEST_BLOCKED_BY_ENVIRONMENT
  TIMEOUT / REFERENCE_UNAVAILABLE
```

Đừng đổi reference-unavailable thành `UNKNOWN_CUSTOMER_ID` cho mọi row; điều này làm test giả báo 16 lỗi khi nguyên nhân thật là **dịch vụ reference không sẵn**. Có thể retry bounded, dùng immutable reference fixture local hoặc mark blocked; CI không được gắn PASS nếu oracle chưa được chạy.

### 13.6. Khi cần quyết định phát hành pipeline

Một release gate ví dụ:

| Điều kiện | Nếu không đạt |
|---|---|
| Fixture provenance đã xác minh không lấy production. | **BLOCK_PRIVACY**. |
| Data scanner + egress/stub checks đạt theo policy. | **BLOCK_PRIVACY/SECURITY_REVIEW**. |
| Đủ 16 cases, distinct case IDs16, order IDs15. | **BLOCK_FIXTURE_INTEGRITY**. |
| Oracle có 11 expected findings được review/versioned. | **BLOCK_ORACLE_MISSING**. |
| Exact oracle match cho 16/16 cases. | **BLOCK_BEHAVIOR_REGRESSION**. |
| Positive controls C01–C05 không có false FAIL. | **BLOCK_FALSE_POSITIVES**. |
| No unexpected findings + correct idempotency. | **BLOCK_DUPLICATE_OR_MISCLASSIFIED_RESULT**. |
| Test artifacts/logs không lộ PII/secrets. | **BLOCK_ARTIFACT_PRIVACY**. |
| Reviewer/owner/expiry có đầy đủ. | **HOLD_RELEASE** theo policy. |

**Một test suite xanh không thay thế canary/observability ở production.** Nó xác minh các behaviors đã mô phỏng. Khi triển khai thật, tiếp tục giám sát profiling, data drift, invalid rate, source presence, late events và critical consumer impact trên nguồn được phép quan sát.

## 14. Bài thực hành

Các bài tập dùng **golden dataset 16 cases ở mục 5** và ngày quy chiếu **2026-12-10**, trừ khi có ghi khác. Những thay đổi giá trị ở mỗi câu là **kịch bản độc lập**. Người học cần ghi rõ **rule, outcome, reason, testcase count, finding occurrence count, nguồn dữ liệu và quyền riêng tư**.

### Bài 1 — Chọn nguồn fixture an toàn

Đánh giá các phương án:

1. Nhóm lấy 100 rows production, bỏ tên nhưng giữ ngày, địa điểm, transaction amounts. Có thể gọi bộ đó là “dữ liệu giả chắc chắn an toàn” không?
2. Nhóm sinh ID `C-SYN-001`, email `t01@example.invalid` và giá theo số học từ schema, không đọc bảng thật. Loại dữ liệu này là gì?
3. Nhóm băm SHA-256 email thật rồi dùng chuỗi băm làm customer ID. Rủi ro còn lại là gì?
4. Nhóm huấn luyện một generative model trên thông tin giao dịch thật rồi sinh records. Vì sao cần thêm privacy assessment?
5. Dùng seed cố định có làm output từ production data trở nên anonymous không?
6. Một fixture không có email/phone nhưng chứa API token và endpoint nội bộ. Privacy/security gate có nên PASS không?
7. Một test gửi `t01@example.invalid` vào service email production. Dữ liệu đầu vào là fake; quy trình này có an toàn không?
8. Phân biệt “dữ liệu tổng hợp theo schema” và “dữ liệu được token hóa từ người thật”.

### Bài 2 — Golden dataset và oracle

1. Có bao nhiêu physical testcase rows, distinct case IDs và distinct business order IDs?
2. Cases nào PASS và cases nào FAIL?
3. Viết 11 expected findings gồm case ID và reason code.
4. Vì sao C13 và C14 **đều** là duplicate affected rows?
5. Vì sao C09 **không** sinh `TOTAL_MISMATCH` dù unit price âm?
6. Vì sao C06 không đồng thời sinh `UNKNOWN_CUSTOMER_ID`?
7. Có bao nhiêu **distinct reason codes** và tổng **finding occurrences**?
8. Tính số negative cases / total fixture rows và giải thích tại sao đây **không** là tỷ lệ lỗi production.

### Bài 3 — Thay một giá trị trong SQL

Các câu độc lập, giữ oracle gốc để biết test có bắt thay đổi:

1. Đổi C08 quantity từ 0 thành1 nhưng giữ declared total0. Những rule nào sẽ FAIL trên C08?
2. Đổi C08 quantity từ0 thành1 **và** declared total thành5000. C08 còn FAIL không?
3. Đổi C09 unit price từ −5000 thành5000 nhưng giữ declared total −10000. Kết quả C09 là gì?
4. Sửa cả C09 unit price/declared total thành5000/10000. Kết quả C09?
5. Thay C11 customer ID thành C-SYN-011. Kết quả C11?
6. Đổi C15 currency thành VND. Kết quả C15?
7. Sửa riêng C13 order ID thành O-SYN-013. C14 còn duplicate không? Tại sao?
8. Nếu vô tình thêm `C-SYN-999` vào synthetic reference fixture, điều gì xảy ra với C11 và oracle?

### Bài 4 — Date boundaries

Với `as_of=2026-12-10` và `max_age_days=7`:

1. Event date 2026-12-03 là PASS, STALE hay FUTURE?
2. Event date 2026-12-02?
3. Event date 2026-12-10?
4. Event date 2026-12-11?
5. Vì sao C12 với ngày 2026-11-30 FAIL?
6. C16 với ngày 2026-12-12 FAIL rule nào?
7. Nếu dùng `CURRENT_DATE` thay cho `as_of` cố định, điều gì sẽ xảy ra khi test chạy lại sau một tháng?
8. Một sự kiện có event date đúng nhưng đến broker sau SLA. Có thể kết luận timeliness PASS hoàn toàn không?

### Bài 5 — Chạy Java generator

1. Mục đích của `SplittableRandom(SEED)` trong demo là gì?
2. `SplittableRandom` có phù hợp để sinh password, authentication token hay khóa mật mã không?
3. Vì sao C04 phải có unit price0 và vẫn PASS?
4. Vì sao Java tính declared total **sau** khi inject lỗi unit price/quantity?
5. `SyntheticQualityFixture.validate` cần nhìn toàn bộ batch trước khi chấm rule nào?
6. Nếu đổi seed, số actual findings theo cùng fault policy có nhất thiết đổi không?
7. Nếu bỏ rule `DQ-ORDER-UNIQUE`, Oracle comparison sẽ bị ảnh hưởng ở cases nào?
8. Tại sao Java sample không test đầy đủ trường JSON quantity null/missing dù có input customer_id null?
9. Vì sao nên kiểm exact case/rule/reason thay vì chỉ in `findings=11`?

### Bài 6 — Duplicate transport vs duplicate business key

Giả sử nguồn phát đúng 16 logical test events. Broker giao lại C13 thêm **2 receipts** trong một test integration.

1. Có bao nhiêu physical receipts và distinct logical testcase events?
2. C13 và C14 có cùng order ID; đây là loại duplicate nào?
3. C13 và hai retry receipts của nó là duplicate loại nào?
4. Khi dedupe transport đúng, có bao nhiêu expected business-key duplicate affected rows?
5. Nếu validator thực hiện business-key dedupe **trước** uniqueness rule, điều gì có thể sai?
6. Nếu issue ledger dùng `reason_code` làm unique key, có thể làm mất finding nào?
7. Nếu worker crash sau sink publish rồi retry, cần cơ chế gì để không tạo thêm ticket?
8. Có thể gọi physical receipts18 là 18 đơn hàng logic không?

### Bài 7 — Test metrics và denominators

1. Tính `FixturePositiveCaseShare` và `FixtureNegativeCaseShare`.
2. Với 11/11 negative cases bị phát hiện đúng, tính `NegativeCaseDetection`.
3. Nếu validator báo FALSE FAIL cho C04 nhưng vẫn phát hiện đúng 11 negative cases, tính `PositiveCaseRejectionRate` trên năm positive controls.
4. Trong tình huống câu 3, có bao nhiêu case khớp exact oracle nếu không có lỗi khác?
5. Nếu C13 và C14 đều không được phát hiện duplicate, có bao nhiêu exact oracle matches?
6. Tại sao `count(distinct order_id)=15` không có nghĩa chỉ có 15 testcase rows?
7. Nếu một case có ba issues mới độc lập, số failed documents và finding occurrences thay đổi theo cùng mức không?
8. `rule pass rate trên fixture` có thể dùng làm baseline phát hiện drift production không? Vì sao?

### Bài 8 — Privacy-negative test không dùng data thật

1. Dùng `t01@sample.test` (miền test dành riêng, ngoài allowlist) để thử privacy-domain gate có phù hợp không?
2. Nếu email không có ký tự `@` như `broken-address`, privacy-domain gate và email-format rule nên trả gì?
3. Một developer thêm `consumer@example.com` vào fixture chỉ để thử invalid-domain. Có cần thay bằng `sample.test` và no-egress guard không?
4. Vì sao regex scan không đủ để chứng minh không PII?
5. Một dynamic field tên giống mã tài khoản được sao chép từ production nhưng value đã đổi. Có còn nguy cơ không?
6. Nếu test runner dùng production database credentials nhưng generator tự tạo mọi rows, privacy/source gate có nên chấp nhận không?
7. Cần xử lý thế nào nếu CI artifact vô tình chứa API key?
8. Phân biệt HMAC/tokenization và invented sequential IDs về khả năng liên kết tới cá nhân.

### Bài 9 — CI/CD và xử lý lỗi

1. Viết các bước của pipeline kiểm thử từ source review đến final promotion gate.
2. Nếu CI trả `validator outcome=FAIL` cho C08 và `oracle=MATCH`, testcase CI PASS hay FAIL?
3. Nếu reference service bị timeout, có nên báo `UNKNOWN_CUSTOMER_ID` cho mọi row không?
4. Nếu CI test success nhưng artifact scan phát hiện secret, final gate nên ra sao?
5. Nếu kết quả actual có 11 issue occurrences nhưng sai mã reason ở một case, có được PASS không?
6. Khi thay đổi rule amount domain, nên làm gì với fixture/oracle versions?
7. Vì sao test jobs phải tránh publish vào production analytics/tickets?
8. Đề xuất một CI report ngắn có đủ source/privacy/behavior/fixture metrics nhưng không dump raw PII.

### Bài 10 — Bài toán thiết kế mở rộng

Giả sử bạn muốn kiểm thêm **accuracy theo bảng giá giả**, schema nested items và timeliness theo event arrival:

1. Tạo catalog fixture `SKU-SYN-A → 10000 VND` và order line giá11000. Rule/oracle mới là gì?
2. Trong nested JSON có hai items, lỗi quantity ở item thứ hai ghi location nào?
3. Nếu parent `items` là string, có nên phát lỗi `/items/1/quantity` không?
4. Nếu order source event bị nhận lại cùng version/payload, điều gì xảy ra với logical issue count?
5. Nếu source calendar có ngày lễ và SLA thay đổi, có thể dùng một max-age-days chung cho mọi source không?
6. Nếu cần kiểm distribution drift mà không dùng dữ liệu thật, hãy mô tả **hai phân bố giả** với sample sizes/cutoff/expected shift.
7. Nếu nhu cầu cuối cùng là kiểm một lỗi dữ liệu hiếm trong production, tại sao không nên copy nguyên record đó sang repo?
8. Liệt kê ít nhất mười fields trong fixture manifest + release evidence để bài test audit được.

## 15. Đáp án và lời giải

### 15.1. Bài 1 — Nguồn giả an toàn

1. **Không** thể gọi 100 rows production bỏ tên là “chắc chắn an toàn”: ngày/địa điểm/amount và quan hệ có thể là quasi-identifiers; còn có rủi ro linkage, duplicate records và source provenance.
2. Sinh ID/email/price từ schema mà không đụng người thật là **fully invented synthetic-from-scratch**, phù hợp logic tests trong bài.
3. Hash SHA-256 email thật vẫn có thể bị **dictionary/reversal by guessing** với tập email dự đoán được; hash cũng giữ tính liên kết nếu dùng cùng input. Không khẳng định anonymous.
4. Model được train trên rows thật có thể memorize điểm hiếm, cho phép membership/attribute inference; cần privacy evaluation, policy và quyền dùng training data.
5. Seed cố định giúp reproduce; **không** làm output anonymous nếu generator đã dùng dữ liệu thật.
6. API token và endpoint nội bộ là **security-sensitive**; privacy/security gate phải BLOCK/review, không lấy thiếu PII làm cớ PASS.
7. Không an toàn theo nguyên tắc test isolation: input giả vẫn có thể gây side effects/alert/log pollution. Dùng fake transport, test inbox hoặc sandbox và deny production access.
8. Synthetic-from-schema **không ánh xạ** khách hàng thật sang ID mới. Tokenization/pseudonymization thường bắt đầu từ người thật và có thể giữ mapping/tính liên kết; phải quản trị như dữ liệu có nguy cơ tái nhận dạng.

### 15.2. Bài 2 — Golden dataset

```text
Physical testcase rows:      16
Distinct case IDs:          16
Distinct business order IDs:15
PASS:                       C01..C05 (5)
FAIL:                       C06..C16 (11)
Expected issue occurrences: 11
Distinct reason codes:      10
```

Oracle:

| Case | Expected reason |
|---|---|
| C06 | `MISSING_CUSTOMER_ID` |
| C07 | `INVALID_SYNTHETIC_EMAIL` |
| C08 | `NON_POSITIVE_QUANTITY` |
| C09 | `NEGATIVE_UNIT_PRICE` |
| C10 | `TOTAL_MISMATCH` |
| C11 | `UNKNOWN_CUSTOMER_ID` |
| C12 | `STALE_EVENT` |
| C13 | `DUPLICATE_ORDER_ID` |
| C14 | `DUPLICATE_ORDER_ID` |
| C15 | `INVALID_CURRENCY` |
| C16 | `FUTURE_EVENT` |

C13 và C14 là **hai rows khác case ID nhưng cùng business order ID**; vì uniqueness rule được định nghĩa trên tập batch, **cả hai affected rows** đều bị báo. Một duplicate key group có thể có nhiều findings. 

C09 có `quantity×unit_price=2×(−5000)=−10000` đúng declared total, nên **arithmetic consistency không mismatch**; validity vẫn FAIL vì giá âm. C06 `customer_id=NULL` là **missing**, không phải một foreign key cụ thể tồn tại nhưng không có reference; reference check bị chặn theo prerequisite.

\[
\mathrm{NegativeCaseShare}
=\frac{11}{16}=68{,}75\%.
\]

Đây là tỷ lệ trong **fixture đã chủ đích cài nhiều lỗi**, không đại diện dữ liệu production.

### 15.3. Bài 3 — Thay một giá trị

Các ca độc lập:

| Thay đổi | Findings mới liên quan | Ảnh hưởng so với oracle gốc |
|---|---|---|
| C08 qty0→1, total vẫn0 | `TOTAL_MISMATCH`; **không còn** `NON_POSITIVE_QUANTITY`. | Case C08 **MISMATCH** (sai reason). |
| C08 qty0→1, total→5000 | C08 **PASS**. | Oracle gốc vẫn kỳ vọng FAIL ⇒ mismatch. |
| C09 price−5000→5000, total vẫn−10000 | `TOTAL_MISMATCH`; price validity PASS. | C09 mismatch. |
| C09 price→5000 và total→10000 | C09 **PASS**. | Oracle gốc mismatch. |
| C11 customer ID→C-SYN-011 | C11 **PASS**. | Oracle gốc mismatch. |
| C15 currency→VND | C15 **PASS**. | Oracle gốc mismatch. |
| C13 order ID→O-SYN-013 | C13 và C14 **không còn duplicate**. | Hai oracle entries C13/C14 mismatch. |
| Thêm C-SYN-999 vào customer reference fixture | C11 **không còn orphan**, trở thành PASS. | C11 mismatch; reference fixture đã bị làm sai bài kiểm thử. |

**Khi input thay đổi**, muốn test tiếp tục PASS thì phải tạo một **testcase/oracle mới được duyệt** hoặc restore fixture cũ; không xóa expected reason để che regression. Đặc biệt, nếu C08 qty đổi nhưng declared total không cập nhật, lỗi chuyển từ **quantity validity** sang **arithmetic consistency**, chứ không tự biến thành dữ liệu sạch.

### 15.4. Bài 4 — Ngày và cutoff

| Event date | Kết quả rule theo as-of cố định |
|---|---|
| 2026-12-03 | PASS, đúng lower bound. |
| 2026-12-02 | `STALE_EVENT`. |
| 2026-12-10 | PASS, đúng as-of. |
| 2026-12-11 | `FUTURE_EVENT`. |
| C12 = 2026-11-30 | `STALE_EVENT`. |
| C16 = 2026-12-12 | `FUTURE_EVENT`. |

`CURRENT_DATE` làm test **thay đổi kết quả theo ngày chạy**: cùng fixture có thể từ PASS chuyển sang STALE khi thời gian trôi qua. Một `event_date` trong miền hợp lệ cũng **chưa đủ** chứng minh arrival SLA: cần `event_time/ingested_at/processed_at`, timezone, source clock và SLA theo contract.

### 15.5. Bài 5 — Java

`SplittableRandom(SEED)` giúp sinh numeric baselines **có thể tái hiện** trong cùng generator/version; nó **không** bảo mật, không được dùng cho password/secret/auth tokens. C04 có `unit_price=0` để kiểm **positive boundary** của rule `price>=0`. Java tính `declaredTotal` **sau** khi mutate price/quantity để C08/C09 không thêm lỗi consistency ngoài oracle, rồi cố tình làm lệch total riêng C10.

Uniqueness rule cần biết toàn bộ `order_id` trong batch; nếu từng row tự đánh giá uniqueness riêng, C13/C14 có thể sai PASS. Đổi seed có thể đổi amounts, nhưng fault-injection policy vẫn tạo **5 PASS/11 FAIL với 11 expected findings** vì các giá trị random ở miền positive và phụ thuộc đã được xử lý.

Bỏ `DQ-ORDER-UNIQUE` khiến C13/C14 mất expected findings ⇒ **2 oracle mismatches**. Java dùng primitive `int quantity` nên không có trạng thái missing/null/type error để chấm; cần raw JSON/schema-stage hoặc nullable typed structure với presence flag cho cases đó. Kiểm `count(findings)=11` mà không kiểm case/rule/reason có thể bỏ sót trường hợp một finding mất và một finding sai thêm vào nhưng tổng vẫn 11.

### 15.6. Bài 6 — Hai loại trùng lặp

Hai retry receipts của C13 làm physical receipts:

\[
16+2=\boxed{18}.
\]

Nhưng distinct logical test events vẫn **16**. C13 và C14 cùng business order ID là **duplicate business key**. C13 và hai retries của chính C13 là **duplicate transport delivery** theo source event ID/version.

Sau dedupe transport đúng, còn **hai affected business-key rows (C13, C14)** và **một duplicate business-key group**. Nếu xử lý business-key dedupe trước uniqueness, hệ thống có thể loại một row và che cả lỗi uniqueness. Nếu issue ledger unique chỉ theo `reason_code`, nó sẽ gộp C13/C14 thành một finding, làm thiếu một expected occurrence.

Để tránh hai ticket sau crash/retry, giữ **stable logical issue key** và consumer idempotency, với unique/transactional inbox/outbox hoặc tương đương. **18 receipts không phải 18 đơn hàng logic**; đếm business effect phải sau khi giải thích source identity và retry.

### 15.7. Bài 7 — Metric đúng mẫu số

\[
\mathrm{FixturePositiveCaseShare}
=\frac{5}{16}=31{,}25\%.
\]

\[
\mathrm{FixtureNegativeCaseShare}
=\frac{11}{16}=68{,}75\%.
\]

\[
\mathrm{NegativeCaseDetection}
=\frac{11}{11}=100\%.
\]

Nếu C04 bị false FAIL nhưng các negative cases đúng:

\[
\mathrm{PositiveCaseRejectionRate}
=\frac{1}{5}=20\%.
\]

Khi chỉ có một false FAIL tại C04, exact oracle matches:

\[
\frac{15}{16}=93{,}75\%.
\]

Nếu C13/C14 không bị báo duplicate và các cases khác đúng:

\[
\frac{14}{16}=87{,}50\%.
\]

`COUNT(DISTINCT order_id)=15` vì C13/C14 cùng business key, **không** vì mất một testcase; tổng rows vẫn16. Một case có ba issues mới độc lập:

- Nếu trước đó là **positive case**, failed-case count có thể tăng **1**, issue occurrences tăng **3**.
- Nếu trước đó đã **FAIL**, failed-case count **không tăng**, issue occurrences tăng **3** (trừ khi lỗi cũ được thay thế).

**Không dùng tỷ lệ FAIL trong fixture làm production drift baseline**: số lỗi 11 được **thiết kế** để test, không phát sinh theo phân bố nguồn khách hàng.

### 15.8. Bài 8 — Privacy-negative cases

`t01@sample.test` là ví dụ từ một **test domain** nhưng nằm ngoài allowlist `example.invalid`, nên có thể dùng trong unit test **privacy-domain gate=BLOCK** mà không gửi network. `broken-address` thiếu `@` có thể đi qua một **fixture-source guard** được cấu hình cho phép malformed values test, nhưng phải FAIL **email-format rule**; không có nghĩa email này hợp lệ.

`consumer@example.com` là tên miền dành cho ví dụ nhưng **không thuộc allowlist hiện tại**; tốt hơn dùng input test-only đã kiểm soát, không có khả năng gửi thư, như `sample.test`. Trong mọi trường hợp, **deny egress**, không thử deliver tới một địa chỉ ngoài hệ thống test.

Regex chỉ có thể phát hiện một số dấu hiệu PII/secret, không chứng minh nguồn dữ liệu độc lập hoặc không có linkage/outliers. Dynamic field tên là mã tài khoản được copy từ production vẫn có thể rò rỉ **qua key**, dù value được thay. Nếu runner có production credentials, privacy/source gate phải **BLOCK/REVIEW** theo chính sách test, vì môi trường có quyền truy cập vượt nhu cầu và có thể lộ qua dependency.

Khi CI artifact chứa API key: chặn publish, giới hạn truy cập, xử lý incident, **rotate/revoke key nếu áp dụng**, kiểm log/cache/backup và sửa code/config đã lộ. HMAC/tokenization cần giữ secret/map và có thể liên kết tới cá nhân; invented sequential IDs **không bắt nguồn từ hồ sơ thật**, nên không có mapping ngược.

### 15.9. Bài 9 — CI/CD và sự cố

Trình tự đề xuất:

1. Review schema, fixture generator và oracle độc lập.
2. Scan code/config và xác minh không có production connector/data source.
3. Sinh fixture trong môi trường cô lập với seed/version/cutoff rõ.
4. Privacy/source preflight, allowlist/safe sink và no-egress enforcement.
5. Xác minh counts, IDs, expected ref fixture và artifact digest.
6. Chạy SQL/Java quality rules và lưu structured outcomes.
7. So exact case/rule/reason (có tính duplicate occurrences).
8. Chạy regression/metamorphic/boundary/interaction tests.
9. Privacy-scan CI outputs/logs/artifacts, áp retention.
10. Quyết định release theo privacy gate **và** behavior gate, ghi evidence/reviewer.

C08 có validator `FAIL/NON_POSITIVE_QUANTITY`, oracle `MATCH` ⇒ **CI testcase PASS**. Reference service timeout ⇒ dependent rule **NOT_EVALUATED** hoặc CI **BLOCKED_BY_ENVIRONMENT**, không tự gán `UNKNOWN_CUSTOMER_ID` cho tất cả. Artifact chứa secret ⇒ **BLOCK_PRIVACY** dù các DQ behavior tests xanh.

Actual có tổng11 nhưng sai reason một case vẫn **FAIL exact oracle**. Nếu rule domain thay đổi, cập nhật `rule_version,fixture_version,oracle_version` qua review chứ không chỉnh expected trong im lặng. Không publish test events vào production metrics/tickets để tránh làm sai báo cáo, tạo side effects hoặc tăng incident giả.

Báo cáo tối thiểu (không có raw payload):

```text
fixture=SYNTHETIC-QUALITY-011/v1
source_provenance=GENERATED_FROM_SCHEMA_ONLY
privacy_gate=PASS_IF_VERIFIED
environment=TEST_ISOLATED
test_cases=16
positive_cases=5
negative_cases=11
expected_findings=11
actual_findings=11
missing_findings=0
unexpected_findings=0
oracle_status=MATCH_IF_VERIFIED
ci_status=PENDING_UNTIL_RUN
```

**Không gán giá trị `PASS` khi chưa có tool thực thi/kiểm tra**. Trong bài, các numbers và statuses là expected values của ví dụ; hệ thống thật ghi evidence từ pipeline đã chạy.

### 15.10. Bài 10 — Mở rộng

**Accuracy fixture**:

```text
catalog fixture: SKU-SYN-A -> 10000 VND
order line:      SKU-SYN-A, observed_price=11000 VND
rule:            DQ-PRICE-REFERENCE
expected:        PRICE_REFERENCE_MISMATCH
reference:       catalog-fixture-v1/as_of=2026-12-10
```

Không dùng bảng catalog production và không giả đây là giá thị trường thật. Với nested JSON `items` array, quantity của phần tử thứ hai ở **`/items/1/quantity`** (0-based index). Nếu `items` là string, report **`/items EXPECTED_ARRAY`** và đánh dấu child-rule NOT_EVALUATED_DUE_TO_PARENT, không bịa lỗi `/items/1/quantity`.

Transport retry cùng event/version/payload không tăng logical issue count sau dedupe. Calendar/SLA khác theo ngày lễ, nguồn hoặc partition phải có **policy version và timezone cụ thể**; một max-age chung không đủ để đại diện mọi hợp đồng.

Ví dụ synthetic drift độc lập với negative-rule suite:

| Distribution | Qty=1 | Qty=2 | Qty=3 | Sample n |
|---|---:|---:|---:|---:|
| Baseline A | 70% | 20% | 10% | 2.000 |
| Shifted B | 30% | 40% | 30% | 2.000 |

Sử dụng hai seed và generator version được ghi nhận, thêm sampling tolerance, min-n và oracle detection threshold. Không tuyên bố **drift detector chắc chắn bắt đúng** trên mọi mẫu chỉ vì phân bố lý thuyết khác nhau; thực thi và kiểm false positives/negatives theo phương pháp được duyệt. Hai bộ này **không** phải sample production.

Không copy nguyên một rare production record sang repository: dù đổi email, outlier/quan hệ hiếm có thể dễ tái nhận dạng hoặc lộ bí mật. Thay bằng **invented edge case tương đương về loại logic** (ví dụ large values, unusual rounding, missing reference) theo requirement được phép mô tả.

Một fixture manifest đủ audit có thể chứa:

```text
fixture_id, fixture_version
generator_code_version, generator_artifact_digest
seed, prng_version
schema_id, schema_version
rule_set_id, rule_versions
reference_fixture_id, reference_fixture_version
as_of_date, timezone
expected_case_count, expected_issue_multiset
source_provenance_classification
privacy_policy_version, privacy_gate_result
isolated_environment_id, egress_policy
sink_stub_id, log_redaction_policy
run_id, run_timestamp, test_oracle_result
artifact_retention, owner, reviewer
```

Những fields có thể chứa internal metadata nhạy cảm (environment IDs, source refs, code links) vẫn cần quyền truy cập phù hợp. **Auditability không đồng nghĩa public accessibility**.

## 16. Checklist tạo dữ liệu giả lập có lỗi nhưng bảo vệ riêng tư

### 16.1. Nguồn và phân loại dữ liệu

1. **Không dùng production copy:** generator phát sinh từ schema/hợp đồng giả, không sample records thật.
2. **Provenance được chứng minh:** source code, source connectors, fixture version và approval rõ.
3. **Không nhầm pseudonymization với anonymization:** hash/token vẫn có thể liên kết tới cá nhân.
4. **Đánh giá rủi ro rare outliers:** không bê nguyên giá trị/thời gian/quan hệ đặc trưng của một record thật.
5. **Test identifiers hiển nhiên:** `O-SYN-...`, `C-SYN-...`, email `example.invalid`.
6. **Địa chỉ liên lạc không gửi được:** SMTP/SMS/payment/fulfillment qua stub, no external egress.
7. **Bảo vệ cả metadata:** tránh secrets, internal endpoints, tên khách hàng/tenant thật trong config/logs.
8. **Đúng mục đích và quyền:** dùng trong test namespace; TTL, ACL và retention được thiết lập.

### 16.2. Đúng về nội dung và injection

9. **Hợp đồng field/type rõ:** amount, currency, date, identity/reference scope.
10. **Positive baselines đủ mạnh:** có boundary PASS, không chỉ mọi case âm.
11. **Fault injection có chủ đích:** lý do FAIL được biết trước, không vô tình thêm lỗi phụ.
12. **Oracle độc lập:** không lấy actual findings làm expected.
13. **So đúng mã lỗi:** `case_id,rule_id,reason_code`, không chỉ boolean hoặc issue count.
14. **Biết khi nào không thể đánh giá:** dependency thiếu ⇒ NOT_EVALUATED, không bịa FAIL.
15. **Reference fixture độc lập:** orphan C-SYN-999 vẫn orphan, không derive ref từ input.
16. **Uniqueness đúng grain:** `case_id`, source event ID và business order ID là ba khóa khác nhau.
17. **Dedupe transport trước, kiểm business key sau:** retry không che duplicate order.
18. **Date/clock có cutoff cố định:** không dùng `CURRENT_DATE` trong golden tests tái lập.
19. **Decimal chính xác:** money dùng `numeric/BigDecimal` và domain rounding rõ.
20. **Quy tắc có version:** khi policy đổi, review fixture/oracle và lưu lịch sử expectation.

### 16.3. CI, privacy gate và vận hành

21. **Tách privacy gate với behavior gate:** cả hai phải đạt để promotion.
22. **Tắt quyền production:** test runner/account không đọc production hoặc gọi sink thật.
23. **Scan output/logs/artifacts:** giữ tối thiểu dữ liệu cần debug, redaction/TTL.
24. **Không tin scanner tuyệt đối:** kiểm nguồn sinh và data flow, không chỉ chuỗi trông giống PII.
25. **Khóa fixture manifest:** generator version, seed, digest, reference và rule versions.
26. **Kiểm counts đúng:** 16 cases, 15 business IDs, 5 clean, 11 negative, 11 issue occurrences.
27. **Kiểm exact oracle:** thiếu/thừa/sai reason phải fail, kể cả tổng issue count vẫn đúng.
28. **Tách test PASS và data PASS:** input cố ý FAIL có thể là testcase CI PASS.
29. **Không công bố fixture fail rate như production KPI:** negative cases được chủ đích phân bổ.
30. **Bảo vệ replay/side effects:** idempotency, stable source event keys và test-only outbox/sink.
31. **Quản trị incident:** nghi PII/secret ⇒ stop/block, secure evidence, remediation và approval.
32. **Kiểm coverage boundary/interaction:** missing/null, negative, FK, duplicate, dates, cross-field.
33. **Theo dõi môi trường và nguồn:** unavailable reference không phải lỗi dữ liệu.
34. **Không bỏ qua test limitations:** một bộ nhỏ không chứng minh đúng mọi edge cases hay không rò rỉ tuyệt đối.

### 16.4. Bốn câu hỏi tự kiểm

**Câu hỏi 1:** Có 16 testcase rows, 15 distinct order IDs và 11 expected findings. Có phải hệ thống đã làm mất một testcase?

**Đáp án:** không. C13 và C14 khác `case_id` nhưng có cùng `order_id` nhằm test uniqueness. Tất cả 16 testcases vẫn tồn tại.

**Câu hỏi 2:** C08 có quantity0 và validator báo `NON_POSITIVE_QUANTITY`. CI testcase của C08 PASS hay FAIL?

**Đáp án:** **CI PASS** nếu oracle kỳ vọng chính finding đó. Nhưng **data-quality outcome của C08 là FAIL**.

**Câu hỏi 3:** Fixture từ production đã băm email nhưng giữ địa điểm và timestamp hiếm. Có được đưa vào repo vì không thấy email thật không?

**Đáp án:** không mặc nhiên. Hash không bảo đảm anonymous, quasi-identifiers/outliers có thể liên kết ngược; phải có approved privacy process hoặc thay bằng invented data.

**Câu hỏi 4:** Hai bộ kiểm thử cùng tạo 11 findings nhưng một bên báo C10 FAIL `TOTAL_MISMATCH`, bên kia báo C10 `NEGATIVE_UNIT_PRICE`. Chúng có parity không?

**Đáp án:** không. **Count parity không phải oracle parity**; cần so chính xác case/rule/reason và version.

### 16.5. Tóm tắt quyết định triển khai

| Nếu cần | Hãy làm | Tránh |
|---|---|---|
| Unit tests cho rule | Invented positive baseline + deliberate mutations + oracle. | Trích actual rows sản xuất. |
| Test FK/accuracy | Reference fixture độc lập, có source/version/as-of. | Tạo expected từ chính bảng đang kiểm. |
| Test uniqueness | Hai logical events cùng business key, giữ case/event IDs riêng. | Dedupe theo business key trước rule. |
| Test replay | Tăng physical receipts nhưng giữ logical IDs và expected findings. | Đếm mỗi receipt là đơn hàng mới. |
| Test privacy boundary | Reserved domains, no egress, allowlist/scan/provenance. | Gửi email/payment giả qua production service. |
| Test drift | Hai synthetic distributions với size, seed, change oracle. | Lấy tỷ lệ FAIL của negative fixtures làm baseline. |
| CI promotion | Privacy source gate + exact behavior oracle + artifact review. | Đổi oracle cho xanh build hoặc bỏ privacy failure. |

**Ghi nhớ:** **Dữ liệu giả lập có lỗi phải sai đúng chỗ, và phải thực sự là dữ liệu giả.** Trong bài, 16 đơn hàng invented tạo **5 positive controls, 11 negative cases và 11 expected findings** mà không cần đọc một khách hàng hay giao dịch thật; SQL và Java 17 kiểm **đúng rule, đúng reason, đúng số lượng**. Nhưng một fixture chỉ an toàn khi **nguồn sinh, môi trường, network egress, log, artifact, retention và quyền truy cập** đều được kiểm soát. Hãy luôn tách **tính đúng của kiểm thử** khỏi **tính an toàn riêng tư** và không coi dữ liệu đã băm/mask hoặc mô hình sinh từ production là anonymous một cách mặc định. Đó là nền tảng để pipeline **DATA_QUALITY** kiểm thử được lỗi đầy đủ, hợp lệ, nhất quán, duy nhất và kịp thời mà không làm lộ dữ liệu nhạy cảm.
