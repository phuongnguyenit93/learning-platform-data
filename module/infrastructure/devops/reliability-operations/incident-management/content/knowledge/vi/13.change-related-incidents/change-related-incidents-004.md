# Kiểm tra tính tương thích của dữ liệu và schema trước rollback

Lúc 10:12, một bản phát hành mới của dịch vụ đặt hàng gây lỗi trên 20% giao dịch. Bản ứng dụng cũ còn sẵn trong registry và pipeline rollback chỉ mất vài phút. Nhưng trước khi nhấn nút, kỹ sư dữ liệu đặt câu hỏi: **“Từ khi phát hành bản mới, cơ sở dữ liệu đã được sửa schema và đã ghi các bản ghi theo định dạng mới. Bản cũ còn đọc và ghi đúng không?”**

Đây là khác biệt giữa **quay về phiên bản phần mềm cũ** và **khôi phục dịch vụ an toàn**. Một rollback có thể làm các Pod chuyển sang màu xanh, nhưng khiến đơn hàng bị mất trạng thái, hàng đợi không được xử lý, giao dịch bị ghi trùng hoặc dữ liệu mới bị đọc sai mà không sinh lỗi HTTP. Trong những hệ thống có thông tin tiền, số dư, đơn hàng, hồ sơ khách hàng hoặc nghĩa vụ tuân thủ, rủi ro này có thể nghiêm trọng hơn chính lỗi ban đầu.

Trong chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài học này tập trung vào năng lực xác nhận **tương thích schema, dữ liệu bền vững và hợp đồng giữa các thành phần trước khi rollback**. Đây là một phần thiết yếu của quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục, tới truyền thông khẩn, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc quan trọng:** Rollback ứng dụng chỉ nên thực hiện khi phiên bản được chọn có thể **đọc, diễn giải và ghi tiếp dữ liệu hiện tại một cách đúng đắn**, và những tác dụng phụ đã xảy ra được hiểu hoặc có kế hoạch xử lý an toàn. Có script “down migration” không tự chứng minh điều đó.

Các ví dụ về SQL, YAML, sơ đồ và thời điểm dưới đây là **tình huống học tập**, không phải dữ liệu production hay lệnh được phép thực thi trên hệ thống thực. Truy vấn ví dụ chủ yếu là chỉ đọc; thao tác thay đổi dữ liệu, schema, queue hoặc routing phải dùng runbook đã kiểm chứng và quyền theo chính sách.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **rollback mã ứng dụng, rollback cấu hình, rollback database schema, phục hồi dữ liệu từ backup và khôi phục toàn bộ nghiệp vụ**.
2. Xác định chiều tương thích đọc/ghi giữa **phiên bản cũ, phiên bản mới và dữ liệu đã phát sinh**; nhận diện tình huống mixed-version.
3. Đọc migration history, effective schema, format dữ liệu và version của message để xây **compatibility matrix** dựa trên trạng thái thực.
4. Nhận diện thay đổi có thể cản rollback: drop/rename cột, thay kiểu, enum mới, NOT NULL, default khác, khóa/unique, thay cách mã hóa, event schema, dữ liệu được chuyển đổi mất thông tin.
5. Đánh giá tiến độ backfill, index build, dual-write, replication, queue và các tác dụng phụ chưa hoàn tất.
6. Thiết kế kiểm tra **chỉ đọc**, thử nghiệm compatibility và các tiêu chí an toàn trước thao tác rollback.
7. Đưa quyết định rollback, fix-forward, feature flag, degraded/read-only mode hoặc phương án xử lý dữ liệu vào vòng Incident Command, với điều kiện dừng và người chịu trách nhiệm.
8. Xác minh khôi phục bằng **độ đúng dữ liệu và hành trình người dùng**, không chỉ bằng việc ứng dụng đã khởi động.
9. Viết runbook, decision log, postmortem và bài diễn tập giúp kiểm tra tương thích nhanh hơn trong incident tiếp theo.

## 2. Vì sao “deploy lại bản cũ” chưa đủ?

Một hệ thống dịch vụ luôn tồn tại ít nhất ba lớp trạng thái:

| Lớp | Ví dụ | Rollback ứng dụng có đưa lớp đó về trạng thái cũ không? |
|---|---|---|
| **Mã và cấu hình thực thi** | Binary v3, container image, feature flag, config | Có thể, nếu rollback/revert thực sự có hiệu lực ở mọi instance liên quan |
| **Schema và hợp đồng dữ liệu** | Bảng SQL, collection, enum, protobuf/JSON payload, index, API contract | Thường **không**; migration, event format hoặc hợp đồng khác có vòng đời riêng |
| **Dữ liệu và tác dụng phụ bền vững** | Giao dịch đã thanh toán, row đã sửa, event đã publish, email đã gửi, queue đã ack | **Không** tự đảo ngược; cần reconciliation, compensation hoặc phục hồi theo quy trình |

Một ứng dụng v2 có thể đã ghi trạng thái mới vào database. Nếu sau đó triển khai lại v1, v1 có thể:

- **Không khởi động:** query tham chiếu cột đã bị drop.
- **Không đọc được:** enum mới không được parser cũ hỗ trợ.
- **Đọc được nhưng hiểu sai:** giá trị mới bị map thành trạng thái mặc định.
- **Không ghi được:** constraint mới yêu cầu trường v1 không cung cấp.
- **Ghi được nhưng phá bất biến:** v1 tiếp tục tạo record theo quy tắc cũ, khiến dữ liệu mâu thuẫn với nghiệp vụ mới.
- **Lỗi trễ:** worker v1 chỉ gặp message mới sau khi queue được xử lý.
- **Đúng ở API nhưng sai ở nghiệp vụ:** HTTP 200 nhưng số dư, đơn hàng hoặc lịch sử ghi sai.

Điểm cần trả lời không chỉ là **“mã cũ chạy được không?”**, mà là **“mã cũ có phục vụ và bảo vệ dữ liệu hiện đang tồn tại đúng không?”**.

### 2.1. Rollback mã khác rollback schema và phục hồi dữ liệu

| Hoạt động | Thay đổi gì? | Kiểm tra an toàn quan trọng |
|---|---|---|
| **Redeploy artifact cũ** | Logic đọc/ghi, dependency, API behavior | Tương thích dữ liệu/schema/client và side effects |
| **Revert cấu hình** | Giá trị timeout, policy, flag, routing | Effective revision, TTL, ngữ nghĩa stateful và tác dụng phụ |
| **Down migration** | Cấu trúc database hoặc dữ liệu theo script ngược | Có mất thông tin, khóa, downtime, dữ liệu mới không tương thích? |
| **Restore backup / PITR** | Đưa dữ liệu về một mốc thời gian/phục hồi khác | RPO thực, giao dịch bị mất, event/outbox và hệ thống ngoài có đồng bộ? |
| **Reconcile/compensate** | Xử lý tác dụng phụ đã xảy ra, đưa nghiệp vụ về trạng thái chấp nhận được | Nguồn dữ liệu có thẩm quyền, idempotency, audit và quyền thao tác |
| **Fix-forward** | Phát hành code/config/schema mới để sửa mà giữ state hiện tại | Review, test, canary, đường dừng và kiểm chứng dữ liệu |

Đừng dùng từ “rollback” chung chung trên incident bridge. Hãy nêu chính xác **rollback cái gì, về revision nào và dữ liệu nào không tự quay lại**.

## 3. Ba chiều tương thích phải kiểm tra

Tương thích không chỉ là “database có cùng tên bảng”. Cần tách:

1. **Tương thích schema (structural compatibility):** bảng/cột/field, type, index, constraint, quyền, API truy vấn còn phù hợp để code chạy?
2. **Tương thích giá trị và ngữ nghĩa (data/semantic compatibility):** code cũ có hiểu các giá trị, trạng thái, đơn vị, kiểu mã hóa, ý nghĩa default và thứ tự chuyển trạng thái mới?
3. **Tương thích đọc–ghi trong thời gian chuyển tiếp (read/write compatibility):** bản cũ có đọc được dữ liệu bản mới tạo, bản cũ có ghi dữ liệu mà bản mới/các consumer khác xử lý đúng, và hai phiên bản có thể cùng tồn tại không?

### 3.1. Ma trận reader–writer

Giả sử phiên bản A là bản trước, B là bản mới; schema S1 là trước migration, S2 là sau migration.

| Reader/Writer đang chạy | Dữ liệu do A tạo (định dạng cũ) | Dữ liệu do B tạo (định dạng mới) |
|---|---|---|
| **A đọc** | Thường đã được kiểm chứng trước release, vẫn phải kiểm tra S2 | **Điểm chặn rollback hay gặp**: enum/type/meaning mới |
| **B đọc** | Phải hỗ trợ trong giai đoạn chuyển tiếp | Cần bảo đảm theo contract mới |
| **A ghi** | Có thể vi phạm constraint của S2 hoặc tạo record thiếu trường mới | Có thể làm hỏng quy tắc chuyển trạng thái do B thiết lập |
| **B ghi** | Có thể tương thích nếu dual-write/expand | Phải bảo đảm đúng tính chất nghiệp vụ |

Ma trận là **khung câu hỏi**, không suy ra mọi ô đều hợp lệ. Trạng thái thực có thể là A + S2, B + S2, mixed A/B + S2, hoặc B đang ở giữa backfill. Phải thử tổ hợp **sẽ thực sự tồn tại nếu rollback**.

### 3.2. Backward và forward compatibility — cần nói rõ hướng

Trong lĩnh vực schema/event, thuật ngữ “backward compatible” và “forward compatible” đôi khi được dùng khác nhau theo góc nhìn reader hay writer. Tránh dùng hai nhãn này một mình mà không chỉ định:

- **New-reader/old-data:** B đọc dữ liệu A đã viết.
- **Old-reader/new-data:** A đọc dữ liệu B đã viết.
- **Old-writer/new-schema:** A ghi vào S2 mà không vi phạm constraint/bất biến.
- **New-writer/old-reader:** B tạo payload mà consumer A còn chạy xử lý được.

Đối với rollback về A sau khi B đã ghi dữ liệu, **old-reader/new-data** và **old-writer/new-schema** đặc biệt quan trọng. Một bài test chỉ chứng minh B đọc được dữ liệu A **không đủ** cho rollback A.

### 3.3. Mixed-version là trạng thái bình thường trong rollout

Rolling release có thể có A và B phục vụ đồng thời. Nếu một worker A xử lý message B và một API B ghi database S2, những đường tương thích khác nhau cùng hoạt động. Bài test “A chạy trên S1” và “B chạy trên S2” không kiểm tra được trạng thái **A/B cùng chạy trên S2 với dữ liệu A/B cùng tồn tại**.

Vì thế, mọi kế hoạch rollback nên có một **ma trận version skew**: trong cửa sổ chuyển tiếp, thành phần nào chạy phiên bản nào, đọc/ghi kho dữ liệu nào và trạng thái nào bắt buộc phải hỗ trợ.

## 4. Phạm vi schema rộng hơn database SQL

Một hệ thống hiện đại có nhiều hợp đồng dữ liệu:

| Tầng | “Schema/contract” ở đây là gì? | Rủi ro sau rollback |
|---|---|---|
| **Relational database** | Table, column, type, constraint, key, index, view, trigger, stored procedure | Query lỗi, default sai, constraint chặn ghi |
| **Document/NoSQL database** | Field JSON, trạng thái, type thực, index, validation, partition key | Bản cũ hiểu sai field mới hoặc không truy vấn được tài liệu |
| **Message bus/queue** | Avro/Protobuf/JSON schema, event version, headers, ordering | Consumer cũ không parse được payload hoặc xử lý trùng |
| **API/client** | Request/response contract, enum, optionality, version negotiation | Client mới gọi API bản cũ hoặc gửi giá trị không hỗ trợ |
| **Cache/session** | Serialization format, key convention, TTL, version tag | Cache cũ/mới đọc sai; session không hợp lệ |
| **Search/index** | Index mapping, tokenization, document version | API đúng nhưng tìm kiếm trả thiếu/sai kết quả |
| **Object storage/data lake** | File layout, parquet schema, partitioning, encoding | Batch reader cũ bỏ cột, lỗi type hoặc đọc nhầm phân vùng |
| **Analytics/ETL** | Data contract, job checkpoint, downstream report schema | Số liệu đối soát sai, batch không tái chạy được |
| **External systems** | Business transaction status, payment/webhook contract, idempotency key | Side effect đã phát sinh không thể “undo” bằng redeploy |

