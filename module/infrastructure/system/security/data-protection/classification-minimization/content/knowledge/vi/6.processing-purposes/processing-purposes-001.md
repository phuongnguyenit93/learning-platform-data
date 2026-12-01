# Specified purpose: Xác định mục đích xử lý cụ thể

Một hệ thống có thể thu thập đúng dữ liệu cần thiết ở thời điểm đăng ký nhưng vẫn tạo ra rủi ro nếu sau đó dùng lại dữ liệu cho một công việc hoàn toàn khác mà chưa đánh giá và cho phép. Để kiểm soát vòng đời dữ liệu, tổ chức cần xác định trước **mục đích xử lý cụ thể** (*specified purpose*): dữ liệu được xử lý để đạt kết quả nào, trong phạm vi nào, bằng những hoạt động nào và theo điều kiện nào.

Bài học thuộc chương **Mục đích xử lý** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến việc thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học còn áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể mô tả một specified purpose đủ rõ để được kiểm chứng; phân biệt mục đích, hoạt động xử lý, lợi ích kinh doanh và căn cứ xử lý; liên kết mục đích với trường dữ liệu, nhóm người nhận và thời hạn lưu; nhận biết khi nào việc dùng lại dữ liệu là một mục đích mới; và chuyển mục đích đã được phê duyệt thành các kiểm soát kỹ thuật có thể kiểm thử.

## 1. Specified purpose là gì?

**Specified purpose** là mục đích sử dụng dữ liệu được xác định **trước hoặc tại thời điểm thu thập/tiếp nhận**, mô tả đủ rõ kết quả xử lý dự kiến để tổ chức và người liên quan có thể hiểu, đánh giá dữ liệu cần thiết và kiểm tra những hoạt động xử lý có nằm trong phạm vi đã xác định hay không.

Ví dụ, trong một dịch vụ bán hàng trực tuyến:

- **Cụ thể:** “Sử dụng địa chỉ email liên hệ của đơn hàng để gửi xác nhận đặt hàng và cập nhật trạng thái giao hàng cho đơn hàng đó”.
- **Mơ hồ:** “Sử dụng email để cải thiện trải nghiệm khách hàng”.
- **Quá rộng:** “Sử dụng mọi dữ liệu khách hàng cho tất cả hoạt động kinh doanh hiện tại và tương lai”.

Mục đích cụ thể cần đủ hẹp để chỉ ra **đâu là hành vi được phép và đâu là hành vi cần đánh giá lại**. Tuy nhiên, nó không nhất thiết phải mô tả từng lệnh SQL hay từng request nội bộ; đó là tầng triển khai của hoạt động xử lý.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Mục đích xử lý** (*purpose*) | Vì sao dữ liệu cần được xử lý, kết quả mong muốn là gì? | Xác nhận và thông báo trạng thái đơn hàng |
| **Hoạt động xử lý** (*processing operation*) | Dữ liệu được dùng bằng cách nào? | Thu thập, lưu, tra cứu, gửi email, xóa |
| **Lợi ích/mục tiêu kinh doanh** | Tổ chức muốn cải thiện chỉ số nào? | Tăng tỷ lệ khách quay lại |
| **Căn cứ/điều kiện xử lý** | Dựa trên cơ sở và điều kiện nào việc xử lý được phép? | Căn cứ được xác định theo quy định và bối cảnh áp dụng |
| **Phạm vi xử lý** (*scope*) | Những trường dữ liệu, chủ thể, hệ thống và bên nhận nào tham gia? | Email đơn hàng chỉ dùng tại checkout và dịch vụ thông báo |
| **Chính sách retention** | Dữ liệu cần giữ bao lâu và xử lý ra sao khi hết nhu cầu? | Xóa bản sao dùng riêng cho thông báo khi hoàn tất mục đích và hết điều kiện giữ |

**Mục đích xử lý khác với căn cứ pháp lý hoặc căn cứ cho phép xử lý.** Việc mô tả “gửi xác nhận đơn hàng” chưa tự chứng minh rằng mọi thao tác thu thập, dùng hoặc chia sẻ email đều được cho phép. Cần xác định căn cứ và các điều kiện áp dụng trong từng bối cảnh cụ thể. Cũng không thể xem một lựa chọn đồng ý, nếu có, là giấy phép cho mọi mục đích chưa được mô tả.

