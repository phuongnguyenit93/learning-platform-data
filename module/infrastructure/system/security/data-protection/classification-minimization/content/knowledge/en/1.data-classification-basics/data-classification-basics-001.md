# Data classification là gì?

**Data classification (phân loại dữ liệu)** là quá trình xác định dữ liệu có mức độ nhạy cảm và tầm quan trọng như thế nào, sau đó gán một **mức phân loại** để quyết định cách thu thập, truy cập, sử dụng, lưu trữ, chia sẻ, ghi log, sao chép và xóa dữ liệu đó. Mức phân loại thường được xác định từ tác động có thể xảy ra khi dữ liệu bị lộ, bị sử dụng sai mục đích, bị sửa đổi trái phép hoặc không còn sẵn sàng khi cần.

Ví dụ, một bài hướng dẫn đã công bố công khai có thể được phép chia sẻ rộng rãi; địa chỉ email gắn với nội dung yêu cầu hỗ trợ của khách hàng cần giới hạn người xem; còn khóa truy cập hệ thống sản xuất phải được bảo vệ rất nghiêm ngặt. Cả ba đều là dữ liệu, nhưng hậu quả nếu bị lộ không giống nhau.

Trong phạm vi **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, phân loại là điểm xuất phát để thiết kế chính sách bảo vệ và **tối thiểu hóa dữ liệu**: biết mình đang có gì, dữ liệu nhạy cảm đến đâu, phục vụ mục đích gì và ai thực sự cần sử dụng. Nhãn phân loại chỉ có giá trị khi dẫn đến những biện pháp xử lý phù hợp trong toàn bộ vòng đời dữ liệu.

## 1. Vì sao cần phân loại dữ liệu?

Nếu tất cả dữ liệu được xử lý giống nhau, tổ chức dễ rơi vào hai tình huống: bảo vệ quá ít đối với dữ liệu nhạy cảm hoặc áp dụng kiểm soát nặng nề đối với thông tin vốn có thể công khai. Phân loại giúp đưa ra quyết định theo rủi ro thay vì theo cảm tính.

Các mục tiêu chính gồm:

- **Bảo vệ đúng mức:** giới hạn truy cập, mã hóa, giám sát và kiểm soát chia sẻ theo mức độ nhạy cảm.
- **Giảm phạm vi bị ảnh hưởng khi có sự cố:** xác định dữ liệu nào cần ưu tiên cô lập, kiểm tra và xử lý nếu hệ thống bị xâm nhập.
- **Hỗ trợ tuân thủ:** nhận diện dữ liệu chịu ràng buộc từ pháp luật, hợp đồng hoặc chính sách nội bộ; yêu cầu cụ thể phụ thuộc bối cảnh tổ chức.
- **Giảm thu thập và lưu giữ không cần thiết:** chỉ giữ dữ liệu phù hợp với mục đích và thời hạn đã xác định.
- **Phối hợp giữa các nhóm:** người phát triển, vận hành, bảo mật, hỗ trợ khách hàng và chủ sở hữu dữ liệu có chung ngôn ngữ khi đánh giá rủi ro.

Phân loại thường quan tâm nhiều đến **tính bí mật (confidentiality)**, nhưng đánh giá mức độ quan trọng cũng có thể xét đến **tính toàn vẹn (integrity)** và **tính sẵn sàng (availability)**. Chẳng hạn, dữ liệu cấu hình triển khai có thể không chứa thông tin cá nhân nhưng vẫn cần bảo vệ vì bị chỉnh sửa trái phép có thể làm gián đoạn dịch vụ.

