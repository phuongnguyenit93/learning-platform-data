# Xử lý sự cố lộ dữ liệu trong log

> **Chương:** Thực hành theo tình huống  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Nhận diện log, trace, crash report và bản ghi giám sát là những nơi có thể chứa dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
2. Xác minh cảnh báo lộ dữ liệu trong log mà không tạo thêm bản sao không cần thiết.
3. Cô lập nguồn phát sinh, xác định phạm vi và đường lan truyền tới log collector, APM, SIEM, cảnh báo, ticket và nhà cung cấp.
4. Đánh giá tác động đối với cá nhân, chọn biện pháp ứng phó phù hợp và phối hợp Privacy, Security, Engineering, Legal cùng vendor owner.
5. Khắc phục nguyên nhân ở nguồn phát sinh, xử lý dữ liệu đã lưu theo chính sách và kiểm thử để ngăn tái diễn.
6. Ghi nhận quyết định, bằng chứng, nghĩa vụ thông báo và bài học cải tiến trong quy trình Privacy by Design.

## 1. Tình huống

Bạn là thành viên nhóm ứng phó sự cố của một nền tảng dịch vụ trực tuyến. Đội hỗ trợ khách hàng vừa chuyển một ticket cho Security: trong trang quản trị log, họ nhìn thấy một số dòng request có email, số điện thoại và access token. Một dòng khác dường như chứa thông tin sức khỏe do khách hàng nhập vào phần ghi chú tự do.

Log được tạo bởi ứng dụng backend, chuyển qua agent giám sát tới hệ thống APM tập trung. Một phần cảnh báo lỗi được gửi vào kênh chat vận hành. Nhà cung cấp APM có thể lưu log và bản trace theo cấu hình tài khoản của tổ chức.

Thông tin ban đầu:

- Phát hiện lúc 09:20 ngày làm việc hiện tại; chưa rõ lỗi bắt đầu từ khi nào.
- Một bản phát hành gần đây bổ sung middleware ghi request/response khi có lỗi để hỗ trợ debug.
- Không có bằng chứng ban đầu cho thấy kẻ tấn công đã truy cập hệ thống log.
- Nhân viên hỗ trợ và một số kỹ sư có quyền đọc dashboard; chưa xác định chính xác ai đã xem hoặc export.
- Log có thể được lưu ở nhiều hệ thống và có bản sao trong alert/ticket.

**Nhiệm vụ:** điều phối ứng phó từ lúc phát hiện đến khi xác minh khắc phục. Không vội kết luận sự cố “chỉ là log nội bộ” hoặc “chưa bị tải nên không có rủi ro”. Việc dữ liệu cá nhân đã được ghi vào một hệ thống không cần thiết và có thêm người/quy trình truy cập cũng là vấn đề quyền riêng tư cần đánh giá.

## 2. Hiểu sự cố và dữ liệu bị lộ

### 2.1. Log không phải lúc nào cũng vô hại

| Nhóm dữ liệu | Ví dụ xuất hiện trong log | Rủi ro |
| --- | --- | --- |
| Định danh | Email, số điện thoại, tên, mã khách hàng | Nhận diện và liên hệ ngoài ý muốn |
| Bí mật xác thực | Access token, refresh token, API key, cookie phiên | Chiếm quyền tài khoản hoặc gọi API dưới danh nghĩa người dùng |
| Dữ liệu giao dịch | Mã đơn, địa chỉ giao hàng, chi tiết thanh toán | Gian lận, theo dõi hoặc lộ thói quen |
| Dữ liệu nhạy cảm | Nội dung sức khỏe, ghi chú tư vấn, giấy tờ | Kỳ thị, tổn hại tinh thần hoặc hậu quả nghiêm trọng hơn |
| Dữ liệu hành vi | URL, truy vấn tìm kiếm, lịch sử thao tác, vị trí | Lập hồ sơ, suy luận và theo dõi |
| Định danh kỹ thuật | IP, device ID, session ID, trace ID | Liên kết các sự kiện và tái nhận diện trong bối cảnh phù hợp |

Một trace ID đơn lẻ có thể không trực tiếp nhận diện một người, nhưng khi nối với bảng sự kiện, user ID hoặc dữ liệu ở hệ thống khác, nó có thể giúp truy xuất hoạt động của cá nhân.

### 2.2. Vì sao đây là vấn đề quyền riêng tư?

Tách ba câu hỏi:

1. **Dữ liệu nào đã được ghi?** Ví dụ request body có email, token và ghi chú sức khỏe.
2. **Ai và hệ thống nào có thể tiếp cận?** Ứng dụng, agent, APM, SIEM, chat alert, ticket, nhân viên hỗ trợ, kỹ sư và nhà cung cấp.
3. **Cá nhân có thể chịu hậu quả gì?** Mất quyền kiểm soát, lộ thông tin riêng tư, bị truy cập tài khoản, bị quấy rối hoặc bị suy luận tình trạng sức khỏe.

Không cần chứng minh đã có kẻ tấn công để nhận diện rủi ro. Ngược lại, chỉ thấy một trường nhạy cảm trong log cũng chưa đủ để khẳng định mọi người dùng đều bị ảnh hưởng. Cần xác minh phạm vi, khoảng thời gian, quyền truy cập, khả năng đọc dữ liệu và các bản sao.

