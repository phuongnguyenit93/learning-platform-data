# Quyền truy cập dữ liệu

## 1. Quyền truy cập dữ liệu cá nhân là gì?

**Quyền truy cập dữ liệu cá nhân (right of access)** là một quyền giúp cá nhân biết **tổ chức có đang xử lý dữ liệu cá nhân liên quan đến mình hay không**, hiểu những hoạt động xử lý đó và, trong phạm vi được pháp luật cho phép, **được tiếp cận dữ liệu cá nhân cùng các thông tin liên quan**.

Đây không phải quyền đòi mật khẩu của quản trị viên hay quyền đăng nhập trực tiếp vào cơ sở dữ liệu. Nó là cơ chế giúp người có dữ liệu nhìn thấy **dữ liệu về chính mình** và kiểm tra liệu việc xử lý có minh bạch, chính xác, đúng mục đích và có trách nhiệm hay không.

Trong chương **Quyền của chủ thể dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài học nối việc thực hiện quyền truy cập với toàn bộ vòng đời bảo vệ quyền riêng tư: xác định mục đích; tối thiểu hóa thu thập; thông báo minh bạch; Privacy by Design; quản lý bên nhận và chia sẻ; lưu giữ, xóa; các quyền liên quan; và đánh giá tác động quyền riêng tư.

Ví dụ: Một người học hỏi nền tảng trực tuyến: “Hệ thống đang lưu những thông tin nào về tôi, lấy từ đâu, đã cung cấp cho ai và vì sao có điểm dự đoán tôi sắp bỏ học?”. Để trả lời, tổ chức có thể phải tìm không chỉ bảng tài khoản mà còn dữ liệu tiến độ, hồ sơ suy luận, nhật ký có liên quan, kho phân tích và những nơi xử lý bên ngoài, trong giới hạn quyền và ngoại lệ hợp lệ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **quyền truy cập dữ liệu** với quyền truy cập hệ thống, dữ liệu di chuyển, chỉnh sửa, xóa hoặc được giải thích quyết định.
2. Nêu những thành phần thông tin thường có trong một yêu cầu truy cập, lấy **GDPR Điều 15** và **Điều 12** làm ví dụ pháp lý.
3. Thiết kế quy trình **Data Subject Access Request (DSAR/SAR)** từ tiếp nhận đến trả kết quả và lưu chứng cứ.
4. Xác minh người yêu cầu theo **mức tương xứng**, không đòi thêm dữ liệu cá nhân vô cớ.
5. Khám phá dữ liệu qua nhiều nguồn: CSDL, SaaS, log, trace, email hỗ trợ, warehouse, dữ liệu suy luận và các bên xử lý.
6. Lọc dữ liệu của người khác, bảo vệ bí mật hợp pháp và phân biệt ngoại lệ thật với lý do từ chối không phù hợp.
7. Cung cấp thông tin **rõ, an toàn, đúng định dạng**, đồng thời quản lý thời hạn và bản sao.
8. Đo chất lượng, kiểm thử và đánh giá rủi ro khi triển khai quyền truy cập ở quy mô lớn.

> **Phạm vi pháp lý:** Nội dung về GDPR chỉ là ví dụ rõ cấu trúc. Pháp luật Việt Nam và các nước khác có quy định riêng về quyền được biết, quyền truy cập, phạm vi yêu cầu, cơ chế phản hồi và ngoại lệ. Khi vận hành thực tế cần xác minh **văn bản hiện hành, vai trò của tổ chức, loại dữ liệu, thời hạn, điều kiện và nghĩa vụ tại từng nơi áp dụng**. Không dùng thời hạn hoặc quy tắc GDPR như mặc định chung cho mọi quốc gia.

## 2. Ba câu hỏi mà quyền truy cập phải giúp trả lời

Quyền truy cập thường có ba lớp:

- **Có xử lý không?** Tổ chức phải xác định có dữ liệu cá nhân liên quan đang được xử lý trong phạm vi yêu cầu và luật hay không.
- **Xử lý thế nào?** Người dùng được cung cấp những thông tin theo nghĩa vụ, ví dụ mục đích, nhóm dữ liệu, bên nhận, nguồn, lưu giữ và quyền.
- **Dữ liệu nào về tôi?** Khi luật quy định, cá nhân được truy cập hoặc nhận **bản sao dữ liệu cá nhân liên quan**, theo phạm vi và giới hạn.

Ba lớp không thể thay thế nhau. Một câu trả lời “Chúng tôi có lưu email của bạn” có thể thiếu dữ liệu khác và thông tin về hoạt động xử lý. Một tài liệu chính sách chung cũng không nhất thiết đáp ứng yêu cầu truy cập dữ liệu **cụ thể** của một cá nhân.

### 2.1. Từ góc nhìn của người dùng

Ví dụ người học có thể muốn biết:

- Tên, email, số điện thoại hay thông tin liên hệ nào đang lưu?
- Điểm học, tiến độ, lần đăng nhập, lịch sử hỗ trợ có còn tồn tại không?
- Dữ liệu đến từ tôi, giảng viên, đối tác trường học hay hệ thống suy luận?
- Có nhãn “nguy cơ bỏ học”, “ưu tiên hỗ trợ” hoặc phân khúc tiếp thị không?
- Dữ liệu được chia sẻ cho tổ chức đào tạo, nhà cung cấp email hay nền tảng phân tích nào?
- Dữ liệu lưu trong bao lâu và tôi có thể yêu cầu chỉnh sửa/xóa thế nào?

### 2.2. Từ góc nhìn của tổ chức

Tổ chức phải trả lời bằng **bằng chứng từ hệ thống**, không đoán từ những trường hiển thị trên trang hồ sơ. Một hệ thống có thể có dữ liệu cá nhân nhưng không hiện trên giao diện: ID tài khoản, sự kiện tương tác, dữ liệu suy luận, log và ghi chú hỗ trợ.

## 3. GDPR Điều 15: quyền được xác nhận, truy cập và nhận thông tin

Dưới **GDPR Điều 15(1)**, chủ thể dữ liệu có quyền nhận xác nhận từ controller về việc có hay không xử lý dữ liệu cá nhân liên quan tới họ; nếu có, họ có quyền truy cập dữ liệu cá nhân cùng những thông tin mà điều khoản liệt kê.

Những hạng mục chính gồm:

| Nội dung theo GDPR Điều 15(1) | Cách giải thích cho người dùng | Nơi thường tra cứu |
| --- | --- | --- |
| **Mục đích xử lý** | Vì sao sử dụng thông tin | Purpose register, ROPA/hoạt động xử lý |
| **Nhóm dữ liệu cá nhân** | Ví dụ thông tin tài khoản, tiến độ, tương tác, dữ liệu suy luận | Data inventory, schema |
| **Người nhận hoặc nhóm người nhận** | Ai đã hoặc sẽ được tiết lộ dữ liệu, đặc biệt các bên ở nước thứ ba/tổ chức quốc tế | Vendor register, export/share log |
| **Thời hạn lưu hoặc tiêu chí xác định** | Dữ liệu sẽ tồn tại bao lâu hoặc dựa theo tiêu chí nào | Retention policy và cấu hình |
| **Quyền yêu cầu chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý** | Các quyền có thể thực hiện theo điều kiện | Quy trình xử lý quyền |
| **Quyền khiếu nại tới cơ quan giám sát** | Nơi có thể khiếu nại phù hợp | Thông tin pháp lý |
| **Nguồn dữ liệu, nếu không thu từ cá nhân** | Tổ chức đã nhận dữ liệu từ đâu, theo thông tin sẵn có | Import logs, hồ sơ đối tác |
| **Sự tồn tại của quyết định tự động, gồm profiling theo phạm vi điều khoản** | Thông tin có ý nghĩa về logic, tầm quan trọng và hệ quả dự kiến | Hồ sơ mô hình, giải trình chức năng |

Dưới **Điều 15(2)**, khi dữ liệu được chuyển tới nước thứ ba hoặc tổ chức quốc tế, có quyền nhận thông tin về **các biện pháp bảo vệ thích hợp theo Điều 46** nếu áp dụng.

**Điều 15(3)** quy định controller cung cấp **bản sao dữ liệu cá nhân đang được xử lý**. **Điều 15(4)** nêu quyền nhận bản sao không được ảnh hưởng bất lợi tới quyền và tự do của người khác.

Các mục trên là những nhóm thông tin theo cấu trúc GDPR, không có nghĩa mọi hoạt động phải có AI, chuyển dữ liệu quốc tế hoặc cùng loại dữ liệu. Cần trả lời đúng điều đang diễn ra và giải thích nếu một phần không áp dụng.

### 3.1. Bản sao dữ liệu khác thông báo quyền riêng tư

Một privacy notice có thể nói “chúng tôi thu thông tin tiến độ để cung cấp khóa học”, còn phản hồi truy cập phải làm rõ **thông tin tiến độ về chính người yêu cầu** trong phạm vi áp dụng, không chỉ lặp lại câu chung đó.

Ví dụ:

~~~json
{
  "learner_ref": "learner_example_101",
  "completed_lessons": [
    {
      "lesson_code": "SEC-INTRO-01",
      "completed_at": "2026-11-04T10:15:00Z"
    }
  ],
  "progress_status": "in_progress"
}
~~~

Dữ liệu trên là giả lập. Trong phản hồi thật, cần chọn định dạng người dùng hiểu được và bảo vệ thông tin của cá nhân khác có thể nằm chung trong dữ liệu.

### 3.2. Cung cấp thông tin về hoạt động xử lý và dữ liệu cụ thể

Phản hồi tốt có hai phần rõ:

1. **Thông tin chung nhưng cụ thể theo xử lý của cá nhân:** mục đích, bên nhận, thời hạn, quyền, nguồn và những điểm luật yêu cầu.
2. **Dữ liệu cá nhân thực sự liên quan người yêu cầu:** thông tin được trích xuất, giải thích các trường, chú thích khi cần và phạm vi xử lý.

Chỉ đưa một file JSON lớn không có giải nghĩa có thể khiến người dùng không thể hiểu; chỉ viết một email tóm tắt mơ hồ lại có thể bỏ sót dữ liệu thuộc quyền truy cập.

## 4. Ranh giới: quyền truy cập không phải mọi loại quyền khác

