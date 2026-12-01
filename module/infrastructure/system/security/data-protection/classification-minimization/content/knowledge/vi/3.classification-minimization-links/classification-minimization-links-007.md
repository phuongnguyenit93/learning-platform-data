# Minimization và privacy

## 1. Vì sao tối thiểu hóa dữ liệu là một phần của bảo vệ quyền riêng tư?

Giả sử một nền tảng học tập muốn biết khóa học nào đang được nhiều người hoàn thành. Nhóm phát triển đề xuất thu email, địa chỉ IP, tọa độ GPS, mã thiết bị, thời điểm mở từng trang và nội dung mọi câu trả lời của từng người học. Trong khi đó, báo cáo sản phẩm chỉ cần **số lượt hoàn thành theo khóa học và theo tháng**.

Ngay cả khi toàn bộ dữ liệu được mã hóa và chỉ nhân viên có quyền mới xem được, hệ thống vẫn biết quá nhiều về hành vi cá nhân so với mục đích báo cáo. Nếu cơ sở dữ liệu bị lộ, quyền truy cập bị lạm dụng, mục đích phân tích thay đổi hoặc dữ liệu bị ghép với nguồn khác, mức độ ảnh hưởng có thể vượt xa nhu cầu ban đầu.

**Data minimization (tối thiểu hóa dữ liệu)** giúp giảm những rủi ro đó bằng cách giới hạn dữ liệu được thu thập, sử dụng, chia sẻ và lưu giữ ở mức cần thiết cho mục đích cụ thể. Đây là một cơ chế quan trọng của **privacy (quyền riêng tư/bảo vệ dữ liệu cá nhân)**, nhưng privacy còn rộng hơn: con người phải được đối xử phù hợp về cách thông tin về họ được xử lý, trong bối cảnh, kỳ vọng và các quyền áp dụng.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, mối liên hệ này tạo nền tảng để thiết kế chính sách từ **kiểm kê và phân loại dữ liệu**, xác định mục đích và phạm vi chia sẻ, đến **masking, giới hạn thu thập, retention, xóa dữ liệu** và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

Sau bài học, người học có thể:

- Giải thích vì sao giảm lượng dữ liệu có thể giảm tác động tới privacy ngay cả khi hệ thống chưa gặp sự cố an ninh.
- Phân biệt minimization, bảo mật thông tin, phân loại dữ liệu, giới hạn mục đích, ẩn danh hóa và các quyền đối với dữ liệu cá nhân.
- Đặt yêu cầu minimization vào từng điểm của luồng dữ liệu: thu thập, xử lý, chia sẻ, giám sát, phân tích, sao lưu và xóa.
- Đánh giá khi nào cần dữ liệu cá nhân ở cấp người dùng, khi nào số liệu tổng hợp hoặc kết quả xác minh là đủ.
- Thiết kế ví dụ API, sự kiện analytics và chính sách kiểm soát để hỗ trợ nguyên tắc privacy by design.
- Xác định các rủi ro còn lại như tái nhận diện, suy luận nhạy cảm, sử dụng sai mục đích và lưu giữ quá hạn.

## 2. Ba khái niệm liên quan nhưng không đồng nhất

### 2.1. Privacy quan tâm đến điều gì?

Privacy không chỉ là “giữ bí mật” dữ liệu. Một hệ thống có thể bảo vệ dữ liệu trước hacker nhưng vẫn gây hại nếu âm thầm thu thông tin không liên quan, theo dõi người dùng quá chi tiết, chia sẻ dữ liệu vượt kỳ vọng hợp lý hoặc giữ dữ liệu sau khi mục đích kết thúc.

Một số câu hỏi privacy cần trả lời:

1. Người dùng có hiểu **dữ liệu nào** đang được xử lý và **vì sao** không?
2. Mục đích đó có cụ thể, phù hợp và có căn cứ xử lý áp dụng không?
3. Dữ liệu có thực sự cần thiết và tương xứng với mục đích không?
4. Việc xử lý có thể gây suy luận, phân biệt đối xử, giám sát quá mức hoặc tiết lộ thông tin ngoài ngữ cảnh không?
5. Dữ liệu được chia sẻ với ai, được sử dụng lại thế nào và tồn tại đến bao giờ?
6. Khi áp dụng, người dùng có thể thực hiện các quyền như tiếp cận, chỉnh sửa, yêu cầu xóa hoặc phản đối việc xử lý bằng quy trình phù hợp không?

Tập câu hỏi cụ thể và quyền pháp lý phụ thuộc hệ thống pháp luật, loại dữ liệu, bối cảnh và quan hệ giữa các bên. Việc liệt kê câu hỏi ở đây là phương pháp thiết kế; không mặc định mọi quyền hay cơ sở pháp lý đều áp dụng giống nhau ở mọi quốc gia.

### 2.2. Minimization quan tâm đến điều gì?

Minimization trả lời một câu hỏi hẹp nhưng có sức ảnh hưởng lớn: **để đạt mục đích đã xác định, hệ thống thực sự cần bao nhiêu dữ liệu, chi tiết đến mức nào, cho bao nhiêu người nhận và trong bao lâu?**

Nó gồm các quyết định:

- **Có cần dữ liệu hay không?** Bỏ các trường không hỗ trợ mục đích.
- **Cần mức chi tiết nào?** Chỉ dùng trạng thái “đủ điều kiện”, vùng địa lý hoặc số đếm khi phù hợp, thay vì giá trị gốc đầy đủ.
- **Cần vào lúc nào?** Thu tại thời điểm phát sinh nhu cầu, không tích lũy vô thời hạn để phòng tương lai.
- **Cần sử dụng và truyền cho ai?** Cắt giảm trường trong API, event, báo cáo và dữ liệu đối tác.
- **Cần lưu trong bao lâu?** Hết mục đích và hết nghĩa vụ lưu giữ thì xử lý xóa/ẩn danh hóa theo chính sách.

