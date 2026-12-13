# Bổ sung kiểm thử khi vấn đề có thể tái xuất hiện

Khi một lỗi đã được phát hiện và sửa, việc đóng finding chưa đủ để bảo đảm vấn đề sẽ không quay lại. Một thay đổi sau đó có thể vô tình khôi phục điều kiện gây lỗi, một nhánh ít được dùng có thể bị bỏ quên, hoặc một thành phần phụ thuộc có thể làm thay đổi hành vi. Nếu vấn đề có khả năng tái xuất hiện, nhóm nên bổ sung kiểm thử tự động để ghi lại điều kiện gây lỗi và xác nhận hành vi đúng trong những lần thay đổi tiếp theo.

Kiểm thử hồi quy (regression test) biến một bài học từ finding thành một điều kiện có thể kiểm tra lặp lại. Test tốt tái hiện được tình huống đã gây lỗi, thất bại khi lỗi còn tồn tại và đạt khi sửa đúng. Nó kiểm tra hợp đồng hoặc hành vi mà người dùng và thành phần gọi phụ thuộc vào, thay vì chỉ xác nhận cách triển khai nội bộ hiện tại.

Không phải mọi finding đều cần thêm một test riêng. Nhóm cần đánh giá khả năng tái xuất hiện, mức độ ảnh hưởng, độ ổn định của điều kiện và tầng kiểm thử phù hợp. Một test đơn vị nhỏ có thể bảo vệ một điều kiện biên; một lỗi do nhiều service phối hợp có thể cần integration test hoặc contract test. Mục tiêu là tạo bằng chứng đủ mạnh với chi phí thực thi và bảo trì hợp lý.

## 1. Khi nào một vấn đề có khả năng tái xuất hiện?

Một vấn đề có nguy cơ tái xuất hiện khi nguyên nhân gốc có thể được đưa trở lại bởi thay đổi mã, dữ liệu, cấu hình hoặc môi trường. Dấu hiệu thường gặp gồm:

- **Điều kiện lỗi có thể lặp lại:** đầu vào rỗng, giá trị biên, trạng thái bất thường hoặc thứ tự sự kiện cụ thể có thể xuất hiện lần nữa.
- **Quy tắc nghiệp vụ dễ bị thay đổi:** logic tính phí, quyền truy cập, giới hạn giao dịch hoặc chuyển trạng thái có thể bị sửa trong các PR sau.
- **Nhiều nơi cùng triển khai một quy tắc:** một bản sao đã được sửa nhưng bản khác vẫn có thể giữ lỗi.
- **Phụ thuộc hoặc hợp đồng có thể thay đổi:** API, database schema, message format hoặc phiên bản thư viện có thể làm điều kiện lỗi quay lại.
- **Lịch sử regression:** cùng loại lỗi đã xuất hiện nhiều lần hoặc sau những lần refactor tương tự.
- **Thiếu kiểm thử ở nhánh quan trọng:** finding nằm trên đường đi ít được thực thi hoặc test hiện tại chỉ kiểm tra trường hợp thông thường.
- **Thay đổi có phạm vi ảnh hưởng rộng:** một hàm hoặc module được nhiều luồng nghiệp vụ sử dụng nên sửa đổi sau này dễ ảnh hưởng caller khác.

Khả năng tái xuất hiện không chỉ phụ thuộc vào số lần lỗi đã xảy ra. Một lỗi nghiêm trọng có thể mới xảy ra một lần nhưng vẫn cần test nếu điều kiện gây lỗi dễ được tạo lại. Ngược lại, một cảnh báo chỉ do môi trường không ổn định và không thể tái hiện trong hành vi sản phẩm có thể cần biện pháp kiểm soát khác, chẳng hạn giám sát hoặc kiểm tra cấu hình.

### Phân biệt lỗi tái diễn và regression

- **Lỗi tái diễn (recurring defect):** cùng một nguyên nhân hoặc mẫu lỗi xuất hiện nhiều lần, có thể ở cùng hoặc khác vị trí.
- **Regression:** hành vi trước đây đúng bị phá vỡ bởi một thay đổi mới.
- **Finding tái xuất hiện:** scanner phát hiện lại một rule hoặc vấn đề tương tự; cần xác minh đó là cùng lỗi, lỗi mới hay thay đổi fingerprint.

