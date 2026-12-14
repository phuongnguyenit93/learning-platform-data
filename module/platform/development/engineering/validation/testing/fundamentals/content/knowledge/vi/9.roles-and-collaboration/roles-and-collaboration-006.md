# Phối hợp làm rõ yêu cầu trước khi viết mã và ca kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao làm rõ yêu cầu là trách nhiệm phối hợp của sản phẩm, phân tích nghiệp vụ, phát triển, kiểm thử và các vai trò liên quan.
2. Xác định ai cung cấp bối cảnh, ai quyết định quy tắc nghiệp vụ, ai đánh giá khả thi kỹ thuật và ai xác minh hành vi.
3. Tổ chức một buổi trao đổi ngắn theo cách tiếp cận **Three Amigos** hoặc **Example Mapping** để tìm ví dụ, ngoại lệ và câu hỏi còn mở.
4. Chuyển câu chuyện người dùng thành yêu cầu, quy tắc, tiêu chí chấp nhận và ca kiểm thử có thể kiểm chứng.
5. Ghi nhận quyết định, người chịu trách nhiệm và điểm chưa thống nhất để tránh hiểu khác nhau giữa các thành viên.
6. Duy trì phản hồi trong suốt quá trình phát triển, kiểm thử và thay đổi yêu cầu.

## 1. Vì sao phải làm rõ yêu cầu cùng nhau?

Một yêu cầu phần mềm thường đi qua nhiều người trước khi trở thành hành vi mà người dùng nhìn thấy. Người đề xuất tính năng mô tả mục tiêu; người phân tích diễn giải quy trình; lập trình viên chuyển quy tắc thành mã; người kiểm thử tạo tình huống để xác minh; vận hành quan tâm đến khả năng triển khai và theo dõi. Mỗi vai trò nhìn sản phẩm từ một góc độ khác nhau.

Nếu các vai trò làm việc nối tiếp mà ít trao đổi, một câu ngắn có thể được hiểu theo nhiều cách. Ví dụ:

> “Khách có thể giữ chỗ sự kiện trong 10 phút để hoàn tất thanh toán.”

Những câu hỏi quan trọng chưa được trả lời:

- Mười phút được tính từ lúc mở trang, chọn chỗ hay lúc máy chủ tạo lượt giữ chỗ?
- Nếu khách thanh toán đúng lúc thời hạn hết, giao dịch nào được ưu tiên?
- Khi thanh toán thành công nhưng phản hồi bị mất, hệ thống có tạo vé thứ hai khi khách thử lại không?
- Một chỗ được giữ có làm giảm số chỗ khả dụng cho khách khác không?
- Nếu khách rời trang hoặc đóng trình duyệt, chỗ được giải phóng lúc nào?
- Ai có quyền quyết định chính sách hoàn tiền hoặc gia hạn giữ chỗ?

Lập trình viên có thể chọn một cách triển khai hợp lý nhưng khác với kỳ vọng của bộ phận sản phẩm. Người kiểm thử có thể viết một ca kiểm thử hoàn toàn đúng theo cách hiểu riêng, nhưng cả hai vẫn không tạo ra điều người dùng cần. Chi phí sửa sai thường tăng khi hiểu nhầm chỉ được phát hiện sau khi mã, giao diện, dữ liệu và tài liệu đã phụ thuộc vào nó.

Làm rõ yêu cầu trước khi viết mã và test case giúp nhóm:

- Phát hiện từ ngữ mơ hồ, quy tắc thiếu điều kiện và các ngoại lệ chưa được quyết định.
- Thống nhất một hành vi quan sát được để phát triển và kiểm thử cùng hướng tới.
- Phát hiện sớm rủi ro về dữ liệu, tích hợp, bảo mật, khả năng sử dụng và vận hành.
- Giảm việc làm lại, tranh luận dựa trên giả định và lỗi do các thành viên hiểu khác nhau.
- Tạo dấu vết quyết định để cập nhật đúng khi yêu cầu thay đổi.

Làm rõ yêu cầu không phải một buổi họp chỉ dành cho QA. Người kiểm thử mang câu hỏi về khả năng kiểm chứng; lập trình viên mang câu hỏi về trạng thái và giới hạn kỹ thuật; người phụ trách sản phẩm quyết định giá trị và quy tắc nghiệp vụ; các vai trò khác bổ sung bối cảnh cần thiết.

## 2. Ai cần tham gia và chịu trách nhiệm điều gì?

Không phải dự án nào cũng có đủ các chức danh riêng. Một người có thể đảm nhiệm nhiều vai trò; điều quan trọng là **trách nhiệm và quyền quyết định phải rõ**.

