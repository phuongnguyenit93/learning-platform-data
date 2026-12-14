# Tách chẩn đoán độ không ổn định của phép kiểm thử khỏi chẩn đoán lỗi sản phẩm

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) phân biệt flaky test, lỗi trong test harness, sự cố môi trường và lỗi không ổn định của sản phẩm; (2) giải thích vì sao một failure chỉ xuất hiện thỉnh thoảng vẫn có thể là defect sản phẩm nghiêm trọng; (3) bảo toàn bằng chứng của lần fail đầu tiên trước khi retry; (4) thiết kế phép tái hiện có kiểm soát bằng cách cố định build, dữ liệu, seed, thứ tự, mức song song và dependency; (5) đọc kết quả khi chạy riêng, chạy suite, chạy tuần tự, chạy song song và đảo thứ tự; (6) dùng log, trace, correlation ID, timestamp và trạng thái dữ liệu để tìm nguyên nhân; (7) phân loại kết quả thành product defect, test defect, environment issue, data/setup issue, requirement gap hoặc chưa xác định; (8) quyết định sửa, retry, quarantine và báo cáo dựa trên bằng chứng; và (9) theo dõi độ ổn định của suite bằng chỉ số có định nghĩa rõ.

Bài thuộc chương **Độ ổn định và tin cậy** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một tình huống thường gặp trong CI và kiểm thử hồi quy: **một test có lúc pass, có lúc fail; nhóm cần xác định test không ổn định hay sản phẩm đang bộc lộ defect chỉ trong một số điều kiện**.

## 1. Failure không ổn định không tự động là flaky test

Khi một test fail một lần rồi pass khi chạy lại, phản ứng phổ biến là gọi nó là flaky test. Cách gọi này có thể quá sớm và nguy hiểm.

Một kết quả không ổn định có thể đến từ:
- test script có timing hoặc assertion không đúng;
- test data dùng chung hoặc trạng thái còn sót;
- môi trường CI thiếu tài nguyên;
- dependency ngoài chập chờn;
- thứ tự test làm thay đổi điều kiện;
- sản phẩm có race condition hoặc defect phụ thuộc tải;
- requirement cho phép kết quả biến thiên nhưng test đang kỳ vọng một output cố định;
- oracle hoặc expected result chưa đủ chính xác.

Điểm quan trọng là **tính không ổn định mô tả triệu chứng của lần thực thi; nó chưa xác định nguồn gây ra triệu chứng**.

Một test fail 1 lần trong 100 lần vẫn có thể phát hiện lỗi thanh toán trùng, mất dữ liệu hoặc rò rỉ quyền truy cập. Nếu hợp đồng sản phẩm yêu cầu thao tác phải an toàn trong mọi request hợp lệ, một lần vi phạm cũng là bằng chứng cần điều tra.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Flaky test | Cùng build và điều kiện tương đương nhưng kết quả test thay đổi, thường do test/harness hoặc điều kiện chưa được kiểm soát | UI test đôi khi click trước khi nút sẵn sàng |
| Test defect | Lỗi trong script, fixture, setup, teardown, assertion hoặc test framework | Cleanup xóa record của worker khác |
| Environment issue | Môi trường thực thi không đáp ứng điều kiện đã định hoặc dependency hạ tầng gặp sự cố | Runner hết disk, database test mất kết nối |
| Data/setup issue | Dữ liệu đầu vào hoặc trạng thái ban đầu không đúng tiền điều kiện | Test dùng account đã bị khóa từ lần trước |
| Nondeterministic product defect | Sản phẩm vi phạm contract chỉ dưới một số thứ tự, timing, tải hoặc trạng thái | Hai request đồng thời cùng tiêu một số dư |
| Requirement/oracle gap | Không đủ căn cứ xác định output đúng trong trường hợp biến thiên | Requirement chưa định nghĩa thứ tự ưu tiên hai lỗi đồng thời |
| Unknown | Chưa đủ bằng chứng để kết luận | Failure biến mất nhưng log và trạng thái đã mất |

### 1.2. Một defect sản phẩm có thể chỉ xuất hiện thỉnh thoảng

Ví dụ hệ thống đặt lịch:
- Hai người dùng cùng đặt một slot.
- Mỗi request riêng lẻ đều thành công.
- Khi gửi đồng thời, cả hai có thể nhận xác nhận.
- Database chỉ có một slot nhưng hai booking cùng được đánh dấu confirmed.

Nếu nhóm retry và chỉ giữ kết quả cuối cùng là pass, defect concurrency có thể bị che. Tần suất thấp không làm hành vi vi phạm invariant trở nên hợp lệ.

Cần phân biệt:
- **Nondeterminism được cho phép:** sản phẩm có thể trả nhiều kết quả hợp lệ theo contract, ví dụ kết quả sắp xếp khi hai bản ghi có cùng điểm và không quy định tie-break.
- **Nondeterminism là defect:** một trong các kết quả quan sát được vi phạm contract, ví dụ hai giao dịch cùng được chấp nhận dù chỉ một giao dịch được phép.
- **Nondeterminism của test:** test không cố định điều kiện hoặc oracle, nên đánh giá cùng hành vi theo cách khác nhau.

### 1.3. Retry pass chỉ là dữ liệu chẩn đoán

Một lần retry pass cho biết failure không lặp lại trong điều kiện retry đó. Nó không chứng minh:
- sản phẩm không có defect;
- lần fail đầu là false alarm;
- môi trường đã ổn định;
- test có thể tin cậy;
- dữ liệu ban đầu hợp lệ.

Phải giữ cả lần fail đầu và các lần chạy lại, kèm điều kiện thực thi của từng lần.

## 2. Xác định ranh giới cần chẩn đoán

Trước khi chạy lại, hãy xác định test đang kiểm gì và những thành phần nào nằm trong phạm vi của kết luận.

