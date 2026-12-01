# Relevant data – Dữ liệu phù hợp với mục đích xử lý

**Relevant data (dữ liệu có liên quan, phù hợp với mục đích)** là dữ liệu có mối liên hệ rõ ràng và có thể giải thích được với **một mục đích xử lý cụ thể**. Khi quyết định thu thập, đọc, lưu giữ hay chia sẻ một trường dữ liệu, tổ chức cần trả lời: *Trường này hỗ trợ bước nghiệp vụ nào? Nếu không dùng trường này thì mục đích đã nêu có còn đạt được một cách hợp lý không?*

Ví dụ: để gửi thông báo cập nhật trạng thái giao hàng, hệ thống có thể cần mã đơn và một kênh liên hệ được khách hàng chọn. Ngày sinh, ảnh giấy tờ tùy thân hoặc toàn bộ lịch sử mua hàng thường không liên quan trực tiếp đến hành động gửi thông báo này. Những thông tin đó có thể hữu ích cho **mục đích khác**, nhưng điều đó không tự động cho phép sử dụng chúng trong luồng hiện tại.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nhận diện *relevant data* là nền tảng của **data minimization (tối thiểu hóa dữ liệu)**. Dữ liệu được kiểm kê, phân loại nhạy cảm, gắn mục đích sử dụng và xác định phạm vi chia sẻ để chỉ thu thập, xử lý và lưu giữ phần thực sự cần thiết. Quyết định này còn ảnh hưởng đến masking, thời hạn lưu giữ (retention), xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. “Relevant” nghĩa là gì và không nghĩa là gì?

Một trường được coi là phù hợp khi có **lý do nghiệp vụ hoặc nghĩa vụ áp dụng cụ thể**, có cơ sở để chứng minh rằng việc sử dụng trường đó hỗ trợ trực tiếp mục đích đã khai báo, và cách sử dụng tương xứng với nhu cầu.

| Khái niệm dễ nhầm | Ý nghĩa | Vì sao khác relevant data? |
| --- | --- | --- |
| **Available data** – dữ liệu sẵn có | Hệ thống đã lưu trường đó. | Có sẵn không đồng nghĩa được phép lấy lại cho mọi tính năng. |
| **Useful data** – dữ liệu có vẻ hữu ích | Có thể đem lại lợi ích trong một số phân tích. | “Biết đâu sau này cần” chưa phải một mục đích cụ thể. |
| **Accurate data** – dữ liệu chính xác | Phản ánh đúng sự việc. | Ngày sinh chính xác vẫn có thể không liên quan đến việc gửi email báo trạng thái đơn. |
| **Sensitive data** – dữ liệu nhạy cảm | Nếu lộ hoặc bị dùng sai có thể gây tác động lớn. | Mức nhạy cảm và sự phù hợp là hai chiều độc lập; dữ liệu ít nhạy cảm vẫn có thể thừa. |
| **Required field** – trường bắt buộc | Phần mềm yêu cầu người dùng nhập. | Đánh dấu bắt buộc trong code không chứng minh nhu cầu nghiệp vụ. |
| **Authorized access** – đã có quyền đọc | Chủ thể được cấp quyền kỹ thuật. | Quyền đọc rộng không chứng minh mọi lần đọc đều phù hợp với mục đích hiện tại. |

Tính phù hợp là **phụ thuộc ngữ cảnh**. Cùng một địa chỉ giao hàng có thể phù hợp với tác vụ giao lại hàng, không phù hợp với báo cáo số lượng đơn theo tháng, và có thể chỉ cần hiển thị dưới dạng che bớt cho nhân viên theo dõi trạng thái.

Mức phân loại dữ liệu trả lời *“nếu sử dụng sai hoặc bị lộ, tác động đến đâu?”*; đánh giá relevant data trả lời *“có cần trường này cho mục đích đang xét không?”*. Hai câu hỏi nên được trả lời cùng nhau.

## 2. Vai trò của relevant data trong tối thiểu hóa

