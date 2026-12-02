# Đưa privacy vào giai đoạn yêu cầu

Trong chương **Privacy by Design** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bảo vệ quyền riêng tư không nên là việc “bổ sung màn hình xin đồng ý” sau khi sản phẩm đã phát triển xong. Nếu đội dự án chờ tới lúc API, cơ sở dữ liệu, SDK đo lường và đối tác đã tích hợp đầy đủ mới hỏi dữ liệu có thật sự cần không, việc thay đổi sẽ tốn kém và dễ để lại bản sao hoặc luồng xử lý khó kiểm soát.

**Đưa privacy vào giai đoạn yêu cầu** nghĩa là biến những câu hỏi về quyền riêng tư thành **quyết định sản phẩm, tiêu chí chức năng, ràng buộc kỹ thuật và điều kiện nghiệm thu có thể kiểm chứng ngay khi hình thành ý tưởng**. Trước khi thiết kế cơ sở dữ liệu hoặc viết mã, nhóm cần xác định: mục đích nào được phép theo đuổi, ai bị ảnh hưởng, dữ liệu nào thực sự cần, lấy từ đâu, tạo ra kết quả gì, được dùng và chia sẻ ra sao, giữ bao lâu, những quyền hoặc lựa chọn nào phải hỗ trợ và rủi ro nào cần giải quyết.

Ví dụ, yêu cầu “xây tính năng gợi ý bài học thông minh” chưa nói hệ thống có phải thu chuyển động chuột, lưu từng giây học, dùng điểm thi, phân tích dữ liệu trẻ em hay chia sẻ lịch sử học tập với nhà cung cấp AI hay không. Một bản yêu cầu tốt phải xác định **ranh giới xử lý dữ liệu trước khi kiến trúc bị khóa**.

Bài học sử dụng một nền tảng học tập làm tình huống xuyên suốt, phù hợp phạm vi module: bảo vệ quyền riêng tư từ xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch và consent/lựa chọn đến quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. **Các yêu cầu minh họa không tự động là yêu cầu pháp lý của một quốc gia**; tổ chức phải xác định quy định và điều kiện xử lý áp dụng theo bối cảnh.

> **Thông điệp:** Privacy by Design ở giai đoạn yêu cầu không phải một ô “đã kiểm tra pháp lý” trong checklist. Đó là việc đưa giới hạn mục đích, nhu cầu dữ liệu, quyền chủ thể và biện pháp giảm rủi ro vào **định nghĩa sản phẩm sẽ xây gì, không xây gì và thế nào là hoàn thành**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **yêu cầu quyền riêng tư**, **yêu cầu an toàn thông tin**, **nghĩa vụ pháp lý** và **quyết định thiết kế** có liên quan nhưng không đồng nhất.
2. Tổ chức một buổi **discovery/requirements review** để xác định chủ thể dữ liệu, mục đích, căn cứ/điều kiện, loại dữ liệu, nơi nhận và tác động dự kiến.
3. Chuyển các nguyên tắc như **giới hạn mục đích**, **tối thiểu hóa**, **privacy by default**, **minh bạch**, **quản lý chia sẻ**, **giới hạn lưu giữ** và **hỗ trợ quyền** thành yêu cầu đo và kiểm thử được.
4. Viết user story, điều kiện chấp nhận (acceptance criteria), yêu cầu phi chức năng và các trường hợp lỗi/ngoại lệ về privacy.
5. Nhận diện các **privacy assumptions** chưa được kiểm chứng và thiết lập điều kiện chặn triển khai trước khi chúng trở thành rủi ro thực tế.
6. Dùng sơ đồ luồng dữ liệu, bảng danh mục trường, ma trận truy vết và mẫu hồ sơ yêu cầu để làm việc giữa Product, Engineering, Security, Privacy/Legal, Operations và các bộ phận khác.
7. Biết khi nào cần nâng mức đánh giá, thực hiện PIA/DPIA hoặc xem xét lại mục đích; không biến PIA thành thủ tục cuối dự án.
8. Thiết kế đường kiểm chứng từ **mục đích → yêu cầu → thiết kế → kiểm thử → vận hành** và thực hiện change control khi dữ liệu/mục đích thay đổi.

## 2. Privacy ở giai đoạn yêu cầu là gì?

**Giai đoạn yêu cầu (requirements phase)** là lúc nhóm xác định vấn đề cần giải quyết, người dùng, phạm vi, kết quả mong muốn, giới hạn và tiêu chí chấp nhận. Trong Agile, nội dung này có thể xuất hiện liên tục qua discovery, epic refinement, user story và sprint planning; không nhất thiết là một giai đoạn waterfall độc lập.

**Privacy by Design** yêu cầu xem xét và giảm rủi ro đối với quyền riêng tư **từ đầu và xuyên suốt vòng đời**, chứ không chỉ bảo vệ dữ liệu sau khi thu hoặc sửa thông báo sau khi tính năng chạy.

Ở giai đoạn yêu cầu, nhóm cần ra quyết định về:

- **Mục đích:** hoạt động xử lý phục vụ kết quả gì và có nằm trong phạm vi được xác định không?
- **Chủ thể:** dữ liệu liên quan đến ai, có trẻ em hoặc nhóm cần bảo vệ đặc biệt không?
- **Dữ liệu:** loại nào, độ chi tiết, tần suất và phạm vi có thật sự cần không?
- **Nguồn:** người dùng nhập, ghi tự động, nhận từ đối tác hay dữ liệu suy diễn?
- **Cơ sở/điều kiện:** hoạt động dự kiến có điều kiện xử lý nào theo luật áp dụng?
- **Đường đi:** dữ liệu đến những hệ thống, nhân viên, nhóm người nhận hoặc quốc gia nào?
- **Thời hạn:** giữ đến khi nào và có cách xóa/hạn chế phù hợp không?
- **Quyền/lựa chọn:** người liên quan được thông báo, quyết định và thực hiện các quyền nào?
- **Rủi ro:** sai lệch, theo dõi quá mức, tiết lộ, tái nhận diện, sử dụng ngoài mục đích có thể xảy ra ra sao?
- **Bằng chứng:** ai phê duyệt và phép kiểm tra nào cho thấy các điều kiện đã được triển khai?

### 2.1. Phân biệt yêu cầu với lời hứa

“Chúng tôi tôn trọng quyền riêng tư” là một **tuyên bố giá trị**, chưa phải yêu cầu có thể nghiệm thu.

“Dịch vụ chỉ ghi mã bài học, định danh học viên nội bộ và trạng thái hoàn thành khi một bài kết thúc; không ghi tọa độ GPS hoặc nội dung di chuyển chuột cho chức năng hiển thị tiến độ” là một **yêu cầu thiết kế cụ thể**, có thể kiểm tra bằng schema, payload và thử nghiệm.

“Người dùng có thể xóa dữ liệu” cũng chưa đủ: cần xác định **loại dữ liệu, cách gửi yêu cầu, nơi nhận, ngoại lệ giữ, điểm đồng bộ, cách xác minh và trạng thái hoàn thành** theo pháp luật và nghiệp vụ được phê duyệt.

### 2.2. Privacy không đồng nghĩa security

| Câu hỏi | Security thường tập trung | Privacy bổ sung điều gì? |
| --- | --- | --- |
| Ai đọc dữ liệu? | Danh tính, quyền, mã hóa và truy cập trái phép. | Người đó **có cần dữ liệu cho mục đích hợp lệ không**? |
| Dữ liệu nào lưu? | Bảo mật và toàn vẹn dữ liệu đang có. | Có **cần thu, giữ hoặc tạo** dữ liệu đó không? |
| Dữ liệu dùng cho AI? | Bảo vệ pipeline và mô hình. | Mục đích, tính cần thiết, suy diễn, kỳ vọng, tác động và quyền của cá nhân. |
| Dữ liệu gửi đối tác? | Mã hóa kênh, xác thực bên nhận. | Đối tác được nhận **trường nào, nhằm mục đích gì, trong bao lâu**? |
| Dữ liệu xóa? | Xóa an toàn và kiểm soát lưu trữ. | Khi nào **nên hoặc phải xóa**, quyền nào áp dụng, ngoại lệ nào cần giữ? |

Một cơ sở dữ liệu được mã hóa tốt vẫn có thể chứa thông tin **không cần thiết hoặc được sử dụng sai mục đích**. Vì vậy security là cần thiết nhưng không tự đủ cho privacy.

## 3. Vì sao giai đoạn yêu cầu là điểm can thiệp tốt nhất?

Một trường dữ liệu có thể xuất hiện rất sớm trong câu chuyện sản phẩm: “Thu luôn thông tin thiết bị để sau này phân tích”. Nếu nhóm chấp nhận mà không đánh giá, trường đó có thể đi qua form, API, dữ liệu sự kiện, log, data warehouse, dashboard, bản xuất và tích hợp bên thứ ba. Khi quyết định bỏ trường, nhóm phải sửa nhiều hệ thống.

So sánh hai cách triển khai:

| Quyết định | Privacy chỉ kiểm tra sát phát hành | Privacy được đưa vào yêu cầu |
| --- | --- | --- |
| Mục đích mới | Phát hiện khi pipeline đã xong. | Được giải thích và đánh giá trước khi chốt phạm vi. |
| Dữ liệu dư thừa | Phải sửa SDK, database và ETL đã chạy thử. | Không có trong contract ngay từ đầu. |
| Người dùng từ chối | Phải gắn thêm công tắc sau khi SDK đã mặc định thu. | Thiết kế trạng thái và cổng kiểm soát trước điểm phát sinh dữ liệu. |
| Người nhận | Đối tác đã được tích hợp rồi mới rà soát hợp đồng. | Điều kiện và phạm vi bên nhận thành yêu cầu triển khai. |
| Lưu giữ/xóa | Không rõ dữ liệu phái sinh và cache ở đâu. | Lịch giữ và đường xóa có chủ sở hữu trong data design. |
| Quyền truy cập/đính chính | Phải xây tính năng xuất dữ liệu sau. | Data lineage và điểm thực hiện quyền được xem xét khi định nghĩa API. |
| PIA/DPIA | Báo cáo hậu kiểm, khó sửa tác động lớn. | Dùng để đặt ràng buộc và lựa chọn thiết kế từ đầu khi cần. |

**Lợi ích** là giảm rủi ro và chi phí sửa muộn, nhưng không đồng nghĩa rằng mọi quyết định có thể đóng băng ngay. Privacy by Design đòi hỏi **rà soát lại khi thông tin thực tế hoặc phạm vi sản phẩm đổi**.

## 4. Ai tham gia làm rõ yêu cầu?

Privacy cần trở thành trách nhiệm phối hợp, không phải “chuyển tài liệu sang phòng pháp lý rồi chờ”.

