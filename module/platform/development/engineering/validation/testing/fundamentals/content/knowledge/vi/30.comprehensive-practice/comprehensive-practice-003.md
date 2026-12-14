# Phân biệt sai sót, khiếm khuyết và hành vi sai qua một ví dụ

> **Thực hành tổng hợp** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Trong phát triển và kiểm thử phần mềm, ba khái niệm thường bị dùng lẫn nhau là **sai sót của con người (human error)**, **khiếm khuyết trong sản phẩm hoặc tài liệu (defect)** và **hành vi sai quan sát được khi vận hành (failure)**. Chúng có quan hệ nhân quả nhưng không đồng nghĩa. Hiểu đúng sự khác biệt giúp nhóm truy vết từ quyết định hoặc hành động ban đầu đến điểm sai trong artifact, xác định điều kiện làm khiếm khuyết bộc lộ thành failure, thiết kế biện pháp phòng ngừa và phát hiện, điều tra sự cố dựa trên bằng chứng, đồng thời giao tiếp về chất lượng mà không biến phân tích kỹ thuật thành quy trách nhiệm cá nhân.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa và phân biệt human error, defect và failure theo ngữ cảnh kiểm thử phần mềm.
2. Giải thích chuỗi nhân quả thường gặp từ sai sót đến khiếm khuyết rồi đến failure.
3. Phân biệt hành động sai của con người với defect trong code, yêu cầu, cấu hình, dữ liệu hoặc tài liệu.
4. Nhận diện điều kiện kích hoạt khiến một defect tiềm ẩn tạo ra failure.
5. Giải thích vì sao không phải mọi human error đều tạo defect, không phải mọi defect đều luôn gây failure và không phải mọi failure đều bắt nguồn từ lỗi lập trình.
6. Phân tích một tình huống thực tế bằng cách truy vết yêu cầu, quyết định, artifact, điều kiện vận hành và kết quả quan sát.
7. Phân biệt failure với incident, defect report, exception và lỗi môi trường.
8. Chọn biện pháp phòng ngừa, phát hiện, khoanh vùng và khôi phục phù hợp với từng mắt xích nhân quả.
9. Thực hiện phân tích nguyên nhân có hệ thống, dựa trên timeline và bằng chứng, tránh kết luận vội hoặc đổ lỗi.
10. Viết defect report và incident summary rõ ràng, có phạm vi, tác động, bằng chứng và mức độ chưa chắc chắn.
11. Liên kết phát hiện với test case, requirement, risk, build và thay đổi có liên quan.
12. Đề xuất hành động cải tiến giúp giảm khả năng lặp lại sự cố.

## 1. Tình huống mở đầu: hóa đơn bị tính sai thuế sau khi áp dụng giảm giá

Một cửa hàng trực tuyến có quy tắc tính hóa đơn được mô tả rõ trong yêu cầu:

1. Tính tổng giá trị hàng hóa trước giảm giá.
2. Áp dụng giảm giá hợp lệ.
3. Tính thuế giá trị gia tăng trên số tiền sau giảm giá.
4. Cộng số tiền sau giảm giá với phần thuế để ra tổng thanh toán.

Giả sử một đơn hàng có:
- Giá trị hàng hóa trước giảm giá: 1.000.000 đồng.
- Mức giảm giá: 100.000 đồng.
- Thuế suất: 10%.

Kết quả đúng phải là:

\[
\text{Giá tính thuế} = 1.000.000 - 100.000 = 900.000
\]

\[
\text{Thuế} = 900.000 \times 10\% = 90.000
\]

\[
\text{Tổng thanh toán} = 900.000 + 90.000 = 990.000
\]

Trong một lần thay đổi phần mềm, developer hiểu nhầm thứ tự áp dụng và viết công thức tính thuế trên giá trị trước giảm giá, sau đó mới trừ khoản giảm giá:

\[
\text{Tổng sai} = 1.000.000 + 100.000 - 100.000 = 1.000.000
\]

Hóa đơn hiển thị và thu khách 1.000.000 đồng thay vì 990.000 đồng. Khách hàng bị tính cao hơn 10.000 đồng.

Ta có ba hiện tượng khác nhau:

- **Human error:** người phát triển diễn giải sai quy tắc đã được mô tả và chọn công thức không đúng.
- **Defect:** công thức trong mã nguồn của bộ tính hóa đơn không tuân theo yêu cầu; đây là khiếm khuyết nằm trong một artifact phần mềm.
- **Failure:** khi đơn có giảm giá và chịu thuế được xử lý, hệ thống thực tế tạo ra tổng tiền sai so với yêu cầu.

Nếu đơn không có giảm giá, công thức sai có thể cho cùng kết quả với công thức đúng. Defect vẫn tồn tại nhưng chưa bộc lộ. Nếu test chỉ dùng đơn không giảm giá, test có thể Pass dù defect chưa được phát hiện.

Tình huống cho thấy cần phân biệt:
- Nguyên nhân liên quan đến hành động hoặc quyết định.
- Điểm sai cụ thể được lưu trong artifact.
- Kết quả sai xuất hiện khi hệ thống thực thi trong điều kiện nhất định.

**Phân tích chất lượng không dừng ở câu “ai làm sai”; nó phải xác định điều gì sai trong artifact, khi nào sai lệch được kích hoạt, bằng chứng nào xác nhận và kiểm soát nào có thể ngăn sự lặp lại.**

## 2. Ba khái niệm cốt lõi

### 2.1. Sai sót của con người — Human error

Trong ngữ cảnh kỹ thuật phần mềm, **error** thường chỉ hành động, quyết định hoặc sự bỏ sót của con người tạo ra kết quả không chính xác. Một số tài liệu gọi đây là mistake hoặc human error để phân biệt với lỗi runtime.

Ví dụ:
- Hiểu sai acceptance criterion.
- Chọn sai công thức nghiệp vụ.
- Bỏ sót một điều kiện trong thiết kế.
- Nhập sai giá trị cấu hình.
- Sao chép nhầm một đoạn code.
- Viết test oracle không đúng với đặc tả.
- Triển khai nhầm artifact.
- Bỏ qua cảnh báo quan trọng khi review.

Human error mô tả một sự kiện trong quá trình làm việc. Nó không phải là nhãn đánh giá phẩm chất hay năng lực của một con người.

Cần hỏi:
- Người thực hiện đã có thông tin nào tại thời điểm đó?
- Yêu cầu có rõ và nhất quán không?
- Công cụ có hỗ trợ phát hiện sai lệch không?
- Quy trình review có phù hợp không?
- Áp lực thời gian hoặc gián đoạn có ảnh hưởng không?
- Có cơ chế kiểm soát độc lập nào không?

