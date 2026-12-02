# Không thu thập thông tin nhạy cảm thừa

Một ứng dụng đặt lịch chỉ cần địa chỉ liên hệ và thời gian mong muốn để xác nhận cuộc hẹn, nhưng biểu mẫu lại bắt buộc nhập ngày sinh, địa chỉ nhà và tải ảnh giấy tờ. Nhóm phát triển cho rằng “cứ thu trước, sau này có thể dùng”, còn nhóm vận hành tin rằng dữ liệu đã được mã hóa nên không đáng lo. Tuy nhiên, mỗi trường được thu thêm sẽ xuất hiện trong nhiều điểm của hệ thống: request, database, log, backup, công cụ phân tích, bản export và môi trường thử nghiệm. Mỗi điểm đó cần được bảo vệ, kiểm soát mục đích và xử lý khi không còn cần thiết.

**Không thu thập thông tin nhạy cảm thừa** là một nguyên tắc thực hành của **data minimization tại điểm thu thập**: chỉ yêu cầu hoặc tiếp nhận những dữ liệu **cần thiết, phù hợp và có phạm vi tương xứng với mục đích đã xác định**. Nếu có thể hoàn thành chức năng bằng một thuộc tính ít chi tiết hơn, một kết quả xác minh thay cho chứng cứ gốc, hoặc không thu thập một trường nào đó, cần ưu tiên phương án giảm dữ liệu ngay từ đầu.

Bài học thuộc chương **Data minimization thu thập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **dữ liệu cần thiết** với dữ liệu “có thể hữu ích” hoặc “thu để dự phòng”, đặc biệt với dữ liệu nhạy cảm.
- Thiết kế ma trận **mục đích → trường dữ liệu → lý do cần → nguồn → thời điểm → nơi nhận** trước khi xây form và API.
- Áp dụng giới hạn thu thập ở **frontend, backend, SDK, collector, file upload và luồng tích hợp**.
- Xử lý an toàn trường không được khai báo, nội dung tự do, ảnh/scan, bí mật kỹ thuật và dữ liệu do bên thứ ba gửi thêm.
- Phân biệt **không thu thập**, **masking**, **mã hóa**, **giảm chi tiết**, **retention** và **xóa**; hiểu vì sao chúng bổ trợ chứ không thay thế nhau.
- Lập kiểm thử, bằng chứng và quy trình rà soát để bảo đảm dữ liệu thừa không len vào log, backup, data warehouse hoặc môi trường test.

## 1. Data minimization tại thời điểm thu thập là gì?

**Data minimization** hướng tới việc giới hạn dữ liệu được xử lý ở phạm vi cần thiết cho những mục đích cụ thể. Khi áp dụng ngay ở khâu **collection**, câu hỏi không phải “chúng ta có thể bảo vệ thêm trường này không?” mà là **“chúng ta có thật sự cần nhận trường này không?”**.

Có thể chia quyết định thành ba mức:

1. **Không cần:** không hiển thị ô nhập, không yêu cầu API gửi và không lưu giá trị.
2. **Cần trong điều kiện xác định:** chỉ thu tại thời điểm phát sinh nhu cầu thật, với điều kiện và thời hạn rõ ràng.
3. **Cần cho mục đích hiện tại:** thu đúng trường, đúng độ chi tiết, từ nguồn phù hợp, dùng trong phạm vi và thời gian được duyệt.

Ví dụ, để gửi xác nhận đặt lịch qua email, ứng dụng có thể cần địa chỉ email. Không vì vậy mà ứng dụng cũng cần số căn cước, ảnh chân dung, vị trí GPS liên tục hoặc ngày sinh chính xác.

**Tối thiểu hóa không có nghĩa cấm tuyệt đối việc thu thập mọi dữ liệu nhạy cảm.** Có nghiệp vụ thật sự cần dữ liệu có độ nhạy cảm cao. Khi đó cần xác định nhu cầu, xem điều kiện xử lý áp dụng, cân nhắc phương án ít dữ liệu hơn và bảo vệ phù hợp. Không nên tạo quy tắc cứng “mọi dữ liệu nhạy cảm đều không được thu”.

### 1.1. Những quan niệm dễ nhầm

| Nhận định | Vấn đề | Cách hiểu đúng |
|---|---|---|
| “Đã mã hóa nên thu thêm cũng được” | Mã hóa không tạo ra nhu cầu hợp lệ | Chỉ thu dữ liệu cần thiết; mã hóa phần phải thu |
| “Đã xin đồng ý thì thu bao nhiêu cũng được” | Một cơ chế cho phép không xóa yêu cầu về phạm vi/mục đích | Xác định mục đích và điều kiện xử lý; giảm trường không cần |
| “Có thể dùng cho AI sau này” | Mục đích chưa cụ thể, dữ liệu dễ bị dùng lại | Đánh giá mục đích mới khi thật sự phát sinh |
| “Không hiện trên giao diện nên chưa thu” | SDK, gateway hoặc API có thể ghi tự động | Kiểm tra payload và các điểm tiếp nhận thực tế |
| “Thu xong rồi masking là đủ” | Giá trị gốc có thể đã vào log, bộ nhớ và bản sao | Ưu tiên không nhận giá trị không cần |
| “Xóa sau bảy ngày nên thu thêm không sao” | Nguy cơ đã tồn tại trong bảy ngày và ở downstream | Retention bổ trợ nhưng không thay thế giới hạn thu |
| “Không lưu database thì không thu thập” | Dữ liệu có thể qua collector, cache, vendor, trace | Đánh giá cả việc tiếp nhận, truyền và xử lý tạm thời |

## 2. Nhận diện “thông tin nhạy cảm thừa”

Có hai câu hỏi độc lập:

- **Dữ liệu có nhạy cảm không?** Xác định category, classification và tác động có thể xảy ra khi bị tiết lộ hoặc dùng sai.
- **Dữ liệu có thừa không?** Xác định liệu nó có thật sự cần cho mục đích cụ thể, đúng thời điểm và đúng độ chi tiết.

Một dữ liệu có thể **ít nhạy cảm nhưng vẫn thừa**; hoặc **rất nhạy cảm nhưng cần thiết** trong một nghiệp vụ hẹp. Mức phân loại không tự quyết định được phép thu thập.

### 2.1. Những nhóm cần đặc biệt chú ý

| Nhóm dữ liệu | Ví dụ | Câu hỏi trước khi thu |
|---|---|---|
| Thông tin liên hệ | Email, số điện thoại, địa chỉ giao hàng | Có cần nhiều kênh liên hệ hay chỉ một kênh do người dùng chọn? |
| Định danh chính xác | Số giấy tờ, mã định danh, ảnh giấy tờ | Có thể chỉ xác minh kết quả hoặc một thuộc tính cần thiết? |
| Dữ liệu tài chính | Số tài khoản, chi tiết giao dịch, thông tin thanh toán | Có thể dùng payment token/reference từ nhà cung cấp thay cho dữ liệu gốc? |
| Dữ liệu sức khỏe hoặc bối cảnh cá nhân đặc biệt | Tình trạng sức khỏe, nội dung riêng tư | Nghiệp vụ nào thật sự cần, ai có quyền và điều kiện xử lý gì? |
| Vị trí | GPS chính xác, lịch sử di chuyển | Chỉ cần thành phố, vùng hoặc một vị trí tại thời điểm sử dụng? |
| Sinh trắc học/hình ảnh | Ảnh khuôn mặt, mẫu giọng nói | Có thể dùng phương án xác thực không cần thu dữ liệu đó? |
| Thông tin trẻ em hoặc nhóm dễ bị ảnh hưởng | Tuổi, thông tin người giám hộ, thói quen | Có yêu cầu/biện pháp riêng phù hợp bối cảnh và nơi áp dụng? |
| Bí mật kỹ thuật | Mật khẩu, token, API key, private key, OTP | Có thể xác minh hoặc thực hiện thao tác mà không lưu/ghi lại giá trị? |
| Ghi chú tự do và attachment | Chat, ảnh màn hình, PDF, âm thanh | Người dùng có thể tự đưa dữ liệu không cần vào? Làm sao giảm và xử lý? |
| Metadata có thể liên kết | IP, device ID, session/correlation ID | Có cần chính xác đến mức đó hoặc giữ lâu như vậy? |