## 3. Kích hoạt ứng phó và phân công vai trò

Ngay khi nhận cảnh báo có dữ liệu cá nhân trong log, hãy mở hồ sơ sự cố và kích hoạt đầu mối phù hợp theo playbook của tổ chức.

| Vai trò | Việc cần làm |
| --- | --- |
| Incident Commander | Ghi mã sự cố, điều phối, phân công, xác lập mức ưu tiên và lưu quyết định |
| Security / Incident Response | Xác minh dấu hiệu, rà audit log, cô lập truy cập, bảo toàn bằng chứng |
| Engineering / SRE | Tắt nguồn ghi payload, sửa middleware/agent, rà các service và phiên bản liên quan |
| Privacy / DPO hoặc đầu mối dữ liệu | Xác định loại dữ liệu, cá nhân bị ảnh hưởng, rủi ro quyền riêng tư và quyền của họ |
| Legal / Compliance | Xác định pháp luật, hợp đồng, thời hạn và đối tượng cần thông báo |
| APM/vendor owner | Liên hệ nhà cung cấp, kiểm tra nơi lưu, quyền truy cập, bản sao và hỗ trợ xóa |
| Customer support / Communications | Chuẩn bị kênh hỗ trợ và thông tin thống nhất nếu cần liên hệ người dùng |

Nhân viên phát hiện không nên tự tải toàn bộ log về máy cá nhân để gửi cho đội Security. Họ cần ghi mã tham chiếu, thời điểm, dashboard/nguồn và mô tả ngắn đã tránh PII; bằng chứng chi tiết đi qua kho được phân quyền.

## 4. Phản ứng ban đầu: ngăn phát sinh thêm dữ liệu

Thứ tự ưu tiên là dừng việc ghi dữ liệu không cần thiết và ngăn bản sao mới tiếp tục lan truyền, đồng thời giữ lại bằng chứng đủ để điều tra.

### 4.1. Hành động containment

1. Xác định dịch vụ, phiên bản và middleware vừa thay đổi.
2. Tắt capture request/response body hoặc cấu hình debug gây lộ dữ liệu; nếu không thể sửa ngay, rollback hoặc áp dụng hotfix an toàn.
3. Thu hồi/rotate access token, refresh token hoặc credential có khả năng đã xuất hiện trong log; đánh giá phạm vi theo loại bí mật.
4. Tạm dừng export/forward không cần thiết tới chat, email hoặc hệ thống khác; giới hạn quyền dashboard trong thời gian điều tra.
5. Tạm thời giới hạn truy cập log nhạy cảm theo vai trò và nguyên tắc cần biết.
6. Ghi mốc thời gian và người thực hiện từng hành động; bảo toàn cấu hình, audit trail và metadata cần thiết trước/sau thay đổi.

Không xóa toàn bộ log hoặc tắt mọi hệ thống giám sát một cách thiếu kiểm soát. Làm vậy có thể phá hủy chứng cứ, giảm khả năng phát hiện xâm nhập và ảnh hưởng vận hành. Hãy tách log cần giữ phục vụ điều tra khỏi bản sao vận hành không còn cần thiết, theo quyết định có thẩm quyền.

### 4.2. Cây quyết định ban đầu

~~~mermaid
flowchart TD
    A["Cảnh báo dữ liệu trong log"] --> B["Xác nhận có dữ liệu cá nhân/bí mật?"]
    B -->|"Chưa rõ"| C["Giới hạn truy cập, kiểm tra mẫu tối thiểu"]
    B -->|"Có"| D["Ngăn ghi và chuyển tiếp tiếp diễn"]
    C --> D
    D --> E["Token/credential có bị lộ?"]
    E -->|"Có hoặc chưa loại trừ"| F["Đánh giá và rotate/revoke có kiểm soát"]
    E -->|"Không"| G["Đánh giá dữ liệu, cá nhân và bản sao"]
    F --> G
    G --> H["Phạm vi, hậu quả và nghĩa vụ"]
    H --> I["Khắc phục, xử lý bản sao, thông báo nếu cần"]
~~~

## 5. Xác minh phạm vi mà không làm lộ thêm

### 5.1. Câu hỏi điều tra

| Câu hỏi | Nguồn kiểm tra |
| --- | --- |
| Bản phát hành nào bật ghi payload? | Release history, config diff, feature flag và change ticket |
| Dịch vụ/endpoint nào ghi dữ liệu? | Danh sách service, middleware, API gateway, proxy và agent |
| Loại dữ liệu nào xuất hiện? | Schema, field name, canary test và mẫu đã che |
| Khoảng thời gian nào bị ảnh hưởng? | Deployment time, log metadata và mốc phát hiện đầu tiên |
| Có bao nhiêu tài khoản/người liên quan? | Thống kê theo mã tham chiếu hoặc truy vấn giới hạn |
| Ai có thể đọc hoặc export? | IAM/RBAC, group membership, audit log và vendor access |
| Log đã đi đâu? | Collector, APM, SIEM, data lake, alert, chat, ticket, backup |
| Có lượt xem/tải bất thường không? | Audit trail, export history, API access và cảnh báo |
| Token còn hiệu lực không? | Loại token, thời hạn, trạng thái revoke và log sử dụng sau lộ |

