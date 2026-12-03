# Psychological acceptability là gì

> **Chương:** Human factors  
> **Bài học:** Psychological acceptability là gì  
> **Phạm vi:** Secure Design Principles — thiết kế cơ chế bảo mật sao cho con người có thể hiểu, sử dụng đúng và duy trì hành vi an toàn trong công việc hằng ngày.

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **psychological acceptability** trong bảo mật và lý do nguyên tắc này thuộc thiết kế hệ thống an toàn, không chỉ thuộc thiết kế giao diện.
2. Phân tích các trường hợp người dùng vô tình chọn quyền sai, bỏ qua cảnh báo, dùng tài khoản chung hoặc tìm đường vòng do quy trình bảo mật khó sử dụng.
3. Áp dụng **secure defaults, least privilege, fail secure, defense in depth, complete mediation** khi thiết kế luồng đăng nhập, MFA, phân quyền, chia sẻ dữ liệu và quản trị.
4. Thiết kế thông báo, phản hồi lỗi, xác nhận hành động nguy hiểm, cơ chế thu hồi và khôi phục sao cho dễ hiểu nhưng không bỏ qua chính sách.
5. Đưa yêu cầu về hành vi người dùng và độ tin cậy của thông tin vào threat model, API contract và quyết định kiến trúc.
6. Đánh giá chất lượng trải nghiệm bảo mật qua khả năng hiểu, tỷ lệ chọn đúng quyền và tác động thực tế trên server, không chỉ qua số click hay tỷ lệ hoàn tất.
7. Sử dụng checklist và tình huống thực hành để review thiết kế trước triển khai.

## 1. Khái niệm cốt lõi

**Psychological acceptability** là nguyên tắc thiết kế bảo mật yêu cầu các cơ chế bảo vệ phải **dễ hiểu, dễ dùng đúng và phù hợp với cách con người thực hiện công việc**. Người dùng sẽ có khả năng tuân thủ tốt hơn khi thao tác an toàn là thao tác tự nhiên, hợp lý và có kết quả dự đoán được. Ngược lại, nếu bảo mật quá khó dùng, thiếu thông tin hoặc gây bối rối, họ có thể vô tình chọn sai, bỏ qua cảnh báo hoặc tìm cách đi đường vòng.

Nguyên tắc này gắn với các nguyên tắc bảo vệ hệ thống của **Jerome Saltzer và Michael Schroeder**. Ý tưởng không phải loại bỏ mọi trở ngại, mà là thiết kế phần tương tác với biện pháp bảo vệ để con người sử dụng nó **thường xuyên và chính xác**.

Hãy so sánh hai cách chia sẻ tài liệu:

- Giao diện A có một nút “Copy link”. Nhấn vào tự động biến tài liệu thành công khai. Người dùng muốn gửi URL cho hai đồng nghiệp nhưng vô tình mở quyền cho bất kỳ ai có liên kết.
- Giao diện B mặc định giữ tài liệu riêng tư, cho mời hai đồng nghiệp với quyền xem và hiển thị rõ người nào được truy cập. Tùy chọn chia sẻ ra ngoài tổ chức yêu cầu quyết định có chủ đích và phải qua kiểm tra quyền.

Giao diện B có thể cần thêm một thao tác, nhưng người dùng **dễ hoàn thành đúng mục tiêu an toàn** hơn. Đó là psychological acceptability trong thực tế.

### 1.1. Điều nguyên tắc này không khẳng định

| Hiểu nhầm | Diễn giải chính xác |
|---|---|
| “An toàn là càng ít bước càng tốt” | Bước bổ sung có thể cần cho thao tác rủi ro cao nếu có mục đích và giải thích rõ. |
| “Người dùng thích là đủ” | Tỷ lệ hoàn tất cao không chứng minh quyền được cấp đúng hay tài sản được bảo vệ. |
| “Có popup cảnh báo là an toàn” | Cảnh báo chung chung có thể bị bỏ qua; kiểm tra quyền phải được thực thi độc lập. |
| “Đây chỉ là nhiệm vụ của UX designer” | API, policy engine, trạng thái nghiệp vụ, luồng khôi phục và quyền truy cập quyết định kết quả thực. |
| “Người dùng phải đọc tài liệu hướng dẫn trước” | Hệ thống nên làm lựa chọn an toàn dễ nhận biết và mặc định đúng, không dựa hoàn toàn vào trí nhớ. |
| “Hành động bị chặn thì UX đã thất bại” | Từ chối thao tác trái chính sách là cần thiết; thông báo phải giúp người dùng hiểu và xử lý theo kênh hợp lệ. |

### 1.2. Tại sao quan trọng đối với secure design?

Thiết kế an toàn phải bảo vệ dữ liệu và hệ thống trong điều kiện thực tế, bao gồm áp lực công việc, giới hạn chú ý, khác biệt kỹ năng và cả hành vi bị lừa đảo. Một cơ chế đúng về mặt thuật toán vẫn có thể tạo rủi ro nếu con người thường xuyên thao tác sai.

Psychological acceptability giúp khép kín chuỗi:

1. **Chính sách:** ai được phép làm gì trên tài nguyên nào.
2. **Cách trình bày:** người dùng có thấy và hiểu các quyền đó không.
3. **Lựa chọn:** họ có thể thực hiện đúng mục tiêu với mức quyền cần thiết không.
4. **Thực thi:** server có kiểm tra danh tính, tenant và chính sách thực tế không.
5. **Phản hồi:** người dùng có nhận được trạng thái chính xác và biết cách sửa sai không.

Vì vậy, nguyên tắc này liên quan trực tiếp đến ranh giới tin cậy, giảm bề mặt tấn công, mặc định an toàn và xử lý lỗi theo hướng bảo vệ hệ thống.

## 2. Con người là một phần của threat model

Threat model thường mô tả tài sản, tác nhân đe dọa, luồng dữ liệu và ranh giới tin cậy. Với human factors, cần hỏi thêm: **người nào ra quyết định bảo mật, thông tin nào xuất hiện trước họ, họ có thể hiểu nhầm gì, và hệ thống chịu hậu quả gì?**