Đây là **nhóm dữ liệu để đánh giá**, không phải định nghĩa pháp lý thống nhất. Thuộc tính được coi là đặc biệt nhạy cảm và nghĩa vụ cụ thể phụ thuộc luật, ngành, hợp đồng và ngữ cảnh. Vai trò phụ trách privacy/legal cần xác định điều kiện áp dụng; engineering và security phải thực thi các giới hạn đã được duyệt.

### 2.2. Ví dụ phân biệt thừa và cần

| Tính năng | Dữ liệu cần xem xét | Dữ liệu có khả năng thừa | Phương án ít dữ liệu hơn |
|---|---|---|---|
| Gửi xác nhận lịch hẹn qua email | Email và thông tin cuộc hẹn | Giấy tờ định danh, vị trí liên tục | Chỉ thu email ở bước xác nhận |
| Tổng hợp số đơn theo tháng | Tháng, trạng thái đơn hoặc bộ đếm | Email, địa chỉ, nội dung đơn từng người | Tính thống kê phía server |
| Xác nhận đủ tuổi cho một tính năng | Thuộc tính đủ/không đủ tuổi nếu đáp ứng yêu cầu | Ngày sinh chi tiết giữ vô hạn | Xác minh kết quả hoặc khoảng tuổi phù hợp |
| Điều hướng tới điểm hẹn | Vị trí tại thời điểm yêu cầu, nếu cần | Lịch sử vị trí nhiều tháng | Chỉ xử lý vị trí trong phiên |
| Phát hiện lỗi API | Route template, mã lỗi, latency | Request body, token, headers | Structured event theo allowlist |
| Xác thực người dùng | Thông tin cần cho phương án xác thực | Mật khẩu bản rõ được ghi vào log | Dùng xác thực và bảo quản credential đúng chức năng |
| Hỗ trợ khách hàng | Mô tả sự cố và thông tin liên hệ cần thiết | Ảnh màn hình chứa tất cả thông tin tài khoản | Hướng dẫn người dùng che, cắt phần không cần |

Những phương án ít dữ liệu hơn cần được **kiểm tra khả năng đáp ứng nghiệp vụ và điều kiện xử lý**, không chỉ áp dụng theo trực giác. Ví dụ quy trình xác minh danh tính chuyên biệt có thể thực sự cần bằng chứng mạnh; người thiết kế phải làm rõ lý do và thời điểm cần.

## 3. Kiểm tra tính cần thiết trước khi tạo field

Trước khi thêm một trường vào form, API hoặc schema, nhóm sản phẩm và data owner nên lập **hồ sơ nhu cầu** cho từng trường. Bộ câu hỏi dưới đây giúp phân biệt “cần thiết” với “tiện lợi”.

1. **Mục đích được mô tả đủ cụ thể chưa?** “Gửi xác nhận lịch hẹn” rõ hơn “nâng cao trải nghiệm”.
2. **Nếu không thu trường này, chức năng có thực hiện được không?** Cần mô tả trường hợp thất bại thực tế.
3. **Có cách thay thế ít nhạy cảm hơn không?** Dùng cờ đã xác minh, nhóm giá trị, ID tham chiếu hoặc phép tổng hợp.
4. **Có thể giảm độ chi tiết không?** Thành phố thay vì tọa độ, khoảng tuổi thay vì ngày sinh chính xác.
5. **Có cần thu ngay bây giờ không?** Có thể đợi đến bước cần thật sự?
6. **Ai sẽ dùng dữ liệu và trong khoảng nào?** Người nhận có mục đích, quyền và retention phù hợp?
7. **Có điều kiện pháp lý/hợp đồng hoặc quy tắc nghiệp vụ nào đòi hỏi trường này?** Ai xác nhận?
8. **Dữ liệu có thể xuất hiện ở đâu ngoài database?** Log, SDK, gateway, analytics, vendor, backup, test?
9. **Khi nào xóa, ngừng sử dụng hoặc giảm chi tiết?** Có cơ chế kiểm chứng?
10. **Nếu dữ liệu bị lộ, hậu quả là gì và có đáng với lợi ích phải thu không?**

Nếu một trường chỉ có lý do “có thể hữu ích sau này”, đó là tín hiệu cần **loại khỏi phạm vi thu thập hiện tại** hoặc hoãn lại cho tới khi có nhu cầu cụ thể.

### 3.1. Ma trận field–purpose

Một bảng thiết kế trước khi viết code:

| Trường | Mục đích cụ thể | Mức cần thiết | Độ chi tiết cần | Thời điểm thu | Quyết định |
|---|---|---|---|---|---|
| email | Xác nhận lịch qua email | Cần nếu người dùng chọn kênh email | Địa chỉ email hợp lệ | Khi xác nhận | Thu có điều kiện |
| appointment_time | Tạo cuộc hẹn | Bắt buộc | Ngày/giờ phù hợp | Khi đặt lịch | Thu |
| preferred_location | Chọn điểm hẹn | Phụ thuộc loại dịch vụ | Mã điểm hẹn | Khi chọn dịch vụ | Thu khi cần |
| exact_gps | Xác định điểm hẹn cố định | Không cần trong luồng này | Không áp dụng | Không thu | Loại |
| date_of_birth | Đặt lịch thông thường | Chưa có nhu cầu được chứng minh | Không áp dụng | Không thu | Loại |
| identity_document | Đặt lịch thông thường | Chưa có nhu cầu được chứng minh | Không áp dụng | Không thu | Loại |
| free_text_notes | Mô tả yêu cầu đặc biệt | Có thể cần trong trường hợp hẹp | Giới hạn nội dung, hướng dẫn nhập | Khi có nhu cầu | Tùy chọn và rà soát |
| access_token | Xác thực request | Có thể cần tại runtime | Giá trị dùng để kiểm tra quyền | Khi gửi request | Không log, không lưu như dữ liệu biểu mẫu |

**Mức cần thiết không giống độ nhạy cảm.** Một email có thể cần trong luồng thông báo nhưng vẫn phải được phân loại và bảo vệ.

### 3.2. Phương án “không thu” cũng là quyết định thiết kế

Với mỗi trường bị loại, nên ghi lại lý do và **kiểm thử sự vắng mặt**. Nếu chỉ xóa ô nhập khỏi UI nhưng backend vẫn chấp nhận và lưu cột ấy, hệ thống chưa thực sự loại bỏ khả năng thu thập.

## 4. Tối thiểu hóa theo ba trục: trường, chi tiết và thời điểm

