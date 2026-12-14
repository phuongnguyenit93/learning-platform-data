# Ý kiến chuyên môn và phản hồi người dùng khi đặc tả chưa đầy đủ

**Chương:** Căn cứ đánh giá  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các dấu hiệu cho thấy đặc tả chưa đủ rõ để xác định expected result đáng tin cậy.
2. Phân biệt yêu cầu đã được phê duyệt, ý kiến chuyên môn, phản hồi người dùng, dữ liệu vận hành, giả định và quyết định sản phẩm.
3. Thu thập và đánh giá phản hồi từ người dùng, chuyên gia nghiệp vụ, hỗ trợ khách hàng và các nguồn dữ liệu liên quan.
4. Đặt câu hỏi làm rõ để chuyển nhận xét chung thành nhu cầu, điều kiện, hành vi và tiêu chí có thể kiểm chứng.
5. Xử lý trường hợp các nguồn thông tin mâu thuẫn hoặc đại diện cho những nhóm người dùng khác nhau.
6. Ghi nhận giả định, rủi ro, quyết định và truy vết chúng tới điều kiện kiểm thử, test case và kết luận.
7. Biết giới hạn thẩm quyền của người kiểm thử và chuyển vấn đề cần quyết định tới đúng chủ sở hữu.

## 1. Khi đặc tả chưa đầy đủ, kiểm thử viên dựa vào đâu?

Hãy hình dung yêu cầu của một chức năng đăng ký khóa học chỉ ghi: “Người học có thể hủy đăng ký trước khi khóa học bắt đầu”. Người kiểm thử muốn viết test case nhưng chưa thể xác định expected cho nhiều câu hỏi:

- Người học có thể hủy trước giờ bắt đầu bao lâu?
- Nếu khóa học đã bắt đầu nhưng buổi học đầu tiên chưa diễn ra thì sao?
- Học phí đã thanh toán có được hoàn lại không?
- Nếu học viên đã tải tài liệu thì có được hủy không?
- Nếu người học hủy khi đang ở danh sách chờ thì trạng thái nào được ghi?
- Quản trị viên có quyền hủy thay người học không?

Một tester không nên tự chọn câu trả lời chỉ vì cách đó dễ viết test. Tuy vậy, công việc cũng không nhất thiết phải dừng hoàn toàn. Có thể thu thập thêm căn cứ từ người có chuyên môn, người dùng, dữ liệu hỗ trợ và hành vi vận hành; sau đó đưa các điểm chưa rõ tới người có thẩm quyền quyết định.

**Ý kiến chuyên môn và phản hồi người dùng là những nguồn thông tin giúp làm rõ đặc tả, phát hiện khoảng trống và đánh giá rủi ro.** Chúng cần được xem xét, đối chiếu và ghi nhận nguồn gốc trước khi trở thành quy tắc kiểm thử chính thức.

Một phản hồi có thể cho biết người dùng gặp khó khăn. Một chuyên gia có thể giải thích quy định hoặc thông lệ ngành. Log vận hành có thể cho thấy hành vi thường xảy ra. Nhưng không nguồn nào tự động thay thế quyết định nghiệp vụ có thẩm quyền. Người kiểm thử cần phân biệt điều đã được xác nhận với điều đang được đề xuất hoặc giả định.

## 2. Nhận diện đặc tả chưa đầy đủ

Đặc tả chưa đầy đủ không chỉ là tài liệu còn thiếu trang. Một yêu cầu có thể dài nhưng vẫn không thể kiểm chứng nếu thiếu điều kiện, ngưỡng, trạng thái hoặc kết quả mong đợi.

### 2.1. Các dấu hiệu thường gặp

| Dấu hiệu | Ví dụ | Câu hỏi cần làm rõ |
|---|---|---|
| Từ ngữ chủ quan | “Giao diện thân thiện”, “xử lý nhanh” | Thân thiện/nhanh được đánh giá bằng tiêu chí nào? |
| Thiếu ngưỡng | “Cho phép đăng ký khi còn chỗ” | Thời điểm xác định chỗ trống và quy tắc cạnh tranh là gì? |
| Thiếu trạng thái | “Hủy đơn thành công” | Đơn, thanh toán, tồn kho và thông báo chuyển trạng thái nào? |
| Thiếu ngoại lệ | Chỉ mô tả luồng thành công | Khi timeout, dữ liệu sai hoặc quyền không đủ thì sao? |
| Thiếu vai trò | “Người dùng có thể sửa hồ sơ” | Vai trò nào được sửa trường nào? |
| Thiếu thời điểm | “Gửi thông báo sau khi đăng ký” | Gửi ngay hay theo job? Thời hạn tối đa bao lâu? |
| Thiếu quy tắc dữ liệu | “Nhập số tiền hợp lệ” | Đơn vị, độ chính xác, giá trị âm và làm tròn thế nào? |
| Mâu thuẫn nguồn | Story nói hoàn tiền, wireframe chỉ báo hủy | Nguồn nào phản ánh quyết định hiện hành? |
| Không có oracle | “Hệ thống phải thông minh hơn” | Có thể quan sát và đánh giá kết quả bằng cách nào? |
| Thiếu phạm vi | “Hỗ trợ mọi thiết bị” | Những thiết bị, trình duyệt và phiên bản nào được hỗ trợ? |

### 2.2. Phân biệt thiếu thông tin với thông tin không áp dụng

Không phải mọi trường hợp chưa mô tả đều là lỗi tài liệu. Có thể một quy tắc không áp dụng cho sản phẩm, hoặc rủi ro đã được chấp nhận. Tuy nhiên, sự vắng mặt của mô tả không chứng minh rằng điều kiện đó không quan trọng.

Ví dụ, tài liệu không nói gì về người dùng dùng trình đọc màn hình. Không thể suy ra rằng accessibility không nằm trong phạm vi; cần xem mục tiêu sản phẩm, nghĩa vụ áp dụng và quyết định phạm vi.

### 2.3. Phân loại mức độ thiếu

