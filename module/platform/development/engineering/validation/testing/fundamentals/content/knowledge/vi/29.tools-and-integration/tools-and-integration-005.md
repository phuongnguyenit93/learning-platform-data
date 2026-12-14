# Tích hợp phép kiểm thử vào phản hồi khi thay đổi mã nguồn

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) mô tả vòng phản hồi kiểm thử từ lúc sửa mã trên máy cá nhân đến khi thay đổi được chấp nhận để phát hành; (2) chọn phép kiểm tra phù hợp cho local edit loop, pre-commit, pull request, CI tích hợp, staging và release; (3) phân biệt smoke test với unit, integration và end-to-end test; (4) thiết kế affected-test selection dựa trên dependency và test mapping nhưng vẫn có cơ chế fallback an toàn; (5) dùng cache và parallelism để rút ngắn pipeline mà không làm sai lệch kết quả; (6) xử lý flaky test mà không che failure đầu tiên; (7) đo feedback latency và xác định điểm nghẽn; (8) xây dựng release gate dựa trên rủi ro, chất lượng bằng chứng và trạng thái các kiểm tra bắt buộc; và (9) đọc, thiết kế và cải thiện một pipeline thực tế.

Bài thuộc chương **Công cụ và tích hợp** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào việc đưa kiểm thử vào đúng thời điểm khi mã nguồn thay đổi để nhóm nhận được bằng chứng nhanh, đủ tin cậy và có thể hành động trước khi lỗi đi xa hơn.

## 1. Phản hồi kiểm thử là một phần của vòng phát triển

Khi developer sửa một dòng code, thay đổi đó có thể ảnh hưởng đến function hoặc module đang chỉnh, package phụ thuộc, API hoặc event contract, database schema, service tích hợp, workflow người dùng, cấu hình build và deployment.

Nếu chỉ kiểm thử ở cuối chu kỳ, defect có thể tích lũy qua nhiều commit. Khi đó, nhóm khó xác định thay đổi nào gây lỗi và chi phí điều tra tăng.

**Fast feedback** là cách tổ chức kiểm tra để cung cấp kết quả sớm sau một thay đổi, với phạm vi phù hợp và thông tin đủ rõ để người sửa biết bước tiếp theo. Fast feedback không có nghĩa mọi test phải chạy ngay lập tức hoặc bỏ qua các kiểm tra chậm. Nó có nghĩa là sắp xếp các bằng chứng theo thứ tự có ích: phát hiện lỗi rẻ và dễ định vị trước, sau đó mở rộng sang các boundary và workflow có chi phí cao hơn.

### 1.1. Một vòng phản hồi điển hình

~~~text
Sửa mã
  |
  v
Chạy test liên quan trên máy cá nhân
  |
  v
Pre-commit checks
  |
  v
Push branch / mở pull request
  |
  v
CI: static checks + build + unit + affected tests
  |
  v
CI tích hợp: contract + integration
  |
  v
Deploy môi trường kiểm thử
  |
  v
Smoke + selected E2E
  |
  v
Release gate / phê duyệt
~~~

Các bước có thể chạy song song nếu độc lập. Một số test có thể chạy ở pipeline riêng hoặc theo lịch. Sơ đồ là mô hình tham khảo; mỗi nhóm cần đặt kiểm tra theo kiến trúc, rủi ro và thời gian phản hồi mong muốn.

### 1.2. Tại sao phát hiện sớm có giá trị?

Một lỗi trong function tính discount có thể được phát hiện bằng unit test vài giây sau khi sửa. Nếu chỉ phát hiện sau khi deploy staging, nhóm có thể phải chờ build và deploy, tạo account và dữ liệu, điều tra log từ nhiều service, xác định commit gây lỗi, chạy lại workflow dài, sửa và chờ pipeline lần nữa.

Phát hiện sớm thường giúp giữ bối cảnh thay đổi trong đầu người viết, giảm phạm vi tìm kiếm và rút ngắn thời gian khắc phục.

Tuy nhiên, không phải lỗi nào cũng có thể phát hiện ở unit level. Một lỗi transaction, schema compatibility hoặc deployment wiring cần kiểm ở boundary phù hợp. Fast feedback phải có nhiều tầng, không chỉ một nhóm unit test nhanh.

## 2. Phân biệt thời điểm chạy với loại test

Một nguồn nhầm lẫn phổ biến là xem smoke, unit, integration và E2E như bốn cấp độ cùng loại. Thực tế, hai nhóm khái niệm này mô tả hai chiều khác nhau.

- **Unit / integration / E2E** mô tả phạm vi hoặc boundary được kiểm.
- **Smoke / regression / acceptance / performance** mô tả mục tiêu hoặc tính chất của tập kiểm tra.

Ví dụ:
- Smoke test có thể gọi một health endpoint qua API.
- Smoke test có thể là một E2E journey rất ngắn để xác minh người dùng đăng nhập được.
- Integration regression suite có thể kiểm repository và broker.
- Một E2E test cũng có thể là regression test nếu nó bảo vệ workflow đã tồn tại.

### 2.1. Unit test

Unit test kiểm logic trong phạm vi nhỏ, thường không cần khởi động hệ thống bên ngoài. Phù hợp chạy thường xuyên trong local loop và CI nhanh.

Ví dụ:
- điều kiện miễn phí vận chuyển;
- quyền truy cập;
- state transition;
- validation;
- xử lý input biên;
- phép tính và rounding.