Một chiến lược hiệu quả không chỉ giảm số lượng trường.

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Số trường** | Có bắt buộc nhận trường này không? | Bỏ ảnh giấy tờ khỏi form đặt lịch |
| **Độ chi tiết** | Có thể dùng giá trị ít chính xác hơn? | Nhận quận/huyện thay cho GPS chính xác |
| **Thời điểm** | Có cần nhận ngay, hay chỉ khi điều kiện xuất hiện? | Chỉ yêu cầu địa chỉ giao hàng khi chọn giao tận nơi |
| **Phạm vi bản ghi** | Có cần mọi người/mọi giao dịch? | Thống kê theo nhóm thay cho hồ sơ từng người |
| **Tần suất** | Có cần nhận liên tục hay định kỳ? | Chỉ dùng vị trí khi người dùng yêu cầu điều hướng |
| **Thời gian tồn tại** | Có cần lưu sau khi xử lý? | Không giữ bản gốc sau khi trích xuất kết quả cần thiết, nếu không có nghĩa vụ khác |
| **Bên nhận** | Có cần gửi tới mọi service/SDK? | Chỉ dịch vụ thông báo nhận email, không gửi cho công cụ đo latency |

Vì vậy **thu thập ít** còn bao gồm **thu đúng lúc và đúng phạm vi**. Một tính năng có thể cần địa chỉ giao hàng nhưng không cần bắt người dùng nhập địa chỉ trước khi họ chọn hình thức giao hàng.

### 4.1. Progressive collection

*Progressive collection* (thu thập theo từng giai đoạn) chỉ yêu cầu dữ liệu khi người dùng đi đến bước thật sự cần. Chẳng hạn:

- Xem dịch vụ: không cần email.
- Chọn thời gian: cần mã dịch vụ, khung giờ.
- Xác nhận và gửi thông báo: cần kênh liên hệ đã chọn.
- Yêu cầu hóa đơn theo thông tin riêng: chỉ thu trường hóa đơn khi người dùng yêu cầu và có căn cứ thích hợp.

Cách làm này giảm số dữ liệu của những người không hoàn tất quy trình. Tuy nhiên mọi bước vẫn cần mục đích, điều kiện xử lý và chính sách bảo vệ tương ứng.

### 4.2. Thuộc tính suy ra thay vì giá trị gốc

Khi chỉ cần biết một điều kiện được thỏa mãn, có thể cân nhắc **kết quả xác minh** thay vì nhận và giữ dữ liệu gốc. Ví dụ ứng dụng chỉ cần biết một yêu cầu đã qua bước kiểm tra, không cần sao chép tài liệu xác minh vào mọi service.

Dữ liệu “đã xác minh” vẫn có thể mang thông tin nhạy cảm tùy bối cảnh và phải được quản trị. Cần xác định **ai thực hiện kiểm tra, mức tin cậy, thời hạn hiệu lực và rủi ro gian lận**; không biến việc giảm dữ liệu thành bỏ kiểm soát bắt buộc.

## 5. Những nơi dữ liệu bị thu thập ngoài biểu mẫu chính

Khâu collection không chỉ là form HTML. Thông tin có thể tự động đi vào hệ thống qua SDK, API, reverse proxy, middleware, event bus hoặc upload.

~~~mermaid
flowchart TD
    A["Người dùng / thiết bị / đối tác"] --> B["Form và SDK tại client"]
    B --> C["Gateway / CDN / WAF"]
    C --> D["API và validation"]
    D --> E["Dịch vụ nghiệp vụ / database"]
    B -. "Tự động gửi telemetry" .-> F["Analytics / RUM SDK"]
    C -. "Access log" .-> G["Log / trace"]
    D -. "Request/error log" .-> G
    D --> H["Message broker / webhook"]
    E --> I["Warehouse / BI / export"]
    E -. "Sao lưu" .-> J["Backup / snapshot"]
    H --> K["Consumer hoặc vendor"]
    F --> L["Nhà cung cấp analytics"]
    G --> M["Observability collector / vendor"]
~~~

Trong sơ đồ, **mỗi mũi tên là một lần dữ liệu có thể được truyền, tiếp nhận, biến đổi hoặc tạo bản sao**. Một field bị cấm ở database vẫn có thể đã đi qua gateway, log hoặc SDK.

Các điểm cần kiểm kê:

- Form, mobile app, web app, cookie và local storage.
- SDK analytics, session replay, crash reporter, RUM và auto-instrumentation.
- API gateway, WAF, reverse proxy và middleware ghi request.
- HTTP body, query, headers, URL path, upload và webhook.
- Message broker, queue, retry, DLQ, audit, log và trace.
- Search index, BI, feature store, object storage, bản export và backup.
- Môi trường dev/test, CI artifacts và các công cụ chẩn đoán.

**Giảm dữ liệu ở database không đủ** nếu một thành phần trước database đã ghi lại bản gốc.

## 6. Kiểm soát tại frontend và trải nghiệm người dùng

Một form được thiết kế tốt giúp người dùng **không phải cung cấp dữ liệu thừa**.

### 6.1. Thiết kế trường theo mục đích

- Chỉ hiển thị trường cần thiết cho bước hiện tại.
- Không đánh dấu “bắt buộc” những trường không cần để hoàn thành chức năng.
- Không thêm trường “để phục vụ cá nhân hóa tương lai” khi chưa có mục đích rõ ràng.
- Gắn mô tả ngắn giúp người dùng biết vì sao trường được yêu cầu.
- Dùng lựa chọn có cấu trúc khi phù hợp, thay cho ô văn bản tự do không giới hạn.
- Tránh điền tự động những dữ liệu nhạy cảm từ hồ sơ vào kênh khác nếu không thật sự cần.
- Phân biệt lựa chọn cung cấp thêm thông tin tự nguyện với dữ liệu thực sự cần.

**Một ô không bắt buộc vẫn là hoạt động thu thập** nếu người dùng nhập và hệ thống nhận. Cần đánh giá mục đích, giới hạn, lưu trữ và xóa tương tự trường bắt buộc.

### 6.2. Giảm dữ liệu trong ghi chú tự do

Trường mô tả sự cố hoặc ghi chú cuộc hẹn dễ nhận thêm số giấy tờ, thông tin tài chính, mật khẩu hoặc dữ liệu sức khỏe ngoài dự kiến. Có thể:

1. Hướng dẫn không nhập mật khẩu, mã xác thực, số thẻ hoặc thông tin không liên quan.
2. Dùng lựa chọn có cấu trúc trước, chỉ mở ô ghi chú khi thật sự cần.
3. Giới hạn độ dài và loại tệp đính kèm.
4. Cung cấp cơ chế phát hiện, cảnh báo và loại bỏ thông tin ngoài phạm vi theo chính sách.
5. Kiểm soát người xem, masking, log và thời hạn với dữ liệu vẫn phải nhận.

Đừng kỳ vọng chỉ một cảnh báo trên UI ngăn hoàn toàn người dùng nhập thông tin nhạy cảm. **Backend và pipeline xử lý cũng phải có chiến lược**; việc quét nội dung tự do có thể có false positive/negative.

### 6.3. Không nhầm “ẩn trường” với “không thu”

Một field bị ẩn bằng CSS hoặc tắt trên UI vẫn có thể nằm trong request payload, state, analytics event hoặc cache. Cần kiểm tra luồng dữ liệu thực tế, gồm request khi form validation thất bại và request của ứng dụng phiên bản cũ.

