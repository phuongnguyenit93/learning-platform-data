# Tiếp nhận yêu cầu sửa kết quả đã phát hành với lý do và bằng chứng

> **Trọng tâm:** Tiếp nhận phải tạo được một yêu cầu có thể truy vết: ai nêu vấn đề, đề nghị xem xét bản nào, vì sao, dựa vào nguồn nào và ai chịu trách nhiệm xem xét tiếp. Tiếp nhận thành công không đồng nghĩa với kết luận kết quả sai, cho phép sửa nội dung hay phát hành bản thay thế.
>
> Toàn bộ mã, tổ chức, thời điểm và số tiền trong bài là giả lập. Bài chỉ phân tích vận hành hồ sơ, phân quyền, bàn giao và kiểm soát thay đổi. Việc đánh giá chuyên môn thuộc người có thẩm quyền và được coi là một bước xử lý độc lập, không mô tả cách đánh giá, chẩn đoán hoặc điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng kết quả đã phát hành và phiên bản mà người yêu cầu đang phản ánh, không chọn theo tên người bệnh hoặc ngày hẹn đơn thuần.
2. Thiết kế bộ thông tin đầu vào gồm danh tính, tư cách yêu cầu, lý do, phạm vi và danh mục bằng chứng.
3. Phân biệt việc thiếu dữ kiện, chưa xác minh nguồn, gửi trùng và có phiên bản mới trong lúc tiếp nhận.
4. Đề xuất điều kiện chuyển một yêu cầu sang hàng đợi xem xét, đồng thời chứng minh bản đã phát hành và các khoản viện phí chưa bị tự động thay đổi.

## 1. Bối cảnh và ranh giới của khâu tiếp nhận

Trong chương **Điều chỉnh kết quả**, bài này dừng ở đầu ra “đã bàn giao yêu cầu đủ điều kiện tiếp nhận cho đơn vị chịu trách nhiệm”. Các bước đánh giá tính đúng sai, quyết định có điều chỉnh, phê duyệt, ký, phát hành, thông báo bản thay thế và xác nhận bên nhận sử dụng bản mới là các công việc tiếp theo. Chúng có thể được dẫn chiếu trong hồ sơ nhưng không được gộp vào nút “Tiếp nhận”.

Đây là phân tích nghiệp vụ của `BUSINESS_DOMAIN_HEALTHCARE`: kết quả nằm trong chuỗi đặt lịch, tiếp nhận, quản lý lượt, chỉ định dịch vụ, trả kết quả và đối chiếu viện phí. Không cần trình bày lại các kỹ thuật BA căn bản; trọng tâm là các ràng buộc vận hành đặc thù khi một tài liệu đã ra khỏi khâu soạn thảo.

### Vì sao cần một hồ sơ yêu cầu riêng?

Một bản phát hành có thể đã được tải về, in ra hoặc cung cấp cho một bên được phép nhận. Nếu nhân viên sửa ngay khi nghe phản ánh, hệ thống không còn trả lời chắc chắn được các câu hỏi:

- Người phản ánh đã nhìn thấy phiên bản nào?
- Ai đã xác nhận lỗi, hay mới chỉ có một nhận định của người gửi?
- Bản nào từng được cấp cho từng bên nhận?
- Một tệp gửi bổ sung có thay thế tệp trước đó hay chỉ bổ sung thông tin?
- Việc sửa có được phê duyệt theo đúng thẩm quyền không?

Hồ sơ yêu cầu là nơi quản lý quá trình làm rõ các câu hỏi đó. Nó không phải một bản kết quả mới và cũng không phải một lệnh cập nhật trực tiếp bản cũ.

## 2. Nhận diện đúng đối tượng trước khi ghi lý do sửa

### 2.1. Các đối tượng không được dùng thay cho nhau

| Đối tượng | Trả lời câu hỏi | Ví dụ giả lập | Giới hạn trong tiếp nhận |
|---|---|---|---|
| Hồ sơ người bệnh | Thông tin đang thuộc hồ sơ định danh nào? | `NB-410` | Một hồ sơ có thể liên quan nhiều lịch hẹn, lượt và kết quả |
| Lịch hẹn | Nguồn đặt chỗ, thời điểm hẹn nào? | `HEN-208` | Hẹn không chứng minh đã có lượt thực tế; hai hẹn trùng không tự tạo hai kết quả |
| Lượt khám/lượt phục vụ | Ngữ cảnh tiếp nhận thực tế nào? | `LUOT-332` | Một lượt có thể có nhiều chỉ định và nhiều kết quả |
| Chỉ định dịch vụ | Dịch vụ nào được yêu cầu trong lượt? | `CD-507` | Mã chỉ định không thay cho mã hoặc phiên bản kết quả |
| Kết quả | Tài liệu hoặc tập dữ liệu được quản lý độc lập nào? | `KQ-912` | Cần thêm thông tin phiên bản và trạng thái phát hành |
| Phiên bản đã phát hành | Bản cụ thể đã được đưa ra sử dụng nào? | `KQ-912/v1` | Là đích phản ánh ban đầu; không tự đổi thành bản mới nhất |
| Bản cung cấp cho bên nhận | Lần giao bản nào, qua kênh nào? | `GIAO-144` trỏ tới `KQ-912/v1` | Bản in và tệp tải về cần truy về cùng bản phát hành, không chỉ cùng tên tệp |
| Yêu cầu sửa | Ai yêu cầu xem xét điều gì? | `YCS-061` | Có vòng đời riêng, không mang trạng thái chuyên môn thay cho kết quả |

Đơn vị áp dụng có thể có cấu trúc dữ liệu khác, nhưng cần giữ khả năng đi từ yêu cầu đến đúng kết quả và đúng bản đã phát hành. Không bắt buộc mọi kết quả phải có lịch hẹn. Trường hợp không phát sinh lịch hẹn phải được ghi là “không áp dụng” theo mô hình nghiệp vụ, không dựng một lịch giả để lấp trường trống.

### 2.2. Giữ cả định danh nguồn và liên kết hiện tại

Giả sử `NB-410` đã được gộp vào hồ sơ `NB-105` qua một quy trình khác có phê duyệt và lưu vết. Tài liệu cũ có thể vẫn thể hiện mã nguồn `NB-410`. Khi tiếp nhận, cần ghi:

- Mã hồ sơ thể hiện trên tài liệu người yêu cầu đang cầm.
- Liên kết từ bản phát hành về hồ sơ tại thời điểm phát hành.
- Hồ sơ hiện hành và tham chiếu giao dịch gộp đã được chấp thuận, nếu có.

Không sửa dấu vết lịch sử thành mã mới cho “đẹp dữ liệu”; cũng không tự gộp hồ sơ chỉ vì người yêu cầu nói hai hồ sơ là một. Nếu liên kết chưa rõ, chuyển làm rõ định danh trước khi chuyển hồ sơ cho đơn vị xem xét. Trong thời gian đó, thông tin không được lộ cho người chưa đủ quyền.

Một phản ánh về hai lịch hẹn trùng chỉ cần được dẫn sang quy trình lịch hẹn nếu chưa có vấn đề với bản kết quả. Một yêu cầu hoàn tiền sau hủy dịch vụ thuộc hồ sơ tài chính riêng. Có thể liên kết các hồ sơ liên quan nhưng không dùng chúng thay cho yêu cầu sửa kết quả.

## 3. Điểm vào: ghi nhận được phản ánh nhưng không làm lộ kết quả

### 3.1. Kênh tiếp nhận và danh tính

Các kênh hợp lệ do cơ sở quy định, chẳng hạn cổng người dùng đã xác thực, quầy tiếp nhận được phân quyền hoặc kênh nội bộ của đơn vị phát hành. Mỗi kênh cần xác định được:

- Ai thực sự gửi, ai là người được đại diện và ai là nhân viên nhập hộ.
- Danh tính đã được xác minh bằng quy trình nào, vào thời điểm nào và có hiệu lực trong phạm vi nào.
- Người gửi được phép gửi yêu cầu, xem tiến độ, xem tệp hay nhận kết quả đến đâu.
- Kênh phản hồi nào đã được xác minh; thay đổi địa chỉ liên hệ phải đi qua kiểm soát tương ứng.

