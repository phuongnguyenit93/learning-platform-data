# Không copy sang môi trường khác: tối thiểu hóa luồng dữ liệu giữa production, test và các hệ thống bên ngoài

**Không copy sang môi trường khác** là nguyên tắc **không tự ý đưa dữ liệu từ môi trường đang xử lý thật sang một môi trường, tài khoản, vùng lưu, công cụ hoặc bên nhận khác** chỉ để thuận tiện phát triển, kiểm thử, phân tích hay khắc phục lỗi. Trọng tâm là **giảm số lần dữ liệu được nhân bản, số nơi tồn tại và số người/dịch vụ có thể tiếp cận dữ liệu**, đặc biệt với dữ liệu cá nhân, tài chính, xác thực và tài liệu nội bộ.

Bài thuộc chương **Minimization xử lý** trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử** trên toàn vòng đời. Nguyên tắc không copy phải gắn với **data inventory, data map, quyền truy cập, chính sách môi trường và việc kiểm tra các bản dẫn xuất**.

> **Quy tắc vận hành:** Dữ liệu production **không được sao chép vào development, staging, test, máy cá nhân hoặc công cụ bên thứ ba theo mặc định**. Nếu có nhu cầu hợp lệ đặc biệt, phải chứng minh vì sao dữ liệu giả/đã rút gọn không đủ, xác định phạm vi tối thiểu và chỉ cho phép qua luồng được phê duyệt, có bảo vệ và khả năng dọn sạch. Quy tắc này không có nghĩa phải bỏ các bản backup/DR được thiết kế và phê duyệt để bảo đảm phục hồi.

## 1. Vì sao đây là minimization của quá trình xử lý?

Nhiều tổ chức đã hạn chế **thu thập** ở biểu mẫu và đã có thời hạn **lưu trữ**, nhưng vẫn phát sinh bản sao trong quá trình vận hành:

- Developer tải database production để tái hiện một lỗi hiếm.
- CI tạo bản snapshot rồi khôi phục vào môi trường integration test.
- Staging được “làm mới” từ production theo lịch.
- Nhân viên xuất CSV khách hàng và mở trong spreadsheet trên máy cá nhân.
- Đội phân tích copy bảng chứa PII sang notebook hoặc warehouse thử nghiệm.
- Support đưa nội dung ticket và log có dữ liệu cá nhân lên hệ thống chat hoặc dịch vụ AI ngoài luồng được duyệt.
- Một job OCR, DLP hoặc search đưa PDF nguồn cùng metadata sang dịch vụ khác.
- Công cụ backup/DR copy dữ liệu sang account/region mới nhưng không cập nhật data map.
- Event replay, queue, dead-letter queue và các bản preview vô tình giữ payload gốc.

Mỗi bản copy là một **đường xử lý mới**: phát sinh người nhận, quyền, vị trí lưu, hạn giữ, rủi ro mất kiểm soát và nghĩa vụ xử lý. Ngay cả khi bản gốc nằm trong kho `RESTRICTED`, bản sao ở staging thiếu giám sát có thể **không được bảo vệ tương đương**.

### Bốn câu hỏi tối thiểu hóa

Trước khi tạo bản sao, phải trả lời:

1. **Có thực sự cần copy không?** Có thể debug bằng correlation ID, test synthetic, query tổng hợp hoặc phân tích tại nguồn không?
2. **Nếu cần, cần copy cái gì?** Một số field, record, tập đã biến đổi hay toàn bộ volume?
3. **Đến đâu và ai được sử dụng?** Tenant, environment, account, region, vendor, workspace và quyền cụ thể?
4. **Khi nào kết thúc và xóa ra sao?** TTL, lineage, bản tạm, log, backup, export và bằng chứng xóa?

Một câu trả lời “đã mã hóa rồi nên copy được” là **không đủ**: mã hóa bảo vệ một phần rủi ro, không tạo mục đích hợp lệ hoặc quyền xử lý mới.

## 2. Thế nào là “môi trường khác”?

**Môi trường** không chỉ là giá trị `SPRING_PROFILES_ACTIVE=dev` hay tên cụm Kubernetes. Nó có thể là một **ranh giới vận hành và tin cậy** khác.

| Ranh giới | Ví dụ | Tại sao cần xét riêng? |
| --- | --- | --- |
| **Lifecycle** | Production → staging/test/dev. | Quyền, log, số người dùng, quy trình dọn và độ ổn định bảo vệ khác nhau. |
| **Tài khoản/tenant cloud** | Account production → account sandbox. | IAM, bucket policy, KMS key, audit và chủ sở hữu khác. |
| **Vùng lưu/địa lý** | Region chính → region khác. | Có thể thay đổi phạm vi lưu và nghĩa vụ hoặc điều kiện xử lý. |
| **Thiết bị cá nhân** | DB production → laptop/USB. | Mất khả năng kiểm soát thiết bị, sao lưu và thu hồi. |
| **Công cụ SaaS** | Ticket/CRM → bảng tính, chatbot, notebook, AI tool. | Bên nhận/retention/training/log có thể khác; cần đánh giá chính thức. |
| **Hệ thống nội bộ khác** | Orders DB → warehouse/feature store/search index. | Dù cùng tổ chức vẫn là mục đích, quyền và bản sao mới. |
| **Đối tác** | Export dữ liệu giao hàng sang nhà vận chuyển. | Phải có mục đích, tập field, điều kiện xử lý và phạm vi tiếp nhận. |
| **Vùng DR/backup** | Database chính → recovery account. | Có thể bắt buộc cho availability nhưng vẫn cần cô lập, quyền, TTL, restore. |

Chỉ đổi tên môi trường từ `prod` thành `staging` **không làm giảm độ nhạy cảm** của dữ liệu bên trong. Một clone database production ở staging vẫn có thể chứa tên, địa chỉ, giao dịch, hợp đồng, session token và secret như nguồn.

### Ba tình huống cần phân biệt

- **Sao chép ngoài nhu cầu:** tải toàn bộ database về laptop để thử một màn hình. Mặc định không cho phép.
- **Dòng xử lý nghiệp vụ đã được duyệt:** truyền đúng trường giao hàng cho đơn vị vận chuyển. Không phải copy tùy tiện, nhưng vẫn phải tối thiểu hóa và kiểm soát.
- **Sao lưu và khôi phục có căn cứ:** bản backup/DR cô lập để đáp ứng RPO/RTO và nhu cầu phục hồi. Có thể cần thiết, song không được biến nó thành nguồn dữ liệu test dùng tự do.

## 3. Một bản copy làm thay đổi điều gì trong mô hình rủi ro?

Hãy xem một bản ghi đơn hàng production chứa tên, số điện thoại, địa chỉ, số tiền và mã thanh toán tham chiếu.

| Thuộc tính | Tại nguồn production | Khi copy sang staging không kiểm soát |
| --- | --- | --- |
| Chủ sở hữu | Đơn vị quản lý giao dịch được phân công. | Có thể không rõ ai chịu trách nhiệm dataset thử nghiệm. |
| Danh tính người truy cập | Service account/nhân sự được cấp theo nhiệm vụ. | Developer, tester, vendor và job tự động có quyền rộng hơn. |
| Mục đích | Xử lý đơn và các mục đích đã đánh giá. | “Để test” quá rộng, chưa xác định trường cần dùng. |
| Dữ liệu | Record thực có PII và metadata liên kết. | Toàn bộ bản copy, kể cả trường không dùng trong test. |
| Bảo vệ | Quyền, audit, retention được quản trị. | Có thể khác cấu hình IAM, trace và chính sách lưu. |
| Vòng đời | Theo giao dịch/nghĩa vụ. | Bản test tồn tại không có TTL và bị snapshot thêm. |
| Xóa | Job hoặc yêu cầu theo asset nguồn. | Không có lineage để áp yêu cầu xóa vào bản clone. |

**Rủi ro tăng theo phạm vi, không chỉ theo byte.** Copy một file CSV nhỏ chứa credential thật tới nơi có quyền quá rộng có thể nguy hiểm hơn copy dataset synthetic lớn. Vì vậy cần xét **mức nhạy cảm, khả năng liên kết, khả năng sử dụng thông tin và số người có quyền**.

## 4. Bốn nguyên tắc thiết kế: default deny, need-to-copy, least data, limited lifetime

### 4.1. Default deny với dữ liệu production

Không tạo “nút refresh staging from production” mở sẵn cho mọi thành viên. Nếu một automation phát hiện `source_environment=production` và `destination_environment=nonproduction`, nó nên **chặn hoặc buộc đi qua copy gate** theo chính sách.

Trạng thái thiếu metadata hoặc không phân loại được **không được coi là Public**. Tạm dừng tác vụ, bảo vệ nguồn và yêu cầu phân loại/đánh giá.

### 4.2. Need-to-copy thay vì “có quyền SELECT là được copy”

Quyền đọc một record để hỗ trợ khách không mặc nhiên là quyền xuất toàn bộ bảng. Một hành động `VIEW_ORDER` khác `EXPORT_CUSTOMER_DATA`, `CREATE_SNAPSHOT`, `RESTORE_TO_STAGING` hoặc `SEND_TO_VENDOR`.