Một hệ thống làm việc tốt giả định rằng con người có thể mắc sai sót và thiết kế nhiều lớp kiểm soát để sai sót khó biến thành sự cố.

### 2.2. Khiếm khuyết — Defect

**Defect** là điểm sai, thiếu, không nhất quán hoặc không đáp ứng yêu cầu nằm trong một work product/artifact.

Artifact có thể là:
- Requirement hoặc acceptance criteria.
- Tài liệu thiết kế.
- Source code.
- Cấu hình.
- Database schema hoặc migration.
- Test case hoặc test data.
- Build/deployment script.
- Infrastructure definition.
- Tài liệu vận hành.

Ví dụ:
- Hàm tính thuế dùng sai thứ tự áp dụng giảm giá.
- API cho phép người dùng đọc tài nguyên của tenant khác.
- Cấu hình timeout quá ngắn so với hợp đồng dịch vụ.
- Migration bỏ sót index cần thiết.
- Test case có expected result sai.
- Tài liệu hướng dẫn yêu cầu người vận hành chạy nhầm lệnh.

Defect nằm trong artifact và có thể tồn tại trước khi được thực thi. Nó có thể chưa được phát hiện, chưa được kích hoạt hoặc chưa gây tác động quan sát được.

Các từ bug, fault và flaw thường được dùng trong giao tiếp kỹ thuật với sắc thái khác nhau. Trong bài học này, dùng defect làm thuật ngữ chung cho khiếm khuyết trong work product; khi đọc tiêu chuẩn hoặc công cụ cụ thể, cần theo định nghĩa của tài liệu đó.

### 2.3. Failure — Hành vi sai được quan sát

**Failure** là sự kiện khi một hệ thống hoặc thành phần không thực hiện chức năng được yêu cầu trong giới hạn đã xác định. Failure được quan sát trong lúc thực thi hoặc vận hành.

Ví dụ:
- Hóa đơn hiển thị tổng tiền cao hơn số tiền phải trả.
- API trả 200 nhưng không tạo tài nguyên theo hợp đồng.
- Người dùng tenant A đọc được hồ sơ của tenant B.
- Worker không xử lý message trong thời hạn đã cam kết.
- Ứng dụng dừng khi mở một loại file hợp lệ.
- Hệ thống mất kết nối trong một tình huống mà yêu cầu quy định phải phục hồi.

Failure có thể được phát hiện bởi:
- Test tự động.
- Kiểm thử thủ công.
- Monitoring hoặc alert.
- Người dùng.
- Nhóm vận hành.
- Đối soát dữ liệu.
- Hệ thống downstream.

Failure là điều quan sát được. Muốn xác định defect hoặc nguyên nhân gốc, cần điều tra thêm.

### 2.4. Bảng phân biệt nhanh

| Khía cạnh | Human error | Defect | Failure |
| --- | --- | --- | --- |
| Bản chất | Hành động/quyết định/bỏ sót không chính xác | Khiếm khuyết trong artifact | Hành vi sai của hệ thống khi thực thi |
| Nơi xuất hiện | Hoạt động của con người | Requirement, code, config, test, tài liệu... | Runtime hoặc vận hành |
| Thời điểm | Khi tạo, thay đổi hoặc sử dụng artifact | Có thể tồn tại trước khi chạy | Khi điều kiện làm sai lệch bộc lộ |
| Cách nhận biết | Review quy trình, trao đổi, lịch sử thay đổi | Kiểm tra artifact, review, phân tích | Quan sát actual result và so với expected |
| Ví dụ hóa đơn | Hiểu sai thứ tự tính thuế | Hàm tính thuế áp dụng giảm giá sai thứ tự | Tổng hóa đơn cao hơn 10.000 đồng |
| Cách xử lý | Cải thiện thông tin, thiết kế công việc và kiểm soát | Sửa artifact và kiểm tra hồi quy | Xử lý tác động, khôi phục dịch vụ và điều tra |

## 3. Chuỗi nhân quả: từ sai sót đến defect rồi đến failure

### 3.1. Chuỗi điển hình

Một chuỗi nhân quả đơn giản có thể được mô tả:

~~~mermaid
flowchart TD
    A["Yêu cầu và bối cảnh công việc"] --> B["Human error: hiểu sai thứ tự tính thuế"]
    B --> C["Defect: công thức trong InvoiceCalculator sai"]
    C --> D{"Điều kiện kích hoạt?"}
    D -- "Không có giảm giá" --> E["Defect chưa bộc lộ trong trường hợp này"]
    D -- "Có giảm giá và chịu thuế" --> F["Hàm tính hóa đơn được thực thi"]
    F --> G["Failure: tổng tiền cao hơn expected"]
    G --> H["Phát hiện qua test, đối soát hoặc phản ánh"]
    H --> I["Điều tra, sửa defect, kiểm thử hồi quy"]
~~~

Sơ đồ mô tả một chuỗi phổ biến, không phải quy luật bắt buộc trong mọi sự cố.

### 3.2. Human error không phải lúc nào cũng tạo defect

Một người có thể nhập sai dữ liệu trong bản nháp nhưng phát hiện và sửa trước khi lưu vào artifact chính thức. Khi đó có human error nhưng defect không đi vào sản phẩm.

Ví dụ:
- Reviewer phát hiện công thức sai trước khi merge.
- Compiler từ chối kiểu dữ liệu không hợp lệ trước khi tạo artifact.
- Validation chặn cấu hình sai trước khi triển khai.
- Checklist phát hành phát hiện sai phiên bản trước khi publish.

Các kiểm soát này chặn chuỗi nhân quả trước khi defect tồn tại trong artifact được sử dụng.

### 3.3. Defect không phải lúc nào cũng tạo failure

Defect có thể tồn tại nhưng chưa được kích hoạt:
- Nhánh code sai chỉ chạy khi một điều kiện hiếm xuất hiện.
- Lỗi xử lý ngày chỉ xuất hiện vào ngày cuối tháng.
- Lỗi quyền chỉ xuất hiện khi tài khoản thuộc một vai trò cụ thể.
- Lỗi overflow chỉ xảy ra khi số lượng vượt ngưỡng.
- Lỗi tương thích chỉ xuất hiện trên một hệ điều hành.

Trong ví dụ hóa đơn, công thức sai có thể không tạo khác biệt khi discount bằng 0. Chỉ khi discount lớn hơn 0 và đơn chịu thuế thì sai lệch mới bộc lộ.

Đây là lý do cần thiết kế test theo phân vùng tương đương, giá trị biên, điều kiện nghiệp vụ và rủi ro thay vì chỉ chạy happy path.

### 3.4. Failure không nhất thiết bắt nguồn từ defect trong code

