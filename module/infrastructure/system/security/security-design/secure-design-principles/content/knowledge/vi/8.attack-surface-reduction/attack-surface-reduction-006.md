# Giảm dữ liệu được thu thập

> **Chương:** Giảm attack surface  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Giảm bề mặt tấn công bằng cách giới hạn dữ liệu hệ thống nhận, tạo, truyền và giữ lại theo nhu cầu thực tế. Bài học vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn và đánh giá ranh giới tin cậy **ngay từ khi thiết kế**.

## 1. Vì sao thu thập ít dữ liệu lại là một quyết định bảo mật?

Một ứng dụng đặt lịch hỗ trợ có thể chỉ cần tên hiển thị, kênh liên hệ, thời gian hẹn và mô tả vấn đề. Nếu biểu mẫu còn yêu cầu ngày sinh, địa chỉ nhà, ảnh giấy tờ tùy thân và toàn bộ lịch sử giao dịch dù không cần để đặt lịch, hệ thống tự tạo thêm tài sản có giá trị cho kẻ tấn công. Các dữ liệu đó có thể đi qua API, log, hàng đợi, hệ thống phân tích, sao lưu hoặc nhà cung cấp bên ngoài; mỗi nơi thêm một điểm có thể bị truy cập hoặc sử dụng sai.

**Giảm dữ liệu được thu thập (data minimization at collection)** là quyết định thiết kế chỉ tiếp nhận những thuộc tính, độ chi tiết và lượng thông tin đủ để thực hiện mục đích đã xác định, trong bối cảnh và thời điểm cần thiết. Mục tiêu của bài này là **giảm attack surface**: khi một loại dữ liệu không được thu thập, sẽ có ít đường xử lý, quyền truy cập, nơi lưu bản sao và hậu quả lộ lọt liên quan đến nó hơn.

Đây không phải lời khuyên “luôn thu thập càng ít byte càng tốt”. Chẳng hạn, hệ thống cần đủ dữ liệu để chống gian lận, xác thực quyền, ghi sự kiện kiểm toán bắt buộc hoặc đáp ứng yêu cầu nghiệp vụ đã được phê duyệt. Thiết kế cần phân biệt **dữ liệu cần thiết**, **dữ liệu tiện thì lấy** và **dữ liệu được lấy vì giả định rằng sau này có thể dùng**.

Sau bài học, người học có thể:

1. Lập danh mục dữ liệu đang được thu thập và xác định mục đích cụ thể của từng trường.
2. Phát hiện dữ liệu dư thừa ở biểu mẫu, API, telemetry, log, bản sao và tích hợp bên ngoài.
3. Đề xuất thu thập theo từng bước, trường dữ liệu cho phép, thông tin suy ra/tổng hợp và hạn chế lưu payload nguyên bản.
4. Thiết kế biện pháp bảo vệ tại các ranh giới tin cậy, bao gồm trạng thái khi dữ liệu thiếu, sai hoặc nhiều hơn dự kiến.
5. Đặt tiêu chí kiểm chứng về khả năng hoàn thành nghiệp vụ, mức giảm dữ liệu và rủi ro còn lại trước khi triển khai.

## 2. Phân biệt thu thập, sử dụng, lưu giữ và chia sẻ

Hệ thống có thể giảm thời gian lưu dữ liệu nhưng vẫn thu thập quá nhiều ngay từ đầu. Để quyết định đúng vị trí cần thay đổi, phải phân biệt các giai đoạn:

| Hoạt động | Câu hỏi thiết kế | Ví dụ rủi ro |
|---|---|---|
| **Thu thập (collection)** | Client, API, SDK hoặc đối tác gửi những trường nào vào hệ thống? | API nhận toàn bộ hồ sơ khách hàng chỉ để xác nhận mã đơn. |
| **Xử lý/sử dụng (processing)** | Thành phần nào biến đổi, phân tích hoặc đọc dữ liệu? | Worker có thể truy cập cả bản ghi nhạy cảm dù chỉ cần một trạng thái. |
| **Truyền/chia sẻ (transfer/disclosure)** | Dữ liệu nào vượt sang dịch vụ, tài khoản hoặc nhà cung cấp khác? | Gửi log thô có số điện thoại tới công cụ phân tích. |
| **Lưu trữ (storage)** | Dữ liệu tồn tại ở DB, object storage, cache, log hoặc hàng đợi nào? | Payload gốc được lưu cả trong DB lẫn dead-letter queue. |
| **Lưu giữ/xóa (retention/deletion)** | Cần giữ bao lâu và làm sao xóa các bản sao theo chính sách? | Dữ liệu được xóa khỏi bảng chính nhưng vẫn nằm trong snapshot dài hạn. |

**Thu thập ít hơn ngay từ ranh giới đầu vào** thường mạnh hơn việc nhận toàn bộ rồi che bớt ở giao diện: các bản sao phát sinh trong thời gian xử lý có thể đã chứa dữ liệu không cần thiết. Tuy vậy, ở một số nghiệp vụ cần nhận dữ liệu nhạy cảm tạm thời để xác minh rồi xóa nhanh. Khi đó phải ghi rõ lý do, vùng xử lý, thời gian tồn tại và quyền được phép xem dữ liệu.

Các cách bảo vệ này bổ sung cho nhau:

- **Data minimization:** Loại bỏ dữ liệu không cần ngay từ nguồn hoặc trước ranh giới tiếp theo.
- **Least privilege:** Giới hạn ai/process nào được truy cập phần dữ liệu còn cần giữ.
- **Secure defaults:** Trường tùy chọn và luồng thu thập bổ sung được tắt/không yêu cầu theo mặc định khi nghiệp vụ không cần.
- **Defense in depth:** Kiểm tra allowlist ở API, giới hạn quyền tại kho và loại dữ liệu nhạy cảm khỏi log ở các vị trí thích hợp.
- **Fail secure:** Không tự động ghi toàn bộ payload hay nới schema khi gặp lỗi xử lý.