Một nguyên tắc thường được dùng trong thiết kế bảo vệ dữ liệu là: dữ liệu được xử lý phải **đủ để hoàn thành mục đích, phù hợp với mục đích và giới hạn ở mức cần thiết**. Ba thuộc tính liên quan nhưng không thay thế nhau:

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ với xử lý yêu cầu giao hàng |
| --- | --- | --- |
| **Adequate – Đủ** | Dữ liệu có giúp xử lý đúng và đầy đủ không? | Có mã đơn để tìm đúng giao dịch và loại vấn đề để phân luồng. |
| **Relevant – Phù hợp** | Mỗi trường có đóng góp thực tế cho mục đích này không? | Mã đơn liên quan; ngày sinh thường không liên quan. |
| **Limited to what is necessary – Giới hạn ở mức cần thiết** | Có thể đạt mục tiêu với ít trường hơn, độ chi tiết thấp hơn, ít người xem hơn hoặc thời gian ngắn hơn không? | Chỉ lấy trạng thái giao hàng thay vì tải toàn bộ hồ sơ khách hàng. |

Chỉ giảm **số lượng trường** chưa chắc đạt tối thiểu hóa. Một trường văn bản tự do chứa nhiều thông tin riêng tư có thể gây rủi ro lớn hơn nhiều trường số liệu tổng hợp. Ngược lại, loại bỏ trường nhận diện giao dịch cần thiết có thể làm xử lý nhầm đơn.

Đánh giá đúng phải cân bằng hai yêu cầu: **đủ dữ liệu để thực hiện mục đích đã xác định** và **không thu thập hoặc xử lý thêm dữ liệu không có lý do chính đáng**.

## 3. Mục đích sử dụng là điểm xuất phát

Không thể xác định dữ liệu nào phù hợp nếu mục đích được mô tả quá mơ hồ, chẳng hạn “để cải thiện dịch vụ” hoặc “phục vụ vận hành”. Mục đích cần đủ cụ thể để ánh xạ tới một hành động và tập trường dữ liệu.

| Mô tả mơ hồ | Mô tả đủ cụ thể để đánh giá |
| --- | --- |
| Xử lý đơn hàng | Xác định đơn hàng khách hàng đang khiếu nại và gửi trạng thái giao lại. |
| Hỗ trợ khách hàng | Chuyển ticket lỗi giao hàng cho đúng nhóm và phản hồi qua kênh đã đăng ký. |
| Phân tích kinh doanh | Tính số đơn bị giao trễ theo tuần và khu vực ở cấp tổng hợp. |
| Bảo đảm an toàn | Phát hiện số lần đăng nhập thất bại bất thường theo tài khoản trong khoảng thời gian đã xác định. |

Từ mục đích cụ thể, nhóm thiết kế mới xác định được trường đầu vào, độ chi tiết, người nhận và thời hạn cần thiết. Trong bối cảnh pháp luật hoặc hợp đồng yêu cầu lưu một số dữ liệu, cần ghi nhận **nghĩa vụ cụ thể** và phạm vi lưu giữ đó; không mở rộng thành lý do chung để giữ mọi trường.

Một mục đích mới, ví dụ tái sử dụng dữ liệu hỗ trợ khách hàng để xây dựng mô hình dự đoán hành vi, đòi hỏi **đánh giá mới** về tính phù hợp, căn cứ xử lý, quyền truy cập và khả năng dùng bản tổng hợp/ẩn danh. Dữ liệu từng được thu thập hợp lý cho mục đích A không tự động phù hợp với mục đích B.

### Câu hỏi dành cho từng trường

