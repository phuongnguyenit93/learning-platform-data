# Xử lý non-compliance trong quản trị rủi ro an toàn thông tin

Một tổ chức có thể có chính sách an toàn thông tin, quy trình phê duyệt, công cụ giám sát và chương trình đào tạo, nhưng vẫn phát sinh trường hợp không đáp ứng nghĩa vụ đã cam kết hoặc yêu cầu đang áp dụng. Ví dụ, quyền truy cập không được rà soát đúng kỳ, dữ liệu được lưu lâu hơn thời hạn cho phép, nhà cung cấp không thực hiện điều khoản bảo mật, hoặc sự cố không được thông báo theo thời hạn quy định. Nếu chỉ ghi nhận những trường hợp này như lỗi vận hành thông thường, tổ chức có thể bỏ lỡ nghĩa vụ pháp lý, hợp đồng và rủi ro đối với khách hàng.

**Non-compliance (không tuân thủ)** là tình trạng một tổ chức, đơn vị, cá nhân, hệ thống hoặc hoạt động không đáp ứng một nghĩa vụ, yêu cầu hay tiêu chí có hiệu lực áp dụng. Trong quản trị rủi ro an toàn thông tin, nghĩa vụ có thể đến từ pháp luật, quy định của cơ quan quản lý, hợp đồng, tiêu chuẩn được cam kết, chính sách nội bộ hoặc yêu cầu quản trị đã được phê duyệt. Xử lý non-compliance là quá trình xác định và xác minh sai lệch, kiểm soát tác động, thực hiện nghĩa vụ thông báo khi cần, tìm nguyên nhân, khắc phục và xác minh việc tuân thủ đã được khôi phục.

Trong module **SECURITY_GOVERNANCE_RISK**, xử lý non-compliance kết nối quản lý nghĩa vụ, đánh giá rủi ro, vận hành kiểm soát, xử lý sự cố, quản lý nhà cung cấp và kiểm toán. Mục tiêu là khôi phục sự tuân thủ, hạn chế hậu quả, ngăn tái diễn và tạo hồ sơ có thể giải trình. Mỗi trường hợp cần xác định rõ yêu cầu nào áp dụng, bằng chứng nào cho thấy sai lệch, ai chịu trách nhiệm, quyết định nào cần được đưa ra và tiêu chí nào chứng minh việc khắc phục đã hoàn tất.

## 1. Non-compliance là gì?

Non-compliance xảy ra khi tình trạng thực tế không đáp ứng một yêu cầu áp dụng. Yêu cầu đó cần có nguồn, phạm vi, chủ thể chịu trách nhiệm và thời điểm hiệu lực có thể xác định. Không phải mọi khuyến nghị hoặc thông lệ tốt đều là nghĩa vụ bắt buộc; trước khi phân loại một vấn đề là vi phạm, cần xác minh chính xác yêu cầu và tính áp dụng của nó.

Ví dụ:

- Quy định nội bộ yêu cầu rà soát quyền quản trị mỗi quý, nhưng đơn vị bỏ qua một kỳ rà soát.
- Hợp đồng yêu cầu thông báo cho khách hàng khi xảy ra sự cố thuộc phạm vi xác định, nhưng tổ chức không thực hiện đúng quy trình đã cam kết.
- Yêu cầu pháp lý áp dụng quy định về xử lý hoặc bảo vệ dữ liệu, nhưng hoạt động thực tế không đáp ứng một nghĩa vụ tương ứng.
- Tiêu chuẩn mà tổ chức cam kết áp dụng yêu cầu kiểm soát thay đổi, nhưng một số thay đổi sản xuất không có phê duyệt hoặc bằng chứng kiểm thử theo quy trình.
- Chính sách lưu trữ quy định phải xóa dữ liệu sau khi hết mục đích và thời hạn được phép, nhưng dữ liệu vẫn còn trong hệ thống hoặc bản sao lưu ngoài quy trình.

Một trường hợp có thể là non-compliance ngay cả khi chưa gây ra tổn thất hoặc sự cố. Ngược lại, một sự cố an toàn thông tin không tự động chứng minh có vi phạm nghĩa vụ; cần xem xét nghĩa vụ áp dụng, tình trạng kiểm soát và các sự kiện liên quan.

## 2. Phân biệt non-compliance với các khái niệm gần nhau

Phân loại đúng giúp chọn quy trình xử lý và người có thẩm quyền phù hợp.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Non-compliance | Không đáp ứng một nghĩa vụ hoặc yêu cầu áp dụng | Không thực hiện thông báo theo điều khoản hợp đồng |
| Control deviation | Kiểm soát không được thực hiện đúng tiêu chí hoặc quy trình | Bỏ lỡ một lần rà soát quyền truy cập |
| Control deficiency | Thiết kế hoặc vận hành kiểm soát có thiếu sót làm tăng khả năng không đạt mục tiêu | Quy trình không có bước thu hồi quyền khi nhân viên chuyển bộ phận |
| Security incident | Sự kiện ảnh hưởng hoặc có khả năng ảnh hưởng đến tính bí mật, toàn vẹn hay sẵn sàng | Tài khoản bị chiếm và dữ liệu bị truy cập trái phép |
| Data breach | Sự kiện liên quan đến dữ liệu bị truy cập, tiết lộ, thay đổi, mất hoặc xử lý trái phép theo định nghĩa áp dụng | Dữ liệu cá nhân bị gửi nhầm cho người không có quyền |
| Policy exception/waiver | Ngoại lệ được phê duyệt theo cơ chế hợp lệ đối với yêu cầu nội bộ có thể cho phép ngoại lệ | Tạm thời dùng quy trình kiểm soát bù trừ cho hệ thống cũ |
| Risk acceptance | Quyết định có thẩm quyền chấp nhận rủi ro còn lại | Lãnh đạo chấp nhận residual risk trong thời hạn và điều kiện xác định |

Một sai lệch kiểm soát có thể đồng thời tạo ra non-compliance nếu kiểm soát đó là phương tiện để đáp ứng nghĩa vụ. Một sự cố có thể dẫn đến non-compliance nếu tổ chức không thực hiện nghĩa vụ ứng phó hoặc thông báo. Một ngoại lệ nội bộ được phê duyệt không thể miễn trừ nghĩa vụ pháp luật hoặc hợp đồng nếu bên có thẩm quyền không cho phép điều đó.

## 3. Xác định nguồn và tính áp dụng của nghĩa vụ

