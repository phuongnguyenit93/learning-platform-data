# Default field tối thiểu: Thiết kế dữ liệu mặc định theo Privacy by Design

> **Chương:** Privacy by design  
> **Bài học:** Default field tối thiểu  
> **Bối cảnh:** Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ lúc kiểm kê, xác định mục đích, thu thập và gắn nhãn, đến truy cập, masking, chia sẻ, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **default field tối thiểu** dưới góc nhìn **privacy by design** và **privacy by default**, phân biệt giá trị mặc định của UI với chính sách thu thập, truy cập và lưu trữ thực sự.
2. Xác định **tập field tối thiểu cho mỗi mục đích và trạng thái workflow**, thay vì sử dụng một biểu mẫu hoặc domain object chứa mọi thông tin có thể cần trong tương lai.
3. Phân biệt **required, optional, conditionally required, derived và do_not_collect**, cùng ngữ nghĩa của trường **bị bỏ qua, null, chuỗi rỗng, false và giá trị mặc định**.
4. Thiết kế form, API, DTO, ORM và database sao cho **không thu, không tự điền và không lưu** giá trị không cần ngay từ đầu; hiểu vai trò của allowlist, schema validation và các điểm thực thi server-side.
5. Áp dụng nguyên tắc **mặc định ít tiết lộ** cho API response, event, export, log, metrics, analytics, bên nhận thứ ba, AI/OCR và dữ liệu phi cấu trúc.
6. Quy định **mặc định quyền tối thiểu, mục đích rõ, retention theo bản sao**, kiểm soát hành vi khi thiếu nhãn, lỗi cấu hình và thay đổi schema.
7. Viết pseudo policy-as-code, ví dụ JSON Schema, đoạn Java/Spring Boot minh họa và bộ kiểm thử để chứng minh cấu hình mặc định không tạo thêm dữ liệu không cần thiết.
8. Phân tích trade-off giữa dữ liệu cần cho hoạt động an toàn, khả năng truy cập, trải nghiệm người dùng và quyền riêng tư mà không áp dụng cách cắt giảm máy móc.

## 1. Default field tối thiểu là gì?

**Default field tối thiểu** là nguyên tắc chọn **tập dữ liệu nhỏ nhất đáp ứng mục đích đã được xác định trong trạng thái bình thường của hệ thống**, để người dùng hoặc dịch vụ không phải chủ động tắt bớt những trường thừa sau khi thông tin đã được thu thập hoặc chia sẻ.

Ví dụ, khi một người đăng ký tài khoản chỉ để nhận thông báo trạng thái đơn:

- Form không tự yêu cầu **ngày sinh, giới tính, địa chỉ thường trú** nếu nhiệm vụ hiện tại không cần.
- Backend không ghi các thuộc tính chưa được cung cấp dưới dạng chuỗi giả, giá trị suy diễn hoặc dữ liệu lấy ngầm từ nguồn khác.
- API không mặc định trả **CustomerProfile** đầy đủ khi một dịch vụ chỉ cần **accountRef và notificationStatus**.
- Event, logger và analytics không tự chép toàn bộ request body chỉ vì đã có dữ liệu.
- Một field nhạy cảm chỉ được bổ sung ở **workflow cần thiết**, với quyền, mục đích và vòng đời cụ thể.

Nguyên tắc ở đây không phải “càng ít byte càng tốt”, mà là **chỉ xử lý dữ liệu thực sự cần và đủ để hoàn thành nhiệm vụ hợp lệ**.

### 1.1. Privacy by design và privacy by default

**Privacy by design** đưa các yêu cầu bảo vệ dữ liệu vào kiến trúc, thiết kế trải nghiệm, vòng đời và quy trình phát triển từ đầu, thay vì chỉ bổ sung kiểm soát khi đã có sự cố.

**Privacy by default** nhấn mạnh rằng khi người dùng chưa cấu hình gì thêm, hệ thống đã vận hành ở trạng thái **không thu, không chia sẻ, không giữ và không mở quyền đối với dữ liệu ngoài phạm vi cần thiết**.

Một form chỉ gắn chữ “không bắt buộc” lên ngày sinh, nhưng vẫn yêu cầu backend nhận ngày sinh và giữ dữ liệu vô thời hạn khi người dùng tự nhập, **chưa chứng minh có một default tối thiểu**. Cần trả lời tại sao trường ấy hiện diện, có được dùng cho mục đích nào, điều kiện ra sao và người dùng có quyền kiểm soát gì.

### 1.2. Default không chỉ là giá trị của một ô

Từ **default** có thể chỉ:

- Tập trường được **hỏi** khi trang mở lần đầu.
- Tập trường được **API chấp nhận** nếu không có cấu hình đặc biệt.
- Tập trường được **service tự điền, suy ra hoặc lấy thêm**.
- Tập trường được **database lưu**.
- Tập trường **response/event/export** chia sẻ ra ngoài.
- Quyền truy cập được cấp cho **role/service mới**.
- **Mục đích tùy chọn**, analytics, profiling hay secondary use có được bật sẵn không.
- Khoảng **thời gian giữ** dữ liệu và bản sao.

Vì vậy, privacy by default phải được kiểm tra **xuyên suốt hệ thống**, không chỉ ở lớp UI.

## 2. Phân biệt ba câu hỏi dễ bị trộn lẫn

Một thiết kế thường thất bại vì gộp “có trường”, “cần trường” và “được phép xử lý trường” thành một.

| Câu hỏi | Ví dụ | Cách giải thích |
| --- | --- | --- |
| **Có thể chứa?** | Database có cột birth_date | Đây là khả năng kỹ thuật, không chứng minh cần thu |
| **Cần để làm gì?** | Xác minh người dùng đáp ứng điều kiện tuổi | Có thể chỉ cần cờ eligibility thay ngày sinh gốc |
| **Có điều kiện xử lý phù hợp?** | Thu thập/kiểm tra/lưu dữ liệu cho mục đích xác minh | Phải đối chiếu chính sách, quyền, nghĩa vụ và bối cảnh áp dụng |

Một trường có thể **hợp lệ để xử lý trong một workflow** nhưng **không cần hiện mặc định ở workflow khác**. Ngược lại, một trường có vẻ optional nhưng lại **thiết yếu cho một nhóm trường hợp** như liên hệ trong nhiệm vụ an toàn đã được xác định. Không được tự áp nguyên tắc cắt mọi trường ít sử dụng.

### 2.1. Một phép thử thực hành

Với mỗi field, đặt câu hỏi:

> Nếu không hỏi hoặc không truyền field này ở thời điểm hiện tại, nhiệm vụ có vẫn hoàn thành chính xác, an toàn và đúng điều kiện đã duyệt không?

Nếu **có**, default nên **không thu/không truyền** field đó. Nếu chỉ **cần ở một nhánh**, thiết kế **thu thập có điều kiện hoặc theo nhu cầu**. Nếu **thực sự bắt buộc cho mọi trường hợp**, xác nhận lý do và kiểm soát tương ứng thay vì tự bỏ.

## 3. Mô hình dữ liệu mặc định từ thiết kế đến runtime

Một field có thể bị loại ở frontend nhưng vẫn được tiếp nhận ở API, sinh bởi service, log bởi middleware hoặc lưu trong backup. Hãy xem chuỗi end-to-end:

~~~mermaid
flowchart TD
    A[Task và mục đích đã xác định] --> B[Field necessity review]
    B --> C[UI chỉ hỏi dữ liệu cần]
    C --> D[API allowlist + schema validation]
    D --> E[Service kiểm tra nhánh workflow]
    E --> F[DTO/projection không có field thừa]
    F --> G[(Storage đúng phạm vi + lifecycle)]
    F --> H[Event/response theo đúng recipient]
    E --> I[Log/metrics chỉ metadata cần]
    G --> J[Retention, xóa, backup và restore]
    H --> K[Recipient/copy downstream]
    K --> L[Quyền sử dụng và vòng đời riêng]
~~~

Ở từng mũi tên, cần chứng minh **đầu ra không chứa thông tin hơn mức đã phê duyệt**. Privacy by default có thể hỏng ở bất kỳ tầng nào nếu bộ chuyển đổi sử dụng entity rộng, middleware ghi raw payload hoặc một consumer tự lưu tất cả trường.

### 3.1. Mặc định cần có chủ trách nhiệm

Không thể gắn một cấu hình “minimal=true” rồi coi mọi luồng là tối thiểu. Mỗi luồng cần:

- Purpose và owner;
- asset/field ID ổn định, category và nhãn;
- điều kiện required/optional/conditional;
- trường thực tế được nhận, lưu, chia sẻ;
- người nhận, quyền và thời gian hiệu lực;
- retention và ngoại lệ được xác minh;
- test/evidence theo policy/schema version.

## 4. Năm trạng thái field trong privacy by default

