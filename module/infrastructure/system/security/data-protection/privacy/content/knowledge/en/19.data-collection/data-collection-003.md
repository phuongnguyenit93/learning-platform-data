# Xác định trường bắt buộc

> **Chương:** Thu thập dữ liệu  
> **Phạm vi:** Xác định những trường dữ liệu cá nhân thật sự phải cung cấp để thực hiện một mục đích cụ thể; phân biệt bắt buộc theo nghiệp vụ, theo điều kiện và theo quy định áp dụng với trường tùy chọn. Bài học kết nối thu thập với giới hạn mục đích, tối thiểu hóa dữ liệu, Privacy by Design/Default, thông báo minh bạch, quản lý đồng ý và lựa chọn, quyền của chủ thể, chia sẻ, lưu giữ, xóa và đánh giá rủi ro quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **trường bắt buộc (required/mandatory field)** trong bối cảnh quyền riêng tư, phân biệt với `NOT NULL` trong cơ sở dữ liệu hoặc ô có dấu `*` trên giao diện.
2. Phân loại trường thành **bắt buộc cho mục đích chính**, **bắt buộc theo một điều kiện**, **tùy chọn cho mục đích độc lập**, **được tạo nội bộ**, **cần xác minh thêm** hoặc **không cần thu**.
3. Sử dụng **bài kiểm tra tính cần thiết** để chứng minh từng trường có liên hệ với một mục đích cụ thể và xem các phương án ít xâm lấn hơn.
4. Thiết kế biểu mẫu, API và dữ liệu lưu trữ sao cho chỉ yêu cầu trường ở **đúng bước, đúng độ chính xác và đúng phạm vi người dùng**.
5. Phân biệt **yêu cầu nhập dữ liệu**, **căn cứ xử lý**, **sự đồng ý**, **chấp nhận điều khoản hợp đồng** và **quyền thiết bị**; không dùng một checkbox để hợp thức hóa mọi mục đích.
6. Xây dựng ma trận `purpose → field → requirement → alternative → retention → recipient` và giao trách nhiệm cho Data Owner, Product, Privacy/Legal và Engineering.
7. Viết validation minh họa bằng **Java 17/Spring Boot**, ràng buộc có điều kiện bằng **PostgreSQL**, chính sách thu thập bằng YAML và kiểm thử JUnit.
8. Phát hiện những “trường bắt buộc ẩn” từ SDK, telemetry, log, cookie, nhà cung cấp và các luồng dữ liệu gián tiếp.
9. Đánh giá lại tính bắt buộc khi sản phẩm thay đổi, thực hiện quyền của chủ thể hoặc bổ sung mục đích và bên nhận mới.

## 1. Vì sao dấu * trên biểu mẫu không chứng minh một trường là cần thiết?

Một hệ thống đăng ký hội thảo yêu cầu người tham dự nhập:

- Email để nhận vé điện tử.
- Họ tên đầy đủ.
- Số điện thoại.
- Ngày sinh.
- Địa chỉ nhà.
- Ảnh giấy tờ định danh.
- Tọa độ GPS.
- Tên công ty và chức danh.
- Tùy chọn nhận bản tin.

Lập trình viên có thể dễ dàng đặt `required` cho mọi ô để biểu mẫu luôn có dữ liệu. Nhưng người dùng chỉ muốn **nhận vé qua email**. Việc bắt họ cung cấp GPS hoặc ảnh giấy tờ có thể không cần cho nhiệm vụ đó, tăng rủi ro theo dõi, định danh, chia sẻ và lưu trữ không cần thiết.

**Câu hỏi cốt lõi không phải “chúng ta có muốn dữ liệu này không?” mà là “nếu không thu trường này, hoạt động đã xác định có thật sự không thực hiện được một cách hợp lý không?”**

### 1.1. Định nghĩa thực hành

**Trường bắt buộc** là trường có lý do và điều kiện rõ ràng để người dùng phải cung cấp hoặc hệ thống phải có nhằm thực hiện **một hoạt động xử lý xác định**, sau khi đã xem xét mục đích, căn cứ/điều kiện pháp lý, nhu cầu nghiệp vụ và phương án ít dữ liệu hơn.

Từ “bắt buộc” **luôn có ngữ cảnh**:

- Bắt buộc **cho mục đích nào**?
- Với **nhóm người dùng và hành trình nào**?
- Trong **trường hợp nào**?
- Theo **căn cứ hoặc yêu cầu nào**?
- Tại **bước nào** phải có dữ liệu?
- Dữ liệu cần **đầy đủ hay có thể xác minh bằng tín hiệu ít chi tiết hơn**?
- Nếu không cung cấp, **hậu quả nào là hợp lý và được giải thích rõ**?

Không có trạng thái “field này bắt buộc cho toàn bộ công ty” chỉ vì một bộ phận từng cần nó.

### 1.2. Bắt buộc không đồng nghĩa có thể sử dụng vô hạn

Ngay cả khi một trường là cần thiết để giao dịch diễn ra, việc đó không tự cho phép:

- Dùng trường cho quảng cáo hoặc huấn luyện mô hình khác mục đích.
- Cho mọi nhân viên xem.
- Đồng bộ sang mọi đối tác.
- Giữ vô thời hạn.
- Công khai cho người khác.
- Bỏ qua yêu cầu truy cập, sửa, xóa hoặc hạn chế xử lý trong phạm vi pháp luật áp dụng.

**Tính cần thiết phải được chứng minh theo từng mục đích và suốt vòng đời**, không chỉ tại lúc nhấn nút Đăng ký.

## 2. Sáu nhóm trường nên phân biệt

| Nhóm | Ý nghĩa | Ví dụ trong hệ thống đăng ký sự kiện | Quy tắc |
| --- | --- | --- | --- |
| **Bắt buộc cho chức năng đã chọn** | Thiếu trường sẽ không thể thực hiện chức năng theo phương án hợp lý đã xác định | Email khi vé chỉ được gửi qua email | Chỉ thu sau khi có purpose/căn cứ phù hợp và thông tin rõ |
| **Bắt buộc có điều kiện** | Chỉ cần khi người dùng chọn một cách thực hiện hoặc khi hoàn cảnh thực tế phát sinh | Địa chỉ giao nhận nếu chọn vé bản cứng | Chỉ hỏi khi chọn giao nhận; không bắt với vé điện tử |
| **Tùy chọn cho mục đích riêng** | Có thể không tham gia mà vẫn dùng dịch vụ chính | Số điện thoại để nhận SMS tùy chọn; nhận bản tin quảng cáo | Không biến từ chối thành lỗi của luồng chính |
| **Dữ liệu nội bộ tạo/suy ra** | Hệ thống tạo thay vì yêu cầu người dùng nhập | `registration_id`, `created_at`, trạng thái giao dịch | Đánh giá dữ liệu cá nhân và mục đích dù không có trên form |
| **Cần xác minh lý do** | Có người đề xuất bắt buộc nhưng chưa có bằng chứng | Ngày sinh để “phân tích khách hàng” | Không thu mặc định; yêu cầu owner làm rõ |
| **Không cần/ngoài phạm vi** | Không có mục đích hợp lệ hoặc phương án hiện tại không cần | GPS liên tục cho vé điện tử | Bỏ khỏi form, API, SDK và persistence |

Một trường có thể đổi nhóm **theo hoàn cảnh**. Địa chỉ nhận có thể bắt buộc cho giao vé vật lý nhưng không bắt buộc cho người nhận vé điện tử. Số điện thoại có thể cần trong một phương thức liên hệ cụ thể nhưng không đương nhiên cần cho mọi người.

### 2.1. “Tùy chọn” phải là tùy chọn thật

Nếu biểu mẫu ghi `(không bắt buộc)` nhưng server từ chối khi người dùng không nhập, đó là **mâu thuẫn thiết kế**.

Nếu người dùng từ chối cung cấp số điện thoại cho nhắc SMS và hệ thống không cho họ đăng ký vé điện tử, phải xem liệu từ chối dịch vụ chính có lý do hợp lệ không; không được gọi trường đó là “tùy chọn” chỉ trên giao diện.

Nếu một dịch vụ có **nhiều phương thức tương đương**, nên kiểm tra có thể yêu cầu “ít nhất một kênh liên lạc” thay vì bắt cả email và điện thoại.

## 3. Phân biệt bốn nghĩa thường bị trộn của từ “required”

| Thuật ngữ | Cái gì thực sự được yêu cầu? | Ai phải chứng minh? |
| --- | --- | --- |
| **Business-required** | Trường cần để hoàn thành một mục đích/nghiệp vụ cụ thể | Product/Processing Owner và Data Owner |
| **Legally-required** | Một quy định hoặc thủ tục pháp lý áp dụng thật sự yêu cầu thu/ghi trường hoặc nhóm thông tin | Legal/Privacy/Records kiểm tra luật, bối cảnh, thời điểm |
| **Technically-required** | Một API, thư viện, database schema hoặc thuật toán hiện tại không chạy nếu thiếu | Engineering giải thích thiết kế; không được mặc định biến thành yêu cầu của người dùng |
| **Conditionally-required** | Trường chỉ cần trong một nhánh hoặc khi có lựa chọn thực tế | Product, Data Owner, Privacy và Engineering đồng xác định điều kiện |

**Không thể lấy `@NotNull` hoặc `NOT NULL` làm bằng chứng pháp lý.** Ràng buộc DB thường phản ánh **cách dữ liệu được mô hình hóa**, không xác định điều gì nên thu từ người dùng.

Ngược lại, một nghĩa vụ pháp luật thực tế có thể yêu cầu lưu thông tin dù UI không trực tiếp hỏi trường đó. Cần phân biệt **thông tin do chủ thể nhập**, dữ liệu từ nguồn đáng tin cậy và dữ liệu được tạo trong giao dịch.

### 3.1. Điều kiện “luật yêu cầu” phải cụ thể

Một yêu cầu có thể có căn cứ trong lĩnh vực tài chính, y tế, lao động, chứng từ giao dịch, xác minh tuổi hoặc định danh. Nhưng câu nói “pháp luật yêu cầu” chưa đủ.

Trước khi đánh dấu trường là bắt buộc theo luật, cần ghi:

1. **Quy định/điều kiện áp dụng** và thời điểm có hiệu lực đã được kiểm tra.
2. **Loại hoạt động**: ai phải thu, trong tình huống nào?
3. **Loại dữ liệu chính xác**: có thực sự cần ngày sinh đầy đủ hay chỉ xác nhận đủ tuổi?
4. **Đối tượng và ngoại lệ**: người nào không thuộc phạm vi? Có cơ chế thay thế?
5. **Vòng đời và người nhận**: trường phải lưu/chia sẻ trong giới hạn nào?
6. **Owner và hồ sơ review**: ai xác minh, khi nào đánh giá lại?

Bài học không đưa ra danh sách số trường bắt buộc theo luật cho mọi quốc gia/ngành, bởi nghĩa vụ **phụ thuộc pháp luật áp dụng, lĩnh vực, thời điểm và tình huống xử lý**.

## 4. Quy trình bảy bước xác định một trường bắt buộc

### Bước 1 — Viết mục đích cụ thể trước khi chọn field

Không bắt đầu từ “database đang có những cột nào”. Hãy mô tả một hành động:

> “Gửi một vé điện tử đến kênh liên lạc mà người đăng ký đã chọn sau khi hoàn tất đăng ký.”

Tốt hơn:

- `deliver_e_ticket`
- `ship_physical_ticket`
- `optional_sms_reminder`
- `verify_age_threshold_when_required`

Kém hơn:

- `improve_business`
- `collect_customer_data`
- `analytics_all`

Mục đích cụ thể giúp đặt được câu hỏi **nếu bỏ trường thì tác vụ còn hoàn thành không**.

### Bước 2 — Mô tả kết quả tối thiểu

Ví dụ với vé điện tử, kết quả có thể là:

- Người tham dự nhận được vé hợp lệ.
- Có khả năng tra cứu trạng thái đăng ký.
- Dữ liệu xác nhận đăng ký được bảo vệ đúng phạm vi.

Đó là **kết quả cần đạt**, không phải danh sách các trường hiện có. Những yêu cầu như “phải có địa chỉ nhà để CRM được đầy đủ” thường là **phương án kỹ thuật/nội bộ**, chưa phải nhu cầu người dùng.

### Bước 3 — Thử loại bỏ hoặc giảm độ chi tiết

Đặt từng câu hỏi:

- Nếu không có trường, nhiệm vụ thất bại ở bước nào?
- Có thể dùng dữ liệu người dùng **đã cung cấp đúng mục đích** thay vì hỏi lại?
- Có thể dùng **chỉ số có/không** thay vì chi tiết? Ví dụ `isAboveRequiredAge` thay ngày sinh đầy đủ khi phù hợp.
- Có thể dùng **mã khu vực** thay địa chỉ hoặc GPS chính xác?
- Có thể để người dùng chọn **một trong nhiều kênh** thay vì bắt hai kênh?
- Có thể tạo ID nội bộ thay vì yêu cầu số định danh của cá nhân?
- Có thể dùng tổng hợp cho báo cáo thay vì bảng định danh?
- Có thể chỉ thu ở bước người dùng **thực sự bật tính năng**?

Nếu có phương án ít dữ liệu vẫn đạt mục tiêu và không tạo tác động bất hợp lý khác, cần giải thích vì sao không chọn nó trước khi gắn `required=true`.

### Bước 4 — Kiểm tra điều kiện pháp lý và privacy

Data Owner giải thích nhu cầu. Privacy/Legal xác định các điều kiện xử lý áp dụng, bao gồm việc có cần:

- Thông báo minh bạch tại điểm thu hoặc theo cách khác.
- Sự đồng ý hợp lệ cho một mục đích cụ thể.
- Điều kiện riêng cho dữ liệu nhạy cảm, trẻ em hoặc lĩnh vực đặc thù.
- Bản đánh giá tác động quyền riêng tư khi rủi ro hoặc luật yêu cầu.
- Kiểm soát chia sẻ, chuyển dữ liệu và lưu giữ.

**Không suy rằng “trường bắt buộc” là một căn cứ xử lý độc lập.** Nhu cầu kỹ thuật cũng không tự biến thành cơ sở pháp lý.

### Bước 5 — Xác định đúng nhóm người và điều kiện kích hoạt

Ví dụ:

- Vé điện tử: không yêu cầu địa chỉ giao.
- Vé bản cứng: yêu cầu địa chỉ phù hợp để giao.
- Người không dùng SMS: không yêu cầu số điện thoại cho SMS.
- Người dùng trong tình huống phải xác minh tuổi: chỉ yêu cầu mức xác nhận cần và phương thức phù hợp đã được review.
- Người dùng đã có thông tin xác thực đủ: không tự bắt tải lại giấy tờ nếu không có lý do.

Một trường có thể bắt buộc với **nhánh nghiệp vụ A** và **không được thu trong nhánh B**.

### Bước 6 — Thiết kế thời điểm thu, validation, lưu giữ và chia sẻ

Trường bắt buộc chỉ nên xuất hiện **khi cần**; sau khi thu, cần xác định:

- Validate ở frontend và backend ra sao?
- Có thể chấp nhận định dạng/địa chỉ/kiểu liên hệ khác không?
- Có được lưu nguyên bản hay chỉ cần xác nhận kết quả?
- Ai được truy cập và hệ thống/đối tác nào được nhận?
- Thời gian giữ và sự kiện xóa hoặc sửa?
- Có nguy cơ phát sinh bản sao trong log, queue, cache, backup không?

### Bước 7 — Ghi quyết định và xem lại sau thay đổi

Mỗi field nên có metadata: `purpose_id`, `requirement_type`, `condition`, `reason`, `alternatives_considered`, `owner`, `review_reference`, `retention`, `recipients`.

Khi phát sinh mục đích mới, thay hệ thống hoặc thêm vendor, **đánh giá lại**. Một trường từng cần cho giao hàng không tự trở thành bắt buộc cho khóa học online.

## 5. Lưu đồ quyết định cho từng field

```mermaid
flowchart TD
    START[Đề xuất thu field] --> PURPOSE{Mục đích đã cụ thể và có owner?}
    PURPOSE -->|Chưa| REVIEW[Chưa thu; yêu cầu làm rõ mục đích]
    PURPOSE -->|Rồi| LEGAL[Đánh giá căn cứ và điều kiện pháp luật]
    LEGAL --> NEED{Thiếu field thì mục đích có thực hiện hợp lý được không?}
    NEED -->|Có thể không cần| DROP[Bỏ field hoặc chuyển thành tùy chọn nếu có mục đích riêng]
    NEED -->|Thực sự cần| LESS{Có cách ít dữ liệu hơn?}
    LESS -->|Có| REDUCE[Giảm độ chi tiết hoặc xác minh bằng chứng ít dữ liệu]
    LESS -->|Không| COND{Chỉ cần ở nhánh/tình huống nào?}
    REDUCE --> COND
    COND -->|Theo nhánh| CONDITIONAL[Conditional required tại điểm phát sinh]
    COND -->|Mọi người trong chức năng đó| REQUIRED[Required cho đúng chức năng]
    DROP --> CHECK[Review thông báo, quyền và retention]
    CONDITIONAL --> CHECK
    REQUIRED --> CHECK
    CHECK --> DESIGN[UI + API + Storage + Access + Sharing]
    DESIGN --> TEST[Kiểm thử bỏ field, từ chối tùy chọn và data flow]
    TEST --> RECORD[Phê duyệt có phạm vi và trigger rà soát]
```

Lưu đồ này chỉ là **cách tổ chức quyết định**, không xác định tự động điều kiện pháp lý. Ví dụ một trường có thể vẫn phải thu vì yêu cầu chuyên ngành ngay cả khi có phương án kỹ thuật thay thế; điều đó phải được kiểm chứng bởi đúng người có thẩm quyền.

## 6. Case study: đăng ký sự kiện với vé điện tử và vé bản cứng

Giả sử sản phẩm hỗ trợ hai phương thức:

1. **Vé điện tử:** gửi qua email.
2. **Vé bản cứng:** gửi qua đơn vị vận chuyển.

Ngoài ra người dùng có thể bật SMS nhắc lịch và đăng ký bản tin marketing.

### 6.1. Ma trận yêu cầu tối thiểu

| Field | Vé điện tử | Vé bản cứng | SMS nhắc lịch | Bản tin | Giải thích |
| --- | --- | --- | --- | --- | --- |
| `eventId` | Cần | Cần | Đã có từ đăng ký | Không nhất thiết | Chọn sự kiện |
| `email` | Cần nếu giao vé qua email | Tùy phương thức gửi xác nhận đã thiết kế | Không bắt vì SMS | Có thể cần nếu chọn email marketing | Không tự tái sử dụng chéo mục đích |
| `recipientName` | Chỉ nếu tên là yêu cầu thực sự cho vé | Có thể cần giao đúng người | Không bắt cho SMS | Không bắt | Phải kiểm tra quy trình thật |
| `postalAddress` | Không thu | Có điều kiện: chỉ khi chọn giao nhận | Không liên quan | Không liên quan | Cần cho giao vật lý |
| `phone` | Không tự bắt | Chỉ khi giao nhận thực sự cần và không có phương án ít dữ liệu hơn | Có điều kiện nếu dùng SMS | Không tự bắt | Không lấy số vì “vendor thích có” |
| `dateOfBirth` | Không tự bắt | Không tự bắt | Không tự bắt | Không tự bắt | Nếu có điều kiện tuổi thực sự, thiết kế riêng |
| `idDocumentImage` | Không tự bắt | Không tự bắt | Không tự bắt | Không tự bắt | Chỉ cân nhắc khi nghĩa vụ thực tế cần |
| `gpsHistory` | Không cần | Không cần lịch sử liên tục | Không cần | Không cần | Không đồng nhất địa chỉ giao với theo dõi vị trí |
| `newsletterChoice` | Không bắt để nhận vé | Không bắt để nhận vé | Độc lập | Chỉ xử lý nếu cơ sở/điều kiện đáp ứng | Không mặc định cấp đồng ý |

Đây là **ma trận giả định để học**, không tuyên bố mọi sự kiện đều yêu cầu email hoặc mọi hãng vận chuyển đều không cần điện thoại. Nhu cầu thực tế phải được kiểm chứng với dịch vụ đã chọn và điều kiện áp dụng.

### 6.2. Trường “không cung cấp” không nhất thiết là lỗi

Nếu người dùng chọn vé điện tử và không nhập địa chỉ, đó là **hành vi hợp lệ**.