| Vai trò | Cần đóng góp gì? |
| --- | --- |
| **Product owner/Business** | Vấn đề cần giải quyết, mục đích, người dùng, giá trị và trường hợp sử dụng; lựa chọn giảm dữ liệu. |
| **UX/Research** | Trải nghiệm minh bạch, ngôn ngữ thông báo, quyền và lựa chọn có thể hiểu, khả năng tiếp cận. |
| **Engineering/Architecture** | Dữ liệu có sẵn, luồng API, event, storage, bên phụ thuộc, kiểm soát khả thi, kịch bản lỗi. |
| **Data/Analytics/AI** | Thu thập sự kiện, feature engineering, dữ liệu suy diễn, mô hình, người tiêu thụ kết quả, cách giảm chi tiết. |
| **Security** | Phân quyền, định danh, mã hóa, ghi log, phát hiện sự cố, rủi ro đe dọa. |
| **Privacy/Legal/Compliance** | Khung pháp lý, điều kiện/căn cứ xử lý, quyền, thông báo, nghĩa vụ lưu giữ/chia sẻ và đánh giá tác động. |
| **Operations/Support/DSAR** | Khả năng tra cứu, thực hiện quyền, xử lý sự cố, trách nhiệm xóa hoặc chỉnh sửa. |
| **Procurement/Vendor management** | Nhà cung cấp, hợp đồng, bên xử lý tiếp theo, khu vực xử lý, cách xóa/đối soát. |
| **Business sponsor/Approver** | Phê duyệt phạm vi và rủi ro còn lại trong thẩm quyền đã được xác định. |

Một dự án nhỏ có thể có ít người kiêm nhiều vai trò, nhưng phải vẫn xác định **ai quyết định và ai xác minh**. Không nên để một lập trình viên tự kết luận đầy đủ về căn cứ pháp lý chỉ vì triển khai thuận tiện.

### 4.1. Những câu hỏi cần mang vào buổi refinement

- Tính năng giải quyết vấn đề nào; thành công được đo bằng kết quả **ít xâm lấn nhất** nào?
- Người nào bị tác động nhưng **không phải người trực tiếp bấm nút**?
- Có thể hoạt động mà không thu dữ liệu cá nhân không?
- Trường nào **bắt buộc**, trường nào chỉ có điều kiện?
- Dữ liệu mới được tạo hoặc suy diễn có thể gây bất lợi không?
- Nếu người dùng không chọn tính năng tùy chọn, chức năng cốt lõi còn hoạt động không?
- Người dùng có được thông tin trước khi phát sinh xử lý cần thông báo/lựa chọn không?
- Dữ liệu có đi tới nhân viên, lớp học khác hoặc nhà cung cấp không?
- Có cách kiểm tra mọi bản sao và xóa theo mục đích không?
- Đã có hoạt động tương tự được phê duyệt hay đây là **mục đích mới**?

## 5. Đầu vào cần có khi bắt đầu discovery

Không nên yêu cầu “cung cấp tất cả tài liệu” rồi bắt đầu muộn. Có thể dùng **bộ đầu vào tối thiểu** để mở thảo luận và làm rõ khoảng trống.

### 5.1. Product brief

- Tên tính năng và vấn đề người dùng.
- Kết quả, phạm vi, hành vi chính và chỉ số thành công.
- Nhóm người dùng, nhóm chủ thể dữ liệu liên quan.
- Giới hạn tính năng: những hành vi **sẽ không thực hiện**.
- Hệ thống hiện có, dữ liệu cần tái sử dụng và đối tác dự kiến.
- Mốc thiết kế/phát hành nội bộ.
- Chủ sở hữu quyết định.

### 5.2. Data inventory hiện có

Danh mục có thể cho biết dữ liệu đã được thu ở đâu, mục đích và thời hạn được ghi nhận, quyền truy cập và lịch sử thay đổi. **Không được tự coi một dữ liệu đã tồn tại là có thể tái sử dụng cho mục đích mới.** Nếu hồ sơ chưa rõ hoặc lỗi thời, ghi “cần xác minh”.

### 5.3. Các ràng buộc đã biết

Bao gồm nghĩa vụ pháp lý được đánh giá, yêu cầu hợp đồng, tiêu chuẩn nội bộ, giới hạn dịch vụ, những yêu cầu bảo mật, yêu cầu người dùng và kết quả PIA/DPIA trước đây nếu chúng áp dụng trực tiếp.

Các ràng buộc có thể mâu thuẫn. Ví dụ, nhóm phân tích muốn giữ sự kiện thô rất lâu còn nhóm quyền riêng tư yêu cầu lịch giữ có giới hạn; điều này là **một quyết định kiến trúc/nghiệp vụ cần giải quyết**, không phải chỗ trống để tự điền sau.

## 6. Bắt đầu bằng mục đích, không bắt đầu bằng danh sách trường

Một cách tiếp cận có hệ thống là viết mục đích dưới dạng:

**Để [đạt kết quả cụ thể cho ai], hệ thống cần [hoạt động xử lý có giới hạn] đối với [dữ liệu tối thiểu] trong [bối cảnh/thời hạn], và không sử dụng cho [mục đích ngoài phạm vi].**

Ví dụ:

> “Để học viên theo dõi bài đã hoàn thành trong khóa đang tham gia, hệ thống ghi nhận mã học viên nội bộ, mã bài và trạng thái hoàn thành khi sự kiện hoàn thành hợp lệ xảy ra. Dữ liệu không được dùng để lập hồ sơ quảng cáo cho bên thứ ba chỉ vì đã được lưu trong dịch vụ tiến độ.”

Đây là **mô tả ý định sản phẩm minh họa**, không phải khẳng định căn cứ xử lý đã được phê duyệt.

### 6.1. Mục đích cụ thể giúp giới hạn thiết kế

| Đề xuất mơ hồ | Mục đích cần làm rõ | Vì sao quan trọng? |
| --- | --- | --- |
| “Cải thiện trải nghiệm” | Đề xuất bài tiếp theo từ những bài đã hoàn thành. | Giúp xác định trường và thuật toán tối thiểu. |
| “Phân tích người dùng” | Đo tỷ lệ hoàn thành theo khóa bằng dữ liệu tổng hợp phù hợp. | Không mặc định cần theo dõi từng thao tác. |
| “Giữ dữ liệu cho tương lai” | Xác định nhu cầu, giai đoạn và căn cứ giữ cụ thể. | Tránh giữ vô hạn cho mục đích chưa rõ. |
| “Chia sẻ để hợp tác” | Chia sẻ tiến độ thuộc lớp X với người hướng dẫn được phân quyền. | Xác định đối tượng, tài nguyên và quyền truy cập. |
| “An toàn hệ thống” | Phát hiện đăng nhập đáng ngờ từ dấu hiệu cần thiết. | Không mặc định ghi toàn bộ payload và nội dung học tập vào log. |

### 6.2. Phải xác định cả mục đích không cho phép

Ví dụ, yêu cầu về dashboard tiến độ có thể ghi rõ:

- Không đưa dữ liệu cá nhân của người khác vào kết quả của học viên.
- Không gửi dữ liệu tiến độ sang SDK quảng cáo.
- Không dùng trạng thái hoàn thành để suy ra tình trạng sức khỏe hoặc đánh giá nhân sự.
- Không tăng thời hạn giữ vì mục tiêu “có thể dùng sau” nếu chưa được đánh giá.
- Không ghi nội dung bài làm vào log kỹ thuật nếu không thực sự cần.

**Yêu cầu phủ định** giúp QA và kiến trúc phát hiện đường xử lý không mong muốn.

## 7. Lập bản đồ chủ thể dữ liệu và ngữ cảnh

Một sản phẩm có thể phục vụ nhiều nhóm, mỗi nhóm có quyền và bối cảnh sử dụng khác nhau:

- Học viên trưởng thành tự tạo tài khoản.
- Học sinh chưa thành niên được trường hoặc phụ huynh đăng ký.
- Giảng viên có quyền xem một phần tiến độ lớp.
- Phụ huynh/người giám hộ hoặc người đại diện trong phạm vi hợp lệ.
- Nhân viên hỗ trợ có quyền tra cứu theo yêu cầu.
- Khách truy cập chưa tạo tài khoản.
- Người được nhắc đến trong nội dung hỗ trợ hoặc bài tập dù không trực tiếp dùng dịch vụ.

### 7.1. Vì sao persona sản phẩm chưa đủ?

Persona “người học” thường mô tả nhu cầu UX, nhưng **chủ thể dữ liệu** có thể gồm người bị ảnh hưởng gián tiếp. Ví dụ, người học tải bài làm có nhắc đến người khác; hệ thống AI phân tích nội dung đó có thể xử lý thông tin liên quan bên thứ ba.

Một yêu cầu tốt cần nêu **người trực tiếp tương tác** và **người có dữ liệu bị xử lý**.

### 7.2. Những ngoại lệ cần nêu từ đầu

- Trẻ em và người có quyền đại diện: xem điều kiện theo luật và bối cảnh, không suy ngưỡng tuổi chung.
- Dữ liệu nhạy cảm: đánh giá việc thật sự cần, tính phù hợp của trường nhập tự do và điều kiện bổ sung.
- Người dùng không có thiết bị hoặc cần hỗ trợ khả năng tiếp cận.
- Người dùng đang thu hồi consent, phản đối hoặc có yêu cầu xóa/hạn chế.
- Các chủ thể có dữ liệu được nhập từ trường, đối tác hoặc nguồn khác.

Đừng để những tình huống này xuất hiện lần đầu trong biên bản lỗi sau khi phát hành.

## 8. Tối thiểu hóa dữ liệu ngay trong bảng yêu cầu

Với mỗi trường dự kiến thu hoặc tạo, cần ghi **lý do cần thiết**, độ chi tiết, nguồn, thời điểm và phương án thay thế ít dữ liệu hơn.

### 8.1. Mẫu bảng cấp trường

| Trường/nhóm dữ liệu | Mục đích | Có thực sự cần? | Mức chi tiết tối thiểu | Nguồn | Quyết định |
| --- | --- | --- | --- | --- | --- |
| Mã học viên nội bộ | Liên kết tiến độ đúng người. | Cần nếu không có phương án phù hợp khác. | ID nội bộ không dùng cho bên ngoài tùy tiện. | Hệ thống tài khoản. | Giữ trong phạm vi cần thiết. |
| Mã bài học | Xác định bài hoàn thành. | Cần. | Mã bài. | Event hoàn thành. | Giữ. |
| Trạng thái hoàn thành | Hiển thị tiến độ. | Cần. | Trạng thái xác định. | Dịch vụ học tập. | Giữ. |
| Thời điểm hoàn thành | Đối soát hoặc thời hạn khóa. | Phụ thuộc nghiệp vụ. | Độ chính xác đủ dùng. | Dịch vụ học tập. | Xác minh trước khi yêu cầu. |
| Tọa độ GPS | Hiển thị tiến độ. | Chưa có lý do. | Không cần. | SDK thiết bị. | Loại khỏi phạm vi. |
| Di chuyển chuột từng mili giây | Hiển thị tiến độ. | Chưa có lý do. | Không cần. | Analytics SDK. | Loại khỏi phạm vi. |
| Email | Đăng nhập hoặc liên lạc theo chức năng. | Phụ thuộc thiết kế tài khoản. | Địa chỉ phù hợp. | Người dùng hoặc nguồn được xác minh. | Không đưa vào event tiến độ nếu chỉ cần ID nội bộ. |
| Điểm dự đoán “cần hỗ trợ” | Gợi ý học liệu nếu được đánh giá. | Mục đích mới. | Kết quả phù hợp, độ mới và giới hạn rõ. | Pipeline suy diễn. | Chưa được đưa vào yêu cầu đã phê duyệt. |

Bảng minh họa **không phải danh sách trường bắt buộc**. Trong sản phẩm thật, phải xem nhu cầu, điều kiện xử lý, nghĩa vụ giữ, phụ thuộc và khả năng thay thế.

