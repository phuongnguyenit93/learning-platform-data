# Công khai thay đổi quan trọng

> **Chương:** Minh bạch và giải thích  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Nhận diện thay đổi quan trọng trong việc xử lý dữ liệu cá nhân, giải thích rõ điều gì thay đổi và tác động đến người liên quan, công bố hoặc thông báo đúng đối tượng và đúng thời điểm, đồng thời chứng minh hệ thống thực thi theo thông tin đã công bố.

Một ứng dụng ban đầu thu địa chỉ giao hàng để giao đơn. Sáu tháng sau, nhóm sản phẩm muốn dùng địa chỉ đó để phân nhóm quảng cáo theo khu vực. Nhóm nội dung sửa chính sách quyền riêng tư, thêm một câu ở cuối trang và đổi ngày “Cập nhật lần cuối”. Hệ thống quảng cáo bắt đầu hoạt động ngay hôm đó. Người dùng không được biết rõ mục đích mới, không biết dữ liệu nào được chia sẻ, không có cơ hội sử dụng quyền hoặc đưa ra lựa chọn cần thiết trước khi việc xử lý bắt đầu.

Đây không chỉ là lỗi viết chính sách. Đó là sự đứt gãy giữa **thay đổi thực tế**, **công khai thay đổi** và **cơ chế bảo vệ quyền của cá nhân**. Một thay đổi trong vòng đời dữ liệu có thể làm tăng số người nhận, mức chi tiết dữ liệu, mục đích sử dụng hoặc hệ quả đối với cá nhân. Nếu chỉ âm thầm thay văn bản, người liên quan không thể hiểu điều gì đang diễn ra và tổ chức cũng khó chứng minh mình đã hành động minh bạch.

**Công khai thay đổi quan trọng (communicating material changes)** là quá trình nhận diện những thay đổi có ý nghĩa đối với người liên quan, mô tả chúng chính xác, lựa chọn kênh và thời điểm thích hợp, cập nhật tài liệu và luồng xử lý, ghi nhận bằng chứng và hỗ trợ các quyền có liên quan.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, kỹ năng này kết nối trực tiếp với mục đích xử lý, tối thiểu hóa dữ liệu, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý:** Những thuật ngữ như “thay đổi quan trọng”, “thông báo trước”, “đồng ý lại” hoặc “thời hạn công bố” có thể không được định nghĩa giống nhau trong mọi hệ thống pháp luật. Bài học đưa ra khung quản trị và những nguyên tắc thường hữu ích, có thể liên hệ GDPR ở mức khái niệm; **không mặc định GDPR tự áp dụng tại Việt Nam**. Khi triển khai thật, phải xem luật áp dụng, loại dữ liệu, cơ sở xử lý, nhóm người liên quan, điều kiện cung cấp thông tin và các nghĩa vụ chuyên biệt trước khi xác định nội dung, hình thức hoặc thời điểm bắt buộc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thay đổi kỹ thuật/nội bộ**, **thay đổi về hoạt động xử lý dữ liệu** và **thay đổi quan trọng đối với quyền riêng tư**.
2. Phân tích thay đổi về mục đích, loại dữ liệu, độ chi tiết, bên nhận, khu vực xử lý, thời hạn lưu, tự động hóa và quyền của cá nhân để quyết định cần thông báo gì.
3. Phân biệt **cập nhật chính sách**, **công khai lịch sử thay đổi**, **thông báo chủ động**, **lấy sự đồng ý hoặc lựa chọn mới khi cần**, **thông báo sự cố** và **giải trình quyết định**.
4. Viết được thông điệp trả lời rõ: “Trước đây ra sao? Bây giờ khác gì? Vì sao? Dữ liệu và ai bị ảnh hưởng? Khi nào có hiệu lực? Cá nhân cần làm gì?”
5. Chọn kênh, đối tượng, thời điểm và ngôn ngữ thông báo theo tính chất thay đổi mà không làm phiền quá mức hoặc che giấu thông tin.
6. Thiết kế quy trình thay đổi có điểm kiểm soát trước triển khai, quản lý phiên bản, lưu bằng chứng và kiểm thử luồng dữ liệu thực tế.
7. Đánh giá hệ quả đối với lựa chọn, quyền của chủ thể dữ liệu, retention, chia sẻ, xóa và PIA/DPIA khi phát sinh mục đích hoặc rủi ro mới.

## 2. Minh bạch là một quá trình liên tục

### 2.1. Không phải chỉ công bố một chính sách rồi kết thúc

Thông báo quyền riêng tư ban đầu mô tả các hoạt động xử lý dự kiến tại thời điểm được cung cấp. Nhưng ứng dụng, nhà cung cấp, quy trình và pháp luật có thể thay đổi. Nếu tổ chức thay đổi dữ liệu được thu, nơi dữ liệu đi, cách dữ liệu được dùng hoặc thời gian giữ, người liên quan có thể cần được cung cấp **thông tin bổ sung hoặc được thông báo về sự thay đổi** theo nghĩa vụ áp dụng.

Một quy trình minh bạch trưởng thành cần:

- Duy trì **bản đồ mục đích và luồng dữ liệu thực tế**.
- Xem xét **tác động của thay đổi** trước khi bật tính năng hoặc tích hợp.
- Cung cấp thông tin rõ và đúng thời điểm cho **những nhóm người bị ảnh hưởng**.
- Bảo đảm cơ sở xử lý, lựa chọn và các quyền liên quan được xử lý đúng trước khi triển khai khi cần.
- Có cơ chế đối chiếu nội dung đã công bố với hành vi hệ thống sau phát hành.
- Giữ **bằng chứng có kiểm soát** về thông báo, phiên bản và kết quả kiểm tra.

### 2.2. Ba câu hỏi phải luôn phân biệt

1. **Điều gì thực sự đổi?** Ví dụ gửi thêm dữ liệu thiết bị cho nhà cung cấp phân tích.
2. **Người liên quan cần biết hoặc quyết định điều gì?** Ví dụ có thêm nhóm bên nhận, mục đích mới hoặc cơ chế lựa chọn theo luật áp dụng.
3. **Hệ thống cần thay đổi điều kiện xử lý nào?** Ví dụ ngăn SDK hoạt động trước khi hoàn thành thông báo và có căn cứ/lựa chọn phù hợp.

Nếu chỉ trả lời câu hai bằng việc sửa văn bản nhưng bỏ qua câu ba, tổ chức có thể công bố đúng câu chữ mà vẫn triển khai sai. Nếu chỉ sửa kỹ thuật mà bỏ qua câu hai, người liên quan có thể không hiểu dữ liệu mình đang được sử dụng như thế nào.

## 3. Thế nào là “thay đổi quan trọng”?

**Thay đổi quan trọng** trong quản trị quyền riêng tư là thay đổi mà **một người có liên quan hợp lý có thể quan tâm vì nó ảnh hưởng đến cách dữ liệu được thu, sử dụng, suy luận, chia sẻ, lưu hoặc đến các quyền và lựa chọn của họ**. Mức độ quan trọng phải được đánh giá theo bối cảnh, không phải chỉ theo số dòng sửa trong chính sách hoặc độ lớn của bản phát hành phần mềm.

### 3.1. Các chiều đánh giá

| Chiều thay đổi | Ví dụ | Vì sao đáng xem xét công bố |
| --- | --- | --- |
| **Mục đích** | Dùng lịch sử mua để quảng cáo hoặc huấn luyện mô hình | Người dùng có thể không kỳ vọng mục đích mới từ dữ liệu đã cung cấp |
| **Nguồn dữ liệu** | Bắt đầu nhận thông tin từ đối tác hoặc kết hợp nhiều nguồn | Có thêm dữ liệu mà cá nhân chưa trực tiếp cung cấp cho dịch vụ |
| **Loại dữ liệu** | Thu thêm ngày sinh, vị trí chính xác hoặc dữ liệu sức khỏe | Mức độ nhạy cảm và hệ quả tiềm năng thay đổi |
| **Độ chi tiết/tần suất** | Từ vị trí theo yêu cầu sang vị trí liên tục | Mức theo dõi và khả năng suy luận tăng |
| **Bên nhận** | Bắt đầu gửi định danh cho đối tác quảng cáo | Phạm vi tiếp cận và xử lý độc lập có thể thay đổi |
| **Chia sẻ tiếp** | Nhà cung cấp thêm subprocessor hoặc mục đích dùng dữ liệu riêng | Dữ liệu có thể đến thêm bên hoặc ngữ cảnh xử lý mới |
| **Địa điểm xử lý** | Thêm vùng lưu trữ hoặc truy cập từ khu vực khác | Có thể phát sinh điều kiện chuyển và quyền liên quan |
| **Lưu giữ** | Kéo dài thời hạn lưu hành vi từ ngắn hạn sang dài hạn | Thời gian rủi ro, khả năng liên kết và xóa bị ảnh hưởng |
| **Quyết định tự động** | Dùng chấm điểm để quyết định điều kiện truy cập dịch vụ | Cá nhân có thể chịu hệ quả và cần thông tin/quyền theo quy định |
| **Mặc định/quyền công khai** | Hồ sơ từ riêng tư chuyển sang hiển thị công khai | Thay đổi trực tiếp ai có thể xem thông tin |
| **Quyền và kênh yêu cầu** | Đổi cách liên hệ, cách xử lý lựa chọn, đầu mối chịu trách nhiệm | Cá nhân cần biết làm thế nào thực hiện quyền |
| **Bên chịu trách nhiệm** | Chuyển hoạt động sang pháp nhân hoặc cơ chế quản trị mới | Cần làm rõ vai trò, liên hệ và nghĩa vụ tương ứng |

