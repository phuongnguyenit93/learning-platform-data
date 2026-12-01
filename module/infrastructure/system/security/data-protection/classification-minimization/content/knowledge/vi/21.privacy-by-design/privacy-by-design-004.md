# Threat modeling cho dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **threat modeling cho dữ liệu** theo hướng *data-centric*: phân tích những cách dữ liệu có thể bị đọc, sửa, liên kết, dùng sai mục đích, sao chép, giữ quá lâu hoặc không thể xóa/khôi phục, thay vì chỉ liệt kê lỗ hổng phần mềm.
- Xây dựng **data inventory**, mục đích xử lý, bản đồ luồng dữ liệu (**Data Flow Diagram – DFD**), điểm tin cậy và các dạng bản sao qua database, API, message broker, log, backup, export, đối tác và môi trường kiểm thử.
- Nhận diện **data subject**, người dùng hợp lệ, service, bên thứ ba và tác nhân có thể gây hại; phân biệt **threat**, **vulnerability/weakness**, **attack path**, **impact** và **control**.
- Kết hợp góc nhìn bảo mật **Confidentiality–Integrity–Availability**, các câu hỏi từ **STRIDE** và những rủi ro quyền riêng tư thường gặp trong **LINDDUN**, tránh nhầm đe dọa an ninh với toàn bộ tác hại từ việc xử lý dữ liệu.
- Phân tích **misuse case** như truy cập quá nhiều bản ghi, chia sẻ ngoài mục đích, ghép dữ liệu định danh gián tiếp, log raw payload, khôi phục dữ liệu đã xóa, copy production sang staging và SDK tự thu thập.
- Ưu tiên biện pháp **không thu thập hoặc không chia sẻ** khi có thể; khi thật sự cần dữ liệu, chọn quyền tối thiểu, masking, pseudonymization, mã hóa, giới hạn thời gian lưu, giám sát, xóa và phục hồi đúng phạm vi.
- Lập **risk register**, chủ sở hữu quyết định, điều kiện chấp nhận rủi ro, giả định chưa được kiểm chứng và test case; cập nhật threat model mỗi khi purpose, schema, bên nhận, môi trường hoặc chính sách thay đổi.
- Thực hành trên dịch vụ Spring Boot và luồng giao hàng để chuyển mô hình đe dọa thành **kiểm soát có thể kiểm chứng**, không chỉ thành một sơ đồ đẹp.

## 1. Threat modeling cho dữ liệu là gì?

**Threat modeling cho dữ liệu** là hoạt động xác định **những tình huống có thể gây hại cho dữ liệu và người bị dữ liệu tác động**, phân tích điều kiện khiến chúng xảy ra, rồi thiết kế biện pháp tránh, giảm, phát hiện và xử lý rủi ro theo một phạm vi cụ thể.

Câu hỏi trung tâm không chỉ là “Hệ thống có thể bị tấn công bằng kỹ thuật gì?” mà còn gồm:

- **Dữ liệu nào** đang được tạo, nhận, lưu, xử lý, chia sẻ, phục hồi và xóa?
- **Ai hoặc dịch vụ nào** cần dữ liệu đó, để thực hiện **mục đích gì**?
- Dữ liệu có thể **nhận diện cá nhân trực tiếp hay gián tiếp** hoặc ảnh hưởng quyết định về họ không?
- Dữ liệu được **đọc, suy luận, sửa, dùng lại, liên kết và sao chép** theo những con đường nào?
- **Ranh giới tin cậy** nào bị vượt qua: frontend→backend, service→vendor, production→staging, dữ liệu gốc→warehouse, log agent→collector?
- Điều gì xảy ra nếu dữ liệu **bị tiết lộ, sai lệch, mất sẵn sàng, giữ quá lâu hoặc không thể đáp ứng yêu cầu xử lý hợp lệ**?
- Có thể **bỏ bớt dữ liệu hoặc giảm quyền tiếp xúc** để loại bỏ hẳn đường rủi ro không?

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài học thuộc chương **Privacy by design**: bảo vệ và tối thiểu hóa dữ liệu phải được đưa vào kiến trúc **trước khi một chức năng đi vào vận hành**, thay vì chờ đến khi log, API hoặc đối tác đã chứa dữ liệu nhạy cảm rồi mới sửa.

> **Tư duy thiết kế:** Nếu một dữ liệu không cần thu, lưu hoặc chuyển cho bên nhận, **loại bỏ dòng dữ liệu đó** thường tốt hơn chỉ bổ sung thêm lớp mã hóa hay phát hiện truy cập bất thường.

### 1.1. Hai trục kết quả cần bảo vệ

**An ninh thông tin** thường xem xét:

- **Confidentiality – bí mật:** ai có thể đọc dữ liệu?
- **Integrity – toàn vẹn:** ai có thể sửa hoặc làm sai dữ liệu/quyết định?
- **Availability – sẵn sàng:** hệ thống và dữ liệu có thể phục vụ khi cần không?

**Quyền riêng tư và quản trị xử lý** còn yêu cầu xét:

- Thu dữ liệu có **cần thiết và phù hợp mục đích** không?
- Dữ liệu có bị **liên kết, theo dõi, lập hồ sơ hoặc suy luận** ngoài kỳ vọng và điều kiện xử lý?
- Người liên quan có được thông tin/kiểm soát trong phạm vi nghĩa vụ áp dụng?
- Có xảy ra **chia sẻ tiếp, lưu thừa, giữ bản sao, không xử lý yêu cầu xóa/hạn chế**?
- Những quyết định xử lý có thể được **truy vết và giải trình** không?

Một hệ thống có mã hóa, IAM và TLS tốt vẫn có thể gây hại riêng tư nếu **thu vị trí chính xác không cần thiết, giữ mã theo dõi vô hạn hoặc chia sẻ hồ sơ hành vi quá rộng**. Ngược lại, giảm dữ liệu cần được phối hợp với biện pháp an ninh để những bản còn lại không bị lộ hoặc sửa sai.

### 1.2. Threat modeling không phải kiểm thử xâm nhập

Threat modeling tập trung vào **câu hỏi giả định có căn cứ** và thiết kế trước sự cố. Kiểm thử xâm nhập, static analysis, audit cấu hình hoặc kiểm thử ứng dụng có thể cung cấp **bằng chứng** cho một số giả định, nhưng không thay thế việc hỏi “Tại sao dataset tồn tại?” hoặc “Đối tác có thực sự cần trường này?”.

Một threat model tốt thường tạo ra:

1. Bản đồ asset, luồng, điểm lưu và trust boundary.
2. Danh sách threat scenario cụ thể, có nguồn/tác động.
3. Những giả định, bằng chứng, điểm thiếu thông tin và owner.
4. Quyết định giảm dữ liệu hoặc controls được ưu tiên.
5. Test cases và trigger đánh giá lại.

### 1.3. Một ví dụ rất ngắn

Chức năng giao hàng dùng `recipient_phone`:

- **Asset:** số điện thoại người nhận gắn với một đơn.
- **Mục đích:** liên hệ để giao đơn đang xử lý.
- **Luồng:** Order DB → Shipping Worker → Carrier API.
- **Mối đe dọa:** BI hoặc log collector nhận nguyên số điện thoại dù chỉ cần mã lỗi/số đơn.
- **Điểm yếu:** dùng chung `CustomerDto` hoặc log nguyên `ShippingRequest`.
- **Tác động:** thêm người nhận, bản sao và khả năng liên kết cá nhân ngoài mục đích.
- **Giảm thiểu:** DTO theo mục đích, field allowlist, không log raw payload, quản lý export và retention.
- **Bằng chứng:** contract test payload, kiểm tra log ở source/collector, data map, test truy cập sai quyền.

Ví dụ này cho thấy **threat không nhất thiết phải bắt đầu bằng một hacker bên ngoài**. Một đường dữ liệu được thiết kế quá rộng cũng có thể là nguồn rủi ro.

## 2. Thuật ngữ và phạm vi trước khi lập mô hình

| Thuật ngữ | Ý nghĩa | Câu hỏi thực hành |
|---|---|---|
| **Asset** | Dữ liệu/tài sản cần bảo vệ, gồm cả bản sao và metadata | Dữ liệu nằm ở đâu và ai sở hữu? |
| **Data category** | Loại nội dung: personal, transaction, secret, behavioral, log | Dataset chứa những loại gì thực tế? |
| **Classification** | Mức bảo vệ theo taxonomy nội bộ | Label đã được xác minh hay chỉ được đề xuất? |
| **Processing purpose** | Mục tiêu của việc thu/dùng/chia sẻ | Có cần từng field cho mục tiêu này không? |
| **Data subject** | Cá nhân có thể liên quan tới dữ liệu | Ai có thể bị ảnh hưởng và bằng cách nào? |
| **Actor/recipient** | Người/service/đối tác tiếp xúc dữ liệu | Ai cần quyền gì trong phạm vi nào? |
| **Trust boundary** | Ranh giới nơi giả định về quyền/kiểm soát thay đổi | Bên gửi có còn kiểm soát dữ liệu sau khi truyền? |
| **Threat scenario** | Tình huống gây hại có đường xảy ra hợp lý | Ai làm gì, qua đâu, gây tác động nào? |
| **Weakness/vulnerability** | Điều kiện làm threat dễ xảy ra hoặc tăng tác động | Thiếu row authorization, thiếu TTL, logging raw? |
| **Control** | Biện pháp tránh/giảm/phát hiện/khôi phục | Có thực thi và kiểm thử được không? |
| **Residual risk** | Rủi ro còn lại sau control | Ai chấp nhận, dựa trên giả định/bằng chứng nào? |
| **Evidence** | Dữ liệu xác nhận mô hình và control | Test, config, schema, audit metadata ở phiên bản nào? |

### 2.1. Sự kiện, nguy cơ và điểm yếu không giống nhau

Ví dụ:

- “**Log chứa email khách hàng**” là một hiện trạng cần đánh giá, có thể là điểm yếu về minimization.
- “**Người không có quyền đọc search index chứa email**” là một kịch bản tiết lộ cụ thể.
- “**Không tách quyền đọc dashboard và export raw index**” là một điểm yếu về authorization.
- “**Người dùng bị lộ dữ liệu liên hệ và có thể bị tiếp cận ngoài ý muốn**” là một tác động tiềm tàng.