### 8.2. Sáu chiều tối thiểu hóa

- **Loại dữ liệu:** trường nào có thể bỏ?
- **Độ chi tiết:** cần vị trí chính xác hay chỉ vùng? cần timestamp mili giây hay ngày?
- **Tần suất:** cần từng click hay chỉ sự kiện hoàn thành?
- **Số chủ thể:** cần toàn bộ học viên hay chỉ người dùng tính năng?
- **Người nhận và bản sao:** bên nào thật sự cần trường đó?
- **Thời gian:** cần giữ thô đến khi nào và có thể tổng hợp sớm hơn không?

Định nghĩa “tối thiểu” phải **so với mục đích và điều kiện thực tế**, không phải một con số giống nhau cho mọi sản phẩm.

### 8.3. Thu được không có nghĩa cần thu

SDK có thể cung cấp hàng trăm trường; nhà cung cấp AI có thể nhận toàn bộ bài làm; API có thể xuất toàn bộ hồ sơ. **Khả năng kỹ thuật là đầu vào cần đánh giá, không phải lý do sử dụng.**

Từ giai đoạn yêu cầu nên có nguyên tắc: dữ liệu mới chỉ xuất hiện khi có **mục đích và người chịu trách nhiệm được xác minh**, không tự động thu theo mặc định.

## 9. Xác định dữ liệu phát sinh, suy diễn và AI

Privacy requirements phải xét **đầu ra dữ liệu mới**, không chỉ dữ liệu đi vào.

Một mô hình có thể dùng tiến độ, điểm số hoặc thời gian truy cập để tạo ra nhãn “nguy cơ bỏ học”. Nhãn này có thể liên quan đến một cá nhân, sai lệch và ảnh hưởng cách được đối xử, dù người dùng không trực tiếp cung cấp.

### 9.1. Yêu cầu đối với dữ liệu suy diễn

- Mục đích cụ thể và người dùng/bộ phận được phép xem kết quả.
- Loại dữ liệu đầu vào và lý do cần thiết.
- Tính không chắc chắn, kiểm thử chất lượng và các giới hạn sử dụng.
- Hệ quả của nhãn: chỉ gợi ý tự chọn hay ảnh hưởng đến quyết định quan trọng?
- Chu kỳ cập nhật, thời hạn giữ và cách xử lý kết quả lỗi thời.
- Khả năng giải thích kết quả và thực hiện quyền liên quan khi áp dụng.
- Rà soát về dữ liệu nhạy cảm được suy ra ngoài dự kiến.
- Cơ chế ngăn việc tái sử dụng kết quả cho quảng cáo hoặc quyết định ngoài phạm vi.

### 9.2. Phương án ít xâm lấn

Trước khi yêu cầu model dự đoán chi tiết từng người, thử các phương án:

- Gợi ý theo bài học đang xem, không lưu lịch sử dài hạn.
- Dùng tiến độ tổng hợp thay vì ghi hành vi vi mô.
- Cho người học tự chọn chủ đề quan tâm.
- Chạy phép tính khi cần và không giữ điểm suy diễn lâu hơn cần thiết.
- Dùng thống kê nhóm phù hợp nếu mục tiêu chỉ là nâng cấp chương trình học.
- Cho người dùng quyền kiểm soát tính năng tùy chọn khi điều kiện áp dụng.

Không nên đưa một yêu cầu “AI phải tự động dự đoán mọi người” vào backlog khi chưa có bằng chứng nhu cầu và đánh giá tác động.

## 10. Từ nguyên tắc đến yêu cầu chức năng và phi chức năng

### 10.1. Yêu cầu chức năng (functional requirements)

Là hành vi hệ thống cần thực hiện, ví dụ:

- Chỉ phát event hoàn thành khi bài được xác nhận hoàn thành.
- Không khởi tạo SDK tùy chọn trước khi kiểm tra điều kiện xử lý.
- Chỉ gửi báo cáo tiến độ đúng học viên hoặc người hướng dẫn được phân quyền.
- Cho phép người dùng truy cập kênh yêu cầu dữ liệu theo quy trình.
- Khi cập nhật dữ liệu nguồn, kích hoạt rà soát hoặc cập nhật chỉ số phái sinh liên quan.
- Thực thi hết hạn hoặc xóa theo lịch và ngoại lệ giữ đã được phê duyệt.

### 10.2. Yêu cầu phi chức năng (non-functional requirements)

Là ràng buộc chất lượng và kiểm soát:

- Khả năng truy vết mục đích và dữ liệu từ nguồn tới kho phụ thuộc.
- Giới hạn mặc định về quyền xem, độ chi tiết và thời hạn.
- Tính toàn vẹn và cập nhật của trạng thái lựa chọn.
- Thông tin quyền riêng tư dễ truy cập, phù hợp ngôn ngữ và thiết bị.
- Log không chứa payload cá nhân thừa.
- Có cách phát hiện trường hoặc người nhận ngoài schema được duyệt.
- Các thao tác xóa/hạn chế có thể được xác minh trên phạm vi được phép.

**Yêu cầu phi chức năng vẫn cần tiêu chí đo/kiểm thử.** “Phải bảo vệ tốt” không đủ để nghiệm thu.

### 10.3. Ma trận chuyển đổi nguyên tắc

| Nguyên tắc | Yêu cầu có thể triển khai | Cách nghiệm thu |
| --- | --- | --- |
| **Giới hạn mục đích** | Mỗi trường/event gắn với purpose_id và danh sách consumer được duyệt. | Đối chiếu schema và cấu hình; chặn mục đích chưa có review. |
| **Tối thiểu hóa** | Không thu trường GPS/click vi mô cho tiến độ. | Kiểm thử payload, cấu hình SDK, log và luồng phụ thuộc. |
| **Privacy by default** | Tính năng phân tích tùy chọn ở trạng thái phù hợp trước khi có lựa chọn hợp lệ. | Test người dùng mới, từ chối, thay đổi, mất kết nối. |
| **Minh bạch** | Thông tin về mục đích và dữ liệu hiển thị đúng điểm yêu cầu. | Kiểm thử UX và so khớp với data flow map. |
| **Consent/lựa chọn** | Nếu mục đích dựa trên consent, chỉ xử lý khi trạng thái phù hợp; hỗ trợ rút lại. | Test cả UI, API, SDK, job và bên nhận. |
| **Giới hạn chia sẻ** | Chỉ trả dữ liệu theo lớp/khóa và vai trò hợp lệ. | Test truy cập chéo lớp, quyền bị thu hồi và xuất dữ liệu. |
| **Giữ có hạn** | Mỗi tập có lịch giữ hoặc tiêu chí, owner, cơ chế dọn và ngoại lệ. | Kiểm tra TTL, batch job, nơi nhận, phục hồi. |
| **Quyền chủ thể** | Có đường tiếp nhận, xác minh, tìm dữ liệu và phản hồi phù hợp. | Test yêu cầu truy cập/sửa/xóa trong phạm vi và ngoại lệ. |
| **Trách nhiệm giải trình** | Quyết định, phiên bản và bằng chứng kiểm thử liên kết với yêu cầu. | Kiểm tra ma trận truy vết trước release. |

**Không được hiểu rằng purpose_id hay một cờ được lưu trong schema tự động đáp ứng nghĩa vụ pháp lý.** Đó là cơ chế kỹ thuật hỗ trợ một đánh giá có người chịu trách nhiệm.

## 11. Viết user story privacy theo đúng vai trò và mục tiêu

User story giúp đưa privacy vào backlog thay vì chỉ nằm ở một phụ lục pháp lý.

### 11.1. Mẫu viết

**Là [vai trò/chủ thể], tôi muốn [quyền hoặc hành vi kiểm soát], để [mục tiêu và lợi ích]**, kèm acceptance criteria nêu rõ tình huống bình thường, từ chối, lỗi và ngoại lệ.

Ví dụ:

> **Là học viên**, tôi muốn chỉ người hướng dẫn thuộc khóa mà tôi đang tham gia được xem dữ liệu tiến độ cần thiết của mình, để dữ liệu học tập không bị truy cập bởi người ngoài phạm vi.

Yêu cầu này còn cần kiểm tra: học viên học nhiều khóa, người hướng dẫn đổi lớp, tài khoản bị khóa, export CSV, API báo cáo và cache có tiếp tục giữ quyền cũ không?

### 11.2. Các user story minh họa

**Story A — Thu thập tối thiểu:** Là chủ sở hữu dịch vụ tiến độ, tôi muốn contract sự kiện chỉ chứa những trường đã được duyệt cho mục đích ghi tiến độ, để không tự động nhận dữ liệu định vị hoặc hành vi không cần thiết từ SDK.

**Story B — Minh bạch:** Là người học, tôi muốn nhìn thấy mô tả dễ hiểu về dữ liệu được ghi khi hoàn thành bài trước khi dùng tính năng có liên quan, để hiểu phạm vi xử lý và tìm được kênh thực hiện quyền.

**Story C — Chia sẻ đúng phạm vi:** Là người học, tôi muốn báo cáo lớp chỉ hiển thị dữ liệu được phép cho giảng viên của khóa đó, để giáo viên ở lớp khác không xem tiến độ của tôi.

**Story D — Rút lại lựa chọn:** Là người đã bật phân tích tùy chọn (trong tình huống hoạt động dựa vào consent), tôi muốn thay đổi lựa chọn và hệ thống không tiếp tục thu sự kiện cho mục đích đã rút lại theo điều kiện áp dụng.

**Story E — Lưu giữ:** Là chủ sở hữu dữ liệu, tôi muốn mỗi kho sự kiện có thời hạn đã phê duyệt và đường xử lý hết hạn, để không tích lũy dữ liệu thô không cần thiết.

**Story F — Hỗ trợ quyền:** Là người học, tôi muốn gửi yêu cầu xem hoặc sửa dữ liệu tiến độ qua kênh có kiểm soát, để không phải cung cấp giấy tờ nhiều hơn cần thiết hoặc gửi dữ liệu tới nhầm người.

### 11.3. Không nhất thiết mọi yêu cầu đều là story người dùng

Một số kiểm soát là **system constraints** hoặc **design requirements**:

- Không chấp nhận trường payload ngoài allowlist đã đánh giá.
- Có khả năng tra nguồn dữ liệu phái sinh.
- Mã hóa hoặc phân quyền các kho phù hợp với rủi ro.
- Không lưu bí mật xác thực trong log.
- Có cách xử lý các bản sao khi xóa hoặc khôi phục.

Chúng vẫn cần được đưa vào backlog và nghiệm thu, không được bỏ sót chỉ vì không có nhân vật sử dụng giao diện trực tiếp.

## 12. Acceptance criteria: điều kiện chấp nhận phải kiểm tra được

Một điều kiện chấp nhận tốt trả lời: **cho đầu vào và trạng thái cụ thể, hệ thống phải làm gì và không được làm gì?**

### 12.1. Mẫu Given–When–Then

