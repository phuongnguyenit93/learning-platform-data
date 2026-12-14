# Tài nguyên dùng chung và nguy cơ phụ thuộc thứ tự chạy

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao tài nguyên dùng chung ảnh hưởng đến tính độc lập và độ tin cậy của test; (2) nhận diện shared mutable state trong database, file, cache, queue, tài khoản, cổng mạng, biến môi trường và dịch vụ ngoài; (3) phân biệt phụ thuộc thứ tự chạy với phụ thuộc hợp lệ được khai báo; (4) phát hiện test pollution, race condition, flaky test và lỗi chỉ xuất hiện khi chạy song song; (5) thiết kế test data, namespace và môi trường cô lập; (6) chọn chiến lược reset, cleanup, transaction, fixture, mock hoặc container phù hợp; (7) kiểm tra khả năng chạy độc lập, chạy lặp và chạy song song; và (8) điều tra, báo cáo rủi ro khi không thể cô lập hoàn toàn một tài nguyên.

Bài thuộc chương **Môi trường và cô lập** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một nguồn gây sai lệch phổ biến: **nhiều test cùng truy cập một tài nguyên có trạng thái thay đổi, khiến kết quả của test này phụ thuộc vào test khác hoặc vào thời điểm thực thi**.

## 1. Vì sao tài nguyên dùng chung làm test thiếu tin cậy?

Một test case nên có thể chạy trong điều kiện đã mô tả và cho kết quả nhất quán. Nếu test dùng dữ liệu hoặc tài nguyên do test khác tạo ra, kết quả có thể thay đổi theo thứ tự chạy, mức độ song song hoặc trạng thái còn sót từ lần chạy trước.

Ví dụ:
- Test A tạo tài khoản với email demo@example.test.
- Test B cũng tạo tài khoản bằng email đó và mong đợi tài khoản chưa tồn tại.
- Khi A chạy trước, B thất bại vì email đã được sử dụng.
- Khi B chạy trước, cả hai có thể pass hoặc A thất bại tùy cách cleanup.

Test B không còn tự kiểm tra một điều kiện độc lập. Nó đang dựa vào trạng thái do test A để lại.

Một ví dụ khác: Test A thay đổi cấu hình timezone mặc định của tiến trình; Test B tạo ngày hẹn mà không chỉ rõ timezone. Nếu B chạy sau A, expected có thể lệch. Khi chạy riêng, B lại pass. Đây là dấu hiệu test bị ảnh hưởng bởi shared mutable state.

**Tài nguyên dùng chung** là tài nguyên được nhiều test, tiến trình hoặc người dùng cùng truy cập. Tài nguyên chỉ trở thành vấn đề khi việc chia sẻ có thể làm thay đổi trạng thái, tiêu thụ giới hạn hữu hạn, tạo tranh chấp hoặc khiến một test ảnh hưởng đến test khác.

### 1.1. Các biểu hiện thường gặp

- Test pass khi chạy riêng nhưng fail khi chạy cả suite.
- Test fail ngẫu nhiên giữa các lần chạy cùng build.
- Đổi thứ tự test làm kết quả đổi.
- Chạy song song tạo lỗi, chạy tuần tự lại pass.
- Test để lại bản ghi, file, message hoặc cấu hình khiến lần sau thất bại.
- Test cleanup xóa nhầm dữ liệu của test khác.
- Một test chậm hoặc timeout khi test khác giữ lock hay chiếm connection.
- Kết quả phụ thuộc vào tài khoản, queue, cache hoặc dữ liệu môi trường có sẵn.

### 1.2. Tác động đến chất lượng kiểm thử

Tài nguyên dùng chung thiếu kiểm soát có thể gây:
- **False failure:** test báo fail do trạng thái ngoài phạm vi đang kiểm.
- **False pass:** test vô tình nhận được dữ liệu hoặc trạng thái do test khác chuẩn bị, che thiếu sót setup.
- **Flaky test:** cùng đầu vào nhưng kết quả thay đổi giữa các lần chạy.
- **Nhiễu chẩn đoán:** khó biết lỗi nằm ở sản phẩm, test, môi trường hay thứ tự.
- **Không tái hiện được:** failure biến mất khi chạy lại riêng lẻ.
- **Giảm khả năng song song hóa:** nhóm buộc chạy tuần tự, pipeline kéo dài.
- **Rủi ro dữ liệu:** test xóa, ghi đè hoặc gửi side effect sang tài nguyên dùng chung.

## 2. Nhận diện các loại tài nguyên dùng chung

Tài nguyên không chỉ là database. Bất cứ trạng thái hoặc giới hạn nào được nhiều test cùng sử dụng đều có thể tạo tương tác.

| Tài nguyên | Ví dụ dùng chung | Rủi ro |
|---|---|---|
| Database | Cùng schema, bảng, record hoặc sequence | Trùng khóa, dữ liệu bẩn, lock, cleanup nhầm |
| File system | Cùng tên file, thư mục tạm hoặc đường dẫn upload | Ghi đè, đọc file của test khác, xóa nhầm |
| Cache | Cùng key, namespace hoặc cache instance | Dữ liệu cũ, cache miss/hit ngoài dự kiến |
| Message queue | Cùng topic, queue, consumer group | Nhận nhầm message, xử lý trùng, thứ tự không ổn định |
| Tài khoản | Cùng user, role, tenant hoặc token | Thay đổi profile, khóa tài khoản, session xung đột |
| Cổng mạng | Cùng port, callback endpoint hoặc socket | Port already in use, request đi nhầm server |
| Biến môi trường | Cùng process environment hoặc global setting | Test khác đọc cấu hình đã bị thay đổi |
| Clock/timezone | Đồng hồ hệ thống, timezone mặc định | Test ngày giờ lệch theo thời điểm hoặc locale |
| Dịch vụ ngoài | Sandbox thanh toán, email, SMS, storage | Rate limit, dữ liệu tồn tại, chi phí hoặc side effect thật |
| Hạ tầng | CPU, memory, disk, connection pool | Contention, timeout, latency tăng |
| Secret/certificate | Cùng credential hoặc key dùng thử | Rotation, revoke hoặc cập nhật ảnh hưởng test khác |
| Singleton/static state | Cache trong tiến trình, registry, global variable | Trạng thái còn sót giữa test trong cùng process |

