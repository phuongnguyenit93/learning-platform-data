# Thuật ngữ nền tảng cần nắm

**Chương:** Định hướng quyền riêng tư  
**Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân.

Quyền riêng tư không chỉ liên quan đến việc giữ bí mật mật khẩu hay ngăn kẻ tấn công đọc dữ liệu. Một hệ thống vẫn có thể được bảo mật tốt nhưng xâm phạm quyền riêng tư nếu thu thập quá nhiều thông tin, dùng dữ liệu ngoài mục đích đã thông báo hoặc giữ dữ liệu lâu hơn mức cần thiết. Để thiết kế và vận hành hệ thống có trách nhiệm, trước hết cần thống nhất cách hiểu các thuật ngữ cơ bản.

Sau bài này, người học có thể:

- Phân biệt **dữ liệu cá nhân**, **dữ liệu nhạy cảm**, **dữ liệu đã giả danh**, **dữ liệu đã ẩn danh** và **dữ liệu tổng hợp**.
- Xác định ai là **chủ thể dữ liệu**, ai quyết định mục đích xử lý và ai chỉ xử lý dữ liệu theo chỉ dẫn.
- Giải thích **mục đích xử lý**, **căn cứ xử lý**, **sự đồng ý**, **thông báo quyền riêng tư** và các **quyền của chủ thể dữ liệu**.
- Dùng các khái niệm **Privacy by Design**, **Privacy by Default**, **giảm thiểu dữ liệu**, **thời hạn lưu giữ**, **xóa dữ liệu** và **đánh giá tác động quyền riêng tư** vào một tình huống thực tế.

> **Lưu ý về pháp lý:** Tên gọi, phân loại dữ liệu, quyền và nghĩa vụ cụ thể có thể khác nhau giữa các hệ thống pháp luật và từng bối cảnh xử lý. Các định nghĩa dưới đây cung cấp nền tảng để nhận diện và đặt câu hỏi đúng; khi triển khai thực tế phải đối chiếu quy định áp dụng, chính sách tổ chức và thỏa thuận với các bên liên quan.

## 1. Dữ liệu nào liên quan đến một con người?

Hãy hình dung một nền tảng học trực tuyến lưu email đăng nhập, tiến độ học, kết quả bài kiểm tra, địa chỉ IP và lịch sử thao tác. Không phải trường dữ liệu nào cũng chứa họ tên, nhưng nhiều trường vẫn có thể gắn với một người cụ thể khi kết hợp với các nguồn khác.

| Thuật ngữ | Ý nghĩa cốt lõi | Ví dụ và điểm cần phân biệt |
|---|---|---|
| **Dữ liệu (data)** | Thông tin được ghi nhận ở dạng số, văn bản, hình ảnh, âm thanh hoặc dạng khác. | Tên khóa học, số lượt xem, email, điểm kiểm tra đều là dữ liệu; không phải tất cả đều là dữ liệu cá nhân. |
| **Dữ liệu cá nhân (personal data)** | Thông tin về một cá nhân đã được xác định hoặc có thể được xác định bằng các phương tiện hợp lý, trực tiếp hay gián tiếp. | Email cá nhân, mã học viên có bảng ánh xạ, vị trí gắn với tài khoản, lịch sử học gắn với người dùng. |
| **Định danh trực tiếp** | Thông tin có khả năng chỉ ra một cá nhân mà không cần nhiều thông tin bổ sung. | Họ tên kết hợp thông tin liên hệ, số giấy tờ định danh, email gắn với cá nhân. |
| **Định danh gián tiếp** | Thông tin có thể liên kết với một người qua dữ liệu phụ trợ hoặc sự kết hợp của nhiều dấu hiệu. | Mã thiết bị, cookie, địa chỉ IP, chuỗi sự kiện học tập có thể truy về tài khoản. |
| **Dữ liệu cá nhân nhạy cảm** | Nhóm dữ liệu mà việc xử lý có thể gây ảnh hưởng đáng kể đến quyền và lợi ích của cá nhân; phạm vi cụ thể tùy quy định. | Dữ liệu sức khỏe, sinh trắc học dùng để nhận dạng, vị trí chính xác hoặc thông tin tài chính có thể cần bảo vệ tăng cường tùy trường hợp. |
| **Chủ thể dữ liệu (data subject)** | Cá nhân mà dữ liệu cá nhân đang được xử lý nói đến. | Học viên, giảng viên hoặc nhân viên có thông tin trên nền tảng. |
| **Thuộc tính / trường dữ liệu (data field)** | Một đơn vị thông tin cụ thể trong bản ghi. | email, course_id, completion_rate, last_login_at; phải đánh giá tính cá nhân theo ngữ cảnh liên kết. |
| **Dữ liệu suy luận (inferred data)** | Kết luận, đánh giá hoặc dự đoán rút ra từ dữ liệu sẵn có. | Nhãn “có nguy cơ bỏ học” suy ra từ tần suất đăng nhập; nếu gắn với học viên, đây vẫn có thể là dữ liệu cá nhân. |
| **Hồ sơ hóa (profiling)** | Dùng xử lý dữ liệu để phân tích hoặc dự đoán đặc điểm, sở thích, hành vi hay khả năng của cá nhân. | Xếp hạng mức độ tương tác để cá nhân hóa gợi ý nội dung. |
| **Dữ liệu tổng hợp (aggregated data)** | Dữ liệu được gộp thành các thống kê của nhiều bản ghi. | “70% học viên đã hoàn tất bài 1”; vẫn cần xem có thể suy ra thông tin cá nhân khi nhóm quá nhỏ hay không. |