Unit test thường chạy nhanh, dễ định vị failure và có dữ liệu kiểm soát. Nhưng nó không chứng minh database thật thực thi query đúng, message broker giao nhận đúng, HTTP serialization đúng hoặc cấu hình deployment đúng. Test double có thể lệch behavior dependency thật; test quá gắn với private implementation cũng có thể cản trở refactor.

### 2.2. Integration test

Integration test kiểm sự phối hợp giữa các thành phần hoặc semantics của dependency thật tại boundary.

Ví dụ:
- repository với database;
- transaction và rollback;
- serialization với broker;
- adapter HTTP;
- cache invalidation;
- schema migration;
- authentication middleware với identity provider test.

Nhóm có thể chạy các test này trong CI sau build, bằng container hoặc môi trường tích hợp được quản lý. Integration test phát hiện lỗi ở boundary nhưng thường chậm hơn, cần setup/cleanup và có thể bị ảnh hưởng bởi môi trường.

### 2.3. End-to-end test (E2E)

E2E test kiểm workflow xuyên nhiều boundary gần với cách hệ thống được sử dụng. Ví dụ: đăng nhập, tạo đơn, thanh toán sandbox, nhận xác nhận và kiểm trạng thái cuối.

E2E cung cấp bằng chứng về hành trình tổng thể, wiring và cấu hình triển khai. Tuy nhiên, nhiều dependency và trạng thái có thể làm failure khó định vị; dữ liệu và tài khoản cần quản lý; test dễ flaky do timing, UI hoặc mạng; chi phí bảo trì thường cao. Vì vậy, E2E nên được chọn lọc. Không nên lặp mọi tổ hợp business rule qua UI.

### 2.4. Smoke test

Smoke test là tập kiểm tra ngắn nhằm xác minh hệ thống hoặc một bản triển khai có đủ khả năng hoạt động ở mức cơ bản để tiếp tục kiểm thử hay không.

Ví dụ:
- service khởi động;
- health/readiness endpoint báo sẵn sàng;
- đăng nhập test account thành công;
- API đọc một resource mẫu;
- workflow quan trọng có thể bắt đầu và hoàn tất.

Smoke test không chứng minh toàn bộ chức năng đúng. Nó là bộ lọc sớm để phát hiện bản build hoặc môi trường hỏng nghiêm trọng.

### 2.5. Chọn test theo mục tiêu và thời điểm

| Loại bằng chứng | Thời điểm thường phù hợp | Mục tiêu |
|---|---|---|
| Format, lint, type check | Local, pre-commit, CI | Phát hiện lỗi cấu trúc và quy ước |
| Unit/component | Local, pre-commit, PR CI | Kiểm logic nhanh |
| Affected tests | PR CI | Tập trung vào vùng có khả năng bị ảnh hưởng |
| Contract | PR/CI boundary | Kiểm tương thích interface |
| Integration | CI tích hợp/nightly | Kiểm dependency và semantics thật |
| Smoke | Sau deploy hoặc khi môi trường sẵn sàng | Xác nhận hệ thống cơ bản hoạt động |
| Selected E2E | Staging/pre-release | Kiểm workflow quan trọng |
| Full regression | Nightly/pre-release hoặc lịch phù hợp | Tái kiểm phạm vi rộng |
| Performance/resilience | Môi trường chuyên biệt, trước release hoặc định kỳ | Kiểm tải và khả năng phục hồi |

Không phải mọi dự án đều cần tất cả các hàng. Chọn theo failure mode, rủi ro và khả năng vận hành.

## 3. Local edit loop: phản hồi ngay khi đang sửa mã

Local edit loop là vòng lặp ngắn giữa chỉnh sửa, chạy kiểm tra và đọc kết quả ngay trên máy developer.

Một vòng tốt thường gồm:
1. thay đổi một phạm vi nhỏ;
2. chạy formatter hoặc lint liên quan;
3. chạy test mục tiêu;
4. xem assertion và failure;
5. sửa nguyên nhân;
6. chạy lại test mục tiêu;
7. chạy nhóm test rộng hơn trước khi commit.

### 3.1. Chạy test gần với code đang sửa

Ví dụ developer thay đổi function calculateShippingFee. Thứ tự hợp lý:
- chạy unit test của function;
- chạy toàn bộ test package pricing;
- chạy type check/lint của package;
- nếu thay contract, chạy consumer/provider contract tests;
- trước khi push, chạy tập kiểm tra nhanh của repository.

Tránh chạy toàn bộ E2E suite sau mỗi lần sửa một function thuần. Điều đó kéo dài vòng lặp và làm giảm tần suất kiểm tra.

### 3.2. Lệnh test có phạm vi rõ

Ví dụ lệnh minh họa:

~~~bash
# Chạy một test file hoặc một test case
npm test -- pricing/shipping-fee.test.ts

# Chạy toàn bộ package liên quan
npm test -- pricing/

# Chạy type check và lint
npm run typecheck
npm run lint
~~~

Cú pháp phụ thuộc package manager và test runner. Nên chuẩn hóa script trong repository để developer không phải nhớ nhiều lệnh khác nhau.

### 3.3. Test selection local không được làm mất test bắt buộc

Chạy một test mục tiêu là tốt cho tốc độ, nhưng trước khi commit vẫn cần chạy một tập tối thiểu theo quy định của nhóm. Nếu thay đổi ảnh hưởng nhiều package hoặc dependency, chỉ chạy file test gần nhất có thể bỏ sót lỗi tích hợp.