| Vai trò | Đóng góp khi làm rõ yêu cầu | Câu hỏi thường mang đến |
| --- | --- | --- |
| **Product Owner / người phụ trách sản phẩm** | Xác định mục tiêu, thứ tự ưu tiên, giá trị người dùng và quyết định quy tắc sản phẩm. | Vấn đề nào cần giải quyết? Hành vi nào được chấp nhận? Ngoại lệ nào là chính sách? |
| **Business Analyst (BA) / phân tích nghiệp vụ** | Khai thác quy trình hiện tại, thuật ngữ, tác nhân, quy tắc và sự phụ thuộc giữa các bước. | Quy trình bắt đầu và kết thúc ở đâu? Dữ liệu nào cần có? Trường hợp ngoại lệ là gì? |
| **Developer / kỹ sư phát triển** | Đánh giá khả thi, kiến trúc, trạng thái, API, dữ liệu, giao dịch và tác động kỹ thuật. | Có thể xảy ra tranh chấp đồng thời không? Hệ thống phụ thuộc nào ảnh hưởng? |
| **Tester / QA / kỹ sư kiểm thử** | Đặt câu hỏi phản biện, tìm nhánh biên, định nghĩa oracle, khả năng quan sát và rủi ro kiểm thử. | Làm sao biết đúng? Nếu thất bại thì trạng thái phải ra sao? Có thể tái hiện và đo được không? |
| **UX/UI Designer** | Làm rõ luồng thao tác, nội dung, trạng thái giao diện, khả năng truy cập và kỳ vọng của người dùng. | Người dùng nhìn thấy gì? Họ có hiểu thời hạn, lỗi và bước tiếp theo không? |
| **Operations / SRE / hỗ trợ vận hành** | Xác định khả năng triển khai, giám sát, xử lý sự cố, nhật ký và hỗ trợ khách hàng. | Làm sao phát hiện lỗi? Có thể khôi phục dữ liệu? Khi phụ thuộc ngừng hoạt động thì sao? |
| **Security / Privacy / chuyên gia miền** | Bổ sung yêu cầu về quyền truy cập, dữ liệu, quy định và ràng buộc chuyên ngành khi cần. | Ai được phép làm gì? Dữ liệu nào nhạy cảm? Có nghĩa vụ hoặc giới hạn nào phải tuân thủ? |

### 2.1. Phân biệt người đóng góp, người quyết định và người xác minh

Một cuộc trao đổi có thể có nhiều ý kiến nhưng vẫn cần xác định ai có quyền quyết định. Ví dụ:

- QA có thể chỉ ra rằng “10 phút” có ít nhất ba cách tính; QA không tự quyết định chính sách gia hạn.
- Developer có thể cảnh báo rằng giữ chỗ và thanh toán cần cơ chế chống tạo vé trùng; developer đề xuất phương án kỹ thuật nhưng không tự thay đổi chính sách kinh doanh.
- UX có thể cho thấy người dùng không nhận biết thời gian còn lại; người phụ trách sản phẩm quyết định hành vi và nội dung mong muốn sau khi cân nhắc mục tiêu.
- Operations có thể nêu yêu cầu log và cảnh báo; nhóm thống nhất cách quan sát để hỗ trợ và vận hành.

Khi có bất đồng, hãy ghi rõ **vấn đề**, **các lựa chọn**, **tác động**, **người quyết định** và **thời hạn cần quyết định**. Không biến một đề xuất kỹ thuật hoặc một ý kiến kiểm thử thành quy tắc sản phẩm nếu chưa có người có thẩm quyền xác nhận.

## 3. Tình huống xuyên suốt: giữ chỗ và mua vé sự kiện

Ta dùng một nền tảng bán vé sự kiện giả định để thực hành. Các quy tắc dưới đây là ví dụ đã được nhóm sản phẩm thống nhất trong bài học, không phải chính sách chung của mọi nền tảng bán vé.

### 3.1. Mục tiêu và câu chuyện người dùng

**Mục tiêu sản phẩm:** giúp người tham dự chọn vé, có đủ thời gian hoàn tất thanh toán và nhận xác nhận rõ ràng, đồng thời không bán vượt số vé được phát hành.

**User story:**

> Với vai trò người tham dự, tôi muốn giữ một vé trong thời gian ngắn khi thanh toán, để có cơ hội hoàn tất giao dịch mà không phải chọn lại nếu đang nhập thông tin thanh toán.

Story cho biết ai, muốn làm gì và vì sao. Nó chưa đủ để triển khai hoặc kiểm thử. Nhóm cần làm rõ chính sách hết hạn, tồn kho, thanh toán, gửi lại yêu cầu và thông báo.

### 3.2. Bộ quy tắc đã được thống nhất cho ví dụ

| Mã | Quy tắc |
| --- | --- |
| BR-01 | Mỗi lượt giữ chỗ chỉ áp dụng cho một loại vé và số lượng từ 1 đến 4. |
| BR-02 | Thời hạn giữ chỗ là **10 phút kể từ thời điểm máy chủ tạo giữ chỗ thành công**. |
| BR-03 | Vé đang được giữ hợp lệ hoặc đã bán không được cấp cho một giao dịch khác; tổng số vé đã bán và đang giữ hợp lệ không vượt số vé phát hành. |
| BR-04 | Chỉ chấp nhận thanh toán khi máy chủ đã nhận và xác minh thông báo thành công từ nhà cung cấp **trước thời điểm hết hạn**. Thời điểm bằng hoặc sau hạn bị từ chối. Nếu khách đã bị trừ tiền nhưng thông báo đến muộn, giao dịch phải được đối soát và xử lý theo quy trình hoàn tiền đã thống nhất. |
| BR-05 | Gửi lại cùng một yêu cầu tạo giữ chỗ với cùng **request_id** không tạo thêm lượt giữ chỗ. |
| BR-06 | Khi giữ chỗ hết hạn mà chưa thanh toán thành công, vé được giải phóng để người khác mua. |
| BR-07 | Khi mua thành công, hệ thống tạo đúng một đơn/vé theo số lượng đã xác nhận và trả mã xác nhận cho người tham dự. |

