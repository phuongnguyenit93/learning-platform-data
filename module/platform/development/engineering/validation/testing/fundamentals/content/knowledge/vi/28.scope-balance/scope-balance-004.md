# Vì sao không áp dụng một tỷ lệ unit, integration và E2E cố định cho mọi hệ thống

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) phân biệt mục tiêu và phạm vi bằng chứng của unit test, integration test và end-to-end test; (2) giải thích vì sao một tỷ lệ số lượng test cố định không phù hợp với mọi kiến trúc và miền nghiệp vụ; (3) phân tích ảnh hưởng của failure mode, rủi ro, dependency boundary, dữ liệu, trạng thái và khả năng quan sát đến lựa chọn test level; (4) cân bằng độ trễ phản hồi, chi phí thực thi, công bảo trì và giá trị phát hiện lỗi; (5) đề xuất danh mục kiểm thử cho các hệ thống monolith, microservices/event-driven, fintech, IoT/embedded, data/ML và ứng dụng frontend; (6) phân bổ test theo hành vi và rủi ro thay vì chạy theo một con số phần trăm; (7) dùng ma trận rủi ro và bằng chứng để phát hiện khoảng trống hoặc trùng lặp; và (8) đánh giá lại phân bổ khi kiến trúc, tải, sản phẩm hoặc chi phí vận hành thay đổi.

Bài thuộc chương **Cân bằng phạm vi** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trọng tâm của bài là quyết định phân bổ giữa **unit**, **integration** và **end-to-end (E2E)**: không có một tỷ lệ phần trăm phổ quát phù hợp cho mọi hệ thống, vì mỗi kiến trúc có ranh giới, failure mode, dữ liệu, chi phí và mức rủi ro khác nhau.

## 1. Tỷ lệ test không phải mục tiêu chất lượng

Một số hướng dẫn phổ biến minh họa danh mục kiểm thử bằng hình kim tự tháp: nhiều unit test, ít integration test hơn và rất ít E2E test. Hình ảnh đó có ích để nhắc nhóm ưu tiên test nhanh, cô lập và dễ chẩn đoán. Nhưng nó không phải công thức số học buộc mọi dự án phải đạt một tỷ lệ như 70/20/10 hoặc 80/15/5.

Nếu hai hệ thống có kiến trúc, miền nghiệp vụ và failure mode khác nhau, việc áp cùng một tỷ lệ có thể tạo ra danh mục kiểm thử thiếu cân bằng:
- hệ thống xử lý giao dịch có thể cần nhiều integration test để xác minh transaction, constraint và tính nhất quán;
- thư viện tính toán thuần có thể được bảo vệ chủ yếu bằng unit test với nhiều property và boundary cases;
- nền tảng microservices có thể cần contract test và integration test tại các ranh giới service;
- thiết bị IoT có thể cần kiểm thử trên phần cứng thật hoặc hardware-in-the-loop;
- ứng dụng có luồng người dùng quan trọng có thể cần một tập E2E nhỏ nhưng được chọn rất kỹ.

**Mục tiêu không phải đạt tỷ lệ đẹp. Mục tiêu là có bằng chứng đáng tin cho các failure mode quan trọng, với thời gian phản hồi và chi phí có thể duy trì.**

### 1.1. Cần nói rõ tỷ lệ đang đo điều gì

Cụm từ “tỷ lệ unit/integration/E2E” có thể mang nhiều nghĩa:
- tỷ lệ theo số lượng test case;
- tỷ lệ theo số dòng code hoặc module được kiểm;
- tỷ lệ theo thời gian chạy;
- tỷ lệ theo giờ công thiết kế và bảo trì;
- tỷ lệ theo số rủi ro hoặc hành vi được bao phủ;
- tỷ lệ theo tần suất chạy trong CI và trước release.

Các mẫu số này không thể thay thế nhau. Một E2E test có thể chạy 4 phút, trong khi một unit test chạy vài mili giây. Một test tích hợp database có thể tốn nhiều thời gian setup nhưng kiểm một invariant quan trọng. Vì vậy, 10% test case E2E có thể chiếm phần lớn runtime của suite.

Khi báo cáo phân bổ, hãy nêu rõ đang đếm test case, runtime, effort hay risk coverage. Không dùng một phần trăm không có mẫu số và ngữ cảnh.

### 1.2. Test level mô tả phạm vi kiểm tra, không mô tả giá trị

Unit, integration và E2E là các phạm vi kiểm tra thường gặp. Chúng không tự nói lên:
- test có expected result đúng hay không;
- test có kiểm rủi ro quan trọng hay không;
- assertion có đủ mạnh hay không;
- dữ liệu có đại diện hay không;
- test có ổn định hay không.

Một bộ 1.000 unit test chỉ kiểm các getter hoặc implementation detail có thể cung cấp ít bằng chứng hơn một bộ nhỏ kiểm đúng business invariant, transaction và hành trình quan trọng.

## 2. Hiểu đúng unit, integration và E2E

Trước khi phân bổ, nhóm cần thống nhất mỗi loại test đang kiểm gì. Tên gọi có thể khác nhau giữa tổ chức, nên định nghĩa theo boundary và dependency thực tế.

### 2.1. Unit test

Unit test kiểm một đơn vị logic trong phạm vi cô lập, thường là function, class hoặc module nhỏ. Dependency bên ngoài có thể được thay bằng fake, stub hoặc mock khi mục tiêu là kiểm logic của unit.

Thường phù hợp để kiểm:
- business rule;
- phép tính;
- validation;
- state transition;
- decision table;
- boundary condition;
- xử lý lỗi xác định;
- invariant có thể kiểm từ input/output.

Ưu điểm:
- chạy nhanh;
- lỗi thường dễ định vị;
- dữ liệu đầu vào có thể kiểm soát;
- dễ chạy thường xuyên;
- chi phí môi trường thấp.

Giới hạn:
- không chứng minh database thật thực thi query đúng;
- không chứng minh message broker giao nhận đúng;
- không chứng minh HTTP serialization hoặc cấu hình deployment đúng;
- test double có thể lệch behavior dependency thật;
- test quá gắn với private implementation có thể cản trở refactor.

