# Phân biệt kiểm tra cú pháp, cảnh báo công cụ và kết luận về nhu cầu

> **Chương:** Kiểm thử tĩnh và động  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần phân biệt ba loại kết quả?

Một nhóm phát triển chức năng giữ ghế cho ứng dụng đặt vé. Trước khi gửi bản build, pipeline chạy kiểm tra cú pháp, linter và static analyzer. Kết quả:

- Không có lỗi cú pháp.
- Linter cảnh báo một biến chưa dùng và một nhánh điều kiện đáng ngờ.
- Static analyzer cảnh báo một giá trị có thể là null.
- Tất cả unit test hiện có đều pass.

Có thể kết luận chức năng giữ ghế đáp ứng nhu cầu chưa? **Chưa.** Các kết quả trên trả lời những câu hỏi khác nhau:

1. **Kiểm tra cú pháp:** mã có được phân tích theo quy tắc ngôn ngữ/cấu trúc hay không?
2. **Cảnh báo công cụ:** công cụ phát hiện một mẫu hoặc tình huống đáng chú ý theo bộ quy tắc của nó hay không?
3. **Kết luận về yêu cầu/nhu cầu:** bằng chứng có cho thấy sản phẩm thực hiện đúng điều người dùng và nghiệp vụ cần trong phạm vi đã xác định hay không?

Mã có thể đúng cú pháp nhưng sai logic. Một cảnh báo có thể là lỗi thật, cảnh báo sai hoặc rủi ro cần đánh giá thêm. Không có cảnh báo cũng không chứng minh yêu cầu đã được đáp ứng. Ngược lại, một cảnh báo chưa được phân loại không tự động có nghĩa sản phẩm thất bại.

Bài học này giúp người kiểm thử, developer và người đánh giá chất lượng đọc kết quả công cụ một cách chính xác, chuyển phát hiện thành hành động phù hợp và đưa ra kết luận dựa trên căn cứ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt kiểm tra cú pháp, biên dịch/kiểm tra kiểu, lint, static analysis và kiểm thử động.
- Giải thích cảnh báo công cụ là một finding cần triage, không tự động là defect đã xác nhận.
- Phân loại true positive, false positive, accepted risk, duplicate và finding cần điều tra.
- Phân biệt mức nghiêm trọng của vấn đề với độ tin cậy của phát hiện và mức ưu tiên xử lý.
- Nối test basis, acceptance criteria, test oracle, finding và kết quả kiểm thử thành chuỗi bằng chứng.
- Tránh suy luận quá mức từ kết quả “không có lỗi cú pháp”, “không có cảnh báo” hoặc “tất cả test hiện có đều pass”.
- Viết kết luận verification/validation có phạm vi, điều kiện và giới hạn rõ ràng.

## 2. Ba câu hỏi khác nhau

| Kết quả cần biết | Câu hỏi chính | Bằng chứng thường gặp | Điều chưa thể kết luận |
|---|---|---|---|
| Cú pháp hợp lệ | Mã/tài liệu có tuân theo cấu trúc mà parser/compiler chấp nhận? | Parse, compile, syntax check. | Logic có đúng nghiệp vụ không? |
| Cảnh báo công cụ | Công cụ có nhận diện mẫu code hoặc rủi ro theo rule đã bật? | Lint, static analyzer, scanner, compiler warning. | Finding chắc chắn là defect hay đã gây failure không? |
| Đáp ứng yêu cầu | Hành vi thực tế có đáp ứng tiêu chí và nhu cầu trong điều kiện đã thử? | Review yêu cầu, test case, kết quả động, đối soát, UAT và quan sát. | Mọi tình huống ngoài phạm vi có chắc chắn đúng không? |

Ba loại kết quả có thể cùng xuất hiện trong một pipeline nhưng không thay thế nhau.

Ví dụ, kiểm tra cú pháp có thể pass trong khi logic giữ ghế sai. Static analyzer có thể cảnh báo nhánh điều kiện đáng ngờ; developer điều tra và phát hiện lỗi thật. Sau khi sửa, unit/integration test xác nhận quy tắc không giữ trùng. Cuối cùng, thử nghiệm với người dùng xác nhận họ hiểu trạng thái đang giữ chỗ khác với đã mua vé.

## 3. Kiểm tra cú pháp: mã có được phân tích hợp lệ không?

**Kiểm tra cú pháp (syntax checking)** xác minh cấu trúc của mã có tuân theo ngữ pháp của ngôn ngữ hoặc định dạng hay không. Parser thường phát hiện dấu ngoặc thiếu, dấu phân cách sai, từ khóa đặt không đúng vị trí hoặc cấu trúc không hợp lệ.

Ví dụ Python có lỗi cú pháp:

~~~python
if seat_status = "AVAILABLE":
    allow_hold()
~~~