Nhân viên có thể nhập hộ lời phản ánh nhưng phải giữ tách biệt `người yêu cầu` và `người ghi nhận`. Quyền nhập phiếu không tự mang theo quyền duyệt sửa. Người được đại diện cũng không mặc nhiên cho phép bên đại diện nhận mọi tài liệu trong hồ sơ.

### 3.2. Trường hợp chưa đủ tư cách truy cập

Nếu người gửi chưa xác minh danh tính hoặc chưa chứng minh được tư cách đại diện, hệ thống có thể tạo một phản ánh đầu vào giới hạn theo chính sách. Phiếu này chỉ chứa dữ kiện tối thiểu để hướng dẫn xác minh và được bảo vệ như dữ liệu nhạy cảm. Không tìm rồi trả lại tên người bệnh, số lượt hay xác nhận “kết quả đó có tồn tại” cho người chưa đủ quyền.

Cần phân biệt hai mức:

- **Ghi nhận đầu vào:** Lưu việc có người liên hệ và nội dung họ tự cung cấp, trong phạm vi được phép.
- **Chấp nhận vào hồ sơ sửa kết quả:** Đã xác minh tư cách, định vị đối tượng và có đủ dữ kiện để bàn giao có kiểm soát.

Mức đầu không thể được dùng như một đường vòng để xem thông tin của người khác. Khi cần làm rõ, thông báo chỉ nêu bước xác minh tiếp theo; không kèm tài liệu hoặc dữ kiện nội bộ đã tra cứu.

### 3.3. Quyền yêu cầu và quyền chỉnh sửa là hai quyền khác nhau

Người bệnh có thể nêu điều họ cho rằng chưa đúng mà không cần biết tên trường dữ liệu hay mã lỗi nội bộ. Nhân viên tiếp nhận giúp diễn đạt rõ phạm vi, không sửa lời người yêu cầu thành một kết luận đã được cơ sở xác nhận. Đặc biệt, nút gửi yêu cầu không được làm xuất hiện một kết quả mới trên cổng trả kết quả.

## 4. Bộ dữ liệu tối thiểu của yêu cầu

Mỗi yêu cầu nên có một đơn vị xem xét rõ ràng. Trong mô hình minh họa của bài, một yêu cầu có một kết quả đích và một phiên bản đích. Nếu sản phẩm cho phép nhiều kết quả trong cùng một yêu cầu, phải có từng dòng yêu cầu với đích, lý do và trạng thái riêng; không để một lý do chung dẫn đến sửa hàng loạt tài liệu.

| Nhóm dữ liệu | Nội dung cần ghi | Cách kiểm soát |
|---|---|---|
| Nhận dạng yêu cầu | Mã yêu cầu, kênh, thời điểm hệ thống nhận, mã tương quan lần gửi | Mã do hệ thống cấp, không dùng tên người bệnh làm mã |
| Người yêu cầu | Định danh đã xác thực, vai trò, phạm vi đại diện nếu có | Lưu tham chiếu xác minh; không đính kèm giấy tờ dư thừa vào mọi phiếu |
| Người nhập hộ | Nhân viên, đơn vị, thời điểm ghi nhận, nguồn lời phản ánh | Phân biệt với người yêu cầu và người duyệt |
| Đối tượng đích | Mã kết quả, phiên bản phản ánh, đơn vị phát hành, hồ sơ liên quan | Đối chiếu từ nguồn quản lý bản phát hành, không chỉ từ tên tệp |
| Ngữ cảnh nguồn | Lượt, chỉ định và lịch hẹn nếu có | Giữ rõ quan hệ; không tự suy từ một mã sang mọi kết quả trong lượt |
| Trạng thái quan sát | Trạng thái và thời điểm phát hành tại lúc tra cứu, phiên bản hiện hành tại lúc tiếp nhận | Là ảnh chụp ngữ cảnh để phát hiện thay đổi, không phải quyền khóa sửa kết quả |
| Lý do | Nhóm lý do, lời phản ánh, vị trí nội dung bị phản ánh, đề nghị làm rõ | Tách “người gửi cho rằng” khỏi “đã được xác minh” |
| Bằng chứng | Mã tệp/tài liệu, nguồn, phiên bản nếu có, liên hệ với lý do, trạng thái kiểm tra | Không dùng một ô tải tệp chung không rõ tệp chứng minh điều gì |
| Phạm vi tác động được phản ánh | Đã có bản in/tải xuống hay đã chuyển cho bên nhận nào theo lời người gửi | Ghi nguồn thông tin và trạng thái xác minh; không cho người gửi xem danh sách bên nhận nội bộ |
| Mức cần chú ý | Dấu hiệu cần chuyển đầu mối ưu tiên theo quy trình của cơ sở | Lưu người gắn cờ và lý do; nhân viên tiếp nhận không kết luận mức ảnh hưởng chuyên môn |
| Phân công | Đơn vị sở hữu, người/nhóm nhận bàn giao, mốc theo dõi nội bộ | Có xác nhận đã nhận; tránh phiếu chỉ nằm trong hàng đợi không người phụ trách |
| Theo dõi | Trạng thái yêu cầu, việc đang thiếu, lần nhắc, liên kết yêu cầu trùng/liên quan | Không ghi đè lịch sử lý do hoặc lịch sử bàn giao |

Các trường bắt buộc phải gắn với thời điểm chuyển trạng thái. Ví dụ, phản ánh đầu vào có thể chưa biết mã phiên bản; nhưng trước khi trở thành yêu cầu sẵn sàng xem xét phải định vị được bản người gửi phản ánh hoặc ghi nhận rõ cách đơn vị sở hữu sẽ đối chiếu trong nhánh ngoại lệ được cho phép. Không ép người bệnh tự tra cứu mã kỹ thuật rồi mới cho phản ánh.

## 5. Ghi lý do theo cấu trúc, không biến thành kết luận

### 5.1. Bốn thành phần của một lý do đủ rõ

1. **Điểm bị phản ánh:** Trường, mục hoặc phần hiển thị nào, trên bản nào.
2. **Điều đang quan sát:** Người gửi nhìn thấy gì; chỉ trích phần cần thiết, tránh chép toàn bộ nội dung kết quả vào ô tự do.
3. **Căn cứ so sánh:** Tài liệu nguồn, bản phát hành hay dữ kiện nào khiến người gửi muốn làm rõ.
4. **Đề nghị xem xét:** Đính chính một nhãn, kiểm tra liên kết hồ sơ hoặc chuyển đánh giá theo thẩm quyền. Đây là mong muốn, chưa phải nội dung sửa đã được duyệt.

Ví dụ phù hợp:

> “Trên `KQ-912/v1`, nhãn đơn vị phát hành ở phần đầu hiển thị ‘Bộ phận A-A’. Đề nghị đối chiếu với xác nhận đơn vị `XN-DV-014/v2` đang ghi ‘Bộ phận A’. Tôi đề nghị kiểm tra nhãn hiển thị; chưa có kết luận về nguyên nhân.”

Ví dụ chưa đủ:

> “Kết quả sai, sửa ngay giúp tôi.”

Với ví dụ chưa đủ, nhân viên hỏi rõ tài liệu nào và vị trí nào, không tự điền một lỗi có vẻ hợp lý để hoàn tất biểu mẫu.

### 5.2. Nhóm lý do gợi ý cho tiếp nhận

| Nhóm lý do nội bộ | Điều cần làm rõ lúc tiếp nhận | Điều không được tự quyết |
|---|---|---|
| Hiển thị hoặc chép thông tin hành chính | Nhãn nào, bản nào, nguồn đối chiếu nào | Cho rằng sửa hành chính không cần kiểm soát vì “không quan trọng” |
| Nghi ngờ gắn nhầm hồ sơ/lượt/chỉ định | Các mã nguồn và chỗ không khớp được phản ánh | Chuyển kết quả sang hồ sơ khác hay gộp hồ sơ ngay |
| Chênh lệch giữa bản cung cấp và nguồn quản lý | Mã lần cung cấp, thời điểm, phiên bản, phần khác biệt | Lấy bản đang hiển thị mới nhất để phủ nhận người gửi đã thấy bản cũ |
| Đề nghị bổ sung thông tin | Nội dung đề nghị, nguồn và phạm vi cần xem xét | Gọi mọi bổ sung là sửa lỗi hoặc tự chèn vào bản đã phát hành |
| Phản ánh về nội dung cần thẩm quyền chuyên môn | Nhận dạng bản, lời phản ánh và đầu mối có quyền xem xét | Diễn giải đúng sai, hướng dẫn chuyên môn hoặc tự xác nhận phải sửa |
| Chưa phân loại được | Giữ lời phản ánh và câu hỏi còn thiếu | Chọn một nhóm bất kỳ để qua điều kiện bắt buộc |