Giảm dữ liệu phải đi cùng **giảm đường truy cập và số bản sao**, nếu không hệ thống vẫn có các ranh giới tin cậy không được kiểm soát.

## 3. Xác định dữ liệu nào đang đi qua hệ thống

Trước khi quyết định bỏ trường nào, hãy xây dựng **bản đồ luồng dữ liệu**. Đối với mỗi loại dữ liệu, cần biết nguồn, mục đích, độ nhạy cảm, nơi xử lý, người có quyền, thời gian cần giữ và nơi nó được truyền tiếp.

```mermaid
flowchart LR
    C["Người dùng / ứng dụng client"] -->|"Biểu mẫu, sự kiện"| A["API đầu vào: allowlist và xác thực"]
    A -->|"Trường cần thiết"| B["Service nghiệp vụ"]
    B -->|"Dữ liệu tối thiểu"| D[("Kho nghiệp vụ")]
    B -->|"Sự kiện đã lọc"| Q["Hàng đợi"]
    B -->|"Sự kiện không chứa bí mật"| L["Log / telemetry"]
    Q -->|"Trường đã duyệt"| X["Dịch vụ bên thứ ba"]
    B -. "Loại bỏ payload dư thừa trước khi truyền" .-> Z["Ranh giới kiểm soát"]
```

Sơ đồ là một ví dụ khái niệm. Trong hệ thống thực tế, còn có đường qua SDK di động, CDN, proxy, báo lỗi, trace, công cụ hỗ trợ khách hàng, bản sao lưu, dữ liệu huấn luyện/mô hình và hệ thống đối soát. Chỉ vẽ bảng `users` không đủ để biết hệ thống đang thu thập những gì.

### 3.1. Mẫu kiểm kê trường dữ liệu

| Trường/loại dữ liệu | Nguồn | Mục đích | Cần thiết? | Cách xử lý đề xuất |
|---|---|---|---|---|
| `ticket_id` | Server sinh | Nhận diện yêu cầu hỗ trợ | Có | Sinh phía server, không nhận ID tùy ý từ client |
| `contact_channel` | Người dùng chọn | Gửi kết quả hỗ trợ | Có nếu cần liên hệ | Cho chọn kênh; chỉ hỏi thông tin tương ứng |
| `contact_value` | Người dùng nhập | Trả lời yêu cầu | Có theo kênh đã chọn | Kiểm tra định dạng, giới hạn độ dài, bảo vệ khi lưu |
| `issue_category` | Người dùng chọn | Phân tuyến yêu cầu | Có thể cần | Danh sách loại vấn đề hữu hạn |
| `issue_description` | Người dùng nhập | Mô tả lỗi cụ thể | Có nhưng không cần mọi dữ liệu | Giới hạn độ dài; hướng dẫn không gửi mật khẩu/token |
| Ngày sinh | Người dùng | Chưa có mục đích cho hỗ trợ kỹ thuật | Không theo giả định | Không đưa vào biểu mẫu/schema/API |
| Ảnh giấy tờ | Người dùng | Không cần cho hỗ trợ thông thường | Không theo giả định | Không cho tải lên ở luồng này |
| Toàn bộ lịch sử đơn hàng | Hệ thống khác | Có thể chỉ cần mã đơn liên quan | Không cần toàn bộ | Tra cứu theo ID hợp lệ, lấy đúng thuộc tính cần thiết |
| Token phiên/Authorization header | Client | Xác thực, ủy quyền | Cần để xử lý yêu cầu | Xác thực tại ranh giới thích hợp; không ghi nguyên token vào log/analytics |

Bảng này dựa trên **giả định của một ứng dụng hỗ trợ thông thường**. Nếu có một quy trình xác minh danh tính đặc biệt, nhóm thiết kế phải xác định mục đích riêng, điều kiện kích hoạt, quyền và thời gian giữ; không dùng ngoại lệ đó để mặc định thu thập giấy tờ từ mọi người.

### 3.2. Câu hỏi kiểm kê cần trả lời

Với mỗi trường được đề xuất, đặt các câu hỏi:

1. Tính năng nào **không thể vận hành đúng** nếu không có trường này?
2. Có thể lấy thông tin từ nguồn nội bộ được phép, thay vì yêu cầu người dùng cung cấp lại không? Việc tra cứu đó có mở ra quyền truy cập mới không?
3. Có thể dùng cờ, trạng thái, mã tham chiếu, khoảng giá trị hoặc dữ liệu tổng hợp thay vì giá trị chi tiết không?
4. Có cần thông tin ngay lúc này hay chỉ khi đi tới một bước cụ thể của nghiệp vụ?
5. Những bên nào sẽ được quyền thấy giá trị gốc, và ai chỉ cần kết quả suy ra?
6. Khi không còn mục đích, có thể xóa ở những nơi nào; có ngoại lệ lưu giữ đã được xác định không?

Nếu chưa trả lời được mục đích và người chịu trách nhiệm, trường mới **không nên được bật mặc định**.

## 4. Các mô hình giảm dữ liệu ngay từ thiết kế

### 4.1. Không yêu cầu trường không cần thiết