- **Thiếu thông tin chặn thiết kế test:** chưa xác định được expected hoặc quy tắc quan trọng.
- **Thiếu thông tin có thể kiểm tra sau:** có thể thiết kế phần độc lập, nhưng một nhánh hoặc môi trường còn chờ xác nhận.
- **Thiếu thông tin về ưu tiên:** biết các hành vi có thể có nhưng chưa biết hành vi nào cần phát hành trước.
- **Thiếu bằng chứng:** yêu cầu có vẻ rõ nhưng chưa có dữ liệu hoặc môi trường để xác minh.

Việc phân loại giúp nhóm biết nên hỏi ai, điều gì đang bị chặn và phần nào vẫn có thể tiếp tục.

## 3. Phân biệt các nguồn thông tin

Khi đặc tả chưa rõ, nhiều nguồn có thể cung cấp góc nhìn bổ sung. Cần biết mỗi nguồn có thể chứng minh điều gì và có giới hạn nào.

| Nguồn | Có thể đóng góp | Giới hạn cần lưu ý |
|---|---|---|
| Product Owner / chủ sở hữu nghiệp vụ | Mục tiêu, ưu tiên, quy tắc và quyết định sản phẩm | Có thể cần tham vấn chuyên gia hoặc nhóm chịu tác động |
| Business Analyst | Diễn giải quy trình, mô hình nghiệp vụ, câu hỏi và ví dụ | Bản phân tích chưa chắc là quyết định cuối nếu chưa được phê duyệt |
| Chuyên gia lĩnh vực (SME) | Quy định, thông lệ, thuật ngữ và rủi ro chuyên ngành | Ý kiến chuyên môn cần được đối chiếu phạm vi, phiên bản và thẩm quyền |
| Người dùng thực tế | Nhu cầu, khó khăn, kỳ vọng và bối cảnh sử dụng | Phản hồi cá nhân không đại diện tất cả nhóm người dùng |
| Bộ phận hỗ trợ | Vấn đề lặp lại, tình huống khó hiểu, tác động thực tế | Ticket có thể thiếu ngữ cảnh hoặc thiên về nhóm người dùng liên hệ hỗ trợ |
| Vận hành / SRE | Log, metric, incident, giới hạn và hành vi production | Dữ liệu quan sát không tự xác định hành vi mong muốn |
| Sales / Customer Success | Cam kết với khách hàng, nhu cầu triển khai và điểm đau | Cần xác minh nội dung cam kết có được phê duyệt và còn hiệu lực |
| Pháp chế / bảo mật / quyền riêng tư | Nghĩa vụ, ràng buộc và rủi ro tuân thủ | Phạm vi áp dụng cần được xác định cho sản phẩm và khu vực cụ thể |
| Analytics / nghiên cứu người dùng | Mẫu hành vi, tỷ lệ hoàn thành, xu hướng và phân khúc | Dữ liệu định lượng có thể không giải thích nguyên nhân |
| Tài liệu và hợp đồng hiện hành | Quy tắc, giao diện và điều kiện đã được ghi nhận | Có thể lỗi thời, chưa phê duyệt hoặc mâu thuẫn với quyết định mới |

Không có thứ tự ưu tiên nguồn nào đúng cho mọi dự án. Ví dụ, với quy tắc thuế, chuyên gia thuế và pháp chế có thể là nguồn chuyên môn thiết yếu; với ưu tiên tính năng, chủ sở hữu sản phẩm thường là người quyết định. Hãy xác định câu hỏi đang cần trả lời và người có thẩm quyền đối với câu hỏi đó.

## 4. Ý kiến chuyên môn: dùng đúng phạm vi và thẩm quyền

### 4.1. Khi nào cần chuyên gia?

Nên tìm ý kiến chuyên môn khi yêu cầu liên quan tới:

- Quy định pháp lý, tài chính, thuế hoặc hợp đồng.
- An toàn, bảo mật, quyền riêng tư và quản lý danh tính.
- Quy trình ngành có thuật ngữ hoặc quy tắc đặc thù.
- Tính đúng đắn của phép tính, mô hình hoặc thuật toán.
- Tác động vận hành, phục hồi và khả năng chịu lỗi.
- Khả năng tiếp cận và nhu cầu của nhóm người dùng cụ thể.

Ví dụ, tester không nên tự quyết định thời hạn lưu hồ sơ y tế hoặc cách tính lãi vay. Có thể phân tích các trường hợp cần kiểm tra, nhưng quy tắc phải được xác nhận bởi chủ sở hữu chuyên môn có thẩm quyền.

### 4.2. Chuẩn bị câu hỏi cho chuyên gia

Một câu hỏi tốt cung cấp ngữ cảnh và yêu cầu chuyên gia xác nhận điều cụ thể:

- **Bối cảnh:** chức năng, nhóm người dùng, môi trường và phiên bản.
- **Điểm chưa rõ:** câu chữ hoặc quy tắc đang thiếu.
- **Các cách hiểu:** những cách diễn giải hợp lý có thể xảy ra.
- **Tác động:** điều gì khác nhau trong từng cách hiểu.
- **Câu hỏi cần quyết định:** quy tắc, ngưỡng, ngoại lệ hoặc nguồn chuẩn nào áp dụng?
- **Bằng chứng:** tài liệu, ví dụ, log hoặc phản hồi liên quan.

Tránh hỏi chung chung “Tính năng này đúng chưa?”. Hãy hỏi “Khi giao dịch đã được gateway xác nhận nhưng callback chưa tới, đơn cần ở trạng thái nào và trong bao lâu trước khi đối soát?”.

### 4.3. Ghi nhận ý kiến chuyên môn

Ghi lại:

- Người đưa ý kiến và vai trò chuyên môn.
- Ngày, phiên bản sản phẩm và phạm vi áp dụng.
- Căn cứ được viện dẫn.
- Nội dung đã xác nhận và nội dung chỉ là khuyến nghị.
- Điều kiện hoặc ngoại lệ.
- Người có thẩm quyền phê duyệt quyết định sản phẩm.