Trước khi kết luận không tuân thủ, tổ chức cần xác định yêu cầu cụ thể và liệu yêu cầu đó có áp dụng cho hoạt động, pháp nhân, dữ liệu, địa điểm, khách hàng hoặc thời kỳ đang xem xét hay không.

### Các nguồn nghĩa vụ phổ biến

- **Pháp luật và quy định:** luật, nghị định, thông tư, quy định chuyên ngành, quyết định hoặc yêu cầu có hiệu lực của cơ quan có thẩm quyền.
- **Hợp đồng và thỏa thuận:** hợp đồng khách hàng, hợp đồng nhà cung cấp, thỏa thuận xử lý dữ liệu, SLA và điều khoản an toàn thông tin.
- **Tiêu chuẩn và chứng nhận:** tiêu chuẩn hoặc chương trình mà tổ chức tự nguyện áp dụng, đăng ký chứng nhận hoặc cam kết với bên liên quan.
- **Chính sách nội bộ:** chính sách, tiêu chuẩn, quy trình và quyết định quản trị được phê duyệt.
- **Yêu cầu của khách hàng hoặc đối tác:** yêu cầu bảo mật, đánh giá nhà cung cấp, điều kiện tham gia chuỗi cung ứng hoặc yêu cầu sử dụng dịch vụ.
- **Cam kết công khai:** tuyên bố về quyền riêng tư, bảo mật, lưu trữ hoặc xử lý dữ liệu mà tổ chức đã đưa ra và phải quản lý theo nghĩa vụ tương ứng.

### Kiểm tra tính áp dụng

Với mỗi nghĩa vụ, cần làm rõ:

- Nguồn văn bản, điều khoản hoặc quyết định cụ thể.
- Phiên bản và ngày hiệu lực.
- Pháp nhân, đơn vị, sản phẩm hoặc dịch vụ thuộc phạm vi.
- Loại dữ liệu, chủ thể dữ liệu, giao dịch hoặc hoạt động được điều chỉnh.
- Điều kiện kích hoạt nghĩa vụ và thời hạn phải thực hiện.
- Chủ thể chịu trách nhiệm và cơ chế chứng minh việc đáp ứng.
- Ngoại lệ hoặc điều kiện loại trừ có được quy định rõ không.

Không nên ghi “vi phạm luật bảo vệ dữ liệu” nếu chưa xác định điều khoản, chủ thể, hoạt động xử lý và điều kiện áp dụng. Khi có nghi vấn về cách diễn giải pháp luật hoặc nghĩa vụ hợp đồng, cần chuyển cho bộ phận pháp lý hoặc chuyên gia phù hợp để xác minh. Bài học này mô tả quy trình quản trị chung; thời hạn thông báo, căn cứ pháp lý và nghĩa vụ cụ thể phải được xác định theo văn bản đang có hiệu lực và hoàn cảnh thực tế.

## 4. Phát hiện và tiếp nhận non-compliance

Non-compliance có thể được phát hiện qua nhiều kênh. Tổ chức cần có cơ chế tiếp nhận thống nhất để vấn đề không bị bỏ sót hoặc xử lý riêng lẻ mà không cập nhật hồ sơ nghĩa vụ.

### Nguồn phát hiện

- Giám sát và cảnh báo từ hệ thống, công cụ bảo mật hoặc nền tảng quản lý tuân thủ.
- Tự đánh giá của đơn vị và kiểm tra định kỳ.
- Kiểm toán nội bộ, kiểm toán độc lập hoặc đánh giá của khách hàng.
- Khiếu nại, yêu cầu của chủ thể dữ liệu hoặc phản hồi từ đối tác.
- Sự cố an toàn thông tin, điều tra pháp chứng và báo cáo sự cố.
- Đánh giá nhà cung cấp, kiểm tra hợp đồng hoặc báo cáo đảm bảo bên thứ ba.
- Rà soát hồ sơ, dữ liệu giao dịch, nhật ký, quyền truy cập và ngoại lệ.
- Thông tin từ cơ quan quản lý hoặc bên có thẩm quyền.
- Thay đổi pháp luật, tiêu chuẩn, hợp đồng hoặc cách diễn giải nghĩa vụ.

### Thông tin cần ghi nhận ban đầu

Khi tiếp nhận, cần ghi:

- Thời điểm phát hiện và người tiếp nhận.
- Mô tả sự kiện hoặc tình trạng được quan sát.
- Nghĩa vụ hoặc tiêu chí có khả năng không được đáp ứng.
- Đơn vị, hệ thống, dữ liệu, khách hàng hoặc nhà cung cấp liên quan.
- Khoảng thời gian sai lệch có thể đã tồn tại.
- Bằng chứng ban đầu và nơi lưu giữ.
- Tác động đã biết, tác động tiềm tàng và điều chưa xác định.
- Hành động tức thời đã thực hiện và người chịu trách nhiệm.

Không nên trì hoãn việc kiểm soát nguy cơ đang diễn ra chỉ để hoàn thiện biểu mẫu. Có thể mở hồ sơ sơ bộ trước, sau đó bổ sung thông tin khi có bằng chứng mới.

## 5. Xác minh và phân loại trường hợp

Thông tin ban đầu có thể chưa đầy đủ hoặc chưa chính xác. Trước khi đưa ra kết luận chính thức, nhóm xử lý cần xác minh tình trạng, yêu cầu áp dụng và mối liên hệ giữa chúng.

### Các câu hỏi xác minh

- Yêu cầu cụ thể nào có thể đã bị vi phạm?
- Yêu cầu có hiệu lực tại thời điểm xảy ra không?
- Đối tượng và hoạt động có nằm trong phạm vi không?
- Tình trạng thực tế được chứng minh bằng bằng chứng nào?
- Sai lệch xảy ra một lần hay lặp lại, có chủ đích hay do lỗi quy trình?
- Có trường hợp tương tự ở đơn vị hoặc hệ thống khác không?
- Có sự cố an toàn thông tin, dữ liệu cá nhân hoặc nghĩa vụ thông báo liên quan không?
- Có ngoại lệ hợp lệ và còn hiệu lực không?
- Những thông tin nào vẫn chưa được xác minh?

### Phân loại kết quả

