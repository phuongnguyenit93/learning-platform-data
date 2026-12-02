# Loại field không dùng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **loại field không dùng** là một biện pháp **data minimization ngay tại điểm thu thập**, thay vì chỉ che dữ liệu sau khi đã lấy về.
- Xác định field nào **không cần cho mục đích xử lý đã phê duyệt**, phân biệt với field **ít được đọc, ít được dùng trong giao diện nhưng vẫn cần cho nghiệp vụ, bảo mật, đối soát hoặc nghĩa vụ lưu giữ hợp lệ**.
- Xây dựng **field-purpose inventory** và bản đồ luồng dữ liệu từ form, API, ứng dụng, database tới event, log, analytics, backup, môi trường thử nghiệm và bên xử lý.
- Thiết kế hợp đồng đầu vào theo **allowlist**, kiểm tra schema và quản lý field bắt buộc/tùy chọn, không nhận và lưu thêm dữ liệu chỉ vì client gửi lên.
- Thực hiện thay đổi **ngừng thu thập → ngừng truyền → xử lý dữ liệu đã có → loại schema** theo thứ tự an toàn, có tính đến khách hàng cũ, backward compatibility và rủi ro gián đoạn.
- Áp dụng phân loại, masking/redaction, retention và xóa vào field còn cần, đồng thời loại bỏ các bản sao và dẫn xuất không còn mục đích.
- Xây dựng kiểm thử tự động, chỉ số theo dõi và quy trình phê duyệt khi loại field khỏi hệ thống có dữ liệu thực.

Bài thuộc chương **Data minimization thu thập** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun tập trung vào kiểm kê, phân loại, xác định mục đích sử dụng và phạm vi chia sẻ, áp dụng masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời. Loại field không dùng là bước **giảm dữ liệu ngay từ nguồn** để các lớp bảo vệ phía sau không phải gánh thông tin không cần thiết.

## 1. “Loại field không dùng” nghĩa là gì?

**Field** là một đơn vị dữ liệu được hệ thống thu thập hoặc lưu trữ: thuộc tính trong form, trường JSON của request/response, cột trong bảng, property của event, trường log, metadata của file hoặc một phần thông tin trích xuất từ tài liệu.

**Loại field không dùng** là xác định và chấm dứt việc **thu thập, gửi, lưu hoặc tiếp tục sử dụng** một field không còn cần thiết hoặc không phù hợp với **mục đích đã xác định**, rồi xử lý giá trị lịch sử của field đó theo chính sách và nghĩa vụ áp dụng.

Ví dụ, form tạo tài khoản chỉ cần một phương thức định danh và xác thực phù hợp với dịch vụ, nhưng giao diện hiện yêu cầu thêm ngày sinh, số giấy tờ và địa chỉ nhà “để dùng về sau”. Nếu các field bổ sung không phục vụ mục đích đăng ký hoặc điều kiện hợp lệ nào được đánh giá, giải pháp đúng thường là **không hỏi và không thu các field đó**.

Điều này khác với:

- **Ẩn field trên giao diện:** frontend không hiển thị nhưng API vẫn nhận, log vẫn ghi hoặc database vẫn lưu.
- **Để field nullable:** schema vẫn chứa field và dữ liệu cũ còn tồn tại; client có thể tiếp tục gửi.
- **Masking:** che khi hiển thị nhưng bản gốc đã được thu thập và còn ở hệ thống.
- **Mã hóa:** bảo vệ dữ liệu đã thu thập khi lưu/truyền, không giải thích vì sao cần thu.
- **Xóa riêng cột database:** có thể làm mất dữ liệu còn nghĩa vụ giữ, phá vỡ consumer hoặc bỏ sót log/backup.
- **Tắt một báo cáo:** dữ liệu vẫn có thể được gửi tới các kho khác.

> Nguyên tắc: **Nếu mục đích có thể hoàn thành mà không có một field, hãy ưu tiên không thu thập field đó.** Nếu field đã được thu trước đây, cần quản lý cả đường loại bỏ giá trị lịch sử và những bản sao liên quan.

### Một tình huống đơn giản

Giả sử cổng hỗ trợ khách hàng yêu cầu ba thông tin khi gửi câu hỏi: `email` để nhận phản hồi, `message` để mô tả vấn đề và `identity_number` vì form được sao chép từ luồng xác minh danh tính.

Đối với câu hỏi chung, `identity_number` thường không cần. Việc chuyển field sang “không bắt buộc” vẫn có thể khiến người dùng gửi số định danh; backend vẫn nhận, log hoặc bản export vẫn có dữ liệu. Cách giảm thu thập đúng hơn là **bỏ trường đó khỏi luồng hỗ trợ chung và chặn/lọc ở API**, đồng thời thiết kế **một quy trình xác minh riêng** nếu thật sự có những thao tác cần định danh sâu hơn.

Đây là ví dụ thiết kế, không khẳng định mọi cổng hỗ trợ đều phải dùng email hoặc mọi trường định danh đều không được phép. Phạm vi hợp lệ phụ thuộc dịch vụ, mục đích, quy định và đánh giá của tổ chức.

## 2. Tại sao giảm field là kiểm soát bảo mật và quyền riêng tư?

Mỗi field được thu thập có thể tạo thêm:

1. **Rủi ro tiết lộ:** càng nhiều dữ liệu gốc và bản sao, càng nhiều thông tin có thể bị lộ khi API, log, email, nhân viên hoặc vendor bị truy cập sai.
2. **Rủi ro dùng sai mục đích:** dữ liệu có sẵn dễ bị tái dùng cho analytics, marketing, AI hoặc profiling ngoài nhu cầu ban đầu.
3. **Chi phí quản trị:** phải phân loại, phân quyền, mã hóa, sao lưu, giữ, xử lý yêu cầu chủ thể và xóa field ở nhiều hệ thống.
4. **Sai lệch dữ liệu:** một thuộc tính không cần thiết có thể lỗi thời, nhập sai hoặc khiến hệ thống ghép nhầm người.
5. **Tăng bề mặt tấn công:** trường text tùy ý có thể bị đưa vào log, prompt, truy vấn hoặc hệ thống bên thứ ba.
6. **Rủi ro vận hành:** schema phình to, ETL khó bảo trì, test và migration khó hơn.
7. **Phát sinh trách nhiệm:** phải xác minh điều kiện xử lý và nghĩa vụ áp dụng cho loại dữ liệu đã được thu, kể cả khi chức năng không sử dụng.

Tối thiểu hóa không đồng nghĩa “càng ít byte càng tốt”. Xóa field chứa khóa giao dịch, trạng thái đối soát hoặc bằng chứng cần thiết có thể làm sai nghiệp vụ. Mục tiêu là **đủ dữ liệu cho mục đích hợp lệ, không dư dữ liệu**.

### Phân biệt ba tiêu chí

| Tiêu chí | Câu hỏi | Điều không được suy ra |
| --- | --- | --- |
| **Không dùng trong code** | Có đoạn chương trình nào đọc field không? | Không được đọc không đồng nghĩa hết nghĩa vụ hoặc không còn hệ ngoài sử dụng |
| **Không cần cho mục đích** | Nếu bỏ field, hoạt động được duyệt còn thực hiện đúng không? | Không phải mọi nhu cầu “có thể hữu ích” đều là mục đích đủ rõ |
| **Có thể ngừng lưu hoặc xóa** | Nghĩa vụ, retention, integrity và dữ liệu lịch sử cho phép làm gì? | Ngừng thu thập mới không tự cho phép xóa mọi bản cũ |

Phải xét **cả ba** trước khi quyết định loại field hoàn toàn.

## 3. Field nào có thể coi là “không dùng”?

Không có quy tắc máy móc “không có lượt đọc trong 30 ngày thì xóa”. Dùng mô hình phân loại quyết định:

| Trạng thái field | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Không có mục đích hợp lệ được xác định** | Form nhận field theo thói quen, không có owner giải thích nhu cầu | Đề xuất **ngừng thu thập**; rà soát dữ liệu đã có |
| **Không cần cho activity hiện tại** | Field dùng cho bước khác nhưng bị gửi trong mọi request | Tách activity, form hoặc API; chỉ thu khi đi vào bước cần |
| **Trùng lặp** | Hai trường chứa cùng một thông tin nhưng chỉ một nguồn được dùng | Chọn nguồn chân lý, đánh giá consumer trước khi bỏ |
| **Có thể suy ra an toàn từ dữ liệu ít nhạy cảm hơn** | Chỉ cần `is_verified` thay cho toàn bộ ảnh giấy tờ | Ưu tiên kết quả tối thiểu nếu đáp ứng yêu cầu chất lượng |
| **Không còn chức năng sử dụng** | Tính năng đã ngừng, job cũ đã xóa, không còn processor hợp lệ | Đánh giá retirement theo lineage và retention |
| **Chỉ phục vụ debug hoặc thử nghiệm** | Thu raw body hay device metadata chỉ vì tiện điều tra | Thay bằng telemetry tối thiểu và synthetic test |
| **Vẫn cần vì nghĩa vụ/đối soát** | Field không xuất hiện trên UI nhưng cần xác minh giao dịch lịch sử | Không xóa tùy tiện; giới hạn xử lý và lưu theo policy |
| **Chưa chứng minh được** | Không rõ owner, consumer, lý do pháp lý hoặc khả năng rebuild | `REVIEW_REQUIRED`, không tự xóa hoặc mở chia sẻ |

**“Không dùng” phải được chứng minh trong phạm vi mục đích, luồng xử lý và thời điểm cụ thể.** Nếu thiếu bằng chứng, giao việc kiểm kê và đánh giá cho owner; không biến câu trả lời “không biết” thành quyết định xóa hàng loạt.

### Câu hỏi phản biện trước khi giữ field

- Nếu bỏ field này hôm nay, bước nghiệp vụ nào không còn chạy đúng?
- Bước đó cần **giá trị nguyên vẹn** hay chỉ cần trạng thái, mã tham chiếu, phần đã che hoặc số tổng hợp?
- Có cần thu ở **thời điểm này**, hay chỉ ở bước sau khi người dùng thực hiện thao tác nhất định?
- Tài sản nào là **source of truth**? Có đang giữ bản trùng không?
- Loại dữ liệu và nhãn bảo vệ của field là gì? Nó có thể liên kết/tái định danh cá nhân không?
- Quy định, nghĩa vụ hoặc chính sách nào yêu cầu xử lý/lưu field đó? Có tài liệu đánh giá liên quan không?
- Nếu field bỏ khỏi form, nơi nào vẫn có thể thu qua API, SDK, analytics hoặc log?
- Dữ liệu cũ cần xóa, hạn chế hay tiếp tục lưu đúng nghĩa vụ nào?
- Có rủi ro gian lận hoặc sai giao dịch nếu bỏ khóa liên kết, mã xác nhận hay timestamp không?

## 4. Tạo field-purpose inventory trước khi xóa

Bản đồ tối thiểu cho từng field nên nối **đối tượng sử dụng – mục đích – nơi thu – nơi nhận – vòng đời**. Không cần đưa giá trị dữ liệu thật vào bảng quản trị.

| Metadata | Ý nghĩa | Ví dụ giả lập |
| --- | --- | --- |
| `field_id` | ID field ổn định | `CUSTOMER.DOB` |
| `field_name` | Tên/schema path | `date_of_birth` |
| `asset_id` | Tài sản/bảng/form sở hữu | `ACCOUNT-SIGNUP` |
| `processing_activity_id` | Hoạt động sử dụng | `ACT-ACCOUNT-REGISTER` |
| `purpose_statement` | Mục đích cụ thể | `create_login_account` |
| `necessity_rationale` | Vì sao cần field và cần độ chi tiết đó | `NO_JUSTIFICATION` |
| `required_at_stage` | Bước nào cần field | `not_required_at_signup` |
| `business_owner` | Người xác nhận nhu cầu | `identity-product-owner` |
| `data_owner` | Người xác nhận nguồn, nhãn và lineage | `customer-data-steward` |
| `classification` | Nhãn/loại dữ liệu | `CONFIDENTIAL` theo policy ví dụ |
| `sources` | Form, SDK, API, batch ingest | `signup-form-v2` |
| `consumers` | API, service, report, vendor | `legacy-profile-export` |
| `transformations` | Mask, join, OCR, ETL, derived outputs | `legacy_customer_view` |
| `retention_policy_ref` | Chính sách lưu liên quan | `ACCOUNT-RETENTION` |
| `decision` | Keep, Remove, Stage-specific, Review | `REVIEW_REQUIRED` |
| `evidence_ref` | Bằng chứng đánh giá/phê duyệt | `FIELD-REVIEW-EXAMPLE` |

### Ví dụ ma trận field-purpose

Một sản phẩm bán hàng có các hoạt động **tạo tài khoản**, **giao hàng**, **hỗ trợ**, **xác minh đặc biệt** và **báo cáo số liệu**. Đây là ví dụ, không phải khẳng định một field luôn cần cho mọi doanh nghiệp.

| Field | Tạo tài khoản | Giao hàng | Hỗ trợ chung | Xác minh đặc biệt | Báo cáo tổng hợp |
| --- | --- | --- | --- | --- | --- |
| `email` | Có thể cần nếu là kênh đăng nhập/liên hệ đã chọn | Có thể dùng cho xác nhận | Có thể cần liên lạc | Chỉ khi cần cho workflow | Không cần raw email |
| `shipping_address` | Không cần tại bước tạo tài khoản cơ bản | Cần cho giao vật lý khi được cung cấp | Thường không cần cho câu hỏi chung | Tùy trường hợp | Không cần raw địa chỉ |
| `identity_document_image` | Không nên tự đòi trong signup thông thường | Không mặc định cần | Không cần với ticket thường | Có thể cần sau review riêng | Không cần |
| `verification_status` | Không cần thu từ người dùng | Có thể tham chiếu tùy quy trình | Chỉ khi hỗ trợ hành động liên quan | Đầu ra từ quy trình xác minh | Có thể chỉ cần tỷ lệ tổng hợp |
| `order_id` | Không cần cho signup | Cần tra đúng đơn | Có thể dùng liên kết ticket | Chỉ khi liên quan | Có thể dùng aggregate hoặc mã thay thế |
| `debug_request_body` | Không phải field nghiệp vụ cần thu | Không phải field nghiệp vụ cần thu | Không cần trong log mặc định | Không cần | Không cần |

Quyết định cuối phải xác định **trường hợp sử dụng, cơ sở/điều kiện xử lý và mức dữ liệu tối thiểu**. Một bảng có dấu “có thể cần” vẫn phải được reviewer kiểm tra, không tự trở thành approval.

## 5. Xác định field thừa bằng nhiều nguồn bằng chứng

Một báo cáo “unused fields” từ IDE, API analytics hoặc database statistics có thể giúp phát hiện ứng viên, nhưng **không đủ** để xóa an toàn.

### 5.1. Đọc hợp đồng và code path

Kiểm tra trong phạm vi hệ thống được giao:

- Form nào hiển thị hoặc bắt buộc nhập field?
- Request DTO, JSON Schema, protobuf, GraphQL hoặc CSV schema nào chấp nhận field?
- Validation có dựa vào field đó hoặc chỉ lưu trực tiếp vào entity?
- Business logic, rule, permission, fraud check hoặc đối soát có cần field?
- Consumer nào đọc event hoặc API response? Có phiên bản client cũ đang hoạt động?
- Batch/ETL, BI, export, notification, webhook có tham chiếu field không?
- Backup/restore hoặc migration cũ có phụ thuộc schema field không?

Static analysis có thể phát hiện tham chiếu trong repository nhưng **không thấy** các consumer ngoài tổ chức, truy vấn động, SQL trong BI, cấu hình nhà cung cấp hoặc workflow chạy theo kỳ.

### 5.2. Đối chiếu telemetry có kiểm soát

