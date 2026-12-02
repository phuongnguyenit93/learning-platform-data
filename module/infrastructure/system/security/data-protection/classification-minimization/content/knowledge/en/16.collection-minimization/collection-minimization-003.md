# Form field tối thiểu – Thiết kế biểu mẫu chỉ thu thập dữ liệu thật sự cần thiết

**Form field tối thiểu (minimal form fields)** là cách thiết kế biểu mẫu sao cho **mỗi trường được yêu cầu, hiển thị, nhận và lưu đều có mục đích rõ ràng, cần thiết cho thao tác hiện tại và chỉ lấy độ chi tiết đủ để hoàn thành mục đích đó**. Đây là một biện pháp thực hành của **data minimization tại thời điểm thu thập**: giảm dữ liệu ngay từ đầu thay vì thu thập nhiều rồi hy vọng có thể xóa, masking hoặc phân quyền sau.

Ví dụ, chức năng “Thông báo đơn giao chậm” của một nền tảng thương mại điện tử chỉ cần biết đơn nào đang gặp vấn đề và cách phản hồi phù hợp. Nếu người mua đã đăng nhập và tài khoản gắn với đơn hàng, biểu mẫu thường **không cần yêu cầu nhập lại họ tên, email, số điện thoại, địa chỉ nhà hoặc ảnh giấy tờ**. Những dữ liệu này có thể tồn tại trong hệ thống khác cho mục đích giao nhận hay xác minh; chúng không tự động trở thành trường cần thu thập trong mọi form.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thiết kế form tối thiểu nối trực tiếp việc **kiểm kê trường dữ liệu, gắn nhãn nhạy cảm, xác định mục đích sử dụng và giới hạn chia sẻ** với masking, quyền truy cập, retention/xóa và bảo vệ log, cache, file xuất, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Nguyên tắc trọng tâm:** không hỏi trường dữ liệu chỉ vì “có thể sẽ cần sau này”, vì một hệ thống khác đang lưu trường đó, hoặc vì biểu mẫu mẫu có sẵn trường đó. Mỗi trường phải vượt qua phép kiểm tra **cần thiết – phù hợp mục đích – đủ chi tiết – đúng thời điểm – đúng người nhận**.

## 1. Tối thiểu hóa form giải quyết những rủi ro nào?

Biểu mẫu là nơi dữ liệu được đưa vào hệ thống lần đầu hoặc được sao chép từ nguồn khác. Một trường không cần thiết tạo ra nhiều hệ quả:

| Hệ quả | Ví dụ | Vấn đề phát sinh |
| --- | --- | --- |
| **Thu thập dư** | Hỏi ngày sinh trong form đăng ký nhận trạng thái giao hàng | Không chứng minh được sự cần thiết cho mục đích hiện tại. |
| **Mở rộng bề mặt lộ dữ liệu** | Hỏi cả email và điện thoại khi chỉ gửi phản hồi trong ứng dụng | Thêm thông tin nhạy cảm cần phân quyền, mã hóa và kiểm soát export. |
| **Trùng dữ liệu và lỗi cập nhật** | Nhập lại địa chỉ trong nhiều form không có SoR rõ | Các bản sao có thể khác nhau hoặc tồn tại sau khi người dùng sửa thông tin. |
| **Chia sẻ ngoài mục đích** | Form bảo hành thu số người nhận hộ rồi đẩy sang marketing | Thông tin được dùng ngoài lý do thu thập ban đầu. |
| **Retention phức tạp** | Tài liệu định danh được tải lên dù không phục vụ nghiệp vụ | Phải bảo vệ, kiểm kê, xử lý yêu cầu xóa và backup không cần thiết. |
| **Gây khó cho người dùng** | Form hỗ trợ yêu cầu 15 trường bắt buộc dù chỉ cần mã đơn và mô tả lỗi | Tăng lỗi nhập và khiến người dùng tìm cách điền giá trị giả. |
| **Rủi ro dữ liệu tự do** | Trường “Ghi chú thêm” không có hướng dẫn, người dùng dán mật khẩu hoặc token | Hệ thống nhận dữ liệu đặc biệt nhạy cảm ngoài dự kiến. |

**Tối thiểu hóa không có nghĩa luôn ít trường nhất về mặt số lượng.** Một form cần thu thập thêm một trường để bảo đảm đúng người nhận, xác minh quyền hoặc phòng ngừa gửi dữ liệu sai địa chỉ có thể hợp lý nếu mục đích và rủi ro được đánh giá. Tiêu chí là **ít dữ liệu nhất vẫn đủ an toàn và hoàn thành mục đích**, không phải một cuộc thi giảm số ô nhập.

## 2. Form field tối thiểu khác optional field, masking và retention

Một biểu mẫu có ít trường bắt buộc chưa chắc đã tối thiểu nếu các trường tùy chọn vẫn thu thập quá nhiều dữ liệu hoặc frontend tự gửi dữ liệu ẩn.

| Khái niệm | Câu hỏi | Ví dụ | Điều không thể thay thế |
| --- | --- | --- | --- |
| **Collection minimization** | Có cần nhận trường này cho tác vụ hiện tại không? | Bỏ trường ngày sinh khỏi form yêu cầu hỗ trợ thông thường | Không thể thay bằng việc chỉ đổi trường thành optional. |
| **Required/optional** | Người dùng bắt buộc hay có thể bỏ qua trường? | Email phản hồi chỉ bắt buộc nếu chọn kênh email | Optional vẫn phải có mục đích và giới hạn dùng. |
| **Conditional collection** | Chỉ thu thập khi một điều kiện nghiệp vụ xảy ra? | Hỏi địa chỉ nhận mới khi cần gửi lại hàng | Không nên hiện mọi trường ngay từ đầu. |
| **Progressive disclosure/collection** | Khi nào mới cần yêu cầu thông tin? | Chỉ xin số điện thoại khi chọn giao nhận cần gọi | Không lấy dữ liệu trước rồi ẩn trường đi. |
| **Masking** | Khi hiển thị, cần lộ bao nhiêu ký tự? | Hiển thị c***@example.test | Dữ liệu đầy đủ vẫn đã được thu thập và lưu ở nguồn. |
| **Redaction/anonymization** | Có thể loại hoặc biến đổi dữ liệu đã có? | Bỏ email khỏi bản báo cáo | Không biện minh cho thu thập thừa từ đầu. |
| **Retention** | Được giữ dữ liệu bao lâu và khi nào xóa? | Xóa bản nháp hoặc file tạm khi hết mục đích | Không biến việc thu thập không cần thiết thành hợp lý. |

**Ẩn một field bằng CSS không phải là tối thiểu hóa.** Giá trị vẫn có thể nằm trong DOM, được trình duyệt tự điền, được gửi trong request hoặc bị SDK thu thập. **Chỉ đánh dấu optional** cũng không đủ nếu hệ thống mặc định điền, đọc hoặc lưu giá trị mà người dùng không cần cung cấp.

## 3. Bắt đầu từ mục đích và bước nghiệp vụ, không từ database schema