Viết mỗi mục trong risk register theo **đường nguyên nhân–hậu quả**, tránh ghi “PII leak” chung chung rồi gán điểm rủi ro tùy ý.

### 2.2. Phạm vi bài toán phải rõ

Một đợt threat modeling có thể chỉ bao phủ một **tính năng checkout**, một **luồng export**, một **dataset analytics** hoặc một **đối tác mới**. Hãy ghi:

- **In scope:** các service, endpoint, bảng, event, bên nhận và môi trường được xét.
- **Out of scope:** những hệ thống chưa được xem; vì sao chưa xét, owner và thời điểm cần đánh giá.
- **Assumptions:** như “Carrier chỉ thấy những đơn được phân công”.
- **Unknowns:** như “chưa biết SDK APM có tự capture request body không”.
- **Version:** release, schema và policy đang được đánh giá.

Đánh dấu **UNKNOWN** trung thực tốt hơn tự giả định một vendor “chắc đã mã hóa/xóa”.

## 3. Privacy by design: đặt câu hỏi từ trước khi thu dữ liệu

Privacy by design trong bối cảnh này nghĩa là **xác định rủi ro và lựa chọn bảo vệ ngay từ thiết kế chức năng, luồng dữ liệu và default**, rồi duy trì khi sản phẩm thay đổi.

Một chuỗi câu hỏi có tính quyết định:

1. **Không thu** field này có hoàn thành chức năng không?
2. Nếu chưa cần ngay, có thể **hoãn thu đến thời điểm sử dụng** không?
3. Có thể dùng **dữ liệu tổng hợp hoặc giảm độ chính xác** không?
4. Có thể thay định danh trực tiếp bằng **pseudonym giới hạn mục đích** không?
5. Có thể **thực hiện tính toán tại hệ thống nguồn**, chỉ chia sẻ kết quả không?
6. Bên nhận có cần **từng record** hay chỉ một tập đã lọc?
7. Có cần lưu bản dữ liệu mới hoặc chỉ truy vấn ngắn hạn?
8. Dữ liệu sẽ **hết mục đích và bị xử lý** thế nào, kể cả log/backup/export?

Không phải mọi đáp án đều là “không thu”: một hệ thống giao hàng có thể thực sự cần địa chỉ chi tiết. Nhưng mục tiêu là **đảm bảo sự cần thiết được xác minh** thay vì lấy khả năng kỹ thuật làm lý do.

### 3.1. Default privacy-aware

Các default cần được threat model:

- Tùy chọn tracking/chia sẻ có đang bật sẵn?
- Form có tự lưu địa chỉ, vị trí, ghi chú hoặc dữ liệu hồ sơ?
- Backend có default `marketing_opt_in=true` hoặc tạo giá trị giả khi field thiếu?
- SDK có tự ghi full URL, IP, form values hoặc device ID?
- Database/ETL có đồng bộ toàn bộ trường bằng `SELECT *`?
- Backup/log có retention không giới hạn chỉ vì chưa ai cấu hình?

Cần phân biệt `missing`, `null`, `false`, `0`, `UNSET` và **lựa chọn do người dùng xác nhận**; không coi một giá trị default là bằng chứng người dùng đã chủ động chọn.

### 3.2. Không đánh đồng privacy by design với một nhãn

Một bảng gắn `RESTRICTED` mà API vẫn trả nguyên entity cho mọi consumer, hoặc log vẫn ghi request body, **chưa đủ bảo vệ**. Nhãn phải kết nối tới **quyền, field scope, masking, mã hóa, retention, xóa và kiểm thử**; đánh giá đe dọa giúp tìm những nơi kết nối ấy bị thiếu.

## 4. Xác định mục đích, chủ thể và tài sản dữ liệu

### 4.1. Bắt đầu bằng purpose statement

Ví dụ:

> “Sử dụng tên, địa chỉ và số liên hệ cần thiết để tạo yêu cầu vận chuyển và giao các đơn đang mở cho đối tác được phân công; các hệ thống analytics chỉ nhận dữ liệu trạng thái hoặc chỉ số tổng hợp phù hợp.”

Mục đích này giúp nhận ra bất thường nếu BI yêu cầu `recipient_phone` hoặc nếu Carrier yêu cầu toàn bộ lịch sử mua.

Một câu “cải thiện sản phẩm” không cho phép xác định tính cần thiết của field. Hãy mô tả **đầu ra nghiệp vụ**, đối tượng, thời điểm và người dùng dữ liệu.

### 4.2. Inventory tối thiểu

| Asset | Data category | Có định danh/liên kết? | Owner | Mục đích |
|---|---|---|---|---|
| `orders.shipping_details` | Contact, address, transaction reference | Có | Order/Logistics Owner | Giao đơn |
| `shipping.dispatch_event` | Shipment reference và payload điều phối | Có thể | Shipping Owner | Điều phối |
| `shipping.carrier_export` | File dữ liệu gửi đối tác | Có | Integration Owner | Giao nhận |
| `ops.delivery_metrics` | Chỉ số tổng hợp | Phụ thuộc độ chi tiết | BI Owner | Thống kê |
| `logs.shipping_errors` | Request ref, error code, có thể raw exception | Có thể | Platform/SRE | Chẩn đoán |
| `backups.orders_snapshot` | Snapshot dữ liệu gốc | Có | Storage/SRE | Khôi phục |
| `staging.order_fixtures` | Dữ liệu test hoặc bản production đã biến đổi | Phải xác minh | QA/Engineering | Kiểm thử |

Khi làm bài thực tế, cần liên kết asset tới data map và chính sách; **không được suy mức nhạy cảm chỉ từ tên bảng**. Một `request_id` vẫn có thể nối về khách, còn dữ liệu tổng hợp có nhóm quá nhỏ vẫn có rủi ro suy ngược.

### 4.3. Giá trị của dữ liệu không chỉ là bí mật

Một bảng định tuyến giao hàng bị sửa địa chỉ có thể gây sai giao nhận dù không bị lộ; một security log bị xóa có thể làm mất khả năng điều tra; mất key backup có thể khiến dữ liệu vẫn cần lưu không thể phục hồi.

Threat model phải xem **tác động tới confidentiality, integrity và availability**, cùng việc dùng dữ liệu **đúng mục đích**.

## 5. Data flow diagram và trust boundaries

Một DFD nên thể hiện **nguồn, xử lý, nơi lưu, bên nhận và từng luồng dữ liệu quan trọng**, không chỉ topology máy chủ.

### 5.1. Thành phần nên có

- **External entity:** người dùng, đối tác, vendor, admin hoặc hệ thống ngoài.
- **Process/service:** API, worker, aggregator, tokenization service, export job.
- **Data store:** database, queue, object store, cache, index, vault, log, backup.
- **Data flow:** nhóm trường hoặc loại dữ liệu được gửi, hướng, purpose và mã luồng.
- **Trust boundary:** khác tenant, account, môi trường, khu vực, vai trò, tổ chức hoặc lớp quyền.
- **Control point:** nơi xác thực, kiểm tra row/field scope, mã hóa, masking, audit, xóa/hết hạn.

### 5.2. DFD cho ứng dụng giao hàng

```mermaid
flowchart LR
    U[Người mua] --> C[Checkout API]
    C --> D[(Order Database)]
    D --> S[Shipping Worker]
    S --> G[Carrier Gateway]
    G --> P[Đối tác vận chuyển]
    D --> A[Analytics Projection]
    A --> W[(Warehouse)]
    W --> R[BI Dashboard]
    C --> L[(App Logs / Traces)]
    S --> L
    G --> L
    L --> V[Log Collector / Vendor]
    D --> B[(Backup / Archive)]
    D --> T[Staging / Test theo policy]
```

Sơ đồ chỉ minh họa. Khi review kỹ thuật, cần bổ sung **danh sách field** trên từng cạnh, trạng thái dữ liệu, mức nhãn, policy version và đường error/retry. Không được tự suy mọi đường trong hình luôn tồn tại ở hệ thống thật.

### 5.3. Danh sách trust boundary

| Boundary | Giả định dễ sai | Điều cần xác minh |
|---|---|---|
| Browser → API | Client chỉ gửi đúng field và purpose | Validation, authorization, default, extra properties |
| API → database | Service có quyền DB nên được xem mọi record | Row/tenant/field access, secret và SQL logging |
| Service → queue | Mọi consumer đều đáng tin như producer | Topic ACL, schema, retry, DLQ, replay |
| API → Carrier | Đối tác dùng dữ liệu đúng purpose | Contract, identity, scope, onward sharing, retention |
| Production → staging | Môi trường test cũng an toàn như prod | Synthetic data, tách quyền/khóa, TTL |
| App → collector/APM | Log “chỉ chứa kỹ thuật” | Raw body, URLs, IP, exception, vendor scope |
| DB → backup/restore | Dữ liệu đã xóa sẽ không quay lại | Retention/restore và tái áp dụng trạng thái xóa |
| Warehouse → dashboard/export | UI không hiện email nghĩa là API không gửi email | Server-side aggregate, download/export authorization |
| Tokenization → mapping vault | Analyst chỉ thấy pseudonym | IAM, key scope, detokenization, bulk queries |

### 5.4. “Dữ liệu trong nội bộ” vẫn vượt trust boundary

Một nhóm BI trong cùng tổ chức có thể không cần đọc thông tin liên lạc của khách hàng. Các service account, nhóm vận hành, kho log và môi trường test có **quyền và mục đích riêng**. Trust boundary không bắt buộc là Internet.

## 6. Theo dấu toàn bộ vòng đời: collect → use → share → retain → delete

