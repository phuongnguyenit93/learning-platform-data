# Email classification

Trong chương **Dữ liệu phi cấu trúc** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **email classification** là quá trình xác định loại thông tin, mức tác động bảo mật và yêu cầu xử lý đối với một thư điện tử cùng các thành phần liên quan. Thư có thể chứa thông tin trong tiêu đề, nội dung, chuỗi trả lời, tệp đính kèm, hình ảnh, liên kết, metadata và thông tin người gửi/người nhận. Một email mang vẻ ngoài là thông báo công việc bình thường có thể đính kèm hồ sơ khách hàng, chứng từ tài chính hoặc liên kết truy cập dữ liệu nhạy cảm.

Phân loại email không chỉ là chọn nhãn **Public / Internal / Confidential / Restricted** trên giao diện. Mục tiêu là trả lời được: **Dữ liệu nào xuất hiện trong thư? Nếu bị đọc, sửa hoặc mất thì hậu quả ra sao? Ai cần nhận? Có được chuyển tiếp, lưu trữ, tìm kiếm, xuất ra hoặc dùng trong test không? Hết mục đích thì email và các bản sao được xử lý như thế nào?**

Trong thực tiễn, email là một **kênh chia sẻ dữ liệu** có đặc điểm khó kiểm soát: thư có thể được gửi nhầm địa chỉ, chuyển tiếp nhiều lần, lưu ở nhiều mailbox, đồng bộ xuống thiết bị, sao vào công cụ hỗ trợ khách hàng, lập chỉ mục tìm kiếm hoặc được giữ trong hệ thống archive/backup. Vì thế, email classification phải được gắn với **data inventory, data map, minimization, masking, retention, xóa dữ liệu và trách nhiệm của người gửi, người nhận, Data owner, Data custodian** trong toàn bộ vòng đời.

> **Nguyên tắc chính:** Mức phân loại phải phản ánh **nội dung và tác động thực tế**, còn chính sách xử lý phải đi theo dữ liệu qua các bản sao và điểm chia sẻ. Nhãn trên email không tự bảo vệ được nội dung nếu người nhận vẫn có thể tải, chuyển tiếp hoặc sao chép trái phạm vi.

## 1. Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích các thành phần của email và vị trí dữ liệu nhạy cảm có thể xuất hiện.
2. Phân biệt phân loại **nội dung thông điệp**, **tệp đính kèm**, **metadata** và **ngữ cảnh chia sẻ**.
3. Đánh giá tác động **Confidentiality, Integrity, Availability (C/I/A)** và gắn các tag nghĩa vụ xử lý khi phù hợp.
4. Thiết kế quy tắc phân loại thủ công, tự động và quy trình rà soát ngoại lệ.
5. Xác định biện pháp tối thiểu hóa và chống chia sẻ nhầm khi gửi email nội bộ hoặc ra ngoài.
6. Hiểu điểm mạnh, giới hạn của DLP, phân tích nội dung, nhận diện thực thể và gắn nhãn độ nhạy cảm.
7. Thiết kế xử lý email trong mailbox, gateway, archive, log, backup, thiết bị và hệ thống downstream.
8. Gắn classification với retention, legal hold/ngoại lệ, quyền tìm kiếm, export và xử lý yêu cầu xóa.
9. Thử nghiệm chính sách bằng tình huống thật, giảm false positive/false negative và ghi bằng chứng vận hành.

## 2. Tại sao email là dữ liệu phi cấu trúc khó phân loại?

Dữ liệu có cấu trúc thường có schema tương đối rõ như cột tên, số điện thoại và trạng thái đơn. Email không có cấu trúc nghiệp vụ ổn định: một người có thể viết nội dung tự do, dán bảng, gửi ảnh chụp, đính kèm bảng tính, chuyển tiếp một chuỗi dài hoặc thêm tài liệu vào thư đã gửi.

Email có một **cấu trúc giao thức**, nhưng **ý nghĩa dữ liệu nghiệp vụ trong email thường phi cấu trúc hoặc bán cấu trúc**. Việc MIME và header có định dạng không làm nội dung thư trở thành một bảng dữ liệu dễ gắn nhãn.

Ví dụ:

- Chủ đề: “Cập nhật lịch họp” — nghe có vẻ thông thường.
- Nội dung: “Mời xem báo cáo đính kèm”.
- Tệp: bảng tính chứa tên khách hàng và danh sách các yêu cầu hỗ trợ.
- Chuỗi thư cũ: có địa chỉ, số điện thoại và ghi chú nghiệp vụ nội bộ.
- Người nhận: một danh sách phân phối có cả tài khoản bên ngoài.

Nếu chỉ phân loại dựa vào tiêu đề, hệ thống có thể đánh giá sai hoàn toàn. Cần xem **nội dung tổng hợp, khả năng truy cập thực tế và phạm vi bên nhận**.

### 2.1. Điểm khác biệt với phân loại tài liệu tĩnh

| Khía cạnh | Tài liệu lưu trong kho quản trị | Email |
|---|---|---|
| Nơi lưu ban đầu | Thường là một kho được chỉ định | Mailbox người gửi, người nhận, hệ thống truyền |
| Người được xem | Có thể kiểm soát qua quyền của kho | Phụ thuộc người nhận, chuyển tiếp, danh sách phân phối |
| Cập nhật nội dung | Thường có phiên bản của tài liệu | Trả lời/chuyển tiếp tạo các bản thông điệp mới |
| Dữ liệu kèm theo | Tệp hoặc metadata theo kho | Body, quoted history, attachments, links, inline media |
| Tái phân phối | Phải cấp quyền hoặc chia sẻ link | Có thể chuyển tiếp, tải, sao chép, đồng bộ |
| Retention | Có thể gắn theo loại tài liệu | Có nhiều mailbox, journal, archive, client và backup |
| Kiểm soát tự động | Dựa trên tag, metadata, quyền | Cần phân tích nội dung kết hợp ngữ cảnh gửi nhận |
| Bằng chứng | Version, audit truy cập kho | Message ID, sự kiện gửi, nhãn, quyết định DLP, người nhận |

Email classification hiệu quả cần **cả quản trị nội dung lẫn quản trị kênh chia sẻ**.

## 3. Những thành phần nào của email phải được xem xét?

Một thông điệp email có thể bao gồm nhiều vùng chứa dữ liệu khác nhau.

| Thành phần | Ví dụ | Nguy cơ phân loại thiếu |
|---|---|---|
| **Subject** | “Báo cáo doanh số tháng 11” | Chủ đề có thể tự tiết lộ tên dự án hoặc vụ việc |
| **Body text/HTML** | Mô tả đơn hàng, trích nội dung khách hàng | Thông tin định danh, bí mật, dữ liệu nghiệp vụ |
| **Quoted/reply history** | Nội dung các thư trước được trích dưới câu trả lời | Dữ liệu cũ vẫn được gửi lại dù nội dung mới không nhạy cảm |
| **Forwarded message** | Thư được chuyển tiếp kèm toàn bộ header/nội dung gốc | Mở rộng người nhận, lộ nội dung không thuộc mục đích mới |
| **Attachment** | PDF, DOCX, XLSX, ảnh, CSV, ZIP | Dữ liệu nhạy cảm không xuất hiện trong body |
| **Inline image** | Ảnh chữ ký, screenshot của dashboard | Có thể hiển thị bảng, token hoặc thông tin cá nhân |
| **Links** | URL tới tài liệu, ticket, báo cáo | Link có thể cấp quyền truy cập rộng hoặc chứa token |
| **To/Cc/Bcc** | Người nhận trực tiếp, người được sao, người nhận ẩn | Quy mô tiếp cận, lộ danh sách người nhận |
| **Sender and routing metadata** | From, Reply-To, thời điểm, thông tin truyền | Có thể tiết lộ quan hệ công việc, địa chỉ hoặc định danh |
| **Signatures/disclaimers** | Tên, số liên hệ, chức vụ | Tích lũy thông tin cá nhân, không phải nhãn bảo mật đáng tin |
| **Transport/processing artifacts** | Mail gateway logs, journal copies, spam quarantine | Tạo thêm kho chứa cần phân quyền và retention |

Một số dữ liệu nằm trong **envelope** của giao thức truyền thư và không hiển thị hoàn toàn trong phần header người đọc thường thấy. Ví dụ, xử lý Bcc và danh sách người nhận thực tế có thể cần kiểm tra ở hệ thống gửi hoặc gateway. Không được suy rằng chỉ đọc To/Cc trên một bản email đã biết tất cả người nhận.

### 3.1. Đừng chỉ quét body

Một bộ phân loại chỉ tìm chuỗi định danh trong body có thể bỏ qua:

- Một PDF hợp đồng đính kèm.
- Bảng tính có sheet ẩn hoặc cột chứa dữ liệu nhạy cảm.
- Ảnh chụp dashboard có thông tin cá nhân.
- Nội dung trong chuỗi email cũ.
- Tệp nén chứa nhiều tài liệu.
- Đường dẫn chia sẻ tới kho dữ liệu có quyền truy cập ngoài dự kiến.
- Metadata hoặc tên file tự tiết lộ bí mật.

Vì vậy, phạm vi phân tích cần được ghi rõ: **hệ thống đã kiểm tra phần nào, chưa kiểm tra được phần nào và xử lý thế nào khi không chắc chắn**.