BR-04 dùng thời điểm máy chủ nhận và xác minh thông báo làm mốc quyết định. Đúng thời điểm hết hạn đã là quá muộn. Nếu nhà cung cấp đã thu tiền nhưng thông báo đến sau hạn, đó là một tình huống đối soát/hoàn tiền cần quy trình riêng. Nếu đây là hệ thống thật, nhóm phải xác nhận hợp đồng tích hợp, múi giờ và nguồn thời gian có thẩm quyền trước khi dùng quy tắc này làm oracle.

### 3.3. Những giả định cần được đưa ra ánh sáng

Từ story ban đầu, các thành viên có thể đang mang những giả định khác nhau:

| Câu hỏi | Giả định dễ xuất hiện | Điều cần thống nhất |
| --- | --- | --- |
| Bắt đầu tính 10 phút khi nào? | Từ lúc khách bấm nút. | Máy chủ bắt đầu tính khi ghi nhận giữ chỗ thành công theo BR-02. |
| Có thể giữ nhiều vé không? | Có thể giữ số lượng tùy ý. | Mỗi lượt giữ từ 1 đến 4 vé theo BR-01. |
| Người khác có thấy vé đang giữ không? | Vé vẫn có thể mua vì chưa thanh toán. | Vé đang giữ hợp lệ tạm thời không cấp cho giao dịch khác theo BR-03. |
| Nhà cung cấp đã thu tiền nhưng webhook đến sau hạn thì sao? | Khách vẫn được cấp vé vì đã bị trừ tiền. | BR-04 từ chối giữ chỗ đã hết hạn; nhóm cần xác định quy trình đối soát/hoàn tiền và thông báo cho khách. |
| Khách nhấn nút hai lần thì sao? | Tạo hai lượt giữ chỗ. | Cùng **request_id** chỉ tạo một lượt theo BR-05. |
| Hết thời hạn mà chưa trả tiền thì sao? | Chỗ có thể vẫn bị giữ đến khi nhân viên xử lý. | Giải phóng theo BR-06. |

Việc viết ra giả định giúp mọi người cùng nhìn vào một vấn đề. Một giả định chưa được xác nhận phải được đánh dấu là câu hỏi mở, không được âm thầm biến thành yêu cầu.

## 4. Cách tổ chức một buổi làm rõ yêu cầu

Buổi làm rõ (refinement hoặc discovery) không cần kéo dài nếu người tham gia đã chuẩn bị câu hỏi và có người quyết định. Mục tiêu là biến một ý tưởng đủ mơ hồ thành phạm vi có thể thảo luận, ước lượng và kiểm chứng.

### 4.1. Chuẩn bị trước buổi trao đổi

Người đề xuất hoặc BA chuẩn bị:

- Story hoặc mô tả vấn đề hiện tại.
- Mục tiêu người dùng và lý do tính năng cần thiết.
- Quy trình hiện tại, nếu có, và điểm gây khó khăn.
- Thuật ngữ, đối tượng dữ liệu và vai trò liên quan.
- Tài liệu, mockup, API hoặc quy tắc đã biết.
- Những câu hỏi đang mở và quyết định cần người có thẩm quyền.

QA và developer nên đọc trước để ghi lại câu hỏi. QA có thể đánh dấu điều kiện biên, nhánh lỗi và nguồn oracle; developer xem các trạng thái, phụ thuộc và rủi ro tích hợp. UX chuẩn bị luồng hoặc nội dung nếu thay đổi ảnh hưởng tương tác.

### 4.2. Một lịch trình 30–45 phút có mục tiêu

| Thời lượng tham khảo | Hoạt động | Đầu ra mong đợi |
| --- | --- | --- |
| 5 phút | Nhắc lại vấn đề, người dùng và mục tiêu | Cùng hiểu tại sao cần làm tính năng. |
| 5–10 phút | Đi qua luồng chính và thuật ngữ | Thống nhất phạm vi và tác nhân. |
| 10–15 phút | Tìm quy tắc, ví dụ, ngoại lệ và giá trị biên | Danh sách điều kiện và câu hỏi. |
| 5–10 phút | Thảo luận khả thi, dữ liệu, phụ thuộc, khả năng kiểm thử | Rủi ro và điểm quan sát. |
| 5 phút | Chốt quyết định, người phụ trách và việc tiếp theo | Tiêu chí chấp nhận, câu hỏi mở, chủ sở hữu và hạn xử lý. |