Trong biểu thức điều kiện, phép gán đơn không hợp lệ theo cú pháp Python. Parser sẽ báo lỗi trước khi chương trình chạy.

Sửa thành:

~~~python
if seat_status == "AVAILABLE":
    allow_hold()
~~~

Mã giờ có cú pháp hợp lệ. Tuy nhiên, điều đó **không chứng minh** logic đã đáp ứng đầy đủ quy tắc nghiệp vụ. Chương trình vẫn có thể bỏ sót trạng thái HELD, EXPIRED, SOLD, quyền của người dùng hoặc điều kiện đồng thời.

### 3.1. Kiểm tra cú pháp có thể áp dụng cho nhiều loại hiện vật

- Mã nguồn: parser hoặc compiler phân tích cấu trúc.
- Tệp cấu hình: kiểm tra JSON, YAML, XML hoặc định dạng tương ứng có hợp lệ.
- API schema: kiểm tra tài liệu theo cú pháp schema.
- Query: kiểm tra cấu trúc câu lệnh theo dialect được hỗ trợ.
- Tài liệu đặc tả: kiểm tra cấu trúc hoặc định dạng, nếu có công cụ phù hợp.

Một tệp cấu hình YAML hợp lệ về cú pháp vẫn có thể chứa sai tên khóa, sai giá trị môi trường hoặc cấu hình không phù hợp yêu cầu. Parser chỉ trả lời câu hỏi cấu trúc.

### 3.2. Parse, compile và type check không hoàn toàn giống nhau

| Hoạt động | Mục đích | Ví dụ phát hiện |
|---|---|---|
| Parse/syntax check | Kiểm tra cấu trúc theo ngữ pháp. | Thiếu dấu ngoặc, câu lệnh sai cấu trúc. |
| Compile/build | Chuyển mã hoặc tạo artifact theo toolchain. | Symbol không tồn tại, dependency không resolve, lỗi build. |
| Type checking | Kiểm tra tính tương thích kiểu theo hệ thống kiểu. | Truyền chuỗi vào hàm yêu cầu số. |
| Lint | Kiểm tra quy tắc phong cách và một số mẫu đáng ngờ. | Biến không dùng, quy tắc đặt tên, nhánh code có thể không cần thiết. |
| Static analysis | Phân tích cấu trúc/dòng dữ liệu để tìm lỗi hoặc rủi ro tiềm ẩn mà không chạy chương trình theo test case thông thường. | Null dereference tiềm năng, resource leak, đường đi dữ liệu nguy hiểm. |

Một số compiler tích hợp type checking và warning; một số linter có khả năng phân tích sâu. Ranh giới phụ thuộc công cụ và cấu hình. Khi báo cáo, hãy ghi **tên bước thực tế đã chạy** thay vì gọi chung mọi kết quả là “syntax pass”.

## 4. Mã hợp lệ cú pháp vẫn có thể sai nghiệp vụ

Xét đoạn mã:

~~~python
def can_hold(seat_status):
    if seat_status == "AVAILABLE" or seat_status != "SOLD":
        return True
    return False
~~~

Đoạn mã hợp lệ cú pháp. Nhưng điều kiện logic có vấn đề: với trạng thái HELD hoặc EXPIRED, biểu thức vẫn có thể trả về True. Quy tắc đúng trong ví dụ đơn giản có thể chỉ cho phép AVAILABLE; trong hệ thống thật còn phải xét thời điểm hết hạn, quyền và tính đồng thời.

Bản sửa sơ bộ:

~~~python
def can_hold(seat_status):
    return seat_status == "AVAILABLE"
~~~

Bản sửa này làm rõ hơn quy tắc trạng thái đơn giản, nhưng vẫn chưa xử lý:
- Hai request đồng thời cùng đọc AVAILABLE.
- Ghế đã hết hạn nhưng job chưa cập nhật trạng thái.
- Người dùng không có quyền giữ ghế.
- Transaction thất bại sau khi trạng thái được kiểm tra.
- Retry tạo hai lượt giữ.

Đây là ví dụ quan trọng: **syntax pass là điều kiện nền, không phải bằng chứng đủ về tính đúng đắn.** Cần test ở ranh giới phù hợp, review quy tắc nghiệp vụ và kiểm tra invariant dữ liệu.

## 5. Cảnh báo công cụ là finding cần triage

Một **finding** là kết quả công cụ hoặc hoạt động review cho biết có một mẫu, điều kiện hoặc rủi ro đáng xem xét. Tùy công cụ, finding có thể gọi là warning, diagnostic, issue, alert hoặc violation.

Finding không tự động là defect đã xác nhận. Cần xác định:
- Nó có áp dụng đúng vào mã/phiên bản đang đánh giá không?
- Quy tắc có được cấu hình đúng và phù hợp dự án không?
- Có thể tái hiện hoặc chứng minh đường đi gây vấn đề không?
- Hậu quả nếu đúng là gì?
- Có kiểm soát khác làm giảm rủi ro không?
- Cần sửa, bổ sung test, ghi nhận ngoại lệ hay điều tra thêm?

