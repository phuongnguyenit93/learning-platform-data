# Rút lại đồng ý

## 1. Vì sao khả năng rút lại đồng ý là một phần cốt lõi của quyền riêng tư?

Khi một người cho phép tổ chức xử lý dữ liệu cá nhân cho một mục đích, sự đồng ý không nên biến thành một quyết định không thể thay đổi. **Rút lại đồng ý (withdrawal of consent)** là việc cá nhân chấm dứt sự cho phép đã đưa ra đối với hoạt động xử lý dựa trên đồng ý, trong phạm vi pháp luật áp dụng. Một hệ thống tôn trọng quyền riêng tư phải cho phép thực hiện quyết định này bằng thao tác dễ hiểu và khiến quyết định **có hiệu lực trong luồng xử lý thực tế**, không chỉ trên giao diện.

Ví dụ, người học bật tùy chọn nhận bản tin khóa học. Sau đó người học tắt tùy chọn. Nếu giao diện hiển thị đã tắt nhưng dịch vụ gửi thư, hàng đợi email hoặc SDK phân tích vẫn tiếp tục xử lý cho mục đích đã rút, quyền lựa chọn chưa được thực thi đầy đủ.

Trong chương **Đồng ý và lựa chọn** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài **Rút lại đồng ý** liên kết trực tiếp với vòng đời dữ liệu: **xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa pháp lý và phạm vi hiệu lực của rút lại đồng ý.
2. Phân biệt **rút đồng ý** với **phản đối xử lý, từ chối tiếp thị, thay đổi tùy chọn, thu hồi quyền thiết bị và yêu cầu xóa**.
3. Thiết kế cơ chế rút đồng ý **dễ tìm, dễ thao tác, không gây áp lực và không buộc cá nhân vượt rào cản bất hợp lý**.
4. Xây dựng mô hình trạng thái, bản ghi chứng minh lựa chọn và cơ chế chặn xử lý trong backend.
5. Lan truyền quyết định rút đồng ý tới các hệ thống nội bộ, hàng đợi, SDK, processor và bên nhận liên quan.
6. Xử lý trường hợp offline, nhiều thiết bị, phiên đăng nhập khác nhau, lỗi đồng bộ và tác vụ đang chạy.
7. Xác định việc gì phải dừng, dữ liệu nào có thể cần xóa/hạn chế và dữ liệu nào còn căn cứ lưu giữ riêng.
8. Lập checklist, kịch bản kiểm thử và sàng lọc nhu cầu PIA/DPIA cho luồng xử lý dựa trên sự đồng ý.

> **Lưu ý pháp lý:** Các nguyên tắc của GDPR, như Điều 7(3), được dùng làm ví dụ rõ ràng. Pháp luật Việt Nam và những khuôn khổ khác có quy định riêng về sự đồng ý, rút lại, thông báo, chứng minh và trách nhiệm. Không được đồng nhất máy móc cơ sở pháp lý, thời hạn hoặc ngoại lệ giữa các quốc gia. Tài liệu hướng dẫn tư duy và thiết kế; quyết định áp dụng thực tế cần dựa vào luật đang có hiệu lực và từng hoạt động.

## 2. Rút lại đồng ý là gì và áp dụng khi nào?

Một người có thể cho phép xử lý dữ liệu cá nhân cho một hoặc nhiều mục đích cụ thể. Nếu hoạt động **thực sự dựa trên đồng ý như cơ sở hoặc điều kiện xử lý**, người đó cần có cách rút lại sự đồng ý ấy theo yêu cầu pháp luật áp dụng.

**Ví dụ:** Một nền tảng học hỏi riêng:

- Cho phép gửi email về ưu đãi khóa học.
- Cho phép sử dụng lịch sử đã hoàn thành để cá nhân hóa gợi ý tùy chọn.
- Cho phép một số công cụ đo lường hoặc lưu trữ/truy cập thông tin trên thiết bị khi có yêu cầu đồng ý theo luật áp dụng.

Người học có thể rút một sự đồng ý nhưng giữ sự đồng ý khác. Khi rút quyền nhận email ưu đãi, nền tảng không nên mặc nhiên xóa tài khoản hoặc chặn truy cập bài học nếu hai hoạt động không phụ thuộc hợp lệ vào nhau.

### 2.1. Phạm vi là theo mục đích, không chỉ theo công ty

Một tổ chức có thể xử lý email đồng thời để **đăng nhập**, **gửi thông báo học vụ** và **tiếp thị**. Nếu chỉ mục đích tiếp thị dựa trên đồng ý và người học rút đồng ý tiếp thị, hoạt động tiếp thị liên quan phải được dừng trong phạm vi tương ứng. Những hoạt động khác có thể tiếp tục **nếu có căn cứ hợp lệ riêng và không dùng dữ liệu trái mục đích**.

Do đó hệ thống cần biết **đồng ý đối với mục đích nào, loại dữ liệu nào, bên nhận nào, phiên bản thông báo nào và trạng thái hiện tại ra sao**.

### 2.2. Không biến một quyền thành cớ gây bất lợi không cần thiết

Nếu một tính năng hoàn toàn tùy chọn yêu cầu đồng ý, tổ chức không nên áp đặt hậu quả bất hợp lý khi người dùng rút đồng ý, như khóa toàn bộ tài khoản chỉ vì họ không muốn nhận quảng cáo.

Mặt khác, nếu một chức năng **thực sự không thể hoạt động** nếu thiếu việc xử lý nhất định, việc rút đồng ý có thể làm tính năng đó không còn khả dụng. Cần giải thích đúng tác động chức năng và kiểm tra tính hợp lệ của việc chọn đồng ý làm căn cứ ngay từ đầu, không dùng lời đe dọa để ép người dùng tiếp tục đồng ý.

## 3. Các nguyên tắc tiêu biểu theo GDPR Điều 7(3)

Theo **GDPR Điều 7(3)**:

1. Chủ thể dữ liệu có quyền **rút lại đồng ý bất kỳ lúc nào**.
2. Việc rút lại **không ảnh hưởng đến tính hợp pháp của xử lý dựa trên đồng ý trước thời điểm rút**.
3. Trước khi đồng ý, cá nhân phải được thông tin về quyền rút lại.
4. Việc rút lại phải **dễ dàng như việc đưa ra đồng ý**.

Bốn yếu tố này tạo ra yêu cầu vừa mang tính **pháp lý**, vừa mang tính **thiết kế sản phẩm và hệ thống**.

### 3.1. “Bất kỳ lúc nào” và tác động vận hành

Người dùng không nên bị buộc đợi hết chu kỳ hợp đồng, kỳ học hoặc thời gian quảng cáo để thay đổi quyết định nếu hoạt động thực sự dựa trên đồng ý có thể rút theo luật.

Tuy nhiên, **khả năng tiếp nhận yêu cầu ngay** và **thời điểm mọi hệ thống hạ nguồn hoàn thành thao tác** là hai vấn đề vận hành cần được thiết kế. Việc xử lý phải ngừng theo nghĩa vụ áp dụng, và hệ thống cần có cơ chế kiểm soát độ trễ, hàng đợi, lỗi kỹ thuật. Không nên tự tuyên bố một thời hạn chung giống nhau cho mọi khuôn khổ pháp lý.

### 3.2. Không có hiệu lực hồi tố đối với xử lý đã hợp pháp

Giả sử người học đã đồng ý nhận bản tin và nhận hai email trước khi rút. Việc rút đồng ý hôm nay **không tự biến** hai email đã gửi hợp lệ trước đó thành hành vi trái luật.

Nhưng điều này cũng **không có nghĩa** tổ chức được tiếp tục gửi các email marketing mới hoặc tiếp tục dùng dữ liệu cho mục đích dựa trên sự đồng ý đã bị rút. Cần phân biệt:

- **Xử lý trước khi rút:** đánh giá dựa trên căn cứ và điều kiện tại thời điểm đó.
- **Xử lý tiếp theo sau khi rút:** hoạt động chỉ dựa trên đồng ý đã rút không còn căn cứ đó.
- **Dữ liệu đã phát sinh:** việc xóa, hạn chế hoặc lưu giữ tiếp phải được đánh giá theo mục đích và nghĩa vụ riêng.

### 3.3. “Dễ rút như dễ đồng ý” là tiêu chí trải nghiệm có thể kiểm tra

Nếu một lần nhấn nút trên website đã đủ để đồng ý, nhưng người dùng phải gọi điện, gửi thư giấy hoặc liên hệ nhiều bộ phận để rút, cách thiết kế đó có dấu hiệu không phù hợp với nguyên tắc tương xứng về sự dễ dàng.

Không nhất thiết mọi hành trình phải có **đúng số lượng nhấp chuột** giống nhau về mặt hình thức; điều cần đánh giá là **rào cản thực tế**: thời gian, công sức, cách xác thực, khả năng tìm thấy và việc bị trì hoãn hay gây áp lực. Khi người dùng đồng ý không cần đăng nhập, một quy trình rút bắt buộc tạo tài khoản mới là dấu hiệu cần xem lại.

## 4. Rút đồng ý khác những quyền và thao tác nào?

| Khái niệm | Ý nghĩa chính | Hệ quả điển hình | Lưu ý |
| --- | --- | --- | --- |
| **Rút đồng ý** | Chấm dứt sự cho phép đối với xử lý dựa trên đồng ý | Dừng xử lý tương lai cho mục đích liên quan, xét dữ liệu đã lưu | Không tự động làm hoạt động trước đó thành trái luật |
| **Phản đối xử lý** | Thực hiện quyền phản đối đối với những cơ sở/hoạt động luật định | Có thể yêu cầu dừng xử lý theo điều kiện tương ứng | Không đồng nhất với việc rút đồng ý |
| **Từ chối tiếp thị trực tiếp** | Yêu cầu không xử lý dữ liệu cho mục đích tiếp thị trực tiếp | Dừng xử lý cho mục đích đó theo quy định áp dụng | Dưới GDPR, Điều 21 có quy tắc riêng về phản đối tiếp thị trực tiếp |
| **Yêu cầu xóa** | Yêu cầu xóa dữ liệu cá nhân trong điều kiện luật định | Xóa hoặc xử lý ngoại lệ hợp lệ | Không phải tất cả dữ liệu đều phải xóa ngay trong mọi trường hợp |
| **Thu hồi quyền thiết bị** | Tắt quyền ứng dụng truy cập vị trí/camera/microphone | Hệ điều hành ngăn một số truy cập tiếp theo | Không đồng nghĩa nhà cung cấp đã nhận yêu cầu rút đồng ý cho mọi mục đích |
| **Hủy đăng ký nhận tin** | Dừng một kênh hoặc mục đích gửi thông tin | Không tiếp tục gửi bản tin liên quan | Cần xác định là rút đồng ý, phản đối tiếp thị hay cấu hình lựa chọn |
| **Ngừng sử dụng dịch vụ** | Chấm dứt một quan hệ hoặc chức năng | Có thể phát sinh quy trình đóng tài khoản | Không tự động có nghĩa mọi sự đồng ý đã được rút trên tất cả dịch vụ |
| **Chỉnh sửa tùy chọn** | Thay đổi một cấu hình riêng tư | Có thể thu hẹp hoặc mở rộng xử lý | Cấu hình phải phản ánh lựa chọn thật, không chỉ thay giao diện |