Có thể đo **số lần field xuất hiện trong schema/request hoặc được consumer truy cập** bằng metadata, không ghi raw giá trị. Tuy nhiên:

- Lượt đọc thấp không đồng nghĩa field không cần: báo cáo cuối kỳ, yêu cầu khiếu nại hoặc khôi phục sự cố có thể hiếm.
- Việc một field **được gửi thường xuyên** không chứng minh nó cần thiết: client có thể tự gửi theo form cũ.
- Log chi tiết “ai đọc giá trị gì” có thể tạo điểm thu thập dữ liệu cá nhân mới; ưu tiên event/field IDs và số đếm.
- Sampling chỉ hỗ trợ ước lượng; không được xem không quan sát được là không tồn tại.

### 5.3. Phỏng vấn owner và rà soát nghĩa vụ

Business owner xác nhận yêu cầu nghiệp vụ; data owner và security xác nhận schema, nguồn, quyền và rủi ro; privacy/legal đánh giá điều kiện xử lý, retention, yêu cầu của cá nhân liên quan khi phù hợp. Nếu field phục vụ nghĩa vụ lưu trữ, cần xác nhận **phạm vi và thời hạn**, không xem một lời ghi chú “để compliance” là căn cứ đầy đủ.

### 5.4. Đánh giá khả năng thay thế

Trước khi giữ một field nhạy cảm, hỏi:

- Có thể dùng **boolean/trạng thái đã xác minh** thay số giấy tờ?
- Có thể chuyển địa chỉ giao hàng sang **activity checkout**, không lưu trong tài khoản từ lúc đăng ký?
- Có thể dùng **tham chiếu hồ sơ** thay sao chép toàn bộ thông tin liên hệ vào event?
- Có thể cung cấp **số đếm/tổng hợp** cho BI thay nguyên hàng dữ liệu?
- Có thể dùng **dữ liệu giả** để tái hiện lỗi thay production request body?
- Có thể giảm độ chi tiết (ngày → tháng; vị trí chính xác → vùng) mà vẫn phục vụ purpose?

Thay thế phải được kiểm thử về **độ chính xác, quyền, chất lượng và rủi ro suy luận**. Một trường được tổng hợp hoặc mã giả không tự trở thành anonymous.

## 6. Data map: loại field ở mọi điểm thu thập và điểm xuất

Một field có thể bắt đầu ở form rồi xuất hiện ở API request, database, event, BI, log, backup và processor.

```mermaid
flowchart LR
  USER["Người dùng"] --> FORM["Form / mobile SDK"]
  FORM --> API["API intake"]
  API --> DB["Database nguồn"]
  API --> EVENT["Event / webhook"]
  API -. "Debug/trace" .-> LOG["Log / monitoring"]
  DB --> ETL["ETL / BI"]
  DB -. "Snapshot" .-> BACKUP["Backup"]
  DB --> SEARCH["Search / RAG index"]
  ETL --> REPORT["Dashboard / CSV"]
  EVENT --> VENDOR["Processor / đối tác"]
  DB --> TEST["Test/staging nếu được phép"]
  API --> GATE{"Field allowlist / purpose"}
  GATE --> POLICY["Policy + audit metadata"]
```

Trong triển khai thật, **field allowlist phải được đặt trên đường dữ liệu vào/ra**, không phải một nhánh quan sát độc lập như sơ đồ giản lược. Sơ đồ nhấn mạnh các nơi cần kiểm tra phạm vi thay đổi.

Để loại một field, cần tìm và quyết định:

1. **Điểm nhập:** UI, API, SDK, batch, import, webhook hoặc tích hợp cũ nào còn gửi?
2. **Biên lưu trữ:** service/entity/collection nào còn nhận và persist?
3. **Điểm trung gian:** message queue, dead-letter queue, retry payload, cache, index và file tạm nào còn giữ?
4. **Điểm xuất:** response, event, report, log, export, partner, email hoặc AI provider nào đang nhận?
5. **Lưu lịch sử:** bảng cũ, archive, backup, test snapshot, dữ liệu đã chuyển cho processor còn bản sao nào?
6. **Vòng đời:** retention và đường xóa của từng bản còn lại là gì?
7. **Đối soát:** sau thay đổi, kiểm chứng field không còn xuất ở mọi kênh mục tiêu hay chưa?

**Gỡ khỏi form không đồng nghĩa loại khỏi hệ thống.** API trực tiếp vẫn có thể nhận field; client cũ có thể gửi; job export có thể đọc cột lịch sử dù người dùng mới không còn cung cấp.

## 7. Nguyên tắc thiết kế: thu thập theo purpose, không theo entity

Một anti-pattern phổ biến là dùng một DTO `Customer` có 30 thuộc tính cho mọi hoạt động: đăng ký, giao hàng, hỗ trợ, thanh toán, BI. Điều này khiến API nào cũng có khả năng thu hoặc trả những field mà luồng đó không cần.

Cách thiết kế tốt hơn là **DTO/contract riêng theo activity**.

### Ví dụ payload chưa tối thiểu

```json
{
  "email": "example-user@example.test",
  "password": "EXAMPLE-ONLY-NOT-A-REAL-SECRET",
  "fullName": "Nguoi Dung Mau",
  "dateOfBirth": "1999-01-01",
  "identityNumber": "FAKE-ID-EXAMPLE",
  "shippingAddress": "Dia chi gia",
  "marketingPreference": true,
  "deviceFingerprint": "DEMO-FINGERPRINT"
}
```

Nếu mục đích chỉ là tạo một tài khoản truy cập dựa trên email/mật khẩu trong ví dụ, các field ngày sinh, ảnh/số giấy tờ, địa chỉ giao hàng và fingerprint **cần được giải trình riêng** thay vì mặc nhiên lưu. Trường tùy chọn như tên hiển thị cũng phải có mục đích xác định, không phải mặc định thu “cho tiện”.

### Ví dụ contract rút gọn

```json
{
  "email": "example-user@example.test",
  "password": "EXAMPLE-ONLY-NOT-A-REAL-SECRET"
}
```

Trong hệ thống thật, **mật khẩu không được lưu thô hoặc ghi vào log**; luồng đăng ký phải dùng cơ chế xử lý credential, xác thực và bảo vệ thích hợp. Đây chỉ là payload giả giúp so sánh field, không phải một mẫu API hoàn chỉnh về bảo mật tài khoản.

### Nếu một field chỉ cần ở bước sau

```text
Account registration
  -> chỉ thu dữ liệu cần tạo và duy trì đăng nhập
Checkout for physical delivery
  -> chỉ lúc này yêu cầu thông tin giao nhận cần thiết
Sensitive identity verification (nếu cần và được duyệt)
  -> tách activity, thông báo, quyền và retention riêng
Analytics/dashboard
  -> dùng bản tổng hợp theo mục đích, không mở rộng thu thập ngược lại
```

Tách activity không phải mẹo hình thức để tránh chính sách: mỗi bước vẫn phải đánh giá điều kiện xử lý, đối tượng nhận và việc giữ bản sao.

## 8. Cưỡng chế ở API: allowlist, validation và hành vi với field thừa

Không nên chỉ dựa vào việc frontend không gửi field. Client có thể là phiên bản cũ, script, đối tác hoặc người dùng cố ý gửi thuộc tính ngoài schema.

