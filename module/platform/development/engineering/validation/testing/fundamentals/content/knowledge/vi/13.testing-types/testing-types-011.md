# Giới hạn của việc suy luận chất lượng từ loại kiểm thử khác

**Chương:** Các loại kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kết quả của một loại kiểm thử chỉ hỗ trợ những kết luận nằm trong phạm vi mục tiêu, điều kiện, dữ liệu và bằng chứng đã thu thập.
2. Phân biệt loại kiểm thử, cấp độ kiểm thử, kỹ thuật thiết kế test và cách thức thực hiện để tránh suy luận sai giữa các khái niệm.
3. Nhận diện các kết luận không hợp lệ như unit test PASS đồng nghĩa hệ thống đúng, code coverage cao đồng nghĩa chất lượng cao, hoặc kiểm thử chức năng PASS đồng nghĩa sản phẩm an toàn và nhanh.
4. Đánh giá giới hạn của bằng chứng từ kiểm thử tĩnh/động, thủ công/tự động, functional/non-functional, unit/integration/system/E2E và các hoạt động kiểm thử khác.
5. Kết hợp nhiều nguồn bằng chứng theo rủi ro, truy vết từ yêu cầu đến tiêu chí và test, đồng thời nêu rõ điều chưa được kiểm tra.
6. Trình bày kết luận kiểm thử có điều kiện, có căn cứ và không khẳng định rộng hơn những gì kết quả thực sự chứng minh.

## 1. Một kết quả kiểm thử chứng minh được điều gì?

Giả sử nhóm phát triển một chức năng thanh toán. Toàn bộ unit test của hàm tính tổng tiền đều PASS. Điều đó là tín hiệu tốt: với các đầu vào, expected và nhánh đã được kiểm tra, hàm tính tổng cho kết quả như mong đợi. Nhưng liệu nhóm có thể kết luận:

- API thanh toán tích hợp đúng với cổng thanh toán?
- Đơn hàng không bao giờ bị thu tiền hai lần?
- Người dùng không thể xem giao dịch của tài khoản khác?
- Trang thanh toán hoạt động tốt trên mọi thiết bị?
- Hệ thống chịu được lượng truy cập cao vào ngày khuyến mãi?
- Giao dịch thực tế ở production luôn hoàn tất chính xác?

Không. Unit test của hàm tính tổng không cung cấp đủ bằng chứng cho các kết luận rộng như vậy. Các kết luận đó cần những căn cứ và hoạt động kiểm thử khác.

**Nguyên tắc cốt lõi:** kết quả kiểm thử chỉ hỗ trợ kết luận trong phạm vi hành vi, thuộc tính chất lượng, điều kiện, dữ liệu, phiên bản, môi trường và tiêu chí đã thực sự được kiểm tra. Một loại kiểm thử có thể cung cấp bằng chứng hữu ích cho một câu hỏi, nhưng không tự động chứng minh các câu hỏi khác.

Kiểm thử giúp giảm bất định và cung cấp thông tin để ra quyết định. Nó không chứng minh phần mềm không còn lỗi. Vì vậy, người kiểm thử cần diễn đạt rõ:

- Điều gì đã được kiểm tra?
- Dựa trên yêu cầu hoặc tiêu chí nào?
- Điều kiện và phạm vi nào đã được thực thi?
- Kết quả quan sát là gì?
- Kết luận nào được hỗ trợ?
- Những giới hạn và rủi ro nào vẫn còn?

## 2. Phân biệt loại kiểm thử, cấp độ, kỹ thuật và cách thực hiện

Nhiều kết luận sai bắt đầu từ việc dùng lẫn các khái niệm. Trước khi so sánh kết quả, cần biết đang nói về chiều phân loại nào.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Loại/mục tiêu kiểm thử** | Muốn đánh giá điều gì? | Functional, performance, security, usability, compatibility, regression |
| **Cấp độ kiểm thử** | Phạm vi phần mềm nào được kiểm tra? | Unit, component, integration, system, acceptance |
| **Kỹ thuật thiết kế test** | Chọn trường hợp kiểm thử như thế nào? | Equivalence partitioning, boundary value, decision table, state transition |
| **Cách thực hiện** | Ai hoặc công cụ nào thực hiện? | Manual, automated, exploratory, scripted |
| **Trạng thái/kết quả** | Điều gì xảy ra trong lần chạy? | PASS, FAIL, BLOCKED, INCONCLUSIVE |
| **Chỉ số bao phủ** | Phần nào của phạm vi đã được chạm tới? | Requirement coverage, condition coverage, branch coverage, risk coverage |

Các chiều này có thể kết hợp. Ví dụ, nhóm có thể thực hiện kiểm thử bảo mật ở cấp API bằng script tự động, dùng kỹ thuật phân hoạch dữ liệu và ghi kết quả FAIL. Một kiểm thử hiệu năng có thể chạy ở cấp component hoặc system. Một exploratory test thủ công có thể đánh giá usability ở cấp sản phẩm.

Không thể kết luận rằng một loại kiểm thử thay thế được loại khác chỉ vì chúng cùng chạy trên một bản build. Cũng không thể kết luận rằng automation là một loại chất lượng hoặc E2E là một loại kỹ thuật thiết kế test.

