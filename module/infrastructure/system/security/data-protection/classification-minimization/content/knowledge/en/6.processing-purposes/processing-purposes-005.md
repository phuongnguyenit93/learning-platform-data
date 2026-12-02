# Use case: mô tả mục đích xử lý dữ liệu thành yêu cầu có thể thực thi

## 1. Vì sao cần use case khi xác định mục đích xử lý?

Một ứng dụng có thể thu thập cùng một số điện thoại cho nhiều thao tác: liên hệ giao hàng, hỗ trợ đơn hàng hoặc gửi thông điệp quảng bá. Nhưng **dữ liệu đã có trong hệ thống không đồng nghĩa mọi hoạt động dùng lại dữ liệu đều được phép**. Mỗi hoạt động phải có mục đích cụ thể, phạm vi cần thiết và các điều kiện xử lý phù hợp.

Trong chương **Mục đích xử lý**, **use case (tình huống sử dụng)** là cách mô tả một nhu cầu nghiệp vụ rõ ràng: ai muốn đạt kết quả gì, khi nào, cần dữ liệu nào, dữ liệu được xử lý ra sao, kết quả đi đâu và điều kiện nào khiến quy trình hoàn tất. Use case giúp chuyển tuyên bố chung như “xử lý dữ liệu khách hàng để vận hành” thành quyết định có thể xem xét, triển khai và kiểm tra.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, việc đặc tả use case hỗ trợ toàn bộ chuỗi **kiểm kê dữ liệu → phân loại nhạy cảm → xác định mục đích và phạm vi chia sẻ → lựa chọn dữ liệu tối thiểu → áp dụng masking, kiểm soát truy cập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**.

Ví dụ, use case “giao đơn hàng đã được phân công” cho phép đội phát triển thiết kế API chỉ lấy những trường giao nhận cần thiết cho đúng đơn. Một use case khác là “thống kê tỷ lệ giao đúng hạn theo tỉnh” có thể sử dụng trạng thái, thời gian và tỉnh đã tổng hợp, không cần đưa tên hoặc số điện thoại sang kho phân tích.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **mục đích xử lý**, **use case**, **luồng xử lý** và **căn cứ/điều kiện cho phép xử lý**.
- Viết một đặc tả use case có người chịu trách nhiệm, dữ liệu đầu vào, thao tác, đầu ra, bên nhận và điều kiện kết thúc.
- Dùng use case để xác định trường, bản ghi, độ chi tiết, phạm vi chia sẻ và thời gian lưu thực sự cần thiết.
- Ánh xạ use case tới data inventory, nhãn phân loại, data map và control tại từng điểm xử lý.
- Nhận diện yêu cầu sử dụng dữ liệu cho mục đích mới, xây tiêu chí kiểm chứng và quản lý thay đổi.

## 2. Phân biệt bốn khái niệm thường bị gộp chung

| Khái niệm | Trả lời câu hỏi | Ví dụ trong ứng dụng bán hàng |
| --- | --- | --- |
| **Mục đích xử lý (processing purpose)** | *Vì sao* tổ chức cần xử lý dữ liệu? | Giao hàng cho người nhận của đơn đã xác nhận. |
| **Use case** | *Ai thực hiện việc gì, lúc nào, với dữ liệu nào, để đạt kết quả gì?* | Dịch vụ giao vận tạo yêu cầu giao một đơn và gửi địa chỉ đến nhà vận chuyển được chọn. |
| **Hoạt động/luồng xử lý (processing activity/data flow)** | Dữ liệu *đi qua bước nào* và được thao tác ra sao? | Order DB → lấy các trường cần thiết → delivery adapter → hãng vận chuyển. |
| **Căn cứ hoặc điều kiện xử lý hợp lệ** | Hoạt động đó được phép trên cơ sở và với điều kiện nào theo chính sách, hợp đồng, quy định áp dụng? | Kết quả thẩm định của bộ phận có thẩm quyền cho hoạt động giao hàng; không suy ra chỉ từ nhãn dữ liệu. |

Một **mục đích** có thể gồm nhiều use case. Chẳng hạn “hoàn tất đơn hàng” có thể gồm xác nhận đơn, tính phí, giao hàng và xử lý yêu cầu liên quan. Một **use case** lại có thể chứa nhiều điểm xử lý: API nhận yêu cầu, truy vấn, job tạo message, hệ thống ghi log và xử lý dữ liệu hết hạn.

Không nên dùng câu “dữ liệu phục vụ kinh doanh” làm mục đích vì quá rộng để xác định trường nào cần thu thập hoặc ai được xem. Cũng không nên nhầm **mục đích đã mô tả** với **quyền được xử lý đã được xác nhận**. Khi hoạt động liên quan dữ liệu cá nhân hoặc các loại dữ liệu có nghĩa vụ đặc biệt, cần đánh giá căn cứ, thông báo, quyền của cá nhân, hợp đồng và các yêu cầu khác theo pháp luật/chính sách thực tế. Use case hỗ trợ việc thẩm định này chứ không tự làm phát sinh quyền xử lý.