### JSON Schema minh họa

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "email": {
      "type": "string",
      "format": "email"
    },
    "password": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["email", "password"],
  "additionalProperties": false
}
```

`additionalProperties: false` có thể giúp **từ chối field ngoài hợp đồng** ở những lớp có áp dụng validator này. Lưu ý: thuộc tính `format: email` trong JSON Schema có thể chỉ là annotation nếu validator chưa bật cơ chế assert format; không được xem đó là xác nhận email đã được chứng minh thuộc người dùng. Quy tắc chất lượng mật khẩu, chống abuse, xác minh email và lưu credential là các kiểm soát riêng.

**Chọn reject hay ignore?**

| Chiến lược | Ưu điểm | Rủi ro và điều kiện |
| --- | --- | --- |
| **Reject unknown fields** | Hợp đồng rõ, phát hiện client cũ gửi thừa | Có thể phá vỡ client đang triển khai; cần migration và thông báo |
| **Ignore/drop unknown fields trước lưu** | Không lưu dữ liệu dư, giảm lỗi tương thích trong giai đoạn chuyển đổi | Client tưởng dữ liệu đã được nhận; cần telemetry metadata và lộ trình ngừng hỗ trợ |
| **Nhận mọi field qua map/entity** | Tăng linh hoạt tạm thời | Dễ mass assignment, lưu dữ liệu không cần, khó phân loại và quản lý |
| **Nhận rồi xóa định kỳ** | Có vẻ đơn giản khi không sửa client | Dữ liệu đã đi qua log, queue, vendor hoặc backup; không đạt tối thiểu hóa tại nguồn |

Trong giai đoạn tương thích, **drop trước khi persist và trước mọi điểm xuất** có thể là bước chuyển tiếp có ích; sau đó mới chuyển sang reject nếu hợp đồng cho phép. Phải bảo đảm drop thực sự xảy ra trước việc ghi log raw payload hoặc gửi dữ liệu cho processor.

### Ví dụ Java/Spring Boot theo DTO hẹp

```java
// Ví dụ minh họa ý tưởng phân tách request contract.
// Các kiểm soát authn, abuse prevention và secret storage cần triển khai riêng.
public record RegisterRequest(
    String email,
    String password
) {}

@PostMapping("/accounts")
public ResponseEntity<?> register(@RequestBody RegisterRequest request) {
    // Không ghi log request hoặc password.
    // Chỉ chuyển các trường hợp lệ tới workflow đăng ký.
    registrationService.register(request.email(), request.password());
    return ResponseEntity.accepted().build();
}
```

**Lưu ý:** dùng DTO không tự bảo đảm reject unknown JSON properties. Trong một số cấu hình Jackson/Spring Boot, unknown property có thể bị bỏ qua. Cần kiểm tra và cấu hình chính sách deserialization/validation tại boundary theo yêu cầu dự án, đặc biệt khi cần phản hồi lỗi rõ ràng. Không bind trực tiếp request vào entity có nhiều trường nội bộ rồi dùng field không kiểm soát.

Nếu dùng annotation validation, phải thực sự bật và kiểm thử integration với framework. Các ví dụ không đưa mật khẩu thật, không ghi raw request hay credential vào telemetry.

## 9. Cưỡng chế tại output: không chỉ bỏ input

Hệ thống vẫn có thể trả field dư cho client dù đã ngừng thu thập mới. Ví dụ một API profile trả toàn bộ entity chứa `identity_number` và `date_of_birth` từ dữ liệu lịch sử.

Cần phân biệt:

- **Input minimization:** chỉ chấp nhận field cần cho activity.
- **Storage minimization:** chỉ lưu field được phép, xử lý dữ liệu dư đã thu.
- **Output minimization:** chỉ gửi field cần cho bên nhận và hành động.
- **Event minimization:** chỉ đưa dữ liệu cần tới subscriber/processor.
- **Observability minimization:** không ghi raw request/response, token và PII dư vào log.
- **Derived-data minimization:** BI, search, RAG và summary chỉ mang thông tin cần và quyền tương ứng.

### Response mapping thay vì trả entity nguyên vẹn

```json
{
  "accountId": "ACC-EXAMPLE-001",
  "status": "ACTIVE"
}
```

Phản hồi minh họa chỉ có dữ liệu mà màn hình trạng thái yêu cầu. Việc `accountId` có thể liên kết cá nhân vẫn phải được bảo vệ theo quyền, tenant và mục đích; một payload ít trường không tự công khai.

### Field allowlist cho event

```yaml
event_contract:
  name: order-status-updated
  version: 2
  purpose: notify_order_status
  allowed_fields:
    - order_id
    - status
    - occurred_at
  removed_fields:
    - identity_document_image
    - full_customer_profile
    - raw_payment_details
  destinations:
    - approved_notification_consumer
```

Đây là metadata giả lập. Cần kiểm tra **schema thực trên broker/webhook**, kể cả message retry, dead-letter queue, outbox và subscriber cũ; một contract YAML không tự chặn field ngoài schema.

## 10. Quản lý backward compatibility khi loại field

Việc loại field khỏi API hay event có thể là thay đổi phá vỡ tương thích. Nếu xóa cột database ngay, hệ thống có thể lỗi vì một consumer ít dùng, báo cáo cuối kỳ hoặc client lâu chưa nâng cấp.

Một cách tiếp cận là **expand – migrate – contract** được điều chỉnh cho data minimization:

1. **Inventory và quyết định:** xác định owner, mục đích, người nhận, dữ liệu lịch sử và bằng chứng.
2. **Expand theo hướng giảm phụ thuộc:** cho phép consumer dùng contract mới; thêm logic thay thế nếu cần mà **không tăng thu thập nhạy cảm**.
3. **Ngừng yêu cầu field:** bỏ khỏi UX/form, tài liệu và SDK, không bắt nhập nữa.
4. **Ngừng chấp nhận/sử dụng:** server drop hoặc reject trước lưu và trước egress; có kế hoạch tương thích rõ.
5. **Ngừng phát field:** response, event, webhook và export theo version/đúng hợp đồng.
6. **Migrate consumer:** cập nhật ETL, BI, mobile app, batch, downstream và test.
7. **Xử lý lịch sử:** xóa/hạn chế/giữ theo policy và nghĩa vụ; cập nhật các dẫn xuất, log, cache và processor.
8. **Contract:** chỉ xóa cột/schema, chỉ mục, code cũ sau khi đối chiếu phụ thuộc và kế hoạch rollback an toàn.
9. **Quan sát:** đo field còn được gửi/đọc/ghi bởi metadata, xác minh không phát sinh bản sao mới.
10. **Đóng kiểm soát:** lưu quyết định, kết quả test và thời điểm field đã bị loại tại từng lớp.

### Sơ đồ lộ trình

```mermaid
flowchart TD
  A["Field candidate: nghi không còn cần"] --> B["Owner + purpose + nghĩa vụ + lineage"]
  B --> C{"Đủ cơ sở bỏ field?"}
  C -- "Không" --> R["REVIEW_REQUIRED / giữ kiểm soát hiện tại"]
  C -- "Có" --> D["Thiết kế contract mới + tương thích"]
  D --> E["Bỏ khỏi form, SDK và tài liệu"]
  E --> F["Drop/reject tại ingress trước persist, log, egress"]
  F --> G["Ngừng trả/đẩy field trong API, event, export"]
  G --> H["Migration các consumer và schema"]
  H --> I["Xử lý giá trị lịch sử và bản sao theo policy"]
  I --> J["Kiểm thử, đối soát, triển khai loại schema"]
  J --> K["Audit kết quả và giám sát tái xuất hiện"]