Một cách thiết kế sai thường gặp là tạo form bằng cách liệt kê toàn bộ cột của bảng customer rồi quyết định trường nào được đánh dấu required. Cách đúng hơn là **phác thảo từng tác vụ của người dùng trước**, rồi chọn thông tin tối thiểu để hoàn thành tác vụ.

### Quy trình đặt câu hỏi

1. **Tác vụ là gì?** Người dùng đang đăng ký tài khoản, gửi yêu cầu hỗ trợ, giao hàng, nhận hóa đơn hay khôi phục quyền truy cập?
2. **Kết quả nào phải đạt?** Tạo ticket, xác nhận đơn, trả lời một tin nhắn, hoặc chuyển phát một kiện hàng.
3. **Những quyết định nào cần dữ liệu?** Ví dụ cần xác định đúng đơn, kênh phản hồi và điều kiện giao nhận.
4. **Có nguồn dữ liệu đáng tin cậy sẵn có không?** Nếu người dùng đã đăng nhập, có thể dùng accountRef và kiểm tra quyền với đơn thay vì yêu cầu nhập lại email?
5. **Có lựa chọn ít nhạy cảm hơn không?** Mã tham chiếu thay cho email đầy đủ, tỉnh/thành thay cho địa chỉ chi tiết, trạng thái xác minh thay cho ảnh giấy tờ.
6. **Cần độ chính xác nào?** Báo cáo theo vùng không cần số nhà; giao hàng tận nơi lại có thể cần địa chỉ đầy đủ.
7. **Có thật sự cần trường ngay lúc này?** Nếu chỉ một số người dùng cần yêu cầu giao lại, hãy hỏi thông tin liên quan khi nhánh đó được chọn.
8. **Ai sẽ đọc và trong bao lâu?** Không chấp nhận trường mới nếu chưa xác định người nhận, quyền, retention và đường xóa.

Nếu không có lời giải thích cụ thể cho một trường, nên **loại bỏ hoặc hoãn thu thập** cho đến khi có use case được phê duyệt.

### Ví dụ so sánh theo mục đích

| Form/tác vụ | Dữ liệu thường cần | Dữ liệu thường không cần ở bước này |
| --- | --- | --- |
| **Gửi ticket khi đã đăng nhập** | Mã đơn hoặc chủ đề, loại vấn đề, nội dung tối thiểu, kênh trả lời phù hợp | Ngày sinh, địa chỉ nhà, ảnh giấy tờ, mọi số điện thoại cũ |
| **Đăng ký nhận email thông tin** | Email cần nhận và thông tin lựa chọn liên quan đến loại thông báo | Địa chỉ giao hàng, mã định danh chính thức, hồ sơ mua hàng |
| **Xem giá vận chuyển ước tính** | Khu vực đi/đến đủ để tính giá, loại kiện hàng | Tên người nhận và số nhà khi chưa tạo đơn |
| **Đặt giao hàng vật lý** | Tên/địa chỉ người nhận và kênh liên lạc nếu thực sự cần cho giao nhận | Thông tin không liên quan như giới tính hoặc liên hệ khẩn cấp |
| **Báo cáo số ticket theo tháng** | Kỳ, loại ticket và số lượng | Email, số điện thoại, nội dung ticket đầy đủ |
| **Khôi phục tài khoản** | Định danh kênh khôi phục hoặc phương thức đã đăng ký theo chính sách | Bắt người dùng cung cấp hàng loạt thông tin cá nhân chỉ để đối chiếu yếu |

Các ví dụ là **hướng thiết kế**, không phải khẳng định mọi hệ thống đều có cùng yêu cầu. Các thông tin cần để phòng gian lận, nghĩa vụ riêng hoặc xác minh có thể khác theo bối cảnh; khi đó phải giải thích và giới hạn rõ.

## 4. Field inventory: mỗi trường phải có hồ sơ quyết định

Trước khi triển khai form, nên lập **field inventory** để rà soát mức cần thiết, độ nhạy cảm và tác động vận hành.

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| **fieldId / API property** | Trường có định danh ổn định, không nhập nhằng với trường khác? |
| **Business purpose** | Trường phục vụ tác vụ cụ thể nào, purposeRef nào đã được duyệt? |
| **Necessity justification** | Vì sao không thể hoàn thành mục đích bằng dữ liệu ít hơn hoặc từ nguồn đã có? |
| **Collection trigger** | Cần ngay, chỉ khi chọn nhánh, hay khi phát sinh tình huống đặc biệt? |
| **Required rule** | Bắt buộc với ai, trong điều kiện nào, có lựa chọn khác phù hợp không? |
| **Data category & sensitivity** | CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, tài liệu tự do, mức nhạy cảm theo ngữ cảnh? |
| **Precision / granularity** | Cần thành phố, địa chỉ đầy đủ, ngày, tháng/năm hay trạng thái boolean? |
| **Source of record** | Form có tạo SoR mới hay chỉ tham chiếu giá trị từ SoR hiện có? |
| **Recipients & access** | Service nào, người nào, nhà cung cấp nào nhận dữ liệu? |
| **Storage & retention** | Lưu ở đâu, bắt đầu tính hạn từ sự kiện nào, có bản sao nào? |
| **Validation & misuse risks** | Phép kiểm tra cần thiết và nguy cơ người dùng nhập dữ liệu ngoài dự kiến? |
| **Owner & review status** | Ai duyệt trường, ai chịu trách nhiệm sửa khi mục đích thay đổi? |

Ví dụ bảng quyết định cho form “Báo giao hàng chậm” khi người dùng đã đăng nhập:

| Field đề xuất | Quyết định | Lý do |
| --- | --- | --- |
| orderRef | **Cần** | Xác định đúng đơn; kiểm tra quyền với accountRef ở backend. |
| issueType | **Cần** | Phân luồng loại vấn đề; chỉ cho chọn từ tập mã định nghĩa. |
| detail | **Có điều kiện/giới hạn** | Chỉ yêu cầu mô tả khi mã lỗi chưa đủ; hướng dẫn không nhập bí mật. |
| replyChannel | **Có thể cần** | Chỉ khi người dùng chọn phản hồi ngoài ứng dụng. |
| contactEmail | **Không mặc định thu** | Có thể resolve qua SoR sau khi kiểm tra quyền và purpose. |
| mobilePhone | **Không mặc định thu** | Không cần nếu phản hồi qua ứng dụng/email. |
| homeAddress | **Bỏ** | Không phục vụ việc tạo ticket báo trễ thông thường. |
| identityDocument | **Bỏ** | Không có lý do thu thập cho tác vụ này. |
| emergencyContact | **Bỏ** | Dữ liệu người thứ ba không liên quan. |

Quyết định này phải được thay đổi có kiểm soát nếu thêm nghiệp vụ mới. Ví dụ nhánh **giao lại** có thể cần xác nhận địa chỉ giao hàng, nhưng không vì thế mà form tạo ticket thông thường phải lấy địa chỉ mọi người.

## 5. Phép kiểm tra tính cần thiết (necessity test) cho từng field

Không đủ để tuyên bố “dữ liệu hữu ích cho trải nghiệm”. Cần đánh giá **tính cần thiết tương ứng với mục đích đã xác định**, giải pháp thay thế ít dữ liệu hơn và hậu quả khi bỏ trường.