Ví dụ một test API tạo đơn:
- Nếu mục tiêu là kiểm validation của API, database và queue có thể là dependency cần thiết hoặc được thay thế tùy test layer.
- Nếu mục tiêu là kiểm transaction giữa order và inventory, database thật và hành vi đồng thời có thể thuộc phạm vi cần kiểm.
- Nếu mục tiêu là kiểm độ sẵn sàng của payment provider, lỗi provider có thể là kết quả hệ thống cần báo cáo chứ không đơn thuần là nhiễu môi trường.

Không thể phân loại environment issue nếu chưa biết dependency đó có nằm trong contract hoặc SLO của hệ thống hay không.

### 2.1. Viết lại objective và điều kiện hợp lệ

Ghi:
- chức năng và hành vi đang kiểm;
- test basis hoặc acceptance criteria;
- input và tiền điều kiện;
- trạng thái ban đầu;
- expected result;
- side effect phải có hoặc không được có;
- dependency và version;
- môi trường, cấu hình và giới hạn tải;
- điều kiện concurrency hoặc timing;
- cách xác định pass/fail.

Nếu expected result chưa rõ, hãy đánh dấu requirement/oracle gap. Đừng thay expected để làm test xanh khi chưa có quyết định nghiệp vụ.

### 2.2. Phân biệt lỗi trong phạm vi và lỗi ngoài phạm vi

Một test có thể thất bại vì:
- sản phẩm trả sai kết quả;
- test runner không khởi động được;
- provider sandbox từ chối credential;
- dữ liệu test không còn tồn tại;
- CI không cấp đủ memory;
- test assertion so sánh sai timezone.

Mỗi trường hợp cần cách xử lý khác. Nếu test đang xác minh khả năng chịu lỗi của provider, provider timeout có thể là đầu vào hợp lệ của test. Nếu test chỉ kiểm tính toán domain, việc provider sandbox mất kết nối có thể là nhiễu ngoài phạm vi.

## 3. Bảo toàn bằng chứng của lần fail đầu tiên

Lần fail đầu tiên thường chứa thông tin quan trọng nhất. Retry, cleanup hoặc reset có thể xóa trạng thái giúp xác định nguyên nhân.

Trước khi chạy lại, lưu:
- tên test và test ID;
- commit SHA, build number và artifact version;
- thời điểm bắt đầu/kết thúc;
- runner, worker và mức song song;
- thứ tự test hoặc random seed;
- input, fixture ID và namespace;
- cấu hình, feature flag và version dependency;
- stdout/stderr, application log và test runner log;
- screenshot, video, browser trace nếu có;
- request/response đã được redaction;
- correlation ID, trace ID và event ID;
- trạng thái database, queue hoặc resource liên quan;
- retry history và cleanup result.

Không lưu secret, token, dữ liệu cá nhân hoặc payment data nhạy cảm vào artifact. Cần masking và quyền truy cập phù hợp.

### 3.1. Tạo một gói bằng chứng tối thiểu

Một failure record có thể có cấu trúc:

~~~yaml
test:
  id: booking.concurrent-same-slot
  run_id: ci-8421
  attempt: 1
  result: failed
build:
  commit: 4f9a2c1
  artifact: booking-api-2.8.4
environment:
  runner: linux-medium
  workers: 8
  database: postgres-test-16
  timezone: UTC
execution:
  order_seed: 91827
  started_at: "2030-06-30T10:00:00Z"
  duration_ms: 1840
data:
  namespace: run-8421-worker-3
  slot_id: slot-test-77
correlation_ids:
  - req-a81
  - req-b42
failure:
  assertion: "expected one confirmed booking"
  observed: "two confirmed bookings"
artifacts:
  - test-log
  - service-trace
  - database-snapshot-reference
~~~

Đây là ví dụ minh họa. Cần điều chỉnh field theo hệ thống và không đưa dữ liệu nhạy cảm vào snapshot/log.

### 3.2. Không reset trước khi chụp trạng thái

Nếu failure liên quan dữ liệu hoặc concurrency:
1. giữ resource trong namespace riêng;
2. đọc trạng thái cuối;
3. lưu event/log/trace liên quan;
4. ghi lại cleanup chưa chạy hoặc đã chạy;
5. chỉ reset sau khi đã thu thập evidence và bảo đảm an toàn.

Nếu test harness tự cleanup ngay khi fail, cân nhắc chế độ giữ artifact hoặc snapshot có kiểm soát cho các test chẩn đoán.

## 4. Quy trình điều tra theo giả thuyết

Không nên đổi nhiều biến cùng lúc. Một quy trình tốt tạo giả thuyết, chọn phép thử phân biệt các giả thuyết và ghi kết quả.

### 4.1. Bước 1 – Xác nhận failure có thật

- Đọc assertion và actual result.
- Kiểm tra test có thật sự chạy đúng test case không.
- Xác minh setup hoàn tất.
- Xác minh expected có căn cứ.
- Kiểm tra exception có bị test framework hoặc helper chuyển đổi sai.
- Xem trạng thái sản phẩm có vi phạm invariant hay chỉ là thông báo/log khác biệt.

Nếu assertion sai hoặc expected không hợp lệ, đây là test/oracle issue, không phải product defect.

### 4.2. Bước 2 – Giữ nguyên điều kiện và chạy lại có kiểm soát

Chạy lại cùng:
- commit và artifact;
- input và test data;
- seed;
- cấu hình;
- dependency version;
- runner class nếu có thể.

Ghi attempt number. Nếu điều kiện không thể giữ nguyên, ghi rõ biến nào thay đổi.

Mục đích là xem failure có thể tái hiện trong điều kiện tương đương hay không. Không được coi một lần pass sau retry là kết luận cuối.

### 4.3. Bước 3 – Cô lập test

Chạy test một mình trên trạng thái sạch và namespace riêng.

Nếu test chạy riêng ổn định nhưng fail trong suite, nghi ngờ:
- shared mutable state;
- order dependency;
- cleanup chồng lấn;
- resource contention;
- cấu hình toàn cục;
- test khác làm thay đổi dữ liệu.