| Giai đoạn | Dữ liệu có thể xuất hiện | Threat cần xem | Câu hỏi giảm thiểu |
|---|---|---|---|
| **Collect** | Form, SDK, headers, location, autofill | Thu thừa, default sai nghĩa, ghi dấu hành vi | Có thể không thu/hoãn thu không? |
| **Validate/Transform** | DTO, cache, temp file, normalized values | Lộ qua debug, sai ánh xạ, mất provenance | Có thể bỏ giá trị trung gian không? |
| **Store** | DB, index, object store, token vault | Quyền rộng, lộ backup, sửa sai, key compromise | Có thể giảm cột, tách tenant và key scope? |
| **Use** | API response, UI, worker memory | BOLA/IDOR, bulk read, dùng sai mục đích | Chỉ record/field đúng vai trò? |
| **Share** | Event, CSV, đối tác, dashboard, vendor | Fan-out, onward sharing, xuất quá nhiều | Ai thực sự cần? Có thể tổng hợp không? |
| **Observe** | Log, trace, APM, metrics | Raw body, token, định danh gián tiếp | Structured logs và field allowlist? |
| **Retain** | Archive, cache, backup, replica | Không TTL, bản sao ngoài inventory | Purpose và mốc hết hạn? |
| **Delete/Restore** | Job xóa, snapshot, vendor copies | Xóa thiếu, khôi phục dữ liệu đã hết hạn | Deletion path và test restore? |
| **Test/Develop** | Staging, fixtures, bug reports | Copy production, secret trong log | Dùng synthetic và quyền riêng? |

Không cần sao chép toàn bộ bảng để biết asset có dữ liệu cá nhân hay không. Ưu tiên **schema, contract, data map, metadata và mẫu giả lập**, chỉ tiếp cận dữ liệu thật khi có quyền và mục đích thích hợp.

## 7. Tác nhân và những cách sử dụng gây hại

Đừng chỉ liệt kê “external hacker”. Hãy xét:

- **Người dùng hợp lệ nhưng yêu cầu dữ liệu ngoài quyền:** tài khoản khách A đọc đơn của khách B.
- **Nhân viên có quyền rộng hơn nhu cầu:** analyst export toàn bộ khách thay vì số liệu tổng hợp.
- **Service account bị lạm dụng:** Shipping Worker có quyền query tất cả đơn hoặc giải mã nhiều tenant.
- **Bên nhận dùng vượt mục đích:** vendor dùng số điện thoại giao hàng để tiếp thị.
- **Bên thứ ba hoặc subprocessor:** chuyển dữ liệu tiếp ngoài danh sách được review.
- **SDK/collector mặc định:** tự capture full URL, form values hoặc crash dump.
- **Admin/hạ tầng:** người quản lý storage có thể restore backup vào vùng quyền rộng.
- **Đối thủ đọc dataset pseudonym:** liên kết event với nguồn ngoài để suy ra cá nhân.
- **Lỗi hệ thống hoặc thao tác vô ý:** serializer thêm field, log exception, migration backfill sai, xóa thiếu bản sao.

### 7.1. Abuse case, misuse case và failure case

- **Abuse case:** một người cố tình lạm dụng quyền export để lấy hàng loạt hồ sơ.
- **Misuse case:** một bộ phận dùng dữ liệu thu cho giao hàng để xây hồ sơ tiếp thị mà chưa có đánh giá mục đích phù hợp.
- **Failure case:** hệ thống tự ghi email vào log khi request timeout, dù không ai cố tình lấy trộm.

Threat modeling dữ liệu cần bao phủ **cả cố ý lẫn vô ý**; không chỉ nhìn vào tính tấn công kỹ thuật.

### 7.2. Tác nhân có quyền hợp lệ vẫn có thể gây hại

Một vendor cần bản rõ địa chỉ để giao đơn; mã hóa đường truyền **không giới hạn việc vendor sử dụng dữ liệu sau khi nhận**. Cần kiểm soát tổ chức/hợp đồng, dữ liệu tối thiểu, retention, điều kiện onward sharing và theo dõi tình trạng xử lý.

Điều này phân biệt rủi ro **vi phạm quyền truy cập** với **dùng dữ liệu ngoài mục đích**.

## 8. STRIDE: gợi ý bảo mật cho data flow

**STRIDE** là một phương pháp đặt câu hỏi theo nhóm đe dọa bảo mật. Dùng nó để kiểm tra service, luồng và điểm lưu, nhưng **không xem STRIDE là đầy đủ cho mọi tác hại quyền riêng tư**.

| Nhóm STRIDE | Câu hỏi data-centric | Ví dụ đối với dữ liệu giao hàng |
|---|---|---|
| **Spoofing** | Có thể giả danh caller/recipient/tenant để nhận dữ liệu? | Service giả danh carrier được phân công |
| **Tampering** | Có thể sửa dữ liệu, nhãn hoặc policy trước khi xử lý? | Thay địa chỉ giao hoặc hạ `RESTRICTED` thành `PUBLIC` |
| **Repudiation** | Có thể chối thao tác chia sẻ/sửa dữ liệu do thiếu bằng chứng? | Export CSV không có actor, purpose, thời điểm |
| **Information disclosure** | Ai có thể đọc dữ liệu ngoài phạm vi? | API trả raw customer entity hoặc index log mở rộng |
| **Denial of service** | Dữ liệu/hệ thống có thể không sẵn sàng khi cần? | KMS hỏng khiến service không giải mã được dữ liệu giao đơn |
| **Elevation of privilege** | Có thể vượt quyền từ đọc metadata sang dữ liệu thật? | BI user chuyển từ xem dashboard sang raw export |

### 8.1. Lưu ý không bỏ sót tầng dữ liệu

Một API có TLS và xác thực token vẫn có thể bị **Broken Object Level Authorization (BOLA/IDOR)** nếu không kiểm tra người gọi có quyền với **đơn cụ thể**. Một database bật mã hóa ổ đĩa vẫn có thể bị truy vấn bởi service account có quyền quá rộng.

STRIDE giúp nêu các kịch bản đó, nhưng để bảo vệ dữ liệu còn phải hỏi **tại sao lưu/truyền những field ấy ngay từ đầu**.

### 8.2. Tampering có thể gây hại riêng tư mà không tiết lộ

Sửa sai trường `marketing_preference`, `address`, `deletion_state` hoặc bảng mapping pseudonym có thể dẫn tới xử lý không đúng ý định hoặc sai chủ thể. Threat model cần bảo vệ **tính chính xác, provenance và khả năng sửa sai**, không chỉ tính bí mật.

## 9. LINDDUN và những câu hỏi quyền riêng tư

**LINDDUN** là một nhóm gợi ý threat modeling hướng quyền riêng tư. Các nhóm thường được mô tả là **Linkability, Identifiability, Non-repudiation, Detectability, Disclosure of information, Unawareness và Non-compliance**. Có thể dùng chúng như **danh sách câu hỏi**, không tự coi đây là bộ tiêu chí pháp lý đầy đủ hay phương pháp chấm điểm bắt buộc.

| Nhóm | Câu hỏi cần đặt | Ví dụ |
|---|---|---|
| **Linkability** | Nhiều hoạt động/dataset có thể bị nối về cùng người vượt mục đích? | Cùng `global_user_hash` trên BI, log và vendor |
| **Identifiability** | Có thể suy ra danh tính từ dữ liệu, mapping hoặc nguồn khác? | Mã giả danh + thời gian/vị trí rất cụ thể |
| **Non-repudiation** | Hệ thống tạo dấu vết khiến hoạt động của cá nhân không thể phủ nhận, dù không cần thiết? | Giữ lịch sử chi tiết theo người vô thời hạn |
| **Detectability** | Kẻ quan sát có thể nhận ra một người có mặt trong một tập/hành vi nhạy cảm? | Endpoint tra cứu cho biết một account có trong chương trình đặc thù |
| **Disclosure of information** | Thông tin có thể bị lộ cho người không đúng mục đích? | File xuất, log, vendor SDK có raw dữ liệu |
| **Unawareness** | Người liên quan có thể không biết loại dữ liệu/mục đích/người nhận? | Auto-capture location/device ID không được mô tả rõ |
| **Non-compliance** | Hoạt động có thể không đáp ứng chính sách/nghĩa vụ áp dụng? | Giữ dữ liệu ngoài retention hoặc bỏ qua yêu cầu hợp lệ |

### 9.1. Tại sao linkability là rủi ro dù không có tên?

Dataset có `analysis_subject_ref` ổn định trong một năm có thể cho phép tạo hồ sơ lịch sử rất chi tiết. Một bảng mapping khác hoặc thông tin công khai có thể giúp gắn mã với người thật.

Giải pháp không nhất thiết chỉ là thêm mã hóa: có thể cần **scope pseudonym theo mục đích/kỳ, không đưa cùng mã cho mọi bên nhận, giảm thời gian và độ chi tiết, hạn chế join và chuyển thành aggregate sớm**.

### 9.2. Unawareness cần dữ liệu thực tế, không chỉ một trang chính sách

Nếu UI nói “chỉ thu địa chỉ để giao hàng” nhưng SDK tự động ghi vị trí chính xác hoặc gửi full URL cho vendor, phải so **thông tin đã mô tả** với **đường dữ liệu thực tế**. Threat modeling có thể phát hiện sự khác biệt đó, còn quyết định nghĩa vụ minh bạch cụ thể cần được bộ phận có thẩm quyền xác minh.

### 9.3. STRIDE và LINDDUN bổ sung, không thay nhau

STRIDE thường hữu ích với **truy cập trái phép, giả danh, sửa dữ liệu, từ chối dịch vụ, chối bỏ thao tác**. LINDDUN giúp đặt những câu hỏi như **liên kết hành vi, nhận diện gián tiếp, nhận biết trạng thái nhạy cảm, thiếu minh bạch và sử dụng sai**.

Không có yêu cầu phải ghi đủ **mọi ô STRIDE × LINDDUN** cho mọi field. Chọn nhóm câu hỏi có giá trị theo asset, mục đích và ngữ cảnh, rồi ưu tiên kịch bản có khả năng gây hại.

## 10. Viết một threat scenario có thể kiểm tra

Một risk statement đủ cụ thể nên có:

1. **Asset/data category** và mục đích hợp lệ.
2. **Actor/capability** hoặc lỗi hệ thống có thể kích hoạt.
3. **Entry point/trust boundary**.
4. **Weakness/condition** khiến sự kiện xảy ra.
5. **Action/data operation**: đọc, join, sửa, export, log, giữ, restore.
6. **Tác động** tới cá nhân, dịch vụ và tổ chức.
7. **Control và giả định**.
8. **Bằng chứng/test** và người chịu trách nhiệm.