| Quyền/khái niệm | Mục đích chính | Điểm khác với quyền truy cập |
| --- | --- | --- |
| **Truy cập dữ liệu cá nhân** | Biết và tiếp cận dữ liệu liên quan cùng thông tin xử lý | Không tự cấp quyền sửa, xóa hay vận hành hệ thống |
| **Chỉnh sửa/rectification** | Sửa thông tin sai hoặc hoàn thiện dữ liệu thiếu theo điều kiện | Truy cập có thể là bước giúp phát hiện sai |
| **Xóa/erasure** | Yêu cầu xóa khi có điều kiện luật định | Truy cập không tự động xóa dữ liệu |
| **Hạn chế xử lý** | Giới hạn những hoạt động xử lý theo điều kiện | Có thể đi kèm khi dữ liệu đang tranh chấp |
| **Phản đối** | Phản đối một số xử lý có cơ sở/điều kiện liên quan | Không thay cho yêu cầu xem thông tin |
| **Rút đồng ý** | Chấm dứt sự cho phép với xử lý dựa trên đồng ý | Không làm mất tính hợp pháp của hoạt động trước đó theo GDPR Điều 7(3) |
| **Di chuyển dữ liệu (portability)** | Nhận và có thể truyền dữ liệu theo phạm vi Điều 20 GDPR | Có điều kiện riêng và tập dữ liệu riêng; không đồng nhất với Điều 15 |
| **Giải thích quyết định** | Hiểu logic, tác động hoặc có quyền can thiệp trong bối cảnh nhất định | Có thể liên quan Điều 15 nhưng không mọi yêu cầu đều là yêu cầu thuật toán |
| **Quyền truy cập hệ thống (IT access)** | Đăng nhập, truy vấn database, cấp quyền kỹ thuật | Không phải quyền đưa admin credentials cho chủ thể dữ liệu |

### 4.1. Access so với portability

Theo GDPR Điều 20, dữ liệu di chuyển có điều kiện riêng như **dữ liệu do cá nhân cung cấp**, hoạt động dựa trên một số căn cứ được quy định và được thực hiện bằng phương tiện tự động. Quyền truy cập tại Điều 15 có phạm vi khác, bao gồm dữ liệu cá nhân liên quan đang được xử lý khi đáp ứng điều kiện.

Do đó **không nên giới hạn DSAR chỉ còn các trường đủ điều kiện xuất qua tính năng “Tải dữ liệu của tôi”**. Công cụ tự phục vụ có thể rất hữu ích nhưng chưa chắc bao phủ mọi dữ liệu cần cung cấp theo yêu cầu truy cập.

### 4.2. Truy cập không mặc nhiên là toàn bộ tài liệu

Một hồ sơ nội bộ có thể vừa chứa dữ liệu về người yêu cầu vừa chứa dữ liệu của người khác, bí mật thương mại hoặc nội dung không thuộc phạm vi quyền. Cần xem **phần dữ liệu cá nhân cần cung cấp**, cách giải thích đủ hiểu và những giới hạn hợp lệ, thay vì mặc định giao toàn bộ tài liệu hoặc từ chối trọn vẹn.

## 5. Ai có thể yêu cầu và theo kênh nào?

### 5.1. Yêu cầu từ chính người có dữ liệu

Người học có thể dùng cổng tài khoản, email riêng tư, kênh hỗ trợ hoặc phương thức khác được tổ chức công bố phù hợp. Không nên cho rằng chỉ yêu cầu có tiêu đề đúng “DSAR” mới cần xử lý. Câu “Cho tôi xem toàn bộ thông tin cá nhân các anh lưu về tôi” thường cần được đánh giá là yêu cầu thực hiện quyền.

### 5.2. Đại diện được ủy quyền

Có thể có người đại diện hợp lệ cho cá nhân, ví dụ theo ủy quyền hoặc quy định về người chưa thành niên. Cần kiểm tra:

- Danh tính người đại diện có cần xác minh không?
- Cơ sở/chứng cứ thẩm quyền phù hợp với luật áp dụng là gì?
- Phạm vi ủy quyền gồm những dữ liệu và mục đích nào?
- Có nguy cơ tiết lộ dữ liệu của cá nhân ngoài phạm vi đại diện?
- Có cần cân nhắc quyền riêng tư độc lập của trẻ hoặc cá nhân dễ bị tổn thương?

Không tự động giao toàn bộ dữ liệu của một học viên cho bất kỳ người thân nào chỉ vì cùng họ hoặc biết thông tin liên hệ.

### 5.3. Yêu cầu gửi nhầm bộ phận

Một nhân viên hỗ trợ, giáo viên hoặc kỹ sư có thể nhận được yêu cầu qua kênh thông thường. Cần có quy trình **chuyển đúng đầu mối, ghi thời điểm tiếp nhận và không để dữ liệu cá nhân bị sao chép thêm**. Việc nội bộ chuyển tiếp chậm không nên khiến tổ chức mất dấu thời hạn phải xử lý.

### 5.4. Không ép người dùng dùng chính xác một kênh khi luật không cho phép giới hạn

Một cổng tự phục vụ có thể thuận tiện nhưng không mặc nhiên cho phép bỏ qua yêu cầu hợp lệ qua kênh khác. Cần quy trình nhận biết yêu cầu, hướng dẫn dùng kênh an toàn khi cần và tránh áp rào cản không cần thiết.

## 6. Quy trình DSAR tổng thể

~~~mermaid
flowchart TD
    A[Tiếp nhận yêu cầu] --> B[Phân loại quyền và ghi mốc thời gian]
    B --> C[Kiểm tra danh tính/thẩm quyền tương xứng]
    C --> D[Hiểu phạm vi yêu cầu và luật áp dụng]
    D --> E[Tra data inventory và xác định các hệ thống liên quan]
    E --> F[Truy xuất dữ liệu qua các hệ thống và bên xử lý]
    F --> G[Rà soát độ đầy đủ, dữ liệu người khác và ngoại lệ]
    G --> H[Biên soạn dữ liệu và thông tin giải thích]
    H --> I[Kiểm tra an toàn kênh cung cấp]
    I --> J[Gửi phản hồi và hướng dẫn quyền tiếp theo]
    J --> K[Lưu bằng chứng tối thiểu, đóng hồ sơ và cải tiến]
~~~

Đây là khung công việc; tình huống pháp lý cụ thể có thể yêu cầu mốc thông báo, gia hạn hoặc cách xử lý khác. **Không cần đợi đủ mọi thông tin mới bắt đầu rà soát**: có thể song song chuẩn bị các nguồn và đánh giá cách xác minh phù hợp.

### 6.1. Gán trách nhiệm cho từng bước

| Bước | Đầu mối thường chịu trách nhiệm | Dấu vết cần có |
| --- | --- | --- |
| Tiếp nhận | Support/privacy operations | Thời điểm, kênh, nội dung yêu cầu |
| Phạm vi và luật | Privacy/pháp lý cùng owner xử lý | Quyền cần thực hiện, điều kiện, thời hạn |
| Xác minh | Identity/support phù hợp | Kết quả xác minh tối thiểu |
| Tìm dữ liệu | Data owner, engineering, security | Danh sách nguồn, cách tra, kết quả |
| Bên xử lý | Vendor management/controller | Yêu cầu tới processor, hồi đáp |
| Lọc và ngoại lệ | Privacy/pháp lý, chủ dữ liệu | Lý do và phạm vi đã hạn chế |
| Trả lời | Đầu mối phụ trách yêu cầu | Nội dung, kênh, thời điểm |
| Hậu kiểm | Privacy operations/audit | Chứng cứ, lỗi và cải tiến |

Một tổ chức nhỏ có thể gộp vai trò, nhưng cần biết **ai có thẩm quyền ra quyết định** và tránh để từng kỹ sư tự gửi dữ liệu không qua kiểm soát.

## 7. Xác minh danh tính: đủ an toàn nhưng không thu quá mức

Quyền truy cập liên quan đến dữ liệu riêng tư; **trả nhầm cho người khác là sự cố dữ liệu cá nhân**. Tuy nhiên, yêu cầu quá nhiều giấy tờ cũng có thể xâm phạm quyền riêng tư và tạo thêm rủi ro.

### 7.1. Đánh giá dựa trên rủi ro

Ví dụ:

- Người dùng **đã đăng nhập** và xác thực phù hợp: có thể tận dụng phiên và phương thức xác thực sẵn có, không yêu cầu lại giấy tờ không cần.
- Yêu cầu qua email từ địa chỉ chưa được xác minh: có thể cần đối chiếu thông tin hoặc xác thực bổ sung phù hợp.
- Yêu cầu dữ liệu sức khỏe, thanh toán hoặc hồ sơ rất nhạy cảm: có thể cần mức bảo đảm danh tính cao hơn.
- Người đại diện: cần kiểm tra cả danh tính và thẩm quyền đúng phạm vi.
- Người dùng đã mất quyền truy cập email/tài khoản: cần quy trình phục hồi an toàn, không mặc định từ chối vô thời hạn.

Theo **GDPR Điều 12(6)**, khi controller có **nghi ngờ hợp lý về danh tính** của người yêu cầu, có thể yêu cầu thông tin bổ sung **cần thiết** để xác nhận danh tính.

### 7.2. Những điều nên tránh

- Bắt tất cả người yêu cầu gửi ảnh giấy tờ tùy thân khi đã có một phương án xác thực ít xâm nhập hơn đủ an toàn.
- Yêu cầu mật khẩu của người dùng qua email/chat.
- Gửi mã OTP hoặc link nhạy cảm qua kênh chưa kiểm soát.
- Thu dữ liệu sinh trắc chỉ để thực hiện một yêu cầu không đòi mức bảo đảm như vậy.
- Giữ bản chụp giấy tờ không có lịch xóa và quyền phù hợp.
- Dùng việc xác minh như một cách trì hoãn vô lý.

### 7.3. Phân biệt xác minh yêu cầu và xác minh tài khoản

Một yêu cầu truy cập có thể được gửi từ người từng có tài khoản nhưng nay không đăng nhập được. Không nên nhầm “không đăng nhập được” với “không có quyền”. Hãy có một lộ trình xác minh khả thi, hạn chế thông tin và cân bằng nguy cơ tiết lộ nhầm với nguy cơ từ chối quyền hợp lệ.

## 8. Tiếp nhận yêu cầu: phạm vi và làm rõ

Một yêu cầu có thể rộng: “Tôi muốn tất cả dữ liệu về tôi”. Đừng tự động thu hẹp thành “chỉ thông tin hồ sơ” hoặc đòi người dùng liệt kê chính xác tên bảng kỹ thuật.

### 8.1. Khi nào có thể hỏi làm rõ?

Nếu tổ chức xử lý **rất nhiều thông tin** về người đó, việc đề nghị xác định tập dữ liệu hoặc hoạt động quan tâm có thể giúp phản hồi đúng nhu cầu. GDPR Recital 63 đề cập khả năng đề nghị làm rõ trong bối cảnh controller xử lý khối lượng lớn dữ liệu liên quan.

Tuy nhiên, không được biến yêu cầu làm rõ thành **điều kiện làm mất hoặc thu hẹp không hợp lý quyền truy cập**, nhất là khi cá nhân không thể biết tên bảng dữ liệu hoặc hệ thống.

### 8.2. Mẫu xác nhận tiếp nhận

> “Chúng tôi đã nhận yêu cầu xem dữ liệu cá nhân của bạn. Để bảo vệ thông tin, chúng tôi sẽ xác minh danh tính khi cần và tìm dữ liệu thuộc phạm vi quyền truy cập. Nếu bạn muốn, bạn có thể cho biết đang quan tâm đến tài khoản, tiến độ học hoặc các hoạt động khác; việc này giúp chúng tôi ưu tiên nội dung, nhưng không tự giới hạn yêu cầu rộng đã nêu.”