### 4.1. Đặc biệt lưu ý tiếp thị trực tiếp

Dưới **GDPR Điều 21(2)–(3)**, khi cá nhân phản đối xử lý dữ liệu cho mục đích tiếp thị trực tiếp, dữ liệu không còn được xử lý cho mục đích đó. Quyền phản đối tiếp thị trực tiếp có cấu trúc pháp lý riêng, không chỉ tồn tại khi hoạt động dựa trên sự đồng ý.

Trong thiết kế sản phẩm, nút “Ngừng nhận quảng cáo” cần thực thi đúng yêu cầu người dùng và luật áp dụng, thay vì tranh luận nội bộ rằng “người dùng đã dùng nhầm loại quyền”.

### 4.2. Rút đồng ý không tự động xóa tài khoản

Một người có thể không còn muốn sử dụng cookies phân tích hoặc cá nhân hóa nhưng vẫn muốn học khóa đã mua. Cần **tách mục đích và phân vùng dữ liệu** để dừng một hoạt động mà không làm gián đoạn các hoạt động độc lập còn căn cứ hợp lệ.

### 4.3. Xóa dữ liệu là một đánh giá tiếp theo

Dưới GDPR, rút đồng ý có thể liên quan đến quyền xóa theo Điều 17(1)(b) **khi không có cơ sở pháp lý khác cho việc xử lý**. Tuy nhiên còn các điều kiện và ngoại lệ khác theo Điều 17. Không được suy luận “rút đồng ý bằng xóa mọi thứ tức thì”, cũng không được giữ dữ liệu vô hạn chỉ vì dữ liệu từng được thu hợp lệ.

## 5. Điều kiện tiên quyết: sự đồng ý ban đầu phải được quản trị đúng

Không thể thiết kế cơ chế rút tốt nếu tổ chức không biết người dùng đã đồng ý với **điều gì**.

Một bản ghi đồng ý nên cho phép trả lời:

- **Ai** đã đưa ra lựa chọn, hoặc ai có thẩm quyền thay mặt trong trường hợp phù hợp?
- **Mục đích** nào được cho phép?
- **Loại dữ liệu** và hoạt động nào nằm trong phạm vi?
- **Bên nhận hoặc nhóm bên nhận** nào liên quan?
- **Nội dung/thông báo và phiên bản** nào đã hiển thị?
- **Thời điểm, kênh, cách tương tác** nào thể hiện lựa chọn?
- Sự đồng ý có **tự nguyện, cụ thể, được thông tin, rõ ràng** và đáp ứng điều kiện của luật áp dụng không?
- Người dùng đã được biết **cách rút lại** chưa?

Nếu chỉ lưu một cờ chung là “đã đồng ý” cho tất cả mục đích, việc rút riêng marketing, phân tích và cá nhân hóa sẽ rất khó thực hiện.

### 5.1. Không xem im lặng là chấp thuận mới

Việc không rút đồng ý, không phản hồi email hoặc đóng hộp thoại chưa tự chứng minh rằng cá nhân đã cho phép một **mục đích mới**. Đặc biệt, thay đổi chính sách, thêm bên nhận hoặc chuyển dữ liệu sang dịch vụ AI không mặc nhiên nằm trong phạm vi đồng ý cũ.

### 5.2. Không gắn đồng ý tùy chọn với chức năng không liên quan

Một hộp thoại “đồng ý để tiếp tục học” bao gồm cả phân tích quảng cáo có thể đặt ra vấn đề về tính tự nguyện và tính cụ thể. Khi xây hệ thống, cần phân chia mục đích và căn cứ đúng, cho phép người dùng lựa chọn hợp lý thay vì dùng việc rút đồng ý làm công cụ ép buộc.

## 6. Thiết kế trải nghiệm rút lại đồng ý

Một giao diện tốt giúp người dùng **tìm thấy, hiểu và hoàn thành** việc rút đồng ý mà không cần hiểu cấu trúc dữ liệu bên trong hệ thống.

### 6.1. Vị trí thao tác dễ tìm

Tùy ngữ cảnh, có thể đặt tại:

- **Cài đặt quyền riêng tư** trong tài khoản.
- **Trung tâm lựa chọn cookie/tracking** dễ mở lại từ website.
- **Liên kết hủy đăng ký** trong email tiếp thị.
- **Màn hình quyền riêng tư** của ứng dụng di động.
- **Kênh hỗ trợ** phù hợp khi cá nhân không thể dùng giao diện tự phục vụ.

Không nên đặt nút đồng ý ở giao diện đầu tiên dễ thấy nhưng giấu việc rút sâu trong nhiều màn hình hoặc yêu cầu thao tác ngoại tuyến không cần thiết.

### 6.2. Ngôn ngữ dễ hiểu, không gây áp lực

**Nên:** “Tắt email giới thiệu khóa học. Bạn vẫn nhận các thông báo cần thiết liên quan đến tài khoản và khóa học theo căn cứ áp dụng.”

**Không nên:** “Bạn có chắc muốn bỏ lỡ mọi cơ hội quý giá? Nếu tiếp tục, chúng tôi không chịu trách nhiệm khi bạn mất ưu đãi; hãy gọi trung tâm chăm sóc để hoàn tất.”

Hệ thống có thể giải thích tác động thực tế của việc tắt tính năng, nhưng không nên dùng thông điệp gây sợ hãi, nút được tô nổi để ép đồng ý lại hoặc vòng lặp xác nhận không cần thiết.

### 6.3. Xác nhận kết quả đúng thực tế

Sau khi người dùng rút, giao diện cần phản ánh điều hệ thống thực sự đã tiếp nhận:

- “Đã lưu lựa chọn tắt bản tin” khi nguồn trạng thái chính đã cập nhật thành công.
- “Không thể cập nhật do lỗi kết nối; hãy thử lại” khi hệ thống chưa ghi nhận và không thể bảo đảm thực thi.
- Với trường hợp phải đồng bộ hạ nguồn, có thể diễn giải trạng thái thực thi theo quy trình và nghĩa vụ áp dụng, nhưng **không nên báo hoàn tất toàn bộ** nếu các luồng quan trọng vẫn tiếp tục xử lý.

### 6.4. Tránh dark patterns

Các dấu hiệu rủi ro gồm:

- Nút “Đồng ý” màu nổi, nút “Rút” khó nhìn hoặc phải tìm trong nhiều lớp.
- Mặc định tự bật lại tùy chọn sau một bản cập nhật ứng dụng.
- Bắt người dùng giải thích lý do rút như điều kiện bắt buộc khi không cần.
- Liên tục hỏi lại với mục đích gây mệt mỏi.
- Buộc tạo tài khoản mới dù trước đây đồng ý khi không đăng nhập.
- Gộp nhiều mục đích vào một công tắc khiến không thể rút riêng.
- Sau khi tắt, vẫn tự động bật SDK theo dõi ở phiên tiếp theo.

Các cách làm trên có thể làm suy yếu tính tự nguyện của lựa chọn và hiệu lực thực tế của quyền rút lại.

## 7. Phân tách sự đồng ý theo mục đích và kênh

Một mô hình dữ liệu đơn giản có thể chứa các mục đích độc lập:

| Mục đích | Hoạt động được kiểm soát | Trạng thái rút cần ảnh hưởng |
| --- | --- | --- |
| Bản tin quảng cáo | Email giới thiệu khóa học và khuyến mại | Danh sách gửi, hàng đợi, ESP/CRM và hệ thống phân khúc |
| Cá nhân hóa tùy chọn | Dùng lịch sử học để đề xuất nội dung cá nhân | Pipeline tính đặc trưng, mô hình gợi ý và bộ nhớ đệm |
| Phân tích tùy chọn | SDK/event phục vụ đo hành vi ngoài phần bắt buộc | Thu sự kiện, hàng đợi, analytics và bên xử lý |
| Cookie/thiết bị tùy chọn | Đọc/ghi thông tin trên thiết bị theo điều kiện luật định | Tag manager, script, cookie, SDK và xử lý hạ nguồn |
| Chia sẻ cho đối tác tùy chọn | Truyền thông tin tới một đối tác/mục đích cụ thể | API, export, danh sách đồng bộ và nhà cung cấp |
| Nghiên cứu dựa trên đồng ý | Sử dụng tập dữ liệu cho mục đích nghiên cứu được mô tả | Công việc thu mới, truy cập tiếp, các bên nhận liên quan |

**Không đặt mặc định:** “rút đồng ý phân tích = xóa mọi bản ghi bảo mật”. Dữ liệu an toàn thông tin có thể được xử lý theo căn cứ riêng, nhưng phải có mục đích, phạm vi và giới hạn rõ ràng.

### 7.1. Nhiều thiết bị, một mục đích

Nếu người học tắt cá nhân hóa trên điện thoại rồi đăng nhập máy tính, trạng thái xử lý theo tài khoản phải thống nhất khi các thiết bị cùng liên quan tới sự đồng ý đó. Nếu có quyền chọn theo **thiết bị hoặc trình duyệt** và không thể nhận dạng người dùng, cần giải thích rõ phạm vi lựa chọn, cách khôi phục và mức liên kết định danh phù hợp.

### 7.2. Đồng ý theo một nhóm bên nhận