“Ít dữ liệu” không phải mục tiêu độc lập với chức năng. Hệ thống phải vẫn **đủ dữ liệu** để thực hiện nghiệp vụ, an toàn, chất lượng và các nghĩa vụ có liên quan.

### 2.3. Phân loại dữ liệu và security bổ sung như thế nào?

| Khái niệm | Câu hỏi chính | Ví dụ | Giới hạn nếu chỉ dùng riêng |
| --- | --- | --- | --- |
| **Privacy** | Cách xử lý thông tin về con người có phù hợp mục đích, bối cảnh, quyền và kỳ vọng hợp lý không? | Không theo dõi chi tiết lịch sử học nếu chỉ cần tỷ lệ hoàn thành khóa | Phải được hiện thực bằng quy trình, thiết kế và kiểm soát cụ thể |
| **Data minimization** | Có thể đạt mục đích bằng ít dữ liệu, ít chi tiết, ít chia sẻ và thời gian ngắn hơn không? | Chỉ thu số đếm hoàn thành theo khóa | Không tự đảm bảo tính hợp pháp, công bằng hay an toàn của phần dữ liệu còn lại |
| **Data classification** | Dữ liệu nhạy cảm đến đâu, có nghĩa vụ đặc biệt nào? | Nhãn `CONFIDENTIAL` cho email; nhãn cao hơn cho dữ liệu xác minh đặc biệt | Gắn nhãn không tự quyết định có nên thu dữ liệu hay không |
| **Security** | Ai được truy cập, sửa đổi hoặc làm gián đoạn dữ liệu, bằng cách nào? | Kiểm soát quyền, mã hóa, giám sát truy cập | Dữ liệu được bảo vệ kỹ vẫn có thể bị thu thập hoặc sử dụng quá mức |
| **Purpose limitation** | Dữ liệu được sử dụng cho mục đích đã xác định như thế nào? | Dùng email để gửi tài liệu học, không mặc nhiên dùng cho mục đích khác | Dù mục đích hợp lệ, lượng dữ liệu cho mục đích đó vẫn có thể quá lớn |
| **Storage limitation/retention** | Bao giờ cần chấm dứt lưu trữ dạng nhận diện được? | Xóa dữ liệu tạm hết hạn | Dữ liệu có thể đã bị thu quá mức trước khi retention phát huy tác dụng |

Ví dụ, **mã hóa 100% địa chỉ GPS không làm cho việc thu GPS liên tục trở thành cần thiết** nếu sản phẩm chỉ phân nhóm người dùng theo tỉnh thành. Ngược lại, **bỏ GPS** không có nghĩa dữ liệu email còn lại có thể được gửi công khai hoặc lưu không thời hạn.

## 3. Tối thiểu hóa làm giảm những rủi ro privacy nào?

Rủi ro quyền riêng tư không chỉ xuất hiện khi bị tấn công. Chúng cũng có thể xuất hiện trong quy trình hoạt động bình thường nếu thiết kế yêu cầu hoặc lan truyền quá nhiều dữ liệu cá nhân.

### 3.1. Bốn con đường gây hại

| Con đường | Ví dụ rủi ro | Minimization giúp gì? |
| --- | --- | --- |
| **Quan sát quá mức** | Ứng dụng ghi lại từng vị trí chính xác dù chỉ cần nơi giao dịch | Giảm tần suất, thời gian hoặc độ chính xác; loại bỏ dữ liệu không cần |
| **Suy luận và ghép nối** | Kết hợp thời gian truy cập, địa chỉ IP và lịch sử học để đoán sinh hoạt cá nhân | Giảm thuộc tính liên kết, hạn chế độ chi tiết và dữ liệu dẫn xuất |
| **Dùng sai hoặc vượt mục đích** | Hồ sơ hỗ trợ được tái sử dụng để đánh giá nhân viên hoặc lập hồ sơ tiếp thị | Tách dữ liệu theo mục đích, hạn chế người nhận và thời hạn |
| **Lộ lọt hoặc truy cập vượt phạm vi** | Xuất hàng loạt dữ liệu định danh khách hàng, để lộ bản sao thử nghiệm | Thu và lưu ít hơn; hạn chế trường khi xuất, kiểm soát bản sao |

Minimization giảm **bề mặt dữ liệu có thể bị tác động**. Nếu không có dữ liệu vị trí chi tiết, các bên không thể lấy chính dữ liệu vị trí đó từ hệ thống. Tuy vậy, nguy cơ không biến mất: thông tin còn lại vẫn có thể bị liên kết với nguồn khác hoặc suy luận ra dữ liệu nhạy cảm.

### 3.2. Những chiều làm tăng “dấu chân dữ liệu”

Có thể dùng mô hình tư duy sau để đánh giá rủi ro, **không phải công thức tính rủi ro chuẩn hóa**:

```text
Dấu chân dữ liệu cần bảo vệ phụ thuộc vào:
  số lượng người/bản ghi
  x số loại thuộc tính
  x độ chi tiết và khả năng liên kết/tái nhận diện
  x thời gian dữ liệu tồn tại
  x số lượng hệ thống và người nhận
  x mức độ có thể truy cập, sao chép và suy luận
```

Phép nhân chỉ mang tính trực giác, vì các yếu tố không độc lập và không có chung đơn vị đo. Nó nhắc đội ngũ rằng cắt một trường khỏi biểu mẫu chưa đủ nếu trường đó đã được ghi ở mười hệ thống khác, hoặc nếu dữ liệu được giữ thêm nhiều năm.

Ví dụ:

- **Giảm độ chi tiết:** tỉnh/thành thay cho tọa độ mỗi giây.
- **Giảm khả năng liên kết:** báo cáo số đếm không mang mã định danh cá nhân, nếu mục đích cho phép.
- **Giảm số người nhận:** dịch vụ email chỉ nhận địa chỉ và mẫu thư cần gửi.
- **Giảm thời gian:** xóa bản tạm và token khi hết hiệu lực.
- **Giảm số bản sao:** dùng sự kiện tối thiểu thay cho sao chép toàn bộ đối tượng khách hàng.

