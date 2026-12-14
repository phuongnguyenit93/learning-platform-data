# Kết quả mong đợi, kết quả thực tế và căn cứ so sánh

Một API tạo đơn hàng trả mã HTTP 201. Nhìn qua, yêu cầu có vẻ thành công. Nhưng đơn có thật sự được lưu không? Tổng tiền có đúng không? Tồn kho có bị trừ hai lần? Email xác nhận có được gửi nhầm cho người khác? Nếu người dùng gửi lại request sau khi mất kết nối, hệ thống có tạo thêm đơn thứ hai? Mã HTTP chỉ là một phần của kết quả; để kết luận ca kiểm thử đạt hay không, nhóm cần xác định **điều gì phải xảy ra, điều gì đã thực sự xảy ra và dựa vào đâu để so sánh hai bên**.

Trong kiểm thử phần mềm, **kết quả mong đợi (expected result)** mô tả trạng thái hoặc hành vi đúng theo yêu cầu và điều kiện của ca. **Kết quả thực tế (actual result)** là điều quan sát được khi thực thi. **Căn cứ so sánh (test oracle / comparison basis)** là nguồn quy tắc, dữ liệu tham chiếu, phép tính, hợp đồng hoặc phương pháp giúp xác định actual có phù hợp expected hay không.

Ba khái niệm này là nền tảng của việc đánh giá test case. Nếu expected mơ hồ, actual thu không đúng nguồn hoặc oracle phụ thuộc chính logic đang được kiểm tra, test có thể báo PASS giả hoặc FAIL giả. Bài học hướng dẫn cách viết expected có thể kiểm chứng, thu actual đủ ngữ cảnh, chọn oracle độc lập và so sánh phù hợp với dữ liệu, trạng thái, thời gian và hệ thống phân tán.

Bài học thuộc chương **Ca kiểm thử và bộ kiểm** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Nội dung bài này tập trung vào bằng chứng và phán định kết quả, để mỗi verdict có thể giải thích, tái hiện và truy vết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt expected result, actual result, test oracle, observation, evidence và verdict.
2. Viết expected cụ thể, đo được hoặc quan sát được, bao gồm kết quả chính, hậu trạng thái và side effect quan trọng.
3. Chọn oracle từ yêu cầu, tiêu chí chấp nhận, hợp đồng, quy tắc nghiệp vụ, dữ liệu tham chiếu, bất biến hoặc đánh giá chuyên môn.
4. Thu actual từ response, giao diện, database, log, trace, file, message queue và các nguồn có thẩm quyền.
5. Chọn cách so sánh chính xác, theo ngưỡng, theo cấu trúc, theo trạng thái hoặc theo phân phối thống kê.
6. Xử lý thời gian, số thập phân, thứ tự, dữ liệu ngẫu nhiên, eventual consistency và các kết quả không xác định.
7. Phân biệt FAIL với BLOCKED, INCONCLUSIVE, lỗi thực thi và test flaky.
8. Ghi nhận defect bằng expected, actual, bước tái hiện, evidence và tác động.
9. Thiết kế assertion tự động hoặc bước kiểm tra thủ công mà không tạo oracle phụ thuộc sai vào implementation.

## 1. Ba thành phần cốt lõi của một kết luận kiểm thử

### 1.1. Expected result – kết quả mong đợi

Expected result trả lời câu hỏi: **nếu phần mềm hoạt động đúng theo yêu cầu trong điều kiện đã xác định, điều gì phải xảy ra?**

Expected có thể mô tả:

- Giá trị trả về hoặc nội dung hiển thị.
- Trạng thái của một đối tượng trước và sau hành động.
- Bản ghi được tạo, cập nhật hoặc không được thay đổi.
- Sự kiện, thông báo hoặc side effect cần phát sinh.
- Hành vi từ chối, mã lỗi và giới hạn thông tin được tiết lộ.
- Thời gian, throughput, độ trễ hoặc ngưỡng tài nguyên.
- Hành vi phục hồi sau timeout, retry hoặc gián đoạn.
- Điều người dùng có thể hiểu và hoàn thành trong một nhiệm vụ.

Expected không nên chỉ ghi “thành công”, “đúng”, “hiển thị tốt” hoặc “không có lỗi”. Những từ này chưa xác định điều gì được kiểm tra và bằng chứng nào đủ để kết luận.

Ví dụ expected yếu:

> Đặt hàng thành công.

Expected rõ hơn:

> Với khách hàng ACTIVE, giỏ hàng có một sản phẩm còn tồn và thanh toán sandbox trả SUCCESS, hệ thống tạo đúng một đơn ở trạng thái CONFIRMED, tổng tiền bằng 245.000 VND theo quy tắc giá đã duyệt, tồn kho giảm đúng hai đơn vị và response trả về order ID có thể truy vấn. Không tạo thêm đơn hoặc giao dịch khi gửi lại cùng yêu cầu với idempotency key hợp lệ.

Expected thứ hai xác định điều kiện, kết quả chính, hậu trạng thái và hành vi retry. Nhóm vẫn cần tách thành các assertion/condition nếu từng phần có nguồn bằng chứng hoặc mức rủi ro khác nhau.

### 1.2. Actual result – kết quả thực tế

Actual result trả lời câu hỏi: **điều gì đã xảy ra trong lần thực thi cụ thể?**

Actual không phải điều người kiểm thử nghĩ rằng đã xảy ra hoặc điều ứng dụng tuyên bố một cách chưa được xác minh. Nó phải dựa trên observation và evidence có thể truy vết.

Ví dụ actual:

- API trả HTTP 201, body có order ID ORD-104.
- Bản ghi ORD-104 tồn tại ở trạng thái CONFIRMED.
- Tổng tiền trong bản ghi là 250.000 VND.
- Tồn kho giảm từ 5 xuống 3.
- Log có hai request ID cùng liên kết tới hai order ID khác nhau.
- Email sandbox ghi nhận hai thông báo xác nhận.

Actual cần gắn với lần chạy, build, môi trường, dữ liệu, thời điểm và tài khoản. Cùng một test case trên hai build hoặc hai môi trường có thể tạo actual khác nhau.

### 1.3. Test oracle – căn cứ để biết kết quả đúng

**Test oracle** là nguồn hoặc phương pháp xác định expected, hoặc đánh giá actual có phù hợp với điều kiện cần kiểm tra hay không.

Oracle có thể đến từ:

- Yêu cầu đã được duyệt và acceptance criteria.
- Hợp đồng API, schema hoặc specification.
- Quy tắc nghiệp vụ được chủ sở hữu xác nhận.
- Tính toán độc lập từ dữ liệu đầu vào.
- Bất biến dữ liệu hoặc trạng thái.
- Bộ dữ liệu tham chiếu đã được xác minh.
- Tiêu chuẩn, chính sách hoặc quy định áp dụng.
- Đánh giá chuyên môn hoặc phản hồi người dùng theo phương pháp đã xác định.

Oracle không nhất thiết là một giá trị cố định. Với hiệu năng, oracle có thể là ngưỡng P95 trong tải đã mô tả. Với usability, oracle có thể là tiêu chí hoàn thành nhiệm vụ và mức hỗ trợ cần thiết. Với kiểm thử ngẫu nhiên, oracle có thể là một tập bất biến phải luôn đúng.

### 1.4. Observation, evidence và verdict

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Observation** | Đã nhìn thấy điều gì? | Response trả 201 và order ID ORD-104 |
| **Evidence** | Dữ liệu nào hỗ trợ observation? | Response đã lưu, truy vấn read-only, trace, timestamp |
| **Oracle** | Dựa vào đâu để biết đúng? | Quy tắc đơn hàng và bảng giá đã duyệt |
| **Expected** | Điều gì phải xảy ra? | Một đơn CONFIRMED, tổng 245.000 VND |
| **Actual** | Điều gì đã xảy ra? | Một đơn CONFIRMED, tổng 250.000 VND |
| **Verdict** | Kết luận thế nào? | FAIL vì tổng tiền không khớp oracle |

Một response 201 là observation; nó chưa tự chứng minh đơn hàng đã được lưu đúng. Một screenshot là evidence cho nội dung giao diện tại thời điểm chụp; nó không chứng minh trạng thái database hoặc thông báo đã gửi. Mỗi nguồn có giá trị riêng và giới hạn riêng.

## 2. Viết expected result có thể kiểm chứng

### 2.1. Bắt đầu từ test condition và tiền điều kiện

Expected phải gắn với một điều kiện kiểm thử cụ thể. Trước khi viết, xác định:

1. Đối tượng hoặc hành vi nào đang được kiểm tra?
2. Trạng thái ban đầu và tiền điều kiện là gì?
3. Hành động và dữ liệu đầu vào nào được dùng?
4. Quy tắc hoặc yêu cầu nào xác định kết quả đúng?
5. Những trạng thái và side effect nào cần kiểm tra?
6. Khi nào được xem là hoàn tất và có timeout không?

Nếu test case không xác định trạng thái ban đầu, expected có thể không đúng. Ví dụ “tồn kho giảm một” chỉ có ý nghĩa khi biết tồn kho trước đó, số lượng đặt, cách giữ hàng và thời điểm cập nhật.

### 2.2. Expected gồm kết quả chính và hậu trạng thái

Với thao tác ghi dữ liệu, hãy xem cả:

- **Primary outcome:** response hoặc hành vi trực tiếp.
- **Persisted state:** trạng thái đã lưu ở nguồn có thẩm quyền.
- **Related state:** các bản ghi liên quan cần nhất quán.
- **Side effects:** event, notification, payment, audit hoặc job nền.
- **Forbidden effects:** điều không được xảy ra.

Ví dụ khi hủy đơn:

| Khía cạnh | Expected |
| --- | --- |
| Response | Trả kết quả hủy theo hợp đồng |
| Order state | Chuyển từ CONFIRMED sang CANCELLED |
| Inventory | Hoàn lại đúng lượng đã giữ theo quy tắc |
| Payment | Refund hoặc void theo trạng thái giao dịch và chính sách |
| Notification | Phát một thông báo hủy nếu yêu cầu |
| Forbidden effect | Không tạo đơn mới, không hoàn tiền hai lần |

Một ca có thể cần nhiều test condition để mỗi hậu trạng thái được kiểm chứng rõ ràng.

### 2.3. Expected cho hành vi bị từ chối

Expected của negative test không chỉ là “request lỗi”. Cần mô tả:

- Hành động bị từ chối theo hợp đồng.
- Dữ liệu nhạy cảm không được trả về.
- Trạng thái dữ liệu không thay đổi.
- Không tạo side effect trái quyền.
- Response có mã và thông điệp phù hợp.
- Audit/log được ghi theo chính sách nếu cần.

Ví dụ: học viên B yêu cầu xem bài nộp của A. Expected là B không nhận nội dung hoặc metadata riêng tư, bản ghi không bị thay đổi và hệ thống phản hồi theo chính sách truy cập. Hợp đồng có thể dùng 403 hoặc 404; test phải theo quyết định thiết kế đã được duyệt.

### 2.4. Expected cho non-functional condition

Expected có thể là ngưỡng hoặc tiêu chí định lượng:

| Đặc tính | Expected cần định nghĩa |
| --- | --- |
| Performance | P95/P99, throughput, concurrency, cửa sổ đo, cấu hình tải |
| Reliability | Tỷ lệ hoàn tất, thời gian phục hồi, bất biến sau lỗi |
| Security | Hành động được phép/bị từ chối, dữ liệu không được lộ, trạng thái không đổi |
| Compatibility | Hành vi trên danh sách browser/device/OS và phiên bản được hỗ trợ |
| Usability | Tiêu chí hoàn thành nhiệm vụ, mức trợ giúp, lỗi thao tác và phương pháp thu thập |
| Accessibility | Tiêu chí về bàn phím, focus, nhãn, cấu trúc và công nghệ hỗ trợ theo yêu cầu |

Không dùng từ “nhanh”, “ổn định”, “an toàn” nếu chưa định nghĩa điều kiện, phép đo và ngưỡng.

## 3. Chọn oracle đáng tin cậy

### 3.1. Oracle từ yêu cầu và acceptance criteria

Yêu cầu đã duyệt là nguồn phổ biến để xây expected. Cần xác định:

- Phiên bản yêu cầu nào áp dụng cho build?
- Điều kiện và ngoại lệ nào được quy định?
- Có tiêu chí đo được hoặc ví dụ minh họa không?
- Ai có thẩm quyền giải thích khi nội dung mâu thuẫn?
- Yêu cầu có thay đổi sau khi test case được viết không?

Nếu yêu cầu ghi “hệ thống phản hồi nhanh” mà không có ngưỡng, nhóm chưa có oracle định lượng đủ rõ. Cần làm rõ với product owner/BA hoặc người có thẩm quyền trước khi kết luận đạt hiệu năng.

### 3.2. Oracle từ hợp đồng API hoặc schema

Hợp đồng có thể xác định:

- HTTP status và cấu trúc response.
- Kiểu, trường bắt buộc, enum và ràng buộc.
- Quy tắc xác thực, phân quyền và lỗi.
- Hành vi idempotency, retry và version compatibility.
- Event schema và semantics của message.