Nếu thông báo ban đầu giới hạn việc chia sẻ tới một dịch vụ hoặc nhóm dịch vụ được xác định, cơ chế rút cần bảo đảm luồng đã cho phép bị dừng tương ứng. Không nên dùng sự đồng ý cho một bên nhận để tự động chuyển dữ liệu sang bên khác có mục đích riêng.

## 8. Mô hình trạng thái của sự đồng ý và rút lại

Một hệ thống chỉ có cờ đúng/sai đôi khi không đủ để điều khiển luồng: nó phải phân biệt **chưa có lựa chọn, đã cho phép, đã rút, đang áp dụng quyết định và kết quả đồng bộ**.

### 8.1. Trạng thái minh họa

| Trạng thái | Ý nghĩa | Hành vi hệ thống |
| --- | --- | --- |
| NOT_SET | Chưa có bằng chứng lựa chọn cho mục đích cần đồng ý | Không khởi chạy xử lý chỉ dựa trên đồng ý |
| GRANTED | Có sự đồng ý hợp lệ, còn hiệu lực cho mục đích và phiên bản thích hợp | Chỉ cho phép đúng hoạt động, dữ liệu và bên nhận đã được xác định |
| WITHDRAWN | Cá nhân đã rút sự đồng ý | Chặn xử lý mới phụ thuộc căn cứ đã rút |
| EXPIRED hoặc INVALID | Đồng ý hết hiệu lực/không phù hợp trong bối cảnh cụ thể | Không dựa vào trạng thái cũ để tiếp tục xử lý |
| PROPAGATION_PENDING | Quyết định đã ghi ở nguồn nhưng một số đích đang xử lý cập nhật | Áp dụng kiểm soát chặn ở nơi quyết định có thẩm quyền; theo dõi hạ nguồn |
| PROPAGATION_FAILED | Không áp dụng được ở một đích | Cảnh báo, thử lại, ngăn xử lý sai và mở sự cố nếu cần |

Đây là mô hình quản trị, không phải danh sách trạng thái bắt buộc theo luật. **WITHDRAWN** là quyết định của cá nhân; tình trạng đồng bộ kỹ thuật nên được lưu như một **chiều trạng thái riêng** để tránh nhầm rằng chưa rút chỉ vì một đối tác chưa xác nhận.

### 8.2. Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> NotSet
    NotSet --> Granted: Đồng ý hợp lệ
    Granted --> Withdrawn: Người dùng rút đồng ý
    Granted --> Expired: Hết điều kiện hiệu lực
    Expired --> Granted: Lựa chọn mới hợp lệ
    Withdrawn --> Granted: Đồng ý mới hợp lệ và riêng biệt
    Granted --> Granted: Cập nhật bằng chứng trong cùng phạm vi phù hợp
~~~

Cần tránh chuyển **Withdrawn → Granted** chỉ vì refresh trang, đổi thiết bị, nâng cấp SDK hoặc cấu hình mặc định. Một quyết định cho phép mới phải đáp ứng điều kiện hợp lệ và có bằng chứng riêng.

### 8.3. Rút là quyết định có thời điểm và phiên bản

Cùng một tài khoản có thể có nhiều sự kiện thay đổi lựa chọn. Để xử lý đồng bộ, hệ thống nên có **phiên bản tăng dần hoặc cơ chế sắp thứ tự tin cậy**, thay vì ghi đè dựa duy nhất vào thời gian do trình duyệt cung cấp.

Ví dụ:

~~~text
Phiên bản 41: GRANTED mục đích marketing
Phiên bản 42: WITHDRAWN mục đích marketing
Phiên bản 43: GRANTED mục đích marketing sau lựa chọn mới hợp lệ
~~~

Sự kiện cũ phiên bản 41 đến muộn **không được phép ghi đè** quyết định rút ở phiên bản 42. Nếu phiên bản 43 thật sự hợp lệ, hệ thống có thể áp dụng lại xử lý trong **phạm vi và thời điểm** tương ứng, nhưng không hồi tố rằng khoảng giữa 42 và 43 đã được phép.

## 9. Thiết kế bản ghi chứng minh sự đồng ý và việc rút

Dưới GDPR Điều 7(1), khi xử lý dựa trên đồng ý, controller phải có khả năng chứng minh chủ thể đã đồng ý. Để thực hiện quyền rút lại và giải trình, hệ thống cũng cần ghi nhận sự kiện thay đổi trạng thái một cách phù hợp, **không tạo kho dữ liệu cá nhân quá mức**.

### 9.1. Các trường nên cân nhắc

| Trường | Mục đích | Lưu ý tối thiểu hóa |
| --- | --- | --- |
| Subject reference | Liên kết lựa chọn với cá nhân hoặc định danh phù hợp | Không dùng định danh rộng hơn cần |
| Purpose ID | Xác định mục đích | Danh mục mục đích có phiên bản |
| Choice state | GRANTED/WITHDRAWN hoặc trạng thái tương ứng | Không gộp nhiều mục đích không liên quan |
| Effective time | Thời điểm quyết định được ghi nhận hợp lệ | Phân biệt thời điểm tiếp nhận và đồng bộ hạ nguồn |
| Notice/policy version | Biết nội dung nào đã cung cấp | Tham chiếu phiên bản, tránh sao chép toàn bộ nội dung vào mỗi record |
| Source/channel | Web, app, email link, hỗ trợ | Chỉ giữ metadata cần cho giải trình |
| Evidence of action | Bằng chứng thao tác và phạm vi | Tránh ghi toàn bộ IP, user agent hoặc dữ liệu thừa nếu không cần |
| Monotonic version | Chống ghi đè bởi sự kiện cũ | Sắp thứ tự theo nguồn tin cậy |
| Propagation state | Các nơi đã nhận quyết định | Không dùng trạng thái đồng bộ để phủ nhận quyền rút |
| Retention policy | Thời hạn/tiêu chí lưu chứng cứ | Lịch lưu riêng, xét nghĩa vụ và quyền |

### 9.2. Mẫu JSON minh họa

~~~json
{
  "subject_ref": "learner_ref_example_101",
  "purpose": "marketing_course_newsletter",
  "choice": "WITHDRAWN",
  "choice_version": 42,
  "accepted_at": "2026-11-30T03:00:00Z",
  "channel": "privacy_settings",
  "notice_version": "privacy-notice-v7",
  "propagation": {
    "primary_ledger": "APPLIED",
    "email_provider": "PENDING"
  }
}
~~~

Tên, mốc thời gian và mã trong ví dụ là giả lập. Bản ghi này **không tự động chứng minh** email provider đã dừng: phải có cơ chế xác nhận hoặc kiểm soát gửi phù hợp ở hạ nguồn.

### 9.3. Không xóa bằng chứng đến mức không thể ngăn tiếp tục gửi

Nếu người dùng hủy bản tin và tổ chức xóa hoàn toàn mọi dấu vết lựa chọn, danh sách tiếp thị nhập lại từ một nguồn cũ có thể vô tình khiến họ nhận email lần nữa. Có thể cần giữ **một chỉ dấu hạn chế, danh sách chặn hoặc bản ghi trạng thái** trên cơ sở và trong thời hạn phù hợp, nhằm tôn trọng quyết định rút/phản đối và chứng minh tuân thủ.

Đây không phải lý do để giữ lại toàn bộ hồ sơ marketing: cần **chỉ giữ thông tin tối thiểu**, hạn chế mục đích và truy cập, có lịch lưu giữ hợp lý.

## 10. Kiểm soát tại thời điểm xử lý: không chỉ lưu một checkbox

Rủi ro phổ biến là backend có cờ WITHDRAWN nhưng những hệ thống đang xử lý không kiểm tra nó. Cơ chế đúng cần nối quyền lựa chọn với **điểm quyết định được phép xử lý dữ liệu**.

### 10.1. Cổng kiểm tra theo mục đích

~~~text
function mayProcess(subject, purpose, operation):
    policy = applicable_policy_for(purpose, operation)
    if policy.requires_consent:
        choice = authoritative_choice(subject, purpose)
        if choice != GRANTED:
            return DENY
    if not policy.other_conditions_satisfied:
        return DENY
    return ALLOW
~~~

Đây là pseudocode tư duy; một hệ thống thực tế phải tính đến phạm vi đồng ý, phiên bản thông báo, loại dữ liệu, bên nhận, căn cứ và điều kiện khác theo luật. **Không nên dùng một cờ toàn cục** để suy ra mọi hoạt động được phép.

### 10.2. Kiểm tra ở các thời điểm quan trọng

- Trước khi **thu sự kiện** mới cho mục đích dựa trên đồng ý.
- Trước khi **gửi** dữ liệu tới SDK, API hoặc bên thứ ba.
- Trước khi **tạo phân khúc**, huấn luyện/đánh giá mô hình hay chạy tác vụ phân tích trong phạm vi liên quan.
- Trước khi **gửi email hoặc thông báo tiếp thị**.
- Trước khi **sử dụng lại dữ liệu đã lưu** cho mục đích đã rút.
- Trong những tác vụ chạy lâu, cần có điểm kiểm tra lại để không tiếp tục xử lý theo trạng thái cũ.

Cơ chế kiểm tra không được biến thành một nguồn thu thập dữ liệu mới vượt mức cần thiết. Ví dụ, không cần gửi toàn bộ hồ sơ người dùng tới consent service khi chỉ cần subject reference và purpose ID được bảo vệ.

## 11. Luồng rút đồng ý từ giao diện đến các hệ thống

~~~mermaid
flowchart TD
    A[Người học chọn Rút đồng ý] --> B[Ứng dụng gửi yêu cầu có xác thực phù hợp]
    B --> C[Consent service xác thực phạm vi và ghi phiên bản mới]
    C --> D[Chặn xử lý mới tại điểm quyết định]
    C --> E[Phát sự kiện thay đổi lựa chọn]
    E --> F[SDK và analytics pipeline]
    E --> G[Email/CRM provider]
    E --> H[Recommendation jobs]
    F --> I[Xác nhận áp dụng hoặc báo lỗi]
    G --> I
    H --> I
    I --> J[Giám sát đồng bộ và xử lý dữ liệu liên quan]
    J --> K[Đối chiếu lưu giữ, xóa và quyền theo luật]
~~~

Điểm quan trọng: **nguồn trạng thái có thẩm quyền** cần được cập nhật và luồng xử lý mới được chặn phù hợp, thay vì đợi mọi bên nhận hồi đáp rồi mới coi quyết định của người dùng được tiếp nhận.