| Điểm tương tác | Quyết định cần thực hiện | Rủi ro khi thiết kế kém |
|---|---|---|
| Đăng nhập | Có nhận ra trang và yêu cầu xác thực hợp lệ không? | Bị phishing, chấp nhận nhầm yêu cầu MFA. |
| Mời thành viên | Chọn người nhận và quyền nào? | Cấp Editor/Admin thay vì Viewer. |
| Chia sẻ tài liệu | Nội bộ hay công khai, thời hạn bao lâu? | Mở quyền ngoài ý muốn, không thu hồi được bản sao đã tải. |
| Thay đổi cấu hình | Thay đổi ảnh hưởng môi trường/tenant nào? | Bật cấu hình nguy hiểm trong production. |
| Khôi phục tài khoản | Chứng minh quyền sở hữu qua kênh nào? | Đường khôi phục yếu làm mất hiệu quả MFA. |
| Xử lý cảnh báo | Dừng, kiểm tra, báo cáo hay tiếp tục? | Bỏ qua rủi ro vì cảnh báo mơ hồ hoặc dày đặc. |
| Truy cập khẩn cấp | Khi nào dùng break-glass, quyền trong bao lâu? | Lạm dụng quyền, không có phê duyệt và audit. |
| Vận hành CLI/API | Tác động lên đối tượng và môi trường nào? | Xóa dữ liệu hoặc thay quyền sai phạm vi. |

### 2.1. Phân biệt sai sót, đường vòng và lạm dụng

**Sai sót không cố ý:** người dùng nghĩ “Ai có link” nghĩa là đồng nghiệp có link, nhưng thực chất người ngoài tổ chức cũng có thể truy cập.

**Hành vi tìm đường vòng:** quy trình chia sẻ cho đối tác mất nhiều ngày nên nhân viên gửi dữ liệu qua tài khoản cá nhân để hoàn thành công việc.

**Bị thao túng:** kẻ tấn công liên tục gửi yêu cầu MFA khiến người dùng chấp thuận vì muốn dừng thông báo.

**Lạm dụng có chủ đích:** quản trị viên sử dụng quyền khẩn cấp để truy cập dữ liệu ngoài nhiệm vụ.

Ba nhóm đầu nhấn mạnh vai trò của hướng dẫn, điều kiện làm việc và giao diện; nhóm cuối yêu cầu kiểm soát quyền, audit và tách nhiệm vụ. Tất cả đều cần thiết kế dựa trên hành vi con người, nhưng **không thay thế các biện pháp bảo mật ở phía server**.

## 3. Mô hình tinh thần của người dùng và tải nhận thức

**Mental model (mô hình tinh thần)** là cách người dùng tin hệ thống hoạt động. Một giao diện an toàn phải giúp mô hình đó gần với quyền và tác động thực tế.

Nếu một người thấy “Editor” mà không biết Editor có thể xóa, tải xuống hay chia sẻ tiếp hay không, họ không thể lựa chọn quyền chính xác. Nếu nút “Đã lưu” xuất hiện khi thay đổi quyền vẫn đang chờ phê duyệt, họ có thể tưởng tài liệu đã được bảo vệ hoặc đã được chia sẻ.

### 3.1. Nguyên nhân phổ biến gây hiểu nhầm

- Dùng thuật ngữ kỹ thuật như scope, principal, tenant hoặc role mà không giải thích theo kết quả thực.
- Tên vai trò gần giống nhau nhưng có khả năng khác nhau.
- Không hiển thị số lượng người nhận, phạm vi tổ chức hoặc thời hạn quyền.
- Nhiều bước xác nhận có nội dung giống nhau dẫn đến nhấn theo quán tính.
- Báo thành công quá sớm trước khi transaction hoặc tác vụ bất đồng bộ hoàn tất.
- Thông báo lỗi chung chung, khiến người dùng không biết làm gì tiếp.
- Có nhiều đường thao tác cùng mục đích nhưng khác chính sách, gây bất ngờ.

### 3.2. Cách cải thiện

| Vấn đề | Thiết kế phù hợp |
|---|---|
| Tên quyền khó hiểu | Hiển thị tác dụng cụ thể: “Có thể xem và tải xuống, không thể chỉnh sửa”. |
| Không biết phạm vi | Hiển thị tenant, người nhận, tài nguyên, thời hạn và quyền hiện có. |
| Quá nhiều lựa chọn | Đưa lựa chọn an toàn làm mặc định, chỉ hiện nâng cao khi có nhu cầu hợp lệ. |
| Cảnh báo lặp | Chỉ cảnh báo tại ranh giới rủi ro có ý nghĩa; nêu hậu quả cụ thể. |
| Trạng thái không rõ | Phân biệt yêu cầu đã gửi, đang chờ duyệt, đã áp dụng, thất bại và bị từ chối. |
| Không biết sửa sai | Cho xem lại, thu hồi hoặc gửi yêu cầu sửa đổi trong phạm vi được phép. |

Mục tiêu là giảm số lần người dùng phải đoán ý nghĩa bảo mật. Với thao tác rủi ro cao, hệ thống có thể yêu cầu xác nhận nhưng phải giúp người dùng biết chính xác điều mình đang xác nhận.

## 4. Bảy tiêu chí đánh giá psychological acceptability

### 4.1. Rõ ràng

Người dùng hiểu ai có quyền, quyền nào được cấp và điều gì xảy ra sau khi xác nhận. Tên nút mô tả kết quả, không chỉ ghi “OK” hay “Tiếp tục”.

### 4.2. Mặc định an toàn

Tài liệu mới riêng tư; vai trò đề xuất có quyền tối thiểu; quyền quản trị không tự bật; các kênh chia sẻ ngoài có giới hạn. Người dùng chỉ mở rộng quyền khi có chủ đích và đủ điều kiện.

### 4.3. Ma sát tương xứng rủi ro

Đọc tài liệu đã có quyền không cần nhiều hộp thoại. Cấp quyền Admin hoặc xuất dữ liệu nhạy cảm có thể cần xác thực lại, xác nhận chi tiết hoặc người phê duyệt độc lập.

### 4.4. Phản hồi chính xác

Hệ thống phân biệt allowed và completed, queued và delivered, saved và committed. Không báo “Đã chia sẻ” chỉ vì API nhận request khi chưa áp dụng quyền.

### 4.5. Dễ sửa và phục hồi

Người dùng có thể kiểm tra quyền đã cấp, thu hồi khi có quyền, hủy yêu cầu chưa xử lý và biết cách khôi phục tài khoản an toàn. Không hứa có thể thu hồi dữ liệu mà người nhận đã tải.

### 4.6. Nhất quán

