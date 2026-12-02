# Data minimization là gì?

**Data minimization (tối thiểu hóa dữ liệu)** là nguyên tắc chỉ thu thập, sử dụng, chia sẻ và lưu giữ **những dữ liệu thực sự cần thiết** để thực hiện một mục đích cụ thể, chính đáng và đã được xác định. Dữ liệu cần thiết cũng phải có **độ chi tiết phù hợp** và chỉ được giữ trong **khoảng thời gian cần thiết**.

Ví dụ, nếu chức năng chỉ dùng để gửi bản tin qua email, hệ thống thường chỉ cần địa chỉ email và bằng chứng đăng ký phù hợp. Việc yêu cầu ngày sinh, địa chỉ nhà và số điện thoại vì “biết đâu sau này cần” không đáp ứng nguyên tắc tối thiểu hóa.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, đây là nguyên tắc nền tảng để liên kết **kiểm kê dữ liệu**, **phân loại và gắn nhãn nhạy cảm**, **xác định mục đích**, **giới hạn chia sẻ**, **masking**, **retention (thời hạn lưu giữ)**, **xóa dữ liệu** và **bảo vệ log, bản sao lưu, dữ liệu kiểm thử** trong toàn bộ vòng đời.

## 1. Hiểu đúng nguyên tắc tối thiểu hóa

Tối thiểu hóa không có nghĩa là cứ ít dữ liệu nhất thì luôn tốt. Một hệ thống phải có đủ dữ liệu để hoàn thành nhiệm vụ, duy trì chất lượng dịch vụ và đáp ứng các nghĩa vụ áp dụng. Mục tiêu là **không có dữ liệu thừa so với mục đích đã được chứng minh**.

Ba câu hỏi cần trả lời cho mỗi trường dữ liệu là:

1. **Có cần trường này không?** Nếu bỏ trường đi, chức năng, an toàn hệ thống hoặc nghĩa vụ thực tế nào sẽ không thể thực hiện?
2. **Cần chính xác đến đâu?** Có thể dùng một cờ đúng/sai, nhóm tuổi, khu vực, mã tham chiếu hoặc thống kê tổng hợp thay cho giá trị định danh/chi tiết hay không?
3. **Cần trong bao lâu?** Dữ liệu phục vụ bước xử lý tức thời, cả giao dịch, giai đoạn xử lý khiếu nại hay một thời hạn bắt buộc khác?

| Chiều tối thiểu hóa | Câu hỏi thiết kế | Minh họa |
| --- | --- | --- |
| **Số lượng và phạm vi** | Thu thập những trường hoặc bản ghi nào? | Form nhận bản tin chỉ yêu cầu email, không hỏi nghề nghiệp nếu không dùng đến. |
| **Độ chi tiết** | Có thể thay dữ liệu gốc bằng dữ liệu ít nhạy cảm hơn không? | Xác minh đủ tuổi bằng kết quả `over_required_age: true` thay vì lưu toàn bộ ngày sinh, nếu quy trình cho phép. |
| **Thời gian lưu giữ** | Khi nào dữ liệu hết cần thiết? | Xóa mã xác minh đã hết hạn và loại bỏ log chẩn đoán theo thời hạn đã định. |
| **Phạm vi sao chép/chia sẻ** | Bộ phận, nhà cung cấp và môi trường nào thực sự cần dữ liệu? | Chỉ chuyển trường giao hàng cần thiết cho đơn vị vận chuyển; môi trường thử nghiệm dùng dữ liệu giả. |

Một trường có thể hợp lý ở bước này nhưng trở thành dư thừa ở bước khác. Ví dụ, địa chỉ nhận hàng cần trong quá trình giao hàng; sau khi hoàn thành các nghĩa vụ liên quan, việc giữ địa chỉ đó vô thời hạn để “dễ tra cứu” cần được xem xét lại.

## 2. Vì sao data minimization quan trọng?