### 3.4. Feedback phải có khả năng hành động

Một local test runner nên hiển thị:
- test nào fail;
- expected và actual;
- file/line hoặc stack trace;
- dữ liệu hoặc seed liên quan;
- thời gian chạy;
- cách chạy lại test riêng.

Một thông báo “suite failed” không đủ để rút ngắn vòng lặp. Nếu test cần môi trường hoặc secret, hướng dẫn setup phải rõ và có cách kiểm tra dependency readiness.

## 4. Pre-commit: kiểm tra nhanh trước khi tạo commit

Pre-commit hook chạy một số kiểm tra khi developer tạo commit. Mục tiêu là ngăn lỗi phổ biến đi vào lịch sử Git và cung cấp feedback nhanh tại máy cá nhân.

### 4.1. Nên đưa gì vào pre-commit?

Thường phù hợp:
- formatter;
- lint trên file thay đổi;
- kiểm tra whitespace hoặc conflict marker;
- type check nhỏ nếu đủ nhanh;
- unit test rất nhanh hoặc test liên quan;
- kiểm tra generated file hoặc schema format;
- secret scanning cục bộ nếu công cụ được cấu hình.

Không nên mặc định chạy toàn bộ integration/E2E suite trong pre-commit nếu chúng mất nhiều phút, cần môi trường nặng hoặc phụ thuộc mạng không ổn định.

### 4.2. Pre-commit không thay thế CI

Hook có thể bị bỏ qua bằng tùy chọn Git, không được cài ở máy mới, chạy với phiên bản tool khác CI hoặc không có credential/dependency như CI. Vì vậy, CI vẫn phải chạy các kiểm tra bắt buộc trên môi trường được kiểm soát. Pre-commit là vòng phản hồi sớm bổ sung.

### 4.3. Giữ hook ngắn và đáng tin

Nếu pre-commit mất quá lâu hoặc fail vì môi trường, developer có xu hướng bỏ qua hook. Hãy:
- chạy chỉ trên file liên quan;
- cache dependency phù hợp;
- thông báo lý do fail rõ;
- cho phép chạy lại;
- quản lý version tool;
- để kiểm tra nặng ở CI.

Không dùng hook để âm thầm thay đổi file không liên quan hoặc tạo commit ngoài ý muốn.

## 5. CI stages: mở rộng bằng chứng theo từng chặng

Continuous Integration (CI) tự động kiểm tra thay đổi sau khi code được push hoặc pull request được cập nhật. Một pipeline tốt chia thành các stage có mục tiêu và điều kiện chạy rõ.

### 5.1. Stage 1 – kiểm tra nguồn và static checks

Có thể gồm:
- checkout đúng commit;
- kiểm tra format/lint;
- type checking;
- static analysis;
- dependency/license/security scan theo policy;
- xác minh generated code hoặc schema.

Các kiểm tra này thường không cần deploy ứng dụng. Chúng phát hiện lỗi sớm và có thể chạy song song nếu độc lập.

### 5.2. Stage 2 – build

Build xác minh source compile, package resolve được, artifact tạo thành công, generated assets/schema hợp lệ và cấu hình build đúng.

Nên build một lần cho commit và dùng cùng artifact qua các stage sau khi có thể. Nếu mỗi stage build lại bằng cấu hình khác, kết quả có thể không đại diện cùng một binary.

### 5.3. Stage 3 – unit và component tests

Chạy test nhanh, ổn định và có thể song song:
- domain logic;
- validation;
- state transitions;
- component behavior;
- error mapping thuần;
- boundary cases.

Nếu unit suite lớn, chia theo package hoặc shard. Nhưng phải giữ báo cáo tổng hợp và bảo đảm tất cả shard bắt buộc đều hoàn tất.

### 5.4. Stage 4 – affected tests và contract tests

Affected-test selection chọn tập test có khả năng bị ảnh hưởng bởi thay đổi. Contract test xác minh tương thích giữa consumer/provider hoặc schema/event.

Ví dụ thay đổi DTO OrderCreated có thể ảnh hưởng:
- producer serializer;
- consumer parser;
- schema compatibility;
- event contract tests;
- một số integration tests của workflow.

Affected selection có thể tiết kiệm thời gian, nhưng cần cơ chế xử lý khi dependency graph không đầy đủ hoặc thay đổi rộng.

### 5.5. Stage 5 – integration tests

Khởi động dependency cần thiết:
- database;
- broker;
- cache;
- object storage emulator;
- service container;
- provider stub hoặc sandbox.

Chạy test cho transaction, serialization, protocol, adapter, migration và side effect. Mỗi test cần fixture, namespace và cleanup an toàn.

### 5.6. Stage 6 – deploy test environment và smoke

Sau khi deploy artifact:
- đợi readiness;
- xác minh config/version;
- chạy health/readiness;
- thực hiện một vài API hoặc UI journey ngắn;
- kiểm log và metric cơ bản.

Nếu smoke fail, dừng các suite dài phụ thuộc môi trường đó và báo failure có chẩn đoán. Không chạy hàng trăm E2E test trên một deployment chưa sẵn sàng.

### 5.7. Stage 7 – selected E2E và regression rộng

Chọn workflow có rủi ro cao:
- đăng nhập và quyền;
- checkout/payment;
- booking;
- dữ liệu quan trọng;
- migration hoặc luồng tích hợp chính.

Full regression hoặc suite nặng có thể chạy nightly, trước release hoặc khi thay đổi chạm vùng rủi ro. Cần bảo đảm kết quả được xem trước quyết định phát hành tương ứng.