Failure có thể xuất hiện do:
- Phần cứng hỏng.
- Mất mạng.
- Cấu hình môi trường sai.
- Dependency bên ngoài không sẵn sàng.
- Dữ liệu đầu vào ngoài hợp đồng.
- Tài nguyên cạn kiệt.
- Tương tác giữa các thành phần.
- Sự kiện vận hành hoặc triển khai.

Điều tra cần xác định failure có phải hành vi sai của sản phẩm theo hợp đồng hay không, và nếu có thì defect nằm ở artifact hoặc thành phần nào.

Ví dụ, một nhà cung cấp thanh toán ngừng hoạt động có thể khiến giao dịch bị gián đoạn. Nếu sản phẩm có yêu cầu degraded mode nhưng vẫn trả trạng thái thành công giả, defect có thể nằm ở logic xử lý lỗi của hệ thống tích hợp. Sự cố của provider là yếu tố kích hoạt hoặc điều kiện môi trường; nó không tự động giải thích toàn bộ failure.

### 3.5. Nhiều human error và nhiều defect có thể cùng tham gia

Một failure thực tế có thể hình thành từ nhiều yếu tố:
- Requirement thiếu điều kiện biên.
- Thiết kế không có kiểm soát độc lập.
- Code có công thức sai.
- Test data không đại diện.
- CI bỏ qua một suite.
- Monitoring không có metric phù hợp.

Không nên ép mọi sự cố vào một đường thẳng duy nhất. Cần phân biệt nguyên nhân trực tiếp, yếu tố góp phần và điều kiện cho phép sự cố đi qua các lớp kiểm soát.

## 4. Phân tích ví dụ hóa đơn theo từng mắt xích

### 4.1. Yêu cầu ban đầu

Requirement ghi:
> Giảm giá hợp lệ được trừ khỏi giá trị hàng hóa trước khi tính thuế. Thuế được tính trên giá trị sau giảm giá. Tổng thanh toán bằng giá trị sau giảm giá cộng với thuế.

Yêu cầu có thể kiểm chứng vì nêu rõ thứ tự phép tính và công thức tổng.

### 4.2. Human error

Trong lúc triển khai, developer đọc lướt tài liệu và cho rằng thuế phải tính trên subtotal trước giảm giá. Đây là sai sót diễn giải yêu cầu.

Cần ghi nhận sự kiện theo cách trung lập:
- Thông tin sẵn có: requirement đã mô tả thứ tự tính.
- Hành động: logic được triển khai theo thứ tự khác.
- Cơ hội phát hiện: review code, review nghiệp vụ hoặc test boundary.
- Câu hỏi hệ thống: vì sao các lớp kiểm soát không phát hiện sai lệch trước khi phát hành?

Không nên viết “developer bất cẩn” rồi dừng điều tra. Cách diễn đạt đó không chỉ ra biện pháp kỹ thuật hoặc quy trình cần cải thiện.

### 4.3. Defect trong artifact

Một đoạn code minh họa lỗi:

~~~java
int calculateTotal(int subtotal, int discount, int taxRatePercent) {
    int tax = subtotal * taxRatePercent / 100;
    return subtotal + tax - discount;
}
~~~

Vấn đề là tax được tính trên subtotal trước giảm giá.

Một cách triển khai phù hợp với requirement:

~~~java
int calculateTotal(int subtotal, int discount, int taxRatePercent) {
    int discountedBase = subtotal - discount;
    int tax = discountedBase * taxRatePercent / 100;
    return discountedBase + tax;
}
~~~

Đây là ví dụ rút gọn để minh họa thứ tự tính. Hệ thống thực tế cần xử lý kiểu tiền tệ, làm tròn, giới hạn số, nhiều mức thuế và quy tắc pháp lý theo đặc tả.

### 4.4. Điều kiện kích hoạt

Defect bộc lộ khi:
- Subtotal hợp lệ.
- Discount lớn hơn 0.
- Hàng hóa thuộc diện chịu thuế.
- Hàm tính tổng được gọi.
- Không có lớp khác hiệu chỉnh kết quả sau đó.

Nếu test chỉ có discount = 0, hai công thức cho cùng kết quả. Test đó không thể phát hiện defect này.

### 4.5. Failure quan sát được

Actual result là 1.000.000 đồng; expected result là 990.000 đồng. Hệ thống đã tính và hiển thị số tiền sai, đây là failure.

Bằng chứng cần lưu:
- Order ID hoặc test reference.
- Subtotal, discount và tax rate.
- Expected result.
- Actual result.
- Build ID.
- Thời điểm và môi trường.
- Request/response hoặc hóa đơn đã làm sạch.
- Log/trace nếu cần.
- Test case đã tái hiện.

### 4.6. Từ failure quay ngược về defect

Điều tra không chỉ hỏi “test nào Fail?” mà cần:
1. Xác nhận expected result theo requirement.
2. Tái hiện failure bằng dữ liệu xác định.
3. Xác định thành phần tạo actual result.
4. Kiểm tra công thức hoặc artifact liên quan.
5. Tìm commit hoặc thay đổi đưa defect vào.
6. Xác định vì sao review/test trước đó không phát hiện.
7. Kiểm tra các luồng tương tự có dùng chung logic hay không.

Sau khi sửa, cần kiểm thử hồi quy ở cả luồng có giảm giá và không giảm giá.

## 5. Các dạng human error trong công việc phần mềm

### 5.1. Error do hiểu sai

Người thực hiện diễn giải sai:
- Requirement.
- Business rule.
- API contract.
- Quy tắc bảo mật.
- Đơn vị hoặc timezone.
- Điều kiện biên.

Phòng ngừa:
- Viết acceptance criteria cụ thể.
- Dùng ví dụ đầu vào/đầu ra.
- Review với người hiểu nghiệp vụ.
- Dùng bảng quyết định hoặc state transition.
- Làm rõ thuật ngữ và đơn vị.

### 5.2. Error do bỏ sót

Một điều kiện hoặc bước cần thiết không được đưa vào:
- Không kiểm tra quyền sở hữu resource.
- Không xử lý null.
- Không thêm migration.
- Không bổ sung cleanup.
- Không lưu evidence.
- Không thêm test cho nhánh từ chối.

Phòng ngừa:
- Checklist theo loại thay đổi.
- Risk-based review.
- Traceability requirement-test.
- Static analysis và automated checks.
- Definition of Done rõ.

### 5.3. Error do thao tác

Ví dụ:
- Chọn nhầm environment.
- Deploy nhầm artifact.
- Chạy migration sai thứ tự.
- Gõ sai tham số.
- Cấu hình nhầm feature flag.