- **Giảm hậu quả của sự cố:** ít dữ liệu nhạy cảm hơn trong cơ sở dữ liệu, log và bản sao thì ít dữ liệu có khả năng bị lộ hơn khi xảy ra truy cập trái phép.
- **Giảm bề mặt quản trị:** ít trường, ít bản sao và ít nơi xử lý giúp dễ kiểm kê, cấp quyền, giám sát, đáp ứng yêu cầu truy cập hoặc xóa.
- **Giảm chi phí vận hành:** giảm dung lượng lưu trữ, trao đổi qua mạng, thời gian đồng bộ, làm sạch và bảo vệ dữ liệu.
- **Tăng tính rõ ràng:** mỗi trường dữ liệu có một lý do tồn tại; nhóm sản phẩm và kỹ thuật dễ đánh giá tác động khi đổi tính năng.
- **Hỗ trợ tuân thủ và sự tin cậy:** có cơ sở giải thích việc thu thập, chia sẻ và lưu giữ dữ liệu với người dùng và bộ phận kiểm soát nội bộ.

Tuy nhiên, giảm dữ liệu quá mức cũng có thể làm hỏng chức năng hoặc cản trở nghĩa vụ lưu giữ hợp lệ. Vì vậy, quyết định tối thiểu hóa phải dựa trên **mục đích, luồng xử lý, yêu cầu vận hành và nghĩa vụ áp dụng**, thay vì đặt ra một con số trường dữ liệu tùy ý.

## 3. Phân biệt với các khái niệm liên quan

| Khái niệm | Trả lời câu hỏi | Quan hệ với data minimization |
| --- | --- | --- |
| **Purpose limitation (giới hạn mục đích)** | Dữ liệu dùng để làm gì? | Là điểm xuất phát: không thể xác định “đủ dùng” nếu mục đích mơ hồ. |
| **Data classification (phân loại dữ liệu)** | Dữ liệu nhạy cảm hoặc quan trọng đến mức nào? | Giúp ưu tiên kiểm soát; được gắn nhãn không đồng nghĩa với việc được phép thu thập. |
| **Data minimization** | Cần dữ liệu nào, chi tiết bao nhiêu, ở đâu và bao lâu? | Giảm lượng dữ liệu được đưa vào và tồn tại trong hệ thống. |
| **Access control / least privilege** | Ai được đọc hay sửa dữ liệu đã có? | Thu hẹp quyền truy cập, nhưng không tự loại bỏ dữ liệu thừa đang lưu. |
| **Masking (che dữ liệu)** | Hiển thị bao nhiêu phần giá trị? | Hạn chế dữ liệu lộ ra ở giao diện, log hoặc truy vấn; bản gốc vẫn có thể đang tồn tại. |
| **Pseudonymization (giả danh hóa)** | Có thể thay định danh trực tiếp bằng mã không? | Giảm khả năng nhận diện trực tiếp, nhưng vẫn có thể liên kết ngược; thường vẫn là dữ liệu cần bảo vệ. |
| **Anonymization (ẩn danh hóa)** | Có còn thể nhận diện cá nhân một cách hợp lý không? | Nếu thực sự không thể tái nhận diện theo bối cảnh và kỹ thuật hiện có, có thể dùng dữ liệu ít nhạy cảm hơn cho mục đích thống kê. |
| **Retention / deletion** | Khi nào hết hạn và xóa bằng cách nào? | Là cơ chế thực thi chiều thời gian của tối thiểu hóa. |

**Cần phân biệt:** mã hóa dữ liệu khi lưu hoặc truyền không khiến việc thu thập dư thừa trở nên hợp lý. Tương tự, chỉ băm một định danh (như email) không tự động biến dữ liệu thành ẩn danh, vì vẫn có thể đối chiếu hoặc liên kết lại trong nhiều tình huống.

## 4. Quy trình xác định dữ liệu nào thật sự cần

### Bước 1: Viết mục đích theo đầu ra có thể kiểm chứng