### 5.1. Các khả năng khi phân loại finding

| Phân loại | Ý nghĩa | Hành động |
|---|---|---|
| **True positive** | Finding phản ánh vấn đề/rủi ro thực tế trong phạm vi. | Ghi defect hoặc action item, đánh giá mức độ và sửa/xử lý. |
| **False positive** | Finding không áp dụng trong ngữ cảnh thực tế hoặc công cụ suy luận sai. | Ghi căn cứ, điều chỉnh rule/scope hoặc suppress có lý do theo quy trình. |
| **Accepted risk** | Rủi ro có thật nhưng người có thẩm quyền quyết định chấp nhận trong điều kiện xác định. | Ghi người chấp nhận, lý do, phạm vi, biện pháp giảm thiểu và ngày xem lại. |
| **Duplicate** | Finding trùng với vấn đề đã có record khác. | Liên kết record gốc, tránh đếm trùng. |
| **Needs investigation** | Chưa đủ thông tin để xác định đúng/sai hoặc tác động. | Thu thập log, kiểm tra luồng dữ liệu, chạy test hoặc hỏi owner. |
| **Out of scope** | Finding thuộc phần không nằm trong phạm vi đánh giá hiện tại. | Ghi rõ ranh giới và nơi cần chuyển tiếp; không giả vờ rằng rủi ro không tồn tại. |

Một finding có thể chuyển phân loại khi có thêm bằng chứng. Ví dụ ban đầu là Needs investigation; sau khi kiểm tra luồng dữ liệu có thể trở thành True positive hoặc False positive.

### 5.2. Ví dụ cảnh báo null có thể đúng hoặc sai

Static analyzer cảnh báo một biến có khả năng null trước khi gọi phương thức.

Có thể là **true positive** nếu API bên ngoài thực sự trả null và code không kiểm tra; runtime có thể gặp exception.

Có thể là **false positive** nếu trước điểm gọi, một invariant được đảm bảo bởi validation mà công cụ không suy luận được. Tuy nhiên, cần có bằng chứng đáng tin: contract, type refinement, kiểm tra trước đó hoặc test phù hợp. Không nên bác cảnh báo chỉ vì “test hiện tại chưa gặp”.

Cách xử lý tốt là ghi:
- Dòng/đường đi liên quan.
- Điều kiện đầu vào để giá trị null xuất hiện.
- Cơ chế kiểm soát hiện có.
- Bằng chứng review/test.
- Lý do kết luận và người duyệt ngoại lệ nếu có.

## 6. Severity, confidence và priority là ba chiều khác nhau

Không nên dùng một nhãn “High” cho mọi khía cạnh.

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Severity — mức độ nghiêm trọng** | Nếu vấn đề xảy ra, hậu quả nặng đến đâu? | Có thể bán trùng ghế hoặc thu tiền hai lần. |
| **Confidence — độ tin cậy của finding** | Bằng chứng cho thấy finding đúng mạnh đến mức nào? | Công cụ chỉ phát hiện mẫu nghi ngờ hay đã chứng minh đường đi có thể xảy ra? |
| **Priority — mức ưu tiên xử lý** | Cần giải quyết sớm đến mức nào trong bối cảnh hiện tại? | Lỗi có thể ảnh hưởng release ngày mai nên cần xử lý ngay. |

Ví dụ:
- Một finding bảo mật có severity cao nhưng confidence thấp có thể cần điều tra khẩn cấp.
- Một warning về định dạng có confidence cao nhưng severity thấp có thể đưa vào backlog.
- Một finding mức trung bình trong module ít sử dụng có thể có priority thấp hơn lỗi ít nghiêm trọng hơn nhưng ảnh hưởng toàn bộ người dùng.

Đừng để số lượng warning quyết định chất lượng. Một nghìn warning kiểu stylistic không tương đương một lỗi có khả năng gây mất dữ liệu; đồng thời không nên bỏ qua xu hướng warning mới tăng ở một module quan trọng.

## 7. Static testing và dynamic testing bổ sung nhau

**Static testing** đánh giá hiện vật mà không cần thực thi phần mềm theo test case động. Hoạt động gồm review, walkthrough, static analysis, lint, kiểm tra kiểu và phân tích tài liệu.

**Dynamic testing** thực thi phần mềm với dữ liệu/điều kiện cụ thể rồi quan sát kết quả. Hoạt động gồm unit, integration, system, acceptance, performance và security test có thực thi.