**Quyền đọc tại nguồn và quyền tạo bản sao ở đích phải được xét riêng**. Copy gate cần biết subject, action, asset, purpose, recipient/destination, version và hạn dùng.

### 4.3. Ít dữ liệu nhất

Thứ tự ưu tiên:

1. Không copy, dùng mô tả lỗi/test case và dữ liệu giả.
2. Tạo **synthetic dataset** phù hợp để kiểm thử.
3. Dùng **tập trường và record tối thiểu**, đã biến đổi/khử định danh thích hợp và được kiểm chứng khi có mục đích rõ.
4. Chỉ cân nhắc **bản dữ liệu thật hạn chế** khi không có giải pháp thay thế đáp ứng nhu cầu, qua quy trình ngoại lệ có quyền.
5. Không dùng full production clone như lựa chọn mặc định.

### 4.4. Thời hạn hữu hạn

Bất cứ bản copy ngoại lệ nào cũng phải có:

- Asset ID/lineage và chủ sở hữu.
- Ngày/điều kiện hết hạn và người chịu trách nhiệm dọn.
- Quyền truy cập giới hạn cho tác vụ.
- Cơ chế vô hiệu hóa sau khi hoàn tất.
- Xác minh xóa bản tạm, bản phục hồi, cache và nơi liên quan theo khả năng kiểm soát.

**TTL không tự động xóa mọi dữ liệu** nếu job lỗi, file đã tải về hoặc backup giữ lâu hơn. Cần đối soát thực tế.

## 5. Lập data inventory và data map theo các điểm copy

Muốn ngăn copy, trước hết cần biết **tài sản nào có thể được copy, qua đâu, bởi ai và theo chính sách nào**.

| Field inventory | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `source_asset_id` | Nguồn dữ liệu có ID ổn định. | `orders_primary` |
| `classification` | Nhãn hiện hành của nguồn. | `CONFIDENTIAL` |
| `data_categories` | Personal, financial, contractual, credential... | `PERSONAL`, `FINANCIAL` |
| `source_environment` | Environment/account/vùng nguồn. | `production` |
| `destination_environment` | Environment/account/vùng nhận. | `integration-test` |
| `purpose` | Mục đích đã xét. | `REPRODUCE_VALIDATION_BUG` |
| `owner` | Người/nhóm chịu trách nhiệm. | Data owner và technical owner |
| `copy_method` | Export, snapshot restore, CDC, SQL dump, API, vendor. | `approved_subset_export` |
| `fields_and_records` | Trường, tập record và phép biến đổi. | `synthetic_only` |
| `approval_ref` | Bằng chứng quyết định nếu cần. | `approval_58` |
| `lineage` | Bản dẫn xuất từ nguồn/phiên bản nào. | `dataset_test_24` |
| `allowed_recipients` | Ai được đọc/sử dụng. | QA Team được phân công |
| `expiry` | Hết hạn hoặc trigger kết thúc. | Sau hoàn tất test được duyệt |
| `deletion_evidence` | Đã xóa ở đâu và còn bản nào. | `cleanup_receipt_7` |

Không nhất thiết ghi nội dung của record vào bảng quản trị. **Inventory metadata cũng cần giới hạn quyền và retention**, vì ID/lineage có thể liên kết tới cá nhân.

### Sơ đồ luồng tối ưu

```mermaid
flowchart LR
    PROD[("Production DB + nhãn")] --> APP["Luồng nghiệp vụ đã duyệt"]
    PROD --> BK[("Backup / DR cô lập")]
    PROD --> GATE["Copy Gate / Policy Enforcement"]
    GATE -->|"Mặc định DENY"| STOP["Dừng tác vụ sai phạm vi"]
    GATE -->|"Ngoại lệ được duyệt"| TRANS["Subset + transform + validate"]
    SYN["Synthetic Data Generator"] --> TEST[("Dev / Staging / Test")]
    TRANS --> TEST
    TEST --> CLEAN["TTL / Cleanup / Reconcile"]
    BK --> REST["Restore drill cô lập"]
    REST --> CLEAN
    APP --> PARTNER["Đối tác nhận field tối thiểu"]
```

Sơ đồ **không yêu cầu** luôn phải chạy nhánh ngoại lệ. Nhánh chính cho dev/test nên là **synthetic data**, còn backup/DR là dòng bảo vệ availability với kiểm soát độc lập.

## 6. Điều gì thường khiến production data bị copy “vô tình”?

| Điểm phát sinh | Ví dụ kỹ thuật | Nguy cơ |
| --- | --- | --- |
| **DB dump** | `pg_dump`, export SQL, dump qua GUI. | Mang cả bảng/field không cần, dữ liệu ở file local. |
| **Storage snapshot/clone** | Tạo volume từ snapshot production để test. | PII và secret ở cấp filesystem. |
| **Object export** | Tải cả bucket ảnh/chứng từ. | File PDF/ảnh chứa thông tin ẩn và metadata. |
| **Backup restore** | Khôi phục prod backup lên staging. | Tái hiện raw dữ liệu và quyền khác nguồn. |
| **CDC/event replay** | Dùng broker topic thật để test consumer. | Payload thật vào queue, DLQ, log thử nghiệm. |
| **Search/analytics** | Copy index, feature store, warehouse extract. | Dữ liệu tổng hợp hoặc vector có thể còn khả năng liên kết. |
| **CI/CD artifact** | Chạy test rồi đính kèm database fixture/log vào build artifacts. | Bản copy sống lâu và nhiều người tải. |
| **Issue tracker** | Đính kèm screenshot lỗi có tên/địa chỉ. | Chia sẻ ngoài need-to-know. |
| **Remote debugging** | Trả response hoặc heap dump lên service chẩn đoán. | Memory có thể chứa token/PII. |
| **AI/copilot/notebook** | Paste log, file thật hoặc truy vấn khách hàng. | Bên nhận và điều kiện xử lý thay đổi. |
| **Laptop/file share** | CSV được lưu ở Downloads và sync cloud cá nhân. | Mất lineage, không thu hồi được. |

Một kiểm soát chỉ đặt tại database export **không bao quát** snapshot, CDC, file upload, screenshot, copy/paste hoặc vendor API. Cần kết hợp **phòng ngừa, giám sát và quản trị hành vi**.

## 7. Data classification là đầu vào, không phải giấy phép copy

Một file `PUBLIC` đã được duyệt có thể được phân phối ở những kênh phù hợp; nhưng không có nghĩa mọi bản nháp, ghi chú hoặc log đi cùng nó cũng Public.

Một asset `INTERNAL` có thể vẫn chứa dữ liệu thuộc mục đích xử lý hạn chế. Một asset `CONFIDENTIAL` có thể gồm dữ liệu tài chính/khách hàng cần thiết cho production nhưng **không có nhu cầu tồn tại trong staging**.

| Nhãn/điều kiện | Hướng xử lý khi có yêu cầu copy tới môi trường khác |
| --- | --- |
| `PUBLIC` đã phê duyệt đúng bản | Kiểm tra quyền công bố, destination, integrity, nội dung ẩn và mục đích. |
| `INTERNAL` | Không mặc định cho copy sang mọi workspace. Xác định owner, purpose, recipient, scope. |
| `CONFIDENTIAL` | Mặc định chặn ngoài các luồng được quản trị; ưu tiên synthetic/aggregate. |
| `RESTRICTED` | Cần giới hạn mạnh, chứng minh không có phương án ít dữ liệu hơn và thẩm quyền phù hợp nếu ngoại lệ. |
| `UNCLASSIFIED_PENDING` | Chặn hoặc cách ly/đưa review; không suy là an toàn. |
| Category `CREDENTIAL` | Không copy secret thật sang dev/test; tạo secret riêng theo môi trường, quản lý rotation. |
| Category `PERSONAL` | Xét mục đích, quyền, tính cần thiết, nhận diện và điều kiện xử lý có liên quan. |

**Nhãn không tự chứng minh lawful basis hoặc quyền chia sẻ.** Policy cần kết hợp tenant, owner, category, người nhận, mục đích, hành động, lifecycle và trạng thái approval.

## 8. Thiết kế môi trường non-production không cần dữ liệu khách thật

Cách bền vững là **thiết kế môi trường kiểm thử độc lập về dữ liệu**.

### 8.1. Synthetic data có tính thực tế nghiệp vụ

Dữ liệu synthetic cần phản ánh những thuộc tính mà test thực sự kiểm tra:

- **Schema và constraint:** kiểu dữ liệu, not-null, khóa ngoại, unique index.
- **Quan hệ:** khách hàng — đơn hàng — giao vận — giao dịch, nhưng tất cả định danh giả.
- **Dải dữ liệu:** ngắn/dài, rỗng/null, nhiều ngôn ngữ, ký tự Unicode.
- **Trạng thái:** đơn mới, đang giao, hủy, hoàn, giao muộn, retry.
- **Đặc điểm hiệu năng:** số record, phân bố kích thước, độ chọn lọc của index.
- **Trường hợp biên:** timezone, dấu, duplicate event, out-of-order message, khóa ngoại thiếu, version conflict.
- **Nội dung tài liệu:** PDF/DOCX/XLSX/PPTX chứa metadata, comment, hidden sheet và ký tự giả có kiểm soát để test DLP.