~~~gherkin
Feature: Thu thập sự kiện hoàn thành bài tối thiểu

  Scenario: Hoàn thành bài bình thường
    Given học viên đã đăng nhập và đang học một bài hợp lệ
    When hệ thống xác nhận bài đã hoàn thành
    Then sự kiện tiến độ chỉ chứa các trường được duyệt trong hợp đồng
    And sự kiện không chứa GPS, nội dung rê chuột hoặc định danh quảng cáo
    And các hệ thống nhận chỉ tiếp cận trường cần cho mục đích được phê duyệt

  Scenario: Client gửi trường ngoài hợp đồng
    Given một client gửi sự kiện có trường không được duyệt
    When API kiểm tra schema của sự kiện
    Then trường đó không được lưu hay chuyển tiếp ngoài phạm vi
    And hệ thống xử lý lỗi theo hợp đồng và ghi log không chứa giá trị riêng tư

  Scenario: Người hướng dẫn yêu cầu dữ liệu ngoài lớp
    Given người hướng dẫn chỉ có quyền đối với khóa A
    When người đó yêu cầu báo cáo của khóa B
    Then API từ chối truy cập dữ liệu của khóa B
    And không đưa nội dung cá nhân vào phản hồi lỗi hoặc log
~~~

Đây là ví dụ cách viết test, không phải bộ tính năng đã được phê duyệt. Trong thực tế, các trường bắt buộc, điều kiện xử lý và phương án xử lý payload lỗi phải được xác định chính thức.

### 12.2. Tiêu chí không được mơ hồ

| Tiêu chí chưa đạt | Vấn đề | Tiêu chí tốt hơn |
| --- | --- | --- |
| “Phải tuân thủ privacy.” | Không biết kiểm thử gì. | “Không có trường ngoài schema cho mục đích tiến độ ở API và event.” |
| “Có màn hình đồng ý.” | Không rõ căn cứ, phạm vi, tác động. | “Nếu mục đích dựa vào consent, kiểm tra trạng thái trước điểm xử lý và ngừng theo trạng thái rút lại.” |
| “Dữ liệu được xóa thường xuyên.” | Không có lịch/nguồn để xác minh. | “Dữ liệu vượt lịch giữ được duyệt phải được nhận diện và xử lý theo job/ngoại lệ được xác định.” |
| “Chỉ nhân viên có quyền được xem.” | Không rõ quyền gì và tập nào. | “Đường truy vấn và xuất chỉ trả dữ liệu lớp/khóa mà tài khoản có quyền tại thời điểm truy cập.” |
| “Người dùng có thể thực hiện quyền.” | Không rõ thao tác và đầu mối. | “Có kênh nhận yêu cầu, phân loại, xác minh tương xứng, tra cứu nguồn và phản hồi đúng người.” |
| “Thông báo minh bạch.” | Không có chứng cứ về nội dung và thời điểm. | “Thông báo thể hiện dữ liệu/mục đích/bên nhận đúng như inventory và hiển thị tại điểm phù hợp.” |

### 12.3. Kịch bản tiêu cực bắt buộc cần xem

- Người dùng **chưa đăng nhập hoặc chưa có lựa chọn**.
- Người dùng đã **từ chối/rút lại** một mục đích tùy chọn có điều kiện consent.
- Client gửi **thêm trường không được duyệt**.
- Người dùng đã **hết quyền trong một lớp học**.
- Nhà cung cấp SDK mặc định **khởi tạo trước kiểm tra điều kiện**.
- Dữ liệu đã **hết lịch giữ** nhưng còn ở job, cache hoặc warehouse.
- Hệ thống **khôi phục từ backup** và có thể làm tái xuất hiện dữ liệu đã xử lý xóa/hạn chế.
- Người đại diện yêu cầu **ngoài phạm vi thẩm quyền**.
- Dữ liệu nguồn bị **đính chính** trong khi kết quả suy diễn chưa cập nhật.
- Hệ thống **mất kết nối tới nguồn trạng thái consent/quyền**.

Kiểm thử chỉ “happy path” thường bỏ qua chính các rủi ro quyền riêng tư quan trọng nhất.

## 13. Privacy by default ở mức yêu cầu

**Privacy by default** nghĩa là trạng thái mặc định của sản phẩm phải phù hợp với phạm vi xử lý cần thiết và điều kiện đã được xác định, không tự mở các hoạt động dư thừa chỉ vì chưa ai thay đổi cài đặt.

### 13.1. Ví dụ lựa chọn thiết kế

| Tính năng | Mặc định cần xem xét | Tình huống cần kiểm thử |
| --- | --- | --- |
| Hồ sơ học viên | Chỉ người liên quan được xem trong phạm vi phù hợp. | Người khác truy cập URL có ID đoán được. |
| Báo cáo lớp | Không hiển thị dữ liệu ngoài lớp/phân quyền. | Giảng viên đổi lớp; xuất CSV; cache. |
| Theo dõi tùy chọn | Không bắt đầu xử lý khi thiếu điều kiện hợp lệ. | Mở trang lần đầu, từ chối, mất kết nối. |
| Tệp hỗ trợ | Không công khai cho mọi thành viên nhóm. | Link chuyển tiếp, search index, attachment preview. |
| Xuất dữ liệu | Chỉ loại dữ liệu và người nhận được phép. | Địa chỉ mới, token hết hạn, trường của người thứ ba. |
| Lưu trữ sự kiện | Không giữ không thời hạn theo mặc định. | Bản sao và log sau thời hạn. |
| Gợi ý AI | Không mặc định suy diễn dữ liệu nhạy cảm ngoài mục đích. | Đầu vào tự do, nhãn mới, người nhận kết quả. |

Không thể chỉ yêu cầu “mặc định tắt mọi thứ” mà không xem xét chức năng cốt lõi, cơ sở và nghĩa vụ áp dụng. Mục tiêu là **chỉ xử lý những gì cần và được phép trong trạng thái xuất phát**.

### 13.2. Privacy by default phải ở phía hệ thống

Một công tắc trên UI không có giá trị nếu SDK vẫn gửi sự kiện hoặc job vẫn chạy. Yêu cầu phải chỉ rõ **điểm enforcement**: API gateway, event producer, ETL, service permission, data export, job scheduler, bên nhận và khôi phục.

## 14. Yêu cầu minh bạch và lựa chọn tại thời điểm thiết kế

Ở giai đoạn yêu cầu, nhóm phải biết **người dùng cần được cung cấp thông tin gì và khi nào**, không đợi UX viết một link footer.

### 14.1. Thông báo đúng ngữ cảnh

Nếu một tính năng dùng dữ liệu bài học để tạo gợi ý, cần đặt yêu cầu:

- Có lời giải thích ngắn về dữ liệu và mục đích ở bối cảnh phù hợp.
- Có đường tới thông tin đầy đủ về đơn vị xử lý, dữ liệu, nguồn, người nhận, lưu giữ và quyền theo yêu cầu áp dụng.
- Nội dung phù hợp với nhóm người học, ngôn ngữ và khả năng tiếp cận.
- Hệ thống ghi nhận phiên bản thông báo hoặc nội dung lựa chọn khi cần chứng minh.
- Có cơ chế cập nhật khi dữ liệu, bên nhận, mục đích hoặc điều kiện xử lý thay đổi.

### 14.2. Consent chỉ khi phù hợp

Consent là **một trong những căn cứ/điều kiện có thể liên quan**, không phải công tắc bắt buộc cho mọi hoạt động theo mọi luật. Trước khi viết user story “thêm consent modal”, nhóm phải xác định:

1. Mục đích xử lý cụ thể.
2. Căn cứ và điều kiện phù hợp theo khung pháp lý áp dụng.
3. Người có quyền đưa ra lựa chọn và phạm vi.
4. Cách trình bày dễ hiểu, không gây ép buộc.
5. Cách lưu và thực thi lựa chọn, thay đổi/rút lại khi quyền áp dụng.
6. Điều xảy ra với xử lý mới, dữ liệu cũ và các hệ thống bên nhận.

**Không suy “người dùng đã mở notice” là “đã đồng ý”.** Không tự ý đổi căn cứ xử lý sau khi người dùng rút consent nhằm bỏ qua lựa chọn họ đã thực hiện.

## 15. Yêu cầu lưu giữ, xóa và vòng đời dữ liệu

Chính sách retention không nên xuất hiện đầu tiên sau khi cơ sở dữ liệu đã chạy ổn định.

### 15.1. Mỗi loại dữ liệu nên có câu trả lời

- Dữ liệu được giữ vì mục đích nào và trong trạng thái nào?
- Có nghĩa vụ hoặc ngoại lệ lưu giữ được đánh giá không?
- Thời hạn cụ thể hoặc tiêu chí xác định thời hạn là gì?
- Đồng hồ lưu giữ bắt đầu từ sự kiện nào: tạo, hoàn thành khóa, đóng tài khoản hay xử lý xong vụ việc?
- Ai có thể phê duyệt ngoại lệ và khi nào được kết thúc?
- Dữ liệu đi vào những bản sao, cache, index, warehouse, log, bản xuất hoặc nhà cung cấp nào?
- Có cách xử lý khi hết thời hạn và cách xác minh không?
- Khôi phục từ backup có đưa dữ liệu đã xóa hoặc bị hạn chế trở lại không?

Không tự đưa ra con số 30/90/365 ngày chỉ vì dễ lập lịch; thời hạn phải dựa trên nghiệp vụ, rủi ro và quy định áp dụng.

### 15.2. Yêu cầu nghiệm thu minh họa

> “Mỗi luồng tạo dữ liệu sự kiện có retention_policy_ref được phê duyệt trước release. Job dọn dữ liệu phải nhận diện được bản ghi đủ điều kiện, tách ngoại lệ giữ hợp lệ, kiểm tra dữ liệu ở kho phụ thuộc và ghi bằng chứng thực thi tối thiểu. Khi phục hồi từ backup, hệ thống có cơ chế tái áp dụng trạng thái xóa/hạn chế theo thiết kế được duyệt.”

Yêu cầu này cần được cụ thể hóa theo kiến trúc thật; không nên hứa xóa ngay mọi byte trong sao lưu nếu chưa xác minh khả năng và nghĩa vụ giữ.

## 16. Yêu cầu quản lý chia sẻ, bên nhận và môi trường phụ thuộc

### 16.1. Phân quyền theo nhu cầu

Một yêu cầu “giảng viên được xem báo cáo” chưa đủ. Cần xác định:

- Giảng viên được xem **lớp/khóa nào**.
- Loại trường hoặc kết quả nào cần.
- Quyền thay đổi khi vai trò, lớp hoặc nhiệm vụ đổi.
- Export CSV và API có áp dụng **cùng giới hạn** không.
- Người dùng có thể bị lộ qua cache, tìm kiếm hoặc URL đoán được không.
- Việc chia sẻ có điều kiện thông báo hoặc quyền theo luật áp dụng không.

### 16.2. Bên thứ ba

Trước khi tích hợp nhà cung cấp phân tích, email, AI hay hỗ trợ:

- Xác định loại dữ liệu và mục đích bên nhận.
- Xem vai trò và trách nhiệm giữa các tổ chức theo hoạt động.
- Kiểm tra điều kiện hợp đồng, quyền truy cập, bên xử lý phụ trợ, khu vực xử lý.
- Xác định chính sách giữ, xóa và trợ giúp thực hiện quyền.
- Kiểm tra SDK/SDK default có thu ngoài danh sách dự kiến không.
- Có phương án kỹ thuật lọc tại nguồn trước khi gửi.
- Xem xét chuyển giao dữ liệu theo pháp luật áp dụng.

**Một hợp đồng bảo mật chung hoặc việc nhà cung cấp tự gọi là “privacy-friendly” không thay thế đánh giá luồng dữ liệu thực tế.**

