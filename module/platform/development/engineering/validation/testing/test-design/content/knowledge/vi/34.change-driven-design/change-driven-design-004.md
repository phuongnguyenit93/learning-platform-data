# Bổ sung test từ lỗi đã phát hiện mà không chỉ sao chép tình huống duy nhất

Trong **VALIDATION_TESTING_TEST_DESIGN**, một lỗi đã phát hiện là bằng chứng quan trọng về một khoảng trống trong cách hiểu yêu cầu, thiết kế hoặc kiểm soát chất lượng. Khi sửa lỗi, nhóm thường thêm một regression test để bảo đảm đúng tình huống đó không tái diễn. Đây là bước cần thiết, nhưng nếu chỉ sao chép nguyên đầu vào và thao tác của incident, test mới có thể chỉ bảo vệ một ví dụ cụ thể mà không kiểm tra quy tắc hoặc điều kiện đã gây ra lỗi.

Thiết kế test từ defect cần đi qua hai mức. Trước tiên, tái hiện chính xác lỗi đã xảy ra để chứng minh test có thể phát hiện vấn đề. Tiếp theo, phân tích cơ chế gây lỗi và mở rộng thành các trường hợp đại diện cho lớp dữ liệu, giá trị biên, nhánh quyết định, trạng thái, vai trò hoặc điều kiện môi trường có liên quan. Test mở rộng phải dựa trên nguyên nhân và quy tắc đã xác minh, không suy đoán thêm hành vi ngoài phạm vi.

Ví dụ, một đơn hàng bị tính sai phí vận chuyển khi địa chỉ có mã bưu chính bắt đầu bằng số 0. Chỉ thêm một test với đúng mã bưu chính của khách hàng gặp lỗi có thể bảo vệ incident đó. Phân tích sâu hơn có thể cho thấy hệ thống đã chuyển mã bưu chính từ chuỗi sang số, làm mất số 0 đầu. Từ nguyên nhân này, cần kiểm tra nhiều mã có số 0 đầu, độ dài hợp lệ, dữ liệu nhập từ API và dữ liệu đọc lại từ database, đồng thời bảo đảm các mã không có số 0 đầu vẫn được xử lý đúng.

Sau bài học, người học có thể:

- Chuyển defect đã xác nhận thành regression test có thể tái hiện.
- Phân biệt dữ kiện của incident với điều kiện nhân quả gây lỗi.
- Tìm root cause và mô tả cơ chế lỗi ở mức có thể kiểm tra.
- Tổng quát hóa lỗi thành quy tắc, lớp dữ liệu hoặc invariant bị vi phạm.
- Bổ sung biến thể, boundary, negative case và near-miss case có căn cứ.
- Chọn test level và test oracle phù hợp với nguyên nhân.
- Tránh overfitting vào một payload, ID, môi trường hoặc thứ tự duy nhất.
- Kiểm tra fix không làm hỏng các trường hợp lân cận.
- Ưu tiên regression coverage theo rủi ro và lịch sử defect.
- Liên kết defect, nguyên nhân, requirement, risk, test và bằng chứng.

## 1. Vì sao một test tái hiện duy nhất chưa đủ?

Một regression test tái hiện đúng incident giúp xác nhận lỗi đã được phát hiện trước khi sửa và không còn xuất hiện sau khi sửa. Tuy nhiên, nó có thể chỉ kiểm tra một điểm trong một không gian đầu vào rộng hơn.

### Ví dụ test chỉ sao chép incident

Incident: mã bưu chính 01234 được lưu thành 1234, khiến hệ thống định tuyến sai khu vực.

Test hẹp:

~~~text
input postalCode = "01234"
save address
assert postalCode == "01234"
~~~

Test này có giá trị vì tái hiện đúng dữ liệu gây lỗi. Nhưng nó chưa chứng minh:

- Các mã có số 0 đầu khác được giữ nguyên.
- Mã có độ dài hợp lệ khác vẫn hoạt động.
- Mã không có số 0 đầu không bị thay đổi.
- Dữ liệu đi qua API, mapper, database và response đều giữ đúng kiểu.
- Dữ liệu cũ được đọc và cập nhật vẫn tuân thủ quy tắc.

### Mở rộng theo nguyên nhân

Nếu nguyên nhân là chuyển một identifier dạng chuỗi thành số, nhóm có thể bổ sung:

- Một mã khác có số 0 đầu.
- Mã chỉ gồm số 0.
- Mã có độ dài tối thiểu và tối đa.
- Mã hợp lệ không có số 0 đầu.
- Input sai kiểu hoặc có ký tự không được phép.
- Round-trip qua serialize, persistence và deserialize.

Mỗi trường hợp cần có lý do liên hệ với cơ chế lỗi. Không cần tạo mọi tổ hợp dữ liệu nếu chúng không giúp kiểm tra thêm một quy tắc hoặc rủi ro.

### Mục tiêu là bảo vệ quy tắc, không ghi nhớ một ví dụ

