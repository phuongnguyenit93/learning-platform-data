# Điều chỉnh backlog từ phản hồi về phần sản phẩm đã hoàn thành

## 1. Phản hồi chỉ tạo giá trị khi dẫn tới quyết định có căn cứ

Đội đã hoàn thành một phần luồng duyệt chi phí và nhận được nhiều ý kiến: người gửi thích màn hình trạng thái, một người duyệt muốn thông báo thường xuyên hơn, người khác thấy quá nhiều thông báo sẽ làm gián đoạn. Cùng lúc, người kiểm tra phát hiện một phiếu thiếu chứng từ vẫn được tạo cấp trước khi trả lại.

Nếu đưa mọi ý kiến thành story và giữ nguyên thứ tự người nói, backlog sẽ phình to mà chưa chắc giải quyết đúng vấn đề. Nếu từ chối mọi phản hồi vì phần sản phẩm đã được đánh dấu hoàn thành, đội có thể giữ một hành vi sai hoặc bỏ lỡ một nhu cầu quan trọng.

Điều chỉnh backlog cần đi từ phản hồi đến bối cảnh, bằng chứng, nhu cầu và quyết định. BA giúp phân biệt lỗi so với yêu cầu đã có, nhu cầu mới, vấn đề sử dụng, dữ liệu hoặc vận hành; làm rõ tác động và liên kết chúng với mục tiêu. Người được giao quyền ưu tiên xác nhận sự thay đổi theo cơ chế của tổ chức. Đội thực hiện và kiểm tra cùng đánh giá khả năng, công sức, rủi ro và bằng chứng cần bổ sung.

Sau bài học, người học có thể:

- Thu nhận phản hồi có đủ bối cảnh mà không coi ngay lời đề nghị là giải pháp đúng.
- Phân biệt trạng thái hoàn thành trước đây với phát hiện mới và việc cần xử lý hiện tại.
- Chuyển phản hồi thành lỗi, công việc điều tra, hạng mục cải tiến, hành động vận hành hoặc quyết định không thực hiện.
- Gộp phản hồi trùng nhưng giữ nguồn và không gộp nhầm các nguyên nhân khác nhau.
- Cập nhật thứ tự, nội dung, phụ thuộc và tiêu chí nghiệm thu của backlog có dấu vết.
- Khép vòng với người phản hồi và kiểm chứng kết quả sau thay đổi.

**Tình huống học tập:** một phần sản phẩm hỗ trợ duyệt phiếu chi phí đã được đội giả lập ghi nhận hoàn thành trong phạm vi kiểm tra lúc đó. Mọi tên hạng mục, phản hồi, phiên bản, bằng chứng và bảng dữ liệu sau đây đều là dữ liệu giả lập, không phải hoạt động đã diễn ra trên dự án thật. Ca này độc lập với hoàn tiền, CRM, ba hồ sơ nhà cung cấp và API giao hàng; không cộng dữ liệu hoặc kết luận giữa các ca.

## 2. Phần sản phẩm đã hoàn thành chưa có nghĩa đã biết mọi kết quả sử dụng

Một trạng thái hoàn thành cần có phạm vi, phiên bản và bằng chứng tại thời điểm được xác nhận. Nó không bảo đảm mọi tình huống tương lai đều đúng, mọi người đều sử dụng được, hoặc mọi lợi ích dự kiến đã xuất hiện.

Phản hồi có thể đến từ:

| Nguồn | Có thể biết thêm điều gì? | Giới hạn cần giữ |
|---|---|---|
| Buổi xem phần sản phẩm | Cách hiểu quy tắc, thao tác, ngoại lệ và mức phù hợp | Người xem có thể chỉ thử một vài tình huống, chưa làm trong điều kiện thật |
| Kiểm tra nghiệm thu | Kết quả so với tiêu chí và bộ dữ liệu đã chốt | Chỉ chứng minh phạm vi đã kiểm tra, không tự bao phủ kênh hoặc vai trò khác |
| Sử dụng trong phạm vi được phép | Công việc thực, cách áp dụng, dữ liệu và những điểm vướng | Chịu ảnh hưởng bởi khối lượng, kinh nghiệm, nguồn lực và điều kiện vận hành |
| Hỗ trợ và vận hành | Sự cố, hướng dẫn khó hiểu, danh mục hoặc quyền không còn phù hợp | Một báo cáo chưa đủ thông tin để khẳng định nguyên nhân |
| Số đo sản phẩm và quy trình | Tình trạng theo tập đối tượng và kỳ đo | Phải hiểu định nghĩa, nguồn, mẫu số và dữ liệu thiếu |
| Nghiên cứu hoặc quan sát bổ sung | Nhu cầu, hành vi, giả thuyết nguyên nhân | Không tự biến một ý kiến thành nhu cầu của mọi người dùng |

Phản hồi sau hoàn thành không chỉ là lời phàn nàn. Một điểm làm tốt có thể giúp giữ thiết kế, xác nhận một giả thuyết hoặc tránh xây thêm thứ không cần. Nhưng lời khen của một người cũng chưa chứng minh mục tiêu của toàn bộ phạm vi đã đạt.

Nếu phát hiện lỗi ở phần đã giao, cần tạo hoặc cập nhật việc xử lý và đánh giá tác động. Cách mở lại hạng mục cũ hay tạo lỗi liên kết phụ thuộc quy ước quản lý của đội. Dù chọn cách nào, phải tra được phiên bản, tiêu chí, bằng chứng và công việc sửa; không xóa lịch sử để làm như lỗi chưa từng xảy ra.

Không cần tranh luận nhãn cũ trước khi ngăn một tác động hiện tại. Nếu có nguy cơ luồng dùng thật làm sai quy tắc, phải báo đúng đầu mối có thẩm quyền để quyết định giới hạn, tạm dừng phần liên quan hoặc áp dụng cách xử lý được phép, trong khi tiếp tục điều tra. BA không tự có quyền dừng mọi hệ thống hoặc thay chính sách.

## 3. Thu nhận phản hồi như một dữ kiện, không phải mệnh lệnh triển khai

Một bản ghi tối thiểu nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và nguồn | Ai phản hồi theo vai trò, từ hoạt động hoặc kênh nào |
| Phạm vi | Phiên bản, môi trường, đơn vị, tài khoản hoặc loại phiếu liên quan |
| Tình huống | Người đó đang cố làm gì, với dữ liệu và trạng thái nào |
| Quan sát | Điều đã thấy hoặc gặp, giữ riêng với suy đoán |
| Kỳ vọng | Người phản hồi nghĩ điều gì nên xảy ra và căn cứ nếu có |
| Đề nghị | Cách làm họ muốn, nếu đã có; chưa coi là phương án được chọn |
| Bằng chứng | Mã phiếu, nhật ký, dữ liệu, hình ảnh hoặc bước tái hiện phù hợp |
| Tác động | Ai bị ảnh hưởng, tần suất, mức độ, khả năng tiếp tục công việc |
| Liên kết | Nhu cầu, yêu cầu, tiêu chí, story hoặc phản hồi đã có |
| Trạng thái và người xử lý | Cần bổ sung, đang điều tra, có quyết định hoặc chờ kiểm chứng |

Nếu cần dữ liệu để tái hiện, lấy phần phù hợp với quyền và phạm vi làm việc; không yêu cầu chia sẻ toàn bộ dữ liệu khi một mẫu được phép đã đủ. Điều quan trọng là có dữ kiện kiểm tra, không phải thu thật nhiều tệp.