**Nguyên tắc nhận diện:** đừng chỉ nhìn một cột riêng lẻ. Một mã ngẫu nhiên có thể không tiết lộ tên ngay lập tức, nhưng nếu hệ thống có bảng ánh xạ mã đó với tài khoản, bản ghi vẫn liên quan đến cá nhân. Ngược lại, một thống kê tổng hợp đủ rộng, không thể liên kết hợp lý trở lại từng người, có thể nằm ngoài phạm vi dữ liệu cá nhân theo quy định tương ứng.

### Dữ liệu cá nhân không đồng nghĩa dữ liệu bí mật

Một thông tin đã xuất hiện công khai, chẳng hạn tên người viết bài trên trang cộng đồng, vẫn có thể là dữ liệu cá nhân. **Công khai** mô tả khả năng tiếp cận; **cá nhân** mô tả mối liên hệ với một con người. Việc công khai không tự động cho phép sao chép, ghép nối hay sử dụng cho mọi mục đích.

Đặc biệt thận trọng khi xử lý thông tin trẻ em và nhóm dễ bị tổn thương: cần xem điều kiện đồng ý hoặc đại diện, ngôn ngữ thông báo, mục đích sử dụng và mức bảo vệ phù hợp với luật áp dụng.

## 2. Quyền riêng tư, bảo mật và quản trị dữ liệu khác nhau thế nào?

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| **Quyền riêng tư (privacy)** | Có nên thu thập, sử dụng, chia sẻ thông tin này không, vì mục đích gì và người liên quan có những lựa chọn, quyền gì? | Có cần thu ngày sinh để gợi ý một khóa học hay không? |
| **Bảo vệ dữ liệu cá nhân (data protection)** | Những nguyên tắc, nghĩa vụ và biện pháp nào bảo vệ dữ liệu cá nhân trong quá trình xử lý? | Đặt căn cứ xử lý, quyền truy cập, thời hạn lưu, quy trình tiếp nhận yêu cầu xóa. |
| **An toàn, bảo mật thông tin (information security)** | Làm sao bảo vệ tính bí mật, toàn vẹn và khả dụng của thông tin, hệ thống? | Mã hóa, xác thực đa yếu tố, giám sát truy cập, sao lưu phục hồi. |
| **Quản trị dữ liệu (data governance)** | Ai sở hữu trách nhiệm, xác định tiêu chuẩn, chất lượng, nguồn gốc và vòng đời dữ liệu? | Danh mục dữ liệu, người chịu trách nhiệm, quy tắc phân loại và chính sách lưu giữ. |

Các lĩnh vực này hỗ trợ nhau, nhưng giải quyết các câu hỏi khác nhau. Ví dụ, một tập dữ liệu được mã hóa và phân quyền chặt chẽ vẫn có thể vi phạm nguyên tắc giảm thiểu nếu thu thập những thông tin không cần cho mục đích đã công bố.

## 3. Ai có trách nhiệm với việc xử lý dữ liệu?

**Xử lý dữ liệu cá nhân (processing)** là khái niệm rộng: thu thập, ghi nhận, tổ chức, lưu trữ, truy xuất, sử dụng, phân tích, chia sẻ, sửa đổi, hạn chế xử lý, xóa hoặc hủy đều có thể là hoạt động xử lý. Không cần có giao dịch mua bán dữ liệu mới được xem là xử lý.