Ý kiến chuyên gia có thể là căn cứ chuyên môn mạnh, nhưng nếu nó làm thay đổi chính sách sản phẩm hoặc phạm vi hợp đồng, cần có quyết định chính thức theo quy trình của tổ chức.

### 4.4. Khi các chuyên gia không thống nhất

Không nên chọn ý kiến của người nói tự tin nhất hoặc người trả lời nhanh nhất. Hãy:

1. Ghi rõ từng cách hiểu và nguồn.
2. Xác định giả định, tiêu chuẩn hoặc phạm vi mỗi ý kiến đang dùng.
3. So sánh tác động và rủi ro.
4. Tìm tài liệu chuẩn, cơ quan/chủ thể có thẩm quyền hoặc quyết định đã ban hành.
5. Chuyển vấn đề tới người chịu trách nhiệm quyết định.
6. Ghi kết luận, người phê duyệt và thời điểm hiệu lực.

Nếu chưa thể giải quyết, giữ trạng thái câu hỏi mở và nêu phần kiểm thử bị ảnh hưởng. Không biến bất đồng chưa giải quyết thành expected ngầm định.

## 5. Phản hồi người dùng: hiểu trải nghiệm và nhu cầu thực

Người dùng có thể mô tả điều họ cần bằng ngôn ngữ đời thường, không phải ngôn ngữ đặc tả. Một phản hồi như “Tôi không biết đơn đã được thanh toán chưa” có thể chỉ ra vấn đề về trạng thái, thông báo, độ trễ hoặc khả năng quan sát giao dịch.

### 5.1. Các cách thu thập phản hồi

| Phương pháp | Phù hợp khi | Cần lưu ý |
|---|---|---|
| Phỏng vấn | Cần hiểu động cơ, bối cảnh và cách người dùng giải quyết công việc | Tránh câu hỏi dẫn dắt và ghi nhận đúng lời người tham gia |
| Quan sát tác vụ | Cần thấy người dùng thực hiện quy trình | Không chỉ hỏi họ nghĩ gì; quan sát hành động và điểm vướng |
| Usability testing | Cần đánh giá khả năng hoàn thành nhiệm vụ | Xác định nhóm người tham gia và nhiệm vụ đại diện |
| Khảo sát | Cần thu thập ý kiến từ số lượng lớn hơn | Câu hỏi, cách chọn mẫu và tỷ lệ phản hồi ảnh hưởng kết quả |
| Ticket hỗ trợ | Cần nhận diện vấn đề lặp lại và trường hợp thực tế | Loại trùng, phân loại nguyên nhân và bảo vệ dữ liệu cá nhân |
| Analytics | Cần thấy hành vi theo quy mô và thời gian | Tỷ lệ bỏ dở không tự giải thích nguyên nhân |
| Review/feedback sau phát hành | Cần biết thay đổi có giải quyết vấn đề không | Tách phản ứng ngắn hạn khỏi xu hướng lâu dài |

### 5.2. Đặt câu hỏi không dẫn dắt

Một câu hỏi dẫn dắt có thể khiến người dùng xác nhận điều nhóm đã nghĩ sẵn.

| Câu hỏi dẫn dắt | Câu hỏi trung lập hơn |
|---|---|
| “Bạn có thấy nút thanh toán khó tìm không?” | “Bạn đã tìm nút tiếp theo như thế nào?” |
| “Thông báo này đã đủ rõ chưa?” | “Bạn hiểu thông báo này có nghĩa gì và sẽ làm gì tiếp?” |
| “Bạn có muốn thêm nút hủy ở đây không?” | “Khi muốn dừng thao tác, bạn mong đợi điều gì xảy ra?” |
| “Ứng dụng chạy chậm đúng không?” | “Bạn đã phải chờ ở bước nào, trong điều kiện nào?” |

Hỏi người dùng kể lại tình huống cụ thể, thời điểm, mục tiêu và hậu quả. Tránh chỉ hỏi họ có thích một giải pháp đã được nhóm đề xuất hay không.

### 5.3. Phân biệt nhu cầu với giải pháp được đề xuất

Người dùng có thể nói “Hãy thêm một nút gửi lại email”. Đây là một giải pháp đề xuất. Nhu cầu có thể là “Tôi cần nhận lại liên kết xác minh khi email ban đầu bị thất lạc”.

Hai cách diễn đạt dẫn tới phạm vi kiểm thử khác nhau:

- Nếu chỉ kiểm tra nút mới, nhóm có thể bỏ sót giới hạn gửi lại, chống lạm dụng và trạng thái token cũ.
- Nếu hiểu nhu cầu, nhóm có thể xem xét luồng gửi lại, thời hạn token, rate limit, thông báo và bảo mật.

Người kiểm thử nên giúp nhóm phân rã vấn đề và nêu hệ quả, nhưng người có thẩm quyền sản phẩm quyết định giải pháp và ưu tiên.

## 6. Đánh giá chất lượng của phản hồi người dùng

Không phải phản hồi nào cũng có mức đại diện hoặc độ tin cậy như nhau. Cần xem xét nguồn, bối cảnh và bằng chứng đi kèm.

### 6.1. Các yếu tố đánh giá

- **Nguồn:** người dùng thuộc nhóm nào, có trực tiếp trải nghiệm vấn đề không?
- **Bối cảnh:** thiết bị, phiên bản, quyền, dữ liệu và thời điểm nào?
- **Tính cụ thể:** có mô tả bước, kết quả và tác động không?
- **Tần suất:** một lần, lặp lại hay có xu hướng theo nhóm?
- **Mức ảnh hưởng:** có ngăn hoàn thành nhiệm vụ, gây mất dữ liệu hoặc tổn thất không?
- **Tính đại diện:** phản hồi có phản ánh nhóm mục tiêu hay chỉ một trường hợp đặc biệt?
- **Khả năng xác minh:** có thể đối chiếu với log, analytics, ticket hoặc quan sát trực tiếp không?
- **Độ mới:** phản hồi có liên quan tới phiên bản hiện hành không?

### 6.2. Không đánh đồng số lượng phản hồi với mức độ quan trọng