Cùng loại quyền có cùng ý nghĩa trên web, mobile, CLI và API. Chính sách thực thi thống nhất giữa màn hình người dùng, admin console và job nền.

### 4.7. Có khả năng tiếp cận

Cơ chế bảo vệ dùng được với bàn phím, công nghệ hỗ trợ, màn hình nhỏ, mạng chậm và phương thức xác thực phù hợp các nhóm người dùng. Không bắt tất cả phải dùng một thiết bị hoặc khả năng cảm giác/vận động duy nhất khi còn phương án đủ bảo vệ.

## 5. Quan hệ với các nguyên tắc bảo mật khác

| Nguyên tắc secure design | Vai trò của psychological acceptability | Ví dụ |
|---|---|---|
| **Least privilege** | Làm quyền tối thiểu dễ chọn và dễ hiểu. | Gợi ý Viewer cho người mới được mời, hiển thị rõ khả năng của Editor. |
| **Secure defaults** | Khi chưa quyết định, trạng thái vẫn an toàn. | Chỉ người được mời có thể xem tài liệu. |
| **Fail secure** | Khi lỗi, không mở quyền; cho người dùng hướng khắc phục hợp lệ. | Policy engine timeout thì không thực hiện cấp quyền. |
| **Defense in depth** | Người dùng có thể sai; nhiều lớp kỹ thuật vẫn giới hạn hậu quả. | Server authorization, MFA, giới hạn quyền, audit. |
| **Complete mediation** | Không có đường UI/CLI/API bỏ qua kiểm soát. | Một request chia sẻ trực tiếp qua API vẫn phải kiểm tra resource và tenant. |
| **Separation of duties** | Người đề xuất và người duyệt hiểu rõ vai trò, trách nhiệm. | Yêu cầu thay quyền quan trọng cần phê duyệt độc lập. |
| **Minimize attack surface** | Tránh buộc người dùng chuyển qua công cụ/đường chia sẻ không được kiểm soát. | Tích hợp quy trình cấp quyền hợp lệ vào sản phẩm. |

Psychological acceptability **không thay cho enforcement**. Giao diện tốt hướng dẫn lựa chọn; tầng đáng tin quyết định lựa chọn đó có được áp dụng không.

## 6. Tình huống trung tâm: chia sẻ tài liệu

Xét nền tảng lưu trữ tài liệu nhiều tenant với ba lựa chọn:

1. Chỉ người được mời.
2. Mọi thành viên của tổ chức.
3. Bất kỳ ai có đường dẫn, nếu chính sách tổ chức cho phép.

Nếu nút “Sao chép liên kết” tự bật lựa chọn thứ ba, người dùng có thể công khai dữ liệu ngoài ý muốn. Thiết kế phù hợp phải tách **sao chép đường dẫn** khỏi **thay đổi phạm vi truy cập**.

### 6.1. Luồng đề xuất

~~~mermaid
flowchart TD
    A["Mở Chia sẻ"] --> B["Mặc định: Chỉ người được mời"]
    B --> C{"Chọn phạm vi"}
    C -->|Mời người cụ thể| D["Nhập người nhận và chọn quyền tối thiểu"]
    C -->|Nội bộ tổ chức| E["Hiển thị rõ phạm vi nội bộ"]
    C -->|Công khai bằng liên kết| F["Nêu rõ rủi ro và giới hạn thời hạn"]
    D --> G["API kiểm tra actor, tenant, resource và policy"]
    E --> G
    F --> G
    G --> H{"Cho phép?"}
    H -->|Không| I["Từ chối và đưa phương án hợp lệ"]
    H -->|Có| J["Áp dụng thay đổi, ghi bằng chứng"]
    J --> K["Hiển thị quyền hiệu lực và cách thu hồi"]
~~~

Để luồng an toàn:

- Khởi đầu ở quyền riêng tư; đề xuất Viewer nếu phù hợp.
- Hiển thị mô tả “Người ngoài tổ chức có đường dẫn có thể truy cập” thay cho nhãn “Public”.
- Khi chia sẻ ngoài, đưa người dùng tới một quyết định có chủ đích; nếu bị cấm theo chính sách, không cho phép bỏ qua bằng nút Continue.
- Giới hạn quyền và thời hạn khi nghiệp vụ cho phép.
- Server kiểm tra danh tính đã xác thực, tenant, tài nguyên và chính sách.
- Phản hồi chỉ khẳng định thành công sau khi thay đổi thực sự được áp dụng.
- Có nơi xem người nhận và thu hồi quyền trong giới hạn kỹ thuật.

### 6.2. So sánh kết quả

| Yếu tố | Thiết kế kém | Thiết kế phù hợp |
|---|---|---|
| Mặc định | Anyone with link | Chỉ người được mời |
| Quyền | Editor không giải thích | Viewer, mô tả khả năng và tùy chọn mở rộng |
| Nhận biết tác động | Không biết ai truy cập được | Hiển thị tổ chức, người nhận, thời hạn |
| Phân quyền | Frontend ẩn nút nên coi là an toàn | Server kiểm tra ở mọi đường thực thi |
| Lỗi | Báo lưu thành công dù API thất bại | Báo chưa áp dụng và đường khắc phục |
| Thu hồi | Khó tìm danh sách truy cập | Có màn hình xem lại và thu hồi |
| Dấu vết | Chỉ ghi click | Audit của thay đổi quyền đã commit |

**Giới hạn cần nói rõ:** thu hồi quyền truy cập mới không đồng nghĩa có thể thu hồi bản sao đã tải về. Thông báo bảo mật phải phản ánh tác động thực tế.

## 7. Cảnh báo và warning fatigue

**Warning fatigue** là hiện tượng người dùng giảm chú ý khi gặp nhiều cảnh báo tương tự, lặp lại hoặc không có giá trị thực tiễn. Một hệ thống có hàng chục popup có thể kém an toàn hơn hệ thống chỉ cảnh báo ở đúng thời điểm.

Thông báo yếu:

> Hoạt động này có thể không an toàn. Bạn có muốn tiếp tục không?

Thông báo hữu ích hơn:

> Bạn sắp cho phép người ngoài tổ chức xem báo cáo nhân sự. Người nhận có thể lưu bản sao. Hãy kiểm tra người nhận và thời hạn trước khi chia sẻ.