### 3.2. Tệp đính kèm không đọc được

Nếu file bị mã hóa, hỏng, không hỗ trợ định dạng hoặc quá lớn để quét, không được tự kết luận là “an toàn vì không phát hiện dữ liệu nhạy cảm”. Tùy chính sách, có thể **chặn gửi, đưa vào hàng đợi đánh giá, yêu cầu người gửi khai báo nhãn hoặc gửi qua kênh được duyệt khác**.

Không cố phá mật khẩu hoặc bỏ qua quyền đối với tệp để phân loại. Mục tiêu là quản trị đúng các trường hợp không thể kiểm tra, không phải truy cập trái phép nội dung.

## 4. Phân biệt nhãn tác động và tag nghĩa vụ

Email có thể mang một hoặc nhiều lớp phân loại:

1. **Nhãn bảo mật nội bộ:** mức tác động hoặc mức hạn chế như Public, Internal, Confidential, Restricted.
2. **Vector C/I/A:** hậu quả nếu thư bị đọc trái phép, sửa sai hoặc không truy cập được.
3. **Tag nghĩa vụ:** dữ liệu cá nhân, thông tin hợp đồng, hồ sơ nghiệp vụ chuyên ngành hoặc loại khác theo điều kiện áp dụng.
4. **Mục đích xử lý:** gửi báo giá, xử lý ticket, xác nhận đơn, điều tra sự cố hoặc báo cáo.
5. **Quy tắc kênh và người nhận:** nội bộ, đối tác xác định, người nhận được phê duyệt hoặc công bố.

Không được tự xem **có dữ liệu cá nhân = mọi chiều C/I/A đều Critical**, hoặc **nội bộ = không có nghĩa vụ pháp lý**. Cần đánh giá theo dữ liệu, quy mô, khả năng liên kết và luật/hợp đồng thực sự áp dụng.

### 4.1. Thang nhãn minh họa

Bảng sau dùng ví dụ bốn nhãn, **không phải hệ thống phân loại bắt buộc**:

| Nhãn | Mô tả | Email ví dụ | Kiểm soát thường cần xem |
|---|---|---|---|
| **Public** | Nội dung được phép công bố cho mọi người theo quy trình | Thông cáo đã phát hành | Kiểm soát quyền sửa và tính xác thực |
| **Internal** | Phục vụ công việc nội bộ, không công bố rộng | Lịch họp nội bộ không có dữ liệu nhạy cảm | Xác định đúng người nhận, ngăn chuyển tiếp tùy chính sách |
| **Confidential** | Lộ/sửa nội dung có thể gây ảnh hưởng đáng kể | Báo cáo khách hàng có trường liên hệ, báo giá chưa công bố | Least privilege, giới hạn chuyển tiếp/export, audit |
| **Restricted** | Hậu quả lộ/sửa đặc biệt nghiêm trọng theo rubric | Khóa truy cập, tập dữ liệu rất lớn hoặc hồ sơ đặc biệt nhạy cảm | Hạn chế kênh, phê duyệt bổ sung, bảo vệ mạnh và rà soát |

Một thư có thể có **C cao nhưng I hoặc A thấp**; ngược lại, một thông báo công khai có thể có C thấp nhưng I cao nếu sửa nội dung tạo hậu quả nghiệp vụ lớn. Hãy lưu vector C/I/A khi hệ thống quản trị cần phân tích đầy đủ, kể cả khi giao diện chỉ hiển thị một nhãn.

### 4.2. Regulated tag không thay nhãn nội bộ

Ví dụ, một email trả lời yêu cầu của khách hàng có thể chứa dữ liệu cá nhân theo pháp luật áp dụng. Thực tế đó cần được ghi nhận bằng **nguồn nghĩa vụ và phạm vi**, không chỉ bằng nhãn “Confidential”.

Một email với đối tác có thể chịu cam kết bảo mật theo hợp đồng mà không nhất thiết chứa dữ liệu cá nhân. Ngược lại, email công việc có số điện thoại người nhận có thể đặt ra câu hỏi riêng tư dù không có chữ “mật” trong tiêu đề.

**Classification nói hậu quả và cách bảo vệ; nghĩa vụ nói điều kiện phải tuân thủ; purpose limitation nói dữ liệu được dùng để làm gì.** Cả ba cần xuất hiện trong quyết định xử lý khi có liên quan.

## 5. Quy tắc tổng hợp nhãn của một email

Một email thường có nhiều thành phần với mức phân loại khác nhau. Thực hành bảo thủ là **mức bảo vệ của toàn bộ thông điệp không thấp hơn thành phần nhạy cảm nhất mà người nhận có thể truy cập**.

Ví dụ:

~~~text
Subject:                 Internal
Body:                    Internal
Quoted history:          Confidential
Attachment PDF:          Restricted
Message handling label:  Restricted   # ví dụ quy tắc nội bộ lấy mức cao nhất
~~~

Quy tắc lấy mức cao nhất là **một chính sách minh họa**, không phải luật phổ quát; cần phù hợp mô hình phân loại tổ chức. Khi có thành phần thật sự được loại bỏ, tách thành thư mới hoặc biến đổi thành dữ liệu ít nhạy cảm theo đánh giá, có thể **phân loại lại đầu ra đã biến đổi** dựa trên nội dung còn lại và quy trình phê duyệt.

### 5.1. Không mặc định nhãn theo người gửi hoặc domain

Một thư từ tài khoản nội bộ có thể chứa dữ liệu Restricted; một thông cáo đã duyệt gửi từ domain doanh nghiệp có thể là Public. Nhãn không được xác định duy nhất bằng việc địa chỉ kết thúc bằng domain nào.

Domain người nhận **có thể ảnh hưởng quyết định cho phép chia sẻ**, không tự quyết định tính nhạy cảm nội dung. Người nhận là đối tác đã có hợp đồng không đồng nghĩa mọi dữ liệu trong thư được phép gửi tới họ.

### 5.2. Không tự hạ nhãn khi chuyển tiếp

Khi người dùng forward một email Restricted và xóa một câu ở đầu thư, các trích dẫn cũ, tệp đính kèm hoặc đường dẫn truy cập vẫn có thể giữ nội dung Restricted. Hệ thống phải đánh giá **toàn bộ thông điệp mới** trước khi áp nhãn và chính sách gửi.

Nếu hệ thống tự kế thừa nhãn của thư trước, điều đó là một dấu hiệu bảo thủ hữu ích, nhưng vẫn cần kiểm tra khi nội dung đã được giảm/trích tách hợp lệ. Không xóa nhãn chỉ để qua kiểm soát DLP.

### 5.3. Đối tượng truy cập thay đổi mức rủi ro, không nhất thiết thay hậu quả gốc

Thêm một người nhận ngoài tổ chức có thể làm tăng nguy cơ và phạm vi chia sẻ; việc thông điệp đã được gửi qua TLS không làm nội dung kém nhạy cảm. Khi đánh giá tác động, cần nêu rõ **nội dung, tập dữ liệu, quyền của người nhận và quy mô truy cập**.

Với một email chứa link, nhãn toàn thông điệp còn phụ thuộc **quyền truy cập thực tế qua link**. Một URL không chứa nội dung trực tiếp nhưng mở được toàn bộ bảng khách hàng vẫn có thể mang rủi ro tương đương khả năng truy cập bảng đó.

## 6. Tiêu chí ra quyết định mức email classification

Để ra quyết định có thể giải thích, hãy đánh giá:

| Tiêu chí | Câu hỏi |
|---|---|
| **Loại dữ liệu** | Có dữ liệu định danh, tài chính, sức khỏe, bí mật kỹ thuật, hồ sơ khách hàng hoặc thông tin xác thực không? |
| **Quy mô** | Một cá nhân, một danh sách nhiều người hay tập dữ liệu toàn hệ thống? |
| **Khả năng liên kết** | Người nhận có thể ghép mã, thời điểm, địa chỉ hoặc thông tin phụ để nhận diện không? |
| **Mục đích** | Email cần gửi để thực hiện tác vụ nào; có trường nào dư mục đích? |
| **Người nhận** | Ai thực sự cần biết; có danh sách phân phối, người ngoài hoặc chuyển tiếp tự động không? |
| **Nội dung ẩn/phụ** | Có attachment, quoted thread, sheet ẩn, nội dung ảnh, metadata hay link truy cập không? |
| **C/I/A** | Nếu lộ, sửa, mất thông điệp hoặc tệp thì hậu quả cụ thể gì? |
| **Điều kiện áp dụng** | Luật, quy định chuyên ngành, cam kết hợp đồng hay chính sách nào phải tuân thủ? |
| **Vòng đời** | Email sẽ vào archive, journal, backup, hệ thống ticket hoặc thiết bị cá nhân trong bao lâu? |
| **Khả năng kiểm soát** | Có bảo vệ phù hợp kênh, quyền export, thu hồi, lưu và xóa không? |

Đối với dữ liệu chưa được xác định đầy đủ, lưu **trạng thái cần rà soát** và chọn biện pháp tạm tương xứng. Không gắn Public chỉ vì công cụ không nhận diện được thực thể hoặc attachment không quét được.

### 6.1. Tác động tích lũy

