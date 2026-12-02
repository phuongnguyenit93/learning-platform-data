# Collection notice

## 1. Collection notice là gì?

**Collection notice** là thông báo cung cấp thông tin cho cá nhân hoặc bên cung cấp dữ liệu **khi dữ liệu được thu thập hoặc tại thời điểm phù hợp theo quy định áp dụng**. Thông báo giải thích **ai thu thập, thu thập loại thông tin nào, để làm gì, dữ liệu có thể được chuyển cho ai, giữ bao lâu và người liên quan có thể thực hiện những lựa chọn hoặc quyền gì**. Trong một giao diện số, collection notice thường xuất hiện ngay cạnh biểu mẫu, bước tải tệp, tính năng cấp quyền thiết bị hoặc liên kết đến thông báo đầy đủ; nó không chỉ là một tài liệu pháp lý đặt sâu trong footer.

Ví dụ, một ứng dụng giao hàng yêu cầu **số điện thoại và địa chỉ nhận** tại màn hình xác nhận đơn. Một thông báo ngay cạnh các trường này cho biết thông tin được dùng để liên hệ, giao đơn đang đặt và xử lý vấn đề giao nhận theo chính sách. Nếu cùng ứng dụng muốn dùng số điện thoại để gửi quảng cáo, đây là **mục đích khác**, không thể chỉ im lặng gộp vào mục đích giao hàng.

Bài **“Collection notice”** thuộc chương **Data minimization thu thập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trên toàn bộ vòng đời. Collection notice là **điểm giao giữa minh bạch với người cung cấp dữ liệu và thiết kế thu thập vừa đủ**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **collection notice**, chính sách quyền riêng tư đầy đủ, **consent**, nhãn phân loại và điều kiện/căn cứ xử lý.
2. Nối từng trường được thu thập với mục đích cụ thể, tính cần thiết, người nhận và thời gian lưu.
3. Thiết kế thông báo **ngắn, đúng thời điểm, nhiều lớp** nhưng không che giấu thông tin quan trọng.
4. Xử lý tình huống biểu mẫu web/mobile, thu thập gián tiếp, upload, API, SDK, chat hỗ trợ và tính năng AI.
5. Quản lý phiên bản notice, thay đổi mục đích, lựa chọn của cá nhân, khả năng chứng minh nội dung đã được công bố và phản hồi yêu cầu.
6. Kiểm chứng notice và **data minimization thực tế** từ frontend tới backend, log, analytics, bản sao, test, retention và xóa.

## 2. Collection notice không thay thế cho những quyết định nào?

Một sai lầm phổ biến là đặt dòng “Bằng việc tiếp tục, bạn đồng ý với mọi hoạt động xử lý” rồi coi như đã hoàn tất yêu cầu bảo vệ dữ liệu. Cần tách các khái niệm:

| Khái niệm | Mục đích | Không được tự suy ra |
| --- | --- | --- |
| **Collection notice** | Minh bạch thông tin về thu thập và xử lý ở thời điểm phù hợp | Việc hiển thị notice tự tạo quyền thu thập mọi dữ liệu |
| **Privacy notice/policy đầy đủ** | Trình bày tổng thể thực hành xử lý và các thông tin cần thiết | Chỉ có liên kết trong footer là đủ ở mọi ngữ cảnh |
| **Consent** | Một cơ chế thể hiện sự đồng ý khi được dùng làm căn cứ/điều kiện theo quy định áp dụng | Người thấy notice mặc nhiên đã đồng ý hợp lệ |
| **Căn cứ/điều kiện xử lý** | Xác định hoạt động được phép dựa trên các yêu cầu áp dụng | Mọi hoạt động đều có cùng căn cứ hoặc luôn cần consent |
| **Purpose record** | Ghi lý do cụ thể và kết quả nghiệp vụ cần đạt | Một purpose tên chung như improve_service là đủ cho mọi trường |
| **Data classification label** | Quy định mức bảo vệ theo tác động, như INTERNAL hoặc CONFIDENTIAL | Nhãn thấp nghĩa là không cần thông báo hoặc giới hạn mục đích |
| **Access authorization** | Quyết định người/hệ thống nào xem, sửa, xuất dữ liệu ở request cụ thể | Nhân viên được xem một trường thì được chia sẻ trường đó tùy ý |

**Hiển thị một collection notice không tự hợp pháp hóa hoạt động thu thập**. Cần xác minh mục đích, tính cần thiết, điều kiện xử lý, giới hạn chia sẻ và nghĩa vụ liên quan. Ngược lại, có điều kiện xử lý phù hợp cũng không loại bỏ việc phải cung cấp thông tin minh bạch khi quy định yêu cầu.

### 2.1. Collection notice và data minimization bổ trợ nhau

Thông báo rõ ràng buộc người thiết kế trả lời: “**Vì sao ứng dụng cần trường ngày sinh?**” Nếu không thể nêu mục đích chính đáng, cụ thể và đủ cần thiết, **giải pháp tốt có thể là bỏ trường**, không phải viết một đoạn notice dài để biện hộ. Thông báo là kết quả của quyết định thu thập có căn cứ; nó không phải công cụ để hợp thức hóa thu thập dư thừa.

Ở chiều ngược lại, nếu hệ thống đã giảm trường từ 20 xuống 6 nhưng notice vẫn ghi “chúng tôi thu thập mọi thông tin có thể có”, thông tin cung cấp cho người dùng **không còn khớp với sản phẩm**. Inventory, form, API schema và notice cần được cập nhật đồng bộ.

## 3. Thông tin cần xem xét khi xây collection notice

Chi tiết bắt buộc phụ thuộc vào **loại dữ liệu, cách thu thập, vai trò tổ chức, đối tượng, mục đích và quy định áp dụng**. Ví dụ, GDPR phân biệt việc cung cấp thông tin khi dữ liệu được lấy trực tiếp từ cá nhân và từ nguồn khác (Điều 13 và 14), với điều kiện và ngoại lệ cụ thể. Các khung pháp luật khác, bao gồm quy định có hiệu lực tại Việt Nam, cần được bộ phận có thẩm quyền kiểm tra theo **thời điểm triển khai và phạm vi hoạt động**; không sao chép máy móc một danh sách của một khu vực cho mọi nơi.

Một bộ câu hỏi thiết kế đầy đủ thường gồm:

| Câu hỏi | Nội dung nên xác định | Liên hệ tới tối thiểu hóa |
| --- | --- | --- |
| **Ai thu thập?** | Tổ chức chịu trách nhiệm, vai trò xử lý và đầu mối liên hệ phù hợp | Không gửi thông tin sang đơn vị không rõ danh tính |
| **Dữ liệu nào?** | Danh mục trường, nguồn, tệp, quyền thiết bị, dữ liệu suy luận/dẫn xuất nếu liên quan | Loại trường không cần cho mục đích |
| **Để làm gì?** | Mục đích cụ thể, rõ ràng, phân biệt chức năng chính và mục đích tùy chọn | Không gộp marketing vào vận hành nếu không có căn cứ riêng |
| **Vì sao được xử lý?** | Căn cứ/điều kiện theo quy định áp dụng, khi thuộc nội dung cần cung cấp | Không dùng notice thay cho rà soát pháp lý |
| **Trường nào bắt buộc?** | Phân biệt bắt buộc/tùy chọn và hệ quả khi không cung cấp | Không đánh dấu required chỉ vì thuận tiện |
| **Ai nhận?** | Nhóm người nhận, đối tác, bên xử lý, bên nhận liên quan | Giới hạn đối tác và trường được chuyển |
| **Lưu ở đâu/chuyển đi đâu?** | Địa điểm/vùng xử lý, trường hợp chuyển dữ liệu nếu yêu cầu thông báo | Không chuyển dữ liệu tới vùng hoặc nhà cung cấp chưa được xem xét |
| **Giữ bao lâu?** | Thời hạn hoặc tiêu chí xác định, ngoại lệ và bản sao liên quan | Không giữ vô thời hạn vì muốn phân tích sau này |
| **Có lựa chọn/quyền nào?** | Cách thực hiện quyền, lựa chọn riêng hoặc từ chối mục đích tùy chọn khi áp dụng | Hỗ trợ chức năng không thiết yếu tách biệt |
| **Có hậu quả gì khi từ chối?** | Chức năng nào không thể cung cấp; điều gì vẫn hoạt động | Không tuyên bố tất cả trường đều cần để dùng toàn bộ dịch vụ |
| **Cách hỏi thêm?** | Kênh liên hệ, yêu cầu, khiếu nại hoặc cơ chế hỗ trợ phù hợp | Cung cấp đầu mối hữu ích, không yêu cầu nhập dữ liệu nhạy cảm dư |

