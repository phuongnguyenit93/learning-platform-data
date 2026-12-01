# Optional field review: Rà soát trường tùy chọn để tối thiểu hóa dữ liệu thu thập

> **Chương:** Data minimization thu thập  
> **Phạm vi:** Xác định trường dữ liệu nào thực sự cần được yêu cầu, nhận, lưu hoặc chuyển tiếp trong từng tác vụ; quản trị các trường được gọi là “tùy chọn” trên form, API, database, event, log, analytics và môi trường kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **optional field review** và phân biệt “không bắt buộc nhập” với “có mục đích xử lý chính đáng và cần thu thập”.
2. Rà soát một trường tùy chọn theo **mục đích cụ thể, mức độ cần thiết, độ chi tiết tối thiểu, người nhận, tác động riêng tư và vòng đời**.
3. Phân biệt **required, optional, conditionally required, derived, prohibited**; tránh tình trạng UI ghi “không bắt buộc” nhưng backend hay quy trình lại buộc nhập ngầm.
4. Xây dựng **field inventory** và ma trận mục đích–trường–điều kiện thu thập–độ chi tiết–retention; xử lý các trường free text, file upload và metadata nhạy cảm.
5. Thiết kế form và API để **không nhận, không lưu và không phát tán trường không cần thiết**, bao gồm kiểm soát trường không nằm trong schema.
6. Xử lý đúng khác biệt giữa **không gửi field, null, chuỗi rỗng, false, giá trị đã có** trong API tạo mới/cập nhật.
7. Liên kết review với nhãn phân loại, masking, authorization, event, log, cache, backup, data warehouse, dữ liệu test và xóa dữ liệu.
8. Thiết kế quy trình phê duyệt thay đổi và kiểm thử end-to-end, theo dõi hiệu quả mà không biến đo lường thành nguồn thu thập thêm dữ liệu cá nhân.

## 1. Optional field review là gì?

**Optional field review** là hoạt động xem xét những trường dữ liệu **không bắt buộc để hoàn thành một tác vụ trong mọi trường hợp**, nhằm quyết định:

- Trường có **thực sự cần được thu thập** trong một mục đích xác định không?
- Nếu cần trong một số trường hợp, **điều kiện kích hoạt** là gì?
- Có thể thay bằng **dữ liệu ít chi tiết hơn, giá trị suy ra, lựa chọn có giới hạn hoặc xử lý tạm thời** không?
- Ai được xem hoặc chuyển tiếp giá trị, cần giữ đến khi nào?
- Hệ thống cần làm gì khi người dùng **bỏ qua, từ chối cung cấp hoặc xóa** giá trị đó?

Nói “tùy chọn” chỉ mô tả một đặc tính của giao diện hoặc hợp đồng đầu vào. Nó **không chứng minh** rằng dữ liệu nên được thu thập, dùng cho mục đích khác hoặc giữ vô thời hạn.

Ví dụ: form tạo tài khoản có trường **ngày sinh** ghi “không bắt buộc”, được mô tả là phục vụ cá nhân hóa. Nếu tính năng hiện tại không dùng ngày sinh, trường đó có thể là **unnecessary collection** dù người dùng không bị ép nhập. Lựa chọn ưu tiên có thể là **bỏ trường khỏi form và API**, thay vì giữ lại chỉ vì backend đã có cột.

### 1.1. Tối thiểu hóa bắt đầu trước nút “Gửi”

Các hệ thống thường nghĩ tới masking hoặc encryption **sau khi dữ liệu đã thu thập**. Nhưng với trường không cần, giải pháp mạnh hơn là:

1. Không hiển thị câu hỏi.
2. Không yêu cầu client gửi field.
3. Không cho backend tự do nhận các trường thêm.
4. Không lưu field trong record, log hay queue.
5. Không truyền sang consumer hoặc nhà cung cấp không cần.
6. Đối soát và xử lý dữ liệu cũ còn tồn tại nếu chức năng đã loại trường.

Đó là khác biệt giữa **giảm dữ liệu ở đầu nguồn** và **bảo vệ dữ liệu đã lỡ thu**.

## 2. “Optional” không đồng nghĩa với “cần thiết”

| Phát biểu | Điều thật sự được bảo đảm | Điều chưa được bảo đảm |
| --- | --- | --- |
| “Trường không bắt buộc” | Có thể bỏ qua trên một màn hình được thiết kế đúng | Có lý do thu thập và mục đích hợp lệ |
| “Người dùng tự nhập” | Người dùng có hành động cung cấp giá trị | Có căn cứ xử lý cho mọi cách dùng hoặc bên nhận |
| “Đã mã hóa” | Có một biện pháp bảo vệ dữ liệu lưu/truyền | Dữ liệu cần thu thập hoặc cần giữ |
| “Chỉ dùng nội bộ” | Có thể có phạm vi xử lý hạn chế | Mọi nhân viên đều cần xem hoặc có quyền |
| “Có cột trong database” | Thiết kế lưu trữ từng hỗ trợ trường đó | Tính năng hiện tại còn cần trường |
| “Có thể hữu ích trong tương lai” | Một giả thuyết về use case sau này | Mục đích hiện tại, điều kiện và thời hạn xử lý |
| “Có nút bỏ qua” | Có thể không nhập tại thời điểm đó | Không có ép buộc gián tiếp ở bước sau |
| “Chúng tôi chỉ giữ để phân tích” | Có mô tả mục đích chung | Tập trường, mức chi tiết, người nhận và kiểm soát là phù hợp |

**Câu hỏi quyết định:** Nếu trường không được cung cấp, mục đích hiện tại **không thể thực hiện** hay chỉ cần **một thiết kế khác ít dữ liệu hơn**?

Nếu thực sự không cần, nên **loại khỏi đường thu thập**. Nếu chỉ cần ở một nhánh, nên **thu thập có điều kiện** thay vì hiển thị/nhận mặc định cho tất cả.

## 3. Đặt trường trong hệ thống phân loại năm trạng thái

Để review rõ hơn, mỗi field tại một mục đích cụ thể có thể có một trạng thái:

| Trạng thái | Định nghĩa vận hành | Ví dụ minh họa |
| --- | --- | --- |
| **Required** | Bắt buộc cho tất cả trường hợp hợp lệ của tác vụ | Mã sản phẩm khi đặt một sản phẩm cụ thể |
| **Optional** | Có thể hỗ trợ một tiện ích rõ ràng nhưng tác vụ vẫn hoàn thành khi thiếu | Lời nhắn cho người nhận quà, nếu có tính năng gửi lời nhắn |
| **Conditionally required** | Chỉ cần khi điều kiện nghiệp vụ đã xác nhận xuất hiện | Số căn hộ khi chọn hình thức giao tới tòa nhà cần thông tin này |
| **Derived / lookup** | Không cần hỏi người dùng vì có thể lấy từ nguồn được phép hoặc suy ra vừa đủ | Mã vùng phục vụ tính phí từ địa điểm giao đã nhập |
| **Do not collect** | Không có mục đích hiện tại đủ rõ hoặc tác hại vượt nhu cầu | Ngày sinh trong một tính năng chỉ gửi xác nhận đơn hàng |

Một trường có thể **Required ở workflow A, Optional ở workflow B và Prohibited ở workflow C**. Vì vậy trạng thái review phải gắn **purpose + action + loại đối tượng + điều kiện**, không chỉ gắn cố định vào tên cột.

### 3.1. Thêm trạng thái “pending review”

Nếu owner chưa đưa được bằng chứng về tính cần thiết, có thể gắn **needs_review** trong metadata và **không triển khai đường thu thập mới** cho tới khi làm rõ. Đừng tự biến “chưa rõ” thành “optional” để giữ field mặc định.

## 4. Bốn lớp optional thường bị nhầm

Một trường có thể tùy chọn ở một lớp nhưng bắt buộc hoặc vẫn bị thu âm thầm ở lớp khác.