Các hàng trong bảng là **tín hiệu cần đánh giá**, không phải quy tắc rằng mọi thay đổi đều bắt buộc gửi email hoặc cần lấy lại sự đồng ý. Ngược lại, một thay đổi tưởng nhỏ về cấu hình có thể gây tác động lớn nếu nó tăng phạm vi theo dõi hoặc vô hiệu hóa quyền từ chối.

### 3.2. So sánh với thay đổi ít tác động hơn

Một số thay đổi có thể chỉ cần duy trì hồ sơ hoặc cập nhật tài liệu mà không nhất thiết phải gửi thông báo chủ động cho mọi người, tùy luật và bối cảnh:

- Sửa lỗi chính tả, định dạng, cấu trúc liên kết mà không đổi nội dung xử lý.
- Thay tên nội bộ của một hệ thống nhưng mục đích, dữ liệu, bên nhận và quyền không đổi.
- Cập nhật đường dẫn tài liệu nhưng giữ nguyên đường liên hệ và khả năng sử dụng quyền.
- Tối ưu cách lưu nội bộ mà không thêm dữ liệu, bên nhận hay tác động đối với cá nhân.

**Đừng suy rằng ít quan trọng chỉ vì “không thu trường mới”.** Chẳng hạn, dùng lại dữ liệu cũ cho phân tích nhạy cảm hoặc gửi cho bên mới có thể là thay đổi quan trọng dù biểu mẫu không đổi.

### 3.3. Phân loại theo mức ảnh hưởng, không theo cảm giác

Đội ngũ có thể phân nhóm vận hành:

| Mức sàng lọc nội bộ | Đặc điểm tham khảo | Hành động xem xét |
| --- | --- | --- |
| **Biên tập/không đổi xử lý** | Chỉ sửa ngôn ngữ hoặc giao diện trình bày, không đổi nội dung thực chất | Kiểm tra chênh lệch, lưu phiên bản, cập nhật ngày khi thích hợp |
| **Thay đổi vận hành cần rà soát** | Thay công cụ hoặc quy trình nhưng mục đích/dữ liệu/quyền có thể giữ nguyên | Xác minh thực tế, vai trò và nghĩa vụ minh bạch |
| **Thay đổi đáng kể đối với người liên quan** | Thêm mục đích, bên nhận, dữ liệu nhạy cảm, tăng lưu giữ hoặc đổi mặc định chia sẻ | Đánh giá pháp lý/quyền riêng tư, quyết định thông báo chủ động và điều kiện trước triển khai |
| **Thay đổi rủi ro cao/đặc thù** | Theo dõi rộng, lập hồ sơ gây tác động, dữ liệu nhạy cảm, quyết định tự động đáng kể | Sàng lọc PIA/DPIA, biện pháp bảo vệ và phê duyệt chuyên sâu khi cần |

Đây là **thang vận hành nội bộ**, không thay thế ngưỡng pháp lý. Ngay cả mức “vận hành” có thể làm phát sinh nghĩa vụ riêng trong một hệ thống pháp luật hoặc ngành cụ thể.

## 4. Phân biệt các hình thức công khai và thông báo

### 4.1. Cập nhật tài liệu công khai

Đây là việc chỉnh sửa chính sách hoặc thông báo quyền riêng tư hiện hành, công bố phiên bản và nội dung mới tại vị trí có thể truy cập. Việc này quan trọng nhưng **không tự đủ** khi pháp luật, bối cảnh hoặc loại thay đổi đòi hỏi phải cung cấp thông tin theo cách khác trước một hoạt động.

### 4.2. Thông báo chủ động

Tổ chức trực tiếp đưa thông tin đến những người liên quan qua email, thông báo trong ứng dụng, banner hoặc kênh phù hợp. Mục tiêu là giúp họ nhận biết thay đổi, không phải buộc họ tự kiểm tra trang chính sách mỗi ngày.

### 4.3. Thông báo theo ngữ cảnh

Thông tin xuất hiện **tại điểm xử lý mới**: khi lần đầu bật tính năng chia sẻ vị trí, khi tải ảnh để công khai, khi bắt đầu sử dụng công cụ mới cho mục đích độc lập. Cách này giúp giải thích đúng lúc, nhưng cần cân nhắc có phải thông báo trước hoặc theo kênh khác trong trường hợp cụ thể hay không.

### 4.4. Xin lựa chọn hoặc sự đồng ý mới khi cần

**Thông báo không đồng nghĩa sự đồng ý.** Nếu hoạt động mới cần sự đồng ý hợp lệ hoặc điều kiện khác chưa được đáp ứng, tổ chức **không thể chỉ gửi email “chúng tôi sẽ thực hiện” rồi mặc định người không phản hồi đã đồng ý**.

Tương tự, nếu hoạt động được xử lý theo cơ sở khác có quyền phản đối, hạn chế hoặc nghĩa vụ minh bạch đặc thù, cần giải quyết đúng cơ chế đó. Không chuyển tất cả hoạt động vào một checkbox “đồng ý thay đổi chính sách”.

### 4.5. Thông báo sự cố không phải thông báo thay đổi chính sách

Một **sự cố xâm phạm dữ liệu** có thể tạo nghĩa vụ đánh giá và thông báo riêng, với người nhận, nội dung, thời hạn hoặc cơ quan liên quan theo pháp luật áp dụng. Việc công khai phiên bản chính sách mới **không thay thế quy trình ứng phó sự cố**.

### 4.6. Giải thích kết quả hoặc quyết định cụ thể

Một cá nhân bị ảnh hưởng bởi một quyết định tự động có thể cần thông tin hoặc cơ chế giải thích phù hợp theo luật áp dụng. Điều này khác với thông báo chung rằng “công ty đã bắt đầu sử dụng mô hình”. Có thể cần cả **minh bạch cấp hệ thống** và **xử lý yêu cầu giải thích về trường hợp cá nhân**.

## 5. Những thành phần của thông báo thay đổi có ý nghĩa

Một thông báo nên cho người đọc biết **điều gì thay đổi đối với chính họ**, thay vì chỉ nêu một tuyên bố chung “chúng tôi đã cập nhật điều khoản”.

### 5.1. Cấu trúc sáu câu hỏi

1. **Trước đây:** Hoạt động xử lý hoặc lựa chọn trước thay đổi là gì?
2. **Bây giờ:** Mục đích, loại dữ liệu, bên nhận, thời hạn hay cách ra quyết định mới khác ở đâu?
3. **Vì sao:** Lý do cụ thể của thay đổi; phân biệt lợi ích người dùng và mục tiêu của tổ chức.
4. **Ai và dữ liệu nào bị ảnh hưởng:** Nhóm người dùng, sản phẩm, khu vực, loại dữ liệu hoặc trường hợp kích hoạt.
5. **Khi nào:** Ngày dự kiến có hiệu lực và những mốc liên quan khi cần.
6. **Người dùng có thể làm gì:** Xem chi tiết, thay đổi lựa chọn, thực hiện quyền, liên hệ, ngừng dùng tính năng hoặc bước cần quyết định theo luật áp dụng.

Với thay đổi lớn, có thể cần thêm thông tin về **cơ sở xử lý, mức độ cần thiết, nơi xử lý, tác động của xử lý tự động và cách kiểm soát các bên nhận**.

### 5.2. So sánh đoạn viết yếu và đoạn viết rõ

**Mô tả không hữu ích:**

> “Chính sách quyền riêng tư được cập nhật nhằm nâng cao trải nghiệm. Việc tiếp tục sử dụng dịch vụ được hiểu là bạn đồng ý với mọi điều chỉnh.”

Điểm yếu: không nêu thay đổi thực tế, dữ liệu, người nhận hoặc quyền; còn có thể gây hiểu nhầm về cơ sở xử lý và tính hợp lệ của sự đồng ý.

**Cấu trúc tham khảo rõ hơn:**

> “Từ [ngày dự kiến], nếu bạn chọn sử dụng chức năng gợi ý khóa học cá nhân hóa, chúng tôi dự kiến sử dụng lịch sử hoàn thành bài học để đề xuất nội dung trong ứng dụng. Trước đây, chức năng này chỉ sử dụng chủ đề bạn tự chọn. Chúng tôi không dùng dữ liệu đó cho quảng cáo bên ngoài trong hoạt động được mô tả tại đây. Bạn có thể tìm hiểu dữ liệu, thời hạn lưu và điều kiện xử lý tại [đường dẫn]. Nếu hoạt động yêu cầu một lựa chọn hợp lệ, chức năng sẽ chưa kích hoạt trước khi bạn thực hiện lựa chọn đó.”

Đây là **mẫu giảng dạy có chỗ giữ thông tin**, không phải một chính sách có thể dùng ngay. Tổ chức phải điền ngày, địa chỉ liên hệ, thực tế dữ liệu, mục đích, căn cứ và hành vi hệ thống đúng với dịch vụ của mình. Không dùng câu “không chia sẻ” nếu luồng thực tế có nhà cung cấp hoặc bên nhận khác.