Một email chứa ba số điện thoại có thể khác hậu quả với email kèm tập CSV hàng trăm nghìn khách hàng. Khi chuyển tiếp đến một danh sách nhận lớn, quy mô bên có khả năng truy cập thay đổi.

Không chỉ nhìn một mẫu giá trị. Hãy đánh giá **số lượng bản ghi, số chủ thể liên quan, độ dài lịch sử, định dạng xuất và khả năng tải lại**.

### 6.2. Nội dung nhạy cảm trong chủ đề

Một dòng subject có thể bị hiển thị trong thông báo đẩy, danh sách thư hoặc hệ thống tìm kiếm dù người dùng chưa mở email. Do đó, không đặt định danh nhạy cảm, nội dung vụ việc chưa công khai, khóa truy cập hoặc chi tiết sức khỏe trong subject khi không cần.

Ví dụ, thay vì đặt chủ đề chứa đầy đủ tên, số điện thoại và chẩn đoán, có thể dùng mã yêu cầu do hệ thống cấp và lưu chi tiết tại nơi có quyền. Mã yêu cầu vẫn có thể liên kết tới cá nhân nên cần chính sách phù hợp.

## 7. Phân loại thủ công: người gửi phải biết điều gì?

Trong một quy trình phân loại do người dùng thực hiện, người soạn thư cần xác định **mục đích, nội dung, tệp, người nhận và kênh gửi** trước khi bấm Send.

Một checklist thao tác:

1. **Kiểm tra nội dung mới:** có thông tin không cần thiết hoặc bí mật đã bị sao vào body không?
2. **Kiểm tra quoted history:** có đoạn trao đổi cũ không liên quan đến người nhận mới không?
3. **Kiểm tra attachment:** tên, phiên bản, sheet/slide/page, nội dung ẩn và nhãn tài liệu.
4. **Kiểm tra link:** phạm vi truy cập, thời hạn, người có quyền, khả năng tải xuống.
5. **Kiểm tra To/Cc/Bcc:** từng người có cần nhận không; danh sách phân phối có thành viên ngoài dự kiến không?
6. **Xác định nhãn và mục đích:** nhãn do chính sách nội bộ yêu cầu và lý do chia sẻ.
7. **Chọn kênh:** email thuần, link được phân quyền, cổng trao đổi an toàn hoặc workflow khác.
8. **Gửi và theo dõi:** khi chính sách yêu cầu, lưu bằng chứng, kỳ hạn thu hồi và người chịu trách nhiệm.

### 7.1. To, Cc, Bcc và reply-all

**To** thường là người xử lý trực tiếp, **Cc** là người cần biết, còn **Bcc** có thể ẩn người nhận khỏi các người nhận khác trong nhiều ngữ cảnh. Nhưng **Bcc không phải cơ chế bảo mật nội dung**: người nhận Bcc vẫn nhận thông điệp, có thể lưu hoặc chuyển tiếp. Địa chỉ người nhận thực tế vẫn có thể hiện trong log vận chuyển hoặc hệ thống quản trị tùy triển khai.

**Reply-all** có thể mở rộng chia sẻ ngoài nhu cầu khi chuỗi email có nhiều người. Trước khi reply-all hoặc forward, cần xem cả người nhận hiện tại lẫn nội dung lịch sử; đừng phụ thuộc vào việc nhãn đang hiện Internal.

### 7.2. Email cho nhiều khách hàng

Không gửi bảng thông tin nhiều khách hàng chỉ để giải quyết yêu cầu của một người. Có thể tách email riêng theo từng hồ sơ, dùng mã tham chiếu và áp quyền truy cập tại hệ thống hỗ trợ.

Ngay cả một danh sách địa chỉ email người nhận cũng có thể là thông tin cá nhân hoặc thông tin nhạy cảm theo bối cảnh. Khi gửi thông báo hàng loạt, nên dùng kênh phân phối phù hợp thay vì phơi bày toàn bộ danh sách người nhận.

## 8. Tự động phân loại: phương pháp và giới hạn

Công cụ có thể hỗ trợ gắn nhãn và cảnh báo, nhưng không thể thay thế hoàn toàn đánh giá ngữ cảnh nghiệp vụ. Những phương pháp phổ biến:

| Phương pháp | Cách hoạt động | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Rule/keyword** | Tìm mẫu từ khóa, chủ đề, định dạng | Dễ giải thích, nhanh, kiểm thử rõ | False positive, bỏ sót cách diễn đạt khác |
| **Pattern recognition** | Phát hiện chuỗi dạng định danh, tài khoản, cấu trúc | Có ích với dữ liệu theo mẫu | Chuỗi giống mẫu chưa chắc là dữ liệu thật |
| **Data fingerprint/exact matching** | Đối chiếu đặc trưng với tập được quản trị | Có thể phát hiện dữ liệu nguồn đã biết | Phụ thuộc nguồn và cách biến đổi, cần bảo vệ dấu vân tay |
| **Metadata-based** | Xét nhãn attachment, hệ thống nguồn, bên nhận | Phù hợp với luồng đã định nghĩa | Metadata có thể thiếu hoặc sai |
| **Content analysis/NLP** | Phân tích ngữ nghĩa, thực thể, ngữ cảnh | Nhận diện thông tin khó biểu diễn bằng regex | Sai lệch, không giải thích đầy đủ, có thể bỏ sót |
| **OCR/attachment extraction** | Đọc văn bản trong PDF/ảnh/tệp hỗ trợ | Bao phủ dữ liệu không nằm ở body | Không phải định dạng nào cũng quét được; có nguy cơ lỗi trích xuất |
| **Human-in-the-loop** | Chuyển trường hợp rủi ro cao/không chắc chắn cho người được phép | Xử lý ngoại lệ và mục đích phức tạp | Tốn thời gian; người rà soát cũng phải có quyền phù hợp |

Hệ thống nên ghi rõ **định dạng hỗ trợ, ngưỡng kích thước, chế độ xử lý tệp mã hóa, giới hạn nhận diện và tỷ lệ trường hợp chuyển rà soát**. Không quảng cáo “phân loại toàn bộ email” khi thực tế chỉ quét phần văn bản.

### 8.1. False positive và false negative

- **False positive:** hệ thống gắn nhãn Restricted cho email chứa chuỗi giống số tài khoản nhưng chỉ là mã kiểm thử giả lập. Hậu quả có thể là chặn công việc hợp lệ.
- **False negative:** hệ thống không nhận diện danh sách khách hàng trong ảnh chụp hoặc file nén, cho phép gửi rộng. Hậu quả là lọt dữ liệu.

Hai lỗi có chi phí khác nhau. Cần thiết kế chính sách theo **mức hậu quả và khả năng khắc phục**, không chỉ tối ưu một con số accuracy chung.

Đối với trường hợp không chắc chắn nhưng hậu quả cao, có thể **quarantine, yêu cầu xác nhận hoặc dùng kênh được bảo vệ**. Đối với trường hợp thấp hơn, có thể cảnh báo, hướng dẫn chỉnh nội dung và ghi nhận quyết định.

### 8.2. Không đưa email nhạy cảm sang một mô hình bên ngoài tùy tiện

Nếu dùng AI/NLP để phân loại email, bản thân việc chuyển nội dung tới dịch vụ phân tích là **một điểm chia sẻ dữ liệu**. Cần kiểm tra quyền, mục đích, nơi xử lý, điều kiện dịch vụ, retention, dữ liệu log/training, khả năng xóa và lựa chọn giảm dữ liệu trước khi gửi.

Có thể dùng dịch vụ phân loại nội bộ, trích chọn metadata, tokenization hoặc xử lý theo vùng tin cậy đã được duyệt nếu phù hợp. **Không sao chép nguyên email có dữ liệu cá nhân, bí mật hoặc thông tin xác thực tới công cụ bên ngoài chỉ để “thử classifier”.**

## 9. Quy trình phân loại email đầu vào và đầu ra

Có thể thiết kế hai luồng cùng chia sẻ policy registry.

~~~mermaid
flowchart TD
    A["Email được soạn / nhận / chuyển tiếp"] --> B["Thu thập metadata và thành phần được phép kiểm tra"]
    B --> C["Phân tích subject, body, thread, attachment, link"]
    C --> D["Kết hợp nhãn nguồn, mục đích, người nhận, nghĩa vụ"]
    D --> E{"Có thành phần không thể kiểm tra?"}
    E -->|Có| F["Áp chính sách trường hợp chưa rõ: rà soát / hạn chế / chặn"]
    E -->|Không| G["Đề xuất nhãn C/I/A và tag nghĩa vụ"]
    F --> H{"Cho phép xử lý theo chính sách?"}
    G --> H
    H -->|Không| I["Chặn / quarantine / yêu cầu thay đổi"]
    H -->|Có| J["Chọn kênh, quyền, masking, audit tối thiểu"]
    J --> K["Gửi / nhận / lưu theo phạm vi được duyệt"]
    K --> L["Gắn retention, bản sao, evidence và review triggers"]
~~~

### 9.1. Email gửi ra ngoài (outbound)

Thông thường cần kiểm tra kỹ trước khi gửi:

1. Xác thực người gửi và quyền gửi loại dữ liệu đó.
2. Xác định người nhận thực tế, group, alias và địa chỉ ngoài.
3. Phân tích nội dung và tệp theo khả năng được duyệt.
4. So với classification và những hạn chế theo hợp đồng/pháp luật.
5. Giảm dữ liệu nếu có thể: bỏ quoted history, tách attachment, masking hoặc dùng link giới hạn.
6. Xem người nhận có thực sự cần dữ liệu và quyền truy cập nào.
7. Cho phép, yêu cầu xác nhận, chuyển xét duyệt hoặc chặn theo policy.
8. Ghi bằng chứng sự kiện ở mức tối thiểu.

### 9.2. Email nhận vào (inbound)

Một email đến từ bên ngoài có thể chứa dữ liệu khách hàng hoặc tài liệu bị ràng buộc theo hợp đồng. Đừng tự gắn nhãn Internal chỉ vì email được lưu vào mailbox nội bộ.

Cần xem:

- Nguồn gốc và danh tính người gửi, đồng thời kiểm tra rủi ro giả mạo.
- Nội dung, tệp đính kèm, metadata, mục đích xử lý dự kiến.
- Ai trong tổ chức thực sự cần xử lý?
- Email có được đưa vào CRM, ticket, search, dataset đào tạo hay không?
- Retention ở mailbox và hệ thống chuyển tiếp có phù hợp không?

### 9.3. Chuyển thư vào hệ thống khác

Khi email tạo ticket, mở CRM record hoặc đẩy vào kho tìm kiếm, **đầu ra có thể có nhiều bản sao mới**. Cần data map mô tả từng điểm, trường nào được trích, attachment nào được sao, ai có quyền và việc xóa sẽ lan truyền thế nào.

Không coi “đã gắn nhãn trong mailbox” là đủ nếu hệ thống ticket không nhận nhãn hoặc cấp quyền rộng hơn cho toàn bộ nội dung.

## 10. Chính sách DLP theo email classification

**Data Loss Prevention (DLP)** có thể phát hiện hoặc ngăn hành động chia sẻ dữ liệu vi phạm chính sách. DLP không thay thế data governance, vì hệ thống chỉ thực thi những quy tắc được định nghĩa và những nội dung nó có thể quan sát.

Ví dụ các hành động theo rủi ro:

| Tình huống | Phản ứng minh họa | Lưu ý |
|---|---|---|
| Public gửi ngoài | Cho phép nếu công bố hợp lệ | Vẫn cần kiểm tra tính chính xác và email giả mạo |
| Internal gửi đúng nội bộ | Cho phép theo quyền | Không mặc định mọi nhóm đều cần nhận |
| Confidential gửi đối tác đã duyệt | Kiểm tra mục đích, người nhận, trường và kênh | Hợp đồng không cho phép chia sẻ mọi nội dung |
| Restricted gửi tới địa chỉ cá nhân ngoài | Chặn hoặc yêu cầu kênh/phê duyệt đặc biệt | Không phụ thuộc người gửi tự nhấn “OK” |
| Attachment không quét được | Đưa vào đánh giá hoặc hạn chế theo policy | Không gắn Public chỉ vì chưa thấy dấu hiệu |
| Email chứa token hoặc mật khẩu | Chặn và hướng dẫn chuyển sang cơ chế quản lý secrets | Không đưa secret vào log cảnh báo |
| Reply-all kèm thread nhạy cảm | Cảnh báo/giới hạn người nhận và lịch sử | Cần đánh giá nội dung gửi lại |

Các hành động phải được định nghĩa theo mô hình nhãn và quyền của tổ chức. Một hệ thống có thể chọn cảnh báo khi vi phạm thấp, chặn khi nghiêm trọng, hoặc yêu cầu phê duyệt. Không nhất thiết dùng cùng một hành động cho tất cả dữ liệu có tag giống nhau.

### 10.1. Ghi bằng chứng DLP mà không nhân bản dữ liệu

Một sự kiện minh họa:

~~~text
event_id=MAIL-DLP-2308
message_ref=opaque-mail-reference
direction=outbound
sender_role=customer_support
recipient_type=external_partner
classification=confidential
detector=customer_list_policy
action=approval_required
policy_version=7
result=pending_review
~~~

Không cần ghi nguyên body, số điện thoại, hồ sơ người nhận hoặc token vào log cảnh báo. Message reference cũng có thể là dữ liệu liên kết; cần phân quyền và retention cho audit.

### 10.2. Ngoại lệ cần được kiểm soát

Nếu một công việc hợp lệ cần gửi dữ liệu Confidential qua kênh cụ thể, ngoại lệ nên xác định **mục đích, người gửi, bên nhận, loại dữ liệu, thời hạn, người phê duyệt và biện pháp bù đắp**. Không cấp một quyền bypass DLP vô thời hạn cho toàn bộ phòng ban.

Mỗi ngoại lệ cần có ngày hết hiệu lực hoặc sự kiện rà soát, bằng chứng và đường thu hồi; việc xuất hiện nhiều ngoại lệ giống nhau là tín hiệu cần xem lại thiết kế quy trình.

## 11. Bảo vệ email: phân biệt các lớp kỹ thuật

Email thường đi qua nhiều máy chủ và dịch vụ trung gian. Cần phân biệt rõ tính năng và mục tiêu.

| Biện pháp | Bảo vệ chính | Không tự giải quyết |
|---|---|---|
| **SMTP TLS / TLS giữa dịch vụ** | Bảo vệ kết nối khi truyền trên các chặng được thiết lập | Không bảo đảm chỉ người nhận cuối đọc được nội dung nếu máy chủ trung gian lưu bản rõ |
| **S/MIME hoặc OpenPGP khi triển khai phù hợp** | Có thể bảo vệ nội dung end-to-end và xác thực/chữ ký theo mô hình sử dụng | Không tự bảo vệ subject/header, thiết bị đầu cuối, key management hoặc metadata |
| **SPF / DKIM / DMARC** | Hỗ trợ xác thực nguồn gửi và giảm giả mạo domain theo chức năng của từng cơ chế | Không mã hóa hay phân quyền nội dung email |
| **Sensitivity label** | Ghi mức bảo mật và có thể kích hoạt policy | Không chắc nhãn được mọi client và bản sao tôn trọng |
| **DLP / mail gateway** | Quan sát và chặn một số nội dung hoặc hướng gửi | Không bao phủ mọi kênh sao chép, file mã hóa hoặc ứng dụng ngoài tầm quan sát |
| **Secure document link** | Có thể hạn chế người xem, thời hạn và quyền tải bằng kho tài liệu | Không thể bảo đảm ngăn screenshot hoặc mọi hình thức sao chép |
| **Access control / MFA** | Giảm truy cập trái phép mailbox và admin | Không bảo đảm nội dung đã gửi không được chuyển tiếp |
| **Audit / retention controls** | Theo dõi và quản trị vòng đời | Không thay thế kiểm soát dữ liệu ở nguồn và bên nhận |

**Không gọi DKIM/DMARC là giải pháp mã hóa email.** Những cơ chế này phục vụ xác thực hoặc chính sách xử lý thư gửi, không ngăn người nhận hợp lệ đọc, tải hoặc chuyển tiếp thông tin.

### 11.1. Ký số không có nghĩa dữ liệu được phép công bố

Chữ ký điện tử có thể giúp xác minh tính xác thực hoặc toàn vẹn, nhưng email chứa tài liệu có chữ ký vẫn có thể là Confidential. Cần phân quyền người nhận và xử lý nội dung theo chính sách.

### 11.2. Mã hóa không tự giải quyết retention

Một email được mã hóa vẫn có thể tồn tại trong mailbox, archive, backup hoặc thiết bị được quyền giải mã. Hết mục đích xử lý phải có cơ chế bảo tồn/xóa phù hợp; mã hóa không cho phép tự đặt thời hạn lưu vô hạn.

## 12. Minimization trước khi gửi email

Nguyên tắc **chỉ gửi dữ liệu cần thiết cho người cần thiết** thường giảm nguy cơ mạnh hơn việc sao chép toàn bộ nội dung rồi cố quản lý mọi bản sao.

Các cách thực hiện:

1. **Thay payload bằng tham chiếu:** gửi mã yêu cầu, số ticket hoặc link được phân quyền thay danh sách đầy đủ trong body.
2. **Giảm trường:** chỉ chọn tên và thông tin liên hệ cần thực hiện dịch vụ, bỏ các trường không phục vụ mục đích.
3. **Giảm bản ghi:** chỉ gửi hồ sơ của một yêu cầu, không xuất toàn bộ khách hàng.
4. **Bỏ quoted history:** chuyển tiếp câu trả lời cần thiết thay vì toàn bộ chuỗi có thông tin cũ.
5. **Tách tệp:** gửi riêng phần đã được duyệt, không đính kèm workbook với nhiều sheet khác.
6. **Giảm danh sách người nhận:** chỉ những người thực sự xử lý hoặc cần biết.
7. **Giới hạn thời gian truy cập:** dùng link có hạn và quyền tải phù hợp khi khả thi.
8. **Tránh subject nhạy cảm:** dùng tiêu đề trung tính, nội dung chi tiết ở nơi bảo vệ phù hợp.
9. **Không gửi secrets bằng email:** dùng cơ chế quản lý và trao đổi bí mật được tổ chức phê duyệt.
10. **Đánh giá đầu ra sau biến đổi:** không tự kết luận dữ liệu vô danh chỉ vì thay tên bằng mã.

### 12.1. Ví dụ bộ phận hỗ trợ đơn hàng