| Đặc điểm | Static testing | Dynamic testing |
|---|---|---|
| Có thực thi chương trình theo test case? | Không. | Có. |
| Thời điểm có thể bắt đầu | Từ yêu cầu, thiết kế, mã và cấu hình. | Khi có hiện vật thực thi được hoặc môi trường phù hợp. |
| Tìm được vấn đề gì? | Mơ hồ, mâu thuẫn, quy tắc code, đường đi dữ liệu đáng ngờ, cấu trúc sai. | Failure trong điều kiện chạy, sai trạng thái, hiệu năng, tích hợp và trải nghiệm. |
| Bằng chứng | Review comment, rule ID, vị trí, phân tích đường đi. | Input, expected/actual, log, trace, trạng thái và môi trường. |
| Giới hạn | Có thể không biết đầy đủ hành vi thực tế và điều kiện runtime. | Chỉ kiểm tra các điều kiện đã thực thi; không bao phủ mọi khả năng. |

Không nên kết luận static testing chỉ là chạy linter. Review yêu cầu và thiết kế là hoạt động tĩnh có giá trị lớn. Tương tự, dynamic testing không chỉ là chạy UI test; unit test và API test cũng là kiểm thử động.

### 7.1. Ví dụ kết hợp

Với yêu cầu “khách không thể giữ ghế đã được khách khác giữ”:

- **Static review yêu cầu:** làm rõ “đang giữ” có hết hạn theo server không, xử lý đồng thời thế nào.
- **Static review thiết kế:** xem xét transaction, ràng buộc duy nhất và xử lý retry.
- **Static analysis:** tìm nhánh điều kiện hoặc xử lý exception đáng ngờ.
- **Unit test:** kiểm tra quy tắc trạng thái.
- **Integration test:** gửi hai request đồng thời tới dịch vụ và đối chiếu database.
- **System test:** kiểm tra hành trình của hai khách trên hệ thống tích hợp.
- **Validation:** quan sát người dùng hiểu trạng thái giữ chỗ và biết bước thanh toán tiếp theo.

Mỗi hoạt động cung cấp một loại bằng chứng. Kết hợp chúng giúp giảm khoảng trống mà không khẳng định đã thử mọi trường hợp.

## 8. Cảnh báo công cụ không phải kết luận về yêu cầu

Giả sử công cụ báo:
- Biến trạng thái được khởi tạo nhưng chưa sử dụng.
- Nhánh điều kiện có thể luôn đúng.
- Hàm không kiểm tra giá trị đầu vào.
- Một dependency có phiên bản được đánh dấu có rủi ro.
- Một endpoint có thể không kiểm tra quyền.

Các finding này có thể gợi ý vấn đề, nhưng để kết luận yêu cầu có được đáp ứng không, phải nối với test basis.

Ví dụ:

**Requirement REQ-HOLD-02:** Ghế đang được giữ hợp lệ không được cấp cho khách khác.

**Finding:** Static analyzer phát hiện biểu thức điều kiện có thể cho phép trạng thái HELD đi qua.

**Điều tra:** Review logic và state model xác nhận nhánh đó thực sự cho phép giữ ghế lần hai.

**Test case:** Tạo lượt giữ cho khách H1, sau đó gửi yêu cầu từ H2 khi lượt giữ chưa hết hạn.

**Expected result:** H2 không nhận lượt giữ thành công; lượt giữ H1 vẫn còn hiệu lực; dữ liệu cuối không có hai lượt giữ hợp lệ.

**Actual result:** Nếu H2 được xác nhận và có hai lượt giữ, test fail.

**Kết luận:** Có defect vi phạm REQ-HOLD-02 trong build/môi trường đã thử. Cần sửa, retest và regression.

Cảnh báo đã giúp tìm vùng nghi ngờ, nhưng kết luận dựa trên yêu cầu, phân tích và bằng chứng kiểm thử.

## 9. Không có cảnh báo không có nghĩa không có lỗi

Một công cụ chỉ tìm được vấn đề thuộc phạm vi rule, phiên bản, cấu hình và khả năng phân tích của nó.

Các lý do không có finding dù vẫn có defect:
- Rule liên quan chưa bật.
- Ngôn ngữ/framework hoặc pattern chưa được công cụ hỗ trợ.
- Đường đi dữ liệu qua dependency không được phân tích đầy đủ.
- Lỗi phụ thuộc thời gian, concurrency hoặc môi trường runtime.
- Yêu cầu nghiệp vụ không được mã hóa thành rule.
- Test basis thiếu hoặc sai.
- Tool có false negative.

Tương tự, test suite pass chỉ chứng minh actual đáp ứng expected cho các test và điều kiện đã chạy. Nếu không có test callback lặp, không thể dùng kết quả pass của happy path để kết luận retry an toàn.

### 9.1. Cách diễn đạt đúng