Đơn giản nhất là **loại trường khỏi giao diện và hợp đồng API**. Nếu tính năng chỉ cần xác nhận một người đủ tuổi theo yêu cầu nghiệp vụ, cân nhắc dùng bằng chứng `age_requirement_met` từ nguồn xác minh đáng tin (khi thích hợp) thay vì thu thập và lưu ngày sinh đầy đủ. Tuy nhiên, một cờ do client tự gửi không phải bằng chứng; phải xác thực nguồn, thời hạn và ngữ cảnh của kết quả xác minh.

Nếu hệ thống chỉ cần gửi thông báo qua một kênh, đừng mặc định yêu cầu cả email lẫn số điện thoại. Chỉ bật trường phù hợp với lựa chọn người dùng và mục đích đã được giải thích.

### 4.2. Thu thập theo từng bước (progressive collection)

Một hành trình nhiều giai đoạn không nhất thiết thu thập tất cả ngay từ bước đầu:

- Bước xem sản phẩm: không cần thông tin định danh thanh toán.
- Bước đăng ký hẹn: chỉ cần dữ liệu phục vụ đặt hẹn và xác nhận.
- Bước thực hiện giao dịch: yêu cầu thông tin bổ sung cần cho đúng giao dịch.
- Bước xử lý trường hợp đặc biệt: chỉ thu thập bằng chứng bổ sung khi điều kiện nghiệp vụ và thẩm quyền đã được kiểm tra.

Cách này giảm số người và số phiên bị hệ thống thu thập dữ liệu không sử dụng. Cần thiết kế rõ khi người dùng rời bước giữa chừng, các bản nháp, file tạm và trường đã nhập tồn tại bao lâu.

### 4.3. Chỉ nhận trường được cho phép (allowlist)

Client có thể gửi thêm trường ngoài giao diện, ví dụ `isAdmin`, `internalNotes`, `fullProfile` hoặc `debugContext`. Backend phải có hợp đồng rõ về những trường được chấp nhận, kiểu dữ liệu, giới hạn độ dài và nguồn có thẩm quyền.

```json
{
  "category": "billing_question",
  "message": "Tôi cần hỗ trợ về hóa đơn của đơn H-123.",
  "contact": {
    "channel": "email",
    "value": "customer@example.invalid"
  }
}
```

Ví dụ mã giả:

```text
function createTicket(authenticatedUser, incomingRequest):
    allowed = validateStrictSchema(incomingRequest, {
        category: enumKnownCategories,
        message: boundedNonSecretText,
        contact: oneSupportedContactMethod
    })

    if allowed is INVALID:
        return REJECT_WITHOUT_PERSISTING_PAYLOAD

    enforceTicketCreationPolicy(authenticatedUser)
    ticket = {
        id: generateServerSideId(),
        ownerId: authenticatedUser.id,
        category: allowed.category,
        sanitizedMessage: allowed.message,
        contact: allowed.contact
    }
    persistTicket(ticket)
    return ticket.id
```

Đây là **mô hình thiết kế**, không phải thư viện lọc bí mật hoàn chỉnh. Chuỗi văn bản tự do vẫn có thể chứa dữ liệu nhạy cảm do người dùng nhập nhầm; cần hạn chế nội dung, hướng dẫn người dùng, cơ chế che dữ liệu phù hợp và giới hạn quyền truy cập. Một hàm `sanitizedMessage` không đảm bảo phát hiện mọi bí mật.

Với trường ngoài schema, **từ chối rõ ràng** thường giúp phát hiện client gửi quá nhiều hoặc lỗi hợp đồng. Một số giao thức cho phép bỏ qua trường lạ để tương thích phiên bản; nếu chọn cách đó, phải chắc chắn trường lạ không được lưu, chuyển tiếp hoặc ghi log nguyên dạng. Không dùng cơ chế ánh xạ mọi thuộc tính client thành model DB mà không xác minh quyền cập nhật.

### 4.4. Chỉ lưu kết quả suy ra hoặc tổng hợp khi đủ nhu cầu

Ví dụ, hệ thống báo cáo có thể chỉ cần số lượng yêu cầu hỗ trợ theo ngày và nhóm lỗi. Nếu mục tiêu chỉ là xu hướng tổng hợp, không cần chuyển toàn bộ `message` và `contact_value` sang kho phân tích.

Tuy nhiên, **băm (hash), mã hóa hoặc thay mã định danh không tương đương với loại bỏ dữ liệu**. Giá trị băm vẫn có thể suy ra qua từ điển nếu miền dữ liệu nhỏ; dữ liệu đã mã hóa vẫn tồn tại và có thể bị giải mã nếu khóa bị lộ; dữ liệu giả danh có thể liên kết ngược khi có bảng ánh xạ hoặc thông tin phụ. Cần đánh giá khả năng tái định danh, liên kết và nhu cầu truy cập thực tế.

### 4.5. Xử lý tại nguồn thay vì gửi dữ liệu gốc

Nếu một thiết bị có thể tính một tín hiệu cần thiết ngay tại nguồn, có thể chỉ gửi kết quả đã duyệt thay vì toàn bộ dữ liệu cảm biến. Với tệp hoặc hình ảnh, có thể trích xuất thuộc tính cần cho tác vụ và loại bỏ nội dung dư thừa trước khi gửi sang thành phần khác, **khi quá trình trích xuất có thể được tin cậy**.

Xử lý phía client giúp giảm lượng dữ liệu truyền tới server nhưng không phải ranh giới tin cậy cho quyết định cấp quyền: client có thể bị sửa. Nếu kết quả được dùng để ủy quyền, thanh toán hoặc kiểm soát quan trọng, server phải có bằng chứng và cách xác minh phù hợp.

## 5. Ví dụ xuyên suốt: thiết kế chức năng gửi yêu cầu hỗ trợ

