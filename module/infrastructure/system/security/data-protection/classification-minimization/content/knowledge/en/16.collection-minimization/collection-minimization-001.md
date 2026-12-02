# Chỉ thu trường cần thiết: thiết kế data minimization ngay tại điểm thu thập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **chỉ thu trường cần thiết** (*collect only necessary fields*) và vì sao thu ít dữ liệu ngay từ đầu có giá trị khác với masking hoặc xóa sau khi đã thu.
2. Phân biệt **trường bắt buộc trên giao diện**, **trường cần thiết cho mục đích cụ thể**, **trường tùy chọn** và **dữ liệu được phép xử lý theo điều kiện áp dụng**.
3. Lập **ma trận purpose–field–condition** để xác định trường nào được thu, ở độ chi tiết nào, vào thời điểm nào và cho những chủ thể nào.
4. Thiết kế form, API, DTO và kiểm tra phía server theo **allowlist/conditional requirement**, tránh mass assignment và tránh lưu hoặc chuyển những trường ngoài hợp đồng.
5. Chọn giải pháp ít dữ liệu hơn như **nhập theo lựa chọn, kết quả xác minh thay dữ liệu gốc, dữ liệu tổng hợp, thu đúng lúc và xử lý tạm thời**.
6. Kiểm soát dữ liệu thu gián tiếp qua SDK, telemetry, file upload, log, analytics, event, bên thứ ba và môi trường thử nghiệm.
7. Xây chính sách gắn nhãn, retention/xóa, giám sát và kiểm thử chứng minh hệ thống **không thu trường không cần** trong từng luồng nghiệp vụ.

> **Nguyên tắc trung tâm:** Trước khi thêm một trường vào form hoặc API, phải trả lời **“Trường này cần thiết cho kết quả nào, trong điều kiện nào, và nếu không có trường này thì bước nghiệp vụ cụ thể nào không thực hiện được?”**. Nếu chưa có câu trả lời có căn cứ, không nên thu trường đó chỉ vì có thể hữu ích về sau.

Bài thuộc chương **Data minimization thu thập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, áp dụng masking, giới hạn thu, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Chỉ thu trường cần thiết là gì?

**Collection minimization** là thiết kế hoạt động thu thập dữ liệu sao cho tổ chức **chỉ yêu cầu hoặc nhận những trường thực sự cần để thực hiện một mục đích đã xác định**, với độ chính xác, số lượng, phạm vi người và thời điểm tương xứng.

Một hệ thống đặt hàng có thể cần địa chỉ khi khách chọn **giao tận nhà**, nhưng không nhất thiết cần địa chỉ nhà khi khách chọn **nhận tại cửa hàng** hoặc mua **sản phẩm số**. Nếu form yêu cầu địa chỉ cho cả ba tình huống chỉ vì dùng chung một DTO, hệ thống đang đặt sự tiện lợi kỹ thuật lên trên yêu cầu dữ liệu thực tế.

### 1.1. Thu thập không chỉ là nhập liệu vào form

Dữ liệu có thể đi vào hệ thống qua:

- Người dùng nhập vào form web/mobile.
- Ứng dụng đọc dữ liệu có sẵn trên thiết bị.
- SDK thu telemetry, cookies hoặc thông tin thiết bị.
- API nhận payload từ đối tác.
- File import, webhook, event hoặc bản đồng bộ.
- Hệ thống tự suy ra và lưu thông tin từ các nguồn đã có.
- Tệp đính kèm, ảnh, tài liệu hoặc trường ghi chú tự do.
- Middleware tự động ghi request/response vào log.
- Analytics/AI pipeline trích thêm trường hoặc tạo dữ liệu dẫn xuất.

Vì vậy **“không hiển thị field trên UI” không đồng nghĩa “không thu field”**. Backend vẫn có thể chấp nhận trường ẩn hoặc giá trị thừa trong request; SDK vẫn có thể tự gửi định danh và dữ liệu vị trí mà màn hình không thể hiện.

### 1.2. Bốn câu hỏi về nhu cầu

| Câu hỏi | Ý nghĩa | Ví dụ |
|---|---|---|
| **Why?** | Vì mục đích và kết quả nào? | Giao một đơn hàng vật lý |
| **What?** | Field và mức chi tiết nào thật sự cần? | Địa chỉ nhận đủ để giao, không phải lịch sử GPS |
| **When?** | Cần tại bước nào và trong bao lâu? | Khi chọn giao tận nhà, không phải khi chỉ xem hàng |
| **Who?** | Dữ liệu thuộc đối tượng nào và bên nhận nào cần? | Người nhận của đơn được phân công |

Một trường có thể là **cần thiết** ở thời điểm thực hiện giao hàng nhưng **không cần thiết** để duyệt catalog hoặc báo cáo số lượng đơn.

## 2. Phân biệt necessity, required, optional và lawful processing

Đây là các khái niệm thường bị nhầm khi thiết kế collection.

### 2.1. Required trên UI không chứng minh necessity

Kỹ sư có thể đặt **required=true** cho trường ngày sinh để tránh dữ liệu null. Nhưng việc tránh null không chứng minh rằng **ngày sinh là cần thiết cho chức năng**.

Tương tự, cơ sở dữ liệu có cột **NOT NULL** không phải bằng chứng rằng yêu cầu người dùng nhập trường đó là phù hợp. Đây là **ràng buộc triển khai**, cần được thiết kế lại nếu nghiệp vụ không cần trường.

### 2.2. Optional không mặc nhiên được phép thu

Một trường **tùy chọn** vẫn có thể tạo ra xử lý dữ liệu thừa nếu:

- Không có purpose cụ thể.
- Form gợi ý người dùng nhập dữ liệu nhạy cảm không cần.
- Dữ liệu tự động được ghi giữ dù không ai dùng.
- Giá trị được chuyển sang log, analytics hoặc đối tác ngoài phạm vi.
- Người dùng không hiểu cách dữ liệu sẽ được sử dụng.

Trước khi thêm một trường optional, vẫn cần xác định **mục đích hợp lệ, nhu cầu thực tế và cách quản lý vòng đời**.

### 2.3. “Cần cho nghiệp vụ” và “được phép xử lý” là hai bước

Một trường có thể giúp cải thiện tính năng nhưng vẫn cần xem xét điều kiện pháp lý, hợp đồng hoặc quyền riêng tư áp dụng trước khi thu. Ngược lại, có điều kiện xử lý phù hợp **không có nghĩa có thể thu mọi dữ liệu liên quan**.

Để tránh đánh đồng:

| Khái niệm | Câu hỏi trọng tâm |
|---|---|
| **Business necessity** | Không có dữ liệu này, mục đích hoặc bước nghiệp vụ có đạt được không? |
| **Data minimization** | Có thể dùng ít trường hơn, ít chi tiết hơn, đúng lúc hơn không? |
| **Legal/privacy review** | Hoạt động xử lý có đáp ứng điều kiện và nghĩa vụ áp dụng? |
| **Form/API requirement** | Thiết kế kỹ thuật sẽ yêu cầu hoặc chấp nhận gì? |
| **Security classification** | Dữ liệu đã cần thu phải được bảo vệ ở mức nào? |

Bài học không mặc định một cơ sở pháp lý cụ thể hoặc một thời hạn pháp lý chung cho mọi trường. Các quyết định đó phải dựa vào **quy định áp dụng và bối cảnh thực tế**.

## 3. Bài kiểm tra necessity trước khi thêm trường

Một trường mới nên có **quyết định có thể giải trình** chứ không chỉ tên gọi và kiểu dữ liệu.

### 3.1. Chuỗi câu hỏi thực hành

1. **Purpose:** tính năng cần tạo kết quả gì?
2. **Outcome dependency:** nếu bỏ trường, bước nào thật sự thất bại?
3. **Alternatives:** có thể dùng cờ, mã tham chiếu hoặc kết quả tổng hợp thay bản rõ không?
4. **Conditionality:** trường chỉ cần với một lựa chọn/tình huống nhất định không?
5. **Timing:** có thể đợi tới khi người dùng dùng tính năng mới thu không?
6. **Granularity:** có cần ngày sinh đầy đủ hay chỉ ngưỡng tuổi; cần GPS chính xác hay chỉ thành phố?
7. **Scope:** cần một bản ghi/đơn hay cần toàn bộ lịch sử?
8. **Recipient:** ai phải đọc trường để hoàn thành công việc?
9. **Existing source:** dữ liệu đã có nguồn được phép dùng lại hay không cần nhập lại?
10. **Retention:** khi mục đích xong, trường còn lý do giữ riêng hay phải xóa/hạn chế?
11. **Risk:** nếu bị lộ, suy luận, dùng sai hoặc ghi vào log thì hậu quả gì?
12. **Approval:** owner nào xác minh necessity và điều kiện xử lý?

