# Giao bài, hạn nộp và gia hạn cho từng người học

> **Trọng tâm bài học:** Xác định nghĩa vụ bài tập và hạn hiệu lực cho đúng lần đăng ký, từ giao bài đến biên nhận và xử lý ngoại lệ. **Nguyên tắc cốt lõi:** Mọi kết luận đúng hạn hoặc trễ phải dựa trên thời điểm tiếp nhận chính thức và phiên bản quyết định có hiệu lực, không dựa vào đồng hồ cá nhân hay ngày hạn chung duy nhất.

## Mục tiêu học tập

- Phân biệt phạm vi giao bài với đối tượng có nghĩa vụ nộp.
- Mô tả hạn chung, hạn cá nhân và khoảng tiếp nhận bài trễ một cách kiểm chứng được.
- Xác định quyền xin, duyệt, sửa và thu hồi gia hạn.
- Giải quyết tình huống nộp sát hạn, nộp lại, thay đổi hạn và sự cố hệ thống.
- Đưa ra tiêu chí nghiệm thu dựa trên hồ sơ học vụ, mốc thời gian và bằng chứng đã lưu.

## 1. Phạm vi nghiệp vụ

Giao bài trên hệ thống học tập trực tuyến không chỉ là đăng một tệp và chọn ngày hết hạn. Cơ sở đào tạo cần xác định **ai có nghĩa vụ làm bài, nghĩa vụ thuộc lần đăng ký nào, thời điểm nào được tính là đã nộp và ai được thay đổi hạn nộp**. Nếu các điểm này không rõ, cùng một bài có thể bị ghi nhận trễ sai, người học lại có thể bị gắn nhầm kết quả cũ, hoặc một lần gia hạn cá nhân vô tình mở lại bài cho cả lớp.

Bài này tập trung vào nghiệp vụ giao bài và gia hạn cá nhân trong module `BUSINESS_DOMAIN_EDUCATION`, từ lúc công bố bài đến khi chốt bằng chứng nộp. Không trình bày lại các kỹ thuật BA cơ bản. Các quy tắc chấm điểm, phúc khảo hay quản lý thi chỉ được đề cập ở ranh giới liên quan.

> Mọi mã trường, chương trình và chính sách trong bài là dữ liệu giả định phục vụ học tập. Không xem các mức thời gian, thẩm quyền hay cách xử lý bài trễ dưới đây là quy định chung cho mọi cơ sở đào tạo.

## 2. Đặt bài tập vào đúng hồ sơ đào tạo

### 2.1. Các khái niệm không được gộp

| Khái niệm | Ý nghĩa trong bài toán giao bài |
|---|---|
| Học phần | Đơn vị trong chương trình đào tạo, ví dụ WEB201; không phải nơi chứa danh sách người học thực tế của một kỳ |
| Lớp học phần | Đợt tổ chức giảng dạy của học phần trong một kỳ, có người dạy và danh sách đăng ký cụ thể |
| Kỳ học | Phạm vi lịch học và thời hạn học vụ; hạn bài tập không mặc nhiên được phép vượt mốc chốt điểm của kỳ |
| Lần đăng ký | Hồ sơ một người học tham gia lớp học phần; là căn cứ gắn nghĩa vụ và kết quả của bài |
| Bài giao | Định nghĩa yêu cầu, tệp đề, tiêu chí và cấu hình nộp của một hoạt động học tập |
| Nghĩa vụ bài tập cá nhân | Quan hệ giữa bài giao và một lần đăng ký đủ điều kiện; chứa hạn hiệu lực của người học đó |
| Lần nộp | Một phiên bản bài làm đã được hệ thống tiếp nhận; khác với bản nháp và lần đăng ký học phần |
| Lần thi | Lượt tham gia một kỳ đánh giá được quản lý theo quy chế thi; không đồng nhất với lần tải lại tệp bài tập |

Một học phần có thể mở nhiều lớp học phần. Người học có thể học lại ở kỳ sau bằng một lần đăng ký mới. Vì vậy, khóa nghiệp vụ của nghĩa vụ bài tập phải nhận diện được ít nhất **bài giao và lần đăng ký**, không chỉ có mã sinh viên và mã học phần.

Nếu một bài trực tuyến là bài thi chính thức, cần chuyển sang hoặc liên kết với hồ sơ tổ chức thi và lần thi theo chính sách của cơ sở đào tạo. Nút “nộp lại bài tập” không được tự tạo thêm quyền thi lại, và gia hạn bài tập không tự gia hạn lịch thi.

### 2.2. Chương trình và phiên bản chính sách áp dụng

Trước khi triển khai quy tắc, cần xác định:

- Cơ sở đào tạo, đơn vị quản lý lớp học phần và đơn vị có thẩm quyền cấp ngoại lệ.
- Khóa tuyển sinh, chương trình và phiên bản chương trình áp dụng cho người học.
- Phiên bản đề cương hoặc phương án đánh giá được phê duyệt cho lớp học phần.
- Chính sách giao bài, tiếp nhận bài trễ, hỗ trợ người học và chốt điểm có hiệu lực.
- Cách chọn chính sách khi ngày ban hành, ngày hiệu lực và kỳ áp dụng khác nhau.

Không tự lấy “bản chính sách mới nhất” để đánh giá lại toàn bộ bài đã nộp. Một thay đổi có thể chỉ áp dụng cho lớp mở mới, hoặc cần quyết định chuyển tiếp riêng. Hệ thống phải lưu được căn cứ đã dùng cho mỗi quyết định quan trọng.

**Ví dụ:** người học thuộc khóa K27 học lại WEB201 cùng lớp có người học K28. Danh sách lớp không đủ để kết luận cả hai cùng dùng mọi điều kiện học vụ của K28. Cần đối chiếu chương trình áp dụng và quy tắc chuyển tiếp. Tuy nhiên, việc thuộc khóa K27 cũng không tự tạo quyền dùng hạn nộp của một lớp cũ.

## 3. Ai được giao bài và khi nào phát sinh nghĩa vụ?

### 3.1. Đối tượng nhận bài

Một bài có thể được công bố cho toàn lớp, một nhóm hoặc các lần đăng ký được chỉ định. Cần phân biệt:

- **Có thể xem đề:** được phép truy cập nội dung.
- **Có nghĩa vụ nộp:** phải hoàn thành bài, trừ khi được miễn theo quyết định hợp lệ.
- **Được phép nộp:** hiện đang nằm trong cửa sổ tiếp nhận và không bị khóa theo căn cứ hợp lệ.
- **Được chấm:** bài nộp đủ điều kiện đưa vào quy trình đánh giá.

Bốn quyền này không luôn trùng nhau. Người đang trong danh sách chờ có thể được xem tài liệu nếu nhà trường cho phép, nhưng chưa mặc nhiên có nghĩa vụ hay điểm học phần. Người đã rút học phần có thể cần xem biên nhận cũ, nhưng không còn được nộp bài mới.

### 3.2. Thay đổi danh sách lớp

Quy tắc giao bài phải trả lời rõ các tình huống sau:

| Tình huống | Quyết định cần chốt |
|---|---|
| Đăng ký thành công trước lúc công bố | Có tạo nghĩa vụ ngay khi công bố không? |
| Vào lớp sau khi bài đã công bố | Có giao bù không, ai duyệt và dùng hạn nào? |
| Từ danh sách chờ được nhận vào lớp | Nghĩa vụ bắt đầu từ trạng thái đăng ký nào? |
| Rút hoặc bị hủy đăng ký | Dừng nghĩa vụ từ thời điểm nào; lưu bài đã nộp ra sao? |
| Chuyển lớp học phần | Có quyết định chuyển bài/kết quả hay phải làm bài ở lớp mới? |
| Được công nhận tín chỉ | Căn cứ nào miễn nghĩa vụ; phạm vi miễn có bao gồm bài này không? |
| Học lại | Tạo nghĩa vụ cho lần đăng ký mới; chỉ dùng lại kết quả nếu có quyết định cho phép |

Không nên suy luận “có tên trong LMS” là “đã đăng ký học phần hợp lệ”. Tài khoản, quyền vào khóa học trực tuyến và hồ sơ đăng ký có thể được cập nhật ở những thời điểm khác nhau.

Điều kiện tiên quyết phải được kiểm chứng theo chương trình áp dụng cho khóa của người học tại quy trình đăng ký, hoặc có ngoại lệ đã duyệt. Trong ca hai người tranh suất cuối, chỉ kết quả giữ suất và xác nhận đăng ký hợp lệ mới làm phát sinh nghĩa vụ theo chính sách; thao tác tự vào lớp trên LMS không được quyết định ai thắng suất. Người còn chờ phải được phân biệt với người đã chính thức được nhận.

Khi giao bài, lưu một bản ghi đối tượng nhận và căn cứ đủ điều kiện. Sau đó, thay đổi đăng ký phải tạo sự kiện điều chỉnh có dấu vết, không âm thầm xóa bài đã nộp hoặc biến bài bị hủy nghĩa vụ thành điểm không.

## 4. Mô hình các mốc thời gian

### 4.1. Bốn mốc cần tách riêng

| Mốc | Câu hỏi nghiệp vụ |
|---|---|
| Thời điểm công bố | Khi nào người học được biết yêu cầu và xem đề? |
| Mở nhận bài | Khi nào có thể gửi bài chính thức? |
| Hạn nộp đúng hạn | Mốc nào phân biệt đúng hạn và trễ hạn? |
| Đóng nhận bài | Sau mốc nào hệ thống không tiếp nhận nộp thông thường? |

Hạn nộp không nhất thiết là mốc đóng nhận bài. Nếu chính sách cho phép nộp trễ, khoảng giữa hai mốc phải được thể hiện rõ. “Quá hạn” không đủ để giải thích bài sẽ bị từ chối hay được nhận nhưng chịu xử lý trễ.

Ngoài các mốc trên còn có thể có lịch chấm, công bố đáp án và chốt điểm. Đây là các ràng buộc liên quan, không phải lý do để tự động ghi đè hạn gia hạn đã duyệt.

### 4.2. Hạn chung và hạn hiệu lực cá nhân

Hạn chung là cấu hình mặc định của bài. Hạn hiệu lực là mốc thực sự dùng cho một nghĩa vụ cá nhân tại thời điểm ra quyết định.

Ví dụ quy tắc của một cơ sở đào tạo có thể quy định thứ tự:

1. Quyết định cá nhân đã duyệt và còn hiệu lực.
2. Quyết định điều chỉnh cho một tập người học đã được xác định.
3. Cấu hình chung đang áp dụng cho bài.

Đây là thứ tự cần được phê duyệt, không phải quy luật mặc định của mọi LMS. Không nên lấy giá trị lớn nhất của tất cả ngày hạn để thay cho việc xác định quyết định nào còn hiệu lực. Một quyết định cũ có thể đã bị thay thế hoặc thu hồi.

Nếu hạn chung được kéo dài sau khi đã cấp hạn cá nhân, hệ thống phải phát hiện xung đột. Chẳng hạn hạn cá nhân là ngày 21 nhưng hạn chung mới là ngày 22: nhà trường cần quy định giữ ngoại lệ, nâng theo hạn chung hay yêu cầu xét lại. Không để người học có quyết định gia hạn lại bị bất lợi mà không có cảnh báo và giải thích.

### 4.3. Quy ước thời gian phải hiển thị được

Cần ghi rõ múi giờ áp dụng, độ chính xác, cách hiểu tại đúng mốc và căn cứ đồng hồ. Trong bài thực hành bên dưới:

- Mọi thời điểm hiển thị theo `UTC+07:00`.
- Quyết định dựa trên thời điểm tiếp nhận chính thức do hệ thống ghi nhận, không dựa trên đồng hồ máy người học.
- Nộp tại đúng hạn được coi là đúng hạn.
- Nộp sau hạn nhưng tại hoặc trước mốc đóng nhận được tiếp nhận dưới trạng thái trễ.
- Không có khoảng dung sai ẩn.

Nếu chính sách cho “thêm hai ngày làm việc”, cần có lịch làm việc và phiên bản lịch nghỉ áp dụng. Không tự quy đổi thành 48 giờ. Nếu cho “đến hết ngày”, phải chuyển thành một mốc rõ ràng với quy ước độ chính xác, thay vì để mỗi màn hình hiểu khác nhau.

## 5. Quy trình giao bài

### 5.1. Chuẩn bị và phê duyệt

Người có quyền soạn bài xác định yêu cầu, phương thức nộp, đối tượng, hạn, số lần nộp được phép và cách chọn bài để chấm. Trước khi công bố, cần kiểm tra tối thiểu:

- Lớp học phần và kỳ học đúng; cấu hình không liên kết nhầm lớp khác cùng học phần.
- Đề và tiêu chí đánh giá tương thích với phương án đánh giá của lớp.
- Đối tượng nhận bài có căn cứ học vụ và được xác định đủ rõ.
- Mở nhận không sau hạn nộp; hạn nộp không sau mốc đóng nhận.
- Hạn và khoảng nộp trễ không vi phạm mốc chốt điểm, trừ khi có thẩm quyền cho ngoại lệ.
- Có quy tắc cho nộp lại, bài nhóm, gia hạn và sự cố tiếp nhận.
- Lịch thi hoặc lịch học liên quan được đưa vào kiểm tra theo chính sách của cơ sở đào tạo.

Trùng lịch không tự chứng minh người học được gia hạn. Nó có thể là căn cứ cảnh báo hoặc đề nghị xét, tùy loại lịch, chương trình áp dụng và chính sách. Không để giảng viên sửa lịch thi chỉ bằng cách sửa hạn bài tập.

### 5.2. Công bố và thay đổi sau công bố

Khi công bố, hệ thống tạo nghĩa vụ cho các lần đăng ký hợp lệ, lưu phiên bản đề và phát thông báo. Sau đó:

- Sửa lỗi diễn đạt cần có lịch sử phiên bản.
- Thay đổi yêu cầu có thể cần điều chỉnh hạn và thông báo lại.
- Rút ngắn hạn đã công bố cần quyền và quy trình riêng, không xử lý như sửa bản nháp.
- Công bố đáp án khi còn người có hạn riêng cần kiểm tra nguy cơ lộ nội dung đánh giá.

