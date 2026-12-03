# Attack surface trong thiết kế

## 1. Vì sao phải nghĩ về attack surface trước khi viết code?

Một nền tảng học tập cần cho học viên nộp bài, giảng viên tải bài để chấm, hệ thống gửi thông báo và đối tác chấm tự động trả kết quả qua webhook. Nhóm phát triển dự kiến mở một API cho mỗi chức năng, tạo trang quản trị, thêm bucket lưu tệp và kết nối tới dịch vụ bên ngoài.

Mọi chức năng đều có mục đích nghiệp vụ chính đáng. Nhưng một thiết kế chỉ hỏi **“chức năng đã chạy được chưa?”** thường bỏ sót những câu hỏi quan trọng:

- Những điểm nào có thể nhận dữ liệu, yêu cầu hoặc kết nối từ bên ngoài?
- Điểm vào nào có thể thực hiện hành động nhạy cảm, dù người dùng không thấy nút trên giao diện?
- Các tài khoản dịch vụ, API quản trị, cổng debug và kho tệp có thể được truy cập từ đâu?
- Tệp tải lên, webhook và kết quả từ dịch vụ ngoài đi qua ranh giới tin cậy nào?
- Nếu một thành phần bị chiếm quyền, nó còn có thể gọi những thành phần nào và đọc dữ liệu nào?
- Có thành phần, quyền hoặc luồng dữ liệu nào thực sự không cần để đáp ứng nghiệp vụ?

Tập hợp những điểm mà tác nhân có thể tương tác, gửi dữ liệu hoặc cố khai thác để ảnh hưởng tới hệ thống được gọi là **attack surface (bề mặt tấn công)**. Đánh giá attack surface từ lúc thiết kế giúp phát hiện đường tấn công trước khi chúng bị nhân rộng vào code, triển khai và vận hành.

Bài học thuộc chương **Giảm attack surface**, trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nó gắn với mục tiêu thiết kế an toàn: sử dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và đánh giá quyết định kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích attack surface ở mức kiến trúc và phân biệt nó với lỗ hổng, mối đe dọa và rủi ro.
2. Nhận diện các điểm vào, đường dữ liệu, khả năng truy cập và quyền thực thi tạo nên attack surface.
3. Vẽ sơ đồ luồng dữ liệu, đánh dấu ranh giới tin cậy và lập danh mục bề mặt tấn công.
4. Đánh giá phương án giảm attack surface mà vẫn giữ chức năng nghiệp vụ bắt buộc.
5. Chuyển quyết định thiết kế thành kiểm soát và tiêu chí kiểm chứng có thể thực hiện trước khi phát hành.

## 2. Attack surface là gì, gồm những gì?

**Attack surface** là tổng thể các **điểm có thể tiếp cận và khả năng tương tác** mà qua đó một tác nhân có thể cố gây tác động không mong muốn tới tài sản của hệ thống. Tác nhân có thể là người ngoài, người dùng đã đăng nhập, một dịch vụ tích hợp, tài khoản nội bộ bị chiếm hoặc một thành phần phần mềm bị lỗi.

Attack surface bao gồm nhiều lớp, không chỉ các URL công khai:

| Lớp | Ví dụ | Điều cần hỏi |
| --- | --- | --- |
| **Giao diện và API** | Trang đăng nhập, API xuất báo cáo, API nội bộ, WebSocket, GraphQL | Ai gọi được? Phương thức và thao tác nào được hỗ trợ? |
| **Hạ tầng mạng** | Cổng dịch vụ, ingress, DNS, VPN, giao diện quản trị, cổng cơ sở dữ liệu | Kết nối có đi từ vùng không tin cậy tới vùng nhạy cảm không? |
| **Dữ liệu đầu vào** | Tệp tải lên, URL, JSON, hình ảnh, tài liệu, webhook, thông điệp hàng đợi | Ai kiểm soát nội dung? Thành phần nào phân tích hoặc thực thi nó? |
| **Danh tính và quyền** | Tài khoản người dùng, token API, service account, IAM role, khóa triển khai | Một danh tính có thể làm gì và trên tài nguyên nào? |
| **Dữ liệu và lưu trữ** | Bucket, bản sao lưu, đường tải tệp, cache, dữ liệu xuất ra | Dữ liệu nào có thể bị đọc, sửa hoặc công bố ngoài ý muốn? |
| **Vận hành và phát triển** | Endpoint health/debug, console quản trị, CI/CD, hệ thống log, cấu hình runtime | Công cụ hỗ trợ có mở thêm khả năng truy cập hoặc điều khiển không? |
| **Phụ thuộc và tích hợp** | SDK, gói thư viện, image, dịch vụ email/chấm bài, nhà cung cấp khác | Thành phần nào được tin và có thể đưa dữ liệu hoặc mã vào hệ thống? |

Không phải mọi thành phần hiện diện đều có thể được khai thác. Nhưng **càng nhiều khả năng và đường truy cập không cần thiết**, nhóm càng phải bảo vệ, cập nhật, kiểm thử và giám sát nhiều nơi.

### Phân biệt những khái niệm dễ lẫn

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Attack surface** | Hệ thống có những điểm hoặc năng lực nào có thể bị tiếp cận, lạm dụng? | API `/admin/exports` có thể nhận yêu cầu từ Internet |
| **Attack vector** | Tác nhân có thể dùng đường hoặc cách nào để tấn công? | Gửi yêu cầu tới API quản trị bằng token bị lộ |
| **Vulnerability** | Điểm yếu nào có thể bị khai thác? | API không kiểm tra quyền trên tài nguyên |
| **Threat** | Điều gì có thể gây hại và bằng cách nào? | Người không được phép cố tải bảng điểm |
| **Risk** | Kịch bản xấu có khả năng và hậu quả ra sao? | Lộ dữ liệu của nhiều lớp khi endpoint xuất báo cáo bị lạm dụng |
| **Control** | Cơ chế nào giảm khả năng hoặc tác động? | Giới hạn đường truy cập quản trị, kiểm tra quyền, giảm quyền dịch vụ |