```

Điểm **ngừng thu thập mới** cần ưu tiên sớm khi đã có căn cứ, tránh tiếp tục lấy dữ liệu chỉ vì việc xóa database và migration chưa hoàn tất. Với field có nghĩa vụ tiếp tục lưu, có thể tách **ngừng thu thập mới** khỏi **chế độ lưu trữ lịch sử có kiểm soát**; không ép xóa trái nghĩa vụ.

## 11. Phụ thuộc ẩn: điều gì có thể hỏng khi bỏ field?

| Nơi phụ thuộc | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| **Business logic** | Rule phân luồng hoặc đối soát dùng field | Test workflow, tham vấn owner, thay logic có căn cứ |
| **Database constraint** | Unique index hoặc foreign key tham chiếu | Kiểm tra ràng buộc và phương án dữ liệu thay thế |
| **Authentication/authorization** | Field làm khóa liên kết người dùng hoặc tenant | Không xóa trước khi thiết kế quyền thay thế |
| **Fraud/risk checks** | Một tín hiệu ít được đọc nhưng được job định kỳ dùng | Đánh giá mức cần thiết và phương án giảm thu |
| **Billing/audit** | Field cần đối chiếu giao dịch hoặc trách nhiệm | Xác định mục đích, retention, mức chi tiết cần giữ |
| **BI/ETL** | SQL động, data warehouse, báo cáo quý | Owner sign-off, kiểm thử cuối kỳ, data lineage |
| **Export/API client** | Client cũ parse field hoặc webhook cần schema | Version/deprecation, kiểm thử hợp đồng và đối tác |
| **Search/AI** | Embedding, OCR, index được dựng từ field | Reindex, nguồn quyền, invalidation và đánh giá lại |
| **Data retention** | Trigger xóa dựa trên trạng thái hoặc timestamp | Giữ những thuộc tính cần cho vòng đời hợp lệ |
| **Disaster recovery** | Script restore hoặc migration cũ mong chờ cột | Kiểm tra restore và compatibility trước contract |

**Không đồng nhất “không có reader được ghi nhận” với “không còn phụ thuộc”.** Cần kết hợp code review, schema inventory, runtime evidence có kiểm soát, hỏi owner và bài kiểm thử rủi ro cao.

## 12. Field-purpose policy và bằng chứng quyết định

Một tài sản có thể có nhiều field; mỗi field cần **quyết định riêng hoặc nhóm theo mục đích**. Mẫu YAML sau dùng dữ liệu giả để biểu diễn trạng thái quản trị.

```yaml
review_id: FIELD-MINIMIZATION-EXAMPLE-014
asset_id: ACCOUNT-SIGNUP-REQUEST
activity_id: ACT-ACCOUNT-REGISTER
owner_role: account-product-owner
privacy_review_role: data-governance

fields:
  - field: email
    necessity_status: REQUIRED_FOR_APPROVED_WORKFLOW
    collection_stage: registration
    permitted_purpose_ref: ACCOUNT-LOGIN-CONTACT
    action: KEEP_WITH_CONTROLS

  - field: identity_document_image
    necessity_status: NO_REGISTER_PURPOSE_JUSTIFICATION
    current_ingress: registration-form-and-api
    classification: RESTRICTED
    proposed_action: STOP_COLLECTING_AND_REMOVE
    old_copies_review_required: true

  - field: shipping_address
    necessity_status: NOT_NEEDED_AT_REGISTRATION
    proposed_action: MOVE_TO_DELIVERY_WORKFLOW
    retention_review_required: true

  - field: device_fingerprint
    necessity_status: UNASSESSED
    proposed_action: REVIEW_REQUIRED
    evidence_ref: null

controls:
  strict_request_contract_ref: ACCOUNT-REGISTRATION-SCHEMA-V3
  ingress_unknown_field_policy: REJECT_AFTER_COMPATIBILITY_PHASE
  raw_request_logging: forbidden
  response_field_allowlist_ref: ACCOUNT-RESPONSE-V3
  downstream_inventory_required: true

lifecycle:
  historical_data_action: PER_FIELD_AND_PER_PURPOSE_REVIEW
  retention_policy_refs:
    - ACCOUNT-RETENTION-APPROVED
  processor_copy_review_required: true

decision:
  status: UNDER_REVIEW
  approver_role: privacy-authority
  evidence_ref: null
```

Đây là **mẫu học tập**, không phải câu lệnh triển khai vào sản phẩm DLP/IAM hoặc chứng cứ đã duyệt. Các giá trị `UNASSESSED`, `REVIEW_REQUIRED` và `UNDER_REVIEW` nghĩa là chưa được phép suy ra rằng loại field sẽ an toàn hoặc đã đáp ứng nghĩa vụ. Với một trường có rủi ro mới phát hiện, có thể hạn chế thu thập/chia sẻ theo chính sách trong khi review, nhưng quyết định xóa lịch sử cần đủ căn cứ.

## 13. Data minimization với dữ liệu phi cấu trúc

Không phải field nào cũng là một cột rõ ràng. Form có thể cho upload tự do, ticket chứa đoạn văn với số giấy tờ, PDF có metadata, ảnh có thông tin hoặc audio chứa số liên hệ.

### Ví dụ thu thập file để hỗ trợ kỹ thuật

Người dùng gửi screenshot để mô tả lỗi. Ảnh có thể chứa:

- Email, số điện thoại, tên người khác trong góc màn hình.
- Token hoặc API key trên bảng điều khiển.
- Thông tin giao dịch, địa chỉ, nội dung chat.
- Metadata ảnh hoặc tên file liên quan người dùng.

**Không thu thập file nguyên vẹn nếu có thể giải quyết yêu cầu bằng mã lỗi, timestamp và mô tả rút gọn.** Khi thật sự cần ảnh, nên hướng dẫn người dùng che thông tin không liên quan, triển khai kiểm tra/redaction trước khi chuyển cho đội rộng quyền hoặc vendor, và kiểm soát retention.

Một parser/OCR có thể trích xuất các trường mới từ tài liệu. Các field dẫn xuất đó cũng cần **purpose, nguồn, nhãn, người nhận và đường xóa**. Không được diễn giải “chúng tôi chỉ lưu OCR text” là đã không còn dữ liệu định danh.

### Trường tự do cần cẩn trọng

Một form có trường `notes` hoặc `description` không được giới hạn nội dung có thể nhận bất kỳ dữ liệu nhạy cảm nào. Loại field thừa trong schema có thể đi cùng việc **thiết kế prompt nhập liệu, giới hạn dữ liệu được gửi và kiểm soát nội dung tự do**; đây là biện pháp bổ trợ, không bảo đảm mọi người dùng đều nhập đúng.

## 14. Loại field khỏi log, trace và analytics

Một field được loại khỏi API form vẫn có thể đã đi vào các kênh thu thập phụ:

- Debug middleware tự ghi **request/response body**.
- Access log chứa query string có định danh.
- Exception/stack trace chèn giá trị field.
- Session replay hoặc analytics SDK tự thu DOM text.
- Event gửi toàn bộ đối tượng user/order.
- APM trace lưu thuộc tính tùy ý như email, token.
- Dead-letter queue giữ payload lỗi nhiều ngày.
- BI warehouse nhận bản đầy đủ “để phòng khi cần”.

### Kiểm soát ưu tiên

1. **Dùng allowlist telemetry**: correlation ID, mã lỗi, outcome, loại sự kiện, thời điểm và số đếm cần thiết.
2. **Loại raw field ngay tại nguồn** trước collector/processor; masking ở dashboard log không xóa bản đã gửi.
3. **Ngừng gửi field thừa qua SDK** hoặc client analytics; tránh copy DOM text không kiểm soát.
4. **Đánh giá log lịch sử** với field có rủi ro cao đã bị thu, xử lý theo retention, mục đích và nghĩa vụ.
5. **Kiểm thử đường lỗi**: timeout, retry, debug mode, exception, trace sampling và transaction thất bại.
6. **Kiểm soát quyền export log** và processor/subprocessor có truy cập.

### Ví dụ sự kiện telemetry tối thiểu

```json
{
  "event": "signup_validation_failed",
  "requestId": "REQ-EXAMPLE-104",
  "errorCode": "EMAIL_FORMAT_INVALID",
  "field": "email"
}
```

Event không cần chép **giá trị email** hoặc mật khẩu bị lỗi. Tuy nhiên, `requestId` hoặc hành vi liên kết chuỗi sự kiện có thể vẫn liên quan người dùng trong ngữ cảnh; cần giới hạn truy cập, mục đích và retention.

## 15. Loại field khỏi database: không chỉ DROP COLUMN

Sau khi ngừng thu thập và sử dụng field, có thể cần giảm dữ liệu cũ trong storage. Nhưng câu lệnh xóa cột không tự xử lý:

- Giá trị trong các bản **backup/snapshot**.
- Bảng lịch sử/audit hoặc change data capture.
- Cache, search index, OCR output, RAG chunk/embedding.
- Data lake, staging, BI warehouse, export CSV.
- Replica, file tạm, log, dead-letter queue.
- Bản đã chuyển sang vendor hoặc processor.
- Trường cùng thông tin dưới tên khác hoặc ở tập hợp dẫn xuất.

### Kế hoạch migration minh họa

| Pha | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| **Identify** | Xác nhận purpose, owner, phụ thuộc, retention và nhãn | Danh sách asset/consumer, quyết định |
| **Stop ingress** | Không nhận/lưu field mới, loại khỏi UI và SDK | Contract/integration tests, egress test |
| **Stop use/propagation** | Ngừng query, event, export, ETL và index | Data lineage và consumer sign-off |
| **Evaluate old values** | Phân biệt dữ liệu có thể xóa và dữ liệu còn nghĩa vụ hợp lệ | Retention decision per asset |
| **Purge/restrict** | Xóa hoặc hạn chế giá trị ở những kho áp dụng | Job result, kiểm chứng đọc lại, ngoại lệ |
| **Schema contract** | Xóa cột/index/property sau khi không còn phụ thuộc | Migration và rollback/restore test |
| **Reconcile** | Đối chiếu log, backup, processor, downstream | Báo cáo scope hoàn tất và pending |
| **Monitor** | Phát hiện reintroduction hoặc client cũ | Metrics và cảnh báo |

Một SQL migration minh họa (chỉ xem, **không chạy trên dữ liệu thật**):

```sql
-- Chỉ thực hiện sau khi đã phân tích phụ thuộc,
-- có approval, retention decision và kế hoạch phục hồi.
ALTER TABLE account_profile DROP COLUMN obsolete_field;
```

Lệnh này **không xóa các bản đã xuất, log hoặc backup**; cũng có thể phá vỡ consumer. Trong sản phẩm thật, cú pháp và hành vi migration phụ thuộc database. Không dùng mã minh họa như runbook production.

### Với field có nghĩa vụ tiếp tục lưu

Có thể ngừng thu thập field mới và chuyển giá trị lịch sử vào phạm vi hạn chế theo chính sách, không để API thông thường tiếp tục xem/xuất. Khi hết căn cứ lưu, xử lý xóa theo workflow tương ứng. Cách triển khai phải tránh sao chép thêm dữ liệu không cần và phải có bằng chứng ai được phép truy cập trong thời gian còn lưu.

## 16. Retention, xóa và những bản sao của field cũ

**Ngừng thu thập** và **xóa dữ liệu đã thu** là hai quyết định khác nhau có liên hệ. Dữ liệu lịch sử có thể cần được xử lý theo nhiều trường hợp:

| Trường hợp | Hướng quản trị |
| --- | --- |
| Field bị thu khi không có mục đích còn hiệu lực và không có nghĩa vụ giữ hợp lệ | Đánh giá/xử lý xóa hoặc giảm dữ liệu theo chính sách áp dụng |
| Field cần cho giao dịch đang mở | Có thể tiếp tục lưu/giới hạn trong thời gian mục đích còn hiệu lực |
| Field có nghĩa vụ lưu trữ xác định | Giữ đúng phạm vi, quyền và thời hạn được duyệt, không tái sử dụng tùy tiện |
| Field có bản dẫn xuất/tổng hợp | Đánh giá mức nhận dạng, mục đích độc lập, quyền và retention của output |
| Field nằm trong backup hoặc archive | Áp lịch retention và cơ chế restore/xóa theo chính sách; không hứa xóa tức thì nếu chưa kiểm chứng |
| Field đã chia sẻ processor | Yêu cầu thực hiện giới hạn/xóa/trả theo thỏa thuận và trách nhiệm áp dụng, ghi bằng chứng |

### Đồ thị loại dữ liệu qua lineage

```mermaid
flowchart TD
  A["Field được quyết định ngừng thu"] --> B["Ngừng form/API/SDK ingest"]
  B --> C["Tìm nguồn và bản sao theo field lineage"]
  C --> D["Database / archive / replica"]
  C --> E["Event / log / DLQ"]
  C --> F["BI / CSV / search / RAG"]
  C --> G["Backup / test / processor"]
  D --> H["Áp retention, xóa hoặc hạn chế hợp lệ"]
  E --> H
  F --> H
  G --> H
  H --> I["Xác minh từng đích và ngoại lệ"]
  I --> J["Ghi outcome / evidence / remaining obligations"]