Một mô tả như “phân tích để cải thiện sản phẩm” quá rộng để quyết định trường dữ liệu. Hãy chuyển thành mục tiêu cụ thể, ví dụ: “Đếm số lần sử dụng từng tính năng theo ngày để theo dõi mức độ phổ biến”. Với mục tiêu này, số lượt tổng hợp có thể đáp ứng nhu cầu mà không phải lưu lịch sử hoạt động có định danh của từng người.

Phân biệt mục đích **bắt buộc cho chức năng**, **vận hành/bảo mật**, **nghĩa vụ áp dụng** và **mục đích tùy chọn**. Nếu có mục đích mới, phải đánh giá lại cơ sở sử dụng và phạm vi dữ liệu, không mặc nhiên tái sử dụng toàn bộ dữ liệu cũ.

### Bước 2: Kiểm kê dữ liệu theo luồng đi qua hệ thống

Đừng chỉ kiểm tra bảng dữ liệu chính. Hãy lần theo đường đi: biểu mẫu → API → hàng đợi → cơ sở dữ liệu → tác vụ phân tích → dashboard → log → backup → dữ liệu xuất cho bên thứ ba hoặc môi trường kiểm thử.

Với từng trường hay nhóm dữ liệu, ghi nhận tối thiểu:

| Thông tin kiểm kê | Ví dụ cần ghi |
| --- | --- |
| Tên và nguồn dữ liệu | `delivery_address` được người mua cung cấp khi đặt hàng. |
| Mục đích và thao tác sử dụng | Tạo nhãn giao hàng cho đơn đang xử lý. |
| Phân loại nhạy cảm | Thông tin liên hệ/địa chỉ cá nhân; nhãn theo chính sách nội bộ. |
| Hệ thống và người nhận | Dịch vụ đơn hàng, đơn vị vận chuyển, bộ phận hỗ trợ theo nhiệm vụ. |
| Mức chi tiết tối thiểu | Địa chỉ đầy đủ khi giao; trạng thái “đã giao” có thể đủ cho báo cáo tổng hợp. |
| Chủ sở hữu và thời hạn | Nhóm nghiệp vụ chịu trách nhiệm và mốc xóa theo chính sách được phê duyệt. |

### Bước 3: Chứng minh tính cần thiết cho từng trường

Đặt câu hỏi: “Nếu bỏ trường này, cụ thể bước nào thất bại?”. Nếu câu trả lời là “phòng khi cần”, “sẽ hữu ích cho AI/analytics sau này” hoặc “đối thủ cũng thu thập”, thì chưa đủ căn cứ.

Khi một trường là cần thiết, hãy thử phương án ít dữ liệu hơn:

- Xác minh **đủ tuổi** thay cho thu thập **ngày sinh đầy đủ**, khi nghiệp vụ và cách xác minh cho phép.
- Dùng **mã đơn hàng** khi trao đổi giữa các dịch vụ thay cho đính kèm tên, số điện thoại và địa chỉ trong mọi thông điệp.
- Lưu **mã lỗi, ID yêu cầu và thời điểm** để điều tra lỗi thay vì lưu toàn bộ nội dung request.
- Phân tích **số lượt theo ngày và tính năng** thay cho lịch sử hành vi cá nhân, nếu nhu cầu chỉ là xu hướng chung.
- Dùng **dữ liệu tổng hợp hoặc dữ liệu giả** cho kiểm thử và trình diễn khi không cần dữ liệu thật.

### Bước 4: Đặt thời hạn và đường xóa ngay lúc thiết kế

Mỗi loại dữ liệu cần có **sự kiện bắt đầu**, **điều kiện kết thúc nhu cầu**, **thời hạn giữ nếu có**, **ngoại lệ có căn cứ** và **cơ chế xóa hoặc chuyển đổi**. Việc chọn số ngày phải dựa trên mục đích, yêu cầu bảo mật/vận hành, nghĩa vụ pháp lý và chính sách đã được duyệt; không nên sao chép một mốc thời gian từ hệ thống khác.

### Bước 5: Kiểm soát việc nhân bản và nhận dữ liệu

