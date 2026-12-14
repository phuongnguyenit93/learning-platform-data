# Phân biệt kết luận đã có bằng chứng với giả thuyết về nguyên nhân

Khi một phép kiểm thử thất bại, người kiểm thử thường nhìn thấy một hiện tượng trước khi biết nguyên nhân. Ví dụ: API trả HTTP 500, một đơn hàng bị tạo hai lần, màn hình không cập nhật trạng thái, hoặc test chỉ thất bại trên CI. Những điều này có thể được quan sát và ghi nhận. Nhưng câu nói “database bị lỗi”, “cache gây ra vấn đề” hoặc “developer sửa sai logic” đã là giả thuyết về nguyên nhân, trừ khi có bằng chứng đủ mạnh xác nhận.

Nếu báo cáo một giả thuyết như thể đó là sự thật, nhóm có thể điều tra sai hướng, sửa nhầm thành phần hoặc bỏ qua nguyên nhân thực. Nếu chỉ ghi triệu chứng mà không đưa ra giả thuyết có thể kiểm tra, việc điều tra lại thiếu định hướng. Người kiểm thử cần tách rõ **điều đã quan sát**, **kết luận được bằng chứng hỗ trợ**, **giả thuyết đang được xem xét** và **nguyên nhân đã được xác nhận**.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào tư duy dựa trên bằng chứng khi đánh giá kết quả test, điều tra failure và viết báo cáo lỗi có thể kiểm chứng.

Sau bài học, người học có thể:

- Phân biệt sự kiện quan sát được, dữ kiện, suy luận, giả thuyết và kết luận.
- Viết kết luận chỉ trong phạm vi bằng chứng hiện có.
- Đánh giá độ tin cậy, tính liên quan, tính đầy đủ và khả năng truy vết của bằng chứng.
- Tránh nhầm lẫn tương quan với quan hệ nhân quả.
- Đề xuất nhiều giả thuyết cạnh tranh và dự đoán có thể kiểm tra cho từng giả thuyết.
- Điều tra failure bằng cách bảo toàn bằng chứng, tái hiện, cô lập biến và kiểm tra có kiểm soát.
- Phân biệt nguyên nhân trực tiếp, yếu tố góp phần và điều kiện kích hoạt.
- Ghi rõ mức độ chắc chắn, phần chưa biết và bước xác minh tiếp theo trong bug report.
- Phân biệt mức độ nghiêm trọng của defect với độ ưu tiên xử lý.

## 1. Vì sao phải phân biệt bằng chứng và giả thuyết?

Một kết quả kiểm thử thường bắt đầu bằng một quan sát: expected khác actual, một assertion fail, một request timeout hoặc một bản ghi sai trạng thái. Quan sát là điểm xuất phát. Nguyên nhân thường nằm sâu hơn và có thể liên quan nhiều lớp như dữ liệu, code, cấu hình, dependency, mạng, concurrency hoặc môi trường.

Ví dụ:

- **Quan sát:** Trong lần chạy test T-104, API tạo đơn trả HTTP 500.
- **Kết luận có bằng chứng:** Request này không hoàn thành theo hợp đồng; response ghi nhận lỗi máy chủ.
- **Giả thuyết:** Lỗi có thể phát sinh khi truy vấn tồn kho gặp timeout.
- **Bằng chứng cần kiểm tra:** Trace của request, log truy vấn, thời gian phản hồi database và trạng thái dependency.
- **Nguyên nhân được xác nhận:** Chỉ khi bằng chứng liên kết được failure với timeout truy vấn trong đường xử lý cụ thể, sau khi loại trừ các khả năng cạnh tranh hợp lý.

Nếu báo ngay “database timeout làm API lỗi”, báo cáo có thể sai vì HTTP 500 cũng có thể do lỗi serialize response, lỗi mapping dữ liệu, exception trong business rule hoặc dependency khác.

### 1.1. Hậu quả khi biến giả thuyết thành sự thật

- Điều tra tập trung vào thành phần không liên quan.
- Nhóm sửa một triệu chứng nhưng defect gốc vẫn còn.
- Một workaround làm che failure mà không giải quyết rủi ro.
- Báo cáo chất lượng gây hiểu nhầm cho người ra quyết định.
- Các nhóm tranh luận về nhận định thay vì kiểm tra dữ liệu.
- Người báo cáo mất độ tin cậy khi giả thuyết bị bác bỏ.

### 1.2. Hậu quả khi không hình thành giả thuyết

Chỉ ghi “test fail” mà không nêu bối cảnh, phạm vi hoặc hướng kiểm tra cũng chưa đủ. Một giả thuyết tốt giúp xác định bằng chứng cần thu thập, nhưng phải được đánh dấu là giả thuyết và có cách kiểm chứng hoặc bác bỏ.

Mục tiêu không phải tránh suy luận. Mục tiêu là **gắn nhãn đúng cho từng mức độ hiểu biết** và không trình bày điều chưa được xác minh như một sự kiện.

## 2. Năm lớp thông tin cần phân biệt

### 2.1. Quan sát (observation)

Quan sát là điều trực tiếp được nhìn thấy hoặc đo được trong một lần chạy, với nguồn và điều kiện xác định.

Ví dụ:

- Response của request có status 500.
- Assertion so sánh expected 200 với actual 500 và fail.
- Log ghi exception có mã E-DB-07.
- Bản ghi đơn hàng có trạng thái PAYMENT_PENDING sau thao tác.
- Trace cho thấy span gọi Inventory Service mất 4,8 giây.