Ví dụ: **một endpoint quản trị công khai** là phần bề mặt tấn công; **thiếu kiểm tra quyền** là điểm yếu; **lộ điểm học viên** là một hậu quả có thể tạo thành rủi ro. Việc thu hẹp attack surface giúp giảm cơ hội tiếp cận và lạm dụng nhưng **không tự động chứng minh mọi điểm còn lại đều an toàn**.

## 3. Bề mặt tấn công có nhiều chiều hơn số lượng endpoint

Đếm API và cổng mở có ích khi lập danh mục, nhưng chưa đủ để đánh giá rủi ro. Hai hệ thống có 20 endpoint có thể có mức phơi bày rất khác nhau.

Hãy phân tích ít nhất sáu chiều:

1. **Khả năng tiếp cận:** Internet công khai, mạng đối tác, mạng nội bộ, môi trường quản trị hay chỉ tiến trình cục bộ?
2. **Tính tin cậy của đầu vào:** người dùng tự khai báo, webhook đối tác, thông điệp nội bộ, tệp phức tạp hoặc dữ liệu đã được xác minh?
3. **Độ mạnh của quyền:** chỉ đọc dữ liệu công khai, đọc dữ liệu cá nhân, cập nhật điểm, quản lý danh tính hay thay đổi hạ tầng?
4. **Độ nhạy và phạm vi tài sản:** một bài nộp, một lớp, một tenant hay toàn bộ nền tảng?
5. **Độ phức tạp và trạng thái:** một endpoint tĩnh, API nhiều trạng thái, parser tệp, chức năng batch hay luồng bất đồng bộ có thể phát lại?
6. **Khả năng quan sát và phục hồi:** có kiểm soát và phát hiện hành vi sai, thu hồi quyền, cô lập thành phần và khôi phục an toàn không?

Một endpoint chỉ trả dữ liệu công khai có mức hậu quả khác với một endpoint có thể xuất toàn bộ bảng điểm. Một API nội bộ dùng tài khoản quản trị mạnh vẫn là bề mặt đáng kể nếu bị gọi từ dịch vụ khác đã bị chiếm quyền.

**Không có công thức đơn giản “ít endpoint = an toàn”.** Mục tiêu là **giảm những đường và năng lực không cần thiết**, sau đó kiểm soát những gì bắt buộc phải tồn tại.

### Bề mặt bên ngoài và bên trong

- **Bên ngoài:** các điểm mà người dùng và hệ thống ngoài phạm vi tin cậy có thể tiếp cận trực tiếp, chẳng hạn API công khai, cổng webhook hoặc kho tệp public.
- **Bên trong:** các khả năng của thành phần ở mạng nội bộ, quyền giữa dịch vụ, giao diện quản trị, thông điệp queue, truy vấn CSDL và tài khoản vận hành.

Một thành phần ở mạng nội bộ vẫn có thể xử lý dữ liệu chưa tin cậy hoặc bị xâm nhập. Vì vậy **“nằm sau firewall” không có nghĩa là loại bỏ hoàn toàn attack surface**; nó chỉ thay đổi khả năng tiếp cận và những lớp kiểm soát liên quan.

## 4. Nhận diện bề mặt tấn công từ sơ đồ kiến trúc

Giả sử nền tảng học tập có luồng xử lý:

```mermaid
flowchart LR
    STUDENT["Học viên / trình duyệt"] -->|"Đăng nhập, nộp tệp, xem điểm"| EDGE["Ingress / API Gateway"]
    TEACHER["Giảng viên"] -->|"Xem lớp, xuất điểm"| EDGE
    PARTNER["Dịch vụ chấm bài bên ngoài"] -->|"Webhook trả kết quả"| WH["Webhook endpoint"]
    EDGE --> APP["API nghiệp vụ"]
    WH --> APP
    APP -->|"Thông điệp job"| Q[("Hàng đợi")]
    Q --> WORKER["Worker xử lý tệp / xuất báo cáo"]
    APP --> DB[("CSDL đa tenant")]
    WORKER --> DB
    WORKER --> STORE[("Kho tệp riêng tư")]
    APP --> STORE
    OPS["Người vận hành"] -->|"Quản trị có quyền"| MGMT["Giao diện quản trị nội bộ"]
    MGMT --> APP
```

Sơ đồ này là **điểm bắt đầu** chứ chưa phải khẳng định an toàn. Cần gắn thêm ranh giới tin cậy, dữ liệu nhạy cảm và khả năng của từng kết nối.

### Những ranh giới cần đánh dấu

| Ranh giới | Giả định phải kiểm tra | Rủi ro nếu giả định sai |
| --- | --- | --- |
| Trình duyệt → API | Client có thể gửi bất kỳ tham số hợp lệ về cú pháp, không tự có quyền trên tài nguyên | Đổi `courseId` hoặc `jobId` để đọc dữ liệu người khác |
| Đối tác → webhook | Thông điệp có thể bị giả mạo, phát lại hoặc sai nội dung | Kết quả chấm không hợp lệ làm thay đổi điểm |
| API → hàng đợi → worker | Job có thể bị trùng, cũ hoặc chứa phạm vi sai | Worker truy vấn nhiều dữ liệu hoặc thực thi thao tác không được phép |
| Worker → CSDL/kho tệp | Danh tính worker chỉ có quyền cần thiết | Thành phần bị chiếm gây lộ/sửa dữ liệu diện rộng |
| Người vận hành → giao diện quản trị | Chỉ danh tính có quyền và từ đường truy cập được kiểm soát | Công cụ quản trị bị lạm dụng để nâng quyền hoặc sửa dữ liệu |
| Tenant A ↔ tenant B | Một kết nối chung không làm mất ràng buộc sở hữu | Truy cập chéo trường, lớp hoặc tổ chức |

