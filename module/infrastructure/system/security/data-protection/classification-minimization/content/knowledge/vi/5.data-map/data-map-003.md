# Nguồn thu thập trong data map

Khi kiểm kê dữ liệu, câu hỏi “dữ liệu này đang nằm ở đâu?” mới chỉ giải quyết một phần vấn đề. Để phân loại, giảm thiểu thu thập, hạn chế chia sẻ và thực hiện xóa đúng phạm vi, tổ chức còn cần biết **dữ liệu bắt đầu đi vào hệ thống từ đâu, bằng cách nào, do ai cung cấp, nhằm mục đích gì và có đi qua những điểm trung gian nào**. Đó là lý do phải xác định **nguồn thu thập** (*collection source*) trong bản đồ dữ liệu (*data map*).

Bài học thuộc chương **Data map** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: kiểm kê và gắn nhãn nhạy cảm, xác định mục đích sử dụng, phạm vi chia sẻ, áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Giải thích nguồn thu thập, điểm tiếp nhận dữ liệu và nguồn gốc dữ liệu (*provenance*) trong một data map.
- Nhận diện các nguồn trực tiếp, tự động, bên thứ ba, nhập từ hệ thống cũ và dữ liệu được suy ra hoặc tạo mới.
- Lập hồ sơ nguồn thu thập với trường dữ liệu, mục đích, vai trò chịu trách nhiệm, thời điểm, nơi nhận và biện pháp bảo vệ.
- Truy vết dữ liệu qua API, form, SDK, message broker, ETL, log, kho phân tích và bản sao lưu.
- Tìm những nguồn hoặc trường dữ liệu có thể loại bỏ, giới hạn, che hoặc đặt retention ngắn hơn.
- Kiểm tra tính đầy đủ và cập nhật của data map khi ứng dụng thay đổi.

## 1. Nguồn thu thập là gì?

**Nguồn thu thập** là nơi, chủ thể, kênh hoặc cơ chế mà qua đó một tập dữ liệu **lần đầu được cung cấp, quan sát, nhập hoặc tạo ra trong phạm vi xử lý đang xem xét**. Nguồn có thể là người dùng nhập biểu mẫu, thiết bị gửi sự kiện, đối tác cung cấp tệp, hoặc chính ứng dụng tạo ra thông tin mới.

Một bản đồ dữ liệu có giá trị cần trả lời được các câu hỏi:

1. **Ai hoặc cái gì tạo ra/cung cấp dữ liệu?** Người dùng, nhân viên, thiết bị, nhà cung cấp, hệ thống nội bộ hay thuật toán?
2. **Dữ liệu đi vào qua đâu?** Form, API, SDK, webhook, upload, message broker, batch import, log collector?
3. **Thu thập trường nào?** Email, định danh đơn hàng, vị trí, nội dung tự do, mã thiết bị, dữ liệu tổng hợp?
4. **Mục đích thực sự là gì?** Xử lý đơn hàng, xác thực, thông báo, chống gian lận, giám sát vận hành?
5. **Dữ liệu được chuyển tới đâu và trong bao lâu?** Database, queue, analytics, log, cache, backup, dịch vụ bên ngoài?
6. **Ai quyết định và chịu trách nhiệm?** Chủ sở hữu nghiệp vụ, nhóm vận hành, bên cung cấp dữ liệu, bên nhận?

Cụm từ “lần đầu” có tính **tương đối với phạm vi bản đồ**. Một hệ thống CRM nhận thông tin từ API nội bộ có *điểm tiếp nhận* là API đó, nhưng nguồn gốc ban đầu có thể là biểu mẫu do khách hàng điền. Bản đồ cần thể hiện cả hai mức để không nhầm một điểm sao chép với nguồn thu thập thật.

### 1.1. Phân biệt các thuật ngữ liên quan

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Nguồn gốc ban đầu** (*origin*) | Bên/cơ chế đầu tiên tạo hoặc cung cấp thông tin | Khách hàng nhập email |
| **Kênh thu thập** (*collection channel*) | Giao diện hoặc phương thức dùng để nhận dữ liệu | Form đăng ký trên web |
| **Điểm tiếp nhận** (*ingress point*) | Thành phần kỹ thuật nhận payload | `POST /api/accounts` |
| **Hệ thống nguồn** (*source system*) | Hệ thống quản lý dữ liệu gốc theo phạm vi nghiệp vụ | Customer service |
| **Kho lưu trữ** (*data store*) | Nơi dữ liệu được ghi và giữ | PostgreSQL |
| **Đích nhận** (*recipient/consumer*) | Thành phần dùng hoặc được chia sẻ dữ liệu | Notification service |
| **Dòng dữ liệu** (*data flow*) | Quan hệ chuyển dữ liệu giữa các điểm | API → DB → event → warehouse |
| **Nguồn gốc có thể truy vết** (*provenance*) | Chứng cứ về xuất xứ, cách tạo và quá trình biến đổi | Form phiên bản 3, trường `email`, sự kiện nhập |