### 5.3. Không dùng từ làm mờ tác động

| Cách viết quá chung | Câu hỏi cần làm rõ | Hướng trình bày |
| --- | --- | --- |
| “Cải thiện dịch vụ” | Cải thiện theo cách nào? Có theo dõi từng người không? | Nêu phép xử lý và kết quả cụ thể |
| “Đối tác đáng tin cậy” | Đối tác thuộc nhóm nào và được dùng dữ liệu để làm gì? | Nêu chức năng và loại dữ liệu được chia sẻ |
| “Thay đổi kỹ thuật” | Có thu thêm metadata, ID thiết bị hoặc tăng phạm vi không? | Giải thích tác động thực tế lên dữ liệu |
| “Lưu lâu hơn” | Từ thời hạn nào sang thời hạn nào, vì sao? | So sánh trước/sau với điều kiện cụ thể |
| “Sử dụng AI” | Dữ liệu nào, cho quyết định hay gợi ý gì, hệ quả ra sao? | Phân biệt huấn luyện, suy luận và quyết định |
| “Bạn có thể quản lý cài đặt” | Ở đâu, mục đích nào, tác dụng từ lúc nào? | Chỉ rõ đường đi và hệ quả của lựa chọn |

## 6. Ai cần được thông báo?

Không phải một thay đổi ảnh hưởng giống nhau đến mọi người. Cần xác định **nhóm chủ thể dữ liệu thực sự bị ảnh hưởng**, ví dụ:

- Người dùng đang hoạt động và có dữ liệu được xử lý theo mục đích mới.
- Người đã ngừng sử dụng nhưng dữ liệu vẫn còn lưu và có thể chịu tác động.
- Người chỉ sử dụng một tính năng hoặc phương thức thanh toán cụ thể.
- Người nhận bản tin, người tham gia chương trình khách hàng thân thiết hoặc nhóm đã chọn cá nhân hóa.
- Nhân viên, ứng viên, đối tác cá nhân hoặc người dùng thuộc nhóm dễ bị tổn thương trong hệ thống tương ứng.
- Người có dữ liệu được thu từ nguồn khác, không thường xuyên đăng nhập vào ứng dụng.

### 6.1. Tập người nhận thông báo phải có căn cứ

Một ví dụ: thay đổi chỉ ảnh hưởng đến **người dùng bật tính năng đồng bộ danh bạ**. Gửi email cho toàn bộ người dùng có thể gây nhiễu. Nhưng chỉ gửi cho người đang đăng nhập cũng có thể bỏ sót người dùng cũ còn dữ liệu đồng bộ đang được lưu.

Cần đối chiếu mục đích, hệ thống nguồn, trạng thái sử dụng và retention để xác định **nhóm bị ảnh hưởng**, không suy từ danh sách người có thể nhận email marketing.

### 6.2. Không dùng mục đích thông báo để mở rộng tiếp thị

Thông báo về thay đổi xử lý dữ liệu và email quảng cáo là các hoạt động có mục đích khác nhau. Cần xác định điều kiện để gửi thông báo theo luật và loại thay đổi; không tự gộp thông điệp quan trọng với chương trình khuyến mãi hoặc xem đó là cơ hội để tăng dữ liệu tiếp thị.

### 6.3. Người dùng khó liên hệ

Nếu dữ liệu được thu gián tiếp hoặc người đã rời dịch vụ, tổ chức có thể không có kênh liên hệ hiện hành. Cần phân tích **nghĩa vụ, khả năng liên lạc, ngoại lệ và biện pháp thích hợp** theo luật áp dụng. Không tự suy rằng không có email nghĩa là không cần minh bạch; cũng không nên thu thêm định danh rộng chỉ để “đủ danh sách gửi” khi thiếu cơ sở phù hợp.

## 7. Chọn thời điểm công bố và ngày có hiệu lực

### 7.1. Trước, tại thời điểm hay sau thay đổi?

Không có một khoảng ngày báo trước cố định phù hợp cho mọi thay đổi. Tuy nhiên, có nguyên tắc vận hành:

- Nếu thay đổi yêu cầu **thông tin hoặc điều kiện xử lý phải được đáp ứng trước khi hoạt động mới bắt đầu**, công bố phải được tổ chức đúng thời điểm đó; không triển khai trước rồi hợp thức hóa bằng cập nhật chính sách.
- Nếu luật hoặc cam kết có thời hạn báo trước, cần đáp ứng thời hạn tương ứng.
- Với thay đổi ảnh hưởng quyền lựa chọn, người dùng cần **thời gian và cơ chế thực chất** để hiểu và thực hiện lựa chọn trước khi hậu quả của thay đổi xảy ra trong các trường hợp cần như vậy.
- Với thay đổi thuần biên tập, công bố phiên bản tài liệu có thể là biện pháp phù hợp nếu không có nghĩa vụ khác.
- Với sự cố dữ liệu, áp dụng **quy trình và mốc thời gian riêng** theo luật và đánh giá rủi ro; không lấy lịch cập nhật chính sách làm mốc thay thế.

### 7.2. Phân biệt ngày phát hành phần mềm và ngày xử lý có hiệu lực

Một chức năng có thể được đưa vào mã ở bản phát hành hôm nay nhưng chỉ bật qua feature flag vào ngày khác. Hồ sơ phải nói rõ:

- Ngày giao diện được triển khai.
- Ngày người dùng được cung cấp thông tin.
- Ngày bắt đầu xử lý mới ở backend/SDK/đối tác.
- Ngày lựa chọn hoặc yêu cầu của cá nhân có hiệu lực.

**Ngày hiển thị trên chính sách** chưa đủ làm bằng chứng rằng luồng dữ liệu chưa chạy trước thời điểm được phép.

### 7.3. Không coi im lặng là chấp nhận mọi điều chỉnh

Nếu một mục đích mới đòi hỏi sự đồng ý hợp lệ, thông báo “nếu bạn không phản hồi trong bảy ngày thì đồng nghĩa đồng ý” không tự đáp ứng yêu cầu về hành động khẳng định trong những khung có điều kiện đó.

Đối với xử lý dựa trên cơ sở khác, phải giải thích rõ cơ sở và các quyền/lựa chọn tương ứng theo quy định, không giả định việc tiếp tục sử dụng dịch vụ sẽ hợp thức hóa mọi hoạt động mới.

## 8. Kênh truyền đạt: công khai đúng nơi, không “chôn” thông tin

| Kênh | Khi nào hữu ích | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Trang chính sách và lịch sử phiên bản** | Nguồn tham chiếu lâu dài, hỗ trợ tra cứu và dẫn link | Người dùng không tự kiểm tra thường xuyên; không luôn đủ cho thay đổi lớn |
| **Email thông báo giao dịch/dịch vụ** | Tiếp cận người bị ảnh hưởng có địa chỉ hợp lệ | Có thể lọt thư rác, địa chỉ cũ, dễ bị nhầm với tiếp thị |
| **In-app message** | Thông tin tại thời điểm người dùng sử dụng dịch vụ | Người không đăng nhập có thể bỏ lỡ |
| **Banner tại điểm thu thập** | Gắn thay đổi với biểu mẫu hoặc tính năng cụ thể | Nếu hiển thị sau khi đã thu thì quá muộn cho những điều kiện phải đáp ứng trước |
| **Trang cài đặt quyền riêng tư** | Giải thích chi tiết và thực hiện lựa chọn | Nếu chỉ ẩn trong cài đặt thì khó nhận biết |
| **Thông báo trực tiếp/kênh hỗ trợ** | Trường hợp cần giải thích riêng hoặc không dùng kênh số | Phải quản lý tính xác thực, giới hạn thông tin và chứng cứ |
| **Kênh công khai cho nhóm rộng** | Thay đổi ảnh hưởng người chưa đăng ký hoặc dữ liệu thu gián tiếp khi phù hợp | Không tự thay thế thông báo trực tiếp nếu luật yêu cầu |

Một thay đổi có thể cần **nhiều kênh bổ trợ**. Ví dụ email ngắn nêu điểm đổi và đường dẫn, thông báo trong ứng dụng cho người chưa xem, cập nhật lịch sử chính sách, đồng thời hiển thị lựa chọn tại điểm kích hoạt tính năng mới.

### 8.1. Tránh thông báo tạo áp lực

Minh bạch không có nghĩa dùng màn hình bắt buộc với nút “Tôi đồng ý” khi tổ chức chỉ cần xác nhận người dùng đã được hiển thị thông tin. Cần phân biệt:

- **Đã được cung cấp thông tin**.
- **Đã xác nhận đã đọc**.
- **Đã đưa ra lựa chọn**.
- **Đã đồng ý hợp lệ**, nếu luật yêu cầu.

Không dùng một nút “Tôi đồng ý” mơ hồ để che giấu nhiều trạng thái pháp lý và kỹ thuật.

### 8.2. Khả năng tiếp cận và ngôn ngữ

Thông báo nên có tiêu đề nhận diện được, không chỉ dựa vào màu sắc, tương thích trình đọc màn hình, dễ thao tác bằng bàn phím, có bản dịch phù hợp nhóm người dùng và hiển thị tốt trên thiết bị nhỏ.