### 16.3. Môi trường thử nghiệm và vận hành

Yêu cầu sản phẩm cần cân nhắc môi trường phát triển, thử nghiệm, staging, log và backup. Không mặc định clone dữ liệu thật sang mọi môi trường để thuận tiện. Ưu tiên dữ liệu giả hoặc dữ liệu đã giảm khả năng nhận diện khi phù hợp, cùng kiểm soát vòng đời dữ liệu thử nghiệm.

## 17. Nhận diện rủi ro quyền riêng tư ngay tại discovery

Cần phân biệt **privacy risk** với danh sách lỗ hổng kỹ thuật thuần túy. Rủi ro quyền riêng tư mô tả khả năng và hậu quả **một cá nhân bị ảnh hưởng tiêu cực bởi việc xử lý dữ liệu**, kể cả khi hệ thống không bị tấn công.

### 17.1. Một số mẫu rủi ro

| Nguy cơ | Ví dụ ở nền tảng học tập | Biện pháp xem xét ở giai đoạn yêu cầu |
| --- | --- | --- |
| **Thu quá mức** | SDK ghi vị trí và từng click dù chỉ cần trạng thái hoàn thành. | Giảm contract và tắt trường/SDK không cần. |
| **Mục đích bị mở rộng** | Tiến độ dùng để quảng cáo hoặc chấm điểm nhân sự. | Giới hạn consumer; review mục đích mới. |
| **Theo dõi quá chi tiết** | Ghi liên tục thời gian mở từng trang. | Giảm tần suất, độ chính xác, giữ ngắn hơn. |
| **Suy diễn sai** | Nhãn “nguy cơ bỏ học” bị coi là đánh giá chắc chắn. | Đánh giá chất lượng, quyền, hậu quả và giới hạn sử dụng. |
| **Tiết lộ qua người có quyền quá rộng** | Giảng viên lớp A xem được lớp B. | Phân quyền theo tài nguyên, test truy cập chéo. |
| **Tái nhận diện** | Dashboard nhóm rất nhỏ làm lộ cá nhân. | Thiết kế mức tổng hợp và ngưỡng công bố phù hợp. |
| **Lưu quá hạn** | Sự kiện thô tồn tại vô hạn trong warehouse. | Yêu cầu lịch giữ, chủ sở hữu và cách xóa. |
| **Mất quyền thực tế** | Công tắc từ chối không chặn job nền. | Kiểm soát enforcement và kiểm thử end-to-end. |
| **Bên nhận không rõ** | SDK gửi định danh sang đối tác ngoài phạm vi. | Rà soát tích hợp và danh sách trường trước release. |
| **Thiếu minh bạch** | Notice chỉ nói “cải thiện trải nghiệm”. | Yêu cầu mô tả loại dữ liệu, mục đích, người nhận và hệ quả. |

### 17.2. Rủi ro không phải chỉ số byte

Một trường dữ liệu cực nhạy cảm, nếu bị chia sẻ cho nhóm người rộng, có thể gây tác động nghiêm trọng hơn rất nhiều GB sự kiện không nhạy cảm được xử lý đúng phạm vi. Đánh giá cần xét **khả năng nhận diện, độ nhạy cảm, hệ quả, người bị ảnh hưởng, tần suất, bên nhận và tính không thể đảo ngược**.

### 17.3. Phương án giảm rủi ro theo thứ tự

Ưu tiên hỏi:

1. Có **tránh hoàn toàn hoạt động xử lý** không?
2. Có thể **giảm trường, độ chi tiết, tần suất hoặc thời gian** không?
3. Có thể **giữ dữ liệu cục bộ, dùng dữ liệu tổng hợp hoặc chỉ tính khi cần** không?
4. Có thể **giới hạn người nhận, phân quyền và mục đích** không?
5. Có thể bổ sung bảo vệ, giám sát và thực hiện quyền không?
6. Rủi ro còn lại có thể chấp nhận theo cơ chế phê duyệt đã xác định không?

Đừng xem “mã hóa dữ liệu” là lời giải duy nhất nếu chính hoạt động thu thập hoặc suy diễn không cần thiết.

## 18. Khi nào cần PIA/DPIA trong giai đoạn yêu cầu?

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)**, tùy khung quản trị và quy định áp dụng, là phương tiện đánh giá tác động và biện pháp giảm thiểu trước khi rủi ro bị cố định vào thiết kế.

Những đặc điểm có thể làm tăng nhu cầu xem xét gồm:

- Theo dõi hành vi ở quy mô lớn hoặc liên tục.
- Dữ liệu nhạy cảm, dữ liệu trẻ em và các nhóm dễ chịu tổn hại.
- Kết hợp nhiều nguồn hoặc tạo hồ sơ suy diễn.
- Quyết định tự động với hậu quả đáng kể.
- Công nghệ hoặc mục đích mới chưa có đánh giá phù hợp.
- Chia sẻ nhiều bên, chuyển giao phức tạp hoặc khả năng tái nhận diện.
- Không thể thực hiện quyền hoặc khó xóa sau khi dữ liệu phân tán.

**Có bắt buộc PIA/DPIA hay không, ngưỡng và quy trình cụ thể nào phải áp dụng là câu hỏi pháp lý theo bối cảnh**. Không được suy từ bảng ví dụ rằng mọi tính năng gợi ý đều cần cùng một tài liệu hoặc mọi tính năng không thuộc danh sách đều miễn đánh giá.

### 18.1. PIA tác động ngược lại yêu cầu thế nào?

Kết quả rà soát có thể dẫn tới:

- Bỏ thu một loại dữ liệu.
- Chuyển từ theo dõi chi tiết sang tính toán ở thiết bị/ngữ cảnh.
- Giảm số người nhận hoặc không gửi cho đối tác.
- Thêm lựa chọn/kiểm soát phù hợp, nhưng không coi đó là thay thế mọi biện pháp.
- Rút ngắn hoặc xác định lại lịch giữ.
- Thêm yêu cầu giải thích, kiểm chứng kết quả suy diễn hoặc quyền khiếu nại.
- Hoãn phát hành để hoàn tất điều kiện chưa có.
- Hủy tính năng nếu mục đích hoặc rủi ro không thể giải quyết phù hợp.

PIA **không nên là biểu mẫu ký cuối** khi mọi thiết kế đã cố định. Nó phải **thay đổi được yêu cầu**.

## 19. Ví dụ xuyên suốt: tính năng gợi ý học liệu

Giả sử product đề xuất: “Sau mỗi bài học, hệ thống gợi ý nội dung tiếp theo để người học không bỏ sót kiến thức.”

Nhóm ban đầu dự định dùng mọi sự kiện click, địa chỉ IP, vị trí GPS, nhật ký học tập ba năm và một nhà cung cấp mô hình bên ngoài.

### 19.1. Bước A — Làm rõ mục tiêu

Kết quả mong muốn: người học nhìn thấy **hai hoặc ba nội dung phù hợp để tiếp tục học**. Chỉ số thành công có thể là tỷ lệ người học mở gợi ý hoặc đánh giá hữu ích, theo cách đo không thu thập quá mức.

Câu hỏi: Có thật cần GPS, click vi mô và toàn bộ lịch sử nhiều năm để đạt kết quả này không? Có thể dùng **môn học, bài vừa hoàn thành và tiến độ trong khóa** hay không?

### 19.2. Bước B — So sánh phương án

| Phương án | Dữ liệu | Tác động cần đánh giá | Nhận xét |
| --- | --- | --- | --- |
| **Quy tắc theo bài vừa học** | Mã bài, chủ đề, trạng thái hoàn thành cần thiết. | Ít dữ liệu hơn, ít suy diễn cá nhân hơn. | Có thể phù hợp nếu chất lượng đủ. |
| **Cá nhân hóa theo tiến độ hiện tại** | Dữ liệu tiến độ trong khóa, chỉ số phù hợp. | Cần giải thích, giới hạn người nhận và lưu giữ. | Cần đánh giá trước khi triển khai. |
| **Hồ sơ hành vi dài hạn** | Sự kiện chi tiết qua nhiều năm và định danh. | Theo dõi rộng, liên kết lâu dài, khả năng suy diễn. | Phải chứng minh tính cần thiết và biện pháp. |
| **Gửi hồ sơ đầy đủ ra AI vendor** | Nhiều trường, nội dung và điểm số. | Bên nhận, hợp đồng, vùng xử lý, quyền và lưu giữ. | Không nên là mặc định nếu có cách ít dữ liệu hơn. |

Không kết luận phương án A luôn là phương án được chọn; cần đối chiếu mục đích, khả năng hoạt động, pháp luật và chất lượng. Tuy nhiên, **tính năng “thông minh” không tự chứng minh nhu cầu thu nhiều dữ liệu**.

### 19.3. Bước C — Chốt phạm vi yêu cầu minh họa

Giả sử sau đánh giá, nhóm chọn gợi ý dựa trên **tiến độ khóa hiện tại và chủ đề bài học**, tính kết quả khi người dùng mở chức năng. Không cần vị trí, email hay định danh quảng cáo trong payload mô hình.

**Những yêu cầu cần đưa vào backlog:**

- **PRIV-01:** Không có GPS hoặc raw mouse events trong luồng gợi ý.
- **PRIV-02:** Chỉ dùng dữ liệu tiến độ thuộc khóa và trường cần thiết được phê duyệt.
- **PRIV-03:** Mỗi người dùng chỉ xem gợi ý của tài khoản hợp lệ và không lộ kết quả của người khác.
- **PRIV-04:** Không chia sẻ dữ liệu cá nhân cho đối tác chưa được đánh giá/phê duyệt; nếu có vendor, lọc trường tại nguồn.
- **PRIV-05:** Có thông tin minh bạch và lựa chọn khi điều kiện xử lý áp dụng.
- **PRIV-06:** Định nghĩa dữ liệu kết quả, mức chính xác, thời gian tồn tại và cơ chế cập nhật.
- **PRIV-07:** Có đường xử lý khi tiến độ được sửa hoặc có yêu cầu xóa/hạn chế hợp lệ.
- **PRIV-08:** Log không ghi payload học tập chi tiết ngoài nhu cầu.
- **PRIV-09:** Thay đổi sang hồ sơ hành vi dài hạn là **trigger bắt buộc để review lại mục đích/PIA khi cần**, không tự động được bao phủ bởi phạm vi đã duyệt.

Các mã là **ví dụ quản lý**, không phải yêu cầu bắt buộc cho mọi sản phẩm.

### 19.4. Bước D — Tiêu chí chấp nhận cho tính năng

~~~gherkin
Feature: Gợi ý học liệu trong phạm vi được duyệt

  Scenario: Gợi ý từ tiến độ hiện tại
    Given người học có quyền truy cập khóa đang tham gia
    And chức năng gợi ý đã đáp ứng điều kiện xử lý áp dụng
    When người học mở khu vực gợi ý
    Then hệ thống chỉ lấy dữ liệu tiến độ và chủ đề cần thiết của khóa đó
    And không thu vị trí chính xác hoặc hoạt động chuột vi mô
    And chỉ trả về gợi ý dành cho chủ thể được xác thực

  Scenario: Một client cố gửi dữ liệu ngoài phạm vi
    Given API nhận payload gợi ý có định danh quảng cáo ngoài contract
    When API xác thực schema
    Then dữ liệu ngoài phạm vi không được lưu/chuyển tiếp
    And sự cố hợp đồng được ghi nhận bằng metadata tối thiểu

  Scenario: Dữ liệu nguồn được đính chính
    Given kết quả gợi ý đang phụ thuộc một trạng thái tiến độ sai
    When yêu cầu sửa dữ liệu nguồn được xử lý hợp lệ
    Then hệ thống xử lý kết quả gợi ý phụ thuộc theo chính sách được duyệt
    And không tiếp tục hiển thị kết quả lỗi thời ngoài phạm vi đã xác định