### 11.1. Lan truyền theo sự kiện

Một sự kiện kỹ thuật có thể gồm subject reference, purpose, trạng thái mới, phiên bản tăng dần và thời điểm. Tránh đưa email, thông tin sức khỏe, lịch sử truy cập hoặc payload marketing vào sự kiện điều phối khi không cần.

~~~json
{
  "event_type": "CONSENT_CHOICE_CHANGED",
  "subject_ref": "learner_ref_example_101",
  "purpose": "optional_analytics",
  "choice": "WITHDRAWN",
  "choice_version": 42
}
~~~

Sự kiện phải có cơ chế xác thực nguồn, kiểm soát quyền nhận, chống gửi lặp gây lỗi, và hạn chế các trường người dùng không cần. Không cho mọi hệ thống toàn quyền sử dụng dữ liệu từ luồng thay đổi lựa chọn.

### 11.2. Chặn dữ liệu trước khi đồng bộ xong

Nếu mất kết nối với email provider, hệ thống nên **ngăn tạo lịch gửi tiếp theo hoặc loại người dùng đã rút khỏi tập gửi tại điểm có thể kiểm soát**, ghi cảnh báo và thử lại đồng bộ. Việc ghi trạng thái “PENDING” không được dùng để tiếp tục hoạt động trái lựa chọn tại nơi tổ chức vẫn kiểm soát.

## 12. Độ tin cậy của hệ thống đồng bộ rút đồng ý

Một hệ thống phân tán phải đối mặt với **độ trễ, sự kiện trùng, lỗi mạng, job đã lên lịch, trạng thái cache và cập nhật sai thứ tự**.

### 12.1. Những tình huống bắt buộc kiểm thử

| Tình huống | Rủi ro | Biện pháp thiết kế |
| --- | --- | --- |
| Người dùng rút ngay trước khi chiến dịch gửi | Email vẫn được gửi từ danh sách đã chốt | Kiểm tra danh sách chặn/trạng thái trước khi gửi, cơ chế hủy lệnh trong khả năng |
| Một worker xử lý sự kiện GRANTED cũ sau WITHDRAWN | Bật lại quyền xử lý | Version tăng dần và kiểm tra thứ tự |
| Đồng bộ tới nhà cung cấp bị lỗi | Nhà cung cấp tiếp tục xử lý | Retry có giám sát, escalation, cơ chế ngăn ở nguồn |
| Một sự kiện WITHDRAWN bị gửi trùng | Thao tác phụ gây lỗi hoặc bản ghi nhân đôi | Idempotency, thiết kế thao tác rút nhiều lần vẫn an toàn |
| Ứng dụng offline lúc rút | Backend chưa nhận quyết định | Hiển thị trạng thái chính xác; dừng thu cục bộ khi có thể, gửi yêu cầu an toàn khi kết nối lại |
| Cache consent còn GRANTED | Xử lý dựa trên quyết định cũ | Invalidation/version, TTL thích hợp và kiểm tra nguồn ở thao tác rủi ro |
| Một job chạy dài sau khi rút | Tiếp tục xử lý ở pipeline | Chốt trạng thái tại bước xử lý hoặc điểm kiểm tra định kỳ |
| Nhiều thiết bị sửa lựa chọn | Xung đột trạng thái | Nguồn thẩm quyền và thứ tự quyết định có thể giải trình |
| User ID được hợp nhất hoặc đổi | Quyết định không theo được danh tính | Mapping an toàn, kiểm thử di trú định danh |
| Nhà cung cấp thay API | Đồng bộ im lặng thất bại | Contract tests, cảnh báo và kiểm tra xác nhận |

### 12.2. Thời điểm đã gửi và chưa gửi

Nếu một email tiếp thị đã được phát đi trước thời điểm rút và hoạt động trước đó hợp lệ, không thể thu hồi vật lý email khỏi mọi hộp thư. Nhưng **danh sách gửi tiếp theo, automation và trigger dựa trên đồng ý** phải được cập nhật theo nghĩa vụ áp dụng.

Đối với một tác vụ phân tích đang xử lý, cần có quy trình xác định **phần xử lý đã diễn ra, phần còn lại, trạng thái dữ liệu được giữ và liệu có thể/nghĩa vụ dừng hoặc xóa các dữ liệu trung gian**.

### 12.3. Thiết kế ưu tiên quyết định rút

Khi thông tin bị mâu thuẫn giữa hệ thống, không nên mặc định “nếu không truy vấn được trạng thái thì vẫn được tiếp tục xử lý dựa trên đồng ý”. Cần có chính sách **fail-closed hoặc tạm dừng** ở những hoạt động chỉ hợp lệ khi có đồng ý, đồng thời bảo đảm các hoạt động an toàn/hợp đồng có căn cứ khác không bị chặn thiếu cân nhắc.

## 13. Rút đồng ý đối với cookie, SDK và công nghệ theo dõi

Trong các môi trường web/mobile, sự đồng ý có thể liên quan đến việc lưu hoặc truy cập thông tin trên thiết bị và xử lý dữ liệu cá nhân liên quan. Các yêu cầu pháp lý cụ thể có thể đến từ **quy định bảo vệ dữ liệu, quy định riêng về cookie/thiết bị hoặc các luật khác**, tùy quốc gia và loại công nghệ.

### 13.1. Rút đồng ý phải ảnh hưởng tới mã chạy thật

Khi người dùng tắt một loại tracking tùy chọn:

1. Cập nhật trạng thái có thẩm quyền.
2. Không kích hoạt script, pixel, SDK hoặc tag tương ứng trong phiên mới nếu điều kiện xử lý không còn.
3. Dừng thu thập/sự kiện mới trong phiên đang hoạt động nếu có thể và theo nghĩa vụ.
4. Xử lý hàng đợi chưa gửi và dữ liệu cục bộ không còn cần theo điều kiện áp dụng.
5. Điều phối dừng xử lý tại nhà cung cấp/bên nhận khi liên quan.
6. Xem cookie/định danh và dữ liệu đã lưu cần xử lý thế nào theo quy định cụ thể.
7. Kiểm thử các luồng direct-to-vendor từ trình duyệt, không chỉ luồng backend.

### 13.2. Xóa cookie không phải toàn bộ việc rút đồng ý

Xóa cookie trên thiết bị có thể hỗ trợ dừng một số cơ chế liên kết, nhưng không bảo đảm dữ liệu trước đó đã được xóa tại backend hoặc bên thứ ba. Ngược lại, người dùng rút đồng ý trong tài khoản nhưng script analytics vẫn hoạt động có thể khiến sự lựa chọn không được thực thi.

Cần kiểm soát **thu thập tương lai**, **lưu/truy cập thiết bị**, **xử lý backend** và **vòng đời dữ liệu đã hình thành**.

### 13.3. Người dùng không đăng nhập

Một người truy cập website có thể đồng ý cookie khi không có tài khoản. Cơ chế rút phải khả dụng trong bối cảnh đó. Không nên buộc cung cấp email hoặc tạo tài khoản chỉ để rút lựa chọn từng được cho trong phiên trình duyệt. Tùy mô hình, có thể lưu trạng thái lựa chọn phù hợp trên thiết bị và quản trị những giới hạn khi người dùng xóa dữ liệu trình duyệt, đổi thiết bị hoặc dùng chế độ riêng tư.

## 14. Rút đồng ý nhận bản tin, quảng cáo và phân khúc khách hàng

Marketing thường có nhiều điểm xử lý: biểu mẫu đăng ký, CRM, email service provider (ESP), hệ thống segment, hàng đợi chiến dịch, bộ lập lịch, dashboard phân tích và đối tác quảng cáo.

### 14.1. Chuỗi xử lý minh họa

~~~mermaid
flowchart LR
    U[Người học] --> C[Consent ledger]
    C --> CRM[(CRM)]
    CRM --> SEG[Phân khúc chiến dịch]
    SEG --> Q[Hàng đợi gửi]
    Q --> ESP[Email provider]
    C -.->|WITHDRAWN| STOP[Danh sách chặn/gate trước gửi]
    STOP --> Q
    STOP --> ESP
~~~

Mục tiêu không chỉ xóa email khỏi một bảng CRM, mà phải ngăn **các bản sao danh sách cũ** hoặc tự động hóa tiếp tục gửi.

### 14.2. Những kiểm tra quan trọng

- Link hủy đăng ký hoạt động và không đòi hỏi thông tin thừa.
- Quyết định áp dụng đúng kênh và mục đích mà người dùng đã chọn.
- Nguồn CRM và hệ thống gửi thư không tự nhập lại người đã rút.
- Một job đã lập lịch kiểm tra trạng thái mới trước khi gửi trong khả năng thiết kế.
- Danh sách chặn tối thiểu được bảo vệ, không tái sử dụng cho quảng cáo.
- Không biến việc rút một kênh thành hủy toàn bộ giao dịch hoặc thông báo học vụ cần thiết.
- Có quy trình xử lý khi ESP lỗi hoặc gửi tiếp ngoài lựa chọn.

Nhắc lại: quyền phản đối tiếp thị trực tiếp có thể có căn cứ riêng, đặc biệt theo GDPR Điều 21. Không nên thiết kế ngăn người dùng từ chối chỉ vì một số chiến dịch dựa vào căn cứ khác với đồng ý.

## 15. Cá nhân hóa và dữ liệu suy luận sau khi rút

Một người học bật gợi ý cá nhân hóa dựa trên lịch sử hoàn thành khóa học. Sau vài tháng, họ rút đồng ý với mục đích cá nhân hóa.

Hệ thống cần phân biệt:

- **Tiến độ học cốt lõi** để tiếp tục khóa học, nếu có căn cứ hợp lệ riêng.
- **Đặc trưng, hồ sơ sở thích và điểm số dự đoán** được tạo riêng cho mục đích cá nhân hóa dựa trên đồng ý.
- **Log vận hành, dữ liệu bảo mật** có mục đích khác.
- **Dữ liệu đầu ra và bản sao** tại công cụ gợi ý hoặc bên thứ ba.

### 15.1. Những hành động cần xem xét