Đây là gợi ý, không phải khuôn thời gian bắt buộc. Một yêu cầu có nhiều phụ thuộc hoặc ràng buộc bảo mật có thể cần phiên riêng với chuyên gia phù hợp.

### 4.3. Các câu hỏi giúp nhóm làm rõ

**Về mục tiêu và phạm vi**

- Ai là người dùng và họ muốn hoàn thành việc gì?
- Điều gì nằm trong phạm vi lần này, điều gì chưa làm?
- Làm sao biết tính năng tạo ra giá trị mong muốn?

**Về quy tắc và dữ liệu**

- Điều kiện nào cho phép hoặc từ chối hành động?
- Giá trị tối thiểu, tối đa, đúng ngưỡng và rỗng được xử lý ra sao?
- Trạng thái nào được xem là hợp lệ? Ai có quyền thay đổi?
- Khi hai hành động xảy ra đồng thời, quy tắc nào chi phối?

**Về lỗi và ngoại lệ**

- Nếu dịch vụ phụ thuộc timeout, trả lỗi hoặc phản hồi chậm thì sao?
- Nếu người dùng gửi lại yêu cầu, hệ thống có tạo tác động lặp không?
- Nếu giao dịch thành công nhưng thông báo thất bại, trạng thái nào là nguồn có thẩm quyền?

**Về kiểm thử và quan sát**

- Bằng chứng nào đủ để xác nhận hành vi đúng?
- Có thể quan sát qua UI, API, log, sự kiện hay dữ liệu lưu?
- Dữ liệu thử và môi trường nào cần chuẩn bị?
- Điều kiện nào cần kiểm thử thủ công, tự động hoặc cùng người dùng?

Không cần hỏi tất cả câu hỏi cho mọi story. Chọn câu hỏi theo mức rủi ro và điểm chưa rõ của yêu cầu.

## 5. Three Amigos: ba góc nhìn cùng xây dựng ví dụ

**Three Amigos** là cách trao đổi có sự tham gia của ba góc nhìn thường gặp: sản phẩm/nghiệp vụ, phát triển và kiểm thử. Tên gọi không có nghĩa dự án chỉ được có đúng ba người; BA, UX, Operations hoặc chuyên gia miền có thể tham gia khi cần.

- **Góc nhìn sản phẩm/nghiệp vụ:** mục tiêu, chính sách và kết quả người dùng cần.
- **Góc nhìn phát triển:** cách hệ thống biểu diễn trạng thái, dữ liệu, giao dịch và phụ thuộc.
- **Góc nhìn kiểm thử:** tình huống, nhánh biên, oracle, bằng chứng và cách phát hiện sai lệch.

### 5.1. Ví dụ cuộc trao đổi

**Story:** “Người tham dự giữ vé trong 10 phút để thanh toán.”

| Vai trò | Câu hỏi/ý kiến | Giá trị đem lại |
| --- | --- | --- |
| Product Owner | “Mười phút bắt đầu khi nào? Tôi muốn khách có đủ 10 phút sau khi hệ thống xác nhận giữ chỗ.” | Làm rõ thời điểm bắt đầu và mục tiêu trải nghiệm. |
| Developer | “Nếu hai người cùng giữ vé cuối, chúng ta phải tránh cấp cùng một vé. Cần xác định lúc nào giữ chỗ được coi là đã ghi nhận.” | Làm rõ tính nguyên tử và trạng thái giao dịch. |
| Tester | “Nếu nhà cung cấp đã thu tiền nhưng webhook chỉ tới sau khi giữ chỗ hết hạn thì hệ thống xử lý và thông báo thế nào?” | Phát hiện tình huống lỗi tích hợp, đối soát và trải nghiệm khách hàng. |
| UX Designer | “Khách có cần nhìn thấy đồng hồ đếm ngược và cảnh báo trước khi hết hạn không?” | Làm rõ thông tin người dùng cần để hành động. |
| Operations | “Nếu tác vụ giải phóng vé bị chậm, chúng ta phát hiện và xử lý ra sao?” | Bổ sung yêu cầu giám sát và phục hồi. |

Kết quả không phải là một người trả lời mọi câu hỏi ngay lập tức. Nhóm phân loại:

- Quyết định đã có: BR-02, BR-03, BR-05, BR-06.
- Cần chủ sản phẩm và người phụ trách thanh toán xác nhận: thời điểm chính xác để chấp nhận giao dịch ở ranh giới hết hạn.
- Cần UX đề xuất: nội dung và cách hiển thị thời gian còn lại.
- Cần developer/Operations thiết kế và đánh giá: cách theo dõi tác vụ giải phóng vé, xử lý webhook và phát hiện giao dịch không nhất quán.

### 5.2. Lợi ích và giới hạn

Three Amigos giúp mỗi bên phát hiện điểm mù của bên kia. Tester thường nhìn thấy trường hợp thất bại mà mô tả tính năng chưa đề cập; developer có thể phát hiện điều kiện không thể bảo đảm với thiết kế hiện tại; người phụ trách sản phẩm có thể loại bỏ các tình huống không phù hợp chính sách.