## 3. Use case nên mô tả những gì?

Một use case phục vụ bảo vệ dữ liệu cần rõ hơn bản user story “Là nhân viên, tôi muốn xem đơn hàng để hỗ trợ khách”. Tối thiểu nên trả lời được:

| Thành phần | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **ID và tên** | Use case được nhận diện và quản lý phiên bản ra sao? | UC-DELIVERY-01 / Tạo yêu cầu giao đơn. |
| **Kết quả nghiệp vụ** | Thành công nghĩa là gì? | Hãng vận chuyển nhận yêu cầu giao đúng đơn. |
| **Actor, trigger** | Ai/hệ thống nào kích hoạt và khi nào? | Order service phát sự kiện đơn sẵn sàng giao. |
| **Owner và bên tham gia** | Ai chịu trách nhiệm về mục đích, ai thực thi? | Owner nghiệp vụ đơn hàng; đội tích hợp vận hành adapter. |
| **Mục đích** | Dữ liệu được dùng cho điều gì, có giới hạn rõ không? | Thực hiện giao hàng cho đơn được phân công. |
| **Input / data assets** | Nguồn dữ liệu, nhãn phân loại và trường nào được đọc? | Mã đơn, người nhận, điện thoại, địa chỉ. |
| **Scope** | Bao nhiêu bản ghi, thời gian nào, mức chi tiết nào? | Chỉ đơn đang chờ giao cho nhà vận chuyển đã chọn. |
| **Operations** | Thu thập, xác minh, đọc, biến đổi, truyền, ghi log, lưu hay xóa? | Chọn trường, tạo payload, gửi, nhận kết quả. |
| **Recipients / outputs** | Ai nhận thông tin nào và vì sao? | Adapter nội bộ và nhà vận chuyển được phê duyệt. |
| **Precondition / exception** | Điều kiện bắt đầu và nhánh lỗi là gì? | Đơn hợp lệ; lỗi kết nối phải retry có kiểm soát. |
| **Controls** | Quyền truy cập, masking, mã hóa, giới hạn log, export và test? | Auth theo đơn, payload tối thiểu, log không chứa địa chỉ. |
| **Retention / ending** | Khi nào ngừng cần dữ liệu và xử lý bản sao ra sao? | Theo lịch giao hàng/đơn đã phê duyệt; xử lý queue, log và bản xuất. |
| **Evidence / review** | Kiểm chứng và xem lại bằng cách nào? | Kiểm thử phân quyền, kiểm tra payload, log, thay đổi đối tác. |

**Điểm cốt lõi:** các trường metadata có thể được tổ chức khác nhau trong công cụ quản trị, nhưng phải truy vết được **quyết định nghiệp vụ → dữ liệu cần thiết → biện pháp thực thi → bằng chứng**.

### Một mẫu ngắn để thảo luận với nghiệp vụ

> Khi **[điều kiện kích hoạt]**, **[actor]** cần **[hành động]** để đạt **[kết quả]**. Chỉ sử dụng **[trường và bản ghi tối thiểu]** thuộc **[nguồn]**, chia sẻ cho **[bên nhận đã xác định]** với **[mục đích và điều kiện]**. Dữ liệu được bảo vệ bởi **[controls]** và xử lý khi kết thúc theo **[retention rule]**.

Mẫu này giúp phát hiện ngay các chỗ trống: “mọi khách hàng”, “toàn bộ thông tin”, “để dùng sau này” hoặc “lưu không giới hạn” là những cụm từ cần làm rõ trước khi thiết kế schema và API.

## 4. Từ use case đến bản đồ xử lý dữ liệu

Một use case không tồn tại độc lập với hệ thống. Cần đặt nó lên **data map** để xác định điểm đầu vào, xử lý, lưu, truyền, bản sao và kết thúc vòng đời.

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ / use case"] --> B["Xác định mục đích và owner"]
    B --> C["Kiểm kê nguồn dữ liệu, nhãn, người nhận"]
    C --> D{"Mọi trường và bản ghi đều cần?"}
    D -- "Chưa" --> E["Giảm trường, bản ghi, độ chi tiết, thời gian"]
    E --> D
    D -- "Đủ lý do" --> F["Vẽ các điểm xử lý và ranh giới chia sẻ"]
    F --> G["Gắn control tại điểm xử lý và bản sao"]
    G --> H["Kiểm tra hành vi thực tế và ghi bằng chứng"]
    H --> I{"Mục đích hoặc luồng thay đổi?"}
    I -- "Có" --> B
    I -- "Không" --> J["Rà soát theo chính sách"]
    J --> I