**Không trả lời được một câu hỏi chưa chắc nghĩa là phải bỏ tính năng**, nhưng cần xác định khoảng trống và người chịu trách nhiệm trước khi mở rộng thu thập.

### 3.2. Quy tắc quyết định minh họa

~~~mermaid
flowchart TD
    A["Đề xuất thu field mới"] --> B["Xác định purpose và kết quả cần đạt"]
    B --> C{"Trường có cần cho kết quả?"}
    C -- "Không" --> D["Không thu field"]
    C -- "Chưa rõ" --> E["NEEDS_REVIEW; chưa mở đường thu mới"]
    C -- "Có" --> F{"Có phương án ít dữ liệu hơn?"}
    F -- "Có" --> G["Chọn biểu diễn tối thiểu"]
    F -- "Không" --> H["Giữ field đề xuất có căn cứ"]
    G --> I["Xác định condition, timing và recipient"]
    H --> I
    I --> J["Xem điều kiện xử lý và tác động"]
    J --> K{"Được phê duyệt theo policy?"}
    K -- "Không/chưa" --> E
    K -- "Có" --> L["Contract + validation + test + retention"]
    L --> M["Giám sát và đánh giá lại khi thay đổi"]
~~~

Sơ đồ là khung ra quyết định, không thay thế quá trình pháp lý hoặc kiểm soát nội bộ có thẩm quyền.

## 4. Phân loại quyết định đối với từng field

Một taxonomy necessity có thể gồm:

| Quyết định | Ý nghĩa | Hành động triển khai |
|---|---|---|
| **REQUIRED** | Thật sự cần cho mục đích ở đúng bước đang xét | Yêu cầu ở bước phù hợp |
| **CONDITIONAL** | Chỉ cần khi một điều kiện nghiệp vụ xảy ra | Validate theo condition, không bắt buộc ở luồng khác |
| **OPTIONAL_WITH_PURPOSE** | Hỗ trợ một tính năng tùy chọn với purpose rõ ràng | Không mặc định thu; giới hạn cách dùng |
| **DERIVED_ONLY** | Chỉ cần kết quả biến đổi, không cần bản rõ ở đích | Tính trong boundary có quyền, không xuất raw |
| **EPHEMERAL** | Cần xử lý tạm thời, không cần lưu dài hạn | TTL hoặc xử lý trong phiên theo policy |
| **NOT_NECESSARY** | Không cần cho purpose đang xét | Không yêu cầu, không nhận/lưu/chia sẻ |
| **NEEDS_REVIEW** | Chưa đủ căn cứ | Không mở rộng thu thập cho tới khi có quyết định |

Tổ chức có thể đặt tên khác; quan trọng là quy tắc phải **có ý nghĩa thực thi và có thể kiểm chứng**.

### 4.1. Một field có thể có nhiều quyết định

Với **shipping_address**:

- **PHYSICAL_DELIVERY:** CONDITIONAL khi người dùng chọn giao tận nhà.
- **DIGITAL_DELIVERY:** NOT_NECESSARY.
- **IN_STORE_PICKUP:** NOT_NECESSARY đối với địa chỉ nhà.
- **OPERATIONS_REPORTING:** DERIVED_ONLY nếu chỉ cần khu vực giao.
- **INCIDENT_DIAGNOSTICS:** NOT_NECESSARY trong log thông thường.

Không có giá trị necessity chung duy nhất cho mọi mục đích.

### 4.2. Mức bảo vệ không thay thế quyết định thu

Trường **AUTHENTICATION_SECRET** có thể được phân loại rất cao. Nhưng nếu nghiệp vụ không cần lưu raw token, lựa chọn đúng là **không lưu** hoặc không cho token đi vào đường dữ liệu đó, thay vì ghi “HIGHLY_SENSITIVE” rồi giữ vô thời hạn.

## 5. Ma trận purpose–field trong nền tảng đặt hàng

Giả sử hệ thống có ba phương thức hoàn tất đơn:

1. **HOME_DELIVERY:** giao sản phẩm vật lý tận địa chỉ.
2. **STORE_PICKUP:** khách đến điểm nhận đã chọn.
3. **DIGITAL_DELIVERY:** cung cấp sản phẩm số qua tài khoản hoặc kênh phù hợp.

### 5.1. Bảng ra quyết định

| Field | HOME_DELIVERY | STORE_PICKUP | DIGITAL_DELIVERY | Lý do chính |
|---|---|---|---|---|
| order_id | REQUIRED | REQUIRED | REQUIRED | Định danh giao dịch |
| selected_items | REQUIRED | REQUIRED | REQUIRED | Tạo và tính đơn |
| fulfillment_method | REQUIRED | REQUIRED | REQUIRED | Chọn luồng |
| shipping_address | CONDITIONAL/REQUIRED trong luồng này | NOT_NECESSARY | NOT_NECESSARY | Chỉ giao tận nhà cần địa chỉ |
| pickup_store_id | NOT_NECESSARY | REQUIRED | NOT_NECESSARY | Xác định nơi nhận |
| customer_email | CONDITIONAL theo thông báo và thiết kế tài khoản | CONDITIONAL | CONDITIONAL khi là kênh phân phối | Không mặc định phải thu email cho mọi chức năng |
| contact_phone | CONDITIONAL khi cần liên hệ giao nhận | CONDITIONAL nếu phương thức nhận cần | NOT_NECESSARY nếu không có use case | Không yêu cầu chỉ để đủ cột |
| precise_device_gps | NOT_NECESSARY nếu đã có địa chỉ | NOT_NECESSARY nếu chọn cửa hàng thủ công | NOT_NECESSARY | Tránh theo dõi không cần |
| date_of_birth | NOT_NECESSARY trừ nghiệp vụ/điều kiện riêng | Tương tự | Tương tự | Không thu theo mặc định |
| payment_reference | CONDITIONAL theo phương thức thanh toán | CONDITIONAL | CONDITIONAL | Ưu tiên tham chiếu, tránh thông tin thanh toán thừa |
| support_note | OPTIONAL_WITH_PURPOSE nếu cần hướng dẫn giao | CONDITIONAL theo tình huống | Thường NOT_NECESSARY | Giới hạn văn bản tự do |

**Mức REQUIRED trong cột** nghĩa là cần cho **luồng giả định đó**, không phải bắt buộc ở mọi hệ thống hoặc đáp ứng sẵn các điều kiện xử lý.

### 5.2. Thiết kế form theo lựa chọn

Luồng phù hợp:

- Khi người dùng chỉ duyệt hàng: không yêu cầu địa chỉ.
- Khi người dùng chọn **giao tận nhà**: mở trường địa chỉ cần thiết.
- Khi chọn **nhận tại cửa hàng**: yêu cầu cửa hàng/điểm nhận, không bắt nhập địa chỉ nhà.
- Khi chọn **giao sản phẩm số**: yêu cầu đúng thông tin để cấp quyền hoặc phân phối sản phẩm.
- Khi chuyển phương thức: loại các trường không còn cần khỏi request, rà soát dữ liệu đã được lưu tạm.

Ẩn trường bằng CSS nhưng vẫn gửi giá trị cũ trong payload **không phải** giảm thu thập.

### 5.3. Tách “thu đủ để chạy” khỏi “thu để tiện sau này”

Một nhóm vận hành đề xuất lấy số điện thoại của mọi khách vì **“biết đâu cần gọi”**. Cần hỏi:

- Có kịch bản cụ thể không?
- Có thể dùng kênh tài khoản/email đã có khi cần?
- Chỉ những đơn có tình huống giao nhận khó mới cần liên hệ?
- Có thể để người dùng chọn kênh liên hệ phù hợp?
- Dữ liệu sẽ được chia sẻ với ai và giữ bao lâu?

Mục đích mơ hồ không nên biến một trường thành REQUIRED.

## 6. Thu theo thời điểm cần thiết: progressive collection

**Progressive collection** chia thu thập thành các bước phù hợp với tiến trình nghiệp vụ, tránh lấy trước mọi dữ liệu cho mọi tính năng có thể dùng trong tương lai.

### 6.1. Ví dụ onboarding

Thay vì một form tạo tài khoản yêu cầu tên đầy đủ, địa chỉ, số điện thoại, ngày sinh, giấy tờ, vị trí và thông tin thanh toán:

- **Tạo tài khoản:** chỉ thu định danh và yếu tố cần cho phương thức đăng ký/xác thực đã chọn.
- **Đặt đơn vật lý:** thu địa chỉ giao khi khách chọn giao tận nơi.
- **Chọn kênh thông báo:** yêu cầu đúng kênh liên hệ theo lựa chọn.
- **Chức năng có điều kiện riêng:** chỉ yêu cầu dữ liệu bổ sung sau khi xác định thật sự cần và đáp ứng điều kiện xử lý.

Điều này có thể giảm **drop-off của form**, nhưng lợi ích chính trong bài này là **giảm dữ liệu bị thu và lan truyền không cần**.

### 6.2. Thu đúng lúc khác với giữ ngắn hạn

Nếu chức năng cần vị trí một lần để tìm điểm nhận gần nhất, có thể xử lý trong request hoặc phiên ngắn. Tuy nhiên:

- Thu đúng một lần vẫn cần xác định mục đích và điều kiện phù hợp.
- TTL ngắn không hợp thức hóa việc thu dữ liệu quá chi tiết.
- Cần kiểm tra log và analytics có vô tình tạo lịch sử vị trí hay không.
- Người dùng từ chối quyền vị trí nên có lựa chọn thủ công khi tính năng cho phép.

### 6.3. Không dùng thông tin được lưu sẵn vô điều kiện

Dữ liệu đã được thu ở một chức năng **không mặc nhiên** được dùng ở chức năng khác. Ví dụ địa chỉ giao hàng đã lưu không tự động trở thành đầu vào hợp lệ cho phân tích hành vi hoặc chiến dịch quảng cáo cá nhân.

Trước khi tái sử dụng, cần đánh giá purpose mới, necessity, người nhận, phân loại, điều kiện xử lý và retention.

## 7. Chọn độ chi tiết tối thiểu

Minimization không chỉ giảm **số cột**, mà còn giảm **lượng thông tin trong mỗi giá trị**.

### 7.1. Dùng kết quả thay vì dữ liệu gốc

| Kết quả cần | Dữ liệu thô dễ bị thu quá mức | Phương án ít dữ liệu hơn |
|---|---|---|
| Kiểm tra đạt một ngưỡng tuổi | Ngày/tháng/năm sinh đầy đủ | Cờ đạt ngưỡng hoặc kết quả xác minh phù hợp |
| Tìm điểm nhận tại một vùng | Lịch sử GPS liên tục | Vị trí theo phiên hoặc khu vực nhập |
| Báo cáo số đơn theo quận | Địa chỉ từng người trong warehouse | Mã vùng và số lượng tổng hợp sau review |
| Xác minh email đã được kiểm tra | Bản sao toàn bộ email trong nhiều hệ thống | Kết quả xác minh hoặc tham chiếu khi phù hợp |
| Phân quyền vào một đơn | Toàn bộ hồ sơ cá nhân của khách | Order ID, assignment và quyền theo bản ghi |
| Chẩn đoán lỗi API | Request/response body nguyên văn | Mã lỗi, route chuẩn hóa, trace ID |
| Kiểm thử điều kiện biên | Snapshot production | Bộ dữ liệu synthetic có đặc điểm cần kiểm tra |

Không phải mọi kết quả đơn giản đều có thể thay dữ liệu gốc trong mọi kiến trúc. Reviewer cần kiểm tra **tính đúng của nghiệp vụ, dữ liệu có thể suy luận lại và ranh giới hệ thống**.

### 7.2. Vị trí: chính xác hay gần đúng?

Một API thời tiết cần dự báo cho thành phố có thể chỉ cần tên thành phố, không cần lat/long chính xác. Một đơn giao tận nhà có thể cần địa chỉ cụ thể, nhưng không cần GPS thiết bị của khách mỗi phút.

Giảm độ chi tiết vị trí không tự bảo đảm ẩn danh: mã vùng nhỏ hoặc chuỗi vị trí gần đúng theo thời gian vẫn có thể liên kết tới cá nhân.

### 7.3. Thời gian và lịch sử

Nếu chỉ cần thống kê theo ngày, không nhất thiết giữ mọi timestamp đến độ phân giải mili-giây ở dataset báo cáo. Nếu chỉ cần trạng thái hiện tại, cân nhắc có phải lưu mọi trạng thái trước đó hay không.

**Lưu ý:** Có những mục đích cần lịch sử để đối chiếu hoặc điều tra hợp lệ. Không nên xóa mù quáng; cần quyết định theo purpose và nghĩa vụ áp dụng.

## 8. Thiết kế API không nhận trường thừa

Frontend chỉ là một phần. **Backend phải thực thi** field minimization, vì client có thể cũ, lỗi, bị chỉnh sửa hoặc cố tình gửi field ngoài hợp đồng.

### 8.1. Anti-pattern: dùng entity làm request

Ví dụ JSON request không phù hợp khi tạo đơn nhận tại cửa hàng:

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_01",
  "shipping_address": "DEMO_ADDRESS",
  "device_gps_history": ["DEMO_POINT_1", "DEMO_POINT_2"],
  "customer_profile": {
    "birth_date": "2000-01-01",
    "marketing_notes": "DEMO_NOTES"
  }
}
~~~

Nếu backend deserialize request vào một **entity lớn** và tự lưu các field có mặt, dữ liệu thừa đã đi vào hệ thống dù UI không cần.

### 8.2. Contract tối thiểu cho nhận tại cửa hàng

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_01",
  "items": [
    {
      "sku": "DEMO_SKU_01",
      "quantity": 1
    }
  ]
}
~~~

Contract minh họa không yêu cầu địa chỉ nhà, GPS history hoặc ngày sinh.

### 8.3. Contract cho giao tận nhà

~~~json
{
  "fulfillment_method": "HOME_DELIVERY",
  "delivery_destination": {
    "address_text": "DEMO_DELIVERY_ADDRESS"
  },
  "items": [
    {
      "sku": "DEMO_SKU_01",
      "quantity": 1
    }
  ]
}
~~~

Đây là ví dụ dữ liệu giả. Nếu nghiệp vụ cần thông tin liên hệ hoặc hướng dẫn giao thêm, hãy **định nghĩa điều kiện rõ** thay vì thêm toàn bộ profile khách vào request.

### 8.4. Không tin purpose do client tự khai

Một request có thể gửi **purpose=REPORTING**, nhưng client không được tự quyết định rằng việc thu email hoặc vị trí là hợp lệ. Backend phải kiểm tra:

- Workflow và tính năng đang thực hiện.
- Danh tính, vai trò và quyền.
- Mục đích đã được phê duyệt trong registry/policy.
- Điều kiện nghiệp vụ tương ứng.
- Các field allowlist và phạm vi bản ghi.

Không dùng một chuỗi purpose trong JSON làm bằng chứng đủ để nhận hoặc lưu dữ liệu.

## 9. DTO, validation và tách các luồng trong Spring Boot

Dưới đây là ví dụ cách tổ chức ý tưởng ở Java/Spring Boot. Mục tiêu không phải cung cấp project chạy độc lập, mà là minh họa **contract theo nhiệm vụ thay vì request entity đa dụng**.

### 9.1. Tách DTO theo tác vụ

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import java.util.List;

// Ví dụ DTO minh họa, không chứa dữ liệu người thật.
record OrderItemInput(
    @NotBlank String sku,
    @Positive int quantity
) {}

record PickupOrderRequest(
    @NotBlank String pickupStoreId,
    @NotEmpty List<OrderItemInput> items
) {}

record HomeDeliveryOrderRequest(
    @NotBlank String addressText,
    @NotEmpty List<OrderItemInput> items
) {}
~~~

Hai DTO không có **deviceGpsHistory**, **birthDate** hoặc **customerProfile** vì những trường đó không cần cho các tác vụ đã mô tả.

### 9.2. Tách endpoint hoặc validation theo condition

Có thể thiết kế:

~~~text
POST /orders/pickup
    -> PickupOrderRequest
    -> require pickupStoreId
    -> do not accept shippingAddress

POST /orders/home-delivery
    -> HomeDeliveryOrderRequest
    -> require delivery destination
    -> do not accept deviceGpsHistory
~~~

Nếu dùng **một endpoint** với nhiều loại phương thức, phải có validation có điều kiện tương đương:

~~~text
if fulfillmentMethod == HOME_DELIVERY:
    require valid deliveryDestination
    reject pickupStoreId if not applicable

if fulfillmentMethod == STORE_PICKUP:
    require approved pickupStoreId
    reject homeAddress and GPS history if not applicable