Trong trường hợp thao tác hợp lệ, cung cấp “Kiểm tra người nhận”, “Hủy chia sẻ” và nút xác nhận mô tả hành động cụ thể. Nếu chính sách cấm chia sẻ, chỉ đưa các lựa chọn hợp lệ, không có nút vượt chính sách.

### 7.1. Thiết kế ma sát theo rủi ro

| Rủi ro | Ví dụ | Tương tác phù hợp |
|---|---|---|
| Thấp | Xem tài liệu đã có quyền | Ít bước, phản hồi thông thường. |
| Trung bình | Mời đồng nghiệp làm Editor | Hiển thị quyền thực tế và người nhận, cho sửa trước khi xác nhận. |
| Cao | Chia sẻ công khai, xuất dữ liệu lớn | Xác minh mục đích, scope, thời hạn; có thể cần xác thực lại hoặc phê duyệt. |
| Rất cao hoặc bị cấm | Xóa bằng chứng audit, cấp quyền trái policy | Từ chối hoặc theo quy trình phê duyệt bắt buộc, không cho bypass tự ý. |

Các mức này là ví dụ; hệ thống phải dựa trên threat model và chính sách thực tế.

### 7.2. Tránh thúc ép người dùng

Không dùng đếm ngược giả tạo, nút tiếp tục quá nổi bật, nút hủy bị giấu hoặc câu chữ gây sợ hãi để khiến người dùng cấp quyền rộng. Đó là các dạng **dark patterns** tạo ra quyết định thiếu thông tin.

Hệ thống bảo mật nên giúp con người **lựa chọn có hiểu biết**, không tận dụng sự vội vàng hoặc nhầm lẫn.

## 8. Đăng nhập, MFA và phục hồi tài khoản

Cơ chế xác thực mạnh phải đủ thuận tiện để người dùng hợp lệ sử dụng đúng, đồng thời chống các hình thức thao túng.

### 8.1. Hành trình đăng nhập

- Giúp người dùng nhận biết ứng dụng và nguồn yêu cầu xác thực đáng tin.
- Hỗ trợ trình quản lý mật khẩu hoặc passkey khi phù hợp, giảm nhập bí mật thủ công.
- Khi cần MFA, nói rõ hành động nào đang được xác nhận.
- Cho phép từ chối và báo cáo yêu cầu xác thực không nhận ra.
- Sau đăng nhập, thể hiện phiên và mức quyền phù hợp với ngữ cảnh.

### 8.2. MFA không tự động giải quyết mọi rủi ro

Một số phương thức như OTP có thể bị lừa nhập vào trang giả. Push approval có thể bị lạm dụng khi kẻ tấn công liên tục gửi thông báo. Các giải pháp như passkeys/FIDO2/WebAuthn, khi triển khai đúng, có khả năng chống phishing tốt hơn do ràng buộc với nguồn gốc ứng dụng, nhưng cần xem xét hỗ trợ thiết bị và khôi phục.

Không nên thiết kế yêu cầu “Approve?” không có ngữ cảnh. Nên đưa thông tin phù hợp về hành động đang diễn ra và có cách từ chối rõ ràng. Hạn chế yêu cầu lặp, phát hiện hành vi bất thường và bảo vệ phương thức dự phòng.

### 8.3. Khôi phục có thể trở thành đường tấn công chính

Một chính sách MFA mạnh sẽ suy yếu nếu nhân viên hỗ trợ có thể bỏ MFA chỉ bằng thông tin công khai của người dùng. Cơ chế khôi phục cần:

1. Xác minh quyền sở hữu tương xứng với độ nhạy tài khoản.
2. Giới hạn số lần thử, chống social engineering và dò đoán.
3. Cung cấp con đường cho người mất thiết bị hoặc khó tiếp cận phương thức chính.
4. Thông báo trạng thái và hành động an toàn tiếp theo.
5. Ghi lại thay đổi phương thức xác thực và sự kiện khôi phục nhạy cảm.

Psychological acceptability bao gồm **cả tình huống thất bại**: mất thiết bị, mạng kém, token hết hạn hoặc không thể thực hiện một bước bảo mật.

## 9. Least privilege phải được diễn đạt thành khả năng hiểu được

Các vai trò Viewer, Editor, Admin không nhất thiết có cùng nghĩa trong mọi hệ thống. Người dùng có thể không biết Editor có quyền chia sẻ lại hoặc xóa hay không.

| Nhãn | Nội dung cần làm rõ |
|---|---|
| Viewer | Có thể xem, tải xuống, in, sao chép hay chia sẻ lại không? |
| Editor | Có thể sửa, xóa, thay đổi quyền hoặc xuất dữ liệu không? |
| Admin | Quản lý người dùng, chính sách, thanh toán, audit và dữ liệu tới mức nào? |

Một thiết kế tốt cho phép chọn quyền hẹp theo **tài nguyên cụ thể**, có thời hạn khi cần và có cách xem lại. Nếu chỉ cần sửa một báo cáo trong tuần, không nên khuyến khích xin quyền quản trị toàn bộ workspace.

### 9.1. Cấp quyền đúng thời điểm

Ứng dụng có thể xin quyền khi người dùng bắt đầu sử dụng tính năng cần quyền đó, giải thích mục đích và phạm vi thay vì xin toàn bộ quyền ngay khi mở ứng dụng. Khi người dùng từ chối, chức năng liên quan có thể không hoạt động, nhưng UI cần giải thích trung thực.

### 9.2. Permission fatigue

Nếu một ứng dụng liên tục xin quyền camera, clipboard, file, vị trí hoặc đồng bộ ngoài tổ chức mà không gắn với nhu cầu, người dùng có thể chấp nhận theo quán tính.

Giảm rủi ro bằng cách xin quyền theo ngữ cảnh, chỉ xin phạm vi cần thiết, thể hiện thời hạn và cho phép xem lại/thu hồi. Không dùng quyền không liên quan làm điều kiện cho một chức năng chỉ để tăng tỷ lệ chấp thuận.

## 10. Fail secure với phản hồi hữu ích

Giả sử policy engine không phản hồi khi người dùng đổi vai trò một thành viên. Theo nguyên tắc **fail secure**, hệ thống không cho phép thao tác nếu chưa xác minh được quyền.

Nhưng thông báo “Something went wrong” có thể khiến người dùng thử đường thao tác ngoài quy trình. Một phản hồi tốt phải:

- Nêu trạng thái thực: quyền **chưa được thay đổi** nếu transaction chưa commit.
- Giải thích ở mức an toàn: không thể xác minh quyền hoặc chính sách không cho phép.
- Cho hành động tiếp theo: thử lại sau, kiểm tra trạng thái hoặc liên hệ hỗ trợ đúng kênh.
- Không tiết lộ tên service nội bộ, stack trace, token hay thông tin của người dùng khác.
- Tránh cho phép override quyền từ frontend.

| Tình huống | Thông báo phù hợp |
|---|---|
| Không được phép chia sẻ ngoài | “Chính sách tổ chức không cho phép chia sẻ tài liệu này ra ngoài. Bạn có thể gửi yêu cầu phê duyệt.” |
| Policy engine lỗi | “Không thể xác minh quyền lúc này. Thay đổi chưa được thực hiện.” |
| Yêu cầu chờ duyệt | “Yêu cầu đã gửi và đang chờ duyệt. Quyền chưa được cấp.” |
| Quyền đã commit | “Đã cấp quyền xem cho hai thành viên trong tổ chức.” |

Trạng thái tương ứng phải được xác minh bằng nguồn đáng tin, không chỉ dựa vào hành động nhấn nút.

## 11. Ranh giới tin cậy: UI hướng dẫn, server thực thi

Frontend có thể giúp người dùng chọn đúng quyền, nhưng không phải điểm thực thi kiểm soát đáng tin. Người dùng hoặc kẻ tấn công có thể sửa request, gọi API trực tiếp hoặc dùng công cụ ngoài UI.

~~~mermaid
flowchart LR
    U["Người dùng"] --> UI["UI: giải thích quyền và hậu quả"]
    UI --> API["API: xác thực, validate input"]
    API --> P["Policy: principal, tenant, resource, action"]
    P --> D{"Được phép?"}
    D -->|Không| X["Từ chối và phản hồi an toàn"]
    D -->|Có| DB["Thực thi thay đổi, ghi bằng chứng"]
    DB --> UI
    X --> UI
~~~

Những điều cần bảo đảm:

- Principal và tenant được lấy từ ngữ cảnh đã xác thực, không tin actor_id hoặc tenant_id do client tự khai.
- API kiểm tra quyền trên tài nguyên thực, không chỉ dựa vào role hiện ở giao diện.
- Mọi đường thực thi, gồm web, mobile, CLI, job nền và admin tool, đều áp dụng cùng kiểm soát cần thiết.
- UI không thể dùng trường tùy ý như is_approved hoặc bypass_policy để cấp quyền.
- Phản hồi kết quả dựa trên trạng thái transaction và nghiệp vụ thực tế.
- Sự kiện security/audit nhạy cảm được ghi nhận theo chính sách độ bền.

### 11.1. Pseudocode: cấp quyền chia sẻ

~~~python
# Pseudocode minh họa, chưa phải implementation hoàn chỉnh.

def share_document(request):
    principal = authenticate_and_verify(request)

    document = load_document_in_tenant(
        document_id=request.document_id,
        tenant_id=principal.tenant_id,
    )
    if document is None:
        raise NotFound()

    proposal = validate_share_proposal(
        recipients=request.recipients,
        permission=request.permission,
        expiration=request.expiration,
    )

    decision = authorize(
        principal=principal,
        action="document.share",
        resource=document,
        proposal=proposal,
    )

    if not decision.allowed:
        record_security_denial(
            principal_id=principal.id,
            resource_id=document.id,
            reason_code=decision.safe_reason_code,
        )
        raise Forbidden()

    with database.transaction() as tx:
        effective = tx.apply_permissions(
            document_id=document.id,
            tenant_id=principal.tenant_id,
            proposal=proposal,
        )
        tx.insert_security_outbox({
            "action": "document.share",
            "actor_id": principal.id,
            "tenant_id": principal.tenant_id,
            "resource_id": document.id,
            "outcome": "committed",
        })

    return {
        "status": "applied",
        "effective_permissions": effective.safe_summary,
    }
~~~

Trong ví dụ, giao diện hướng dẫn chọn quyền nhưng server vẫn quyết định. Một triển khai thực tế cần xử lý lỗi xác thực, policy timeout, phiên bản tài nguyên và nghĩa vụ lưu audit cụ thể. Không đánh dấu thành công trước khi thay đổi quyền thực sự được commit.

## 12. Thiết kế xác nhận cho hành động nguy hiểm

Các thao tác như xóa dữ liệu nhiều người dùng, cấp Admin, đổi khóa bảo mật hoặc mở chia sẻ công khai có thể cần thêm ma sát. **Ma sát có ý nghĩa** phải trả lời những điều người dùng cần biết.

1. Đang thao tác trên tài nguyên, tenant và môi trường nào?
2. Những người dùng hoặc dữ liệu nào sẽ bị ảnh hưởng?
3. Có thể đảo ngược không? Nếu được, bằng cách nào?
4. Cần quyền nào và ai đã phê duyệt?
5. Xác nhận này sẽ dẫn đến hành động thực tế gì?

Ví dụ:

- Mơ hồ: “Bạn có chắc không? OK / Cancel”.
- Rõ: “Xóa vĩnh viễn 14 tài liệu khỏi workspace Kế toán. Không thể khôi phục từ giao diện sau thao tác này. Xóa 14 tài liệu / Hủy”.

Nếu còn khả năng phục hồi từ bản sao lưu, phải giải thích chính xác theo thiết kế, tránh hứa hẹn quá mức. Việc yêu cầu gõ lại tên tài nguyên chỉ là một cách giảm nhầm lẫn; **không thay thế quyền, kiểm tra policy hay phê duyệt độc lập**.

### 12.1. Phê duyệt hai người

Với thao tác nhạy cảm, người đề xuất và người duyệt có thể phải là hai chủ thể độc lập. Giao diện cần làm rõ phạm vi, lý do, thời hạn và bằng chứng để người duyệt đánh giá. Nếu hiển thị hàng chục yêu cầu “Approve” không đủ thông tin, hệ thống đang khuyến khích phê duyệt theo quán tính.

Server phải kiểm tra điều kiện phân tách nhiệm vụ khi chính sách yêu cầu; tự kiểm tra qua UI không đủ.

## 13. Break-glass: truy cập khẩn cấp dễ dùng nhưng không thành đường tắt

Break-glass cho phép xử lý một số tình huống khẩn cấp khi quy trình thông thường không đáp ứng kịp. Tính dễ sử dụng cần đi cùng giới hạn rõ ràng.