## 7. Backend: chỉ tiếp nhận schema đã duyệt

Client không phải ranh giới kiểm soát đáng tin. Một client cũ, app bên thứ ba hoặc request tự tạo có thể gửi thêm field mà frontend mới không hiển thị. Vì vậy **backend phải có data contract rõ ràng và giới hạn field ngay ở ingress**.

Một API đặt lịch tối thiểu có thể mong đợi:

~~~json
{
  "service_id": "demo-service",
  "appointment_time": "2026-12-04T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid"
}
~~~

Request không được duyệt có thể cố thêm:

~~~json
{
  "service_id": "demo-service",
  "appointment_time": "2026-12-04T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid",
  "identity_document_number": "DEMO-NOT-REQUIRED",
  "precise_gps_location": "DEMO-NOT-REQUIRED"
}
~~~

Nếu API không có mục đích đã duyệt cho hai trường cuối, lựa chọn an toàn thường là **từ chối request có trường ngoài schema** hoặc cơ chế loại bỏ được kiểm soát, đi kèm audit metadata về loại vi phạm. Tránh phản chiếu giá trị nhạy cảm trong thông báo lỗi.

### 7.1. Allowlist thay cho mass assignment

Một lỗi thiết kế là nhận JSON bất kỳ rồi map toàn bộ key vào database entity hoặc object nghiệp vụ:

~~~text
# Mẫu nguy cơ: KHÔNG sử dụng
requestJson = parseIncomingRequest()
database.save(mapAllFieldsToEntity(requestJson))
~~~

Một thiết kế tốt hơn:

~~~text
createAppointment(request):
    schema = approvedSchemas.get("create_appointment_v2")

    if request contains unknown field:
        rejectSafely("FIELD_OUTSIDE_COLLECTION_SCOPE")

    validated = validateTypesAndValues(request, schema)

    purpose = purposeRegistry.getApproved("appointment_confirmation")
    if purpose is missing or not processingConditionsSatisfied(validated, purpose):
        rejectSafely("COLLECTION_NOT_AUTHORIZED")

    minimal = {
        service_id: validated.service_id,
        appointment_time: validated.appointment_time,
        contact_channel: validated.contact_channel,
        contact_email: validated.contact_email
            if validated.contact_channel == "email"
    }

    storeOnlyApprovedFields(minimal, purpose)
    emitMetadataOnly("appointment_created", minimal.service_id)
    return safeConfirmation()
~~~

Đây là **pseudocode**. Trong ứng dụng thật, cần xử lý trường null, đồng bộ version, validation, rate limit, ký tự không hợp lệ, kiểm soát quyền và lỗi phân tán. Mục đích và điều kiện xử lý phải được cấu hình từ nguồn đáng tin, không dựa vào chuỗi `purpose=allowed` do client tự gửi.

### 7.2. Không dùng entity trực tiếp làm DTO nhận request

Khi API nhận nguyên object persistence, các field như internal_note, is_admin, verification_state hoặc metadata nhạy cảm có thể vô tình được map từ request ngoài ý muốn. Hãy:

- Dùng DTO/request schema riêng cho từng hành động.
- Dùng **allowlist** trường mà endpoint được phép nhận.
- Tách schema dành cho tạo mới, cập nhật và những bước cần dữ liệu khác nhau.
- Kiểm soát field ở tầng backend, không chỉ ở frontend.
- Kiểm tra những field bị gửi thừa trong JSON nested, form-data, query và file metadata.
- Không serialize toàn bộ request hoặc DTO vào log lỗi.

Từ chối field ngoài schema không xóa nguy cơ nó đã được ghi bởi proxy trước khi tới backend. Do đó phải kết hợp **không gửi từ client** và **không log raw payload ở gateway**.

## 8. Mẫu hợp đồng thu thập theo mục đích

Có thể mô tả chính sách thu thập bằng metadata để nhóm phát triển, security, data owner và privacy/legal cùng kiểm tra.

Ví dụ YAML sau là **schema thiết kế minh họa**, không phải cấu hình của một sản phẩm cụ thể:

~~~yaml
collection_policy_id: APPOINTMENT_CONFIRMATION_V2
asset_id: booking/appointment-request
owner: booking-data-owner
purpose:
  id: appointment_confirmation
  description: Tao lich hen va gui xac nhan qua kenh duoc chon
  approval_ref: PURPOSE-BOOKING-042

sources:
  - web_booking_form
  - mobile_booking_app
collection_stage: booking_confirmation

fields:
  service_id:
    required: true
    category: SERVICE_SELECTION
    rationale: Xac dinh dich vu can dat
  appointment_time:
    required: true
    category: BOOKING_TIME
    rationale: Tao khung gio hen
  contact_channel:
    required: true
    category: CONTACT_PREFERENCE
    allowed_values: [email, phone]
  contact_email:
    required_when: contact_channel_is_email
    category: PERSONAL_CONTACT
    rationale: Gui xac nhan neu chon email
  contact_phone:
    required_when: contact_channel_is_phone
    category: PERSONAL_CONTACT
    rationale: Gui xac nhan neu chon dien thoai

not_collected:
  - date_of_birth
  - identity_document_number
  - continuous_gps_location
  - photo_id_attachment

enforcement:
  unknown_fields: REJECT_WITHOUT_ECHOING_VALUES
  raw_request_log: forbidden
  validate_at_server: true
  client_sdk_allowlist_required: true
  reject_client_purpose_override: true

recipients:
  - booking-service
  - selected-notification-channel
retention_policy_ref: APPOINTMENT_CONTACT_LIFECYCLE_V2
security_review_ref: SECURITY-REVIEW-BOOKING-009

review_triggers:
  - new_field
  - new_purpose
  - new_recipient
  - new_sdk
  - retention_change
~~~

Chính sách phải được **triển khai ở API, SDK và pipeline thực tế**. Một YAML có danh sách `not_collected` không tự đảm bảo các thành phần không nhận dữ liệu đó. Cần liên kết với schema, integration tests và inventory để kiểm tra.

### 8.1. Metadata chính sách nên có những gì?

- `owner`: người chịu trách nhiệm xác định nhu cầu.
- `purpose`: mục đích cụ thể và trạng thái được phê duyệt.
- `fields`: danh sách trường cho phép và điều kiện cần của từng trường.
- `source`: nơi dữ liệu đi vào, cả phía client và đối tác.
- `data_category/classification`: mức độ và loại dữ liệu cần bảo vệ.
- `recipient`: bên xử lý và điểm nhận được duyệt.
- `logging/telemetry`: các điểm không được ghi bản rõ.
- `retention_policy_ref`: vòng đời của dữ liệu đã được phép thu.
- `evidence`: kết quả test, ngày rà soát, schema version.
- `review_triggers`: khi nào phải đánh giá lại.

Không lưu email, ảnh giấy tờ hoặc token thật trong catalog chỉ để chứng minh chính sách. Dùng metadata và dữ liệu test.

## 9. SDK, analytics, telemetry và thu thập ngầm định

Một trang web có thể không có ô nhập thông tin nhạy cảm nhưng vẫn gửi dữ liệu qua:

- Session replay ghi lại nội dung trang hoặc thao tác nhập.
- RUM SDK thu URL đầy đủ, query, device ID hoặc vị trí.
- Auto-instrumentation gửi HTTP headers, trace baggage hoặc exception message.
- Analytics event tự động gửi thuộc tính user, form fields và URL.
- Crash reporting đính kèm runtime context, request payload hoặc memory snapshot.
- Third-party widget thu dữ liệu tương tác trước khi người dùng hoàn thành biểu mẫu.

Do đó, **thu thập tối thiểu phải bao gồm cả công cụ quan sát và các thành phần của bên thứ ba**. Không chỉ xem code của form do nhóm phát triển viết.

### 9.1. Thiết kế telemetry ít dữ liệu

Một sự kiện thống kê lỗi có thể chỉ cần:

~~~json
{
  "event_name": "booking_validation_failed",
  "route_template": "POST /appointments",
  "error_code": "INVALID_TIME_SLOT",
  "duration_ms": 28,
  "request_id": "req-demo-009"
}
~~~

Không cần email, số điện thoại, số giấy tờ, nội dung ghi chú, token hoặc raw request body.

Ngay cả request ID hoặc timestamp có thể liên kết tới một người qua hệ thống khác; cần bảo vệ theo ngữ cảnh. **Mã tham chiếu không mặc nhiên làm dữ liệu vô danh.**

### 9.2. Chặn dữ liệu không cần ở nguồn

Chính sách nên có:

1. Event allowlist và field allowlist cho từng SDK.
2. Không gửi raw URL query, HTTP Authorization/Cookie hoặc request body vào log/trace mặc định.
3. Không đưa user ID/email/session ID vào metric label không cần thiết.
4. Cấu hình hạn chế session replay và thử với dữ liệu giả lập ở form nhạy cảm.
5. Đánh giá nơi SDK gửi dữ liệu, vendor, subprocessor và điều kiện xử lý phù hợp.
6. Kiểm thử lại khi nâng cấp SDK hoặc thêm auto-instrumentation.
7. Bảo vệ buffer, collector error log, retry và DLQ nếu dữ liệu đã tới pipeline.

**Sampling không thay thế việc lọc dữ liệu cấm.** Nếu 1% trace chứa token, vẫn có token trong những trace được giữ.

## 10. File upload, scan, ảnh và dữ liệu phi cấu trúc

Nhiều hệ thống thu thông tin thừa qua tệp đính kèm. Một form chỉ cần ảnh hiện trạng thiết bị nhưng người dùng có thể tải toàn bộ ảnh màn hình có tên, email và thông tin đăng nhập. Một yêu cầu hỗ trợ chỉ cần mô tả lỗi nhưng nhận PDF chứa hồ sơ cá nhân.

Các biện pháp thiết kế:

| Vấn đề | Giải pháp cân nhắc |
|---|---|
| Không có nhu cầu chứng cứ gốc | Bỏ chức năng upload |
| Chỉ cần một phần hình ảnh | Hướng dẫn cắt vùng cần và kiểm tra metadata |
| Chỉ cần một thuộc tính được xác nhận | Dùng kết quả xác minh thay vì lưu bản scan |
| Ghi chú tự do | Thay bằng lựa chọn có cấu trúc hoặc giới hạn phạm vi |
| File chứa nhiều lớp | Xét OCR, thumbnail, metadata, revision, EXIF và nội dung nhúng |
| File không đọc được | Trạng thái UNSCANNED; hạn chế sử dụng/chia sẻ |
| Phát hiện thông tin ngoài mục đích | Có quy trình xử lý, redaction hoặc từ chối có kiểm soát |
| Cần bản dẫn xuất | Tạo file đã giảm dữ liệu, ghi lineage và retention |

**Không được khẳng định file “sạch” chỉ vì regex không tìm thấy email.** Một PDF scan có thể không có text layer, ảnh bị mờ có thể khiến OCR bỏ sót, còn video có thể tiết lộ dữ liệu qua khung hình và lời nói.

### 10.1. Thu thập vô tình không đồng nghĩa được phép dùng tiếp

Nếu người dùng đưa số giấy tờ vào trường ghi chú dù hệ thống không yêu cầu, nhóm hỗ trợ không nên dùng số đó cho mục đích mới chỉ vì đã có. Cần xác định phương án xử lý theo chính sách: loại bỏ, che, hạn chế truy cập, trả lại yêu cầu bổ sung đúng phạm vi hoặc xử lý có kiểm soát nếu có nghĩa vụ giữ hợp lệ.

Tuy nhiên, **không tự động xóa dữ liệu có thể cần cho nghĩa vụ bảo toàn chứng cứ** khi đang có sự cố hoặc tranh chấp; cần theo quy trình với người có thẩm quyền.

## 11. Credential, mật khẩu và bí mật kỹ thuật

Không phải loại dữ liệu nhạy cảm nào cũng xử lý giống nhau.

- **Mật khẩu dùng để xác thực:** nếu phương án xác thực yêu cầu người dùng nhập mật khẩu, backend cần xử lý đúng chức năng, không log hoặc lưu bản rõ; hệ thống lưu giá trị kiểm chứng bằng kỹ thuật password hashing phù hợp.
- **OTP:** có thể cần ở thời điểm xác minh nhưng không được giữ trong log chẩn đoán hoặc gửi sang analytics.
- **API key/access token:** có thể cần để xác thực request, nhưng không đưa vào URL query, log, trace hoặc file export.
- **Private key:** ưu tiên nơi quản lý khóa có kiểm soát, hạn chế xuất giá trị gốc khi nền tảng hỗ trợ.
- **Thông tin tài chính/thanh toán:** tránh nhận những trường thanh toán thô nếu có thể giao việc xử lý cho hệ thống chuyên dụng và chỉ giữ tham chiếu/phản hồi tối thiểu.

Mục tiêu là **giảm số nơi thực sự chạm tới giá trị bí mật**. “Không thu thập thừa” đôi khi đồng nghĩa một dịch vụ không nhận bí mật, mà chỉ nhận một kết quả xử lý hoặc quyền truy cập được cấp thông qua cơ chế phù hợp.

Nếu bí mật thật bị gửi nhầm vào log hoặc bên nhận ngoài, cần xác định phạm vi, chặn tiếp tục phát sinh, xem hiệu lực và xử lý thu hồi/rotation theo quy trình; **xóa dòng log không tự làm token hết hiệu lực**.

## 12. Bên thứ ba, webhook và data sharing

Một đối tác có thể gửi cả đối tượng khách hàng dù API chỉ cần hai trường. Việc đối tác gửi nhiều dữ liệu **không bắt buộc** hệ thống của ta phải ghi nhận, giữ lại hoặc sử dụng toàn bộ.

Với webhook và tích hợp:

1. Công bố schema chỉ chứa những thuộc tính cần cho mục đích.
2. Thỏa thuận phạm vi dữ liệu và bên nhận.
3. Xác minh chữ ký/xác thực nguồn khi áp dụng, rồi validate schema.
4. Không lưu nguyên payload nếu chỉ cần một tập trường con.
5. Giảm raw logging ở gateway, queue, DLQ và retry.
6. Quản lý việc thay schema, thêm field hoặc đổi mục đích.
7. Nếu đối tác gửi sai phạm vi, ghi sự kiện tối thiểu, phối hợp sửa nguồn và xử lý dữ liệu nhận ngoài dự kiến theo chính sách.