Hợp đồng chỉ là oracle cho phần đã được mô tả. Nếu schema nói trường status là string nhưng không định nghĩa chuyển trạng thái hợp lệ, test vẫn cần nguồn quy tắc nghiệp vụ khác.

### 3.3. Oracle từ tính toán độc lập

Với phép tính, expected nên được xác định từ quy tắc đã duyệt và tính độc lập với implementation.

Ví dụ:

~~~text
goods_total = 2 x 125.000 = 250.000 VND
discount = min(10% x 250.000, 50.000) = 25.000 VND
shipping = 20.000 VND
expected_total = 250.000 - 25.000 + 20.000 = 245.000 VND
~~~

Nếu test gọi chính hàm calculateTotal của ứng dụng để tạo expected, cùng một defect có thể làm actual và expected sai giống nhau. Đây là **oracle phụ thuộc implementation**. Với các phép tính quan trọng, hãy dùng công thức độc lập, bảng tham chiếu đã xác minh hoặc ví dụ được product/finance phê duyệt.

### 3.4. Oracle từ bất biến (invariant)

Bất biến là điều kiện phải luôn đúng trong một phạm vi trạng thái.

Ví dụ:

- Tổng số học viên CONFIRMED không vượt sức chứa lớp.
- Số tiền đã hoàn không vượt số tiền đã thanh toán.
- Một idempotency key chỉ tạo một kết quả nghiệp vụ duy nhất theo hợp đồng.
- Một submission chỉ thuộc một chủ sở hữu theo mô hình dữ liệu.
- Người dùng không thể đọc resource ngoài phạm vi quyền.
- Số dư không âm nếu nghiệp vụ không cho phép âm.

Bất biến hữu ích khi có nhiều kết quả hợp lệ hoặc khó liệt kê từng giá trị. Trong property-based testing, test có thể sinh nhiều input và xác minh bất biến thay vì chỉ so một expected cố định.

### 3.5. Oracle từ dữ liệu tham chiếu

Reference data có thể là danh mục, bảng giá, tỷ giá, bộ mã, bảng phân loại hoặc bộ dữ liệu chuẩn. Cần ghi:

- Nguồn dữ liệu và người chịu trách nhiệm.
- Phiên bản hoặc thời điểm hiệu lực.
- Quy tắc làm sạch và chuẩn hóa.
- Cách xử lý dữ liệu bị thiếu hoặc xung đột.
- Cách cập nhật khi dữ liệu nền thay đổi.

Không lấy một bản ghi trong production làm expected chỉ vì nó đang tồn tại. Dữ liệu đó có thể đã sai hoặc đã thay đổi theo thời gian.

### 3.6. Oracle chuyên gia và oracle từ người dùng

Với nội dung chuyên môn, UX hoặc kết quả có tính phán đoán, oracle có thể cần chuyên gia hoặc người dùng đại diện:

- Chuyên gia xác nhận quy tắc nghiệp vụ, phân loại hoặc kết quả mong đợi.
- Người dùng thực hiện nhiệm vụ và được quan sát theo tiêu chí đã xác định.
- Hội đồng đánh giá dùng rubric hoặc thang điểm thống nhất.

Cần ghi người đánh giá, phương pháp, tiêu chí và giới hạn. Không biến một nhận xét cá nhân thành quy tắc phổ quát nếu chưa có căn cứ.

## 4. Anti-pattern: khi expected không độc lập hoặc không rõ

### 4.1. Dùng cùng implementation để tính expected

Ví dụ test gọi hàm tính thuế của ứng dụng để lấy expected, rồi gọi API và so sánh actual với expected. Nếu hàm tính thuế có lỗi, cả hai giá trị có thể sai giống nhau và test vẫn PASS.

Khắc phục:

- Tính expected bằng công thức độc lập.
- Dùng bộ ví dụ đã được nghiệp vụ xác nhận.
- Kiểm tra các trường hợp biên bằng nguồn tham chiếu riêng.
- Nếu cần differential testing, so sánh nhiều implementation độc lập và vẫn xác minh quy tắc gốc.

### 4.2. Expected quá mơ hồ

Các expected như “hiển thị đúng”, “không lỗi”, “lưu thành công”, “bảo mật tốt” không nêu tiêu chí kiểm chứng.

Khắc phục bằng cách ghi rõ:

- Trường hoặc trạng thái nào?
- Giá trị hoặc miền nào?
- Nguồn dữ liệu nào?
- Thời điểm nào?
- Tác động phụ nào được phép hoặc bị cấm?
- Điều kiện nào làm ca BLOCKED/INCONCLUSIVE?

### 4.3. Expected lấy từ hành vi hiện tại dù chưa được duyệt

Nếu sản phẩm đang tính phí 250.000 VND nhưng yêu cầu đã duyệt nói 245.000 VND, không được sửa expected thành 250.000 chỉ để test xanh. Hành vi hiện tại là actual; nó không tự trở thành oracle.

Khi yêu cầu và implementation mâu thuẫn:

1. Giữ lại bằng chứng actual.
2. Xác minh phiên bản yêu cầu và phạm vi.
3. Yêu cầu người có thẩm quyền quyết định.
4. Ghi defect hoặc yêu cầu thay đổi phù hợp.
5. Chỉ cập nhật expected sau khi có quyết định chính thức.

### 4.4. Expected chỉ kiểm tra response, bỏ qua hậu trạng thái

Một API trả 200 nhưng không lưu dữ liệu vẫn có thể bị test đánh PASS nếu assertion chỉ kiểm tra status. Với thao tác ghi, cần kiểm tra nguồn dữ liệu có thẩm quyền hoặc event/state tương ứng.

### 4.5. Expected quá chặt so với hợp đồng

Nếu hợp đồng cho phép danh sách kết quả không đảm bảo thứ tự, test không nên yêu cầu đúng thứ tự chỉ vì một lần chạy hiện tại tình cờ trả như vậy. Nếu timestamp có độ chính xác tới giây, test không nên so sánh mili giây. Expected phải phản ánh **điều được cam kết**, không áp đặt chi tiết implementation không thuộc hợp đồng.

## 5. Thu thập actual result từ nguồn phù hợp

Actual cần được thu từ nguồn có thể chứng minh điều đang kiểm tra. Mỗi nguồn có thể chỉ phản ánh một lớp của hệ thống.