| Trạng thái | Nghĩa trong một task | Hành vi mặc định |
| --- | --- | --- |
| **Required** | Cần trong mọi trường hợp hợp lệ của task | Hỏi/nhận sau khi kiểm tra nguồn và điều kiện |
| **Optional** | Tác vụ vẫn hoàn thành nếu thiếu; một tiện ích cụ thể có thể cần | Không tự điền, không buộc cung cấp, không dùng cho mục đích mới |
| **Conditionally required** | Chỉ cần khi workflow đi vào một nhánh được xác minh | Chỉ hỏi/nhận sau khi điều kiện xảy ra |
| **Derived** | Có thể tính từ dữ liệu đang được phép xử lý | Không thu thêm giá trị gốc nếu kết quả ít dữ liệu đủ dùng |
| **Do not collect** | Không có mục đích hiện tại phù hợp hoặc rủi ro ngoài nhu cầu | Không hiển thị, không nhận/lưu/chuyển qua đường mới |

Ví dụ trong checkout:

| Field | Nhánh PICKUP | Nhánh DELIVERY | Lý do |
| --- | --- | --- | --- |
| orderRef | Required | Required | Xác định đúng đơn |
| pickupPointRef | Required | Không thu | Chọn điểm nhận |
| deliveryAddress | Không thu | Required | Chỉ cần cho giao tận nơi |
| apartmentUnit | Không thu | Conditional | Chỉ khi loại địa chỉ đòi hỏi |
| deliveryNote | Không thu nếu không liên quan | Optional | Chỉ dẫn nếu thực sự cần |
| birthDate | Do not collect | Do not collect | Không phục vụ checkout thông thường |
| phoneRelayRef | Tùy nhánh tác vụ | Conditional | Thay số gốc nếu giải pháp relay đủ |

**Không có trạng thái vĩnh viễn cho tên trường.** Một field có thể required ở tác vụ A, conditional ở B và do_not_collect ở C. Quyết định phải gắn với **task, purpose, recipient, version và thời điểm**.

## 5. Chuẩn hóa field inventory và ma trận necessity

Trước khi triển khai default, nên có bảng mô tả tính cần thiết:

| Metadata | Ý nghĩa |
| --- | --- |
| asset_id / field_path | Xác định tài sản ở hệ thống, object, field nào |
| data_category | Liên hệ, tài chính, sức khỏe, định danh, vị trí, free text... |
| classification | Mức bảo vệ theo taxonomy đã duyệt |
| purpose_ref | Mục đích nào thực sự cần trường |
| collection_state | Required, Optional, Conditional, Derived, Do not collect |
| trigger / workflow_state | Khi nào trường được hỏi hoặc truyền |
| precision | Raw, masked, coarse, status, aggregate |
| source | Người dùng cung cấp, hệ thống suy ra, nhà cung cấp được phép |
| actor / recipient | Ai nhận hoặc xử lý giá trị |
| storage / copies | DB, event, cache, logs, exports, backup, test |
| retention_rule_ref | Vòng đời của giá trị/bản sao |
| owner / evidence | Người duyệt và căn cứ nhu cầu |
| review_trigger | Schema, purpose, recipient hoặc hệ thống thay đổi |

Chỉ nên lưu **metadata và tham chiếu bằng chứng** trong inventory; đừng đính kèm giá trị cá nhân gốc vào bảng chỉ để chứng minh field có tồn tại.

### 5.1. Default theo từng đối tượng, không theo bảng lớn

Một object **CustomerProfile** có thể chứa hàng chục thuộc tính vì phục vụ nhiều use case lịch sử. Tập field mặc định cho **tạo tài khoản, xem trạng thái, giao nhận, hỗ trợ, thống kê** nên khác nhau. Một DTO dùng chung toàn tổ chức thường là dấu hiệu cần kiểm tra xem các use case đang thu/chia sẻ thừa dữ liệu không.

## 6. Default của UI: Không hỏi trước thứ chưa cần

Thiết kế UI privacy by default ưu tiên **ít câu hỏi hơn trong trạng thái ban đầu**. Những trường không cần cho mục đích chính không nên xuất hiện chỉ vì có chỗ trên form.

Thực hành:

1. Tách **mục tiêu chính** khỏi tiện ích tùy chọn.
2. Chỉ hiển thị field khi task và nhánh nghiệp vụ khiến nó cần thiết.
3. Giải thích ngắn gọn trường dùng để làm gì.
4. Cho phép bỏ qua trường optional một cách thực chất.
5. Không tự điền giá trị không rõ nguồn hoặc suy diễn dữ liệu nhạy cảm.
6. Không mở rộng quyền, thông báo hoặc chia sẻ phụ dưới dạng preselected.
7. Kiểm tra UI trên mobile, keyboard, screen reader và trình duyệt có autofill.
8. Không giữ giá trị nhập chưa gửi quá nhu cầu trong local storage, analytics hoặc crash logs.

### 6.1. “Optional” trên giao diện không đủ

Nếu một field không có dấu * nhưng backend lại trả lỗi **field required**, nó không optional thực tế. Nếu người dùng bỏ qua phone phụ nhưng service tự copy phone chính vào phone phụ, backend đã tạo một bản ghi mang nghĩa sai.

Kiểm tra sự nhất quán giữa **label UI, validation API, business logic và database**.

### 6.2. Prefill và autocomplete

Prefill có thể giảm thao tác nhưng đồng thời làm lộ dữ liệu cũ cho người đang dùng thiết bị chung hoặc khiến hệ thống tiếp tục sử dụng giá trị không còn đúng mục đích. Không prefill nhạy cảm chỉ vì có sẵn trong kho; đánh giá:

- actor đã xác thực và được phép xem giá trị;
- form thực sự cần field đó;
- rủi ro màn hình dùng chung, trình duyệt và auto-save;
- hành vi khi giá trị cũ không còn chính xác;
- việc prefill có tạo ra một mục đích xử lý mới không.

Một số UI có thể hiển thị giá trị đã che hoặc trạng thái “đã xác minh” thay raw data.

## 7. Default của lựa chọn người dùng và mục đích thứ cấp

Một checkbox bật sẵn cho **nhận tiếp thị, chia sẻ với bên thứ ba, phân tích ngoài chức năng chính hoặc tham gia một tính năng phụ** có thể làm hệ thống xử lý nhiều dữ liệu hơn mức người dùng trông đợi.

Nếu hoạt động **thực sự dựa trên cơ chế đồng ý**, thiết kế lựa chọn phải được đánh giá theo điều kiện pháp lý áp dụng; một lựa chọn được đánh dấu sẵn có thể không phù hợp với yêu cầu về hành động chủ động, rõ mục đích. Tuy nhiên, **không phải mọi xử lý dữ liệu đều dựa trên cùng cơ chế đồng ý**, nên không dùng câu “mọi dữ liệu phải có opt-in” như một quy tắc phổ quát.

### 7.1. Tách purpose chính với phụ

| Hoạt động | Hành vi default cần đánh giá |
| --- | --- |
| Xử lý thông tin để giao hàng theo giao dịch | Chỉ dữ liệu cần cho tác vụ đã xác định |
| Thông báo trạng thái đơn theo kênh được chọn | Đúng kênh và contact reference |
| Đăng ký thông báo quảng cáo | Không tự suy từ nhu cầu giao hàng |
| Phân tích hiệu suất kỹ thuật | Telemetry tối thiểu, tránh raw personal values |
| Cá nhân hóa nâng cao | Đánh giá mục đích và nhu cầu trước khi kích hoạt |
| Cung cấp dữ liệu cho provider mới | Không mở rộng recipient chỉ vì đã có kết nối |
| Dùng dữ liệu thật cho huấn luyện AI | Không tự kế thừa từ mục đích xử lý ban đầu |

**Privacy by default không làm mất khả năng chọn các tiện ích hợp lệ.** Nó bảo đảm mở rộng xử lý là **quyết định có điều kiện và được kiểm soát**, thay vì hậu quả âm thầm của cấu hình mặc định.

## 8. Progressive collection: Hỏi dữ liệu đúng lúc

**Progressive collection** là thu thập theo tiến trình, khi một nhánh nghiệp vụ xuất hiện, thay vì hỏi toàn bộ hồ sơ ngay khi người dùng bắt đầu.

Ví dụ:

~~~mermaid
flowchart TD
    A[Người dùng bắt đầu checkout] --> B[Chọn hình thức nhận]
    B --> C{Pickup hay Delivery?}
    C -->|Pickup| D[Chỉ chọn pickupPointRef]
    C -->|Delivery| E[Hỏi deliveryAddress đủ để giao]
    E --> F{Địa chỉ có cần thông tin bổ sung?}
    F -->|Không| G[Không hỏi apartmentUnit]
    F -->|Có| H[Hỏi thông tin bổ sung cần thiết]
    D --> I[Server xác minh và lưu subset]
    G --> I
    H --> I
    I --> J[Phát event theo recipient/purpose]
~~~

### 8.1. Điều kiện phải kiểm tra ở server

Ẩn deliveryAddress ở UI khi chọn Pickup không đủ nếu API vẫn nhận giá trị do client tự gửi. Server phải kiểm tra **fulfillmentMode và trạng thái workflow** từ nguồn đáng tin; nếu payload chứa trường ngoài nhánh, **từ chối hoặc loại bỏ trước khi xử lý/ghi log theo contract đã duyệt**.

### 8.2. Khi conditional collection không phù hợp

Một bước xác minh hoặc thông tin liên hệ an toàn có thể cần được lấy sớm để tránh mất khả năng phục vụ trong tình huống khẩn cấp. Cần đánh giá:

- nguy cơ khi thiếu trường ở thời điểm quan trọng;
- tác động đối với người cần hỗ trợ;
- đường dự phòng;
- khả năng truy cập nếu offline;
- cách chỉ giữ hoặc công bố thông tin trong phạm vi thiết yếu.

Mục tiêu là **thu đúng lúc, đúng lượng**, không phải trì hoãn mọi trường trong mọi bối cảnh.

## 9. Default của hợp đồng API: Allowlist trước, mở rộng sau

API nên **định nghĩa rõ tập field được phép nhận** cho từng operation, thay vì nhận một map hoặc entity chứa mọi giá trị có thể được client gửi.

Ví dụ request trong nhánh pickup:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "POINT-DEMO-009"
}
~~~

Nhánh delivery:

~~~json
{
  "orderRef": "ORDER-DEMO-209",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "ADDRESS-DEMO"
  }
}
~~~

Không nên cho client gửi thêm **birthDate, fullCustomerProfile, marketingOptIn hay paymentDetails** vào operation chỉ chọn phương thức nhận đơn. Những thông tin này, nếu có use case hợp lệ riêng, phải nằm trong contract và review của luồng đó.

### 9.1. Unknown fields: reject hay strip?

Hai chiến lược có thể được chấp nhận nếu thực thi đúng ranh giới:

| Chiến lược | Khi phù hợp | Điểm kiểm soát |
| --- | --- | --- |
| **Reject unknown fields** | API có contract rõ, cần phát hiện client gửi thừa | Không phản chiếu raw value trong lỗi |
| **Strip at ingress** | Cần tương thích có kiểm soát với client cũ | Loại trước business logic/logging, ghi metadata tối thiểu |
| **Accept arbitrary fields** | Không thích hợp làm default cho dữ liệu nhạy cảm | Dễ tạo shadow schema và bản sao ngoài kiểm kê |

Không dùng dữ liệu “được client gửi thêm” làm nguồn mới trong database mà chưa có mục đích/owner. **Khả năng nhận JSON tùy ý là năng lực kỹ thuật, không phải sự phê duyệt dữ liệu.**

## 10. JSON Schema: Xác minh required theo nhánh

Ví dụ minh họa sử dụng JSON Schema Draft 2020-12:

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
        "regionCode": {"type": "string", "minLength": 1},
        "streetDetail": {"type": "string", "minLength": 1},
        "apartmentUnit": {"type": "string", "maxLength": 40}
      },
      "additionalProperties": false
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

Tính **additionalProperties=false** chỉ có tác dụng tại object nơi nó được đặt; cần kiểm tra cả nested objects. Schema kiểm tra cấu trúc nhưng **không tự xác minh quyền của actor đối với orderRef, pickupPointRef, địa chỉ hay purpose**. Những điều kiện đó phải được xác minh ở backend.

### 10.1. Không để schema phình theo domain entity

Một schema của **UserEntity** hoặc **OrderEntity** có thể chứa hàng chục trường vì nhiều use case. Schema đầu vào/đầu ra của từng endpoint nên chỉ chứa **field liên quan trực tiếp**. Khi bổ sung cột database, nó không tự xuất hiện trong request hoặc response của API hiện có.

## 11. Default trong Spring Boot: DTO tách khỏi entity

Trong ứng dụng Spring Boot, có thể dùng một **record/DTO hẹp** cho operation thay vì nhận entity JPA hoặc Map tùy ý. Mẫu dưới đây minh họa cấu trúc cơ bản:

~~~java
// Ví dụ đơn giản; validation và authorization đầy đủ
// cần được thực hiện trong service và cấu hình thực tế.
public record DeliveryAddressInput(
    String regionCode,
    String streetDetail,
    String apartmentUnit
) {}

public record FulfillmentInput(
    String orderRef,
    String fulfillmentMode,
    String pickupPointRef,
    DeliveryAddressInput deliveryAddress
) {}

public record FulfillmentResult(
    String orderRef,
    String fulfillmentMode,
    String status
) {}
~~~

Service nghiệp vụ:

~~~java
public FulfillmentResult chooseFulfillment(
        AuthenticatedActor actor,
        FulfillmentInput input) {

    var order = orders.requireAuthorizedOrder(
        actor, input.orderRef()
    );

    if ("PICKUP".equals(input.fulfillmentMode())) {
        requireNonBlank(input.pickupPointRef());
        requireNull(input.deliveryAddress());
        var point = pickupPoints.requireAllowed(
            actor, input.pickupPointRef()
        );
        orders.choosePickup(order, point);
    } else if ("DELIVERY".equals(input.fulfillmentMode())) {
        requireNull(input.pickupPointRef());
        requireValidDeliveryAddress(input.deliveryAddress());
        orders.chooseDelivery(order, input.deliveryAddress());
    } else {
        throw new BadRequestException("Unsupported mode");
    }

    // Không return toàn OrderEntity/CustomerEntity.
    return new FulfillmentResult(
        order.ref(), input.fulfillmentMode(), "ACCEPTED"
    );
}
~~~

Các kiểu và hàm kiểm tra như **AuthenticatedActor, orders, requireAllowed** chỉ là minh họa, chưa phải ví dụ có thể biên dịch độc lập. Nhiệm vụ thực tế phải có xác thực, phân quyền, kiểm tra trạng thái đơn, xử lý concurrency và kiểm thử.

### 11.1. Cấu hình không nhận unknown property

Tùy Jackson và cấu hình framework, việc nhận thuộc tính JSON ngoài DTO có thể bị bỏ qua. Một cấu hình Spring Boot minh họa để yêu cầu báo lỗi khi deserialization gặp unknown property:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Phải xác minh property được phiên bản framework đang sử dụng hỗ trợ và kiểm thử thực tế. Nếu ứng dụng dùng mapper tùy chỉnh, request wrapper hoặc thư viện binding khác, cần kiểm tra các đường đó riêng. **Bảo vệ từ cấu hình deserializer không thay thế field allowlist khi tạo response/event/export.**

### 11.2. Mass assignment và over-posting

Nếu API nhận trực tiếp entity như **CustomerEntity**, client có thể gửi field không nên tự sửa: **role, clearance, verified, tenantId, privacySetting, marketingScope**. Ngăn bằng DTO chỉ chứa field được phép cho operation, mapping có allowlist và authorization trên những field nhạy cảm.

Không cần tin giá trị **purposeApproved=true** hay **fieldClassification=Public** từ client. Các thuộc tính chính sách phải đến từ registry và workflow đáng tin.

## 12. Missing, null, empty, false và default value

Mặc định ở tầng dữ liệu dễ tạo sai nghĩa khi không phân biệt **vắng mặt** với **giá trị thực sự được gửi**.

| Trạng thái | Ví dụ | Có thể mang nghĩa |
| --- | --- | --- |
| Missing key | Không có trường marketingOptIn | Chưa được hỏi hoặc không có tín hiệu mới |
| Explicit null | "deliveryNote": null | Có thể là xóa giá trị trong PATCH nếu contract quy định |
| Empty string | "deliveryNote": "" | Người dùng để trống; cần chuẩn hóa theo nghiệp vụ |
| Whitespace-only | "deliveryNote": "   " | Có thể phải coi là không có nội dung hữu ích |
| False | "marketingOptIn": false | Giá trị từ chối, không giống không được hỏi |
| Zero | "itemCount": 0 | Giá trị số; không tự là missing |
| Default ở database | Trường được DB tự gán | Không chứng minh người dùng đã cung cấp |
| Existing stored value | Giá trị còn từ phiên bản cũ | Không tự được tái dùng cho mọi purpose |

### 12.1. Tránh logic truthiness

Không dùng một phép kiểm tra kiểu **if(value)** để phân biệt người dùng đã cung cấp thông tin chưa: **false** và **0** là những giá trị hợp lệ. Với update, phải kiểm tra **sự hiện diện của key** và ngữ nghĩa của chính operation.

### 12.2. POST, PUT và PATCH không giống nhau

- **POST tạo mới:** field không có trong request thường không nên tự được lưu bằng giá trị giả.
- **PUT thay thế toàn phần:** có thể áp nghĩa “representation hoàn chỉnh”; contract phải định nghĩa rõ những field nào thuộc representation đó.
- **PATCH cập nhật một phần:** field missing thường không thay đổi; explicit null có thể biểu thị xóa nếu đã được xác định trong contract.

Ví dụ giả mã:

~~~text
if patchBody does not contain "deliveryNote":
    keep_existing_note_unchanged()
else if patchBody["deliveryNote"] is null:
    remove_note_according_to_authorized_lifecycle()
else:
    validate_need_length_and_type()
    update_only_that_field()

# Không log nguyên giá trị khi validation thất bại.
# Không để null/missing tự chuyển thành "unknown" trong DB.
~~~

Một hành vi tự xóa dữ liệu cần kiểm tra quyền và nghĩa vụ giữ phù hợp; không được tự suy rằng mọi giá trị null đều là yêu cầu xóa có thể thực hiện ngay.

## 13. Database default: Không tạo dữ liệu giả hoặc giữ thừa

Một cột **NOT NULL** hoặc **DEFAULT** trong database có thể vô tình ép service tạo giá trị không có thật:

- Để đáp ứng cột ngày sinh không null, backend ghi ngày giả.
- Field liên hệ thứ hai mặc định copy từ số chính.
- Cờ **consent=true** được set khi chưa có sự kiện tương ứng.
- Một thuộc tính không còn dùng vẫn tồn tại qua các lần migrate.
- Một cột JSON mở rộng lưu mọi field client gửi dù không có owner.

### 13.1. Default phù hợp với ý nghĩa

**Default giá trị nghiệp vụ** chỉ nên dùng khi có ý nghĩa rõ, không làm sai sự thật và không chuyển đổi “chưa biết” thành “đã được xác minh”. Ví dụ, trạng thái kỹ thuật của một job mới có thể được khởi tạo **PENDING** theo workflow; nhưng **đồng ý cho một mục đích** không được tự coi là đã có chỉ nhờ một giá trị DB default.

### 13.2. Nullable không có nghĩa tự động là tốt

Một cột nullable cho phép lưu thiếu, nhưng không trả lời **field có thật sự cần giữ không**. Ngược lại, một cột required hợp lệ có thể cần NOT NULL để bảo đảm toàn vẹn. Điều quan trọng là **schema phản ánh chính xác necessity của một workflow và nguồn dữ liệu**.

### 13.3. Đừng dùng SELECT * trong đường tối thiểu

Khi chỉ cần mã đơn và trạng thái, truy vấn nên chủ động chọn cột:

~~~sql
-- Minh họa: quyền tenant/record phải được xác minh.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :approved_order_ref;
~~~

Một service có thể đọc nguyên entity rồi trả DTO ít field, nhưng raw data đã đi qua vùng nhớ, serializer/debugger hoặc interceptor. **Projection càng sớm càng giảm diện tích dữ liệu phải bảo vệ**, dù vẫn cần kiểm soát database và service account.

## 14. Privacy-by-default ở API response và GraphQL

Một lỗi phổ biến: API request chỉ thu dữ liệu tối thiểu, nhưng **response mặc định trả nhiều dữ liệu hơn người nhận cần**.

Ví dụ response dùng cho màn hình status:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "status": "READY_FOR_PICKUP",
  "pickupWindow": "2026-01-15 PM"
}
~~~

Không tự đưa **recipientPhone, fullAddress, paymentMethod, freeTextNote, identityDocumentRef** vào response vì chúng tồn tại trong OrderEntity.

### 14.1. Field-level và row-level authorization

- **Record/row:** actor được xem đơn nào, thuộc tenant và assignment nào?
- **Field:** trong bản ghi được phép, actor có thể xem trường nào, ở dạng raw, masked hay aggregate?
- **Action:** read_summary khác read_raw, export hay share_external.
- **Purpose:** thao tác gắn với nhiệm vụ nào được duyệt?

Một người có quyền xem một record không nhất thiết được xem **mọi field** trong record đó. Một người có quyền xem field Confidential ở một vụ việc không tự có quyền xuất **mọi record Confidential**.

### 14.2. GraphQL không tự giảm quyền

GraphQL cho client chọn field, nhưng **không vì client yêu cầu mà resolver được phép trả**. Thực hiện authorization ở field/record resolver, quản trị depth/complexity/batching và không để introspection hay schema evolution tạo đường lấy trường nhạy cảm trái policy.

## 15. Default masking và phản hồi ít dữ liệu

Nếu người dùng chỉ cần **nhận biết một tài khoản**, có thể hiển thị masked email/phone, mã tham chiếu hoặc trạng thái. Không nên gửi raw value tới browser rồi dùng CSS để che; trình duyệt vẫn nhận nội dung qua network.

| Người nhận | Nhu cầu có thể có | Default đầu ra minh họa |
| --- | --- | --- |
| Support được phân công | Xác nhận đúng đơn | orderRef, status, số liên hệ đã che |
| Shipping đang thực hiện chuyến | Liên hệ người nhận | Contact relay hoặc raw giới hạn khi cần |
| Analytics | Đếm số đơn theo vùng | Aggregate và regionCode |
| Notification | Biết cần gửi trạng thái | notificationRef, status |
| SRE | Chẩn đoán lỗi | Correlation ID, error type |
| QA | Kiểm thử hợp đồng | Synthetic fixtures |
| Bên nhận chứng từ hợp lệ | Tài liệu đúng phạm vi | Bản chứng từ cần, đã review redaction |

**Masking không có nghĩa là đã ẩn danh**. Vài ký tự cuối, mã tham chiếu hoặc cờ trạng thái vẫn có thể liên kết đến cá nhân. Phải quản trị nhãn và quyền dựa trên nội dung dẫn xuất thực tế.

## 16. Event, queue và webhook: Default chỉ phát trường cần

Event thường được thiết kế để tái sử dụng; nếu producer phát nguyên domain object, các subscriber có thể nhận thông tin ngoài nhiệm vụ.