Ví dụ: kiểm hàm tính phí giao hàng với input 499.999, 500.000 và 500.001 VND. Unit test xác minh rule tại ranh giới; nó không xác minh transaction ghi order và payment vào database.

### 2.2. Integration test

Integration test kiểm sự phối hợp giữa hai hay nhiều thành phần, hoặc kiểm một component với công nghệ/dependency thật tại boundary đã chọn.

Ví dụ:
- repository với database thật;
- producer và consumer với broker;
- HTTP adapter với server giả lập theo contract;
- service với cache;
- serialization/deserialization;
- transaction và rollback;
- mapping lỗi từ provider;
- authentication middleware với identity provider test.

Integration test có thể dùng một số thành phần thật và thay thế các thành phần khác. Cần nói rõ dependency nào thật, dependency nào là test double.

Ưu điểm:
- phát hiện lỗi ở ranh giới;
- kiểm semantics của database, protocol, queue hoặc framework;
- xác minh transaction, mapping và serialization thực tế;
- có thể kiểm nhiều failure mode mà unit test không nhìn thấy.

Giới hạn:
- chậm và tốn tài nguyên hơn unit test;
- cần setup, fixture và cleanup;
- dễ bị ảnh hưởng bởi môi trường;
- failure có thể liên quan nhiều thành phần;
- nếu dùng quá nhiều dependency thật, chẩn đoán có thể khó.

Ví dụ: kiểm repository với PostgreSQL thật để xác minh unique constraint ngăn hai booking cùng chiếm một slot. Mock repository trong unit test không thể chứng minh database constraint đang hoạt động.

### 2.3. End-to-end test (E2E)

E2E test kiểm một hành trình hoặc luồng nghiệp vụ xuyên qua nhiều thành phần từ điểm vào gần với người dùng hoặc hệ thống gọi đến kết quả cuối. Tùy kiến trúc, test có thể đi qua UI, API gateway, service, database và dependency tích hợp.

Thường phù hợp để kiểm:
- luồng người dùng quan trọng;
- các thành phần đã được triển khai cùng nhau;
- wiring, routing và cấu hình;
- hành vi xuyên ranh giới;
- kết quả cuối và side effect của một workflow.

Ưu điểm:
- bằng chứng gần với cách hệ thống được sử dụng;
- có thể phát hiện lỗi wiring và cấu hình;
- xác minh hành trình nghiệp vụ tổng thể;
- dễ liên hệ với acceptance criteria.

Giới hạn:
- thường chậm nhất;
- nhiều dependency và trạng thái có thể gây nhiễu;
- failure khó định vị;
- dữ liệu và tài khoản cần quản lý;
- dễ flaky do timing, UI hoặc mạng;
- chi phí bảo trì cao nếu kiểm quá nhiều chi tiết.

Ví dụ: tạo đơn hàng từ giao diện, thanh toán qua sandbox, nhận xác nhận và kiểm order ở trạng thái paid. E2E test chứng minh hành trình tích hợp trong môi trường đó; nó không thay thế hàng loạt unit test cho mọi công thức giảm giá.

### 2.4. Contract test là bằng chứng tại ranh giới

Contract test thường kiểm sự tuân thủ của provider và consumer đối với một contract đã thống nhất. Nó có thể bổ sung cho unit, integration và E2E:
- consumer kỳ vọng request/response nào;
- provider hỗ trợ schema và semantics nào;
- event có field, version và compatibility ra sao.

Trong hệ thống service độc lập, contract test có thể phát hiện incompatibility nhanh hơn một E2E test rộng. Tuy nhiên, contract test không chứng minh toàn bộ deployment hoặc workflow end-to-end.

## 3. Vì sao không có tỷ lệ cố định cho mọi kiến trúc?

Tỷ lệ phù hợp phụ thuộc vào nơi behavior được quyết định, nơi failure có thể xuất hiện và cách tạo bằng chứng đáng tin.

### 3.1. Kiến trúc và ranh giới thành phần

Một monolith có thể có nhiều domain module gọi nhau trong cùng process. Một hệ thống microservices có nhiều network boundary, schema, retry, timeout và version độc lập. Một ứng dụng nhúng có boundary giữa firmware, sensor và phần cứng.

Nếu áp cùng tỷ lệ:
- monolith có thể tạo quá nhiều E2E qua cùng một deployment trong khi domain rule có thể kiểm nhanh ở unit;
- microservices có thể thiếu contract và integration test nếu chỉ tăng unit test;
- hệ thống embedded có thể bỏ sót hardware behavior nếu chỉ kiểm code trên máy phát triển.

Cần xác định ranh giới kiến trúc thực tế thay vì chỉ đếm package hoặc repository.

### 3.2. Failure mode khác nhau

Failure mode là cách hệ thống có thể hỏng hoặc vi phạm yêu cầu. Ví dụ:
- sai điều kiện ở ngưỡng;
- transaction không rollback;
- schema không tương thích;
- message bị xử lý hai lần;
- request timeout sau commit;
- cache trả dữ liệu cũ;
- race condition khi hai request đồng thời;
- thiết bị đọc sensor sai;
- model dự đoán lệch theo một nhóm dữ liệu.

Mỗi failure mode cần loại bằng chứng phù hợp. Unit test tốt cho điều kiện và thuật toán; integration test tốt cho transaction và protocol; E2E tốt cho workflow và wiring. Một failure mode có thể cần nhiều tầng bổ sung nhau.

### 3.3. Feedback latency và thời điểm cần biết kết quả

Một test chạy càng xa khỏi developer feedback loop thì chi phí phát hiện và sửa lỗi có thể tăng:
- unit test thường chạy trên mỗi thay đổi;
- integration test có thể chạy theo component hoặc pull request;
- E2E suite rộng có thể chạy trên môi trường staging hoặc theo lịch;
- performance, resilience và hardware test có thể cần môi trường chuyên biệt.

Không phải mọi test đều phải chạy trên mọi commit. Nhưng test cho failure mode nghiêm trọng cần được chạy trước điểm quyết định release phù hợp.

### 3.4. Chi phí thực thi và bảo trì