Đừng chỉ hỏi DBA “schema đã rollback chưa?”. **Service owner, producer/consumer owner, payment operations, platform và support** có thể nắm những hợp đồng khác ảnh hưởng hành trình người dùng.

## 5. Ghi lại dòng thời gian dữ liệu trước khi chọn rollback

Một lỗi đánh giá phổ biến là lấy thời điểm release làm mốc rollback mà không biết migration/data change đã bắt đầu và kết thúc khi nào.

| Mốc | Câu hỏi cần chứng minh |
|---|---|
| **Migration authored/reviewed** | Script và giả định tương thích đã được review? |
| **Migration applied/start** | DDL/DML nào bắt đầu, transaction/checkpoint nào đã chạy? |
| **Schema effective** | Schema nào thực sự hiển thị cho các kết nối/replica? |
| **Application version exposure** | Những request và worker nào đã chạy B? |
| **First new-data write** | Từ khi nào đã có bản ghi B tạo mà A có thể không hiểu? |
| **Backfill progress** | Bao nhiêu dòng/partition đã chuyển, cách đánh dấu checkpoint? |
| **Constraint enforcement** | NOT NULL/unique/foreign key đã thực sự bật? |
| **Impact start/detected** | Người dùng bắt đầu chịu tác động và được phát hiện khi nào? |
| **Decision checkpoint** | Dữ kiện tại thời điểm cân nhắc rollback đang đầy đủ mức nào? |

### 5.1. Timeline giả định

~~~text
09:00  Expand schema: add new nullable field, keep old field
09:05  Application B canary begins writing both fields
09:12  B writes first record with a new payment-state enum
09:16  Backfill job starts converting historical records
09:19  Checkout failure rate increases in canary
09:23  On-call acknowledges and IC declares incident
09:26  Rollback A proposed; old-reader/new-enum test not yet available
09:29  Data Owner confirms A rejects the new enum
09:31  Pause B promotion; activate approved safe mitigation
~~~

Ở 09:26, “chỉ mới canary” **không chứng minh không có dữ liệu mới**. Một giao dịch được B ghi từ 09:12 có thể tồn tại lâu dài sau khi canary bị dừng.

### 5.2. Phân biệt event time và ingest time

Một migration log được ingest lúc 09:25 có thể đại diện thao tác xảy ra từ 09:11. Đồng hồ giữa database, queue, CI/CD và service có thể lệch. Khi đưa ra kết luận, ghi timestamp có timezone, nguồn và mức chắc chắn; không suy nguyên nhân chỉ từ thứ tự trên một dashboard.

## 6. Các thay đổi schema nguy hiểm cho rollback

### 6.1. Drop hoặc rename cột/bảng

Nếu A truy vấn trường old_status còn S2 đã đổi thành lifecycle_state rồi drop old_status, A có thể lỗi ngay. Nguy hiểm hơn: nếu có view tương thích nhưng dữ liệu không còn cùng ý nghĩa, A có thể trả kết quả sai dù câu SQL vẫn chạy.

**Kiểm tra:** có cột/view tương thích, dữ liệu backfill đủ, code path A có đọc/ghi cả trường cũ và mới, các trigger bảo đảm gì?

### 6.2. NOT NULL và default

Giả sử S2 thêm cột currency NOT NULL nhưng A không cung cấp currency khi insert. Nếu không có default phù hợp, write từ A bị từ chối. Nếu có default USD, A có thể ghi “thành công” nhưng **sai tiền tệ** với khách hàng VND. Khả năng insert không lỗi chỉ là **tương thích cấu trúc**, chưa chứng minh nghiệp vụ đúng.

**Kiểm tra:** cột bắt buộc, default, trigger, business rule và các luồng insert/update từ A.

### 6.3. Enum hoặc state machine mới

B tạo trạng thái PAYMENT_PENDING_REVIEW; A chỉ biết PAID/FAILED. Có ba rủi ro:

- Parser A từ chối enum, tạo lỗi.
- Parser A map thành FAILED, **đánh giá sai giao dịch**.
- A ghi đè giá trị mới bằng state cũ, khiến mất dấu đối soát.

**Kiểm tra:** nơi định nghĩa enum (SQL, code, JSON, Protobuf), dữ liệu đã ghi mang state mới, phép chuyển trạng thái, fallback hợp lệ và hành vi khi gặp unknown value.

### 6.4. Thay đổi type, precision và đơn vị

| Thay đổi | Khả năng lỗi |
|---|---|
| DECIMAL(12,2) sang DECIMAL(18,4) | A làm tròn tiền sai hoặc overflow khi cast |
| String amount sang integer minor units | Đọc 12345 như 12.345 hay 123,45 tùy đơn vị |
| UTC timestamp sang local time string | Sai timezone, hạn hoặc thứ tự sự kiện |
| BIGINT ID sang UUID | Parser, key, index và liên kết thất bại |
| Nullable thành required | Đọc bản ghi cũ thiếu trường hoặc ghi A thiếu giá trị |
| JSON object sang mảng có version | A parse sai hoặc bỏ chi tiết |
| Giá trị plain sang encrypted/tokenized | A không có khóa/quyền hoặc dùng cách giải mã cũ |

**Kiểm tra:** type thực, range dữ liệu mới, converter, làm tròn/đơn vị, timezone, Unicode và tính đúng nghiệp vụ. Thử với **giá trị biên**, không chỉ một record mẫu thuận lợi.

### 6.5. Khóa, index và ràng buộc uniqueness

Một migration tạo unique constraint mới có thể làm các yêu cầu ghi của A bị từ chối; thay khóa định danh hoặc partition key có thể khiến A tìm sai record. Index có thể không thay ngữ nghĩa dữ liệu nhưng việc build index đang chạy có thể chiếm I/O/lock, tạo tác động trong rollback.

**Kiểm tra:** unique/foreign key/check constraints, key generation, partitioning, index state, query plan và tình trạng khóa nếu ảnh hưởng tính sẵn sàng.

### 6.6. Trigger, stored procedure, computed field và policy

Schema nhìn qua có vẻ giống trước, nhưng trigger mới có thể ghi thêm lịch sử giao dịch hoặc thay default; row-level security có thể thay quyền đọc; stored procedure mới có signature khác. Code A chạy lại vẫn gặp hành vi S2 mới.

**Kiểm tra:** behavior của database object và quyền hiệu lực, không chỉ danh sách tên cột.

## 7. Dữ liệu đã ghi quan trọng hơn việc có script down migration

Một down migration có thể khôi phục hình dạng schema nhưng **không tái tạo thông tin đã mất hoặc đảo ngược external side effects**.

### 7.1. Các ví dụ chuyển đổi mất thông tin

- Gộp first_name và last_name thành display_name, rồi drop hai cột gốc: không chắc tách chính xác lại được.
- Chuyển timestamp có offset thành ngày, làm mất giờ và timezone.
- Rút DECIMAL chính xác thành FLOAT, mất một phần độ chính xác.
- Map nhiều state khác nhau thành một state chung, không có đường suy ngược.
- Loại bỏ trường “chưa cần” nhưng consumer cũ vẫn dựa vào đó.
- Chuyển mã đối tượng và xóa bảng mapping, mất liên kết tới hệ thống khác.

Nếu không có thông tin gốc/bản sao và thủ tục kiểm chứng, chạy “down” có thể **gây mất dữ liệu lớn hơn lỗi phần mềm**.

### 7.2. “Down migration chạy thành công” chưa chứng minh nghiệp vụ đúng

Một script có thể hoàn tất không lỗi nhưng:

1. Một số giá trị mới bị cắt hoặc thay bằng default.
2. Đối soát với provider không khớp.
3. Dữ liệu bị đưa về trạng thái trước khiến event đã phát ra ngoài không còn tương ứng.
4. Backfill đảo chiều chỉ xử lý một phần partition.
5. Phiên bản A khởi động được nhưng các request hiếm mới đi qua đường lỗi.

Phải xác định **invariants và kiểm chứng hậu điều kiện** trước khi nhận xét script an toàn.

## 8. Expand–migrate–contract để giữ đường rollback

Một mô hình phát triển schema có kiểm soát là **expand → migrate → switch → contract**. Không phải mọi thay đổi đều áp dụng được nguyên xi, nhưng mục tiêu là **không buộc application và dữ liệu cùng đổi theo một bước không thể đảo ngược**.

~~~mermaid
flowchart TD
    A["S1 + App A ổn định"] --> B["EXPAND: thêm cấu trúc tương thích"]
    B --> C["App A và B có thể cùng chạy trên S2 mở rộng"]
    C --> D["MIGRATE: backfill/dual-write có kiểm chứng"]
    D --> E["SWITCH: chuyển hành vi bằng flag và guardrail"]
    E --> F{"Hết phụ thuộc vào A? Dữ liệu đã đối soát?"}
    F -- "Chưa" --> D
    F -- "Có" --> G["CONTRACT: bỏ cấu trúc cũ qua change riêng"]
    B -. "Đường rollback A còn khả thi nếu được test" .-> C
~~~

### 8.1. Ví dụ đổi trường trạng thái đơn hàng

**Trạng thái ban đầu:** A đọc orders.status.

**Expand:** thêm orders.lifecycle_state cho B; giữ status còn được cập nhật đúng cho A nếu business semantics cho phép.

**Migrate:** backfill lifecycle_state từ dữ liệu cũ; kiểm tra số lượng và mapping; nếu cần dual-write, chỉ có **một nguồn sự thật rõ** và quy tắc giải quyết xung đột.

**Switch:** B bắt đầu đọc lifecycle_state; canary với SLI và phép đối soát. Nếu rollback A, status vẫn phải đủ đúng để A tiếp tục.

**Contract:** khi A không còn được sử dụng và dữ liệu đã được kiểm chứng, mới loại bỏ trường cũ ở một thay đổi tách biệt.

### 8.2. Cảnh báo về dual-write

Dual-write không miễn phí. Hai thao tác ghi có thể thành công một phần, thứ tự khác nhau hoặc gây vòng lặp đồng bộ. Nếu không có transaction bao trùm hoặc cơ chế outbox/reconciliation, data drift có thể xuất hiện. Cần định nghĩa:

- Trường nào là **source of truth** ở từng pha.
- Khi một trong hai write thất bại phải làm gì.
- Cách phát hiện mismatch, backfill lại và xử lý thứ tự.
- Khi nào ngừng dual-write và đã chứng minh consumer cũ không còn dùng dữ liệu cũ chưa.

Không tuyên bố “có dual-write nên rollback chắc chắn an toàn” khi chưa kiểm chứng trạng thái đồng bộ thực.

### 8.3. Compatibility window cần được nêu rõ

Một hệ thống có thể bảo đảm A/B tương thích trong 24 giờ sau rollout hoặc tới khi migration contract hoàn tất. Đây là **chính sách thiết kế và thử nghiệm của hệ thống**, không phải khoảng thời gian chuẩn áp dụng mọi nơi. Trong incident, kiểm tra cửa sổ thực còn mở hay đã hết.

## 9. Dữ liệu trộn và phiên bản đang cùng tồn tại

Khi rollback diễn ra trong rolling deployment, không phải tất cả instance chuyển phiên bản cùng lúc. Có thể xuất hiện:

~~~text
Ingress
  ├── 60% App A (old version) ---> DB schema S2
  └── 40% App B (new version) ---> DB schema S2
                                  | 
                                  +--> queue payloads from A and B
                                  +--> cache/session objects from A and B
~~~

Các luồng cần thử gồm:

- A đọc record do B ghi.
- B đọc record do A vừa ghi sau rollback bắt đầu.
- A và B cùng cập nhật một đối tượng theo version/concurrency policy.
- Consumer A nhận event của B.
- Consumer B nhận event của A.
- Client mới gọi server A.
- Session/cache do B tạo được server A tiếp tục.

Nếu chỉ test **A trên dữ liệu cũ trong staging**, những đường lỗi trên vẫn chưa được bảo đảm.

### 9.1. Kế hoạch “không có ghi trùng”

Đối với một bản ghi có state machine, cả A và B có thể cạnh tranh cập nhật. Cần kiểm tra optimistic locking, transaction isolation, compare-and-set, event ordering hoặc cơ chế nhất quán khác được thiết kế. Có thể cần giảm phạm vi viết, tạm khóa một nhánh, drain worker hoặc đưa dịch vụ về chế độ chỉ đọc để bảo vệ dữ liệu trước rollback.

### 9.2. Không tự suy mẫu số 100% healthy

Sau khi chuyển traffic khỏi B, số lỗi ở B có thể về 0 vì **không còn request**. Phải xem tổng traffic, success SLI của người dùng, tỷ lệ lỗi ở ingress/client và giao dịch thực hiện đúng; không coi mất mẫu đo là phục hồi.

## 10. Phương pháp kiểm tra trước rollback: năm cổng an toàn

Đặt các câu hỏi theo thứ tự để giảm thời gian mất cho những việc không thay đổi quyết định.

### Cổng 1 — Xác định chính xác trạng thái hiện tại và mục tiêu

- Artifact nào đang chạy (digest/version), tại vùng/tenant nào?
- Revision schema **đã áp dụng thật**, không chỉ “migration đã merge”?
- Dữ liệu nào đã được B ghi hoặc chuyển đổi?
- Thực tế còn bao nhiêu instance A/B và worker/job nào đang chạy?
- Muốn rollback về artifact A, config cũ hay đồng thời đổi dữ liệu?

### Cổng 2 — Tính tương thích cấu trúc và ngữ nghĩa

- A có query/field/type/constraint hợp lệ với S2?
- A hiểu những enum và trạng thái do B ghi?
- A ghi được vào S2 mà không vi phạm integrity?
- Dữ liệu có format mới/đơn vị mới/khóa mới?
- Các hợp đồng API/event/cache còn tương thích?

### Cổng 3 — Đánh giá side effects và tiến trình đang diễn ra

- Migration/backfill đã tới checkpoint nào; có thể dừng an toàn?
- Có giao dịch, queue message, outbox, webhook hoặc external payment trạng thái chưa rõ?
- Có nguy cơ replay/duplicate write sau khi A chạy lại?
- Những nguồn ghi nào có thể hoạt động đồng thời khi rollback?

### Cổng 4 — Quyền và phương án phục hồi khi thao tác sai

- Người thực hiện có quyền; Data Owner/security authority cần xác nhận gì?
- Có test compatibility và canary chạy với data representative?
- Nếu rollback thất bại, có đường dừng/roll-forward/degrade không?
- Backup/restore point, replication và audit có đáng tin trong tình huống này?

### Cổng 5 — Phép kiểm chứng sau thay đổi

- SLI, synthetic check, traffic và journey nào phải đạt?
- Invariants về tiền, trạng thái đơn, số lượng record hoặc đối soát nào phải đúng?
- Queue/DLQ, cache, backlog, replication và TTL cần quan sát bao lâu?
- Khi nào có thể nói mitigated, restored; những việc gì phải bàn giao?

> **Safety gate:** Nếu chưa có bằng chứng rằng rollback đáp ứng một điều kiện bắt buộc về tính đúng dữ liệu, không nên vượt qua bằng suy đoán. Chọn mitigation an toàn khác hoặc gọi người có thẩm quyền, song song kiểm tra khả năng rollback.

## 11. Dùng bảng compatibility matrix làm đầu ra điều tra

| Thành phần/trạng thái | Hiện tại sau vB | Nếu chạy lại vA | Bằng chứng cần có | Kết luận sơ bộ |
|---|---|---|---|---|
| Bảng orders | S2 thêm lifecycle_state, giữ status | A vẫn dùng status | Schema inspect và test insert/read A | Có thể tương thích nếu status được duy trì đúng |
| Bảng payments | Enum PENDING_REVIEW mới | A chỉ biết PAID/FAILED | Query data + parser/state-machine test A | **Chưa đạt** |
| Migration M17 | Backfill 65%, đang chạy | A có thể thấy dữ liệu hỗn hợp | Checkpoint, invariant và test A đọc từng pha | **Chưa đạt** |
| Event stream | Payload v2 đã publish | Consumer A chỉ biết v1 | Registry contract test, sample event thực | **Chưa đạt** |
| Cache session | B ghi object version 2 | A đọc version 1 | Read compatibility/eviction plan | Cần kiểm chứng |
| Provider ledger | Có giao dịch client timeout | A có thể retry | Idempotency + reconciliation | Cần owner |
| Read-only endpoint | Output format không đổi | A đọc S2 | Synthetic/contract test | Có cơ sở đạt |

Bảng không phải công cụ chấm điểm cộng/trừ. **Một ô không đạt về tính đúng dữ liệu có thể chặn rollback**, dù sáu ô khác đạt. Phải ghi rõ quyền quyết định và phương án thay thế; không dùng “đại đa số xanh” để đánh đổi dữ liệu nghiêm trọng.
## 12. Kiểm tra migration history và trạng thái thực tế

**Migration history không đồng nghĩa trạng thái schema đã phù hợp với rollback.** Nhiều framework có bảng theo dõi migration, nhưng các công việc ngoài framework, thao tác console, job backfill hoặc thay đổi do controller có thể không hiện đầy đủ.

### 12.1. Những thông tin cần thu

| Hạng mục | Câu hỏi | Nguồn có thể dùng |
|---|---|---|
| **Migration version** | Bản migration nào đã được ghi nhận applied? | Migration tracking table/tool, deployment record |
| **Effective schema** | Cột, type, index, constraint và procedure nào thực sự tồn tại? | Read-only metadata, catalog view |
| **In-flight DDL** | Có index build, alter table, lock hay bước đang chờ? | Database operation/lock metrics, audit |
| **Backfill progress** | Đã xử lý tới partition/checkpoint nào? | Job progress, checkpoint table, metrics |
| **Version skew** | A/B đang phục vụ cùng dữ liệu không? | Runtime version labels, service discovery |
| **Data shape** | Đã có record dùng field/enum/encoding mới? | Aggregate data profiling, mẫu được phép |
| **External side effects** | Giao dịch đã gửi provider, event đã publish? | Outbox, transaction ledger, audit |
| **Replication** | Replica nào đã nhận DDL/DML, lag ra sao? | Replication health/status theo DB |
| **Backup/recovery** | Có điểm phục hồi kiểm chứng không, khôi phục sẽ mất những thay đổi nào? | Backup catalog, restore drill, RPO assessment |

Ghi **thời gian, nguồn, môi trường và người kiểm tra** cho từng dữ kiện quan trọng. Nếu số đo đến trễ hoặc không có quyền truy cập, ghi rõ thay vì điền “OK” từ giả định.

### 12.2. Phân biệt migration đang chạy với migration đã hoàn tất

Một thao tác backfill có thể đã ghi hàng triệu record rồi mới dừng vì lỗi. Việc bảng theo dõi migration chưa đánh dấu “completed” **không có nghĩa chưa có thay đổi dữ liệu**.

Cần biết:
- Đơn vị xử lý (record, batch, partition, shard).
- Checkpoint bền vững nào đã được commit.
- Có cách phân biệt record đã chuyển và chưa chuyển không.
- Có phải thao tác idempotent để tiếp tục an toàn không.
- Có điều kiện khóa/đồng thời khi rollback application không.
- Nếu tạm dừng, consumer/API nào vẫn đọc hoặc ghi dữ liệu đang chuyển?

Một lựa chọn an toàn có thể là **giữ A/B ở trạng thái tương thích, cho job đạt checkpoint nhất quán, rồi mới chọn đường giảm thiểu**. Không tự kill migration chỉ để “freeze tất cả”.

## 13. Kiểm tra chỉ đọc: dữ liệu nào thật sự hữu ích?

Mục tiêu của preflight trong incident là **thu thông tin đủ để quyết định**, không phải chạy quét toàn database gây thêm tải.

### 13.1. Ví dụ catalog PostgreSQL — chỉ đọc

Các truy vấn dưới đây **minh họa cho PostgreSQL** và giả định schema public; đối chiếu phiên bản, quyền, tên bảng và chính sách trước khi dùng. Không phải mọi database cung cấp catalog tương tự.

~~~sql
-- Các cột và kiểu hiện đang tồn tại trong bảng payments.
SELECT
    column_name,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'payments'
ORDER BY ordinal_position;
~~~

Kết quả có thể cho biết một cột bị drop/rename, type khác hoặc NOT NULL. Nhưng **không chứng minh các giá trị trong cột phù hợp với parser và business rules của A**.

~~~sql
-- Các constraint thuộc bảng payments.
SELECT
    conname,
    contype,
    convalidated
FROM pg_catalog.pg_constraint
WHERE conrelid = 'public.payments'::regclass
ORDER BY conname;
~~~

Kiểm tra thêm index, trigger, view, stored procedure hoặc row-level security nếu code A phụ thuộc. Không dùng catalog query để thay thế phép thử hành vi nghiệp vụ.

### 13.2. Kiểm tra giá trị enum mới mà không xem dữ liệu cá nhân

Nếu có bảng payments và cột state, một truy vấn tổng hợp theo state có thể cho biết đã có dữ liệu mới. Trong production lưu lượng cao, dạng GROUP BY có thể đắt; ưu tiên metric/aggregate có sẵn, replica thích hợp hoặc phép lấy mẫu được DB owner chấp thuận.

~~~sql
-- Ví dụ logic trên môi trường thử hoặc tập dữ liệu giới hạn.
-- Trong production phải đánh giá chi phí query và quyền trước.
SELECT state, COUNT(*) AS record_count
FROM payments
WHERE created_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 10:00:00+07'
GROUP BY state
ORDER BY state;
~~~

Nếu tìm thấy state chưa có trong A, đó là một **dấu hiệu chặn rollback cần xử lý**, không phải lý do tự cập nhật state về FAILED. Phải xác định nghĩa nghiệp vụ của trạng thái mới và phương án hỗ trợ.

### 13.3. Tránh tác động thêm khi tra cứu

- Ưu tiên dashboard, metrics và metadata có sẵn trước truy vấn quét bảng lớn.
- Không chạy DDL/DML trong giai đoạn “kiểm tra chỉ đọc”.
- Không copy customer ID, token, số thẻ, thông tin nhận dạng hoặc nội dung tài chính ra kênh incident chung.
- Xem tác động của COUNT, JOIN, ORDER BY trên bảng rất lớn; cần DB owner đánh giá read replica, statement timeout hoặc sampling thích hợp.
- Khi query trả về ít hoặc không dữ liệu, kiểm tra quyền, bộ lọc, replication lag và tính đầy đủ telemetry trước khi kết luận.
- Lưu ý chức năng database và SQL dialect khác nhau; không sao chép trực tiếp các lệnh minh họa sang MySQL, SQL Server, Oracle hoặc hệ thống NoSQL.

### 13.4. Điều tra diff giữa schema S1 và S2

So sánh phải dựa trên **schema phiên bản A đã chạy ổn định** với **schema thực đang có**, không so nhánh Git hiện tại với artifact chưa chắc được deploy. Những thứ cần đưa vào diff:

1. Object được thêm/đổi/xóa.
2. Data types và enum definitions.
3. Column nullability/default và check/unique/foreign-key constraints.
4. Trigger, view, stored procedure, database permission và policy.
5. Migration DML đã thay đổi record.
6. Thông tin hạ tầng, collation và cách đánh chỉ mục nếu ảnh hưởng hành vi.
7. Phụ thuộc ngoài SQL: queue/event/cache/API.