Mẫu chỉ dùng khi khớp quy trình thực tế và nghĩa vụ pháp lý của tổ chức.

## 9. Thời hạn, chi phí và từ chối theo ví dụ GDPR

### 9.1. Thời hạn phản hồi

Theo **GDPR Điều 12(3)**, controller phải cung cấp thông tin về hành động đã thực hiện đối với yêu cầu quyền **không chậm trễ không cần thiết và trong mọi trường hợp trong một tháng kể từ khi nhận yêu cầu**. Có thể gia hạn thêm **tối đa hai tháng** khi cần do độ phức tạp và số lượng yêu cầu; phải thông báo việc gia hạn và lý do trong **một tháng** kể từ khi nhận yêu cầu.

Theo **Điều 12(4)**, khi không hành động theo yêu cầu, controller phải thông tin về lý do, quyền khiếu nại và quyền yêu cầu biện pháp tư pháp theo điều kiện quy định trong thời hạn liên quan.

**Không coi “một tháng” đồng nghĩa tự động là “30 ngày” trong mọi lịch**, cũng không coi việc có nhiều hệ thống là lý do tự động gia hạn. Những thời hạn này là ví dụ theo GDPR; pháp luật khác có quy định riêng.

### 9.2. Phí và yêu cầu lặp

Dưới **GDPR Điều 12(5)**, việc cung cấp thông tin và thực hiện một số quyền về nguyên tắc **miễn phí**. Khi yêu cầu **rõ ràng không có cơ sở hoặc quá mức**, nhất là do tính lặp lại, controller có thể áp dụng các lựa chọn được điều khoản cho phép, như mức phí hợp lý hoặc từ chối hành động, nhưng **có trách nhiệm chứng minh** tính không có cơ sở/quá mức.

Theo **Điều 15(3)**, đối với **bản sao bổ sung** do cá nhân yêu cầu, controller có thể thu **phí hợp lý dựa trên chi phí hành chính**. Không được suy ra rằng “cứ có yêu cầu lần hai là được thu phí” mà không xét điều kiện cụ thể.

### 9.3. Phân biệt “khó” với “vô căn cứ”

Việc dữ liệu nằm ở nhiều hệ thống, có log hoặc cần rà soát dữ liệu người khác không tự chứng minh yêu cầu là không có cơ sở. Quy trình cần phân loại trường hợp thực sự được luật cho phép hạn chế và ghi lý do có thể giải trình.

## 10. Xác định phạm vi dữ liệu: những nơi dễ bị bỏ sót

Một cổng “Tải dữ liệu” thường chỉ xuất tài khoản và tiến độ. Một yêu cầu truy cập rộng có thể đòi rà soát thêm những nguồn khác trong phạm vi luật.

| Nguồn | Dữ liệu có thể liên quan | Rủi ro bỏ sót |
| --- | --- | --- |
| CSDL tài khoản | Tên, email, số điện thoại, mã học viên | Chỉ lấy các trường hiển thị trên UI |
| Hồ sơ khóa học | Đăng ký, điểm, tiến độ, nhận xét | Bỏ quên lịch sử và bảng phụ |
| Tài liệu/đính kèm | File, bài nộp, chứng chỉ | Chỉ truy vấn dữ liệu dạng bảng |
| CRM/marketing | Nhóm tiếp thị, lịch sử liên hệ, trạng thái lựa chọn | Tưởng CRM là hệ thống của vendor nên không cần xem |
| Hệ thống hỗ trợ | Ticket, email, ghi chú hỗ trợ | Dữ liệu của cá nhân ở đoạn văn tự do |
| Analytics/warehouse | ID sự kiện, phân khúc, chuỗi hoạt động | Có định danh gián tiếp hoặc nhiều phiên bản |
| Profiling/AI | Đặc trưng, nhãn, điểm dự báo, đầu ra liên quan | Chỉ cung cấp dữ liệu đầu vào, bỏ dữ liệu suy luận |
| Log/trace | IP, request ID, hành vi, thông điệp lỗi | Không có user ID trực tiếp nhưng có thể liên kết |
| Kho an toàn/audit | Hoạt động đăng nhập, điều tra liên quan | Có ngoại lệ và giới hạn cần xem riêng |
| Dịch vụ bên ngoài | Email provider, nhà cung cấp phân tích, cloud | Không gửi yêu cầu phối hợp đúng bên xử lý |
| Thiết bị/cache | Dữ liệu cục bộ hoặc dữ liệu đã đồng bộ | Nhầm dữ liệu trên thiết bị với dữ liệu đang do tổ chức xử lý |
| Backup | Bản sao có vòng đời khác kho chính | Bỏ qua tính tồn tại và giới hạn truy xuất của bản sao |

Danh sách là **các nguồn cần đánh giá**, không có nghĩa mọi dữ liệu ở mỗi nguồn đều phải xuất nguyên văn cho mọi yêu cầu. Cần phân tích dữ liệu cá nhân liên quan, hoạt động xử lý, ngoại lệ, khả năng liên kết và những nghĩa vụ tương ứng.

## 11. Data discovery và mapping là nền tảng thực hiện quyền truy cập

### 11.1. Sơ đồ luồng

~~~mermaid
flowchart TD
    U[Người học] --> APP[Web/mobile]
    APP --> ID[(Identity/profile)]
    APP --> PROGRESS[(Learning progress)]
    APP --> ANALYTICS[Analytics SDK]
    APP --> SUPPORT[Support tickets]
    PROGRESS --> DW[(Data warehouse)]
    DW --> MODEL[Recommendation model]
    ID --> EMAIL[Email processor]
    APP --> LOG[(Logs/traces)]
    ID --> BACKUP[(Backup)]
    PROGRESS --> BACKUP
~~~

Trong một DSAR, không nên chỉ nhìn đường màu trực tiếp từ người dùng vào CSDL chính. Dữ liệu còn đi qua **pipeline phân tích, nhà cung cấp email, log, báo cáo, suy luận và bản sao**. Mỗi luồng cần một owner và một cách tìm dữ liệu theo định danh thích hợp.

### 11.2. Mẫu inventory phục vụ quyền truy cập

| Trường trong inventory | Vì sao cần |
| --- | --- |
| Dataset/system | Tên hệ thống lưu hoặc xử lý dữ liệu |
| Controller/processor role | Ai quyết định, ai thực hiện và ai cần hỗ trợ |
| Data categories | Loại dữ liệu cá nhân có thể tồn tại |
| Identifiers | User ID, email, mã hồ sơ, định danh phiên/linkage |
| Sources | Thu trực tiếp, nhập từ đối tác hay tạo suy luận |
| Purposes/legal basis | Mục đích và cơ sở/điều kiện xử lý |
| Search method | API, truy vấn được phê duyệt hoặc công cụ hỗ trợ |
| Data format | Bảng, file, JSON, message, log, hình/âm thanh |
| Third-party content | Có dữ liệu của người khác và cần redaction không |
| Retention | Lịch lưu, archive, backup và điều kiện |
| Response owner | Ai tạo và kiểm tra dữ liệu trả lời |
| Exceptions | Những giới hạn pháp lý có thể liên quan |
| Last validation | Lần gần nhất đã kiểm thử khả năng truy xuất |

Bảng này vừa hỗ trợ tốc độ xử lý DSAR, vừa giúp phát hiện tổ chức đang thu quá nhiều dữ liệu không cần thiết.

## 12. Tìm đúng cá nhân khi có nhiều định danh

Một người có thể xuất hiện trong hệ thống với:

- Email hiện tại và email cũ.
- Mã tài khoản/learner ID.
- Mã trường học hoặc đối tác.
- ID thiết bị/phiên.
- ID CRM hoặc email provider.
- Request ID liên kết tới tài khoản.
- Các phiên bản hồ sơ sau nhập, di trú hoặc hợp nhất tài khoản.

### 12.1. Không chỉ tìm email hiện tại

Nếu người học đổi email, chỉ dùng địa chỉ mới để tra có thể bỏ dữ liệu ở CRM, hỗ trợ hoặc log cũ. Cần mô hình **identity resolution** có kiểm soát: những liên kết định danh nào đã có, có bằng chứng không, có chắc đó là cùng người không?

**Rủi ro:** Hai người có tên giống nhau hoặc dùng chung email gia đình có thể bị hợp nhất nhầm, dẫn tới lộ dữ liệu. Không nên dùng thông tin suy đoán để quyết định một tài khoản thuộc người yêu cầu.

### 12.2. Một ánh xạ cần được bảo vệ

~~~text
subject_reference
    -> account_id
    -> known_verified_previous_identifier
    -> vendor_reference
    -> linked_data_sources
~~~

Không tự tạo “siêu ID” theo dõi mọi hành vi chỉ để DSAR dễ hơn. Một cơ chế tra cứu có thể vận hành trên những liên kết **thật sự cần cho các mục đích hợp pháp**, với quyền hạn, thời hạn và bằng chứng rõ. Thiết kế Privacy by Design phải cân bằng tính khả thi của quyền với **không gia tăng liên kết dữ liệu vô lý**.

## 13. Dữ liệu có cấu trúc, phi cấu trúc và dữ liệu người khác

### 13.1. Dữ liệu có cấu trúc

CSDL tài khoản, tiến độ và kết quả học thường có schema rõ; có thể truy vấn theo tài khoản, xuất trường được phê duyệt và diễn giải mã nội bộ.

Ví dụ:

~~~json
{
  "account": {
    "email": "learner@example.invalid",
    "language": "vi"
  },
  "learning": [
    {
      "course_code": "PRIVACY-FOUNDATIONS",
      "status": "completed"
    }
  ],
  "preferences": {
    "optional_analytics": "withdrawn"
  }
}
~~~

**Không xuất password hash, token xác thực, khóa API hoặc thông tin bảo mật nhạy cảm** như cách đáp ứng mặc định; nếu một phần là dữ liệu cá nhân thì phải đánh giá quyền truy cập cùng các giới hạn và quyền của người khác theo luật, có phương án cung cấp nội dung hữu ích mà không tạo rủi ro.

### 13.2. Dữ liệu phi cấu trúc

Ticket hỗ trợ, email nội bộ, tệp đính kèm, tin nhắn, file văn bản, ảnh, ghi âm hoặc log chứa nhiều câu tự do. Có thể có dữ liệu về nhiều người cùng lúc.

Một câu trong ticket:

> “Học viên A báo không xem được bài. Giảng viên B ghi nhận nhóm học viên khác có vấn đề tương tự.”

Phần liên quan người yêu cầu cần được đánh giá; không mặc định gửi toàn bộ cuộc trao đổi chứa thông tin liên hệ, nhận xét riêng hoặc dữ liệu của những học viên khác.

### 13.3. Tài liệu về cá nhân không có nghĩa tài liệu đó phải được giao nguyên trạng

