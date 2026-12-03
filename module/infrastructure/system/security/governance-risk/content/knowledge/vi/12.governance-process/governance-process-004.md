# Quy trình control review

## Control review trong quản trị rủi ro an toàn thông tin

**Control review (rà soát kiểm soát)** là quy trình xem xét có hệ thống để xác định một kiểm soát có được thiết kế phù hợp, triển khai đúng phạm vi và vận hành hiệu quả theo mục tiêu quản trị rủi ro hay không. Kết quả rà soát giúp tổ chức biết kiểm soát nào đang hoạt động, kiểm soát nào có khoảng trống, rủi ro còn lại ở mức nào và cần hành động hoặc quyết định gì.

Trong module `SECURITY_GOVERNANCE_RISK`, control review kết nối các nội dung nhận diện tài sản, đánh giá rủi ro, lựa chọn biện pháp ứng phó, phân định trách nhiệm và tạo bằng chứng. Một kiểm soát chỉ có ý nghĩa khi nó xử lý một rủi ro hoặc đáp ứng một yêu cầu cụ thể; vì vậy, việc rà soát cần bắt đầu từ mục tiêu và rủi ro, sau đó mới xem xét quy trình, cấu hình, dữ liệu và hồ sơ thực hiện.

Ví dụ, tổ chức có thể quy định mọi tài khoản đặc quyền phải được phê duyệt và rà soát định kỳ. Control review cần xác định danh sách tài khoản có đầy đủ không, quyền được phê duyệt bởi đúng người không, việc rà soát có diễn ra đúng chu kỳ không, quyền không còn cần thiết có được thu hồi không và bằng chứng có thể xác minh kết quả không. Chỉ nhìn thấy một chính sách hoặc một báo cáo ghi “đã hoàn thành” chưa đủ để kết luận kiểm soát hiệu quả.

Control review có thể do control owner tự rà soát, do chức năng quản trị rủi ro/an toàn thông tin thực hiện theo vai trò giám sát, hoặc do assurance/kiểm toán đánh giá độc lập. Phạm vi, mức độ độc lập và cách sử dụng kết quả cần được nêu rõ. Một lần tự đánh giá của control owner không tự động tương đương với một cuộc kiểm toán độc lập.

## 1. Mục tiêu của control review

Một quy trình control review tốt giúp tổ chức trả lời các câu hỏi quản trị quan trọng:

- Kiểm soát có liên quan đến rủi ro hoặc yêu cầu cần xử lý không?
- Thiết kế kiểm soát có đủ khả năng ngăn ngừa, phát hiện hoặc khắc phục kịch bản rủi ro không?
- Phạm vi kiểm soát có bao phủ đúng hệ thống, dữ liệu, người dùng, môi trường và bên thứ ba không?
- Kiểm soát có được thực hiện đúng cách, đúng tần suất và đúng thời điểm không?
- Bằng chứng có đáng tin, đầy đủ, kịp thời và có thể truy xuất không?
- Sai lệch, ngoại lệ và phát hiện có được đánh giá tác động và xử lý không?
- Rủi ro còn lại có nằm trong khẩu vị và dung sai đã được phê duyệt không?
- Có cần điều chỉnh kiểm soát, bổ sung nguồn lực, thay đổi quy trình hoặc chuyển cấp quyết định không?

Kết quả review còn hỗ trợ ưu tiên đầu tư. Nếu một kiểm soát tốn nhiều công sức nhưng không xử lý được nguyên nhân rủi ro, tổ chức có thể cần thiết kế lại. Nếu kiểm soát phù hợp nhưng thường xuyên không được thực hiện do thiếu nhân lực hoặc dữ liệu đầu vào, cần xử lý nguyên nhân vận hành thay vì chỉ viết lại yêu cầu.

## 2. Phân biệt control review với các hoạt động liên quan

Control review có liên hệ với giám sát liên tục, tự đánh giá, kiểm thử và kiểm toán, nhưng các hoạt động này không hoàn toàn giống nhau.

| Hoạt động | Mục đích chính | Ví dụ | Đặc điểm |
|---|---|---|---|
| **Control review** | Đánh giá thiết kế, phạm vi và hiệu quả vận hành của kiểm soát | Rà soát quy trình thu hồi quyền truy cập | Có thể do owner, chức năng giám sát hoặc assurance thực hiện; cần nêu rõ mức độ độc lập |
| **Control self-assessment (CSA)** | Để người sở hữu hoặc vận hành tự đánh giá kiểm soát | Control owner trả lời bộ câu hỏi và cung cấp bằng chứng | Có hiểu biết trực tiếp nhưng có thể chịu thiên lệch tự đánh giá |
| **Continuous monitoring** | Theo dõi trạng thái hoặc chỉ số theo thời gian | Công cụ phát hiện máy chủ lệch baseline | Có thể cảnh báo nhanh, nhưng cần người đánh giá và xử lý tín hiệu |
| **Control testing** | Thực hiện phép kiểm tra cụ thể đối với một tiêu chí | Lấy mẫu hồ sơ phê duyệt và đối chiếu log | Là phương pháp hoặc hoạt động có thể nằm trong control review |
| **Internal audit** | Cung cấp đảm bảo độc lập về governance, rủi ro và kiểm soát | Kiểm toán độc lập quy trình quản lý truy cập | Theo điều lệ và kế hoạch kiểm toán; không nhận trách nhiệm quản lý kiểm soát |
| **Compliance assessment** | Đánh giá mức đáp ứng tiêu chuẩn, quy định hoặc nghĩa vụ | Đối chiếu baseline với yêu cầu nội bộ | Phạm vi thường tập trung vào tiêu chí tuân thủ được xác định |

Một dashboard giám sát liên tục có thể cung cấp dữ liệu cho control review, nhưng dashboard không tự thay thế việc xác minh tổng thể, kiểm tra ngoại lệ và đánh giá tác động. Tương tự, kết quả tự đánh giá là đầu vào hữu ích, song cần kiểm tra bằng chứng phù hợp với mức độ rủi ro.

## 3. Nguyên tắc thực hiện

