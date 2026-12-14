# Điểm mù khi chỉ có phép kiểm thử rất nhỏ hoặc chỉ có E2E

Một hệ thống có hàng nghìn unit test xanh vẫn có thể không đăng nhập được khi chạy qua API gateway. Một luồng end-to-end (E2E) hoàn chỉnh có thể Pass nhưng vẫn bỏ sót lỗi tính thuế ở một giá trị biên hiếm gặp. Hai tình huống này cho thấy không có một cấp độ kiểm thử nào tự nó tạo ra đủ bằng chứng cho mọi loại rủi ro.

Các phép kiểm thử nhỏ, tập trung vào một hàm hoặc một thành phần, giúp xác minh logic cục bộ nhanh và định vị lỗi chính xác. E2E đi qua nhiều thành phần để xác minh wiring, cấu hình và hành trình nghiệp vụ trong môi trường gần thực tế. Giữa hai đầu này còn có component, contract và integration test, giúp kiểm tra ranh giới cụ thể với chi phí và phạm vi phù hợp.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào điểm mù của chiến lược chỉ dùng test rất nhỏ hoặc chỉ dùng E2E, từ đó thiết kế một tập kiểm thử cân bằng theo rủi ro, khả năng quan sát và chi phí.

Sau bài học, người học có thể:

- Giải thích test nhỏ và E2E cung cấp những loại bằng chứng khác nhau.
- Nhận diện lỗi logic mà E2E ít có khả năng phát hiện và lỗi tích hợp mà unit test không thể phát hiện.
- So sánh local correctness, diagnostic precision, end-to-end wiring và production-like confidence.
- Phân biệt unit, component, contract, integration, API và E2E test theo phạm vi.
- Đánh giá tốc độ, độ ổn định, chi phí bảo trì và khả năng chẩn đoán của từng lớp.
- Chọn test level dựa trên claim, rủi ro và nguồn quan sát.
- Thiết kế suite nhiều lớp mà không áp dụng máy móc một tỷ lệ test cố định.
- Thực hành phân bổ test cho một luồng checkout và giải thích khoảng trống còn lại.

## 1. Vì sao một cấp độ kiểm thử không đủ?

Một test chỉ chứng minh điều nằm trong phạm vi nó thực sự thực hiện và quan sát. Test gọi trực tiếp một hàm tính tiền có thể chứng minh công thức của hàm với các input đã chọn. Nó không tự chứng minh API nhận đúng currency, database lưu đúng giá trị, message broker nhận event hoặc giao diện hiển thị đúng trạng thái.

Ngược lại, một E2E test đi qua giao diện, API và nhiều dịch vụ có thể chứng minh một hành trình cụ thể hoạt động trong một cấu hình. Nhưng nó không tự kiểm tra mọi tổ hợp đầu vào, mọi nhánh logic, mọi điều kiện đồng thời hoặc mọi trạng thái lỗi. Một E2E happy path có thể chạy qua một giá trị thông thường và bỏ sót lỗi tại ranh giới làm tròn, phân quyền hoặc retry.

### 1.1. Phạm vi test quyết định điều test có thể chứng minh

Ví dụ với chức năng thanh toán:

- Unit test có thể kiểm tra công thức tính tổng với nhiều mức thuế và giảm giá.
- Component test có thể kiểm tra Payment Service xử lý response của provider theo contract.
- Contract test có thể kiểm tra provider và consumer hiểu cùng schema.
- Integration test có thể xác minh transaction và dữ liệu được lưu đúng.
- E2E test có thể xác minh người dùng hoàn tất checkout và nhìn thấy xác nhận.

Mỗi lớp trả lời một nhóm câu hỏi khác nhau. Một test Pass không mở rộng bằng chứng sang những thành phần mà nó không đi qua hoặc không quan sát.

### 1.2. Cân bằng không có nghĩa chia đều số lượng

Suite cân bằng không nhất thiết có cùng số unit, integration và E2E test. Nó cần có đủ bằng chứng ở những ranh giới quan trọng, ưu tiên rủi ro cao và giữ thời gian phản hồi có thể chấp nhận.

Một module tính thuế phức tạp có thể cần nhiều unit test. Một ứng dụng tích hợp nhiều dịch vụ có thể cần nhiều contract và integration test. E2E thường được chọn lọc cho những hành trình nghiệp vụ có giá trị cao.

## 2. Test nhỏ: local correctness và diagnostic precision

Trong bài này, “test nhỏ” chủ yếu chỉ các phép kiểm thử nhanh, phạm vi hẹp như unit test và một số component test cô lập. Chúng kiểm tra một đơn vị logic hoặc một thành phần qua interface rõ ràng, thường kiểm soát dependency bằng fixture hoặc test double.

### 2.1. Local correctness

Local correctness là mức độ một hàm, class hoặc thành phần thực hiện đúng quy tắc trong phạm vi được kiểm tra.

Ví dụ, hàm tính tổng đơn hàng nhận các dòng hàng, thuế và giảm giá. Unit test có thể kiểm tra:

- Tổng khi không có giảm giá.
- Tổng khi có giảm giá phần trăm.
- Tổng khi có giảm giá cố định.
- Giá trị ở ngưỡng miễn phí vận chuyển.
- Làm tròn tiền tệ.
- Input âm hoặc không hợp lệ.
- Tổng ở giới hạn số lớn.

Với dữ liệu và oracle phù hợp, test nhỏ có thể kiểm tra nhiều trường hợp với tốc độ cao.

### 2.2. Diagnostic precision

Diagnostic precision là khả năng giúp người phát triển xác định khu vực gây lỗi nhanh và chính xác. Test nhỏ thường có lợi thế vì:

- Ít thành phần tham gia.
- Ít dependency bên ngoài.
- Input và trạng thái ban đầu dễ kiểm soát.
- Failure thường gắn với một assertion cụ thể.
- Có thể chạy lại nhanh.

Nếu unit test cho hàm tính thuế fail tại input có mức thuế đặc biệt, phạm vi điều tra ban đầu hẹp hơn nhiều so với một E2E test báo checkout thất bại sau 40 giây.

### 2.3. Tốc độ và khả năng lặp lại

Test nhỏ thường:

- Khởi động nhanh.
- Ít phụ thuộc môi trường.
- Có thể chạy trên mỗi lần thay đổi code.
- Dễ chạy song song.
- Dễ tạo nhiều bộ dữ liệu.

Những đặc điểm này làm test nhỏ phù hợp với vòng phản hồi của developer và regression thường xuyên.

### 2.4. Điểm mù của test nhỏ

Test nhỏ không tự chứng minh:

- Các module được nối với nhau đúng.
- Dependency injection hoặc cấu hình runtime đúng.
- Serialization và deserialization tương thích.
- Database schema, migration và transaction hoạt động đúng.
- Middleware xác thực và phân quyền được cấu hình đúng.
- HTTP route, gateway, proxy và TLS hoạt động đúng.
- Queue, event broker và consumer thật giao tiếp được.
- Provider bên ngoài chấp nhận request.
- UI hiển thị đúng trạng thái cuối.

Nếu mọi dependency đều được mock, test có thể Pass trong khi hợp đồng giữa các thành phần đã lệch nhau.

## 3. E2E: wiring và production-like confidence

E2E test kiểm tra một hành trình qua nhiều ranh giới của hệ thống, từ tác nhân hoặc giao diện đầu vào đến kết quả nghiệp vụ cuối. E2E có thể chạy qua browser, API gateway, service, database, broker và dependency sandbox hoặc môi trường gần production.

### 3.1. End-to-end wiring

Wiring là việc các thành phần được kết nối và cấu hình đúng để phối hợp. E2E có thể phát hiện:

- UI gọi sai endpoint.
- API gateway route sai service.
- Token không được chuyển tiếp đúng.
- Service không thể kết nối database.
- Event không tới consumer.
- Cấu hình feature flag không đúng.
- Response không được chuyển thành trạng thái UI mong đợi.

Đây là những failure thường nằm ngoài phạm vi unit test cô lập.

### 3.2. Production-like confidence

Production-like confidence là mức tin cậy tăng lên khi test chạy trong điều kiện gần với cách hệ thống được triển khai và sử dụng thật. Điều đó có thể bao gồm:

- Các service thật được triển khai cùng nhau.
- Cấu hình và middleware gần production.
- Database hoặc broker cùng loại với production.
- Luồng xác thực và quyền thực tế.
- Network boundary và serialization thật.
- Dependency sandbox hoặc môi trường thử nghiệm của provider.

E2E trên môi trường gần production cung cấp bằng chứng về sự phối hợp. Tuy nhiên, nếu payment provider được thay bằng mock, test không chứng minh provider thật sẽ chấp nhận giao dịch. Báo cáo phải nêu rõ dependency nào là thật, sandbox hay test double.

### 3.3. Giá trị của một hành trình E2E

Ví dụ hành trình checkout:

1. Người dùng đăng nhập.
2. Thêm sản phẩm vào giỏ.
3. Áp dụng mã giảm giá.
4. Chọn địa chỉ giao hàng.
5. Gửi thanh toán qua sandbox.
6. Hệ thống tạo đơn.
7. Người dùng nhìn thấy trang xác nhận.

Một E2E test có thể xác minh các bước phối hợp và kết quả cuối. Nó đặc biệt hữu ích để phát hiện lỗi wiring và cấu hình xuyên suốt.

### 3.4. Điểm mù của E2E

E2E thường không hiệu quả để kiểm tra toàn bộ:

- Mọi giá trị biên của một thuật toán.
- Tất cả tổ hợp quy tắc giảm giá.
- Mọi nhánh validation nhỏ.
- Tất cả lỗi domain và mã lỗi.
- Mọi tình huống concurrency hiếm.
- Mọi tổ hợp timezone, locale và precision.
- Nguyên nhân chính xác của một failure sâu trong nhiều service.