1. **Vì sao cần?** Trường này phục vụ quyết định hoặc thao tác nào?
2. **Cần ở bước nào?** Khi đăng ký, khi xác minh, khi giao hàng hay chỉ trong một tình huống ngoại lệ?
3. **Ai cần?** Người dùng, chức năng, vai trò hoặc dịch vụ nào cần đọc?
4. **Cần chi tiết đến đâu?** Đầy đủ, che một phần, chỉ một thuộc tính hay giá trị tổng hợp?
5. **Có cách ít xâm lấn hơn không?** Có thể dùng mã tham chiếu, kiểm tra đúng/sai hoặc dùng dữ liệu đã có?
6. **Bao lâu thì hết cần?** Khi giao dịch kết thúc, hết thời gian xử lý khiếu nại hay theo một nghĩa vụ riêng?
7. **Bằng chứng quyết định là gì?** Chủ sở hữu dữ liệu nào duyệt và phiên bản chính sách nào áp dụng?

Nếu không trả lời được câu hỏi số 1, nên coi trường đó là **ứng viên cần loại bỏ hoặc xem xét lại**, thay vì giữ mặc định.

## 4. Tình huống: biểu mẫu hỗ trợ giao hàng

Giả sử một nền tảng bán hàng có tính năng **báo lỗi giao hàng**. Mục đích của luồng này là xác định đúng đơn, phân loại lỗi và phản hồi kết quả cho người gửi yêu cầu.

| Trường đề xuất | Có phù hợp? | Quyết định thiết kế minh họa |
| --- | --- | --- |
| Mã đơn hàng | **Có** | Tìm đúng đơn; xác minh đơn thuộc tài khoản đang đăng nhập trước khi trả dữ liệu. |
| Loại vấn đề (giao trễ, sai địa chỉ, thất lạc) | **Có** | Danh sách lựa chọn giúp phân luồng, giảm nhu cầu nhập văn bản tự do. |
| Kênh liên hệ đã đăng ký | **Có điều kiện** | Ưu tiên lựa chọn hiện có; chỉ yêu cầu thêm kênh khi cần. |
| Email liên hệ bổ sung | **Có điều kiện** | Chỉ yêu cầu nếu không thể phản hồi qua kênh sẵn có hoặc người dùng chọn kênh khác. |
| Địa chỉ giao hàng đầy đủ | **Có điều kiện** | Chỉ truy cập khi cần xác minh hoặc giao lại; không trả mặc định trong mọi API. |
| Ngày sinh | **Thường không** | Không có vai trò rõ ràng khi xử lý sự cố giao hàng thông thường. |
| Ảnh giấy tờ định danh | **Thường không** | Không thu thập mặc định; luồng xác minh đặc biệt cần căn cứ và kiểm soát riêng. |
| Toàn bộ lịch sử mua sắm | **Không** | Mã đơn đang có vấn đề thường đủ; lịch sử toàn bộ tạo phạm vi truy cập quá rộng. |
| Nội dung mô tả tự do | **Có điều kiện** | Giới hạn độ dài, hướng dẫn không gửi bí mật; quản lý nội dung nhạy cảm phát sinh. |

“Có điều kiện” phản ánh rằng **một trường có thể chỉ cần ở một nhánh nghiệp vụ cụ thể**. Hệ thống nên yêu cầu hoặc truy xuất trường đó khi nhánh được kích hoạt, thay vì thu thập tất cả ngay từ đầu.

### Hai cách thiết kế cùng một API

**Thu thập quá rộng:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "fullName": "Nguyen Van A",
  "dateOfBirth": "1995-01-01",
  "citizenIdImage": "<tep-dinh-danh>",
  "fullPurchaseHistory": ["..."],
  "description": "Đơn hàng chưa được giao"
}
~~~

Đối với việc báo giao trễ, ngày sinh, ảnh giấy tờ và toàn bộ lịch sử mua hàng không có sự cần thiết được chứng minh. Việc API nhận chúng còn khiến dữ liệu thừa đi qua validation, telemetry, queue, lưu trữ và có nguy cơ xuất hiện trong log hoặc dữ liệu kiểm thử.

**Thu thập đúng phần cần cho nhánh thông thường:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY"
}
~~~