Nếu test vẫn fail khi chạy riêng với dữ liệu và môi trường được kiểm soát, tiếp tục điều tra product behavior, oracle và dependency.

### 4.4. Bước 4 – Thay đổi một yếu tố mỗi lần

Có thể thay đổi:
- tuần tự so với song song;
- worker count;
- thứ tự test;
- dữ liệu dùng chung so với namespace riêng;
- dependency thật so với stub;
- tải thấp so với tải cao;
- clock cố định so với clock môi trường;
- browser/headless mode;
- network latency hoặc timeout.

Thay một biến mỗi lần giúp biết thay đổi nào làm failure xuất hiện hoặc biến mất. Nếu thay nhiều yếu tố cùng lúc, kết quả khó diễn giải.

### 4.5. Bước 5 – Thu hẹp phạm vi

- xác định test trước/sau có liên quan;
- chia suite thành nhóm nhỏ;
- dùng binary search hoặc test isolation để tìm cặp gây pollution;
- giảm số request nhưng giữ điều kiện cạnh tranh;
- rút gọn input;
- giữ nguyên seed và timing trigger;
- tạo test nhỏ tái hiện failure.

Một minimal reproducer giúp chuyển vấn đề từ “thỉnh thoảng CI đỏ” thành một tình huống có thể review.

### 4.6. Bước 6 – Phân loại dựa trên bằng chứng

Kết luận một trong các nhóm:
- product defect;
- test defect;
- environment/dependency issue;
- data/setup issue;
- requirement/oracle gap;
- unresolved.

Nếu chưa đủ bằng chứng, ghi unresolved cùng giả thuyết và bước tiếp theo. Không ép failure vào một nhóm chỉ để đóng ticket.

## 5. Ma trận chạy lại để phân biệt nguyên nhân

Một ma trận có kiểm soát giúp so sánh các điều kiện. Không cần chạy mọi tổ hợp; chọn phép thử có khả năng phân biệt giả thuyết cao nhất.

| Phép chạy | Điều kiện | Nếu fail thì gợi ý |
|---|---|---|
| A. Chạy riêng, trạng thái sạch | Một test, namespace mới, cùng build | Test logic, product behavior, oracle hoặc dependency |
| B. Chạy riêng, state tái sử dụng | Một test trên dữ liệu/state cũ | Pollution từ lần chạy trước hoặc setup |
| C. Chạy suite tuần tự | Toàn suite, một worker | Order dependency hoặc test pollution |
| D. Chạy suite song song | Nhiều worker, namespace được ghi nhận | Race trong test hoặc sản phẩm, resource contention |
| E. Đảo thứ tự | Cùng test set, order khác | Phụ thuộc thứ tự |
| F. Chạy cùng seed | Randomized order có seed cố định | Khả năng tái hiện theo sequence |
| G. Dữ liệu riêng so với dữ liệu chung | Giữ các điều kiện khác tương đương | Shared data/cleanup hoặc product concurrency |
| H. Dependency stub so với thật | Cùng input và contract | Lỗi adapter, provider, network hoặc semantics thật |

Diễn giải:
- A pass, C fail: ưu tiên điều tra order dependency, shared state và cleanup.
- C pass, D fail: điều tra race trong test, resource contention và race trong sản phẩm.
- A fail ổn định: có thể là product defect, test defect hoặc expected sai; xem actual và contract.
- Stub pass, dependency thật fail: xem adapter, protocol, credential, configuration và behavior của provider.
- Chỉ state cũ fail: kiểm dữ liệu tồn dư và tính idempotent của setup/cleanup.

Ma trận chỉ tạo tín hiệu. Kết luận cần dựa vào log, state và hành vi quan sát được.

## 6. Nhận diện flaky test do test harness

Test harness gồm script, fixture, runner, setup, teardown, assertion, helper và cơ chế thu thập kết quả. Lỗi trong harness có thể làm test báo sai ngay cả khi sản phẩm hoạt động đúng.

### 6.1. Timing và sleep cố định

Dấu hiệu:
- click trước khi element sẵn sàng;
- sleep ngắn không đủ khi CI chậm;
- animation hoặc network request chưa hoàn tất;
- test đọc state trước khi worker xử lý xong.

Cải thiện:
- chờ condition cụ thể;
- dùng explicit wait với deadline;
- chờ network/state transition cần thiết;
- không dùng sleep cố định như bằng chứng hoàn tất;
- ghi trạng thái cuối khi timeout.

### 6.2. Selector và quan sát giao diện

Dấu hiệu:
- selector dựa trên vị trí DOM;
- nhiều element trùng text;
- test click nhầm phần tử;
- screenshot thay đổi theo font hoặc viewport;
- animation làm tọa độ không ổn định.

Cải thiện:
- locator theo role, label hoặc test ID ổn định;
- kiểm tra element visible/enabled trước thao tác;
- đặt viewport và locale có kiểm soát;
- chờ trạng thái giao diện;
- tách visual review khỏi assertion chức năng khi cần.

### 6.3. Shared state trong test

Dấu hiệu:
- cùng account, email, order ID hoặc slot;
- cache key dùng chung;
- queue bị purge toàn cục;
- test thay đổi global timezone/feature flag;
- cleanup xóa dữ liệu không thuộc test.

Cải thiện:
- ID/namespace riêng theo run/worker/test;
- fixture độc lập;
- cleanup theo owner;
- không chia sẻ mutable object;
- kiểm tra test chạy riêng và đảo thứ tự.

### 6.4. Random và dữ liệu không tái hiện

Dấu hiệu:
- test sinh dữ liệu ngẫu nhiên nhưng không lưu seed;
- dữ liệu từ API công khai thay đổi;
- phụ thuộc ngày hiện tại;
- ID hoặc timestamp được hard-code;
- thứ tự collection không được contract bảo đảm.

Cải thiện:
- seed có thể ghi lại;
- fixture version hóa;
- fake clock;
- sắp xếp theo key chỉ khi contract yêu cầu deterministic order;
- lưu input đã sinh để tái hiện failure.