### 2.1. Shared immutable và shared mutable

Không phải mọi chia sẻ đều nguy hiểm.

- **Shared immutable resource:** dữ liệu hoặc cấu hình chỉ đọc, không thay đổi trong thời gian test. Ví dụ bộ dữ liệu tham chiếu được version hóa và chỉ đọc.
- **Shared mutable resource:** trạng thái có thể bị nhiều test cập nhật. Ví dụ một record account, cache key hoặc queue.
- **Shared resource có giới hạn:** tài nguyên có quota hoặc capacity. Ví dụ connection pool, rate limit, số worker hoặc dung lượng disk.

Shared immutable thường an toàn hơn nếu được bảo vệ khỏi thay đổi ngoài ý muốn. Shared mutable cần cô lập hoặc đồng bộ. Shared resource có giới hạn cần phân bổ và theo dõi tải.

### 2.2. Tài nguyên dùng chung có thể nằm trong chính test runner

Ngay cả khi mỗi test dùng database riêng, test vẫn có thể chia sẻ:
- static variable;
- singleton service;
- module cache;
- mock registry;
- random seed toàn cục;
- fake clock;
- cấu hình process;
- working directory;
- file log;
- browser profile.

Do đó, cô lập database không đủ nếu trạng thái trong tiến trình vẫn dùng chung.

## 3. Phụ thuộc thứ tự chạy là gì?

**Order dependency** xảy ra khi kết quả của một test bị ảnh hưởng bởi test đã chạy trước đó hoặc bởi thứ tự thực thi, dù thứ tự đó không được mô tả như một phần của scenario.

Ví dụ:
- Test A tạo coupon và không xóa.
- Test B giả định coupon chưa tồn tại.
- A chạy trước B thì B fail.
- B chạy trước A thì B pass.

Hoặc:
- Test A đăng nhập với user có quyền admin và lưu session vào browser profile dùng chung.
- Test B mong đợi user thường không có quyền admin.
- Nếu B tái sử dụng session của A, test có thể pass sai hoặc truy cập được chức năng ngoài dự kiến.

### 3.1. Phụ thuộc hợp lệ và phụ thuộc ngầm

Một số workflow có thứ tự là mục tiêu cần kiểm tra. Ví dụ:
1. tạo đơn;
2. thanh toán;
3. xác nhận đơn;
4. hoàn tiền.

Đây là phụ thuộc hợp lệ nếu test được thiết kế thành một scenario end-to-end và ghi rõ state chuyển tiếp.

Phụ thuộc ngầm là khi một test độc lập cần dữ liệu hoặc trạng thái do test khác tình cờ tạo ra, nhưng không khai báo setup/dependency. Điều này làm test khó chạy riêng, khó phân phối và dễ fail khi runner thay đổi thứ tự.

| Đặc điểm | Phụ thuộc hợp lệ | Phụ thuộc ngầm |
|---|---|---|
| Mục tiêu | Kiểm tra chuỗi hành vi | Không phải mục tiêu nhưng phát sinh do dùng chung state |
| Khai báo | Có thứ tự, tiền điều kiện và expected rõ | Không có dependency rõ |
| Khả năng chạy riêng | Có thể cần chạy như một scenario hoàn chỉnh | Thường fail hoặc cho kết quả khác |
| Xử lý | Giữ chuỗi trong một test/workflow có kiểm soát | Cô lập dữ liệu hoặc tự chuẩn bị tiền điều kiện |
| Ví dụ | Tạo đơn rồi hoàn tiền trong cùng kịch bản | Test hoàn tiền dựa vào đơn do test khác tạo |

### 3.2. Test pollution

**Test pollution** là trạng thái do một test để lại và làm thay đổi điều kiện của test khác hoặc lần chạy tiếp theo.

Nguồn pollution:
- record chưa cleanup;
- feature flag chưa khôi phục;
- biến môi trường bị thay đổi;
- fake clock không reset;
- mock không được clear;
- queue còn message;
- file tạm còn tồn tại;
- browser storage/cookie còn dữ liệu;
- tài khoản bị khóa hoặc thay đổi quyền;
- cache key tồn tại từ lần chạy trước.

Pollution có thể xảy ra giữa hai test trong cùng process, giữa hai job CI, giữa hai người dùng cùng staging hoặc giữa hai lần chạy cách nhau nhiều ngày.

## 4. Race condition và lỗi chỉ xuất hiện khi chạy song song

**Race condition** xảy ra khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác đồng thời truy cập trạng thái chung. Nó có thể tồn tại trong sản phẩm hoặc trong chính test setup/cleanup.

Ví dụ hai test cùng kiểm tra một coupon chỉ được sử dụng một lần:
1. Cả hai đọc trạng thái coupon là chưa dùng.
2. Cả hai cùng thực hiện thao tác áp dụng.
3. Nếu sản phẩm không khóa hoặc cập nhật nguyên tử, cả hai có thể thành công.

