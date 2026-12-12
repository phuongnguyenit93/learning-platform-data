# Phát hiện tập lựa chọn rỗng hoặc bỏ sót consumer đang hoạt động

Trong **Pact provider verification**, một bài test chỉ đáng tin nếu nó **thực sự nhận được những Pact cần xác minh**. Việc cấu hình `@PactBroker`, chạy JUnit 5 và thấy pipeline báo `BUILD SUCCESS` chưa đủ: nếu bộ lọc phiên bản chọn **không có Pact nào**, hoặc chọn **chỉ một phần consumer đang hoạt động**, provider có thể được phát hành mà chưa từng kiểm tra những hợp đồng quan trọng nhất.

Vấn đề này đặc biệt nguy hiểm với hệ Java/Spring có nhiều ứng dụng tiêu thụ chung một API, nhiều branch, môi trường production/staging, mobile clients còn dùng phiên bản cũ và các pipeline Pact Broker hoạt động độc lập. Một thay đổi phá vỡ `checkout-service` có thể không bị phát hiện nếu provider verifier vô tình chỉ tải Pact của `mobile-app`. Một bài xác minh trả về **0 interaction** cũng có thể trông “xanh” tùy cách test runner và CI diễn giải trạng thái, dù không có bằng chứng tương thích nào mới được tạo.

Bài thuộc chương **Chọn hợp đồng** trong mô-đun **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: thực hành Pact, Pact Broker và Spring Cloud Contract với Java/Spring, cô lập dữ liệu, quản lý phiên bản, phát hiện breaking changes và CI/CD.

**Mục tiêu:** Nhận diện tập lựa chọn hợp đồng rỗng, phát hiện việc bỏ sót consumer thực sự cần hỗ trợ, xây dựng các chốt kiểm tra trước/sau provider verification, phân biệt lỗi selector với lỗi tương thích, và duy trì bằng chứng triển khai đáng tin trong Pact Broker.

> **Nguyên tắc cốt lõi:** Không được suy luận “tương thích” chỉ vì những Pact **được chọn** đều PASS. Trước hết phải chứng minh **tập Pact được chọn đáp ứng phạm vi consumer cần bảo vệ**. `0 Pact` hoặc `0 interaction` cần được xử lý rõ ràng; `MISSING` khác `PASS`.

## 1. Tình huống: provider CI xanh khi checkout vẫn bị hỏng

Giả sử `order-service` phục vụ hai ứng dụng:

- `checkout-service` gọi `GET /orders/{id}` và cần trường `totalAmount`.
- `mobile-app` cũng gọi API đó nhưng chỉ dùng `id` và `status`.

Ở production:

| Ứng dụng | Phiên bản đang hoạt động | Pact consumer → provider |
|---|---|---|
| `checkout-service` | `c101` | checkout → order, yêu cầu `totalAmount` |
| `mobile-app` | `m205` | mobile → order, không yêu cầu `totalAmount` |
| `order-service` | `p310` | Provider hiện tại |

Build mới `order-service p311` đổi response từ:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

thành:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "amount": 125000
}
```

Provider CI chỉ chọn Pact `mobile-app m205`; verification với mobile **PASS** vì mobile không dùng trường bị đổi. Kết quả tổng hợp là “1 Pact, all passed”, nhưng `checkout-service c101` **không được chọn**. Nếu triển khai `p311`, checkout có thể lỗi.

**Đây là lỗi phạm vi lựa chọn hợp đồng, không phải lỗi matcher**: matcher của checkout không hề được chạy, nên không có cơ hội phát hiện breaking change.

### Ba trạng thái khác nhau

1. **Selected = 0:** Không có hợp đồng nào được lấy cho provider verification.
2. **Selected > 0 nhưng thiếu active consumer:** Một số hợp đồng được kiểm tra, nhưng không đủ phạm vi bảo vệ.
3. **Selected đầy đủ nhưng verification FAIL/MISSING:** Đã xác định đúng phạm vi; cần xử lý mismatch hoặc thiếu bằng chứng.

Mỗi trạng thái đòi một hướng điều tra khác nhau.

## 2. Các khái niệm phải xác định trước khi viết selector

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Pacticipant** | `checkout-service`, `order-service` | Danh tính ứng dụng trong Pact Broker |
| **Consumer** | `checkout-service` | Bên mô tả những tương tác cần từ provider |
| **Provider** | `order-service` | Bên phải đáp ứng những tương tác đó |
| **Consumer version** | `c101` | Phiên bản consumer công bố Pact |
| **Provider version** | `p311` | Phiên bản provider thực sự được verify |
| **Pact content** | Body, request, matching rules | Nội dung hợp đồng; có thể trùng giữa các consumer versions |
| **Selector** | Chọn deployed/released, main branch, version cụ thể | Quy tắc truy vấn Pact từ Broker |
| **Selected Pact set** | Kết quả resolver tải về | Những hợp đồng đã được chọn cho một lần verify |
| **Expected active consumers** | checkout c101, mobile m205 | Những ứng dụng/phiên bản cần được hỗ trợ ở môi trường đích |
| **Verification result** | PASS/FAIL/MISSING | Bằng chứng cho cặp nội dung Pact/provider version |
| **Environment** | `production` | Bối cảnh những phiên bản đang hoặc sẽ cùng tồn tại |

**Pact được chọn không đồng nghĩa Pact đã được xác minh.** Đọc được file/hợp đồng chỉ là đầu vào. Provider verification còn phải thực thi interactions và publish kết quả tương ứng.

**Consumer có Pact trong Broker không mặc nhiên đang hoạt động.** Ngược lại, consumer đang hoạt động có thể **chưa từng publish Pact** — tình huống này còn nguy hiểm hơn việc chọn sai một Pact đã có.

## 3. Luồng dữ liệu từ consumer đến cổng deploy

```mermaid
flowchart TD
    C["Consumer test tạo Pact"] --> P["Publish Pact kèm consumer version"]
    P --> B["Pact Broker"]
    D["Deployment/release records"] --> A["Danh sách consumer cần hỗ trợ"]
    B --> S["Selectors của provider"]
    A --> G{"Phạm vi chọn đã đủ?"}
    S --> G
    G -->|"Rỗng hoặc thiếu"| X["BLOCK: điều tra selector và inventory"]
    G -->|"Đủ"| V["Provider verification"]
    V --> R{"Interactions chạy và có kết quả?"}
    R -->|"0 hoặc thiếu"| Y["BLOCK: điều tra wiring/coverage"]
    R -->|"Đủ"| U["Publish verification đúng provider version"]
    U --> B
    B --> Q["can-i-deploy cho environment đích"]