1. Dừng thu dữ liệu hành vi mới cho mục đích cá nhân hóa đã rút.
2. Ngừng cập nhật hoặc khai thác hồ sơ dựa trên đồng ý đã rút.
3. Ngăn hệ thống hiển thị gợi ý được tạo bởi hoạt động không còn căn cứ tương ứng.
4. Đánh giá xóa/hạn chế các đặc trưng, hồ sơ suy luận và dữ liệu trung gian trong phạm vi luật áp dụng.
5. Không xóa tùy tiện tiến độ học khi cần để thực hiện dịch vụ theo căn cứ riêng.
6. Xác định và thông báo chính xác kết quả thực hiện quyền nếu người học yêu cầu.

**Sai lầm:** chỉ ẩn phần “Bài học gợi ý” trên giao diện trong khi backend tiếp tục chạy profiling để có thể bật lại dễ dàng.

### 15.2. Khả năng liên kết vẫn là rủi ro

Ngay cả khi đã bỏ email khỏi hồ sơ gợi ý, mã tài khoản, chuỗi hành vi hoặc đặc trưng suy luận có thể vẫn liên kết với người học. Việc rút đồng ý cần xét **các kho liên quan và mục đích tiếp tục sử dụng**, không chỉ tên bảng dữ liệu.

## 16. Sự đồng ý và hệ thống AI

Nếu dữ liệu cá nhân được xử lý cho một hoạt động AI **dựa trên đồng ý**, việc rút có thể ảnh hưởng tới thu thập, tiền xử lý, huấn luyện tiếp, truy vấn, cá nhân hóa hoặc sử dụng đầu ra. Nhưng tác động kỹ thuật và pháp lý khác nhau tùy giai đoạn.

### 16.1. Phân biệt các giai đoạn

| Giai đoạn | Câu hỏi khi rút đồng ý |
| --- | --- |
| Thu dữ liệu đầu vào | Có dừng thu và truyền dữ liệu mới cho mục đích đó không? |
| Lưu tập dữ liệu huấn luyện | Bản ghi liên quan có còn cơ sở/điều kiện lưu giữ không? |
| Tiền xử lý và embedding | Dữ liệu trung gian có liên kết cá nhân, có cần xóa/hạn chế không? |
| Huấn luyện tiếp | Có ngăn đưa dữ liệu người đã rút vào những lượt xử lý mới không? |
| Mô hình đã huấn luyện | Mô hình còn chứa dữ liệu cá nhân hoặc cho phép truy xuất thông tin không? |
| Suy luận/cá nhân hóa | Có dừng sử dụng đặc trưng và đầu ra liên quan cho mục đích đã rút không? |
| Nhà cung cấp AI | Hợp đồng có quy định sử dụng lại, lưu log, xóa và hỗ trợ quyền không? |

### 16.2. Không hứa vượt quá khả năng kỹ thuật

Việc rút đồng ý **không tự làm biến mất mọi ảnh hưởng thống kê** của dữ liệu từng được sử dụng hợp pháp trước đó. Nhưng cũng không được dùng khó khăn kỹ thuật làm lý do để tiếp tục các hoạt động không còn căn cứ. Cần đánh giá:

- Dữ liệu và đầu ra có còn là dữ liệu cá nhân không?
- Hoạt động nào thuộc xử lý tương lai và phải dừng?
- Có nghĩa vụ xóa hoặc phương án hỗ trợ quyền nào?
- Khả năng loại bản ghi khỏi dữ liệu huấn luyện hoặc áp dụng kỹ thuật phù hợp ra sao?
- Mô hình, embedding, cache, log hoặc phiên bản lưu có tạo rủi ro tái tạo thông tin cá nhân không?
- Bằng chứng nào chứng minh đã thực hiện biện pháp có thể và cần thiết?

**Privacy by Design** đòi hỏi nghĩ đến việc rút đồng ý từ trước khi huấn luyện, thay vì đợi người dùng rút rồi mới phát hiện không có khả năng truy xuất nguồn dữ liệu hoặc điều phối nhà cung cấp.

## 17. Dữ liệu nhạy cảm, đồng ý rõ ràng và người dễ bị tổn thương

### 17.1. Dữ liệu nhạy cảm có thể có điều kiện riêng

Dưới GDPR, một số loại dữ liệu thuộc nhóm **special categories** tại Điều 9, với các điều kiện xử lý bổ sung. **Sự đồng ý rõ ràng (explicit consent)** là một trong các điều kiện có thể được xem xét tại Điều 9(2)(a), nhưng không tự động là điều kiện thích hợp trong mọi hoàn cảnh và có các ngoại lệ/quy định riêng.

Nếu một hoạt động xử lý dữ liệu sức khỏe thực sự dựa trên explicit consent, khi người học rút lại, tổ chức cần đánh giá việc dừng xử lý tương lai tương ứng và dữ liệu đã có. Không nên mặc định toàn bộ xử lý dữ liệu sức khỏe luôn phải dựa trên đồng ý, hoặc luôn được phép tiếp tục chỉ vì mục đích “chăm sóc” nghe có lợi.

### 17.2. Trẻ em và người đại diện

Với trẻ em hoặc người có người đại diện hợp lệ, điều kiện về ai có thể đưa ra hoặc rút sự đồng ý phụ thuộc luật, tuổi, loại dịch vụ và quan hệ đại diện. Cần thiết kế:

- Cơ chế xác minh **đủ để bảo vệ quyền** nhưng không yêu cầu quá nhiều dữ liệu cá nhân.
- Cách chuyển hoặc xác nhận thẩm quyền khi tuổi/trạng thái đại diện thay đổi.
- Tránh gửi dữ liệu riêng tư của trẻ cho người không có thẩm quyền.
- Bảo đảm rút lựa chọn không gây bất lợi không cần thiết đối với quyền tiếp cận dịch vụ học cốt lõi.
- Xác định rõ kênh hỗ trợ khi người dùng không thể tự thao tác.

### 17.3. Tính tự nguyện trong quan hệ bất cân xứng

Trong bối cảnh trường học, việc làm hoặc dịch vụ mà người dùng khó từ chối, cần xem liệu sự đồng ý có thật sự tự nguyện theo pháp luật áp dụng. Một nút “rút” không sửa được vấn đề **căn cứ đồng ý ban đầu không phù hợp**. Trường hợp đó có thể cần rà soát lại toàn bộ hoạt động xử lý, thay vì chỉ cải tiến giao diện.

## 18. Rút đồng ý, lưu giữ và yêu cầu xóa dữ liệu

Đây là ba câu hỏi độc lập nhưng liên quan:

1. **Được tiếp tục xử lý không?** Hoạt động nào chỉ dựa trên đồng ý đã rút phải dừng theo nghĩa vụ?
2. **Dữ liệu đã thu còn cần không?** Có căn cứ lưu giữ hợp lệ khác, nghĩa vụ pháp lý hoặc ngoại lệ được áp dụng không?
3. **Dữ liệu tồn tại ở đâu?** Kho chính, cache, hàng đợi, log, backup, warehouse, CRM, processor, subprocessor hoặc bản xuất?

### 18.1. Ma trận quyết định minh họa

| Dữ liệu/hoạt động | Sau khi rút đồng ý marketing | Hướng xử lý |
| --- | --- | --- |
| Chiến dịch email quảng cáo mới | Không tiếp tục dựa trên đồng ý đã rút | Chặn tại CRM, scheduler và ESP |
| Email trong tài khoản người học | Có thể còn căn cứ phục vụ tài khoản | Không xóa chỉ vì rút marketing |
| Danh sách phân khúc marketing theo cá nhân | Không còn mục đích đã rút | Xét xóa/hạn chế theo luật và nhu cầu còn hợp lệ |
| Bản ghi chứng minh đã rút | Có thể cần giữ tối thiểu để giải trình và tránh tái gửi | Giới hạn nội dung, mục đích, quyền và thời hạn |
| Hóa đơn/giao dịch có nghĩa vụ lưu | Có thể có căn cứ lưu giữ riêng | Không dùng lại để tiếp thị trái lựa chọn |
| Bản sao ở nhà cung cấp email | Cần cập nhật trạng thái và xem vòng đời dữ liệu | Thực hiện theo hợp đồng và luật áp dụng |
| Backup và log | Có điều kiện, giới hạn công nghệ và ngoại lệ | Lịch lưu, kiểm soát truy cập, chống tái phục hồi trạng thái cũ |

Không tự động coi việc rút đồng ý là **xóa mọi bản ghi giao dịch**, cũng không tự động coi sự tồn tại của một nghĩa vụ lưu giữ là lý do được tiếp tục tiếp thị.

### 18.2. Xóa dữ liệu trước hay dừng xử lý trước?

Với mục đích chỉ dựa trên đồng ý đã rút, ưu tiên **ngăn xử lý mới không còn căn cứ**, sau đó xử lý dữ liệu đã thu theo quyền, nghĩa vụ và kiến trúc. Nếu phải xem xét ngoại lệ hoặc kỹ thuật xóa, sự chậm trễ trong việc xóa không nên làm hệ thống tiếp tục chạy tác vụ không được phép.

### 18.3. Dữ liệu trong backup và khôi phục

Hệ thống có thể không hỗ trợ xóa ngay từng bản ghi khỏi mọi backup bất biến. Khi đó cần làm rõ yêu cầu pháp lý, lịch hết hạn, quyền truy cập, quy trình khôi phục và cơ chế **áp lại trạng thái rút hiện hành sau restore**.

Một lỗi thường gặp: phục hồi CRM từ bản sao cũ làm cờ marketing trở lại GRANTED. Consent ledger và suppression state cần được thiết kế để sự cố khôi phục không “hồi sinh” sự đồng ý đã rút.

## 19. Bên xử lý dữ liệu và bên nhận có trách nhiệm gì?

Một nền tảng học có thể là controller của dữ liệu người học và sử dụng processor cho email, analytics hoặc lưu trữ. Việc phân loại phải dựa trên **hoạt động và quyền quyết định mục đích thực tế**; một bên nhận có thể là controller độc lập cho mục đích riêng.

### 19.1. Quan hệ controller–processor

Trong mô hình điển hình, controller xác định mục đích/căn cứ, thiết kế cơ chế quyền và chỉ dẫn; processor phải xử lý theo phạm vi được giao, hỗ trợ các nghĩa vụ liên quan và tuân thủ ràng buộc thích hợp. DPA nên cụ thể hóa:

- Mục đích, dữ liệu, nhóm chủ thể và giới hạn xử lý.
- Cách tiếp nhận **sự kiện rút đồng ý** hoặc yêu cầu dừng.
- Hệ thống nào cần dừng thu, gửi, đồng bộ hoặc sử dụng dữ liệu.
- Thời hạn và cách xác nhận đồng bộ phù hợp nghĩa vụ.
- Cơ chế xử lý subprocessor, lỗi và sự cố.
- Việc trả/xóa dữ liệu, ngoại lệ lưu giữ và bằng chứng hoàn tất.
- Thay đổi tính năng hoặc mục đích cần đánh giá lại.

### 19.2. Bên nhận độc lập

Nếu một đối tác quyết định mục đích xử lý riêng, cần xem trách nhiệm và căn cứ của họ cùng cơ chế chia sẻ. Không thể giả định tất cả các bên nhận chỉ là processor và một lệnh cập nhật cờ nội bộ sẽ tự động thực hiện mọi quyền tại đối tác.

### 19.3. Không để nhà cung cấp thay đổi mục đích im lặng

Một nhà cung cấp analytics hoặc AI có thể đề xuất dùng dữ liệu để “cải thiện dịch vụ chung”. Cần đánh giá đây có phải **mục đích riêng**, vai trò của bên nhận và căn cứ/điều kiện xử lý. Rút đồng ý với mục đích ban đầu không được bỏ qua vì một nhà cung cấp đã sao chép dữ liệu sang pipeline khác.

## 20. Xử lý trường hợp người dùng không đăng nhập, offline và nhiều thiết bị

### 20.1. Không đăng nhập

Với một trang web dùng cookie tùy chọn, người dùng có thể đã lựa chọn mà không có tài khoản. Cơ chế rút cần khả dụng tương ứng; không tự động yêu cầu email, số điện thoại hoặc tạo tài khoản để truy cập trung tâm lựa chọn.

Khi người dùng xóa cookie hoặc chuyển trình duyệt, hệ thống có thể không thể liên kết các quyết định trên thiết bị khác. Thiết kế cần **giải thích đúng phạm vi**, tránh khẳng định “đã tắt ở mọi nơi” khi không có cách liên kết.

### 20.2. Ứng dụng offline

Giả sử người học tắt analytics trong lúc không có mạng:

- Ứng dụng có thể **dừng thu local** ngay cho mục đích liên quan.
- Yêu cầu cập nhật trạng thái backend được xếp hàng an toàn nếu cần.
- Giao diện phải phân biệt “đã áp dụng trên thiết bị” và “đang đồng bộ” khi thực tế khác nhau.
- Khi kết nối lại, sự kiện rút phải được gửi theo thứ tự tin cậy.
- Dữ liệu analytics còn trong queue phải được đánh giá xử lý; không tự động gửi toàn bộ rồi mới rút.
- Nếu thao tác thất bại, cần có thông báo và cơ chế khắc phục.

### 20.3. Nhiều thiết bị

Một tài khoản có thể hoạt động trên điện thoại, máy tính và TV. Cần phân biệt trạng thái **theo tài khoản**, **theo trình duyệt/thiết bị** và **theo mục đích**, bảo đảm lựa chọn không bị thiết bị cũ ghi đè.

**Ví dụ:** Thiết bị A rút marketing (phiên bản 12); thiết bị B đang offline có cache GRANTED phiên bản 11. Khi B online, nó không được mặc định gửi lại trạng thái GRANTED chỉ vì cache cũ. Cần đồng bộ với nguồn chính và chỉ tạo GRANTED mới nếu có hành động cho phép hợp lệ.

## 21. Bảo vệ quyền riêng tư trong quá trình xác minh người rút

Một tổ chức phải tránh để người khác trái phép thay đổi lựa chọn hoặc xem dữ liệu của một cá nhân. Tuy nhiên, bảo mật không nên bị dùng làm lý do đòi hỏi thông tin thừa.

Ví dụ:

- Người đang đăng nhập có thể thay đổi lựa chọn ngay trong phiên đã xác thực phù hợp.
- Link hủy đăng ký trong email có thể dùng token giới hạn mục đích và thời hạn hợp lý, thay vì yêu cầu nhập mật khẩu tài khoản khi không cần.
- Người gửi yêu cầu qua hỗ trợ có thể cần xác minh ở mức tương xứng trước khi thay đổi thông tin nhạy cảm.
- Người giám hộ/đại diện hợp lệ cần có quy trình thẩm quyền phù hợp, tránh tiết lộ thông tin của trẻ.

**Không gửi token xác thực, nội dung lựa chọn nhạy cảm hoặc toàn bộ hồ sơ người dùng vào log, URL công khai, analytics hoặc thư hỗ trợ** nếu không cần. Bảo vệ được quyết định rút đồng ý cũng là một mục tiêu an toàn thông tin.

## 22. Giám sát, kiểm thử và chứng minh quyền rút có hiệu lực

Một nút bấm chỉ là điểm bắt đầu. Cần kiểm thử **người dùng → consent ledger → cổng xử lý → hệ thống hạ nguồn → bản sao và lưu giữ**.

### 22.1. Bộ kiểm thử chức năng tối thiểu

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Người dùng chưa từng đồng ý | Không chạy xử lý chỉ hợp lệ khi có đồng ý |
| Người dùng đồng ý cho marketing | Chỉ bật xử lý marketing đã được mô tả và được phép |
| Người dùng rút marketing | Chặn gửi marketing mới, không chặn đăng nhập không liên quan |
| Người dùng rút analytics nhưng giữ marketing | Dừng analytics theo phạm vi, giữ marketing nếu còn hợp lệ |
| Một request WITHDRAWN được gửi lặp | Trạng thái vẫn WITHDRAWN, không tạo lỗi hoặc đảo ngược |
| Sự kiện GRANTED cũ đến sau WITHDRAWN | Không bật lại quyền xử lý |
| Nhà cung cấp email lỗi đồng bộ | Giám sát lỗi, chặn ở nơi kiểm soát được và xử lý tiếp |
| Rút trên thiết bị A, mở thiết bị B | Trạng thái phù hợp nguồn có thẩm quyền |
| Rút khi offline | Dừng thu local phù hợp, đồng bộ và thông báo trạng thái chính xác |
| Khôi phục backup cũ | Không làm trạng thái rút trở lại GRANTED |
| Người dùng cho phép lại bằng thao tác mới hợp lệ | Chỉ bật trong phạm vi đồng ý mới, có chứng cứ mới |
| SDK nâng cấp phiên bản | Không tự bật lại auto tracking đã rút |
| Đóng tài khoản | Xét đồng thời quyền, hoạt động khác, lưu giữ và bản sao |

### 22.2. Chỉ số vận hành nên theo dõi

- Tỷ lệ yêu cầu rút được tiếp nhận thành công.
- Tỷ lệ đồng bộ tới các hệ thống đúng phạm vi.
- Số yêu cầu còn pending và thời gian tồn đọng theo mức nghĩa vụ/rủi ro.
- Số sự kiện hoặc email phát sinh **sau khi trạng thái có thẩm quyền là WITHDRAWN** cần điều tra.
- Số sự kiện sai thứ tự, retry trùng hoặc trạng thái cache cũ.
- Số nhà cung cấp không trả xác nhận đồng bộ.
- Tỷ lệ kiểm thử rút đồng ý thành công trên mobile, web, offline và trình duyệt không đăng nhập.
- Trạng thái xử lý dữ liệu đã thu và các yêu cầu xóa liên quan.

Các metric giám sát **không nên tạo thêm hồ sơ chi tiết theo cá nhân**. Có thể đo số lỗi tổng hợp và chỉ dùng case ID có kiểm soát để điều tra cần thiết.

### 22.3. Bằng chứng kiểm toán

- Phiên bản thông báo và mô tả cách rút.
- Mô hình mục đích và dữ liệu liên quan.
- Consent ledger có lịch sử quyết định ở mức tối thiểu.
- Sơ đồ điểm kiểm tra xử lý và bên nhận.
- Kết quả kiểm thử API, SDK, hàng đợi, nhà cung cấp.
- Quy trình giám sát lỗi, escalation và khắc phục.
- Hồ sơ xóa/hạn chế dữ liệu hoặc ngoại lệ lưu giữ.
- Quyết định PIA/DPIA và lần đánh giá lại khi thay đổi.

## 23. Tình huống xuyên suốt: nền tảng học với marketing, analytics và gợi ý

### 23.1. Bối cảnh giả định

Nền tảng **Học Mở** có ba mục đích xử lý tùy chọn:

1. **MKT:** gửi bản tin giới thiệu khóa học.
2. **ANA:** sử dụng SDK phân tích hành vi học khi cần sự đồng ý theo luật áp dụng.
3. **REC:** gợi ý nội dung cá nhân hóa dựa trên lịch sử học, trong ví dụ giả định là hoạt động dựa trên đồng ý.

Học Mở dùng email service provider, một SDK analytics gửi từ trình duyệt và một hệ thống recommendation nội bộ. Người học **Lan** đã đồng ý cả ba mục đích, sau đó muốn giữ bản tin nhưng rút đồng ý analytics và gợi ý.

### 23.2. Kết quả đúng theo mục đích

| Hoạt động | Trước rút | Sau khi rút ANA và REC | Ghi chú |
| --- | --- | --- | --- |
| Gửi bản tin MKT | Có thể xử lý khi hợp lệ | Vẫn có thể tiếp tục theo lựa chọn/căn cứ MKT | Không mặc định rút hết |
| Analytics SDK tùy chọn | Thu sự kiện được cho phép | Dừng thu/truyền các sự kiện thuộc ANA | Kiểm tra SDK thực tế |
| Hàng đợi analytics offline | Có sự kiện chờ gửi | Xem và xử lý theo trạng thái rút/nghĩa vụ | Không tự gửi tất cả khi kết nối lại |
| Gợi ý cá nhân hóa REC | Tính đặc trưng và đề xuất | Dừng xử lý dựa trên REC đã rút | Xét hồ sơ suy luận đã tạo |
| Lưu tiến độ để tiếp tục khóa | Hoạt động cốt lõi theo căn cứ riêng trong ví dụ | Có thể tiếp tục nếu căn cứ độc lập hợp lệ | Không lợi dụng dữ liệu để chạy REC |
| Log bảo mật | Ghi sự kiện cần cho an toàn theo căn cứ riêng | Không bị xóa chỉ vì rút ANA/REC | Giới hạn quyền và lưu giữ |
| Nhà cung cấp email | Có danh sách MKT | Không cần dừng MKT trong tình huống này | Phân biệt mục đích |
| Consent ledger | GRANTED cho cả ba | GRANTED MKT, WITHDRAWN ANA và REC | Ghi quyết định theo phiên bản |