Không phải mọi notice ngắn đều cần hiển thị cả bảng này trên một màn hình; có thể dùng **thông báo theo lớp**. Tuy nhiên các thông tin quan trọng không được bị che khuất bằng đường dẫn mơ hồ, câu chữ gây hiểu nhầm hoặc thiết kế khiến người dùng khó lựa chọn.

### 3.1. Thông tin có thể nhạy cảm ngay trong lời thông báo

Một dòng “Chúng tôi dùng dữ liệu điều trị của bạn…” hiển thị trên màn hình khóa hoặc push notification có thể **làm lộ bối cảnh sức khỏe**. Khi thiết kế notice, cần cân nhắc ngữ cảnh hiển thị, người có thể nhìn thấy thông báo và loại metadata có thể phát sinh trong analytics/log.

## 4. Phân biệt thông báo tại điểm thu thập và notice đầy đủ

**Just-in-time notice** là thông tin ngắn xuất hiện đúng lúc người dùng chuẩn bị cung cấp dữ liệu hoặc bật một tính năng. **Layered notice** chia thông tin thành lớp ngắn dễ hiểu và lớp chi tiết đầy đủ. Cách trình bày này giúp minh bạch hơn, nhưng chỉ hiệu quả khi nội dung lớp ngắn **trung thực và đủ nêu sự thật quan trọng**.

Ví dụ một form giao nhận:

> **Số điện thoại giao hàng** — Chúng tôi dùng số này để liên hệ về đơn hiện tại và cung cấp cho đơn vị vận chuyển được phân công khi cần giao hàng. Thông tin không được dùng cho quảng cáo chỉ vì bạn đặt đơn. [Xem thông tin xử lý dữ liệu và thời hạn lưu].

Đoạn trên chỉ là **văn bản UI mẫu cho một nghiệp vụ giả định**, không khẳng định chính sách của tổ chức bất kỳ. Liên kết thông tin đầy đủ phải mô tả chính xác các bên nhận, retention, quyền và điều kiện áp dụng của hệ thống triển khai.

### 4.1. Mô hình ba lớp

| Lớp | Hiển thị ở đâu | Thông tin |
| --- | --- | --- |
| **Lớp 1 – Inline** | Ngay cạnh trường/form hoặc nút cấp quyền | Loại dữ liệu, mục đích trực tiếp và tình huống chia sẻ bất ngờ |
| **Lớp 2 – Chi tiết theo chức năng** | Tooltip, modal dễ mở, trang riêng có liên kết rõ | Trường, người nhận, yêu cầu bắt buộc/tùy chọn, thời hạn, lựa chọn |
| **Lớp 3 – Tài liệu đầy đủ** | Privacy notice có phiên bản và đầu mối liên hệ | Thông tin toàn diện theo quy định áp dụng, xử lý quyền và các trường hợp khác |

Nội dung ở các lớp **không được mâu thuẫn**. Không nên để lớp 1 nói “chỉ dùng để giao hàng”, trong khi lớp 3 cho phép chuyển số điện thoại cho mọi đối tác quảng cáo.

### 4.2. Khi nào cần hiển thị lại?

Không nhất thiết mở popup ở mỗi lần người dùng bấm nút. Nhưng nên xem xét thông báo lại hoặc bổ sung khi **mục đích thay đổi, dữ liệu mới nhạy cảm hơn, đối tác/bên nhận thay đổi đáng kể, chuyển từ chế độ thủ công sang AI hoặc một quyền thiết bị mới được yêu cầu**. Loại thông báo, thời điểm, có cần lựa chọn mới hay không và cách xử lý dữ liệu đã thu phải được đánh giá theo quy định áp dụng.

## 5. Mapping từ mục đích tới trường được thu thập

Một collection notice đáng tin bắt đầu từ **data inventory và bảng chứng minh sự cần thiết**. Không nên viết thông báo trước rồi giữ nguyên mọi trường cũ vì “form hiện đang có”.

Giả sử luồng checkout của cửa hàng trực tuyến:

| Trường/nguồn | Mục đích cụ thể | Cần thiết trong ví dụ? | Hướng thiết kế | Notice cần phản ánh |
| --- | --- | --- | --- | --- |
| **Địa chỉ giao hàng** | Giao hàng vật lý | Có, nếu khách chọn giao tận nơi | Chỉ thu thông tin đủ để giao | Cho biết sẽ chuyển trường cần thiết cho đối tác giao được phân công |
| **Số liên hệ** | Liên lạc khi giao có vấn đề | Có thể cần tùy phương thức giao | Chỉ hỏi một cách liên hệ phù hợp, không thu nhiều số nếu không cần | Phân biệt liên hệ giao hàng và quảng cáo |
| **Email xác nhận** | Gửi biên nhận/thông báo | Tùy phương án và nghĩa vụ liên quan | Không bắt tạo tài khoản nếu không cần cho giao dịch | Giải thích email phục vụ xác nhận và hỗ trợ |
| **Ngày sinh** | Không liên quan giao hàng thông thường | Không, trừ trường hợp có điều kiện cụ thể | Bỏ trường khỏi form thường | Không giải thích bằng câu “cải thiện trải nghiệm” chung chung |
| **Giới tính** | Không cần cho xử lý đơn thông thường | Không | Không hỏi | Không thu chỉ để tạo hồ sơ marketing |
| **Vị trí GPS chính xác** | Gợi ý điểm giao trên bản đồ | Tùy chọn trong nhiều thiết kế | Cho nhập địa chỉ thủ công; quyền vị trí chỉ khi người dùng yêu cầu | Thông báo đúng lúc xin quyền, phạm vi vị trí và lựa chọn thay thế |
| **Ghi chú giao hàng tự do** | Chỉ dẫn tới nơi nhận | Tùy chọn | Gợi ý không nhập thông tin nhạy cảm, giới hạn độ dài | Nêu mục đích và bên nhận ghi chú nếu được chuyển |
| **Lịch sử mua hàng** | Phân tích hành vi/cá nhân hóa | Không cần để giao đơn đang đặt | Không đưa sang payload giao nhận | Nếu xử lý cho mục đích khác, đánh giá và thông báo riêng khi cần |

**Không biến cột “cần thiết?” thành ý kiến của lập trình viên duy nhất**. Business owner xác định kết quả cần đạt; data owner và steward xác nhận loại dữ liệu; privacy/legal đánh giá điều kiện áp dụng; engineering chứng minh frontend/backend không thu thêm ngoài phạm vi.

### 5.1. Bài kiểm tra necessity cho một trường

Đối với mỗi trường, hỏi theo thứ tự:

1. **Đầu ra nghiệp vụ nào cần giá trị này?** Nếu không có đầu ra cụ thể, loại bỏ.
2. **Có thể dùng ít chi tiết hơn?** Ví dụ tuổi trên ngưỡng thay vì ngày sinh đầy đủ, khi cơ chế này đáp ứng yêu cầu.
3. **Có thể chỉ thu tại bước phát sinh nhu cầu?** Ví dụ chỉ hỏi địa chỉ khi chọn phương thức giao tận nhà.
4. **Có thể xử lý tại nguồn và trả kết quả?** Tránh phát tán dữ liệu thô qua hệ thống trung gian.
5. **Có thể dùng tính năng mà không cung cấp trường này?** Nếu có, đánh dấu tùy chọn và thiết kế đường đi thực tế.
6. **Ai cần nhận, trong bao lâu và với quyền nào?** Nếu chưa trả lời, không coi thiết kế là hoàn tất.