**Câu hỏi thiết kế quan trọng:** Nếu thành phần phía trái bị xâm nhập hoặc gửi dữ liệu sai, thành phần phía phải có thực thi giới hạn quyền và kiểm tra dữ liệu phù hợp hay không?

### Phân biệt luồng dữ liệu và luồng điều khiển

Một kết nối chỉ để gửi metric có rủi ro khác kết nối cho phép chạy tác vụ quản trị. Khi vẽ sơ đồ, ghi rõ **hành động được phép** chứ không chỉ nối các hộp bằng mũi tên. “API → CSDL” quá chung; “API chỉ `SELECT` dữ liệu học viên trong phạm vi tenant” giúp nhận diện giới hạn quyền cần kiểm chứng.

## 5. Những quyết định thiết kế thường làm attack surface phình to

### 5.1. Mở công khai đường vào vốn chỉ cần nội bộ

Ví dụ: cổng quản trị, profiler, trình debug, endpoint xuất dữ liệu hoặc database được đưa ra ingress chung để “truy cập cho tiện”. Ngay cả khi có xác thực, những điểm này tạo thêm đường tiếp cận từ Internet tới năng lực nhạy cảm.

**Hướng giảm:** không phát hành công khai chức năng không có nhu cầu công khai; tách đường quản trị, giới hạn nguồn kết nối và thực thi quyền tại dịch vụ. Không xem đường dẫn khó đoán là cơ chế bảo vệ.

### 5.2. API tổng quát với quyền quá mạnh

Một endpoint như `POST /admin/action` nhận loại hành động động có thể tạo ra nhiều năng lực khó kiểm soát. Một API “export everything” dùng chung cho nhiều đối tượng cũng có thể mở phạm vi dữ liệu vượt nhu cầu.

**Hướng giảm:** thiết kế các hành động được phép rõ ràng, giới hạn theo tài nguyên, vai trò và phạm vi; tránh cơ chế thực thi lệnh tổng quát không cần thiết.

### 5.3. Chức năng thử nghiệm tồn tại trong production

Các route `/debug`, `/test-upload`, môi trường sandbox dùng chung hạ tầng thật hoặc tài khoản demo có quyền rộng có thể bị bỏ quên sau khi phát triển.

**Hướng giảm:** loại bỏ khỏi bản build/triển khai hoặc khóa bằng chính sách đủ mạnh nếu chức năng thực sự cần; kiểm tra cấu hình cuối cùng và điểm vào từ đường mạng thực tế.

### 5.4. Mở rộng loại dữ liệu đầu vào không cần thiết

Cho tải lên nhiều loại tệp, kích thước không giới hạn hoặc chuyển nội dung chưa xác minh vào bộ phân tích phức tạp làm tăng số đường xử lý và tình huống lỗi.

**Hướng giảm:** chỉ hỗ trợ định dạng đáp ứng nghiệp vụ, áp dụng giới hạn dung lượng, xử lý tệp cách ly, xác minh nội dung và giới hạn quyền của thành phần phân tích. Kiểm tra đuôi tệp đơn thuần không chứng minh nội dung an toàn.

### 5.5. Dịch vụ có thể gọi và đọc quá nhiều

Một worker chỉ có nhiệm vụ tạo CSV nhưng dùng tài khoản CSDL có thể sửa điểm, đọc mọi tenant và quản lý bucket có attack surface rộng hơn nhu cầu.

**Hướng giảm:** danh tính riêng cho mỗi thành phần, quyền theo hành động và tài nguyên, thời hạn phù hợp, ràng buộc tenant tại truy vấn và giới hạn khả năng gọi các dịch vụ khác.

### 5.6. Tích hợp bên thứ ba hoặc phụ thuộc không được kiểm kê

Mỗi webhook, SDK, thành phần chạy mã, gói thư viện và nhà cung cấp mới có thể đưa thêm dữ liệu hoặc năng lực vào hệ thống.

**Hướng giảm:** chỉ tích hợp phần cần, xác minh nguồn dữ liệu, giới hạn scope của thông tin xác thực, đánh giá quyền/dữ liệu chia sẻ và duy trì quản lý cập nhật phụ thuộc. Không phải xóa mọi thư viện là tốt: tự viết lại cơ chế chuẩn có thể làm tăng lỗi và chi phí bảo trì.

## 6. Phương pháp đánh giá attack surface trước khi triển khai

### Bước 1 — Chốt chức năng và tài sản

Viết rõ **ai cần làm gì trên tài sản nào**, ví dụ: “Giảng viên đã được phân công có thể tải báo cáo điểm của lớp thuộc tenant mình”. Xác định dữ liệu cá nhân, điểm, tệp bài nộp, khóa truy cập, khả năng sửa dữ liệu và tài nguyên vận hành cần bảo vệ.

### Bước 2 — Lập danh mục điểm vào và quyền

Liệt kê API, URL, cổng, webhook, hàng đợi, job, console quản trị, kho tệp, CI/CD và danh tính. Với mỗi điểm, ghi **khả năng tiếp cận, kiểu dữ liệu nhận vào, hành động có thể thực hiện và tài sản có thể tác động**.

### Bước 3 — Vẽ đường dữ liệu và đánh dấu ranh giới tin cậy

