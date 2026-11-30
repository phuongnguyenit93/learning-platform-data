# ISO 29100 và thuật ngữ privacy

## 1. Mục tiêu học tập và bối cảnh

Sau bài học, người học có thể:

- Giải thích vai trò của ISO/IEC 29100 trong việc cung cấp một khung privacy, thuật ngữ chung, vai trò các bên và nguyên tắc bảo vệ thông tin nhận dạng cá nhân.
- Phân biệt PII, PII principal, PII controller, PII processor, PII recipient, third party và privacy stakeholder.
- Chuyển các nguyên tắc privacy thành yêu cầu có thể triển khai trong kiến trúc, sản phẩm, quy trình và hợp đồng.
- Phân biệt khung tham chiếu, tiêu chuẩn hệ thống quản lý, tiêu chuẩn kỹ thuật và quy định pháp luật.
- Áp dụng thuật ngữ thống nhất vào data inventory, data flow, DPIA/PIA, API, quản lý nhà cung cấp, retention, deletion và quyền của chủ thể dữ liệu.
- Nhận diện trường hợp một tổ chức giữ vai trò khác nhau trong các hoạt động xử lý khác nhau.

Trong module SECURITY_DATA_PROTECTION_PRIVACY, quyền riêng tư cần được bảo vệ xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quản lý quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Chương Framework và tiêu chuẩn giúp các nhóm sản phẩm, kỹ thuật, bảo mật, dữ liệu và pháp chế có chung cách mô tả hoạt động xử lý.

**ISO/IEC 29100** là khung privacy trong lĩnh vực công nghệ thông tin. Khung này cung cấp thuật ngữ, mô tả các bên tham gia, các cân nhắc về thông tin nhận dạng cá nhân và một tập nguyên tắc privacy để hỗ trợ thiết kế, triển khai và đánh giá hoạt động xử lý.

> **Ý chính:** thuật ngữ thống nhất giúp tổ chức mô tả đúng dữ liệu, đúng vai trò và đúng trách nhiệm. Dùng đúng thuật ngữ mới là bước đầu; tổ chức vẫn cần xác định nghĩa vụ pháp lý áp dụng và triển khai kiểm soát thực tế.

## 2. ISO/IEC 29100 là gì?

Tên tiếng Anh của tiêu chuẩn là Information technology — Security techniques — Privacy framework. Đây là khung tham chiếu về quyền riêng tư trong công nghệ thông tin, nhằm hỗ trợ tổ chức xác định và truyền đạt yêu cầu bảo vệ PII trong hệ thống và quy trình xử lý.

Có thể nhìn khung này qua năm nhóm nội dung:

1. **Thuật ngữ chung:** định nghĩa khái niệm privacy để các bên hiểu thống nhất.
2. **Vai trò và bên tham gia:** nhận diện cá nhân có dữ liệu, tổ chức quyết định mục đích/phương tiện, bên xử lý thay mặt, bên nhận và bên thứ ba.
3. **Cân nhắc về PII:** xem xét dữ liệu có thể nhận dạng hoặc liên kết tới cá nhân trong bối cảnh cụ thể hay không.
4. **Nguyên tắc privacy:** đưa ra định hướng cần xem xét trong hoạt động xử lý.
5. **Nền tảng kiểm soát:** hỗ trợ xây dựng chính sách, kiến trúc, quy trình, đánh giá rủi ro và biện pháp bảo vệ.

Khung có thể hữu ích cho tổ chức phát triển sản phẩm, nhà cung cấp dịch vụ, đơn vị xử lý dữ liệu nội bộ hoặc bên thứ ba. Việc áp dụng thực tế phụ thuộc hệ thống, loại PII, vai trò của tổ chức và quy định liên quan.

### 2.1. Khung tham chiếu không phải toàn bộ chương trình privacy

ISO/IEC 29100 hỗ trợ trả lời những khái niệm và nguyên tắc nào cần được hiểu và xem xét. Để quản trị đầy đủ, tổ chức thường cần thêm:

- Chính sách và quy trình privacy.
- Data inventory, mục đích, luồng dữ liệu và danh sách bên nhận.
- Phân công trách nhiệm, quyền ra quyết định và cơ chế giám sát.
- Quy trình đánh giá tác động, xử lý quyền chủ thể và ứng phó sự cố.
- Kiểm soát kỹ thuật như IAM, mã hóa, logging, minimization, retention và deletion.
- Kiểm toán, đo lường, xử lý sai lệch và cải tiến liên tục.

Chỉ nhắc ISO/IEC 29100 trong tài liệu kiến trúc không chứng minh hệ thống đã tuân thủ mọi nguyên tắc privacy.

## 3. Vì sao cần ngôn ngữ privacy thống nhất?

Một hệ thống thực tế có thể gồm mobile app, website, API gateway, microservices, cloud, analytics, AI và đối tác. Mỗi nhóm có thể gọi cùng hoạt động bằng tên khác nhau: nhóm sản phẩm nói “bật tính năng”, nhóm kỹ thuật nói “gửi event”, nhóm dữ liệu nói “nạp warehouse”, vendor nói “xử lý telemetry”, còn người dùng hiểu là “thông tin của tôi được gửi cho bên khác”.

Nếu không có từ vựng chung, tổ chức dễ bỏ sót trách nhiệm hoặc nhầm giữa quyền kỹ thuật và mục đích xử lý.

Một câu như “dữ liệu được chia sẻ nội bộ” chưa đủ rõ. Cần xác định: ai là cá nhân có PII; bên nào quyết định mục đích; service nhận xử lý thay mặt hay tự quyết định mục đích riêng; dữ liệu nào được tiết lộ; bên nhận tiếp theo là ai; ai chịu trách nhiệm về yêu cầu xóa và sự cố.

Một data-flow diagram chỉ có tên service mà thiếu vai trò, mục đích và dữ liệu truyền có thể mô tả kiến trúc đúng nhưng vẫn thiếu bức tranh privacy.

## 4. PII – thông tin nhận dạng cá nhân

**PII (Personally Identifiable Information)** là thông tin có thể được sử dụng để nhận dạng một cá nhân hoặc có thể liên kết với cá nhân đó trong bối cảnh xác định. Việc phân loại cần xét cả nhận dạng trực tiếp, gián tiếp, nguồn dữ liệu có thể kết hợp và bối cảnh xử lý.

| Nhóm | Ví dụ | Cân nhắc |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên, số giấy tờ, email gắn tài khoản | Có thể nhận dạng trực tiếp. |
| Liên hệ | Số điện thoại, địa chỉ nhà | Có thể gắn với cá nhân hoặc hộ gia đình. |
| Định danh trực tuyến | Cookie ID, advertising ID, IP trong một số bối cảnh | Có thể liên kết với người khi kết hợp nguồn khác. |
| Định danh tài khoản | User ID, customer reference, account number | Không có tên vẫn có thể liên kết tới hồ sơ một người. |
| Vị trí | GPS, lịch sử ghé địa điểm | Có thể suy ra nơi ở, nơi làm việc hoặc hoạt động riêng tư. |
| Giao dịch | Lịch sử mua hàng, hóa đơn, thời điểm thanh toán | Có thể tiết lộ thói quen và mối quan tâm. |
| Sinh trắc | Template khuôn mặt, vân tay, giọng nói dùng nhận dạng | Có thể liên kết lâu dài với cơ thể cá nhân. |
| Sức khỏe | Chẩn đoán, kết quả đo, hồ sơ điều trị | Có thể tiết lộ tình trạng sức khỏe. |
| Thuộc tính suy luận | Sở thích, nguy cơ sức khỏe, nhóm hành vi | Có thể là thông tin cá nhân khi liên kết được với người. |