```

**Đừng xóa khóa liên kết cần cho đối soát khi chưa thiết kế thay thế.** Ví dụ `transaction_id` có thể ít được hiển thị nhưng quan trọng để chống ghi trùng, truy lại nghiệp vụ và sửa sai. Chỉ bỏ field vì độ nhạy cảm cao mà không xét integrity có thể gây hậu quả mới. Mục tiêu là giảm dữ liệu dư, không phá vỡ dữ liệu **đủ dùng** cho hoạt động hợp lệ.

### Restore từ backup

Backup cũ có thể chứa field đã bị loại khỏi schema hiện tại. Sau restore, phải kiểm tra **schema migration, cấm tái thu thập, trạng thái xóa/hạn chế và downstream policy** trước khi mở lại API. Không để việc phục hồi vô tình xuất lại field từng bị xóa theo quyết định có hiệu lực.

## 17. Field thừa trong AI, OCR và RAG

Các hệ thống AI có thể khuếch đại rủi ro do xử lý dữ liệu không cần:

- **Prompt construction:** đưa toàn bộ đối tượng khách hàng vào prompt dù câu hỏi chỉ cần trạng thái.
- **OCR:** trích xuất mọi trường trên giấy tờ khi nghiệp vụ chỉ cần xác minh một thuộc tính.
- **Chunking/indexing:** lập chỉ mục tài liệu chứa field đã ngừng sử dụng.
- **Embedding:** tạo dẫn xuất từ nguồn nhạy cảm; không tự coi vector là anonymous.
- **Model output:** bản tóm tắt tái hiện field không cần hoặc suy luận thêm thông tin.
- **Training/evaluation:** tái sử dụng dữ liệu đã thu cho mục đích khác mà không đánh giá riêng.
- **Monitoring:** ghi prompt/response raw vào log bên ngoài mà không kiểm soát.

### Trường hợp sử dụng: trợ lý trạng thái hồ sơ

Nếu người dùng được phân quyền hỏi “ticket này đã được xác minh chưa?”, hệ thống có thể lấy `verification_status` từ nguồn có thẩm quyền. Không cần gửi file giấy tờ, OCR text và toàn bộ lịch sử hồ sơ cho model.

Luồng gợi ý:

1. Xác thực và kiểm tra quan hệ người hỏi với ticket, tenant và purpose.
2. Truy vấn **trường trạng thái tối thiểu** từ nguồn đúng.
3. Chỉ gửi dữ liệu cần thiết tới công cụ/processor đã được duyệt, hoặc trả trực tiếp không cần model.
4. Không ghi raw input/output ngoài chính sách.
5. Gắn nguồn, version, ACL và retention cho bản dẫn xuất/cache nếu có.
6. Khi nguồn sửa hoặc xóa, cập nhật dữ liệu dẫn xuất và cache theo lineage.

Một cache trả lời chung theo câu hỏi mà bỏ qua người dùng/tenant có thể tiết lộ dữ liệu dù API nguồn đã loại field. Cần kiểm tra **điểm xuất RAG và cache** độc lập.

## 18. Phân vai và phê duyệt việc bỏ field

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/process owner** | Xác định mục đích, chứng minh field cần hay không, chấp thuận thay đổi nghiệp vụ |
| **Data owner/steward** | Ghi inventory, source of truth, phân loại, lineage và dữ liệu lịch sử |
| **Engineering/API owner** | Sửa form/DTO/validation, migration, API/event contract và kiểm thử |
| **Security** | Rà quyền, egress, log, secret, kiểm thử bypass hoặc mass assignment |
| **Privacy/Legal khi liên quan** | Đánh giá purpose, điều kiện xử lý, retention và nghĩa vụ đối với dữ liệu cá nhân |
| **SRE/operations** | Kiểm soát backup/restore, rollout, monitoring và tình trạng dữ liệu cũ |
| **Processor/vendor owner** | Xác minh dữ liệu chia sẻ, hợp đồng, subprocessor, việc ngừng truyền và xử lý bản cũ |
| **Người phê duyệt được ủy quyền** | Xác nhận quyết định và điều kiện theo thẩm quyền tổ chức |

Người phát triển có thể chỉ ra field không còn tham chiếu trong code, nhưng không nên **tự quyết định xóa hàng loạt dữ liệu có nghĩa vụ lưu hoặc phá vỡ đối soát**. Ngược lại, không nên giữ một field nhạy cảm vô hạn chỉ vì “có thể có báo cáo cần” mà không nêu owner, mục đích và thời hạn.

### Một quyết định review cần ghi

- `field_id`, `asset_id`, nguồn, version và phạm vi dữ liệu bị ảnh hưởng.
- Mục đích cũ/mới hoặc lý do không còn cần.
- Owner và người tham vấn, người duyệt theo policy.
- Nhãn dữ liệu, đối tượng liên quan, phân tích rủi ro khi bỏ.
- Consumer/downstream, điểm nhập và điểm xuất được kiểm tra.
- Kế hoạch ngừng thu thập, rollout, migration và rollback.
- Retention và cách xử lý bản lịch sử/backup/processor.
- Test, bằng chứng kiểm tra và những ngoại lệ còn mở.

## 19. Kiểm thử tự động để field không quay trở lại

### Ma trận kiểm thử

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Form đăng ký mới không có `identity_number` | Không yêu cầu, không hiển thị hoặc gợi ý cung cấp field đó cho signup |
| Client mới gửi contract đúng | Activity hoạt động với trường tối thiểu |
| Client cố gửi field đã bỏ | API reject hoặc drop **trước lưu/log/egress** theo giai đoạn chính sách |
| Frontend đã bỏ nhưng API vẫn nhận raw field qua direct call | Integration test phát hiện nếu còn đường persist |
| Request sai validation gây exception | Log không chứa password, số định danh hoặc request body thừa |
| Response trả toàn bộ entity | Contract test phát hiện field dư ngoài output allowlist |
| Event/webhook vẫn có `identity_document_image` | Producer schema test từ chối payload hoặc loại field |
| Client cũ chờ field đã deprecated | Test compatibility phản ánh hành vi đã công bố, không có data loss âm thầm ngoài thiết kế |
| BI dashboard chỉ cần số lượng | ETL chỉ cung cấp aggregate, không có raw identity fields |
| Job OCR gửi cả file khi chỉ cần một vùng được duyệt | Kiểm thử field/page minimization và egress review |
| RAG prompt có profile raw dù câu hỏi chỉ cần status | Prompt inspection bằng dữ liệu giả phát hiện và chặn |
| Search index/cache còn field cũ | Reindex/invalidate và test tìm kiếm không trả field nữa |
| Staging sao chép production chứa field đã bỏ | Không triển khai trái policy; ưu tiên synthetic dataset |
| Backup restore cột cũ vào schema mới | Runbook migration/reconciliation chặn tái xuất field |
| Processor tiếp tục nhận field qua webhook cũ | Destination contract test và vendor review phát hiện |
| Một field thuộc nghĩa vụ lưu hợp lệ bị đề nghị xóa ngay | Review chặn xóa sai; giới hạn xử lý thay vì giữ rộng quyền |
| Field bị gắn nhãn thấp vì không còn dùng | Không tự hạ nhãn; nhãn/vòng đời được đánh giá riêng |
| Bộ phận phát triển thêm field tương tự với tên mới | Schema diff + field-purpose review phát hiện reintroduction |

### Kiểm thử JavaScript giả lập cho allowlist

```javascript
// Mã minh họa kiểm tra DTO/payload, không dùng dữ liệu thật.
const allowed = new Set(["email", "password"]);