Một lỗi bảo mật ảnh hưởng ít người nhưng có thể gây hậu quả nghiêm trọng. Một yêu cầu giao diện được nhiều người bình chọn có thể có giá trị thấp hơn một lỗi khiến một nhóm người dùng không thể hoàn thành nhiệm vụ cốt lõi.

Ưu tiên cần xét tác động, khả năng xảy ra, quyền lợi người dùng, nghĩa vụ và khả năng phục hồi. Số lượng phản hồi là một tín hiệu, không phải quy tắc quyết định duy nhất.

### 6.3. Cẩn trọng với thiên lệch mẫu

Những người chủ động gửi phản hồi thường không đại diện toàn bộ người dùng. Khảo sát có thể chỉ thu hút người hài lòng hoặc rất không hài lòng. Analytics có thể bỏ sót người dùng chặn tracking hoặc dùng thiết bị không được hỗ trợ.

Để giảm thiên lệch:

- Chọn người tham gia thuộc nhiều nhóm, vai trò và mức kinh nghiệm.
- Kết hợp phỏng vấn, quan sát và dữ liệu định lượng.
- Ghi rõ mẫu và cách thu thập.
- Xem xét cả người dùng không hoàn thành nhiệm vụ.
- Không suy rộng từ một trích dẫn cá nhân thành quy tắc phổ quát.

### 6.4. Bảo vệ quyền riêng tư

Khi thu thập phản hồi, log hoặc video:

- Chỉ lấy dữ liệu cần thiết cho câu hỏi.
- Ẩn thông tin nhận dạng, tài khoản, token và dữ liệu nhạy cảm.
- Xin sự đồng ý hoặc tuân thủ quy trình thu thập phù hợp.
- Giới hạn quyền truy cập và thời gian lưu trữ.
- Không đưa dữ liệu khách hàng thật vào ticket hoặc tài liệu học tập nếu chưa được phép.

## 7. Kết hợp ý kiến chuyên môn với phản hồi người dùng

Hai nguồn này trả lời các câu hỏi khác nhau:

- Chuyên gia có thể giải thích điều gì là đúng theo quy định, quy trình hoặc kỹ thuật.
- Người dùng cho biết điều gì đang xảy ra trong bối cảnh sử dụng và nhu cầu nào chưa được đáp ứng.

Ví dụ, người học phản ánh “Tôi đã thanh toán nhưng vẫn không vào được khóa học”. Chuyên gia vận hành thanh toán giải thích rằng gateway đã APPROVED nhưng Enrollment Service chỉ xác nhận ghi danh sau khi nhận callback hợp lệ. Product Owner cần quyết định trải nghiệm trong khoảng chờ: hiển thị trạng thái nào, cho phép làm gì, và thời hạn cập nhật bao lâu.

Không nên chọn một phía và bỏ qua phía còn lại. Hãy phân biệt:

1. Sự kiện quan sát được: gateway đã trả APPROVED.
2. Quy tắc kỹ thuật: ghi danh chỉ được xác nhận sau callback hợp lệ.
3. Trải nghiệm người dùng: người học không hiểu vì sao chưa vào được khóa học.
4. Câu hỏi sản phẩm: thông báo, trạng thái trung gian và thời hạn cập nhật nào là phù hợp?
5. Quyết định: chủ sở hữu sản phẩm xác nhận hành vi và tiêu chí.

### 7.1. Tam giác hóa bằng chứng

**Tam giác hóa (triangulation)** là đối chiếu nhiều nguồn độc lập hoặc bổ trợ để hiểu vấn đề tốt hơn.

Ví dụ:

- Phỏng vấn cho biết người dùng không hiểu trạng thái “Đang xử lý”.
- Analytics cho thấy nhiều người rời trang ở bước chờ xác nhận.
- Log cho thấy callback trung bình đến chậm hơn kỳ vọng.
- Chuyên gia thanh toán giải thích giới hạn của nhà cung cấp.
- Product Owner xác nhận thời hạn và thông điệp cần hiển thị.

Khi các nguồn hội tụ, nhóm có cơ sở tốt hơn để viết yêu cầu. Nếu các nguồn khác nhau, sự khác biệt cũng là thông tin cần điều tra, không phải lý do để chọn tùy tiện.

### 7.2. Ma trận đối chiếu nguồn

| Câu hỏi | Chuyên gia | Người dùng | Dữ liệu vận hành | Quyết định cần có |
|---|---|---|---|---|
| Trạng thái nào được xem là thanh toán xong? | Giải thích trạng thái gateway và đối soát | Người dùng mong nhận xác nhận rõ | Log/transaction cho thấy trạng thái thực | Product/Business xác nhận ngôn ngữ và điều kiện |
| Chờ bao lâu trước khi báo lỗi? | Nêu SLA và giới hạn dependency | Mô tả mức chờ có thể chấp nhận | Đo latency thực tế | Chủ sở hữu sản phẩm chốt ngưỡng |
| Khi callback trễ thì làm gì? | Giải thích retry/reconciliation | Mong biết đơn có được giữ không | Tỷ lệ callback trễ và lỗi | Quy tắc trạng thái, thông báo và phục hồi |

## 8. Chuyển phản hồi thành yêu cầu có thể kiểm chứng

Một phản hồi ban đầu thường là nhận xét, cảm xúc hoặc giải pháp đề xuất. Để dùng làm căn cứ kiểm thử, cần chuyển nó thành hành vi có điều kiện và expected rõ ràng.

### 8.1. Quy trình chuyển đổi

1. Ghi lại phản hồi nguyên ý và nguồn.
2. Xác định người dùng đang cố hoàn thành mục tiêu nào.
3. Tách sự kiện quan sát được khỏi cách diễn giải và giải pháp đề xuất.
4. Xác định điều kiện, vai trò, dữ liệu và bối cảnh.
5. Nêu các cách hiểu có thể và tác động khác nhau.
6. Đưa câu hỏi tới người có thẩm quyền.
7. Ghi quyết định và chuyển thành yêu cầu/acceptance criteria.
8. Suy ra điều kiện kiểm thử, test case và điểm quan sát.