Thông báo không phải nguồn chân lý duy nhất. Người học phải xem được hạn hiệu lực hiện tại ngay tại bài giao. Nếu thông báo gửi lỗi, việc công bố không được giả vờ là đã đến được mọi người; cần lưu trạng thái gửi và quy tắc xử lý ảnh hưởng, không tự ý đổi hạn chỉ từ lỗi gửi.

## 6. Quy trình xin và duyệt gia hạn cá nhân

### 6.1. Gia hạn là một quyết định có phạm vi

Một yêu cầu gia hạn cần xác định bài giao, lần đăng ký, mốc đang áp dụng, mốc đề nghị, lý do và căn cứ hỗ trợ cần thiết. Người học không nên phải gửi lại toàn bộ hồ sơ nhạy cảm trong phần thảo luận của lớp.

Luồng điển hình:

```mermaid
flowchart TD
    A["Đã gửi yêu cầu"] --> B["Đang xem xét"]
    A --> C["Người học rút yêu cầu"]
    B --> C
    B --> D["Từ chối có lý do"]
    B --> E["Đã duyệt và lưu quyết định"]
    E --> F["Áp dụng phiên bản hạn cá nhân"]
    F --> G["Bị thay thế hoặc thu hồi bằng quyết định mới"]
    G --> H["Xử lý tác động và lưu lịch sử"]
```

Trạng thái “đang xem xét” không tự gia hạn. Nếu cơ sở đào tạo muốn tạm giữ quyền nộp khi chờ xét, phải có một quyết định tạm thời được ghi nhận với mốc kết thúc rõ ràng.

Quyết định duyệt cần nêu:

- Hạn nộp đúng hạn mới và mốc đóng nhận cá nhân mới.
- Thời điểm có hiệu lực, người phê duyệt và quyền phê duyệt.
- Có áp dụng cho lần nộp đã xảy ra hay chỉ các lần nộp sau quyết định.
- Có thay đổi số lần nộp, lịch chấm hoặc cách xử lý trễ không.
- Căn cứ chính sách, lý do và quyết định bị thay thế nếu có.

Gia hạn đúng hạn không tự có nghĩa miễn mọi chế tài khác; ngược lại, mở lại quyền nộp không tự biến một bài trễ thành đúng hạn. Hai thay đổi này phải được diễn đạt riêng.

### 6.2. Quyền và giới hạn

| Vai trò | Trách nhiệm cần được cấp theo chính sách |
|---|---|
| Người học | Gửi/rút yêu cầu của mình, xem quyết định và hạn hiệu lực |
| Giảng viên phụ trách | Xem yêu cầu trong phạm vi lớp, đề nghị hoặc duyệt trong mức được giao |
| Người phê duyệt cấp cao hơn | Xét ngoại lệ vượt thẩm quyền, ví dụ sau mốc chốt điểm |
| Cán bộ học vụ | Kiểm tra hồ sơ đăng ký, căn cứ chương trình, lưu quyết định |
| Quản trị hệ thống | Khắc phục kỹ thuật; không mặc nhiên có quyền quyết định học vụ |

Không tự cấp quyền gia hạn chỉ vì tài khoản có thể chỉnh cấu hình LMS. Cần kiểm tra người duyệt có quyền tại thời điểm duyệt, cho đúng lớp và loại ngoại lệ.

### 6.3. Từ chối, thu hồi và xét lại

Từ chối yêu cầu cần có lý do và hướng dẫn bước tiếp theo nếu chính sách cho phép xét lại. Quyết định thu hồi phải xử lý tác động lên bài đã nộp, nhất là khi người học đã dựa vào hạn được cấp.

Không xóa quyết định cũ để tạo ấn tượng gia hạn chưa từng tồn tại. Nếu cần điều chỉnh phân loại trễ của bài cũ, tạo một kết quả đánh giá lại kèm căn cứ. Giữ cả kết luận ban đầu lẫn kết luận mới để giải thích khi có tranh chấp.

## 7. Thế nào là đã nộp bài?

### 7.1. Bản nháp, tải lên và nộp chính thức

Hệ thống nên phân biệt rõ:

1. **Bản nháp:** người học đang soạn hoặc chọn tệp, chưa xác nhận nộp.
2. **Đã tải lên:** tệp có thể đã lưu nhưng chưa chắc tạo lần nộp chính thức.
3. **Đã tiếp nhận:** nghĩa vụ, tệp hoặc nội dung và hành động xác nhận đã được ghi nhận theo điều kiện tiếp nhận.
4. **Đang kiểm tra:** bài đã tiếp nhận đang qua kiểm tra kỹ thuật hoặc nghiệp vụ.
5. **Đủ điều kiện chấm/cần xử lý:** kết quả kiểm tra tiếp theo.

Tải xong tệp không tự là đã nộp nếu quy trình yêu cầu bấm xác nhận. Ngược lại, không được để người học tưởng đang lưu nháp nhưng hệ thống đã khóa lần nộp cuối cùng.

Biên nhận nên chứa mã lần nộp, bài giao, lần đăng ký, thời điểm tiếp nhận, phiên bản hạn được dùng, trạng thái đúng/trễ và danh sách nội dung đã nhận. Có thể lưu dấu vân tay tệp để đối chiếu nội dung; nó không thay cho kết luận về chất lượng hay tính trung thực học thuật.

### 7.2. Nộp lại và chọn phiên bản chấm

Cần quyết định bài lấy để chấm là lần mới nhất được chấp nhận, lần do người học chọn, hay phiên bản đã được giảng viên khóa. Không nên chỉ lưu một ô “tệp hiện tại”.

Ví dụ người học đã nộp đúng hạn rồi nộp lại sau hạn:

- Nếu chính sách cho nộp lại trễ và lấy lần cuối, phiên bản được chấm có thể là bài trễ.
- Nếu chỉ cho sửa trước hạn, hệ thống giữ bài đúng hạn và từ chối lần nộp mới, có lý do rõ ràng.
- Nếu giảng viên yêu cầu sửa bài sau chấm, cần luồng bổ sung riêng, không âm thầm dùng lại cửa sổ nộp thông thường.

Số lần nộp bài tập không phải số lần thi. Người học được nộp ba phiên bản không đồng nghĩa được thi ba lượt.

### 7.3. Giao tiếp thất bại không đồng nghĩa chưa nhận

Khi người học bấm nộp sát hạn, hệ thống có thể đã tiếp nhận nhưng phản hồi đến trình duyệt bị mất. Gửi lại cùng một yêu cầu phải trả về cùng biên nhận, không sinh thêm một lần nộp và không đổi thời điểm thành sau hạn.

Ngược lại, ảnh chụp màn hình cho thấy người học bấm nút trước hạn không tự chứng minh hệ thống đã tiếp nhận. Nếu không có biên nhận, cần cơ chế tra cứu và xử lý sự cố theo chính sách, thay vì tự lấy thời gian trên máy cá nhân làm thời điểm nộp.