Trong thiết kế thứ hai, hệ thống dùng phiên đăng nhập và mã đơn để xác minh quyền gửi yêu cầu, rồi lấy thông tin trạng thái cần thiết từ dịch vụ đơn hàng. Nếu khách hàng cần giao lại, một bước sau mới kiểm tra có cần xác nhận địa chỉ hay không.

Đây là minh họa thiết kế, không phải danh sách trường bắt buộc cho mọi doanh nghiệp. Trường thực tế phải căn cứ quy trình, rủi ro và nghĩa vụ áp dụng.

## 5. Phương pháp quyết định một trường có phù hợp hay không

Có thể sử dụng ma trận **mục đích – thao tác – trường dữ liệu – lý do cần thiết – phạm vi** làm tài liệu thiết kế và kiểm tra định kỳ.

| Mục đích | Thao tác | Dữ liệu cần xem xét | Phạm vi người nhận |
| --- | --- | --- | --- |
| Tiếp nhận lỗi | Tìm và gắn yêu cầu vào một đơn | Mã đơn, loại vấn đề, tài khoản từ phiên xác thực | Dịch vụ hỗ trợ và nhân viên phụ trách |
| Phản hồi trạng thái | Gửi cập nhật | Mã đơn, trạng thái, kênh liên hệ phù hợp | Khách hàng có quyền với đơn |
| Giao lại | Xác định điểm giao | Mã đơn, địa chỉ giao được xác nhận khi cần | Bộ phận giao nhận được phân công |
| Báo cáo tỷ lệ trễ | Tổng hợp theo tuần/khu vực | Tuần, khu vực ở mức phù hợp, số đơn và số đơn trễ | Nhóm phân tích |

Mỗi dòng cần bổ sung **data owner**, mức phân loại, căn cứ xử lý, thời hạn retention và ngày rà soát. Quan trọng là ghi được *vì sao* từng trường được chọn.

~~~mermaid
flowchart TD
    A["Xác định mục đích cụ thể"] --> B["Liệt kê thao tác và kết quả cần đạt"]
    B --> C["Xem xét từng trường / tập dữ liệu"]
    C --> D{"Phục vụ thao tác hoặc nghĩa vụ cụ thể?"}
    D -->|Không| E["Không thu thập hoặc truy xuất"]
    D -->|Có| F{"Có cách ít dữ liệu hơn mà vẫn đủ?"}
    F -->|Có| G["Dùng mã tham chiếu, trường rút gọn hoặc tổng hợp"]
    F -->|Không| H["Giữ mức chi tiết thực sự cần"]
    G --> I["Quy định người nhận, quyền truy cập và thời hạn"]
    H --> I
    I --> J["Ghi nhận phê duyệt và triển khai kiểm soát"]
    J --> K["Rà soát khi mục đích hoặc luồng xử lý thay đổi"]
~~~

“Có thể dùng được trong tương lai” chưa phải bằng chứng của tính phù hợp. Nếu thực sự có mục đích tương lai, cần mô tả, đánh giá và phê duyệt trước khi mở rộng xử lý.

## 6. Thực thi tại các ranh giới kỹ thuật

Tính phù hợp nên được áp dụng tại **mỗi nơi dữ liệu được yêu cầu hoặc truyền đi**. Giảm trường trong form là một bước; hệ thống vẫn có thể lấy dư từ database, đẩy dư lên queue hoặc đưa toàn bộ đối tượng vào log.

### 6.1. API: chỉ chấp nhận trường đã xác định

Ví dụ TypeScript đơn giản minh họa allowlist và validation. Danh tính người dùng được lấy từ phiên đã xác thực; mã đơn vẫn phải kiểm tra thuộc quyền truy cập của người gửi.

~~~ts
type DeliveryIssueInput = {
  orderId: string;
  issueType: "DELIVERY_DELAY" | "WRONG_ADDRESS" | "MISSING_PACKAGE";
};

const allowedFields = new Set(["orderId", "issueType"]);
const allowedIssueTypes = [
  "DELIVERY_DELAY",
  "WRONG_ADDRESS",
  "MISSING_PACKAGE"
];

