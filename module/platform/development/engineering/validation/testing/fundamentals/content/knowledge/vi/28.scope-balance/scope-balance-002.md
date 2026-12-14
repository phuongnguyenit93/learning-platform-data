# Phản hồi nhanh so với độ trung thực của môi trường thực thi

**Chương:** Cân bằng phạm vi  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích feedback latency và environment fidelity trong kiểm thử phần mềm.
2. Phân tích vì sao môi trường càng gần production thường cần nhiều thời gian và chi phí hơn để chuẩn bị, chạy và chẩn đoán.
3. So sánh unit test, integration test và end-to-end test theo tốc độ phản hồi, phạm vi và độ trung thực.
4. Chọn containerized environment hoặc môi trường gần production theo câu hỏi kiểm thử.
5. Sử dụng contract test để kiểm tra thỏa thuận giữa các service mà không phải chạy toàn bộ hệ thống trong mọi lần kiểm tra.
6. Nhận diện false confidence do mock quá mức, môi trường lệch production hoặc dữ liệu không đại diện.
7. Thiết kế pipeline nhiều tầng để nhận tín hiệu nhanh và vẫn có bằng chứng ở ranh giới quan trọng.
8. Ưu tiên phạm vi kiểm thử theo rủi ro, tác động và khả năng phát hiện lỗi.
9. Đánh giá trade-off bằng dữ liệu về thời gian phản hồi, độ ổn định, độ bao phủ và chi phí bảo trì.

## 1. Hai mục tiêu thường kéo theo hai lựa chọn khác nhau

Khi một lập trình viên vừa sửa logic tính phí giao hàng, họ muốn biết ngay thay đổi có làm sai phép tính hay không. Một unit test có thể chạy trong vài mili giây và chỉ cần dữ liệu đầu vào. Nhưng khi nhóm chuẩn bị phát hành, câu hỏi lớn hơn là: dịch vụ checkout, payment gateway, database, message broker, cấu hình mạng và giao diện có phối hợp đúng trong môi trường gần thực tế hay không?

Hai câu hỏi cần hai cách kiểm tra khác nhau:

- **Phản hồi nhanh (fast feedback):** thời gian từ lúc thay đổi được đưa vào quy trình đến khi người làm nhận được tín hiệu đủ tin cậy để hành động.
- **Độ trung thực của môi trường (environment fidelity):** mức độ môi trường kiểm thử phản ánh các đặc tính quan trọng của môi trường mà phần mềm sẽ vận hành, như topology, giao thức, cấu hình, dữ liệu, quyền, dependency, hiệu năng và hành vi vận hành.

Test chạy nhanh thường dùng phạm vi hẹp, dependency giả lập hoặc môi trường đơn giản. Test trên môi trường gần production thường cần nhiều service, dữ liệu, quyền và cấu hình hơn, nên khởi tạo và chẩn đoán lâu hơn.

Không có một loại test duy nhất tối ưu cho mọi mục tiêu. Nhóm cần chọn mức độ trung thực phù hợp với rủi ro đang kiểm tra, đồng thời giữ tín hiệu sớm đủ nhanh để phát hiện lỗi trong quá trình phát triển.

## 2. Feedback latency là gì?

Feedback latency là độ trễ từ lúc một thay đổi hoặc một hành động phát triển xảy ra đến lúc người có trách nhiệm nhận được kết quả kiểm thử có thể sử dụng.

Ví dụ, sau khi sửa một hàm tính tổng đơn hàng:

- Unit test chạy tại máy cá nhân trong 2 giây.
- Integration test cần khởi động database và service phụ trợ trong 40 giây.
- E2E suite chờ CI worker, triển khai build lên môi trường test, rồi chạy trong 12 phút.

Các con số chỉ để minh họa. Độ trễ thực tế còn gồm thời gian xếp hàng, build, deploy, khởi tạo dữ liệu, chạy test, thu artifact và phân tích kết quả.

### 2.1. Các thành phần của feedback latency

Có thể phân tích:

1. **Queue time:** thời gian chờ runner hoặc môi trường.
2. **Build time:** thời gian compile, package và tạo artifact.
3. **Provisioning time:** thời gian tạo database, container, namespace hoặc test data.
4. **Execution time:** thời gian test thực sự chạy.
5. **Collection time:** thời gian thu log, report, trace và artifact.
6. **Diagnosis time:** thời gian để người làm hiểu kết quả và xác định hành động.

Một pipeline có test execution nhanh nhưng phải chờ runner 20 phút vẫn có feedback latency cao. Tương tự, một test chạy trong 10 giây nhưng failure khó hiểu, thiếu log và không tái hiện được có thể tạo độ trễ chẩn đoán lớn.

### 2.2. Vì sao phản hồi nhanh có giá trị?

- Người viết code còn nhớ rõ thay đổi vừa thực hiện.
- Lỗi dễ được liên kết với commit hoặc dòng code mới.
- Giảm chi phí chuyển ngữ cảnh.
- Có thể sửa trước khi lỗi lan sang nhiều thành phần.
- Hỗ trợ phát triển theo vòng lặp ngắn.
- Giúp CI phát hiện regression sớm.

### 2.3. Tốc độ không phải mục tiêu duy nhất

Nếu chỉ tối ưu thời gian chạy, nhóm có thể loại bỏ test tích hợp quan trọng hoặc mock mọi dependency. Pipeline sẽ xanh nhanh nhưng không phát hiện được lỗi do giao thức, cấu hình, transaction hoặc tích hợp thật.