Đường đi từ client đến API, từ webhook đến worker, từ worker đến CSDL, từ ứng dụng đến kho tệp phải được chỉ rõ. Lưu ý các đường gián tiếp như URL tải đã ký, bản sao lưu, cache và bảng dữ liệu nhiều tenant.

### Bước 4 — Viết tình huống lạm dụng

Hỏi liệu người dùng có thể thay ID, gửi loại tệp ngoài phạm vi, giả mạo webhook, gọi endpoint quản trị, lợi dụng khóa bị lộ, hoặc gửi quá nhiều job. Mô tả hậu quả cụ thể, thay vì chỉ ghi “có thể bị hack”.

### Bước 5 — Tìm phần không cần thiết

Đối với từng điểm vào và quyền, hỏi: **nó có bắt buộc để hoàn thành chức năng đã được phê duyệt không?** Nếu không, cân nhắc loại bỏ. Nếu có, tìm cách thu hẹp nguồn gọi, thao tác, dữ liệu, phạm vi, thời gian và môi trường.

### Bước 6 — Chọn control và ghi đánh đổi

Gắn mỗi thay đổi với rủi ro cụ thể. Ví dụ, đóng cổng debug làm giảm đường điều khiển tiến trình; giới hạn quyền worker giảm tác động nếu worker bị chiếm. Ghi rõ chi phí vận hành hoặc ảnh hưởng tính sẵn sàng của phương án.

### Bước 7 — Định nghĩa bằng chứng kiểm chứng

Viết các ca kiểm thử và kiểm tra cấu hình **trước khi code**: đường quản trị không truy cập từ Internet, worker không thể sửa điểm, báo cáo không tải được khi thiếu quyền, webhook sai xác thực không làm đổi dữ liệu.

### Bước 8 — Duy trì danh mục theo vòng đời thay đổi

Khi thêm API, mở cổng, cấp IAM role, triển khai tích hợp hoặc đổi luồng dữ liệu, đánh giá lại danh mục. Attack surface không cố định sau ngày phát hành.

## 7. Bảng kiểm kê attack surface có thể dùng trong review

Một bảng ngắn gọn cần đủ thông tin để đưa ra quyết định:

| ID | Điểm vào / năng lực | Ai tiếp cận được? | Tài sản / quyền | Có cần không? | Hướng giảm và bằng chứng |
| --- | --- | --- | --- | --- | --- |
| AS-01 | API nộp bài | Học viên được xác thực | Tệp bài nộp, lưu trữ | Có | Chỉ lớp được đăng ký; giới hạn định dạng/dung lượng; thử truy cập chéo lớp |
| AS-02 | Webhook chấm tự động | Dịch vụ đối tác và tác nhân có thể gửi HTTP tới endpoint | Kết quả chấm, trạng thái bài | Có | Xác minh nguồn, job, chống phát lại; thử thông điệp giả |
| AS-03 | API xuất điểm | Giảng viên/nhân sự có quyền | Dữ liệu nhạy cảm theo lớp | Có | Kiểm tra actor–action–resource–tenant; thử thay ID |
| AS-04 | Console debug của worker | Đang bị cấu hình qua ingress công khai | Trạng thái và khả năng điều khiển tiến trình | Không | Bỏ route/cổng trong production; kiểm tra listener/ingress thực tế |
| AS-05 | Kho báo cáo | Worker và API tải | Tệp CSV chứa dữ liệu cá nhân | Có | Bucket riêng tư; chỉ API được đọc phù hợp; thử tải công khai |
| AS-06 | Tài khoản CSDL của export worker | Worker nếu bị chiếm | Đang có quyền đọc/ghi tất cả điểm | Có, nhưng quá rộng | Tách quyền chỉ đọc phạm vi cần; thử `UPDATE` bị từ chối |
| AS-07 | Endpoint demo cũ | Người dùng Internet | Dữ liệu thử nghiệm và cấu hình có thể tồn tại | Không | Xóa khỏi bản phát hành; kiểm tra API inventory |

**“Ai tiếp cận được?”** cần phản ánh thực tế triển khai. Một endpoint yêu cầu token vẫn có thể được gọi từ Internet; điều đó khác với endpoint chỉ xuất hiện trong vùng quản trị. Cả hai vẫn cần xác thực và phân quyền phù hợp.

## 8. Những chiến lược giảm attack surface trong kiến trúc

### 8.1. Loại bỏ năng lực không cần

Đây thường là cách mạnh nhất vì thành phần không còn tồn tại sẽ không cần một đường bảo vệ riêng. Ví dụ: bỏ API thử nghiệm, dịch vụ legacy không còn người dùng, cổng debug hoặc quyền công bố tệp không dùng đến.

Việc loại bỏ phải dựa trên đánh giá tác động tới nghiệp vụ và phụ thuộc; không xóa một endpoint đang được tích hợp sử dụng chỉ vì lưu lượng ít.

### 8.2. Giảm mức phơi bày

Một API thật sự chỉ dành cho vận hành nên không đi qua đường công khai nếu không cần. Dùng phân đoạn mạng, ingress riêng, chính sách kết nối và định danh phù hợp để giới hạn ai có thể tiếp cận.

**Lưu ý:** chuyển từ công khai sang nội bộ làm giảm đối tượng có thể tiếp cận nhưng không thay thế kiểm tra quyền. Dịch vụ nội bộ vẫn có thể bị lỗi hoặc bị chiếm.

### 8.3. Giảm khả năng và quyền của mỗi điểm

Giới hạn một worker vào hành động cần thiết; giới hạn endpoint vào tài nguyên và method cần thiết; giới hạn URL tải vào đối tượng và thời hạn phù hợp. Quyền dữ liệu nên theo tenant/lớp, không dựa vào ID client tự khai.