| Trạng thái | Khi sử dụng | Hướng xử lý |
|---|---|---|
| Confirmed non-compliance | Bằng chứng xác nhận không đáp ứng nghĩa vụ áp dụng | Mở quy trình xử lý chính thức, đánh giá tác động và hành động |
| Potential non-compliance | Có dấu hiệu đáng tin cậy nhưng cần xác minh thêm | Bảo toàn bằng chứng, kiểm soát rủi ro và điều tra |
| Control deviation without confirmed breach | Có sai lệch kiểm soát nhưng chưa chứng minh vi phạm nghĩa vụ | Xử lý thiếu sót kiểm soát và đánh giá khả năng phát sinh nghĩa vụ |
| Not substantiated | Bằng chứng không hỗ trợ nhận định ban đầu | Ghi lý do, lưu bằng chứng và đóng theo thẩm quyền |
| Approved internal exception | Có ngoại lệ nội bộ hợp lệ trong phạm vi cho phép | Theo dõi điều kiện, thời hạn và kiểm soát bù trừ |
| Third-party issue | Sai lệch thuộc nhà cung cấp hoặc bên xử lý khác | Kích hoạt điều khoản hợp đồng, đánh giá tác động và phối hợp |

Phân loại có thể thay đổi khi có thông tin mới. Hồ sơ cần lưu lịch sử thay đổi trạng thái, người quyết định và căn cứ, không xóa kết luận sơ bộ đã được dùng để kích hoạt hành động.

## 6. Đánh giá mức độ nghiêm trọng và tác động

Không phải mọi trường hợp không tuân thủ đều có cùng mức độ. Ưu tiên xử lý cần dựa trên nghĩa vụ, phạm vi, thời gian, tác động và khả năng tiếp diễn, không chỉ dựa vào số lượng trường hợp.

### Các yếu tố đánh giá

- **Tính chất nghĩa vụ:** yêu cầu pháp lý, hợp đồng, chính sách nội bộ hay cam kết tự nguyện.
- **Mức độ trọng yếu:** nghĩa vụ liên quan đến dữ liệu nhạy cảm, dịch vụ thiết yếu, quyền con người hoặc kiểm soát trọng yếu đến đâu.
- **Phạm vi:** số lượng hồ sơ, hệ thống, đơn vị, khách hàng hoặc quốc gia bị ảnh hưởng.
- **Thời gian:** sai lệch tồn tại bao lâu, có đang tiếp diễn và đã được phát hiện muộn không.
- **Tác động:** tổn thất, gián đoạn, quyền riêng tư, uy tín, pháp lý, hợp đồng hoặc an toàn con người.
- **Khả năng tái diễn:** nguyên nhân còn tồn tại, có tính hệ thống hoặc có dấu hiệu cố ý không.
- **Nghĩa vụ thông báo:** có thời hạn hoặc điều kiện báo cáo cho cơ quan quản lý, khách hàng, đối tác hay chủ thể dữ liệu không.
- **Phụ thuộc:** vấn đề có thể ảnh hưởng nhiều BU, nhà cung cấp hoặc dịch vụ dùng chung không.
- **Mức độ hợp tác:** tổ chức có thể xác định phạm vi và kiểm soát tình trạng kịp thời không.

### Thang phân loại tham khảo

| Mức | Mô tả tham khảo | Phản ứng quản trị |
|---|---|---|
| Nghiêm trọng (Critical) | Vi phạm nghĩa vụ trọng yếu hoặc có tác động lớn, đang tiếp diễn, ảnh hưởng rộng hay có nguy cơ tức thời | Kích hoạt quản lý khẩn cấp, chuyển cấp lãnh đạo/pháp lý, đánh giá nghĩa vụ thông báo và nguồn lực ngay |
| Cao (High) | Nghĩa vụ quan trọng không được đáp ứng, phạm vi đáng kể hoặc có khả năng tái diễn | Ưu tiên xử lý, đặt thời hạn ngắn, giám sát cấp quản lý và xem xét thông báo |
| Trung bình (Medium) | Sai lệch có phạm vi hạn chế, tác động được kiểm soát nhưng vẫn cần khắc phục | Giao chủ sở hữu, thời hạn cụ thể và theo dõi đến khi xác minh |
| Thấp (Low) | Sai lệch nhỏ, không có tác động đáng kể đã biết và có thể khắc phục nhanh | Sửa lỗi, lưu bằng chứng và theo dõi xu hướng tái diễn |
| Chưa xác định (Undetermined) | Chưa đủ thông tin để kết luận mức độ | Duy trì biện pháp thận trọng, bổ sung điều tra và đặt hạn đánh giá lại |

Đây là thang tham khảo. Tổ chức cần định nghĩa ngưỡng, thẩm quyền và thời hạn phản ứng phù hợp với nghĩa vụ áp dụng. Một vi phạm có phạm vi nhỏ vẫn có thể nghiêm trọng vì tính chất, ví dụ truy cập trái phép vào dữ liệu đặc biệt nhạy cảm hoặc không thực hiện nghĩa vụ pháp lý bắt buộc.

## 7. Hành động tức thời: kiểm soát tình trạng và ngăn tác động tăng thêm

Khi phát hiện non-compliance đang tiếp diễn hoặc có thể gây hậu quả, tổ chức cần hành động phù hợp để ngăn tình trạng kéo dài. Các hành động tức thời có thể gồm:

- Tạm dừng hoạt động, giao dịch, luồng dữ liệu hoặc quyền truy cập liên quan khi cần thiết và được phép.
- Thu hồi hoặc giới hạn quyền không phù hợp.
- Cô lập hệ thống hoặc tài khoản bị ảnh hưởng nếu có yếu tố sự cố an toàn thông tin.
- Bảo vệ dữ liệu và ngăn tiết lộ, thay đổi hoặc xóa trái phép.
- Chặn việc tiếp tục xử lý dữ liệu hoặc sử dụng nhà cung cấp trong phạm vi cần thiết.
- Kích hoạt quy trình ứng phó sự cố, quyền riêng tư, pháp lý hoặc quản lý nhà cung cấp khi có liên quan.
- Thông báo cho chủ sở hữu rủi ro, lãnh đạo và các chức năng cần thiết.
- Đặt biện pháp bù trừ tạm thời để duy trì hoạt động an toàn trong khi khắc phục.

Hành động tức thời cần cân bằng giữa kiểm soát tác động và duy trì hoạt động thiết yếu. Quyết định tạm dừng dịch vụ hoặc thu hồi quyền diện rộng cần xem xét hậu quả vận hành, phương án thay thế và người có thẩm quyền. Mọi hành động cần có thời gian, người thực hiện, lý do và kết quả được ghi nhận.

## 8. Bảo toàn bằng chứng và khả năng truy vết

Bằng chứng có thể cần cho điều tra nội bộ, kiểm toán, giải quyết tranh chấp, thông báo theo nghĩa vụ hoặc làm việc với cơ quan có thẩm quyền. Vì vậy, tổ chức cần bảo toàn bằng chứng ngay khi có nghi vấn đáng tin cậy.