| Nguồn actual | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| UI/screenshot | Nội dung và trạng thái hiển thị tại thời điểm quan sát | Dữ liệu đã lưu bền vững hoặc quyền backend đúng |
| HTTP/API response | Status, headers và body trả về | Side effect đã hoàn tất hoặc dữ liệu không bị sai ở nguồn khác |
| Database/read model | Trạng thái đã ghi trong nguồn được truy vấn | Người dùng thực sự nhìn thấy hoặc hiểu kết quả |
| Log | Sự kiện được ứng dụng ghi | Sự kiện chắc chắn phản ánh trạng thái cuối nếu log được ghi quá sớm |
| Distributed trace | Đường đi request, span, thời gian và lỗi theo instrumentation | Nội dung nghiệp vụ đã đúng nếu không kiểm tra dữ liệu |
| Queue/event broker | Message đã được publish/consume theo quan sát | Consumer đã xử lý đúng hoặc side effect cuối đã hoàn tất |
| File/object storage | Nội dung, metadata, checksum và quyền truy cập | UI/DB đã đồng bộ trạng thái |
| Metrics | Xu hướng, phân phối và tỷ lệ trong cửa sổ | Nguyên nhân gốc của một request cụ thể |
| Quan sát người dùng | Hành vi, mức hoàn thành và phản hồi trong buổi thử | Mọi người dùng đều có cùng trải nghiệm |

### 5.1. Chọn nguồn có thẩm quyền

Nguồn có thẩm quyền là nơi được xác định làm căn cứ cho một loại trạng thái. Ví dụ:

- Database chính có thể là nguồn chuẩn cho trạng thái đơn hàng.
- Payment provider reference có thể là nguồn chuẩn cho kết quả giao dịch thanh toán.
- Object storage checksum có thể là nguồn xác minh nội dung tệp.
- Audit store có thể là nguồn cho lịch sử hành động nhạy cảm.
- API contract xác định response mà client được phép dựa vào.

Không có một nguồn duy nhất cho mọi câu hỏi. Một đơn có thể được xác nhận trong database nhưng giao dịch thanh toán vẫn pending ở provider. Cần kiểm tra các hệ thống liên quan theo trạng thái cuối và quy tắc đồng bộ.

### 5.2. Thu actual có thể truy vết

Một observation nên gắn với:

- Test run ID và test case ID.
- Build/commit/version.
- Môi trường và cấu hình liên quan.
- Fixture, seed hoặc dữ liệu đầu vào.
- Tài khoản/role thử, không ghi credential.
- Timestamp và timezone.
- Request/correlation ID, entity ID hoặc message ID.
- Công cụ và phiên bản nếu ảnh hưởng kết quả.
- Evidence reference và trạng thái cleanup.

Nếu không thể nối response với bản ghi hoặc trace, nhóm có thể không biết actual thuộc lần chạy nào, nhất là khi test chạy song song.

### 5.3. Thu cả trạng thái trước và sau

Với test thay đổi dữ liệu, ghi nhận:

1. **Before state:** trạng thái trước khi thực hiện.
2. **Action:** request hoặc thao tác đã chạy.
3. **Immediate response:** phản hồi ngay.
4. **After state:** trạng thái sau khi xử lý.
5. **Related side effects:** event, notification, payment, audit hoặc job.

Chỉ nhìn after state có thể không phát hiện dữ liệu đã bị thay đổi sai trước đó. Chỉ nhìn response có thể bỏ sót việc hệ thống chưa cập nhật hoặc cập nhật trùng.

## 6. Cách so sánh expected và actual

Không phải mọi giá trị đều nên so sánh bằng dấu bằng tuyệt đối. Chọn cách so sánh theo semantics và hợp đồng.

### 6.1. So sánh chính xác (exact equality)

Phù hợp khi giá trị phải khớp tuyệt đối:

- Mã trạng thái hoặc enum đã quy định.
- ID cố định trong fixture.
- Số lượng nguyên.
- Nội dung chuỗi có hợp đồng chính xác.
- Số bản ghi phải tạo.
- Checksum của nội dung tệp khi dữ liệu phải giống hệt.

Ví dụ: expected là trạng thái CONFIRMED và actual là PENDING thì FAIL nếu hợp đồng yêu cầu xử lý đồng bộ tới CONFIRMED trước response.

### 6.2. So sánh theo cấu trúc và semantics

JSON object có thể không đảm bảo thứ tự key. Nếu hợp đồng không quy định thứ tự, hãy parse và so theo cấu trúc thay vì so chuỗi thô.

Danh sách có thể:

- Có thứ tự bắt buộc, như lịch sử sự kiện.
- Không có thứ tự, như tập quyền.
- Có thứ tự theo một khóa, như danh sách ngày tạo.

Expected phải xác định semantics. Không sort actual để làm test PASS nếu thứ tự là một phần của hợp đồng; ngược lại, không FAIL chỉ vì thứ tự key JSON thay đổi khi thứ tự không có ý nghĩa.

### 6.3. So sánh theo tolerance

Một số phép đo có sai số hoặc độ chính xác giới hạn:

- Số thực dấu phẩy động.
- Đo thời gian.
- Đo cảm biến hoặc số liệu gần đúng.
- Kết quả tính toán số học có quy tắc làm tròn.

Có thể dùng sai số tuyệt đối hoặc tương đối:

~~~text
abs(actual - expected) <= epsilon
~~~

Trong đó epsilon phải có căn cứ từ độ chính xác được cam kết, không phải một số tùy ý để test dễ PASS.

Với số tiền, không nên dùng floating point tùy tiện. Hãy dùng đơn vị nhỏ nhất (ví dụ đồng hoặc xu theo quy tắc tiền tệ) hoặc decimal chính xác và quy tắc làm tròn đã duyệt.

### 6.4. So sánh theo miền hoặc ngưỡng

Ví dụ:

- Response time nhỏ hơn hoặc bằng ngưỡng.
- Nhiệt độ nằm trong khoảng.
- Tỷ lệ lỗi không vượt giới hạn.
- Dung lượng tệp không vượt max size.

Expected phải định nghĩa biên có bao gồm hay không. “Dưới 2 giây” có thể có nghĩa nhỏ hơn 2,0; “không quá 2 giây” thường có nghĩa nhỏ hơn hoặc bằng 2,0. Không để cách hiểu khác nhau giữa test và product.

### 6.5. So sánh theo bất biến

Khi có nhiều kết quả hợp lệ, kiểm tra các thuộc tính phải luôn đúng:

- Tổng số học viên CONFIRMED không vượt capacity.
- Tổng refund không vượt tổng đã thanh toán.
- Không có hai bản ghi active cùng khóa nghiệp vụ nếu tính duy nhất được yêu cầu.
- Một request bị từ chối không làm thay đổi dữ liệu.

Đây là cách hữu ích cho concurrency và property-based testing.