~~~mermaid
flowchart LR
    A[(Order DB có nhãn)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[DeliveryAssigned: scoped refs]
    B --> E[RegionSummary: aggregate]
    C --> F[Notification Service]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
    B --> I[Audit chỉ metadata]
~~~

### 16.1. Đừng chuyển toàn bộ raw payload cho consumer tự bỏ

Nếu event gửi full address/phone rồi Notification Service xóa hai field trước khi lưu, dữ liệu vẫn đã đi qua broker, retry, DLQ và trace. **Tối thiểu hóa phải xảy ra trước egress**, tại producer hoặc một điểm được kiểm soát trước khi chia sẻ.

### 16.2. Default khi thêm subscriber mới

Một subscriber mới **không tự được quyền xem mọi topic**, nhất là backlog event có dữ liệu theo policy cũ. Cần review recipient, purpose, schema, topic retention, replay, nhóm consumer và nơi lưu mới.

### 16.3. File/attachments trong event

Không nhét file ảnh, PDF hoặc OCR text vào message chỉ để giảm số lần gọi API nếu consumer không cần nội dung. Có thể dùng **documentRef và đường truy cập có phân quyền, có thời hạn**, đánh giá khả năng hoạt động offline khi cần.

## 17. Default log, trace, APM và telemetry

Một hệ thống có form tối giản vẫn có thể làm lộ dữ liệu nếu gateway hoặc logger **ghi nguyên request/response body theo mặc định**.

Các điểm thường bị bỏ quên:

- Reverse proxy/gateway bật body capture.
- Exception handler in request DTO hoặc entity.
- Logging interceptor ghi JSON trước validation.
- APM lưu query string, HTTP headers hoặc span attributes có PII.
- Retry job và DLQ lưu bản copy raw event.
- Metrics labels dùng email, số điện thoại hoặc token người dùng.
- Debugging đính kèm payload production vào ticket.
- CI artifact hoặc screenshot lưu dữ liệu người dùng thật.

### 17.1. Audit tối thiểu nhưng đủ giải trình

~~~json
{
  "event": "fulfillment.validation.rejected",
  "operation": "CHOOSE_FULFILLMENT",
  "reasonCode": "UNAPPROVED_FIELD",
  "schemaVersion": "v4",
  "policyRef": "minimal-field-default-v2",
  "correlationRef": "CORR-DEMO-031"
}
~~~

Đừng echo raw field value hoặc toàn request trong lỗi. Ngay cả orderRef/correlationRef cũng có thể liên kết tới hồ sơ, nên audit có quyền, purpose và retention riêng.

### 17.2. Telemetry chỉ đo điều cần đo

Nếu muốn biết người dùng có bỏ qua trường optional hay không, có thể dùng **bộ đếm tổng hợp** hoặc sự kiện metadata được đánh giá. Không gửi **giá trị của field** vào analytics chỉ để đo tỷ lệ điền. Khi đo lường tạo lịch sử cá nhân, cần xem lại mục đích và tính cần thiết của bản thân telemetry.

## 18. Retention mặc định không phải “giữ đến khi cần”

Tập field tối thiểu còn phải có **thời gian giữ tối thiểu phù hợp nhiệm vụ**. Một trường cần ở bước giao hàng có thể hết mục đích trước bản ghi giao dịch được lưu theo nghĩa vụ riêng.

| Bản sao | Mục đích | Default cần xem xét |
| --- | --- | --- |
| Dữ liệu nghiệp vụ trong DB | Hoàn thành và chứng minh nhiệm vụ | Lifecycle theo loại hồ sơ và nghĩa vụ đã duyệt |
| Field optional | Tiện ích cho một workflow | Kết thúc cùng mục đích, không tự kéo dài theo toàn profile |
| Session/cache | Xử lý request hoặc trạng thái tạm | TTL và invalidation rõ |
| Temporary upload | OCR/xác minh | Cleanup khi hoàn tất, hủy hoặc lỗi |
| Event/DLQ | Truyền và retry | TTL, không giữ raw thừa |
| Audit/log | An ninh và chẩn đoán | Metadata tối thiểu, lịch riêng |
| Export/email | Cung cấp bản sao cho recipient | Recipient, hạn dùng và quyền tải riêng |
| Backup/object version | Phục hồi hệ thống | Lịch backup, ngăn dữ liệu đã hết hạn bị dùng lại |
| Test/CI | Xác minh phần mềm | Synthetic data, cleanup artifacts |
| External provider | Dịch vụ được phê duyệt | Purpose, onward sharing, retention và điều kiện kết thúc |

Không đặt số ngày giả định là nghĩa vụ pháp lý chung. Việc xác định thời hạn phụ thuộc purpose, loại tài sản, nghĩa vụ hoặc ngoại lệ đã được xác minh.

### 18.1. Default “không thu thêm” khi chưa rõ thời hạn

Nếu một field mới chưa xác định được mục đích, owner và retention, không nên mở đường thu mới chỉ vì database còn dung lượng. Một quyết định **Needs review** là trạng thái quản trị có ý nghĩa; đừng biến thành **Keep indefinitely**.

## 19. Default trong backup, restore và nonproduction

### 19.1. Backup

Backup cần để khôi phục có thể chứa dữ liệu có nhãn nhạy cảm. Privacy by default không nhất thiết loại bỏ backup cần cho tính sẵn sàng, nhưng đòi hỏi:

- quyền truy cập backup hạn chế theo nhiệm vụ;
- không dùng backup như nguồn phân tích, test hoặc export chung;
- vòng đời, versioning và restore đã được xét;
- sau restore, quyền, nhãn, trạng thái xóa/hạn chế xử lý được đối soát;
- không phát lại file export hoặc dữ liệu đã hết hạn chỉ vì nó xuất hiện trong snapshot cũ.

### 19.2. Dev, staging và QA

Mặc định **synthetic/test fixtures** với trường và tình huống tương đương, không tự copy dữ liệu production sang test. Nếu một ngoại lệ hợp lệ đòi dùng dữ liệu thật, phải có owner, purpose, giảm dữ liệu, quyền, log, thời hạn và cleanup theo chính sách riêng. Nhãn **test_only** không tự biến bản copy production thành dữ liệu giả.

### 19.3. Dữ liệu đã xóa vẫn có thể tồn tại ở bản sao

Xóa field trong DB chính không tự xóa cache, export, event cũ, backup, provider hay file người dùng đã tải. Phải định nghĩa **phạm vi xóa, ngoại lệ và trạng thái xử lý từng bản sao**, tránh hứa “xóa toàn bộ ngay lập tức” khi chưa có bằng chứng.

## 20. Trường free text và file upload: Default có mức rủi ro khác

Một text box **“Ghi chú khác”** có thể nhận thông tin thẻ, sức khỏe, giấy tờ định danh hoặc dữ liệu của bên thứ ba mà schema không dự đoán được. Một file upload “không bắt buộc” có thể chứa khuôn mặt, chữ ký, QR, EXIF GPS, thumbnail và text OCR.

### 20.1. Default an toàn cho free text

- Ưu tiên **tùy chọn có cấu trúc** nếu đáp ứng được nghiệp vụ.
- Chỉ mở text tự do ở task thực sự cần.
- Giới hạn độ dài, người nhận và thời hạn.
- Hướng dẫn không nhập dữ liệu không liên quan.
- Kiểm tra classification ở mức phù hợp, thừa nhận sai số scanner.
- Không tự gửi raw note vào event, log, analytics hoặc AI provider.
- Không dùng text tự do như nguồn huấn luyện sản phẩm khác khi chưa đánh giá.

### 20.2. Default cho file upload và OCR

- Không yêu cầu ảnh giấy tờ chỉ vì “có thể hữu ích”.
- Nếu có bước cần tài liệu, làm rõ **loại tài liệu, vùng cần xem, người nhận và thời gian giữ**.
- Xem liệu kết quả xác minh hoặc thuộc tính ít dữ liệu hơn có đủ cho consumer không.
- Nếu crop/redact, kiểm chứng pixel, lớp text, annotation và metadata.
- Quản lý ảnh nguồn, bản crop, OCR text, preview, embedding, cache và provider logs như các tài sản/bản sao riêng.
- Không cho client chỉ che bằng CSS rồi tải raw image/PDF xuống.

**Không tìm thấy dữ liệu nhạy cảm trong OCR không chứng minh file Public.** Độ bao phủ ảnh, chữ viết tay và yếu tố phi văn bản phải được review.

## 21. Field-level default và quyền theo nhãn

Một nguyên tắc privacy by default hữu ích là **quyền đọc một tài sản không tự mở quyền xem mọi field**.

Ví dụ:

| Vai trò/tác vụ | Dữ liệu được trả mặc định | Khi nào có thể xem raw |
| --- | --- | --- |
| Support xử lý trạng thái | orderRef, status, masked phone nếu cần | Chỉ nếu task riêng yêu cầu và có quyền |
| Shipping đang giao | Thông tin cần cho đơn được giao | Trong workflow, theo quan hệ và thời gian |
| Operations analytics | Chỉ báo cáo aggregate | Không mặc định cần raw customer fields |
| SRE | Mã lỗi, traceRef, service status | Không đọc raw body chỉ để debug |
| Data reviewer | Metadata, nhãn, evidence refs | Raw sample chỉ trong viewer và quyền được duyệt |
| QA | Dữ liệu giả | Không tự dùng production |
| External document recipient | Bản tài liệu đúng phạm vi | Theo yêu cầu/chính sách riêng |

### 21.1. Default-deny trong authorization không đồng nghĩa “không thể phục vụ”

Nếu policy thiếu nhãn hoặc PDP không truy cập được PIP, không nên **mở quyền raw** vì tiện. Nhưng một chức năng liên quan an toàn có thể cần đường xử lý khẩn cấp được phê duyệt và giám sát. Cần **break-glass có giới hạn, xác thực, mục đích, thời hạn và audit**, không để client tự bật cờ emergency.

### 21.2. Không hợp nhất danh sách người nhận khi conflict

Nếu hai policy khác nhau về recipient hoặc purpose, không chọn hợp nhất toàn bộ danh sách để giảm lỗi tích hợp. Phải review nguồn và phạm vi. Nếu classification có thứ tự trong cùng taxonomy mâu thuẫn, có thể áp mức bảo vệ tạm chặt hơn nhưng **không coi đó là quyết định phê duyệt cuối**.

## 22. Policy-as-code: Mặc định ít field

Pseudo YAML dưới đây là **đặc tả nguyên tắc**, không phải cú pháp sẵn có của một policy engine.

~~~yaml
policy_id: privacy_default_minimum_fields
version: 2
taxonomy_ref: company-classification-v2

defaults:
  unlisted_input_field: reject
  unreviewed_new_field: do_not_collect
  unapproved_secondary_purpose: not_enabled
  new_recipient: deny_until_approved
  raw_sensitive_value_in_operational_log: forbidden
  response_projection: explicit_allowlist
  unknown_label: needs_review

workflows:
  - id: CHECKOUT_PICKUP
    purpose: pickup_fulfillment
    input_fields:
      required: [orderRef, fulfillmentMode, pickupPointRef]
      forbidden: [deliveryAddress, birthDate, identityDocument]
    output_fields: [orderRef, status, pickupWindow]

  - id: CHECKOUT_DELIVERY
    purpose: delivery_fulfillment
    input_fields:
      required: [orderRef, fulfillmentMode, deliveryAddress]
      conditional: [apartmentUnit, deliveryNote]
      forbidden: [birthDate, identityDocument]
    output_fields: [orderRef, status, deliveryWindow]

  - id: ORDER_STATUS_NOTIFICATION
    purpose: approved_order_notification
    recipient: notification_service
    output_fields: [orderRef, status, notificationRef]
    forbid_fields: [recipientPhone, deliveryAddress, paymentMethod]

governance:
  require_field_purpose_owner: true
  require_policy_review_on_schema_change: true
  require_server_side_row_and_field_authorization: true
  prevent_unapproved_raw_export: true
  attach_retention_policy_per_copy: true
  require_runtime_reverification: true
~~~

### 22.1. Những giới hạn của pseudo policy

Các danh sách field cần **định nghĩa nested paths** rõ (ví dụ deliveryAddress.apartmentUnit) trong engine thật. Policy phải kết nối với DTO, schema validation, API, DB projection, event producer, logger và lifecycle. **Chỉ tạo YAML không làm backend tự thực thi.**

Không có quy tắc phổ quát rằng mọi chức năng đều phải bật/tắt bằng consent. Khi cấu hình một mục đích thứ cấp, phải tham chiếu điều kiện xử lý phù hợp với trường hợp cụ thể.

## 23. Giả mã enforcement tại điểm thu và điểm chia sẻ

~~~text
function processTaskRequest(actorToken, taskRef, requestBody):
    actor = authenticateAndAuthorize(actorToken, taskRef)
    workflow = loadTrustedWorkflowState(taskRef)
    purpose = resolveApprovedPurpose(workflow)
    policy = loadApprovedMinimumFieldPolicy(workflow, purpose)

    if policy missing or no owner:
        return SAFE_DENY_OR_REVIEW

    for incomingField in requestBody:
        if incomingField not in policy.allowedInputFields:
            rejectWithoutEchoingRawValue()

        if policy.state(incomingField) == DO_NOT_COLLECT:
            rejectWithoutEchoingRawValue()

        if policy.state(incomingField) == CONDITIONAL:
            if not policy.conditionHolds(workflow):
                rejectOrStripBeforeProcessing(incomingField)

    for requiredField in policy.requiredFor(workflow):
        if requestBody lacks requiredField:
            return SAFE_VALIDATION_ERROR

    normalizedInput = projectAndValidate(
        requestBody, policy.allowedInputFields
    )

    result = executeAuthorizedTask(actor, workflow, normalizedInput)

    outputFields = intersect(
        policy.outputFields,
        authorizedFieldsFor(actor, purpose, result.resource)
    )
    output = result.project(outputFields)

    emitOnlyApprovedEventProjections(result, purpose)
    auditMetadataOnly(actor, workflow, policy, result)
    return output

# Phải xử lý nested fields, null/missing, concurrency,
# request-body logging ở ingress và lỗi từ các provider.
~~~

### 23.1. Quy tắc quan trọng: Giảm trước khi xử lý

Nếu middleware ghi toàn body **trước** khi bước project/validate chạy, dữ liệu thừa đã bị thu vào log. Vì vậy cấu hình logging ở ingress, reverse proxy, APM và error handlers là một phần của privacy by default, không thể giao tất cả cho service layer.

### 23.2. Không coi không có field là không có dữ liệu

Một field bị bỏ trong request vẫn có thể được service **suy ra, lấy từ profile khác, gán mặc định hoặc tái sử dụng từ cache**. Phải kiểm tra code paths tạo dữ liệu mới và quyền truy cập các nguồn liên quan.

## 24. Chặn thay đổi mặc định khi phát triển tính năng

Một thay đổi có thể làm hệ thống thu thêm dữ liệu mà không ai sửa form:

- Thêm field vào entity rồi tự serialize ở API response.
- Bật auto-collect request headers/query strings trong APM.
- SDK analytics nâng phiên bản, tự thêm user properties.
- Bật một feature flag dẫn tới field được prefill hoặc yêu cầu mới.
- Dùng DTO mới chia sẻ nhiều operation hơn dự kiến.
- Event schema thêm raw field cho mọi subscriber.
- Thêm consumer vào topic chứa dữ liệu lịch sử.
- Thay DB default từ null sang một giá trị nghiệp vụ gây suy diễn.
- Chuyển dữ liệu thật sang staging để test một trường mới.
- Worker export dùng SELECT * sau schema migration.
- Dùng upload/AI provider khác với chính sách lưu mới.

Vì vậy, **thay đổi schema, default UI, data contract, telemetry, recipient và retention** nên kích hoạt review, không chỉ những PR có nhãn “security”.

### 24.1. Review ở pull request

Một checklist PR nên yêu cầu trả lời:

1. Field mới phục vụ mục đích và workflow nào?
2. Có thể derive, giảm precision hoặc hoãn thu thập không?
3. UI có làm field thành required hoặc prefilled mặc định?
4. API có nhận field thừa hoặc serialize nguyên entity?
5. Những người nhận và bản sao nào được thêm?
6. Nơi lưu/retention/xóa thay đổi ra sao?
7. Có ảnh hưởng tới consent, quyền người dùng hoặc ngoại lệ đã xác minh không?
8. Test đã chứng minh field **không xuất hiện ngoài contract** chưa?

Review phải có owner và evidence, không chỉ tick checkbox theo thói quen.

## 25. Kiểm thử privacy-by-default từ UI tới hệ thống phụ

Một bộ test cần kiểm tra **trạng thái mặc định khi người dùng chưa cấu hình gì và khi field bị bỏ qua**.

| Test case | Kỳ vọng |
| --- | --- |
| Người mới mở form đăng ký | Chỉ trường cần cho purpose hiện tại |
| Người dùng không điền optional field | Form và API hoàn tất nhiệm vụ hợp lệ |
| Trường không cần bị ẩn ở UI | API vẫn từ chối hoặc loại trước xử lý |
| Client gửi thêm birthDate trong checkout | Không lưu/phát ra ngoài, lỗi không echo giá trị |
| Nhánh PICKUP nhận deliveryAddress | Không xử lý trường ngoài nhánh |
| Nhánh DELIVERY thiếu address cần thiết | Validation chính xác nhưng không log raw body |
| Optional boolean = false | Không bị coi là missing |
| Optional numeric = 0 | Xử lý theo validation, không truthiness |
| PATCH thiếu key | Không tự xóa giá trị đang tồn tại nếu contract quy định giữ |
| PATCH explicit null | Thực thi ngữ nghĩa đã duyệt và kiểm tra quyền |
| DB default cho trường nhạy cảm | Không tự tạo giá trị giả hoặc trạng thái đồng ý |
| Role mới được tạo | Không tự có raw/bulk/export privileges |
| Response cho notification | Không kèm phone, address, payment |
| Event producer thêm field mới | Field không tự chảy vào mọi recipient |
| Analytics SDK hoạt động | Không thu optional values không có mục đích |
| Error handler và gateway | Không ghi raw request/response |
| Free text ghi chú | Giới hạn độ dài/người nhận/log |
| Ảnh đã che ở UI | Không để browser tải raw file trái quyền |
| Job export | Không tự thêm column mới qua SELECT * |
| Restore backup cũ | Không tái phát dữ liệu đã hết hạn hoặc bị hạn chế |
| Staging/CI | Không dùng production snapshot mặc định |
| Policy unknown/label conflict | Không tự coi Public và mở quyền |
| Lựa chọn phụ bị tắt | Không xử lý mục đích phụ chỉ vì dữ liệu đã có |
| Tính năng thiết yếu/khẩn cấp | Đường dự phòng được duyệt có kiểm soát và kiểm thử |

### 25.1. Given–When–Then cho form mặc định

~~~text
Given:
  - người dùng chọn PICKUP
  - contract chỉ cho orderRef, fulfillmentMode, pickupPointRef
When:
  - client gửi thêm deliveryAddress và birthDate
Then:
  - server không lưu hoặc chuyển hai field thừa
  - policy từ chối hoặc loại theo contract đã duyệt
  - logger, event, trace và audit không chứa raw values
  - client không được mở rộng schema bằng trường tự khai

Given:
  - người dùng để trống deliveryNote trong nhánh DELIVERY
When:
  - checkout hoàn tất
Then:
  - không có note giả tự được điền
  - API không bắt người dùng nhập bổ sung ngoài nhu cầu
  - không có note ở event nhận bởi analytics

Given:
  - service notification chỉ được nhận trạng thái
  - OrderEntity vừa thêm trường healthNote
When:
  - OrderStatusChanged được phát
Then:
  - notification payload không tự có healthNote
  - thay đổi ngoài allowlist phải qua review contract
~~~

### 25.2. Test cả đường lỗi và middleware

Một unit test cho DTO chưa đủ. Cần kiểm tra ingress logging, serializer, database writes, event payload, queue/DLQ, APM, file tạm, export, error response và backup/test fixtures. **Dữ liệu giả có pattern đặc trưng** giúp phát hiện rò rỉ trong môi trường kiểm thử mà không dùng PII thật.

## 26. Kiểm thử tính cần thiết chứ không chỉ kỹ thuật

Một hệ thống có thể hoàn toàn tuân theo schema nhưng schema lại chứa trường không cần. Vì thế cần kiểm thử **lý do tồn tại của field**.

### 26.1. Những câu hỏi để phản biện necessity

- Có chức năng cụ thể đã được triển khai dùng trường này chưa?
- Người dùng bỏ qua field thì kết quả chính có thất bại thật không?
- Có cách đo ít dữ liệu hơn thay vì nhận giá trị gốc không?
- Có phụ thuộc kỹ thuật nào khiến field bị xem là required dù nghiệp vụ không cần?
- Dữ liệu có được thu chỉ vì “để dùng cho AI/analytics sau này” không?
- Nếu field thuộc nhóm nhạy cảm, hậu quả khi sai hoặc lộ có vượt nhu cầu không?
- Người nhận nào thực sự cần field, thời gian bao lâu?
- Có khả năng sửa một mô hình dữ liệu rộng thành nhiều contract nhỏ không?
- Có phục vụ các nhóm người dùng có nhu cầu đặc biệt hoặc liên quan an toàn không?

Một trường **ít được sử dụng** chưa chắc không cần; có thể cực kỳ quan trọng trong một tình huống hiếm. Mặt khác, **tỷ lệ điền cao** không chứng minh tính cần thiết nếu UI đặt field nổi bật hoặc autofill.

### 26.2. Đánh giá quyết định theo bằng chứng

Kết quả review có thể là:

~~~text
KEEP_REQUIRED
KEEP_OPTIONAL_WITH_EXPLICIT_PURPOSE
MAKE_CONDITIONAL
DERIVE_LESS_PRECISE_VALUE
REMOVE_FROM_COLLECTION
REMOVE_FROM_EGRESS
NEEDS_EVIDENCE_OR_SPECIALIST_REVIEW
~~~

Các trạng thái này là quyết định governance. Chúng cần chỉ tới **asset, workflow, purpose, owner và policy version**, tránh một nhãn “optional” không có ngữ cảnh.

## 27. Metrics: Đo hiệu quả default mà không tạo thêm dữ liệu

| Metric | Câu hỏi giải đáp | Cần thận trọng |
| --- | --- | --- |
| Số field mặc định ở từng workflow | Form/API có phình rộng không? | Đếm field không đo đầy đủ rủi ro |
| Số field không có purpose/owner | Có khoảng trống governance không? | Metadata đủ chưa chứng minh thực thi |
| Tỷ lệ tác vụ hoàn tất khi bỏ optional | Optional có thật sự optional không? | Phải tách nhóm trường hợp đặc thù |
| Số field raw đã thay bằng status/aggregate | Có giảm độ chi tiết không? | Kiểm tra dẫn xuất có thể tái nhận diện |
| Tỷ lệ request bị chặn unknown fields | Có client gửi dữ liệu ngoài contract không? | Không log giá trị thừa để đo |
| Số response/event chứa field ngoài allowlist | Có drift khi schema đổi không? | Phụ thuộc độ bao phủ giám sát |
| Số telemetry properties có PII | Analytics có thu ngoài mục đích? | Cần kiểm tra SDK thực tế |
| Số bản sao test/backup quá hạn | Có tuân theo lifecycle không? | Không thể suy từ DB chính |
| Số quyền raw/export cấp mặc định | Mức độ tối thiểu quyền có hiệu lực? | Phải xem relationship và thời gian |
| Kết quả kiểm thử khi field missing | Hệ thống chịu được thiếu trường? | Không thay kiểm tra nhu cầu nghiệp vụ |
| Số thay đổi field được review | Có kiểm soát thay đổi? | Tránh review hình thức |
| Số ngoại lệ còn mở | Những trường hợp chưa rõ căn cứ? | Theo dõi owner, hạn xem lại |

Không nên tối ưu bằng cách **xóa nhiều field nhất** nếu làm giảm tính đúng, khả năng tiếp cận hoặc an toàn. Đo **dữ liệu không cần đã được loại** và **nhiệm vụ hợp lệ vẫn hoàn thành**.

### 27.1. Một metric cũng là hoạt động xử lý dữ liệu

Nếu muốn đo tỷ lệ bỏ qua ngày sinh, tránh ghi chính ngày sinh vào analytics. Nếu cần phân tích theo nhóm người dùng, xét xem nhóm có quá nhỏ hoặc có thể liên kết tới cá nhân không. **Telemetry phải tuân cùng nguyên tắc minimization**.

## 28. Trường hợp ngoại lệ, legacy và migration

Nhiều hệ thống đã có các trường thừa từ trước. Đổi default cần lộ trình, không chỉ sửa placeholder.

1. Lập inventory field và các đường thu/đọc/lưu/chia sẻ.
2. Xác định trường không còn purpose hoặc chỉ cần ở nhánh cụ thể.
3. Ghi quyết định của owner và đánh giá nghĩa vụ/ngoại lệ cho dữ liệu đã có.
4. Xóa câu hỏi khỏi UI hoặc chuyển sang progressive collection.
5. Cập nhật API contracts, deserializer, DTO, validation và service.
6. Chặn client cũ/webhook/import tiếp tục ghi field.
7. Sửa event, export, log, analytics, dashboard và provider integrations.
8. Đối soát database, cache, index, file, backup và staging.
9. Xử lý dữ liệu lịch sử theo lifecycle và điều kiện được duyệt; không DROP COLUMN mù quáng.
10. Kiểm chứng hành vi với schema version cũ và mới, rollback và restore.
11. Theo dõi những luồng còn dùng field để quyết định migration tiếp.
12. Chỉ đóng finding khi **hệ thống không còn thu/phát field sai** trong phạm vi đã kiểm tra.

### 28.1. Legacy clients

Một app mobile phiên bản cũ có thể tiếp tục gửi field đã bị loại khỏi UI mới. Policy nên xác định **reject hoặc strip có kiểm soát**, tương thích phiên bản trong thời gian có hạn nếu thực sự cần, và kế hoạch kết thúc. Không để “backward compatibility” biến thành quyền thu dữ liệu vô thời hạn.

### 28.2. Khả năng phục hồi khi thay đổi default

Với một field có ảnh hưởng hoạt động thiết yếu, rollout có thể cần monitor, canary hoặc đường dự phòng. Nếu buộc giữ một dữ liệu cho tình huống đặc thù, hãy **tách điều kiện và owner**, không để nó lại thành required toàn bộ người dùng.

## 29. Những sai lầm điển hình

**Sai lầm 1: “Optional nghĩa là mặc định riêng tư.”**  
Một trường optional vẫn có thể không cần, được prefill hoặc tự gửi sang hệ thống khác.

**Sai lầm 2: “Ẩn ở UI là không thu.”**  
API, middleware, SDK, webhook và client cũ vẫn có thể gửi field.

**Sai lầm 3: “Có DB DEFAULT thì dữ liệu hợp lệ.”**  
Giá trị mặc định có thể tạo một sự thật giả hoặc một tín hiệu đồng ý không có căn cứ.

**Sai lầm 4: “Null, missing, false và zero đều giống nhau.”**  
Cách hiểu sai có thể tạo dữ liệu, xóa nhầm hoặc kích hoạt mục đích phụ.

**Sai lầm 5: “Mask sau khi gửi vẫn an toàn.”**  
Raw value đã đến browser/consumer và có thể bị sao chép ở các điểm trung gian.

**Sai lầm 6: “Đã mã hóa thì cứ thu đủ cho tương lai.”**  
Mã hóa không chứng minh tính cần thiết hoặc hợp thức hóa purpose mới.

**Sai lầm 7: “Role nội bộ được xem mọi field.”**  
Vẫn phải có row, field, action, relationship và purpose phù hợp.

**Sai lầm 8: “Khả năng xuất CSV đi kèm với quyền đọc.”**  
Export tạo bản sao mới, người nhận và retention riêng.

**Sai lầm 9: “Một DTO dùng chung giúp nhất quán nên luôn tốt.”**  
Có thể vô tình mở rộng field cho mọi use case khi schema thay đổi.

**Sai lầm 10: “Bỏ khỏi database chính là đã xóa mọi nơi.”**  
Cache, event, provider, export, test, backup và file tải vẫn có thể tồn tại.

**Sai lầm 11: “Aggregate hoặc token đồng nghĩa Public.”**  
Cần đánh giá khả năng liên kết và suy luận.

**Sai lầm 12: “Cắt mọi thông tin nhạy cảm là bảo vệ người dùng.”**  
Thiếu dữ liệu thiết yếu ở một tác vụ an toàn có thể gây hại; cần đánh giá tình huống và giải pháp có điều kiện.

## 30. Tình huống xuyên suốt: Thiết kế lại default cho ứng dụng bán hàng

Một nền tảng có chức năng **đăng ký, checkout, giao hàng, thông báo và báo cáo**. Bản hiện tại:

- Form đăng ký hỏi **fullName, email, phone, birthDate, gender, homeAddress** dù tính năng chính chưa dùng hết.
- Trường **marketingUpdates** mặc định bật, và email giao dịch dùng chung danh sách với email chiến dịch.
- Checkout yêu cầu **deliveryAddress** cho cả giao tận nơi lẫn nhận tại điểm.
- Người dùng không nhập **secondaryPhone**, backend tự copy từ primaryPhone.
- Trường **deliveryNote** không giới hạn độ dài.
- API nhận trực tiếp CustomerEntity và trả lại toàn bộ object.
- Event **OrderCreated** chứa raw profile, payment reference và free text cho Notification, Shipping và Analytics.
- APM ghi raw request khi lỗi. Staging dùng bản snapshot production.
- Một job export toàn bộ profile ra CSV cho dashboard nội bộ.
- Retention của notes, cache, logs và chứng từ bị dùng chung một thời hạn.
- Ảnh giấy tờ được gửi sang provider OCR ngay khi người dùng tải lên, kể cả khi chưa có bước xác minh được duyệt.

### 30.1. Phân tích từng vấn đề

| Hiện trạng | Vấn đề privacy by default | Thiết kế lại |
| --- | --- | --- |
| Hỏi nhiều thông tin ở signup | Thu trước nhu cầu | Giảm field theo phương thức đăng ký được duyệt |
| marketingUpdates bật sẵn | Mở mục đích phụ mặc định | Phân biệt purpose; cơ chế lựa chọn phù hợp điều kiện áp dụng |
| DeliveryAddress luôn required | Không phân biệt workflow | Conditional cho DELIVERY, không thu ở PICKUP |
| Copy secondaryPhone | Tạo giá trị giả | Không tạo field khi không có nhu cầu và nguồn hợp lệ |
| Free text không giới hạn | Có thể thu nhiều dữ liệu nhạy cảm | Structured options, giới hạn, recipient/TTL |
| CustomerEntity làm DTO | Over-posting và oversharing | DTO/projection riêng cho mỗi operation |
| Full OrderCreated đến mọi consumer | Bản sao vượt mục đích | Event contracts theo từng recipient |
| Raw APM logging | Thu ngầm dữ liệu vào observability | Metadata-only, tắt/cấu hình body capture |
| CSV toàn bộ profile | Export ngoài phạm vi | Aggregate/report theo purpose, field/row allowlist |
| Staging copy production | Bản sao mới thiếu kiểm soát | Synthetic data, ngoại lệ có kiểm tra nếu cần |
| Chung retention | Giữ quá mức hoặc xóa sai hồ sơ | Lifecycle theo field/copy/purpose/nghĩa vụ |
| OCR mọi ảnh | Chia sẻ và lưu file ngoài nhu cầu | Chỉ xử lý khi có bước xác minh, input tối thiểu |

### 30.2. Mẫu contract tối thiểu

**Signup** — một ví dụ khi kênh liên hệ đã được lựa chọn:

~~~json
{
  "contactChannel": "EMAIL",
  "email": "demo@example.invalid"
}
~~~

Ví dụ này không có birthDate, gender, homeAddress hoặc tài liệu định danh. Địa chỉ email là dữ liệu giả trong miền được dành cho ví dụ.

**Checkout PICKUP**:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "POINT-DEMO-009"
}
~~~