Giả sử sản phẩm có chức năng “Báo lỗi đơn hàng”. Thiết kế ban đầu gửi toàn bộ profile, địa chỉ giao hàng, lịch sử các đơn và một đoạn trace ứng dụng mỗi khi người dùng nhấn “Gửi hỗ trợ”.

### 5.1. Thiết kế ban đầu và các rủi ro

```text
POST /support/tickets
  user_profile: full object
  order_history: every order and address
  application_logs: raw trace
  current_order_id: H-123
  problem_description: "Không tải được hóa đơn"
```

Các vấn đề:

- Một yêu cầu hỗ trợ đơn H-123 không cần chứa mọi địa chỉ và đơn hàng trước đây.
- Nếu request lỗi, middleware ghi payload thô có thể làm các thuộc tính nhạy cảm xuất hiện ở log.
- Nếu đẩy nguyên sự kiện vào message broker và hệ thống quản lý ticket bên ngoài, dữ liệu không cần thiết sẽ có thêm bản sao.
- Nếu account support có quyền xem toàn bộ payload, phạm vi dữ liệu bị lộ khi account bị chiếm quyền tăng đáng kể.
- Đường phân tích lỗi có thể vô tình gửi token, cookie hoặc thông tin cá nhân tới nhà cung cấp telemetry.

### 5.2. Thiết kế được giới hạn mục đích

```mermaid
flowchart TD
    U["Người dùng chọn đơn và mô tả lỗi"] --> API["Support API"]
    API --> AUTH{"Xác thực và kiểm tra quyền với đơn?"}
    AUTH -->|Không / không xác định| DENY["Từ chối, không tạo ticket"]
    AUTH -->|Có| V["Kiểm tra schema: order ID, loại vấn đề, mô tả giới hạn"]
    V -->|Dữ liệu sai hoặc dư thừa| REJECT["Từ chối và trả lỗi hợp đồng"]
    V -->|Hợp lệ| MIN["Tạo ticket với ID server, order ID và thuộc tính cần dùng"]
    MIN --> STORE[("Kho ticket hạn quyền")]
    MIN --> EVT["Sự kiện tối thiểu cho hàng đợi"]
    EVT --> VENDOR["Dịch vụ support được phép"]
    MIN --> LOG["Log chỉ gồm correlation ID, trạng thái và mã lỗi"]
```

Hợp đồng API được thiết kế lại:

```json
{
  "order_id": "H-123",
  "issue_type": "invoice_download",
  "description": "Không tải được hóa đơn của đơn này."
}
```

Server xác thực người gọi, kiểm tra họ có quyền với `order_id`, tự lấy dữ liệu tối thiểu cần thiết từ hệ thống đơn hàng đã được phân quyền và tạo `ticket_id`. Nếu hệ thống support chỉ cần email thông báo, có thể dùng kênh liên hệ đã được người dùng xác nhận trong hồ sơ, sau khi kiểm tra mục đích sử dụng và quyền truy cập. **Không phải vì đã có dữ liệu trong DB mà mọi service đều được phép dùng lại dữ liệu đó.**

### 5.3. Ranh giới và chính sách truyền dữ liệu

| Ranh giới | Dữ liệu tối thiểu có thể cần | Không nên gửi mặc định | Kiểm soát bổ sung |
|---|---|---|---|
| Trình duyệt → Support API | `order_id`, loại vấn đề, mô tả có giới hạn | Toàn bộ user profile, cookie phiên trong body, lịch sử đơn hàng | Xác thực và ủy quyền theo đơn, schema strict, giới hạn dung lượng |
| Support API → DB ticket | `ticket_id`, người sở hữu, mã đơn, nội dung đã duyệt | Bản sao mọi thuộc tính khách hàng | DB role ít quyền, phân quyền theo ticket, thời hạn lưu |
| Support API → message broker | ID ticket, trạng thái, loại công việc | Raw request, access token, nội dung tệp đính kèm nếu không cần | Schema sự kiện, ACL topic, thời hạn giữ, kiểm tra dead-letter queue |
| Broker → nền tảng hỗ trợ | Những trường cần để xử lý ticket theo hợp đồng | Dữ liệu thanh toán, địa chỉ của đơn khác, trace thô | Credential riêng, bảo vệ đường truyền, kiểm tra phạm vi chia sẻ |
| API → logging/trace | Mã tương quan, mã lỗi, thời gian, ID đã được xử lý phù hợp | Header Authorization, cookie, toàn bộ body và kết quả truy vấn | Cấu hình log có cấu trúc, lọc ở nguồn và kiểm thử lỗi |
| Hệ thống chính → analytics | Số lượng theo loại vấn đề và kỳ thời gian | Mô tả tự do, email, toàn bộ nội dung ticket | Tổng hợp và giới hạn chi tiết nhóm khi cần |

**Lưu ý về correlation ID:** Mã tương quan sinh ra để theo dõi yêu cầu vẫn có thể trở thành dữ liệu liên kết nếu dùng để nối ngược hoạt động của một người ở nhiều nguồn. Cần xác định phạm vi, thời gian giữ và ai có quyền tra cứu; không mặc định mọi ID đều vô hại.

## 6. Những đường thu thập “ẩn” thường bị bỏ sót

Không thể giảm attack surface nếu chỉ giảm trường trên màn hình nhập liệu nhưng giữ mọi bản sao kỹ thuật.

### 6.1. Logging, tracing và crash reporting

Các chế độ `debug`, log HTTP body, thông báo exception hoặc stack trace có thể chụp header, token, payload, truy vấn DB hoặc chuỗi kết nối. Thiết kế nên:

- Dùng **allowlist trường log** thay vì ghi nguyên request/response rồi trông chờ lọc ở bước sau.
- Tách sự kiện phục vụ kiểm toán bảo mật với log chẩn đoán thông thường, mỗi loại có phạm vi dữ liệu và thời gian giữ phù hợp.
- Không ghi credential, mật khẩu, token, secret, cookie phiên hay nội dung tệp nhạy cảm.
- Xử lý trường thông điệp lỗi và metadata do đối tác trả về như dữ liệu không tin cậy.
- Khi log formatter hoặc công cụ che bí mật lỗi, có chính sách không ghi payload nhạy cảm thay vì chuyển sang chế độ ghi thô.

Ví dụ một sự kiện có mục đích:

```json
{
  "event": "support_ticket_created",
  "request_id": "req-8c71",
  "ticket_id": "t-219",
  "result": "accepted",
  "duration_ms": 46
}
```

Các giá trị chỉ để minh họa. Không cần nhúng toàn bộ `description`, `contact` hay `authorization_header` vào mỗi sự kiện thành công.

### 6.2. Hàng đợi và dead-letter queue

Một message không chỉ tồn tại lúc tiêu thụ. Nó có thể được lưu trong broker, retry queue, dead-letter queue, bản sao để phát lại và công cụ debug. Nếu gửi toàn bộ payload khách hàng “cho tiện”, số bản sao khó kiểm soát sẽ tăng.

Một phương án thường phù hợp là gửi `ticket_id` và loại tác vụ, để worker có quyền thích hợp đọc đúng dữ liệu khi cần. Cách này có đánh đổi: worker phụ thuộc vào sự tồn tại và quyền truy cập của nguồn dữ liệu; trạng thái khi bản ghi đã bị xóa hoặc quyền bị thu hồi phải được thiết kế. Không dùng ID tham chiếu mà quên kiểm tra quyền của worker.

### 6.3. SDK, analytics, monitoring và dịch vụ bên thứ ba

SDK có thể tự thu thập sự kiện click, thông tin thiết bị, vị trí, IP, payload lỗi hoặc định danh người dùng. Cần rà soát **cấu hình thực tế**, loại dữ liệu gửi, mục đích, đích nhận, quyền truy cập và vòng đời. Không đưa mặc định toàn bộ sự kiện ứng dụng hoặc mô tả lỗi tự do vào một hệ thống phân tích bên ngoài.

Nếu sử dụng hệ thống tìm kiếm, chatbot hoặc mô hình xử lý nội dung, phải quyết định dữ liệu tối thiểu nào được gửi vào prompt, kết quả và log của tích hợp; loại bỏ bí mật và dữ liệu ngoài phạm vi công việc. Việc một nhà cung cấp có tính năng bảo mật không tự biện minh cho việc chia sẻ quá nhiều dữ liệu.

### 6.4. Metadata vẫn có thể tiết lộ thông tin

Tên file, địa chỉ IP, vị trí, thời điểm, URL, user agent, mã khách hàng và mẫu hành vi có thể cho biết nhiều thông tin khi kết hợp. Một `hashed_email` vẫn có thể dùng liên kết người dùng giữa các tập dữ liệu. Vì vậy, phân loại dữ liệu cần xét **khả năng liên kết và suy luận**, không chỉ các trường hiển thị tên hoặc số điện thoại.

## 7. Giữ dữ liệu đúng thời hạn và giảm bản sao tồn dư

Ngay cả những dữ liệu thực sự cần thu thập cũng không nên tồn tại vô hạn. Tại giai đoạn thiết kế, xác định vòng đời từ thu thập đến xóa hoặc tổng hợp:

```mermaid
stateDiagram-v2
    [*] --> COLLECTED: Nhận trường được phép
    COLLECTED --> ACTIVE: Phục vụ mục đích được duyệt
    ACTIVE --> MINIMIZED: Loại dữ liệu chi tiết không còn cần
    ACTIVE --> RETENTION_HOLD: Có nghĩa vụ giữ đã xác định
    RETENTION_HOLD --> MINIMIZED: Hết điều kiện giữ
    MINIMIZED --> DELETION_SCHEDULED: Hết thời hạn sử dụng
    DELETION_SCHEDULED --> DELETED: Xóa ở các kho thuộc phạm vi
    DELETED --> [*]
```

Đối với mỗi nhóm dữ liệu, mô tả:

- **Thời hạn:** Bắt đầu tính từ sự kiện nào (kết thúc ticket, hoàn tất giao dịch, hủy tài khoản)? Có ngoại lệ lưu giữ hợp lệ nào?
- **Nơi tồn tại:** DB chính, cache, log, broker, snapshot, backup, hệ thống phân tích và nhà cung cấp.
- **Cơ chế xóa:** Xóa trực tiếp, hết TTL, xử lý theo lô, xóa/ẩn liên kết hoặc áp dụng quy trình theo chính sách.
- **Đối soát:** Làm sao phát hiện dữ liệu vẫn nằm trong kho phụ hoặc hàng đợi?
- **Phục hồi:** Nếu khôi phục từ bản backup cũ, cách áp dụng lại trạng thái xóa/thu hồi để không vô tình tái xuất hiện dữ liệu?

Không phải mọi bản sao đều có thể xóa tức thì, nhất là backup có vòng đời riêng và dữ liệu đang chịu yêu cầu lưu giữ. Phải ghi rõ giới hạn kỹ thuật và chính sách, kiểm soát khả năng truy cập trong thời gian chờ, rồi kiểm chứng hết hạn. Cần tránh khẳng định “xóa khỏi UI” đồng nghĩa xóa khỏi toàn bộ hệ thống.