Control review nên tuân theo các nguyên tắc sau:

- **Dựa trên rủi ro:** ưu tiên kiểm soát liên quan đến tài sản trọng yếu, dữ liệu nhạy cảm, rủi ro cao và nghĩa vụ quan trọng.
- **Có mục tiêu và tiêu chí:** xác định trước điều gì cần được chứng minh và điều kiện nào được xem là đạt.
- **Phạm vi rõ ràng:** biết tổng thể, kỳ đánh giá, môi trường, đơn vị và trường hợp loại trừ.
- **Dựa trên bằng chứng:** phân biệt tuyên bố, nhận định và kết quả đã được kiểm chứng.
- **Khách quan và tương xứng:** lựa chọn phương pháp phù hợp với rủi ro, đồng thời công khai giới hạn và xung đột lợi ích.
- **Có thể truy vết:** liên kết rủi ro, kiểm soát, tiêu chí, bằng chứng, phát hiện, quyết định và hành động.
- **Tập trung vào nguyên nhân:** xử lý điều kiện làm kiểm soát thất bại, không chỉ sửa biểu hiện.
- **Theo dõi đến kết quả:** chỉ đóng phát hiện khi có bằng chứng khắc phục và đánh giá lại phù hợp.

Không phải kiểm soát nào cũng cần cùng mức độ kiểm tra. Kiểm soát trọng yếu có thể cần kiểm tra sâu hoặc thường xuyên hơn; kiểm soát ít ảnh hưởng có thể dùng cách rà soát gọn hơn. Cách phân tầng phải có căn cứ từ rủi ro và được ghi nhận.

## 4. Xác định đối tượng và phạm vi review

Trước khi bắt đầu, cần xác định chính xác kiểm soát nào được rà soát và nó phục vụ mục tiêu nào. Một kiểm soát có thể áp dụng cho nhiều hệ thống, đơn vị hoặc nhà cung cấp; nếu phạm vi không rõ, kết quả dễ bị suy rộng quá mức.

Thông tin phạm vi nên gồm:

- Mã và tên kiểm soát, mục tiêu và rủi ro liên quan.
- Control owner, control operator và risk owner.
- Chính sách, tiêu chuẩn, baseline hoặc yêu cầu làm căn cứ.
- Tài sản, dịch vụ, ứng dụng, dữ liệu và môi trường được bao phủ.
- Đơn vị, người dùng, tài khoản hoặc giao dịch thuộc tổng thể.
- Nhà cung cấp và phụ thuộc có liên quan.
- Khoảng thời gian được xem xét và ngày chốt dữ liệu.
- Các trường hợp loại trừ, lý do và người phê duyệt.

Ví dụ, khi rà soát kiểm soát MFA cho tài khoản đặc quyền, cần xác định có bao gồm tài khoản quản trị cloud, tài khoản cục bộ trong ứng dụng, tài khoản nhà cung cấp, tài khoản khẩn cấp và tài khoản dịch vụ hay không. Nếu chỉ lấy danh sách từ một hệ thống IAM mà không đối chiếu các nền tảng khác, tổng thể có thể thiếu tài khoản.

Phạm vi cũng cần phân biệt giữa **kiểm soát tồn tại trên giấy** và **kiểm soát thực sự được triển khai**. Một quy trình có thể đã được phê duyệt nhưng chưa áp dụng cho một đơn vị hoặc môi trường. Tình trạng này cần được ghi nhận, không được mặc định rằng toàn bộ phạm vi đã được bao phủ.

## 5. Vai trò và trách nhiệm

Control review thường cần nhiều vai trò tham gia. Cần phân biệt người sở hữu kiểm soát, người đánh giá và người có quyền quyết định rủi ro.

| Vai trò | Trách nhiệm trong control review |
|---|---|
| **Risk owner** | Giải thích mục tiêu và tác động rủi ro; xem xét rủi ro còn lại; quyết định phương án ứng phó hoặc chấp nhận trong thẩm quyền |
| **Control owner** | Cung cấp mô tả kiểm soát, phạm vi, tiêu chí, hồ sơ; phối hợp review; giải thích sai lệch và tổ chức khắc phục |
| **Control operator** | Cung cấp bằng chứng thực hiện, dữ liệu nguồn và giải thích thao tác vận hành |
| **Reviewer** | Xác định phương pháp, thu thập và đánh giá bằng chứng, ghi kết quả và nêu giới hạn |
| **Security/risk function** | Ban hành phương pháp, hỗ trợ ưu tiên, giám sát xu hướng và thách thức đánh giá theo mandate |
| **System/service owner** | Xác nhận tài sản, phạm vi, phụ thuộc và tác động vận hành |
| **Assurance/internal audit** | Đánh giá độc lập theo điều lệ, phương pháp và kế hoạch được phê duyệt |
| **Cấp phê duyệt hoặc steering committee** | Xem xét vấn đề trọng yếu, phân bổ nguồn lực hoặc quyết định trong phạm vi được ủy quyền |

Reviewer cần có năng lực và quyền tiếp cận đủ để kiểm tra. Nếu reviewer trực tiếp thiết kế hoặc vận hành kiểm soát, cần đánh giá nguy cơ tự rà soát và có biện pháp bảo đảm tính khách quan. Kiểm toán nội bộ không nên nhận trách nhiệm triển khai kế hoạch khắc phục mà sau đó phải kiểm toán.

## 6. Khi nào cần thực hiện control review?

Review có thể được thực hiện theo lịch, theo sự kiện hoặc khi có dấu hiệu rủi ro. Tần suất nên dựa trên mức độ quan trọng, mức phơi nhiễm, thay đổi và kết quả review trước.

Các yếu tố có thể kích hoạt review gồm:

- Đến kỳ rà soát theo kế hoạch hoặc yêu cầu nội bộ.
- Rủi ro tăng, vượt khẩu vị hoặc thay đổi mức độ tác động.
- Hệ thống, dữ liệu, kiến trúc, quyền truy cập hoặc nhà cung cấp thay đổi.
- Xảy ra sự cố, sự kiện suýt xảy ra hoặc phát hiện lỗ hổng nghiêm trọng.
- Có kết quả kiểm toán, kiểm thử xâm nhập hoặc đánh giá tuân thủ chỉ ra khoảng trống.
- Kiểm soát có ngoại lệ kéo dài, nhiều lần thất bại hoặc hành động khắc phục quá hạn.
- Chủ sở hữu, quy trình hoặc công nghệ hỗ trợ kiểm soát thay đổi.
- Có yêu cầu pháp lý, hợp đồng hoặc khách hàng mới.

Một lịch tham khảo có thể rà soát kiểm soát trọng yếu theo quý, kiểm soát có rủi ro thấp hơn theo chu kỳ dài hơn, và rà soát bất thường khi có sự kiện. Đây chỉ là ví dụ; tổ chức cần xác định chu kỳ phù hợp với rủi ro, nghĩa vụ và khả năng vận hành. Không nên dùng một tần suất cố định cho mọi kiểm soát mà không xem xét bối cảnh.

## 7. Chuẩn bị trước khi review

Chuẩn bị tốt giúp giảm việc trao đổi qua lại, tránh thiếu dữ liệu và giúp reviewer tập trung vào câu hỏi cần trả lời.

### 7.1. Xác định câu hỏi và tiêu chí

Mỗi review nên có một câu hỏi rõ, chẳng hạn:

- Kiểm soát có bao phủ mọi tài khoản đặc quyền thuộc phạm vi không?
- Việc rà soát quyền có được thực hiện đúng chu kỳ và bởi người có thẩm quyền không?
- Các tài khoản không còn cần thiết có được thu hồi trong thời hạn quy định không?
- Các ngoại lệ có người phê duyệt, thời hạn và biện pháp bù trừ không?

Tiêu chí có thể đến từ chính sách, tiêu chuẩn, baseline, hợp đồng, yêu cầu pháp lý hoặc mục tiêu kiểm soát đã phê duyệt. Nếu tiêu chí mơ hồ hoặc mâu thuẫn, reviewer cần ghi nhận và làm rõ trước khi kết luận.

### 7.2. Thu thập hồ sơ nền

Hồ sơ nền thường gồm mô tả kiểm soát, sơ đồ quy trình, ma trận vai trò, danh mục tài sản, hồ sơ rủi ro, chính sách liên quan, kết quả review trước, phát hiện còn mở và các ngoại lệ. Reviewer nên xác định nguồn có thẩm quyền cho từng dữ liệu.

### 7.3. Xác định tổng thể và phương pháp lấy mẫu

Nếu kiểm soát áp dụng cho nhiều giao dịch hoặc đối tượng, cần biết tổng thể đầy đủ trước khi chọn mẫu. Ví dụ, rà soát phê duyệt cấp quyền trong một quý cần danh sách tất cả yêu cầu cấp hoặc thay đổi quyền trong quý, kể cả yêu cầu bị từ chối hoặc thất bại nếu chúng liên quan đến mục tiêu review.

Phương pháp lấy mẫu phụ thuộc mục tiêu, mức rủi ro, tần suất kiểm soát, quy mô tổng thể và mức độ đồng nhất. Có thể kiểm tra toàn bộ tổng thể nếu khả thi; lấy mẫu ngẫu nhiên hoặc có chủ đích theo rủi ro; hoặc kết hợp. Reviewer cần ghi cách chọn mẫu và giới hạn suy rộng. Không nên kết luận mọi trường hợp đều đạt chỉ từ một mẫu nhỏ không đại diện.

### 7.4. Lập kế hoạch và thông báo

Kế hoạch review cần nêu mục tiêu, phạm vi, tiêu chí, phương pháp, thời gian, người tham gia, hồ sơ cần cung cấp, lịch phỏng vấn và cách xử lý thông tin nhạy cảm. Với review độc lập, reviewer cần giữ quyền lựa chọn mẫu và đánh giá bằng chứng phù hợp với nhiệm vụ được giao.

## 8. Đánh giá hiệu quả thiết kế

**Hiệu quả thiết kế (design effectiveness)** xem xét liệu kiểm soát, nếu được thực hiện đúng, có đủ khả năng xử lý nguyên nhân hoặc hậu quả của kịch bản rủi ro hay không.

Reviewer có thể đặt các câu hỏi:

- Mục tiêu kiểm soát có gắn với rủi ro cụ thể không?
- Hoạt động có xử lý đúng nguyên nhân hoặc hậu quả mà tổ chức muốn giảm không?
- Phạm vi có bao phủ tài sản, dữ liệu, người dùng, môi trường và phụ thuộc cần thiết không?
- Vai trò thực hiện, kiểm tra và phê duyệt có rõ ràng không?
- Tần suất hoặc sự kiện kích hoạt có phù hợp với tốc độ thay đổi và mức rủi ro không?
- Tiêu chí đạt có đo lường hoặc xác minh được không?
- Có xử lý ngoại lệ, lỗi, gián đoạn và trường hợp khẩn cấp không?
- Kiểm soát có phụ thuộc vào một nguồn dữ liệu hoặc một cá nhân mà không có phương án dự phòng không?
- Có kiểm soát bổ trợ hoặc biện pháp bù trừ khi một bước không thể thực hiện không?

Ví dụ, quy trình rà soát quyền hàng quý có thể được thiết kế chưa đầy đủ nếu chỉ yêu cầu quản lý xác nhận danh sách mà không quy định nguồn danh sách, cách nhận diện quyền đặc quyền, thời hạn thu hồi và cách xác minh kết quả. Dù mọi người ký xác nhận đúng lịch, thiết kế vẫn có thể không xử lý được rủi ro tài khoản cũ hoặc quyền không cần thiết.

## 9. Đánh giá hiệu quả vận hành

**Hiệu quả vận hành (operating effectiveness)** xem xét kiểm soát có thực sự được thực hiện như thiết kế, trong đúng phạm vi, đúng thời điểm và tạo ra kết quả mong đợi hay không.

Reviewer cần xem xét:

- Hoạt động có diễn ra trong kỳ và đúng tần suất không?
- Người thực hiện có đúng vai trò và có thẩm quyền không?
- Đầu vào có đầy đủ, chính xác và kịp thời không?
- Bước kiểm tra và phê duyệt có được thực hiện thực chất không?
- Ngoại lệ có được ghi nhận và xử lý đúng quy trình không?
- Kết quả có được xác minh và lưu bằng chứng không?
- Kiểm soát có hoạt động nhất quán trong các môi trường và đơn vị không?
- Có bằng chứng về việc kiểm soát thất bại, bị bỏ qua hoặc bị vô hiệu hóa không?

Một quy trình có thiết kế tốt vẫn có thể vận hành kém nếu người thực hiện không được đào tạo, dữ liệu đến muộn hoặc hệ thống tự động không gửi cảnh báo. Ngược lại, một số lần thực hiện thành công không đủ chứng minh thiết kế phù hợp nếu phạm vi kiểm soát thiếu.

### Phương pháp thu thập bằng chứng

Reviewer có thể kết hợp nhiều phương pháp:

| Phương pháp | Cách thực hiện | Giá trị và giới hạn |
|---|---|---|
| Phỏng vấn (inquiry) | Hỏi control owner, operator và người phê duyệt về cách kiểm soát hoạt động | Giúp hiểu quy trình; lời giải thích cần được xác minh bằng bằng chứng khác |
| Quan sát (observation) | Quan sát một lần thực hiện kiểm soát hoặc thao tác của người vận hành | Cho thấy cách làm tại thời điểm quan sát; người thực hiện có thể thay đổi hành vi khi được quan sát |
| Kiểm tra hồ sơ (inspection) | Xem phiếu, log, cấu hình, biên bản, báo cáo và dấu thời gian | Có thể cung cấp bằng chứng trực tiếp; cần kiểm tra nguồn, tính đầy đủ và tính toàn vẹn |
| Đối chiếu (reconciliation) | So sánh hai hoặc nhiều nguồn dữ liệu độc lập | Giúp phát hiện thiếu đối tượng hoặc mâu thuẫn; cần xác định nguồn và thời điểm |
| Thực hiện lại (reperformance) | Reviewer tự thực hiện lại một bước hoặc phép tính theo tiêu chí | Cung cấp bằng chứng mạnh hơn về cách kiểm soát được thực hiện; cần quyền truy cập và hiểu quy trình |
| Phân tích dữ liệu (data analytics) | Phân tích toàn bộ hoặc một phần dữ liệu để tìm ngoại lệ, xu hướng | Có thể mở rộng phạm vi; phụ thuộc chất lượng, tính đầy đủ và cách trích xuất dữ liệu |
| Kiểm tra cấu hình hoặc thử nghiệm | Đối chiếu trạng thái kỹ thuật với baseline hoặc tạo tình huống thử phù hợp | Hữu ích với kiểm soát kỹ thuật; cần môi trường và phương pháp an toàn, được phê duyệt |

Phỏng vấn đơn lẻ thường không đủ để kết luận kiểm soát hoạt động hiệu quả. Nên kết hợp giải thích của người thực hiện với hồ sơ, dữ liệu nguồn, quan sát hoặc thực hiện lại tùy mục tiêu và mức rủi ro.

## 10. Đánh giá chất lượng và độ tin cậy của bằng chứng

Bằng chứng cần phù hợp với câu hỏi review. Reviewer nên đánh giá:

- **Liên quan:** bằng chứng có hỗ trợ trực tiếp tiêu chí hoặc mục tiêu không?
- **Độ tin cậy:** nguồn có thẩm quyền, được kiểm soát và tạo ra theo cách đáng tin không?
- **Tính đầy đủ:** có bao phủ tổng thể, khoảng thời gian và trường hợp ngoại lệ không?
- **Tính kịp thời:** dữ liệu có phản ánh trạng thái trong kỳ review không?
- **Tính toàn vẹn:** có thể nhận biết bằng chứng đã bị sửa đổi hay không?
- **Khả năng truy xuất:** có xác định nguồn, người tạo, thời điểm, phiên bản và đường dẫn không?
- **Khả năng đối chiếu:** có thể so sánh với nguồn khác để phát hiện mâu thuẫn không?

Ví dụ, ảnh chụp màn hình cho thấy một tài khoản đã bật MFA tại một thời điểm không chứng minh mọi tài khoản đặc quyền đều được bảo vệ trong suốt kỳ. Muốn kết luận về toàn bộ phạm vi, cần danh sách tổng thể, thời điểm trích xuất, tiêu chí xác định tài khoản đặc quyền và kết quả kiểm tra tương ứng.

Nếu log không bao phủ một hệ thống hoặc danh sách tài khoản không đầy đủ, cần ghi rõ giới hạn. Không nên diễn giải dữ liệu thiếu thành kết quả đạt. Có thể kết luận “chưa đủ bằng chứng” và yêu cầu xác minh thêm, đồng thời xem xét rủi ro do tổ chức chưa thể chứng minh kiểm soát.

## 11. Đánh giá kết quả và xếp loại kiểm soát

Tổ chức cần định nghĩa thang kết quả trước khi thực hiện review để các reviewer áp dụng nhất quán. Một thang tham khảo:

| Kết quả | Ý nghĩa | Hướng xử lý thường gặp |
|---|---|---|
| Hiệu quả (effective) | Thiết kế phù hợp và bằng chứng cho thấy kiểm soát vận hành trong phạm vi, kỳ và tiêu chí đã xác định | Tiếp tục giám sát và rà soát theo chu kỳ |
| Hiệu quả một phần (partially effective) | Kiểm soát có tác dụng nhưng còn sai lệch, phạm vi chưa đầy đủ hoặc một số tiêu chí chưa đạt | Xác định khoảng trống, đánh giá tác động và giao hành động cải thiện |
| Không hiệu quả (ineffective) | Thiết kế không xử lý rủi ro hoặc vận hành thất bại đáng kể | Đánh giá lại rủi ro, áp dụng biện pháp tạm thời và lập kế hoạch khắc phục ưu tiên |
| Chưa đủ bằng chứng (insufficient evidence) | Không thể kết luận đáng tin cậy do thiếu dữ liệu, phạm vi hoặc khả năng truy xuất | Bổ sung bằng chứng, điều tra nguyên nhân và cân nhắc rủi ro chưa được xác minh |
| Không áp dụng (not applicable) | Có căn cứ cho thấy kiểm soát không áp dụng cho đối tượng hoặc kỳ được xem xét | Lưu lý do, phạm vi và người phê duyệt việc loại trừ |