function parseDeliveryIssue(raw: unknown): DeliveryIssueInput {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Invalid request body");
  }

  const input = raw as Record<string, unknown>;

  // Chặn dữ liệu ngoài phạm vi ngay ở ranh giới API.
  if (Object.keys(input).some(key => !allowedFields.has(key))) {
    throw new Error("Unexpected field");
  }

  if (
    typeof input.orderId !== "string" ||
    !/^ORD-[0-9]{1,12}$/.test(input.orderId) ||
    typeof input.issueType !== "string" ||
    !allowedIssueTypes.includes(input.issueType)
  ) {
    throw new Error("Invalid field value");
  }

  return {
    orderId: input.orderId,
    issueType: input.issueType as DeliveryIssueInput["issueType"]
  };
}

// Bước tiếp theo: kiểm tra orderId thuộc tài khoản đang đăng nhập
// trước khi đọc dữ liệu đơn hàng.
~~~

Đây chỉ là ví dụ về **giới hạn schema**; ứng dụng thực còn cần xác thực, ủy quyền tài nguyên, giới hạn kích thước request và xử lý lỗi an toàn. Không được đưa nguyên request lỗi vào log chỉ để tìm trường thừa.

### 6.2. Truy vấn: chỉ đọc trường cần dùng

Thay vì tải toàn bộ hồ sơ khách hàng để kiểm tra trạng thái giao hàng, có thể truy vấn cột cần thiết và giới hạn theo tài khoản:

~~~sql
SELECT order_id, delivery_status
FROM orders
WHERE order_id = :orderId
  AND customer_id = :authenticatedCustomerId;
~~~

Truy vấn mọi cột bằng SELECT * thường khiến dữ liệu ngoài nhu cầu đi vào bộ nhớ, quá trình tuần tự hóa và các thành phần trung gian. Tuy nhiên, chọn ít cột **vẫn chưa đủ** nếu truy vấn không giới hạn bản ghi theo quyền của người yêu cầu.

### 6.3. Response và chia sẻ: chỉ gửi trường phục vụ người nhận

Một màn hình hỗ trợ có thể cần trạng thái đơn và mã liên hệ; màn hình báo cáo tổng hợp chỉ cần số lượng và tỷ lệ. Nên định nghĩa DTO, view hoặc response riêng cho từng mục đích:

- **Nhân viên theo dõi:** mã đơn, trạng thái và thời điểm dự kiến; chỉ xem dữ liệu khách hàng nếu cần giải quyết trường hợp được giao.
- **Nhóm báo cáo:** số liệu tổng hợp theo tuần hoặc khu vực; đánh giá khả năng tái nhận diện với nhóm quá nhỏ.
- **Đối tác giao vận:** thông tin giao nhận cần thiết cho nhiệm vụ được giao, theo quyền truy cập và thỏa thuận tương ứng.

**Masking** giúp giảm dữ liệu hiển thị, nhưng bản gốc vẫn cần được bảo vệ theo mức phân loại. Nếu một chức năng chỉ cần xác nhận khách hàng đủ tuổi, kết quả đúng/sai có thể phù hợp hơn truyền toàn bộ ngày sinh, miễn cách tính và căn cứ xử lý đáp ứng yêu cầu nghiệp vụ.

### 6.4. Log và giám sát: lưu thông tin sự kiện vừa đủ

Log có thể cần mã tương quan, loại sự kiện, trạng thái, thời gian xử lý và kết quả. Log thường **không cần** request body đầy đủ, token, giấy tờ định danh hoặc nội dung riêng tư.

~~~json
{
  "event": "delivery_issue_created",
  "correlationId": "req-abc123",
  "issueType": "DELIVERY_DELAY",
  "result": "accepted",
  "durationMs": 42
}
~~~

Trong hệ thống thực, mã tương quan vẫn có thể liên kết về cá nhân qua nguồn dữ liệu khác, nên log cần được phân loại, giới hạn quyền xem và có retention phù hợp. Bỏ tên/email khỏi log không tự động tạo ra dữ liệu ẩn danh.