Một bộ câu hỏi thực dụng:

1. **Nếu bỏ trường này, tác vụ có thực hiện được không?** Nếu có, cần lý do mạnh hơn để giữ.
2. **Có thể dùng dữ liệu suy ra từ trạng thái giao dịch hoặc tham chiếu không?** Ví dụ dùng orderRef thay cho nhập lại email và địa chỉ.
3. **Có thể thu ở độ chi tiết thấp hơn không?** Độ tuổi thay vì ngày sinh đầy đủ; tỉnh/thành thay vì địa chỉ nhà, nếu phù hợp.
4. **Có thể hỏi sau không?** Chỉ xin số điện thoại khi người dùng chọn gọi lại.
5. **Giá trị có cần lưu không?** Một giá trị có thể chỉ cần kiểm tra tại thời điểm xử lý, không nhất thiết lưu nguyên bản.
6. **Trường có tạo nhu cầu xử lý phát sinh không?** Chỉ vì form nhận ảnh giấy tờ mà phải mở rộng pipeline virus scan, storage, OCR và quy trình xóa.
7. **Có ảnh hưởng đến người thứ ba không?** Thông tin của người nhận hộ hoặc liên hệ khẩn cấp cần xem xét riêng.
8. **Có thể bảo vệ người dùng bằng lựa chọn ít dữ liệu hơn?** Ví dụ xác minh quyền qua phiên đã đăng nhập và hành động trong ứng dụng thay vì tập hợp câu hỏi bảo mật tĩnh.

**Đầu ra của necessity test** không chỉ là keep/remove. Có thể là **KEEP**, **REMOVE**, **CONDITIONAL**, **DERIVE_FROM_TRUSTED_SOURCE**, **REDUCE_PRECISION**, **PROCESS_WITHOUT_PERSISTING**, hoặc **PENDING_REVIEW** khi chưa đủ cơ sở. Với mỗi kết luận cần nêu owner và reason.

Không nên dùng một tỷ lệ cố định như “mỗi form tối đa năm trường”: tác vụ và bối cảnh khác nhau, nên ngưỡng số trường không thể thay cho phân tích mục đích.

## 6. Progressive collection và biểu mẫu theo điều kiện

**Progressive collection** thu thập đúng thông tin ở thời điểm thực sự cần thay vì gom tất cả vào bước đầu. **Conditional collection** chỉ mở trường khi người dùng đi vào một nhánh có căn cứ nghiệp vụ.

~~~mermaid
flowchart TD
    A["Người dùng đã đăng nhập chọn Báo vấn đề đơn hàng"] --> B["Chọn orderRef và loại vấn đề"]
    B --> C{"Loại vấn đề?"}
    C -->|Giao hàng chậm| D["Tạo ticket và phản hồi trong ứng dụng"]
    C -->|Muốn giao lại| E["Kiểm tra thông tin giao hiện có qua SoR"]
    E --> F{"Có cần cập nhật địa chỉ cho lần giao mới?"}
    F -->|Không| G["Xác nhận địa chỉ đang áp dụng"]
    F -->|Có| H["Chỉ hỏi trường địa chỉ cần thay đổi"]
    C -->|Muốn được gọi lại| I["Kiểm tra kênh điện thoại được phép"]
    I --> J{"Có cần số mới?"}
    J -->|Có| K["Hỏi số mới và xác minh khi cần"]
    J -->|Không| L["Dùng tham chiếu kênh đã có"]
    D --> M["Lưu payload tối thiểu theo purpose"]
    G --> M
    H --> M
    K --> M
    L --> M
~~~

### Những điểm cần tránh khi triển khai

- Không tải sẵn giá trị nhạy cảm của tất cả nhánh vào trình duyệt rồi chỉ ẩn bằng giao diện.
- Không dùng biểu mẫu nhiều bước như lý do để lưu **toàn bộ bản nháp thô** ở mỗi lần nhấn Next.
- Không yêu cầu người dùng cung cấp số điện thoại “dự phòng” nếu không có tình huống sử dụng rõ ràng.
- Nếu giá trị đã có từ SoR, có thể **hiển thị bản masking hoặc trạng thái** để người dùng chọn, thay vì trả nguyên bản cho mọi màn hình.
- Không thu một thông tin nhạy cảm từ người dùng trước khi xác định liệu tác vụ đó có thực sự được phép thực hiện hay không.
- Khi người dùng hủy quy trình, phải có chính sách cleanup đối với form draft, upload tạm, pre-signed URL và session cache.

Việc hoãn thu thập là hữu ích nếu **không làm thiếu thông tin cần bảo vệ an toàn**. Ví dụ cần xác minh đúng người nhận ở bước giao dữ liệu nhạy cảm thì phải thực hiện kiểm tra tại thời điểm phù hợp, không bỏ qua chỉ để giảm field.

## 7. Required, optional và default value phải có ý nghĩa

Một trường được đánh dấu **required** nên phản ánh điều kiện nghiệp vụ thật, không phải sự thuận tiện của schema database. Trường **optional** cũng cần mục đích và cách xử lý rõ, không được tự động thu chỉ vì có thể làm phân tích sau này.

### Required theo bối cảnh

| Tình huống | Ví dụ required hợp lý | Ví dụ required không phù hợp |
| --- | --- | --- |
| Nhận thông báo qua email | Email/kênh đã xác minh nếu chưa có SoR phù hợp | Số điện thoại và ngày sinh. |
| Giao hàng vật lý | Địa chỉ đủ chi tiết để giao | Mạng xã hội, sở thích mua sắm. |
| Đăng ký tài khoản chỉ dùng trong ứng dụng | Thuộc tính cần tạo danh tính/tài khoản theo thiết kế | Địa chỉ nhà ngay khi đăng ký nếu chưa có giao hàng. |
| Gửi ticket khi đã đăng nhập | Loại vấn đề và tham chiếu đơn/ticket khi cần | Nhập lại thông tin tài khoản backend đã xác thực. |

**Default values** cần được kiểm tra vì chúng có thể làm hệ thống thu thập hoặc sử dụng thông tin ngoài dự định. Ví dụ mặc định bật một lựa chọn liên lạc khác mục đích không thể được coi là bằng chứng hợp lệ cho mọi yêu cầu; quy tắc phụ thuộc chính sách và khuôn khổ áp dụng.

Một form không nên khiến việc bỏ qua trường optional trở nên khó hơn việc điền, hoặc dùng ngôn ngữ gây nhầm lẫn để người dùng cung cấp dữ liệu không cần thiết.

## 8. Chọn độ chi tiết dữ liệu vừa đủ

Không phải cứ có nhu cầu dùng một **loại dữ liệu** thì cần thu thập **độ chi tiết cao nhất** của loại đó.