## 2. Phân loại khác với những hoạt động liên quan như thế nào?

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Data discovery** – phát hiện dữ liệu | Dữ liệu đang tồn tại ở đâu? | Tìm bảng khách hàng, object storage, bản xuất CSV và log. |
| **Data inventory** – kiểm kê dữ liệu | Chúng ta sở hữu những tập dữ liệu nào, ai phụ trách, dữ liệu đi đến đâu? | Lập danh mục bảng, API, kho sao lưu, người sở hữu và luồng chia sẻ. |
| **Data classification** – phân loại | Mức độ nhạy cảm/tác động của dữ liệu là gì? | Xác định bảng yêu cầu hỗ trợ thuộc mức Mật. |
| **Data labeling** – gắn nhãn | Làm thế nào ghi nhận và truyền đạt mức phân loại? | Gắn nhãn CONFIDENTIAL vào metadata của tập dữ liệu. |
| **Data handling** – quy tắc xử lý | Phải bảo vệ dữ liệu theo nhãn bằng cách nào? | Chỉ cho nhóm hỗ trợ có thẩm quyền truy cập và che email trên giao diện khác. |
| **Data minimization** – tối thiểu hóa | Dữ liệu nào thực sự cần cho mục đích đã xác định? | Không yêu cầu ngày sinh khi chỉ cần email để phản hồi hỗ trợ. |

Các hoạt động liên kết thành một chuỗi. Nếu không kiểm kê được bản sao của một cơ sở dữ liệu, việc phân loại bảng gốc chưa bảo vệ được dữ liệu nằm trong bản sao đó. Tương tự, gắn nhãn nhưng không thay đổi quyền truy cập hay cách ghi log thì vẫn chưa tạo ra kiểm soát bảo mật thực tế.

## 3. Dữ liệu nào cần được phân loại?

Phạm vi không chỉ gồm các bảng trong cơ sở dữ liệu. Bất kỳ nơi nào chứa, truyền hoặc tạo ra dữ liệu đều cần được xem xét:

- **Dữ liệu có cấu trúc:** bảng quan hệ, bản ghi giao dịch, cột email, định danh khách hàng.
- **Dữ liệu phi cấu trúc:** tài liệu, ảnh, nội dung trò chuyện, tệp đính kèm, bản ghi âm.
- **Dữ liệu vận hành:** log ứng dụng, trace, thông điệp lỗi, bản dump, dữ liệu quan sát hệ thống.
- **Dữ liệu trao đổi:** request/response API, file xuất, email, hàng đợi, dữ liệu gửi cho đối tác.
- **Dữ liệu phát sinh:** báo cáo phân tích, dữ liệu tổng hợp, bản sao lưu, bản sao môi trường thử nghiệm, tập dữ liệu huấn luyện.
- **Bí mật kỹ thuật:** API key, token, khóa mật mã, mật khẩu hoặc thông tin xác thực.

Một tập dữ liệu có thể chứa nhiều trường với mức nhạy cảm khác nhau. Chẳng hạn, bảng yêu cầu hỗ trợ chứa mã yêu cầu thông thường, email khách hàng và tệp đính kèm giấy tờ định danh. Có thể phân loại đến **cấp trường** để xử lý chính xác hơn, nhưng nếu cấp quyền đọc toàn bộ bảng hoặc xuất tất cả trường vào một file, **bản xuất phải được bảo vệ theo dữ liệu nhạy cảm nhất mà nó chứa**.

Mức phân loại cũng phụ thuộc **ngữ cảnh**. Một mã đơn hàng có thể ít nhạy cảm khi đứng riêng lẻ nhưng có thể giúp nhận diện người mua khi ghép với bảng tài khoản. Số lượng lớn dữ liệu ít nhạy cảm khi kết hợp đôi khi tạo ra rủi ro cao hơn từng bản ghi riêng biệt.

## 4. Một mô hình mức phân loại tham khảo

Không có một hệ thống tên nhãn duy nhất áp dụng cho mọi tổ chức. Mô hình bốn mức dưới đây là ví dụ để học và thiết kế chính sách; tên mức, tiêu chí và biện pháp thực tế phải do tổ chức phê duyệt.

