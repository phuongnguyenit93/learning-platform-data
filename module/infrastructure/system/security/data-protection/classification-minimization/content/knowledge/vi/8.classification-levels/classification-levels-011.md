# Classification matrix – Ma trận phân loại mức độ dữ liệu

**Classification matrix (ma trận phân loại dữ liệu)** là bảng quy tắc giúp tổ chức quyết định **dữ liệu thuộc mức bảo vệ nào** và **cần áp dụng những kiểm soát gì ở mỗi mức**. Ma trận phải đưa ra tiêu chí đủ rõ để hai người đánh giá cùng một tài sản có thể giải thích được vì sao họ chọn cùng một nhãn hoặc vì sao cần xem xét lại khi có khác biệt.

Ví dụ: một tài liệu hướng dẫn đã công bố có thể thuộc mức PUBLIC; thông tin vận hành chưa công khai có thể thuộc INTERNAL; hồ sơ hỗ trợ chứa email và nội dung riêng tư có thể thuộc CONFIDENTIAL; khóa bí mật hệ thống sản xuất có thể thuộc RESTRICTED. Tên và số mức chỉ là **mô hình minh họa**. Tổ chức phải xác định nhãn chính thức, ngưỡng tác động, quy tắc xử lý và người chịu trách nhiệm phù hợp với đặc thù của mình.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, ma trận là điểm nối giữa **kiểm kê dữ liệu, gắn nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ** với các biện pháp như masking, hạn chế thu thập, quyền truy cập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Ma trận phân loại giải quyết vấn đề gì?

Không có ma trận, việc phân loại dễ trở thành đánh giá cảm tính: nhóm phát triển gọi mọi bảng trong production là “mật”, nhóm phân tích cho rằng file CSV xuất ra là “nội bộ”, còn nhóm vận hành lại xem log kỹ thuật là dữ liệu không nhạy cảm. Các cách gọi khác nhau khiến quyền truy cập và thời hạn lưu giữ không nhất quán.

Một classification matrix tốt giúp:

1. **Chọn mức có căn cứ:** sử dụng tác động của việc tiết lộ, sử dụng sai, sửa đổi trái phép và bối cảnh dữ liệu thay vì dựa vào tên file.
2. **Liên kết mức với biện pháp xử lý:** xác định giới hạn người đọc, phương thức chia sẻ, yêu cầu ghi log và kiểm soát bản sao.
3. **Áp dụng thống nhất:** cùng một loại dữ liệu ở database, object storage, cache hoặc file xuất vẫn được đánh giá theo nội dung thực tế.
4. **Hỗ trợ thiết kế ngay từ đầu:** biết trường nào không nên thu thập, không nên gửi sang service khác hoặc không nên ghi vào log.
5. **Tạo bằng chứng giải trình:** ghi nhãn, lý do, chủ sở hữu, phiên bản ma trận, ngoại lệ và lần rà soát.
6. **Phát hiện thay đổi rủi ro:** dữ liệu được ghép nối, chuyển mục đích, mở rộng người nhận hoặc bổ sung thông tin mới cần đánh giá lại.

Ma trận cần có **hai phần bổ sung cho nhau**: *ma trận tiêu chí phân loại* trả lời “chọn mức nào?” và *ma trận xử lý* trả lời “với mức này cần làm gì?”. Chỉ có danh sách nhãn nhưng không có quy tắc kỹ thuật sẽ không tạo ra kiểm soát thực tế.

## 2. Phân biệt mức bí mật với tính toàn vẹn và sẵn sàng

Trong bảo mật thông tin, ba thuộc tính thường được nhắc đến là:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Confidentiality – Bí mật** | Nếu người không có quyền xem được dữ liệu, hậu quả ra sao? | Lộ email, nội dung hỗ trợ, token hay giấy tờ định danh. |
| **Integrity – Toàn vẹn** | Nếu dữ liệu bị sửa sai hoặc giả mạo, hậu quả ra sao? | Giá đơn hàng, số dư hoặc cấu hình quyền truy cập bị thay đổi. |
| **Availability – Sẵn sàng** | Nếu không truy cập được khi cần, hậu quả ra sao? | Hệ thống xử lý giao dịch dừng hoạt động hoặc mất bản ghi cần cho khôi phục. |

Một ma trận bốn nhãn PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED thường chủ yếu mô tả **mức hạn chế tiết lộ**. Không nên đơn giản lấy giá trị cao nhất của cả ba thuộc tính rồi gán nhãn RESTRICTED cho mọi tài sản có yêu cầu sẵn sàng cao. Ví dụ, trang trạng thái dịch vụ có thể được phép công khai nhưng vẫn đòi hỏi tính toàn vẹn và sẵn sàng rất cao.

Thiết kế thực tế có thể giữ:

- **Nhãn nhạy cảm/bí mật (sensitivity label):** mức giới hạn đọc, truyền và tiết lộ.
- **Đánh giá tính toàn vẹn và sẵn sàng:** mức tác động LOW/MEDIUM/HIGH hoặc tiêu chí riêng, dùng để xác định kiểm soát chỉnh sửa, phục hồi và liên tục dịch vụ.
- **Thuộc tính bổ sung:** dữ liệu cá nhân, bí mật xác thực, dữ liệu chịu ràng buộc hợp đồng, mức độ ảnh hưởng khi kết hợp nguồn khác.

Những trục này có quan hệ nhưng không thay thế nhau. Bài học dưới đây dùng **ma trận nhãn bí mật làm ví dụ chính**, đồng thời ghi nhận yêu cầu toàn vẹn và sẵn sàng riêng để tránh bỏ sót rủi ro.

## 3. Ma trận bốn mức tham khảo

Ma trận sau là **chính sách ví dụ để luyện thiết kế**. Ngưỡng tác động và biện pháp cụ thể phải được tổ chức phê duyệt trước khi dùng trong môi trường thật.