Một khách hàng cần kiểm tra việc giao đơn **ORD-2048**. Nhân viên muốn hỏi nhóm vận hành về trạng thái.

**Cách không phù hợp:**

- Gửi toàn bộ danh sách đơn hàng khách cùng tên, số điện thoại, địa chỉ và lịch sử mua.
- Cc nhiều nhóm không liên quan.
- Đính kèm ảnh chụp hệ thống quản trị có thêm khách khác.
- Giữ toàn bộ lịch sử email với thông tin cá nhân của nhiều người.

**Cách phù hợp hơn:**

- Subject: “Xác minh trạng thái ORD-2048”.
- Body: mã đơn, trạng thái lỗi và vấn đề cần xử lý.
- Dẫn link tới hồ sơ trong hệ thống có RBAC, kiểm tra quyền theo đơn.
- Chỉ gửi tới nhóm vận hành có nhiệm vụ.
- Không log nguyên body nếu có giá trị cá nhân.
- Khi cần chia sẻ dữ liệu liên hệ, chỉ đưa đúng trường và người nhận được phê duyệt.

**Mã đơn vẫn có thể liên kết tới cá nhân**, nên cần cân nhắc nhãn và retention; thay tên bằng mã không mặc nhiên đưa email về Public.

### 12.2. Kiểm tra link trước khi thay attachment

Dùng link chỉ tốt khi kho đích thật sự có **quyền truy cập theo người/nhóm, xác thực, thời hạn, giới hạn download và audit phù hợp**. Một link “anyone with the link” có thể mở rộng khả năng xem hơn cả attachment gửi trực tiếp.

Nếu URL chứa token truy cập hoặc mã bí mật trong query string, URL có thể rò rỉ qua lịch sử, log hoặc chuyển tiếp. Không dùng link chứa credential cố định làm giải pháp tối thiểu hóa.

## 13. Ví dụ chính sách phân loại email

Dưới đây là YAML **minh họa quy tắc email classification** trong một policy registry; không phải định dạng bắt buộc của sản phẩm email và không phải YAML metadata của bài học.

~~~yaml
policy_id: EMAIL-CLASSIFICATION-EXAMPLE
version: 1
status: illustrative_not_approved
scope:
  channels:
    - inbound_email
    - outbound_email
    - forwarding
  analyze:
    - subject
    - body_text_and_html
    - quoted_history
    - supported_attachments
    - visible_and_transport_recipient_metadata
    - shared_links_metadata_where_authorized
classification:
  labels:
    - public
    - internal
    - confidential
    - restricted
  precedence:
    source: approved_internal_scale
    aggregate_message: highest_component_label_when_exposed
  components:
    - subject
    - body
    - quoted_history
    - attachment
    - accessible_link_target_when_verifiable
  unknown_component:
    status: needs_review
    on_external_transfer: hold_or_block_per_risk
obligations:
  evaluate:
    - personal_data_rules_if_applicable
    - contractual_sharing_constraints
    - industry_specific_handling_if_applicable
outbound:
  check_sender_entitlement: true
  check_real_recipients: true
  validate_purpose_and_recipient_scope: true
  require_approved_external_sharing: true
  apply_field_and_record_minimization: true
  prohibit_secrets_in_body_or_attachment: true
  restricted_external_action: review_or_block
logging:
  store_message_body: false
  store_credentials: false
  record:
    - opaque_message_ref
    - sender_role
    - recipient_type
    - classification
    - policy_version
    - action
    - result
retention:
  mailbox_policy_reference: approved_mailbox_retention
  archive_policy_reference: approved_archive_retention
  exceptions: approved_legal_hold_only
  downstream_tracking: required
review_triggers:
  - new_attachment_type
  - new_external_recipient
  - policy_scale_changed
  - new_data_category
  - new_provider_or_gateway
  - retention_changed
~~~

Đặc biệt, thuộc tính **status: illustrative_not_approved** thể hiện đây là ví dụ đào tạo. Việc lưu một file policy không đồng nghĩa chính sách đã được duyệt hay gateway đã thực thi. Cần kiểm tra khả năng hỗ trợ của sản phẩm, cấu hình thật, bằng chứng thử nghiệm và quyền phê duyệt.

Một số hệ thống có thể chỉ kiểm tra link chứ không đọc được nội dung ở đích. Không ghi rằng đã phân loại toàn bộ dữ liệu sau link nếu chưa có quyền và khả năng xác minh.

## 14. Pseudocode phân loại và kiểm soát gửi email

Quy trình giả lập dưới đây tập trung vào **luồng quyết định**, không giả định có công cụ kiểm tra tuyệt đối chính xác.

~~~text
function evaluateOutboundEmail(message, senderContext):
    policy = loadApprovedEmailPolicy()
    assert senderContext.isAuthenticated()

    components = extractAuthorizedComponents(
        message,
        includeSubject = true,
        includeBody = true,
        includeQuotedHistory = true,
        includeSupportedAttachments = true
    )

    recipients = resolveActualRecipientsWherePermitted(message)
    detection = classifyComponents(components, policy)

    unknowns = detection.unreadableAttachments
             + detection.unresolvedLinks
             + detection.unsupportedContent

    decision = aggregateAccordingToApprovedPolicy(
        componentLabels = detection.labels,
        originLabels = components.inheritedLabels,
        recipientContext = recipients,
        obligations = detection.obligationTags
    )

    if unknowns.notEmpty():
        return requireReviewOrHold(message.ref, unknowns)

    if containsSecrets(components):
        return blockAndSuggestSecretManager(message.ref)

    if not authorizedToSend(
        senderContext,
        recipients,
        decision,
        purpose = message.approvedPurpose
    ):
        return blockOrRequireApproval(message.ref)

    minimized = requireOnlyNeededData(message, decision)
    channel = chooseApprovedChannel(decision, recipients)

    recordMinimalAudit(
        messageRef = message.opaqueRef,
        label = decision.classification,
        recipientType = recipients.category,
        policyVersion = policy.version,
        outcome = channel.action
    )

    return transmitOrPresentReview(minimized, channel)
~~~

Thực tế còn cần xử lý trạng thái gateway, timeout, idempotency, retry, hàng đợi, mail client không hỗ trợ nhãn, trường hợp reply/forward và dữ liệu mới thêm vào lúc người dùng chuẩn bị gửi. **Không được thay thế quyết định pháp lý về quyền xử lý bằng một hàm xác thực danh tính**, cũng không tự tạo chế độ bypass cho người gửi tin cậy.

### 14.1. Tách ba kết quả khác nhau

Nên ghi nhận độc lập:

- **Classification result:** email có nội dung thuộc mức nào, có tag nghĩa vụ gì?
- **Sharing decision:** người gửi và danh sách nhận có được trao đổi nội dung trong mục đích cụ thể không?
- **Technical delivery state:** thông điệp đã gửi, chặn, hàng đợi, lỗi hay bị trả lại?

Một email Confidential có thể **được phép** gửi tới đối tác đã duyệt qua kênh phù hợp, trong khi email Internal lại **không được phép** gửi sang một mailbox cá nhân bên ngoài nếu chính sách cấm. Classification và authorization là hai quyết định liên quan nhưng không đồng nhất.

## 15. Kiểm kê email trong data inventory và data map

Chỉ ghi “đã có hệ thống email” là chưa đủ. Inventory nên mô tả **loại hộp thư, nhóm dữ liệu, người sử dụng, luồng xuất nhập, điểm chia sẻ và nơi tồn tại bản sao**.

Một mô hình minh họa:

~~~mermaid
flowchart LR
    U["Người gửi / ứng dụng"] -->|Soạn và phân loại| M["Mail service / gateway"]
    M -->|Thư nội bộ| I["Mailbox nội bộ"]
    M -->|Thư ngoài| E["Mailbox / domain bên ngoài"]
    M -->|DLP metadata| D["Audit / security log"]
    I -->|Đồng bộ được duyệt| C["Client / thiết bị"]
    I -->|Quy trình nghiệp vụ| T["CRM / ticket system"]
    I -->|Lưu giữ theo policy| A["Mail archive / journal"]
    A -->|Sao lưu theo policy| B["Backup / restore"]
    T -->|Tệp hoặc nội dung trích xuất| F["Search / analytics"]
~~~

Các mũi tên cần được xem như **data sharing points** có thể làm thay đổi quyền kiểm soát. Email gửi cho một đối tác có thể được nhận, tự động chuyển tiếp, nhập vào CRM của đối tác và đưa vào backup của họ. Tổ chức nguồn phải xác định trách nhiệm và phạm vi xử lý của bên nhận theo nghĩa vụ áp dụng, thay vì giả định mọi bản sao nằm dưới quyền quản trị mail server nguồn.

### 15.1. Trường metadata gợi ý

| Trường | Vai trò |
|---|---|
| mailbox_class / mailbox_owner | Nhóm hộp thư và đầu mối quản trị |
| data_categories | Loại thông tin thường xuyên xuất hiện |
| sensitivity_label_policy | Cách gắn nhãn và mức nhạy cảm cho phép |
| sender_recipient_scope | Bên gửi/nhận được phép và điều kiện chia sẻ |
| attachment_and_link_policy | Cách xử lý file, link, định dạng không kiểm tra được |
| processing_purpose | Email phục vụ tác vụ gì |
| custodian / downstream_systems | Đội vận hành mailbox, archive, CRM, log |
| retention_reference | Mốc và chính sách lưu giữ đã được duyệt |
| hold_and_deletion_process | Quy trình ngoại lệ, xóa và xác nhận |
| audit_and_review | Bằng chứng, phiên bản chính sách, lịch rà soát |