if fulfillmentMethod == DIGITAL_DELIVERY:
    require only delivery channel or account entitlement needed
    reject physical shipping fields
~~~

**Không nhận/lưu field ngoài contract** quan trọng hơn việc chỉ kiểm tra thiếu field bắt buộc.

### 9.3. Cấu hình Jackson và unknown properties

Trong một số hệ thống Spring Boot/Jackson, việc deserialize object có thể bỏ qua field không có trong DTO tùy cấu hình. Có hai vấn đề khác nhau:

- **Ignore unknown:** field thừa không đi vào object nhưng client có thể không biết request không phù hợp.
- **Reject unknown:** server trả lỗi nếu payload chứa field ngoài schema, giúp phát hiện gửi thừa sớm hơn.

Tổ chức có thể chọn **reject unknown fields** cho API nhạy cảm, nhưng cần kiểm tra cơ chế serializer và khả năng tương thích giữa các client. Dù chọn cách nào, phải chứng minh **field không được phép không được lưu, log hoặc chuyển tiếp**.

Ví dụ dùng cấu hình serializer để tăng nghiêm ngặt có thể phù hợp, nhưng không nên dựa **duy nhất** vào một flag nếu middleware đã log request body trước khi validation hoặc entity binder vẫn cho phép mass assignment.

### 9.4. Tránh mass assignment

Mass assignment xảy ra khi dữ liệu client gửi được ánh xạ hàng loạt vào object có những thuộc tính **không được phép chỉnh sửa**.

Ví dụ API cập nhật hồ sơ cho phép người dùng gửi thêm:

~~~json
{
  "display_name": "Tên thử",
  "role": "ADMIN",
  "account_status": "VERIFIED",
  "internal_risk_score": 0
}
~~~

Dù trường role không phải dữ liệu cá nhân nhạy cảm, việc nhận và ghi tùy ý cũng là lỗi kiểm soát. Thiết kế nên **tách request DTO với entity nội bộ, chỉ map các field được phê duyệt** và kiểm tra quyền.

### 9.5. Validation không thay thế purpose review

Một giá trị email có thể đúng định dạng, nhưng hệ thống vẫn không nên thu email nếu tác vụ không cần. Validation chỉ chứng minh giá trị **phù hợp ràng buộc kỹ thuật**, không chứng minh **có lý do thu**.

## 10. Không thu ngầm qua log, middleware và telemetry

Một API có DTO tối thiểu vẫn có thể thu thừa nếu các thành phần phụ ghi lại thông tin không cần.

### 10.1. Các điểm thu thập ngoài ý muốn

| Điểm thu | Ví dụ | Nguy cơ |
|---|---|---|
| **Access log** | URL chứa email, token hoặc địa chỉ | Tạo bản sao không có trong database nghiệp vụ |
| **Request logging filter** | Ghi toàn bộ request body | Lưu PII/secret trước khi validation |
| **Exception handler** | In input gây lỗi | Lộ dữ liệu vào log và tracing |
| **APM/Tracing** | Auto-capture header, query và payload | Tăng bên nhận và thời hạn lưu |
| **Analytics SDK** | Gửi device ID hoặc vị trí | Thu dữ liệu ngoài mục đích form |
| **Crash reporting** | Đính kèm state, screenshot hoặc file | Có thể chứa dữ liệu cá nhân |
| **Session replay** | Ghi thao tác và nội dung nhập | Có thể thu thông tin nhạy cảm không cần |
| **CI/test logs** | In biến môi trường hoặc dữ liệu thử thật | Tạo bản sao ở hệ thống phát triển |
| **Error monitoring của bên thứ ba** | Nhận payload chi tiết | Mở luồng cho recipient mới |

Một câu lệnh **log(request)** có thể phá vỡ toàn bộ thiết kế tối thiểu hóa, vì nó biến request tạm thời thành dữ liệu lưu dài hạn.

### 10.2. Log theo allowlist

Thay vì log toàn bộ payload, chỉ ghi metadata cần cho chẩn đoán:

~~~json
{
  "event_type": "ORDER_VALIDATION_FAILED",
  "route_template": "/orders/home-delivery",
  "error_code": "INVALID_DESTINATION",
  "trace_id": "DEMO_TRACE_ID",
  "duration_ms": 24
}
~~~

Không đưa địa chỉ nguyên văn, email, số điện thoại, token hoặc request body vào log mặc định. **Trace ID** cũng cần chính sách truy cập và retention phù hợp, không tự coi mọi metadata là công khai.

### 10.3. Dữ liệu bị từ chối vẫn có thể đã bị thu

Nếu client gửi trường **deviceGpsHistory** thừa và server trả 400, request body vẫn có thể đi qua proxy, WAF, middleware hoặc logger. Vì vậy:

1. Thiết kế client không phát dữ liệu không cần.
2. Hạn chế capture ở edge/logging.
3. Validate và từ chối ở backend.
4. Không ghi payload thô vào error response hoặc log.
5. Theo dõi dấu hiệu client cũ liên tục gửi trường thừa.

**Rejecting a field** không đồng nghĩa chưa từng tiếp nhận bytes của field. Mục tiêu là **không chủ đích thu, giữ, xử lý thêm hoặc lan truyền nội dung thừa** ở các tầng có thể kiểm soát.

## 11. File upload và free-text: đầu vào có lượng dữ liệu khó dự đoán

### 11.1. Một trường ghi chú có thể thu nhiều hơn dự kiến

Trường **delivery_comment** có thể được dùng để ghi “Giao ở cửa sau”, nhưng người dùng có thể nhập số giấy tờ, mật khẩu tạm hoặc thông tin hoàn cảnh riêng tư.

Nên thiết kế:

- Placeholder/hướng dẫn nói rõ **chỉ nhập thông tin cần cho mục đích giao hàng**.
- Giới hạn độ dài và loại nội dung nếu phù hợp.
- Không bắt buộc trường ghi chú nếu tác vụ không cần.
- Không hiển thị hoặc gửi nguyên ghi chú cho consumer không có nhiệm vụ.
- Có cơ chế redaction/kiểm tra nội dung bất thường khi phù hợp.
- Không dùng ghi chú cho analytics hoặc AI chỉ vì đã có sẵn.

Không giả định scanner không báo PII nghĩa là free-text luôn an toàn.

### 11.2. File upload theo loại hồ sơ cần

Một dịch vụ xác minh có thể yêu cầu tài liệu trong những tình huống riêng, nhưng không nên mặc định nhận **mọi giấy tờ hoặc toàn bộ kho ảnh** khi chỉ cần một kết quả xác minh.

Đặt rõ:

- Chấp nhận loại file nào cho purpose nào.
- Có thể nhận **trường trích xuất hoặc kết quả** thay cả file không?
- Dữ liệu nào cần che hoặc không lưu?
- File chứa metadata ẩn, ảnh nền hoặc nội dung phụ không cần?
- Ai được xem, lưu, tải và chia sẻ file?
- Khi nào file hoặc bản tạm phải hết hạn/xóa?

File được upload sai mục đích nên có quy trình từ chối hoặc xử lý an toàn, tránh vô tình giữ lâu vì “người dùng đã gửi”.

### 11.3. Giới hạn thu từ nguồn tự động

Một integration nhận payload lớn từ đối tác nên có **data contract và field allowlist**. Không cần lưu bản sao payload nguyên vẹn trước khi trích trường cần, trừ khi có mục đích, điều kiện và biện pháp riêng.

## 12. Không thu thừa qua bên thứ ba và SDK

Bên thứ ba có thể là **một điểm thu dữ liệu mới**, ngay cả khi ứng dụng của tổ chức chỉ dùng một phần output.

### 12.1. Trước khi tích hợp SDK

Cần hỏi:

1. SDK gửi những thuộc tính nào theo mặc định?
2. Có gửi định danh thiết bị, IP, vị trí, URL hoặc hành vi chi tiết không?
3. Có thể tắt auto-collection của những trường không cần không?
4. Thông tin được gửi cho recipient nào và trong mục đích gì?
5. SDK giữ dữ liệu, dùng lại và cung cấp quyền truy cập thế nào?
6. Tính năng có hoạt động nếu chỉ gửi tập thuộc tính tối thiểu không?
7. Có kiểm tra network payload thực tế sau khi nâng cấp SDK không?
8. Log/crash reporting có gửi nội dung nhập liệu hoặc bí mật không?

Không khẳng định SDK cụ thể thu hay không thu một trường khi chưa kiểm tra đúng **phiên bản, cấu hình và hợp đồng**.

### 12.2. Thiết kế sự kiện analytics

