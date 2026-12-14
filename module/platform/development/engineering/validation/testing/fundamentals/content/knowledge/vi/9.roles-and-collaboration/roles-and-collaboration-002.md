# Chất lượng là trách nhiệm chung của đội phát triển

## 1. Vì sao chất lượng không thể giao riêng cho QA?

Một đội phát triển ứng dụng đặt hàng có Product Owner (PO), lập trình viên, tester/QA, designer và nhóm vận hành. Trong sprint, lập trình viên hoàn thành tính năng, QA nhận bản build để kiểm thử, phát hiện lỗi tính tiền và báo lại. Lập trình viên sửa, QA chạy lại test rồi đánh dấu đạt. Tuy nhiên, sau phát hành, khách vẫn bị tính sai trong một trường hợp mà yêu cầu ban đầu chưa mô tả rõ. PO hiểu chính sách theo một cách, đội kỹ thuật hiểu theo cách khác, còn QA đã viết test dựa trên giả định của mình.

Nếu coi chất lượng là nhiệm vụ của riêng QA, những vấn đề ở yêu cầu, thiết kế, kiến trúc, dữ liệu, vận hành và trải nghiệm người dùng rất dễ lọt qua các khoảng bàn giao. QA có thể phát hiện sai lệch, nhưng không thể một mình quyết định chính sách nghiệp vụ, thiết kế hệ thống, sửa mọi defect, kiểm soát môi trường sản xuất và xác nhận giá trị cho người dùng.

**Chất lượng là kết quả của cách cả đội hiểu, xây dựng, kiểm tra, vận hành và cải tiến sản phẩm.** Mỗi vai trò đóng góp bằng chuyên môn khác nhau. Trách nhiệm chung không có nghĩa trách nhiệm mơ hồ: cần xác định ai sở hữu quyết định, ai thực hiện, ai cung cấp bằng chứng và ai cần được tham vấn.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử phần mềm từ error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá coverage theo rủi ro. Bài học thuộc chương **Vai trò và phối hợp**, tập trung vào việc tổ chức trách nhiệm chất lượng xuyên suốt vòng đời phát triển.

Sau bài học, bạn có thể:

- Giải thích vì sao chất lượng là trách nhiệm của toàn đội và QA không thể là “người chịu trách nhiệm duy nhất”.
- Phân biệt trách nhiệm chung với trách nhiệm ra quyết định và trách nhiệm thực thi cụ thể.
- Mô tả đóng góp của PO/nghiệp vụ, designer, developer, QA/tester, kiến trúc sư, vận hành, bảo mật và người dùng.
- Tổ chức phối hợp từ khám phá yêu cầu, thiết kế, phát triển, kiểm thử, phát hành đến vận hành.
- Sử dụng các hoạt động như refinement, review, pairing, Three Amigos, test strategy, Definition of Done và retrospective để giảm lỗi do hiểu sai hoặc bàn giao thiếu.
- Xây dựng ma trận trách nhiệm và cách trao đổi khi có defect, rủi ro hoặc bất đồng về chất lượng.
- Tạo môi trường học hỏi từ lỗi, tập trung vào hệ thống và bằng chứng thay vì đổ lỗi cá nhân.

## 2. Chất lượng sản phẩm là gì?

**Chất lượng phần mềm** là mức độ sản phẩm đáp ứng các nhu cầu và yêu cầu đã xác định, đồng thời phù hợp với mục đích sử dụng và bối cảnh vận hành. Chất lượng không chỉ là “không có bug” hay “tất cả test đều xanh”. Một sản phẩm có thể ít lỗi kỹ thuật nhưng khó sử dụng, không an toàn, chậm, khó khôi phục hoặc không giải quyết vấn đề người dùng.

Các chiều chất lượng thường cần xem xét:

| Chiều chất lượng | Câu hỏi thực tế | Ví dụ trong ứng dụng đặt hàng |
| --- | --- | --- |
| **Tính đúng chức năng** | Sản phẩm có thực hiện đúng quy tắc và kết quả mong đợi không? | Tổng tiền, giảm giá và phí giao hàng được tính đúng |
| **Độ tin cậy** | Hệ thống có hoạt động ổn định và phục hồi đúng khi có lỗi không? | Retry không tạo đơn hoặc thanh toán trùng |
| **Hiệu năng** | Hệ thống có phản hồi phù hợp trong tải dự kiến không? | Checkout không vượt ngưỡng độ trễ đã thống nhất |
| **Bảo mật và riêng tư** | Dữ liệu và thao tác có được bảo vệ đúng không? | Khách A không xem được đơn của khách B |
| **Khả năng sử dụng và tiếp cận** | Người dùng có hoàn thành nhiệm vụ, hiểu thông tin và thao tác được không? | Khách hiểu rõ tổng tiền và trạng thái đơn |
| **Tương thích** | Sản phẩm hoạt động trên môi trường được hỗ trợ không? | Web/mobile hoạt động trên trình duyệt và thiết bị đã cam kết |
| **Khả năng bảo trì** | Đội có thể thay đổi, kiểm tra và sửa hệ thống với rủi ro hợp lý không? | Logic giá có test và cấu trúc dễ review |
| **Khả năng vận hành** | Đội có thể giám sát, hỗ trợ, sao lưu và khôi phục không? | Phát hiện hàng đợi thanh toán bị kẹt và xử lý theo runbook |

Không phải mọi sản phẩm đều cần mức ưu tiên giống nhau cho mọi chiều. Hệ thống thanh toán có thể đặt tính toàn vẹn giao dịch và bảo mật lên rất cao; một ứng dụng nội bộ ít người dùng có thể tập trung nhiều hơn vào tính đúng nghiệp vụ và khả năng bảo trì. **Bối cảnh, rủi ro và cam kết sản phẩm quyết định tiêu chí chất lượng.**

### 2.1. Chất lượng được tạo ra ở nhiều thời điểm

Chất lượng không xuất hiện lần đầu khi QA bắt đầu test. Nó chịu ảnh hưởng từ:

- Cách khám phá nhu cầu và đặt câu hỏi về quy tắc chưa rõ.
- Cách thiết kế kiến trúc, giao diện, dữ liệu và luồng xử lý lỗi.
- Cách viết mã, review, quản lý phụ thuộc và bảo vệ ranh giới.
- Cách thiết kế test, oracle, dữ liệu và môi trường.
- Cách triển khai, cấu hình, quan sát và xử lý sự cố.
- Cách thu thập phản hồi và chuyển hiểu biết mới thành cải tiến.

Kiểm thử cung cấp bằng chứng về chất lượng và giúp phát hiện defect. **Sửa lỗi, thay đổi thiết kế, kiểm soát quy trình và vận hành** mới làm giảm rủi ro sản phẩm. Vì vậy chất lượng là kết quả của một chuỗi quyết định và hoạt động liên kết.

## 3. Trách nhiệm chung không có nghĩa ai cũng làm mọi việc

Một nguyên tắc hữu ích:

> **Mọi thành viên cùng chịu trách nhiệm tạo ra sản phẩm có chất lượng; từng quyết định và công việc vẫn cần người sở hữu rõ ràng.**

Ví dụ, QA có thể phát hiện chính sách giảm giá mơ hồ và đề nghị PO làm rõ. QA không nên tự quyết định mức giảm giá. Developer chịu trách nhiệm về chất lượng mã mình thay đổi, nhưng không nên tự ý quyết định ngoại lệ nghiệp vụ. Operations chịu trách nhiệm vận hành hệ thống theo vai trò được giao, nhưng không thể tự chấp nhận rủi ro sản phẩm thay PO hoặc người có thẩm quyền.

### 3.1. Phân biệt các loại trách nhiệm

| Loại trách nhiệm | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Accountability / người chịu trách nhiệm cuối cùng** | Người có thẩm quyền đảm bảo quyết định hoặc kết quả được đưa ra | Ai có quyền phê duyệt chính sách, chấp nhận rủi ro hoặc phát hành? |
| **Responsibility / người thực hiện** | Người trực tiếp thực hiện công việc hoặc tạo đầu ra | Ai viết test, sửa mã, cập nhật yêu cầu, chạy diễn tập? |
| **Consulted / người được tham vấn** | Chuyên gia hoặc bên liên quan cần góp ý trước quyết định | Ai hiểu bảo mật, vận hành, nghiệp vụ hoặc UX? |
| **Informed / người được thông báo** | Người cần biết kết quả, thay đổi và tác động | Ai cần biết defect mở, phạm vi bị chặn hoặc lịch phát hành đổi? |

Một người có thể đảm nhiệm nhiều vai trò trong đội nhỏ. Nhưng với mỗi quyết định quan trọng, phải biết ai có quyền quyết định và ai chịu trách nhiệm thực hiện.

### 3.2. QA là chuyên gia về kiểm thử và chất lượng, không phải “cổng lọc lỗi cuối cùng”

QA/tester đóng góp mạnh ở:

- Phân tích test basis, rủi ro và giả định chưa được xác minh.
- Thiết kế test condition, test case, oracle, dữ liệu và phạm vi.
- Thực thi kiểm thử thủ công/tự động, exploratory testing và phân tích kết quả.
- Phát hiện failure, ghi nhận defect và cung cấp bằng chứng tái hiện.
- Đánh giá coverage, rủi ro còn lại và tính đầy đủ của bằng chứng.
- Hỗ trợ cả đội cải tiến cách xây dựng và kiểm tra sản phẩm.

Nhưng QA không thể đảm bảo chất lượng nếu yêu cầu không có người xác nhận, developer không review mã, môi trường không đáng tin, hoặc tổ chức bỏ qua defect nghiêm trọng. QA cung cấp góc nhìn độc lập và chuyên môn kiểm thử; chất lượng vẫn cần được tạo ra từ mọi khâu.

### 3.3. Developer cũng là người kiểm thử

Developer không chỉ viết mã rồi chuyển giao. Họ có thể:

- Viết unit test và test cho logic quan trọng.
- Kiểm tra hợp đồng API, dữ liệu, trạng thái và xử lý ngoại lệ.
- Review mã và test của đồng đội.
- Tái hiện, chẩn đoán, sửa defect và kiểm tra regression.
- Hỗ trợ QA tạo fixture, công cụ, log/trace và môi trường phù hợp.
- Theo dõi hành vi của thay đổi sau khi triển khai.

QA vẫn có thể kiểm tra độc lập các rủi ro và hành trình rộng hơn. Hai nhóm bổ sung cho nhau, không thay thế nhau.

## 4. Các vai trò chính và đóng góp vào chất lượng

Vai trò trong thực tế có thể khác nhau theo quy mô và cơ cấu tổ chức. Bảng sau mô tả đóng góp thường gặp, không phải mô tả công việc bắt buộc cho mọi công ty.

| Vai trò | Trách nhiệm chất lượng tiêu biểu | Đầu ra hoặc bằng chứng |
| --- | --- | --- |
| **Product Owner / Product Manager** | Làm rõ nhu cầu, ưu tiên giá trị và rủi ro, xác nhận acceptance criteria, quyết định phạm vi và tham gia chấp nhận theo thẩm quyền | Product goal, backlog, acceptance criteria, quyết định thay đổi |
| **Business Analyst / chuyên gia nghiệp vụ** | Phân tích quy trình, thuật ngữ, quy tắc, ngoại lệ và sự phụ thuộc giữa yêu cầu | Business rules, flow, decision table, yêu cầu được truy vết |
| **Designer / UX / UI** | Thiết kế hành trình, nội dung, trạng thái, khả năng sử dụng và tiếp cận; kiểm tra prototype với người dùng | Prototype, design specification, nội dung và kết quả nghiên cứu |
| **Developer** | Thiết kế và triển khai mã, unit test, review, kiểm soát lỗi và hỗ trợ điều tra | Code, test, pull request, log/trace, bản sửa |
| **QA / Tester** | Đánh giá test basis, rủi ro, điều kiện, test case, thực thi và bằng chứng | Test strategy, test report, defect report, coverage/risk view |
| **Tech Lead / Architect** | Bảo đảm thiết kế, ranh giới, dữ liệu, tính nhất quán, khả năng mở rộng và khả năng kiểm thử | Architecture decision, design review, technical risk |
| **DevOps / SRE / Operations** | Quản lý môi trường, triển khai, quan sát, cảnh báo, backup, phục hồi và khả năng vận hành | Pipeline, monitoring, runbook, incident record |
| **Security / Privacy** | Tư vấn và đánh giá kiểm soát truy cập, dữ liệu, threat, tuân thủ và xử lý sự cố | Threat model, security review, test findings, control evidence |
| **Data / Analytics** | Bảo đảm chất lượng dữ liệu, định nghĩa metric, pipeline và tính đúng của báo cáo | Data contract, validation rule, reconciliation, metric definition |
| **Người dùng đại diện / khách hàng** | Cung cấp bằng chứng về nhiệm vụ, trải nghiệm và nhu cầu trong bối cảnh sử dụng | UAT feedback, usability observations, acceptance decision nếu có thẩm quyền |