**Synthetic không nhất thiết “giống production y nguyên”**. Nó phải đáp ứng **mục tiêu test được diễn đạt thành điều kiện cụ thể**. Nếu một lỗi chỉ xảy ra với chuỗi UTF-8 dài, cần tạo chuỗi giả có đặc điểm tương ứng, không cần bản ghi của khách thật.

### 8.2. Fixture chuẩn theo use case

| Bài test | Tập fixture có thể đủ | Không cần copy |
| --- | --- | --- |
| Validate số điện thoại | Số giả hợp định dạng và sai định dạng. | Danh sách số khách production. |
| Xử lý đơn hàng hoàn | Đơn synthetic với trạng thái `REFUND_PENDING`. | Toàn bộ lịch sử thanh toán khách. |
| SQL migration | Schema, dữ liệu giả đại diện, số lượng đủ đo. | Database production clone nếu chưa chứng minh cần. |
| Xử lý PDF | PDF giả có trang scan, text layer và file nhúng giả. | Chứng từ/giấy tờ thật. |
| Kiểm tra tải cao | Dataset sinh đúng kích thước/phân bố được mô phỏng. | Copy raw giao dịch để đủ volume. |
| Lỗi race condition | Generator tạo event trễ/trùng/sai thứ tự. | Replay topic production chứa PII. |

Để tránh test “xanh giả”, nên có **contract tests, kiểm tra constraint, giả lập phân bố và kiểm chứng với telemetry tổng hợp**. Nếu synthetic không tái hiện lỗi, hãy xác định **đặc trưng tối thiểu bị thiếu** trước khi xin dữ liệu thật.

## 9. SQL ví dụ: tạo dữ liệu kiểm thử từ đầu

Giả sử ứng dụng cần kiểm tra truy vấn danh sách đơn có khách, trạng thái và tổng tiền. Test có thể dùng bảng/ID giả phù hợp, **không dựa vào dump production**.

```sql
-- Ví dụ cho database test chuyên dụng; không chạy lên production.
-- Tất cả định danh và địa chỉ là dữ liệu giả.
INSERT INTO test_customers (customer_id, display_name, email)
VALUES
  ('cust-demo-01', 'Khách hàng mẫu A', 'a@example.invalid'),
  ('cust-demo-02', 'Khách hàng mẫu B', 'b@example.invalid');

INSERT INTO test_orders (order_id, customer_id, status, amount_minor, currency)
VALUES
  ('ord-demo-01', 'cust-demo-01', 'SHIPPING', 250000, 'VND'),
  ('ord-demo-02', 'cust-demo-01', 'REFUND_PENDING', 175000, 'VND'),
  ('ord-demo-03', 'cust-demo-02', 'CANCELLED', 89000, 'VND');
```

Dữ liệu và tên bảng chỉ minh họa; schema thực tế có thể dùng UUID, numeric ID hoặc constraint khác. Nếu test cần UUID thì **generator phải tạo UUID giả hợp lệ**, không lấy ID production. Sử dụng domain dành cho ví dụ như `example.invalid`, tránh phát email/SMS/hóa đơn thật từ môi trường test.

### Không cho test gọi hệ thống thật

Dữ liệu giả cũng có thể gây hậu quả nếu staging dùng **API key production**:

- Gửi email/SMS cho địa chỉ hoặc số được nhập ngoài ý muốn.
- Tạo vận đơn hoặc giao dịch tài chính thật.
- Ghi bản thử nghiệm vào CRM/ERP production.
- Ghi lại vào webhook người dùng thật.

Cần **sandbox credentials**, mock server, network allowlist và cấu hình fail-closed cho endpoint ngoại vi; không coi “dữ liệu giả” là đủ nếu kênh tác động vẫn là production.

## 10. Masking và de-identification: điều gì chưa đủ an toàn?

Một cách hay được đề xuất là **copy prod sang staging rồi mask email/số điện thoại**. Điều này có thể giảm một số rủi ro, nhưng **không mặc định đạt minimization**.

Các vấn đề thường gặp:

1. **Copy raw trước khi mask:** dữ liệu đã xuất hiện ở file dump, network, temporary disk, job log hoặc backup đích.
2. **Bỏ sót trường:** PII có thể nằm trong `notes`, JSON, attachment, ảnh, PDF, comment, hidden sheet, search index.
3. **Liên kết bảng:** dù tên/email thay đổi, `customer_id`, đơn hàng, thời gian và địa chỉ rút gọn vẫn cho phép nhận diện.
4. **Mẫu giữ nguyên phân bố quá đặc trưng:** một đơn hàng hiếm hoặc mẫu giao dịch có thể giúp tái nhận diện.
5. **Tokenization có key mapping:** nếu còn khả năng tra ngược thì dữ liệu vẫn cần bảo vệ phù hợp.
6. **Bản cũ sống lâu:** dữ liệu đã được xử lý ở đích nhưng snapshot/export trước biến đổi chưa xóa.
7. **Mask chưa đủ mạnh:** chỉ che bốn số đầu còn lại nhiều chi tiết, không phải ẩn danh.
8. **Hash trực tiếp định danh:** giá trị miền nhỏ hoặc dễ đoán có thể bị dò bằng dictionary attack; hash không tự tạo anonymization.

**Biện pháp tốt hơn:** nếu thật sự cần biến đổi dữ liệu nguồn thật, thực hiện **trong một vùng xử lý production hoặc vùng kiểm soát tương đương**, áp dụng allowlist và kiểm tra đầu ra **trước khi** bản dẫn xuất được phép đi sang non-production. Không bao giờ dùng “đã chạy một script mask” làm bằng chứng duy nhất để hạ mức bảo vệ.

### So sánh biện pháp

| Biện pháp | Có thể phù hợp khi | Giới hạn |
| --- | --- | --- |
| **Synthetic from scratch** | Test logic, giao diện, constraint, hiệu năng mô phỏng. | Cần đầu tư giữ đúng schema và tình huống biên. |
| **Field projection/subset** | Consumer chỉ cần ít trường/record. | ID/tổ hợp còn có thể liên kết người thật. |
| **Redaction** | Phát hành file/tài liệu đã loại nội dung. | Phải xác minh cả metadata/phiên bản/file nhúng. |
| **Generalization/aggregation** | BI cần số liệu theo vùng/kỳ. | Nhóm nhỏ và phép lọc kết hợp có thể tiết lộ cá nhân. |
| **Pseudonymization/tokenization** | Cần quan hệ liên kết được quản lý. | Có thể truy ngược hoặc tái nhận diện, vẫn cần quyền/retention. |
| **Masking một phần** | Chỉ cần hint nhận diện ở giao diện. | Thường không đủ để đưa bản copy production sang staging. |
| **Anonymization được đánh giá** | Đầu ra thật sự không còn nhận diện theo bối cảnh áp dụng. | Cần đánh giá phương pháp, nguy cơ phụ trợ và tái nhận diện theo thời gian. |

Nếu không thể xác minh đầu ra có giảm rủi ro đủ mức cho đích, **không thực hiện copy theo đường non-production**.

## 11. Kiến trúc Copy Gate: phê duyệt hành động, không chỉ nhãn

**Copy Gate** là một điểm kiểm soát logic hoặc dịch vụ được đặt tại đường **export, snapshot restore, dataset publish hoặc vendor transfer**. Nó đánh giá yêu cầu trước khi dữ liệu rời phạm vi nguồn.

Một quyết định tối thiểu cần:

- **Subject:** người hoặc service account, vai trò, tenant, quyền hiện hành.
- **Action:** `EXPORT_SUBSET`, `RESTORE_SNAPSHOT`, `COPY_OBJECTS`, `REPLAY_TOPIC`.
- **Object:** asset ID, classification, category, record scope và source version.
- **Purpose:** test cụ thể, investigation, DR, migration hay nhu cầu nghiệp vụ đã được đánh giá.
- **Destination:** environment, account, region, hệ thống, người nhận, mức bảo vệ.
- **Transformation:** synthetic, subset, redaction, aggregation hoặc không biến đổi.
- **Lifecycle:** approved expiry, owner, delete plan, retention và legal hold nếu liên quan.
- **Evidence:** decision ID, policy version, scan/QA, lý do ngoại lệ.

### Effect của policy

| Effect | Khi nào dùng | Hành vi bắt buộc |
| --- | --- | --- |
| `DENY` | Copy production → non-prod không có scope hợp lệ. | Không bắt đầu export/snapshot restore. |
| `REQUIRE_REVIEW` | Nhu cầu ngoại lệ có dữ liệu nhạy cảm. | Giữ nguyên bảo vệ, chờ approval đúng phiên bản. |
| `PERMIT_SYNTHETIC` | Test chỉ cần dữ liệu giả. | Generator tạo dữ liệu, không đọc raw prod. |
| `PERMIT_WITH_OBLIGATIONS` | Dòng chuyển đã có căn cứ và tập dữ liệu giới hạn. | Kiểm tra projection, quyền đích, mã hóa, expiry, evidence. |
| `INDETERMINATE` | Thiếu label, policy server lỗi hoặc đích chưa xác minh. | Không tự mở quyền, xử lý theo chế độ an toàn được thiết kế. |