### 5.2. Dùng truy vấn giới hạn

Không sao chép raw log vào một file mới chỉ để đếm. Ưu tiên truy vấn được phê duyệt trên hệ thống nguồn, chỉ trả về số lượng và metadata:

~~~sql
-- Ví dụ minh họa; điều chỉnh schema và quyền theo hệ thống thực tế.
-- Không SELECT raw request_body hoặc response_body vào báo cáo.
SELECT
    service_name,
    environment,
    DATE_TRUNC('hour', event_time) AS hour_bucket,
    COUNT(*) AS event_count
FROM application_log_index
WHERE event_time >= :suspected_start
  AND event_time < :containment_time
  AND payload_capture_enabled = TRUE
GROUP BY service_name, environment, DATE_TRUNC('hour', event_time)
ORDER BY hour_bucket;
~~~

Nếu cần xác định có field nhạy cảm, hãy dùng chỉ dấu cấu trúc, DLP detector hoặc truy vấn có masking trong môi trường kiểm soát. Chỉ mở một lượng mẫu tối thiểu khi thật cần, ghi lại ai được xem và không dùng nội dung bản rõ làm minh họa trong báo cáo phổ thông.

### 5.3. Xây dựng bản đồ lan truyền

~~~mermaid
flowchart LR
    A["API request/response"] --> B["Application logger"]
    B --> C["Log agent / collector"]
    C --> D["APM / log platform"]
    C --> E["SIEM"]
    D --> F["Dashboard / export"]
    E --> G["Security alert"]
    G --> H["Chat / email"]
    F --> I["Ticket / attachment"]
    D --> J["Backup / archive"]
    F --> K["Vendor support access"]
~~~

Với từng đích, ghi loại dữ liệu, khoảng thời gian, quyền truy cập, khả năng export, retention và chủ sở hữu. Đừng mặc định hệ thống tập trung là nơi duy nhất giữ dữ liệu. Một alert được copy vào ticket có thể tồn tại lâu hơn log nguồn.

## 6. Bài tập phân loại phạm vi

Giả sử nhóm điều tra đã xác minh:

- Middleware đã ghi request body khi API trả lỗi.
- Một số request có email và số điện thoại; một số có trường ghi chú tự do.
- Header Authorization xuất hiện trong một định dạng log cũ.
- Collector chuyển dữ liệu tới APM và SIEM; alert có thể trích một phần thông điệp lỗi vào chat.
- APM retention được cấu hình theo tài khoản; nhóm chưa có bằng chứng về thời hạn thực tế của archive.
- Chưa tìm thấy dấu hiệu export bất thường, nhưng audit log của một phần dashboard không đầy đủ.

### 6.1. Nhận định nào được phép?

| Nhận định | Đánh giá | Lý do |
| --- | --- | --- |
| “Ứng dụng đã ghi dữ liệu cá nhân vào log” | Đã có cơ sở | Email/số điện thoại xuất hiện trong mẫu xác minh |
| “Mọi dữ liệu của mọi khách hàng đều đã lộ” | Chưa đủ cơ sở | Chưa xác định population, thời gian và endpoint |
| “Không có ai xem log vì chưa thấy export” | Không thể kết luận | Xem dashboard không nhất thiết tạo export; audit log còn thiếu |
| “Token có thể cần rotate/revoke” | Cần đánh giá và hành động thận trọng | Header Authorization đã xuất hiện trong định dạng cũ |
| “APM đã xóa mọi bản sao sau khi tắt logger” | Không có căn cứ | Cần kiểm tra dữ liệu lịch sử, archive, export và vendor |
| “Đây chỉ là lỗi kỹ thuật, không liên quan privacy” | Sai | Dữ liệu cá nhân bị ghi và mở rộng đường truy cập |

### 6.2. Phân biệt sự thật, giả định và câu hỏi mở

- **Đã xác nhận:** có request body ghi email và số điện thoại trong khoảng thời gian đã tái hiện; collector chuyển dữ liệu tới APM.
- **Đang đánh giá:** số lượng người, thời điểm bắt đầu, ai đã xem, token có bị dùng lại, dữ liệu có trong backup hay không.
- **Chưa được chứng minh:** có truy cập trái phép hoặc dữ liệu đã bị sử dụng để gây hại.

Cách ghi này giúp đội phản ứng vừa hành động nhanh vừa tránh phóng đại hoặc giảm nhẹ sự cố.

## 7. Đánh giá tác động đối với cá nhân

Không đánh giá mức độ chỉ bằng số dòng log. Một dòng chứa token còn hiệu lực hoặc ghi chú sức khỏe có thể gây tác động lớn hơn nhiều dòng log kỹ thuật không định danh.

### 7.1. Các yếu tố cần xem xét