Phòng ngừa:
- Xác nhận môi trường và artifact ID.
- Dùng pipeline thay cho thao tác tay khi phù hợp.
- Thực hiện hai bước xác nhận cho hành động rủi ro cao.
- Có dry-run, approval và rollback.
- Giới hạn quyền theo nhiệm vụ.

### 5.4. Error do truyền đạt

Ví dụ:
- Product owner mô tả một quy tắc nhưng tài liệu ghi cách khác.
- API producer đổi schema mà không thông báo consumer.
- Test team dùng acceptance criteria cũ.
- Ca trực không bàn giao trạng thái incident.

Phòng ngừa:
- Version hóa contract.
- Lưu quyết định có người xác nhận.
- Review thay đổi liên quan.
- Ghi rõ owner và thời điểm hiệu lực.
- Sử dụng một nguồn thông tin chuẩn.

### 5.5. Không đồng nhất error với thiếu năng lực cá nhân

Một sai sót có thể xuất hiện vì:
- Tài liệu mơ hồ.
- Công cụ không cảnh báo.
- Giao diện dễ chọn nhầm.
- Công việc bị gián đoạn.
- Khối lượng và thời hạn không thực tế.
- Quyền quá rộng.
- Thiếu kiểm soát độc lập.

Phân tích nên tìm điều kiện khiến sai sót dễ xảy ra và dễ lọt qua kiểm soát. Mục tiêu là giảm xác suất lặp lại, không tìm một cá nhân để đổ lỗi.

## 6. Các loại defect trong artifact

### 6.1. Defect trong requirement

- Mâu thuẫn giữa hai quy tắc.
- Thiếu định nghĩa giá trị biên.
- Không xác định đơn vị.
- Không mô tả hành vi khi timeout.
- Thiếu quy tắc phân quyền.
- Acceptance criteria không thể kiểm chứng.

Requirement defect có thể khiến nhiều thành phần triển khai khác nhau mà đều nghĩ mình đúng.

### 6.2. Defect trong thiết kế

- Bỏ qua một trạng thái.
- Thiết kế không cô lập tenant.
- Không có idempotency cho thao tác cần retry an toàn.
- Thiết kế cache không xét invalidation.
- Thiếu cơ chế phục hồi khi dependency mất kết nối.

### 6.3. Defect trong code

- Công thức sai.
- Điều kiện if sai.
- Xử lý exception không đúng.
- Race condition.
- Memory leak.
- Sai quyền truy cập.
- Sai encoding hoặc timezone.

### 6.4. Defect trong cấu hình và triển khai

- Sai endpoint.
- Sai timeout.
- Feature flag bật nhầm.
- Thiếu biến môi trường.
- Sai policy network.
- Artifact triển khai không đúng phiên bản.
- Migration hoặc secret reference không khớp.

### 6.5. Defect trong test artifact

- Expected result sai.
- Test không kiểm tra assertion quan trọng.
- Test data không kích hoạt defect.
- Test bị filter loại khỏi pipeline.
- Mock mô tả hành vi khác dependency thật.
- Cleanup xóa dữ liệu không thuộc test.

Test cũng là một work product và có thể chứa defect. Một test Pass không có nghĩa phép thử đó đáng tin nếu oracle sai hoặc test không thực sự kiểm tra hành vi cần thiết.

### 6.6. Defect trong tài liệu và vận hành

- Runbook hướng dẫn sai.
- Quy trình rollback thiếu bước.
- Dashboard dùng ngưỡng cảnh báo sai.
- Hướng dẫn hỗ trợ mô tả trạng thái không còn tồn tại.
- Quy trình khôi phục dữ liệu bỏ sót một thành phần.

Những artifact này có thể gây human error tiếp theo hoặc làm incident kéo dài.

## 7. Failure và các thuật ngữ liên quan

### 7.1. Failure và exception

Exception là cơ chế biểu diễn một tình huống bất thường trong code/runtime. Một exception có thể được xử lý đúng theo hợp đồng, nên không phải mọi exception đều là failure.

Ví dụ:
- API nhận dữ liệu sai và ném validation exception, sau đó trả lỗi 400 đúng contract: đây có thể là xử lý đúng.
- Một NullPointerException làm request hợp lệ trả 500: đây có thể dẫn đến failure.

Cần so actual behavior với yêu cầu, không chỉ nhìn tên exception.

### 7.2. Failure và incident

Incident là sự kiện vận hành cần được quản lý vì ảnh hưởng hoặc nguy cơ ảnh hưởng dịch vụ, người dùng, dữ liệu hoặc hoạt động kinh doanh.

Một failure có thể:
- Chỉ xảy ra trong test và chưa tạo incident production.
- Được monitoring phát hiện nhưng chưa ảnh hưởng người dùng.
- Góp phần tạo incident.
- Là một triệu chứng trong incident có nhiều failure.

Incident thường có phạm vi rộng hơn một failure đơn lẻ và cần quản lý tác động, truyền thông, khôi phục và review sau sự cố.

### 7.3. Failure và defect report

Defect report là hồ sơ mô tả một sai lệch được phát hiện để điều tra và sửa. Một report tốt có thể bắt đầu từ failure quan sát được, nhưng defect cần được xác nhận qua phân tích artifact hoặc hành vi.

Nếu chưa biết nguyên nhân, hãy báo cáo observed failure và bằng chứng, không tự khẳng định một file hoặc developer cụ thể là nguyên nhân.

### 7.4. Error message không đồng nghĩa human error

Trong log hoặc UI, từ “error” có thể chỉ:
- HTTP error response.
- Runtime exception.
- Validation message.
- Lỗi thiết bị hoặc mạng.
- Sai sót của người dùng nhập dữ liệu.

Ngữ cảnh quyết định ý nghĩa. Không nên suy ra human error chỉ vì màn hình hiển thị chữ “Error”.

### 7.5. Bảng phân biệt thuật ngữ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Human error | Hành động/quyết định/bỏ sót không chính xác | Diễn giải sai quy tắc thuế |
| Defect | Khiếm khuyết trong artifact | Công thức tính thuế sai |
| Failure | Hành vi sai của hệ thống khi chạy | Hóa đơn tính cao hơn 10.000 đồng |
| Exception | Cơ chế báo tình huống bất thường trong runtime | IllegalArgumentException |
| Incident | Sự kiện vận hành cần quản lý tác động/khôi phục | Nhiều khách bị tính sai hóa đơn |
| Defect report | Hồ sơ ghi nhận và truy vết sai lệch | Ticket có steps, expected/actual và evidence |
| Root cause | Nguyên nhân nền được xác định bằng phân tích | Thiếu kiểm soát xác minh quy tắc tính thuế trước merge |
| Contributing factor | Yếu tố góp phần làm sự cố xảy ra hoặc lan rộng | Test data chỉ dùng discount bằng 0 |