Tuy nhiên, một buổi trao đổi tốt không tự động thay thế quyết định chính thức. Nếu quy tắc ảnh hưởng giá, thanh toán, quyền riêng tư hoặc nghĩa vụ pháp lý, cần người có thẩm quyền và nguồn xác nhận phù hợp. Ghi lại câu hỏi chưa giải quyết và người chịu trách nhiệm.

## 6. Example Mapping: dùng ví dụ để tìm quy tắc và câu hỏi mở

**Example Mapping** là kỹ thuật dùng các thẻ hoặc ghi chú để chia một story thành:

- **Story:** việc người dùng muốn làm.
- **Rules:** các quy tắc chi phối.
- **Examples:** ví dụ cụ thể minh họa quy tắc.
- **Questions:** câu hỏi chưa được trả lời.

### 6.1. Áp dụng vào giữ chỗ vé

**Story:** Người tham dự giữ vé trong thời gian ngắn để hoàn tất thanh toán.

| Nhóm | Nội dung |
| --- | --- |
| **Rule BR-01** | Một lượt giữ từ 1 đến 4 vé. |
| Example | Giữ 1 vé hoặc 4 vé được chấp nhận nếu còn đủ vé. |
| Example | Giữ 0 vé hoặc 5 vé bị từ chối; không tạo lượt giữ. |
| **Rule BR-02** | Giữ chỗ có hiệu lực 10 phút từ lúc máy chủ tạo thành công. |
| Example | Nếu tạo lúc 10:00:00, thời hạn kết thúc lúc 10:10:00 theo đồng hồ máy chủ. |
| **Rule BR-03** | Vé đang giữ hợp lệ hoặc đã bán không được cấp cho giao dịch khác. |
| Example | Chỉ còn 1 vé; hai khách đồng thời yêu cầu giữ; tối đa một yêu cầu được giữ thành công. |
| **Rule BR-05** | Gửi lại cùng request ID không tạo lượt giữ mới. |
| Example | Lần đầu đã được ghi nhận nhưng phản hồi bị mất; gửi lại cùng ID trả về kết quả cũ. |
| **Question** | Nếu nhà cung cấp đã thu tiền nhưng webhook đến sau 10:10:00, ai xử lý đối soát và hoàn tiền? |
| **Question** | Nếu thông báo thanh toán đến lặp lại hoặc chữ ký không hợp lệ, hệ thống ghi nhận và cảnh báo thế nào? |

### 6.2. Khi nào nên dừng để làm rõ?

Nếu một story tạo ra quá nhiều thẻ câu hỏi, nhóm có thể:

- Tách story theo luồng hoặc quy tắc có thể hoàn thành độc lập.
- Mời đúng người có thẩm quyền hoặc chuyên gia phụ thuộc vào cuộc trao đổi.
- Làm rõ thuật ngữ và dữ liệu trước khi bàn sâu về cách triển khai.
- Ghi một quyết định tạm thời nếu tổ chức cho phép, kèm chủ sở hữu, thời hạn và điều kiện xem xét lại.

Không nên viết một tiêu chí chấp nhận giả vờ chính xác khi câu hỏi quan trọng vẫn chưa được quyết định. Câu hỏi mở có chủ sở hữu rõ là một đầu ra hợp lệ của buổi refinement.

## 7. Chuyển kết quả trao đổi thành tiêu chí chấp nhận

Tiêu chí chấp nhận (acceptance criteria) mô tả điều kiện mà tính năng phải đáp ứng để được chấp nhận. Tiêu chí nên cụ thể, có thể quan sát, gắn với quy tắc và tránh phụ thuộc vào một cách triển khai không cần thiết.

### 7.1. Tiêu chí cho trường hợp giữ chỗ thành công

~~~gherkin
Feature: Giữ vé sự kiện để thanh toán

Scenario: Giữ một vé khi còn vé khả dụng
  Given sự kiện đang mở bán
  And còn ít nhất một vé chưa bán hoặc được giữ hợp lệ
  And người tham dự đã xác thực
  When người tham dự yêu cầu giữ 1 vé
  Then hệ thống tạo đúng một lượt giữ chỗ
  And lượt giữ có thời hạn 10 phút tính từ lúc máy chủ ghi nhận thành công
  And vé đó không thể được cấp cho giao dịch khác trong thời hạn giữ hợp lệ
~~~

### 7.2. Tiêu chí cho số lượng không hợp lệ

~~~gherkin
Scenario Outline: Từ chối số lượng vé ngoài giới hạn
  Given người tham dự đã xác thực
  When người tham dự yêu cầu giữ <quantity> vé
  Then hệ thống từ chối yêu cầu
  And không tạo lượt giữ chỗ mới

Examples:
  | quantity |
  | 0        |
  | 5        |
  | -1       |
~~~

### 7.3. Tiêu chí cho gửi lại yêu cầu