Nếu kiểm tra tệp hoàn tất sau hạn, cần biết thời điểm nào có giá trị: thời điểm tiếp nhận hay lúc kiểm tra thành công. Quy tắc mẫu ở bài này dùng thời điểm tiếp nhận khi điều kiện lưu bài chính thức đã thỏa; tác vụ kiểm tra sau đó không làm người học thành trễ chỉ vì hệ thống xử lý chậm. Tệp bị phát hiện không hợp lệ vẫn phải theo luồng xử lý lỗi, không được mặc nhiên coi là bài hợp lệ để chấm.

## 8. Quy tắc quyết định tiếp nhận và phân loại

### 8.1. Đầu vào cần có

Tại thời điểm nộp, cần biết:

- Danh tính người thao tác và quyền nộp cho nghĩa vụ này.
- Trạng thái lần đăng ký và nghĩa vụ bài tập.
- Phiên bản bài, chính sách và hạn cá nhân đang có hiệu lực.
- Thời điểm tiếp nhận do hệ thống ghi nhận.
- Điều kiện tệp/nội dung, số lần nộp và quy tắc nộp lại.
- Khóa nghiệp vụ hoặc quyết định tạm ngừng tiếp nhận nếu có.

Ví dụ thuật toán nghiệp vụ, chưa phải mã triển khai:

```text
Xác thực danh tính và quyền truy cập đúng nghĩa vụ.
Nếu yêu cầu đã có biên nhận và được phép xem: trả lại biên nhận đã lưu.
Nếu không có quyền nộp mới hoặc nghĩa vụ không còn hiệu lực: từ chối có lý do.
Xác định đúng một phiên bản hạn hiệu lực và kiểm tra quy tắc nộp lại.
Nếu chưa mở nhận: chưa cho nộp.
Nếu có khóa hợp lệ hoặc đã qua mốc đóng nhận: chuyển xử lý ngoại lệ/từ chối.
Nếu không thỏa điều kiện tiếp nhận nội dung: báo lỗi, chưa tạo lần nộp thành công.
Ghi nhận lần nộp chính thức và thời điểm T trong cùng một quyết định nhất quán.
Nếu T ≤ hạn nộp hiệu lực: ĐÚNG_HẠN.
Nếu hạn nộp hiệu lực < T ≤ đóng nhận hiệu lực: TRỄ_HẠN.
Lưu biên nhận cùng phiên bản căn cứ; phát thông báo kết quả.
```

Nếu thời điểm T chỉ được tạo sau khi hoàn tất lưu chính thức, hệ thống phải kiểm tra lại cửa sổ thời gian theo T trước khi xác nhận thành công. Không đánh giá theo lúc người học mở trang rồi ghi nhận sau mốc đóng nhận mà không kiểm tra lại.

“Chưa nộp”, “đã nộp trễ” và “không còn nghĩa vụ” là ba kết quả khác nhau. Không gộp tất cả thành điểm không. Điểm và mức xử lý trễ là quyết định tiếp theo theo phương án đánh giá của lớp.

### 8.2. Xử lý các hành động đồng thời

Một lần duyệt gia hạn có thể xảy ra gần như đồng thời với một lần nộp. Cần có thứ tự hiệu lực xác định được:

- Lần nộp lưu mã phiên bản hạn thực sự đã dùng.
- Duyệt gia hạn lưu thời điểm hiệu lực và quan hệ thay thế phiên bản cũ.
- Nếu quyết định mới không áp dụng hồi tố, bài đã được phân loại trước đó không tự thay đổi.
- Nếu được phép áp dụng hồi tố, tạo sự kiện đánh giá lại cho các lần nộp bị ảnh hưởng.

Tương tự, hủy đăng ký trong lúc nộp hoặc đóng bài trong lúc duyệt gia hạn cần tránh kết quả nửa chừng. Yêu cầu không phải “ai bấm trước trên màn hình”, mà là một thứ tự quyết định được hệ thống ghi nhận và giải thích nhất quán.

## 9. Mô hình dữ liệu nghiệp vụ tối thiểu

| Hồ sơ | Dữ liệu chính |
|---|---|
| Bài giao | Mã bài, lớp học phần, phiên bản đề, cấu hình mặc định, trạng thái công bố |
| Nghĩa vụ cá nhân | Mã bài, mã lần đăng ký, trạng thái nghĩa vụ, căn cứ giao/miễn/hủy |
| Phiên bản hạn | Mốc mở, hạn đúng hạn, đóng nhận, nguồn quyết định, thời gian hiệu lực |
| Yêu cầu gia hạn | Người gửi, nghĩa vụ liên quan, hạn đề nghị, lý do, trạng thái, hồ sơ hỗ trợ có kiểm soát truy cập |
| Quyết định gia hạn | Người duyệt, quyền duyệt, hạn mới, hiệu lực, phạm vi hồi tố, phiên bản chính sách |
| Lần nộp | Mã biên nhận, nghĩa vụ, số thứ tự phiên bản, nội dung, thời điểm nhận, hạn dùng để phân loại |
| Đánh giá lại | Kết quả cũ/mới, lý do, quyết định nguồn, người hoặc tiến trình thực hiện |
| Nhật ký và thông báo | Ai làm gì, thời điểm, đối tượng bị ảnh hưởng, trạng thái gửi |

Một số ràng buộc quan trọng:

- Không có hai nghĩa vụ đang hoạt động cho cùng một cặp bài giao và lần đăng ký nếu thiết kế không có lý do phân tách rõ.
- Không có hai quyết định cạnh tranh mà hệ thống không xác định được cái nào có hiệu lực.
- Hạn đúng hạn không được muộn hơn đóng nhận trong cùng một phiên bản.
- Không sửa thời điểm nhận cũ để hợp thức hóa gia hạn; dùng đánh giá lại có căn cứ.
- Hồ sơ bài đã nộp không bị xóa chỉ vì đổi lớp hay học lại.
- Truy cập lý do nhạy cảm và hồ sơ chứng minh được giới hạn theo nhiệm vụ; danh sách lớp chỉ cần thấy hạn của chính mình, không cần biết lý do của người khác.

## 10. Bài nhóm và những ngoại lệ dễ bị bỏ sót

### 10.1. Bài nhóm

Với bài nhóm, cần lựa chọn rõ nghĩa vụ nằm ở nhóm hay từng cá nhân, ai được nộp, và thành viên được chốt vào thời điểm nào. Một tệp do đại diện nộp không tự chứng minh mọi thành viên có cùng quyền gia hạn.

Nếu một thành viên được gia hạn riêng, có thể phải chuyển người đó sang một nghĩa vụ cá nhân hoặc có quyết định gia hạn cho cả nhóm. Không nên lấy hạn lớn nhất trong nhóm rồi áp dụng cho mọi người khi chưa có chính sách cho phép.

Thành viên rời nhóm sau khi đã nộp vẫn cần liên kết đến bài làm tại thời điểm nộp. Gia hạn, tách nhóm và đánh giá đóng góp là các quyết định khác nhau.

### 10.2. Sự cố diện rộng và ngoại lệ cá nhân

Sự cố nền tảng có thể cần điều chỉnh chung cho một tập người bị ảnh hưởng. Cần xác định phạm vi, thời gian sự cố được xác nhận, bài liên quan và thẩm quyền ra quyết định. Không tự cho toàn bộ lớp gia hạn chỉ từ một phản ánh mất mạng cá nhân.