| Mức | Tiêu chí về tiết lộ/sử dụng sai | Dữ liệu minh họa | Nguyên tắc tiếp cận |
| --- | --- | --- | --- |
| **PUBLIC – Công khai** | Nội dung đã được duyệt để công bố; tiết lộ đúng bản đã công bố không gây tác động đáng kể về bí mật. | FAQ xuất bản, thông cáo công khai, tài liệu API public đã rà soát. | Có thể công bố theo quy trình được duyệt; vẫn bảo vệ tính toàn vẹn và nguồn phát hành. |
| **INTERNAL – Nội bộ** | Thông tin phục vụ hoạt động trong tổ chức; tiết lộ không được phép có thể gây ảnh hưởng hạn chế. | Quy trình nội bộ thông thường, lịch triển khai chưa công bố, hướng dẫn vận hành chung. | Chỉ người và hệ thống nội bộ có nhu cầu công việc được truy cập. |
| **CONFIDENTIAL – Mật** | Tiết lộ hoặc dùng sai có thể gây tác động đáng kể đến khách hàng, nhân viên, đối tác hoặc hoạt động kinh doanh. | Ticket chứa dữ liệu cá nhân, báo giá chưa công bố, hồ sơ giao dịch gắn với cá nhân. | Giới hạn theo vai trò và mục đích, kiểm soát xuất/chia sẻ, bảo vệ bản sao và log. |
| **RESTRICTED – Hạn chế nghiêm ngặt** | Tiết lộ hoặc lạm dụng có thể gây hậu quả đặc biệt nghiêm trọng; chỉ một nhóm nhỏ được phép sử dụng. | Khóa bí mật sản xuất, token có quyền rộng, một số hồ sơ định danh hoặc dữ liệu cực kỳ nhạy cảm theo bối cảnh. | Quyền rất hạn chế, kiểm soát đặc biệt, theo dõi truy cập và đường chia sẻ chặt chẽ. |

**PUBLIC không đồng nghĩa với “không cần bảo vệ”.** Một trang niêm yết giá công khai vẫn cần được bảo vệ khỏi thay đổi trái phép. **INTERNAL cũng không phải quyền xem mặc định của toàn bộ nhân viên**, mà chỉ ra nội dung không dành cho công chúng; phạm vi cần thiết được xác định thêm bằng vai trò và mục đích.

**Dữ liệu cá nhân không mặc nhiên luôn cùng một nhãn.** Mức phù hợp phụ thuộc loại thông tin, khả năng liên kết, hậu quả, phạm vi sử dụng, nghĩa vụ và chính sách. Ngược lại, bí mật kỹ thuật không chứa dữ liệu cá nhân vẫn có thể cần mức RESTRICTED.

### Cần định nghĩa ngưỡng tác động, không chỉ tên mức

Đội phụ trách chính sách nên mô tả thế nào là tác động “hạn chế”, “đáng kể” và “đặc biệt nghiêm trọng” đối với các đối tượng bị ảnh hưởng. Có thể xét mức độ thiệt hại, số lượng người hoặc hệ thống chịu ảnh hưởng, khả năng khắc phục, nguy cơ gian lận, gián đoạn hoặc vi phạm nghĩa vụ đã xác định.

Không nên đưa ra một mức tiền phạt, số người bị ảnh hưởng hoặc số ngày gián đoạn chung cho mọi tổ chức nếu chưa được phê duyệt. Ngưỡng phải phù hợp lĩnh vực, quy mô, hợp đồng và rủi ro thực tế.

## 4. Ma trận tiêu chí lựa chọn mức

Người đánh giá cần xem **hậu quả của việc tiết lộ không được phép** trong bối cảnh dữ liệu có thể bị sử dụng và kết hợp. Bảng dưới cho thấy các dấu hiệu có thể dẫn đến từng mức, không phải điều kiện pháp lý cứng.

| Nhóm tiêu chí | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Quyền công bố** | Đã được duyệt công khai | Chỉ dùng nội bộ | Chỉ nhóm được ủy quyền cần biết | Chỉ số rất ít vai trò được chỉ định |
| **Định danh và riêng tư** | Không chứa dữ liệu riêng tư ngoài phần được công bố hợp lệ | Thông tin vận hành ít khả năng liên kết cá nhân | Có thể nhận diện, liên kết, mô tả hành vi hoặc nội dung riêng tư | Có nội dung đặc biệt nhạy cảm hoặc khả năng lạm dụng gây hậu quả rất lớn |
| **Nghĩa vụ và hợp đồng** | Không có hạn chế công bố áp dụng đối với bản này | Có quy định dùng nội bộ | Có cam kết giữ bí mật hoặc hạn chế người nhận | Có yêu cầu nghiêm ngặt đặc biệt theo ngữ cảnh |
| **Tác động tiết lộ** | Thấp đối với bản đã được phát hành | Hạn chế | Đáng kể | Đặc biệt nghiêm trọng |
| **Phạm vi truy cập dự kiến** | Công chúng theo kênh chính thức | Vai trò nội bộ có nhu cầu | Vai trò có nhiệm vụ và mục đích cụ thể | Danh sách vai trò/người dùng tối thiểu, được phê duyệt riêng |
| **Ví dụ dấu hiệu cảnh báo** | Chưa được công bố thì chưa đủ tiêu chí PUBLIC | Sơ đồ nội bộ thường không nên đưa lên web | Email kết hợp nội dung ticket | Token có quyền truy cập production rộng |

Các tiêu chí được đánh giá **cùng nhau**. Ví dụ, file CSV gồm hàng triệu dòng giao dịch không thể tự coi là INTERNAL vì không chứa tên. Khi ghép mã giao dịch, thời gian, cửa hàng và nguồn bên ngoài, khả năng nhận diện có thể tăng đáng kể.

Mặt khác, tài liệu đã công khai có thể vẫn chứa một URL cấu hình nhạy cảm vô tình bị chèn thêm. Khi đó **nội dung thực tế** phải được xem xét; tên tài liệu “public-guide” không bảo đảm toàn bộ file an toàn để công bố.

### Dữ liệu chưa rõ mức phải xử lý ra sao?