~~~gherkin
Scenario: Gửi lại cùng yêu cầu sau khi mất phản hồi
  Given yêu cầu giữ vé với request_id REQ-100 đã được máy chủ ghi nhận
  And phản hồi đầu tiên không đến được trình duyệt
  When trình duyệt gửi lại yêu cầu với request_id REQ-100
  Then hệ thống trả lại kết quả của yêu cầu ban đầu
  And không tạo thêm lượt giữ chỗ
~~~

Gherkin là một cách biểu diễn ví dụ có cấu trúc, không bắt buộc phải dùng công cụ BDD. Nếu nhóm viết tiêu chí bằng bảng hoặc văn bản, vẫn cần giữ rõ bối cảnh, hành động và kết quả.

## 8. Từ tiêu chí đến test case: ai đóng góp phần nào?

Tiêu chí chấp nhận là điểm chung, nhưng mỗi vai trò có thể đóng góp vào một phần khác nhau:

| Thành phần test case | Đóng góp chính | Người cần xác nhận |
| --- | --- | --- |
| Mục tiêu và liên kết story | Sản phẩm/BA | Product Owner hoặc người sở hữu yêu cầu |
| Quy tắc và expected result | Sản phẩm/BA, tester | Người có quyền quyết định chính sách |
| Tiền điều kiện và dữ liệu | Tester, developer, BA | Người quản lý dữ liệu/môi trường khi cần |
| Bước thao tác và điểm quan sát | Tester, UX, developer | Nhóm thống nhất cách chứng minh |
| API, log, trạng thái lưu | Developer, tester, Operations | Chủ sở hữu hệ thống và quyền truy cập |
| Rủi ro và mức ưu tiên | Sản phẩm, tester, kỹ thuật, vận hành | Người chịu trách nhiệm quyết định rủi ro |

Ví dụ với BR-03, tester có thể đề xuất ca hai khách cùng giữ vé cuối. Developer chỉ ra cần kiểm tra trạng thái tồn kho tại thời điểm giao dịch được ghi nhận. Product Owner xác nhận chỉ một khách được nhận vé. Operations bổ sung cách phát hiện tồn kho âm hoặc lượt giữ bị treo. Kết quả là một test case có cả kỳ vọng nghiệp vụ và điểm quan sát kỹ thuật.

## 9. Definition of Ready và Definition of Done

Một số nhóm dùng **Definition of Ready (DoR)** để mô tả điều kiện tối thiểu trước khi đưa story vào phát triển, và **Definition of Done (DoD)** để mô tả điều kiện hoàn tất công việc. Đây là thỏa thuận của nhóm, không phải công thức cố định áp dụng cho mọi tổ chức.

### 9.1. Ví dụ Definition of Ready

Một story có thể được coi là sẵn sàng khi:

- Mục tiêu và người dùng mục tiêu rõ ràng.
- Phạm vi và điều không thuộc phạm vi được nêu.
- Thuật ngữ và quy tắc quan trọng có định nghĩa.
- Tiêu chí chấp nhận có thể kiểm chứng, có ví dụ chính và nhánh lỗi đáng kể.
- Câu hỏi mở có người phụ trách và cách xử lý; không còn câu hỏi chặn triển khai.
- Phụ thuộc, dữ liệu và rủi ro kỹ thuật quan trọng đã được nhận diện.
- Có cách kiểm tra hoặc quan sát hành vi sau khi triển khai.

DoR không có nghĩa mọi chi tiết thiết kế đã được quyết định từ trước. Mục tiêu là đủ rõ để nhóm bắt đầu có trách nhiệm; các chi tiết có thể tiếp tục được khám phá trong quá trình phát triển.

### 9.2. Ví dụ Definition of Done

Một story có thể chỉ được coi là hoàn tất khi:

- Hành vi đáp ứng tiêu chí chấp nhận đã thống nhất.
- Kiểm thử phù hợp ở các tầng liên quan đã chạy và có kết quả.
- Defect ảnh hưởng được xử lý hoặc có quyết định chấp nhận rủi ro rõ ràng.
- Tài liệu, log, giám sát và hỗ trợ vận hành cần thiết đã được cập nhật.
- Thay đổi không phá vỡ các luồng liên quan theo phạm vi regression đã xác định.
- Kết quả và bằng chứng được liên kết với story/build tương ứng.

Không nên biến DoR/DoD thành danh sách thủ tục để đánh dấu hình thức. Nếu một điều kiện không phù hợp với loại công việc, nhóm cần nêu lý do và thống nhất cách đánh giá thay thế.

## 10. Xử lý bất đồng và câu hỏi chưa có lời giải

Trong làm rõ yêu cầu, bất đồng là bình thường. Vấn đề là nhóm xử lý bằng dữ kiện và quyết định có trách nhiệm hay bằng suy đoán.

### 10.1. Phân loại bất đồng

- **Bất đồng về mục tiêu:** nhóm chưa thống nhất người dùng cần giải quyết vấn đề gì.
- **Bất đồng về chính sách:** hai cách hiểu khác nhau về quy tắc, ví dụ thời hạn giữ vé.
- **Bất đồng về khả thi:** yêu cầu có thể xung đột với giới hạn hệ thống hoặc phụ thuộc.
- **Bất đồng về bằng chứng:** nhóm chưa thống nhất điều gì đủ để xác nhận hành vi.
- **Bất đồng về ưu tiên:** các rủi ro và giá trị cạnh tranh nhau trong thời gian hữu hạn.