| Lớp | Câu hỏi kiểm tra | Lỗi điển hình |
| --- | --- | --- |
| **UI / UX** | Người dùng có thật sự bỏ qua được không? | Có dấu “không bắt buộc” nhưng nút Tiếp tục vẫn lỗi |
| **API / request contract** | Server có chấp nhận thiếu trường không? | JSON validator vẫn require trường đã bỏ ở UI |
| **Business logic** | Tác vụ có hoạt động khi giá trị thiếu không? | Service tự gọi API khác và lấy thêm dữ liệu không cần |
| **Storage / downstream** | Thiếu trường có tạo giá trị mặc định hoặc bản sao không? | ORM ghi chuỗi rỗng, log request hoặc ETL tự bổ sung |

Ví dụ: UI cho phép bỏ trống **số điện thoại phụ**, nhưng backend gán bằng số điện thoại chính, rồi đưa cả hai trường vào event. Khi đó hệ thống đã **tạo và nhân bản một field giả như đã được cung cấp**, dù người dùng không nhập.

Review phải theo dõi **hành vi end-to-end**, không chỉ nhãn “Optional” trên form.

## 5. Lập field inventory trước khi đánh giá

Danh sách các trường cần thu thập có thể xuất hiện trong form, request DTO, database schema, file upload, biểu mẫu giấy, webhook, SDK hoặc hệ thống nhà cung cấp. Inventory nên được lập từ **luồng thực tế**.

| Thuộc tính inventory | Ý nghĩa |
| --- | --- |
| Field ID + path | Định danh ổn định, ví dụ profile.optional_birthday |
| Entry point | Form, API, mobile SDK, webhook, OCR, import |
| Data category | Liên hệ, tài chính, định danh, sức khỏe, vị trí, free text |
| Classification | Nhãn nhạy cảm theo taxonomy được duyệt |
| Processing purpose | Mục đích cụ thể đang nhận field |
| Field state | Required, optional, conditional, derived, do_not_collect |
| Trigger | Điều kiện xuất hiện, được xác minh từ nguồn nào |
| Necessity rationale | Vì sao không thể dùng trường ít chi tiết hơn |
| Data precision | Chính xác tới ngày, tháng, vùng, cờ trạng thái hay chi tiết khác |
| Source/actor | Ai cung cấp; dữ liệu có từ nguồn khác được phép không |
| Recipient | Service, role, đối tác nào thật sự cần |
| Storage/copies | Database, cache, event, log, analytics, backup, test |
| Retention rule | Mốc bắt đầu/kết thúc và ngoại lệ đã duyệt |
| Review owner | Ai xác nhận quyết định và khi nào rà soát lại |
| Evidence | Test, metric tổng hợp hoặc hồ sơ nhu cầu cụ thể |

Không cần đính kèm giá trị thật của người dùng vào inventory. **Metadata của trường và bằng chứng mô tả** thường đủ để giải thích thiết kế.

### 5.1. Đường dữ liệu cần được vẽ

~~~mermaid
flowchart TD
    U[Form hoặc client] --> A[API ingress: purpose và allowlist]
    A --> B{Field cần cho tác vụ hiện tại?}
    B -->|Không| C[Không nhận hoặc loại khỏi xử lý]
    B -->|Có điều kiện| D[Kiểm tra điều kiện đáng tin]
    B -->|Có| E[Validate và giảm chi tiết]
    D -->|Đủ điều kiện| E
    D -->|Không| C
    E --> F[Service nghiệp vụ]
    F --> G[(Storage có phạm vi và vòng đời)]
    F --> H[Consumer nhận subset được phép]
    F --> I[Log/metrics chỉ metadata vận hành]
    G --> J[Retention, xóa và kiểm tra bản sao]
~~~

Luồng này là mô hình thiết kế, không phải một sản phẩm tự động bảo đảm chính sách. Đặc biệt, bước **Không nhận hoặc loại khỏi xử lý** cần có quyết định rõ cho request thừa: từ chối hoặc lọc có kiểm soát, tránh im lặng lưu ở tầng logging.

## 6. Ma trận field–purpose–necessity

Giả sử nền tảng đặt hàng có các chức năng tạo tài khoản, giao hàng, giao quà và báo cáo vận hành:

| Field | Purpose cụ thể | Trạng thái đề xuất | Lý do và giới hạn |
| --- | --- | --- | --- |
| Mã tài khoản | Xác định tài khoản trong hệ thống | Required hoặc do hệ thống sinh | Không cần hỏi người dùng mã tự sinh |
| Email liên hệ | Gửi thông báo theo kênh email đã chọn | Conditional | Không bắt mọi người khai email khi đã có kênh hợp lệ khác |
| Địa chỉ nhận hàng | Giao tới địa điểm đã chọn | Conditional | Chỉ cho giao tận nơi, không dùng cho nhận tại điểm lấy hàng |
| Số căn hộ | Xác định điểm giao trong tòa nhà | Conditional/Optional tùy quy trình | Không hỏi ở mọi địa chỉ; cân nhắc một trường bổ sung ngắn |
| Ghi chú giao hàng | Chỉ dẫn đặc biệt cho chuyến giao | Optional có phạm vi | Tránh nhập thông tin thẻ, dữ liệu sức khỏe và bí mật |
| Ngày sinh chính xác | Gửi trạng thái đơn hàng | Do not collect | Không có nhu cầu cho nhiệm vụ này |
| Mã khu vực | Báo cáo đơn theo vùng | Derived/aggregated | Không cần giữ địa chỉ gốc ở warehouse |
| Lời nhắn tặng quà | In thiệp quà | Optional khi chọn gửi quà | Thời gian giữ và recipient riêng |
| Số liên hệ khác | Giao nhận trong tình huống đặc biệt | Conditional cần review | Không yêu cầu toàn bộ người dùng “để dự phòng” |

Bảng là ví dụ thiết kế, không phải chính sách áp dụng cho mọi sản phẩm. Một dịch vụ có các nghĩa vụ định danh hoặc yêu cầu an toàn riêng có thể phải thu thêm trường, nhưng cần **nguồn nhu cầu, điều kiện và quyền** rõ ràng.

### 6.1. Ma trận không chỉ liệt kê tên

Đối với từng field, nên có **output của review**: Keep, Make conditional, Derive, Reduce precision, Split purpose, Remove, hoặc Needs evidence. Một field có thể được **giữ cho một workflow** và **loại khỏi workflow khác**. Đừng để kết luận “Keep” trở thành quyền dùng mọi nơi.

## 7. Cách đánh giá mức độ cần thiết của field

Một bộ câu hỏi có cấu trúc:

1. **Mục đích:** Trường phục vụ chức năng đang có nào? Mục tiêu có thể diễn đạt rõ và kiểm chứng không?
2. **Tính cần:** Nếu bỏ field, thao tác có còn hoàn tất đúng không? Trường có bắt buộc trong mọi ca hay chỉ một nhánh?
3. **Phương án ít dữ liệu hơn:** Có thể dùng cờ trạng thái, nhóm tuổi, mã vùng, mã tham chiếu, số đếm hoặc dữ liệu đã được xác minh không?
4. **Nguồn:** Có cần hỏi người dùng hay có thể lấy từ nguồn đã được phép và phù hợp? Việc lấy từ nguồn khác cũng là xử lý dữ liệu cần đánh giá.
5. **Mức chi tiết:** Có thật sự cần giá trị ngày/tháng/năm hay chỉ một khoảng? Cần vị trí chính xác hay mã khu vực?
6. **Rủi ro:** Field là dữ liệu cá nhân, sức khỏe, định danh, tài chính, vị trí hay text tự do? Tác động khi bị lộ/sai là gì?
7. **Người nhận:** Ai cần dữ liệu thô; bên nào chỉ cần kết quả dẫn xuất?
8. **Vòng đời:** Có sự kiện kết thúc, thời hạn và cơ chế xóa được phê duyệt không?
9. **Trải nghiệm:** Người dùng có thể bỏ qua một cách thực chất, không bị điều hướng gây hiểu lầm không?
10. **Bằng chứng:** Dữ liệu đã được sử dụng trong chức năng hiện tại hay chỉ là giả thuyết “có thể dùng sau này”?

Nếu không trả lời được **mục đích, mức cần và nơi nhận**, nên xem xét **không thu thập** cho tới khi review hoàn tất. Với chức năng an toàn hoặc nghĩa vụ lưu cụ thể, phải đánh giá với chủ trách nhiệm thay vì xóa mù quáng.