| Thuật ngữ | Vai trò / trách nhiệm cơ bản | Tình huống minh họa |
|---|---|---|
| **Bên kiểm soát dữ liệu (controller)** | Quyết định **vì sao** và những cách thức thiết yếu **như thế nào** dữ liệu cá nhân được xử lý. | Đơn vị vận hành nền tảng quyết định thu tiến độ học để theo dõi hoàn thành khóa học. |
| **Bên xử lý dữ liệu (processor)** | Xử lý dữ liệu nhân danh bên kiểm soát, theo phạm vi và chỉ dẫn được giao. | Nhà cung cấp hạ tầng lưu trữ bản ghi học tập theo hợp đồng và chỉ dẫn. |
| **Đồng kiểm soát (joint controllers)** | Hai hay nhiều bên cùng quyết định mục đích và phương thức xử lý theo một cơ chế pháp lý có áp dụng. | Hai đơn vị cùng thiết kế chương trình phân tích học viên và cùng quyết định dữ liệu được dùng. |
| **Bên nhận dữ liệu (recipient)** | Cá nhân hoặc tổ chức được tiết lộ hay chuyển dữ liệu đến; chưa đủ thông tin để tự kết luận họ là controller hay processor. | Đơn vị gửi thông báo được nhận địa chỉ email để thực hiện dịch vụ. |
| **Bên thứ ba (third party)** | Bên khác với các chủ thể chính trong quan hệ xử lý, theo định nghĩa của luật hoặc thỏa thuận liên quan. | Một mạng quảng cáo độc lập nhận dữ liệu người học để tự xác định mục đích quảng cáo. |
| **Người được ủy quyền / nhân sự nội bộ** | Người truy cập hoặc xử lý dữ liệu trong phạm vi nhiệm vụ đã cấp. | Nhân viên hỗ trợ được xem thông tin tài khoản cần thiết để xử lý yêu cầu. |
| **Đầu mối bảo vệ dữ liệu / DPO** | Người hoặc bộ phận hỗ trợ tư vấn, giám sát tuân thủ và phối hợp các yêu cầu bảo vệ dữ liệu, tùy cơ chế áp dụng. | Đầu mối được liên hệ khi phát sinh yêu cầu thực hiện quyền hay đánh giá rủi ro. |

**Cách phân biệt controller và processor:** hỏi “ai quyết định mục đích xử lý?” trước, rồi hỏi “ai thực hiện theo chỉ dẫn của ai?”. Cùng một nhà cung cấp có thể là processor đối với dữ liệu lưu trữ hộ khách hàng nhưng là controller đối với dữ liệu riêng họ dùng để quản lý tài khoản và thanh toán. Tên gọi trong hợp đồng cần phản ánh hoạt động thực tế; không đủ để chỉ tự gắn nhãn cho vai trò.

### Khi chia sẻ dữ liệu cho đối tác

**Chia sẻ (sharing/disclosure)** là làm cho bên khác có thể tiếp cận dữ liệu. **Chuyển giao (transfer)** nhấn mạnh việc chuyển dữ liệu hoặc quyền kiểm soát/khả năng tiếp cận trong một quan hệ cụ thể. **Chuyển dữ liệu xuyên biên giới (cross-border transfer)** phát sinh khi việc chuyển hay truy cập dữ liệu có yếu tố lãnh thổ khác nhau theo pháp luật áp dụng.

Trước khi chia sẻ, cần xác định bên nhận, mục đích, nhóm dữ liệu, vai trò, căn cứ xử lý, biện pháp bảo vệ, quyền của chủ thể dữ liệu và quy định về chuyển giao nếu có. Việc thuê dịch vụ đám mây không làm mất trách nhiệm quản trị dữ liệu của đơn vị quyết định mục đích.

## 4. Vì sao xử lý: mục đích, căn cứ và sự đồng ý

Đây là nhóm thuật ngữ thường bị nhầm lẫn nhất khi thiết kế sản phẩm.

| Thuật ngữ | Cần hiểu chính xác |
|---|---|
| **Mục đích xử lý (purpose)** | Kết quả cụ thể, có thể giải thích được, mà tổ chức muốn đạt được bằng việc xử lý. “Cải thiện trải nghiệm” thường quá rộng nếu không làm rõ hoạt động thực tế. |
| **Giới hạn mục đích (purpose limitation)** | Thu thập cho mục đích xác định và đánh giá lại trước khi dùng cho mục đích mới, không tương thích. |
| **Căn cứ xử lý / căn cứ pháp lý (lawful basis)** | Điều kiện theo quy định áp dụng cho phép xử lý dữ liệu trong hoàn cảnh cụ thể; không mặc nhiên là sự đồng ý trong mọi tình huống. |
| **Sự đồng ý (consent)** | Biểu thị ý chí chấp thuận việc xử lý cụ thể của chủ thể dữ liệu, đáp ứng các yêu cầu về tính tự nguyện, rõ ràng, được thông tin và hình thức theo luật áp dụng. |
| **Rút lại sự đồng ý (withdrawal)** | Khả năng chấm dứt việc xử lý dựa trên sự đồng ý cho tương lai, theo cơ chế và giới hạn pháp luật. Việc rút lại thường không tự động làm hoạt động đã hợp pháp trước đó thành trái phép. |
| **Thông báo quyền riêng tư (privacy notice)** | Thông tin dễ tiếp cận cho biết ai xử lý, thu gì, để làm gì, chia sẻ với ai, lưu bao lâu và cá nhân có quyền, kênh liên hệ nào. |
| **Minh bạch (transparency)** | Trình bày hoạt động xử lý đúng thực tế, dễ hiểu, đúng thời điểm và phù hợp với đối tượng nhận thông tin. |
| **Lựa chọn tham gia / từ chối (opt-in / opt-out)** | Cơ chế thể hiện lựa chọn; giá trị pháp lý phụ thuộc mục đích, loại dữ liệu và luật áp dụng. Không phải mọi lựa chọn từ chối đều thay thế được yêu cầu đồng ý trước. |