### 10.2. Cách giải quyết

1. Viết câu hỏi thành một câu cụ thể, tránh tranh luận bằng từ chung như “nhanh”, “an toàn” hoặc “đúng”.
2. Đưa ra các phương án có ví dụ và hậu quả quan sát được.
3. Xác định ai có quyền quyết định: người sở hữu sản phẩm, chủ hệ thống, chuyên gia miền hoặc người chịu trách nhiệm rủi ro.
4. Ghi quyết định, lý do, người xác nhận, thời điểm và các yêu cầu/test case bị ảnh hưởng.
5. Nếu chưa thể quyết định, ghi câu hỏi mở, người phụ trách và thời hạn; đánh dấu story chưa sẵn sàng nếu câu hỏi chặn hành vi cốt lõi.

Ví dụ, với thanh toán ở ranh giới 10 phút, nhóm có thể đưa ra hai phương án chính sách:

- Chấp nhận nếu dấu thời gian giao dịch do nhà cung cấp xác nhận cho thấy thanh toán diễn ra trước hoặc đúng hạn, dù webhook đến sau.
- Chỉ chấp nhận nếu máy chủ nhận và xác minh thông báo thanh toán trước khi hết hạn; nếu khách đã bị thu tiền nhưng thông báo đến muộn, xử lý đối soát/hoàn tiền.

Hai phương án có thể tạo kết quả khác nhau. Trong bộ quy tắc minh họa của bài học, BR-04 chọn phương án thứ hai. Product Owner và người phụ trách thanh toán phải xác nhận chính sách và quy trình đối soát; developer và tester đánh giá khả thi, cách ghi nhận thời gian và ca kiểm thử. Không để mỗi nhóm tự chọn một phương án.

## 11. Duy trì phối hợp trong suốt vòng đời phát triển

Làm rõ yêu cầu không kết thúc sau khi story được đưa vào sprint. Thông tin mới có thể xuất hiện khi phát triển, tích hợp, kiểm thử hoặc quan sát người dùng.

### 11.1. Trước khi phát triển

- Cùng đọc story và xác nhận mục tiêu.
- Làm rõ thuật ngữ, quy tắc, ví dụ và ngoại lệ.
- Xác định tiêu chí chấp nhận và cách kiểm chứng.
- Ghi câu hỏi mở, rủi ro và người ra quyết định.

### 11.2. Trong khi phát triển

- Developer trao đổi ngay khi phát hiện yêu cầu mâu thuẫn hoặc không khả thi.
- Tester xem xét thay đổi và chuẩn bị dữ liệu, test case, môi trường hoặc script.
- UX kiểm tra luồng và nội dung với các trạng thái đang tải, thành công, thất bại, hết hạn.
- Product Owner/BA xác nhận khi một lựa chọn kỹ thuật làm thay đổi hành vi người dùng.

Không nên đợi tới cuối sprint mới báo rằng tiêu chí chấp nhận có hai cách hiểu. Một câu hỏi sớm thường dễ xử lý hơn một defect phát hiện sau tích hợp.

### 11.3. Khi kiểm thử và trước phát hành

- Tester chia sẻ bằng chứng, không chỉ báo “đạt” hoặc “không đạt”.
- Developer cùng phân tích defect và tái hiện khi cần.
- Product Owner đánh giá tác động tới mục tiêu và chính sách.
- Operations xem log, giám sát, quy trình khôi phục và hỗ trợ.
- Nhóm xác định rủi ro còn lại, phạm vi chưa kiểm tra và người có thẩm quyền chấp nhận.

### 11.4. Sau phát hành

- Theo dõi phản hồi người dùng và tín hiệu vận hành.
- So sánh hành vi thực tế với giả định và tiêu chí đã thống nhất.
- Bổ sung ví dụ hoặc test hồi quy khi phát hiện tình huống mới.
- Cập nhật tài liệu và quy tắc khi chính sách thay đổi.

Phản hồi sau phát hành có thể cho thấy yêu cầu ban đầu chưa nắm hết nhu cầu. Nhóm nên xem đây là đầu vào để cải tiến, không chỉ là lỗi của một vai trò riêng lẻ.