Một E2E test có thể Pass ở một bộ dữ liệu phổ biến nhưng vẫn bỏ sót một defect logic chỉ xuất hiện với số tiền lớn hoặc một trạng thái đặc biệt.

## 4. So sánh test nhỏ và E2E

| Tiêu chí | Test nhỏ (unit/component cô lập) | E2E |
| --- | --- | --- |
| Phạm vi | Một hàm, class hoặc thành phần | Hành trình qua nhiều thành phần |
| Mục tiêu mạnh | Logic cục bộ, quy tắc và nhánh | Wiring, cấu hình và luồng nghiệp vụ |
| Diagnostic precision | Thường cao | Thường thấp hơn do nhiều thành phần tham gia |
| Tốc độ | Thường nhanh | Thường chậm |
| Dependency | Thường được kiểm soát hoặc thay thế | Nhiều dependency thật hoặc sandbox |
| Dữ liệu | Dễ tạo và cô lập | Cần chuẩn bị nhiều trạng thái liên quan |
| Độ ổn định | Thường dễ giữ ổn định | Dễ chịu ảnh hưởng từ môi trường và thời gian |
| Chi phí xây dựng | Thấp đến trung bình mỗi test | Thường cao hơn |
| Chi phí bảo trì | Có thể tăng khi coupling nội bộ quá chặt | Có thể tăng khi UI, workflow hoặc môi trường đổi |
| Failure thường bỏ sót | Wiring, cấu hình, contract và tích hợp thật | Nhánh logic hiếm, tổ hợp input lớn và chi tiết thuật toán |
| Bằng chứng tốt nhất | Kết quả cục bộ với oracle rõ | Hành trình thực tế qua boundary |

Không nên diễn giải bảng này thành quy tắc tuyệt đối. Một component test có database thật có thể phát hiện lỗi migration; một E2E test có thể phát hiện một số lỗi nghiệp vụ nếu có input và assertion phù hợp. Phạm vi thực tế phụ thuộc test đi qua thành phần nào và quan sát điều gì.

## 5. Những failure test nhỏ có thể bỏ sót

### 5.1. Sai route hoặc cấu hình gateway

Unit test của Order Service gọi trực tiếp service và Pass. Nhưng API gateway route /orders tới một phiên bản service cũ hoặc sai path. Người dùng nhận 404.

Test nhỏ không đi qua gateway nên không phát hiện.

### 5.2. Serialization không tương thích

Unit test dùng object nội bộ và xác minh field amount là số nguyên. Nhưng API serializer phát amount thành chuỗi hoặc đổi tên field. Consumer không đọc được response.

Contract hoặc API integration test có thể phát hiện lỗi này.

### 5.3. Database migration sai

Repository test dùng in-memory fake có field mới, trong khi migration trên database thật chưa thêm cột hoặc constraint. Test nhỏ Pass nhưng deployment lỗi.

Integration test với database cùng loại và migration thực tế giúp kiểm tra ranh giới này.

### 5.4. Transaction không nguyên tử

Unit test kiểm tra hàm cập nhật trạng thái và Pass. Nhưng trong môi trường thật, cập nhật đơn commit trước khi ghi payment record; nếu bước sau lỗi, dữ liệu ở trạng thái một phần.

Integration test với transaction thật hoặc failure injection phù hợp mới kiểm tra được tính nguyên tử.

### 5.5. Middleware xác thực không được gắn

Test domain authorization gọi trực tiếp policy và Pass. Nhưng route production quên áp dụng middleware hoặc lấy sai identity claim. Người dùng không có quyền vẫn truy cập được.

API security integration test và E2E theo role giúp phát hiện lỗi ở boundary.

### 5.6. Event không tới consumer

Unit test kiểm tra publisher mock được gọi. Nhưng broker topic sai, credential thiếu hoặc consumer subscription không hoạt động. Không có thông báo hay cập nhật sau thao tác.

Contract và messaging integration test kiểm tra payload và kết nối; E2E chọn lọc có thể xác minh side effect cuối.

## 6. Những failure E2E có thể bỏ sót

### 6.1. Giá trị biên không được chọn

E2E checkout dùng đơn hàng 100.000 đồng và Pass. Công thức tính thuế sai khi tổng tiền nằm đúng ngưỡng 1.000.000 đồng vẫn không bị phát hiện.

Unit test hoặc component test với phân vùng tương đương và giá trị biên có thể phát hiện.

### 6.2. Nhánh lỗi không được đi qua

E2E chỉ kiểm tra thanh toán thành công. Nó không kiểm tra provider từ chối, timeout sau khi provider đã thu tiền, webhook sai chữ ký hoặc retry.

Các test nhỏ và contract/integration test có thể kiểm tra từng nhánh với dữ liệu xác định.

### 6.3. Tổ hợp dữ liệu quá rộng

Một luồng E2E không thể chạy mọi loại sản phẩm, currency, locale, coupon và quyền. Nếu logic có nhiều tổ hợp, test nhỏ có thể tạo ma trận dữ liệu rộng với chi phí thấp hơn.