Data map không cần ghi nguyên subject của từng người dùng. Có thể dùng ID tham chiếu, loại dữ liệu và thống kê tổng hợp phù hợp; hệ thống lưu nội dung và audit cần được phân quyền theo nhãn thực tế.

## 16. Email classification và retention

**Retention** trả lời giữ email vì mục đích/ nghĩa vụ nào, bắt đầu tính từ mốc nào, trong bao lâu và khi hết hạn xử lý như thế nào. Nhãn Confidential hoặc Restricted **không tự tạo ra một thời hạn lưu cố định**.

Email trong một chuỗi có thể phục vụ nhiều mục đích khác nhau: xác nhận dịch vụ, trao đổi nội bộ, giải quyết khiếu nại, hồ sơ chứng từ hoặc hoạt động cần bảo tồn. Khi quyết định retention, phải xem tài liệu nào là hồ sơ có nghĩa vụ giữ, tài liệu nào chỉ là bản sao tiện trao đổi và phần nào có thể giảm dữ liệu.

### 16.1. Các kho và trạng thái phải phân biệt

| Nơi tồn tại | Câu hỏi retention và xóa |
|---|---|
| **Mailbox người gửi** | Có lịch giữ theo loại thư/thư mục hoặc nhãn không? |
| **Mailbox người nhận** | Có chịu policy khác; bên nhận thuộc tổ chức nào? |
| **Sent Items / Drafts** | Có bản nháp chứa dữ liệu dư, thư đã gửi bị lưu lại? |
| **Deleted Items / Recoverable Items** | Xóa trong UI có phải đã xóa khỏi vùng phục hồi không? |
| **Archive / journal** | Có nghĩa vụ lưu độc lập, quản lý quyền và mốc xóa riêng không? |
| **Mail gateway/quarantine** | Thư bị chặn có còn lưu nội dung, ai được xem, lưu bao lâu? |
| **Backup** | Có lịch quay vòng, quyền restore, xử lý sau phục hồi không? |
| **Thiết bị và client** | Có bản đồng bộ offline, tệp tải về, PST/mbox hoặc cache cục bộ không? |
| **CRM / ticket / search** | Có bản copy hoặc phần trích xuất với policy riêng không? |
| **Bên nhận ngoài** | Có điều kiện lưu, chuyển tiếp và xóa theo quan hệ áp dụng không? |

**Xóa một email khỏi Inbox không đồng nghĩa đã xóa tất cả bản sao.** Phải xác định nghĩa vụ, các kho có quyền quản lý và khả năng kỹ thuật; không hứa thu hồi được mọi nội dung đã gửi ra ngoài.

### 16.2. Trigger và ngoại lệ giữ lại

Ví dụ trigger có thể là:

- Ticket hỗ trợ đã đóng.
- Hợp đồng hoặc hoạt động nghiệp vụ hoàn thành.
- Hồ sơ dự án kết thúc.
- Kỳ lưu hồ sơ theo căn cứ được xác minh đã hoàn tất.

Không dùng “lần cuối người dùng mở email” làm trigger mặc định nếu việc mở lại vô tình kéo dài lưu giữ. Khi có yêu cầu bảo tồn hợp lệ (*legal hold* hoặc ngoại lệ có thẩm quyền), giữ đúng phạm vi, kiểm soát quyền, ghi ngày rà soát và điều kiện giải tỏa. Không dùng hold để giữ toàn bộ hộp thư vô thời hạn thiếu căn cứ.

### 16.3. Email bị forward không kế thừa deletion tự động

Người gửi có thể xóa một email trong mailbox của mình, nhưng thư đã forward đến người khác hoặc hệ thống khác vẫn tồn tại. Việc xử lý phải theo quyền kiểm soát thực tế, thỏa thuận và điều kiện áp dụng, có xác nhận ở nơi có trách nhiệm.

**Recall email không phải cơ chế xóa đáng tin cậy ở mọi môi trường.** Một thư đã được đọc, tải, forward hoặc chuyển tới hệ thống khác có thể không thể thu hồi đầy đủ.

## 17. Log, backup, sao chép và dữ liệu test

### 17.1. Log của hệ thống mail

Mail gateway, bộ lọc spam/DLP và hệ thống kiểm toán có thể ghi sender, recipient, subject, message ID, loại nhãn và quyết định xử lý. Một số cấu hình có thể ghi nhiều hơn, kể cả toàn bộ body hoặc attachment.

Cần xác định:

- Trường nào thật sự cần để điều tra hoặc chứng minh quyết định?
- Có cần ghi nguyên subject hay có thể dùng mã tham chiếu?
- Log có chứa danh sách Bcc hoặc địa chỉ cá nhân không?
- Ai có quyền tìm kiếm, export và đổi retention của log?
- Log có được gửi tới nhà cung cấp quan sát, SIEM hay hệ thống ticket khác?

**Không ghi nội dung nhạy cảm vào log DLP chỉ để chứng minh rằng nó từng xuất hiện.** Khi cần điều tra theo quy trình, nên liên kết tới vật chứng được kiểm soát quyền thay vì nhân bản payload vào nhiều hệ thống.

### 17.2. Sao lưu và khôi phục

Một bản backup mail có thể chứa nhiều năm lịch sử và thư của hàng nghìn người, làm tăng tác động nếu bị truy cập trái phép. Cần đánh giá theo **nội dung tích lũy, quyền giải mã, quyền restore và phạm vi bản sao**, không chỉ theo một email mẫu.

Một đợt restore phải kiểm tra trạng thái quyền, retention và những yêu cầu xử lý đã thực hiện trước đó. Dữ liệu đã hết hạn hoặc bị xóa hợp lệ không nên được phục vụ trở lại chỉ vì phục hồi ảnh chụp cũ.

Backup bất biến có thể không hỗ trợ xóa từng thư ngay; phải có chính sách quay vòng, giới hạn truy cập, ngoại lệ có căn cứ và cơ chế tái áp xử lý sau restore theo nghĩa vụ áp dụng. Không mặc định backup được miễn mọi yêu cầu xóa.

### 17.3. Môi trường thử nghiệm

Không nên tải hộp thư thật vào môi trường test, demo hoặc công cụ AI chỉ để kiểm tra bộ phân loại. Tạo **email giả lập** có cấu trúc mô phỏng tình huống: file đính kèm nhiều cấp, chuỗi reply, subject nhạy cảm, đường dẫn, Bcc, attachment không đọc được và dữ liệu định danh hư cấu.

Nếu thật sự cần dữ liệu production theo ngoại lệ hợp lệ, cần người phê duyệt, phạm vi, môi trường bảo vệ tương xứng, thời hạn, cách xóa snapshot/log và bằng chứng dọn dẹp.

## 18. Tình huống ứng dụng: hỗ trợ khách hàng và đối tác giao hàng

Giả sử hệ thống bán hàng có một mailbox hỗ trợ. Nhân viên nhận email của khách về việc giao sai đơn hàng, kèm ảnh nhãn vận chuyển và số điện thoại người nhận. Nhân viên muốn forward cho đối tác giao hàng và Cc nhóm vận hành.

### 18.1. Phân tích thành phần

| Thành phần | Dữ liệu có thể xuất hiện | Đánh giá |
|---|---|---|
| Subject | Mã đơn, tên khách nếu được viết | Chỉnh tiêu đề để không lộ thông tin dư |
| Body | Mô tả sự cố và địa chỉ giao | Chỉ giữ phần cần đối tác xử lý |
| Ảnh đính kèm | Tên, địa chỉ, số điện thoại, mã vận đơn | Kiểm tra nội dung ảnh trước khi gửi |
| Quoted history | Email cũ của khách và hỗ trợ | Không forward toàn bộ nếu không cần |
| Người nhận | Đối tác, nhóm hỗ trợ, nhóm vận hành | Kiểm tra từng bên có nhiệm vụ không |
| Data map | Mailbox hỗ trợ → đối tác; mailbox → ticket | Ghi hai điểm chia sẻ và bản sao nếu hệ thống sao lưu |
| Retention | Email, ticket, log và bản nhận của đối tác | Xác định theo mục đích và nghĩa vụ được duyệt |

Giả định impact C của thư là **Confidential** theo rubric nội bộ vì chứa dữ liệu liên hệ cá nhân. Đây là **ví dụ**, không phải nhãn bắt buộc. Có thể có tag dữ liệu cá nhân nếu thuộc phạm vi quy định liên quan.

### 18.2. Cách xử lý

1. Xác nhận đối tác có nhiệm vụ giải quyết vận đơn cụ thể.
2. Tạo email mới hoặc ticket chia sẻ tối thiểu thay vì forward nguyên chuỗi.
3. Chỉ cung cấp mã vận đơn, mô tả lỗi, trường liên hệ thật sự cần thiết.
4. Nếu dùng ảnh nhãn giao hàng, crop/redact những thông tin không cần; kiểm tra hình sau chỉnh sửa, không tin lớp che có thể gỡ.
5. Gửi qua kênh được duyệt, đúng client/địa chỉ và có yêu cầu bảo vệ phù hợp.
6. Chỉ định retention và phạm vi xử lý ở hệ thống hỗ trợ và bên nhận.
7. Ghi audit ở mức mã tham chiếu, không lưu lại ảnh/địa chỉ trong log.
8. Khi vấn đề kết thúc, thực hiện vòng đời dữ liệu theo chính sách, xử lý các bản sao thuộc trách nhiệm.

