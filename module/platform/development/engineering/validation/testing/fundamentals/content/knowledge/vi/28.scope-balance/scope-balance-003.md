# Kim tự tháp kiểm thử như một mô hình tham khảo

Một nhóm phát triển hệ thống quản lý học tập có 600 test UI end-to-end, 40 test service và chỉ 12 unit test. Mỗi lần thay đổi nhỏ, pipeline mất gần một giờ; khi một test đỏ, nhóm thường phải xem video, log trình duyệt và nhiều service mới tìm ra nguyên nhân. Một số test thất bại do dữ liệu dùng chung hoặc chờ job nền quá lâu. Trong khi đó, các quy tắc tính điểm và phân quyền quan trọng chưa được kiểm tra đầy đủ ở cấp logic.

Kim tự tháp kiểm thử (test pyramid) là một mô hình trực quan giúp suy nghĩ về cách phân bổ test giữa các cấp độ. Hình ảnh phổ biến đặt nhiều test nhỏ, nhanh ở đáy; ít test service/integration ở giữa; và số lượng hạn chế test UI/end-to-end ở đỉnh. Ý tưởng cốt lõi là chọn cấp độ có thể xác minh mục tiêu với phản hồi nhanh, chi phí hợp lý và failure dễ chẩn đoán.

**Kim tự tháp là heuristic (mô hình tham khảo), không phải định luật hay tỷ lệ bắt buộc.** Không có công thức chung như 70% unit, 20% integration, 10% UI phù hợp với mọi hệ thống. Kiến trúc, rủi ro, dữ liệu, giao thức, cách triển khai và khả năng quan sát có thể khiến một hệ thống cần hình dạng test khác. Điều quan trọng là mỗi test có mục tiêu rõ, chạy ở ranh giới phù hợp và cung cấp bằng chứng đáng tin.

Bài học thuộc chương **Cân bằng phạm vi** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này giúp lựa chọn cấu trúc test phù hợp thay vì chạy theo số lượng hoặc một hình dạng kim tự tháp cố định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích và giới hạn của test pyramid.
2. Phân biệt unit, service/component, integration, API/contract và UI/end-to-end tests.
3. So sánh các cấp độ theo tốc độ phản hồi, chi phí thực thi, chi phí bảo trì và độ chính xác chẩn đoán.
4. Chọn cấp độ kiểm thử dựa trên mục tiêu, ranh giới kiến trúc và rủi ro.
5. Nhận diện test quá nhiều ở UI, unit test phụ thuộc implementation và integration test thiếu kiểm soát.
6. Thiết kế chiến lược kiểm thử cho hệ thống event-driven, bất đồng bộ và có message broker.
7. Thiết kế chiến lược kiểm thử cho hệ thống data-heavy, pipeline ETL và dữ liệu lớn.
8. Kết hợp test doubles, contract tests và integration tests mà không tạo false confidence.
9. Xác định khi nào cần giữ end-to-end journey và khi nào nên chuyển điều kiện xuống tầng thấp hơn.
10. Lập test portfolio cân bằng theo feedback, cost, diagnostics và risk.

## 1. Test pyramid là gì?

Test pyramid thường được vẽ thành ba tầng:

~~~text
                 /\
                / UI \
               / E2E  \
              /--------\
             / Service  \
            / Integration\
           /--------------\
          /   Unit tests   \
         /__________________\

     Nhiều test nhanh ở đáy
     Ít test tích hợp ở giữa
     Một số journey ở đỉnh
~~~

Hình vẽ gợi ý một xu hướng phân bổ, không quy định số lượng tuyệt đối. Đáy thường có nhiều test vì logic nhỏ có thể kiểm tra nhanh và cô lập. Tầng giữa kiểm tra tương tác giữa các thành phần và contract. Đỉnh xác minh một số hành trình người dùng hoàn chỉnh qua hệ thống thật.

### 1.1. Vì sao mô hình này hữu ích?

Mô hình nhắc nhóm cân nhắc bốn câu hỏi:

- Có thể kiểm tra quy tắc ở tầng thấp hơn với oracle rõ không?
- Có cần tích hợp thành phần thật để chứng minh một contract hoặc side effect không?
- Có cần kiểm tra một hành trình qua UI để xác minh wiring và trải nghiệm không?
- Chi phí và thời gian phản hồi của mỗi test có tương xứng với giá trị không?

Nếu mọi condition đều được kiểm tra qua UI, suite thường chậm và failure khó định vị. Nếu chỉ có unit test, nhóm có thể bỏ sót wiring, serialization, cấu hình, quyền ở server hoặc tích hợp thật.

### 1.2. Vì sao đây chỉ là heuristic?

Các hệ thống khác nhau có đặc tính khác nhau:

- Một thư viện thuật toán có thể cần rất nhiều unit/property tests và gần như không có UI.
- Một ứng dụng CRUD có thể cần nhiều API/component tests và một số UI journeys.
- Một hệ thống event-driven cần kiểm tra message contract, ordering, retry và consumer behavior.
- Một nền tảng phân tích dữ liệu cần kiểm tra schema, transformation, reconciliation và chất lượng dữ liệu.
- Một sản phẩm thiết bị hoặc giao diện chuyên dụng có thể cần nhiều system/hardware tests.

Vì vậy, không ép mọi dự án vào cùng hình dạng. Dùng pyramid để phát hiện lệch lạc và đặt câu hỏi, sau đó điều chỉnh theo kiến trúc và risk.

### 1.3. Pyramid không phải mục tiêu phần trăm

Một nhóm không cần đạt một tỷ lệ unit/service/UI cố định để tuyên bố có test pyramid. Thay vào đó, hãy xem:

- Test có bao phủ các risk quan trọng không?
- Test nhanh có phát hiện được lỗi logic sớm không?
- Các ranh giới tích hợp có được xác minh không?
- Journey người dùng cốt lõi có bằng chứng end-to-end không?
- Failure có dễ chẩn đoán và tái hiện không?
- Pipeline có phản hồi trong thời gian nhóm cần không?