Feedback tốt phải vừa kịp thời vừa có ý nghĩa. Một tín hiệu nhanh nhưng không kiểm tra rủi ro cần thiết có thể tạo cảm giác an toàn sai.

## 3. Environment fidelity là gì?

Độ trung thực môi trường là mức độ môi trường kiểm thử đại diện cho các đặc tính quan trọng của môi trường vận hành mục tiêu.

Không nhất thiết môi trường test phải giống production ở mọi chi tiết. Cần xác định đặc tính nào ảnh hưởng đến hành vi đang kiểm tra.

Các chiều fidelity thường gồm:

| Chiều | Câu hỏi cần đặt ra |
|---|---|
| Runtime | Phiên bản runtime, framework và thư viện có tương thích không? |
| Topology | Các service, network, proxy và load balancer có cách kết nối tương tự không? |
| Protocol | HTTP, TLS, message format và serialization có giống contract thực không? |
| Configuration | Feature flag, timeout, retry, pool và giới hạn có phù hợp không? |
| Data | Schema, kích thước, phân bố và quan hệ dữ liệu có đại diện không? |
| Identity/access | Authentication, authorization, role và secret được cấp tương tự không? |
| Dependency | Database, broker, cache và provider có hành vi tương thích không? |
| Concurrency | Số request đồng thời, scheduling và locking có được mô phỏng phù hợp không? |
| Performance | Latency, throughput, resource limit và tải có gần điều kiện mục tiêu không? |
| Operations | Logging, tracing, health check, rollout và recovery có hoạt động không? |

### 3.1. Fidelity phụ thuộc câu hỏi kiểm thử

Nếu kiểm tra quy tắc tính thuế, một unit test với đầu vào cố định có thể đủ. Nếu kiểm tra transaction cập nhật đơn và tồn kho, cần database có hành vi transaction thật hoặc tương đương. Nếu kiểm tra timeout qua load balancer và nhiều service, cần môi trường có topology và network gần thực tế hơn.

Không nên dùng cùng một mức fidelity cho mọi test. Môi trường quá phức tạp làm test chậm; môi trường quá đơn giản làm mất rủi ro cần phát hiện.

### 3.2. Môi trường giống production không đồng nghĩa an toàn

Môi trường gần production vẫn cần dữ liệu giả lập hoặc đã được bảo vệ, credential riêng, giới hạn quyền và kiểm soát side effect. Không dùng tài khoản, giao dịch hoặc dữ liệu cá nhân thật chỉ để làm test giống production.

## 4. So sánh unit, integration và E2E

Ba cấp độ thường tạo thành các lớp tín hiệu khác nhau. Ranh giới cụ thể có thể thay đổi theo kiến trúc và cách nhóm định nghĩa test.

| Tiêu chí | Unit test | Integration test | End-to-end test |
|---|---|---|---|
| Phạm vi | Hàm, class hoặc đơn vị nhỏ | Một số thành phần qua ranh giới thật | Hành trình xuyên hệ thống |
| Dependency | Thường dùng fake/stub | Một phần dependency thật hoặc containerized | Nhiều service và hạ tầng được lắp ghép |
| Tốc độ | Thường nhanh nhất | Trung bình | Thường chậm hơn |
| Fidelity | Thấp hơn với hạ tầng | Trung bình đến cao theo dependency | Cao đối với hành trình được triển khai |
| Cô lập nguyên nhân | Thường dễ | Cần phân tích tương tác | Có thể khó do nhiều thành phần |
| Phạm vi lỗi phát hiện | Logic, điều kiện, giá trị biên | Mapping, transaction, protocol, adapter | Wiring, cấu hình, workflow và tích hợp xuyên hệ thống |
| Chi phí bảo trì | Thường thấp nếu test ổn định | Trung bình | Thường cao hơn |
| Khi phù hợp | Quy tắc thuần, nhánh quan trọng | Ranh giới dữ liệu và dịch vụ | Hành trình cốt lõi và rủi ro phát hành |

### 4.1. Unit test: phản hồi nhanh cho logic

Ví dụ: tính phí giao hàng.

~~~typescript
function shippingFee(total: number, isMember: boolean): number {
  if (total >= 500000) return 0;
  if (isMember) return 10000;
  return 30000;
}

test("miễn phí giao hàng khi đơn đạt ngưỡng", () => {
  expect(shippingFee(500000, false)).toBe(0);
});
~~~

Test này kiểm tra logic tại biên 500.000 mà không cần browser, database hay payment provider. Nó phù hợp để chạy thường xuyên khi code thay đổi.

Giới hạn: test không chứng minh checkout API đọc đúng tổng tiền, frontend gửi đúng giá trị hoặc database lưu đúng chính sách giao hàng.

### 4.2. Integration test: kiểm tra tương tác thật ở một ranh giới

Ví dụ: kiểm tra repository ghi đơn vào PostgreSQL và đọc lại được.

~~~typescript
test("lưu và đọc lại đơn từ PostgreSQL test", async () => {
  const repository = new PostgresOrderRepository(testDatabase);
  await repository.save(orderFixture);

  const actual = await repository.findById(orderFixture.id);
  expect(actual).toMatchObject({
    id: orderFixture.id,
    status: "PENDING_PAYMENT"
  });
});
~~~