Nhóm lý do là công cụ định tuyến, không phải bản án về lỗi của nhân viên hay đơn vị. Một yêu cầu có thể đổi nhóm sau khi làm rõ, nhưng cần lưu nhóm ban đầu, nhóm mới, ai đổi và vì sao.

## 6. Bằng chứng: đủ để truy xuất và đối chiếu, không thu gom toàn bộ hồ sơ

### 6.1. Phân biệt ba mức xác nhận

- **Đã nhận tệp:** Hệ thống đã lưu được một đối tượng có mã tham chiếu; chưa khẳng định tệp đọc được, đúng người hay đúng bản.
- **Đủ điều kiện sử dụng trong hồ sơ xem xét:** Đã qua kiểm tra tệp an toàn, có quyền truy cập và đủ thông tin nguồn để người được giao mở đối chiếu trong phạm vi công việc.
- **Được người có thẩm quyền chấp nhận làm căn cứ:** Là kết quả của bước xem xét tiếp theo. Khâu tiếp nhận không tự gán mức này.

Một bản quét có thể rõ hình nhưng sai phiên bản. Một tệp có chữ ký hợp lệ theo công cụ vẫn chưa chứng minh mọi nội dung phản ánh là đúng. Một lời trình bày không có tệp đi kèm vẫn có thể là phản ánh hợp lệ, cần đầu mối tìm nguồn hoặc làm rõ thay vì đóng phiếu máy móc.

### 6.2. Danh mục bằng chứng mẫu

| Mã | Loại nguồn | Đích liên quan | Ý nghĩa trong yêu cầu | Trạng thái tại tiếp nhận |
|---|---|---|---|---|
| `BC-071` | Bản người gửi đã nhận, dẫn về `GIAO-144` | `KQ-912/v1` | Cho biết nhãn mà người gửi đang phản ánh | Đã đối chiếu đúng bản phát hành |
| `BC-072` | Xác nhận đơn vị `XN-DV-014/v2` | Mục nhãn đơn vị | Nguồn được đề nghị dùng để so sánh | Đã định vị nguồn, chờ đơn vị sở hữu đánh giá |
| `BC-073` | Lời bổ sung của người yêu cầu | `YCS-061` | Nêu rõ chỉ phản ánh nhãn ở phần đầu | Đã ghi nhận, chưa phải quyết định điều chỉnh |

Danh mục nên lưu tác giả hoặc đơn vị nguồn nếu biết, thời điểm tạo tại nguồn nếu có, thời điểm nhận, người cung cấp, loại tệp, mã kho lưu, mức hạn chế truy cập và trạng thái kiểm tra. Thời điểm nhận tệp không được thay cho thời điểm tài liệu được tạo. Không bịa dữ kiện nguồn khi chưa biết; dùng giá trị “chưa xác minh” kèm việc cần làm.

HL7 FHIR R4 `DocumentReference` mô tả cách quản lý metadata để tham chiếu tài liệu; tham chiếu tài liệu và bản thân tài liệu là hai đối tượng cần phân biệt về nguồn gốc. Bài vận dụng ý tưởng đó cho danh mục bằng chứng, không coi chỉ một đường dẫn là đủ để chứng minh nguồn và phiên bản. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

### 6.3. Kiểm soát tệp, nguồn và truy cập

- Tệp đầu vào phải đi qua kiểm tra an toàn theo hạ tầng được phê duyệt. Tệp đang cách ly chỉ có metadata tối thiểu; không yêu cầu nhân viên tải về máy cá nhân để mở thử.
- Nếu dùng liên kết kho tài liệu, liên kết phải chỉ tới tài liệu có định danh ổn định và phiên bản cần đối chiếu. Không chỉ trỏ tới trang “bản mới nhất” có thể thay đổi sau đó.
- Tệp gửi bổ sung tạo mục bằng chứng mới hoặc phiên bản bằng chứng mới có liên kết. Không thay nội dung của `BC-071` mà vẫn giữ nguyên định danh như thể chưa có gì xảy ra.
- Bảo vệ cả bản gốc và bản đã che thông tin. Nếu người xem chỉ cần bản che, lưu quan hệ giữa hai bản và chỉ cấp bản gốc cho vai trò cần thiết.
- Không sao chép toàn bộ hồ sơ, giấy tờ định danh hoặc nội dung người khác vào phiếu khi một phần trích dẫn có kiểm soát đã đủ. Thời hạn lưu và việc hủy theo chính sách đã được xác nhận của cơ sở và yêu cầu áp dụng, không tự đặt một thời hạn pháp lý chung.
- Lịch sử truy cập tệp không đồng nghĩa với lịch sử tạo ra tài liệu. Cần quản lý cả hai câu hỏi “ai đã mở?” và “tài liệu này đến từ đâu?”.

FHIR R4 phân biệt `Provenance`, ghi ngữ cảnh tạo hoặc thay đổi một phiên bản tài nguyên, với `AuditEvent`, dùng cho nhật ký sự kiện liên quan bảo mật và truy cập. Vận dụng trong tiếp nhận: danh mục nguồn gốc bằng chứng không thay thế nhật ký xem tệp, và nhật ký xem tệp cũng không chứng minh nội dung tệp đúng. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 7. Phân quyền và trách nhiệm bàn giao

| Vai trò minh họa | Được làm trong phạm vi được cấp | Không mặc nhiên được làm |
|---|---|---|
| Người yêu cầu đã xác thực | Nêu lý do, cung cấp bằng chứng, xem phản hồi được phép của yêu cầu của mình | Xem hồ sơ người khác, xem nhận xét nội bộ hay sửa kết quả |
| Nhân viên tiếp nhận | Tra cứu trong phạm vi nhiệm vụ, nhập phản ánh, đối chiếu mã bản, yêu cầu bổ sung, phân tuyến | Kết luận chuyên môn, duyệt nội dung sửa hoặc phát hành lại |
| Đầu mối đơn vị sở hữu kết quả | Xác nhận nhận bàn giao, làm rõ phạm vi, giao người có thẩm quyền xem xét | Nhận quyền ngoài phạm vi đơn vị chỉ vì có tên trong email |
| Người được giao xem xét | Truy cập bằng chứng liên quan theo quyền, ghi kết luận ở bước sau | Sửa xóa lời phản ánh ban đầu hoặc tự xóa nhật ký |
| Quản lý hồ sơ/kiểm soát truy cập | Xử lý làm rõ liên kết và quyền theo quy trình | Tự duyệt thay đổi nội dung ngoài thẩm quyền |
| Bộ phận viện phí/bảo hiểm | Nhận thông tin tác động tài chính tối thiểu khi có việc được phân công | Xem toàn bộ nội dung kết quả hoặc hoàn tiền chỉ dựa vào trạng thái tiếp nhận |
| Quản trị kỹ thuật | Hỗ trợ vận hành bằng quyền kỹ thuật có kiểm soát | Suy ra quyền phê duyệt nghiệp vụ từ quyền quản trị hệ thống |

Hệ thống phải kiểm tra quyền ở thời điểm thao tác, không chỉ lúc mở màn hình. Nếu quyền đại diện hết hiệu lực trong khi chờ làm rõ, lần bổ sung sau phải kiểm tra lại. Yêu cầu có thể tiếp tục được cơ sở xử lý nội bộ theo căn cứ phù hợp, nhưng người gửi không vì đã có mã phiếu mà tiếp tục xem được dữ liệu sau khi hết quyền.