### 4.1. Product Owner và nghiệp vụ: chất lượng bắt đầu từ hiểu đúng vấn đề

PO hoặc người sở hữu nghiệp vụ cần làm rõ:

- Người dùng đang gặp vấn đề gì và vì sao tính năng cần tồn tại?
- Quy tắc nào là bắt buộc, ngoại lệ nào được phép?
- Điều gì xảy ra khi đầu vào sai, phụ thuộc lỗi hoặc trạng thái thay đổi?
- Tiêu chí nào quyết định một yêu cầu được chấp nhận?
- Rủi ro nào có thể chấp nhận, rủi ro nào phải giải quyết trước phát hành?

Khi PO chỉ giao câu “làm chức năng thanh toán”, đội kỹ thuật phải tự suy diễn nhiều chi tiết. Một buổi refinement có QA, developer và nghiệp vụ giúp phát hiện sớm câu hỏi về callback lặp, hoàn tiền, timeout và đơn bị hủy.

### 4.2. Designer: chất lượng trải nghiệm cũng cần được thiết kế và kiểm tra

Designer đóng góp vào:

- Hành trình và luồng thao tác, gồm trạng thái chờ, lỗi và phục hồi.
- Nội dung thông báo rõ ràng, nhất quán và phù hợp người dùng.
- Khả năng tiếp cận, tương phản, bàn phím, kích thước vùng chạm và hỗ trợ công nghệ trợ năng.
- Prototype hoặc thử nghiệm để kiểm tra giả thuyết trước khi triển khai.

Ví dụ, API trả trạng thái PENDING đúng đặc tả nhưng giao diện dùng chữ “Thành công” khiến khách tưởng đơn đã chắc chắn. Đây là vấn đề chất lượng cần PO, designer, developer và QA cùng xử lý.

### 4.3. Developer và Tech Lead: xây chất lượng ngay trong thiết kế và mã

Developer và Tech Lead cần quan tâm:

- Mã dễ đọc, có ranh giới rõ, xử lý lỗi và kiểm tra dữ liệu đầu vào.
- Bất biến nghiệp vụ được bảo vệ ở đúng nơi, không phụ thuộc riêng UI.
- Test phù hợp cho logic, tích hợp, concurrency và trạng thái.
- Thay đổi có review, migration và kế hoạch rollback khi cần.
- Log, metric và trace hỗ trợ điều tra mà không lộ dữ liệu nhạy cảm.

Một ca test có thể giúp phát hiện defect, nhưng thiết kế có transaction và ràng buộc đúng mới giúp ngăn failure trong nhiều đường đi thực tế.

### 4.4. QA: thiết kế hệ thống bằng chứng có ý nghĩa

QA làm rõ:

- Điều gì cần kiểm tra, điều gì nằm ngoài phạm vi và vì sao?
- Test oracle có nguồn và điều kiện áp dụng rõ chưa?
- Các phân vùng, biên, trạng thái, quyền, tích hợp và rủi ro có được bao phủ?
- Môi trường và dữ liệu có đủ đại diện?
- Kết quả nào là PASS, FAIL, BLOCKED, NOT RUN hay INCONCLUSIVE?
- Có thể kết luận điều gì và điều gì vẫn chưa biết?

QA nên tham gia từ sớm để ảnh hưởng tới cách thiết kế, không chỉ đợi bản build cuối.

### 4.5. Operations/SRE: chất lượng tiếp tục sau khi phát hành

Hệ thống chạy trong môi trường thật có tải, dữ liệu và phụ thuộc thay đổi. Operations/SRE cần tham gia xác định:

- Chỉ số và cảnh báo cho luồng nghiệp vụ quan trọng.
- Cách phát hiện giao dịch treo, hàng đợi bị kẹt, tỷ lệ lỗi tăng.
- Backup, restore, rollback, feature flag và quy trình phục hồi.
- Runbook, người trực, kênh hỗ trợ và điều kiện escalations.
- Cách thu thập bằng chứng sự cố mà vẫn bảo vệ quyền riêng tư.

“Test đã pass ở staging” không thể thay thế monitoring và phản ứng sự cố trong production.

## 5. Phối hợp xuyên suốt vòng đời phát triển

Chất lượng tốt nhất khi các vai trò cùng tham gia đúng thời điểm. Dưới đây là một luồng tham khảo:

~~~mermaid
flowchart TD
    A["Khám phá nhu cầu và rủi ro"] --> B["Refinement / làm rõ acceptance criteria"]
    B --> C["Thiết kế UX, kiến trúc, dữ liệu"]
    C --> D["Phát triển + review + unit test"]
    D --> E["Integration / system / exploratory testing"]
    E --> F["Acceptance, readiness và quyết định phát hành"]
    F --> G["Deploy, monitor, hỗ trợ và xử lý sự cố"]
    G --> H["Phản hồi, học hỏi và cập nhật backlog/test"]
    H --> A
~~~

Các hoạt động có thể diễn ra lặp và song song. Ví dụ, QA có thể chuẩn bị test data khi developer đang xây API; Operations có thể review logging và alert trước khi code hoàn tất.