## 2. Vì sao phải xác định mục đích rõ ràng?

Mục đích là mốc đối chiếu để ra quyết định trong cả vòng đời dữ liệu:

| Quyết định | Mục đích cụ thể giúp trả lời |
|---|---|
| **Thu thập** | Trường này có thật sự cần để thực hiện mục đích không? |
| **Phân loại** | Dữ liệu nhạy cảm đến đâu, trong ngữ cảnh xử lý nào? |
| **Truy cập** | Vai trò hoặc dịch vụ này cần dữ liệu để hoàn thành tác vụ nào? |
| **Chia sẻ** | Bên nhận có được xử lý dữ liệu cho đúng mục đích này không? |
| **Masking/tối thiểu hóa** | Có thể dùng giá trị ít chi tiết hơn hoặc bỏ một số trường không? |
| **Retention** | Khi nào mục đích kết thúc; có còn căn cứ giữ dữ liệu không? |
| **Xóa** | Những bản sao hoặc kết quả dẫn xuất nào phải được xử lý? |
| **Kiểm toán** | Việc truy cập hoặc xuất dữ liệu có nằm trong mục đích đã được phê duyệt? |

Nếu mục đích chỉ ghi “phân tích” hoặc “vận hành hệ thống”, không thể xác định một bảng chứa địa chỉ IP được dùng cho điều tra sự cố, đo số lượng người dùng, theo dõi hành vi quảng cáo hay cả ba. Vì các nhu cầu này khác nhau, chúng có thể dẫn đến dữ liệu cần thu, người nhận, mức chi tiết và thời hạn giữ khác nhau.

Mục đích là một **tiêu chí giới hạn xử lý**. Metadata mô tả mục đích sẽ không tự ngăn rò rỉ; các hệ thống phải liên kết mục đích với kiểm soát truy cập, luồng dữ liệu và giám sát thực tế.

## 3. Tiêu chí của một specified purpose tốt

Có thể đánh giá chất lượng mô tả mục đích bằng sáu tiêu chí:

1. **Rõ kết quả nghiệp vụ.** Diễn đạt tác vụ hoặc kết quả cụ thể, chẳng hạn “gửi thông báo xác nhận lịch hẹn”, thay vì “cải thiện dịch vụ”.
2. **Xác định đối tượng hoặc tình huống.** Gắn với người dùng, hồ sơ, đơn hàng, phiên đăng nhập hoặc sự kiện cụ thể nếu cần.
3. **Đủ để suy ra dữ liệu tối thiểu.** Có thể chỉ ra vì sao email cần nhưng ngày sinh không cần cho tác vụ thông báo.
4. **Giới hạn hoạt động và bên nhận.** Nêu những loại hoạt động cần thiết và nhóm xử lý được phép; không để ngỏ “mọi đối tác”.
5. **Có điều kiện kết thúc và rà soát.** Xác định được khi nào mục đích hoàn tất hoặc cần đánh giá lại, dù thời hạn giữ còn phụ thuộc nghĩa vụ khác.
6. **Có người chịu trách nhiệm và được phê duyệt.** Ghi owner, phiên bản mục đích, trạng thái phê duyệt và các điều kiện áp dụng.

So sánh một số cách viết:

| Mô tả | Vấn đề | Cách làm cụ thể hơn |
|---|---|---|
| “Để nâng cao trải nghiệm” | Không biết cần trường nào, ai dùng, lúc nào hoàn thành | “Gửi thông báo thay đổi lịch hẹn tới email liên hệ của lịch hẹn” |
| “Để phân tích dữ liệu” | Không chỉ ra câu hỏi phân tích, độ chi tiết và người nhận | “Tính số đơn theo tuần và khu vực từ dữ liệu đã tổng hợp” |
| “Để an ninh” | Phạm vi sự kiện và thời gian giám sát không rõ | “Phát hiện đăng nhập bất thường từ sự kiện xác thực và chống lạm dụng tài khoản” |
| “Cho tiếp thị” | Nhiều kênh, nhóm người nhận và loại dữ liệu | “Gửi bản tin ưu đãi qua email tới nhóm người nhận đủ điều kiện tham gia kênh này” |
| “Phục vụ mọi nhu cầu nội bộ” | Không thiết lập ranh giới kiểm tra | Tách thành các mục đích cụ thể và phê duyệt riêng |