Nếu đây là hành vi đang kiểm, việc chạy song song là cần thiết. Nhưng nếu hai test chỉ tình cờ dùng cùng một coupon mà không có mục tiêu concurrency, kết quả xung đột là test pollution.

### 4.1. Phân biệt race trong sản phẩm và race trong test

Dấu hiệu race trong test:
- các test dùng cùng record, account hoặc file;
- mỗi test chạy riêng đều pass;
- log cho thấy setup/cleanup chồng lấn;
- cấp namespace riêng làm lỗi biến mất.

Dấu hiệu race trong sản phẩm:
- test dùng dữ liệu riêng nhưng hai request đồng thời vẫn tạo state sai;
- failure tái hiện khi cùng một resource được truy cập đồng thời theo scenario;
- trace cho thấy lost update, duplicate, stale read hoặc vi phạm invariant;
- khóa hoặc transaction không bảo vệ đúng vùng trạng thái.

Không nên kết luận race là lỗi test chỉ vì nó xuất hiện khi chạy song song. Nếu sản phẩm được thiết kế để phục vụ nhiều request đồng thời, concurrency behavior chính là một phần cần kiểm.

### 4.2. Thứ tự không xác định trong hệ thống bất đồng bộ

Queue, event bus và worker có thể không bảo đảm thứ tự toàn cục. Test không nên giả định:
- message đến đúng thứ tự gửi;
- consumer xử lý xong ngay;
- event chỉ được giao một lần;
- callback luôn đến trước timeout;
- job hoàn tất theo thứ tự tạo.

Hãy dựa vào contract thực tế: ordering theo key/partition, at-least-once delivery, idempotency, retry và eventual consistency. Expected phải kiểm invariant phù hợp, ví dụ mỗi order chỉ được ghi nhận một lần dù event có thể được giao lặp.

## 5. Nguyên tắc thiết kế test có tính cô lập

Một test cô lập tốt tự chuẩn bị trạng thái cần thiết, chỉ tác động vào vùng dữ liệu thuộc quyền của nó và có thể chạy lại mà không dựa vào dấu vết của lần trước.

### 5.1. Tự chuẩn bị tiền điều kiện

Mỗi test nên:
- tạo hoặc nạp dữ liệu cần thiết;
- xác định user, role, tenant và trạng thái;
- xác minh môi trường sẵn sàng;
- thiết lập clock/config/mock nếu cần;
- không phụ thuộc thứ tự của test khác.

Ví dụ test xem chi tiết lịch nên tự tạo lịch của account thử, thay vì giả định một lịch có sẵn từ test tạo lịch trước đó.

### 5.2. Sử dụng dữ liệu duy nhất

Tạo identifier riêng theo test run hoặc test case:
- email thử;
- account ID;
- order ID;
- booking reference;
- cache key;
- queue/topic;
- file name;
- correlation ID.

Identifier có thể kết hợp run ID, worker ID và test ID. Không dùng một giá trị cố định chung nếu nhiều test có thể chạy đồng thời.

Ví dụ:

~~~text
run-20261214-worker03-booking-test07@example.test
booking-run20261214-w03-t07
upload-run20261214-w03-t07.csv
~~~

Các chuỗi chỉ là minh họa. Cần tuân thủ giới hạn định dạng, độ dài và quy tắc dữ liệu của hệ thống.

### 5.3. Namespace theo test hoặc worker

Một namespace giúp các test dùng chung hạ tầng nhưng có vùng dữ liệu riêng:
- schema/database riêng;
- tenant riêng;
- prefix cho record;
- cache namespace;
- queue riêng;
- bucket/path riêng;
- browser context riêng.

Namespace phải được truyền xuyên suốt các thành phần. Nếu API tạo record trong namespace nhưng worker nền đọc namespace mặc định, cô lập không đầy đủ.

### 5.4. Không chia sẻ mutable fixture giữa test

Fixture dùng chung có thể chỉ đọc. Nếu một test sửa fixture, các test khác có thể nhận trạng thái đã biến đổi.

Thay vì:
- một global user được nhiều test cập nhật role;
- một cart được nhiều test thêm/xóa item;
- một object dùng chung bị sửa tại chỗ;

hãy tạo bản sao hoặc fixture riêng cho mỗi test. Nếu fixture bất biến, bảo vệ bằng cách không cho sửa và reset khi cần.

### 5.5. Cleanup có kiểm soát

Cleanup nên:
- xóa đúng tài nguyên do test tạo;
- chạy cả khi assertion fail hoặc test bị exception;
- không xóa dữ liệu của test khác;
- có thể chạy lặp;
- ghi lại lỗi cleanup;
- có cơ chế dọn tài nguyên mồ côi sau timeout hoặc process crash.

Không nên dùng lệnh xóa toàn bộ bảng, queue hoặc bucket chung sau mỗi test nếu môi trường có nhiều worker hoặc người dùng cùng hoạt động.

## 6. Chiến lược cô lập theo loại tài nguyên

Không có một kỹ thuật cleanup hoặc isolation phù hợp cho tất cả. Chọn theo đặc tính tài nguyên, cấp độ test và rủi ro.

### 6.1. Database

Các chiến lược phổ biến:

**Database/schema riêng cho mỗi test run hoặc worker**
- Mức cô lập cao.
- Hữu ích cho integration test và migration test.
- Cần thời gian tạo, seed và xóa.