~~~

Ví dụ, use case “giao đơn” có thể đi qua: API đánh dấu đơn sẵn sàng giao → truy vấn dữ liệu giao nhận → message queue → adapter → đối tác. Ngoài luồng chính còn có log, tracing, dead-letter queue, backup và môi trường kiểm thử. Những điểm này phải được xem xét vì có thể giữ bản sao dữ liệu dù không phải đầu ra nghiệp vụ.

Với mỗi điểm xử lý, data map cần ghi **đầu vào, thao tác, đầu ra, dữ liệu còn lưu, owner, bên nhận, nhãn và control**. Một sự kiện chỉ cần mã đơn và trạng thái thì producer không nên đưa cả hồ sơ khách hàng vào message. Một job phân tích chỉ cần dữ liệu tổng hợp thì pipeline không nên nhân nguyên bản ghi nhạy cảm sang kho đích.

## 5. Ví dụ ba use case dùng chung dữ liệu đơn hàng

Giả sử hệ thống chứa các tài sản: bảng đơn hàng, thông tin liên hệ người nhận, địa chỉ, mốc thời gian, trạng thái vận chuyển, lịch sử mua hàng và dữ liệu thanh toán. Ba use case dưới đây có yêu cầu khác nhau.

| Tiêu chí | UC-01: Tạo yêu cầu giao hàng | UC-02: Hỗ trợ kiểm tra trạng thái đơn | UC-03: Thống kê giao đúng hạn |
| --- | --- | --- | --- |
| **Mục đích** | Thực hiện việc giao một đơn đã được xác nhận. | Giải đáp trạng thái cho yêu cầu hỗ trợ xác định. | Tính tỷ lệ đúng hạn theo tỉnh/kỳ. |
| **Actor / người nhận** | Order service, adapter, đối tác giao vận được duyệt. | Nhân viên hỗ trợ được phân công. | Nhóm phân tích, người xem báo cáo có quyền. |
| **Trường cần thiết** | Mã đơn, tên/liên hệ/địa chỉ giao hàng, hướng dẫn giao nhận phù hợp. | Mã đơn, trạng thái, thời điểm cập nhật; chỉ mở thêm thông tin khi có nhu cầu hợp lệ. | Tỉnh, thời gian, trạng thái và dữ liệu cần cho định nghĩa “đúng hạn”. |
| **Phạm vi bản ghi** | Đơn được giao cho nhà vận chuyển tương ứng. | Đơn có quan hệ với yêu cầu hỗ trợ hợp lệ. | Các đơn thuộc kỳ báo cáo đã chọn. |
| **Độ chi tiết** | Chi tiết đủ để thực hiện giao nhận. | Mặc định mức thông tin đủ trả lời câu hỏi; masking nếu phù hợp. | Ưu tiên số liệu tổng hợp, không cần tên/địa chỉ chi tiết. |
| **Kiểm soát chính** | Chỉ gửi trường cần, phân quyền, xác thực đối tác, giới hạn log. | Kiểm tra theo đối tượng, giới hạn xem đầy đủ, ghi dấu phù hợp. | Tổng hợp sớm, kiểm tra khả năng suy ra cá nhân, giới hạn export. |
| **Retention** | Theo lịch được phê duyệt cho nghiệp vụ giao hàng. | Theo lịch hồ sơ hỗ trợ và dữ liệu liên quan. | Theo lịch báo cáo và bản trung gian riêng. |

Cùng một nhãn **Confidential** trên dữ liệu người nhận không dẫn tới việc mọi use case đều có quyền dùng tất cả trường. Mục đích cụ thể và nhu cầu thực tế quyết định **giới hạn trường, bản ghi, thời gian và người nhận**; nhãn phân loại là cơ sở để chọn mức bảo vệ phù hợp.

### Không tự suy ra quyền dùng lại

Nếu nhóm marketing muốn dùng địa chỉ hoặc lịch sử mua hàng để phát động một chiến dịch, đó là một nhu cầu khác với giao hàng hay thống kê vận hành. Yêu cầu phải được mô tả thành use case riêng, đánh giá tính cần thiết, thẩm quyền và các nghĩa vụ áp dụng trước khi tiếp cận dữ liệu. Quyền đọc kỹ thuật sẵn có không phải bằng chứng rằng mục đích mới đã được cho phép.

## 6. Đặc tả đầy đủ một use case: giao đơn hàng

Hãy mô tả **UC-DELIVERY-01 – Gửi yêu cầu giao đơn đã được phân công**. Đây là ví dụ giả định nhằm minh họa thiết kế chính sách, không phải một cấu hình được phép áp dụng nguyên trạng cho mọi doanh nghiệp.

