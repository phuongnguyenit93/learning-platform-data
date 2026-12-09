# Nhận diện cấu hình phức tạp, DSL vượt phạm vi và phụ thuộc ẩn

Một cấu hình dài chưa chắc là thiết kế tệ, và một DSL có nhiều toán tử chưa chắc đã vượt phạm vi. Vấn đề xuất hiện khi người đọc không còn mô tả được mục tiêu bằng khái niệm của miền nghiệp vụ, phải lần theo nhiều nhánh điều khiển để đoán kết quả, hoặc cần biết những trạng thái môi trường không được khai báo mới hiểu chương trình sẽ làm gì.

Review thiết kế khai báo cần nhận diện ba nhóm rủi ro:

1. **Cấu hình phức tạp:** dữ liệu cấu hình bắt đầu chứa quá nhiều nhánh, biểu thức, tham chiếu chéo và quy tắc ưu tiên; người vận hành khó biết giá trị hiệu lực là gì.
2. **DSL vượt phạm vi:** ngôn ngữ miền phát triển thành một ngôn ngữ lập trình tổng quát, có vòng lặp, trạng thái thay đổi, gọi dịch vụ và cơ chế điều khiển khó dự đoán.
3. **Phụ thuộc ẩn:** kết quả phụ thuộc clock, locale, environment variable, thứ tự đăng ký, schema runtime, feature flag, cache hoặc dịch vụ ngoài nhưng các yếu tố đó không nằm trong hợp đồng đầu vào.

Ba nhóm này thường đi cùng nhau. Một DSL quá rộng có thể tạo ra phụ thuộc ẩn; một cấu hình quá linh hoạt có thể trở thành chương trình điều khiển khó kiểm thử. Mục tiêu review là làm rõ ranh giới: phần nào là dữ liệu, phần nào là quy tắc, phần nào là cơ chế thực thi và những context nào có thể làm thay đổi kết quả.

## 1. Khi nào cấu hình khai báo bắt đầu trở nên phức tạp?

Cấu hình tốt mô tả trạng thái, lựa chọn hoặc tham số mà hệ thống cần dùng. Ví dụ:

~~~yaml
shipping:
  freeThreshold:
    amount: 500000
    currency: VND
  supportedMethods:
    - HOME
    - STORE_PICKUP
~~~

Người đọc có thể hiểu ngay ngưỡng miễn phí và các phương thức được hỗ trợ.

Cấu hình bắt đầu mang dáng dấp chương trình khi nó chứa nhiều biểu thức quyết định:

~~~yaml
shipping:
  freeThreshold:
    default: 500000
    byRegion:
      VN-NORTH:
        byCustomerTier:
          GOLD:
            expression: "subtotal - couponValue >= 300000"
          STANDARD:
            expression: "subtotal >= 700000 && isHoliday == false"
      VN-SOUTH:
        fallback: "global"
  rules:
    - when: "customer.age >= 18 && payment.status != null"
      then: "shipping.cost = calculateCost(order, warehouse, businessClock)"
~~~

Ví dụ này trộn dữ liệu, điều kiện, biểu thức, fallback và lời gọi hàm. Để biết ngưỡng cuối cùng, người review phải hiểu thứ tự ưu tiên, cách tính subtotal, nguồn clock, định nghĩa calculateCost và quy tắc khi thiếu region.

### Độ dài không phải tiêu chí duy nhất

Một danh sách 200 mã quốc gia có thể chỉ là dữ liệu. Một biểu thức ngắn như useCurrentWarehouse() có thể che giấu truy vấn mạng, quyền truy cập và state thay đổi.

Khi đánh giá cấu hình, hãy xem:

- Có bao nhiêu nguồn cấu hình cùng ảnh hưởng một giá trị?
- Có bao nhiêu nhánh hoặc ngoại lệ?
- Có tham chiếu chéo giữa các section không?
- Có expression hoặc function call không?
- Có phụ thuộc thứ tự khai báo không?
- Có default hoặc fallback không rõ nguồn không?
- Có thể xem giá trị đã resolve trước khi chạy không?
- Có thể kiểm tra hợp lệ mà không khởi động toàn bộ ứng dụng không?

Một file dài nhưng tuyến tính và có schema rõ có thể dễ review hơn một file ngắn chứa expression động.

## 2. Phân biệt dữ liệu cấu hình, policy và workflow

Ba loại nội dung này thường bị đặt chung trong YAML/JSON, nhưng chúng có trách nhiệm khác nhau.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Configuration data | Chọn giá trị và capability của hệ thống | Timeout, endpoint ID, supported methods |
| Policy/rule | Mô tả điều kiện và kết quả nghiệp vụ | Đơn hàng nào được miễn phí vận chuyển |
| Workflow/procedure | Mô tả các bước, thứ tự và xử lý lỗi | Gọi kho, giữ hàng, thu tiền, gửi xác nhận |