**Tenant hoặc namespace riêng**
- Có thể dùng chung database engine.
- Mỗi test chỉ truy cập dữ liệu thuộc namespace của nó.
- Cần xác minh filter tenant được áp dụng ở mọi query.

**Transaction rollback**
- Test chạy trong transaction và rollback sau khi hoàn tất.
- Nhanh cho test đồng bộ trong cùng connection.
- Không phù hợp nếu code mở connection khác, commit nội bộ, xử lý bất đồng bộ hoặc side effect ngoài database.

**Seed/reset dataset**
- Nạp trạng thái chuẩn trước test.
- Phù hợp với test cần dữ liệu tham chiếu.
- Cần kiểm soát version dataset và tránh reset trong khi worker khác đang dùng.

**Unique records và cleanup theo owner**
- Mỗi test tạo record có prefix/owner riêng.
- Cleanup xóa theo ID hoặc namespace cụ thể.
- Cần xử lý record mồ côi khi test bị dừng đột ngột.

Không nên giả định transaction rollback sẽ xóa được message đã publish, email đã gửi hoặc dữ liệu ở một database khác.

### 6.2. File system và object storage

- Dùng thư mục tạm riêng theo test/run.
- Tạo tên file duy nhất.
- Không ghi vào thư mục upload chung nếu không có namespace.
- Cleanup chỉ đường dẫn đã tạo.
- Đóng file handle trước khi xóa.
- Kiểm tra upload/download với bucket hoặc prefix riêng.
- Dùng lifecycle policy để dọn dữ liệu mồ côi sau khoảng thời gian được duyệt.

Nếu test kiểm quyền truy cập file, cần giữ nguyên các ranh giới quyền trong môi trường cô lập. Không làm mọi file public chỉ để test thuận tiện.

### 6.3. Cache

- Prefix key theo test/run/tenant.
- Dùng cache instance riêng khi cần test eviction hoặc invalidation.
- Xóa đúng key do test tạo.
- Không flush toàn bộ cache dùng chung.
- Kiểm tra TTL với clock được kiểm soát nếu hệ thống hỗ trợ.
- Phân biệt cold cache và warm cache như điều kiện test rõ ràng.

Nếu cache dùng chung giữa nhiều service, test cần kiểm cả namespace và invalidation propagation. Một cache key cố định có thể làm test đọc dữ liệu cũ và pass sai.

### 6.4. Queue và event broker

- Dùng queue/topic hoặc consumer group riêng theo test run khi phù hợp.
- Gắn correlation ID vào message.
- Kiểm tra đúng message thuộc test.
- Drain hoặc purge có kiểm soát trong namespace riêng.
- Xác minh ack, retry, dead-letter và duplicate behavior.
- Chờ điều kiện hoàn tất thay vì sleep cố định.
- Không xóa queue chung khi worker khác đang xử lý.

Nếu mục tiêu là kiểm ordering hoặc cạnh tranh consumer, phải mô phỏng đúng topology và partition. Cô lập quá mức có thể làm mất hành vi thực cần kiểm.

### 6.5. Tài khoản, session và token

- Tạo user/tenant riêng cho test.
- Không tái sử dụng tài khoản quản trị giữa các test không liên quan.
- Cấp role tối thiểu cần thiết.
- Tạo token/session riêng.
- Xóa hoặc revoke session trong cleanup.
- Không ghi secret/token vào log.
- Reset trạng thái khóa, MFA hoặc password theo quy trình an toàn.

Một test xác minh logout cần có session riêng; không thể dùng chung token với test khác rồi giả định trạng thái chưa bị revoke.

### 6.6. Cổng mạng, server và browser

- Chọn port động hoặc phân bổ port theo worker.
- Mỗi test browser có context/profile riêng.
- Xóa cookie, local storage và session storage đúng phạm vi.
- Dùng server stub riêng hoặc route riêng.
- Đóng socket và process khi test kết thúc.
- Không dựa vào một port cố định nếu nhiều worker có thể khởi động server cùng lúc.

Browser context riêng thường nhẹ hơn tạo browser process mới cho từng ca, nhưng cần bảo đảm cookie, storage và service worker không bị chia sẻ ngoài ý muốn.

### 6.7. Dịch vụ ngoài và sandbox

Dịch vụ sandbox vẫn có thể có state dùng chung:
- account merchant;
- payment intent;
- webhook endpoint;
- rate limit;
- email inbox;
- phone number;
- storage bucket;
- API quota.

Ưu tiên:
- sandbox account hoặc resource riêng;
- test double/mock cho các nhánh không cần kiểm nhà cung cấp thật;
- idempotency key riêng;
- webhook receiver có correlation ID;
- cleanup theo contract sandbox;
- giới hạn tải và theo dõi quota.

Không gửi thanh toán, email hoặc SMS thật chỉ để kiểm test. Nếu cần kiểm tích hợp ngoài, phải dùng môi trường và tài khoản được phê duyệt.

## 7. Setup và teardown: tạo rồi dọn tài nguyên đúng cách

**Setup** chuẩn bị trạng thái trước test. **Teardown** giải phóng tài nguyên sau test. Hai bước này cần được thiết kế như một phần của test, không phải tiện ích phụ.

### 7.1. Setup nên xác định rõ

- tài nguyên nào được tạo;
- ai sở hữu tài nguyên;
- namespace và ID;
- trạng thái ban đầu;
- dependency readiness;
- timeout setup;
- cách xác minh setup thành công.

Nếu setup thất bại, test nên được đánh dấu blocked hoặc failed theo nguyên nhân, không chạy tiếp với trạng thái không rõ.