Ví dụ, nền tảng học cần email để tạo và quản lý tài khoản; đồng thời muốn gửi bản tin giới thiệu khóa học. Hai hoạt động có **mục đích khác nhau**, nên phải đánh giá **căn cứ xử lý và cách thông báo** cho từng hoạt động. Không nên gộp quyền nhận bản tin vào điều kiện bắt buộc để sử dụng chức năng học nếu không có cơ sở phù hợp.

Một lời mời đồng ý cho bản tin, nếu sử dụng cơ chế đồng ý, có thể trình bày theo hướng:

> Tôi đồng ý nhận email giới thiệu khóa học mới. Tôi có thể dừng nhận các email này qua liên kết hủy đăng ký trong thư hoặc cài đặt tài khoản.

Câu này cần đi kèm danh tính bên gửi và thông tin xử lý thích hợp; nó không thay thế thông báo quyền riêng tư đầy đủ. Tránh ô đánh dấu được chọn sẵn, lựa chọn mơ hồ hoặc cách từ chối khó hơn đáng kể so với chấp thuận khi quy định yêu cầu sự đồng ý thực chất.

**Phân biệt ba câu hỏi:** “Xử lý để làm gì?” là **mục đích**; “được phép dựa trên cơ sở nào?” là **căn cứ**; “người dùng đã được giải thích những gì?” là **minh bạch**. Có thông báo không đồng nghĩa đã có sự đồng ý hợp lệ; có sự đồng ý không đồng nghĩa được xử lý vô hạn định.

## 5. Vòng đời dữ liệu cá nhân và các nguyên tắc đi kèm

Quyền riêng tư phải được xem xét **trước khi thu thập** và trong mọi lần sử dụng hoặc thay đổi hệ thống, không chỉ khi dữ liệu sắp bị xóa.

~~~mermaid
flowchart LR
    A["Xác định mục đích và căn cứ"] --> B["Thu thập tối thiểu"]
    B --> C["Sử dụng có kiểm soát"]
    C --> D["Chia sẻ khi phù hợp"]
    C --> E["Lưu giữ và bảo vệ"]
    D --> E
    E --> F["Rà soát thời hạn"]
    F --> G["Xóa / hủy / ẩn danh phù hợp"]
    F -->|"Còn lý do hợp lệ"| E
~~~

| Giai đoạn | Thuật ngữ và câu hỏi nên đặt | Ví dụ trên nền tảng học |
|---|---|---|
| **Thiết kế** | **Privacy by Design**: đưa yêu cầu quyền riêng tư vào quyết định sản phẩm, mô hình dữ liệu, API và kiến trúc ngay từ đầu. | Xem có thể gợi ý khóa học bằng tiến độ học thay vì thu thêm ngày sinh, vị trí chính xác. |
| **Thiết lập mặc định** | **Privacy by Default**: với mỗi mục đích, mặc định giới hạn dữ liệu, quyền truy cập, thời gian lưu và phạm vi chia sẻ theo mức cần thiết. | Hồ sơ học viên không tự động công khai lịch sử học cho toàn bộ lớp. |
| **Thu thập** | **Giảm thiểu dữ liệu (data minimization)**: chỉ lấy những trường thích hợp, liên quan và cần thiết cho mục đích xác định. | Tính tiến độ cần mã bài và trạng thái hoàn thành, thường không cần số giấy tờ định danh. |
| **Sử dụng** | **Giới hạn mục đích** và **độ chính xác (accuracy)**: xử lý trong phạm vi phù hợp, sửa dữ liệu sai khi cần. | Không tự chuyển dữ liệu hỗ trợ kỹ thuật sang chiến dịch quảng cáo. |
| **Truy cập / chia sẻ** | **Quyền truy cập tối thiểu (least privilege)** và **cần biết (need to know)**: chỉ đúng người, đúng dữ liệu, đúng nhiệm vụ. | Người hỗ trợ kỹ thuật không mặc nhiên được xem điểm chi tiết của mọi học viên. |
| **Lưu giữ** | **Thời hạn lưu giữ (retention period)** và **giới hạn lưu trữ (storage limitation)**: xác định thời gian và lý do giữ dữ liệu. | Lập thời hạn cho nhật ký kỹ thuật khác với thời hạn lưu kết quả học tập. |
| **Kết thúc** | **Xóa / hủy (deletion / destruction)** hoặc **ẩn danh (anonymization)** nếu phù hợp: ngừng giữ dữ liệu có thể nhận diện khi không còn căn cứ hoặc nhu cầu hợp lệ. | Xóa dữ liệu cá nhân theo yêu cầu hợp lệ và xử lý bản sao, hệ thống phụ trợ, bản sao lưu theo chính sách. |