Incident cung cấp ví dụ cụ thể. Regression suite cần bảo vệ quy tắc tổng quát đã bị vi phạm và những điều kiện lân cận có khả năng gặp cùng lỗi.

## 2. Bắt đầu bằng việc tái hiện defect nguyên bản

Trước khi tổng quát hóa, cần có một test tái hiện chính xác defect đã xác nhận. Nếu không thể tái hiện, nhóm chưa có bằng chứng rằng test mới đang kiểm tra đúng lỗi.

### Ghi nhận incident

Thu thập:

- Defect ID và mức độ ảnh hưởng.
- Phiên bản sản phẩm, commit hoặc build gặp lỗi.
- Actor, tenant và quyền liên quan.
- Dữ liệu đầu vào nguyên bản hoặc bản đã làm sạch.
- Trạng thái ban đầu.
- Chuỗi thao tác và thứ tự sự kiện.
- Expected result theo requirement.
- Actual result quan sát được.
- Log, trace, response và side effect.
- Điều kiện môi trường hoặc cấu hình đặc biệt.

### Phân biệt expected và actual

Mô tả rõ:

| Thành phần | Nội dung |
|---|---|
| Expected | Điều gì phải xảy ra theo yêu cầu |
| Actual | Điều gì đã xảy ra trong incident |
| Trigger | Đầu vào hoặc hành động kích hoạt |
| Preconditions | Trạng thái trước khi lỗi xuất hiện |
| Evidence | Bằng chứng xác nhận actual |

Không lấy hành vi sai của implementation làm expected chỉ vì nó đã xảy ra trong production.

### Viết test tái hiện trước khi sửa

Nếu quy trình cho phép, chạy test trên phiên bản lỗi để xác nhận nó fail đúng vì defect. Sau khi sửa, chạy lại để xác nhận test pass. Nếu không thể chạy trên phiên bản lỗi, ghi rõ bằng chứng tái hiện đến từ incident và giới hạn xác minh.

### Giữ nguyên dữ kiện có ý nghĩa

Không thay ID, payload, thứ tự event hoặc timestamp nếu chúng là điều kiện kích hoạt. Có thể làm sạch dữ liệu nhạy cảm, nhưng cần giữ cấu trúc và quan hệ cần thiết để test vẫn tái hiện cùng cơ chế.

## 3. Phân biệt dữ kiện incident với nguyên nhân gây lỗi

Không phải mọi thuộc tính xuất hiện trong incident đều có quan hệ nhân quả. Một số chỉ là chi tiết tình cờ.

### Ví dụ

Một giao dịch bị ghi nhận hai lần:

- Khách hàng có ID C-100.
- Request đến lúc 09:15.
- Gateway phản hồi chậm.
- Client timeout.
- Client gửi lại request với cùng nghiệp vụ nhưng key mới.
- Server tạo hai payment record.

Có thể nguyên nhân liên quan đến việc idempotency key không ổn định qua retry. ID khách hàng C-100 và thời điểm 09:15 có thể chỉ là dữ kiện incident.

### Phân loại dữ kiện

| Loại | Ý nghĩa | Cách xử lý |
|---|---|---|
| Causal condition | Điều kiện góp phần trực tiếp gây lỗi | Phải được giữ trong test nguyên nhân |
| Trigger | Sự kiện làm lỗi xuất hiện | Giữ trong reproduction test |
| Context | Điều kiện môi trường ảnh hưởng khả năng xảy ra | Ghi và tái tạo nếu cần |
| Incidental detail | Chi tiết không ảnh hưởng cơ chế lỗi | Có thể thay bằng dữ liệu khác |
| Unknown | Chưa biết có quan hệ nhân quả không | Ghi giả định và điều tra |

### Câu hỏi để phân biệt

- Nếu thay giá trị này, lỗi có còn xuất hiện không?
- Nếu bỏ điều kiện này, cơ chế lỗi có còn tồn tại không?
- Thuộc tính này có liên quan tới rule hoặc invariant nào?
- Nó có phải là điều kiện bắt buộc để tái hiện hay chỉ có trong một lần chạy?
- Bằng chứng nào xác nhận quan hệ nhân quả?

Không loại bỏ điều kiện chỉ vì chưa hiểu vai trò của nó. Đánh dấu unknown cho tới khi có bằng chứng.

## 4. Tìm root cause và mô tả cơ chế lỗi

Test mở rộng cần dựa trên nguyên nhân đã được xác minh ở mức đủ cụ thể.

### Các lớp nguyên nhân thường gặp

- Validation thiếu hoặc sai.
- Kiểu dữ liệu hoặc chuyển đổi dữ liệu không đúng.
- Boundary condition hoặc off-by-one.
- Sai decision rule hoặc thứ tự ưu tiên rule.
- State transition không hợp lệ.
- Authorization thiếu ở một boundary.
- Transaction hoặc concurrency race.
- Retry/idempotency sai.
- Cache hoặc replica stale.
- Serialization, parsing hoặc schema mismatch.
- Cấu hình hoặc feature flag không nhất quán.
- Xử lý exception hoặc cleanup không đầy đủ.