### 5.1. Trước khi phát triển: khám phá và refinement

Thành phần nên tham gia tùy chủ đề: PO/nghiệp vụ, designer, developer, QA và chuyên gia bảo mật/vận hành khi có rủi ro liên quan.

Những việc cần làm:

1. Xác định mục tiêu người dùng và kết quả kinh doanh.
2. Làm rõ thuật ngữ, điều kiện, biên, ngoại lệ và quyền.
3. Đưa ra các tình huống lỗi, retry, timeout, dữ liệu không hợp lệ và thay đổi trạng thái.
4. Xác định rủi ro và acceptance criteria có thể kiểm chứng.
5. Nêu giả định chưa được xác minh, người sở hữu và hạn cần làm rõ.
6. Xác định yêu cầu phi chức năng, quan sát và môi trường cần thiết.

Đầu ra có thể là user story, business rule, sơ đồ trạng thái, bảng quyết định, acceptance criteria và risk list.

### 5.2. Trong thiết kế: kiểm tra trước khi chi phí sửa tăng

Designer, developer, architect, QA và security/operations review khi phù hợp:

- Hành trình và trạng thái UI.
- API contract, schema, ranh giới dịch vụ và mô hình dữ liệu.
- Cơ chế retry/idempotency, transaction, timeout và rollback.
- Phân quyền, dữ liệu nhạy cảm, threat và kiểm soát.
- Khả năng test: fixture, clock, mock/stub, test seam và observability.

Ví dụ, nếu thiết kế thanh toán không định nghĩa xử lý callback lặp, QA không thể tự bù bằng cách viết một expected result. Cả đội phải quyết định hành vi trước khi triển khai hoặc ghi rõ giả định và rủi ro.

### 5.3. Trong phát triển: chất lượng được kiểm tra liên tục

Developer thực hiện unit test và review; QA có thể kiểm tra API, exploratory và chuẩn bị regression; PO/designer xem demo sớm; Operations review pipeline, cấu hình và giám sát. Khi có failure, nhóm phối hợp chẩn đoán thay vì đẩy qua lại giữa “dev” và “test”.

### 5.4. Trước phát hành: quyết định dựa trên bằng chứng

Nhóm tổng hợp:

- Acceptance criteria và yêu cầu quan trọng đã đạt chưa?
- Test nào đã chạy trên build phát hành, môi trường nào?
- Defect mở và mức độ ảnh hưởng?
- Rủi ro cao nào còn BLOCKED/NOT RUN?
- Có phương án rollback, monitoring và hỗ trợ không?
- Ai có thẩm quyền chấp nhận rủi ro còn lại?

QA cung cấp báo cáo và góc nhìn rủi ro. Quyết định phát hành thuộc người/nhóm có thẩm quyền theo quy trình tổ chức, không nên mặc định là quyết định riêng của QA.

### 5.5. Sau phát hành: học từ thực tế

Operations, support, product, developer và QA cùng xem xét:

- Người dùng gặp khó khăn hoặc failure nào?
- Metrics, alert và incident cho thấy điều gì?
- Có defect nào lọt qua kiểm thử? Vì sao?
- Test basis, dữ liệu, môi trường hoặc coverage nào cần cập nhật?
- Có cần thay đổi thiết kế, quy trình, tài liệu hoặc đào tạo?

Phản hồi production là nguồn thông tin mới để cải tiến test suite và sản phẩm, không phải bằng chứng rằng đội “đã làm sai” theo nghĩa cá nhân.

## 6. Các hoạt động phối hợp giúp nâng chất lượng

### 6.1. Three Amigos: cùng làm rõ trước khi xây

**Three Amigos** là buổi trao đổi ngắn giữa ba góc nhìn thường gặp:

- Nghiệp vụ/sản phẩm: giá trị và quy tắc mong muốn.
- Phát triển: cách hệ thống có thể thực hiện, phụ thuộc và giới hạn kỹ thuật.
- Kiểm thử: điều kiện, trường hợp biên, oracle và cách xác minh.

Tên gọi không giới hạn đúng ba người. Có thể mời designer, security hoặc operations khi chủ đề yêu cầu.

Ví dụ story: “Khách có thể hủy đơn trước khi giao.”

Các câu hỏi:

- Nghiệp vụ: Đơn ở trạng thái nào được hủy? Có hoàn tiền không? Có ngoại lệ theo phương thức giao hàng?
- Developer: Trạng thái đơn và thanh toán có cập nhật nguyên tử không? Có callback đến muộn không?
- QA: Kiểm tra hủy khi PENDING, CONFIRMED, SHIPPED, retry và thao tác đồng thời thế nào?

Đầu ra mong muốn là acceptance criteria và các ví dụ cụ thể, không phải một buổi họp chỉ để đọc lại story.

### 6.2. Review và pairing

Code review, test review, design review và pairing giúp nhiều người phát hiện sai sót trước khi chúng trở thành failure.

| Hoạt động | Người tham gia | Câu hỏi chất lượng |
| --- | --- | --- |
| Requirement review | PO, BA, QA, developer | Quy tắc có rõ, đủ, nhất quán và kiểm thử được không? |
| Design review | Designer, architect, developer, QA, security | Có trạng thái, ngoại lệ, quyền và khả năng phục hồi nào bị bỏ sót? |
| Code review | Developer, reviewer, Tech Lead | Thay đổi có đúng, dễ bảo trì, xử lý lỗi và có test phù hợp không? |
| Test review | QA, developer, PO khi cần | Oracle có nguồn? Dữ liệu có kích hoạt rủi ro? Assertion có đúng? |
| Pairing / mob review | Hai hoặc nhiều thành viên | Có thể chia sẻ hiểu biết và phát hiện giả định trong lúc làm không? |

Review cần tập trung vào rủi ro và mục tiêu, tránh biến thành cuộc tranh luận phong cách cá nhân hoặc yêu cầu phê duyệt hình thức.

### 6.3. Definition of Ready (DoR) và Definition of Done (DoD)