## 3. Từ bằng chứng đến kết luận: chuỗi suy luận cần giữ nguyên

Một kết luận kiểm thử đáng tin cậy cần nối được các mắt xích:

1. **Nhu cầu hoặc rủi ro:** điều gì cần được bảo vệ?
2. **Yêu cầu/tiêu chí:** hành vi hoặc thuộc tính nào được mong đợi?
3. **Điều kiện kiểm thử:** khía cạnh nào có thể kiểm tra?
4. **Test case và dữ liệu:** tình huống cụ thể nào được thực thi?
5. **Môi trường và phiên bản:** kết quả thu được ở đâu và trên bản nào?
6. **Bằng chứng:** actual được quan sát bằng cách nào?
7. **Kết quả:** tiêu chí đã đạt, không đạt hay chưa thể kết luận?
8. **Kết luận có giới hạn:** kết quả hỗ trợ phát biểu nào và chưa hỗ trợ phát biểu nào?

~~~mermaid
flowchart TD
    A["Nhu cầu / rủi ro"] --> B["Yêu cầu và tiêu chí chất lượng"]
    B --> C["Điều kiện và test case"]
    C --> D["Dữ liệu + phiên bản + môi trường"]
    D --> E["Thực thi và quan sát"]
    E --> F["Bằng chứng / kết quả"]
    F --> G["Kết luận trong phạm vi đã kiểm tra"]
    G --> H["Giới hạn và rủi ro còn lại"]
~~~

Nếu thiếu một mắt xích, kết luận có thể bị phóng đại. Ví dụ, nếu test chỉ kiểm tra status code HTTP 200 mà không kiểm tra dữ liệu lưu, không thể kết luận nghiệp vụ đã hoàn tất đúng. Nếu test chạy trên sandbox, không thể tự động mở rộng kết luận sang mọi điều kiện của nhà cung cấp production.

## 4. Giới hạn khi suy luận giữa các cấp độ kiểm thử

Các cấp độ kiểm thử cung cấp góc nhìn khác nhau. Kết quả ở cấp thấp thường có tốc độ và khả năng khoanh vùng tốt; cấp cao kiểm tra sự phối hợp rộng hơn nhưng có nhiều biến số hơn.

| Kết quả quan sát | Có thể hỗ trợ kết luận | Không đủ để kết luận |
|---|---|---|
| Unit test PASS | Đơn vị được kiểm tra đáp ứng assertion với dữ liệu và dependency đã dùng | Tích hợp, cấu hình, UI, luồng toàn hệ thống hoặc production đều đúng |
| Component test PASS | Thành phần đáp ứng hành vi trong phạm vi và dependency được thiết lập | Các thành phần khác triển khai hợp đồng tương thích hoặc vận hành đúng |
| Contract test PASS | Hai phía phù hợp với phần hợp đồng được kiểm tra | Luồng nghiệp vụ xuyên hệ thống hoàn tất hoặc hệ thống chịu tải thực tế |
| Integration test PASS | Các thành phần được kết nối trong kịch bản đã thử trao đổi đúng | Mọi hành trình E2E, mọi dữ liệu và mọi lỗi dependency đều được xử lý đúng |
| System test PASS | Các tiêu chí hệ thống đã kiểm tra đạt trong môi trường cụ thể | Mọi nhu cầu người dùng, mọi nền tảng và mọi điều kiện vận hành đều đạt |
| E2E test PASS | Hành trình được chọn hoàn tất theo các assertion trong môi trường đã chạy | Tất cả chức năng, mọi tổ hợp, mọi rủi ro nội bộ hoặc mọi luồng khác đều đúng |
| Acceptance test PASS | Các tiêu chí chấp nhận đã thực hiện được đáp ứng | Người dùng thực tế luôn hài lòng, sản phẩm phù hợp mọi thị trường hoặc không còn defect |

### 4.1. Unit test không chứng minh tích hợp đúng

Một unit test có thể thay database và payment gateway bằng mock. Test xác nhận logic của Order Service gọi đúng phương thức với tham số dự kiến. Nhưng khi kết nối thật, schema có thể khác, timeout có thể xuất hiện, transaction có thể rollback hoặc callback có thể đến sai thứ tự.

Do đó, unit test cần được bổ sung bằng contract test, integration test hoặc E2E phù hợp với rủi ro ranh giới. Không cần đưa mọi logic xuống E2E; chỉ cần bổ sung bằng chứng ở nơi có tương tác thật.

### 4.2. Integration test không chứng minh hành trình người dùng

Hai service có thể trao đổi đúng API nhưng giao diện gửi sai dữ liệu, người dùng không thể hoàn thành thao tác hoặc thông báo cuối không xuất hiện. Integration test thường không kiểm tra toàn bộ hành trình và trải nghiệm.

Nếu yêu cầu liên quan tới kết quả người dùng, cần thêm system, E2E, acceptance hoặc usability test phù hợp.

### 4.3. E2E test không chứng minh mọi logic bên trong

Một E2E test thành công có thể chỉ đi qua một nhánh dữ liệu phổ biến. Nó không tự kiểm tra mọi giá trị biên, nhánh lỗi, quyền, trạng thái hoặc tổ hợp đầu vào. Một test E2E có thể PASS trong khi một nhánh hiếm ở hàm tính thuế vẫn sai.