Chi phí không chỉ là thời gian chạy. Cần tính:
- tạo môi trường;
- seed/reset dữ liệu;
- license và runner;
- quản lý secret;
- triage failure;
- flaky test;
- nâng cấp browser/driver;
- sửa test khi UI/API đổi;
- người sở hữu và năng lực vận hành.

Nếu tăng E2E test để đạt một tỷ lệ mục tiêu, runtime và maintenance có thể tăng nhanh mà không tăng tương ứng bằng chứng mới.

### 3.5. Dữ liệu và trạng thái

Test level khác nhau có khả năng tạo và cô lập state khác nhau:
- unit test thường tạo input trong bộ nhớ;
- integration test cần database, queue hoặc filesystem;
- E2E test có thể tạo user, order, payment và notification.

Nếu test data khó tái tạo, có shared state hoặc cleanup không an toàn, integration/E2E suite có thể trở nên flaky. Ngược lại, nếu failure nằm ở semantics của transaction hoặc constraint, chỉ dùng fake data trong unit test sẽ không đủ.

### 3.6. Dependency boundary và mức độ kiểm soát

Một dependency có thể:
- nằm trong cùng process;
- là database được nhóm sở hữu;
- là service nội bộ do nhóm khác quản lý;
- là provider bên ngoài;
- là thiết bị hoặc phần cứng;
- là hệ thống legacy không thể thay đổi.

Mức độ kiểm soát ảnh hưởng cách test:
- boundary ổn định và có contract: contract test;
- semantics công nghệ quan trọng: integration với dependency thật;
- dependency khó kiểm soát hoặc tốn kém: test double cho logic, cộng một số test tích hợp thật;
- hành vi vật lý: hardware-in-the-loop hoặc field test có kiểm soát.

### 3.7. Rủi ro và hậu quả

Một defect ở giao diện hiển thị ít quan trọng có thể khác rất xa defect gây:
- mất tiền;
- truy cập trái phép;
- hỏng dữ liệu;
- bỏ lỡ cảnh báo an toàn;
- mất event;
- ngừng dịch vụ;
- vi phạm yêu cầu pháp lý.

Phân bổ test nên phản ánh likelihood, impact, exposure và khả năng phát hiện. Đây là cách ưu tiên tương đối, không phải công thức xác suất chính xác.

## 4. Chọn test level theo failure mode

Thay vì bắt đầu bằng “cần bao nhiêu phần trăm unit test?”, hãy bắt đầu bằng “hệ thống có thể hỏng như thế nào và test nào phát hiện được?”.

| Failure mode | Unit test | Integration/contract test | E2E/system test |
|---|---|---|---|
| Sai công thức hoặc điều kiện biên | Rất phù hợp | Bổ sung khi cần xác minh mapping | Chỉ một vài hành trình nếu rule ảnh hưởng workflow |
| Sai validation/schema | Kiểm rule | Kiểm serialization và contract | Kiểm một số request thực tế |
| Transaction không atomic | Kiểm policy ở unit | Rất phù hợp với database thật | Có thể kiểm hành trình giao dịch quan trọng |
| Message bị duplicate/mất | Kiểm logic handler | Kiểm broker, ack, retry, idempotency | Kiểm workflow cuối nếu cần |
| Service incompatibility | Kiểm mapping nội bộ | Contract test phù hợp | E2E bổ sung khi cần kiểm wiring |
| Sai quyền truy cập | Kiểm policy | Kiểm middleware/identity integration | Kiểm luồng người dùng quan trọng |
| Race condition | Kiểm logic đồng bộ đơn giản | Concurrency test với dependency thật | Có thể cần system/load test |
| Cấu hình deployment sai | Ít khả năng phát hiện | Kiểm component/config | Rất phù hợp với smoke E2E |
| Sensor/driver sai | Kiểm thuật toán với input mô phỏng | Hardware-in-the-loop | Kiểm hành trình thiết bị |
| Model/data drift | Unit cho transform/rule | Data pipeline và schema integration | End-to-end data product, kèm model evaluation |

Một failure mode có thể được kiểm ở nhiều tầng, nhưng mỗi test phải bổ sung một loại bằng chứng khác nhau. Tránh tạo ba test giống nhau ở ba tầng mà không có mục tiêu riêng.

## 5. Ví dụ phân bổ theo từng kiểu hệ thống

Không có ví dụ nào dưới đây là tỷ lệ chuẩn. Chúng minh họa cách kiến trúc và failure mode làm thay đổi trọng tâm danh mục kiểm thử.

### 5.1. Monolith quản lý đơn hàng

<badge color="info">Ví dụ kiến trúc</badge>

<text color="secondary" size="sm">Một ứng dụng deploy cùng nhau, có domain module, database quan hệ và một số adapter ngoài.</text>

Trọng tâm:
- nhiều unit test cho pricing, discount, permission và state transition;
- integration test với database thật cho transaction, constraint và repository;
- contract test cho payment/email adapter;
- một tập E2E nhỏ cho tạo đơn, thanh toán, hủy và hoàn tiền.

Lý do:
- domain rule có thể kiểm nhanh trong process;
- database semantics cần công nghệ thật;
- một số failure chỉ xuất hiện khi các module được wiring;
- không cần lặp mọi biến thể discount qua browser.

Nếu monolith có nhiều logic nghiệp vụ và một database trung tâm, integration test có thể chiếm phần effort lớn hơn dự kiến vì transaction và persistence là rủi ro chính. Điều đó không làm unit test mất vai trò.

### 5.2. Microservices và event-driven system

<text color="secondary" size="sm">Nhiều service triển khai độc lập, giao tiếp qua HTTP và message broker.</text>

Trọng tâm:
- unit test cho domain logic từng service;
- contract test giữa consumer/provider và event schema;
- integration test cho broker, serialization, retry, dead-letter và idempotency;
- E2E chọn lọc cho các workflow xuyên service như đặt hàng đến giao hàng.

Lý do:
- version và deployment có thể lệch nhau;
- network timeout và retry là failure mode quan trọng;
- message có thể duplicate hoặc đến trễ;
- E2E rộng thường chậm và khó định vị service gây lỗi.