Một luồng hợp lý gồm:

1. Chỉ người có điều kiện phù hợp mới thấy và được phép dùng chức năng.
2. Hiển thị quyền tạm, phạm vi tài nguyên, thời hạn và rủi ro.
3. Yêu cầu lý do/ticket và xác thực hoặc phê duyệt thêm nếu chính sách quy định.
4. Cấp quyền tối thiểu, tự hết hạn khi có thể.
5. Ghi actor thật, action, resource, outcome; cảnh báo cho nhóm giám sát.
6. Có review sau phiên và cách kết thúc phiên ngay khi công việc xong.

Nếu sử dụng break-glass thường xuyên chỉ vì quy trình thường ngày quá chậm, đó là tín hiệu cần cải thiện thiết kế và vận hành. Không nên biến đặc quyền khẩn cấp thành con đường tiện lợi mặc định.

## 14. Khả năng tiếp cận là một phần của bảo mật thực tế

Một người không thể sử dụng MFA hoặc thao tác xác nhận do rào cản tiếp cận có thể phải dùng tài khoản của người khác hoặc nhờ người lạ thực hiện thay. Điều đó tạo rủi ro danh tính và trách nhiệm.

Các tình huống cần xem xét:

- Mã OTP hết hạn quá nhanh đối với người cần thêm thời gian hoặc dùng công nghệ hỗ trợ.
- Trạng thái lỗi/chấp thuận chỉ thể hiện qua màu sắc.
- Nút quan trọng không thể thao tác bằng bàn phím.
- Captcha không có phương án phù hợp và đủ an toàn.
- Thông báo lỗi biến mất trước khi screen reader đọc xong.
- Luồng phục hồi bắt buộc điện thoại thông minh trong khi nhóm người dùng không có thiết bị phù hợp.
- Câu chữ bảo mật không được bản địa hóa hoặc dịch gây hiểu sai phạm vi quyền.

Giải pháp gồm hỗ trợ bàn phím và công nghệ hỗ trợ, nhãn và trạng thái dễ đọc, thời gian thao tác hợp lý, hướng dẫn có thể xem lại và phương thức khôi phục thay thế với mức bảo đảm tương xứng.

**Thiết kế có khả năng tiếp cận không phải hạ mức bảo mật.** Mục tiêu là cung cấp cách hợp lệ để nhiều nhóm người dùng thực hiện cùng yêu cầu an toàn.

## 15. Psychological acceptability cho quản trị viên và kỹ sư

Nguyên tắc này không chỉ dành cho web UI của người dùng cuối. Developer, SRE và quản trị viên cũng mắc lỗi khi giao diện hoặc công cụ thiếu thông tin.

### 15.1. Admin console

- Hiển thị rõ môi trường test, staging và production bằng nhiều dấu hiệu.
- Cho xem trước diff cấu hình, quyền mới và số tài nguyên bị ảnh hưởng.
- Giới hạn quyền và thời hạn của session quản trị.
- Có approval và rollback khi chính sách, loại thay đổi và tính chất hệ thống cho phép.
- Ghi audit thay đổi ở nguồn đáng tin, không chỉ ghi lượt nhấn của UI.

### 15.2. CLI và automation

- Tên lệnh diễn đạt hành động cụ thể, tránh tùy chọn mơ hồ.
- Lệnh phá hủy hiển thị resource ID, tenant, region, số lượng và môi trường trước khi xác nhận nếu thao tác có rủi ro.
- Có chế độ xem trước phù hợp cho thay đổi nhiều đối tượng.
- Không mặc định production cho lệnh có tác động lớn nếu không thực sự cần.
- Không yêu cầu dán secret vào nơi dễ lưu lịch sử terminal hoặc log.
- API trả lỗi có mã nguyên nhân an toàn và hướng khắc phục.

Quy tắc cấp quyền vẫn được thực thi trên server, kể cả khi gọi từ script hoặc tài khoản dịch vụ. Một CLI dễ sử dụng sai có thể trở thành nguyên nhân trực tiếp của sự cố toàn vẹn dữ liệu.

## 16. Đo lường hiệu quả thay vì chỉ đếm click

Một luồng nhanh chưa chắc là luồng bảo mật tốt. Nếu người dùng có thể cấp Admin trong một click mà không hiểu phạm vi, tỷ lệ hoàn tất cao có thể là tín hiệu xấu.

| Chỉ số | Câu hỏi cần trả lời | Giới hạn |
|---|---|---|
| Task success | Người dùng có hoàn thành nhiệm vụ **hợp lệ** không? | Thành công phải bao gồm đúng quyền và đúng tài nguyên. |
| Decision accuracy | Người dùng có chọn đúng người nhận, vai trò và thời hạn? | Cần kịch bản có mục tiêu rõ và kiểm tra trạng thái server. |
| Security error rate | Có bao nhiêu thao tác nhầm gây cấp quyền quá rộng? | Cần phân biệt quyền rộng được phê duyệt với sai sót. |
| Recovery effectiveness | Người dùng có nhận ra và sửa sai kịp thời? | Thu hồi quyền không thu hồi được bản sao đã tải. |
| Warning comprehension | Người dùng hiểu cảnh báo và hành động tiếp theo? | Không suy luận từ tỷ lệ bấm “Continue”. |
| MFA usability | Người dùng hợp lệ thiết lập, đăng nhập, khôi phục thành công? | Không giảm kiểm tra khôi phục chỉ để tăng tỷ lệ hoàn tất. |
| Unsafe workarounds | Có dùng tài khoản chung, gửi file ngoài hệ thống? | Điều tra nguyên nhân quy trình khó dùng, không chỉ đổ lỗi người dùng. |
| Support burden | Có bao nhiêu ticket do khó hiểu quyền, MFA, phê duyệt? | Ít ticket có thể do người dùng không biết hoặc ngại báo cáo. |

### 16.1. Kiểm thử với nhiệm vụ thực tế

Một bài kiểm thử khả năng sử dụng:

> “Chỉ cho hai đồng nghiệp thuộc phòng Kế toán xem báo cáo trong bảy ngày. Không cho họ chỉnh sửa, chia sẻ tiếp hoặc cho người ngoài tổ chức xem.”

Cho người tham gia thực hiện trên hệ thống thử nghiệm; sau đó kiểm tra **quyền thực tế được server lưu**. Quan sát chỗ họ dừng, nhầm lẫn, tra cứu hoặc xin trợ giúp. Hỏi họ giải thích ai hiện có quyền và cách thu hồi.