Ba trường hợp có liên quan nhưng không hoàn toàn giống nhau. Một regression test thường được viết để ngăn một hành vi sai đã biết quay lại. Với lỗi tái diễn ở nhiều module, có thể cần test ở từng ranh giới hoặc một test dùng chung cho quy tắc chung.

## 2. Đánh giá có cần bổ sung test hay không

Trước khi viết test, hãy xác định test có thể ngăn loại lỗi nào và bằng chứng nào sẽ cho thấy test có giá trị.

| Tình huống | Khả năng tái xuất hiện | Hướng kiểm thử phù hợp |
|---|---|---|
| Bug do điều kiện biên trong hàm tính toán | Cao nếu đầu vào tương tự có thể xuất hiện | Unit test cho giá trị biên và trường hợp lỗi |
| Sai quyền truy cập ở endpoint | Cao nếu endpoint hoặc policy được thay đổi thường xuyên | Integration/API test qua lớp xác thực và phân quyền |
| Hai service hiểu message contract khác nhau | Có thể quay lại khi một bên thay đổi schema | Contract test giữa producer và consumer |
| Lỗi chỉ xảy ra khi nhiều request đồng thời | Có thể tái xuất hiện dưới tải hoặc thứ tự cụ thể | Concurrency test, integration test hoặc test có đồng bộ hóa xác định |
| Dependency mới thay đổi hành vi thư viện | Có thể xảy ra khi nâng phiên bản hoặc cấu hình | Integration/compatibility test tại ranh giới sử dụng thư viện |
| Lỗi do cấu hình triển khai sai | Có thể quay lại khi môi trường được tạo mới | Configuration validation, deployment test hoặc smoke test |
| Cảnh báo style không ảnh hưởng hành vi | Không nhất thiết cần test runtime riêng | Rule/linter/formatter tự động thường phù hợp hơn |

Hãy cân nhắc bốn câu hỏi:

1. Điều kiện gây lỗi có thể xuất hiện lại trong hoạt động bình thường hoặc trong thay đổi tương lai không?
2. Nếu lỗi quay lại, hậu quả với dữ liệu, bảo mật, dịch vụ hoặc người dùng là gì?
3. Có thể tái hiện điều kiện đó một cách ổn định bằng test không?
4. Test ở tầng nào có thể bắt lỗi với chi phí và độ mong manh thấp nhất?

Nếu rủi ro cao nhưng khó tái hiện bằng test tự động, đừng bỏ qua vấn đề. Có thể kết hợp test ở ranh giới khả thi với monitoring, alert, validation cấu hình hoặc quy trình vận hành.

## 3. Bắt đầu từ reproduction và nguyên nhân gốc

Một regression test đáng tin cậy thường bắt đầu bằng một reproduction nhỏ. Trước khi sửa lỗi, hãy ghi lại điều kiện đầu vào, trạng thái hệ thống, thao tác hoặc chuỗi sự kiện khiến lỗi xuất hiện.

Quy trình điều tra:

1. **Xác nhận finding:** kiểm tra commit, rule, log, stack trace, report hoặc phản ánh từ người dùng.
2. **Thu thập điều kiện:** lưu đầu vào, trạng thái trước thao tác, cấu hình liên quan và phiên bản phụ thuộc.
3. **Tạo reproduction:** tìm cách tái hiện lỗi bằng test nhỏ, script kiểm tra hoặc môi trường tái tạo được.
4. **Xác định nguyên nhân gốc:** phân biệt triệu chứng với điều kiện trong code, dữ liệu hoặc tương tác thành phần thực sự gây lỗi.
5. **Viết test trước khi sửa nếu khả thi:** xác nhận test thất bại với phiên bản lỗi.
6. **Sửa nguyên nhân:** thay đổi logic hoặc cấu hình cần thiết, giữ test làm bằng chứng.
7. **Chạy lại test:** xác nhận test đạt sau sửa và các test liên quan không bị ảnh hưởng.