Hãy giữ unit/component test cho logic chi tiết, test theo kỹ thuật dữ liệu cho biên và test ở cấp cao cho các hành trình trọng yếu.

### 4.4. Acceptance test không đồng nghĩa với sự hài lòng phổ quát

Acceptance test xác minh các tiêu chí đã thống nhất với bên liên quan. Nếu tiêu chí thiếu người dùng khuyết tật, ngôn ngữ khác, thiết bị cũ hoặc luồng thực tế, kết quả PASS không bao phủ các nhóm đó. Cần xác định nhóm người dùng, bối cảnh và tiêu chí usability/accessibility riêng khi có rủi ro.

## 5. Kiểm thử chức năng không thay thế kiểm thử phi chức năng

Một chức năng có thể trả kết quả nghiệp vụ đúng nhưng vẫn có chất lượng kém ở các thuộc tính khác.

| Loại kiểm thử | Câu hỏi chính | Bằng chứng thường dùng | Không tự chứng minh |
|---|---|---|---|
| Functional | Hệ thống làm đúng chức năng và quy tắc không? | Expected/actual, trạng thái, dữ liệu, response | Hiệu năng, bảo mật, usability hoặc khả năng phục hồi |
| Performance | Hệ thống đáp ứng tải và ngưỡng thời gian không? | Latency, throughput, error rate, tài nguyên | Quy tắc nghiệp vụ đúng ở mọi nhánh |
| Load | Hệ thống hoạt động thế nào dưới tải dự kiến? | Throughput, p95/p99, tỷ lệ lỗi | Khả năng chịu tải vượt xa workload đã thử |
| Stress | Hệ thống phản ứng thế nào khi vượt giới hạn? | Điểm bão hòa, lỗi, phục hồi | Mọi kiểu failure hoặc mọi quy mô tải |
| Security | Có thể khai thác lỗ hổng hoặc vượt kiểm soát không? | Phát hiện, bằng chứng khai thác, cấu hình | Không tồn tại mọi lỗ hổng chưa biết |
| Usability | Người dùng có thể hoàn thành nhiệm vụ hiệu quả không? | Quan sát, tỷ lệ hoàn thành, thời gian, phản hồi | Mọi chức năng backend đúng hoặc an toàn |
| Accessibility | Người dùng có nhu cầu hỗ trợ tiếp cận sử dụng được không? | Kiểm tra bàn phím, screen reader, tương phản, semantic | Trải nghiệm hoàn hảo cho mọi người dùng |
| Compatibility | Hành vi có phù hợp môi trường/thiết bị được hỗ trợ không? | Ma trận trình duyệt, OS, thiết bị, phiên bản | Mọi thiết bị và phiên bản ngoài ma trận |
| Reliability/recovery | Hệ thống duy trì hoặc phục hồi dịch vụ ra sao? | MTTR, lỗi, phục hồi, tính nhất quán | Không bao giờ xảy ra gián đoạn |

### 5.1. Ví dụ: chức năng đúng nhưng chậm

API tìm kiếm trả đúng danh sách sản phẩm với dữ liệu nhỏ. Functional test PASS. Nhưng khi có 5.000 request đồng thời, p95 tăng lên 12 giây và tỷ lệ timeout vượt ngưỡng. Chất lượng chức năng của kịch bản đã thử không thể dùng để kết luận hiệu năng đạt.

### 5.2. Ví dụ: chức năng đúng nhưng không an toàn

Người dùng có thể xem đơn hàng của chính mình, và luồng mua hàng E2E PASS. Tuy nhiên, nếu thay order ID trong request, API trả dữ liệu đơn của người khác, hệ thống vẫn có lỗi phân quyền nghiêm trọng. Cần security test kiểm tra quyền ở ranh giới API và dữ liệu.

### 5.3. Ví dụ: chức năng đúng nhưng khó sử dụng

Người dùng có thể hoàn tất đăng ký khóa học trong test scripted. Nhưng người dùng thật có thể không hiểu thông báo lỗi, không tìm thấy nút tiếp tục hoặc không dùng được bàn phím. Functional PASS không chứng minh usability hoặc accessibility đạt.

## 6. Kiểm thử tĩnh và động có giới hạn khác nhau

| Hoạt động | Có thể phát hiện | Không thể tự chứng minh |
|---|---|---|
| Review yêu cầu | Mơ hồ, mâu thuẫn, thiếu điều kiện | Hành vi thực tế của bản chạy |
| Review thiết kế | Rủi ro kiến trúc, phụ thuộc, thiếu xử lý | Mọi lỗi runtime |
| Static analysis | Một số lỗi kiểu, luồng dữ liệu, quy tắc mã, pattern nguy hiểm | Mọi failure khi chạy hoặc đúng đắn nghiệp vụ |
| Lint/format/type check | Quy ước, cú pháp, kiểu và một số vấn đề tĩnh | Tính đúng của mọi kết quả nghiệp vụ |
| Dynamic testing | Hành vi thực thi trong điều kiện đã chạy | Những nhánh, dữ liệu, môi trường chưa được thử |

Ví dụ, static analysis không phát hiện lỗi cấu hình endpoint chỉ xuất hiện ở staging nếu cấu hình đó không nằm trong phạm vi phân tích. Ngược lại, một bộ dynamic test PASS không chứng minh mã không có dead code, secret hard-code hoặc vi phạm quy tắc cấu trúc chưa được thực thi.