**Thu thập ít, giữ đúng thời hạn và giới hạn truy cập** là ba biện pháp bổ sung. Mã hóa dữ liệu vẫn quan trọng, nhưng mã hóa không làm biến mất bản sao hoặc loại bỏ hậu quả nếu khóa và quyền giải mã bị lộ.

## 8. Rủi ro của việc giảm dữ liệu một cách máy móc

Minimization là quyết định dựa trên mục đích và rủi ro; giảm sai trường có thể tạo lỗi mới:

| Quyết định thiếu cân nhắc | Tác động bất lợi | Cách đánh giá |
|---|---|---|
| Xóa mọi log xác thực để “không thu thập IP” | Khó phát hiện đăng nhập bất thường và điều tra sự cố | Xác định sự kiện cần thiết, độ chi tiết, quyền truy cập và thời hạn giữ tối thiểu phù hợp |
| Chỉ giữ cờ `verified=true` do client gửi | Có thể giả mạo điều kiện cấp quyền | Kết quả phải có nguồn tin cậy, phạm vi, thời hạn và khả năng xác minh |
| Không lưu mã đối soát thanh toán | Không biết giao dịch đã hoàn tất hay bị thu hai lần | Giữ mã tham chiếu và trạng thái tối thiểu cần cho toàn vẹn nghiệp vụ |
| Chỉ thu thập dữ liệu tổng hợp nhưng nhóm quá nhỏ | Có thể suy đoán hành vi từng người | Đánh giá quy mô nhóm, liên kết, rủi ro suy luận và cách công bố |
| Xóa dữ liệu ngay khi người dùng đóng biểu mẫu | Làm mất bằng chứng nghiệp vụ đã được chấp nhận hoặc quá trình còn dang dở | Xác định thời điểm kết thúc mục đích và thời gian giữ hợp lý |
| Lưu mọi tệp gốc vì “có thể cần phân tích sau” | Tăng diện tích dữ liệu bị lộ | Chỉ lưu khi có mục đích cụ thể; cân nhắc trích xuất/giữ dữ liệu tối thiểu |

Ví dụ, phân tích gian lận có thể cần lưu tín hiệu bảo mật trong khoảng thời gian hợp lý. Câu hỏi không phải “xóa tất cả tín hiệu” mà là **tín hiệu nào thật sự hỗ trợ phát hiện, giữ trong bao lâu, ai có quyền và có cách ít xâm lấn hơn không**.

Nếu hoạt động chịu ràng buộc pháp lý hoặc chính sách nội bộ về lưu giữ, cần đưa các điều kiện đó vào yêu cầu thiết kế. Bài học này không đưa ra thời hạn chung bắt buộc cho mọi ngành và quốc gia.

## 9. Đánh giá giảm bề mặt tấn công bằng số đo

Giá trị của minimization cần được đánh giá bằng **loại dữ liệu và số ranh giới**, không chỉ tổng dung lượng. Một trường định danh nhạy cảm chỉ vài byte vẫn có thể nguy hiểm hơn một file công khai lớn.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| Số trường thu thập cho một tính năng | Đánh giá mức giảm dữ liệu đầu vào | Không phải trường nào cũng có mức rủi ro như nhau |
| Số loại dữ liệu nhạy cảm cần xử lý | Giảm trách nhiệm bảo vệ, kiểm toán và truy cập | Cần phân loại đúng metadata và dữ liệu suy ra |
| Số kho/bên thứ ba nhận dữ liệu | Đo sự phân tán của dữ liệu | Một kho duy nhất vẫn có thể có quyền quá rộng |
| Số bản sao nguyên payload | Phát hiện tồn dư trong log, queue, backup, export | Không bao quát bản sao bị bỏ sót ngoài tầm quan sát |
| Dung lượng truyền và lưu trung bình | Đánh giá chi phí kỹ thuật | Ít byte không tự tương đương an toàn hơn |
| Thời gian giữ theo mục đích | Giảm cửa sổ phơi nhiễm dữ liệu | Phải có ngoại lệ và chứng minh xóa/thu hồi phù hợp |
| Số quyền đọc/ghi liên quan đến dữ liệu | Gắn minimization với least privilege | Cần đo quyền hiệu lực và đường truy cập thực tế |
| Tỷ lệ request bị từ chối vì trường dư thừa | Phát hiện client/API chưa thống nhất hợp đồng | Đọc cả nguyên nhân nghiệp vụ hợp lệ, tránh khiến client cũ hỏng vô cớ |

### Ví dụ định lượng minh họa

Giả sử mỗi yêu cầu hỗ trợ ban đầu gửi **120 KiB** gồm profile, lịch sử đơn và log. Thiết kế mới gửi **2 KiB** cần thiết. Với **10.000 yêu cầu/ngày**, chỉ xét payload của đường API đó:

- Dữ liệu đầu vào trước: khoảng **1.171,9 MiB/ngày**.
- Dữ liệu đầu vào sau: khoảng **19,5 MiB/ngày**.
- Lượng byte giảm trên đường truyền này: khoảng **98,3%**.

Các số trên chỉ là **giả định để minh họa phép tính**, không phản ánh benchmark hay mức giảm rủi ro bảo mật tương ứng. Cần đo thực tế, bao gồm trường nào bị loại, dữ liệu nào vẫn đi tới các hệ thống phụ và dữ liệu đó có còn phục vụ nghiệp vụ hợp lệ không.

Đôi khi một thay đổi chỉ giảm rất ít byte nhưng loại bỏ hoàn toàn việc chuyển **số giấy tờ** sang hệ thống analytics; đây có thể là cải thiện bảo mật đáng kể hơn việc nén thêm hàng trăm KiB nội dung không nhạy cảm.

## 10. Đánh giá kiến trúc: chọn phương án trước khi triển khai