Nếu người dùng chọn vé bản cứng mà không nhập địa chỉ nhận, ứng dụng có thể báo lỗi có hướng dẫn. Nhưng nếu có cơ chế nhận trực tiếp tại quầy, cần cân nhắc cung cấp **lựa chọn nhận tại quầy** thay vì bắt địa chỉ cho tất cả.

### 6.3. Thử thay mục tiêu để thấy sự khác biệt

Nếu tổ chức bỏ vé vật lý và chỉ gửi vé điện tử, `postalAddress` không còn lý do bắt buộc trong hành trình mới. Không được giữ `required=true` chỉ để tương thích schema cũ.

Ngược lại, nếu một chức năng mới có điều kiện xác minh tuổi, **bài toán là chứng minh đạt ngưỡng**, không tự động quyết định phải lưu ngày sinh đầy đủ.

## 7. Ma trận purpose-to-field có thể kiểm tra

Một bảng governance nên liên kết quyết định “required” với câu hỏi “có cần thiết và có cơ sở không?”.

| Metadata | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `field_id` | `postal_address` | ID ổn định, không phụ thuộc nhãn UI |
| `processing_activity_id` | `ship_physical_ticket` | Hoạt động xử lý |
| `purpose_id` | `deliver_selected_physical_ticket` | Mục đích cụ thể |
| `requirement_type` | `CONDITIONAL` | Nhóm yêu cầu |
| `trigger` | `delivery_method = POSTAL` | Điều kiện xuất hiện |
| `necessity_reason` | Cần điểm nhận cho đơn được giao | Lý do kiểm chứng được |
| `alternative` | Nhận tại quầy nếu có hỗ trợ | Phương án khác |
| `lawful_basis_review_ref` | Tham chiếu review | Không bịa căn cứ từ tên field |
| `notice_ref` | Thông báo giao hàng | Minh bạch tại điểm thu |
| `data_owner` | Event Operations | Ai giải thích nhu cầu |
| `technical_custodian` | Event Platform | Ai triển khai |
| `recipient_scope` | Carrier assigned to that delivery | Ai thực sự cần |
| `retention_ref` | Lịch lưu đã duyệt cho đơn | Thời gian và điều kiện disposition |
| `review_trigger` | Đổi phương thức giao, vendor hoặc field | Khi nào xem lại |

Không nhất thiết phải tạo 14 cột trong một bảng duy nhất, nhưng phải có **nơi truy vết đáng tin cậy**. Nếu không biết người đề xuất trường là ai và lý do là gì, yêu cầu bắt buộc có nguy cơ trở thành thói quen lâu dài.

### 7.1. Mẫu YAML minh họa

```yaml
field_policy_id: physical-ticket-address
processing_activity_id: ship_physical_ticket
field_id: postal_address
requirement_type: CONDITIONAL
trigger:
  delivery_method: POSTAL
necessity_reason: deliver_selected_physical_ticket
alternatives_considered:
  - pickup_at_venue_when_supported
  - electronic_ticket_when_appropriate
collection_point: after_user_selects_postal_delivery
data_owner: event-operations
privacy_owner: privacy-program
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
recipient_scope: assigned_delivery_provider_only
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_ref: PENDING_PUBLISHED_NOTICE
retention_ref: PENDING_RETENTION_POLICY
approval_state: DRAFT
review_triggers:
  - new_delivery_method
  - carrier_change
  - new_data_field
  - legal_requirement_change
```

**Đây là cấu trúc giảng dạy chưa phê duyệt.** Các giá trị `PENDING` và `DRAFT` cố ý chỉ ra phần cần xem xét; không được đưa vào sản xuất và coi như đã chứng minh điều kiện pháp lý hay thông báo.

## 8. Required theo ngữ cảnh: một field không có một trạng thái toàn cục

Thiết kế biểu mẫu thường gặp:

```text
User
  ├── Chọn vé điện tử
  │     └── Chỉ yêu cầu thông tin cần gửi vé
  ├── Chọn giao bản cứng
  │     └── Yêu cầu thông tin giao nhận phù hợp
  └── Bật SMS nhắc lịch
        └── Yêu cầu số nhận SMS, nhưng không buộc bật SMS
```

### 8.1. Đừng yêu cầu dữ liệu sớm hơn nhu cầu

Một màn hình tạo tài khoản mới không nên hỏi địa chỉ nhà chỉ vì một ngày nào đó người dùng **có thể** mua vé bản cứng.

Cách triển khai phù hợp là **progressive collection**: thu khi người dùng bước vào một hành trình có nhu cầu thực. Mức độ bất tiện của việc hỏi thêm cần được cân bằng với quyền riêng tư; không nên tạo hàng chục popup vô nghĩa.

### 8.2. Tách quyết định chọn chức năng và dữ liệu chức năng cần

Người dùng có thể chọn nhận SMS; khi đó số điện thoại có thể cần cho **chức năng SMS đã được chọn**. Nhưng điều đó không chứng minh việc nhận SMS là **bắt buộc để tham gia sự kiện**.

Nên mô tả hai trạng thái khác nhau:

- `smsReminderEnabled`: người dùng muốn bật tính năng nhắc SMS trong phạm vi và điều kiện phù hợp.
- `smsPhone`: số cần dùng khi gửi SMS.

Không bắt `smsPhone` khi `smsReminderEnabled=false`. Nếu một số điện thoại dùng cho nhiều mục đích, vẫn cần **phân biệt các mục đích** và các điều kiện xử lý tương ứng.

## 9. Form UX: “bắt buộc” phải dễ hiểu, không gây áp lực sai

Một biểu mẫu tốt không chỉ có validation, mà còn **giải thích vì sao** dữ liệu được yêu cầu.

### 9.1. Ví dụ HTML dành cho vé điện tử

```html
<form method="post" action="/event-registrations">
  <label for="email">
    Email nhận vé <span aria-hidden="true">*</span>
  </label>
  <input id="email"
         name="email"
         type="email"
         autocomplete="email"
         aria-describedby="email-help"
         required>
  <p id="email-help">
    Dùng để gửi vé điện tử và thông tin liên quan đến
    đăng ký này. Xem thông báo quyền riêng tư.
  </p>

  <fieldset>
    <legend>Nhận nhắc lịch qua SMS (tùy chọn)</legend>
    <label for="sms-enabled">
      <input id="sms-enabled" type="checkbox"
             name="smsReminderEnabled">
      Tôi muốn nhận SMS nhắc lịch.
    </label>
    <!-- Chỉ hiện trường số điện thoại khi chức năng này được chọn.
         Backend vẫn phải kiểm tra điều kiện tương ứng. -->
  </fieldset>

  <button type="submit">Đăng ký</button>
</form>
```

Giải pháp hỗ trợ accessibility cần chỉ rõ trường bắt buộc **bằng chữ hoặc thuộc tính**, không chỉ bằng màu/biểu tượng. Thông báo phải đúng luồng dữ liệu thật; việc hiển thị một đoạn giải thích **không tự tạo đồng ý** nếu hoạt động đòi sự đồng ý hợp lệ.

### 9.2. Lỗi nên mô tả hành động khắc phục

**Không tốt:** “Bad request. Field missing.”

**Tốt hơn:** “Bạn đã chọn giao vé bản cứng. Vui lòng nhập địa chỉ nhận hoặc đổi sang vé điện tử nếu phù hợp.”

**Không tốt:** “Số điện thoại là bắt buộc” khi checkbox SMS đang tắt.

**Tốt hơn:** “Số điện thoại chỉ cần khi bạn bật tính năng nhắc lịch qua SMS.”

Tránh phản hồi lỗi chứa **toàn bộ request JSON, giấy tờ cá nhân hoặc token** trong giao diện, log và APM. Cần cho người dùng biết cách sửa mà không làm rò rỉ dữ liệu đã nhập.

### 9.3. Tránh dark patterns

| Kiểu thiết kế | Rủi ro | Hướng sửa |
| --- | --- | --- |
| Đánh dấu sẵn ô đăng ký tiếp thị | Suy đồng ý từ mặc định | Không chọn sẵn đối với hoạt động cần lựa chọn chủ động |
| Bắt nhập số điện thoại cho dịch vụ không dùng SMS | Thu quá mức | Bỏ hoặc chỉ yêu cầu khi chọn SMS |
| Dùng một checkbox “đồng ý mọi điều khoản và mọi quảng cáo” | Gộp những mục đích khác nhau | Tách xác nhận điều kiện sử dụng và lựa chọn marketing khi áp dụng |
| Ẩn nút tiếp tục nếu không cung cấp dữ liệu tùy chọn | Làm tùy chọn trở thành bắt buộc | Cho phép hoàn tất chức năng chính nếu đủ điều kiện |
| Hiển thị `optional` nhưng backend bắt `NOT NULL` | Trải nghiệm sai và thu thừa | Sửa schema/validation theo ngữ cảnh |
| Bắt ảnh giấy tờ “để bảo mật” khi không có đánh giá | Tăng dữ liệu nhạy cảm và rủi ro | Xem cơ chế xác minh tối thiểu phù hợp |

## 10. Giá trị rỗng, null, false và not-provided mang nghĩa khác nhau

Một lỗi thiết kế phổ biến là gộp mọi “không có giá trị” thành một trạng thái.

| Giá trị | Có thể có nghĩa | Cần chú ý |
| --- | --- | --- |
| Không có thuộc tính trong JSON | Client không gửi field | Không suy đồng ý hoặc từ chối chủ động |
| `null` | Chưa có giá trị hoặc chủ động xóa tùy API | Phải định nghĩa hợp đồng rõ |
| `""` | Chuỗi rỗng | Có thể không phải giá trị hợp lệ cho field required |
| `"   "` | Chuỗi toàn khoảng trắng | `@NotNull` vẫn có thể chấp nhận; cân nhắc `@NotBlank` |
| `false` | Có thể là lựa chọn không bật, khác `null` | Không coi false là missing tùy tiện |
| `0` | Giá trị số hợp lệ trong nhiều bài toán | Không dùng truthy/falsy để thay rule nghiệp vụ |
| `[]` | Danh sách rỗng | Không nhất thiết thiếu; xem mục đích |
| `NOT_ASKED` | Chưa thu lựa chọn | Không suy thành `GRANTED` |
| `WITHDRAWN` | Đã rút lựa chọn trước đó | Phải ngừng hành vi tương ứng khi áp dụng |