Đừng chỉ nhìn “migration có DOWN tương ứng”. Cần kiểm tra **số liệu dữ liệu đã được tạo sau migration** và nghĩa của giá trị mới.

## 14. Compatibility test: thử đúng trạng thái sẽ tồn tại sau rollback

Thử nghiệm có giá trị khi mô phỏng ít nhất ba thứ: **phiên bản ứng dụng A**, **schema S2** và **dữ liệu đại diện đã được B ghi**.

### 14.1. Bộ kiểm thử tối thiểu

| Test | Đầu vào | Điều phải chứng minh |
|---|---|---|
| **Old reader – old data** | A + S2, record lịch sử | A vẫn đọc đúng record cũ |
| **Old reader – new data** | A + S2, record B vừa tạo | A hiểu đầy đủ giá trị và trạng thái mới |
| **Old writer – new schema** | A + S2, yêu cầu ghi hợp lệ | A ghi đúng, không bị constraint mới chặn |
| **Mixed writers** | A và B cùng cập nhật đối tượng | Không lost update, trùng trạng thái hoặc vi phạm invariant |
| **Consumer compatibility** | Consumer A đọc event B | Parse đúng, xử lý idempotent, không thất lạc |
| **Client/server contract** | Client mới gọi API A | Endpoint, request/response và auth vẫn hợp lệ |
| **Cache/session** | Cache hoặc session B tạo, A đọc | Không ghi sai hoặc tạo vòng lỗi |
| **Failure/retry** | Request timeout rồi backend hoàn thành trễ | Không tạo side effect trùng và có reconciliation |
| **Boundary values** | Enum lạ, NULL, maximum length, timezone, số lớn | Không lỗi im lặng hoặc thay giá trị sai |

Không cần lập một môi trường giống hệt production với toàn bộ dữ liệu nhạy cảm; có thể sử dụng **dữ liệu tổng hợp/synthetic đã che dữ liệu nhạy cảm**, đủ đại diện cho định dạng và trạng thái rủi ro. Tuy nhiên, phải nhận diện các yếu tố production mà môi trường test không mô phỏng được.

### 14.2. Một kịch bản test dạng Given–When–Then

~~~text
Given:
  Database schema S2 is active.
  A payment record written by version B has state PENDING_REVIEW.
  Application version A is the rollback candidate.

When:
  A reads the payment and receives a retry request.

Then:
  A must not misclassify the payment as FAILED.
  A must not issue an irreversible duplicate charge.
  A must return or preserve an explicitly safe "unknown/pending" path,
  or rollback must be rejected as incompatible.
~~~

Kịch bản có thể được kiểm thử trong môi trường cô lập bằng record giả định. Nếu A không có nhánh xử lý trạng thái mới, **test phải fail và chặn rollback**, không gộp trạng thái thành một giá trị gần đúng để “đạt test”.

### 14.3. Hợp đồng tương thích phải kiểm tra cả chiều ghi

Một số team chỉ test A có đọc được S2. Nhưng sau rollback, A tiếp tục ghi record; B, hệ thống báo cáo hoặc các consumer khác còn chạy có thể phụ thuộc trường mới. Cần test **A viết vào S2 → B/consumer mới đọc đúng**, hoặc có cơ chế bổ sung dữ liệu tương thích mà không làm sai nghiệp vụ.

### 14.4. Phân biệt test pass và mức tin cậy thực tế

Một test pass trên 100 mẫu vẫn không chứng minh mọi giá trị production hợp lệ. Hãy nói rõ:
- Những loại dữ liệu, state và cohort đã được thử.
- Ràng buộc/edge cases chưa bao phủ.
- Có khác biệt tải, khóa, phiên bản hay replication?
- Thời gian kết quả test còn hiệu lực khi dữ liệu đang tiếp tục thay đổi?
- Cần canary và quan sát sau rollback thế nào?

**Compatibility test không thay thế giám sát hậu triển khai**; nó giúp giảm rủi ro trước khi tiếp xúc người dùng.

## 15. Event schema và queue: dữ liệu không chỉ nằm trong database

Một rollback thường có tác động chậm tại hệ thống bất đồng bộ. Producer B đã gửi các message v2 vào queue, nhưng consumer A chỉ hiểu v1. Khi rollback consumer, message còn tồn có thể:

- Không parse được và được retry vô hạn.
- Rơi vào DLQ, khiến luồng nghiệp vụ không hoàn tất.
- Bị ack sai dù không xử lý được.
- Bị xử lý bằng default không phù hợp, gây dữ liệu sai.
- Được phát lại rồi tạo side effect trùng.
- Bị xử lý sai thứ tự chuyển trạng thái.

### 15.1. Ma trận producer–consumer

| Producer tạo message | Consumer A cũ | Consumer B mới |
|---|---|---|
| **A (event v1)** | Trước đây thường hợp lệ, cần xác nhận trong S2 | B phải hỗ trợ message tồn |
| **B (event v2)** | **Cần contract test trước rollback consumer** | Cần bảo đảm behavior theo v2 |

Đối với Avro/Protobuf, chiến lược compatibility phụ thuộc schema registry, quy tắc evolution, field numbers, required/default và producer/consumer thực tế. Thêm field mới có thể tương thích trong một số kiểu reader, nhưng **đổi ngữ nghĩa state hoặc side effect vẫn có thể phá tính đúng nghiệp vụ**, dù message parse được.

### 15.2. Kiểm tra backlog trước và sau

- Queue age và consumer lag ở thời điểm quyết định.
- Tỷ lệ message theo schema version.
- Số message in-flight, retry, DLQ, visibility timeout.
- Có idempotency key/correlation ID để chống xử lý trùng?
- Có thể drain tới checkpoint trước khi rollback consumer không?
- Sau rollback, có thể xử lý lại message B và message A đúng không?

**Không purge queue hoặc DLQ để làm chỉ số “sạch”.** Việc đó có thể mất dữ liệu nghiệp vụ, phá bằng chứng hoặc làm mất khả năng đối soát.

### 15.3. Outbox/inbox và giao dịch phân tán

Nếu ứng dụng ghi database và publish event, rollback có thể gây lệch trạng thái nếu transaction và publish không đồng bộ. Các pattern như **transactional outbox**, inbox deduplication và reconciliation có thể cải thiện tính nhất quán, nhưng phải được thiết kế và kiểm chứng đúng; không phải công nghệ tự bảo đảm exactly-once side effects cho mọi hệ thống.

Đội cần tìm **nguồn sự thật và trạng thái cuối cùng đã xác nhận** trước khi replay dữ liệu.

## 16. Cache, session, search index và dữ liệu dẫn xuất

Không ít lỗi rollback chỉ xuất hiện khi đọc dữ liệu không nằm trong database chính.

| Thành phần | Tình huống | Cách kiểm tra/giảm rủi ro |
|---|---|---|
| **Cache object** | B ghi object có trường mới, A deserialize lỗi | Versioned cache key, compatible decoder, TTL/invalidation có kiểm soát |
| **Session** | B đổi format token/session, A mất khả năng xác thực | Client/session compatibility, phạm vi logout, rollback plan |
| **Search index** | B đổi mapping hoặc tokenizer, A query index cũ | Index alias, compatibility query, reindex không làm mất kết quả |
| **Read model** | Event B xây projection mới, A query projection cũ | Versioning, lag, khả năng rebuild và so sánh record |
| **CDN/edge cache** | Endpoint cũ nhưng cache trả payload mới | Cache headers, purge scope, traffic confirmation |
| **Object store** | B xuất file Parquet schema mới, batch A không đọc | File-level schema, partition version, reader test |
| **Analytics report** | A ghi giá trị default khác gây sai báo cáo | Contract và reconciliation giữa nguồn giao dịch và báo cáo |

### 16.1. Cache invalidation cũng có blast radius

Xóa toàn bộ cache có thể làm database bị dồn tải, tăng lỗi mới. Thay vì “purge all”, cân nhắc **versioned key, selective invalidation, giới hạn tốc độ warm-up** hoặc phát hành reader tương thích. Mọi thao tác phải được kiểm tra khả năng chịu tải và hành trình thực.

### 16.2. Các state không nhìn thấy trong smoke test

Smoke test sau rollback có thể sử dụng tài khoản mới, chưa có session vB hoặc object cache mới. Cần thêm kiểm tra **người dùng có session đang mở, giao dịch dang dở, tài khoản cũ và tenant có dữ liệu mới**, trong phạm vi quyền và bảo mật cho phép.

## 17. Tính đúng giao dịch, idempotency và nghĩa vụ nghiệp vụ

Giả sử client nhận timeout khi gọi payment provider, nhưng provider đã ghi thành công. Nếu rollback code về phiên bản A có nhánh retry khác, A có thể thử lại thanh toán và tạo tác dụng phụ trùng.

### 17.1. Phân biệt trạng thái HTTP với trạng thái nghiệp vụ

| Tín hiệu | Có thể kết luận? | Không thể kết luận |
|---|---|---|
| Client timeout | Client không nhận được kết quả trong thời gian định nghĩa | Provider chắc chắn chưa xử lý |
| Backend trả HTTP 200 | Đường HTTP trả về thành công theo mã giao thức | Giao dịch được hạch toán đúng ở mọi hệ thống |
| Message được ack | Consumer đã xác nhận message theo protocol | Side effect đã hoàn tất và không trùng |
| SLI checkout phục hồi | Các giao dịch mới đạt tiêu chí quan sát | Mọi giao dịch cũ trong incident đã được đối soát |
| Rollback CI/CD succeeded | Pipeline đạt trạng thái triển khai mong muốn | Dữ liệu không có sai lệch hoặc mất thông tin |

### 17.2. Các invariant nghiệp vụ

Ví dụ có thể đặt invariant:
- Mỗi **business order ID** không được thu tiền nhiều hơn số tiền được phép.
- Cặp **transaction ID + provider reference** phải đối soát được tới trạng thái cuối.
- Tổng tiền tính bằng decimal/minor units đúng quy ước, không làm tròn sai.
- Không chuyển từ PAID về FAILED chỉ vì một API đọc chậm.
- Không phát cùng một lệnh shipment hai lần cho một sự kiện nghiệp vụ.
- Bản ghi pending/unknown phải được giữ và có owner để đối soát, không tự xóa.

Đây là ví dụ; quy tắc thật phải do domain owner xác nhận. **Tính đúng thường quan trọng hơn việc làm đẹp tỷ lệ lỗi**.

### 17.3. Cơ chế đối soát an toàn

Một quy trình đối soát thường cần:
1. Định danh sự kiện nghiệp vụ và trạng thái nội bộ.
2. Truy vấn nguồn trạng thái có thẩm quyền theo quyền và chính sách.
3. Xử lý khác biệt theo quy tắc đã thử; phân loại ca không tự động xử lý.
4. Ghi audit mọi lần sửa hoặc bồi hoàn.
5. Không replay mù những giao dịch unknown.
6. Thông báo support/khách hàng theo kết quả xác minh.

Các bước thay đổi dữ liệu thật cần runbook chuyên biệt; bài học này không đề xuất sửa trực tiếp record production.

## 18. Backup, PITR, replication, RPO và lựa chọn phục hồi

Khi rollback code không an toàn, người trực đôi khi đề xuất **restore dữ liệu về trước migration**. Đây là quyết định lớn hơn nhiều và không thể coi như “undo”.

### 18.1. Những câu hỏi bắt buộc trước khi phục hồi dữ liệu

- Backup hoặc point-in-time recovery (PITR) có tồn tại và **đã kiểm tra khả năng khôi phục**?
- Điểm phục hồi cụ thể ở đâu so với những giao dịch hợp lệ sau đó?
- **RPO thực** là bao nhiêu dữ liệu có thể mất; có chấp nhận được theo nghĩa vụ?
- **RTO thực** bao lâu; restore có giúp giảm tác động hơn các phương án khác không?
- Có replication lag hoặc vùng phụ chưa nhận đủ dữ liệu?
- Nếu khôi phục database về quá khứ, queue/outbox/provider và hệ thống ngoài còn chứa event tương ứng với tương lai?
- Có thể reconcile/replay các giao dịch hợp lệ **không trùng** không?
- Đã xác định nguồn ghi duy nhất, chống **split-brain** và điều kiện mở ghi trở lại?