**Definition of Ready** là thỏa thuận về mức thông tin tối thiểu để một hạng mục có thể bắt đầu. **Definition of Done** là thỏa thuận về điều kiện để hạng mục được coi là hoàn tất.

Ví dụ DoR:

- Có mục tiêu người dùng và người sở hữu nghiệp vụ.
- Acceptance criteria đủ rõ để thiết kế test.
- Giả định/rủi ro quan trọng được ghi và có người xử lý.
- Phụ thuộc hoặc dữ liệu cần thiết được nhận diện.

Ví dụ DoD:

- Code và thay đổi cấu hình đã review.
- Unit/integration test phù hợp đã chạy và đạt.
- Acceptance criteria đã được xác minh trong phạm vi thống nhất.
- Tài liệu, logging/monitoring và xử lý lỗi đã cập nhật khi cần.
- Defect nghiêm trọng và rủi ro còn lại được xử lý hoặc chấp nhận đúng thẩm quyền.

DoR/DoD nên được điều chỉnh theo loại hạng mục. Không nên tạo checklist quá nặng khiến đội chỉ đánh dấu cho đủ; mục đích là giúp chất lượng được xây vào quy trình.

### 6.4. Pair testing và exploratory testing

Developer và tester có thể cùng khám phá một tính năng:

- Developer giải thích thiết kế, trạng thái và điểm quan sát.
- Tester thử các đường đi, dữ liệu và hành vi ngoài dự kiến.
- Cả hai cùng xem log/trace và tạo ca tái hiện.
- Khi phát hiện defect, thống nhất điều kiện và mức ảnh hưởng.

Pair testing rút ngắn thời gian trao đổi và giúp chuyển hiểu biết thành regression test phù hợp. Exploratory testing vẫn cần mục tiêu, ghi chú và bằng chứng; không phải thao tác ngẫu nhiên không thể truy lại.

### 6.5. Retrospective và cải tiến liên tục

Sau sprint, phát hành hoặc incident, đội nên hỏi:

- Điều gì giúp phát hiện vấn đề sớm?
- Có lỗi nào lặp lại vì yêu cầu, review, test hoặc môi trường thiếu sót?
- Handoff nào làm mất thông tin?
- Automation nào không ổn định hoặc tạo tín hiệu giả?
- Cải tiến nhỏ nào có thể ngăn cùng loại failure tái diễn?

Chọn một số hành động cụ thể, có owner và thời hạn. Retrospective không nên trở thành buổi quy trách nhiệm cho cá nhân.

## 7. Ma trận trách nhiệm mẫu (RACI)

RACI là một cách làm rõ vai trò:

- **R – Responsible:** người thực hiện.
- **A – Accountable:** người chịu trách nhiệm cuối cùng/phê duyệt.
- **C – Consulted:** người được tham vấn.
- **I – Informed:** người cần được thông báo.

Một hoạt động nên có người A rõ ràng; nhiều người có thể cùng R hoặc C tùy cơ cấu, nhưng tránh để mọi người đều “chịu trách nhiệm cuối cùng” khiến quyết định không có chủ.

### 7.1. Ví dụ RACI cho đội sản phẩm

Ký hiệu: PO = Product Owner; DEV = Developer/Tech Lead; QA = QA/Tester; UX = Designer; OPS = Operations/SRE; SEC = Security.

| Hoạt động | PO | DEV | QA | UX | OPS | SEC |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục tiêu và ưu tiên nghiệp vụ | A/R | C | C | C | I | C |
| Làm rõ acceptance criteria | A | R | R | C | C | C |
| Thiết kế UX và nội dung | C | C | C | A/R | I | C |
| Thiết kế kiến trúc và dữ liệu | C | A/R | C | C | C | C |
| Xây dựng unit test và review code | I | A/R | C | I | C | C |
| Thiết kế test strategy và risk coverage | C | C | A/R | C | C | C |
| Kiểm thử tích hợp và hệ thống | I | R | A/R | C | C | C |
| Kiểm thử bảo mật chuyên sâu | I | R | C | I | C | A/R |
| Readiness vận hành và runbook | I | R | C | I | A/R | C |
| Quyết định phát hành sản phẩm | A* | R | C | I | C | C |
| Xử lý incident production | I | R | C | I | A/R | C |

A* là ví dụ khi PO có thẩm quyền phát hành. Trong tổ chức khác, Accountable có thể là release manager, khách hàng hoặc hội đồng phát hành. Ma trận phải phản ánh quyền quyết định thực tế của tổ chức, không sao chép máy móc.

RACI không phải công cụ đổ lỗi. Nó giúp mọi người biết cần hỏi ai, ai thực hiện và ai quyết định khi có bất đồng hoặc rủi ro chưa được giải quyết.

## 8. Ví dụ phối hợp xuyên suốt: lỗi thanh toán sau timeout

### 8.1. Tình huống

Khách bấm thanh toán. Nhà cung cấp đã xử lý giao dịch thành công, nhưng response về trình duyệt bị mất do mạng. Khách bấm lại. Hệ thống tạo hai đơn hoặc ghi nhận giao dịch hai lần.

Các vai trò có thể đóng góp:

| Vai trò | Câu hỏi / hành động |
| --- | --- |
| PO / nghiệp vụ | Chính sách giao dịch lặp là gì? Khách cần thấy trạng thái nào? Quy tắc hoàn tiền/đối soát ra sao? |
| Developer | Idempotency key được xử lý ở đâu? Transaction và ràng buộc dữ liệu bảo vệ điều gì? |
| QA | Làm thế nào mô phỏng mất response sau khi server đã ghi nhận? Test tuần tự, đồng thời và retry nào cần có? |
| Operations | Có thể theo dõi giao dịch treo, callback lỗi và số lần retry không? Runbook xử lý ra sao? |
| Security | Có bảo vệ endpoint callback, chữ ký và dữ liệu nhạy cảm không? |
| UX/Designer | Giao diện có hướng dẫn khách chờ hoặc kiểm tra trạng thái thay vì bấm lại mù quáng không? |

### 8.2. Tạo một kế hoạch phối hợp