### Giữ dữ liệu bao lâu?

**Chính sách lưu giữ (retention policy)** đặt nguyên tắc và thời hạn cho từng loại dữ liệu, gắn với mục đích, nghĩa vụ hợp lệ và khả năng đáp ứng yêu cầu của cá nhân. **Lịch lưu giữ (retention schedule)** chuyển nguyên tắc đó thành bảng thực thi: loại bản ghi, chủ sở hữu, mốc tính thời hạn, thời điểm rà soát, phương pháp xóa hoặc lưu trữ theo quy định.

Không nên dùng một thời hạn chung cho mọi trường dữ liệu. Nhật ký chống lạm dụng, tiến độ học, hồ sơ thanh toán và danh sách nhận bản tin có mục đích và điều kiện lưu khác nhau. Khi xóa trên cơ sở dữ liệu chính, cần xem thêm dữ liệu trong bộ nhớ đệm, bản xuất, kho phân tích, dịch vụ đối tác và cơ chế hết hạn của bản sao lưu. **Xóa khỏi giao diện** không đủ để khẳng định mọi bản sao đã được loại bỏ.

## 6. Giả danh, ẩn danh, mã hóa: giống nhau ở đâu, khác nhau ở đâu?

Các kỹ thuật này thường được dùng để giảm rủi ro, nhưng tác dụng và mức độ bảo vệ khác nhau.

| Kỹ thuật / trạng thái | Đặc điểm | Điều không nên suy diễn |
|---|---|---|
| **Giả danh (pseudonymization)** | Thay hoặc tách dấu hiệu định danh; cần thông tin bổ sung để gắn trở lại người cụ thể, ví dụ bảng ánh xạ user_id và danh tính được giữ riêng. | Dữ liệu đã giả danh vẫn thường là dữ liệu cá nhân đối với bên có khả năng liên kết hợp lý. |
| **Ẩn danh (anonymization)** | Xử lý để không còn khả năng nhận diện một cá nhân bằng phương tiện có thể được sử dụng một cách hợp lý, xét cả dữ liệu và bối cảnh. | Chỉ xóa cột tên hoặc email chưa đủ để gọi là ẩn danh; phải xem nguy cơ tái nhận diện. |
| **Mã hóa (encryption)** | Biến dữ liệu thành dạng không đọc được nếu không có khóa giải mã phù hợp, giúp bảo vệ tính bí mật. | Bên có khóa vẫn giải mã được; mã hóa không tự chuyển dữ liệu cá nhân thành dữ liệu ẩn danh. |
| **Băm (hashing)** | Tạo giá trị đại diện từ đầu vào theo thuật toán; thường một chiều theo thiết kế. | Băm email hoặc số định danh không tự bảo đảm ẩn danh vì có thể đoán hoặc đối chiếu lại giá trị gốc. |
| **Tổng hợp (aggregation)** | Kết hợp dữ liệu thành số liệu nhóm, tỷ lệ hoặc thống kê. | Nhóm quá nhỏ, nhiều chiều lọc hoặc có nguồn đối chiếu có thể làm lộ thông tin về từng cá nhân. |
| **Che / ẩn trường (masking)** | Giới hạn phần thông tin hiển thị, ví dụ h***@example.com. | Bản gốc có thể vẫn tồn tại trong hệ thống và phải được quản lý như dữ liệu cá nhân. |

**Ví dụ:** Dịch vụ gợi ý khóa học nhận mã học viên ngẫu nhiên và lịch sử hoàn thành bài. Nếu máy chủ khác vẫn giữ bảng nối mã với tài khoản, đó là **giả danh**. Nếu chỉ xuất báo cáo “số lượt hoàn thành theo khóa”, cần kiểm tra kích thước nhóm, khả năng lọc và nguồn dữ liệu phụ trợ trước khi kết luận báo cáo đã **ẩn danh**. Dữ liệu giả danh, dữ liệu mã hóa và dữ liệu tổng hợp đều có thể còn thuộc phạm vi quản lý dữ liệu cá nhân.

## 7. Quyền của chủ thể dữ liệu và cách phản hồi

**Quyền của chủ thể dữ liệu (data subject rights)** là các quyền cá nhân có thể thực hiện đối với hoạt động xử lý dữ liệu về mình. Loại quyền, điều kiện thực hiện, ngoại lệ và thời hạn phản hồi phụ thuộc quy định áp dụng.