```

Có ít nhất **ba chốt độc lập**:

- **Chốt lựa chọn:** Có đủ Pact liên quan chưa?
- **Chốt thực thi:** Verifier có chạy interaction thật không?
- **Chốt triển khai:** Những cặp consumer/provider versions cần cùng tồn tại đã có bằng chứng tương thích chưa?

Chỉ nhìn exit code của một bước `mvn test` hoặc `gradle test` không thay thế ba câu hỏi này.

## 4. Tập rỗng không có nghĩa tất cả đều tương thích

Giả sử test report có:

```text
Provider verification: SUCCESS
Pacts resolved:        0
Interactions executed: 0
Failures:              0
```

Không có lỗi vì **không có điều gì được kiểm thử**. Trong logic toán học, “mọi phần tử của tập rỗng đều thỏa điều kiện” có thể đúng, nhưng trong **kiểm chứng triển khai** nó không phải bằng chứng rằng `order-service` đáp ứng hợp đồng checkout và mobile.

Hãy phân biệt:

- **Không có test failure:** verifier không ghi nhận mismatch.
- **Có verification evidence:** đã chạy test cần thiết cho những Pact cụ thể.
- **Đủ bằng chứng để deploy:** những tổ hợp version cần hỗ trợ đều được xem xét trong môi trường mục tiêu.

Ba mệnh đề này **không tương đương**.

Một số bản runner/plugin có thể lỗi khi không tìm thấy Pact, bản khác có thể báo thành công hoặc bỏ qua test; do đó chính sách CI nên có **assertion rõ** thay vì dựa hoàn toàn vào hành vi mặc định có thể khác theo phiên bản công cụ.

## 5. Khi nào tập rỗng có thể hợp lệ?

Không nên xây quy tắc cứng “mọi provider phải có ít nhất một consumer” mà không xét bối cảnh.

Ví dụ có thể hợp lệ:

- Service mới chưa có consumer, đang trong giai đoạn giới thiệu API.
- Job chạy trên feature branch chưa được publish Pact phù hợp.
- Provider chỉ phục vụ một giao diện chưa dùng Pact, trong khi contract verification được bật trước để chuẩn bị.
- Một môi trường thử nghiệm chưa có ứng dụng nào được ghi nhận là deployed/released.

Tuy nhiên, **rỗng hợp lệ phải là một ngoại lệ được xác nhận**, không phải đường mặc định “mặc kệ nếu không có Pact”.

Ví dụ chính sách:

```text
IF expected active contract consumers > 0
   AND selected Pact coverage = 0
THEN BLOCK

IF expected active contract consumers = 0
   AND service is explicitly approved as greenfield
THEN allow "no contract to verify"
     but do NOT report "all consumers verified"
ELSE investigate missing inventory/selection
```

Cần phân biệt “không có consumer thực sự” với “danh sách consumer bị mất vì lỗi đồng bộ deployment hoặc quyền truy cập Broker”.

## 6. Chọn thiếu khác chọn rỗng: trường hợp dễ bỏ lọt hơn

Một job chỉ tải được Pact của mobile:

```text
expected active:
  checkout-service c101
  mobile-app m205

selected:
  mobile-app m205

verification:
  mobile-app m205 -> PASS
```

Đây là trường hợp **selected set không rỗng**, vì vậy một guard kiểu `selectedCount > 0` sẽ **không bắt được lỗi**.

Cần so sánh **tập consumer/versions phải hỗ trợ** với **tập thực sự được chọn hoặc được chứng minh tương thích**. Nếu checkout c101 vắng mặt, job chưa đủ bằng chứng dù mobile pass.

### Một ma trận minh họa

| Consumer ở production | order p310 (đang chạy) | order p311 (candidate) |
|---|---|---|
| checkout c101 | PASS | **NOT SELECTED / UNKNOWN** |
| mobile m205 | PASS | PASS |

Bảng là **dữ liệu giả định**, không phải trạng thái chính xác mà mọi màn hình Broker sẽ hiển thị. `NOT SELECTED` là lỗi quan sát **của lần chạy**; `UNKNOWN/MISSING` là tình trạng **thiếu bằng chứng** cho tổ hợp cần hỏi.

Không thể tự suy “PASS cho mobile” thành “PASS cho checkout”.

## 7. Xác định tập consumer đang hoạt động bằng nguồn nào?

Tập cần bảo vệ không nên được tạo bằng cách đơn giản lấy “mọi consumer từng publish Pact”. Một tổ chức có thể có các client đã nghỉ hưu, feature branches và Pact cũ được lưu để audit.

Các nguồn tham chiếu hợp lý:

1. **Deployment records của Pact Broker:** những versions đã được ghi nhận deployed trong environment đích.
2. **Release records:** ứng dụng phân phối như thư viện, desktop/mobile có thể còn nhiều phiên bản được hỗ trợ; cách ghi nhận release phải phản ánh chính sách đó.
3. **Nền tảng deploy:** Kubernetes, CD system, release registry, inventory kiểm soát được những artifact thực sự đang chạy.
4. **Chính sách hỗ trợ client:** mobile/mobile SDK hoặc partner integration không được cập nhật đồng loạt; có thể phải hỗ trợ nhiều versions.
5. **Thông tin quan sát runtime:** telemetry về các client versions đang được sử dụng khi có khả năng ghi nhận đáng tin.

**Không lấy “latest main” thay cho “active production”**, vì consumer main mới nhất có thể chưa triển khai. Ngược lại, một client cũ vẫn có thể hoạt động mặc dù nhánh code phát triển đã tiến xa hơn.

Nguồn nào được coi là chuẩn cần được nhóm thống nhất. Pact Broker chỉ đánh giá chính xác khi deployment/release records được cập nhật đầy đủ và đúng version.

## 8. Định nghĩa active cần đủ cả phiên bản và mối quan hệ

Giả sử `checkout-service c101` đã deploy production, nhưng phiên bản đó **không gọi** `order-service` nữa vì đã chuyển sang một provider khác. Một bộ kiểm tra chỉ so danh sách **mọi ứng dụng đang chạy** với Pact của order sẽ báo thiếu giả.

Tập kỳ vọng nên mô tả **các quan hệ hợp đồng thật sự cần bảo vệ**:

```text
environment: production
provider: order-service
required consumer relations:
  - checkout-service c101 -> order-service
  - mobile-app m205       -> order-service