## 2. Các tầng kiểm thử và mục tiêu

### 2.1. Unit tests

Unit test kiểm tra một đơn vị nhỏ như function, method hoặc class trong phạm vi được cô lập. Nó thường tập trung vào input/output, nhánh quyết định, invariant hoặc behavior của một thành phần.

Ví dụ trong nền tảng học tập:

- Tính điểm cuối kỳ từ các thành phần điểm.
- Kiểm tra deadline cho phép hoặc từ chối nộp bài.
- Tính capacity còn lại.
- Áp dụng quy tắc phân loại trạng thái submission.
- Kiểm tra policy một học viên chỉ có một registration hợp lệ.

Unit test thường:

- Chạy nhanh.
- Dễ tạo nhiều input và boundary.
- Có failure message gần với logic gây lỗi.
- Ít phụ thuộc network, database hoặc browser.

Nhưng unit test không tự chứng minh database constraint, message delivery, HTTP serialization hay toàn bộ hệ thống hoạt động đúng.

### 2.2. Component/service tests

Component hoặc service test kiểm tra hành vi của một thành phần ở boundary tương đối rõ. Thành phần có thể gồm nhiều class, logic, adapter nội bộ hoặc một service chạy trong môi trường test.

Ví dụ:

- Enrollment service xử lý đăng ký với repository test và event publisher giả.
- API service xác minh request, authorization và response contract.
- Worker xử lý một message và cập nhật trạng thái.
- File-processing service xác minh metadata, validation và kết quả chuyển đổi.

Service test thường cân bằng giữa tốc độ và tính thực tế. Nó kiểm tra nhiều logic cùng nhau nhưng có thể thay dependency ngoài phạm vi bằng fake/stub.

### 2.3. Integration tests

Integration test xác minh hai hay nhiều thành phần phối hợp đúng tại một ranh giới:

- Service với database thật hoặc database engine tương thích.
- Producer với message broker.
- API gateway với authentication provider.
- Worker với object storage.
- Application với search index.
- Migration với schema và dữ liệu cũ.

Integration test có giá trị khi defect có thể xuất hiện ở transaction, serialization, locking, configuration, protocol hoặc wiring. Nó thường tốn thời gian chuẩn bị và vận hành hơn unit test.

### 2.4. API và contract tests

API test kiểm tra hành vi qua giao diện HTTP/RPC hoặc service API:

- Status và response schema.
- Validation và error code.
- Authentication/authorization.
- Business behavior được công bố qua API.
- Idempotency và pagination.

Contract test kiểm tra thỏa thuận giữa provider và consumer: field, type, enum, required/optional semantics, event schema hoặc protocol. Contract test có thể chạy nhanh hơn một E2E journey, nhưng không chứng minh toàn bộ dependency thật đang hoạt động.

API/contract test có thể nằm trong tầng service hoặc integration tùy phạm vi và dependency thực tế; tên tầng không quan trọng bằng việc mô tả rõ thành phần nào thật, thành phần nào được thay.

### 2.5. UI và end-to-end tests

UI test tương tác qua browser, mobile app hoặc giao diện người dùng. E2E test đi qua một hành trình có thể bao gồm nhiều thành phần và service.

Ví dụ:

1. Học viên đăng nhập.
2. Mở lớp đang đăng ký.
3. Chọn một lớp còn chỗ.
4. Xác nhận đăng ký.
5. Thấy trạng thái đăng ký thành công trong danh sách.

UI/E2E có thể phát hiện lỗi wiring, điều hướng, hiển thị, session, integration và trải nghiệm xuyên suốt. Nhưng test có nhiều dependency, thường chậm hơn, nhạy với dữ liệu và thay đổi UI, và failure có thể đến từ nhiều tầng.

### 2.6. Acceptance tests

Acceptance test xác minh sản phẩm đáp ứng tiêu chí chấp nhận hoặc nhiệm vụ người dùng đã thống nhất. Nó có thể được thực hiện ở API, UI, workflow hoặc qua đánh giá của người dùng/nghiệp vụ. Acceptance là mục tiêu/loại kiểm thử theo basis; nó không bắt buộc phải chạy ở UI.

## 3. So sánh tốc độ, chi phí và độ chính xác chẩn đoán

Các xu hướng dưới đây thường gặp, không phải bảo đảm tuyệt đối.

| Cấp độ | Feedback speed | Chi phí thực thi | Chi phí bảo trì | Độ chính xác chẩn đoán thường thấy |
| --- | --- | --- | --- | --- |
| Unit | Rất nhanh | Thấp | Thấp đến trung bình | Cao, nếu test tập trung |
| Component/service | Nhanh | Thấp đến trung bình | Trung bình | Khá cao |
| API/contract | Nhanh đến trung bình | Thấp đến trung bình | Trung bình | Khá cao, gắn với boundary |
| Integration | Trung bình | Trung bình đến cao | Trung bình đến cao | Trung bình đến khá |
| UI/E2E | Chậm hơn | Cao | Cao | Có thể thấp hơn vì nhiều tầng liên quan |

### 3.1. Feedback speed

Feedback speed là thời gian từ lúc thay đổi được kiểm tra đến khi nhóm nhận được kết quả có thể hành động.

Unit test nhanh giúp developer nhận phản hồi ngay trong vòng sửa code. Integration test có thể cần container, database, broker hoặc network. UI/E2E có thể cần browser/device, dữ liệu và nhiều service sẵn sàng.

Không chỉ đo runtime. Cần tính:

- Thời gian queue chờ runner.
- Setup/teardown.
- Thời gian chờ async.
- Thu thập artifact.
- Thời gian phân tích failure.

### 3.2. Chi phí thực thi

Chi phí thực thi gồm:

- CPU/RAM và runner.
- Database, broker, browser/device.
- Môi trường ephemeral hoặc shared.
- Test data và cleanup.
- Thời gian vận hành và quan sát.