**Không phải mọi dữ liệu luôn là PII trong mọi bối cảnh.** Một thống kê đủ lớn và không thể liên kết tới cá nhân với các phương tiện hợp lý có thể không còn là PII trong một đánh giá cụ thể. Ngược lại, mã giả danh vẫn có thể liên kết qua bảng ánh xạ hoặc dữ liệu nền.

### 4.1. PII và dữ liệu cá nhân theo pháp luật

Thuật ngữ PII trong tiêu chuẩn và thuật ngữ dữ liệu cá nhân trong một văn bản pháp luật có thể có phạm vi, định nghĩa và hệ quả pháp lý không hoàn toàn trùng nhau. Không nên thay thế phân tích pháp lý bằng ánh xạ một-một.

Khi triển khai ở nhiều quốc gia, cần xác định quy định nào áp dụng; định nghĩa dữ liệu cá nhân và dữ liệu đặc biệt/nhạy cảm; phạm vi chủ thể và tổ chức; quyền, điều kiện xử lý, thời hạn và nghĩa vụ chuyển dữ liệu cụ thể. ISO/IEC 29100 không tự xác định mọi nghĩa vụ pháp lý theo từng hệ thống pháp luật.

## 5. PII principal – cá nhân có thông tin được xử lý

**PII principal** là cá nhân mà PII liên quan tới. Người này có thể là người dùng dịch vụ, khách hàng, bệnh nhân, nhân viên, học sinh hoặc người có thông tin xuất hiện trong hồ sơ.

Ví dụ:
- Bệnh nhân là PII principal của dữ liệu hồ sơ khám.
- Người liên hệ khẩn cấp có số điện thoại trong hồ sơ cũng là PII principal đối với chính thông tin liên hệ của họ.
- Người nhận email có địa chỉ trong danh sách gửi là PII principal của địa chỉ đó.
- Trẻ em trong hồ sơ học tập là PII principal; cha mẹ/người giám hộ có thể có vai trò đại diện theo bối cảnh và pháp luật.

### 5.1. Phân biệt principal với người thao tác hệ thống

Người tạo record, trả phí hoặc sở hữu tài khoản không nhất thiết là cá nhân mà mọi PII trong record liên quan tới.

Một phụ huynh tạo tài khoản gia đình có thể đưa vào hệ thống thông tin của chính mình, trẻ em, người chăm sóc khác và người liên hệ khẩn cấp. Phân quyền không nên mặc định người tạo tài khoản có toàn quyền với mọi PII. Cần xác minh căn cứ đại diện, phạm vi quyền và thay đổi quan hệ theo thời gian.

## 6. PII controller – bên quyết định mục đích và phương tiện

**PII controller** là privacy stakeholder quyết định mục đích và phương tiện xử lý PII theo cách khung định nghĩa mô tả. Vai trò này thường gắn với tổ chức hoặc đơn vị quyết định lý do và cách thức xử lý, nhưng phải xét bản chất hoạt động thay vì chỉ tên gọi trong hợp đồng.

Ví dụ:
- Bệnh viện quyết định thu và sử dụng hồ sơ để cung cấp dịch vụ chăm sóc có thể giữ vai trò controller trong hoạt động đó.
- Nền tảng bán lẻ quyết định dữ liệu cần thu để quản lý đơn hàng có thể là controller của luồng đặt hàng.
- Tổ chức thuê nhà cung cấp analytics nhưng tự quyết định mục đích đo lường có thể vẫn là controller cho hoạt động đó.

Controller cần có khả năng trả lời: mục đích nào được phê duyệt; cần PII nào và vì sao; điều kiện xử lý nào áp dụng; ai truy cập; dữ liệu chia sẻ cho ai; lưu giữ bao lâu; xử lý xóa ra sao; quyền chủ thể được thực hiện thế nào; ai đánh giá rủi ro và giám sát nhà cung cấp.

Việc thuê processor hoặc dùng cloud không tự động loại bỏ trách nhiệm của controller theo quy định áp dụng.

## 7. PII processor – bên xử lý thay mặt

**PII processor** là privacy stakeholder xử lý PII thay mặt và theo chỉ dẫn của controller, trong phạm vi vai trò và thỏa thuận áp dụng.

Ví dụ:
- Nhà cung cấp cloud lưu database theo cấu hình và chỉ dẫn của khách hàng.
- Đơn vị gửi SMS xử lý số điện thoại để chuyển thông báo.
- Nền tảng hỗ trợ ticket truy cập nội dung cần thiết để giải quyết yêu cầu theo chỉ dẫn.
- Nền tảng analytics xử lý event theo cấu hình khách hàng nếu vai trò thực tế đúng là processor.

Nội dung cần quản lý gồm:
- Phạm vi, loại PII và mục đích được phép.
- Chỉ dẫn và thỏa thuận xử lý.
- Quyền truy cập nhân sự, service account và subprocessor.
- Vị trí lưu trữ, chuyển dữ liệu và bảo vệ khi truyền/lưu.
- Retention, trả lại hoặc xóa dữ liệu khi hết dịch vụ.
- Hỗ trợ quyền chủ thể, audit và thông báo sự cố.
- Thay đổi dịch vụ, bên xử lý tiếp theo và quy trình kết thúc hợp đồng.

### 7.1. Không suy luận vai trò chỉ từ tên hợp đồng

Một nhà cung cấp có thể là processor trong một luồng nhưng giữ vai trò khác trong hoạt động khác nếu họ tự quyết định mục đích/phương tiện riêng. Cần phân tích từng hoạt động, quyền quyết định thực tế và quy định áp dụng.

Tên hợp đồng “data processor agreement” là bằng chứng quản trị quan trọng nhưng không đủ để biến mọi hoạt động độc lập của nhà cung cấp thành xử lý thay mặt.

## 8. PII recipient và third party

**PII recipient** là privacy stakeholder được tiết lộ PII. Người nhận có thể là controller, processor hoặc một bên khác tùy bối cảnh và định nghĩa áp dụng.

**Third party** là privacy stakeholder khác với PII principal, PII controller và PII processor đối với hoạt động đang xem xét. Không nên hiểu đơn giản rằng mọi vendor đều là third party theo cùng một cách.

Ví dụ:
- Công ty gửi danh sách khách hàng sang nhà cung cấp email đã tiết lộ PII cho recipient.
- Công cụ analytics có thể là processor hoặc giữ vai trò khác tùy quyền tự quyết và hoạt động thực tế.
- Tổ chức nhận dữ liệu để ra quyết định cho mục đích riêng có thể không còn là bên xử lý đơn thuần theo chỉ dẫn.