Nên thử với người mới, người thường xuyên sử dụng, quản trị viên và người có nhu cầu tiếp cận khác nhau. Không chỉ chọn những người đã biết sản phẩm.

### 16.2. A/B test có guardrails

Có thể thử nghiệm cách diễn đạt và bố cục của luồng cấp quyền, nhưng cần giữ authorization, logging bắt buộc và chính sách rủi ro. Không tự ý tạo nhóm thử nghiệm với chế độ công khai mặc định làm lộ dữ liệu thật.

Đo tác động đến quyền thực, khả năng hiểu và lỗi thao tác; xác định tiêu chí dừng khi xuất hiện hành vi không an toàn tăng rõ rệt.

## 17. Tình huống: quy trình cấp quyền khó dùng khiến nhân viên dùng đường vòng

**Bối cảnh:** Nhóm dự án cần chia sẻ báo cáo với đối tác bên ngoài. Quy định yêu cầu phê duyệt trước khi mở quyền. Quy trình hiện tại có nhiều biểu mẫu, không có trạng thái và thường mất vài ngày. Một số nhân viên gửi báo cáo bằng email cá nhân.

Phân tích:

- Chính sách bảo vệ dữ liệu có mục đích, nhưng người dùng thiếu một con đường hợp lệ và khả thi để đạt mục tiêu.
- Không rõ người duyệt, thời gian và trạng thái nên người dùng khó lên kế hoạch.
- Thiếu khả năng chia sẻ trong thời gian ngắn, theo đúng đối tác hoặc đúng dữ liệu.
- Gửi file qua kênh ngoài làm giảm khả năng thu hồi và điều tra truy cập.

### 17.1. Cải tiến

1. Tạo yêu cầu ngay trong tài liệu, tự xác định tenant/resource từ nguồn tin cậy.
2. Gợi ý quyền xem và thời hạn ngắn; chỉ cho mở rộng khi có nhu cầu và chính sách cho phép.
3. Hiển thị người duyệt, trạng thái pending, quyết định và lý do an toàn.
4. Cho người duyệt xem phạm vi, tác động và lịch sử phù hợp.
5. Server chỉ cấp quyền đúng phạm vi đã được phê duyệt.
6. Có danh sách quyền hiệu lực, chức năng thu hồi và security audit.
7. Đo thời gian phê duyệt, số yêu cầu bỏ dở và dấu hiệu dùng kênh ngoài.

Cải tiến không đòi hỏi bỏ chính sách. Nó biến quy trình tuân thủ thành con đường dễ thực hiện đúng và có thể kiểm tra.

## 18. Tình huống: phê duyệt nhầm push MFA

**Bối cảnh:** Quản trị viên nhận liên tục thông báo MFA vì kẻ tấn công có mật khẩu và thử đăng nhập. Người dùng cuối cùng bấm Approve để thông báo ngừng hiện.

Hệ thống có MFA nhưng chưa xử lý đầy đủ vấn đề human factors.

### 18.1. Kiểm soát phối hợp

- Ưu tiên xác thực có khả năng chống phishing phù hợp khi khả thi, ví dụ FIDO2/passkey.
- Giới hạn lượng yêu cầu và phát hiện nhiều lần từ chối hoặc yêu cầu lặp bất thường.
- Hiển thị ngữ cảnh hành động mà người dùng có thể đối chiếu.
- Có nút từ chối và báo cáo dễ thấy; không buộc chia sẻ mã cho bộ phận hỗ trợ.
- Cân nhắc xác nhận gắn với giao dịch/thiết bị theo khả năng hệ thống.
- Bảo vệ đường khôi phục và nhân viên hỗ trợ trước social engineering.

### 18.2. Điều cần đo

Không chỉ đếm người bật MFA. Cần xem số phê duyệt nhầm trong bài kiểm thử, khả năng nhận ra yêu cầu lạ, số lần báo cáo, tình huống khóa tài khoản và chất lượng khôi phục.

## 19. Phản hồi lỗi và trạng thái của tác vụ bất đồng bộ

Nhiều thao tác trong hệ thống hiện đại chỉ được **xếp hàng** khi người dùng nhấn nút. Export, gửi lời mời, thay cấu hình hoặc xóa dữ liệu có thể được worker xử lý sau.

Một UI có psychological acceptability tốt cần tránh nhầm:

~~~text
requested  ->  authorized  ->  queued  ->  processing
                                          ->  completed
                                          ->  failed
                                          ->  cancelled
~~~

Tùy kiến trúc, trạng thái cụ thể có thể khác; điều quan trọng là diễn đạt trung thực.

| Trạng thái | Nội dung cho người dùng |
|---|---|
| Requested | Yêu cầu đã được nhận. |
| Pending approval | Chưa có quyền/tác động; đang chờ quyết định. |
| Queued | Đã xếp hàng; chưa chắc đã thực thi. |
| Processing | Hệ thống đang xử lý; có nơi xem trạng thái. |
| Completed | Tác động đã được xác nhận theo định nghĩa nghiệp vụ. |
| Failed | Chưa hoàn tất; hiển thị bước tiếp theo và trạng thái phần đã xử lý nếu có. |
| Cancelled | Yêu cầu đã hủy; nói rõ phần nào không thể thu hồi nếu có. |

Một hành động export “completed” có thể chỉ nghĩa file đã được tạo, **không nhất thiết đã được tải về**. Một thông báo như “Dữ liệu đã được gửi an toàn” phải có bằng chứng tương ứng, không suy luận từ API 202.

## 20. Checklist review kiến trúc trước triển khai