### 5.8. Stage 8 – release gate

Release gate tổng hợp trạng thái kiểm tra bắt buộc:
- artifact build từ commit đã review;
- required checks pass;
- critical test không bị bỏ qua;
- security/policy checks theo yêu cầu;
- smoke trên artifact đã deploy pass;
- defect mức nghiêm trọng được xử lý hoặc có quyết định chấp nhận rủi ro;
- evidence và approval được ghi nhận.

Một pipeline xanh không tự động có nghĩa release an toàn nếu test quan trọng chưa chạy, bị quarantine hoặc môi trường không đại diện. Gate phải kiểm cả trạng thái “đã chạy và pass”, “bị bỏ qua”, “không áp dụng” và “chưa có kết quả”.

## 6. Affected-test selection: chọn test theo tác động của thay đổi

Khi repository lớn, chạy toàn bộ suite cho mọi thay đổi có thể rất tốn thời gian. Affected-test selection dùng quan hệ giữa file, package, module, API và test để chọn tập kiểm tra liên quan.

### 6.1. Nguồn thông tin để chọn test

Có thể dựa trên:
- file thay đổi trong diff;
- dependency graph của package;
- import/call graph;
- ownership hoặc component mapping;
- API/schema/event contract;
- test tags;
- lịch sử test liên quan;
- build graph;
- service boundary và deployment topology.

Ví dụ:
- sửa hàm calculateTax → unit tests của tax/pricing;
- sửa repository query → repository integration tests;
- sửa schema event → producer/consumer contract tests;
- sửa auth middleware → unit và API authorization tests, cộng smoke/E2E đăng nhập;
- sửa shared library → test của mọi package/service phụ thuộc.

### 6.2. Chọn theo dependency graph

Một cách khái quát:
1. lấy danh sách file thay đổi;
2. ánh xạ file vào module/package;
3. tìm các module phụ thuộc trực tiếp và gián tiếp;
4. tìm test được gắn với module và behavior;
5. thêm contract/integration tests tại boundary bị ảnh hưởng;
6. chạy tập test đã chọn;
7. lưu lý do selection để reviewer hiểu phạm vi.

Nếu dependency graph không đầy đủ, affected selection có thể bỏ sót test. Khi thay đổi ở shared core, build config, schema chung hoặc graph không xác định được, nên chạy suite rộng hơn.

### 6.3. Thay đổi không rõ phạm vi cần fallback an toàn

Một số thay đổi có ảnh hưởng rộng:
- build script;
- dependency lockfile;
- runtime/toolchain;
- base image;
- global configuration;
- shared types;
- database migration;
- authentication/authorization core;
- test framework;
- generated schema.

Trong các trường hợp này, chạy affected tests hẹp có thể không đủ. Dùng full relevant suite hoặc pipeline mở rộng theo policy.

### 6.4. Affected tests không có nghĩa test khác được bỏ vĩnh viễn

Affected selection là tối ưu feedback cho một lần thay đổi. Full regression, nightly suite và release validation vẫn cần để phát hiện quan hệ phụ thuộc chưa được mô hình hóa.

Không nên để một hệ thống selection thiếu kiểm chứng trở thành lý do duy nhất để bỏ qua test quan trọng.

## 7. Cache: giảm công việc lặp nhưng giữ tính đúng đắn

Cache lưu kết quả hoặc artifact có thể tái sử dụng để giảm thời gian pipeline. Cache hữu ích cho package dependencies, compiler/build outputs khi hệ thống build hỗ trợ, generated artifacts, test fixtures bất biến và container layers.

### 7.1. Cache key phải phản ánh đầu vào ảnh hưởng kết quả

Một cache key thường cần xét:
- hệ điều hành/architecture;
- runtime/compiler version;
- package manager và lockfile;
- build configuration;
- source hoặc dependency inputs;
- schema/tool version khi liên quan.

Nếu key không phản ánh thay đổi quan trọng, pipeline có thể dùng cache cũ và tạo kết quả sai hoặc không tái lập.

Ví dụ khái niệm:

~~~text
cache-key =
  OS
  + runtime-version
  + package-lock-hash
  + build-config-hash
~~~

Đây là mô hình minh họa, không phải cú pháp của một CI provider cụ thể.

### 7.2. Phân biệt cache dependency với cache test result

- **Dependency cache:** lưu package đã tải để không tải lại.
- **Build cache:** tái sử dụng output build nếu input tương ứng không đổi.
- **Test result cache:** bỏ qua việc chạy test nếu hệ thống chứng minh input và môi trường tương đương.

Test result cache cần thận trọng hơn. Nếu test phụ thuộc clock, network, database state, environment variable hoặc external provider mà các yếu tố đó không nằm trong cache key, bỏ qua test có thể che failure.

### 7.3. Không cache state có thể thay đổi giữa test

Không nên chia sẻ database mutable giữa run không cùng namespace, queue state, session/token, output file có thể bị test khác ghi hoặc kết quả test phụ thuộc thời gian. Cache phải có giới hạn, quyền truy cập và chiến lược invalidation rõ.

### 7.4. Cache miss phải an toàn

Cache chỉ là tối ưu. Khi cache miss, pipeline vẫn phải build/test đúng từ đầu. Không được phụ thuộc cache để tạo artifact duy nhất mà không có quy trình phục hồi.

## 8. Parallelism: tăng tốc mà không tạo nhiễu