**Checkout DELIVERY**:

~~~json
{
  "orderRef": "ORDER-DEMO-209",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "ADDRESS-DEMO"
  }
}
~~~

**Notification event**:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-209",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

**Operations aggregate**:

~~~json
{
  "reportPeriod": "WEEK-DEMO-04",
  "regionCode": "REGION-DEMO",
  "totalOrders": 120,
  "lateOrders": 9
}
~~~

Từng mẫu chỉ hợp lệ nếu đúng workflow/recipient và quyền liên quan. Đối với nhóm nhỏ, aggregate có thể cần đánh giá khả năng nhận diện trước khi chia sẻ.

### 30.3. Bài toán nâng cao: Người giao hàng cần dữ liệu khi offline

Giảm chia sẻ không có nghĩa cấm mọi local cache. Một người giao hàng có thể cần địa điểm và kênh liên lạc của **các đơn đã được giao**, ngay cả khi mất kết nối. Thiết kế cần:

- giới hạn đơn theo assignment hiện tại;
- chỉ cache đúng field phục vụ chuyến;
- bảo vệ dữ liệu trên thiết bị theo mô hình rủi ro;
- không lưu payment method hoặc hồ sơ khách ngoài nhiệm vụ;
- TTL/cleanup khi kết thúc chuyến hoặc đổi ca;
- tránh raw data trong crash logs, debug telemetry và file export;
- quy trình xử lý thiết bị thất lạc hoặc assignment bị thu hồi;
- phương án an toàn khi cần xử lý một nhiệm vụ thiết yếu mà mạng không sẵn.