Database test có thể chạy trong container dùng riêng cho job. Test kiểm tra mapping, schema, query và hành vi của database thật. Nó chậm hơn unit test nhưng cho bằng chứng mà fake repository không thể cung cấp.

### 4.3. End-to-end test: xác minh hành trình người dùng

Ví dụ: người mua đăng nhập, thêm sản phẩm vào giỏ, xác nhận checkout bằng payment sandbox và thấy đơn trong lịch sử.

E2E test kiểm tra nhiều lớp cùng phối hợp:

- UI và browser.
- Authentication.
- Catalog và cart.
- Checkout API.
- Payment adapter.
- Database.
- Event hoặc notification nếu nằm trong hành trình.

E2E có fidelity cao hơn cho hành trình đã triển khai, nhưng khi thất bại có thể khó xác định service nào gây lỗi. Nó cũng có thể chậm do provisioning, dữ liệu, browser và dependency.

### 4.4. Không nên coi một cấp độ thay thế hoàn toàn cấp độ khác

Unit test không chứng minh tích hợp đúng. E2E test không thay thế hàng trăm unit test cho logic chi tiết. Một E2E test có thể xác nhận hành trình chính, nhưng không phải cách hiệu quả để kiểm tra mọi giá trị biên của từng hàm.

## 5. Containerized environment: tăng fidelity có kiểm soát

Container cho phép đóng gói dependency như PostgreSQL, Redis, RabbitMQ hoặc một service giả lập với phiên bản và cấu hình xác định. Test có thể khởi động môi trường tạm, chạy kiểm tra rồi dọn dẹp.

### 5.1. Container phù hợp với loại test nào?

- Integration test với database thật.
- Test migration và schema.
- Test cache, broker hoặc search engine.
- Test adapter giao tiếp với dependency có giao thức thực.
- Test tương thích phiên bản service.

### 5.2. Ví dụ môi trường test bằng container

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: test_password
    ports:
      - "55432:5432"
~~~

Đây là cấu hình minh họa cho máy hoặc runner dùng riêng. Trong CI, nên dùng secret/credential test được quản lý an toàn, không hardcode mật khẩu thật.

Một integration test có thể:

1. Khởi động container.
2. Chờ health check.
3. Chạy migration.
4. Tạo fixture.
5. Thực hiện test.
6. Thu log khi failure.
7. Xóa container và volume tạm.

### 5.3. Container không tự động tạo ra production fidelity

Container database có thể giống engine production nhưng khác:

- Cấu hình memory và connection pool.
- Storage class và disk latency.
- Replication, failover và backup.
- Network policy và TLS.
- Phiên bản extension.
- Tải đồng thời và kích thước dữ liệu.

Container rất hữu ích cho kiểm tra có thể tái lập, nhưng không tự chứng minh hiệu năng hoặc hành vi của cụm production.

### 5.4. Cô lập container

Để tránh test ảnh hưởng lẫn nhau:

- Tạo database/schema riêng theo job hoặc worker.
- Dùng port và network không xung đột.
- Seed dữ liệu xác định.
- Đặt resource limit hợp lý.
- Dọn container và volume sau khi chạy.
- Giữ log khi failure trước khi dọn.

## 6. Môi trường gần production (production-like environment)

Production-like environment là môi trường được cấu hình để phản ánh các đặc tính quan trọng của production, nhưng sử dụng dữ liệu, quyền và dependency an toàn cho kiểm thử.

Có thể bao gồm:

- Cùng phiên bản runtime và service image.
- Cùng topology triển khai hoặc mô hình tương đương.
- Cấu hình reverse proxy, TLS và network policy gần production.
- Database engine và schema tương thích.
- Message broker, cache và identity provider tương đương.
- Feature flag và timeout được kiểm soát.
- Dữ liệu tổng hợp có kích thước và phân bố đại diện.
- Logging, metrics và tracing như khi vận hành.

### 6.1. Khi nào cần môi trường gần production?

- Kiểm tra cấu hình triển khai và wiring.
- Xác minh authentication/authorization xuyên nhiều thành phần.
- Kiểm tra timeout, retry, circuit breaker và failover.
- Kiểm tra migration hoặc tương thích phiên bản.
- Đánh giá hiệu năng với tải đại diện.
- Kiểm tra rollout, health check và khả năng phục hồi.
- Xác minh logging, tracing và cảnh báo.

### 6.2. Vì sao production-like thường chậm hơn?

- Cần deploy nhiều service.
- Phải chờ tài nguyên và namespace.
- Cần seed dữ liệu lớn hoặc chuẩn bị identity.
- Có nhiều bước đồng bộ và health check.
- Test chạy qua network và dependency thật.
- Điều tra failure cần đối chiếu nhiều log/trace.

### 6.3. Tránh drift giữa test và production

Môi trường gần production vẫn có thể lệch theo thời gian. Cần quản lý bằng:

- Infrastructure as Code.
- Image và version được pin.
- Cấu hình có version.
- Contract và schema validation.
- Kiểm tra drift định kỳ.
- Release rehearsal hoặc deployment verification.

Không nên chỉnh tay một môi trường staging rồi giả định nó luôn đại diện cho production.

## 7. Contract test: kiểm tra thỏa thuận giữa các service

Contract test xác minh hai phía giao tiếp tuân theo một hợp đồng đã thống nhất. Nó giúp phát hiện sai lệch về request, response, event schema hoặc semantics mà không cần chạy toàn bộ hệ thống trong mọi lần kiểm tra.