| Yếu tố | Câu hỏi |
| --- | --- |
| Loại dữ liệu | Có identifier, credential, dữ liệu nhạy cảm, vị trí hoặc nội dung riêng tư không? |
| Khả năng sử dụng | Token còn hiệu lực? Email/điện thoại có thể bị dùng để lừa đảo? |
| Người bị ảnh hưởng | Người trưởng thành, trẻ em, nhóm dễ bị tổn hại hay người có nguy cơ an toàn? |
| Người có thể truy cập | Chỉ nhóm vận hành hạn chế hay nhiều nhân viên/vendor có quyền? |
| Thời gian phơi lộ | Vài phút hay nhiều tháng? Có nằm trong backup/archive? |
| Khả năng kết hợp | Log có trace ID, IP, user ID hay nội dung để liên kết hồ sơ không? |
| Hậu quả | Chiếm tài khoản, gian lận, quấy rối, kỳ thị, lộ tình trạng sức khỏe hoặc mất quyền kiểm soát? |
| Biện pháp đã thực hiện | Logger đã tắt, token đã revoke, quyền đã hạn chế, bản sao đã xử lý tới đâu? |

### 7.2. Phân loại ưu tiên nội bộ

| Mức | Dấu hiệu tham khảo | Cách phản ứng |
| --- | --- | --- |
| Khẩn cấp | Token đặc quyền còn dùng được; dữ liệu sức khỏe/vị trí của nhóm dễ bị tổn hại bị chia sẻ rộng; có dấu hiệu truy cập trái phép | Incident response ngay, cô lập, đánh giá nguy cơ gây hại và phối hợp người có thẩm quyền |
| Cao | PII hoặc dữ liệu nhạy cảm được đẩy tới vendor/nhóm có quyền rộng, thời gian lưu chưa rõ | Xác định phạm vi, quyền, bên nhận, xử lý bản sao và đánh giá thông báo |
| Trung bình | Dữ liệu định danh bị ghi trong kho nội bộ có quyền hạn chế và đã ngăn tiếp diễn | Xác minh truy cập, retention, xử lý dữ liệu lịch sử và cải tiến kiểm soát |
| Chưa xác định | Thiếu bằng chứng về field, thời gian hoặc đích nhận | Giữ ưu tiên điều tra phù hợp, thu thập bằng chứng giới hạn và nâng mức khi có tín hiệu mới |

Đây là thang phân luồng nội bộ, không phải ngưỡng pháp lý. Privacy/Legal cần xác định nghĩa vụ theo pháp luật, khu vực, loại dữ liệu, vai trò tổ chức và hợp đồng liên quan.

## 8. Xử lý token và thông tin xác thực đã bị ghi

Nếu log chứa access token, session cookie hoặc API key, phải coi đó là một khả năng lộ bí mật xác thực cho đến khi xác minh được phạm vi.

1. Xác định token thuộc hệ thống nào, quyền hạn, thời hạn và khả năng refresh.
2. Thu hồi hoặc rotate theo quy trình; tránh làm gián đoạn dịch vụ thiết yếu ngoài mức cần thiết.
3. Kiểm tra audit trail xem token có được sử dụng sau thời điểm nghi lộ hay không.
4. Xử lý bản sao token theo quy trình ở log, APM, alert, ticket và vendor.
5. Chặn middleware/formatter ghi lại header xác thực trong mọi nhánh lỗi và retry.
6. Thử lại bằng token giả đã hết hiệu lực để xác minh không có đường phát sinh mới.

Không paste token thật vào ticket, lệnh shell, prompt AI hoặc báo cáo để tiện phân tích. Nếu cần đối chiếu, dùng fingerprint/identifier an toàn đã được phê duyệt và kho bí mật hạn chế quyền.

## 9. Liên hệ nhà cung cấp và xử lý bản sao

Sau containment, xác định mọi hệ thống nhận log và trách nhiệm của từng bên:

| Nơi lưu/chuyển tiếp | Hành động cần xác minh |
| --- | --- |
| Log index chính | Xác định khoảng thời gian, quyền đọc, khả năng masking/xóa theo record |
| APM/vendor | Hỏi rõ ingestion, retention, archive, export, support access và deletion workflow |
| SIEM | Kiểm tra event bản sao, rule alert và quyền truy vấn |
| Chat/email | Xác định message, thread, attachment, retention và khả năng thu hồi |
| Ticket/support | Kiểm tra trích dẫn, ảnh chụp, attachment và người được chia sẻ |
| Backup/archive | Xác định lifecycle, legal hold và cách tránh dữ liệu quay lại sau restore |

Yêu cầu vendor cung cấp thông tin qua đầu mối bảo mật/hợp đồng: dữ liệu và khoảng thời gian nhận, nơi lưu, bên phụ liên quan, ai có thể truy cập, việc export và cách hạn chế/xóa. Ghi lại phản hồi và bằng chứng. Một lời xác nhận chung “đã xử lý” không đủ để chứng minh mọi bản sao đã biến mất.

**Xóa có kiểm soát:** trước khi xóa chứng cứ quan trọng, xác định nhu cầu bảo toàn phục vụ điều tra hoặc nghĩa vụ hợp lệ. Có thể cô lập bản evidence tối thiểu trong kho hạn chế quyền, đồng thời xử lý các bản sao vận hành không còn cần theo chính sách. Ghi rõ ngoại lệ, người phê duyệt và thời hạn.

## 10. Đánh giá nghĩa vụ thông báo và hỗ trợ người bị ảnh hưởng

Không có một thời hạn hoặc một mẫu thông báo áp dụng cho mọi sự cố. Privacy/Legal cần xác định yêu cầu đang có hiệu lực theo địa điểm, loại dữ liệu, số người, vai trò kiểm soát/xử lý, ngành và hợp đồng.