Tách các câu sau:

- Quan sát: “Người xử lý đã đổi cấp lúc 09:15, báo cáo chờ tính từ lần đổi đó.”
- Căn cứ: “Chỉ số được thống nhất tính từ giao vào hàng duyệt lần đầu.”
- Giả thuyết nguyên nhân: “Báo cáo có thể đang lấy trường giao gần nhất.”
- Giải pháp đề nghị: “Hãy đổi truy vấn hoặc nguồn dữ liệu.”

Có thể xác nhận hành vi báo cáo sai trước khi biết chính xác nguyên nhân kỹ thuật. Đội thực hiện cần điều tra nguồn và cách tính; BA không tự kết luận cơ sở dữ liệu mất lịch sử khi mới thấy một con số sai trên màn hình.

Một yêu cầu “thêm thông báo mỗi 15 phút” cần hỏi công việc đang vướng, người nhận, tình huống, tần suất phù hợp và tác động làm phiền. Chưa có căn cứ để ghi đây là SLA hoặc thiết kế đã được chấp nhận.

## 4. Phân loại để chọn cách xử lý phù hợp

| Loại phản hồi | Dấu hiệu | Hướng xử lý có thể phù hợp |
|---|---|---|
| Lỗi so với yêu cầu hiện hành | Hành vi khác quy tắc hoặc tiêu chí đã xác nhận | Ghi lỗi, đánh giá tác động, sửa và chạy lại; liên kết yêu cầu cũ |
| Khoảng trống hoặc mơ hồ của yêu cầu | Các bên hiểu khác nhau, tiêu chí chưa mô tả đủ | Làm rõ nhu cầu và thẩm quyền, phân tích tác động trước cập nhật |
| Nhu cầu mới | Muốn có kết quả chưa nằm trong phạm vi đã thống nhất | Khám phá giá trị, đối tượng, dữ liệu, quyền, công sức và ưu tiên |
| Vấn đề sử dụng | Hành vi có thể đúng nhưng người dùng khó hoàn thành công việc | Quan sát nguyên nhân; có thể sửa thiết kế, hướng dẫn hoặc cách hỗ trợ |
| Dữ liệu hoặc vận hành | Danh mục, người nhận, quyền hay cấu hình vận hành không được cập nhật | Giao đúng chủ sở hữu, xem ảnh hưởng và nhu cầu thay đổi sản phẩm nếu có |
| Phản hồi tích cực | Một phần giúp công việc theo trải nghiệm được báo | Lưu bằng chứng có phạm vi, xem có cần xác minh thêm; không bắt buộc tạo việc xây mới |
| Đề nghị không phù hợp kiểm soát | Muốn bỏ quy tắc hoặc trao quyền chưa được phép | Giữ nhu cầu gốc nếu có, ghi lý do không nhận cách làm; tìm hướng hợp lệ |
| Chưa đủ dữ kiện | Không biết phiên bản, tình huống hoặc kết quả mong đợi | Tạo việc điều tra hoặc hỏi thêm, chưa gán nguyên nhân hay ước lượng chắc chắn |

Một phản hồi có thể chứa nhiều phần. Ví dụ, “báo cáo sai và tôi muốn thêm tệp tổng hợp tháng” có một lỗi hiện tại và một nhu cầu mới. Cần tách để lỗi không bị giấu trong một story cải tiến lớn, đồng thời nhu cầu mới không tự được ưu tiên chỉ vì đi cùng lỗi.

Cũng không gọi mọi ý kiến sau phát hành là lỗi. Nếu có yêu cầu mới ngoài phạm vi, cần ưu tiên và quyết định như các việc khác. Ngược lại, không gọi một quy tắc đã cho nhưng viết thiếu trong một thẻ là “ý tưởng mới” để tránh sửa hành vi sai.

Khi chưa phân biệt được, ghi câu hỏi và bằng chứng cần có. Nhãn tạm phục vụ điều tra; không phải lý do để bỏ qua tác động hoặc hứa luôn giải pháp.

## 5. Quy tắc và số đo dùng làm căn cứ cho ca duyệt

Quy tắc nghiệp vụ được giữ nguyên trong mọi lần điều chỉnh backlog:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Chỉ khi hợp lệ và đủ chứng từ mới chọn cấp: dưới 20.000.000 đồng là trưởng bộ phận; từ 20.000.000 đồng là giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Bắt đầu xử lý khác giao và khác hoàn tất.

Các định nghĩa số đo:

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu tính một lần. Sửa sang đúng cấp không xóa lỗi lần đầu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số sai cấp này. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu để không mất khoảng chờ do phân công sai. Nếu muốn đo từng chặng, định nghĩa chỉ số khác. Không lấy thời điểm hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai chờ bằng 0. Phần lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng khi đánh giá toàn trình.

Giảm chờ của hồ sơ chưa tự là giảm thời gian thao tác của người làm. Nếu muốn lượng hóa năng lực, cần dữ liệu công việc thực và cơ chế sử dụng phần giờ được giải phóng.

Các định nghĩa này là căn cứ để phân loại phản hồi về báo cáo. Nếu người dùng muốn một phép tính khác, có thể làm rõ và đặt tên khác; không âm thầm đổi chỉ số đang dùng rồi nhận chênh lệch là cải thiện.

## 6. Bối cảnh phần sản phẩm và backlog trước phản hồi

Giả định phần **INC-01** được đội ghi nhận hoàn thành ở phiên bản **P-v1** cho kênh web, một phạm vi đơn vị đã xác nhận trong tình huống. Nó gồm nhập phiếu, kiểm tra đầu vào, phân cấp, lịch sử giao và màn hình trạng thái cơ bản. Bằng chứng lúc đó chỉ bao phủ bộ trường hợp đã chạy; bài không cung cấp hồ sơ đầy đủ để xác nhận mọi kiểm soát chất lượng hoặc phạm vi vận hành thật.

Phản hồi mới có thể bộc lộ việc bộ kiểm tra đã bỏ sót đường đi, cách dùng hoặc dữ liệu. Cần điều tra cả hành vi sản phẩm lẫn khoảng trống kiểm chứng. Không tự sửa trạng thái lịch sử thành “chưa bao giờ hoàn thành”, cũng không coi nhãn hoàn thành cũ là lý do từ chối phát hiện mới.

Backlog ứng viên trước buổi xem phản hồi:

| Mã | Hạng mục | Vị trí dự kiến | Căn cứ và mức chắc chắn |
|---|---|---|---|
| B10 | Bộ lọc hàng chờ theo đơn vị | Đề xuất làm tiếp | Có nhu cầu tìm phần việc; còn phải xác nhận nguồn và quyền |
| B11 | Thông báo từng lần chuyển trạng thái | Đề xuất làm tiếp | Một giả thuyết hỗ trợ, chưa xác nhận người nhận và tần suất |
| B12 | Nhập tệp hàng loạt | Về sau | Kênh mới chưa được làm rõ đầy đủ |
| B13 | Mở rộng thêm đơn vị | Về sau | Cần danh mục, quyền, dữ liệu và nguồn lực của phạm vi mới |
| B14 | Đổi màu và biểu tượng trạng thái | Về sau, có thể lùi | Ý tưởng trải nghiệm chưa chứng minh là trở ngại chính |

“Đề xuất làm tiếp” chưa phải cam kết vào một nhịp cụ thể. Bài không có ước lượng hoặc năng lực đội để hứa hoàn thành tất cả trong một đợt. Trước điều chỉnh phải biết có nghĩa vụ hoặc quyết định phạm vi nào đã có; nếu thật sự đã cam kết, thay đổi cần đúng cơ chế thay vì chỉ kéo thẻ.