Khi nhận thấy dấu hiệu có thể ảnh hưởng việc sử dụng bản đã phát hành, nhân viên tiếp nhận gắn cờ và báo đầu mối được cơ sở chỉ định theo quy trình ưu tiên. Cờ này không tự làm bản phát hành mất hiệu lực, không tự đổi trạng thái bản và không thay cho quyết định chuyên môn. Cách hạn chế sử dụng hoặc thông báo khẩn, nếu cần, phải theo thẩm quyền và quy trình riêng đã được xác nhận.

## 8. Vòng đời yêu cầu tách biệt với vòng đời kết quả

### 8.1. Các trạng thái nội bộ minh họa

Những mã dưới đây là mô hình học tập, không phải bộ mã FHIR hay quy định chung cho mọi cơ sở.

| Trạng thái yêu cầu | Ý nghĩa | Điều kiện ra khỏi trạng thái |
|---|---|---|
| `RECORDED` | Đã ghi nhận đầu vào với mã và thời điểm | Kiểm tra tư cách, phạm vi, đối tượng và dữ kiện |
| `PENDING_VERIFICATION` | Chưa xác minh đủ danh tính, đại diện hoặc liên kết | Có kết quả xác minh hợp lệ hoặc quyết định xử lý có lý do |
| `NEEDS_INFORMATION` | Thiếu dữ kiện để hiểu và chuyển đúng yêu cầu | Được bổ sung hoặc có quyết định xử lý theo quy trình |
| `READY_FOR_REVIEW` | Đủ dữ kiện tiếp nhận và đã xác định đơn vị sở hữu | Bàn giao đến đúng hàng đợi, nhận xác nhận |
| `HANDED_OVER` | Đơn vị sở hữu đã nhận trách nhiệm xem xét | Theo dõi trong giai đoạn xử lý tiếp theo |
| `CLOSED_DUPLICATE` | Đầu vào trùng được liên kết vào yêu cầu chính | Giữ lịch sử, bằng chứng mới và phản hồi phù hợp quyền |
| `CLOSED_WITHDRAWN` | Người có quyền rút đề nghị, được ghi nhận theo quy trình | Không xóa lịch sử; việc theo dõi nội bộ nếu còn cần được quản lý riêng |
| `CLOSED_NOT_ACCEPTED` | Có quyết định không tiếp nhận vào tuyến này và lý do | Thông báo phù hợp, lưu đường dẫn xử lý khác nếu có |

Thiếu tệp không tự động dẫn đến `CLOSED_NOT_ACCEPTED`. Cơ sở cần định nghĩa rõ khi nào có thể tiếp tục từ phản ánh của người gửi, khi nào phải làm rõ và ai có quyền đóng phiếu. Hạn nội bộ, số lần liên hệ và cách mở lại phiếu phải được thiết kế theo chính sách đã được chấp thuận, không được trình bày như yêu cầu pháp lý mặc định.

```mermaid
flowchart TD
    A["Nhận đầu vào và cấp mã"] --> B{"Tư cách và phạm vi đã xác minh?"}
    B -->|Chưa| C["Chờ xác minh với dữ liệu giới hạn"]
    C --> B
    B -->|Đã xác minh| D{"Đúng bản và hiểu rõ lý do?"}
    D -->|Chưa| E["Yêu cầu làm rõ hoặc tìm nguồn theo thẩm quyền"]
    E --> D
    D -->|Đủ| F{"Có đầu vào trùng cần liên kết?"}
    F -->|Có| G["Liên kết phiếu chính và giữ bằng chứng mới"]
    F -->|Không| H{"Phiên bản hiện hành đã thay đổi?"}
    H -->|Có| I["Giữ bản phản ánh và đánh dấu cần đối chiếu phiên bản"]
    H -->|Không| J["Kiểm tra bằng chứng và đơn vị sở hữu"]
    I --> J
    J --> K["Sẵn sàng xem xét"]
    K --> L["Đơn vị sở hữu xác nhận nhận bàn giao"]
    L --> M["Kết thúc phạm vi tiếp nhận"]
    G --> M
```

Nhánh trùng cần được kiểm tra quyền trước khi liên kết hoặc trả thông tin cho người gửi. Một người không được thấy mã hay nội dung phiếu do người khác gửi nếu chưa có căn cứ truy cập. Hệ thống có thể liên kết nội bộ nhưng chỉ trả lại xác nhận trung tính phù hợp với người đang thao tác.

### 8.2. Không đồng nhất “đã nhận yêu cầu” với “đã điều chỉnh”

Trong FHIR R4, `DiagnosticReport` có trạng thái báo cáo và liên hệ với đối tượng, ngữ cảnh, yêu cầu dịch vụ. Trạng thái đó mô tả báo cáo, không phải tiến độ xử lý một phiếu phản ánh của người dùng. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

Bộ mã trạng thái báo cáo của FHIR R4 phân biệt `final`, `amended`, `corrected` và `appended`. Khái quát ở mức quản lý tài liệu, các mã sau phát hành thể hiện đã có thay đổi hoặc bổ sung, không phải chỉ mới nhận đề nghị. Việc chọn mã phù hợp thuộc thiết kế và quy trình phát hành sau khi đã có quyết định, không được kích hoạt bởi nút tiếp nhận. [HL7 FHIR R4: DiagnosticReportStatus](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html).

Không ánh xạ `READY_FOR_REVIEW` thành `corrected`; không đổi mọi bản đã phát hành về “nháp”; không dùng một trạng thái chung cho yêu cầu, tài liệu nguồn và lần giao bản cho bên nhận.

## 9. Sản phẩm mẫu: tiếp nhận phản ánh nhãn đơn vị trên bản đã phát hành

### 9.1. Dữ kiện ban đầu

Cơ sở giả lập Minh An có hồ sơ sau:

- Hồ sơ người bệnh `NB-410`; lịch hẹn `HEN-208`; lượt đã tiếp nhận `LUOT-332`.
- Chỉ định `CD-507` liên kết với kết quả `KQ-912`.
- `KQ-912/v1` được phát hành lúc 08:40 ngày 15/06/2026, do đơn vị có mã `DV-014` sở hữu.
- Lần giao `GIAO-144` lúc 08:45 dẫn đúng về `KQ-912/v1`; người được phép nhận đã tải bản này.
- Trên phần đầu bản phát hành, nhãn đơn vị hiển thị “Bộ phận A-A”.
- Tài liệu xác nhận đơn vị `XN-DV-014/v2` ghi nhãn “Bộ phận A”. Sự khác biệt này mới là căn cứ người gửi đề nghị đối chiếu, chưa phải kết luận có lỗi.
- Người gửi đã được xác thực là chủ thể có quyền yêu cầu liên quan đến `NB-410` theo cơ chế của cơ sở giả lập.
- Viện phí đã phân bổ cho dịch vụ liên quan: người bệnh chịu **400.000 đồng**, bên bảo hiểm chịu **800.000 đồng**, tổng **1.200.000 đồng**. Đây là dữ kiện sổ phí giả lập đã có trước; bài không đánh giá quyền lợi bảo hiểm hay điều kiện thanh toán thực tế.

Tình huống không chứa dữ liệu chuyên môn, giá trị đo, hướng dẫn thực hiện dịch vụ hay nhận định về sức khỏe. Đối tượng xem xét ở đây chỉ là nhãn hành chính trên một tài liệu đã phát hành.

### 9.2. Tiến trình tiếp nhận và đầu ra kiểm chứng

| Mốc giả lập | Thao tác | Dấu vết cần có |
|---|---|---|
| 09:05 | Người gửi phản ánh trên kênh đã xác thực | Sự kiện đầu vào, người gửi, kênh, mã tương quan |
| 09:06 | Hệ thống cấp `YCS-061` | Mã phiếu và thời điểm nhận ban đầu, không đổi theo lần bổ sung |
| 09:08 | Nhân viên định vị `GIAO-144` và `KQ-912/v1` | Người tra cứu, bản phản ánh, phiên bản hiện hành đang là `v1` |
| 09:11 | Ghi lý do và đăng ký `BC-071`, `BC-072` | Mỗi bằng chứng có nguồn, phạm vi và trạng thái; không kết luận lỗi |
| 09:13 | Người gửi làm rõ chỉ phản ánh nhãn ở phần đầu | Bổ sung thành `BC-073`, không ghi đè lời ban đầu |
| 09:15 | Đánh dấu đủ điều kiện tiếp nhận, chuyển `DV-014` | Danh mục hồ sơ, lý do định tuyến, việc chưa kết luận |
| 09:18 | Đầu mối `DV-014` xác nhận nhận xem xét | Người/nhóm nhận, thời điểm nhận, bước theo dõi tiếp |

