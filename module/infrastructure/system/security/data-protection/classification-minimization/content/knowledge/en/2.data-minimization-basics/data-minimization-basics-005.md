# Necessary data: xác định dữ liệu thực sự cần thiết

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **necessary data** trong nguyên tắc **data minimization** (tối thiểu hóa dữ liệu) và phân biệt “cần thiết” với “hữu ích”, “có thể thu thập”, “đã có sẵn”.
2. Đánh giá nhu cầu sử dụng từng trường theo mục đích, thao tác, đối tượng, điều kiện nghiệp vụ, độ chính xác, phạm vi và thời gian.
3. Thiết kế ma trận **mục đích → dữ liệu tối thiểu → bên nhận → retention** có bằng chứng, chủ sở hữu và quy tắc rà soát.
4. Thực thi giới hạn dữ liệu qua hợp đồng API, truy vấn, masking, event, log, backup và dữ liệu kiểm thử.
5. Xây dựng các trường hợp kiểm thử để tránh thu thập, lưu hoặc chia sẻ quá nhu cầu khi sản phẩm phát triển.

## 1. Necessary data là gì?

**Necessary data** là dữ liệu thực sự cần để đạt **mục đích xử lý đã xác định** trong một bối cảnh cụ thể, với mức chi tiết và phạm vi phù hợp. Trong quản trị an toàn dữ liệu, cần thiết không phải đặc tính cố định của một cột hay loại thông tin. Kết luận chỉ có nghĩa khi đi cùng **mục đích, thao tác, thời điểm, người xử lý, phương án thay thế** và những ràng buộc thực tế.

Ví dụ, **địa chỉ nhận hàng** có thể cần để giao một đơn hàng vật lý đến nhà khách. Cùng địa chỉ ấy không cần cho báo cáo **tổng số đơn theo ngày**. **Ngày sinh đầy đủ** có thể không cần khi nghiệp vụ chỉ cần kết quả người dùng đã đạt một ngưỡng tuổi, nếu có phương thức xác minh phù hợp và các yêu cầu áp dụng cho phép.

**Nguyên tắc:** chỉ thu thập, dùng, chia sẻ và lưu những gì thực sự cần cho mục đích cụ thể. Dữ liệu không còn cần cho một mục đích phải được đánh giá để dừng sử dụng, xóa hoặc hạn chế lưu theo những nghĩa vụ và chính sách đã xác định.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, necessity là cơ sở cho cả hoạt động phân loại/gắn nhãn và tối thiểu hóa. **Classification** cho biết mức bảo vệ, **labeling** mô tả đặc tính/chính sách, còn **necessity** giúp quyết định liệu dữ liệu có nên xuất hiện trong một nghiệp vụ, một bên nhận hoặc một giai đoạn vòng đời hay không.

### 1.1. Phân biệt các khái niệm dễ nhầm

| Phát biểu | Có chứng minh dữ liệu cần thiết không? | Lý do |
|---|---|---|
| “Dữ liệu có thể giúp phân tích trong tương lai” | Không | Chưa có mục đích cụ thể và phạm vi được xác định |
| “Biểu mẫu đã đặt required” | Không | Đó là lựa chọn thiết kế, cần được biện minh |
| “Khách hàng đã cung cấp tự nguyện” | Không | Việc cung cấp không tự động khiến mọi lần dùng đều cần thiết |
| “Cột đã có sẵn trong database” | Không | Sẵn có không tạo ra nhu cầu mới |
| “Dữ liệu đã được mã hóa” | Không | Mã hóa bảo vệ dữ liệu đang tồn tại, không giải thích vì sao cần lưu nó |
| “Nếu thiếu địa điểm nhận thì không thể giao đơn tận nhà” | Có thể có | Phụ thuộc phương thức giao, độ chi tiết và phương án thay thế |
| “Phải giữ hồ sơ theo nghĩa vụ xác định” | Có thể có | Cần xác minh căn cứ, trường phải giữ, thời hạn và phạm vi truy cập |

“Cần thiết” không có nghĩa tuyệt đối là không tồn tại cách khác. Đánh giá phải xét phương án khả thi **ít dữ liệu hơn** mà vẫn đáp ứng mục đích, độ tin cậy, an toàn, nghĩa vụ cụ thể và khả năng vận hành.

### 1.2. Đánh giá theo mục đích, không theo tên cột

Cùng một email khách hàng có thể là:

- **CONDITIONAL** khi khách chọn nhận thông báo qua email.
- **NOT_NECESSARY** cho thao tác đếm số đơn theo ngày.
- **Cần hiển thị đã masking** cho nhân viên xác nhận đúng bản ghi ở một bước hỗ trợ.
- **Cần giữ hạn chế** ở hồ sơ nghiệp vụ khác khi có căn cứ và retention policy riêng.

Không có danh sách trường luôn bắt buộc cho mọi dịch vụ. Quy tắc “người dùng nào cũng phải nhập email, số điện thoại và địa chỉ” thường bỏ qua khác biệt giữa sản phẩm số, giao hàng vật lý và hình thức liên hệ.

## 2. Những chiều phải tối thiểu hóa

Tối thiểu hóa rộng hơn việc loại bớt cột trong bảng.

| Chiều | Câu hỏi cần đặt | Ví dụ |
|---|---|---|
| **Trường dữ liệu** | Có cần trường này cho kết quả nghiệp vụ? | Không hỏi ngày sinh ở mọi đơn hàng |
| **Độ chi tiết** | Cần thông tin gốc hay chỉ cần một thuộc tính? | Dùng cờ đạt ngưỡng tuổi nếu đủ |
| **Độ chính xác** | Cần mức chính xác nào? | Báo cáo theo vùng không cần tọa độ GPS chính xác |
| **Số bản ghi** | Cần toàn bộ tập hay chỉ một phần? | Truy xuất đơn được phân công, không tải toàn bộ khách hàng |
| **Thời điểm thu** | Cần hỏi ngay hay khi tính năng phát sinh? | Hỏi địa chỉ khi chọn giao hàng tận nơi |
| **Tần suất** | Cần lấy một lần hay liên tục? | Không thu vị trí liên tục nếu chỉ cần một địa điểm nhận |
| **Mục đích** | Có đang dùng lại dữ liệu cho mục đích khác? | Không mặc định đưa dữ liệu giao hàng vào quảng cáo |
| **Bên nhận** | Bộ phận/dịch vụ nào cần trường nào? | Đối tác vận chuyển không cần lịch sử mua toàn bộ |
| **Khả năng xem bản rõ** | Ai cần thấy nội dung gốc? | Nhân viên báo cáo chỉ xem số liệu tổng hợp |
| **Thời gian giữ** | Khi nào dữ liệu hết cần cho từng mục đích? | Xóa token ngắn hạn khi hết hiệu lực theo chính sách |
| **Bản sao** | Log, sự kiện, backup, test có đang giữ thêm dữ liệu? | Chỉ log mã lỗi và trace ID cần thiết |

**Che một trường trên giao diện chưa phải tối thiểu hóa toàn vòng đời.** Trường vẫn có thể tồn tại trong database, cache, log, export và backup. Ngược lại, không thu một trường ở biểu mẫu cũng không đủ nếu SDK hoặc middleware âm thầm ghi trường đó.

## 3. Kiểm tra tính cần thiết theo sáu bước

### Bước 1 — Xác định mục đích đủ cụ thể

Mục đích “để cải thiện sản phẩm”, “để kinh doanh” hoặc “dùng về sau” quá rộng để quyết định tập trường.

Mục đích cụ thể có thể là:

- “Tạo yêu cầu vận chuyển cho đơn hàng vật lý tới nơi nhận đã chọn.”
- “Cấp quyền sử dụng sản phẩm số sau khi thanh toán được xác nhận.”
- “Gửi thông báo thay đổi trạng thái đơn qua một kênh khách đã chọn.”
- “Tổng hợp số đơn hoàn tất theo ngày và nhóm hàng.”
- “Ghi sự kiện lỗi cần cho chẩn đoán và phát hiện truy cập trái phép.”

Với mỗi mục đích, xác định **đầu ra cần tạo**, **chủ sở hữu quyết định** và **điều kiện nghiệp vụ**. Không gộp marketing, giao hàng, phân tích và phòng chống gian lận thành một mục đích chung.

### Bước 2 — Liệt kê toàn bộ dữ liệu thực tế được xử lý

Kiểm kê trường do người dùng nhập và dữ liệu được tự động tạo/thu: cookie, địa chỉ mạng, thông tin thiết bị, event, file đính kèm, nội dung request, thông tin suy luận, log, truy vấn của hệ thống khác.

Đối với từng trường, ghi **nguồn**, **kiểu dữ liệu**, **phân loại nhạy cảm**, **nơi lưu**, **hệ thống nhận** và **cách sử dụng**. Không suy luận mức cần thiết chỉ từ tên field.

### Bước 3 — Đặt câu hỏi phản chứng

Với từng trường dữ liệu, trả lời:

1. Nếu không có trường này, **bước nghiệp vụ nào thất bại**? Có bằng chứng hay chỉ là thói quen?
2. Có thể dùng **mã tham chiếu**, kết quả xác minh, tập đã tổng hợp, giá trị làm tròn hay giá trị masking thay bản gốc không?
3. Có thể thu trường này **khi phát sinh nhu cầu** thay vì khi tạo tài khoản không?
4. Có thể lấy dữ liệu đã có đúng quyền và mục đích thay vì yêu cầu lại không?
5. Có cần giữ sau khi hoàn tất thao tác hay chỉ cần kết quả cuối?
6. Có nghĩa vụ pháp lý, hợp đồng, chống gian lận hoặc an toàn nào **cụ thể** khiến cần thu/giữ khác đi không?
7. Nếu dữ liệu được chuyển sang bên nhận khác, bên nhận có cần **từng trường** để hoàn thành nhiệm vụ của họ không?

Một yêu cầu “hệ thống đối tác thích nhận toàn bộ hồ sơ” không phải chứng cứ đủ. Cần phân tích đầu vào thực sự bắt buộc theo chức năng và hợp đồng.

### Bước 4 — Gán trạng thái cho từng trường và mục đích

| Quyết định minh họa | Định nghĩa | Hành động |
|---|---|---|
| **REQUIRED** | Cần cho mục đích xác định trong điều kiện đang xét | Bắt buộc ở đúng luồng liên quan |
| **CONDITIONAL** | Chỉ cần khi có điều kiện nghiệp vụ đã xác định | Thu khi điều kiện phát sinh |
| **OPTIONAL_FOR_SEPARATE_PURPOSE** | Phục vụ chức năng/mục đích riêng được mô tả rõ | Tách luồng, hạn chế dùng ngoài mục đích |
| **NOT_NECESSARY** | Chưa đủ lý do cần hoặc có phương án ít dữ liệu hơn phù hợp | Không thu, chuyển hoặc lưu cho mục đích này |
| **NEEDS_REVIEW** | Thiếu bằng chứng/đang có mâu thuẫn | Chuyển cho owner đánh giá, không tự coi là được phép thu |

Trạng thái phải đi kèm **purpose ID**. Nhãn **REQUIRED** gắn một lần cho trường ở mức toàn hệ thống sẽ dẫn tới sai lầm: một dữ liệu cần cho vận chuyển có thể không cần cho phân tích.

### Bước 5 — Xác lập giới hạn thực thi

Một quyết định nên ghi:

- Điều kiện bắt đầu và thời điểm thu thập.
- Độ chi tiết tối thiểu và phương thức thay thế được phép.
- Ai được thấy bản rõ, ai chỉ thấy đã masking.
- Hệ thống và bên thứ ba được nhận; trường nào được xuất.
- Mục đích lưu trữ, mã chính sách retention, thời điểm hết hạn và quy trình xóa.
- Ngoại lệ cần giữ do căn cứ riêng, người phê duyệt và thời hạn rà soát.
- Phiên bản quyết định, owner, lý do và bằng chứng.

### Bước 6 — Rà soát khi ngữ cảnh thay đổi

Đánh giá lại khi xuất hiện **tính năng mới, API mới, đối tác mới, luồng AI/analytics mới, thay đổi schema, thay đổi quy trình xác minh, retention hoặc khối lượng truy cập**. Một dữ liệu cần ở thời điểm nhập không mặc nhiên cần ở mọi thời điểm sau đó.

## 4. Ví dụ xuyên suốt: Necessary data trong hệ thống bán hàng

Xét ba mục đích: **giao đơn hàng vật lý**, **cấp quyền sản phẩm số** và **báo cáo số đơn theo ngày**.