### 6.5. Assertion yếu hoặc không đúng oracle

Dấu hiệu:
- chỉ kiểm HTTP 200 mà không kiểm state;
- chấp nhận một khoảng quá rộng;
- so sánh timestamp dạng chuỗi;
- expected được lấy từ chính output đang kiểm;
- test bắt mọi exception và chỉ kiểm false.

Cải thiện:
- expected độc lập;
- assertion theo business invariant;
- kiểm side effect;
- đơn vị và tolerance rõ;
- phân biệt loại lỗi;
- thông báo fail chứa actual/expected.

## 7. Nhận diện nondeterministic product defect

Một sản phẩm có thể chỉ lỗi khi một điều kiện hiếm xảy ra. Đây vẫn là defect nếu output vi phạm contract.

### 7.1. Race condition

Ví dụ:
1. Request A đọc số dư 100.
2. Request B đọc số dư 100.
3. A trừ 80 và ghi số dư 20.
4. B cũng trừ 80 dựa trên snapshot cũ.
5. Hai giao dịch cùng được chấp nhận.

Nếu invariant là số dư không âm và tổng debit không vượt số dư khả dụng, kết quả cuối là defect dù chỉ xảy ra dưới concurrency.

Cách điều tra:
- dùng barrier để đồng bộ hai request;
- giữ correlation ID riêng;
- lưu trace và trạng thái database;
- kiểm transaction/isolation/locking;
- lặp lại có kiểm soát;
- xác minh invariant sau mọi request.

### 7.2. Retry và idempotency

Một request timeout có thể đã được xử lý ở server nhưng response bị mất. Client retry:
- nếu idempotency hoạt động, chỉ một giao dịch được ghi nhận;
- nếu không, có thể tạo hai charge hoặc hai booking.

Test nên mô phỏng timeout ở các điểm khác nhau:
- trước khi server nhận request;
- sau khi server commit nhưng trước response;
- trong lúc callback đến;
- khi retry đồng thời.

Nếu contract yêu cầu idempotency, duplicate side effect là product defect.

### 7.3. Eventual consistency

Một bản ghi có thể chưa xuất hiện ngay ở read model sau khi command thành công. Điều đó không tự động là defect nếu contract cho phép độ trễ.

Cần kiểm:
- trạng thái authoritative;
- SLA hoặc deadline nhất quán;
- event được publish;
- consumer xử lý;
- kết quả cuối đạt invariant;
- không mất hoặc nhân đôi side effect.

Không dùng một sleep tùy ý rồi kết luận hệ thống lỗi. Cũng không nới deadline vô hạn để che lỗi không hội tụ.

### 7.4. Resource exhaustion và tải

Failure có thể xuất hiện khi:
- connection pool cạn;
- queue lag tăng;
- thread pool bão hòa;
- disk đầy;
- memory leak;
- rate limit;
- retry storm.

Nếu sản phẩm phải đáp ứng một mức tải hoặc phục hồi theo SLO, các failure này thuộc phạm vi cần kiểm. Nếu CI runner bị giới hạn ngoài thiết kế và test không kiểm performance, cần phân biệt runner issue với behavior của service.

## 8. Khi sản phẩm được phép trả kết quả biến thiên

Một số hệ thống có hành vi ngẫu nhiên hoặc phụ thuộc thứ tự:
- recommendation;
- phân bổ tải;
- thuật toán tìm kiếm gần đúng;
- chọn một trong nhiều slot tương đương;
- xử lý event bất đồng bộ;
- thuật toán xác suất.

Trong các trường hợp này, test không nên luôn kỳ vọng một output cố định nếu contract không bảo đảm output đó.

### 8.1. Kiểm invariant thay vì exact output

Ví dụ recommendation có thể trả nhiều sản phẩm hợp lệ. Có thể kiểm:
- mọi sản phẩm thuộc danh mục được phép;
- không có sản phẩm bị chặn;
- số lượng trong giới hạn;
- thứ tự tuân theo scoring rule nếu contract có quy định;
- không chứa duplicate.

### 8.2. Kiểm phân phối khi contract là thống kê

Nếu requirement nói một lựa chọn phải xuất hiện trong khoảng xác suất, test thống kê cần:
- số mẫu đủ lớn;
- giả thuyết và mức tin cậy;
- ngưỡng chấp nhận;
- seed hoặc phương pháp lấy mẫu được ghi;
- phân biệt test thống kê với test hồi quy deterministic.

Không nên dùng một test nhỏ với vài mẫu để kết luận phân phối sai. Cũng không nên để tolerance thống kê rộng đến mức bỏ qua bias đáng kể.

### 8.3. Kiểm thứ tự chỉ khi thứ tự là contract

Nếu hai kết quả có cùng priority và contract không quy định tie-break, test nên kiểm tập kết quả hoặc invariant. Nếu contract quy định tie-break theo thời gian tạo hoặc ID, test cần kiểm đúng quy tắc đó.

## 9. Phân biệt environment issue với lỗi sản phẩm

Môi trường là một phần của hệ thống kiểm thử nhưng không phải mọi lỗi trong môi trường đều vô nghĩa đối với sản phẩm.

### 9.1. Environment issue thường gặp

- CI runner mất kết nối;
- disk hoặc memory runner cạn;
- container không ready;
- certificate test hết hạn;
- sandbox provider bảo trì;
- DNS hoặc network của runner lỗi;
- database test bị restart;
- browser binary không tương thích;
- quota test environment bị vượt.

### 9.2. Khi nào dependency failure là product behavior?

Nếu sản phẩm có trách nhiệm:
- retry khi provider tạm thời lỗi;
- trả lỗi có cấu trúc khi dependency timeout;
- không mất dữ liệu khi broker unavailable;
- phục hồi sau reconnect;
- bảo vệ giao dịch khi database failover;

thì dependency failure là đầu vào của test. Test cần kiểm cách sản phẩm xử lý nó.