Hồ sơ quyết định cần ghi:

- Sự kiện nào đã xác nhận, dữ liệu nào có thể liên quan và khoảng thời gian.
- Nhóm cá nhân có thể bị ảnh hưởng và mức độ chắc chắn của số lượng.
- Hậu quả có thể xảy ra, biện pháp đã thực hiện và rủi ro còn lại.
- Đối tượng cần thông báo, căn cứ/điều kiện và thời hạn tương ứng.
- Người phê duyệt và lý do thông báo hoặc chưa thông báo.
- Kênh liên hệ an toàn, cách hỗ trợ và cách cập nhật khi có dữ kiện mới.

Nếu credential bị ảnh hưởng, hướng dẫn người dùng qua kênh chính thức về việc thu hồi phiên/đổi thông tin xác thực khi cần. Nếu có dữ liệu nhạy cảm, nội dung thông báo phải đủ rõ để người nhận hiểu nguy cơ nhưng không làm lộ thêm nội dung hồ sơ hoặc thông tin của người khác.

Không gửi email hàng loạt có danh sách người bị ảnh hưởng ở phần CC. Không đưa token, nội dung sức khỏe hoặc bản log vào thông báo. Nếu sự cố liên quan trẻ em hoặc có nguy cơ an toàn cá nhân, phối hợp đầu mối chuyên trách để xác định người nhận và cách liên hệ an toàn; không mặc định người tự nhận là cha mẹ/người giám hộ có thể nhận mọi chi tiết.

## 11. Khắc phục nguyên nhân gốc

Tắt debug body logging là hành động containment. Để tránh tái diễn, cần sửa ở nguồn phát sinh và mọi điểm chuyển tiếp.

### 11.1. Thiết kế logging an toàn

- **Allowlist trường:** chỉ ghi các field được phê duyệt như route template, status code, latency, service name và trace ID cần thiết.
- **Không ghi raw body mặc định:** không log request/response body trong production; trường hợp ngoại lệ phải có mục đích, phạm vi, phê duyệt và thời hạn chặt chẽ.
- **Loại secret:** luôn loại Authorization, Cookie, Set-Cookie, API key, mật khẩu, token và thông tin xác thực.
- **Masking tại nguồn:** xử lý trước logger/collector thay vì chỉ che ở giao diện dashboard.
- **Thông điệp lỗi an toàn:** không đưa object người dùng, request nguyên bản hoặc exception context đầy đủ vào log.
- **Structured logging:** dùng schema rõ, tránh nối chuỗi tự do; kiểm tra trường tùy biến và metadata do thư viện tự thêm.
- **Giới hạn retention:** thời hạn theo mục đích vận hành/điều tra và yêu cầu áp dụng; có quy trình backup/archive.
- **Phân quyền:** log nhạy cảm có quyền riêng, audit trail và cơ chế truy cập khẩn cấp được giám sát.
- **Kiểm tra vendor:** cấu hình auto-capture, session replay, trace baggage và custom attributes tại mọi agent/SDK.

### 11.2. Ví dụ code: logging theo allowlist

Ví dụ TypeScript minh họa cách tạo event vận hành tối thiểu:

~~~typescript
type SafeRequestEvent = {
  service: string;
  route: string;
  method: string;
  statusCode: number;
  durationMs: number;
  traceId?: string;
};

function toSafeRequestEvent(input: {
  service: string;
  routeTemplate: string;
  method: string;
  statusCode: number;
  durationMs: number;
  traceId?: string;
}): SafeRequestEvent {
  return {
    service: input.service,
    route: input.routeTemplate,
    method: input.method,
    statusCode: input.statusCode,
    durationMs: Math.max(0, input.durationMs),
    traceId: input.traceId
  };
}

// Chỉ truyền event đã chọn trường vào logger.
// Không truyền request, response, headers hoặc object user.
logger.info(toSafeRequestEvent({
  service: "customer-api",
  routeTemplate: "/v1/orders/:orderId",
  method: "GET",
  statusCode: 200,
  durationMs: 34,
  traceId: createTraceId()
}));
~~~

Đoạn mã là minh họa, không tự bảo đảm toàn bộ hệ thống an toàn. Cần kiểm tra formatter, serializer, middleware, agent và vendor không tự bổ sung request object hoặc metadata khác. Route template phải tránh nhúng identifier vào path; query string và header không được thêm ngầm.

### 11.3. Ví dụ cấu hình

~~~yaml
logging:
  request_body: false
  response_body: false
  capture_authorization_header: false
  capture_cookie_header: false
  structured_allowlist:
    - service
    - route_template
    - method
    - status_code
    - duration_ms
    - trace_id
  sensitive_field_redaction: true
  environment_debug_override_allowed: false
  retention_policy_id: operational-logs-v3
access:
  role_based_access: true
  privileged_access_audit: true
  bulk_export_requires_approval: true
~~~

Tên trường chỉ để minh họa. Phải xác minh cấu hình thực tế sau khi render/deploy, kể cả proxy, APM SDK, sidecar, cloud logging và alert integration.

## 12. Kiểm thử lại sau khắc phục