### 7.1. Consumer và provider

- **Consumer:** service hoặc client sử dụng API/event.
- **Provider:** service cung cấp API/event.
- **Contract:** cấu trúc và hành vi mà hai bên cùng cam kết.

Ví dụ, Checkout service gọi Inventory service:

~~~json
{
  "productId": "P-100",
  "quantity": 2
}
~~~

Consumer kỳ vọng response:

~~~json
{
  "available": true,
  "remaining": 8
}
~~~

Contract test có thể xác minh:

- Tên field và kiểu dữ liệu.
- Field bắt buộc/tùy chọn.
- Status code và error schema.
- Quy tắc tương thích khi thêm field.
- Semantics của quantity, availability và lỗi.

### 7.2. Consumer-driven contract

Trong consumer-driven contract testing, consumer mô tả những tương tác mà nó cần và provider xác minh implementation của mình đáp ứng các tương tác đó.

Quy trình khái quát:

1. Consumer tạo contract từ các request/response được sử dụng.
2. Contract được lưu hoặc publish.
3. Provider chạy verification trên implementation.
4. Pipeline báo nếu provider thay đổi làm contract không còn đúng.
5. Hai nhóm thống nhất versioning hoặc migration khi cần.

### 7.3. Contract test không thay thế integration test

Contract test có thể chứng minh hai phía đồng ý về schema và tương tác được mô tả. Nó không tự chứng minh:

- Network, DNS và TLS production hoạt động.
- Deployment wiring đúng.
- Database transaction đúng.
- Hiệu năng đạt yêu cầu.
- Toàn bộ business workflow hoàn tất.

Vì vậy, contract test thường nằm giữa unit test và integration/E2E về phạm vi, nhưng vị trí thực tế tùy kiến trúc.

### 7.4. Contract của event/message

Với message broker, contract có thể gồm:

- Event type và version.
- Schema và field bắt buộc.
- Partition/key hoặc ordering assumption.
- Idempotency và duplicate handling.
- Retry/dead-letter semantics.
- Compatibility khi consumer và producer deploy lệch thời điểm.

Một JSON schema hợp lệ chưa chắc đã chứng minh semantics của event đúng. Cần test quy tắc xử lý và tương thích phiên bản.

## 8. So sánh các môi trường thực thi

| Môi trường/cách chạy | Feedback latency | Fidelity điển hình | Phát hiện tốt | Giới hạn chính |
|---|---|---|---|---|
| Unit test với dependency giả | Rất thấp | Thấp với hạ tầng | Logic, điều kiện, giá trị biên | Có thể bỏ sót lỗi tích hợp |
| Component test | Thấp đến trung bình | Trung bình trong ranh giới component | Mapping nội bộ, orchestration | Chưa đại diện toàn hệ thống |
| Integration test với container | Trung bình | Cao cho dependency được container hóa | Query, transaction, protocol, adapter | Khác topology/tài nguyên production |
| Contract test | Thấp đến trung bình | Cao với hợp đồng giao tiếp | Schema và compatibility | Không chứng minh deployment/network |
| E2E trên test environment | Cao hơn | Cao cho hành trình đã lắp ghép | Workflow xuyên service và UI | Chậm, khó chẩn đoán, có thể flaky |
| Production-like/staging | Cao | Cao theo cấu hình và topology được mô phỏng | Config, deploy, security boundary, performance rehearsal | Tốn tài nguyên, dữ liệu và quản trị |
| Production verification/canary | Không phải feedback trước phát hành | Cao nhất cho điều kiện vận hành thật | Hành vi dưới traffic thật có kiểm soát | Có rủi ro; cần guardrail và rollback |

Production verification không thay thế test trước phát hành. Nó là lớp xác nhận có kiểm soát sau hoặc trong triển khai, cần giới hạn phạm vi, theo dõi và khả năng rollback.

## 9. False confidence: khi test xanh nhưng rủi ro vẫn còn

False confidence là cảm giác an toàn vượt quá bằng chứng thực tế. Một bộ test có thể xanh nhưng không đại diện cho điều kiện mà phần mềm sẽ gặp.

### 9.1. Mock quá mức

Unit test mock payment gateway luôn trả APPROVED. Test xác minh checkout chuyển đơn sang PAID. Nhưng provider thật có thể trả PENDING, DECLINED, 429 hoặc response schema mới.

Cách giảm rủi ro:

- Test các kết quả dependency quan trọng bằng stub.
- Có contract test cho schema và semantics.
- Có integration test với sandbox hoặc adapter thật.
- Có E2E cho hành trình thanh toán chính.

### 9.2. Môi trường lệch production

Test dùng database nhẹ trong bộ nhớ, trong khi production dùng PostgreSQL với transaction và isolation khác. Test xanh không chứng minh query, locking hoặc migration sẽ hoạt động giống production.

Cách giảm rủi ro:

- Chạy integration test với cùng engine hoặc engine tương thích.
- Kiểm tra migration và transaction quan trọng.
- Dùng production-like rehearsal cho thay đổi rủi ro cao.

### 9.3. Dữ liệu không đại diện

Test chỉ dùng 3 bản ghi nhỏ trong khi production có hàng triệu bản ghi và nhiều quan hệ. Query có thể đúng về logic nhưng chậm hoặc hết tài nguyên khi tải thật.