Nếu cấu hình chỉ chứa tham số, nên giữ nó như dữ liệu có schema và validation.

Nếu cần biểu diễn quy tắc nghiệp vụ có thể được đọc bởi người không viết code, DSL hẹp có thể phù hợp.

Nếu cần điều phối nhiều bước có side effect, retry, timeout, compensation và trạng thái tiến trình, nên dùng workflow engine hoặc application service với contract rõ. Cố nhét toàn bộ quy trình vào một biểu thức DSL thường khiến semantics khó hiểu.

### Câu hỏi phân loại nhanh

- Giá trị này có thể được thay đổi mà không đổi logic thực thi không? Nếu có, nó thường là configuration data.
- Nội dung này mô tả điều kiện nghiệp vụ và kết quả mong muốn không? Nếu có, nó có thể là policy.
- Nội dung này chỉ rõ phải gọi bước nào trước, xử lý lỗi ra sao và tiếp tục ở đâu không? Nếu có, đó là workflow/procedure.

Ranh giới không tuyệt đối. Điều quan trọng là người thiết kế phải nói rõ trách nhiệm của từng phần và engine nào chịu trách nhiệm thực thi.

## 3. Dấu hiệu cấu hình đang biến thành ngôn ngữ lập trình

Các dấu hiệu sau không tự động là lỗi, nhưng cần review kỹ khi xuất hiện nhiều cùng lúc:

- Nhiều tầng if/else lồng nhau.
- Biểu thức có toán tử số học, boolean và string phức tạp.
- Function call tùy biến không có contract rõ.
- Tham chiếu qua nhiều file hoặc nhiều key động.
- Biến được gán rồi dùng lại ở nơi khác.
- Vòng lặp hoặc recursion.
- Có state được cập nhật giữa các rule.
- Thứ tự rule ảnh hưởng kết quả.
- Có exception handling hoặc retry logic trong cấu hình.
- Có gọi API, database hoặc đọc file trực tiếp từ expression.
- Có template generation hoặc code injection.
- Một field thay đổi cách diễn giải field khác.

Một vài toán tử logic đơn giản có thể làm DSL hữu ích. Nhưng khi người đọc phải học thêm scope, mutation, control flow, exception và I/O, DSL có thể đã vượt mục tiêu ban đầu.

### Ví dụ về cấu hình có logic điều khiển

~~~yaml
rules:
  - id: rule-a
    when: "order.total > 500000"
    set:
      discount: 50000
  - id: rule-b
    when: "discount > 0"
    set:
      shippingFree: true
  - id: rule-c
    when: "shippingFree == true"
    set:
      auditTag: "special"
~~~

Nếu rule engine chạy tuần tự và mỗi rule nhìn thấy state được sửa bởi rule trước, thứ tự trở thành một phần semantics. Đổi thứ tự hoặc chạy song song có thể tạo kết quả khác.

Review cần hỏi:

- Các rule có độc lập không?
- Có phải mỗi rule chỉ tạo một kết luận hay nó sửa context dùng chung?
- Rule có thể chạy lặp không?
- Engine có bảo đảm thứ tự không?
- Nếu hai rule ghi cùng một field, ai thắng?
- Nếu một rule lỗi giữa chuỗi, state trước đó có được giữ không?

Nếu thứ tự và mutation là yêu cầu chính, mô hình workflow hoặc state machine có thể diễn đạt rõ hơn.

## 4. DSL vượt phạm vi: nhận diện bằng trách nhiệm của ngôn ngữ

DSL tốt có vocabulary gắn với một miền cụ thể. Ví dụ policy vận chuyển có thể nói:

~~~text
order is paid
customer belongs to GOLD tier
destination is in region VN-SOUTH
shipping method is HOME
~~~

Người đọc nghiệp vụ hiểu các khái niệm này mà không phải suy nghĩ về cấu trúc dữ liệu nội bộ.

DSL bắt đầu vượt phạm vi khi nó cố giải quyết mọi vấn đề như một general-purpose language:

- Tạo biến tùy ý và thay đổi biến.
- Định nghĩa hàm lồng nhau.
- Lặp qua collection với nhiều kiểu control flow.
- Truy cập file system hoặc network.
- Tạo thread hoặc future.
- Quản lý transaction.
- Bắt và ném exception tùy ý.
- Import module bất kỳ.
- Tạo object động hoặc reflection.
- Thực thi code do người dùng cung cấp.

Những tính năng này có thể cần trong một ngôn ngữ lập trình thật, nhưng làm tăng đáng kể gánh nặng về security, debugging, compatibility, performance và semantics.

### Một DSL nên trả lời một nhóm câu hỏi hữu hạn

Ví dụ DSL cho pricing:

- Điều kiện nào làm giá được áp dụng?
- Các mức giá được kết hợp theo quy tắc nào?
- Nếu hai policy cùng match, cách chọn là gì?
- Tiền tệ và rounding được xử lý ra sao?
- Khi dữ liệu thiếu, kết quả là false, unknown hay error?

Nếu người dùng cần viết thuật toán bất kỳ, có thể họ đang dùng sai công cụ. DSL nên tập trung vào phần miền nghiệp vụ cần diễn đạt và giao phần còn lại cho implementation có kiểm soát.

## 5. Đặt giới hạn năng lực cho DSL

Một DSL nên có capability surface nhỏ, có tài liệu và có thể kiểm thử.

### Vocabulary

Chỉ expose khái niệm nghiệp vụ cần thiết. Tránh cho phép tham chiếu trực tiếp mọi field nội bộ hoặc tên bảng database.

### Types

Định nghĩa rõ type như Money, Percentage, Duration, Date, Instant, Region và CustomerTier. Không dựa vào implicit coercion không được ghi trong contract.

### Operators

Chỉ cung cấp phép so sánh, logic và tập hợp cần cho miền. Quy định NULL, missing và lỗi type.

### Composition

Cho phép kết hợp rule theo cách có thể dự đoán. Nếu rule độc lập, engine nên giữ tính độc lập; nếu có priority, phải khai báo tie-breaker.

### Effects

Mặc định expression nên thuần. Nếu DSL có effect, khai báo effect type, quyền cần thiết, retry/idempotency và ranh giới transaction. Không nên để một hàm có tên như calculateEligibility âm thầm gửi request hoặc sửa database.

### Extensibility

Extension nên được đăng ký qua interface có version và capability rõ. Tránh cho plugin tùy ý thêm operator làm thay đổi precedence hoặc cách hiểu cú pháp cũ.

## 6. Phụ thuộc ẩn là gì?

Một phụ thuộc là ẩn khi nó có thể làm đổi kết quả nhưng không xuất hiện trong input contract hoặc execution context mà người vận hành có thể quan sát.

Ví dụ:

~~~java
boolean eligible(Order order) {
    return order.total().compareTo(
        currentThresholdFromRemoteConfig()
    ) >= 0
        && LocalDate.now().isBefore(campaignEndDate());
}
~~~

Hàm nhận một Order nhưng kết quả còn phụ thuộc:

- Remote configuration tại thời điểm gọi.
- Clock hệ thống và timezone mặc định.
- Campaign end date.
- Network và cache của remote config.

Hai lần gọi với cùng Order có thể cho kết quả khác. Nếu các context này không được ghi nhận, việc tái hiện lỗi rất khó.

### Phụ thuộc tường minh

Có thể làm rõ bằng cách truyền context:

~~~java
boolean eligible(
    Order order,
    EligibilityPolicy policy,
    EvaluationContext context
) {
    return order.total().compareTo(policy.threshold()) >= 0
        && context.businessDate().isBefore(policy.endDate());
}
~~~

EvaluationContext có thể chứa business date, timezone, currency rules, feature snapshot và schema version. Khi context được cố định, phép tính dễ kiểm thử và audit hơn.

## 7. Các nhóm phụ thuộc ẩn thường gặp

### Environment và deployment

- Environment variable.
- System property.
- Profile đang active.
- File cấu hình được mount.
- Secret/config server.
- Classpath và auto-configuration.
- Region hoặc zone của instance.

Hai instance cùng version code có thể chạy khác nhau vì config source hoặc profile khác nhau.

### Thời gian

- Clock hệ thống.
- Timezone mặc định.
- Locale và calendar.
- Event time so với processing time.
- DST và ngày lễ.
- Timer hoặc timeout.

Không gọi trực tiếp now() trong logic cần tái hiện. Truyền Clock hoặc timestamp context vào phép tính.

### Dữ liệu và schema

- Database snapshot.
- View hoặc stored procedure.
- Schema registry.
- Default do database áp dụng.
- Collation và character set.
- Dữ liệu tham chiếu được cập nhật độc lập.
- Data quality và missing fields.

Một query khai báo có thể giống hệt nhưng kết quả đổi khi dữ liệu hoặc schema nguồn đổi. Execution record cần xác định snapshot hoặc version thích hợp.

### Runtime và dependency injection

- Bean được chọn bởi Primary hoặc Qualifier.
- Profile/condition.
- Proxy, decorator và interceptor.
- Plugin/provider được load động.
- ServiceLoader hoặc classpath order.
- Cache và singleton state.

Tên interface trong code không chứng minh implementation nào thực sự được gọi.

### Thứ tự và concurrency

- Thứ tự collection không được bảo đảm.
- Hash iteration order.
- Parallel stream.
- Race condition.
- Shared mutable state.
- Retry và duplicate delivery.
- Scheduler và thread timing.