Một bản sửa chỉ được xem là hiệu quả sau khi test các đường bình thường và đường lỗi, ở mọi thành phần có thể ghi dữ liệu.

| Mã test | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| LOG-01 | Request thành công với email canary trong body | Email không xuất hiện trong application log, APM hoặc SIEM |
| LOG-02 | Request lỗi có ghi chú nhạy cảm canary | Nội dung không bị ghi ở exception, stack trace hoặc alert |
| LOG-03 | Header Authorization chứa token giả | Token không xuất hiện trong log/trace/chat/ticket |
| LOG-04 | URL có query chứa email/token canary | Query nhạy cảm được loại khỏi access log và tracing |
| LOG-05 | SDK/APM auto-capture bật theo mặc định | Policy/config chặn hoặc tắt capture; request thực tế được kiểm chứng |
| LOG-06 | Retry và dead-letter queue | Không tạo bản ghi payload nhạy cảm ngoài allowlist |
| LOG-07 | Dashboard và bulk export | Chỉ vai trò được cấp mới đọc/xuất; hoạt động được audit |
| LOG-08 | Alert gửi qua chat/email | Message chỉ có mã lỗi và metadata tối thiểu |
| LOG-09 | Backup/restore log index | Retention, quyền và dữ liệu đã xóa được xử lý đúng chính sách |
| LOG-10 | Vendor support/debug session | Quyền truy cập có phê duyệt, giới hạn thời gian và audit trail |
| LOG-11 | Thay đổi cấu hình qua remote flag | Drift bị phát hiện; raw body logging không tự bật |
| LOG-12 | Kiểm tra sau rollout | Canary không xuất hiện trong mọi kho và đích nhận thuộc phạm vi |

### 12.1. Kiểm tra lịch sử

Sau khi sửa code, vẫn cần xử lý log đã được ghi:

1. Xác định record/partition/trace trong thời kỳ bị ảnh hưởng.
2. Phân loại dữ liệu cần xóa, mask, hạn chế hoặc giữ làm evidence.
3. Kiểm tra bản sao ở collector, SIEM, APM, alert, chat, ticket, export và backup.
4. Thực hiện thao tác theo chính sách và thẩm quyền; ghi kết quả theo từng hệ thống.
5. Kiểm tra quyền truy cập và việc sử dụng dữ liệu trong khoảng thời gian trước containment.
6. Xác minh bằng canary hoặc truy vấn tổng hợp rằng dữ liệu không còn ở nơi cần xử lý.

## 13. Bài tập quyết định cho người học

### Câu 1 — Chỉ có một dòng log

Một nhân viên thấy một dòng log có email và token. Hệ thống log chỉ có mười kỹ sư được cấp quyền. Hành động phù hợp nhất là gì?

A. Bỏ qua vì chỉ mười người được quyền.  
B. Chụp toàn bộ màn hình và gửi vào nhóm chat rộng để xin ý kiến.  
C. Ghi nhận mã sự cố, giới hạn truy cập, ngăn ghi tiếp, đánh giá token và phạm vi dữ liệu bằng bằng chứng tối thiểu.  
D. Xóa toàn bộ log ngay lập tức.

**Đáp án: C.** Quyền truy cập hạn chế làm giảm một phần nguy cơ nhưng không loại bỏ vấn đề. Token có thể cho phép truy cập tài khoản; log có thể có bản sao và cần được điều tra có kiểm soát.

### Câu 2 — Không thấy export

Audit log không có bản ghi export, nhưng dashboard không ghi nhận đầy đủ hoạt động xem. Có thể kết luận không ai đã xem dữ liệu không?

A. Có, vì không có export.  
B. Không; cần ghi rõ giới hạn quan sát, kiểm tra quyền và các sự kiện truy cập có thể thu thập, giữ kết luận ở mức độ chắc chắn phù hợp.  
C. Có, vì nhân viên nội bộ đều đáng tin.

**Đáp án: B.** Xem trên giao diện có thể không tạo export. Thiếu log không chứng minh không có truy cập.

### Câu 3 — Tắt logger

Engineering đã tắt body logging và triển khai bản sửa. Sự cố đã hoàn tất chưa?

A. Rồi, vì log mới không còn payload.  
B. Chưa; vẫn phải đánh giá log lịch sử, bản sao, token, quyền truy cập, vendor, nghĩa vụ thông báo và hiệu lực test lại.  
C. Chỉ cần xóa database chính.

**Đáp án: B.** Containment và remediation ngăn phát sinh mới; không tự xử lý dữ liệu cũ hoặc rủi ro đã phát sinh.

### Câu 4 — Vendor nói đã xóa

Nhà cung cấp trả lời “đã xử lý dữ liệu theo yêu cầu” nhưng không nêu kho, thời hạn hoặc bản sao. Cách tiếp cận phù hợp?

A. Đóng sự cố ngay.  
B. Yêu cầu xác nhận phạm vi và bằng chứng phù hợp về ingestion, retention, export, archive, bên phụ và deletion; ghi giới hạn nếu không thể xác minh.  
C. Tải dữ liệu từ vendor về máy cá nhân để kiểm tra.

**Đáp án: B.** Cần bằng chứng gắn với các bản sao và nghĩa vụ cụ thể, không mở thêm đường phát tán dữ liệu.