| Nhu cầu | Dữ liệu thường đủ | Dữ liệu có thể dư thừa |
| --- | --- | --- |
| Phân nhóm đơn theo khu vực | Thành phố/khu vực | Tên đường, số nhà, tọa độ chính xác |
| Kiểm tra đủ tuổi theo điều kiện cụ thể | Kết quả xác minh đủ điều kiện hoặc khoảng tuổi khi phù hợp | Lưu bản sao giấy tờ và ngày sinh đầy đủ nếu không cần |
| Gửi thông báo qua ứng dụng | accountRef/notificationRef | Email và điện thoại ở từng request |
| Xác định kênh được chọn | contactPointRef + channel | Trả toàn bộ số điện thoại/email cho frontend |
| Thống kê lỗi giao nhận | Mã lỗi, số lượng, kỳ | Tên người nhận, địa chỉ đầy đủ, nội dung ticket |
| Đối soát tài khoản đã xác minh | Verification state và nguồn/hiệu lực | Lưu lại mật khẩu hoặc mã OTP đã dùng |

**Băm hoặc token hóa không tự động làm giảm nguy cơ đến mức có thể bỏ mọi kiểm soát**. Giá trị băm của email hoặc số điện thoại có thể được dò đoán hoặc liên kết; contactPointRef có thể truy ngược người thật trong SoR. Dữ liệu đã biến đổi vẫn cần đánh giá category, sensitivity, người nhận và retention.

Trong một số trường hợp, **độ chính xác cao hơn là cần thiết** (ví dụ tọa độ để hoàn tất cứu hộ hoặc địa chỉ chi tiết để giao hàng). Quyết định cần gắn với mục đích và phạm vi sử dụng, không suy ra mọi form trong cùng ứng dụng đều cần độ chính xác ấy.

## 9. Thiết kế hợp đồng API: chỉ nhận field được duyệt

**Frontend không phải ranh giới tin cậy.** Người gọi có thể gửi request thủ công, thêm trường không hiển thị hoặc sửa giá trị hệ thống. Backend phải kiểm tra danh sách trường được phép, kiểu dữ liệu, purpose, quyền tài nguyên và điều kiện nghiệp vụ.

### Ví dụ request thu thập quá mức

~~~json
{
  "orderRef": "ORD-204",
  "issueType": "DELIVERY_DELAY",
  "contactEmail": "person@example.test",
  "phone": "+84xxxxxxxxx",
  "homeAddress": "<dia-chi-day-du>",
  "birthDate": "1990-01-01",
  "identityDocument": "<tai-lieu-dinh-danh>",
  "replyChannel": "IN_APP"
}
~~~

Nếu tác vụ chỉ cần tạo ticket, API không nên nhận và lưu các trường thừa dù phía giao diện không hiển thị chúng.

### Hợp đồng tối thiểu theo purpose

~~~json
{
  "orderRef": "ORD-204",
  "issueType": "DELIVERY_DELAY",
  "replyChannel": "IN_APP"
}
~~~

Đối với nhánh gọi lại, schema có thể cho phép thêm một tham chiếu tới số điện thoại đã được phê duyệt hoặc số mới khi có điều kiện. Nhưng **không nên đưa mọi trường vào một DTO lớn rồi tin rằng frontend chỉ gửi trường cần**.

### Mã giả kiểm tra allowlist và chống mass assignment

~~~text
function createDeliveryIssue(actor, submittedBody):
    assertAuthenticated(actor)
    purposeRef = "SUPPORT_RESOLUTION"

    allowlist = ["orderRef", "issueType", "replyChannel", "detail"]
    rejectUnknownFields(submittedBody, allowlist)
    validateTypesSizesAndEnums(submittedBody)

    order = trustedOrderService.findAuthorizedOrder(
        actorRef = actor.reference,
        orderRef = submittedBody.orderRef
    )
    if order is null:
        deny("ORDER_NOT_ACCESSIBLE")

    if submittedBody.replyChannel == "PHONE":
        assertAllowedCallbackWorkflow(actor, order)
        channelRef = trustedContactService.resolveAuthorizedChannel(
            actorRef = actor.reference,
            purposeRef = purposeRef,
            channelType = "PHONE"
        )
    else:
        channelRef = resolveMinimalReplyChannel(actor, purposeRef)

    detail = validateAndLimitFreeText(
        submittedBody.detail,
        requiredForIssueType = submittedBody.issueType
    )

    ticket = ticketService.create({
        orderRef: order.reference,
        accountRef: actor.accountReference,
        issueType: submittedBody.issueType,
        replyChannelRef: channelRef,
        detail: detail
    })

    safeAuditEvent("SUPPORT_ISSUE_CREATED", ticket.reference, purposeRef)
    return { "ticketRef": ticket.reference, "status": ticket.status }
~~~

Mã giả minh họa **không chấp nhận các field ngoài schema**, không lấy accountId do client tự khai và không gắn trực tiếp giá trị request vào entity có quyền rộng. Ở hệ thống thật cần thêm chống lạm dụng, kiểm soát file, CSRF khi phù hợp với cơ chế xác thực, giới hạn tốc độ, kiểm tra dữ liệu đầu vào và phân quyền trên tài nguyên.

### Reject hay ignore field lạ?

**Từ chối field ngoài allowlist** giúp phát hiện API client gửi dữ liệu thừa và lỗi hợp đồng. Có thể tồn tại trường hợp cần bỏ qua thuộc tính không nguy hiểm vì tương thích, nhưng phải là quy tắc có chủ đích và bảo đảm **không lưu, không log, không đưa vào event hay analytics**. Không im lặng chấp nhận mọi thuộc tính theo thói quen.

## 10. Frontend: không tạo thu thập gián tiếp

Một form có thể chỉ hiện ba ô, nhưng trình duyệt, thư viện form, analytics SDK, error tracker hoặc hệ thống hỗ trợ chat vẫn có thể thu thêm dữ liệu từ trang và request.

| Nguồn thu thập ngầm | Ví dụ | Cách hạn chế |
| --- | --- | --- |
| **Auto capture analytics** | Gửi giá trị input, tên người hoặc email theo event click | Chỉ gửi sự kiện và metadata cần thiết; cấu hình không thu field nhạy cảm. |
| **Session replay** | Ghi lại nội dung form, thao tác gõ, ảnh giấy tờ hiện trên màn hình | Tắt hoặc mask đúng vùng; kiểm tra bản ghi thực tế và nhà cung cấp. |
| **Error reporting** | Đính kèm toàn bộ request body vào báo lỗi | Chỉ ghi loại lỗi, route template, correlationId, không payload. |
| **Browser autofill** | Điền sẵn email, điện thoại hoặc địa chỉ vào field ẩn | Không tạo field thừa, xác minh điều kiện gửi và giá trị được phép nhận. |
| **Query string/URL** | Đưa email hoặc số điện thoại vào đường dẫn | Dùng mã tham chiếu không tiết lộ dữ liệu; tránh URL chứa bí mật. |
| **Form draft/local storage** | Lưu toàn bộ địa chỉ/file tự động để khôi phục khi reload | Chỉ lưu khi cần, giới hạn nội dung, hạn dùng và cách dọn. |
| **Clipboard/file preview** | Sao chép hoặc render toàn bộ tài liệu người dùng tải lên | Giới hạn quyền, bộ nhớ tạm và thời gian tồn tại, xử lý preview an toàn. |
| **Third-party widget** | Form bị nhúng vào plugin lấy dữ liệu nhập | Rà soát script và người nhận; chỉ cấp quyền và mục đích cần thiết. |