### 6.4. Khó xác định nguyên nhân

E2E fail ở bước xác nhận có thể do:

- API trả sai.
- Database không commit.
- Event chưa tới consumer.
- UI selector sai.
- Browser chưa cập nhật.
- Sandbox provider timeout.

Nếu không có trace và assertion tại boundary, test chỉ cho biết hành trình thất bại, chưa cho biết nguyên nhân.

### 6.5. Một E2E Pass không chứng minh mọi đường đi

Một happy path Pass chỉ hỗ trợ claim về hành trình cụ thể với dữ liệu và môi trường đã chạy. Nó không chứng minh mọi người dùng, quyền, browser, cấu hình, tải và failure mode đều đúng.

## 7. Vai trò của các lớp ở giữa

Giữa test rất nhỏ và E2E có các lớp giúp cân bằng phạm vi, độ tin cậy và khả năng chẩn đoán.

### 7.1. Component test

Kiểm tra một thành phần qua interface của nó, có thể bao gồm nhiều class và dependency được chọn lọc.

Ví dụ: Order Component nhận request, gọi repository và trả kết quả; database có thể là test container thật hoặc fake tùy claim.

Component test giúp xác minh phối hợp nội bộ của một phần hệ thống mà không cần chạy toàn bộ ứng dụng.

### 7.2. Contract test

Kiểm tra provider và consumer cùng tuân thủ schema và semantics đã thống nhất.

Ví dụ:

- Consumer gửi amount và currency theo schema.
- Provider trả response với status và field bắt buộc.
- Event có version, key và payload tương thích.

Contract test phát hiện lệch hợp đồng sớm mà không cần dựng toàn bộ E2E.

### 7.3. Integration test

Kiểm tra các thành phần thật giao tiếp qua boundary cụ thể:

- Repository với database.
- Service với message broker.
- Adapter với provider sandbox.
- Middleware với token và identity provider.

Integration test giúp phát hiện lỗi serialization, transaction, configuration và giao tiếp thật.

### 7.4. API test

API test kiểm tra endpoint qua HTTP hoặc giao thức thực tế:

- Status và response schema.
- Validation và error contract.
- Authentication và authorization.
- Idempotency.
- Persistence hoặc side effect khi cần.

API test thường có phạm vi rộng hơn unit test nhưng nhỏ và dễ chẩn đoán hơn một hành trình UI E2E.

### 7.5. Không phải test level nào cũng cần dependency thật

Test double phù hợp khi cần cô lập logic hoặc tạo tình huống khó. Nhưng cần có test khác ở boundary để xác minh integration thật. Mỗi test phải ghi rõ dependency nào là mock, fake, sandbox hay thật.

## 8. Ví dụ xuyên suốt: checkout và thanh toán

Giả sử yêu cầu:

1. Tổng tiền phải đúng theo giá, thuế, phí và giảm giá.
2. Chỉ khách đã xác thực mới tạo đơn.
3. Cùng idempotency key không tạo hai giao dịch.
4. Đơn chỉ chuyển PAID khi thanh toán được xác nhận.
5. Người dùng nhìn thấy xác nhận sau khi giao dịch hoàn tất.

### 8.1. Nếu chỉ có test nhỏ

Suite hiện tại có:

- Unit test tính tổng.
- Unit test kiểm tra eligibility.
- Unit test xử lý trạng thái thanh toán.
- Unit test kiểm tra idempotency với fake repository.

Tất cả Pass. Nhưng vẫn có thể xảy ra:

- Gateway bỏ qua middleware authentication.
- Adapter gửi sai currency tới provider.
- Database migration thiếu unique constraint.
- Webhook route không được đăng ký.
- Consumer không subscribe đúng topic.
- UI không cập nhật khi event tới.

Test nhỏ chứng minh logic đã kiểm tra trong môi trường cô lập, không chứng minh toàn bộ wiring.

### 8.2. Nếu chỉ có một E2E happy path

Suite chỉ đăng nhập, checkout một sản phẩm, thanh toán sandbox và thấy trang xác nhận.

Test có thể Pass nhưng vẫn bỏ sót:

- Tổng tiền sai tại ngưỡng thuế.
- Retry cùng key tạo giao dịch trùng.
- Người dùng khác truy cập được đơn.
- Webhook sai chữ ký vẫn cập nhật trạng thái.
- Timeout sau khi provider xử lý tạo trạng thái không nhất quán.
- Hai người tranh chỗ cuối cùng cùng được xác nhận.

E2E chứng minh một hành trình với một dữ liệu cụ thể, không bao phủ mọi điều kiện.

### 8.3. Suite nhiều lớp