Nếu kết quả phụ thuộc thứ tự, thứ tự phải là một phần contract. Nếu không, implementation cần bảo đảm phép tính không nhạy với thứ tự.

### Feature flag và rollout

- Flag theo tenant.
- Flag theo phần trăm traffic.
- Flag được refresh giữa request.
- Version policy được pin theo customer.
- Fallback theo capability hoặc lỗi.

Ghi lại snapshot flag/version dùng cho từng execution nếu chúng ảnh hưởng kết quả.

### External side effects

- HTTP call.
- Database write.
- Message publish.
- File access.
- Email hoặc notification.
- Payment hoặc inventory reservation.

Nếu expression gọi những hành động này, việc retry, timeout và partial failure trở thành một phần semantics. Tách decision calculation khỏi effect execution thường giúp thiết kế rõ hơn.

## 8. Lập bản đồ dependency cho một đặc tả

Trước khi đánh giá một cấu hình hoặc DSL, hãy lập bản đồ những gì có thể làm thay đổi kết quả.

Ví dụ:

~~~text
ShippingPolicy
  |
  +--> Order schema version
  |
  +--> Customer tier mapping
  |
  +--> Business date + timezone
  |
  +--> Feature flag snapshot
  |
  +--> Currency/rounding rules
  |
  +--> DSL semantic profile
  |
  v
Policy evaluator
  |
  +--> Rule processor selection
  |
  +--> Execution engine/backend
  |
  v
Eligibility decision
  |
  v
Shipping action service
~~~

Sơ đồ giúp phân biệt decision với action. Evaluator tính eligibility; action service mới thực hiện thay đổi. Mỗi dependency cần có owner, version hoặc cách quan sát.

### Dependency register

| Dependency | Nguồn | Có thể đổi khi nào? | Cách cố định/quan sát |
|---|---|---|---|
| Order schema | Schema registry | Khi deploy schema | schema ID/version |
| Business date | Clock service | Mỗi ngày hoặc timezone | Injected clock + timezone |
| Currency rules | Reference data | Khi cập nhật tỷ giá/quy tắc | ruleset version |
| Feature flags | Flag provider | Runtime refresh | flag snapshot/version |
| Engine | Provider registry | Deploy hoặc capability change | engine/version/plan ID |

Nếu một dependency không có version rõ, hãy ghi giá trị đã resolve hoặc snapshot identifier phù hợp. Không nhất thiết phải lưu toàn bộ dữ liệu nguồn.

## 9. Tính xác định và khả năng tái hiện

Một phép tính khai báo dễ kiểm thử khi cùng specification, input và evaluation context cho cùng kết quả.

Có thể mô tả:

~~~text
result = evaluate(
    specification,
    inputSnapshot,
    evaluationContext,
    semanticProfile
)
~~~

Evaluation context nên chứa những thứ ảnh hưởng đến kết quả nhưng không thuộc payload chính, ví dụ:

- Business timestamp.
- Timezone.
- Locale nếu quy tắc dùng locale.
- Schema ID/version.
- Policy revision.
- Feature flag snapshot.
- Currency/rounding ruleset.
- Engine capability profile nếu selection ảnh hưởng semantics.

Nếu có random hoặc external lookup, truyền seed hoặc kết quả lookup đã snapshot. Nếu không thể cố định, ghi rõ rằng phép tính không deterministic và giới hạn nơi được dùng.

### Reproducibility record

~~~yaml
execution:
  specificationId: free-shipping
  specificationRevision: 12
  semanticProfileVersion: 1
  inputSnapshotId: order-snapshot-481
  context:
    businessDate: 2026-12-01
    timezone: Asia/Ho_Chi_Minh
    currencyRulesVersion: 4
    featureSnapshot: flags-2026-12-01-17
  engine:
    name: policy-engine
    version: 3.8
    planId: plan-71
~~~

Đây là ví dụ metadata. Chỉ lưu những thông tin thực sự cần để tái hiện và audit; tránh ghi payload hoặc secret nhạy cảm.

## 10. Phân biệt phụ thuộc tường minh với phụ thuộc ẩn

| Tường minh | Ẩn |
|---|---|
| Hàm nhận Clock | Gọi LocalDate.now() bên trong |
| Policy nhận FeatureSnapshot | Đọc flag provider toàn cục |
| Query nhận schema version | Dùng schema registry latest |
| Engine được chọn và ghi lại | Provider được chọn ngầm theo classpath |
| Currency được truyền trong Money | Suy currency từ locale máy |
| Input snapshot được pin | Đọc bảng đang thay đổi |
| Processor order được khai báo | Phụ thuộc thứ tự đăng ký bean |
| Action nằm sau decision | Rule tự gọi API và sửa state |