### Dùng câu hỏi tại sao có giới hạn

Có thể hỏi “vì sao” nhiều lần để đi từ triệu chứng tới nguyên nhân, nhưng cần kiểm tra từng câu trả lời bằng code path, log, trace, dữ liệu hoặc tái hiện. Không biến một giả thuyết thành root cause chỉ vì nó nghe hợp lý.

Ví dụ:

1. Vì sao payment bị tạo hai lần? Vì hai request tạo hai record.
2. Vì sao request thứ hai không được deduplicate? Vì key khác request đầu.
3. Vì sao key khác? Vì client sinh key mới mỗi lần retry.
4. Quy tắc nào bị vi phạm? Một operation retry phải giữ định danh idempotency ổn định.

Root cause có thể là thiết kế key lifecycle hoặc việc client không giữ key qua retry. Test cần nhắm vào quy tắc này.

### Viết cơ chế lỗi thành câu có thể kiểm tra

Mẫu:

~~~text
When [precondition and trigger],
the system [incorrect behavior]
because [verified mechanism].
The required behavior is [business rule/invariant].
~~~

Một mô tả tốt giúp người viết test biết phải thay đổi đầu vào nào và quan sát điều gì.

## 5. Từ root cause tới quy tắc tổng quát

Sau khi xác định cơ chế, diễn đạt lại thành quy tắc hoặc invariant có phạm vi rõ.

### Ví dụ

Incident: mã bưu chính mất số 0 đầu.

Quy tắc tổng quát:

> Mã bưu chính là định danh dạng chuỗi; hệ thống phải giữ nguyên ký tự và thứ tự trong suốt quá trình nhận, lưu, đọc và trả dữ liệu.

Incident: hai lần retry tạo hai payment.

Quy tắc tổng quát:

> Các lần gửi lại của cùng một payment operation phải dùng cùng idempotency identity và không tạo thêm side effect.

Incident: người dùng tenant A đọc được invoice của tenant B.

Quy tắc tổng quát:

> Mọi thao tác đọc invoice phải xác minh quyền trên chính tài nguyên và tenant scope ở phía server.

### Phạm vi quy tắc

Ghi rõ:

- Áp dụng cho loại dữ liệu hoặc operation nào.
- Các actor và boundary liên quan.
- Trạng thái hoặc điều kiện áp dụng.
- Những ngoại lệ được chấp nhận.
- Expected result khi rule không thỏa.

Không mở rộng rule vượt bằng chứng. Nếu incident chỉ chứng minh lỗi ở endpoint A, có thể cần kiểm tra endpoint B dùng chung mapper, nhưng phải xác minh chúng thật sự dùng chung cơ chế.

## 6. Mở rộng test bằng equivalence partitioning

Equivalence partitioning giúp chuyển một ví dụ thành các lớp đầu vào có hành vi kỳ vọng tương đương.

### Xác định lớp dữ liệu

Với quy tắc mã bưu chính dạng chuỗi:

| Lớp | Ví dụ | Mục tiêu |
|---|---|---|
| Chuỗi hợp lệ có số 0 đầu | 01234 | Giữ nguyên số 0 |
| Chuỗi hợp lệ không có số 0 đầu | 54321 | Không làm thay đổi dữ liệu hợp lệ |
| Chuỗi hợp lệ có nhiều số 0 đầu | 00123 | Giữ nguyên mọi ký tự |
| Chuỗi rỗng hoặc thiếu | empty/null | Validation theo contract |
| Sai độ dài | 123 | Từ chối hoặc xử lý theo rule |
| Chứa ký tự ngoài tập cho phép | 12A34 | Validation theo contract |

Chọn ít nhất một đại diện cho mỗi lớp có expected khác nhau. Nếu hai lớp có cùng expected nhưng rủi ro hoặc đường xử lý khác nhau, cân nhắc giữ test riêng.

### Không suy luận equivalence chỉ từ kiểu dữ liệu

Hai giá trị đều là chuỗi không có nghĩa chúng thuộc cùng lớp. Quy tắc có thể phân biệt chuỗi rỗng, whitespace, số 0 đầu, Unicode hoặc độ dài.

### Kết hợp với dữ liệu thực tế

Incident history có thể gợi ý lớp thường bị bỏ sót. Tuy nhiên, test data phải đại diện cho quy tắc chứ không chỉ sao chép các giá trị từng xuất hiện trong production.

## 7. Mở rộng bằng boundary value và near-miss cases

Root cause thường liên quan đến ngưỡng, độ dài, thời gian hoặc điều kiện so sánh. Test cần kiểm tra vùng quanh điều kiện kích hoạt.

### Boundary value

Nếu defect xảy ra ở giới hạn số tiền 500.000:

- Ngay dưới ngưỡng.
- Đúng ngưỡng.
- Ngay trên ngưỡng.

Nếu lỗi do timeout 2 giây:

- Response trước deadline.
- Response đúng deadline theo contract.
- Response sau deadline.