- [ ] Đã xác định người dùng mục tiêu, công việc hợp lệ và các ranh giới tin cậy liên quan.
- [ ] Đã liệt kê những quyết định bảo mật mà người dùng, quản trị viên và nhân viên hỗ trợ phải thực hiện.
- [ ] Quyền tối thiểu và cấu hình an toàn là mặc định; quyền rộng cần quyết định có chủ đích.
- [ ] Tên quyền diễn giải khả năng thực tế thay vì chỉ nhãn kỹ thuật.
- [ ] Hiển thị đúng người nhận, tenant, tài nguyên, thời hạn và hậu quả của thao tác.
- [ ] Có phản hồi rõ cho pending, denied, failed, committed và completed.
- [ ] Cảnh báo chỉ xuất hiện khi có rủi ro có ý nghĩa, với hành động tiếp theo hợp lệ.
- [ ] Không có giao diện thao túng thúc đẩy người dùng cấp quyền quá rộng.
- [ ] MFA và khôi phục phù hợp mức rủi ro; có cách từ chối yêu cầu đáng ngờ.
- [ ] Người dùng hợp lệ có thể hoàn thành công việc mà không cần tài khoản chung hoặc kênh chia sẻ ngoài kiểm soát.
- [ ] Backend thực thi authentication, authorization, tenant isolation và policy độc lập với frontend.
- [ ] Khi không xác minh được quyền, hệ thống từ chối/hoãn theo fail secure và giải thích chính xác.
- [ ] Tác vụ nguy hiểm có xác nhận về tác động, giới hạn quyền, phê duyệt và audit theo chính sách.
- [ ] Có khả năng xem lại và thu hồi quyền, đồng thời nói rõ giới hạn của việc thu hồi.
- [ ] Đã thử nghiệm khả năng tiếp cận, bản địa hóa, thiết bị và trạng thái lỗi.
- [ ] Đã thử nghiệm lựa chọn quyền trên trạng thái server, không chỉ qua click log.
- [ ] Có chỉ số về nhầm quyền, phê duyệt sai, đường vòng và chất lượng khôi phục.
- [ ] Rủi ro còn lại và người chịu trách nhiệm đã được ghi vào quyết định kiến trúc.

### 20.1. Mẫu quyết định kiến trúc

~~~text
Quyết định: Thiết kế lại chức năng chia sẻ tài liệu ra ngoài tổ chức.
Mục tiêu: Hỗ trợ cộng tác hợp lệ nhưng giới hạn lộ dữ liệu.
Tài sản: Tài liệu nội bộ và dữ liệu theo tenant.
Người dùng: Nhân viên, quản trị viên, người phê duyệt.
Rủi ro: Chia sẻ công khai do nhầm lẫn, cấp quyền quá rộng, đường vòng.
Mặc định: Chỉ người được mời; đề xuất quyền Viewer.
Giao diện: Hiển thị người nhận, quyền, phạm vi, thời hạn, trạng thái.
Kiểm soát: Server authorize theo actor, tenant, resource và policy.
Thao tác cao rủi ro: Xác thực bổ sung/phê duyệt theo chính sách.
Khi lỗi: Không áp dụng nếu không xác minh được quyền.
Phản hồi: Phân biệt pending, denied, applied; hỗ trợ xem và thu hồi.
Bằng chứng: Audit thay đổi quyền đã commit và truy cập nhạy cảm.
Tiếp cận: Bàn phím, screen reader, thông báo rõ, hỗ trợ đa ngôn ngữ.
Kiểm thử: Spoofed actor, cross-tenant, rollback, chọn sai phạm vi.
Chỉ số: Quyền cấp sai, thời gian hoàn tất hợp lệ, tỷ lệ dùng đường vòng.
Owner: Product, Security, UX, Development, Operations.
Rủi ro còn lại: Không thu hồi được bản sao tài liệu đã tải.
~~~

Đây là mẫu tham khảo. Nội dung triển khai thực tế phải gắn với chính sách dữ liệu, mô hình quyền, yêu cầu độ bền và hoạt động vận hành của hệ thống.

## 21. Bài tập áp dụng

**Bối cảnh:** Bạn xây một nền tảng SaaS đa tenant. Quản trị viên có thể mời người dùng, cấp Editor, xuất dữ liệu, chia sẻ liên kết và bật quyền hỗ trợ khẩn cấp. Nhóm sản phẩm muốn mọi tính năng chỉ một click để tăng tỷ lệ hoàn tất.

Hãy thiết kế:

1. Những thao tác nào nên giữ ít ma sát? Thao tác nào cần bước xác nhận hoặc phê duyệt?
2. Quyền mặc định của người được mời nên thế nào? Làm sao giải thích Editor, Admin và thời hạn?
3. Giao diện chia sẻ ngoài tổ chức phải nêu hậu quả nào để tránh hiểu nhầm?
4. Khi policy engine timeout, UI và API phải phản hồi ra sao?
5. Cách chống push MFA fatigue và bảo vệ đường khôi phục tài khoản?
6. Luồng break-glass nào giúp xử lý khẩn cấp nhưng vẫn giới hạn đặc quyền và lưu bằng chứng?
7. Bạn sẽ kiểm tra người dùng hiểu và cấp đúng quyền như thế nào trong môi trường test?
8. Nếu nhân viên tiếp tục gửi dữ liệu qua kênh ngoài, bạn sẽ xem xét lại quy trình và hệ thống ở đâu?

**Gợi ý:** Giữ nhanh các thao tác đọc hợp lệ; đề xuất quyền tối thiểu; đặt cảnh báo và phê duyệt vào thao tác rủi ro cao; xác minh quyền ở phía server; cung cấp trạng thái và đường khắc phục rõ; đo kết quả quyền thực; nghiên cứu vì sao người dùng chọn đường vòng để cải thiện con đường hợp lệ.

## 22. Kết luận

**Psychological acceptability** là nguyên tắc yêu cầu biện pháp bảo mật phải phù hợp với khả năng hiểu và hành vi thực tế của con người để họ có thể **làm đúng một cách tự nhiên, nhất quán và có chủ đích**. Nó hiện diện trong cách đặt mặc định, tên quyền, thông báo rủi ro, MFA, khôi phục tài khoản, cấp quyền, thao tác quản trị và khả năng sửa sai.

Một thiết kế tốt kết hợp **dễ sử dụng đúng** với **thực thi kiểm soát kỹ thuật đáng tin**. UI giúp người dùng lựa chọn; server kiểm tra chính sách; quy trình phản hồi đúng trạng thái; các lớp phòng vệ còn lại giảm thiệt hại nếu con người nhầm lẫn hoặc bị thao túng.

Khi review một cơ chế bảo mật, hãy hỏi: **“Người dùng đang muốn làm gì, họ có thật sự hiểu quyền và hậu quả của lựa chọn này không, con đường an toàn có dễ thực hiện nhất không, và điều gì bảo vệ hệ thống nếu họ thao tác sai?”** Câu trả lời sẽ cho thấy psychological acceptability đã được đưa vào thiết kế hay vẫn còn là điểm rủi ro.