## 8. Điều kiện kích hoạt và tính tiềm ẩn của defect

### 8.1. Defect có thể nằm im

Một defect có thể tồn tại trong code nhưng chưa tạo failure nếu:
- Nhánh chứa defect chưa chạy.
- Dữ liệu chưa đạt điều kiện.
- Feature flag chưa bật.
- Người dùng chưa có vai trò liên quan.
- Hệ điều hành hoặc browser chưa thuộc môi trường thực thi.
- Dependency chưa trả về tình huống đặc biệt.

Điều này giải thích vì sao không thể dùng một lần chạy Pass để kết luận không có defect.

### 8.2. Các yếu tố thường kích hoạt defect

| Yếu tố | Ví dụ |
| --- | --- |
| Giá trị biên | Số lượng bằng 0 hoặc bằng giới hạn tối đa |
| Tổ hợp điều kiện | Có giảm giá và chịu thuế |
| Trạng thái | Tài khoản LOCKED nhưng session còn hiệu lực |
| Thời gian | Chuyển ngày, hết hạn token, cuối tháng |
| Đồng thời | Hai request cập nhật cùng số dư |
| Môi trường | TLS version hoặc timezone khác |
| Dependency | Gateway timeout sau khi đã commit |
| Dữ liệu lịch sử | Bản ghi cũ thiếu trường mới |

### 8.3. Thiết kế test để kích hoạt defect

Tester cần:
1. Hiểu điều kiện cần thiết để đi vào nhánh hoặc trạng thái.
2. Xác định dữ liệu tối thiểu kích hoạt.
3. Thiết lập tiền điều kiện có thể tái lập.
4. Xác định expected result độc lập.
5. Thực thi và lưu actual result.
6. Thử các biến thể để xác định phạm vi ảnh hưởng.
7. Kiểm tra trường hợp tương tự có dùng chung logic hay không.

Trong ví dụ hóa đơn, cần có ít nhất các trường hợp:
- Không giảm giá, có thuế.
- Có giảm giá, có thuế.
- Có giảm giá, không chịu thuế nếu miền nghiệp vụ cho phép.
- Giá trị giảm giá bằng 0.
- Giá trị giảm giá bằng subtotal.
- Các trường hợp làm tròn theo quy tắc.

## 9. Phòng ngừa, phát hiện và giảm tác động

Không có một biện pháp đơn lẻ nào ngăn được mọi sai sót. Nên dùng nhiều lớp kiểm soát ở các giai đoạn khác nhau.

### 9.1. Phòng ngừa human error và defect

| Giai đoạn | Biện pháp | Ví dụ |
| --- | --- | --- |
| Requirement | Làm rõ quy tắc và ví dụ | Decision table cho discount/tax |
| Design | Review ranh giới và trạng thái | Xác định thứ tự tính và đơn vị |
| Coding | Convention, type safety, pure function | Dùng kiểu tiền tệ rõ ràng |
| Review | Review độc lập và checklist | Reviewer đối chiếu công thức với requirement |
| Test design | Traceability và oracle độc lập | Test đúng/sai quanh điều kiện giảm giá |
| CI | Automated checks bắt buộc | Unit test, static analysis |
| Deployment | Kiểm soát artifact và cấu hình | Xác nhận build ID, canary |
| Operation | Guardrail và alert | Đối soát tổng tiền bất thường |

### 9.2. Phát hiện defect trước khi failure ảnh hưởng người dùng

- Requirement review.
- Design review.
- Code review.
- Static analysis.
- Unit test.
- Component/integration test.
- Contract test.
- Regression test.
- Configuration validation.
- Security scan.
- Build verification.
- Canary hoặc synthetic test.

Mỗi phương pháp phát hiện một lớp vấn đề khác nhau. Ví dụ, static analysis có thể tìm một số lỗi code nhưng không tự xác minh quy tắc giảm giá của doanh nghiệp nếu quy tắc không được biểu diễn trong công cụ.

### 9.3. Phát hiện failure khi vận hành

- Monitoring và alert.
- Log có cấu trúc.
- Distributed trace.
- Synthetic transaction.
- Business metric.
- Reconciliation.
- User feedback.
- Support ticket.
- Audit trail.

Với chức năng tài chính, đối soát giữa đơn hàng, hóa đơn và giao dịch có thể phát hiện sai lệch mà một health check kỹ thuật không nhìn thấy.

### 9.4. Khoanh vùng và giảm tác động

Khi failure đang xảy ra:
- Tắt feature flag nếu an toàn.
- Dừng luồng xử lý có nguy cơ tạo thêm sai lệch.
- Chuyển sang degraded mode theo thiết kế.
- Giới hạn phạm vi ảnh hưởng.
- Rollback artifact nếu rollback an toàn.
- Bảo toàn log, trace và dữ liệu cần điều tra.
- Đối soát và sửa dữ liệu theo quy trình.
- Thông báo cho đúng nhóm có trách nhiệm.

Không tự ý sửa trực tiếp dữ liệu production khi chưa có quy trình, kiểm soát và bằng chứng cần thiết.

### 9.5. Khôi phục và kiểm tra sau sửa

Sau khi khắc phục:
1. Xác nhận defect đã được sửa ở artifact đúng.
2. Chạy test tái hiện failure.
3. Chạy regression test cho hành vi liên quan.
4. Kiểm tra dữ liệu hoặc giao dịch bị ảnh hưởng.
5. Xác nhận monitoring trở lại bình thường.
6. Theo dõi sau triển khai.
7. Cập nhật incident/defect record và thông tin cho người liên quan.

## 10. Phân tích nguyên nhân sự cố dựa trên bằng chứng

### 10.1. Bắt đầu từ failure đã quan sát

Không bắt đầu bằng việc đoán ai đã gây ra lỗi. Hãy ghi:
- Điều gì đã xảy ra?
- Expected behavior là gì?
- Actual behavior là gì?
- Ai hoặc thành phần nào bị ảnh hưởng?
- Khi nào và trong môi trường nào?
- Điều kiện nào đã xuất hiện?
- Bằng chứng nào hỗ trợ quan sát?

### 10.2. Dựng timeline

Ví dụ timeline hóa đơn:
1. Requirement về thứ tự giảm giá và thuế được phê duyệt.
2. Thay đổi InvoiceCalculator được tạo.
3. Code review hoàn tất nhưng không đối chiếu ví dụ có giảm giá.
4. Unit test hiện có chỉ dùng discount = 0.
5. Build được triển khai.
6. Khách hàng tạo đơn có giảm giá.
7. Hóa đơn ghi nhận tổng tiền cao hơn expected.
8. Đối soát phát hiện sai lệch.
9. Tính năng liên quan được giới hạn trong khi điều tra.