Cách giảm rủi ro:

- Sinh dữ liệu tổng hợp theo phân bố đại diện.
- Kiểm tra index và query plan.
- Chạy performance test với quy mô phù hợp.
- Bảo vệ dữ liệu thật và tuân thủ quyền riêng tư.

### 9.4. Thiếu kiểm tra cấu hình và quyền

Test local dùng một service account có quyền rộng. Production dùng role hạn chế, secret rotation và network policy. Test xanh có thể che giấu lỗi authorization hoặc cấu hình.

Cách giảm rủi ro:

- Test role và quyền theo least privilege.
- Kiểm tra cấu hình triển khai.
- Xác minh secret/config được inject đúng.
- Dùng môi trường gần production cho ranh giới bảo mật.

### 9.5. Chỉ có một E2E smoke

Một E2E happy path xanh không chứng minh các nhánh từ chối, retry, timeout, dữ liệu biên và recovery đều đúng.

Cách giảm rủi ro:

- Unit test cho logic và nhánh.
- Contract/integration test cho dependency.
- E2E cho hành trình và các rủi ro xuyên hệ thống.
- Test negative và resilience có chủ đích.

## 10. Feedback latency và khả năng chẩn đoán

Một test chậm nhưng có log tốt đôi khi hữu ích hơn một test nhanh nhưng không thể hiểu failure. Tuy vậy, thời gian chẩn đoán cũng là một phần của chi phí phản hồi.

### 10.1. Đo cả thời gian chạy và thời gian hành động

Có thể theo dõi:

- Thời gian từ commit đến kết quả đầu tiên.
- Thời gian chờ runner.
- Thời gian test suite.
- Tỷ lệ failure có thể tái hiện.
- Thời gian trung bình để phân loại failure.
- Thời gian từ failure đến fix được xác minh.
- Tỷ lệ false alarm/flaky.

### 10.2. Làm cho test chậm dễ điều tra

- Log rõ test ID và bước đang chạy.
- Dùng correlation ID xuyên service.
- Lưu request/response đã mask.
- Thu screenshot, browser trace hoặc HAR khi phù hợp.
- Lưu container/service log khi integration test thất bại.
- Ghi build, environment, seed và dữ liệu fixture.
- Dọn tài nguyên sau khi đã thu artifact cần thiết.

### 10.3. Tránh tối ưu sai số đo

Không chỉ tối ưu tổng thời gian suite nếu phần lớn thời gian là queue hoặc provisioning. Cần biết độ trễ nằm ở đâu trước khi thay đổi kiến trúc test.

## 11. Lựa chọn theo rủi ro

Mức fidelity nên tăng theo rủi ro và loại lỗi cần phát hiện, không theo thói quen hoặc số lượng test mong muốn.

### 11.1. Các yếu tố rủi ro

- Tác động nếu hành vi sai.
- Khả năng xảy ra.
- Mức độ khó phát hiện trước production.
- Số service hoặc boundary liên quan.
- Tần suất thay đổi.
- Độ phức tạp của dependency.
- Khả năng rollback hoặc phục hồi.
- Yêu cầu pháp lý, bảo mật hoặc dữ liệu.

### 11.2. Ma trận lựa chọn

| Rủi ro/tình huống | Unit | Contract | Integration | E2E/production-like |
|---|---|---|---|---|
| Hàm tính phí đơn giản | Ưu tiên | Không cần thường xuyên | Chỉ khi có boundary | Chọn một số journey |
| Thay đổi API giữa hai service | Logic liên quan | Ưu tiên | Kiểm tra adapter | Smoke nếu ảnh hưởng hành trình |
| Migration database | Logic chuyển đổi | Không đủ | Ưu tiên | Rehearsal nếu rủi ro cao |
| Phân quyền liên service | Kiểm tra policy | Kiểm tra auth contract | Kiểm tra identity integration | E2E theo vai trò quan trọng |
| Payment flow | Nhánh và quyết định | Provider contract | Sandbox/adapter | E2E cho hành trình chính |
| Timeout/retry/circuit breaker | State logic | Error contract | Fault injection | Resilience rehearsal |
| Hiệu năng truy vấn lớn | Không đủ | Không đủ | Dữ liệu đại diện | Performance/staging |

Ma trận là gợi ý, không phải quy tắc cứng. Một thay đổi có rủi ro cao có thể cần nhiều lớp bằng chứng.

### 11.3. Thay đổi nhỏ nhưng rủi ro cao

Một dòng code thay đổi quyền truy cập hoặc tính phí có thể cần kiểm thử rộng hơn một refactor lớn nhưng không đổi hành vi. Độ lớn diff không phải thước đo duy nhất để chọn test.

### 11.4. Tăng fidelity theo ranh giới bị tác động

Nếu thay đổi chỉ nằm trong pure function, unit test có thể là tín hiệu chính. Nếu thay đổi schema API, thêm contract test. Nếu thay đổi transaction hoặc adapter, thêm integration test. Nếu thay đổi deployment topology, quyền, network hoặc luồng end-to-end, cần production-like verification.

## 12. Thiết kế pipeline nhiều tầng

Một pipeline tốt đưa tín hiệu nhanh lên trước và giữ các lớp kiểm tra fidelity cao ở những điểm phù hợp.