Một hệ thống microservices không nhất thiết cần tỷ lệ E2E cao. Contract và integration test tại boundary có thể tạo phản hồi nhanh và chỉ ra service không tương thích rõ hơn.

### 5.3. Fintech, ví điện tử hoặc ledger

<text color="secondary" size="sm">Hệ thống có giao dịch, số dư, đối soát, idempotency và yêu cầu audit.</text>

Trọng tâm:
- unit test dày cho quy tắc tiền, rounding, fee, limit và state transition;
- integration test với database thật cho transaction, isolation, unique constraint và rollback;
- integration test cho payment provider, webhook, retry và reconciliation;
- concurrency test để kiểm invariant;
- E2E cho một số hành trình nạp, chuyển, thanh toán và hoàn tiền.

Lý do:
- sai số tiền hoặc duplicate side effect có tác động lớn;
- mock không thể chứng minh transaction và constraint;
- test cần xác minh ledger invariant và audit trail;
- E2E cần thiết cho workflow nhưng không thể là bằng chứng duy nhất.

Ở đây, số lượng integration test có thể đáng kể do semantics của persistence và provider. Ưu tiên là độ tin cậy và đối soát, không phải đạt tỷ lệ giống ứng dụng CRUD.

### 5.4. IoT, firmware và hệ thống nhúng

<text color="secondary" size="sm">Phần mềm tương tác với sensor, actuator, firmware, giao thức và điều kiện vật lý.</text>

Trọng tâm:
- unit test cho thuật toán lọc tín hiệu, chuyển đổi đơn vị và state machine;
- integration test với driver, protocol stack và hardware simulator;
- hardware-in-the-loop để kiểm timing, electrical behavior hoặc sensor interaction;
- system/field test cho một số kịch bản môi trường thực tế.

Lý do:
- một số lỗi không xuất hiện trong simulator;
- timing, noise, resource constraint và firmware version có thể ảnh hưởng kết quả;
- E2E chỉ chạy trên máy chủ không đủ bằng chứng cho hành vi vật lý.

Tỷ lệ theo ba nhãn unit/integration/E2E có thể không phản ánh đủ danh mục vì hardware-in-the-loop và field validation là các lớp bằng chứng riêng.

### 5.5. Data platform và pipeline phân tích

<text color="secondary" size="sm">Dữ liệu đi qua ingestion, transformation, storage, warehouse và downstream consumer.</text>

Trọng tâm:
- unit test cho transformation, parsing, business calculation;
- integration test cho schema, database, object storage, orchestration và message;
- data quality test cho freshness, uniqueness, completeness, distribution và referential integrity;
- E2E cho một số pipeline từ nguồn đến dashboard hoặc API consumer.

Lý do:
- lỗi có thể là schema drift, duplicate, missing partition, late-arriving data hoặc sai aggregation;
- một unit test cho transformation không chứng minh pipeline chạy đúng với dữ liệu thực;
- E2E toàn bộ pipeline có thể tốn kém, nên cần test ở từng stage và một số luồng xuyên suốt.

Với data platform, coverage có thể được biểu diễn bằng dataset, rule chất lượng, partition và lineage chứ không chỉ số lượng unit/integration/E2E.

### 5.6. Ứng dụng frontend hoặc SaaS nhiều tương tác

<text color="secondary" size="sm">Frontend có state phức tạp, nhiều form, quyền, browser và API.</text>

Trọng tâm:
- unit/component test cho validation, reducer, state transition và formatting;
- integration test cho component với router, store, API client và accessibility behavior;
- contract/API test cho backend;
- E2E chọn lọc cho đăng nhập, onboarding, thanh toán, tạo và sửa dữ liệu quan trọng;
- exploratory và usability test cho trải nghiệm thực tế.

Lý do:
- nhiều UI E2E dễ bị ảnh hưởng bởi selector, timing và browser;
- component integration có thể kiểm tương tác UI nhanh hơn;
- một số hành vi chỉ được xác nhận trong browser thật;
- usability không thể được thay thế hoàn toàn bằng assertion.

### 5.7. Hệ thống legacy đang thay thế dần

<text color="secondary" size="sm">Một phần chức năng chạy trên nền tảng cũ, có interface chưa rõ và khó tạo test seam.</text>

Trọng tâm:
- characterization test để ghi nhận behavior hiện tại;
- integration test tại adapter và boundary với hệ thống cũ;
- contract test trước khi thay provider;
- E2E cho luồng nghiệp vụ có rủi ro cao;
- unit test cho phần logic mới đã được tách ra.

Lý do:
- không thể giả định mọi module đều dễ unit test;
- test ở boundary có thể tạo safety net trước refactor;
- cần phân bổ dần testability investment;
- E2E có thể là bằng chứng ban đầu khi chưa có seam, nhưng nên giảm phụ thuộc vào nó khi boundary rõ hơn.

## 6. Feedback latency: test ở tầng nào và chạy khi nào?

Một danh mục tốt không chỉ chọn đúng test level mà còn đặt test vào đúng thời điểm.

### 6.1. Vòng phản hồi nhanh

Các test nhanh, ổn định và có giá trị định vị cao thường phù hợp chạy:
- khi lưu hoặc commit;
- trong pull request;
- trước khi merge.

Ví dụ:
- unit test cho domain rule;
- static analysis;
- component test;
- contract test chọn lọc.

### 6.2. Vòng phản hồi tích hợp

Các test cần service, database, broker hoặc container có thể chạy:
- trong CI của component;
- sau khi build artifact;
- trên pull request có thay đổi boundary;
- theo lịch nếu chi phí cao nhưng vẫn cần feedback đều.

Ví dụ:
- repository integration;
- broker integration;
- database migration;
- provider contract verification.

### 6.3. Vòng phản hồi hệ thống

Các test rộng hoặc cần môi trường chuyên biệt có thể chạy:
- trên staging;
- nightly;
- trước release;
- sau deploy;
- theo lịch tải hoặc phần cứng.

Ví dụ:
- E2E critical journeys;
- resilience;
- load/performance;
- hardware-in-the-loop;
- end-to-end data pipeline.

