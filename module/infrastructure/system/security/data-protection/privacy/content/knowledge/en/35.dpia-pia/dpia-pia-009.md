# Cập nhật đánh giá khi hệ thống thay đổi: Duy trì DPIA và PIA trong suốt vòng đời sản phẩm

## 1. Vì sao một DPIA/PIA đã hoàn thành vẫn cần được cập nhật?

Một nền tảng học tập đã đánh giá tác động quyền riêng tư khi ra mắt: hệ thống chỉ lưu tài khoản, bài học và kết quả kiểm tra. Sáu tháng sau, nhóm sản phẩm bổ sung **phân tích hành vi theo từng học sinh**, tích hợp **nhà cung cấp AI**, mở thêm **khu vực lưu trữ** và giữ nhật ký lâu hơn để đo hiệu quả học tập. Tài liệu đánh giá ban đầu có thể đã được phê duyệt, nhưng những điều kiện tạo ra kết luận “rủi ro chấp nhận được” đã thay đổi.

**Cập nhật đánh giá khi hệ thống thay đổi** là hoạt động xem xét lại phạm vi xử lý dữ liệu, mục đích, luồng dữ liệu, người nhận, công nghệ, quyền của chủ thể và các biện pháp kiểm soát để xác định liệu đánh giá tác động quyền riêng tư trước đây còn đúng không. Khi phát hiện rủi ro mới hoặc rủi ro tăng, tổ chức phải điều chỉnh phương án thiết kế, ghi nhận rủi ro còn lại và thực hiện đúng quy trình phê duyệt trước hoặc trong quá trình thay đổi theo yêu cầu áp dụng.

Bài học này thuộc chương **DPIA và PIA** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Mục tiêu rộng hơn của module là bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định và giới hạn mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư. Việc duy trì DPIA/PIA tạo liên kết giữa những cam kết đó với **các thay đổi thực tế** trong sản phẩm và hạ tầng.

Sau bài học, người học có thể:

1. Nhận biết thay đổi nào phải được **sàng lọc lại rủi ro quyền riêng tư** và khi nào cần cập nhật đánh giá đầy đủ.
2. So sánh **phạm vi trước và sau** của hệ thống bằng bản đồ dữ liệu, mục đích, bên nhận, công nghệ, thời hạn lưu và luồng thực hiện quyền.
3. Đánh giá rủi ro phát sinh hoặc tăng lên đối với **cá nhân**, nhất là trẻ em và người có dữ liệu nhạy cảm.
4. Quản lý phiên bản tài liệu, hành động giảm thiểu, rủi ro còn lại và quyết định chấp thuận trong quy trình phát triển/phát hành.
5. Xác minh rằng biện pháp đã cam kết thực sự được triển khai và biết khi nào cần đánh giá lại.

> **Lưu ý pháp lý:** Tên gọi PIA (Privacy Impact Assessment), DPIA (Data Protection Impact Assessment), ngưỡng phải thực hiện, việc tham vấn và yêu cầu phê duyệt khác nhau theo quốc gia và bối cảnh xử lý. Bài học trình bày một quy trình quản trị có thể áp dụng rộng rãi; tổ chức phải đối chiếu quy định hiện hành, hướng dẫn của cơ quan có thẩm quyền, hợp đồng và chính sách nội bộ cho từng hoạt động cụ thể. Không tự giả định mọi thay đổi đều bắt buộc lập một DPIA mới hoặc một mốc thời gian rà soát chung cho mọi quốc gia.

## 2. DPIA và PIA là tài liệu sống

**PIA** thường được dùng theo nghĩa rộng: phương pháp xác định và giảm tác động tới quyền riêng tư của một hoạt động, dự án hoặc hệ thống. **DPIA** thường chỉ một dạng đánh giá có cấu trúc gắn với nghĩa vụ bảo vệ dữ liệu trong những khuôn khổ pháp lý cụ thể, ví dụ GDPR. Nội dung và tên biểu mẫu có thể khác nhau, nhưng việc cập nhật đều cần dựa trên **sự thay đổi của hoạt động xử lý và rủi ro**.

| Khái niệm | Vai trò | Điều cần kiểm tra khi hệ thống đổi |
|---|---|---|
| **Sàng lọc (screening)** | Quyết định hoạt động có cần PIA/DPIA hoặc rà soát sâu hơn không | Thay đổi có làm tăng rủi ro, thêm mục đích, bên nhận, nhóm chủ thể hoặc hình thức xử lý không? |
| **Đánh giá hiện có (baseline)** | Ghi nhận thiết kế, giả định, rủi ro và biện pháp đã được chấp thuận | Phần nào vẫn đúng, phần nào đã lỗi thời? |
| **Cập nhật đánh giá** | Bổ sung hoặc sửa phạm vi, rủi ro, biện pháp và quyết định | Đã kiểm tra đủ sự thay đổi so với baseline và tác động liên đới chưa? |
| **Đánh giá mới** | Thiết lập phạm vi độc lập cho hoạt động mới hoặc thay đổi quá lớn | Ranh giới hoạt động mới có rõ hơn nếu tách ra thành hồ sơ riêng không? |
| **Rà soát định kỳ** | Phát hiện thay đổi tích lũy, giả định hết hiệu lực, biện pháp suy giảm | Đánh giá có còn phản ánh hệ thống đang vận hành không? |

Một DPIA có trạng thái **Approved** tại phiên bản 1.0 chỉ nói rằng phiên bản đó đã được xem xét trong phạm vi và giả định được ghi nhận. Nó không phải giấy phép chung cho mọi tích hợp hoặc cách dùng dữ liệu về sau.

### 2.1. Khi nào phải cập nhật?

Ở mức quản trị, mọi **thay đổi có khả năng ảnh hưởng đến dữ liệu cá nhân** cần được xem xét qua bước sàng lọc thích hợp. Bước này có thể kết luận **không thay đổi đáng kể rủi ro**, **cần cập nhật một phần**, **cần đánh giá sâu lại** hoặc **cần đánh giá mới**. Khi luật áp dụng yêu cầu đánh giá hoặc rà soát theo trường hợp cụ thể, quy trình nội bộ không thể dùng kết luận sàng lọc để bỏ qua nghĩa vụ đó.

Ví dụ, theo cách tiếp cận của GDPR, DPIA cần được xem xét lại khi cần thiết để đánh giá liệu xử lý vẫn phù hợp với DPIA, ít nhất khi có thay đổi về rủi ro do hoạt động xử lý tạo ra. Với các khuôn khổ khác, phải kiểm tra yêu cầu tương ứng thay vì suy rộng từ ví dụ này.

### 2.2. Điều gì không tự động là “thay đổi đáng kể”?

Đổi màu nút, sửa lỗi chính tả hoặc tối ưu truy vấn mà **không làm đổi mục đích, dữ liệu, quyền, bên nhận, bảo mật hay rủi ro** có thể chỉ cần ghi lại kết quả sàng lọc. Tuy nhiên, một thay đổi được gọi là “sửa giao diện” vẫn có thể quan trọng nếu nó:

- Bật mặc định lựa chọn chia sẻ dữ liệu.
- Thêm theo dõi hành vi, pixel hoặc SDK phân tích.
- Tạo thêm trường trong log hoặc URL.
- Thay đổi ai được xem hồ sơ.
- Khiến người dùng khó tìm cách rút đồng ý hoặc yêu cầu xóa.

Tên ticket hay số dòng code không phải tiêu chí đáng tin để quyết định mức độ tác động quyền riêng tư.

## 3. Các tác nhân kích hoạt rà soát lại đánh giá

### 3.1. Ma trận thay đổi