**Masking ở UI không thay thế việc tắt auto-capture hoặc lọc request**. Nếu SDK ghi lại giá trị thô trước khi field được che, dữ liệu vẫn có thể đã chuyển đến nhà cung cấp. Phải kiểm thử cả luồng dữ liệu ra ngoài, không chỉ ảnh giao diện.

## 11. Free text và upload: “một trường” vẫn có thể chứa nhiều dữ liệu

Trường mô tả và upload thường là nơi data minimization khó nhất, bởi người dùng có thể cung cấp **bất kỳ nội dung nào**.

### Trường văn bản tự do

Nên:

1. Dùng lựa chọn cấu trúc (issueType, reasonCode) khi đủ giải quyết nghiệp vụ.
2. Nếu cần mô tả tự do, ghi **hướng dẫn rõ dữ liệu nào cần và không được gửi**, như không nhập mật khẩu, mã OTP hay thông tin giấy tờ khi không yêu cầu.
3. Giới hạn độ dài theo nhu cầu thật, nhưng không coi giới hạn ký tự là biện pháp phát hiện bí mật.
4. Áp dụng xử lý nội dung không mong đợi theo quy trình đã duyệt; không tự động đưa mọi nội dung vào log và hệ thống tìm kiếm.
5. Với nội dung đặc biệt nhạy cảm bị nhập nhầm, có quy trình hạn chế quyền, redaction/xóa và xử lý sự cố khi cần.

### File upload

Một trường file có thể chứa ảnh giấy tờ, bảng tính danh sách khách hàng, PDF scan, ZIP nhiều tầng hoặc ảnh chụp màn hình có token. Trước khi cho phép upload, phải trả lời:

- **Có thực sự cần file** hay mã giao dịch và mô tả lỗi đã đủ?
- Chỉ nhánh nào có quyền tải file lên và **định dạng/kích thước** nào cần hỗ trợ?
- File được đưa vào **vùng tạm** nào, ai có quyền xem, khi nào được chuyển sang kho chính?
- Có quét an toàn và xử lý thành phần nhúng/mã độc, mà không thực thi nội dung không đáng tin?
- Có cần OCR/preview không; dữ liệu trích xuất được lưu ở đâu và bao lâu?
- Khi người dùng hủy form, **bản upload tạm, thumbnail, OCR output và retry** được dọn ra sao?
- Ai xem được file sau khi ticket đóng và khi nào cần xóa?

Đừng mặc định đưa mọi file lên dịch vụ OCR/AI bên ngoài chỉ để “kiểm tra đầu vào”. Đó là một luồng truyền dữ liệu mới cần xác định mục đích, người nhận, quyền và retention.

## 12. Form field và data classification: nhãn không làm dữ liệu thừa trở nên cần thiết

Form minimization và classification bổ sung nhau:

- **Category** cho biết trường thuộc nhóm nào, ví dụ CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT.
- **Sensitivity** mô tả tác động khi tiết lộ hoặc sử dụng sai, ví dụ INTERNAL, CONFIDENTIAL, RESTRICTED theo ma trận đã phê duyệt.
- **Purpose** xác định lý do thu thập/sử dụng.
- **Collection decision** trả lời trường có nên được yêu cầu ở bước này không.
- **Handling/retention policy** xác định bảo vệ và thời hạn sau khi đã thu một cách hợp lệ.

| Field | Category minh họa | Sensitivity theo bối cảnh | Quyết định cho form hỗ trợ |
| --- | --- | --- | --- |
| issueType | TRANSACTION_DATA | INTERNAL hoặc cao hơn tùy liên kết | Cần để phân luồng. |
| orderRef | TRANSACTION_DATA/IDENTITY_DATA tùy cơ chế liên kết | CONFIDENTIAL khi có thể truy ra hồ sơ | Cần, nhưng kiểm tra quyền và không dùng mã đoán được như bằng chứng xác thực. |
| contactEmail | CONTACT_DATA | Thường cần bảo vệ như CONFIDENTIAL khi gắn cá nhân | Không hỏi lại nếu đã có kênh phù hợp tại SoR. |
| customerMessage | FREE_TEXT | Có thể chứa nhiều loại bất ngờ | Chỉ hỏi khi mã chọn chưa đủ, kèm hướng dẫn và giới hạn. |
| identityDocument | IDENTITY_DATA/DOCUMENT_ATTACHMENT | Có thể RESTRICTED | Không thu cho yêu cầu giao chậm thông thường. |
| accessToken dán nhầm | AUTH_SECRET | RESTRICTED theo policy minh họa | Ngăn/giảm lưu, đánh giá sự cố; không chấp nhận như field thường. |

Một trường có nhãn RESTRICTED phải được bảo vệ nghiêm ngặt **nếu có lý do thu thập**. Nhưng cách tốt nhất cho form không cần nó thường là **không thu thập**. Ngược lại, nhãn PUBLIC không có nghĩa được tự thu từ mọi người cho mọi mục đích.

## 13. Metadata form spec và decision record

Có thể quản lý yêu cầu field như artifact được review cùng với API schema và data catalog. Ví dụ YAML sau **không phải cấu hình sẵn chạy của một framework**, mà mô tả thiết kế:

~~~yaml
formSpec:
  formId: DELIVERY_ISSUE_REPORT
  version: "2.0"
  ownerTeam: support_product
  processingPurposeRef: SUPPORT_RESOLUTION
  authenticationRequired: true
  collectionPolicyRef: MINIMAL_FORM_COLLECTION_V2
  approvalState: APPROVED

  fields:
    - id: orderRef
      requiredWhen: ALWAYS
      source: USER_SELECTION
      categoryRefs: [TRANSACTION_DATA]
      precision: OPAQUE_ORDER_REFERENCE
      necessityReason: "Gắn ticket với đơn được xác thực"
      serverSideAuthorizationRequired: true

    - id: issueType
      requiredWhen: ALWAYS
      source: USER_SELECTION
      allowedValues: [DELIVERY_DELAY, REDELIVERY_REQUEST, OTHER]
      necessityReason: "Phân luồng xử lý"

    - id: detail
      requiredWhen: ISSUE_TYPE_OTHER
      source: USER_INPUT
      categoryRefs: [FREE_TEXT]
      maxLengthPolicyRef: SUPPORT_DETAIL_SIZE_LIMIT
      necessityReason: "Bổ sung thông tin khi loại vấn đề chưa đủ"

    - id: replyChannel
      requiredWhen: EXTERNAL_REPLY_REQUESTED
      source: USER_SELECTION
      allowedValues: [IN_APP, EMAIL, PHONE]
      necessityReason: "Chọn kênh phản hồi phù hợp"

  prohibitedDirectCollection:
    - birthDate
    - identityDocument
    - emergencyContact
    - homeAddress

  backend:
    requestAllowlistEnforced: true
    rejectUnknownFields: true
    accountRefFromAuthenticatedSession: true
    dataOwnerReviewRef: FIELD_NECESSITY_REVIEW_007

  downstream:
    allowedConsumerRefs: [support-service]
    retentionPolicyRef: SUPPORT_TICKET_RETENTION
    auditPolicyRef: SUPPORT_FORM_AUDIT
    telemetry: AGGREGATED_NO_RAW_INPUT

  reviewTriggers:
    - new_form_field
    - new_processing_purpose
    - new_external_recipient
    - change_of_authentication_flow
    - new_upload_capability