**Deny-by-default không có nghĩa dừng mọi hoạt động hợp lệ**: ứng dụng có thể dùng synthetic fixture, mock, summary hoặc workflow xử lý sự cố trong phạm vi được duyệt. Điều cấm là **tự ý copy raw dữ liệu nhạy cảm để vượt trở ngại**.

## 12. Policy-as-code cho luồng dữ liệu qua môi trường

Ví dụ cấu hình dưới đây là **DSL minh họa**, không phải cú pháp trực tiếp của một công cụ policy cụ thể:

```yaml
policy_id: cross_environment_data_copy
version: 5
owner: security_data_governance
default_effect: DENY
rules:
  - id: allow_generated_synthetic_for_test
    when:
      source_type: GENERATED_SYNTHETIC
      destination.environment_in: [development, staging, integration_test]
      destination.is_approved: true
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      - use_nonproduction_secrets
      - block_production_service_endpoints
      - enforce_dataset_expiry

  - id: protect_production_to_nonprod
    when:
      source.environment: production
      destination.environment_in: [development, staging, integration_test, local]
    effect: DENY
    reason: PRODUCTION_DATA_COPY_NOT_APPROVED

  - id: route_exception_to_review
    when:
      request.kind: EXCEPTION_REVIEW
      source.environment: production
      destination.is_approved: true
    effect: REQUIRE_REVIEW
    obligations:
      - verify_business_need
      - minimize_fields_and_records
      - validate_transformation_at_source
      - record_lineage_and_expiry

  - id: controlled_disaster_recovery
    when:
      request.kind: APPROVED_RECOVERY_COPY
      destination.recovery_domain_approved: true
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      - verify_restoration_policy
      - protect_kms_and_delete_permissions
      - audit_copy_and_restore
      - enforce_backup_retention
```

**Lưu ý về policy combining:** Trong engine thật, cần định nghĩa **thứ tự và tính ưu tiên** giữa `DENY`, `REQUIRE_REVIEW` và recovery exception; không đơn giản có một rule `PERMIT` là bỏ qua một `DENY` khác. Quyền DR phải là **luồng chuyên biệt được xác minh**, không phải nhãn `APPROVED_RECOVERY_COPY` do client tự khai.

### Bốn trường không nên cho client tự khẳng định

- `source.environment=nonproduction` nếu thực tế file lấy từ production.
- `data_is_anonymized=true` nếu chưa có bằng chứng đánh giá nội dung.
- `approved=true` nếu không có quyết định được backend xác thực.
- `destination.is_secure=true` nếu không kiểm tra tài khoản, IAM, key, logging và retention.

## 13. Quy trình ngoại lệ: khi test thật sự cần đặc điểm production

Không phủ nhận mọi trường hợp đặc biệt. Một lỗi có thể phụ thuộc phân bố dữ liệu, lịch sử migration hoặc tương tác hiếm mà synthetic fixture ban đầu chưa tái hiện được. Nhưng **nhu cầu cần chứng minh được**.

### 13.1. Hồ sơ yêu cầu

| Field | Nội dung cần có |
| --- | --- |
| `request_id` | ID duy nhất, người yêu cầu, ticket/case. |
| `problem` | Lỗi/hypothesis cụ thể không thể tái hiện bằng dữ liệu giả. |
| `alternatives_tried` | Đã dùng synthetic, aggregate, local repro hay controlled query? |
| `source` | Asset, nhãn, category, content version, tenant. |
| `destination` | Môi trường, account, owner, region, thời hạn. |
| `minimum_subset` | Trường, số record tối đa và điều kiện lọc có căn cứ. |
| `transform_plan` | Loại bỏ/khử định danh/đánh giá đầu ra ở đâu. |
| `access_scope` | Những cá nhân và service được dùng, loại hành động. |
| `security_controls` | Mã hóa, network, key, log, cấm export lại, giám sát. |
| `delete_and_restore_plan` | TTL, cleanup, bản dẫn xuất, backup, cách xác minh. |
| `approvers` | Data owner và các bộ phận có thẩm quyền theo rủi ro. |

**Không đưa dữ liệu thật vào ticket để xin phê duyệt.** Dùng tham chiếu tới kho có quyền và kết quả kiểm tra, nếu cần người review xem nội dung thì cung cấp qua kênh bảo vệ phù hợp.

### 13.2. Workflow

```mermaid
flowchart TD
    A["Developer/tester cần tái hiện lỗi"] --> B["Đề xuất synthetic / mock / aggregate"]
    B --> C{"Có tái hiện được không?"}
    C -- "Có" --> D["Dùng dữ liệu giả, không copy prod"]
    C -- "Không" --> E["Request ngoại lệ + chứng minh nhu cầu"]
    E --> F["Data owner + Security/Privacy review theo rủi ro"]
    F --> G{"Được duyệt đúng scope/version?"}
    G -- "Không" --> H["Không copy; cải tiến test/quan sát"]
    G -- "Có" --> I["Transform/subset trong vùng tin cậy"]
    I --> J["QA dữ liệu đầu ra, quyền và retention"]
    J --> K{"Đạt tiêu chí?"}
    K -- "Không" --> H
    K -- "Có" --> L["Chuyển qua Copy Gate đến đích đã duyệt"]
    L --> M["Giám sát, TTL và cleanup các bản dẫn xuất"]
    M --> N["Xác minh xóa + đóng ngoại lệ"]
```

Không làm sai thứ tự: **đừng copy raw dump sang staging trước rồi mới xin duyệt**. Nếu bước kiểm tra đích/biến đổi thất bại, phải chặn transfer.

### 13.3. Separation of duties

- Người yêu cầu không tự phê duyệt yêu cầu rủi ro cao.
- Owner xác nhận nhu cầu nghiệp vụ và loại dữ liệu.
- Security/Privacy tham gia theo điều kiện thực tế.
- Platform thực thi qua pipeline được cấp quyền, không gửi credentials cho developer.
- Reviewer xác minh kết quả dọn sạch, không chỉ xác nhận đã đặt TTL trong form.

Những ngoại lệ `approve once, use forever` không đáp ứng nguyên tắc giới hạn mục đích và thời gian.

## 14. Thiết kế dataset dẫn xuất được phép để test

Nếu một use case ngoại lệ được chấp thuận, hãy thiết kế **output contract**, không mang nguyên database.

Ví dụ lỗi nghiệp vụ: “Đơn bị áp mã giảm giá hai lần khi nhận hai event hoàn tiền lệch thứ tự”.

Những gì test có thể cần:

| Thành phần | Cần | Thay thế raw source |
| --- | --- | --- |
| Order state | Trạng thái đơn và phiên bản record. | Sinh đơn giả với sequence phù hợp. |
| Refund events | Event ID giả, thứ tự, thời gian và trạng thái. | Generator phát duplicate/out-of-order. |
| Amount/currency | Các giá trị để kiểm tra tính toán. | Giá trị giả hợp miền và biên. |
| Khách hàng thực | Không. | ID synthetic, email `example.invalid`. |
| Địa chỉ/số điện thoại | Không. | Không tạo trường hoặc chỉ dùng dữ liệu giả nếu schema bắt buộc. |
| Payment token production | Không. | Payment provider sandbox/token test. |
| Ghi chú support | Không. | Dữ liệu giả hoặc không có field. |

Khi mục tiêu là **race condition**, điều cần tái tạo có thể là **sequence và quan hệ dữ liệu**, không phải danh tính người mua. Đây là minh họa **processing minimization từ thiết kế test**, thay vì masking một bản dump rộng.

## 15. Làm dữ liệu giả có tính nhất quán liên bảng

Một trở ngại phổ biến là “synthetic không đủ thật vì mất quan hệ khóa ngoại”. Vấn đề này giải bằng **generator có mô hình dữ liệu**, không bắt buộc sao chép production.

Giả sử dữ liệu test có ba tập:

```text
customers:
  synthetic_customer_id
  profile_scenario

orders:
  synthetic_order_id
  synthetic_customer_id
  state
  amount_minor

refunds:
  synthetic_refund_id
  synthetic_order_id
  state
  event_sequence
```

Nguyên tắc:

1. **Khóa liên kết được sinh từ đầu:** customer, order và refund dùng ID synthetic.
2. **Constraint được test:** unique, not-null, foreign key và giá trị hợp lệ.
3. **Phân bố được kiểm soát:** các trường hợp phổ biến và ngoại lệ cần mô phỏng đều có.
4. **Không dùng raw identifiers** làm seed, file config hoặc mapping ẩn trong test nếu không có căn cứ.
5. **Không đưa secret thật:** test credential do sandbox/secret store của môi trường test cấp.
6. **Không gây tác động thật:** email, SMS, payment, webhook được redirect/mocked.