| Nhóm thay đổi | Ví dụ | Câu hỏi ưu tiên |
|---|---|---|
| **Mục đích** | Dùng dữ liệu giao dịch để quảng cáo hoặc huấn luyện mô hình | Mục đích mới có tương thích, có căn cứ và đã thông báo phù hợp không? |
| **Loại dữ liệu** | Thu giấy tờ định danh, vị trí chính xác, dữ liệu sức khỏe | Có bắt buộc, có phương án giảm dữ liệu, rủi ro mới là gì? |
| **Nhóm chủ thể** | Mở sản phẩm cho trẻ em, người lao động hoặc nhóm dễ bị tổn thương | Nhu cầu bảo vệ và thực hiện quyền có thay đổi không? |
| **Quy mô** | Từ thử nghiệm một lớp sang hàng triệu hồ sơ | Khả năng và hậu quả của sự cố, tái định danh hoặc lạm dụng có tăng không? |
| **Công nghệ** | AI profiling, nhận dạng, session replay, định vị, phân tích dự đoán | Có suy luận đặc điểm nhạy cảm hoặc quyết định ảnh hưởng cá nhân không? |
| **Đối tác/nhà xử lý** | Thêm nhà cung cấp analytics hoặc cổng xác minh | Bên nhận cần dữ liệu gì, có thỏa thuận và kiểm soát phù hợp không? |
| **Vị trí và chuyển dữ liệu** | Chuyển sang trung tâm dữ liệu/khu vực pháp lý mới | Nơi lưu, luồng xuyên biên giới và nghĩa vụ liên quan thay đổi ra sao? |
| **API và quyền** | Thêm endpoint export, cho phép truy vấn hàng loạt | Ai được truy cập trường nào, có thể vượt tenant hoặc mục đích không? |
| **Thời hạn lưu** | Kéo dài log từ ngắn hạn sang nhiều năm | Có căn cứ, nhu cầu, giới hạn quyền và cơ chế xóa không? |
| **Tích hợp dữ liệu** | Ghép tài khoản học tập, thanh toán và hành vi | Có tạo khả năng suy luận hoặc tái định danh mới không? |
| **Kiểm soát bảo mật** | Bỏ masking, đổi mã hóa, thay cơ chế quản lý khóa | Mức độ bảo vệ bản rõ, quyền giải mã và điểm chia sẻ đổi thế nào? |
| **Quyền người dùng** | Thay consent banner, quy trình phản đối hoặc xóa | Có dễ thực hiện quyền và đồng bộ xuống các hệ thống không? |
| **Sự cố/kiểm toán** | Lộ dữ liệu, phát hiện log thừa hoặc truy cập trái quyền | Giả định rủi ro trước đây sai hay biện pháp bị vô hiệu không? |
| **Ngừng dịch vụ/migration** | Chuyển dữ liệu sang sản phẩm mới, xóa hệ thống cũ | Bản sao, backup, quyền truy cập và trách nhiệm xóa được xử lý sao? |

Danh sách là **gợi ý sàng lọc**, không phải bảng phân loại pháp lý tự động. Một thay đổi nhỏ ở nhiều khía cạnh cộng lại cũng có thể tăng rủi ro đáng kể.

### 3.2. Những thay đổi âm thầm dễ bị bỏ qua

- Nhà cung cấp cập nhật mặc định SDK để thu thêm tín hiệu.
- Một tính năng cũ bắt đầu phục vụ nhiều nhóm người dùng hơn.
- API trả thêm trường do serializer dùng chung được thay đổi.
- Dịch vụ phân tích bắt đầu giữ raw event thay vì chỉ số liệu tổng hợp.
- Queue/dead-letter queue tồn dữ liệu lâu hơn do lỗi vận hành.
- Chính sách backup đổi khiến dữ liệu bị xóa ở nguồn vẫn tồn tại ở nhiều bản sao.
- Cơ chế hỗ trợ khách hàng được cấp quyền rộng để xử lý ticket nhanh hơn.
- Biện pháp dự kiến trong DPIA trước đây chưa từng được triển khai hoặc đã bị tắt.

Do đó ngoài ticket sản phẩm, nguồn kích hoạt cập nhật còn gồm **hợp đồng đối tác, thay đổi cấu hình hạ tầng, release notes SDK, kết quả kiểm thử, kiểm toán và báo cáo sự cố**.

## 4. Thiết lập baseline có thể so sánh

Không thể đánh giá “thay đổi” nếu không biết trạng thái trước. Mỗi hồ sơ PIA/DPIA cần liên kết tới một **baseline** gồm ít nhất:

| Thành phần baseline | Cần lưu ở mức nào? |
|---|---|
| Tên hoạt động và chủ sở hữu | Dịch vụ, quy trình, bộ phận chịu trách nhiệm, phiên bản |
| Mục đích và căn cứ xử lý | Mục đích được chấp thuận, căn cứ theo luật áp dụng, thông báo liên quan |
| Nhóm chủ thể dữ liệu | Khách hàng, trẻ em, phụ huynh, nhân viên, đối tác hoặc nhóm khác |
| Danh mục dữ liệu | Trường, nhãn phân loại, dữ liệu dẫn xuất, thông tin có thể suy luận |
| Luồng dữ liệu | Nguồn, API, microservice, kho lưu, event, đối tác và bên nhận cuối có liên quan |
| Quy mô và tần suất | Số chủ thể, lượng bản ghi, tốc độ/khối lượng, phạm vi địa lý khi thích hợp |
| Quyền và điểm giải mã | Người có quyền xem/xuất/sửa/xóa, hệ thống xử lý bản rõ |
| Thời hạn và xóa | Chính sách chính, backup, cache, log, dữ liệu của bên nhận |
| Quyền chủ thể | Cách thông báo, truy cập, chỉnh sửa, phản đối, rút đồng ý, yêu cầu xóa |
| Biện pháp kiểm soát | Kiểm soát đã triển khai **và chứng cứ xác minh**, không chỉ cam kết |
| Rủi ro còn lại | Tình huống rủi ro, mức độ, người chấp nhận và điều kiện cho phép |
| Quyết định | Trạng thái phê duyệt, ngày, phạm vi, phiên bản tài liệu, yêu cầu rà soát |

Nếu baseline thiếu sơ đồ dữ liệu hoặc danh sách nhà cung cấp, nhóm cần bổ sung những phần thiếu trong phạm vi đánh giá trước khi kết luận rủi ro không tăng. Không nên dùng tài liệu cũ còn thiếu thông tin như bằng chứng rằng hiện trạng vẫn an toàn.

### 4.1. Ghi trạng thái “trước – sau – tác động”

Ví dụ:

| Thuộc tính | Trước thay đổi | Sau thay đổi | Tác động cần đánh giá |
|---|---|---|---|
| Analytics | Thống kê số lượt học tổng hợp | Sự kiện gắn mã học sinh | Có thể lập hồ sơ hành vi từng trẻ |
| Bên nhận | Chỉ nhóm sản phẩm nội bộ | Thêm nền tảng phân tích bên ngoài | Chia sẻ, trách nhiệm và vị trí lưu mới |
| Retention | Sự kiện thô xóa sớm | Giữ lịch sử lâu hơn | Tăng khả năng suy luận và thiệt hại nếu lộ |
| Quyền xem | Chỉ giáo viên được phân công | Thêm đội vận hành chung | Tăng bề mặt truy cập nội bộ |
| Consent/objection | Chưa có tracking tùy chọn | Có công cụ đo lường tùy chọn | Cần cơ chế lựa chọn và chặn hiệu lực |

Cột “tác động” là **câu hỏi cần xác minh**. Nó chưa phải kết luận cuối cùng về mức rủi ro hoặc nghĩa vụ pháp lý.

## 5. Quy trình sàng lọc và quyết định mức cập nhật

Một thay đổi có thể đi qua các trạng thái quyết định sau:

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi hệ thống] --> B[Thu baseline PIA/DPIA và mô tả thay đổi]
    B --> C{Có ảnh hưởng hoạt động xử lý dữ liệu cá nhân?}
    C -->|Không có căn cứ cho thấy ảnh hưởng| D[Ghi sàng lọc và lý do]
    C -->|Có hoặc chưa chắc| E[Phân tích thay đổi và luồng dữ liệu]
    E --> F{Có rủi ro mới, tăng rủi ro hoặc điều kiện pháp lý đặc thù?}
    F -->|Không đáng kể sau kiểm chứng| G[Cập nhật hồ sơ thay đổi và bằng chứng]
    F -->|Có| H[Đánh giá lại phạm vi, rủi ro, biện pháp]
    H --> I{Phạm vi còn liên tục với hoạt động cũ?}
    I -->|Có| J[Cập nhật phiên bản PIA/DPIA]
    I -->|Hoạt động mới hoặc độc lập| K[Thực hiện đánh giá riêng và liên kết hồ sơ]
    J --> L[Quyết định rủi ro và điều kiện phát hành]
    K --> L
    L --> M[Xác minh biện pháp và kiểm soát vận hành]
    M --> N[Phát hành có điều kiện phù hợp và theo dõi]
    D --> O[Lưu kết luận sàng lọc có thể kiểm toán]
    G --> O