### 6.1. Luồng chính

1. Hệ thống xác định đơn đã đáp ứng điều kiện giao và nhà vận chuyển được chọn.
2. Dịch vụ nghiệp vụ xác thực danh tính xử lý và kiểm tra đơn thuộc phạm vi được phép.
3. Dịch vụ lấy **đúng trường cần cho giao hàng**, không lấy lịch sử mua hoặc dữ liệu thanh toán ngoài nhu cầu.
4. Adapter chuẩn hóa dữ liệu theo hợp đồng với bên giao vận và truyền qua kênh được cho phép.
5. Hệ thống nhận kết quả, cập nhật trạng thái và ghi log **metadata cần cho chẩn đoán**, tránh lưu toàn bộ payload người nhận.
6. Dữ liệu tạm, thông điệp trong queue, bản xuất và kết quả được xử lý theo lịch/điều kiện lưu giữ của từng nơi.

### 6.2. Ngoại lệ cần đặc tả

- **Đơn chưa đủ điều kiện giao:** từ chối gửi; log mã lý do, không ghi nguyên nội dung hồ sơ.
- **Nhà vận chuyển không được phê duyệt:** không truyền dữ liệu và ghi lại sự kiện từ chối theo chính sách.
- **Lỗi truyền hoặc timeout:** cơ chế retry có giới hạn; kiểm tra queue, dead-letter queue và log không trở thành kho lưu địa chỉ ngoài mục đích.
- **Đổi nhà vận chuyển:** đánh giá lại bên nhận, hợp đồng dữ liệu, quyền truy cập và việc xử lý các bản sao ở đích cũ.
- **Yêu cầu hủy hoặc cập nhật thông tin giao nhận:** xác định dữ liệu nào cần đồng bộ, cập nhật hoặc xử lý theo chính sách, bao gồm các đối tác liên quan.

### 6.3. Mẫu metadata use case

~~~yaml
# Ví dụ tài liệu chính sách, KHÔNG phải cấu hình thực thi tự động.
use_case_id: UC-DELIVERY-01
name: submit_assigned_order_for_delivery
version: 1
business_owner: order_operations
technical_operator: shipping_integration_team
trigger: order_ready_for_delivery
business_goal: deliver_the_assigned_order
processing_purpose: order_delivery
preconditions:
  - valid_order
  - approved_delivery_provider
  - authorized_service_identity
input:
  asset: order.shipping_contacts
  classification: confidential
  allowed_fields:
    - order_reference
    - recipient_name
    - delivery_phone
    - delivery_address
    - relevant_delivery_instructions
  row_scope: assigned_orders_for_approved_provider_only
processing:
  - verify_assignment_and_purpose
  - select_required_fields
  - map_to_provider_contract
  - transmit_through_approved_channel
output:
  recipient: contracted_delivery_provider
  permitted_use: deliver_and_support_the_assigned_order
  onward_sharing: subject_to_approved_agreement
controls:
  - purpose_scoped_authorization
  - minimal_field_projection
  - encrypted_transport_as_appropriate
  - no_recipient_details_or_secrets_in_logs
  - restricted_export
test_data: synthetic_or_approved_deidentified_data
retention:
  reference: approved_delivery_data_schedule
  apply_to: [live_data, queue, exports, logs, backup_policy]
review_triggers:
  - new_provider
  - additional_field
  - new_purpose
  - retention_change
evidence:
  - authorization_test
  - provider_payload_contract
  - log_content_test
  - retention_job_results
~~~

**Đọc mẫu đúng cách:** metadata ghi rõ điều kiện dự kiến, còn việc thực thi phải xảy ra trong API, lớp nghiệp vụ, adapter, hàng đợi, cấu hình log và quy trình retention. Một dòng như “no_recipient_details_or_secrets_in_logs” không thể tự ngăn logger ghi dữ liệu; cần cơ chế kỹ thuật và kiểm tra thực tế.

### 6.4. Phép chiếu dữ liệu và giới hạn bản ghi

Thay vì đọc toàn bộ hồ sơ rồi bỏ trường ở giao diện, có thể thiết kế truy vấn chỉ lấy dữ liệu cần cho một đơn trong phạm vi phân công:

~~~sql
-- Ví dụ minh họa; danh tính và quan hệ phân công phải được xác minh
-- ở tầng tin cậy trước hoặc đồng thời với truy vấn.
SELECT
    o.order_reference,
    o.recipient_name,
    o.delivery_phone,
    o.delivery_address
FROM delivery_orders AS o
WHERE o.order_id = :authorized_order_id
  AND o.delivery_provider_id = :approved_provider_id
  AND o.status = 'READY_FOR_DELIVERY';