Nếu chưa đủ thông tin để xếp mức, không tự động coi đó là PUBLIC hoặc INTERNAL. Có thể dùng trạng thái **PENDING_REVIEW / UNCLASSIFIED** với các biện pháp bảo vệ tạm thời thận trọng, quy định người chịu trách nhiệm, hạn xử lý và hạn chế chia sẻ cho đến khi quyết định được phê duyệt.

Trạng thái “chưa phân loại” **không phải mức nhạy cảm thấp nhất**. Nó biểu thị còn thiếu bằng chứng, vì vậy cần được theo dõi trong catalog và đưa vào hàng đợi rà soát.

## 5. Quy trình phân loại có thể lặp lại

~~~mermaid
flowchart TD
    A["Chọn tài sản hoặc tập trường cần phân loại"] --> B["Tra inventory, SoR, owner và các bản sao"]
    B --> C["Xác định nội dung, mục đích, người nhận, nghĩa vụ"]
    C --> D["Đánh giá tác động khi tiết lộ và khả năng kết hợp"]
    D --> E{"Đủ cơ sở xác định mức?"}
    E -->|Chưa| F["PENDING_REVIEW; giới hạn truy cập tạm thời"]
    F --> C
    E -->|Có| G["Chọn mức bí mật và ghi lý do"]
    G --> H["Đánh giá riêng toàn vẹn và sẵn sàng"]
    H --> I["Ánh xạ kiểm soát, retention và quyền chia sẻ"]
    I --> J["Data owner phê duyệt; ghi nhãn và policy version"]
    J --> K["Thực thi, kiểm tra và theo dõi"]
    K -->|Dữ liệu, mục đích hoặc người nhận thay đổi| C
~~~

Một trình tự triển khai cụ thể:

1. **Xác định đơn vị phân loại:** trường, bảng, dataset, file, event hoặc bản xuất; xác định phạm vi quyền đọc thực tế.
2. **Tra inventory và data map:** nguồn có thẩm quyền, các luồng phát sinh, người sở hữu, nơi lưu và bản sao.
3. **Hiểu dữ liệu thật:** định dạng, khả năng nhận diện, dữ liệu kết hợp, quyền công bố và những ràng buộc áp dụng.
4. **Đánh giá tác động:** việc tiết lộ, lạm dụng, sửa đổi hoặc mất khả năng truy cập gây hại gì, cho ai; ghi C và yêu cầu I/A phù hợp.
5. **Đề xuất nhãn:** so sánh với tiêu chí ma trận, ghi lý do và những trường hợp chưa chắc chắn.
6. **Phê duyệt và ghi metadata:** data owner hoặc người được ủy quyền xác nhận; liên kết nhãn với assetId, policy version và ngày rà soát.
7. **Áp dụng kiểm soát:** quyền truy cập, masking, mã hóa khi phù hợp, kiểm soát export, log, backup, retention và xóa.
8. **Rà soát khi có thay đổi:** bổ sung cột, dùng cho mục đích mới, tăng phạm vi chia sẻ, xuất dữ liệu, kết hợp nguồn hoặc phát hiện sự cố.

Việc xếp mức nên dựa trên **tác động vốn có của dữ liệu trong bối cảnh xử lý** trước khi tính đến các biện pháp bảo vệ đang áp dụng. Ví dụ, một khóa API RESTRICTED không tự trở thành INTERNAL vì được mã hóa khi lưu. Mã hóa là kiểm soát làm giảm nguy cơ khai thác, không thay đổi bản chất thông tin khi được giải mã.

## 6. Phân loại theo trường, tài sản và bản sao

Một bảng có thể chứa trường với nhiều nhãn:

| Trường trong bảng ticket | Nhãn minh họa | Lý do |
| --- | --- | --- |
| issueType | INTERNAL | Mã phân loại vấn đề nội bộ khi đứng độc lập |
| ticketId | INTERNAL hoặc CONFIDENTIAL tùy khả năng liên kết | Có thể dẫn đến hồ sơ cụ thể qua API hoặc nguồn khác |
| contactEmail | CONFIDENTIAL | Nhận diện hoặc liên hệ cá nhân |
| customerMessage | CONFIDENTIAL hoặc cao hơn theo nội dung | Văn bản tự do có thể chứa nhiều thông tin riêng tư |
| identityDocument | RESTRICTED khi có căn cứ thu thập đặc biệt | Tài liệu định danh có nguy cơ lạm dụng cao |
| accessToken bị ghi sai vào cột/log | RESTRICTED | Có thể cấp quyền truy cập trái phép nếu bị lộ |

**Nhãn cấp trường** giúp che hoặc giới hạn từng thuộc tính. Nhưng nếu một API, tài khoản database hoặc file CSV cho phép đọc toàn bộ các trường cùng lúc, **tài sản được cung cấp qua đường truy cập đó phải được bảo vệ phù hợp với dữ liệu nhạy cảm nhất mà người nhận có thể thấy**.

Quy tắc thực hành:

- **Bản sao nguyên vẹn:** kế thừa yêu cầu bảo vệ tương ứng với nội dung nguồn.
- **Bản sao chỉ một số trường:** đánh giá nội dung còn lại và khả năng liên kết, đồng thời xác minh người đọc không thể truy cập trường đã bỏ qua qua đường khác.
- **Bản đã masking hoặc bút danh hóa:** xem dữ liệu gốc, bảng ánh xạ và khả năng nhận diện lại; không tự động hạ nhãn.
- **Bản tổng hợp:** đánh giá nguy cơ suy luận từ nhóm nhỏ hoặc kết hợp nguồn trước khi hạ mức hoặc công bố.
- **Dữ liệu ghép nhiều nguồn:** đánh giá lại theo sản phẩm cuối cùng; dữ liệu kết hợp có thể nhạy cảm hơn từng nguồn riêng.
- **Backup, cache, file tạm, log, dữ liệu test:** phân loại theo dữ liệu thực tế có thể truy cập, không dựa trên tên môi trường hoặc thời hạn dự kiến.

Phân loại cấp tài sản và cấp trường cần được thiết kế sao cho **không có khoảng trống enforcement**: gắn nhãn một trường RESTRICTED nhưng cấp cho người đọc quyền SELECT toàn bảng không đáp ứng mục tiêu kiểm soát cấp trường.