### Test phải thất bại trước khi sửa

Nếu test mới vẫn đạt trên phiên bản mã có lỗi, test có thể không kiểm tra đúng điều kiện đã gây ra vấn đề. Khi có thể, hãy chạy test trên commit trước sửa hoặc tạm thời đảo ngược phần sửa trong một worktree/branch kiểm tra. Kết quả mong đợi là:

- Phiên bản có lỗi: test thất bại vì hành vi sai được quan sát.
- Phiên bản đã sửa: cùng test đạt vì hành vi đúng được khôi phục.

Không nhất thiết phải chạy test trên production hoặc môi trường có dữ liệu thật để chứng minh điều này. Dùng fixture và dữ liệu tổng hợp an toàn để tái hiện điều kiện.

## 4. Chọn đúng tầng kiểm thử

Test nên được đặt ở tầng thấp nhất có thể tái hiện đầy đủ nguyên nhân và bảo vệ được hợp đồng cần giữ. Tầng thấp thường chạy nhanh, dễ chẩn đoán và ít phụ thuộc môi trường. Nhưng nếu lỗi nằm ở tương tác giữa nhiều thành phần, unit test đơn lẻ có thể không bắt được nó.

| Tầng test | Phù hợp khi | Ví dụ |
|---|---|---|
| Unit test | Nguyên nhân nằm trong một hàm, lớp hoặc quy tắc thuần | Giá trị âm làm sai phép tính phí |
| Component test | Cần kiểm tra một thành phần cùng dependency giả lập hoặc cục bộ | Service bỏ qua lỗi trả về từ adapter |
| Integration test | Lỗi xuất hiện ở tương tác giữa service, database, queue hoặc framework | Transaction không rollback khi cập nhật thất bại |
| Contract test | Producer và consumer có thể hiểu khác nhau về API/message | Consumer không xử lý field mới hoặc enum mới |
| End-to-end test | Lỗi chỉ có thể xác nhận qua luồng người dùng xuyên nhiều lớp | Người dùng bị cấp quyền sai sau đăng nhập và chuyển vai trò |
| Configuration/deployment test | Nguyên nhân nằm ở cấu hình, biến môi trường hoặc cách triển khai | Feature flag mặc định bật nhầm ở môi trường production |

Một test end-to-end có thể chứng minh luồng tổng thể, nhưng thường chậm và khó chẩn đoán. Nếu nguyên nhân nằm ở một điều kiện trong hàm, unit test thường là lớp bảo vệ chính; có thể thêm một test tích hợp nếu cần xác nhận wiring hoặc hợp đồng giữa các thành phần.

## 5. Viết regression test tập trung vào hành vi

Test cần mô tả điều gì phải đúng trong điều kiện đã gây lỗi. Một cấu trúc phổ biến là Arrange–Act–Assert:

1. **Arrange:** chuẩn bị đầu vào, trạng thái và dependency cần thiết.
2. **Act:** thực hiện thao tác gây ra hành vi cần kiểm tra.
3. **Assert:** xác nhận kết quả, side effect hoặc trạng thái sau thao tác.

Ví dụ một lỗi tính phí khi đơn hàng đạt ngưỡng miễn phí giao hàng:

```typescript
describe("calculateShippingFee", () => {
  it("waives the fee when subtotal reaches the free-shipping threshold", () => {
    // Arrange
    const order = {
      subtotal: 100,
      isRemote: false,
    };

    // Act
    const fee = calculateShippingFee(order);

    // Assert
    expect(fee).toBe(0);
  });
});
```

Giả sử lỗi trước đây dùng `>` thay vì `>=`. Test tại đúng ngưỡng sẽ thất bại trước sửa và đạt sau sửa. Test không cần biết hàm dùng `if`, lookup table hay một policy object; nó bảo vệ hợp đồng nghiệp vụ rằng đơn hàng đạt ngưỡng được miễn phí.

### Chọn assertion có ý nghĩa