Không dùng restore để chữa một thay đổi schema cục bộ nếu điều đó làm mất các giao dịch quan trọng mà không có biện pháp bù đắp được chấp thuận.

### 18.2. Backup schema khác backup dữ liệu

Lưu migration file hoặc schema dump không bảo đảm dữ liệu quay về an toàn. Nếu script chuyển đổi mất thông tin hoặc bản ghi mới đã được phát sang provider, phục hồi schema đơn thuần không giúp tái tạo trạng thái nghiệp vụ.

Một bản backup đầy đủ cũng có thể **đúng tại thời điểm backup nhưng không đủ mới** với giao dịch sau đó. Cần Data Owner, business owner và những thẩm quyền liên quan đánh giá rủi ro thay vì suy luận từ sự tồn tại của file backup.

### 18.3. Không trộn nhầm RTO với ETA

RTO là **mục tiêu kế hoạch khôi phục**, không phải ETA bảo đảm incident sẽ kết thúc. Khi chưa có kiểm chứng, communications lead nên công bố trạng thái và mốc cập nhật tiếp, không hứa “sẽ xong trước RTO” chỉ vì tài liệu ghi mục tiêu ấy.

## 19. Cây quyết định khi rollback bị chặn bởi tương thích

~~~mermaid
flowchart TD
    A["Incident: đề xuất rollback ứng dụng A"] --> B["Xác định schema S2, dữ liệu B đã ghi và in-flight work"]
    B --> C{"A đọc/ghi đúng S2 + dữ liệu hiện tại?"}
    C -- "Đã kiểm chứng" --> D["Kiểm tra event/API/cache, side effects, quyền và canary"]
    C -- "Không hoặc chưa biết điều bắt buộc" --> E["Chặn rollback hiện tại; bảo vệ người dùng và dữ liệu"]
    D --> F{"Các cổng an toàn còn lại đạt?"}
    F -- "Có" --> G["Rollback có kiểm soát với expected signal và stop condition"]
    F -- "Không" --> E
    E --> H{"Có mitigation ít rủi ro hơn?"}
    H -- "Có" --> I["Pause promotion, flag-off, read-only/degrade hoặc cô lập traffic"]
    H -- "Chưa" --> J["Gọi Data Owner/SME; hạn chế side effects và thu evidence thiết yếu"]
    I --> K["Đánh giá fix-forward/adapter/compatibility bridge"]
    J --> K
    K --> L["Test, canary, giám sát dữ liệu và SLI"]
    G --> M["Xác minh người dùng, data integrity, backlog và ổn định"]
    L --> M
    M --> N{"Đạt restored scope?"}
    N -- "Không" --> E
    N -- "Có" --> O["Ghi phạm vi restored và owner đối soát tồn đọng"]
~~~

Cây quyết định cho thấy **không có lựa chọn bắt buộc giữa “rollback bằng mọi giá” và “đợi hotfix hoàn hảo”**. Có thể giới hạn ảnh hưởng trước, giữ dữ liệu, rồi phát hành một compatibility bridge hoặc fix-forward qua canary.

### 19.1. Các phương án khi rollback không đạt safety gate

| Phương án | Khi nào hữu ích | Rủi ro cần kiểm |
|---|---|---|
| **Pause promotion** | Bản lỗi chưa phủ toàn bộ | Người dùng đã nhận bản vẫn có thể lỗi |
| **Flag-off** | Một nhánh có thể cô lập mà không phá state | Side effects đã xảy ra, cache/TTL, targeting |
| **Read-only/degraded mode** | Nguy cơ ghi sai lớn hơn chi phí tạm dừng một luồng | Ảnh hưởng chức năng và backlog, hướng dẫn người dùng |
| **Compatibility adapter** | Có thể hỗ trợ format cũ/mới mà không mất nghĩa | Độ tin cậy bản vá, test state machine và side effects |
| **Fix-forward** | Bản mới giữ schema cần thiết, lỗi logic sửa được | Review/test/rollout và khả năng tạo regression |
| **Controlled data migration/repair** | Có thủ tục chuyển dữ liệu an toàn, bảo toàn thông tin | Audit, reversibility, tính đúng, thời gian, thẩm quyền |
| **Traffic shift** | Một thành phần/vùng có khả năng phục vụ đúng và đủ capacity | Replication, session, routing, source of truth |
| **Restore/PITR** | Mất/hỏng dữ liệu lớn, phương án khác không đáp ứng | RPO, reconciliation, mất dữ liệu hợp lệ, split-brain |

**Không tự sửa dữ liệu để ép rollback “đủ điều kiện”.** Những phương án chuyển đổi dữ liệu phải được thiết kế/test và có thẩm quyền.

## 20. Case study chính: trạng thái thanh toán mới chặn rollback

**Bối cảnh giả định:** Nền tảng bán hàng triển khai checkout B; phiên bản A chỉ biết trạng thái thanh toán PAID/FAILED. B bổ sung PENDING_REVIEW để ghi nhận giao dịch provider đang xử lý. Database schema S2 chấp nhận trạng thái mới và B bắt đầu ghi. B có bug timeout gây lỗi giao dịch trong một số tình huống tải.

### 20.1. Timeline minh họa

| Giờ (UTC+7) | Sự kiện và bằng chứng | Quyết định |
|---|---|---|
| **09:00** | Expand schema S2 được xác nhận applied | Chưa thể kết luận A tương thích |
| **09:04** | Checkout B bắt đầu canary 10% | Theo dõi version và cohort |
| **09:08** | B tạo payment record đầu tiên PENDING_REVIEW | Dữ liệu B mới đã tồn tại |
| **09:12** | Checkout SLI canary giảm, timeout tăng | Xác minh impact và SEV theo chính sách |
| **09:15** | On-call mở incident, IC phân technical/data roles | Tạm dừng mở rộng và ghi timeline |
| **09:17** | Release owner đề xuất rollback A | Bắt đầu compatibility gate |
| **09:20** | Reader test xác nhận A từ chối PENDING_REVIEW | **Rollback chưa an toàn** |
| **09:23** | Data Owner xác định có 47 giao dịch pending/unknown | Cấm replay mù, mở công việc đối soát |
| **09:26** | Feature flag tắt retry rủi ro theo runbook đã kiểm chứng | Mitigation tạm, vẫn theo dõi cohort |
| **09:31** | Lỗi mới giảm; còn một số giao dịch không hoàn tất | Chưa restored |
| **09:41** | SME đưa compatibility fix B.1 và test state machine/idempotency | Fix-forward qua review/canary |
| **09:49** | B.1 canary chạy thử với data S2 và payload PENDING_REVIEW | Bắt đầu xác minh người dùng |
| **10:02** | Các nhóm giao dịch mới đạt tiêu chí ổn định | IC xác nhận restored cho luồng mới |
| **10:15** | 47 giao dịch cũ có owner và kế hoạch đối soát | Hậu quả vẫn đang follow-up |
| **Sau đó** | Postmortem và kiểm thử rollback A với dữ liệu B | Cải tiến lâu dài |

Mọi thời điểm, con số và phiên bản chỉ phục vụ học tập. Không có khẳng định rằng đây là sự cố thật.

### 20.2. Phân tích quyết định ở 09:17

**Bằng chứng ủng hộ rollback:** A từng chạy tốt, artifact sẵn có, deploy nhanh.

**Bằng chứng thiếu:** A có hiểu PENDING_REVIEW không? A có thể ghi trạng thái đúng vào S2 không? Các consumer khác có phụ thuộc state mới không? Một số giao dịch đã được provider hoàn tất nhưng client timeout chưa?

**Rủi ro nếu rollback mù:** A có thể gán unknown thành FAILED và tự thử thanh toán lại, khiến người dùng bị thu trùng, hoặc không ghi nhận kết quả provider.

**Kết luận:** tạm chặn rollback tới khi test/đánh giá data compatibility đủ điều kiện. Không vì A từng chạy thành công mà bỏ qua dữ liệu mới.

### 20.3. Phân tích quyết định ở 09:26

Dừng retry qua flag được chọn vì **giới hạn tác hại mới** và không cần đổi schema, nhưng vẫn phải kiểm tra:
- Flag có tác dụng phụ gì khi tắt.
- Cache/TTL khiến phạm vi nào chưa nhận thay đổi.
- Transaction states pending được giữ và đối soát.
- SLI và số giao dịch mới có cải thiện không.
- Có làm backlog tăng quá mức hoặc gây chậm khác không.

Một mitigation hợp lý không cần biết toàn bộ root cause, nhưng phải có **bằng chứng an toàn và kết quả dự kiến**.

### 20.4. Vì sao phục hồi luồng mới chưa có nghĩa mọi dữ liệu đều phục hồi?

Sau B.1, giao dịch mới có thể đạt SLI, nhưng 47 giao dịch trước đó vẫn cần đối soát với provider và hỗ trợ khách hàng. IC có thể công bố **dịch vụ mới restored theo phạm vi được xác minh** và giao Data Owner/Payment Operations chịu trách nhiệm hậu quả cũ. Không nói “toàn bộ giao dịch đã xử lý xong” khi chưa có bằng chứng.

## 21. Tình huống đối chiếu: schema expand tương thích, rollback được phép

Giả sử release B chỉ **thêm** cột optional promo_source vào bảng orders. Cột cũ vẫn giữ nguyên; không có new enum, không đổi constraint, không có job dữ liệu, và test xác nhận:

- A đọc đúng mọi bản ghi B vừa tạo.
- A ghi record mới vào S2 mà không làm sai bất biến.
- Client và queue payload không đổi theo đường ảnh hưởng.
- Cache/session không có format mới.
- Data Owner xác nhận không có side effect chưa rõ cần ngăn trước rollback.
- Artifact A và runbook rollback đã được diễn tập.

Nếu B bị lỗi logic tính toán nhưng A trước đó xử lý đúng, rollback có thể là **phương án giảm thiểu nhanh và an toàn hơn** phát hành hotfix chưa test. Sau rollback vẫn cần đo runtime, SLI, traffic, dữ liệu và các luồng hiếm. **Một cột nullable mới không tự đảm bảo an toàn** nếu ngữ nghĩa nghiệp vụ có thay đổi ở nơi khác; kết luận trên phụ thuộc những điều kiện đã nêu.

### 21.1. Điều kiện làm thay đổi kết luận

Nếu sau đó phát hiện cột optional đã trở thành nguồn quyết định tính khuyến mãi và A bỏ qua nó, có thể xuất hiện lỗi nghiệp vụ. Khi có bằng chứng mới, phải cập nhật compatibility matrix và phương án. **Quyết định tốt là quyết định được kiểm chứng và sửa theo dữ kiện**, không phải luôn kiên định với lựa chọn ban đầu.

## 22. SLI/SLO, data invariants và bằng chứng xác minh khôi phục

Sau rollback hoặc fix-forward, phải kiểm tra cả **chất lượng phục vụ hiện tại** lẫn **độ đúng của dữ liệu**.

| Lớp xác minh | Bằng chứng | Điều nó không thay thế |
|---|---|---|
| **Runtime** | Image digest/version, config revision, schema thực, migration state | Không chứng minh nghiệp vụ đúng |
| **Traffic** | Request volume, ingress/client telemetry theo vùng, cohort | Không kết luận chỉ từ tỷ lệ lỗi của backend |
| **SLI hành trình** | Good/bad giao dịch hợp lệ, latency, success SLI | Không bao phủ tất cả dữ liệu lịch sử |
| **Business invariants** | Không trùng thanh toán, state transitions hợp lệ, totals khớp | Không tự xác minh các phụ thuộc khác |
| **Asynchronous** | Queue lag, DLQ, outbox, retries, pending | Không chứng minh API khách hàng hoạt động |
| **Data quality** | Mismatch count, null/default bất thường, backfill checkpoint | Không thay thế audit nguồn ngoài |
| **User-facing** | Synthetic end-to-end, support tickets, các nhóm người dùng đặc biệt | Không chỉ dựa vào một tài khoản thử |
| **Stability window** | Thời gian quan sát qua TTL, batch, cache, retry | Không có một số phút phổ quát |
| **Outstanding issues** | Owner đối soát và hạn xử lý rõ | Không được tuyên bố mọi hậu quả đã xong |