Kết thúc tình huống:

- `YCS-061` ở trạng thái `HANDED_OVER`, chưa có kết luận chấp thuận sửa.
- `KQ-912/v1` vẫn là bản đã phát hành; không có `v2` do riêng thao tác tiếp nhận tạo ra.
- Bản đã giao tại `GIAO-144` vẫn trỏ tới `v1`; không chuyển ngầm sang một tệp khác.
- Hai phần viện phí 400.000 đồng và 800.000 đồng vẫn được giữ nguyên. Không sinh thêm dịch vụ, giao dịch thu hay hoàn tiền từ việc tiếp nhận.
- Đầu mối tiếp theo nhìn thấy điều cần xem xét và nguồn được phép đối chiếu, không phải tự đoán từ một ghi chú “khách yêu cầu sửa”.

### 9.3. Gói bàn giao mẫu

```yaml
request_id: YCS-061
request_state: HANDED_OVER
requester_role: VERIFIED_SUBJECT
entered_by: NV-TN-06
received_at: '2026-06-15T09:06:00+07:00'
subject_at_issue: NB-410
encounter_id: LUOT-332
service_request_id: CD-507
target:
  result_id: KQ-912
  reported_version: v1
  release_id: PH-912-01
  delivery_id: GIAO-144
  current_version_at_intake: v1
reason:
  category: ADMINISTRATIVE_LABEL
  affected_location: Nhan don vi o phan dau tai lieu
  assertion_status: CLAIM_RECORDED
  requested_action: De nghi doi chieu nhan don vi
supporting_evidence:
  - id: BC-071
    role: RELEASED_COPY_REFERENCE
    source_ref: GIAO-144
  - id: BC-072
    role: COMPARISON_SOURCE
    source_ref: XN-DV-014/v2
  - id: BC-073
    role: REQUESTER_CLARIFICATION
owner_unit: DV-014
handover:
  accepted_by: DAU-MOI-DV-014
  accepted_at: '2026-06-15T09:18:00+07:00'
review_decision: NOT_YET_MADE
financial_action_from_intake: NONE
```

Đây là cấu trúc nghiệp vụ minh họa, không phải tài nguyên FHIR hoàn chỉnh hay biểu mẫu bắt buộc. Các trường tham chiếu phải được kiểm tra quyền và khả năng truy xuất tại hệ thống thật. Không nhúng tệp hoặc dữ liệu nhạy cảm đầy đủ vào thông báo hàng đợi.

### 9.4. Vì sao chọn thiết kế này và nghiệm thu ra sao?

Ba quyết định sau giúp gói bàn giao thực sự dùng được, không chỉ là một phiếu đã điền đủ ô:

1. **Giữ đích phản ánh và ngữ cảnh hiện hành thành hai trường riêng.** `reported_version: v1` trả lời người gửi đã thấy gì; `current_version_at_intake: v1` trả lời hệ thống đang quản lý bản nào lúc tiếp nhận. Tách hai giá trị giúp giữ đúng lời phản ánh khi sau đó có `v2`, thay vì làm mất lịch sử bằng cách luôn lấy bản mới nhất.
2. **Mỗi bằng chứng có vai trò, còn kết luận là một trường độc lập.** `BC-071` chứng minh bản được cung cấp, `BC-072` là nguồn đề nghị đối chiếu và `BC-073` làm rõ phạm vi. Không mục nào tự biến `CLAIM_RECORDED` thành kết luận nhãn bị sai; vì vậy `review_decision: NOT_YET_MADE` vẫn đúng tại lúc bàn giao.
3. **Bàn giao kết thúc bằng xác nhận trách nhiệm, không kết thúc bằng thông báo đã gửi.** Cặp `accepted_by` và `accepted_at` cho biết ai nhận việc lúc 09:18. `financial_action_from_intake: NONE` giữ luồng hành chính tách khỏi sổ phí; việc kiểm chứng phải đối chiếu cả dữ liệu sổ phí trước và sau, không chỉ tin vào giá trị của trường này.

Bộ tiêu chí chấp nhận cho chính sản phẩm mẫu:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| `MA-01` | Người gửi đủ quyền; `GIAO-144` dẫn tới `KQ-912/v1` | Lưu `YCS-061` | Phiếu giữ đủ kết quả, bản phản ánh và lần giao; lý do là phản ánh nhãn hành chính, chưa có kết luận sửa |
| `MA-02` | Có ba bằng chứng `BC-071` đến `BC-073` | Chuyển cho `DV-014` | Đầu mối được cấp đúng phạm vi xem từng nguồn và trạng thái của nó; không nhận một tệp không rõ xuất xứ |
| `MA-03` | Hàng đợi đã nhận thông báo nhưng đầu mối chưa xác nhận | Kiểm tra trạng thái bàn giao | Phiếu vẫn ở `READY_FOR_REVIEW`; chỉ chuyển `HANDED_OVER` khi có người nhận trách nhiệm, như tại 09:18 |
| `MA-04` | Phí gồm 400.000 đồng người bệnh và 800.000 đồng bảo hiểm | Hoàn tất tiếp nhận | Tổng vẫn là 1.200.000 đồng; không có khoản thu, hoàn hay chuyển nghĩa vụ giữa hai bên do thao tác này |
| `MA-05` | Nhánh ngoại lệ độc lập: `v2` xuất hiện lúc 09:14 theo hồ sơ khác | Chuẩn bị bàn giao `YCS-061` | Giữ đích `v1`, bổ sung sự kiện thấy `v2` và việc cần đối chiếu; chưa tự đóng phiếu, chưa tạo `v3` |

`MA-05` là biến thể của tình huống, không cộng vào tiến trình chính ở mục 9.2. Trong biến thể này, giữ ảnh chụp `current_version_at_intake: v1` tại 09:08 và thêm sự kiện quan sát `v2` lúc 09:14; không sửa lịch sử 09:08 thành như thể `v2` đã tồn tại khi đó. Nếu nguồn `BC-072` chưa truy cập được, ghi rõ việc cần bổ sung, đầu mối và mốc theo dõi; chưa đánh dấu đủ dữ kiện theo tuyến thông thường. Chỉ dùng tuyến ngoại lệ khi cơ sở đã xác định rõ ai được nhận trách nhiệm tìm nguồn và điều kiện bàn giao của tuyến đó.

### 9.5. Các điểm thiết kế cần chốt với đơn vị vận hành

1. Danh mục nào là nguồn xác nhận đơn vị phát hành, và ai được xác nhận phiên bản danh mục có hiệu lực ở thời điểm phát hành?
2. Khi người gửi không có mã bản, nhân viên được dùng những dữ kiện nào để tìm bản mà không dò tìm vượt phạm vi hồ sơ?
3. Đơn vị nào chịu trách nhiệm nếu bản do hệ thống cũ phát hành và không còn hàng đợi tương ứng?
4. Khi yêu cầu được gắn cờ ưu tiên, ai phải nhận và xác nhận đã nhận, thay vì chỉ gửi một thông báo không theo dõi?
5. Nếu bước sau có tác động viện phí, cần mở hoặc liên kết hồ sơ tài chính nào, ai phê duyệt và bên nào được xem thông tin nào?

Không tự trả lời những câu hỏi này bằng giả định kỹ thuật. Chúng là các quyết định nghiệp vụ phải được xác nhận trước khi đưa quy trình vào vận hành.

## 10. Xử lý ngoại lệ mà vẫn giữ đúng đích và lịch sử

### 10.1. Người gửi không biết phiên bản

Dùng mã lần giao, thông tin bản phát hành hoặc định danh tài liệu để nhân viên có quyền định vị. Nếu chỉ có ảnh chụp không đủ xác định, ghi ảnh là dữ kiện người gửi cung cấp, chưa nhận là bản phát hành đã xác minh. Không tự gắn bản mới nhất để thỏa điều kiện bắt buộc. Phiếu chờ làm rõ phải chỉ rõ đang thiếu dữ kiện nào và ai hỗ trợ tìm.