### Các loại bằng chứng

- Văn bản nghĩa vụ, điều khoản hợp đồng, chính sách và phiên bản có hiệu lực.
- Nhật ký hệ thống, truy cập, thay đổi, cảnh báo và hoạt động quản trị.
- Hồ sơ phê duyệt, yêu cầu, rà soát, ngoại lệ và thu hồi quyền.
- Dữ liệu giao dịch, báo cáo xử lý, lịch sử chia sẻ hoặc chuyển dữ liệu.
- Email, thông báo, ticket, biên bản họp và trao đổi với nhà cung cấp.
- Cấu hình, ảnh chụp màn hình, báo cáo quét hoặc kết quả kiểm thử.
- Hồ sơ sự cố, dòng thời gian, hành động ứng phó và quyết định quản trị.
- Bằng chứng khắc phục và kết quả xác minh sau thay đổi.

### Nguyên tắc bảo toàn

- Giữ bản gốc hoặc bản xuất có thể xác minh nguồn gốc.
- Ghi nhận ai thu thập, thời điểm, hệ thống nguồn và phương pháp trích xuất.
- Bảo vệ tính toàn vẹn, hạn chế quyền sửa và lưu lịch sử truy cập.
- Dùng dấu thời gian và mã định danh để liên kết hồ sơ.
- Ghi nhận chuỗi bàn giao (chain of custody) khi bằng chứng có thể dùng cho điều tra hoặc thủ tục pháp lý.
- Không tự ý xóa, ghi đè hoặc chỉnh sửa dữ liệu liên quan.
- Áp dụng thời hạn lưu giữ và quyền truy cập phù hợp; tránh thu thập dữ liệu cá nhân không cần thiết.

Khi có khả năng phát sinh tranh chấp hoặc điều tra chính thức, cần tham vấn pháp lý về yêu cầu bảo toàn hồ sơ, legal hold và cách xử lý dữ liệu. Không phải mọi trường hợp non-compliance đều cần quy trình pháp chứng, nhưng quyết định không bảo toàn phải có căn cứ.

## 9. Xác định nghĩa vụ thông báo và chuyển cấp

Một trong những rủi ro lớn khi xử lý non-compliance là bỏ lỡ thời hạn thông báo hoặc không chuyển cấp kịp thời. Tổ chức cần xác định riêng từng loại nghĩa vụ, bên nhận thông báo, điều kiện kích hoạt và mốc thời gian.

### Những bên có thể cần được thông báo

- Cơ quan quản lý hoặc cơ quan có thẩm quyền.
- Khách hàng, đối tác hoặc bên kiểm soát dữ liệu theo hợp đồng.
- Chủ thể dữ liệu hoặc cá nhân bị ảnh hưởng nếu nghĩa vụ áp dụng yêu cầu.
- Hội đồng quản trị, ủy ban kiểm toán hoặc ban điều hành.
- Đơn vị bảo hiểm, nhà cung cấp hoặc bên xử lý liên quan theo điều khoản phù hợp.
- Bộ phận pháp lý, quyền riêng tư, tuân thủ, an toàn thông tin và truyền thông.

### Cách xác định nghĩa vụ

Với mỗi bên nhận, cần ghi:

- Nguồn nghĩa vụ và điều khoản cụ thể.
- Sự kiện kích hoạt và tiêu chí xác định thời điểm bắt đầu tính hạn.
- Thời hạn và hình thức thông báo.
- Nội dung tối thiểu phải cung cấp.
- Người chịu trách nhiệm phê duyệt và gửi.
- Cơ chế cập nhật bổ sung nếu thông tin ban đầu chưa đầy đủ.
- Bằng chứng đã gửi, đã nhận và trao đổi tiếp theo.

Không áp dụng một thời hạn chung cho mọi sự cố hoặc mọi loại non-compliance. Thời hạn phụ thuộc luật, ngành, hợp đồng, loại dữ liệu, vai trò của tổ chức và hoàn cảnh cụ thể. Khi chưa rõ, cần chuyển pháp lý/tuân thủ ngay để xác minh; không tự suy đoán hoặc chờ điều tra hoàn tất mới xem xét nghĩa vụ thông báo.

### Chuyển cấp

Chuyển cấp cần thực hiện khi vấn đề vượt thẩm quyền đơn vị, có tác động trọng yếu, có thể cần thông báo, liên quan nhiều pháp nhân/BU, có nguy cơ tiếp diễn hoặc cần quyết định về dừng hoạt động, nguồn lực hay chấp nhận rủi ro. Hồ sơ chuyển cấp nên nêu tình trạng đã xác minh, điều chưa biết, lựa chọn, thời hạn cần quyết định và hậu quả nếu chậm.

## 10. Điều tra nguyên nhân gốc

Khắc phục một biểu hiện riêng lẻ không đảm bảo vấn đề sẽ không tái diễn. Tổ chức cần hiểu vì sao nghĩa vụ không được đáp ứng và yếu tố nào cho phép sai lệch xảy ra hoặc kéo dài.

### Nhóm nguyên nhân thường gặp

- **Quản trị:** không có chủ sở hữu nghĩa vụ, trách nhiệm chồng chéo hoặc cơ chế giám sát không rõ.
- **Nhận diện nghĩa vụ:** danh mục yêu cầu thiếu, lỗi thời hoặc không cập nhật khi có thay đổi pháp luật/hợp đồng.
- **Thiết kế quy trình:** thiếu bước kiểm tra, phê duyệt, thông báo hoặc xử lý ngoại lệ.
- **Công nghệ:** hệ thống không hỗ trợ giới hạn, lưu log, tự động hóa hoặc kiểm tra cần thiết.
- **Dữ liệu:** danh mục tài sản, dữ liệu cá nhân, nhà cung cấp hoặc giao dịch không đầy đủ.
- **Con người:** thiếu đào tạo, năng lực, thời gian hoặc phân tách nhiệm vụ.
- **Nhà cung cấp:** điều khoản, giám sát, quyền truy cập hoặc cơ chế báo cáo không phù hợp.
- **Văn hóa và hành vi:** bỏ qua quy trình, cố ý vượt kiểm soát hoặc ưu tiên tiến độ hơn nghĩa vụ.
- **Thay đổi:** thay đổi sản phẩm, kiến trúc, pháp nhân hoặc luồng dữ liệu không kích hoạt đánh giá tuân thủ.

### Phương pháp phân tích