| Mức | Ý nghĩa | Ví dụ | Hướng xử lý điển hình |
| --- | --- | --- | --- |
| **PUBLIC – Công khai** | Thông tin được phép công bố; việc tiết lộ đúng bản đã phê duyệt có tác động thấp. | Trang trợ giúp đã xuất bản, thông cáo công khai. | Được chia sẻ theo kênh công bố chính thức; vẫn kiểm soát tính toàn vẹn và quy trình phát hành. |
| **INTERNAL – Nội bộ** | Chỉ phục vụ công việc nội bộ; tiết lộ có thể gây bất tiện hoặc ảnh hưởng hoạt động. | Hướng dẫn vận hành thông thường, sơ đồ nhóm chưa công bố. | Xác thực người dùng; giới hạn chia sẻ trong phạm vi công việc. |
| **CONFIDENTIAL – Mật** | Tiết lộ hoặc dùng sai có thể ảnh hưởng đáng kể đến khách hàng, nhân viên hoặc doanh nghiệp. | Hồ sơ yêu cầu hỗ trợ chứa dữ liệu cá nhân, thông tin hợp đồng chưa công khai. | Phân quyền theo vai trò và nhu cầu công việc, mã hóa phù hợp, kiểm soát xuất/chia sẻ, che dữ liệu khi hiển thị. |
| **RESTRICTED – Hạn chế nghiêm ngặt** | Tiết lộ hoặc lạm dụng có thể gây hậu quả đặc biệt nghiêm trọng. | Khóa bí mật sản xuất, thông tin xác thực, tài liệu nhận dạng nhạy cảm theo ngữ cảnh. | Truy cập rất hạn chế, quản lý bí mật chuyên dụng khi phù hợp, giám sát truy cập, hạn chế bản sao và kênh truyền. |

### Chọn mức dựa trên điều gì?

Khi phân loại, người chịu trách nhiệm dữ liệu nên đánh giá đồng thời:

1. **Hậu quả của việc lộ lọt:** ai có thể chịu thiệt hại, mức độ ảnh hưởng và khả năng khắc phục?
2. **Hậu quả của sửa đổi hoặc mất dữ liệu:** lỗi có thể làm sai giao dịch, quyết định hoặc vận hành ở mức nào?
3. **Khả năng nhận diện cá nhân:** thông tin có trực tiếp nhận diện một người, hoặc có thể tái nhận diện khi kết hợp với dữ liệu khác không?
4. **Nghĩa vụ áp dụng:** có ràng buộc pháp luật, hợp đồng, cam kết khách hàng hoặc chính sách nội bộ không?
5. **Mục đích và phạm vi sử dụng:** ai cần dữ liệu, vì sao cần, có truyền cho bên thứ ba hoặc vượt ra ngoài môi trường hiện tại không?
6. **Ngữ cảnh tập hợp:** bản ghi riêng lẻ, dữ liệu đã tổng hợp và dữ liệu ghép nhiều nguồn có thể có rủi ro khác nhau.

Ví dụ, “dữ liệu cá nhân” là một **thuộc tính/loại dữ liệu** cần nhận diện, không mặc nhiên đồng nghĩa với đúng một mức phân loại trong mọi trường hợp. Mức cụ thể phải dựa trên nội dung, rủi ro và chính sách áp dụng. Ngược lại, một khóa API không chứa dữ liệu cá nhân nhưng vẫn có thể ở mức RESTRICTED vì kẻ tấn công có thể dùng nó để truy cập hệ thống.

Nếu chưa xác định được mức phù hợp, nên tạm áp dụng biện pháp bảo vệ thận trọng và chuyển cho **chủ sở hữu dữ liệu** quyết định. Việc hạ mức phân loại phải có đánh giá và phê duyệt, không tự động xảy ra chỉ vì dữ liệu đã được sao chép, mã hóa hoặc che một phần.

## 5. Ví dụ phân loại trong một hệ thống thực tế