Nếu runner không thể truy cập provider do cấu hình CI sai, test chưa thực sự đi đến hành vi sản phẩm cần kiểm. Ghi environment issue, sửa điều kiện chạy rồi mới kết luận.

### 9.3. Phép thử phân biệt

- Kiểm health và log dependency độc lập.
- Chạy một smoke test nhỏ tới dependency.
- So sánh cùng artifact trên môi trường ổn định khác.
- Dùng stub để xác minh logic xử lý failure.
- Dùng sandbox/container để xác minh protocol và integration.
- Kiểm tra cấu hình và secret version.
- Ghi chính xác request có đến service hay chưa.

Không được dùng stub pass để kết luận provider thật sẵn sàng. Hai phép thử trả lời hai câu hỏi khác nhau.

## 10. Đọc log, trace và dữ liệu để tìm nguyên nhân

### 10.1. Correlation ID

Một request đi qua nhiều service cần correlation ID hoặc trace ID để liên kết:
- request đầu vào;
- database operation;
- event publish;
- consumer processing;
- callback;
- notification;
- retry.

Nếu mỗi test có namespace và correlation ID riêng, nhóm có thể phân biệt hoạt động của test này với test khác.

### 10.2. Timestamp và thứ tự

Timestamp wall clock giữa các node có thể lệch. Khi điều tra race:
- dùng trace span và parent-child relation;
- dùng sequence/offset nếu broker cung cấp;
- ghi monotonic duration trong từng process;
- không suy luận thứ tự chỉ từ hai timestamp có độ chính xác khác nhau.

### 10.3. State trước và sau

Với test kiểm invariant, lưu:
- state ban đầu;
- command/request;
- response;
- event;
- state cuối;
- side effect;
- resource owner.

Ví dụ test thanh toán:
- order status trước;
- idempotency key;
- payment provider response;
- số payment record;
- event count;
- order/payment state sau.

Một status 200 không đủ nếu invariant là “mỗi idempotency key chỉ tạo một payment”.

### 10.4. Logging có kiểm soát

Log cần đủ context nhưng không được:
- ghi access token hoặc secret;
- ghi toàn bộ dữ liệu cá nhân;
- để payload nhạy cảm trong CI artifact công khai;
- giữ dữ liệu lâu hơn policy;
- cho mọi người truy cập trace chứa thông tin nhạy cảm.

Dùng masking, retention và quyền truy cập phù hợp.

## 11. Quy trình quyết định: sửa test, sửa môi trường hay mở defect sản phẩm?

Có thể dùng flow sau để thống nhất cách phân loại.

~~~mermaid
flowchart TD
  A["Test báo fail"] --> B["Bảo toàn log, trace, input và trạng thái"]
  B --> C{"Expected và tiền điều kiện hợp lệ?"}
  C -- "Không" --> D["Sửa requirement, oracle hoặc test setup"]
  C -- "Có" --> E{"Failure có vi phạm contract sản phẩm?"}
  E -- "Có" --> F["Mở hoặc cập nhật product defect"]
  E -- "Chưa rõ" --> G["Tạo phép tái hiện có kiểm soát"]
  E -- "Không" --> H{"Harness hay môi trường gây fail?"}
  G --> I["Chạy riêng, suite, serial, parallel, cùng seed"]
  I --> E
  H -- "Harness" --> J["Sửa test và thêm regression cho harness"]
  H -- "Môi trường" --> K["Khôi phục điều kiện và chạy lại có ghi nhận"]
  H -- "Chưa xác định" --> L["Giữ unresolved, nêu evidence và owner"]
  F --> M["Kiểm tra fix và regression"]
  J --> N["Xác minh độ ổn định sau sửa"]
  K --> N
  L --> G
~~~

Sơ đồ không thay thế phán đoán kỹ thuật. Nó giúp tránh bước phổ biến nhưng sai: retry pass rồi đóng failure mà không lưu bằng chứng.

## 12. Retry, quarantine và chính sách xử lý failure

### 12.1. Retry có mục đích

Retry có thể hữu ích để:
- xác định failure có lặp lại không;
- thu thêm trace;
- kiểm độ nhạy với timing;
- phân biệt transient infrastructure issue;
- tái hiện với seed cố định.

Retry cần:
- giữ kết quả attempt đầu;
- giới hạn số lần;
- ghi lý do và điều kiện;
- không thay thế trạng thái pass/fail ban đầu;
- không che product defect.

### 12.2. Không dùng retry như tiêu chí pass

Một policy kiểu “chỉ cần một trong ba lần pass” có thể che defect có xác suất thấp. Nếu test đang kiểm một invariant quan trọng, một lần vi phạm đã đủ để điều tra.

Nếu contract cho phép lỗi transient, cần kiểm chính sách retry của sản phẩm và kết quả cuối theo contract, không dùng retry của test runner để thay thế logic đó.

### 12.3. Quarantine test

Quarantine có thể cần khi một test gây nhiễu pipeline và cần thời gian sửa. Nhưng quarantine là quyết định quản lý rủi ro.

Một test quarantine cần:
- lý do cụ thể;
- loại failure đang nghi ngờ;
- owner;
- ticket hoặc kế hoạch khôi phục;
- thời hạn review;
- phạm vi pipeline bị ảnh hưởng;
- phương án kiểm thủ công hoặc test khác tạm thời nếu rủi ro cao.

Không xóa lịch sử failure và không để quarantine vô thời hạn. Một test quan trọng bị disable có nghĩa coverage thực tế giảm.

### 12.4. Khi nào phải mở product defect?

Mở hoặc cập nhật product defect khi có bằng chứng:
- input và tiền điều kiện hợp lệ;
- behavior thực tế vi phạm requirement/contract/invariant;
- failure thuộc phạm vi hệ thống;
- có trace, state hoặc minimal reproducer hỗ trợ;
- hoặc hậu quả/rủi ro đủ cao để điều tra ngay dù chưa tái hiện ổn định.