Một API có thể vừa là điểm tiếp nhận đối với dịch vụ hiện tại, vừa là nguồn đối với pipeline downstream. Vì vậy, mỗi bản ghi mapping cần nói rõ nó mô tả **nguồn gốc ban đầu** hay **nguồn trực tiếp của chặng xử lý**.

## 2. Những nhóm nguồn thu thập thường gặp

Có thể nhóm nguồn theo cách dữ liệu được cung cấp và rủi ro cần kiểm soát.

| Nhóm | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| **Trực tiếp từ người dùng** | Biểu mẫu tài khoản, trang thanh toán, chat hỗ trợ | Trường nào thực sự cần; thông tin cung cấp cho người dùng; trường tự do |
| **Do nhân viên nhập** | Nhân viên tổng đài ghi chú CRM | Có quyền nhập không; nguồn xác nhận ở đâu; dữ liệu dư trong ghi chú |
| **Tự động qua ứng dụng/thiết bị** | IP trong access log, sự kiện SDK, định danh thiết bị | Thu thập mặc định, tần suất, độ chính xác, mục đích, khả năng liên kết |
| **Từ bên thứ ba/đối tác** | API thanh toán, webhook vận chuyển, tệp khách hàng đối tác | Căn cứ nhận/chia sẻ, provenance, độ tin cậy, hợp đồng và retention |
| **Từ hệ thống nội bộ khác** | CRM → kho phân tích, order service → message broker | Là nguồn trực tiếp hay chỉ là bản sao? Có mang nhãn và mục đích không? |
| **Nhập từ dữ liệu lịch sử** | Migration từ phần mềm cũ, nhập CSV | Chưa rõ mục đích ban đầu, độ mới, nhãn, quyền sử dụng, dữ liệu thừa |
| **Sinh ra từ xử lý/suy luận** | Điểm rủi ro, phân nhóm hành vi, dự đoán khả năng rời bỏ | Dữ liệu đầu vào nào; độ nhạy cảm và mục đích mới; khả năng suy ra thông tin cá nhân |
| **Dữ liệu thử nghiệm/giả lập** | Generator tạo bản ghi test | Có thực sự là dữ liệu giả lập không; có sao chép từ production hay không? |

Một dữ liệu có thể có **nhiều nguồn**. Chẳng hạn email tài khoản được khách hàng nhập khi đăng ký rồi được nhân viên cập nhật qua CRM. Data map phải biểu diễn được nguồn của từng lần cập nhật quan trọng, tránh gắn một nguồn cố định cho mọi phiên bản giá trị.

### 2.1. Thu thập chủ động và thu thập ngầm định

Thu thập chủ động thường có trường rõ trên form. Thu thập ngầm định hoặc tự động dễ bị bỏ sót: địa chỉ IP, user-agent, vị trí suy ra từ mạng, thời gian tương tác, đường dẫn truy cập, request body được ghi trong log, sự kiện do SDK gửi mặc định.

Ví dụ một trang đăng ký chỉ hiện trường `email`, nhưng hệ thống có thể còn ghi `ip_address`, `device_id`, `referrer` và payload lỗi. Kiểm kê chỉ dựa trên giao diện sẽ không phản ánh đủ các điểm thu thập thực tế.

**Nguyên tắc:** xem cả những dữ liệu **ứng dụng nhận được** lẫn những dữ liệu **được ghi, truyền tiếp, lưu hoặc dùng để tạo ra dữ liệu khác**. Không phải mọi byte đi qua mạng đều cần lưu hoặc phân loại thành asset riêng, nhưng dữ liệu được giữ hay sử dụng phải có chủ đích và kiểm soát.

## 3. Mối quan hệ giữa nguồn thu thập và data asset