Quan sát cần kèm ngữ cảnh: test ID, build, môi trường, thời điểm, dữ liệu, request hoặc correlation ID. Một câu “hệ thống chậm” không phải quan sát đủ cụ thể nếu không có số đo, điểm đo và điều kiện tải.

### 2.2. Dữ kiện (fact)

Dữ kiện là thông tin đã được xác minh bằng nguồn đáng tin cậy trong phạm vi đã nêu. Dữ kiện có thể là một quan sát đã được đối chiếu hoặc một thông tin cấu hình có nguồn chuẩn.

Ví dụ:

- Build được kiểm thử có commit ID cụ thể.
- Request gửi tới endpoint A với payload đã lưu.
- Cấu hình timeout của client trong môi trường staging là 3 giây.
- Trong database snapshot tại thời điểm truy vấn, bản ghi X có trạng thái PENDING.

Dữ kiện cũng có phạm vi và thời điểm. Một bản ghi được đọc sau failure không tự động chứng minh trạng thái của nó trước failure.

### 2.3. Suy luận (inference)

Suy luận là diễn giải rút ra từ một hoặc nhiều dữ kiện. Suy luận có thể hợp lý nhưng vẫn cần phân biệt với điều quan sát trực tiếp.

Ví dụ:

- Trace cho thấy request mất phần lớn thời gian ở Inventory Service.
- Từ đó có thể suy luận Inventory Service là vùng cần điều tra ưu tiên.
- Nhưng chưa thể kết luận Inventory Service là nguyên nhân gốc nếu chưa biết span đó chờ mạng, chờ queue, chờ lock hay thực hiện truy vấn chậm.

### 2.4. Giả thuyết (hypothesis)

Giả thuyết là một lời giải thích có thể kiểm tra cho hiện tượng. Một giả thuyết hữu ích cần:

- Nêu cơ chế có thể tạo ra hiện tượng.
- Phù hợp với dữ kiện hiện có.
- Đưa ra dự đoán có thể quan sát nếu giả thuyết đúng.
- Có điều kiện hoặc phép thử có thể làm giả thuyết bị bác bỏ.

Ví dụ:

> Giả thuyết H1: Client của Inventory Service hết thời gian chờ khi database bận, khiến Order API trả HTTP 500.

Dự đoán có thể kiểm tra:

- Trace của request lỗi có span Inventory vượt timeout cấu hình.
- Log phía client ghi timeout cùng correlation ID.
- Database hoặc pool có chỉ số chờ tăng trong cùng thời điểm.
- Khi tái hiện với database ổn định và tải thấp, failure giảm hoặc không xuất hiện.

Ngay cả khi một số dự đoán đúng, cần đánh giá xem có giả thuyết khác giải thích cùng dữ kiện hay không.

### 2.5. Kết luận (conclusion)

Kết luận là phát biểu được hỗ trợ bởi bằng chứng đủ phù hợp với phạm vi và tiêu chí đã xác định. Kết luận có thể là:

- Failure đã được tái hiện.
- Hành vi thực tế vi phạm một điều khoản cụ thể.
- Một giả thuyết đã bị bác bỏ.
- Một nguyên nhân đã được xác nhận trong phạm vi điều tra.
- Chưa đủ bằng chứng để xác định nguyên nhân.

Kết luận tốt nêu rõ điều gì đã biết, bằng chứng nào hỗ trợ và điều gì vẫn chưa biết.

## 3. Triệu chứng, defect, failure và nguyên nhân

Các khái niệm này liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Triệu chứng (symptom) | Dấu hiệu quan sát được của vấn đề | API trả 500 hoặc màn hình hiển thị số dư sai |
| Error | Hành động hoặc trạng thái sai của con người/hệ thống tạo ra kết quả không đúng | Người dùng nhập nhầm đơn vị; developer hiểu sai quy tắc |
| Defect | Sai sót trong yêu cầu, thiết kế, code, dữ liệu hoặc cấu hình | Công thức tính phí dùng sai ngưỡng |
| Failure | Hành vi thực tế của hệ thống lệch khỏi hành vi mong đợi khi chạy | Khách bị tính phí cao hơn hợp đồng |
| Nguyên nhân (cause) | Yếu tố hoặc cơ chế tạo ra defect/failure | Điều kiện so sánh dùng sai toán tử tại ranh giới |

Một triệu chứng có thể có nhiều defect tiềm ẩn. Một defect có thể không tạo failure cho mọi đầu vào. Một failure có thể do nhiều điều kiện cùng xuất hiện. Vì vậy, báo cáo triệu chứng không đồng nghĩa đã tìm ra nguyên nhân.

### 3.1. Ví dụ một triệu chứng có nhiều nguyên nhân khả dĩ

Triệu chứng: người dùng không nhận được email xác nhận.

Các khả năng:

- Ứng dụng không tạo event.
- Event được tạo nhưng broker không nhận.
- Consumer không xử lý message.
- Email provider từ chối request.
- Email đã gửi nhưng vào spam hoặc bị hệ thống nhận chặn.
- Địa chỉ người nhận sai.
- Template render thất bại.

Nếu chỉ nhìn thấy email không có trong hộp thư, chưa thể kết luận provider bị lỗi. Cần xác định điểm cuối cùng có bằng chứng thành công và điểm đầu tiên có bằng chứng thất bại.

### 3.2. Nguyên nhân trực tiếp và yếu tố góp phần

Một failure có thể có:

- **Nguyên nhân trực tiếp:** cơ chế gần nhất tạo ra failure.
- **Yếu tố góp phần:** điều kiện làm lỗi dễ xảy ra hoặc tăng tác động.
- **Điều kiện kích hoạt:** đầu vào, tải hoặc thời điểm làm defect bộc lộ.
- **Lỗ hổng phát hiện:** thiếu kiểm tra, giám sát hoặc cảnh báo khiến vấn đề không được phát hiện sớm.