~~~mermaid
flowchart TD
    A["Thay đổi code"] --> B["Lint, static checks và unit tests"]
    B --> C["Contract tests"]
    C --> D["Integration tests với dependency container"]
    D --> E["Build artifact và deploy test"]
    E --> F["E2E smoke / journey tests"]
    F --> G["Production-like rehearsal theo rủi ro"]
    G --> H["Phát hành có guardrail và theo dõi"]
~~~

### 12.1. Vòng lặp local

Mục tiêu là phản hồi gần như tức thì:

- Lint và static analysis.
- Unit test của module đang sửa.
- Component test nhỏ.
- Test dữ liệu biên liên quan.

Không nên yêu cầu developer khởi động toàn bộ staging cho mỗi thay đổi nhỏ nếu có lớp kiểm tra nhanh đủ chứng minh logic.

### 12.2. Pull request

Chạy các kiểm tra có giá trị cao trước khi merge:

- Unit suite.
- Contract tests.
- Integration tests cho database và adapter liên quan.
- Security/static checks.
- Một số E2E smoke quan trọng.

Có thể chia job song song, nhưng phải giữ fixture và dependency được cô lập.

### 12.3. Main branch, nightly hoặc pre-release

Chạy phạm vi rộng hơn:

- Nhiều biến thể cấu hình.
- E2E journey.
- Dữ liệu lớn hơn.
- Compatibility matrix.
- Fault injection/resilience.
- Performance và production-like rehearsal theo thay đổi.

### 12.4. Không để tầng chậm trở thành nơi duy nhất phát hiện lỗi

Nếu mọi lỗi logic đơn giản chỉ được phát hiện trong E2E suite 30 phút, feedback latency tăng và chẩn đoán khó. Chuyển các quy tắc xác định được xuống unit/contract/integration test phù hợp.

### 12.5. Giữ test có tính đại diện

Pipeline không cần chạy mọi tổ hợp môi trường ở mọi commit. Có thể dùng risk-based selection, nhưng cần lịch chạy mở rộng và theo dõi các cấu hình ít được kiểm tra để tránh vùng mù kéo dài.

## 13. Ví dụ tổng hợp: thay đổi luồng thanh toán

Giả sử nhóm thay đổi cách checkout xử lý kết quả từ payment provider. Provider có thể trả APPROVED, DECLINED hoặc PENDING; webhook có thể đến chậm hoặc lặp.

### 13.1. Câu hỏi và rủi ro

- Đơn có bị chuyển PAID khi provider chưa xác nhận không?
- Webhook lặp có tạo charge/refund trùng không?
- Response schema mới có tương thích với adapter không?
- Timeout có làm người dùng gửi lại và tạo giao dịch thứ hai không?
- Cấu hình sandbox/production có khác nhau không?

### 13.2. Chọn test theo lớp

| Lớp | Ví dụ test | Bằng chứng |
|---|---|---|
| Unit | APPROVED chuyển sang PAID; DECLINED giữ trạng thái từ chối; PENDING giữ chờ | State transition và assertion |
| Contract | Adapter hiểu đúng schema và error code provider | Contract verification |
| Integration | Ghi payment/order và xử lý webhook trong database test | Transaction, unique key, state |
| E2E | Người mua thanh toán sandbox và thấy trạng thái đơn | Hành trình UI/API |
| Production-like | Kiểm tra secret, TLS, callback routing, timeout và observability | Cấu hình, trace, health |

### 13.3. Tối ưu feedback

Khi sửa logic mapping, unit test chạy ngay. Khi thay đổi DTO hoặc schema provider, contract test chạy trong PR. Khi sửa transaction hoặc idempotency, integration test chạy với database thật. Trước phát hành, E2E và production-like rehearsal xác minh wiring và callback.

### 13.4. Tránh false confidence

Nếu unit test chỉ dùng mock provider trả APPROVED, nhóm chưa kiểm tra DECLINED, PENDING, timeout hoặc schema thật. Nếu sandbox không giống production ở TLS, callback routing hoặc credential scope, cần ghi rõ giới hạn và có bước xác minh triển khai phù hợp.

## 14. Thực hành quản lý môi trường và dữ liệu

### 14.1. Version hóa môi trường

Ghi lại:

- Image/container version.
- Runtime và framework.
- Database engine/version.
- Migration version.
- Service build/commit.
- Cấu hình không nhạy cảm.
- Feature flag.
- Contract/schema version.

Không ghi secret vào report hoặc repository. Chỉ lưu reference an toàn nếu cần truy vết cấu hình.

### 14.2. Dữ liệu test đại diện nhưng an toàn

- Dùng dữ liệu tổng hợp có quan hệ thực tế.
- Có dữ liệu nhỏ cho unit và integration.
- Có tập dữ liệu lớn hơn cho performance.
- Có vai trò và quyền khác nhau.
- Có dữ liệu biên và trạng thái hiếm.
- Không sao chép dữ liệu cá nhân thật nếu không có cơ sở và biện pháp bảo vệ.

### 14.3. Reset và cô lập

Test môi trường chung dễ xung đột khi nhiều job cùng tạo order hoặc user. Dùng namespace theo run ID, schema riêng, tenant test hoặc fixture ID duy nhất. Cleanup cần giới hạn đúng dữ liệu do test tạo.

### 14.4. Tạo lại môi trường

Infrastructure as Code và container definition giúp giảm khác biệt giữa máy local và CI. Tuy vậy, cần xác minh resource limit, network và storage vì container trên laptop có thể hoạt động khác runner hoặc cluster.