Đồng thời, không buộc người học liên tục thử nộp khi hệ thống đã xác nhận sự cố. Cần có thông báo, cách bảo toàn bằng chứng và quyết định tiếp nhận thay thế nếu chính sách cho phép. Email cá nhân của giảng viên không tự trở thành kênh nộp chính thức nếu chưa được chỉ định.

### 10.3. Sau công bố điểm

Gia hạn sau khi đã chấm hoặc chốt điểm có thể ảnh hưởng đến công bằng, công bố đáp án và hồ sơ kết quả. Quyết định này phải đi qua thẩm quyền tương ứng, không chỉ mở nút nộp trên LMS.

Yêu cầu xem lại việc bị đánh dấu trễ khác với phúc khảo nội dung chấm. Trường hợp sai hạn có thể sửa phân loại và chuyển lại kết quả cho quy trình điểm; trường hợp tranh luận về chất lượng bài cần quy trình phúc khảo theo chính sách. Không tự ghi đè điểm đã phê duyệt.

## 11. Sản phẩm mẫu: Giao BT03 và xử lý hạn cá nhân đầu-cuối

### 11.1. Dữ kiện

Cơ sở đào tạo giả định **HV-A** áp dụng chính sách `ONLINE-2027.1` cho lớp học phần `WEB201-2701`, kỳ `2027-1`, thuộc học phần `WEB201`. Trong tình huống này, các người học thuộc chương trình áp dụng `CNTT-K27-v1`, và đề cương đánh giá của lớp đã được phê duyệt. Chưa có mốc chốt điểm nào cản trở các quyết định được mô tả dưới đây.

Bài `BT03` công bố và mở nhận lúc **10/05/2027 08:00**. Hạn chung là **20/05/2027 20:00**, đóng nhận chung lúc **22/05/2027 20:00**. Giảng viên dự kiến công bố đáp án lúc **23/05/2027 21:00**. Tất cả thời gian theo `UTC+07:00`, không có dung sai; các mốc cuối được tính bao gồm đúng thời điểm đó.

Chính sách giả định quy định:

- Mỗi lần đăng ký đang hiệu lực có một nghĩa vụ; người còn trong danh sách chờ chưa được nộp.
- Quyết định cá nhân có hiệu lực ưu tiên cấu hình chung; nêu riêng cả hạn đúng hạn và đóng nhận.
- Giảng viên được duyệt các ngoại lệ dưới đây; quyết định có hiệu lực ngay khi được ghi nhận.
- Gia hạn không hồi tố trừ khi quyết định ghi rõ; các quyết định trong tình huống đều không hồi tố.
- Cho phép nộp trễ đến mốc đóng nhận; bài trễ được tiếp nhận để xử lý tiếp, chưa tính mức trừ điểm trong bài tập này.
- Mỗi người chỉ thực hiện một lần nộp chính thức trong dữ kiện bên dưới. Gửi lại cùng mã yêu cầu là tra lại lần nộp đó, không phải phiên bản mới.

| Người học | Lần đăng ký và nghĩa vụ | Quyết định trước lúc nộp |
|---|---|---|
| An | `DK-A01`, đang học | Duyệt ngày 19/05 lúc 09:00; hạn mới 21/05 lúc 20:00, đóng nhận 23/05 lúc 20:00 |
| Bình | `DK-B01`, đang học | Duyệt ngày 20/05 lúc 10:00; hạn mới 23/05 lúc 20:00, đóng nhận 25/05 lúc 20:00 |
| Chi | `DK-C02`, học lại, đang học | Không gia hạn; bài ở lần đăng ký cũ `DK-C01` không được chuyển kết quả |
| Dũng | `CHO-D01`, còn trong danh sách chờ | Chưa phát sinh nghĩa vụ BT03 |

Các sự kiện độc lập theo từng người:

1. An được tiếp nhận bài lúc **21/05/2027 19:00**.
2. Bình được tiếp nhận bài lúc **24/05/2027 20:00**.
3. Chi được tiếp nhận bài lúc **22/05/2027 20:00**. Phản hồi mất kết nối; Chi gửi lại cùng mã yêu cầu lúc **22/05/2027 20:03**.
4. Dũng thử gửi bài lúc **20/05/2027 18:00** khi vẫn đang chờ.

### 11.2. Bộ quy tắc giao và tiếp nhận

Sản phẩm nghiệp vụ gồm hồ sơ giao `BT03` cho từng lần đăng ký hợp lệ, các quyết định hạn cá nhân và bảng kết quả tiếp nhận. Khi công bố ngày 10/05, tạo nghĩa vụ cho An, Bình và Chi; không tạo cho Dũng khi còn chờ. Trước khi nhận bài, xác định phiên bản hạn cá nhân đã duyệt theo bảng dữ kiện, sau đó áp dụng các quy tắc sau theo thứ tự từ trên xuống:

| Ưu tiên | Điều kiện | Quyết định và bằng chứng đầu ra |
|---|---|---|
| 1 | Cùng mã yêu cầu đã có biên nhận và người tra cứu có quyền | Trả lại biên nhận cũ, không tạo lần nộp mới |
| 2 | Nộp mới nhưng không có nghĩa vụ hiệu lực | Từ chối có lý do; không gắn trạng thái trễ hay điểm không |
| 3 | Có nghĩa vụ nhưng chưa mở nhận, quá đóng nhận hoặc bị khóa hợp lệ | Không nhận theo luồng thông thường; chỉ sang ngoại lệ khi có căn cứ |
| 4 | Trong cửa sổ nhưng nội dung không đạt điều kiện tiếp nhận | Báo lỗi; chưa tạo lần nộp thành công |
| 5 | Đủ điều kiện tiếp nhận và thời điểm nhận không sau hạn hiệu lực | Nhận đúng hạn; lưu thời điểm, nội dung và phiên bản hạn |
| 6 | Đủ điều kiện tiếp nhận, sau hạn hiệu lực nhưng không sau đóng nhận | Nhận trễ; lưu cùng bộ bằng chứng và chuyển tiếp xử lý đánh giá |

Quy tắc này không tự quyết định điểm số. Mỗi biên nhận phải nhận diện được `BT03`, lớp `WEB201-2701`, lần đăng ký, lần nộp, thời điểm nhận, hạn đúng hạn/đóng nhận đã dùng, quyết định nguồn và chính sách `ONLINE-2027.1`. Các điều kiện về tệp, quyền nộp và số lần nộp đã được thỏa trong các sự kiện được mô tả là “được tiếp nhận”.

### 11.3. Sản phẩm đầu ra và nhánh ngoại lệ

| Người học | Hạn đúng hạn / đóng nhận | Kết quả |
|---|---|---|
| An | 21/05 20:00 / 23/05 20:00 | Đúng hạn; sớm hơn hạn cá nhân 1 giờ |
| Bình | 23/05 20:00 / 25/05 20:00 | Tiếp nhận trễ đúng 24 giờ; chưa vượt đóng nhận cá nhân |
| Chi | 20/05 20:00 / 22/05 20:00 | Tiếp nhận trễ đúng 48 giờ tại mốc đóng nhận được phép |
| Dũng | Chưa có nghĩa vụ, không có cửa sổ nộp cá nhân | Từ chối vì chưa đủ điều kiện đăng ký, không ghi nhận là bài trễ |