Kết hợp review, static analysis và dynamic testing giúp tăng độ rộng bằng chứng. Không có một hoạt động đơn lẻ nào thay thế toàn bộ hoạt động còn lại.

## 7. Kiểm thử thủ công và tự động: kết quả không thể suy rộng giống nhau

Automation là cách thực hiện kiểm thử; nó không tự xác định chất lượng của oracle, dữ liệu hay phạm vi.

| Cách thực hiện | Điểm mạnh | Giới hạn suy luận |
|---|---|---|
| Manual scripted | Người kiểm thử quan sát linh hoạt, có thể đánh giá nội dung và tương tác | Kết quả phụ thuộc người thực hiện, bước và khả năng lặp lại |
| Exploratory manual | Tìm tình huống bất ngờ, học sản phẩm và đặt câu hỏi mới | Không tự tạo ra độ bao phủ đầy đủ hoặc kết quả tái lập nếu thiếu ghi chép |
| Automated scripted | Lặp lại nhanh, so sánh nhất quán, tích hợp CI | Chỉ kiểm tra điều đã lập trình; assertion sai có thể tạo PASS giả |
| Automated exploratory/AI-assisted | Có thể mở rộng khám phá hoặc tạo gợi ý | Cần xác minh đầu ra, kiểm soát dữ liệu và xác định oracle |

### 7.1. Automation PASS không đồng nghĩa sản phẩm tốt

Một script có thể:

- Chỉ kiểm tra status code 200.
- Dùng mock phản hồi luôn thành công.
- Tính expected bằng cùng hàm với actual.
- Bỏ qua assertion khi selector không tìm thấy.
- Chạy trên dữ liệu quá đơn giản.

Trong các trường hợp đó, automation có thể PASS nhưng bằng chứng yếu. Chất lượng phụ thuộc vào việc test có thể phát hiện hành vi sai hay không.

### 7.2. Manual test không đồng nghĩa kiểm tra hời hợt

Exploratory testing có mục tiêu, ghi chép và bằng chứng tốt có thể tìm được rủi ro mà test tự động chưa mô tả. Nhưng một phiên khám phá ngắn không chứng minh mọi lần chạy, mọi người dùng hoặc mọi môi trường đều đúng. Phát hiện quan trọng nên được ghi thành test case có thể tái hiện hoặc chuyển thành kiểm tra tự động khi phù hợp.

## 8. Code coverage và test coverage không phải thước đo chất lượng duy nhất

Coverage thường bị hiểu nhầm thành bằng chứng rằng sản phẩm đã được kiểm tra đầy đủ.

| Chỉ số | Cho biết | Không chứng minh |
|---|---|---|
| Line coverage | Dòng mã nào đã được thực thi | Assertion có kiểm tra kết quả đúng hay không |
| Statement coverage | Câu lệnh nào đã chạy | Mọi nhánh và tổ hợp điều kiện đã chạy |
| Branch coverage | Nhánh quyết định nào đã được đi qua | Mọi giá trị dữ liệu hoặc đường đi phức tạp đã đúng |
| Condition coverage | Điều kiện Boolean nào đã nhận giá trị true/false | Mọi tổ hợp điều kiện đã được kiểm tra |
| Requirement coverage | Yêu cầu nào có liên kết tới test | Test đủ sâu, expected đúng hoặc rủi ro đã được kiểm soát |
| Test condition coverage | Điều kiện kiểm thử nào có test | Mọi trạng thái, dữ liệu và môi trường đã được thử |
| Risk coverage | Rủi ro nào có hoạt động kiểm tra hoặc biện pháp | Rủi ro đã biến mất hoàn toàn |
| Platform coverage | Nền tảng nào có kiểm tra | Mọi thiết bị/phiên bản ngoài ma trận đều hoạt động |

### 8.1. 100% line coverage vẫn có thể có lỗi

Giả sử hàm tính phí đã chạy qua mọi dòng, nhưng test chỉ kiểm tra rằng hàm trả về một số dương. Nếu hàm trả 10.000 thay vì 20.000, assertion vẫn có thể PASS. Coverage cao không thay thế expected chính xác.

### 8.2. 100% requirement coverage không chứng minh mọi điều kiện đã được thử

Một yêu cầu “người dùng có thể đăng nhập” có thể cần kiểm tra mật khẩu đúng/sai, tài khoản khóa, token hết hạn, MFA, rate limit, phục hồi mật khẩu, quyền và nhiều nền tảng. Một test happy path liên kết với yêu cầu không bao phủ toàn bộ rủi ro của yêu cầu đó.

### 8.3. Dùng coverage để tìm khoảng trống, không để tuyên bố chất lượng tuyệt đối

Coverage hữu ích khi:

- Xác định phần mã hoặc yêu cầu chưa có test.
- So sánh xu hướng giữa các lần thay đổi.
- Phát hiện test suite bỏ sót nhánh quan trọng.
- Hỗ trợ ưu tiên bổ sung test theo rủi ro.

Không nên đặt mục tiêu phần trăm coverage như thước đo duy nhất hoặc khuyến khích viết assertion yếu chỉ để tăng số.