| Không nên nói | Nên nói |
|---|---|
| “Không có warning nên code không có lỗi.” | “Công cụ không báo finding trong phạm vi rule và cấu hình đã chạy; các giới hạn phân tích vẫn còn.” |
| “Syntax pass nghĩa là tính năng đúng.” | “Mã hợp lệ cú pháp; logic và hành vi nghiệp vụ cần được kiểm tra bằng review/test phù hợp.” |
| “Tất cả test pass nên yêu cầu đã hoàn toàn đáp ứng.” | “Các test trong phạm vi đã chạy đạt expected; cần nêu coverage, môi trường và kịch bản chưa kiểm tra.” |
| “Warning High nghĩa là release phải dừng.” | “Finding có nhãn High cần triage theo severity, confidence, tác động, phạm vi và chính sách release.” |
| “Đã suppress warning nên không còn vấn đề.” | “Finding được suppress theo lý do và người duyệt; rủi ro liên quan cần được ghi nhận và xem lại.” |

## 10. Chuỗi bằng chứng từ yêu cầu đến kết luận

Để đưa ra kết luận đáng tin, nhóm cần truy vết được:

1. **Nhu cầu/requirement:** điều người dùng hoặc nghiệp vụ cần.
2. **Acceptance criteria:** điều kiện quan sát được để chấp nhận.
3. **Test basis:** tài liệu, hợp đồng, quy tắc và mô hình làm căn cứ.
4. **Static findings:** các cảnh báo, review comment hoặc kết quả phân tích.
5. **Triage:** phân loại finding và lý do.
6. **Test design:** test condition, dữ liệu, môi trường, oracle và expected result.
7. **Execution:** actual, trạng thái, log và trace.
8. **Evaluation:** kết luận có phạm vi, giới hạn và rủi ro tồn dư.

~~~mermaid
flowchart TD
    A["Nhu cầu / requirement"] --> B["Acceptance criteria và test basis"]
    B --> C["Review / syntax / lint / static analysis"]
    C --> D["Triage finding: true, false, investigate, risk"]
    D --> E["Thiết kế test: condition, data, oracle"]
    E --> F["Dynamic test và thu thập actual"]
    F --> G["Đối chiếu expected / actual"]
    G --> H["Kết luận theo phạm vi và rủi ro"]
    D --> I["Sửa / ghi nhận ngoại lệ / điều tra"]
    I --> C
    H --> J["Quyết định tiếp theo"]
~~~

Một finding không cần luôn dẫn đến test mới; một số vấn đề được xác minh bằng review hoặc phân tích. Nhưng nếu yêu cầu liên quan hành vi runtime, cần có bằng chứng động phù hợp để tránh kết luận chỉ từ mã.

## 11. Ví dụ thực tế: đọc cảnh báo và xác định mức đáp ứng yêu cầu

### 11.1. Bối cảnh

Một ứng dụng đặt vé có acceptance criteria:

- AC-01: Chỉ ghế AVAILABLE mới có thể bắt đầu lượt giữ.
- AC-02: Một ghế không có hai lượt giữ còn hiệu lực đồng thời.
- AC-03: Lượt giữ hết hạn theo thời gian server.
- AC-04: Người dùng nhìn thấy rõ trạng thái giữ chỗ và thời hạn.

Pipeline trên build thử có kết quả:

| Kiểm tra | Kết quả | Ý nghĩa ban đầu |
|---|---|---|
| Syntax/compile | Pass | Mã parse/build được trong toolchain hiện tại. |
| Lint | 2 warning | Có hai mẫu code cần xem xét theo rule. |
| Static analysis | 1 warning về nhánh điều kiện | Có đường logic đáng kiểm tra. |
| Unit test | 24/24 pass | Các test unit hiện có đạt expected. |
| Integration test đồng thời | 1 fail | Quan sát được hai request cùng được xác nhận. |
| UI usability check | 2 người thử nhầm trạng thái | Có tín hiệu validation cần điều tra thêm. |

### 11.2. Triage từng finding

| Finding | Điều tra | Phân loại/kết luận tạm thời |
|---|---|---|
| Biến chưa dùng | Kiểm tra có phải code bỏ sót hay biến còn sót sau refactor. | Có thể là code smell/cleanup; không tự động là failure nghiệp vụ. |
| Nhánh điều kiện đáng ngờ | So với state model và test case trạng thái HELD. | Nếu cho phép giữ lần hai thì true positive, tạo defect. |
| Null có thể xảy ra | Kiểm tra contract và đường dữ liệu đầu vào. | Needs investigation cho đến khi có căn cứ. |
| Integration test concurrency fail | Đối chiếu request ID, trạng thái cuối và oracle AC-02. | Failure xác nhận trong điều kiện đã thử. |
| Người dùng nhầm trạng thái | Quan sát nhiệm vụ, cách hiểu và nội dung UI. | Validation finding; có thể cần cập nhật acceptance criteria. |

### 11.3. Kết luận phù hợp

Không thể kết luận AC-01 đến AC-04 đều đạt chỉ vì syntax, lint hoặc unit test pass.