Timeline cần dựa vào commit, build metadata, log, ticket và timestamp. Nếu thời gian giữa các hệ thống lệch nhau, ghi rõ độ tin cậy của thứ tự.

### 10.3. Tách nguyên nhân trực tiếp và yếu tố góp phần

- **Nguyên nhân trực tiếp:** công thức tính thuế sử dụng subtotal trước giảm giá.
- **Yếu tố góp phần:** test data không có trường hợp discount lớn hơn 0.
- **Yếu tố kiểm soát thiếu:** review không có bước đối chiếu quy tắc nghiệp vụ bằng ví dụ.
- **Yếu tố phát hiện muộn:** không có business reconciliation cho tổng hóa đơn.
- **Tác động:** một số hóa đơn bị tính cao hơn expected.

Không nên gọi mọi yếu tố là root cause. Hãy xác định mức bằng chứng cho từng kết luận.

### 10.4. Dùng 5 Whys có giới hạn

5 Whys có thể giúp đào sâu chuỗi nguyên nhân, nhưng không phải lúc nào cũng có đúng năm câu hỏi và không nên ép câu trả lời nếu bằng chứng chưa đủ.

Ví dụ:
1. Vì sao tổng hóa đơn sai? Vì thuế tính trên subtotal trước giảm giá.
2. Vì sao công thức dùng subtotal? Vì implementation theo cách diễn giải sai thứ tự.
3. Vì sao diễn giải sai không bị phát hiện? Vì review không đối chiếu ví dụ tính toán.
4. Vì sao test không phát hiện? Vì dữ liệu test chỉ dùng discount bằng 0.
5. Vì sao dataset thiếu trường hợp này? Vì test design chưa liên kết đầy đủ requirement với các phân vùng đầu vào.

Các câu trả lời cần được xác minh bằng tài liệu, lịch sử thay đổi và trao đổi với người liên quan. Nếu có nhiều nhánh nguyên nhân, dùng causal tree hoặc fishbone thay vì cố ép một đường thẳng.

### 10.5. Phân tích theo hệ thống, không quy lỗi cá nhân

Một review tốt xem xét:
- Chất lượng requirement.
- Thiết kế giao diện và thuật toán.
- Khối lượng công việc và gián đoạn.
- Công cụ và tự động hóa.
- Quy trình review.
- Mức độ độc lập của kiểm soát.
- Chất lượng dữ liệu test.
- Khả năng quan sát và cảnh báo.
- Cơ chế triển khai và rollback.

Mục tiêu là cải thiện điều kiện làm việc và lớp kiểm soát để sai sót khó tạo ra defect và defect khó trở thành failure.

## 11. Giao tiếp về failure và defect

### 11.1. Defect report nên mô tả điều quan sát được

Một báo cáo lỗi có thể gồm:

| Trường | Nội dung cần ghi |
| --- | --- |
| ID/title | Định danh và mô tả ngắn |
| Context | Build, environment, module, account role |
| Preconditions | Trạng thái và dữ liệu cần có |
| Steps | Các bước tái hiện |
| Expected | Hành vi theo requirement |
| Actual | Hành vi quan sát được |
| Evidence | Screenshot, response, log, trace |
| Impact | Người dùng, dữ liệu hoặc nghiệp vụ bị ảnh hưởng |
| Frequency | Tần suất và điều kiện xuất hiện |
| Severity | Mức độ tác động |
| Priority | Mức ưu tiên xử lý |
| Related items | Requirement, test, commit, incident |

Không ghi phỏng đoán nguyên nhân như fact nếu chưa xác minh.

### 11.2. Severity và priority

- **Severity** mô tả mức nghiêm trọng của tác động.
- **Priority** mô tả thứ tự hoặc mức khẩn cấp cần xử lý.

Một lỗi có thể severity cao nhưng priority được quản lý theo một kế hoạch giảm thiểu; ngược lại, lỗi nhỏ có thể được ưu tiên cao do chặn release hoặc ảnh hưởng diện rộng. Quy tắc cụ thể thuộc quy trình dự án.

### 11.3. Incident communication

Thông tin cập nhật incident nên trả lời:
- Tác động đang quan sát.
- Thời gian và phạm vi ảnh hưởng.
- Trạng thái hiện tại.
- Biện pháp giảm tác động.
- Điều gì đã xác minh.
- Điều gì còn chưa biết.
- Thời điểm cập nhật tiếp theo.
- Kênh liên hệ hoặc owner.

Không cần đợi tìm ra root cause mới thông báo tác động đã xác minh. Ngược lại, không nên công bố nguyên nhân chưa được kiểm chứng như kết luận cuối.

### 11.4. Mẫu defect report cho ví dụ hóa đơn

~~~text
Title:
Invoice total is higher than expected when discount and tax both apply

Build / Environment:
RC-42 / Staging

Preconditions:
- Taxable order
- Subtotal = 1,000,000 VND
- Valid discount = 100,000 VND
- Tax rate = 10%

Steps:
1. Create the order with the stated values.
2. Request invoice calculation.
3. Read the invoice total.

Expected:
Discounted base = 900,000 VND
Tax = 90,000 VND
Total = 990,000 VND

Actual:
Invoice total = 1,000,000 VND

Evidence:
- Test run reference
- Sanitized request/response
- Invoice reference
- Build ID and timestamp

Impact:
Customer may be charged 10,000 VND more for this case.

Status:
Reproduced; root cause under investigation.
~~~

Mẫu minh họa cách ghi nhận failure. Sau khi xác nhận công thức trong artifact sai, có thể liên kết defect ID và commit liên quan.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| Human error chính là defect | Một hành động sai và một khiếm khuyết trong artifact là hai loại sự kiện khác nhau | Human error có thể tạo defect, nhưng không phải lúc nào cũng tạo |
| Defect chính là failure | Defect có thể tiềm ẩn và chưa được kích hoạt | Failure là hành vi sai quan sát được khi chạy |
| Có failure là chắc chắn do developer viết code sai | Failure có thể do dependency, phần cứng, cấu hình hoặc tương tác | Điều tra artifact và điều kiện vận hành |
| Không thấy failure nghĩa là không có defect | Test có thể chưa kích hoạt nhánh chứa defect | Xem coverage, dữ liệu và điều kiện |
| Exception luôn là failure | Exception có thể được xử lý đúng theo contract | So hành vi cuối với expected behavior |
| Test Fail luôn chứng minh product defect | Test oracle, fixture hoặc môi trường có thể sai | Xác minh test artifact và môi trường |
| Người dùng nhập sai luôn là human error của nhóm phát triển | Đầu vào có thể nằm ngoài contract và được hệ thống xử lý đúng | Đánh giá theo yêu cầu và ranh giới trách nhiệm |
| Root cause là một người cụ thể | Quy kết cá nhân không giải thích các kiểm soát thất bại | Phân tích điều kiện hệ thống và yếu tố góp phần |
| Sửa code là đủ | Có thể còn dữ liệu bị ảnh hưởng và regression risk | Sửa, kiểm tra hồi quy, đối soát và theo dõi |
| Một defect chỉ gây một failure | Một defect có thể tạo nhiều failure; một failure có thể có nhiều nguyên nhân | Theo dõi quan hệ nhiều-nhiều nếu cần |