Giả sử một ứng dụng có chức năng đăng câu hỏi thường gặp và tiếp nhận yêu cầu hỗ trợ của khách hàng.

| Tài sản dữ liệu | Phân loại minh họa | Lý do |
| --- | --- | --- |
| Bài FAQ đã duyệt và xuất bản | PUBLIC | Được phép công khai đúng phiên bản đã phát hành. |
| Bản nháp quy trình hỗ trợ nội bộ | INTERNAL | Chỉ dành cho nhân viên trước khi công bố. |
| Ticket gồm email và nội dung khách hàng gửi | CONFIDENTIAL | Có thể chứa thông tin cá nhân hoặc nội dung riêng tư. |
| Ảnh giấy tờ định danh khách hàng đính kèm ticket | RESTRICTED | Rủi ro cao hơn do thông tin định danh nhạy cảm theo bối cảnh. |
| Khóa truy cập dịch vụ lưu ticket trên production | RESTRICTED | Lộ khóa có thể dẫn đến truy cập hoặc thao tác trái phép. |
| Log vô tình chứa nguyên token truy cập | RESTRICTED | Mức bảo vệ được quyết định bởi nội dung thực tế, không phải tên “log”. |
| Báo cáo số ticket theo tháng, không chứa định danh | INTERNAL; có thể xem xét PUBLIC | Cần kiểm tra khả năng suy ra danh tính và quyền công bố trước khi hạ mức. |

Hai lưu ý quan trọng:

- **Mã hóa không làm giảm mức phân loại** của dữ liệu gốc. Nó là biện pháp bảo vệ dữ liệu theo mức đã chọn.
- **Masking (che một phần) không tự động biến dữ liệu gốc thành công khai.** Ví dụ giao diện hiển thị email thành “n***@example.com” nhưng bảng gốc vẫn chứa email đầy đủ. Chỉ một bản biến đổi được đánh giá độc lập, giảm rủi ro đủ mức và được phê duyệt mới có thể mang nhãn thấp hơn.

## 6. Quy trình phân loại từ kiểm kê đến áp dụng chính sách

~~~mermaid
flowchart TD
    A["Phát hiện và kiểm kê dữ liệu"] --> B["Xác định chủ sở hữu và mục đích"]
    B --> C["Đánh giá nội dung, tác động và nghĩa vụ"]
    C --> D["Gán mức phân loại và metadata"]
    D --> E["Áp dụng kiểm soát theo mức"]
    E --> F["Theo dõi bản sao và dữ liệu phát sinh"]
    F --> G["Rà soát, lưu giữ và xóa"]
    G -->|Đổi mục đích, nội dung, người nhận hoặc rủi ro| C
~~~

**Bước 1 – Phát hiện và kiểm kê.** Xác định nguồn dữ liệu, định dạng, vị trí lưu trữ, luồng truyền, môi trường xử lý và các bản sao. Ghi nhận cả hệ thống chính, log, sao lưu, tệp xuất, môi trường phát triển và kiểm thử.

**Bước 2 – Xác định chủ sở hữu và mục đích.** Mỗi tài sản nên có **data owner** chịu trách nhiệm quyết định cách dùng, mức phân loại và thời hạn lưu giữ. Ghi rõ mục đích nghiệp vụ; nếu không giải thích được vì sao một trường cần được thu thập thì đó là tín hiệu để xem xét loại bỏ.

**Bước 3 – Đánh giá rủi ro.** Xem cấu trúc và mẫu nội dung thích hợp, người liên quan, khả năng ghép nối, mức thiệt hại khi lộ hoặc bị sửa. Với dữ liệu nhạy cảm, chỉ người được phép mới nên tiếp cận mẫu thực tế; quá trình rà soát cũng phải tuân thủ kiểm soát truy cập.