~~~

### 5.1. Câu hỏi sàng lọc bắt buộc

Một biểu mẫu ngắn có thể hỏi:

1. Thay đổi có thêm **mục đích** hoặc tái sử dụng dữ liệu cũ theo cách mới không?
2. Có thêm **nhóm chủ thể, trường nhạy cảm, liên kết dữ liệu hoặc suy luận** mới không?
3. Có thay đổi **phạm vi, tần suất, thời hạn, mức độ theo dõi** hoặc mức độ tự động hóa quyết định không?
4. Có thay đổi **bên nhận, nơi xử lý, chuyển tiếp, nhà thầu phụ** hoặc cơ chế chia sẻ không?
5. Có tác động tới **minh bạch, lựa chọn, thực hiện quyền và xóa** không?
6. Có giảm tác dụng của **mã hóa, phân quyền, masking, audit, monitoring hoặc giới hạn xuất** không?
7. Rủi ro đối với cá nhân có tăng khi xét tính chất dữ liệu, quy mô và năng lực đối tượng tấn công không?
8. Có nghĩa vụ đánh giá/tham vấn đặc biệt nào theo luật, chính sách, hợp đồng hoặc cơ quan có thẩm quyền không?

Trả lời “không biết” phải tạo **việc cần xác minh**, không tự biến thành “không có rủi ro”. Kết luận không cần cập nhật sâu nên có người chịu trách nhiệm, căn cứ và liên kết tới ticket thay đổi.

### 5.2. Phân biệt thay đổi từng phần và thay đổi căn bản

**Cập nhật từng phần** phù hợp nếu hoạt động xử lý vẫn có cùng bản chất, chỉ một số trường/luồng/cơ chế thay đổi và hồ sơ cũ vẫn là cơ sở dễ hiểu. **Đánh giá lại toàn bộ** hoặc **đánh giá mới** có thể phù hợp nếu mục đích, đối tượng, công nghệ hoặc chuỗi xử lý đổi đáng kể đến mức giả định cũ không còn giá trị.

Việc lựa chọn cách tài liệu hóa cần giữ khả năng truy vết: những biện pháp/rủi ro đã được chấp thuận trước đây có còn đúng, thay đổi nào được đưa vào, ai phê duyệt và hệ thống vận hành ở phiên bản nào.

## 6. Phân tích tác động đối với quyền và lợi ích của cá nhân

DPIA/PIA không chỉ đo nguy cơ mất tính bí mật của cơ sở dữ liệu. Cần phân tích các hậu quả thực tế mà người có dữ liệu có thể phải chịu.

| Tác động | Tình huống ví dụ | Chỉ báo đánh giá |
|---|---|---|
| Mất quyền kiểm soát dữ liệu | Dữ liệu thu để học tập được dùng cho quảng cáo | Mục đích mới, lựa chọn thiếu hiệu lực, bên nhận ngoài dự kiến |
| Phân biệt đối xử hoặc đối xử bất lợi | Điểm dự đoán học lực ảnh hưởng quyết định với trẻ | Mô hình/biến đầu vào, khả năng giải thích, phản hồi và sửa sai |
| Mạo danh, gian lận tài chính | Định danh chính thức kết hợp thông tin thanh toán | Dữ liệu có thể dùng để gian lận, quyền truy cập rộng, quy mô |
| Giám sát xâm lấn | Theo dõi vị trí/thiết bị ngoài thời gian cần thiết | Tần suất, độ chi tiết, thời hạn, khả năng xác định cá nhân |
| Tiết lộ thông tin nhạy cảm | Bộ phận hỗ trợ thấy hồ sơ sức khỏe không cần thiết | Phân quyền trường, đường xuất, log và bên nhận |
| Mất khả năng thực hiện quyền | Dữ liệu sao chép sang đối tác nhưng không thể tìm để xóa | Dấu vết dữ liệu, cơ chế nhận yêu cầu và xác nhận xử lý |
| Không minh bạch hoặc khó phản đối | SDK được bật trước khi người dùng chọn | Tính rõ ràng của thông báo, kỹ thuật chặn tracking, thử nghiệm UX |
| Tổn hại kéo dài | Bản lưu/backup tồn lâu hơn mục đích | Kho bản sao, kết quả xóa, lịch lưu và khôi phục |

### 6.1. Bài tập xác định rủi ro

Viết rủi ro dưới dạng **nguyên nhân → sự kiện → hậu quả đối với cá nhân**:

> “Do dịch vụ analytics mới nhận sự kiện có mã học sinh và lịch sử bài làm, nhà cung cấp có thể liên kết hành vi học tập theo thời gian ngoài phạm vi đã thông báo, làm giảm quyền kiểm soát dữ liệu của trẻ và tạo rủi ro lập hồ sơ không mong muốn.”

Cách viết này có ích hơn câu “có rủi ro GDPR” hoặc “có rủi ro bảo mật cao”, vì nó chỉ ra nguyên nhân cần sửa, điểm kiểm thử và hậu quả cần giảm.

## 7. Chấm rủi ro trước và sau thay đổi

Có thể dùng ma trận **khả năng xảy ra (likelihood)** và **mức độ hậu quả (severity)**, nhưng thang điểm phải được tổ chức định nghĩa và áp dụng nhất quán. Không có công thức phổ quát bảo đảm một con số thể hiện đầy đủ tổn hại quyền riêng tư.

### 7.1. Thang điểm tham khảo

| Mức | Khả năng xảy ra (L) | Hậu quả đối với cá nhân (S) |
|---|---|---|
| 1 | Khó xảy ra trong điều kiện hiện tại | Tác động hạn chế, có thể khắc phục dễ |
| 2 | Có thể xảy ra trong một số tình huống | Tác động đáng kể nhưng phạm vi hạn chế |
| 3 | Có khả năng khi điều kiện bất lợi xuất hiện | Tác động nghiêm trọng hoặc nhiều người liên quan |
| 4 | Khả năng cao nếu không có kiểm soát bổ sung | Tác động rất nghiêm trọng hoặc khó khắc phục |

Ví dụ minh họa cách dùng **L × S** để so sánh **trước biện pháp** và **sau biện pháp** trong cùng một hệ thống đánh giá:

| Kịch bản | Trước thay đổi | Sau thay đổi, chưa có kiểm soát mới | Sau biện pháp đề xuất | Quyết định |
|---|---|---|---|---|
| Dữ liệu học sinh tới analytics ngoài mục đích | Không có luồng này | L3 × S3 = 9 | L1 × S3 = 3 | Chỉ triển khai sau khi kiểm soát mục đích, quyền và thử nghiệm hoạt động |
| Nhân viên support xem toàn bộ kết quả học | L1 × S3 = 3 | L3 × S3 = 9 | L1 × S3 = 3 | Phải áp phân quyền theo trường và quan hệ trước khi bật chức năng |
| Trẻ không thể xóa dữ liệu đã chia sẻ | L1 × S2 = 2 | L3 × S3 = 9 | L2 × S3 = 6 | Còn rủi ro cần chủ sở hữu và quy trình đối tác; đánh giá điều kiện chấp thuận |

**Các số chỉ là ví dụ học tập, không phải tiêu chuẩn bắt buộc hoặc kết quả đánh giá thực tế.** Tích số cao/thấp không tự quyết định nghĩa vụ pháp lý hoặc cho phép phát hành. Với dữ liệu trẻ em, sức khỏe, định danh hoặc tác động không thể đảo ngược, tổ chức có thể đặt ngưỡng escalations khác.

### 7.2. Rủi ro vốn có và rủi ro còn lại

- **Rủi ro vốn có (inherent risk):** xem xét kịch bản trước khi tính hiệu lực của biện pháp bổ sung hoặc theo phương pháp tổ chức đang áp dụng.
- **Biện pháp đề xuất:** hành động cụ thể, kiểm tra được, có chủ sở hữu và hạn hoàn thành.
- **Rủi ro còn lại (residual risk):** hậu quả/khả năng sau khi biện pháp đã **thực sự triển khai và được xác minh**, không phải sau khi một ticket được tạo.
- **Quyết định xử lý:** giảm thiểu tiếp, thay đổi thiết kế, loại bỏ hoạt động, chuyển phần xử lý sang cơ chế an toàn hơn hoặc chấp thuận trong phạm vi cho phép.