### 8.1. Bản đồ người nhận

| Câu hỏi | Nội dung cần xác định |
| --- | --- |
| Ai nhận PII? | Service nội bộ, công ty liên kết, cloud, analytics, đối tác. |
| Nhận loại dữ liệu nào? | Email, mã tham chiếu, vị trí, sức khỏe, event. |
| Nhận vì mục đích gì? | Hỗ trợ giao dịch, gửi nhắc, chăm sóc, đo lường. |
| Ai quyết định cách dùng? | Bên gửi, bên nhận hay cả hai theo hoạt động? |
| Có chia sẻ tiếp không? | Subprocessor, API phụ, backup, nhà cung cấp khác. |
| Có thể xử lý/xóa không? | API, hợp đồng, workflow và bằng chứng xác nhận. |

Data-flow diagram nên ghi sender, recipient, vai trò, mục đích, dữ liệu, điều kiện, thời hạn và đường xóa, không chỉ mũi tên giữa hai hệ thống.

## 9. Privacy stakeholder và các bên liên quan

**Privacy stakeholder** là bên có lợi ích hoặc vai trò liên quan đến quyền riêng tư trong hoạt động xử lý. Có thể bao gồm PII principal, controller, processor, recipient, third party, nhóm sản phẩm/kỹ thuật/bảo mật/dữ liệu/pháp chế, nhà cung cấp, cơ quan có thẩm quyền và người đại diện phù hợp.

Không phải mọi stakeholder có cùng quyền truy cập hoặc quyền quyết định. Cần làm rõ ai bị ảnh hưởng, ai quyết định, ai xử lý, ai nhận, ai giám sát và ai có nghĩa vụ hành động.

| Hoạt động | PII principal | Controller | Processor | Recipient |
| --- | --- | --- | --- | --- |
| Xác định mục đích | Được thông tin và thực hiện quyền theo bối cảnh | Quyết định và chịu trách nhiệm | Làm theo chỉ dẫn trong phạm vi vai trò | Dùng theo vai trò/điều kiện đã xác định |
| Thu thập | Cung cấp hoặc được thông tin tùy bối cảnh | Xác định dữ liệu cần và cơ chế | Thu thập thay mặt nếu được giao | Có thể cung cấp dữ liệu theo luồng |
| Truy cập | Yêu cầu quyền theo luật áp dụng | Quản lý quy trình và quyết định | Hỗ trợ truy xuất theo chỉ dẫn | Phản hồi trong phạm vi trách nhiệm |
| Xóa | Có thể gửi yêu cầu hợp lệ | Điều phối và xác định phạm vi | Thực hiện theo chỉ dẫn/điều kiện | Xử lý dữ liệu nhận khi có nghĩa vụ |
| Sự cố | Có thể được thông báo/hỗ trợ | Điều phối đánh giá và trách nhiệm | Báo cáo/phối hợp theo thỏa thuận và luật | Hợp tác, hạn chế tác động theo vai trò |

Bảng là ví dụ tổ chức công việc. Quyền và nghĩa vụ thực tế phải xác định theo pháp luật, hợp đồng và hoạt động cụ thể.

## 10. Các thuật ngữ privacy thường gặp

### 10.1. Processing – xử lý

Processing có thể gồm thu thập, ghi lại, tổ chức, lưu trữ, điều chỉnh, truy xuất, tham khảo, sử dụng, tiết lộ, truyền, kết hợp, hạn chế, xóa hoặc hủy dữ liệu. Phạm vi pháp lý cụ thể có thể khác nhau.

Không chỉ đọc database mới là xử lý. Tạo embedding, đưa PII vào prompt, gửi event, cache, backup, tìm kiếm và xóa cũng là hoạt động cần xem xét.

### 10.2. PII disclosure – tiết lộ PII

Tiết lộ PII là việc làm cho PII được biết hoặc có thể truy cập bởi chủ thể/bên nhận khác theo bối cảnh. Chia sẻ API, gửi email, tạo file công khai, đưa dữ liệu vào analytics hoặc hiển thị hồ sơ trên giao diện đều có thể làm phát sinh tiết lộ.

### 10.3. Privacy breach và PII breach

Một sự cố privacy có thể liên quan xử lý không phù hợp, thiếu kiểm soát hoặc ảnh hưởng quyền riêng tư. PII breach thường mô tả sự kiện ảnh hưởng tính bí mật, toàn vẹn hoặc khả dụng của PII; định nghĩa và tiêu chí báo cáo phải kiểm tra theo quy định áp dụng.

Không nên kết luận chỉ truy cập trái phép mới đáng xem xét. Mất dữ liệu, thay đổi sai, không thể truy cập dữ liệu cần thiết hoặc tiết lộ ngoài mục đích có thể mang ý nghĩa khác nhau theo bối cảnh.

### 10.4. De-identification, pseudonymization và anonymization

| Thuật ngữ | Diễn giải thực hành | Điều cần tránh |
| --- | --- | --- |
| De-identification | Biến đổi dữ liệu để giảm khả năng nhận dạng trong một bối cảnh | Không mặc định mọi dữ liệu đã biến đổi đều không thể liên kết. |
| Pseudonymization | Thay định danh trực tiếp bằng mã/bí danh; thường còn thông tin bổ sung để liên kết | Không gọi dữ liệu là anonymous khi còn bảng ánh xạ hoặc phương tiện liên kết. |
| Anonymization | Quá trình nhằm làm dữ liệu không còn liên quan tới cá nhân có thể nhận dạng theo tiêu chí áp dụng | Không coi xóa tên hoặc băm ID là đủ. |

Mức độ nhận dạng phụ thuộc dữ liệu nền, công nghệ, nguồn khác, thời gian và khả năng của bên nhận. Cần đánh giá thực tế, nhất là với thuộc tính hiếm hoặc nhóm nhỏ.

### 10.5. Privacy policy, privacy notice và consent

- **Privacy policy:** chính sách mô tả cam kết và cách tổ chức quản trị quyền riêng tư.
- **Privacy notice:** thông tin hướng tới cá nhân về hoạt động xử lý, quyền và nội dung cần minh bạch.
- **Consent:** sự đồng ý trong những trường hợp đây là cơ sở hoặc điều kiện xử lý phù hợp theo quy định áp dụng.

Ba thuật ngữ có liên quan nhưng không thay thế nhau. Người dùng đọc notice không tự chứng minh đã đồng ý; checkbox cũng không tự chứng minh đồng ý hợp lệ cho mọi mục đích.

## 11. Các nguyên tắc privacy trong ISO/IEC 29100

ISO/IEC 29100 tập hợp các nguyên tắc privacy làm cơ sở xác định yêu cầu bảo vệ PII. Khi áp dụng, cần đọc bản tiêu chuẩn mà tổ chức sử dụng và ánh xạ với luật, hợp đồng cùng bối cảnh thực tế.

Các nguyên tắc thường được trình bày gồm:

1. **Consent and choice:** đồng ý và lựa chọn.
2. **Purpose legitimacy and specification:** tính chính đáng và đặc tả mục đích.
3. **Collection limitation:** giới hạn thu thập.
4. **Data minimization:** tối thiểu hóa dữ liệu.
5. **Use, retention and disclosure limitation:** giới hạn sử dụng, lưu giữ và tiết lộ.
6. **Accuracy and quality:** độ chính xác và chất lượng.
7. **Openness, transparency and notice:** cởi mở, minh bạch và thông báo.
8. **Individual participation and access:** sự tham gia và quyền truy cập của cá nhân.
9. **Accountability:** trách nhiệm giải trình.
10. **Information security:** an toàn thông tin.
11. **Privacy compliance:** tuân thủ privacy.

Không nên coi các nguyên tắc là checkbox độc lập. Một trường định danh mới có thể ảnh hưởng đồng thời mục đích, giới hạn thu thập, minimization, disclosure, retention, minh bạch và an toàn.

## 12. Consent and choice – đồng ý và lựa chọn

Nguyên tắc này nhấn mạnh việc xem xét khả năng cá nhân biết và lựa chọn trong hoạt động xử lý theo bối cảnh và điều kiện áp dụng.

Triển khai:
- Xác định hoạt động nào cần cơ chế lựa chọn/đồng ý.
- Trình bày riêng các mục đích khác nhau.
- Không gộp mục đích không liên quan vào một checkbox mơ hồ.
- Ghi nhận phiên bản thông báo, trạng thái, thời điểm và phạm vi lựa chọn khi cần.
- Cho phép thay đổi hoặc rút lại khi áp dụng và truyền trạng thái tới service/destination.
- Không kích hoạt SDK hoặc pipeline trước khi kiểm tra điều kiện cần thiết.

Bằng chứng có thể gồm test từ chối/cho phép/rút lại, network capture, audit metadata, lịch sử phiên bản thông báo và kiểm tra queue, retry, cache cùng vendor.

Không đánh đồng consent với mọi cơ sở xử lý. Một số hoạt động có thể dựa trên cơ sở khác theo quy định áp dụng; cần xác định và ghi rõ.

## 13. Purpose legitimacy and specification – tính chính đáng và đặc tả mục đích

Mỗi hoạt động xử lý cần có mục đích rõ, xác định được và phù hợp bối cảnh. Mục đích mơ hồ như “cải thiện dịch vụ” thường không đủ để chọn dữ liệu, quyền truy cập, retention hoặc người nhận.

Một purpose statement nên nêu:
- Kết quả nghiệp vụ cụ thể.
- Nhóm cá nhân và loại dữ liệu liên quan.
- Vì sao cần dữ liệu.
- Hệ thống/người nhận sử dụng.
- Hành động được phép và giới hạn.
- Thời điểm kết thúc hoặc điều kiện đánh giá lại.
- Cơ sở và điều kiện xử lý theo quy định.

Ví dụ: sử dụng mã lịch hẹn và kênh liên hệ đã xác minh để gửi nhắc lịch; không đưa chẩn đoán hoặc nội dung tư vấn vào notification provider.

Nếu dữ liệu thu cho hỗ trợ khách hàng sau đó được dùng để chấm điểm quảng cáo, cần review mức độ tương thích mục đích, điều kiện xử lý, minh bạch, lựa chọn, người nhận, retention và rủi ro. Tên cột, API version hoặc service mới không tự hợp thức hóa mục đích mới.

## 14. Collection limitation và data minimization

Hai nguyên tắc liên quan nhưng đặt câu hỏi khác nhau:

- **Collection limitation:** phạm vi và phương thức thu thập có được giới hạn theo nhu cầu không?
- **Data minimization:** mỗi dữ liệu được thu hoặc xử lý có cần thiết, phù hợp và ở mức vừa đủ không?

Ví dụ, tính năng đếm lượt hoàn thành bài học có thể chỉ cần:
~~~json
{
  "event_name": "lesson_completed",
  "properties": {
    "lesson_category": "privacy_basics",
    "completion_bucket": "complete"
  }
}
~~~

Nếu không cần phân tích từng cá nhân, hệ thống không nên tự gửi tên, email, full URL, nội dung câu trả lời và ID thiết bị bền vững chỉ vì SDK mặc định thu được.

Kiểm chứng qua danh mục field được duyệt, schema allowlist, network payload thực tế, số field ngoài danh mục và review định kỳ field không còn consumer. Giảm số cột không phải phép đo đủ: một định danh bền vững hoặc ghi chú tự do có thể tiết lộ nhiều hơn hàng chục trường trạng thái ít nhạy cảm.

## 15. Use, retention and disclosure limitation

Nguyên tắc này yêu cầu kiểm soát dữ liệu được dùng vào việc gì, giữ bao lâu và tiết lộ cho ai.

| Chiều | Câu hỏi | Biện pháp |
| --- | --- | --- |
| Sử dụng | Ai dùng PII cho mục đích nào? | Purpose registry, authorization, policy và audit. |
| Lưu giữ | Khi nào dữ liệu không còn cần? | Retention schedule, TTL, deletion workflow và ngoại lệ được quản lý. |
| Tiết lộ | Dữ liệu gửi cho ai, theo điều kiện nào? | Destination inventory, field allowlist, hợp đồng và kiểm tra bên nhận. |

Service thông báo chỉ cần mã lịch, thời điểm, kênh liên hệ và nội dung nhắc đã giảm chi tiết. Nó không cần toàn bộ hồ sơ sức khỏe. Việc các service cùng tổ chức không tự làm luồng chia sẻ phù hợp.

Chính sách “xóa sau 90 ngày” chưa chứng minh hệ thống xóa đúng. Cần kiểm tra database, read model, cache/search, queue/DLQ, event archive, export, log, analytics, vendor, backup và quy trình restore. Thời hạn cần xác định theo mục đích và nghĩa vụ áp dụng, không có một con số chung cho mọi loại dữ liệu.

## 16. Accuracy and quality – độ chính xác và chất lượng

Dữ liệu sai, lỗi thời hoặc thiếu có thể gây hậu quả quyền riêng tư và nghiệp vụ:
- Sai người đại diện khiến người không có quyền xem hồ sơ trẻ.
- Email lỗi khiến thông tin được gửi nhầm.
- Trạng thái lựa chọn cũ bị migration gán sai.
- Mô hình suy luận sai một thuộc tính nhạy cảm rồi lưu vào hồ sơ.
- Bản ghi lịch sử không phân biệt nguồn và thời điểm cập nhật.

Biện pháp gồm xác minh nguồn, lưu provenance và thời điểm khi cần, có workflow chỉnh sửa, phân biệt giá trị khai báo/xác minh/suy luận, kiểm thử migration và đồng bộ. Không biến score dự đoán thành sự thật đã xác minh nếu chưa có căn cứ.

Có thể đo tỉ lệ hồ sơ có owner/nguồn, lỗi mapping, xung đột định danh, dữ liệu suy luận thiếu nhãn nguồn và tác động lỗi dữ liệu đến quyền truy cập. Dashboard nên dùng thống kê và mã tham chiếu giới hạn, không làm lộ hồ sơ.