Defect có thể ghi rõ tần suất quan sát và điều kiện kích hoạt. Không cần đợi tái hiện 100% mới ghi nhận một lỗi concurrency hoặc data corruption có bằng chứng.

## 13. Phân loại mức độ và ưu tiên điều tra

Không phải mọi flaky test đều có cùng tác động. Ưu tiên dựa trên hậu quả nếu bỏ qua và độ tin cậy của bằng chứng.

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Test UI fail do animation, state sản phẩm đúng | Nhiễu pipeline | Sửa wait/selector, kiểm tra lại |
| Test cleanup xóa dữ liệu worker khác | Có thể gây failure dây chuyền | Sửa harness và cô lập dữ liệu |
| Runner hết disk trước khi test bắt đầu | Không có bằng chứng về sản phẩm | Khôi phục runner, chạy lại |
| Payment bị charge hai lần khi retry | Cao | Product defect ưu tiên cao |
| Hai booking cùng chiếm một slot | Cao | Product defect về invariant/concurrency |
| Test random output nhưng expected cố định | Oracle/test design sai | Kiểm contract và sửa oracle |
| Event đến chậm nhưng vẫn trong SLA | Không nhất thiết là defect | Assertion theo deadline contract |
| Event không đến sau deadline | Có thể là defect hoặc dependency issue | Dùng trace để xác định điểm mất |
| Failure chưa đủ log và không tái hiện | Chưa rõ | Giữ unresolved, tăng observability |

Một test có thể flaky nhưng chỉ kiểm nhãn UI ít rủi ro; một test chỉ fail 1/500 lần nhưng kiểm tính duy nhất giao dịch có thể cần ưu tiên cao hơn.

## 14. Chỉ số theo dõi độ ổn định và chất lượng chẩn đoán

Chỉ số cần có định nghĩa và mẫu số rõ ràng. Không nên so sánh số liệu giữa các nhóm nếu cách tính khác nhau.

### 14.1. First-attempt failure rate

Tỷ lệ lần chạy đầu tiên bị fail:

\[
FirstAttemptFailureRate =
\frac{\text{Số lần chạy đầu fail}}
{\text{Tổng số lần chạy đầu}}
\times 100\%
\]

Chỉ số này gồm cả product defect, test defect và environment issue. Nó đo tín hiệu pipeline, không phải flake rate thuần.

### 14.2. Retry recovery rate

Tỷ lệ failure ban đầu chuyển sang pass trong retry:

\[
RetryRecoveryRate =
\frac{\text{Failure ban đầu pass ở retry}}
{\text{Failure ban đầu có retry}}
\times 100\%
\]

Chỉ số này gợi ý sự không ổn định nhưng không chứng minh test defect. Một product race cũng có thể pass ở retry.

### 14.3. Flake rate sau adjudication

Một cách đo hẹp hơn là tính các trường hợp được xác nhận là test/harness instability trong các lần chạy tương đương:

\[
FlakeRate =
\frac{\text{Lần chạy được xác nhận là flaky}}
{\text{Tổng lần chạy được đánh giá}}
\times 100\%
\]

Cần ghi cách adjudicate và không gộp product defect ngẫu nhiên vào flaky test.

### 14.4. Triage time

Đo thời gian từ lúc failure xuất hiện đến khi được phân loại:
- product;
- test;
- environment;
- data/setup;
- requirement;
- unresolved.

Triage time cao có thể cho thấy thiếu log, trace, ownership hoặc quy trình.

### 14.5. Test quarantine rate và tuổi quarantine

Theo dõi:
- số test đang quarantine;
- tỷ lệ so với suite quan trọng;
- thời gian nằm trong quarantine;
- số test quá hạn review;
- rủi ro chưa có kiểm tra thay thế.

### 14.6. Không tối ưu chỉ số bằng cách làm sai quy trình

Ví dụ:
- retry nhiều để giảm pipeline đỏ;
- quarantine mọi test khó;
- tăng timeout để giảm fail;
- bỏ assertion để suite xanh;
- phân loại mọi failure là environment.

Các hành động này có thể làm chỉ số đẹp hơn nhưng giảm chất lượng bằng chứng. Chỉ số cần được xem cùng defect escape, incident, risk coverage và chất lượng triage.

## 15. Ví dụ xuyên suốt: test thanh toán đôi khi ghi nhận hai giao dịch

### 15.1. Triệu chứng

CI có test:
- tạo order;
- gửi payment request;
- mô phỏng timeout;
- retry với cùng idempotency key;
- kiểm chỉ có một payment record.

Test pass phần lớn thời gian, nhưng đôi khi thấy hai record hoặc hai event payment completed.

Một lần retry test pass khiến nhóm nghi ngờ flaky test.

### 15.2. Không kết luận trước khi xem evidence

Cần giữ:
- request ID và idempotency key;
- thời điểm gửi và retry;
- response của provider;
- database state;
- event ID và consumer trace;
- commit và version adapter;
- concurrency và worker count.

### 15.3. Các giả thuyết

| Giả thuyết | Bằng chứng cần tìm | Phép thử phân biệt |
|---|---|---|
| Test dùng chung idempotency key giữa worker | Key trùng giữa run khác | Namespace key theo test/run |
| Cleanup tạo lại order không đúng cách | Record bị reset hoặc ID tái sử dụng | Chạy trên namespace sạch |
| Adapter retry với key mới | Trace có hai key | Kiểm request và retry policy |
| Provider xử lý idempotency không như giả định | Provider transaction reference khác nhau | Sandbox contract test |
| Database thiếu unique constraint | Hai record cùng logical key | Integration test với database thật |
| Event consumer xử lý duplicate | Event ID/offset và side effect | Replay event có kiểm soát |
| Product race khi hai request cùng lúc | Hai request chồng lấn, state vi phạm invariant | Barrier concurrency test |

### 15.4. Tái hiện có chủ đích