Một rủi ro không thể được coi là “đã giảm” chỉ vì tài liệu ghi “sẽ mã hóa” trong khi tính năng đang phát hành vẫn gửi bản rõ tới nhà cung cấp. Nếu rủi ro còn lại thuộc mức luật yêu cầu thủ tục/phê duyệt/tham vấn đặc biệt, phải thực hiện đúng thủ tục trước bước liên quan; không dùng quyết định chủ quan của quản lý để thay thế.

## 8. Cập nhật bản đồ luồng dữ liệu trước và sau

Thay đổi một API có thể tác động nhiều hệ thống phía sau. Cần vẽ lại **data flow**, không chỉ đọc mô tả của nhóm phát triển.

### 8.1. Trước thay đổi

~~~mermaid
flowchart LR
    A[Học sinh / người giám hộ] --> B[Ứng dụng học tập]
    B --> C[API và kiểm tra quyền]
    C --> D[(Hồ sơ và kết quả học)]
    D --> E[Tổng hợp số liệu nội bộ]
    E --> F[Báo cáo thống kê]
~~~

### 8.2. Sau thay đổi

~~~mermaid
flowchart LR
    A[Học sinh / người giám hộ] --> B[Ứng dụng học tập]
    B --> C[API và kiểm tra quyền]
    C --> D[(Hồ sơ và kết quả học)]
    C --> G[SDK analytics]
    G --> H[Nhà cung cấp bên ngoài]
    D --> I[Event broker]
    I --> J[Pipeline phân tích hành vi]
    J --> H
    H --> K[(Kho dữ liệu / lưu giữ theo hợp đồng)]
    L[Trung tâm quyền riêng tư] --> M[Kiểm soát lựa chọn và mục đích]
    M --> G
    M --> J
~~~

Sơ đồ **sau** cho thấy ít nhất hai đường dữ liệu mới: **SDK phía client** và **event pipeline phía server**. Nếu chỉ cập nhật cookie banner mà không chặn luồng server-side, biện pháp chưa giải quyết đầy đủ rủi ro theo dõi.

### 8.3. Cần đối chiếu những gì?

1. **Nguồn phát sinh:** dữ liệu gốc, dữ liệu dẫn xuất, thuộc tính đo lường hay định danh mới.
2. **Điểm quyết định:** ai/điều kiện nào cho phép thu thập, giải mã, truyền, xuất hoặc xóa.
3. **Lưu trữ:** database, object storage, queue, cache, backup, file export và log.
4. **Bên nhận:** consumer nội bộ, nhà cung cấp, bên xử lý phụ, khu vực xử lý.
5. **Quyền chủ thể:** vị trí lưu lựa chọn, cách sửa/xóa/từ chối và việc đồng bộ tới nơi nhận.
6. **Xác minh:** log metadata, hợp đồng API, kiểm thử mạng và chứng cứ xử lý của bên nhận.

Một thay đổi nhỏ trong service nguồn có thể làm thay đổi phạm vi của những DPIA/PIA phụ thuộc. Vì vậy, cần liên kết hồ sơ đánh giá theo **dataset, service và mục đích**, để khi một thành phần đổi, nhóm sở hữu các luồng phụ thuộc được thông báo.

## 9. Khi thay đổi mục đích, cơ sở xử lý và thông báo minh bạch

Thay đổi mục đích là tác nhân quan trọng vì dữ liệu từng thu hợp lệ cho chức năng A **không mặc nhiên được phép** dùng cho chức năng B. Đánh giá mới cần làm rõ:

| Câu hỏi | Ví dụ với nền tảng học tập |
|---|---|
| Mục đích gốc là gì? | Lưu kết quả học để học sinh và giáo viên theo dõi tiến độ |
| Mục đích mới là gì? | Dự đoán khả năng bỏ học, cá nhân hóa quảng cáo khóa học |
| Dữ liệu có thực sự cần không? | Có thể dùng thống kê theo nhóm thay vì lịch sử từng học sinh không? |
| Căn cứ xử lý nào được áp dụng? | Phải phân tích theo mục đích và luật, không suy từ việc đã có tài khoản |
| Người dùng đã được thông báo chưa? | Thông báo có đề cập việc lập hồ sơ, bên nhận và cách sử dụng không? |
| Có quyền phản đối/rút đồng ý hoặc hạn chế xử lý tương ứng không? | Các nút trong cài đặt có chặn cả SDK và server-side event không? |
| Hậu quả nếu người dùng từ chối là gì? | Chức năng học tập cơ bản có bị cản trở không cần thiết không? |

**Quy trình cập nhật** phải kết nối bộ phận pháp chế/privacy với thiết kế API, giao diện, chính sách dữ liệu và thử nghiệm. Nếu căn cứ xử lý hoặc tính tương thích mục đích chưa được làm rõ, không nên mặc định phát hành toàn bộ luồng mới để “đánh giá sau”.

### 9.1. Thay đổi dữ liệu trong các nhóm dễ bị tổn thương

Khi mở một tính năng cho trẻ em hoặc thêm dữ liệu sức khỏe, tài chính, định danh chính thức, thay đổi cần xem xét:

- Cách giải thích minh bạch phù hợp đối tượng; người có quyền đại diện theo luật áp dụng.
- Rủi ro lập hồ sơ, phân biệt đối xử, suy luận hoặc lộ thông tin lâu dài.
- Nhu cầu giảm chính xác dữ liệu như ngày sinh, vị trí, giấy tờ hoặc thông tin thanh toán.
- Quyền của người giám hộ và của trẻ khi quan hệ/quyền thay đổi theo thời gian.
- Cách thiết kế xác minh tuổi/tư cách đại diện mà không lưu bằng chứng nhạy cảm quá mức.

Không giả định một tuổi hay một chế độ đồng ý của phụ huynh giống nhau ở mọi quốc gia và mọi loại xử lý.

## 10. Khi thay công nghệ, nhà cung cấp hoặc nơi xử lý dữ liệu

### 10.1. Tích hợp SDK, AI và phân tích mới

Đối với một SDK đo lường hoặc mô hình AI mới, cần hỏi:

- SDK có tự thu thập dữ liệu **ngay khi khởi tạo**, kể cả trước khi người dùng chọn không?
- Có sinh định danh thiết bị, fingerprint hoặc kết hợp dữ liệu từ nhiều nguồn không?
- Dữ liệu gửi đi là raw payload, đặc trưng dẫn xuất hay thống kê?
- Nhà cung cấp dùng dữ liệu để vận hành dịch vụ, cải thiện sản phẩm, huấn luyện mô hình hoặc mục đích khác?
- Có khả năng con người xem dữ liệu đầu vào hoặc đầu ra không; có thể yêu cầu xóa không?
- Mô hình có suy luận thông tin nhạy cảm hoặc đưa ra quyết định ảnh hưởng đáng kể tới cá nhân không?
- Có thể tắt/giảm dữ liệu, dùng dữ liệu tổng hợp, chạy tại chỗ hoặc chọn nhà cung cấp phù hợp hơn không?

Nếu thay mô hình nhưng **giữ nguyên tên endpoint**, hành vi xử lý vẫn có thể đổi lớn: đầu vào mới, output có khả năng phân loại cá nhân, thời hạn giữ prompt hoặc log có thể khác. Cập nhật đánh giá dựa trên **thực tế xử lý**, không dựa trên sự thay đổi của URL.

### 10.2. Nhà cung cấp và chuyển dữ liệu

Thêm hoặc thay nhà xử lý có thể tạo ra thay đổi về:

1. Dữ liệu và quyền truy cập của bên nhận.
2. Mục đích được phép, vai trò các bên và xử lý phụ.
3. Nơi lưu trữ và những luồng chuyển qua ranh giới pháp lý.
4. Khả năng kiểm toán, xóa, trả dữ liệu, phản ứng sự cố và hỗ trợ quyền chủ thể.
5. Thời hạn lưu cùng các bản sao/backup.
6. Chính sách bảo mật, quản lý khóa, phân quyền và kiểm soát truy cập hỗ trợ.