Ví dụ: truy vấn không có index là nguyên nhân trực tiếp làm query chậm; dữ liệu tăng nhanh là yếu tố góp phần; đợt tải cao là điều kiện kích hoạt; thiếu cảnh báo latency là lỗ hổng phát hiện. Chỉ nói “do tải cao” có thể che đi vấn đề thiết kế truy vấn.

## 4. Chất lượng của bằng chứng

Không phải mọi log, screenshot hoặc lời kể đều có sức nặng như nhau. Cần đánh giá bằng chứng theo mức độ liên quan, độ tin cậy, tính đầy đủ và khả năng truy vết.

### 4.1. Tính liên quan (relevance)

Bằng chứng phải liên quan trực tiếp tới claim đang kiểm tra.

Ví dụ:

- Claim: request A trả HTTP 500.
- Bằng chứng liên quan: response của đúng request A, có timestamp và correlation ID.
- Bằng chứng yếu hơn: một log lỗi bất kỳ trong cùng phút nhưng không có ID liên kết.

Một log cùng thời điểm chưa chắc thuộc cùng request.

### 4.2. Độ tin cậy (reliability)

Hỏi nguồn có tạo dữ liệu đúng và ổn định không:

- Log có thể bị mất, trễ hoặc ghi sai timezone không?
- Metric có sampling hoặc aggregation không?
- Screenshot có thuộc đúng build và tài khoản không?
- Database query có đọc replica trễ không?
- Test harness có thể làm thay đổi trạng thái đang quan sát không?

Không nên xem một nguồn là tuyệt đối. Khi claim quan trọng, đối chiếu nhiều nguồn độc lập.

### 4.3. Tính trực tiếp (directness)

Bằng chứng trực tiếp đo hoặc ghi nhận hành vi cần xác minh. Bằng chứng gián tiếp hỗ trợ suy luận nhưng có thể có nhiều cách giải thích.

Ví dụ:

- Trực tiếp: database transaction log cho thấy transaction bị rollback.
- Gián tiếp: người dùng không thấy bản ghi trên giao diện.

Giao diện không hiển thị có thể do cache, quyền, filter hoặc lỗi truy vấn; nó không tự chứng minh bản ghi chưa được lưu.

### 4.4. Tính đầy đủ (completeness)

Bằng chứng cần có đủ bối cảnh để hiểu:

- Ai hoặc thành phần nào thực hiện?
- Thao tác nào?
- Trên dữ liệu nào?
- Ở build và môi trường nào?
- Trước và sau thao tác trạng thái ra sao?
- Thời điểm và thứ tự sự kiện?

Một stack trace không có request ID hoặc build ID có thể khó liên kết với test failure.

### 4.5. Tính toàn vẹn và nguồn gốc (integrity and provenance)

Cần biết bằng chứng đến từ đâu và có bị thay đổi không:

- Lưu artifact gốc khi có thể.
- Ghi nguồn, thời điểm và người thu thập.
- Giữ correlation ID và test run ID.
- Không chỉnh sửa nội dung log rồi trình bày như dữ liệu gốc.
- Che thông tin nhạy cảm theo quy định nhưng ghi nhận việc đã che.
- Gắn bằng chứng với ticket hoặc test case.

### 4.6. Tính tái lập (reproducibility)

Bằng chứng mạnh hơn khi hiện tượng có thể được tái hiện trong điều kiện đã ghi. Tuy nhiên, không phải failure nào cũng tái hiện được; một sự cố production thoáng qua vẫn có thể có bằng chứng đáng tin cậy từ trace và audit.

Không được kết luận “không có defect” chỉ vì không tái hiện được. Kết luận chính xác hơn có thể là “chưa tái hiện được trong môi trường và điều kiện đã thử”.

## 5. Phân biệt tương quan và quan hệ nhân quả

Hai sự kiện xảy ra cùng lúc không chứng minh sự kiện này gây ra sự kiện kia.

Ví dụ:

- API lỗi tăng cùng lúc database CPU tăng.
- Sau khi triển khai build mới, tỷ lệ timeout tăng.
- Một thay đổi cấu hình xuất hiện trước failure.

Những quan sát này gợi ý hướng điều tra nhưng chưa đủ chứng minh nguyên nhân.

### 5.1. Tương quan (correlation)

Hai biến có xu hướng thay đổi cùng nhau. Tương quan có thể là dấu hiệu hữu ích, nhưng có thể do:

- A gây ra B.
- B gây ra A.
- Một yếu tố thứ ba gây ra cả A và B.
- Hai sự kiện chỉ tình cờ cùng xuất hiện.
- Cách thu thập hoặc tổng hợp dữ liệu tạo ra quan hệ giả.

### 5.2. Nhân quả (causation)

Một yếu tố có quan hệ nhân quả khi thay đổi yếu tố đó, trong điều kiện phù hợp, làm thay đổi kết quả theo cơ chế có thể giải thích.

Để củng cố kết luận nhân quả, cần:

- Trình tự thời gian hợp lý.
- Cơ chế kỹ thuật phù hợp.
- Bằng chứng liên kết giữa nguyên nhân và kết quả.
- Kiểm tra các yếu tố gây nhiễu.
- Thử nghiệm hoặc đối chứng khi có thể.
- Kết quả nhất quán khi lặp lại trong điều kiện tương đương.

### 5.3. Yếu tố gây nhiễu (confounder)

Một yếu tố thứ ba có thể ảnh hưởng cả điều kiện được xem là nguyên nhân và kết quả.