Với consent, `NOT_ASKED` và `DENIED` có thể đều khiến một luồng tùy chọn không được chạy, nhưng **bằng chứng và ý nghĩa khác nhau**. Với địa chỉ giao hàng, `null` có thể hợp lệ khi `deliveryMethod=DIGITAL`.

### 10.1. Một schema duy nhất cho mọi nhánh thường là nguyên nhân

Khi DB có:

```sql
postal_address TEXT NOT NULL
```

…nhưng sản phẩm hỗ trợ vé điện tử không có địa chỉ, đội dev có thể buộc người dùng nhập `"N/A"`, `"-"` hoặc địa chỉ giả. Đây là **mô hình dữ liệu sai**, dẫn đến chất lượng dữ liệu kém và thu thừa.

Giải pháp có thể là phân biệt theo loại giao, bảng địa chỉ giao riêng hoặc ràng buộc có điều kiện.

## 11. Validation nhiều lớp: frontend, backend, database và tích hợp

**HTML `required` chỉ hỗ trợ trải nghiệm; không phải rào chắn bảo mật hoặc quyền riêng tư.** Client có thể gửi request thủ công. Mỗi lớp có trách nhiệm riêng:

| Lớp | Trách nhiệm | Điều không được suy |
| --- | --- | --- |
| **Frontend** | Hiển thị đúng trường cần cho ngữ cảnh, trợ giúp và lỗi dễ hiểu | Không chứng minh client không thể gửi trường khác |
| **API/Backend** | Validate điều kiện nghiệp vụ, auth, ownership, purpose, reject field dư khi phù hợp | Không tự tạo căn cứ pháp lý chỉ vì DTO hợp lệ |
| **Database** | Bảo đảm toàn vẹn dữ liệu, ràng buộc trạng thái có điều kiện | `NOT NULL` không chứng minh trường bắt buộc với mọi người |
| **Service-to-service** | Data contract theo consumer, field allowlist, recipient scope | Thành công HTTP không chứng minh được chia sẻ hợp lệ |
| **Worker/Queue** | Đọc dữ liệu vừa đủ, kiểm tra quyền/lựa chọn hiệu lực tại thời điểm dùng khi cần | Job cũ không tự được phép sau khi điều kiện thay đổi |
| **QA/Monitoring** | Kiểm chứng người dùng không nhập vẫn hoàn thành nhánh hợp lệ, phát hiện data flow thừa | Không chỉ kiểm tra “tất cả ô nhập đủ” |

### 11.1. Kiểm tra thiếu trường và trường thừa

Với mục đích **thu tối thiểu**, có hai loại lỗi:

1. **Thiếu dữ liệu thật sự cần:** yêu cầu chưa thể hoàn thành, cần báo chính xác.
2. **Dữ liệu thừa ngoài mục đích:** nếu server nhận rồi tự lưu, log, chia sẻ thì có thể tạo nguy cơ quyền riêng tư dù request không lỗi.

Một thiết kế an toàn có thể **từ chối dữ liệu không thuộc hợp đồng API** thay vì im lặng cất vào database. Với schema tiến hóa, phải quy định hành vi khi xuất hiện field mới; không dùng phản hồi lỗi để log lại nguyên payload.

## 12. Java 17/Spring Boot: DTO cho trường bắt buộc theo điều kiện

Ví dụ này hỗ trợ **hai phương thức vé**. Để đơn giản, email được giả định là cần cho tài khoản và thông tin xác nhận trong cả hai nhánh của sản phẩm minh họa. Trong sản phẩm có kênh xác nhận khác, cần đánh giá lại thay vì ép email cho mọi trường hợp.

### 12.1. Enum và request DTO

```java
public enum DeliveryMethod {
    DIGITAL,
    POSTAL
}
```

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    @NotNull DeliveryMethod deliveryMethod,
    String recipientName,
    String postalAddress
) {}
```

Ở đây:

- `eventId` và `email` được yêu cầu trong **ngữ cảnh API minh họa**.
- `deliveryMethod` cần có để xác định nhánh.
- `recipientName` và `postalAddress` **không đặt `@NotBlank` toàn cục** vì vé điện tử không cần giao nhận.
- Validation của `POSTAL` phải được thực hiện **theo điều kiện**.

Đây là mã minh họa, không phải kết luận mọi sự kiện cần thu họ tên. Nếu bên vận chuyển thực tế có cách giao khác hoặc người dùng chọn nhận tại quầy, phải bổ sung nhánh đúng thay vì bịa dữ liệu.

### 12.2. Rule theo điều kiện

```java
public final class RegistrationFieldRules {

    public void validate(CreateRegistrationRequest request) {
        if (request.deliveryMethod() == null) {
            throw new IllegalArgumentException(
                "Delivery method is required");
        }

        if (request.deliveryMethod() == DeliveryMethod.POSTAL) {
            requireNonBlank(request.recipientName(),
                "Recipient name required for postal delivery");
            requireNonBlank(request.postalAddress(),
                "Postal address required for postal delivery");
        }

        if (request.deliveryMethod() == DeliveryMethod.DIGITAL) {
            // Từ chối trường không cần, tránh vô tình lưu/log thêm.
            if (hasText(request.postalAddress())
                    || hasText(request.recipientName())) {
                throw new IllegalArgumentException(
                    "Postal delivery fields must not be supplied");
            }
        }
    }