## 13. Ví dụ bổ sung: lỗi phân quyền giữa hai tenant

Một hệ thống lưu hồ sơ theo tenant. Requirement quy định người dùng chỉ đọc được hồ sơ thuộc tenant của mình.

- Human error: trong lúc thiết kế truy vấn, kỹ sư giả định resource ID là đủ để xác định quyền sở hữu.
- Defect: truy vấn chỉ lọc theo resource ID, không kiểm tra tenant ID hoặc quyền của caller.
- Điều kiện kích hoạt: user thuộc tenant A gửi request với ID của hồ sơ thuộc tenant B.
- Failure: API trả dữ liệu hồ sơ tenant B cho user A.

Ví dụ pseudocode có defect:

~~~text
get_record(record_id):
    return database.find_by_id(record_id)
~~~

Một thiết kế cần kiểm tra quyền theo caller và tenant:

~~~text
get_record(record_id, caller):
    record = database.find_by_id(record_id)

    if record is missing:
        return not_found

    if record.tenant_id != caller.tenant_id:
        return forbidden_or_not_found_according_to_contract

    return record
~~~

Test quan trọng:
- User A đọc hồ sơ A: hành vi được phép.
- User A đọc hồ sơ B: bị từ chối theo contract.
- Response không tiết lộ dữ liệu của B.
- Log/audit có reference phù hợp.
- Quy tắc áp dụng nhất quán cho các endpoint liên quan.

Không chỉ kiểm tra status 403; cần xác minh body, side effect và các kênh khác không làm lộ dữ liệu.

## 14. Bài thực hành: truy vết từ sai sót đến failure

### Bối cảnh

Một ứng dụng quản lý đăng ký gia hạn gói dịch vụ. Requirement quy định:

- Người dùng có thể hủy gia hạn tự động trước thời điểm gia hạn.
- Nếu hủy thành công trước thời hạn, hệ thống không tạo khoản thu mới.
- Nếu hủy sau thời hạn đã bắt đầu xử lý, hệ thống hiển thị trạng thái phù hợp và hướng dẫn liên hệ hỗ trợ.
- Mọi thao tác hủy phải được ghi nhận trong lịch sử tài khoản.

Một thay đổi gần đây:
- Developer sử dụng điều kiện now <= renewal_time để xác định có thể hủy.
- Test hiện tại chỉ chạy trường hợp hủy trước thời hạn một ngày.
- Trong vận hành, một số tài khoản hủy đúng tại thời điểm bắt đầu gia hạn vẫn bị tạo khoản thu.
- Log cho thấy payment worker đã nhận job trước khi request hủy hoàn tất.
- Chưa xác định chính xác thứ tự giữa hai thao tác trong mọi lần xảy ra.

### Nhiệm vụ

1. Xác định human error có thể đã xảy ra ở bước nào.
2. Chỉ ra artifact nào có thể chứa defect.
3. Mô tả failure quan sát được bằng expected và actual result.
4. Xác định điều kiện kích hoạt và yếu tố đồng thời.
5. Nêu bằng chứng cần thu thập để xác minh chuỗi nhân quả.
6. Phân biệt nguyên nhân trực tiếp với yếu tố góp phần.
7. Đề xuất test boundary tại thời điểm ngay trước, đúng tại và ngay sau renewal time.
8. Đề xuất biện pháp phòng ngừa, phát hiện và giảm tác động.
9. Viết một đoạn cập nhật incident không quy lỗi cho cá nhân.

### Gợi ý phân tích

**1. Human error**

Có thể là hiểu sai ngữ nghĩa “trước thời điểm gia hạn” hoặc giả định so sánh thời gian bao gồm dấu bằng là hợp lệ. Cần đối chiếu requirement và quyết định thiết kế để xác minh.

**2. Defect**

Có thể nằm trong điều kiện so sánh thời gian, logic đồng bộ giữa cancellation và payment worker, hoặc transaction/locking. Chưa đủ bằng chứng để kết luận chỉ một dòng code là nguyên nhân.

**3. Failure**

Actual: tài khoản đã yêu cầu hủy tại thời điểm bắt đầu chu kỳ nhưng vẫn bị tạo khoản thu. Expected: không tạo khoản thu nếu điều kiện hủy được chấp nhận theo contract. Cần xác minh timestamp và trạng thái cuối.

**4. Điều kiện kích hoạt**

Hai thao tác xảy ra gần như đồng thời; worker nhận job trong khi request hủy đang xử lý. Race condition hoặc thứ tự event có thể liên quan.

**5. Bằng chứng**

- Request ID và account reference.
- Timestamp có timezone và độ tin cậy đồng hồ.
- Event/job ID.
- Trace giữa cancellation API và payment worker.
- Transaction/audit history.
- Build và configuration.
- Kết quả tái hiện với controlled clock.

**6. Yếu tố góp phần**

Test không có case đúng thời điểm; hệ thống có thể thiếu cơ chế serialize hoặc idempotency; log chưa đủ correlation. Đây là giả thuyết cần kiểm tra.

**7. Test boundary**

Dùng fixed/controllable clock:
- now nhỏ hơn renewal_time một đơn vị nhỏ.
- now bằng renewal_time.
- now lớn hơn renewal_time một đơn vị nhỏ.

Sau đó thêm test cạnh tranh giữa cancellation và worker, xác minh chỉ một kết quả nghiệp vụ hợp lệ.

**8. Biện pháp**

- Làm rõ hợp đồng về mốc thời gian.
- Thiết kế transaction/state transition an toàn.
- Test boundary và concurrency.
- Bổ sung correlation ID và audit.
- Có biện pháp đối soát khoản thu.
- Theo dõi sau sửa.

**9. Ví dụ cập nhật incident**

> Nhóm đã xác nhận một số yêu cầu hủy gia hạn tại thời điểm bắt đầu chu kỳ vẫn dẫn đến tạo khoản thu. Điều kiện liên quan đến thời điểm và thứ tự xử lý giữa cancellation request với payment worker đang được điều tra. Hiện nhóm đang đối chiếu request, job và audit reference để xác định phạm vi ảnh hưởng. Biện pháp tạm thời và phương án xử lý giao dịch bị ảnh hưởng sẽ được cập nhật sau khi hoàn tất đối soát. Nguyên nhân cuối cùng chưa được xác nhận.