~~~

Giá trị đầu vào phải được kiểm chứng bằng quyền thực tế, không chỉ lấy trực tiếp từ tham số do client tự khai. Dùng câu truy vấn có giới hạn chưa thay thế chính sách ủy quyền, bảo vệ dữ liệu khi truyền hoặc điều kiện chia sẻ với đối tác.

## 7. Kết nối use case với minimization và classification

Một use case tốt đưa nguyên tắc tối thiểu hóa thành quyết định có thể giải thích:

| Chiều giới hạn | Câu hỏi khi duyệt use case | Áp dụng cho UC-DELIVERY-01 |
| --- | --- | --- |
| **Trường dữ liệu** | Trường này có cần để đạt kết quả đã nêu? | Không đưa số định danh, lịch sử mua hàng hoặc dữ liệu thanh toán nếu không phục vụ giao hàng. |
| **Bản ghi** | Ai là người/đơn thuộc phạm vi xử lý? | Chỉ đơn được phân công cho nhà vận chuyển đã phê duyệt. |
| **Độ chi tiết** | Có thể dùng giá trị ít chi tiết hơn? | Địa chỉ chi tiết cần cho giao tận nơi; báo cáo tổng hợp không cần địa chỉ đó. |
| **Mục đích** | Người nhận được làm gì với dữ liệu? | Chỉ dùng để giao và hỗ trợ việc giao đơn liên quan. |
| **Bản sao** | Kênh nào thực sự cần giữ thông tin? | Giới hạn message, retry, file xuất và log; bảo vệ backup. |
| **Thời gian** | Bao giờ nhu cầu kết thúc và điều kiện giữ tiếp là gì? | Theo lịch giữ/xóa đã được phê duyệt cho từng dữ liệu và bản sao. |

Không phải mọi trường được lấy đều có cùng độ nhạy cảm. Việc nhận diện nhãn theo trường và theo tổ hợp dữ liệu hỗ trợ quyết định mã hóa, phân quyền, masking và kiểm soát export. Nhưng **classification trả lời dữ liệu cần bảo vệ ra sao**, trong khi **minimization hỏi có cần xử lý dữ liệu đó ở use case này không**.

Nếu một trường không cần, việc mã hóa hoặc masking thường không phải lý do để vẫn thu thập. Ngược lại, dữ liệu cần thiết vẫn cần kiểm soát truy cập và vòng đời phù hợp.

## 8. Các control phải bám theo use case đến cả kênh phụ

| Điểm xử lý | Control xuất phát từ use case | Cách kiểm chứng |
| --- | --- | --- |
| **Input/form/API** | Chỉ chấp nhận trường hợp lệ, hạn chế thu thập thừa và xác thực yêu cầu. | Gửi trường không có trong hợp đồng, kiểm tra cách từ chối/loại bỏ. |
| **Query/service** | Truy cập đúng đối tượng, đúng hành động, trả đúng trường. | Tài khoản không có quyền không đọc được đơn; trường ngoài mục đích vắng mặt. |
| **Outbound API/partner** | Hợp đồng payload tối thiểu, người nhận được phê duyệt, kênh truyền thích hợp. | Soát payload và cấu hình danh tính đối tác. |
| **UI/report** | Mặc định che trường không cần, giới hạn mức tổng hợp và export. | Kiểm thử các vai trò và màn hình/tệp xuất. |
| **Log/tracing** | Chỉ ghi metadata cần chẩn đoán; không ghi secret hay địa chỉ đầy đủ. | Dùng giá trị thử đặc trưng và xác minh log/trace không chứa chúng. |
| **Queue/retry/dead-letter** | Tránh nhân bản payload không cần; giới hạn quyền và thời gian giữ. | Kiểm tra message thực tế, cấu hình retention và consumer. |
| **Test/staging** | Dùng dữ liệu nhân tạo hoặc khử định danh đã đánh giá, không dùng secret thật. | Soát nguồn seed, bản dump và quyền môi trường. |
| **Backup/restore** | Bảo vệ bản sao, giới hạn lưu, xử lý dữ liệu hết hạn khi phục hồi. | Kiểm tra cấu hình, quy trình phục hồi và bằng chứng xử lý sau restore. |
| **Deletion/retention** | Áp lịch đúng mục đích và nghĩa vụ; theo dõi lỗi và ngoại lệ. | Đối soát job, dữ liệu quá hạn và các bản sao liên quan. |

**Retention không suy ra trực tiếp từ nhãn phân loại hoặc một giá trị cố định áp cho mọi use case.** Lịch giữ phải xuất phát từ mục đích, yêu cầu vận hành, nghĩa vụ áp dụng và quyết định đã được phê duyệt. Cùng một dữ liệu có thể xuất hiện trong nhiều luồng với yêu cầu giữ riêng; lúc đó phải quản lý ranh giới và điều kiện của từng bản sao.