1. Tạo order và idempotency key riêng.
2. Cho server nhận request và commit payment.
3. Chặn hoặc làm mất response trước khi client nhận.
4. Gửi retry với cùng key.
5. Đọc payment record, event và provider reference.
6. Xác minh chỉ có một logical payment và side effect đúng theo contract.
7. Lặp lại với timing và concurrency được ghi nhận.

Nếu có hai charge hoặc hai logical payment trong khi contract yêu cầu idempotency, đây là product defect. Nếu key bị test dùng chung giữa hai worker ngoài ý muốn, harness cũng có thể là nguyên nhân. Hai nguyên nhân có thể cùng tồn tại.

### 15.5. Báo cáo kết quả

Một defect report tốt nêu:
- invariant bị vi phạm;
- tần suất quan sát;
- điều kiện kích hoạt;
- request/key/trace liên quan;
- actual và expected;
- trạng thái dữ liệu cuối;
- khả năng ảnh hưởng người dùng;
- test tái hiện;
- giới hạn chưa xác minh.

Không ghi “flaky test” làm kết luận nếu chưa loại trừ product race.

## 16. Ví dụ: UI test fail do timing hay sản phẩm không cập nhật?

Một test đổi địa chỉ giao hàng:
1. nhập địa chỉ;
2. bấm Save;
3. đợi toast;
4. đọc địa chỉ trên trang.

Thỉnh thoảng test đọc giá trị cũ rồi fail.

Có ít nhất ba khả năng:
- UI test đọc trước khi request hoàn tất;
- backend lưu đúng nhưng cache/read model cập nhật chậm trong giới hạn contract;
- backend không lưu hoặc trả state cũ ngoài thời hạn cho phép.

Cách phân biệt:
- lưu browser trace và network request;
- kiểm response của Save;
- kiểm database authoritative state;
- kiểm read model/cache;
- ghi thời gian từ response đến UI update;
- chờ điều kiện theo contract;
- kiểm deadline consistency.

Nếu test đọc quá sớm so với contract, sửa wait. Nếu sản phẩm không cập nhật trong deadline đã cam kết, mở product defect. Nếu contract chưa định nghĩa deadline, làm rõ requirement trước khi thay assertion.

## 17. Mẫu báo cáo failure và kết luận chẩn đoán

~~~text
Title:
[Component/Test] Intermittent failure under <condition>

Test objective:
Hành vi và invariant đang kiểm.

Expected:
Kết quả theo requirement/contract.

Observed:
Actual result và mức độ vi phạm.

Frequency:
Số lần fail / tổng lần chạy, kèm số attempt.

Environment:
Build, runner, dependency, config, worker count.

Input and state:
Fixture ID, namespace, seed, initial/final state.

Evidence:
Log, trace, request ID, response, screenshot, artifact.

Reproduction:
Các bước và điều kiện đã xác minh.

Classification:
Product defect / Test defect / Environment /
Data-setup / Requirement-oracle / Unresolved.

Reasoning:
Bằng chứng ủng hộ và giả thuyết đã loại.

Impact and risk:
Người dùng, dữ liệu, bảo mật, giao dịch hoặc release.

Next action:
Owner, sửa test/sản phẩm/môi trường, deadline và regression.
~~~

Nếu chưa có kết luận, ghi **Unresolved**. Nêu rõ bằng chứng thiếu, người phụ trách và phép thử tiếp theo. Đây là trạng thái trung thực hơn việc gắn nhãn flaky hoặc environment mà không có căn cứ.

## 18. Bài thực hành: phân loại failure trong CI

### Bối cảnh

Một pipeline có các hiện tượng:
- TC-01 đôi khi timeout khi chờ email xác nhận.
- TC-02 pass khi chạy riêng nhưng fail sau TC-03.
- TC-04 đôi khi tạo hai booking cho cùng slot khi chạy song song.
- TC-05 fail khi runner hết disk.
- TC-06 kiểm tra một recommendation nhưng expected cố định dù contract cho phép nhiều kết quả.
- TC-07 đôi khi đọc trạng thái cũ sau khi command thành công.

### 18.1. Nhiệm vụ

1. Phân loại giả thuyết ban đầu cho từng test.
2. Xác định evidence cần giữ trước retry.
3. Đề xuất ma trận chạy lại để phân biệt nguyên nhân.
4. Nêu test nào có thể là product defect dù chỉ fail thỉnh thoảng.
5. Chọn test cần sửa oracle/harness.
6. Xác định khi nào dùng retry và khi nào quarantine.
7. Viết một failure report cho TC-04.
8. Đề xuất metric để theo dõi sau khi sửa.

### 18.2. Gợi ý đáp án

**TC-01 – email timeout:**
- Có thể là dependency/environment issue, async delay hoặc sản phẩm không gửi.
- Giữ email correlation ID, provider response, queue event, deadline và trace.
- Poll theo điều kiện với deadline của contract; kiểm email capture service.
- Nếu provider sandbox không sẵn sàng, ghi environment issue; nếu event không được publish hoặc email không được gửi trong SLA, điều tra product defect.

**TC-02 – phụ thuộc TC-03:**
- Nghi test pollution hoặc order dependency.
- Giữ resource ID và thứ tự.
- Chạy riêng, chạy suite tuần tự, đảo thứ tự, dùng namespace riêng.
- Sửa fixture/cleanup hoặc dependency nếu không phải workflow có chủ đích.

**TC-04 – hai booking cùng slot:**
- Có thể là product concurrency defect.
- Giữ request ID, slot ID, database state và trace.
- Dùng barrier để tái hiện hai request đồng thời.
- Nếu invariant chỉ cho một booking confirmed, một lần vi phạm đủ để mở defect.

**TC-05 – runner hết disk:**
- Environment issue nếu disk thuộc runner và test chưa đến behavior cần kiểm.
- Giữ runner metrics và artifact.
- Khôi phục capacity rồi chạy lại; không ghi product defect nếu chưa có bằng chứng.

**TC-06 – recommendation:**
- Oracle/test design không khớp contract.
- Kiểm invariant hoặc statistical property được quy định, không ép một item cố định.
- Nếu thứ tự không có guarantee, không assert exact order.