Anti-pattern:

~~~json
{
  "event": "PAGE_VIEW",
  "customer": {
    "email": "demo@example.invalid",
    "phone": "DEMO_PHONE",
    "home_address": "DEMO_ADDRESS",
    "order_history": ["DEMO_ORDER_1"]
  },
  "page": "product-detail"
}
~~~

Nếu mục đích chỉ là đếm lượt xem trang theo nhóm sản phẩm, analytics có thể chỉ cần:

~~~json
{
  "event": "PRODUCT_PAGE_VIEW",
  "product_group": "DEMO_GROUP",
  "event_day": "2026-01-01"
}
~~~

Ví dụ minh họa. Một hệ thống thực có thể cần một số định danh cho đo lường hợp lệ, nhưng mỗi trường phải được **chứng minh necessity và điều kiện xử lý**; không mặc định gửi toàn bộ customer object.

### 12.3. Không dùng consent như giấy phép thu vô hạn

Trong một số tình huống cần hỏi quyền/chấp thuận người dùng theo điều kiện áp dụng. Tuy nhiên **“người dùng đã đồng ý” không tự trả lời câu hỏi trường nào là cần thiết**, và không có nghĩa tổ chức được giữ mọi thuộc tính “để phòng khi cần”.

Hãy tách **quyền/căn cứ xử lý**, **mục đích**, **necessity** và **phạm vi thu thực tế**.

## 13. Kết hợp field label và collection minimization

Field label hữu ích khi liên kết với **purpose–necessity policy**; chỉ có nhãn sensitivity là chưa đủ.

### 13.1. Những chiều metadata nên có

| Thuộc tính | Ý nghĩa |
|---|---|
| **field_id** | Định danh logic của trường |
| **data_category** | Loại dữ liệu: PERSONAL_CONTACT, LOCATION_DATA... |
| **sensitivity** | Mức độ bảo vệ theo tác động |
| **purpose_id** | Mục đích được đánh giá |
| **necessity_decision** | REQUIRED, CONDITIONAL, NOT_NECESSARY... |
| **condition** | Điều kiện kích hoạt thu |
| **collection_point** | Form/API/SDK/import nhận dữ liệu ở đâu |
| **timing** | Khi nào mới được thu |
| **precision/granularity** | Độ chi tiết tối thiểu |
| **recipient_scope** | Những hệ thống/bên được nhận |
| **retention_policy_id** | Cách xử lý khi hết mục đích |
| **owner / review_state** | Ai phê duyệt và trạng thái |
| **lineage** | Nguồn và dữ liệu dẫn xuất |

### 13.2. Metadata YAML minh họa

~~~yaml
field_id: commerce.order.shipping_address
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
data_owner: order_data_owner
collection_point: CHECKOUT
source: USER_ENTERED
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    collection_timing: AFTER_FULFILLMENT_SELECTION
    precision_required: DELIVERABLE_ADDRESS
    permitted_recipients:
      - order_service
      - assigned_delivery_partner
  - purpose_id: STORE_PICKUP
    necessity: NOT_NECESSARY
    collection_allowed: false
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_ONLY
    collection_allowed: false
    permitted_representation: APPROVED_REGION_AGGREGATE
handling_policy_id: DELIVERY_ADDRESS_HANDLING_V1
retention_policy_id: RET_DELIVERY_ADDRESS_V1
review:
  state: NEEDS_REVIEW
  triggers:
    - NEW_FULFILLMENT_METHOD
    - NEW_RECIPIENT
    - NEW_PURPOSE
    - SCHEMA_CHANGE
~~~

Đây là **schema mẫu**, không phải metadata chính thức hoặc quyết định pháp lý đã được duyệt. Trạng thái **NEEDS_REVIEW** yêu cầu owner xử lý trước khi dùng để mở quyền.

### 13.3. Khi thiếu nhãn

Không được mặc định **unclassified = safe to collect**. Field mới có thể chứa dữ liệu nhạy cảm mà scanner chưa hiểu. Nên dùng trạng thái tạm hạn chế và review, nhất là khi field được đưa vào event, analytics, export hoặc hệ thống ngoài.

## 14. Architecture: giới hạn dữ liệu ngay từ các điểm vào

Một kiến trúc thu tối thiểu cần kiểm soát ở cả **form, API và luồng nội bộ**.

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"Chỉ trường của tính năng đã chọn"| FORM["Form theo purpose"]
    FORM --> API["API + validation + field allowlist"]
    API --> S["Service theo tác vụ"]
    S --> DB[("Purpose-scoped data store")]
    S -->|"Event tối thiểu"| EVENT["Consumer được phê duyệt"]
    S -->|"Dữ liệu theo đơn"| PARTNER["Đối tác được phân công"]
    S -->|"Chỉ metadata an toàn"| LOG[("Log/Trace")]
    DB -->|"Trường cần cho biến đổi"| AGG["Aggregation boundary"]
    AGG -->|"Chỉ số đã review"| BI[("Analytics")]
    DB -->|"Sao lưu có chính sách"| BK[("Backup")]
    SYN["Synthetic generator"] --> TEST[("Test environment")]
~~~

### 14.1. Các ranh giới quan trọng

- **UI → API:** frontend không phát field thừa; server kiểm tra lại.
- **API → service:** không dùng request object lớn để lưu hoặc phát sự kiện tùy tiện.
- **Service → event:** tạo payload riêng theo consumer.
- **Service → đối tác:** chỉ chuyển dữ liệu cần cho nhiệm vụ đã giao.
- **Service → log:** không tự động ghi request/response raw.
- **DB → BI:** dùng kết quả tổng hợp hoặc derived data đã review.
- **DB → backup:** bảo vệ tương ứng dữ liệu gốc, retention/restore rõ.
- **Production → test:** ưu tiên dữ liệu synthetic, không copy mặc định.

**Tối thiểu hóa tại điểm thu tốt hơn việc nhân dữ liệu thừa rồi mới tìm cách xóa tại nhiều nơi.**

### 14.2. Hệ thống có cần lưu bản request gốc?

Một số tác vụ có lý do kiểm toán hoặc đối chiếu để lưu payload gốc, nhưng phải có **mục đích và điều kiện rõ**, phân loại tương ứng, giới hạn quyền/retention và cơ chế xử lý dữ liệu ngoài dự kiến.

Không nên giữ mọi request raw như một “bảo hiểm cho debug” khi dữ liệu thừa không được kiểm soát.

## 15. Tái sử dụng dữ liệu, dữ liệu dẫn xuất và purpose creep

### 15.1. “Có sẵn” không đồng nghĩa “cần thiết”

Đội phân tích có thể thấy hệ thống đã lưu số điện thoại và địa chỉ khách, rồi muốn dùng chúng để xây hồ sơ tiếp thị. Cần đánh giá **mục đích mới**; dữ liệu ban đầu cần cho giao nhận không tự động cần cho marketing.

Một nguyên tắc:

~~~text
Existing data
    != automatically necessary for new purpose
    != automatically authorized for new recipient
    != automatically appropriate for new retention
~~~

### 15.2. Dữ liệu dẫn xuất có thể tạo thuộc tính mới

Kết hợp lịch sử đơn, địa chỉ và thời gian có thể suy luận thói quen đi lại, giờ sinh hoạt hoặc tình huống cá nhân.

Cho dù không thu thêm một field từ người dùng, tổ chức có thể **tạo mới một dữ liệu cá nhân dẫn xuất**. Vẫn cần review purpose, necessity, tác động và vòng đời.

### 15.3. Có thể phát triển tính năng mà không mở rộng thu thập

Trước khi mở request thu mới, xem có thể:

- Tính số liệu thống kê từ dữ liệu đã được xử lý phù hợp trong vùng có quyền.
- Dùng dữ liệu giả để nghiên cứu UX/định tuyến.
- Chỉ đưa kết quả kiểm tra cho bên sử dụng, không đưa dữ liệu nguồn.
- Giới hạn thử nghiệm ở những trường hợp được chọn với review tương ứng.
- Tắt hoặc loại những field bổ sung chưa chứng minh nhu cầu.

**Không được chọn giải pháp “đã có dữ liệu thì gửi luôn”** chỉ vì rẻ hơn về mặt kỹ thuật.

## 16. Data minimization trong event và job nền

### 16.1. Tránh serialize toàn bộ entity

Một event **OrderCreated** có thể chỉ cần mã đơn, trạng thái và thông tin routing được duyệt. Nếu serialize nguyên OrderEntity, mọi trường mới thêm vào entity có thể tự xuất sang hàng chục consumer.