Nếu lỗi do số lần retry tối đa là 3:

- Thành công ở attempt 1.
- Thành công ở attempt 3.
- Thất bại ở attempt 3 và không có attempt 4.

### Near-miss

Near-miss là trường hợp gần giống trigger nhưng thiếu một điều kiện quan trọng. Nó giúp xác minh lỗi không xuất hiện khi điều kiện kích hoạt chưa đủ.

Ví dụ idempotency:

- Cùng key, cùng payload: phải deduplicate.
- Cùng key, payload khác: xử lý theo conflict policy.
- Key khác, operation khác: được xem là operation khác.
- Key mới do retry vô tình tạo: test phải phát hiện duplicate risk.

### Vì sao cần near-miss?

Chỉ test trigger có thể tạo test quá rộng hoặc khiến fix chặn nhầm các trường hợp hợp lệ. Near-miss kiểm tra tính chính xác của điều kiện, tránh sửa quá tay.

## 8. Bổ sung test theo decision table và điều kiện kết hợp

Một defect có thể chỉ xảy ra khi nhiều điều kiện cùng đúng.

### Xác định điều kiện liên quan

Ví dụ lỗi áp dụng discount sai:

- Customer là VIP.
- Coupon còn hiệu lực.
- Đơn đạt ngưỡng.
- Sản phẩm không thuộc nhóm loại trừ.

Nếu chỉ test đúng dữ liệu incident, có thể bỏ sót tổ hợp điều kiện khác.

### Decision table

| VIP | Coupon hợp lệ | Đạt ngưỡng | Sản phẩm bị loại trừ | Expected |
|---|---|---|---|---|
| Có | Có | Có | Không | Áp dụng theo precedence |
| Có | Không | Có | Không | Chỉ áp dụng ưu đãi VIP nếu rule cho phép |
| Không | Có | Có | Không | Áp dụng coupon |
| Có | Có | Không | Không | Theo ngưỡng tối thiểu |
| Có | Có | Có | Có | Không áp dụng ưu đãi bị loại trừ |

Các expected cần lấy từ rule đã xác nhận. Nếu precedence chưa rõ, ghi câu hỏi thay vì tự đặt kết quả.

### Giảm tổ hợp có kiểm soát

Không cần kiểm tra mọi tổ hợp nếu có thể chứng minh các điều kiện độc lập hoặc dùng pairwise/risk-based selection. Nhưng các điều kiện tương tác gây defect phải được kiểm tra cùng nhau.

## 9. Bổ sung test theo state transition và chuỗi sự kiện

Nếu defect xảy ra sau một chuỗi hành động, không chỉ lưu trạng thái cuối. Cần kiểm tra đường đi tạo ra trạng thái đó.

### Ví dụ callback đến muộn

Một payment callback đến sau khi đơn đã chuyển CANCELLED. Test mở rộng:

- Callback đến khi order PENDING_PAYMENT.
- Callback đến sau CANCELLED.
- Callback lặp sau khi đã xử lý.
- Callback đến sai thứ tự với event khác.
- Callback có amount hoặc transaction reference không khớp.

### State model

~~~text
PENDING_PAYMENT
    -- PaymentCaptured -->
CONFIRMED

PENDING_PAYMENT
    -- CancelRequested -->
CANCELLED

CANCELLED
    -- LatePaymentCaptured -->
RECONCILIATION_REQUIRED
~~~

Mô hình trên chỉ là ví dụ. Trạng thái đích phải dựa trên policy thực tế.

### Kiểm tra cả transition và invariant

Với mỗi test:

- State ban đầu có hợp lệ không?
- Event có đúng actor và correlation không?
- Guard condition nào được thỏa?
- Target state là gì?
- Có side effect nào được phép hoặc bị cấm?
- Có invariant nào phải giữ xuyên workflow?

Một test chỉ assert trạng thái cuối có thể bỏ lỡ việc một side effect sai đã xảy ra giữa chuỗi.

## 10. Chọn test level theo cơ chế gây lỗi

Không phải mọi defect đều cần một end-to-end test. Chọn lớp kiểm thử quan sát được nguyên nhân với chi phí phù hợp.

| Cơ chế lỗi | Test level phù hợp | Bằng chứng chính |
|---|---|---|
| Hàm chuyển đổi làm mất số 0 đầu | Unit | Output giữ nguyên string |
| Mapper lưu sai kiểu dữ liệu | Repository/integration | Read-back từ database |
| API không validate tenant scope | API/integration | Response, state và audit |
| Hai service retry tạo duplicate | Integration/contract workflow | Idempotency record và side effect |
| Event đến sai thứ tự | Component/integration | Timeline, state và event |
| Toàn workflow bù trừ sai | End-to-end hoặc workflow integration | Trạng thái nhiều aggregate |

### Test ở nơi nguyên nhân có thể quan sát

Nếu lỗi nằm trong mapper, unit test có thể nhanh và chính xác. Nhưng nếu defect do transaction boundary hoặc queue delivery, unit test với mock có thể không chứng minh được hành vi thực.