### 3.3. Mối quan hệ với privacy by design

**Privacy by design** là cách đặt yêu cầu quyền riêng tư ngay từ lúc xác định sản phẩm, dữ liệu và kiến trúc. Minimization đặc biệt hiệu quả ở bước này vì nó có thể **ngăn dữ liệu phát sinh** thay vì chỉ thêm biện pháp bảo vệ sau khi dữ liệu đã được thu.

Chuỗi quyết định gợi ý:

1. Mô tả mục đích và kết quả cần đạt.
2. Liệt kê dữ liệu tối thiểu hỗ trợ kết quả đó.
3. Tìm cách thay thế bằng dữ liệu ít nhạy cảm hơn hoặc phép tính tại nguồn.
4. Xác định nơi xử lý, ai nhận, thời điểm và retention.
5. Phân loại dữ liệu còn lại, xác định quyền truy cập, log và kiểm soát bảo mật.
6. Kiểm tra rủi ro suy luận, ghép nối, việc sử dụng về sau và khả năng thực hiện các quyền liên quan.
7. Theo dõi sau khi vận hành; cập nhật khi chức năng hoặc mục đích thay đổi.

Đây là hoạt động lặp lại. Hệ thống có thể thu thập đúng lượng dữ liệu khi ra mắt nhưng trở nên dư thừa nếu chức năng bị hủy hoặc mục đích phân tích đổi.

## 4. Kết nối minimization với các nguyên tắc privacy

### 4.1. Giới hạn mục đích

Mục đích cần được diễn đạt đủ cụ thể để đánh giá tính cần thiết. “Cải thiện dịch vụ” là một câu quá rộng nếu dùng để hợp thức hóa việc lưu toàn bộ hành vi người học. Có thể tách thành những mục đích kiểm chứng được:

- Tính tỷ lệ hoàn thành của từng khóa học.
- Gửi nhắc lịch cho người học đã đăng ký.
- Gợi ý bài kế tiếp dựa trên tiến độ của chính người học.
- Phát hiện truy cập bất thường để bảo vệ tài khoản.

Mỗi mục đích có thể cần bộ dữ liệu, thời hạn, mức truy cập và người nhận khác nhau. Không nên gộp mọi hoạt động vào một “bộ hồ sơ tổng hợp” rồi cho nhiều nhóm cùng sử dụng.

### 4.2. Minh bạch và kỳ vọng của người dùng

Ngay cả khi lượng dữ liệu nhỏ, người dùng vẫn có thể bị bất ngờ hoặc chịu tác động nếu dữ liệu được sử dụng ngoài kỳ vọng. Ví dụ, chỉ một trường “điểm bài kiểm tra” cũng có thể bị dùng để xếp hạng hoặc đưa ra quyết định ảnh hưởng đáng kể đến cá nhân.

Do đó, minimization cần đi cùng việc giải thích mục đích, phạm vi sử dụng và thay đổi có liên quan theo yêu cầu áp dụng. **Thu ít không thay thế minh bạch**; minh bạch cũng không phải giấy phép để thu mọi thứ.

### 4.3. Căn cứ xử lý và sự đồng ý

Một hoạt động xử lý dữ liệu cá nhân phải có căn cứ phù hợp theo pháp luật áp dụng. **Sự đồng ý** có thể là một căn cứ trong một số tình huống, nhưng không phải cơ chế chung cho mọi xử lý và không tự làm dữ liệu dư thừa trở nên cần thiết. Ngược lại, một hoạt động có căn cứ pháp lý khác vẫn cần đánh giá lượng dữ liệu và giới hạn mục đích.

Ví dụ: khi giao sách in, địa chỉ giao hàng có thể cần để thực hiện đơn hàng. Địa chỉ đó không đương nhiên cần được giữ để lập hồ sơ hành vi mua sắm không giới hạn. Đối với việc sử dụng cho mục đích mới, cần đánh giá lại căn cứ và thông báo/quy trình phù hợp.

### 4.4. Tính chính xác và quyền đối với dữ liệu

Thu ít hơn có thể giảm số trường phải chỉnh sửa và quản lý, nhưng thông tin còn lại cần **chính xác đủ cho mục đích**. Nếu địa chỉ giao hàng bị rút ngắn đến mức không thể giao hàng, đó là thu thập thiếu. Nếu chỉ cần xác định người dùng đã đủ tuổi, việc lưu trạng thái xác minh đúng đắn có thể tốt hơn lưu ngày sinh chi tiết vô thời hạn.

Tùy quy định áp dụng, hệ thống cần hỗ trợ các yêu cầu như truy cập, sửa, xóa hoặc hạn chế xử lý. Dữ liệu càng ít phân tán, việc xác định vị trí và xử lý yêu cầu càng có thể đơn giản hơn. Nhưng vẫn phải quản lý dữ liệu trong bản sao, cache, hệ thống báo cáo và ở các bên nhận dữ liệu.

### 4.5. Giới hạn thời gian lưu giữ

Thu thập ít dữ liệu tại thời điểm đăng ký nhưng giữ mãi mọi sự kiện tương tác không phải thực hành minimization tốt. Nhiều loại dữ liệu chỉ có giá trị trong một khoảng ngắn: token xác minh, log kỹ thuật, bộ nhớ đệm phiên hoặc bản xuất phục vụ một tác vụ cụ thể.

**Retention** nên liên kết với mục đích, điểm bắt đầu tính thời hạn, ngoại lệ lưu giữ và hành động khi hết hạn. Những nghĩa vụ đặc biệt như kế toán, kiểm toán hoặc xử lý tranh chấp có thể yêu cầu giữ dữ liệu lâu hơn; cần xác định riêng phạm vi và điều kiện của ngoại lệ đó.

## 5. Cách đặt minimization vào luồng dữ liệu

Privacy cần được thực thi qua nhiều lớp kỹ thuật và vận hành. Nếu chỉ rút ngắn form nhưng hệ thống vẫn ghi nguyên payload vào log hoặc gửi toàn bộ hồ sơ cho đối tác, tổng lượng dữ liệu và nguy cơ sử dụng vượt mục đích có thể gần như không đổi.