| Requirement/risk | Test phù hợp | Bằng chứng chính |
| --- | --- | --- |
| Công thức tổng tiền | Unit/property tests | Expected độc lập cho nhiều input và giá trị biên |
| Eligibility và quyền domain | Unit tests | Policy result và các nhánh |
| API auth và error contract | API/component tests | HTTP status, response và dữ liệu không bị lộ |
| Adapter payment schema | Contract tests | Request/response schema và semantics |
| Database constraint, transaction | Integration tests | Record, constraint, commit/rollback |
| Webhook verification | Component + API integration | Chữ ký hợp lệ/không hợp lệ và trạng thái |
| Broker và consumer | Messaging integration | Event, correlation ID và side effect |
| Checkout thành công | E2E | Hành trình từ UI tới xác nhận |
| Thanh toán từ chối | API/integration + một E2E chọn lọc | Không thu tiền, đơn không PAID, thông báo đúng |
| Hai request cạnh tranh | Concurrency integration test | Chỉ một giao dịch logic và trạng thái cuối đúng |

Mỗi requirement được kiểm tra ở lớp có thể cung cấp bằng chứng rõ nhất. Một số rủi ro cần nhiều lớp bổ sung nhau.

## 9. Chi phí và trade-off của từng lớp

Không chỉ thời gian chạy quyết định chi phí. Cần tính chi phí viết, setup, debug, bảo trì và vận hành.

| Chi phí | Test nhỏ | Contract/integration | E2E |
| --- | --- | --- | --- |
| Xây dựng ban đầu | Thường thấp | Trung bình | Thường cao |
| Setup môi trường | Thấp nếu cô lập | Cần service hoặc container | Cần nhiều thành phần |
| Thời gian chạy | Thấp | Trung bình | Cao hơn |
| Chẩn đoán failure | Thường dễ | Trung bình, tùy số boundary | Thường khó hơn |
| Flakiness | Thường thấp nếu deterministic | Phụ thuộc dependency | Có thể cao hơn |
| Bảo trì | Logic và fixture | Contract, schema, service setup | UI, workflow, browser và môi trường |
| Phạm vi bằng chứng | Cục bộ | Ranh giới cụ thể | Hành trình xuyên hệ thống |

### 9.1. Chi phí cơ hội của test quá nhỏ

Nếu chỉ viết unit test:

- Nhóm có thể mất thời gian kiểm tra nhiều chi tiết nội bộ.
- Integration bug chỉ xuất hiện ở môi trường thật được phát hiện muộn.
- Test double có thể không còn khớp contract.
- Một suite xanh có thể tạo niềm tin quá mức.

### 9.2. Chi phí cơ hội của E2E quá nhiều

Nếu mọi quy tắc đều được kiểm tra qua E2E:

- Pipeline kéo dài.
- Failure khó khoanh vùng.
- Test dễ flaky do network, timing và dữ liệu.
- Một thay đổi UI nhỏ có thể làm nhiều test fail.
- Tổ hợp dữ liệu lớn khó mở rộng.
- Developer chờ lâu để nhận phản hồi.

### 9.3. Tính tổng chi phí vòng đời

Một mô hình tư duy:

\[
Lifecycle\ Cost = Build + Run + Diagnose + Maintain + Environment
\]

Chi phí cần được so sánh với giá trị giảm rủi ro và thời gian phản hồi. Không nên chọn test level chỉ vì công cụ đã có sẵn hoặc vì nhóm quen dùng.

## 10. Thiết kế suite cân bằng theo rủi ro

Một chiến lược thực tế thường có nhiều test nhỏ, một số test ở boundary và số E2E được chọn lọc. Nhưng tỷ lệ chính xác phụ thuộc kiến trúc và rủi ro.

### 10.1. Nguyên tắc phân bổ

- Kiểm tra logic chi tiết ở lớp nhanh nhất có thể quan sát đúng claim.
- Kiểm tra mỗi boundary quan trọng bằng contract hoặc integration test phù hợp.
- Dùng E2E cho các hành trình nghiệp vụ có giá trị cao.
- Tránh lặp lại cùng một assertion ở nhiều lớp nếu không tạo thêm bằng chứng.
- Dành test chuyên biệt cho concurrency, security, performance và resilience.
- Giữ manual exploratory testing cho những hành vi chưa mô tả đủ.

### 10.2. Test pyramid như một gợi ý

Test pyramid thường minh họa nhiều unit test ở đáy, ít integration/component test ở giữa và ít E2E ở đỉnh.

~~~text
              / E2E \
             /-------\
            / Contract \
           / Integration\
          /--------------\
         / Unit / Component\
        /------------------\
~~~

Hình dạng này là gợi ý về tốc độ và chi phí, không phải quy định cứng. Một hệ thống event-driven có thể cần nhiều contract và messaging integration test. Một ứng dụng desktop có thể cần nhiều UI component test. Cần phân bổ theo kiến trúc và failure mode.

### 10.3. Mỗi lớp phải có mục tiêu riêng

Tránh viết ba test giống nhau ở unit, API và E2E mà không có khác biệt về claim.

Ví dụ:

- Unit test xác minh công thức tính tiền.
- API test xác minh request/response và quyền.
- Integration test xác minh transaction và persistence.
- E2E xác minh người dùng hoàn tất hành trình.