**Một email được gắn nhãn không thể thay cho quyết định chia sẻ**: ngay cả khi người gửi chọn Confidential, hệ thống vẫn phải kiểm tra người nhận, mục đích và phạm vi dữ liệu được phép.

## 19. Bài kiểm thử email classification

Một chính sách cần được kiểm thử trên **nội dung đại diện và ranh giới thực thi**, không chỉ trên ví dụ văn bản đơn giản.

| Test case | Kết quả mong đợi theo ví dụ policy |
|---|---|
| Email chỉ có thông tin công khai đã được duyệt | Không tự chặn chỉ vì gửi ngoài |
| Body thông thường, attachment chứa danh sách khách | Nhãn và quyết định phản ánh attachment |
| Subject chứa định danh nhạy cảm, body rỗng | Phát hiện nhạy cảm từ subject khi khả năng quét cho phép |
| Reply-all có quoted history Confidential | Không tự hạ mức theo nội dung trả lời ngắn |
| Attachment ZIP không đọc được | Trạng thái chưa xác minh, áp quy trình hold/review |
| Ảnh chụp chứa địa chỉ cá nhân | Phát hiện nếu OCR hỗ trợ; nêu giới hạn khi không thể đọc |
| Link mở cho mọi người đến dữ liệu Restricted | Đánh giá quyền link; không coi URL đơn thuần là dữ liệu Public |
| Người nhận là group có thành viên ngoài | Kiểm tra phạm vi người nhận thực tế hoặc yêu cầu rà soát |
| Bcc người nhận ngoài | Không bỏ qua quyết định chia sẻ chỉ vì người nhận ẩn |
| Nhãn Internal nhưng body có bí mật truy cập | Chặn hoặc chuyển xử lý theo policy về secrets |
| Tệp dữ liệu giả lập giống số định danh | Ghi nhận false positive và cải thiện phát hiện có kiểm soát |
| Người gửi có ngoại lệ đã hết hạn | Không cho bypass chính sách |
| Email đưa vào CRM/ticket | Nội dung, nhãn và retention ở bản sao được quản trị |
| Restore mailbox từ bản sao cũ | Kiểm tra và tái áp trạng thái xóa/quyền khi cần |

### 19.1. Các chỉ số cần theo dõi

| Chỉ số | Giá trị quản trị |
|---|---|
| Tỷ lệ thư được phân loại theo phạm vi đã xác định | Cho biết mức bao phủ chính sách, không tự nói về độ chính xác |
| False positive / false negative trên tập đã được duyệt | Phát hiện quy tắc gây cản trở hoặc bỏ sót |
| Tỷ lệ attachment không thể phân tích | Đo vùng mù kỹ thuật |
| Số lần chặn gửi nhầm bên nhận | Phát hiện nguy cơ chia sẻ ngoài mục đích |
| Tỷ lệ ngoại lệ quá hạn | Ngăn bypass tích lũy |
| Thời gian xử lý trường hợp cần rà soát | Đảm bảo có quy trình thay vì treo vô hạn |
| Tỷ lệ luồng downstream có mapping retention | Bao phủ ticket, archive, log, backup và SaaS |
| Số lần thay đổi policy cần retest | Đảm bảo classifier không lỗi sau cập nhật |

Không đo thành công bằng cách **càng chặn nhiều email càng tốt**. Hệ thống phải giảm chia sẻ trái phép nhưng cũng cần cho phép hoạt động hợp lệ đúng mục đích và ghi lại lý do quyết định.

## 20. Quản trị thay đổi và trách nhiệm

Các vai trò tham gia:

- **Data owner:** xác định dữ liệu nào được dùng và chia sẻ để phục vụ nhiệm vụ nghiệp vụ; tham gia phê duyệt nhãn và mục đích.
- **Data steward:** chuẩn hóa loại thông tin, tag, metadata, catalog và luồng email sang hệ thống khác.
- **Data custodian/Mail platform:** triển khai cấu hình label, mail gateway, quyền mailbox, archive, retention, backup, log và kỹ thuật xử lý yêu cầu xóa.
- **Security:** xây tiêu chí C/I/A, mẫu phát hiện, chính sách DLP, rà soát ngoại lệ và giám sát.
- **Privacy/Legal:** xác minh điều kiện xử lý dữ liệu cá nhân, hạn chế chia sẻ, hold và nghĩa vụ áp dụng.
- **Người dùng:** kiểm tra người nhận, mục đích, nội dung gửi; không cố ý né chính sách hoặc sao chép dữ liệu sang kênh ngoài kiểm soát.
- **Nhà cung cấp:** thực thi nghĩa vụ và biện pháp đã thỏa thuận trong phạm vi dịch vụ xử lý.

### 20.1. Các tình huống bắt buộc rà soát

- Có loại dữ liệu mới trong email hoặc tệp đính kèm.
- Thêm công cụ tự động tóm tắt, dịch hoặc phân tích email bằng AI.
- Email được đồng bộ sang CRM, ticket, search, SIEM hoặc kho dữ liệu mới.
- Thêm một nhà cung cấp, thay vùng lưu hoặc chuyển tiếp đến bên thứ ba.
- Thay đổi quy tắc label, classifier, phiên bản chính sách hoặc khối lượng dữ liệu.
- Mail client mới làm mất nhãn hay không hỗ trợ quyền hạn chế.
- Thay đổi retention, archive, legal hold hoặc cơ chế backup.
- Phát hiện dữ liệu nhạy cảm trong logs hoặc bản export.
- Sự cố gửi nhầm, forward ngoài dự kiến hoặc phát hiện link công khai.

Mỗi thay đổi cần đánh giá lại phạm vi, kiểm thử và cập nhật data map. Một chính sách email tốt phải có **người chịu trách nhiệm, phiên bản, ngày hiệu lực, bằng chứng và cơ chế xử lý sai lệch**.

## 21. Xử lý sự cố chia sẻ email sai

Nếu một email Confidential hoặc Restricted được gửi nhầm, ưu tiên **ngăn tiếp tục lan truyền và kích hoạt quy trình sự cố**, không chỉ xóa thư tại mailbox người gửi.

Quy trình minh họa:

1. **Ghi nhận và phân loại sự cố:** xác định nhãn, nội dung, số người bị ảnh hưởng, bên nhận và kênh.
2. **Ngăn tiếp tục chia sẻ:** dừng forward/job tự động liên quan, thu hồi link khi có thể, kiểm tra quyền.
3. **Khoanh vùng bản sao:** xem nơi gửi, mailbox nhận, CRM, ticket, archive, log và các hệ thống downstream được biết đến.
4. **Phối hợp bên nhận:** yêu cầu hạn chế sử dụng/chia sẻ, xử lý nội dung theo quy trình và nghĩa vụ áp dụng.
5. **Bảo toàn bằng chứng cần thiết:** log tham chiếu, thời điểm, người nhận, policy version; hạn chế nhân bản dữ liệu trong báo cáo.
6. **Đánh giá nghĩa vụ:** nhóm có thẩm quyền xác định yêu cầu thông báo, đối tượng bị ảnh hưởng và bước pháp lý phù hợp.
7. **Khắc phục nguyên nhân:** sai nhóm nhận, metadata cũ, allowlist thiếu, DLP bỏ sót, hướng dẫn người dùng không rõ.
8. **Kiểm tra sau sự cố:** xác nhận quyền đã thu hồi, bản sao được xử lý theo phạm vi, cập nhật classifier và test case.