## 15. Những lỗi thường gặp khi cân bằng tốc độ và fidelity

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ chạy unit test | Bỏ sót contract và wiring | Bổ sung contract/integration/E2E theo rủi ro |
| Chỉ dựa vào E2E | Feedback chậm, failure khó chẩn đoán | Đẩy logic xuống unit và boundary test |
| Mock mọi dependency | False confidence | Giữ test với adapter/dependency thật |
| Coi container giống production hoàn toàn | Bỏ sót topology, tải và config drift | Xác minh các chiều fidelity còn thiếu |
| Staging được cấu hình thủ công | Environment drift | Version hóa và tự động hóa provisioning |
| Chạy full suite cho mọi thay đổi | CI chậm và tốn tài nguyên | Chọn lớp test theo phạm vi/rủi ro, chạy rộng định kỳ |
| Chỉ chạy test nhanh | Không kiểm tra lỗi tích hợp quan trọng | Bảo đảm pipeline có lớp fidelity cao |
| Dữ liệu test quá nhỏ | Bỏ sót vấn đề scale và phân bố | Dùng dữ liệu đại diện ở lớp phù hợp |
| E2E chỉ có happy path | Bỏ sót timeout, retry và từ chối | Thêm negative/resilience test có chọn lọc |
| Test môi trường chung không cô lập | Flaky và xung đột dữ liệu | Namespace và fixture riêng |
| Retry failure để làm pipeline xanh | Che giấu flaky hoặc defect | Giữ lần fail, lưu bằng chứng và điều tra |
| Chỉ đo thời gian thực thi | Bỏ qua queue và chẩn đoán | Đo end-to-end feedback latency |

## 16. Quy trình chọn mức fidelity cho một thay đổi

Khi nhận một thay đổi, có thể đi theo các bước:

1. Xác định hành vi và requirement bị tác động.
2. Liệt kê dependency và boundary liên quan.
3. Đánh giá tác động nếu hành vi sai.
4. Xác định loại lỗi có thể phát sinh: logic, contract, transaction, configuration, network, concurrency hay workflow.
5. Chọn test nhanh nhất có thể cung cấp bằng chứng đáng tin cho từng loại lỗi.
6. Bổ sung môi trường fidelity cao ở nơi test double không đủ.
7. Đưa test nhanh vào vòng local/PR và test rộng vào pipeline phù hợp.
8. Ghi rõ rủi ro chưa được kiểm tra.
9. Theo dõi feedback latency, flaky rate và thời gian chẩn đoán để cải tiến.

### 16.1. Câu hỏi quyết định

- Nếu chỉ chạy unit test, rủi ro nào còn chưa được kiểm tra?
- Nếu chạy integration test với container, dependency nào vẫn khác production?
- Có contract test để phát hiện breaking change không?
- E2E có đang kiểm tra hành trình quan trọng hay chỉ lặp lại logic đã được unit test?
- Môi trường gần production có cấu hình và dữ liệu đủ đại diện không?
- Test chậm có thể được chạy theo lịch hoặc chỉ trên thay đổi liên quan không?
- Khi failure xảy ra, nhóm có thể tìm nguyên nhân trong thời gian chấp nhận được không?

## 17. Checklist cân bằng phản hồi và fidelity

### Phản hồi

- [ ] Unit test cho logic và nhánh quan trọng chạy nhanh.
- [ ] Thời gian queue, build, provisioning và diagnosis được theo dõi.
- [ ] Failure có thông tin đủ để tái hiện.
- [ ] Test chậm được đặt ở pipeline phù hợp.

### Độ trung thực

- [ ] Các dependency quan trọng được kiểm tra bằng implementation thật ở ít nhất một lớp phù hợp.
- [ ] Contract của API/event được xác minh.
- [ ] Database, transaction và migration có integration test cần thiết.
- [ ] Cấu hình, quyền, network và TLS được kiểm tra theo rủi ro.
- [ ] Dữ liệu test đại diện nhưng không làm lộ dữ liệu nhạy cảm.
- [ ] Production-like environment có version và được kiểm tra drift.

### Chất lượng kết luận

- [ ] Không xem 100% unit pass là bằng chứng tích hợp đúng.
- [ ] Không xem một E2E smoke xanh là bao phủ mọi nhánh.
- [ ] Không mock chính dependency đang cần kiểm tra.
- [ ] Rủi ro còn lại được ghi rõ.
- [ ] Có chiến lược replay và xử lý flaky.

## 18. Bài tập vận dụng

### Bài tập 1 — Chọn lớp test cho tính phí

**Tình huống:** Nhóm thay đổi quy tắc miễn phí giao hàng theo tổng tiền, hạng thành viên và khu vực. Hãy đề xuất test ở các lớp và giải thích vì sao.

**Gợi ý đáp án:**

- Unit test cho các tổ hợp ngưỡng, hạng thành viên và khu vực vì logic có thể kiểm tra nhanh với dữ liệu xác định.
- Integration test nếu phí được lấy từ bảng cấu hình hoặc database để xác minh mapping và dữ liệu.
- Contract test nếu một service khác cung cấp vùng giao hàng hoặc hạng thành viên.
- E2E chọn một số hành trình quan trọng để xác minh phí hiển thị và tổng tiền checkout.

### Bài tập 2 — Container có đủ fidelity không?