| Quyền thường gặp | Ý nghĩa thực tế | Ví dụ cần hỗ trợ |
|---|---|---|
| **Được biết / được thông tin** | Biết hoạt động xử lý, chủ thể xử lý và thông tin liên quan theo yêu cầu pháp luật. | Xem thông báo quyền riêng tư trước hoặc tại thời điểm thu thập. |
| **Truy cập (access)** | Yêu cầu biết hoặc nhận thông tin cá nhân đang được xử lý theo phạm vi được phép. | Học viên muốn xem dữ liệu tiến độ đang được lưu về tài khoản mình. |
| **Chỉnh sửa (rectification)** | Yêu cầu sửa thông tin sai hoặc cập nhật thông tin chưa chính xác. | Điều chỉnh email liên hệ hoặc thông tin hồ sơ bị sai. |
| **Xóa (erasure / deletion)** | Yêu cầu loại bỏ dữ liệu khi đủ điều kiện; có thể có ngoại lệ hoặc nghĩa vụ lưu giữ hợp pháp. | Đề nghị xóa tài khoản và dữ liệu không còn căn cứ phải giữ. |
| **Rút lại đồng ý** | Rút lựa chọn đã đưa ra đối với hoạt động dựa trên đồng ý. | Dừng nhận email tiếp thị từng chủ động đăng ký. |
| **Phản đối / hạn chế xử lý** | Phản đối một số hoạt động hoặc yêu cầu tạm hạn chế xử lý trong trường hợp luật cho phép. | Yêu cầu xem lại cách dùng dữ liệu để tạo hồ sơ phục vụ tiếp thị. |
| **Di chuyển dữ liệu (portability)** | Nhận hoặc chuyển dữ liệu theo phạm vi và định dạng được pháp luật quy định. | Xuất dữ liệu phù hợp để chuyển sang dịch vụ khác nếu điều kiện áp dụng được đáp ứng. |

**DSAR / DSR (Data Subject Access Request / Data Subject Request)** thường chỉ yêu cầu truy cập hoặc rộng hơn là yêu cầu thực hiện quyền của cá nhân. Khi tiếp nhận, cần có đầu mối rõ ràng, xác minh danh tính tương xứng để tránh tiết lộ sai người, xác định phạm vi dữ liệu, xem điều kiện/ngoại lệ, phối hợp các hệ thống và đối tác, phản hồi trong thời hạn áp dụng, lưu vết việc xử lý yêu cầu một cách phù hợp.

Không nên hứa “xóa mọi thứ ngay lập tức” nếu có bản ghi phải giữ theo nghĩa vụ hợp lệ, tranh chấp hoặc cơ chế sao lưu chưa tới chu kỳ xóa. Cần giải thích chính xác phạm vi xử lý và thời điểm dự kiến theo chính sách được áp dụng.

## 8. Kiểm soát, rủi ro và tài liệu quản trị

| Thuật ngữ | Dùng để làm gì? | Câu hỏi thực hành |
|---|---|---|
| **Kiểm kê dữ liệu (data inventory)** | Ghi nhận các nhóm dữ liệu, nơi lưu, ai dùng, mục đích, luồng đi và thời hạn. | Có bản sao email ở kho phân tích, công cụ hỗ trợ và nhà cung cấp nào? |
| **Sơ đồ luồng dữ liệu (data flow mapping)** | Mô tả dữ liệu đi từ nguồn qua các hệ thống và bên nhận nào. | Dữ liệu học tập từ ứng dụng sang API, kho dữ liệu và đối tác ra sao? |
| **Hồ sơ hoạt động xử lý (RoPA — Record of Processing Activities)** | Ghi nhận hoạt động xử lý và thông tin quản trị liên quan theo phạm vi yêu cầu. | Với tính năng gợi ý, ai phụ trách, xử lý dữ liệu nào, nhằm mục đích gì, lưu ở đâu? |
| **Đánh giá tác động quyền riêng tư (PIA)** | Nhận diện tác động của sáng kiến đối với cá nhân, xác định lựa chọn thiết kế và biện pháp giảm thiểu. | Tính năng mới có tạo hồ sơ hoặc suy luận nhạy cảm về học viên không? |
| **Đánh giá tác động bảo vệ dữ liệu (DPIA)** | Một dạng đánh giá có cấu trúc, có thể là nghĩa vụ pháp lý đối với hoạt động có rủi ro cao theo luật áp dụng. | Nếu dùng nhận diện khuôn mặt để giám sát thi, có cần DPIA và điều kiện bổ sung không? |
| **Rủi ro quyền riêng tư (privacy risk)** | Khả năng và mức độ tác hại đối với cá nhân từ cách xử lý dữ liệu. | Hồ sơ hóa sai có thể khiến học viên bị phân loại thiếu công bằng? |
| **Sự cố bảo mật (security incident)** | Sự kiện đe dọa hoặc làm ảnh hưởng đến an toàn hệ thống hay thông tin. | Tài khoản quản trị bị chiếm quyền hoặc cấu hình truy cập sai. |
| **Vi phạm dữ liệu cá nhân (personal data breach)** | Sự cố an toàn liên quan đến việc phá hủy, mất, thay đổi, tiết lộ hoặc truy cập trái phép dữ liệu cá nhân theo định nghĩa áp dụng. | Kho lưu trữ công khai nhầm khiến hồ sơ học viên bị lộ. |
| **Thỏa thuận xử lý dữ liệu (DPA — Data Processing Agreement)** | Quy định phạm vi chỉ dẫn, trách nhiệm, biện pháp bảo vệ và hỗ trợ giữa các bên xử lý. | Hợp đồng với nhà cung cấp công cụ email cần giới hạn dữ liệu và mục đích nào? |
| **Biện pháp kỹ thuật và tổ chức (TOMs)** | Các biện pháp như phân quyền, mã hóa, kiểm toán, đào tạo, kiểm soát nhà cung cấp, quy trình xóa. | Ai được truy cập dữ liệu, truy cập có được ghi nhận và rà soát không? |