Không phải mọi dependency đều cần đưa thành tham số của một hàm. Có thể gom chúng vào một context object có schema rõ. Điều quan trọng là context được tạo ở boundary, được version hóa và có thể ghi nhận.

## 11. Review một cấu hình theo từng lớp

Đừng chỉ đọc file YAML từ trên xuống. Hãy kiểm tra theo các lớp sau.

### Shape và validation

- Có schema không?
- Field nào bắt buộc?
- Unknown field bị reject, ignore hay preserve?
- Enum và range có được kiểm tra?
- Default được áp dụng ở đâu?
- Có thể validate offline không?

### Resolution

- Nhiều file hoặc source có cùng khai báo key không?
- Thứ tự ưu tiên nguồn config là gì?
- Placeholder được resolve từ đâu?
- Profile hoặc environment override giá trị nào?
- Có thể xuất effective configuration đã redact không?

### Logic

- Có expression hoặc function call không?
- Có nhánh lồng nhau hoặc tham chiếu vòng không?
- Có rule nào ghi đè rule khác không?
- Kết quả có phụ thuộc thứ tự?
- Có thể chuyển logic thành policy có tên và test riêng không?

### Runtime

- Component nào đọc cấu hình?
- Bean/processor/engine nào được chọn?
- Có cache hoặc refresh?
- Có fallback?
- Có side effect?

### Operations

- Khi cấu hình sai, lỗi xuất hiện lúc startup hay lúc request?
- Có validation trước rollout không?
- Có rollback hoặc revision trước?
- Có audit ai thay đổi?
- Có metric cho invalid config, fallback và selection không?

## 12. Review một DSL theo từng lớp

### Domain fit

- Mỗi construct có tên gắn với khái niệm miền không?
- Người dùng mục tiêu có hiểu được không?
- Có cần biết class, table hoặc API nội bộ để viết rule không?
- Có biểu thức nào giải quyết bài toán ngoài phạm vi DSL không?

### Language surface

- Grammar có nhất quán?
- Precedence có rõ?
- Type system có tránh coercion mơ hồ?
- Error có chỉ source span?
- Có version và deprecation policy?

### Execution model

- AST/IR được xử lý thế nào?
- Engine nào có thể thực thi?
- Optimizer được phép biến đổi những gì?
- Có thứ tự evaluation được bảo đảm?
- Có giới hạn thời gian, bộ nhớ và độ sâu?

### Effects và security

- Expression có được phép gọi function nào?
- Function có thuần không?
- Quyền được kiểm tra ở đâu?
- Có thể sandbox?
- Retry có thể lặp side effect không?
- Có giới hạn tài nguyên?

### Compatibility

- Tài liệu cũ chạy trên engine mới có giữ semantics?
- Plugin mới có thể thêm operator phá vỡ grammar không?
- Có conformance suite?
- Có thể pin semantic profile và engine capability?

## 13. Dùng ví dụ để nhận diện DSL vượt phạm vi

### Ví dụ A: DSL mô tả policy

~~~text
policy free-shipping:
  when:
    order.paymentStatus is PAID
    AND customer.tier in [GOLD, PLATINUM]
    AND order.total >= 500000 VND
  decision:
    shippingEligible = true
~~~

Đây là DSL có vocabulary miền, biểu thức thuần và output quyết định rõ. Engine có thể parse, type-check, evaluate và trả decision.

### Ví dụ B: DSL đang điều khiển workflow

~~~text
policy free-shipping:
  let customer = callCustomerApi(order.customerId)
  if customer.tier == GOLD:
    reserveInventory(order.items)
    if reserveInventory.success:
      chargePayment(order.payment)
      sendEmail(order.customerId)
  else:
    retry:
      wait(2 seconds)
      reserveInventory(order.items)
~~~

Ví dụ B có remote I/O, mutation, nested control flow, retry, delay và nhiều side effect. Người review phải hiểu workflow state, transaction, compensation và idempotency mới đánh giá được kết quả.

Có thể tách:

1. Customer lookup adapter lấy snapshot customer.
2. Policy DSL tính eligibility thuần.
3. Workflow engine điều phối reserve, charge và notification.
4. Action service quản lý idempotency và compensation.

Tách như vậy tạo ranh giới rõ giữa quyết định và hành động.

## 14. Đánh giá mức độ phức tạp bằng tín hiệu

Không nên chỉ đếm số dòng hoặc số rule. Có thể dùng các tín hiệu định tính sau:

| Tín hiệu | Mức dễ review | Mức cần chú ý |
|---|---|---|
| Nhánh logic | Điều kiện độc lập, nông | Nhiều tầng lồng nhau, precedence khó đọc |
| Tham chiếu | Field miền có schema | Key động, lookup qua nhiều nguồn |
| Mutation | Output decision bất biến | Rule sửa state dùng chung |
| Function | Hàm thuần có type | Hàm I/O hoặc side effect không khai báo |
| Thứ tự | Kết quả không phụ thuộc order | Rule order hoặc registration order quyết định kết quả |
| Context | Input/context được pin | Clock, flag, locale hoặc config global |
| Error | Lỗi validation sớm | Fallback im lặng hoặc lỗi giữa execution |
| Version | Schema/semantics rõ | Dùng latest hoặc default ngầm |
| Security | Capability giới hạn | DSL có quyền truy cập rộng |

Một tín hiệu đỏ không nhất thiết buộc phải viết lại. Nó là điểm cần có lý do, test và owner rõ ràng.

### Thang review gợi ý

Có thể đánh giá từng nhóm theo ba mức:

- **0 — Rõ:** contract, owner và hành vi đều tường minh.
- **1 — Có điều kiện:** hiểu được nhưng cần tài liệu, test hoặc quan sát bổ sung.
- **2 — Không rõ:** có thể đổi kết quả mà không nhận ra, không tái hiện được hoặc không biết ai chịu trách nhiệm.

Không cộng điểm để tự động quyết định kiến trúc. Dùng thang này để ưu tiên thảo luận và yêu cầu bằng chứng.

## 15. Chuyển logic phức tạp về nơi phù hợp

Khi phát hiện cấu hình hoặc DSL quá phức tạp, không phải lúc nào cũng cần thay bằng code imperative. Có thể chia lại trách nhiệm.

### Tách constant và reference data

Danh sách mã vùng, mức phí và bảng ngưỡng nên là dữ liệu có schema, validation và version riêng. Đừng mã hóa chúng thành nhiều nhánh expression.

### Tách policy

Các quy tắc độc lập có thể thành policy có tên, revision, owner và test riêng. Một policy lớn có thể được compose bằng rule group rõ ràng.

### Tách adapter

Lookup customer, currency conversion và đọc feature flag nên nằm trong adapter có contract. Policy nhận dữ liệu đã chuẩn hóa.

### Tách workflow

Retry, wait, compensation, transaction và external action nên được điều phối bởi workflow/application service.

### Giữ engine nhỏ

DSL engine tập trung parse, validate, type-check, plan và evaluate. Không để engine trở thành service locator tổng quát hoặc nơi thực hiện mọi tác vụ của ứng dụng.

## 16. Kiểm tra dependency bằng test

### Unit test cho policy thuần

Đưa input và context cố định vào evaluator:

~~~java
EvaluationContext context = new EvaluationContext(
    LocalDate.of(2026, 12, 1),
    ZoneId.of("Asia/Ho_Chi_Minh"),
    featureSnapshot,
    currencyRulesV4
);

Decision decision = evaluator.evaluate(
    policyRevision12,
    orderSnapshot,
    context
);

assertEquals(Decision.ALLOW, decision);
~~~

Test này không cần gọi database hoặc feature provider trực tiếp.

### Contract test cho adapter

Kiểm tra adapter trả đúng type, nullability, version và error semantics. Ví dụ customer adapter phải phân biệt customer không tồn tại với lỗi network.

### Architecture test

Có thể kiểm tra:

- Package policy không phụ thuộc web controller.
- Evaluator không gọi repository trực tiếp.
- DSL function registry chỉ expose function đã duyệt.
- Workflow layer là nơi duy nhất gọi action gateway.
- Không có dependency vòng giữa policy module và adapter.

### Deterministic replay

Lưu input/context snapshot của một lỗi đã được phép giữ lại, sau đó chạy evaluator mới trên cùng snapshot. Replay giúp phân biệt bug logic với thay đổi dữ liệu hoặc môi trường.

### Test thứ tự và concurrency

Nếu kết quả được cam kết không phụ thuộc thứ tự, shuffle input và chạy song song để kiểm tra invariant. Nếu thứ tự là một phần contract, test thứ tự đó một cách tường minh.

## 17. Kiểm tra tĩnh và validation trước khi triển khai

Một pipeline CI có thể thực hiện:

1. Parse toàn bộ file cấu hình.
2. Validate schema và unknown fields.
3. Resolve reference và phát hiện vòng lặp.
4. Type-check DSL.
5. Kiểm tra function/capability allowlist.
6. Phát hiện function có effect trong expression thuần.
7. Kiểm tra version compatibility.
8. Chạy conformance và policy tests.
9. So sánh effective configuration với baseline đã duyệt.
10. Tạo diff dễ review trước khi publish.

Validation không nên cần production secret hoặc gọi side effect. Nếu cần capability của engine, dùng manifest hoặc registry snapshot đã được xác thực.

### Phát hiện cấu hình chết và ghi đè

Static analysis có thể phát hiện:

- Key không được component nào đọc.
- Key bị khai báo nhiều lần ở các nguồn có precedence không rõ.
- Placeholder không resolve được.
- Reference không tồn tại.
- Rule không bao giờ match.
- Hai rule xung đột.
- Function không còn được hỗ trợ.
- Version đã hết compatibility window.

Không phải mọi dead config đều có thể phát hiện tĩnh; dynamic lookup và plugin có thể cần runtime telemetry.

## 18. Quan sát runtime để tìm phụ thuộc chưa được khai báo

Runtime observability có thể phát hiện khác biệt giữa thiết kế và thực tế.

Ghi metadata có kiểm soát:

- Config revision và source.
- Policy ID/revision.
- Semantic profile.
- Input schema version.
- Evaluation context version.
- Selected processor/engine.
- Fallback reason.
- Execution duration và outcome.
- External dependency IDs hoặc versions.

Theo dõi các tín hiệu:

- Cùng policy revision nhưng kết quả phân tán giữa instance.
- Tỷ lệ fallback tăng sau rollout.
- Một processor chỉ chạy ở một profile.
- Cache hit trả kết quả cũ sau config refresh.
- Engine selection thay đổi theo request.
- Validation chỉ thất bại ở một region.

Đừng đưa raw payload hoặc high-cardinality IDs vào metric labels. Trace/log có kiểm soát phù hợp hơn cho thông tin nhận diện từng execution.

## 19. Một ví dụ review hoàn chỉnh

Giả sử nhóm có policy:

~~~yaml
shipping:
  threshold: 500000
  region: REGION_VALUE
  customerTier:
    source: customer-service
  expression: "order.total >= threshold && isHoliday() == false"
  fallback: "useDefaultWarehouse()"
~~~

### Những câu hỏi reviewer cần đặt ra

**Về cấu hình:** REGION_VALUE được lấy từ environment nào? Có override theo deployment không? threshold có currency không? Default warehouse được chọn theo tiêu chí nào?

**Về DSL:** isHoliday() đọc timezone nào và holiday calendar version nào? Hàm này thuần hay gọi service? Expression có được type-check trước khi deploy không?

**Về phụ thuộc:** customer-service có snapshot/version không? Khi service timeout, policy trả lỗi hay dùng dữ liệu cache? useDefaultWarehouse() có query database hoặc thay đổi state không?

**Về thực thi:** processor/engine nào chạy? Có fallback? Nếu hai instance có config khác nhau, có thể giải thích không?

### Một thiết kế rõ hơn

~~~yaml
policy:
  id: shipping-free-threshold
  revision: 12
  semanticProfileVersion: 1
  threshold:
    amount: 500000
    currency: VND
  supportedRegions:
    - VN-NORTH
    - VN-SOUTH
  customerTierSource: customer-snapshot-v3
  holidayCalendar: vn-holidays-2026
  warehousePolicy: default-warehouse-v2
~~~

Policy DSL có thể tham chiếu các giá trị đã resolve:

~~~text
order.total >= policy.threshold
AND customer.tier in policy.eligibleTiers
AND NOT calendar.isHoliday(context.businessDate)
~~~

Application boundary tạo context có version:

~~~text
EvaluationContext:
  businessDate = 2026-12-01
  timezone = Asia/Ho_Chi_Minh
  customerSnapshot = customer-snapshot-v3
  holidayCalendar = vn-holidays-2026
  warehousePolicy = default-warehouse-v2
~~~

Evaluator chỉ tạo Decision. Workflow sau đó mới chọn warehouse, reserve inventory và gửi thông báo.

Thiết kế này không loại bỏ mọi độ phức tạp. Nó làm cho từng phần có schema, owner, version và cách kiểm thử riêng.

## 20. Khi nào giữ cấu hình hoặc DSL phức tạp là hợp lý?

Không phải cứ phức tạp là phải tách. Một DSL giàu biểu thức có thể hợp lý khi:

- Người dùng miền thực sự cần tự mô tả policy.
- Ngôn ngữ có grammar và type system ổn định.
- Có sandbox và resource limits.
- Có versioning và compatibility contract.
- Có explain/debug tooling.
- Có conformance suite.
- Có owner cho function/plugin.
- Có cách tái hiện execution.

Một file cấu hình lớn cũng có thể hợp lý khi nó là danh sách dữ liệu, được sinh tự động, có schema, review diff và validation tốt.

Điều không hợp lý là để độ phức tạp tồn tại mà không có chủ sở hữu, contract hoặc khả năng giải thích.

## 21. Những phản biện sai thường gặp khi review

### YAML là declarative nên an toàn

YAML chỉ là serialization format. Một field có thể chứa expression, template, script hoặc function call. Tính khai báo phụ thuộc semantics của consumer, không phụ thuộc đuôi file.

### DSL chỉ là config

Khi DSL có grammar, type system, evaluation semantics và engine, nó là một ngôn ngữ. Cần quản lý version, security và compatibility như một language runtime.