### 7.2. Teardown phải an toàn và có thể lặp

Một cleanup tốt:
- không phụ thuộc assertion trước đó;
- có thể gọi nhiều lần mà không gây hại;
- chỉ xóa tài nguyên của test;
- xử lý trường hợp tài nguyên chưa từng được tạo;
- ghi log khi không thể cleanup;
- có timeout để không treo toàn pipeline.

Có thể dùng finally/finalizer hoặc lifecycle hook của test framework. Cần hiểu framework có chạy teardown khi process bị kill hay không; thường vẫn cần job dọn tài nguyên mồ côi riêng.

### 7.3. Cleanup thất bại là một kết quả cần theo dõi

Nếu test pass nhưng cleanup fail, trạng thái môi trường có thể gây failure ở lượt sau. Hãy:
- báo cleanup failure riêng;
- ghi resource ID và owner;
- tạo ticket hoặc cleanup job;
- không che lỗi bằng cách bỏ qua exception;
- đánh giá có cần chặn worker khác sử dụng namespace hay không.

### 7.4. Idempotent setup và cleanup

Setup/cleanup idempotent có nghĩa gọi lặp lại không tạo trạng thái sai hoặc side effect không mong muốn.

Ví dụ:
- tạo user nếu chưa có theo test-specific ID;
- nếu đã tồn tại, xác minh owner và trạng thái trước khi tái sử dụng;
- xóa record theo ID của test;
- nếu record không tồn tại, cleanup kết thúc bình thường.

Không nên dùng upsert chung theo email cố định rồi thay đổi dữ liệu của một test khác.

## 8. Transaction rollback, snapshot và reset môi trường

### 8.1. Transaction rollback

Ưu điểm:
- nhanh;
- tự hoàn tác nhiều thay đổi database;
- phù hợp với test có một transaction và một connection.

Giới hạn:
- request đi qua process khác có thể dùng connection khác;
- code có thể commit trước khi test kết thúc;
- message hoặc email đã gửi không bị rollback;
- trigger hoặc external side effect có thể chạy ngoài transaction;
- database engine có semantics transaction khác nhau.

Trước khi chọn rollback, xác minh toàn bộ đường thực thi và side effect.

### 8.2. Snapshot/restore

Snapshot tạo một trạng thái dữ liệu hoặc môi trường chuẩn để test bắt đầu từ cùng điểm.

Phù hợp:
- integration test cần dataset lớn;
- test migration;
- test cần trạng thái phức tạp;
- môi trường ephemeral.

Cần chú ý:
- snapshot có chứa secret hoặc dữ liệu cá nhân không;
- phiên bản schema có khớp build không;
- restore có tạo ID/sequence xung đột không;
- thời gian restore có làm pipeline quá chậm;
- nhiều worker restore cùng snapshot có được hỗ trợ không.

### 8.3. Reset toàn môi trường

Reset toàn bộ database hoặc queue có thể đơn giản nhưng nguy hiểm khi môi trường được chia sẻ. Chỉ thực hiện trong môi trường độc quyền, có kiểm soát và có thể khôi phục. Nếu nhiều test worker hoặc developer cùng dùng staging, reset toàn cục có thể phá công việc của người khác.

### 8.4. Môi trường ephemeral

Môi trường ephemeral được tạo cho một branch, pipeline hoặc test run rồi hủy sau khi hoàn thành.

Lợi ích:
- trạng thái sạch;
- cấu hình có thể tái lập;
- giảm xung đột giữa người dùng;
- hỗ trợ chạy song song;
- dễ liên kết tài nguyên với test run.

Chi phí và giới hạn:
- thời gian khởi tạo;
- tài nguyên hạ tầng;
- dữ liệu seed;
- dependency ngoài không ephemeral;
- việc tái hiện sự cố sau khi môi trường đã bị hủy.

Cần lưu log, trace, cấu hình, artifact và thông tin test run trước khi cleanup.

## 9. Thiết kế test độc lập nhưng vẫn kiểm được tương tác thật

Cô lập không có nghĩa loại bỏ mọi tương tác. Nếu mục tiêu là kiểm integration, concurrency hoặc queue, test phải tạo tương tác có chủ đích.

### 9.1. Cô lập ngoài phạm vi, giữ tương tác trong phạm vi

Ví dụ test thanh toán:
- payment service được kiểm với sandbox provider hoặc contract stub;
- order và payment record có namespace riêng;
- callback được gửi với correlation ID riêng;
- các test khác không dùng cùng payment intent;
- test vẫn xác minh request/response và state transition thật của tích hợp.

Cô lập tài nguyên của test khác nhưng giữ đường tích hợp cần kiểm.

### 9.2. Test double có giới hạn

Mock/stub/fake có thể giảm phụ thuộc vào dịch vụ ngoài:
- stub phản hồi thành công;
- stub timeout;
- fake clock;
- fake queue;
- mock provider.

Nhưng test double không chứng minh tích hợp thật hoạt động. Cần phân biệt:
- unit/component test dùng double để kiểm logic;
- contract test xác minh giao thức;
- integration test với sandbox xác minh tích hợp;
- end-to-end test xác minh hành trình.

Không dùng mock ở mọi tầng nếu mục tiêu là phát hiện lỗi protocol hoặc cấu hình thực.

### 9.3. Dùng barrier để kiểm concurrency có chủ đích

Để kiểm hai request cùng truy cập một slot, có thể dùng barrier/latch trong test harness:
1. Chuẩn bị một slot còn trống.
2. Tạo hai request với hai correlation ID.
3. Cho cả hai request sẵn sàng trước khi cùng gửi.
4. Gửi gần như đồng thời.
5. Thu kết quả và đọc trạng thái cuối.
6. Xác minh đúng một booking thành công nếu contract yêu cầu tính duy nhất.