1. **PO + QA + DEV:** xác nhận định nghĩa “một ý định thanh toán”, trạng thái đơn và expected result khi retry.
2. **DEV + Architect:** xác định cơ chế idempotency, transaction, unique key và xử lý callback lặp.
3. **QA + DEV:** xây test có khả năng tạo điều kiện timeout sau commit, callback lặp và hai request song song.
4. **OPS + DEV:** thiết lập log/trace và metric theo transaction ID, không ghi secret.
5. **UX + PO:** làm rõ thông điệp khi kết quả thanh toán chưa xác định và bước tiếp theo cho khách.
6. **Cả đội:** review kết quả, defect, regression và rủi ro còn lại trước quyết định phát hành.

### 8.3. Điều kiện chấp nhận và test phối hợp

Yêu cầu minh họa: **một idempotency key đại diện cho một ý định tạo đơn; retry cùng key không tạo thêm đơn hoặc tác dụng phụ thanh toán trùng.**

| Test ID | Điều kiện | Vai trò phối hợp | Kết quả cần quan sát |
| --- | --- | --- | --- |
| PAY-01 | Gửi cùng request hai lần tuần tự | DEV + QA | Một đơn, phản hồi retry theo contract |
| PAY-02 | Hai request cùng key đến đồng thời | DEV + QA + Architect | Không có hai đơn được tạo |
| PAY-03 | Server đã commit nhưng response bị mất; client retry | DEV + QA | Trạng thái được khôi phục, không tạo giao dịch nghiệp vụ trùng |
| PAY-04 | Callback thanh toán đến lặp | DEV + QA | Một lần ghi nhận, không phát sinh tác dụng phụ trùng |
| PAY-05 | Khách thấy kết quả chưa xác định và mở lại trang trạng thái | UX + PO + QA | Khách hiểu trạng thái, không bị khuyến khích thanh toán lại tùy tiện |
| PAY-06 | Giao dịch kẹt hoặc callback không đến | OPS + DEV + QA | Có cảnh báo, khả năng tra cứu và quy trình đối soát |

Một test có thể do QA thiết kế nhưng cần developer hỗ trợ tạo điều kiện và xác nhận điểm quan sát. Một incident có thể do operations phát hiện nhưng cần product quyết định cách xử lý nghiệp vụ. **Phối hợp làm bằng chứng đầy đủ hơn vì mỗi vai trò nhìn thấy một phần khác nhau của rủi ro.**

## 9. Cách trao đổi khi phát hiện defect

Mục tiêu của defect report là giúp đội hiểu và xử lý failure, không xác định ai có lỗi.

### 9.1. Một báo cáo hữu ích gồm những gì?

~~~text
ID: BUG-PAY-217
Tiêu đề: Retry sau khi mất response tạo thêm đơn cho cùng ý định thanh toán
Build / môi trường: Build X, staging, payment sandbox
Requirement / risk: REQ-PAY-04 / R-PAY-02

Tiền điều kiện:
  - Đơn chưa thanh toán
  - Idempotency key K-001 chưa được sử dụng

Cách tái hiện:
  1. Gửi yêu cầu checkout với K-001
  2. Cho server ghi nhận giao dịch nhưng làm mất response
  3. Gửi lại cùng request và K-001

Expected:
  - Một đơn và một ghi nhận thanh toán
Actual:
  - Hai đơn được tạo cho cùng ý định

Bằng chứng:
  - Request ID, trace ID, DB snapshot đã khử định danh
Tác động:
  - Có thể dẫn tới trùng đơn hoặc đối soát thanh toán sai
Nguyên nhân:
  - Chưa kết luận khi tạo báo cáo
~~~

### 9.2. Trao đổi theo dữ kiện

Nên nói:

- “Trong điều kiện X, hệ thống tạo hai bản ghi; đây là trace và bước tái hiện.”
- “Expected result đang dựa trên requirement REQ-PAY-04 phiên bản 2; cần xác nhận phạm vi key.”
- “Test bị BLOCKED vì sandbox không hỗ trợ callback song song; rủi ro chưa có bằng chứng.”

Tránh:

- “Developer viết code ẩu.”
- “QA không test kỹ.”
- “Operations làm hỏng môi trường.”
- “Không có bug vì máy tôi chạy được.”

Khi có bất đồng, quay lại requirement, oracle, dữ liệu, môi trường và bằng chứng. Nếu căn cứ chưa rõ, người sở hữu nghiệp vụ cần làm rõ; không tranh luận dựa trên cảm giác hoặc cấp bậc.

### 9.3. Phân biệt lỗi sản phẩm, test, dữ liệu và môi trường

Một test FAIL có thể xuất phát từ:

- Defect trong sản phẩm.
- Expected result hoặc test oracle sai/lỗi thời.
- Test script, locator, fixture hoặc cleanup có lỗi.
- Dữ liệu không ở trạng thái mong đợi.
- Môi trường/phụ thuộc không sẵn sàng.
- Hành vi không ổn định của sản phẩm dưới điều kiện cạnh tranh.

Không tự động quy mọi FAIL cho developer, cũng không tự động gắn nhãn flaky để bỏ qua. Cả đội cùng phân loại dựa trên bằng chứng.

## 10. Xây dựng văn hóa chất lượng không đổ lỗi

Trong hệ thống phức tạp, failure thường là kết quả của nhiều điều kiện: quy trình chưa rõ, công cụ hạn chế, thông tin không đến đúng người, giả định sai và thiết kế thiếu phòng vệ. Tập trung vào cá nhân có thể làm mọi người ngại báo lỗi hoặc che giấu vấn đề.

**Văn hóa không đổ lỗi (blameless culture)** không có nghĩa không ai chịu trách nhiệm hoặc không cần kỷ luật. Nó có nghĩa phân tích tập trung vào cách hệ thống và quyết định dẫn đến failure, đồng thời xác định hành động cụ thể để ngăn tái diễn. Trách nhiệm nghề nghiệp, bảo mật và quy tắc ứng xử vẫn phải được duy trì.

### 10.1. Câu hỏi sau incident