### 7.1. Không dùng completion rate làm thước đo duy nhất

Tỷ lệ người dùng nhập trường cao có thể do UI đặt trường nổi bật, ngôn ngữ mơ hồ, auto-fill hoặc hiểu nhầm thành bắt buộc. Điều này **không chứng minh trường cần thiết**. Tỷ lệ điền thấp cũng chưa đủ để xóa một field chỉ cần cho nhóm người đặc thù.

Phải kết hợp dữ liệu định lượng **đã tổng hợp** với yêu cầu nghiệp vụ và đánh giá tác động.

## 8. Quyết định tối thiểu hóa: loại, giảm, hỏi đúng lúc

Các phương án không chỉ là “required” hoặc “optional”:

| Quyết định | Khi áp dụng | Kiểm tra quan trọng |
| --- | --- | --- |
| **Remove field** | Không còn mục đích đủ rõ | Xóa khỏi UI, DTO, collector và downstream; xử lý dữ liệu lịch sử |
| **Collect on demand** | Chỉ cần tại một bước cụ thể | Không thu trước khi workflow kích hoạt |
| **Conditionally required** | Một nhánh cần để hoàn thành công việc | Điều kiện server có thể xác minh, tránh ép cả nhóm còn lại |
| **Reduce precision** | Chỉ cần thông tin thô/nhóm | Kiểm tra độ chính xác còn đủ dùng và rủi ro liên kết |
| **Derive** | Có thể tính từ thông tin đã được phép dùng | Không tự thu thêm từ bên thứ ba chỉ để “giảm số ô” |
| **Use temporary data** | Chỉ cần xử lý trong phiên/tác vụ | TTL, bộ nhớ/cache, cleanup kể cả đường lỗi |
| **Use one-time verification result** | Bên nhận chỉ cần biết điều kiện đã đạt | Không truyền hoặc giữ bằng chứng gốc ngoài yêu cầu |
| **Split contract** | Nhiều mục đích cần các tập trường khác nhau | API/event/DTO theo use case, không serialize nguyên entity |
| **Review exception** | Nhu cầu đặc biệt hoặc nghĩa vụ riêng | Owner, phạm vi, lý do, thời hạn và đánh giá lại |

Một cách giảm điển hình là **thu thập theo tiến trình** (*progressive collection*): chỉ hỏi dữ liệu khi người dùng đi vào nhánh cần, thay vì yêu cầu toàn bộ hồ sơ ngay khi đăng ký.

## 9. Field bắt buộc có điều kiện: Thiết kế đúng điều kiện

Ví dụ trang đặt đơn có hai phương thức: nhận tại điểm lấy hàng hoặc giao tận nơi.

- Nhận tại điểm lấy hàng: **pickupPointRef** là thông tin cần; **deliveryAddress** không được yêu cầu.
- Giao tận nơi: **deliveryAddress** có thể cần, với độ chi tiết tùy tuyến vận chuyển.
- **apartmentUnit** chỉ cần ở một số loại địa chỉ hoặc tình huống cụ thể; không nên suy đoán bắt buộc cho tất cả.
- **deliveryNote** là trường tự do thực sự có thể bỏ qua.

Một hợp đồng minh họa:

~~~json
{
  "orderRef": "ORDER-DEMO-024",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "PICKUP-DEMO-03"
}
~~~

Đối với nhánh giao tận nơi, payload khác:

~~~json
{
  "orderRef": "ORDER-DEMO-025",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "DEMO-ADDRESS"
  }
}
~~~

Các giá trị đều giả. Một nhánh không nên chứa trường của nhánh khác chỉ vì DTO dùng chung; backend phải xác thực điều kiện và hợp đồng dữ liệu.

### 9.1. Tránh điều kiện chỉ tồn tại ở client

Nếu UI ẩn deliveryAddress khi người dùng chọn PICKUP nhưng API vẫn nhận field này, một script có thể gửi thừa dữ liệu. Server phải tự xác minh **fulfillmentMode và trạng thái đơn** từ quy trình tin cậy.

Nếu quy định một trường chỉ được thu thập sau khi một bước đã được duyệt, backend cần có trạng thái và điều kiện tương ứng, không tin cờ tự do như **extraDataNeeded=true** do client gửi.

## 10. Kiểm soát schema và unknown fields ở API

**Không nhận trường ngoài hợp đồng** là một biện pháp giảm dữ liệu quan trọng. Nhiều framework cho phép deserialize JSON với các field không khai báo rồi bỏ qua, hoặc mapping một request object rộng làm dữ liệu đi sâu vào ứng dụng.

### 10.1. JSON Schema minh họa cho hai nhánh

Ví dụ theo JSON Schema Draft 2020-12, mô tả một yêu cầu tạo phương thức hoàn tất đơn:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderRef", "fulfillmentMode"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 1
    },
    "fulfillmentMode": {
      "enum": ["PICKUP", "DELIVERY"]
    },
    "pickupPointRef": {
      "type": "string",
      "minLength": 1
    },
    "deliveryAddress": {
      "type": "object",
      "required": ["regionCode", "streetDetail"],
      "properties": {
        "regionCode": {"type": "string"},
        "streetDetail": {"type": "string"},
        "apartmentUnit": {"type": "string", "maxLength": 40}
      },
      "additionalProperties": false
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 240
    }
  },
  "allOf": [
    {
      "if": {"properties": {"fulfillmentMode": {"const": "PICKUP"}}},
      "then": {
        "required": ["pickupPointRef"],
        "not": {"required": ["deliveryAddress"]}
      }
    },
    {
      "if": {"properties": {"fulfillmentMode": {"const": "DELIVERY"}}},
      "then": {
        "required": ["deliveryAddress"],
        "not": {"required": ["pickupPointRef"]}
      }
    }
  ],
  "additionalProperties": false
}
~~~

Đây là ví dụ hợp đồng, không bao gồm mọi rule xác thực nghiệp vụ. Server vẫn phải kiểm tra quyền đối với **orderRef, pickupPointRef**, khả năng chọn phương thức và địa chỉ được phép sử dụng.

**Điểm kỹ thuật:** Schema có thể cho phép deliveryNote ở cả hai nhánh; việc field có cần xuất hiện trong từng workflow cụ thể hay không phải tiếp tục được đánh giá. Nếu chỉ hợp lệ ở một nhánh, cần bổ sung điều kiện. Giới hạn độ dài giảm dữ liệu nhập quá mức nhưng **không tự bảo đảm text không chứa dữ liệu nhạy cảm**.

### 10.2. Reject hay strip unknown fields?

Hai cách đều có ứng dụng, nhưng không được im lặng để dữ liệu ngoài schema lan sang log và queue.

- **Reject (khuyến nghị khi hợp đồng ổn định):** trả lỗi chung, không phản chiếu raw field/value; phát hiện client vi phạm hợp đồng sớm.
- **Strip có kiểm soát:** dùng ở ranh giới tương thích khi đã đánh giá, loại field trước business logic/logging và ghi metadata tối thiểu về sai lệch.
- **Không nên:** nhận object bất kỳ, tự lưu dưới dạng JSONB, gửi tới event rồi mới lọc ở dashboard.

Cần cân nhắc tương thích phiên bản và tiến trình rollout, nhưng mục tiêu phải là **không tạo bản sao không được duyệt**.

## 11. Optional khác null, empty, false và missing

Những giá trị này có thể mang ý nghĩa khác nhau:

| Trạng thái | Ví dụ JSON | Khả năng diễn giải |
| --- | --- | --- |
| **Omitted / missing** | Không có key deliveryNote | Người dùng không gửi field |
| **Explicit null** | "deliveryNote": null | Có thể là yêu cầu xóa giá trị hoặc “chưa biết”, tùy contract |
| **Empty string** | "deliveryNote": "" | Có thể là cố ý để trống hoặc lỗi mapping |
| **Whitespace-only** | "deliveryNote": "   " | Thường nên chuẩn hóa và kiểm tra trước khi lưu |
| **False** | "wantsUpdates": false | Giá trị boolean hợp lệ, khác với chưa được hỏi |
| **Zero** | "quantity": 0 | Có thể hợp lệ hoặc không tùy nghiệp vụ, không đồng nghĩa thiếu |
| **Existing stored value** | Database đã có deliveryNote | Quy tắc cập nhật phải quyết định giữ/xóa |