### Giữ một reproduction test ở boundary phù hợp

Có thể giữ:

- Một unit test cho logic gốc.
- Một integration test chứng minh boundary gây lỗi.
- Một end-to-end test nếu rủi ro xuyên workflow đủ cao.

Không nhân bản cùng một test ở mọi lớp nếu không có bằng chứng độc lập.

## 11. Kiểm tra fix và các trường hợp lân cận

Một fix có thể giải quyết incident nhưng làm hỏng dữ liệu hoặc nhánh hợp lệ khác. Regression suite cần kiểm tra cả positive, negative và near-miss.

### Ba nhóm test

- **Reproduction:** đúng tình huống incident phải không còn lỗi.
- **Generalization:** các biến thể cùng cơ chế cũng phải đúng.
- **Guardrail:** trường hợp lân cận không bị ảnh hưởng bởi fix.

### Ví dụ chuyển đổi mã bưu chính

| Nhóm | Input | Expected |
|---|---|---|
| Reproduction | 01234 | Giữ nguyên |
| Generalization | 00123 | Giữ nguyên cả hai số 0 |
| Generalization | 00000 | Giữ nguyên chuỗi |
| Guardrail | 54321 | Vẫn hợp lệ |
| Guardrail | 12A34 | Validation theo contract |
| Persistence | 01234 qua save/read | Read-back vẫn là 01234 |

### Kiểm tra dữ liệu cũ

Nếu fix thay đổi kiểu dữ liệu hoặc schema, xem xét record đã tồn tại:

- Dữ liệu cũ có được đọc đúng không?
- Migration có giữ nguyên thông tin không?
- Update một phần có làm biến đổi trường khác không?
- API version cũ có còn hợp đồng tương thích không?

Chỉ thêm test migration hoặc compatibility khi thay đổi có ảnh hưởng đến dữ liệu hoặc contract tương ứng.

## 12. Tránh overfitting vào incident

Overfitting xảy ra khi test chỉ ghi nhớ một giá trị, một ID, một môi trường hoặc một thứ tự mà không kiểm tra cơ chế tổng quát.

### Dấu hiệu

- Test chỉ dùng một record ID production.
- Expected được hardcode theo dữ liệu incident thay vì rule.
- Test phụ thuộc timestamp cụ thể không liên quan.
- Chỉ chạy với một tenant hoặc một role dù nguyên nhân là authorization.
- Test gọi đúng một sequence nhưng không kiểm tra điều kiện gây lỗi.
- Fix được xác minh bằng cách làm cho payload incident đặc biệt pass.

### Cách tránh

- Tách causal condition khỏi incidental detail.
- Dùng factory tạo nhiều giá trị trong cùng lớp.
- Thêm boundary và near-miss cases.
- Kiểm tra các actor, tenant hoặc state liên quan.
- Dùng expected từ business rule độc lập.
- Kiểm tra cả persisted state và side effect.
- Giữ reproduction case như một ví dụ rõ ràng, không xem nó là toàn bộ coverage.

### Không tổng quát hóa quá mức

Không biến một defect thành hàng chục test không có liên hệ. Mỗi biến thể cần bảo vệ một lớp, boundary, rule hoặc risk cụ thể. Nếu không thể giải thích test mới kiểm tra điều gì khác, cân nhắc hợp nhất hoặc loại bỏ.

## 13. Chuyển defect thành regression test theo quy trình

Một quy trình có cấu trúc giúp giữ mối liên hệ giữa incident và test mới.

1. **Xác nhận defect:** ghi expected, actual, trigger và bằng chứng.
2. **Tái hiện:** tạo test nguyên bản và xác nhận nó phát hiện lỗi trên phiên bản lỗi nếu có thể.
3. **Tìm nguyên nhân:** theo dõi code path, dữ liệu, event và dependency để xác nhận causal mechanism.
4. **Phát biểu rule:** diễn đạt quy tắc hoặc invariant đã bị vi phạm.
5. **Xác định phạm vi:** tìm lớp dữ liệu, boundary, actor, state và điều kiện liên quan.
6. **Sinh biến thể:** chọn equivalence class, boundary, decision combination, transition và near-miss.
7. **Chọn test level:** đặt test ở lớp có thể quan sát cơ chế gây lỗi.
8. **Xác định oracle:** expected lấy từ requirement/rule, không sao chép actual.
9. **Kiểm tra fix:** reproduction, generalization và guardrail đều đạt.
10. **Đánh giá regression:** chạy test liên quan và ghi coverage delta.
11. **Truy vết:** liên kết Defect ID, Root Cause ID, Rule ID, Risk ID và Test ID.
12. **Duy trì:** cập nhật test khi rule, schema hoặc kiến trúc thay đổi.

## 14. Ví dụ thực hành: retry tạo payment trùng

### Incident

Client gửi yêu cầu thanh toán. Gateway xử lý thành công nhưng response bị mất. Client timeout và retry. Lần retry dùng idempotency key mới, khiến server tạo payment thứ hai.