Một hợp đồng, email hoặc báo cáo có thể chứa dữ liệu cá nhân về người yêu cầu **và** những nội dung khác. Phản hồi cần cung cấp dữ liệu nằm trong phạm vi quyền theo cách trung thực, đầy đủ và có thể hiểu; đôi khi cần **trích xuất, tách bản sao hoặc che dữ liệu của người khác**.

Không dùng việc trong tài liệu có bí mật tổ chức để tự động từ chối tất cả dữ liệu cá nhân liên quan.

## 14. Dữ liệu suy luận, profiling và AI thuộc phạm vi đánh giá

Một mô hình có thể tạo ra:

- Điểm dự báo “nguy cơ bỏ học”.
- Nhóm sở thích học tập.
- Phân loại mức hỗ trợ cần thiết.
- Hồ sơ chống gian lận.
- Embedding hoặc thuộc tính gắn với hồ sơ.
- Kết quả đánh giá tự động trong một quy trình.

Những kết quả đó có thể là **dữ liệu cá nhân nếu liên quan tới một cá nhân xác định/định danh được**. Không nên bỏ qua chỉ vì chúng không được người học nhập.

### 14.1. Truy cập dữ liệu suy luận và quyền được giải thích

Cần phân biệt:

1. **Giá trị hoặc nhãn thực tế được gắn với người đó** có thuộc phạm vi dữ liệu cá nhân cần cung cấp?
2. **Thông tin về mục đích, nhóm dữ liệu, nguồn, người nhận và lưu giữ** có phải cung cấp?
3. **Quyết định tự động/profiling** có thuộc phạm vi những nghĩa vụ thông tin riêng của Điều 15(1)(h) GDPR hay quy định khác không?
4. Có những quyền khác đối với kết quả hoặc quyết định, như chỉnh sửa, phản đối, xem xét con người, theo điều kiện áp dụng không?

Không nên nhầm rằng mọi điểm gợi ý đơn giản đều tự động là quyết định thuộc GDPR Điều 22, nhưng cũng không được dùng nhãn “chỉ là AI” để bỏ qua dữ liệu suy luận về cá nhân.

### 14.2. Thông tin có ý nghĩa về logic

Nếu Điều 15(1)(h) áp dụng, GDPR nhắc đến thông tin có ý nghĩa về logic liên quan, tầm quan trọng và hệ quả dự kiến trong các trường hợp quyết định tự động được dẫn chiếu. Trả lời “hệ thống dùng AI hiện đại” thường không giúp người dùng hiểu.

Một mô tả phù hợp hơn có thể nêu **nhóm dữ liệu chính, chức năng của mô hình, cách kết quả tác động đến trải nghiệm và các cách người học yêu cầu xem xét**, trong phạm vi pháp luật. Không nhất thiết phải công khai mã nguồn hoặc bí mật không được phép, nhưng không được viện bí mật thuật toán để phủ nhận mọi thông tin bắt buộc.

### 14.3. Vấn đề với hệ thống AI bên ngoài

Nếu chatbot hoặc AI provider nhận prompt, hội thoại hoặc tệp của người học, cần rà soát:

- Có lưu nội dung tại tổ chức và nhà cung cấp không?
- Có log, cache, transcript hay bản sao phân tích nào?
- Provider xử lý thay mặt hay vì mục đích riêng?
- Có đào tạo lại mô hình từ dữ liệu không?
- Dữ liệu hay đầu ra có thể liên kết tới người học không?
- Phạm vi quyền truy cập và ngoại lệ áp dụng ra sao?

Không hứa truy cập “toàn bộ tri thức của mô hình” chỉ vì người dùng từng có dữ liệu trong tập xử lý; phải đánh giá **dữ liệu cá nhân thực tế, khả năng liên kết và yêu cầu theo luật**.

## 15. Log, metric, trace và dữ liệu bảo mật

Một yêu cầu truy cập không nhất thiết giới hạn ở database nghiệp vụ. Log có thể chứa IP, user ID, đường dẫn, request ID và thông báo lỗi có dữ liệu cá nhân. Trace có thể chứa định danh và sự kiện theo request. Metric với nhãn user ID có thể trở thành dấu vết theo người.

### 15.1. Khó khăn thường gặp

- Log không có trường subject ID nhất quán.
- Dữ liệu đã được rút gọn hoặc phân vùng thời gian.
- Chỉ có request ID liên kết với tài khoản qua một hệ thống khác.
- Dữ liệu có nhiều người trong cùng message.
- Log bảo mật có thông tin điều tra nhạy cảm.
- Backend giới hạn việc truy vấn theo cá nhân.
- Backup tồn tại nhưng không thể tìm ngay bản ghi riêng.

### 15.2. Phạm vi truy xuất cần cân nhắc

Không nên khẳng định **mọi dòng log kỹ thuật đều bắt buộc phải giao nguyên văn**. Hãy xác định dữ liệu cá nhân liên quan đang được xử lý, luật áp dụng, những giới hạn hoặc ngoại lệ hợp lệ và mức cần thiết của bản sao để người dùng hiểu dữ liệu.

Ví dụ, một dòng ghi đầy đủ token trong log là sự cố thiết kế cần xử lý; không nên đưa token còn dùng được vào file phản hồi không bảo vệ rồi gọi đó là “minh bạch”.

### 15.3. Bài học Privacy by Design

Nếu ngay từ đầu chỉ ghi route template, mã lỗi và ID theo request được kiểm soát, chương trình DSAR có ít dữ liệu dư và rủi ro hơn. Tối thiểu hóa và giới hạn lưu giữ giúp giảm gánh nặng truy xuất, nhưng **không nên xóa dữ liệu để né một yêu cầu hợp lệ** khi còn nghĩa vụ bảo toàn hoặc xử lý cụ thể.

## 16. Bản sao, file export và định dạng dễ hiểu

### 16.1. Có nhiều cách cung cấp

- Bảng dữ liệu rõ trong cổng người dùng.
- File CSV cho dữ liệu bảng.
- JSON cho cấu trúc nhiều cấp.
- PDF hoặc tài liệu giải thích nhóm dữ liệu.
- Bản sao hoặc phần trích xuất từ email, ghi chú và tài liệu.
- Một bộ dữ liệu nhiều tệp với mục lục, giải thích và metadata phù hợp.

Lựa chọn tùy loại dữ liệu và nghĩa vụ áp dụng. **Một file ZIP đầy đủ nhưng không được người dùng giải mã được** có thể cần kèm tài liệu giải thích để bảo đảm tính dễ hiểu.

Theo GDPR Điều 15(3), nếu chủ thể đưa yêu cầu bằng phương tiện điện tử, thông tin được cung cấp ở **dạng điện tử thông dụng** trừ khi chủ thể yêu cầu khác, theo điều kiện của điều khoản.

### 16.2. Giải thích mã và trường nội bộ

| Trường kỹ thuật | Diễn giải người dùng cần |
| --- | --- |
| learner_id | Mã tài khoản nội bộ |
| status_code | Trạng thái học/đăng ký và ý nghĩa từng giá trị |
| recommendation_score | Điểm tính toán cho gợi ý, ý nghĩa và bối cảnh dùng |
| consent_version | Phiên bản ghi nhận lựa chọn |
| created_at | Thời điểm tạo bản ghi và múi giờ |
| vendor_ref | Mã ở nhà cung cấp liên quan, nếu thuộc phạm vi |

Không được thay đổi dữ liệu thực để câu chuyện trở nên đẹp hơn. Khi phải chuyển định dạng, giữ nguyên giá trị cần thiết, thêm giải nghĩa riêng và ghi những phép biến đổi.

### 16.3. Đừng tự suy ra quyền di chuyển dữ liệu là cùng định dạng

Một bản xuất phục vụ quyền truy cập có thể ưu tiên **dễ hiểu và an toàn**, trong khi quyền di chuyển dữ liệu có những yêu cầu định dạng riêng theo điều kiện luật áp dụng. Nếu người dùng yêu cầu cả hai, phải đánh giá từng quyền thay vì trả một file rồi coi như hoàn thành cả hai.

## 17. Bảo vệ dữ liệu của người khác trong phản hồi

Một bài tập nhóm hoặc ticket hỗ trợ có thể chứa dữ liệu cá nhân của nhiều người. GDPR Điều 15(4) quy định quyền nhận bản sao không được ảnh hưởng bất lợi đến quyền và tự do của người khác. Recital 63 nhắc tới quyền của người khác, bao gồm bí mật thương mại hoặc quyền sở hữu trí tuệ trong bối cảnh phù hợp, nhưng **không nên dựa vào đó để từ chối cung cấp mọi thông tin**.

### 17.1. Ví dụ bài tập nhóm

Người học A yêu cầu xem dữ liệu từ một hồ sơ đánh giá nhóm. Hồ sơ có nhận xét về A và cả thông tin cá nhân của B, C.

Một cách xử lý có thể là:

- Cung cấp những nội dung là dữ liệu cá nhân liên quan A trong phạm vi quyền.
- Xem xét che tên/thông tin riêng của B, C nếu cần bảo vệ quyền của họ.
- Bảo đảm phần còn lại **vẫn có ý nghĩa**, không che đến mức người học không biết dữ liệu về mình.
- Ghi lại cơ sở và cách thực hiện nếu áp dụng giới hạn.

### 17.2. Không dùng redaction như cách xóa nội dung bất lợi

Một nhận xét tiêu cực về người học có thể vẫn là dữ liệu cá nhân liên quan người đó. Không được tự che chỉ vì nội dung gây bất tiện cho tổ chức. Cần phân biệt **bảo vệ quyền hợp lệ của người khác** với **né trách nhiệm giải trình**.

### 17.3. Người cung cấp dữ liệu cũng có quyền

Một giảng viên hoặc nhân viên hỗ trợ có thể có dữ liệu cá nhân trong tài liệu. Khi cần hạn chế, phải đánh giá mức bảo vệ hợp lệ và tác động tới quyền truy cập của người học, không mặc định che toàn bộ tên bất kể bối cảnh.

## 18. Bí mật thương mại, an ninh, tranh chấp và ngoại lệ

Các giới hạn quyền truy cập có thể liên quan đến:

- Quyền và tự do của người khác.
- Dữ liệu được bảo vệ bởi nghĩa vụ bí mật chuyên môn hoặc đặc quyền pháp lý theo luật liên quan.
- Một số hoạt động bảo mật, điều tra hoặc nghĩa vụ khác có ngoại lệ cụ thể.
- Những hạn chế được pháp luật quy định hợp lệ trong những điều kiện xác định.

**Không có quy tắc chung:** “cứ là tài liệu nội bộ, database production hoặc thông tin của thuật toán thì toàn bộ yêu cầu bị từ chối”.

### 18.1. Cách ra quyết định khi có ngoại lệ