## 7. Ma trận xử lý theo mức phân loại

Sau khi chọn nhãn, cần đưa ra hướng dẫn kỹ thuật và quy trình đủ rõ để sử dụng. Ma trận sau là **baseline minh họa**; tổ chức có thể yêu cầu mức kiểm soát mạnh hơn hoặc ngoại lệ có căn cứ theo môi trường.

| Biện pháp | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Đối tượng đọc** | Theo kênh công bố được duyệt | Vai trò nội bộ có nhu cầu | Vai trò có nhiệm vụ cụ thể | Nhóm rất hạn chế, được phê duyệt riêng |
| **Xác thực và phân quyền** | Kiểm soát quyền sửa/công bố | Xác thực và phân vai | Phân quyền theo vai trò, tài nguyên, mục đích | Quyền tối thiểu, kiểm soát đặc quyền và rà soát chặt |
| **Lưu trữ** | Bảo vệ toàn vẹn bản phát hành | Vùng nội bộ được quản lý | Mã hóa và giới hạn truy cập theo chính sách | Vùng/vault chuyên dụng nếu phù hợp, quản lý khóa nghiêm ngặt |
| **Truyền dữ liệu** | Bảo vệ tính toàn vẹn và kênh khi cần | Kênh truyền được bảo vệ | Kênh truyền được bảo vệ, xác thực nơi nhận | Kênh được kiểm soát nghiêm ngặt, giới hạn đích và quyền |
| **Hiển thị** | Theo nội dung đã duyệt | Chỉ chức năng nội bộ cần xem | Có thể che trường không cần thiết | Chỉ hiện phần tối thiểu cho người được ủy quyền |
| **Xuất và chia sẻ** | Theo quy trình công bố | Theo quy tắc chia sẻ nội bộ | Kiểm tra mục đích, người nhận và giới hạn trường | Phê duyệt rõ ràng, hạn chế bản sao và giám sát truy cập |
| **Audit truy cập** | Ưu tiên thao tác quản trị/công bố | Theo mức rủi ro | Theo yêu cầu truy vết và chính sách | Theo dõi truy cập nhạy cảm và thay đổi quyền chặt chẽ |

### Quy tắc dùng ma trận

Ma trận bảo vệ không cho phép tự động kết luận rằng “người có quyền đọc đều được phép dùng dữ liệu cho mọi mục đích”. Người dùng có thể cần truy cập một trường để hỗ trợ khách hàng nhưng không được dùng nó để tiếp thị.

Với dữ liệu CONFIDENTIAL và RESTRICTED, quyền thường cần kiểm tra ít nhất **chủ thể, tài sản, hành động, bản ghi, mục đích và người nhận**, tùy thiết kế. Có thể kết hợp role-based access, attribute-based access, row/column security, view/API theo mục đích và kiểm soát export.

Ngoài các biện pháp gắn với nhãn, mọi hệ thống vẫn cần các yêu cầu bảo mật cơ bản như quản lý cấu hình, kiểm soát thay đổi, sao lưu khi cần, xử lý sự cố và bảo vệ tài khoản quản trị. Ma trận không thay thế những yêu cầu này.

## 8. Ma trận kiểm soát theo vòng đời dữ liệu

Một nhãn phải đi xuyên suốt vòng đời, kể cả các nơi chỉ giữ dữ liệu tạm thời:

| Giai đoạn | Câu hỏi dùng classification matrix | Biện pháp triển khai |
| --- | --- | --- |
| **Thu thập** | Có cần thu thập trường nhạy cảm này cho mục đích hiện tại? | Loại trường thừa; dùng thu thập theo tình huống, không yêu cầu tài liệu định danh mặc định. |
| **Validation và nhập liệu** | Có khả năng người dùng đưa dữ liệu nhạy cảm vào trường văn bản tự do? | Giới hạn input, hướng dẫn, xử lý file đính kèm và dữ liệu ngoài dự kiến. |
| **Lưu trữ** | Vùng lưu và người quản trị có phù hợp với nhãn? | Phân vùng, phân quyền, mã hóa và quản lý khóa theo chính sách. |
| **Truy vấn/hiển thị** | Người xem có cần toàn bộ trường hoặc bản ghi? | Projection, row/column filtering, masking, giới hạn kết quả. |
| **API, event, chia sẻ** | Dữ liệu được chuyển đi đâu và người nhận cần trường nào? | DTO/schema riêng, hạn chế payload, kiểm soát quyền và nơi nhận. |
| **Logging/tracing** | Những giá trị nào thực sự cần ghi để điều tra lỗi? | Chỉ log metadata an toàn; chặn token, request body và nội dung nhạy cảm không cần. |
| **Cache, queue, file tạm** | Bản sao có được quản lý như tài sản có nhãn? | Giới hạn trường, TTL, quyền đọc, cleanup, retry/DLQ và kiểm tra orphan. |
| **Backup/restore** | Bản sao có chứa dữ liệu ở mức nào, ai được khôi phục? | Bảo vệ theo nội dung, kiểm soát quyền, vòng đời và xử lý dữ liệu được xóa sau restore. |
| **Phát triển/kiểm thử** | Có thể dùng dữ liệu giả thay dữ liệu thật? | Ưu tiên synthetic data; ngoại lệ phải có đánh giá, giới hạn và xóa. |
| **Retention/xóa** | Mục đích và nghĩa vụ giữ dữ liệu còn tồn tại? | Chính sách theo mục đích/loại dữ liệu, xử lý nguồn và các bản sao liên quan. |

**Retention không thể suy ra chỉ từ nhãn.** Một trường PUBLIC không được mặc nhiên giữ mãi; một bản ghi RESTRICTED cũng có thể cần giữ trong thời gian xác định theo nghĩa vụ. Thời hạn phải căn cứ mục đích, điều kiện xử lý, nghĩa vụ và chính sách cụ thể.