## 14. Bài tập nhóm: diễn tập tabletop 45 phút

Chia nhóm theo vai trò: Incident Commander, Security, Engineering, Privacy/Legal, Vendor owner và Customer Support.

**Tình huống bổ sung:** đội giám sát phát hiện log chứa access token và một phần ghi chú sức khỏe đã được lưu trong APM nhiều tháng. Một kỹ sư xác nhận tính năng debug đã được bật trong lần xử lý lỗi trước, nhưng không có ticket thay đổi. APM vendor dùng một số bên phụ và có backup riêng.

### Vòng 1 — 10 phút: Ứng phó tức thời

- Ai nhận trách nhiệm điều phối?
- Hành động nào dừng rò rỉ tiếp diễn?
- Token nào cần revoke/rotate?
- Bằng chứng nào cần giữ trước khi thay đổi cấu hình?

### Vòng 2 — 15 phút: Xác định phạm vi và rủi ro

- Những loại dữ liệu và nhóm cá nhân nào có thể bị ảnh hưởng?
- Làm sao xác định thời gian và số người mà không xuất raw log hàng loạt?
- Ai có quyền xem, export hoặc hỗ trợ tại vendor?
- Rủi ro nào liên quan đến sức khỏe, trẻ em, tài khoản hoặc an toàn?

### Vòng 3 — 10 phút: Quyết định phối hợp

- Ai xác định nghĩa vụ thông báo và thời hạn?
- Cần yêu cầu vendor cung cấp thông tin gì?
- Làm thế nào để liên hệ người bị ảnh hưởng an toàn nếu cần?
- Có dữ liệu nào phải giữ làm chứng cứ và ai phê duyệt?

### Vòng 4 — 10 phút: Khắc phục và học hỏi

- Thay đổi kỹ thuật nào ngăn body logging ở mọi service?
- Test nào bao phủ logger, gateway, APM, SIEM và chat alert?
- Ai theo dõi việc xử lý các bản sao và backup?
- Điều kiện nào cho phép đóng sự cố?

### 14.1. Tiêu chí chấm điểm

| Tiêu chí | Điểm tối đa | Biểu hiện đạt |
| --- | ---: | --- |
| Containment | 20 | Dừng nguồn ghi/chuyển tiếp và bảo vệ token có kiểm soát |
| Scope và evidence | 20 | Truy vết được hệ thống, thời gian, quyền và bản sao; không xuất dữ liệu quá mức |
| Privacy impact | 20 | Nhận diện hậu quả đối với cá nhân, không chỉ lỗi kỹ thuật |
| Governance/communication | 15 | Phân công đúng vai trò, Legal/Privacy đánh giá thông báo và kênh hỗ trợ |
| Remediation/retest | 20 | Sửa tại nguồn, xử lý dữ liệu lịch sử, có test end-to-end |
| Documentation | 5 | Mốc thời gian, quyết định, giả định và điểm chưa rõ được ghi lại |

Điểm số dùng cho đào tạo, không thay thế đánh giá chuyên môn hoặc quyết định ứng phó thật.

## 15. Mẫu nhật ký quyết định sự cố

Mẫu dưới đây chỉ dùng thông tin giả, tránh chứa PII bản rõ:

~~~yaml
incident_id: PRIV-LOG-2026-001
detected_at: "2026-11-30T09:20:00+07:00"
status: containment_and_assessment
source: support_ticket
data_classes:
  - identifiers
  - authentication_secrets
  - possible_sensitive_free_text
systems:
  - application_logger
  - log_collector
  - apm_vendor
  - siem
  - operations_alert
confirmed:
  - request_body_capture_in_error_path
  - pii_canary_seen_in_test_reproduction
unknown:
  - first_exposure_time
  - affected_person_count
  - complete_vendor_replica_scope
  - dashboard_view_history
containment:
  - body_capture_disabled
  - log_access_restricted
  - credential_rotation_assessed
next_actions:
  - confirm_data_scope
  - request_vendor_retention_and_deletion_evidence
  - assess_notification_obligations
  - run_end_to_end_privacy_regression
~~~

Khi ghi hồ sơ thực tế, không copy nguyên ví dụ này rồi xem là bằng chứng. Thay bằng mã sự cố, thời gian, nguồn, dữ kiện và trạng thái đã được xác minh; các trường nhạy cảm chỉ để ở kho chứng cứ có kiểm soát.

## 16. Tiêu chí đóng sự cố

Không đóng chỉ vì dashboard không còn hiển thị dữ liệu mới. Cần có bằng chứng phù hợp cho các điều kiện:

- Nguồn ghi dữ liệu không cần thiết đã được khắc phục và kiểm tra trên các nhánh thành công, lỗi, retry và background.
- Token/credential có nguy cơ đã được xử lý; audit trail được rà soát trong phạm vi có thể.
- Phạm vi dữ liệu, thời gian, người có thể bị ảnh hưởng và mức bất định đã được ghi lại.
- Các kho, hệ thống chuyển tiếp và vendor đã được kiểm tra; dữ liệu lịch sử được xử lý theo quyết định có thẩm quyền.
- Nghĩa vụ thông báo và hỗ trợ đã được Privacy/Legal đánh giá, quyết định và ghi lý do.
- Quyền truy cập log được rà soát, giới hạn và có audit trail thích hợp.
- Bộ regression test/canary đạt và có release/config guard ngăn bật lại.
- Nguyên nhân gốc, hành động khắc phục, owner, thời hạn và rủi ro còn lại được ghi nhận.
- Bài học được chuyển vào logging standard, review kiến trúc, DPIA/PIA khi cần và quy trình thay đổi.