Không nên trì hoãn một test critical đến sau release chỉ vì nó chậm. Hãy tối ưu, tạo test nhỏ hơn ở boundary hoặc thay đổi thời điểm kiểm để rủi ro được phát hiện trước quyết định release.

### 6.4. Phân tầng pipeline

~~~mermaid
flowchart TD
  A["Code change"] --> B["Fast feedback: unit and component"]
  B --> C["Boundary feedback: contract and integration"]
  C --> D["System feedback: selected E2E"]
  D --> E["Specialized evidence: performance, resilience, hardware, data"]
  B --> F["Failure? Diagnose near the changed boundary"]
  C --> F
  D --> F
  E --> F
~~~

Sơ đồ minh họa một cách tổ chức phổ biến. Không phải test nào cũng phải đi qua pipeline tuần tự này; một số test chuyên biệt có trigger và lịch riêng.

## 7. Dữ liệu và trạng thái ảnh hưởng đến phân bổ

### 7.1. Unit test thường dễ tạo input

Với unit test:
- tạo object hoặc value trực tiếp;
- kiểm boundary và tổ hợp;
- dùng fake clock/random khi phù hợp;
- không cần reset database.

Nhưng unit test không xác minh data persistence, transaction hoặc schema thật.

### 7.2. Integration test cần dữ liệu có quyền sở hữu rõ

Với database, broker hoặc filesystem:
- fixture phải có namespace;
- test có thể chạy song song;
- cleanup chỉ xóa dữ liệu của test;
- migration/schema version phải rõ;
- transaction rollback không được che behavior commit thực tế.

Một integration test dùng database thật nhưng chia sẻ record với test khác có thể không đáng tin hơn một unit test.

### 7.3. E2E cần quản lý lifecycle dữ liệu

E2E có thể tạo:
- account;
- order;
- payment;
- booking;
- notification;
- file;
- event.

Cần xác định:
- dữ liệu tạo trước hay trong test;
- ai sở hữu dữ liệu;
- reset bằng cách nào;
- side effect ngoài có bị gửi thật không;
- dữ liệu có thể tái sử dụng an toàn không;
- test có thể chạy song song không.

Nếu cleanup khó hoặc side effect không thể đảo ngược, E2E test phải có sandbox, test account và giới hạn rõ.

### 7.4. Trạng thái bất đồng bộ

Với queue và event:
- test phải chờ condition theo deadline;
- không dựa vào sleep cố định;
- correlation ID phải liên kết producer và consumer;
- kiểm trạng thái cuối và duplicate side effect;
- xác định consistency window theo contract.

Những điều này thường làm integration test và contract test trở nên quan trọng hơn, trong khi E2E vẫn cần một số trường hợp để xác minh workflow tổng thể.

## 8. Chi phí và độ ổn định của từng test level

| Tiêu chí | Unit | Integration | E2E |
|---|---|---|---|
| Phạm vi | Một đơn vị logic | Một hoặc nhiều boundary | Workflow xuyên hệ thống |
| Tốc độ thường gặp | Nhanh | Trung bình | Chậm hơn |
| Dependency thật | Ít | Có chọn lọc | Thường nhiều |
| Setup dữ liệu | Thường nhẹ | Trung bình đến cao | Thường cao |
| Khả năng định vị failure | Thường tốt | Phụ thuộc số boundary | Có thể khó |
| Rủi ro flaky | Timing/random/shared state | Environment/dependency/data | Timing, environment, state và nhiều dependency |
| Chi phí bảo trì | Thấp nếu test theo behavior | Trung bình | Có thể cao |
| Bằng chứng mạnh | Logic cục bộ | Semantics của boundary | Workflow tổng thể |
| Điều không chứng minh được | Tích hợp thật | Toàn bộ hành trình production-like | Mọi tổ hợp logic và mọi failure mode |

Đây là xu hướng thường gặp, không phải định luật. Một unit test phụ thuộc global state có thể flaky; một E2E test API ổn định với dữ liệu cô lập có thể rất đáng tin. Chất lượng thiết kế test và môi trường quan trọng hơn tên gọi.

## 9. Phương pháp thực tế để phân bổ danh mục kiểm thử

Có thể dùng quy trình sau thay cho việc chọn một tỷ lệ trước rồi cố lấp đầy.

### Bước 1: Liệt kê capability và hành vi quan trọng

Chia hệ thống thành các capability hoặc workflow:
- đăng nhập và phân quyền;
- tạo/cập nhật dữ liệu;
- tính phí;
- giao dịch;
- đồng bộ event;
- báo cáo;
- tích hợp thiết bị;
- phục hồi khi dependency lỗi.

Mỗi capability cần có expected result và owner nghiệp vụ/kỹ thuật phù hợp.

### Bước 2: Xác định failure mode

Với từng hành vi, hỏi:
- điều kiện nào có thể làm sai?
- hậu quả là gì?
- xảy ra ở logic, database, network, queue, UI hay thiết bị?
- có thể gây mất dữ liệu, duplicate, security issue hay downtime không?
- failure có thể xuất hiện dưới concurrency hoặc tải không?

Ghi failure mode cụ thể thay vì nhãn chung “regression”.

### Bước 3: Đánh giá rủi ro

Một cách ưu tiên định tính:
- **Impact:** hậu quả nếu failure xảy ra;
- **Likelihood/exposure:** khả năng hoặc mức tiếp xúc với điều kiện gây lỗi;
- **Detectability:** khả năng phát hiện trước khi ảnh hưởng người dùng.

Có thể dùng thang thấp/trung bình/cao để xếp ưu tiên. Nếu dùng điểm số, cần ghi cách chấm và không xem điểm đó là xác suất chính xác.

Ví dụ:
- mất tiền hoặc lộ dữ liệu: impact cao;
- tính phí sai ở ngưỡng thường xuyên: exposure cao;
- lỗi chỉ xuất hiện trong concurrency hiếm và không có telemetry: detectability thấp.

### Bước 4: Chọn tầng thấp nhất có thể phát hiện failure mode