Một test nhanh nhưng cần môi trường đắt tiền vẫn có chi phí đáng kể. Ngược lại, một test E2E chạy ít lần trước release có thể xứng đáng nếu bảo vệ hành trình quan trọng.

### 3.3. Chi phí bảo trì

Test cần cập nhật khi requirement, contract, UI, fixture hoặc dependency thay đổi. Test phụ thuộc chi tiết implementation có thể gãy khi refactor dù behavior vẫn đúng. Test E2E dựa vào selector không ổn định hoặc dữ liệu chia sẻ thường có chi phí bảo trì cao.

Hãy ưu tiên assertion theo contract và behavior. Khi thay đổi hợp lệ, cập nhật test basis và expected có kiểm soát; không sửa test chỉ để làm pipeline xanh.

### 3.4. Độ chính xác chẩn đoán

Một test có diagnostic precision tốt giúp thu hẹp vị trí và loại nguyên nhân:

- Unit test fail ở một function với input cụ thể: phạm vi điều tra hẹp.
- Service test fail ở contract hoặc dependency giả: biết thành phần logic có vấn đề.
- Integration test fail: có thể liên quan wiring, protocol, transaction hoặc dependency.
- E2E fail: có thể do UI, API, auth, data, network, worker hoặc service.

E2E không nhất thiết khó chẩn đoán nếu observability tốt. Trace, request ID, screenshot, browser console, backend logs và fixture snapshot có thể làm rõ failure. Nhưng nhiều tầng tham gia khiến việc định vị thường cần nhiều evidence hơn.

## 4. Chọn cấp độ theo mục tiêu kiểm thử

Không bắt đầu bằng câu hỏi “test này thuộc pyramid tầng nào?”. Hãy bắt đầu bằng “điều gì cần được chứng minh?”.

### 4.1. Kiểm tra logic thuần ở unit level

Chọn unit test khi:

- Quy tắc có input/output rõ.
- Có thể tạo nhiều boundary.
- Không cần chứng minh dependency thật.
- Muốn phản hồi nhanh và chẩn đoán hẹp.

Ví dụ: tính điểm, discount, điều kiện deadline, phân loại state.

### 4.2. Kiểm tra một service behavior ở component/service level

Chọn service test khi:

- Cần nhiều class phối hợp trong một service.
- Muốn xác minh validation, policy và orchestration.
- Dependency ngoài có thể thay qua interface.
- Cần kiểm tra response hoặc side effect được ghi nhận.

Ví dụ: service đăng ký lớp với fake repository và recording event publisher.

### 4.3. Kiểm tra contract và ranh giới thật ở integration level

Chọn integration test khi:

- Protocol/serialization có rủi ro.
- Database constraint hoặc transaction quan trọng.
- Message broker, queue, cache hoặc storage có semantics cần xác minh.
- Cần kiểm tra cấu hình và wiring thật.

Ví dụ: xác minh unique constraint ngăn registration trùng khi hai request cạnh tranh.

### 4.4. Kiểm tra journey ở UI/E2E level

Chọn UI/E2E khi:

- Lỗi chỉ xuất hiện khi nhiều tầng phối hợp.
- Hành trình người dùng cốt lõi cần được chứng minh.
- Điều hướng, session, rendering hoặc interaction là một phần của objective.
- Cần xác minh một số cấu hình đại diện end-to-end.

Giữ E2E có mục tiêu và dữ liệu ổn định. Không dùng UI để kiểm tra mọi giá trị biên của một business rule nếu unit/API test có thể làm điều đó nhanh và rõ hơn.

### 4.5. Dùng nhiều tầng cho risk quan trọng

Một risk cao có thể cần evidence ở nhiều tầng:

- Unit test cho rule.
- Integration test cho transaction hoặc policy enforcement.
- E2E test cho một hành trình đại diện.

Các test này không trùng lặp nếu mỗi test chứng minh một khía cạnh khác nhau. Mục tiêu là nhiều lớp bảo vệ có chủ đích, không phải lặp lại cùng assertion ở mọi tầng.

## 5. Ví dụ cùng một requirement ở nhiều tầng

Requirement:

> Học viên ACTIVE có thể đăng ký lớp OPEN còn chỗ; hệ thống không vượt capacity và không tạo đăng ký trùng khi client retry cùng operation.

| Tầng | Test objective | Evidence |
| --- | --- | --- |
| Unit | Policy xác định đúng điều kiện ACTIVE/OPEN/capacity | Return value và branch outcomes |
| Service | Enrollment service tạo registration và phát event đúng | Record fake và event capture |
| API | Request hợp lệ trả contract đúng; request không hợp lệ có error code | Request/response |
| Integration | Database constraint/transaction giữ capacity và uniqueness | DB state với concurrency |
| E2E | Học viên hoàn thành hành trình đăng ký và thấy trạng thái đúng | UI, API trace và registration state |

Không cần copy nguyên một test case qua năm tầng. Chọn objective riêng cho mỗi tầng để tránh test trùng nhưng vẫn bảo vệ các ranh giới quan trọng.

## 6. Anti-pattern: quá nhiều test ở tầng UI

### 6.1. UI suite trở thành regression suite duy nhất

Dấu hiệu:

- Mọi business rule đều được test bằng browser.
- Test cần nhiều bước setup qua UI.
- Pipeline chạy lâu.
- Failure thường do selector, timing hoặc shared data.
- Một lỗi UI làm hàng trăm test fail.

Hậu quả:

- Feedback chậm.
- Chi phí runner và bảo trì cao.
- Khó phân biệt lỗi business logic với lỗi giao diện.
- Boundary và tổ hợp dữ liệu khó mở rộng.

Giải pháp:

- Chuyển logic thuần xuống unit tests.
- Dùng service/API tests cho business behavior và contract.
- Giữ UI/E2E cho journey, rendering và interaction quan trọng.
- Dùng fixture API hoặc seed có kiểm soát để setup.

### 6.2. Một E2E test kiểm tra quá nhiều objective