### 6.6. So sánh theo phân phối thống kê

Với performance hoặc reliability, expected thường là một tiêu chí trên tập mẫu:

- P95/P99 latency.
- Tỷ lệ request thành công.
- Tỷ lệ lỗi trong cửa sổ thời gian.
- Thời gian phục hồi.
- Tỷ lệ bản ghi trùng trong một số lượng lớn lần thử.

Một actual đơn lẻ không đủ để kết luận một percentile. Cần ghi mô hình tải, số mẫu, thời lượng, warm-up, môi trường, percentile và cách xử lý outlier theo kế hoạch đã thống nhất.

## 7. Các trường hợp so sánh dễ sai

### 7.1. Số thập phân và tiền tệ

Ví dụ 0,1 + 0,2 trong số học floating point có thể không biểu diễn chính xác bằng 0,3. Nếu nghiệp vụ là tiền, hãy dùng kiểu decimal hoặc integer theo đơn vị nhỏ nhất và áp dụng quy tắc làm tròn.

Expected phải nêu:

- Đơn vị tiền tệ.
- Số chữ số thập phân.
- Thời điểm làm tròn: từng dòng hay tổng cuối.
- Quy tắc làm tròn.
- Cách xử lý thuế, phí, chiết khấu và phân bổ.

Không làm tròn actual trong test chỉ để bỏ qua sai lệch mà nghiệp vụ không cho phép.

### 7.2. Thời gian và timezone

So sánh timestamp cần biết:

- UTC hay local time?
- Độ chính xác tới giây, mili giây hay micro giây?
- Nguồn thời gian client hay server?
- Đồng hồ có được đồng bộ không?
- Mốc deadline có bao gồm thời điểm bằng deadline không?
- Hệ thống xử lý DST hoặc timezone khác nhau ra sao?

Nếu expected là thời điểm server nhận request, actual từ đồng hồ client có thể lệch. Hãy dùng nguồn thời gian phù hợp và ghi timezone/precision.

### 7.3. Chuỗi, Unicode và locale

Hai chuỗi có thể nhìn giống nhau nhưng khác mã Unicode hoặc dạng chuẩn hóa. So sánh cần căn cứ vào hợp đồng:

- Có phân biệt hoa/thường không?
- Có trim khoảng trắng không?
- Có chuẩn hóa Unicode không?
- Có phụ thuộc locale hoặc ngôn ngữ không?
- Có phân biệt dấu câu hoặc khoảng trắng hiển thị không?

Không tự normalize nếu nội dung chính xác là một phần của yêu cầu, ví dụ mã xác thực hoặc chữ ký. Với tên hiển thị, quy tắc có thể khác.

### 7.4. Thứ tự và dữ liệu không xác định

Database query không có ORDER BY thường không đảm bảo thứ tự. Nếu API không cam kết thứ tự, test nên so tập phần tử hoặc kiểm tra từng item theo khóa. Nếu giao diện phải sắp xếp theo ngày, expected cần nêu thứ tự và quy tắc khi hai thời điểm bằng nhau.

### 7.5. ID, timestamp và trường sinh tự động

Generated ID hoặc timestamp thường không biết trước chính xác. Thay vì hardcode giá trị, kiểm tra:

- ID tồn tại và đúng định dạng.
- ID duy nhất trong phạm vi cần thiết.
- Timestamp nằm trong khoảng hợp lý.
- ID được liên kết đúng với resource của test run.
- Không xuất hiện bản ghi thừa.

Đây là kiểm tra cấu trúc và quan hệ, không phải so sánh exact value.

### 7.6. Dữ liệu ngẫu nhiên và property-based testing

Khi test sinh dữ liệu ngẫu nhiên, cần lưu seed, generator version và input đã tạo để tái hiện. Oracle có thể là property/invariant thay vì expected cố định.

Ví dụ:

- Với mọi số lượng dương trong giới hạn, tổng đơn không âm.
- Với mọi input ngoài miền, hệ thống từ chối và không tạo giao dịch.
- Với mọi permutation của một tập item nếu thứ tự không mang ý nghĩa, tổng tính toán không thay đổi.

Nếu test thất bại, ghi seed và input cụ thể; nếu không, kết quả có thể khó tái hiện.

## 8. Kết quả bất đồng bộ và eventual consistency

Nhiều hệ thống không hoàn tất mọi side effect trước khi trả response. API có thể trả 202 Accepted, sau đó worker xử lý message, cập nhật database và gửi thông báo. Trong tình huống này, so sánh actual ngay lập tức với trạng thái cuối có thể tạo FAIL giả.

### 8.1. Xác định điều kiện hoàn tất

Expected phải nói rõ:

- API xác nhận đã nhận yêu cầu hay đã hoàn thành nghiệp vụ?
- Trạng thái trung gian nào được phép?
- Sự kiện nào báo xử lý xong?
- Nguồn dữ liệu nào là nguồn chuẩn?
- Thời hạn chờ tối đa là bao lâu?
- Nếu quá hạn, verdict là FAIL hay BLOCKED theo mục tiêu test?

Ví dụ: API trả 202 có nghĩa yêu cầu được tiếp nhận, không có nghĩa tệp đã được lưu và có thể tải xuống. Test cần chờ trạng thái PROCESSING chuyển sang SUBMITTED theo điều kiện và timeout đã định.

### 8.2. Polling theo điều kiện thay vì sleep cố định

Không nên dùng sleep 5 giây rồi giả định mọi thứ hoàn tất. Thay vào đó, poll trạng thái có điều kiện và timeout:

~~~python
deadline = monotonic_now() + timeout_seconds

while monotonic_now() < deadline:
    state = read_submission(submission_id)
    if state == "SUBMITTED":
        break
    if state == "FAILED":
        raise AssertionError("Submission failed")
    wait_short_interval()
else:
    raise TimeoutError("Submission did not reach a terminal state")
~~~

Đây là mã giả minh họa; triển khai thực tế cần kiểm soát tần suất truy vấn và phân biệt timeout của test với timeout của sản phẩm. Polling phải có giới hạn, không tạo tải quá mức lên hệ thống.

### 8.3. Kiểm tra thứ tự sự kiện và trạng thái cuối

Một hệ thống có thể phát event trễ hoặc lặp. Expected cần xác định:

- Event nào phải xuất hiện?
- Có thể xuất hiện trùng không?
- Thứ tự có bắt buộc không?
- Consumer có thể xử lý lặp theo cơ chế idempotency không?
- Trạng thái cuối nào phải đạt?

Không nên chỉ xác nhận message đã vào queue rồi kết luận nghiệp vụ hoàn tất. Cần kiểm tra consumer và trạng thái cuối nếu đó là mục tiêu.

