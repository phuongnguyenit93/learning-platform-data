# Privacy notice là gì?

> **Chương:** Thông báo quyền riêng tư  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — học cách bảo vệ quyền riêng tư từ khi xác định mục đích xử lý dữ liệu cá nhân đến giảm thu thập, minh bạch, thực hiện quyền, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài này tập trung vào **privacy notice** như một công cụ giúp cá nhân hiểu hoạt động xử lý dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **privacy notice (thông báo quyền riêng tư)** là gì, nó dành cho ai và tại sao không chỉ là một đoạn văn bản pháp lý.
2. Phân biệt thông báo quyền riêng tư với **chính sách quyền riêng tư, điều khoản dịch vụ, thông báo cookie, yêu cầu đồng ý** và các điều khiển về quyền riêng tư.
3. Xác định những thông tin cần làm rõ về **bên xử lý, loại dữ liệu, nguồn, mục đích, điều kiện xử lý, người nhận, thời hạn lưu và quyền của cá nhân**.
4. Thiết kế thông báo theo **nhiều lớp và theo ngữ cảnh** để người dùng biết điều gì xảy ra trước hoặc tại thời điểm tương ứng, không phải dò tìm trong tài liệu quá dài.
5. Liên kết từng câu trong thông báo với **luồng dữ liệu và hành vi hệ thống thực tế**, bao gồm SDK, log, cache, queue, công cụ phân tích, bên thứ ba và kết quả suy luận.
6. Phát hiện những thông báo mơ hồ, thiếu căn cứ, lỗi thời hoặc dễ khiến người dùng hiểu nhầm; đề xuất cách sửa và kiểm tra trước phát hành.

## 1. Tình huống mở đầu: người học biết điều gì về dữ liệu của mình?

Một nền tảng học trực tuyến yêu cầu người học nhập email, tạo tài khoản rồi mở bài học. Hệ thống đồng thời ghi nhận tiến độ, thời điểm hoạt động và một số sự kiện ứng dụng. Nhóm sản phẩm muốn dùng dữ liệu để:

- Lưu bài đang học để người dùng tiếp tục ở lần đăng nhập sau.
- Gửi thông báo về khóa học đã đăng ký.
- Đếm số lượt hoàn thành bài học để cải thiện nội dung.
- Đề xuất bài tiếp theo dựa trên tiến độ hoặc hành vi.
- Có thể kết nối công cụ gửi email và phân tích do nhà cung cấp khác vận hành.

Người học nhìn thấy một dòng nhỏ ở cuối trang: **“Bằng cách sử dụng nền tảng, bạn đồng ý với chính sách quyền riêng tư.”** Khi nhấp vào liên kết, họ gặp một trang dài với câu “Chúng tôi thu thập thông tin để nâng cao dịch vụ.”

Thông tin này chưa giúp họ hiểu được:

- **Dữ liệu nào** do họ trực tiếp cung cấp và dữ liệu nào hệ thống tự quan sát?
- **Mục đích nào** cần dữ liệu để vận hành chức năng, mục đích nào là tùy chọn hoặc cần điều kiện khác?
- **Ai** có thể nhận dữ liệu, kể cả nhà cung cấp email hoặc phân tích?
- Dữ liệu được **giữ bao lâu**, được kết hợp hoặc suy luận thành thông tin mới không?
- Người học có thể **xem, sửa, thay đổi lựa chọn hoặc yêu cầu xử lý dữ liệu** theo cách nào?

Một privacy notice hữu ích phải giải quyết khoảng trống đó. Nó cần mô tả đúng hoạt động xử lý, đúng người đọc, tại thời điểm họ cần hiểu, bằng ngôn ngữ có thể sử dụng để đưa ra lựa chọn.

## 2. Định nghĩa privacy notice

**Privacy notice** là thông tin mà tổ chức cung cấp cho cá nhân về cách dữ liệu cá nhân liên quan đến họ được **thu thập, sử dụng, lưu giữ, chia sẻ và xử lý trong một bối cảnh xác định**, cùng các quyền hoặc lựa chọn có thể áp dụng.

Thông báo giúp cá nhân trả lời những câu hỏi thực tế:

> “Ai đang xử lý dữ liệu về tôi, xử lý loại nào, vì sao, dữ liệu đi đâu, tồn tại bao lâu và tôi có thể làm gì?”

Nó có thể là:

- Một trang thông báo quyền riêng tư tổng thể, truy cập công khai.
- Một phần thông báo ngắn tại biểu mẫu đăng ký hoặc trước khi bật tính năng.
- Một bảng giải thích ngắn trong cài đặt quyền riêng tư.
- Thông báo theo ngữ cảnh trước khi thu thập vị trí, ảnh, âm thanh hoặc dữ liệu khác.
- Một thông báo cập nhật khi hoạt động xử lý thay đổi đáng kể.
- Một phiên bản phù hợp cho nhóm người dùng có nhu cầu tiếp cận hoặc độ tuổi khác nhau, nếu cần.

Hình thức không quyết định chất lượng. Một trang rất dài có thể thiếu minh bạch nếu câu chữ quá chung chung; ngược lại, một thông báo ngắn tại đúng thời điểm có thể rất hữu ích, nhưng **không nhất thiết thay thế** toàn bộ thông tin phải cung cấp theo quy định áp dụng.

### 2.1. Thông báo không phải giấy phép xử lý dữ liệu

Công bố cách thu thập dữ liệu **không tự động làm cho mọi hoạt động xử lý trở nên hợp lệ**. Tổ chức vẫn phải xác định mục đích, tính cần thiết, cơ sở hoặc điều kiện xử lý, nghĩa vụ bảo vệ và quyền của chủ thể dữ liệu theo pháp luật áp dụng.

Ví dụ, viết “chúng tôi dùng dữ liệu để quảng cáo cho các đối tác” không tự chứng minh rằng mục đích, điều kiện, cách chia sẻ hoặc lựa chọn của người dùng đã được đáp ứng. **Minh bạch là một yêu cầu quan trọng, nhưng không thay thế các yêu cầu khác.**

### 2.2. Đối tượng đọc có thể không phải người đã nhập dữ liệu

Thông báo cần tính đến những người có dữ liệu nhưng không trực tiếp tạo tài khoản, như người được nhắc đến trong yêu cầu hỗ trợ, người liên hệ khẩn cấp, người xuất hiện trong ảnh tải lên hoặc người tham gia một sự kiện được ghi nhận. Thời điểm, kênh thông tin và ngoại lệ có thể khác tùy cách dữ liệu được thu thập và quy định áp dụng.

## 3. Phân biệt các tài liệu và điều khiển thường gặp

Trong sản phẩm, nhiều khái niệm liên quan được đặt cạnh nhau nhưng không có cùng chức năng.

| Thành phần | Chức năng chính | Ví dụ và giới hạn |
| --- | --- | --- |
| **Privacy notice** | Thông tin cho cá nhân về hoạt động xử lý dữ liệu và quyền/lựa chọn | Giải thích email dùng tạo tài khoản, tiến độ được lưu và có bên gửi thông báo |
| **Privacy policy** | Có thể là tài liệu công khai mô tả thực tiễn xử lý hoặc tài liệu nội bộ quy định cách tổ chức quản trị quyền riêng tư; nghĩa tùy ngữ cảnh | Một trang “Chính sách quyền riêng tư” có thể đồng thời là privacy notice, nhưng tên gọi không chứng minh nội dung đã đầy đủ |
| **Terms of service** | Quy định quan hệ, điều kiện sử dụng dịch vụ và nghĩa vụ hợp đồng | Không nên dùng điều khoản chung để che khuất thông tin xử lý dữ liệu cần được giải thích |
| **Cookie/tracking notice** | Thông tin về cookie, SDK, định danh hoặc công nghệ theo dõi thuộc phạm vi | Chỉ nói về cookie không bao phủ mọi hoạt động xử lý như hồ sơ, log và dữ liệu suy luận |
| **Consent request** | Đề nghị cá nhân thể hiện sự đồng ý khi hoạt động dựa trên cơ sở này và đáp ứng điều kiện liên quan | Không đồng nghĩa mọi hoạt động đều dùng sự đồng ý; việc thông báo không tự tạo ra đồng ý |
| **Privacy settings** | Cho cá nhân lựa chọn hoặc điều chỉnh một số hoạt động phù hợp | Nút tắt cá nhân hóa phải tác động đến pipeline thực tế, không chỉ thay đổi giao diện |
| **Internal privacy standard** | Hướng dẫn cho nhân viên và kỹ thuật về trách nhiệm, dữ liệu, lưu giữ, bảo mật | Không thay thế thông tin phải cung cấp cho cá nhân |