API chỉ nhận những trường được khai báo; dịch vụ nhận chỉ lấy trường cần dùng; sự kiện trong queue không tự động sao chép toàn bộ đối tượng người dùng. Với bên thứ ba, cần giới hạn dữ liệu chuyển giao theo chức năng, xác định trách nhiệm và quy trình xóa khi không còn nhu cầu.

Sơ đồ quyết định cho một trường dữ liệu:

```mermaid
flowchart TD
    A["Mục đích cụ thể đã xác định"] --> B{"Có cần trường này để hoàn thành mục đích?"}
    B -- "Không" --> C["Không thu thập hoặc loại bỏ"]
    B -- "Có" --> D{"Có thể dùng dạng ít chi tiết hơn?"}
    D -- "Có" --> E["Dùng cờ, nhóm, mã tham chiếu hoặc tổng hợp"]
    D -- "Không" --> F["Chỉ lấy dữ liệu gốc cần thiết"]
    E --> G["Giới hạn nơi nhận, quyền truy cập và thời hạn"]
    F --> G
    G --> H["Xóa hoặc chuyển đổi khi hết nhu cầu"]
```

## 5. Ví dụ xuyên suốt: chức năng đăng ký bản tin

**Yêu cầu nghiệp vụ:** Người dùng chủ động đăng ký để nhận thông báo sản phẩm qua email. Giả sử hệ thống **không** cá nhân hóa theo tuổi, địa chỉ hoặc nghề nghiệp.

### Thiết kế thu thập

Biểu mẫu phía người dùng chỉ cần:

```http
POST /newsletter/subscriptions
Content-Type: application/json

{
  "email": "subscriber@example.org"
}
```

Hệ thống có thể ghi nhận nội bộ thời điểm, nội dung/phiên bản đồng ý và trạng thái đăng ký theo quy trình xác nhận đã chọn. Những thông tin này cần được tạo từ sự kiện hợp lệ ở máy chủ, không mặc nhiên yêu cầu người dùng nhập thêm ngày sinh, số điện thoại hay địa chỉ.

Ví dụ một bản ghi tối giản theo mục đích:

```json
{
  "email": "subscriber@example.org",
  "consent_version": "newsletter-v1",
  "subscribed_at": "2026-11-30T06:00:00Z",
  "status": "active"
}
```

Các trường ở ví dụ chỉ là minh họa; hệ thống thực tế phải chọn bằng chứng đăng ký và thời hạn lưu phù hợp. Nếu cần chống đăng ký tự động, có thể thực hiện giới hạn tần suất bằng bộ đếm ngắn hạn thay vì lưu vĩnh viễn toàn bộ IP và thông tin thiết bị của mọi lượt truy cập.

### Thiết kế log và chia sẻ

Log tác vụ chỉ nên giữ thông tin đủ để vận hành và điều tra lỗi, chẳng hạn:

```json
{
  "event": "newsletter_subscription_created",
  "request_id": "req_8f2c",
  "result": "success"
}
```

Không ghi password, access token, toàn bộ request body hoặc địa chỉ email đầy đủ vào log mặc định. Khi gửi qua nhà cung cấp email, chuyển những trường thực sự cần cho việc gửi và quản lý lựa chọn nhận tin; không gửi cả hồ sơ người dùng chỉ vì API bên thứ ba chấp nhận.

### Khi người dùng hủy đăng ký

Dừng gửi ngay theo luồng nghiệp vụ, sau đó xóa hoặc rút gọn dữ liệu theo chính sách. Có trường hợp cần giữ **một bằng chứng tối thiểu** để tránh tiếp tục gửi hoặc chứng minh việc xử lý yêu cầu; trường, hình thức biểu diễn và thời hạn của bằng chứng đó phải được giải thích rõ. Không dùng lý do “hệ thống đã từng gửi mail” để giữ nguyên hồ sơ chi tiết vô thời hạn.

### Kết quả so sánh