Một test chỉ gọi hàm và xác nhận không ném exception có thể bỏ qua kết quả sai. Assertion cần kiểm tra điều người dùng hoặc caller thực sự phụ thuộc vào:

- Giá trị trả về.
- Trạng thái dữ liệu sau thao tác.
- Message hoặc event được phát ra.
- Quyền truy cập được cho phép hoặc từ chối.
- Side effect có xảy ra đúng số lần hay không.
- Hệ thống có rollback hoặc giữ tính nhất quán khi lỗi không.

Không assert quá nhiều chi tiết nội bộ không thuộc hợp đồng. Nếu test phụ thuộc tên biến, thứ tự gọi helper hoặc cấu trúc private, refactor hợp lệ có thể làm test thất bại dù hành vi vẫn đúng.

## 6. Bao phủ điều kiện gây lỗi và các trường hợp lân cận

Regression test cần tái hiện trường hợp đã lỗi, nhưng đôi khi chỉ một input cụ thể là chưa đủ. Hãy xem điều kiện biên và các trường hợp lân cận để tránh sửa một ví dụ mà bỏ qua cả lớp lỗi.

Ví dụ với ngưỡng miễn phí giao hàng 100:

| Subtotal | Hành vi cần xác nhận |
|---:|---|
| 99.99 | Vẫn tính phí theo chính sách |
| 100.00 | Được miễn phí nếu điều kiện là lớn hơn hoặc bằng ngưỡng |
| 100.01 | Được miễn phí |
| 0 | Xử lý theo quy tắc đơn hàng rỗng hoặc không hợp lệ |
| Giá trị âm | Từ chối hoặc xử lý theo hợp đồng đầu vào |
| Không phải số / vô cực | Validation phải có hành vi được định nghĩa |

Không cần thêm mọi tổ hợp có thể. Chọn các trường hợp phân biệt rõ quy tắc, nhất là giá trị ngay dưới, tại và ngay trên ngưỡng, trạng thái null/empty, quyền khác nhau và lỗi dependency.

### Kiểm thử theo bảng dữ liệu

Khi một quy tắc có nhiều đầu vào và kết quả xác định, parameterized test giúp thể hiện các trường hợp trong một bảng:

```typescript
it.each([
  [99.99, 5],
  [100, 0],
  [100.01, 0],
])("calculates the fee for subtotal %s", (subtotal, expectedFee) => {
  expect(calculateShippingFee({ subtotal, isRemote: false })).toBe(expectedFee);
});
```

Giá trị trong ví dụ giả định chính sách giao hàng miễn phí từ 100 trở lên và phí nội địa là 5. Trong dự án thực tế, dùng hằng số hoặc fixture từ chính sách đã thống nhất để tránh test tự định nghĩa lại quy tắc sai.

## 7. Test phải phát hiện lỗi, không chỉ chạy qua dòng mã

Coverage tăng không tự chứng minh regression test có sức phát hiện. Một test có thể thực thi đúng dòng từng gây lỗi nhưng assertion yếu đến mức vẫn đạt khi lỗi quay lại.

Ví dụ, test sau không đủ mạnh:

```typescript
it("calculates shipping", () => {
  expect(() => calculateShippingFee(order)).not.toThrow();
});
```

Nếu hàm trả về 5 thay vì 0, test vẫn đạt. Test tốt hơn kiểm tra kết quả chính xác theo hợp đồng:

```typescript
it("waives shipping at the threshold", () => {
  expect(calculateShippingFee({ subtotal: 100, isRemote: false })).toBe(0);
});
```

### Kiểm tra sức mạnh của test

Có thể đánh giá test bằng các cách:

- Chạy trên phiên bản có lỗi để xác nhận test thất bại.
- Tạo một thay đổi nhỏ mô phỏng lỗi cũ (mutation) và kiểm tra test có bắt được không.
- Xem assertion có kiểm tra kết quả hoặc side effect quan trọng không.
- Review xem test có bỏ qua nhánh lỗi, giá trị biên hoặc trạng thái liên quan không.
- Kiểm tra test có thực sự chạy trong CI bắt buộc hay chỉ chạy cục bộ.