**Rủi ro quyền riêng tư không chỉ là bị hack.** Một sản phẩm tự động công khai điểm số học viên cho cả lớp có thể gây tác hại dù máy chủ không bị xâm nhập. Tương tự, dùng lịch sử học để suy ra đặc điểm cá nhân và gửi cho bên quảng cáo có thể là vấn đề về mục đích, minh bạch và quyền của chủ thể dữ liệu, kể cả khi đường truyền đã mã hóa.

Khi xảy ra sự cố liên quan đến dữ liệu cá nhân, cần đánh giá phạm vi dữ liệu, số lượng và nhóm người có thể bị ảnh hưởng, khả năng gây thiệt hại, biện pháp khắc phục, nghĩa vụ thông báo và thời hạn theo luật áp dụng. Không nên đồng nhất mọi sự cố kỹ thuật với một vi phạm dữ liệu đã được xác nhận, cũng không nên bỏ qua sự cố quyền riêng tư chỉ vì không phát hiện tấn công bên ngoài.

## 9. Tình huống áp dụng: gợi ý khóa học trên nền tảng học tập

**Yêu cầu sản phẩm:** “Hiển thị khóa học tiếp theo phù hợp với tiến độ học gần đây”. Nhóm phát triển đề xuất thu toàn bộ thông tin hồ sơ, ngày sinh, vị trí chính xác, lịch sử duyệt web, điểm số, tiến độ và địa chỉ email.

Bắt đầu bằng cách chuyển yêu cầu thành các quyết định có thể kiểm chứng:

| Vấn đề cần quyết định | Cách áp dụng thuật ngữ |
|---|---|
| **Mục đích** | Gợi ý khóa học dựa trên tiến độ và khóa học đã hoàn tất; mô tả riêng nếu dùng thông tin cho tiếp thị. |
| **Dữ liệu tối thiểu** | Thử nghiệm với mã học viên, danh sách khóa đã học và trạng thái hoàn thành; chưa có lý do rõ ràng để thu vị trí chính xác hay lịch sử duyệt web bên ngoài. |
| **Căn cứ và minh bạch** | Xác định căn cứ xử lý phù hợp; giải thích dữ liệu nào được dùng để tạo gợi ý và có lựa chọn gì nếu luật hoặc sản phẩm yêu cầu. |
| **Kiểm soát truy cập** | Hệ thống gợi ý chỉ nhận trường cần thiết, tách mã định danh và hạn chế truy cập vào thông tin liên hệ. |
| **Chia sẻ và nhà cung cấp** | Kiểm kê dịch vụ dùng để huấn luyện hoặc vận hành bộ gợi ý; xác định vai trò, chỉ dẫn, luồng dữ liệu, hợp đồng và vị trí xử lý. |
| **Lưu giữ / xóa** | Thiết lập thời hạn cho dữ liệu sự kiện và hồ sơ gợi ý; quy định cách phản hồi yêu cầu xóa/hạn chế xử lý hợp lệ và xử lý các bản sao. |
| **Rủi ro và đánh giá tác động** | Xem rủi ro suy luận sai, phân loại bất lợi, tái nhận diện, sử dụng lệch mục đích. Nâng mức đánh giá nếu mở rộng sang theo dõi nhạy cảm hoặc quyết định có ảnh hưởng lớn. |

Một luồng dữ liệu tối giản có thể được hình dung như sau:

~~~mermaid
flowchart TD
    A["Ứng dụng học: mã học viên, khóa đã học, tiến độ"] --> B["Dịch vụ gợi ý: xử lý đúng mục đích"]
    B --> C["Ứng dụng: danh sách khóa đề xuất"]
    A --> D["Danh mục dữ liệu và quy tắc lưu giữ"]
    B --> E["Kiểm soát truy cập, ghi nhận và rà soát"]
    D --> F["Hết thời hạn / yêu cầu hợp lệ: xóa hoặc xử lý phù hợp"]
~~~

Nếu sau đó bổ sung **theo dõi khuôn mặt khi làm bài**, đây là một quyết định mới chứ không chỉ thêm một trường dữ liệu. Nhóm cần xác định tính cần thiết, lựa chọn ít xâm phạm hơn, mức độ nhạy cảm, căn cứ xử lý, thông báo, biện pháp bảo vệ và việc thực hiện PIA/DPIA khi phù hợp hoặc bắt buộc. “Dữ liệu hữu ích cho mô hình” không tự động có nghĩa là “dữ liệu được phép và cần thiết phải thu”.

## 10. Những nhầm lẫn cần tránh

1. **“Không có tên người thì không phải dữ liệu cá nhân.”** Sai: mã tài khoản, vị trí, địa chỉ IP và dấu hiệu hành vi có thể xác định gián tiếp một người.
2. **“Dữ liệu công khai muốn dùng sao cũng được.”** Sai: vẫn phải xem mục đích, căn cứ, quyền và quy định áp dụng.
3. **“Mã hóa hoặc băm là đã ẩn danh.”** Sai: dữ liệu vẫn có thể giải mã, liên kết, đoán lại hoặc đối chiếu.
4. **“Có checkbox đồng ý là xử lý gì cũng được.”** Sai: đồng ý cần đủ điều kiện, đúng mục đích, phạm vi và không thay thế các nghĩa vụ khác.
5. **“Đăng chính sách quyền riêng tư tức là đã có sự đồng ý.”** Sai: thông báo và hành vi chấp thuận là hai khái niệm khác nhau.
6. **“Thu trước để sau này có thể cần.”** Trái với tư duy giảm thiểu và giới hạn mục đích; phải xác định nhu cầu hợp lệ trước khi thu.
7. **“Chỉ cần xóa tài khoản trên giao diện.”** Chưa đủ: phải xem dữ liệu ở hệ thống nghiệp vụ, kho phân tích, nhà cung cấp, cache và bản sao lưu.
8. **“Thuê đối tác xử lý là hết trách nhiệm.”** Sai: vai trò và trách nhiệm cần xác định theo thực tế xử lý cùng quy định, thỏa thuận áp dụng.
9. **“Chỉ sự cố bị tấn công mới gây rủi ro quyền riêng tư.”** Sai: thu thập quá mức, công khai sai người hoặc sử dụng khác mục đích cũng có thể gây tác hại.

## 11. Bộ câu hỏi khi bắt đầu một tính năng có dữ liệu cá nhân

Trước khi thêm trường dữ liệu, sự kiện theo dõi, báo cáo hay tích hợp đối tác, hãy trả lời lần lượt:

1. **Ai** là chủ thể dữ liệu và ai quyết định mục đích, phương thức xử lý?
2. **Tại sao** cần xử lý; mục đích có cụ thể, phù hợp và có căn cứ xử lý không?
3. **Dữ liệu nào** thực sự cần thiết; có thể giảm số trường, độ chính xác hoặc thời gian lưu không?
4. **Người liên quan biết gì** về hoạt động này; thông báo và cơ chế lựa chọn có rõ ràng không?
5. **Dữ liệu đi đâu**; ai truy cập, ai nhận, có đối tác hoặc luồng xuyên biên giới nào?
6. **Giữ đến khi nào**; cách sửa, xóa, ẩn danh, xử lý bản sao và đáp ứng yêu cầu hợp lệ là gì?
7. **Có thể gây hại gì** nếu dữ liệu bị lộ, suy luận sai, tái nhận diện hoặc dùng lệch mục đích; có cần PIA/DPIA không?

Nếu chưa trả lời được một câu hỏi, hãy ghi nhận đó là điểm cần làm rõ trong thiết kế. Đây là cách biến “bảo vệ quyền riêng tư” từ khẩu hiệu thành quyết định cụ thể cho toàn bộ vòng đời dữ liệu.

**Ghi nhớ:** Dữ liệu cá nhân được xác định theo **khả năng liên kết với con người**, quyền riêng tư được bảo vệ bằng **mục đích, giới hạn và trách nhiệm rõ ràng**, còn biện pháp bảo mật giúp thực thi những quyết định đó. Privacy by Design và Privacy by Default bắt đầu từ lúc lựa chọn có thu thập dữ liệu hay không, chứ không đợi đến cuối quy trình mới bổ sung nút “xóa”.