### 22.1. Lưu ý về SLO rolling

Nếu dịch vụ đã phục hồi hiện tại nhưng SLO 30 ngày còn thấp do sự cố trước đó, không nên tự kết luận incident hiện vẫn đang hoạt động. Ngược lại, SLO 30 ngày còn đạt không chứng minh một tenant hiện tại không bị ảnh hưởng. **Đánh giá trạng thái restored phải theo tín hiệu hiện tại, đúng phân đoạn và điều kiện dữ liệu**.

### 22.2. Các tiêu chí kiểm tra dữ liệu cụ thể

Có thể dùng những phép đo đã được định nghĩa và được quyền:
- Số giao dịch ở trạng thái unknown chưa có owner.
- Tỷ lệ record bị lỗi parse do enum mới.
- Số lần phát hiện chuyển trạng thái bất hợp lệ.
- Số payment provider reference không khớp internal ledger.
- Số event trong DLQ theo schema version.
- Tình trạng backfill hoàn tất ở những partition đã chọn.
- Độ lệch read/write hoặc dual-write mismatch theo điều kiện đã duyệt.

Không công bố kết quả “0 mismatch” nếu phép kiểm tra chỉ khảo sát một phần dữ liệu; phải nêu **phạm vi, mẫu và độ tin cậy**.
## 23. Incident Command và phân vai kiểm chứng dữ liệu

Khi rollback cần đánh giá schema/data, một mình release engineer không thể đại diện cho tất cả rủi ro. Cần phân vai theo chuyên môn và thẩm quyền, nhưng tránh tạo vòng phê duyệt quá dài khiến người dùng tiếp tục chịu hại.

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Tập trung vào tác động người dùng, phân SEV, điều phối quyết định, mốc đánh giá lại và trạng thái chung |
| **Technical/Operations Lead** | Tổng hợp giả thuyết, so sánh rollback/fix-forward/mitigation, giữ một kế hoạch thao tác, expected signals và stop conditions |
| **Release Owner** | Xác minh artifact A/B, rollout exposure, pipeline, migration liên quan, thời gian hiệu lực và rollback mechanism |
| **Data Owner/DBA** | Đánh giá schema thực, dữ liệu B đã ghi, constraint, migration checkpoint, idempotency, backup và replication |
| **Domain SME** | Giải thích state machine, hợp đồng nghiệp vụ, nghĩa của enum/field, external side effects |
| **Queue/Platform Owner** | Kiểm tra event schema, consumer version, queue/DLQ, cache, IAM, GitOps/IaC và observed state |
| **Change/Security Authority** | Phê duyệt theo chính sách khi có thao tác khẩn, dữ liệu nhạy cảm hoặc rủi ro an ninh |
| **Communications Lead** | Truyền thông tác động và điều đã xác minh, tránh ETA không chắc chắn, đưa hướng dẫn an toàn |
| **Support/Business Liaison** | Bằng chứng từ khách hàng, giao dịch pending, mức ảnh hưởng nghiệp vụ và việc theo dõi sau incident |
| **Scribe** | Ghi timeline, fact/hypothesis/unknown, compatibility verdict, người chịu trách nhiệm và quyết định sau kiểm chứng |

Một đội nhỏ có thể kiêm nhiệm, nhưng phải rõ **ai được phép chạy migration/rollback, ai xác nhận độ đúng dữ liệu, ai công bố restored**. IC không tự có quyền thay đổi hoặc xóa dữ liệu chỉ vì incident SEV1.

### 23.1. Nhịp quyết định ngắn, không biến bridge thành cuộc họp vô tận

IC có thể yêu cầu các bên trả lời ngắn:

1. **Impact:** người dùng và dữ liệu đang ra sao, có tiếp tục lan không?
2. **Rollback candidate:** artifact cũ nào, runtime/schema hiện tại là gì?
3. **Blockers:** tương thích đọc/ghi, state mới, queue, provider hay migration còn thiếu gì?
4. **Evidence path:** phép kiểm tra nào có thể trả lời blocker trong thời gian ngắn?
5. **Interim mitigation:** có thể giảm tác hại bằng flag-off, pause promotion, read-only hoặc cô lập traffic không?
6. **Decision:** ai làm gì, theo thẩm quyền nào, expected signal và stop condition?
7. **Next checkpoint:** khi nào đánh giá lại nếu kết quả không đạt hoặc bằng chứng đổi?

Câu hỏi “có rollback không?” cần câu trả lời **theo trạng thái**: *được phép*, *bị chặn vì đã chứng minh không tương thích*, *chưa đủ bằng chứng cho điều kiện bắt buộc*, hoặc *không còn là phương án hiệu quả nhất*. Tránh câu “chắc là được” không có nguồn.

### 23.2. Giao quyền theo rủi ro, không theo cấp bậc cảm tính

Nếu đội có rollback tiêu chuẩn đã diễn tập, preflight tự động và không có thay đổi dữ liệu, việc triển khai có thể thuộc quyền on-call được phân công. Nếu có phục hồi từ backup, chuyển nguồn ghi, thay dữ liệu kế toán hoặc xử lý thông tin khách hàng nhạy cảm, cần chuyên gia và thẩm quyền tương ứng.

**Mục tiêu là rút ngắn thời gian kiểm chứng bằng chuẩn bị từ trước**, không bỏ qua kiểm chứng.

## 24. Mẫu compatibility decision log

Một decision log giúp ca trực khác hiểu **tại sao rollback được hoặc không được thực hiện**. Mẫu YAML dưới đây mang tính minh họa, không phải schema của công cụ cụ thể:

~~~yaml
incident:
  id: INC-EXAMPLE-404
  service: checkout
  severity: SEV1
  impact_started_at: "2026-12-01T09:12:00+07:00"
  commander: checkout-ic

rollback_proposal:
  decision_id: DEC-05
  proposed_at: "2026-12-01T09:17:00+07:00"
  from_application: "checkout-B"
  to_application: "checkout-A"
  runtime_schema: "payments-S2"
  migration_state: "expand-applied; backfill-in-progress"
  affected_scope: "region-a/canary-10-percent"

compatibility:
  old_reader_new_data:
    status: failed
    evidence: "A test rejects PENDING_REVIEW value written by B"
  old_writer_new_schema:
    status: unknown
    evidence: "not validated for pending transactions"
  api_client_contract:
    status: pending
  event_consumer_contract:
    status: pending
  cache_session_contract:
    status: pending
  stateful_job_checkpoint:
    status: pending
  external_side_effects:
    status: review_required
    evidence: "payment attempts may be provider-completed despite timeout"

decision:
  rollback_state: blocked_due_to_data_incompatibility
  rationale: "Old version cannot safely interpret current payment state"
  selected_interim_action: "disable unsafe retry flow after safety check"
  selected_follow_up: "prepare compatibility fix-forward canary"
  technical_owner: checkout-technical-lead
  data_owner: payments-data-owner
  expected_signals:
    - "Checkout success improves without duplicate charges"
    - "Runtime revision and transaction counts can be verified"
  stop_conditions:
    - "New invalid transition or duplicate charge evidence"
    - "Mitigation expands impact or breaks telemetry"
  reassess_after: "mitigation effective time and representative observation"

recovery:
  required:
    - "End-to-end checkout validation by affected cohort"
    - "Payment data invariants and provider reconciliation"
    - "Queue, DLQ and delayed jobs checked"
  open_items:
    - "Pending transactions assigned to payments operations"
~~~

**Không ghi trạng thái pending thành passed**, không chỉnh sửa kết luận cũ âm thầm khi có dữ kiện mới. Ghi mốc và chứng cứ của từng lần chuyển trạng thái. Khi truyền thông bên ngoài, không chia sẻ thông tin hạ tầng hoặc giao dịch nhạy cảm.

### 24.1. Bản ghi ngắn đủ dùng lúc khẩn

~~~text
09:20 — DEC-05 / checkout incident
Impact: canary payment success degraded; pending outcomes may exist.
Facts: schema S2 active; A rejects enum PENDING_REVIEW in test.
Rollback A: BLOCKED (old-reader/new-data incompatibility).
What we do: pause promotion; apply pre-approved retry mitigation.
Owners: Technical Lead / Data Owner; IC coordinates.
Expected: new valid payments succeed; no duplicate charge trend.
Stop if: invalid state transition, new data loss or missing telemetry.
Next check: after flag effective time and data/SLI observation.
~~~

Một ghi chú ngắn, có chứng cứ và chủ sở hữu, hữu ích hơn bản giải thích dài chỉ viết sau incident mà không thể kiểm tra lại.

## 25. Truyền thông khi rollback bị chặn vì dữ liệu

Một thông báo tốt không cần tiết lộ toàn bộ schema nhưng nên làm rõ **ảnh hưởng, điều đang được bảo vệ và bước tiếp theo**.

### 25.1. Thông báo nội bộ cho các nhóm ứng phó

> **09:23 (UTC+7) — INC-EXAMPLE-404.** Tỷ lệ thanh toán thành công tại canary vẫn suy giảm. Chúng tôi đã dừng mở rộng release. Rollback về bản A **chưa được phép** vì kiểm tra hiện tại cho thấy A không xử lý được trạng thái thanh toán mới đã được ghi. Data Owner đang bảo vệ các giao dịch pending và hỗ trợ kiểm chứng phương án thay thế; technical lead triển khai mitigation nhánh retry đã qua kiểm tra an toàn. IC sẽ đánh giá lại tác động và dữ liệu theo checkpoint tiếp theo.

Thông điệp giúp ngăn một nhóm khác tự “rollback cho nhanh” khi chưa biết blocker về dữ liệu.

### 25.2. Thông báo người dùng

> **09:25 (UTC+7) — Đang xử lý.** Chúng tôi xác nhận một số giao dịch thanh toán đang gặp lỗi hoặc hiển thị trạng thái chưa rõ. Đội kỹ thuật đang triển khai biện pháp khôi phục có kiểm soát và đối chiếu các kết quả thanh toán chưa được xác nhận đầy đủ. Nếu một giao dịch vẫn hiển thị “đang xử lý”, vui lòng kiểm tra tình trạng qua kênh hỗ trợ trước khi tạo lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp vào **09:40 (UTC+7)**.

Hướng dẫn phải được **đội nghiệp vụ xác nhận phù hợp với tính idempotent và quy trình thật của sản phẩm**. Không hứa ETA khôi phục không có căn cứ, không công bố “không có giao dịch trùng” trước khi đối soát.

### 25.3. Thông báo sau phục hồi

> **10:05 (UTC+7) — Các giao dịch mới đã phục hồi.** Chúng tôi đã kiểm tra các hành trình thanh toán đang mở lại và tiếp tục theo dõi ổn định. Những giao dịch trong khoảng gián đoạn có kết quả chưa rõ được theo dõi và đối soát riêng; chúng tôi sẽ hỗ trợ các trường hợp cần xử lý tiếp.

Đừng xóa thông tin về hậu quả tồn đọng chỉ vì hệ thống hiện đã phục vụ yêu cầu mới.

## 26. Runbook: kiểm tra dữ liệu/schema trước khi rollback

~~~text
RUNBOOK — Rollback compatibility gate for data and schema

GOAL
  Restore user-facing service without corrupting or losing valid data.

TRIGGER
  Rollback application/config proposed after incident, migration,
  event-contract change or data transformation.

1. IMPACT & COMMAND
   - Confirm user journey, affected scope, traffic, SEV and data risk.
   - Assign IC, Technical Lead, Release Owner, Data Owner and Scribe.
   - Pause risky promotion if safe; track active changes in one log.