### Root cause và rule

Root cause đã xác nhận: key được sinh ở mỗi lần gửi thay vì ở cấp operation và được giữ ổn định qua retry.

Rule: mọi attempt của cùng một payment operation phải dùng cùng idempotency key; một operation không được tạo nhiều payment side effect.

### Bộ test đề xuất

| Test ID | Điều kiện | Expected |
|---|---|---|
| TC-PAY-01 | Reproduction: response đầu bị mất, retry cùng operation | Chỉ một payment |
| TC-PAY-02 | Cùng key, cùng payload, gửi lặp tuần tự | Trả lại kết quả đã ghi nhận |
| TC-PAY-03 | Cùng key, cùng payload, hai request đồng thời | Chỉ một side effect |
| TC-PAY-04 | Cùng key nhưng payload khác | Conflict theo contract |
| TC-PAY-05 | Key khác cho operation khác | Hai operation độc lập nếu hợp lệ |
| TC-PAY-06 | Retry sau khi operation đã hoàn tất | Không capture lần hai |
| TC-PAY-07 | Timeout trước khi server nhận request | Retry theo policy, không tạo trạng thái mơ hồ |

### Bằng chứng

- Operation ID và idempotency key.
- Attempt count và timeline.
- Gateway interaction.
- Payment record count.
- Capture/refund side effect.
- Response của từng attempt.

### Tránh overfitting

Không chỉ dùng đúng order ID của incident. Tạo nhiều order độc lập để xác minh key scope và uniqueness. Nhưng không cần tạo hàng nghìn giao dịch nếu một test concurrency có thể chứng minh atomicity.

## 15. Ví dụ thực hành: quyền truy cập chéo tenant

### Incident

Người dùng tenant A đọc được invoice của tenant B bằng cách thay ID trong URL.

### Root cause và rule

Root cause: endpoint xác thực user nhưng không kiểm tra ownership/tenant scope của invoice.

Rule: mọi thao tác trên invoice phải kiểm tra quyền của actor trên tài nguyên ở phía server.

### Bộ test đề xuất

| Test ID | Actor/resource | Expected |
|---|---|---|
| TC-TENANT-01 | User A đọc invoice A | Cho phép |
| TC-TENANT-02 | User A đọc invoice B | Từ chối, không lộ dữ liệu |
| TC-TENANT-03 | User A cập nhật invoice B | Từ chối, state không đổi |
| TC-TENANT-04 | User A export invoice B | Không có dữ liệu B trong file |
| TC-TENANT-05 | Admin A đọc invoice A | Cho phép theo role policy |
| TC-TENANT-06 | Admin A đọc invoice B | Từ chối nếu quyền không cross-tenant |
| TC-TENANT-07 | Search/list với filter thay đổi | Không trả record tenant B |

### Bằng chứng

- Principal và tenant context.
- Resource owner/tenant.
- Response và export content.
- Database state trước/sau.
- Audit record.

### Tránh overfitting

Chỉ test GET theo invoice ID sẽ không bảo vệ các đường list, search, export hoặc update nếu chúng có query path riêng. Mở rộng theo các boundary thực sự có thể truy cập cùng tài sản.

## 16. Ví dụ thực hành: lỗi boundary ngày và thời gian

### Incident

Một khoản phí quá hạn không được áp dụng vào ngày cuối của chu kỳ do code dùng phép so sánh lớn hơn thay vì lớn hơn hoặc bằng.

### Rule

Khoản phí được áp dụng khi ngày nghiệp vụ hiện tại bằng hoặc sau dueDate, theo timezone nghiệp vụ đã quy định.

### Bộ test đề xuất

| Test ID | Ngày nghiệp vụ | Expected |
|---|---|---|
| TC-DATE-01 | Trước dueDate một ngày | Chưa áp dụng phí |
| TC-DATE-02 | Đúng dueDate | Áp dụng theo rule |
| TC-DATE-03 | Sau dueDate một ngày | Áp dụng phí |
| TC-DATE-04 | Instant gần nửa đêm UTC nhưng ngày địa phương chưa đổi | Theo business timezone |
| TC-DATE-05 | Instant sau khi ngày địa phương đổi | Theo ngày mới |
| TC-DATE-06 | Job retry cùng kỳ | Không áp dụng phí trùng |

### Bằng chứng

- DueDate.
- Business timezone.
- Clock source.
- Job execution time.
- Fee record và idempotency/reference.

### Tránh overfitting

Không chỉ hardcode một timestamp của incident. Dùng fake clock để kiểm tra trước, đúng và sau biên, đồng thời giữ timezone nghiệp vụ trong fixture.

## 17. Ưu tiên test mở rộng theo rủi ro

Không phải defect nào cũng cần cùng số lượng biến thể. Chọn phạm vi dựa trên tác động và khả năng cùng cơ chế xuất hiện ở nơi khác.

### Yếu tố ưu tiên