### 10.2. Có `v2` xuất hiện trước lúc bàn giao

Giả sử 09:14 đơn vị sở hữu đã phát hành `KQ-912/v2` theo một yêu cầu khác. `YCS-061` vẫn phản ánh `v1` mà người gửi từng nhận. Hệ thống ghi nhận bản hiện hành đã đổi và yêu cầu đối chiếu phạm vi; không chuyển `reported_version` thành `v2`, không tự kết luận đã xử lý xong, cũng không tự tạo `v3`.

Đầu mối có thể xác nhận vấn đề đã được xử lý bởi giao dịch khác ở bước xem xét, kèm liên kết và lý do. Tiếp nhận chỉ cần chuyển được sự kiện thay đổi phiên bản để người xem xét không làm việc trên ngữ cảnh cũ.

### 10.3. Gửi lại do mất kết nối và gửi thêm ý kiến là hai trường hợp

- Cùng mã tương quan, cùng nội dung và cùng ngữ cảnh xác thực trong phạm vi kiểm soát gửi lại của hệ thống: trả lại mã `YCS-061`, không tạo yêu cầu thứ hai. Có thể ghi sự kiện gửi lại phục vụ vận hành.
- Một phản ánh mới có nội dung khác hoặc bằng chứng mới: không loại chỉ vì cùng kết quả. Đánh giá có phải bổ sung cho phiếu cũ hay cần một yêu cầu liên quan; lưu đầy đủ nguồn mới.
- Hai người được phép phản ánh cùng một bản: có thể liên kết phục vụ nội bộ, nhưng quyền xem phản hồi của mỗi người vẫn riêng. Không trả lời người này bằng danh tính hoặc nội dung của người kia.

Không dùng “cùng người bệnh và cùng ngày” làm khóa chống trùng; trong một ngày có thể có nhiều kết quả và nhiều vấn đề độc lập.

### 10.4. Tệp không truy cập được hoặc chứa thông tin thừa

Nếu liên kết hết hạn, thiếu quyền hoặc tệp đang cách ly, ghi đúng lỗi và người chịu trách nhiệm xử lý. Yêu cầu nguồn thay thế qua kênh được phép; không đưa tệp sang tài khoản cá nhân. Nếu tệp có thông tin ngoài phạm vi, chuyển xử lý theo chính sách dữ liệu và chỉ tạo bản trích/che khi có quyền, có quan hệ với bản nguồn. Không tự phát tán tệp cho cả nhóm để “nhờ xem giúp”.

### 10.5. Người yêu cầu rút đề nghị

Lưu người rút, thời điểm và phạm vi rút. Không xóa phiếu hoặc tệp để làm như chưa từng nhận phản ánh. Nếu cơ sở vẫn cần tiếp tục xác minh một vấn đề đã được phát hiện, chuyển đầu mối có thẩm quyền theo quy trình nội bộ và phân biệt việc đó với mong muốn tiếp tục theo dõi của người gửi.

### 10.6. Đề nghị vừa sửa kết quả vừa hủy dịch vụ, hoàn tiền

Ghi rõ từng nhu cầu và liên kết các hồ sơ xử lý. Việc đã thu tiền không cho phép bỏ qua kiểm soát bản kết quả; việc tiếp nhận sửa kết quả không chứng minh dịch vụ đã bị hủy. Một khoản hoàn nếu được quyết định sau đó phải thể hiện căn cứ, người phê duyệt và phần của từng bên chịu, qua luồng tài chính riêng. Không giảm phần bảo hiểm hoặc phần người bệnh bằng cách sửa trực tiếp con số trên phiếu tiếp nhận.

## 11. Quy tắc nghiệp vụ và tiêu chí chấp nhận cho khâu tiếp nhận

| Mã | Quy tắc | Kết quả có thể kiểm chứng |
|---|---|---|
| `TN-01` | Phải tách người yêu cầu, người nhập hộ và người nhận bàn giao | Lịch sử thể hiện đúng ba tư cách, không gộp thành một tài khoản mặc định |
| `TN-02` | Chỉ người có quyền mới được tra cứu bản phát hành và bằng chứng | Tài khoản ngoài phạm vi không nhận dữ kiện xác nhận hồ sơ/kết quả tồn tại |
| `TN-03` | Đích phản ánh phải giữ mã kết quả và bản người gửi phản ánh | Chọn hoặc phát sinh bản mới không ghi đè bản đích ban đầu |
| `TN-04` | Lý do phản ánh phải phân biệt với kết luận của cơ sở | Phiếu hiển thị rõ chưa có quyết định sửa khi chỉ mới ghi nhận lời phản ánh |
| `TN-05` | Bằng chứng phải có nguồn, vai trò và trạng thái kiểm tra | Tệp chưa xác minh không bị hiển thị thành căn cứ đã được chấp thuận |
| `TN-06` | Gửi lại cùng giao dịch không tạo hai yêu cầu | Người gửi nhận lại cùng mã; bằng chứng bổ sung không bị loại nhầm |
| `TN-07` | Bàn giao phải có đơn vị sở hữu và xác nhận nhận trách nhiệm | Biết ai đang giữ việc, thời điểm nhận và đường leo thang nội bộ |
| `TN-08` | Tiếp nhận không có quyền sửa kết quả hoặc sổ phí | Nội dung bản phát hành, liên kết lần giao và bút toán không thay đổi do nút tiếp nhận |
| `TN-09` | Thay đổi lời phản ánh và bằng chứng cần lưu lịch sử | Xem được bản trước, người bổ sung và thời điểm; không thay tệp âm thầm |
| `TN-10` | Mọi trạng thái chờ phải có việc tiếp theo | Phiếu nêu rõ thiếu gì, ai xử lý và mốc theo dõi theo chính sách của cơ sở |

Một số kịch bản nghiệm thu ở mức luồng nghiệp vụ:

- **Đúng bản:** Cho sẵn `KQ-912/v1` đã giao và `v2` hiện hành, khi người dùng phản ánh bản từng nhận thì phiếu giữ `v1`, hiển thị có `v2` cho vai trò được phép và không tạo `v3`.
- **Thiếu lý do:** Khi nội dung chỉ là “sai”, phiếu chưa được đánh dấu đủ dữ kiện; hệ thống chỉ rõ cần làm rõ phạm vi, không tự chọn lý do thay người gửi.
- **Hết quyền:** Khi quyền đại diện hết hiệu lực trước lần bổ sung, lần mở tệp bị kiểm tra lại và bị từ chối nếu không còn căn cứ; lịch sử phiếu vẫn được bảo vệ và giữ nguyên.
- **Tệp chưa sẵn sàng:** Khi một tệp còn đang cách ly, người nhận thấy trạng thái hạn chế phù hợp thay vì nội dung tệp; không có đường tải bỏ qua kiểm tra.
- **Không tác động viện phí:** Khi `YCS-061` chuyển sang `HANDED_OVER`, tổng 1.200.000 đồng vẫn gồm 400.000 đồng người bệnh chịu và 800.000 đồng bảo hiểm chịu; không có giao dịch hoàn phát sinh.
- **Bàn giao chưa được nhận:** Khi hệ thống đã gửi thông báo nhưng chưa có xác nhận của đơn vị sở hữu, phiếu chưa được hiển thị là đã bàn giao hoàn tất; đầu mối theo dõi còn nhìn thấy việc chờ nhận.