Bản đồ thu thập nên liên kết các nguồn vào **data asset** có định danh và trách nhiệm rõ ràng. Một nguồn có thể nuôi nhiều asset; một asset có thể tổng hợp từ nhiều nguồn.

Ví dụ:

- Form đăng ký → asset `customer-profiles`.
- Webhook thanh toán → asset `payment-status-events`.
- Event của ứng dụng → asset `behavioral-events`.
- Dataset đã join từ `customer-profiles` và `payment-status-events` → asset `fraud-features`.

Nếu một bảng có cột `email` từ form và cột `payment_status` từ đối tác, mức bảo vệ và retention có thể khác nhau. Khi đó, chỉ ghi “nguồn: customer service” ở cấp bảng là quá thô; nên có **mapping đến cấp trường hoặc nhóm trường**.

Ba mối quan hệ cần lưu:

1. `COLLECTS_FROM`: điểm tiếp nhận nhận trường nào từ nguồn nào?
2. `WRITES_TO`: dữ liệu được ghi vào asset hoặc vị trí lưu nào?
3. `DERIVES_FROM` / `SHARES_WITH`: dữ liệu nào được tạo ra hoặc gửi đi từ asset nguồn?

Những quan hệ này giúp trả lời: “Nếu phải ngừng thu thập số điện thoại, cần thay đổi form, API, event, bảng nào và các bên nhận nào?”.

## 4. Metadata cần ghi cho một nguồn thu thập

Một bản ghi nguồn thu thập nên đủ cụ thể để kiểm kê, đánh giá nhu cầu và tái kiểm chứng sau thay đổi.

| Nhóm metadata | Trường gợi ý | Câu hỏi kiểm soát |
|---|---|---|
| Định danh | `source_id`, tên, mô tả | Có phân biệt được nguồn này với nguồn khác? |
| Chủ thể/cơ chế phát sinh | `origin_type`, `producer` | Ai/cái gì cung cấp hoặc tạo ra dữ liệu? |
| Kênh và điểm tiếp nhận | `channel`, API/topic/form ID | Nhận dữ liệu bằng cách nào và tại điểm nào? |
| Phạm vi thu thập | `fields`, schema, phiên bản | Thu thập chính xác những trường nào, có trường tự do không? |
| Mục đích | `purposes`, tác vụ nghiệp vụ | Mỗi trường được thu để làm gì? |
| Căn cứ/điều kiện xử lý | Policy/điều kiện áp dụng, cơ chế phê duyệt | Có đủ căn cứ nhận và sử dụng từ nguồn này? |
| Phân loại | Nhãn dữ liệu và cấp trường | Có trường nhạy cảm hoặc dữ liệu cá nhân không? |
| Trách nhiệm | Business owner, steward, technical owner | Ai duyệt mục đích, ai triển khai, ai rà soát? |
| Nơi ghi và bên nhận | `target_assets`, consumers, vendor | Những nơi dữ liệu có thể xuất hiện là gì? |
| Thời gian | Thời điểm/sự kiện thu thập; retention rule | Khi nào bắt đầu tính thời hạn lưu giữ? |
| Provenance | Nguồn gốc ban đầu, phiên bản, batch/event ID | Có thể truy về nguồn khi cần giải trình hoặc sửa dữ liệu? |
| Kiểm soát | Validation, masking, phân quyền, hạn chế ghi log | Thu thập ít nhất và bảo vệ dữ liệu ở đâu? |
| Kiểm chứng | Lần rà soát, người xác nhận, chứng cứ | Thông tin có còn đúng với hệ thống thực tế? |

Thông tin **mục đích** và **căn cứ xử lý** nên ghi tách biệt: một mục đích có thể hợp lý về mặt kỹ thuật nhưng vẫn cần xác nhận quyền hoặc điều kiện áp dụng trong bối cảnh pháp lý/tổ chức. Không thể mặc định mọi việc thu thập đều dựa trên sự đồng ý; cũng không thể dùng một mục đích chung để hợp thức hóa mọi trường.

Provenance thường gồm metadata về sự kiện hoặc phiên bản thay vì bản sao toàn bộ nội dung nguồn. Không đưa mật khẩu, access token, giá trị định danh cá nhân hoặc payload gốc vào catalog để “làm bằng chứng”; bản đồ dữ liệu bản thân cũng phải được kiểm soát quyền truy cập.

## 5. Ví dụ mapping nguồn thu thập

Giả sử dịch vụ thương mại điện tử có biểu mẫu checkout chỉ cần email để gửi xác nhận đơn hàng. Một bản ghi mô tả nguồn thu thập có thể như sau:

```yaml
source_id: storefront/checkout-contact-form
name: Checkout contact details
origin_type: data_subject_direct
channel: web_form
entry_point: POST /api/v1/checkout
producer: storefront-web
schema_version: 3

owner: commerce-data-owner
technical_owner: checkout-platform-team
purposes:
  - order_confirmation

collected_fields:
  - field: email
    classification: RESTRICTED
    category: PERSONAL_CONTACT
    required_for: order_confirmation
  - field: order_reference
    classification: INTERNAL
    required_for: order_processing

rejected_or_not_collected:
  - date_of_birth
  - personal_notes

targets:
  - asset_id: commerce/orders
    relation: writes_to
  - asset_id: commerce/order-confirmation-events
    relation: produces
  - asset_id: notification/order-email
    relation: shares_with

retention:
  policy_id: ORDER_CONTACT_DATA_V1
  anchor_event: order_fulfilled

controls:
  reject_unknown_fields: true
  log_request_body: false
  purpose_check_required: true
  downstream_metadata_required: true

provenance:
  origin_reference: checkout-form-v3
  ingested_by: checkout-api
  captured_at_field: collected_at

review:
  status: approved
  last_reviewed_on: "2026-11-30"
```

Đây là **mẫu metadata minh họa**, không phải một định dạng chuẩn hoặc thông số chính sách dùng được ngay. Các trường như `classification`, `policy_id` và tên asset cần khớp định nghĩa và dữ liệu thực tế của tổ chức.

Chú ý rằng `entry_point` là điểm nhận, `producer` là ứng dụng gửi request, còn `origin_type` cho biết dữ liệu gốc được cung cấp trực tiếp từ người sử dụng. Ba giá trị này có ý nghĩa khác nhau.

Một source khác có thể là webhook vận chuyển cho cùng đơn hàng. Khi đó `origin_type` là bên thứ ba, `channel` là webhook và cần bổ sung thông tin về bên gửi, xác thực thông điệp, dữ liệu được phép nhận, cơ chế chống gửi trùng và nguồn đối chiếu.

## 6. Vẽ luồng từ nguồn đến nơi sử dụng

Một data map nên thể hiện được đường dữ liệu đi qua các **ranh giới hệ thống hoặc trách nhiệm**. Ví dụ:

```mermaid
flowchart LR
    U["Khách hàng điền checkout"] --> F["Biểu mẫu web"]
    F --> A["Checkout API"]
    A --> D["Orders database"]
    A --> Q["Order confirmation event"]
    Q --> N["Notification service"]
    D --> W["Analytics pipeline"]
    W --> R["Báo cáo tổng hợp"]
    D --> B["Backup"]
    A -. "Telemetry tối thiểu" .-> L["Log và monitoring"]
```

Sơ đồ chưa tự chứng minh rằng mọi luồng đều an toàn. Với **mỗi cạnh**, data map cần ghi rõ ít nhất:

- Trường dữ liệu hoặc nhóm trường nào thực sự di chuyển.
- Ai tạo và ai nhận; hệ thống có thuộc cùng miền tin cậy hay không.
- Mục đích và phạm vi xử lý được phép.
- Cách xác thực, bảo vệ truyền tải, phân quyền và masking nếu cần.
- Dữ liệu có được lưu ở phía nhận hay chỉ dùng tạm; retention và xóa ở đâu.
- Metadata về phân loại/provenance có được giữ lại hay cần tái lập.

Ví dụ, `Analytics pipeline` có thể chỉ cần trạng thái và tổng số đơn, không cần địa chỉ email. Nếu pipeline được gửi nguyên bản mọi cột “để tiện sử dụng”, data map đã bộc lộ một cơ hội tối thiểu hóa.

### 6.1. Nguồn trực tiếp khác nguồn gốc ban đầu

Xét luồng `checkout form → checkout API → orders database → analytics ETL → warehouse`. Đối với warehouse:

- **Upstream source trực tiếp**: bảng hoặc stream mà ETL đọc.
- **Nguồn gốc ban đầu của email**: form checkout do khách hàng cung cấp.
- **Producer của dataset warehouse**: job ETL.
- **Asset lưu mới**: bảng hoặc file tại warehouse.