## 15. Checklist điều tra và truyền đạt

### Xác nhận failure
- [ ] Expected behavior có nguồn từ requirement hoặc contract.
- [ ] Actual behavior được ghi nhận bằng bằng chứng.
- [ ] Build, environment, dữ liệu và thời điểm được xác định.
- [ ] Failure có thể tái hiện hoặc đã có reference của lần xảy ra.
- [ ] Tác động tới người dùng, dữ liệu hoặc nghiệp vụ được mô tả.

### Truy vết defect
- [ ] Xác định artifact và phiên bản liên quan.
- [ ] Kiểm tra thay đổi gần thời điểm bắt đầu.
- [ ] Phân biệt nguyên nhân trực tiếp và yếu tố góp phần.
- [ ] Kiểm tra điều kiện kích hoạt.
- [ ] Xem xét defect trong requirement, code, config, test và runbook.
- [ ] Ghi rõ giả thuyết chưa xác minh.

### Khắc phục và phòng ngừa
- [ ] Có biện pháp khoanh vùng tác động.
- [ ] Defect được sửa ở đúng artifact.
- [ ] Có test tái hiện và regression.
- [ ] Có kiểm tra dữ liệu bị ảnh hưởng.
- [ ] Có theo dõi sau triển khai.
- [ ] Có hành động cải tiến kiểm soát hoặc quy trình.

### Giao tiếp
- [ ] Dùng ngôn ngữ mô tả sự kiện, không quy chụp cá nhân.
- [ ] Phân biệt fact, inference và unknown.
- [ ] Nêu mức độ ảnh hưởng và phạm vi.
- [ ] Không công bố root cause trước khi có bằng chứng.
- [ ] Ghi owner, hành động và thời điểm cập nhật tiếp theo.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Human error là gì trong ngữ cảnh phát triển phần mềm?

**Đáp án:** Là hành động, quyết định hoặc sự bỏ sót của con người tạo ra kết quả không chính xác, chẳng hạn hiểu sai requirement hoặc nhập sai cấu hình. Khái niệm này không phải đánh giá phẩm chất cá nhân.

**Câu 2.** Defect nằm ở đâu?

**Đáp án:** Trong một artifact/work product như requirement, thiết kế, code, cấu hình, test case, dữ liệu, script hoặc tài liệu.

**Câu 3.** Failure là gì?

**Đáp án:** Là sự kiện hệ thống hoặc thành phần không thực hiện chức năng được yêu cầu trong giới hạn đã xác định, được quan sát khi thực thi hoặc vận hành.

**Câu 4.** Có human error nhưng không có defect được đưa vào sản phẩm không?

**Đáp án:** Có. Sai sót có thể được review, compiler, validation hoặc một kiểm soát khác phát hiện và sửa trước khi artifact sai được sử dụng.

**Câu 5.** Vì sao defect có thể tồn tại mà chưa có failure?

**Đáp án:** Vì nhánh chứa defect chưa được kích hoạt, dữ liệu chưa đạt điều kiện, feature chưa bật hoặc môi trường chưa tạo ra tình huống liên quan.

**Câu 6.** Failure có luôn do defect trong code không?

**Đáp án:** Không. Failure có thể liên quan đến cấu hình, phần cứng, network, dependency hoặc tương tác giữa các thành phần. Cần điều tra artifact và điều kiện vận hành.

**Câu 7.** Exception có luôn là failure không?

**Đáp án:** Không. Exception có thể được xử lý đúng theo contract. Chỉ khi hành vi cuối không đáp ứng yêu cầu mới có failure.

**Câu 8.** Vì sao không nên kết luận “developer bất cẩn” trong incident review?

**Đáp án:** Vì cách nói đó không xác định artifact, điều kiện kích hoạt và lớp kiểm soát đã thất bại. Phân tích hệ thống giúp tạo hành động phòng ngừa có thể kiểm chứng.

**Câu 9.** Một defect có thể tạo nhiều failure không?

**Đáp án:** Có. Một defect có thể được kích hoạt trong nhiều workflow hoặc nhiều môi trường. Ngược lại, một failure cũng có thể do nhiều yếu tố cùng góp phần.

**Câu 10.** Defect report cần phân biệt điều gì?

**Đáp án:** Expected result, actual result, bước tái hiện, môi trường/dữ liệu, evidence và giả thuyết nguyên nhân. Không ghi suy đoán thành fact.

## 17. Tổng kết

Human error, defect và failure là ba khái niệm có quan hệ nhưng không đồng nghĩa:

- **Human error** là hành động, quyết định hoặc bỏ sót không chính xác trong quá trình làm việc.
- **Defect** là khiếm khuyết nằm trong một artifact như requirement, thiết kế, code, cấu hình, test hoặc tài liệu.
- **Failure** là hành vi sai của hệ thống được quan sát khi thực thi so với chức năng và giới hạn đã yêu cầu.
- Human error có thể đưa defect vào artifact, nhưng review, validation hoặc kiểm soát khác có thể chặn sai sót trước đó.
- Defect có thể tiềm ẩn và chỉ tạo failure khi điều kiện kích hoạt xuất hiện.
- Failure không nhất thiết bắt nguồn từ code; môi trường, dependency, phần cứng, cấu hình và tương tác cũng có thể tham gia.
- Exception, incident và defect report là những khái niệm khác nhau; cần dùng đúng theo ngữ cảnh.
- Phân tích sự cố cần bắt đầu từ failure có bằng chứng, dựng timeline, truy vết artifact, tách nguyên nhân trực tiếp và yếu tố góp phần.
- Phòng ngừa, review, static/dynamic testing, monitoring, containment và recovery là các lớp kiểm soát bổ trợ nhau.
- Giao tiếp cần phân biệt fact, inference và unknown; mô tả tác động và phạm vi mà không quy kết cá nhân.
- Sau khi sửa defect, cần test tái hiện, regression, đối soát dữ liệu và theo dõi để xác nhận phục hồi.

**Nguyên tắc thực hành:** khi gặp một failure, hãy ghi nhận điều hệ thống thực sự đã làm, xác định điều đáng lẽ phải xảy ra, rồi truy vết bằng chứng về artifact và điều kiện đã tạo ra sai lệch. Tìm hiểu human error để cải thiện cách công việc được thiết kế và kiểm soát; tìm defect để sửa đúng work product; xử lý failure để giảm tác động và xác nhận hệ thống phục hồi. Phân biệt đúng ba khái niệm giúp nhóm học từ sự cố và ngăn lỗi lặp lại một cách có hệ thống.