Nếu thay đổi tác động đến người dùng cao tuổi, trẻ em hoặc nhóm có điều kiện truy cập hạn chế, cần xem xét cách diễn đạt và kênh thông tin thích hợp. Những yêu cầu pháp lý đặc thù theo độ tuổi hoặc dữ liệu nhạy cảm phải được phân tích riêng.

## 9. Quy trình từ đề xuất thay đổi đến công bố

Không nên để công bố quyền riêng tư là nhiệm vụ chỉ bắt đầu **sau khi** kỹ sư hoàn thành phát hành. Quá trình này cần đi vào quy trình thay đổi sản phẩm.

### Bước 1 — Tạo hồ sơ thay đổi

Ghi mô tả ngắn của thay đổi, dịch vụ, chủ nghiệp vụ, hệ thống, phiên bản tính năng và ngày dự kiến. Phân biệt **trạng thái đề xuất** với **đã triển khai thực tế**.

### Bước 2 — So sánh trạng thái trước và sau

Lập bảng diff về mục đích, nguồn, trường dữ liệu, phép liên kết, bên nhận, vị trí, thời hạn, quyền truy cập, mức công khai và các quyết định tự động.

### Bước 3 — Sàng lọc tác động tới cá nhân

Xem xét nhóm người bị ảnh hưởng, kỳ vọng ban đầu, độ nhạy cảm, hậu quả có thể phát sinh và phương án giảm thu thập. Đánh giá xem có phải thay đổi quan trọng, có rủi ro cao hoặc nghĩa vụ thông báo chuyên biệt hay không.

### Bước 4 — Đánh giá mục đích và điều kiện xử lý

Xác định có phải xử lý tiếp hoặc mục đích độc lập không; có cơ sở xử lý/điều kiện chia sẻ thích hợp không; có cần thông báo mới, lựa chọn, đánh giá tác động, điều kiện chuyển dữ liệu hoặc thỏa thuận với nhà cung cấp không. **Không dùng việc sửa chính sách để thay thế các bước này.**

### Bước 5 — Soạn thông điệp và chọn kênh

Viết tóm tắt trước/sau, nêu ngày dự kiến, phạm vi người bị ảnh hưởng, hành động cần làm, đường dẫn chi tiết và hỗ trợ. Lập kế hoạch gửi đến đúng nhóm theo các kênh thích hợp.

### Bước 6 — Phê duyệt và đặt cổng phát hành

Chủ nghiệp vụ, đầu mối quyền riêng tư/pháp lý, an ninh và kỹ thuật xác nhận trách nhiệm từng phần. Đối với luồng cần điều kiện trước khi xử lý, có thể dùng **feature flag, policy gate hoặc cơ chế cấu hình** để ngăn hoạt động sớm.

### Bước 7 — Công bố và triển khai đúng thứ tự

Phân phối thông tin đúng thời điểm; ghi nhận bằng chứng gửi/hiển thị cần thiết; nếu phải nhận lựa chọn, không bật luồng chưa đủ điều kiện. Triển khai không nên tự động xem “email đã gửi” là đủ để kích hoạt mọi hoạt động.

### Bước 8 — Xác minh và theo dõi

Kiểm tra payload API, SDK, queue, job, nhà cung cấp, cài đặt quyền riêng tư và nội dung đã công bố. Giám sát khi phát hiện người dùng không nhận được thông báo, đường dẫn lỗi hoặc dữ liệu đi ngoài phạm vi.

### Bước 9 — Lưu phiên bản và rà soát

Giữ tài liệu, quyết định, bằng chứng và kết quả kiểm thử với phân quyền/hạn lưu phù hợp. Định kỳ xem thông tin còn đúng với hệ thống và nhà cung cấp thực tế không.

### 9.1. Sơ đồ luồng quyết định

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi sản phẩm hoặc xử lý dữ liệu] --> B[Lập bản đồ trước và sau]
    B --> C[Đánh giá ảnh hưởng và mức độ quan trọng]
    C --> D[Kiểm tra mục đích, cơ sở xử lý, quyền và rủi ro]
    D --> E{Điều kiện trước khi xử lý đã đáp ứng?}
    E -- Chưa --> F[Dừng kích hoạt hoặc thiết kế lại]
    E -- Rồi --> G[Chọn đối tượng, kênh và thời điểm công bố]
    G --> H[Soạn thông điệp và lưu phiên bản]
    H --> I[Phê duyệt, công bố và ghi bằng chứng]
    I --> J[Triển khai hoặc kích hoạt có kiểm soát]
    J --> K[Kiểm tra luồng thực tế và hỗ trợ quyền]
    K --> L[Giám sát, xử lý chênh lệch, cập nhật catalog]
~~~

Sơ đồ là mẫu workflow; **thứ tự thông báo, xin lựa chọn hoặc phê duyệt bắt buộc** phải được điều chỉnh theo quy định và loại thay đổi, không áp một thứ tự cứng nhắc cho mọi tình huống.

## 10. Mẫu ma trận đánh giá thay đổi

Giả sử nền tảng học tập muốn dùng lịch sử hoàn thành khóa học để tạo gợi ý trong ứng dụng.

| Tiêu chí | Trước thay đổi | Sau thay đổi dự kiến | Việc cần đánh giá |
| --- | --- | --- | --- |
| Mục đích | Lưu tiến độ cho người học xem lại | Thêm gợi ý học tập cá nhân hóa | Mục đích mới có nằm trong phạm vi đã xác định và điều kiện xử lý nào? |
| Dữ liệu | Mã khóa học và trạng thái hoàn thành | Phân tích chuỗi hoàn thành, thời gian, chủ đề | Có cần tất cả tín hiệu chi tiết không? |
| Người nhận | Dịch vụ quản lý học tập nội bộ | Có thể thêm công cụ phân tích/ML | Vai trò nhà cung cấp, dữ liệu gửi và mục đích dùng tiếp? |
| Lưu giữ | Theo lịch quản lý tài khoản | Có thể lưu thêm đặc trưng suy luận | Thời gian phù hợp, xóa kết quả dẫn xuất? |
| Hệ quả | Người học xem tiến độ | Người học nhận gợi ý hoặc có hồ sơ sở thích | Có nguy cơ suy luận nhạy cảm hay quyết định bất lợi? |
| Quyền/lựa chọn | Cài đặt hồ sơ hiện có | Có thể cần thêm lựa chọn/giải thích | Xem yêu cầu pháp lý và cách đồng bộ lựa chọn |
| Thông báo | Mô tả lưu tiến độ | Phải phản ánh gợi ý từ lịch sử | Nội dung, nhóm bị ảnh hưởng, thời điểm và kênh |

Nếu chỉ đổi tên thư viện xử lý giao diện mà không đổi dữ liệu, mục đích, bên nhận hoặc quyền, kết quả đánh giá có thể khác. **Không áp cùng một mức công bố cho mọi yêu cầu kỹ thuật.**

### 10.1. Bộ câu hỏi sàng lọc nhanh

1. Có người, dữ liệu hoặc nguồn dữ liệu **mới** không?
2. Có mở rộng mục đích hoặc tạo thông tin suy luận mới không?
3. Có bên nhận hoặc chuỗi xử lý **mới** không?
4. Có chuyển từ xử lý theo phiên sang theo dõi liên tục không?
5. Có thay đổi hạn lưu, mặc định công khai hoặc quyền truy cập không?
6. Có làm thay đổi những gì người dùng **cần hiểu hoặc có thể lựa chọn** không?
7. Có làm tăng đáng kể nguy cơ bị theo dõi, phân biệt đối xử, tiết lộ hoặc ra quyết định sai không?
8. Có nghĩa vụ thông báo hay đánh giá riêng theo luật, ngành, dữ liệu hoặc quan hệ hợp đồng không?

Một câu trả lời “có” không tự quyết định nghĩa vụ, nhưng đủ lý do để **đưa vào đánh giá thay đổi thay vì tự âm thầm phát hành**.

## 11. Cập nhật mục đích xử lý và việc sử dụng lại dữ liệu cũ

Một trong những thay đổi quan trọng nhất là dùng dữ liệu **đã thu vì mục đích A** cho **mục đích B**.

Ví dụ, hồ sơ hỗ trợ được thu để giải đáp yêu cầu. Sau đó tổ chức muốn sử dụng nội dung hội thoại để huấn luyện mô hình dùng cho nhiều khách hàng. Việc không hỏi thêm dữ liệu không làm thay đổi thực tế rằng **mục đích, phép xử lý, khả năng suy luận và bên nhận có thể khác**.

### 11.1. Các quyết định cần có trước khi công bố

- Mục đích mới có đủ cụ thể và có cơ sở xử lý phù hợp không?
- Việc dùng lại có đáp ứng điều kiện xử lý tiếp theo luật áp dụng không?
- Có thể giảm hoặc loại dữ liệu cá nhân, dùng dữ liệu giả lập hay tổng hợp không?
- Dữ liệu có chứa thông tin nhạy cảm hoặc của người thứ ba không?
- Có tạo ra dữ liệu dẫn xuất, hồ sơ hoặc quyết định mới không?
- Có cần lựa chọn, thông tin hoặc đánh giá tác động trước khi bắt đầu không?
- Dữ liệu cũ trong những kho nào sẽ được đưa vào xử lý mới và phải quản lý retention/xóa thế nào?