Ví dụ, trong giờ cao điểm, số request tăng và database CPU cũng tăng. Nếu API timeout trong cùng thời gian, chưa thể khẳng định CPU là nguyên nhân duy nhất. Có thể pool connection bị cạn do leak, một job batch chạy đồng thời hoặc dependency ngoài chậm.

### 5.4. Tránh kết luận từ một lần trùng thời điểm

Một deployment xuất hiện trước failure là bằng chứng về thứ tự thời gian, không tự động chứng minh deployment gây ra lỗi. Cần so sánh:

- Build trước và sau.
- Cấu hình trước và sau.
- Phạm vi request bị ảnh hưởng.
- Các dependency thay đổi cùng lúc.
- Tỷ lệ lỗi ở nhóm không dùng tính năng mới.
- Khả năng rollback hoặc tái hiện có kiểm soát.

Rollback làm lỗi biến mất có thể là bằng chứng mạnh cho mối liên hệ, nhưng vẫn cần kiểm tra các thay đổi khác đi kèm rollback.

## 6. Hình thành giả thuyết có thể kiểm tra

Một giả thuyết tốt không chỉ nói “có thể do X”. Nó phải đưa ra dự đoán có thể quan sát.

### 6.1. Cấu trúc giả thuyết

Có thể dùng mẫu:

> Nếu [cơ chế/điều kiện X] xảy ra, thì trong [phạm vi Y] chúng ta dự đoán sẽ quan sát [tín hiệu Z], vì [lý do kỹ thuật].

Ví dụ:

> Nếu pool connection bị cạn, các request tạo đơn mới sẽ chờ lấy connection, thời gian chờ tăng và log sẽ ghi lỗi acquire timeout trong cùng khoảng thời gian.

### 6.2. Giả thuyết cần có cách bác bỏ

Một giả thuyết không thể kiểm tra hoặc luôn giải thích mọi kết quả không giúp điều tra. Cần nêu điều gì sẽ làm giả thuyết yếu đi hoặc bị bác bỏ.

Ví dụ:

- H1: pool connection cạn.
- Dự đoán: pool active đạt giới hạn, pending acquire tăng và log ghi timeout.
- Bằng chứng bác bỏ: trong các request lỗi, pool còn nhiều connection rảnh và không có acquire timeout; trace cho thấy failure xảy ra trước khi truy cập database.

### 6.3. Dùng nhiều giả thuyết cạnh tranh

Không dừng ở lời giải thích đầu tiên. Với API 500, có thể lập:

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng cần thu |
| --- | --- | --- |
| H1: Database timeout | Query hoặc acquire connection vượt timeout | Trace, DB metrics, pool metrics, log |
| H2: Response serialization lỗi | Business operation hoàn tất nhưng serialize response thất bại | Stack trace, payload, serializer log |
| H3: Dependency inventory lỗi | Span gọi Inventory fail hoặc timeout | Distributed trace, dependency log |
| H4: Dữ liệu đầu vào không được validate | Request cụ thể đi tới nhánh xử lý dữ liệu không hợp lệ | Payload, validation log, test tái hiện |

Giả thuyết không nhất thiết loại trừ nhau. Có thể nhiều yếu tố cùng góp phần.

### 6.4. Xếp thứ tự giả thuyết

Có thể ưu tiên theo:

- Mức phù hợp với dữ kiện.
- Mức tác động nếu đúng.
- Khả năng kiểm tra nhanh và an toàn.
- Mức độ phân biệt được với giả thuyết khác.
- Chi phí thu thập bằng chứng.

Không xếp hạng chỉ theo kinh nghiệm cá nhân hoặc tên thành phần quen thuộc.

## 7. Quy trình điều tra failure dựa trên bằng chứng

Điều tra tốt bắt đầu bằng bảo toàn thông tin, sau đó kiểm tra từng giả thuyết bằng các bước có thể giải thích.

### Bước 1: Ghi nhận hiện tượng trước khi thay đổi môi trường

Lưu:

- Test ID hoặc ticket.
- Build, commit và môi trường.
- Thời điểm có timezone.
- Dữ liệu đầu vào và trạng thái ban đầu.
- Expected và actual.
- Request/response hoặc thao tác.
- Log, trace, screenshot và correlation ID.

Không reset database, xóa queue hoặc chạy lại thao tác có side effect trước khi lưu bằng chứng cần thiết.

### Bước 2: Xác minh failure và phạm vi

Xác định:

- Test có thực sự chạy không?
- Assertion nào fail?
- Failure có xuất hiện ở một test hay nhiều test?
- Chỉ xảy ra ở một môi trường, một tenant hay một loại dữ liệu?
- Có thay đổi code hoặc cấu hình gần thời điểm bắt đầu không?

Phân biệt test error do harness với product failure.

### Bước 3: Tái hiện có kiểm soát

Chạy lại cùng build, dữ liệu và cấu hình. Nếu hiện tượng không lặp lại, giữ nguyên kết luận “chưa tái hiện được” và xem xét nguồn biến động như thời gian, concurrency hoặc dependency.

Không thay đổi nhiều biến cùng lúc vì sẽ khó biết yếu tố nào ảnh hưởng.

### Bước 4: Xác định ranh giới đầu tiên có dấu hiệu sai

Theo dõi luồng qua các lớp:

- Client hoặc UI.
- API gateway.
- Service nghiệp vụ.
- Database.
- Message broker.
- Consumer.
- Provider bên ngoài.

Tìm điểm đầu tiên có bằng chứng lệch khỏi hợp đồng. Đây là nơi cần điều tra sâu, nhưng chưa chắc là nguyên nhân gốc.