| Thiết kế dư thừa | Thiết kế theo tối thiểu hóa |
| --- | --- |
| Form bắt buộc họ tên, ngày sinh, điện thoại, địa chỉ, email. | Thu email và thông tin xác nhận thực sự cần. |
| Backend tự động lưu toàn bộ request/response vào log. | Log sự kiện, trạng thái, `request_id`; lọc thông tin nhạy cảm. |
| Gửi toàn bộ hồ sơ khách hàng cho nhà cung cấp email. | Chỉ gửi tập thuộc tính cần cho thao tác gửi. |
| Giữ vô thời hạn cả người đã hủy đăng ký. | Có quy tắc dừng sử dụng, xóa hoặc rút gọn theo nhu cầu còn lại. |

## 6. Tối thiểu hóa ở mọi giai đoạn vòng đời dữ liệu

| Giai đoạn | Thực hành | Sai sót thường gặp |
| --- | --- | --- |
| **Thiết kế** | Liệt kê mục đích, dữ liệu bắt buộc/tùy chọn, người nhận, thời hạn. | Thu thập trước rồi mới tìm cách sử dụng. |
| **Thu thập** | Giới hạn trường form/API; kiểm tra dữ liệu đầu vào; không nhận thuộc tính ngoài hợp đồng API. | Nhận và lưu toàn bộ JSON “cho tiện”. |
| **Xử lý** | Chỉ lấy cột cần thiết; ưu tiên mã tham chiếu, nhóm, thống kê; giới hạn dữ liệu đưa vào job/AI. | Đọc toàn bộ hồ sơ khi chỉ cần một cờ trạng thái. |
| **Chia sẻ** | Chọn lọc trường, mục đích và bên nhận; phân quyền và ghi nhận luồng chuyển. | Gửi cả object người dùng vào mọi event hoặc webhook. |
| **Lưu trữ** | Retention theo loại dữ liệu, phân loại nhạy cảm, tránh bản sao tự phát. | Bảng phụ, cache, export và bản nháp tồn tại vô hạn. |
| **Quan sát hệ thống** | Mask/redact log, trace và thông báo lỗi; thiết lập TTL hợp lý. | Token, thông tin cá nhân hoặc payload xuất hiện trong log. |
| **Kiểm thử** | Dữ liệu tổng hợp/giả, bộ mẫu nhỏ, môi trường tách biệt. | Chép nguyên cơ sở dữ liệu production sang staging. |
| **Kết thúc nhu cầu** | Xóa, ẩn danh hóa khi đáp ứng được mục đích và có kiểm chứng, hoặc giữ phần bắt buộc theo thời hạn hợp lệ. | Chỉ xóa bản ghi chính, bỏ qua search index, cache và đối tác. |

### Bảo vệ các bản sao thường bị quên

**Log và telemetry:** Thống kê số lỗi thường chỉ cần mã lỗi, thời điểm và định danh yêu cầu. Cần lọc bí mật, thông tin cá nhân và dữ liệu nội dung trước khi ghi log; kiểm tra cả HTTP tracing, exception stack, thông điệp queue lỗi và công cụ giám sát.

**Cache, search index, dữ liệu dẫn xuất:** Xác định giá trị nào đang được sao chép, TTL, chủ sở hữu và cách làm hết hạn/xóa tương ứng khi nguồn thay đổi hoặc bị xóa. Dữ liệu tính toán lại từ PII vẫn có thể nhạy cảm nếu liên kết ngược về người dùng.

**Backup:** Bản sao phục hồi có thể cần được giữ trong một khoảng thời gian vận hành hợp lý. Phải kiểm soát truy cập, thời hạn luân chuyển và quy trình xử lý yêu cầu xóa trong bối cảnh backup; khi phục hồi bản sao cũ, hệ thống cần áp dụng lại các thay đổi/xóa phát sinh sau thời điểm chụp để không đưa dữ liệu đã xóa trở lại sử dụng.

**Môi trường phát triển và kiểm thử:** Ưu tiên dữ liệu sinh tổng hợp. Nếu có lý do kỹ thuật được phê duyệt để sử dụng mẫu dữ liệu thật, cần giảm tập mẫu, khử/mask thuộc tính cần thiết, giới hạn người truy cập và có thời hạn xóa rõ ràng. Mask một vài cột không bảo đảm tập dữ liệu đã được ẩn danh.