### 10.1. Mẫu câu

> “Khi **[điều kiện]**, **[actor/process]** có thể **[thao tác với asset]** qua **[đường/ranh giới]** vì **[điểm yếu]**, dẫn tới **[tác động]**. Cần **[biện pháp]**, được xác minh bằng **[test/evidence]**.”

### 10.2. So sánh mô tả yếu và tốt

**Yếu:** “PII leak từ API.”

**Cụ thể hơn:** “Carrier A có credential hợp lệ có thể dùng endpoint `/shipments/{id}` để truy vấn đơn của Carrier B vì server chỉ kiểm tra scope `shipments.read` nhưng không kiểm tra phân công theo `shipment_id`. Điều này có thể tiết lộ địa chỉ và số liên hệ của các đơn không thuộc trách nhiệm Carrier A.”

**Control:** object-level authorization theo người nhận/đơn, projection chỉ field cần, negative test Carrier A↔Carrier B, audit metadata, rate/batch limit.

**Không cần** mô tả chi tiết cách khai thác để thiết kế biện pháp; điều quan trọng là đường lỗi và bằng chứng chống lỗi có thể kiểm tra.

### 10.3. Kịch bản không cần kẻ tấn công

“Khi SDK APM tự capture request body trước bước redaction ở ứng dụng, collector có thể lưu số điện thoại và địa chỉ từ endpoint giao hàng; các dữ liệu này đi ngoài purpose chẩn đoán và tồn tại trong vendor/index.”

Control là **tắt capture body tại nguồn, event allowlist, kiểm tra raw buffer/collector, giới hạn vendor và vòng đời**, không chỉ thêm badge phân loại trên log.

## 11. Thư viện threat scenario theo vòng đời dữ liệu

| ID | Điểm phát sinh | Kịch bản | Tác hại/rủi ro | Gợi ý kiểm soát |
|---|---|---|---|---|
| `T-01` | Form | Tự thu vị trí chính xác không cần thiết | Phơi lộ lịch sử vị trí | Thu địa chỉ đủ dùng, just-in-time, default review |
| `T-02` | Backend DTO | Missing field tự thành `marketing=true` | Trạng thái sử dụng dữ liệu sai nguồn | Explicit state/provenance, contract test |
| `T-03` | API | Trả nguyên entity có dữ liệu nhạy cảm | Over-sharing | DTO allowlist, field/row authorization |
| `T-04` | Multi-tenant DB | Service dùng sai tenant boundary | Lộ hoặc sửa hồ sơ tenant khác | Tenant isolation, query guard, negative test |
| `T-05` | Event bus | Event giàu dữ liệu tới mọi consumer | Nhiều bên nhận ngoài purpose | Purpose-specific contracts, topic ACL |
| `T-06` | Analytics | Join pseudonym với bảng nguồn | Tái nhận diện và profiling | Scope token, tách mapping, hạn join |
| `T-07` | BI | Dashboard chỉ cần số đếm nhưng API trả raw | Dữ liệu cá nhân ở client/download | Server aggregation, quyền export riêng |
| `T-08` | Log/trace | Exception chứa raw body/token | Bản sao nhạy cảm trong observability | Structured events, redaction tại nguồn |
| `T-09` | Export | User có quyền xem được tải mọi bản ghi | Chia sẻ hàng loạt | Batch/row/field limits, approval |
| `T-10` | Vendor | Bên nhận dùng dữ liệu cho purpose mới | Purpose creep/onward use | Giới hạn permitted use, review thay đổi |
| `T-11` | Backup | Snapshot cũ hồi sinh dữ liệu đã xóa | Retention/deletion không nhất quán | Restore reconciliation và lifecycle |
| `T-12` | Staging/test | Production dump được copy để test | Quyền rộng, dữ liệu thật ngoài môi trường | Synthetic data, ngoại lệ có TTL |
| `T-13` | Token vault | Analyst đọc bảng mapping | Mất tác dụng giả danh | Tách quyền, audit, purpose-bound detokenization |
| `T-14` | Key service | Key bị vô hiệu hóa sai làm không thể restore | Mất tính sẵn sàng dữ liệu hợp lệ | Key lifecycle, recovery test |
| `T-15` | Deletion job | Không xóa queue/cache/export/vendor | Dữ liệu tồn tại sau mốc xử lý | Lineage, deletion verification |
| `T-16` | Field migration | Thêm cột mới tự vào serializer | Data minimization bị trôi theo version | Schema diff, explicit projection |
| `T-17` | Audit | Người có quyền sửa/xóa event an ninh | Mất bằng chứng thao tác | Tính toàn vẹn log, quyền và retention |
| `T-18` | Search index | Query/permission làm lộ sự tồn tại record nhạy cảm | Detectability | Query access control, response minimization |

Các kịch bản là **mẫu để bắt đầu thảo luận**. Mức rủi ro và control thực tế phải được xác minh theo hệ thống cụ thể, không sao chép bảng vào báo cáo rồi tự coi hoàn thành.

## 12. Chấm ưu tiên rủi ro mà không tạo độ chính xác giả

Threat modeling thường phải **ưu tiên xử lý**. Có thể dùng thang định tính cho **likelihood** và **impact** với định nghĩa do tổ chức phê duyệt.

### 12.1. Yếu tố likelihood

- Ai có thể đi tới entry point? Internet, đối tác, nhân viên hay chỉ một service?
- Có cần quyền đặc biệt không? Một tài khoản hợp lệ có thể gây sự kiện không?
- Điểm yếu có đang tồn tại trên production hay mới giả định?
- Có đường export/log tự động phát sinh dữ liệu thường xuyên không?
- Có kiểm soát phát hiện/ngăn hiệu quả và bằng chứng test không?
- Mức phức tạp để xảy ra tình huống và tần suất thao tác liên quan?

**Không gán xác suất số học** nếu không có nguồn dữ liệu/giả định phù hợp.

### 12.2. Yếu tố impact

Phân tích riêng:

- **Đối với người liên quan:** lộ liên hệ/vị trí, hồ sơ hành vi, phân biệt đối xử, mất kiểm soát, tác hại riêng tư và khả năng khắc phục.
- **Đối với nghiệp vụ:** gián đoạn, giao hàng sai, dữ liệu hỏng, chi phí xử lý sự cố, hợp đồng và niềm tin.
- **Đối với an ninh:** mất bí mật, integrity, availability, mất khả năng điều tra.
- **Đối với nghĩa vụ:** vi phạm điều kiện/chính sách có thể áp dụng, yêu cầu thông báo hoặc xử lý theo quy định cần thẩm định.

Không tính rủi ro chỉ bằng “số record × tiền phạt cố định”; ngưỡng và nghĩa vụ tùy ngữ cảnh. **Tác hại quyền riêng tư có thể lớn dù khó lượng hóa bằng tiền**.

### 12.3. Ma trận minh họa

| Likelihood \ Impact | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Thấp** | Thấp | Thấp–Trung bình | Trung bình |
| **Trung bình** | Thấp–Trung bình | Trung bình | Cao |
| **Cao** | Trung bình | Cao | Cao / ưu tiên review |

Ma trận chỉ để **sắp xếp công việc**, không phải chuẩn chung. Hai kịch bản cùng nhãn “Cao” có thể cần xử lý khác nhau vì một bên tác động tới rất ít trường hợp nhạy cảm, bên kia tác động tới nhiều cá nhân hoặc ranh giới khác.

### 12.4. Trước và sau kiểm soát

Ghi **inherent risk** dựa trên kịch bản chưa tính control, **control effectiveness** với bằng chứng và **residual risk** sau khi xem control. Không tự hạ rủi ro vì tài liệu policy ghi “mã hóa”; phải kiểm tra **nơi có bản rõ, IAM, API, log, export, backup**.

Nếu thiếu dữ liệu về bên nhận hoặc retention, đánh dấu **UNKNOWN/NEEDS_REVIEW** và nêu quyết định tạm thời, không chấm thấp cho xong.

## 13. Risk register: chuyển mô hình thành hạng mục có owner

Một hồ sơ rủi ro có thể ghi:

```yaml
risk_id: DATA-TM-SHIPPING-007
status: needs_validation
feature: shipping-dispatch
model_version: 1
scope:
  source_asset: orders.shipping_details
  destination: shipping.carrier_api
  environment: production
  data_categories:
    - personal_data
    - contact_information
    - delivery_address
  purpose_id: P-SHIPMENT-FULFILLMENT

scenario:
  actor: authenticated_but_wrong_carrier
  boundary: shipping_api_to_external_partner
  weakness: missing_object_level_assignment_check
  action: read_shipments_outside_assignment
  impact: potential_unauthorized_disclosure
  related_categories:
    - STRIDE_information_disclosure
    - LINDDUN_disclosure

assessment:
  likelihood: needs_review
  impact: potentially_high
  assumptions:
    - carrier_credentials_are_separate
    - shipment_assignment_is_available_server_side
  unknowns:
    - old_api_version_behavior
    - partner_export_cache_retention

controls:
  - object_level_authorization_per_shipment
  - field_projection_for_delivery_purpose
  - partner_identity_and_tenant_verification
  - transfer_audit_metadata_only
  - export_scope_and_rate_limits
  - recipient_retention_review

verification:
  - cross_carrier_negative_api_test
  - old_client_contract_test
  - check_partner_export_and_log_payload
  - review_permission_and_data_flow

ownership:
  business_owner: logistics
  technical_owner: shipping-platform
  security_reviewer: data-security
  approval_state: pending
  review_trigger:
    - new_recipient
    - new_field
    - contract_version_change
    - key_or_identity_change
```

Đây là **metadata giả định**, không phải kết luận có lỗ hổng thật hoặc chứng nhận policy. Thông tin về key/credential, dữ liệu khách thật hoặc bằng chứng chứa raw payload **không nên đặt trong risk register**.

### 13.1. Một risk có thể gắn nhiều asset

Nếu một SDK log raw shipping payload, phải liên kết từ source tới **log forwarder, collector, index, vendor và archive**. Một mitigation sửa ở ứng dụng không tự khắc phục log đã lưu ở bản cũ.

### 13.2. Owner của risk không nhất thiết là người viết code