Các test bổ sung nhau thay vì lặp lại cùng một điều kiện.

### 10.4. Phân bổ theo mức rủi ro

Với rủi ro cao:

- Có thể cần test nhỏ cho nhiều nhánh.
- Có contract/integration test cho boundary.
- Có E2E hoặc operational test cho hành trình hoặc failure mode trọng yếu.
- Có evidence và monitoring phù hợp.

Với rủi ro thấp, một test nhỏ hoặc review có thể đủ. Quyết định phải có lý do.

## 11. Chọn nơi kiểm tra lỗi theo loại failure

| Failure cần phát hiện | Lớp thường phù hợp | Vì sao |
| --- | --- | --- |
| Toán tử biên sai trong công thức | Unit | Input nhỏ, oracle rõ, chẩn đoán chính xác |
| Field JSON đổi tên | Contract/API | Kiểm tra schema tại boundary |
| Migration thiếu constraint | Database integration | Cần database thật hoặc tương đương |
| Middleware không áp dụng | API integration/E2E theo role | Cần đi qua routing và middleware |
| Event không tới consumer | Messaging integration | Cần broker/consumer thực hoặc môi trường tương đương |
| UI không hiển thị xác nhận | UI/E2E | Cần quan sát hành vi người dùng |
| Hai request giữ chỗ vượt giới hạn | Concurrency integration | Cần cạnh tranh tài nguyên thật có kiểm soát |
| Retry tạo thanh toán trùng | Unit + integration + E2E chọn lọc | Logic idempotency, provider boundary và hành trình |
| Latency vượt ngưỡng | Performance/load test | Cần workload và phép đo được kiểm soát |

Một failure có thể cần nhiều test level để xác minh nguyên nhân và bảo vệ regression sau sửa.

## 12. Tránh hai thái cực khi chọn test level

### 12.1. Không kiểm tra mọi thứ qua mock

Mock giúp cô lập logic nhưng có thể che:

- Contract đã đổi.
- Field bị serialize sai.
- Cấu hình endpoint sai.
- Database constraint thiếu.
- Event broker không nhận.

Hãy chọn boundary cần integration thật và duy trì contract test cho giao tiếp.

### 12.2. Không kiểm tra mọi thứ qua hệ thống thật

Chạy toàn bộ test qua môi trường đầy đủ có thể:

- Chậm và tốn tài nguyên.
- Khó tạo trạng thái hiếm.
- Phụ thuộc provider và network.
- Khó tái lập failure.
- Tăng nguy cơ side effect thật.

Dùng fake hoặc stub cho logic không cần integration, nhưng bổ sung test thật ở boundary quan trọng.

### 12.3. Không coi test pyramid là mục tiêu số học

Tỷ lệ 70/20/10 hoặc bất kỳ tỷ lệ nào chỉ có thể là điểm bắt đầu tham khảo. Nếu dùng làm KPI cứng, nhóm có thể tăng số unit test ít giá trị hoặc giảm E2E cần thiết chỉ để đạt biểu đồ.

Đánh giá suite theo rủi ro được bảo vệ, độ ổn định, khả năng chẩn đoán và thời gian phản hồi.

## 13. Đọc kết quả suite theo lớp

Một dashboard tốt cần cho biết test level, claim và trạng thái, thay vì chỉ có một màu xanh tổng thể.

### 13.1. Phân biệt kết quả

- **Pass:** assertion đã chạy và đạt.
- **Fail:** assertion phát hiện hành vi sai.
- **Error:** harness hoặc môi trường khiến test không hoàn tất đúng.
- **Blocked:** không thể thực hiện do dependency hoặc điều kiện chưa sẵn sàng.
- **Skipped:** test được bỏ qua theo cấu hình hoặc chính sách.
- **Inconclusive:** không đủ bằng chứng để kết luận.

Không gộp Blocked, Error, Skipped hoặc Inconclusive thành Pass.

### 13.2. Failure ở E2E cần được khoanh vùng

Khi E2E fail:

1. Xác định bước đầu tiên có actual khác expected.
2. Thu request ID, correlation ID, screenshot và trace.
3. Kiểm tra API response.
4. Kiểm tra trạng thái persistence hoặc event nếu liên quan.
5. Xác định test harness, môi trường hay sản phẩm tạo failure.
6. Tạo test nhỏ hoặc integration test tái hiện nguyên nhân nếu phù hợp.

Khi defect được tìm thấy qua E2E, một regression test nhỏ hơn thường giúp ngăn lỗi tái diễn nhanh hơn. Giữ E2E nếu nó vẫn có giá trị xác minh hành trình xuyên hệ thống.

### 13.3. Failure ở test nhỏ cần kiểm tra boundary khi cần

Nếu unit test fail, trước hết xác minh logic và oracle. Nếu lỗi có thể liên quan integration, bổ sung test ở boundary thay vì giả định unit test đã chứng minh toàn bộ luồng.