| Giai đoạn | Câu hỏi privacy | Biện pháp minimization | Biện pháp bổ trợ |
| --- | --- | --- | --- |
| Thu thập | Trường này có liên quan trực tiếp và cần thiết không? | Bỏ trường, thu khi cần, giảm độ chi tiết | Thông báo mục đích, xác thực tính hợp lệ |
| Xử lý | Có thể tạo kết quả mà không lưu dữ liệu gốc? | Xử lý tạm, tính toán tại nguồn, chỉ giữ kết quả | Phân quyền, giám sát mục đích sử dụng |
| Lưu trữ | Loại dữ liệu nào cần tồn tại? | Giảm số trường, tách kho nhạy cảm, không lưu bản tạm | Mã hóa, phân loại, quản lý khóa |
| Truy vấn/API | Người nhận có cần toàn bộ đối tượng? | Projection, row filter, masking | Xác thực, kiểm soát quyền theo ngữ cảnh |
| Chia sẻ | Bên thứ ba cần dữ liệu nào và trong bao lâu? | Hợp đồng API tối thiểu, giảm định danh, giới hạn bản xuất | Thỏa thuận, kiểm soát người nhận |
| Analytics | Mục tiêu có đạt bằng số liệu tổng hợp không? | Tổng hợp, hạn chế định danh, cửa sổ thời gian phù hợp | Kiểm tra tái nhận diện, giới hạn truy vấn |
| Log/giám sát | Có phải ghi toàn bộ yêu cầu? | Allowlist thuộc tính kỹ thuật, loại bí mật và payload | Truy cập log có kiểm soát, retention |
| Sao lưu/kiểm thử | Có thể dùng dữ liệu tổng hợp giả lập? | Bản thử nghiệm tổng hợp; giới hạn snapshot | Mã hóa, quyền truy cập, vòng đời bản sao |
| Kết thúc vòng đời | Dữ liệu còn cần thiết không? | TTL, lịch xóa, ẩn danh hóa nếu phù hợp | Cơ chế kiểm chứng xóa và quản lý ngoại lệ |

### 5.1. Từ mục đích tới hợp đồng dữ liệu

Ví dụ một đội sản phẩm cần báo cáo số học viên hoàn thành khóa học theo ngày. Hãy tách những gì **phải biết để tính toán** khỏi những gì **không cần đưa vào báo cáo cuối cùng**.

| Dữ liệu | Báo cáo theo khóa/ngày cần? | Ghi chú |
| --- | --- | --- |
| `course_id` | Có | Phân biệt khóa học |
| Ngày hoàn thành | Có | Có thể quy về ngày thay vì timestamp chính xác đến mili giây |
| Số lượt hoặc số người hoàn thành | Có | Phải xác định rõ cách đếm |
| Email người học | Không cần trong kết quả báo cáo | Tránh chuyển sang hệ phân tích nếu không có mục đích khác được duyệt |
| Địa chỉ IP | Không | Không cần để đếm hoàn thành |
| GPS chính xác | Không | Không liên quan đến chỉ số đã xác định |
| Nội dung bài làm | Không | Không cần cho thống kê hoàn thành |
| Mã định danh người học | Có thể cần ở một bước đếm duy nhất | Nếu cần khử trùng lặp, xử lý tại nguồn hoặc dùng cơ chế đếm được thiết kế riêng |

Chú ý một bẫy: báo cáo “số lượt hoàn thành” và báo cáo “số người hoàn thành duy nhất” có yêu cầu dữ liệu khác nhau. Nếu cần đếm duy nhất, có thể phải xác định trùng lặp trước khi tổng hợp. Giải pháp hợp lý là thực hiện khử trùng lặp ở hệ thống nghiệp vụ có quyền và chỉ phát **số đếm** sang hệ thống analytics; không nhất thiết chuyển toàn bộ định danh qua kho dữ liệu phân tích.

### 5.2. Kiến trúc minh họa: tính tại nguồn, chỉ chia sẻ kết quả cần thiết

```mermaid
flowchart LR
    U["Người học"] --> APP["Ứng dụng học"]
    APP --> OP[("Kho nghiệp vụ<br/>dữ liệu chi tiết có kiểm soát")]
    OP --> RULE["Bộ xử lý completion<br/>kiểm tra quyền và mục đích"]
    RULE --> AGG["Tổng hợp/khử trùng lặp<br/>tại vùng tin cậy"]
    AGG -->|"'course_id, date, count'"| BI["Báo cáo sản phẩm"]
    OP --> LIFE["Retention, yêu cầu xóa,<br/>bản sao được quản lý"]
    RULE -->|"'event_type, outcome, request_id'"| LOG["Log giới hạn dữ liệu"]
```

Sơ đồ là một phương án, không phải kiến trúc chuẩn bắt buộc. Kho nghiệp vụ vẫn có thể cần lưu bản ghi cá nhân để phục vụ học tập, chứng chỉ hoặc lịch sử của người học. Điểm cần kiểm tra là **mục đích phân tích sản phẩm có thực sự cần mang toàn bộ dữ liệu cá nhân sang môi trường báo cáo hay không**.

Nếu biểu đồ chỉ công bố số liệu ở nhóm quá nhỏ, người xem có thể suy luận kết quả của một người cụ thể. Vì vậy, trước khi chia sẻ bảng tổng hợp, cần đánh giá ngưỡng kích thước nhóm, các chiều lọc, chuỗi truy vấn liên tiếp và dữ liệu bổ trợ. Không nên gắn nhãn “ẩn danh” cho mọi bảng có cột `count`.

## 6. Những mẫu thiết kế kỹ thuật hữu ích

### 6.1. Chỉ thu trường phục vụ chức năng hiện tại

Giả sử endpoint đăng ký nhận bản tin chỉ cần email. Một request tối thiểu có thể là:

```json
{
  "email": "reader@example.test"
}
```