## 9. Mục đích ban đầu, mục đích mới và thay đổi use case

Một hệ thống có thể phát triển theo thời gian: lúc đầu chỉ giao hàng, sau bổ sung phân tích sản phẩm, mô hình dự báo và chiến dịch truyền thông. Tính năng mới **không tự động được phép sử dụng tất cả dữ liệu cũ**.

Khi có đề xuất mới, cần làm theo trình tự:

1. **Mô tả mục đích mới đủ hẹp:** kết quả cụ thể là gì, ai nhận dữ liệu và dùng để làm gì?
2. **So với use case hiện tại:** trường/bản ghi/người nhận/thời gian giữ có thay đổi hay không?
3. **Đánh giá tính cần thiết:** có thể dùng dữ liệu ít định danh hơn, thống kê tổng hợp hoặc dữ liệu mới được thu thập đúng mục đích không?
4. **Đánh giá điều kiện cho phép xử lý:** nhờ bộ phận có thẩm quyền xem xét yêu cầu theo quy định, hợp đồng, chính sách và quyền liên quan; không mặc định mục đích mới tương thích với mục đích gốc.
5. **Thẩm định tác động:** xem lại phân loại, khả năng tái nhận diện, bên nhận, rủi ro và các control cần bổ sung.
6. **Phê duyệt, triển khai, kiểm tra:** ghi quyết định, cập nhật inventory/data map/use case, điều chỉnh quyền, payload, thông báo và retention khi áp dụng.
7. **Tái đánh giá:** rà soát khi thêm đối tác, thêm dữ liệu nhạy cảm, thay đổi cách dùng hoặc khi quyền xử lý không còn hiệu lực.

### Bảng quyết định ví dụ

| Yêu cầu mới | Cần kiểm tra | Phương án giới hạn dữ liệu có thể đề xuất |
| --- | --- | --- |
| Thống kê tỷ lệ giao đúng hạn | Có cần thông tin định danh từng khách hàng không? | Chỉ xử lý trạng thái, thời điểm, tỉnh rồi tổng hợp trước khi chia sẻ. |
| Liên hệ người nhận để xử lý giao không thành công | Ai được liên hệ và trong trường hợp nào? | Chỉ mở kênh liên lạc của đơn đang cần xử lý, ghi dấu khi thích hợp. |
| Cá nhân hóa quảng cáo dựa trên lịch sử mua | Mục đích mới có được phép và cần trường nào? | Đánh giá thẩm quyền và điều kiện xử lý trước; cân nhắc phân khúc ít định danh hoặc dữ liệu tổng hợp. |
| Dùng dữ liệu đơn hàng để thử mô hình mới | Có thể tạo dữ liệu thử mà không sao chép hồ sơ thật không? | Ưu tiên dữ liệu nhân tạo hoặc khử định danh phù hợp, giới hạn quyền và thời hạn. |

Không nên xem “xin sự đồng ý” là câu trả lời tự động cho mọi tình huống, cũng không được mặc định một loại căn cứ phù hợp ở mọi nơi. Cách xác định căn cứ, thông báo, quyền rút lại, nghĩa vụ lưu giữ và xử lý tiếp theo phải theo bối cảnh pháp lý thực tế; use case phải ghi nhận đầu mối đánh giá và kết quả phê duyệt tương ứng.

## 10. Dùng use case làm tiêu chí nghiệm thu

Một use case có giá trị khi **được chuyển thành hành vi hệ thống quan sát được**. Thay vì viết “dữ liệu được bảo mật”, hãy nêu điều kiện và kết quả dự kiến.

### Tiêu chí chấp nhận minh họa

~~~gherkin
Feature: Gửi dữ liệu giao hàng theo đúng mục đích

Scenario: Đơn hợp lệ của nhà vận chuyển đã được phê duyệt
  Given đơn đã sẵn sàng giao và nhà vận chuyển được phân công
  When dịch vụ tạo yêu cầu giao hàng
  Then payload chỉ gồm các trường giao nhận cần thiết
  And không chứa lịch sử mua hàng hoặc dữ liệu thanh toán không cần

Scenario: Nhà vận chuyển không có quyền với đơn
  Given nhà vận chuyển không được phân công cho đơn
  When dịch vụ cố truyền thông tin giao nhận của đơn
  Then yêu cầu bị từ chối trước khi tiết lộ dữ liệu

Scenario: Lỗi gửi yêu cầu giao hàng
  Given nhà vận chuyển trả về lỗi
  When hệ thống ghi log để chẩn đoán và xử lý retry
  Then log không chứa địa chỉ đầy đủ, số liên lạc hoặc secret
  And thông điệp retry tuân theo quyền và retention đã định