## 17. Openness, transparency and notice

Một tổ chức cần cung cấp thông tin để cá nhân hiểu hoạt động xử lý có liên quan. Minh bạch không chỉ là có một trang privacy policy.

Thông tin cần xem xét:
- Ai xử lý dữ liệu và kênh liên hệ phù hợp?
- Mục đích và loại dữ liệu nào được dùng?
- Dữ liệu đến từ cá nhân, thiết bị, tổ chức khác hay suy luận?
- Ai nhận hoặc có quyền truy cập?
- Thời hạn lưu hoặc tiêu chí xác định thời hạn?
- Quyền và cách thực hiện?
- Hoạt động tự động/AI có liên quan không?
- Có thay đổi mục đích, bên nhận hoặc cách xử lý cần thông báo không?

Thông báo cần phù hợp bối cảnh. Ứng dụng sức khỏe có thể giải thích dữ liệu đo nằm trên thiết bị hay server và được chia sẻ với chuyên gia nào. Thông báo cho trẻ em cần ngôn ngữ dễ hiểu và xem xét vai trò người đại diện.

Kiểm thử xem người dùng có tìm thấy thông tin tại thời điểm ra quyết định, có hiểu mục đích và bên nhận, notice có khớp payload thật, và thay đổi SDK/vendor có kích hoạt review hay không.

## 18. Individual participation and access

Cá nhân cần có cơ chế tham gia và thực hiện quyền tương ứng trong bối cảnh và pháp luật áp dụng. Phạm vi quyền, điều kiện và ngoại lệ khác nhau giữa các quy định.

Hệ thống cần:
- Xác minh người yêu cầu và thẩm quyền đại diện phù hợp.
- Tìm dữ liệu theo định danh ở hệ thống liên quan.
- Cung cấp thông tin/dữ liệu đúng phạm vi, không tiết lộ người khác.
- Có quy trình chỉnh sửa, xóa, hạn chế, phản đối hoặc quyền khác khi áp dụng.
- Ghi nhận yêu cầu, thời hạn, trạng thái, ngoại lệ và bằng chứng.
- Đồng bộ xử lý với processor/recipient và bản sao khi cần.
- Có kênh hỗ trợ tiếp cận được.

~~~mermaid
flowchart TD
    A["Tiếp nhận yêu cầu"] --> B["Xác minh danh tính và quyền đại diện"]
    B --> C{"Đủ điều kiện xác minh?"}
    C -->|"Chưa"| D["Hướng dẫn an toàn / bổ sung thông tin phù hợp"]
    C -->|"Có"| E["Tìm kiếm theo data inventory và lineage"]
    E --> F["Xem xét quyền, phạm vi và ngoại lệ"]
    F --> G["Tập hợp phản hồi, giảm dữ liệu của người khác"]
    G --> H["Phê duyệt và cung cấp qua kênh an toàn"]
    H --> I["Ghi bằng chứng và đóng yêu cầu"]
~~~

Một nút “download my data” chỉ là phần giao diện. Năng lực thực tế phụ thuộc khả năng tìm đủ dữ liệu, xác định bản sao, xử lý dữ liệu của người khác và cung cấp an toàn.

## 19. Accountability – trách nhiệm giải trình

Accountability yêu cầu tổ chức có thể chứng minh cách quản lý và bảo vệ PII. Không chỉ tuyên bố có chính sách; cần có quyết định, người chịu trách nhiệm, hồ sơ và bằng chứng.

Ví dụ bằng chứng:
- Data inventory và record of processing phù hợp.
- Mục đích, field justification và phê duyệt thay đổi.
- Data-flow diagram và destination inventory.
- DPIA/PIA, action tracker và quyết định residual risk.
- Quyền truy cập, review, audit và xử lý ngoại lệ.
- Hợp đồng, hướng dẫn processor, đánh giá vendor.
- Retention job, deletion evidence và diễn tập restore.
- Kết quả kiểm thử, sự cố, khắc phục và cải tiến.

Khi thêm trường ngày sinh vào API, product owner nêu mục đích; data owner phân loại; privacy/legal review điều kiện và minh bạch; architecture xác định luồng; engineering kiểm quyền và projection; QA chạy negative tests; data governance cập nhật retention/lineage; người có thẩm quyền quyết định phát hành.

## 20. Information security – an toàn thông tin

An toàn thông tin bảo vệ tính bí mật, toàn vẹn và khả dụng của thông tin. Với PII, các kiểm soát giúp ngăn truy cập, sửa đổi, mất hoặc tiết lộ trái phép.

Nhóm kiểm soát thường gồm:
- Xác thực, authorization và least privilege.
- Phân vùng tenant, network và môi trường.
- Mã hóa khi truyền/lưu và quản trị khóa.
- Quản lý secret, token và service identity.
- Logging/audit có kiểm soát và retention.
- Phát hiện bất thường và ứng phó sự cố.
- Backup, phục hồi và kiểm tra khả năng khôi phục.
- Secure SDLC, kiểm thử và quản lý lỗ hổng.

Security là điều kiện quan trọng nhưng không bao phủ toàn bộ privacy. Hệ thống có mã hóa và MFA vẫn có thể thu quá nhiều dữ liệu, dùng sai mục đích hoặc không cung cấp quyền thực tế cho cá nhân.

## 21. Privacy compliance – tuân thủ privacy

Nguyên tắc này hướng tới việc bảo đảm hoạt động xử lý được xem xét theo yêu cầu privacy áp dụng. Tổ chức cần xác định:
- Quy định, hợp đồng, chính sách và yêu cầu ngành nào áp dụng.
- Ai chịu trách nhiệm theo dõi thay đổi.
- Mục đích và điều kiện xử lý có phù hợp không.
- Thông báo, quyền, lưu giữ, chuyển dữ liệu và sự cố được triển khai thế nào.
- Cách kiểm toán, chứng minh và xử lý không phù hợp.

ISO/IEC 29100 có thể giúp cấu trúc tư duy và kiểm soát, nhưng không thay thế luật bảo vệ dữ liệu. Ngược lại, chỉ trích dẫn luật trong policy cũng chưa chứng minh hệ thống triển khai đúng. Cần liên kết yêu cầu, nguyên tắc, control cụ thể, owner, bằng chứng và phương pháp kiểm tra.

## 22. Ánh xạ nguyên tắc vào vòng đời dữ liệu

| Giai đoạn | Nguyên tắc liên quan | Ví dụ hoạt động |
| --- | --- | --- |
| Thiết kế | Purpose, accountability, privacy compliance | Xác định mục đích, owner và review. |
| Thu thập | Collection limitation, minimization, choice | Giảm trường, lựa chọn phù hợp, schema allowlist. |
| Sử dụng | Purpose, security, accuracy | Authorization theo nhiệm vụ, validation. |
| Minh bạch | Openness, transparency, notice | Notice đúng thời điểm và khớp data flow. |
| Chia sẻ | Use/retention/disclosure limitation, accountability | Inventory người nhận, field mapping, hợp đồng. |
| Lưu trữ | Retention limitation, information security | Retention, phân quyền, mã hóa, backup. |
| Xóa | Retention limitation, individual access, accountability | Xóa xuyên hệ thống, xác minh bản sao. |
| Kiểm thử | Accountability, accuracy, privacy compliance | Regression tests, DPIA/PIA review, evidence. |
| Sự cố | Information security, accountability, transparency | Cô lập, giảm tác động, đánh giá thông báo. |