## 9. Kết quả không xác định, không ổn định và flaky test

### 9.1. Nondeterminism

Một số kết quả thay đổi hợp lệ theo thời gian hoặc môi trường:

- Thứ tự xử lý job.
- ID được sinh tự động.
- Timestamp.
- Phân phối latency.
- Kết quả phụ thuộc dịch vụ ngoài.
- Lịch chạy song song và tranh chấp tài nguyên.

Không phải mọi khác biệt đều là defect. Test cần xác định phần nào phải cố định, phần nào có miền hợp lệ và bất biến nào phải giữ.

### 9.2. Flaky test

Flaky test là test có lúc PASS, lúc FAIL trong điều kiện được cho là tương đương, không có thay đổi sản phẩm giải thích được. Nguyên nhân có thể là:

- Race condition hoặc đồng bộ không đúng.
- Dữ liệu dùng chung giữa test.
- Sleep cố định không đủ hoặc quá dài.
- Phụ thuộc môi trường/dịch vụ ngoài.
- Oracle không ổn định hoặc thời gian hệ thống.
- Test tự cleanup dữ liệu mà test khác đang dùng.
- Locator UI không ổn định.

Không nên giải quyết flaky bằng cách retry vô hạn hoặc tăng timeout tùy tiện. Hãy thu log, seed, trace, thời điểm, trạng thái fixture và xác định nguồn biến thiên.

### 9.3. Verdict khi không đủ bằng chứng

| Verdict | Khi dùng | Ví dụ |
| --- | --- | --- |
| **PASS** | Actual thỏa expected theo oracle và phạm vi đã định | Đơn lưu đúng, tổng tiền khớp và không có side effect thừa |
| **FAIL** | Actual sai lệch đã xác minh so với expected | Tổng tiền sai hoặc người không có quyền đọc dữ liệu |
| **BLOCKED** | Không thể thực thi vì thiếu điều kiện bắt buộc | Môi trường thanh toán sandbox không sẵn sàng |
| **INCONCLUSIVE** | Có thực thi/observation nhưng bằng chứng hoặc oracle chưa đủ kết luận | API trả 202 nhưng không có nguồn xác nhận trạng thái cuối |
| **NOT RUN** | Ca chưa được thực hiện | Chưa chạy trên browser mobile trong phạm vi |

Một test timeout có thể là FAIL nếu timeout chính là hành vi sản phẩm cần kiểm tra và ngưỡng đã được xác định. Nó có thể là BLOCKED nếu môi trường test bị mất kết nối ngoài phạm vi. Nó có thể INCONCLUSIVE nếu không xác định được nguồn timeout. Cần xem mục tiêu và evidence trước khi phân loại.

## 10. Quy trình so sánh expected và actual

Một quy trình lặp lại được có thể gồm các bước sau:

1. **Xác định mục tiêu:** condition, requirement/risk và build cần kiểm tra.
2. **Chốt oracle:** nguồn quy tắc, phiên bản, công thức hoặc ngưỡng.
3. **Chuẩn bị fixture:** dữ liệu, trạng thái ban đầu, tài khoản và phụ thuộc.
4. **Ghi before state:** lưu trạng thái trước khi thực hiện.
5. **Thực thi:** chạy hành động theo procedure.
6. **Thu actual:** lấy response, UI, record, log, trace, file hoặc metric đúng nguồn.
7. **Chờ hoàn tất:** theo điều kiện nghiệp vụ và timeout đã định nếu bất đồng bộ.
8. **Chuẩn hóa hợp lệ:** xử lý định dạng, timezone, precision hoặc thứ tự theo hợp đồng.
9. **So sánh:** exact, structural, tolerance, range, invariant hoặc statistical.
10. **Đánh giá verdict:** PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN theo evidence.
11. **Lưu evidence và cleanup:** gắn metadata, che dữ liệu nhạy cảm và dọn fixture.
12. **Phản hồi:** tạo defect hoặc cập nhật test/oracle khi cần.

~~~mermaid
flowchart TD
    A["Test condition và requirement"] --> B["Chốt oracle / expected"]
    B --> C["Chuẩn bị fixture và ghi before state"]
    C --> D["Thực thi test procedure"]
    D --> E["Thu actual từ nguồn phù hợp"]
    E --> F{"Đã đạt điều kiện hoàn tất?"}
    F -- "Chưa, còn trong timeout" --> E
    F -- "Quá hạn / thiếu bằng chứng" --> G["BLOCKED hoặc INCONCLUSIVE theo nguyên nhân"]
    F -- "Rồi" --> H["Chuẩn hóa theo hợp đồng"]
    H --> I["So sánh với expected"]
    I --> J{"Khớp oracle?"}
    J -- "Có" --> K["PASS"]
    J -- "Không" --> L["FAIL và ghi defect"]
    K --> M["Lưu evidence và cleanup"]
    G --> M
    L --> M
~~~

## 11. Ví dụ xuyên suốt: đặt hàng và tính tổng tiền

### 11.1. Quy tắc giả định

Một cửa hàng có quy tắc:

- Sản phẩm P-100 giá 125.000 VND.
- Khách đặt 2 sản phẩm.
- Mã SAVE10 giảm 10% tiền hàng, tối đa 50.000 VND.
- Phí giao hàng là 20.000 VND và không được giảm.
- Thanh toán sandbox trả SUCCESS.
- Một yêu cầu hợp lệ tạo đúng một đơn CONFIRMED.
- Tồn kho giảm đúng 2 đơn vị.

### 11.2. Xây expected độc lập

~~~text
goods_total = 2 x 125.000 = 250.000 VND
discount = min(10% x 250.000, 50.000) = 25.000 VND
shipping = 20.000 VND
expected_total = 250.000 - 25.000 + 20.000 = 245.000 VND
~~~

Expected cho test case:

| Khía cạnh | Expected |
| --- | --- |
| API | Trả status và order ID theo hợp đồng |
| Order | Đúng một đơn ở trạng thái CONFIRMED |
| Total | 245.000 VND |
| Discount | 25.000 VND |
| Shipping | 20.000 VND |
| Inventory | Giảm từ 5 xuống 3 |
| Payment | Một giao dịch sandbox thành công liên kết với đơn |
| Retry | Cùng idempotency key không tạo đơn/giao dịch thứ hai |

### 11.3. Actual thu được

Giả sử lần chạy ghi nhận:

- API trả 201 và order ID ORD-104.
- Database có một đơn ORD-104 ở CONFIRMED.
- Tổng tiền là 250.000 VND.
- Discount được lưu là 25.000 VND.
- Shipping được lưu là 20.000 VND.
- Tồn kho giảm từ 5 xuống 3.
- Payment sandbox có một giao dịch SUCCESS.