Nếu chỉ ghi “source = ETL”, đội phân tích khó xác định email được phép sử dụng cho mục đích nào. Nếu chỉ ghi “source = khách hàng”, đội kỹ thuật khó tìm điểm ingest để thay đổi schema hay vô hiệu hóa một pipeline. Vì vậy cần cả quan hệ kỹ thuật lẫn provenance nghiệp vụ.

## 7. Tìm nguồn thu thập trong hệ thống đang vận hành

Kiểm kê nguồn thu thập nên bắt đầu từ các **điểm vào và luồng tự động**, sau đó đối chiếu với dữ liệu đang được lưu.

### Bước 1: Xác định phạm vi

Chọn sản phẩm, quy trình nghiệp vụ, môi trường hoặc tập asset được kiểm kê. Ví dụ: “dữ liệu liên quan đến tạo đơn hàng trên web và mobile, kể cả log, sự kiện phân tích và dữ liệu sao lưu”.

Nếu phạm vi chỉ gồm database chính nhưng hệ thống còn SDK phân tích và nhà cung cấp gửi email, kết quả sẽ thiếu những nguồn và đích quan trọng.

### Bước 2: Liệt kê các điểm tiếp nhận

Có thể tìm ở:

- Form web, mobile, giao diện nhân viên và chức năng upload.
- REST/GraphQL API, webhook, cổng batch import, SFTP.
- Topic/subscription trên message broker, stream processing.
- SDK giám sát, analytics, crash reporting và hệ thống logging.
- Tác vụ đồng bộ định kỳ với CRM, ERP, bên thanh toán hoặc nhà cung cấp.
- Dữ liệu lịch sử từ migration và hệ thống cũ.
- Pipeline suy diễn, mô hình phân tích hoặc AI tạo ra thuộc tính mới.

Để kiểm chứng, đối chiếu **hợp đồng API/schema**, cấu hình pipeline, mô tả sản phẩm, đường đi sự kiện và log vận hành ở mức metadata. Không cần thu thập thêm dữ liệu thật chỉ để hoàn thiện bản đồ khi metadata đã đủ.

### Bước 3: Đối chiếu trường dữ liệu với mục đích

Đối với từng field, hỏi: “Tính năng nào sẽ không hoạt động nếu bỏ trường này? Có thể dùng thông tin ít chi tiết hơn không? Có phải giữ toàn bộ giá trị không?”

Ví dụ, một báo cáo chỉ cần biết số đơn hàng theo thành phố có thể không cần lưu vị trí GPS chính xác của từng người dùng. Nếu một nguồn đã thu dữ liệu vị trí quá chi tiết, cả bước **thu thập tại nguồn**, **pipeline** và **retention của các bản sao cũ** đều phải được rà soát.

### Bước 4: Xác định provenance và trách nhiệm

Gắn owner cho nguồn và điểm tiếp nhận. Với dữ liệu từ bên thứ ba, cần biết bên cung cấp, kênh, điều kiện được phép tiếp nhận, giới hạn dùng lại và cách sửa/xóa hoặc phản hồi dữ liệu sai.

Với dữ liệu suy ra từ nhiều nguồn, ghi các asset đầu vào và phép biến đổi. Dữ liệu đầu ra không mặc nhiên có độ nhạy cảm thấp hơn dữ liệu gốc; ngược lại, nhiều nguồn kết hợp có thể cho phép suy ra thông tin nhạy cảm hơn.

### Bước 5: Truy đến các đích và bản sao

Đi tiếp theo cả luồng chính và luồng phụ: database, event, cache, search index, log, data lake, report, export CSV, snapshot, backup, dev/test. Nếu có đơn vị nhận bên ngoài, cần thể hiện giao diện chia sẻ và trách nhiệm.

### Bước 6: Xác minh và cập nhật

Người phụ trách kỹ thuật xác minh điểm tiếp nhận và đích lưu; owner xác nhận mục đích, phạm vi và chính sách. Ghi phiên bản, thời điểm rà soát và các điểm chưa biết để không đánh đồng “chưa được xác minh” với “không có”.

## 8. Tối thiểu hóa ngay tại nguồn thu thập

Nguyên tắc ưu tiên là **không thu thập dữ liệu không cần thiết ngay từ đầu**. Việc xóa hoặc masking sau khi dữ liệu đã đi qua nhiều hệ thống phức tạp hơn và có thể bỏ sót log hoặc bản sao.