- Điều gì đã xảy ra, theo timeline và bằng chứng nào?
- Người dùng hoặc nghiệp vụ bị ảnh hưởng ra sao?
- Điều kiện nào khiến failure xuất hiện?
- Những kiểm soát nào đã hoạt động và kiểm soát nào không?
- Vì sao tín hiệu không được phát hiện sớm?
- Có giả định, yêu cầu hoặc handoff nào thiếu rõ ràng?
- Cải tiến nào có thể giảm khả năng hoặc tác động của sự cố?
- Ai sở hữu từng hành động, khi nào kiểm tra lại và đo hiệu quả ra sao?

### 10.2. Ví dụ chuyển từ đổ lỗi sang cải tiến

| Cách nói đổ lỗi | Câu hỏi tập trung vào hệ thống |
| --- | --- |
| “QA bỏ sót callback lặp.” | Test strategy có bao gồm callback lặp và timeout theo rủi ro không? |
| “Developer quên unique constraint.” | Thiết kế dữ liệu có review tính idempotent và concurrency không? |
| “PO viết yêu cầu thiếu.” | Quy trình refinement có bước làm rõ failure mode và ngoại lệ không? |
| “Operations không cảnh báo.” | Metric/alert có bao phủ giao dịch kẹt và callback bất thường không? |
| “Khách bấm nút quá nhanh.” | UI có hướng dẫn khi kết quả chưa xác định và cơ chế retry an toàn không? |

Một cải tiến tốt có thể là thêm acceptance criteria, thêm ràng buộc DB, bổ sung test concurrency, cải thiện thông báo hoặc dashboard. Chỉ nhắc mọi người “cẩn thận hơn” thường không đủ để thay đổi hệ thống.

## 11. Đo lường chất lượng là trách nhiệm chung

Metric có thể giúp đội phát hiện xu hướng và đưa ra quyết định, nhưng không nên dùng riêng lẻ để đánh giá cá nhân hoặc tạo động lực che giấu lỗi.

| Nhóm tín hiệu | Ví dụ | Câu hỏi cần hỏi |
| --- | --- | --- |
| **Chất lượng trước phát hành** | Defect theo mức ảnh hưởng, test result, risk coverage, lỗi bị chặn | Những rủi ro quan trọng đã có bằng chứng chưa? |
| **Chất lượng sau phát hành** | Escaped defects, incident, rollback, lỗi người dùng gặp | Loại failure nào chưa được mô hình hóa? |
| **Độ ổn định** | Availability, error rate, latency, queue lag | Hệ thống có duy trì dịch vụ theo mục tiêu không? |
| **Trải nghiệm** | Task completion, support contacts, feedback | Người dùng có đạt mục tiêu và hiểu sản phẩm không? |
| **Hiệu quả quy trình** | Thời gian từ phát hiện đến xử lý, thời gian feedback, flaky rate | Đội nhận biết và khắc phục vấn đề nhanh đến đâu? |
| **Khả năng bảo trì** | Thời gian sửa, độ khó thay đổi, test suite runtime | Có thể thay đổi mà không tạo rủi ro không cần thiết không? |

### 11.1. Không dùng số liệu để tạo hành vi sai

- Đặt mục tiêu “zero bug” có thể khiến người ta không ghi nhận defect.
- Đánh giá QA theo số bug tìm được có thể khuyến khích báo lỗi nhỏ hoặc tạo xung đột với developer.
- Đánh giá developer theo số bug sau phát hành có thể khuyến khích né tránh thay đổi rủi ro.
- Đặt coverage code làm mục tiêu duy nhất có thể tạo test chạy qua dòng mã nhưng không kiểm tra kết quả.
- Đếm số test case có thể làm suite phình to mà không tăng khả năng phát hiện.

Nên dùng nhiều tín hiệu cùng bối cảnh, xem xu hướng của cả đội và hỏi điều gì có thể cải thiện. Metric là đầu vào cho đối thoại, không phải phán quyết tự động.

## 12. Khi nào cần mức độc lập hoặc chuyên môn đặc biệt?

Chất lượng là trách nhiệm chung nhưng không có nghĩa mọi đánh giá phải do chính người xây dựng thực hiện. Một số rủi ro cần góc nhìn độc lập hoặc người có chuyên môn:

- Kiểm thử bảo mật chuyên sâu có thể cần chuyên gia độc lập.
- Hệ thống y tế, tài chính, an toàn hoặc chịu điều chỉnh có thể cần quy trình phê duyệt và bằng chứng theo chuẩn/quy định áp dụng.
- Đánh giá accessibility có thể cần người dùng công nghệ trợ năng hoặc chuyên gia.
- Kiểm toán hoặc nghiệm thu hợp đồng có thể cần bên thứ ba hoặc người không trực tiếp triển khai.

Mục đích của tính độc lập là giảm thiên lệch, cung cấp chuyên môn hoặc đáp ứng yêu cầu quản trị. Nó không làm mất trách nhiệm chất lượng của đội xây dựng và vận hành sản phẩm.

## 13. Checklist phối hợp chất lượng cho một đội phát triển

### Khi khám phá và refinement

- [ ] Có người sở hữu mục tiêu và quy tắc nghiệp vụ.
- [ ] QA, developer và các chuyên gia phù hợp được tham gia sớm.
- [ ] Acceptance criteria có thể kiểm chứng, gồm ngoại lệ và trạng thái quan trọng.
- [ ] Rủi ro, giả định và phụ thuộc được ghi nhận với owner.
- [ ] Nhu cầu UX, bảo mật, hiệu năng và vận hành được xem xét.

### Khi thiết kế và phát triển

- [ ] Kiến trúc, dữ liệu, API contract và luồng lỗi được review.
- [ ] Developer viết và duy trì test phù hợp với logic mình thay đổi.
- [ ] Code, requirement và test được review theo rủi ro.
- [ ] QA có thể tiếp cận build, dữ liệu, môi trường và điểm quan sát cần thiết.
- [ ] Log/metric/trace được thiết kế an toàn để hỗ trợ vận hành.

### Khi kiểm thử và phát hành