### 11.4. So sánh và kết luận

| Condition | Expected | Actual | Verdict |
| --- | --- | --- | --- |
| Tạo đơn | Một đơn CONFIRMED | Một đơn CONFIRMED | PASS |
| Tổng tiền | 245.000 VND | 250.000 VND | FAIL |
| Giảm giá | 25.000 VND | 25.000 VND | PASS |
| Phí giao | 20.000 VND | 20.000 VND | PASS |
| Tồn kho | 5 → 3 | 5 → 3 | PASS |
| Thanh toán | Một giao dịch SUCCESS | Một giao dịch SUCCESS | PASS |

Kết luận đúng là test case có một condition FAIL về tổng tiền, dù nhiều condition khác PASS. Không được kết luận toàn bộ đặt hàng PASS chỉ vì API trả 201 và thanh toán thành công. Cũng không nên suy ra nguyên nhân ngay; cần kiểm tra cách lưu tổng, cách response hiển thị và công thức thực tế.

### 11.5. Ghi defect

~~~text
Title: Tổng tiền đơn hàng không trừ giảm giá SAVE10
Test case: TC-ORDER-04
Build/environment: B-12 / integration
Precondition: P-100 giá 125.000 VND, tồn kho 5, SAVE10 hợp lệ
Steps: Thêm 2 sản phẩm, áp SAVE10, phí giao 20.000 VND, thanh toán sandbox
Expected: 245.000 VND theo công thức được duyệt
Actual: 250.000 VND trong order record
Evidence: order ID ORD-104, payment reference đã làm sạch, request ID, bảng giá fixture
Impact: Khách có thể bị tính thừa 5.000 VND trong tình huống này
Verdict: FAIL
~~~

Defect cần có bằng chứng đủ để tái hiện, nhưng không đưa thông tin thanh toán hoặc credential thật vào báo cáo.

## 12. Ví dụ: so sánh kết quả từ chối truy cập

Giả sử học viên A sở hữu bài nộp S-A. Học viên B gửi request đọc S-A.

Expected:

- Server từ chối theo hợp đồng.
- Response không chứa nội dung hoặc metadata riêng tư của S-A.
- Database không thay đổi.
- Không tạo link tải hoặc thông báo truy cập thành công.
- Audit event được ghi nếu chính sách yêu cầu.

Actual có thể gồm:

- HTTP 403.
- Body trả về chỉ có mã lỗi ACCESS_DENIED.
- Không có dữ liệu bài nộp trong response.
- Bản ghi không đổi.
- Audit có event bị từ chối, actor B và resource S-A.

Nếu API trả 403 nhưng body vẫn chứa tên tệp và nội dung riêng tư, test vẫn FAIL về confidentiality. Nếu response 404 theo thiết kế để không tiết lộ resource tồn tại, đó có thể là PASS khi toàn bộ điều kiện khác đạt. Mã status không thể thay thế việc kiểm tra nội dung và side effect.

## 13. Tự động hóa assertion và so sánh

### 13.1. Assertion nên kiểm tra đúng một điều có ý nghĩa

Một test có thể có nhiều assertion, nhưng mỗi assertion nên diễn đạt rõ condition:

~~~python
assert response.status_code == 201
assert order.status == "CONFIRMED"
assert order.total_minor_units == 245000
assert inventory.available_quantity == 3
assert payment.successful_transaction_count == 1
~~~

Ví dụ minh họa giả định dùng đơn vị tiền nhỏ nhất theo schema của ứng dụng. Trong thực tế, cần xác minh từng nguồn actual có thẩm quyền và đảm bảo các assertion kiểm tra đúng cùng test run.

### 13.2. Assertion có thông điệp hữu ích

Khi test fail, thông báo nên cho biết:

- Condition nào không đạt.
- Expected và actual là gì.
- Entity/request ID liên quan.
- Build, fixture và môi trường.
- Nguồn evidence hoặc liên kết artifact.

Tránh thông báo chung như “assertion failed” hoặc in toàn bộ payload chứa dữ liệu nhạy cảm.

### 13.3. So sánh object có trường không ổn định

Nếu response có ID hoặc timestamp được sinh tự động, có thể:

- Kiểm tra trường tồn tại và đúng định dạng.
- Kiểm tra timestamp trong khoảng cho phép.
- So các trường nghiệp vụ có expected rõ.
- Bỏ qua trường không thuộc mục tiêu test một cách tường minh.
- Vẫn xác minh ID liên kết tới đúng bản ghi của test run.

Không bỏ qua toàn bộ response vì một vài trường động. Cũng không loại trừ trường nhạy cảm khỏi assertion nếu chính trường đó là mục tiêu kiểm tra.

### 13.4. Tránh test tự sửa expected để PASS

Không cập nhật snapshot hoặc expected tự động mỗi khi actual thay đổi mà chưa review. Snapshot testing có thể hữu ích cho UI hoặc cấu trúc dữ liệu, nhưng snapshot cần được kiểm tra khi cập nhật. Nếu actual sai, việc ghi đè expected chỉ che defect.

## 14. Báo cáo verdict và quản lý sự không chắc chắn

### 14.1. PASS không có nghĩa mọi thứ đều đúng

PASS có nghĩa condition cụ thể đạt theo oracle, build, môi trường, dữ liệu và phạm vi đã ghi. Nó không chứng minh các condition khác chưa chạy hoặc mọi hành vi trong production đều đúng.

### 14.2. FAIL cần sai lệch có thể xác minh

FAIL khi actual khác expected theo oracle trong điều kiện test hợp lệ. Nếu môi trường chưa sẵn sàng hoặc fixture sai, có thể chưa đủ cơ sở quy lỗi cho sản phẩm.

### 14.3. BLOCKED và INCONCLUSIVE

- **BLOCKED:** không thể thực hiện do điều kiện tiên quyết hoặc phụ thuộc không sẵn sàng.
- **INCONCLUSIVE:** đã có một phần observation nhưng không đủ oracle/evidence để kết luận.
- **NOT RUN:** chưa thực hiện.

Không dùng PASS để lấp chỗ trống. Không dùng FAIL để quy lỗi sản phẩm khi test setup sai.

### 14.4. Khi expected thay đổi

Nếu yêu cầu được sửa trong lúc kiểm thử:

1. Xác định phiên bản yêu cầu áp dụng cho build và thời điểm test.
2. Giữ lại expected cũ và actual đã thu.
3. Ghi quyết định thay đổi, người phê duyệt và hiệu lực.
4. Cập nhật test case và oracle cho lần chạy sau.
5. Không sửa lịch sử verdict để làm như lần chạy trước đã dùng yêu cầu mới.