Ví dụ một test tạo user, tạo lớp, đăng ký, thanh toán, nộp bài, chấm điểm và xuất báo cáo. Nếu fail ở cuối, rất khó biết bước trước có tạo state sai không.

Tách theo journey hoặc objective. Có thể giữ một E2E journey dài nếu toàn bộ hành trình đó là risk cần bảo vệ, nhưng không biến nó thành cách duy nhất kiểm tra từng quy tắc.

### 6.3. Dùng sleep để đồng bộ

Lệnh chờ cố định không bảo đảm worker đã xử lý message. Nó làm test chậm và flaky khi môi trường biến động.

Ưu tiên:

- Poll một trạng thái có điều kiện với timeout giới hạn.
- Await event/test hook phù hợp.
- Dùng correlation ID để truy vấn operation.
- Kiểm tra eventual consistency theo contract.

### 6.4. Selector phụ thuộc layout

Selector dựa trên vị trí, CSS class sinh tự động hoặc cấu trúc DOM sâu dễ gãy. Dùng semantic locator, accessible name hoặc test ID có quản lý. Test ID không thay thế kiểm tra accessibility; nó chỉ tạo một điểm định vị ổn định.

## 7. Anti-pattern: unit test quá cô lập hoặc phụ thuộc implementation

### 7.1. Mock mọi thứ

Nếu test mock mọi dependency và chỉ xác minh method được gọi theo một thứ tự, nó có thể PASS dù behavior thực tế sai.

Ví dụ test xác minh repository.save() được gọi một lần nhưng không kiểm tra record lưu có đúng owner, state và total hay không.

Giải pháp:

- Assert kết quả và invariant có ý nghĩa.
- Dùng fake có behavior phù hợp khi cần.
- Có integration test xác minh adapter/database thật.
- Chỉ mock boundary cần kiểm soát, không mock mọi object nội bộ.

### 7.2. Test private implementation

Test phụ thuộc tên method private, số lần gọi helper hoặc cấu trúc nội bộ có thể gãy khi refactor dù behavior không đổi. Ưu tiên public contract hoặc behavior ở boundary phù hợp.

White-box tests vẫn có thể hữu ích cho thuật toán phức tạp hoặc invariant nội bộ, nhưng cần có lý do và tránh khóa chặt implementation không cần thiết.

### 7.3. Unit test quá nhỏ, không chứng minh behavior

Test một getter/setter hoặc kiểm tra một dòng code có thể tăng số lượng nhưng ít bảo vệ risk. Hãy nhóm assertion theo mục tiêu logic và tập trung vào behavior có ý nghĩa.

### 7.4. Test logic và oracle dùng cùng thuật toán

Nếu test tính expected bằng cùng function production, cùng defect có thể xuất hiện ở cả actual và expected. Dùng dữ liệu tham chiếu độc lập, công thức đơn giản đã kiểm chứng, invariant hoặc example được duyệt.

## 8. Service tests và contract tests làm tầng giữa

Tầng giữa không chỉ là một loại test. Nó có thể chứa component, service, API, contract và integration tests với mức dependency khác nhau.

### 8.1. Service/component tests

Kiểm tra một thành phần qua public interface của nó:

- Request/command vào service.
- Business result.
- State được ghi qua repository test.
- Event/notification được capture.
- Error mapping.

Có thể dùng fake repository, fixed clock, recording publisher hoặc stub gateway.

### 8.2. Consumer/provider contract

Contract test xác minh provider đáp ứng cấu trúc và semantics mà consumer dựa vào:

- Field required/optional.
- Data type và enum.
- Error response.
- Version compatibility.
- Event schema.
- Backward/forward compatibility.

Contract test không chứng minh toàn bộ provider deployment hoạt động, nhưng giúp phát hiện thay đổi phá vỡ consumer sớm.

### 8.3. Khi nào cần integration thật?

Dùng thành phần thật khi defect có thể nằm trong:

- Database transaction/locking.
- Broker acknowledgment/retry.
- Storage permissions.
- Serialization của client/server thật.
- Authentication provider.
- Configuration và wiring.

Môi trường integration nên có namespace, fixture và cleanup riêng. Ghi rõ thành phần nào thật và thành phần nào được thay.

## 9. Chiến lược cho hệ thống event-driven

Hệ thống event-driven có producer, broker, consumer, retry, dead-letter queue và xử lý bất đồng bộ. Test pyramid truyền thống cần được điều chỉnh vì nhiều behavior không thể quan sát chỉ bằng response của request.

### 9.1. Các lớp cần kiểm tra

**Unit:**

- Mapping domain event.
- Quy tắc phát event.
- Idempotency decision.
- Retry policy.
- State transition khi xử lý message.

**Service/component:**

- Consumer xử lý message với recording repository/publisher.
- Handler xử lý duplicate event.
- Outbox publisher chọn và đánh dấu event.
- Error mapping và retry classification.

**Contract:**

- Event schema và version.
- Required fields, event type, key và metadata.
- Compatibility giữa producer và consumer.
- Semantics của ordering, partition key hoặc correlation ID nếu contract quy định.

**Integration:**

- Producer publish lên broker thật hoặc broker test tương thích.
- Consumer subscribe và ack/nack.
- Retry và dead-letter routing.
- Transaction/outbox behavior.
- Ordering trong phạm vi broker cam kết.

**E2E:**

- Một số journey đại diện từ command tới trạng thái cuối.
- Kiểm tra một event đi qua các service quan trọng.
- Xác minh người dùng quan sát được kết quả cuối.

### 9.2. Không assert ngay sau khi gửi event

API trả 202 hoặc producer publish thành công không chứng minh consumer đã hoàn tất. Với eventual consistency:

1. Gửi command có correlation/operation ID.
2. Quan sát trạng thái qua read model hoặc event test interface.
3. Chờ có điều kiện đến timeout hợp lý.
4. Assert trạng thái cuối và side effect.
5. Thu trace nếu timeout.

Không dùng sleep cố định. Timeout phải dựa trên contract/SLO của môi trường test và báo cáo rõ khi hết thời gian.