- AC-01 cần test trạng thái đầu vào và nhánh điều kiện.
- AC-02 chưa đạt trong integration test concurrency.
- AC-03 cần test mốc thời gian và hành vi server, không chỉ đồng hồ UI.
- AC-04 có tín hiệu validation cho thấy nội dung chưa đủ rõ; cần xem lại thiết kế và thử nghiệm lại.

Kết luận phải nêu build, môi trường, dữ liệu, test ID và giới hạn. Sau khi sửa AC-02, nhóm chạy confirmation test cho failure và regression cho luồng giữ ghế hợp lệ; sau khi đổi nội dung UI, nhóm kiểm tra lại cả UI assertion và validation với người dùng.

## 12. Đọc kết quả công cụ theo cấu hình và phạm vi

Một báo cáo static analysis chỉ có ý nghĩa khi biết:
- Tool và phiên bản.
- Rule set/profile được sử dụng.
- Thư mục, module và file nằm trong scope.
- File bị loại trừ và lý do.
- Dependency hoặc generated code có được phân tích không.
- Ngưỡng severity nào được cấu hình để fail pipeline.
- Finding mới hay tồn tại từ baseline cũ.
- Suppression/waiver có người duyệt và thời hạn không.

Nếu pipeline chỉ quét một thư mục, câu “không có finding” chỉ áp dụng cho thư mục đó. Nếu rule bảo mật chưa bật, không thể nói đã hoàn tất security static analysis.

### 12.1. Baseline và finding mới

Một số dự án có nhiều finding lịch sử. Có thể đặt baseline để phân biệt:
- Finding đã tồn tại trước thay đổi.
- Finding mới do commit hiện tại.
- Finding được đóng sau sửa.
- Finding bị mở lại.
- Finding được suppress/accepted risk.

Cách này giúp tránh làm tắc pipeline vì toàn bộ lịch sử, nhưng không nên biến baseline thành nơi cất giữ vấn đề vô thời hạn. Cần owner, kế hoạch giảm nợ và thời điểm xem lại.

### 12.2. Suppression có trách nhiệm

Khi suppress một warning:
1. Nêu finding ID/rule và vị trí.
2. Ghi lý do tại sao không áp dụng hoặc rủi ro được chấp nhận.
3. Đính kèm bằng chứng, nếu có.
4. Chỉ định người duyệt/owner.
5. Đặt thời hạn hoặc điều kiện xem lại.
6. Xem lại khi code, dependency hoặc requirement thay đổi.

Không nên suppress hàng loạt để làm pipeline xanh. Suppression thiếu căn cứ làm mất tín hiệu và có thể che giấu defect thật.

## 13. Thiết kế test case để kiểm chứng yêu cầu, không chỉ kiểm tra cảnh báo

Khi finding liên quan yêu cầu, cần thiết kế test độc lập từ test basis. Không nên chỉ viết test để làm cho tool hết warning.

Ví dụ AC-02: một ghế không có hai lượt giữ còn hiệu lực.

| Test ID | Điều kiện/dữ liệu | Expected result |
|---|---|---|
| TC-01 | Ghế AVAILABLE; H1 giữ ghế. | Một hold hợp lệ cho H1. |
| TC-02 | Ghế HELD chưa hết hạn; H2 yêu cầu giữ. | H2 bị từ chối; hold H1 vẫn còn hiệu lực. |
| TC-03 | Hai request đến đồng thời khi ghế AVAILABLE. | Tối đa một request thành công; dữ liệu cuối không có hai hold còn hiệu lực. |
| TC-04 | Hold H1 hết hạn; H2 yêu cầu giữ. | Hành vi tuân theo quy tắc hết hạn; không tái sử dụng hold ID sai. |
| TC-05 | H1 gửi lại cùng request sau timeout. | Không tạo hold trùng; kết quả tuân thủ idempotency contract. |

Expected result nên kiểm tra cả response lẫn trạng thái dữ liệu cuối khi rủi ro yêu cầu. Một HTTP 409 hoặc 200 riêng lẻ không đủ nếu database vẫn ghi sai.

### 13.1. Chọn test theo rủi ro

Ưu tiên test có thể phát hiện:
- Mất tính duy nhất hoặc nhất quán dữ liệu.
- Thu tiền hoặc phát hành vé trùng.
- Truy cập trái phép.
- Xử lý sai thời hạn.
- Mất event hoặc trạng thái khi timeout.
- Hiểu nhầm trạng thái gây hành vi không an toàn.

Test về style hoặc định dạng có thể được tự động hóa để giữ chất lượng code, nhưng không nên đánh đồng với bằng chứng về yêu cầu nghiệp vụ.

## 14. Chọn công cụ và phương pháp phù hợp