Đừng mặc định **“nhà cung cấp có chứng chỉ bảo mật”** là đủ để chứng minh toàn bộ hoạt động xử lý có căn cứ và tác động quyền riêng tư được giảm. Chứng nhận có phạm vi riêng; DPIA/PIA còn phải xem mục đích, dữ liệu, bên nhận, quyền của cá nhân và rủi ro còn lại.

## 11. Khi thay đổi quyền truy cập, lưu giữ, chia sẻ và quyền của chủ thể

### 11.1. API, microservices và export

Thay đổi phân quyền nên được rà soát nếu:

- Một vai trò mới có thể xem dữ liệu cá nhân hay tải file hàng loạt.
- API chuyển từ trả dữ liệu đã che sang trả bản rõ.
- Event broker có thêm consumer nhận toàn bộ object thay vì vài trường.
- Cache hoặc index được cấu hình khác, có nguy cơ liên kết người hoặc tenant.
- Một quyền đã thu hồi không còn chặn tác vụ chạy nền.

Kiểm thử cần có **người được phép và không được phép**, dữ liệu khác tenant, field-level authorization, truy cập chéo chủ thể và khả năng export. Một role được quyền **xem** không nhất thiết có quyền **xuất/chia sẻ** dữ liệu.

### 11.2. Retention và deletion

Nếu giữ log lâu hơn hoặc sao chép dữ liệu sang data lake, cập nhật đánh giá phải xét:

- Vì sao thời hạn mới cần thiết và có căn cứ phù hợp?
- Bản rõ, định danh, dữ liệu dẫn xuất và cache được giữ ở những nơi nào?
- Bản sao lưu có được khôi phục theo cách làm dữ liệu đã xóa xuất hiện lại không?
- Job xóa có bao phủ nguồn, bản xuất, phân tích và đối tác trong phạm vi yêu cầu không?
- Audit nào đủ để chứng minh xử lý mà không giữ bản sao dữ liệu cá nhân thô?

Việc **mã hóa** dữ liệu ở trạng thái nghỉ không tự chứng minh thời hạn giữ dài hơn là cần thiết; dữ liệu vẫn có thể là dữ liệu cá nhân khi còn khả năng giải mã hoặc liên kết.

### 11.3. Quyền của chủ thể dữ liệu

Khi thêm một nơi lưu hoặc một bên xử lý, quy trình thực hiện quyền có thể thay đổi. Ví dụ, trước đây yêu cầu xóa chỉ cần xóa khỏi DB chính; sau khi có nhà cung cấp analytics, tổ chức cần xác định cách tìm bản ghi, gửi yêu cầu tới bên nhận, nhận xác nhận, xử lý ngoại lệ, và thông báo tiến độ chính xác.

**Quyền truy cập, chỉnh sửa, phản đối, rút đồng ý và yêu cầu xóa** có phạm vi và điều kiện theo pháp luật áp dụng. PIA/DPIA cập nhật phải chỉ rõ hệ thống nào đáp ứng quyền đó, thời hạn xử lý và giới hạn kỹ thuật/pháp lý được xử lý ra sao; không đánh đồng việc bật nút “Delete” với xóa hoàn tất ở mọi bản sao.

## 12. Vai trò, trách nhiệm và cơ chế ra quyết định

Việc cập nhật đánh giá không nên là trách nhiệm đơn độc của người viết tài liệu. Các bộ phận cần cung cấp chứng cứ và chấp thuận ở đúng vai trò.

| Vai trò | Đóng góp trong cập nhật | Trách nhiệm cần làm rõ |
|---|---|---|
| Chủ sản phẩm / chủ hoạt động xử lý | Mô tả tính năng, mục đích, người dùng, giá trị và thay đổi | Chịu trách nhiệm thiết kế và theo dõi rủi ro trong phạm vi hoạt động |
| Kỹ sư / kiến trúc sư | Sơ đồ dữ liệu, endpoint, schema, quyền, SDK, lưu trữ, retention | Cung cấp bằng chứng thực thi và phương án giảm rủi ro |
| Security | Threat modeling, mã hóa, IAM, audit, export, kiểm thử bảo mật | Đánh giá biện pháp kỹ thuật và rủi ro an ninh liên quan |
| Privacy / DPO hoặc chức năng tương ứng | Hướng dẫn phương pháp, phạm vi quyền riêng tư, đánh giá tính cần thiết | Thẩm định và tư vấn theo trách nhiệm pháp lý/tổ chức áp dụng |
| Legal / Compliance | Căn cứ xử lý, hợp đồng, khu vực xử lý và nghĩa vụ áp dụng | Xác nhận những điều kiện pháp lý cần đáp ứng |
| Procurement / Vendor management | Thỏa thuận nhà cung cấp, xử lý phụ, quy trình xóa/sự cố | Theo dõi trách nhiệm bên nhận dữ liệu |
| QA / vận hành | Test chính sách, retention, giám sát và hiệu lực biện pháp | Cung cấp kết quả kiểm thử và phát hiện vận hành |
| Người có thẩm quyền chấp thuận | Quyết định xử lý rủi ro còn lại và điều kiện phát hành | Không phê duyệt vượt trách nhiệm hoặc vượt nghĩa vụ pháp luật |

Người tư vấn quyền riêng tư không nhất thiết là người quyết định mọi rủi ro nghiệp vụ; mô hình quản trị phải nêu **ai sở hữu hoạt động, ai phải được tham vấn, ai được phê duyệt và ai kiểm chứng biện pháp**. Các phân vai này có thể khác nhau theo pháp luật và quy mô tổ chức.

### 12.1. Tham vấn người bị ảnh hưởng và các bên liên quan

Tùy tính chất dự án và luật áp dụng, có thể cần thu thập ý kiến từ nhóm người dùng đại diện, phụ huynh/người giám hộ, nhân viên, đối tác hoặc chức năng đại diện quyền lợi của cá nhân. Việc tham vấn phải an toàn, không yêu cầu người tham gia cung cấp dữ liệu nhạy cảm thừa để đưa ra phản hồi.

Nếu đánh giá xác định rủi ro cao còn lại mà pháp luật yêu cầu tham vấn cơ quan có thẩm quyền hoặc thủ tục đặc biệt trước xử lý, nhóm phải chuyển qua quy trình đó. Không coi nội dung này là tùy chọn chỉ vì mốc phát hành gần tới.

## 13. Liên kết cập nhật DPIA/PIA với SDLC và kiểm soát phát hành

Cập nhật hiệu quả nhất khi xuất hiện **trước khi quyết định kiến trúc đã đóng** và tiếp tục được xác minh đến khi vận hành.

| Điểm trong vòng đời | Tín hiệu kích hoạt | Đầu ra cụ thể |
|---|---|---|
| Tạo yêu cầu sản phẩm | Mục đích mới, nhóm người dùng mới, trường mới | Screening và liên kết hồ sơ đánh giá |
| Thiết kế kiến trúc | Data flow, vendor, AI, quyền và retention thay đổi | Bản đồ trước/sau và phân tích rủi ro |
| Review thiết kế / hợp đồng | API, event, điều khoản chia sẻ | Quyết định kiểm soát, owner và điều kiện |
| Pull request / CI | Schema, permission, logging, SDK, endpoint thay đổi | Test data minimization, role và consent, kết quả scan |
| Trước rollout | Biện pháp đã triển khai, hợp đồng và thông báo sẵn sàng | Kết quả xác minh, rủi ro còn lại và quyết định phát hành |
| Canary / từng phần | Hành vi thực tế khác giả định | Giám sát tín hiệu, ngưỡng dừng và rollback |
| Sau phát hành | Sự cố, thay đổi vendor, sai lệch hành vi hoặc retention | Rà soát định kỳ và trigger đánh giá lại |
| Ngừng tính năng | Xóa dữ liệu, ngừng đối tác, tắt pipeline | Bằng chứng xử lý bản sao và đóng vòng đời |

**Cổng kiểm soát phát hành (privacy gate)** cần dựa trên điều kiện rõ ràng, ví dụ: dữ liệu đi ra khỏi phạm vi đã duyệt thì phải cập nhật assessment, có owner và kết quả kiểm tra trước phát hành. Cổng này không nhất thiết là một công cụ mới; nó có thể là bước kiểm tra tích hợp vào ticket, thiết kế và CI hiện có.