**Masking, mã hóa và ẩn danh không đồng nghĩa.** Masking thường chỉ giảm thông tin hiển thị, mã hóa bảo vệ dữ liệu trong một trạng thái hoặc kênh, còn kết luận ẩn danh phải dựa trên đánh giá khả năng nhận diện lại trong ngữ cảnh thực tế. Chỉ được xem xét hạ mức nhãn của một bản biến đổi sau khi có bằng chứng và phê duyệt phù hợp.

## 9. Tình huống xây dựng matrix cho hệ thống hỗ trợ

Giả sử hệ thống nhận yêu cầu báo lỗi giao hàng. Nhóm thiết kế kiểm kê các tài sản:

| Tài sản | Nội dung | Nhãn đề xuất | Quyết định xử lý |
| --- | --- | --- | --- |
| FAQ đã được công bố | Hướng dẫn dùng cho khách hàng | PUBLIC | Cho truy cập công khai bản đã phê duyệt; kiểm soát cập nhật. |
| Runbook hỗ trợ nội bộ | Quy trình thao tác nhân viên | INTERNAL | Chỉ vai trò nội bộ liên quan. |
| Support ticket | Mã ticket, email, nội dung riêng tư | CONFIDENTIAL | Chỉ nhóm phụ trách đọc; không tự động xuất toàn bộ sang log. |
| Ảnh giấy tờ trong ticket đặc biệt | Tài liệu định danh được thu thập có căn cứ | RESTRICTED | Lưu tách nếu cần; quyền hạn chế, không gửi vào analytics. |
| Thông tin đăng nhập ứng dụng | Token hoặc bí mật xác thực | RESTRICTED | Quản lý bí mật chuyên dụng; không ghi trong log. |
| Cache trang ticket | Bản sao có nội dung ticket | CONFIDENTIAL hoặc cao hơn theo bản sao | Chỉ giữ trường cần, TTL và kiểm soát quyền đọc. |
| CSV export từ ticket | Có email và nội dung gốc | CONFIDENTIAL hoặc cao hơn theo nội dung | Quản lý mục đích, nơi nhận, quyền tải và thời hạn xóa. |
| Log sự kiện xử lý | Mã sự kiện, trạng thái và correlation ID | Đánh giá theo khả năng liên kết, thường INTERNAL/CONFIDENTIAL | Không mặc định thấp hơn chỉ vì không có tên. |
| Log vô tình chứa access token | Token production | RESTRICTED | Ngăn phát sinh, đánh giá ảnh hưởng, xử lý bí mật và bản sao. |
| Báo cáo số ticket theo tháng | Số liệu tổng hợp không trực tiếp nhận diện | Có thể INTERNAL; chỉ PUBLIC sau khi duyệt | Kiểm tra nhóm nhỏ, khả năng liên kết và quyền công bố. |

Điểm đáng chú ý là **một hệ thống có nhiều loại dữ liệu và nhiều nhãn**. Không cần gán một nhãn duy nhất cho toàn bộ domain hỗ trợ nếu có thể phân vùng, tách field và đặt chính sách truy cập đúng. Ngược lại, nếu một kho hoặc API không phân tách được đường truy cập, phải bảo vệ nó theo phạm vi nhạy cảm mà người dùng có thể đọc.

### Minh họa một bản export thừa dữ liệu

Nhóm phân tích chỉ cần số lượng ticket theo tháng. Bản export sau chứa quá nhiều trường:

~~~json
{
  "ticketId": "T-103",
  "createdAt": "2026-11-30T09:00:00Z",
  "issueType": "DELIVERY_DELAY",
  "contactEmail": "customer@example.test",
  "customerMessage": "Vấn đề riêng tư của khách hàng",
  "identityDocument": "<tep-dinh-danh>"
}
~~~

Việc chỉ thêm nhãn RESTRICTED cho bản export không giải quyết hết vấn đề. Trước hết cần xem **mục đích có cần những trường đó không**. Nếu chỉ báo cáo số lượng theo tháng và loại lỗi, có thể tổng hợp tại môi trường được cấp quyền rồi chỉ xuất:

~~~json
{
  "month": "2026-11",
  "issueType": "DELIVERY_DELAY",
  "ticketCount": 42
}
~~~

Bản tổng hợp có thể được đánh giá nhãn riêng, nhưng phải xét khả năng tái nhận diện khi chỉ có rất ít ticket trong một nhóm. **Tối thiểu hóa** giúp giảm dữ liệu cần bảo vệ; **phân loại** giúp quyết định bảo vệ phần dữ liệu còn lại.

## 10. Biểu diễn ma trận trong data catalog

Có thể lưu nhãn và bằng chứng trong metadata để hỗ trợ kiểm kê, review và thực thi. Ví dụ sau **không phải cấu hình mặc định của một công cụ**:

~~~yaml
classificationPolicy:
  policyId: DATA_CLASSIFICATION_V1
  owner: security_governance
  sensitivityLevels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  defaultWhenUnknown: PENDING_REVIEW
  reclassificationRequiresApproval: true

dataAsset:
  assetId: support-tickets
  dataOwner: support_operations
  sourceSystem: support-service
  environment: production
  purposeRefs:
    - SUPPORT_RESOLUTION
  sensitivity: CONFIDENTIAL
  integrityImpact: MEDIUM
  availabilityImpact: MEDIUM
  fields:
    ticketId:
      sensitivity: CONFIDENTIAL
      reason: "Có thể liên kết tới hồ sơ khách hàng"
    issueType:
      sensitivity: INTERNAL
      reason: "Mã phân loại vấn đề"
    contactEmail:
      sensitivity: CONFIDENTIAL
      reason: "Định danh liên hệ của khách hàng"
    customerMessage:
      sensitivity: CONFIDENTIAL
      reason: "Có thể chứa nội dung riêng tư"
    identityDocument:
      sensitivity: RESTRICTED
      reason: "Tài liệu định danh nhạy cảm khi được phép thu thập"
  handlingPolicyRef: SUPPORT_DATA_HANDLING
  retentionPolicyRef: SUPPORT_TICKET_RETENTION
  backupPolicyRef: SUPPORT_BACKUP_POLICY
  reviewTriggers:
    - new_field
    - new_data_purpose
    - new_recipient
    - data_combination
    - security_incident
  assessment:
    status: PENDING_REVIEW
    reviewerRole: data_owner
    evidenceRef: CLASSIFICATION_ASSESSMENT_001