- [ ] Test strategy có phạm vi, mục tiêu, oracle và mức coverage rõ.
- [ ] Test result gắn với đúng build/môi trường và có evidence.
- [ ] Defect được phân loại bằng dữ kiện, có owner và quyết định rõ.
- [ ] Các rủi ro BLOCKED/NOT RUN và defect mở được báo cáo.
- [ ] Operations có monitoring, runbook, rollback và người hỗ trợ.
- [ ] Quyết định phát hành thuộc đúng người có thẩm quyền.

### Sau phát hành

- [ ] Theo dõi tín hiệu người dùng, lỗi và chất lượng dịch vụ.
- [ ] Incident được phân tích theo cách học hỏi, không đổ lỗi.
- [ ] Defect mới được liên kết với requirement/risk/test phù hợp.
- [ ] Hành động cải tiến có owner, thời hạn và cách kiểm tra hiệu quả.
- [ ] Kiến thức mới được cập nhật vào yêu cầu, thiết kế, test suite và quy trình.

## 14. Bài tập thực hành

### Bài 1 — Phân chia trách nhiệm cho một yêu cầu chưa rõ

Yêu cầu: “Khách có thể hủy đơn trước khi giao.”

Hãy xác định những vai trò cần tham gia và câu hỏi mỗi vai trò nên đóng góp.

**Gợi ý:**

- PO/nghiệp vụ: trạng thái nào được hủy, thời hạn, phí và hoàn tiền.
- Developer/architect: state transition, transaction, callback muộn và tồn kho.
- QA: test condition cho trạng thái, biên thời gian, retry, concurrency.
- UX: thông báo và xác nhận thao tác hủy, hướng dẫn khi không thể hủy.
- Operations: giám sát yêu cầu hủy lỗi và đối soát.
- Security: ai có quyền hủy và cách xác minh chủ đơn.

### Bài 2 — Viết RACI cho incident

Một dịch vụ gửi SMS ngừng hoạt động, khiến khách không nhận được xác nhận đơn. Hãy chỉ định ai Responsible, Accountable, Consulted và Informed cho các hoạt động: phát hiện, xử lý sự cố, quyết định thông báo khách, sửa tích hợp, kiểm thử lại và chấp nhận phát hành.

**Gợi ý:** Operations/SRE có thể Responsible cho phát hiện và khôi phục dịch vụ; Tech Lead/đội sở hữu service chịu trách nhiệm sửa tích hợp; QA xác minh; PO/đại diện nghiệp vụ quyết định nội dung và chính sách thông báo; security tham vấn nếu có dữ liệu nhạy cảm. Người Accountable phụ thuộc quyền hạn thực tế của tổ chức và cần được xác định trước.

### Bài 3 — Tổ chức một buổi Three Amigos

Story: “Khách được thanh toán lại khi giao dịch trước bị timeout.”

Hãy viết tối thiểu sáu câu hỏi cần được thống nhất trước khi triển khai.

**Gợi ý:** Timeout xảy ra ở client hay provider? Có thể giao dịch đã thành công không? Dùng idempotency key nào? Khi retry cùng key, response ra sao? Trạng thái đơn nào được phép thanh toán lại? Làm thế nào đối soát callback đến muộn? UI cần hiển thị gì? Ai chịu trách nhiệm xử lý giao dịch không rõ kết quả?

### Bài 4 — Đánh giá một metric sai lệch

Một nhóm đặt KPI “mỗi QA phải tìm ít nhất 10 bug mỗi sprint”. Hãy phân tích ba hệ quả không mong muốn và đề xuất cách đánh giá chất lượng phù hợp hơn.

**Gợi ý:** KPI có thể khuyến khích bug nhỏ, báo cáo trùng và xung đột. Có thể theo dõi risk coverage, defect escape theo mức độ, thời gian phản hồi, flaky rate, sự cố người dùng và chất lượng acceptance criteria ở cấp đội; không dùng số bug để xếp hạng cá nhân.

### Bài 5 — Chuyển từ đổ lỗi sang học hỏi

Sau phát hành, một khách bị trừ tiền hai lần. Câu đầu tiên của buổi họp là “Ai đã không test callback?”. Hãy viết lại thành năm câu hỏi giúp đội tìm nguyên nhân hệ thống và hành động phòng ngừa.

**Gợi ý:** Điều kiện kích hoạt là gì? Test basis có mô tả callback lặp? Môi trường test có mô phỏng timeout? Thiết kế có bảo vệ idempotency nguyên tử? Monitoring có phát hiện giao dịch trùng? Ai sở hữu hành động cập nhật yêu cầu, thiết kế, test và alert?

### Bài 6 — Xây dựng DoD cho đội

Đề xuất một Definition of Done ngắn cho tính năng tạo đơn. DoD cần có chất lượng chức năng, dữ liệu, test, bảo mật và vận hành, nhưng không trở thành danh sách hình thức.

**Gợi ý:** Acceptance criteria được xác nhận; code review; unit/integration test phù hợp; kiểm tra quyền và dữ liệu; test kết quả tạo đơn và retry; log/metric cần thiết; tài liệu/runbook cập nhật nếu thay đổi vận hành; defect/risk còn lại có quyết định. Chọn điều kiện áp dụng thực sự cho tính năng và ghi bằng chứng.

## 15. Ghi nhớ

**Chất lượng là trách nhiệm chung của đội phát triển, nhưng từng công việc và quyết định vẫn cần owner rõ ràng.** PO làm rõ giá trị và quy tắc; designer bảo vệ trải nghiệm; developer xây dựng và kiểm tra mã; QA thiết kế hệ thống bằng chứng; architect bảo đảm thiết kế; operations duy trì khả năng vận hành; security và người dùng đóng góp góc nhìn chuyên môn cần thiết.

Khi các vai trò phối hợp từ yêu cầu đến production, đội có thể phát hiện giả định sớm, thiết kế test đúng rủi ro, xử lý defect dựa trên bằng chứng và học từ sự cố. Chất lượng không phải chiếc cổng mà QA đứng canh ở cuối quy trình; đó là **cách cả đội cùng đưa ra quyết định và chịu trách nhiệm về sản phẩm trong suốt vòng đời của nó**.