Ví dụ event tối thiểu:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER_01",
  "state": "CREATED"
}
~~~

Một consumer giao hàng cần dữ liệu địa chỉ sẽ được cấp qua contract riêng, có quyền theo đơn và mục đích, thay vì mọi consumer đều thấy địa chỉ.

### 16.2. Batch job có thể thu “thừa” theo cách khác

Một ETL job:

~~~sql
-- Anti-pattern minh họa: lấy toàn bộ cột dù chỉ cần thống kê.
SELECT *
FROM orders;
~~~

Nếu bài toán chỉ đếm số đơn theo nhóm sản phẩm:

~~~sql
SELECT
    product_group,
    COUNT(*) AS order_count
FROM orders
GROUP BY product_group;
~~~

Mẫu SQL thứ hai giảm trường ở kết quả, nhưng vẫn cần kiểm tra **quyền đọc bảng nguồn, mục đích xử lý, nhóm quá nhỏ và rủi ro dữ liệu dẫn xuất**. Không mặc định một phép aggregate làm tập dữ liệu an toàn công bố.

### 16.3. Trường mới kích hoạt re-review

Khi thêm field **delivery_comment** vào OrderEntity, cần bảo đảm event, log và ETL **không tự hấp thụ** trường đó. Contract tests nên thất bại nếu trường chưa được review xuất hiện trong payload.

## 17. Retention, xóa và giảm bản sao: hỗ trợ nhưng không thay thế giảm thu

**Collection minimization** giúp giảm dữ liệu cần bảo vệ ngay từ đầu. Tuy nhiên, sau khi đã thu trường cần thiết, hệ thống vẫn phải quản lý vòng đời.

### 17.1. Dùng purpose để quyết định thời hạn

| Dữ liệu | Mục đích | Hướng xử lý vòng đời |
|---|---|---|
| Điểm vị trí dùng một lần để tìm cửa hàng | Tìm địa điểm gần nhất | Xử lý trong phiên/request nếu đủ |
| Địa chỉ giao một đơn | Giao hàng và các mục đích giữ được xác định | Giữ trong phạm vi cần, review các nghĩa vụ riêng |
| One-time verification code | Xác minh tại một bước | Vô hiệu hóa, dọn theo vòng đời đã duyệt |
| Email dùng cho kênh thông báo | Gửi thông báo đã xác định | Xem nhu cầu sau khi thông báo/kênh kết thúc |
| Báo cáo tổng hợp theo tuần | Vận hành thống kê | Policy riêng sau đánh giá dẫn xuất |
| Debug trace | Chẩn đoán kỹ thuật | Không log raw PII/secret, TTL theo policy |

Không tự ấn định một số ngày chung nếu chưa có thông tin về mục đích và nghĩa vụ áp dụng.

### 17.2. Những nơi tạo bản sao không chủ đích

- Cache của API.
- Queue, retry, dead-letter queue.
- Search index, data warehouse, dashboard.
- Log, tracing, APM và crash reports.
- Export CSV, file đính kèm và email.
- Backup, snapshot và môi trường restore.
- Staging, notebook, synthetic/test fixture vô tình lấy từ production.
- Dịch vụ đối tác và nhà cung cấp.
- Prompt, embedding hoặc tập dữ liệu AI nếu có.

Nếu thu một field không cần và nó được sao chép sang nhiều nơi, **chi phí và độ phức tạp xóa tăng đáng kể**. Đây là một lý do quan trọng để hạn chế thu ở đầu vào.

### 17.3. Xóa phải có bằng chứng

Nên theo dõi:

1. Purpose đã kết thúc hay vẫn còn căn cứ giữ?
2. Dữ liệu có ở những nơi nào?
3. Job xóa/vô hiệu hóa đã chạy, có lỗi/retry không?
4. Bản sao có cần xử lý hoặc hạn chế riêng không?
5. Sau restore từ backup, các quyết định xóa/hạn chế được áp lại ra sao?
6. Có evidence để kiểm tra không?

Không hứa DELETE ở database chính sẽ xóa tức thì mọi snapshot hoặc mọi bản sao của đối tác nếu hạ tầng chưa hỗ trợ và chưa kiểm chứng.

## 18. Kiểm thử tính cần thiết tại điểm thu

Các kiểm thử nên bao phủ **những field không được yêu cầu**, chứ không chỉ xác minh field bắt buộc có mặt.

### 18.1. Kiểm thử form theo phương thức nhận hàng

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN user opens checkout
THEN shipping_address is not required
AND precise_device_location is not requested
AND pickup_store_id is collected for the chosen task

GIVEN fulfillment_method = HOME_DELIVERY
WHEN user confirms checkout
THEN only necessary destination fields are required
AND GPS history is not collected
~~~

### 18.2. Kiểm thử backend từ chối payload thừa

~~~text
GIVEN endpoint = POST /orders/pickup
WHEN request contains shipping_address or device_gps_history
THEN server rejects or safely excludes disallowed fields by policy
AND none of the disallowed fields is persisted or forwarded
AND raw values are not leaked to logs or error responses
~~~

Quyết định **reject** hay **ignore with audit** tùy contract và khả năng tương thích, nhưng hệ thống không được lưu hoặc chia sẻ dữ liệu thừa ngoài mục đích.

### 18.3. Kiểm thử không nhận field ngoài quyền

~~~text
GIVEN client updates a display_name
WHEN request includes internal_role or risk_score
THEN protected fields cannot be changed
AND server maps only explicitly approved fields
~~~

Đây là kiểm soát song hành giữa **input minimization** và **authorization/mass assignment prevention**.

### 18.4. Kiểm thử SDK và log

~~~text
GIVEN analytics purpose only requires product_group and day
WHEN the page_view event is emitted
THEN network payload contains only approved fields
AND no email, phone, shipping_address or GPS history is attached

GIVEN test request contains controlled fake PII/secret markers
WHEN success and failure paths execute
THEN fake markers do not appear in approved logs and traces
~~~

Nên dùng dữ liệu giả trong môi trường kiểm soát, không dùng thông tin hoặc secret production thật để kiểm thử rò rỉ.

### 18.5. Kiểm thử event và dataset dẫn xuất

~~~text
GIVEN OrderCreated event schema is versioned
WHEN a new entity field is added
THEN the field is not automatically included in existing event contracts
AND any new collection or sharing purpose must be reviewed

GIVEN reporting purpose is weekly order count
WHEN analytics dataset is generated
THEN output excludes raw customer contact and full delivery address
AND output fields have reviewed labels and lineage
~~~

### 18.6. Kiểm thử retention cho trường được thu hợp lệ

~~~text
GIVEN a temporary location was collected for one search
WHEN the search purpose ends
THEN temporary processing follows the approved cleanup policy
AND no unapproved persistent location history exists
~~~

Những đoạn này là **đặc tả kiểm thử**, chưa phải bằng chứng hệ thống thực đã qua test.

## 19. Tình huống chuyên sâu: chức năng tìm điểm nhận gần nhất

Một nhóm sản phẩm cần chức năng hiển thị **10 điểm nhận hàng gần khu vực người dùng chọn**.

Đề xuất đầu tiên:

- Thu GPS chính xác ngay khi người dùng vào trang chủ.
- Lưu vị trí mỗi 10 giây khi ứng dụng mở.
- Gắn từng điểm với account ID.
- Giữ lịch sử để “phân tích tính năng”.
- Gửi dữ liệu thô sang dịch vụ maps, analytics và log.
- Dùng dữ liệu đó để gợi ý quảng cáo trong tương lai.

### 19.1. Xác định outcome thực sự

**Output:** danh sách điểm nhận phù hợp với một vị trí/khu vực cho một lần tìm kiếm.

Không có yêu cầu nào trong output này tự chứng minh sự cần thiết của **theo dõi nền liên tục hoặc lưu lịch sử gắn tài khoản**.

### 19.2. Thiết kế ít dữ liệu hơn

1. Cho nhập tên quận/khu vực thủ công.
2. Nếu người dùng chọn “Gần vị trí của tôi”, chỉ truy cập vị trí khi thao tác.
3. Xác định độ chính xác đủ cho tìm điểm nhận; không đòi mức cao nhất nếu không cần.
4. Gửi tối thiểu vị trí/khu vực phục vụ request.
5. Trả danh sách điểm nhận, tránh lưu quỹ đạo của người dùng.
6. Không ghi raw GPS trong log chẩn đoán mặc định.
7. Kiểm tra SDK maps nhận và sử dụng trường nào theo cấu hình thực.
8. Nếu muốn analytics, đánh giá riêng purpose và ưu tiên số lượng lượt tìm theo vùng/kỳ.