Quy trình review có thể thực hiện theo sáu bước:

1. **Định nghĩa chức năng:** Nghiệp vụ cần đạt kết quả gì? Ai là chủ thể và ai có quyền quyết định?
2. **Kiểm kê dữ liệu/đường đi:** Ghi trường thu thập, nguồn, nơi nhận, mục đích, mức nhạy cảm, retention và các bản sao phát sinh.
3. **Loại dữ liệu không cần:** Bỏ trường thừa, thay bằng giá trị ít chi tiết hơn hoặc chỉ hỏi khi thực sự cần.
4. **Thiết kế ranh giới:** Allowlist, xác thực, phân quyền, quy tắc chuyển tiếp tới worker/đối tác và trạng thái lỗi an toàn.
5. **Xem xét đánh đổi:** Khả năng phục vụ nghiệp vụ, hỗ trợ khách hàng, điều tra bảo mật, hiệu năng, phụ thuộc và khả năng phục hồi.
6. **Định nghĩa bằng chứng:** Kiểm thử hành vi hợp lệ, từ chối payload dư thừa, kiểm tra log, hàng đợi, backup, TTL và quyền truy cập.

### Mẫu ADR cho quyết định giảm thu thập

| Mục | Nội dung minh họa |
|---|---|
| **Bối cảnh** | API tạo ticket gửi profile và lịch sử đơn hàng đầy đủ sang support SaaS |
| **Tài sản** | Địa chỉ liên hệ, lịch sử mua hàng, mô tả vấn đề, thông tin truy cập |
| **Rủi ro** | Tăng dữ liệu trong log, queue, đối tác và phạm vi bị lộ nếu credential bị xâm nhập |
| **Phương án A** | Tiếp tục chuyển cả profile để bên support tự lọc |
| **Phương án B** | Chỉ thu thập order ID, loại lỗi, mô tả giới hạn; server lấy trường cần thiết theo quyền; gửi sự kiện tối thiểu |
| **Quyết định** | Chọn B cho luồng hỗ trợ thông thường |
| **Giới hạn** | Trường hợp hỗ trợ đặc biệt phải có điều kiện thu thập bổ sung riêng, có kiểm soát |
| **Đánh đổi** | Service support có thể cần truy vấn thêm theo yêu cầu được phép; phải quản lý thay đổi hợp đồng API |
| **Bất biến** | Dữ liệu ngoài schema không được lưu hoặc chuyển tiếp; quyền truy cập theo đúng đơn hàng vẫn được kiểm tra |
| **Bằng chứng** | Kiểm thử payload thừa, quyền chéo tài khoản, log khi lỗi, event gửi đối tác và thời hạn xóa |
| **Rủi ro còn lại** | Mô tả tự do có thể chứa thông tin nhạy cảm; cần giới hạn nội dung và hỗ trợ xử lý |

Đầu ra của bài học là **quyết định và yêu cầu kiến trúc**, không phải cam kết rằng chỉ cần giảm field là đủ an toàn. Trong triển khai, cần xác minh hợp đồng API, truy vấn dữ liệu, cấu hình SDK, pipeline log và các kho theo đúng quyết định.

## 11. Những sai lầm thường gặp

| Nhận định | Vì sao chưa đúng? | Câu hỏi nên đặt |
|---|---|---|
| “Đã mã hóa nên cứ thu thập mọi thứ.” | Dữ liệu vẫn có thể bị dùng sai, lộ qua quyền giải mã hoặc có mặt trong bản sao khác | Trường nào thực sự cần tồn tại? |
| “Xóa khỏi bảng chính là xóa xong.” | Log, cache, broker, snapshot và đối tác có thể còn bản sao | Đã lập bản đồ vòng đời và đối soát xóa chưa? |
| “Không hiển thị trên UI thì backend không thu thập.” | API/SDK vẫn có thể gửi trường ẩn hoặc middleware ghi payload | Hợp đồng đầu vào và sự kiện ra ngoài đã được kiểm chứng chưa? |
| “Hash email là hoàn toàn ẩn danh.” | Hash và metadata vẫn có thể bị dò, liên kết và tái định danh | Có thể không thu thập hoặc dùng một tín hiệu ít liên kết hơn không? |
| “Cứ lưu dữ liệu thô để dễ debug.” | Log và công cụ debug có thể trở thành kho nhạy cảm khó kiểm soát | Có thể log mã lỗi, ID tương quan và trường allowlist thay thế không? |
| “Dữ liệu đã có trong hệ thống nên service nào cũng dùng được.” | Vi phạm ranh giới mục đích và mở rộng quyền truy cập | Ai có thẩm quyền, mục đích và tập dữ liệu nào được phép? |
| “Giảm dữ liệu là bỏ hết log an ninh.” | Có thể làm mất khả năng phát hiện và đối soát | Sự kiện bảo mật tối thiểu cần thiết là gì, giữ bao lâu và ai đọc được? |

Một phương án phù hợp thường là **thu thập vừa đủ để chức năng và kiểm soát bảo mật hoạt động**, đồng thời giới hạn nơi dữ liệu được chia sẻ và thời gian tồn tại. Phần dữ liệu còn lại phải có chủ sở hữu, mục đích và lý do rõ ràng.

## 12. Bài tập tình huống: giảm dữ liệu cho API và telemetry

Một ứng dụng thương mại điện tử chuẩn bị mở tính năng “Phản ánh vấn đề giao hàng”. Đội triển khai đề xuất gửi từ ứng dụng di động tới API:

```json
{
  "user_profile": "full_profile_object",
  "all_orders": "entire_order_history",
  "gps_history": "last_30_days",
  "session_token": "raw_session_token",
  "order_id": "H-123",
  "issue_type": "delivery_delay",
  "note": "Đơn hàng đến muộn"
}
```