**Bước 4 – Gán mức và ghi metadata.** Lưu nhãn ở vị trí có thể kiểm tra được, chẳng hạn data catalog, cấu hình tài sản, metadata lưu trữ hoặc hệ thống quản trị dữ liệu. Nhãn cần gắn được với tài sản cụ thể, không chỉ nằm trong tài liệu chính sách chung.

**Bước 5 – Áp dụng kiểm soát.** Dựa vào nhãn để thiết lập phân quyền, che dữ liệu, kênh chia sẻ, bảo vệ log, quy định sử dụng dữ liệu thật trong kiểm thử, quy tắc sao lưu và phương án xóa.

**Bước 6 – Theo dõi dữ liệu phát sinh.** Bản sao, bản xuất và dữ liệu ghép phải được đánh giá lại theo nội dung thực tế. Khi chưa có bằng chứng cho phép hạ mức, hãy kế thừa mức bảo vệ cao nhất của dữ liệu được đưa vào.

**Bước 7 – Rà soát theo thay đổi và kết thúc vòng đời.** Đánh giá lại khi xuất hiện trường dữ liệu mới, mục đích sử dụng mới, tích hợp đối tác, thay đổi quyền truy cập, hoặc phát hiện đường tái nhận diện. Khi hết nhu cầu và hết thời hạn áp dụng, tiến hành xóa theo chính sách, tính đến cả bản sao lưu và các hệ thống phụ thuộc.

### Ví dụ metadata cho một tập dữ liệu

Metadata sau minh họa việc mô tả nhãn cùng mục đích và trách nhiệm. Các giá trị chỉ là ví dụ; tên mức và mã chính sách phải khớp quy ước của hệ thống thực tế.

~~~yaml
assetId: customer_support_tickets
dataOwner: customer_support
classification: CONFIDENTIAL
containsPersonalData: true
purpose: "Giải quyết yêu cầu hỗ trợ của khách hàng"
fieldClassification:
  ticketId: INTERNAL
  contactEmail: CONFIDENTIAL
  customerMessage: CONFIDENTIAL
  identityAttachment: RESTRICTED
allowedRoles:
  - support_agent
retentionPolicy: SUPPORT_TICKET_RETENTION
reviewTriggers:
  - new_data_field
  - new_purpose
  - external_sharing
~~~

Nếu hệ thống lưu tất cả trường trong một bảng mà vai trò được quyền đọc toàn bộ hàng, việc gắn nhãn chi tiết cho từng trường **không đủ để bảo vệ** trường RESTRICTED. Cần kiểm soát cấp trường, tách vùng lưu trữ, hoặc điều chỉnh thiết kế quyền truy cập để chính sách thực thi đúng.

## 7. Từ nhãn phân loại đến cách xử lý dữ liệu

| Giai đoạn | Quyết định dựa trên phân loại | Ví dụ áp dụng |
| --- | --- | --- |
| **Thu thập** | Có cần tất cả các trường đang hỏi không? | Chỉ lấy email liên hệ và nội dung yêu cầu; không yêu cầu ngày sinh nếu không phục vụ mục đích. |
| **Lưu trữ** | Ai được truy cập, dữ liệu có cần mã hóa và cách ly không? | Giới hạn quyền đọc ticket, bảo vệ khóa mã hóa và môi trường lưu trữ. |
| **Hiển thị/truy vấn** | Người dùng cần xem toàn bộ hay một phần? | Nhân viên không phụ trách chỉ thấy mã ticket và trạng thái, không thấy email/nội dung. |
| **Truyền và chia sẻ** | Người nhận có thẩm quyền và mục đích hợp lệ không? | Kiểm soát xuất CSV, API trả về ít trường nhất và chỉ gửi cho đối tác được phép. |
| **Log/giám sát** | Thông tin nào được phép xuất hiện trong log? | Ghi mã lỗi, mã tương quan; loại bỏ token và tránh ghi nguyên nội dung nhạy cảm. |
| **Kiểm thử/phát triển** | Có thể dùng dữ liệu giả hoặc dữ liệu đã xử lý an toàn không? | Tạo ticket giả thay cho sao chép ticket production sang môi trường test. |
| **Sao lưu/khôi phục** | Bản sao có giữ nhãn và quyền truy cập tương ứng không? | Hạn chế tài khoản đọc backup; quy định vòng đời, phục hồi và xóa bản sao. |
| **Lưu giữ và xóa** | Dữ liệu cần giữ đến khi nào, xóa ở đâu? | Liên kết mã chính sách retention với bảng, bản xuất, kho log và bản sao phù hợp. |