Một tổ chức có thể gọi trang công khai là “Privacy Policy”, “Thông báo bảo vệ dữ liệu” hoặc tên khác. Hãy đánh giá **nội dung, người nhận và cách sử dụng**, không kết luận từ nhan đề.

### 3.1. Privacy notice và consent là hai việc khác nhau

**Thông báo** nhằm giúp người dùng biết và hiểu cách dữ liệu được xử lý. **Sự đồng ý**, khi là cơ sở xử lý được áp dụng, phải đáp ứng các điều kiện riêng về tính hợp lệ và phạm vi, cùng cách quản lý lựa chọn và rút lại nếu liên quan.

Ba trường hợp minh họa:

1. Nền tảng lưu trạng thái đăng nhập để cung cấp phiên sử dụng: vẫn cần xem xét minh bạch và các nghĩa vụ tương ứng; không thể mặc định mọi hoạt động như vậy nhất thiết phải dùng cùng một cơ sở đồng ý.
2. Nền tảng muốn dùng dữ liệu cho tính năng tùy chọn cần sự đồng ý theo quy định áp dụng: thông báo giải thích mục đích, còn cơ chế xin đồng ý và ghi nhận lựa chọn phải được thiết kế riêng.
3. Người dùng nhấn “Đã hiểu” để đóng hộp thông báo: thao tác này **không tự chứng minh** họ đã đồng ý hợp lệ với bất kỳ mục đích nào.

Không nên đặt một nút “Tôi chấp nhận tất cả” rồi coi đó vừa là thông báo, vừa là sự đồng ý không giới hạn, vừa là bằng chứng tuân thủ mọi quy định.

## 4. Tại sao privacy notice quan trọng với cá nhân và hệ thống?

### 4.1. Giúp cá nhân dự đoán cách dữ liệu về mình được sử dụng

Một người có thể chấp nhận cung cấp email để nhận thông tin đăng nhập, nhưng không dự đoán rằng lịch sử học sẽ được dùng để đánh giá hành vi hoặc chuyển cho bên quảng cáo. Thông báo rõ làm giảm sự bất ngờ và cho phép người dùng hiểu những hệ quả liên quan.

### 4.2. Hỗ trợ khả năng lựa chọn và thực hiện quyền

Thông tin về kênh truy cập, sửa dữ liệu, cập nhật lựa chọn, hỏi đáp hoặc gửi yêu cầu xử lý dữ liệu giúp cá nhân có đường hành động cụ thể. Chỉ liệt kê tên các quyền mà không giải thích **thực hiện ở đâu** có thể gây khó khăn thực tế.

### 4.3. Tạo áp lực tích cực lên thiết kế

Nếu đội sản phẩm không thể viết được câu “chúng tôi cần trường này để làm gì”, đây là tín hiệu cần xem xét lại việc thu thập. Nếu không biết dữ liệu đi tới đâu, đây là tín hiệu thiếu data mapping. Nếu không thể diễn đạt thời gian lưu, cần rà soát chính sách retention và các bản sao.

Vì vậy, việc soạn privacy notice không nên chỉ giao cho đội nội dung ở cuối dự án. Nó có thể giúp phát hiện vấn đề về **Privacy by Design**, giới hạn mục đích, tối thiểu hóa và quản trị vòng đời.

## 5. Privacy notice cần làm rõ những gì?

Danh mục thông tin bắt buộc phụ thuộc vào pháp luật áp dụng, loại hoạt động, nguồn dữ liệu và các ngoại lệ. Bảng dưới đây là **khung thiết kế và rà soát**, không phải danh sách pháp lý có thể áp dụng giống nhau ở mọi nơi.

| Nhóm thông tin | Câu hỏi cần trả lời | Ví dụ trong nền tảng học |
| --- | --- | --- |
| **Bên xử lý và liên hệ** | Tổ chức/đơn vị nào chịu trách nhiệm về hoạt động, liên hệ ở đâu? | Đơn vị vận hành nền tảng, kênh liên hệ về quyền riêng tư |
| **Phạm vi người và dữ liệu** | Dữ liệu liên quan đến ai, thuộc loại gì, được thu từ đâu? | Email người học, tiến độ, sự kiện đăng nhập, dữ liệu được suy luận |
| **Mục đích xử lý** | Từng nhóm thông tin dùng vào công việc cụ thể nào? | Tạo tài khoản, lưu tiến độ, bảo vệ tài khoản, phân tích bài học |
| **Cơ sở hoặc điều kiện xử lý** | Hoạt động được phép dựa vào căn cứ và điều kiện nào theo luật áp dụng? | Được thẩm định riêng cho từng mục đích, không tự suy từ checkbox |
| **Tính cần thiết và lựa chọn** | Trường nào bắt buộc, tùy chọn; điều gì xảy ra nếu không cung cấp? | Không có email thì có tạo tài khoản theo phương thức này được không? |
| **Người nhận và chia sẻ** | Ai có thể nhận, xử lý tiếp hoặc truy cập dữ liệu? | Dịch vụ gửi email, lưu trữ, nhóm hỗ trợ, nhà cung cấp phân tích |
| **Chuyển dữ liệu** | Có hoạt động chuyển hoặc xử lý ở địa điểm khác cần giải thích không? | Đánh giá vị trí xử lý và các bên nhận theo quy định liên quan |
| **Lưu giữ** | Dữ liệu được giữ đến khi nào, theo thời hạn hoặc tiêu chí gì? | Tiến độ theo nhu cầu chức năng; log bảo mật có chính sách riêng |
| **Quyền của cá nhân** | Có những quyền nào, thực hiện thế nào, điều kiện/ngoại lệ ra sao? | Xem/sửa hồ sơ, liên hệ yêu cầu xử lý dữ liệu |
| **Suy luận và tự động hóa** | Có tạo hồ sơ, dự đoán hoặc quyết định ảnh hưởng đến cá nhân không? | Đề xuất bài học từ tiến độ; trường hợp đánh giá rủi ro bỏ học cần xem xét riêng |
| **Thay đổi thông báo** | Phiên bản nào đang áp dụng; thông tin mới được cung cấp ra sao? | Hiển thị ngày cập nhật và cách thông tin khi thêm SDK/mục đích |

**Chú ý:** không phải mọi dịch vụ đều có tất cả hoạt động trong cột ví dụ. Chỉ mô tả những gì hệ thống **thực sự xử lý hoặc dự kiến xử lý một cách đã được giải thích rõ**, tránh sao chép bảng này thành cam kết sai.

### 5.1. Mục đích nên được chia theo hoạt động, không gộp vào câu mơ hồ

“Để cải thiện trải nghiệm” có thể che khuất các hoạt động rất khác nhau. Ví dụ:

| Cách diễn đạt mơ hồ | Cách mô tả cụ thể hơn |
| --- | --- |
| “Chúng tôi thu thập thông tin nhằm nâng cao dịch vụ.” | “Chúng tôi ghi nhận bài học đã hoàn thành để lưu tiến độ và giúp bạn tiếp tục học.” |
| “Chúng tôi sử dụng dữ liệu phân tích.” | “Chúng tôi tính số lượt bắt đầu và hoàn thành theo bài để nhận biết nội dung cần cải thiện.” |
| “Chúng tôi cá nhân hóa trải nghiệm.” | “Khi tính năng gợi ý được sử dụng, hệ thống có thể dựa trên tiến độ để đề xuất bài ôn tập tiếp theo.” |
| “Chúng tôi xử lý thông tin để bảo mật.” | “Hệ thống ghi nhận các dấu hiệu đăng nhập cần thiết để phát hiện truy cập bất thường.” |

Các câu được viết lại chỉ là **ví dụ về cách giải thích**; nội dung thật phải kiểm tra lại mức dữ liệu, lựa chọn, cơ sở xử lý và luồng chia sẻ của từng hệ thống.

### 5.2. Nêu nguồn dữ liệu: cung cấp, quan sát và suy luận

Cá nhân thường nhận ra trường mình trực tiếp nhập, nhưng có thể không biết hệ thống quan sát sự kiện hoặc suy luận ra kết luận mới.

| Nguồn | Ví dụ | Điều cần giải thích |
| --- | --- | --- |
| **Do cá nhân cung cấp** | Email, tên hiển thị, mục tiêu học | Tại sao cần nhập, có bắt buộc không, sửa thế nào? |
| **Hệ thống quan sát** | Lượt hoàn thành, thời điểm hoạt động, mã phiên, log đăng nhập | Hành vi gì được ghi nhận, mức chi tiết và mục đích? |
| **Hệ thống suy luận** | Chủ đề có thể cần ôn tập, gợi ý bài kế tiếp | Suy luận dựa vào tín hiệu nào ở mức đủ hiểu, kết quả được sử dụng thế nào? |
| **Nhận từ bên khác** | Tình trạng thanh toán từ nhà cung cấp, thông tin nhập qua tích hợp | Nguồn nào cung cấp, dữ liệu nào và lý do nhận? |

Không mặc định một mã tài khoản hoặc dữ liệu đã bỏ tên là ẩn danh. Khả năng nhận diện gián tiếp phải được đánh giá theo bối cảnh.

## 6. Thời điểm nào nên hiển thị privacy notice?

Một thông báo chỉ xuất hiện sau khi dữ liệu đã được dùng theo cách cá nhân không biết có thể làm giảm giá trị minh bạch. Thời điểm và hình thức cung cấp thông tin **phải đối chiếu với quy định áp dụng**; về mặt thiết kế, có thể dùng các điểm chạm phù hợp với hành trình người dùng.

| Điểm chạm | Thông tin theo ngữ cảnh có thể cần | Hành động thiết kế |
| --- | --- | --- |
| **Đăng ký tài khoản** | Email, trường bắt buộc/tùy chọn, mục đích tạo tài khoản | Giải thích gần biểu mẫu, liên kết tới thông tin đầy đủ |
| **Bật tính năng mới** | Dữ liệu bổ sung và mục đích của tính năng | Hiển thị trước khi bật/thu thập theo yêu cầu áp dụng |
| **Xin quyền thiết bị** | Vị trí, ảnh, camera, microphone | Giải thích bằng ngôn ngữ sản phẩm trước hoặc cùng điểm hệ điều hành xin quyền |
| **Bật phân tích tùy chọn** | Sự kiện/định danh được ghi nhận và lựa chọn liên quan | Trình bày mục đích và điều khiển phù hợp, không gộp với chức năng thiết yếu |
| **Chia sẻ cho người khác** | Dữ liệu và đối tượng sẽ được xem | Thể hiện phạm vi và hậu quả trước thao tác công khai |
| **Khi mục đích thay đổi** | Dữ liệu cũ sẽ được xử lý tiếp vì việc gì | Đánh giá điều kiện áp dụng, cập nhật thông tin và lựa chọn khi cần |
| **Khi thực hiện quyền** | Cách xác minh, phạm vi xử lý, ngoại lệ và kết quả | Hướng dẫn hành động và kênh liên hệ dễ tìm |

### 6.1. Thông báo ngay tại điểm thu thập

Giả sử biểu mẫu cần email. Một mô tả đơn giản, có thể đọc trước khi gửi:

> **Email:** dùng để tạo tài khoản và gửi thông tin cần thiết về khóa học. Tìm hiểu thêm cách dữ liệu được xử lý trong [Thông báo quyền riêng tư](#).

Liên kết giả trong ví dụ cần được thay bằng liên kết thật khi triển khai. Tuyên bố về việc email **chỉ** dùng cho những mục đích trên sẽ sai nếu ứng dụng còn dùng email để tiếp thị hoặc chia sẻ vào những hệ thống không được mô tả.

### 6.2. Trực tiếp và gián tiếp thu thập

Khi người dùng gửi thông tin qua biểu mẫu, tổ chức có một điểm chạm rõ ràng để thông báo. Khi dữ liệu được nhận gián tiếp từ đối tác hoặc phát sinh qua quan sát, việc xác định đối tượng, kênh và thời điểm thông báo có thể phức tạp hơn. Nên lập bản đồ nguồn dữ liệu và đánh giá yêu cầu áp dụng thay vì mặc định “không gặp người dùng nên không cần thông báo”.

### 6.3. Thông báo sau thay đổi có thay thế nghĩa vụ trước đó không?

Không nên xem việc đăng một bản cập nhật lên website là đủ trong mọi hoàn cảnh. Có thể cần xem xét mức độ thay đổi, yêu cầu thông tin, điều kiện xử lý mới và việc người dùng cần lựa chọn trước khi tiếp tục. **Một bản cập nhật nội dung không tự hợp thức hóa hoạt động xử lý mới**.

## 7. Layered privacy notice: thông báo nhiều lớp

Thông báo nhiều lớp là cách tổ chức thông tin thành mức **ngắn, dễ thấy và theo ngữ cảnh** và mức **đầy đủ, dễ truy cập khi cần**.

### 7.1. Mô hình ba lớp minh họa

| Lớp | Mục đích | Nội dung điển hình |
| --- | --- | --- |
| **Lớp 1 — tại thời điểm thao tác** | Trả lời điều quan trọng nhất lúc người dùng ra quyết định | Thu gì, dùng để làm gì, trường bắt buộc/tùy chọn, liên kết giải thích thêm |
| **Lớp 2 — theo chức năng hoặc nhóm mục đích** | Diễn giải có hệ thống để người dùng tìm đúng phần | Hồ sơ, tiến độ, thông báo, analytics, gợi ý, chia sẻ và lựa chọn liên quan |
| **Lớp 3 — thông báo đầy đủ** | Cung cấp nội dung chi tiết cần thiết theo quy định | Bên chịu trách nhiệm, các mục đích/cơ sở, người nhận, lưu giữ, quyền, liên hệ, chuyển dữ liệu khi liên quan |

Không nhất thiết mọi sản phẩm phải triển khai chính xác ba lớp. Nguyên tắc là **thông tin quan trọng không bị chôn trong tài liệu**, còn thông tin chi tiết cần thiết vẫn có thể tra cứu.

~~~~mermaid
flowchart TD
    A[Người dùng chuẩn bị thao tác] --> B[Lớp 1: giải thích ngắn tại điểm chạm]
    B --> C[Lựa chọn / tiếp tục theo điều kiện áp dụng]
    B --> D[Lớp 2: chi tiết theo tính năng, mục đích]
    D --> E[Lớp 3: thông báo đầy đủ]
    E --> F[Hướng dẫn quyền và liên hệ]
    F --> G[Quy trình tiếp nhận và xử lý]
~~~~

### 7.2. Ví dụ: tính năng gợi ý bài học

**Lớp 1 — trước khi dùng chức năng (mẫu minh họa):**

> **Gợi ý bài tiếp theo:** khi tính năng hoạt động, nền tảng có thể dùng tiến độ học của bạn để đề xuất nội dung ôn tập. Xem cách gợi ý được tạo và các lựa chọn liên quan tại phần Quyền riêng tư của tính năng.

**Lớp 2 — giải thích trong màn hình thông tin tính năng:**

> Dữ liệu được xem xét có thể gồm các bài đã hoàn thành và mục tiêu học mà bạn chọn. Hệ thống tạo gợi ý cho tài khoản của bạn; đây không phải kết luận chắc chắn về năng lực. Thông tin về nhà cung cấp, cách quản lý lựa chọn và thời gian lưu được mô tả trong thông báo đầy đủ, theo triển khai thực tế.

**Lớp 3 — thông báo đầy đủ:** ghi cụ thể danh mục dữ liệu, mục đích, cơ sở xử lý/điều kiện, bên nhận, thời hạn hoặc tiêu chí lưu, quyền và kênh liên hệ đã xác minh.

**Lưu ý:** các đoạn trên là bài tập viết thông báo, không phải bản đã được phê duyệt cho một hệ thống thật. Nếu dữ liệu còn được dùng để chấm điểm rủi ro bỏ học hoặc tiếp thị, cần mô tả đúng các hoạt động bổ sung đó.

## 8. Ngôn ngữ minh bạch: cụ thể, đúng, dễ hiểu

Người đọc không phải lúc nào cũng là chuyên gia kỹ thuật hoặc pháp lý. Một câu chính xác về mặt thuật ngữ vẫn có thể vô dụng nếu họ không hiểu hậu quả thực tế.

### 8.1. Nguyên tắc diễn đạt

1. **Nói rõ hành động:** “ghi nhận bài đã hoàn thành” thay vì “xử lý dữ liệu để tối ưu hóa”.
2. **Nêu mục đích cụ thể:** “lưu tiến độ học” thay vì “cải thiện trải nghiệm” nếu đây là mục đích thật.
3. **Không dùng từ tuyệt đối thiếu bằng chứng:** “luôn luôn”, “không bao giờ”, “100%”, “xóa vĩnh viễn ngay”.
4. **Tránh ngôn ngữ đổ trách nhiệm:** “bạn phải tự chịu mọi hậu quả nếu dùng sản phẩm” không thay thế trách nhiệm tổ chức.
5. **Đừng đồng nhất mật mã với ẩn danh:** mã hóa dữ liệu không có nghĩa dữ liệu không thể liên kết với một người.
6. **Giải thích điều cần làm:** đường dẫn mở cài đặt, cách liên hệ hoặc nơi thực hiện yêu cầu.
7. **Trình bày thành phần dễ đọc:** tiêu đề, câu ngắn, bảng khi hữu ích; hỗ trợ đọc trên điện thoại và công nghệ trợ năng.
8. **Giữ nhất quán với hệ thống:** không viết “tắt theo dõi” nếu SDK vẫn tiếp tục ghi sự kiện thuộc phạm vi đã nêu.

### 8.2. Ví dụ viết lại

| Câu mơ hồ hoặc gây hiểu nhầm | Cách viết rõ hơn để tiếp tục thẩm định |
| --- | --- |
| “Chúng tôi thu thập tất cả thông tin cần thiết.” | “Chúng tôi yêu cầu email để tạo tài khoản; một số thông tin bổ sung là tùy chọn và có mục đích riêng.” |
| “Chúng tôi có thể chia sẻ với đối tác tin cậy.” | “Đơn vị cung cấp dịch vụ gửi email có thể nhận địa chỉ nhận và nội dung thông báo cần gửi; phạm vi thực tế được xác định theo hệ thống.” |
| “Chúng tôi không lưu dữ liệu cá nhân.” | “Hệ thống có lưu dữ liệu tài khoản và tiến độ; thời hạn được quy định theo từng mục đích.” |
| “Dữ liệu được ẩn danh hoàn toàn.” | “Báo cáo phục vụ nội dung được tổng hợp; khả năng nhận diện lại được đánh giá theo nhóm và bối cảnh.” |
| “Bạn có toàn quyền kiểm soát dữ liệu.” | “Bạn có thể xem hoặc chỉnh sửa một số thông tin trong hồ sơ và gửi yêu cầu về dữ liệu qua kênh hỗ trợ, theo quyền và điều kiện áp dụng.” |

Các phương án ở cột hai **chỉ đúng nếu thực tế vận hành phù hợp**. Khi chưa biết chắc, hãy đánh dấu cần xác minh thay vì đưa một lời hứa mới.

### 8.3. Trải nghiệm không được đánh lừa lựa chọn

Thông báo có thể dễ đọc nhưng vẫn gây hiểu nhầm nếu:

- Nút chấp nhận nổi bật, còn lựa chọn khác bị che hoặc có lời mô tả gây áp lực.
- Các mục đích không liên quan bị gộp trong một thao tác duy nhất dù cần lựa chọn riêng.
- Chọn “Từ chối” nhưng hệ thống vẫn xử lý cùng dữ liệu ở các SDK.
- Người dùng chỉ thấy giải thích quan trọng sau khi đã hoàn thành thao tác.
- Tắt một tính năng khó hơn nhiều so với bật nó, dù tổ chức đã hứa khả năng lựa chọn thuận tiện.

Thiết kế cần dựa trên điều kiện pháp lý và nghiệp vụ cụ thể. Không tự suy ra rằng mọi nút đều phải giống nhau trong mọi trường hợp; điều cần tránh là **làm sai lệch khả năng hiểu và lựa chọn thực chất**.

## 9. Privacy notice phải bắt nguồn từ bản đồ dữ liệu

Không thể soạn chính xác một thông báo chỉ từ danh sách trường trong màn hình đăng ký. Nền tảng còn ghi nhận telemetry, nhật ký, sự kiện trong queue, báo cáo, cache và dữ liệu tại bên thứ ba.

### 9.1. Từ hành trình dữ liệu đến nội dung thông báo

~~~~mermaid
flowchart LR
    U[Người dùng] --> UI[Ứng dụng / biểu mẫu]
    UI --> DB[(Hồ sơ và tiến độ)]
    UI --> SDK[Telemetry / SDK]
    DB --> Q[(Event queue)]
    Q --> N[Dịch vụ thông báo]
    Q --> AN[Phân tích / suy luận]
    AN --> DS[(Kho phân tích)]
    DB --> CA[(Cache / bản sao)]
    N --> EXT[Đối tác gửi thông báo]
    UI -. Nhật ký .-> LOG[(Log / giám sát)]
    SDK --> DS
    DB --> MAP[Data inventory]
    SDK --> MAP
    Q --> MAP
    DS --> MAP
    CA --> MAP
    LOG --> MAP
    EXT --> MAP
    MAP --> PN[Privacy notice phản ánh hoạt động thật]
~~~~

Sơ đồ là ví dụ có tính khái niệm. Trong hệ thống thật, mỗi nhánh có thể xuất hiện thêm công cụ, nhà cung cấp, bản sao hoặc vùng xử lý. Bản đồ dữ liệu dùng để xác minh **câu chữ có phù hợp với luồng đang chạy không**.

### 9.2. Bảng ánh xạ mục đích sang thông báo

| Hoạt động | Dữ liệu | Bên truy cập/nhận | Thời hạn hoặc tiêu chí lưu | Cần hiện ở đâu? |
| --- | --- | --- | --- | --- |
| Tạo tài khoản | Email, mã tài khoản, thuộc tính cần thiết | Dịch vụ tài khoản và bên hỗ trợ theo quyền | Theo mục đích tài khoản và nghĩa vụ có căn cứ | Tại đăng ký và thông báo đầy đủ |
| Lưu tiến độ | ID bài, trạng thái hoàn thành theo tài khoản | Chính người học, dịch vụ tiến độ; người được phân quyền khi cần | Theo nhu cầu cung cấp tiến độ và nghĩa vụ áp dụng | Khi sử dụng học tập và trong thông báo |
| Gửi thông báo dịch vụ | Email/kênh nhận và nội dung cần gửi | Dịch vụ gửi, nhà cung cấp nếu có | Theo chính sách của hoạt động và bên nhận | Cài đặt thông báo và thông báo đầy đủ |
| Phân tích nội dung | Sự kiện hoặc số liệu tổng hợp theo bài | Nhóm nội dung hoặc dịch vụ phân tích | Thời gian dữ liệu thô và tổng hợp có thể khác nhau | Phần phân tích/tracking, nếu có |
| Gợi ý bài học | Tiến độ, mục tiêu và kết quả suy luận | Dịch vụ gợi ý và người nhận phù hợp | Theo mục đích và vòng đời mô hình/đầu ra | Trước/tại tính năng gợi ý và bản đầy đủ |
| Bảo mật tài khoản | Log đăng nhập và tín hiệu cần thiết | Dịch vụ và nhân sự an ninh được phép | Theo mục đích an ninh và chính sách liên quan | Thông báo đầy đủ với phần bảo mật |

Thời hạn ở bảng này là **tiêu chí định hướng**, không phải chính sách đã hoàn thành. Khi soạn thông báo thật, cần xác định cụ thể thời hạn hoặc tiêu chí mà pháp luật áp dụng yêu cầu, thay vì để mọi mục là “lưu khi cần”.

### 9.3. Từ schema và config đến bằng chứng

Một nhóm kỹ thuật có thể lập bảng nội bộ, chẳng hạn:

~~~~yaml
processing_activity:
  id: learning_progress
  purpose: "Lưu bài đã hoàn thành để người học tiếp tục"
  data_categories:
    - account_reference
    - lesson_id
    - completion_status
  sources:
    - learner_action
  recipients:
    - progress_service
  notice_section: "Tiến độ học tập"
  storage_and_retention_review: pending
  lawful_basis_review: pending
  verified_against_runtime: false
~~~~

**Đây là mẫu inventory, không phải bằng chứng tuân thủ.** Các trạng thái pending và false nhắc người biên soạn không phát hành tuyên bố hoàn toàn chắc chắn trước khi xác minh. Cấu hình công khai, nghiệp vụ và nội dung pháp lý phải được các bên có trách nhiệm duyệt theo quy trình.

## 10. Thiết kế thông báo cho cả vòng đời dữ liệu

Thông báo tốt phải giúp người đọc hiểu không chỉ **cách thu thập** mà cả **sự sử dụng về sau** và điểm kết thúc xử lý.

### 10.1. Thu thập và bắt đầu sử dụng

- Dữ liệu được nhập, quan sát hay nhận từ bên khác?
- Các trường nào thực sự cần cho chức năng?
- Người dùng được biết gì trước khi sử dụng hoặc khi dữ liệu phát sinh?
- Có phân biệt mục đích thiết yếu với hoạt động tùy chọn khi cần không?

### 10.2. Xử lý, kết hợp và suy luận

- Có kết hợp lịch sử tương tác với hồ sơ tài khoản để tạo đề xuất không?
- Có hình thành nhãn/điểm số có thể ảnh hưởng đến cách đối xử với cá nhân không?
- Kết quả được gửi cho chính người học hay thêm giảng viên, cố vấn, đối tác?
- Cần giải thích thêm về cơ chế ra quyết định hoặc quyền xem xét theo điều kiện áp dụng không?

Không nên nói “dữ liệu chỉ dùng để lưu tiến độ” nếu cùng bộ dữ liệu đang dùng để chấm điểm hoặc quảng cáo.

### 10.3. Chia sẻ và chuyển dữ liệu

Một ứng dụng có thể sử dụng cloud hosting, dịch vụ gửi email, SDK analytics, công cụ phát hiện lỗi và nhà thầu phụ. Hãy kiểm kê người nhận và vai trò thực tế trước khi viết “không chia sẻ dữ liệu cho bất kỳ ai”.

Tùy quy định, thông báo có thể cần thông tin về loại người nhận, việc chuyển dữ liệu đến khu vực khác hoặc những bảo đảm liên quan. **Không suy ra nơi xử lý chỉ từ quốc gia nơi người dùng đăng ký hoặc nơi đặt API chính.**

### 10.4. Lưu giữ và xóa

Hãy giải thích dữ liệu được giữ theo thời hạn hoặc tiêu chí nào; xem xét các lớp:

1. Database chính và replica.
2. Event broker, queue, retry hoặc dead-letter queue.
3. Cache, search index, báo cáo và bản xuất.
4. Log vận hành, công cụ giám sát.
5. Sao lưu, snapshot và dữ liệu tại bên nhận.

“Có nút xóa tài khoản” không đủ để phát biểu rằng toàn bộ dữ liệu **biến mất tức thì ở mọi bản sao**. Cần mô tả trung thực quá trình và ngoại lệ lưu giữ có căn cứ theo pháp luật áp dụng.

### 10.5. Quyền và liên hệ

Kênh thực hiện quyền có thể là cài đặt tài khoản, biểu mẫu, email chuyên trách hoặc đội hỗ trợ. Thông báo cần giải thích **cách sử dụng kênh đó** và phạm vi quyền, điều kiện, ngoại lệ tương ứng theo luật liên quan. Không nên tự tuyên bố thời hạn xử lý cố định cho mọi trường hợp nếu chưa được xác minh.

## 11. Quy trình tạo và cập nhật privacy notice

### 11.1. Các bước đề xuất

1. **Xác định người đọc và hành trình:** ai dùng sản phẩm, dữ liệu của ai bị xử lý, thời điểm họ cần hiểu?
2. **Kiểm kê hoạt động:** liệt kê mục đích, nguồn, loại dữ liệu, SDK, bên nhận, lưu giữ, xóa và suy luận.
3. **Đánh giá yêu cầu áp dụng:** xác định căn cứ/điều kiện, nghĩa vụ minh bạch và quyền theo phạm vi có liên quan.
4. **Phân tách nội dung:** viết đoạn thông báo tại điểm chạm và các phần chuyên sâu; tránh nhồi mọi điều vào một hộp thoại.
5. **Thẩm tra kỹ thuật:** so sánh từng câu với cấu hình, request, pipeline, quyền, hệ thống lưu và hợp đồng nhà cung cấp.
6. **Kiểm tra cách hiểu:** thử với người đọc đại diện; họ có biết dữ liệu nào được dùng và họ có thể làm gì không?
7. **Duyệt và phát hành:** ghi phiên bản, người chịu trách nhiệm, ngày hiệu lực và kênh phân phối phù hợp.
8. **Theo dõi thay đổi:** thêm nguồn dữ liệu, mục đích, SDK, người nhận, thời hạn lưu hoặc quyền phải kích hoạt rà soát.

### 11.2. Trách nhiệm liên chức năng

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Product** | Xác định mục đích, chức năng, người dùng và điểm thông báo phù hợp |
| **Engineering / Architecture** | Cung cấp sơ đồ dữ liệu, payload, log, SDK, queue, cache, API, bản sao và hành vi xóa thực tế |
| **Privacy / Legal** | Đánh giá quy định, căn cứ, nghĩa vụ minh bạch, quyền và nội dung cần thẩm định |
| **Security** | Xác nhận kiểm soát truy cập, an toàn hệ thống và giới hạn của các tuyên bố bảo mật |
| **UX / Content** | Viết dễ hiểu, bố trí nhiều lớp, tính dễ tiếp cận, tránh thiết kế gây hiểu nhầm |
| **Data / Analytics** | Xác nhận dữ liệu quan sát, dữ liệu suy luận, báo cáo, khả năng liên kết và bên nhận |
| **Operations / Support** | Xác minh kênh thực hiện quyền, lưu giữ/xóa, xử lý yêu cầu và cập nhật thực tế |

### 11.3. Tạo danh sách kiểm chứng cho từng khẳng định

Không nên coi văn bản được duyệt một lần là luôn đúng. Ví dụ:

| Khẳng định dự kiến | Bằng chứng cần | Khi nào rà soát lại? |
| --- | --- | --- |
| “Chúng tôi lưu tiến độ để bạn tiếp tục học.” | Schema dữ liệu, chức năng lưu/đọc và quyền thực tế | Đổi cơ chế theo dõi học tập hoặc thêm người nhận |
| “Bạn có thể tắt hoạt động X.” | Kiểm thử điểm thu thập, SDK, pipeline sau khi tắt | Thêm SDK, job mới, thay đổi trạng thái lựa chọn |
| “Dữ liệu được chia sẻ với nhóm nhà cung cấp Y.” | Inventory, cấu hình tích hợp, hợp đồng và bên nhận | Bổ sung nhà cung cấp/subprocessor hoặc mục đích |
| “Bản ghi loại Z được giữ theo chính sách.” | Cấu hình retention, backup, log, kế hoạch xóa | Đổi hạ tầng lưu, chính sách hoặc nghĩa vụ |
| “Thông tin đã được ẩn danh.” | Phương pháp và đánh giá tái nhận diện trong bối cảnh | Thêm dữ liệu nối, thay đổi kích thước nhóm hoặc quyền truy cập |

Nếu thiếu bằng chứng, cần **bổ sung kiểm tra, giảm phạm vi câu hoặc tạm thời không đưa khẳng định đó vào tài liệu công khai**.

## 12. Phiên bản thông báo và thay đổi mục đích

Hoạt động xử lý thay đổi theo thời gian; không nên thay một trang văn bản mà quên những điểm chạm khác.

### 12.1. Khi nào nên rà soát lại?

- Thêm trường dữ liệu, telemetry, SDK hoặc nguồn từ bên thứ ba.
- Đổi mục đích từ hỗ trợ học tập sang tiếp thị hoặc đánh giá người dùng.
- Mở quyền cho bộ phận mới, nhà cung cấp mới hoặc chia sẻ sang khu vực khác.
- Thay đổi chính sách retention, quy trình xóa, cơ chế suy luận hoặc quyết định tự động.
- Thay đổi điều kiện lựa chọn hoặc các quyền người dùng có thể thực hiện.
- Có thay đổi pháp luật, hướng dẫn hoặc yêu cầu áp dụng được xác định.

### 12.2. Một quy trình phiên bản minh họa

~~~~mermaid
flowchart TD
    A[Thay đổi sản phẩm hoặc quy định] --> B[Đánh giá luồng dữ liệu và mục đích]
    B --> C[Đánh giá nghĩa vụ và quyền]
    C --> D[Cập nhật nội dung thông báo]
    D --> E[Thử điểm hiển thị và chức năng]
    E --> F{Được phê duyệt đúng phạm vi?}
    F -->|Chưa| G[Sửa hoặc giữ tính năng chưa phát hành]
    G --> D
    F -->|Đã duyệt| H[Phát hành phiên bản và thông tin cần thiết]
    H --> I[Lưu dấu vết phiên bản, giám sát thay đổi]
~~~~

Cần lưu dấu vết về nội dung đã công bố và thời điểm tương ứng ở mức cần thiết để giải trình. Nếu thay đổi mục đích cần lựa chọn hoặc điều kiện xử lý mới, cập nhật trang thông báo **không tự thay thế** các bước đó.

## 13. Case study: xây dựng privacy notice cho nền tảng học tập

### 13.1. Hệ thống giả định

Nền tảng có các chức năng:

- Tạo tài khoản bằng email và tên hiển thị.
- Lưu tiến độ và kết quả bài kiểm tra.
- Gửi thông báo lịch học qua dịch vụ email.
- Ghi log đăng nhập để phát hiện lỗi/an ninh.
- Tính số lượt hoàn thành theo bài cho đội nội dung.
- Đề xuất bài tiếp theo dựa vào tiến độ.

Nhóm sản phẩm muốn đặt một thông báo duy nhất trong trang đăng ký. Trước khi viết, nhóm xác nhận **các chức năng là giả định**, sau đó phải kiểm kê hệ thống thực: loại dữ liệu, các SDK, nơi nhận, cơ sở xử lý, quyền và lịch lưu.

### 13.2. Phân rã hoạt động trước khi viết

| Hoạt động | Dữ liệu điển hình | Điểm có thể thông báo | Điều không nên hứa trước khi kiểm tra |
| --- | --- | --- | --- |
| Tài khoản | Email, tên hiển thị, ID tài khoản | Trường đăng ký và bản đầy đủ | “Email không bao giờ dùng ở nơi khác” nếu còn dịch vụ gửi thông báo |
| Tiến độ | Bài đã mở/hoàn thành theo tài khoản | Bắt đầu học, hồ sơ tiến độ | “Chỉ người học mới xem được” nếu có vai trò hỗ trợ/giảng viên phù hợp |
| Thông báo | Email và nội dung cần gửi | Cài đặt thông báo | “Không chia sẻ với bên ngoài” nếu có nhà cung cấp gửi email |
| An ninh | Log đăng nhập, tín hiệu kết nối cần thiết | Phần bảo mật trong bản đầy đủ | “Không ghi nhận IP” nếu hạ tầng thật đang ghi |
| Báo cáo nội dung | Số liệu tổng hợp, sự kiện nền nếu có | Phần đo lường/analytics | “Hoàn toàn ẩn danh” nếu còn kho sự kiện thô gắn tài khoản |
| Gợi ý | Tiến độ, mục tiêu và kết quả suy luận | Màn hình bật/dùng gợi ý | “Không ảnh hưởng tới quyết định nào” nếu dữ liệu còn chuyển sang hệ thống khác |

### 13.3. Mẫu lớp ngắn tại đăng ký

> **Thông tin tài khoản:** chúng tôi sử dụng email để tạo tài khoản và gửi thông tin liên quan đến dịch vụ theo thiết kế được xác minh. Bạn có thể xem chi tiết về dữ liệu, mục đích, bên nhận, thời gian lưu và các quyền liên quan trong Thông báo quyền riêng tư.

Mẫu này **chưa đủ để sử dụng nguyên văn**: cần kiểm tra hoạt động thật, xác định kênh thông báo và thay liên kết bằng đường dẫn thực, đồng thời cung cấp các thông tin bắt buộc theo luật áp dụng.

### 13.4. Mẫu mô tả theo chức năng

> **Tiến độ học tập:** khi bạn học và hoàn thành bài, hệ thống ghi nhận trạng thái liên quan đến tài khoản để bạn xem tiến độ và tiếp tục từ lần học trước. Những người có quyền truy cập khác và thời hạn lưu được nêu trong phần chi tiết tương ứng.

> **Gợi ý bài tiếp theo:** khi chức năng này hoạt động, nền tảng có thể dùng tiến độ và lựa chọn học tập để đề xuất nội dung. Gợi ý có thể chưa chính xác; chúng tôi cần xác định rõ cách sử dụng kết quả và những lựa chọn hoặc quyền có liên quan.

> **Thông báo khóa học:** khi gửi thông báo, hệ thống sử dụng kênh liên hệ và nội dung cần thiết. Nếu dùng nhà cung cấp gửi thông báo, cần mô tả đúng bên nhận và phạm vi dữ liệu.

Các đoạn trên là **khung nội dung minh họa**, không thay thế việc nêu cơ sở xử lý, điều kiện, quyền và thông tin bắt buộc được xác minh. Đặc biệt, không viết rằng người dùng “có thể tắt mọi dữ liệu phân tích” nếu hệ thống chưa thực hiện đúng điều đó.

### 13.5. Mẫu cấu trúc phần thông báo đầy đủ

Một trang thông báo đầy đủ có thể chia thành các mục:

1. Tổ chức chịu trách nhiệm, thông tin liên hệ và phạm vi dịch vụ.
2. Dữ liệu cá nhân được thu thập, nguồn cung cấp/quan sát/nhận từ bên khác và dữ liệu suy luận.
3. Mỗi mục đích xử lý, cơ sở hoặc điều kiện tương ứng đã thẩm định.
4. Trường bắt buộc/tùy chọn và hậu quả nếu không cung cấp khi cần nêu.
5. Nhóm người nhận, bên xử lý/đối tác và chuyển dữ liệu liên quan.
6. Thời hạn hoặc tiêu chí lưu cho từng hoạt động và nguyên tắc kết thúc xử lý.
7. Quyền của cá nhân, cách gửi yêu cầu, điều kiện và ngoại lệ liên quan.
8. Các hoạt động suy luận/tự động hóa cần giải thích theo quy định.
9. Cách cập nhật thông báo, phiên bản và thông tin liên hệ.

Đây là cấu trúc để biên tập, **không mặc định đầy đủ về pháp lý** cho mọi quốc gia hoặc mọi loại dịch vụ.

### 13.6. Kiểm tra trước phát hành

- Tạo tài khoản thử; đối chiếu trường gửi đi trong request với thông tin công bố.
- Xem sự kiện tiến độ, SDK analytics và log để tìm dữ liệu thu ngoài mô tả.
- Kiểm tra quyền của nhân viên hỗ trợ, giảng viên, đội nội dung và nhà cung cấp.
- Thử thay đổi lựa chọn; xác minh collector, consumer, cache và bên nhận có phản ánh lựa chọn.
- Xác định retention của database, kho phân tích, event broker, log, backup và dữ liệu tại nhà cung cấp.
- Thử chỉnh sửa/xóa theo quy trình hợp lệ và ghi nhận nơi còn dữ liệu theo ngoại lệ.
- Đọc thử nội dung trên thiết bị di động và với công nghệ trợ năng.
- Kiểm tra mỗi liên kết, kênh gửi yêu cầu và thông tin liên hệ có hoạt động.

**Kết quả mong đợi:** bản mô tả công khai phản ánh đúng hoạt động, còn các khoảng trống triển khai được sửa hoặc ghi nhận trước khi đưa ra lời hứa.

## 14. Đánh giá tác động quyền riêng tư đối với hoạt động được thông báo

Soạn thông báo có thể làm lộ ra rủi ro cần đánh giá kỹ hơn. Ví dụ, nhóm phát hiện một SDK nhận vị trí hoặc nội dung tìm kiếm mà không cần cho mục đích gợi ý bài; hoặc một nhãn suy luận được chia sẻ với cố vấn và có thể ảnh hưởng cơ hội học tập.

Trong một **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** khi phù hợp, cần xem xét:

| Câu hỏi | Tác dụng |
| --- | --- |
| Ai bị ảnh hưởng và có kỳ vọng hợp lý gì? | Đánh giá tác động đối với cá nhân và nhóm dễ bị ảnh hưởng |
| Dữ liệu nào và mục đích gì? | Xác định sự cần thiết và hạn chế thu thập |
| Nguồn và mức độ nhận diện? | Không bỏ sót dữ liệu quan sát, metadata và suy luận |
| Ai nhận và có quyền sử dụng tiếp? | Kiểm soát chia sẻ, đối tác, nhà thầu phụ |
| Rủi ro nào có thể gây hại? | Theo dõi ngoài kỳ vọng, suy luận sai, lộ thông tin, đối xử bất lợi |
| Thông báo có đủ rõ và đúng thời điểm không? | Đánh giá khả năng hiểu và lựa chọn thực tế |
| Có biện pháp nào ngoài thông báo? | Giảm dữ liệu, phân quyền, giới hạn lưu, kiểm soát bên nhận, xem xét quyết định |
| Rủi ro còn lại là gì? | Xác định người chịu trách nhiệm và điều kiện triển khai |

**Thông báo không phải công cụ thay thế biện pháp giảm rủi ro.** Không nên hợp thức hóa một luồng dữ liệu quá mức chỉ bằng cách thêm một đoạn văn dài giải thích rằng luồng đó đang tồn tại.

## 15. Những hiểu lầm cần tránh

**“Chỉ cần có đường dẫn Privacy Policy là đã minh bạch.”**  
Nội dung có thể thiếu, lỗi thời hoặc khó hiểu; thông tin quan trọng có thể cần hiển thị tại điểm chạm phù hợp theo yêu cầu áp dụng.

**“Privacy notice là một yêu cầu xin đồng ý.”**  
Thông báo và đồng ý có chức năng khác nhau. Việc có thông báo không tự tạo ra cơ sở xử lý hợp lệ; không phải mọi mục đích đều sử dụng cùng một cơ sở.

**“Một câu chung về cải thiện trải nghiệm bao phủ mọi mục đích.”**  
Lưu tiến độ, phân tích nội dung, cá nhân hóa và quảng cáo là những hoạt động cần được phân biệt.

**“Người dùng không nhập dữ liệu nên không cần nói về dữ liệu đó.”**  
Telemetry, IP, cookie, mã phiên, dữ liệu từ thiết bị, nhà cung cấp và dữ liệu suy luận cũng có thể liên quan đến cá nhân.

**“Chỉ cần thông báo về dữ liệu trong database chính.”**  
Queue, cache, SDK, log, bản xuất, backup và dữ liệu của bên nhận có thể là những phần quan trọng của luồng xử lý.

**“Thông báo càng dài càng đầy đủ.”**  
Độ dài không bảo đảm tính chính xác, tính dễ hiểu hoặc khả năng thực hiện quyền. Thông báo theo lớp cần đi cùng nội dung chi tiết được xác minh.

**“Đã cập nhật thông báo là được sử dụng dữ liệu cho mục đích mới.”**  
Cần đánh giá cơ sở, điều kiện, sự tương thích của mục đích và các yêu cầu khác theo phạm vi áp dụng. Văn bản công khai không tự thay thế bước này.

**“Dữ liệu mã hóa hoặc không có họ tên thì có thể ghi là ẩn danh.”**  
Khả năng nhận diện phải xét định danh gián tiếp, liên kết và bối cảnh. Mã hóa và giả danh không đồng nghĩa ẩn danh.

**“Người dùng có thể tự xóa trong hồ sơ nên không cần nói về lưu giữ.”**  
Dữ liệu có thể còn trong bản sao, log, hệ thống đối tác và lưu giữ theo nghĩa vụ có căn cứ; cần mô tả trung thực.

## 16. Bài tập thực hành

Một ứng dụng học ngoại ngữ có các đặc điểm:

1. Người học cung cấp tên hiển thị, email và ngôn ngữ muốn học.
2. Ứng dụng ghi thời điểm mở bài, kết quả luyện tập và một số sự kiện tương tác.
3. Người dùng có thể tải âm thanh luyện phát âm; hệ thống dùng một dịch vụ khác để phân tích.
4. SDK phân tích ghi mã thiết bị và kết nối tới bên cung cấp dịch vụ phân tích.
5. Ứng dụng tạo điểm dự đoán “khả năng hoàn thành khóa”.
6. Dữ liệu tồn tại trong database, cache, event stream, báo cáo và backup với chính sách khác nhau.
7. Trang đăng ký chỉ ghi: “Chúng tôi thu thập những dữ liệu cần thiết nhằm đem lại trải nghiệm tốt nhất.”

### Yêu cầu

1. Giải thích vì sao câu thông báo hiện tại chưa giúp người dùng hiểu hoạt động xử lý.
2. Phân loại dữ liệu theo **cung cấp, quan sát và suy luận**; nêu trường hợp cần xem xét dữ liệu của người khác.
3. Viết một **thông báo lớp 1** ngắn cho chức năng tải âm thanh luyện phát âm, kèm đường tới thông tin chi tiết.
4. Lập bảng nội dung lớp 2/lớp 3 cho ba mục đích: lưu tiến độ, phân tích âm thanh và đo hiệu quả bài học.
5. Liệt kê những thông tin cần xác minh trước khi thông báo về bên thứ ba, thời hạn lưu, quyền và lựa chọn.
6. Đề xuất cách kiểm thử để bảo đảm thông báo phản ánh đúng request, SDK, cache, queue và dữ liệu tại đối tác.
7. Nếu đội sản phẩm muốn dùng điểm dự đoán để xếp hạng công khai người học, cần đánh giá và cập nhật những gì trước khi triển khai?

<details>
<summary>Gợi ý đối chiếu</summary>

- Câu chung không nêu dữ liệu nào, vì sao thu, người nhận, kết quả suy luận, vòng đời hoặc quyền của cá nhân.
- Tên/email/mục tiêu là dữ liệu cung cấp; sự kiện hoạt động và mã thiết bị là dữ liệu quan sát/được tạo trong vận hành; điểm dự đoán là dữ liệu suy luận. Âm thanh được gửi chủ động nhưng nội dung có thể chứa thông tin của người khác.
- Thông báo lớp 1 có thể giải thích âm thanh được xử lý để đưa ra phản hồi luyện phát âm; nếu có nhà cung cấp xử lý, phải làm rõ bên nhận trong thông tin chi tiết. Không nên khẳng định “không lưu” hoặc “chỉ dùng nội bộ” khi chưa kiểm tra.
- Lớp 2/lớp 3 cần làm rõ mục đích riêng, dữ liệu, nguồn, căn cứ, người nhận, thời gian lưu, quyền và trường hợp xử lý thêm.
- Cần kiểm tra payload SDK, cấu hình xử lý âm thanh, điều kiện hợp đồng, nơi lưu dữ liệu, cơ chế sửa/xóa, log và backup.
- Nếu công khai điểm dự đoán, phạm vi người nhận, hậu quả, tính chính xác, kỳ vọng người học và điều kiện xử lý thay đổi đáng kể. Cần đánh giá quyền riêng tư, thiết kế kiểm soát và thông báo phù hợp, không chỉ chỉnh một câu văn.

</details>

## 17. Checklist trước khi phát hành privacy notice

- [ ] Thông báo có mô tả **tổ chức/đơn vị liên quan và kênh liên hệ** theo phạm vi áp dụng.
- [ ] Đã phân loại dữ liệu **cung cấp, quan sát, suy luận và nhận từ bên khác**.
- [ ] Từng hoạt động có **mục đích đủ rõ**, không chỉ một câu “nâng cao dịch vụ”.
- [ ] Các cơ sở/điều kiện xử lý và nghĩa vụ minh bạch đã được thẩm định phù hợp.
- [ ] Biểu mẫu, SDK, log, queue, cache, phân tích và backup đã được kiểm kê để tránh bỏ sót luồng.
- [ ] Bên nhận, nhà cung cấp và việc chuyển dữ liệu liên quan được mô tả đúng thực tế.
- [ ] Thời hạn/tiêu chí lưu và quá trình xóa có **bằng chứng hoặc cơ chế thực thi** phù hợp.
- [ ] Thông báo nêu quyền và **đường thực hiện yêu cầu** theo quy định áp dụng.
- [ ] Có thông tin về suy luận, kết quả tự động và tác động khi liên quan.
- [ ] Có **thông báo theo ngữ cảnh** tại điểm thu thập hoặc bật tính năng khi phù hợp.
- [ ] Nội dung nhiều lớp dễ tìm, dễ hiểu, dễ tiếp cận, nhất quán trên thiết bị và kênh.
- [ ] Thông báo và yêu cầu đồng ý, nếu có, được thiết kế **tách biệt theo đúng vai trò**.
- [ ] Không dùng những khẳng định tuyệt đối chưa chứng minh như “100%”, “không bao giờ”, “luôn ẩn danh”.
- [ ] Các lựa chọn của người dùng được áp dụng trong **luồng thực**, không chỉ thay trạng thái giao diện.
- [ ] Đã ghi phiên bản, người duyệt, thời điểm hiệu lực và sự kiện phải rà soát lại.
- [ ] Khi mục đích hoặc bên nhận thay đổi, có **quy trình đánh giá và thông tin lại** theo yêu cầu áp dụng.

## 18. Thuật ngữ cần ghi nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Privacy notice** | Thông tin cung cấp cho cá nhân về hoạt động xử lý dữ liệu về họ cùng quyền/lựa chọn liên quan |
| **Transparency** | Tính minh bạch, rõ ràng và khả năng người đọc hiểu cách dữ liệu được xử lý |
| **Layered notice** | Thông tin nhiều lớp: tóm lược theo ngữ cảnh và phần chi tiết dễ truy cập |
| **Just-in-time notice** | Thông báo xuất hiện gần thời điểm tính năng hoặc hành động dữ liệu có liên quan |
| **Privacy policy** | Tài liệu mô tả hoặc quy định thực tiễn quyền riêng tư; có thể trùng chức năng thông báo tùy bối cảnh |
| **Consent** | Sự đồng ý khi được dùng làm cơ sở xử lý và đáp ứng các điều kiện pháp lý áp dụng |
| **Purpose limitation** | Giới hạn xử lý trong mục đích cụ thể và được phép |
| **Data minimization** | Chỉ xử lý dữ liệu cần thiết, phù hợp, tương xứng với mục đích |
| **Data inventory / flow map** | Danh mục dữ liệu và sơ đồ luồng giữa nguồn, hệ thống, người nhận và điểm kết thúc |
| **Data subject rights** | Các quyền liên quan đến dữ liệu cá nhân theo quy định áp dụng |
| **Retention** | Thời hạn hoặc tiêu chí lưu dữ liệu theo mục đích và nghĩa vụ liên quan |
| **PIA / DPIA** | Hoạt động đánh giá tác động và rủi ro quyền riêng tư/bảo vệ dữ liệu khi phù hợp |
| **Privacy by Design** | Tích hợp yêu cầu quyền riêng tư từ lúc xác định nhu cầu và kiến trúc đến vận hành và ngừng xử lý |

**Ghi nhớ:** một privacy notice có giá trị khi người có dữ liệu **hiểu được điều hệ thống thật sự làm**, thay vì chỉ nhìn thấy một văn bản dài. Hãy bắt đầu từ mục đích và bản đồ dữ liệu, diễn đạt đúng, đặt thông tin ở nơi người dùng cần, làm rõ quyền/lựa chọn và rà soát lại mỗi khi hoạt động xử lý thay đổi.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — phương pháp quản trị rủi ro quyền riêng tư và giao tiếp về hoạt động xử lý.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — các nguyên tắc về minh bạch, mục đích và trách nhiệm đối với thông tin cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ khung pháp lý quy định nghĩa vụ thông tin và quyền; chỉ áp dụng khi có điều kiện liên quan.
- [European Data Protection Board](https://www.edpb.europa.eu/) — tham khảo hướng dẫn trong phạm vi bảo vệ dữ liệu của EU, cần kiểm tra phiên bản và phạm vi hiệu lực.

> **Lưu ý áp dụng:** bài này hướng dẫn khái niệm và phương pháp thiết kế thông báo, không phải mẫu thông báo pháp lý dùng ngay hoặc ý kiến pháp lý cho một tổ chức. Nội dung bắt buộc, thời điểm cung cấp thông tin, cơ sở xử lý, quyền, thời hạn và ngoại lệ phải được xác định theo luật, hợp đồng, loại hoạt động và phạm vi áp dụng. Không sao chép lời hứa ví dụ vào sản phẩm khi chưa xác minh dữ liệu và hành vi vận hành thực tế.