Có thể sử dụng 5 Whys, sơ đồ xương cá (Ishikawa), phân tích cây lỗi hoặc phân tích dòng thời gian. Phương pháp cần phù hợp với mức độ và độ phức tạp của vấn đề. Không nên dừng ở kết luận “nhân viên bất cẩn” nếu quy trình không rõ, công cụ không hỗ trợ hoặc khối lượng công việc khiến sai sót dễ xảy ra.

Phân tích cần phân biệt:

- **Nguyên nhân trực tiếp:** hành động hoặc điều kiện ngay trước sai lệch.
- **Nguyên nhân góp phần:** yếu tố làm tăng khả năng hoặc kéo dài sai lệch.
- **Nguyên nhân hệ thống:** thiếu sót trong quản trị, quy trình, công nghệ hoặc giám sát khiến vấn đề có thể xảy ra ở nhiều nơi.

## 11. Xây dựng kế hoạch khắc phục và phòng ngừa

Kế hoạch khắc phục cần xử lý tình trạng hiện tại và nguyên nhân gốc, đồng thời giảm nguy cơ tái diễn. Có thể phân biệt ba lớp hành động:

- **Correction (sửa chữa tức thời):** sửa trường hợp cụ thể, ví dụ thu hồi quyền sai hoặc xóa bản sao dữ liệu không còn được phép lưu.
- **Corrective action (hành động khắc phục):** loại bỏ nguyên nhân của non-compliance đã xảy ra, ví dụ sửa quy trình chuyển bộ phận và tích hợp với IAM.
- **Preventive/improvement action (hành động phòng ngừa/cải tiến):** xử lý nguy cơ tương tự ở nơi khác, ví dụ áp dụng quy trình thu hồi tự động cho mọi hệ thống và BU.

Một kế hoạch tốt nên có:

- Mã phát hiện và nghĩa vụ liên quan.
- Mô tả tình trạng, phạm vi và nguyên nhân gốc.
- Hành động tức thời đã thực hiện.
- Hành động sửa chữa, khắc phục và phòng ngừa.
- Chủ sở hữu hành động và người phê duyệt.
- Nguồn lực, phụ thuộc và thời hạn.
- Rủi ro tạm thời trong thời gian chờ hoàn thành.
- Bằng chứng cần cung cấp và tiêu chí xác minh.
- Ngày đánh giá lại và điều kiện đóng hồ sơ.

Không nên đặt hành động chung chung như “nâng cao nhận thức” hoặc “tăng cường kiểm soát” mà không nêu ai làm gì, trên phạm vi nào, trong thời hạn nào và kết quả được chứng minh ra sao.

## 12. Quản lý ngoại lệ và chấp nhận rủi ro

Một số yêu cầu nội bộ có thể cho phép ngoại lệ theo quy trình được phê duyệt. Tuy nhiên, ngoại lệ phải có ranh giới rõ và không được dùng để hợp thức hóa vi phạm nghĩa vụ pháp lý hoặc hợp đồng.

### Ngoại lệ hợp lệ

Một ngoại lệ nội bộ cần có:

- Yêu cầu được đề nghị ngoại lệ và lý do.
- Phạm vi, tài sản, đơn vị và thời hạn.
- Đánh giá rủi ro và tác động đến nghĩa vụ liên quan.
- Kiểm soát bù trừ và người chịu trách nhiệm.
- Người phê duyệt đúng thẩm quyền.
- Ngày hết hạn, điều kiện chấm dứt và kế hoạch quay lại trạng thái chuẩn.

### Khi đã xảy ra non-compliance

Không thể đổi tên một vi phạm đã xảy ra thành “ngoại lệ” để tránh ghi nhận. Tổ chức cần xử lý tình trạng, đánh giá nghĩa vụ và lưu hồ sơ. Quyết định chấp nhận residual risk có thể quản lý phần rủi ro còn lại sau khi kiểm soát tác động, nhưng không xóa bỏ sự kiện không tuân thủ hoặc miễn trừ nghĩa vụ báo cáo và khắc phục nếu các nghĩa vụ đó áp dụng.

## 13. Xác minh khắc phục và tiêu chí đóng non-compliance

Một hồ sơ không nên được đóng chỉ vì hành động đã được đánh dấu hoàn thành. Cần xác minh rằng biện pháp đã được triển khai, xử lý đúng nguyên nhân và tạo ra kết quả đáp ứng nghĩa vụ.

### Nội dung xác minh

- Tình trạng không tuân thủ ban đầu đã được sửa chưa?
- Nghĩa vụ áp dụng hiện được đáp ứng trong phạm vi liên quan chưa?
- Hành động khắc phục có xử lý nguyên nhân gốc không?
- Có cần kiểm tra các hệ thống, BU hoặc nhà cung cấp tương tự không?
- Kiểm soát mới có thiết kế phù hợp và bao phủ đủ không?
- Kiểm soát có vận hành trong khoảng thời gian đủ để chứng minh tính ổn định không?
- Bằng chứng có đầy đủ, chính xác, truy vết được và được phê duyệt không?
- Nghĩa vụ thông báo, phản hồi hoặc cam kết với bên liên quan đã được hoàn thành chưa?
- Residual risk đã được đánh giá lại và chấp nhận đúng thẩm quyền chưa?

### Trạng thái hồ sơ tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| Open | Đã ghi nhận, đang xác minh hoặc xử lý |
| Contained | Đã kiểm soát tình trạng tức thời, còn hành động tiếp theo |
| Under investigation | Đang xác minh phạm vi, nguyên nhân hoặc nghĩa vụ |
| Action planned | Kế hoạch được phê duyệt và có người phụ trách |
| In progress | Hành động đang được triển khai |
| Pending verification | Đã báo hoàn thành, chờ kiểm tra bằng chứng và hiệu lực |
| Closed | Đã đáp ứng tiêu chí đóng và được phê duyệt |
| Reopened | Mở lại do bằng chứng mới, tái diễn hoặc khắc phục không hiệu quả |

Đóng hồ sơ cần nêu người xác minh, người phê duyệt, ngày đóng và căn cứ. Nếu chỉ sửa trường hợp cụ thể nhưng nguyên nhân hệ thống chưa được xử lý, có thể đóng correction nhưng vẫn phải giữ corrective action mở.

## 14. Quản lý non-compliance của nhà cung cấp và bên thứ ba

Tổ chức có thể chịu rủi ro khi nhà cung cấp không đáp ứng điều khoản bảo mật, xử lý dữ liệu, báo cáo sự cố hoặc yêu cầu kiểm soát. Việc thuê ngoài không tự động chuyển hết trách nhiệm của tổ chức.