Không phải cứ viết dài là mục đích rõ. Mô tả tốt cần **đủ thông tin để ra quyết định**, sử dụng từ ngữ mà cả người dùng nghiệp vụ, bảo mật và kỹ thuật đều hiểu thống nhất.

## 4. Biến mục đích thành metadata quản trị

Một hệ thống lớn nên duy trì **purpose registry** hoặc danh mục mục đích đã được phê duyệt. Mỗi mục đích có mã ổn định để gắn với data asset, nguồn thu thập, API, pipeline và chính sách.

Ví dụ metadata dưới đây dùng cho một ứng dụng đặt hàng; tất cả giá trị chỉ nhằm minh họa:

```yaml
purpose_id: order_status_notification
display_name: Thông báo trạng thái đơn hàng
description: >
  Dùng email liên hệ do khách cung cấp trong đơn hàng
  để gửi xác nhận và các cập nhật vận chuyển cho đơn hàng đó.

business_owner: order-operations
approval_status: approved
version: 2

data_subject_scope:
  - order_contact
data_assets:
  - commerce/order-contact
allowed_fields:
  - order_id
  - contact_email
  - shipment_status
excluded_fields:
  - date_of_birth
  - precise_location_history

allowed_operations:
  - read
  - send_transactional_message
  - update_delivery_status
authorized_consumers:
  - order-service
  - notification-service

collection_sources:
  - storefront/checkout-form
purpose_completion_event: order_communication_completed
retention_policy_ref: ORDER_NOTIFICATION_CONTACT_V1
sharing_policy_ref: ORDER_NOTIFICATION_SHARING_V1
processing_condition_ref: ORDER_COMMUNICATION_CONDITIONS_V1

review:
  last_reviewed_on: "2026-11-30"
  review_on_change: true
```

Một số lưu ý khi thiết kế schema:

- `purpose_id` là định danh nội bộ để kiểm soát; không phải một giá trị tự nó cho phép truy cập.
- `allowed_fields` thể hiện tập dữ liệu được dự kiến sử dụng. Hệ thống có thể phải xác minh thêm quyền truy cập và điều kiện xử lý trước khi đọc một trường.
- `authorized_consumers` xác định các dịch vụ hoặc vai trò đủ điều kiện xét quyền; việc có tên trong danh sách không thay thế xác thực và ủy quyền ở thời điểm chạy.
- `processing_condition_ref` chỉ tới hồ sơ căn cứ/điều kiện đã được xét duyệt; mục đích và căn cứ không nên nhập thành một trường.
- `retention_policy_ref` chỉ tới quy tắc lưu giữ. Thời hạn thực tế cần được xây dựng theo mục đích, nghĩa vụ và ngoại lệ có căn cứ.

Danh mục này nên quản lý phiên bản, trách nhiệm phê duyệt và lịch sử thay đổi. Không đặt payload chứa email thực tế, access token hoặc dữ liệu nhạy cảm vào metadata của purpose registry.

## 5. Liên kết mục đích với từng trường dữ liệu

Một hệ thống có thể lưu cùng một trường cho nhiều mục đích. Điều đó không đồng nghĩa mọi người có quyền dùng trường cho bất kỳ mục đích nào.

Ví dụ bảng `customer_accounts` có `email`, `phone_number`, `created_at` và `last_login_ip`. Ma trận sau thể hiện **nhu cầu dự kiến**, không phải bảng quyền truy cập tự động:

| Mục đích | Dữ liệu cần xem xét | Dữ liệu cần loại trừ nếu không có căn cứ khác |
|---|---|---|
| Gửi xác nhận đăng ký | Email, sự kiện đăng ký | Số điện thoại, IP đăng nhập lịch sử |
| Khôi phục tài khoản | Kênh khôi phục đã đăng ký, trạng thái xác minh | Toàn bộ lịch sử giao dịch |
| Phát hiện đăng nhập bất thường | Sự kiện đăng nhập, địa chỉ IP hoặc thuộc tính rủi ro phù hợp | Nội dung thư từ, hồ sơ tiếp thị |
| Thống kê số tài khoản mới | Thời điểm tạo tài khoản, dữ liệu đếm/tổng hợp | Email gốc và số điện thoại |
| Hỗ trợ khách hàng | Định danh yêu cầu và trường cần cho ticket hiện tại | Mọi trường ngoài phạm vi tình huống hỗ trợ |