Đây là **minimization theo ngữ cảnh**, không phải cắt giảm mù quáng.

### 30.4. Kế hoạch chuyển đổi

1. **Inventory** toàn bộ field và bản sao; phân loại nhạy cảm và ghi rõ purpose.
2. Định nghĩa các trạng thái Required/Optional/Conditional/Derived/Do not collect theo task.
3. Review riêng signup, pickup, delivery, notification, shipping và analytics.
4. Sửa UI, microcopy, validation, feature defaults và prefill.
5. Tách DTO/JSON Schema; chặn mass assignment và unknown fields.
6. Tạo projection/server-side masking theo actor, row, field và purpose.
7. Tách event schema theo recipient; không serialize nguyên entity.
8. Giảm logging/APM và sửa các đường lỗi đã ghi raw payload.
9. Giảm export, thu hẹp người nhận, bảo vệ file và signed URL nếu có.
10. Dùng synthetic fixtures trong CI/staging.
11. Xác minh vòng đời DB/cache/event/log/backup/OCR/export, xử lý dữ liệu lịch sử theo policy.
12. Kiểm thử end-to-end, theo dõi số field và bản sao còn vượt scope.
13. Ghi owner, version, quyết định và trigger review lại.

### 30.5. Tiêu chí nghiệm thu