Khi phát hiện vấn đề ở nhà cung cấp, cần:

- Xác định dịch vụ, dữ liệu, hệ thống và BU phụ thuộc.
- Xác định điều khoản hợp đồng, phụ lục xử lý dữ liệu và nghĩa vụ liên quan.
- Xác minh sự kiện, phạm vi, thời gian và bằng chứng từ nhà cung cấp.
- Đánh giá khả năng ảnh hưởng đến dữ liệu, dịch vụ và nghĩa vụ của tổ chức.
- Kích hoạt đầu mối hợp đồng, pháp lý, an toàn thông tin và chủ sở hữu dịch vụ.
- Xác định quyền kiểm tra, yêu cầu khắc phục, thông báo và biện pháp theo hợp đồng.
- Xem xét giới hạn kết nối, tạm dừng truy cập, chuyển dịch vụ hoặc phương án dự phòng.
- Theo dõi kế hoạch khắc phục và xác minh độc lập khi cần.

Nếu nhiều BU dùng chung nhà cung cấp, cần có một đầu mối điều phối cấp doanh nghiệp và liên kết các tác động riêng. Tránh để từng BU xử lý riêng mà không nhận diện sự cố hoặc vi phạm có tính hệ thống.

## 15. Quy trình xử lý non-compliance

Một quy trình có thể được triển khai theo các bước sau:

### Bước 1: Tiếp nhận và ghi nhận

Ghi thời điểm, nguồn phát hiện, mô tả, hệ thống, đơn vị và nghĩa vụ có khả năng liên quan. Mở hồ sơ sơ bộ khi cần và chỉ định người điều phối.

### Bước 2: Kiểm soát tức thời

Ngăn sai lệch tiếp diễn, hạn chế tác động và bảo toàn bằng chứng. Kích hoạt quy trình sự cố hoặc bảo vệ dữ liệu nếu có dấu hiệu tương ứng.

### Bước 3: Xác minh nghĩa vụ và tình trạng

Đối chiếu văn bản, hợp đồng, chính sách và tiêu chí với bằng chứng thực tế. Xác định tính áp dụng, thời gian, phạm vi và trạng thái confirmed/potential/not substantiated.

### Bước 4: Đánh giá mức độ và chuyển cấp

Đánh giá tác động, phạm vi, nghĩa vụ thông báo, khả năng tái diễn và rủi ro còn lại. Chuyển cấp đến pháp lý, tuân thủ, lãnh đạo hoặc cơ quan xử lý phù hợp theo quy trình.

### Bước 5: Xác định nghĩa vụ thông báo

Xác minh bên nhận, điều kiện kích hoạt, thời hạn, nội dung và người phê duyệt. Theo dõi việc gửi và bằng chứng tiếp nhận.

### Bước 6: Điều tra nguyên nhân gốc

Phân tích yếu tố quản trị, con người, quy trình, công nghệ, dữ liệu và nhà cung cấp. Kiểm tra phạm vi tương tự để xác định vấn đề có tính hệ thống.

### Bước 7: Lập và phê duyệt kế hoạch hành động

Xác định correction, corrective action và preventive/improvement action; giao người phụ trách, thời hạn, nguồn lực và tiêu chí xác minh.

### Bước 8: Triển khai và theo dõi

Thực hiện hành động, cập nhật trạng thái, quản lý phụ thuộc và chuyển cấp khi trễ hạn hoặc có rủi ro mới. Duy trì biện pháp tạm thời cho đến khi kiểm soát lâu dài hoạt động.

### Bước 9: Xác minh hiệu lực

Kiểm tra bằng chứng, thực hiện lại hoặc lấy mẫu hoạt động kiểm soát. Xác nhận nghĩa vụ được đáp ứng và nguyên nhân gốc đã được xử lý.

### Bước 10: Đóng hồ sơ và rút kinh nghiệm

Phê duyệt đóng, cập nhật risk register và obligation register, đánh giá residual risk, lưu hồ sơ và chia sẻ bài học phù hợp.

```mermaid
flowchart TD
    A[Phát hiện dấu hiệu non-compliance] --> B[Tiếp nhận và ghi hồ sơ]
    B --> C[Kiểm soát tức thời và bảo toàn bằng chứng]
    C --> D[Xác minh nghĩa vụ, phạm vi và tình trạng]
    D --> E[Đánh giá mức độ và nghĩa vụ thông báo]
    E --> F[Chuyển cấp và thực hiện thông báo khi áp dụng]
    F --> G[Điều tra nguyên nhân gốc]
    G --> H[Lập kế hoạch khắc phục/phòng ngừa]
    H --> I[Triển khai và theo dõi]
    I --> J[Xác minh hiệu lực và nghĩa vụ]
    J --> K{Đạt tiêu chí đóng?}
    K -->|Chưa| H
    K -->|Đạt| L[Phê duyệt đóng, cập nhật hồ sơ]
```

## 16. Vai trò và trách nhiệm

Xử lý non-compliance thường liên quan nhiều chức năng. Cần xác định rõ ai phát hiện, ai xác minh nghĩa vụ, ai kiểm soát tác động, ai quyết định và ai xác nhận khắc phục.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu nghĩa vụ (obligation owner) | Theo dõi yêu cầu áp dụng, cập nhật thay đổi và phối hợp chứng minh tuân thủ |
| Chủ sở hữu rủi ro | Đánh giá tác động đến mục tiêu, đề xuất xử lý và theo dõi residual risk |
| Chủ sở hữu kiểm soát | Giải thích kiểm soát, cung cấp bằng chứng và triển khai khắc phục |
| Đơn vị vận hành | Kiểm soát tình trạng, cung cấp log, dữ liệu và thực hiện hành động kỹ thuật |
| Pháp lý | Diễn giải nghĩa vụ pháp luật/hợp đồng, tư vấn thông báo, bảo toàn hồ sơ và tranh chấp |
| Tuân thủ/GRC | Duy trì quy trình, obligation register, phân loại, theo dõi và báo cáo |
| An toàn thông tin | Đánh giá sự cố, kiểm soát kỹ thuật, tác động và biện pháp giảm thiểu |
| Quyền riêng tư/bảo vệ dữ liệu | Đánh giá tác động dữ liệu cá nhân và nghĩa vụ liên quan khi áp dụng |
| Mua sắm/quản lý nhà cung cấp | Kích hoạt điều khoản, phối hợp yêu cầu khắc phục và theo dõi bên thứ ba |
| Lãnh đạo có thẩm quyền | Quyết định nguồn lực, dừng hoạt động, chấp nhận rủi ro và chuyển cấp theo thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập chất lượng quy trình và bằng chứng; không sở hữu việc khắc phục |