1. Xác định **điều khoản pháp lý cụ thể** có thể áp dụng.
2. Xác định **tập hoặc trường dữ liệu** thực sự bị ảnh hưởng.
3. Xem có thể cung cấp phần còn lại, trích xuất hoặc làm mờ phù hợp không.
4. Đánh giá nguy cơ tiết lộ tới người khác và tác động từ việc không cung cấp.
5. Ghi lý do, người phê duyệt và phạm vi.
6. Phản hồi đúng nội dung và thời hạn mà luật yêu cầu, gồm thông tin về quyền khiếu nại/biện pháp nếu áp dụng.

### 18.2. Từ chối phải có cơ sở

Không được dùng lý do “mất nhiều công sức”, “vì dữ liệu quá nhạy cảm”, “vì đặt trên cloud” hay “vì nhà cung cấp không có nút export” để mặc định phủ nhận quyền. Những vấn đề đó có thể đòi hỏi **giải pháp kỹ thuật, sự phối hợp và đánh giá ngoại lệ**, không tự biến yêu cầu thành vô hiệu.

## 19. Bảo mật khi cung cấp dữ liệu

Một bộ phản hồi DSAR có thể chứa nhiều thông tin hơn người dùng từng nhìn thấy trong một phiên: email, số điện thoại, kết quả học, trạng thái marketing, hồ sơ hỗ trợ và dữ liệu suy luận. Vì vậy **khâu cung cấp** là điểm rủi ro cao.

### 19.1. Không gửi qua kênh chưa đủ bảo vệ

Các biện pháp có thể cân nhắc:

- Cổng tải xuống đã xác thực với phiên và quyền phù hợp.
- Link tải có thời hạn, phạm vi một lần hoặc giới hạn số lượt khi cần.
- Mã hóa truyền và lưu phù hợp.
- Tách mật khẩu giải mã khỏi kênh gửi file nếu sử dụng gói mã hóa.
- Kiểm tra kỹ địa chỉ/người nhận trước khi gửi.
- Giới hạn khả năng nhân viên hỗ trợ truy cập vào bộ dữ liệu đầy đủ.
- Nhật ký truy cập và tải xuống ở mức cần thiết.
- Tự hết hạn file tạm sau khi hoàn thành theo chính sách.

### 19.2. Không đưa toàn bộ dữ liệu nhạy cảm vào email nội bộ

Một thao tác thường gặp là bộ phận hỗ trợ xuất ZIP rồi gửi qua các phòng ban để nhờ rà soát. Điều này tạo thêm nhiều **bản sao khó kiểm soát**. Nên dùng workspace/luồng kiểm tra có phân quyền, lưu trữ tạm, công cụ che trường và chính sách xóa sau hoàn tất.

### 19.3. Tính toàn vẹn và chống gửi nhầm

Cần kiểm tra file cuối có đúng người, đúng thời điểm dữ liệu, đúng phạm vi và không chứa dữ liệu của người khác ngoài điều kiện cho phép. Có thể dùng manifest, checksum và bước phê duyệt cho gói phản hồi có rủi ro cao; không cần phô bày các khóa hoặc thông tin bảo mật cho người nhận.

## 20. Vai trò của processor và các bên nhận

Một controller có thể nhờ processor lưu dữ liệu, gửi email, phân tích, hỗ trợ khách hàng hoặc chạy hệ thống AI. Quy trình DSAR phải có cách tìm và xử lý dữ liệu tại những dịch vụ này trong phạm vi trách nhiệm và luật áp dụng.

### 20.1. Trách nhiệm điển hình

| Chủ thể | Nhiệm vụ cần xác định |
| --- | --- |
| Controller | Tiếp nhận, đánh giá quyền/căn cứ, điều phối nguồn dữ liệu, phản hồi và giải trình |
| Processor | Hỗ trợ truy xuất, hạn chế, bảo mật và cung cấp dữ liệu theo chỉ dẫn/nghĩa vụ hợp lệ |
| Subprocessor | Hỗ trợ trong phạm vi được phép và ràng buộc liên quan |
| Controller độc lập | Có nghĩa vụ riêng với dữ liệu/mục đích do họ quyết định |
| Hỗ trợ/giảng viên | Chuyển yêu cầu và cung cấp dữ liệu liên quan theo quyền được giao |
| Privacy/pháp lý | Đánh giá ngoại lệ, thời hạn, nội dung phản hồi và nghĩa vụ |

Không suy luận rằng mọi bên nhận đều là processor. Một đối tác giáo dục có thể quyết định mục đích riêng; khi đó tổ chức cần xác định vai trò và cách hướng dẫn người dùng phù hợp.

### 20.2. Hợp đồng cần hỗ trợ quyền thực tế

DPA/thỏa thuận nên làm rõ:

- Quy trình yêu cầu hỗ trợ thực hiện quyền.
- Cách tra dữ liệu theo định danh phù hợp và chống nhầm người.
- Hạn phản hồi nội bộ để controller còn đủ thời gian đáp ứng luật.
- Định dạng xuất và khả năng tìm dữ liệu trong log/backup.
- Giới hạn quyền, mã hóa và kênh bàn giao.
- Cách xử lý subprocessor và sự cố.
- Bằng chứng đã thực hiện và xử lý dữ liệu tạm sau yêu cầu.

Một câu hợp đồng “nhà cung cấp hỗ trợ khi được yêu cầu” không giúp ích nếu thực tế nhà cung cấp **không thể truy vấn hoặc xuất dữ liệu liên quan**.

## 21. Dữ liệu ở nhiều quốc gia và người nhận ngoài khu vực

Quyền truy cập có thể đặt câu hỏi về **bên nhận ở nước khác** và **biện pháp bảo vệ khi chuyển dữ liệu**. Theo GDPR Điều 15(1)(c), thông tin về người nhận hoặc nhóm người nhận đặc biệt bao gồm những bên ở nước thứ ba hoặc tổ chức quốc tế; Điều 15(2) liên quan đến các biện pháp bảo vệ thích hợp theo Điều 46 khi dữ liệu được chuyển.

Cần phân biệt:

- **Vùng lưu dữ liệu** chính.
- **Vùng sao lưu**.
- **Vị trí người có thể truy cập từ xa**.
- **Đối tác/nhà cung cấp và subprocessor**.
- **Luồng export hoặc bản sao** qua công cụ phân tích, báo cáo, email và hỗ trợ.

Không tự đưa ra nhận định “không chuyển dữ liệu ra nước ngoài” chỉ vì máy chủ chính đặt trong nước. Ngược lại, không phải mọi truy cập từ nơi khác đều mặc nhiên trái luật; cần đánh giá điều kiện và biện pháp bảo vệ cụ thể.

## 22. Dữ liệu đã xóa, backup và giới hạn kỹ thuật

### 22.1. Nếu dữ liệu đã được xóa hợp lệ

Quyền truy cập hướng tới dữ liệu **đang được xử lý** theo luật áp dụng. Nếu dữ liệu thật sự không còn tồn tại dưới quyền kiểm soát và không còn được xử lý, tổ chức cần trả lời đúng kết quả tra cứu; không nên tái tạo hoặc thu thập dữ liệu mới chỉ để tạo một bộ hồ sơ đầy đủ mang tính lịch sử.

### 22.2. Nếu có backup

Backup có thể chứa bản sao từ thời điểm trước; vấn đề là mức dữ liệu còn được xử lý, khả năng truy xuất, quy định áp dụng và phạm vi yêu cầu. Không nên khẳng định “backup không tính” cho mọi trường hợp, cũng không mặc định phải khôi phục toàn bộ hệ thống production chỉ để xuất một bản ghi khi có phương án khác. Cần:

- Lập danh mục backup và thời gian tồn tại.
- Xác định có thể truy vấn hoặc phục hồi an toàn không.
- Đánh giá nghĩa vụ pháp lý và khả năng kỹ thuật thực tế.
- Kiểm soát việc khôi phục để không tạo thêm rủi ro hoặc tái kích hoạt dữ liệu đã xóa.
- Ghi rõ quyết định và ngoại lệ hợp lệ nếu có.

### 22.3. Nếu hệ thống ghi thiếu metadata

Ví dụ doanh nghiệp không ghi được đối tác nào đã nhận dữ liệu do hệ thống cũ chỉ có một cờ “shared=true”. Không được **bịa danh sách bên nhận** trong phản hồi. Phải tìm chứng cứ khả dụng, xác định thông tin được luật yêu cầu, ghi khoảng trống, khắc phục kiến trúc và diễn đạt trung thực trong phạm vi được phép.

## 23. Privacy by Design cho khả năng truy cập

Khả năng đáp ứng DSAR nên được thiết kế **trước khi đưa sản phẩm vào vận hành**, thay vì tạo script truy vấn tùy ý khi người dùng yêu cầu.

### 23.1. Thiết kế theo nguyên tắc tối thiểu hóa

- Giảm dữ liệu không phục vụ mục đích.
- Đặt tên trường rõ và có chú giải.
- Gắn owner cho mỗi dataset và hệ thống.
- Giới hạn định danh theo mục đích, tránh theo dõi chéo vô lý.
- Có cách tìm dữ liệu theo định danh đã xác minh.
- Có cơ chế lọc dữ liệu người khác và ngoại lệ.
- Tách quyền **truy xuất**, **biên soạn** và **gửi**.
- Có vòng đời cho tệp tạm và dữ liệu xuất.
- Kiểm soát processor và kênh yêu cầu hỗ trợ.
- Kiểm tra khả năng export khi thêm SDK, vendor hoặc nguồn mới.

### 23.2. Kiến trúc tham khảo

~~~mermaid
flowchart TD
    R[DSAR intake và case management] --> V[Identity/authority verification]
    V --> O[Orchestrator có quyền giới hạn]
    O --> A[Account/profile adapter]
    O --> B[Learning progress adapter]
    O --> C[Support/CRM adapter]
    O --> D[Analytics/AI adapter]
    O --> E[Vendor request adapter]
    A --> F[Staging giới hạn quyền]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> Q[Review: scope, redaction, exceptions]
    Q --> P[Secure response package]
    P --> L[Delivery, audit và cleanup]
~~~

**Orchestrator** không nên có quyền admin vô hạn đối với mọi kho chỉ để tăng tốc DSAR. Dùng tài khoản dịch vụ hạn chế, ghi nhật ký, chạy theo case có mục đích, giới hạn xuất dữ liệu và rà soát truy cập. Khâu staging phải có lịch xóa phù hợp, không thành một data lake thứ hai.

### 23.3. Xuất theo hợp đồng dữ liệu thay vì copy database

Mỗi hệ thống có thể cung cấp một adapter trả về dữ liệu cá nhân và metadata cần thiết ở định dạng chuẩn:

~~~json
{
  "dataset": "learning_progress",
  "subject_ref": "learner_example_101",
  "data_categories": ["completed_lessons", "current_progress"],
  "items": [
    {
      "lesson_code": "PRIVACY-INTRO",
      "status": "completed"
    }
  ],
  "source": "learning_platform",
  "purpose": "provide_learning_progress",
  "data_owner": "learning_team"
}
~~~