- Trên form mặc định chỉ xuất hiện field phục vụ tác vụ tương ứng.
- Người dùng có thể bỏ qua optional fields mà vẫn hoàn thành nhiệm vụ chính.
- Server không nhận/lưu field ngoài contract hoặc nhánh workflow.
- Không có giá trị giả tự sinh cho optional personal fields.
- Default của mục đích thứ cấp tuân thủ điều kiện xử lý và lựa chọn phù hợp.
- API/event/export không rò trường mới khi entity/schema thay đổi.
- Mỗi recipient nhận đúng subset; raw values không xuất hiện trong log và APM.
- Retention và deletion áp đúng bản sao, có ngoại lệ được duyệt nếu cần.
- Các quyền raw/export/bulk không được cấp rộng mặc định.
- Tính năng cần dữ liệu trong trường hợp đặc thù hoặc an toàn vẫn hoạt động theo thiết kế có điều kiện.
- Kết quả review có bằng chứng runtime và phạm vi chưa kiểm tra rõ ràng.

### 30.6. Câu hỏi tự kiểm tra

1. Khác biệt giữa privacy by design và privacy by default là gì?
2. Vì sao một field ghi Optional vẫn có thể vi phạm nguyên tắc tối thiểu?
3. Lớp nào có thể tự thu thêm dữ liệu dù UI không hiển thị trường?
4. Khi nào nên dùng conditionally required thay required?
5. Tại sao prefill thông tin nhạy cảm có thể tăng rủi ro?
6. Vì sao **false**, **0**, **null** và **missing** không đồng nghĩa?
7. Cột DB DEFAULT có thể tạo tín hiệu đồng ý sai như thế nào?
8. Vì sao DTO hẹp và field projection có giá trị hơn trả nguyên entity?
9. Một event ít field nhưng gửi toàn bộ khách hàng có chắc tối thiểu không?
10. Vì sao chỉ xóa field khỏi database nguồn chưa kết thúc vòng đời dữ liệu?
11. Khi nào một lựa chọn mục đích phụ không nên bật sẵn?
12. Làm sao chứng minh default tối thiểu qua log, event, test và backup?
13. Tại sao một chức năng an toàn cần dữ liệu hiếm không nên bị loại chỉ vì ít người dùng?
14. Cần kiểm tra gì khi schema hoặc analytics SDK thay đổi?

## 31. Checklist thiết kế Default field tối thiểu

Trước khi chấp thuận một flow mới hoặc thay đổi default, kiểm tra:

- **Purpose:** Nhiệm vụ có mục đích cụ thể, owner và điều kiện xử lý phù hợp.
- **Necessity:** Mỗi field có lý do; đã thử status/reference/aggregate/coarse thay raw.
- **Workflow:** Required, Conditional, Optional, Derived và Do not collect được phân biệt.
- **UI default:** Không hỏi trước, không prefill thừa, không thúc ép optional.
- **Purpose phụ:** Không tự bật thêm xử lý ngoài mục đích chính; đánh giá cơ chế lựa chọn.
- **API ingress:** Chỉ nhận allowlist, kiểm soát unknown và nested fields.
- **Value semantics:** Phân biệt missing/null/false/zero/default khi create/update.
- **DTO:** Không dùng entity quá rộng cho request/response.
- **Database:** Không tạo giá trị giả hoặc lưu cột không còn nhu cầu.
- **Labels:** Category/classification, provenance và conflict được xem xét.
- **Access:** Role, tenant, case, action và field/row authorization tại server.
- **Response:** Không trả thông tin ngoài nhu cầu recipient.
- **Event:** Producer giảm field trước egress; subscriber mới được review.
- **Files:** PDF/ảnh OCR/redaction đúng, CSV/XLSX không chứa nội dung ẩn thừa.
- **Logs:** Gateway, middleware, APM và errors không tự ghi raw payload.
- **Analytics:** Metrics ít dữ liệu, không dùng personal values làm labels.
- **Nonproduction:** Synthetic fixtures, không copy production mặc định.
- **Retention:** Từng field và bản sao có vòng đời, ngoại lệ nếu phù hợp.
- **Deletion:** Có quy trình cho cache/export/provider/backup và trạng thái sau restore.
- **Changes:** Schema, flags, SDK, recipient, purpose mới kích hoạt review.
- **Testing:** Có test default khi không thao tác, thiếu field, gửi thừa, lỗi, replay.
- **Evidence:** Có policy version, quyết định owner và bằng chứng runtime.

## 32. Tổng kết

**Default field tối thiểu** biến Privacy by Design thành một tiêu chí có thể triển khai và kiểm chứng: trong trạng thái bình thường, hệ thống **chỉ hỏi, nhận, tạo, lưu, trả và chia sẻ những thuộc tính cần thiết cho nhiệm vụ và mục đích đã được xác định**. Những gì chỉ cần ở một nhánh phải được kích hoạt có điều kiện; những gì có thể thay bằng trạng thái, mã tham chiếu hoặc số liệu tổng hợp không cần mặc định sao chép giá trị gốc.

Chuỗi thực hành là **xác định purpose → rà soát field necessity → chọn default UI và hành vi API tối thiểu → dùng DTO/schema/projection có allowlist → thực thi quyền theo field/record/recipient → giảm event/log/export → quản trị retention, xóa, backup, test → kiểm thử và xem xét lại khi thay đổi**.

Kết quả mong muốn không chỉ là một form gọn gàng, mà là một hệ thống có **mặc định bảo vệ quyền riêng tư ở mọi tầng dữ liệu**, phục vụ đủ các tác vụ hợp lệ nhưng không âm thầm tích lũy hoặc lan truyền thông tin ngoài nhu cầu, với bằng chứng thực thi và vòng đời rõ ràng.