Không cần ép mọi test chạy song song. Chỉ dùng đồng thời khi đó là điều kiện của mục tiêu kiểm.

## 10. Phát hiện phụ thuộc thứ tự và test pollution

### 10.1. Chạy test riêng và chạy cả suite

So sánh:
- test chạy riêng;
- test chạy trong suite;
- test chạy sau một nhóm nghi ngờ;
- test chạy với thứ tự đảo;
- test chạy nhiều lần;
- test chạy song song và tuần tự.

Nếu kết quả thay đổi, lưu chính xác:
- thứ tự;
- seed random;
- worker/concurrency;
- test ID;
- resource ID;
- environment;
- log và timestamp.

### 10.2. Randomize thứ tự có kiểm soát

Randomize giúp phát hiện dependency ngầm. Cần lưu seed để tái hiện. Khi phát hiện failure:
- chạy lại với cùng seed;
- thu test trước đó trong sequence;
- xác định shared resource;
- kiểm tra setup/teardown;
- thử cô lập resource;
- thêm regression test cho nguyên nhân đã xác định.

Random order không phải thay thế cho thiết kế độc lập. Một test suite ổn định nên không phụ thuộc vào một thứ tự ngẫu nhiên duy nhất.

### 10.3. Repeat và stress test cho flaky behavior

Chạy lặp một test hoặc một nhóm test có thể làm lộ race và pollution. Nhưng chạy lặp mà không lưu điều kiện, seed và resource ID khó giúp điều tra.

Theo dõi:
- pass/fail theo lần;
- thời gian;
- concurrency;
- số retry;
- lỗi cleanup;
- resource contention;
- dependency health.

Nếu test fail 1 trong 20 lần, đừng chỉ retry đến khi pass rồi bỏ qua. Tỷ lệ không ổn định là bằng chứng cần xử lý.

### 10.4. Kiểm tra tính độc lập theo hoán vị

Với n test, không nhất thiết thử tất cả n! thứ tự. Có thể:
- random nhiều seed;
- chạy từng test trên trạng thái sạch;
- chọn cặp test có khả năng dùng chung resource;
- chạy các suite theo thứ tự đảo;
- phân tích resource access log.

Mục tiêu là tìm dependency có thể tái hiện và sửa nguyên nhân, không chứng minh bằng brute force rằng mọi hoán vị đều an toàn.

## 11. Chạy song song an toàn

Chạy song song giảm thời gian pipeline nhưng cần tài nguyên được phân bổ và test được thiết kế để không tranh chấp ngoài mục tiêu.

### 11.1. Điều kiện để parallelize

- test tự chuẩn bị state;
- dữ liệu có namespace riêng;
- cleanup có scope;
- dependency được khai báo;
- port và file path không xung đột;
- quota môi trường đủ;
- test không thay đổi global process state;
- shared read-only fixture được bảo vệ;
- test concurrency thật được đánh dấu rõ.

### 11.2. Phân bổ resource theo worker

Có thể cấp:
- database/schema hoặc tenant theo worker;
- prefix dữ liệu theo worker;
- port range hoặc port động;
- browser context;
- queue/topic;
- sandbox account;
- giới hạn concurrency.

Không nên chỉ dựa vào worker index nếu ID có thể được tái sử dụng giữa pipeline đang chạy. Kết hợp run ID và worker ID để namespace không đụng nhau.

### 11.3. Giới hạn tải tổng

Nếu 10 worker mỗi worker gửi 50 RPS đến một sandbox, tổng tải là 500 RPS. Một test riêng có thể an toàn nhưng toàn bộ suite có thể vượt rate limit.

Cần tính tải tổng và đặt:
- global concurrency cap;
- rate limit theo run;
- quota budget;
- backoff;
- circuit breaker;
- điều kiện dừng khi dependency quá tải.

### 11.4. Test không thể chạy song song

Một số test cần tài nguyên độc quyền:
- migration trên database chuyên dụng;
- kiểm tra backup/restore;
- kiểm tra global feature flag;
- test thay đổi cấu hình process;
- test quota dùng chung;
- kiểm tra singleton hoặc scheduler.

Đánh dấu rõ serial/exclusive resource và lý do. Không dùng một lock toàn cục cho toàn bộ suite nếu chỉ một vài ca cần độc quyền.

## 12. Quản lý lock và semaphore khi cần thiết

Lock có thể bảo vệ một tài nguyên dùng chung khi không thể tạo namespace riêng. Tuy nhiên lock làm tăng thời gian chờ và có thể che race nếu dùng sai.

### 12.1. Lock nên có phạm vi hẹp

- khóa đúng resource cần độc quyền;
- giữ lock trong thời gian ngắn;
- có timeout;
- giải phóng trong finally;
- ghi owner và lý do;
- tránh deadlock do thứ tự lấy nhiều lock không nhất quán.

### 12.2. Lock trong test và lock trong sản phẩm khác nhau

Test runner lock chỉ tuần tự hóa test, không chứng minh sản phẩm xử lý concurrency đúng. Nếu mục tiêu là kiểm race của sản phẩm, không khóa các request cần cạnh tranh.

Dùng lock chỉ để bảo vệ tài nguyên test không thuộc mục tiêu, ví dụ một sandbox account giới hạn. Với resource có thể cấp riêng, namespace thường tốt hơn lock.

### 12.3. Semaphore và giới hạn đồng thời