### 9.3. Idempotency và duplicate delivery

Broker có thể giao lại message. Test nên xác minh:

- Cùng event ID được xử lý theo semantics đã cam kết.
- Side effect không bị lặp ngoài mong muốn.
- Consumer ghi nhận trạng thái xử lý.
- Retry sau lỗi tạm thời không mất message.
- Message poison được đưa tới dead-letter theo policy.

Không giả định exactly-once chỉ vì broker hoặc framework dùng cụm từ đó. Xác định guarantee thực tế ở từng boundary và test behavior quan sát được.

### 9.4. Ordering và concurrency

Nếu nghiệp vụ yêu cầu thứ tự:

- Xác định ordering key.
- Gửi event có sequence/version rõ.
- Kiểm tra consumer xử lý đúng thứ tự được bảo đảm.
- Kiểm tra event đến trễ hoặc duplicate.
- Kiểm tra hai consumer cạnh tranh cùng entity.

Không assert thứ tự toàn cục nếu broker chỉ bảo đảm thứ tự trong một partition/key.

### 9.5. Một event-driven test harness

Harness hữu ích có thể cung cấp:

- Broker test instance hoặc container.
- Topic/queue namespace riêng theo run.
- Producer test client.
- Consumer observation hoặc read model.
- Correlation ID.
- Timeout có điều kiện.
- Cleanup và log/trace.

Không tạo test harness bypass authorization hoặc làm sai transaction semantics của production.

## 10. Chiến lược cho hệ thống data-heavy

Hệ thống data-heavy có thể xử lý dữ liệu lớn, pipeline nhiều bước, ETL/ELT, báo cáo, machine learning features hoặc batch jobs. Số lượng row và thời gian chạy khiến chỉ dựa vào UI/E2E không thực tế.

### 10.1. Các lớp kiểm tra phù hợp

**Unit:**

- Hàm transform.
- Mapping và normalization.
- Quy tắc null/default.
- Tính toán và rounding.
- Validation của một record.

**Component/service:**

- Một pipeline stage với input fixture và output schema.
- Batch processor với fake storage.
- Aggregation service với dataset nhỏ có expected rõ.

**Data contract/schema:**

- Column names/types/nullability.
- Enum/domain constraints.
- Schema evolution.
- Required keys và referential relationships.

**Integration:**

- Kết nối database/object storage/warehouse.
- Partitioning và checkpoint.
- Transaction/commit semantics.
- Job orchestration và retry.

**System/data reconciliation:**

- Row counts và aggregate totals.
- Completeness và freshness.
- Duplicate detection.
- Referential integrity.
- Source-to-target reconciliation.

### 10.2. Dataset nhỏ có expected chính xác

Tạo fixture nhỏ nhưng đại diện cho các condition:

- Giá trị bình thường.
- Null/missing.
- Duplicate.
- Boundary.
- Late-arriving record.
- Out-of-order record.
- Invalid schema.
- Empty partition.

Expected output có thể được tính độc lập và lưu như golden dataset đã review. Không cần dùng toàn bộ dữ liệu production để kiểm tra logic.

### 10.3. Invariant và reconciliation

Ví dụ pipeline tổng hợp điểm:

- Tổng số submission đầu vào phải được giải thích bởi số bản ghi accepted, rejected và duplicate.
- Điểm cuối kỳ nằm trong miền cho phép.
- Mỗi submission thuộc đúng student và assignment.
- Aggregate theo lớp khớp với tổng từ record chi tiết theo rule.

Test reconciliation kiểm tra tính nhất quán giữa các stage hoặc nguồn dữ liệu. Nếu có filtering hợp lệ, công thức cần thể hiện rõ số lượng bị loại và lý do.

### 10.4. Property-based và metamorphic tests

Với dữ liệu lớn hoặc không dễ liệt kê expected cho mọi input, kiểm tra property:

- Sorting không làm mất hoặc nhân đôi record.
- Normalize rồi serialize/parse giữ semantics.
- Chia một batch thành các partition không đổi aggregate nếu phép toán có tính chất tương ứng.
- Chạy lại job idempotent không làm tổng bị cộng hai lần.
- Thay đổi thứ tự input không đổi kết quả nếu order không có ý nghĩa.

Chỉ dùng property khi nghiệp vụ và phép toán thực sự có tính chất đó. Ví dụ phép cộng số thực có thể có sai khác rounding theo thứ tự; không giả định mọi aggregation đều associative chính xác.

### 10.5. Sampling và test dữ liệu lớn

Sampling hữu ích để kiểm tra nhanh dữ liệu lớn nhưng không thay thế kiểm tra toàn bộ invariant quan trọng. Kết hợp:

- Full checks cho schema, counts hoặc constraints có thể tính hiệu quả.
- Sampling cho kiểm tra nội dung phức tạp.
- Partition-level checks.
- Stratified samples theo nguồn, thời gian, tenant hoặc loại record.
- Performance/load tests trên volume đại diện.

Ghi rõ sampling strategy, seed và phạm vi. Không kết luận toàn bộ dataset đúng từ một sample nhỏ.

### 10.6. Data quality và drift

Theo dõi:

- Completeness.
- Validity.
- Uniqueness.
- Consistency.
- Timeliness/freshness.
- Distribution drift.
- Referential integrity.

Threshold cần căn cứ vào baseline và nghiệp vụ. Một phân phối thay đổi không tự động là defect; có thể do hành vi người dùng hoặc mùa vụ. Cần phân biệt alert bất thường với kết luận sai dữ liệu.

## 11. Chọn hình dạng test portfolio thay cho áp dụng máy móc

Một số hệ thống phù hợp với pyramid cổ điển; một số khác có thể giống kim cương (diamond), trophy, honeycomb hoặc một cấu trúc riêng. Tên hình không quan trọng bằng sự phân bổ bằng chứng.

### 11.1. Ứng dụng service/API

Có thể có:

- Nhiều unit tests cho domain logic.
- Nhiều service/API tests cho behavior và contract.
- Một số integration tests cho database, queue và identity.
- Một số UI/E2E journey.

Tầng service/API có thể lớn hơn unit layer nếu rủi ro tập trung ở boundary và orchestration.

### 11.2. Ứng dụng UI-heavy

Có thể cần thêm UI component/visual/accessibility tests, nhưng vẫn nên giữ logic nghiệp vụ ở tầng phù hợp. Không phải mọi test UI đều là E2E; component tests có thể chạy nhanh và cô lập.

### 11.3. Hệ thống event-driven

Portfolio có thể nhấn mạnh:

- Event schema/contract.
- Consumer component tests.
- Broker integration tests.
- Retry, idempotency, ordering và outbox.
- Ít E2E nhưng có trace xuyên workflow.

### 11.4. Hệ thống data-heavy

Portfolio có thể nhấn mạnh:

- Transform/unit/property tests.
- Schema/data contract tests.
- Pipeline-stage tests.
- Integration với warehouse/storage.
- Reconciliation và data quality.
- Volume/performance tests.

UI có thể chỉ là lớp trình bày và không phải nơi thích hợp để xác minh tính đúng đắn của dữ liệu.

### 11.5. Hệ thống legacy hoặc khó cô lập

Có thể bắt đầu bằng characterization tests ở service/API boundary, contract tests cho dependency và một số E2E smoke. Sau đó tách logic có risk cao thành unit/component-testable. Không cần tái cấu trúc toàn bộ trước khi có thể tăng bằng chứng.

## 12. Anti-pattern khi xây test portfolio

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Tất cả test ở UI | Chậm, flaky, failure khó định vị | Chuyển rule xuống unit/service; giữ journey cần thiết |
| Chỉ có unit tests | Bỏ sót wiring, protocol, database và workflow | Bổ sung contract/integration/E2E theo risk |
| Mock mọi dependency | False confidence, không kiểm tra boundary thật | Chọn dependency thật ở integration tests |
| Một E2E test quá dài | Nhiều nguyên nhân có thể làm test fail | Tách objective; giữ journey đại diện |
| Sleep cố định cho async | Chậm và không ổn định | Await state/event có timeout |
| Dùng shared mutable data | Test ảnh hưởng lẫn nhau | Namespace và fixture riêng |
| Assert implementation details | Refactor hợp lệ làm test gãy | Assert contract và behavior |
| Test trùng ở mọi tầng | Chi phí cao nhưng coverage không tăng | Phân vai objective cho từng tầng |
| Chỉ nhìn số lượng test | Không biết risk được bảo vệ không | Trace requirement/rule/risk |
| Chạy test không theo risk | Tốn pipeline cho test ít giá trị | Chọn cadence và release gate theo risk |
| Không có observability | E2E và async failure khó điều tra | Correlation ID, logs, trace, artifacts |
| Chỉ dùng sample cho data quality | Bỏ sót lỗi hiếm hoặc tập trung theo partition | Kết hợp full invariants, partition và sampling |

## 13. Thiết kế feedback loop và lịch chạy

Không phải test nào cũng cần chạy ở mọi commit. Lịch chạy cần cân bằng tốc độ phản hồi, tài nguyên và risk.

| Thời điểm | Test thường phù hợp | Mục tiêu |
| --- | --- | --- |
| Khi code locally | Unit, component nhanh | Phản hồi tức thì |
| Pull request | Unit, service, contract, integration trọng yếu | Ngăn regression sớm |
| Sau merge | Regression rộng hơn, integration | Xác minh tích hợp |
| Nightly | Ma trận cấu hình, event/data pipeline, test lâu | Mở rộng condition |
| Trước release | Risk-based regression, E2E journey, migration | Bằng chứng release |
| Sau deployment | Smoke/synthetic checks | Xác minh môi trường thực |

### 13.1. Release gate

Release gate là tập điều kiện bắt buộc trước khi phát hành. Gate nên dựa trên risk:

- Test critical security phải PASS.
- Invariant tài chính/dữ liệu phải đạt.
- Migration và rollback/recovery cần bằng chứng.
- E2E journey cốt lõi phải hoạt động.
- Risk chưa kiểm tra cần được chấp nhận chính thức hoặc có mitigation.

Không đặt gate chỉ theo tổng phần trăm coverage nếu nó che risk critical chưa đạt.

### 13.2. Quản lý test chậm hoặc flaky

Test chậm có thể chuyển sang nightly hoặc chạy theo risk, sau khi đánh giá ảnh hưởng tới feedback. Test flaky cần owner, evidence, deadline xử lý và trạng thái quarantine rõ. Không tính test bị quarantine như bằng chứng PASS.

### 13.3. Đo thời gian chẩn đoán

Theo dõi không chỉ runtime mà cả:

- Thời gian từ failure đến khi xác định tầng lỗi.
- Tỷ lệ false alarm.
- Số lần retry.
- Tỷ lệ test cần chạy lại vì môi trường.
- Thời gian bảo trì.

Một suite nhanh nhưng có nhiều false positive có thể làm feedback thực tế chậm hơn suite dài hơn nhưng đáng tin.

## 14. Worked design: chọn test cho hệ thống đăng ký lớp event-driven

### 14.1. Bối cảnh

Khi học viên đăng ký lớp:

1. Enrollment API xác thực request.
2. Service kiểm tra eligibility và capacity.
3. Database tạo registration.
4. Outbox ghi event RegistrationConfirmed trong transaction.
5. Publisher chuyển event tới broker.
6. Notification worker gửi thông báo.
7. Read model cập nhật danh sách đăng ký.

Các risk chính:

- Vượt capacity khi hai request cạnh tranh.
- Tạo registration trùng khi retry.
- Commit registration nhưng mất event.
- Consumer xử lý duplicate event và gửi thông báo hai lần.
- Read model cập nhật trễ hoặc sai.
- UI hiển thị thành công dù operation thất bại.

### 14.2. Phân rã test objective