Một số tổ chức có thể dùng thang điểm hoặc mức trưởng thành khác. Cần tránh tạo cảm giác chính xác giả bằng điểm số không có tiêu chí. Kết quả phải giải thích rõ điểm đạt, điểm không đạt, phạm vi chưa kiểm tra và mức độ tin cậy.

Xếp loại kiểm soát không đồng nghĩa với quyết định chấp nhận rủi ro. Reviewer đưa ra kết luận theo tiêu chí; risk owner xem xét tác động và đề xuất ứng phó; người có thẩm quyền quyết định chấp nhận phần rủi ro còn lại theo quy trình.

## 12. Ghi nhận phát hiện và phân tích nguyên nhân

Một phát hiện control review nên mô tả được khoảng cách giữa tiêu chí và thực tế, kèm bằng chứng. Phát hiện không nên chỉ ghi “kiểm soát yếu” hoặc “cần cải thiện” mà không chỉ ra điều gì đã xảy ra.

Hồ sơ phát hiện nên có:

- **Tiêu chí (criteria):** yêu cầu hoặc kết quả kiểm soát cần đạt.
- **Thực trạng (condition):** điều reviewer quan sát hoặc xác minh được.
- **Bằng chứng:** nguồn, thời điểm, mẫu, phạm vi và giới hạn.
- **Nguyên nhân (cause):** lý do kiểm soát không đạt hoặc không thể xác minh.
- **Tác động/rủi ro (effect):** hậu quả hoặc khả năng xảy ra nếu vấn đề tiếp diễn.
- **Khuyến nghị (recommendation):** hướng xử lý hoặc kết quả cần đạt.
- **Mức độ ưu tiên:** dựa trên tác động, khả năng xảy ra, phạm vi và nghĩa vụ.
- **Phản hồi quản lý:** người chịu trách nhiệm, hành động và thời hạn.

Nguyên nhân có thể thuộc nhiều nhóm: thiết kế thiếu, phạm vi không đầy đủ, dữ liệu đầu vào sai, thiếu nguồn lực, năng lực chưa phù hợp, quy trình không rõ, công cụ lỗi, thay đổi không được kiểm soát hoặc trách nhiệm bàn giao mơ hồ. Cần phân biệt nguyên nhân gốc với biểu hiện. Ví dụ, tài khoản không bị thu hồi có thể là biểu hiện; nguyên nhân gốc là quy trình nghỉ việc không gửi thông tin đến chủ sở hữu ứng dụng cục bộ.

Mức độ phát hiện cần được đánh giá theo tác động thực tế và tiềm tàng, khả năng khai thác, số tài sản hoặc người dùng bị ảnh hưởng, thời gian tồn tại, nghĩa vụ pháp lý và mức rủi ro còn lại. Không nên xếp mức nghiêm trọng chỉ dựa trên số lượng ngoại lệ mà không xem xét bối cảnh.

## 13. Xây dựng và theo dõi kế hoạch khắc phục

Sau review, control owner và risk owner cần xác định cách xử lý phù hợp. Hành động có thể gồm sửa thiết kế, tự động hóa, bổ sung kiểm soát, mở rộng phạm vi, tăng giám sát, đào tạo, thay nhà cung cấp hoặc thay đổi quy trình.

Một kế hoạch khắc phục cần có:

- Mã phát hiện và rủi ro liên quan.
- Hành động cụ thể và kết quả cần đạt.
- Người chịu trách nhiệm cuối cùng và người thực hiện.
- Thời hạn, mốc trung gian và nguồn lực.
- Phụ thuộc vào hệ thống, đơn vị hoặc nhà cung cấp.
- Biện pháp tạm thời trong thời gian chờ khắc phục.
- Tiêu chí và phương pháp xác minh hoàn thành.
- Rủi ro còn lại và người có thẩm quyền quyết định.

Ví dụ, hành động “cải thiện rà soát quyền” quá chung. Hành động cụ thể hơn có thể là: “Đến ngày đã thống nhất, bổ sung danh mục tài khoản đặc quyền cục bộ cho toàn bộ ứng dụng thuộc phạm vi; chỉ định chủ sở hữu từng ứng dụng; đối chiếu danh sách với nguồn IAM và log; thu hồi quyền không còn cần thiết; lưu kết quả xác minh cho kỳ rà soát tiếp theo.”

Nếu hành động bị trễ, control owner cần giải thích nguyên nhân, tác động và biện pháp tạm thời. Nếu rủi ro vượt khẩu vị hoặc hành động cần quyền hạn ngoài phạm vi đơn vị, phải chuyển cấp. Việc gia hạn không tự động đồng nghĩa với chấp nhận rủi ro.

## 14. Xác minh khắc phục và đóng phát hiện

Phát hiện chỉ nên được đóng khi tiêu chí hoàn thành được đáp ứng và có bằng chứng phù hợp. Reviewer hoặc người xác minh cần xem xét:

1. Hành động đã được triển khai trong đúng phạm vi chưa?
2. Cấu hình, quy trình hoặc trách nhiệm mới có thực sự hoạt động không?
3. Bằng chứng có phản ánh kết quả sau khắc phục không?
4. Có kiểm tra trên mẫu hoặc tổng thể phù hợp không?
5. Nguyên nhân gốc đã được xử lý hay chỉ khắc phục một trường hợp riêng lẻ?
6. Có rủi ro mới hoặc tác động phụ phát sinh từ thay đổi không?
7. Rủi ro còn lại đã được đánh giá và quyết định đúng thẩm quyền chưa?