Một trường có thể là **bắt buộc đối với một lựa chọn dịch vụ** nhưng không bắt buộc cho mọi tính năng. Ví dụ địa chỉ giao hàng là thiết yếu với giao tận nhà, không phải luôn cần với nhận tại cửa hàng.

## 6. Collection notice ở những điểm thu thập khác nhau

| Kênh | Thời điểm/điểm tiếp xúc | Sai sót phổ biến | Giải pháp |
| --- | --- | --- | --- |
| **Biểu mẫu web** | Trước khi gửi form, ngay cạnh trường có mục đích khó dự đoán | Checkbox chung và liên kết khó thấy | Inline notice, phân biệt required/optional, liên kết đầy đủ |
| **Ứng dụng mobile** | Trước khi yêu cầu quyền camera, ảnh, vị trí, microphone | Xin tất cả quyền ở lần mở app đầu tiên | Chỉ xin khi dùng chức năng, giải thích mục đích và đường thay thế |
| **Chat hỗ trợ** | Trước khi người dùng nhập tin/tải tệp | Người dùng dán secret, giấy tờ hoặc nội dung người thứ ba | Thông báo phạm vi, gợi ý tránh nhập dư, giảm thông tin tự do |
| **Upload tài liệu** | Trước khi chọn và gửi file | Metadata EXIF, revision, attachment nhúng bị bỏ qua | Thông báo loại file/mục đích, kiểm tra metadata và bản phát sinh |
| **API của đối tác** | Khi thiết lập tích hợp và tại hợp đồng/luồng nhận | Cho rằng caller đã nhận notice hợp lệ thay mọi bên liên quan | Trách nhiệm minh bạch được xác định; trường/purpose kiểm tra từ policy |
| **Thu thập từ nguồn khác** | Thời điểm phù hợp theo quy định áp dụng | Chỉ người cung cấp dữ liệu được biết, cá nhân liên quan không được thông báo | Xác định nguồn, vai trò và nghĩa vụ thông báo riêng |
| **SDK/analytics/telemetry** | Khi kích hoạt hành vi thu thập thiết bị/sử dụng | SDK thu ID, sự kiện hay dữ liệu định vị không có trong inventory | Kiểm kê sự kiện, cấu hình tắt trường dư, thông báo/lựa chọn phù hợp |
| **Biểu mẫu giấy/tại quầy** | Trước hoặc trong quá trình người cung cấp điền | Chỉ có thông báo trên website không truy cập được | Cung cấp thông báo dễ đọc/tài liệu phù hợp, cùng version quản trị |
| **Hội thoại thoại/ghi âm** | Trước khi bắt đầu ghi theo yêu cầu áp dụng | Tự động ghi cả nội dung trước khi thông báo | Thiết kế thông báo và lựa chọn trước luồng ghi, retention phù hợp |
| **Công cụ AI** | Trước khi đưa prompt, tệp hoặc dữ liệu hội thoại sang công cụ | Người dùng không biết có nhà cung cấp hoặc bản dẫn xuất mới | Mô tả mục đích, bên nhận, dữ liệu gửi, retention và lựa chọn theo ngữ cảnh |

### 6.1. Dữ liệu thu thập gián tiếp

Khi một doanh nghiệp nhận thông tin cá nhân từ đối tác, nguồn công khai hoặc hệ thống thuộc nhóm công ty, câu hỏi đầu tiên không phải “đặt popup ở đâu?” mà là **ai chịu trách nhiệm thông báo, thông tin bắt buộc, thời điểm, trường hợp miễn trừ và căn cứ/điều kiện áp dụng**. Những điều này cần được xác minh theo khung pháp luật và quan hệ giữa các bên. Một dòng “đối tác sẽ tự thông báo” trong hợp đồng **không tự chứng minh** nghĩa vụ thực tế đã được thực hiện.

### 6.2. Dữ liệu về người thứ ba

Người mua có thể nhập số điện thoại của người nhận quà; nhân viên có thể tải lên danh sách liên hệ; khách hàng có thể đưa thông tin của người khác trong ticket. Trong mỗi trường hợp, tổ chức cần xem xét **nguồn, quyền của người nhập, mục đích, tính cần thiết và cách minh bạch với cá nhân liên quan** theo quy định áp dụng. Không giả định người nhập là chủ thể của mọi dữ liệu trong biểu mẫu.

## 7. Thiết kế thông báo dễ hiểu nhưng không thao túng lựa chọn

Collection notice nên viết bằng **ngôn ngữ cụ thể, gắn với hành động sắp xảy ra**, tránh cụm quá rộng như “để cải thiện chất lượng dịch vụ” khi thực tế là dùng nội dung hỗ trợ cho một mục đích AI hoặc marketing khác.

| Cách viết mơ hồ | Cách viết rõ hơn trong một use case giả định |
| --- | --- |
| “Chúng tôi sử dụng thông tin để phục vụ bạn tốt hơn.” | “Chúng tôi dùng địa chỉ để giao đơn này và xử lý vấn đề liên quan tới việc giao.” |
| “Dữ liệu có thể chia sẻ cho bên thứ ba.” | “Đơn vị vận chuyển được phân công có thể nhận tên, địa chỉ và số liên hệ cần để giao đơn.” |
| “Chúng tôi lưu dữ liệu theo nhu cầu kinh doanh.” | “Dữ liệu được lưu theo lịch giữ áp dụng cho giao dịch; xem thời hạn/tiêu chí cụ thể tại mục ...” |
| “Điền đầy đủ để tiếp tục.” | “Các trường có dấu * cần cho giao tận nhà; ghi chú và vị trí GPS là tùy chọn.” |
| “Bạn đồng ý nhận mọi tin tức khi đặt đơn.” | “Nhận thông tin giới thiệu sản phẩm” là lựa chọn riêng nếu hoạt động này dựa vào sự đồng ý. |
| “Bạn có thể yêu cầu hỗ trợ.” | “Để gửi yêu cầu về dữ liệu, sử dụng kênh liên hệ và biểu mẫu được công bố tại ...” |

Các câu ở cột phải là **mẫu biên tập**, không bảo đảm đã chứa mọi nội dung bắt buộc tại một khu vực pháp lý hoặc đúng vận hành của một sản phẩm thật. Phải điều chỉnh theo dữ liệu và chính sách thực tế.

### 7.1. Tránh dark patterns

Một số kiểu thiết kế dễ gây hiểu nhầm hoặc làm suy yếu lựa chọn:

- Gộp chức năng thiết yếu với một mục đích tùy chọn trong cùng nút **Đồng ý tất cả**.
- Đặt tùy chọn thu thập thêm dưới dạng mặc định có lợi cho bên thu, trong khi luật hoặc chính sách yêu cầu hành động chủ động rõ ràng.
- Làm nút từ chối rất khó thấy hoặc buộc người dùng bấm qua nhiều bước để không chia sẻ.
- Ghi “bắt buộc” với dữ liệu thực tế không cần cho tính năng.
- Đòi thông tin nhạy cảm để người dùng thực hiện quyền liên quan dữ liệu, trong khi có phương án xác minh ít dữ liệu hơn.
- Thay mục đích thực tế mà không cập nhật lời thông báo hoặc lựa chọn theo yêu cầu áp dụng.

**Không phải mọi form đều phải có ô checkbox consent**. Khi một hoạt động được xử lý trên một cơ sở khác phù hợp với quy định áp dụng, có thể cần minh bạch nhưng không phải biến việc xem notice thành bằng chứng đồng ý. Nếu cần consent, cơ chế thể hiện và ghi nhận phải đáp ứng yêu cầu tương ứng.

## 8. Ví dụ hai bản collection notice cho luồng checkout

### 8.1. Lớp hiển thị ngay tại form