| Objective | Tầng phù hợp | Vì sao |
| --- | --- | --- |
| Eligibility và capacity policy | Unit | Logic có input/output rõ, cần nhiều boundary |
| Service tạo registration và outbox record | Service/component | Kiểm tra orchestration và transaction boundary của service |
| Unique constraint và cạnh tranh chỗ cuối | Integration/concurrency | Cần database semantics thật |
| Event schema và version | Contract | Bảo vệ producer/consumer compatibility |
| Outbox publisher và broker acknowledgment | Integration | Cần xác minh protocol và delivery |
| Consumer idempotency | Component + broker integration | Kiểm tra logic và duplicate delivery |
| Read model cập nhật | Integration/component | Xác minh projection và eventual consistency |
| Học viên đăng ký và thấy trạng thái | E2E | Một journey người dùng quan trọng |

### 14.3. Một bộ test cụ thể

**Unit tests**

- ACTIVE + OPEN + còn chỗ → đủ điều kiện.
- INACTIVE → từ chối.
- CLOSED → từ chối.
- Capacity bằng max → từ chối.
- Student đã đăng ký → theo semantics duplicate.

**Service tests**

- Khi policy cho phép, service tạo registration.
- Outbox record chứa đúng registration ID và event version.
- Khi repository fail, service trả lỗi và không giả lập event đã commit.
- Retry cùng operation key trả kết quả nhất quán theo contract.

**Integration tests**

- Hai request cạnh tranh chỗ cuối không làm vượt capacity.
- Database transaction ghi registration và outbox atomically.
- Publisher gửi event và đánh dấu outbox theo đúng protocol.
- Consumer ack/nack và retry theo policy.

**Contract tests**

- RegistrationConfirmed có event ID, registration ID, schema version và occurred-at.
- Consumer chấp nhận schema hiện hành và xử lý version tương thích theo policy.
- Required fields và enum được xác minh.

**E2E tests**

- Học viên đăng nhập, chọn lớp còn chỗ, đăng ký và thấy trạng thái.
- Một journey kiểm tra thông báo cuối cùng nếu notification là phần quan trọng của trải nghiệm.

### 14.4. Điều không nên làm

- Không kiểm tra mọi tổ hợp eligibility bằng browser.
- Không dùng thời gian chờ cố định để chờ notification.
- Không mock database trong test chứng minh concurrency.
- Không giả định publish thành công đồng nghĩa consumer đã xử lý.
- Không assert thứ tự toàn cục của event nếu broker không cam kết.
- Không dùng một E2E test để thay thế contract và integration tests.

### 14.5. Quan sát và chẩn đoán

Mỗi operation nên có:

- Operation/correlation ID.
- Registration ID.
- Outbox event ID.
- Broker message ID.
- Consumer processing status.
- Read model version hoặc watermark.

Khi E2E timeout, trace cho biết request dừng ở API, transaction, publisher, broker, consumer hay projection. Nhờ vậy test đỉnh vẫn có thể chẩn đoán thay vì chỉ báo không thấy thông báo.

## 15. Worked design: hệ thống pipeline dữ liệu lớn

### 15.1. Bối cảnh

Một pipeline nhận submission events, chuẩn hóa dữ liệu, loại duplicate, tính điểm tổng hợp và tạo báo cáo theo lớp.

Rủi ro:

- Schema producer đổi nhưng consumer chưa cập nhật.
- Record duplicate làm tổng điểm tăng hai lần.
- Null hoặc missing field bị thay bằng default sai.
- Late-arriving event bị bỏ qua.
- Partition lỗi không được chạy lại.
- Aggregate không khớp dữ liệu nguồn.
- Pipeline chạy lâu hoặc dùng quá nhiều tài nguyên.

### 15.2. Phân bổ test

| Mục tiêu | Tầng phù hợp | Evidence |
| --- | --- | --- |
| Normalize từng record | Unit/property | Input/output và invariants |
| Quy tắc loại duplicate | Unit/component | Fixture với event ID trùng |
| Schema evolution | Contract/schema | Compatibility report |
| Một pipeline stage đọc/ghi storage | Component/integration | Dataset fixture và output |
| Checkpoint/retry partition | Integration | Checkpoint và record count |
| Source-to-target reconciliation | Data/system | Counts, totals và rejected reasons |
| Volume và throughput | Performance | Runtime, resource và throughput |
| Báo cáo hiển thị cho người dùng | Một số UI/E2E | Journey và report rendering |

### 15.3. Không dùng UI để xác minh hàng triệu record

UI có thể chứng minh người dùng mở được báo cáo và thấy các chỉ số chính. Nhưng tính đúng đắn của hàng triệu record nên được kiểm tra qua data contract, invariant, reconciliation và query có kiểm soát.

### 15.4. Dataset test đại diện

Tạo fixture có:

- Record hợp lệ.
- Duplicate event.
- Missing/null.
- Timestamp ngoài thứ tự.
- Record đến muộn.
- Giá trị biên.
- Partition rỗng.
- Schema version cũ và mới.

Expected aggregate phải được tính độc lập. Nếu sử dụng sample, ghi seed, partition và cách chọn mẫu.

## 16. Cách đánh giá test portfolio

Một portfolio cân bằng cần trả lời:

### 16.1. Mục tiêu

- Mỗi test có objective và test basis rõ?
- Có test ở tầng phù hợp để kiểm tra objective?
- Các test nhiều tầng có vai trò riêng hay chỉ trùng lặp?

### 16.2. Feedback và chi phí

- Pull request có phản hồi đủ nhanh?
- Test chậm có được lên lịch hợp lý?
- Setup/cleanup có ổn định?
- Chi phí runner và maintenance có tương xứng?

### 16.3. Chẩn đoán

- Failure có expected/actual và evidence?
- Có thể định vị tầng lỗi?
- Có correlation ID/trace cho workflow phân tán?
- Flaky rate và false alarm có được theo dõi?

### 16.4. Risk