Phân loại và **retention** có quan hệ chặt chẽ nhưng là hai quyết định khác nhau. Nhãn trả lời “cần bảo vệ dữ liệu ở mức nào?”, còn chính sách lưu giữ trả lời “có lý do hợp lệ để giữ dữ liệu đến khi nào?”. Dữ liệu có mức nhạy cảm thấp không mặc nhiên được lưu vô hạn; dữ liệu rất nhạy cảm cũng có thể phải được giữ trong thời gian xác định do một nghĩa vụ áp dụng. Không nên đặt một thời hạn chung cho mọi tài sản nếu mục đích và nghĩa vụ của chúng khác nhau.

Việc xóa cần xem xét bản ghi gốc, bản trích xuất, cache, log và backup theo quy trình đã định. Với các bản sao lưu bất biến, chính sách có thể cần cơ chế hết hạn/luân chuyển và kiểm soát việc khôi phục; không nên tuyên bố dữ liệu đã bị xóa khỏi mọi nơi khi mới xóa hàng trong database chính.

## 8. Bài tập tình huống: thêm trường vào biểu mẫu hỗ trợ

Một nhóm phát triển đề xuất các trường sau cho form hỗ trợ: **email**, **mô tả vấn đề**, **ngày sinh**, **ảnh căn cước**, **mã đơn hàng**. Mục đích hiện tại là phản hồi lỗi giao hàng thông thường.

Hãy xử lý theo thứ tự:

1. **Xác minh mục đích:** email giúp liên hệ; mô tả vấn đề và mã đơn hàng có thể giúp tìm giao dịch. Ngày sinh và ảnh căn cước không có lý do rõ ràng trong luồng hỗ trợ thông thường, nên không thu thập mặc định.
2. **Phân loại dữ liệu còn lại:** email, mô tả vấn đề và mã đơn hàng khi liên kết với tài khoản có thể thuộc CONFIDENTIAL theo chính sách minh họa; nếu thực sự phải xác minh danh tính trong một luồng riêng, ảnh giấy tờ có thể cần RESTRICTED với quyền truy cập và retention riêng.
3. **Thiết kế luồng xử lý:** API chỉ chấp nhận các trường cần thiết; người hỗ trợ chỉ xem ticket được giao; log không ghi request body đầy đủ; dữ liệu kiểm thử dùng giá trị giả; file đính kèm được kiểm soát riêng.
4. **Ghi lại quyết định:** data owner, mục đích, nhãn, người được truy cập, điều kiện chia sẻ, mã chính sách lưu giữ và thời điểm rà soát.

Điểm cốt lõi: **phân loại giúp chọn mức bảo vệ, còn tối thiểu hóa giúp giảm lượng dữ liệu cần bảo vệ ngay từ đầu**. Hai hoạt động phải được thiết kế cùng nhau.

## 9. Những sai lầm thường gặp