~~~

Những điều kiện trên phải được chuyển thành test phù hợp kiến trúc và chính sách thật. Nếu tính năng xử lý dữ liệu trẻ em hoặc có tác động quan trọng, cần bổ sung các kịch bản thích hợp.

## 20. Hợp đồng dữ liệu theo mục đích

Có thể xây một bản mô tả data contract kèm yêu cầu để kỹ thuật và QA cùng hiểu phạm vi.

~~~yaml
privacy_requirement:
  id: PRIV-RECO-001
  feature: course_learning_recommendations
  status: draft_requires_approval
  purpose: suggest_relevant_learning_content_in_current_course
  responsible_owner: assigned_learning_product_owner
  subjects:
    - learner
  authorized_processing_review: pending
  data_sources:
    - current_course_progress
    - lesson_topic_catalog
  allowed_data_categories:
    - learner_internal_reference
    - current_course_id
    - completed_lesson_ids
    - lesson_topic_ids
  prohibited_without_new_review:
    - precise_location
    - unrelated_device_identifiers
    - advertising_profile
    - raw_mouse_movements
    - unrelated_support_notes
  derived_data:
    - scoped_recommendation_result
  recipients:
    - authenticated_learner
    - approved_recommendation_service
  retention:
    reference: approved_recommendation_retention_required
    deletion_or_expiry_mechanism: required
  rights:
    source_correction_propagation: required
    request_handling_reference: approved_rights_process_required
  transparency:
    notice_version_reference: pending
    choice_or_consent_rule: determine_from_applicable_basis
  privacy_review_triggers:
    - new_purpose
    - new_field_or_data_source
    - long_term_profile
    - new_model_output_or_decision
    - new_external_recipient
    - extended_retention
~~~

Mẫu cố ý giữ các giá trị **pending/required** để minh họa rằng chưa đủ điều kiện. Không được đưa trực tiếp vào production hoặc coi tên biến “authorized” là sự phê duyệt thực tế.

## 21. Ma trận truy vết yêu cầu (requirements traceability matrix)

Một Privacy Requirement Traceability Matrix (PRTM) giúp nối từng yêu cầu với **mục đích, rủi ro, người chịu trách nhiệm, thiết kế, kiểm thử và bằng chứng**.

| ID | Nguồn/động lực | Yêu cầu cụ thể | Owner | Cách chứng minh |
| --- | --- | --- | --- | --- |
| **PRIV-01** | Tối thiểu hóa dữ liệu tiến độ. | Không ghi GPS/click vi mô ở luồng gợi ý. | Engineering/Data. | Schema test, payload scan phù hợp, review SDK. |
| **PRIV-02** | Giới hạn mục đích và truy cập. | Chỉ dùng tiến độ khóa hiện tại. | Product/Engineering. | Contract và test truy cập dữ liệu ngoài khóa. |
| **PRIV-03** | Bảo vệ cá nhân. | Người học không xem kết quả người khác. | Security/Engineering. | Kiểm thử quyền theo chủ thể/tài nguyên. |
| **PRIV-04** | Quản lý chia sẻ. | Chặn vendor chưa được đánh giá; lọc trường gửi. | Vendor owner/Engineering. | Danh mục bên nhận, cấu hình và kiểm thử luồng. |
| **PRIV-05** | Minh bạch và lựa chọn. | Thông tin/điều kiện trước xử lý mới phù hợp. | UX/Privacy/Product. | UX test, bản thông báo, test trạng thái. |
| **PRIV-06** | Quản lý dữ liệu suy diễn. | Kết quả có giới hạn, độ mới và lịch giữ. | Data/AI. | Pipeline review, expiry/recompute test. |
| **PRIV-07** | Hỗ trợ quyền chủ thể. | Sửa/xóa nguồn có đường xử lý kết quả phụ thuộc. | Data/Operations. | Data lineage và DSAR test. |
| **PRIV-08** | Giảm log và bảo mật. | Log không chứa dữ liệu học tập thô ngoài nhu cầu. | SRE/Security. | Kiểm tra cấu hình và log thử nghiệm. |
| **PRIV-09** | Quản lý thay đổi. | Mở rộng mục đích/dữ liệu phải review lại. | Product/Privacy. | Change-control gate và hồ sơ quyết định. |

Bảng minh họa chưa có tất cả cột, nhưng trong sản phẩm thật nên có **mã phiên bản, trạng thái, mức ưu tiên, phụ thuộc, loại kiểm thử, kết quả, bằng chứng và người phê duyệt**. Những yêu cầu chưa được xác minh không được đánh dấu “Pass” chỉ vì mã đã được merge.

### 21.1. Traceability là hai chiều

- Từ **mục đích/rủi ro** tìm được yêu cầu và test nào đang kiểm soát.
- Từ **một trường/SDK/API mới** tìm được yêu cầu và quyết định cho phép nguồn dữ liệu đó.
- Từ **một thất bại kiểm thử** xác định được rủi ro và owner phải xử lý.
- Từ **một thay đổi pháp luật hoặc mục đích** tìm được những story và điểm xử lý cần cập nhật.

Nếu chỉ lưu checklist trên một tài liệu nhưng không liên kết tới backlog và kiểm thử, nguy cơ yêu cầu bị quên trong phát triển vẫn cao.

## 22. Định nghĩa “Ready” và “Done” có điều kiện privacy

### 22.1. Definition of Ready (DoR)

Một story có xử lý dữ liệu cá nhân nên được xem là **sẵn sàng để phát triển** khi các thông tin cần thiết sau đã rõ ở mức phù hợp:

- Mục đích và phạm vi nghiệp vụ đã được mô tả cụ thể.
- Chủ thể dữ liệu, nguồn và các nhóm trường dự kiến đã được xác định.
- Điều kiện/căn cứ xử lý đã được đánh giá hoặc có kết luận rằng cần phê duyệt trước khi thực hiện.
- Có phương án giảm dữ liệu và giải thích vì sao cần những trường được chọn.
- Luồng dữ liệu, người nhận và kết quả suy diễn dự kiến đã được phác họa.
- Có rủi ro và phương án xử lý, PIA/DPIA nếu điều kiện áp dụng yêu cầu.
- Có những acceptance criteria bảo vệ privacy và chủ sở hữu các phần còn thiếu.
- Những mục **chưa rõ** được ghi là blocker/decision, không bị hiểu là đã đạt.

Không phải story hiển thị văn bản công khai cũng cần cùng hồ sơ như một tính năng AI xử lý dữ liệu trẻ em; mức công việc phải **tương xứng với rủi ro**.

### 22.2. Definition of Done (DoD)

Một story có dữ liệu cá nhân không nên coi hoàn tất chỉ vì UI hoạt động. Có thể yêu cầu:

- Schema/API/event khớp trường được duyệt, không thu thừa.
- Quyền truy cập, người nhận và mặc định được test.
- Thông báo/lựa chọn, nếu liên quan, khớp với hoạt động xử lý thật.
- Log, job nền và vendor không bỏ qua điều kiện xử lý.
- Retention và đường xóa/hạn chế được thiết kế hoặc có phụ thuộc rõ ràng chưa được bỏ qua.
- Dữ liệu suy diễn có chính sách cập nhật và giới hạn sử dụng.
- Tài liệu data flow và owner được cập nhật.
- Bằng chứng kiểm thử gắn với yêu cầu.
- Những chênh lệch được phê duyệt hoặc giữ trạng thái ngăn release khi cần.

**DoD không chứng minh đầy đủ mọi nghĩa vụ pháp lý**; nó là điểm kiểm soát dự án giúp các quyết định đã được đánh giá thực sự xuất hiện trong hệ thống.

## 23. Ưu tiên và quản lý phụ thuộc

Nhóm dự án có thể dùng MoSCoW, mức rủi ro hoặc các nhãn release blocker, nhưng không nên **biến nghĩa vụ bảo vệ dữ liệu thành “tính năng nice-to-have” vì không trực tiếp tạo doanh thu**.

### 23.1. Phân nhóm tham khảo

| Nhóm | Ví dụ |
| --- | --- |
| **Điều kiện chặn trước xử lý** | Mục đích và cơ sở chưa được đánh giá, vendor chưa đủ điều kiện, luồng đang thu dữ liệu ngoài phạm vi. |
| **Điều kiện kiểm thử trước release** | Phân quyền theo tài nguyên, không ghi payload thừa, SDK không tự thu trước điều kiện. |
| **Cần hoàn thành trong phạm vi tính năng** | Kênh minh bạch, lịch giữ, đường quyền, data inventory và hệ thống phụ thuộc. |
| **Cải thiện liên tục** | Cải thiện ngôn ngữ, dashboard theo dõi, tự động kiểm tra drift; không được dùng nhãn này để trì hoãn việc sửa vi phạm có rủi ro cao. |

Các nhãn phải dựa trên **mức rủi ro, nghĩa vụ và phụ thuộc**, không phải số giờ thực hiện.

### 23.2. Có thể xây song song nhưng không kích hoạt sớm

Một phần mã có thể được phát triển trong khi điều kiện xử lý còn đang đánh giá; nhưng **không được khẳng định dữ liệu có thể bắt đầu được thu/chia sẻ** cho tới khi đủ điều kiện và kiểm soát liên quan. Nên dùng feature flag, test data và các điểm chặn triển khai phù hợp để tránh kích hoạt luồng thật ngoài ý muốn.

## 24. Change control: privacy requirements không bất biến

Requirements thay đổi theo trải nghiệm người dùng, nhà cung cấp, công nghệ hoặc luật. Khi có thay đổi, cần đánh giá lại những quyết định đã có.

### 24.1. Những trigger thường gặp

- Thêm trường dữ liệu hoặc tăng độ chi tiết/tần suất.
- Thêm SDK, công cụ phân tích, AI model hoặc nhà cung cấp.
- Thêm người nhận hoặc chuyển dữ liệu tới khu vực khác.
- Dùng lại dữ liệu cho mục đích mới.
- Tạo nhãn suy diễn, profiling hoặc quyết định tự động mới.
- Mở rộng nhóm chủ thể, đặc biệt trẻ em.
- Kéo dài retention hoặc thay đổi cách xóa/backup.
- Thay quyền/consent hoặc cơ chế minh bạch.
- Phát hiện hệ thống thực tế thu dữ liệu khác PRD.
- Kết quả PIA/đánh giá quyền riêng tư hoặc pháp luật thay đổi.

### 24.2. Quy trình thay đổi

1. Người đề xuất ghi sự khác biệt giữa phạm vi cũ và mới.
2. Truy vết tới mục đích, danh mục trường, hệ thống và người nhận.
3. Đánh giá rủi ro, căn cứ/điều kiện và biện pháp giảm dữ liệu.
4. Xác định những yêu cầu và acceptance criteria phải sửa.
5. Cập nhật notice, lựa chọn, retention, DSAR và PIA khi cần.
6. Kiểm thử trước triển khai, kể cả dữ liệu đã phát sinh theo phiên bản trước.
7. Phê duyệt và lưu quyết định, phiên bản, bằng chứng phù hợp.
8. Theo dõi drift sau release.