| Trường | Giao hàng vật lý | Sản phẩm số | Báo cáo tổng hợp |
|---|---|---|---|
| order_id | REQUIRED để đối chiếu đơn | REQUIRED để đối chiếu giao dịch | Không cần ID từng đơn ở kết quả cuối |
| item_id, quantity | REQUIRED để chuẩn bị hàng | Cần thông tin quyền/gói được cấp | Chỉ cần nhóm hàng và số lượng đã tổng hợp |
| shipping_address | CONDITIONAL: cần nếu giao tận nơi; không cần nếu nhận tại điểm và quy trình không dùng địa chỉ nhà | Không cần cho việc cấp sản phẩm số, trừ mục đích riêng có căn cứ | NOT_NECESSARY |
| contact_channel | CONDITIONAL theo phương thức giao và liên hệ | CONDITIONAL cho gửi quyền truy cập/thông báo | NOT_NECESSARY |
| full_date_of_birth | Không mặc nhiên cần | Không mặc nhiên cần; xét riêng nếu cần kiểm tra điều kiện tuổi | NOT_NECESSARY |
| payment_reference/status | Cần phần tương ứng để xác nhận giao dịch | Cần phần tương ứng để xác nhận giao dịch | Có thể chỉ cần số liệu theo kỳ |
| precise_device_location | Thường không cần để lập lệnh giao tới địa điểm đã nhập | NOT_NECESSARY | NOT_NECESSARY |
| completed_date | Hữu ích nếu cần theo dõi hoàn tất | Hữu ích để đối chiếu | Cần ngày/nhóm thời gian, không cần mọi chi tiết bản ghi |

**Lưu ý:** bảng này là đề xuất kỹ thuật minh họa. Yêu cầu hóa đơn, thanh toán, chống gian lận, xác minh và nghĩa vụ lưu hồ sơ có thể phát sinh mục đích riêng. Không được tự xem những trường đó luôn là dữ liệu thừa hoặc luôn bắt buộc.

### 4.1. Thu theo ngữ cảnh

Một thiết kế không tối giản yêu cầu khách nhập **ngày sinh, giới tính, số điện thoại, email, địa chỉ nhà** ngay khi tạo tài khoản vì “sau này có thể cần”.

Thiết kế phù hợp hơn:

1. Chỉ yêu cầu thông tin thực sự cần cho cơ chế tạo và duy trì tài khoản đã chọn.
2. Khi khách mua sản phẩm vật lý, hiển thị thông tin cần cho phương thức giao thực tế.
3. Nếu có nhiều kênh thông báo phù hợp, ưu tiên cho phép chọn **một kênh đáp ứng mục đích**, thay vì mặc định bắt buộc tất cả.
4. Nếu cần xác minh tuổi, đánh giá liệu một **kết quả đạt ngưỡng** đủ để xử lý hay phải giữ thêm bằng chứng tối thiểu.
5. Đối với dữ liệu phục vụ quảng cáo/phân tích riêng, thiết kế và đánh giá mục đích riêng, không gộp vào điều kiện để hoàn tất đơn.

### 4.2. Ma trận quyết định có thể kiểm tra

| Asset/field | Purpose ID | Necessary | Điều kiện | Dữ liệu tối thiểu | Bên nhận được phép |
|---|---|---|---|---|---|
| orders.order_id | ORDER_PROCESSING | REQUIRED | Có đơn | Mã tham chiếu | Dịch vụ đơn và tác vụ được phân quyền |
| orders.shipping_address | PHYSICAL_DELIVERY | CONDITIONAL | Giao tận nơi | Địa chỉ đủ giao | Dịch vụ giao, đối tác giao được duyệt |
| orders.contact_method | DELIVERY_NOTIFICATION | CONDITIONAL | Cần thông báo/liên hệ | Kênh đã chọn | Bên gửi thông báo liên quan |
| reports.daily_count | OPERATION_REPORTING | REQUIRED | Tạo báo cáo ngày | Ngày, nhóm phù hợp, tổng số | Nhóm vận hành có quyền |
| orders.customer_email | OPERATION_REPORTING | NOT_NECESSARY | Báo cáo tổng số | Không xuất email | Không bên nhận nào cho mục đích này |

Cần bổ sung mã retention, owner, phiên bản, bằng chứng và thời hạn rà soát ở hệ thống metadata. Trường nhạy cảm dù cần cho nghiệp vụ vẫn phải kiểm soát truy cập và thời hạn lưu.

Một bản ghi metadata mang tính minh họa:

~~~yaml
asset: orders.shipping_address
purpose_id: PHYSICAL_DELIVERY
necessity: CONDITIONAL
required_when: "fulfillment_method == HOME_DELIVERY"
minimum_granularity: "Địa chỉ đủ hoàn thành giao hàng"
collection_point: "Bước xác nhận giao tận nơi"
sensitivity: CONFIDENTIAL
allowed_recipients:
  - fulfillment_service
  - approved_delivery_partner
retention_policy_id: RET_DELIVERY_ADDRESS_V1
decision_owner: order_data_owner
review_state: APPROVED
~~~

Đây không phải định dạng bắt buộc của một tiêu chuẩn. Tên mã và policy ID phải được định nghĩa, quản trị và kết nối với bộ phận thực thi. Chỉ khai báo **retention_policy_id** không tự động khiến dữ liệu được xóa.