| Sai lầm | Vì sao gây rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| “Đã gắn nhãn là đủ.” | Nhãn không tự chặn truy cập hoặc chặn log. | Gắn mỗi mức với quy tắc kỹ thuật và trách nhiệm kiểm tra. |
| “Dữ liệu ở môi trường test luôn ít nhạy cảm.” | Bản sao dữ liệu thật vẫn có thể chứa thông tin nguyên gốc. | Dùng dữ liệu tổng hợp/giả, hoặc xử lý giảm nhạy cảm được đánh giá và phê duyệt. |
| “Mã hóa rồi thì có thể hạ mức phân loại.” | Khi giải mã hoặc khi khóa bị lộ, dữ liệu vẫn có cùng tác động. | Giữ nhãn nguồn và xem mã hóa là một lớp bảo vệ. |
| “Chỉ cần phân loại database.” | Dữ liệu còn nằm trong log, file xuất, queue, cache và backup. | Theo dõi các luồng di chuyển và bản sao. |
| “Ẩn vài ký tự là đã ẩn danh.” | Dữ liệu có thể vẫn tái nhận diện được qua trường khác. | Phân biệt **masking**, **bút danh hóa** và **ẩn danh**; đánh giá khả năng tái nhận diện. |
| “Mọi dữ liệu cá nhân đều có một mức cố định.” | Độ nhạy cảm phụ thuộc nội dung, ngữ cảnh, tác động và nghĩa vụ. | Dùng tiêu chí đánh giá nhất quán và có người chịu trách nhiệm. |
| “Chỉ cần phân loại một lần.” | Cấu trúc dữ liệu, mục đích và người nhận thay đổi theo thời gian. | Đặt sự kiện kích hoạt rà soát, ghi lịch sử thay đổi nhãn. |

### Phân biệt masking, bút danh hóa và ẩn danh

- **Masking:** ẩn hoặc thay thế một phần nội dung khi hiển thị hay cung cấp bản sao; dữ liệu nguồn có thể vẫn còn nguyên.
- **Bút danh hóa (pseudonymization):** thay định danh trực tiếp bằng mã hoặc giá trị thay thế; nếu có thông tin đối chiếu hoặc khả năng kết hợp để nhận diện lại, dữ liệu vẫn cần được bảo vệ tương ứng.
- **Ẩn danh (anonymization):** xử lý để không còn khả năng nhận diện cá nhân bằng các phương tiện có thể được sử dụng một cách hợp lý trong ngữ cảnh đánh giá. Việc xác nhận đủ điều kiện ẩn danh cần xem xét rủi ro tái nhận diện, không chỉ xóa cột tên.

Không nên tự động gán PUBLIC cho mọi bản đã “mask” hoặc “ẩn danh”. Quyết định phân loại lại phải dựa trên nội dung còn lại, khả năng kết hợp với nguồn khác, mục đích và phê duyệt của chủ sở hữu.

## 10. Tự kiểm tra và tiêu chí hoàn thành

Bạn đã hiểu nền tảng data classification nếu có thể trả lời các câu hỏi sau cho **một tập dữ liệu cụ thể**:

1. Tập dữ liệu nằm ở đâu, có những bản sao và luồng chia sẻ nào?
2. Ai là người sở hữu và mục đích sử dụng đã được chấp thuận là gì?
3. Nếu dữ liệu bị lộ, bị sửa hoặc mất, ai chịu tác động và hậu quả ra sao?
4. Mức phân loại được gán là gì; trường hoặc bản đính kèm nào cần mức cao hơn?
5. Nhãn làm thay đổi quyền truy cập, masking, log, xuất dữ liệu và kiểm thử như thế nào?
6. Có trường nào không cần thu thập, bản sao nào không cần giữ và thời hạn nào cần áp dụng?
7. Sự kiện nào khiến tổ chức phải rà soát lại nhãn hoặc xử lý xóa?

**Kết quả mong đợi** của một hoạt động phân loại không chỉ là một danh sách nhãn: đó là danh mục dữ liệu có chủ sở hữu, tiêu chí phân loại có thể giải thích, nhãn có thể truy vết và các quy tắc xử lý tương ứng. Đây là nền tảng để triển khai masking, hạn chế thu thập, giới hạn chia sẻ, retention và bảo vệ log, bản sao cùng dữ liệu kiểm thử trong toàn bộ vòng đời.