Ở mục đích thống kê, có thể chỉ cần số lượng theo ngày thay vì danh sách email. Ở mục đích chống lạm dụng, một số dấu vết truy cập có thể cần thời hạn lưu khác thông tin giao dịch. Sự khác biệt này phải được thể hiện khi thiết kế API, truy vấn, view và retention.

**Nguyên tắc thực hành:** với mỗi cặp `field + purpose`, ghi vì sao cần, mức chi tiết tối thiểu, ai được xem, nơi xuất hiện và thời điểm hết nhu cầu. Trường không có mục đích cụ thể cần được rà soát để loại bỏ hoặc giới hạn thu thập và xử lý.

## 6. Mục đích xử lý gắn với hành trình dữ liệu

```mermaid
flowchart TD
    A["Đề xuất mục đích"] --> B["Xác định kết quả, chủ thể và phạm vi"]
    B --> C["Chọn dữ liệu tối thiểu và nguồn"]
    C --> D["Đánh giá điều kiện xử lý, chia sẻ và rủi ro"]
    D --> E{"Được phê duyệt?"}
    E -- "Không" --> X["Sửa phạm vi hoặc dừng"]
    E -- "Có" --> F["Ghi purpose registry và policy"]
    F --> G["Thu thập, xử lý và giới hạn truy cập"]
    G --> H["Giám sát sử dụng, chia sẻ và bản sao"]
    H --> I{"Mục đích hoặc điều kiện thay đổi?"}
    I -- "Có" --> B
    I -- "Không" --> J["Đánh giá kết thúc mục đích"]
    J --> K["Retention, xóa và kiểm chứng"]
```

Sơ đồ trên mô tả một vòng đời kiểm soát. Mục đích đã được phê duyệt có thể phải đánh giá lại nếu thêm loại dữ liệu mới, thay đổi mô hình xử lý, thay đổi bên nhận hoặc dùng dữ liệu cho sản phẩm khác. Không nên xem `approved` là trạng thái vĩnh viễn không cần rà soát.

### 6.1. Giai đoạn thu thập

Ở điểm tiếp nhận (web form, API, SDK, webhook), chỉ chấp nhận những trường có mục đích rõ. Gắn mã nguồn, schema, mục đích hoặc tham chiếu policy với data asset/sự kiện. Nếu client gửi thêm trường ngoài schema, server cần có cách từ chối hoặc xử lý an toàn theo chính sách, thay vì ghi nguyên payload để sử dụng sau này.

### 6.2. Giai đoạn xử lý và chia sẻ

Các dịch vụ downstream phải biết mục đích mà dữ liệu được cung cấp. Một dịch vụ gửi email xác nhận đơn hàng không mặc nhiên được dùng danh sách email đó để xây dựng tệp tiếp thị. Dữ liệu chuyển qua API hoặc message broker cần có hợp đồng trường, người nhận, điều kiện dùng và biện pháp bảo vệ thích hợp.

### 6.3. Giai đoạn kết thúc mục đích

Khi mục đích hoàn tất, cần đánh giá phần dữ liệu nào có thể xóa hoặc giảm định danh và phần nào còn nghĩa vụ khác. Mục đích hoàn tất **không luôn đồng nghĩa xóa tức thì mọi bản sao**, vì có thể tồn tại retention bắt buộc hoặc quy trình khôi phục có giới hạn; tuy nhiên không được giữ dữ liệu vô thời hạn chỉ vì đã từng thu thập hợp lệ.

## 7. Dùng lại dữ liệu cho mục đích khác

Một tình huống phổ biến là dữ liệu được thu thập cho mục đích A, rồi có đề nghị sử dụng cho mục đích B (*secondary use*). Cần phân biệt:

- **Thao tác khác nhưng vẫn trong mục đích cũ:** ví dụ gửi lại thông báo giao hàng khi lần gửi đầu thất bại, nếu vẫn thuộc phạm vi được mô tả.
- **Mục đích mới hoặc mở rộng đáng kể:** ví dụ lấy email thông báo đơn hàng làm danh sách gửi quảng cáo, hoặc dùng lịch sử hỗ trợ khách hàng để lập hồ sơ hành vi bán hàng.