Một nguyên tắc hữu ích:
- logic có thể biểu diễn bằng input/output: ưu tiên unit;
- semantics của database, broker, protocol hoặc adapter: integration;
- tương thích giữa consumer/provider: contract;
- wiring và workflow xuyên hệ thống: E2E;
- hành vi vật lý hoặc tải đặc biệt: specialized system test.

“Tầng thấp nhất” không có nghĩa luôn phải dùng unit test. Nếu failure mode nằm ở transaction của database, unit test với mock không thể cung cấp bằng chứng cần thiết.

### Bước 5: Bổ sung bằng chứng cho boundary và side effect

Kiểm:
- request/response;
- schema/version;
- transaction;
- event publish/consume;
- retry/idempotency;
- persistence;
- authorization;
- external side effect.

Dùng test double để kiểm logic cô lập, nhưng giữ integration test với dependency thật tại nơi semantics của dependency là một phần rủi ro.

### Bước 6: Chọn E2E cho hành trình có giá trị cao

Chọn một số workflow:
- đại diện cho hành vi người dùng quan trọng;
- xuyên qua các boundary cần kiểm;
- có thể tạo và dọn dữ liệu an toàn;
- có kết quả cuối quan sát được;
- chạy đủ nhanh và ổn định cho quyết định release.

Không nhân bản mọi tổ hợp unit/API test lên UI E2E.

### Bước 7: Đặt test vào feedback loop phù hợp

Phân nhóm:
- fast: mỗi commit/PR;
- boundary: CI component hoặc PR có thay đổi liên quan;
- system: staging/nightly/pre-release;
- specialized: lịch hoặc trigger riêng.

Đặt timeout, parallelism và runner budget theo mục tiêu. Test quan trọng cần chạy trước khi release được phê duyệt.

### Bước 8: Kiểm tra khoảng trống và trùng lặp

Dùng ma trận failure mode × test level:
- failure mode quan trọng chưa có test nào phát hiện;
- test nhiều tầng nhưng cùng một oracle và cùng một blind spot;
- E2E test chỉ kiểm status mà không kiểm side effect;
- unit test mock toàn bộ boundary nhưng không có integration test;
- integration test dùng fake cho chính semantics cần xác minh.

### Bước 9: Đo và điều chỉnh

Theo dõi:
- first-attempt failure và flake rate;
- defect được phát hiện ở từng tầng;
- defect lọt qua;
- feedback latency;
- runtime;
- setup/maintenance hours;
- triage time;
- risk coverage;
- chi phí môi trường.

Điều chỉnh khi kiến trúc, tần suất deploy, failure history hoặc chi phí thay đổi. Phân bổ test là một quyết định sống, không phải tỷ lệ đặt một lần.

## 10. Ma trận phân bổ minh họa cho một luồng checkout

Giả sử hệ thống thương mại điện tử có:
- pricing policy;
- inventory database;
- payment provider;
- event broker;
- web frontend.

| Failure mode | Bằng chứng chính | Bằng chứng bổ sung | Lý do |
|---|---|---|---|
| Discount sai ở ngưỡng | Unit | API integration | Nhiều boundary cases, expected rõ |
| Inventory âm | Unit cho policy | Database integration với transaction/constraint | Cần kiểm invariant trong persistence |
| Payment timeout sau commit | Unit cho retry policy | Provider adapter/integration và E2E chọn lọc | Cần xác minh idempotency và side effect |
| Event bị duplicate | Unit cho handler | Broker integration | Cần kiểm ack, redelivery và deduplication |
| Frontend gửi sai payload | Component/API contract | Một E2E checkout | Kiểm mapping và workflow |
| Gateway route sai | Deployment smoke/E2E | Contract giữa service | Cần kiểm cấu hình triển khai |
| Hai người cùng mua sản phẩm cuối | Unit cho rule | Concurrency integration | Race và transaction cần môi trường thật |
| Email xác nhận gửi chậm | Unit cho policy | Integration/async test | Kiểm queue, deadline và provider behavior |

Danh mục này có thể chứa nhiều unit test cho biến thể rule, nhiều integration test cho database/broker/provider và chỉ một số E2E cho checkout. Đây là kết quả của failure mode và ranh giới, không phải mục tiêu phần trăm.

## 11. Đọc một số tỷ lệ minh họa mà không biến chúng thành chuẩn

Giả sử một nhóm báo cáo:
- 120 unit test;
- 35 integration test;
- 8 E2E test.

Tỷ lệ theo số lượng là khoảng 73,6% / 21,5% / 4,9%. Nhưng nếu:
- unit suite chạy trong 20 giây;
- integration suite chạy trong 6 phút;
- E2E suite chạy trong 18 phút;

thì tỷ lệ runtime rất khác. Nếu một E2E test tạo 5 side effect và cần 20 phút điều tra khi fail, chi phí effort cũng khác nữa.

Một nhóm khác có:
- 80 unit;
- 80 integration;
- 20 E2E;

không tự động kém hơn. Nếu hệ thống có nhiều transaction, queue và contract boundary, danh mục đó có thể hợp lý.

Khi xem tỷ lệ, cần hỏi:
1. Mẫu số là gì?
2. Test nào đang kiểm failure mode quan trọng?
3. Có blind spot nào ở dependency boundary?
4. Runtime và feedback latency có chấp nhận được?
5. Flaky test và triage cost ra sao?
6. Có test trùng lặp hoặc assertion yếu không?
7. Tỷ lệ thay đổi vì sản phẩm thay đổi hay vì mục tiêu quota?

Không dùng số test để xếp hạng chất lượng giữa các hệ thống có kiến trúc và phạm vi khác nhau.

## 12. Các anti-pattern khi áp dụng tỷ lệ cố định

### 12.1. Chạy theo kim tự tháp như quota

Nhóm cố đạt 80% unit test bằng cách viết test cho getter, setter hoặc chi tiết nội bộ ít rủi ro. Trong khi đó, transaction và event integration không được kiểm.

Cách sửa: dùng risk map để ưu tiên behavior và boundary; xem test count chỉ là thông tin mô tả.

### 12.2. Cấm E2E vì E2E chậm

Một số nhóm giảm E2E về zero để giữ pipeline nhanh. Họ có thể bỏ lỡ lỗi routing, authentication, configuration hoặc workflow xuyên service.