Không nên dùng logic **if value** để phát hiện “có dữ liệu” vì **false** và **0** là giá trị thật. Cần phân biệt **field presence** với **value**, nhất là khi dùng PATCH, các DTO nullable và ORM.

### 11.1. Tạo mới và cập nhật khác nhau

Với POST tạo mới, field optional bị bỏ qua có thể nghĩa là **không thu thập**. Với PATCH cập nhật, bỏ field thường nghĩa là **không thay đổi**; gửi null có thể nghĩa là **xóa** nếu contract quy định vậy. Với PUT thay thế toàn phần, quy tắc có thể khác.

**Ví dụ giả mã cho PATCH:**

~~~text
function patchDeliveryNote(actor, orderRef, jsonPatchBody):
    authorize(actor, "update_delivery_note", orderRef)

    if not hasOwnField(jsonPatchBody, "deliveryNote"):
        return NO_CHANGE

    value = jsonPatchBody["deliveryNote"]

    if value is null:
        deleteExistingNoteForOrder(orderRef)
        return NOTE_REMOVED

    if not isString(value):
        return INVALID_INPUT

    normalized = normalizeLimitedText(value)
    if normalized is empty:
        deleteExistingNoteForOrder(orderRef)
        return NOTE_REMOVED

    enforceFieldPurposeAndLength(normalized, orderRef)
    storeOnlyApprovedNote(normalized)
    return NOTE_UPDATED

# Không log nguyên giá trị khi validate lỗi.
# Không mặc định null và missing có cùng nghĩa trong mọi API.
~~~

Quy tắc xóa giá trị cần cập nhật các bản sao liên quan trong phạm vi được quản lý, theo chính sách retention và những ngoại lệ được phê duyệt. Không tự xóa dữ liệu có nghĩa vụ giữ khi chưa kiểm tra điều kiện.

## 12. UX của trường tùy chọn: Thực chất, dễ hiểu, không gây ép buộc

“Optional” trên màn hình chỉ có ý nghĩa khi người dùng thật sự có thể hoàn thành thao tác mà không cung cấp trường đó.

Các tiêu chí:

1. **Nhãn rõ:** mô tả field dùng để làm gì và vì sao hỏi trong nhánh hiện tại.
2. **Bỏ qua được:** không có validation ẩn làm nút tiếp tục bị khóa.
3. **Không hạ chất lượng cốt lõi vô lý:** người không điền vẫn hoàn thành chức năng chính.
4. **Giá trị mặc định phù hợp:** không tự điền dữ liệu giả vào ô optional để đáp ứng validator.
5. **Không đánh đồng với đồng ý:** cho phép một trường optional không đồng nghĩa với quyền sử dụng cho mọi mục đích khác.
6. **Không dùng thủ thuật thúc ép:** tránh mô tả gây lo sợ hoặc khẳng định sai rằng mọi field đều cần cho an toàn.
7. **Khả năng tiếp cận:** người dùng sử dụng trình đọc màn hình và thiết bị hỗ trợ vẫn biết trường nào cần/không cần.
8. **Khi bỏ qua:** thông báo lỗi và email xác nhận không yêu cầu nhập bổ sung nếu tác vụ không cần.

Ví dụ microcopy phù hợp cho nhánh gửi quà: **“Lời nhắn trên thiệp (không bắt buộc). Chỉ dùng để in kèm quà trong đơn này.”** Tránh câu chung chung như “Điền thêm để có trải nghiệm tốt hơn” khi thực tế không có tính năng cụ thể.

### 12.1. Tùy chọn không đồng nghĩa với consent

Một field optional có thể được cung cấp cho mục đích giao dịch rõ ràng, nhưng **không tự động trở thành sự đồng ý** cho tiếp thị, chia sẻ thêm hoặc dùng để huấn luyện mô hình. Khi việc xử lý phụ thuộc một điều kiện pháp lý hoặc cơ chế đồng ý cụ thể, phải được thiết kế và đánh giá riêng theo khuôn khổ áp dụng.

Không suy ra nghĩa vụ hoặc ngoại lệ pháp lý chỉ từ label **optional**.

## 13. Free text: “Tùy chọn” nhưng rủi ro cao

Các trường như **deliveryNote, supportMessage, giftMessage, otherDetails** cho phép người dùng nhập bất kỳ thông tin nào, kể cả số định danh, chi tiết sức khỏe, thông tin thẻ, mật khẩu hoặc dữ liệu của bên thứ ba.

Rủi ro gồm:

- Vượt ngoài mục đích của form;
- Tạo dữ liệu nhạy cảm mà hệ thống không dự đoán được từ schema;
- Chép nguyên text vào log, ticket, email, event hoặc analytics;
- Độ dài và phạm vi sử dụng không được giới hạn;
- Khó phân loại và xóa vì text nằm trong nhiều bản sao.

### 13.1. Thiết kế giảm rủi ro

- Chuyển thành **lựa chọn có cấu trúc** khi có thể: “gọi khi tới”, “để ở quầy”, “liên hệ người nhận”.
- Chỉ cho text tự do khi tùy chọn cấu trúc không đủ cho nhu cầu hợp lệ.
- Giới hạn độ dài và mô tả rõ không nhập thông tin tài chính, sức khỏe hay mật khẩu nếu không cần.
- Chỉ đưa text tới consumer thực sự cần; nhân viên hỗ trợ có thể chỉ thấy loại yêu cầu.
- Áp chính sách phân loại phù hợp nội dung và ngữ cảnh; scanner có thể có false negatives.
- Không ghi raw text vào log khi lỗi validation.
- Đặt thời hạn theo nhiệm vụ; không giữ lời nhắn giao hàng vô hạn trong hồ sơ khách.
- Không tự sử dụng free text làm dữ liệu huấn luyện hoặc phân tích hành vi ngoài mục đích đã được đánh giá.

### 13.2. Không xem lọc regex là bảo đảm đủ

Regex có thể tìm một số chuỗi số điện thoại nhưng không phát hiện mọi dữ liệu nhạy cảm, nhất là khi viết tắt, sai chính tả hoặc đa ngôn ngữ. Quan trọng nhất là **hạn chế việc cần tới free text và kiểm soát đường nhận/đường gửi**, thay vì tự tuyên bố “text đã an toàn” sau một lần scan.

## 14. File upload, ảnh và OCR dưới góc optional field

Một trường tải tài liệu “tùy chọn” có thể thu **nhiều dữ liệu hơn mọi trường text cộng lại**: pixel, mặt người, chữ ký, giấy tờ, metadata/EXIF, QR code, thumbnail và bản OCR dễ tìm kiếm.

Trước khi thêm upload:

1. Mục đích nào thực sự yêu cầu **file gốc**, thay vì một mã tham chiếu hoặc xác nhận?
2. Có thể yêu cầu file **chỉ ở bước có điều kiện** không?
3. Cần trích xuất trường nào, có phải OCR toàn bộ ảnh không?
4. Có cần giữ ảnh gốc không, hay kết quả xác minh đủ?
5. Có dịch vụ xử lý file bên ngoài, object storage và file tạm nào?
6. Có cơ chế bảo vệ PDF/text layer, preview và metadata không?
7. Có kế hoạch dọn file sau thành công, lỗi, retry, review và restore không?

Một trường upload optional **không nên được đưa vào event và kho analytics mặc định**. Trường có thể cần cho một nhánh xác minh được duyệt, trong khi kết quả xác minh ít chi tiết đủ cho các bước khác.

## 15. Dữ liệu nhạy cảm, nhóm dễ bị ảnh hưởng và tính cần thiết

Trường optional có thể liên quan thông tin sức khỏe, sinh trắc học, định danh, vị trí, trẻ em, hoàn cảnh gia đình hoặc người cần được bảo vệ. Độ nhạy cảm không phụ thuộc vào việc UI có dấu sao hay không.