Không hứa “đã thu hồi hoàn toàn” nếu email đã được chuyển sang môi trường bên ngoài hoặc người nhận đã tạo bản sao. Báo cáo phải phân biệt **việc đã xác minh**, **phần phụ thuộc đối tác** và **ngoại lệ/công việc còn mở**.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ xem subject để gắn nhãn | Bỏ sót attachment và quoted history | Phân tích toàn bộ thành phần trong phạm vi có quyền |
| Có chữ “confidential” trong chữ ký thì mặc định an toàn | Disclaimer không giới hạn người nhận | Áp quyền và kiểm soát thực tế |
| Nội bộ thì luôn Internal | Bỏ qua dữ liệu khách hàng/bí mật trong email công việc | Phân loại theo nội dung và tác động |
| Mọi dữ liệu cá nhân đều cùng mức Critical | Không đánh giá C/I/A theo bối cảnh | Giữ tag nghĩa vụ riêng và dùng rubric tác động |
| Email đã dùng TLS nên cho gửi mọi nơi | Không kiểm soát người nhận, lưu tại đích | Kiểm tra mục đích, kênh và quyền |
| Bcc thay cho kiểm soát bảo mật | Người nhận vẫn có nội dung và có thể forward | Giảm danh sách nhận, không dùng Bcc để hợp thức hóa chia sẻ |
| DLP không thấy vấn đề thì cho là Public | False negative, file không đọc được, ảnh/link | Xử lý unknown, human review và kiểm thử phạm vi |
| Gắn nhãn trên mail client nhưng API khác mất nhãn | Downstream không thực thi policy | Kiểm thử xuyên hệ thống, metadata và quyền |
| Chỉ masking trong giao diện đọc email | Attachment và nội dung gốc vẫn tồn tại | Giảm trường trước khi gửi, quản lý bản gốc |
| Dùng link mở rộng cho mọi người | Truy cập quá phạm vi ngay cả khi không đính kèm | Link với người nhận xác định, hạn và quyền phù hợp |
| Xóa Inbox là hoàn tất xóa | Archive, backup, người nhận và thiết bị còn bản sao | Lập data map và theo dõi xử lý ở các kho |
| Giữ mọi email mãi vì sợ mất bằng chứng | Tăng lượng dữ liệu và rủi ro tích lũy | Retention theo mục đích/nghĩa vụ, giữ phần cần |
| Copy mailbox thật để test classifier | Phát tán dữ liệu vào môi trường yếu | Synthetic mail và ngoại lệ có kiểm soát |
| Lưu nguyên body vào log DLP | Công cụ phòng vệ tạo bản sao nhạy cảm | Audit metadata và bảo vệ vật chứng riêng |
| Cho bypass DLP không hạn dùng | Ngoại lệ trở thành lỗ hổng lâu dài | Phê duyệt có phạm vi và thời hạn |
| “Recall email” là xóa được mọi bản | Kết luận sai sau khi thư đã được nhận/chuyển tiếp | Phân biệt thu hồi khả dụng và bản sao tại đích |

## 23. Bài tập tình huống

### Tình huống A — Chủ đề thông thường, attachment nhạy cảm

Một email có subject “Xin ý kiến cuộc họp”, body chỉ có một câu, nhưng đính kèm file Excel chứa danh sách nhiều khách hàng và địa chỉ.

**Câu hỏi:** Classification nên dựa vào đâu? Có thể gửi cho cả phòng ban không?

**Gợi ý:** Đánh giá nội dung file, số lượng người liên quan, khả năng liên kết và mục đích. Mức của thông điệp phải phản ánh attachment theo quy tắc được duyệt. Chỉ những người thực sự cần dữ liệu mới được nhận; cân nhắc chuyển qua kho có quyền thay vì email toàn bộ file.

### Tình huống B — Forward chứa lịch sử cũ

Một nhân viên forward câu trả lời về tiến độ dự án cho đối tác. Chuỗi quoted history chứa bình luận nội bộ về tài chính và chiến lược.

**Câu hỏi:** Cần xử lý gì trước khi gửi?

**Gợi ý:** Không gửi nguyên thread nếu không cần; tách thông tin phục vụ đối tác, kiểm tra attachment, người nhận và nhãn của đầu ra. Việc nội dung mới không nhạy cảm không làm lịch sử cũ hết nhạy cảm.

### Tình huống C — DLP không đọc được ZIP

Mail gateway quét được body nhưng không đọc được ZIP mã hóa. Người gửi chọn Public và yêu cầu gửi ra ngoài gấp.

**Câu hỏi:** Có thể xem là an toàn vì không tìm thấy thông tin nhạy cảm không?

**Gợi ý:** Không. Phân biệt “không phát hiện” với “không kiểm tra được”. Áp quy trình hold/review hoặc kênh được duyệt dựa trên rủi ro, có người xác nhận nội dung và mục đích.

### Tình huống D — Link thay attachment

Nhân viên thay tệp hồ sơ khách hàng bằng link. Link đặt quyền “bất kỳ ai có link đều xem được”, không cần đăng nhập.

**Câu hỏi:** Việc thay file bằng link đã giảm rủi ro chưa?

**Gợi ý:** Chưa chắc; có thể mở rộng người truy cập. Phải giới hạn theo danh tính, scope, thời hạn, quyền tải và audit. Link có quyền rộng không phải biện pháp thay cho phân loại.

### Tình huống E — Email bị sao vào CRM

Một khách hàng gửi email phản ánh dịch vụ kèm giấy tờ cá nhân. Hệ thống tự đồng bộ toàn bộ email và attachment sang CRM, search và công cụ tóm tắt bên ngoài.

**Câu hỏi:** Những điểm chia sẻ nào cần kiểm kê và xem xét?

**Gợi ý:** Mailbox → CRM, CRM → search, CRM/email → công cụ tóm tắt cùng log, backup của từng hệ thống. Đánh giá mục đích, trường cần thiết, nhà cung cấp, khả năng xóa, quyền và retention riêng; không coi nhãn mailbox bảo vệ được mọi bản sao.

### Tình huống F — Bcc danh sách khách

Nhân viên gửi thông báo đến nhiều khách bằng Bcc và cho rằng như vậy không có yêu cầu xử lý dữ liệu cá nhân.

**Câu hỏi:** Cách hiểu đó đúng không?

**Gợi ý:** Không. Bcc chỉ ảnh hưởng cách hiển thị danh sách nhận trong nhiều trường hợp; tổ chức vẫn xử lý địa chỉ email và gửi nội dung đến nhiều người. Cần đánh giá mục đích, cơ sở/điều kiện áp dụng, phương thức gửi, log và quyền người nhận.

### Tình huống G — Thư đã xóa nhưng archive còn

Người dùng xóa một email chứa thông tin cá nhân khỏi Inbox. Hệ thống archive giữ thư theo chính sách và bản backup cũ vẫn còn dữ liệu.

**Câu hỏi:** Có thể báo “đã xóa hoàn toàn” không?

**Gợi ý:** Không nếu chưa xác minh các kho. Cần xem retention/hold hợp lệ, phạm vi xóa trong mailbox và archive, backup rotation, quyền restore và bản sao ngoài tổ chức. Báo rõ phần đã xử lý và phần còn phụ thuộc.

### Tình huống H — Phân loại tự động sai

Một email test có chuỗi giả giống số định danh bị chặn, trong khi một email đính kèm screenshot chứa thông tin thật lại được phép gửi.

**Câu hỏi:** Phải cải thiện hệ thống thế nào?

**Gợi ý:** Thu thập bộ test giả lập và case đã được kiểm soát, phân tích false positive/false negative, cải thiện cách phát hiện, OCR khi phù hợp, xử lý unknown và quy trình human review. Không gửi dữ liệu thật sang công cụ ngoài chỉ để cải thiện bộ phát hiện.

## 24. Checklist triển khai email classification

- [ ] Có định nghĩa nhãn nội bộ và rubric C/I/A phù hợp với email.
- [ ] Gắn tag nghĩa vụ theo điều kiện áp dụng thay vì thay thế nhãn bằng một từ “regulated”.
- [ ] Hệ thống biết những thành phần nào được phân tích: subject, body, thread, attachment, link và metadata.
- [ ] Có cách xử lý file không thể đọc, link không thể xác minh, tệp nén và nội dung ảnh.
- [ ] Người gửi và hệ thống phân quyền được kiểm tra theo mục đích và bên nhận thực tế.
- [ ] Có quy tắc nhãn thành phần và nhãn tổng thể được phê duyệt.
- [ ] Email chuyển tiếp, reply-all và danh sách phân phối được xem là tình huống chia sẻ.
- [ ] Có cơ chế minimization: giảm trường, hàng, lịch sử, attachment và người nhận.
- [ ] Không dùng Bcc, TLS hoặc disclaimer để thay thế kiểm soát quyền/mục đích.
- [ ] Có chính sách DLP, cảnh báo/chặn/review phù hợp với mức hậu quả.
- [ ] Trường hợp không chắc chắn không bị tự đánh dấu an toàn.
- [ ] Có kiểm thử false positive, false negative và định dạng attachment.
- [ ] Có audit tối thiểu, không ghi nguyên body hay token nếu không cần.
- [ ] Data map bao phủ mailbox, mail gateway, client, CRM, ticket, archive, log, backup và bên ngoài.
- [ ] Có retention theo mục đích/nghĩa vụ và các trigger có căn cứ.
- [ ] Có quy trình xử lý legal hold, yêu cầu xóa và kiểm tra sau restore.
- [ ] Dữ liệu test classifier ưu tiên email giả lập; ngoại lệ production có kiểm soát.
- [ ] Có người chịu trách nhiệm, phiên bản policy, lịch rà soát và quy trình xử lý sự cố.
- [ ] Việc thêm công cụ AI, đối tác hoặc hệ thống lưu mới kích hoạt đánh giá lại.
- [ ] Đã kiểm chứng cấu hình thực tế thay vì chỉ có nhãn trong giao diện.

---

**Điểm cần ghi nhớ:** **Email classification** phải xem email như một **tập hợp nội dung và các điểm chia sẻ**, không chỉ là subject hay một nhãn trên thanh công cụ. Cần đánh giá body, quoted history, attachment, link, người nhận và metadata; gắn mức tác động và nghĩa vụ theo bối cảnh, giới hạn dữ liệu theo mục đích, dùng các kiểm soát truy cập/DLP/mã hóa phù hợp và theo dõi bản sao ở mailbox, log, archive, backup, thiết bị, CRM, ticket và bên thứ ba. Một quyết định phân loại chỉ có giá trị khi nó dẫn tới **quy tắc xử lý thực thi được và có bằng chứng kiểm chứng trong toàn bộ vòng đời email**.