Ví dụ giả lập; phản hồi thật cần xác định bên nhận, lưu giữ, ngoại lệ và những thông tin khác ở phần thích hợp. Không nên làm lộ tên host, khóa nội bộ hoặc bí mật hạ tầng không cần để người dùng hiểu dữ liệu của mình.

## 24. Pseudocode: điều phối yêu cầu truy cập

~~~text
function handleAccessRequest(request):
    case = record_request_and_applicable_deadline(request)
    identity = verify_requester_and_authority_proportionately(request)
    if not identity.sufficient:
        request_only_necessary_additional_verification()
        track_case_until_resolved_under_applicable_rules()
        return

    scope = interpret_request_under_applicable_law(request)
    sources = data_inventory.find_relevant_sources(identity.subject, scope)

    results = []
    for source in sources:
        authorized_connector = connector_with_least_privilege(source)
        records = authorized_connector.find_personal_data(identity.subject)
        results.append(records)

    response = review_personal_data_scope(results)
    response = protect_rights_of_others_and_apply_lawful_limits(response)
    response.add_required_processing_information()
    verify_completeness_and_correct_recipient(response)
    securely_deliver(response, identity.authorized_channel)
    retain_minimal_case_evidence()
    delete_temporary_export_under_policy()
~~~

Đây là **minh họa quy trình**. Trong sản phẩm thật, không chạy một job có thể tự động xuất tất cả thông tin trước khi xác minh danh tính, không gọi service bên ngoài bằng quyền rộng nếu chưa có cơ chế bảo vệ, và không coi một hàm redaction chung là đủ đánh giá mọi dữ liệu.

### 24.1. Bảo vệ chống dữ liệu đến muộn

Trong lúc DSAR diễn ra, dữ liệu có thể thay đổi. Cần xác định **thời điểm chốt phạm vi/ảnh chụp dữ liệu**, cơ chế truy vấn nhất quán và cách diễn giải biến động nếu ảnh hưởng đến phản hồi. Không tự làm sai lịch sử hoặc thay đổi dữ liệu nguồn để bộ export trông nhất quán.

### 24.2. Chống lạm dụng công cụ nội bộ

Một người có quyền vận hành DSAR không được tùy ý chạy truy vấn “mọi học viên có điểm thấp” ngoài case. Có thể ràng buộc case ID, subject reference, phạm vi nguồn, nhật ký truy cập và cơ chế phê duyệt khi nguồn đặc biệt nhạy cảm.

## 25. Mẫu hồ sơ xử lý DSAR

~~~yaml
# Mẫu giảng dạy, không phải schema bắt buộc.
case_id: dsar-illustration-001
right: access
request_received_at: 2026-11-30T02:00:00Z
jurisdiction_and_deadline: to_be_assessed_under_applicable_law
requester:
  reference: learner_example_101
  identity_verification: verified_using_proportionate_method
  representation: none
scope:
  request: all_personal_data_within_applicable_right
  clarification: not_required
systems_reviewed:
  - account_profile
  - learning_progress
  - support_tickets
  - analytics_if_applicable
  - recommendation_data_if_applicable
  - third_party_processors
other_sources_to_assess:
  - logs_and_traces
  - archives_and_backups
response:
  processing_information: prepared_from_verified_inventory
  personal_data_copy: reviewed
  third_party_data_review: complete
  lawful_limitations: documented_if_any
delivery:
  channel: authenticated_secure_portal
  status: pending_delivery
temporary_exports:
  cleanup: after_case_completion_per_policy
accountable_owner: privacy_operations
final_review: required
~~~

Những mục **to_be_assessed_under_applicable_law** hoặc **pending_delivery** phải được hoàn tất bằng dữ kiện thật trước khi đóng một hồ sơ production; chúng không phải bằng chứng quyền đã được thực thi.

### 25.1. Hồ sơ nên giữ gì?

- Thời điểm, kênh, loại yêu cầu.
- Kết quả xác minh và thẩm quyền ở mức cần thiết.
- Phạm vi/căn cứ và những bước làm rõ có thật.
- Nguồn đã tra, bên xử lý được liên hệ.
- Kết quả rà soát ngoại lệ và bảo vệ người khác.
- Thời điểm và kênh gửi phản hồi.
- Những khó khăn, khiếu nại và bước xử lý tiếp.
- Lịch xóa dữ liệu tạm, quyền xem hồ sơ case.

**Không cần giữ một bản sao đầy đủ của mọi bộ export vô thời hạn** chỉ để chứng minh đã trả lời. Chọn mức bằng chứng vừa đủ theo nghĩa vụ giải trình và hạn chế truy cập/lưu giữ.

## 26. Một phản hồi truy cập dễ hiểu nên được cấu trúc ra sao?

Một bộ phản hồi có thể gồm:

1. **Lời mở:** xác nhận phạm vi và thời điểm dữ liệu trong phản hồi.
2. **Các hoạt động xử lý:** mục đích, căn cứ/điều kiện khi cần, nhóm dữ liệu.
3. **Nguồn dữ liệu:** trực tiếp, gián tiếp và những nguồn có liên quan.
4. **Bên nhận:** những bên/người nhận hoặc nhóm người nhận trong phạm vi nghĩa vụ.
5. **Thời hạn lưu:** khoảng hoặc tiêu chí theo từng nhóm dữ liệu.
6. **Thông tin về chuyển quốc tế:** khi luật yêu cầu và có áp dụng.
7. **Quyền:** sửa, xóa, hạn chế, phản đối, khiếu nại và những quyền liên quan theo luật.
8. **Quyết định tự động/profiling:** nội dung luật yêu cầu khi áp dụng.
9. **Bản sao dữ liệu cá nhân:** theo mục đích hoặc hệ thống, có giải nghĩa trường.
10. **Phần không cung cấp:** mô tả minh bạch về giới hạn/ngoại lệ và lý do ở mức luật cho phép.
11. **Kênh liên hệ:** cách yêu cầu làm rõ, sửa thông tin sai hoặc thực hiện quyền khác.

### 26.1. Ví dụ lời mở

> “Chúng tôi đã kiểm tra các tập dữ liệu liên quan đến tài khoản được xác minh của bạn theo phạm vi yêu cầu. Bộ tài liệu gồm thông tin về mục đích xử lý, nhóm dữ liệu, nguồn, bên nhận, lưu giữ và bản sao dữ liệu cá nhân thuộc phạm vi cung cấp. Các trường kỹ thuật được giải thích trong phần chú giải. Nếu bạn phát hiện thông tin không chính xác hoặc cần làm rõ, bạn có thể liên hệ qua kênh được nêu ở cuối phản hồi.”

Không dùng nguyên mẫu nếu tổ chức **chưa xác minh đủ nguồn** hoặc đang áp dụng ngoại lệ cần giải thích khác.

### 26.2. Chú ý dữ liệu của bên thứ ba

Nếu một phần bị che để bảo vệ người khác, có thể ghi chú phù hợp như “một số thông tin định danh của cá nhân khác đã được hạn chế theo điều kiện áp dụng”. Không tiết lộ chính nội dung cần bảo vệ trong phần giải thích.

## 27. Tình huống xuyên suốt: người học yêu cầu toàn bộ dữ liệu

### 27.1. Bối cảnh giả định

Nền tảng **StudyHub** có:

- Hồ sơ tài khoản và lịch sử đổi email.
- Tiến độ học, bài nộp, chứng chỉ.
- Hệ thống ticket hỗ trợ.
- SDK analytics và data warehouse.
- Hệ thống gợi ý AI tạo nhãn “nguy cơ bỏ học”.
- Dịch vụ gửi thư bên ngoài.
- Log đăng nhập và kho backup.

Người học **M** gửi: “Tôi muốn biết mọi dữ liệu đang lưu về tôi, tại sao tôi bị xếp vào nhóm ít tương tác và bên nào có dữ liệu đó”.

Một nhân viên hỗ trợ định trả lời bằng ảnh chụp hồ sơ tài khoản, vì đó là dữ liệu duy nhất họ thấy trong giao diện quản trị.

### 27.2. Vì sao chưa đủ?

Ảnh chụp hồ sơ có thể bỏ sót:

- Tiến độ/bài nộp và các phiên bản dữ liệu.
- Email hỗ trợ hoặc ghi chú về M.
- Dữ liệu analytics liên kết được với M.
- Nhãn/điểm suy luận và hệ thống tạo ra chúng.
- Nhà cung cấp thư hoặc đối tác nhận dữ liệu.
- Log liên quan và thời hạn lưu.
- Những thông tin về mục đích, nguồn, quyền và quyết định tự động cần đánh giá.

### 27.3. Cách xử lý theo giai đoạn

**Giai đoạn 1 – Tiếp nhận và xác minh**

Ghi yêu cầu, xem luật áp dụng, xác minh người yêu cầu qua phương án phù hợp. Không hỏi M gửi hộ chiếu nếu phiên đăng nhập và phương thức xác thực hiện tại đủ cho rủi ro của thông tin cần cung cấp.

**Giai đoạn 2 – Khám phá**

Dùng inventory để tìm đúng các hệ thống liên quan. Xác định mã tài khoản cũ, email cũ và ID đối tác có liên kết được một cách đáng tin.

**Giai đoạn 3 – Thu thập**

Lấy dữ liệu tiến độ, ticket, analytics, nhãn AI và thông tin từ processor theo quyền được giao. Xem log và backup theo phạm vi/điều kiện. Không tạo quyền query tổng thể cho bất kỳ nhân viên hỗ trợ nào.

**Giai đoạn 4 – Rà soát**

Kiểm tra ghi chú của giảng viên có thông tin về học viên khác; dữ liệu của người khác được bảo vệ theo luật. Xác định nhãn “ít tương tác” có phải dữ liệu cá nhân về M và mô tả chức năng của nhãn.

**Giai đoạn 5 – Phản hồi**

Cung cấp thông tin xử lý, bản sao dữ liệu thuộc phạm vi, chú giải nhãn/mã, bên nhận, thời hạn và các quyền. Sử dụng kênh an toàn; giải thích phạm vi hoặc những giới hạn hợp lệ.

**Giai đoạn 6 – Hậu kiểm**

Ghi trạng thái hoàn thành, xử lý bản xuất tạm, cập nhật inventory nếu phát hiện nguồn bị bỏ sót và tạo bài kiểm thử để tránh lặp.

### 27.4. Ma trận kết quả

| Nguồn | Dữ liệu về M | Hành động đánh giá |
| --- | --- | --- |
| Account | Email, mã học viên, tùy chọn ngôn ngữ | Xuất dữ liệu liên quan, giải nghĩa mã |
| Learning | Bài đã học, tiến độ, đánh giá | Cung cấp trong phạm vi quyền, xét dữ liệu người khác trong bài nhóm |
| Support | Ticket và ghi chú có liên quan | Rà soát nội dung người khác, trích xuất/che hợp lệ |
| Analytics | Sự kiện liên kết tài khoản/thiết bị | Xem dữ liệu cá nhân thực tế và tính cần thiết |
| Recommendation | Điểm/nhãn về M | Xem thuộc phạm vi dữ liệu và thông tin về profiling/logic khi áp dụng |
| Email processor | Lịch sử gửi và dữ liệu nhận | Phối hợp theo vai trò/hợp đồng |
| Security logs | Đăng nhập, IP và sự kiện | Đánh giá dữ liệu cá nhân, giới hạn và yếu tố an toàn |
| Backup | Bản sao lịch sử | Đánh giá nghĩa vụ, khả năng truy xuất và ngoại lệ hợp lệ |