- Risk critical/high có test phù hợp?
- Negative, boundary, concurrency và failure recovery được xem xét?
- Có test cho contract và integration thật?
- Những risk chưa có evidence được hiển thị rõ?

### 16.5. Coverage và giới hạn

- Requirement/rule/risk có traceability?
- Test đã thiết kế có được phân biệt với test đã chạy và PASS?
- Test doubles có được khai báo?
- Phạm vi chưa kiểm tra được ghi nhận?

## 17. Bài tập thực hành: thiết kế portfolio cho chức năng nộp bài

Một nền tảng học tập có chức năng nộp bài:

- Học viên ACTIVE được nộp khi assignment OPEN và chưa quá deadline.
- File chỉ nhận PDF hoặc DOCX, tối đa 20 MiB.
- Submission được lưu và phát event SubmissionCreated.
- Worker quét file bất đồng bộ rồi cập nhật trạng thái SCANNED hoặc REJECTED.
- Học viên chỉ xem được submission của mình.
- Giảng viên được phân công xem bài của lớp.
- Dashboard hiển thị số submission theo trạng thái.

Rủi ro:

1. Học viên nộp sau deadline.
2. File không hợp lệ vẫn được chấp nhận.
3. Event bị mất sau khi submission commit.
4. Worker xử lý duplicate event và quét hai lần.
5. Người học xem được file của người khác.
6. Dashboard đếm sai do projection cập nhật trễ.

### Câu hỏi

1. Chọn unit tests nào?
2. Chọn service/component tests nào?
3. Chọn integration và contract tests nào?
4. Giữ lại những UI/E2E journeys nào?
5. Làm sao kiểm tra xử lý event bất đồng bộ mà không dùng thời gian chờ cố định?
6. Nếu dashboard data-heavy, nên xác minh count ở đâu?
7. Nêu hai anti-pattern cần tránh.

### Lời giải định hướng

**1. Unit tests:**

- Eligibility theo ACTIVE/OPEN/deadline.
- Boundary deadline trước/tại/sau.
- File type và size validation.
- State transition SCANNED/REJECTED.
- Policy quyền theo actor/resource.
- Logic tính số lượng theo trạng thái nếu là hàm thuần.

**2. Service/component tests:**

- Submission service tạo record và outbox/event intent.
- Worker xử lý file fixture với scanner fake.
- Duplicate event không tạo side effect ngoài policy.
- Authorization service trả đúng decision.

**3. Integration/contract:**

- Database transaction và outbox.
- Event schema SubmissionCreated.
- Broker delivery/ack/retry.
- Object storage permissions và file metadata.
- Worker integration với scanner sandbox.
- Projection/read model cập nhật đúng.

**4. UI/E2E journeys:**

- Học viên nộp file hợp lệ và thấy trạng thái cuối.
- Học viên không truy cập được submission của người khác.
- Giảng viên được phân công xem submission của lớp.

Không cần chạy mọi file type/size boundary qua UI nếu API/component test đã bao phủ rule.

**5. Async:** gửi request với correlation ID, chờ read model hoặc worker status đạt SCANNED/REJECTED bằng polling có timeout hoặc event test observer; thu trace khi timeout. Không dùng sleep cố định.

**6. Dashboard:** xác minh aggregation qua query/data reconciliation và fixture dataset ở component/integration/data tests; UI chỉ xác minh biểu diễn và filter của dashboard.

**7. Anti-pattern:** mọi condition đều chạy qua UI; mock broker/database trong test cần chứng minh integration thật; hoặc dùng thời gian chờ cố định để chờ worker. Có thể nêu thêm test dài nhiều objective và shared mutable data.

## 18. Checklist cân bằng test portfolio

### Mục tiêu và cấp độ

- [ ] Mỗi test có objective và expected rõ?
- [ ] Chọn tầng theo behavior và boundary cần chứng minh?
- [ ] Unit tests kiểm tra logic và boundary quan trọng?
- [ ] Service/component tests kiểm tra orchestration trong phạm vi?
- [ ] Integration/contract tests xác minh ranh giới có rủi ro?
- [ ] UI/E2E chỉ giữ các journey và interaction có giá trị?

### Feedback và chi phí

- [ ] Test nhanh chạy ở local/PR?
- [ ] Test chậm được lên lịch theo risk?
- [ ] Setup, data và cleanup có thể tái hiện?
- [ ] Chi phí runner và bảo trì được theo dõi?
- [ ] Failure có thể chẩn đoán trong thời gian hợp lý?

### Event-driven và data-heavy

- [ ] Event schema/version có contract tests?
- [ ] Retry, duplicate, ordering và idempotency có test?
- [ ] Async được chờ theo condition/timeout thay vì sleep?
- [ ] Data schema, transformation, invariant và reconciliation có test?
- [ ] Sampling strategy và giới hạn evidence được ghi rõ?

### Chất lượng và risk

- [ ] Test doubles và dependency thật được phân biệt?
- [ ] Risk critical/high có bằng chứng phù hợp?
- [ ] Negative, boundary, concurrency và recovery được xem xét?
- [ ] Flaky tests có owner và kế hoạch xử lý?
- [ ] Coverage được đo theo requirement/rule/risk, không chỉ số lượng test?

**Ghi nhớ:** test pyramid là heuristic để suy nghĩ về tốc độ, chi phí và khả năng chẩn đoán của các tầng kiểm thử; nó không áp đặt tỷ lệ chung cho mọi sản phẩm. Dùng unit tests để kiểm tra logic nhanh, service/component và contract tests để kiểm tra behavior ở boundary, integration tests để xác minh dependency thật, và một số UI/E2E journeys để bảo vệ trải nghiệm xuyên suốt. Với hệ thống event-driven, chú trọng event contract, retry, idempotency, ordering và eventual consistency. Với hệ thống data-heavy, chú trọng schema, transformation, invariant và reconciliation. Hãy thiết kế portfolio theo risk và bằng chứng cần có, rồi đo feedback, độ tin cậy và chi phí để điều chỉnh.