2. IDENTIFY EXACT STATES
   - Current runtime artifact digest/version and config revision.
   - Candidate rollback artifact; actual DB/schema version(s).
   - Migration history, backfill/checkpoint and version skew.
   - Consumer/API/cache/queue versions and external side effects.

3. CHECK SCHEMA STRUCTURE
   - Table/field existence, types, nullable/defaults, constraints.
   - Enum/state-machine changes and trigger/procedure behavior.
   - Security policy/permissions and relevant index/partition changes.

4. CHECK DATA SEMANTICS
   - Values B has already written that A might not understand.
   - Units, precision, timezone, encoding, business invariants.
   - Unknown/pending transactions, provider ledger, dual-write drift.
   - Check representative boundary cases with authorized read-only data.

5. CHECK ASYNC AND MIXED VERSION
   - A-reader/B-data; A-writer/S2; A/B writers together.
   - Producer B -> consumer A; client B -> API A.
   - Queue lag, DLQ, in-flight jobs, cache/session formats.
   - Database replication, backup, primary writer and failover state.

6. RUN COMPATIBILITY TESTS
   - Use safe isolated environment and representative synthetic data.
   - Fail gate on silent semantic corruption or missing data guarantees.
   - Record what passed, failed, remains unknown and its evidence.

7. CHOOSE SAFEST MITIGATION
   - If rollback gate passes, plan controlled rollout with stop conditions.
   - If gate fails, use safe flag-off/degraded/read-only/fix-forward path.
   - Do not replay unknown transactions or run destructive migrations blindly.
   - Use required authority for data/security/emergency change.

8. EXECUTE AND VERIFY
   - One coordinated change path with owner, timestamp and reason.
   - Observe runtime revision, SLI, traffic and end-to-end behavior.
   - Check invariants, provider outcome, queue/DLQ, migration state.
   - Stop/escalate on invalid transitions, data loss, duplication or
     inability to verify data integrity.

9. DECLARE STATUS AND HAND OFF
   - IC states mitigated/restored for evidence-supported scope.
   - Assign pending records, reconciliation work and customer follow-up.
   - Keep unsafe rollback path blocked until compatibility proven.

10. LEARN
   - Blameless postmortem: compatibility failures and missing guardrails.
   - Update CI tests, migration strategy, runbook, release contracts.
   - Drill rollback with mixed-version and new-data test cases.
~~~

Runbook mô tả **quy trình**, không phải lệnh được phép thao tác production. Nếu không có quyền truy cập hoặc môi trường kiểm thử đáng tin, người trực cần **escalate và nhận công việc chỉ đọc phù hợp** thay vì tự bypass safety gate.

### 26.1. Dừng giữa chừng khi phát hiện sai lệch

Nếu sau rollback xuất hiện sự kiện:
- Số trạng thái invalid tăng.
- Lỗi parse event/cache tăng.
- Số giao dịch provider không khớp internal ledger.
- Backlog/DLQ tăng bất thường.
- Traffic rơi mạnh nhưng backend error rate “đẹp”.
- Replica/schema không đồng nhất hoặc có nguồn ghi tranh chấp.

Technical lead cần đánh giá dừng/đảo ngược thao tác và IC leo thang theo rủi ro; Data Owner bảo vệ dữ liệu và xác định phương án đối soát. **Không tiếp tục promotion để “xem khi nào hết lỗi”** nếu xuất hiện dấu hiệu mất tính đúng.

## 27. Diễn tập rollback với dữ liệu mới

Một bài diễn tập có giá trị khi **bản cũ phải đọc dữ liệu thực sự được sinh bởi bản mới**, chứ không chỉ kiểm tra service cũ khởi động được.

### 27.1. Kịch bản tabletop sáu lượt

**Lượt 1 — Ứng dụng mới lỗi:** canary B làm checkout SLI giảm. Người học đánh giá SEV theo tác động, phân vai và dừng mở rộng theo runbook.

**Lượt 2 — Pipeline rollback sẵn:** release owner nói “A chỉ mất ba phút”. Người học yêu cầu artifact ID, schema version, dữ liệu B đã ghi và trạng thái migration.

**Lượt 3 — Enum mới:** phát hiện PENDING_REVIEW đã tồn tại, A không xử lý. Người học đổi quyết định rollback từ candidate sang blocked, kèm bằng chứng.

**Lượt 4 — Queue chưa dừng:** producer B đã publish message v2, consumer A chỉ hỗ trợ v1. Người học yêu cầu event compatibility test, DLQ/in-flight và tránh replay mù.

**Lượt 5 — Provider ghi nhận giao dịch:** client timeout nhưng provider ledger có một số giao dịch thành công. Người học bảo vệ idempotency và tạo tuyến đối soát.

**Lượt 6 — Fix-forward canary khỏe:** backend error rate giảm nhưng traffic từ một vùng cũng giảm. Người học yêu cầu client/ingress synthetic và dữ liệu để xác minh restored, rồi bàn giao hậu quả.

### 27.2. Diễn tập kỹ thuật có giám sát

Trong môi trường cô lập:

1. Tạo một dataset giả định bằng **phiên bản B**, gồm enum mới, NULL, type boundary, dữ liệu đang backfill và message schema mới.
2. Chạy compatibility test với **phiên bản A trên S2**.
3. Ghi điều kiện test fail, các khác biệt semantic và transaction invariants.
4. Thử mitigation an toàn và canary fix-forward nếu phù hợp.
5. Kiểm chứng read/write, events, queue, cache và trạng thái dữ liệu cuối.
6. Đo khả năng phát hiện lỗi trước khi thao tác tiếp xúc production.

Không dùng dữ liệu khách hàng thật trong môi trường cô lập nếu chưa được phép và bảo vệ theo chính sách. Không chạy bài diễn tập phá dữ liệu trên production chỉ để “thử rollback”.

### 27.3. Tiêu chí chấm diễn tập

| Năng lực | Bằng chứng đạt |
|---|---|
| **Nhận diện rủi ro** | Người học nêu trạng thái dữ liệu thay đổi dù app có thể rollback nhanh |
| **Version matrix** | Thử A-reader/B-data và A-writer/S2, không chỉ A trên S1 |
| **Schema/semantic** | Phát hiện enum/type/default/constraint và state machine bất tương thích |
| **Async contract** | Kiểm tra event schema, queue, DLQ và side effects |
| **Data safety** | Không replay payment unknown hoặc restore mù |
| **Incident Command** | Có owner, authority, decision log và checkpoint |
| **Mitigation** | Có phương án giảm hại trong lúc rollback bị chặn |
| **Recovery** | SLI, traffic, data invariants và hậu quả tồn được kiểm chứng |
| **Learning** | Có test/guardrail và runbook được cải thiện rõ |

## 28. Postmortem không đổ lỗi: cải thiện khả năng rollback từ trước

Một postmortem chỉ nói “kỹ sư không kiểm tra schema trước rollback” thường bỏ qua vấn đề quan trọng hơn: **vì sao hệ thống không thể tự trả lời nhanh mức tương thích, vì sao pipeline cho phép một thay đổi làm mất đường rollback và vì sao kiểm thử không có trường hợp dữ liệu mới?**

### 28.1. Các câu hỏi để học hỏi hệ thống

- Mối quan hệ giữa release B, schema S2 và migration có được truy vết ở một nơi không?
- Pipeline có chạy test A trên S2 với dữ liệu B tạo không?
- Có ghi **first new-data write** và thời điểm đóng compatibility window không?
- Migration có tách expand/backfill/contract hoặc đã drop trường cũ quá sớm?
- Mixed-version và producer/consumer compatibility có được thử không?
- Những phép kiểm tra data integrity có ở dashboard và runbook hay phải hỏi thủ công?
- Có Data Owner dự phòng và đường escalation khi incident ngoài giờ không?
- Support có biết giao dịch pending khác failed thế nào không?
- Những thay đổi nào khiến alert phát hiện chậm hoặc dữ liệu bị ghi sai mà không báo lỗi?
- Có cách giảm tác động an toàn trong khi rollback bị chặn không?

### 28.2. Các action item có thể kiểm chứng

| Lỗ hổng | Hành động | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Chỉ test bản A với S1 | Thêm test A + S2 + record B vào pipeline | QA/Release + Data Owner | Enum mới làm compatibility gate fail trước release |
| Schema contract diễn ra cùng release | Tách expand/backfill/switch/contract theo các change có guardrail | Database/Service Owner | Diễn tập rollback trong compatibility window thành công |
| Không biết dữ liệu B đã ghi gì | Instrument event “first new-version write” và data format version | Data Platform | Timeline xác định được record/version exposure |
| Consumer cũ không hiểu event mới | Contract test producer B → consumer A và schema registry policy | Messaging Owner | Test loại payload không tương thích; DLQ không tăng trong drill |
| Không có kênh xử lý pending | Dashboard và reconciliation theo transaction ID | Payment Operations | Test timeout không tạo thu tiền trùng |
| Migration không có checkpoint | Thiết kế checkpoint/drain và khả năng restart idempotent | Data Migration Owner | Drill dừng/tái tiếp tục ở điểm an toàn |
| Không biết trạng thái runtime | Ghi artifact/schema/config revision ở telemetry không nhạy cảm | Platform/SRE | Triage dựng compatibility matrix trong thời gian đã thống nhất |
| Rollback thiếu fallback | Runbook flag-off/read-only/fix-forward có quyền và stop conditions | Service/Incident Process Owner | Tabletop dùng mitigation an toàn khi rollback blocked |
| Chỉ đo 5xx | SLI giao dịch và data invariants theo cohort | Observability | Lỗi semantic vẫn được cảnh báo trong thử nghiệm |

Mỗi item cần **hạn, mức ưu tiên, người sở hữu và phép kiểm tra** theo tổ chức. Đừng coi “đã viết checklist” là bằng chứng người trực có thể thực hành trong incident; phải diễn tập hoặc kiểm thử thực.

### 28.3. Blameless không phải che giấu thao tác

Postmortem vẫn cần timeline ai làm gì theo vai trò, quyết định, bằng chứng và trách nhiệm hoàn thành cải tiến. Nó không nên biến một người deploy thành “nguyên nhân gốc” rồi bỏ qua lỗ hổng ở migration design, compatibility test, feature flags hoặc khả năng quan sát.

## 29. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai hoặc thiếu | Cách thực hành tốt hơn |
|---|---|---|
| “Artifact cũ đã từng chạy ổn nên rollback an toàn.” | Dữ liệu/schema/client/event đã đổi | Test A trên **S2 với dữ liệu B tạo**, cả đọc và ghi |
| “Có down migration thì không sợ.” | Có thể làm mất thông tin hoặc side effect không đảo ngược | Đánh giá reversibility và invariants |
| “Bản mới mới canary 5% nên chưa ghi gì.” | Chỉ một giao dịch B cũng có thể tạo state mới | Kiểm tra first new-data write và cohort |
| “SQL chạy không lỗi là tương thích.” | Có thể default sai, enum bị map nhầm, tiền làm tròn | Kiểm tra semantics và state machine |
| “Chỉ cần check database.” | Event, API, cache, session và provider cũng là data contracts | Compatibility matrix liên thành phần |
| “Cứ kill backfill để freeze.” | Có thể tạo trạng thái dở dang/không nhất quán | Safe checkpoint do Data Owner xác nhận |
| “Timeout nghĩa là thất bại.” | Provider có thể xử lý thành công sau timeout | Source of truth, idempotency, reconciliation |
| “Restore backup là rollback dữ liệu an toàn.” | Có thể mất giao dịch hợp lệ sau backup, lệch queue/provider | RPO, PITR, replay có kiểm soát và thẩm quyền |
| “Một smoke test thành công là đã restored.” | Không bao phủ dữ liệu/tenant/version đặc biệt và lag | SLI phân đoạn, invariants, backlog, stability window |
| “Tỷ lệ lỗi 0% khi traffic giảm là khỏe.” | Request có thể không tới backend | Kiểm tra client, ingress và mẫu số |
| “SEV1 cho phép bỏ safety gate.” | Thao tác phá dữ liệu có thể tạo tác hại lớn hơn | Emergency authority nhanh nhưng vẫn kiểm chứng |
| “Data Owner không trả lời thì tự sửa bảng.” | Thiếu thẩm quyền, có thể mất audit/tiền | Escalation và mitigation an toàn hơn |
| “Rollback blocked thì chỉ còn chờ hotfix.” | Có thể pause, flag-off, read-only, cô lập luồng | Giảm hại song song với test/fix |
| “Đóng incident là xong mọi giao dịch.” | Pending, reconciliation và follow-up vẫn có thể tồn | Restored scope rõ, owner và deadline |