## 14. Ví dụ: lỗi chỉ xuất hiện khi hai dịch vụ phối hợp

Giả sử Order Service phát event OrderCreated và Inventory Service giữ hàng.

### 14.1. Unit test hiện có

- Order Service tạo event đúng object.
- Inventory handler xử lý payload mẫu.
- Mọi test đều Pass.

### 14.2. Failure thực tế

Trong môi trường tích hợp, Order Service publish lên topic orders.v2 nhưng Inventory Service vẫn subscribe orders.v1. Đơn được tạo nhưng tồn kho không được giữ.

Unit test không phát hiện vì publisher và handler được kiểm tra riêng với object nội bộ.

### 14.3. Test bổ sung

- Contract test xác minh topic/schema/version giữa publisher và consumer.
- Messaging integration test publish event qua broker test và xác minh consumer nhận.
- E2E chọn lọc tạo đơn và kiểm tra trạng thái reservation cuối.

### 14.4. Giá trị của từng lớp

Contract test phát hiện lệch giao thức nhanh. Integration test xác minh broker và consumer được nối đúng. E2E xác minh hành trình nghiệp vụ. Nếu chỉ thêm một E2E, lỗi có thể được phát hiện nhưng khó khoanh vùng và có thể tốn nhiều thời gian mỗi lần regression.

## 15. Bài tập áp dụng: thiết kế suite cân bằng cho checkout

Một ứng dụng thương mại điện tử có các yêu cầu:

| ID | Yêu cầu/rủi ro | Mức rủi ro |
| --- | --- | --- |
| REQ-01 | Tính tổng đúng với thuế và giảm giá | Cao |
| REQ-02 | Người chưa đăng nhập không tạo được đơn | Cao |
| REQ-03 | Cùng idempotency key không tạo thanh toán trùng | Rất cao |
| REQ-04 | Đơn chỉ PAID khi webhook hợp lệ | Rất cao |
| REQ-05 | Inventory giữ hàng khi đơn được xác nhận | Cao |
| REQ-06 | Trang xác nhận hiển thị mã đơn | Trung bình |

Hiện trạng:

- Có 80 unit test cho pricing và domain rule.
- Có một E2E happy path chạy trên browser và sandbox payment.
- Chưa có contract test giữa payment provider adapter và consumer.
- Database integration test chỉ kiểm tra đọc/ghi cơ bản.
- Chưa kiểm tra webhook sai chữ ký.
- Chưa kiểm tra hai request đồng thời giữ chỗ cuối.

### 15.1. Yêu cầu thực hiện

1. Chỉ ra những rủi ro mà 80 unit test không thể tự chứng minh.
2. Chỉ ra những failure mà E2E happy path có thể bỏ sót.
3. Đề xuất test level cho từng REQ-01 đến REQ-06.
4. Chọn một số E2E cần giữ và giải thích lý do.
5. Xác định evidence cần thu cho webhook và inventory event.
6. Đề xuất thứ tự chạy trong CI/CD.
7. Nêu trade-off về tốc độ, độ ổn định và chi phí bảo trì.

### 15.2. Gợi ý lời giải

| Requirement | Test bổ sung | Evidence cần có |
| --- | --- | --- |
| REQ-01 | Mở rộng unit/property test cho ngưỡng, làm tròn và tổ hợp giảm giá; API test cho response tổng tiền | Expected độc lập, response và dữ liệu tính |
| REQ-02 | API integration test qua gateway và middleware với role hợp lệ/không hợp lệ | Status, error contract, không có đơn được tạo |
| REQ-03 | Unit test idempotency logic; integration test với database constraint và retry đồng thời; contract test với provider nếu semantics liên quan | Payment record, idempotency key, trace và trạng thái cuối |
| REQ-04 | Contract test webhook schema; API integration test chữ ký hợp lệ/sai; E2E chọn lọc cho thanh toán thành công | Signature validation, event, order state và audit |
| REQ-05 | Messaging integration test publisher/broker/consumer; E2E kiểm tra một hành trình đặt hàng | Event ID, reservation record và số lượng tồn kho |
| REQ-06 | UI component test cho trạng thái hiển thị; E2E happy path giữ lại để kiểm tra hành trình | Mã đơn trên UI và order record liên kết |

### 15.3. Suite đề xuất

- Giữ và mở rộng unit test pricing/domain vì nhanh và chẩn đoán tốt.
- Chạy API/component test cho auth, validation và response trong pull request.
- Thêm contract test cho payment adapter và webhook schema.
- Thêm database integration test cho idempotency, transaction và constraint.
- Thêm messaging integration test cho inventory event.
- Giữ một E2E happy path và một E2E failure path quan trọng; không nhân bản mọi biến thể dữ liệu qua browser.
- Chạy concurrency và performance test ở pipeline phù hợp, có môi trường và dữ liệu kiểm soát.
- Bổ sung manual exploratory testing cho trải nghiệm checkout và xử lý lỗi chưa được mô tả đầy đủ.