B10 và B11 chưa được mặc định là lời giải cho mọi loại chờ. B12 và B13 không tự kế thừa kết quả web/đơn vị cũ. B14 có thể có giá trị, nhưng cần so với các nhu cầu và tác động mới bằng cùng cách hiểu.

## 7. Bộ phản hồi giả lập cần được phân tích

Các phản hồi dưới là tình huống được đặt ra để học cách xử lý, không phải tin nhắn thật của người dùng:

| Mã | Phản hồi hoặc quan sát | Bằng chứng/giới hạn được giả định |
|---|---|---|
| F01 | Phiếu 20.000.000 đồng thiếu chứng từ được tạo cấp giám đốc rồi trả lại; cấp hiện tại đã bị xóa | Có mã phiếu và dấu vết đủ xác nhận trình tự trong P-v1; đã biết hành vi không phù hợp quy tắc |
| F02 | Người gửi muốn thông báo mỗi lần chuyển trạng thái; một người duyệt muốn chỉ nhận tóm tắt vì không muốn bị gián đoạn | Có mô tả nhu cầu theo hai vai trò; chưa có thiết kế hoặc bằng chứng một tần suất tốt cho tất cả |
| F03 | Sau sửa cấp, báo cáo chờ dùng mốc giao gần nhất, trong khi lịch sử vẫn giữ lần giao đầu | Có trường hợp và dữ liệu đối chiếu xác nhận phép tính sai định nghĩa; nguyên nhân kỹ thuật cụ thể chưa kết luận |
| F04 | Người phụ trách muốn tệp tổng hợp hàng tháng theo đơn vị | Đây là nhu cầu mới ngoài trạng thái cơ bản; chưa rõ quyết định mà tệp cần hỗ trợ, dữ liệu và quyền |
| F05 | Một người duyệt chuyển vị trí; danh mục chưa cập nhật khiến một số phiếu vẫn được giao tới người cũ | Có thông báo thay đổi tổ chức cần xác minh hiệu lực và phạm vi; chưa biết cơ chế cập nhật hiện có có lỗi hay chưa được sử dụng |
| F06 | Người gửi nói màn hình trạng thái cơ bản giúp họ ít phải hỏi tình hình hơn | Phản hồi tích cực của một nhóm nhỏ, chưa có số nền hoặc phép đo lượng hỏi nhất quán |
| F07 | Có đề nghị bỏ yêu cầu chứng từ ở bước phân cấp để đi nhanh hơn | Đề nghị cách làm trái quy tắc đã cho; nhu cầu giảm thao tác có thể còn cần hiểu thêm |
| F08 | Nhóm vận hành nhắc B12 nhập tệp để không phải nhập từng phiếu | Chưa có yêu cầu đầy đủ của kênh mới, nhưng trùng với một ứng viên đã có trong backlog |

Một phản hồi có hiện vật không có nghĩa mọi giả thuyết nguyên nhân đã được chứng minh. F03 xác nhận sai nghĩa phép tính nhưng chưa chứng minh nguồn bị mất lịch sử. F05 xác nhận có thay đổi tổ chức cần xử lý, chưa đủ kết luận phần mềm không cập nhật được danh mục.

Không tạo tám story giống nguyên tám dòng. Cần xem phần nào là lỗi, phần nào cần khám phá, phần nào đã có trong backlog, phần nào thuộc vận hành hoặc không được chấp nhận theo cách đề nghị. Dù không tạo hạng mục xây mới, vẫn nên có phản hồi hoặc quyết định cho nguồn góp ý theo cơ chế được phép.

## 8. Từ phản hồi đến phương án xử lý

Một lượt phân loại có thể tạo các đề xuất sau. Đây chưa phải quyết định đã được đội thật chấp thuận.

| Phản hồi | Cách hiểu hiện tại | Đề xuất xử lý | Điều chưa được nhận là sự thật |
|---|---|---|---|
| F01 | Lỗi so với quy tắc chứng từ trước tạo cấp | Ghi N01, liên kết yêu cầu và INC-01; báo tác động ngay cho chủ quy trình và người phụ trách vận hành; sửa và thử lại trước chấp nhận phần liên quan | Không có căn cứ gọi là nhu cầu mới hoặc cho qua vì trạng thái cuối đã trả lại |
| F02 | Nhu cầu cập nhật khác nhau theo vai trò | Đổi B11 từ giải pháp “thông báo mọi lần” thành câu hỏi thiết kế và kiểm chứng cách cập nhật phù hợp | Chưa biết gửi nhiều hơn sẽ giảm chờ; chưa có tần suất chung được chấp nhận |
| F03 | Phép tính sai so với định nghĩa đã thống nhất | Ghi N02 để làm rõ nguồn trường, sửa phép đối chiếu và kiểm tra ảnh hưởng | Chưa biết lịch sử bị mất; chưa tự chọn thiết kế truy vấn cụ thể |
| F04 | Nhu cầu báo cáo mới | Tạo ứng viên N03 cần làm rõ mục đích, vai trò, phạm vi và nguồn | Chưa có căn cứ phải giao ngay hoặc gộp vào N02 như một lỗi |
| F05 | Công việc vận hành và trách nhiệm dữ liệu cần xác minh | Tạo hành động OP01 để xác nhận thay đổi, cập nhật theo quyền và đối chiếu phiếu chịu tác động; xem có Gap sản phẩm cần hạng mục riêng không | Không tự đổi ngưỡng hoặc quyền; chưa kết luận có lỗi cơ chế danh mục |
| F06 | Chỉ dấu tích cực về trạng thái cơ bản | Lưu cùng bằng chứng cho mục tiêu; hỏi thêm hoặc đo nếu quyết định cần định lượng | Không ghi đã giảm một tỷ lệ hỏi cụ thể hoặc toàn bộ người dùng đều hài lòng |
| F07 | Cách làm không phù hợp quy tắc | Không nhận đề nghị bỏ chứng từ trước phân cấp; giữ câu hỏi giảm công việc lặp theo hướng hợp lệ | Không sửa quy tắc chỉ vì một ý kiến muốn nhanh hơn |
| F08 | Củng cố nhu cầu đã có ở B12 | Liên kết phản hồi vào B12, làm rõ khối lượng và kênh; không tạo thêm một bản sao cùng mục tiêu | Không suy nhập tệp đã được chứng minh từ luồng web |

Một hành động OP01 có thể được quản lý trong công cụ hoặc hàng công việc vận hành phù hợp. Không phải mọi việc đều phải biến thành một story sản phẩm. Nhưng nếu OP01 là phụ thuộc trước mở rộng, backlog và kế hoạch liên quan phải dẫn được tới nó, có người xử lý và trạng thái.

Khi F05 được điều tra, có thể xuất hiện hai kết quả khác nhau: cơ chế cập nhật đã có nhưng thiếu người thực hiện, hoặc cơ chế hiện có không đủ cho nhu cầu được xác nhận. Trường hợp sau có thể cần hạng mục sản phẩm. Không chọn trước kết luận để phù hợp với nhãn lỗi hay đào tạo mà đội thích.

Một phản hồi có cách làm trái kiểm soát vẫn có thể chứa nhu cầu hợp lệ, chẳng hạn giảm nhập lặp. Có thể khám phá cách tái dùng dữ liệu được phép hoặc hướng dẫn rõ hơn. Điều đó khác với nhận đề nghị bỏ chứng từ. Giữ quyết định và lý do để người phản hồi hiểu phần nào được xem xét.