### 13.1. Quy tắc kỹ thuật để tránh bỏ sót

Một số tín hiệu có thể tự động gợi mở screening:

- Pull request thêm trường có nhãn dữ liệu cá nhân vào API hoặc event schema.
- Thêm endpoint export, webhook, consumer hoặc destination mới.
- Thay đổi biến cấu hình retention, log payload, analytics, SDK, tenant policy.
- Thêm dependency liên quan đo lường, định danh, AI hoặc chia sẻ dữ liệu.
- Thay đổi ACL, IAM, quyền KMS, truy cập dữ liệu bởi dịch vụ hoặc vendor.

Những tín hiệu này chỉ giúp **phát hiện thay đổi cần xem xét**. Không nên để bộ công cụ suy ra mức độ tác động pháp lý mà không có dữ liệu về mục đích, chủ thể và bối cảnh.

## 14. Kiểm thử biện pháp sau khi đánh giá được cập nhật

Biện pháp trong PIA/DPIA phải có **acceptance criteria** và bằng chứng để kiểm tra được:

| Rủi ro | Biện pháp ghi trong đánh giá | Kiểm thử chứng minh |
|---|---|---|
| SDK chạy trước khi người dùng lựa chọn | Chỉ nạp tracking sau khi có điều kiện xử lý hợp lệ | Browser Network không phát event tùy chọn khi state chưa cho phép |
| API trả nhiều trường dữ liệu trẻ | Allowlist response theo vai trò | Test contract xác minh trường cấm không xuất hiện, kể cả nested |
| Consumer mới nhận hồ sơ đầy đủ | Giảm schema event và phân quyền consumer | Test payload và quyền subscribe của consumer |
| Nhà cung cấp giữ sự kiện quá lâu | Hợp đồng/thiết lập retention và lịch kiểm tra | Bằng chứng cấu hình, khả năng xóa và xác nhận của bên nhận |
| Xóa DB nhưng còn bản sao | Data deletion workflow toàn đường | Test nguồn, cache, queue, BI và trạng thái đối tác theo phạm vi |
| Log chứa số định danh | Redaction tại nguồn | Test lỗi/trace bằng canary giả, không thấy dữ liệu trong log |
| Quyền quản trị quá rộng | ABAC/ReBAC và quyền tối thiểu | Test actor khác vai trò, khác tenant, quyền vừa bị thu hồi |
| Mô hình suy luận ngoài mục đích | Giảm đầu vào, giới hạn output, kiểm tra mục đích | Test policy và phân tích trường/sự kiện tới nhà cung cấp |

### 14.1. Phân biệt “đã triển khai” và “đã chứng minh hiệu lực”

Một ticket **Done** cho chức năng mã hóa không chứng minh dữ liệu nhạy cảm không bị gửi bản rõ qua webhook. Một checkbox “đã có consent” không chứng minh lựa chọn phản đối được áp dụng ở hàng đợi bất đồng bộ. Vì vậy, lưu bằng chứng ở điểm **dữ liệu thực sự đi qua**:

- Response API, file export, message queue, dữ liệu lưu và các kênh bên thứ ba.
- Phân quyền khi đọc, ghi, chia sẻ, giải mã và thực hiện yêu cầu xóa.
- Log và trace không lưu dữ liệu không cần thiết.
- Cấu hình thời hạn, cơ chế xóa, khả năng khôi phục và kiểm soát bản sao.
- Kết quả test về hành vi khi lựa chọn thay đổi trong lúc tác vụ đang chạy.

Nên dùng **dữ liệu tổng hợp** hoặc giả lập trong môi trường kiểm thử. Không sao chép hồ sơ thật vào ticket đánh giá hoặc môi trường CI để “chứng minh” quyền riêng tư.

## 15. Quản lý phiên bản tài liệu, rủi ro và quyết định

### 15.1. Một hồ sơ cập nhật tối thiểu

Hồ sơ phải trả lời được: **thay đổi nào**, **so với phiên bản nào**, **người nào đánh giá**, **rủi ro nào đổi**, **biện pháp nào đã triển khai**, **ai phê duyệt**, **khi nào cần rà soát tiếp**.

Ví dụ biểu diễn bằng YAML giả định:

~~~yaml
assessment_id: DPIA-DEMO-EDU-014
assessment_version: "2.1"
previous_version: "2.0"
processing_activity: learner_progress_analytics
module: SECURITY_DATA_PROTECTION_PRIVACY
change:
  change_ref: CHG-DEMO-2026-081
  summary: "Thêm analytics cho tiến độ học tập"
  owner_ref: product_owner_demo
  proposed_release: "2027-01-15"
screening:
  result: full_risk_review
  reasons:
    - child_subjects
    - new_external_recipient
    - new_behavioral_events
baseline:
  data_flow_ref: DFD-EDU-014-v2
  privacy_notice_ref: NOTICE-EDU-v3
  data_inventory_ref: INV-EDU-014
risks:
  - id: R-PRIV-021
    scenario: "Sự kiện hành vi học tập bị gửi ngoài mục đích"
    likelihood_before: 3
    severity_before: 3
    control_refs: [CTRL-021, CTRL-022]
    residual_risk_rating: pending_validation
    owner_ref: engineering_owner_demo
actions:
  - ref: ACT-037
    description: "Chặn SDK và event máy chủ theo mục đích"
    due: "2027-01-10"
    validation_ref: TEST-PRIV-037
    status: in_progress
decision:
  state: pending_controls
  approver_ref: privacy_governance_demo
  approved_at: null
next_review_trigger:
  - provider_subprocessor_change
  - new_data_category
  - expansion_to_new_country
  - incident_affecting_assumptions
~~~

Ví dụ trên thể hiện **trạng thái đang chờ**, không phải một DPIA đã hoàn thành hoặc một quyết định được phê duyệt. Mã tham chiếu chỉ dùng minh họa; khi triển khai cần liên kết đến chứng cứ được phân quyền. Đánh giá thực tế cũng có thể cần phần tính cần thiết, tương xứng, tham vấn và yêu cầu pháp lý chi tiết hơn.

### 15.2. Bảng lịch sử thay đổi

| Phiên bản | Nguyên nhân | Phần thay đổi | Quyết định |
|---|---|---|---|
| 1.0 | Ra mắt hoạt động ban đầu | Mục đích, dữ liệu, luồng, biện pháp cơ sở | Được phê duyệt cho phạm vi ban đầu |
| 1.1 | Giảm thời gian giữ log | Retention và cơ chế xóa | Cập nhật và kiểm chứng |
| 2.0 | Thêm bên nhận analytics | Mục đích, nhà cung cấp, luồng dữ liệu, rủi ro | Đánh giá lại và phê duyệt có điều kiện |
| 2.1 | Nhà cung cấp thay cơ chế thu thập | Kịch bản rủi ro SDK/server-side, kiểm thử, quyền chủ thể | Chờ hoàn tất biện pháp |

Khi các phiên bản 1.x và 2.x dùng đánh giá khác nhau, phải có cơ chế đối chiếu **release nào tương ứng với assessment nào**. Không để tài liệu phiên bản 2.1 ở trạng thái chờ nhưng ứng dụng đã bật hoạt động mới mà không có quyết định xử lý theo quy trình.

## 16. Tình huống tổng hợp: Nền tảng học trực tuyến bổ sung AI và analytics

### 16.1. Hiện trạng trước thay đổi

Một nền tảng học tập lưu tài khoản, kết quả bài học và thông tin liên hệ người giám hộ. Giáo viên được xem kết quả của học sinh mình phụ trách; báo cáo của nhà trường chủ yếu là số liệu tổng hợp. DPIA trước đây đã đánh giá việc lưu dữ liệu học tập và việc thông báo tới phụ huynh/người học trong phạm vi được áp dụng.

### 16.2. Đề xuất mới

Nhóm sản phẩm muốn:

1. Thêm SDK theo dõi thời gian xem từng màn hình để phân tích điểm học sinh gặp khó khăn.
2. Gửi lịch sử bài làm tới nhà cung cấp AI để gợi ý bài học tiếp theo.
3. Dùng thông tin thiết bị và hành vi truy cập để ước lượng nguy cơ bỏ học.
4. Lưu sự kiện chi tiết lâu hơn để xây các báo cáo theo học kỳ.
5. Cho đội hỗ trợ mới xem đề xuất nhằm tư vấn cho người giám hộ.