Một request chứa thêm tên pháp lý, nghề nghiệp, ngày sinh và tọa độ cần được xem xét lại. **DTO tách theo mục đích** giúp giới hạn trường đầu vào và tránh vô tình dùng lại một đối tượng “profile” lớn.

Ví dụ Java:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record SubscribeNewsletterRequest(
    @NotBlank @Email String email
) {}
```

Đây chỉ là DTO minh họa; hệ thống thực tế còn cần xử lý xác minh địa chỉ, chống lạm dụng và các yêu cầu tương ứng. Giá trị email vẫn là dữ liệu cần bảo vệ, dù request chỉ có một trường.

### 6.2. Tránh gửi hồ sơ đầy đủ trong event

**Thiết kế dễ gây thu thập và chia sẻ quá mức:**

```json
{
  "event": "course_completed",
  "user": {
    "email": "learner@example.test",
    "phone": "+84000000000",
    "birthDate": "1998-01-01",
    "homeAddress": "Example address"
  },
  "courseId": "COURSE-17",
  "completedAt": "2026-11-30T10:00:00Z"
}
```

Nếu mục đích là tạo dashboard số lượt hoàn thành theo ngày, event cho bên báo cáo có thể được thay bằng bản tổng hợp:

```json
{
  "metric": "course_completions",
  "courseId": "COURSE-17",
  "date": "2026-11-30",
  "count": 48
}
```

Ví dụ này giả định hệ thống nguồn đã đếm đúng theo định nghĩa nghiệp vụ và không cần định danh người học ở hệ thống nhận. Nếu sản phẩm muốn gợi ý nội dung riêng cho từng người, một luồng khác có thể cần `learner_id` và dữ liệu tiến độ; cần chính sách riêng cho mục đích đó. **Không nên phá chức năng cá nhân hóa hợp lệ bằng cách giả định mọi dữ liệu đều phải tổng hợp**.

### 6.3. Truy vấn theo mục đích và phép chiếu trường

Đối với danh sách khóa học của một người học, endpoint chỉ cần các trường hiển thị trên giao diện:

```sql
SELECT course_id, course_title, completion_percent
FROM learner_course_progress
WHERE learner_id = :verified_learner_id;
```

`verified_learner_id` phải được lấy từ danh tính và phạm vi đã xác thực, không tin dữ liệu do client tự khai. Phép chiếu dữ liệu là minimization; điều kiện truy cập là security. Hai biện pháp cần phối hợp, vì truy vấn chỉ chọn ba cột vẫn có thể vi phạm privacy nếu người gọi không có quyền xem tiến độ của người khác.

### 6.4. Log chỉ ghi điều cần thiết để vận hành

Ví dụ không phù hợp:

```java
// Tránh: có thể ghi dữ liệu cá nhân, token hoặc nội dung riêng tư.
log.info("request: {}", request);
```

Phương án tập trung vào thông tin kỹ thuật:

```java
log.info(
    "course_completion requestId={} courseId={} result={}",
    requestId,
    courseId,
    "accepted"
);
```

Ngay cả `requestId` và `courseId` vẫn cần được xem xét theo bối cảnh. Log phải có chính sách truy cập và retention riêng; tránh kết hợp các định danh kỹ thuật thành lịch sử hành vi theo người dùng nếu không có mục đích phù hợp.

### 6.5. Giữ lại ít thông tin hơn từ kết quả xác minh

Một số nghiệp vụ yêu cầu xác minh điều kiện, nhưng bên yêu cầu xác minh không nhất thiết cần mọi tài liệu gốc. Ví dụ, để biết người học có đủ tuổi tham gia một chương trình, ứng dụng có thể nhận kết quả:

```json
{
  "eligibility": "eligible",
  "verificationMethod": "approved-provider",
  "verifiedAt": "2026-11-30",
  "expiresAt": "2027-11-30"
}
```

Đây là cấu trúc ví dụ. Quy trình kiểm tra điều kiện, lưu bằng chứng, khả năng kiểm toán và thời hạn cụ thể phụ thuộc nghĩa vụ áp dụng; không được giả định mọi chương trình đều có thể xóa ngay tài liệu xác minh hoặc chỉ giữ một cờ boolean.

## 7. Minimization và các kỹ thuật bảo vệ khác

Minimization không có nghĩa là bỏ qua công nghệ bảo vệ dữ liệu. Mỗi biện pháp giải quyết một vấn đề khác nhau:

| Kỹ thuật | Tác dụng chính | Có thay thế minimization không? |
| --- | --- | --- |
| **Mã hóa** | Bảo vệ dữ liệu khi lưu/truyền trước các truy cập không phù hợp | Không; dữ liệu sau giải mã vẫn có thể bị sử dụng quá mức |
| **Masking khi hiển thị** | Giảm giá trị lộ ra cho người xem | Không; backend có thể vẫn lưu dữ liệu gốc |
| **Tokenization** | Thay giá trị nhạy cảm bằng mã tham chiếu | Không tự động; kho ánh xạ và khả năng liên kết vẫn cần bảo vệ |
| **Pseudonymization** | Giảm hiển thị định danh trực tiếp, vẫn có khả năng liên kết khi tồn tại thông tin bổ trợ | Không; nhiều trường hợp vẫn là dữ liệu cá nhân |
| **Tổng hợp** | Biến dữ liệu cá thể thành chỉ số nhóm | Có thể giảm nhu cầu chia sẻ dữ liệu cá nhân, nhưng cần kiểm tra rủi ro suy luận |
| **Differential privacy** | Cung cấp bảo đảm thống kê về ảnh hưởng của từng bản ghi với giả định và tham số được thiết kế đúng | Là cơ chế bổ trợ trong phân tích; không tự chứng minh mục đích thu thập ban đầu hợp lệ |
| **RBAC/ABAC** | Hạn chế người nào được dùng tài nguyên trong điều kiện nào | Không; một người có quyền vẫn có thể nhận nhiều dữ liệu hơn mức cần |
| **Retention và xóa** | Hạn chế thời gian dữ liệu còn tồn tại | Là một phần của minimization theo vòng đời, nhưng không sửa được việc thu thập thừa ban đầu |

Đối với differential privacy, không nên tự nhận “đã bảo đảm riêng tư” chỉ vì thêm nhiễu ngẫu nhiên vào số đếm. Bảo đảm phụ thuộc vào mô hình đe dọa, cơ chế, cách quản lý privacy budget, cách phát hành kết quả và giả định triển khai.

### 7.1. Ẩn danh hóa và tái nhận diện

Một tập dữ liệu bỏ tên, email, số điện thoại **chưa chắc đã vô danh**. Ngày sinh, địa chỉ, thời gian hoạt động, lịch sử học hoặc các giá trị hiếm có thể liên kết với dữ liệu công khai để suy ra danh tính.

Ví dụ: một nhóm có đúng một người học hoàn thành một khóa chuyên biệt trong một ngày. Báo cáo “1 người hoàn thành” có thể tiết lộ hoạt động của người đó nếu người xem đã biết danh sách học viên. Vì vậy, mức tổng hợp cần được đánh giá dựa trên nhóm người, các bộ lọc, dữ liệu khác sẵn có và nguy cơ suy luận qua nhiều báo cáo.

Phân loại dữ liệu cần được **đánh giá lại sau biến đổi**, nhưng không tự động hạ nhãn vì dữ liệu đã đổi tên cột, được băm hoặc đã được đưa vào báo cáo tổng hợp.

## 8. Tình huống thực hành: phân tích mức độ hoàn thành khóa học

### 8.1. Bài toán

Một nhóm sản phẩm muốn đo:

1. Tỷ lệ học viên hoàn thành từng khóa theo tháng.
2. Số lượt học bị gián đoạn để ưu tiên cải thiện trải nghiệm.
3. Gợi ý bài học kế tiếp cho người dùng đang đăng nhập.

Nhóm dự kiến đưa toàn bộ clickstream, địa chỉ IP, định danh thiết bị, thời gian từng lần mở trang, vị trí và câu trả lời bài tập vào data lake, giữ vô thời hạn.

Ba mục đích trên **không cần cùng một bộ dữ liệu**.

### 8.2. Phân tích mục đích và dữ liệu

| Mục đích | Dữ liệu có thể cần | Có thể loại/giảm | Nơi xử lý phù hợp |
| --- | --- | --- | --- |
| Tỷ lệ hoàn thành theo khóa/tháng | `course_id`, số người bắt đầu và hoàn thành theo định nghĩa; tháng | Email, số điện thoại, GPS, nội dung bài làm | Tổng hợp tại nguồn; báo cáo chỉ nhận kết quả |
| Đo gián đoạn luồng học | Loại bước, mã lỗi, thời gian ở mức cần cho đo lường; số đếm phiên/luồng theo chính sách | Nội dung bài, thông tin liên lạc, dữ liệu vị trí chi tiết | Telemetry giới hạn trường và retention |
| Gợi ý bài tiếp theo cho cá nhân | Mã người học và trạng thái tiến độ cần thiết | Địa chỉ nhà, số điện thoại, giấy tờ, GPS nếu không liên quan | Dịch vụ đề xuất có quyền trong phạm vi tài khoản |

Mục đích thứ ba có thể cần dữ liệu cấp người dùng. Điều này không vi phạm minimization nếu dữ liệu đó là cần thiết, có căn cứ, được giới hạn và người dùng được xử lý phù hợp theo các yêu cầu áp dụng. Ngược lại, việc tái sử dụng lịch sử tiến độ để suy ra tình trạng sức khỏe hoặc đánh giá ngoài phạm vi học tập có thể phát sinh mục đích và rủi ro mới.

### 8.3. Thiết kế lại pipeline

**Bước 1 — Kiểm kê:** xác định nơi đang sinh `course_completed`, `lesson_opened` và `quiz_submitted`; liệt kê cột, nơi lưu, các bên nhận và thời hạn.

**Bước 2 — Phân tách mục đích:** pipeline báo cáo nhận số đếm theo khóa/ngày hoặc tháng; pipeline gợi ý cá nhân chỉ có quyền với trạng thái tiến độ cần thiết và trong phạm vi người dùng.

**Bước 3 — Xử lý tại nguồn:** ứng dụng có thể cần biết người nào hoàn thành để tính chứng chỉ và chống đếm trùng. Việc giữ danh tính tại kho nghiệp vụ không có nghĩa data lake báo cáo cũng cần toàn bộ danh tính.

**Bước 4 — Giảm metadata:** không mặc định thu GPS, fingerprint thiết bị, toàn bộ IP hoặc nội dung bài làm vào event báo cáo. Với tín hiệu an ninh, tách mục đích và retention phù hợp.

**Bước 5 — Kiểm tra suy luận:** báo cáo nhóm nhỏ, lọc liên tiếp theo thời gian/khu vực và thông tin công khai về học viên có thể dẫn đến tái nhận diện.

**Bước 6 — Retention và xóa:** event thô nếu thực sự cần được giữ có thời hạn riêng; bảng tổng hợp, cache, bản xuất, log, bản sao lưu và dữ liệu thử nghiệm cần quản lý vòng đời.

**Bước 7 — Đánh giá theo thay đổi:** khi nhóm muốn dùng dữ liệu để dự đoán nguy cơ bỏ học hoặc phân nhóm người dùng, phải đánh giá mục đích mới, dữ liệu mới thực sự cần, độ phù hợp và các rủi ro privacy; không mặc định tái sử dụng mọi dữ liệu cũ.

### 8.4. Hai kết quả cần kiểm tra

Hệ thống phải trả lời đồng thời:

- **Kết quả nghiệp vụ có đủ tốt?** Báo cáo có tính đúng tỷ lệ hoàn thành, cảnh báo lỗi có đủ tín hiệu để sửa, gợi ý bài có sử dụng đúng tiến độ?
- **Dữ liệu có được giới hạn phù hợp?** Kho báo cáo có còn email/GPS không cần thiết không, event có gửi quá nhiều trường không, bản sao có retention và quyền rõ ràng không?

Giảm số trường mà làm sai tỷ lệ hoàn thành hoặc mất khả năng phát hiện lỗi quan trọng là một thiết kế chưa hoàn chỉnh. Có thể cần bổ sung trường **có căn cứ**, thay đổi phép tính hoặc triển khai khử trùng lặp tại nguồn, thay vì quay về thu và lưu tất cả.

## 9. Công cụ quản trị và cách đánh giá một quyết định

### 9.1. Hồ sơ quyết định dữ liệu

Đối với một tập dữ liệu hoặc chức năng, nhóm sản phẩm có thể dùng mẫu sau:

```yaml
data_decision:
  feature: course_completion_dashboard
  owner: learning-product
  purpose: report_monthly_completion_rate
  data_needed:
    - course_id
    - month
    - started_count
    - completed_count
  excluded:
    - email
    - precise_location
    - quiz_answer_text
  processing: aggregate_in_operational_system
  recipients:
    - reporting_service
  classification: INTERNAL
  retention_policy: monthly-report-policy
  review_trigger:
    - purpose_changed
    - new_data_recipient
    - new_linkability_risk