## 9. Gộp và tách hạng mục theo nhu cầu, không chỉ theo từ khóa

Có hai loại trùng cần phân biệt:

- **Trùng biểu hiện hoặc nhu cầu:** nhiều người cùng cần biết trạng thái, nhưng vai trò, thời điểm và cách nhận có thể khác.
- **Trùng nguyên nhân đã được xác minh:** nhiều báo lỗi được chứng minh đến từ cùng một thay đổi hoặc cơ chế.

Có thể liên kết các phản hồi về cập nhật trạng thái dưới B11 và giữ phân đoạn người gửi, người duyệt. Không gộp mất phản hồi “quá nhiều thông báo” thành một phiếu bầu cho “thông báo nhiều hơn”. Nếu cần các cách thiết kế khác, có thể tách sau khi làm rõ nhưng vẫn giữ mục tiêu chung.

F03 về tính chờ không nên tự gộp với F01 vì đều có chữ “cấp”. Một lỗi là thứ tự kiểm soát đầu vào; lỗi kia là phép tính hoặc cách lấy mốc. Chúng có thể liên quan thành phần kỹ thuật, nhưng hiện tại cần tiêu chí và bằng chứng riêng. Chỉ chia hoặc gộp công việc thực hiện sau khi đội hiểu tác động và vẫn giữ truy vết.

F04 và N02 đều liên quan báo cáo nhưng có hai quyết định: sửa chỉ số đã yêu cầu và thêm một nhu cầu tổng hợp mới. Gộp chúng thành “làm lại toàn bộ báo cáo” có thể trì hoãn sửa lỗi hoặc đưa phạm vi mới vào mà không đánh giá. Có thể chia sẻ task dữ liệu, nhưng không làm mất ranh giới nhu cầu.

Khi hợp nhất hạng mục trùng, nên giữ:

1. Mã hoặc liên kết của từng phản hồi và nguồn.
2. Phạm vi người dùng hoặc tình huống khác nhau.
3. Những kỳ vọng tương đồng và phần còn mâu thuẫn.
4. Hạng mục chính dùng để quản lý quyết định.
5. Lý do hạng mục khác được đóng là trùng, không phải đã triển khai.

Không đếm số phiếu phản hồi đơn thuần như số người bị ảnh hưởng. Một người có thể gửi nhiều lần; một nhóm đông có thể cùng dùng một kênh, còn nhóm chịu trách nhiệm kiểm soát ít phản hồi hơn. Cần tần suất, phạm vi, mức độ và bằng chứng phù hợp.

## 10. Chọn thứ tự mới theo tác động, bằng chứng và phụ thuộc

Một cơ chế đề xuất cho tình huống gồm ba bước:

**Bước 1: xử lý điều kiện bắt buộc và tác động đang có.** F01 vi phạm thứ tự đã cho. N01 cần được đưa tới đúng người để đánh giá việc sử dụng hiện tại, sửa và kiểm tra lại. N02 cần để số đo không che phần chờ trước sửa. Không dùng điểm tiện ích để bù các phần đó.

**Bước 2: làm rõ những quyết định đang thiếu dữ kiện.** B11 chưa biết kiểu cập nhật nào phù hợp. OP01 chưa rõ hiệu lực và cơ chế cập nhật danh mục. B12 chưa rõ kênh nhập mới. Có thể ưu tiên hoạt động học hoặc xác nhận dữ liệu thay vì hứa xây toàn bộ chức năng.

**Bước 3: so các hạng mục có thể đánh đổi bằng cùng cơ sở.** Xét giá trị gắn mục tiêu, phạm vi ảnh hưởng, mức cần sớm, công sức, rủi ro, phụ thuộc và chất lượng bằng chứng. Không cho một tổng điểm có vẻ chính xác che ước lượng chưa có.

Mức độ tác động khác với số người góp ý. Một trường hợp chọn cấp trái kiểm soát có thể cần xử lý trước nhiều lời đề nghị đổi biểu tượng. Ngược lại, một lỗi bố cục có thể ảnh hưởng lớn nếu làm người dùng không hoàn thành công việc; cần xét bằng chứng, không tự coi giao diện luôn ít quan trọng.

Thứ tự ưu tiên cũng khác thứ tự thực hiện. B10 có thể có giá trị, nhưng cần nguồn và cách tính đúng của N02 cùng dữ liệu nền. Đội có thể làm bản mẫu B10 với dữ liệu giả lập để lấy phản hồi, song chưa được công bố kết quả vận hành từ nguồn sai nghĩa.

Nếu có một phạm vi đang được thực hiện hoặc đã cam kết, người có quyền cùng đội xem xét lựa chọn: thay một hạng mục, thu hẹp phần tiện ích, đổi mốc, giải quyết phần độc lập hoặc dừng phần chịu tác động theo thẩm quyền. Không tự thêm việc mà giữ nguyên tất cả nghĩa vụ như thể nguồn lực vô hạn.

Không phải mọi lỗi đều có cùng mức cần khẩn. Cần phạm vi, khả năng gây ảnh hưởng và cách xử lý được phép. Bài không cung cấp quy trình xử lý sự cố hoặc quyền vận hành thật, nên không tự ra lệnh dừng toàn hệ thống. Điều bắt buộc là không che phát hiện và không xác nhận phần sai đã đạt.

## 11. Backlog sau phản hồi: một đề xuất có dấu vết

Bảng sau minh họa một trạng thái được đề nghị sau phân tích. Thứ tự nhóm giúp thảo luận, chưa là một lịch hoàn thành hoặc danh sách đã được phê duyệt.

| Hạng mục | Thay đổi so với trước | Căn cứ | Trạng thái/điều kiện tiếp theo |
|---|---|---|---|
| N01. Sửa chứng từ trước chọn cấp | Mục xử lý mới, liên kết INC-01 và yêu cầu hiện hành; đứng trước phần tiện ích liên quan | F01 có bằng chứng hành vi sai | Đủ để xác định kết quả cần sửa; đội điều tra cách thực hiện, tác động, ước lượng; báo người có thẩm quyền xử lý phần đang dùng |
| N02. Sửa báo cáo giữ mốc giao đầu | Mục xử lý mới, tách với nhu cầu báo cáo tháng | F03 đã xác nhận sai nghĩa phép tính | Giữ dữ liệu lịch sử, xác minh nguồn và sửa; kiểm tra lại nhóm bắt đầu/chưa bắt đầu/thiếu mốc |
| OP01. Xác nhận và cập nhật danh mục | Hành động vận hành liên kết, có thể tạo mục sản phẩm nếu điều tra chứng minh cần | F05 | Chốt chủ dữ liệu, hiệu lực, quyền và phiếu chịu tác động; không tự đổi quy tắc ngưỡng |
| B11. Làm rõ cách cập nhật trạng thái theo vai trò | Thay nội dung từ một tính năng đã giả định sang câu hỏi cần kiểm chứng | F02 và bối cảnh F06 | Chưa cam kết gửi mọi lần; đề xuất quan sát, bản mẫu và tiêu chí chọn thiết kế |
| B10. Bộ lọc hàng chờ theo đơn vị | Giữ mục tiêu tìm phần việc, bổ sung phụ thuộc nguồn/chỉ số/quyền | F03 và nhu cầu ban đầu | Xem N02, dữ liệu nền và quyền trước nghiệm thu nguồn thật; có thể thử trải nghiệm giới hạn |
| N03. Báo cáo tháng theo đơn vị | Thêm ứng viên mới | F04 | Chưa đủ rõ để ước lượng chắc chắn; cần quyết định cần hỗ trợ, tập dữ liệu, người xem và kỳ chốt |
| B12. Nhập tệp hàng loạt | Giữ một mục, thêm F08 và câu hỏi kênh mới | Nhu cầu đã có, phản hồi củng cố | Làm rõ kiểm tra đầu vào, quyền, trạng thái và ngoại lệ cho kênh mới; chưa kế thừa bằng chứng web |
| B13. Mở rộng thêm đơn vị | Giữ ứng viên, làm rõ điều kiện trước mở rộng | N01, N02, OP01 cho thấy rủi ro cần xử lý | Không mở rộng tự động khi hết một đợt; cần kiểm chứng và sẵn sàng của đơn vị mới |
| B14. Màu/biểu tượng trạng thái | Giữ nhưng không đặt trước các phát hiện quan trọng chỉ vì dễ xây | Chưa có bằng chứng là điểm nghẽn chính | Có thể lùi hoặc khám phá nhẹ theo quyết định phạm vi |