Không thể hợp thức hóa mục đích mới chỉ bằng cách đổi tên cột, chuyển dữ liệu qua bộ phận khác hoặc bổ sung một dòng mô tả trong registry sau khi đã xử lý.

Khi xem xét dùng lại, cần đánh giá ít nhất:

1. Mối liên hệ thực tế giữa mục đích ban đầu và mục đích dự kiến.
2. Bối cảnh, kỳ vọng hợp lý và thông tin đã cung cấp cho chủ thể dữ liệu.
3. Loại dữ liệu, đặc biệt dữ liệu nhạy cảm, trẻ em hoặc nội dung tự do có thể chứa thông tin không dự kiến.
4. Tác động có thể xảy ra đối với cá nhân hoặc hoạt động của tổ chức.
5. Biện pháp giảm rủi ro như tối thiểu hóa, tổng hợp, pseudonymization, hạn chế người nhận và thời hạn giữ.
6. Căn cứ/điều kiện xử lý áp dụng và các nghĩa vụ thông báo, phê duyệt hoặc đánh giá bổ sung.

Đây là **khung đánh giá vận hành**, không thay thế yêu cầu pháp lý của từng nơi áp dụng. Nếu kết quả đánh giá không cho phép sử dụng, cần dừng xử lý cho mục đích đó. Việc biến đổi dữ liệu sang dạng ít nhận diện hơn có thể giảm rủi ro nhưng không tự động hợp lệ hóa mọi mục đích mới.

### 7.1. Mục đích tương thích không đồng nghĩa dữ liệu tự do sử dụng

Có trường hợp mục đích thứ hai liên quan chặt chẽ tới mục đích ban đầu nhưng vẫn phải thực hiện kiểm soát riêng. Ví dụ, một sự kiện xác thực được dùng để bảo vệ tài khoản có thể phù hợp với hoạt động phát hiện hành vi đăng nhập bất thường. Nhưng nếu sự kiện này bị gửi đến nhà quảng cáo để theo dõi người dùng giữa nhiều dịch vụ, mục đích, người nhận và ảnh hưởng đã thay đổi đáng kể.

Một quy trình kiểm tra có thể lưu hồ sơ:

| Trường | Nội dung cần ghi |
|---|---|
| `original_purpose_id` | Mục đích thu thập ban đầu |
| `proposed_purpose_id` | Mục đích sử dụng mới |
| `requested_fields` | Các trường và mức chi tiết cần dùng |
| `assessment_result` | Được phép, cần thay đổi điều kiện, hoặc từ chối |
| `approver` | Người/nhóm chịu trách nhiệm quyết định |
| `effective_from` | Thời điểm có hiệu lực nếu được duyệt |
| `review_trigger` | Điều kiện phải đánh giá lại |
| `retention_and_sharing_changes` | Các chính sách cần cập nhật |

## 8. Kiểm soát mục đích ở tầng kỹ thuật

Mục đích cần được chuyển thành điều kiện thực thi ở những nơi dữ liệu được truy cập hoặc chia sẻ, ví dụ API, dịch vụ xử lý, data warehouse, pipeline ETL và cổng export.

Một mẫu luồng xử lý minh họa:

```text
readForPurpose(actor, resource, purposeId, requestedFields, destination):
    purpose = purposeRegistry.getApproved(purposeId)
    asset = dataCatalog.getVerified(resource.assetId)

    if purpose is missing or asset is missing:
        deny("Unknown purpose or data asset")

    if not authorization.allows(actor, asset, purpose, destination):
        deny("Access not allowed for this purpose")

    if not processingConditions.satisfied(actor, asset, purpose):
        deny("Required conditions are not satisfied")

    fields = intersection(
        requestedFields,
        purpose.allowedFields,
        authorization.allowedFields(actor, asset)
    )

    if fields is empty or fields != requestedFields:
        deny("Requested fields exceed authorized scope")

    result = dataStore.read(resource, fields)
    output = applyMaskingAndMinimization(result, asset, purpose)

    if not destinationSupportsRequiredControls(destination, asset, purpose):
        deny("Sharing controls are incomplete")

    auditMetadataOnly(actor.id, asset.id, purposeId, destination, "allow")
    return output
```

Đây là **pseudocode giải thích nguyên tắc**, chưa bao gồm đầy đủ xác thực, kiểm tra điều kiện nghiệp vụ, truy cập theo từng bản ghi, chống lạm dụng và xử lý giao dịch.