~~~

Mẫu minh họa cho thấy **field được duyệt có chủ sở hữu và lý do cần thiết**. Không đủ để giữ một cờ approved=true nếu chưa có đánh giá thực tế. Với các trường conditional, backend phải tự tính điều kiện từ dữ liệu được xác thực, không chỉ tin một giá trị condition do client khai báo.

### Khi thay đổi form cần version gì?

- **Form spec/schema version:** tập trường, điều kiện required và kiểu dữ liệu.
- **Collection policy version:** tiêu chí necessity, phép giảm chi tiết và phạm vi xử lý.
- **Label vocabulary/assignment version:** nghĩa nhãn và đánh giá tài sản có dữ liệu mới.
- **Handling/retention policy version:** biện pháp bảo vệ và thời hạn theo mục đích/loại hồ sơ.
- **API/event contract version:** producer và consumer có hiểu payload mới không.

Đổi một trường optional thành required có thể làm **tăng lượng dữ liệu bắt buộc thu thập**; phải được review như thay đổi purpose và rủi ro, không chỉ sửa giao diện.

## 14. Không biến validation thành lý do thu nhiều dữ liệu

**Validation** giúp kiểm tra tính hợp lệ của dữ liệu cần thu, nhưng không nên mở rộng thu thập ngoài mục đích.

Ví dụ:

- Nếu cần xác minh một email, có thể dùng quy trình gửi thử thách an toàn; không cần tự động yêu cầu cả số điện thoại và địa chỉ nhà.
- Nếu địa chỉ giao hàng có lỗi định dạng, chỉ hỏi bổ sung thành phần địa chỉ cần cho việc giao, không yêu cầu ngày sinh.
- Nếu mã đơn không hợp lệ, cần kiểm tra quyền và nguồn có thẩm quyền, không bắt nhập ảnh giấy tờ tùy tiện để “chắc chắn”.
- Nếu người dùng bỏ qua trường optional, hệ thống không nên tự suy ra và lưu giá trị nhạy cảm khác để thay thế khi không có căn cứ.

### Những kiểm tra cần thiết ở backend

| Kiểm tra | Mục đích | Lưu ý tránh thu thừa |
| --- | --- | --- |
| **Schema allowlist** | Chặn dữ liệu ngoài hợp đồng | Không tự lưu unknown fields vào JSON metadata. |
| **Type/format/size** | Giảm lỗi và lạm dụng | Không dùng quy tắc format để tạo thêm field không cần. |
| **Authorization** | Bảo đảm actor được thao tác với đơn/ticket | Lấy identity từ phiên xác thực, không hỏi lại dữ liệu nhạy cảm vô ích. |
| **Conditional rule** | Chỉ nhận trường cho nhánh hợp lệ | Không để client tự bật nhánh privileged bằng cờ tùy ý. |
| **Content safety** | Hạn chế file độc hại và dữ liệu không mong đợi | Bảo vệ pipeline parser, không nhân bản nội dung để debug. |
| **Purpose/recipient constraint** | Chặn dùng sai mục đích và truyền thừa | Không phát toàn bộ object sang event/analytics. |
| **Storage/retention** | Chỉ lưu thông tin được duyệt trong thời hạn cần | Không lưu cả request thô trong bảng audit. |

**Mass assignment/overposting** xảy ra khi backend tự gắn mọi thuộc tính request vào entity, bao gồm cả thuộc tính không có trong UI hoặc người dùng không có quyền sửa. Form tối thiểu phải được thực thi ở server cùng với phân quyền, không chỉ bằng thiết kế màn hình.

## 15. Luồng dữ liệu sau submit: không để field thừa quay lại qua bản sao

Giảm số field ở form là bước đầu. Một request tối thiểu vẫn có thể bị mở rộng khi API nội bộ trả entity đầy đủ, event chứa quá nhiều thuộc tính hoặc logging tự lưu payload.

~~~mermaid
flowchart LR
    U["Người dùng nhập field được duyệt"] --> F["Frontend form có điều kiện"]
    F --> A["API allowlist + xác thực + kiểm tra purpose"]
    A --> S["SoR: chỉ trường phục vụ tác vụ"]
    S --> E["Event DTO tối thiểu"]
    E --> C["Consumer đã được phép"]
    A --> L["Audit metadata không chứa input thô"]
    S --> I["Index / cache có quyền và TTL riêng"]
    S --> B["Backup theo vòng đời nguồn"]
    C --> R["Retention + delete propagation"]
    I --> R
    B --> R
~~~

Với từng mũi tên cần ghi **trường được truyền, người nhận, mục đích, thời điểm cần, label, quyền và cách xóa**. Nếu support service chỉ cần mã đơn và loại lỗi, event không nên tự mang đầy đủ contactEmail, địa chỉ và lịch sử mua hàng chỉ vì có trong entity ở SoR.

### Log và quan sát

~~~json
{
  "event": "support_form_submitted",
  "formVersion": "2.0",
  "purposeRef": "SUPPORT_RESOLUTION",
  "ticketRef": "T-381",
  "issueType": "DELIVERY_DELAY",
  "result": "ACCEPTED",
  "correlationId": "req-c03"
}
~~~

Không có email, số điện thoại, địa chỉ hoặc nội dung mô tả trong sự kiện này. Mã ticket và correlationId vẫn có thể liên kết ngược tới người thật, nên log vẫn cần nhãn, quyền và retention phù hợp.

### Draft, cache, retry và backup

- Form draft chỉ nên lưu trường cần cho khôi phục thao tác; có expiry và cách xóa khi hủy.
- Queue/retry/DLQ cần hạn chế payload; không giữ nguyên file upload hoặc toàn bộ form khi chỉ cần reference.
- Search index không nên đưa dữ liệu form vào toàn văn nếu search không cần.
- File export, báo cáo BI hoặc bản copy kiểm thử phải được đánh giá theo nội dung thực, không dựa vào tên môi trường.
- Backup được bảo vệ và quản lý vòng đời riêng; khi restore phải đối chiếu yêu cầu sửa/xóa đã hoàn tất.

## 16. Retention và xóa cho các trường đã thu hợp lệ

Dù form đã tối thiểu, dữ liệu nhận được vẫn phải có **chính sách thời hạn** theo mục đích, loại hồ sơ, nghĩa vụ và sự kiện bắt đầu tính hạn.