### Bước 5: Lập giả thuyết và dự đoán

Viết ít nhất các khả năng hợp lý nhất. Với mỗi giả thuyết, ghi:

- Cơ chế.
- Dữ kiện đang hỗ trợ.
- Dữ kiện còn thiếu.
- Dự đoán có thể quan sát.
- Kết quả nào sẽ bác bỏ.

### Bước 6: Thực hiện phép kiểm tra phân biệt

Ưu tiên phép kiểm tra giúp phân biệt các giả thuyết, không chỉ thu thập thêm dữ liệu chung.

Ví dụ:

- So sánh request lỗi và request thành công.
- Chạy cùng payload trên build trước và sau.
- Kiểm tra dependency trực tiếp bằng health/trace.
- Tái hiện với dữ liệu nhỏ hơn.
- Thay một cấu hình duy nhất trong môi trường thử nghiệm.
- Dùng fault injection an toàn để xác minh đường xử lý timeout.

### Bước 7: Cập nhật kết luận

Khi có bằng chứng mới:

- Giữ giả thuyết được hỗ trợ.
- Hạ mức tin cậy nếu bằng chứng mâu thuẫn.
- Bác bỏ giả thuyết không còn phù hợp.
- Mở giả thuyết mới nếu xuất hiện dữ kiện mới.
- Ghi rõ điều chưa thể xác định.

Không giữ giả thuyết cũ chỉ vì đã đầu tư thời gian điều tra.

### Bước 8: Xác nhận bản sửa

Sau khi sửa:

- Chạy test tái hiện failure.
- Kiểm tra assertion liên quan.
- Chạy hồi quy ở boundary bị ảnh hưởng.
- Kiểm tra các giả thuyết đã bị loại trừ nếu có rủi ro.
- Xác minh trạng thái và side effect.
- Theo dõi nếu lỗi phụ thuộc tải hoặc thời gian.

Một bản sửa làm test Pass một lần chưa chứng minh nguyên nhân đã được xử lý hoàn toàn.

## 8. Chọn bằng chứng và công cụ quan sát

### 8.1. Test result và assertion

Test report có thể cho biết:

- Test nào fail.
- Assertion nào fail.
- Expected và actual.
- Stack trace.
- Test duration.
- Retry hoặc skip.

Đây là điểm khởi đầu. Cần liên kết với dữ liệu và trạng thái của sản phẩm để hiểu nguyên nhân.

### 8.2. Log có cấu trúc

Log hữu ích khi có:

- Timestamp có timezone hoặc quy ước rõ.
- Severity.
- Service và version.
- Request/correlation ID.
- Mã lỗi ổn định.
- Trường ngữ cảnh không nhạy cảm.

Một dòng log “operation failed” không đủ nếu không biết operation nào, request nào và bước nào.

### 8.3. Metrics

Metric cho biết xu hướng và phạm vi:

- Error rate.
- Latency p50/p95/p99.
- Queue depth.
- Connection pool usage.
- CPU/memory.
- Retry count.
- Throughput.

Metric tổng hợp có thể chỉ ra vùng bất thường nhưng không tự giải thích request cụ thể. Ghép metric với trace và log khi cần.

### 8.4. Distributed tracing

Trace liên kết các span qua nhiều service. Nó giúp xác định:

- Request đi qua thành phần nào.
- Span nào chiếm thời gian.
- Dependency nào trả lỗi.
- Thứ tự gọi và thời lượng.

Trace có thể bị sampling hoặc thiếu instrumentation. Không thấy span không đồng nghĩa chắc chắn thao tác không xảy ra.

### 8.5. Database và message evidence

Với dữ liệu:

- Truy vấn bản ghi liên quan.
- Kiểm tra trạng thái trước và sau.
- Kiểm tra transaction hoặc audit nếu có.
- Xác minh không có bản ghi trùng.

Với message:

- Event ID và correlation ID.
- Payload và schema version.
- Thời điểm publish/consume.
- Retry/dead-letter state.
- Side effect ở consumer.

Chỉ có log publisher không chứng minh consumer đã xử lý thành công.

### 8.6. Screenshot, video và thao tác người dùng

Với UI, ghi:

- URL hoặc route.
- Tài khoản/role test.
- Build và browser.
- Kích thước viewport.
- Các thao tác theo thứ tự.
- Screenshot/video tại thời điểm lỗi.
- Console và network trace nếu phù hợp.

Ảnh chụp là bằng chứng về giao diện ở một thời điểm, không tự chứng minh trạng thái backend.

## 9. Đánh giá bằng chứng mâu thuẫn

Đôi khi các nguồn không đồng nhất:

- UI hiển thị PAID nhưng database ghi PENDING.
- API trả thành công nhưng event không có trong broker.
- Log ghi request thành công nhưng client nhận timeout.
- Metric cho thấy error rate tăng nhưng test tái hiện không được.

Không nên chọn nguồn phù hợp với giả thuyết yêu thích. Hãy kiểm tra semantics và thời điểm của từng nguồn.

### 9.1. Xác định nguồn có thẩm quyền

Mỗi loại claim có nguồn phù hợp:

- Trạng thái commit: database hoặc transaction evidence.
- Phản hồi API: response thực tế của request.
- Event đã được consumer xử lý: trạng thái consumer hoặc side effect tương ứng.
- Nội dung người dùng nhìn thấy: UI tại thời điểm quan sát.
- Latency: metric/trace với cách đo đã xác định.

Nguồn có thẩm quyền phụ thuộc kiến trúc và hợp đồng. Một replica trễ có thể không phù hợp để xác minh trạng thái mới nhất.

### 9.2. Kiểm tra thứ tự thời gian