Một phiếu yêu cầu ghi “đã hoàn thành” không đủ để đóng phát hiện nếu chưa có kết quả kiểm tra. Nếu hành động chỉ giải quyết một phần, phát hiện có thể được giữ mở, chia thành các hành động có thời hạn hoặc được chuyển thành rủi ro được quản lý riêng theo quy trình. Việc chấp nhận rủi ro không nên bị dùng để làm mất dấu phát hiện chưa khắc phục; cần lưu quyết định và trạng thái rõ ràng.

## 15. Báo cáo kết quả control review

Báo cáo cần giúp control owner, risk owner và lãnh đạo hiểu kết quả và quyết định tiếp theo. Nội dung thường gồm:

- Mục tiêu, phạm vi, kỳ review và tiêu chí.
- Kiểm soát được rà soát, owner và rủi ro liên quan.
- Phương pháp, tổng thể, cách chọn mẫu và nguồn bằng chứng.
- Kết quả thiết kế và vận hành.
- Phát hiện, mức độ ưu tiên, nguyên nhân và tác động.
- Giới hạn, giả định và phần chưa xác minh.
- Kế hoạch khắc phục, người phụ trách và thời hạn.
- Rủi ro còn lại và quyết định cần được đưa ra.
- Kết luận, người rà soát và ngày phát hành.

Báo cáo cấp quản lý nên tập trung vào các điểm có ý nghĩa đối với mục tiêu, khẩu vị rủi ro và nguồn lực. Báo cáo kỹ thuật chi tiết có thể đính kèm hoặc lưu trong hồ sơ kiểm soát với quyền truy cập phù hợp. Không nên đưa dữ liệu nhạy cảm hoặc bí mật truy cập vào báo cáo nếu không cần thiết.

## 16. Bằng chứng và hồ sơ cần lưu

Hồ sơ review giúp tái hiện quá trình và hỗ trợ quyết định, kiểm toán hoặc rà soát sau này. Hồ sơ có thể gồm:

- Kế hoạch, mục tiêu, phạm vi và tiêu chí review.
- Mô tả kiểm soát, hồ sơ rủi ro và tài liệu liên quan.
- Danh sách tổng thể, nguồn dữ liệu, thời điểm trích xuất và phương pháp chọn mẫu.
- Bằng chứng gốc hoặc bản trích xuất có kiểm soát.
- Ghi chú phỏng vấn, quan sát, đối chiếu và thực hiện lại.
- Kết quả kiểm tra, phép tính, ngoại lệ và giới hạn.
- Báo cáo phát hiện, phân tích nguyên nhân và phản hồi quản lý.
- Kế hoạch khắc phục, quyết định chấp nhận rủi ro và hồ sơ chuyển cấp.
- Bằng chứng xác minh và quyết định đóng phát hiện.

Hồ sơ cần có mã tham chiếu, chủ sở hữu, ngày tạo, phiên bản, quyền truy cập và thời hạn lưu giữ. Nếu dùng log hoặc dữ liệu cá nhân, cần bảo vệ theo phân loại và chỉ thu thập phần cần thiết. Reviewer không nên sao chép mật khẩu, token hoặc khóa bí mật vào hồ sơ.

## 17. Chỉ số theo dõi chương trình control review

Chỉ số giúp đánh giá liệu tổ chức có rà soát đúng trọng tâm và xử lý kết quả hiệu quả hay không. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa | Cần xem xét thêm |
|---|---|---|
| Tỷ lệ kiểm soát trọng yếu được review đúng hạn | Mức bao phủ của kế hoạch | Tổng thể kiểm soát trọng yếu có đầy đủ không? |
| Tỷ lệ review có bằng chứng đủ | Chất lượng hồ sơ và khả năng kết luận | Tiêu chí “đủ” được định nghĩa và áp dụng thế nào? |
| Số phát hiện nghiêm trọng còn mở | Mức vấn đề chưa được xử lý | Phát hiện đã tồn tại bao lâu và rủi ro còn lại ra sao? |
| Tỷ lệ hành động khắc phục đúng hạn | Khả năng thực hiện kế hoạch | Hành động có xử lý nguyên nhân gốc không? |
| Tuổi trung vị của phát hiện mở | Thời gian vấn đề tồn tại | Có nhóm hoặc phụ thuộc nào gây chậm trễ? |
| Tỷ lệ phát hiện tái diễn | Hiệu quả khắc phục và cải tiến | Nguyên nhân gốc có được xử lý không? |
| Tỷ lệ review phải kết luận chưa đủ bằng chứng | Khả năng cung cấp dữ liệu và hồ sơ | Thiếu công cụ, quyền truy cập hay trách nhiệm lưu trữ? |
| Thời gian từ phát hiện đến chuyển cấp | Tính kịp thời của governance | Ngưỡng và kênh escalation có rõ không? |

Chỉ số cần có định nghĩa, nguồn, phạm vi, chủ sở hữu và tần suất. Không nên đặt mục tiêu “không có phát hiện” vì điều đó có thể khuyến khích bỏ qua hoặc hạ mức vấn đề. Số phát hiện tăng đôi khi phản ánh hoạt động review tốt hơn; cần phân tích mức độ nghiêm trọng, xu hướng và nguyên nhân.

## 18. Tình huống thực hành: review kiểm soát truy cập đặc quyền

Một doanh nghiệp có nền tảng quản lý khách hàng trên cloud. Nhân viên vận hành, nhà phát triển và một nhà cung cấp hỗ trợ có tài khoản đặc quyền. Chính sách yêu cầu mọi quyền đặc quyền phải được phê duyệt, sử dụng MFA, rà soát theo chu kỳ và thu hồi khi không còn nhu cầu.

### Mục tiêu và phạm vi

Review đặt câu hỏi: “Các tài khoản đặc quyền thuộc phạm vi trong quý có được cấp đúng thẩm quyền, bảo vệ bằng MFA, rà soát và thu hồi kịp thời không?” Phạm vi gồm tài khoản cloud, tài khoản quản trị ứng dụng, tài khoản của nhà cung cấp và tài khoản khẩn cấp. Tài khoản dịch vụ được xem xét riêng vì cơ chế xác thực và mục đích sử dụng khác tài khoản con người.