Business Owner xác nhận mục đích và tác động; Data/Privacy/Security xem điều kiện bảo vệ; Engineering/SRE thực thi; người có thẩm quyền phê duyệt chấp nhận rủi ro hoặc ngoại lệ. **Không dùng chức danh “owner” chung mà không rõ trách nhiệm ra quyết định**.

## 14. Quy trình threat modeling cho dữ liệu theo 10 bước

### Bước 1 — Chốt phạm vi, phiên bản và mục đích

Ghi chức năng, release, data sources, recipient, business outcomes, môi trường; xác nhận purpose và những câu hỏi chưa rõ. Không chờ có toàn bộ production mới bắt đầu.

### Bước 2 — Kiểm kê asset và phân loại

Từ schema/contract/data catalog, xác định field, dataset, data category, classification, owner và nơi có bản sao. Không tự suy nhãn cao/thấp chỉ từ field name.

### Bước 3 — Vẽ DFD và trust boundaries

Thể hiện các điểm **collection, validation, processing, storage, use, sharing, observation, retention, delete/restore**. Đánh dấu chỗ dữ liệu đi từ production sang test, nội bộ sang vendor, hoặc raw dataset sang analytics.

### Bước 4 — Xác định người và hệ thống có quyền

Liệt kê user, service accounts, admin, hỗ trợ, analyst, vendor, data subject, các bên nhận tiếp theo. Phân biệt quyền **xem metadata, xem bản rõ, chỉnh sửa, export, giải mã, tra pseudonym**.

### Bước 5 — Phát triển threat/misuse scenarios

Dùng CIA, STRIDE, LINDDUN và suy luận theo luồng, không dừng ở checklist. Ưu tiên kịch bản:

- Thu nhiều hơn mục đích.
- Chia sẻ không cần hoặc sai bên nhận.
- Quyền quá rộng theo field/record/tenant.
- Tái nhận diện từ pseudonym hoặc dữ liệu kết hợp.
- Log/SDK/backup/test tạo bản sao ngoài inventory.
- Retention/xóa không theo vòng đời.
- Sai integrity dẫn đến quyết định hoặc thao tác về người bị ảnh hưởng.

### Bước 6 — Kiểm chứng giả định

Tìm bằng chứng từ **API schema, access matrix, test, code config, data map, vendor contract và lifecycle policy**. Không cần mở raw hồ sơ khách nếu metadata/fixture có thể chứng minh.

### Bước 7 — Ưu tiên và chọn giảm thiểu

Với từng threat, cân nhắc theo thứ tự:

1. **Loại bỏ data flow** nếu không cần.
2. **Giảm field/row/time/recipient**.
3. **Phân tách dữ liệu và quyền**, dùng aggregate hoặc pseudonym phù hợp.
4. **Bảo vệ phần còn lại** bằng authorization, masking, mã hóa, integrity controls, audit và lifecycle.
5. **Phát hiện/phản ứng** khi control lỗi hoặc sự cố xảy ra.

### Bước 8 — Giao owner, ghi quyết định và ngoại lệ

Đặt risk owner, control owner, trạng thái, target release/trigger, trade-off và bằng chứng sẽ thu. Ngoại lệ cần phạm vi, người phê duyệt, lý do, biện pháp bù và mốc rà soát; không biến “legacy” thành miễn trừ vô hạn.

### Bước 9 — Kiểm thử đường thực tế

Kiểm tra UI/backend/API/event, các đường lỗi/retry, log/collector/SDK, file export, vendor, backup restore, staging/test, quyền truy cập và xử lý yêu cầu hợp lệ. **Test một endpoint thành công không chứng minh toàn bộ dòng dữ liệu đúng**.

### Bước 10 — Duy trì theo thay đổi

Cập nhật khi thêm field, nguồn, purpose, recipient, subprocessor, SDK, schema, environment, KMS, key mapping, retention hoặc workflow xóa/restore. Threat model là **tài liệu sống có version**, không phải PDF hoàn tất một lần.

```mermaid
flowchart TD
    A[Purpose + scope + owner] --> B[Inventory + classification]
    B --> C[Data flow + trust boundaries]
    C --> D[Actors + legitimate access]
    D --> E[Threat/misuse scenarios]
    E --> F[Evidence + risk assessment]
    F --> G{Có thể loại data flow?}
    G -->|Có| H[Không thu/không chia sẻ]
    G -->|Không| I[Giảm field, row, time, recipient]
    H --> J[Control design + ownership]
    I --> J
    J --> K[Test và kiểm chứng]
    K --> L[Review residual risk]
    L --> M[Theo dõi thay đổi]
    M -->|Schema/purpose/recipient thay đổi| B
```

## 15. Ưu tiên biện pháp tránh rủi ro bằng minimization

### 15.1. Giảm thu thập

Nếu checkout có mục đích tạo đơn, cần hỏi việc tự thu GPS chính xác, ngày sinh, device fingerprint hoặc lịch sử duyệt web **có cần cho từng chức năng** không. Thu thập không cần tạo thêm asset, người được quyền và yêu cầu xóa.

**Control:** field/purpose registry, UI default review, server-side validation và test khi người dùng không tương tác.

### 15.2. Giảm lưu trữ

Dữ liệu có thể bị sao chép tại queue, buffer, cache, search index và log. Không tạo bản raw chỉ vì hệ thống cho phép. Nếu chỉ cần số liệu, cân nhắc aggregate trước khi lưu warehouse.

**Control:** explicit projection, log allowlist, TTL, giảm số bản và mapping retention theo asset.

### 15.3. Giảm truy cập

Người dùng có quyền xem trạng thái đơn không mặc định có quyền xem số liên hệ; BI có quyền xem dashboard không nên có quyền bulk export raw. Nếu cần nhận diện người trong một luồng, dùng **pseudonym scope phù hợp** và tách mapping, không coi pseudonym là anonymous.

**Control:** RBAC/ABAC kết hợp object/field/tenant/purpose checks, masking tại server, kiểm tra quyền giải mã và truy cập kho mapping.

### 15.4. Giảm chia sẻ

Không đưa cùng customer object cho Carrier, Payment Provider, Email Service và BI. Mỗi recipient có **purpose và DTO/contract riêng**, row scope, thời điểm, retention và onward use.

**Control:** per-purpose endpoint/event, recipient allowlist, export limits, test field/row/consumer, vendor review.

### 15.5. Giảm thời gian tồn tại

Không tự gán “mặc định giữ mãi” cho queue retry, CSV export, log, data lake hoặc backup. Retention phải dựa vào purpose và nghĩa vụ thực tế; những bản cần giữ phải được bảo vệ đúng mức.

**Control:** trigger hết hạn, deletion workflow, backup/restore reconciliation, audit metadata về kết quả và ngoại lệ.

## 16. Chọn kiểm soát theo loại rủi ro, không chỉ theo label

| Threat | Ngăn/giảm | Phát hiện | Phục hồi/xử lý |
|---|---|---|---|
| API đọc đơn ngoài quyền | Object-level auth, tenant scoping, field projection | Negative test, alert truy vấn bất thường | Thu hồi quyền, điều tra phạm vi, xử lý sự cố |
| Log raw customer object | Không serialize body, event allowlist | Scan/test marker giả ở index/collector | Xử lý log lịch sử theo policy |
| BI dùng raw dữ liệu cho thống kê | Server aggregation, purpose-specific dataset | Schema diff, access review, DLP | Thu hồi export, sửa mapping và quyền |
| Token mapping lộ | Vault tách IAM, key scope, hạn detokenization | Key/mapping access audit | Key response, migration và review rủi ro liên kết |
| Event fan-out ngoài purpose | Contract/consumer allowlist, topic ACL | Subscriber audit, schema test | Dừng luồng, xử lý bản sao ở consumer |
| Vendor onward use | Purpose/recipient restrictions, data minimization | Vendor review, báo cáo/đối soát có căn cứ | Offboarding, xử lý bản đã nhận |
| Backup hồi sinh dữ liệu đã xóa | Deletion-aware restore workflow | Restore test, audit lifecycle | Reconciliation theo yêu cầu hợp lệ |
| Sai lệch địa chỉ/đơn | Validation, integrity checks, quyền sửa | So sánh nguồn, audit changes | Correction workflow, thông báo/khắc phục phù hợp |
| KMS không sẵn sàng | Recovery design, scoped access, SLO | Availability monitoring, drills | Khôi phục có quyền, không fail-open plaintext |
| Production data trong test | Synthetic fixtures, tách key/role | Environment audit, copy pipeline review | Xử lý copy, khóa truy cập, remediation |

**Mã hóa không thay minimization.** Một trường không cần thì không nên thu chỉ vì sẽ được mã hóa. Một API trả nguyên dữ liệu sau khi giải mã vẫn có thể rò dữ liệu nếu quyền sai.

## 17. Thiết kế threat modeling trong Spring Boot/API

Mục đích của code minh họa là cho thấy **nơi enforcement cần tồn tại**, không phải cung cấp trọn một thư viện security.

### 17.1. Tránh trả nguyên entity

```java
// Ví dụ anti-pattern: Entity có thể chứa field ngoài mục đích caller.
@GetMapping("/shipments/{shipmentRef}")
public ShippingEntity readShipment(@PathVariable String shipmentRef) {
    return repository.getShipment(shipmentRef);
}
```

Nếu `ShippingEntity` chứa tên, email, điện thoại, địa chỉ, ghi chú và thông tin giao dịch, mọi client được gọi endpoint có thể nhận nhiều hơn nhu cầu.

### 17.2. DTO theo purpose và authorization theo object

```java
public record CarrierShipmentDto(
    String shipmentRef,
    String recipientName,
    String recipientPhone,
    String deliveryAddress
) {}

public CarrierShipmentDto getAssignedShipment(
        AuthenticatedWorkload caller,
        String shipmentRef) {

    // Phải xác minh caller, tenant, carrier, đơn được phân công,
    // trạng thái xử lý và purpose đã được server phê duyệt.
    authorization.requireAssignedShipment(
        caller, shipmentRef, "P-SHIPMENT-FULFILLMENT"
    );

    ShippingProjection approved =
        shippingRepository.readApprovedFields(shipmentRef);

    return new CarrierShipmentDto(
        approved.shipmentRef(),
        approved.recipientName(),
        approved.recipientPhone(),
        approved.deliveryAddress()
    );
}
```