F06 được lưu cùng mục tiêu và B11/B14 khi phù hợp, không cần tạo một story “người dùng thích trạng thái”. F07 có quyết định không nhận cách bỏ chứng từ; nhu cầu giảm công việc lặp nếu được xác nhận có thể thành một mục khám phá khác theo quy tắc hợp lệ.

B11 đổi cách diễn đạt nhưng không nên làm người theo dõi tưởng thông báo từng lần đã được thực hiện. Cần ghi bản trước, lý do thay và phần quyết định đã thay đổi. N01/N02 không xóa INC-01 hoặc các ca cũ; chúng liên kết để biết phiên bản nào cần kiểm tra lại.

Bảng chưa có công sức và năng lực nên không được gọi là kế hoạch cho một nhịp cụ thể. Cần đội thực hiện đánh giá phần sửa, phần dữ liệu, kiểm tra, hỗ trợ cùng việc đang làm. Nếu chỉ kéo thứ tự mà không xem tác động nguồn lực, backlog có thể đúng nhu cầu nhưng kế hoạch vẫn không khả thi.

Một quyết định có thể khác bảng trên nếu có bằng chứng hoặc ràng buộc được xác nhận khác. Khi đó cần ghi lý do và thẩm quyền, không chỉnh điểm hoặc nhãn cho khớp một kết quả đã muốn trước.

## 12. Viết lại hạng mục để đội có thể thực hiện và kiểm chứng

### 12.1. N01: không chỉ đổi thông báo trả lại

**Vấn đề:** P-v1 có trường hợp số tiền nguyên dương, thiếu chứng từ nhưng vẫn tạo cấp trước khi trả lại. Điều này vi phạm quy tắc đã cho.

**Kết quả cần đạt:** phiếu được kiểm tra số tiền trước; nếu hợp lệ nhưng thiếu chứng từ, trả lại mà chưa chọn hoặc tạo cấp. Không chỉ xóa cấp sau khi đã tạo.

**Ví dụ kiểm tra lại:**

| Ca | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| N1-01 | 0 | Thiếu | Dừng vì số tiền không hợp lệ; không chọn cấp |
| N1-02 | -100.000 | Đủ | Dừng vì số tiền không hợp lệ; không chọn cấp |
| N1-03 | 12.000.000,5 | Đủ | Từ chối số không nguyên; không làm tròn; không chọn cấp |
| N1-04 | 12.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| N1-05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| N1-06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| N1-07 | 20.000.000 | Đủ | Chọn giám đốc |
| N1-08 | 20.000.001 | Đủ | Chọn giám đốc |

Bộ này kiểm tra những nhánh liên quan, không phải mọi yêu cầu sản phẩm. Kênh, vai trò, gửi lại, dữ liệu và điểm nối nào bị bản sửa ảnh hưởng cần được xác định thêm. Không tự tuyên bố tất cả quyền duyệt đúng chỉ vì N1-07 chọn được tên giám đốc.

**Bằng chứng:** mã phiếu/lần gửi, đầu vào, trạng thái, phiên bản và dấu vết thể hiện thứ tự. Giữ trường hợp thất bại cũ cùng kết quả bản sửa. Thông báo “đã sửa” chưa làm mục đạt trước phép kiểm tra lại.

### 12.2. N02: sửa chỉ số đúng nghĩa, không làm lại tất cả báo cáo

**Vấn đề:** phép tính lấy lần giao gần nhất làm mất phần chờ trước sửa cấp dù lịch sử vẫn có. Định nghĩa yêu cầu dùng lần giao đầu.

**Kết quả cần đạt:** phiếu đã bắt đầu có đủ mốc được tính từ giao đầu đến bắt đầu thực tế; sửa cấp không xóa phần chờ. Người đọc thấy tập được tính, nhóm chưa bắt đầu, nhóm đã bắt đầu thiếu mốc và lỗi đầu vào riêng.

**Bằng chứng:** dữ liệu nguồn và báo cáo trên cùng mã, mốc chốt, trường hợp có/không sửa cấp, chưa bắt đầu, thiếu mốc, mẫu số 0 và đầu vào chưa đủ điều kiện. Nếu nguồn có lịch sử, kiểm tra liên kết và cách chọn sự kiện; không thay dữ liệu quá khứ chỉ để tổng khớp.

N02 không tự gồm báo cáo tháng N03. Có thể dùng chung task hoặc nguồn dữ liệu, nhưng cần giữ phạm vi và tiêu chí riêng để biết đang sửa lỗi hiện có hay thêm khả năng mới.

### 12.3. B11: hạng mục học trước khi chọn giải pháp

**Câu hỏi:** người gửi và người duyệt cần biết thay đổi nào để làm việc tiếp, ở thời điểm nào, trong quyền nào, và cách nào không tạo gián đoạn không cần thiết?

**Cách học đề xuất:** quan sát tình huống, hỏi theo vai trò, thử một bản mẫu hoặc cách cập nhật giới hạn. Chưa có tần suất hoặc kênh được chấp nhận chỉ từ F02.

**Đầu ra:** mô tả nhu cầu và các khác biệt theo vai trò, lựa chọn được đề nghị, bằng chứng và giới hạn, cùng quyết định tiếp tục xây, thử thêm hoặc không thực hiện.

Một hạng mục khám phá không cần giả làm một story chức năng đã đủ để phát triển. Nó vẫn cần phạm vi, người xử lý, giới hạn công sức theo thỏa thuận và quyết định cần hỗ trợ. Hết thời gian chưa rõ thì báo đúng phần còn thiếu, không tạo kết luận để đóng thẻ.

## 13. Kiểm chứng thay đổi và khép vòng với người phản hồi

Một hạng mục được đưa lên cao không có nghĩa vấn đề đã được giải quyết. Sau khi thực hiện, cần kiểm tra theo đúng tình huống đã làm lộ vấn đề, cùng các phần bị ảnh hưởng.

Chuỗi trạng thái có thể gồm:

1. Đã nhận phản hồi và giữ bối cảnh.
2. Đã phân loại hoặc xác định câu hỏi cần điều tra.
3. Đã có quyết định về phạm vi và thứ tự theo quyền.
4. Đã thực hiện thay đổi trong phiên bản cụ thể.
5. Đã kiểm tra lại và giữ bằng chứng, hoặc vẫn còn phần không đạt.
6. Đã thông tin kết quả và điều kiện còn lại cho bên liên quan theo cơ chế được phép.
7. Đã theo dõi kết quả sử dụng khi quyết định yêu cầu.