Đồng hồ giữa các máy có thể lệch. Khi so sánh log:

- Xác định timezone.
- Kiểm tra clock skew.
- Dùng correlation ID và sequence number nếu có.
- Không suy ra thứ tự chỉ từ timestamp có độ chính xác thấp.
- Xem xét event timestamp khác với processing timestamp.

### 9.3. Ghi rõ mâu thuẫn chưa giải quyết

Nếu UI và database cho kết quả khác nhau mà chưa xác định được nguồn nào phản ánh trạng thái đúng, hãy ghi:

> Hiện có hai nguồn quan sát không nhất quán. UI hiển thị PAID tại thời điểm X; truy vấn database trên replica R ghi PENDING tại thời điểm Y. Chưa đủ bằng chứng để kết luận trạng thái giao dịch đã commit. Cần đối chiếu primary database và transaction log.

Đây là báo cáo hữu ích hơn việc chọn một nguồn và bỏ qua nguồn còn lại.

## 10. Mức độ chắc chắn và cách diễn đạt

Không phải kết luận nào cũng có cùng mức tin cậy. Có thể dùng thang mô tả nội bộ, miễn nhóm thống nhất ý nghĩa và không biến nó thành xác suất giả tạo.

| Mức | Cách diễn đạt | Khi phù hợp |
| --- | --- | --- |
| Quan sát trực tiếp | “Đã quan sát…” | Có artifact hoặc nguồn ghi nhận trực tiếp |
| Được hỗ trợ mạnh | “Bằng chứng hiện có cho thấy…” | Nhiều nguồn phù hợp, ít giải thích cạnh tranh |
| Có khả năng | “Có khả năng…” | Một giả thuyết phù hợp nhưng còn thiếu xác minh |
| Chưa xác định | “Chưa đủ bằng chứng để kết luận…” | Nhiều khả năng còn mở hoặc nguồn quan sát thiếu |
| Đã bác bỏ trong phạm vi | “Giả thuyết X không phù hợp với…” | Có phép kiểm tra đủ sức bác bỏ trong phạm vi xác định |

### 10.1. Dùng từ ngữ chính xác

Nên viết:

- “Request R trả HTTP 500 trong 3 lần chạy tại staging.”
- “Trace ghi nhận span Inventory chiếm 4,8 giây.”
- “Giả thuyết hiện tại là timeout ở Inventory client.”
- “Chưa có bằng chứng xác nhận database là nguyên nhân.”
- “Sau khi tắt feature flag trong staging, failure không tái hiện trong 20 lần thử; kết quả này hỗ trợ giả thuyết liên quan flag nhưng chưa chứng minh flag là nguyên nhân duy nhất.”

Tránh viết:

- “Database chắc chắn bị lỗi” khi chỉ thấy API 500.
- “Code mới gây ra lỗi” chỉ vì lỗi xuất hiện sau deployment.
- “Đã fix triệt để” sau một lần chạy Pass.
- “Không có lỗi” chỉ vì không tái hiện được.

### 10.2. Không dùng phần trăm tin cậy tùy tiện

Không nên ghi “90% chắc chắn do cache” nếu không có phương pháp định lượng và dữ liệu hỗ trợ. Dùng mô tả định tính và nêu bằng chứng, điều chưa biết cùng phép kiểm tra tiếp theo.

### 10.3. Phân biệt kết luận kỹ thuật với quyết định quản lý rủi ro

Một nhóm có thể quyết định phát hành dù nguyên nhân chưa được xác định, dựa trên phạm vi ảnh hưởng, workaround, monitoring và kế hoạch theo dõi. Đó là quyết định chấp nhận rủi ro, không phải bằng chứng defect đã được sửa.

## 11. Kỹ thuật phân tích nguyên nhân

Các kỹ thuật dưới đây giúp tổ chức suy luận. Chúng không tự tạo ra bằng chứng; kết quả phân tích cần được kiểm tra bằng dữ liệu.

### 11.1. Five Whys

Hỏi “vì sao?” nhiều lần để đi từ triệu chứng tới các điều kiện sâu hơn.

Ví dụ minh họa:

1. Vì sao đơn bị tạo trùng? Vì hai request đều tạo bản ghi.
2. Vì sao cả hai request đều được chấp nhận? Vì cả hai cùng đọc thấy chưa có đơn.
3. Vì sao kiểm tra trước khi insert không ngăn được? Vì kiểm tra và insert không được bảo vệ bởi cơ chế nguyên tử.
4. Vì sao database không chặn? Vì chưa có constraint duy nhất phù hợp.
5. Vì sao thiếu constraint? Vì thiết kế chỉ xem xét request tuần tự.

Chuỗi này là một hướng phân tích, không phải kết luận tự động. Cần kiểm tra trace, transaction, schema và khả năng tái hiện đồng thời. Không phải mọi vấn đề đều có đúng năm nguyên nhân.

### 11.2. Fishbone (Ishikawa)

Sắp xếp nguyên nhân khả dĩ theo nhóm để tránh chỉ tập trung vào code:

- Con người/quy trình.
- Phương pháp.
- Code/thiết kế.
- Dữ liệu.
- Môi trường/cấu hình.
- Máy móc/hạ tầng.
- Dependency/nhà cung cấp.

Fishbone giúp mở rộng giả thuyết, không chứng minh nhánh nào đúng.

### 11.3. Fault tree

Bắt đầu từ failure ở đỉnh và phân rã thành điều kiện cần hoặc kết hợp điều kiện. Ví dụ, “không gửi được xác nhận” có thể xảy ra khi event không được tạo, broker không nhận, consumer không xử lý hoặc provider từ chối.