`AuthenticatedWorkload`, `authorization` và `shippingRepository` là interface/thành phần giả định. Cần xử lý TOCTOU, thay đổi phân công, concurrency, tenant isolation, lỗi/timeout, authentication và audit trong triển khai thực tế.

**Không dựa vào `purpose_id` do client tự khai** để cấp quyền. Purpose và scope phải được đối chiếu với identity, policy và context đáng tin ở server.

### 17.3. Log theo mã lỗi, không theo request body

```java
// Tránh:
log.error("Shipping failed: {}", shippingRequest);

// Tốt hơn về minimization, khi các giá trị đã qua kiểm soát:
log.warn(
    "event=shipping_dispatch_failed request_ref={} error_code={} attempt={}",
    safeRequestRef,
    safeErrorCode,
    attempt
);
```

Mã lỗi và request reference phải không chứa secret; exception/message, HTTP middleware, gateway, SQL parameter, APM và collector cũng cần được review. Chỉ sửa một logger không bảo đảm không có đường raw khác.

### 17.4. Threat case khi missing metadata

Nếu label/purpose registry tạm thời không truy cập được, không mặc định:

```text
if (classificationLookupFailed) {
    classification = "PUBLIC";
    allowExportAll();
}
```

Cần thiết kế fallback phù hợp rủi ro: chặn export ngoài phạm vi hoặc dùng policy bảo vệ thận trọng đã được phê duyệt, báo owner và xử lý phục hồi. Không làm hệ thống ngừng mọi tác vụ không cần thiết, nhưng **không fail-open cho hành vi lộ dữ liệu nhạy cảm**.

### 17.5. Contract tests nên kiểm tra điều gì?

- Caller của Carrier A không lấy được đơn của Carrier B.
- Một field nhạy cảm mới trong Entity **không tự xuất hiện** trong DTO.
- Không có secret/địa chỉ trong log khi exception, timeout, retry.
- Đường response/cache/serialization cũ không bypass authorization.
- API download/export không tự cấp quyền chỉ vì người dùng xem được dashboard.
- Trường `null`/missing/default không tạo consent/preference sai nghĩa.
- Schema event cho BI không chứa email hoặc customer object nếu không cần.
- Nếu role thay đổi trong lúc job chạy, quyền batch vẫn được kiểm tra theo thiết kế.

## 18. Threat modeling cho pseudonymization, join và BI

### 18.1. Định danh trực tiếp và gián tiếp

Email, số điện thoại và tên là định danh dễ thấy. Nhưng `customer_id`, `order_ref`, `session_id`, IP, địa điểm hoặc chuỗi thời gian cũng có thể **liên kết đến người** thông qua nguồn khác.

Khi threat model một data warehouse, liệt kê mọi **quasi-identifier** và tập dữ liệu có thể join, không chỉ những cột tên `email` hay `phone`.

### 18.2. Pseudonymization không mặc định là ẩn danh

Một mã ổn định giúp BI nối các sự kiện; nếu mapping vault, khóa bí mật hoặc các thuộc tính hiếm còn cho phép nhận diện, dataset vẫn cần bảo vệ theo chính sách.

Các câu hỏi:

- Pseudonym được sinh **theo purpose/tenant/recipient/kỳ** hay dùng global?
- Ai giữ mapping hoặc key; ai có thể detokenize?
- Dataset có thời điểm/vị trí quá chi tiết, nhóm nhỏ hoặc hành vi đặc biệt?
- Consumer có thể join với bảng nguồn không?
- Log/SDK có đồng thời ghi raw ID, full URL hoặc email?
- Khi xóa một chủ thể, có thể tìm các phiên bản token và bản sao liên quan không?

### 18.3. Không gửi global ID cho mọi bên

Một `global_user_hash` ổn định ở carrier, BI và đối tác quảng cáo có thể tạo đường link giữa những mục đích khác nhau.

Nếu mục đích chỉ cần số lượng, **aggregate trước khi chia sẻ** thường phù hợp hơn. Nếu cần nối theo chủ thể, xem xét pseudonym theo scope và retention đã duyệt, kết hợp giới hạn quyền export.

### 18.4. Kích thước nhóm và suy luận

Một dashboard chỉ hiển thị “số đơn” có thể tiết lộ thông tin nếu lọc đến nhóm chỉ một người. Threat model cần xem filter, drill-down, số liệu kết hợp, khoảng thời gian và dữ liệu công khai bên ngoài.

Không khẳng định mọi báo cáo đã tổng hợp đều `PUBLIC` mà không đánh giá nguy cơ suy ngược.

## 19. Threat modeling cho log, backup, export và dữ liệu test

### 19.1. Log/tracing là bản sao nghiệp vụ nếu chứa payload

Một `INFO` log có raw request chứa địa chỉ không tự ít nhạy cảm hơn database nguồn. Sự kiện có thể đi qua stdout, agent buffer, collector, index, archive, APM vendor và ticket.

**Mitigation ưu tiên:** field allowlist, error code, request reference phù hợp và không log raw body. Sau đó mới áp mã hóa/role/retention cho metadata cần giữ.

### 19.2. Backup và restore là hai trust boundaries

Mã hóa backup không đủ nếu mọi admin đều có quyền restore và giải mã; xóa record ở database không đồng nghĩa bản snapshot cũ đã mất. Threat model cần xem:

- Ai tạo/đọc/tải/restore backup?
- Key nào giải mã được; nếu key mất thì phục hồi ra sao?
- Có bản sao ở vùng/đối tác khác không?
- Retention và exception được quyết định thế nào?
- Khi restore, trạng thái dữ liệu đã xóa/hết hạn được **tái áp dụng** trước khi hệ thống phục vụ không?

Không hủy key dùng chung một cách vô kiểm soát để “xóa một record”, gây mất khả năng truy cập những dữ liệu còn cần hợp lệ.

### 19.3. Export là đường truy cập khác API xem

Người xem một dashboard có thể cần số liệu nhưng **không cần quyền tải raw dataset**. Threat model phải kiểm tra:

- Export fields/rows, batch size và khoảng thời gian.
- Actor, purpose, recipient và link download.
- File được lưu ở đâu, trong bao lâu, có bản sao từ email/ticket không?
- Có thể mở rộng bằng cách chỉnh query/body tham số không?
- Có audit metadata mà không sao chép file chứa dữ liệu thật vào log không?

### 19.4. Staging/test không được xem là môi trường “an toàn vì không phục vụ khách”

Dữ liệu production copy sang staging có thể bị mở cho developer, nhà cung cấp test hoặc CI logs. Ưu tiên **synthetic fixtures** phản ánh cấu trúc nghiệp vụ; nếu bắt buộc dùng dữ liệu biến đổi từ nguồn thật, phải đánh giá rủi ro còn lại, quyền và TTL, không chỉ đổi tên/email.

### 19.5. Xóa dữ liệu không chỉ là DELETE SQL

Cần xem cache, search index, queue, DLQ, log, export, archive, backup, warehouse, vendor và test. Các nơi có khả năng xóa khác nhau; **ghi rõ ngoại lệ và kế hoạch xử lý**, không cam kết “xóa hoàn toàn tức thì” khi chưa có bằng chứng.

## 20. Đánh giá tác động với người bị ảnh hưởng

Bảo mật không chỉ bảo vệ tài sản của tổ chức. Một threat model hướng dữ liệu nên hỏi **điều gì có thể xảy ra với cá nhân** nếu dữ liệu bị lộ, sai, bị liên kết hoặc sử dụng ngoài mục đích.

### 20.1. Các dạng tác hại có thể xảy ra

- **Lộ thông tin liên hệ/địa chỉ:** tiếp cận ngoài mong muốn hoặc suy luận về nơi ở.
- **Lộ lịch sử hành vi:** profiling, giám sát hoặc suy luận các thuộc tính riêng tư.
- **Sai dữ liệu:** giao nhầm, từ chối dịch vụ, tính phí sai hoặc quyết định sai.
- **Lộ trạng thái nhạy cảm:** một người có mặt trong dataset/quy trình cụ thể có thể bị suy ra.
- **Mất quyền kiểm soát:** dữ liệu đã chuyển tiếp và khó tìm/xử lý.
- **Không thể sửa/xóa theo quy trình hợp lệ:** bản sao tiếp tục tạo quyết định sai hoặc không còn phù hợp.
- **Gián đoạn hệ thống:** dữ liệu không sẵn sàng đúng lúc để thực hiện giao dịch thiết yếu.

### 20.2. Không giả định mọi người chịu tác động như nhau

Cùng một field có thể gây tác hại rất khác tùy bối cảnh, mức độ chi tiết, đối tượng dữ liệu và khả năng kết hợp. Ví dụ, địa chỉ giao hàng được dùng để giao một đơn khác với việc công khai chuỗi địa chỉ theo lịch sử dài.

Không nên mô hình hóa tác động quyền riêng tư chỉ bằng **số bytes** hoặc **số người dùng**. Các yếu tố như tính nhạy cảm theo ngữ cảnh, đối tượng dễ bị tổn thương, thời gian tồn tại và khả năng khắc phục cần được cân nhắc với sự tham gia của người có trách nhiệm.

### 20.3. Nghĩa vụ pháp lý cần được xác minh riêng

Không có kết luận phổ quát rằng mọi dữ liệu cá nhân đều phải có một cơ chế consent duy nhất, một thời hạn giữ cố định hoặc một mức phạt chuẩn. Threat model nên ghi **điều kiện và nghĩa vụ cần review**, liên kết với đánh giá của bộ phận phù hợp, không tự thay thế tư vấn/thẩm định pháp lý.

## 21. Theo dõi giả định, quyết định, test và drift

Một sơ đồ DFD sẽ lạc hậu nếu hệ thống thay đổi liên tục. Cần **review triggers**:

- Thêm field, API endpoint, event consumer, Kafka topic hoặc một bảng join.
- Mở thêm recipient/vendor/subprocessor, export path hoặc mục đích mới.
- Thay schema, serializer, middleware, logging, SDK APM/tracking.
- Dùng một định danh/pseudonym cho nhiều purpose khác.
- Di chuyển data store, thay KMS/IAM/key scope hoặc cơ chế mã hóa.
- Sửa retention, backup, restore, deletion workflow hoặc yêu cầu dữ liệu.
- Copy production sang staging, test hoặc môi trường nhà cung cấp.
- Có incident, finding security/privacy hoặc yêu cầu mới từ người dùng.

### 21.1. “Approved” không đồng nghĩa “Verified”

- **PROPOSED:** threat và control đang được đề xuất.
- **APPROVED:** người có thẩm quyền chấp thuận thiết kế/phạm vi.
- **IMPLEMENTED:** control đã được triển khai theo version.
- **VERIFIED:** bằng chứng test xác nhận trong môi trường, phạm vi, ngày cụ thể.
- **STALE:** schema/purpose/recipient hoặc assumption đã thay đổi.
- **EXCEPTION:** có ngoại lệ đã phê duyệt với giới hạn/thời hạn và biện pháp bù.

Trạng thái “Verified” không được tự dùng khi mới có một policy document hoặc test ở môi trường khác.

### 21.2. Chỉ số theo dõi thiết thực

- Tỷ lệ data flow có purpose, owner, field list và trust boundary rõ.
- Số asset/recipient/SDK chưa được kiểm kê.
- Số kịch bản rủi ro có owner, control, test và residual decision.
- Số API/event contract bị thêm field mà thiếu review.
- Số nơi raw payload còn xuất hiện trong log/export/staging.
- Số quyền đọc/tra ngược/export ngoài nhu cầu.
- Số dữ liệu/bản sao không có retention/deletion path.
- Tỷ lệ test object/tenant isolation, log minimization, restoration và vendor flow đạt.
- Số rủi ro `UNKNOWN`/`STALE`/`EXCEPTION` quá hạn xem lại.

**Đừng tối ưu số lượng threat được đóng mà quên rủi ro thực tế.** Một threat “đã có control” nhưng chưa có test hoặc vẫn còn bản sao cũ có thể chưa được xử lý.

## 22. Case study xuyên suốt: checkout → giao hàng → analytics

### 22.1. Hệ thống giả định

Một nền tảng thương mại điện tử có:

1. **Checkout UI:** nhập thông tin người nhận, chọn lưu địa chỉ và một số tùy chọn không liên quan giao hàng.
2. **Order API / DB:** lưu trạng thái đơn, thông tin giao nhận.
3. **Shipping Worker:** gửi dữ liệu vận chuyển cho Carrier A.
4. **Payment Service:** xử lý giao dịch và lưu mã đối soát.
5. **Analytics Pipeline:** đo tỷ lệ checkout thành công theo phiên bản ứng dụng.
6. **Log/Trace/APM:** ghi sự kiện vận hành, lỗi và thời gian xử lý.
7. **Backup, CSV export, staging:** bản sao theo những mục đích khác nhau.

**Mục đích chính:** tạo đơn, thu xếp vận chuyển, xử lý thanh toán và đo số liệu vận hành **theo từng luồng riêng**. Không tự gộp thành “xử lý mọi dữ liệu khách”.

### 22.2. DFD rút gọn có phân luồng

```mermaid
flowchart TD
    U[Checkout UI] --> O[Order API]
    O --> D[(Order DB)]
    O --> P[Payment Adapter]
    D --> S[Shipping Worker]
    S --> C[Carrier API]
    O --> E[Analytics Projection]
    E --> A[(Analytics Warehouse)]
    D --> B[(Encrypted Backup)]
    D --> T[Test fixtures theo policy]
    O --> L[(Operational Log)]
    P --> L
    S --> L
    A --> R[BI Dashboard]
```

Các luồng cần được bổ sung bảng field-level mapping trong môi trường thực.

### 22.3. Threats được nhóm workshop phát hiện

| ID | Kịch bản | Phân tích | Kiểm soát đề xuất |
|---|---|---|---|
| `S-01` | UI tự bật lưu địa chỉ | Lưu vào profile ngoài nhu cầu của đơn hiện tại nếu chưa được review | Default review, tách purpose lưu hồ sơ |
| `S-02` | Order API serialize toàn `Customer` | Shipping nhận ngày sinh/preferences dù không cần | DTO theo purpose, allowlist |
| `S-03` | Carrier A gọi đơn Carrier B | Object/tenant authorization có thể thiếu | Identity + assignment check, negative test |
| `S-04` | Payment Adapter ghi response raw | Log chứa transaction data/secret | Error code, metadata tối thiểu |
| `S-05` | Analytics dùng `customer_id` global | Join hành vi với hồ sơ cá nhân | Aggregate hoặc scoped pseudonym |
| `S-06` | APM ghi full URL/query | Bản sao dữ liệu qua vendor | Disable body/query capture, vendor config test |
| `S-07` | CSV export không giới hạn số dòng | Nhân viên có thể tải hàng loạt đơn | Role/row/field/batch/export controls |
| `S-08` | Backup restore hồi sinh dữ liệu đã xóa | Vi phạm vòng đời và kỳ vọng xử lý hợp lệ | Restore reconciliation, retention plan |
| `S-09` | Staging dùng production dump | Developer và QA nhận dữ liệu người thật | Synthetic fixtures, tách quyền/khóa |
| `S-10` | Đối tác dùng số liên hệ để quảng cáo | Purpose creep, onward use | Permitted-use policy, contract và review |

### 22.4. Quyết định ưu tiên cho S-02: over-sharing của Order API

**Vấn đề:** nguồn có đầy đủ `CustomerEntity`, Shipping Worker chỉ cần những trường cho đơn đang giao nhưng event hoặc API response nhận thêm nhiều dữ liệu.

**Biện pháp tránh trước:** không gửi nguyên entity; chỉ tạo `ShippingRequest` với `shipment_ref`, tên, liên hệ và địa chỉ thực sự cần. Bắt buộc row scope theo assignment.

**Biện pháp bảo vệ:** xác thực workload, authorization theo đơn, bảo vệ kênh truyền, quyền/retention của file xuất và không log raw payload.

**Bằng chứng:** contract test cho field allowlist, negative test caller khác carrier, log/trace test, kiểm tra consumer list và việc bản export có TTL theo policy.

**Residual risk:** Carrier được phép vẫn có bản rõ cần để giao. Phải xem **điều kiện sử dụng ở bên nhận và lifecycle**, không thể coi kết thúc kiểm thử API là hết mọi rủi ro.

### 22.5. Quyết định ưu tiên cho S-05: analytics quá nhiều định danh

Nếu chỉ cần tỷ lệ checkout thành công theo phiên bản ứng dụng, chuyển các chỉ số sau khi tổng hợp có thể đủ:

```json
{
  "metric_name": "checkout_completion",
  "period": "2026-W48",
  "app_version": "2.5.0",
  "started": 12500,
  "completed": 10300
}
```

Số liệu **giả định**, không đại diện môi trường thật. Thiết kế không cần email/phone/customer ID tại dashboard. Dù vậy phải xem nhóm nhỏ, quyền drill-down, dữ liệu nguồn ở aggregator và retention.

Nếu thực sự cần đo **người quay lại**, có thể cân nhắc pseudonym scope theo purpose/kỳ và đánh giá lại rủi ro liên kết thay vì thêm global ID.

### 22.6. Trường hợp không thể loại dữ liệu

Carrier cần địa chỉ đầy đủ cho đơn được phân công. Khi không thể tránh dữ liệu có định danh:

- Chỉ chuyển ở **thời điểm nghiệp vụ cần**.
- Chỉ những **đơn đang thuộc trách nhiệm** của carrier.
- Chỉ **các field cần cho điều phối**.
- Dùng kênh đã xác thực, mã hóa khi phù hợp.
- Không mở export/debug rộng và không dùng lại cho mục đích khác.
- Có retention/offboarding và cách xử lý bản sao ở bên nhận.

**Threat modeling không bắt sản phẩm mất chức năng**, mà giúp tổ chức diễn giải lý do giữ bản rõ và nơi nào phải ngăn lan truyền.

## 23. Bài thực hành: mô hình đe dọa cho luồng xuất báo cáo giao hàng

**Tình huống:** Nhóm Logistics muốn cho phép tải CSV về tình trạng giao hàng. CSV hiện lấy `SELECT *` từ bảng đơn, chứa người nhận, địa chỉ, điện thoại, ghi chú, mã đơn, trạng thái, thời gian và số tiền. Một số nhân viên thuộc BI và Support có quyền export. File được lưu ở object storage, link tải kéo dài, log dịch vụ ghi tên file và exception raw. Staging được copy từ production để test.

### 23.1. Yêu cầu

1. Viết **purpose statement** cho hai nhu cầu khác nhau: thống kê tỷ lệ giao thành công và xử lý một vụ việc giao hàng cụ thể.
2. Chọn **in-scope assets**: bảng nguồn, export job, object, download link, log, cache, archive, backup, staging và bên nhận ngoài nếu có.
3. Vẽ **DFD** và đánh dấu ít nhất **ba trust boundaries**, gồm server→người tải và production→staging.
4. Liệt kê data categories, định danh trực tiếp/gián tiếp, nhãn phân loại cần review và các bản sao.
5. Nêu ít nhất **tám threat scenarios**, có cả security (wrong-object access, token leakage) và privacy (purpose creep, over-collection, linkability, long retention).
6. Với mỗi threat, viết **actor, weakness, operation, impact**, không chỉ ghi tên “rò PII”.
7. Đề xuất quyết định **không chia sẻ hoặc tổng hợp** trước khi dùng masking, encryption và IAM.
8. Thiết kế **hai export contracts** khác nhau cho BI và Support; giới hạn field, row, duration và quyền.
9. Nêu cách phát hiện và xử lý log raw, file cũ, link quá hạn, backup restore và production fixtures.
10. Lập **risk register** cho hai threat ưu tiên, có owner, residual risk, assumption, test và trigger review.
11. Viết ít nhất **mười test cases** cho field/row auth, purpose, expired link, schema change, log, collector, export, restore và vendor.
12. Giải thích điều kiện nào khiến mức rủi ro phải được đánh giá lại, không tự đặt nghĩa vụ hoặc thời hạn pháp lý chung.