Không nhảy từ bước 3 sang “đã giải quyết”. Một lỗi có bản sửa chưa thử không tương đương lỗi đã được xác nhận khắc phục. Một nhu cầu mới có bản mẫu chưa tương đương chức năng sẵn sàng dùng.

Nội dung thông tin lại có thể gồm: điều nhóm đã hiểu, quyết định, lý do, phần sẽ kiểm chứng, kết quả có bằng chứng và điều chưa được cam kết. Đây là mẫu nội dung để tổ chức sử dụng, không phải tin nhắn đã gửi trong bài.

Ví dụ cho F02:

> Nhóm ghi nhận người gửi cần cập nhật để biết việc tiếp theo, trong khi người duyệt có nhu cầu hạn chế gián đoạn. B11 được điều chỉnh để kiểm chứng cách cập nhật theo vai trò trước khi chọn tần suất. Chưa cam kết gửi thông báo mọi lần chuyển trạng thái. Kết quả thử sẽ được dùng để xác nhận phạm vi tiếp theo.

Ví dụ cho F01 sau khi mới có kế hoạch sửa:

> Đã xác nhận trường hợp tạo cấp trước khi trả lại không phù hợp quy tắc. Việc xử lý được liên kết N01; phần đang sử dụng được báo tới người có thẩm quyền để quyết định hành động phù hợp. Chưa kết luận đã khắc phục cho tới khi bản sửa vượt các ca kiểm tra liên quan.

Nếu có đủ bằng chứng bản sửa đạt, thông tin lại phải nêu phiên bản và phạm vi; không bảo đảm mọi lỗi tương lai bằng không. Nếu quyết định không thực hiện một đề nghị, nên nêu lý do và nhu cầu nào vẫn được ghi nhận. “Đóng” có thể là không làm hoặc trùng, không chỉ hoàn thành chức năng; trạng thái cần nói rõ.

Với phản hồi tích cực F06, có thể lưu và dùng để đặt câu hỏi đo tiếp. Không hứa mọi ý kiến khen sẽ có một hạng mục hoặc một thông báo sản phẩm riêng. Khép vòng là bảo đảm phản hồi không bị mất và quyết định hiểu được, không phải tăng số công việc xây.

## 14. Xem lại mục tiêu mà không chạy theo từng ý kiến mới nhất

Backlog cần thích ứng nhưng không nên đổi hướng hoàn toàn sau mỗi lời đề nghị. Một vòng rà soát có thể bắt đầu bằng mục tiêu và bằng chứng:

| Câu hỏi | Ý nghĩa với điều chỉnh backlog |
|---|---|
| Phản hồi liên quan kết quả nào? | Biết đang hỗ trợ đúng cấp, chờ, trải nghiệm hay một nhu cầu khác |
| Có điều kiện bắt buộc bị ảnh hưởng không? | Xử lý kiểm soát và tác động trước phép đánh đổi tiện ích |
| Quan sát đã đủ rõ chưa? | Chọn sửa, điều tra hoặc bổ sung thông tin thay vì đoán nguyên nhân |
| Hạng mục nào đã có cùng mục tiêu? | Cập nhật hoặc liên kết, tránh tạo bản sao |
| Giả thuyết giải pháp nào không còn vững? | Có thể đổi cách làm, tách hoặc bỏ hạng mục, không chỉ thêm việc |
| Có bằng chứng từ nhiều vai trò hoặc kỳ khác nhau không? | Nhìn mức khác biệt, tần suất và phạm vi, không đếm phiếu góp ý đơn thuần |
| Thay đổi ảnh hưởng cam kết, nguồn lực và phụ thuộc thế nào? | Cần quyết định phạm vi cùng đội và đúng người có quyền |
| Sau khi xử lý, biết kết quả bằng gì? | Không dừng ở số thẻ đóng hoặc số tính năng giao |

Có thể tổ chức nhịp xem lại phù hợp với đội, kết hợp phản hồi tức thời cho vấn đề quan trọng và rà soát định kỳ cho phần có thể đánh đổi. Bài không đặt một lịch nhịp cố định như quy tắc chung. Một lỗi kiểm soát đang gây tác động không nên chờ chỉ vì chưa tới buổi xem backlog tiếp theo.

Nếu phản hồi mâu thuẫn, tìm sự khác nhau về vai trò, mục tiêu, thời điểm và mức tác động. Không nhất thiết phải chọn một bên hoặc lấy trung bình mong muốn. Cách cập nhật trạng thái có thể khác theo quyền và nhu cầu nếu được xác nhận, thay vì gửi giống nhau cho tất cả.

Cũng cần khả năng bỏ việc. Nếu một tiện ích dựa trên giả thuyết không còn đúng, có thể đề nghị dừng hoặc thay hạng mục. Công sức đã dành cho ý tưởng không tự làm giá trị tương lai cao hơn. Tuy nhiên, cần xét nghĩa vụ, phụ thuộc và phần đã được chấp nhận theo thẩm quyền, không tự xóa việc đang được giao.

Khi đánh giá hiệu quả điều chỉnh, không chỉ đếm phản hồi đã chuyển thành story. Có thể xem tình huống sai đã được sửa và kiểm tra lại chưa, quyết định có truy vết được không, câu hỏi cần thiết được trả lời trước cam kết chưa và người dùng có hoàn thành công việc tốt hơn không. Những phép đo này cũng cần định nghĩa, nguồn và giới hạn.

## 15. Bài tập thực hành

Phần này chỉ là đề. Hãy hoàn thành trước khi xem phần tự đối chiếu ở mục 16. Các bảng F01–F08, backlog và dữ liệu dưới đây đều giả lập.

### Bài tập 1 — Phân loại không đồng nhất với tạo story

Với F01–F08, lập bảng gồm loại phản hồi, điều đã biết, điều còn thiếu, hướng xử lý và hạng mục liên quan nếu có. Phải chỉ ra:

- Phần nào cần sửa theo quy tắc hiện hành.
- Phần nào cần điều tra hoặc nghiên cứu trước.
- Phần nào thuộc cập nhật vận hành cần chủ sở hữu.
- Phần nào liên kết với mục đã có hoặc không tạo việc xây mới.

Không gọi mọi phản hồi là lỗi; không bỏ qua lỗi vì phiên bản trước từng được đánh dấu hoàn thành.

### Bài tập 2 — Tách quan sát, nguyên nhân và giải pháp

Một người nói: “Chờ hiển thị ít hơn thực tế sau khi đổi cấp. Chắc cơ sở dữ liệu xóa lịch sử. Hãy làm lại toàn bộ báo cáo”. Theo F03, lịch sử giao đầu vẫn được giữ.

Viết lại thành quan sát, căn cứ chỉ số, giả thuyết nguyên nhân cần kiểm chứng và phạm vi xử lý trước mắt. Có nên tạo luôn một hạng mục làm lại tất cả báo cáo hoặc xóa lịch sử cũ để đồng bộ không?

### Bài tập 3 — Điều chỉnh trước–sau

Từ backlog B10–B14 và phản hồi, đề xuất bảng sau rà soát. Nêu lý do thêm, sửa, giữ, liên kết hoặc không thực hiện. Giữ quyết định về F07, không chỉ xóa phản hồi đó khỏi tài liệu.