### 19.3. Ma trận so sánh

| Tiêu chí | Đề xuất thu quá mức | Thiết kế giảm thu |
|---|---|---|
| Thời điểm | Tự thu ngay khi mở app | Thu theo hành động tìm |
| Tần suất | Mỗi 10 giây | Một lần hoặc khi người dùng chủ động cập nhật |
| Độ chính xác | GPS chính xác tối đa | Khu vực hoặc điểm gần đúng đủ dùng |
| Liên kết tài khoản | Mọi vị trí gắn account | Không gắn nếu không cần |
| Retention | Lịch sử dài hạn không có purpose rõ | Theo phiên/tác vụ hoặc policy được duyệt |
| Analytics | Nhận tọa độ thô | Chỉ số/tổng hợp đã review |
| Logging | Raw request | Metadata an toàn |
| Bên thứ ba | Nhiều recipient | Chỉ recipient và trường cần theo đánh giá |

### 19.4. Tác động và trade-off

Giảm độ chính xác quá mức có thể khiến danh sách điểm nhận kém phù hợp ở khu vực ranh giới. Bài toán là chọn **độ chính xác thấp nhất vẫn đáp ứng chất lượng cần thiết**, đo bằng kết quả tìm kiếm và tác động quyền riêng tư, không phải luôn ép độ chính xác về 0.

Nếu dự án thực sự cần vị trí theo thời gian cho một tính năng khác, đó là **purpose khác**, cần thiết kế thu, quyền, dữ liệu và retention riêng.

## 20. Tình huống chuyên sâu: xác minh đủ tuổi

Một dịch vụ giả định cần biết người dùng **đã đạt một ngưỡng tuổi** để truy cập một chức năng.

### 20.1. Phương án dễ thu quá mức

Yêu cầu:

- Họ tên đầy đủ.
- Ngày/tháng/năm sinh.
- Ảnh hai mặt giấy tờ.
- Địa chỉ nhà.
- Giữ toàn bộ ảnh và dữ liệu trích xuất vô thời hạn.

Nếu mục đích chỉ là **kết quả đủ ngưỡng**, nhiều trường kể trên có thể vượt nhu cầu, tùy cơ chế xác minh và yêu cầu áp dụng.

### 20.2. Thiết kế dựa trên kết quả

Cần đánh giá khả năng dùng:

- Cờ **eligible=true/false** từ một quy trình xác minh phù hợp.
- Tham chiếu xác minh có scope và thời hạn cần thiết.
- Cơ chế kiểm tra do thành phần chuyên trách thực hiện mà không xuất dữ liệu gốc cho mọi service.
- Thu các trường bổ sung chỉ khi có điều kiện nghiệp vụ/pháp lý cụ thể.

Không tự khẳng định mọi dịch vụ đều có thể bỏ giấy tờ hoặc ngày sinh. Cần xem **mức bảo đảm của việc xác minh, rủi ro giả mạo và nghĩa vụ áp dụng**, rồi chọn phương án ít dữ liệu nhất đáp ứng yêu cầu đó.

### 20.3. Ranh giới lưu giữ

Dịch vụ sử dụng kết quả xác minh có thể chỉ cần trạng thái đủ điều kiện. Thành phần xác minh có thể có yêu cầu dữ liệu và vòng đời riêng. Không nên sao chép ảnh giấy tờ sang analytics, log hay mọi service chỉ vì chúng cùng nằm trong một ứng dụng.

## 21. Chỉ số giám sát hiệu quả giảm thu thập

Chỉ số phải phản ánh **việc giảm dữ liệu thực tế**, không chỉ số lượng nhãn catalog.

| Chỉ số | Cách sử dụng |
|---|---|
| **Field necessity coverage** | Tỷ lệ trường có purpose, owner và quyết định necessity |
| **Unexpected input field rate** | Tỷ lệ request gửi field không có trong contract |
| **Overcollection findings** | Số luồng thu dữ liệu không chứng minh được nhu cầu |
| **Conditional validation coverage** | Tỷ lệ phương thức/tác vụ có test các field bắt buộc theo điều kiện |
| **SDK payload inventory coverage** | Tỷ lệ SDK/phiên bản đã xác minh thuộc tính được gửi |
| **Raw sensitive values in logs** | Số finding trên log/trace chứa dữ liệu ngoài nhu cầu |
| **Fields sent to recipients** | Số field thực tế mỗi recipient nhận so với allowlist |
| **Data source/lineage coverage** | Đã biết nguồn và đường đi của field thu mới chưa? |
| **Retention mapping coverage** | Tỷ lệ field thu có chính sách vòng đời phù hợp |
| **Unexpected persistent copies** | Số bản sao tạo ra ở test/BI/backup không có mục đích rõ |
| **Review latency for new fields** | Field mới được xem necessity trước release kịp không? |
| **Re-review after purpose change** | Khi thay mục đích, policy có được đánh giá lại? |

### 21.1. Không tối ưu chỉ tiêu số field thấp nhất

Một form có ít trường nhưng **bỏ thiếu dữ liệu cần cho hoạt động an toàn** cũng không phải minimization đúng. Phải kết hợp:

- Tỷ lệ hoàn thành nghiệp vụ.
- Chất lượng và độ chính xác kết quả.
- Số trường/giá trị không cần đã loại.
- Privacy/security impact và bên nhận.
- Những nghĩa vụ lưu giữ và kiểm soát thực tế.

**Mục tiêu không phải ít dữ liệu bằng mọi giá, mà là chỉ xử lý lượng dữ liệu phù hợp và cần thiết cho mục đích xác định.**

### 21.2. Khi nào cần re-review collection?

- Thêm trường mới vào form hoặc DTO.
- Thêm phương thức hoàn tất đơn.
- Bật SDK, telemetry hoặc session replay mới.
- Thêm đối tác hoặc consumer.
- Chuyển dữ liệu sang AI/analytics.
- Thay đổi cách xác minh hoặc điều kiện nghiệp vụ.
- Tăng độ chính xác/tần suất thu vị trí.
- Phát hiện dữ liệu nhạy cảm trong free text hoặc log.
- Kéo dài retention hoặc đổi policy.
- Thêm nguồn/định dạng file import mới.

## 22. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| “Cứ field nào trong DB NOT NULL thì bắt user nhập” | Ràng buộc kỹ thuật không chứng minh necessity | Thiết kế lại schema/DTO theo purpose |
| “Optional thì thu thoải mái” | Optional vẫn có thể không có mục đích | Ghi purpose và điều kiện cho mọi field |
| “Đã có consent nên lấy càng nhiều càng tốt” | Đồng ý không thay câu hỏi necessity | Tách điều kiện xử lý và dữ liệu tối thiểu |
| “Thu trước để sau này dùng” | Mở đường purpose creep và giữ dữ liệu không cần | Progressive/just-in-time collection |
| “Ẩn field trên UI là đã giảm thu” | Payload hoặc SDK vẫn có thể gửi | Kiểm tra network và backend allowlist |
| “Backend nhận thừa rồi bỏ qua là không sao” | Proxy/log có thể giữ raw request | Giảm tại client, hạn chế capture và validate |
| “Validation đúng định dạng thì thu hợp lệ” | Hợp lệ về cú pháp không có nghĩa có nhu cầu | Review purpose và field contract |
| “Cần địa chỉ thì phải lấy GPS liên tục” | Hai loại dữ liệu khác nhau về nhu cầu | Chọn địa chỉ hoặc vị trí theo thao tác |
| “Mọi loại đơn dùng chung form nên cùng required” | Bắt nhập thừa ở luồng pickup/digital | Conditional validation và DTO riêng |
| “Báo cáo cần dữ liệu chi tiết nguồn” | Thường chỉ cần kết quả tổng hợp | Derivation trong boundary có quyền |
| “Mã hóa dữ liệu là có thể thu mọi thứ” | Encryption không sửa overcollection | Không thu hoặc giảm độ chi tiết từ đầu |
| “Masking sau thu đã đủ” | Bản rõ vẫn tồn tại ở nguồn và bản sao | Ưu tiên omit/derive tại điểm thu |
| “Không lưu DB là không thu” | Log, queue, telemetry vẫn có dữ liệu | Data map mọi đường vào |
| “Dữ liệu test thật là cần thiết” | Có thể nhân dữ liệu production ra nhiều nơi | Synthetic fixture theo trường hợp biên |
| “Field nhạy cảm được gắn nhãn là xong” | Nhãn không tự hạn chế collection | Contract, authorization và test |
| “SDK mặc định chỉ thu metadata” | Không có bằng chứng về payload thực tế | Review cấu hình, quyền và network traffic |
| “Xóa DB là xóa mọi bản sao” | Cache, BI, log, backup vẫn có thể chứa dữ liệu | Lineage và lifecycle controls |
| “Mục đích mới được dùng ngay dữ liệu đã có” | Nhu cầu và điều kiện xử lý có thể đổi | Purpose-change review |
| “Lấy độ chính xác tối đa để an toàn” | Thu quá chi tiết, tăng tác động riêng tư | Chọn granularity đủ cho kết quả |
| “Từ chối request là không có dữ liệu nào đi vào hệ thống” | Dữ liệu có thể đã qua middleware/log | Kiểm soát từ client tới edge và server |