API sẽ chuyển nguyên payload sang SaaS quản lý yêu cầu và đồng thời ghi toàn bộ body khi có lỗi `500`. Nhóm vận hành nói cần mọi dữ liệu để “phân tích về sau”.

**Yêu cầu thực hành:**

1. Phân loại từng trường theo mục đích của yêu cầu phản ánh giao hàng. Trường nào loại ngay, trường nào cần xác thực quyền hoặc có thể lấy theo tham chiếu?
2. Viết lại hợp đồng API chỉ chứa dữ liệu tối thiểu. Nếu cần liên hệ với người mua, nên hỏi/lấy thông tin theo điều kiện nào?
3. Chỉ ra ít nhất bốn ranh giới mà dữ liệu có thể bị sao chép hoặc gửi đi ngoài dự định.
4. Thiết kế log khi `500` sao cho đủ chẩn đoán mà không lưu session token, GPS history hay raw body.
5. Nếu support SaaS không phản hồi, hệ thống nên giữ trạng thái gì? Có nên gửi toàn bộ payload qua email “dự phòng” không?
6. Đề xuất năm bằng chứng kiểm thử chứng minh thiết kế mới vừa hoàn thành nghiệp vụ vừa giảm attack surface.

**Định hướng lời giải:**

- Các trường **cần xem xét giữ** là `order_id`, `issue_type` và `note` có giới hạn; server xác thực user và kiểm tra quyền trên đơn `H-123`.
- `user_profile`, `all_orders`, `gps_history` và token thô trong body **không có lý do mặc định** để gửi cho luồng này. Nếu nghiệp vụ cần một thông tin giao hàng cụ thể, truy xuất đúng bản ghi và trường liên quan qua nguồn đã được phân quyền.
- Không log raw request hay truyền toàn bộ đối tượng cho support SaaS; sự kiện có thể gồm mã ticket, loại vấn đề, trạng thái xử lý và các trường cần thiết theo hợp đồng đã duyệt.
- Khi SaaS lỗi, ticket có thể ở trạng thái `PENDING_DELIVERY` trong kho an toàn và worker retry có giới hạn. Không tự chuyển dữ liệu nhạy cảm sang email/công cụ không được phê duyệt như một fallback.
- Kiểm thử: API từ chối trường không hỗ trợ; user A không tạo ticket trên đơn B; log lỗi không chứa token/địa chỉ/GPS; queue và payload tới SaaS chỉ gồm trường được duyệt; dữ liệu được xóa/giới hạn lưu theo chính sách sau khi kết thúc mục đích.

## 13. Checklist thiết kế giảm dữ liệu được thu thập

- [ ] Đã ghi rõ mục đích nghiệp vụ, tài sản, người dùng và ranh giới tin cậy của luồng thu thập?
- [ ] Mỗi trường có lý do cần thiết và người chịu trách nhiệm phê duyệt?
- [ ] Trường không cần đã bị loại khỏi biểu mẫu, hợp đồng API, SDK và luồng lưu trữ?
- [ ] Dữ liệu tùy chọn chỉ được thu thập khi bước nghiệp vụ liên quan thật sự cần?
- [ ] API dùng schema/allowlist rõ, có giới hạn dung lượng và không lưu/chuyển tiếp trường thừa?
- [ ] Dữ liệu suy ra, tổng hợp, ID tham chiếu hoặc xử lý tại nguồn đã được cân nhắc thay cho dữ liệu gốc?
- [ ] Trường do client hoặc đối tác gửi được xem là không đáng tin; kết quả dùng cấp quyền được xác minh đúng nguồn?
- [ ] Log, trace, crash report, queue, DLQ, analytics và SDK không tự thu thập payload nhạy cảm ngoài mục đích?
- [ ] Dữ liệu gửi đối tác được giới hạn theo hợp đồng, danh tính, quyền và phạm vi tối thiểu?
- [ ] Đã lập bản đồ thời hạn lưu và đường xóa ở DB, cache, snapshot, backup, log, hàng đợi và nhà cung cấp?
- [ ] Có kế hoạch xử lý khi thành phần lọc/log/đối tác lỗi, không tự chuyển sang ghi thô hoặc phát tán dữ liệu?
- [ ] Vẫn giữ được kiểm toán, bằng chứng bảo mật và dữ liệu cần thiết cho tính đúng đắn của nghiệp vụ?
- [ ] Đã đo mức giảm **loại dữ liệu nhạy cảm, số điểm tiếp nhận, số bản sao và thời gian giữ**, bên cạnh byte dữ liệu?
- [ ] Đã thử hành vi nghiệp vụ hợp lệ, yêu cầu sai/ngoài schema, truy cập chéo đối tượng, lỗi dependency và đường fallback?
- [ ] Đánh đổi và rủi ro còn lại đã được ghi trong quyết định kiến trúc để kiểm chứng trước triển khai?

**Điểm cần nhớ:** Giảm attack surface bắt đầu từ một câu hỏi thiết kế cụ thể: **“Hệ thống có thật sự cần thu thập dữ liệu này để thực hiện mục đích đã định không?”**. Loại bỏ dữ liệu thừa từ đầu vào, giới hạn trường qua từng ranh giới, giảm bản sao, kiểm soát thời gian lưu và giữ các bằng chứng bảo mật cần thiết sẽ làm giảm phạm vi chịu ảnh hưởng khi hệ thống gặp lỗi hoặc bị xâm nhập. Đây là cách vận dụng secure design cùng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và fail secure ngay từ bản kiến trúc.