Cách sửa: giữ một tập E2E nhỏ, có mục tiêu và owner; tối ưu test setup, dữ liệu và observability.

### 12.3. Tăng E2E để bù thiếu unit test

Nếu mọi biến thể rule đều chạy qua browser, suite sẽ chậm và khó chẩn đoán.

Cách sửa: đưa logic có thể cô lập xuống unit/component; dùng E2E cho hành trình tích hợp.

### 12.4. Dùng mock cho tất cả dependency

Test có thể pass dù SQL, transaction, serialization hoặc broker behavior sai.

Cách sửa: giữ integration test với dependency thật cho semantics quan trọng; dùng doubles cho phần ngoài phạm vi của test.

### 12.5. Tăng integration test nhưng không cô lập dữ liệu

Test dùng chung database record, queue hoặc account có thể fail ngẫu nhiên và khó chạy song song.

Cách sửa: namespace theo run/worker, fixture độc lập, cleanup theo owner và giữ test có thể chạy riêng.

### 12.6. Đo coverage bằng số lượng test

Một test có thể kiểm một assertion yếu, trong khi một test khác xác minh nhiều invariant quan trọng. Đếm chúng như nhau không phản ánh giá trị.

Cách sửa: liên kết test với behavior, failure mode, expected và evidence.

### 12.7. Dùng E2E pass để kết luận mọi tầng đều đúng

Một workflow thành công không chứng minh mọi boundary và mọi biến thể logic đều đúng. Một test có thể đi qua một đường dữ liệu trong khi nhiều trường hợp biên chưa được kiểm.

Cách sửa: phối hợp các tầng để có bằng chứng bổ sung, không thay thế nhau.

## 13. Chỉ số đánh giá danh mục kiểm thử

Để đánh giá phân bổ, nên kết hợp nhiều chỉ số.

| Chỉ số | Câu hỏi trả lời | Lưu ý |
|---|---|---|
| Risk coverage | Rủi ro quan trọng nào có bằng chứng? | Cần định nghĩa risk inventory |
| Defect detection by level | Tầng nào phát hiện loại defect nào? | Không dùng để đổ lỗi cho một tầng |
| Escaped defects | Defect nào lọt qua test? | Phân tích failure mode và blind spot |
| Feedback latency | Mất bao lâu để biết thay đổi có vấn đề? | Đo theo pipeline stage |
| Suite duration | Suite hoàn tất trong bao lâu? | Theo dõi percentile và biến động |
| Flake rate | Test có ổn định không? | Phân loại product defect riêng |
| Triage time | Mất bao lâu để xác định nguyên nhân? | Gắn với observability |
| Maintenance effort | Công bảo trì theo kỳ? | So sánh với giá trị bằng chứng |
| Data/environment cost | Tạo và duy trì test state tốn bao nhiêu? | Đặc biệt quan trọng ở integration/E2E |
| Boundary coverage | Dependency boundary nào đã được xác minh? | Contract và integration bổ sung nhau |

### 13.1. Risk coverage không phải tỷ lệ số test

Có thể tạo bảng:
- risk ID;
- impact/likelihood;
- failure mode;
- test level;
- test ID;
- expected/invariant;
- evidence;
- owner;
- trạng thái.

Một risk quan trọng được coi là có bằng chứng khi test thực sự có khả năng phát hiện failure mode đó, chạy ở thời điểm phù hợp và kết quả có thể chẩn đoán. Chỉ gắn link đến một test chung chung không đủ.

### 13.2. Theo dõi defect lọt qua

Khi defect lọt đến production:
- failure mode có nằm trong risk inventory?
- test hiện có ở tầng nào?
- vì sao test không phát hiện?
- thiếu input, boundary, dependency thật hay E2E journey?
- expected result có sai?
- test có bị disable hoặc không chạy ở pipeline?
- cần thêm test mới ở tầng nào để phát hiện nhanh và tin cậy?

Không phải mọi escaped defect đều cần thêm E2E. Nhiều lỗi nên được ngăn bằng unit hoặc integration test cụ thể.

## 14. Bài thực hành: phân bổ danh mục cho một nền tảng đặt lịch

### Bối cảnh

Một nền tảng đặt lịch có:
- web frontend;
- Booking API;
- PostgreSQL;
- payment provider;
- message broker;
- notification worker;
- lịch hẹn có timezone;
- hai người dùng có thể tranh cùng một slot;
- provider có thể timeout sau khi đã xử lý thanh toán.

Nhóm đang dùng một mục tiêu cứng: 80% unit, 15% integration, 5% E2E. Kết quả:
- unit suite chạy nhanh;
- integration suite chỉ mock database và broker;
- E2E test chỉ kiểm trang đặt lịch hiển thị thành công;
- production từng có hai booking cùng slot và duplicate payment sau retry.

### 14.1. Nhiệm vụ

1. Chỉ ra vì sao tỷ lệ hiện tại không đảm bảo risk coverage.
2. Liệt kê failure mode của booking, payment, timezone và notification.
3. Chọn test level chính cho từng failure mode.
4. Xác định boundary nào cần dependency thật.
5. Chọn E2E journey cần giữ.
6. Đề xuất cách cô lập test data và xử lý async.
7. Đề xuất pipeline stage cho từng nhóm test.
8. Nêu chỉ số dùng để xem lại danh mục sau vài release.

### 14.2. Gợi ý đáp án

| Failure mode | Test level đề xuất | Bằng chứng cần có |
|---|---|---|
| Booking policy sai tại thời điểm biên | Unit | Fake clock, before/at/after expiry |
| Hai người đặt cùng slot | Integration/concurrency | PostgreSQL thật, transaction và unique constraint |
| Payment timeout sau commit | Unit + provider integration | Retry policy, cùng idempotency key, một logical charge |
| Broker redelivery | Broker integration | Duplicate message, ack, idempotent consumer |
| Timezone conversion sai | Unit + integration | Zone database, DST nếu hỗ trợ, storage/serialization |
| Payload frontend sai | Component/contract | Request schema và validation |
| Luồng đặt lịch hoàn chỉnh | E2E | Một journey tạo, thanh toán và xác nhận |
| Notification chậm | Async integration | Correlation ID, deadline và trạng thái cuối |