### 23.2. Lời giải minh họa: mục đích và contract

**Purpose BI:** “Tính tổng số đơn, số đơn giao thành công và tỷ lệ theo tuần, carrier hoặc vùng tổng quát để theo dõi vận hành.” Có thể dùng **aggregate**, không nhất thiết cần CSV cấp người.

**Purpose Support:** “Xem những trường cần thiết để xử lý một case giao hàng được phân công, có giới hạn bản ghi, người xem và thời gian truy cập.” Có thể cần địa chỉ/điện thoại cho **đơn cụ thể**, nhưng không cần export toàn hệ thống.

| Bên sử dụng | Đầu ra | Field đề xuất | Field không tự được phép |
|---|---|---|---|
| BI | Thống kê theo kỳ/carrier | Week, carrier code, count, success count | Phone, address, note, raw user ID |
| Support | Xử lý một đơn/case | Shipment ref, trạng thái, thông tin giao nhận cần cho case | Toàn bộ lịch sử mua, mọi đơn, marketing fields |
| SRE | Điều tra lỗi export | Job ref, error code, duration, record count | Nội dung các dòng trong file |
| Staging/Test | Kiểm thử pipeline | Synthetic fixtures và CSV giả lập | Production dump/raw customer data |

### 23.3. Lời giải minh họa: threat và test

| Threat | Control | Bằng chứng |
|---|---|---|
| BI tải CSV chứa địa chỉ | Server-side aggregation và DTO khác | Contract test không có cột định danh |
| Support export mọi đơn | Row/object authorization, limit | Negative test đơn ngoài quyền |
| Link tải sống lâu hoặc lộ | TTL và quyền truy cập link/file theo policy | Expiry test, audit download |
| Logger ghi raw row | Log allowlist, không serialize exception/request | Error-path test với fixture giả |
| Restore khôi phục CSV đã hết hạn | Lifecycle/restore reconciliation | Restore exercise và report |
| Field mới tự xuất hiện | Không dùng `SELECT *`, schema diff | Test khi thêm cột nhạy cảm giả |
| Staging nhận production | Synthetic fixtures, tách IAM và storage | Test/environment config review |
| Vendor nhận data ngoài purpose | Recipient review, allowlist, onward-sharing condition | Contract + integration test |
| Export chứa ID có thể join | Giảm định danh/độ chi tiết, xem pseudonym/aggregate | Linkability assessment |
| Người có quyền xem được bulk export | Tách view và export permission | IAM/auth negative test |

**Kết luận cho bài tập:** Thiết kế không nên bắt đầu từ “mã hóa CSV toàn bộ rồi cho mọi người tải”. Với BI, có thể **bỏ hẳn dữ liệu cấp người**. Với Support, giới hạn **một case được phân công**, có quyền server-side và lifecycle riêng.

### 23.4. Tự đánh giá bài làm

Bài đạt khi mô tả được:

- Mục đích và data subject theo từng luồng, không dùng một purpose quá rộng.
- Asset, trust boundary, nơi có bản rõ và tất cả bản sao.
- Cả threat security và privacy, trong đó có tình huống vô ý.
- Nguyên nhân–hậu quả rõ ràng cho từng kịch bản.
- Control ưu tiên **loại/giảm dữ liệu trước**, rồi bảo vệ và quan sát.
- Residual risk và bằng chứng test với owner/version.
- Retention, xóa và restore theo policy, không đoán một mốc chung cho mọi dữ liệu.

## 24. Những sai lầm thường gặp

| Sai lầm | Vấn đề | Cách cải thiện |
|---|---|---|
| “Threat modeling = vẽ sơ đồ mạng.” | Không biết trường dữ liệu và purpose | DFD kèm field, actor, recipient, lifecycle |
| “Chỉ cần liệt kê hacker bên ngoài.” | Bỏ qua lỗi cấu hình, default, người có quyền và vendor | Abuse/misuse/failure cases |
| “Có TLS/TDE là privacy by design.” | Dữ liệu vẫn có thể thu/chia sẻ thừa | Data minimization và object/field authorization |
| “Đã có nhãn RESTRICTED là đủ.” | Badge không thực thi quyền và retention | Mapping label→controls, test thực tế |
| “Log không phải data asset.” | Raw payload bị sao chép vào nhiều hệ | Inventory, log allowlist, retention |
| “Pseudonym là anonymous.” | Vẫn có mapping và quasi-identifiers | Đánh giá linkability và re-identification |
| “Hash email là xóa danh tính.” | Hash không khóa có thể bị đối chiếu | Scope, key management, giảm field |
| “Những người cùng công ty có cùng trust level.” | Over-access nội bộ | Boundary theo role/service/purpose |
| “API có scope là đủ.” | Caller đọc đơn của người khác | Object/tenant/field checks |
| “SELECT * giảm chi phí phát triển.” | Field mới tự lan tới bên nhận | Explicit projection/DTO |
| “Consent default true nghĩa là user đã chọn.” | Ngữ nghĩa/provenance sai | Tri-state, nguồn lựa chọn, default review |
| “Đã sửa code thì log cũ tự hết.” | Collector/archive/backup vẫn giữ | Historical remediation và lifecycle |
| “Bản backup mã hóa có thể giữ mãi.” | Tăng bản sao và khả năng phục hồi dữ liệu đã hết hạn | Retention, restore/delete policy |
| “Test có mật khẩu nên dùng production dump.” | Môi trường test có quyền rộng hơn | Synthetic data và ngoại lệ được review |
| “Cần ít log nên tắt hết audit.” | Mất khả năng phát hiện và điều tra | Event audit tối thiểu, integrity/retention |
| “Threat model hoàn tất một lần.” | Schema, SDK, bên nhận và purpose thay đổi | Review triggers và version |
| “Có risk score số là chính xác.” | Dựa trên dữ liệu/giả định chưa có | Định tính có lý do, theo dõi UNKNOWN |
| “Accepted risk nghĩa là không cần làm gì.” | Ngoại lệ không owner/thời hạn | Biện pháp bù, người phê duyệt, review |
| “Đã xóa mapping là xóa mọi dữ liệu.” | Dataset, log, export/backup còn khả năng liên kết | Data map và xóa theo từng asset |
| “Dừng API là thu hồi dữ liệu ở vendor.” | Recipient giữ cache/export/backup | Offboarding, permitted use, retention |
| “Dashboard chỉ hiện số liệu nên API không lộ raw.” | Client/CSV có thể nhận dữ liệu đầy đủ | Server aggregation và export control |
| “Chỉ đánh giá tiền phạt pháp lý.” | Bỏ qua tác hại đối với cá nhân | Impact theo privacy, CIA, nghiệp vụ/nghĩa vụ |

## 25. Checklist threat modeling cho dữ liệu

- [ ] Đã xác định chức năng, phạm vi, release/schema/policy version và owner.
- [ ] Có purpose statement cụ thể cho **thu thập, xử lý, chia sẻ và lưu trữ** liên quan.
- [ ] Có data inventory theo field/dataset, nguồn, data categories và classification status.
- [ ] Có DFD với API, DB, queue/DLQ, log/trace, cache, warehouse, export, vendor, backup và staging.
- [ ] Đánh dấu trust boundaries theo tenant, role, service, môi trường và tổ chức.
- [ ] Liệt kê người liên quan, legitimate users, service accounts, đối tác, admin và các bên có thể gây hại.
- [ ] Đã xem confidentiality, integrity, availability và các tác hại privacy như linkability, detectability, unawareness và purpose creep.
- [ ] Đã mô tả threat bằng asset, actor/process, weakness, đường thực hiện, tác động và giả định.
- [ ] Đã xem cả hành vi cố ý, lỗi cấu hình, default sai và đường debug/error/retry.
- [ ] Đã hỏi **có thể không thu, hoãn thu, tổng hợp hoặc loại dòng chia sẻ** trước khi chọn control khác.
- [ ] Phân quyền có object, field, tenant, purpose và recipient checks ở server.
- [ ] Không tin nhãn/purpose/tenant tự khai từ client nếu chưa xác thực.
- [ ] API/event/export có allowlist field và row scope; không serialize nguyên entity.
- [ ] Có review khả năng liên kết dữ liệu từ pseudonym, ID gián tiếp và thuộc tính hiếm.
- [ ] Log/SDK/APM/SQL/DLQ không chứa raw payload hay secret ngoài mục đích.
- [ ] Backup, archive, cache, test và bên thứ ba có retention/deletion/restore path.
- [ ] Có review dữ liệu đã chia sẻ, onward sharing, offboarding và quyền đã cấp.
- [ ] Risk register có impact, likelihood có căn cứ, residual risk, owner và quyết định.
- [ ] Các tình huống `UNKNOWN`/`NEEDS_REVIEW` được ghi rõ, không tự suy đạt.
- [ ] Có test case với dữ liệu synthetic, negative access tests và verification ở các hop.
- [ ] Không dùng log chứa dữ liệu thật làm bằng chứng review nếu không có cơ sở/quyền phù hợp.
- [ ] Có trigger đánh giá lại khi thêm field, recipient, SDK, purpose, schema, key hoặc retention.
- [ ] Đã tách **APPROVED**, **IMPLEMENTED** và **VERIFIED** bằng bằng chứng thực tế.
- [ ] Những nghĩa vụ xử lý dữ liệu theo quy định áp dụng đã được chuyển cho đầu mối có thẩm quyền thẩm định.

**Ghi nhớ:** **Threat modeling cho dữ liệu là mô hình hóa những cách dữ liệu có thể gây hại hoặc bị dùng ngoài mục đích trong toàn bộ vòng đời**, không chỉ tìm lỗi bảo mật ở API. Bắt đầu từ **purpose, asset, data flow và trust boundaries**, xem đồng thời **CIA, khả năng liên kết/nhận diện và các tác hại quyền riêng tư**, rồi **loại dữ liệu không cần, giảm truy cập/chia sẻ/thời gian tồn tại** trước khi tăng lớp bảo vệ. Kết quả phải là **risk register có owner, quyết định và bằng chứng kiểm thử**, bao phủ cả log, backup, export, đối tác, dữ liệu kiểm thử, retention và xóa.