Bạn chưa có công sức hoặc năng lực đội. Có được gọi bảng mới là toàn bộ phạm vi cam kết của đợt kế tiếp không? Cần ai và thông tin gì để chốt?

### Bài tập 4 — Sửa N01 và kiểm chứng

Viết kết quả cần đạt cùng ca kiểm tra cho phiếu 20 triệu thiếu chứng từ, phiếu 12 triệu có phần thập phân và phiếu đúng 20 triệu đủ chứng từ. Nêu bằng chứng để biết chưa tạo cấp trước trả lại.

Đội thông báo đã sửa nhưng chưa chạy lại. Viết trạng thái đúng, nêu các yêu cầu hoặc hiện vật liên quan cần xem tác động. Không ghi tất cả luồng đạt chỉ từ một thông báo.

### Bài tập 5 — Đọc dữ liệu phản hồi độc lập

Nhật ký **CHECK** sau chỉ dùng đối chiếu số đo, **không phải kết quả sửa N01/N02 hoặc pilot thật của INC-01**. Cohort gồm sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt 10:00 cùng ngày, phút lịch. Mọi mốc bảng cùng ngày; dấu “—” có ý nghĩa theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| K01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| K02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| K03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| K04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| K05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| K06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Tính sai cấp, chờ trung bình đúng nhóm, số và tuổi phiếu đủ điều kiện chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nếu N02 tính K02 từ 09:15, kết quả nào bị sai? Viết hai câu hỏi điều tra từ dữ liệu, không khẳng định nguyên nhân đã biết.

### Bài tập 6 — Phản hồi khác nhau theo vai trò

Dùng F02 và F06. Lập một hoạt động kiểm chứng có câu hỏi, người tham gia theo vai trò, tình huống, bằng chứng, giới hạn và quyết định sau thử. Giải thích vì sao một lời khen trạng thái cơ bản không chứng minh nên gửi thông báo mọi lần chuyển trạng thái.

Không tự đặt tần suất 15 phút thành SLA hoặc thiết kế đã được chấp nhận.

### Bài tập 7 — Danh mục đổi sau khi hoàn thành

F05 được xác nhận là một thay đổi người duyệt hợp lệ, nhưng chưa biết việc cập nhật không xảy ra do thiếu phân công hay do cơ chế không đủ. Nêu hành động trước mắt, câu hỏi điều tra, vai trò có trách nhiệm cần xác nhận, ảnh hưởng tới backlog và ca kiểm tra sau cập nhật.

Không tự đổi ngưỡng 20 triệu hoặc trao quyền duyệt cho người theo dõi quy trình.

### Bài tập 8 — Báo quyết định rõ giới hạn

Viết đoạn không quá 150 từ tóm tắt trạng thái sau phân tích F01–F08: việc sửa quan trọng, phần cần học thêm, phần ngoài cam kết và điều kiện trước mở rộng. Giữ rõ đây là kiến nghị điều chỉnh backlog, chưa phải kết quả các bản sửa đã chạy thành công.

## 16. Gợi ý tự đối chiếu

### Bài tập 1

F01 là lỗi đã có bằng chứng về thứ tự kiểm soát; F03 là lỗi phép tính theo định nghĩa đã thống nhất. Cần hạng mục sửa cùng đánh giá tác động, không cần làm lại toàn bộ sản phẩm trước khi biết nguyên nhân. F02 cần khám phá nhu cầu và thiết kế theo vai trò; F04 là nhu cầu báo cáo mới cần làm rõ.

F05 có hành động vận hành và điều tra trách nhiệm/cơ chế; có thể phát sinh hạng mục sản phẩm nếu chứng minh cần. F06 là bằng chứng tích cực có phạm vi, không buộc tạo story. F07 không được nhận theo cách bỏ chứng từ; ghi lý do và xem nhu cầu giảm công việc theo hướng hợp lệ. F08 liên kết B12, không tạo thêm bản sao.

Trạng thái hoàn thành cũ không làm F01 thành hợp lệ. Cần giữ lịch sử và công việc xử lý mới theo quy ước đội. Cũng không coi mọi ý kiến mới là lỗi để đưa vào phạm vi không có quyết định.

### Bài tập 2

Quan sát là sau đổi cấp, báo cáo lấy lần giao gần nhất nên thiếu một phần chờ. Căn cứ là chỉ số phải tính từ giao lần đầu đến bắt đầu thực tế. Theo dữ kiện F03, lịch sử đầu vẫn được giữ, nên chưa có căn cứ nói cơ sở dữ liệu xóa lịch sử.

Cần kiểm tra nguồn và cách chọn sự kiện hoặc trường mà báo cáo đang dùng, rồi sửa phép đối chiếu trong N02 và các phần bị ảnh hưởng. Không tự làm lại mọi báo cáo, không xóa quá khứ để cho hai nguồn cùng sai. N03 báo cáo tháng là nhu cầu khác, được giữ và phân tích riêng dù có thể dùng chung nguồn.

### Bài tập 3

Một bảng phù hợp gần với mục 11: thêm N01/N02 và hành động OP01, đổi B11 thành việc làm rõ theo vai trò, bổ sung phụ thuộc cho B10, tạo ứng viên N03, liên kết F08 vào B12, giữ điều kiện trước B13 và xem B14 theo giá trị. F06 được lưu cùng mục tiêu; F07 có lý do không nhận cách làm.

Bảng chỉ là đề xuất thứ tự/phạm vi xem xét, chưa là cam kết nhịp kế tiếp. Cần người có quyền ưu tiên, đội thực hiện và các chủ sở hữu liên quan xác nhận tác động, công sức, nguồn lực, phụ thuộc, nghĩa vụ đã có và điều kiện chấp nhận. Một lỗi cần xử lý có thể làm phải thay việc khác; không tự tăng tổng việc mà giữ mọi mốc như cũ.

### Bài tập 4

20 triệu thiếu chứng từ: trả lại trước chọn/tạo cấp, chưa tạo giám đốc. Số có phần thập phân dương: từ chối vì không nguyên, không làm tròn và không chọn cấp. Đúng 20 triệu đủ chứng từ: chọn giám đốc. Giữ mã phiếu/lần gửi, đầu vào, phiên bản, trạng thái và dấu vết đủ để kiểm tra trình tự.

Sau thông báo sửa, bản mới đang chờ kiểm chứng; giữ kết quả thất bại cũ. Cần chạy lại các ca liên quan, xem tác động đến bảng quyết định, luồng trả lại, gửi lại, dữ liệu lịch sử, quyền hoặc điểm nối theo phạm vi thật. Chọn đúng cấp chưa tự là đã phê duyệt đúng quyền; không mở rộng kết luận quá bộ kiểm tra.

### Bài tập 5

K01–K04 là bốn phiếu đủ điều kiện đã giao. K02 sai cấp ở lần đầu, nên tỷ lệ **1/4 = 25%**. Sửa sang giám đốc không xóa lỗi.

K01 chờ 10 phút; K02 chờ 25 phút từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**. K03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi chờ **50 phút**. K04 là một phiếu đã bắt đầu nhưng thiếu mốc, không coi chưa bắt đầu hoặc gán 0. K05 là một lỗi giao phiếu thiếu chứng từ, báo riêng; K06 chưa hợp lệ và chưa giao.

Nếu lấy 09:15 của K02, chỉ tính 15 phút thay vì 25; trung bình hai phiếu thành 12,5 thay vì 17,5. Mất mười phút trước sửa không phải cải thiện vận hành. Đây là kiểm tra công thức, không phải kết quả bản sửa.