**Đừng để chức năng “forward event nguyên trạng” tạo thêm nhiều consumer** có thể nhìn thấy dữ liệu ngoài nhu cầu. Khi bên nhận chỉ cần trạng thái giao hàng, có thể gửi trạng thái và mã tham chiếu phù hợp thay vì chuyển toàn bộ hồ sơ khách hàng.

## 13. Minimization không thay thế các kiểm soát còn lại

Khi một dữ liệu nhạy cảm thật sự cần, hệ thống vẫn phải bảo vệ nó trong toàn bộ vòng đời.

| Kiểm soát | Câu hỏi | Mối quan hệ với collection minimization |
|---|---|---|
| **Collection minimization** | Có cần nhận dữ liệu ngay từ đầu? | Giảm số trường, độ chi tiết, thời điểm và bên nhận |
| **Classification/labeling** | Dữ liệu đã nhận thuộc nhóm và mức nào? | Xác định bảo vệ phù hợp cho phần phải thu |
| **Purpose limitation** | Được dùng vì mục đích nào? | Ngăn dùng lại dữ liệu ngoài phạm vi |
| **Access control** | Ai có quyền xem và thao tác? | Giảm rủi ro truy cập sai |
| **Masking/redaction** | Có thể che/loại phần không cần khi sử dụng hoặc chia sẻ? | Bảo vệ dữ liệu đã tồn tại và bản dẫn xuất |
| **Encryption** | Có được bảo vệ khi lưu và truyền? | Giảm nguy cơ lộ do truy cập trái phép |
| **Retention** | Giữ đến khi nào? | Giới hạn thời gian tồn tại |
| **Deletion** | Khi hết hạn hoặc có yêu cầu hợp lệ, xử lý ở đâu? | Loại bỏ bản sao không còn cần |
| **Audit** | Chứng minh kiểm soát đã vận hành như thế nào? | Ghi metadata quyết định, không sao chép dữ liệu thừa |

**Không thu thập** thường là cách giảm rủi ro tận gốc nhất đối với trường hoàn toàn không cần. Nhưng với dữ liệu cần thiết, phải dùng **nhiều lớp kiểm soát** thay vì kỳ vọng một kỹ thuật giải quyết tất cả.

### 13.1. Không nhầm retention với quyền thu thập

Một trường được xóa trong 24 giờ vẫn là dữ liệu được thu thập và xử lý trong khoảng thời gian đó. Nếu không có nhu cầu nhận trường ấy, TTL ngắn **không làm việc thu thập trở nên cần thiết**.

Ngược lại, một số dữ liệu cần được giữ vì nghĩa vụ cụ thể. Không thể áp dụng nguyên tắc tối thiểu hóa để tùy ý xóa dữ liệu bắt buộc phải bảo toàn; cần xác định phạm vi và thời hạn từ vai trò có thẩm quyền.

## 14. Khi phát hiện dữ liệu nhạy cảm đã bị thu thập thừa

Nhóm phát triển có thể nhận ra API đã lưu số giấy tờ trong nhiều tháng dù chức năng không cần. Lúc đó **chỉ sửa form mới không đủ**.

Một quy trình xử lý:

~~~mermaid
flowchart TD
    A["Phát hiện trường hoặc nguồn thu thập thừa"] --> B["Xác minh field, mục đích, category và phạm vi"]
    B --> C["Ngừng phát sinh mới ở client, API, SDK"]
    C --> D["Khoanh vùng nơi nhận và bản sao"]
    D --> E["Data owner + security + privacy/legal đánh giá"]
    E --> F{"Có căn cứ/ngoại lệ cần giữ?"}
    F -- "Có" --> G["Giới hạn sử dụng và retention theo phạm vi được xác nhận"]
    F -- "Không" --> H["Lập kế hoạch xóa/giảm dữ liệu có kiểm soát"]
    G --> I["Kiểm chứng quyền, log, backup và downstream"]
    H --> I
    I --> J["Cập nhật inventory, policy, tests và bài học"]
~~~

Các bước cụ thể:

1. **Ngăn tiếp tục thu:** xóa field ở UI, siết schema backend và cấu hình SDK/gateway.
2. **Xác định dữ liệu đã nhận:** thời gian, số bản ghi, độ nhạy cảm, người được truy cập và phạm vi sử dụng.
3. **Tìm mọi nơi chứa bản sao:** database, logs, queue, search index, data warehouse, export, vendor, test, snapshot, backup.
4. **Đánh giá nghĩa vụ:** dữ liệu có cần giữ theo yêu cầu khác, đang có điều tra hoặc legal hold không? Ai quyết định?
5. **Giảm quyền trong lúc xử lý:** hạn chế xem/export và ngăn sử dụng tiếp ngoài mục đích.
6. **Thực hiện xóa hoặc chuyển đổi phù hợp** ở những nơi có thể, có retry và bằng chứng.
7. **Xử lý backup/restore:** nêu khoảng tồn tại, chu kỳ backup và cách không đưa dữ liệu đã xóa trở lại hoạt động sau restore.
8. **Rà soát nguy cơ lộ dữ liệu:** nếu có dấu hiệu truy cập sai hoặc gửi đến bên nhận không phù hợp, kích hoạt quy trình ứng phó.
9. **Hậu kiểm:** bổ sung negative tests và schema review để lỗi không tái diễn.

Nếu dữ liệu đã bị truyền cho nhà cung cấp, việc xóa ở hệ thống chính không tự xóa dữ liệu tại bên nhận. Cần xử lý quyền và nghĩa vụ theo quan hệ cụ thể, không chỉ dựa vào một câu “đối tác sẽ tự xóa”.

## 15. Tình huống thực tế: nền tảng đặt lịch

**Bối cảnh:** Một hệ thống đặt lịch có API Spring Boot, ứng dụng web/mobile, PostgreSQL, dịch vụ thông báo, logging, hệ thống phân tích, backup và môi trường staging. Đội sản phẩm muốn biết số cuộc hẹn hoàn tất, gửi thông báo và hỗ trợ khách hàng khi có lỗi.

Bản thiết kế ban đầu yêu cầu họ tên, email, số điện thoại, ngày sinh, số giấy tờ và ảnh chụp chứng minh; SDK cũng bật session replay. Điều đó vượt xa nhu cầu của chức năng đặt lịch thông thường.

### 15.1. Đánh giá theo mục đích

| Mục đích | Dữ liệu cần xem xét | Thông tin không cần cho mục đích này |
|---|---|---|
| Tạo lịch hẹn | Mã dịch vụ, khung giờ, mã người dùng nếu đã đăng nhập | Ảnh giấy tờ, GPS liên tục |
| Gửi xác nhận | Một kênh liên hệ do người dùng chọn | Bắt buộc cả email và điện thoại khi chỉ cần một |
| Chẩn đoán lỗi | Mã lỗi, route template, latency, request ID | Raw request body, ảnh giấy tờ |
| Báo cáo số lịch | Ngày/tuần và bộ đếm tổng hợp | Email, số điện thoại, ghi chú cá nhân |
| Hỗ trợ một yêu cầu đặc biệt | Mô tả thực sự liên quan đến sự cố | Dữ liệu nhạy cảm ngoài phạm vi yêu cầu hỗ trợ |

**Quyết định:** bỏ ngày sinh, số giấy tờ và ảnh khỏi luồng đặt lịch nếu không có nhu cầu được xác nhận; chỉ thu kênh liên hệ cần dùng; cấu hình session replay không ghi dữ liệu form; hạn chế trường tự do; kiểm tra API và log.