Nếu một bên nhận chưa thể xác minh việc xử lý bản sao, ghi rõ đây là rủi ro còn lại, người chịu trách nhiệm và kế hoạch tiếp tục; không mô tả sự cố là đã xử lý hoàn toàn khi bằng chứng chưa đủ.

## 17. Những lỗi thường gặp khi xử lý sự cố log

| Cách làm sai | Vì sao nguy hiểm | Cách làm phù hợp |
| --- | --- | --- |
| Gửi raw log lên nhóm chat để nhờ xem | Tạo thêm bản sao và người nhận | Dùng mã sự cố và kho evidence hạn chế |
| Chỉ sửa logger ở một service | Gateway, agent, SDK hoặc service khác vẫn có thể ghi | Kiểm kê toàn bộ đường phát sinh/chuyển tiếp |
| Chỉ mask ở dashboard | Dữ liệu bản rõ vẫn có ở index, export hoặc vendor | Redaction tại nguồn trước collector |
| Không revoke token vì “chưa thấy bị dùng” | Token có thể vẫn hợp lệ và chưa có log đầy đủ | Đánh giá và thu hồi/rotate theo quy trình |
| Xóa mọi log ngay lập tức | Mất chứng cứ và khả năng điều tra | Cô lập, bảo toàn evidence tối thiểu, xử lý bản sao theo quyết định |
| Coi vendor là hộp đen | Không biết bản sao, retention và bên phụ | Yêu cầu evidence theo hợp đồng và ghi giới hạn |
| Cho rằng nội bộ thì không có rủi ro | Quyền rộng, export và truy cập sai mục đích vẫn gây hại | Least privilege, audit access và kiểm tra mẫu |
| Không đánh giá tác động cá nhân | Bỏ sót sức khỏe, trẻ em, tài khoản và nguy cơ an toàn | Mô tả hậu quả cụ thể và nghĩa vụ liên quan |
| Đóng sự cố ngay sau hotfix | Dữ liệu lịch sử vẫn còn và lỗi có thể tái diễn | Xử lý bản sao và test end-to-end trước khi đóng |

## 18. Checklist nhanh cho người trực sự cố

### Trong giờ đầu

- [ ] Tạo mã sự cố, ghi thời điểm, nguồn phát hiện và Incident Commander.
- [ ] Giới hạn quyền xem; không tải hoặc chia sẻ raw log không cần thiết.
- [ ] Xác định service/config/feature flag vừa thay đổi.
- [ ] Ngăn ghi và chuyển tiếp payload mới; xem xét rotate/revoke credential.
- [ ] Bảo toàn metadata, audit trail và cấu hình cần thiết.

### Trong quá trình điều tra

- [ ] Xác định loại dữ liệu, nhóm cá nhân, khoảng thời gian và số lượng ước tính.
- [ ] Truy vết collector, APM, SIEM, alert, chat, ticket, export và backup.
- [ ] Kiểm tra ai có quyền truy cập và bằng chứng xem/tải trong phạm vi có thể.
- [ ] Đánh giá tác động với Privacy/Legal; ghi rõ dữ kiện và điều chưa biết.
- [ ] Làm việc với vendor qua kênh bảo mật để kiểm tra bản sao và retention.
- [ ] Quyết định thông báo/hỗ trợ theo nghĩa vụ áp dụng và kênh an toàn.

### Trước khi đóng

- [ ] Sửa tại nguồn, kiểm tra mọi middleware/agent/SDK và cấu hình runtime.
- [ ] Xử lý log lịch sử, alert, ticket và vendor copy theo quyết định có thẩm quyền.
- [ ] Có canary regression test và release/config guard.
- [ ] Có bằng chứng hiệu lực, owner và thời hạn cho rủi ro còn lại.
- [ ] Cập nhật logging standard, đào tạo và DPIA/PIA khi thay đổi làm đổi rủi ro.

## 19. Ghi nhớ

**Log là một phần của vòng đời dữ liệu cá nhân.** Khi log chứa email, token, vị trí, nội dung sức khỏe hoặc dữ liệu của người thứ ba, rủi ro không dừng ở ứng dụng nguồn: dữ liệu có thể lan qua collector, APM, SIEM, alert, chat, ticket và backup.

Ứng phó hiệu quả cần **ngăn phát sinh mới, bảo toàn bằng chứng tối thiểu, xác định phạm vi, đánh giá tác động đến cá nhân, phối hợp bên nhận, xử lý bản sao và kiểm thử lại toàn bộ đường ghi**. Sau sự cố, áp dụng Privacy by Design bằng allowlist, redaction tại nguồn, retention hợp lý, phân quyền và kiểm soát thay đổi để log tiếp tục hỗ trợ vận hành mà không trở thành kho dữ liệu cá nhân ngoài mục đích.