### 8.2. Ví dụ chuyển phản hồi

**Phản hồi ban đầu:**

> “Tôi bấm đăng ký rồi nhưng không biết mình đã vào lớp chưa. Trang cứ quay mãi.”

**Thông tin bổ sung thu thập được:**

- Người dùng đã xác thực email.
- Khóa học còn chỗ tại thời điểm mở trang.
- Payment Gateway trả APPROVED.
- Callback tới Enrollment Service chậm.
- Trang hiển thị spinner mà không có thời hạn hoặc trạng thái giải thích.

**Câu hỏi cần Product Owner và chuyên gia xác nhận:**

- Trong thời gian chờ callback, trạng thái nghiệp vụ là gì?
- Người học có thể rời trang và quay lại kiểm tra không?
- Thời hạn cập nhật nào được cam kết?
- Khi quá hạn, hệ thống hiển thị hướng xử lý nào?
- Có được phép gửi lại yêu cầu ghi danh không, và làm sao tránh tạo giao dịch trùng?

**Ví dụ acceptance criteria sau khi được phê duyệt:**

- Khi gateway trả APPROVED nhưng callback chưa được xử lý, trang hiển thị trạng thái “Đang xác nhận thanh toán”.
- Người học có thể mở lại lịch sử để xem cùng trạng thái.
- Khi callback hợp lệ được xử lý, ghi danh chuyển CONFIRMED và trang cập nhật trong thời hạn đã thống nhất.
- Nếu quá thời hạn, hệ thống hiển thị hướng dẫn kiểm tra trạng thái và không tạo giao dịch mới tự động.

Các tiêu chí trên chỉ là ví dụ minh họa; dự án thật phải xác nhận nội dung và thời hạn.

### 8.3. Viết acceptance criteria có thể kiểm thử

Một tiêu chí nên chỉ ra:

- Vai trò hoặc tác nhân.
- Điều kiện trước.
- Hành động/sự kiện.
- Kết quả mong đợi.
- Ngoại lệ quan trọng.
- Cách quan sát hoặc đo lường nếu cần.

Ví dụ Given–When–Then:

~~~gherkin
Feature: Theo dõi trạng thái ghi danh

  Scenario: Thanh toán đã được duyệt nhưng callback chưa xử lý
    Given người học đã gửi yêu cầu ghi danh hợp lệ
      And cổng thanh toán trả trạng thái APPROVED
      And callback chưa được xử lý
    When người học mở trang trạng thái ghi danh
    Then hệ thống hiển thị trạng thái đang xác nhận
      And không tạo thêm giao dịch thanh toán
~~~

Khi tiêu chí đã được duyệt, tester có thể thiết kế test case cho trạng thái chờ, callback thành công, callback trễ, callback không hợp lệ và retry.

## 9. Xử lý nguồn thông tin mâu thuẫn

Mâu thuẫn có thể xảy ra giữa tài liệu, chuyên gia, người dùng và hành vi thực tế.

Ví dụ:

- User story: hủy khóa học được hoàn 100%.
- Chính sách tài chính: hoàn theo thời điểm hủy.
- Nhân viên hỗ trợ: thường xử lý hoàn toàn bộ để giữ trải nghiệm.
- Hệ thống hiện tại: không tạo refund nếu đã qua ngày bắt đầu.

Không thể lấy hành vi hiện tại làm chuẩn chỉ vì nó đang chạy. Cũng không thể dùng một câu trả lời hỗ trợ đơn lẻ để ghi đè chính sách tài chính.

### 9.1. Các bước giải quyết

1. Ghi từng phát biểu và nguồn cụ thể.
2. Ghi phiên bản, ngày hiệu lực và phạm vi áp dụng.
3. Xác định nguồn nào có thẩm quyền cho loại quyết định đó.
4. Phân tích tác động của từng cách hiểu.
5. Đưa câu hỏi tới chủ sở hữu nghiệp vụ hoặc cơ quan chuyên môn phù hợp.
6. Ghi quyết định và người phê duyệt.
7. Cập nhật đặc tả, acceptance criteria, test case và tài liệu hỗ trợ liên quan.

### 9.2. Không tự tạo thứ bậc nguồn một cách máy móc

Một chính sách đã phê duyệt có thể là nguồn chuẩn cho quy tắc sản phẩm, nhưng nếu có quy định pháp lý mới, nhóm phải xác minh phạm vi và hiệu lực với người có chuyên môn. Một phản hồi người dùng không tự thay đổi hợp đồng, nhưng có thể chỉ ra rằng hợp đồng chưa phản ánh nhu cầu thực.

Thẩm quyền phụ thuộc câu hỏi:

- Quy tắc sản phẩm: chủ sở hữu sản phẩm/nghiệp vụ.
- Diễn giải pháp lý: chuyên gia pháp chế phù hợp.
- Quy tắc bảo mật: security owner hoặc người chịu trách nhiệm.
- Cách triển khai kỹ thuật: kiến trúc sư/technical owner trong phạm vi quyết định kỹ thuật.
- Mức độ chấp nhận rủi ro phát hành: người có quyền ra quyết định phát hành.

### 9.3. Khi chưa thể giải quyết

Ghi trạng thái OPEN, người cần phản hồi, hạn xử lý, test bị ảnh hưởng và rủi ro. Có thể tiếp tục phần kiểm thử không phụ thuộc câu hỏi. Với phần chưa có expected, không ghi PASS/FAIL dựa trên giả định chưa được chấp nhận.

## 10. Giả định, quyết định và khả năng truy vết

### 10.1. Phân biệt bốn loại thông tin

| Loại | Định nghĩa | Cách dùng |
|---|---|---|
| **Fact / dữ kiện** | Điều đã quan sát hoặc được nguồn đáng tin cậy xác nhận | Ghi nguồn, thời điểm và ngữ cảnh |
| **Hypothesis / giả thuyết** | Cách giải thích có thể đúng nhưng chưa được xác minh | Đề xuất cách kiểm tra, không dùng làm expected chính thức |
| **Assumption / giả định** | Điều tạm chấp nhận để tiếp tục công việc | Ghi người chấp nhận, phạm vi và thời hạn xem lại |
| **Decision / quyết định** | Kết luận được người có thẩm quyền thống nhất | Ghi người quyết định, căn cứ và ngày hiệu lực |