### Bằng chứng và kiểm tra

Reviewer thu thập danh sách tài khoản từ IAM, nền tảng cloud và ứng dụng; hồ sơ phê duyệt; cấu hình MFA; log đăng nhập; kết quả rà soát quyền; danh sách nhân sự và nhà cung cấp đã rời dự án; cùng các ngoại lệ đang có hiệu lực.

Reviewer đối chiếu tổng thể tài khoản giữa các nguồn, xác minh tài khoản có owner, kiểm tra mẫu yêu cầu cấp quyền, xem xét dấu thời gian rà soát và thu hồi, đồng thời tìm các phiên đăng nhập sau khi quyền đáng lẽ phải bị thu hồi. Các trường hợp khẩn cấp và tài khoản dịch vụ được kiểm tra theo tiêu chí riêng.

### Kết quả giả định

Giả sử danh sách IAM có 48 tài khoản đặc quyền, nền tảng cloud ghi nhận 53 principal có quyền quản trị và ứng dụng có thêm 4 tài khoản quản trị cục bộ. Sau đối chiếu, reviewer phát hiện 5 principal cloud chưa có trong danh sách IAM; 2 tài khoản cục bộ thiếu owner; một tài khoản của nhà cung cấp vẫn hoạt động sau khi hợp đồng hỗ trợ kết thúc; và 3 tài khoản chưa đáp ứng MFA theo yêu cầu.

Các phát hiện cho thấy phạm vi danh mục chưa đầy đủ, quy trình thu hồi phụ thuộc vào thông báo từ nhà cung cấp và một số đường truy cập chưa được bảo vệ theo tiêu chí. Reviewer không nên chỉ báo cáo tỷ lệ MFA từ danh sách IAM vì mẫu số đó bỏ sót tài khoản cloud và tài khoản cục bộ.

### Hành động và theo dõi

Control owner phối hợp với chủ sở hữu ứng dụng và nhà cung cấp để xác định owner cho từng tài khoản, thu hồi tài khoản không còn cần thiết, áp dụng MFA hoặc biện pháp bù trừ đã được phê duyệt, đồng thời tích hợp nguồn tài khoản cloud và ứng dụng vào quy trình rà soát. Risk owner đánh giá tác động của tài khoản còn hoạt động và quyết định phương án ứng phó theo thẩm quyền.

Reviewer xác minh lại danh sách tổng thể, trạng thái MFA, hồ sơ thu hồi và log sau khắc phục. Phát hiện chỉ được đóng khi tiêu chí hoàn thành được đáp ứng và rủi ro còn lại đã được đánh giá. Nếu chưa thể xử lý một tài khoản cũ, ngoại lệ cần người phê duyệt, biện pháp bù trừ và ngày hết hạn.

Tình huống minh họa rằng review cần kiểm tra cả thiết kế lẫn vận hành, đồng thời xác minh tính đầy đủ của dữ liệu. Một báo cáo có tỷ lệ tuân thủ cao nhưng mẫu số thiếu sẽ tạo ra cảm giác an toàn sai lệch.

## 19. Quy trình control review từ đầu đến cuối

Một quy trình tổng quát có thể triển khai theo các bước sau:

1. **Lập kế hoạch:** xác định kiểm soát ưu tiên dựa trên rủi ro, lịch và sự kiện kích hoạt.
2. **Xác định mục tiêu và phạm vi:** ghi rõ câu hỏi, tiêu chí, tổng thể, kỳ và các loại trừ.
3. **Phân công:** xác định reviewer, control owner, operator, risk owner và người phê duyệt.
4. **Thu thập thông tin:** nhận mô tả kiểm soát, dữ liệu nguồn, quy trình, hồ sơ rủi ro và kết quả trước đó.
5. **Đánh giá thiết kế:** xem xét khả năng xử lý rủi ro, phạm vi, vai trò, tần suất và tiêu chí.
6. **Kiểm tra vận hành:** chọn phương pháp, lấy mẫu hoặc kiểm tra tổng thể, đối chiếu và đánh giá bằng chứng.
7. **Kết luận và ghi phát hiện:** xếp loại, phân tích nguyên nhân, tác động, giới hạn và mức độ ưu tiên.
8. **Thống nhất hành động:** giao owner, thời hạn, nguồn lực, biện pháp tạm thời và tiêu chí hoàn thành.
9. **Báo cáo và chuyển cấp:** trình bày vấn đề vượt ngưỡng hoặc vượt thẩm quyền cho cấp phù hợp.
10. **Xác minh và đóng:** kiểm tra kết quả khắc phục, đánh giá rủi ro còn lại và cập nhật hồ sơ.
11. **Cải tiến:** cập nhật kiểm soát, baseline, hướng dẫn, đào tạo hoặc chu kỳ review khi cần.