Mutation testing có thể thay đổi toán tử, giá trị trả về hoặc điều kiện để mô phỏng lỗi. Nếu mutation tương ứng với bug cũ vẫn sống sót (test vẫn đạt), bộ test có thể chưa bảo vệ được hành vi cần thiết. Mutation score không phải mục tiêu tuyệt đối; cần chọn mutation có liên quan và tránh tối ưu chỉ số một cách máy móc.

## 8. Trường hợp lỗi tái xuất hiện trong tương tác giữa các thành phần

Một lỗi có thể không nằm trong một hàm riêng mà xuất hiện do thứ tự gọi, transaction, retry hoặc thông điệp giữa service. Khi đó, test cần tái hiện tương tác ở ranh giới phù hợp.

### Ví dụ: webhook được gửi lặp

Một nhà cung cấp thanh toán có thể gửi lại cùng webhook khi không nhận được phản hồi. Nếu hệ thống xử lý mỗi lần nhận như một giao dịch mới, đơn hàng có thể bị ghi nhận thanh toán hai lần.

Test cần xác nhận tính idempotent:

```typescript
it("does not apply the same payment event twice", async () => {
  const event = paymentEvent({ id: "evt-123", orderId: "order-9" });

  await paymentWebhookHandler(event);
  await paymentWebhookHandler(event);

  expect(await paymentRepository.countSuccessfulPayments("order-9")).toBe(1);
});
```

Test này cần database test hoặc một adapter đủ thật để xác nhận ràng buộc idempotency. Nếu chỉ mock repository và kiểm tra hàm được gọi một lần, test có thể bỏ qua race condition hoặc unique constraint trong persistence layer.

### Ví dụ: rollback khi một bước thất bại

Nếu cập nhật tài khoản thành công nhưng ghi ledger thất bại, hệ thống có thể để lại trạng thái không nhất quán. Integration test nên mô phỏng lỗi ở bước thứ hai và xác nhận transaction rollback hoặc cơ chế bù trừ được thực hiện đúng.

Với lỗi đồng thời, tránh dùng `sleep` tùy ý để hy vọng tạo ra race condition. Dùng barrier, latch, controllable scheduler hoặc cơ chế đồng bộ của test framework để tạo thứ tự thực thi xác định. Test phải lặp lại ổn định trên CI.

## 9. Kiểm thử cho lỗi phụ thuộc, cấu hình và môi trường

Không phải mọi regression đều xuất phát từ source code. Dependency nâng phiên bản có thể thay đổi timeout, serialization hoặc cách xử lý lỗi. Cấu hình môi trường có thể làm một feature flag bật sai. Những trường hợp này cần test ở ranh giới nơi thay đổi có thể được quan sát.

Các lựa chọn gồm:

- **Contract test:** xác nhận định dạng request/response hoặc message mà thành phần phụ thuộc cam kết.
- **Compatibility test:** kiểm tra hành vi quan trọng khi nâng dependency hoặc runtime.
- **Configuration validation:** xác nhận biến môi trường, secret reference, feature flag và giá trị bắt buộc.
- **Smoke test:** xác nhận dịch vụ khởi động và các luồng quan trọng hoạt động trong môi trường đã triển khai.
- **Consumer-driven contract:** bảo vệ giả định của consumer về API do provider cung cấp.

Test không nên phụ thuộc vào dịch vụ bên ngoài không ổn định nếu có thể thay thế bằng sandbox hoặc contract fixture. Nhưng mock cũng không được tự định nghĩa lại hợp đồng. Khi cần xác nhận tương tác thật, giữ ít nhất một test tích hợp hoặc kiểm thử môi trường phù hợp.

## 10. Giữ regression test ổn định và dễ bảo trì

Test hồi quy chỉ hữu ích nếu nhóm tin tưởng kết quả. Flaky test (test lúc đạt lúc thất bại) làm giảm niềm tin và có thể khiến developer bỏ qua cảnh báo CI.

Các nguyên tắc:

- Dùng dữ liệu fixture nhỏ, rõ ràng và độc lập với dữ liệu production.
- Kiểm soát thời gian, timezone, random seed và clock khi chúng ảnh hưởng hành vi.
- Làm sạch trạng thái giữa các test; không phụ thuộc thứ tự chạy.
- Tránh gọi mạng hoặc dịch vụ dùng chung nếu test không nhằm kiểm tra tích hợp đó.
- Dùng assertion cụ thể nhưng không phụ thuộc chi tiết triển khai không thuộc hợp đồng.
- Không dùng retry để che flaky test mà chưa điều tra nguyên nhân.
- Thu thập log, seed và dữ liệu tái hiện khi test thất bại.
- Giữ thời gian chạy phù hợp với tầng test và mục đích của pipeline.

### Dữ liệu kiểm thử an toàn

Không sao chép dữ liệu cá nhân, token, secret hoặc thông tin thanh toán thật vào fixture. Tạo dữ liệu tổng hợp có cấu trúc tương đương và che thông tin nhạy cảm nếu cần dùng mẫu từ sự cố. Test phải có thể chạy lại mà không gây tác động đến khách hàng hoặc hệ thống bên ngoài.

## 11. Tích hợp regression test vào Continuous Inspection và CI

Sau khi bổ sung test, cần bảo đảm test thực sự được chạy trong luồng kiểm soát thay đổi. Một test chỉ tồn tại trong máy lập trình viên không bảo vệ được commit hoặc PR tiếp theo.

Một pipeline có thể gồm:

```mermaid
flowchart TD
    A[Finding được xác nhận] --> B[Tạo reproduction và regression test]
    B --> C{Test thất bại trên phiên bản lỗi?}
    C -- Không --> D[Review lại điều kiện và assertion]
    D --> B
    C -- Có --> E[Sửa nguyên nhân gốc]
    E --> F[Chạy test mục tiêu]
    F --> G[Chạy unit / integration suite liên quan]
    G --> H[Static analysis và coverage report]
    H --> I[Quality Gate đánh giá commit/PR]
    I --> J{Tất cả điều kiện đạt?}
    J -- Không --> K[Điều tra và sửa]
    K --> F
    J -- Có --> L[Review và merge theo chính sách]
    L --> M[Theo dõi finding và regression sau tích hợp]
```

### Chạy test theo tầng trong pipeline

- **Local/commit:** chạy test mục tiêu nhanh để phản hồi sớm.
- **Pull request:** chạy unit test, component test và integration test liên quan; tạo report coverage; chạy scanner theo profile.
- **Nhánh chính:** chạy bộ test rộng hơn, contract test và các kiểm tra bắt buộc.
- **Trước release hoặc sau deploy:** chạy smoke test và kiểm tra hành vi trên môi trường phù hợp.

Không phải test nào cũng cần chạy ở mọi commit. Hãy cân bằng tốc độ phản hồi và mức rủi ro. Tuy nhiên, regression test cho lỗi nghiêm trọng cần nằm trong một suite bắt buộc phù hợp, có owner và không bị bỏ qua âm thầm.

### Liên kết test với finding

Trong ticket hoặc finding record, ghi:

- Finding ID và rule ID liên quan.
- Commit hoặc release từng chứa lỗi.
- Điều kiện reproduction.
- Tên test hoặc suite bảo vệ hành vi.
- Tầng test và job CI thực thi.
- Bằng chứng test thất bại trước sửa và đạt sau sửa nếu có.
- Link đến run CI hoặc report xác nhận.

Liên kết này giúp người điều tra sau biết vì sao test tồn tại và hành vi nào nó đang bảo vệ.

## 12. Liên hệ regression test với Coverage và Quality Gate

Regression test có thể làm tăng coverage, nhưng mục tiêu chính là bảo vệ hành vi đã từng sai. Không nên thêm test chỉ để tăng tỷ lệ coverage nếu assertion không kiểm tra được nguyên nhân gốc.

Khi đánh giá kết quả:

- Xác nhận test chạy qua dòng/nhánh liên quan.
- Xác nhận assertion phát hiện được hành vi sai.
- Kiểm tra test được đưa vào suite bắt buộc.
- Xem coverage trên mã mới và phạm vi toàn dự án riêng biệt.
- Kiểm tra finding đã được scanner xác nhận fixed trên commit mới.
- Xem Quality Gate có đủ điều kiện và report để đánh giá hay không.

Quality Gate có thể yêu cầu coverage tối thiểu hoặc không có issue mới nghiêm trọng, nhưng gate không biết test có thật sự kiểm tra đúng bug nếu chỉ nhìn metric. Code review và test design vẫn cần đánh giá chất lượng assertion. Khi report thiếu, trạng thái phải là unknown/not evaluated hoặc xử lý theo chính sách, không coi là pass.

## 13. Khi nào test tự động không phải biện pháp duy nhất?

Một số vấn đề khó hoặc không thể tái hiện ổn định trong test thông thường:

- Lỗi chỉ xuất hiện do hạ tầng bên ngoài hoặc sự cố mạng hiếm.
- Lỗi phụ thuộc tải production, dữ liệu thực lớn hoặc thời gian chạy dài.
- Sự cố do thao tác vận hành hoặc cấu hình môi trường.
- Hành vi phụ thuộc một nhà cung cấp không có sandbox tương đương.
- Lỗi chỉ xảy ra ở thiết bị hoặc hệ điều hành đặc thù.

Trong các trường hợp này, vẫn cần lưu bài học và bổ sung biện pháp phù hợp:

- Test mô phỏng điều kiện ở ranh giới có thể kiểm soát.
- Validation cấu hình hoặc pre-deployment check.
- Monitoring, metric và alert để phát hiện sớm.
- Chaos/resilience test hoặc load test theo lịch.
- Runbook và bước kiểm tra vận hành.
- Contract test hoặc compatibility suite khi dependency thay đổi.

Không nên tạo một test giả lập quá xa thực tế rồi xem đó là bằng chứng đã loại bỏ rủi ro. Ghi rõ phần nào được test tự động, phần nào cần quan sát hoặc quy trình vận hành hỗ trợ.

## 14. Ví dụ quy trình hoàn chỉnh: lỗi quyền truy cập quay lại

Một endpoint cho phép người dùng xem chi tiết đơn hàng. Finding được xác nhận vì handler kiểm tra người dùng đã đăng nhập nhưng không kiểm tra người đó có sở hữu đơn hàng hay không. Sau khi sửa, nhóm đánh giá lỗi có khả năng tái xuất hiện vì nhiều endpoint dùng chung pattern truy vấn và code review trước đây đã bỏ sót điều kiện ownership.

Nhóm thực hiện:

1. Tạo fixture gồm hai người dùng và hai đơn hàng thuộc sở hữu khác nhau.
2. Viết API integration test: người dùng A xem được đơn của A.
3. Viết test âm: người dùng A không xem được đơn của B và nhận đúng status theo hợp đồng API.
4. Chạy test trên phiên bản lỗi để xác nhận test âm thất bại.
5. Sửa kiểm tra ownership tại lớp authorization/service phù hợp.
6. Chạy lại test, suite liên quan và scanner.
7. Kiểm tra các endpoint tương tự; nếu cùng quy tắc, cân nhắc test dùng chung ở ranh giới policy.
8. Liên kết test với finding và đưa suite vào required CI check.

Test cần kiểm tra kết quả truy cập và không rò rỉ dữ liệu đơn hàng, không chỉ kiểm tra endpoint trả về một status bất kỳ. Dữ liệu test là dữ liệu tổng hợp; không dùng thông tin khách hàng thật.

Sau đó, nếu một endpoint mới được thêm mà bỏ qua policy ownership, regression test ở tầng policy hoặc integration test có thể phát hiện lỗi. Nếu kiến trúc không dùng chung policy, cần test tương ứng ở các ranh giới riêng thay vì giả định một test duy nhất bao phủ mọi endpoint.

## 15. Những lỗi thường gặp khi bổ sung regression test