Trong mô hình ba tuyến, tuyến một quản lý hoạt động và khắc phục; tuyến hai hướng dẫn, giám sát và thách thức; tuyến ba cung cấp đảm bảo độc lập. Pháp lý, quyền riêng tư và các chuyên gia chuyên môn tham gia theo bản chất nghĩa vụ. Kiểm toán nội bộ không nên trở thành người trực tiếp quyết định hoặc vận hành hành động mà sau đó họ phải đánh giá độc lập.

## 17. Hồ sơ quản lý non-compliance

Hồ sơ cần đủ chi tiết để truy vết từ nghĩa vụ đến bằng chứng, quyết định và kết quả khắc phục.

| Trường | Nội dung |
|---|---|
| Mã hồ sơ | Định danh duy nhất và liên kết mã rủi ro/sự cố nếu có |
| Ngày phát hiện | Thời điểm phát hiện, tiếp nhận và người báo cáo |
| Nguồn phát hiện | Kiểm toán, giám sát, khiếu nại, tự đánh giá, nhà cung cấp hoặc cơ quan quản lý |
| Nghĩa vụ liên quan | Nguồn, điều khoản, phiên bản, hiệu lực và phạm vi áp dụng |
| Tình trạng | Mô tả thực tế, thời gian, phạm vi và bằng chứng |
| Phân loại | Confirmed, potential, deviation, not substantiated hoặc exception |
| Mức độ | Mức nghiêm trọng, tác động, khả năng tái diễn và lý do |
| Hành động tức thời | Biện pháp kiểm soát, người thực hiện và kết quả |
| Thông báo/chuyển cấp | Bên nhận, căn cứ, thời hạn, người phê duyệt và bằng chứng gửi |
| Nguyên nhân gốc | Nguyên nhân trực tiếp, góp phần và hệ thống |
| Kế hoạch hành động | Correction, corrective/preventive action, owner và deadline |
| Xác minh | Tiêu chí, phương pháp, bằng chứng và người xác minh |
| Quyết định đóng | Người phê duyệt, ngày đóng và căn cứ |
| Rủi ro còn lại | Residual risk, quyết định chấp nhận và lịch rà soát |

Hồ sơ nên liên kết với obligation register, risk register, control register, incident register và hồ sơ nhà cung cấp khi phù hợp. Cần phân quyền truy cập vì hồ sơ có thể chứa dữ liệu cá nhân, thông tin pháp lý, bằng chứng điều tra hoặc chi tiết lỗ hổng.

## 18. Chỉ số theo dõi và báo cáo

Chỉ số giúp lãnh đạo biết non-compliance có được phát hiện, xử lý và ngăn tái diễn hiệu quả hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Số trường hợp non-compliance theo mức độ | Quy mô và phân bố vấn đề | Phân tích theo nghĩa vụ, BU, hệ thống và kỳ |
| Thời gian từ phát hiện đến containment | Tốc độ kiểm soát tác động | Định nghĩa mốc bắt đầu và kết thúc rõ ràng |
| Tỷ lệ trường hợp được phân loại đúng hạn | Khả năng xác minh và chuyển xử lý | Cần quy định SLA nội bộ theo mức độ |
| Tỷ lệ nghĩa vụ thông báo được thực hiện đúng hạn | Khả năng đáp ứng yêu cầu thông báo | Mẫu số phải xác định các trường hợp thực sự có nghĩa vụ |
| Số hành động khắc phục quá hạn | Khoảng trống xử lý còn tồn tại | Phân tích tuổi, mức độ và nguyên nhân trễ |
| Tỷ lệ hành động được xác minh hiệu lực | Chất lượng khắc phục | Không chỉ dựa trên trạng thái tự báo cáo |
| Tỷ lệ tái diễn | Khả năng xử lý nguyên nhân gốc | Phân biệt cùng nguyên nhân và sự kiện mới |
| Số trường hợp liên quan nhà cung cấp | Mức độ rủi ro bên thứ ba | Kết hợp mức trọng yếu và quyền khắc phục theo hợp đồng |
| Tỷ lệ nghĩa vụ có owner và bằng chứng cập nhật | Chất lượng quản trị nghĩa vụ | Kiểm tra tính đầy đủ và độ mới của dữ liệu |

Mỗi chỉ số cần định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Số trường hợp tăng có thể do tuân thủ suy giảm hoặc do khả năng phát hiện được cải thiện; cần phân tích nguyên nhân trước khi kết luận. Tỷ lệ đóng hồ sơ cao không đồng nghĩa chất lượng tốt nếu tiêu chí đóng yếu hoặc không có xác minh độc lập.

## 19. Ví dụ thực hành: không tuân thủ quy trình rà soát quyền truy cập

Một tổ chức có chính sách yêu cầu chủ sở hữu dữ liệu rà soát quyền truy cập vào hệ thống CRM mỗi quý. Trong một đợt kiểm tra, GRC phát hiện một BU không thực hiện rà soát trong hai quý liên tiếp. Danh sách tài khoản cho thấy một số nhân viên đã chuyển bộ phận nhưng vẫn giữ quyền truy cập cũ.

### Xác minh nghĩa vụ

Nhóm xác nhận chính sách đang có hiệu lực, áp dụng cho CRM và BU liên quan. Hồ sơ không có bằng chứng hoàn thành rà soát trong hai kỳ. Đây là non-compliance với yêu cầu nội bộ đã được phê duyệt; đồng thời có dấu hiệu control deficiency ở quy trình thay đổi vai trò và thu hồi quyền.

### Kiểm soát tức thời

Chủ sở hữu hệ thống phối hợp với quản lý BU rà soát các quyền nhạy cảm, thu hồi quyền không còn nhu cầu và kiểm tra nhật ký truy cập trong khoảng thời gian liên quan. Bằng chứng và danh sách tài khoản được bảo toàn.

### Đánh giá tác động

Nhóm xác định dữ liệu CRM có thông tin khách hàng, phạm vi tài khoản, thời gian quyền không phù hợp tồn tại và có truy cập bất thường hay không. Nếu có dấu hiệu truy cập hoặc tiết lộ dữ liệu, cần kích hoạt quy trình sự cố và đánh giá nghĩa vụ liên quan riêng. Việc bỏ lỡ rà soát tự thân chưa chứng minh đã xảy ra data breach.