Đặc quyền tối thiểu giảm **mức tác động có thể đạt được** ngay cả khi điểm vào còn tồn tại.

### 8.4. Giảm dữ liệu và trạng thái phải xử lý

Chỉ nhận những trường, định dạng và kích thước cần thiết. Không truyền thông tin cá nhân cho đối tác nếu chức năng có thể dùng mã tham chiếu giới hạn. Với kết quả chấm, chỉ nhận các trạng thái và chuyển đổi nghiệp vụ được phép.

Việc giới hạn dữ liệu đầu vào **không thay thế xác thực hay phân quyền**; nó giảm những nhánh xử lý và trường hợp ngoài ý muốn mà hệ thống phải bảo vệ.

### 8.5. Kiểm soát ở từng ranh giới

API kiểm tra quyền người dùng; worker xác minh job và giới hạn truy vấn; kho tệp giữ dữ liệu riêng tư; gateway giới hạn lưu lượng; giám sát phát hiện hành vi bất thường. Các lớp phải bổ sung cho nhau, tránh dựa chung vào một `tenantId` chưa được xác minh.

### 8.6. Thiết kế trạng thái lỗi theo hướng an toàn

Khi policy service lỗi, không bỏ qua phân quyền; khi quét tệp lỗi, không coi tệp đã được duyệt; khi kho riêng tư lỗi, không chuyển sang kho public; khi không xác định được tenant, không tự dùng tenant toàn cục.

Một đường fallback có thể vô tình làm tăng attack surface dù không tạo thêm endpoint. Hãy xem **trạng thái suy giảm** như một phần thiết kế bảo mật.

## 9. Case study: giảm attack surface cho tính năng nộp và chấm bài

### 9.1. Thiết kế ban đầu

Một nhóm đề xuất:

- Mọi người đã đăng nhập có thể gọi `POST /submissions/upload` với `courseId` tự chọn.
- API nhận nhiều loại tệp không giới hạn kích thước và chuyển trực tiếp đến parser của worker.
- Worker dùng cùng tài khoản CSDL quản trị với API.
- Kết quả từ webhook đối tác được tin chỉ dựa vào tên đối tác trong payload.
- Tệp kết quả nằm trong bucket public-read để “chia sẻ dễ dàng”.
- Endpoint `/debug/jobs` được để công khai khi cần điều tra.

Thiết kế này có nhiều loại attack surface: điểm vào công khai không ràng buộc tài nguyên, xử lý dữ liệu phức tạp không tin cậy, quyền dịch vụ rộng, webhook chưa xác minh, kho dữ liệu công khai và giao diện debug.

### 9.2. Thiết kế lại

```mermaid
flowchart LR
    U["Học viên / giảng viên"] --> G["API có xác thực và phân quyền theo lớp"]
    P["Đối tác chấm bài"] --> WH["Webhook: xác minh nguồn, job và trạng thái"]
    WH --> V["Nghiệp vụ kiểm tra kết quả"]
    G -->|"Tệp được giới hạn và cách ly"| QUAR[("Vùng lưu tệp chưa duyệt")]
    QUAR --> S["Worker xử lý quyền hẹp"]
    S -->|"Chỉ dữ liệu hợp lệ"| DB[("Dữ liệu phân vùng theo tenant")]
    S --> RES[("Kho tệp riêng tư")]
    G -->|"Đường tải có kiểm tra quyền"| RES
    OPS["Vận hành được ủy quyền"] --> MGMT["Kênh quản trị riêng"]
```

### 9.3. Ánh xạ risk → quyết định → verification

| Rủi ro | Quyết định thu hẹp surface | Bằng chứng cần có |
| --- | --- | --- |
| Học viên nộp bài vào lớp không đăng ký | Kiểm tra quyền `submitAssignment` trên lớp và bài tập cụ thể tại API | Gửi `courseId` của lớp khác bị từ chối, không tạo bài nộp |
| Tệp không đáng tin đi vào bộ xử lý mạnh | Chỉ hỗ trợ loại tệp cần thiết; giới hạn dung lượng; xử lý cách ly; tách quyền parser | Test loại tệp sai, tệp quá lớn, trạng thái chờ quét và quyền worker |
| Webhook giả hoặc cũ sửa điểm | Xác minh nguồn thông điệp; liên kết job; chống phát lại; kiểm tra trạng thái trước khi cập nhật | Thử chữ ký sai, job không tồn tại, sự kiện trùng/cũ; điểm không đổi |
| Worker bị chiếm đọc hoặc sửa dữ liệu diện rộng | Danh tính riêng, quyền CSDL hẹp, giới hạn theo tenant và job | Thử worker sửa điểm ngoài quyền hoặc đọc tenant khác bị chặn |
| Đường tải tệp bị chia sẻ công khai | Bucket private; kiểm tra quyền ở API tải hoặc URL ký có scope/thời hạn được phê duyệt | Người không có quyền không tải được; kiểm tra URL hết hạn và chính sách thu hồi |
| Debug endpoint mở ngoài ý muốn | Không triển khai route debug public; dùng kênh quản trị tách biệt | Kiểm tra route, cổng và cấu hình production |

**Về URL ký:** một URL ký còn hiệu lực có thể được sử dụng bởi bất kỳ ai nắm giữ nó, tùy cơ chế lưu trữ. Vì vậy, nếu yêu cầu nghiệp vụ đòi thu hồi quyền ngay, cần thiết kế cơ chế tải phù hợp; rút ngắn thời hạn URL chỉ giới hạn cửa sổ rủi ro, không bảo đảm thu hồi tức thời.

### 9.4. Phân tích hậu quả khi một thành phần bị chiếm quyền