> **Thông tin giao hàng.** Tên, địa chỉ và cách liên lạc bạn cung cấp được dùng để xử lý đơn, sắp xếp giao hàng và giải quyết vấn đề liên quan. Thông tin cần thiết có thể được chuyển cho đơn vị giao nhận được phân công. Ghi chú giao hàng là tùy chọn; không nhập mật khẩu hoặc thông tin sức khỏe không liên quan. Xem thông tin chi tiết về bên nhận, thời hạn lưu và quyền của bạn tại đường dẫn chính sách được cung cấp.

### 8.2. Lớp giải thích bổ sung theo chức năng

| Nội dung | Ví dụ nội dung hiển thị |
| --- | --- |
| **Đơn vị xử lý** | Tên tổ chức chịu trách nhiệm và đầu mối liên hệ đã được xác minh |
| **Mục đích** | Xử lý đơn, giao hàng và hỗ trợ giao nhận |
| **Dữ liệu** | Tên nhận, địa chỉ, phương thức liên hệ, mã đơn, ghi chú tự chọn |
| **Bên nhận** | Dịch vụ giao được phân công và đơn vị xử lý hỗ trợ cần thiết trong phạm vi hợp lệ |
| **Bắt buộc/tùy chọn** | Địa chỉ khi giao tận nhà; ghi chú tùy chọn; vị trí chính xác chỉ khi người dùng chọn |
| **Lưu giữ** | Liên kết tới thời hạn/tiêu chí lưu hồ sơ theo chính sách được phê duyệt |
| **Quyền/lựa chọn** | Cách gửi yêu cầu, quyền và lựa chọn phù hợp theo quy định áp dụng |
| **Mục đích khác** | Marketing hoặc phân tích bổ sung được mô tả và xử lý riêng khi có |

Đây là **bản phác thảo nội dung, chưa phải thông báo có thể công bố nguyên xi**: tổ chức triển khai cần điền tên thật, danh mục bên nhận thực tế, thời hạn/tiêu chí giữ, căn cứ/điều kiện xử lý và các thông tin bắt buộc đã được privacy/legal xác nhận.

## 9. Quy trình từ data inventory tới form và notice

Collection notice không nên được duy trì độc lập trong một file thiết kế UI. Cần liên kết với **purpose register, data catalog, schema, pipeline và retention policy**.

~~~mermaid
flowchart TD
    A[Business owner xác định kết quả và chức năng] --> B[Inventory: dữ liệu, loại, nguồn và nhãn]
    B --> C[Đánh giá necessity theo từng trường]
    C --> D{Trường có thực sự cần?}
    D -->|Không| E[Loại trường/không thu]
    D -->|Có, phù hợp điều kiện| F[Định nghĩa purpose, phạm vi, bên nhận, retention]
    D -->|Chưa rõ điều kiện| G[Giữ ngoài luồng hoặc chuyển review]
    F --> H[Privacy/Legal rà soát nghĩa vụ minh bạch]
    H --> I[Soạn collection notice theo lớp và ngôn ngữ]
    I --> J[UI/SDK/API triển khai trường và điểm hiển thị]
    J --> K[Backend kiểm tra allowlist, role, purpose và nhãn]
    K --> L[Thu thập tối thiểu, lưu/truyền theo policy]
    L --> M[Audit notice version, quyền và retention tối thiểu]
    M --> N[Kiểm thử, đối chiếu telemetry và rà soát thay đổi]
    N -->|Thêm trường, bên nhận hoặc mục đích| B
~~~

Sơ đồ thể hiện quy trình mục tiêu. Bước review nghĩa vụ không được rút gọn thành việc một product owner chọn checkbox “đã tuân thủ”; quyết định cần thuộc đúng vai trò và có bằng chứng. Trong môi trường thực, các trường hợp không cần một điều kiện cụ thể vẫn phải được xử lý theo những yêu cầu còn lại.

### 9.1. Data inventory tối thiểu phục vụ notice

| Thuộc tính | Vì sao cần |
| --- | --- |
| asset_id, field_id, source | Biết thông báo liên quan trường hoặc collection nào |
| data_owner, business_owner, technical_owner | Xác định trách nhiệm về mục đích, nội dung và triển khai |
| classification, category_tags | Biết nội dung nhạy cảm nào phải được bảo vệ đặc biệt |
| purpose_id và necessity_reason | Giải thích vì sao cần từng trường |
| required_or_optional và refusal_consequence | Phân biệt yêu cầu thực tế và lựa chọn |
| processing_review_ref | Chứng cứ đánh giá điều kiện xử lý phù hợp |
| recipient_refs, destination_refs | Phản ánh kênh chia sẻ và bên nhận thật |
| retention_rule_ref, deletion_workflow_ref | Thông tin lưu/xóa có căn cứ |
| notice_id, notice_version, locale | Đảm bảo người dùng thấy phiên bản có hiệu lực |
| collection_channel, trigger | Biết thông báo hiển thị ở đâu và khi nào |
| review_triggers, evidence_refs | Quản lý thay đổi và chứng minh thực thi |

**Không đưa dữ liệu cá nhân thật vào catalog chỉ để chứng minh một notice.** Dùng tên trường, ID có kiểm soát, chính sách và bằng chứng; nội dung gốc chỉ được truy cập tại nguồn đúng quyền.

## 10. Mẫu cấu hình notice-as-policy

Mẫu YAML sau là **schema minh họa** cho luồng checkout, không phải chuẩn công nghiệp hay tệp cấu hình của một framework cụ thể:

~~~yaml
collection_id: checkout.delivery-contact
notice_id: collection-notice-delivery-v3
locale: vi-VN
owner: commerce-data-owner
technical_owner: checkout-platform-team
collection_channel: authenticated-checkout-form
notice_trigger: before_delivery_details_submission
notice_content_ref: reviewed-checkout-notice-content-v3
full_privacy_information_ref: reviewed-privacy-information-v5
purposes:
  - purpose_id: fulfill_delivery
    necessity_review_ref: approved-delivery-necessity
    processing_conditions_review_ref: approved-delivery-processing-review
    fields:
      - name: recipient_name
        requirement: required_for_home_delivery
      - name: delivery_address
        requirement: required_for_home_delivery
      - name: contact_method
        requirement: needed_for_delivery_coordination
      - name: delivery_note
        requirement: optional
    permitted_recipients:
      - assigned-delivery-service
    field_scope: minimal_delivery_fields
    record_scope: current_order_only
    retention_rule_ref: approved-order-delivery-retention
    deletion_workflow_ref: approved-delivery-data-erasure
  - purpose_id: optional_product_updates
    separate_choice_required_by_policy: true
    status: disabled_until_separate_review
collection_controls:
  - server_side_field_allowlist
  - validate_context_specific_required_fields
  - do_not_collect_device_location_by_default
  - suppress_sensitive_payload_in_logs
  - prevent_unapproved_secondary_use
  - synthetic_data_for_test
evidence:
  - ui-notice-render-test
  - backend-extra-field-rejection-test
  - partner-payload-contract-test
  - retention-and-deletion-flow-test
reassessment_triggers:
  - new_field
  - new_purpose
  - changed_recipient
  - new_sdk_or_analytics_event
  - changed_retention
  - new_collection_channel
~~~

**Lưu ý:** các giá trị có tiền tố reviewed-/approved- chỉ là **mã tham chiếu mô phỏng**. Trong hệ thống thật, chúng phải trỏ tới quyết định đã được xác minh, có phiên bản và phạm vi áp dụng. Dòng `separate_choice_required_by_policy: true` minh họa chính sách riêng của use case, không khẳng định mọi hoạt động marketing trong mọi khu vực đều được xử lý theo cùng một cơ sở.

### 10.1. Giữ notice và collection schema khớp nhau

Nếu frontend chỉ hiện ba trường nhưng backend API vẫn chấp nhận `birth_date`, `gps_coordinates` hoặc object tùy ý, một client hoặc SDK khác có thể thu thêm dữ liệu mà người dùng không được thông báo tương ứng. **Frontend không thể là lớp duy nhất thực thi minimization**. Cần enforce ở server, hợp đồng API và mọi đường nhập dữ liệu.