Chi nhận lại biên nhận có thời điểm **22/05 20:00**. Việc thử lại lúc 20:03 không làm mất bài hợp lệ đã được nhận. Nghĩa vụ hiện tại gắn `DK-C02`; theo dữ kiện không được chuyển kết quả từ `DK-C01`.

Lúc dự kiến công bố đáp án, Bình vẫn còn cửa sổ tiếp nhận đến **25/05 20:00**. Cần quyết định phù hợp về đáp án, phương án đánh giá hoặc phạm vi công bố; không được âm thầm cắt ngắn hạn đã duyệt.

Nếu Dũng vào lớp ngày 24/05, cần quyết định giao bù, miễn có căn cứ hoặc phương án thay thế và một cửa sổ thực hiện hợp lệ. Không thể tạo nghĩa vụ mới rồi lập tức kết luận người học thiếu bài vì hạn chung đã qua trước khi có nghĩa vụ.

Ba lựa chọn thiết kế giúp giải thích toàn bộ kết quả:

1. **Nghĩa vụ gắn lần đăng ký:** Chi giữ bài cũ trong `DK-C01` để truy vết nhưng nghĩa vụ mới thuộc `DK-C02`; điều này tránh coi học lại là đã hoàn thành bài. Dũng chỉ có nghĩa vụ khi được nhận chính thức và có quyết định giao tương ứng.
2. **Hạn cá nhân là một phiên bản quyết định:** An và Bình dùng hai cửa sổ khác nhau, không sửa hạn chung cho cả lớp. Vì quyết định không hồi tố, hệ thống lưu căn cứ tại thời điểm nhận thay vì tính lại bằng ngày mới nhất khi mở báo cáo.
3. **Biên nhận tách khỏi phản hồi mạng và điểm:** Chi nộp đúng mốc đóng nhận vẫn có biên nhận với độ trễ 48 giờ; gửi lại không tăng số lần nộp. Bình trễ 24 giờ nhưng chưa bị kết luận điểm không, và cửa sổ còn mở phải được xét trước khi công bố đáp án.

Đầu-cuối của ca này kết thúc ở hồ sơ tiếp nhận có thể chuyển cho quy trình chấm: ba bài được nhận với phân loại có căn cứ, một lượt của Dũng bị từ chối đúng lý do, lịch công bố đáp án cần được người có thẩm quyền xử lý. Đây không phải quyết định tự động cấp tín chỉ hay kết luận điểm học phần.

## 12. Tiêu chí nghiệm thu theo nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả cần quan sát |
|---|---|---|
| AC01 | Người học có nghĩa vụ đang hiệu lực, nộp đúng bằng hạn cá nhân | Được ghi nhận đúng hạn và có biên nhận |
| AC02 | Nộp ngay sau hạn, chưa qua đóng nhận và được phép nộp trễ | Được tiếp nhận trễ theo hạn cá nhân, không dùng nhầm hạn chung |
| AC03 | Nộp đúng bằng đóng nhận; thử nộp mới sau mốc đó | Lần đầu được nhận; lần mới bị từ chối hoặc chuyển ngoại lệ đúng chính sách |
| AC04 | Yêu cầu gia hạn đang chờ duyệt, không có quyết định tạm thời | Hạn hiện tại không tự đổi |
| AC05 | Cấp gia hạn cho một nghĩa vụ | Chỉ người thuộc nghĩa vụ đó thấy hạn mới; người khác không thay đổi |
| AC06 | Người duyệt có quyền sửa kỹ thuật nhưng không có quyền học vụ | Không thể phê duyệt gia hạn |
| AC07 | Gửi lại cùng mã yêu cầu sau khi lần trước đã nhận | Trả cùng biên nhận, không đổi thời điểm và số lần nộp |
| AC08 | Chỉ tải tệp thành công, chưa xác nhận theo quy trình | Màn hình vẫn thể hiện chưa nộp chính thức |
| AC09 | Duyệt gia hạn không hồi tố sau một lần nộp trễ | Giữ phân loại cũ; quyết định và hạn mới có lịch sử riêng |
| AC10 | Có quyết định hồi tố hợp lệ | Tạo đánh giá lại có căn cứ, giữ lịch sử và chuyển tác động sang quy trình điểm |
| AC11 | Người học lại có bài cũ ở lần đăng ký trước | Không tự gắn bài cũ vào nghĩa vụ mới |
| AC12 | Hủy đăng ký hoặc miễn nghĩa vụ đã có bài nộp | Dừng quyền/nghĩa vụ theo quyết định nhưng không xóa bằng chứng cũ |
| AC13 | Hạn chung mới xung đột với hạn cá nhân | Phát hiện và xử lý theo quy tắc được duyệt, không âm thầm chọn ngày |
| AC14 | Người không có quyền xem hồ sơ hỗ trợ gia hạn | Không thấy lý do nhạy cảm hoặc tài liệu chứng minh |
| AC15 | Duyệt gia hạn và nộp bài đồng thời | Mỗi biên nhận chỉ rõ phiên bản hạn được dùng; không có kết quả nửa chừng |

Các bài kiểm tra biên nên dùng độ chính xác thời gian của hệ thống: một đơn vị nhỏ nhất trước mốc, đúng mốc và một đơn vị sau mốc. Nếu hệ thống lưu đến mili giây nhưng màn hình chỉ hiển thị phút, giao diện phải giải thích được kết quả chứ không khiến hai bài nhìn cùng giờ lại bị phân loại khác mà không có căn cứ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng hạn chung cho mọi người dù đã có gia hạn cá nhân | Báo cáo chỉ đọc cấu hình bài; người đã được duyệt bị ghi nhận trễ sai | Xác định nghĩa vụ và phiên bản hạn hiệu lực tại lúc nhận; lưu quyết định nguồn trên biên nhận |
| Yêu cầu vừa gửi đã làm hạn tự tăng | Gộp đề nghị với phê duyệt, khiến ngoại lệ chưa đủ thẩm quyền vẫn có hiệu lực | Giữ nguyên hạn khi đang xét; nếu cần bảo vệ tạm thời, tạo quyết định tạm có người duyệt và mốc hết hiệu lực |
| Coi tải tệp xong là nộp chính thức | Không tách bản nháp và hành động xác nhận; người học tưởng đã nộp nhưng không có bằng chứng | Hiển thị rõ trạng thái; chỉ báo nộp thành công khi có biên nhận theo quy tắc tiếp nhận |
| Mỗi lần gửi lại sau mất mạng tạo bài mới | Không tra mã yêu cầu đã xử lý; số lần nộp tăng và thời điểm có thể thành quá đóng nhận | Trả cùng biên nhận cho cùng yêu cầu có quyền tra cứu; tách rõ gửi lại với chủ động tạo phiên bản mới |
| Sửa thời điểm nộp cũ để biến bài trễ thành đúng hạn | Muốn hợp thức hóa hồi tố bằng sửa dữ liệu gốc; mất khả năng giải thích tranh chấp | Giữ thời điểm tiếp nhận, lập quyết định hồi tố có thẩm quyền và bản đánh giá lại liên kết kết quả cũ/mới |
| Chỉ dùng mã người học và học phần để tìm bài | Bỏ qua kỳ, lớp và lần đăng ký; bài ở lần học cũ bị lấy để hoàn thành nghĩa vụ học lại | Liên kết bài với đúng lần đăng ký; chỉ chuyển kết quả khi có quyết định công nhận nêu phạm vi |
| Công bố đáp án ngay khi hết hạn chung | Không kiểm tra cửa sổ gia hạn còn mở; người còn quyền nộp được thấy lời giải | Rà soát toàn bộ hạn cá nhân còn hiệu lực; xin quyết định về phạm vi công bố hoặc phương án đánh giá, không tự rút ngắn hạn |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định; không cộng dồn quyết định giữa các bài. Mọi thời điểm thuộc năm 2027, theo `UTC+07:00`, chính xác đến giây; đúng hạn và đúng đóng nhận đều được tính bao gồm. Trừ khi đề nêu khác, người học có nghĩa vụ hiệu lực, nội dung hợp lệ, không bị khóa và được phép nộp trễ đến đóng nhận.