## 12. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| “BA viết xong rồi QA mới đọc” | Câu hỏi về khả năng kiểm thử xuất hiện quá muộn. | Tester tham gia từ lúc refinement và cùng tạo ví dụ. |
| “Developer tự hiểu rồi triển khai” | Chính sách bị thay bằng giả định kỹ thuật. | Xác nhận quy tắc và người quyết định trước khi đổi hành vi. |
| “QA sở hữu toàn bộ chất lượng” | Các vai trò khác ít chịu trách nhiệm về yêu cầu và sản phẩm. | Chia sẻ trách nhiệm: sản phẩm định nghĩa giá trị, kỹ thuật xây đúng, kiểm thử cung cấp bằng chứng, vận hành bảo đảm khả năng theo dõi. |
| Chỉ viết happy path | Bỏ sót hết hạn, retry, lỗi phụ thuộc và tranh chấp. | Dùng ví dụ đối lập, giá trị biên và câu hỏi rủi ro. |
| Tiêu chí “hệ thống chạy tốt” | Không thể xác định PASS/FAIL. | Thêm điều kiện đo và ngưỡng được phê duyệt. |
| Câu hỏi mở không có chủ sở hữu | Story bị trì hoãn hoặc mỗi người tự chọn cách hiểu. | Ghi owner, thời hạn và quyết định cần có. |
| Thay đổi yêu cầu qua tin nhắn rời rạc | Mất dấu phiên bản, test và tài liệu không đồng bộ. | Cập nhật nguồn yêu cầu và liên kết các artefact bị ảnh hưởng. |
| Họp đông người nhưng không chốt quyết định | Nhiều trao đổi nhưng không giảm mơ hồ. | Có mục tiêu, người quyết định, biên bản và việc tiếp theo. |

## 13. Bài tập thực hành

### Bài tập 1 — Tìm giả định ẩn

Story: “Người tham dự có thể giữ vé trong 10 phút.” Hãy viết ít nhất năm câu hỏi cần đặt trước khi developer triển khai.

**Gợi ý tự đối chiếu:** Thời điểm bắt đầu tính; số lượng tối đa; xử lý hết hạn; vé có bị khóa với khách khác; thanh toán ở ranh giới thời gian; gửi lại request; khi khách đóng trình duyệt; thời điểm giải phóng vé.

### Bài tập 2 — Three Amigos

Với câu hỏi “Nếu thanh toán thành công nhưng trình duyệt không nhận được phản hồi thì sao?”, hãy viết một đóng góp từ mỗi góc nhìn sản phẩm, phát triển và kiểm thử.

**Gợi ý tự đối chiếu:**

- Sản phẩm: khách đã trả tiền thì phải nhận được vé hoặc hướng dẫn khôi phục rõ ràng; không yêu cầu trả tiền lần hai.
- Phát triển: cần liên kết giao dịch thanh toán với đơn/giữ chỗ và xử lý callback/retry an toàn.
- Kiểm thử: mô phỏng thanh toán đã commit nhưng response bị mất, gửi lại cùng request ID và xác minh chỉ có một đơn/vé.

### Bài tập 3 — Example Mapping

Hãy tạo một story, hai quy tắc, mỗi quy tắc hai ví dụ và ít nhất hai câu hỏi mở cho chức năng hủy vé.

**Gợi ý tự đối chiếu:** Quy tắc có thể gồm điều kiện thời hạn hủy và cách hoàn tiền; ví dụ gồm hủy đúng hạn, quá hạn, hoàn toàn bộ hoặc một phần; câu hỏi mở gồm thời điểm xác định hủy và thời gian hoàn tiền. Cần người sở hữu chính sách xác nhận.

### Bài tập 4 — Viết tiêu chí chấp nhận

Từ BR-05, viết một tiêu chí Given–When–Then cho trường hợp gửi lại cùng **request_id** sau khi phản hồi đầu tiên bị mất.

**Gợi ý tự đối chiếu:** Given yêu cầu ban đầu đã được máy chủ ghi nhận và phản hồi không tới trình duyệt; When trình duyệt gửi lại cùng ID; Then hệ thống trả kết quả ban đầu và không tạo thêm lượt giữ chỗ.

### Bài tập 5 — Phân công quyết định

Developer đề xuất cho phép gia hạn thời gian giữ vé thêm 5 phút khi khách bấm thanh toán. QA lo ngại vé bị giữ lâu và giảm cơ hội mua của người khác. Ai cần tham gia và ai quyết định?

**Gợi ý tự đối chiếu:** Product Owner quyết định chính sách dựa trên mục tiêu và tác động; developer đánh giá tính khả thi và ảnh hưởng trạng thái/tồn kho; tester phân tích tình huống và bằng chứng; UX đánh giá thông báo; Operations xem giám sát và xử lý. Không tự coi đề xuất gia hạn là yêu cầu đã được chấp nhận.

## Ghi nhớ để áp dụng

Phối hợp làm rõ yêu cầu là quá trình cùng trả lời bốn câu hỏi: **Người dùng cần đạt điều gì? Quy tắc nào chi phối hành vi? Những ví dụ nào chứng minh cách hiểu? Bằng chứng nào đủ để xác nhận kết quả?**

Khi sản phẩm, phân tích nghiệp vụ, phát triển, kiểm thử và các vai trò liên quan cùng đóng góp trước khi viết mã, nhóm giảm được giả định ẩn và tạo ra tiêu chí có thể kiểm chứng. Hãy ghi rõ quyết định, câu hỏi mở, người chịu trách nhiệm và dấu vết thay đổi; nhờ đó test case, mã nguồn và hành vi sản phẩm có thể cùng tiến về một mục tiêu.