**Thông báo không phải công cụ hợp thức hóa hồi tố.** Nếu hoạt động đã chạy thiếu điều kiện cần thiết, tổ chức phải xem xét cách xử lý luồng và dữ liệu đã bị ảnh hưởng, thay vì chỉ thêm một dòng vào chính sách và coi vấn đề kết thúc.

### 11.2. Mẫu thông điệp khi mục đích mới thực sự được phê duyệt

> **Thay đổi được đề xuất:** Tính năng gợi ý khóa học sẽ sử dụng [nhóm dữ liệu cụ thể] để [mục đích cụ thể]. Trước đây dữ liệu này chỉ được dùng để [mục đích trước]. Hoạt động mới dự kiến bắt đầu từ [ngày] đối với [nhóm người dùng]. [Nêu bên nhận nếu có, thời hạn và tác động chính]. Bạn có thể [xem chi tiết, thực hiện quyền hoặc lựa chọn áp dụng] tại [kênh]. Những hoạt động cần một điều kiện xử lý trước sẽ chỉ được kích hoạt sau khi điều kiện tương ứng được đáp ứng.

Đây là khung viết **chưa được phê duyệt pháp lý**, không được dùng trực tiếp mà không điền thông tin và kiểm tra cơ sở thật.

## 12. Thay đổi nhà cung cấp, bên nhận và địa điểm xử lý

### 12.1. Một tích hợp có thể đổi cả đường đi dữ liệu

Đội sản phẩm thay dịch vụ đo lường A bằng dịch vụ B. Trên giao diện không có gì khác, nhưng SDK mới có thể gửi IP, ID thiết bị, URL hoặc sự kiện nhiều hơn công cụ cũ. Đổi vendor không chỉ là thay một dòng hóa đơn; nó có thể làm thay đổi **bên nhận, payload, khu vực lưu trữ, quyền truy cập và cách xử lý dữ liệu sau khi nhận**.

### 12.2. Những nội dung cần kiểm tra

| Hạng mục | Trước | Sau | Hành động |
| --- | --- | --- | --- |
| Bên nhận/nhóm bên nhận | Đơn vị A | Đơn vị B hoặc thêm nhóm mới | Đánh giá vai trò và thông tin công bố |
| Dữ liệu gửi | Sự kiện đã giảm trường | Có thể thêm ID hoặc payload | Kiểm tra request thật và tối thiểu hóa |
| Mục đích | Đo hiệu năng | Có thể thêm quảng cáo hoặc hồ sơ | Xác định mục đích độc lập và điều kiện áp dụng |
| Nơi xử lý | Vùng/khu vực hiện hành | Vùng hoặc quyền truy cập mới | Đánh giá điều kiện chuyển dữ liệu |
| Nhà xử lý phụ | Danh sách hiện hành | Thêm đối tác hạ tầng | Rà soát chuỗi xử lý và hợp đồng |
| Retention | Chu kỳ đã phê duyệt | Nhà cung cấp mới có mặc định khác | Cấu hình hoặc thỏa thuận hạn lưu phù hợp |

### 12.3. Không tự động hứa “không thay đổi gì”

Nếu vai trò và phạm vi dữ liệu thật sự giữ nguyên sau khi thay một nhà cung cấp, nhóm có thể giải thích như một cập nhật vận hành theo điều kiện áp dụng. Nhưng **chưa kiểm tra SDK, hợp đồng và nơi xử lý thì chưa có cơ sở để khẳng định không ảnh hưởng đến quyền riêng tư**.

## 13. Thay đổi thời hạn lưu, xóa và vòng đời dữ liệu

### 13.1. Kéo dài retention có thể là thay đổi đáng kể

Một hệ thống ban đầu giữ log định danh trong khoảng thời gian ngắn phục vụ xử lý lỗi. Sau đó tổ chức muốn giữ log chi tiết lâu hơn để phân tích hành vi. Tác động không nằm ở số ngày tăng đơn thuần, mà còn ở **mục đích mới, khả năng liên kết các sự kiện và nguy cơ lộ dữ liệu tích lũy**.

Thông báo hoặc cập nhật liên quan nên được xem xét cùng với:

- Mục đích giữ dữ liệu lâu hơn có thật sự cần không?
- Có thể giảm định danh, giảm độ chi tiết hoặc tổng hợp không?
- Thời hạn mới áp dụng cho **dữ liệu sẽ thu** hay cả **dữ liệu lịch sử**?
- Có bên nhận hoặc kho phụ nào bị ảnh hưởng không?
- Quyền xóa, hạn chế xử lý và nghĩa vụ lưu giữ được xử lý ra sao?

### 13.2. Giảm retention cũng cần mô tả chính xác

Một tổ chức có thể rút ngắn thời hạn lưu để giảm rủi ro. Đây là thay đổi có lợi, nhưng thông tin công bố vẫn phải đúng với **bản sao lưu, log, hàng đợi, nhà cung cấp và những ngoại lệ pháp lý**. Không khẳng định “mọi dữ liệu sẽ bị xóa ngay sau 30 ngày” nếu có phần phải giữ lâu hơn theo nghĩa vụ hoặc các cơ chế xóa định kỳ được mô tả khác.

### 13.3. Kết thúc tính năng

Khi ngừng một tính năng, cần xem dữ liệu từng thu vì tính năng đó có tiếp tục được dùng cho mục đích khác không. Nếu không, xem nghĩa vụ xóa hoặc hạn chế. Thông báo thay đổi có thể cần nêu **quy trình kết thúc xử lý và quyền liên quan**, không chỉ “chức năng đã đóng”.

## 14. Thay đổi trong AI, lập hồ sơ và quyết định tự động

Một dịch vụ có thể thêm mô hình dự đoán, phân loại khách hàng hoặc gợi ý cá nhân hóa. Không phải mọi hoạt động dùng AI đều tạo cùng rủi ro; cần xác định **mô hình làm gì với dữ liệu cá nhân**.

### 14.1. Phân biệt ba tình huống

1. **Mô hình gợi ý nội dung:** Dùng một số tín hiệu phù hợp để đề xuất bài học, người dùng vẫn tự quyết định.
2. **Huấn luyện mô hình bằng dữ liệu lịch sử:** Sử dụng bộ dữ liệu cá nhân, có thể có nội dung nhạy cảm, để tạo hoặc tinh chỉnh mô hình.
3. **Mô hình hỗ trợ quyết định ảnh hưởng cá nhân:** Tạo điểm rủi ro hoặc xếp hạng dùng để quyết định điều kiện tiếp cận, cơ hội hoặc hành động đối với người đó.

Trong mỗi tình huống, loại dữ liệu, mục đích, nguồn, bên nhận, khả năng suy luận, hệ quả và các quyền có thể khác. Không nên chỉ công bố câu “chúng tôi đã tích hợp AI” mà bỏ các thông tin thực chất.

### 14.2. Những nội dung cần cân nhắc giải thích

- Dữ liệu đầu vào và nguồn của chúng.
- Mục đích xử lý và cách sử dụng kết quả.
- Có liên kết dữ liệu từ những dịch vụ hoặc ngữ cảnh khác không?
- Có bên nhận hoặc nhà cung cấp mô hình độc lập không?
- Mô hình có ảnh hưởng đáng kể đến quyết định đối với cá nhân không?
- Có cơ chế kiểm tra, khiếu nại, can thiệp của con người hoặc quyền khác theo luật áp dụng không?
- Tác động đến retention và việc xử lý dữ liệu dẫn xuất là gì?

Thay đổi này có thể cần PIA/DPIA hoặc đánh giá chuyên môn phù hợp, đặc biệt khi dùng dữ liệu nhạy cảm, lập hồ sơ quy mô lớn hoặc quyết định tự động có hệ quả đáng kể. Điều kiện bắt buộc và nội dung công bố phải xác định theo pháp luật tương ứng.

## 15. Quản lý phiên bản, hồ sơ thay đổi và bằng chứng

### 15.1. Một trang chính sách không đủ cho truy vết