~~~

Trong ví dụ, mức của tài sản là CONFIDENTIAL nhưng có một trường RESTRICTED. Đây **không phải mâu thuẫn** nếu hệ thống có kiểm soát cấp trường và tách quyền truy cập phù hợp. Nếu bất kỳ người nào có quyền đọc cả identityDocument thông qua asset, mức bảo vệ tại điểm truy cập đó phải phản ánh RESTRICTED. Hồ sơ đang PENDING_REVIEW nên không được coi là phê duyệt thực tế.

### Những metadata quan trọng cần có

- **assetId và vị trí:** phân biệt nguồn có thẩm quyền, bảng dẫn xuất, cache, log, backup, file export.
- **dataOwner và technicalOwner:** ai quyết định nhãn, ai triển khai quyền và kiểm soát.
- **sensitivity và reason:** nhãn kèm lý do dựa trên tác động, không chỉ một chuỗi chữ.
- **purposeRefs và recipients:** dữ liệu được sử dụng/chia sẻ để làm gì và với ai.
- **fieldLabels và accessBoundary:** cấp trường hay cấp tập, quyền đọc thực tế có được phân tách không.
- **handlingPolicy và retentionPolicy:** tham chiếu tới kiểm soát có hiệu lực và vòng đời.
- **policyVersion, reviewer, reviewDate, evidenceRef:** phục vụ đánh giá lại và truy vết quyết định.

Không nên đưa dữ liệu cá nhân hoặc bí mật thật vào metadata catalog chỉ để giải thích nhãn. Có thể dùng mô tả, tên trường và tham chiếu tới hồ sơ đánh giá có phân quyền.

## 11. Áp dụng nhãn vào ứng dụng và pipeline

Ma trận cần được liên kết với cơ chế thực thi, nếu không nhãn chỉ là văn bản. Một pipeline đơn giản:

~~~mermaid
flowchart LR
    A["Data catalog và ma trận mức"] --> B["Policy registry"]
    C["Ứng dụng / job / người dùng"] --> D["Xác thực chủ thể và mục đích"]
    D --> E["Policy enforcement"]
    B --> E
    E --> F{"Được phép với trường và bản ghi?"}
    F -->|Không| X["Từ chối và ghi sự kiện kiểm toán an toàn"]
    F -->|Có| G["Projection, masking, giới hạn phạm vi"]
    G --> H["API, báo cáo hoặc chia sẻ đã duyệt"]
    H --> I["Theo dõi bản sao và retention"]
~~~

Một số cách triển khai:

1. **Schema/DTO theo mục đích:** API chỉ trả các trường được phê duyệt thay vì tuần tự hóa toàn bộ entity.
2. **Kiểm soát role, scope và tài nguyên:** người có role hỗ trợ chỉ xem ticket được giao; role báo cáo chỉ xem số liệu tổng hợp.
3. **Kiểm soát truy vấn:** view, row-level security, column-level security hoặc truy vấn có tham số khi phù hợp với nền tảng.
4. **Kiểm soát luồng dữ liệu:** event chỉ mang trường cần, chặn export sang người nhận chưa được duyệt.
5. **Redaction và logging schema:** không ghi password, access token hoặc request body không cần thiết; không tin lời gọi in trực tiếp object.
6. **DLP và kiểm tra cấu hình:** phát hiện khi dữ liệu nhạy cảm xuất hiện ở bucket, index, log hoặc môi trường không phù hợp.
7. **Metadata propagation:** khi tạo bản sao hoặc dataset mới, kế thừa nhãn thận trọng rồi đánh giá lại nếu dữ liệu đã biến đổi.

### Mã giả kiểm tra mức trước khi xuất

Mã giả dưới đây minh họa bước quyết định. Việc cấp quyền thực tế cần policy engine và tích hợp với xác thực, kiểm tra mục đích, tài nguyên và người nhận:

~~~text
function exportData(actor, purpose, assetId, requestedFields, recipient):
    policy = approvedClassificationRegistry.get(assetId)
    if policy is null or policy.status != "APPROVED":
        deny("Data classification not approved")

    if not allowedPurpose(actor, purpose, assetId):
        deny("Purpose not authorized")

    if not approvedRecipient(recipient, purpose, assetId):
        deny("Recipient not authorized")

    if not everyFieldAllowed(actor, purpose, requestedFields, policy):
        deny("Field scope exceeds approval")

    rows = queryAuthorizedRows(actor, assetId, requestedFields)
    output = applyApprovedProjectionAndMasking(rows, purpose, recipient)
    auditEvent(actor, assetId, purpose, recipient, "EXPORT", "ALLOWED")
    return output
~~~

Không nên tin mức phân loại, purpose ID hoặc vai trò do client tự khai báo. Những thông tin đó phải được giải quyết từ danh tính đã xác thực và nguồn chính sách đáng tin cậy. Không ghi dữ liệu xuất nguyên vẹn vào audit log; chỉ giữ các trường sự kiện cần thiết.

## 12. Quản trị thay đổi và hạ mức phân loại

Ma trận cần có **quyền sở hữu và quy trình thay đổi**. Mỗi nhãn trong catalog phải gắn được với phiên bản chính sách và quyết định phê duyệt. Nếu ma trận thay đổi, những tài sản đang dùng phiên bản cũ cần được rà soát theo mức ảnh hưởng.

### Khi nào cần phân loại lại?