~~~

Đây là **đặc tả hành vi minh họa**, không phải bài kiểm thử tự chạy nếu chưa có framework và fixture phù hợp. Các ca thật cần kiểm tra cả phản hồi thành công, lỗi, timeout, export và quyền không được cấp.

### Bằng chứng nên lưu

| Quyết định use case | Bằng chứng kiểm tra |
| --- | --- |
| Chỉ trường cần thiết được xử lý. | Hợp đồng API/message, kiểm tra payload và schema đầu ra. |
| Chỉ đúng bản ghi được truy cập. | Kiểm tra quyền theo vai trò và đối tượng; log từ chối truy cập nếu phù hợp. |
| Chỉ bên nhận được duyệt nhận dữ liệu. | Cấu hình định danh, quyền tích hợp, hồ sơ phê duyệt và thử nghiệm luồng. |
| Log và test không chứa dữ liệu vượt mục đích. | Kiểm tra log bằng dữ liệu giả, nguồn tạo test fixture và rà soát bản dump. |
| Dữ liệu hết hạn được xử lý đúng. | Kết quả job retention, danh sách ngoại lệ, kiểm tra cache/bản xuất/backup. |
| Use case có người chịu trách nhiệm và thời điểm rà soát. | Metadata inventory, lịch sử thay đổi và quyết định phê duyệt. |

Đo lường có thể gồm tỷ lệ use case có mục đích và owner được xác nhận, số trường chưa giải thích được nhu cầu, số tích hợp chưa kiểm tra payload, số bản sao không rõ retention và số vi phạm giới hạn xuất dữ liệu. Những chỉ số này hỗ trợ phát hiện thiếu sót; **đếm số use case đã viết không chứng minh hệ thống đã tuân thủ**.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề | Cách cải thiện |
| --- | --- | --- |
| Ghi mục đích quá rộng như “cải thiện dịch vụ”. | Không thể quyết định trường/bản ghi nào là cần thiết. | Viết kết quả nghiệp vụ và điều kiện kích hoạt rõ ràng. |
| Coi một use case là tên API hoặc database. | Chỉ mô tả nơi xử lý, không có mục đích và phạm vi hợp lệ. | Liên kết actor, trigger, kết quả, dữ liệu và đường đi. |
| Có dữ liệu từ use case cũ nên dùng lại tùy ý. | Mục đích, người nhận hoặc điều kiện xử lý có thể thay đổi. | Thẩm định use case mới và nghĩa vụ áp dụng trước khi cấp quyền. |
| Coi nhãn Confidential là đủ để quyết định quyền. | Nhãn không cho biết ai cần dùng dữ liệu trong tình huống cụ thể. | Kết hợp nhãn với mục đích, quyền theo đối tượng và hạn mức dữ liệu. |
| Mã hóa rồi vẫn thu thập mọi trường. | Dữ liệu thừa vẫn tồn tại trong vòng đời. | Xác định dữ liệu tối thiểu trước, bảo vệ phần thật sự cần. |
| Chỉ giới hạn dữ liệu trên màn hình. | API, queue hoặc log vẫn có thể chứa giá trị gốc. | Giới hạn ở điểm thu thập, truy vấn, biến đổi và xuất. |
| Không xét lỗi, retry, backup và test. | Bản sao ngoài luồng chính có thể giữ dữ liệu nhạy cảm. | Đưa các kênh phụ vào use case và data map. |
| Suy thời hạn giữ từ nhãn hoặc lưu vô thời hạn. | Có thể giữ quá nhu cầu hoặc xóa trước nghĩa vụ. | Phê duyệt retention theo mục đích và nghĩa vụ thực tế. |
| Không cập nhật use case sau khi thêm đối tác. | Quyền và điều kiện chia sẻ không còn phản ánh thực tế. | Đặt trigger đánh giá lại khi thay trường, mục đích, bên nhận và chính sách. |

## 12. Bài tập thực hành: thiết kế use case cho nhắc lịch hẹn

**Bối cảnh.** Ứng dụng đặt lịch lưu tên, số điện thoại, email, ngày giờ hẹn, địa điểm, nội dung ghi chú tự do và lịch sử các cuộc hẹn. Nhóm sản phẩm muốn gửi SMS nhắc lịch trước thời điểm hẹn. Có đề xuất gửi toàn bộ bản ghi khách hàng sang bên cung cấp SMS, ghi payload vào log để tiện sửa lỗi và giữ log vô thời hạn.

**Yêu cầu:**