Các nguyên tắc giao thoa và bổ trợ nhau. Bảng định hướng phân tích, không phải mọi hoạt động đều cần cùng một kiểm soát.

## 23. Ví dụ thực tế: ứng dụng quản lý lịch hẹn sức khỏe

Giả định ứng dụng cho phép đặt lịch tư vấn, nhận nhắc lịch và chia sẻ thông tin với chuyên gia được lựa chọn.

### 23.1. Các bên và vai trò giả định

| Bên | Vai trò giả định |
| --- | --- |
| Người đặt lịch | PII principal đối với dữ liệu của họ. |
| Đơn vị vận hành ứng dụng | Có thể là controller cho mục đích và phương tiện do mình quyết định. |
| Nhà cung cấp cloud | Có thể là processor cho dịch vụ lưu trữ theo chỉ dẫn. |
| Nhà cung cấp SMS | Có thể là processor khi chỉ chuyển thông báo theo chỉ dẫn. |
| Chuyên gia/cơ sở chăm sóc | Vai trò phụ thuộc mục đích và quyết định của hoạt động cụ thể. |
| Nhà cung cấp analytics | Cần đánh giá vai trò theo việc xử lý thay mặt hay tự quyết định mục đích. |

Đây là ví dụ học tập. Phải xác định vai trò thật dựa trên hoạt động và thỏa thuận, không tự động sao chép nhãn từ ví dụ.

### 23.2. Data flow giản lược

~~~mermaid
flowchart LR
    A["PII principal"] --> B["Ứng dụng đặt lịch"]
    B --> C["API / controller service"]
    C --> D[("Database")]
    C --> E["Notification processor"]
    E --> F["SMS provider"]
    C --> G["Chuyên gia được phân quyền"]
    C --> H["Analytics theo mục đích"]
    D --> I["Backup / retention"]
    J["Quyền truy cập / xóa"] --> C
~~~

### 23.3. Áp dụng nguyên tắc

- **Mục đích:** dùng mã lịch và kênh liên hệ để gửi nhắc; không gửi chẩn đoán vào SMS nếu không cần.
- **Giới hạn thu thập:** không yêu cầu thông tin sức khỏe nếu chỉ cần tạo lịch.
- **Tối thiểu hóa:** notification service nhận mã lịch, giờ và kênh; không nhận hồ sơ đầy đủ.
- **Minh bạch:** thông báo rõ bên nhận và loại thông tin được chia sẻ.
- **Lựa chọn:** điều chỉnh kênh nhắc theo điều kiện áp dụng.
- **Bảo mật:** quyền xem theo actor, chuyên gia, nhiệm vụ và tài nguyên.
- **Chất lượng:** xác minh liên hệ và trạng thái lịch.
- **Lưu giữ:** dữ liệu lịch, log và bản sao có chính sách riêng.
- **Quyền chủ thể:** workflow truy cập/chỉnh sửa/xóa phù hợp.
- **Trách nhiệm:** lưu owner, mapping, test và quyết định.

### 23.4. Ca kiểm thử

1. Người dùng A không thể đọc lịch của người dùng B.
2. SMS provider không nhận chẩn đoán hoặc ghi chú khám.
3. Khi thay đổi lựa chọn kênh nhắc, job nền áp dụng trạng thái phù hợp.
4. Export chỉ trả trường người yêu cầu được phép truy cập.
5. Yêu cầu xóa xử lý các bảng, cache và destination thuộc phạm vi.
6. Audit log không ghi raw hồ sơ hoặc token.
7. Nhà cung cấp không có quyền truy cập ngoài vai trò.
8. Khi service thay schema, regression test vẫn chặn trường dư.

## 24. Áp dụng thuật ngữ vào data inventory và kiến trúc

Một inventory tốt ghi được vai trò và đường đi dữ liệu.

| Trường inventory | Nội dung |
| --- | --- |
| Data asset/flow ID | Mã dataset, event hoặc luồng. |
| PII category | Nhóm dữ liệu và độ nhạy. |
| PII principal category | Người dùng, nhân viên, trẻ em, người liên hệ. |
| Controller | Bên quyết định mục đích/phương tiện theo hoạt động. |
| Processor | Bên xử lý thay mặt theo chỉ dẫn, nếu có. |
| Recipient/third party | Bên nhận/khác theo định nghĩa và bối cảnh. |
| Purpose | Mục đích cụ thể và phiên bản chính sách. |
| Source/destination | Nguồn, service, API, kho, vùng xử lý. |
| Processing conditions | Điều kiện áp dụng và owner đánh giá. |
| Access policy | Actor, action, resource, tenant, scope. |
| Retention/deletion | Thời hạn, trigger xóa và đích cần xử lý. |
| Transparency/rights | Notice và workflow quyền tương ứng. |
| Controls/evidence | Test, audit, contract, DPIA/PIA, monitoring. |

Ví dụ bản ghi YAML:
~~~yaml
data_flow_id: appointment-reminder-01
data_categories:
  - contact_identifier
  - appointment_reference
pii_principal_categories:
  - registered_customer
controller:
  organization: appointment-platform
  purpose: send_appointment_reminders
processors:
  - provider: sms-gateway
    activity: transmit_minimized_notification
recipients:
  - customer_selected_contact_channel
allowed_fields:
  - appointment_ref
  - scheduled_time
  - contact_channel
excluded_fields:
  - diagnosis
  - clinical_notes
retention_policy: reminder-retention
controls:
  - server_side_authorization
  - field_allowlist
  - deletion_workflow
  - audit_metadata
~~~

Đây là cấu trúc minh họa, không phải schema tiêu chuẩn bắt buộc. Không hard-code tên vai trò vào hệ thống mà thiếu quy trình review khi quan hệ hoặc luồng thay đổi.

## 25. ISO/IEC 29100 trong quan hệ với các tiêu chuẩn khác

Các tài liệu ISO về bảo mật và privacy giải quyết những lớp vấn đề khác nhau. Bảng sau là bản đồ khái niệm, không phải danh mục phiên bản mới nhất hay tuyên bố chứng nhận.