**Không mặc định rằng feature flag tắt ở UI nghĩa là SDK không chạy**, hoặc một trường chỉ được thêm để debug nên không cần rà soát.

~~~mermaid
flowchart TD
    A["Product đề xuất tính năng/thay đổi"] --> B["Xác định mục đích, chủ thể và dữ liệu"]
    B --> C["Phác họa data flow và consumer"]
    C --> D["Đánh giá nhu cầu, điều kiện, rủi ro"]
    D --> E{"Đủ thông tin và điều kiện?"}
    E -- "Chưa" --> F["Giảm phạm vi, làm rõ, đánh giá thêm hoặc dừng"]
    F --> B
    E -- "Có" --> G["Viết privacy requirements và acceptance criteria"]
    G --> H["Gắn owner, traceability và test"]
    H --> I["Thiết kế/triển khai với privacy by default"]
    I --> J["Kiểm tra cả tình huống lỗi và phụ thuộc"]
    J --> K{"Đạt điều kiện release?"}
    K -- "Chưa" --> L["Khắc phục, không kích hoạt luồng chưa đủ điều kiện"]
    L --> I
    K -- "Đạt" --> M["Phát hành đúng phạm vi"]
    M --> N["Giám sát và rà soát lại khi thay đổi"]
~~~

## 25. Mẫu hồ sơ yêu cầu quyền riêng tư

Một tài liệu ngắn nhưng đầy đủ trường cốt lõi có thể hỗ trợ nhóm review từ đầu.

~~~yaml
privacy_requirements_review:
  feature_id: learning_recommendations_v1
  feature_owner: assigned_product_owner
  status: discovery
  problem_statement: "Gợi ý tài liệu sau bài học"
  intended_outcome: "Giúp học viên tiếp tục học nội dung phù hợp"
  data_subjects:
    - learner
  purpose:
    id: scoped_course_recommendations
    description: "Đề xuất học liệu cho khóa hiện tại"
    prohibited_secondary_uses:
      - external_advertising
      - employment_scoring
  applicable_processing_conditions:
    legal_privacy_review: pending
    consent_or_other_choice_assessment: pending
  data_inventory:
    inputs:
      - current_course_progress
      - lesson_topic_catalog
    observed_events:
      - lesson_completed_event
    inferred_outputs:
      - scoped_recommendation
    excluded:
      - precise_location
      - advertising_identifier
      - raw_mouse_movement
  data_flow:
    source_owner: assigned_learning_service
    destinations:
      - approved_recommendation_service
    external_recipient_review: required_if_added
  safeguards:
    access_scope: authenticated_learner_only
    logging_policy: no_raw_learning_payload_in_logs
    retention_ref: pending_approval
    derived_data_update_ref: pending_approval
    rights_support_ref: pending_approval
    notice_ref: pending_approval
  risk:
    initial_assessment: pending
    pia_dpia_screening: pending
    residual_risk_owner: assigned_accountable_role
  testing:
    contract_test: required
    access_control_test: required
    negative_path_test: required
    retention_test: required
    rights_dependency_test: required
  release_gate:
    privacy_requirements_approved: false
    unresolved_blockers:
      - processing_conditions
      - retention
      - transparency
~~~

**Đây là cấu trúc minh họa**, không phải quyết định phê duyệt hay cấu hình được triển khai. Cần thay các giá trị pending/required bằng kết quả có căn cứ, hoặc giữ hạng mục chưa đủ điều kiện ở trạng thái chưa được kích hoạt.

## 26. Đo mức độ privacy được đưa vào yêu cầu

Các chỉ số tốt không chỉ đếm số buổi họp hoặc số checklist đã ký.

| Chỉ số | Cách đo | Cảnh báo diễn giải |
| --- | --- | --- |
| **Tỷ lệ story xử lý dữ liệu có mục đích được xác minh** | Story đã có mục đích được review / story xử lý dữ liệu trong phạm vi. | Mẫu số phải bao gồm cả SDK/job nền, không chỉ UI. |
| **Tỷ lệ trường có lý do cần thiết** | Trường đã được đánh giá / tổng trường đã nhận diện. | “Chưa đánh giá” không bằng “cần thiết”. |
| **Số thay đổi bị phát hiện muộn** | Mục đích/trường/người nhận mới xuất hiện sau development gate. | Có thể tăng khi khả năng kiểm tra tốt hơn. |
| **Tỷ lệ story có negative-path acceptance criteria** | Story được test tình huống từ chối/lỗi/ngoại lệ / story liên quan. | Không đánh giá bằng số lượng test nếu test sai vấn đề. |
| **Tỷ lệ luồng có retention và owner** | Luồng có lịch giữ được đánh giá và người phụ trách / tổng luồng. | Cần xét dữ liệu phái sinh và bản sao. |
| **Số sai lệch PRD–data flow sau phát hành** | Trường, mục đích hoặc người nhận thực tế khác yêu cầu. | Đây là dấu hiệu cần điều tra, không chỉ cập nhật tài liệu. |
| **Tỷ lệ yêu cầu có traceability** | Yêu cầu gắn quyết định/test/bằng chứng / yêu cầu trong phạm vi. | Đừng coi link tới issue đóng là bằng chứng test đạt. |
| **Tỷ lệ change review trước bật tính năng** | Thay đổi liên quan privacy được review trước xử lý thật / tổng thay đổi liên quan. | Không tự coi thay đổi chưa kiểm kê là không có rủi ro. |

Mục tiêu “100% checkbox được tick” có thể trở thành hình thức. Cần đánh giá **chất lượng lý do, tính đúng của hệ thống và việc xử lý các khoảng trống**.

## 27. Những sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách tốt hơn |
| --- | --- | --- |
| “Privacy là việc của Legal trước khi publish.” | Phát hiện muộn khi API và kho đã cố định. | Rà soát từ discovery/refinement và ở mỗi thay đổi đáng kể. |
| “Có consent modal là xong.” | Consent không phải căn cứ duy nhất, không thay thế tối thiểu hóa và quyền. | Xác định mục đích, cơ sở, thông tin và enforcement. |
| “Dữ liệu có sẵn nên dùng lại được.” | Mục đích mới có thể không thuộc phạm vi ban đầu. | Review mục đích và điều kiện tái sử dụng. |
| “Mã hóa tốt nên không có vấn đề quyền riêng tư.” | Vẫn có thể thu/giữ/chia sẻ quá mức. | Đánh giá nhu cầu và tác động lên cá nhân. |
| “Thu càng nhiều càng giúp AI chính xác.” | Tăng theo dõi, suy diễn và dữ liệu phụ thuộc mà chưa chứng minh lợi ích. | So sánh phương án ít dữ liệu và đánh giá chất lượng/độ cần thiết. |
| “Trường tùy chọn có thể để trống nên không cần review.” | Khi được điền vẫn là xử lý dữ liệu, có thể nhạy cảm. | Xác định mục đích, thông tin, nguồn, quyền và retention. |
| “Privacy requirement là 'phải tuân thủ luật'.” | Không thể viết test hoặc phân công owner. | Chuyển thành hành vi, điều kiện và bằng chứng cụ thể. |
| “Chỉ cần kiểm tra happy path.” | Bỏ qua từ chối, lỗi đồng bộ, user khác, backup. | Viết negative-path acceptance criteria. |
| “Xóa ở DB chính là xong.” | Warehouse, log, cache, backup và bên nhận có thể còn. | Xác định lineage và đường xử lý phụ thuộc từ requirements. |
| “Đổi SDK không cần sửa PRD.” | SDK có thể tăng trường, người nhận, phạm vi. | Dùng trigger change review trước tích hợp. |
| “Chỉ người dùng đăng nhập là chủ thể dữ liệu.” | Dữ liệu từ trường và người khác có thể được xử lý. | Kiểm kê cả nguồn gián tiếp, trẻ em và đối tượng thứ ba. |
| “PIA làm sau sẽ ít cản trở.” | Thiết kế đã khó sửa, rủi ro còn lớn. | Sàng lọc và đánh giá đúng giai đoạn khi cần. |
| “Một tài liệu được phê duyệt là hệ thống đã đạt.” | Nội dung có thể không khớp triển khai. | Traceability và kiểm thử end-to-end. |
| “Rủi ro còn lại có thể bỏ qua vì mục tiêu kinh doanh.” | Không giải quyết nghĩa vụ hoặc tác động thực tế. | Xử lý và phê duyệt theo thẩm quyền/điều kiện; dừng nếu không đủ. |

## 28. Tình huống luyện tập

### Tình huống A — Biểu mẫu đăng ký thêm ngày sinh

Product muốn thu ngày sinh để “cá nhân hóa trải nghiệm”, dù tính năng trước mắt chỉ cần gửi email đăng nhập.

**Câu hỏi:** Ở giai đoạn yêu cầu, nhóm nên làm gì?

**Gợi ý:** Yêu cầu mục đích cụ thể, mức tuổi/độ chính xác có thật cần không, phương án không thu hoặc thu có điều kiện, nhóm chủ thể (có trẻ em không), người nhận, retention, minh bạch và căn cứ/điều kiện. Không tự thêm trường chỉ vì “sau này có thể dùng”.

### Tình huống B — Analytics SDK mặc định gửi mọi sự kiện

Nhóm kỹ thuật nói “SDK chỉ thu metadata, chúng ta có thể lọc ở warehouse sau”.

**Câu hỏi:** Cách đó đã thể hiện tối thiểu hóa từ đầu chưa?

**Gợi ý:** Cần xem điểm thu, trường cụ thể và nhà cung cấp. **Lọc sau khi đã gửi/thu** có thể không giải quyết việc xử lý ngoài phạm vi. Đưa yêu cầu lọc/chặn tại nguồn, schema, cấu hình SDK và kiểm thử điều kiện trước thu.

### Tình huống C — Người hướng dẫn cần xem tiến độ

PRD ghi “tất cả giáo viên được xem tiến độ của học viên để hỗ trợ học tập”.

**Câu hỏi:** Thiếu gì?

**Gợi ý:** Cần mô tả **lớp/khóa nào, trường nào, mục đích gì, lúc nào, người đại diện hoặc người hướng dẫn được phân quyền ra sao**, quyền khi đổi lớp, export, cache và quyền của người học. “Giáo viên” không phải phạm vi truy cập đủ cụ thể.

### Tình huống D — Mục đích mới trên dữ liệu cũ

Tổ chức muốn dùng dữ liệu tiến độ cũ để đánh giá khả năng được tuyển dụng.

**Câu hỏi:** Chỉ thêm một user story và dòng notice mới có đủ không?

**Gợi ý:** Không. Cần xem lại mục đích, điều kiện xử lý, sự phù hợp và kỳ vọng người dùng, tính cần thiết, bên nhận, hệ quả, dữ liệu suy diễn, quyền và PIA/DPIA khi cần. Một số thiết kế có thể phải dừng hoặc thay hoàn toàn.

### Tình huống E — Giữ event thô ba năm vì tiện

Data team yêu cầu giữ mọi click ba năm để thử nghiệm mô hình chưa được thiết kế.

**Câu hỏi:** Yêu cầu retention cần viết như thế nào?