Lịch sử giúp phân biệt defect của sản phẩm với thay đổi yêu cầu.

## 15. Bài tập thực hành: đối chiếu expected và actual cho luồng hoàn tiền

Một đơn đã thanh toán 500.000 VND. Quy tắc được duyệt:

- Chỉ đơn PAID được hoàn.
- Tổng tiền hoàn không vượt số tiền đã thanh toán trừ đi số tiền đã hoàn trước đó.
- Một yêu cầu hoàn thành công tạo một refund ID.
- Khi provider xác nhận thành công, tổng đã hoàn được cập nhật.
- Retry cùng idempotency key không tạo khoản hoàn thứ hai.

Fixture:

- Đơn O-TEST-01: PAID, đã thanh toán 500.000 VND, đã hoàn 0.
- Provider sandbox có thể trả SUCCESS.
- Tài khoản thử có quyền yêu cầu hoàn.

Actual của lần chạy:

- API trả 200 và refund ID RF-101.
- Refund record RF-101 có amount 200.000 VND và status SUCCESS.
- Order record ghi refunded_total = 200.000 VND.
- Payment sandbox có hai transaction refund thành công, mỗi transaction 200.000 VND.
- Người dùng nhận một thông báo hoàn tiền.

### Câu hỏi

1. Expected cần có những thành phần nào?
2. Actual nào đã quan sát được và nguồn nào cần dùng để xác minh?
3. Condition nào PASS, condition nào FAIL?
4. Vì sao chỉ kiểm tra HTTP 200 và refund ID sẽ cho kết luận sai?
5. Cần ghi defect thế nào để có thể tái hiện và điều tra?

### Lời giải định hướng

**1. Expected:**

- Một refund ID cho yêu cầu.
- Một giao dịch refund thành công trị giá 200.000 VND.
- refunded_total tăng từ 0 lên 200.000 VND.
- Không tạo giao dịch refund thứ hai.
- Notification theo quy tắc chỉ được gửi một lần cho kết quả nghiệp vụ.

**2. Actual và nguồn:**

- Response 200/refund ID: API gateway/service.
- Refund record: database có thẩm quyền.
- Hai giao dịch refund: payment sandbox reference.
- refunded_total: order/payment read model.
- Một thông báo: notification sandbox/outbox hoặc delivery record.

**3. Verdict:**

- API response và refund ID: PASS theo phần hợp đồng response.
- Refund record: PASS nếu một record đúng amount/status.
- Tổng đã hoàn: PASS nếu 200.000 VND.
- Số giao dịch provider: FAIL vì có hai giao dịch thành công, tổng thực tế bị hoàn 400.000 VND.
- Notification: PASS nếu expected là một và actual một.
- Kết luận nghiệp vụ tổng thể: FAIL vì đã hoàn trùng.

**4. Vì sao kiểm tra response chưa đủ:** response chỉ phản ánh một request/response path; provider có thể đã xử lý hai giao dịch trong khi ứng dụng chỉ lưu một refund record. Cần đối chiếu side effect bên ngoài và trạng thái cuối.

**5. Defect mẫu:**

~~~text
Title: Retry hoàn tiền tạo hai giao dịch provider
Test case: TC-REFUND-IDEMPOTENCY-02
Precondition: O-TEST-01 PAID 500.000 VND, refunded_total = 0
Action: Gửi yêu cầu hoàn 200.000 VND, mô phỏng response mất, retry cùng idempotency key
Expected: Một refund thành công 200.000 VND, refunded_total = 200.000 VND
Actual: Hai provider refund transaction thành công, mỗi transaction 200.000 VND
Evidence: Refund IDs, provider sandbox references, request/correlation IDs, timestamps
Impact: Có nguy cơ hoàn vượt số tiền và sai lệch đối soát
Verdict: FAIL
~~~

Đây là ví dụ trong sandbox. Không thực hiện thử nghiệm tương tự với giao dịch thật nếu chưa có phê duyệt và cơ chế kiểm soát phù hợp.

## 16. Checklist trước khi kết luận một test case

### Expected và oracle

- [ ] Expected được viết từ requirement, contract, rule hoặc nguồn có thẩm quyền?
- [ ] Điều kiện, tiền điều kiện và trạng thái ban đầu đã rõ?
- [ ] Expected bao gồm kết quả chính, hậu trạng thái và side effect quan trọng?
- [ ] Oracle độc lập với implementation đang được kiểm tra?
- [ ] Biên, đơn vị, precision, timezone và thứ tự đã được định nghĩa?

### Actual và evidence

- [ ] Actual được thu từ nguồn phù hợp và có thẩm quyền?
- [ ] Có ghi before state, response và after state khi cần?
- [ ] Evidence gắn với test run, build, fixture, timestamp và request ID?
- [ ] Log/ảnh/response đã che dữ liệu nhạy cảm?
- [ ] Side effect và trạng thái bất đồng bộ đã được xác minh?

### So sánh và verdict

- [ ] Phương pháp so sánh đúng semantics: exact, structural, tolerance, range, invariant hay statistical?
- [ ] Không dùng một mẫu để kết luận percentile hoặc độ tin cậy dài hạn?
- [ ] Đã chờ điều kiện hoàn tất với timeout có căn cứ?
- [ ] FAIL có sai lệch được xác minh?
- [ ] BLOCKED, INCONCLUSIVE và NOT RUN được phân biệt đúng?
- [ ] Không tự cập nhật expected/snapshot chỉ để làm test PASS?

### Báo cáo và phản hồi

- [ ] Expected, actual, oracle và evidence được trình bày rõ?
- [ ] Defect có bước tái hiện, impact, build và dữ liệu liên quan?
- [ ] Rủi ro hoặc condition chưa đủ bằng chứng được nêu?
- [ ] Có owner và hành động tiếp theo?
- [ ] Test case/oracle được cập nhật khi yêu cầu thay đổi có hiệu lực?

**Ghi nhớ:** expected mô tả điều phải xảy ra; actual ghi lại điều đã xảy ra; oracle cung cấp căn cứ để đánh giá sự phù hợp. Kết luận đáng tin cần cả ba thành phần, cùng dữ liệu và môi trường xác định, nguồn actual phù hợp và phương pháp so sánh đúng semantics. Hãy tách verdict theo từng condition, giữ bằng chứng có thể truy vết và nói rõ khi chưa đủ căn cứ. Một test chỉ có giá trị khi người khác có thể hiểu vì sao nó PASS, vì sao nó FAIL hoặc vì sao chưa thể kết luận.