```

Mỗi phần tử mang ít nhất:

- Tên consumer pacticipant.
- Version/nhóm phiên bản phải hỗ trợ.
- Provider đang được tiêu thụ.
- Nguồn chứng cứ rằng quan hệ đó còn hiệu lực.
- Khi cần, **Pact content identity** tương ứng.

**Active consumer** khác với **active Pact relationship**. Một app còn chạy nhưng không còn dùng provider không nhất thiết thuộc yêu cầu kiểm tra của provider đó; cần có bằng chứng chứ không tự xóa nó khỏi danh sách.

## 9. Vì sao version mới nhất trên branch thường chưa đủ?

Giả sử:

```text
checkout c101  deployed production, uses totalAmount
checkout c102  latest main, uses amount
checkout f777  feature branch, tests discountAmount
```

Nếu provider chọn Pact “latest main” của checkout, nó nhận `c102`. Nhưng production đang có `c101`, nên một thay đổi bỏ `totalAmount` có thể bị bỏ lọt.

Nếu selector chọn “latest overall”, có thể nhận Pact `f777`, vốn chưa phải consumer production cần bảo vệ.

**Branch metadata** nói phiên bản thuộc dòng phát triển nào; **deployment/release metadata** nói những phiên bản nào đang cần tương thích trong môi trường thực.

Khi xây tập chọn, cần xác định hai mục đích khác nhau:

- **Bảo vệ môi trường hiện tại:** Pact của các consumer deployed/released liên quan.
- **Phản hồi sớm về thay đổi:** Pact mới nhất trên main hoặc branch đang phát triển.

Cả hai hữu ích, nhưng không nên dùng nhóm thứ hai **thay thế** nhóm thứ nhất.

## 10. Hiểu selector: nó là quy tắc chọn, không phải bằng chứng

Các selector Pact Broker có thể hỗ trợ những ý tưởng như:

- Chọn các consumer versions **đang deployed hoặc released**.
- Chọn latest consumer version trên **main branch**.
- Chọn một **branch cụ thể**.
- Chọn **matching branch** giữa consumer/provider trong luồng phát triển.
- Chọn một **version cụ thể** khi cần phối hợp release.
- Chọn versions ở một **environment** theo API/selector được phiên bản công cụ hỗ trợ.

Một cấu trúc minh họa thường thấy trong những API hỗ trợ consumer version selectors:

```json
[
  {
    "deployedOrReleased": true
  },
  {
    "mainBranch": true
  }
]
```

Cấu hình trên diễn tả **hai nhóm Pact muốn xem xét**: những versions đã được ghi nhận deployed/released và Pact mới nhất ở main của từng consumer phù hợp. Đây là **ví dụ về nội dung selector**, không phải một file cấu hình Java/Gradle có thể tự chạy. Đường dẫn cấu hình, field/annotation và hành vi chính xác phụ thuộc Pact Broker, Pact JVM/plugin và version đang dùng.

Những điểm cần tự kiểm tra:

1. `deployedOrReleased` có dùng dữ liệu **thực sự đã được ghi nhận** không?
2. `mainBranch` có trùng tên main branch được cấu hình cho các pacticipants không?
3. Các selector kết hợp theo phép hợp/tập chọn nào ở API đang dùng?
4. Selector có giới hạn theo provider pacticipant đúng không?
5. Kết quả trả về có bao gồm **những consumer versions cần cho môi trường đích** không?

**Không copy JSON selector sang `@PactBroker` một cách cơ học.** Dự án Pact JVM cần cấu hình selectors theo đúng annotation/properties/API đang hỗ trợ.

## 11. Các kiểu sai cấu hình khiến selected set rỗng

| Tình huống | Vì sao có thể trả 0 Pact? | Cách xác minh |
|---|---|---|
| Sai provider name | Pact được publish cho `order-service`, verifier hỏi `orders-service` | So tên pacticipant trong Pact và `@Provider` |
| Sai Broker URL | Pipeline trỏ nhầm môi trường Broker rỗng | Kiểm tra endpoint/account dự kiến |
| Consumer chưa publish Pact | Không có Pact nào cho provider được hỏi | Kiểm tra consumer test/publish step |
| Selector branch sai | Dùng `master` nhưng Pact ở `main` | So main branch thực tế và branch metadata |
| Chỉ chọn deployed/released | Chưa ghi nhận deployment hoặc release | Kiểm tra records và quy trình ghi nhận |
| Filter theo tag cũ | Pact versions mới chỉ có branch, không có tag cần tìm | Chuẩn hóa selector theo cơ chế đang dùng |
| Phạm vi environment sai | Production và staging bị đảo | Xác nhận environment name/cấu hình |
| Không có quyền đọc đúng resource | Token thiếu quyền hoặc service account sai | Phân biệt lỗi auth với tập rỗng |
| Pact bị publish dưới tên consumer/provider khác | Quy ước đặt tên không thống nhất | So Pacticipant names với service registry |
| Job feature chọn matching branch | Không có consumer branch tương ứng | Bổ sung main/active selectors khi phù hợp |
| Provider đã bị chuyển tên | Pact của consumer vẫn trỏ tên cũ | Có kế hoạch migrate pacticipant, không đổi tùy tiện |
| Lỗi resolver/download bị nuốt | Bước tích hợp biến network error thành “không có Pact” | Bắt lỗi và fail khi không truy vấn thành công |

**Không phải mọi trường hợp trong bảng sẽ biểu hiện là “0 Pact”.** Một số cấu hình/runtime sẽ báo 401/403, 404 hoặc exception. Điểm quan trọng là **phân biệt truy vấn thành công nhưng kết quả rỗng** với **truy vấn không hoàn tất**; cả hai không được diễn giải là provider tương thích.

## 12. Đọc thông tin tập chọn trước khi chạy verification

Một báo cáo kiểm tra tốt phải chỉ rõ:

```text
Provider under test:
  order-service @ p311

Pact Broker:
  broker instance/environment = expected broker

Selection policy:
  production active consumers
  + main-branch early feedback

Resolved contract coverage:
  checkout-service c101 -> order-service, Pact C-A
  mobile-app m205       -> order-service, Pact C-B
  checkout-service c102 -> order-service, Pact C-C (early feedback)

Unique Pact contents fetched: 3
Consumer relations covered:    3
```

Dữ liệu trên là **manifest minh họa do pipeline có thể ghi lại**, không phải định dạng output mặc định của Pact Broker CLI hay JUnit.

Thông tin cần lưu:

- Provider pacticipant/version candidate.
- Broker endpoint không kèm secret.
- Selector policy đang dùng.
- Tên các consumer được chọn, version và Pact content identity khi có.
- Danh sách quan hệ active bắt buộc.
- Danh sách thiếu so với tập kỳ vọng.
- Số interaction dự kiến và thực chạy (khi công cụ cung cấp).
- Kết quả PASS/FAIL/MISSING và provider version dùng khi publish.

Nếu log chỉ ghi “Pact verification passed” mà không biết **đã xác minh với ai**, người review release không thể đánh giá phạm vi bảo vệ.

## 13. Chốt 1 — Kiểm tra tập bắt buộc trước khi verify

Mô hình một tập kỳ vọng:

```text
EXPECTED_ACTIVE_RELATIONS = {
  (checkout-service, c101, order-service),
  (mobile-app, m205, order-service)
}
```

Tập được chọn:

```text
SELECTED_RELATIONS = {
  (mobile-app, m205, order-service)
}
```

Nếu xét trực tiếp theo những bộ ba này:

```text
MISSING = EXPECTED_ACTIVE_RELATIONS - SELECTED_RELATIONS