| Tình huống | Cách tiếp cận giảm thu thập | Điều cần kiểm chứng |
|---|---|---|
| Form yêu cầu ngày sinh cho chức năng không cần tuổi | Bỏ trường ngày sinh | Không còn gửi field trong request hoặc telemetry |
| Chỉ cần xác định người dùng đã đủ tuổi | Có thể xử lý điều kiện đủ tuổi tại nguồn, nếu phù hợp mục đích và cơ chế xác minh | Có còn giữ ngày sinh gốc hoặc định danh không? |
| SDK mặc định ghi mọi tương tác | Chỉ bật các sự kiện/thuộc tính cần thiết và được phép | Đã tắt cả cơ chế auto-capture và bản sao downstream? |
| Ghi nguyên request vào log | Log trạng thái, mã lỗi, correlation ID đã kiểm soát | Không còn email, token hoặc nội dung tự do |
| Nhận file import chứa nhiều cột | Chỉ chấp nhận các cột đúng schema và mục đích | File gốc đã được xử lý hoặc xóa an toàn? |
| Thu vị trí quá chính xác cho phân tích vùng | Giảm độ chi tiết ngay ở nguồn nếu nhu cầu cho phép | Dữ liệu chính xác có bị gửi tới analytics hoặc log? |
| Lưu văn bản tự do trong form | Bỏ trường nếu không cần; hạn chế nội dung và bảo vệ dữ liệu nhạy cảm không dự đoán trước | Có thể phát sinh thông tin nhạy cảm ngoài dự kiến? |

Chặn dữ liệu thừa cần được thực hiện tại cả giao diện và điểm tin cậy phía server. Không thể chỉ ẩn một ô nhập, vì client hoặc đối tác vẫn có thể gửi thêm field trực tiếp đến API.

### 8.1. Ví dụ kiểm tra payload tại ingress

Pseudocode minh họa:

```text
acceptCheckout(request, authenticatedContext):
    schema = registry.getApprovedSchema("checkout-contact", version=3)
    data = validateAndRejectUnknownFields(request.body, schema)

    if not allowedToCollect(data.fields, purpose="order_confirmation",
                            authenticatedContext):
        reject("Fields are not permitted for the requested purpose")

    normalized = normalizeOnlyRequiredFields(data)
    source = registry.getVerifiedCollectionSource(
        "storefront/checkout-contact-form"
    )

    if source is missing or source.reviewStatus != "approved":
        reject("Collection source is not approved")

    order = saveWithSourceMetadata(
        normalized,
        sourceId=source.id,
        sourceSchemaVersion=schema.version,
        purpose="order_confirmation"
    )

    publishMinimalEvent(order, approvedPurpose="send_confirmation")
    auditMetadataOnly(sourceId=source.id, outcome="accepted")
    return order.reference
```

Ví dụ nhấn mạnh bốn việc: xác minh nguồn và mục đích, chặn trường không được phép, chuyển tiếp tập dữ liệu tối thiểu và không đưa payload nhạy cảm vào audit. Trong ứng dụng thật còn cần bảo vệ chống giả mạo, kiểm tra quyền truy cập và kiểm soát lỗi.

### 8.2. Thu thập gián tiếp và mục đích mới

Dữ liệu đi vào từ đối tác hoặc một hệ thống nội bộ khác không đồng nghĩa với việc bên nhận được tự do dùng dữ liệu cho mọi mục đích. Bản đồ phải thể hiện mục đích của bên gửi, mục đích của bên nhận và phạm vi chia sẻ được xác nhận.

Nếu nhóm phân tích muốn dùng email của khách hàng để tạo một tính năng dự đoán mới, cần đánh giá mục đích mới, loại dữ liệu và nghĩa vụ liên quan; nếu không cần email gốc thì nên loại bỏ hoặc chuyển đổi phù hợp trước khi cấp dữ liệu.

## 9. Liên kết nguồn thu thập với phân loại, retention và xóa

Nguồn thu thập là điểm đầu của vòng đời dữ liệu, vì vậy mapping cần nối được tới các quyết định về bảo vệ sau này.

**Phân loại:** nguồn có thể cung cấp nhóm dữ liệu đặc biệt nhạy cảm, bao gồm văn bản tự do chứa thông tin ngoài dự kiến. Nhãn có thể xuất phát từ chính sách của trường dữ liệu và được đánh giá lại ở chặng biến đổi; cần bảo toàn liên kết đến asset khi truyền.