### 15.2. Thiết kế lại luồng

Một luồng phù hợp hơn:

1. **Frontend** chỉ hiển thị service, time slot và kênh liên hệ khi xác nhận.
2. **Backend** dùng DTO/request schema allowlist, reject field không khai báo mà không echo giá trị.
3. **Dịch vụ thông báo** chỉ nhận địa chỉ của kênh được chọn và nội dung thông báo cần thiết.
4. **Observability** nhận event có mã lỗi/trace reference, không nhận bản gốc form.
5. **Analytics** nhận số liệu tổng hợp; nhóm nhỏ được đánh giá trước khi chia sẻ.
6. **PostgreSQL** chỉ lưu những trường đã được duyệt; phân quyền và retention theo mục đích.
7. **Backup/test** được kiểm kê; test ưu tiên dữ liệu giả lập, không sao chép production vì tiện.
8. **Owner/security/privacy** rà soát khi thêm field, vendor, SDK hoặc mục đích mới.

### 15.3. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng mong đợi |
|---|---|
| Không còn field bị loại trên form | UI test ở mọi bước |
| API không tiếp nhận field không duyệt | Contract/negative tests cho JSON, form-data và nested object |
| SDK không ghi dữ liệu đầu vào nhạy cảm | Kiểm tra network payload từ client |
| Gateway/log/trace không chứa giá trị thừa | Kiểm thử end-to-end với chuỗi test giả lập |
| Data warehouse chỉ có trường phục vụ báo cáo | Kiểm tra schema và data lineage |
| Bản ghi cũ được đánh giá và xử lý | Ticket purge, evidence, quyết định liên quan |
| Backup và restore có kế hoạch | Lịch vòng quay và test áp dụng lại deletion |
| Thay đổi mới có review | Pull request/schema gate, owner, approval và test |

## 16. Kiểm thử hệ thống không thu thập thừa

**Chỉ kiểm tra “field không có trong giao diện” là chưa đủ.** Cần thử cả request tự tạo, bản ứng dụng cũ, SDK, lỗi và các điểm nhận downstream.

| Kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Trường ngoài schema | Gửi `identity_document_number` trong JSON | Bị từ chối/không thu, không echo giá trị |
| Field nested | Gửi `extra_sensitive_field` trong object lồng | Không bị chấp nhận ngầm |
| Mass assignment | Gửi `is_admin` hoặc `verification_state` | Không map vào entity/DB |
| Kênh liên hệ | Chọn email và gửi thêm số điện thoại | Backend thực thi điều kiện field theo purpose |
| Progressive collection | Bỏ luồng trước khi xác nhận | Không tự thu trường chỉ cần ở bước sau |
| Raw URL query | Gửi URL có token test giả | Không xuất hiện trong gateway/access log |
| Authorization header | Gửi Bearer DEMO_ONLY | Không vào application log, trace, collector |
| Lỗi validation | Gửi payload có dữ liệu nhạy cảm giả lập | Error response/log không phản chiếu giá trị |
| Exception từ thư viện | Gây lỗi chứa tham số thử | Chỉ ghi error code/operation, không raw payload |
| Session replay | Điền form với chuỗi test nhận diện | Không thu nội dung form nhạy cảm |
| Analytics SDK | Gửi form event và user properties | Chỉ có field được allowlist |
| Crash reporter | Gây lỗi từ màn hình đặt lịch | Không kèm form body hoặc credential |
| Metric label | Gửi nhiều account ID giả | Không tạo label theo user ID/email |
| File upload | Tải ảnh/PDF có trường test không cần | Có giới hạn, cảnh báo, từ chối hoặc xử lý phù hợp |
| Webhook từ vendor | Thêm field ngoài hợp đồng | Không lưu/forward field mới |
| Queue/DLQ | Gây lỗi xử lý event | Không ghi raw thông tin bị loại trong đường retry |
| Warehouse | Tạo báo cáo số lịch | Không đưa email/ghi chú sang dataset chỉ số |
| Export | Đòi thêm trường nhạy cảm cho analytics | Bị chặn vì sai purpose/field scope |
| Staging/test | Dựng môi trường mới | Không sao chép dữ liệu thừa production |
| Retention | Bản thu thừa cũ tới hạn xử lý | Có xóa/retry/bằng chứng trong phạm vi |
| Backup restore | Phục hồi bản snapshot chứa field cũ | Ngăn tái sử dụng, áp lại deletion và schema mới |
| SDK upgrade | Nâng phiên bản analytics/RUM | Không tự phát sinh trường hoặc kênh thu mới |

Nên dùng **canary strings giả lập** dễ nhận biết trong môi trường thử và kiểm tra tại **điểm tiếp nhận cuối**, không chỉ trong mock của frontend. Không dùng giấy tờ, credential hoặc thông tin cá nhân thật để kiểm tra tính năng.

### 16.1. Đo lường và giám sát

Một số chỉ số có ích:

- Tỷ lệ field có `purpose_id`, owner, rationale và trạng thái phê duyệt.
- Số trường không cần đã loại khỏi form/API/SDK trong từng phiên bản.
- Tỷ lệ endpoint có strict collection schema và negative tests.
- Số request bị chặn do chứa field ngoài phạm vi; không ghi payload.
- Tỷ lệ SDK và integration đã được kiểm tra dữ liệu phát đi.
- Số bản copy không có data map/retention hoặc chứa field đã bị loại.
- Số lần canary thử xuất hiện trong log/trace/backend không được phép.
- Thời gian từ phát hiện dữ liệu thừa đến khi ngừng thu và xử lý tồn tại cũ.
- Tỷ lệ thay đổi mục đích/field/recipient kích hoạt review.
- Tỷ lệ yêu cầu xóa/retention được kiểm chứng ở bản sao liên quan.

Không dùng “số trường của biểu mẫu giảm” làm chỉ số duy nhất. Có thể giảm form nhưng tăng tracking SDK; cần đo **tổng phạm vi dữ liệu hệ thống thực sự tiếp nhận và truyền đi**.

## 17. Trách nhiệm quản trị và phê duyệt thay đổi

| Vai trò | Trách nhiệm |
|---|---|
| **Product/business owner** | Mô tả kết quả nghiệp vụ và giải thích trường nào cần thiết |
| **Data owner** | Xác nhận mục đích, phạm vi trường, nguồn, bên nhận và vòng đời |
| **Privacy/legal/compliance** | Xác định các điều kiện và nghĩa vụ áp dụng theo bối cảnh |
| **Security owner** | Đánh giá rủi ro từ dữ liệu nhạy cảm, điểm thu, bản sao và kiểm soát |
| **Engineering** | Thiết kế schema, validation, DTO, API, pipeline, retention và test |
| **Analytics/observability owner** | Chỉ thu signal cần, cấu hình SDK, tránh payload nhạy cảm và giới hạn vendor |
| **Data steward/catalog owner** | Duy trì field–purpose inventory, classification, lineage và lịch sử thay đổi |

### 17.1. Khi nào phải đánh giá lại việc thu thập?