## 23. Bài tập thực hành: thiết kế checkout thu đúng trường

Một hệ thống bán hàng hỗ trợ:

- Giao tận nhà.
- Nhận tại cửa hàng.
- Mua sản phẩm số.
- Gửi thông báo trạng thái đơn bằng một kênh do khách chọn.
- Báo cáo số đơn theo vùng/tuần.

Đề xuất kỹ thuật ban đầu chỉ có một request DTO chứa:

~~~text
order_id
items
fulfillment_method
shipping_address
pickup_store_id
customer_email
customer_phone
device_gps_history
birth_date
payment_reference
delivery_comment
marketing_preference
client_diagnostics_dump
~~~

Tất cả đều được đánh **required** để tránh null. Middleware log toàn bộ request body. Một analytics SDK cũng gửi email và địa chỉ để “dễ đối chiếu”.

### 23.1. Yêu cầu

1. Viết purpose statement cho từng chức năng, nêu đầu ra cần đạt.
2. Lập ma trận **purpose–field–condition–necessity** cho tối thiểu mười field.
3. Phân loại trường nào **REQUIRED, CONDITIONAL, DERIVED_ONLY, OPTIONAL_WITH_PURPOSE, NOT_NECESSARY** theo từng luồng.
4. Thiết kế API request tách cho **HOME_DELIVERY** và **STORE_PICKUP**.
5. Nêu phương án xử lý **DIGITAL_DELIVERY** không cần địa chỉ vật lý.
6. Xác định những thông tin có thể dùng **kết quả thay vì dữ liệu gốc**.
7. Chỉ ra tối thiểu bốn nguồn thu ngầm: backend, log, SDK, test, event hoặc đối tác.
8. Viết ba test để phát hiện overcollection và mass assignment.
9. Đề xuất field labels, retention mapping và cách xử lý khi mục đích đổi.
10. Mô tả bằng chứng cần để báo hệ thống đã giảm thu thực tế.

### 23.2. Gợi ý lời giải về necessity

| Field | Quyết định minh họa | Giải thích |
|---|---|---|
| order_id | REQUIRED để quản lý đơn, có thể do server tạo | Không mặc định yêu cầu client tạo |
| items | REQUIRED | Xác định sản phẩm và số lượng |
| fulfillment_method | REQUIRED | Chọn nhánh nghiệp vụ |
| shipping_address | CONDITIONAL cho HOME_DELIVERY | Không cần pickup/digital |
| pickup_store_id | CONDITIONAL cho STORE_PICKUP | Không cần home/digital |
| customer_email | CONDITIONAL theo kênh hoặc thiết kế tài khoản | Không bắt buộc cho mọi tác vụ |
| customer_phone | CONDITIONAL nếu có yêu cầu liên hệ cụ thể | Không thu để dự phòng chung |
| device_gps_history | NOT_NECESSARY theo các mục đích đã nêu | Không có outcome nào cần lịch sử |
| birth_date | NOT_NECESSARY theo dữ kiện bài tập | Không có nghiệp vụ xác minh tuổi |
| payment_reference | CONDITIONAL theo flow thanh toán; có thể server nhận từ provider | Không yêu cầu bản dữ liệu thanh toán thô |
| delivery_comment | OPTIONAL_WITH_PURPOSE cho hướng dẫn giao | Hạn chế free text và phạm vi chia sẻ |
| marketing_preference | Thu riêng theo chức năng tương ứng nếu có | Không gộp mặc định với checkout nếu chưa định nghĩa |
| client_diagnostics_dump | NOT_NECESSARY cho tạo đơn | Log/debug theo schema kỹ thuật tối thiểu |

### 23.3. Gợi ý thiết kế giảm thu

- Tạo **DTO riêng theo phương thức** hoặc validation điều kiện tương đương.
- Server sinh/kiểm tra **order_id** thay vì tin giá trị do client tùy ý nhập.
- Không gửi địa chỉ, email hoặc số điện thoại sang BI khi chỉ cần vùng/tuần.
- Chỉ giao địa chỉ và thông tin liên hệ cần thiết cho **đối tác được phân công**.
- Không log raw request body; dùng route, mã lỗi và trace ID phù hợp.
- Xác minh SDK có bị bật các trường auto-collection không.
- Dùng synthetic data cho test, không copy snapshot production mặc định.
- Áp retention/xóa theo mục đích và kiểm tra các bản sao.

### 23.4. Kiểm thử mẫu

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN client submits home_shipping_address
THEN server must not persist or forward the extra field
AND logging must not expose the raw value

GIVEN fulfillment_method = DIGITAL_DELIVERY
WHEN checkout form is opened
THEN physical_shipping_address is not required
AND no device GPS collection is triggered

GIVEN purpose = OPERATIONS_REPORTING
WHEN analytics event or dataset is produced
THEN customer_email, customer_phone, raw address and free-text
     are excluded unless separately justified and approved
~~~

Các quyết định trong lời giải là **định hướng dựa trên dữ kiện giả định**. Trong hệ thống thực, mức cần thiết và điều kiện xử lý phải được owner và các vai trò có thẩm quyền xác minh.

## 24. Checklist triển khai “Chỉ thu trường cần thiết”

- [ ] Mỗi chức năng có **purpose statement** và outcome rõ ràng.
- [ ] Có inventory các field từ form, API, SDK, import và các điểm thu ngầm.
- [ ] Từng field có quyết định necessity theo purpose và điều kiện nghiệp vụ.
- [ ] Không dùng required trên UI/NOT NULL để thay cho chứng minh necessity.
- [ ] Field optional vẫn có mục đích và cách xử lý được đánh giá.
- [ ] Đã xem phương án ít dữ liệu hơn: cờ, mã tham chiếu, tổng hợp, vùng gần đúng.
- [ ] Chỉ thu khi tính năng cần, không mặc định thu trước.
- [ ] Dùng conditional validation và DTO theo tác vụ.
- [ ] Backend có field allowlist, ngăn mass assignment và không lưu field ngoài contract.
- [ ] Client không gửi field bị ẩn hoặc dữ liệu cũ không còn cần.
- [ ] Log, trace, crash reporting và telemetry không capture raw dữ liệu ngoài mục đích.
- [ ] SDK và đối tác được xem xét theo cấu hình và network payload thực.
- [ ] File upload/free text được giới hạn nội dung và quyền khi phù hợp.
- [ ] Có classification/labeling theo category, sensitivity, purpose và owner.
- [ ] API, event, ETL, BI và các bên nhận chỉ nhận trường cần cho tác vụ.
- [ ] Những dataset dẫn xuất được đánh giá khả năng liên kết và purpose mới.
- [ ] Có retention/xóa cho dữ liệu thật sự được thu, bao gồm cache, queue, log, backup và test.
- [ ] Dữ liệu kiểm thử ưu tiên synthetic và có nguồn gốc được kiểm chứng.
- [ ] Có kiểm thử cả **trường không được thu**, không chỉ trường bắt buộc có mặt.
- [ ] Mọi thay đổi form/schema/purpose/SDK/recipient kích hoạt review phù hợp.
- [ ] Có bằng chứng đo việc giảm dữ liệu và người chịu trách nhiệm với các ngoại lệ.

**Ghi nhớ:** **Chỉ thu trường cần thiết** là quyết định thiết kế **trước khi dữ liệu đi vào hệ thống**. Bắt đầu từ mục đích và kết quả, chứng minh nhu cầu của từng field, dùng điều kiện và thời điểm phù hợp, giảm độ chi tiết, ưu tiên kết quả dẫn xuất, ngăn field thừa ở client/server và kiểm tra các đường thu ngầm. Sau đó, dùng phân loại, nhãn, quyền truy cập, masking, retention, xóa, kiểm soát bản sao và test để bảo vệ **phần dữ liệu thực sự cần được thu**.