Các điểm cần chú ý:

- `purposeId` phải được ràng buộc với **ngữ cảnh đã xác thực, được phê duyệt và có thể kiểm tra**. Một client không thể tự chọn mục đích tùy ý trong header rồi có thêm quyền.
- Dữ liệu được trả về chỉ gồm các trường thực sự được phép và cần cho yêu cầu đó. Nếu việc rút gọn trường không đủ, cần kiểm tra cả phạm vi bản ghi, thời điểm và người nhận.
- Masking hỗ trợ giảm dữ liệu lộ ra nhưng không tự động cho phép mọi hoạt động xử lý.
- Audit không nên ghi email, nội dung ticket, token hay payload nhạy cảm. Metadata audit bản thân cũng cần phân quyền và retention.
- Cơ chế kiểm soát không chỉ dựa vào registry. Cần kiểm chứng rằng API, database, pipeline và dịch vụ nhận thực sự sử dụng các quy tắc này.

### 8.1. Mục đích ở hạ tầng phân tích

Một bảng dùng cho BI có thể trộn dữ liệu từ nhiều nguồn. Trước khi tạo bộ dữ liệu phân tích, nhóm phụ trách nên khai báo câu hỏi phân tích cụ thể, trường đầu vào, phép biến đổi, mức tổng hợp, người nhận và retention.

Ví dụ, nếu mục đích là “đếm số đơn hoàn tất theo ngày”, pipeline có thể tạo bảng gồm `date`, `completed_order_count`. Việc xuất thêm `customer_email` chỉ vì trường đó có trong nguồn là dấu hiệu không phù hợp với mục đích đã nêu. Đầu ra tổng hợp vẫn cần đánh giá nguy cơ suy luận/tái nhận diện và phạm vi chia sẻ.

## 9. Liên hệ giữa specified purpose, phân loại và retention

Mục đích xử lý thường được lưu như metadata liên kết với **data asset, trường, nguồn và luồng xử lý**; nó không thay thế nhãn độ nhạy cảm.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| `classification = RESTRICTED` | Email liên hệ | Thể hiện yêu cầu bảo vệ do độ nhạy cảm |
| `purpose = order_status_notification` | Gửi thông báo trạng thái đơn | Thể hiện lý do và phạm vi sử dụng |
| `allowed_consumer = notification-service` | Dịch vụ gửi thông báo | Xác định bên nhận có thể được xét quyền |
| `retention_policy = ORDER_NOTIFICATION_CONTACT_V1` | Vòng đời bản sao thông báo | Đặt điều kiện và cơ chế xóa khi không còn nhu cầu |
| `source = checkout-form` | Kênh nhập email | Hỗ trợ provenance và truy vết khi cần sửa/xóa |

Một email được phân loại `RESTRICTED` ở nhiều nơi, nhưng mỗi bản sao có thể tồn tại vì một mục đích cụ thể và chịu điều kiện giữ khác nhau. Nếu dữ liệu chỉ còn cần cho nghĩa vụ lưu hồ sơ giao dịch, quyền truy cập theo mục đích thông báo có thể phải kết thúc dù bản ghi giao dịch vẫn còn.

Khi dữ liệu được sao chép sang log, cache, backup, DLQ, bản dump hoặc môi trường test, cần đánh giá xem bản sao có thực sự cần cho mục đích đã xác định không. Nếu không cần, tránh tạo ngay từ đầu; nếu có, ghi rõ phạm vi, biện pháp bảo vệ và retention. Không coi “dùng để debug” là lý do mặc định ghi toàn bộ payload chứa dữ liệu cá nhân.

## 10. Tình huống thực tế: dữ liệu đơn hàng và yêu cầu tiếp thị

**Bối cảnh:** Một nền tảng bán hàng thu email để gửi xác nhận đơn hàng. Dịch vụ checkout lưu email trong bản ghi đơn hàng, gửi sự kiện cho notification service và một pipeline xuất dữ liệu sang data warehouse.

**Yêu cầu mới:** nhóm marketing muốn truy vấn danh sách email khách đã mua để gửi ưu đãi.

Cách đánh giá:

1. **Xác định mục đích ban đầu:** gửi thông báo liên quan đến đơn hàng đã phát sinh.
2. **Xác định mục đích mới:** truyền thông ưu đãi để tiếp thị, không phải bản thân việc xác nhận hoặc giao hàng.
3. **Kiểm kê nguồn và bản sao:** checkout, database, event, notification, warehouse, CSV export và những nơi nhận ngoài tổ chức.
4. **Đánh giá điều kiện được phép:** xem xét căn cứ, thông tin cung cấp, lựa chọn/giới hạn áp dụng, người nhận và mục đích mới theo quy định cụ thể.
5. **Tối thiểu hóa:** nếu mục đích tiếp thị được cho phép, chỉ cung cấp trường và đối tượng thực sự cần, hạn chế trích xuất email gốc không kiểm soát.
6. **Gắn kiểm soát:** cấp quyền theo mục đích, quy tắc kênh gửi, audit, retention, quy trình thay đổi trạng thái đủ điều kiện nhận.
7. **Từ chối khi chưa đủ điều kiện:** không xuất danh sách email chỉ vì nhóm marketing có tài khoản đọc warehouse.

Một khác biệt kỹ thuật quan trọng: kiểm tra “người gọi có quyền SELECT bảng `orders` hay không?” là **chưa đủ**. Hệ thống còn phải kiểm tra mục đích xử lý, dữ liệu được yêu cầu, nguồn, người nhận và các điều kiện liên quan.

### 10.1. Một luồng quyết định đơn giản

```mermaid
flowchart TD
    A["Có yêu cầu sử dụng dữ liệu"] --> B["Xác định mục đích yêu cầu"]
    B --> C{"Mục đích đã được duyệt?"}
    C -- "Không" --> D["Đánh giá, phê duyệt hoặc từ chối"]
    C -- "Có" --> E["Đối chiếu asset, trường, chủ thể"]
    E --> F{"Đủ căn cứ, quyền và phạm vi?"}
    F -- "Không" --> G["Từ chối hoặc giảm yêu cầu"]
    F -- "Có" --> H["Tối thiểu hóa và áp dụng bảo vệ"]
    H --> I["Thực hiện, kiểm tra bên nhận"]
    I --> J["Ghi audit metadata và quản lý vòng đời"]
```

## 11. Kiểm thử và đo lường mức tuân thủ mục đích

Không chỉ kiểm tra liệu registry có một dòng `approved`; cần kiểm chứng **hành vi xử lý** tương ứng.

| Tình huống kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Trường không cần | Yêu cầu `date_of_birth` cho mục đích thông báo đơn hàng | Từ chối hoặc loại bỏ theo quy tắc được duyệt, không vô tình ghi vào log |
| Mục đích chưa duyệt | Client gửi `purposeId=marketing` khi chỉ được phép xử lý thông báo | Không được cấp dữ liệu |
| Giả mạo mục đích | Tự sửa purpose trong request header | Không tạo thêm quyền vì purpose không được tin từ client |
| Dùng cho dịch vụ khác | Notification service gửi danh sách email đến analytics ngoài phạm vi | Bị chặn hoặc đưa qua quy trình phê duyệt mục đích mới |
| Dataset tổng hợp | Thống kê số đơn theo ngày | Không cần xuất email hay số điện thoại |
| Thay đổi schema | Checkout thêm trường nhạy cảm mới | Kích hoạt rà soát mục đích và dữ liệu tối thiểu |
| Kết thúc mục đích | Đã hoàn tất công việc thông báo | Quyền sử dụng và bản sao theo mục đích được xử lý theo retention |
| Lỗi và quan sát | API xử lý yêu cầu sai mục đích | Audit ghi quyết định, không ghi payload nhạy cảm |

Chỉ số vận hành có thể gồm: tỷ lệ data asset/trường có mapping mục đích đã xác minh; số purpose không có owner; tỷ lệ API/pipeline thực thi ràng buộc; số trường được thu thập mà không có mục đích rõ; số lần chia sẻ bị chặn do sai mục đích; số đề nghị sử dụng thứ cấp chờ đánh giá; số bản sao chưa có retention gắn mục đích; thời gian cập nhật kiểm soát sau khi purpose thay đổi.

Một chỉ số “100% purpose đã khai báo” sẽ không đáng tin nếu hệ thống vẫn còn SDK thu thập tự động, event chứa trường thừa hoặc dữ liệu export không được kiểm soát. Đo cả **sự phù hợp giữa chính sách và luồng dữ liệu thật**.