## 5. Áp dụng vào thiết kế API, database và luồng sự kiện

### 5.1. Hợp đồng thu thập theo điều kiện

Ví dụ giả mã cho checkout:

~~~text
function validateCheckout(input):
    require input.items is not_empty
    require input.fulfillment_method in ALLOWED_METHODS

    if input.fulfillment_method == HOME_DELIVERY:
        require input.shipping_address is sufficient_for_delivery
        collect only approved_delivery_fields
    else:
        do_not_collect shipping_address_for_delivery_purpose

    if input.delivery_notification_enabled:
        require one supported_contact_channel
    else:
        do_not_require extra_contact_information

    do_not_request full_date_of_birth_by_default
    do_not_request continuous_device_location

    return normalized_approved_checkout_fields
~~~

Trong triển khai thật, cần **kiểm tra hợp đồng ở phía server**. Việc UI ẩn trường không ngăn người gọi API gửi payload dư. Có thể chọn **từ chối trường không nằm trong allowlist** hoặc có cơ chế xử lý chúng mà không lưu lại; lựa chọn phải nhất quán và được kiểm thử.

Các tác vụ thanh toán, phòng chống gian lận hay xác minh theo nghĩa vụ cụ thể cần được mô hình hóa với purpose/điều kiện riêng để không lan rộng tập trường bắt buộc cho mọi khách hàng.

### 5.2. Chỉ chuyển phần dữ liệu cần cho bên nhận

Không dùng toàn bộ object **Customer** hoặc **Order** làm payload mặc định cho analytics, đối tác vận chuyển hay log. Tạo **projection theo mục đích**, chọn chính xác trường cần thiết.

Ví dụ về cấu trúc yêu cầu giao hàng, với dữ liệu giả:

~~~json
{
  "event_type": "DELIVERY_REQUEST_CREATED",
  "order_reference": "EXAMPLE-ORDER-001",
  "delivery_location": {
    "address_fields_required_for_delivery": "example-only"
  },
  "contact_method": {
    "channel_type": "selected_channel",
    "value": "only_if_required"
  }
}
~~~

Bên nhận báo cáo **số đơn theo ngày** chỉ nên nhận tập tổng hợp đã kiểm tra rủi ro tái nhận diện. Không thể tái sử dụng nguyên payload vận chuyển cho báo cáo chỉ vì cả hai đều liên quan tới đơn hàng.

### 5.3. Sơ đồ điểm kiểm soát dữ liệu

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu / người dùng"] --> B["Thu theo mục đích và điều kiện"]
    B --> C["Chuẩn hóa, lọc trường ngoài allowlist"]
    C --> D["Dịch vụ nghiệp vụ"]
    D --> E["Lưu trường cần cho vận hành"]
    D --> F["Projection tối thiểu cho bên nhận"]
    F --> G["Đối tác hoặc dịch vụ được phép"]
    D --> H["Tổng hợp trước khi phân tích"]
    H --> I["Kho báo cáo"]
    D --> J["Log kỹ thuật có redaction"]
    E --> K["Retention và xóa"]
    G --> K
    I --> K
    J --> K
~~~

Mỗi cạnh trong luồng có thể đưa dữ liệu tới một bộ phận/hệ thống khác. Cần kiểm tra **dữ liệu nào thực sự đi qua cạnh đó**, chính sách và thời hạn tồn tại ở đích. Sơ đồ không thay thế kiểm kê thực tế của log, queue, cache và backup.

### 5.4. Dữ liệu gốc so với kết quả suy ra

| Mục đích | Dữ liệu gốc có thể thừa | Dữ liệu đủ cho mục đích |
|---|---|---|
| Kiểm tra đạt ngưỡng tuổi | Ngày sinh/ảnh hồ sơ đầy đủ | Kết quả đạt ngưỡng, kèm bằng chứng tối thiểu nếu cần |
| Hiển thị trạng thái giao | Địa chỉ và số liên lạc bản rõ | Mã đơn, trạng thái |
| Báo cáo tỷ lệ lỗi | Toàn bộ request body và token | Route chuẩn hóa, mã lỗi, timestamp, trace ID an toàn |
| Báo cáo vùng mua hàng | Danh sách địa chỉ chi tiết | Tổng hợp theo vùng đủ lớn, đã đánh giá tái nhận diện |
| Chẩn đoán kết quả xác minh | Mã xác minh/OTP bản rõ | Trạng thái kiểm tra, mốc thời gian và định danh sự kiện phù hợp |