```

Các giá trị là **minh họa**, chưa phải chính sách chính thức. Nhãn `INTERNAL` ở đây không thể áp dụng máy móc cho mọi báo cáo: nếu chỉ số nhóm nhỏ cho phép suy luận thông tin riêng tư, nhãn và kiểm soát có thể phải chặt hơn. Chính sách retention phải được xác định theo nghĩa vụ và bối cảnh thực tế.

Hồ sơ quyết định giúp truy vết: ai cần dữ liệu, vì sao, mức chi tiết nào, ai nhận, bao lâu thì đánh giá lại. Nó cũng giảm khả năng một trường dữ liệu bị giữ mãi vì không còn ai nhớ lý do thu ban đầu.

### 9.2. Khi nào cần đánh giá rủi ro privacy sâu hơn?

Một số dấu hiệu cần đánh giá chuyên sâu theo quy trình của tổ chức, có thể bao gồm đánh giá tác động quyền riêng tư khi phù hợp:

- Theo dõi hành vi liên tục, kết hợp nhiều nguồn hoặc tạo hồ sơ cá nhân.
- Xử lý quy mô lớn thông tin nhạy cảm hoặc dữ liệu của nhóm dễ bị tổn thương.
- Dùng dữ liệu để đưa ra quyết định có tác động đáng kể tới cá nhân.
- Chia sẻ dữ liệu qua nhiều bên, nền tảng hoặc khu vực pháp lý.
- Áp dụng công nghệ nhận diện, phân tích suy luận hoặc quy tắc mới mà người dùng khó nhận biết.
- Không xác định được phương án giảm dữ liệu mà vẫn giữ được mục đích.

Minimization là một biện pháp giảm rủi ro trong đánh giá này. Nó không phải bằng chứng duy nhất để kết luận hoạt động xử lý đã an toàn hoặc tuân thủ pháp luật.

### 9.3. Chỉ số theo dõi

| Chỉ số | Cách hiểu |
| --- | --- |
| Tỷ lệ trường dữ liệu có mục đích, owner và retention rõ ràng | Đo mức quản trị cơ bản; cần kiểm tra chất lượng lập luận, không chỉ số lượng tài liệu |
| Số trường cá nhân trong mỗi API/event cho từng mục đích | Xác định các luồng mang dữ liệu không cần thiết |
| Số hệ thống giữ bản sao dữ liệu thô | Đánh giá mức phân tán và khó khăn khi xóa hoặc ứng phó sự cố |
| Tỷ lệ yêu cầu báo cáo được đáp ứng bằng kết quả tổng hợp | Xem khả năng hạn chế chia sẻ dữ liệu cá nhân tới môi trường analytics |
| Số trường hợp phát hiện dữ liệu nhạy cảm trong log/test/export | Phát hiện kênh thu thập và rò rỉ ngoài thiết kế chính |
| Tỷ lệ bản ghi đến hạn đã xử lý theo retention | Đánh giá việc giới hạn thời gian tồn tại |
| Tỷ lệ lỗi nghiệp vụ sau khi thay đổi schema tối thiểu | Đảm bảo giảm dữ liệu nhưng vẫn đủ chức năng |
| Số mục đích hoặc bên nhận mới được đánh giá lại | Kiểm soát thay đổi phạm vi sử dụng dữ liệu |

Không có một tỷ lệ “càng thấp càng tốt” dùng được cho mọi chỉ số. Đôi khi số trường tăng vì phát hiện yêu cầu an ninh hoặc pháp lý chính đáng. Cần đánh giá **mục đích, rủi ro và kết quả thực tế** thay vì tối ưu số lượng một cách máy móc.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Dữ liệu đã mã hóa nên thu bao nhiêu cũng được.” | Mã hóa không giải quyết việc thu hoặc sử dụng vượt mục đích | Giảm dữ liệu ngay từ thiết kế; mã hóa phần còn phải thu |
| “Người dùng đã đồng ý thì không cần minimization.” | Căn cứ xử lý và mức cần thiết là hai câu hỏi khác nhau | Kiểm tra cả căn cứ, mục đích và tính tương xứng |
| “Xóa họ tên là dữ liệu đã ẩn danh.” | Các thuộc tính gián tiếp có thể tái nhận diện | Đánh giá khả năng liên kết, nhóm nhỏ và dữ liệu bổ trợ |
| “Chỉ cần thu ít ở biểu mẫu.” | Log, SDK, API, cache, bản sao thử nghiệm vẫn có thể thu thêm | Kiểm kê mọi đường tạo và chia sẻ dữ liệu |
| “Số đếm/tổng hợp luôn an toàn.” | Kết quả nhóm nhỏ hoặc truy vấn liên tiếp có thể lộ hành vi cá nhân | Kiểm tra rủi ro suy luận và kiểm soát truy vấn/công bố |
| “Dữ liệu đã có sẵn thì dùng cho mục đích mới không có vấn đề.” | Purpose creep có thể trái ngữ cảnh và căn cứ đã xác định | Đánh giá lại mục đích, căn cứ và dữ liệu cần thiết |
| “Thu ít hơn nghĩa là bỏ xác thực hoặc dữ liệu phòng gian lận.” | Gây lỗi nghiệp vụ và rủi ro bảo mật | Xác định tín hiệu cần thiết, tần suất và retention phù hợp |
| “Chỉ cần xóa bản chính.” | Bản sao, log, backup và đối tác có thể còn dữ liệu | Quản lý lineage, retention và quy trình xử lý bản sao |
| “Phân loại là công việc của nhóm security; minimization là của nhóm sản phẩm.” | Chính sách bị rời rạc giữa thiết kế, dữ liệu và vận hành | Phối hợp product, data owner, kỹ thuật, bảo mật và privacy |

## 11. Bài tập áp dụng

Một ứng dụng hỗ trợ khách hàng muốn phân tích thời gian xử lý yêu cầu. Mỗi yêu cầu chứa mã phiếu, thời điểm mở và đóng, nhóm hỗ trợ, email khách hàng, số điện thoại, lịch sử chat, ảnh chụp giấy tờ (nếu có) và nội dung khiếu nại.

Nhóm analytics muốn sao chép toàn bộ phiếu sang data warehouse để tính thời gian xử lý trung bình theo nhóm hỗ trợ.

Hãy tự phân tích:

1. Mục đích tính **thời gian trung bình** thực sự cần những thuộc tính nào?
2. Cần sao chép email, số điện thoại, ảnh giấy tờ và nội dung chat không? Nếu không, có thể bỏ chúng ở điểm xuất dữ liệu nào?
3. Nếu muốn tính theo nhóm hỗ trợ và tuần, có thể tổng hợp trước hay cần giữ từng phiếu? Điều kiện kiểm tra số liệu là gì?
4. Báo cáo của nhóm có rất ít phiếu cần kiểm soát rủi ro suy luận như thế nào?
5. Dữ liệu nguồn và dữ liệu báo cáo có cùng thời hạn lưu giữ không? Các bản xuất CSV, log và môi trường thử nghiệm cần kiểm soát gì?
6. Nếu sau này nhóm muốn dự đoán khách hàng dễ khiếu nại, việc dùng thêm nội dung chat hoặc lịch sử cá nhân đòi hỏi những đánh giá mới nào?

**Hướng giải tham khảo:** để tính thời gian xử lý trung bình theo nhóm và tuần, hệ thống có thể tính từ thời điểm mở/đóng, nhóm phụ trách và đơn vị thời gian. Kết quả tổng hợp đủ cho nhiều dashboard; không cần đưa email, số điện thoại, giấy tờ và chat vào hệ thống báo cáo. Nếu cần xử lý ngoại lệ hoặc đối soát, dữ liệu cấp phiếu có thể được giữ trong vùng xử lý kiểm soát theo mục đích, không mặc định phát tán sang mọi công cụ phân tích. Báo cáo nhóm nhỏ phải được xem xét nguy cơ suy luận và retention riêng.

### Checklist khi thiết kế một luồng xử lý dữ liệu

- [ ] Mục đích được mô tả cụ thể; có chủ sở hữu và căn cứ xử lý phù hợp.
- [ ] Đã chứng minh từng trường thực sự cần cho mục đích, chất lượng và an toàn.
- [ ] Đã xem xét cách không thu thập, thu muộn, giảm chi tiết hoặc chỉ giữ kết quả.
- [ ] Đã phân loại dữ liệu còn lại theo độ nhạy cảm và nghĩa vụ.
- [ ] Mỗi API/event/export chỉ truyền trường và bản ghi người nhận cần.
- [ ] Đã đánh giá khả năng ghép nối, tái nhận diện và suy luận từ dữ liệu dẫn xuất.
- [ ] Log, cache, bản sao, backup và môi trường kiểm thử có phạm vi và retention.
- [ ] Có phương án xử lý dữ liệu khi hết mục đích hoặc khi phát sinh yêu cầu hợp lệ.
- [ ] Có tiêu chí kiểm tra nghiệp vụ vẫn đạt khi giảm dữ liệu.
- [ ] Khi mục đích, người nhận hoặc công nghệ thay đổi, quyết định minimization được xem xét lại.

## 12. Kết luận

**Minimization là một trong những cách trực tiếp nhất để đưa privacy vào thiết kế sản phẩm và kiến trúc dữ liệu.** Khi một giá trị không được thu hoặc không được chia sẻ, hệ thống không phải tiếp tục bảo vệ giá trị đó ở các nơi mà nó không cần tồn tại. Khi dữ liệu cá nhân thực sự cần, hệ thống vẫn phải bảo đảm mục đích phù hợp, phân loại, kiểm soát truy cập, an toàn, minh bạch và thời hạn lưu giữ.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, cần nhìn chuỗi trách nhiệm theo vòng đời: **kiểm kê nguồn dữ liệu → xác định mục đích và mức dữ liệu đủ → phân loại phần dữ liệu còn lại → giới hạn sử dụng và chia sẻ → masking và giảm chi tiết → retention, xóa và quản lý log/bản sao/dữ liệu kiểm thử**. Mỗi bước làm rõ vì sao một trường tồn tại và điều kiện nào cho phép nó tiếp tục được xử lý.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework cung cấp phương pháp quản trị rủi ro quyền riêng tư; OECD Privacy Guidelines trình bày các nguyên tắc như giới hạn thu thập và đặc tả mục đích; GDPR của Liên minh châu Âu có nguyên tắc data minimisation tại Điều 5(1)(c) khi thuộc phạm vi áp dụng; OWASP Logging Cheat Sheet hướng dẫn tránh đưa dữ liệu nhạy cảm không cần thiết vào log. Các nguồn này giúp định hình khái niệm, không thay thế đánh giá quy định và chính sách áp dụng trong tổ chức.