```mermaid
flowchart TD
    A[Lập kế hoạch theo rủi ro] --> B[Xác định mục tiêu, phạm vi và tiêu chí]
    B --> C[Thu thập hồ sơ và xác định tổng thể]
    C --> D[Đánh giá hiệu quả thiết kế]
    D --> E[Kiểm tra hiệu quả vận hành]
    E --> F[Đánh giá bằng chứng và ngoại lệ]
    F --> G[Kết luận và ghi phát hiện]
    G --> H[Phân tích nguyên nhân và tác động]
    H --> I[Giao kế hoạch khắc phục]
    I --> J[Theo dõi và chuyển cấp khi cần]
    J --> K[Xác minh kết quả]
    K --> L{Đạt tiêu chí?}
    L -->|Có| M[Đóng phát hiện và cập nhật rủi ro]
    L -->|Chưa| I
    M --> N[Cải tiến kiểm soát và chu kỳ review]
```

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ hỏi control owner và chấp nhận câu trả lời | Kết luận dựa trên tuyên bố, không có bằng chứng | Đối chiếu hồ sơ, dữ liệu nguồn, quan sát hoặc thực hiện lại |
| Không xác định tổng thể | Bỏ sót hệ thống, tài khoản hoặc giao dịch | Xác minh nguồn và đối chiếu danh sách giữa các hệ thống |
| Chỉ kiểm tra chính sách | Không biết kiểm soát có vận hành trong thực tế không | Kiểm tra hồ sơ và hoạt động trong kỳ |
| Nhầm design effectiveness với operating effectiveness | Bỏ sót thiết kế thiếu hoặc vận hành không nhất quán | Đánh giá hai khía cạnh riêng rồi tổng hợp |
| Dùng mẫu nhỏ nhưng kết luận cho toàn bộ tổng thể | Suy rộng vượt quá bằng chứng | Ghi phương pháp, giới hạn và cân nhắc mở rộng mẫu |
| Gộp “chưa xác minh” vào “đạt” | Che giấu khoảng trống dữ liệu hoặc giám sát | Dùng trạng thái riêng và giao bước xác minh |
| Không xem xét ngoại lệ | Đánh giá quá cao mức tuân thủ | Kiểm tra lý do, thẩm quyền, thời hạn và biện pháp bù trừ |
| Chỉ sửa lỗi riêng lẻ | Nguyên nhân gốc tiếp tục gây phát hiện lặp lại | Phân tích nguyên nhân và xem xét các tài sản tương tự |
| Đóng phát hiện theo lời xác nhận | Không chứng minh được khắc phục | Yêu cầu bằng chứng và kiểm tra lại theo tiêu chí |
| Reviewer vừa sở hữu vừa tự xác nhận kiểm soát | Có nguy cơ thiên lệch và thiếu khách quan | Làm rõ vai trò, bổ sung kiểm tra độc lập khi cần |

## 21. Mẫu hồ sơ control review

Một hồ sơ review có thể dùng cấu trúc sau để bảo đảm tính nhất quán:

| Trường | Nội dung cần ghi |
|---|---|
| Mã review | Định danh duy nhất của đợt rà soát |
| Kiểm soát | Mã, tên, mục tiêu và phiên bản mô tả kiểm soát |
| Rủi ro liên quan | Kịch bản, risk owner và mức rủi ro |
| Control owner/operator | Người chịu trách nhiệm và người thực hiện |
| Reviewer | Người đánh giá, vai trò và mức độ độc lập |
| Mục tiêu/phạm vi | Câu hỏi, tài sản, hệ thống, kỳ và loại trừ |
| Tiêu chí | Policy, standard, baseline, hợp đồng hoặc yêu cầu áp dụng |
| Phương pháp | Phỏng vấn, kiểm tra hồ sơ, đối chiếu, mẫu, phân tích hoặc thực hiện lại |
| Tổng thể và mẫu | Nguồn, số lượng, thời điểm trích xuất và cách chọn |
| Kết quả thiết kế | Đạt, một phần, không đạt hoặc chưa đủ bằng chứng; kèm giải thích |
| Kết quả vận hành | Kết quả kiểm tra, ngoại lệ, số trường hợp và giới hạn |
| Phát hiện | Tiêu chí, thực trạng, nguyên nhân, tác động và ưu tiên |
| Kế hoạch hành động | Người phụ trách, thời hạn, nguồn lực và tiêu chí hoàn thành |
| Rủi ro còn lại | Đánh giá sau kiểm soát và quyết định có thẩm quyền |
| Xác minh/đóng | Bằng chứng khắc phục, reviewer xác minh và ngày đóng |
| Phê duyệt | Người xem xét báo cáo và thời điểm |

Hồ sơ cần liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Nếu dữ liệu chứa thông tin nhạy cảm, cần hạn chế quyền truy cập và che phần không cần thiết. Không lưu giá trị mật khẩu, token hoặc khóa bí mật trong hồ sơ review.

## Tự kiểm tra

Trước khi kết luận một control review, hãy tự hỏi:

- Mục tiêu và rủi ro mà kiểm soát cần xử lý đã được xác định rõ chưa?
- Phạm vi, tổng thể, kỳ đánh giá và các loại trừ có được ghi lại không?
- Tiêu chí review có nguồn và thẩm quyền rõ ràng không?
- Đã đánh giá riêng hiệu quả thiết kế và hiệu quả vận hành chưa?
- Phương pháp lấy mẫu có phù hợp và giới hạn suy rộng có được nêu không?
- Bằng chứng có liên quan, đáng tin, đầy đủ, kịp thời và truy xuất được không?
- Ngoại lệ, trường hợp thất bại và dữ liệu mâu thuẫn có được xem xét không?
- Phát hiện có mô tả tiêu chí, thực trạng, nguyên nhân và tác động không?
- Hành động có owner, thời hạn, nguồn lực và tiêu chí hoàn thành không?
- Việc đóng phát hiện có bằng chứng xác minh và đánh giá rủi ro còn lại không?

Nếu một câu hỏi chưa có câu trả lời, cần ghi rõ giới hạn, người phụ trách xác minh và bước tiếp theo. Một kết luận đáng tin cậy phải cho người đọc biết điều gì đã được kiểm tra, bằng chứng nào hỗ trợ kết luận và phần nào vẫn còn chưa chắc chắn.

## Kết luận

Control review là một phần của chu kỳ governance giúp tổ chức xác minh kiểm soát có phù hợp với rủi ro và có hoạt động trong thực tế hay không. Quy trình cần xác định mục tiêu, phạm vi, tiêu chí, vai trò và phương pháp; đánh giá riêng hiệu quả thiết kế và vận hành; xem xét chất lượng bằng chứng; ghi nhận phát hiện và nguyên nhân; sau đó theo dõi khắc phục, chuyển cấp và đánh giá rủi ro còn lại.

Khi review được thực hiện theo rủi ro, có bằng chứng truy xuất được và có cơ chế xác minh hành động đến kết quả, tổ chức có thể phát hiện khoảng trống sớm, ưu tiên nguồn lực và cải thiện kiểm soát liên tục. Kết quả review vì vậy hỗ trợ cả quyết định vận hành, trách nhiệm của risk owner và control owner, hoạt động giám sát của tuyến thứ hai và đảm bảo độc lập của kiểm toán.