### Chỉ cần đưa mọi thứ vào context object

Context object có thể trở thành một túi phụ thuộc khổng lồ. Chỉ đưa vào những dependency có liên quan, có type, owner và version rõ. Chia context theo domain nếu cần.

### Mọi function trong DSL đều phải pure

Một số DSL có thể cần effect. Khi đó phải khai báo effect capability, quyền, transaction và retry semantics. Pure-by-default là một giới hạn hữu ích, không phải quy tắc tuyệt đối cho mọi hệ thống.

### Chỉ cần unit test

Unit test không kiểm tra config resolution, bean selection, schema registry, external adapter hoặc concurrency. Cần kết hợp unit, contract, integration, architecture và replay tests.

### Nếu hai instance chạy cùng binary thì kết quả giống nhau

Config source, feature flag, locale, clock, data snapshot, cache và provider selection có thể khác nhau. Cần kiểm tra execution context thực tế.

## 22. Quy trình review từ đầu đến cuối

1. Xác định mục tiêu miền mà cấu hình/DSL đang mô tả.
2. Phân loại phần nào là configuration data, policy và workflow.
3. Liệt kê expression, function, reference và nhánh điều khiển.
4. Xác định state nào bị đọc hoặc ghi.
5. Lập dependency map gồm environment, time, data, runtime, order, flags và external effects.
6. Kiểm tra schema, default, type, unknown-field và version policy.
7. Xác định engine/processor/backend thực thi.
8. Kiểm tra tính thuần, determinism, resource limit và side-effect boundary.
9. Kiểm tra cách validate, explain, trace và replay.
10. Đề xuất tách adapter, policy hoặc workflow khi ranh giới đang bị trộn.
11. Viết test khóa semantics và dependency contract.
12. Đánh giá rollout, rollback và khả năng vận hành.

### Kết quả review nên ghi gì?

Một design review hữu ích ghi:

- Mục tiêu và phạm vi của DSL/configuration.
- Các thành phần thuộc data, policy và workflow.
- Các dependency có ảnh hưởng kết quả.
- Những dependency chưa version hóa hoặc chưa quan sát được.
- Rủi ro về semantics, security, performance và compatibility.
- Quyết định giữ nguyên, tách hoặc giới hạn capability.
- Owner và hành động tiếp theo.
- Test hoặc bằng chứng cần có trước khi rollout.

## 23. Checklist nhận diện cấu hình phức tạp, DSL vượt phạm vi và phụ thuộc ẩn

### Cấu hình

- Có schema và validation không?
- Có nhiều nguồn override cùng một key không?
- Giá trị hiệu lực có thể được xem và audit không?
- Default và fallback có được ghi rõ không?
- Có expression hoặc tham chiếu vòng không?
- Thứ tự khai báo có làm đổi kết quả không?

### DSL

- Vocabulary có gắn với miền nghiệp vụ không?
- Grammar, type và precedence có rõ không?
- Có control flow hoặc mutable state vượt nhu cầu không?
- Function registry có allowlist và owner không?
- Effect có được khai báo và giới hạn không?
- Có semantic profile và conformance suite không?

### Dependencies

- Clock, timezone và locale có tường minh không?
- Input có snapshot/schema version không?
- Feature flags và config revision có được ghi lại không?
- Bean, processor và engine selection có quan sát được không?
- Collection ordering và concurrency có được quy định không?
- External lookup và side effect có ranh giới rõ không?

### Vận hành

- Có thể replay một execution không?
- Có thể explain vì sao rule match hoặc bị loại không?
- Validation chạy trước publish/deploy không?
- Có metric cho fallback, error và selection không?
- Có rollback và compatibility window không?
- Có owner chịu trách nhiệm cho mỗi policy, adapter và extension không?

## Kết luận

Review cấu hình và DSL cần nhìn vào trách nhiệm và đường thực thi, không chỉ cú pháp hoặc số dòng. Cấu hình trở nên phức tạp khi nó chứa quá nhiều logic, tham chiếu chéo và quy tắc ưu tiên khó giải thích. DSL vượt phạm vi khi nó dần trở thành ngôn ngữ tổng quát với mutation, workflow và I/O không có giới hạn rõ. Phụ thuộc ẩn xuất hiện khi clock, environment, schema, feature flag, thứ tự, cache hoặc dịch vụ ngoài làm đổi kết quả mà không nằm trong execution context. Cách xử lý là phân tách configuration data, policy và workflow; giới hạn capability của DSL; truyền context có version; tách quyết định thuần khỏi side effects; và bổ sung validation, tracing, replay cùng contract tests. Khi mỗi dependency có owner và bằng chứng runtime, người review có thể đánh giá thiết kế theo semantics thực tế và dự đoán được tác động của thay đổi.