MISSING = {
  (checkout-service, c101, order-service)
}
```

Kết quả: **BLOCK** trước khi gọi đây là một đợt provider verification đủ phạm vi.

Nhưng trong Pact Broker thật, **nhiều consumer versions có thể dùng cùng Pact content** và resolver có thể tránh tải/verify trùng nội dung. Vì thế phép trừ trên là **mô hình quan hệ kỳ vọng**, không phải hướng dẫn cứng “phải tải một file riêng cho từng version”.

Một guard chính xác cần xem **Pact content nào đại diện cho version nào** và **verification evidence nào áp dụng được** theo Broker, thay vì lấy số lượng tệp tải về làm đại diện tuyệt đối.

## 14. Chốt 2 — Kiểm tra không chỉ số Pact mà cả số interaction thực thi

Ngay cả khi resolver tải được Pact, verifier vẫn có thể không chạy interaction vì:

- Test template không được JUnit 5 phát hiện.
- Sai `@Provider` hoặc nguồn Pact ở lớp test.
- Filter/annotation loại interaction cần thiết.
- `@TestTemplate` không có `PactVerificationInvocationContextProvider`.
- `context.verifyInteraction()` không được gọi.
- Job chỉ chạy test khác do Gradle/Maven include pattern.
- Message provider verification không tìm được `@PactVerifyProvider` method.
- HTTP provider target sai/không được đăng ký, dẫn đến lỗi trước khi so khớp.

Vì vậy cần xem **thực tế đã verify được gì**:

| Chỉ số | Ví dụ | Có đủ để kết luận? |
|---|---|---|
| Pacts resolved | `2` | Chưa; cần xem nguồn và phạm vi |
| Interactions discovered | `7` | Chưa; có thể chưa thực thi |
| Interactions executed | `7` | Chưa; cần xem kết quả |
| Verification failures | `0` | Có điều kiện; còn cần coverage và missing |
| Results published | `yes` | Cần xác minh đúng provider version |
| Required active relations covered | `2/2` | Phần quan trọng của phạm vi |
| can-i-deploy | PASS trong môi trường đích | Bằng chứng đủ theo dữ liệu Broker, không thay test ngoài Pact |

Một build có **0 failures và 0 interactions** không được xem giống build có **0 failures và 7 interactions**.

## 15. Chốt 3 — Đối chiếu với Matrix và khả năng deploy

Sau verification, Pact Broker có thể có:

| Cặp version cần hỗ trợ | Verification evidence |
|---|---|
| checkout c101 ↔ order p311 | MISSING |
| mobile m205 ↔ order p311 | PASS |

Nếu provider job chỉ chạy Pact mobile, Matrix vẫn thiếu checkout — hoặc một trạng thái chưa chứng minh tương thích theo cách Broker/CLI báo. `can-i-deploy` cho **order p311 → production** phải được sử dụng để truy vấn tập counterpart versions mà môi trường production cần, miễn thông tin deployment/release được duy trì chính xác.

Lệnh minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

**`can-i-deploy` không chạy lại Pact verification**. Nó đánh giá dữ liệu Pact, verification, version và deployment/release đã được ghi nhận; thiếu bằng chứng thích hợp phải được nhận diện chứ không tự biến thành PASS.

Nếu Broker không có thông tin về checkout c101 đang chạy, một câu trả lời can-i-deploy có thể không bảo vệ được phiên bản ấy. Đó là lý do **chốt inventory/deployment** và **chốt Broker** cần bổ trợ nhau.

## 16. Cảnh giác với số file: Pact content có thể được dùng lại

Giả sử:

```text
checkout c101 -> Pact content HASH-A
checkout c102 -> Pact content HASH-A
mobile m205   -> Pact content HASH-B
```

Ba consumer **versions** nhưng chỉ có **hai nội dung Pact khác nhau**.

Một implementation/Broker có thể dùng kết quả verification theo **Pact content** tương ứng để giảm kiểm tra lặp lại giữa các versions có cùng kỳ vọng, theo điều kiện được Broker hỗ trợ. Vì vậy:

- `3 active consumer versions` không bắt buộc bằng `3 Pact files được tải`.
- `2 selected Pact contents` chưa chắc thiếu version nào nếu các version chung content được quản lý đúng.
- Nhưng `2 Pact files` cũng **không chứng minh** có đủ checkout và mobile nếu thực ra cả hai file đều chỉ thuộc checkout.
- Mối liên hệ `consumer version ↔ Pact content ↔ provider version verification` mới là điều cần đối chiếu.

**Kết luận:** Guard bằng số lượng nên là lớp cảnh báo đầu tiên. Muốn xác nhận đầy đủ cần theo dõi **quan hệ phiên bản/hợp đồng**, nhất là khi Broker tối ưu hóa các Pact contents trùng nhau.

## 17. Một ví dụ sai: guard chỉ kiểm tra `Pact count > 0`

```text
if (selectedPactFiles > 0) {
    markVerificationScopeAsComplete();
}
```

Logic trên sai vì:

1. Một Pact có thể thuộc consumer không còn active.
2. Có thể thiếu consumer quan trọng khác.
3. File có thể không chứa interaction hoặc bị bộ lọc khác loại.
4. Test có thể không thực thi Pact dù file tồn tại.
5. Bằng chứng có thể được publish dưới sai provider version.

Guard nên kiểm tra các mệnh đề khác nhau:

```text
BROKER_QUERY_SUCCEEDED
AND REQUIRED_ACTIVE_RELATIONS_IDENTIFIED
AND NO_REQUIRED_RELATION_OMITTED_FROM_SELECTION
AND REQUIRED_INTERACTIONS_WERE_VERIFIED
AND RESULTS_WERE_PUBLISHED_FOR_CANDIDATE
AND DEPLOY_COMPATIBILITY_CHECK_PASSED
```

Đây là **logic chính sách**, không phải một API/đoạn script của Pact có sẵn. Những mệnh đề có thể được đo bằng nhiều công cụ khác nhau trong CI.

## 18. Một manifest kiểm tra có thể đọc bằng mắt

Ví dụ báo cáo mà provider pipeline nên tạo:

```json
{
  "provider": {
    "name": "order-service",
    "version": "p311"
  },
  "targetEnvironment": "production",
  "selection": {
    "querySucceeded": true,
    "selectedUniquePactContents": 1,
    "selectedConsumerNames": [
      "mobile-app"
    ]
  },
  "requiredRelations": [
    {
      "consumer": "checkout-service",
      "version": "c101"
    },
    {
      "consumer": "mobile-app",
      "version": "m205"
    }
  ],
  "coverage": {
    "covered": [
      "mobile-app@m205"
    ],
    "missing": [
      "checkout-service@c101"
    ]
  },
  "decision": "BLOCK_INCOMPLETE_CONTRACT_SELECTION"
}
```

Đây là **schema báo cáo do nhóm có thể tự xây**, không phải JSON response chuẩn của Pact Broker. Điểm giá trị là làm hiện rõ **lý do block** thay vì chỉ có một dấu đỏ khó hiểu.

Đừng đăng token Broker, credential, request chứa PII hoặc thông tin mật vào manifest/log artifact. Việc ghi thêm metadata để audit vẫn phải tuân theo chính sách bảo mật.

## 19. Ví dụ Java minh họa guard đầu vào theo consumer/version

Giả sử pipeline đã có **danh sách kỳ vọng và danh sách bao phủ đáng tin cậy** từ bộ phận deployment và Pact selection. Một hàm nhỏ có thể phát hiện thiếu quan hệ:

```java
import java.util.Set;

record ConsumerVersion(String consumer, String version) {}

final class ContractSelectionGuard {

    static void requireCovered(
            Set<ConsumerVersion> required,
            Set<ConsumerVersion> covered) {

        if (required == null || covered == null) {
            throw new IllegalStateException(
                "Contract coverage inventory is unavailable"
            );
        }

        if (required.isEmpty()) {
            throw new IllegalStateException(
                "No active consumer inventory: confirm exception policy"
            );
        }

        Set<ConsumerVersion> missing =
            new java.util.HashSet<>(required);
        missing.removeAll(covered);

        if (!missing.isEmpty()) {
            throw new IllegalStateException(
                "Required consumer versions not covered: " + missing
            );
        }
    }
}
```

Đây là **mã minh họa ý tưởng** của một guard, không phải helper của Pact JVM và không tự đọc Broker. Tập `covered` **không được tạo bằng cách coi mỗi Pact file như một version**: trước đó phải giải quyết quan hệ content/version và cách Broker coi verification phù hợp với những versions có nội dung hợp đồng giống nhau.

Trong dự án thực cần xử lý chính sách ngoại lệ `required.isEmpty()` cho greenfield và định nghĩa scope cụ thể khi consumer ở production vẫn dùng nhiều versions.

### Ví dụ một trường hợp guard phát hiện được

```java
Set<ConsumerVersion> required = Set.of(
    new ConsumerVersion("checkout-service", "c101"),
    new ConsumerVersion("mobile-app", "m205")
);

Set<ConsumerVersion> covered = Set.of(
    new ConsumerVersion("mobile-app", "m205")
);