| Dữ liệu | Vòng đời minh họa | Điều kiện kiểm tra |
| --- | --- | --- |
| **Thông tin ticket** | Phục vụ giải quyết và theo dõi yêu cầu | Tình trạng ticket, chính sách hồ sơ hỗ trợ, nghĩa vụ liên quan. |
| **Contact channel snapshot** | Chỉ cần nếu việc phản hồi/phối hợp thực sự yêu cầu | Khi kênh đổi hoặc ticket đóng, có còn lý do giữ snapshot? |
| **Địa chỉ giao lại** | Phục vụ nhánh giao lại được chọn | Có còn nhiệm vụ giao nhận, tranh chấp hoặc nghĩa vụ được duyệt? |
| **File upload tạm** | Tồn tại trong lúc gửi/xử lý | Người dùng hủy, upload thất bại hoặc upload hoàn tất thì cleanup thế nào? |
| **Audit event** | Chứng minh tác vụ được thực hiện | Có thể lưu metadata tối thiểu, khác thời hạn của payload gốc. |
| **Test sample** | Chỉ để kiểm thử tình huống cụ thể | Ưu tiên synthetic; nếu dùng thật, có quyền, thời hạn và xóa riêng. |

**Sensitivity label không tự quyết định thời hạn lưu.** Một trường CONFIDENTIAL có thể cần xóa ngay khi mục đích chấm dứt hoặc cần giữ thêm theo nghĩa vụ đã xác định. Không áp dụng các mốc cứng như “mọi email giữ một năm” mà không có căn cứ.

Khi xóa, phải tra data map để xử lý SoR, cache, index, file export, queue/DLQ, log, bên nhận, backup và bản test theo chính sách tương ứng. **Không tuyên bố dữ liệu đã biến mất ở mọi nơi** nếu còn đích chưa đối soát hoặc backup chưa đến vòng đời hết hạn.

## 17. Đo lường và kiểm thử khả năng tối thiểu hóa

Không chỉ đếm số field giao diện: cần chứng minh những trường bị loại **không lọt vào API, storage, event và nhà cung cấp**.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Tạo ticket khi đã đăng nhập | Không yêu cầu nhập lại dữ liệu contact nếu reply trong ứng dụng là đủ. |
| Gửi thêm homeAddress/birthDate trong request | Backend từ chối hoặc bỏ qua an toàn theo hợp đồng, tuyệt đối không lưu/chuyển tiếp. |
| Chọn nhánh gọi lại | Chỉ khi đó mới resolve hoặc yêu cầu phone theo policy. |
| Không chọn gọi lại | Phone không được thu thập chỉ vì frontend có field ẩn. |
| Form có optional free text | Bỏ trống được nếu không cần; không tự tạo nội dung hoặc lưu placeholder như dữ liệu thật. |
| Dán token giả vào free text | Không bị in ra log/error tracker; áp dụng quy trình nội dung không mong đợi. |
| Hủy upload hoặc đóng tab | File và preview tạm được dọn theo chính sách; có sweeper khi crash. |
| Bật analytics/session replay | Không thu input thô, PII hoặc file upload; kiểm tra dữ liệu thực gửi tới SDK. |
| Sinh event từ ticket | DTO không tự chứa email, địa chỉ và nội dung ngoài nhu cầu consumer. |
| Export báo cáo số lượng | Chỉ xuất số liệu phù hợp; không kèm contactEmail hoặc customerMessage. |
| Quyền xem ticket bị thu hồi | API và đường export không bypass qua endpoint khác. |
| Người dùng thay đổi contact channel | Bản sao/queue hợp lệ được xem xét cập nhật, không gửi nhầm kênh cũ. |
| Hết purpose hoặc retention | Xử lý bản nguồn và các bản sao có kết quả đối soát. |
| Copy dữ liệu sang test | Không tự giảm nhãn; ưu tiên synthetic, nếu có ngoại lệ phải quản trị. |

### Các chỉ số hữu ích

- **Field necessity coverage:** tỷ lệ field có purposeRef, reason, owner và review state.
- **Required field ratio:** tỷ lệ required theo nhánh nghiệp vụ, dùng như tín hiệu đánh giá chứ không phải mục tiêu tự thân.
- **Unknown/extra field rejection:** số request gửi dữ liệu ngoài schema.
- **Hidden-field transmission:** số trường không hiển thị nhưng vẫn được nhận hoặc gửi.
- **Excess payload detection:** số API/event/export có trường không nằm trong allowlist theo mục đích.
- **Draft/upload cleanup:** số artifact tạm quá hạn và số job dọn dẹp lỗi.
- **Third-party data flow:** số SDK/provider nhận dữ liệu form và tình trạng phê duyệt.
- **Deletion/retention outcome:** số bản sao chưa xử lý hoặc chưa xác minh.
- **Form completion/error:** hỗ trợ phát hiện yêu cầu quá mức làm tăng bỏ dở, nhưng không thay phép kiểm tra necessity.

Không đưa toàn bộ giá trị người dùng nhập vào monitoring chỉ để đo mức tối thiểu. Có thể dùng mã field, loại dữ liệu, số lượng, trạng thái và nguyên nhân từ chối.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng | Cách sửa |
| --- | --- | --- |
| Form ít required field nên đã tối thiểu | Optional và field ẩn vẫn có thể thu dữ liệu thừa | Rà soát mọi field/SDK/request theo purpose. |
| Có cột database nên cho người dùng nhập | Schema không chứng minh nhu cầu tại tác vụ | Thiết kế use case và necessity decision trước. |
| Ẩn field bằng CSS là không thu | DOM/request/analytics có thể vẫn chứa giá trị | Không tải/khởi tạo/submit field không cần. |
| Chọn mọi contact point để “linh hoạt” | Tạo thêm bản sao và nguy cơ liên lạc sai mục đích | Chỉ resolve kênh phù hợp khi cần. |
| Lưu raw request để debug | Tái tạo kho PII và token trong log | Dùng structured audit không chứa payload. |
| Client kiểm soát schema đầy đủ | Có thể overpost field quyền cao hoặc dữ liệu thừa | Backend allowlist, validation và authorization. |
| Free text là một field nên ít rủi ro | Có thể chứa rất nhiều loại bí mật | Hướng dẫn, giới hạn, xử lý nội dung không mong đợi. |
| File upload luôn optional là đủ | Người dùng vẫn có thể gửi giấy tờ không cần | Chỉ bật upload có điều kiện, hạn định dạng và cleanup. |
| Dùng email hash thì hết dữ liệu cá nhân | Vẫn có thể liên kết hoặc dò đoán | Đánh giá khả năng nhận diện và purpose. |
| Masking sau khi lưu làm thu thập ban đầu hợp lý | Dữ liệu gốc đã tồn tại trong SoR và bản sao | Hỏi ít hơn, không lưu nếu không cần. |
| Required chỉ cần frontend xác định | Client có thể sửa điều kiện hoặc bỏ qua | Backend xác minh nhánh nghiệp vụ. |
| Dùng production data cho test để tiết kiệm công | Tạo bản sao nhạy cảm ngoài mục đích | Ưu tiên dữ liệu giả, ngoại lệ có kiểm soát. |
| Label cao nghĩa là được giữ lâu | Nhãn phản ánh bảo vệ, không phải thời hạn | Retention theo purpose, nghĩa vụ và hồ sơ. |
| Chỉ xóa ở bảng chính | Cache, queue, index, file tạm còn bản sao | Data map và delete propagation có đối soát. |