**TC-07 – đọc state cũ:**
- Có thể là eventual consistency hợp lệ, cache/read-model defect hoặc test đọc quá sớm.
- Kiểm authoritative state, read model, deadline và trace.
- Dùng polling theo contract; nếu quá deadline vẫn stale, điều tra product.

**Retry/quarantine:** Retry để thu thêm bằng chứng và kiểm tái hiện, luôn giữ attempt đầu. Quarantine chỉ có owner, lý do và hạn review; không dùng để bỏ qua TC-04 nếu rủi ro data integrity cao.

**Metric:** first-attempt failure rate, retry recovery rate, adjudicated flake rate, triage time, quarantine age, escaped defects và reliable pass rate theo suite.

### Câu hỏi tự kiểm tra

1. Vì sao một test fail rồi pass chưa đủ để gọi là flaky test?
2. Một product defect có thể chỉ xuất hiện dưới điều kiện nào?
3. Vì sao phải giữ bằng chứng trước khi retry?
4. Chạy riêng và chạy suite giúp phân biệt điều gì?
5. Làm sao kiểm tra order dependency?
6. Khi nào failure do dependency là environment issue?
7. Khi nào dependency failure là behavior cần kiểm của sản phẩm?
8. Vì sao random seed và worker ID quan trọng?
9. Một test cho recommendation biến thiên nên kiểm gì?
10. Vì sao retry policy “một lần pass là đủ” nguy hiểm?
11. Quarantine cần những thông tin và thời hạn nào?
12. Khi nào nên mở product defect dù chưa tái hiện 100%?
13. First-attempt failure rate khác flake rate như thế nào?
14. Vì sao không nên tối ưu chỉ số pipeline bằng cách tăng retry?
15. Làm sao phân biệt UI wait sai với backend consistency defect?

**Định hướng trả lời:** (1) Vì retry pass chỉ mô tả lần chạy sau, không xác định nguyên nhân. (2) Concurrency, timing, tải, retry, state hoặc dependency failure. (3) Reset có thể xóa state và trace quan trọng. (4) Phát hiện shared state, order dependency và điều kiện môi trường. (5) Chạy đảo thứ tự, random seed cố định và kiểm resource chung. (6) Khi runner/dependency ngoài điều kiện test làm test chưa đến hành vi cần kiểm. (7) Khi sản phẩm có trách nhiệm retry, degrade hoặc bảo toàn dữ liệu khi dependency lỗi. (8) Để tái hiện sequence và xác định tài nguyên thuộc worker nào. (9) Invariant, constraint hoặc phân phối theo contract. (10) Có thể che lỗi hiếm hoặc race của sản phẩm. (11) Lý do, owner, ticket, deadline review, rủi ro và phương án thay thế. (12) Khi có bằng chứng vi phạm invariant hoặc tác động nghiêm trọng. (13) First-attempt failure gồm mọi nguyên nhân; flake rate chỉ tính instability được adjudicate là test/harness. (14) Vì giảm tín hiệu nhưng không sửa nguyên nhân. (15) Đối chiếu browser trace, response, authoritative state, read model và deadline contract.

## 19. Checklist chẩn đoán độ không ổn định

**Bảo toàn evidence**
- [ ] Attempt đầu tiên được giữ lại?
- [ ] Build, commit, artifact và dependency version được ghi?
- [ ] Input, fixture, seed, worker và thứ tự được ghi?
- [ ] Log, trace, screenshot, response và trạng thái cuối được lưu?
- [ ] Secret và dữ liệu nhạy cảm đã được redaction?

**Tái hiện có kiểm soát**
- [ ] Expected và tiền điều kiện có căn cứ?
- [ ] Đã chạy riêng trên state sạch?
- [ ] Đã so sánh suite tuần tự và song song?
- [ ] Đã thử đảo thứ tự hoặc seed cố định?
- [ ] Đã thay từng biến một?
- [ ] Đã kiểm namespace, cleanup và resource contention?
- [ ] Đã thu hẹp thành minimal reproducer khi có thể?

**Phân loại và xử lý**
- [ ] Product behavior có vi phạm contract/invariant?
- [ ] Test harness có timing, assertion hoặc shared-state defect?
- [ ] Environment/dependency có đáp ứng điều kiện?
- [ ] Data/setup và requirement/oracle đã được xem xét?
- [ ] Nếu chưa rõ, trạng thái unresolved có owner và next step?
- [ ] Retry giữ attempt đầu và không tự biến failure thành pass?
- [ ] Quarantine có thời hạn và theo dõi rủi ro?
- [ ] Regression được thêm cho nguyên nhân đã xác nhận?

**Theo dõi độ tin cậy**
- [ ] First-attempt failure rate có định nghĩa?
- [ ] Retry recovery và flake rate được phân biệt?
- [ ] Triage time và quarantine age được theo dõi?
- [ ] Product defect không bị gộp vào flaky test?
- [ ] Test bị disable không làm coverage báo cáo sai?
- [ ] Sau sửa, suite được kiểm lại trên các điều kiện liên quan?

---

**Ghi nhớ:** Failure không ổn định là triệu chứng, không phải chẩn đoán. Hãy bảo toàn attempt đầu, xác minh expected và tiền điều kiện, rồi tái hiện có kiểm soát qua chạy riêng, suite, tuần tự, song song, đảo thứ tự và seed cố định. Một race hoặc lỗi retry của sản phẩm vẫn là defect dù chỉ xuất hiện thỉnh thoảng nếu nó vi phạm contract hoặc invariant. Chỉ gọi là flaky test sau khi có bằng chứng về sự không ổn định của test/harness; environment, data và requirement cũng cần được phân loại riêng. Retry để điều tra chứ không để xóa failure; quarantine phải có owner và hạn review. **Mục tiêu là tìm đúng nguyên nhân, giữ nguyên bằng chứng và bảo vệ niềm tin vào kết quả kiểm thử.**