## 7. Relevant data thay đổi theo vòng đời

Một trường phù hợp ở **thời điểm thu thập** không mặc nhiên phù hợp với **mọi lần truy xuất** hoặc **mọi thời điểm về sau**.

| Giai đoạn | Câu hỏi cần đặt ra | Hướng xử lý |
| --- | --- | --- |
| **Thiết kế/thu thập** | Trường nào phục vụ nhánh nghiệp vụ đang xảy ra? | Bỏ trường thừa, thu thập theo từng bước, dùng mặc định bảo vệ dữ liệu. |
| **Lưu trữ** | Có cần giữ nguyên độ chi tiết? | Chỉ lưu trường đã duyệt; cân nhắc mã tham chiếu hoặc giá trị rút gọn. |
| **Sử dụng** | Vai trò/chức năng này có cần trường không? | Giới hạn quyền, cột, dòng và đối tượng theo mục đích. |
| **Phân tích** | Cần từng bản ghi hay chỉ thống kê? | Tổng hợp, giảm định danh khi phù hợp, kiểm tra rủi ro tái nhận diện. |
| **Chia sẻ** | Người nhận cần gì cho phần việc của họ? | Giới hạn trường và điều kiện xuất dữ liệu. |
| **Ghi log** | Cần gì để chẩn đoán hoặc điều tra? | Ghi metadata sự kiện vừa đủ, tránh bí mật và payload gốc. |
| **Kiểm thử** | Có thực sự cần dữ liệu sản xuất không? | Ưu tiên dữ liệu giả/tổng hợp; ngoại lệ phải có căn cứ và bảo vệ riêng. |
| **Sao lưu** | Bản sao phục vụ khôi phục nào, trong bao lâu? | Hạn chế quyền, đặt expiry và tránh nhân bản ngoài kiểm soát. |
| **Retention/xóa** | Mục đích hoặc nghĩa vụ giữ dữ liệu còn không? | Áp dụng thời hạn theo loại dữ liệu, xóa hoặc giảm độ chi tiết khi phù hợp. |

**Tính liên quan theo thời gian** đặc biệt quan trọng. Địa chỉ đầy đủ có thể cần khi giao hàng, nhưng không nhất thiết phù hợp trong báo cáo xu hướng vài năm sau. Khi hết mục đích, cần xét nghĩa vụ lưu giữ cụ thể và khả năng chỉ giữ dữ liệu ít chi tiết hơn.

Không đặt retention chỉ dựa trên nhãn phân loại: nhãn nhạy cảm cho biết mức bảo vệ, còn thời hạn lưu giữ dựa trên mục đích, nghĩa vụ và chính sách. Khi xóa, cần tính đến bản ghi chính, bản xuất, cache, log và vòng đời bản sao lưu; xóa một hàng trong database không đủ để khẳng định đã xóa khỏi mọi nơi.

## 8. Trường văn bản tự do và dữ liệu kết hợp

Với dữ liệu có cấu trúc như email, số điện thoại hoặc ngày sinh, có thể đánh giá từng trường qua data catalog và schema API. Nhưng một trường **mô tả vấn đề** dù cần thiết vẫn có thể chứa nội dung người dùng tự gửi không liên quan: số căn cước, thông tin tài chính, mật khẩu hoặc thông tin của người khác.

Để giảm rủi ro với văn bản tự do, cần kết hợp:

- Hướng dẫn rõ người dùng chỉ mô tả vấn đề liên quan.
- Giới hạn dung lượng, định dạng và quyền đính kèm.
- Xem xét cơ chế phát hiện, che hoặc xử lý thông tin nhạy cảm không cần thiết, kèm quy trình xử lý ngoại lệ.
- Tránh sao chép tự động toàn bộ mô tả vào log, email thông báo, ticket phụ hoặc môi trường kiểm thử.