**Mục đích và chia sẻ:** bản đồ phải ghi các consumer và trường họ thật sự cần. Khi thu thập đã giới hạn mục đích, pipeline không nên tự mở rộng sử dụng chỉ vì có quyền truy cập kỹ thuật.

**Retention:** mốc lưu giữ có thể là thời điểm nhập, kết thúc một giao dịch, hết phiên hoặc kết thúc hợp đồng. Một field từ form có thể được giữ trong khoảng khác với bản ghi giao dịch hoặc log chống gian lận; không nên áp dụng một thời hạn cho mọi dữ liệu từ cùng nguồn.

**Xóa:** khi cần xóa, provenance và lineage giúp truy ra bản ghi nguồn, các bản sao và dữ liệu dẫn xuất còn thuộc phạm vi. Nếu một bên nhận không thể liên kết dữ liệu với nguồn hoặc đối tượng cần xử lý, khả năng hoàn tất yêu cầu xóa có thể bị hạn chế.

**Log, backup và test:** nguồn thu thập có thể bị nhân bản bởi cơ chế vận hành mà đội nghiệp vụ không nhìn thấy. Cần quy định masking tại ingress/logging, retention cho backup và quy trình tránh dùng dữ liệu thật trong test nếu không cần.

Ví dụ với email từ checkout: sau khi mục đích gửi xác nhận hoàn tất, hệ thống không mặc nhiên được giữ thêm mọi bản sao email trong pipeline phân tích. Những dữ liệu cần lưu vì nghĩa vụ giao dịch phải có quy tắc riêng, rõ phạm vi và được hạn chế sử dụng.

## 10. Kiểm tra độ tin cậy của thông tin nguồn

Một data map tốt phải có khả năng **được kiểm chứng**, không chỉ là sơ đồ được vẽ bằng tay. Những kỹ thuật thường dùng:

- **Đối chiếu schema:** field trong OpenAPI, event schema hoặc table schema có khớp với `collected_fields`?
- **Kiểm tra cấu hình thu thập:** SDK, log middleware, auto-instrumentation, import job có bổ sung dữ liệu không nằm trong mapping?
- **Quan sát luồng ở mức metadata:** kiểm chứng producer, consumer, topic, trường được ánh xạ mà không sao chép nội dung nhạy cảm.
- **Kiểm tra bản sao:** một nguồn có được ghi vào warehouse, object storage, cache, log hoặc backup ngoài danh sách đã khai báo?
- **Rà soát trách nhiệm:** có owner xác nhận, mục đích còn đúng và điều kiện chia sẻ còn hiệu lực?
- **Kiểm thử thay đổi:** thêm field, tạo endpoint hoặc kết nối vendor mới có khiến mapping yêu cầu cập nhật và phê duyệt lại?

### Một số tình huống kiểm thử cụ thể

| Kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Thêm trường dư | Gửi `date_of_birth` đến API checkout chỉ cho phép email | Server từ chối hoặc bỏ trường theo policy đã phê duyệt; không lưu/log giá trị |
| Nguồn không xác định | Webhook đến từ sender không xác thực | Bị từ chối trước khi dữ liệu vào các nơi lưu chính |
| Nguồn có nhiều phiên bản | Client cũ gửi schema trước đó | Hành vi tương thích được định nghĩa; không thu thêm field không được phép |
| Ghi log khi lỗi | Kích hoạt validation error chứa email | Log không in request body hay giá trị nhạy cảm |
| Truy lineage | Chọn trường email trong warehouse | Truy được điểm nguồn ban đầu và các bước biến đổi chính |
| Dừng nguồn thu thập | Ngừng sự kiện SDK không còn mục đích | Sự kiện ngừng đi vào cả broker, warehouse và kênh xuất |
| Xóa dữ liệu | Kích hoạt xóa hợp lệ theo đối tượng | Tìm được các đích và bản sao có nghĩa vụ xử lý |
| Thêm dịch vụ nhận | Pipeline xuất dữ liệu sang vendor mới | Mapping và phê duyệt được cập nhật trước khi chia sẻ |

Các chỉ số hữu ích gồm: tỷ lệ ingress point đã có mapping nguồn, tỷ lệ field có mục đích và phân loại, số nguồn không có owner, số trường phát hiện ngoài schema, số luồng dữ liệu chưa xác định người nhận, tỷ lệ bản ghi mapping quá hạn rà soát và thời gian phát hiện nguồn thu thập mới.