**Hashing, tokenization, masking và mã hóa** hỗ trợ giảm rủi ro, nhưng không tự động khiến dữ liệu trở thành ẩn danh hay chứng minh rằng việc thu thập đã tối thiểu. Khi cần một kết quả đánh giá, có thể tách kho bằng chứng nhạy cảm (nếu phải giữ) khỏi API chỉ trả kết quả.

## 6. Necessary data trong toàn bộ vòng đời

### 6.1. Thu thập và sử dụng

- Chỉ lấy dữ liệu khi cần thực hiện chức năng, với độ chi tiết cần thiết.
- Quy định rõ **required**, **conditional** và thông tin cho mục đích tùy chọn.
- Đánh giá SDK, cookie, telemetry và dữ liệu suy luận như nguồn dữ liệu thực sự.
- Rà soát dữ liệu người dùng có thể tự nhập vào trường tự do, upload hoặc ảnh đính kèm.
- Chỉ cấp quyền bản rõ cho người/hệ thống cần phục vụ đúng tác vụ; nếu đủ thì dùng masking.

Một tổ chức có thể cần giữ hồ sơ đơn cho việc vận hành nhưng nhân viên xem số lượng đơn **không cần xem địa chỉ giao**. “Cần lưu” và “cần xem bản rõ” là hai quyết định riêng.

### 6.2. Chia sẻ và hạn chế phạm vi

Giới hạn từng gói dữ liệu gửi đi: bên giao hàng nhận thông tin đủ để giao đúng đơn; nhóm thống kê nhận dữ liệu tổng hợp; hỗ trợ nhận những bản ghi họ được phân công. Thực hiện kiểm soát qua danh sách trường cho phép, quyền theo vai trò, theo mục đích và phạm vi bản ghi.

Mọi bản xuất, API, webhook, file CSV, data warehouse hoặc event phải được xem như điểm **xử lý/chia sẻ** có quyết định necessity riêng. Không mặc định rằng một dịch vụ nhận được bản sao là có quyền sử dụng nó cho mọi chức năng.

### 6.3. Retention và xóa

Thông tin có thể cần lúc tạo đơn nhưng không còn cần sau một bước. Cần phân biệt:

- **Active use:** phục vụ mục đích đang diễn ra.
- **Restricted retention:** đã hết nhu cầu vận hành nhưng còn mục đích hoặc nghĩa vụ giữ cụ thể; hạn chế người xem và xử lý.
- **Deletion/de-identification:** hết căn cứ lưu, thực hiện xóa hoặc biến đổi phù hợp theo quy trình và chính sách.
- **Hold/exception:** trì hoãn xóa vì lý do được xác lập, có chủ sở hữu, phạm vi và thời điểm rà soát.

Không tự chọn một số ngày chung cho mọi loại dữ liệu. Thời hạn phải phù hợp mục đích và yêu cầu áp dụng. Quá trình xóa cần có job, xác định sự kiện bắt đầu tính thời hạn, giám sát thất bại và bằng chứng thực hiện.

### 6.4. Log, backup, cache và môi trường kiểm thử

**Log:** Ưu tiên mã lỗi, trạng thái xử lý, trace ID, thời điểm và định danh đã kiểm soát. Tránh request body nguyên văn, token, mật khẩu, địa chỉ giao hoặc hồ sơ cá nhân khi không có mục đích và chính sách riêng. Áp dụng redaction ở những điểm có thể ghi dữ liệu nhạy cảm.

**Backup:** Bản sao có thể tồn tại sau khi dữ liệu chính hết hạn. Cần quản lý quyền truy cập, mã hóa, chu kỳ lưu, phục hồi và quy tắc ngăn dữ liệu đã hết căn cứ sử dụng tái xuất hiện sau restore, phù hợp chính sách và khả năng hệ thống.

**Cache, queue:** Bản tạm cũng có vòng đời. Quy định TTL, dọn dữ liệu hết hạn và kiểm tra payload hàng đợi để tránh lan truyền trường thừa.

**Testing:** Ưu tiên dữ liệu tổng hợp hoặc đã giảm khả năng nhận diện; cần đánh giá nguy cơ tái nhận diện. Sao chép toàn bộ production vào test chỉ vì tiện phát triển có thể mở rộng người nhận và thời gian tồn tại dữ liệu vượt mục đích.

## 7. Quan hệ giữa necessity, classification, labeling và retention