Nếu cần giữ một số đặc tính thống kê của production, có thể **trích xuất thống kê tổng hợp trong môi trường có quyền** rồi cấu hình generator. Phải kiểm tra nguy cơ từ nhóm nhỏ và các đặc tính hiếm; những con số tổng hợp cũng có thể tiết lộ dữ liệu trong một số trường hợp.

## 16. Kiểm soát kết nối: staging không được “lỡ” dùng production

Ngay cả khi không copy dữ liệu, một ứng dụng staging có thể **đọc/ghi vào production** nếu dùng sai URL hoặc credentials. Điều này vừa là vấn đề bảo mật vừa có thể làm dữ liệu thật bị sao chép vào cache/log của staging.

### Defense in depth

- Dùng **service account, database user và secret riêng từng environment**.
- Tách **network**, chỉ cho tuyến lưu lượng đã duyệt; hạn chế kết nối trực tiếp non-prod → production.
- Kiểm tra **environment identity** từ hạ tầng tin cậy, không chỉ từ biến client tự đặt.
- Không phân phối production credentials vào CI runner, laptop hoặc namespace staging.
- Giới hạn quyền production account cho nghiệp vụ thật; cấm `EXPORT`/snapshot/backup tùy ý.
- Dùng **sandbox/mock endpoint** cho payment, shipping, email/SMS.
- Ghi audit cho hành động kết nối/copy nhạy cảm và cảnh báo cross-environment access.
- Rà lại IAM policy, object storage permission, network ACL và secret mounting trong pipeline release.

### Pseudocode kiểm soát trước khi bắt đầu công việc import

```text
function importDataset(request, actor):
    source = verifySourceAssetFromTrustedCatalog(request.sourceId)
    destination = verifyDestinationEnvironment(request.destinationId)
    action = "CROSS_ENV_DATA_TRANSFER"

    decision = policyEngine.evaluate({
        actor: authenticatedIdentity(actor),
        action: action,
        source: source.classificationAndProvenance,
        destination: destination.verifiedAttributes,
        purpose: request.approvedPurposeReference,
        subset: request.requestedFieldAndRecordScope,
        approval: lookupActiveApproval(request.approvalReference)
    })

    if decision.effect != PERMIT_WITH_OBLIGATIONS:
        return DENIED_OR_REVIEW_REQUIRED

    assert source.version == decision.approvedSourceVersion
    assert destination.id == decision.approvedDestination
    assert destination.hasVerifiedDataControls()

    transformed = transformWithinApprovedBoundary(source, decision.allowedScope)
    validateNoDisallowedContent(transformed, decision.validationRules)
    transferThroughAuditedChannel(transformed, destination)

    registerLineageAndExpiry(transformed, destination, decision)
    return COPY_CREATED_WITH_CLEANUP_PLAN
```

Đây là **pseudocode thiết kế**, không phải đoạn code kiểm soát hoàn chỉnh. Các bước phải xử lý race condition, lỗi chuyển nửa chừng, audit và kiểm tra thực tế ở hạ tầng. Nếu policy service lỗi, không fallback thành `ALLOW_ALL`.

## 17. Spring Boot: ngăn nhầm datasource và kiểm soát test profile

Một ứng dụng Spring Boot có thể có cấu hình theo profile, nhưng `spring.profiles.active=test` **không đủ** bảo đảm datasource là test. Biện pháp chắc chắn hơn là **tách credential/IAM/network**, đồng thời có startup guard như một lớp kiểm tra bổ sung.

Pseudocode theo phong cách Java:

```java
// Minh họa guard; KHÔNG thay thế IAM, network và policy server.
// Environment identity và datasource metadata phải đến từ nguồn tin cậy.
void verifyRuntimeDataBoundary(
        VerifiedEnvironment current,
        VerifiedDataSource source,
        ApprovedConnectionPolicy policy) {

    if (current.isNonProduction() && source.isProduction()) {
        if (!policy.allowsThisExactConnection(current.id(), source.id())) {
            throw new IllegalStateException(
                "Non-production runtime cannot connect to production datasource"
            );
        }
    }

    if (current.isTest() && source.hasProductionSecretsMounted()) {
        throw new IllegalStateException(
            "Production secrets detected in test runtime"
        );
    }
}
```

Guard giúp phát hiện cấu hình sai **trước khi job chạy**, nhưng kẻ có quyền sửa cả code và cấu hình vẫn có thể vô hiệu hóa nó. Vì vậy phải đặt **policy và mạng ở tầng không do ứng dụng test tự quyết**, ví dụ identity separation và chặn kết nối ở network/storage level.

### Không đặt mục tiêu sai

Tách profile không phải mục tiêu cuối. Điều cần kiểm chứng là: **không có dữ liệu production hoặc credential của production được cung cấp cho non-production ngoài đường được phê duyệt**, kể cả khi ai đó chạy `bootRun` sai profile.

## 18. CI/CD, artifact và công cụ phát triển: các bản sao khó nhìn thấy

Một pipeline test có thể vô tình tạo bản copy ngoài dataset chính:

```mermaid
flowchart LR
    SRC["Nguồn code / fixture"] --> CI["CI Runner"]
    CI --> TEST["Test execution"]
    TEST --> REPORT[("Test report / coverage / screenshots")]
    TEST --> LOG[("Build logs / traces")]
    TEST --> ART[("Artifacts / caches")]
    TEST --> IMG["Container image / layer"]
    CI --> EXT["External test service"]
    REPORT --> REVIEW["Developers / reviewers"]
    ART --> CLEAN["Expiry / cleanup policy"]
```

### Các đường rò thường gặp

- Test thất bại ghi **raw response** có PII vào report hoặc log.
- Screenshot UI chứa tên hoặc thông tin giao dịch thật.
- SQL dump được đóng gói thành **build artifact** để tester tải.
- Dockerfile `COPY` một thư mục chứa file dữ liệu/test dump vào image layer.
- Notebook lưu output cell chứa record thật rồi commit vào repository.
- CI cache hoặc retry job giữ dataset nhiều lần.
- Trình quản lý crash report thu **heap/thread dump** chứa token hoặc nội dung nghiệp vụ.
- Một công cụ external test nhận payload thật do network không giới hạn.

**Không đưa PII production vào Git, artifact registry hoặc log build.** Xóa file khỏi working directory không đủ nếu nó đã vào **Git history, image layer hoặc artifact đã upload**. Cần kiểm soát đầu vào và quy trình xử lý sự cố/thu hồi bản sao phù hợp.

### Kiểm soát thực tế

1. Dùng **fixture synthetic có version** trong test suite.
2. Gắn label cho dataset và artifact; CI không nhận production secret.
3. Giới hạn quyền/cấu hình logging, không ghi raw payload.
4. Cấu hình expiry cho job artifacts, cache, screenshots.
5. Scan output và alert khi xuất hiện marker nhạy cảm, dùng dữ liệu giả để test.
6. Chặn hướng egress chưa duyệt, đặc biệt từ runner non-production.
7. Có quy trình dọn/tìm bản đã tạo nếu một test vô tình đưa dữ liệu thật vào artifact.

## 19. PDF, Office, ảnh và dữ liệu phi cấu trúc khi di chuyển

Nếu developer báo “chỉ copy file PDF để test parser”, file đó có thể chứa nhiều hơn phần nhìn thấy.

| Loại file | Nội dung có thể đi theo bản copy | Thay thế nên ưu tiên |
| --- | --- | --- |
| **PDF** | Text layer, ảnh, annotations, form field, file nhúng, metadata, revision. | PDF giả có các thành phần kỹ thuật tương đương. |
| **DOCX** | Track Changes, comments, hidden text, header/footer, embedded object. | File mẫu synthetic có lịch sử sửa/comment giả. |
| **XLSX** | Hidden sheet, pivot cache, data connection, công thức, named range. | Workbook giả đúng cấu trúc/test case. |
| **PPTX** | Speaker notes, hidden slides, metadata, ảnh và chart data. | Slide synthetic kiểm thử note/ẩn/nhúng. |
| **Ảnh scan** | Chữ ký, mã QR, địa chỉ, số định danh nằm trong pixel. | Ảnh mẫu hoặc ảnh tạo giả có pattern tương đương. |
| **Log/ticket tự do** | PII trong stack trace, note hoặc attachment. | Message giả và dữ liệu đã rút gọn có review. |

**Vẽ khối đen lên file PDF không phải xóa nội dung** nếu text layer hoặc revision còn tồn tại. Nếu buộc tạo bản dẫn xuất từ file thật, phải **redact thực và kiểm tra output** trong vùng kiểm soát trước khi đưa tới đích được phép.

OCR và DLP có thể tạo thêm text/index riêng; chúng cũng là **data copies** cần classification, quyền và retention. Công cụ quét không thấy gì **không phải bằng chứng chắc chắn** file an toàn, nhất là file mã hóa, scan mờ hoặc định dạng không hỗ trợ.

## 20. Analytics, notebook, feature store và dịch vụ AI