### Bài 1. Phân loại tại các mốc biên

Bài `BT-A` mở nhận 01/06 lúc 08:00:00, hạn đúng hạn 02/06 lúc 20:00:00, đóng nhận 03/06 lúc 20:00:00. Không có ngoại lệ cá nhân. Ngọc nộp chính thức lúc 02/06 20:00:00; Huy nộp lúc 03/06 20:00:00; Vy thử nộp mới lúc 03/06 20:00:01. Mỗi người có một lần đăng ký riêng đang hiệu lực và chưa có biên nhận trước đó.

**Đầu ra:** Lập bảng ba dòng về được nhận hay bị từ chối, đúng/trễ nếu được nhận, và lý do. Tính độ trễ của Huy theo giờ; nêu có tạo một bài trễ thành công cho Vy không.

### Bài 2. Gia hạn không hồi tố và nộp lại

Bài `BT-B` có hạn 05/06 lúc 20:00, đóng nhận 06/06 lúc 20:00. Lan nộp phiên bản 1 lúc 05/06 21:00 và được nhận. Lúc 06/06 10:00, người có thẩm quyền ghi nhận gia hạn cá nhân: hạn mới 07/06 20:00, đóng nhận 08/06 20:00, hiệu lực ngay và **không hồi tố**. Chính sách cho phép tối đa hai phiên bản nộp chính thức và dùng phiên bản cuối được nhận để chấm. Lan nộp phiên bản 2 lúc 07/06 19:00.

**Đầu ra:** Ghi phân loại và căn cứ hạn cho từng biên nhận; chọn phiên bản để chấm. Giải thích vì sao không xóa hoặc sửa phân loại của phiên bản 1.

### Bài 3. Từ đăng ký đến nghĩa vụ bài tập

Tại cơ sở `CS-B`, bài `BT-C` thuộc học phần `EDU210`, lớp `EDU210-2702`, kỳ `2027-2`; các người học dùng chương trình `GD-K27-v2` và chính sách giao bài `ONLINE-CSB-v3`. Tiên quyết đã được quy trình đăng ký kiểm tra. Khi công bố, Phúc đã thắng suất cuối và có lần đăng ký `DK-P02` được xác nhận; Quân còn ở `CHO-Q02`. Mai học lại với `DK-M02` đang hiệu lực, có bài cũ trong `DK-M01` nhưng chưa có quyết định công nhận/chuyển kết quả. Chính sách chỉ giao cho lần đăng ký chính thức, không tự chuyển bài cũ.

**Đầu ra:** Lập bảng ba người về có phát sinh nghĩa vụ không, gắn hồ sơ nào, có được dùng bài cũ không. Liệt kê ba nhóm bằng chứng cần lưu để giải thích danh sách giao; không thiết kế lại cơ chế tranh suất ở LMS.

### Bài 4. Thiết kế hồ sơ cho quyết định đồng thời

Bài `BT-D` thuộc `LHP-D`, nghĩa vụ của `DK-D01`, tại `CS-D`, chương trình `GD-K27-v1`, chính sách `ONLINE-CSD-v1`. Hạn cũ 10/06 20:00, đóng nhận cũ 11/06 20:00. Nhật ký có thứ tự quyết định đáng tin cậy: sự kiện **101** nhận phiên bản 1 lúc 10/06 20:05; sự kiện **102** duyệt gia hạn hiệu lực ngay, không hồi tố, hạn mới 12/06 20:00 và đóng nhận 13/06 20:00; sự kiện **103** nhận phiên bản 2 lúc 10/06 20:06. Sự kiện 101 và 102 có thể cùng phút hiển thị, nhưng thứ tự trên xác định 101 dùng hạn cũ. Được phép nộp hai phiên bản; lấy bản cuối được nhận để chấm. Hồ sơ lý do gia hạn chứa thông tin nhạy cảm. Có đề nghị công bố đáp án lúc 11/06 09:00.

**Đầu ra:** Đề xuất bộ trường hồ sơ biên nhận đủ để giải thích hai kết quả, điền các giá trị quyết định cho hai phiên bản; nêu việc cần làm trước công bố đáp án. Viết hai tiêu chí nghiệm thu, một cho gửi lại sự kiện 101 cùng mã yêu cầu sau đóng nhận và một cho bảo vệ lý do nhạy cảm trước người học khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Ngọc được nhận đúng hạn vì thời điểm bằng hạn; Huy được nhận trễ **24 giờ** vì bằng đóng nhận nhưng sau hạn đúng một ngày trôi qua. Vy bị từ chối theo luồng thường vì vượt đóng nhận một giây, không tạo bài trễ thành công; có thể lưu dấu vết lượt bị từ chối để hỗ trợ tra cứu.
2. **Bài 2:** Phiên bản 1 trễ **1 giờ**, căn cứ hạn 05/06 20:00 và đóng nhận 06/06 20:00. Phiên bản 2 đúng hạn, căn cứ quyết định hiệu lực từ 06/06 10:00 với hạn 07/06 20:00 và đóng nhận 08/06 20:00. Chọn phiên bản 2 để chấm theo chính sách lấy lần cuối; phiên bản 1 vẫn giữ biên nhận và phân loại cũ vì quyết định mới không hồi tố. Chọn bài để chấm không phải xóa lịch sử nộp.
3. **Bài 3:** Phúc có nghĩa vụ gắn `BT-C` và `DK-P02`; Quân chưa có nghĩa vụ, không lấy mã chờ làm lần đăng ký chính thức; Mai có nghĩa vụ mới gắn `BT-C` và `DK-M02`, không tự dùng bài ở `DK-M01`. Đề không có bài cũ của Phúc nên không suy diễn quyền sử dụng. Ba nhóm bằng chứng: trạng thái/xác nhận đăng ký tại lúc giao, kể cả kết quả giữ suất và căn cứ tiên quyết; ngữ cảnh cơ sở, chương trình theo khóa, lớp, kỳ và chính sách áp dụng; bản ghi giao/miễn/chuyển kết quả cùng quyết định nguồn nếu có. Các bằng chứng này giải thích tại sao cùng thấy lớp trên LMS nhưng quyền và nghĩa vụ khác nhau.
4. **Bài 4:** Hồ sơ cần mã biên nhận/yêu cầu, bài và nghĩa vụ/lần đăng ký, lớp/kỳ liên quan, nội dung và số phiên bản, thời điểm nhận, thứ tự sự kiện, phiên bản hạn cùng hạn/đóng nhận, quyết định nguồn, cơ sở/chương trình/chính sách và kết quả. Phiên bản 1 dùng hạn cũ, trễ **5 phút**, nguồn cấu hình cũ; phiên bản 2 dùng quyết định 102, đúng hạn, nguồn gia hạn. Chọn phiên bản 2 để chấm nhưng không đánh giá lại 101 vì không hồi tố. Trước 11/06 09:00 phải trình người có thẩm quyền phương án hoãn/hạn chế công bố hoặc phương án đánh giá phù hợp vì quyền nộp còn đến 13/06 20:00, không tự cắt hạn. Hai tiêu chí mẫu: **Given** 101 đã có biên nhận và người gửi có quyền tra cứu, **When** gửi lại cùng mã sau đóng nhận, **Then** trả đúng biên nhận 101, giữ thời điểm và không tăng số lần nộp; **Given** người học khác không có quyền xem hồ sơ hỗ trợ, **When** xem danh sách hay chi tiết bài của mình, **Then** không đọc được lý do hoặc tệp chứng minh của `DK-D01`.