Semaphore có thể giới hạn số test cùng sử dụng một tài nguyên hữu hạn:
- số sandbox account;
- browser slot;
- database connection;
- license test tool;
- API quota.

Cần báo khi test phải chờ semaphore để phân biệt test chậm do sản phẩm và test chậm do chờ tài nguyên.

## 13. Ví dụ xuyên suốt: hai test cùng sử dụng một tài khoản

### 13.1. Tình huống

Suite có hai ca:
- TC-A: đổi email tài khoản thành email mới.
- TC-B: xác minh email cũ vẫn đăng nhập được.

Cả hai dùng cùng tài khoản qa-user@example.test.

Nếu TC-A chạy trước, TC-B không thể đăng nhập bằng email cũ. Nếu TC-B chạy trước, nó pass. Khi chạy riêng, cả hai có thể pass.

### 13.2. Phân tích nguyên nhân

Tài khoản là shared mutable resource:
- TC-A thay đổi email.
- TC-B giả định email ban đầu.
- Không có setup reset hoặc account riêng.
- Kết quả phụ thuộc thứ tự.

Đây là test pollution/order dependency. Nó chưa chứng minh chức năng đổi email sai.

### 13.3. Cách sửa

**Phương án 1: tài khoản riêng**
- TC-A tạo account A.
- TC-B tạo account B.
- Mỗi ca chỉ cập nhật hoặc đăng nhập account do mình sở hữu.

**Phương án 2: reset state có kiểm soát**
- tạo fixture trước mỗi test;
- lưu email ban đầu;
- cleanup/restore trong finally;
- chỉ dùng account độc quyền của worker.

**Phương án 3: scenario có chủ đích**
- nếu mục tiêu là đổi email rồi xác minh login bằng email mới, gộp các bước vào một test workflow;
- ghi rõ state transition và expected;
- không để test khác phụ thuộc vào account sau workflow.

### 13.4. Chọn cách nào?

Ưu tiên dữ liệu riêng khi test độc lập. Dùng scenario khi thứ tự là chính hành vi cần kiểm. Chỉ reset tài khoản chung khi có cơ chế độc quyền và cleanup đáng tin cậy.

## 14. Ví dụ xuyên suốt: queue và message bị nhận nhầm

Một integration suite có nhiều test gửi message vào cùng queue booking-events. Mỗi test chờ một message bất kỳ rồi kiểm payload.

Khi chạy song song:
- Test A gửi event cho booking A.
- Test B gửi event cho booking B.
- Consumer của A có thể nhận message B.
- Test A báo sai payload dù sản phẩm publish đúng.
- Message còn lại có thể làm lượt chạy sau thất bại.

Cách cải thiện:
1. Gắn correlation ID riêng cho từng test.
2. Dùng queue/topic hoặc subscription riêng nếu khả thi.
3. Consumer lọc theo correlation ID.
4. Xác minh message thuộc đúng test.
5. Cleanup chỉ message hoặc namespace của test.
6. Nếu mục tiêu là cạnh tranh consumer, thiết kế scenario riêng để kiểm ordering, duplicate và ack.

Không nên purge queue chung trong teardown nếu test khác vẫn đang dùng queue đó.

## 15. Bài thực hành: làm suite độc lập và chạy song song

### Bối cảnh

Một suite kiểm thử đặt lịch có các ca:
- TC-01 tạo tài khoản khách thử.
- TC-02 cập nhật hồ sơ khách.
- TC-03 tạo lịch cho slot còn trống.
- TC-04 xác minh slot đã kín không thể đặt.
- TC-05 gửi event xác nhận lịch.
- TC-06 xác minh email thông báo.
- TC-07 hủy lịch.
- TC-08 xác minh lịch đã hủy không còn chiếm slot.

Các test cùng dùng:
- một tenant thử;
- một database schema;
- một queue;
- một email inbox;
- một slot cố định.

Khi chạy tuần tự, suite thường pass. Khi chạy song song, TC-03/TC-04/TC-07 thỉnh thoảng fail; TC-06 đôi khi đọc email của test khác.

### 15.1. Nhiệm vụ

1. Xác định shared mutable resource trong tình huống.
2. Chỉ ra các phụ thuộc thứ tự ngầm.
3. Đề xuất namespace cho account, booking, slot, queue và email.
4. Quyết định test nào cần scenario tuần tự và test nào có thể độc lập.
5. Thiết kế cleanup an toàn cho record và message.
6. Đề xuất cách kiểm concurrency cho hai khách đặt cùng slot.
7. Nêu log/metadata cần lưu khi failure xảy ra.
8. Xác định giới hạn tải khi chạy nhiều worker.

### 15.2. Gợi ý đáp án

**Shared resource:** tenant, schema/database, slot, queue, email inbox và có thể là cache hoặc browser session.

**Order dependency:**
- TC-03 tạo lịch làm slot không còn trống cho TC-04.
- TC-07 hủy lịch có thể giải phóng slot mà TC-08 hoặc TC-03 đang kiểm.
- TC-06 đọc inbox chung có thể lấy email của ca khác.
- TC-01 tạo account nhưng TC-02 có thể giả định account đã tồn tại.

**Namespace:**
- account ID và email theo run/worker/test;
- slot riêng cho test độc lập;
- booking ID/correlation ID riêng;
- queue subscription hoặc correlation filter;
- email recipient/inbox riêng;
- tenant riêng theo worker nếu có thể.