- Mức tác động tới người dùng hoặc dữ liệu.
- Tần suất hoặc khả năng xảy ra.
- Số endpoint/service dùng chung logic.
- Mức phơi nhiễm public hoặc partner.
- Khả năng tạo side effect khó đảo ngược.
- Lịch sử defect tương tự.
- Độ khó phát hiện trước khi production.

### Ví dụ

| Defect | Phạm vi mở rộng ưu tiên |
|---|---|
| Sai format một trường hiển thị | Lớp input, serialization và round-trip |
| Mất số 0 đầu của identifier | Các identifier cùng kiểu và mọi mapper liên quan |
| Payment duplicate | Retry, timeout, concurrency và idempotency scope |
| Cross-tenant data leak | Read, list, search, update, export và role variants |
| Sai boundary thời gian | Trước/tại/sau biên, timezone và job retry |

### Giới hạn phạm vi

Nếu nhiều service dùng chung component bị lỗi, rà soát các caller liên quan. Không mở rộng sang service không dùng chung code, contract hoặc dữ liệu chỉ vì tên chức năng giống nhau.

## 18. Đánh giá chất lượng regression test mới

Một regression test tốt phải chứng minh đúng lỗi, bảo vệ nguyên nhân và không tạo phụ thuộc không cần thiết.

### Câu hỏi review

- Test có fail trên phiên bản lỗi hoặc có bằng chứng tái hiện tương đương không?
- Root cause đã được xác minh hay mới là giả thuyết?
- Test có kiểm tra rule/invariant bị vi phạm không?
- Có ít nhất một test tái hiện incident gốc không?
- Các biến thể được chọn có đại diện cho lớp hoặc boundary liên quan không?
- Có near-miss để bảo vệ hành vi hợp lệ lân cận không?
- Expected có nguồn độc lập không?
- Test level có thể quan sát cơ chế gây lỗi không?
- Test có kiểm tra side effect và persisted state khi cần không?
- Test có chạy độc lập và tái lập được không?
- Có liên kết với defect và risk không?

### Tiêu chí chấp nhận

Có thể dùng các trạng thái:

- **Reproduced:** test tái hiện đúng defect.
- **Root-cause covered:** test kiểm tra cơ chế hoặc rule đã gây lỗi.
- **Variants covered:** các biến thể rủi ro cao đã được kiểm tra.
- **Guardrails covered:** trường hợp lân cận hợp lệ vẫn hoạt động.
- **Traceable:** có liên kết defect, rule, risk và test.
- **Stable:** test chạy xác định, không phụ thuộc thứ tự hoặc trạng thái ngoài phạm vi.

Không đánh dấu hoàn tất chỉ vì reproduction test pass sau khi fix.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ sao chép payload incident | Bỏ sót lớp dữ liệu và điều kiện lân cận | Tìm causal rule và mở rộng có căn cứ |
| Coi mọi dữ kiện incident là nguyên nhân | Test bị khóa vào ID/thời gian tình cờ | Phân loại causal, trigger, context và incidental |
| Tìm root cause bằng suy đoán | Test bảo vệ sai cơ chế | Xác minh bằng code path, evidence và tái hiện |
| Chỉ kiểm tra happy path sau fix | Fix có thể phá nhánh lân cận | Thêm negative và near-miss cases |
| Tổng quát hóa quá rộng | Suite tăng lớn nhưng ít giá trị | Liên kết từng biến thể với rule/risk |
| Chỉ test ở unit level dù lỗi ở transaction | Không kiểm tra được boundary thật | Chọn integration test phù hợp |
| Dùng implementation làm expected | Có thể lặp lại cùng defect trong oracle | Dùng business rule hoặc contract đã xác nhận |
| Bỏ qua persisted state | Response đúng nhưng dữ liệu sai | Read-back và kiểm tra invariant |
| Không kiểm tra side effect | Duplicate event/payment vẫn lọt | Assert interaction và state |
| Không giữ reproduction gốc | Khó chứng minh incident đã được bảo vệ | Giữ test gốc và liên kết defect |
| Không đánh giá test độc lập | Regression test flaky | Fixture riêng, clock và resource scope |
| Không cập nhật traceability | Không biết test bảo vệ defect nào | Liên kết Defect/Root Cause/Rule/Risk/Test |

## 20. Mẫu chuyển defect thành bộ regression test

### Mẫu phân tích defect

| Trường | Nội dung |
|---|---|
| Defect ID | Mã defect |
| Incident summary | Triệu chứng và tác động |
| Product version | Build/commit gặp lỗi |
| Trigger | Input hoặc sự kiện kích hoạt |
| Preconditions | Trạng thái ban đầu |
| Expected | Hành vi đúng theo rule |
| Actual | Hành vi quan sát |
| Evidence | Log, trace, response, state |
| Root cause | Cơ chế đã xác minh |
| Violated rule/invariant | Quy tắc bị vi phạm |
| Affected scope | Component, caller, boundary |
| Fix reference | Commit/change liên quan |

### Mẫu regression test