</details>

## Câu hỏi tự kiểm tra

1. Hạn nộp đúng hạn và đóng nhận giải quyết hai câu hỏi khác nhau nào?
2. Tại sao không chọn phiên bản hạn bằng cách lấy ngày muộn nhất hoặc chính sách mới nhất?
3. Dấu hiệu nghiệp vụ nào phân biệt “đã tải lên” với “đã nộp chính thức”?
4. Yêu cầu xem lại phân loại trễ khác phúc khảo điểm bài làm ở đâu?
5. Nếu một thành viên được gia hạn riêng, vì sao không tự áp hạn đó cho cả nhóm?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hạn đúng hạn dùng để phân loại đúng/trễ; đóng nhận xác định giới hạn tiếp nhận theo luồng thông thường. Vì có thể nhận bài trễ nên hai mốc không được gộp thành một.
2. Quyết định có thể đã hết hiệu lực, bị thu hồi, bị thay thế hoặc chỉ áp dụng cho một khóa/cơ sở khác. Phải chọn theo phạm vi, hiệu lực và thứ tự ưu tiên được duyệt, rồi lưu phiên bản đã dùng để giải thích kết quả.
3. Bài nộp chính thức có hành động xác nhận và biên nhận theo điều kiện tiếp nhận; tải lên có thể chỉ là bước lưu nháp. Không dùng trạng thái truyền tệp thành công thay cho bằng chứng hoàn tất nghĩa vụ.
4. Xem lại phân loại trễ kiểm tra thời điểm nhận và hạn/căn cứ áp dụng; phúc khảo xem xét việc đánh giá chất lượng bài theo quy trình điểm. Sửa nhãn trễ có thể tác động điểm nhưng không cho phép tự ghi đè điểm đã duyệt.
5. Quyết định cá nhân chỉ bao phủ nghĩa vụ đã nêu; mở rộng cho cả nhóm làm thay đổi quyền của người chưa được duyệt. Cần quyết định cho nhóm hoặc tách nghĩa vụ cá nhân và xử lý liên kết bài nộp, không tự lấy hạn lớn nhất.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi nghĩa vụ truy được bài giao, lớp, kỳ và đúng lần đăng ký; bài học lại không lấy nhầm bài cũ.
- [ ] Hồ sơ nêu cơ sở, chương trình theo khóa, phiên bản đề cương và chính sách áp dụng thay vì mặc định dùng bản mới nhất.
- [ ] Người chờ suất chưa bị giao nghĩa vụ; người được nhận muộn có quyết định giao bù/miễn và cửa sổ thực hiện hợp lệ.
- [ ] Mở nhận không sau hạn đúng hạn, hạn không sau đóng nhận; múi giờ và độ chính xác được hiển thị nhất quán.
- [ ] Mỗi trường hợp có đúng một phiên bản hạn hiệu lực; xung đột hạn chung/cá nhân có quy tắc và lịch sử xử lý.
- [ ] Yêu cầu đang xét không tự đổi hạn; quyền duyệt được kiểm tra theo lớp, loại ngoại lệ và thời điểm.
- [ ] Kiểm thử trước, đúng và sau hai mốc hạn/đóng nhận cho kết quả và lý do đúng chính sách.
- [ ] Gửi lại cùng mã yêu cầu có quyền tra cứu trả cùng biên nhận, không làm đổi thời điểm hoặc số lần nộp.
- [ ] Gia hạn hồi tố/không hồi tố có kết quả kiểm chứng riêng; đánh giá lại giữ cả bằng chứng ban đầu và quyết định nguồn.
- [ ] Công bố đáp án, thay đổi nhóm, công nhận tín chỉ và phúc khảo không âm thầm sửa quyền nộp hoặc điểm đã chốt; lý do nhạy cảm chỉ người có nhiệm vụ mới xem được.

## 13. Kết luận

Một quy trình giao bài đáng tin cậy phải nối được chuỗi **chương trình và chính sách áp dụng → lần đăng ký hợp lệ → nghĩa vụ bài tập → hạn hiệu lực → lần nộp có biên nhận → quyết định đánh giá**.

Ba nguyên tắc giữ cho chuỗi này nhất quán là:

1. Hạn nộp đúng hạn, đóng nhận và quyền nộp là các khái niệm riêng.
2. Gia hạn là quyết định có thẩm quyền, phạm vi và phiên bản, không chỉ là sửa một ngày trên lịch.
3. Mọi kết luận đúng hạn hoặc trễ phải truy được về bằng chứng tiếp nhận và quy tắc đã dùng, kể cả sau học lại, đổi hạn, sự cố hoặc xét lại.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách biểu diễn hạn và quyền nộp trên LMS, không thay thế quy chế và quyết định học vụ của cơ sở. Liên kết dẫn trang chính thức gốc; tìm theo tên mục để chọn đúng phiên bản đang sử dụng.

1. **[Moodle Docs](https://docs.moodle.org/) — Assignment settings và Assignment overrides.** Tra cứu phân biệt due date/cut-off date, hạn theo người/nhóm và khả năng ghi đè cấu hình bài; dùng để kiểm tra cách ánh xạ hạn hiệu lực vào công cụ.
2. **[Instructure — Canvas LMS Instructor Guide](https://www.instructure.com/), nhóm hướng dẫn Assignments.** Tra cứu giao bài cho đối tượng riêng và các mốc Due, Available from, Until; dùng để đối chiếu quyền truy cập với nghĩa vụ và hạn nộp, không suy ra thẩm quyền học vụ từ quyền chỉnh màn hình.
3. **[D2L Brightspace Community](https://community.d2l.com/), tài liệu Assignments / Special Access.** Tra cứu ngày hạn, cửa sổ sẵn sàng và ngoại lệ truy cập cho người học; dùng để rà soát cấu hình gia hạn cá nhân, tránh mở lại bài ngoài phạm vi được phê duyệt.