    private static void requireNonBlank(
            String value, String message) {
        if (!hasText(value)) {
            throw new IllegalArgumentException(message);
        }
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

**Điểm thiết kế:** Validation theo nhánh không phải chứng minh luật, mà là **thực thi những yêu cầu nghiệp vụ đã được phê duyệt**. Nếu sản phẩm cho phép tên hiển thị trên vé điện tử, logic trên cần một mục đích mới được đánh giá rồi cập nhật, không tự thu thông tin vì đã có trường.

Trong sản xuất, nên chuyển lỗi sang **structured validation errors** phù hợp, không dùng thông điệp exception thô để hiển thị, kiểm tra chuỗi trắng, chuẩn hóa địa chỉ và định dạng theo nhu cầu thực. Không log toàn bộ request khi validation thất bại.

### 12.3. Service chỉ lưu trường cần cho nhánh

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EventRegistrationService {

    private final RegistrationFieldRules fieldRules;
    private final RegistrationRepository repository;

    public EventRegistrationService(
            RegistrationFieldRules fieldRules,
            RegistrationRepository repository) {
        this.fieldRules = fieldRules;
        this.repository = repository;
    }

    @Transactional
    public UUID register(
            UUID authenticatedSubjectId,
            CreateRegistrationRequest request) {

        fieldRules.validate(request);

        // Phải kiểm tra sự kiện đang mở, quyền đăng ký
        // và các điều kiện nghiệp vụ trước khi ghi.
        if (request.deliveryMethod() == DeliveryMethod.DIGITAL) {
            return repository.createDigital(
                authenticatedSubjectId,
                request.eventId(),
                request.email());
        }

        return repository.createPostal(
            authenticatedSubjectId,
            request.eventId(),
            request.email(),
            request.recipientName(),
            request.postalAddress());
    }
}
```

`RegistrationRepository` là interface ứng dụng giả định, chưa được định nghĩa. Ví dụ không bao gồm payment, xử lý lỗi trùng đăng ký, authz, chống abuse, chính sách chia sẻ hay lưu giữ. Khi triển khai thật cần:

- Lấy `authenticatedSubjectId` từ nguồn đã xác thực, không tin ID tùy ý từ client.
- Không dùng request DTO làm entity DB hoặc payload gửi vendor.
- Có field allowlist khác nhau cho sender email và đối tác giao nhận.
- Có transaction/idempotency phù hợp, đặc biệt khi gửi tới hệ thống ngoài.
- Không mặc định trường địa chỉ được dùng cho analytics hoặc quảng cáo.
- Có cấu hình retention riêng cho dữ liệu giao nhận và giao dịch.

### 12.4. Controller bật Bean Validation

```java
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/registrations")
public class EventRegistrationController {
    private final EventRegistrationService service;

    public EventRegistrationController(
            EventRegistrationService service) {
        this.service = service;
    }

    @PostMapping
    public UUID register(
            @Valid @RequestBody CreateRegistrationRequest request,
            @CurrentSubject AuthenticatedSubject subject) {
        return service.register(subject.id(), request);
    }
}
```

`@CurrentSubject` và `AuthenticatedSubject` là kiểu/annotation giả định của hệ thống. `@Valid` sẽ kiểm tra những constraint được khai báo khi có hạ tầng validation, nhưng **không tự động biết các điều kiện giữa hai field**; vì vậy service gọi `fieldRules.validate()`.

Một thiết kế khác có thể dùng class-level custom constraint, validation groups hoặc các DTO khác nhau cho từng loại giao; chọn cách dễ hiểu, dễ kiểm thử và không tạo trường bắt buộc không cần.

## 13. PostgreSQL: constraint theo phương thức giao

Ví dụ một bảng có thể ghi nhánh giao dịch mà không bắt địa chỉ cho vé điện tử:

```sql
CREATE TABLE event_registration (
    registration_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    event_id TEXT NOT NULL,
    confirmation_email TEXT NOT NULL,
    delivery_method TEXT NOT NULL
        CHECK (delivery_method IN ('DIGITAL', 'POSTAL')),
    recipient_name TEXT,
    postal_address TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (
        (
            delivery_method = 'DIGITAL'
            AND recipient_name IS NULL
            AND postal_address IS NULL
        )
        OR
        (
            delivery_method = 'POSTAL'
            AND recipient_name IS NOT NULL
            AND LENGTH(TRIM(recipient_name)) > 0
            AND postal_address IS NOT NULL
            AND LENGTH(TRIM(postal_address)) > 0
        )
    )
);
```

Ràng buộc thể hiện **ngữ cảnh mẫu**: vé điện tử không lưu dữ liệu giao nhận; vé bản cứng cần tên và địa chỉ giao phù hợp. Nếu sản phẩm hỗ trợ giao tại quầy, mã pickup hoặc nhiều kênh liên hệ, cần thay schema và rule theo quyết định mới.

**Những giới hạn cần hiểu:**

- `confirmation_email TEXT NOT NULL` vẫn chấp nhận chuỗi trắng nếu không có validation khác; backend cần kiểm tra.
- Check constraint bảo đảm tính toàn vẹn, **không kiểm chứng được địa chỉ có đúng, mục đích hợp pháp, người dùng đã được thông báo hay không**.
- Không tự gắn `NOT NULL` cho các trường chỉ dùng bởi một nhánh.
- Dữ liệu cá nhân trong index, backup và log DB vẫn cần lifecycle và quyền tương ứng.
- Nếu dùng bảng riêng cho `postal_delivery`, có thể giảm khả năng trường giao nhận bị truy cập bởi những luồng chỉ cần vé điện tử.

### 13.1. Database `NOT NULL` không được dùng thay cho policy

Giả sử một schema cũ bắt `phone NOT NULL` vì hệ thống gọi điện xác nhận. Khi sản phẩm chuyển sang xác nhận qua email, giữ constraint và tiếp tục hỏi phone chỉ để “khỏi sửa database” là **nợ thiết kế gây thu thừa**.

Cần migration có kiểm soát: thay API/validation, rà soát dữ liệu cũ, phân quyền, lịch lưu và các consumer đang phụ thuộc trường.

## 14. Kiểm thử bắt buộc, không bắt và trường thừa

### 14.1. JUnit cho conditional fields

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RegistrationFieldRulesTest {

    private final RegistrationFieldRules rules =
        new RegistrationFieldRules();

    @Test
    void digitalTicketWorksWithoutPostalData() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.DIGITAL, null, null);

        assertDoesNotThrow(() -> rules.validate(request));
    }

    @Test
    void postalDeliveryRequiresPostalAddress() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.POSTAL, "Người nhận", null);

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }

    @Test
    void digitalTicketRejectsUnnecessaryAddress() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.DIGITAL,
            null, "Địa chỉ không cần");

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }

    @Test
    void postalDeliveryRequiresNonBlankRecipient() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.POSTAL, "   ", "Địa chỉ giao");

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }
}
```

Unit test chỉ kiểm tra rule trong code. Để kiểm thử đầy đủ cần kết hợp Bean Validation, endpoint HTTP, authentication, DB constraints, serialization, field allowlist của vendor và UI.

### 14.2. Ma trận kiểm thử theo hành trình

| Kịch bản | Kỳ vọng |
| --- | --- |
| Vé điện tử, không có address | Thành công nếu đủ điều kiện nghiệp vụ |
| Vé điện tử, request kèm address | Không tự lưu/đưa sang nhà vận chuyển; xử lý field dư theo API contract |
| Vé bản cứng, thiếu địa chỉ | Lỗi dễ hiểu; không tạo đơn giao sai |
| Vé bản cứng, chỉ có khoảng trắng | Không chấp nhận |
| Người không chọn SMS | Không yêu cầu số điện thoại cho SMS |
| Người không đăng ký bản tin | Không tự cấp consent hay gửi bản tin |
| Client tự thêm `dateOfBirth` | Không tự đưa field không thuộc DTO vào persistence/log |
| User A sửa `registrationId` của B | Không được tạo/xem dữ liệu của B |
| Hãng giao nhận mới yêu cầu extra field | Không tự mở trường; trigger review |
| Schema entity được thêm `medicalNote` | Response/vendor payload không tự xuất trường mới |
| Consent service lỗi | Không tự bật mục đích phụ cần consent |
| Người dùng rút SMS/marketing | Tác vụ nền không dùng lựa chọn cũ ngoài phạm vi cho phép |
| Xóa dữ liệu giao nhận sau khi hết cần | Job/đối tác xử lý theo chính sách đã duyệt |
| Restore backup | Không phục hồi dữ liệu đã xóa/đã hạn chế vào luồng hoạt động ngoài phạm vi |

### 14.3. Không biến test tối thiểu thành test quá hạn chế

Nếu chính sách đã cho phép hai kênh liên lạc thay thế, bài test chỉ chấp nhận email sẽ vô tình **biến một phương án kỹ thuật thành nghĩa vụ nhập email**. Do đó test phải dựa trên quyết định đã được duyệt, không tự tạo yêu cầu mới.

## 15. Trường “bắt buộc” không nhất thiết phải do người dùng tự nhập

Một số thông tin cần cho giao dịch nhưng **không nên yêu cầu người dùng nhập**:

- `createdAt`: hệ thống tạo.
- `registrationId`: hệ thống cấp mã.
- `authenticatedSubjectId`: lấy từ session/token được xác thực.
- `serverCalculatedPrice`: server tính từ điều kiện giao dịch đáng tin cậy.
- `isAdultForRestrictedService`: có thể xác minh bằng cơ chế phù hợp mà không nhất thiết giữ ngày sinh.
- `assignedDeliveryProviderId`: backend quyết định theo tuyến giao.
- `transactionStatus`: hệ thống ghi nhận từ quy trình.

Những trường này vẫn có thể là dữ liệu cá nhân hoặc liên kết về cá nhân và cần **mục đích, giới hạn truy cập, thời hạn lưu và quyền**. Nhưng việc chúng cần cho hệ thống không có nghĩa phải thêm ô nhập cho người dùng.

### 15.1. Đừng tin field bảo mật từ client

Không cho client tự gửi `subjectId` để nhận vé của người khác hoặc `isVerified=true` thay cho xác minh thật. Đây vừa là vấn đề security vừa là privacy.

Một bộ máy dựa trên `customerId` lấy từ URL nhưng không kiểm tra sở hữu có thể vô tình xem/sửa dữ liệu người khác, dù form chỉ có một trường bắt buộc.

## 16. Chọn phương án thay thế ít xâm lấn

Khi một nhóm nói “bắt buộc phải thu trường X”, hãy xem liệu **kết quả** có thể đạt bằng cách khác.

| Mục tiêu | Cách thu rộng dễ thấy | Phương án có thể ít dữ liệu hơn |
| --- | --- | --- |
| Xác minh đủ tuổi | Ngày sinh đầy đủ hoặc ảnh giấy tờ cho mọi người | Xác nhận đạt ngưỡng bằng phương pháp hợp lệ, lưu chứng cứ tối thiểu |
| Tìm cửa hàng gần nhất | GPS chính xác liên tục và lịch sử di chuyển | Mã khu vực/người dùng chọn khu vực; vị trí tức thời nếu thật sự cần |
| Nhắc lịch | Email và số điện thoại của mọi người | Một kênh do người dùng chọn |
| Phân tích số lượng đăng ký | Xuất nguyên bảng người đăng ký | Tổng hợp số lượng theo sự kiện/ngày |
| Ngăn đăng ký trùng | Thu ảnh giấy tờ của mọi người | Mã đăng ký/token hoặc cơ chế giảm dữ liệu phù hợp |
| Hỗ trợ giao hàng | Toàn bộ hồ sơ tài khoản | Địa chỉ/đầu mối chỉ cho đơn đang giao |
| Cá nhân hóa nội dung | Thu mọi click và định danh lâu dài | Preference cục bộ, phân nhóm ít chi tiết, mô hình giảm định danh |
| Báo cáo tuổi trung bình | Ngày sinh đầy đủ, giữ vô thời hạn | Nhóm tuổi có độ chi tiết phù hợp khi đủ mục đích |

**Không phải phương án giảm dữ liệu nào cũng đáp ứng mọi yêu cầu.** Ví dụ trong một lĩnh vực được luật yêu cầu xác minh danh tính đầy đủ, chỉ hỏi “bạn đủ tuổi chưa?” có thể không đủ. Quyết định phải có căn cứ và phương án kiểm chứng tương ứng.

### 16.1. Tối thiểu hóa không được làm tăng phân biệt đối xử

Một kênh xác minh chỉ chấp nhận SMS có thể làm khó người không có số điện thoại hoặc ở nơi kết nối kém. Nếu mục đích có thể đáp ứng bằng lựa chọn khác, nên thiết kế phương án thay thế phù hợp thay vì coi số điện thoại là bắt buộc toàn cục.

Tối thiểu hóa cần xem **quyền tiếp cận dịch vụ**, tính khả dụng và khả năng phục hồi sai sót, không chỉ giảm số cột.

## 17. Dữ liệu nhạy cảm và trẻ em: mức thận trọng cao hơn

Dữ liệu sức khỏe, thông tin sinh trắc, dữ liệu trẻ em hoặc các nhóm dữ liệu đặc biệt theo pháp luật áp dụng có thể yêu cầu **điều kiện xử lý bổ sung và kiểm soát rủi ro**.

Ví dụ:

- Ứng dụng học tập không nên yêu cầu ảnh giấy tờ và thông tin sức khỏe cho mọi học viên chỉ để lưu tiến độ.
- Ứng dụng sức khỏe có thể cần một số dữ liệu y tế thật sự phục vụ chăm sóc, nhưng không vì vậy gửi chúng sang SDK quảng cáo.
- Dịch vụ phục vụ người chưa thành niên cần xem quyền đại diện, ngôn ngữ minh bạch và mức bảo vệ phù hợp.
- Hệ thống nhận dạng sinh trắc có thể tạo rủi ro đặc thù; phải cân nhắc phương án ít xâm lấn và các điều kiện pháp lý, kỹ thuật phù hợp.

### 17.1. Câu hỏi bổ sung trước khi gắn required

1. Có thực sự cần **thông tin định danh chính xác** hay chỉ kết quả xác nhận?
2. Có phương pháp ít nhạy cảm hơn để thực hiện mục đích không?
3. Người dùng có quyền lựa chọn thực tế không?
4. Dữ liệu có thể gây kỳ thị, theo dõi hoặc rủi ro an toàn khi bị lộ không?
5. Có bên nhận bên ngoài, thầu phụ hoặc vùng xử lý mới không?
6. Phải thực hiện PIA/DPIA hay đánh giá tương đương theo luật/rủi ro không?
7. Khi mục đích kết thúc, cách xóa hoặc giới hạn lưu ra sao?

Không có nguyên tắc rằng “dữ liệu nhạy cảm luôn không được thu”. Trọng tâm là **thu đúng khi cần và đáp ứng điều kiện, giới hạn và bảo vệ thích hợp**.

## 18. Privacy notice và sự đồng ý không phải một điều

Một form có thể cần email để giao vé; một mục đích khác có thể yêu cầu **lựa chọn nhận bản tin**. Hai vấn đề khác nhau:

- **Privacy notice:** giải thích dữ liệu nào được xử lý, vì sao, bên nhận, thời hạn/tiêu chí, quyền và liên hệ theo nghĩa vụ áp dụng.
- **Consent/lựa chọn:** cơ chế người dùng biểu thị quyết định cho hoạt động cần sự đồng ý hoặc lựa chọn theo quy định.
- **Trường bắt buộc:** điều kiện cần cho một chức năng/mục đích cụ thể; không tự là cơ sở pháp lý.
- **Chấp nhận điều khoản dịch vụ:** quan hệ với điều kiện cung cấp dịch vụ, không mặc nhiên đồng nhất với consent cho quảng cáo hoặc profiling.

### 18.1. Anti-pattern: đồng ý quảng cáo là trường bắt buộc

```html
<!-- Thiết kế cần xem xét lại: buộc consent mục đích phụ. -->
<label>
  <input type="checkbox" name="marketingConsent" required>
  Tôi đồng ý nhận mọi quảng cáo để được đăng ký vé.
</label>
```

Nếu nhận quảng cáo là **mục đích độc lập và dựa vào đồng ý**, việc ép chọn `true` để dùng dịch vụ không liên quan có thể tạo vấn đề về tính tự nguyện và điều kiện pháp lý. Cần đánh giá căn cứ, phạm vi và cơ chế lựa chọn theo luật, thay vì dùng HTML `required` để suy rằng hợp lệ.

Không áp dụng công thức “mọi xử lý đều phải có checkbox đồng ý”. Có hoạt động có căn cứ độc lập; quan trọng là phân loại **từng mục đích** và kiểm tra điều kiện thật.

### 18.2. Không biến “đã đọc privacy notice” thành consent

Một người xác nhận đã nhìn thấy thông tin không nhất thiết đồng ý với mọi xử lý. Dữ liệu về phiên bản notice có ích cho minh bạch/bằng chứng nhưng **không chứng minh lựa chọn hợp lệ** nếu thiếu các yếu tố tương ứng.

## 19. Những trường bắt buộc ẩn ngoài biểu mẫu

Ngay cả khi form chỉ hỏi email, sản phẩm vẫn có thể thu thêm qua:

- **Web SDK:** định danh thiết bị, URL, sự kiện click, thuộc tính tài khoản.
- **Mobile SDK:** advertising ID, GPS hoặc metadata thiết bị.
- **Cookie/storage:** ID bền vững hoặc liên kết phiên.
- **Backend logs:** IP, request headers, body hoặc token.
- **APM/tracing:** URL chứa thông tin cá nhân, stack trace kèm payload.
- **Queue/DLQ:** bản sao event chứa toàn bộ entity.
- **Fraud detection:** đặc trưng suy luận và fingerprint thiết bị.
- **Third-party enrichment:** thông tin được mua/nhận thêm sau đăng ký.
- **Uploaded files:** EXIF, metadata, dữ liệu trong file không cần cho chức năng.
- **Backups/exports:** bản sao dữ liệu lâu hơn vòng đời nghiệp vụ.

**Đây cũng là thu thập hoặc tạo/nhận dữ liệu cần đánh giá**, dù người dùng không nhìn thấy một ô nhập có dấu `*`.

### 19.1. Ví dụ: analytics SDK không được tự coi là thành phần thiết yếu

Một SDK có thể tuyên bố các field “required by SDK”. Nhưng nếu mục đích phân tích là tùy chọn và dữ liệu không cần cho chức năng chính, **yêu cầu của SDK không biến chúng thành trường bắt buộc với người dùng**.

Thay SDK, giảm event, cấu hình tắt định danh hoặc bỏ hẳn chức năng phụ có thể là cách đúng hơn so với ép thu thông tin.

### 19.2. Tự động logging cũng cần minimization

```java
// Không nên khi request có dữ liệu cá nhân:
log.info("registration={}", request);

// Có thể dùng metadata được duyệt:
log.info("registrationResult={} correlationRef={}",
         "CREATED", safeCorrelationReference);
```

`safeCorrelationReference` vẫn có thể liên kết về người, nên cần quyền và retention tương ứng. Khi validation thất bại, tránh log **toàn bộ request body chứa email/địa chỉ/giấy tờ** để debug.

## 20. Thu thập gián tiếp và dữ liệu được suy luận

Một field có thể “không bắt người dùng nhập” nhưng vẫn được tổ chức nhận từ nguồn khác hoặc suy luận.

Ví dụ:

- API enrichment bổ sung công ty, chức danh và khu vực của người dùng.
- CRM ghép số điện thoại từ hồ sơ đối tác.
- Mô hình phân tích tạo `dropoutRiskScore` từ tiến độ học.
- Thiết bị sinh fingerprint không hiển thị trên form.
- Hệ thống chấm điểm gian lận tạo nhãn từ hoạt động đăng nhập.

Cần xác định:

1. Nguồn dữ liệu có quyền cung cấp không và dự kiến sử dụng cho mục đích gì?
2. Tổ chức nhận và kết hợp dựa trên điều kiện nào?
3. Có cần **toàn bộ thông tin** hay chỉ một xác nhận hạn chế?
4. Có khả năng liên kết/re-identification hoặc suy ra thuộc tính nhạy cảm không?
5. Người dùng cần được thông tin thế nào theo quy định áp dụng?
6. Làm sao sửa dữ liệu sai, đáp ứng quyền và xóa khi hết cần?

“Không có ô required” **không đồng nghĩa không thu dữ liệu cá nhân**.

## 21. Bảo mật và quyền truy cập theo nhu cầu của từng consumer

Khi xác định trường bắt buộc, phải hỏi: **Bắt buộc cho ai?** Một field có thể cần trong service giao hàng nhưng không cần ở giao diện nhân viên check-in.

| Consumer | Dữ liệu thực sự cần theo ví dụ | Không nên mặc định có |
| --- | --- | --- |
| Người tham dự xem trạng thái vé | ID đăng ký, sự kiện, trạng thái | Địa chỉ giao hàng nếu đang xem vé điện tử |
| Nhân viên check-in | Mã vé, trạng thái xác nhận | Email, địa chỉ, ngày sinh khi không cần |
| Nhà cung cấp gửi email vé | Email và nội dung/mã vé | Thông tin thanh toán, số điện thoại, GPS |
| Nhà vận chuyển được phân công | Thông tin giao nhận cần cho đúng đơn | Danh sách mọi người tham dự |
| Nhóm báo cáo | Số đăng ký theo ngày/sự kiện | Dữ liệu định danh từng người nếu chỉ cần tổng |
| Security Operations | Metadata tối thiểu để phát hiện sự cố | Mọi nội dung ticket hỗ trợ nếu không có nhiệm vụ |
| Công cụ AI ngoài tổ chức | Chỉ dữ liệu thuộc mục đích đã được phê duyệt | Toàn bộ DB production vì API hỗ trợ import |

Data minimization **không dừng ở lúc nhập**. Mỗi query, API response, log, bảng báo cáo và dữ liệu chuyển cho đối tác phải được đánh giá theo nhu cầu riêng.

### 21.1. DTO theo từng mục đích

Một entity nội bộ có thể chứa nhiều field dùng cho nhiều mục đích. Không serialize toàn bộ entity ra ngoài:

```java
public record TicketSummaryResponse(
    String ticketReference,
    String eventTitle,
    String status
) {}

public record PostalShipmentPayload(
    String ticketReference,
    String recipientName,
    String postalAddress
) {}
```

Các payload là ví dụ; việc bên vận chuyển có cần số liên lạc hoặc thông tin khác phải được xác minh. Mỗi DTO cũng cần object-level authorization, kiểm tra đúng đơn được phân công và giới hạn bản ghi.

## 22. Retention: trường bắt buộc lúc thu không có nghĩa giữ mãi

Một số trường cần cho thời điểm thực hiện nhiệm vụ nhưng **có thể không cần sau đó**.

Ví dụ `postalAddress` được dùng để giao vé vật lý. Khi việc giao hoàn tất và các nghĩa vụ liên quan được giải quyết, cần xem dữ liệu nào còn mục đích hợp lệ hoặc nghĩa vụ lưu, dữ liệu nào phải xóa/hạn chế và bản sao nào còn tồn tại.

| Loại dữ liệu | Thời điểm cần | Khi nhiệm vụ kết thúc |
| --- | --- | --- |
| Email gửi vé | Khi gửi và hỗ trợ các bước liên quan | Rà soát mục đích và nghĩa vụ tiếp tục lưu |
| Địa chỉ giao vé | Khi giao vé vật lý và xử lý vấn đề giao | Xóa/giảm theo retention policy và nghĩa vụ đã xác minh |
| Số điện thoại SMS tùy chọn | Khi tính năng nhắc SMS còn hiệu lực | Ngừng khi không còn điều kiện và xử lý bản ghi liên quan |
| ID đăng ký | Theo dõi giao dịch và quyền | Lưu theo purpose/retention thích hợp |
| Log truy cập | Bảo mật/vận hành trong phạm vi cần | Xóa/giảm theo lịch lưu riêng |
| Bằng chứng đồng ý hoặc rút lại | Chứng minh trạng thái và bảo đảm hành vi đúng | Quản lý theo nghĩa vụ/bằng chứng và minimization |
| Chứng từ có nghĩa vụ lưu | Trong phạm vi yêu cầu đã xác minh | Không xóa trái nghĩa vụ, nhưng không mở rộng retention sang dữ liệu khác |

**Không bịa số ngày lưu** khi chưa xem luật và nghiệp vụ áp dụng. Retention nên có tiêu chí, owner, cơ chế thực thi và trigger rà soát.

### 22.1. Legal hold và bản sao lưu

Nếu dữ liệu nằm trong legal hold hợp lệ, cần giữ **đúng phạm vi** cho mục đích bảo toàn; không đóng băng toàn bộ hồ sơ chỉ vì một chứng từ liên quan.

Backup có vòng đời riêng, nhưng không nên trở thành lý do mặc định “không xóa được”. Cần cơ chế kiểm soát bản sao và **tái áp dụng quyết định xóa/hạn chế sau restore** trước khi dữ liệu quay lại luồng sử dụng.

## 23. Quyền chủ thể và việc sửa trường từng được coi là bắt buộc

Một trường từng là bắt buộc có thể sai, thay đổi hoặc không còn cần. Data use policy và hệ thống phải hỗ trợ:

- **Truy cập/thông tin:** cá nhân biết loại dữ liệu, mục đích, bên nhận và quyền theo luật áp dụng.
- **Đính chính:** cập nhật địa chỉ hoặc dữ liệu không chính xác trong phạm vi phù hợp, gồm bên nhận đang dùng khi cần.
- **Xóa:** phân biệt trường hết mục đích với chứng từ phải lưu và ngoại lệ được xem xét.
- **Rút đồng ý:** dừng hoạt động tương lai dựa trên consent đã rút, không gộp với hoạt động có căn cứ độc lập.
- **Phản đối/hạn chế:** xác định mục đích nào phải ngừng/hạn chế theo quyền áp dụng.
- **Di chuyển dữ liệu:** chỉ cung cấp đúng loại và phạm vi quyền, không dump toàn bộ cột nội bộ.
- **Giải thích quyết định tự động:** xem các điều kiện pháp luật khi dữ liệu được dùng để suy luận hoặc ra quyết định.

**Không từ chối mọi yêu cầu xóa với lý do “trường này bắt buộc”**. Bắt buộc khi giao hàng không tự đồng nghĩa được giữ toàn bộ địa chỉ mãi mãi. Điều cần đánh giá là **mục đích và điều kiện còn hiệu lực tại thời điểm yêu cầu**.

## 24. RACI: ai xác nhận bắt buộc, ai triển khai?

| Công việc | Product/Processing Owner | Data Owner | Privacy Owner | Legal/Records theo vai trò | Engineering | QA/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định chức năng và kết quả cần | **A/R** | C | C | C | C | I |
| Đề xuất trường và phương án thay thế | R | **A/R** | C | C | C | I |
| Rà soát căn cứ/điều kiện và dữ liệu đặc biệt | C | C | R điều phối | **C/chuyên môn** theo thẩm quyền | I | C |
| Đánh giá minimization, privacy by default | C | R | **A/R** quy trình review | C | R | C |
| Thiết kế điều kiện required/optional | R | **A** nhu cầu | C | C nếu cần | **R** kỹ thuật | C |
| Thông báo tại điểm thu | R mô tả thực tế | C | **A/R** privacy review | C | R triển khai | R kiểm thử |
| API/DB validation và phân quyền | C | C | C | I | **A/R** | R kiểm thử |
| Đánh giá chia sẻ bên nhận | R nghiệp vụ | **A/R** field | R/C privacy | C khi cần | R contract | C |
| Retention và disposition | C | **A** nhu cầu | C quyền | C nghĩa vụ/ngoại lệ | **R** job và backup | R kiểm tra |
| Rà soát thay đổi field | **A** release nghiệp vụ | R | R review | C khi cần | R | R kiểm thử |

**Đây là RACI minh họa, không phải sơ đồ quyền pháp lý phổ quát.** Tổ chức phải xác định thẩm quyền quyết định cuối, trách nhiệm controller/processor hoặc các vai trò tương ứng theo luật, chức năng DPO nếu có và cách tránh xung đột lợi ích. Không để người muốn thu dữ liệu tự tuyên bố nó “bắt buộc” mà không có review thích hợp.

### 24.1. Chứng minh lý do khi đề xuất required

Một form request thay đổi field có thể yêu cầu:

- Mục đích nghiệp vụ và đối tượng.
- Bước nghiệp vụ thất bại nếu thiếu field.
- Phương án thay thế đã xem.
- Loại/độ nhạy dữ liệu và tác động nếu bị lộ/sử dụng sai.
- Điều kiện pháp luật đã rà soát hoặc đang chờ xác minh.
- Người nhận, quyền truy cập và retention.
- Owner, reviewer, phiên bản và ngày hiệu lực.
- Kế hoạch test các nhánh không cung cấp.

Nếu người đề xuất không chỉ ra được **bước nghiệp vụ nào thất bại** khi không thu trường, đó là dấu hiệu cần xem xét lại thay vì mặc định yêu cầu.

## 25. PIA/DPIA: khi nào yêu cầu trường có thể trở thành vấn đề rủi ro cao?

Việc thêm một trường có vẻ nhỏ nhưng tác động có thể lớn nếu trường đó là dữ liệu nhạy cảm, định danh bền vững, vị trí liên tục hoặc thông tin có thể suy luận về một nhóm dễ bị tổn thương.

Các câu hỏi screening:

1. Field có thể nhận diện hoặc liên kết các hồ sơ về một người không?
2. Có phải thông tin đặc biệt theo khung luật áp dụng không?
3. Có người chưa thành niên hoặc nhóm dễ bị tổn thương không?
4. Field có cần cho chức năng đã chọn hay chỉ làm giàu dữ liệu?
5. Có thể thay bằng kết quả xác nhận hoặc giảm độ chi tiết?
6. Số người bị ảnh hưởng, tần suất thu và thời gian lưu là bao nhiêu?
7. Có chia sẻ cho bên nhận mới hoặc chuyển dữ liệu qua biên giới không?
8. Có nguy cơ theo dõi, profiling, phân biệt đối xử hoặc thiệt hại an toàn không?
9. Người dùng có được giải thích và có lựa chọn thực tế theo quy định không?
10. Nếu có sai sót, người dùng có thể sửa/xóa và các bản sao có được cập nhật không?
11. Control nào có bằng chứng và rủi ro còn lại thế nào?
12. Có điều kiện pháp luật khiến PIA/DPIA hoặc đánh giá tương ứng bắt buộc không?

Không phải mọi field bắt buộc đều phải lập DPIA. Ngược lại, **đã được Product đánh dấu required không phải lý do miễn đánh giá** khi ngưỡng luật/rủi ro đòi hỏi.

## 26. Chỉ số để phát hiện việc thu thập quá mức

| Chỉ số | Muốn biết gì? | Giới hạn |
| --- | --- | --- |
| Tỷ lệ field có purpose/owner/necessity reason | Field có lý do cụ thể? | Có metadata không chứng minh tính cần thật |
| Số field được đánh dấu required nhưng thiếu review | Khoảng trống governance | Phải xem mức rủi ro và trạng thái hoạt động |
| Tỷ lệ bỏ form tại một trường bắt buộc | Field có tạo cản trở không? | Có thể do UX/validation, không chỉ vì privacy |
| Tỷ lệ người không dùng tính năng vẫn bị hỏi field | Conditional required hoạt động đúng không? | Cần đối soát UI/API |
| Số trường dư trong payload hoặc log | Có thu ngoài hợp đồng không? | Test có thể bỏ sót SDK và vendor |
| Số field thay thế bằng thông tin ít chi tiết hơn | Hiệu quả minimization | Phải xác minh vẫn đạt mục tiêu thật |
| Tỷ lệ API có DTO/allowlist chính xác | Tránh mở rộng không kiểm soát | DTO không thay object authorization |
| Số request bị reject vì không nhập dữ liệu optional | Phát hiện mâu thuẫn UI/backend | Cần xác định nhánh và điều kiện |
| Số field không có retention/recipient mapping | Rủi ro vòng đời | Có mapping chưa chắc job xóa hoạt động |
| Số SDK/background data flows chưa kiểm kê | Thu thập ẩn | Phải đối chiếu network thực tế |
| Tỷ lệ DSAR không tìm được bản sao | Mất khả năng thực hiện quyền | Cần inventory/log/vendor review |

**Không tối ưu số trường ít nhất bằng mọi giá**. Một hệ thống thiếu dữ liệu thiết yếu sẽ làm người dùng không nhận được dịch vụ hoặc ghi nhận sai giao dịch. Thành công là **chỉ thu dữ liệu cần, đủ đúng, trong phạm vi đã xác minh và không xâm lấn quá mức**.

## 27. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| “Database `NOT NULL` nên form phải hỏi” | Ràng buộc kỹ thuật biến thành thu thừa | Xem lại nghiệp vụ, schema và conditional constraint |
| “Có dấu * tức là hợp pháp” | Nhầm UI với căn cứ xử lý | Đánh giá mục đích và điều kiện luật |
| “Marketing muốn đầy đủ hồ sơ” | Purpose quá chung và thu vì khả năng dùng sau | Field-to-purpose, phương án bỏ/giảm |
| Dùng một form cho mọi phương thức | Bắt address dù người dùng chọn vé điện tử | Progressive collection và dynamic validation |
| Chỉ validate frontend | API có thể nhận payload thừa, sai hoặc do giả mạo | Backend, DB và integration tests |
| Chỉ dùng `@NotNull` cho string | Chuỗi trắng vẫn hợp lệ | `@NotBlank` và validation theo điều kiện |
| Dùng `boolean` mặc định false để mô tả “đã từ chối” | Mất phân biệt chưa hỏi và từ chối | Trạng thái lựa chọn rõ và evidence |
| Dùng checkbox tiếp thị `required` | Gộp mục đích phụ thành điều kiện dịch vụ | Tách hành trình và cơ chế lựa chọn theo luật |
| Tự hỏi ảnh ID để “chắc ăn” | Thu dữ liệu nhạy cảm không cần | Cơ chế xác minh tối thiểu được review |
| Thu GPS chính xác cho tìm kiếm theo khu vực | Theo dõi quá mức | Mã khu vực hoặc vị trí tức thời khi cần |
| Field mới tự xuất trong entity API | Rò rỉ thông tin ngoài consumer scope | DTO allowlist, exact-field tests |
| SDK thu dữ liệu ngoài form | Ẩn dòng dữ liệu/recipient | Network inspection và SDK gate |
| Lấy mọi field từ vendor enrichment | Mở rộng nguồn và mục đích không kiểm soát | Đánh giá nguồn, purpose và minimization |
| Coi hash email là dữ liệu vô danh | Vẫn có khả năng nhận diện lại | Xem liên kết, không tự miễn privacy review |
| Giữ trường bắt buộc mãi mãi | Tích lũy dữ liệu và bản sao | Retention theo mục đích, disposition |
| “Cần để giao hàng” nên dùng cho quảng cáo | Purpose creep | Tách mục đích và căn cứ xử lý |
| Dữ liệu sai, khó sửa vì trường required | Tổn hại quyền và chất lượng | Correction workflow, provenance |
| Yêu cầu quá nhiều thông tin xác minh người gửi DSAR | Tạo thêm rủi ro trong quy trình quyền | Xác minh tương xứng và retention riêng |
| Không xem nhóm trẻ em/dữ liệu đặc biệt | Đánh giá thấp rủi ro | Privacy/Legal và PIA/DPIA khi cần |
| Mỗi lần đổi vendor không xem lại field | Vendor đòi thêm dữ liệu “cho tiện” | Contract/field review và tests |
| Thay sản phẩm nhưng giữ nguyên schema required | Thu thừa kéo dài | Release trigger và migration chính sách |

## 28. Bài tập vận dụng

### Bài tập 1 — Form đăng ký sự kiện

**Bối cảnh:** Form vé điện tử bắt email, số điện thoại, ngày sinh, địa chỉ và tên công ty. Sản phẩm chỉ gửi vé và mã check-in qua email.

**Yêu cầu:** Phân loại từng field theo required/conditional/optional/unnecessary; đề xuất giao diện và giải thích cho người dùng.

*Gợi ý:* Bắt đầu từ kết quả gửi vé; email có thể là trường cần theo phương án đã chọn, các trường khác cần lý do độc lập. Không tự mặc định họ tên hoặc số điện thoại đều bắt buộc.

### Bài tập 2 — Giao nhận có điều kiện

**Bối cảnh:** Người dùng được chọn `DIGITAL` hoặc `POSTAL`. Backend dùng `postalAddress NOT NULL` cho mọi bản ghi.

**Yêu cầu:** Thiết kế lại dữ liệu/validation có điều kiện, kiểm thử ít nhất bốn kịch bản và giải thích cách tránh lưu giá trị `"N/A"`.

*Gợi ý:* DTO conditional, DB check theo delivery method, không hỏi địa chỉ khi DIGITAL, xem phương án nhận tại quầy.

### Bài tập 3 — “Luật yêu cầu”

**Bối cảnh:** Một nhóm muốn thu ảnh giấy tờ của mọi người tham dự, tuyên bố “để tuân thủ pháp luật” nhưng không có tham chiếu.

**Yêu cầu:** Liệt kê tài liệu, câu hỏi và trách nhiệm trước khi gắn trường required; đề xuất phương án ít dữ liệu hơn nếu điều kiện cho phép.

*Gợi ý:* Xác minh quy định, đối tượng, mục đích, trường cần, điều kiện riêng, retention, xử lý dữ liệu nhạy cảm và người phê duyệt.

### Bài tập 4 — Kênh xác nhận thay thế

**Bối cảnh:** Người dùng chỉ có email hoặc số điện thoại, nhưng form bắt cả hai để gửi xác nhận.

**Yêu cầu:** Đề xuất rule “ít nhất một kênh hợp lệ” và giải thích trade-off về accessibility, security, quyền riêng tư và chống abuse.

*Gợi ý:* Chọn một kênh đáp ứng chức năng, lưu cách liên hệ đã chọn, không tự dùng kênh khác cho tiếp thị.

### Bài tập 5 — Thu GPS ẩn qua SDK

**Bối cảnh:** Form không hỏi vị trí, nhưng một SDK mới nhận GPS và `deviceId` mỗi lần mở app để đo “tương tác”.

**Yêu cầu:** Xác định vì sao đây vẫn là thu dữ liệu, những mục đích/điều kiện cần review, biện pháp giảm và kiểm thử network.

*Gợi ý:* Không coi “SDK cần” là “người dùng phải cung cấp”; xem vị trí gần đúng, event không định danh và gate phù hợp.

### Bài tập 6 — Thêm AI recommendation

**Bối cảnh:** Nhóm AI muốn thêm bắt buộc ngày sinh, thu nhập và lịch sử sức khỏe để gợi ý nội dung học, dù hiện có thể gợi ý bằng mục tiêu và tiến độ.

**Yêu cầu:** Viết purpose-to-field map và PIA/DPIA screening; nêu dữ liệu nào phải loại hoặc xem xét đặc biệt.

*Gợi ý:* Phương án tiến độ/sở thích, tác hại profiling, điều kiện luật, nhóm dễ bị tổn thương, retention và vendor.

### Bài tập 7 — Vendor thay đổi data contract

**Bối cảnh:** Nhà vận chuyển mới đề nghị thêm email marketing, mọi địa chỉ cũ và ngày sinh bên cạnh địa chỉ giao của đơn đang xử lý.

**Yêu cầu:** Phân biệt trường cần cho giao đơn, trường không được tự gửi và quy trình cập nhật sharing register/notice/contract.

*Gợi ý:* Data Owner chứng minh từng field, Privacy/Legal rà soát mục đích/căn cứ, Engineering DTO allowlist và quyền theo đơn.

### Bài tập 8 — Request xóa dữ liệu từng bắt buộc

**Bối cảnh:** Người dùng yêu cầu xóa địa chỉ giao hàng sau khi đơn đã hoàn tất. Một phần chứng từ có thể còn nghĩa vụ lưu nhưng CRM cũng giữ địa chỉ để dự đoán mua hàng.

**Yêu cầu:** Phân biệt từng mục đích và trường, nêu ai quyết định retention và cách phản hồi trung thực.

*Gợi ý:* Tính bắt buộc lúc giao không tạo quyền giữ vĩnh viễn cho phân tích; xem ngoại lệ cụ thể, bản sao, nhà cung cấp và thời hạn.

### Bài tập 9 — Kiểm thử schema và tương thích ngược

**Bối cảnh:** Phiên bản mới bỏ yêu cầu số điện thoại, nhưng database vẫn `NOT NULL`, job ETL vẫn giả định trường có giá trị và API cũ bắt client gửi `"N/A"`.

**Yêu cầu:** Lập kế hoạch migration, điều chỉnh consumers, QA, monitoring và rollback an toàn.

*Gợi ý:* Thay constraint hợp lý, test các nhánh, thông báo deprecation, không lưu dữ liệu giả để tránh sửa downstream.

### Bài tập 10 — Đánh giá toàn bộ màn hình onboarding

**Bối cảnh:** Một ứng dụng học tập mới yêu cầu email, họ tên, giới tính, ngày sinh, ảnh đại diện, lớp, vị trí và danh bạ ngay khi mở. Đối tượng có thể gồm học viên nhỏ tuổi.

**Yêu cầu:** Thiết kế lại onboarding tối thiểu, chọn field phải hỏi lúc nào, tạo ma trận purpose, đánh giá rủi ro và viết 5 acceptance criteria.

*Gợi ý:* Chỉ thu phục vụ vào học; tính năng hồ sơ và kết nối là nhánh riêng; tránh tự thu vị trí/danh bạ; đánh giá người chưa thành niên và quyền đại diện khi áp dụng.

## 29. Checklist trước khi đánh dấu một trường là bắt buộc

- [ ] Trường có **mục đích cụ thể** chứ không phải “dùng sau này”?
- [ ] Đã nêu kết quả nghiệp vụ không đạt nếu thiếu trường?
- [ ] Đã xem phương án **không thu, giảm độ chi tiết, dùng xác nhận tối thiểu hoặc một kênh thay thế**?
- [ ] Phân loại đúng required, conditional, optional, generated, review hoặc unnecessary?
- [ ] Phạm vi nhóm chủ thể và thời điểm thu đã được xác định?
- [ ] Nếu viện yêu cầu pháp luật, có review căn cứ, điều kiện, đối tượng và thời điểm hiệu lực?
- [ ] Nếu field nhạy cảm hoặc liên quan trẻ em, đã xem điều kiện và rủi ro bổ sung?
- [ ] Trường có Data Owner và processing owner chịu trách nhiệm giải thích?
- [ ] Có Privacy/Legal review, notice và cơ chế lựa chọn đúng khi cần?
- [ ] Không buộc đồng ý mục đích phụ để hoàn thành chức năng độc lập?
- [ ] Frontend hiển thị đúng trường theo nhánh, có hướng dẫn và lỗi dễ hiểu?
- [ ] Backend validate điều kiện, auth và data contract, không tin trường tự khai?
- [ ] DB không bắt giá trị giả `"N/A"` hoặc `"-"` để thỏa `NOT NULL` vô lý?
- [ ] Schema cho phép trường không cần ở nhánh khác **thật sự vắng mặt**?
- [ ] API, DTO, GraphQL và export có field allowlist theo consumer?
- [ ] Không tự chuyển field vừa thêm trên entity sang response hoặc outbound event?
- [ ] SDK, logging, tracing, cookies, queues và enrichment đã được kiểm kê?
- [ ] Field có recipient scope, access, retention và chính sách xóa phù hợp?
- [ ] Có quy trình correction/DSAR và phối hợp với nhà cung cấp khi cần?
- [ ] Có integration tests cho **không nhập**, **chỉ nhập khi cần**, **trường thừa**, **đổi nhánh**, **thay vendor**?
- [ ] Có review trigger khi thêm chức năng, mục đích, luật, trường, SDK hoặc nơi nhận?
- [ ] Tài liệu quyết định phản ánh **hệ thống thật**, không chỉ nội dung trên biểu mẫu?

## 30. Tổng kết

1. **Trường bắt buộc phải được chứng minh theo mục đích và hoàn cảnh**, không phải theo nhu cầu thu thập tối đa hoặc constraint kỹ thuật có sẵn.
2. **Required, conditionally required, optional, generated và legally required khác nhau.** Một trường cần cho giao vé bản cứng không tự cần cho vé điện tử.
3. **Tối thiểu hóa bắt đầu trước biểu mẫu:** hỏi liệu chức năng có thể hoạt động với ít trường, ít chi tiết hoặc kênh thay thế không.
4. **Cần phân biệt yêu cầu nhập với căn cứ xử lý, thông báo và đồng ý.** Gắn dấu `*` hay thêm checkbox không làm một mục đích mới trở nên hợp lệ.
5. **Validation phải theo ngữ cảnh ở cả frontend, backend, database và hệ thống tích hợp**, đồng thời kiểm tra trường dư chứ không chỉ trường thiếu.
6. **Một field bắt buộc tại thời điểm thu không được tự sử dụng và giữ mãi.** Cần giới hạn purpose, actor, recipient, retention và đáp ứng quyền chủ thể theo luật áp dụng.
7. **Những dòng dữ liệu ẩn qua SDK, log, queue, enrichment và AI cũng cần đánh giá**, dù không có ô nhập ở giao diện.
8. **Quy tắc chỉ có giá trị khi kiểm chứng được** bằng ma trận purpose-to-field, quyết định có owner, test hành trình, kiểm tra network và đối soát dòng dữ liệu thực tế.

> **Câu hỏi design review cốt lõi:** “Nếu người dùng không cung cấp *trường này*, chính xác chức năng hoặc nghĩa vụ nào không thể thực hiện, vì sao phương án ít dữ liệu hơn không đủ, ai đã xác minh điều kiện đó, trường sẽ được dùng ở đâu và đến khi nào — và điều gì trong code, API, database, SDK và kiểm thử bảo đảm rằng chúng ta **không bắt thu nhiều hơn thực sự cần**?”