Các kịch bản trên kiểm chứng đối tượng, trạng thái và quyền trong phần mềm quản lý; không kiểm chứng tính đúng sai chuyên môn của kết quả.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Hậu quả | Cách thiết kế lại |
|---|---|---|
| Tìm theo tên rồi chọn kết quả đầu tiên | Có thể nhầm người, lượt hoặc bản | Dùng định danh được kiểm soát và liên kết bản phát hành |
| Cho người tiếp nhận sửa trực tiếp nhãn ngay trên bản cũ | Không biết bản nào đã được giao trước đó | Ghi yêu cầu riêng và đưa qua tuyến xem xét, phát hành có kiểm soát |
| Bắt buộc người gửi có “bằng chứng lỗi được xác nhận” | Chặn phản ánh trước cả bước có người được giao làm rõ | Nhận lời phản ánh, ghi mức chưa xác minh và phân công tìm nguồn |
| Chỉ lưu ảnh chụp mà không lưu nguồn | Khó tái hiện người gửi đang phản ánh bản nào | Quản lý mã bằng chứng, nguồn, phiên bản và phạm vi phản ánh |
| Gộp mọi yêu cầu cùng kết quả | Mất vấn đề khác hoặc làm lộ phản ánh của người khác | Phân biệt gửi lại, bổ sung, trùng nội dung và yêu cầu liên quan |
| Ghi “đã sửa” ngay khi chuyển hàng đợi | Người gửi hiểu nhầm đã có bản thay thế | Dùng thông báo đúng mốc: đã tiếp nhận hoặc đã chuyển xem xét |
| Chuyển cho nhiều nhóm nhưng không có chủ việc | Không ai theo dõi yêu cầu chờ | Một đơn vị sở hữu, các đơn vị phối hợp và xác nhận nhận rõ ràng |
| Gửi toàn bộ bằng chứng cho bộ phận tài chính | Lộ nội dung không cần cho nhiệm vụ | Chỉ cung cấp thông tin tác động tài chính theo quyền và phân công |

## Bài thực hành

Bốn bài dưới đây dùng các ca giả lập độc lập, đi từ nhận diện bản, kiểm soát tư cách đến tách luồng tài chính và thiết kế bàn giao có ngoại lệ. Không gộp mã hoặc số tiền giữa các bài.

### Bài 1: Bản phản ánh khác bản hiện hành

Dữ kiện giả lập:

- Hồ sơ `NB-720`, lượt `LUOT-820`, chỉ định `CD-830`.
- Bản `KQ-840/v1` được giao qua `GIAO-850`; sau đó có `KQ-840/v2`.
- Người gửi có quyền đang phản ánh nhãn đơn vị trên tệp thuộc `GIAO-850`.
- Chưa có người có thẩm quyền xác nhận liệu vấn đề đã được xử lý trong `v2` hay chưa.

Hãy xác định đích của yêu cầu, thông tin phiên bản cần bổ sung khi bàn giao và hai thao tác hệ thống tuyệt đối không tự thực hiện tại khâu tiếp nhận.

### Bài 2: Đã có phiếu nhưng chưa đủ bằng chứng và tư cách

Một người tự giới thiệu là đại diện cho `NB-930`, chưa hoàn tất xác minh tư cách. Người đó cung cấp một mã kết quả và ảnh chụp không rõ mã phiên bản; đồng thời yêu cầu gửi toàn bộ bản hiện hành vào địa chỉ liên hệ vừa khai báo.

Hãy nêu dữ liệu có thể ghi nhận đầu vào ở mức tối thiểu, dữ liệu không được trả về, các bước cần làm rõ và lý do không thể dùng mã kết quả làm bằng chứng có quyền truy cập.

### Bài 3: Chia phạm vi hành chính và tài chính

Yêu cầu `YCS-970` có lý do rõ, đã xác minh tư cách và có nguồn để đối chiếu nhãn hành chính. Người gửi bổ sung đề nghị hủy dịch vụ và hoàn tiền. Sổ phí giả lập của dịch vụ ghi người bệnh chịu 250.000 đồng, bên bảo hiểm chịu 550.000 đồng, tổng 800.000 đồng. Chưa có quyết định hủy hoặc hoàn.

Hãy xác định đầu ra bàn giao của yêu cầu sửa kết quả, cách quản lý đề nghị tài chính và số tiền của từng bên sau riêng thao tác tiếp nhận.

### Bài 4: Thiết kế tiếp nhận khi gửi lại và bổ sung nguồn

Dữ kiện giả lập:

- Người gửi và nhân viên đều đủ quyền trong phạm vi `KQ-630/v1`; lý do chỉ phản ánh nhãn hành chính. `YCS-640` đã ở `READY_FOR_REVIEW`, đơn vị sở hữu là `DV-063`.
- Lần gửi đầu có mã tương quan `GUI-650`, bằng chứng `BC-660` dẫn về bản được giao. Một lần gửi lại có cùng mã, cùng nội dung và cùng ngữ cảnh xác thực trong phạm vi kiểm soát gửi lại của hệ thống.
- Sau đó người gửi bổ sung lời làm rõ mới, kèm nguồn `BC-661` là tài liệu danh mục `DM-063/v3`. Danh mục bằng chứng đã có metadata nguồn nhưng liên kết tạm hết hạn. Theo chính sách giả lập của ca này, nguồn ấy là dữ kiện bắt buộc trước khi bàn giao theo tuyến thông thường; chưa có tuyến ngoại lệ được duyệt.
- Nhân viên đã gửi thông báo cho `DV-063` nhưng chưa có người xác nhận nhận trách nhiệm. Sau khi nguồn được khôi phục và đầu mối kiểm tra được theo quyền, `NV-DV-63` xác nhận nhận việc lúc 14:30 ngày 16/06/2026.

Hãy lập bảng bốn sự kiện: gửi lại, bổ sung nguồn chưa sẵn sàng, khôi phục nguồn và xác nhận nhận việc. Mỗi dòng phải nêu mã phiếu, trạng thái, thay đổi danh mục bằng chứng và việc tiếp theo. Viết hai tiêu chí Cho trước–Khi–Thì để ngăn mất bằng chứng mới và ngăn bàn giao giả. Không tạo phiên bản kết quả hoặc nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Đích phản ánh là `KQ-840/v1`, có tham chiếu `GIAO-850`, không phải tự động là `v2`. Bàn giao cần nêu `v2` hiện hành, thời điểm phát hiện đổi phiên bản và việc phải đối chiếu phạm vi. Không ghi đè bản đích, không tự đóng “đã sửa”, không tự phát hành `v3` chỉ từ yêu cầu.

**Bài 2:** Có thể lưu phản ánh đầu vào giới hạn gồm lời người gửi, mã họ tự cung cấp, kênh, thời điểm và trạng thái chưa xác minh theo chính sách. Không trả tài liệu, không tiết lộ dữ kiện tra cứu hoặc xác nhận tồn tại của kết quả cho người chưa đủ quyền. Cần xác minh danh tính/tư cách, kênh phản hồi và định vị bản trong phạm vi đã được cấp. Biết một mã không chứng minh là chủ thể hay đại diện có quyền nhận thông tin.

**Bài 3:** Hồ sơ sửa kết quả được bàn giao với lý do, nguồn, đích phiên bản và người nhận trách nhiệm; chưa có quyết định sửa. Đề nghị hủy/hoàn đi qua hồ sơ tài chính được liên kết, với thẩm quyền và căn cứ riêng. Sau tiếp nhận, người bệnh vẫn chịu 250.000 đồng và bảo hiểm vẫn chịu 550.000 đồng; tổng vẫn là 800.000 đồng. Chưa có quyết định nên không phát sinh hoàn hay dịch chuyển nghĩa vụ giữa hai bên.

**Bài 4:** Một phương án đầu ra là:

| Sự kiện | Mã phiếu và trạng thái sau sự kiện | Bằng chứng và việc tiếp theo |
|---|---|---|
| Gửi lại `GUI-650` | Trả lại `YCS-640`, vẫn `READY_FOR_REVIEW` | Giữ `BC-660`, không nhân bản phiếu hay tệp; có thể lưu sự kiện gửi lại |
| Nhận lời làm rõ và `BC-661` chưa truy cập được | Vẫn cùng `YCS-640`, chuyển `NEEDS_INFORMATION` có lý do | Thêm lời làm rõ và mục `BC-661`, không ghi đè `BC-660`; ghi nguồn hết hạn, giao đầu mối được phép khôi phục và mốc theo dõi theo chính sách |
| Khôi phục nguồn | `YCS-640` về `READY_FOR_REVIEW` sau khi kiểm tra lại điều kiện | Giữ lịch sử lỗi truy cập, bổ sung sự kiện kiểm tra nguồn thành công; chờ người nhận trách nhiệm chứ chưa gọi là hoàn tất bàn giao |
| `NV-DV-63` xác nhận lúc 14:30 ngày 16/06/2026 | `YCS-640` chuyển `HANDED_OVER` | Lưu người nhận và thời điểm; đầu mối tiếp tục xem xét trên `v1`, chưa có quyết định sửa |