## 11. Pseudocode kiểm tra thu thập ở backend

Ví dụ dùng pseudocode Python. Quyết định `processing_review_is_valid` phải lấy từ **registry tin cậy đã được phê duyệt**, không phải một cờ do client gửi.

~~~python
ALLOWED_DELIVERY_FIELDS = {
    "recipient_name",
    "delivery_address",
    "contact_method",
    "delivery_note",
}

def validate_collection(request, context, policy_registry):
    policy = policy_registry.active_for(
        collection_id="checkout.delivery-contact",
        locale=context.locale,
        channel=context.channel,
    )
    if policy is None:
        return False, "collection_policy_unavailable"
    if not policy.processing_review_is_valid:
        return False, "processing_conditions_not_verified"
    if not policy.notice_published_for(context.channel, context.locale):
        return False, "notice_not_available"

    provided = set(request.payload.keys())
    if not provided.issubset(ALLOWED_DELIVERY_FIELDS):
        return False, "unexpected_fields"

    required = policy.required_fields_for(context.delivery_method)
    if not required.issubset(provided):
        return False, "missing_required_fields"

    if not context.user_authorized_for_current_order():
        return False, "order_scope_denied"

    return True, "collection_permitted_for_defined_purpose"

def collect_delivery_details(request, context, policy_registry):
    allowed, reason = validate_collection(request, context, policy_registry)
    if not allowed:
        context.audit_minimal_event("collection_denied", reason)
        raise PermissionError("Collection is not permitted")

    sanitized = {
        key: value
        for key, value in request.payload.items()
        if key in ALLOWED_DELIVERY_FIELDS
    }
    context.save_only_for_current_order(sanitized)
    context.audit_minimal_event("delivery_details_collected", "success")
    return {"status": "accepted", "order_ref": context.safe_order_ref}
~~~

Mã này chỉ minh họa **giới hạn schema và policy**. Trong triển khai thật còn cần xác minh nguồn, loại dữ liệu, độ dài, xử lý HTML/tệp độc hại, đa tenant, chống cập nhật trái phép, race condition và điều kiện tính hợp lệ của từng trường. Không được để `context.locale` hoặc `delivery_method` do client tự khai làm thay đổi quyền mà không kiểm tra ngữ cảnh tin cậy.

Quan trọng hơn, kiểm tra `notice_published_for` **không đồng nghĩa** mọi người đã nhìn thấy hoặc đã đồng ý hợp lệ. Cần thiết kế bằng chứng hiển thị/consent riêng khi thực sự cần và không gộp chúng vào một boolean.

## 12. Bằng chứng hiển thị notice, consent và phiên bản

Khi tổ chức cần chứng minh đã cung cấp thông tin, một mô hình quản trị có thể lưu:

| Dữ liệu bằng chứng | Mục đích | Cách giới hạn |
| --- | --- | --- |
| notice_id + version | Biết nội dung áp dụng tại thời điểm thu | Không lưu lại toàn bộ trang UI cho mỗi người |
| locale + channel | Biết bản ngôn ngữ và kênh được hiển thị | Tránh thu vị trí chính xác khi không cần |
| collection_id + purpose_id | Liên kết notice với nghiệp vụ và trường | Dùng mã kiểm soát thay text chứa PII |
| displayed_at hoặc presented_event_ref | Ghi nhận sự kiện giao diện/trình tự theo thiết kế | Không tự xem là bằng chứng consent |
| consent_event_ref nếu có và khi cần | Chứng minh hành động riêng theo cơ chế phù hợp | Chỉ lưu thông tin cần theo nghĩa vụ và policy |
| policy_version + approved_content_ref | Truy vết quyết định và nội dung được duyệt | Quản lý phiên bản, không cho sửa ngược không ghi dấu |
| retention_rule_ref | Xác định thời hạn của bản ghi bằng chứng | Không giữ vô thời hạn |

**Không ghi thông tin nhạy cảm hoặc toàn bộ nội dung form vào log “người dùng đã xem notice”.** Khi phải lưu consent, cần phân biệt: notice đã được cung cấp; người dùng bấm “Tôi đã đọc”; người dùng đưa ra **sự đồng ý có hiệu lực theo điều kiện áp dụng**. Các sự kiện này không phải một.

### 12.1. Versioning và lịch sử nội dung

Mỗi phiên bản notice nên có **ngôn ngữ, nội dung, phạm vi collection/purpose, thời điểm hiệu lực, người phê duyệt, thay đổi chính và đường truy cập bản cũ có kiểm soát**. Khi copy được cập nhật, xác định chỉ sửa ngữ pháp hay đã đổi mục đích, bên nhận, thời hạn; trường hợp sau có thể kích hoạt đánh giá nghĩa vụ thông báo hoặc lựa chọn mới.

### 12.2. Lỗi mạng và hiển thị không thành công

Nếu một form cần thông tin minh bạch trước khi thu mà nội dung notice không tải được, hệ thống phải có **phương án an toàn được phê duyệt**, ví dụ giữ một bản notice có phiên bản hợp lệ đã được lưu trong ứng dụng hoặc chặn gửi và nêu lỗi. Không tự bỏ qua notice rồi vẫn thu các trường mới. Với luồng offline, cần xác định cách phân phối bản nội dung phù hợp và đồng bộ phiên bản khi kết nối trở lại.

## 13. Consent và các lựa chọn không thiết yếu

Collection notice thường đi cùng màn hình lựa chọn, nhưng **không phải mọi mục đích đều dùng consent**. Nếu tổ chức sử dụng consent cho một hoạt động, phải thiết kế theo điều kiện pháp lý áp dụng, chẳng hạn cơ chế lựa chọn rõ ràng và quản lý việc rút lại khi phù hợp.

Một thiết kế tách mục đích có thể gồm:

| Mục đích | Tương tác | Điểm phân biệt |
| --- | --- | --- |
| **Giao hàng theo đơn đang đặt** | Người dùng nhập những trường cần cho giao tận nhà | Thu thập phục vụ chức năng đã giải thích; cơ sở xử lý do bộ phận có thẩm quyền xác minh |
| **Nhận nội dung quảng bá nếu dựa vào consent** | Lựa chọn riêng không gộp trong nút đặt đơn | Không biến lựa chọn tùy chọn thành điều kiện bắt buộc nếu không hợp lệ |
| **Bật quyền vị trí chính xác để gợi ý địa chỉ** | Hỏi ngay khi kích hoạt tính năng, có đường nhập tay khi phù hợp | Quyền thiết bị không tự là căn cứ xử lý cho mọi mục đích |
| **Dùng hội thoại hỗ trợ cho cải thiện mô hình** | Đánh giá mục đích, điều kiện, bên nhận và lựa chọn riêng khi cần | Không suy ra quyền sử dụng thứ cấp chỉ từ việc gửi ticket |

Một thao tác **rút consent** (nếu consent là cơ sở đang dùng) có thể yêu cầu ngừng xử lý cho mục đích tương ứng theo quy định áp dụng; nó **không tự xác định việc phải xóa mọi dữ liệu** nếu tồn tại nghĩa vụ giữ hợp lệ riêng. Cần tách preference/consent ledger với retention và deletion workflow.

### 13.1. Giao diện bắt buộc/tùy chọn phải phản ánh backend

Đừng đánh dấu `delivery_note` là optional trên UI nhưng server từ chối mọi request thiếu trường ấy. Kiểm thử cả frontend, API mobile, SDK và batch import để bảo đảm người dùng thật sự có lựa chọn như notice mô tả.

## 14. Những dữ liệu dễ bị thu thập ngoài notice

Trong nhiều hệ thống, **form không phải kênh thu thập duy nhất**. Một số thông tin tự động đi theo request, hệ thống SDK hoặc quy trình debug:

| Nguồn phát sinh | Dữ liệu có thể thu ngoài dự kiến | Hành động giảm thu thập |
| --- | --- | --- |
| **HTTP access log** | Query string, IP, user agent, token đặt nhầm trong URL | Chỉ log mục tiêu vận hành, không log token/body; hạn quyền và TTL |
| **Error tracking/APM** | Form payload, header, screenshot, stack context | Redact tại nguồn, cấu hình không ghi trường nhạy cảm |
| **Session replay/heatmap** | Nội dung người dùng nhập, thao tác trên form | Tắt ghi trường nhạy cảm, xét có thật sự cần công cụ |
| **Mobile SDK** | Device ID, permission, tọa độ, sự kiện sử dụng | Rà soát từng event/permission, tắt mặc định trường không cần |
| **Autocomplete và cache** | Địa chỉ nhập trước đó, giá trị form, object tạm | Giảm dữ liệu, TTL, clear theo trạng thái, không cache công khai |
| **Search/index** | Trích nội dung tự do vào snippet hoặc embedding | Chỉ index theo purpose, áp ACL và deletion propagation |
| **Support chat/upload** | Secret, ảnh giấy tờ, EXIF hoặc dữ liệu người thứ ba | Hướng dẫn tránh nhập dư; kiểm tra nội dung và giới hạn quyền |
| **Backup/replica** | Bản lưu thêm của dữ liệu thô | Quản lý số bản cần cho phục hồi, quyền restore, lịch hết hạn |
| **Analytics/BI/AI** | Suy luận hành vi, dữ liệu dẫn xuất hoặc thống kê nhóm nhỏ | Tổng hợp phù hợp, giới hạn purpose và bên nhận |
| **Staging/test** | Bản sao production kèm thông tin thật | Dữ liệu giả làm mặc định, ngoại lệ có thời hạn và phê duyệt |

Notice phải **phản ánh đúng những hoạt động xử lý thực tế cần công bố**; đồng thời chính hệ thống phải **ngừng những đường thu thập dư thừa**. Không giải quyết lỗ hổng log chứa token chỉ bằng cách thêm dòng “chúng tôi có thể thu dữ liệu kỹ thuật”.

## 15. Liên kết collection notice với nhãn và quyền truy cập

Notice hỗ trợ transparency; **label và policy enforcement** thực hiện kiểm soát sau thu thập.

| Tài sản | Tag/nhãn ví dụ | Nơi nên thực thi |
| --- | --- | --- |
| Thông tin liên hệ giao hàng | personal_contact + CONFIDENTIAL | API, database, DTO đối tác, export |
| Ghi chú tự do từ người mua | free_text + nhãn cần rà soát theo nội dung | UI, moderation/review, kho nội dung, log |
| Tệp giấy tờ hỗ trợ | identity_document_possible + RESTRICTED tạm theo policy | Upload, object storage, thumbnail/OCR, quyền tải |
| Sự kiện ẩn danh hóa/tổng hợp cho BI | derived_data + nhãn được đánh giá riêng | Job tổng hợp, query, dashboard, quyền export |
| Log sự kiện biểu mẫu | operational_event + nhãn theo khả năng liên kết | Logging middleware, APM, audit storage |

Một dữ liệu có thể không thuộc nhóm “special category” của một khung pháp luật nhưng vẫn cần bảo vệ cao, chẳng hạn secret. Ngược lại, một label INTERNAL không tự loại bỏ nghĩa vụ minh bạch và kiểm soát với dữ liệu cá nhân.

### 15.1. Sharing policy sau khi thu

Việc notice nói “đơn vị vận chuyển có thể nhận thông tin để giao đơn” **không có nghĩa mọi đối tác đều được xem toàn bộ lịch sử khách hàng**. Sharing policy phải ràng buộc danh tính bên nhận, đúng mục đích, tenant, record scope, field scope, kênh, hạn và nghĩa vụ xóa. Thực thi tại server trước khi chuyển dữ liệu, không chỉ ẩn trường ở frontend.

## 16. Vòng đời: từ thu thập đến retention và xóa

Một collection notice đáng tin phải liên kết được với **lifecycle**. Không nên chỉ viết “lưu trong thời gian cần thiết” nếu đội kỹ thuật không có retention rule và cơ chế thực thi.

~~~mermaid
flowchart TD
    INPUT[Người dùng cung cấp dữ liệu đã được thông tin phù hợp] --> VALIDATE[Backend kiểm tra purpose và field allowlist]
    VALIDATE --> SOURCE[(Kho nguồn: nhãn và quyền)]
    SOURCE --> USE[Chức năng đúng mục đích]
    USE --> RECIPIENT[Bên nhận đúng scope nếu được phép]
    SOURCE --> LOG[(Audit tối thiểu, không payload)]
    SOURCE --> BACKUP[(Backup và lịch hết hạn)]
    SOURCE --> DERIVED[(Cache/index/báo cáo đã kiểm soát)]
    SOURCE --> CHECK{Hết purpose/retention hoặc yêu cầu hợp lệ?}
    CHECK -->|Chưa| USE
    CHECK -->|Có| DELETE[Xóa/khử nhận dạng hoặc xử lý ngoại lệ giữ]
    RECIPIENT --> DELETE
    DERIVED --> DELETE
    BACKUP --> RESTORE[Kiểm soát khôi phục và yêu cầu xóa còn hiệu lực]
    RESTORE --> DELETE
    DELETE --> EVIDENCE[Kiểm chứng, ghi bằng chứng tối thiểu]
~~~

### 16.1. Retention đúng mục đích

Các trường khác nhau trong cùng form có thể có **thời hạn giữ khác nhau**: thông tin cần cho giao hàng, hồ sơ giao dịch, file chứng minh xử lý khiếu nại, sự kiện audit, bản tạm trong queue và dữ liệu cho mục đích quảng bá. Thời hạn cụ thể phải dựa vào mục đích, nghĩa vụ áp dụng và nhu cầu vận hành đã được phê duyệt.

**Notice không tự định ra lịch giữ**. Nếu đội dữ liệu thay retention, cần cập nhật chính sách, quy trình xóa và nội dung minh bạch khi phù hợp; không thể chỉ thay câu chữ mà để backup giữ vô hạn.

### 16.2. Xóa không chỉ ở bảng chính

Khi hết mục đích và không còn nghĩa vụ giữ hoặc có yêu cầu xóa hợp lệ, kiểm tra database, object store, index, OCR/embedding, cache, queue/DLQ, log, file export, bản nhận của đối tác và backup theo chính sách. Với backup bất biến, có thể cần giới hạn quyền cho tới khi hết hạn và **áp dụng lại việc xóa sau restore**; không khẳng định đã xóa mọi nơi khi bằng chứng chưa hỗ trợ.

### 16.3. Không dùng notice như lý do giữ dữ liệu vô thời hạn

Một hệ thống có thể cần lưu **bằng chứng về notice/consent** theo mục đích và nghĩa vụ áp dụng, nhưng không nên giữ toàn bộ payload của giao dịch chỉ để chứng minh đã hiện notice. Bằng chứng và dữ liệu nghiệp vụ là hai loại tài sản với nhãn, quyền và retention có thể khác nhau.

## 17. Governance và thay đổi collection notice

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác định mục đích, kết quả cần, tác động nếu từ chối trường và lựa chọn ít dữ liệu |
| **Data owner** | Phê duyệt phạm vi dữ liệu và người nhận trong quyền hạn, quản lý nhãn và chia sẻ |
| **Data steward** | Duy trì inventory, field-purpose mapping, lineage, notice references và kiểm tra chất lượng |
| **Privacy/Legal/Compliance** | Xác minh nghĩa vụ minh bạch, căn cứ/điều kiện xử lý và quyền theo quy định áp dụng |
| **UX/Content designer** | Viết lời thông báo dễ hiểu, rõ các lựa chọn, nhiều ngôn ngữ và accessibility |
| **Engineering** | Enforce schema, purpose, quyền, notice version, logging minimization, retention và xóa |
| **Security** | Đánh giá nhãn, bảo vệ dữ liệu, SDK, log, kênh truyền, sự cố và bên nhận |
| **Bên nhận/đối tác** | Tuân thủ phạm vi, thời hạn, điều kiện chia sẻ tiếp và kết thúc xử lý |