Parallelism chia test hoặc build task độc lập cho nhiều worker. Nó có thể rút ngắn runtime, nhưng nếu test chia sẻ state hoặc tài nguyên thì kết quả có thể không ổn định.

### 8.1. Điều kiện để chạy song song an toàn

- test độc lập về dữ liệu;
- fixture có namespace riêng;
- cleanup theo owner;
- không ghi chung file;
- không thay đổi global config;
- database/schema đủ khả năng phục vụ concurrency;
- external quota được giới hạn;
- test order không ảnh hưởng kết quả;
- log/artifact gắn với worker và test ID.

### 8.2. Parallelism không phải lúc nào cũng nhanh hơn

Nếu tăng worker, CPU có thể bão hòa, memory có thể cạn, database connection pool có thể hết, provider sandbox có thể rate-limit, startup overhead tăng và thời gian triage/artifact tăng.

Cần đo runtime theo mức worker, theo dõi p50/p95, resource utilization và failure rate. Chọn mức song song tối ưu theo môi trường chứ không theo số worker tối đa.

### 8.3. Sharding

Sharding chia suite thành các nhóm chạy trên worker khác nhau. Một cách đơn giản là chia đều số test, nhưng thời gian mỗi test khác nhau nên shard có thể mất cân bằng.

Có thể dùng:
- lịch sử duration;
- nhóm theo package;
- bin packing theo thời gian ước tính;
- test tag;
- tách test nặng khỏi test nhanh.

Cần tránh để một shard dài làm toàn pipeline phải chờ dù các shard khác đã xong.

### 8.4. Cô lập dữ liệu khi parallel

Ví dụ namespace:
- run ID / worker ID / test ID;
- tenant riêng;
- unique email theo run;
- resource ID được tạo mới;
- cleanup theo namespace.

Không dùng một account hoặc booking slot dùng chung cho tất cả worker nếu test có thể thay đổi trạng thái của nó.

## 9. Xử lý flaky test trong pipeline

Flaky test làm giảm niềm tin vào CI và tạo áp lực bỏ qua gate. Cần quản lý bằng bằng chứng, không chỉ bằng retry.

### 9.1. Phân loại failure trước khi quyết định

Một failure có thể là:
- product defect;
- test defect;
- data/setup issue;
- environment/dependency issue;
- timing/async issue;
- requirement/oracle gap;
- unresolved.

Không tự động gọi mọi failure biến mất khi retry là flaky test. Một race condition sản phẩm có thể chỉ xuất hiện thỉnh thoảng.

### 9.2. Retry có giới hạn và giữ attempt đầu

Nếu pipeline có retry để thu thêm bằng chứng:
- giữ kết quả attempt đầu;
- ghi attempt count;
- lưu log/trace của mỗi lần;
- không biến “pass sau retry” thành “first attempt passed”;
- không retry vô hạn;
- phân biệt retry test runner với retry logic của ứng dụng.

Với test kiểm idempotency, payment hoặc data integrity, một failure đầu có thể đã tạo side effect. Phải đối soát state trước khi chạy lại scenario.

### 9.3. Quarantine có owner và thời hạn

Nếu test gây nhiễu nghiêm trọng:
- ghi rõ lý do quarantine;
- phân loại giả thuyết;
- chỉ định owner;
- tạo issue theo dõi;
- đặt thời hạn review;
- nêu rủi ro coverage bị giảm;
- duy trì test thay thế nếu có thể.

Không để quarantine trở thành trạng thái vĩnh viễn. Release gate cần biết test quan trọng nào đang bị quarantine.

### 9.4. Đo flaky rate có định nghĩa

Có thể theo dõi tỷ lệ test được xác nhận flaky trong các lần chạy tương đương. Không gộp product defect ngẫu nhiên vào flake rate.

Theo dõi thêm:
- first-attempt failure rate;
- retry recovery rate;
- quarantine age;
- triage time;
- failure theo runner/worker/region;
- test bị disable;
- defect lọt qua.

## 10. Feedback latency: đo từ thay đổi đến kết quả có thể hành động

**Feedback latency** là thời gian từ khi một thay đổi được gửi vào quy trình kiểm tra đến khi developer nhận được kết quả đủ tin cậy để hành động. Cần định nghĩa điểm bắt đầu và điểm kết thúc.

Một cách đo cho pull request:

\[
FeedbackLatency = T_{actionable\ result} - T_{change\ submitted}
\]

Có thể tách thành:
- queue/wait time;
- checkout/setup time;
- dependency restore;
- build time;
- test execution time;
- artifact upload;
- result aggregation;
- triage/notification time.

### 10.1. Đo cả p50 và p95

Trung bình có thể che các pipeline chậm bất thường. Theo dõi:
- p50: trải nghiệm thường gặp;
- p95: trải nghiệm của các lần chậm;
- max hoặc outlier để điều tra;
- thời gian theo từng stage.

Ví dụ p50 là 8 phút nhưng p95 là 35 phút có thể cho thấy runner queue, cache miss hoặc một số shard không ổn định.

### 10.2. Không tối ưu latency bằng cách bỏ bằng chứng quan trọng

Cách giảm thời gian tốt:
- chạy lint/type check song song;
- test selection chính xác;
- cache dependency đúng key;
- chia shard cân bằng;
- giảm setup lặp;
- đưa logic xuống test level phù hợp;
- cải thiện fixture và cleanup;
- loại test trùng sau review.