| Phương pháp/công cụ | Phù hợp để phát hiện | Không nên dùng làm bằng chứng duy nhất cho |
|---|---|---|
| Parser/syntax checker | Cấu trúc cú pháp không hợp lệ. | Logic và yêu cầu nghiệp vụ. |
| Compiler/type checker | Lỗi build, symbol, kiểu dữ liệu theo hệ thống kiểu. | Hành vi runtime mọi tình huống. |
| Linter | Quy ước, code smell và mẫu đáng ngờ theo rule. | Defect đã gây failure. |
| Static analyzer | Đường dữ liệu/rủi ro tiềm ẩn theo mô hình phân tích. | Tính đúng đắn toàn hệ thống. |
| Dependency/security scanner | Phiên bản dependency, lỗ hổng hoặc cấu hình theo dữ liệu/rule công cụ. | Mức phơi nhiễm thực tế nếu chưa đánh giá cách sử dụng. |
| Unit/integration/system test | Failure động trong các điều kiện đã chạy. | Tất cả điều kiện ngoài phạm vi. |
| Review/workshop | Mơ hồ, mâu thuẫn, thiếu sót trong yêu cầu/thiết kế/mã. | Mọi hành vi runtime. |
| UAT/usability testing | Mức phù hợp với mục tiêu, quy trình và người dùng đại diện. | Tính an toàn kỹ thuật toàn diện. |

Chọn công cụ dựa trên ngôn ngữ, framework, kiến trúc, rủi ro và khả năng duy trì rule. Cấu hình công cụ cũng cần được review và quản lý phiên bản.

## 15. Báo cáo kết quả mà không suy diễn quá mức

Một kết luận tốt phân biệt:
- **Đã kiểm tra gì:** tool, rule, test case, phiên bản.
- **Kết quả quan sát:** pass/fail/warning/finding.
- **Finding được phân loại ra sao:** true/false/accepted/needs investigation.
- **Yêu cầu nào có bằng chứng:** ID và phạm vi.
- **Điều kiện nào đã dùng:** build, môi trường, dữ liệu, dependency.
- **Giới hạn nào còn lại:** file ngoài scope, rule chưa bật, test blocked, môi trường khác production.
- **Hành động tiếp theo:** sửa, test bổ sung, review, chấp nhận rủi ro hoặc điều tra.

### 15.1. Mẫu báo cáo ngắn

~~~text
STATIC AND DYNAMIC TEST SUMMARY

BUILD / SCOPE:
- Build/commit: [...]
- Module/file/service: [...]
- Tool + version + profile/rules: [...]

SYNTAX / BUILD:
- Parse/compile: Pass / Fail
- Phạm vi và giới hạn: [...]

TOOL FINDINGS:
- Tổng finding mới: [...]
- True positive: [...]
- False positive: [...]
- Needs investigation: [...]
- Accepted risk/suppression: [...]
- Owner và thời hạn: [...]

DYNAMIC TEST:
- Test case: pass [...] / fail [...] / blocked [...] / not run [...]
- Test basis / acceptance criteria: [...]
- Defect liên quan: [...]

REQUIREMENT CONCLUSION:
- Yêu cầu có bằng chứng đạt: [...]
- Yêu cầu chưa đạt/chưa đủ bằng chứng: [...]
- Môi trường và dữ liệu đã dùng: [...]
- Rủi ro tồn dư/ngoài phạm vi: [...]

NEXT ACTION / DECISION:
- Sửa hoặc điều tra: [...]
- Retest/regression: [...]
- Người quyết định và thời điểm xem lại: [...]
~~~

Mẫu này cần được điều chỉnh theo quy trình nhóm. Không ghi “0 lỗi” nếu ý nghĩa thực tế chỉ là “0 finding từ một bộ rule cụ thể”.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Coi syntax pass là code đúng. | Bỏ sót lỗi logic và nghiệp vụ. | Review và test theo requirement/oracle. |
| Coi mọi warning là defect. | Tạo nhiều ticket nhiễu, mất ưu tiên. | Triage theo tính đúng, severity, confidence và tác động. |
| Coi mọi warning là false positive. | Bỏ qua rủi ro thật. | Yêu cầu bằng chứng khi bác finding. |
| Coi không có warning là không có lỗi. | Bỏ sót rule chưa bật, false negative và yêu cầu chưa mã hóa. | Nêu phạm vi công cụ và kết hợp phương pháp khác. |
| Chỉ sửa để pipeline xanh. | Có thể che finding hoặc thay rule không có căn cứ. | Giữ lịch sử, lý do suppression và người duyệt. |
| Dùng số warning làm chỉ số chất lượng duy nhất. | Không phân biệt loại và mức tác động. | Theo dõi finding mới, true positive, tuổi lỗi và risk coverage. |
| Chỉ kiểm tra output UI. | Bỏ sót trạng thái lưu và side effect. | Đối chiếu API, dữ liệu và tác động theo rủi ro. |
| Dùng test pass để kết luận mọi nhu cầu đạt. | Suy rộng ngoài test condition. | Gắn kết luận với requirement, test coverage và giới hạn. |
| Không lưu phiên bản tool/rule. | Không tái lập được kết quả. | Ghi tool version, profile, scope và cấu hình. |