Trong hệ thống hiện đại, sao chép có thể không thành file `.sql` hay `.csv`. Nó có thể diễn ra qua:

- Query xuất hàng triệu row tới notebook cá nhân.
- Trích dữ liệu production sang BI workspace không có quyền tương ứng.
- Tạo **embedding/vector index** từ hồ sơ hỗ trợ, hợp đồng hoặc tài liệu khách.
- Dùng dataset production làm input cho pipeline huấn luyện/tuning mô hình.
- Paste đoạn log chứa dữ liệu thật vào công cụ AI hoặc trang hỗ trợ của vendor.
- Gửi payload đến SaaS để OCR, phân tích hoặc tổng hợp ngoài phạm vi đã xét.

### Nguyên tắc quyết định

1. Mục đích cụ thể của việc phân tích/tạo dữ liệu dẫn xuất có được đánh giá không?
2. Có thể **thực hiện tính toán tại nguồn** rồi trả output tổng hợp đã kiểm tra không?
3. Người dùng cần record-level data hay chỉ cần chỉ số?
4. Có thể giảm tập trường, nhóm hàng hoặc lấy mẫu không?
5. Output có thể liên kết với cá nhân sau khi join dữ liệu khác không?
6. Bên xử lý/nhà cung cấp có điều kiện sử dụng, lưu, huấn luyện và xóa nào cần xác minh?
7. Cần ghi data map cho index, vector store, cache, log và model artifacts không?
8. Nếu người dùng yêu cầu xóa dữ liệu nguồn, có thể tìm và xử lý các dẫn xuất phù hợp không?

**Không coi embedding, hashed ID, masked output hoặc model feature là mặc nhiên không nhạy cảm**. Tùy cách tạo và khả năng liên kết, chúng có thể vẫn mang thông tin cần bảo vệ. Không được giả định một dịch vụ AI có cơ chế giữ dữ liệu nào khi chưa kiểm tra điều kiện thực tế của dịch vụ/tenant tương ứng.

## 21. DR và backup: ngoại lệ được thiết kế, không phải “copy tự do”

Quy tắc chống copy không nên khiến hệ thống thiếu khả năng phục hồi. **Backup độc lập, bản DR và bản phục hồi kiểm thử** có thể là mục đích chính đáng, nhưng chúng vẫn là **bản sao dữ liệu nhạy cảm**.

| Bản sao phục hồi | Mục đích | Kiểm soát cần có |
| --- | --- | --- |
| Snapshot production | Khôi phục nhanh sau lỗi. | Owner, điểm khôi phục, phân loại, quyền, retention và kiểm thử. |
| Backup độc lập | Phục hồi khi nguồn hoặc account chính hỏng. | Cô lập quyền, encryption/key management và kiểm tra restore. |
| Cross-region recovery copy | Duy trì khả năng phục hồi khi lỗi vùng. | Đánh giá vùng, bên nhận, quyền, hạn lưu và yêu cầu áp dụng. |
| Restore drill | Kiểm chứng RTO/RPO và trạng thái nghiệp vụ. | Sandbox cô lập; scope, quyền, không kết nối ngoài, cleanup. |
| Pre-migration snapshot | Rollback thay đổi quan trọng. | Release ID, expiry sau xác minh và provider-aware deletion. |

### Restore drill không cần thành sandbox để khai thác dữ liệu

Một bài diễn tập có thể phải dùng snapshot thật để kiểm chứng restore. Khi đó cần:

- Môi trường **cô lập mạng và danh tính**, cấm outbound tới dịch vụ production không cần.
- Chỉ người được ủy quyền tiếp cận, không cấp dữ liệu cho mọi developer.
- Xác minh key/restore metadata và ứng dụng lên được, nhưng tránh **xem/đọc dữ liệu cá nhân không cần**.
- Chặn email, payment, shipping, webhook và các side effect thật.
- Không copy snapshot vào máy cá nhân hoặc external storage.
- TTL/cleanup cho clone, disk, snapshot mới, log, audit.
- Khi restore từ điểm cũ, áp lại trạng thái xóa/hạn chế/quyền trước khi đưa vào phục vụ người dùng thật.

**Backup/DR được duyệt không phải nguồn dữ liệu test cho mọi dự án.** Cần hạn chế reuse theo purpose, dù quyền kỹ thuật cho phép mount volume.

## 22. Retention, xóa và ngăn bản copy tái xuất hiện

Khi một record bị xóa/hạn chế ở nguồn, các bản copy có thể tiếp tục sống trong:

- Database clone và dataset test.
- Search index/cache/thumbnail.
- Warehouse/table export, notebook, object storage.
- Event queue/DLQ/replay logs.
- PDF/Office attachments, OCR text, preview.
- CI artifacts, container images, screenshots, debug dumps.
- Backup/snapshot và bản khôi phục.
- File ở thiết bị hoặc bên nhận không còn nằm trong phạm vi kiểm soát trực tiếp.

**Xóa tại nguồn không xóa tự động dữ liệu ở tất cả bản sao**. Quy trình cần dựa vào **asset ID và lineage**.

### Kế hoạch dọn một bản copy ngoại lệ

```text
1. Locate approved copy and its source/version.
2. Freeze new access and stop new derivatives.
3. Find downstream files, indexes, cache, exports, logs and temporary copies.
4. Apply approved deletion or restriction according to obligations.
5. Verify deletion of controllable resources, not just a job status.
6. Record remaining exceptions (e.g. immutable backup retention).
7. Set reconciliation-on-restore so deleted data cannot be re-served.
8. Store minimal cleanup receipt, not a copy of original sensitive payload.
```

Một số bản backup bất biến hoặc copy của bên nhận có thể không thể xóa ngay theo cách thông thường. Khi đó phải **ghi trung thực nơi còn dữ liệu, lý do, quyền hạn chế và mốc hết hạn**, không tuyên bố “đã xóa hoàn toàn mọi nơi”.

## 23. Approval phải gắn source version và chống lỗi đồng thời

Một đơn vị xin copy **một tập 100 record ở version hiện tại**, nhưng trước khi job chạy, tập dữ liệu thay đổi và thêm trường `government_id_image`. Approval cũ có thể không còn đủ để bảo vệ.

Cần ràng buộc:

- `source_asset_id` và **content/schema version**.
- Policy version và classification tại lúc duyệt.
- Danh sách field/record/predicate, số lượng tối đa.
- Destination ID và kiểm tra permission thực tế.
- Phép biến đổi và tiêu chí QA bắt buộc.
- Thời hạn, chủ sở hữu và quyền của người duyệt.
- Kết quả đối soát khi dữ liệu hoặc quyền thay đổi.

### State machine mẫu

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> IN_REVIEW
    IN_REVIEW --> REJECTED
    IN_REVIEW --> APPROVED
    APPROVED --> STALE: source/policy/destination changed
    APPROVED --> TRANSFORMING
    TRANSFORMING --> VALIDATING
    VALIDATING --> REJECTED: validation failed
    VALIDATING --> ACTIVE: copied to approved destination
    ACTIVE --> CLEANUP_PENDING: expiry / completed
    CLEANUP_PENDING --> DELETED_VERIFIED
    STALE --> IN_REVIEW
    DELETED_VERIFIED --> [*]
    REJECTED --> [*]
```

Không coi trạng thái `APPROVED` là **copy đã được tạo**, cũng không coi `CLEANUP_PENDING` là **đã xóa**. Các trạng thái phải được kiểm soát tại backend, không để client tự sửa.

## 24. Data contract cho tập dữ liệu test đã được duyệt

Một dataset cần có **hợp đồng sử dụng**, kể cả synthetic, để automation biết scope và expiry.

```yaml
dataset_id: order-refund-synthetic-v4
origin: GENERATED_SYNTHETIC
classification: TEST_NON_SENSITIVE
purpose: INTEGRATION_TEST_REFUND_RETRY
source_lineage: none
destination:
  environment: integration_test
  project: commerce-platform
  external_connections: sandbox_only
fields:
  - synthetic_order_id
  - synthetic_refund_id
  - state
  - amount_minor
  - currency
  - event_sequence
constraints:
  - no_production_identifier
  - no_production_secret
  - no_customer_contact
  - no_real_payment_endpoint
retention:
  expire_after_test_campaign: true
  review_owner: qa_platform
observability:
  raw_data_logging: prohibited
  minimal_metrics: enabled