**Tình huống:** Integration test chạy PostgreSQL trong container và PASS. Production dùng PostgreSQL cluster có replication, connection pool và storage khác.

Những rủi ro nào vẫn còn?

**Gợi ý đáp án:**

- Failover/replication.
- Locking và concurrency dưới tải.
- Pool exhaustion.
- Latency/storage.
- Cấu hình TLS/network.
- Version/extension drift.

Cần chọn production-like hoặc performance/resilience test cho các rủi ro này, không cần đưa toàn bộ vào mọi unit test.

### Bài tập 3 — Contract test hay E2E?

**Tình huống:** Provider đổi response field từ remaining sang availableQuantity. Consumer vẫn đọc remaining.

Test nào phát hiện sớm và test nào xác minh hành trình?

**Gợi ý đáp án:**

Contract test phát hiện provider không còn đáp ứng hợp đồng consumer yêu cầu. Integration test có thể xác minh adapter mapping. E2E xác minh hành trình checkout xuyên hệ thống sau khi contract và adapter được cập nhật.

### Bài tập 4 — Thiết kế pipeline

**Tình huống:** Một repository có 2.000 unit tests chạy 20 giây, 80 integration tests chạy 4 phút và 25 E2E tests chạy 18 phút. Developer phàn nàn feedback PR quá chậm.

Hãy đề xuất cách tổ chức mà vẫn giữ fidelity.

**Gợi ý đáp án:**

- Chạy unit và contract nhanh trước.
- Chạy integration song song với container/service cô lập.
- Chọn E2E smoke đại diện cho PR, chạy full E2E trên main/nightly hoặc trước release.
- Chạy production-like rehearsal theo thay đổi rủi ro cao.
- Đo queue/provisioning/diagnosis; không chỉ cắt test dựa trên thời gian.
- Theo dõi các test E2E không chạy ở PR để bảo đảm chúng vẫn chạy thường xuyên.

### Bài tập 5 — Nhận diện false confidence

**Tình huống:** Một payment service có 100% unit coverage. Tất cả test đều mock provider trả APPROVED. Nhóm muốn phát hành thay đổi adapter.

Hãy nêu ít nhất năm bằng chứng bổ sung cần có.

**Gợi ý đáp án:**

- Test DECLINED, PENDING, timeout và error response.
- Contract test cho schema/provider version.
- Integration test với HTTP adapter và sandbox.
- Kiểm tra idempotency và webhook lặp.
- E2E checkout sandbox.
- Xác minh credential, TLS, callback routing và timeout ở môi trường gần production.
- Kiểm tra logging/trace không lộ dữ liệu nhạy cảm.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Feedback latency là gì?  
**Đáp án:** Thời gian từ lúc thay đổi hoặc hành động phát triển đến khi người làm nhận được kết quả kiểm thử đủ tin cậy để hành động.

**Câu 2.** Environment fidelity là gì?  
**Đáp án:** Mức độ môi trường test phản ánh các đặc tính quan trọng của môi trường vận hành mục tiêu.

**Câu 3.** Vì sao unit test thường nhanh nhưng có fidelity hạ tầng thấp?  
**Đáp án:** Nó thường cô lập logic và thay dependency bằng fake/stub, nên không kiểm tra các đặc tính của database, network hoặc deployment thật.

**Câu 4.** Container có bảo đảm môi trường giống production không?  
**Đáp án:** Không. Container giúp cố định dependency nhưng có thể khác topology, resource, storage, network, replication và tải production.

**Câu 5.** Contract test kiểm tra điều gì?  
**Đáp án:** Xác minh consumer và provider tuân theo hợp đồng về request, response, event và semantics đã thống nhất.

**Câu 6.** Khi nào nên dùng production-like environment?  
**Đáp án:** Khi rủi ro liên quan đến cấu hình, topology, quyền, network, deploy, hiệu năng hoặc hành vi vận hành không thể được kiểm tra đầy đủ ở lớp hẹp hơn.

**Câu 7.** False confidence có thể xuất hiện khi nào?  
**Đáp án:** Khi test xanh nhưng không đại diện cho dependency, dữ liệu, cấu hình, tải hoặc workflow thực tế; ví dụ mock quá mức hoặc môi trường lệch production.

## Ghi nhớ

Phản hồi nhanh giúp phát hiện và sửa lỗi khi thay đổi còn mới; độ trung thực môi trường giúp phát hiện lỗi chỉ xuất hiện khi các thành phần, cấu hình và hạ tầng phối hợp gần điều kiện vận hành. Hai mục tiêu này không loại trừ nhau. Unit test phù hợp với logic và nhánh; contract test kiểm tra thỏa thuận giữa service; integration test xác minh adapter, dữ liệu và dependency thật; E2E và production-like test xác minh hành trình, cấu hình và rủi ro xuyên hệ thống.

Hãy chọn mức fidelity theo câu hỏi và rủi ro, dùng container để tạo dependency có thể tái lập, duy trì môi trường gần production cho các ranh giới quan trọng và đo toàn bộ feedback latency, kể cả queue và chẩn đoán. Đừng để mock quá mức, dữ liệu quá đơn giản hoặc staging bị drift tạo false confidence. Một chiến lược tốt đưa tín hiệu nhanh lên sớm, giữ các kiểm tra fidelity cao ở đúng nơi cần thiết và ghi rõ rủi ro còn lại trước khi phát hành.