| Sự kiện | Câu hỏi cần xem xét |
| --- | --- |
| Thêm trường mới vào bảng | Trường này có làm tăng độ nhạy cảm của tài sản/API/bản xuất không? |
| Ghép hai nguồn dữ liệu | Khả năng nhận diện, suy luận hoặc tái tạo hành vi có tăng không? |
| Tạo dữ liệu tổng hợp hoặc masking | Rủi ro thực tế còn lại có cho phép gán mức thấp hơn không? |
| Mở người nhận hoặc đối tác | Cùng nội dung có bị dùng ở ngữ cảnh gây tác động lớn hơn không? |
| Di chuyển dữ liệu sang test/AI/log | Có tạo thêm bản sao hoặc đường truy cập mới không? |
| Cập nhật yêu cầu pháp luật, hợp đồng hoặc policy | Tiêu chí và kiểm soát có cần thay đổi không? |
| Xảy ra sự cố lộ dữ liệu hoặc truy cập sai | Đánh giá trước đây có bỏ sót trường, bản sao hoặc khả năng liên kết không? |

**Hạ mức nhãn** cần có đánh giá và phê duyệt, đặc biệt khi dữ liệu được masking, bút danh hóa hoặc tổng hợp. Chỉ dựa vào việc mã hóa, chuyển sang định dạng khác, xóa cột tên hoặc chuyển sang môi trường thử nghiệm là chưa đủ.

Nếu nhãn thay đổi, phải xem xét các bản sao, index, kho tìm kiếm, dashboard, chính sách chia sẻ và quyền truy cập hiện tại. Việc hạ mức tài sản nguồn không tự động hạ nhãn mọi bản xuất cũ vì nội dung có thể khác nhau.

### Trách nhiệm quản trị

- **Data owner:** quyết định mức, mục đích và phạm vi xử lý trong quyền hạn.
- **Data steward:** duy trì inventory, metadata, lịch rà soát, đối soát nhãn của các bản sao.
- **Bảo mật/quyền riêng tư:** hỗ trợ tiêu chí tác động, biện pháp kiểm soát, đánh giá dữ liệu nhạy cảm và nghĩa vụ liên quan.
- **Technical owner:** triển khai phân quyền, masking, log, backup, truy vấn và các biện pháp tương ứng.
- **Consumer owner:** chứng minh dữ liệu được nhận là cần thiết, bảo vệ bản sao, retention và đường xóa.

Một tổ chức nhỏ có thể gộp vai trò, nhưng cần rõ ai **chịu trách nhiệm quyết định** và ai **chịu trách nhiệm thực thi**.

## 13. Những sai lầm thường gặp với classification matrix

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Mọi dữ liệu production đều RESTRICTED | Khó ưu tiên bảo vệ, tăng chi phí và không phản ánh đúng rủi ro | Đánh giá theo nội dung, tác động và quyền đọc thực tế. |
| Dữ liệu trong test/log luôn INTERNAL | Bản sao có thể chứa PII, token hoặc dữ liệu từ production | Phân loại theo nội dung, bảo vệ toàn tuyến. |
| Có quyền đọc là được dùng cho mọi mục đích | Phân loại không thay thế purpose limitation | Gắn nhãn với mục đích và quyền từng thao tác. |
| Mã hóa rồi có thể hạ nhãn | Khi giải mã, dữ liệu vẫn gây cùng tác động | Mã hóa là kiểm soát; không tự thay đổi nhãn. |
| Chỉ phân loại bảng, bỏ qua field | Một trường nhạy cảm có thể nằm trong bảng đa mục đích | Gắn nhãn cấp trường và kiểm tra access boundary. |
| Masking vài ký tự nghĩa là đã ẩn danh | Vẫn có thể tái nhận diện hoặc ghép nguồn khác | Đánh giá phép biến đổi và rủi ro còn lại. |
| Nhãn CONFIDENTIAL nghĩa là giữ lâu hơn | Nhãn không định nghĩa thời hạn retention | Chọn thời hạn theo mục đích, nghĩa vụ và chính sách. |
| Nhãn chỉ nằm trong slide/policy | API, export và log không tự bị chặn | Liên kết với policy enforcement và ca kiểm tra. |
| Dùng timestamp mới nhất để chọn SoR | Bản sao hoặc dữ liệu chưa xác minh có thể mới hơn | Dựa trên quyền thẩm định và quy tắc nghiệp vụ. |
| Không cập nhật ma trận khi có dữ liệu mới | Nhãn và biện pháp xử lý nhanh lỗi thời | Đặt review trigger, owner và version chính sách. |

## 14. Kiểm chứng classification matrix trong thực tế

Những ca kiểm tra sau có thể dùng khi review một tính năng mới hoặc định kỳ đánh giá dữ liệu:

1. **Thêm trường RESTRICTED vào bảng:** xác minh API dùng chung không vô tình trả trường mới; người có quyền CONFIDENTIAL không tự đọc được nó.
2. **Tạo CSV export từ hồ sơ khách hàng:** xác minh đúng trường, đúng người nhận, nơi lưu được bảo vệ và thời hạn xóa.
3. **Bật DEBUG khi lỗi:** log ứng dụng, proxy, collector không ghi token hoặc toàn bộ nội dung nhạy cảm.
4. **Tạo cache/read model:** nhãn, quyền, TTL và cơ chế xử lý khi dữ liệu nguồn bị xóa được xác định rõ.
5. **Tạo báo cáo tổng hợp:** đánh giá khả năng suy luận từ nhóm nhỏ trước khi đề xuất hạ mức hoặc công bố.
6. **Sao chép dữ liệu sang test:** mặc định dùng dữ liệu giả; ngoại lệ có phê duyệt, giảm dữ liệu và retention riêng.
7. **Đổi vai trò nhân viên:** quyền đọc, tìm kiếm và export dữ liệu nhạy cảm được rà soát/thu hồi.
8. **Restore backup:** khôi phục không làm dữ liệu đã được xử lý/xóa hợp lệ xuất hiện trở lại mà thiếu đối soát.
9. **Chỉnh sửa tài liệu PUBLIC:** kiểm soát tính toàn vẹn hoạt động dù dữ liệu có thể công khai.
10. **Tài sản PENDING_REVIEW:** kiểm tra không có quyền xuất/chia sẻ rộng trong lúc chưa phân loại.