**Xuất dữ liệu và bên thứ ba:** Theo dõi file CSV, báo cáo tải về, công cụ BI và kho của nhà cung cấp; giảm cột ngay ở bước export, giới hạn vòng đời file và đặt yêu cầu xử lý/xóa khi chấm dứt mục đích.

## 7. Retention và xóa dữ liệu: phần không thể tách rời

Tối thiểu hóa sẽ thất bại nếu dữ liệu đầu vào đã gọn nhưng cứ tích lũy mãi. Bảng retention nên được định nghĩa theo **loại dữ liệu và mục đích**, không chỉ theo tên cơ sở dữ liệu:

| Nhóm dữ liệu | Điều kiện cần lưu | Tín hiệu xem xét xóa/rút gọn |
| --- | --- | --- |
| Mã xác minh một lần | Đang dùng để xác minh và xử lý chống lạm dụng có căn cứ. | Đã dùng, hết hạn hoặc hết thời hạn chống lạm dụng. |
| Địa chỉ giao hàng | Đơn hàng đang xử lý và những yêu cầu hậu giao hàng hợp lệ. | Đã hết thời hạn xử lý liên quan và không còn nghĩa vụ giữ. |
| Sự kiện analytics | Thống kê và vận hành theo mục đích đã duyệt. | Đã tạo tổng hợp đủ dùng; bản chi tiết hết hạn. |
| Log chẩn đoán | Điều tra lỗi, giám sát an toàn theo chính sách. | Qua thời hạn điều tra/giám sát đã định và hết ngoại lệ hợp lệ. |
| Dữ liệu thử nghiệm | Bài thử còn hoạt động, có người chịu trách nhiệm. | Kết thúc thử nghiệm hoặc hết thời hạn cấp quyền. |

Một quy tắc xử lý ở mức ý tưởng:

```text
for each data_record:
    if still_required_for_declared_purpose:
        keep_with_appropriate_controls()
    else if retention_obligation_or_approved_hold_exists:
        restrict_use_and_keep_only_what_is_required()
    else:
        delete_from_active_stores()
        propagate_deletion_to_caches_indexes_and_processors()
        handle_backups_under_defined_expiry_and_restore_policy()
```

Quy trình thực tế còn cần xác nhận phạm vi, xử lý lỗi, ghi nhận kết quả xóa và kiểm tra việc dữ liệu tái xuất hiện qua đồng bộ hoặc phục hồi. Không nên chạy lệnh xóa hàng loạt nếu chưa kiểm tra điều kiện, phụ thuộc và nghĩa vụ liên quan.

## 8. Đo lường và kiểm tra khi thiết kế hệ thống

Để nguyên tắc có thể kiểm chứng, nhóm phát triển có thể dùng các chỉ số sau:

- **Tỷ lệ trường có căn cứ:** số trường có mục đích, người dùng dữ liệu và thời hạn được ghi nhận / tổng số trường đang thu thập.
- **Dữ liệu thừa trong API/event:** số thuộc tính không được bên nhận sử dụng hoặc không có lý do vận hành.
- **Bao phủ retention:** tỷ lệ kho dữ liệu, loại log và bản sao có thời hạn và cơ chế xóa xác định.
- **Tồn đọng quá hạn:** số bản ghi hoặc bản sao đã quá thời hạn được duyệt nhưng chưa xử lý.
- **Dấu vết dữ liệu nhạy cảm:** số vị trí log, dashboard, môi trường test hoặc export còn chứa dữ liệu không cần thiết.

Những chỉ số này cần có người chịu trách nhiệm và được rà soát sau thay đổi sản phẩm, tích hợp mới, sự cố, hoặc khi mục đích xử lý thay đổi. Không có một ngưỡng chung phù hợp cho mọi hệ thống.

Khi review một biểu mẫu, API, event, báo cáo hoặc kho dữ liệu, hỏi:

1. Mục đích sử dụng đã cụ thể và được chấp thuận chưa?
2. Mỗi trường có lý do cần thiết và người sử dụng rõ ràng chưa?
3. Có thể dùng độ chính xác thấp hơn, dữ liệu tổng hợp hoặc dữ liệu giả không?
4. Có vô tình đưa dữ liệu vào log, cache, trace, backup, tập thử nghiệm hoặc file export không?
5. Người nhận, quyền truy cập và việc chia sẻ có giới hạn theo nhu cầu không?
6. Đã xác định mốc hết cần, quy tắc retention, cơ chế xóa và ngoại lệ có căn cứ chưa?
7. Có cách kiểm tra hiệu quả của việc xóa/rút gọn trên các bản sao và sau phục hồi không?

## 9. Những ngộ nhận cần tránh

**“Đã được người dùng đồng ý thì cứ thu thập mọi thứ.”** Việc đồng ý cho một mục đích không tự chứng minh mọi trường đều cần thiết hoặc mọi hình thức sử dụng đều phù hợp. Vẫn phải đánh giá phạm vi dữ liệu theo mục đích cụ thể.

**“Dữ liệu đã mã hóa nên không còn rủi ro.”** Mã hóa bảo vệ dữ liệu trong một số tình huống, nhưng dữ liệu vẫn có thể bị giải mã bởi hệ thống hợp lệ, bị lộ qua log hoặc bị sử dụng sai mục đích.

**“Chỉ dữ liệu có tên hoặc số điện thoại mới cần tối thiểu hóa.”** Mã thiết bị, ID phiên, lịch sử sự kiện, vị trí, dữ liệu suy luận hay dữ liệu có thể liên kết vẫn có thể nhận diện hoặc mô tả một cá nhân.

**“Đã xóa ở bảng chính là xong.”** Dữ liệu có thể còn ở replica, cache, search index, job queue, file export, hệ thống của đối tác và bản sao phục hồi.

**“Tối thiểu hóa đồng nghĩa với làm mất thông tin hữu ích.”** Thiết kế tốt xác định rõ nhu cầu. Nếu mục tiêu là báo cáo số lượng giao dịch theo ngày, bảng tổng hợp thường hữu ích và dễ bảo vệ hơn một bản sao toàn bộ hồ sơ giao dịch.

## 10. Bài tập áp dụng

Một ứng dụng cần hiển thị **số đơn hàng đã hoàn thành mỗi ngày theo khu vực**. Dữ liệu nguồn có `order_id`, `customer_name`, `phone`, `street_address`, `district`, `completed_at`, `total_amount`.

**Yêu cầu:** Hãy thiết kế tập dữ liệu dành riêng cho báo cáo; giải thích trường nào bỏ, trường nào biến đổi và dữ liệu báo cáo cần giữ trong bao lâu.

**Gợi ý lời giải:** Với đúng mục đích đếm đơn theo ngày và khu vực, báo cáo có thể chỉ cần `completed_date`, `district` và `completed_order_count`. Không cần xuất tên, điện thoại, địa chỉ đường phố, số tiền hay danh sách `order_id` vào bảng báo cáo. Việc giữ bao lâu phụ thuộc kỳ so sánh báo cáo và chính sách được duyệt; dữ liệu giao dịch gốc có thể có thời hạn khác vì phục vụ những mục đích và nghĩa vụ khác.

**Tiêu chí tự đánh giá:** Có chứng minh được mỗi trường còn lại phục vụ phép đếm, báo cáo không cho phép truy ngược một khách hàng qua nhóm quá nhỏ, quyền xem báo cáo được giới hạn và có quy tắc cập nhật/xóa theo vòng đời dữ liệu không?

Data minimization là một **quyết định thiết kế được lặp lại** mỗi khi có chức năng, trường dữ liệu, nơi chia sẻ hoặc nhu cầu lưu giữ mới. Điểm bắt đầu luôn là mục đích cụ thể; kết quả mong muốn là dữ liệu **đủ dùng, đúng độ chi tiết, đến đúng nơi và được loại bỏ khi hết lý do tồn tại**.