### 27.5. Những quyết định phải có căn cứ

- Nếu M không được xem toàn bộ tài liệu đánh giá có dữ liệu người khác, giới hạn chính xác nằm ở đâu?
- Nếu nhãn “nguy cơ bỏ học” là suy luận tự động, tổ chức sẽ giải thích mục đích, cách dùng và hệ quả thế nào?
- Nếu CRM chỉ lưu email cũ, có đủ bằng chứng đó là của M không?
- Nếu nhà cung cấp không hỗ trợ export theo tài khoản, có giải pháp nào được xây trong thời hạn phù hợp?
- Nếu một số nguồn đã hết hạn hợp lệ, cần phản hồi ra sao để không bịa dữ liệu?

Không có câu trả lời mặc định “được hết” hoặc “không được gì”; phải xử lý theo quyền và điều kiện luật áp dụng.

## 28. Sự cố bảo mật có thể xảy ra ngay trong quy trình DSAR

Một số nguy cơ đáng chú ý:

- Gửi file phản hồi cho **sai email** do chọn nhầm liên hệ.
- Xác minh nhầm hai người có tên giống nhau.
- Dùng link tải không có xác thực và không hết hạn.
- Nhân viên hỗ trợ để file ZIP ở thư mục dùng chung.
- Gói export chứa ID và thông tin của học viên khác.
- Script truy vấn DSAR ghi toàn bộ dữ liệu vào log để debug.
- Nhà cung cấp nhận yêu cầu DSAR kèm quá nhiều thông tin không cần.
- File tạm tồn tại lâu hơn lịch chính sách.
- Phục hồi dữ liệu cũ làm tái xuất hiện thông tin đã xóa hoặc sửa.

### 28.1. Hành động khi phát hiện gửi nhầm

1. Xác định tài liệu, người nhận, thời gian và khả năng truy cập.
2. Thu hồi link/khóa truy cập hoặc hạn chế tiếp tục khi có thể.
3. Bảo toàn chứng cứ tối thiểu, không tạo thêm nhiều bản sao.
4. Đánh giá dữ liệu, mức độ tác động và những người bị ảnh hưởng.
5. Xác định nghĩa vụ thông báo và xử lý sự cố theo luật/hợp đồng.
6. Khắc phục việc xác minh, đánh dấu file, phân quyền, review và kênh.
7. Hậu kiểm để giảm nguy cơ lặp lại.

Quy trình thực hiện quyền phải **bảo vệ người yêu cầu**, chứ không tạo một đường lộ dữ liệu mới.

## 29. Đánh giá tác động quyền riêng tư của hệ thống DSAR

**PIA** hoặc **DPIA** có thể cần được sàng lọc khi thiết kế hệ thống quyền truy cập có quy mô lớn, tự động liên kết dữ liệu nhiều nguồn, có dữ liệu nhạy cảm, xử lý trẻ em hoặc tạo rủi ro đáng kể.

### 29.1. Vì sao một hệ thống thực hiện quyền cũng có rủi ro?

Hệ thống DSAR có thể được thiết kế như một công cụ tập trung dữ liệu từ hàng chục nguồn về một bộ hồ sơ cá nhân. Nó giúp thực hiện quyền nhưng cũng có thể tạo khả năng **theo dõi và tập hợp thông tin** vượt quá nhu cầu nếu không có giới hạn.

| Hoạt động | Rủi ro đối với cá nhân | Biện pháp giảm thiểu |
| --- | --- | --- |
| Hợp nhất nhiều ID tự động | Gộp nhầm hồ sơ, lộ dữ liệu của người khác | Độ tin cậy liên kết, kiểm tra trường hợp mơ hồ |
| Truy vấn tập trung không hạn chế | Nhân viên xem dữ liệu ngoài case | Least privilege, case ID, audit và review |
| Lưu bộ export tập trung dài hạn | Tăng thiệt hại khi lộ dữ liệu | Tệp tạm có TTL, mã hóa, xóa theo lịch |
| Xác minh bằng giấy tờ quá mức | Thu thêm dữ liệu định danh rất nhạy cảm | Xác minh tương xứng, không giữ bản sao thừa |
| Export không redaction | Lộ dữ liệu người khác | Review và quy tắc che theo luật |
| Trả kết quả qua link công khai | Truy cập trái phép dữ liệu cá nhân | Link có xác thực, hết hạn và kiểm tra người nhận |
| Processor không có kiểm soát DSAR | Yêu cầu bị bỏ sót, dữ liệu bị chuyển nhiều nơi | Hợp đồng, API, vai trò và kênh an toàn |
| Hệ thống tự động từ chối vì lỗi tìm kiếm | Người dùng bị cản quyền | Theo dõi lỗi, xem xét con người và giải trình |

PIA/DPIA không chỉ chấm điểm “cao/trung bình/thấp”: cần mô tả **mục đích, loại dữ liệu, hệ thống, người có quyền, rủi ro cho cá nhân, biện pháp, rủi ro còn lại và người phê duyệt** theo luật/quy trình.

## 30. Đo hiệu quả chương trình quyền truy cập

Nên đo cả **tuân thủ quy trình** và **chất lượng kết quả**, không chỉ đếm số ticket đóng.

| Chỉ số | Câu hỏi |
| --- | --- |
| Tỷ lệ phản hồi đúng hạn | Có đáp ứng mốc luật/quy trình cho từng phạm vi không? |
| Tỷ lệ xác minh thành công | Người hợp lệ có dễ thực hiện quyền nhưng vẫn an toàn? |
| Độ bao phủ hệ thống | Các nguồn có dữ liệu cá nhân đã có adapter/quy trình tìm chưa? |
| Số yêu cầu phát hiện thiếu nguồn | Inventory có bỏ quên vendor, log, warehouse hoặc AI không? |
| Tỷ lệ gói cần sửa vì dữ liệu người khác | Bộ lọc/redaction có chính xác không? |
| Tỷ lệ lỗi nhà cung cấp | Processor có hỗ trợ trong thời hạn phù hợp không? |
| Mức hiểu của người nhận | Họ có hiểu trường, nhãn suy luận, nguồn và quyền không? |
| Số sự cố gửi nhầm | Quy trình delivery có an toàn không? |
| Thời gian tồn tại file tạm | Có dọn dẹp theo chính sách không? |
| Yêu cầu lặp do trả lời chưa đủ | Có thể cải thiện giải nghĩa và cấu trúc phản hồi? |

Không thu thêm hồ sơ hành vi nhạy cảm chỉ để đo các chỉ số này. Ưu tiên báo cáo **tổng hợp theo loại yêu cầu và hệ thống**, chỉ truy cập case cụ thể khi cần điều tra.

## 31. Checklist triển khai và kiểm thử

### A. Quy trình, quyền và luật

- [ ] Có kênh tiếp nhận yêu cầu rõ, dễ tìm và có owner.
- [ ] Có quy trình nhận biết yêu cầu dù người dùng không viết đúng từ “DSAR”.
- [ ] Đã xác định luật áp dụng, phạm vi quyền, thời hạn và ngoại lệ.
- [ ] Xác minh danh tính/người đại diện theo mức tương xứng.
- [ ] Có cơ chế yêu cầu làm rõ phù hợp, không tự thu hẹp quyền.
- [ ] Có phương án xử lý yêu cầu lặp, từ chối hoặc phí theo điều kiện luật.
- [ ] Có quy trình phản hồi nếu không tìm thấy dữ liệu hoặc áp dụng giới hạn.

### B. Dữ liệu và bên nhận

- [ ] Data inventory có owner, nhóm dữ liệu, mục đích, nguồn, bên nhận và retention.
- [ ] Cơ chế tra cứu bao gồm email cũ/ID liên kết đáng tin khi cần.
- [ ] CSDL, ticket, file, analytics, AI/profiling và log được đánh giá.
- [ ] Có quy trình cho dữ liệu phi cấu trúc và dữ liệu người khác.
- [ ] Processor/subprocessor và controller độc lập được phân vai phù hợp.
- [ ] Xác định nơi lưu/truy cập xuyên biên giới và biện pháp liên quan khi áp dụng.
- [ ] Có quy trình xem xét archive/backup theo luật và khả năng thực tế.

### C. Bảo vệ và phản hồi

- [ ] Người truy xuất chỉ có quyền tối thiểu theo case.
- [ ] Không lưu tràn lan dữ liệu người dùng trong log của công cụ DSAR.
- [ ] Gói phản hồi có phần giải thích và dữ liệu cá nhân thực tế phù hợp.
- [ ] Các trường/mã khó hiểu có chú giải chính xác.
- [ ] Đã rà soát quyền người khác, bí mật hợp lệ và ngoại lệ cụ thể.
- [ ] Có kiểm tra người nhận, kênh bảo mật và thời hạn link.
- [ ] Có thời hạn xóa file tạm và chứng cứ phản hồi tối thiểu.
- [ ] Không hứa xóa/chỉnh sửa ngay chỉ vì người dùng đang yêu cầu truy cập.

### D. Duy trì và cải tiến

- [ ] Đã kiểm thử tình huống nhiều thiết bị, đổi email, người đại diện.
- [ ] Đã kiểm thử hỗn hợp dữ liệu có cấu trúc và phi cấu trúc.
- [ ] Đã kiểm thử vendor không phản hồi và nguồn không truy vấn được.
- [ ] Đã kiểm thử trường hợp dữ liệu của hai người bị gộp nhầm.
- [ ] Có quy trình đánh giá lại khi thêm SDK, AI, kho mới hoặc đổi retention.
- [ ] Đã sàng lọc PIA/DPIA khi hệ thống tập hợp dữ liệu rủi ro cao.
- [ ] Có đo độ đầy đủ, đúng hạn, an toàn và mức hiểu của người dùng.