### 16.3. Kết quả sàng lọc

Đây là thay đổi có tác động thực chất tới **công nghệ, mục đích, nhóm dữ liệu, độ chi tiết, bên nhận, lưu giữ và quyền truy cập**. Vì dữ liệu liên quan học sinh và khả năng lập hồ sơ, nhóm cần rà soát sâu và làm rõ nghĩa vụ DPIA/PIA theo khuôn khổ áp dụng. Không nên kết luận “không có thay đổi vì DB vẫn là DB cũ”.

### 16.4. Các câu hỏi và biện pháp dự kiến

| Chủ đề | Câu hỏi cụ thể | Phương án giảm rủi ro cần kiểm chứng |
|---|---|---|
| Mục đích | Có cần nhận dạng từng học sinh để đo khó khăn học tập? | Ưu tiên tổng hợp; tách thống kê khỏi hồ sơ cá nhân |
| Trẻ em | Việc suy luận nguy cơ bỏ học có thể gây bất lợi không? | Giới hạn cách dùng, giải thích được, kiểm tra sai lệch và quy trình con người xem xét |
| SDK | SDK có tải trước khi lựa chọn hợp lệ không? | Chặn trước khởi tạo và kiểm tra request mạng |
| AI provider | Dữ liệu dùng để huấn luyện/cải thiện dịch vụ không? | Xem hợp đồng/cấu hình, giảm đầu vào và giới hạn mục đích |
| Data flow | Có kênh client và server-side song song không? | Map cả hai; chặn event theo chính sách tại từng điểm gửi |
| Retention | Có cần giữ event chi tiết đến hết học kỳ không? | Rút ngắn dữ liệu thô, chuyển sang số liệu tổng hợp sớm |
| Quyền truy cập | Nhân viên hỗ trợ có cần xem dự đoán cá nhân không? | Vai trò/quan hệ truy cập và đánh giá hậu quả với trẻ |
| Quyền chủ thể | Khi yêu cầu sửa/xóa, dữ liệu AI và analytics xử lý ra sao? | Quy trình truy vết dữ liệu, liên hệ bên nhận, xác nhận và ngoại lệ phù hợp |
| Chia sẻ | Bên nhận và nơi xử lý ở đâu? | Đánh giá thỏa thuận, bảo mật, chuyển dữ liệu và xử lý phụ |

### 16.5. Điều kiện trước khi bật tính năng

Một quyết định có thể yêu cầu: hoàn thành bản đồ luồng dữ liệu, đánh giá mục đích/căn cứ, cập nhật thông báo, giảm trường gửi AI, ký hoặc rà soát thỏa thuận bên nhận, kiểm soát lựa chọn theo mục đích, giới hạn retention, kiểm thử API và SDK, cùng phê duyệt rủi ro còn lại ở đúng cấp. Nếu biện pháp trọng yếu chưa đạt hoặc rủi ro thuộc nhóm cần thủ tục bổ sung, chức năng phải được giữ theo trạng thái quy trình thích hợp thay vì bật mặc định.

### 16.6. Sau phát hành

Nhóm theo dõi mức sử dụng, tỷ lệ sự kiện bị chặn đúng, phát hiện log chứa dữ liệu thừa, hiệu lực xóa và phản hồi người dùng. Nếu mô hình bắt đầu dùng thêm thuộc tính nhạy cảm hoặc nhà cung cấp bổ sung xử lý phụ, các thay đổi đó phải kích hoạt sàng lọc lại. Việc đạt kiểm thử ở lần phát hành đầu không bảo đảm các phiên bản sau sẽ có rủi ro như cũ.

## 17. Thay đổi khẩn cấp, rollback và việc phát hiện đánh giá lỗi thời

### 17.1. Bản vá khẩn cấp

Khi cần vá lỗ hổng làm lộ dữ liệu ngay lập tức, tổ chức có thể phải xử lý khẩn theo runbook, không chờ một quy trình tài liệu kéo dài. Tuy nhiên:

- Ghi mục đích, thay đổi và mức độ khẩn cấp.
- Xem xét nhanh liệu bản vá ảnh hưởng thu thập, chia sẻ, retention, IAM hoặc quyền của chủ thể không.
- Tăng cường kiểm soát tạm thời để tránh phát sinh lộ dữ liệu mới.
- Đặt người chịu trách nhiệm và mốc **đánh giá bổ sung ngay khi khả thi** theo chính sách và nghĩa vụ áp dụng.
- Không dùng lý do “khẩn cấp” để triển khai một mục đích xử lý dữ liệu hoàn toàn mới khi chưa đáp ứng điều kiện bắt buộc.

### 17.2. Rollback không luôn đưa dữ liệu về hiện trạng cũ

Nếu một bản phát hành mới đã gửi dữ liệu cho đối tác trong hai giờ rồi bị rollback, quay lại code cũ **không xóa các bản sao đã chuyển đi**. Cập nhật DPIA/PIA và kế hoạch xử lý phải xem:

- Sự kiện nào đã phát sinh và đến nơi nào.
- Dữ liệu nào còn ở queue, log, cache, storage hoặc bên nhận.
- Quyền/lựa chọn nào đã bị áp dụng sai trong khoảng rollout.
- Có cần sửa thông báo, hỗ trợ yêu cầu quyền hoặc xử lý sự cố không.
- Những biện pháp nào ngăn tái diễn khi triển khai lại.

### 17.3. Khi DPIA/PIA không còn khớp hệ thống thực tế

Một cuộc kiểm toán hoặc điều tra có thể phát hiện **drift**: tài liệu ghi retention 30 ngày nhưng kho log đang giữ lâu hơn; DPIA ghi chỉ số tổng hợp nhưng analytics nhận ID cá nhân; tài liệu ghi data center A nhưng dữ liệu cũng được sao lưu tại B. Khi đó phải:

1. Ghi nhận sai lệch có bằng chứng.
2. Xác định thời gian, dữ liệu và đối tượng bị ảnh hưởng.
3. Xem xét cần hạn chế/tạm ngừng luồng xử lý hay không.
4. Đánh giá lại rủi ro theo hiện trạng và xử lý các yêu cầu liên quan.
5. Cập nhật tài liệu, kiểm soát và kế hoạch kiểm thử để tránh sai lệch lặp lại.

Không nên chỉ sửa mô tả tài liệu để khớp hiện trạng nếu hiện trạng đang không phù hợp với mục đích hoặc quyền của chủ thể.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| DPIA chỉ làm khi ra mắt | Rủi ro thay đổi theo mục đích, đối tác và công nghệ | Tạo trigger sàng lọc trong SDLC và vận hành |
| Chỉ mở lại PDF rồi thay ngày | Không chứng minh hoạt động xử lý đã được xem lại | Có diff trước/sau, risk register và kết quả kiểm chứng |
| Coi thay đổi nhỏ là không tác động | Một field log hoặc SDK mới có thể lộ dữ liệu đáng kể | Sàng lọc theo dữ liệu, quyền, luồng và hậu quả |
| Chỉ đánh giá DB chính | API, queue, cache, log, backup và vendor có bản sao | Cập nhật data-flow map toàn đường |
| Dùng điểm rủi ro như quyết định pháp lý | Ma trận điểm chỉ hỗ trợ so sánh | Kiểm tra nghĩa vụ và thủ tục độc lập |
| Xác nhận biện pháp đã có vì ticket Done | Biện pháp có thể không hiệu lực hoặc chỉ bảo vệ một kênh | Lưu test thực tế và bằng chứng vận hành |
| Cho rằng mã hóa giải quyết mọi vấn đề | Mã hóa không tự tạo căn cứ, giảm dữ liệu hay ngăn lạm dụng quyền | Kết hợp mục đích, giảm thu, IAM, retention, quyền chủ thể |
| Không cập nhật bên nhận khi thêm vendor | Dữ liệu có thể đi tới các hệ thống ngoài phạm vi | Review hợp đồng, vị trí, mục đích và cách xóa |
| Giữ đánh giá rủi ro cao nhưng không giao owner | Không ai thực hiện biện pháp hoặc quyết định | Mỗi rủi ro có owner, hạn và điều kiện chấp thuận |
| Không ghi kết luận sàng lọc “không cần DPIA” | Khó giải thích vì sao thay đổi được bỏ qua | Lưu lý do, phạm vi, người xem xét và bằng chứng |
| Rollback xong coi sự việc kết thúc | Bản sao bên nhận và log có thể đã tồn tại | Điều tra tác động giai đoạn phát hành và xử lý bản sao |
| Đánh giá hết hạn mà không phát hiện | Tài liệu trở thành mô tả lịch sử | Rà soát định kỳ và trigger theo thay đổi, sự cố, kiểm toán |