## 9. Kết quả trên một môi trường không đại diện cho mọi môi trường

Một test PASS có phạm vi môi trường rõ ràng:

- Build/version đã chạy.
- Cấu hình, feature flag và endpoint.
- Hệ điều hành, trình duyệt, thiết bị.
- Database, runtime, dependency version.
- Dữ liệu, tài khoản, quyền và trạng thái.
- Tải, mạng, múi giờ và thời điểm.

Ví dụ, ứng dụng chạy đúng trên trình duyệt Chromium phiên bản hiện tại không chứng minh hoạt động đúng trên Safari, thiết bị di động hoặc phiên bản cũ trong ma trận hỗ trợ.

### 9.1. Staging PASS không chứng minh production PASS

Staging có thể khác production về:

- Quy mô dữ liệu và mức tải.
- Cấu hình mạng, cache và quota.
- Nhà cung cấp hoặc chế độ sandbox.
- Quyền và feature flag.
- Dữ liệu lịch sử và hành vi người dùng.
- Chính sách quan sát, backup và phục hồi.

Staging cung cấp bằng chứng quan trọng trước phát hành nhưng không thay thế giám sát production, canary hoặc các kiểm tra vận hành an toàn.

### 9.2. Sandbox PASS không chứng minh nhà cung cấp thật luôn đúng

Sandbox có thể mô phỏng một tập kết quả hữu hạn, có giới hạn về tải và độ trễ. Test sandbox xác minh tích hợp trong phạm vi sandbox hỗ trợ. Các khác biệt production cần được ghi nhận và quản lý bằng contract, monitoring, reconciliation và kế hoạch ứng phó.

### 9.3. Một lần PASS không chứng minh tính ổn định theo thời gian

Một test chạy thành công một lần có thể không phát hiện lỗi phụ thuộc thời gian, race condition, tải hoặc dữ liệu hiếm. Với rủi ro phù hợp, cần chạy lặp, kiểm thử đồng thời, soak, recovery hoặc theo dõi dài hạn.

## 10. Không suy luận chất lượng của toàn sản phẩm từ một luồng thành công

Một E2E test có thể kiểm tra mua hàng thành công với một tài khoản, một sản phẩm, một phương thức thanh toán và một trình duyệt. Nó không tự kiểm tra:

- Mua hàng bị từ chối hoặc hủy.
- Mã giảm giá hết hạn hoặc vượt giới hạn.
- Tồn kho thay đổi đồng thời.
- Người dùng không có quyền.
- Callback lặp hoặc đến trễ.
- Thiết bị, trình duyệt và ngôn ngữ khác.
- Tải cao và khả năng phục hồi.

Kết luận phù hợp là: “Hành trình mua hàng thành công với dữ liệu, tài khoản, trình duyệt, build và sandbox đã nêu đạt các tiêu chí đã kiểm tra.” Kết luận không phù hợp là: “Chức năng mua hàng đã hoàn toàn đúng và sẵn sàng trong mọi điều kiện.”

## 11. Ví dụ tổng hợp: đánh giá bằng chứng cho một bản phát hành

### 11.1. Bối cảnh

Một phiên bản mới của ứng dụng bán hàng thay đổi quy tắc giảm giá và luồng thanh toán. Nhóm có các kết quả:

| Hoạt động | Kết quả | Phạm vi |
|---|---|---|
| Unit test Pricing | 100% test đã chọn PASS | Các hàm tính giá và giới hạn giảm |
| Branch coverage Pricing | 92% | Mã của module Pricing |
| Contract test Payment Adapter | PASS | Schema request/response được kiểm tra với hợp đồng |
| Integration test Order–Payment | PASS | Một số kịch bản sandbox |
| E2E mua hàng thành công | PASS | Một hành trình với một trình duyệt và tài khoản test |
| Security test phân quyền đơn hàng | FAIL | API cho phép truy cập đơn của tài khoản khác |
| Performance test | Chưa chạy | Chưa có bằng chứng về tải |

### 11.2. Những kết luận hợp lệ

- Các unit test Pricing đã chạy đạt với tập dữ liệu và assertion đã xác định.
- Contract test đã kiểm tra đạt phần hợp đồng Payment Adapter trong phạm vi test.
- Integration test đạt ở các kịch bản sandbox đã thực thi.
- Hành trình mua hàng thành công đã đạt trên môi trường và điều kiện đã ghi.
- Có một failure bảo mật phân quyền cần được điều tra và xử lý.
- Hiệu năng chưa có bằng chứng vì test chưa chạy.

### 11.3. Những kết luận không hợp lệ

- “Branch coverage 92% nghĩa là Pricing đúng 92%.”
- “E2E PASS nghĩa là toàn bộ luồng mua hàng không còn lỗi.”
- “Contract PASS nghĩa là gateway production luôn xử lý đúng.”
- “Các test chức năng PASS nghĩa là ứng dụng an toàn.”
- “Chưa có performance test nhưng hệ thống chắc chắn đáp ứng tải.”

### 11.4. Báo cáo kết luận có trách nhiệm

Một kết luận phù hợp có thể viết:

> Các kiểm thử Pricing, contract và integration đã chạy đạt trong phạm vi dữ liệu, hợp đồng và sandbox được ghi nhận. Một hành trình E2E mua hàng thành công cũng đạt trên staging với cấu hình đã nêu. Tuy nhiên, security test phát hiện API có thể trả dữ liệu đơn hàng của tài khoản khác; đây là rủi ro cần xử lý trước khi chấp nhận phát hành theo chính sách bảo mật của sản phẩm. Kiểm thử hiệu năng chưa được thực hiện, vì vậy chưa có bằng chứng để kết luận về khả năng đáp ứng tải. Branch coverage 92% chỉ phản ánh phạm vi nhánh đã thực thi, không phải tỷ lệ chất lượng.

Kết luận này phân biệt điều đã biết, điều chưa biết và rủi ro cần quyết định.

## 12. Phương pháp kiểm tra một kết luận chất lượng

Khi đọc báo cáo hoặc nghe nhận định “sản phẩm đã được kiểm thử”, hãy đặt các câu hỏi sau:

### 12.1. Kết luận đang nói về thuộc tính nào?

Đúng chức năng, hiệu năng, bảo mật, usability, accessibility, compatibility, reliability hay maintainability? Một kết quả chỉ có ý nghĩa khi thuộc tính được xác định.

### 12.2. Loại kiểm thử nào tạo ra bằng chứng?

Đó là unit, integration, E2E, security, performance, review, static analysis hay exploratory? Cách thực hiện manual hay automated? Đừng dùng tên chung “đã test” thay cho phạm vi thực tế.

### 12.3. Test đã kiểm tra những điều kiện nào?

Xem đầu vào, trạng thái, vai trò, dữ liệu biên, lỗi, môi trường, nền tảng và dependency. Nếu chỉ có một luồng thành công, kết luận phải giới hạn ở luồng đó.

### 12.4. Expected có nguồn đáng tin cậy không?

Expected có đến từ requirement/contract đã duyệt không? Có dùng cùng logic với implementation để tính expected không? Nếu oracle sai, test PASS không có giá trị chứng minh.

### 12.5. Bằng chứng quan sát có đủ không?

Chỉ xem UI hay status code? Có cần kiểm tra trạng thái lưu, event, side effect, log, trace hoặc metric? Assertion có thể phát hiện sai lệch quan trọng không?

### 12.6. Có khoảng trống hoặc giới hạn nào?

Ghi test chưa chạy, môi trường khác biệt, dependency giả lập, test flaky, dữ liệu chưa đại diện, coverage chưa đủ và defect còn mở.

### 12.7. Kết luận có vượt quá bằng chứng không?

So từng câu trong kết luận với kết quả và điều kiện đã ghi. Thay các câu tuyệt đối bằng phát biểu có phạm vi, ví dụ “đạt trong các kịch bản đã kiểm tra trên staging” thay vì “hoạt động hoàn hảo”.

## 13. Kết hợp bằng chứng theo rủi ro

Không có một loại kiểm thử duy nhất có thể bao phủ tất cả rủi ro. Hãy xây dựng danh mục bằng chứng theo thuộc tính chất lượng và cấp độ.

### 13.1. Ma trận minh họa

| Rủi ro / thuộc tính | Unit / component | Contract / integration | System / E2E | Non-functional / vận hành |
|---|---|---|---|---|
| Tính toán giá sai | Công thức, biên, rounding | Mapping giá giữa service | Tổng tiền trên hành trình mua | Theo dõi sai lệch giao dịch |
| Thanh toán trùng | Idempotency logic | Retry, callback, contract | Hành trình timeout và đối soát | Metric giao dịch trùng, cảnh báo |
| Vượt quyền truy cập | Logic policy | Middleware/API authorization | Hành trình người dùng khác chủ đơn | Security assessment/monitoring |
| Hiệu năng chậm | Benchmark hàm nóng | Latency giữa service | Workload hành trình | Load/stress/soak test |
| Không tương thích UI | Component rendering | API schema tương thích | E2E trên ma trận trình duyệt | Compatibility/accessibility test |
| Phục hồi sau lỗi | Retry/state logic | Dependency timeout/failure | Hành trình khôi phục | Recovery/chaos test có kiểm soát |

Ma trận này không bắt buộc mọi ô phải có test. Nhóm chọn hoạt động dựa trên mức rủi ro, kiến trúc, chi phí và tiêu chí chấp nhận. Nếu một ô không có bằng chứng, ghi rõ lý do và rủi ro tồn dư.

### 13.2. Dùng nhiều nguồn bằng chứng có chủ đích

Ví dụ với thanh toán:

- Unit test xác minh quy tắc trạng thái.
- Contract test xác minh request/response và callback schema.
- Integration test xác minh adapter, queue và database phối hợp.
- E2E xác minh hành trình mua hàng.
- Security test xác minh quyền và chữ ký callback.
- Performance test xác minh tải và latency.
- Monitoring/reconciliation phát hiện sai lệch sau phát hành.

Các hoạt động này không lặp lại vô ích nếu mỗi hoạt động trả lời một câu hỏi riêng. Chúng tạo thành bằng chứng bổ trợ.

### 13.3. Ưu tiên theo rủi ro, không theo sự dễ đo

Code coverage dễ thu thập hơn usability hoặc recovery, nhưng điều đó không có nghĩa coverage quan trọng hơn mọi thuộc tính khác. Ưu tiên cần xét:

- Khả năng xảy ra failure.
- Mức độ tác động.
- Số người dùng và giao dịch bị ảnh hưởng.
- Khả năng phát hiện trước khi gây hậu quả.
- Khả năng phục hồi.
- Yêu cầu pháp lý, hợp đồng hoặc chính sách.

Một rủi ro bảo mật hoặc tài chính có thể cần bằng chứng chuyên biệt dù tốn công hơn.

## 14. Các lỗi suy luận thường gặp

| Lỗi suy luận | Vì sao sai | Cách diễn đạt/đánh giá đúng |
|---|---|---|
| Unit test PASS nên hệ thống đúng | Unit không kiểm tra mọi tích hợp và môi trường | Unit logic đã đạt; cần bằng chứng ở ranh giới liên quan |
| E2E PASS nên không còn defect | E2E chỉ chạy một số hành trình và dữ liệu | Hành trình được chọn đạt trong điều kiện đã ghi |
| Functional PASS nên hệ thống an toàn | Chức năng đúng không chứng minh kiểm soát bảo mật | Cần security test và đánh giá rủi ro riêng |
| 100% code coverage nghĩa là chất lượng 100% | Coverage không đo chất lượng assertion hoặc expected | Coverage chỉ cho biết mã được thực thi |
| Automation nhiều nghĩa là chất lượng cao | Script có thể yếu, flaky hoặc oracle sai | Đánh giá giá trị phát hiện, độ ổn định và rủi ro |
| Staging PASS nghĩa là production PASS | Cấu hình, tải, dữ liệu và dependency có thể khác | Nêu môi trường và bổ sung giám sát/canary |
| Không thấy lỗi nghĩa là không có lỗi | Test có thể bỏ sót nhánh hoặc không có oracle | Nêu phạm vi đã thử và rủi ro chưa kiểm tra |
| Một lần PASS chứng minh ổn định | Không kiểm tra tính lặp, tải và thời gian | Chạy lặp hoặc kiểm tra độ bền theo rủi ro |
| Test bị BLOCKED có thể tính là PASS | Không có bằng chứng về hành vi | Ghi BLOCKED và theo dõi khoảng trống |
| Test dùng mock chứng minh provider thật | Mock chỉ mô phỏng hành vi được lập trình | Bổ sung contract/sandbox/production evidence phù hợp |
| Acceptance PASS nghĩa mọi người dùng hài lòng | Tiêu chí có thể chưa đại diện mọi nhóm/bối cảnh | Bổ sung usability/accessibility/research |

## 15. Mẫu ghi kết luận kiểm thử có giới hạn

Có thể dùng mẫu sau trong báo cáo kiểm thử hoặc quyết định phát hành:

~~~text
PHẠM VI:
  Chức năng/hành trình/phiên bản được đánh giá

THUỘC TÍNH:
  Functional / Security / Performance / Usability / ...

LOẠI VÀ CẤP KIỂM THỬ:
  Ví dụ: automated integration test, E2E manual, security assessment

ĐIỀU KIỆN:
  Môi trường, dữ liệu, vai trò, cấu hình, dependency, thời điểm

CĂN CỨ:
  Requirement / acceptance criteria / contract / ngưỡng đã duyệt

BẰNG CHỨNG:
  Test ID, kết quả, log/trace, metric, artifact, defect liên quan

KẾT LUẬN ĐƯỢC HỖ TRỢ:
  Điều gì đạt hoặc không đạt trong phạm vi đã chạy

GIỚI HẠN:
  Điều kiện, nền tảng, nhánh, tải hoặc dependency chưa kiểm tra

RỦI RO CÒN LẠI:
  Tác động có thể xảy ra và biện pháp giảm thiểu

QUYẾT ĐỊNH / OWNER:
  Người chịu trách nhiệm và hành động tiếp theo
~~~

### 15.1. Ví dụ viết lại kết luận

**Câu quá rộng:** “Ứng dụng đã được kiểm thử và chất lượng tốt.”

**Câu có giới hạn:** “Các test chức năng tự động cho luồng đăng nhập và mua hàng thành công đã PASS trên staging build 4.2.1 với Chromium và dữ liệu thử đã nêu. Security test cho quyền truy cập đơn hàng còn một defect mức cao; kiểm thử hiệu năng trên tải mục tiêu chưa chạy. Vì vậy, bằng chứng hiện có hỗ trợ kết luận về các hành trình chức năng đã thử, chưa đủ để kết luận toàn bộ yêu cầu bảo mật và hiệu năng đạt.”

## 16. Bài tập vận dụng

### Bài tập 1 — Phân tích kết luận quá rộng

**Tình huống:** Báo cáo ghi: “Tất cả test E2E đều PASS, do đó hệ thống không có lỗi.” Bộ E2E gồm ba kịch bản mua hàng thành công trên một trình duyệt, dùng sandbox thanh toán.

Hãy chỉ ra ít nhất năm giới hạn của kết luận và viết lại một câu phù hợp.

**Gợi ý đáp án:**

- Chỉ có ba hành trình thành công.
- Chỉ có một trình duyệt.
- Chỉ chạy trên một môi trường/build cụ thể.
- Sandbox không đại diện toàn bộ provider production.
- Không có bằng chứng cho luồng từ chối, pending, timeout, retry, phân quyền hoặc tải.
- Không thể chứng minh không còn lỗi.