### 23.3. Sơ đồ kiểm soát

~~~mermaid
flowchart TD
    A[Lan mở cài đặt quyền riêng tư] --> B[Giữ MKT, rút ANA và REC]
    B --> C[Consent service ghi quyết định/phiên bản]
    C --> D[SDK analytics tắt thu và gửi cho ANA]
    C --> E[Recommendation jobs chặn hoạt động REC]
    C --> F[Hệ thống bản tin vẫn theo điều kiện MKT]
    D --> G[Đối chiếu dữ liệu cũ, queue và nhà cung cấp]
    E --> G
    G --> H[Kiểm tra quyền xóa/hạn chế và retention phù hợp]
~~~

### 23.4. Sự cố phát sinh

Học Mở cập nhật SDK. SDK mới mặc định gửi lại một số sự kiện khi người học chuyển trang, mặc dù trạng thái ANA là WITHDRAWN. Đây là **lỗi thực thi lựa chọn**, không phải bằng chứng người học đã đồng ý lại.

Nhóm vận hành cần xác định sự kiện gì đã gửi, tới đâu, trong khoảng nào, dữ liệu của ai, hậu quả và nghĩa vụ xử lý sự cố/thông báo. Đồng thời khắc phục SDK, kiểm thử, cập nhật cấu hình và xem vòng đời dữ liệu đã tới nhà cung cấp.

### 23.5. Tiêu chí hoàn thành

- Lan có thể rút riêng ANA/REC, không phải khóa tài khoản.
- Các điểm thu/xử lý tương ứng dừng theo quyết định.
- Hàng đợi và trạng thái nhiều thiết bị không tự ghi đè.
- Các bên nhận liên quan được điều phối phù hợp.
- Dữ liệu cũ được đánh giá theo quyền, mục đích và nghĩa vụ; không hứa xóa tuyệt đối thiếu căn cứ.
- Có bằng chứng kiểm thử và khả năng truy vết sai lệch.

## 24. Tình huống cookie khi không đăng nhập

Một người dùng lần đầu mở website và chọn cho phép công cụ phân tích tùy chọn trong banner. Sau đó họ muốn rút đồng ý.

**Thiết kế tốt:** Một liên kết “Cài đặt quyền riêng tư” dễ tìm cho phép họ tắt mục đích analytics, ghi lựa chọn tại phạm vi có thẩm quyền và ngừng kích hoạt script phù hợp. Không yêu cầu đăng ký tài khoản mới. Nếu cookie/thiết bị đang mang định danh, hệ thống xử lý theo quy định và cơ chế kỹ thuật liên quan.

**Thiết kế có vấn đề:** Nút đồng ý lớn xuất hiện ngay, còn muốn rút phải gửi email hỗ trợ, xác minh danh tính bằng giấy tờ, chờ nhiều bước trong khi tracker vẫn tiếp tục gửi sự kiện.

**Tình huống đặc biệt:** Nếu người dùng đổi thiết bị hoặc xóa dữ liệu trình duyệt, website có thể không nhận ra lựa chọn cũ. Cần thiết kế hành vi mặc định phù hợp điều kiện pháp lý và thông báo đúng phạm vi quản lý; **không thể tự cho rằng thiết bị mới đồng nghĩa đồng ý mới**.

## 25. Khi nào nên đánh giá tác động quyền riêng tư?

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** theo chế độ áp dụng nên được sàng lọc khi cơ chế đồng ý/rút liên quan đến hoạt động rủi ro cao hoặc có khả năng ảnh hưởng lớn tới cá nhân.

Một số dấu hiệu:

- Theo dõi hành vi chi tiết, lâu dài hoặc trên nhiều thiết bị.
- Phân tích dữ liệu sức khỏe, sinh trắc hoặc thông tin nhạy cảm dựa trên đồng ý.
- Cá nhân hóa/phân loại làm ảnh hưởng đáng kể tới người học.
- Dùng dữ liệu để huấn luyện mô hình AI có khả năng liên kết cá nhân.
- Chia sẻ tới nhiều processor, subprocessor hoặc bên độc lập ở các quốc gia khác.
- Quy trình rút khó hoàn thành do phụ thuộc hàng loạt hệ thống cũ.
- Người dùng là trẻ em hoặc nhóm dễ bị tổn thương.
- Sự đồng ý không thực sự tự nguyện vì quan hệ bất cân xứng.
- Cơ chế rút không thể lan tới các bản sao hoặc SDK client.

### 25.1. Mẫu bảng rủi ro

| Tình huống | Nguy cơ đối với cá nhân | Kiểm soát |
| --- | --- | --- |
| Nút rút ẩn sâu, nhiều bước | Cá nhân không thực thi được lựa chọn | Giao diện dễ tìm, kiểm thử usability |
| Backend ghi WITHDRAWN nhưng SDK tiếp tục thu | Theo dõi ngoài lựa chọn đã rút | Chặn ở nguồn, test SDK, giám sát sự kiện |
| Nhà cung cấp không nhận thông tin rút | Tiếp tục marketing/phân tích | DPA, API đồng bộ, retry, xác nhận và escalation |
| Cờ cũ khôi phục từ backup | Tái kích hoạt xử lý không được phép | Consent ledger có thẩm quyền, version và phục hồi an toàn |
| Dữ liệu nhạy cảm dùng để huấn luyện AI | Khó kiểm soát dữ liệu đầu ra, suy luận cá nhân | Đánh giá mục đích, kiểm soát dataset, ngừng xử lý tương lai và hỗ trợ quyền |
| Rút đồng ý làm mất truy cập dịch vụ cốt lõi | Tạo áp lực buộc tiếp tục đồng ý | Tách mục đích và căn cứ thực sự |
| Giữ quá nhiều chứng cứ consent | Tạo kho lịch sử hành vi không cần | Tối thiểu hóa bản ghi, quyền và retention |
| Bản sao trong log, queue, warehouse còn dữ liệu | Tiếp tục sử dụng ngoài mục đích, khó thực hiện quyền | Lập bản đồ luồng, kiểm soát downstream và lịch xóa |

Đánh giá tốt cần ghi **mục đích, đối tượng, dữ liệu, bên nhận, khả năng rút thực tế, rủi ro còn lại, biện pháp và người phê duyệt**. Không được chỉ đánh dấu “có nút từ chối” rồi bỏ qua kết quả trong hệ thống.

## 26. Checklist thiết kế và phát hành

### A. Pháp lý và mục đích

- [ ] Đã xác định hoạt động nào thực sự **dựa trên đồng ý**.
- [ ] Đã mô tả mục đích và phân biệt với căn cứ xử lý khác.
- [ ] Đã xác định điều kiện bổ sung với dữ liệu đặc biệt/nhạy cảm và trẻ em nếu có.
- [ ] Nội dung thông báo nói rõ quyền rút và cách thực hiện trước khi cá nhân đồng ý.
- [ ] Phạm vi của mỗi lựa chọn rõ ràng theo mục đích, loại dữ liệu và bên nhận.
- [ ] Việc rút không bị dùng làm lý do gây bất lợi thiếu căn cứ.
- [ ] Có quy trình phân biệt rút đồng ý, phản đối tiếp thị và xóa dữ liệu.

### B. Giao diện và trải nghiệm

- [ ] Người dùng tìm thấy nơi rút dễ như nơi đồng ý về mặt rào cản thực tế.
- [ ] Không buộc gọi điện/gửi giấy tờ/tạo tài khoản nếu không cần.
- [ ] Không dùng ngôn ngữ gây áp lực hoặc xác nhận lặp vô lý.
- [ ] Có thể rút riêng từng mục đích khi phù hợp.
- [ ] Giao diện hiển thị trạng thái thực tế, không báo thành công giả.
- [ ] Có hỗ trợ khi không đăng nhập hoặc khi thiết bị offline theo phạm vi phù hợp.
- [ ] Có kịch bản kiểm thử khả năng tiếp cận và nhóm người dùng khác nhau.

### C. Hệ thống và bên nhận

- [ ] Có nguồn trạng thái consent có thẩm quyền và lịch sử phiên bản phù hợp.
- [ ] Điểm thu, gửi, tạo phân khúc, profiling và job nền kiểm tra trạng thái.
- [ ] Sự kiện rút không bị ghi đè bởi cache hoặc sự kiện GRANTED cũ.
- [ ] Hàng đợi, retry, offline và nhiều thiết bị được xử lý đúng.
- [ ] SDK client, tag manager và luồng direct-to-vendor được kiểm thử.
- [ ] Processor, subprocessor và bên nhận liên quan có cơ chế phối hợp.
- [ ] Có giám sát lỗi đồng bộ và kế hoạch xử lý/escalation.
- [ ] Backup restore không làm sống lại đồng ý đã rút.

### D. Vòng đời và giải trình

- [ ] Có bản đồ dữ liệu đã thu và tập dữ liệu trung gian.
- [ ] Đã xác định xử lý nào phải ngừng và dữ liệu nào cần xóa/hạn chế theo luật.
- [ ] Có chính sách riêng cho suppression record/chứng cứ thay đổi lựa chọn.
- [ ] Dữ liệu trong log, queue, analytics, AI, bản xuất và nhà cung cấp được xem xét.
- [ ] Có thể thực hiện và phản hồi các quyền theo phạm vi và thời hạn áp dụng.
- [ ] Có kết quả kiểm thử và chứng cứ về trạng thái hạ nguồn.
- [ ] Đã sàng lọc PIA/DPIA và ghi nhận rủi ro còn lại.
- [ ] Đã có owner, quy trình hậu kiểm và sự kiện đánh giá lại khi thay đổi mục đích/SDK/bên nhận.