| Tiêu chuẩn/khung | Vai trò khái quát | Cách dùng cùng privacy framework |
| --- | --- | --- |
| ISO/IEC 29100 | Khung privacy, thuật ngữ, vai trò và nguyên tắc | Cung cấp ngôn ngữ và chủ đề để xác định yêu cầu. |
| ISO/IEC 27001 | Yêu cầu cho hệ thống quản lý an toàn thông tin (ISMS) | Quản trị rủi ro an toàn thông tin liên quan bảo vệ PII. |
| ISO/IEC 27002 | Hướng dẫn kiểm soát an toàn thông tin | Tham khảo biện pháp kiểm soát kỹ thuật/tổ chức. |
| ISO/IEC 27701 | Hệ thống quản lý thông tin quyền riêng tư (PIMS) | Hỗ trợ quản trị privacy theo phạm vi tiêu chuẩn. |
| ISO/IEC 27018 | Hướng dẫn bảo vệ PII trong public cloud ở phạm vi liên quan | Tham khảo kiểm soát cloud. |
| ISO/IEC 29134 | Hướng dẫn đánh giá tác động quyền riêng tư | Hỗ trợ phương pháp DPIA/PIA. |

Tên, phạm vi, phiên bản và quan hệ giữa các tiêu chuẩn có thể thay đổi qua các kỳ sửa đổi. Khi xây chính sách hoặc hợp đồng chính thức, cần tra cứu catalog và bản tiêu chuẩn tổ chức áp dụng.

### 25.1. Framework và management system khác nhau

- **Framework:** tổ chức khái niệm, vai trò, nguyên tắc hoặc miền vấn đề để hướng dẫn thiết kế và đánh giá.
- **Management system standard:** mô tả yêu cầu về hệ thống quản lý như chính sách, vai trò, hoạch định, vận hành, đánh giá và cải tiến.
- **Technical standard/guideline:** cung cấp yêu cầu hoặc hướng dẫn kỹ thuật cho miền cụ thể.

Không nên mặc định mọi tiêu chuẩn ISO cùng loại hoặc đều có một chứng nhận duy nhất. Cần xác định mục tiêu, nội dung tiêu chuẩn, chương trình đánh giá và phạm vi.

## 26. Lộ trình áp dụng trong tổ chức

1. **Xác định phạm vi:** sản phẩm, tổ chức, khu vực pháp lý, dữ liệu, nhóm người và hệ thống.
2. **Thống nhất thuật ngữ:** tạo glossary dùng chung cho PII principal, controller, processor, recipient, purpose và processing.
3. **Lập data inventory:** kiểm kê dữ liệu, nguồn, đích, luồng, vai trò và thời hạn.
4. **Đối chiếu nguyên tắc:** tìm khoảng cách về mục đích, thu thập, minimization, minh bạch, quyền, lưu giữ và bảo mật.
5. **Ánh xạ yêu cầu:** liên kết nguyên tắc với luật, hợp đồng, chính sách và yêu cầu ngành.
6. **Chọn kiểm soát:** thiết kế kỹ thuật và quy trình theo rủi ro.
7. **Gán owner:** phân rõ người quyết định, thực thi, xác minh và chấp nhận rủi ro.
8. **Thử nghiệm:** API, SDK, event, quyền truy cập, retention, deletion, notice và vendor.
9. **Theo dõi:** metric, audit, sự cố, thay đổi bên nhận và yêu cầu của chủ thể.
10. **Cải tiến:** sửa kiểm soát khi sản phẩm, dữ liệu, quy định hoặc công nghệ thay đổi.

### 26.1. Mẫu gap analysis

| Nguyên tắc | Câu hỏi đánh giá | Khoảng cách minh họa | Hành động | Bằng chứng |
| --- | --- | --- | --- | --- |
| Purpose specification | Mọi flow có mục đích rõ? | Một số event chỉ ghi analytics | Viết purpose statement và field mapping | Registry và data-flow review |
| Minimization | API có trả field dư? | Entity serialize toàn bộ | Tạo DTO allowlist | Contract negative tests |
| Transparency | Notice có khớp SDK? | SDK thu thêm referrer | Sửa collector và review notice | Network capture và notice version |
| Retention | Dataset có job xóa? | Cache chưa có TTL | Thiết lập TTL và deletion test | Job report và cache test |
| Accountability | Ai phê duyệt vendor? | Không rõ owner | Quy trình vendor approval | RACI và review evidence |

Gap analysis cần phân biệt không áp dụng, chưa đánh giá, đã định nghĩa, đã triển khai và đã kiểm chứng. Không đánh dấu đạt chỉ vì có dự án hoặc ticket.

## 27. Đo lường và cải tiến theo nguyên tắc

| Nguyên tắc | Ví dụ metric | Cảnh báo diễn giải |
| --- | --- | --- |
| Consent and choice | Tỉ lệ test lựa chọn và rút lại đạt | Không tối ưu tỷ lệ đồng ý. |
| Purpose | Tỉ lệ flow có purpose/owner được xác minh | Không tự chứng minh mục đích hợp lệ. |
| Collection limitation | Số field ngoài danh mục trong payload | Phụ thuộc coverage giám sát. |
| Data minimization | Tỉ lệ endpoint/event qua field allowlist | Không chỉ đếm số trường. |
| Use/retention/disclosure | Tỉ lệ đích nhận/dataset có retention được kiểm chứng | Có policy không có nghĩa đã xóa. |
| Accuracy/quality | Tỉ lệ lỗi mapping/định danh được xác minh | Không làm lộ hồ sơ trong báo cáo. |
| Transparency | Kết quả kiểm thử khả năng hiểu notice | Đánh giá theo nhóm và bối cảnh. |
| Individual access | Tỉ lệ yêu cầu hợp lệ xử lý theo hạn áp dụng | Báo cả backlog và trạng thái chưa xác minh. |
| Accountability | Tỉ lệ action rủi ro cao có bằng chứng đóng | Đóng ticket không đồng nghĩa hiệu lực. |
| Information security | Coverage test quyền truy cập dữ liệu nhạy cảm | Security metric không đại diện toàn bộ privacy. |
| Privacy compliance | Tỉ lệ hoạt động được sàng lọc nghĩa vụ | Cần owner và phạm vi rõ. |

Metrics phải dùng dữ liệu tối thiểu và có quyền truy cập phù hợp. Đo hiệu quả privacy không nên tạo kho dữ liệu giám sát chi tiết mới.

## 28. Lỗi thường gặp khi dùng thuật ngữ và framework

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Coi PII chỉ là họ tên/email | Bỏ sót ID, vị trí, cookie và dữ liệu suy luận | Đánh giá khả năng nhận dạng/liên kết theo bối cảnh. |
| Gọi mọi vendor là processor | Bỏ qua bên có thể tự quyết định mục đích | Phân tích hoạt động và vai trò thực tế. |
| Gọi dữ liệu giả danh là anonymous | Có thể còn bảng ánh xạ/auxiliary data | Review khả năng liên kết và tái nhận dạng. |
| Đồng nhất controller với người sở hữu database | Quyết định mục đích/phương tiện không luôn trùng quyền hạ tầng | Đánh giá từng hoạt động xử lý. |
| Coi recipient luôn là third party | Nhầm vai trò trong khung và bối cảnh | Dùng đúng định nghĩa và quan hệ. |
| Chỉ làm privacy policy | Không bảo đảm hệ thống thực thi đúng | Map nguyên tắc vào control, test và evidence. |
| Coi ISO 29100 là luật | Tiêu chuẩn không thay mọi nghĩa vụ pháp lý | Làm legal mapping riêng. |
| Coi ISO 29100 là chứng nhận PIMS | Nhầm framework với management system | Xác định mục tiêu và tiêu chuẩn tương ứng. |
| Gắn mọi hoạt động với consent | Có thể sai cơ sở/điều kiện xử lý | Phân tích theo luật và bối cảnh. |
| Coi security là đủ cho privacy | Thu dư, mục đích sai, retention và quyền vẫn sai | Đánh giá toàn bộ vòng đời. |
| Không cập nhật vai trò khi hệ thống đổi | Data flow và quan hệ có thể đổi | Review glossary, inventory và hợp đồng. |