Không nên ghi “đã thống nhất” nếu chỉ có một tin nhắn trao đổi chưa được xác nhận. Nếu quyết định thay đổi, lưu lịch sử và đánh giá tác động tới test hiện có.

### 10.2. Mẫu câu hỏi làm rõ

~~~text
ID: CLARIFY-ENR-012
Tính năng: Hủy ghi danh khóa học
Nguồn hiện có: User story ENR-44, phiên bản 1.1
Điểm chưa rõ: Không xác định thời điểm cuối cùng người học được hủy.

Các cách hiểu:
  A. Trước thời điểm bắt đầu khóa học.
  B. Trước buổi học đầu tiên.
  C. Trước một số ngày cố định theo chính sách.

Tác động:
  Trạng thái ghi danh, hoàn phí, giải phóng chỗ và thông báo khác nhau.

Câu hỏi:
  Quy tắc nào được áp dụng, có ngoại lệ theo loại khóa học không?

Người cần quyết định:
  Product Owner + chủ sở hữu chính sách học phí.

Trạng thái:
  OPEN

Test bị ảnh hưởng:
  ENR-CANCEL-01, ENR-REFUND-02, ENR-WAITLIST-03
~~~

### 10.3. Mẫu quyết định

~~~text
Decision ID: DEC-ENR-012
Ngày hiệu lực: 2026-12-14
Người quyết định: Product Owner và chủ sở hữu chính sách học phí
Quyết định: Cho phép hủy đến 24 giờ trước buổi học đầu tiên.
Ngoại lệ: Khóa học có điều kiện riêng phải theo chính sách khóa học.
Căn cứ: Chính sách học phí v2.0 và quyết định sản phẩm được phê duyệt.
Tác động: Cập nhật đặc tả, UI, refund rule và test case.
~~~

Ngày và nội dung trong mẫu chỉ minh họa cách ghi, không phải quyết định cho sản phẩm thực tế.

### 10.4. Truy vết từ phản hồi đến test

Một chuỗi truy vết có thể gồm:

Phản hồi người dùng → vấn đề/nhu cầu → câu hỏi làm rõ → quyết định → requirement/AC → test condition → test case → kết quả/bằng chứng.

Chuỗi này giúp biết vì sao một test tồn tại, ai đã xác nhận expected và cần cập nhật những test nào khi phản hồi hoặc chính sách thay đổi.

## 11. Đánh giá rủi ro khi đặc tả còn thiếu

Không phải mọi câu hỏi mở đều có mức rủi ro giống nhau. Hãy xem xét:

- Mức tác động nếu hiểu sai.
- Khả năng xảy ra tình huống.
- Số lượng người dùng hoặc giao dịch bị ảnh hưởng.
- Khả năng phát hiện trước khi gây hậu quả.
- Khả năng phục hồi hoặc hoàn tác.
- Nghĩa vụ pháp lý, bảo mật, tài chính và hợp đồng.
- Mức độ phụ thuộc của các nhóm khác.

### 11.1. Ma trận ưu tiên minh họa

| Điểm chưa rõ | Khả năng | Tác động | Ưu tiên xử lý | Lý do |
|---|---:|---:|---|---|
| Có thể thu tiền hai lần khi retry | 2 | 3 | Rất cao | Tác động tài chính, khó phục hồi |
| Thông báo hủy dùng câu chữ chưa rõ | 3 | 1 | Trung bình | Gây nhầm lẫn nhưng không trực tiếp thay đổi giao dịch |
| Chưa rõ thời hạn hoàn phí | 2 | 3 | Cao | Ảnh hưởng quyền lợi và nghĩa vụ tài chính |
| Nhãn phụ lệch trên một màn hình hiếm dùng | 2 | 1 | Thấp hơn | Tác động hạn chế, có thể xử lý theo backlog |

Điểm số chỉ là công cụ thảo luận. Rủi ro pháp lý, an toàn, quyền riêng tư hoặc tài chính có thể cần xử lý bắt buộc dù khả năng xảy ra thấp.

### 11.2. Quyết định kiểm thử trong khi chờ làm rõ

- Tiếp tục test các hành vi đã có expected rõ.
- Đánh dấu test bị chặn bởi câu hỏi mở.
- Không giả định kết quả cho nhánh có tác động cao.
- Đề xuất kiểm tra tạm thời an toàn nếu được phê duyệt.
- Ghi rủi ro còn lại vào báo cáo phát hành.
- Đặt người phụ trách và thời hạn cho câu hỏi.

Nếu cần dùng giả định để dựng prototype hoặc thử nghiệm nội bộ, phải đánh dấu đó là giả định và không báo cáo kết quả như xác nhận yêu cầu chính thức.

## 12. Vai trò của kiểm thử viên khi đặc tả thiếu

Tester có thể chủ động làm rõ và cung cấp phân tích, nhưng không phải lúc nào cũng là người có quyền quyết định chính sách sản phẩm.

### 12.1. Tester nên làm

- Đọc kỹ yêu cầu và xác định điểm mơ hồ, thiếu hoặc mâu thuẫn.
- Đưa ví dụ cụ thể, dữ liệu biên và tình huống lỗi để làm rõ.
- Thu thập phản hồi và bằng chứng có liên quan.
- Đề xuất câu hỏi, rủi ro và phương án kiểm thử.
- Ghi giả định, quyết định và truy vết.
- Cập nhật test case khi căn cứ được thay đổi chính thức.
- Nêu rõ giới hạn khi báo cáo kết quả.

### 12.2. Tester không nên tự làm thay quyết định có thẩm quyền