## 30. Bài tập áp dụng có lời giải

### Bài A — Thêm cột nullable có đủ để rollback?

B thêm cột promo_code nullable, không drop trường cũ. Nhưng B cũng thay cách tính tiền dựa trên promo_code; A không biết trường đó.

**Yêu cầu:** Rollback A có an toàn không?

**Gợi ý:** Chưa đủ căn cứ. Cột nullable là tương thích cấu trúc, nhưng A có thể tính sai tiền với đơn dùng promo_code. Cần thử dữ liệu do B tạo, semantics và business invariants, không suy từ tên kiểu cột.

### Bài B — Enum mới

B đã ghi 13 record có trạng thái PENDING_REVIEW. A chỉ xử lý PAID/FAILED, không có fallback safe.

**Yêu cầu:** Chọn rollback, flag-off hay tiếp tục điều tra?

**Gợi ý:** Rollback A **bị chặn** ở khả năng đọc trạng thái mới. Có thể xét flag-off/degraded mode nếu đã kiểm chứng an toàn, song song chuẩn bị compatibility fix, đối soát các record. Không tự map PENDING_REVIEW về FAILED.

### Bài C — Default nguy hiểm

S2 thêm trường currency NOT NULL DEFAULT 'USD'. A không truyền currency, hệ thống có khách hàng dùng VND.

**Yêu cầu:** SQL insert từ A có thể thành công không, và điều đó chứng minh gì?

**Gợi ý:** Có thể insert thành công nhưng ghi sai currency cho người dùng VND. Phải kiểm tra nghiệp vụ, không chỉ constraint hoặc status code.

### Bài D — Backfill dở dang

Job chuyển order_state tới lifecycle_state đã xử lý 70% partition; người trực muốn kill job và rollback A.

**Yêu cầu:** Các thông tin còn thiếu?

**Gợi ý:** Checkpoint, dữ liệu nào đã chuyển, idempotency của job, A đọc/ghi hai loại record ra sao, có transaction nhất quán không, consumer phụ thuộc gì. Data Owner phải xác nhận safe stopping point.

### Bài E — Event mới trong queue

Producer B gửi event v2, consumer A chỉ parse v1. API B lỗi nên đội muốn rollback cả producer và consumer về A.

**Yêu cầu:** Rủi ro?

**Gợi ý:** Event v2 còn trong queue có thể retry/đi DLQ hoặc bị ack sai. Cần producer/consumer compatibility matrix, backlog theo schema version, adapter/drain và invariant trước khi rollback.

### Bài F — Down migration có thể mất thông tin

S2 gộp hai trạng thái PENDING_PROVIDER và PENDING_USER thành PENDING. Down migration dự định tách lại dựa vào một cờ đã bị xóa.

**Yêu cầu:** Vì sao script “down” không bảo đảm an toàn?

**Gợi ý:** Không có cách suy ngược chắc chắn trạng thái gốc; có nguy cơ mất thông tin và xử lý thanh toán sai. Cần xem dữ liệu gốc/audit và cách phục hồi có kiểm chứng, không chạy ngược mù.

### Bài G — Thử nghiệm sai hướng

Pipeline test cho thấy B đọc thành công các record do A tạo. Kỹ sư nói “đủ backward compatibility để rollback A”.

**Yêu cầu:** Test gì còn thiếu?

**Gợi ý:** **A đọc dữ liệu B đã tạo** và **A ghi vào S2**, cùng contract của queue/API/cache. Test B đọc A chỉ kiểm tra một chiều khác.

### Bài H — Tính RPO khi restore

Backup đáng tin gần nhất ở 09:00, hiện tại 09:25. Từ 09:00 có 4.000 giao dịch hợp lệ đã được ghi, và không có cơ chế replay đã kiểm chứng.

**Yêu cầu:** Có thể restore rồi công bố “không mất dữ liệu” không?

**Gợi ý:** Không. Có nguy cơ mất các giao dịch sau 09:00 và lệch provider/queue, cần xác định RPO thực, thẩm quyền và phương án reconciliation. 25 phút không tự động tương đương RPO đã chấp nhận.

### Bài I — Timeout và trùng tiền

Client timeout 200 request, provider xác nhận đã thành công 87 giao dịch. Sau rollback, đội đề nghị replay tất cả request timeout.

**Yêu cầu:** Quyết định nào phù hợp?

**Gợi ý:** Không replay tất cả. Đối soát theo business transaction ID và idempotency, phân loại đã thành công/pending/failed, chỉ xử lý tiếp trường hợp có phép thực hiện an toàn. Giữ audit và người sở hữu.

### Bài J — Cache format mới

Sau khi rollback A, login bắt đầu lỗi ở những người dùng có session tạo bởi B; người dùng mới thì đăng nhập được.

**Yêu cầu:** Vì sao smoke test không bắt lỗi và nên kiểm tra gì?

**Gợi ý:** Smoke test chỉ dùng session mới, chưa phủ cache/session do B ghi. Cần versioned session compatibility, kiểm thử người dùng hiện hữu, chiến lược invalidation giới hạn và đánh giá tác động nếu phải đăng nhập lại.

### Bài K — Dữ liệu đã restored nhưng SLI tổng thể xanh

Checkout global SLI đạt 99,95%, nhưng 100% giao dịch của một tenant lớn bị từ chối do enum mới.

**Yêu cầu:** Có thể công bố restored không?

**Gợi ý:** Không cho toàn bộ. Phải kiểm tra theo tenant/region/hành trình và invariants dữ liệu. SLI tổng hợp có thể che ảnh hưởng nghiêm trọng ở phân đoạn nhỏ.

### Bài L — Rollback code hay fix-forward?

A chưa hiểu data format mới nên rollback bị chặn. B bị lỗi một hàm định dạng, có patch đã review và test dữ liệu đại diện, có canary/stop condition. Một flag có thể tắt nhánh lỗi ngay.

**Yêu cầu:** Thứ tự hành động có ích?

**Gợi ý:** Đánh giá và thực hiện flag-off an toàn để giảm tác động; đồng thời triển khai compatibility fix-forward có kiểm chứng qua canary. Không ép rollback A thiếu tương thích. Sau đó bàn giao hậu quả tồn và chuẩn bị phòng vệ lâu dài.

### Bài M — Mức độ an toàn của một truy vấn

Trong incident, một người chạy COUNT/GROUP BY toàn bộ bảng payments hàng tỷ dòng trên primary để tìm enum mới.

**Yêu cầu:** Rủi ro và lựa chọn khác?

**Gợi ý:** Query có thể tăng I/O, chậm giao dịch đang lỗi và rò dữ liệu nếu kết quả bị chia sẻ rộng. Ưu tiên metric/aggregate có sẵn, catalog, read replica và truy vấn có giới hạn đã được DB owner đánh giá; không đánh đổi tải production chỉ để lấy một con số.

### Bài N — Kết luận sau incident

Bản postmortem viết: “Kỹ sư đã chậm rollback vì lo schema; lần sau phải quyết đoán hơn.”

**Yêu cầu:** Viết lại thành bài học hệ thống.

**Gợi ý:** Tại thời điểm quyết định có khả năng mất dữ liệu thật nên kiểm tra là hợp lý. Hành động cần cải tiến gồm compatibility test tự động, migration design giữ đường rollback, decision log và preflight theo từng release, tránh phải hỏi thủ công khi khẩn. Vẫn có owner và phép thử cho từng cải tiến.

## 31. Checklist cuối bài: đủ tương thích mới rollback

Trước khi kỹ sư thực hiện rollback, hãy kiểm tra:

- [ ] **Tác động:** Hành trình người dùng, phạm vi, SEV, xu hướng và nguy cơ dữ liệu có bằng chứng?
- [ ] **Vai trò:** IC, technical lead, release owner, Data Owner và authority liên quan có người nhận?
- [ ] **Artifact:** Biết chính xác revision đang chạy và artifact rollback dự kiến, không suy từ tag “latest”?
- [ ] **Schema effective:** Xác minh version/schema thực và migration áp dụng, không chỉ file source?
- [ ] **Dữ liệu B:** Xác định các loại record/state B đã ghi, thời điểm đầu tiên và phạm vi?
- [ ] **Old reader/new data:** A đọc/hiểu đúng dữ liệu do B tạo, kể cả enum và giá trị biên?
- [ ] **Old writer/new schema:** A ghi đúng vào S2, không vi phạm constraint hoặc làm sai business semantics?
- [ ] **Mixed versions:** A/B cùng chạy, consumer/producer và client/server có an toàn?
- [ ] **DDL:** Drop/rename, type, default, NOT NULL, unique, trigger, stored procedure, IAM đã được xem xét?
- [ ] **Migration:** Backfill, dual-write, checkpoint, lock và điều kiện dừng có trạng thái rõ?
- [ ] **Async:** Queue/event schema, message in-flight, retries, DLQ và outbox có phương án?
- [ ] **Cache/session:** Định dạng do B ghi được A đọc hoặc có kế hoạch chuyển đổi có kiểm chứng?
- [ ] **External side effects:** Giao dịch provider, webhook, email và các tác vụ không đảo ngược được quản lý?
- [ ] **Idempotency:** Không replay giao dịch unknown hoặc ghi trùng do timeout?
- [ ] **Backup/replication:** Nguồn ghi, RPO, PITR, lag và tính đúng được kiểm tra khi liên quan?
- [ ] **Safety gate:** Không có nguy cơ mất/sai dữ liệu không chấp nhận hoặc thông tin bắt buộc chưa kiểm chứng?
- [ ] **Mitigation khác:** Pause, flag-off, read-only, fix-forward hoặc cô lập traffic đã được cân nhắc?
- [ ] **Thao tác:** Có owner, quyền, phạm vi, expected signal, stop condition, fallback và decision log?
- [ ] **Khôi phục:** SLI, traffic, hành trình end-to-end, invariants, queue và stability window được xác minh?
- [ ] **Hậu quả tồn:** Giao dịch pending, mismatch, ticket và dữ liệu cần sửa có owner/hạn?
- [ ] **Truyền thông:** Mức chắc chắn, tác động, hướng dẫn an toàn và mốc cập nhật tiếp theo rõ?
- [ ] **Học hỏi:** Postmortem, compatibility tests, runbook và diễn tập đã có action items kiểm chứng được?

Bốn câu hỏi chốt khi nhận đề xuất “rollback ngay”:

> **Phiên bản cũ có đọc và ghi đúng dữ liệu đã được phiên bản mới tạo ra không?**  
> **Có schema, message, cache, client hoặc tác dụng phụ ngoài database nào còn theo phiên bản mới không?**  
> **Nếu rollback không an toàn, bước giảm hại nào có thể làm ngay mà không phá dữ liệu?**  
> **Bằng chứng nào cho thấy người dùng đã phục hồi và các trạng thái còn tồn được quản lý?**

**Kiểm tra tương thích dữ liệu và schema trước rollback là một cổng an toàn thiết yếu của Incident Management**, không phải thủ tục hình thức làm chậm người trực. Chuẩn bị schema evolution có cửa sổ tương thích, compatibility matrix đọc/ghi, migration có checkpoint, khả năng quan sát dữ liệu và runbook được diễn tập giúp đội quyết định nhanh hơn mà không đánh đổi tính đúng. Một incident được xử lý tốt là incident mà người dùng được bảo vệ, dịch vụ được khôi phục theo bằng chứng, những hậu quả còn lại có người chịu trách nhiệm và hệ thống có khả năng ứng phó tốt hơn trong lần sau.