Fault tree giúp xác định các nhánh cần bằng chứng. Cần chú ý quan hệ AND/OR và điều kiện phụ thuộc; không coi mọi nhánh là nguyên nhân đồng thời.

### 11.4. Phân tích thay đổi (change analysis)

So sánh thay đổi trước và sau khi failure bắt đầu:

- Code.
- Cấu hình.
- Schema và migration.
- Dependency version.
- Feature flag.
- Dữ liệu hoặc tải.
- Hạ tầng và certificate.

Một thay đổi gần thời điểm failure là ứng viên điều tra, không tự động là nguyên nhân. Cần chứng minh đường liên hệ.

## 12. Ví dụ thực hành: API trả lỗi 500 sau deployment

### 12.1. Báo cáo ban đầu chỉ dựa trên quan sát

**Bối cảnh:** Build B-208 được triển khai lên staging. Test API tạo đơn chạy với payload hợp lệ.

**Quan sát:**

- Test case ORD-API-014 fail.
- Request ID: RQ-771.
- API trả HTTP 500.
- Response có mã lỗi INTERNAL_ERROR.
- Log cùng correlation ID ghi exception tại bước xử lý inventory.

**Kết luận hiện tại:** Request tạo đơn không hoàn thành theo hợp đồng. Log cho thấy exception xuất hiện trong đường xử lý inventory.

### 12.2. Giả thuyết cạnh tranh

- H1: Inventory Service timeout.
- H2: Response của Inventory Service thiếu trường bắt buộc.
- H3: Dữ liệu sản phẩm tham chiếu không tồn tại.
- H4: Bản build mới thay đổi cách deserialize response.

### 12.3. Phép kiểm tra

- Xem distributed trace của RQ-771.
- Đối chiếu response Inventory Service.
- Kiểm tra schema version và payload.
- Chạy cùng payload trên build trước.
- Chạy adapter test với response mẫu đã xác nhận.
- Kiểm tra dữ liệu sản phẩm trên nguồn có thẩm quyền.

### 12.4. Cập nhật sau khi có bằng chứng

Giả sử trace cho thấy Inventory Service trả response trong 40 ms, nhưng response thiếu trường stockVersion; log deserialize ghi lỗi mapping. Khi đó:

- H1 timeout bị bác bỏ trong request này.
- H2 hoặc H4 được hỗ trợ.
- Cần so sánh schema provider và consumer để xác định bên nào vi phạm contract.

Chỉ khi xác minh schema và mapping mới có thể kết luận defect cụ thể. Không nên viết “Inventory Service chậm” vì bằng chứng cho thấy response đến nhanh.

## 13. Ví dụ thực hành: test chỉ fail trên CI

### 13.1. Quan sát

- Test PAYMENT-RETRY-006 Pass trên máy developer.
- Test fail ngẫu nhiên trên CI.
- Code và payload giống nhau.
- Failure thường xảy ra khi chạy song song.

### 13.2. Các giả thuyết

- H1: Hai test dùng chung idempotency key.
- H2: Test đọc trạng thái trước khi worker cập nhật.
- H3: Dependency sandbox giới hạn tốc độ.
- H4: Clock của CI khác timezone giả định trong test.

### 13.3. Bằng chứng phân biệt

- Ghi test run ID và idempotency key.
- Chạy test riêng và song song.
- Thu log worker và timestamp có timezone.
- Kiểm tra response rate limit của sandbox.
- Cố định clock và fixture.

Nếu test chỉ fail khi chạy song song và hai test dùng cùng key, H1 được hỗ trợ mạnh. Cần tạo key riêng cho mỗi test run và kiểm tra retry không tạo side effect trùng. Không nên kết luận CI “không ổn định” khi đã có một điều kiện dùng chung cụ thể.

## 14. Viết bug report tách sự thật và giả thuyết

Một bug report nên giúp người khác tái hiện failure mà không phải chấp nhận ngay nhận định nguyên nhân của người báo cáo.

### 14.1. Cấu trúc đề xuất

1. **Tiêu đề:** mô tả hành vi sai và điều kiện nổi bật.
2. **Môi trường:** build, môi trường, thiết bị, cấu hình.
3. **Tiền điều kiện:** trạng thái và dữ liệu ban đầu.
4. **Các bước tái hiện:** thao tác cụ thể theo thứ tự.
5. **Expected result:** kết quả theo yêu cầu hoặc hợp đồng.
6. **Actual result:** kết quả đã quan sát.
7. **Evidence:** test report, request/response, log, trace, screenshot, dữ liệu.
8. **Phạm vi ảnh hưởng:** chức năng, người dùng, dữ liệu hoặc môi trường liên quan.
9. **Giả thuyết:** các khả năng và mức độ hỗ trợ hiện tại.
10. **Điều chưa biết:** phần cần điều tra tiếp.

### 14.2. Ví dụ tiêu đề

Tốt:

> API tạo đơn trả HTTP 500 khi payload có sản phẩm P-101 trên build B-208.

Quá suy đoán:

> Database lỗi làm hỏng chức năng tạo đơn.

Tiêu đề tốt mô tả hành vi và điều kiện có thể xác minh. Phần nguyên nhân có thể được bổ sung sau khi điều tra.

### 14.3. Ví dụ phần giả thuyết

~~~text
Giả thuyết hiện tại:
H1: Consumer không tương thích với schema Inventory response mới.

Bằng chứng hỗ trợ:
- Trace của request RQ-771 cho thấy Inventory trả response thành công.
- Log cùng correlation ID ghi lỗi deserialize tại trường stockVersion.

Bằng chứng còn thiếu:
- Contract version được provider triển khai trên staging.
- So sánh schema consumer và provider ở build B-208.