## 17. Bài tập thực hành

### Tình huống

Một nhóm xây dựng chức năng áp dụng mã giảm giá. Pipeline báo:

- Syntax/compile: pass.
- Linter: warning về biến được khai báo nhưng chưa dùng.
- Static analyzer: cảnh báo giá trị discount có thể âm.
- Unit test: 18/18 pass.
- API integration test: chưa chạy vì môi trường payment sandbox không sẵn sàng.

Acceptance criteria đã được duyệt:
- AC-01: Mã giảm giá hợp lệ được áp dụng theo tỷ lệ đã cấu hình.
- AC-02: Mã không hợp lệ hoặc hết hạn bị từ chối.
- AC-03: Tổng tiền gửi sang payment bằng tổng tiền đã xác nhận trên đơn.

**Yêu cầu:**

1. Nêu điều gì có thể kết luận từ syntax/compile pass.
2. Phân loại hoặc xác định bước tiếp theo cho hai warning.
3. Giải thích vì sao 18/18 unit test pass chưa đủ chứng minh AC-01 đến AC-03.
4. Đề xuất test case và expected result cho discount âm và mã hết hạn.
5. Viết kết luận ngắn, nêu rõ điều đã biết và điều chưa có bằng chứng.

### Gợi ý lời giải

- Syntax/compile pass cho biết mã parse/build được trong toolchain và cấu hình đã chạy; không chứng minh công thức giảm giá đúng.
- Warning biến chưa dùng cần review để xác định code thừa hay thiếu xử lý. Warning discount âm cần điều tra test basis, luồng dữ liệu và validation đầu vào; có thể là true positive nếu giá trị âm thực sự lọt vào phép tính.
- Unit test chỉ cung cấp bằng chứng cho các trường hợp và oracle đã viết. AC-03 cần đối chiếu amount qua API/service với đơn và payment; integration test đang blocked nên chưa có bằng chứng.
- Test discount âm: truyền giá trị âm theo API/hàm được hỗ trợ; expected là từ chối theo hợp đồng, không thay đổi tổng tiền và không gửi payment request. Test mã hết hạn: dùng thời gian server sau expiry; expected là mã bị từ chối và tổng tiền giữ nguyên.
- Kết luận: “Mã nguồn đã parse/compile và 18 unit test hiện có đạt. Hai finding cần triage; API integration chưa chạy do sandbox, vì vậy chưa có đủ bằng chứng cho việc amount được truyền sang payment khớp đơn. Cần xử lý finding, khôi phục môi trường và chạy test tích hợp trước khi kết luận AC-03.”

## 18. Checklist trước khi đưa ra kết luận

### Kết quả cú pháp và build

- [ ] Đã ghi parser/compiler, phiên bản và phạm vi?
- [ ] Đã phân biệt syntax, compile và type-check?
- [ ] Có nêu rõ các module/file không được kiểm tra?

### Cảnh báo công cụ

- [ ] Finding có ID, rule, vị trí và tool version?
- [ ] Đã triage true positive, false positive, duplicate, accepted risk hoặc needs investigation?
- [ ] Severity, confidence và priority được phân biệt?
- [ ] Suppression có lý do, owner, người duyệt và điều kiện xem lại?

### Kết luận về yêu cầu

- [ ] Requirement/acceptance criteria và test basis có rõ?
- [ ] Expected result có oracle cụ thể?
- [ ] Có bằng chứng động/review phù hợp với loại yêu cầu?
- [ ] Pass/fail/blocked/not run được phân biệt?
- [ ] Kết luận gắn với build, môi trường, dữ liệu và phạm vi?
- [ ] Rủi ro tồn dư và việc chưa kiểm chứng được nêu rõ?

## 19. Ghi nhớ

**Kiểm tra cú pháp** trả lời mã có hợp lệ về cấu trúc hay không. **Cảnh báo công cụ** là finding theo rule và khả năng phân tích, cần được triage bằng ngữ cảnh và bằng chứng. **Kết luận về yêu cầu/nhu cầu** phải dựa trên test basis, acceptance criteria, oracle, kết quả thực tế và giới hạn của phạm vi đã kiểm tra.

Mã có thể đúng cú pháp nhưng sai logic; warning có thể đúng hoặc sai; không có warning không chứng minh không có defect; test pass không chứng minh mọi nhu cầu đã được đáp ứng. Hãy giữ rõ chuỗi **yêu cầu → tiêu chí → finding/test → bằng chứng → kết luận**, và chỉ kết luận trong phạm vi bằng chứng hỗ trợ.