Cách giảm thời gian nguy hiểm:
- bỏ integration test quan trọng;
- bỏ qua failure;
- tăng retry để cuối cùng có pass;
- quarantine vô thời hạn;
- chỉ chạy test “dễ xanh”;
- dùng cache test result không xét input/environment.

### 10.3. Thời gian phản hồi phải phù hợp quyết định

- Local feedback cần nhanh để developer tiếp tục sửa.
- PR feedback cần đủ nhanh để review và merge không bị nghẽn.
- Release validation có thể dài hơn nhưng phải hoàn tất trước quyết định release.
- Performance/resilience có thể chạy trên môi trường chuyên biệt nhưng kết quả phải có thời hạn và phạm vi áp dụng rõ.

## 11. Release gates: quyết định dựa trên trạng thái bằng chứng

Release gate là tập điều kiện bắt buộc trước khi một artifact được phát hành hoặc chuyển môi trường. Gate nên phản ánh rủi ro sản phẩm và yêu cầu tổ chức.

### 11.1. Điều kiện gate thường gặp

- artifact build từ commit đã review;
- static/security checks bắt buộc pass;
- unit và affected tests bắt buộc pass;
- contract/integration tests của boundary quan trọng pass;
- smoke test trên deployment candidate pass;
- critical E2E journey pass;
- migration và rollback/forward strategy được xác minh nếu liên quan;
- không có blocker defect chưa được xử lý hoặc chấp nhận rủi ro;
- test quan trọng không bị bỏ qua/quarantine mà không có quyết định;
- evidence, version và approval được ghi.

### 11.2. Phân biệt trạng thái

Gate cần phân biệt:
- **Passed:** đã chạy và đạt.
- **Failed:** đã chạy và không đạt.
- **Skipped:** không chạy do điều kiện hoặc policy.
- **Not applicable:** không áp dụng, có lý do.
- **Blocked:** chưa thể chạy vì dependency hoặc môi trường.
- **Quarantined:** bị tách khỏi gate tạm thời, có owner và expiry.

Không coi Skipped, Blocked hoặc Quarantined như Passed.

### 11.3. Risk-based exception

Có thể có ngoại lệ khi test không áp dụng với thay đổi, môi trường bên ngoài đang gián đoạn, có biện pháp kiểm soát thay thế hoặc người có thẩm quyền chấp nhận rủi ro. Ngoại lệ cần ghi phạm vi, lý do, rủi ro, test thay thế, người chấp nhận, thời hạn và kế hoạch khôi phục.

Không để pipeline tự động biến một failure quan trọng thành pass chỉ vì release đang gấp.

## 12. Ví dụ pipeline: thay đổi quy tắc checkout

Giả sử developer sửa logic tính discount trong một hệ thống có Checkout API, Pricing module, PostgreSQL, Payment adapter, event broker và frontend web.

### 12.1. Phân loại test theo tầng

| Suite | Nội dung | Thời điểm |
|---|---|---|
| Local focused | Unit test pricing và boundary | Khi đang sửa |
| Pre-commit | Formatter, lint file đổi, unit package nhanh | Trước commit |
| PR fast CI | Static checks, build, unit suite | Mỗi push |
| Affected | Pricing tests, checkout API tests, consumer contract | PR có thay đổi pricing |
| Integration | PostgreSQL transaction, payment adapter stub/sandbox, broker | CI tích hợp |
| Smoke | Health, checkout API read, test account flow ngắn | Sau deploy staging |
| Selected E2E | Đặt hàng, áp coupon, thanh toán sandbox, xác nhận | Staging/pre-release |
| Full regression | Workflow rộng, migration và compatibility | Nightly/pre-release |

### 12.2. Pipeline minh họa

~~~yaml
stages:
  - validate
  - build
  - fast-tests
  - affected-tests
  - integration
  - deploy-test
  - smoke
  - e2e
  - release-gate

validate:
  parallel:
    - format
    - lint
    - typecheck
    - static-analysis

build:
  needs: [validate]
  outputs:
    - checkout-artifact

fast-tests:
  needs: [build]
  parallel:
    - unit-pricing
    - unit-checkout
    - component-tests

affected-tests:
  needs: [build]
  inputs:
    - changed-files
    - dependency-graph
  fallback:
    - full-relevant-suite

integration:
  needs: [build, affected-tests]
  services:
    - postgres
    - broker
  tests:
    - repository
    - transaction
    - payment-adapter
    - event-contract

deploy-test:
  needs: [integration]
  artifact: checkout-artifact

smoke:
  needs: [deploy-test]
  tests:
    - readiness
    - checkout-api
    - short-critical-flow

e2e:
  needs: [smoke]
  tests:
    - checkout-with-coupon
    - payment-confirmation

release-gate:
  needs: [smoke, e2e]
  require:
    - required-checks-passed
    - no-unapproved-blocker
    - artifact-identity-matches
~~~

Đây là pseudoconfiguration để minh họa dependency và thứ tự stage, không phải cú pháp chạy được trực tiếp của một CI provider. Trong thực tế, mỗi stage cần khai báo timeout, runner, artifact retention, secrets, retry policy và điều kiện trigger.

### 12.3. Luồng khi một test fail

Ví dụ unit pricing fail:
1. PR fast CI báo fail ngay.
2. Developer xem expected/actual và sửa logic.
3. Chạy lại focused test local.
4. Push commit mới.
5. CI chạy lại required checks cho commit mới.
6. Nếu pass, integration và staging tiếp tục.