- Thêm field hoặc đổi trường từ tùy chọn thành bắt buộc.
- Thêm SDK, session replay, crash reporter, analytics platform.
- Thêm API, webhook, file upload hoặc nguồn dữ liệu từ vendor.
- Đổi mục đích dùng dữ liệu hoặc nhóm người nhận.
- Chuyển một tập dữ liệu sang AI/ML, data warehouse hoặc một bên mới.
- Đổi độ chi tiết, tần suất thu hoặc thời điểm yêu cầu.
- Thay chính sách retention, xóa, backup hoặc test.
- Có phát hiện dữ liệu nhạy cảm thừa trong log, ticket hoặc bản sao.
- Thay đổi schema làm các client cũ tiếp tục gửi field không còn được phép.

Với những thay đổi quan trọng, pull request nên có **bảng thay đổi field–purpose**, tác động privacy/security, kiểm thử và reviewer. Phê duyệt một schema không thay thế kiểm tra dữ liệu thật sự do SDK và client phát đi.

## 18. Sai lầm thường gặp

1. **Thu trước để dành.** Chưa có mục đích cụ thể hoặc thời điểm cần thực tế.
2. **Chỉ đếm số field mà không xét độ chi tiết, tần suất, thời điểm và người nhận.**
3. **Dùng mã hóa để biện minh cho thu thập thừa.** Mã hóa bảo vệ, không tạo nhu cầu.
4. **Cho rằng field tùy chọn không cần quản trị.** Người dùng vẫn có thể gửi thông tin nhạy cảm.
5. **Bỏ field ở frontend nhưng backend tiếp tục chấp nhận và lưu.**
6. **Bind trực tiếp request vào entity.** Có nguy cơ mass assignment và nhận field ngoài scope.
7. **Đưa raw request vào log khi validation thất bại.** Dữ liệu bị từ chối vẫn có thể bị ghi.
8. **Quên SDK, RUM, session replay và crash reporter.** Thu thập diễn ra ngoài form chính.
9. **Không kiểm tra gateway, proxy, WAF và collector.** Dữ liệu có thể được ghi trước API validation.
10. **Đồng nhất hashing với anonymization.** Dữ liệu vẫn có thể liên kết hoặc bị đoán.
11. **Dùng “AI sau này” làm mục đích thu thập.** Không đánh giá nhu cầu cụ thể.
12. **Cho rằng dữ liệu do đối tác gửi thêm thì được quyền dùng.**
13. **Bật upload không giới hạn cho mục đích đơn giản.** Tài liệu chứa nhiều lớp dữ liệu ngoài dự kiến.
14. **Chỉ xử lý dữ liệu mới, bỏ tồn tại cũ.** Bản thừa vẫn nằm trong backup, export và BI.
15. **Tự động xóa khi không rõ nghĩa vụ giữ.** Có thể ảnh hưởng chứng cứ hoặc yêu cầu có hiệu lực.
16. **Chỉ kiểm tra chức năng nghiệp vụ thành công.** Không có negative tests cho field bị cấm.
17. **Không phân biệt nhãn dữ liệu với quyền thu thập.** Dữ liệu SECRET vẫn phải chứng minh tính cần thiết.
18. **Không đo thay đổi schema/SDK.** Phạm vi thu thập âm thầm mở rộng.
19. **Dùng hệ thống test làm nơi lưu bản thô tiện lợi.** Tạo thêm bản sao và quyền không cần.
20. **Không kiểm tra nội dung tự do.** Người dùng có thể nhập thông tin ngoài phạm vi dù không có trường riêng.

## 19. Bài tập thực hành: bỏ dữ liệu nhạy cảm thừa trước khi release

**Bối cảnh:** Một ứng dụng đặt lịch khám dịch vụ thông thường triển khai web, mobile, API Spring Boot, message broker, hệ thống thông báo, analytics, logging và backup. Thiết kế hiện tại có các trường:

- `full_name`, `email`, `phone_number`.
- `appointment_time`, `service_id`, `appointment_location`.
- `date_of_birth`, `identity_document_number`.
- `exact_gps_location`, `free_text_notes`, `photo_attachment`.
- `payment_token_reference`, `request_id`.

Nhóm sản phẩm muốn: đặt lịch, gửi xác nhận, hiển thị số lịch hoàn tất theo tháng và xử lý ticket khi có lỗi. Một SDK analytics tự động thu URL, thao tác form và user properties; API hiện cho phép thêm field tùy ý; gateway có thể log request query.

**Yêu cầu:**

1. Lập danh sách **purpose riêng** cho từng chức năng. Với mỗi purpose, chỉ ra những field cần thiết, tùy chọn có điều kiện và không cần.
2. Đánh giá category và mức nhạy cảm sơ bộ của các trường; giải thích vì sao **sensitivity không tự quyết định necessity**.
3. Thiết kế bảng field–purpose có owner, rationale, thời điểm thu, độ chi tiết, người nhận và retention reference.
4. Đề xuất flow **progressive collection**: chỉ hỏi liên hệ khi cần gửi xác nhận, không thu chứng cứ không cần ở bước khám phá dịch vụ.
5. Thiết kế DTO/schema API không chấp nhận `date_of_birth`, `identity_document_number` hoặc GPS chính xác khi mục đích không yêu cầu.
6. Viết pseudocode xử lý unknown fields an toàn và không phản chiếu giá trị trong error response hoặc log.
7. Nêu cách kiểm tra SDK analytics/RUM/session replay, proxy và crash reporter có thu thập tự động hay không.
8. Đề xuất cách tạo báo cáo monthly count mà không truyền danh tính người dùng cho bên phân tích; xét nguy cơ nhóm nhỏ.
9. Thiết kế phương án nếu người dùng nhập số giấy tờ vào `free_text_notes` hoặc gửi ảnh chứa thông tin ngoài mục đích.
10. Lập kế hoạch xử lý dữ liệu thừa **đã được thu trước đây**, gồm log, queue, vendor, warehouse, export, staging và backup.
11. Viết ít nhất mười negative/integration tests, gồm field nested, mass assignment, query string, log validation, SDK, webhook, DLQ và restore.
12. Đề xuất dashboard đo số trường thừa bị chặn, tỷ lệ schema được duyệt, lỗi retention và thời gian khắc phục.

**Gợi ý hướng giải:** Không cần tự động thu ảnh giấy tờ hay ngày sinh chính xác chỉ để đặt một cuộc hẹn thông thường; nhưng các bước nghiệp vụ đặc thù có thể có yêu cầu riêng và phải được xem xét trong đúng ngữ cảnh. Email hoặc điện thoại có thể thu theo kênh liên hệ người dùng chọn. Dashboard tháng nên nhận dữ liệu tổng hợp. API phải từ chối hoặc xử lý an toàn field ngoài contract; không để dữ liệu đó đi vào log hoặc pipeline phụ. Nếu đã thu thừa, cần ngừng phát sinh, xác minh nghĩa vụ và xử lý bản sao trong toàn bộ vòng đời.

**Ghi nhớ:** *Không thu thập thông tin nhạy cảm thừa* là nguyên tắc giảm dữ liệu ngay từ khâu thiết kế: **chỉ nhận trường cần thiết cho một mục đích cụ thể, ở độ chi tiết và thời điểm cần thiết, tới đúng bên xử lý**. Tối thiểu hóa phải áp dụng đồng thời tại form, API, SDK, gateway, upload, logging và tích hợp; không thể chỉ ẩn một field trong UI hoặc mã hóa dữ liệu sau khi đã nhận. Với phần dữ liệu thật sự cần, tiếp tục áp dụng phân loại, purpose limitation, quyền, masking, retention, xóa và kiểm thử các bản sao.