Các chỉ báo để theo dõi gồm tỷ lệ asset có nhãn và owner, số tài sản chưa được phân loại, thời gian xử lý PENDING_REVIEW, số lần phát hiện trường nhạy cảm trong log, số export thiếu mục đích/retention, và số bản sao có nhãn không nhất quán với nội dung nguồn. Việc thu thập chỉ báo cũng phải tránh tạo thêm dữ liệu nhạy cảm trong hệ thống giám sát.

## 15. Bài tập: xây dựng ma trận cho một hệ thống bán hàng

Một hệ thống gồm các tài sản sau:

~~~text
public-faq: bài trợ giúp đã phát hành
internal-runbook: hướng dẫn thao tác nhân viên
order-db: mã đơn, trạng thái, mã tài khoản, địa chỉ giao hàng
support-db: ticketId, email, nội dung yêu cầu, ảnh giấy tờ đính kèm
secrets-store: khóa truy cập dịch vụ production
shipping-cache: trạng thái đơn + địa chỉ giao đầy đủ
support-debug-log: lỗi xử lý + request body có thể chứa token
analytics-warehouse: số đơn giao chậm theo tuần và khu vực
test-dataset: bản sao support-db đã che email nhưng còn ticketId
~~~

**Yêu cầu:**

1. Đề xuất nhãn bí mật cho từng tài sản; chỉ ra tài sản nào cần phân loại chi tiết theo trường.
2. Nêu ít nhất ba trường hợp cần xem xét **toàn vẹn hoặc sẵn sàng** độc lập với nhãn bí mật.
3. Chỉ ra dữ liệu nào không cần sao chép để tạo báo cáo giao trễ.
4. Nêu cách xử lý log có token và bản sao test chứa ticketId.
5. Chọn hai ca kiểm tra chứng minh chính sách thực sự được thực thi.

### Gợi ý lời giải

| Tài sản | Nhãn tham khảo | Lý do và kiểm soát chính |
| --- | --- | --- |
| public-faq | PUBLIC | Đã được công bố; vẫn cần kiểm soát ai được sửa. |
| internal-runbook | INTERNAL | Dành cho người vận hành có nhu cầu. |
| order-db | CONFIDENTIAL hoặc theo field | Có dữ liệu liên kết khách hàng và địa chỉ; kiểm soát row/column. |
| support-db | CONFIDENTIAL, với trường ảnh có thể RESTRICTED | Bảng chứa thông tin riêng tư; file đính kèm cần phân quyền riêng. |
| secrets-store | RESTRICTED | Bí mật truy cập production; quản lý khóa và quyền đặc biệt. |
| shipping-cache | CONFIDENTIAL | Bản sao địa chỉ vẫn cần quyền và TTL tương ứng. |
| support-debug-log | RESTRICTED nếu đang chứa token | Chặn nguồn ghi token, xử lý sự cố và các bản sao log. |
| analytics-warehouse | INTERNAL hoặc mức được đánh giá theo nội dung | Tổng hợp có thể ít nhạy cảm hơn; xem nguy cơ nhóm nhỏ. |
| test-dataset | Không tự hạ mức | Email đã che không chứng minh ẩn danh; ticketId vẫn có thể liên kết. |

**Toàn vẹn/sẵn sàng:** public-faq cần tính toàn vẹn của nội dung phát hành; order-db cần toàn vẹn trạng thái và lịch sử giao dịch; secrets-store cần toàn vẹn cấu hình quyền, trong khi order service có thể cần sẵn sàng cao. Những yêu cầu này được đánh giá riêng, không chỉ dựa vào nhãn CONFIDENTIAL hay PUBLIC.

**Tối thiểu hóa báo cáo:** đếm số đơn giao trễ theo tuần/khu vực thường không cần email, địa chỉ đầy đủ, nội dung ticket hoặc token. Có thể tổng hợp từ các trường thời gian, trạng thái và khu vực ở độ chi tiết phù hợp, rồi xuất số đếm thay vì dữ liệu gốc.

**Log có token:** ngừng ghi bí mật, đánh giá nơi log đã được gửi, xử lý token theo quy trình và xem các bản sao/index/backup. **Test dataset:** ưu tiên dữ liệu giả; nếu cần giữ dữ liệu thật trong một ngoại lệ được duyệt thì phải đánh giá khả năng liên kết, quyền, vị trí, nhãn và thời hạn.

**Kiểm tra:** (a) người xem dashboard không thể truy cập địa chỉ và email ở API hoặc export; (b) request lỗi chứa token giả không khiến giá trị đó xuất hiện trong application log, collector hoặc dashboard. Có thể bổ sung kiểm tra backup/restore và yêu cầu xóa.

### Checklist tự đánh giá

- Tôi đã phân biệt **ma trận chọn nhãn** và **ma trận kiểm soát theo nhãn** chưa?
- Tiêu chí nhãn có dựa trên **nội dung, tác động, mục đích và khả năng liên kết**, thay vì tên hệ thống?
- Tôi có đánh giá riêng **bí mật, toàn vẹn và sẵn sàng**?
- Khi asset có nhiều trường, tôi biết **phạm vi quyền đọc thực tế** và trường nhạy cảm nhất người nhận có thể xem?
- Bản sao, log, backup, file tạm, dữ liệu kiểm thử và bản xuất có được **phân loại theo nội dung**?
- Quyết định hạ mức có **lý do, bằng chứng và người phê duyệt**, không chỉ dựa vào masking hay mã hóa?
- Quyền sử dụng có xét **mục đích và sự cần thiết**, ngoài nhãn bí mật?
- Retention và xóa có dựa trên **mục đích và nghĩa vụ cụ thể**?
- Có owner, policy version, review trigger và các **ca kiểm tra enforcement**?

**Kết quả học tập mong đợi:** người học có thể thiết kế một classification matrix có tiêu chí và mức bảo vệ rõ ràng, phân loại tài sản và trường dữ liệu theo tác động thực tế, kết hợp yêu cầu toàn vẹn/sẵn sàng, ánh xạ nhãn thành quyền truy cập và biện pháp xử lý, đồng thời kiểm chứng việc phân loại được duy trì qua các luồng chia sẻ, masking, log, bản sao, retention, xóa và môi trường kiểm thử.