Tỷ lệ mới không nên được quyết định trước. Sau khi xác định test cần thiết, nhóm mới biết số lượng, runtime và effort tương ứng. Có thể số integration test tăng đáng kể vì database, broker và provider là boundary có rủi ro.

### 14.3. Đề xuất pipeline

- Pull request: unit/domain, component và contract test nhanh.
- CI tích hợp: PostgreSQL, broker và provider adapter integration.
- Staging/nightly: E2E critical journey, async workflow và concurrency suite chọn lọc.
- Trước release: kiểm tra risk inventory, test bị quarantine, defect history và kết quả pipeline.
- Theo lịch: performance/resilience và kiểm thử môi trường phụ thuộc.

### Câu hỏi tự kiểm tra

1. Vì sao không có một tỷ lệ unit/integration/E2E phù hợp mọi hệ thống?
2. Tỷ lệ theo số test khác tỷ lệ runtime như thế nào?
3. Unit test chứng minh điều gì và không chứng minh điều gì?
4. Khi nào cần integration test với database hoặc broker thật?
5. E2E test nên tập trung vào loại failure mode nào?
6. Vì sao microservices cần contract test?
7. Vì sao fintech thường cần bằng chứng transaction và idempotency?
8. IoT/embedded có những lớp test nào ngoài unit và E2E?
9. Data platform cần thêm loại kiểm tra nào?
10. Vì sao không nên mock mọi dependency?
11. Dữ liệu và state ảnh hưởng độ ổn định thế nào?
12. Làm sao chọn test level thấp nhất vẫn phát hiện được failure mode?
13. Feedback latency ảnh hưởng lịch chạy ra sao?
14. Risk coverage khác test count như thế nào?
15. Khi defect lọt production, làm sao quyết định thêm test ở tầng nào?

**Định hướng trả lời:** (1) Vì kiến trúc, failure mode, dependency, rủi ro và chi phí khác nhau. (2) Runtime tính trọng số thời gian; test count coi mỗi test như nhau. (3) Unit kiểm logic cô lập, không chứng minh semantics dependency thật. (4) Khi transaction, constraint, serialization, broker hoặc protocol là một phần rủi ro. (5) Workflow xuyên boundary, wiring và cấu hình quan trọng. (6) Service deploy độc lập có thể lệch schema/version. (7) Vì duplicate, lost update và commit/rollback có hậu quả cao. (8) Simulator, hardware-in-the-loop, protocol và field test. (9) Data quality, schema, freshness, completeness, distribution và lineage. (10) Vì mock không xác minh semantics thật. (11) Shared state và cleanup gây nhiễu; dữ liệu thật có thể cần để kiểm constraint. (12) Chọn tầng rẻ nhất có thể quan sát đúng failure mode; bổ sung tầng khác nếu cần. (13) Test nhanh chạy thường xuyên; test chuyên biệt chạy ở pipeline stage phù hợp nhưng trước quyết định release cần thiết. (14) Risk coverage đo failure mode có bằng chứng, không đo số script. (15) Truy ngược failure mode, boundary và nguyên nhân để chọn unit, integration, contract, E2E hoặc test chuyên biệt.

## 15. Checklist xây dựng và xem lại phân bổ

**Hiểu hệ thống và rủi ro**
- [ ] Capability và workflow quan trọng đã được liệt kê?
- [ ] Kiến trúc và dependency boundary đã được vẽ?
- [ ] Failure mode và invariant quan trọng đã rõ?
- [ ] Impact, likelihood/exposure và detectability đã được xem xét?
- [ ] Dữ liệu, state và side effect có được xác định?

**Chọn test level**
- [ ] Unit test kiểm logic và boundary cases có expected rõ?
- [ ] Integration test dùng dependency thật tại nơi semantics quan trọng?
- [ ] Contract test bảo vệ interface giữa các thành phần độc lập?
- [ ] E2E test tập trung vào workflow quan trọng và wiring?
- [ ] Test chuyên biệt như concurrency, performance, hardware hoặc data quality đã được cân nhắc?
- [ ] Mỗi test có mục tiêu và bằng chứng riêng, tránh trùng lặp?

**Vận hành và feedback**
- [ ] Test được đặt vào pipeline stage phù hợp?
- [ ] Feedback latency và suite duration có thể chấp nhận?
- [ ] Fixture, namespace, cleanup và parallel execution an toàn?
- [ ] Failure có log, trace và owner để chẩn đoán?
- [ ] Flaky test và quarantine được theo dõi?
- [ ] Chi phí runner, môi trường và bảo trì được đo?

**Đánh giá phân bổ**
- [ ] Tỷ lệ được báo theo mẫu số rõ ràng?
- [ ] Risk coverage được xem cùng test count?
- [ ] Defect lọt production được truy ngược về failure mode?
- [ ] Các test quan trọng có được chạy trước quyết định release?
- [ ] Phân bổ được xem lại khi kiến trúc, rủi ro hoặc tần suất deploy thay đổi?
- [ ] Không dùng một tỷ lệ cố định làm quota cho mọi nhóm?

---

**Ghi nhớ:** Unit, integration và E2E cung cấp các loại bằng chứng khác nhau. Không có một tỷ lệ cố định phù hợp cho mọi hệ thống vì kiến trúc, failure mode, dependency boundary, dữ liệu, trạng thái, rủi ro, feedback latency và chi phí vòng đời khác nhau. Hãy bắt đầu từ hành vi và failure mode quan trọng, chọn tầng thấp nhất có thể phát hiện chúng, bổ sung integration/contract tại boundary cần semantics thật và giữ E2E cho workflow có giá trị cao. Đo risk coverage, defect detection, runtime, flake rate, triage và maintenance thay vì chạy theo số lượng. **Một danh mục cân bằng là danh mục phát hiện được rủi ro quan trọng với phản hồi đủ nhanh, bằng chứng đủ rõ và chi phí có thể duy trì trong chính kiến trúc của hệ thống đó.**