- Tự chọn chính sách hoàn tiền hoặc điều kiện pháp lý.
- Tự thay đổi tiêu chí chấp nhận vì test hiện tại khó thực hiện.
- Xem hành vi hiện tại của sản phẩm là yêu cầu đúng.
- Biến một ý kiến cá nhân thành quy tắc áp dụng cho tất cả người dùng.
- Bỏ qua phản hồi trái chiều mà không ghi nhận.
- Đánh dấu test PASS khi expected chưa được xác định.

### 12.3. Cộng tác sớm

Làm rõ đặc tả nên diễn ra trước khi test case hoàn thiện hoặc code đi quá xa. Tester có thể tham gia refinement, example mapping, review prototype và thảo luận acceptance criteria. Khi nhóm cùng phân tích ví dụ cụ thể, nhiều khoảng trống được phát hiện trước khi trở thành defect hoặc thay đổi tốn kém.

## 13. Từ phản hồi đến bộ kiểm thử

Khi yêu cầu được làm rõ, phản hồi cần chuyển thành những trường hợp kiểm thử có thể chạy.

### 13.1. Phân rã thành điều kiện

Ví dụ phản hồi: “Người học muốn biết chắc rằng đã được ghi danh sau khi thanh toán.”

Sau khi Product Owner xác nhận quy tắc, có thể rút ra:

- Khi thanh toán APPROVED và callback hợp lệ, ghi danh chuyển CONFIRMED.
- Khi thanh toán PENDING, ghi danh giữ trạng thái chờ.
- Khi thanh toán DECLINED, không ghi danh CONFIRMED.
- Callback lặp không tạo ghi danh hoặc giao dịch trùng.
- Người học có thể xem trạng thái hiện tại.
- Khi quá SLA, hệ thống cung cấp hướng xử lý phù hợp.

### 13.2. Bảng điều kiện và test case

| Điều kiện | Expected | Test case minh họa |
|---|---|---|
| Gateway APPROVED, callback hợp lệ | Enrollment CONFIRMED | ENR-PAY-01 |
| Gateway PENDING | Enrollment giữ PENDING/WAITING | ENR-PAY-02 |
| Gateway DECLINED | Không xác nhận ghi danh | ENR-PAY-03 |
| Callback hợp lệ lặp | Không tạo side effect trùng | ENR-PAY-04 |
| Callback sai chữ ký | Từ chối cập nhật trạng thái | ENR-PAY-05 |
| Callback quá SLA | Hiển thị trạng thái và hướng xử lý đã duyệt | ENR-PAY-06 |

Test case cần có tiền điều kiện, dữ liệu, bước, expected, điểm quan sát và bằng chứng. Với luồng bất đồng bộ, xác định deadline và trạng thái trung gian hợp lệ.

### 13.3. Kiểm tra cả yêu cầu và trải nghiệm

Phản hồi người dùng có thể dẫn tới yêu cầu về:

- Tính đúng của trạng thái nghiệp vụ.
- Thông điệp và cách diễn đạt.
- Khả năng tiếp cận thông tin.
- Thời gian phản hồi.
- Khả năng tiếp tục sau gián đoạn.

Không nên chỉ kiểm tra rằng thông báo xuất hiện. Cần xem nội dung có chính xác, người dùng có hiểu và có hành động tiếp theo phù hợp hay không. Những câu hỏi về usability có thể cần usability testing với người dùng đại diện, không chỉ assertion chuỗi văn bản.

## 14. Những lỗi thường gặp khi dùng ý kiến và phản hồi

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một phản hồi cá nhân làm yêu cầu chung | Quy tắc có thể không đại diện người dùng khác | Xác định nhóm, bối cảnh và kiểm chứng thêm |
| Chọn giải pháp người dùng đề xuất ngay | Bỏ sót nhu cầu gốc và rủi ro | Hỏi mục tiêu, quan sát tác vụ và phân tích nguyên nhân |
| Chọn ý kiến chuyên gia không có nguồn | Có thể dùng thông lệ sai hoặc lỗi thời | Ghi căn cứ, phạm vi và người có thẩm quyền |
| Dùng log production làm expected | Nhầm hành vi hiện tại với hành vi đúng | Đối chiếu yêu cầu và quyết định sản phẩm |
| Bỏ qua phản hồi trái chiều | Che khuất khác biệt giữa nhóm người dùng | Phân nhóm và ghi rõ các nhu cầu khác nhau |
| Tự quyết định khi tài liệu mơ hồ | Expected không có thẩm quyền | Tạo câu hỏi và chuyển chủ sở hữu quyết định |
| Không ghi ngày/phiên bản | Dùng phản hồi cũ cho sản phẩm mới | Gắn phản hồi với phiên bản và thời điểm |
| Hỏi câu dẫn dắt | Thu được câu trả lời theo giả định của nhóm | Dùng câu hỏi mở, quan sát thực tế |
| Đưa dữ liệu cá nhân vào ticket | Tạo rủi ro riêng tư | Mask, tối thiểu hóa và kiểm soát quyền truy cập |
| Không cập nhật test sau quyết định | Bộ test không phản ánh đặc tả hiện hành | Truy vết và phân tích tác động thay đổi |

## 15. Bài tập vận dụng

### Bài tập 1 — Làm rõ yêu cầu mơ hồ

**Yêu cầu:** “Hệ thống gửi nhắc nhở sớm cho người học trước buổi học.”

Hãy liệt kê ít nhất sáu câu hỏi cần làm rõ và xác định nguồn có thể trả lời.

**Gợi ý đáp án:**

- “Sớm” là trước bao lâu? Product Owner và chuyên gia vận hành đào tạo xác nhận.
- Múi giờ nào áp dụng? Chủ sở hữu dữ liệu/lịch học xác nhận.
- Kênh gửi là email, push hay SMS? Product Owner xác nhận.
- Người học tắt thông báo thì xử lý thế nào? Product/Privacy xác nhận.
- Lịch học đổi hoặc bị hủy thì sao? Chủ sở hữu nghiệp vụ xác nhận.
- Gửi lặp có được phép không? Product và Notification owner xác nhận.
- Có SLA gửi thành công không? Vận hành và nhà cung cấp thông báo cung cấp căn cứ.
- Có cần nhắc cho người chưa thanh toán không? Chủ sở hữu quy trình ghi danh xác nhận.