Những chỉ số này phải dựa trên việc **khám phá thực tế**. “100% nguồn đã được kiểm kê” chỉ đáng tin khi có cơ chế phát hiện cả nguồn mới, nguồn ngầm định và dữ liệu phụ trợ.

## 11. Sai lầm thường gặp

1. **Nhầm nơi lưu với nguồn thu thập.** Ghi “PostgreSQL” trong cột source không giải thích email được người dùng nhập hay do đối tác gửi.
2. **Chỉ xem form hiển thị.** Bỏ qua SDK, request header, telemetry, log, ghi chú tự do và metadata hệ thống.
3. **Không phân biệt source trực tiếp với origin.** Chỉ biết dữ liệu từ ETL nhưng không biết mục đích thu thập ban đầu.
4. **Ghi một nguồn cho mọi trường trong bảng.** Bỏ sót các cột được bổ sung từ đối tác, nhân viên hoặc nguồn suy diễn.
5. **Giữ mọi field do đối tác gửi.** Không kiểm tra mục đích, phạm vi chia sẻ và nhu cầu tối thiểu của ứng dụng nhận.
6. **Tự tin dữ liệu đã “ẩn danh”.** Giá trị suy diễn, token hoặc tổng hợp có thể vẫn làm tái nhận diện trong một số ngữ cảnh.
7. **Dùng bản sao payload làm metadata.** Data map trở thành nơi tập trung dữ liệu nhạy cảm ngoài mục đích.
8. **Không cập nhật khi schema thay đổi.** API thêm một field nhạy cảm nhưng inventory và quy tắc retention vẫn dùng phiên bản cũ.
9. **Chỉ sơ đồ hóa luồng chính.** Dữ liệu tiếp tục xuất hiện trong cache, backup, log, dead-letter queue và môi trường test.
10. **Thiếu người chịu trách nhiệm.** Không ai xác nhận lý do thu thập và xử lý những nguồn đang tồn tại mà không rõ mục đích.

## 12. Bài tập áp dụng: xây dựng bản đồ nguồn thu thập

**Bối cảnh:** Một ứng dụng đặt lịch cung cấp biểu mẫu gồm tên, email, ghi chú và thời gian hẹn. Ứng dụng dùng SDK analytics, API từ đối tác gửi cập nhật lịch, database chính, hệ thống gửi thông báo, kho phân tích, log và backup. Nhóm phát triển nói rằng “nguồn dữ liệu là database lịch hẹn”.

**Yêu cầu:**

1. Liệt kê ít nhất bốn nguồn thu thập hoặc tạo dữ liệu khác nhau, phân biệt origin và ingress point.
2. Với từng nguồn, ghi những field chính, mục đích, chủ sở hữu, phân loại sơ bộ và nơi nhận dữ liệu.
3. Vẽ data flow từ từng nguồn đến database, message/event, analytics, log và backup; chỉ rõ các ranh giới hệ thống.
4. Đề xuất dữ liệu có thể bỏ khỏi biểu mẫu, SDK hoặc log nếu không cần cho mục đích xác định.
5. Chỉ ra trường nào có thể có retention khác nhau và cách tìm các bản sao khi nhận yêu cầu xóa.
6. Chọn ba kiểm thử có thể chứng minh mapping phản ánh hành vi thu thập thực tế.

**Gợi ý hướng giải:** Nguồn trực tiếp là người đặt lịch qua form; nguồn tự động có thể là SDK và server telemetry; nguồn gián tiếp là API đối tác; nguồn tạo mới là trạng thái hẹn hoặc chỉ số phân tích. Không coi database là nguồn gốc ban đầu. Trường ghi chú tự do có nguy cơ chứa dữ liệu nhạy cảm ngoài dự đoán nên cần xem xét có thực sự cần không, kiểm soát nơi ghi và người xem. SDK nên giới hạn thuộc tính, log không chứa payload cá nhân, và các bản sao phải có mapping nguồn, mục đích cùng retention thích hợp.

**Ghi nhớ:** Xác định **nguồn thu thập** là bước mô tả *dữ liệu đến từ đâu và tại sao được nhận*, bên cạnh nơi đang lưu và đường đi tiếp theo. Khi liên kết origin, ingress point, asset, trường dữ liệu, owner, mục đích, phân loại và lineage, data map trở thành cơ sở để thu thập ít hơn, chia sẻ đúng phạm vi, che dữ liệu khi cần và xử lý retention/xóa dữ liệu xuyên suốt vòng đời.