| Khái niệm | Câu hỏi | Ví dụ với email khách hàng |
|---|---|---|
| **Classification** | Cần mức bảo vệ nào? | CONFIDENTIAL theo đánh giá tổ chức |
| **Labeling** | Biểu diễn thuộc tính bằng metadata gì? | data_category=PERSONAL_CONTACT |
| **Necessity** | Có cần cho mục đích cụ thể này? | Có điều kiện nếu khách chọn kênh email |
| **Masking/access** | Ai cần xem bản rõ? | Chỉ dịch vụ/nhân viên có đúng tác vụ |
| **Retention** | Có căn cứ giữ đến khi nào? | Theo chính sách từng mục đích |
| **Deletion** | Khi hết căn cứ, xóa và kiểm chứng ra sao? | Job xóa và quản lý bản sao |

Dữ liệu **RESTRICTED** có thể **NOT_NECESSARY** cho một mục đích: cách giảm rủi ro tốt nhất là không đưa nó vào nghiệp vụ ấy. Dữ liệu **INTERNAL** cũng có thể bị thu quá mức nếu hoàn toàn không cần cho mục đích.

Không nên đánh dấu **necessary=true** toàn cục cho một cột. Nên xem necessity là **quan hệ giữa dữ liệu, mục đích, điều kiện và giai đoạn xử lý**.

## 8. Kiểm thử và đo hiệu quả

### 8.1. Ví dụ kịch bản nghiệm thu

~~~text
GIVEN fulfillment_method = DIGITAL
WHEN  checkout payload has no shipping_address
THEN  validation does not require shipping_address

GIVEN fulfillment_method = HOME_DELIVERY
WHEN  checkout payload lacks a valid delivery destination
THEN  validation rejects the request

GIVEN destination = ANALYTICS_DAILY
WHEN  order data are projected to the report
THEN  output contains only approved aggregation fields
AND   output contains no customer_email, shipping_address, auth_token

GIVEN a customer cancels a notification subscription
WHEN  its data no longer has a valid retention purpose
THEN  deletion/restriction follows the approved policy
AND   logs and queued copies follow the applicable lifecycle rules
~~~

Kiểm thử trên server và trong tích hợp thực tế; không chỉ xác nhận biểu mẫu đã ẩn trường. Đặc biệt kiểm tra trường được middleware hoặc thư viện quan sát tự ghi vào log.

### 8.2. Chỉ số theo dõi

| Chỉ số | Cách diễn giải |
|---|---|
| Tỷ lệ trường có purpose ID và quyết định necessity đã phê duyệt | Mức bao phủ đánh giá |
| Số trường REQUIRED không có lý do nghiệp vụ | Nợ thiết kế cần xem lại |
| Số dữ liệu được thu trước khi xuất hiện nhu cầu | Dấu hiệu over-collection |
| Số payload chứa field ngoài allowlist theo bên nhận | Rủi ro chia sẻ quá mức |
| Số log/test dataset chứa dữ liệu ngoài chính sách | Rủi ro phát tán dữ liệu |
| Tỷ lệ tác vụ xóa/retention thành công | Khả năng thực thi vòng đời |
| Số quyết định đã cũ sau khi chức năng hoặc đối tác thay đổi | Rủi ro necessity hết hiệu lực |

Đếm số cột ít hơn không tự chứng minh thiết kế tốt: bỏ trường thật sự cần có thể khiến việc giao hàng, an toàn hoặc thực hiện nghĩa vụ hợp lệ thất bại. Mục tiêu là **đủ dữ liệu để thực hiện đúng việc, giới hạn phần vượt nhu cầu**.

## 9. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Xem trường có sẵn là cần thiết | Dùng lại dữ liệu cho mục đích không liên quan | Đánh giá lại theo từng purpose |
| Đồng nhất required trên UI với nhu cầu thực tế | Buộc khách khai quá nhiều thông tin | Truy vết đến bước nghiệp vụ và điều kiện |
| Thu sớm “để phòng khi cần” | Kéo dài tuổi thọ dữ liệu, thêm bản sao | Thu tại thời điểm phát sinh nhu cầu |
| Cho rằng được phép xử lý nghĩa là cần tất cả trường | Bỏ qua giới hạn tối thiểu hóa | Đánh giá nhu cầu độc lập với điều kiện cho phép |
| Mã hóa là đủ | Dữ liệu không cần vẫn tồn tại | Giảm dữ liệu trước, bảo vệ phần còn lại |
| Chỉ ẩn dữ liệu trên giao diện | API, export, log vẫn có bản rõ | Kiểm tra các điểm lưu/chia sẻ |
| Dùng dữ liệu khách hàng thô cho mọi báo cáo | Tăng nguy cơ truy ngược cá nhân | Tổng hợp và đánh giá rủi ro tái nhận diện |
| Gắn tag retention mà không có job xóa | Giữ dữ liệu quá thời hạn | Thiết kế thực thi, cảnh báo và bằng chứng |
| Quên log/backup/test | Dữ liệu thừa tồn tại ngoài hệ thống chính | Kiểm kê các bản sao và điều kiện xóa |
| Không rà soát khi thay tính năng | Quy tắc cần thiết không còn đúng | Bắt buộc đánh giá khi thay luồng hoặc bên nhận |