~~~text
Test ID:
Defect ID:
Root Cause ID:
Requirement / Rule ID:
Risk ID:

Purpose:
Reproduction or generalized coverage:

Arrange:
- Preconditions:
- Fixture:
- Actor/context:
- Input:
- Dependency/schedule:

Act:
- Action:
- Event sequence:

Assert:
- Expected response:
- Expected persisted state:
- Expected event/interaction:
- Invariants:
- Forbidden side effects:

Variant rationale:
- Equivalence class / boundary / decision / transition:
- Why this variant matters:

Test level:
Evidence:
Cleanup:
~~~

### Ma trận truy vết

| Defect | Root cause/rule | Test ID | Vai trò của test | Bằng chứng |
|---|---|---|---|---|
| DEF-1001: Mất số 0 đầu | Identifier phải giữ nguyên dạng chuỗi | TC-ADDR-01 | Reproduction | API và read-back |
| DEF-1001 | Cùng quy tắc với nhiều zero prefix | TC-ADDR-02 | Generalization | Mapper và persistence |
| DEF-1001 | Mã không có zero prefix vẫn hợp lệ | TC-ADDR-03 | Guardrail | Validation và output |
| DEF-2002: Payment duplicate | Idempotency identity ổn định qua retry | TC-PAY-01 | Reproduction | Payment count và gateway calls |
| DEF-2002 | Concurrent duplicate phải deduplicate | TC-PAY-03 | Generalization | Transaction/side effect |
| DEF-3003: Cross-tenant read | Object authorization phải kiểm tra tenant | TC-TENANT-02 | Reproduction | Response, state và audit |

Các ID trong bảng là ví dụ minh họa. Dự án thực tế cần dùng mã defect, rule, risk và test đang được quản lý.

## 21. Quy trình review sau khi bổ sung regression test

1. **Kiểm tra reproduction:** test gốc có tái hiện đúng incident không?
2. **Kiểm tra nguyên nhân:** root cause có bằng chứng xác nhận không?
3. **Kiểm tra quy tắc:** test có bảo vệ rule/invariant tổng quát không?
4. **Kiểm tra biến thể:** equivalence class, boundary, decision và transition liên quan đã được xem xét chưa?
5. **Kiểm tra near-miss:** fix có giữ hành vi hợp lệ lân cận không?
6. **Kiểm tra level:** test có chạy ở boundary quan sát được nguyên nhân không?
7. **Kiểm tra oracle:** expected có độc lập với implementation không?
8. **Kiểm tra side effect:** dữ liệu, event và dependency interaction có đúng không?
9. **Kiểm tra độc lập:** test có fixture riêng và không phụ thuộc thứ tự không?
10. **Kiểm tra traceability:** defect, root cause, rule, risk và test có liên kết không?
11. **Đánh giá phạm vi:** không thiếu caller hoặc boundary dùng chung cơ chế.
12. **Ghi quyết định:** giải thích vì sao các biến thể được thêm hoặc không thêm.

## 22. Checklist trước khi hoàn tất

- [ ] Defect có ID, expected, actual và bằng chứng.
- [ ] Tình huống incident gốc có thể tái hiện hoặc có bằng chứng tái hiện rõ.
- [ ] Trigger và precondition được ghi chính xác.
- [ ] Dữ kiện nhân quả được phân biệt với chi tiết tình cờ.
- [ ] Root cause đã được xác minh.
- [ ] Rule hoặc invariant bị vi phạm được diễn đạt tổng quát.
- [ ] Có reproduction test giữ nguyên tình huống gốc.
- [ ] Có xem xét equivalence classes liên quan.
- [ ] Có xem xét boundary values và near-miss cases.
- [ ] Có xem xét decision combinations hoặc state transitions khi phù hợp.
- [ ] Test mở rộng có lý do liên kết với root cause hoặc risk.
- [ ] Expected lấy từ requirement/rule có thẩm quyền.
- [ ] Test level phù hợp với cơ chế lỗi.
- [ ] Persisted state, event và side effect được kiểm tra khi cần.
- [ ] Các trường hợp lân cận hợp lệ không bị fix làm hỏng.
- [ ] Test không overfit vào ID, timestamp hoặc environment tình cờ.
- [ ] Fixture và tài nguyên test độc lập, có cleanup.
- [ ] Defect, root cause, rule, risk, test và evidence được liên kết.
- [ ] Coverage delta và phạm vi chưa kiểm tra được ghi rõ.

## Kết luận

Defect là điểm khởi đầu để cải thiện test design, nhưng regression suite không nên dừng ở việc ghi nhớ một payload. Hãy tái hiện incident gốc, xác minh root cause, chuyển nguyên nhân thành rule hoặc invariant, rồi chọn các biến thể có căn cứ bằng equivalence partitioning, boundary analysis, decision table và state transition. Kết hợp reproduction test, generalized coverage và guardrail cases giúp bảo vệ cả lỗi đã xảy ra lẫn các trường hợp lân cận, đồng thời tránh overfitting và giữ bộ test có khả năng truy vết lâu dài.