Có thể hỏi nguồn nào tạo cấp đầu K02 và phiên bản danh mục/quy tắc nào được dùng; cần dữ liệu và lịch sử để xác định. Có thể hỏi K03 có người nhận, tải và độ phức tạp ra sao; cần quan sát, trao đổi và dữ liệu công việc. Chưa đủ để kết luận lỗi do một vai trò hoặc thông báo thiếu. Mẫu cũng không chứng minh lợi ích năm hoặc hiệu quả đầu tư.

### Bài tập 6

Hoạt động cần hiểu người gửi muốn biết trạng thái để làm gì tiếp, người duyệt bị gián đoạn ở tình huống nào, cách tra cơ bản có đáp ứng không và lựa chọn nhận nào hợp lý. Có thể dùng nhiệm vụ thực, quan sát, phỏng vấn và bản mẫu đủ rõ theo từng vai trò. Ghi người tham gia, tình huống, phản hồi và giới hạn của mẫu.

Đầu ra có thể là thiết kế được đề nghị, câu hỏi còn lại và quyết định thử thêm, xây hoặc không làm. F06 chỉ nói trạng thái cơ bản có ích với nhóm đã phản hồi, chưa chứng minh hiệu quả của một cách thông báo khác. Không suy từ đó ra tần suất chung hoặc SLA 15 phút.

### Bài tập 7

Cần chủ dữ liệu/chủ quy trình xác nhận người nhận, thời điểm hiệu lực và quyền; thực hiện cập nhật theo cơ chế được phép, đối chiếu các phiếu chịu tác động và lịch sử. Ai có quyền chuyển hồ sơ đang chờ cần được xác nhận riêng, không tự chuyển hoặc duyệt thay.

Điều tra danh mục có cơ chế cập nhật và hướng dẫn đủ chưa, ai được giao trách nhiệm, dữ liệu tới lúc nào và có lỗi thực hiện không. Nếu chỉ thiếu phân công, hành động tổ chức/vận hành có thể phù hợp hơn một tính năng mới. Nếu cơ chế không đáp ứng nhu cầu được xác nhận, tạo hạng mục sản phẩm có bằng chứng và tiêu chí.

Kiểm tra người nhận mới trên các trường hợp dưới/từ 20 triệu, quyền, dữ liệu và phần bị ảnh hưởng theo phạm vi. Giữ ngưỡng, quy tắc và lịch sử cũ; không xóa cấp đầu của phiếu quá khứ để báo cáo trông đúng theo danh mục mới.

### Bài tập 8

Một đoạn phù hợp:

> Đề nghị ưu tiên xử lý N01 về chứng từ trước tạo cấp và N02 về mốc giao đầu; các phản hồi đã có bằng chứng hành vi sai được liên kết INC-01. OP01 cần xác nhận cập nhật danh mục và phiếu chịu tác động. B11 chuyển sang kiểm chứng cách cập nhật theo vai trò; F08 được gắn B12, không tạo bản sao. Chưa cam kết toàn bộ phạm vi mới khi thiếu ước lượng và nguồn lực. Mở rộng B13 cần kiểm tra lại kiểm soát, dữ liệu, quyền và sẵn sàng phạm vi mới. Các bản sửa vẫn chờ bằng chứng đạt, không được coi đã giải quyết chỉ từ đề nghị này.

## 17. Những lỗi làm backlog thay đổi nhưng không học được

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Sao nguyên mỗi góp ý thành một story | Backlog trùng, khóa cách làm chưa được hiểu | Làm rõ nhu cầu, bằng chứng và hạng mục đã có |
| Chỉ nghe người nói gần nhất hoặc đông nhất | Bỏ vai trò ít người nhưng chịu kiểm soát quan trọng | Xét phạm vi, tác động, quyền và dữ liệu theo nhóm |
| Từ chối lỗi vì phiên bản đã hoàn thành | Hành vi sai tiếp tục tồn tại | Giữ lịch sử, ghi phát hiện và xử lý tác động hiện tại |
| Gọi mọi phản hồi là lỗi | Nhu cầu mới vào phạm vi không có đánh đổi | Phân biệt căn cứ hiện hành và mong muốn mới |
| Xóa phản hồi khi quyết định không làm | Mất lý do và khó trả lời về sau | Lưu quyết định cùng nhu cầu và lý do |
| Gộp mọi việc báo cáo thành một mục lớn | Lỗi và nhu cầu mới che nhau | Tách kết quả, chia sẻ task nếu phù hợp và giữ truy vết |
| Lời hứa sửa được coi là đã sửa đạt | Đóng Gap trước bằng chứng | Ghi phiên bản chờ kiểm chứng, chạy lại đúng ca |
| Đổi chỉ số hoặc xóa lịch sử để số đẹp hơn | Không còn đo cùng một kết quả | Giữ định nghĩa, nguồn và lịch sử; công khai thay đổi |
| Tự thêm việc mà không bỏ/đổi kế hoạch | Cam kết vượt nguồn lực | Xem lại phạm vi, phụ thuộc và năng lực với đúng người |
| Dùng tổng điểm để bỏ kiểm soát | Nhanh hơn nhưng sai nghiệp vụ | Giữ điều kiện bắt buộc trước các đánh đổi tiện ích |

## 18. Mẫu giữ vòng phản hồi có thể kiểm tra lại

Một hồ sơ gọn có thể giữ các liên kết sau:

| Trường | Nội dung |
|---|---|
| Phản hồi | Mã, vai trò, bối cảnh, phiên bản, quan sát và đề nghị |
| Bằng chứng | Mã phiếu, dữ liệu, ca tái hiện, hiện vật và giới hạn |
| Nhu cầu và mục tiêu | Công việc hoặc kết quả cần thay, điều kiện không được đánh đổi |
| Phân loại | Lỗi, mơ hồ, nhu cầu mới, sử dụng, dữ liệu/vận hành, tích cực hoặc thiếu thông tin |
| Quyết định | Sửa, khám phá, liên kết, tách, gộp, hoãn, không làm; lý do và người có quyền |
| Hạng mục | Mã backlog hoặc hành động vận hành, phạm vi, tiêu chí, phụ thuộc và phần còn thiếu |
| Kế hoạch | Tác động tới việc đang làm, nguồn lực, nghĩa vụ và mốc cần xác nhận |
| Kiểm chứng | Phiên bản thay đổi, ca chạy lại, kết quả, Gap còn lại và điều kiện dùng |
| Khép vòng | Nội dung cần thông tin, trạng thái quyết định và phần chưa cam kết |
| Theo dõi | Chỉ số, nguồn, tập đối tượng, kỳ xem và giả thuyết cần kiểm tra tiếp |

Không phải mỗi trường cần một tài liệu riêng. Điều cần là người khác tra được đường đi từ một phản hồi đến quyết định và bằng chứng khắc phục hoặc lý do không thực hiện. Giữ dấu vết cũng giúp phân biệt đóng vì trùng, vì không làm và vì đã kiểm chứng đạt.

Điều chỉnh backlog từ phản hồi là một hoạt động phân tích liên tục: hiểu điều đã xảy ra, làm rõ điều cần thay, chọn việc đáng làm theo thẩm quyền và kiểm chứng kết quả. Khi các liên kết này rõ, đội có thể học từ phần đã hoàn thành mà vẫn giữ đúng nghiệp vụ, chất lượng dữ liệu và mục tiêu sản phẩm.