### Bài tập 2 — Phân biệt dữ kiện và giả thuyết

**Tình huống:** Năm ticket hỗ trợ nói rằng người dùng không nhận email xác minh. Log cho thấy một số request tới email provider trả 429. Một developer cho rằng người dùng nhập sai địa chỉ.

Hãy phân loại dữ kiện, giả thuyết và câu hỏi cần làm rõ.

**Gợi ý đáp án:**

- Dữ kiện: có năm ticket theo phạm vi đã lọc; một số request có phản hồi 429 trong log.
- Giả thuyết: người dùng nhập sai địa chỉ; provider rate limit; retry chưa đúng; email vào spam.
- Cần làm rõ: tỷ lệ 429, recipient đã được mask, retry/backoff, trạng thái gửi, bounce/spam nếu có, phiên bản và thời gian.
- Không kết luận nguyên nhân chỉ từ một nguồn.

### Bài tập 3 — Xử lý ý kiến mâu thuẫn

**Tình huống:** Product Owner nói cho phép hủy khóa học đến trước giờ bắt đầu; chuyên gia học vụ nói phải khóa hủy trước 24 giờ để chuẩn bị lớp; hỗ trợ khách hàng thường ngoại lệ cho người bệnh.

Hãy đề xuất cách giải quyết và ghi những quyết định cần có.

**Gợi ý đáp án:**

1. Ghi ba nguồn và phạm vi của từng phát biểu.
2. Xác định tác động tới hoàn phí, sức chứa, danh sách chờ và vận hành lớp.
3. Hỏi chủ sở hữu chính sách học vụ và Product Owner về quy tắc chuẩn.
4. Xác định ngoại lệ có cần chính sách riêng, ai phê duyệt và bằng chứng cần có.
5. Ghi quyết định chính thức, ngày hiệu lực, vai trò có quyền và acceptance criteria.
6. Thiết kế test cho trường hợp trong hạn, sát hạn, quá hạn và ngoại lệ đã phê duyệt.

### Bài tập 4 — Chuyển phản hồi thành test

**Phản hồi:** “Khi tôi tải báo cáo, tôi không biết báo cáo đã xong hay chưa.”

Hãy xác định nhu cầu, câu hỏi làm rõ, một tiêu chí có thể kiểm chứng sau khi được phê duyệt và một test case.

**Gợi ý đáp án:**

- Nhu cầu: biết trạng thái và có thể lấy báo cáo khi hoàn tất.
- Câu hỏi: xử lý đồng bộ hay job nền, thời hạn, trạng thái lỗi, thông báo, quyền truy cập và thời gian lưu file?
- Tiêu chí ví dụ: khi job hoàn tất trong SLA, trạng thái chuyển COMPLETED và liên kết tải chỉ hiển thị cho người có quyền.
- Test: tạo báo cáo hợp lệ, quan sát trạng thái QUEUED/RUNNING/COMPLETED, tải file, kiểm tra nội dung và xác minh người dùng khác không truy cập được.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Khi đặc tả mơ hồ, tester có nên tự chọn expected dễ kiểm thử nhất không?  
**Đáp án:** Không. Tester cần nêu các cách hiểu, tác động và chuyển câu hỏi tới chủ sở hữu có thẩm quyền.

**Câu 2.** Phản hồi của một người dùng có tự động trở thành yêu cầu sản phẩm không?  
**Đáp án:** Không. Nó là tín hiệu về nhu cầu hoặc vấn đề; cần xem bối cảnh, tính đại diện, rủi ro và quyết định sản phẩm.

**Câu 3.** Ý kiến chuyên gia có thể thay thế quyết định Product Owner trong mọi trường hợp không?  
**Đáp án:** Không. Chuyên gia cung cấp căn cứ trong lĩnh vực của họ; quyền quyết định phụ thuộc loại vấn đề và cơ chế quản trị.

**Câu 4.** Vì sao cần phân biệt dữ kiện với giả thuyết?  
**Đáp án:** Để tránh coi cách giải thích chưa xác minh là sự thật và dẫn tới expected hoặc hướng sửa sai.

**Câu 5.** Tam giác hóa bằng chứng có nghĩa gì?  
**Đáp án:** Đối chiếu nhiều nguồn bổ trợ như phỏng vấn, analytics, log và ý kiến chuyên môn để hiểu vấn đề đầy đủ hơn.

**Câu 6.** Nếu hai nguồn có thẩm quyền đưa ra quy tắc khác nhau, tester nên làm gì?  
**Đáp án:** Ghi mâu thuẫn, phạm vi và tác động; chuyển tới người có thẩm quyền giải quyết và lưu quyết định.

**Câu 7.** Khi nào một phản hồi có thể trở thành test case?  
**Đáp án:** Khi nhu cầu được phân tích, hành vi và expected được xác nhận, có điều kiện, dữ liệu, điểm quan sát và tiêu chí kiểm chứng.

## Ghi nhớ

Khi đặc tả chưa đầy đủ, ý kiến chuyên môn, phản hồi người dùng và dữ liệu vận hành giúp nhóm hiểu khoảng trống và rủi ro. Mỗi nguồn có giá trị và giới hạn riêng: chuyên gia giải thích lĩnh vực, người dùng mô tả nhu cầu và trải nghiệm, dữ liệu cho thấy hành vi quan sát được, còn người có thẩm quyền xác nhận quyết định sản phẩm.

Hãy tách dữ kiện, giả thuyết, giả định và quyết định; đặt câu hỏi trung lập; đối chiếu nhiều nguồn; ghi nguồn, phiên bản và phạm vi; rồi chuyển quyết định thành yêu cầu, acceptance criteria và test case có thể kiểm chứng. Tester chủ động làm rõ và cung cấp bằng chứng nhưng không tự biến ý kiến cá nhân thành chính sách. Kết luận kiểm thử phải nêu rõ căn cứ đã được xác nhận và những điểm còn chưa biết.