### 15.4. Thứ tự chạy tham khảo

1. Unit và static checks: phản hồi nhanh sau thay đổi.
2. Component/API/contract: kiểm tra logic qua boundary.
3. Integration database/broker: kiểm tra các kết nối quan trọng.
4. E2E smoke: xác minh hành trình thiết yếu.
5. Concurrency, performance và resilience: chạy theo lịch hoặc trước release tùy rủi ro.
6. Manual exploratory/review: tập trung vào vùng thay đổi và khoảng trống chưa tự động hóa.

Đây là cách phân tầng tham khảo. Pipeline thực tế cần tối ưu theo thời gian phản hồi, hạ tầng và chính sách release.

## 16. Những sai lầm thường gặp

- **Chỉ có unit test:** nhầm logic cục bộ đúng với toàn hệ thống đã tích hợp đúng.
- **Chỉ có E2E:** dùng một vài hành trình để đại diện cho mọi nhánh và tổ hợp dữ liệu.
- **Mock mọi dependency:** không có bằng chứng về contract, serialization hoặc wiring thật.
- **Dùng E2E để kiểm tra mọi giá trị biên:** suite chậm và khó chẩn đoán.
- **Dùng coverage code thay cho coverage requirement:** dòng code được chạy không chứng minh hành vi đúng.
- **Tăng số E2E để tăng độ tin cậy:** số lượng lớn có thể tăng flakiness mà không tăng claim được bảo vệ.
- **Không ghi rõ dependency thật hay giả:** kết luận vượt quá phạm vi test.
- **Không kiểm tra side effect:** response Pass nhưng database, event hoặc reservation sai.
- **Không dùng test nhỏ để tái hiện defect E2E:** lỗi đã tìm được nhưng regression vẫn chậm và khó chẩn đoán.
- **Áp dụng tỷ lệ pyramid như KPI cứng:** suite được tối ưu cho con số thay vì rủi ro.
- **Bỏ qua manual exploration:** không phát hiện vấn đề mới hoặc trải nghiệm khó hiểu.
- **Gộp mọi trạng thái vào Pass/Fail:** mất thông tin về test bị chặn hoặc chưa có kết luận.

## 17. Checklist đánh giá sự cân bằng của test suite

### Logic cục bộ

- [ ] Quy tắc nghiệp vụ quan trọng có test nhỏ với oracle rõ.
- [ ] Có dữ liệu biên, nhánh lỗi và tổ hợp cần thiết.
- [ ] Failure có thể chẩn đoán nhanh.
- [ ] Test không phụ thuộc implementation detail không cần thiết.

### Ranh giới và tích hợp

- [ ] API, schema và contract quan trọng được kiểm tra.
- [ ] Database migration, transaction và constraint được kiểm tra.
- [ ] Broker, event và consumer có integration evidence phù hợp.
- [ ] Authentication, authorization và cấu hình được kiểm tra qua boundary.
- [ ] Dependency thật, sandbox và test double được phân biệt.

### Hành trình xuyên hệ thống

- [ ] E2E bao phủ các hành trình nghiệp vụ quan trọng.
- [ ] Có ít nhất các nhánh lỗi trọng yếu theo rủi ro.
- [ ] E2E có assertion về trạng thái và side effect cần thiết.
- [ ] Có trace, log và artifact để điều tra failure.
- [ ] Số lượng E2E phù hợp thời gian chạy và chi phí bảo trì.

### Cân bằng và quản trị

- [ ] Mỗi test level có mục tiêu bằng chứng riêng.
- [ ] Khoảng trống được đánh giá theo rủi ro.
- [ ] Test nhỏ, integration và E2E bổ sung nhau thay vì lặp lại vô ích.
- [ ] Flaky test, blocked và inconclusive được hiển thị rõ.
- [ ] Có quy trình chuyển defect E2E thành regression test phù hợp ở lớp thấp hơn.
- [ ] Manual exploratory testing được dùng cho phần chưa thể mô tả đầy đủ.

## Kết luận

Chỉ dùng test rất nhỏ tạo ra điểm mù ở wiring, cấu hình, contract, persistence và tích hợp thật; chỉ dùng E2E tạo ra điểm mù ở nhánh logic hiếm, giá trị biên, tổ hợp dữ liệu và chẩn đoán nguyên nhân. Test nhỏ mạnh về local correctness, tốc độ và diagnostic precision. E2E mạnh về xác minh hành trình, end-to-end wiring và mức tin cậy trong môi trường gần production. Component, contract, API và integration test nối hai đầu bằng những phép kiểm tra tập trung tại boundary. Một suite cân bằng phân bổ test theo claim và rủi ro, dùng lớp nhanh nhất có thể tạo bằng chứng phù hợp, đồng thời giữ E2E chọn lọc cho hành trình quan trọng. Mục tiêu là tạo bằng chứng bổ sung nhau với chi phí có thể duy trì, để test Pass có ý nghĩa và failure có thể được tìm ra, hiểu và sửa nhanh.