function filterRegistrationPayload(input) {
  const output = {};
  for (const key of Object.keys(input)) {
    if (allowed.has(key)) output[key] = input[key];
  }
  return output;
}

const sample = {
  email: "example-user@example.test",
  password: "FAKE-ONLY",
  identityNumber: "FAKE-ID-NOT-REAL",
  debugPayload: "FAKE-DATA"
};

const filtered = filterRegistrationPayload(sample);
console.assert(Object.keys(filtered).length === 2);
console.assert(!("identityNumber" in filtered));
console.assert(!("debugPayload" in filtered));

// Production còn phải validate kiểu, nguồn và authn/authz,
// không log password và tránh mass assignment ở ORM.
```

Hàm chỉ thể hiện nguyên tắc **chọn field theo allowlist trước khi lưu**. Nó không tự kiểm tra tính hợp lệ của dữ liệu, quyền người dùng, sự chấp thuận của chủ thể, độ mạnh mật khẩu hoặc nơi secret được xử lý. Khi có field lồng sâu, phải thiết kế allowlist **cả nested object và array**; lọc chỉ tầng ngoài không ngăn dữ liệu thừa bên trong một object được cho phép.

### Contract test cho nested payload

```json
{
  "contact": {
    "email": "example@example.test",
    "identityNumber": "FAKE-ID-EXAMPLE"
  },
  "purpose": "account_registration"
}
```

Nếu chỉ cho phép `contact.email` mà code tự nhận nguyên object `contact`, field `identityNumber` vẫn có thể lọt vào. Backend cần mapping explicit hoặc schema validation phù hợp cho nested properties. Field `purpose` do client khai không được tự tin cậy; server phải gắn request vào **workflow đã được phê duyệt**.

## 20. Đo hiệu quả data minimization

Các chỉ số cần phản ánh **giảm dữ liệu thật sự** và **không gây hại chức năng**:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Số field không có purpose/owner còn trong form/API | Mức nợ quản trị | Cần phân biệt chưa đánh giá với field thật sự dư |
| Tỷ lệ request dùng contract tối thiểu | Mức áp dụng client mới | Đếm metadata, không lưu raw payload |
| Số field bị loại khỏi ingestion và egress | Hiệu quả giới hạn dữ liệu | Không chỉ tính field bị ẩn trên UI |
| Tỷ lệ API/event có field allowlist và contract tests | Độ phủ kiểm soát | Cần kiểm tra nested field, version và đường lỗi |
| Số bản sao chứa field đã deprecated | Độ phủ vòng đời | Include BI, log, backup, test, processor |
| Tỷ lệ field có retention decision | Khả năng xử lý dữ liệu lịch sử | Không mặc định xóa toàn bộ |
| Số lần field cũ xuất hiện trở lại | Schema/policy drift | Theo dõi SDK, webhook, analytics và BI |
| Số lỗi nghiệp vụ sau migration | Mức an toàn của việc loại bỏ | Đánh giá cả false removal và backward compatibility |
| Số lần dữ liệu dư lọt log/AI/processor | Rủi ro egress còn lại | Cần phản ứng, không chỉ ghi thống kê |
| Thời gian đóng field-removal review | Vận hành governance | Review nhanh nhưng thiếu bằng chứng không phải thành công |

Không chỉ đo dung lượng database giảm. Một thay đổi xóa cột 1 MB nhưng vẫn gửi ảnh định danh sang processor có thể chưa giải quyết vấn đề. Ngược lại, bỏ một field có kích thước nhỏ nhưng cho phép liên kết danh tính nhiều nguồn có thể giảm rủi ro đáng kể.

## 21. Sai lầm thường gặp

1. **Giữ mọi field “để sau này phân tích”:** không có mục đích cụ thể và tăng rủi ro tái sử dụng.
2. **Đánh đồng không được code đọc với có thể xóa:** bỏ qua nghĩa vụ, consumer ngoài, job ít chạy hoặc dữ liệu nguồn cần đối soát.
3. **Bỏ field trên frontend là đủ:** API, SDK cũ, CLI hoặc import vẫn nhận/lưu.
4. **Chuyển required thành optional rồi gọi đó là minimization:** dữ liệu vẫn có thể được thu và sao chép.
5. **Lưu raw request rồi lọc trước database:** log, queue và monitoring đã nhận dữ liệu dư.
6. **Trả entity nguyên vẹn:** output chứa những field ngoài mục đích dù UI ẩn.
7. **Dùng chung DTO cho mọi activity:** dễ mass assignment hoặc rò rỉ trường giữa signup, support, billing.
8. **Drop column ngay:** consumer, report cuối kỳ, constraint hoặc restore có thể lỗi.
9. **Chỉ xóa database nguồn:** không xử lý data warehouse, cache, search index, OCR, RAG, backup, test và processor.
10. **Xóa quá sớm một field dùng cho integrity:** mất khóa liên kết hoặc chứng cứ đối soát hợp lệ.
11. **Không quản lý contract version và client cũ:** thay đổi phá vỡ hoạt động mà không có kế hoạch.
12. **Không phân loại field đã deprecated:** dữ liệu lịch sử vẫn có nhãn/rủi ro; deprecated không có nghĩa public.
13. **Coi mã hóa là thay thế việc giảm thu thập:** người nhận được giải mã vẫn có thông tin không cần.
14. **Coi token/embedding/summary là vô danh:** dữ liệu dẫn xuất vẫn có thể tiết lộ hoặc liên kết người.
15. **Không đo dữ liệu tái xuất hiện:** phiên bản SDK hoặc BI pipeline mới tạo lại field cũ.
16. **Dùng dữ liệu thật cho bộ test loại field:** tạo thêm môi trường và log chứa định danh/secret.
17. **Không ghi bằng chứng:** không biết ai duyệt loại field, phạm vi và retention của dữ liệu cũ.
18. **Giữ nguyên log debug** sau khi bỏ field: điểm xuất vẫn mang dữ liệu nguồn.
19. **Không kiểm tra processor/subprocessor:** dữ liệu vẫn đến vendor theo contract cũ.
20. **Tin `purpose` hoặc `classification` do client gửi:** người gọi có thể tự khai để vượt policy.

## 22. Bài thực hành tổng hợp

Một công ty có cổng hỗ trợ và dịch vụ bán hàng. Form `create-account` hiện yêu cầu `email`, `password`, `full_name`, `date_of_birth`, `identity_document`, `shipping_address` và `marketing_source`. Ứng dụng đã dùng cùng `CustomerDTO` cho form, API profile, support ticket, webhook giao hàng và BI. Khi request lỗi, middleware ghi toàn bộ JSON body vào log. Database chứa lịch sử từ ba năm trước; data lake, môi trường test và processor OCR nhận một số bản sao.

Nhóm sản phẩm yêu cầu **giảm dữ liệu ngay tại bước đăng ký** mà vẫn giữ checkout, hỗ trợ và các quy trình thực sự cần xác minh.

### Nhiệm vụ

1. Lập **field-purpose matrix** cho signup, checkout, hỗ trợ chung, xác minh đặc biệt và báo cáo BI. Với mỗi field, đề xuất `KEEP`, `REMOVE_FROM_SIGNUP`, `COLLECT_LATER` hoặc `REVIEW_REQUIRED`.
2. Đề xuất JSON contract signup tối thiểu và chiến lược xử lý unknown fields trong giai đoạn client cũ còn hoạt động.
3. Chỉ ra ít nhất tám nơi phải kiểm tra field cũ ngoài giao diện.
4. Thiết kế lộ trình **stop ingress → stop propagation → historical lifecycle → contract**; nêu kiểm soát khi consumer/backup còn phụ thuộc.
5. Viết hai test dương, năm test âm và một test restore/migration.
6. Lập hồ sơ review có owner, purpose, classification, evidence, decision, retention và kết quả xác minh.
7. Mô tả khi nào được xóa giá trị lịch sử, khi nào cần hạn chế lưu theo nghĩa vụ và vì sao không thể quyết định chỉ từ việc field “không dùng”.

### Gợi ý đáp án

| Field | Quyết định gợi ý ở signup | Lý do |
| --- | --- | --- |
| `email` | `KEEP` nếu đã chọn làm kênh đăng nhập/liên hệ cần thiết | Có mục đích cụ thể; vẫn cần bảo vệ |
| `password` | `KEEP_WITH_SECRET_CONTROLS` nếu dịch vụ dùng mật khẩu | Bảo vệ credential, không log/lưu thô |
| `full_name` | `REVIEW_REQUIRED` hoặc tùy chọn có mục đích rõ | Không mặc nhiên cần cho tài khoản cơ bản |
| `date_of_birth` | `REMOVE_FROM_SIGNUP` nếu không có nhu cầu/điều kiện đã xác định | Dữ liệu dư, rủi ro định danh |
| `identity_document` | `COLLECT_LATER` nếu chỉ cần trong xác minh đặc biệt được duyệt | Tách activity, quyền, processor và retention |
| `shipping_address` | `COLLECT_LATER` tại checkout giao vật lý | Không cần cho lúc tạo tài khoản chung |
| `marketing_source` | `REVIEW_REQUIRED` | Phải chứng minh mục đích đo lường và giảm chi tiết, không tự thu raw attribution |

**Contract:** tạo `RegisterRequest` riêng với đúng field cần; dừng ghi raw request trong log; có giai đoạn drop-before-persist hoặc reject theo kế hoạch tương thích và test API trực tiếp. Không tin `CustomerDTO` lớn làm request contract.

**Tám nơi cần kiểm tra:** API request/response, SDK/mobile client cũ, database/history, event/webhook, BI/data lake, log/APM, backup/restore, test/staging, OCR processor và search/RAG. Cần ghi rõ từng field có thể tồn tại ở nhiều nguồn/đích.

**Test dương:** signup với payload tối thiểu hoạt động; checkout thu địa chỉ khi và chỉ khi cần giao hàng. **Test âm:** direct API gửi `identity_document` vào signup; API response lộ field đã bỏ; log chứa raw password; webhook gửi ảnh định danh; BI nhận hồ sơ raw; RAG dùng raw identity document cho câu hỏi trạng thái. **Test restore:** khôi phục snapshot cũ phải áp migration và chính sách xóa/hạn chế trước khi mở hệ thống.

**Dữ liệu lịch sử:** mỗi field có đánh giá retention và nghĩa vụ riêng, phạm vi bản sao và chính sách xử lý. Dữ liệu còn phải lưu không được tùy tiện xóa, nhưng cũng không tự tiếp tục dùng cho mục đích cũ không còn hiệu lực. Khi field có thể xóa, cần xử lý các đích liên quan và ghi bằng chứng, không tuyên bố mọi bản sao đã biến mất nếu chưa xác minh.

### Câu hỏi tự kiểm tra

- Field không còn xuất hiện trong giao diện có chứng minh backend không lưu nó không?
- Khi loại field khỏi request contract, có cần quan tâm tới response, event và bản sao không?
- Dùng `additionalProperties: false` có tự động loại field khỏi mọi API và dữ liệu lịch sử không?
- Một field có entropy thấp và ít được sử dụng có thể vẫn là identity data không?
- Ngừng thu thập một field có đồng nghĩa được phép xóa ngay toàn bộ backup không?

Cả năm câu trả lời là **không**. Cần kiểm tra tại boundary, purpose, lineage, các phụ thuộc và vòng đời theo chính sách thực tế.

## Ghi nhớ

**Loại field không dùng là quyết định giảm dữ liệu ở thời điểm thu thập, không phải chỉ xóa một ô nhập hoặc một cột database.** Cần chứng minh field không cần cho activity đã phê duyệt, đối chiếu nghĩa vụ và consumer, rồi **ngừng nhận/gửi/lưu giá trị mới tại nguồn**. Sau đó xử lý dữ liệu lịch sử theo retention, xóa hoặc hạn chế đúng phạm vi; kiểm tra log, cache, BI, backup, dữ liệu thử nghiệm, processor và AI/RAG. Một giải pháp tốt dùng **field-purpose inventory, contract theo activity, server-side allowlist, migration có phiên bản, lineage, kiểm thử và bằng chứng review**, để dữ liệu vừa tối thiểu vừa đủ cho nghiệp vụ hợp lệ.