Để giải thích việc tổ chức đã công bố điều gì tại một thời điểm, cần có **lịch sử phiên bản**. Nên ghi:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| \`change_id\` | Mã định danh thay đổi |
| \`affected_processing\` | Hoạt động xử lý bị ảnh hưởng |
| \`previous_state\` / \`proposed_state\` | Khác biệt trước/sau |
| \`materiality_assessment\` | Kết luận sàng lọc và lý do |
| \`affected_audience\` | Nhóm chủ thể cần xem xét cung cấp thông tin |
| \`basis_review\` | Kết quả đánh giá mục đích, cơ sở xử lý và điều kiện |
| \`notice_version\` | Phiên bản thông báo mới liên quan |
| \`communication_channels\` | Các kênh được sử dụng |
| \`published_at\` / \`effective_at\` | Thời điểm công bố và bắt đầu xử lý theo kế hoạch |
| \`choice_requirements\` | Lựa chọn/quyền cần được thực thi trước hoặc tại thay đổi |
| \`approval\` / \`owner\` | Người chịu trách nhiệm và quyết định |
| \`evidence_reference\` | Bằng chứng gửi/hiển thị, kiểm thử và đối chiếu |
| \`verification_status\` | Đã kiểm chứng hay còn hạng mục chưa rõ |

Không nên lưu toàn bộ dữ liệu cá nhân hoặc ảnh chụp có thông tin nhạy cảm vào hồ sơ công bố chỉ để chứng minh đã gửi thông báo. **Bằng chứng phải vừa đủ và được bảo vệ**.

### 15.2. Ví dụ bản ghi YAML

~~~yaml
change_id: "privacy-change-course-recs-001"
title: "Gợi ý khóa học từ tiến độ học"
affected_processing:
  - "learning-progress"
previous_state:
  purpose: "Hiển thị tiến độ cho chính người học"
  recipient_group: "Hệ thống quản lý học tập"
proposed_state:
  additional_purpose: "Gợi ý nội dung dựa trên tiến độ"
  data_categories:
    - "Mã khóa học"
    - "Trạng thái hoàn thành"
  additional_recipients: "Chưa có trong ví dụ; cần xác minh"
materiality_assessment:
  category: "potentially_significant"
  reason: "Có mục đích phân tích mới từ dữ liệu đã có"
affected_audience: "Người học có dữ liệu tiến độ liên quan"
basis_review: "Chưa kết luận; cần đánh giá trước phát hành"
notice_version: "draft-privacy-vNext"
communication_channels:
  - "Thông báo trong ứng dụng khi cần"
  - "Trang chi tiết quyền riêng tư"
published_at: "Chưa công bố"
effective_at: "Chưa ấn định"
choice_requirements: "Xác định theo cơ sở xử lý và luật áp dụng"
owner: "Nhóm phụ trách sản phẩm và quyền riêng tư"
approval: "pending"
verification_status: "not_verified"
evidence_reference:
  - "Bản đồ dữ liệu và mô tả thay đổi được kiểm soát"
~~~

Đây là **mẫu học tập**, không phải dữ liệu thật hay một mẫu bắt buộc theo luật. Một hồ sơ đang ở trạng thái \`pending\` hoặc \`not_verified\` **không được hiểu là đã có quyền triển khai**.

### 15.3. Bằng chứng nào là hữu ích?

- Bản thông báo được công bố và thời điểm phiên bản có hiệu lực.
- Nội dung ngắn theo từng kênh, bản dịch và đường dẫn.
- Phân tích nhóm người bị ảnh hưởng, phạm vi gửi.
- Kết quả gửi/hiển thị ở mức tổng hợp hoặc có định danh tối thiểu khi cần theo nghĩa vụ.
- Hồ sơ lựa chọn hoặc sự đồng ý theo đúng mục đích khi pháp luật yêu cầu.
- Kết quả test việc SDK/API/queue **chưa chạy khi chưa đủ điều kiện**.
- Quyết định phê duyệt, người chịu trách nhiệm và những giới hạn được nêu rõ.

Không phải mục nào cũng bắt buộc cho mọi trường hợp; lựa chọn bằng chứng phải phù hợp với mục đích quản trị và luật áp dụng.

## 16. Thiết kế cổng phát hành để tránh xử lý trước công bố

### 16.1. Cổng phát hành cần kiểm soát điều gì?

Giả sử hệ thống có một mục đích mới, chỉ được bật khi đã hoàn thành các điều kiện liên quan. Có thể thiết kế:

- Trạng thái **proposed → reviewed → approved → announced → eligible_for_activation → activated**.
- Ràng buộc mục đích và phiên bản thông báo với feature flag.
- Xác định các điều kiện riêng về sự đồng ý hoặc quyền lựa chọn khi áp dụng.
- Kiểm tra được bên nhận, trường dữ liệu và môi trường.
- Ghi lịch sử phê duyệt và kết quả kiểm thử trước kích hoạt.

Điểm cốt lõi là trạng thái “đã sửa chính sách” **không tự đồng nghĩa “đã có đủ điều kiện xử lý”**.

### 16.2. TypeScript minh họa logic gating

~~~ts
type RolloutStage =
  | "proposed"
  | "reviewed"
  | "approved"
  | "announced"
  | "eligible_for_activation"
  | "activated";

type ChangeControl = {
  changeId: string;
  stage: RolloutStage;
  legalReviewApproved: boolean;
  noticeRequirementSatisfied: boolean;
  privacyControlsVerified: boolean;
};

function mayActivateChange(change: ChangeControl): boolean {
  return (
    change.stage === "eligible_for_activation" &&
    change.legalReviewApproved &&
    change.noticeRequirementSatisfied &&
    change.privacyControlsVerified
  );
}

function activateChange(
  change: ChangeControl
): ChangeControl | null {
  if (!mayActivateChange(change)) return null;
  return { ...change, stage: "activated" };
}

// Ví dụ minh họa việc chặn phát hành.
// Điều kiện đồng ý hoặc lựa chọn của mỗi cá nhân,
// nếu pháp luật yêu cầu, còn phải được kiểm tra
// riêng ở điểm xử lý dữ liệu theo đúng mục đích.
~~~

**Không dùng mã này làm bộ máy tuân thủ hoàn chỉnh.** Nó chưa xác minh chứng cứ pháp lý, chữ ký phê duyệt, thời điểm hiệu lực, đa vùng, race condition, rollout từng nhóm, trạng thái đồng ý theo người dùng và việc SDK tự gửi request trước khi có phép kiểm tra. Trong hệ thống thật, quyết định phải được thực thi ở các ranh giới phù hợp và có cơ chế fail-closed đối với **những luồng cần chặn trước khi đủ điều kiện**.

### 16.3. Các tình huống cần kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Mục đích mới chưa phê duyệt | Không kích hoạt luồng mới |
| Đã cập nhật chính sách nhưng chưa đáp ứng điều kiện xử lý khác | Không tự động bật chỉ nhờ một flag công bố |
| Đã đủ điều kiện ở cấp hệ thống nhưng một người chưa đồng ý khi cần | Luồng tương ứng không xử lý dữ liệu của người đó |
| Đã công bố nhưng SDK phiên bản mới gửi thêm trường | Phát hiện và chặn hoặc xử lý chênh lệch theo quy trình |
| Một nhóm không thuộc phạm vi thay đổi | Không dùng dữ liệu nhóm đó cho mục đích mới ngoài phạm vi |
| Người dùng rút lại lựa chọn hợp lệ | API, SDK, job và đối tác nhận thay đổi theo nghĩa vụ áp dụng |
| Rollback tính năng | Dừng luồng mới; đánh giá dữ liệu đã phát sinh và nghĩa vụ còn lại |
| Liên kết thông báo bị lỗi hoặc chưa có bản dịch cần thiết | Xem xét chặn phát hành nếu không đáp ứng điều kiện thông báo |

## 17. Quyền của chủ thể dữ liệu trong thời điểm thay đổi

Khi công bố thay đổi, người liên quan có thể cần biết các **quyền và lựa chọn** tương ứng theo luật áp dụng. Ví dụ:

- **Được thông tin:** Hiểu dữ liệu sẽ được xử lý khác như thế nào.
- **Truy cập:** Tìm hiểu dữ liệu hiện được giữ và các hoạt động liên quan.
- **Đính chính:** Sửa dữ liệu có thể dẫn đến kết quả sai hoặc chia sẻ sai.
- **Xóa/hạn chế:** Yêu cầu xử lý dữ liệu theo điều kiện và ngoại lệ tương ứng.
- **Phản đối:** Sử dụng quyền phản đối một hoạt động trong những trường hợp luật cho phép.
- **Rút lại sự đồng ý:** Đối với xử lý dựa trên sự đồng ý, có cơ chế rút lại theo điều kiện luật định.
- **Quyền liên quan quyết định tự động:** Xác định có cơ chế giải thích, can thiệp, khiếu nại hoặc biện pháp tương ứng khi luật quy định.

### 17.1. Nếu người dùng đã đồng ý cho mục đích cũ

Không được tự suy rằng mọi sự đồng ý cũ **bao trùm mục đích mới, bên nhận mới hoặc dữ liệu nhạy cảm mới**. Cần đánh giá phạm vi và điều kiện của lựa chọn cũ. Nếu cần một lựa chọn mới, phải thực hiện trước khi dùng nó làm điều kiện cho xử lý mới.

### 17.2. Nếu người dùng không phản hồi thông báo

Không thể tự coi im lặng là sự đồng ý hợp lệ cho những hoạt động mà luật đòi hỏi hành động khẳng định. Với những hoạt động có cơ sở khác, phải thực hiện đúng nghĩa vụ thông tin và quyền tương ứng, không ép mọi trường hợp vào quy tắc “trả lời email để chấp thuận”.

### 17.3. Nếu người dùng đã rời dịch vụ

Nếu dữ liệu cũ vẫn nằm trong phạm vi xử lý mới, người không còn đăng nhập có thể vẫn chịu tác động. Cần xác định **điều kiện xử lý dữ liệu tồn đọng, nghĩa vụ minh bạch, khả năng liên hệ, thời hạn lưu và quyền xóa**. Không giới hạn phân tích chỉ vào những người đang hoạt động.

## 18. Chất lượng thông báo và tránh “mệt mỏi vì thông báo”

Nếu gửi thông báo cho mọi thay đổi chính tả, người dùng sẽ có xu hướng bỏ qua thông điệp thật sự quan trọng. Nếu không gửi gì cho thay đổi lớn, họ mất khả năng hiểu và kiểm soát. Cần cân bằng bằng **phân loại nội dung và kênh có lý do**.

### 18.1. Nguyên tắc biên tập

1. Đặt thay đổi tác động đến cá nhân ở đầu, không mở đầu bằng thông điệp quảng bá.
2. Dùng tiêu đề gợi đúng nội dung: “Chúng tôi thay đổi cách chia sẻ sự kiện ứng dụng” rõ hơn “Cập nhật dịch vụ”.
3. So sánh trước/sau bằng ngôn ngữ phổ thông.
4. Giữ nội dung ngắn vừa đủ, có link chi tiết và mục hỏi đáp.
5. Không dùng từ ngữ gây ép buộc, phủ định kép hoặc giấu nút thực hiện quyền.
6. Kiểm tra cách hiển thị trên màn hình nhỏ và bằng công nghệ hỗ trợ.
7. Bảo đảm thông báo tiếng Việt, bản dịch khác và chính sách đầy đủ không mâu thuẫn.

### 18.2. Một số chỉ số vận hành

- Tỷ lệ thay đổi về xử lý dữ liệu được sàng lọc trước triển khai.
- Số trường hợp **đã bật luồng nhưng chưa hoàn thành điều kiện thông báo/xử lý**.
- Tỷ lệ thông báo có bản mô tả trước/sau và người chịu trách nhiệm.
- Tỷ lệ kênh gửi/hiển thị đạt phạm vi đối tượng dự kiến.
- Số khiếu nại rằng nội dung không rõ hoặc cài đặt quyền không có tác dụng.
- Thời gian phát hiện và sửa chênh lệch giữa chính sách với hành vi SDK/API.
- Tỷ lệ thay đổi có bằng chứng kiểm thử dữ liệu thực tế và người phê duyệt.

Không dùng tỷ lệ người **bấm đồng ý** làm thước đo minh bạch. Mục tiêu không phải tối đa hóa sự chấp thuận mà là **quyết định có thông tin và đúng điều kiện pháp lý**.

## 19. Sáu tình huống thực hành

### Tình huống A — Đổi chính sách sau khi bắt đầu quảng cáo theo vị trí

Một ứng dụng thu địa chỉ giao hàng. Nhóm marketing đã gửi khu vực chính xác cho nền tảng quảng cáo trong một tháng rồi mới thêm đoạn “dùng dữ liệu để cá nhân hóa” vào chính sách.

**Phân tích:** Đây là mục đích xử lý và bên nhận khác; thay đổi văn bản muộn không giải quyết việc luồng đã chạy trước khi hoàn thành các điều kiện cần thiết. Cần xác định dữ liệu đã chuyển, thời gian, người bị ảnh hưởng, cơ sở/điều kiện xử lý và rủi ro.

**Hướng xử lý:** Đánh giá có cần dừng luồng, phối hợp bên nhận và xử lý dữ liệu cũ theo nghĩa vụ; kiểm tra biện pháp pháp lý/minh bạch và thông báo phù hợp; giới hạn trường hoặc sử dụng dữ liệu ít chi tiết hơn; lập cổng phát hành để ngăn tái diễn.

**Bài học:** Không thể dùng việc **công bố muộn** như bằng chứng đã đáp ứng một yêu cầu phải thực hiện trước xử lý.

### Tình huống B — Thay tên nhà cung cấp nhưng không đổi thực chất

Hệ thống đổi thương hiệu tên công cụ lưu trữ sau một thương vụ mua bán. Các luồng, bên chịu trách nhiệm, nơi xử lý và phạm vi truy cập được đội kỹ thuật báo là không đổi; nhóm nội dung muốn gửi thông báo khẩn cho tất cả khách.

**Phân tích:** Cần xác minh quan hệ pháp lý và hệ thống thực tế; thương vụ đổi tên có thể hoặc không kéo theo thay đổi controller, processor, bên nhận hoặc nơi xử lý. Nếu thật sự chỉ là sửa tên, mức ảnh hưởng có thể thấp hơn thay đổi mục đích.

**Hướng xử lý:** Đối chiếu hợp đồng, quyền truy cập, khu vực lưu và luồng dữ liệu; cập nhật catalog và thông báo cho đúng. Chọn kênh công bố theo nghĩa vụ và mức ảnh hưởng đã xác minh, không mặc định luôn phải gửi thông báo khẩn.

**Bài học:** Mức quan trọng đến từ **tác động thực tế và pháp lý**, không phải độ lớn của tin tức kinh doanh.

### Tình huống C — Kéo dài thời gian lưu log từ ngắn sang nhiều năm

Đội vận hành muốn giữ lịch sử truy cập chi tiết nhiều năm để đào tạo mô hình phát hiện gian lận. Trước đây thông báo chỉ mô tả log ngắn hạn để sửa lỗi.

**Phân tích:** Có thể thay đổi mục đích, thời hạn và nguy cơ liên kết hành vi, dù không thêm trường ở biểu mẫu. Cần kiểm tra nguồn log, loại dữ liệu, tính cần thiết, phương án tổng hợp, cơ sở xử lý, quyền và bên nhận mới.

**Hướng xử lý:** Sàng lọc rủi ro/PIA khi cần; giảm độ chi tiết; lập retention theo mục đích; đánh giá thông báo chủ động hoặc cơ chế khác theo luật áp dụng; kiểm thử không áp thay đổi lên dữ liệu lịch sử ngoài phạm vi được phép.

**Bài học:** **Thời hạn lưu** là nội dung thực chất của minh bạch, không chỉ là chi tiết cấu hình cơ sở dữ liệu.

### Tình huống D — Bật bảng thành tích công khai mặc định

Một nền tảng học tập chuyển hồ sơ từ riêng tư sang công khai tên thật và tiến độ học của mọi thành viên nhằm khuyến khích học tập. Nhà phát triển coi đây là tính năng giao diện, không sửa biểu mẫu thu thập.

**Phân tích:** Phạm vi người có thể tiếp cận và tác động đến cá nhân thay đổi đáng kể. Cần xác định mục đích công khai, dữ liệu thật sự cần, mặc định theo hướng bảo vệ quyền riêng tư, cơ sở xử lý, lựa chọn và thông báo phù hợp.

**Hướng xử lý:** Cân nhắc bảng thành tích theo tên hiển thị, nhóm lớp và lựa chọn phù hợp; không bật công khai trước khi đáp ứng điều kiện; giải thích rõ khi người dùng chọn công khai và cách quay lại chế độ riêng tư.

**Bài học:** Một thay đổi về **mặc định hiển thị** cũng có thể là thay đổi quyền riêng tư quan trọng.

### Tình huống E — Từ hệ thống quy tắc sang mô hình chấm điểm tự động

Một dịch vụ trước đây dùng các kiểm tra thủ công để hỗ trợ xét duyệt yêu cầu. Giờ đây mô hình tự động tạo điểm rủi ro từ lịch sử giao dịch và thông tin suy luận, rồi ảnh hưởng đến kết quả xét duyệt.

**Phân tích:** Cần phân biệt dữ liệu đầu vào, phép suy luận, mức độ tự động, hệ quả đối với cá nhân và những quyền hoặc yêu cầu thông tin riêng theo luật. Việc đổi công cụ kỹ thuật có thể ảnh hưởng đến cách một quyết định được đưa ra.

**Hướng xử lý:** Thực hiện đánh giá pháp lý/quyền riêng tư và PIA/DPIA khi cần; xác định vai trò con người, kiểm soát sai lệch, cơ chế khiếu nại/giải thích, minh bạch về sử dụng mô hình, quản lý dữ liệu dẫn xuất và thử nghiệm trước phát hành.

**Bài học:** “Chúng tôi dùng AI để cải tiến” không đủ làm lời giải thích cho một **thay đổi có thể ảnh hưởng trực tiếp đến cá nhân**.

### Tình huống F — Công bố thay đổi nhưng SDK đã kích hoạt ở bản thử nghiệm

Đội sản phẩm thông báo chức năng phân tích mới sẽ bật từ ngày dự kiến, nhưng cấu hình feature flag đã khiến SDK tự gửi ID thiết bị trong môi trường production một tuần trước. Bộ phận chính sách chỉ lưu ngày xuất bản, không có kiểm tra lưu lượng.

**Phân tích:** Ngày công bố trên website không chứng minh thứ tự xử lý thực tế. Cần xác minh SDK khởi tạo khi nào, dữ liệu gì đã gửi, phạm vi người bị ảnh hưởng và điều kiện áp dụng.

**Hướng xử lý:** Cấu hình chặn ở nguồn; kiểm tra startup, tag manager và event trước/sau thay đổi; rà soát dữ liệu đã chuyển, đánh giá nghĩa vụ liên quan; bổ sung kiểm thử tự động và điều kiện phê duyệt trước khi mở feature flag.

**Bài học:** **Công khai và kiểm soát kỹ thuật phải cùng một lịch trình**, không chỉ cùng một bản kế hoạch.

## 20. Bảng kiểm trước khi công khai thay đổi

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã mô tả rõ điều gì thay đổi so với hiện trạng chưa? | Diff trước/sau về mục đích, dữ liệu, bên nhận và quyền |
| Đã xác định nhóm người bị ảnh hưởng, gồm cả dữ liệu lịch sử chưa? | Phân tích phạm vi đối tượng từ bản đồ dữ liệu |
| Có mục đích hoặc cách sử dụng tiếp mới không? | Hồ sơ purpose limitation và cơ sở xử lý |
| Có trường, nguồn, SDK hoặc mức theo dõi mới không? | Data contract, schema và kiểm tra payload thực tế |
| Có nhà cung cấp, subprocessor hoặc vị trí xử lý mới không? | Danh mục recipient, hợp đồng và đánh giá chuyển |
| Có thay đổi thời hạn lưu, xóa hoặc phạm vi công khai không? | Retention schedule, mô tả tính năng và quy tắc truy cập |
| Có thay đổi về lập hồ sơ hoặc quyết định tự động không? | Mô tả xử lý, hệ quả, cơ chế quyền và sàng lọc tác động |
| Mức độ quan trọng đã được đánh giá có lý do chưa? | Hồ sơ phân loại và người chịu trách nhiệm |
| Có điều kiện phải đáp ứng trước triển khai không? | Kiểm tra pháp lý, nghĩa vụ minh bạch, lựa chọn hoặc PIA/DPIA |
| Thông điệp trả lời rõ trước/sau, tại sao và ai bị ảnh hưởng không? | Bản thông báo và đánh giá khả năng hiểu |
| Có ngày dự kiến và ngày xử lý thực tế rõ ràng không? | Lịch công bố, rollout, trạng thái feature flag |
| Kênh thông báo có tiếp cận được đối tượng liên quan không? | Kế hoạch kênh và bằng chứng triển khai phù hợp |
| Có thể tiếp cận bằng công nghệ hỗ trợ và ngôn ngữ cần thiết không? | Kiểm thử accessibility và bản dịch |
| Có tách việc được thông báo với sự đồng ý khi cần không? | UX, trạng thái lựa chọn và logic ở server |
| Có lưu các phiên bản và bằng chứng phù hợp không? | Archive chính sách, log gửi/hiển thị tối thiểu và phê duyệt |
| API, SDK, queue, job và bên nhận có tuân thủ điều kiện mới không? | Kiểm thử trước/sau, theo người và theo mục đích |
| Có khả năng rollback và xử lý dữ liệu đã phát sinh không? | Runbook, retention/xóa và phối hợp bên nhận |
| Có điểm liên hệ và quy trình thực hiện quyền của cá nhân không? | Chính sách, trợ giúp và kiểm thử yêu cầu |
| Có quy trình ứng phó riêng nếu thay đổi phát hiện sự cố không? | Quy trình an ninh/sự cố và đánh giá nghĩa vụ |
| Có chủ sở hữu và lịch rà soát sau phát hành không? | Người phê duyệt, trạng thái xác minh và mốc kiểm tra |

## 21. Những nhầm lẫn thường gặp

**“Đổi ngày cập nhật chính sách là đủ.”** Không đủ nếu thay đổi tác động thực chất đến mục đích, bên nhận, dữ liệu hoặc quyền và nghĩa vụ áp dụng đòi hỏi cách cung cấp thông tin khác.

**“Chỉ những thay đổi thu thêm dữ liệu mới quan trọng.”** Sai. Dùng lại dữ liệu cũ, kéo dài retention, thay đổi công khai hoặc quyết định tự động đều có thể quan trọng.

**“Nếu đã ghi trong điều khoản, việc tiếp tục sử dụng dịch vụ đồng nghĩa người dùng đồng ý mọi thay đổi.”** Không tự động. Cần phân tích điều kiện về sự đồng ý hoặc cơ sở xử lý theo luật; im lặng không thay thế hành động khẳng định khi được yêu cầu.

**“Thông báo thay đổi và xin sự đồng ý là một.”** Không. Cung cấp thông tin và xác lập cơ sở/điều kiện xử lý là những việc có thể liên quan nhưng không đồng nhất.

**“Gửi email là đủ, không cần biết người nào thực sự bị ảnh hưởng.”** Thông báo cần hướng đúng đối tượng, đồng thời xem nghĩa vụ áp dụng cho những người không có kênh email còn hiệu lực.

**“Bên nhận chưa đổi thì không cần thông báo.”** Mục đích, loại dữ liệu, tần suất hoặc khả năng suy luận có thể đã đổi dù nhà cung cấp không đổi.

**“Đã thông báo nên có thể bật SDK trước ngày hiệu lực.”** Không thể suy như vậy. Điều kiện xử lý phải được đáp ứng đúng thời điểm và phải kiểm chứng bằng hành vi thực tế.

**“Ghi thay đổi càng mơ hồ thì càng ít rủi ro.”** Cách viết chung chung khiến người liên quan khó hiểu và tổ chức khó đối chiếu với dữ liệu thực tế.

**“Một thay đổi tốt cho quyền riêng tư thì không cần kiểm tra gì.”** Giảm dữ liệu có thể là cải thiện đáng kể, nhưng vẫn cần xác minh lời hứa về xóa, bản sao và phạm vi quyền.

**“Thông báo sự cố có thể thay bằng một bài đăng cập nhật chính sách.”** Sai. Sự cố có quy trình đánh giá và nghĩa vụ thông báo riêng theo luật áp dụng.

**“Chỉ cần có bản chính sách hiện hành, không cần lịch sử phiên bản.”** Thiếu lịch sử khiến khó chứng minh người liên quan đã được cung cấp thông tin nào tại thời điểm xử lý.

**“Công khai thay đổi là trách nhiệm riêng của nhóm viết nội dung.”** Kỹ thuật, sản phẩm, quyền riêng tư, pháp lý, an ninh và quản trị nhà cung cấp đều có thông tin cần thiết để công bố đúng.

## 22. Câu hỏi tự kiểm tra

1. Một ứng dụng đổi nhà cung cấp analytics và SDK mới thu thêm ID thiết bị. Vì sao không thể coi đây là thay đổi tên công cụ đơn thuần?
2. Một chính sách được sửa câu chữ cho dễ hiểu nhưng cách xử lý dữ liệu không thay đổi. Có cần gửi thông báo khẩn cho tất cả người dùng không? Bạn sẽ xác minh điều gì trước khi kết luận?
3. Tổ chức muốn dùng hội thoại hỗ trợ để huấn luyện mô hình. Việc chỉ thêm một dòng vào chính sách có giải quyết được yêu cầu về mục đích và cơ sở xử lý không?
4. Sự khác nhau giữa ngày triển khai mã, ngày công bố và ngày hoạt động xử lý mới bắt đầu là gì?
5. Người dùng từ chối một mục đích tùy chọn. Vì sao một email thông báo chính sách mới không tự cấp quyền bật lại mục đích đó?
6. Khi kéo dài hạn lưu log định danh, nội dung “trước/sau” nên bao gồm những thông tin nào?
7. Một nền tảng chuyển hồ sơ học tập từ riêng tư sang công khai mặc định. Nhóm nào bị ảnh hưởng và những quyền/kiểm soát nào cần xem xét?
8. Nếu thông báo đã gửi nhưng SDK vẫn thu dữ liệu sớm, hồ sơ phiên bản và kiểm thử nào giúp phát hiện chênh lệch?
9. Khi xảy ra sự cố gửi nhầm tệp khách hàng, vì sao không nên thay thế quy trình ứng phó sự cố bằng cập nhật thông báo quyền riêng tư?
10. Một công ty chỉ liên hệ người dùng còn hoạt động, nhưng dữ liệu cũ của tài khoản đã đóng cũng sẽ được dùng cho mục đích mới. Kế hoạch thông báo đã đầy đủ chưa?

**Cách tự phân tích:** Đi theo chuỗi **thay đổi thực tế → dữ liệu/mục đích/bên nhận → người bị ảnh hưởng → điều kiện pháp lý và rủi ro → nội dung trước/sau → thời điểm/kênh → lựa chọn và quyền → kiểm thử kỹ thuật → bằng chứng và rà soát**. Nếu thiếu dữ kiện, ghi rõ cần xác minh, không suy rằng một hành động công bố đã đáp ứng toàn bộ nghĩa vụ.

## Kết luận

**Công khai thay đổi quan trọng** là một phần thiết yếu của minh bạch và trách nhiệm giải trình trong bảo vệ dữ liệu cá nhân. Khi mục đích, dữ liệu, người nhận, thời hạn lưu, mặc định chia sẻ hoặc cách ra quyết định thay đổi, tổ chức cần đánh giá tác động đối với cá nhân và cung cấp thông tin **rõ ràng, đúng đối tượng, đúng thời điểm và đúng với hoạt động xử lý thực tế**.

Không thể biến mọi mục đích mới thành hợp lệ chỉ bằng sửa chính sách. Tổ chức cần kết hợp **đánh giá cơ sở xử lý, giảm dữ liệu, thông báo và lựa chọn phù hợp, kiểm soát chia sẻ, quyền của chủ thể dữ liệu, lưu giữ và xóa, quản lý phiên bản, thử nghiệm API/SDK và PIA/DPIA khi cần**. Khi việc công bố được gắn với quy trình phê duyệt và cổng phát hành kỹ thuật, **Privacy by Design** giúp người dùng hiểu và kiểm soát những thay đổi liên quan đến dữ liệu của họ xuyên suốt vòng đời dữ liệu cá nhân.