## 10. Bài tập thực hành

Một nhóm xây chức năng **đăng ký nhận thông báo trạng thái đơn hàng**. Biểu mẫu ban đầu yêu cầu: mã đơn, email, số điện thoại, họ tên, địa chỉ giao, ngày sinh và giới tính. Người dùng chỉ chọn **một kênh** để nhận thông báo. Hệ thống cũng muốn ghi log gửi thông báo để xử lý lỗi.

**Yêu cầu:**

1. Viết mục đích chính xác của chức năng và chỉ ra kết quả cần đạt.
2. Chọn trường REQUIRED, CONDITIONAL, NOT_NECESSARY; giải thích.
3. Xác định dữ liệu log tối thiểu, dữ liệu hiển thị cho nhân viên hỗ trợ và vòng đời dữ liệu sau khi hủy đăng ký.

**Gợi ý lời giải:**

- **Mục đích:** gửi cập nhật của một đơn tới người có quyền nhận thông tin qua kênh đã chọn. Cần xác minh quyền nhận; biết mã đơn đơn thuần không nhất thiết đủ.
- **Dữ liệu có thể cần:** tham chiếu đơn; thông tin xác minh quyền nhận; **một kênh liên lạc** phù hợp với lựa chọn, trừ khi đã có kênh hợp lệ gắn với tài khoản. Email và số điện thoại là các lựa chọn có điều kiện, không tự động bắt buộc đồng thời.
- **Chưa có căn cứ thu:** ngày sinh và giới tính. Họ tên và địa chỉ giao chỉ cần nếu phục vụ bước xác minh cụ thể đã được đánh giá, không mặc định cần cho việc gửi thông báo.
- **Log:** thời điểm, kết quả gửi, mã lỗi, loại kênh và định danh sự kiện/truy vết được kiểm soát. Tránh lưu OTP, token và toàn bộ thông tin liên hệ.
- **Hỗ trợ:** xem trạng thái đăng ký, sự kiện gửi và lỗi; thông tin nhận diện nên được che bớt nếu đã đủ để đối chiếu.
- **Hủy đăng ký:** dừng gửi, đánh giá xóa dữ liệu chỉ phục vụ đăng ký đã hủy, rà soát log, cache, queue, bản sao và backup; mục đích lưu riêng nếu còn cần phải có căn cứ và thời hạn cụ thể.

## 11. Checklist đánh giá necessary data

- [ ] Mỗi hoạt động thu thập có mục đích cụ thể và đầu ra kiểm chứng được.
- [ ] Mỗi trường có quyết định theo mục đích và điều kiện, có lý do và owner.
- [ ] Đã xem xét giảm độ chi tiết, thay bằng kết quả suy ra, tổng hợp, masking hoặc thu muộn.
- [ ] Trường required/conditional trên UI và API khớp điều kiện thực tế.
- [ ] Event, log, API, export và dữ liệu gửi đối tác có allowlist phù hợp.
- [ ] Có quyền theo vai trò, mục đích, phạm vi bản ghi cho dữ liệu cần giữ.
- [ ] Có retention policy, cơ chế xóa và quản lý ngoại lệ, kể cả bản sao.
- [ ] Đã kiểm kê cache, queue, backup, telemetry và dữ liệu kiểm thử.
- [ ] Khi schema, mục đích hoặc bên nhận thay đổi, necessity được rà soát.
- [ ] Có kiểm thử thực tế để phát hiện dữ liệu ngoài allowlist và quá hạn.

**Ghi nhớ:** Dữ liệu cần thiết không phải “mọi thứ có ích”. Đó là **lượng dữ liệu ít nhất nhưng đủ** để hoàn thành một mục đích có thể kiểm chứng, trong những điều kiện và thời gian rõ ràng. Khi đặt câu hỏi necessity ở từng giai đoạn, tổ chức vừa hỗ trợ nghiệp vụ vừa giảm rủi ro thu thập, lộ lọt và lưu giữ dữ liệu không cần thiết.