Giả sử worker xử lý tệp bị khai thác qua nội dung tải lên. Trong thiết kế ban đầu, worker dùng danh tính quản trị nên có thể ảnh hưởng tới dữ liệu toàn nền tảng. Trong thiết kế mới, worker không được sửa điểm, không có quyền quản lý IAM và chỉ truy cập nguồn dữ liệu cần cho job.

Đây là ví dụ **giảm blast radius**: không nhất thiết ngăn được mọi lỗi parser, nhưng giảm quyền và các kết nối mà tác nhân trái phép có thể lợi dụng sau khi xâm nhập.

## 10. Ví dụ thực thi ý định thiết kế ở API

Một endpoint có quyền theo lớp phải kiểm tra cả **người gọi, hành động, tài nguyên và tenant**. Đoạn dưới là pseudocode TypeScript nhằm minh họa vị trí kiểm soát:

```ts
app.post("/api/courses/:courseId/submissions", requireLogin, async (req, res) => {
  const actor = req.authenticatedPrincipal;
  const course = await courses.findWithinTenant(
    req.params.courseId,
    actor.tenantId
  );

  if (!course) return res.sendStatus(404);

  const decision = await policy.evaluate({
    subject: actor.id,
    action: "submitAssignment",
    resource: course,
    context: { tenantId: actor.tenantId }
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const intake = await uploads.acceptToQuarantine({
    principalId: actor.id,
    tenantId: actor.tenantId,
    courseId: course.id,
    file: req.file
  });

  return res.status(202).json({ submissionId: intake.id });
});
```

Đây **không phải mã có thể dùng trực tiếp cho production**: ví dụ bỏ qua nhiều chi tiết như xác minh quyền trên bài tập cụ thể, giới hạn kích thước/nội dung tệp trước khi nhận, chống lặp, kiểm soát tài nguyên và cơ chế lưu tệp an toàn. Trong thực tế, các kiểm tra giới hạn đầu vào phải được thực thi sớm tại ranh giới phù hợp, bao gồm cả tầng gateway và xử lý multipart.

Điều cần rút ra là **không dùng `courseId` từ client làm bằng chứng về quyền**. Hệ thống phải xác định tài nguyên trong phạm vi tenant đã xác thực và ra quyết định cho phép trước khi tạo tác dụng nhạy cảm. Worker xử lý sau đó cần giới hạn tương ứng.

### Chống phình surface khi bổ sung tính năng

Nếu sau này có chức năng “nộp hàng loạt” hoặc “thay mặt học viên”, không đơn giản cho phép tái sử dụng API với một flag `isAdmin=true` do client gửi. Phải xem đó là **năng lực mới**: ai cần, quyền nào, phạm vi nào, ranh giới nào thay đổi và test phủ định nào phải bổ sung.

## 11. Đo lường và kiểm chứng việc giảm surface

Có thể theo dõi một số chỉ báo:

| Chỉ báo | Cách dùng đúng | Giới hạn diễn giải |
| --- | --- | --- |
| Số endpoint/cổng tiếp cận từ Internet | So sánh trước/sau thiết kế, tìm chức năng thừa | Không phản ánh độ nhạy hoặc quyền của từng điểm |
| Số giao diện quản trị công khai | Xác nhận đường quản trị được tách và giới hạn | Một giao diện duy nhất vẫn có thể rất rủi ro |
| Số workload dùng quyền rộng/wildcard | Theo dõi tiến độ thu hẹp quyền dịch vụ | Một policy hẹp trên giấy chưa chắc là quyền hiệu lực |
| Số đường tới dữ liệu nhạy cảm | Kiểm tra API, export, bucket, cache và tích hợp | Phải xác định đúng mọi đường, bao gồm đường gián tiếp |
| Tỷ lệ điểm vào có chủ sở hữu và chính sách | Hỗ trợ quản lý vòng đời và review | Có chính sách chưa chứng minh chính sách được thực thi |
| Số thành phần phát hành không còn cần | Phát hiện endpoint legacy, debug, tài khoản không dùng | Quyết định xóa cần kiểm tra phụ thuộc |
| Số đường lỗi được kiểm chứng | Đo khả năng kiểm soát fallback và lỗi phụ thuộc | Test cần có phạm vi, fixture và kết quả thực tế |

Không nên tối ưu chỉ số bằng cách xóa route nhưng dồn mọi thao tác vào một API quản trị cực mạnh. **Đánh giá chất lượng giảm surface phải gắn với tài sản, khả năng tiếp cận, quyền và hậu quả**.

### Kiểm chứng ở ba thời điểm

1. **Trước triển khai:** review sơ đồ dữ liệu, danh mục điểm vào, ma trận quyền, cấu hình dự kiến và threat scenarios.
2. **Trong CI/CD:** kiểm tra manifest, cổng mở, IAM policy, endpoint debug, artifact phát hành, phụ thuộc và quy tắc được tự động hóa.
3. **Sau triển khai:** kiểm tra điểm vào và quyền **thực tế** bằng danh tính được phép/không được phép; so sánh cấu hình thực tế với kiến trúc đã duyệt.

Một file cấu hình ghi “private” chưa đủ nếu bucket thực tế vẫn cho phép đọc công khai. Một endpoint không được liệt kê trong tài liệu nhưng có thể truy cập trên production vẫn là attack surface cần quản lý.

## 12. Kiểm thử trường hợp lỗi và đường đi bị bỏ quên