## 27. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Đã đồng ý một lần là đồng ý mãi.” | Với hoạt động dựa trên đồng ý, quyền rút lại cần được thực thi theo luật áp dụng. |
| “Rút đồng ý khiến mọi xử lý trước đó thành trái luật.” | GDPR Điều 7(3) nêu rút không ảnh hưởng tính hợp pháp của xử lý trước khi rút. |
| “Rút đồng ý đồng nghĩa xóa mọi dữ liệu ngay.” | Cần đánh giá riêng quyền xóa, căn cứ khác và ngoại lệ lưu giữ. |
| “Người dùng tắt nút là backend tự hiểu.” | Cần chặn luồng thực, đồng bộ tới queue, SDK và bên nhận. |
| “Để rút, ai cũng phải gọi điện xác minh.” | Mức xác minh phải phù hợp; không tạo rào cản vô lý. |
| “Rút marketing thì phải khóa tài khoản.” | Mục đích độc lập phải được tách nếu hoạt động cốt lõi có căn cứ khác. |
| “Chỉ cần xóa cookie là đã xử lý quyền rút.” | Backend và bên nhận vẫn có thể giữ/xử lý dữ liệu. |
| “Không còn đồng ý thì chỉ cần đổi căn cứ sang lợi ích hợp pháp.” | Không thể tự ý chuyển căn cứ chỉ để né quyết định rút; phải đánh giá tính hợp pháp, minh bạch và điều kiện thực tế. |
| “Chờ nhà cung cấp xác nhận rồi mới ghi nhận việc rút.” | Quyết định phải được tiếp nhận đúng tại nguồn, chặn xử lý trong phạm vi kiểm soát và điều phối hạ nguồn. |
| “Không đăng nhập thì không thể rút đồng ý.” | Phải thiết kế cơ chế phù hợp cho phạm vi lựa chọn, ví dụ trung tâm cài đặt trên trình duyệt. |
| “Dữ liệu đã ở tập AI nên không cần xem xét rút.” | Cần đánh giá giai đoạn xử lý, dữ liệu còn liên kết cá nhân, quyền và khả năng kiểm soát. |
| “Giữ toàn bộ lịch sử consent vô thời hạn để chứng minh.” | Bằng chứng cũng là dữ liệu cần mục đích, giới hạn và lưu giữ hợp lý. |
| “Khôi phục dữ liệu backup không ảnh hưởng consent.” | Backup cũ có thể làm sống lại lựa chọn GRANTED và tác vụ sai mục đích. |
| “Có DPA với nhà cung cấp là đủ.” | Phải kiểm tra API, trạng thái đồng bộ, khả năng thực thi và bằng chứng. |

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Người học đã đồng ý nhận email quảng cáo. Sau ba tháng, họ rút đồng ý. Hai email đã được gửi hợp lệ trước đó có tự trở thành trái luật không?

**Gợi ý:** Không. Theo GDPR Điều 7(3), việc rút không ảnh hưởng tính hợp pháp của xử lý đã diễn ra dựa trên đồng ý trước thời điểm rút. Nhưng các email marketing mới cần ngừng nếu không còn căn cứ tương ứng.

**Câu 2.** Người học rút đồng ý analytics, nhưng vẫn muốn lưu tiến độ bài. Có cần xóa tài khoản không?

**Gợi ý:** Không mặc định. Phải phân biệt mục đích analytics và lưu tiến độ, kiểm tra căn cứ của từng hoạt động và thực thi rút chỉ trong phạm vi liên quan.

**Câu 3.** Một website cho đồng ý bằng một cú nhấp nhưng muốn rút phải gọi hotline, gửi giấy tờ và chờ nhiều bước. Vấn đề là gì?

**Gợi ý:** Có dấu hiệu tạo rào cản không phù hợp với nguyên tắc rút dễ như đồng ý; xác minh phải tương xứng, không dùng làm cách cản trở quyền.

**Câu 4.** Cờ marketing trong CRM là WITHDRAWN nhưng email provider vẫn gửi từ chiến dịch đã xếp hàng. Kết quả đã đạt chưa?

**Gợi ý:** Chưa. Cần quản lý job/hàng đợi, chặn gửi trong khả năng, đồng bộ ESP, giám sát lỗi và xử lý các sự kiện gửi ngoài lựa chọn.

**Câu 5.** Người dùng xóa cookie của website. Điều đó có chứng minh nhà cung cấp analytics đã xóa toàn bộ dữ liệu cá nhân trước đây không?

**Gợi ý:** Không. Phải xét riêng dữ liệu backend, bên nhận, lưu giữ và quyền tương ứng.

**Câu 6.** Một hệ thống dùng dữ liệu sức khỏe dựa trên explicit consent. Khi cá nhân rút, chỉ cần cập nhật UI và vẫn tiếp tục profiling có được không?

**Gợi ý:** Không. Phải đánh giá dừng xử lý dựa trên sự đồng ý đã rút, điều kiện dữ liệu đặc biệt và dữ liệu/đầu ra đã tồn tại.

**Câu 7.** Một worker đến muộn với sự kiện GRANTED phiên bản 8, trong khi WITHDRAWN phiên bản 9 đã ghi vào ledger. Trạng thái nào được ưu tiên?

**Gợi ý:** Sự kiện cũ không được ghi đè quyết định mới; dùng nguồn trạng thái có thẩm quyền và version/order.

**Câu 8.** Vì sao có thể cần giữ một chỉ dấu tối thiểu rằng người học không muốn nhận quảng cáo?

**Gợi ý:** Để tránh gửi lại khi dữ liệu marketing cũ được nhập lại và để giải trình; nhưng chỉ dấu phải giới hạn mục đích, dữ liệu, quyền và thời hạn phù hợp.

**Câu 9.** Một người rút đồng ý khi offline. Ứng dụng vẫn gửi hàng đợi analytics khi online trở lại rồi mới cập nhật lựa chọn. Cần kiểm tra điều gì?

**Gợi ý:** Dừng thu local ngay khi phù hợp, xử lý hàng đợi theo quyết định mới và đồng bộ theo thứ tự tin cậy; không gửi dữ liệu ngoài phạm vi rồi mới chặn.

**Câu 10.** Tại sao không thể tự động đổi căn cứ sang “lợi ích hợp pháp” ngay sau khi người dùng rút đồng ý?

**Gợi ý:** Không được đổi căn cứ như mẹo né quyền rút. Cần đánh giá căn cứ thực sự phù hợp với hoạt động, minh bạch, quyền và các điều kiện của luật áp dụng; không phải mục đích nào cũng có căn cứ thay thế.

## 29. Bài tập tình huống tổng hợp

**Đề bài:** Nền tảng **EduCloud** có học viên dùng web và mobile. Khi đăng ký, người học được chọn riêng:

- Nhận email ưu đãi khóa học.
- Cho phép SDK phân tích hoạt động học.
- Cho phép cá nhân hóa bài học từ lịch sử tiến độ.

EduCloud sử dụng CRM, email provider, mobile analytics SDK, data warehouse, công cụ gợi ý AI và kho backup. Sau một thời gian, học viên M rút đồng ý cả ba mục đích qua mobile khi mất mạng. Hai giờ sau, app có mạng trở lại. Trong khoảng này, hệ thống đã lên lịch chiến dịch email và data warehouse có một job tính đặc trưng để đưa vào mô hình gợi ý.

Hãy xây dựng phương án gồm:

1. **Phân loại mục đích:** xác định hoạt động nào dựa trên đồng ý; tách hoạt động học cốt lõi có căn cứ khác nếu có.
2. **UX:** thiết kế thông báo cho M lúc offline và khi backend nhận quyết định, tránh thông báo thành công vượt thực tế.
3. **Trạng thái:** vẽ ledger theo mục đích, version, timestamp và nguồn lựa chọn.
4. **Thu thập:** quyết định SDK mobile có thể dừng gì ngay khi người dùng rút trong lúc offline.
5. **Đồng bộ:** thiết kế hàng đợi rút đồng ý theo thứ tự, chống sự kiện cũ ghi đè và retry idempotent.
6. **Email:** xác định cách loại M khỏi chiến dịch đã lên lịch và xử lý khi email provider không phản hồi.
7. **Analytics:** kiểm tra event đang chờ gửi, sự kiện đã thu, kho warehouse và lịch lưu giữ.
8. **AI:** xác định dữ liệu huấn luyện/đặc trưng và thao tác tương lai phải dừng; xét nghĩa vụ với dữ liệu đã xử lý.
9. **Bên nhận:** xem DPA, subprocessor, thời hạn đồng bộ và khả năng chứng minh thực thi.
10. **Quyền và xóa:** xác định dữ liệu nào cần xóa/hạn chế, dữ liệu nào còn căn cứ hợp lệ và cách phản hồi M.
11. **Kiểm thử:** lập tối thiểu sáu case gồm offline, thiết bị thứ hai, sự kiện cũ, backup restore, SDK upgrade và job đang chạy.
12. **PIA/DPIA:** nêu rủi ro đối với M, biện pháp giảm, rủi ro còn lại và người phê duyệt.

**Tiêu chí đạt:** Phương án chứng minh được M có thể rút **từng mục đích rõ ràng**, trạng thái rút không bị mất vì offline hoặc xung đột, việc thu/điều phối xử lý không tiếp tục ngoài căn cứ, dữ liệu đã có được đánh giá riêng và quá trình có bằng chứng kiểm chứng. Tránh nhầm “rút đồng ý” với “xóa toàn bộ tài khoản” hoặc “đổi căn cứ để tiếp tục xử lý”.

## 30. Ghi nhớ

**Rút lại đồng ý là một quyết định của chủ thể dữ liệu có tác động thực sự đến hoạt động xử lý dựa trên đồng ý.** Dưới GDPR, cá nhân có quyền rút bất kỳ lúc nào; rút không làm mất tính hợp pháp của xử lý trước đó, và việc rút phải dễ như việc đưa ra đồng ý.

Để quyền này hoạt động, hệ thống cần **mục đích được tách rõ, giao diện dễ dùng, nguồn trạng thái có thẩm quyền, cơ chế chặn tại điểm xử lý, đồng bộ tới SDK/processor/bên nhận, xử lý hàng đợi và xung đột, kiểm soát dữ liệu đã lưu cùng bằng chứng giải trình**. Rút đồng ý không tự động có nghĩa xóa mọi dữ liệu hay dừng mọi hoạt động có căn cứ độc lập; nhưng cũng không thể chỉ tắt một nút trên màn hình rồi tiếp tục thu, chia sẻ hoặc phân tích trái với quyết định đã rút.