1. Viết tên use case, actor, trigger, kết quả thành công và mục đích xử lý cụ thể.
2. Lập bảng trường dữ liệu **cần / không cần / chỉ cần trong điều kiện đặc biệt** cho luồng SMS.
3. Vẽ đường đi từ lịch hẹn đến nhà cung cấp SMS, chỉ ra các điểm xử lý và ranh giới chia sẻ.
4. Xác định điều kiện quyền, masking, nội dung log, xử lý retry và thời hạn giữ đối với dữ liệu liên quan.
5. Nêu điều kiện phải đánh giá lại use case khi đổi nhà cung cấp hoặc đề xuất dùng lịch hẹn để tiếp thị.
6. Viết ít nhất ba tiêu chí kiểm tra hành vi có thể tự động hóa hoặc đối chiếu bằng dữ liệu giả.

### Hướng phân tích tham khảo

Một đặc tả có thể đặt tên **UC-REMINDER-01 – Gửi SMS nhắc lịch hợp lệ**. Trigger là lịch hẹn thuộc phạm vi được phép gửi nhắc và đến mốc gửi theo cấu hình. Đầu vào thường chỉ cần số điện thoại/kênh liên hệ được dùng cho việc nhắc lịch, thời điểm và thông tin hẹn cần thể hiện; không mặc định gửi toàn bộ lịch sử, nội dung ghi chú tự do hoặc email sang nhà cung cấp SMS.

Điểm xử lý gồm job chọn lịch, dịch vụ kiểm tra điều kiện gửi, transformer tạo nội dung tối thiểu, adapter SMS, log/tracing, queue retry và nơi lưu kết quả. Tại ranh giới bên thứ ba cần kiểm tra danh tính bên nhận, trường và mục đích được phép. Nếu không có nhu cầu ghi nội dung SMS nguyên vẹn, log có thể chỉ lưu mã lịch tham chiếu đã đánh giá, mã trạng thái và mã lỗi; việc dùng mã tham chiếu vẫn cần kiểm soát truy cập và retention.

Một kiểm tra hợp lệ là dùng dữ liệu giả với ghi chú chứa chuỗi đánh dấu rồi xác minh payload gửi SMS **không chứa ghi chú**. Kiểm tra thứ hai là lịch không thuộc phạm vi được phép **không kích hoạt gửi**. Kiểm tra thứ ba là khi provider trả lỗi, log/queue **không phát tán trường không cần thiết**, đồng thời hệ thống vẫn xử lý retry theo giới hạn được phê duyệt.

Khi dùng cùng dữ liệu để tiếp thị, phải lập use case mới và xem xét các điều kiện xử lý tương ứng thay vì tự mở rộng từ mục đích nhắc lịch. Chính sách retention cuối cùng phụ thuộc mục đích, nghĩa vụ áp dụng và thẩm quyền phê duyệt trong tổ chức.

## 13. Checklist hoàn thiện use case trước khi triển khai

1. **Mục đích có cụ thể không?** Có thể giải thích kết quả nghiệp vụ và điều kiện kích hoạt không?
2. **Có owner rõ không?** Ai xác nhận nhu cầu và ai triển khai control?
3. **Dữ liệu có vừa đủ không?** Đã kiểm tra từng trường, bản ghi, mức chi tiết và thời gian chưa?
4. **Các nguồn và điểm xử lý đã được kiểm kê chưa?** Có cả log, queue, cache, backup, bản xuất và test?
5. **Nhãn và rủi ro của đầu ra đã được xem xét chưa?** Có nguy cơ do join, tổng hợp nhóm nhỏ hoặc tái nhận diện không?
6. **Bên nhận và quyền đã giới hạn chưa?** Đã ghi rõ điều kiện chia sẻ và phạm vi sử dụng tiếp?
7. **Các điều kiện hợp lệ đã được thẩm định chưa?** Có bước tham vấn đúng thẩm quyền khi mục đích mới hoặc dữ liệu nhạy cảm xuất hiện?
8. **Retention và xóa rõ chưa?** Có điều kiện kết thúc, xử lý bản sao và bằng chứng giám sát?
9. **Có kiểm tra được không?** Đã mô tả hành vi với trường hợp hợp lệ, trái quyền và lỗi?
10. **Có cơ chế cập nhật chưa?** Khi thêm trường, đối tác, use case hay thay đổi mục đích, ai xem lại?

Một **use case tốt** biến câu hỏi “dữ liệu được dùng để làm gì?” thành ranh giới có thể áp dụng tại hệ thống: **đúng mục đích, đúng trường, đúng đối tượng, đúng người nhận, đúng thời gian và đúng control**. Nhờ đó, phân loại dữ liệu và tối thiểu hóa không dừng ở nhãn hoặc tài liệu mà dẫn tới cách thu thập, xử lý, chia sẻ, masking, bảo vệ log và bản sao, retention và xóa có thể kiểm tra trong toàn bộ vòng đời.