### 17.1. Khi nào phải cập nhật notice hoặc rà soát?

- Thêm trường mới, thay bắt buộc/tùy chọn, tăng mức chi tiết hoặc chuyển sang thu vị trí/ảnh/âm thanh.
- Dùng một trường cho **mục đích mới** hoặc mở rộng phân tích/AI.
- Thêm người nhận, chuyển nhà cung cấp, chuyển vùng lưu, thêm SDK hoặc chia sẻ tiếp.
- Thay đổi retention, chính sách xóa, nguồn dữ liệu, collection channel hoặc nhóm cá nhân liên quan.
- Thay đổi đáng kể cách suy luận dữ liệu dẫn xuất hoặc quyết định tự động.
- Phát hiện telemetry/log/SDK thu dữ liệu không xuất hiện trong inventory và notice.
- Thay nghĩa vụ pháp lý áp dụng hoặc có sự cố liên quan minh bạch, quyền hay sử dụng sai mục đích.

Không chỉ cập nhật một trang chính sách: kiểm tra **form, mobile, API schema, event tracking, notices theo ngôn ngữ, consent/preference flow, hệ thống đối tác và thời hạn giữ**. Nếu không triển khai đồng bộ, notice có thể nói một điều còn hệ thống làm điều khác.

### 17.2. Hành động sau khi phát hiện đã thu dư

Khi phát hiện trường không cần thiết bị thu trong production: **ngừng đường thu dư**, giới hạn quyền truy cập, xác định phạm vi bản ghi/bản sao, đánh giá nghĩa vụ và rủi ro cùng bộ phận có thẩm quyền, xử lý dữ liệu tồn tại (xóa/khử nhận dạng/ngoại lệ giữ khi phù hợp) và sửa notice/contract nếu cần. Không chỉ thêm câu “chúng tôi có thể thu dữ liệu này” rồi cho phép tiếp tục.

## 18. Kiểm thử collection notice và minimization end-to-end

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Mở form mới trên web/mobile | Notice đúng locale, version và mục đích xuất hiện đúng thời điểm |
| Không tải được notice cần thiết | Có fallback an toàn đã duyệt hoặc chặn thu, không im lặng tiếp tục |
| Người dùng chọn nhận tại cửa hàng | Không yêu cầu địa chỉ giao tận nhà không cần thiết |
| Người dùng không bật GPS | Có đường nhập địa chỉ thủ công nếu chức năng cho phép; không thu tọa độ ngầm |
| Bỏ trường tùy chọn | Frontend và backend vẫn xử lý hợp lệ |
| Gửi thêm birth_date trong JSON API | Server từ chối hoặc bỏ theo policy an toàn với audit tối thiểu; không lưu âm thầm |
| Thêm SDK ghi device ID | Phát hiện khi so sánh inventory và network event, đánh giá notice/purpose |
| User chỉ dùng chức năng giao hàng | Không tự thêm vào mục đích quảng cáo khi không có điều kiện phù hợp |
| Thay người nhận là đối tác mới | Sharing và nghĩa vụ thông báo được rà soát trước khi bật luồng |
| Form upload file có EXIF hoặc secret | Có biện pháp kiểm tra/giảm phơi lộ, không log nội dung nhạy cảm |
| API lỗi validation | Log không chứa toàn bộ payload hoặc token |
| Lần đầu gửi với locale khác | Nội dung phù hợp/ngôn ngữ sẵn có theo phạm vi phục vụ, không hiển thị bản lỗi |
| Notice version đã hết hiệu lực | Không ghi nhận như bản mới, lịch sử phiên bản vẫn có kiểm soát |
| Chuyển form sang mobile SDK | Kiểm tra bản hiển thị và dữ liệu thực nhận tương đương policy |
| Consent tùy chọn bị rút lại (nếu áp dụng) | Xử lý purpose tương ứng, không đồng nhất với xóa mọi hồ sơ |
| Yêu cầu xóa hợp lệ | Nguồn, index, đối tác và bản sao được xử lý theo nghĩa vụ/lịch được duyệt |
| Restore backup trước khi xóa | Áp lại yêu cầu xóa/thu hồi và quyền trước khi mở truy cập |
| Staging/test | Dùng dữ liệu giả; không thu dữ liệu cá nhân thật không cần cho kiểm thử |

### 18.1. Chỉ số chất lượng

| Chỉ số | Cách đo gợi ý | Cảnh báo |
| --- | --- | --- |
| **Field-purpose coverage** | Trường đã gắn purpose và necessity review / trường thực được thu | Mẫu số phải có SDK, log và dữ liệu dẫn xuất liên quan |
| **Notice coverage** | Luồng cần notice có bản nội dung được duyệt và điểm hiển thị / tổng luồng tương ứng | Có bản nội dung chưa chứng minh người dùng thấy đúng lúc |
| **Unexpected-field rate** | Request mang trường không nằm allowlist / request được kiểm | Không nên log giá trị của trường bất ngờ |
| **Optional-field overcollection** | Trường optional được thu mặc định khi không dùng tính năng | Theo dõi cấu hình app và SDK |
| **Purpose drift incidents** | Luồng thực tế sử dụng dữ liệu cho mục đích không được xác minh | Cần kết hợp kiểm tra code, data map và consumer |
| **Notice/schema mismatch** | Field hoặc bên nhận thay nhưng notice chưa cập nhật | Đo theo thay đổi và phiên bản |
| **Deletion coverage** | Các điểm bản sao đã có bằng chứng xử lý / tổng điểm phải xử lý | Backup có thể theo lịch riêng, phải báo đúng |
| **Notice localization/accessibility QA** | Các kênh/ngôn ngữ được kiểm định / phạm vi phải hỗ trợ | Một notice chỉ hiện trên desktop có thể bỏ sót mobile |

Không đánh giá thành công chỉ từ tỷ lệ người dùng bấm **“Tôi đồng ý”**. Một thao tác đồng ý nhanh không chứng minh notice dễ hiểu hoặc dữ liệu được thu thập tối thiểu. Cần đo **mức khớp giữa lời thông báo và đường dữ liệu thực tế**.

## 19. Bài tập tình huống: checkout, hỗ trợ và SDK phân tích

**Bối cảnh.** Một nền tảng thương mại điện tử có form checkout với tên, số điện thoại, email, địa chỉ, ngày sinh, giới tính và ghi chú. Hệ thống bắt buộc điền tất cả, dù khách chọn **nhận tại cửa hàng**. Footer có privacy policy dài nhưng không có thông báo tại các trường. Một SDK analytics thu thiết bị, vị trí gần đúng và nội dung một số sự kiện form; log lỗi ghi nguyên request body. Đội marketing muốn dùng email đã thu để gửi khuyến mại. Support chat cho phép đính kèm ảnh giấy tờ; staging được tạo từ bản sao dữ liệu production. Đơn vị vận chuyển muốn nhận toàn bộ payload checkout.

### 19.1. Câu hỏi thực hành

1. Trường nào có thể bỏ hoặc chỉ hỏi theo lựa chọn giao hàng? Cách chứng minh necessity là gì?
2. Viết một bản **just-in-time notice ngắn** cho số điện thoại và địa chỉ giao hàng, phân biệt với mục đích quảng bá.
3. Những hoạt động xử lý nào chưa được phản ánh trên notice/inventory hiện tại?
4. Có thể mặc nhiên dùng email cho marketing vì người dùng đã checkout không? Cần kiểm tra những gì?
5. Sharing policy cho đơn vị vận chuyển nên giới hạn trường, bản ghi, người nhận, thời gian thế nào?
6. Thiết kế thay đổi cho SDK, log, support upload, staging, retention và xóa dữ liệu.
7. Đề xuất **ít nhất tám negative tests** và bằng chứng cần có trước khi triển khai thay đổi.

### 19.2. Đáp án định hướng