// requireCovered(required, covered) phải báo thiếu checkout c101.
```

Chạy guard kiểu này không thay thế provider verification; nó **ngăn job tuyên bố đủ phạm vi trước khi thực hiện/đánh giá verification**.

## 20. Guard trước và sau verify không phải cùng một phép so

Một workflow chặt chẽ tách:

**Trước verification:** Kiểm tra **lựa chọn** đã đủ những Pact cần kiểm tra hay chưa. Nếu selection rỗng hoặc bỏ sót active consumer, dừng hoặc đánh dấu một lỗi scope rõ ràng.

**Sau verification:** Kiểm tra **thực thi và kết quả**:

- Những Pact đã chọn có được thực sự xử lý không?
- Có interaction nào bị skip không?
- Mismatch nào là breaking change?
- Có verification nào bị fail do provider state/test wiring?
- Kết quả đã được publish đúng provider version chưa?
- Những phiên bản active còn thiếu bằng chứng tương thích không?

Việc hai chốt tách biệt tránh một lỗi phổ biến: **Pact đã được chọn đúng nhưng test runner không chạy**, hoặc ngược lại **test chạy đúng những Pact được đưa cho nó nhưng tập Pact đầu vào thiếu**.

## 21. Đưa yêu cầu guard vào Pact JVM JUnit 5

Một provider test Spring Boot dùng Broker có thể có cấu trúc khái quát:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.preparePaidOrder("ORD-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`fixture` là helper **do ứng dụng tự định nghĩa**. Đoạn này chỉ minh họa Pact provider verification; cần import, dependency, Broker config và version selector tương thích với Pact JVM/JUnit 5/Spring Boot trong dự án.

**Điểm dễ bỏ sót:** Nếu Broker selector không trả Pact, `@TestTemplate` có thể không nhận invocation nào và không xuất hiện mismatch. Bởi vậy, một **CI preflight về selection** và **kiểm tra test report sau khi chạy** thường đáng tin hơn việc kỳ vọng annotation trên tự từ chối mọi tập rỗng trong tất cả phiên bản framework.

### Chỗ đặt guard

- Bước riêng **trước JUnit** lấy/ghi manifest tập Pact cần verify.
- Kiểm tra test report của JUnit/Pact **sau JUnit** để phát hiện 0 interaction hoặc skipped unexpectedly.
- Cổng `can-i-deploy` **trước release** để kiểm tra bằng chứng đúng candidate/environment.
- Giám sát định kỳ phát hiện drift của inventory/deployment records.

Không nhất thiết viết guard trực tiếp vào `@BeforeEach`: nếu không có test invocation, `@BeforeEach` của provider test cũng có thể không chạy, và guard sẽ **không bao giờ được thực thi**.

## 22. Vì sao fail-fast trong `@BeforeEach` có thể không bắt tập rỗng?

Một thiết kế giả định:

```java
@BeforeEach
void ensurePactsPresent() {
    assertTrue(selectedPactCount > 0);
}
```

Nếu không có Pact nào thì một số cơ chế test template không tạo invocation. **Method `@BeforeEach` có thể không được gọi**, do đó assertion `selectedPactCount > 0` hoàn toàn không chạy.

Đó là lỗi **vị trí đặt guard**. Guard cần một bước độc lập không phụ thuộc vào số invocation được Pact tạo; ví dụ:

- Một JUnit test bình thường có nguồn dữ liệu/manifest xác định để kiểm tra.
- Một bước CI preflight riêng với điều kiện fail khi selector empty.
- Một policy gate dựa trên kết quả truy vấn Broker và danh sách active consumer.
- Một báo cáo post-run yêu cầu số interaction hoặc evidence thích hợp.

Không nên chỉ đếm số phương thức `@TestTemplate` xuất hiện trong code: **một phương thức** có thể sinh nhiều invocations hoặc không có invocation nào.

## 23. Khi có WIP và pending, cần đọc cả phạm vi lẫn kết quả

Một số workflow Pact Broker hỗ trợ:

- **WIP pacts:** Bổ sung các hợp đồng mới cần provider chú ý sớm theo chính sách selector.
- **Pending pacts:** Trong một số điều kiện, failure của một Pact mới có thể không làm build provider fail, nhưng **verification vẫn thất bại về tương thích** cho cặp tương ứng.

Ví dụ:

```text
Required production:
  checkout c101 -> PASS
  mobile m205   -> PASS

Early feedback:
  checkout feature f777 -> FAIL (pending)

Provider CI:
  may be green under pending policy
```

Đây có thể là một tình trạng **có chủ đích**: provider hiện hỗ trợ consumer đang chạy, còn consumer feature yêu cầu thay đổi chưa có. Nhưng cần kiểm tra:

1. Hai consumer production có thực sự được chọn/bao phủ không?
2. Failure pending thuộc phiên bản nào và có đang deploy không?
3. Kết quả PASS/FAIL thực tế có được publish không?
4. `can-i-deploy` cho môi trường đích có xem đúng các phiên bản active không?

**Pending không biến một consumer production bị bỏ sót thành hợp lệ**. **WIP không thay thế selectors cho deployed/released consumers**.

## 24. Chính sách chọn Pact phù hợp với từng mục tiêu CI

| Pipeline/mục tiêu | Tập hợp đồng ưu tiên | Ghi chú |
|---|---|---|
| Provider main CI | Active deployed/released + latest main liên quan | Bảo vệ hiện tại và phát hiện thay đổi mới |
| Provider feature CI | Matching branch và/hoặc main/active theo chính sách | Không để feature Pact thay toàn bộ active |
| Provider release candidate | Consumer versions phải hỗ trợ ở environment đích | Bằng chứng đúng cặp candidate |
| Consumer CI | Pact do chính consumer version tạo và publish | Không tự kết luận provider tương thích |
| Integration staging | Các versions deployed ở staging | Không suy staging là production |
| Production deploy gate | Candidate + các counterparts cần hỗ trợ ở production | `can-i-deploy` với version/environment đúng |
| Mobile/SDK release | Những provider versions mà các client versions còn được hỗ trợ dùng | Có thể có nhiều releases đồng thời |

Không có một selector “latest toàn cục” phù hợp cho mọi hàng của bảng. Cần **định nghĩa chính sách selection theo mục tiêu và môi trường** trước khi cấu hình Pact JVM.

## 25. Version phải duy nhất để chẩn đoán chọn thiếu

Một selector tốt vẫn có thể bị đánh lừa bởi version identity không đúng.

Ví dụ:

```text
checkout commit c101 -> consumerVersion = "latest"
checkout commit c102 -> consumerVersion = "latest"

order commit p310 -> providerVersion = "main"
order commit p311 -> providerVersion = "main"
```

Lúc đó:

- Khó xác định Pact được chọn thuộc commit nào.
- Verification của `p310` và `p311` có thể bị gắn cùng định danh.
- Deployment record không thể chỉ rõ artifact đang vận hành.
- `can-i-deploy` không có identity bất biến cho candidate.
- Việc so expected/selected theo version ID cũng không còn đáng tin.

**Không dùng `latest`, `main`, `SNAPSHOT` tái sử dụng hoặc tên environment như application version identity**. Dùng Git commit SHA, release version bất biến hoặc build identity truy vết được, nhất quán ở tất cả các bước.

Tập chọn đúng không cứu được bằng chứng nếu các phiên bản dùng để ghép Matrix không còn xác định được artifact thật.

## 26. Deployment records sai cũng làm guard kết luận sai

Giả sử checkout `c101` đang chạy production nhưng pipeline quên `record-deployment`. Pact Broker không biết version ấy còn active.

Selector chọn deployed/released có thể chỉ thấy `mobile m205`. Provider verification xanh, `can-i-deploy` có thể đánh giá theo **dữ liệu môi trường thiếu checkout** và kết luận không phản ánh production thực.

Do đó cần hai phép đối chiếu:

1. **Trong Broker:** Đọc deployment/release records mà các selectors và can-i-deploy sử dụng.
2. **Ngoài Broker:** Đối chiếu với nguồn vận hành đáng tin — release registry, CD system, service inventory hoặc client support policy.

Nếu hai nguồn mâu thuẫn, **đừng tự chọn nguồn cho kết quả xanh hơn**. Cần giải quyết drift hoặc có ngoại lệ vận hành được duyệt.

### Ghi nhận sau khi triển khai

Lệnh Pact Broker CLI minh họa:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --environment production
```

Chỉ ghi sau khi deployment thành công, bằng **đúng version artifact đã được deploy**. Với rolling/blue-green, phải phản ánh các versions có thể cùng tồn tại theo quy trình được Broker và CD tool hỗ trợ.

Không dùng `record-deployment` để “sửa nhanh” Matrix khi ứng dụng thật chưa được triển khai.

## 27. Mobile và SDK: active không nhất thiết là một version duy nhất

Một ứng dụng mobile phát hành `2.5.0` nhưng người dùng có thể vẫn dùng `2.4.0`. Nếu hai phiên bản phụ thuộc những Pact khác nhau, chỉ chọn **latest released** là thiếu.

```text
mobile 2.4.0 -> còn được hỗ trợ, dùng field totalAmount
mobile 2.5.0 -> vừa phát hành, dùng field amount
order p311  -> chỉ hỗ trợ amount
```