| Ví dụ field | Câu hỏi cần review | Hướng giảm dữ liệu |
| --- | --- | --- |
| Ngày sinh | Cần ngày chính xác hay chỉ điều kiện độ tuổi? | Kết quả đủ tuổi hoặc khoảng tuổi nếu phù hợp |
| Địa chỉ chính xác | Chức năng cần tọa độ/địa chỉ hay chỉ khu vực? | Mã vùng hoặc điểm hẹn khi đủ |
| Thông tin sức khỏe | Có ảnh hưởng trực tiếp đến nhiệm vụ hợp lệ? | Chỉ cảnh báo/cờ cần thiết, người nhận chuyên trách |
| Liên hệ khẩn cấp | Có nhu cầu/điều kiện rõ hay chỉ thu “phòng khi cần”? | Chỉ yêu cầu ở workflow được đánh giá |
| Ảnh giấy tờ | Có yêu cầu xác minh hợp lệ không? | Xử lý có điều kiện, trích trường tối thiểu |
| Mối quan hệ gia đình | Cần để xác định quyền trong quy trình cụ thể? | Lưu mã quyền/quan hệ đã xác minh thay vì chi tiết thừa |
| Thông tin nghề nghiệp | Có liên quan trực tiếp tác vụ không? | Loại bỏ nếu chỉ dự trữ cho phân tích tương lai |

Ở một chức năng an toàn, dữ liệu “tùy chọn” có thể **quan trọng với một nhóm người hoặc một thời điểm cụ thể**. Không xóa tự động chỉ vì ít người điền. Cần thiết kế **nhánh thu thập có điều kiện, khả năng truy cập khi cần và phương án dự phòng** phù hợp, do owner có chuyên môn xác nhận.

## 16. Khi giảm độ chi tiết thay cho bỏ field

Có những trường cần một **thuộc tính**, nhưng không cần toàn bộ giá trị nguyên bản:

| Nhu cầu | Dữ liệu gốc có thể quá mức | Dạng giảm chi tiết có thể đủ |
| --- | --- | --- |
| Kiểm tra điều kiện tuổi | Ngày, tháng, năm sinh | eligible = true/false theo quy trình phù hợp |
| Thống kê vùng đặt hàng | Địa chỉ giao hàng đầy đủ | Region code, số đơn theo kỳ |
| Hiển thị phương thức liên hệ | Email/số điện thoại nguyên | Giá trị masked một phần, kênh đã chọn |
| Xác nhận tài liệu đã được duyệt | File giấy tờ gốc | Mã trạng thái/verificationRef |
| Thống kê sử dụng dịch vụ | Dòng giao dịch có định danh | Số lượng tổng hợp có đánh giá nhóm nhỏ |
| Phân loại sở thích tại tác vụ | Danh sách hành vi chi tiết dài hạn | Lựa chọn hạn chế với thời hạn cụ thể |

**Không tự hạ nhãn** chỉ vì đã hash, tokenized hoặc aggregate: các dạng dẫn xuất vẫn có thể liên kết hoặc suy luận ngược. Giảm chi tiết là giải pháp thiết kế, cần kèm **đánh giá rủi ro và data lineage**.

## 17. API, database và schema migration khi loại field

Giả sử một field optional **birthDate** tồn tại trong profile dù không còn mục đích. Xóa ô nhập ở frontend **không đủ** nếu API vẫn nhận và database vẫn lưu dữ liệu cũ.

Các bước triển khai nên có:

1. Xác nhận owner đã phê duyệt **Remove** hoặc **Make conditional** cho đúng mục đích.
2. Cập nhật form và nội dung giải thích người dùng.
3. Đổi request contract, DTO và server-side validator; không nhận field ngoài use case.
4. Loại thao tác đọc/ghi field khỏi business logic không cần.
5. Cập nhật event mapping, GraphQL field, export, batch job và search index.
6. Đối soát bảng dữ liệu, backup, snapshot, cache, analytics và đối tác đã nhận.
7. Quyết định cách xử lý giá trị lịch sử theo retention/ngoại lệ được duyệt.
8. Triển khai tương thích phiên bản và giám sát client gửi field cũ mà không log giá trị.
9. Kiểm chứng không còn nguồn thu thập ngầm từ mobile SDK, webhook, import hoặc form cũ.

### 17.1. Không thực hiện DROP COLUMN mù quáng

Một cột có thể được dùng bởi quy trình hoặc nghĩa vụ cần giữ riêng, hoặc chưa thể xóa vật lý ngay do migration. Việc loại field khỏi **collection path** có thể thực hiện trước, còn xử lý dữ liệu tồn tại phải theo lịch, phụ thuộc và thẩm quyền đã xác minh.

Ví dụ SQL minh họa cho projection dữ liệu đặt hàng:

~~~sql
-- Chỉ lấy các trường phục vụ trạng thái đơn.
-- Tenant và actor phải được server xác thực và ràng buộc đúng quyền.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :order_ref;
~~~

Query này **không chọn** mọi trường trong hồ sơ khách rồi lọc ở frontend. Field-level projection giảm việc đưa dữ liệu thừa vào bộ nhớ, serializer và log; nhưng vẫn cần kiểm tra authorization theo bản ghi.

## 18. Event, log, analytics và telemetry có thể “thu lại” field đã bỏ

Một field không còn trên form vẫn có thể xuất hiện ở:

- **Application logs:** request body, error details, serialization toàn entity.
- **APM/tracing:** span attributes, baggage, HTTP capture.
- **Analytics SDK:** event properties hoặc user profile traits.
- **Event broker:** topic, retry, DLQ và replay lịch sử.
- **Data warehouse:** ETL từ bảng cũ, export và feature store.
- **Cache/session:** bản copy đối tượng người dùng.
- **Backup/archive:** snapshot phiên bản cũ.
- **Dev/test:** fixture từng copy production.

### 18.1. Telemetry không nên cần giá trị optional

Nếu muốn biết một field có hữu ích về UX hay không, metric tổng hợp như **form_step_completed** hoặc **optional_field_skipped** thường ít dữ liệu hơn việc gửi **giá trị field** vào analytics.

Ví dụ sự kiện đo hành vi với dữ liệu giả:

~~~json
{
  "eventType": "checkout.optional_field_skipped",
  "formStep": "DELIVERY_DETAILS",
  "fieldId": "deliveryNote",
  "schemaVersion": "v3"
}
~~~

Ngay cả sự kiện này vẫn cần xem mục đích đo lường, tần suất, ID liên kết và retention. **Đừng gắn value của field** vào sự kiện. Nếu chỉ cần tỷ lệ tổng hợp, không nhất thiết giữ lịch sử từng cá nhân.

### 18.2. Log tối thiểu cho validator

~~~json
{
  "event": "request.validation.failed",
  "operation": "CHECKOUT",
  "errorCategory": "UNKNOWN_FIELD",
  "schemaVersion": "v3",
  "correlationId": "CORR-DEMO-040"
}
~~~

Không echo nguyên body hoặc tên trường nhạy cảm do người dùng tự tạo vào log công khai. Correlation ID có thể liên kết tới một hồ sơ, nên audit/telemetry vẫn cần quyền và retention riêng.

## 19. Retention: Optional data không được tồn tại vô hạn

Một trường optional có thể hết cần sớm hơn phần hồ sơ bắt buộc. Ví dụ **deliveryNote** có ích trong chuyến giao; sau khi công việc kết thúc, việc giữ lại ghi chú nguyên bản có thể không còn mục đích. Trong khi đó bản ghi chứng từ bắt buộc có thể cần thời hạn riêng.

| Tài sản | Mục đích lưu | Cách quyết định vòng đời |
| --- | --- | --- |
| Giá trị optional trong record | Tính năng đang hoạt động | Xác định sự kiện kết thúc và quy tắc áp dụng |
| Cache/session | Đáp ứng request hoặc workflow ngắn | TTL và invalidation |
| File upload tạm | Trích xuất hoặc xác minh | Cleanup cả khi lỗi, retry, hủy |
| Event/DLQ | Truyền trạng thái, xử lý lỗi | Không mang field thừa; TTL và quyền |
| Analytics aggregate | Đo sử dụng theo mục đích | Giảm chi tiết, đánh giá nhóm nhỏ và hạn lưu |
| Export/download | Bản sao cho người nhận | Người nhận, hạn dùng, chính sách file |
| Backup/restore | Khôi phục hệ thống | Vòng đời backup và ngăn dữ liệu quá hạn tái sử dụng |
| Test snapshot | Kiểm thử có căn cứ | Ưu tiên synthetic, xử lý sau khi test kết thúc |