Tiêu chí thứ nhất: **Cho trước** đã có `BC-660`, **khi** có lời làm rõ mới và `BC-661`, **thì** lưu phần bổ sung có nguồn/thời điểm, giữ bản cũ và không loại phần mới chỉ vì cùng kết quả. Đây là bổ sung có nội dung mới, không phải lần gửi lại nguyên trạng. Tiêu chí thứ hai: **Cho trước** đã gửi thông báo nhưng chưa có người nhận, **khi** xem tiến độ, **thì** không hiển thị `HANDED_OVER`; còn thiếu nguồn thì chờ bổ sung, đủ nguồn thì chờ xác nhận nhận việc. Quy tắc này tránh coi một thông báo kỹ thuật là trách nhiệm đã được bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái `HANDED_OVER` của yêu cầu không thể dùng để khẳng định báo cáo đã được điều chỉnh?
2. Khi tên tệp giống nhau, điều gì giúp phân biệt “bản người gửi từng nhận” với “bản hiện hành”?
3. Một tệp đã nhận và đọc được đã đủ để ghi “cơ sở chấp nhận làm căn cứ” chưa? Vì sao?
4. Nhật ký ai đã mở tệp có thay thế được dữ liệu về nguồn gốc tệp không?
5. Vì sao biết mã yêu cầu hoặc mã kết quả không đồng nghĩa với quyền xem tiến độ và tài liệu ở mọi thời điểm?
6. Nếu người gửi rút đề nghị nhưng đơn vị phát hiện một vấn đề cần tiếp tục xác minh, cần giữ ranh giới trách nhiệm nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `HANDED_OVER` chỉ xác nhận đơn vị sở hữu đã nhận trách nhiệm xem xét. Quyết định điều chỉnh, phê duyệt và phát hành bản thay thế thuộc bước sau, nên một trạng thái của phiếu không chứng minh đã có thay đổi ở báo cáo.
2. Cần định danh kết quả, phiên bản cụ thể, mã phát hành và tham chiếu lần giao có kiểm soát. Tên tệp có thể được lặp lại giữa các lần tải, nên không đủ chứng minh hai nội dung là cùng bản.
3. Chưa đủ. “Đã nhận”, “đủ điều kiện sử dụng trong hồ sơ” và “được thẩm quyền chấp nhận làm căn cứ” là ba mức khác nhau; đọc được chỉ giải quyết một phần khả năng sử dụng, chưa xác nhận nguồn, đích hay tính phù hợp của lập luận.
4. Không. Nhật ký mở tệp ghi hoạt động sử dụng; dữ liệu nguồn gốc giải thích tài liệu do ai tạo, từ nguồn nào và qua thay đổi nào. Cần cả hai để truy vết, và không loại nào tự chứng minh nội dung phản ánh là đúng.
5. Các mã chỉ giúp nhận diện đối tượng, không chứng minh tư cách hay quyền còn hiệu lực. Mỗi lần xem hoặc bổ sung phải được kiểm tra theo phạm vi hiện tại; phiếu vẫn được bảo vệ sau khi quyền đại diện hết hiệu lực.
6. Phải lưu người rút, thời điểm và phạm vi rút mà không xóa lịch sử. Nếu còn căn cứ nội bộ cần xác minh, chuyển đầu mối có thẩm quyền theo quy trình riêng; phân biệt việc cơ sở tiếp tục xử lý với mong muốn của người gửi, không tự mở rộng quyền truy cập của họ.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn nếu có, lượt, chỉ định, kết quả và bản phát hành bằng các tham chiếu rõ ràng.
- [ ] Biểu mẫu giữ đích phản ánh ban đầu và ảnh chụp phiên bản hiện hành kèm thời điểm; có sự kiện riêng nếu phát hiện bản mới.
- [ ] Đã tách người yêu cầu, người nhập hộ và người nhận bàn giao, không dùng một tài khoản mặc định thay cả ba.
- [ ] Lý do có vị trí phản ánh, quan sát, căn cứ nếu có và đề nghị xem xét; lời người gửi không bị đổi thành kết luận của cơ sở.
- [ ] Mỗi bằng chứng có mã, nguồn, vai trò, phiên bản khi cần, trạng thái kiểm tra và phạm vi truy cập; phần bổ sung không ghi đè bản trước.
- [ ] Ca thiếu tư cách chỉ cho thấy hướng dẫn xác minh; không trả kết quả hoặc xác nhận tồn tại dữ liệu nội bộ ngoài quyền.
- [ ] Ca gửi lại cùng giao dịch trả cùng mã; ca bổ sung nội dung mới được lưu và không bị loại vì cùng kết quả.
- [ ] Tệp hết hạn hoặc chưa sẵn sàng đưa phiếu về trạng thái phù hợp, có người xử lý và mốc theo dõi, không dùng kênh cá nhân để chuyển tệp.
- [ ] `HANDED_OVER` chỉ xuất hiện khi đã có xác nhận nhận trách nhiệm; thông báo gửi đi không đủ thay cho xác nhận.
- [ ] Đối chiếu trước–sau chứng minh tiếp nhận không tạo bản mới, không đổi lần giao cũ và không tự sinh giao dịch thu/hoàn hay phân bổ lại phần mỗi bên chịu.
- [ ] Lần xem hoặc bổ sung sau khi quyền thay đổi phải kiểm tra lại quyền; rút đề nghị hay đóng trùng không làm mất lịch sử.
- [ ] Tất cả tình huống dùng dữ liệu giả lập và nội dung hành chính; mọi đánh giá chuyên môn chỉ là bước ngoài phạm vi, không chứa hướng dẫn thực hiện dịch vụ, chẩn đoán hay điều trị.

## 12. Tóm tắt để dùng khi thiết kế màn hình tiếp nhận

Trước khi đánh dấu đủ điều kiện bàn giao, cần trả lời được:

- Người đang yêu cầu có tư cách gì và quyền đó đã được kiểm tra ở thời điểm nào?
- Bản nào thực sự bị phản ánh; có giữ được phiên bản từng phát hành và lần giao liên quan không?
- Lý do đang là lời phản ánh hay kết luận đã được người có thẩm quyền xác nhận?
- Mỗi bằng chứng có nguồn, vai trò, phiên bản và quyền truy cập phù hợp không?
- Có thiếu dữ kiện, bản hiện hành mới hơn, yêu cầu gửi lại hay hồ sơ liên quan cần lưu rõ không?
- Đơn vị nào đã nhận trách nhiệm xem xét và ai theo dõi nếu chưa nhận?
- Có chứng minh được thao tác tiếp nhận không sửa bản đã phát hành, không thay lần giao cũ và không tự tác động viện phí không?

Một khâu tiếp nhận tốt giúp người có thẩm quyền bắt đầu xem xét trên đúng bản, đúng lời phản ánh và đúng nguồn. Nó cũng bảo vệ người gửi khỏi thông báo “đã xử lý” quá sớm, khi chưa hề có quyết định điều chỉnh.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu cho các khái niệm quản lý tài liệu, trạng thái và truy vết. Bài cố định tham chiếu **FHIR R4, phiên bản 4.0.1** để tránh trộn trường và bộ mã giữa các phiên bản. Mô hình yêu cầu tiếp nhận, trạng thái nội bộ, phân công và các ví dụ trong bài là đề xuất phân tích nghiệp vụ; không phải ánh xạ FHIR đầy đủ, quy trình pháp lý mặc định hoặc chứng nhận tuân thủ cho một cơ sở cụ thể.

1. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) — tham khảo cách tách báo cáo khỏi yêu cầu dịch vụ và ngữ cảnh liên quan.
2. [HL7 FHIR R4: DiagnosticReportStatus](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html) — tham khảo ý nghĩa các trạng thái báo cáo sau phát hành; không dùng thay trạng thái phiếu tiếp nhận.
3. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html) — tham khảo metadata và quan hệ với tài liệu được dẫn chiếu.
4. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) — tham khảo ghi nhận nguồn gốc của hoạt động tạo, thay đổi và các phiên bản liên quan.
5. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — tham khảo nhật ký sự kiện, truy cập và kiểm soát sử dụng dữ liệu.