Kết luận phù hợp: “Ba hành trình mua hàng thành công đã đạt trên trình duyệt và môi trường staging/sandbox được ghi nhận. Các luồng lỗi, nền tảng khác, bảo mật và hiệu năng chưa được bao phủ bởi kết quả này.”

### Bài tập 2 — Chọn bằng chứng bổ sung

**Tình huống:** Unit test cho hàm tính phí giao hàng PASS. Người dùng phản ánh tổng tiền trên hóa đơn khác số tiền đã thu.

Hãy đề xuất các loại kiểm thử và điểm quan sát bổ sung.

**Gợi ý đáp án:**

- Unit/boundary test cho quy tắc phí và làm tròn.
- Component test cho mapping giữa pricing và order.
- Contract/integration test cho dữ liệu truyền sang payment.
- E2E cho hành trình checkout và hóa đơn.
- Đối chiếu request/response, order record, invoice record và transaction sandbox.
- Kiểm tra currency, timezone nếu có quy tắc liên quan, thuế, discount và phí phát sinh.

Unit PASS chỉ xác nhận hàm đã thử; cần xác minh dữ liệu có được truyền và lưu đúng xuyên hệ thống không.

### Bài tập 3 — Coverage và chất lượng

**Tình huống:** Một module có 100% line coverage nhưng chỉ có assertion kiểm tra response không null. Có thể kết luận module được kiểm thử đầy đủ không? Hãy đề xuất cải thiện.

**Gợi ý đáp án:**

Không. Assertion quá yếu có thể cho PASS khi giá trị sai. Cần expected theo căn cứ, kiểm tra giá trị và trạng thái, bổ sung branch/condition coverage có ý nghĩa, dữ liệu biên và trường hợp lỗi. Đánh giá rủi ro thay vì chỉ tăng phần trăm coverage.

### Bài tập 4 — Viết báo cáo có giới hạn

**Tình huống:** Performance test chạy 30 phút trên staging với 500 virtual users. p95 đạt 1,8 giây trong khi ngưỡng là 2 giây. Không thử tải tăng đột biến, soak dài hoặc production.

Hãy viết một kết luận không phóng đại kết quả.

**Gợi ý đáp án:**

“Trong bài kiểm thử staging kéo dài 30 phút với workload 500 virtual users đã mô tả, p95 đo được là 1,8 giây và đạt ngưỡng 2 giây. Kết quả chưa cung cấp bằng chứng về spike load, soak dài hạn, cấu hình production hoặc tải ngoài workload đã thử.”

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Một unit test PASS có chứng minh API tích hợp đúng với database không?  
**Đáp án:** Không. Unit test có thể dùng dependency giả lập; cần integration/contract test cho ranh giới thực.

**Câu 2.** Vì sao E2E PASS không chứng minh mọi nhánh logic đều đúng?  
**Đáp án:** E2E chỉ thực thi các hành trình và dữ liệu đã chọn; nhiều nhánh, giá trị biên và trạng thái khác có thể chưa được chạy.

**Câu 3.** Functional test PASS có chứng minh hệ thống an toàn không?  
**Đáp án:** Không. Cần kiểm tra bảo mật, quyền, dữ liệu, cấu hình và các rủi ro liên quan.

**Câu 4.** 100% line coverage có nghĩa mọi kết quả đã được assertion chính xác không?  
**Đáp án:** Không. Line coverage cho biết dòng mã được thực thi, không đánh giá chất lượng expected hoặc assertion.

**Câu 5.** Test dùng sandbox PASS hỗ trợ kết luận nào?  
**Đáp án:** Tích hợp đạt trong phạm vi hành vi và điều kiện sandbox đã kiểm tra; không chứng minh toàn bộ hành vi production.

**Câu 6.** Khi test bị BLOCKED, có được tính là PASS để báo cáo không?  
**Đáp án:** Không. BLOCKED thể hiện chưa có bằng chứng do thiếu điều kiện thực thi; phải nêu khoảng trống và rủi ro.

**Câu 7.** Một kết luận chất lượng tốt cần thể hiện điều gì?  
**Đáp án:** Phạm vi, thuộc tính, loại/cấp test, điều kiện, căn cứ, bằng chứng, kết quả, giới hạn và rủi ro còn lại.

## Ghi nhớ

Không được suy rộng chất lượng từ một loại kiểm thử sang thuộc tính hoặc phạm vi mà loại kiểm thử đó chưa đánh giá. Unit, integration, system, E2E và acceptance tạo bằng chứng ở những ranh giới khác nhau; functional, security, performance, usability và các loại phi chức năng trả lời những câu hỏi chất lượng khác nhau. Static/dynamic, manual/automated và coverage cũng có giới hạn riêng.

Hãy nối kết luận với yêu cầu, test case, dữ liệu, môi trường và bằng chứng cụ thể. Dùng nhiều nguồn kiểm tra bổ trợ theo rủi ro, ghi rõ điều chưa chạy và tránh các phát biểu tuyệt đối như “không còn lỗi” hoặc “chất lượng 100%”. Một báo cáo tốt không chỉ nói test PASS hay FAIL; nó giải thích **điều gì đã được chứng minh trong phạm vi nào và điều gì vẫn chưa biết**.