| Ca kiểm thử | Hành vi cần chứng minh |
| --- | --- |
| Gọi trực tiếp endpoint không có trên giao diện | Không vượt qua xác thực/ủy quyền |
| Tài khoản tenant A thử ID có thật của tenant B | Không đọc/sửa dữ liệu tenant B |
| Người không có quyền thử URL tải báo cáo | Không nhận nội dung hoặc thông tin nhạy cảm |
| Gửi tệp sai định dạng hoặc quá giới hạn | Bị từ chối hoặc cách ly theo chính sách, không đưa vào xử lý đặc quyền |
| Webhook giả, sai chữ ký hoặc sự kiện bị phát lại | Không làm thay đổi trạng thái ngoài quy tắc nghiệp vụ |
| Worker cố thực hiện thao tác sửa điểm hoặc đổi IAM | Bị từ chối bởi quyền thực tế, không chỉ bởi logic ứng dụng |
| Policy service timeout | Không tạo thao tác nhạy cảm chỉ vì thiếu quyết định quyền |
| Kho riêng tư bị lỗi | Không tự chuyển sang đường công khai hoặc bucket thiếu kiểm soát |
| Runtime khởi động với debug/inspector | Chính sách triển khai chặn hoặc không phơi bày điểm điều khiển |
| Cấu hình mới mở ingress/port | Kiểm tra phát hành phát hiện thay đổi ngoài danh mục đã phê duyệt |

**Kiểm tra cả tác dụng phụ.** API trả `403` nhưng đã tạo job hoặc tệp là một kết quả thất bại. Hãy kiểm tra dữ liệu, hàng đợi, kho tệp và sự kiện phát sinh sau khi yêu cầu bị từ chối.

Thử nghiệm cần thực hiện trên môi trường và dữ liệu được phép, ưu tiên fixture giả và phương án cô lập để tránh ảnh hưởng người dùng thật.

## 13. Đưa quyết định giảm surface vào tài liệu kiến trúc

Một quyết định nên ghi được:

```text
Decision ID: ASR-01
Tính năng: Tạo và tải báo cáo điểm.
Tài sản: Dữ liệu học viên và báo cáo của từng tenant.

Surface ban đầu:
- Route xuất dữ liệu có thể gọi từ Internet bằng courseId.
- Worker dùng tài khoản CSDL có quyền cập nhật toàn bộ điểm.
- Kho báo cáo có thể được đọc trực tiếp qua URL công khai.

Rủi ro:
- Truy cập chéo lớp/tenant; lộ dữ liệu qua bucket;
  tác động diện rộng khi worker bị chiếm.

Quyết định:
- API kiểm tra quyền trên lớp/tenant; mọi đường tải đều có kiểm soát.
- Worker chỉ đọc phạm vi cần thiết, không có quyền sửa điểm.
- Kho báo cáo private; không công bố đường quản trị ra Internet.

Đánh đổi:
- Có thêm bước kiểm tra quyền và cần quản lý danh tính riêng.
- Đường tải qua API có thể tăng tải hệ thống; cần thiết kế hiệu năng.

Verification:
- Thử người dùng trái quyền và chéo tenant.
- Thử quyền DB/IAM thật của worker.
- Thử đường truy cập bucket không xác thực.
- Kiểm tra cổng, route và quyền sau khi triển khai.

Residual risk:
- Tài khoản hợp lệ vẫn có thể bị lộ hoặc chia sẻ báo cáo.
- Kiểm soát bổ sung: giới hạn xuất dữ liệu, giám sát và thu hồi.
Owner/review trigger:
- Backend + Platform; xem lại khi thêm loại báo cáo hoặc tích hợp.
```

Đối với mỗi thay đổi, nên ghi **đường đã bị loại bỏ hoặc thu hẹp** và **bằng chứng điều kiện mới có hiệu lực**. Nhờ đó, người review hiểu vì sao một API phải có phân quyền theo tài nguyên, vì sao một cổng không được công khai và vì sao quyền worker bị hạn chế.

## 14. Những ngộ nhận thường gặp

**“Cứ đặt hệ thống sau VPN là hết attack surface.”** VPN hạn chế đối tượng có thể kết nối, nhưng API và quyền nội bộ vẫn có thể bị lạm dụng bởi danh tính bị chiếm hoặc thành phần bên trong lỗi. Cần bảo vệ ở ranh giới thành phần.

**“Ẩn API trong frontend là đã đóng đường truy cập.”** Người dùng có thể gửi HTTP request trực tiếp; việc ẩn nút chỉ cải thiện giao diện, không thực thi phân quyền.

**“Ít endpoint hơn chắc chắn an toàn hơn.”** Một endpoint tổng quát có quyền quản trị toàn bộ hệ thống có thể nguy hiểm hơn nhiều endpoint có quyền hẹp, tách biệt và kiểm soát tốt.

**“Chỉ cần tường lửa và WAF.”** Các lớp biên có thể giảm một số đường tấn công, nhưng không thay thế kiểm tra quyền trên tài nguyên, bảo vệ dữ liệu hay giới hạn năng lực của worker.

**“Một thư viện bên ngoài luôn làm tăng rủi ro nên phải tự viết.”** Phụ thuộc cần được kiểm kê, cập nhật và giới hạn quyền; tự triển khai lại một cơ chế phức tạp không có chuyên môn cũng có thể tạo thêm điểm yếu.

**“Chức năng nội bộ không cần review.”** Giao diện quản trị, job nền, console debug và IAM thường có quyền lớn. Bề mặt bên trong cần đánh giá theo tác động nếu một phần hệ thống bị chiếm.

**“Đã xóa API cũ nên không còn đường truy cập.”** Có thể còn route ở phiên bản trước, cache, gateway, container cũ hoặc môi trường song song. Cần kiểm tra điểm vào thực tế sau khi triển khai.

## 15. Bài tập thực hành: review một tính năng mới

**Đề bài:** Một nền tảng học tập muốn cho phép giảng viên tải toàn bộ bài nộp của lớp thành tệp ZIP. Nhóm đề xuất:

1. Một API `GET /api/export?courseId=...` được dùng chung cho học viên và giảng viên.
2. API tạo job và worker dùng tài khoản CSDL có quyền quản trị mọi tenant.
3. Tệp ZIP được đặt trong bucket công khai để giảm tải API.
4. Cổng debug của worker sẽ mở tạm thời trên ingress production.
5. Để tiện tích hợp, webhook của bên chấm bài có thể gửi một URL yêu cầu worker tự tải tệp.

**Hãy thực hiện:**

- Liệt kê ít nhất năm điểm/năng lực tạo attack surface và tài sản có thể bị tác động.
- Đánh dấu ranh giới tin cậy cho yêu cầu xuất ZIP, URL ngoài, worker và kho tệp.
- Xác định phần có thể loại bỏ, phần phải thu hẹp quyền, và phần cần lớp kiểm soát bổ sung.
- Viết ba bất biến bảo mật và sáu ca kiểm thử cho những thay đổi được chọn.
- Ghi một rủi ro còn lại sau khi đã giảm attack surface.

### Gợi ý lời giải

**Điểm tấn công:** API xuất dữ liệu, tham số `courseId`, tài khoản quản trị của worker, bucket công khai, cổng debug và URL được đưa tới worker. Mỗi điểm có kiểu đầu vào và quyền tác động khác nhau. URL từ đối tác phải được xem là **dữ liệu chưa tin cậy**, không trở thành chỉ dẫn tự do cho worker truy cập mạng nội bộ hoặc tài nguyên ngoài phạm vi.

**Quyết định:** chỉ cho phép giảng viên có quyền trên lớp xuất ZIP; kiểm tra tenant từ danh tính được xác thực; giới hạn quyền worker, dung lượng job và dữ liệu truy vấn; giữ ZIP riêng tư và tải qua đường có kiểm tra quyền; không công khai cổng debug; nếu chức năng tải URL thực sự cần, phải giới hạn đích được phép và cách xử lý theo rủi ro truy cập ngoài ý muốn.

**Bất biến:** (1) không xuất/tải bài nộp ngoài lớp và tenant được cấp quyền; (2) worker không có quyền quản trị hoặc sửa dữ liệu ngoài nhiệm vụ; (3) dữ liệu bài nộp không được công khai khi tạo job hay gặp lỗi.

**Kiểm thử:** học viên gọi API xuất bị từ chối; giảng viên thay `courseId` chéo lớp bị chặn; người tenant A không xuất được lớp tenant B; worker không thể sửa dữ liệu bằng quyền CSDL thật; URL ZIP không truy cập được khi không có quyền; cổng debug không được mở từ đường công khai. Có thể bổ sung thử URL đầu vào trỏ tới đích không cho phép, job quá giới hạn và lỗi kiểm tra quyền.

**Rủi ro còn lại:** giảng viên có quyền hợp lệ vẫn có thể chia sẻ ZIP sau khi tải. Cần chính sách xuất dữ liệu, giới hạn lưu giữ và giám sát phù hợp; giảm surface không loại bỏ mọi hành vi lạm dụng từ người có quyền.

## 16. Checklist review attack surface

- [ ] Đã xác định tài sản, chức năng và tác nhân hợp lệ?
- [ ] Có danh mục đầy đủ API, cổng, webhook, hàng đợi, kho tệp, IAM, công cụ vận hành và tích hợp?
- [ ] Các ranh giới tin cậy và luồng dữ liệu nhạy cảm được thể hiện rõ trên sơ đồ?
- [ ] Đã phân biệt điểm tiếp cận công khai, nội bộ và quản trị?
- [ ] Mỗi điểm vào có chủ sở hữu và nhu cầu nghiệp vụ rõ ràng?
- [ ] Endpoint legacy, debug, cổng hoặc tích hợp không cần thiết đã được loại bỏ?
- [ ] Các hành động và quyền được giới hạn theo principal, resource, tenant, môi trường và thời gian?
- [ ] Kiểu dữ liệu, định dạng tệp, kích thước, số job và phạm vi xử lý được giới hạn theo nhu cầu?
- [ ] Các đường xuất dữ liệu, URL tải, bản sao, cache và kho tệp có kiểm soát tương ứng?
- [ ] Dịch vụ nền và bên thứ ba được xác minh và giới hạn quyền ở từng ranh giới?
- [ ] Fallback và lỗi phụ thuộc có thể làm mở quyền hoặc công khai dữ liệu không?
- [ ] Có test từ chối, thử quyền dịch vụ thật và kiểm tra tác dụng phụ?
- [ ] Đã kiểm chứng route, cổng, cấu hình và quyền thực tế sau triển khai?
- [ ] Mọi thay đổi thêm chức năng hoặc mở khả năng truy cập đều kích hoạt review lại?
- [ ] Đánh đổi, bằng chứng và rủi ro còn lại được ghi vào quyết định kiến trúc?

## 17. Điểm cần ghi nhớ

**Attack surface trong thiết kế** là tập hợp các đường tương tác, điểm vào, khả năng truy cập và quyền có thể bị lạm dụng để tác động tới tài sản hệ thống. Giảm attack surface bắt đầu bằng **kiểm kê đúng**, **nhận diện ranh giới tin cậy** và **loại bỏ hoặc thu hẹp những gì không cần thiết**. Những điểm bắt buộc phải tồn tại cần được bảo vệ bằng đặc quyền tối thiểu, mặc định an toàn, kiểm tra quyền nhất quán, phòng vệ chiều sâu và xử lý lỗi an toàn. Mỗi quyết định phải đi kèm bằng chứng kiểm chứng ở cả kiến trúc, cấu hình triển khai và đường truy cập thực tế.