## 29. Checklist triển khai

- [ ] Đã thống nhất glossary về PII, PII principal, controller, processor, recipient, third party và processing.
- [ ] Đã xác định PII theo khả năng nhận dạng trực tiếp/gián tiếp và ngữ cảnh liên kết.
- [ ] Mỗi data flow có mục đích, nguồn, đích, loại dữ liệu và owner rõ.
- [ ] Vai trò controller/processor/recipient được xác định theo hoạt động, không chỉ theo tên hợp đồng.
- [ ] Nguyên tắc privacy được ánh xạ vào quy trình và kiểm soát cụ thể.
- [ ] Đã đánh giá giới hạn thu thập và minimization cho field, event và endpoint.
- [ ] Notice phù hợp nhóm người dùng và khớp data flow thật.
- [ ] Điều kiện lựa chọn/đồng ý khi áp dụng được thực thi ở client, API, queue và destination.
- [ ] Có kiểm soát purpose, quyền truy cập và disclosure ở từng service/người nhận.
- [ ] Retention bao phủ database, cache, event, log, backup và vendor.
- [ ] Có quy trình thực thi quyền của PII principal và bằng chứng xử lý.
- [ ] Có kiểm tra độ chính xác, nguồn gốc và dữ liệu suy luận.
- [ ] Security được áp dụng nhưng không thay thế minimization, mục đích và quyền.
- [ ] Có accountability: owner, phê duyệt, audit, test và residual risk.
- [ ] Đã ánh xạ framework với quy định/tiêu chuẩn áp dụng riêng.
- [ ] Có metric, lịch rà soát và trigger đánh giá lại khi dữ liệu, mục đích, công nghệ hoặc bên nhận thay đổi.

## 30. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Hệ thống chỉ lưu mã customer_8F2A thay cho họ tên. Vì sao mã này vẫn có thể là PII?

*Gợi ý:* khả năng liên kết qua bảng ánh xạ, tài khoản, log hoặc nguồn khác.

**Câu hỏi 2.** Nhà cung cấp cloud xử lý dữ liệu theo chỉ dẫn, nhưng đồng thời dùng telemetry riêng cho mục đích sản phẩm do họ quyết định. Có thể gán một vai trò duy nhất cho nhà cung cấp trong mọi hoạt động không?

*Gợi ý:* phân tích từng hoạt động và quyền quyết định thực tế.

**Câu hỏi 3.** Vì sao privacy notice đầy đủ không tự chứng minh hoạt động xử lý phù hợp?

*Gợi ý:* minh bạch là một nguyên tắc; còn phải xét mục đích, điều kiện xử lý, minimization, quyền và thực thi.

**Câu hỏi 4.** Pseudonymization khác anonymization thế nào?

*Gợi ý:* thông tin bổ sung, khả năng liên kết và bối cảnh nhận dạng.

**Câu hỏi 5.** Tổ chức mã hóa mọi database nhưng thu GPS liên tục dù chỉ cần tỉnh/thành để tính báo cáo. Nguyên tắc nào đang bị bỏ qua?

*Gợi ý:* collection limitation, data minimization và purpose specification.

**Câu hỏi 6.** Vì sao ISO/IEC 29100 không thay thế việc xác định nghĩa vụ pháp lý theo từng quốc gia?

*Gợi ý:* khung tham chiếu và luật có phạm vi, định nghĩa, quyền và hệ quả pháp lý khác nhau.

## 31. Bài tập thực hành: xây glossary và data-flow theo ISO/IEC 29100

Một nền tảng học trực tuyến phục vụ người lớn và có thể có học sinh chưa thành niên. Hệ thống thu tài khoản, email, tiến độ học, bài làm, ảnh đại diện, thông tin người chăm sóc và event analytics. Dịch vụ sử dụng cloud storage, email provider, analytics SDK và AI để gợi ý nội dung.

Hãy thực hiện:

1. Lập glossary cho PII, PII principal, controller, processor, recipient, third party, processing và disclosure.
2. Xác định nhóm PII trực tiếp, gián tiếp, dữ liệu suy luận và dữ liệu có thể liên kết.
3. Vẽ data flow từ người học/ứng dụng tới API, database, cloud, email, analytics và AI service.
4. Phân tích vai trò từng tổ chức cho từng luồng; không gán vai trò chỉ theo tên vendor.
5. Ánh xạ 11 nguyên tắc privacy vào yêu cầu thiết kế cụ thể.
6. Đề xuất cách giảm event analytics để không gửi câu trả lời, URL đầy đủ hoặc ID bền vững nếu không cần.
7. Xây retention và deletion mapping cho database, storage, analytics, AI input/output và backup.
8. Viết tối thiểu tám ca kiểm thử cho quyền truy cập, lựa chọn, field allowlist, chia sẻ, notice và xóa.
9. Xác định nội dung cần đánh giá riêng theo pháp luật khi xử lý dữ liệu trẻ em hoặc chuyển dữ liệu cho nhà cung cấp.
10. Xây gap analysis có owner, bằng chứng, trạng thái và lịch rà soát.

**Tiêu chí hoàn thành:** dùng thuật ngữ nhất quán, nhận diện đúng dữ liệu và vai trò, chuyển nguyên tắc thành kiểm soát có thể kiểm chứng và giải thích giới hạn của ISO/IEC 29100 trong mối quan hệ với luật và các tiêu chuẩn khác.

## 32. Kết luận

**ISO/IEC 29100 và thuật ngữ privacy** cung cấp ngôn ngữ chung để tổ chức nhận diện PII, hiểu vai trò các bên và đặt hoạt động xử lý trong một tập nguyên tắc quyền riêng tư có cấu trúc. Thuật ngữ PII principal, controller, processor, recipient và third party giúp làm rõ ai có dữ liệu, ai quyết định, ai xử lý thay mặt và dữ liệu đi tới đâu.

Giá trị của framework xuất hiện khi nguyên tắc được chuyển thành quyết định và bằng chứng: mục đích rõ, dữ liệu tối thiểu, minh bạch, quyền được thực thi, chia sẻ có kiểm soát, retention và xóa đúng, bảo mật phù hợp và trách nhiệm giải trình. Tổ chức cần kết hợp khung này với luật áp dụng và tiêu chuẩn chuyên biệt, đồng thời rà soát khi sản phẩm, dữ liệu, công nghệ hoặc quan hệ nhà cung cấp thay đổi.