## 19. Tình huống thực hành: tinh gọn form đăng ký bảo hành

Một hệ thống có form “Yêu cầu hỗ trợ bảo hành” với các trường:

~~~text
required:
  fullName
  birthDate
  contactEmail
  mobilePhone
  homeAddress
  productSerial
  purchaseDate
  issueDescription
  identityDocumentImage
  emergencyContactPhone

optional:
  preferredContactChannel
  additionalAttachment

hidden:
  accountId
  marketingPreference
  allSavedAddresses

telemetry:
  sessionReplay = enabled
  errorLogger = logs_request_body
~~~

Giả định người dùng đã đăng nhập, sản phẩm đã được liên kết tài khoản, và mục đích ban đầu chỉ là **ghi nhận yêu cầu kiểm tra tình trạng bảo hành và hẹn phản hồi**. Nếu sau đó cần gửi sản phẩm qua bưu điện, ứng dụng sẽ mở nhánh tiếp nhận giao hàng riêng.

### Yêu cầu

1. Phân nhóm field thành **KEEP, REMOVE, CONDITIONAL, DERIVE_FROM_SOR, PENDING_REVIEW** và giải thích.
2. Xây dựng payload API tối thiểu cho bước tạo yêu cầu.
3. Đề xuất cách thu thập thêm địa chỉ/kênh liên hệ **đúng nhánh và đúng thời điểm**.
4. Chỉ ra những rủi ro từ hidden fields, session replay, error logger và attachment.
5. Ghi metadata inventory cho ba field quan trọng và đánh giá nhãn theo ngữ cảnh.
6. Thiết kế test chứng minh không còn field thừa ở frontend, backend, event, log, cache và môi trường test.
7. Xác định đường retention/xóa sau khi yêu cầu được giải quyết.

### Gợi ý lời giải

**Bước 1 – Đánh giá field.** productSerial có thể cần dưới dạng productRef đã gắn tài khoản; issueDescription có thể cần nhưng nên hỗ trợ chọn reasonCode để giảm free text; preferredContactChannel cần nếu nhiều kênh phản hồi. birthDate, emergencyContactPhone và identityDocumentImage không có lý do rõ cho bước tạo ticket thông thường, nên REMOVE hoặc PENDING_REVIEW nếu bộ phận chính sách có yêu cầu riêng được chứng minh. Email/phone không cần bắt nhập cả hai nếu SoR đã có kênh phù hợp.

**Bước 2 – API nhỏ.** Có thể dùng productRef, reasonCode, detail chỉ khi cần, replyChannel. Backend lấy accountRef từ phiên xác thực, kiểm tra quyền với sản phẩm, rồi lưu đúng các trường trong contract. Không nhận accountId do client tự chọn như căn cứ truy cập.

~~~json
{
  "productRef": "PRD-481",
  "reasonCode": "NOT_WORKING",
  "replyChannel": "IN_APP"
}
~~~

**Bước 3 – Progressive collection.** Nếu người dùng chọn gửi sản phẩm, hỏi địa chỉ giao nhận trong nhánh tiếp theo; nếu cần gọi lại, resolve contactPointRef đã được phép hoặc yêu cầu số mới với validation/verification phù hợp. Không tải toàn bộ savedAddresses lên client để ẩn sau form.

**Bước 4 – Dữ liệu ngầm.** Tắt/giới hạn session replay đối với dữ liệu form, không ghi raw request khi lỗi, không tự gửi marketingPreference hoặc allSavedAddresses. File đính kèm chỉ bật khi phục vụ chẩn đoán và có giới hạn định dạng/kích thước/vòng đời.

**Bước 5 – Phân loại.** productRef có thể liên kết tài khoản; issueDescription có thể chứa thông tin tự do; contactEmail là CONTACT_DATA và có thể nhận diện cá nhân. Đánh giá sensitivity theo nội dung, đường chia sẻ và policy, không gắn tất cả INTERNAL chỉ vì đây là form nội bộ.

**Bước 6 – Kiểm thử.** Thử overposting birthDate/identityDocumentImage, lựa chọn nhánh, hidden-field transmission, analytics/error logs, event payload và file tạm. Xác minh không có đường đọc hoặc export bypass ranh giới quyền.

**Bước 7 – Vòng đời.** Khi yêu cầu kết thúc, chính sách ticket quyết định việc giữ/xóa theo mục đích và nghĩa vụ. Bản nháp, ảnh tạm, email gửi tới nhà cung cấp, queue, log, search index, backup và test có vòng đời/đường xóa tương ứng; báo cáo chỉ hoàn tất khi từng phạm vi được đối soát hoặc ghi ngoại lệ.

## 20. Checklist tự đánh giá

- Tôi có mô tả được **form field tối thiểu khác optional field, masking và retention**?
- Tôi bắt đầu thiết kế từ **tác vụ và mục đích**, không chép nguyên cấu trúc database?
- Mỗi field đều có **necessity reason, purposeRef, owner, điều kiện thu thập và độ chi tiết cần thiết**?
- Tôi đã xem xét **bỏ, hoãn, hỏi theo nhánh, dùng tham chiếu hoặc dữ liệu từ SoR** trước khi tạo ô mới?
- Required field có được xác định **theo điều kiện nghiệp vụ thực**, không phải sở thích thiết kế?
- Có giới hạn và hướng dẫn cho **free text, upload và các dữ liệu ngoài dự kiến**?
- Frontend không tải/gửi **hidden field, autofill hoặc dữ liệu từ các nhánh chưa được chọn**?
- Backend có **allowlist, type validation, mass-assignment protection và authorization**?
- Tôi có biết những dữ liệu nào bị thu qua **analytics, session replay, error tracker và widget bên thứ ba**?
- API, event, file export, log, cache và index có **trường tối thiểu theo purpose**?
- Contact data, định danh, bí mật và nội dung tự do có **nhãn và quyền tương ứng**, nhưng nhãn không thay phép kiểm tra necessity?
- Có chính sách riêng cho **form draft, upload tạm, queue/DLQ, backup và dữ liệu kiểm thử**?
- Retention/xóa dựa trên **mục đích, loại hồ sơ, nghĩa vụ và trigger**, không lấy từ nhãn?
- Tôi có test tự động cho **overposting, conditional fields, hidden capture, raw log và delete propagation**?
- Mỗi thay đổi schema hoặc mục đích có kích hoạt **field review và versioning** trước khi phát hành?

**Kết quả học tập mong đợi:** người học có thể đánh giá sự cần thiết của từng trường trong một biểu mẫu, thiết kế required/optional/conditional phù hợp với mục đích, chọn độ chi tiết vừa đủ, tận dụng tham chiếu tới nguồn dữ liệu có thẩm quyền thay vì sao chép giá trị nhạy cảm, bảo đảm frontend và backend chỉ nhận các field được duyệt, đồng thời kiểm chứng việc phân loại, hạn chế chia sẻ, masking, logging, retention, xóa và bảo vệ bản sao/dữ liệu kiểm thử trong toàn bộ vòng đời thu thập.