## 19. Theo dõi chất lượng chương trình DPIA/PIA

Thước đo có ích là **mức độ đánh giá phản ánh hệ thống đang hoạt động**, không chỉ số lượng biểu mẫu đã ký.

| Chỉ số | Cách đo gợi ý | Điều cần tránh |
|---|---|---|
| Độ bao phủ thay đổi | Tỷ lệ thay đổi có ảnh hưởng dữ liệu cá nhân đã được sàng lọc | Không tính mọi thay đổi giao diện vô hại là rủi ro cao |
| Thời gian từ change đến screening | Khoảng thời gian phát hiện và ghi nhận tác động | Không khuyến khích “duyệt nhanh” bằng cách bỏ qua câu hỏi |
| Rủi ro có chủ sở hữu | Số rủi ro có owner, hạn, biện pháp và trạng thái | Chỉ gán tên mà thiếu quyền giải quyết |
| Biện pháp được kiểm chứng | Tỷ lệ điều kiện phát hành có test/bằng chứng hợp lệ | Không dùng trạng thái ticket làm bằng chứng duy nhất |
| Sai lệch assessment và hệ thống | Số phát hiện về data flow, retention, quyền, vendor không khớp | Số sai lệch thấp có thể do kiểm tra yếu |
| Tính kịp thời của rà soát | Tỷ lệ hồ sơ được xem lại theo trigger/mốc yêu cầu | Không tự đặt thời hạn duy nhất cho mọi loại xử lý |
| Hiệu lực quyền chủ thể | Tỷ lệ yêu cầu được xử lý đúng các bản sao/bên nhận theo phạm vi | Không coi xóa ở DB nguồn là xóa toàn bộ |
| Tỷ lệ rủi ro giảm sau vận hành | So sánh rủi ro được xác minh qua test và sự cố | Không coi con số ma trận là sự thật tuyệt đối |

Việc đánh giá chương trình cần kết hợp **kiểm tra mẫu bản triển khai**, phỏng vấn owner, đối soát data map và log thực tế, cùng phản hồi từ người dùng hoặc bộ phận xử lý quyền của chủ thể.

## 20. Checklist cập nhật đánh giá khi hệ thống thay đổi

- [ ] Thay đổi đã được liên kết tới **assessment ID, baseline, owner và phiên bản hệ thống**.
- [ ] Đã thực hiện sàng lọc ảnh hưởng dữ liệu cá nhân; các câu trả lời “chưa rõ” có việc cần xác minh.
- [ ] Đã kiểm tra mục đích, căn cứ, nhóm chủ thể, loại dữ liệu, suy luận và quy mô mới.
- [ ] Đã cập nhật bản đồ **nguồn → API/service → storage/queue/log → bên nhận → xóa**.
- [ ] Đã rà soát dữ liệu trẻ em, dữ liệu nhạy cảm và các nhóm có thể chịu hậu quả đáng kể khi liên quan.
- [ ] Đã kiểm tra nhà cung cấp, nơi xử lý, nhà xử lý phụ, thỏa thuận và các luồng chuyển dữ liệu.
- [ ] Đã xác minh cơ chế thông báo minh bạch, lựa chọn, phản đối, rút đồng ý và quyền của chủ thể phù hợp.
- [ ] Đã xác định thay đổi về retention, backup, cache, export, log và khả năng xóa.
- [ ] Mỗi kịch bản rủi ro ghi nguyên nhân, sự kiện, hậu quả, đánh giá ban đầu và rủi ro còn lại.
- [ ] Mỗi biện pháp có owner, hạn, bằng chứng kiểm thử và trạng thái thực tế.
- [ ] Đã xác định có cần cập nhật một phần, đánh giá lại đầy đủ, đánh giá mới hoặc thủ tục/tham vấn bổ sung.
- [ ] Người có thẩm quyền đã xử lý rủi ro còn lại và điều kiện phát hành trong phạm vi luật áp dụng.
- [ ] Kết quả kiểm thử frontend/backend, API, queue, bên nhận và lưu giữ đã được liên kết với đánh giá.
- [ ] Có kế hoạch theo dõi sau phát hành, rollback và điều kiện kích hoạt rà soát tiếp theo.
- [ ] Hồ sơ sàng lọc, lịch sử phiên bản, quyết định, bằng chứng và quyền truy cập tài liệu được quản lý có thời hạn.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Một nhóm đổi nhà cung cấp analytics nhưng giữ nguyên các màn hình sản phẩm. Có phải cập nhật DPIA/PIA không?

**Gợi ý:** Cần sàng lọc vì bên nhận, nơi xử lý, loại sự kiện, retention, xử lý phụ và các luồng dữ liệu có thể thay đổi. Mức cập nhật phụ thuộc kết quả phân tích và nghĩa vụ áp dụng, không chỉ giao diện.

**Câu 2.** Nếu bản đánh giá cũ ghi “dữ liệu được mã hóa”, sau khi tăng retention gấp nhiều lần có thể kết luận rủi ro không thay đổi không?

**Gợi ý:** Không. Mã hóa không loại bỏ yêu cầu giới hạn mục đích và lưu giữ, cũng không triệt tiêu rủi ro từ người có quyền giải mã hoặc bản sao dữ liệu.

**Câu 3.** Vì sao không nên chấm rủi ro còn lại ở mức thấp ngay khi tạo ticket triển khai masking?

**Gợi ý:** Masking có thể chưa được triển khai, chỉ che giao diện nhưng API/log vẫn trả bản rõ, hoặc không bao phủ luồng mới. Rủi ro còn lại phải dựa trên hiệu lực thực tế được kiểm chứng.

**Câu 4.** Một bản rollout đã gửi dữ liệu cho bên thứ ba rồi bị rollback sau một giờ. Có cần xem xét quyền riêng tư của dữ liệu đã gửi không?

**Gợi ý:** Có. Rollback code không thu hồi các bản sao đã chuyển đi. Phải xác định phạm vi, bên nhận, yêu cầu xử lý tiếp theo và rủi ro/sự cố nếu có.

**Câu 5.** Một thay đổi không làm tăng số trường dữ liệu nhưng tạo mô hình suy luận khả năng học sinh bỏ học. Đánh giá cũ còn đủ không?

**Gợi ý:** Chưa thể kết luận. Mô hình có thể tạo **dữ liệu dẫn xuất mới** và hậu quả mới cho trẻ. Cần xem tính cần thiết, cách dùng, khả năng sai lệch, minh bạch, quyền và các biện pháp giám sát.

**Câu 6.** Lựa chọn “không cần cập nhật DPIA” có cần được ghi lại không?

**Gợi ý:** Có. Nên ghi phạm vi thay đổi, lý do, đối chiếu baseline, người quyết định và bằng chứng sàng lọc. Điều này giúp kiểm toán và phát hiện khi giả định không còn đúng.

## 22. Ghi nhớ

**Cập nhật DPIA/PIA là một phần của quản trị thay đổi, không phải thao tác sửa ngày trên biểu mẫu.** Mỗi thay đổi có thể ảnh hưởng tới **mục đích, dữ liệu, người dùng, công nghệ, quyền truy cập, bên nhận, lưu giữ và khả năng thực hiện quyền của chủ thể**. Quy trình tốt bắt đầu từ baseline, sàng lọc rủi ro, so sánh trước/sau, cập nhật bản đồ dữ liệu, xác định rủi ro với cá nhân, lựa chọn biện pháp có thể kiểm chứng, ra quyết định đúng thẩm quyền và theo dõi sau phát hành. Đó là cách duy trì **Privacy by Design** cùng với tiến trình phát triển sản phẩm, để các cam kết bảo vệ quyền riêng tư tiếp tục phản ánh hành vi thực tế của hệ thống.