### Nguyên nhân và khắc phục

Điều tra cho thấy quy trình chuyển bộ phận không gửi sự kiện đến IAM; chủ sở hữu dữ liệu không nhận nhắc việc và không có cơ chế chuyển cấp khi quá hạn. Hành động gồm tích hợp dữ liệu nhân sự với IAM, tự động nhắc và chuyển cấp, chỉ định người thay thế khi chủ sở hữu vắng mặt, đồng thời rà soát các hệ thống tương tự.

### Xác minh và đóng

GRC kiểm tra cấu hình tích hợp, hồ sơ thu hồi và kết quả hai kỳ rà soát tiếp theo. Hồ sơ chỉ được đóng khi nghĩa vụ được đáp ứng, nguyên nhân được xử lý và bằng chứng đạt tiêu chí. Nếu còn quyền truy cập không phù hợp hoặc chưa xác minh được phạm vi, hồ sơ tiếp tục mở hoặc chuyển cấp.

## 20. Ví dụ thực hành: nhà cung cấp không đáp ứng điều khoản thông báo sự cố

Một nhà cung cấp SaaS có quyền xử lý dữ liệu khách hàng. Hợp đồng quy định nhà cung cấp phải thông báo cho tổ chức trong thời hạn đã thỏa thuận khi phát hiện sự cố thuộc phạm vi. Trong một lần rà soát, tổ chức biết nhà cung cấp đã phát hiện truy cập trái phép nhưng thông báo chậm hơn thời hạn hợp đồng.

Tổ chức cần xác minh điều khoản, định nghĩa sự cố, thời điểm nhà cung cấp phát hiện, thời điểm phải thông báo và bằng chứng trao đổi. Đồng thời cần đánh giá liệu sự cố có ảnh hưởng đến dữ liệu hoặc dịch vụ của tổ chức hay không, và tổ chức có nghĩa vụ thông báo riêng với khách hàng hoặc cơ quan có thẩm quyền không. Việc nhà cung cấp thông báo muộn không tự động xác định thời hạn nghĩa vụ của tổ chức; cần phân tích vai trò và quy định áp dụng.

Hành động có thể gồm yêu cầu báo cáo nguyên nhân, phạm vi và bằng chứng; đánh giá rủi ro nhà cung cấp; tăng giám sát; kiểm tra quyền truy cập; áp dụng quyền hợp đồng; yêu cầu kế hoạch khắc phục; và xem xét phương án thay thế nếu rủi ro không thể chấp nhận. Cần phân biệt non-compliance hợp đồng của nhà cung cấp với nghĩa vụ pháp lý độc lập của tổ chức.

## 21. Những sai lầm thường gặp

- **Không xác định nghĩa vụ cụ thể:** dùng nhãn “vi phạm tuân thủ” nhưng không chỉ ra nguồn, điều khoản, phạm vi và hiệu lực.
- **Coi mọi khuyến nghị là nghĩa vụ pháp lý:** nhầm lẫn giữa luật, hợp đồng, tiêu chuẩn tự nguyện và thông lệ tốt.
- **Chờ điều tra hoàn tất mới kiểm soát tình trạng:** khiến sai lệch tiếp diễn và tác động tăng thêm.
- **Không xem xét nghĩa vụ thông báo sớm:** có thể bỏ lỡ thời hạn hoặc làm giảm khả năng phản ứng.
- **Đánh đồng non-compliance với security incident:** hai khái niệm có thể liên quan nhưng không thay thế nhau.
- **Gọi vi phạm đã xảy ra là ngoại lệ:** làm sai lệch hồ sơ và che khuất nghĩa vụ cần xử lý.
- **Chỉ sửa trường hợp cụ thể:** bỏ qua nguyên nhân gốc và nguy cơ lặp lại ở nơi khác.
- **Không bảo toàn bằng chứng:** làm giảm khả năng xác minh, kiểm toán hoặc giải quyết tranh chấp.
- **Đóng hồ sơ khi hành động mới được đánh dấu hoàn thành:** thiếu xác minh hiệu lực và nghĩa vụ.
- **Để đơn vị tự đánh giá mức độ mà không có tiêu chí chung:** tạo ra kết quả thiếu nhất quán và có thể đánh giá thấp tác động.
- **Bỏ qua nhà cung cấp và phụ thuộc:** tổ chức có thể vẫn chịu nghĩa vụ dù hoạt động do bên thứ ba thực hiện.
- **Không liên kết với risk register:** phát hiện không được phản ánh vào residual risk và quyết định quản trị.

## 22. Cách áp dụng trong thực tế

Khi tiếp nhận một trường hợp nghi ngờ non-compliance, người phụ trách có thể sử dụng trình tự sau:

1. **Ghi nhận:** lưu thời điểm, nguồn phát hiện, mô tả và đối tượng liên quan.
2. **Xác định nghĩa vụ:** tìm đúng văn bản, điều khoản, chính sách hoặc tiêu chí đang có hiệu lực.
3. **Kiểm soát tình trạng:** ngăn sai lệch tiếp diễn và bảo toàn bằng chứng.
4. **Xác minh:** xác định tình trạng, phạm vi, thời gian, chủ thể và mức độ chắc chắn.
5. **Đánh giá tác động:** xem xét pháp lý, hợp đồng, dữ liệu, khách hàng, hoạt động và uy tín.
6. **Chuyển cấp và thông báo:** tham vấn pháp lý/tuân thủ, xác định bên nhận và thời hạn theo nghĩa vụ áp dụng.
7. **Tìm nguyên nhân gốc:** phân tích quản trị, quy trình, công nghệ, con người và nhà cung cấp.
8. **Lập kế hoạch:** xác định sửa chữa, khắc phục, phòng ngừa, owner, deadline và bằng chứng.
9. **Xác minh:** kiểm tra việc đáp ứng nghĩa vụ và hiệu lực kiểm soát sau thay đổi.
10. **Đóng và học hỏi:** phê duyệt đóng, cập nhật hồ sơ, residual risk và cải tiến quy trình.

Xử lý non-compliance hiệu quả đòi hỏi tổ chức xác định đúng nghĩa vụ, kiểm soát tình trạng kịp thời, đánh giá tác động và thực hiện hành động có thể kiểm chứng. Khi trách nhiệm, bằng chứng, thời hạn và thẩm quyền được xác định rõ, tổ chức có thể khôi phục tuân thủ, hạn chế hậu quả, ngăn tái diễn và giải trình nhất quán với lãnh đạo, khách hàng, đối tác, cơ quan quản lý và kiểm toán.