Provider `p311` có thể PASS với Pact mobile 2.5.0 nhưng FAIL với 2.4.0. Nếu chính sách sản phẩm vẫn hỗ trợ 2.4.0, đó là rủi ro cần xem xét.

Định nghĩa active cho mobile/SDK có thể đến từ:

- Những releases còn được hỗ trợ.
- Dữ liệu client versions đang hoạt động và chính sách hỗ trợ.
- Contract versions được ghi nhận release tương ứng.
- Danh sách đối tác tích hợp đang còn quyền truy cập.

**Không tự suy “mới nhất” = “duy nhất cần bảo vệ”** đối với phần mềm không thể ép tất cả người dùng cập nhật đồng thời.

## 28. Consumer chưa có Pact: lỗi cần nhìn ở inventory, không chỉ selector

Một consumer thực sự đang gọi `order-service` nhưng nhóm chưa tạo Pact. Khi đó:

```text
Active inventory:
  checkout c101
  mobile m205
  partner-portal x400

Pact Broker:
  checkout c101 -> Pact C-A
  mobile m205   -> Pact C-B
  partner-portal x400 -> no Pact published
```

Dù selector được cấu hình hoàn hảo, nó vẫn **không thể chọn một hợp đồng chưa tồn tại**. Cần phân loại đây là **coverage gap của tổ chức**, không chỉ là lỗi query.

Các hướng xử lý:

1. Xác định owner của `partner-portal` và giao diện đang dùng.
2. Bổ sung consumer Pact hoặc biện pháp kiểm thử tương thích tạm thời được chấp nhận.
3. Ghi nhận việc chưa có contract trong risk register/release policy.
4. Không đưa consumer vào danh sách “đã verify” chỉ vì nó không có Pact.
5. Theo dõi thời hạn khắc phục và không dùng ngoại lệ như mặc định vĩnh viễn.

Pact Broker chỉ biết **những quan hệ được publish**. Đồ thị Pact không thay thế API gateway logs hoặc service inventory để phát hiện những người gọi chưa được quản lý.

## 29. Đồ thị phụ thuộc: phát hiện cạnh biến mất bất thường

Một provider có đồ thị Pact ban đầu:

```mermaid
flowchart LR
    C["checkout-service c101"]
    M["mobile-app m205"]
    P["partner-portal x400"]
    O["order-service p310"]
    C -->|"HTTP Pact"| O
    M -->|"HTTP Pact"| O
    P -->|"HTTP client, chưa có Pact"| O
```

Ở provider run mới, selector chỉ tải Pact mobile. Nhìn “đồ thị của lần chạy”:

```mermaid
flowchart LR
    M["mobile-app m205"] -->|"Selected Pact"| O["order-service p311"]
```

Nếu chỉ nhìn đồ thị này, người đọc có thể tưởng checkout không còn phụ thuộc order. Nhưng thực tế là **cạnh chưa được chọn**, không phải **cạnh đã được gỡ bỏ**.

Phải so với **đồ thị mong đợi của môi trường** và **nguồn inventory**. Một cạnh biến mất cần có lời giải thích:

- Consumer đã retired theo quy trình và không còn ở môi trường đích?
- Consumer chuyển sang provider khác?
- Pact vừa đổi tên provider/pacticipant?
- Selector không còn chọn branch/deployed version?
- Deployment record bị mất?
- Consumer test/publish Pact bị hỏng?
- Có thay đổi chính sách hỗ trợ client?

Không suy ra thay đổi kiến trúc từ một kết quả selection thiếu dữ liệu.

## 30. Thêm cảnh báo drift khi số consumer được chọn giảm đột ngột

Ví dụ lịch sử provider CI:

| Run | Số consumer names chọn được | Số interactions | Ghi chú |
|---|---:|---:|---|
| `p308` | 4 | 18 | Bằng chứng đầy đủ |
| `p309` | 4 | 18 | Bằng chứng đầy đủ |
| `p310` | 4 | 19 | Một interaction mới |
| `p311` | 1 | 3 | **Biến động cần điều tra** |

Giảm từ 4 consumer xuống 1 không nhất thiết là lỗi — có thể một số consumer đã ngừng hoạt động — nhưng đó là một tín hiệu mạnh để kiểm tra **dữ liệu deployment, selectors hoặc publish**.

Một cơ chế giám sát nên:

- Theo dõi số **consumer pacticipants** duy nhất.
- Theo dõi số **required active relations** và số đã được bao phủ.
- Theo dõi số **unique Pact contents** và số interactions.
- So sự thay đổi theo thời gian với **những lần deprecation thực tế**.
- Cảnh báo khi một active consumer không còn được chọn.
- Không đồng nhất giảm số file với giảm coverage nếu nhiều versions dùng chung Pact content.

Báo động dựa vào **delta** giúp phát hiện bất thường, còn quyết định block cần dựa vào **chính sách coverage được xác định**.

## 31. HTTP Pact và message Pact đều có rủi ro chọn thiếu

Với HTTP, Pact từ `checkout-service` có thể chứa request/response `GET /orders`. Provider verifier dùng `HttpTestTarget` hoặc `MockMvcTestTarget` để xác minh response.

Với message Pact, `notification-service` có thể cần sự kiện `PaymentCaptured` từ `payment-service`. Phía producer verify bằng cơ chế tạo message như `MessageTestTarget`/`@PactVerifyProvider` tùy Pact JVM version.

Dù loại interaction khác nhau:

- Consumer vẫn phải **publish Pact** với provider name đúng.
- Provider vẫn phải **chọn Pact đúng phiên bản/nhánh/môi trường**.
- Provider verification vẫn phải **chạy tương tác thực**.
- Broker vẫn cần **verification result cho provider version**.
- Một consumer đang hoạt động có message Pact bị bỏ sót cũng tạo một lỗ hổng tương thích.

Đừng chỉ giám sát số HTTP interactions nếu provider đồng thời đóng vai trò producer cho sự kiện mà consumer khác phụ thuộc.

## 32. Chẩn đoán lỗi chọn thiếu từ sai tên Pacticipant

Ví dụ các nhóm dùng không nhất quán:

```text
Consumer Pact:
  provider = "order-service"

Provider test:
  @Provider("orders-service")

Broker service inventory:
  "order-service"
```

Một chữ `s` thừa tạo tên khác. Provider verifier có thể hỏi Pact cho `orders-service` và nhận tập rỗng hoặc một tập hợp khác.

Quy trình điều tra:

1. Xác nhận tên provider trong **Pact mà consumer đã publish**.
2. So với annotation/config `@Provider` của provider test.
3. So với tên pacticipant trong Broker.
4. So với tên dùng ở can-i-deploy/deployment records.
5. Xem có một cuộc đổi tên/di chuyển thực sự nào cần migration không.

Không “sửa” bằng cách đọc hết Pact của mọi provider rồi cho rằng đủ. Định danh pacticipant phải thống nhất trên các bước tạo, publish, verify và triển khai.

## 33. Chẩn đoán Broker query: rỗng hay lỗi truy cập?

Giả sử CI hiển thị:

```text
Resolved pacts: 0
```

Thông tin này chưa đủ để biết **Broker thật sự đã trả về tập rỗng** hay một lớp xử lý đã che giấu lỗi.

Một bước chẩn đoán nên phân loại:

| Tình huống | Tín hiệu | Phản ứng phù hợp |
|---|---|---|
| Broker trả hợp lệ nhưng không có Pact phù hợp selector | Query thành công, result empty | Điều tra selector, publish, deployment records |
| HTTP 401/403 | Sai credential/authorization | Fail infrastructure/auth; không báo “no contracts” |
| DNS/timeout/5xx | Broker không truy cập được | Fail infrastructure hoặc retry có kiểm soát |
| Sai URL Broker environment | Endpoint đúng kỹ thuật nhưng là broker instance khác | Fail cấu hình/identity |
| Pact JSON không hợp lệ | Lỗi parse/spec | Fail rõ với artifact/version |
| Consumer không publish | Inventory active nhưng Pact absent | Coverage gap; tạo Pact/exception được phê duyệt |
| Sai provider name | Result empty hoặc sai Pact | Đồng bộ pacticipant identity |