Không có bộ lọc tự động nào bảo đảm phát hiện hết dữ liệu nhạy cảm. Vẫn cần quy trình khi người dùng vô tình gửi thừa.

**Dữ liệu phát sinh, suy luận hoặc kết hợp** cũng phải được đánh giá theo mục đích mới. Hai bảng không có trường nhận diện trực tiếp có thể tạo khả năng nhận diện khi ghép với nhau. Ví dụ, báo cáo theo quận và tuần nếu chỉ có một đơn giao trễ có thể làm lộ thông tin về một khách hàng; cần cân nhắc gộp vùng, gộp kỳ thống kê, ngưỡng công bố hoặc giới hạn người xem.

## 9. Ghi nhận và quản trị quyết định

Quyết định “cần trường này” phải có **người chịu trách nhiệm** và đủ thông tin để kiểm tra lại. Có thể ghi trong tài liệu thiết kế, data catalog hoặc hệ thống chính sách:

~~~yaml
dataUseId: delivery_issue_report
purpose: "Gắn yêu cầu báo lỗi với đơn và phân luồng xử lý"
dataOwner: delivery_operations
allowedFields:
  - name: orderId
    reason: "Xác định giao dịch đang được báo lỗi"
    requiredAt: "submission"
  - name: issueType
    reason: "Phân luồng cho nhóm xử lý"
    requiredAt: "submission"
excludedFields:
  - name: dateOfBirth
    reason: "Không cần khi xử lý lỗi giao hàng thông thường"
  - name: citizenIdImage
    reason: "Chỉ xem xét trong luồng xác minh riêng có căn cứ"
reviewTriggers:
  - new_business_purpose
  - new_data_field
  - new_external_recipient
  - retention_change
retentionPolicyRef: DELIVERY_ISSUE_RETENTION
~~~

Metadata này chỉ mô tả quyết định; bản thân nó **không chứng minh** hệ thống đã thực thi. Schema, API, quyền truy cập, log, backup và quy trình xóa phải khớp với các ràng buộc được duyệt.

Những bên cần phối hợp gồm: **data owner** xác định mục đích và phê duyệt ngoại lệ; **nhóm phát triển** triển khai schema, giới hạn truy vấn và response; **bảo mật/quyền riêng tư** đánh giá rủi ro và phạm vi chia sẻ; **vận hành/dữ liệu** kiểm soát log, bản sao, kiểm thử và retention.

Khi thêm trường mới hoặc gửi dữ liệu cho đối tác mới, cần đánh giá lại tính phù hợp trước khi đưa thay đổi vào vận hành. Cần lưu phiên bản quyết định để biết ở thời điểm nào trường nào được phép dùng.

## 10. Kiểm tra việc tuân thủ thiết kế

| Nội dung kiểm tra | Dấu hiệu đạt | Dấu hiệu cần xem lại |
| --- | --- | --- |
| **Mục đích rõ ràng** | Mỗi tập trường có mục đích và thao tác cụ thể. | Mô tả chung “phục vụ kinh doanh”. |
| **Giải thích từng trường** | Có ma trận trường → lý do → bước sử dụng. | Giữ trường chỉ vì database đang có. |
| **Thu thập theo tình huống** | Nhánh thông thường chỉ hỏi trường thiết yếu. | Form bắt nộp giấy tờ cho cả tình huống hiếm. |
| **Truy xuất giới hạn** | Truy vấn/response chỉ trả trường và dòng được phép. | Lấy toàn bộ bản ghi rồi gửi rộng sang hệ thống khác. |
| **Dữ liệu phát sinh được kiểm soát** | Log, queue, export và test data theo phạm vi duyệt. | Bản sao chứa thông tin không phục vụ mục đích. |
| **Giới hạn theo thời gian** | Có retention và quy trình rà soát/xóa. | Lưu vô hạn vì “sau này có thể phân tích”. |
| **Thay đổi có đánh giá** | Mục đích, trường hoặc người nhận mới kích hoạt review. | Tự tái sử dụng vì API có sẵn. |