Ví dụ smoke fail sau deploy:
1. Giữ artifact, deployment version, health/log/trace.
2. Dừng E2E phụ thuộc môi trường lỗi.
3. Phân loại deploy/config/environment hay product.
4. Sửa và deploy lại candidate.
5. Chạy smoke lại.
6. Chỉ tiếp tục release gate khi có kết quả hợp lệ.

### 12.4. Điều kiện release

Một release candidate có thể được chấp nhận khi:
- artifact đúng commit;
- static/build/required unit và affected tests pass;
- integration boundary quan trọng pass;
- smoke pass trên candidate;
- critical E2E pass;
- failure còn lại được phân loại và có quyết định;
- không có test quan trọng bị bỏ qua mà không có exception được duyệt.

Một pipeline pass trên commit khác hoặc artifact khác không chứng minh candidate hiện tại đã được kiểm.

## 13. Những sai lầm thường gặp khi tích hợp test vào CI

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chạy toàn bộ suite sau mỗi thay đổi nhỏ | Feedback chậm | Focused/affected tests, mở rộng theo rủi ro |
| Chỉ chạy test ở local | Môi trường khác có thể lỗi | CI chạy lại required checks trong môi trường chuẩn |
| Tin pre-commit là đủ | Hook có thể bị bỏ qua | CI là nguồn kiểm tra bắt buộc |
| Affected selection quá hẹp | Bỏ sót dependency gián tiếp | Dependency graph, fallback và full suite định kỳ |
| Cache key thiếu input | Dùng artifact/kết quả cũ sai | Key theo toolchain, lockfile và build inputs |
| Chạy song song với shared state | Race và flaky test | Namespace, fixture độc lập, cleanup theo owner |
| Retry rồi chỉ ghi pass | Che failure đầu tiên | Giữ attempt history và phân loại |
| Smoke test quá rộng | Smoke trở thành regression suite chậm | Giữ smoke ngắn, kiểm readiness và critical path |
| Smoke test quá yếu | Hệ thống chưa sẵn sàng vẫn được coi pass | Kiểm một hành vi thực sự có ý nghĩa |
| Gate coi skipped là pass | Bằng chứng bị thiếu | Trạng thái riêng và exception có owner |
| Chỉ đo thời gian chạy | Bỏ qua queue và triage | Đo end-to-end feedback latency |
| Quarantine không thời hạn | Coverage giảm âm thầm | Owner, deadline và review |
| Build lại khác nhau ở mỗi stage | Test artifact không phải artifact release | Promote cùng artifact đã kiểm |
| Test fail không có owner | Failure bị bỏ quên | Routing theo component/test ownership |

## 14. Bài thực hành: rút ngắn phản hồi cho một pull request

### Bối cảnh

Một nhóm có pipeline:
- lint và typecheck: 2 phút;
- unit suite: 4 phút;
- integration suite: 18 phút;
- E2E suite: 32 phút;
- deploy staging và smoke: 8 phút.

Các stage đang chạy tuần tự. Một PR chỉ sửa hàm tính phí nhưng mất hơn một giờ mới có kết quả cuối do runner queue, setup và retry. Nhóm cũng có:
- một integration test dùng chung database record;
- một E2E test flaky nhưng retry đến khi pass;
- affected-test mapping chưa bao phủ shared library;
- cache chỉ dựa trên tên branch.

### 14.1. Nhiệm vụ

1. Xác định các thành phần tạo feedback latency ngoài thời gian test.
2. Đề xuất local edit loop cho thay đổi hàm tính phí.
3. Chọn pre-commit checks phù hợp.
4. Thiết kế CI stages có thể chạy song song.
5. Xác định test nào thuộc affected set của thay đổi pricing.
6. Đề xuất fallback khi sửa shared library hoặc mapping không đầy đủ.
7. Sửa chiến lược cache key.
8. Xử lý integration test dùng chung dữ liệu.
9. Đề xuất chính sách cho E2E flaky.
10. Xác định release gate không được bỏ qua.

### 14.2. Gợi ý đáp án

**Local loop:** chạy focused pricing unit tests, sau đó package suite và typecheck liên quan. Không cần chạy staging E2E sau mỗi lần sửa function.

**Pre-commit:** formatter, lint file thay đổi và unit tests rất nhanh. CI vẫn phải chạy required checks độc lập.

**PR CI:** static checks có thể song song; build một artifact; unit test có thể shard; affected tests chọn pricing, checkout API và contract liên quan.

**Fallback:** thay đổi shared library, build config, schema chung hoặc dependency graph không chắc chắn thì chạy full relevant suite hoặc mở rộng suite.

**Cache:** key cần có OS/architecture, runtime/compiler, lockfile và build config hash. Không chỉ dùng branch name.

**Integration data:** mỗi run/worker có namespace riêng, fixture tạo độc lập, cleanup chỉ xóa resource thuộc worker đó.

**Flaky E2E:** giữ first failure, trace và retry history; phân loại nguyên nhân; quarantine chỉ có owner, ticket và thời hạn. Không dùng “một lần pass là đủ”.

**Release gate:** required static/build/unit/affected/contract/integration checks, smoke trên đúng artifact và critical E2E phải có kết quả hợp lệ; skipped/blocked/quarantined cần được xử lý rõ.

### Câu hỏi tự kiểm tra