```

`TEST_NON_SENSITIVE` là nhãn minh họa, không nên coi mọi dữ liệu test không nhạy cảm. Dataset test có thể vẫn chứa bí mật của môi trường test, cấu trúc kinh doanh nội bộ hoặc lỗi bảo mật cần hạn chế.

Hợp đồng này **không phải chứng thư ẩn danh**. Nếu dataset sinh từ phân bố production hoặc có mapping tới người thật, cần ghi lineage, đánh giá lại classification và điều kiện xử lý.

## 25. Kiểm thử enforcement ở nhiều lớp

Để chắc chắn không copy trái chính sách, cần **negative tests**, không chỉ nhìn UI đã ẩn nút export.

| Trường hợp | Thao tác thử | Kỳ vọng |
| --- | --- | --- |
| Developer export full DB | User dev gọi job/dump production. | Bị chặn ở quyền/Copy Gate; audit tối thiểu. |
| Staging kết nối DB production | Datasource URL/credentials sai. | Startup guard/network/IAM không cho kết nối. |
| CI được cấp production secret | Pipeline test đọc secret bị mount nhầm. | Secret không tồn tại/không sử dụng được; job fail. |
| User giả nhãn `PUBLIC` | Request upload/copy tự gán label. | Policy dùng nhãn nguồn đáng tin, không chấp nhận. |
| Không đủ classification | File chưa review được yêu cầu export. | `DENY` hoặc `REQUIRE_REVIEW`, không fail open. |
| Copy sau approval hết hạn | Dùng lại token/quyết định cũ. | Không cho copy. |
| Source version đổi | Thêm field nhạy cảm sau khi duyệt. | Approval `STALE`; đánh giá lại. |
| Destination bị thay thế | Chuyển sang bucket/account khác. | Chặn vì không đúng destination đã phê duyệt. |
| Transform lỗi giữa chừng | Một job tạo raw temp dump rồi thất bại. | Không chuyển sang đích; dọn/cách ly temp và ghi sự cố. |
| Dữ liệu trộn PII trong JSON/notes | Mask chỉ các cột chính. | QA phát hiện field/nội dung bị bỏ sót. |
| File PDF che hình | Text layer vẫn chứa dữ liệu. | Không được công bố bản “redacted” chưa đạt. |
| Event retry/DLQ | Message chứa raw customer payload. | Policy giữ payload tối thiểu và retention phù hợp. |
| Log lỗi import | Exception có raw row/secret. | Log không có dữ liệu bị cấm. |
| Copy vào notebook/vendor | Egress tới đích không duyệt. | Bị chặn/cảnh báo tùy điểm kiểm soát. |
| Restore production snapshot tới staging | Restore job ngoài workflow. | Không có quyền; đường DR riêng vẫn được bảo vệ. |
| Copy test quá hạn | TTL chạy nhưng artifact có nhiều bản dẫn xuất. | Xóa/đối soát các bản có thể kiểm soát. |
| Restore backup cũ | Record đã xóa xuất hiện ở snapshot. | Reapply trạng thái xóa/hạn chế trước phục vụ. |
| Bản giả gửi email thật | Test account dùng provider production. | Block egress hoặc dùng sandbox/mock. |

### Property-based/invariant tests

```text
Invariant A: No production secret is mounted in a nonproduction runtime.
Invariant B: Nonproduction cannot read or write production sources by default.
Invariant C: A cross-environment copy requires a trusted, scoped decision.
Invariant D: Unapproved destinations cannot receive raw production data.
Invariant E: A policy obligation that fails cannot silently permit transfer.
Invariant F: A stale approval cannot authorize newly changed source data.
Invariant G: Every approved temporary copy has ownership, lineage and expiry.
Invariant H: Deleted/restricted source data is not reintroduced after restore.
```

**Quan trọng:** Test nên sử dụng marker synthetic dễ nhận diện, không dùng PII thật để chứng minh detector có khả năng chặn.

## 26. Observability: phát hiện copy không có trong data map

| Chỉ số/tín hiệu | Mục đích |
| --- | --- |
| `cross_environment_transfer_attempts` | Số lần xuất/copy giữa các ranh giới theo nguồn, người dùng, hành động. |
| `copy_gate_denials` | Phát hiện request bị chặn do thiếu scope/approval. |
| `untracked_data_copies` | Tài nguyên đích có dữ liệu nhưng không có inventory/owner. |
| `production_credentials_in_nonprod` | Cảnh báo secret production xuất hiện nơi không phù hợp. |
| `unapproved_egress_destinations` | Phát hiện traffic tới bucket/SaaS/vendor chưa duyệt. |
| `exception_without_expiry` | Quyết định copy rủi ro thiếu hạn dùng/review. |
| `temporary_copy_ttl_violations` | Dataset/clone/test artifact còn sau hạn. |
| `raw_pii_in_test_artifact_findings` | Dấu hiệu dữ liệu thật xuất hiện trong logs/images/reports. |
| `copy_validation_failures` | Tập đã transform không đạt điều kiện đích. |
| `restore_reconciliation_failures` | Record đã xóa hoặc quyền mới chưa được áp sau restore. |
| `lineage_completion_rate` | Tỷ lệ bản copy có nguồn, mục đích, nơi nhận và owner. |
| `cleanup_verified_rate` | Tỷ lệ kết thúc bằng xác minh dọn thật, không chỉ status job. |

### Không để observability tự tạo bản copy nhạy cảm

Để điều tra hành vi copy, có thể ghi:

```json
{
  "event": "cross_environment_transfer_denied",
  "request_ref": "xfer_0017",
  "source_asset_ref": "orders_primary",
  "destination_ref": "staging_dataset_store",
  "action": "EXPORT_SUBSET",
  "policy_version": 5,
  "reason_code": "NO_ACTIVE_APPROVAL"
}
```

Tránh ghi toàn bộ SQL dump, danh sách customer ID, raw file/path nhạy cảm hoặc payload vào audit. `request_ref` và `source_asset_ref` cũng cần quyền và retention.

**Đừng chỉ đếm số copy bị chặn**. Hệ thống có thể đang có bản copy “nằm ngoài radar” từ trước, hoặc đường copy bypass gateway. Cần đối soát inventory với tài nguyên thật, quyền, egress và dấu vết job.

## 27. Điều tra khi phát hiện dữ liệu production ở non-production

Khi kiểm tra thấy một database clone hoặc CSV chứa dữ liệu thật ở staging/laptop, không thể giải quyết chỉ bằng cách **đổi tên file** hoặc “mask lại” bản hiện tại.

Một quy trình có trách nhiệm:

1. **Khoanh vùng:** xác định asset, loại dữ liệu, thời điểm copy, ai truy cập và có bản export nào khác không.
2. **Hạn chế truy cập ngay trong phạm vi kiểm soát:** dừng sharing/job, thu hồi link/quyền không cần, cô lập nếu cần.
3. **Bảo toàn bằng chứng tối thiểu:** request/job/asset ID, audit; không phát tán thêm raw dữ liệu cho người điều tra không cần.
4. **Đánh giá tác động:** category, số lượng người/record liên quan, vị trí, bên nhận, khả năng đã tải thêm.
5. **Thực hiện quy trình ứng phó phù hợp:** Security/Privacy/Data Owner đánh giá nghĩa vụ thông báo và biện pháp khắc phục theo bối cảnh.
6. **Dọn bản sao:** source đích, clone, cache, index, notebook, log, artifact và backup theo khả năng/nghĩa vụ.
7. **Khắc phục nguyên nhân:** IAM, Copy Gate, CI, network, telemetry, quy trình và test.
8. **Xác minh và theo dõi:** ai còn quyền, bản nào chưa thể xóa ngay, lịch hạn và kiểm soát tái diễn.

Không khẳng định “đã thu hồi tất cả” nếu file đã tải ra thiết bị/bên thứ ba mà không có khả năng kiểm soát thực tế.

## 28. Case study: nhóm phát triển muốn clone database production

**Bối cảnh giả định:** Một nền tảng thương mại điện tử có các nguồn:

- `orders_prod`: mã đơn, trạng thái, địa chỉ giao hàng, điện thoại và tham chiếu thanh toán.
- `support_tickets`: nội dung tự do, ảnh chụp, file PDF khách gửi.
- `analytics`: số liệu tổng hợp nhưng có drill-down tới một số record.
- `snapshots`: recovery points production và DR.
- `ci_artifacts`: report/test logs từ các job tự động.

Nhóm phát triển đang sửa lỗi hoàn tiền hiếm. Họ đề xuất:

1. Restore **full Orders DB snapshot** vào staging.
2. Copy toàn bộ `support_tickets` sang môi trường QA để so sánh.
3. Chạy một script thay email bằng `test@example.invalid` **sau khi import**.
4. Dùng payment provider key production “để tái hiện đúng”.
5. Giữ staging clone không có hạn vì có thể cần cho regression.

### Nhiệm vụ

1. Chỉ ra **những bước vi phạm nguyên tắc minimization** và vì sao.
2. Phân biệt nhu cầu **khôi phục/DR** với **tái hiện bug trong test**.
3. Thiết kế **synthetic scenario** cho refund retry/out-of-order, nêu dữ liệu/quan hệ cần tạo.
4. Nếu synthetic chưa tái hiện được, chỉ ra **bằng chứng phải có** trước khi xin ngoại lệ dùng dữ liệu thật.
5. Đề xuất nơi biến đổi dữ liệu, cách kiểm tra đầu ra và permission của destination.
6. Thiết kế policy ngăn staging dùng **production credentials** và gọi endpoint thật.
7. Liệt kê toàn bộ bản copy phụ phát sinh từ snapshot restore, CI, queue, logs, artifacts và notebook.
8. Đặt thời hạn, owner, kiểm soát quyền và quy trình xóa cho bản dẫn xuất được phê duyệt.
9. Nêu ít nhất **sáu negative tests** và bốn KPI quan trọng.
10. Mô tả cách xử lý khi một yêu cầu xóa hợp lệ của khách đã thực thi ở production nhưng bản staging/backup cũ vẫn có thông tin.

### Hướng giải tham khảo

| Đề xuất ban đầu | Đánh giá | Phương án sửa |
| --- | --- | --- |
| Full snapshot production → staging | Quá rộng nếu chỉ cần test refund. | Test synthetic theo state machine, event order và boundary conditions. |
| Copy toàn bộ tickets | Chứa PII tự do và attachment, thiếu mục đích cho mọi record. | Dùng ticket giả hoặc đoạn đặc trưng đã được rút gọn/đánh giá. |
| Mask sau import | Raw đã xuất hiện ở môi trường đích, temp/log/backup. | Không copy; nếu có ngoại lệ, transform và QA trước transfer trong vùng tin cậy. |
| Dùng payment key production | Có nguy cơ tạo giao dịch thật và quyền truy cập ngoài phạm vi. | Sandbox/mock và secret riêng môi trường test. |
| Giữ vô thời hạn | Không có retention và quyền đóng nhu cầu. | TTL, owner, cleanup & verification theo copy lineage. |

**Giải pháp chính:** sinh khách/đơn/hoàn tiền giả, phát các event duplicate hoặc lệch thứ tự để tái hiện lỗi; dùng provider sandbox, test record version và idempotency. Nếu cần thêm đặc trưng từ production, ưu tiên lấy **thống kê hoặc schema không chứa PII** qua đường kiểm soát; khi thật sự cần bản dẫn xuất từ nguồn, phải xin approval với field/record scope, validation, destination, expiry và delete plan.

**Negative tests:** staging kết nối DB prod bị chặn; developer không có quyền export; policy không tin `is_synthetic=true` do client khai; expired approval bị từ chối; transform không hoàn thành thì không chuyển; artifact/log không có raw marker; restore từ snapshot cũ áp lại yêu cầu xóa; vendor ngoài allowlist không nhận dữ liệu.

**KPI:** số bản copy ngoài inventory, vi phạm TTL, số attempt cross-environment bị chặn, tỷ lệ restore/test dùng synthetic và số lỗi cleanup. Mục tiêu không phải 100% dataset có nhãn `test`, mà là **không có dữ liệu thật ngoài phạm vi được duyệt**.

## 29. Anti-pattern thường gặp

**“Chúng ta cùng một công ty nên mọi môi trường đều được copy.”** Cùng tổ chức không đồng nghĩa cùng mục đích, quyền, retention hay khả năng bảo vệ.

**“Đã mã hóa dump nên gửi qua chat cũng được.”** Mã hóa không tạo mục đích hợp lệ, không kiểm soát key, người nhận hoặc thời hạn; chat/email có thể tạo nhiều bản copy.

**“Chỉ dùng trong một ngày nên không cần inventory.”** Bản tạm có thể vào backup, log, cache hoặc vẫn tồn tại sau ngày đó.

**“Staging dùng dữ liệu thật nhưng chỉ dev xem.”** Nhân sự, công cụ, CI, nhà cung cấp và service accounts có thể có quyền rộng hơn dự kiến; phải kiểm chứng.

**“Thay email là ẩn danh.”** Điện thoại, địa chỉ, timestamp, đơn hiếm và khóa liên kết vẫn có thể nhận diện.

**“Mask trước khi hiển thị, raw dump trên disk thì không sao.”** Dữ liệu gốc đã tồn tại ở đích, có thể vào snapshot/log và bị truy cập.

**“Không có SQL dump nghĩa là không copy.”** Event, PDF, notebook, vector index, screenshot, heap dump và backup đều có thể chứa dữ liệu thật.

**“Chỉ cần network policy.”** Một người vẫn có thể tải CSV qua trình duyệt, screenshot hoặc công cụ được phép; cần ABAC, hạn chế export, giám sát và quy trình.

**“Data classification `INTERNAL` cho phép tất cả môi trường nội bộ.”** Nhãn không phải quyền chia sẻ và không thay đánh giá purpose/tenant/action.

**“Lỗi khó tái hiện nên luôn phải dùng full production clone.”** Trước hết phải phân tích schema, phân bố, event timing, phụ thuộc và dùng synthetic/aggregate có kiểm soát.

**“Backup phục hồi được thì cứ dùng để test.”** DR/backup có mục đích riêng, không tự cho phép copy sang staging.

**“Job cleanup thành công nghĩa là mọi nơi đã xóa.”** Cần kiểm tra artifact, clone, bản tải, index, snapshot và các bản ngoài phạm vi không thể xóa ngay.

**“Chỉ cần duyệt một lần cho mọi lần refresh staging.”** Phạm vi, nguồn, policy, người nhận và dữ liệu có thể đổi; approval cần version và trigger tái xét.

## 30. Checklist đưa nguyên tắc vào vận hành

- [ ] Đã xác định **source–destination boundary** theo environment, account, region, công cụ và vendor.
- [ ] Có data inventory/data map cho bản gốc, bản sao, dataset dẫn xuất, CI artifact, logs, cache, snapshot và DR copy.
- [ ] Dữ liệu production **không mặc định** được import vào development, staging, local hoặc vendor sandbox.
- [ ] Quyền **đọc dữ liệu** được tách khỏi quyền **export, snapshot, restore, copy và gửi đối tác**.
- [ ] Có **synthetic dataset và fixture có version** cho use case phổ biến, đủ constraint và trường hợp biên.
- [ ] App test dùng secret và endpoint sandbox/mock; không vô ý tác động production.
- [ ] Chỉ xin ngoại lệ sau khi chứng minh giải pháp synthetic/aggregate/subset không đủ cho mục tiêu.
- [ ] Hồ sơ ngoại lệ có đúng asset/record/schema version, purpose, destination, trường/record, owner, approver, expiry.
- [ ] Copy Gate/PEP kiểm tra nhãn từ nguồn đáng tin; client không tự khai Public/approved/anonymized.
- [ ] Khi có bản dẫn xuất từ nguồn thật, transformation và QA thực hiện **trước transfer** trong vùng đủ bảo vệ.
- [ ] Đánh giá PII trong JSON, note, PDF/Office, ảnh, OCR, attachment và các trường liên kết.
- [ ] Không coi hashing, masking, tokenization, embedding hay phép tổng hợp bất kỳ là tự động ẩn danh.
- [ ] Có IAM/network/secret isolation để non-production không thể truy vấn production ngoài đường được duyệt.
- [ ] Export, CDC, event, DLQ, notebook, BI, error report và AI/SaaS có chính sách nơi nhận, quyền và retention.
- [ ] Backup/DR được tách mục đích, bảo vệ cô lập, có restore drill và không thành nguồn test mặc định.
- [ ] Bản copy có lineage, TTL, owner, job cleanup và **xác minh trạng thái xóa**.
- [ ] Khi xóa/hạn chế dữ liệu nguồn, quy trình biết xử lý bản sao và trạng thái sau restore.
- [ ] Dữ liệu thật không đi vào Git, container image, build artifacts hoặc developer laptop ngoài quy trình được phép.
- [ ] Có negative tests cho unauthorized copy, source version stale, destination khác, transform lỗi, raw logs và CI secrets.
- [ ] Có audit tối thiểu và chỉ số về bản ngoài inventory, egress bất thường, exception quá hạn và copy cleanup.
- [ ] Policy thay đổi được review/canary, rollback không làm phát sinh thêm bản copy thiếu kiểm soát.
- [ ] Khi xảy ra copy trái phép, có quy trình khoanh vùng, giảm truy cập, xử lý sự cố và điều tra tuyến nguồn–đích.

## 31. Tổng kết

**Không copy sang môi trường khác** là một nguyên tắc **minimization xử lý**: đừng tạo thêm một nơi chứa dữ liệu thật nếu mục đích có thể đạt bằng **synthetic data, projection, aggregate, mock hoặc xử lý tại nguồn**. Câu hỏi không chỉ là liệu bản copy có được mã hóa, mà là **có cần bản copy không, nó chứa gì, ai nhận, ở đâu, đến khi nào và có thể xử lý hết vòng đời không**.

Một hệ thống trưởng thành sử dụng **data inventory/data map, nhãn đáng tin, copy gate và phân quyền hành động**, kết hợp cách ly môi trường/secret/network, kiểm tra output trước transfer, approval có scope/version/expiry và dọn bản sao có bằng chứng. Backup/DR có mục đích hợp lệ vẫn được bảo vệ và thử khôi phục, nhưng không bị biến thành nguồn dữ liệu thử nghiệm tùy ý.

**Tiêu chí thành công** không phải chỉ ít file dump hơn; đó là **ít luồng đưa dữ liệu thật ra ngoài nhu cầu, ít môi trường có dữ liệu nhạy cảm ngoài kiểm soát, ít bản sao tồn lưu quá hạn và khả năng chứng minh dữ liệu chỉ được xử lý đúng mục đích, đúng người nhận và đúng vòng đời**.