**Không đặt một thời hạn cố định cho tất cả các trường optional.** Thời hạn phải xuất phát từ mục đích, loại hồ sơ, nguồn nghĩa vụ áp dụng và các ngoại lệ hợp lệ.

### 19.1. Khi người dùng xóa giá trị optional

Nếu người dùng được phép xóa **deliveryNote**, backend cần xác định:

- Giá trị lưu hiện tại được xử lý hoặc xóa ở đâu?
- Có bản sao cache, file export, event hoặc warehouse nào?
- Có nghĩa vụ giữ một bản chứng từ hay bằng chứng riêng không?
- Khi restore backup cũ, có ngăn giá trị bị xóa xuất hiện trở lại không?
- Việc log thao tác xóa có thể lưu **metadata hành động** mà không chép lại nội dung note không?

Không tuyên bố “đã xóa toàn bộ mọi bản sao” nếu backup bất biến hoặc hệ thống đối tác chưa thể xử lý ngay.

## 20. Cơ chế policy-as-code cho optional field review

Một tổ chức có thể mô tả kết quả review thành metadata để lint schema và kiểm tra runtime. Ví dụ sau là **pseudo policy**, không phải định dạng bắt buộc của engine cụ thể.

~~~yaml
policy_id: optional_field_review
policy_version: 1
asset_scope: commerce.checkout
purpose_registry_ref: approved_checkout_purposes
fields:
  - path: fulfillmentMode
    category: transaction.setting
    collection_state: required
    allowed_purpose: order_fulfillment
  - path: pickupPointRef
    category: transaction.location_reference
    collection_state: conditional
    required_when: fulfillment_mode_pickup
    allowed_purpose: pickup_fulfillment
  - path: deliveryAddress
    category: personal.location.contact
    collection_state: conditional
    required_when: fulfillment_mode_delivery
    allowed_purpose: delivery_fulfillment
    recipients: [assigned_delivery_service]
    forbid_operational_log: true
  - path: deliveryNote
    category: free_text
    collection_state: optional
    allowed_purpose: active_delivery_instructions
    max_length: 240
    recipients: [assigned_delivery_service]
    retention_rule_ref: reviewed_delivery_note_lifecycle
    forbid_operational_log: true
  - path: birthDate
    category: personal.identity
    collection_state: do_not_collect
    reason: no_current_checkout_purpose
defaults:
  unknown_fields: reject
  unapproved_new_purpose: block_new_collection
  missing_policy_metadata: needs_review
governance:
  require_owner_approval_on_field_addition: true
  review_derived_and_secondary_copies: true
  require_runtime_test_on_change: true
~~~

Các thông tin **allowed_purpose** và **recipients** phải được liên kết với mục đích, actor và workflow đáng tin. **Không coi client tự khai purpose là căn cứ đủ**.

### 20.1. Rule cho field có điều kiện

~~~text
function evaluateCollection(actor, workflow, submittedFields):
    authorize(actor, workflow.action, workflow.resource)
    purpose = resolveApprovedPurposeFromServerWorkflow(workflow)
    rules = loadReviewedFieldPolicy(purpose, workflow.version)

    for (fieldName, value) in submittedFields:
        if fieldName not in rules.allowlistedFields:
            rejectRequestWithoutLoggingRawValue()

        rule = rules[fieldName]

        if rule.state == DO_NOT_COLLECT:
            rejectRequestWithoutLoggingRawValue()

        if rule.state == CONDITIONAL and not rule.conditionHolds(workflow):
            rejectOrRemoveFieldBeforeFurtherProcessing()

        validateTypeLengthAndValue(rule, value)

    for rule in rules.requiredFor(workflow):
        if not submittedFields.contains(rule.path):
            rejectWithSafeError()

    data = projectOnlyApprovedFields(submittedFields, rules)
    storeForApprovedPurposeAndRetention(data)
    publishOnlyConsumerSpecificPayloads(data)
    emitOperationalMetadataOnly()

# Chỉ minh họa các bước; phải xử lý nested objects,
# null vs missing, giới hạn upload, lỗi, race condition, retry.
~~~

**Quan trọng:** nếu raw request đã được gateway hoặc middleware ghi trước bước lọc, pseudo policy không bảo vệ được bản log đó. Cần cấu hình **ingress logging** theo hợp đồng tối giản ngay từ đầu.

## 21. Quy trình governance khi thêm hoặc sửa field tùy chọn

Một thay đổi nhỏ ở form có thể tạo hệ quả lớn ở dữ liệu. Cần review trước khi đưa field mới vào production.

~~~mermaid
flowchart TD
    A[Đề xuất thêm hoặc thay đổi field] --> B[Ghi mục đích, actor, điều kiện]
    B --> C[Kiểm tra mức cần và lựa chọn ít dữ liệu]
    C --> D{Có nhu cầu đã được xác minh?}
    D -->|Không| E[Loại đề xuất hoặc yêu cầu bằng chứng]
    D -->|Có| F[Phân loại nhãn và rủi ro]
    F --> G[Đánh giá UI, API, storage, recipient, retention]
    G --> H[Owner và chuyên trách duyệt nếu cần]
    H --> I[Cập nhật contract/policy/implementation]
    I --> J[Kiểm thử đường thường, lỗi và bản sao]
    J --> K{Pass?}
    K -->|Không| I
    K -->|Có| L[Phát hành và theo dõi]
    L --> M[Review lại theo trigger/định kỳ]
    M --> C
~~~

### 21.1. Những thay đổi cần kích hoạt review lại

- Một form mới dùng chung request DTO với field cũ.
- Một optional field chuyển thành required hoặc ngược lại.
- Một điều kiện mới làm field xuất hiện ở nhiều người dùng hơn.
- Thêm người nhận, CRM, đối tác vận chuyển hoặc hệ thống AI.
- Bắt đầu ghi các giá trị optional vào analytics/log.
- Đổi loại dữ liệu, độ chính xác, từ text ngắn sang upload ảnh.
- Quy trình nghiệp vụ kết thúc nhưng field tiếp tục lưu.
- Một trường chưa dùng từ lâu hoặc phát sinh nhiều dữ liệu nhạy cảm ngoài dự kiến.
- Thay đổi retention, quyền của người dùng hoặc quy trình xóa.

Không cần đặt một chu kỳ cứng không có căn cứ; tổ chức nên dựa vào thay đổi hệ thống, tác động và lịch rà soát được phê duyệt.

## 22. Đánh giá bằng chứng và đo hiệu quả

Bằng chứng nên giúp trả lời **có thật sự cần field hay không**, tránh tạo cơ sở dữ liệu mới chứa giá trị optional.

| Metric hoặc bằng chứng | Giá trị với review | Giới hạn |
| --- | --- | --- |
| Tỷ lệ bỏ qua field | Tín hiệu về hành vi và độ rõ của UI | Không đủ để kết luận field vô dụng |
| Tỷ lệ tác vụ vẫn hoàn tất khi thiếu field | Kiểm tra tính optional thực chất | Có thể chỉ phản ánh nhóm người dùng hiện tại |
| Tỷ lệ trường được dùng ở bước xử lý sau | Phát hiện field “thu nhưng không dùng” | Phải kiểm tra pipeline không ghi nhận đầy đủ |
| Số tình huống buộc người dùng nhập bổ sung | Phát hiện conditional requirement ẩn | Cần tách theo workflow hợp lệ |
| Số endpoint nhận unknown fields | Đánh giá contract drift | Không cần ghi giá trị thừa để đo |
| Số trường trong event/log ngoài allowlist | Phát hiện nhân bản không cần | Phụ thuộc độ bao phủ giám sát |
| Số field thiếu purpose/owner/retention | Đánh giá governance gap | Metadata đầy đủ không chứng minh runtime đúng |
| Số bản sao optional quá hạn | Đánh giá lifecycle | Cần inventory kho phụ |
| Tỷ lệ kiểm thử khi field missing đạt | Đánh giá hệ thống có chịu được bỏ qua | Không chứng minh tính cần thiết của field trong mọi tình huống |
| Tỷ lệ review ra quyết định Remove/Reduce | Đo hiệu quả tối thiểu hóa | Không nên tối ưu số field bị xóa bằng mọi giá |