## 12. Sai lầm phổ biến

- **Mục đích quá rộng.** Dùng “cải thiện dịch vụ” để bao trùm mọi dữ liệu và mọi nhóm xử lý.
- **Đánh đồng mục đích và căn cứ.** Có mục đích hợp lý chưa đủ chứng minh tất cả hoạt động đều được phép.
- **Thu thập trước, tìm mục đích sau.** Lưu cả trường thừa vì “sau này có thể cần”.
- **Một trường có nhiều mục đích nên ai cũng được đọc.** Quyền phải được xét theo actor, purpose, dữ liệu và ngữ cảnh.
- **Đổi mục đích bằng metadata đơn thuần.** Sửa `purpose_id` trong database không thay cho đánh giá và phê duyệt.
- **Chỉ kiểm soát tại API đầu vào.** Event, ETL, kho phân tích, CSV export và vendor có thể dùng lại dữ liệu ngoài phạm vi.
- **Cho rằng masking tự cho phép mục đích mới.** Dữ liệu đã che vẫn có thể là dữ liệu cá nhân hoặc có nguy cơ tái nhận diện.
- **Không có mốc kết thúc.** Dữ liệu và bản sao tiếp tục được giữ chỉ vì từng phục vụ một mục đích hợp lệ.
- **Dùng thông tin mục đích do client tự khai như bằng chứng ủy quyền.** Cần ngữ cảnh đáng tin và policy enforcement.
- **Không rà soát khi thay đổi chức năng.** Thêm trường, SDK, nhà cung cấp hoặc tính năng mới mà vẫn dùng mô tả và phê duyệt cũ.

## 13. Bài tập áp dụng

**Bối cảnh:** Một ứng dụng đặt lịch hẹn thu họ tên, email, số điện thoại, ngày hẹn, nội dung ghi chú tự do và địa chỉ IP. Ứng dụng có dịch vụ gửi thông báo, dashboard thống kê, log giám sát và nhà cung cấp gửi tin nhắn. Nhóm sản phẩm mô tả mục đích chung là “cải thiện hoạt động đặt lịch”.

Hãy thực hiện:

1. Viết lại thành ít nhất ba **specified purposes** riêng biệt có kết quả rõ ràng; ví dụ xác nhận lịch, xử lý thay đổi lịch và thống kê số lượng lịch theo ngày.
2. Với mỗi mục đích, chọn các trường thật sự cần và giải thích vì sao loại bỏ các trường còn lại.
3. Xác định consumer, nguồn thu thập, điều kiện xử lý cần kiểm tra và mốc kết thúc của từng mục đích.
4. Đề xuất một bản ghi `purpose_id` và các trường registry tối thiểu cho mục đích gửi thông báo lịch hẹn.
5. Khi nhóm phân tích yêu cầu dùng ghi chú tự do để dự đoán hành vi người dùng, cần đánh giá lại những yếu tố nào?
6. Thiết kế ba kiểm thử bảo đảm dịch vụ thông báo, dashboard và log không vượt phạm vi xử lý đã duyệt.

**Gợi ý:** Nên tách `appointment_confirmation`, `appointment_change_notification` và `appointment_daily_aggregate`. Dashboard thống kê thường chỉ cần ngày và số lượng lịch, không cần nội dung ghi chú hoặc email gốc. Địa chỉ IP trong log cần có mục đích và retention riêng. Với ghi chú tự do, phải xem xét khả năng xuất hiện thông tin nhạy cảm ngoài dự kiến; không mặc định cho phép đưa nó vào mô hình phân tích. Những mục đích tiếp thị hoặc dự đoán cần quy trình xét duyệt và kiểm soát tương ứng trước khi dùng dữ liệu.

**Ghi nhớ:** *Specified purpose* là mô tả **cụ thể, có thể kiểm tra** về lý do và kết quả của việc xử lý dữ liệu. Khi liên kết mục đích đã duyệt với nguồn thu thập, trường dữ liệu, người nhận, quyền truy cập, masking, retention và xóa, tổ chức có thể thực thi nguyên tắc tối thiểu hóa trong suốt vòng đời. Mục đích mới phải được đánh giá theo điều kiện áp dụng trước khi tái sử dụng dữ liệu.