1. **Viết test sau sửa mà không xác nhận test thất bại trước sửa:** test có thể không tái hiện nguyên nhân.
2. **Chỉ kiểm tra code được gọi:** test không assert kết quả hoặc side effect quan trọng.
3. **Test quá sát implementation:** refactor hợp lệ làm test hỏng dù hành vi không đổi.
4. **Chọn sai tầng:** unit test không thể bắt lỗi wiring hoặc transaction giữa nhiều thành phần.
5. **Chỉ kiểm tra trường hợp lỗi duy nhất:** bỏ qua giá trị biên và các điều kiện lân cận.
6. **Dùng mock thay cho hợp đồng thật:** test tự xác nhận giả định của mock mà không kiểm tra tích hợp.
7. **Test không ổn định:** phụ thuộc thời gian, thứ tự, random hoặc dịch vụ bên ngoài.
8. **Không đưa test vào CI:** test tồn tại nhưng không được chạy khi code thay đổi.
9. **Tăng coverage nhưng không tăng khả năng phát hiện lỗi:** tối ưu metric thay vì bảo vệ hành vi.
10. **Dùng dữ liệu production nhạy cảm:** tạo rủi ro riêng trong môi trường kiểm thử.
11. **Đóng finding mà không chạy phân tích mới:** không có bằng chứng xác nhận issue đã được xử lý.

## 16. Checklist trước khi đóng finding có regression test

- [ ] Finding và nguyên nhân gốc đã được xác nhận.
- [ ] Điều kiện gây lỗi được mô tả và có reproduction ổn định.
- [ ] Test kiểm tra hành vi hoặc hợp đồng, không chỉ chi tiết triển khai.
- [ ] Test thất bại trên phiên bản có lỗi hoặc có bằng chứng tương đương.
- [ ] Test đạt sau khi sửa nguyên nhân gốc.
- [ ] Các giá trị biên và nhánh lân cận quan trọng đã được xem xét.
- [ ] Test được đặt ở tầng phù hợp với nguyên nhân.
- [ ] Test ổn định, độc lập và dùng dữ liệu an toàn.
- [ ] Test được thực thi trong CI phù hợp và có owner.
- [ ] Coverage report và Quality Gate được đánh giá trên đúng commit.
- [ ] Finding được liên kết với test, CI run và bằng chứng sau sửa.
- [ ] Có monitoring hoặc biện pháp vận hành bổ sung nếu test không thể bao phủ đầy đủ.

## 17. Nguyên tắc thực hành

- Ưu tiên regression test khi điều kiện gây lỗi có thể xuất hiện lại và hậu quả đáng kể.
- Bắt đầu từ reproduction và nguyên nhân gốc, không viết test chỉ dựa trên mô tả triệu chứng.
- Khi có thể, chứng minh test thất bại trước sửa và đạt sau sửa.
- Chọn tầng test thấp nhất có thể bảo vệ đầy đủ hành vi cần kiểm tra.
- Assert kết quả, quyền, trạng thái hoặc side effect có ý nghĩa với caller.
- Bao phủ điều kiện gây lỗi cùng các giá trị biên và nhánh liên quan.
- Giữ test xác định, độc lập, nhanh phù hợp và an toàn về dữ liệu.
- Đưa regression test vào CI và liên kết nó với finding nguồn.
- Dùng coverage như tín hiệu; đánh giá chất lượng assertion và sức mạnh phát hiện lỗi riêng.
- Kết hợp test tự động với monitoring, validation và runbook khi rủi ro không thể tái hiện đầy đủ.

Khi một vấn đề có thể tái xuất hiện, regression test là cách lưu lại điều kiện gây lỗi và biến bài học thành kiểm tra lặp lại. Test có giá trị khi nó phát hiện được hành vi sai, xác nhận hành vi đúng sau sửa và được chạy trong quy trình CI mà nhóm tin cậy. Kết hợp test ở đúng tầng với finding, coverage report và Quality Gate giúp nhóm giảm nguy cơ lỗi quay lại mà không biến coverage thành mục tiêu hình thức.