### 22.1. Kiểm thử giả thuyết thiết kế

Giả sử nhóm sản phẩm cho rằng hỏi **địa chỉ phụ** sẽ giảm lỗi giao hàng. Thay vì bật field cho toàn bộ người dùng:

1. Xác định nhóm địa chỉ và tình huống cần thử nghiệm.
2. Thiết kế phương án không hỏi hoặc chỉ hỏi khi có điều kiện.
3. So sánh khả năng hoàn tất tác vụ và lỗi giao nhận bằng **metric ít dữ liệu**, tránh lưu địa chỉ thô ở hệ thống phân tích.
4. Đánh giá bất lợi cho người dùng có nhu cầu đặc biệt.
5. Xem xét kết quả cùng chi phí riêng tư, không chỉ tỷ lệ chuyển đổi.
6. Nếu field hữu ích ở một nhánh, giữ đúng **nhánh đó**, không mở rộng toàn bộ.

Một A/B test cũng là hoạt động xử lý cần mục đích, phạm vi và điều kiện thích hợp; không tự biến field đang thử thành nguồn dữ liệu cho các sản phẩm khác.

## 23. Test case cho optional field và minimization

| Test case | Kỳ vọng |
| --- | --- |
| Gửi request thiếu trường optional | Tác vụ hợp lệ vẫn hoạt động |
| Gửi trường do_not_collect | Server từ chối hoặc loại trước xử lý theo hợp đồng, không log raw value |
| Client gửi deliveryAddress ở nhánh PICKUP | Không thu/lưu/forward nếu điều kiện không hợp lệ |
| Nhánh DELIVERY thiếu địa chỉ bắt buộc | Trả lỗi an toàn, không echo dữ liệu nhạy cảm |
| Optional field = false | Không bị coi như missing do kiểm tra truthy |
| Optional field = 0 | Xử lý theo rule nghiệp vụ, không tự coi như rỗng |
| PATCH thiếu key | Không tự xóa giá trị đã có nếu contract quy định không thay đổi |
| PATCH null | Thực hiện hành vi null được định nghĩa rõ, kiểm tra quyền |
| Chuỗi whitespace-only | Chuẩn hóa hoặc reject theo contract |
| Free text chứa thông tin nhạy cảm giả | Không phát tán qua log/event sai mục đích |
| API chỉ cần trạng thái xác minh | Không trả ảnh/bằng chứng gốc |
| Event được đăng ký consumer mới | Không phát thêm optional fields nếu chưa đánh giá |
| Dữ liệu test lấy từ production | Không copy theo mặc định; dùng synthetic |
| Field bị bỏ khỏi UI | API/SDK cũ không tiếp tục lưu trường trái policy |
| Xóa giá trị optional | Cache/export/backup được xử lý theo chính sách |
| Restore dữ liệu cũ | Không hồi sinh field đã quá hạn vào workflow đang hoạt động |
| Schema/version thay đổi | Các điểm phát dữ liệu và consumer được kiểm tra lại |

### 23.1. Given–When–Then

~~~text
Given:
  - đơn hàng thuộc nhánh PICKUP
  - policy chỉ cho pickupPointRef trong nhánh này
When:
  - client gửi thêm deliveryAddress
Then:
  - server không lưu/chuyển deliveryAddress
  - response lỗi (nếu reject) không phản chiếu địa chỉ gốc
  - log, trace và event không chứa deliveryAddress
  - request được xử lý theo chính sách contract đã công bố

Given:
  - người dùng không nhập giftMessage
When:
  - đơn quà được tạo
Then:
  - đơn vẫn được xử lý bình thường
  - backend không tạo chuỗi giả hoặc sao chép note cũ
  - event chỉ chứa metadata cần cho giao hàng

Given:
  - owner quyết định bỏ birthDate khỏi đăng ký tài khoản
When:
  - bản ứng dụng mới và client cũ gửi request
Then:
  - request contract không còn thu birthDate
  - hệ thống xử lý giá trị cũ theo retention được duyệt
  - API, logs, analytics và test được đối soát
~~~

Kiểm thử cần đi qua **frontend, API gateway, backend, database, event, log và các bản sao**. Unit test cho một validator không chứng minh dữ liệu không bị thu thập ở middleware hoặc analytics SDK.

## 24. Sai lầm phổ biến

**Sai lầm 1: “Optional nghĩa là thu thập tự nguyện nên không cần review.”**  
Vẫn phải có mục đích, phạm vi cần thiết, quyền và retention.

**Sai lầm 2: “Dấu optional trên UI đủ rồi.”**  
Backend vẫn có thể require field, tự điền, log hoặc lưu giá trị.

**Sai lầm 3: “Cứ giữ lại để dùng sau.”**  
Nhu cầu dự đoán chưa phải mục đích xử lý được xác nhận.

**Sai lầm 4: “Ẩn field ở frontend là đã xóa chức năng thu thập.”**  
Client cũ, webhook, DTO và import vẫn có thể gửi vào.

**Sai lầm 5: “Null, missing, false và empty đều giống nhau.”**  
Cách hiểu sai có thể khiến dữ liệu bị tạo, xóa hoặc cập nhật ngoài ý muốn.

**Sai lầm 6: “Trường text tự do ngắn là an toàn.”**  
Một dòng vẫn có thể chứa dữ liệu nhạy cảm hoặc thông tin của bên thứ ba.

**Sai lầm 7: “Mọi optional field có cùng thời hạn lưu với hồ sơ.”**  
Một note theo chuyến giao có thể hết mục đích trước hồ sơ giao dịch.

**Sai lầm 8: “Masking/Encryption cho phép thu mọi trường.”**  
Bảo vệ dữ liệu đã có không thay thế quyết định không thu.

**Sai lầm 9: “Tỷ lệ điền cao chứng minh hữu ích.”**  
UI và auto-fill có thể ảnh hưởng hành vi; cần bằng chứng về nhu cầu.

**Sai lầm 10: “Bỏ field không thể ảnh hưởng an toàn.”**  
Một thông tin có điều kiện có thể cần cho một nhóm người/tác vụ; phải đánh giá trước khi loại.

**Sai lầm 11: “Dữ liệu chỉ dùng cho QA nên có thể copy.”**  
Staging và CI artifact là bản sao cần quyền, mục đích và vòng đời; ưu tiên synthetic.

**Sai lầm 12: “Xóa khỏi DB chính là hết.”**  
Cache, event, export, log, index, backup và đối tác có thể còn bản sao.

## 25. Tình huống thực hành: Form tạo tài khoản và đặt hàng

Một nền tảng thương mại có hai chức năng **đăng ký tài khoản** và **checkout**. Nhóm sản phẩm đề xuất các field:

- **fullName** và **email** trên đăng ký, dù hệ thống hỗ trợ đăng nhập và thông báo qua kênh khác.
- **birthDate** để “cá nhân hóa trong tương lai”.
- **gender** để “phân tích nhóm khách”.
- **secondaryPhone** ghi Optional trên UI nhưng backend tự chép từ phone chính nếu thiếu.
- **deliveryAddress** yêu cầu cho cả nhận tại điểm và giao tận nơi.
- **apartmentUnit** ghi Required cho mọi người vì schema không phân biệt địa chỉ.
- **deliveryNote** là free text không giới hạn độ dài.
- **giftMessage** Optional nhưng đồng bộ vào CRM và data warehouse.
- **documentImage** tùy chọn để xác minh “nhanh hơn”, OCR provider giữ cả ảnh và text.
- Logger ghi raw request/response khi lỗi; QA copy production sang staging; backup và event giữ toàn bộ trường.

**Yêu cầu:** Phân loại từng field, xác định mục đích cụ thể, đề xuất hợp đồng tối thiểu và kế hoạch xử lý dữ liệu đã thu.