**Scenario tuần tự:** TC-03 rồi TC-07 rồi TC-08 có thể là workflow kiểm tạo/hủy và giải phóng slot nếu đó là mục tiêu. TC-04 cần slot riêng nếu muốn kiểm slot đã kín mà không phụ thuộc TC-03.

**Cleanup:** xóa đúng booking ID, dọn message theo correlation ID hoặc namespace, xóa email test theo recipient và run ID; không purge queue/inbox chung.

**Concurrency:** chuẩn bị một slot, gửi hai request với correlation ID riêng qua barrier, xác minh tối đa một booking thành công và trạng thái slot nhất quán.

**Evidence:** run ID, worker ID, test ID, resource ID, correlation ID, seed, thứ tự, timestamp, queue offset, database state, cleanup result và environment version.

**Tải tổng:** tính số worker nhân với RPS mỗi worker; giới hạn concurrency toàn run theo quota sandbox và capacity database/queue.

### Câu hỏi tự kiểm tra

1. Tài nguyên dùng chung là gì? Khi nào chia sẻ trở thành rủi ro?
2. Shared immutable khác shared mutable ở đâu?
3. Order dependency khác một workflow tuần tự có chủ đích như thế nào?
4. Test pollution có thể xảy ra ở những nơi nào ngoài database?
5. Làm sao phân biệt race trong test với race trong sản phẩm?
6. Vì sao transaction rollback không hoàn tác mọi side effect?
7. Namespace và unique test data giúp cô lập ra sao?
8. Khi nào mock/stub không đủ và cần sandbox integration test?
9. Vì sao cleanup phải idempotent và có scope?
10. Randomize thứ tự test giúp phát hiện điều gì?
11. Khi nào không nên chạy test song song?
12. Vì sao lock của test runner không chứng minh sản phẩm an toàn đồng thời?

**Định hướng trả lời:** (1) Là trạng thái hoặc giới hạn được nhiều test truy cập; rủi ro khi thao tác của test này ảnh hưởng test khác. (2) Immutable không đổi trong thời gian test; mutable có thể bị cập nhật. (3) Workflow khai báo thứ tự như mục tiêu; order dependency là phụ thuộc ngầm. (4) File, cache, queue, account, browser storage, global variable, port và dịch vụ ngoài. (5) Cô lập test data để loại trừ tranh chấp ngoài phạm vi; nếu request đồng thời trên cùng resource vẫn vi phạm invariant, đó có thể là defect sản phẩm. (6) Message, email, request ngoài DB hoặc commit từ connection khác không thuộc transaction đó. (7) Mỗi test có vùng record/key/path/queue riêng. (8) Khi cần xác minh protocol, credential, callback hoặc cấu hình tích hợp thật. (9) Để cleanup chạy lặp an toàn, không xóa tài nguyên người khác và xử lý cả failure. (10) Dependency ngầm và pollution phụ thuộc thứ tự. (11) Khi test cần tài nguyên độc quyền hoặc thay đổi global state. (12) Lock tuần tự hóa test, có thể che race mà production vẫn gặp.

## 16. Checklist cô lập tài nguyên và tránh phụ thuộc thứ tự

**Trước khi chạy**
- [ ] Tài nguyên dùng chung đã được liệt kê?
- [ ] Phân biệt shared immutable, shared mutable và resource có quota?
- [ ] Test có tự chuẩn bị tiền điều kiện?
- [ ] Dữ liệu có ID/namespace riêng?
- [ ] Dependency hợp lệ và order dependency ngầm được phân biệt?
- [ ] Môi trường, tài khoản và dịch vụ ngoài có đủ quyền và quota?
- [ ] Test nào cần serial/exclusive resource được đánh dấu?

**Trong khi chạy**
- [ ] Mỗi worker dùng đúng namespace?
- [ ] Port, file, queue, cache key và account có xung đột?
- [ ] Tổng tải của các worker nằm trong giới hạn?
- [ ] Correlation ID và run metadata được ghi?
- [ ] Test concurrency có barrier/điều kiện đồng bộ phù hợp?
- [ ] Cleanup không xóa tài nguyên ngoài phạm vi?

**Sau khi chạy**
- [ ] Teardown đã hoàn tất hoặc báo lỗi?
- [ ] Resource mồ côi được ghi nhận và dọn theo quy trình?
- [ ] Test riêng, suite và random order có cho kết quả nhất quán?
- [ ] Flaky failure có seed, thứ tự, worker và resource ID để tái hiện?
- [ ] Đã phân biệt lỗi sản phẩm, lỗi test và lỗi môi trường?
- [ ] Test bị quarantine có owner và thời hạn xử lý?
- [ ] Snapshot/log/trace cần thiết được lưu trước khi hủy môi trường?
- [ ] Các giới hạn cô lập và phần còn chia sẻ được ghi rõ?

---

**Ghi nhớ:** Tài nguyên dùng chung có thể làm test phụ thuộc vào trạng thái của test khác, thứ tự chạy hoặc mức độ song song. Hãy nhận diện shared mutable state, tự chuẩn bị dữ liệu, dùng ID và namespace riêng, cleanup đúng phạm vi và khai báo dependency rõ ràng. Transaction, snapshot, mock, container và lock đều có giới hạn; chọn theo loại tài nguyên và mục tiêu kiểm thử. Chạy riêng, chạy suite, đảo thứ tự và chạy song song có kiểm soát để tìm pollution và race. Khi concurrency là hành vi cần xác minh, giữ tương tác đó trong test có chủ đích; khi tài nguyên chỉ là phương tiện hỗ trợ, cô lập nó để mỗi test tạo ra bằng chứng độc lập và có thể tái hiện.