**Tối thiểu hóa:** khi nhận hàng tại cửa hàng, địa chỉ giao tận nhà thường không cần; ngày sinh và giới tính không nên mặc định bắt buộc cho checkout thông thường nếu không có mục đích cụ thể được chứng minh. Email hoặc số liên hệ có thể cần trong những cách xác nhận/giao dịch nhất định, nhưng phải xác định phương án thay thế và yêu cầu thực tế. Ghi chú là tùy chọn và có thể chứa thông tin không dự kiến.

**Notice:** đặt cạnh trường liên hệ/giao hàng, giải thích thông tin dùng để xác nhận và giao đơn tương ứng, dữ liệu cần có thể được chuyển cho đơn vị giao được phân công; nêu liên kết tới thời hạn lưu, người nhận và quyền/lựa chọn phù hợp. Không gộp quảng cáo vào lời giải thích giao hàng.

**Luồng bị bỏ sót:** SDK analytics, event form, IP/device identifiers, log chứa payload, dữ liệu ảnh giấy tờ, EXIF, support attachment, staging copy và webhook vận chuyển đều cần inventory và đánh giá necessity/notice/retention liên quan.

**Marketing:** checkout không tự là một lựa chọn cho mọi mục đích quảng bá. Bộ phận có thẩm quyền cần xem căn cứ/điều kiện, cách minh bạch, lựa chọn và quyền phù hợp, nội dung sẽ gửi và danh sách bên nhận. Không bật luồng cho tới khi đủ điều kiện.

**Bên vận chuyển:** chỉ nhận đơn được phân công và trường cần cho giao nhận, có thể dùng DTO tối thiểu hoặc tham chiếu tra cứu. Không chuyển ngày sinh, giới tính, lịch sử mua hàng hoặc toàn bộ ghi chú nếu không cần; phân quyền theo identity, tenant, scope và thời hạn.

**Bảo vệ vòng đời:** giảm/tắt event SDK không cần, tránh log payload/token, kiểm soát upload ảnh và metadata, dùng synthetic data cho staging, retention theo purpose và điều kiện giữ, xử lý xóa trên cache/index/export/đối tác/backup khi phù hợp.

**Test phủ định:** request thêm birth_date, trường optional bị bắt buộc sai; GPS vẫn bị gửi khi chưa bật chức năng; payload nhạy cảm xuất hiện trong error log; SDK thu biến thể chưa có notice; người dùng nhận tại cửa hàng vẫn buộc nhập địa chỉ; đối tác đọc đơn không được phân công; marketing nhận email khi chưa có điều kiện xử lý; nội dung support bị chuyển sang analytics; khôi phục backup làm sống lại dữ liệu đã xóa. Bằng chứng gồm bảng field-purpose mapping, policy version, UI capture/test, API contract, SDK event inventory, log scan, recipient contract và kết quả thử retention/xóa.

## 20. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| “Có privacy policy ở footer là đủ trong mọi trường hợp” | Không chắc thông tin đúng thời điểm, dễ hiểu và phù hợp kênh | Xem nghĩa vụ áp dụng, dùng notice theo ngữ cảnh |
| “Người dùng đã thấy notice tức là đã consent” | Thông báo và hành động đồng ý là hai khái niệm | Tách evidence của notice, consent và các căn cứ khác |
| “Mô tả càng rộng càng có quyền thu nhiều” | Mục đích mơ hồ không chứng minh necessity | Chỉ ra chức năng và trường thật sự cần |
| “Required trên giao diện nghĩa là nghiệp vụ bắt buộc” | UI có thể được thiết kế theo sự tiện lợi | Kiểm tra đầu ra và điều kiện của từng lựa chọn |
| “Không có input trên form thì không có thu thập” | SDK/log/cookie/telemetry vẫn có thể thu dữ liệu | Kiểm kê mọi entry point và event |
| “Mã hóa dữ liệu rồi thì không cần notice” | Mã hóa giảm nguy cơ đọc trái phép, không thay minh bạch | Tách security và processing transparency |
| “Thông báo đối tác nhận toàn bộ dữ liệu là đủ” | Chia sẻ vẫn phải cần thiết, đúng mục đích và quyền | Field/record scope và hợp đồng/bằng chứng |
| “Dán checkbox marketing vào nút đặt đơn là xong” | Có thể trộn mục đích và làm suy yếu lựa chọn | Đánh giá điều kiện, tách lựa chọn khi cần |
| “Dữ liệu đã qua tóm tắt AI là không còn cá nhân” | Kết quả dẫn xuất có thể suy luận/tái nhận dạng | Đánh giá nội dung đầu ra và nguồn liên kết |
| “Retention ghi trong notice nên hệ thống tự tuân thủ” | Không có cấu hình và kiểm thử thực thi | Liên kết policy, job xóa, backup và evidence |
| “Đã xóa ở database nên không còn dữ liệu” | Log, queue, index, SaaS và backup có bản sao | Data map và quy trình xóa/khôi phục |
| “Có evidence mọi lần mở trang là tốt nhất” | Có thể tạo thêm telemetry không cần thiết | Chỉ lưu bằng chứng tối thiểu theo nghĩa vụ |

## 21. Checklist triển khai Collection notice

- [ ] Có danh mục **collection point**, owner, dữ liệu, nguồn và kênh.
- [ ] Từng trường có **purpose ID, necessity reason, nhãn/category và điều kiện xử lý đã được rà soát**.
- [ ] Bắt buộc/tùy chọn phản ánh chính xác lựa chọn nghiệp vụ và backend.
- [ ] Trường không cần được **loại bỏ trước khi thu**, thay vì chỉ thêm lời giải thích.
- [ ] Notice đúng mục đích, người nhận, điều kiện, retention và quyền/lựa chọn theo phạm vi áp dụng.
- [ ] Có lớp thông tin ngay tại điểm cần thiết và đường tới nội dung đầy đủ, không mâu thuẫn.
- [ ] Người dùng hiểu hậu quả khi không cung cấp trường cần thiết.
- [ ] Notice và consent được quản trị riêng, không gộp “đã thấy” thành “đã đồng ý”.
- [ ] Có bản theo ngôn ngữ/kênh được hỗ trợ, version, thời điểm hiệu lực và người duyệt.
- [ ] Có cách xử lý khi notice không tải được hoặc một luồng hoạt động offline.
- [ ] API, SDK, telemetry, log, form, chat, upload và nguồn gián tiếp đều nằm trong inventory.
- [ ] Backend có allowlist và chặn trường không được duyệt, không chỉ dựa vào frontend.
- [ ] Hệ thống không thu GPS, ảnh, âm thanh hoặc các trường tùy chọn khi không dùng tính năng.
- [ ] Bên nhận/đối tác chỉ nhận trường và bản ghi cần thiết, theo purpose và quyền xác minh.
- [ ] Log, tracing, analytics, AI và search không giữ thêm payload nhạy cảm không cần.
- [ ] Staging/test ưu tiên dữ liệu giả, không tạo bản copy production mặc định.
- [ ] Retention và deletion policy có hiệu lực trên nguồn, cache, index, export, đối tác và backup.
- [ ] Bằng chứng thông báo/consent được giới hạn dữ liệu, phân quyền và thời gian giữ.
- [ ] Đã kiểm thử trường bắt buộc/tùy chọn, các kênh, nội dung cũ, SDK và negative cases.
- [ ] Có trigger rà soát khi thêm trường, đổi mục đích, người nhận, thời hạn hoặc nhà cung cấp.

**Ghi nhớ:** Collection notice là **cách minh bạch về việc thu thập ở đúng thời điểm**, không phải chiếc giấy phép thu mọi dữ liệu hoặc một checkbox chung. Một thông báo tốt xuất phát từ việc xác định **mục đích và trường thực sự cần**, nói rõ người nhận, lựa chọn, thời hạn và quyền phù hợp, rồi được bảo đảm bằng hành vi thật của form, API, SDK và các hệ thống downstream. Khi collection notice gắn với data inventory, classification, minimization, sharing policy, log protection, retention và xóa dữ liệu, tổ chức có thể vừa cung cấp thông tin dễ hiểu vừa hạn chế dữ liệu tồn tại không cần thiết trong toàn bộ vòng đời.