Một số **ca kiểm thử thực tế**:

1. Gửi thêm trường ngày sinh vào API báo lỗi giao hàng: hệ thống xử lý theo chính sách đã định mà không lưu dữ liệu thừa.
2. Gửi mã đơn của tài khoản khác: hệ thống từ chối trước khi trả bất kỳ dữ liệu đơn hàng nào.
3. Đăng nhập bằng vai trò chỉ xem báo cáo: response không có email, địa chỉ hoặc toàn bộ nội dung ticket.
4. Gửi request sai cấu trúc: log lỗi không chứa toàn bộ request body, token hoặc giấy tờ.
5. Xuất thống kê theo tuần: file kết quả chỉ chứa số liệu tổng hợp đã được duyệt.
6. Tạo môi trường kiểm thử: ticket giả được dùng thay cho bản sao dữ liệu sản xuất.
7. Hết thời hạn: dữ liệu được xử lý theo chính sách lưu giữ, bao gồm các bản sao liên quan.

Mục tiêu là xác minh rằng quyết định về tính phù hợp được **thực thi trên luồng dữ liệu thật**, không chỉ nằm trong tài liệu.

## 11. Bài tập áp dụng

Một nhóm sản phẩm muốn tạo báo cáo **đếm số yêu cầu hỗ trợ theo tuần, loại lỗi và khu vực**. Nguồn đề xuất chứa:

~~~text
ticketId, customerId, fullName, email, phoneNumber,
fullAddress, district, issueType, createdAt,
customerMessage, identityDocumentImage
~~~

**Yêu cầu:** Chọn trường liên quan đến mục đích báo cáo, nhận diện ít nhất hai rủi ro và đề xuất cách xử lý với ít dữ liệu hơn.

**Gợi ý lời giải:**

1. Đầu ra có thể chỉ cần **tuần, loại lỗi, khu vực và số lượng ticket**. Dữ liệu nguồn dùng để tính có thể cần thời gian tạo, loại lỗi, khu vực và cách đếm ticket thích hợp. Không cần đưa tên, email, số điện thoại, mô tả riêng tư hoặc ảnh giấy tờ vào báo cáo.
2. Mã ticket có thể cần trong quá trình xử lý để chống đếm trùng, nhưng **không có nghĩa** phải công bố mã ticket trong bảng tổng hợp.
3. Nhóm khu vực có quá ít ticket có thể cho phép suy ra người liên quan; cân nhắc gộp khu vực/kỳ thống kê và giới hạn người xem.
4. Tổng hợp ở môi trường có quyền phù hợp; chỉ lưu kết quả cần thiết, không ghi dữ liệu nguồn vào log hoặc sao chép sang test, đặt thời hạn retention.
5. Nếu nhóm muốn phân tích theo độ tuổi trong tương lai, đó là **mục đích mới** cần đánh giá riêng; nó không biện minh cho việc thêm ngày sinh ở mục đích hiện tại.

### Tự kiểm tra

- Bạn có mô tả được mục đích đủ cụ thể và chứng minh từng trường phục vụ thao tác nào không?
- Bạn có thể giảm số trường, độ chi tiết, người đọc, nơi lưu và thời gian lưu mà vẫn hoàn thành mục đích không?
- Khi dữ liệu được xuất, đưa vào log, backup, báo cáo hoặc môi trường thử nghiệm, quyết định giới hạn dữ liệu còn được áp dụng không?
- Khi có mục đích mới, đã có cơ chế đánh giá lại thay vì mặc định cho phép sử dụng lại chưa?

**Kết quả học tập mong đợi:** người học có thể xuất phát từ một mục đích nghiệp vụ cụ thể, xác định dữ liệu liên quan, giải thích vì sao từng trường cần có, chọn phương án ít dữ liệu hơn và chuyển quyết định đó thành các kiểm soát kỹ thuật có thể kiểm chứng trong hệ thống thực.