## 32. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Người dùng có quyền truy cập nên phải được quyền SQL vào database.” | Quyền truy cập dữ liệu cá nhân không phải quyền admin hệ thống. |
| “Trang hồ sơ đã hiển thị hết dữ liệu.” | Có thể còn CRM, ticket, log, analytics, AI và bên xử lý. |
| “Tải một file privacy policy là đủ.” | Quyền truy cập còn liên quan đến dữ liệu cá nhân cụ thể đang xử lý. |
| “Dữ liệu suy luận không phải dữ liệu cá nhân vì không do người dùng nhập.” | Nhãn/điểm liên quan người xác định có thể là dữ liệu cá nhân. |
| “Mọi raw log phải gửi toàn bộ nguyên văn.” | Phải xét dữ liệu cá nhân, phạm vi quyền, quyền người khác và ngoại lệ. |
| “Trong tài liệu có dữ liệu người khác thì từ chối tất cả.” | Cần đánh giá cách cung cấp phần dữ liệu liên quan mà vẫn bảo vệ người khác. |
| “Dữ liệu đặt ở nhà cung cấp nên controller không cần tìm.” | Phải xem vai trò/trách nhiệm, hợp đồng và luồng hỗ trợ thực hiện quyền. |
| “Yêu cầu truy cập luôn bằng quyền di chuyển dữ liệu.” | Điều 15 và Điều 20 GDPR có phạm vi/điều kiện khác nhau. |
| “Yêu cầu quá rộng thì người dùng phải tự biết tên bảng.” | Cần xử lý phạm vi hợp lý, làm rõ khi phù hợp mà không tạo rào cản vô lý. |
| “Cứ có nghi ngờ thì đòi giấy tờ định danh cho mọi trường hợp.” | Xác minh dựa trên nghi ngờ hợp lý và mức cần thiết; không thu dữ liệu thừa. |
| “Đã mã hóa hoặc pseudonymize là không còn dữ liệu cá nhân.” | Khả năng liên kết/nhận dạng phải xem theo bối cảnh. |
| “Có yêu cầu lần hai là được thu phí.” | Phí/ngoại lệ phải đáp ứng điều kiện theo luật; GDPR có quy định riêng. |
| “Backup luôn ngoài phạm vi quyền.” | Cần đánh giá nghĩa vụ, khả năng truy xuất và ngoại lệ hợp lệ. |
| “Chỉ cần gửi ZIP qua email là đã xong.” | Cần đúng người, an toàn, đầy đủ và dễ hiểu. |
| “Không tìm được dữ liệu nghĩa là không tồn tại.” | Cần kiểm tra hạn chế tìm kiếm và các nguồn chưa được lập bản đồ. |
| “Quyền truy cập đồng nghĩa dữ liệu phải được xóa.” | Đây là quyền khác với yêu cầu xóa, có điều kiện riêng. |
| “Thông tin nội bộ là bí mật nên khỏi cung cấp gì.” | Phải xem phạm vi dữ liệu cá nhân và những giới hạn luật định, không từ chối máy móc. |
| “Có thể giữ file DSAR vĩnh viễn để chứng minh.” | Bộ export chứa nhiều dữ liệu cá nhân, cần giới hạn lưu giữ và quyền. |

## 33. Câu hỏi tự kiểm tra

**Câu 1.** Người học hỏi “Có dữ liệu nào về tôi?”, đội hỗ trợ gửi ảnh chụp trang hồ sơ. Có đủ chưa?

**Gợi ý:** Không mặc định. Cần xem các tập dữ liệu cá nhân khác, thông tin xử lý và phạm vi luật; trang hồ sơ chỉ là một nguồn.

**Câu 2.** Quyền truy cập khác gì quyền di chuyển dữ liệu?

**Gợi ý:** Quyền truy cập gồm xác nhận xử lý, dữ liệu cá nhân và thông tin liên quan theo phạm vi Điều 15; portability Điều 20 có điều kiện và tập dữ liệu riêng.

**Câu 3.** GDPR Điều 15 quy định những loại thông tin nào ngoài bản sao dữ liệu?

**Gợi ý:** Mục đích, nhóm dữ liệu, người nhận, retention, quyền khác, khiếu nại, nguồn dữ liệu và một số thông tin quyết định tự động khi áp dụng.

**Câu 4.** Người học yêu cầu truy cập qua một email chưa xác minh. Có nên gửi ngay toàn bộ kết quả tới email đó?

**Gợi ý:** Không. Cần xác minh danh tính thích hợp; rủi ro gửi nhầm có thể rất lớn. Nhưng cũng không yêu cầu giấy tờ thừa nếu có phương án an toàn hơn.

**Câu 5.** Một báo cáo đánh giá có dữ liệu của người học A và B. Có thể từ chối toàn bộ yêu cầu của A không?

**Gợi ý:** Không tự động. Xem phần dữ liệu liên quan A, khả năng trích xuất/che thông tin B, quyền người khác và ngoại lệ hợp lệ.

**Câu 6.** Theo GDPR Điều 12(3), thời hạn mặc định và điều kiện gia hạn là gì?

**Gợi ý:** Không chậm trễ không cần thiết và trong một tháng từ khi nhận; có thể gia hạn tối đa hai tháng khi cần do phức tạp/số lượng, thông báo trong tháng đầu kèm lý do.

**Câu 7.** Một điểm AI dự báo nguy cơ bỏ học có phải không cần xem khi DSAR vì nó “do máy tự tạo”?

**Gợi ý:** Không. Điểm suy luận liên quan cá nhân có thể là dữ liệu cá nhân và những nghĩa vụ về profiling/quyết định tự động có thể liên quan.

**Câu 8.** Hệ thống có dữ liệu trong log nhưng không có user ID trực tiếp. Cần làm gì?

**Gợi ý:** Xem định danh liên kết được, data mapping, dữ liệu thực tế, quyền và ngoại lệ; không kết luận tự động rằng log không liên quan.

**Câu 9.** Có nên giữ toàn bộ file DSAR xuất ra trong nhiều năm để “làm bằng chứng”?

**Gợi ý:** Không mặc định. Chỉ lưu chứng cứ cần thiết với căn cứ, quyền và lịch lưu phù hợp; bộ export tạm cần được quản lý chặt.

**Câu 10.** Nhà cung cấp nói không có nút export dữ liệu của người dùng. Controller có thể từ chối ngay không?

**Gợi ý:** Không tự động. Cần xem nghĩa vụ, hợp đồng, khả năng kỹ thuật, phương án thay thế và ngoại lệ thật; lỗ hổng nhà cung cấp là vấn đề cần khắc phục.

**Câu 11.** Nếu người học yêu cầu sửa một điểm sai trong bộ dữ liệu nhận được, đây chỉ còn là yêu cầu truy cập không?

**Gợi ý:** Yêu cầu mới có thể liên quan quyền chỉnh sửa; cần quy trình phân loại và thực hiện quyền tương ứng theo luật.

**Câu 12.** Tại sao gửi file đúng email nhưng qua link công khai không hết hạn vẫn rủi ro?

**Gợi ý:** Link có thể bị chuyển tiếp hoặc lộ, cho phép truy cập trái phép. Cần kênh và quyền tải phù hợp với mức nhạy cảm.

## 34. Bài tập tình huống tổng hợp

**Đề bài:** Nền tảng học trực tuyến **OpenStudy** có tài khoản, tiến độ, điểm bài tập, CRM, analytics, một mô hình dự báo rủi ro bỏ học, ticket hỗ trợ, log đăng nhập, email provider và kho backup. Người học A thay email hai lần, đã dùng hai thiết bị và từng học chung nhóm với người học B. A gửi:

> “Hãy cho tôi bản sao dữ liệu về tôi, giải thích vì sao hệ thống cho rằng tôi có nguy cơ bỏ học, các bên đã nhận dữ liệu của tôi và thời gian lưu giữ. Tôi cũng muốn biết thông tin về bạn học B có xuất hiện trong bài nhóm không.”

Một nhân viên định chạy script nối email mới với mọi bảng rồi gửi ZIP qua một đường link tải công khai. Nhà cung cấp analytics nói chỉ xuất dữ liệu theo device ID; dữ liệu từ thiết bị cũ chưa được ánh xạ rõ.

### Yêu cầu thực hiện

1. **Tiếp nhận:** xác định yêu cầu gồm những phần nào thuộc quyền truy cập và phần nào cần đánh giá quyền của người khác.
2. **Pháp lý:** lấy GDPR Điều 12/15 làm ví dụ, nêu thông tin và thời hạn cần xem; đối chiếu luật áp dụng thực tế.
3. **Xác minh:** thiết kế cách xác thực A và kiểm tra email cũ/mới mà không yêu cầu thừa dữ liệu.
4. **Identity resolution:** xử lý hai thiết bị, hai email cũ và việc dễ nhầm người.
5. **Inventory:** lập danh sách hệ thống nội bộ và bên nhận cần đánh giá.
6. **Dữ liệu AI:** xem nhãn dự báo, nguồn, mục đích, tác động và thông tin về logic khi nghĩa vụ áp dụng.
7. **Dữ liệu người khác:** quyết định cách bảo vệ B trong tài liệu nhóm mà vẫn thực hiện đúng quyền của A.
8. **Log/backup:** nêu cách đánh giá phạm vi, tìm kiếm, giới hạn kỹ thuật và ngoại lệ hợp lệ.
9. **Processor:** yêu cầu nhà cung cấp analytics/email hỗ trợ thế nào; xử lý nếu device ID chưa liên kết đủ chắc.
10. **Cung cấp:** chọn kênh an toàn, định dạng có chú giải và bước kiểm tra người nhận.
11. **Hậu kiểm:** quy định xử lý file tạm, bằng chứng, thời hạn và cải tiến các adapter.
12. **Đánh giá tác động:** nêu ít nhất ba rủi ro nếu tập trung dữ liệu mọi hệ thống vào một công cụ DSAR.
13. **Kiểm thử:** đề xuất các case gửi nhầm người, ID không khớp, dữ liệu B lẫn vào A, vendor không phản hồi, backup restore và gói dữ liệu thiếu AI.

### Tiêu chí đạt

Bài làm phải cho thấy **bản đồ dữ liệu đủ rộng nhưng giới hạn đúng cá nhân**, xác minh an toàn và tương xứng, xử lý dữ liệu suy luận và dữ liệu người khác có cơ sở, lập được phản hồi dễ hiểu, cung cấp qua kênh an toàn, phối hợp với các bên xử lý và có chứng cứ. Không giải bài bằng cách trao quyền truy vấn database trực tiếp cho người học hoặc bằng cách gửi toàn bộ file thô qua link công khai.

## 35. Ghi nhớ

**Quyền truy cập dữ liệu cá nhân** giúp cá nhân biết dữ liệu nào về mình đang được xử lý và hiểu các hoạt động xử lý liên quan. Đây là quyền về **thông tin và dữ liệu cá nhân**, không phải quyền truy cập hạ tầng kỹ thuật.

Một hệ thống thực hiện quyền hiệu quả cần kết hợp **căn cứ và thời hạn pháp lý, xác minh danh tính tương xứng, data inventory, khả năng truy tìm đa nguồn, phối hợp processor, bảo vệ dữ liệu người khác, phản hồi rõ ràng và cung cấp an toàn**. Privacy by Design giúp xây khả năng này ngay từ kiến trúc, giảm dữ liệu dư và kiểm soát bản sao tạm; đánh giá tác động và kiểm thử giúp tránh biến một quy trình thực hiện quyền thành nguồn rủi ro mới. Mục tiêu cuối cùng là **cho người dùng cái nhìn trung thực, hữu ích và an toàn về dữ liệu của chính mình, với trách nhiệm giải trình có thể kiểm chứng**.