Giả thuyết thay thế:
- Payload bị biến đổi bởi adapter hoặc gateway trước khi tới consumer.

Bước xác minh tiếp theo:
- Lưu response tại ranh giới adapter và so sánh với schema được version hóa.
~~~

### 14.4. Không gắn nhãn nguyên nhân gốc quá sớm

Trường root cause chỉ nên được điền khi đã có bằng chứng. Trước đó có thể ghi “đang điều tra” hoặc “chưa xác định”. Nếu công cụ quản lý lỗi bắt buộc nhập một giá trị, hãy dùng lựa chọn trung tính được quy ước thay vì chọn một nguyên nhân phỏng đoán.

## 15. Severity và priority không phải bằng chứng nguyên nhân

Mức độ nghiêm trọng (severity) mô tả tác động của defect. Độ ưu tiên (priority) mô tả mức khẩn cấp xử lý theo bối cảnh sản phẩm và kế hoạch.

Ví dụ:

- Một defect hiếm nhưng có thể làm mất dữ liệu có severity cao.
- Một lỗi chính tả ở trang ít truy cập có severity thấp nhưng có thể được ưu tiên cao trước một chiến dịch ra mắt.
- Một lỗi môi trường staging có thể chặn kiểm thử release, khiến priority tăng dù tác động production chưa được xác định.

Không dùng severity hoặc priority để suy ra nguyên nhân. “P1” không có nghĩa đã xác định được root cause; “low priority” không có nghĩa bằng chứng yếu hoặc defect không tồn tại.

## 16. Những sai lầm thường gặp khi viết kết luận

- **Khẳng định nguyên nhân từ triệu chứng:** thấy 500 rồi ghi database hỏng.
- **Nhầm tương quan với nhân quả:** lỗi xuất hiện sau deployment nên mặc định build mới gây lỗi.
- **Chọn giả thuyết đầu tiên:** bỏ qua các cách giải thích khác.
- **Không ghi nguồn bằng chứng:** người đọc không thể kiểm tra lại.
- **Thiếu thời điểm và ID liên kết:** log không gắn được với request hoặc test run.
- **Suy luận từ dữ liệu thiếu:** không thấy event trong log rồi kết luận event không được phát.
- **Bỏ qua clock skew và sampling:** diễn giải sai thứ tự hoặc sự vắng mặt của tín hiệu.
- **Không phân biệt môi trường:** kết quả sandbox bị suy rộng thành production.
- **Dùng ngôn ngữ tuyệt đối:** “luôn”, “chắc chắn”, “đã fix triệt để” khi phạm vi kiểm tra hẹp.
- **Không cập nhật giả thuyết:** tiếp tục theo nhận định cũ dù bằng chứng mới mâu thuẫn.
- **Đổ lỗi cá nhân:** thay vì mô tả cơ chế, điều kiện và lỗ hổng quy trình.
- **Đánh đồng không tái hiện với không có lỗi:** bỏ qua failure hiếm hoặc phụ thuộc tải.

## 17. Checklist đánh giá kết luận và giả thuyết

### Quan sát và dữ kiện

- [ ] Đã ghi expected và actual cụ thể.
- [ ] Có test ID, build, môi trường, dữ liệu và thời điểm.
- [ ] Bằng chứng có nguồn, correlation ID hoặc liên kết phù hợp.
- [ ] Đã phân biệt quan sát trực tiếp với suy luận.
- [ ] Đã đánh giá độ tin cậy và giới hạn của nguồn dữ liệu.

### Giả thuyết

- [ ] Giả thuyết được ghi nhãn rõ, không trình bày như sự thật.
- [ ] Có cơ chế giải thích và dự đoán có thể quan sát.
- [ ] Có giả thuyết cạnh tranh hợp lý.
- [ ] Có phép kiểm tra có thể hỗ trợ hoặc bác bỏ.
- [ ] Đã xem xét yếu tố gây nhiễu và quan hệ thời gian.

### Kết luận và báo cáo

- [ ] Kết luận chỉ nằm trong phạm vi bằng chứng.
- [ ] Mức độ chắc chắn được diễn đạt phù hợp.
- [ ] Điều chưa biết và bước tiếp theo được ghi rõ.
- [ ] Nguyên nhân gốc chỉ được xác nhận khi có bằng chứng đủ mạnh.
- [ ] Severity và priority được đánh giá riêng với nguyên nhân.
- [ ] Bằng chứng nhạy cảm được che đúng cách nhưng vẫn giữ khả năng truy vết.

## Kết luận

Khi kiểm thử thất bại, điều đầu tiên có thể khẳng định thường là hiện tượng đã quan sát trong một điều kiện cụ thể. Nguyên nhân là một lời giải thích cần được kiểm tra, không phải điều tự động suy ra từ triệu chứng. Hãy tách observation, fact, inference, hypothesis và conclusion; đánh giá nguồn bằng chứng theo tính liên quan, độ tin cậy, tính trực tiếp, đầy đủ và khả năng truy vết; đồng thời xem xét giả thuyết cạnh tranh và yếu tố gây nhiễu. Điều tra có kiểm soát cần bảo toàn bằng chứng, tái hiện, xác định ranh giới đầu tiên sai, kiểm tra dự đoán và cập nhật kết luận khi dữ kiện thay đổi. Bug report tốt mô tả expected, actual và bằng chứng trước, sau đó mới nêu giả thuyết cùng phần chưa biết. Cách làm này giúp nhóm tìm đúng nguyên nhân, tránh sửa nhầm và đưa ra quyết định chất lượng dựa trên mức độ chắc chắn thực tế.