### 25.1. Phân tích mẫu

| Field | Quyết định review tham khảo | Lý do và điểm cần sửa |
| --- | --- | --- |
| fullName | Theo nhu cầu riêng từng thao tác | Không đồng nhất đăng ký với giao nhận; chỉ yêu cầu khi thực sự cần |
| email | Conditional theo kênh liên hệ đã chọn | Không ép kênh email khi workflow hỗ trợ lựa chọn hợp lệ khác |
| birthDate | Remove khỏi đăng ký nếu chưa có mục đích hiện tại | Không lưu chỉ vì tính năng tương lai |
| gender | Remove hoặc review mục đích riêng | Không thu danh mục cá nhân cho thống kê chưa được xác minh |
| secondaryPhone | Optional có mục đích, hoặc Remove | Không tự copy phone chính thành trường phụ giả |
| deliveryAddress | Conditional cho DELIVERY | Không hỏi khi PICKUP |
| apartmentUnit | Conditional/Optional theo loại địa chỉ | Tránh bắt buộc với nhà không có số căn hộ |
| deliveryNote | Optional có phạm vi | Chuyển tối đa sang lựa chọn có cấu trúc, giới hạn text và nơi nhận |
| giftMessage | Optional cho dịch vụ tặng quà | Không đưa raw text vào CRM/analytics không cần |
| documentImage | Review hoặc không thu theo mặc định | Xác định khi nào cần chứng từ và phạm vi OCR/provider/retention |
| log, event, backup, test | Không phải field UI nhưng là bản sao | Phải giảm dữ liệu và có chính sách riêng |

Không có một quyết định bắt buộc giống nhau cho mọi doanh nghiệp. Owner phải xác minh yêu cầu nghiệp vụ, điều kiện xử lý, nghĩa vụ và nguồn dữ liệu thực.

### 25.2. Thiết kế lại một checkout tối thiểu

Với phương thức nhận tại điểm:

~~~json
{
  "orderRef": "ORDER-DEMO-101",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "PICKUP-DEMO-03"
}
~~~

Với giao tận nơi:

~~~json
{
  "orderRef": "ORDER-DEMO-102",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "DEMO-ADDRESS",
    "apartmentUnit": "UNIT-DEMO"
  }
}
~~~

Ở ví dụ thứ hai **apartmentUnit** chỉ xuất hiện vì tình huống cụ thể cần; nếu không cần thì bỏ hẳn key. **deliveryNote** hoặc **giftMessage** chỉ xuất hiện khi người dùng thực sự sử dụng chức năng tương ứng.

### 25.3. Xử lý dữ liệu đã thu

1. Lập inventory nơi đã nhận birthDate, gender, secondaryPhone và các bản sao.
2. Xác minh mục đích còn hiệu lực, nghĩa vụ hoặc ngoại lệ giữ riêng trước khi xử lý.
3. Ngừng nhập mới qua UI, API, import, SDK và các hợp đồng cũ.
4. Rút các field không cần khỏi DTO, event, CRM, analytics, support và log.
5. Định nghĩa hành động cho dữ liệu lịch sử: xóa, giảm chi tiết, hạn chế hoặc giữ một phần theo policy được duyệt.
6. Đối soát cache, file export, search index, DLQ, backup và dữ liệu test.
7. Với ảnh/OCR, kiểm tra provider và sản phẩm dẫn xuất; không chỉ xóa ảnh gốc.
8. Kiểm chứng bằng dữ liệu giả và audit metadata, không sao chép hồ sơ thật vào ticket.

### 25.4. Tiêu chí nghiệm thu

- Người dùng có thể đăng ký/checkout không cần cung cấp field ngoài mục đích tương ứng.
- Field ở trạng thái do_not_collect không còn được API lưu hoặc chuyển tiếp.
- Conditional fields chỉ được yêu cầu ở nhánh nghiệp vụ xác thực được.
- Unknown fields được xử lý trước khi đi sâu vào logic, không tạo log raw.
- Free text và file upload có giới hạn, quyền, người nhận và retention rõ.
- Consumer chỉ nhận tập trường phù hợp, không serialize nguyên profile.
- Dữ liệu lịch sử và bản sao được xử lý theo quyết định vòng đời đã phê duyệt.
- Schema và runtime test xác nhận cả request hợp lệ, request thừa và đường lỗi.
- Các số liệu đo hiệu quả sử dụng metadata/tổng hợp, không trích nguyên optional values.

### 25.5. Câu hỏi tự kiểm tra

1. Vì sao “không bắt buộc” không đủ để chứng minh một trường nên được thu thập?
2. Phân biệt Required, Optional, Conditionally required, Derived và Do not collect bằng ví dụ.
3. Vì sao một form ẩn deliveryAddress ở nhánh PICKUP vẫn phải có kiểm soát backend?
4. Khi nào null khác missing trong PATCH? False và zero có phải dữ liệu thiếu không?
5. Vì sao completion rate cao của một trường không phải bằng chứng nó cần thiết?
6. Tại sao free text và file upload đáng được review kỹ dù chỉ là tùy chọn?
7. Việc loại một trường khỏi UI cần kéo theo kiểm tra những hệ thống nào?
8. Nếu chỉ cần kiểm tra đủ tuổi, có phải luôn cần lưu ngày sinh chính xác không?
9. Tại sao analytics SDK không nên gửi giá trị trường tùy chọn vào event?
10. Khi có nghĩa vụ giữ một hồ sơ, có được tự giữ mọi bản sao optional field bằng cùng lịch không?

## 26. Checklist review có thể áp dụng trong dự án

Trước khi chấp thuận một field trên form hoặc API, đối chiếu các điểm sau:

- **Purpose:** Có mô tả tác vụ cụ thể, owner và nguồn phê duyệt.
- **Necessity:** Có bằng chứng trường cần trong đúng nhánh, không chỉ “có thể hữu ích”.
- **Status:** Đã phân loại Required / Optional / Conditional / Derived / Do not collect.
- **Precision:** Đã thử giải pháp ít dữ liệu hơn, lookup hoặc cờ kết quả.
- **Source:** Có cơ chế chỉ nhận từ actor/nguồn được phép.
- **UI:** Người dùng bỏ qua được thật sự; nhãn và microcopy minh bạch.
- **API:** Validate type/length, unknown fields, null/missing/false, conditional logic.
- **Classification:** Xem loại dữ liệu, độ nhạy cảm, khả năng liên kết và tác động an toàn.
- **Authorization:** Kiểm tra actor/tenant/record/purpose cho mọi thao tác.
- **Recipients:** Đã hạn chế event, CRM, analytics, log và bên thứ ba.
- **Storage:** Chỉ lưu những giá trị cần, không tạo default giả hoặc cột phụ thừa.
- **Lifecycle:** Có retention theo bản sao, xóa và xử lý dữ liệu lịch sử.
- **Nonproduction:** Có dữ liệu giả và giới hạn snapshot/CI.
- **Tests:** Bao phủ thiếu trường, thừa trường, null, lỗi, client cũ, event và backup.
- **Evidence:** Có quyết định Keep/Remove/Conditional/Reduce, reviewer và điều kiện review lại.

## 27. Tổng kết

**Optional field review** không phải hoạt động thêm chữ “không bắt buộc” vào form. Nó là bước **chứng minh tính cần thiết và giới hạn dữ liệu ngay tại thời điểm thu thập**, với câu hỏi trọng tâm: **mục đích hiện tại có cần field này không, cần ở nhánh nào, độ chi tiết bao nhiêu và dữ liệu sẽ đi đâu?**

Quy trình thực hành là **inventory field → ánh xạ mục đích → đánh giá tính cần và phương án ít dữ liệu → quyết định required/optional/conditional/derived/remove → thiết kế UI/API có điều kiện → phân quyền, giảm payload và bản sao → retention/xóa → kiểm thử end-to-end và review khi có thay đổi**.

Một field thực sự tối thiểu hóa là field **không được hỏi khi không cần**, **không được lưu hoặc chuyển tiếp ngoài mục đích**, và **không tồn tại vượt quá vòng đời hợp lệ** — kể cả khi trên giao diện nó từng được đánh dấu là “tùy chọn”.