1. Fast feedback khác việc chỉ chạy test nhanh như thế nào?
2. Vì sao smoke test không phải một test level song song với unit/integration/E2E?
3. Pre-commit hook có thể bị bỏ qua vì sao?
4. CI cần xác minh điều gì mà local test không bảo đảm?
5. Affected-test selection dựa trên thông tin nào?
6. Khi nào cần fallback sang full relevant suite?
7. Cache key cần phản ánh các input nào?
8. Vì sao test result cache cần thận trọng hơn dependency cache?
9. Điều kiện nào giúp parallel test an toàn?
10. Vì sao retry không được xóa attempt đầu?
11. Feedback latency nên đo những thành phần nào?
12. Gate phải phân biệt Passed, Skipped, Blocked và Quarantined ra sao?
13. Vì sao cần promote cùng artifact đã được kiểm?
14. Khi nào smoke test nên dừng pipeline dài?
15. Làm sao giảm thời gian pipeline mà không bỏ bằng chứng rủi ro quan trọng?

**Định hướng trả lời:** (1) Fast feedback tổ chức thứ tự và phạm vi bằng chứng để người sửa hành động sớm, không chỉ tối ưu tốc độ. (2) Smoke mô tả mục tiêu sanity/readiness, có thể được triển khai ở nhiều test level. (3) Hook chưa cài, có thể bị skip hoặc khác môi trường CI. (4) Kiểm tra trong môi trường chuẩn, trên commit/artifact cụ thể và required policy. (5) Diff, dependency graph, test mapping, contract, tags và ownership. (6) Shared core/config/schema thay đổi hoặc graph thiếu tin cậy. (7) OS, architecture, toolchain, lockfile, build config và inputs liên quan. (8) Test phụ thuộc state, time, network và environment có thể bị bỏ qua sai. (9) Test độc lập, dữ liệu namespace riêng, cleanup theo owner và resource đủ. (10) Vì failure đầu có thể là product defect hoặc đã tạo side effect. (11) Queue, setup, restore, build, execution, aggregation và triage. (12) Chỉ Passed là đạt; các trạng thái khác cần lý do/exception và không tự động coi pass. (13) Để bảo đảm artifact release chính là artifact đã có bằng chứng kiểm thử. (14) Khi readiness hoặc critical smoke fail khiến các suite phụ thuộc không có ý nghĩa. (15) Affected tests có fallback, cache đúng, shard cân bằng, parallel an toàn và chọn test theo rủi ro.

## 15. Checklist tích hợp kiểm thử vào thay đổi mã nguồn

**Local và pre-commit**
- [ ] Developer có lệnh chạy focused test dễ tìm?
- [ ] Test liên quan chạy nhanh và có thông báo chẩn đoán?
- [ ] Pre-commit chỉ chứa kiểm tra đủ nhẹ và đáng tin?
- [ ] CI vẫn chạy required checks dù hook bị bỏ qua?
- [ ] Toolchain local và CI được thống nhất?

**CI và test selection**
- [ ] Pipeline có stage và dependency rõ?
- [ ] Build artifact được tạo và nhận diện theo commit?
- [ ] Unit/component test chạy sớm?
- [ ] Affected selection có dependency graph và fallback?
- [ ] Contract/integration test bảo vệ boundary quan trọng?
- [ ] Smoke chạy sau khi deployment readiness đạt?
- [ ] E2E và full regression được chọn theo risk?
- [ ] Test reports và artifact được tổng hợp?

**Cache và parallelism**
- [ ] Cache key phản ánh OS/toolchain/lockfile/build inputs?
- [ ] Test result cache chỉ dùng khi input/environment đủ xác định?
- [ ] Worker có namespace dữ liệu riêng?
- [ ] Cleanup theo owner?
- [ ] Shard cân bằng theo duration?
- [ ] Runner, database và provider quota không bị quá tải?

**Độ ổn định và feedback**
- [ ] First-attempt failure được giữ?
- [ ] Retry có giới hạn và có history?
- [ ] Flaky test có owner và thời hạn xử lý?
- [ ] Feedback latency có p50/p95 và stage breakdown?
- [ ] Queue time, setup và triage được đo?
- [ ] Test quan trọng không bị bỏ qua âm thầm?

**Release gate**
- [ ] Required checks đã pass trên đúng commit?
- [ ] Smoke và critical E2E đã chạy trên đúng artifact?
- [ ] Skipped/blocked/quarantined có trạng thái và quyết định rõ?
- [ ] Blocker defect được xử lý hoặc chấp nhận rủi ro có audit?
- [ ] Artifact đã kiểm được promote xuyên môi trường?
- [ ] Evidence và approval có thể truy xuất?

---

**Ghi nhớ:** Tích hợp kiểm thử vào thay đổi mã nguồn là thiết kế một chuỗi phản hồi từ local edit loop đến release gate. Chạy kiểm tra nhanh và hẹp trước, sau đó mở rộng sang affected tests, contract, integration, smoke và E2E theo failure mode và rủi ro. Affected-test selection phải có dependency mapping và fallback; cache phải phản ánh input thực; parallelism cần dữ liệu cô lập; retry không được xóa failure đầu tiên. Đo toàn bộ feedback latency, gồm queue, setup, build, execution và triage. Release gate chỉ chấp nhận bằng chứng đã chạy và đạt trên đúng commit/artifact, còn skipped, blocked và quarantined phải được xử lý minh bạch. **Một pipeline tốt giúp developer biết sớm điều gì sai, ở boundary nào, và có đủ bằng chứng để quyết định bước tiếp theo mà không đánh đổi độ tin cậy lấy một màu xanh giả.**