**Fail closed:** Khi chưa biết query thành công và nhận đúng dữ liệu, không trả `PASS` về tương thích. Không để fallback một cách im lặng sang tập rỗng.

## 34. Phân biệt selection failure với provider verification mismatch

Khi một interaction đã được chọn và thực thi, các nguyên nhân FAIL có thể là:

- Provider state `given` không có handler `@State` tương ứng.
- Spring Boot/MockMvc target trỏ sai app hoặc path.
- Fixture chưa commit dữ liệu nên API trả `404`.
- Response body thiếu field, sai kiểu, sai status/header.
- Message producer factory serialize khác schema.
- Metadata/routing expectation không khớp theo Pact version.

Những lỗi này cần được điều tra **sau khi biết phạm vi selection đúng**.

Ngược lại, nếu checkout Pact chưa được chọn, đổi `@State` hoặc sửa controller của order không giúp phát hiện vấn đề. Một pipeline tốt phát ra **mã lỗi có ý nghĩa**:

```text
CONTRACT_SELECTION_EMPTY
ACTIVE_CONSUMER_NOT_SELECTED
BROKER_QUERY_FAILED
PROVIDER_VERIFICATION_FAILED
VERIFICATION_RESULTS_NOT_PUBLISHED
DEPLOYMENT_COMPATIBILITY_MISSING
```

Các mã trên là **đề xuất quy ước báo cáo**, không phải error codes mặc định của Pact Broker.

## 35. Không nên nới matcher để làm selector “đỡ đỏ”

Một khi đã bổ sung checkout Pact bị bỏ sót, provider p311 có thể FAIL vì mất `totalAmount`. Đó chính là lý do phải **bổ sung Pact**.

Đừng xử lý bằng:

- Bỏ interaction checkout khỏi tập chọn.
- Đổi selector để tránh consumer c101.
- Xóa field `totalAmount` khỏi Pact của binary consumer c101 còn chạy.
- Chuyển exact matcher thành type/regex quá rộng mà consumer không hỗ trợ.
- Đánh dấu kết quả thiếu verification như “approved” nhưng không có quyết định rõ ràng.

Thay vào đó, chọn chiến lược tương thích:

1. Provider **giữ `totalAmount`** trong giai đoạn chuyển đổi.
2. Consumer phiên bản mới học đọc `amount`.
3. Hai bên publish và verify các Pact versions liên quan.
4. Khi không còn consumer active cần field cũ, mới gỡ theo chính sách.
5. Kiểm tra `can-i-deploy` và cập nhật deployment tracking đúng thứ tự.

Selection chính xác làm lộ breaking change; đó là **tác dụng mong muốn**, không phải lỗi cần né.

## 36. Quy trình CI/CD mẫu với những chốt không thể bỏ qua

```mermaid
flowchart TD
    A["Nhận provider build identity bất biến"] --> B["Xác định environment đích"]
    B --> C["Lấy danh sách active consumers/relations"]
    C --> D["Resolve Pact bằng selectors"]
    D --> E{"Query thành công?"}
    E -->|Không| Z["STOP: Broker/config error"]
    E -->|Có| F{"Tập required có đủ coverage?"}
    F -->|Không| X["STOP: empty hoặc missing consumer"]
    F -->|Có| G["Chạy Pact provider verification"]
    G --> H{"Có interactions thực thi?"}
    H -->|Không| Y["STOP: zero verification"]
    H -->|Có| I{"Verification kết quả phù hợp?"}
    I -->|Không| W["Điều tra breaking change hoặc setup"]
    I -->|Có| J["Publish results với provider version"]
    J --> K["can-i-deploy đúng environment"]
    K --> L{"Bằng chứng đủ?"}
    L -->|Không| Q["STOP: missing/failure"]
    L -->|Có| M["Deploy artifact đã test"]
    M --> N["record-deployment khi thành công"]
```

Sơ đồ thể hiện **chính sách đề xuất**. Không phải hệ CI nào cũng chạy tất cả bước trong cùng một job. Một số nhóm dùng PR/main/release pipelines khác nhau; điều quan trọng là có **cổng triển khai** không bị vượt qua vì một job nhận 0 Pact.

### Bốn điểm log cần lưu để audit

1. **Tập kỳ vọng:** active consumer relations, nguồn và thời điểm dữ liệu.
2. **Tập chọn:** selectors, Pact content và consumer versions được chọn.
3. **Kết quả thực thi:** tương tác đã chạy, kết quả provider verification, target.
4. **Quyết định release:** provider candidate version, environment, `can-i-deploy` result và artifact digest đã triển khai.

## 37. Bài tập 1: phát hiện selected set rỗng

Đầu vào:

```text
provider candidate: order p311
target environment: production

active:
  checkout c101
  mobile m205

selector:
  matchingBranch = true

selected pacts:
  []
```

**Câu hỏi 1.** Có thể coi build xanh nếu JUnit không ghi nhận mismatch không?

**Đáp án:** Không. Tập chọn rỗng trong khi đã có hai quan hệ active phải bảo vệ.

**Câu hỏi 2.** Vì sao `matchingBranch` có thể trả rỗng?

**Đáp án:** Không có consumer branch phù hợp với provider branch, metadata branch chưa được publish hoặc chính sách chỉ chọn matching branch trong khi các consumer đang chạy ở nhánh khác.

**Câu hỏi 3.** Cách xử lý hợp lý?

**Đáp án:** Chọn thêm Pact của consumer versions deployed/released phù hợp với production, xác minh tên provider và dữ liệu deployment/branch, rồi chạy provider verification thật.

**Câu hỏi 4.** Nếu Broker không truy cập được vì token sai thì sao?

**Đáp án:** Đây là lỗi truy cập Broker. Không được ghi là “0 Pact hợp lệ”, và không được coi là xác minh thành công.

## 38. Bài tập 2: chọn thiếu nhưng vẫn có PASS

Input giả định:

| Consumer production | Pact content | Được chọn? | Kết quả với provider p311 |
|---|---|---|---|
| checkout c101 | C-A | Không | MISSING |
| mobile m205 | C-B | Có | PASS |
| admin a110 | C-C | Có | PASS |

**Câu hỏi 1.** `selectedCount = 2` và mọi interaction được chọn đều PASS. Có thể deploy `p311` không?

**Đáp án:** Chưa đủ bằng chứng cho checkout c101; cần bổ sung/đối chiếu C-A và verification phù hợp.

**Câu hỏi 2.** Số lượng selected 2/3 có nói đúng mức coverage tuyệt đối không?

**Đáp án:** Chỉ đúng trong ví dụ này khi mỗi version tương ứng một Pact content riêng. Trong Broker thật, có thể có nội dung trùng giữa nhiều versions nên cần đối chiếu quan hệ phiên bản/nội dung.

**Câu hỏi 3.** Vì sao check `selectedCount > 0` không bắt lỗi?

**Đáp án:** Vì nó chỉ loại được tập rỗng, không so với **tập active required**.

**Câu hỏi 4.** Nếu checkout c101 đã retired và không còn ở môi trường đích?

**Đáp án:** Xác minh tình trạng retire bằng deployment/release inventory, cập nhật Broker chính xác; sau đó chính sách required relations có thể thay đổi. Không âm thầm xóa checkout khỏi selector để có kết quả xanh.

## 39. Bài tập 3: deduplicate Pact content

Dữ liệu:

```text
checkout c101 -> Pact HASH-A
checkout c102 -> Pact HASH-A
mobile m205   -> Pact HASH-B

selected unique Pact contents = 2
required active consumer versions = 3
```

**Câu hỏi 1.** Có thể kết luận bỏ sót một version do `2 < 3` không?

**Đáp án:** Không. Hai checkout versions dùng cùng nội dung Pact. Cần kiểm tra Broker xác định đúng quan hệ content/version và có verification phù hợp với provider candidate.

**Câu hỏi 2.** Có thể kết luận chắc chắn đủ chỉ vì selected=2 không?

**Đáp án:** Không. Hai nội dung được tải có thể không phải HASH-A và HASH-B, hoặc danh sách active versions không được ánh xạ đúng.

**Câu hỏi 3.** Guard đúng nên kiểm tra gì?

**Đáp án:** Tập required relations, Pact content tương ứng, bằng chứng verification áp dụng với candidate provider version và dữ liệu môi trường đích.

**Câu hỏi 4.** Nếu checkout c102 chỉ được publish nhưng chưa deploy thì sao?

**Đáp án:** Nó có thể thuộc tập early feedback, không nhất thiết thuộc production active. Bảo vệ checkout c101 theo Pact HASH-A vẫn là trách nhiệm cần kiểm tra.

## 40. Bài tập 4: JUnit 5 “0 interaction, 0 failures”

Một job báo:

```text
Provider: payment-service
Junit result: SUCCESS
Test templates present in source: 1
Pacts from Broker: 0
Verified interactions: 0
Verification result published: no
```

**Câu hỏi 1.** Có bằng chứng `payment-service` tương thích với `notification-service` không?

**Đáp án:** Không. Không có Pact được chọn hoặc interaction nào được verify.

**Câu hỏi 2.** Đặt `assertTrue(selectedCount > 0)` trong `@BeforeEach` là đủ không?

**Đáp án:** Không chắc; khi không có test template invocations, callback có thể không chạy. Guard phải độc lập với invocation.

**Câu hỏi 3.** Nếu message Pact bị publish dưới tên provider `payments-service` thay vì `payment-service`?

**Đáp án:** Đây là một nguyên nhân chọn rỗng do sai pacticipant identity; cần thống nhất tên trong consumer Pact, provider test và Broker.

**Câu hỏi 4.** Nếu chỉ muốn bảo vệ JSON payload thì nên bỏ qua tất cả message metadata?

**Đáp án:** Chỉ khi đó là **phạm vi được thỏa thuận**. Nếu consumer phụ thuộc event type, schema version hoặc headers, cần Pact metadata matcher hoặc adapter/broker test thích hợp, nhưng trước hết Pact phải được chọn.

## 41. Những sai lầm thường gặp và hậu quả

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi 0 Pact là PASS | Không có verification evidence | Guard độc lập báo `CONTRACT_SELECTION_EMPTY` |
| Chỉ đếm `selected > 0` | Bỏ sót active consumer | So expected/selected relations |
| Đếm file == đếm consumer versions | False alarm khi Pact content trùng | Đọc relation và content identity |
| Chỉ chọn latest main | Bỏ consumer production cũ | Chọn deployed/released theo environment |
| Chỉ chọn matching branch | Có thể thiếu mọi active consumer | Phối hợp với selector bảo vệ production |
| Quên record-deployment | Active inventory trong Broker thiếu | Đồng bộ deployment sau release |
| Tin Broker là toàn bộ runtime graph | Bỏ consumer chưa publish Pact | Đối chiếu service inventory/telemetry |
| Dùng sai `@Provider` name | Verifier không thấy Pact | Chuẩn hóa pacticipant identity |
| Nuốt 401/timeout thành empty | Che lỗi hạ tầng | Fail broker query và log nguyên nhân |
| Đặt guard trong `@BeforeEach` của 0-invocation template | Guard không chạy | Tách preflight ra bước độc lập |
| Dùng build status thay verification result | Pending/0 tests gây hiểu nhầm | Xem evidence/matrix, không chỉ màu CI |
| Dùng version `latest` cho mọi build | Sai provenance | Dùng immutable version identity |
| Publish result dưới provider version cũ | Matrix candidate MISSING | Đồng bộ build/test/publish/deploy identity |
| Không xem message Pact | Bỏ integration event consumer | Bao phủ cả HTTP và messaging |
| Xóa selector cho Pact FAIL | Pipeline xanh giả | Sửa breaking change và verify đúng |
| Can-i-deploy nhưng môi trường ghi sai | Truy vấn sai đối tác | Đối chiếu release/deployment records |

## 42. Checklist bảo vệ provider CI khỏi tập Pact rỗng hoặc chọn thiếu

- [ ] Biết **provider pacticipant** nào đang được verify và version artifact cụ thể.
- [ ] Có danh sách **active consumer relationships** theo môi trường đích hoặc chính sách release.
- [ ] Danh sách active được đối chiếu giữa Broker và hệ thống deployment/release đáng tin.
- [ ] Broker query thành công; lỗi auth/network không bị coi là tập rỗng.
- [ ] Selector có mục tiêu rõ: deployed/released, main, feature, matching branch hoặc version cụ thể.
- [ ] Không dùng “latest” như đại diện duy nhất của mọi consumer production.
- [ ] Nếu active required không rỗng, **0 selected Pact** phải là lỗi phạm vi.
- [ ] Nếu selected không rỗng, phải kiểm tra có **consumer/version/contract relationship nào bị bỏ sót** không.
- [ ] Không áp quy tắc một file Pact cho một active version khi nhiều versions có cùng Pact content.
- [ ] Nếu một active consumer chưa publish Pact, ghi nhận **coverage gap** và chủ sở hữu xử lý.
- [ ] Có manifest lưu selector policy, versions và contents thực được chọn.
- [ ] Có kiểm tra **interactions actually executed**, không dựa vào số test method hoặc BUILD SUCCESS.
- [ ] Guard phát hiện 0 invocation được đặt ở bước **không phụ thuộc chính invocation** ấy.
- [ ] Pending/WIP được đọc đúng; failure của Pact mới không bị hiểu thành PASS.
- [ ] `@State`, HTTP/message test target và matching rules được chạy thực tế với Pact đã chọn.
- [ ] Kết quả verification được publish theo **đúng provider build identity**.
- [ ] `can-i-deploy` sử dụng candidate version và environment đích đúng.
- [ ] Deployment/release records được cập nhật theo thực tế **sau** khi release.
- [ ] Đã xem xét active mobile/SDK/partner client versions có thể còn dùng hợp đồng cũ.
- [ ] Có cảnh báo khi số Pact/consumer relations chọn được giảm bất thường.
- [ ] Có phân biệt lỗi selection, lỗi execution, lỗi broker infrastructure và lỗi contract.
- [ ] Các ngoại lệ “0 active consumers” được duyệt và ghi rõ, không tạo PASS giả.
- [ ] CI không tự đổi selector/bỏ Pact thất bại để hợp thức hóa một breaking change.
- [ ] Phạm vi Pact verification và các kiểm thử bổ sung cho Kafka/RabbitMQ, database, TLS và security được công bố rõ.

**Ghi nhớ:** **Chọn được Pact không có nghĩa đã chọn đủ Pact; chạy JUnit không có nghĩa đã xác minh interaction.** Để tránh “xanh giả”, provider pipeline phải biết **ai đang thực sự phụ thuộc vào mình**, đối chiếu tập chọn với các quan hệ active, phát hiện cả tập rỗng lẫn phần bị bỏ sót, và xác minh được kết quả trên **đúng provider version**. Khi kết hợp selectors có chủ đích, deployment/release tracking, verification thực, Pact Matrix và `can-i-deploy`, các nhóm Java/Spring mới có cơ sở phát hiện breaking changes trước khi triển khai mà không phụ thuộc vào một kết quả CI thiếu phạm vi.