**Gợi ý:** Xác định mục đích, nhu cầu và lựa chọn ít dữ liệu hơn; xem thời hạn từ kết quả đánh giá, phân biệt dữ liệu thô/tổng hợp, có owner, lịch dọn, hệ thống phụ thuộc và trigger review cho mục đích mới. Không tự cho phép giữ dài chỉ vì “có thể có ích”.

### Tình huống F — Tắt phân tích nhưng job vẫn chạy

UX đã thiết kế công tắc lựa chọn cho phân tích tùy chọn, nhưng job ETL không biết trạng thái người dùng.

**Câu hỏi:** Requirements thiếu gì?

**Gợi ý:** Thiếu **cơ chế enforcement** theo từng điểm xử lý và tiêu chí kiểm thử trạng thái từ chối/rút lại, offline, mất kết nối, job xếp hàng và bên nhận. UI một mình không đủ.

### Tình huống G — Sửa dữ liệu nguồn nhưng kết quả AI không đổi

Học viên đính chính thời điểm hoàn thành bài, nhưng nhãn “chậm tiến độ” được tạo từ dữ liệu cũ vẫn nằm trong dashboard cố vấn.

**Câu hỏi:** Cần bổ sung yêu cầu nào?

**Gợi ý:** Data lineage, cơ chế vô hiệu/tính lại kết quả phụ thuộc, độ mới, phạm vi quyền, đường xử lý đính chính và kiểm thử kết quả cũ.

### Tình huống H — Lấy dữ liệu thật cho môi trường test

Nhóm phát triển nói họ cần sao chép toàn bộ hồ sơ người học sang staging để dễ test mọi trường hợp.

**Câu hỏi:** Những phương án và kiểm soát nào cần đặt từ requirements?

**Gợi ý:** Dữ liệu giả, tập thử nghiệm có phạm vi, giảm nhận diện khi phù hợp, kiểm soát quyền/vùng xử lý, lịch xóa, bản sao và yêu cầu kiểm thử không cần dữ liệu thật. Nếu thực sự phải dùng dữ liệu cá nhân, cần đánh giá mục đích, điều kiện và rủi ro.

### Tình huống I — Tính năng cho trẻ em

Nhóm sản phẩm muốn công cụ gợi ý học liệu dùng camera để “ước lượng mức tập trung” của học sinh.

**Câu hỏi:** Rà soát privacy ở yêu cầu cần chú trọng gì?

**Gợi ý:** Xác định mức cần thiết và giải pháp không dùng camera, dữ liệu nhạy cảm/suy diễn có thể phát sinh, tính chính xác và tác động, độ tuổi, đại diện, minh bạch, quyền/lựa chọn, lưu giữ, người nhận, rủi ro và sàng lọc PIA/DPIA. Không mặc định một checkbox giải quyết mọi vấn đề.

### Tình huống J — Thay vendor trước ngày phát hành

Một tuần trước release, nhà cung cấp AI đổi vùng lưu trữ và bổ sung dịch vụ phụ trợ nhận dữ liệu.

**Câu hỏi:** Có cần mở lại privacy requirements?

**Gợi ý:** Có kích hoạt review vì nơi xử lý và người nhận thay đổi. Kiểm tra hợp đồng, nhóm dữ liệu, điều kiện chuyển giao, quyền, lịch giữ, thông báo, PIA và những chặn release cần thiết. Không giả định tên API không đổi nghĩa là rủi ro không đổi.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao “tuân thủ quyền riêng tư” chưa phải acceptance criterion tốt?

*Gợi ý:* Không có trạng thái, hành vi, phạm vi hoặc phép thử có thể xác minh; cần chuyển thành điều kiện kỹ thuật/nghiệp vụ cụ thể dựa trên kết quả đánh giá.

**Câu 2.** Có thể coi một trường dữ liệu đã tồn tại là được tự do dùng cho mục đích mới không?

*Gợi ý:* Không. Cần xem giới hạn mục đích, sự tương thích, cơ sở/điều kiện, minh bạch và quyền trước khi tái sử dụng.

**Câu 3.** Vì sao quyền riêng tư phải được đánh giá cả ở dữ liệu phái sinh?

*Gợi ý:* Kết quả tính toán/suy diễn vẫn có thể là dữ liệu cá nhân và tác động tới cách người học được đối xử.

**Câu 4.** Chức năng có công tắc từ chối nhưng vẫn gửi event trước khi kiểm tra lựa chọn. Đã đạt privacy by default chưa?

*Gợi ý:* Chưa, nếu hoạt động yêu cầu điều kiện trước xử lý mà hệ thống vẫn thu/gửi. Cần kiểm soát tại điểm phát sinh và bên nhận.

**Câu 5.** Vì sao một story về phân quyền cần test cả export CSV và cache?

*Gợi ý:* Dữ liệu có thể được tiết lộ qua đường khác ngoài giao diện chính; quyền phải được thực thi xuyên suốt.

**Câu 6.** Privacy và security khác nhau ở câu hỏi nào?

*Gợi ý:* Security hỏi bảo vệ dữ liệu như thế nào; privacy còn hỏi dữ liệu có nên thu/tạo/dùng/chia sẻ/giữ cho mục đích đó hay không.

**Câu 7.** Khi nào nên xem xét PIA/DPIA?

*Gợi ý:* Khi luật, quy mô, loại dữ liệu, công nghệ, hoạt động suy diễn/quyết định hoặc mức rủi ro đòi hỏi; sàng lọc từ yêu cầu để có thể thay đổi thiết kế.

**Câu 8.** Có phải tất cả yêu cầu mới đều cần consent?

*Gợi ý:* Không. Cần xác định căn cứ và điều kiện xử lý theo pháp luật áp dụng; consent không tự là căn cứ duy nhất hoặc luôn phù hợp.

**Câu 9.** Thế nào là yêu cầu privacy có thể truy vết?

*Gợi ý:* Liên kết với mục đích/rủi ro đã xác định, owner, thiết kế, acceptance criteria, test và kết quả/bằng chứng tương ứng.

**Câu 10.** Vì sao phải xem retention và quyền chủ thể ở giai đoạn requirements?

*Gợi ý:* Sau khi dữ liệu phân tán vào warehouse, log, cache, backup hoặc bên nhận, khả năng xác định nơi lưu và thực hiện quyền có thể rất khó bổ sung.

## 30. Checklist dùng cho buổi refinement hoặc phê duyệt yêu cầu

- [ ] Vấn đề sản phẩm, người dùng và **mục đích cụ thể** đã được ghi nhận, không dùng mô tả chung như “cải thiện trải nghiệm”.
- [ ] Đã xác định nhóm chủ thể dữ liệu, bao gồm người bị ảnh hưởng gián tiếp và người cần bảo vệ đặc biệt nếu có.
- [ ] Đã đối chiếu phạm vi xử lý mới với mục đích và dữ liệu hiện có; không mặc định quyền tái sử dụng.
- [ ] Căn cứ/điều kiện xử lý theo luật áp dụng đã được người có trách nhiệm đánh giá hoặc đánh dấu chờ phê duyệt rõ ràng.
- [ ] Đã lập danh sách trường cần thu/nhận/tạo với mục đích, nguồn, độ chi tiết và lý do cần thiết.
- [ ] Có phương án loại bỏ/giảm dữ liệu, tần suất, số bản sao và thời gian lưu trước khi chốt kiến trúc.
- [ ] Đã xem dữ liệu suy diễn, profiling, AI và hậu quả có thể có cho cá nhân.
- [ ] Có data flow map sơ bộ gồm API, SDK, ETL, warehouse, log, cache, backup, bản xuất và bên nhận liên quan.
- [ ] Người dùng và nhân viên chỉ được truy cập dữ liệu cần thiết theo mục đích, vai trò và tài nguyên.
- [ ] Nhà cung cấp, bên nhận, phạm vi dữ liệu và vùng xử lý đã được đánh giá trước tích hợp thực tế.
- [ ] Có yêu cầu privacy by default ở điểm thu và điểm thực thi, không chỉ trên UI.
- [ ] Thông báo minh bạch, kênh quyền và lựa chọn/consent được xác định theo điều kiện áp dụng.
- [ ] Trường hợp từ chối/rút lại lựa chọn có đường chặn API, SDK, job và bên nhận khi liên quan.
- [ ] Có retention/expiry hoặc tiêu chí giữ, chủ sở hữu, ngoại lệ và kế hoạch xử lý bản sao.
- [ ] Có đường hỗ trợ các quyền chủ thể dữ liệu trong phạm vi áp dụng, bao gồm dữ liệu phái sinh và nguồn liên quan.
- [ ] Kịch bản người dùng khác, quyền hết hạn, lỗi mạng, job nền, cache và phục hồi từ backup được xem xét.
- [ ] Rủi ro quyền riêng tư đã được nhận diện, mức tác động và biện pháp giảm thiểu có người chịu trách nhiệm.
- [ ] Đã sàng lọc PIA/DPIA hoặc đánh giá bổ sung khi tính chất hoạt động yêu cầu.
- [ ] Mỗi requirement có ID, owner, mức ưu tiên, trạng thái, acceptance criteria và phương thức kiểm thử.
- [ ] Những giả định chưa có căn cứ được ghi rõ, không biến thành tuyên bố đã phê duyệt.
- [ ] Có Definition of Ready/Done và điều kiện chặn xử lý thật nếu thiếu điều kiện quan trọng.
- [ ] Quy trình change control bao phủ trường mới, mục đích, vendor, người nhận, AI, retention và quyền.
- [ ] Có cách kiểm tra triển khai thực tế đúng với PRD, thông báo và mục đích đã đánh giá.
- [ ] Có kế hoạch theo dõi drift sau phát hành và cập nhật tài liệu/kiểm soát khi hoạt động đổi.

## 31. Tổng kết

**Đưa privacy vào giai đoạn yêu cầu** là chuyển các nguyên tắc bảo vệ dữ liệu thành **quyết định sản phẩm rõ ràng, yêu cầu chức năng/phi chức năng cụ thể, acceptance criteria kiểm thử được và điều kiện phê duyệt có thể truy vết**. Việc này bắt đầu từ mục đích, nhóm chủ thể, loại dữ liệu và các phương án giảm dữ liệu, rồi mở rộng sang quyền truy cập, người nhận, minh bạch, lựa chọn, lưu giữ, xóa và rủi ro của kết quả suy diễn.

Một yêu cầu privacy hiệu quả không chỉ nói **“phải bảo vệ người dùng”** mà xác định **hệ thống sẽ không thu gì, sẽ xử lý dữ liệu nào trong phạm vi nào, ai có quyền, khi nào dừng và bằng chứng nào chứng minh điều đó**. Khi mục đích hoặc luồng dữ liệu thay đổi, yêu cầu, thiết kế, thông báo và kiểm thử phải được xem xét lại.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, đây là cách hiện thực hóa **Privacy by Design** xuyên suốt vòng đời dữ liệu: **nghĩ đúng trước khi thu, giới hạn trước khi chia sẻ, thiết kế quyền trước khi dữ liệu phân tán và có phương án xóa trước khi dữ liệu tích lũy**.

**Thước đo quan trọng không phải số lượng checkbox privacy trong PRD, mà là liệu sản phẩm được xây và vận hành có thật sự xử lý ít dữ liệu cần thiết hơn, đúng mục đích hơn, có thể giải thích và kiểm chứng được hay không.**
