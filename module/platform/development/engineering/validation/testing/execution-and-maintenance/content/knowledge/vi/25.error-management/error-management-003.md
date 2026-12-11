# Phân biệt severity với priority khi phân loại lỗi

Khi một test phát hiện lỗi, nhóm cần trả lời hai câu hỏi riêng: lỗi gây hậu quả nghiêm trọng đến mức nào và cần xử lý sớm đến mức nào. Severity mô tả mức độ ảnh hưởng của lỗi khi điều kiện gây lỗi xảy ra. Priority mô tả thứ tự và thời điểm cần xử lý lỗi trong bối cảnh sản phẩm, kế hoạch phát hành và nguồn lực hiện tại.

Hai thuộc tính này thường có liên quan nhưng không đồng nghĩa. Một lỗi có thể gây hậu quả nghiêm trọng nhưng chưa cần sửa ngay nếu tính năng liên quan đang bị tắt, chưa được triển khai và có biện pháp kiểm soát đã xác nhận. Ngược lại, một lỗi giao diện nhỏ có thể được ưu tiên cao vì đang xuất hiện trong buổi demo, chiến dịch hoặc mốc phát hành đã cam kết. Nếu gộp hai thuộc tính thành một mức duy nhất, nhóm dễ bỏ sót rủi ro hoặc sắp xếp backlog sai.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, phân biệt severity và priority giúp phân loại defect nhất quán, điều phối sửa lỗi, chọn phạm vi regression test và đưa ra báo cáo kiểm thử có căn cứ. Bài học này trình bày định nghĩa, tiêu chí đánh giá, thang mức tham khảo, quy trình triage và cách lưu quyết định để có thể truy vết khi bối cảnh thay đổi.

## 1. Severity và priority trả lời hai câu hỏi khác nhau

**Severity** trả lời: nếu lỗi xảy ra trong điều kiện đã mô tả, tác động của nó lớn đến đâu đối với người dùng, dữ liệu, nghiệp vụ, bảo mật hoặc khả năng vận hành?

**Priority** trả lời: trong số các công việc đang cạnh tranh nguồn lực, lỗi này cần được xử lý trước đến mức nào và cần hành động vào thời điểm nào?

Ví dụ, một lỗi có thể làm sai số dư tài khoản trong một tình huống hiếm. Tác động dữ liệu và nghiệp vụ có thể nghiêm trọng nên severity cao. Nếu tình huống đó đang được chặn hoàn toàn bằng feature flag, chưa có người dùng nào được tiếp xúc và bản phát hành liên quan còn cách xa, priority có thể được đánh giá theo kế hoạch kiểm soát đã duyệt. Nếu có dấu hiệu lỗi đang xảy ra ở production, priority phải được nâng ngay.

Ngược lại, một lỗi chính tả trên trang landing page thường có severity thấp. Nhưng nếu trang đó là nội dung bắt buộc cho sự kiện ra mắt diễn ra trong ngày, priority sửa có thể cao.

## 2. Không dùng một nhãn để thay thế hai trục

Severity và priority nên là hai trường riêng trong defect record. Không suy ra priority tự động từ severity nếu chưa xét bối cảnh, và không hạ severity chỉ vì nhóm chưa có nguồn lực sửa ngay.

| Thuộc tính | Severity | Priority |
|---|---|---|
| Trọng tâm | Mức độ tác động | Mức độ khẩn cấp/thứ tự xử lý |
| Câu hỏi | Hậu quả nghiêm trọng đến đâu? | Cần làm khi nào? |
| Cơ sở | Hành vi sai, phạm vi ảnh hưởng, dữ liệu, bảo mật, chức năng | Phơi nhiễm hiện tại, deadline, release, workaround, phụ thuộc |
| Thay đổi khi | Có bằng chứng mới về tác động hoặc điều kiện lỗi | Bối cảnh phát hành, người dùng, deadline hoặc nguồn lực thay đổi |
| Người đóng góp | QA, kỹ thuật, sản phẩm, vận hành, bảo mật | Product owner, engineering lead, release manager và owner liên quan |
| Dùng để | Đánh giá tác động và rủi ro | Sắp xếp công việc và điều phối nguồn lực |

Có thể lưu thêm trường riêng như release_blocker, customer_impact, security_flag hoặc incident_status. Các trường đó giúp diễn đạt ngữ cảnh mà không làm biến dạng severity hay priority.

## 3. Phạm vi đánh giá phải được xác định trước

Không thể đánh giá severity chỉ bằng tên exception hoặc một dòng log. Cần biết lỗi xảy ra trong thành phần nào, điều kiện nào, phiên bản nào và đối tượng nào bị ảnh hưởng.

Trước khi phân loại, ghi nhận:

- Test case, scenario và test step phát hiện lỗi.
- Build, commit SHA, test suite revision và cấu hình.
- Environment, region, topology và loại dữ liệu.
- Điều kiện tiền đề, thao tác gây lỗi và kết quả quan sát.
- Số lần tái hiện và tần suất đã quan sát.
- Nhóm người dùng, chức năng hoặc dữ liệu có thể bị ảnh hưởng.
- Workaround hoặc biện pháp kiểm soát đã xác minh.
- Artifact: log, trace, screenshot, request ID và test report.

Phạm vi này giúp phân biệt lỗi có tác động rộng với lỗi chỉ xuất hiện trong một cấu hình thử nghiệm không được hỗ trợ. Nếu chưa đủ bằng chứng, ghi provisional severity/priority và confidence thay vì tạo cảm giác chắc chắn giả tạo.

## 4. Những khía cạnh dùng để đánh giá severity

Severity nên dựa trên hậu quả của hành vi sai. Tùy loại hệ thống, có thể xem xét các khía cạnh:

- **Tính đúng đắn nghiệp vụ:** giao dịch, phép tính, trạng thái hoặc quyết định có sai không?
- **Tính toàn vẹn dữ liệu:** dữ liệu có bị mất, nhân đôi, ghi đè hoặc không thể khôi phục không?
- **Tính sẵn sàng:** chức năng cốt lõi hoặc toàn hệ thống có ngừng hoạt động không?
- **Bảo mật và quyền riêng tư:** có lộ dữ liệu, vượt quyền hoặc bỏ qua kiểm soát truy cập không?
- **Phạm vi ảnh hưởng:** một người dùng, một tenant, một nhóm, một vùng hay toàn bộ hệ thống?
- **Khả năng tiếp tục công việc:** người dùng có workaround an toàn không?
- **Tính tuân thủ:** lỗi có thể vi phạm yêu cầu pháp lý, hợp đồng hoặc chính sách không?
- **Khả năng phục hồi:** có thể rollback, replay hoặc khôi phục dữ liệu không?

Không phải mọi tiêu chí đều có trọng số giống nhau. Một lỗi bảo mật có thể nghiêm trọng dù chỉ cần một điều kiện khai thác đặc biệt. Một lỗi giao diện ảnh hưởng nhiều người nhưng không làm sai dữ liệu vẫn có thể ở mức trung bình tùy chính sách sản phẩm.

## 5. Thang severity tham khảo

Tổ chức nên định nghĩa thang severity thống nhất. Ví dụ dưới đây dùng bốn mức S1 đến S4; tên gọi và ngưỡng cần được điều chỉnh theo sản phẩm.

| Mức | Tên tham khảo | Mô tả tác động | Ví dụ |
|---|---|---|---|
| S1 | Critical | Mất dữ liệu nghiêm trọng, sai giao dịch cốt lõi, lộ dữ liệu nhạy cảm, hệ thống diện rộng không thể vận hành | Ghi sai số dư; người dùng thường có thể đọc dữ liệu tenant khác |
| S2 | High | Chức năng quan trọng hỏng, ảnh hưởng đáng kể, không có workaround an toàn hoặc rủi ro lớn | Không thể thanh toán cho một nhóm lớn; migration làm hỏng một nhóm record |
| S3 | Medium | Chức năng phụ hoặc một phần luồng bị ảnh hưởng, phạm vi hạn chế hoặc có workaround chấp nhận được | Bộ lọc báo cáo sai trong một điều kiện cụ thể |
| S4 | Low | Tác động nhỏ, chủ yếu về trình bày hoặc bất tiện, không làm sai dữ liệu hay chặn nghiệp vụ | Lỗi căn lề hoặc nhãn hiển thị chưa nhất quán |

Nếu tổ chức dùng Blocker, Major, Minor hoặc Trivial, cần có bảng quy đổi và tiêu chí cụ thể. Không nên giả định S1 ở công ty này tương đương Critical ở công ty khác.

## 6. Thang priority tham khảo

Priority phản ánh thời điểm và thứ tự xử lý trong kế hoạch công việc. Ví dụ dùng P0 đến P3:

| Mức | Tên tham khảo | Hành động mong đợi |
|---|---|---|
| P0 | Immediate | Xử lý ngay, kích hoạt incident/escalation nếu đang ảnh hưởng production |
| P1 | Urgent | Ưu tiên trong release hoặc sprint hiện tại; cần owner và thời hạn gần |
| P2 | Normal | Đưa vào kế hoạch backlog gần nhất theo năng lực và phụ thuộc |
| P3 | Low | Xử lý khi phù hợp, có thể gom với thay đổi liên quan |

Priority không phải SLA mặc định. Tổ chức cần định nghĩa thời gian phản hồi, thời gian mitigation và thời gian fix riêng cho từng mức. P0 có thể yêu cầu phản hồi ngay nhưng không có nghĩa phải triển khai một bản sửa chưa được kiểm chứng ngay lập tức.

## 7. Ma trận severity và priority

Hai trục tạo thành ma trận. Ma trận giúp thảo luận, không tự động quyết định mọi trường hợp.

| Severity \ Priority | P0 Immediate | P1 Urgent | P2 Normal | P3 Low |
|---|---|---|---|---|
| S1 Critical | Thường gặp khi tác động đang hiện hữu | Có thể khi phơi nhiễm được kiểm soát tạm thời | Chỉ khi có containment mạnh và quyết định được chấp nhận | Rất hiếm; cần xem xét lại |
| S2 High | Khi chức năng quan trọng đang bị ảnh hưởng | Thường phù hợp | Có thể nếu phạm vi/điều kiện bị giới hạn | Cần lý do và phê duyệt rõ |
| S3 Medium | Có thể do deadline hoặc cam kết đặc biệt | Có thể trước release/demo | Thường gặp | Có thể |
| S4 Low | Có thể do sự kiện hoặc yêu cầu thương hiệu cấp bách | Có thể nếu deadline gần | Thường gặp | Thường gặp |

Không coi ô nào là quy tắc cứng. Ví dụ S1/P3 không có nghĩa tác động đã trở nên nhỏ; nó chỉ có thể phản ánh rằng một biện pháp containment đã loại bỏ phơi nhiễm hiện tại và owner có thẩm quyền đã chấp nhận kế hoạch sửa sau. Nếu containment mất hiệu lực, priority cần được đánh giá lại ngay.

## 8. Ví dụ severity cao nhưng priority không phải cao nhất

Một lỗi có thể gây hậu quả nghiêm trọng nhưng hiện chưa được phơi nhiễm:

- Chỉ xuất hiện trong một tính năng đang bị tắt bằng feature flag.
- Tính năng chưa được triển khai tới bất kỳ tenant nào.
- Đường truy cập đã bị chặn ở gateway và biện pháp chặn được kiểm chứng.
- Không có release nào bật tính năng trong khoảng thời gian trước khi sửa.
- Có owner, deadline và người có thẩm quyền chấp nhận kế hoạch.

Trong tình huống đó, severity vẫn cao vì hậu quả nếu lỗi xảy ra vẫn nghiêm trọng. Priority có thể được xếp theo release plan đã kiểm soát. Đây không phải lý do để hạ severity. Báo cáo cần lưu bằng chứng containment và điều kiện khiến priority phải tăng lại.

Đối với lỗi bảo mật, dữ liệu hoặc an toàn, ngưỡng chấp nhận priority thấp phải đặc biệt chặt chẽ và theo quy trình escalation của tổ chức.

## 9. Ví dụ severity thấp nhưng priority cao

Một lỗi giao diện làm sai tên chiến dịch trên trang chủ có thể có severity thấp vì không làm hỏng giao dịch hay dữ liệu. Tuy nhiên, nếu chiến dịch sẽ phát hành trong vài giờ và nội dung sai có thể gây nhầm lẫn công khai, nhóm có thể xếp P1 để sửa trước mốc đó.

Một ví dụ khác là lỗi định dạng trong báo cáo bắt buộc dùng cho cuộc kiểm toán vào ngày hôm sau. Tác động chức năng nhỏ, nhưng thời điểm sử dụng khiến việc sửa có priority cao.

Khi deadline qua đi hoặc nội dung được thay thế, priority có thể giảm. Severity vẫn giữ nguyên nếu tác động kỹ thuật không đổi.

## 10. Phân biệt mức độ ảnh hưởng với tần suất xảy ra

Tần suất tái hiện là bằng chứng quan trọng nhưng không tự nó quyết định severity. Một lỗi hiếm vẫn có thể gây hậu quả rất nghiêm trọng. Một lỗi thường xuyên nhưng chỉ gây bất tiện nhỏ có thể có severity thấp hơn.

Đánh giá cần tách:

- **Impact:** hậu quả khi lỗi xảy ra.
- **Frequency/likelihood:** khả năng hoặc tần suất điều kiện lỗi xuất hiện.
- **Exposure:** số lượng người dùng, request hoặc hệ thống có thể gặp điều kiện đó.
- **Detectability:** khả năng phát hiện lỗi trước khi gây hậu quả.
- **Recovery:** khả năng khôi phục sau khi lỗi xảy ra.

Nếu tổ chức dùng risk score, có thể kết hợp likelihood và impact trong một mô hình risk riêng. Không nhân severity với priority để tạo điểm số vì priority đã phản ánh quyết định sắp xếp công việc theo bối cảnh.

## 11. Đánh giá phạm vi ảnh hưởng

Phạm vi ảnh hưởng giúp xác định severity có đại diện cho một ngoại lệ hẹp hay một vấn đề hệ thống.

Câu hỏi cần đặt ra:

- Lỗi ảnh hưởng một test data record hay mọi record có cùng điều kiện?
- Chỉ một tenant hay nhiều tenant?
- Chỉ một region hay tất cả region?
- Chỉ một browser/version hay mọi client được hỗ trợ?
- Chỉ một worker hay toàn bộ worker?
- Chỉ một vai trò người dùng hay cả người dùng quản trị?
- Có ảnh hưởng tới dữ liệu đã tồn tại hay chỉ request mới?

Không suy ra phạm vi từ một lần tái hiện. Dùng telemetry, truy vấn dữ liệu đã làm sạch, log và test matrix để xác minh. Nếu phạm vi chưa biết, ghi “impact scope unknown” và tạo hành động điều tra.

## 12. Đánh giá workaround và containment

Workaround có thể ảnh hưởng priority vì nó làm giảm mức khẩn cấp trong ngắn hạn. Tuy nhiên, workaround không tự động làm giảm severity.

Một workaround chỉ nên được coi là có hiệu lực khi:

- Có hướng dẫn rõ và đã được thử nghiệm.
- Không tạo thêm lỗi hoặc rủi ro lớn hơn.
- Người dùng hoặc vận hành có thể áp dụng nhất quán.
- Phạm vi áp dụng và giới hạn được ghi nhận.
- Có cách phát hiện khi workaround không còn hiệu lực.
- Có owner và thời hạn xem xét.

Ví dụ tắt một tính năng lỗi có thể giảm phơi nhiễm. Nhưng nếu thao tác đó làm mất một chức năng bắt buộc, ảnh hưởng hợp đồng hoặc tạo đường đi khác tới cùng lỗi, containment chưa đầy đủ.

## 13. Các yếu tố quyết định priority

Khi xếp priority, cân nhắc:

- Có đang ảnh hưởng production hoặc người dùng hiện tại không?
- Có chặn release, merge, migration hoặc hoạt động kiểm thử quan trọng không?
- Deadline hợp đồng, pháp lý, sự kiện hoặc chiến dịch gần đến mức nào?
- Có workaround/containment an toàn không?
- Bao nhiêu người dùng hoặc nhóm nghiệp vụ đang chờ?
- Lỗi có chặn các defect hoặc công việc khác không?
- Việc trì hoãn có làm tăng chi phí khắc phục hoặc mất dữ liệu không?
- Có phụ thuộc kỹ thuật khiến cần xử lý trước không?
- Fix có thể được triển khai và kiểm chứng an toàn trong khoảng thời gian nào?

Effort ước lượng có thể giúp lập kế hoạch, nhưng không nên biến lỗi khó sửa thành priority thấp nếu hậu quả và thời điểm xử lý vẫn cấp bách. Khi không thể sửa ngay, cần ưu tiên mitigation, containment hoặc rollback.

## 14. Phân biệt priority với release blocker

Release blocker là quyết định hoặc trạng thái cho biết lỗi có ngăn một bản phát hành cụ thể hay không. Nó liên quan đến priority nhưng không đồng nghĩa với priority.

Một defect P1 có thể không chặn release nếu có waiver hợp lệ, containment và risk acceptance. Một defect severity trung bình có thể là release blocker nếu nó vi phạm tiêu chí bắt buộc hoặc điều kiện hợp đồng.

Nên lưu riêng:

- severity
- priority
- release_blocker: true/false
- affected_release
- waiver/acceptance reference
- decision_owner
- decision_expiry

Không suy ra release_blocker=true chỉ từ S1 hoặc P0 nếu quy trình release có tiêu chí riêng. Tương tự, không cho phép priority thấp tự động bỏ qua tiêu chí bắt buộc.

## 15. Trường hợp lỗi bảo mật và dữ liệu

Lỗi bảo mật, quyền truy cập và tính toàn vẹn dữ liệu cần quy trình chuyên biệt. Ví dụ:

- Người dùng đọc được dữ liệu tenant khác.
- Người dùng thường thực hiện được thao tác chỉ dành cho admin.
- Secret xuất hiện trong log hoặc artifact.
- Transaction được xác nhận nhưng record bị mất.
- Retry tạo giao dịch trùng.
- Audit trail có thể bị sửa hoặc bỏ qua.

Những lỗi này thường có severity cao do hậu quả. Priority phụ thuộc phơi nhiễm hiện tại, khả năng khai thác, mức độ lan rộng và containment, nhưng cần theo quy trình escalation bảo mật/dữ liệu. Không đưa chi tiết nhạy cảm hoặc dữ liệu thật vào ticket công khai; dùng kênh bảo mật và artifact được phân quyền.

## 16. Severity và priority trong lỗi test infrastructure

Không phải defect nào cũng nằm trong sản phẩm. Test suite, test harness, CI runner, fixture, mock server và artifact collector cũng có thể có lỗi.

Ví dụ:

- Một assertion sai làm mọi build bị fail giả: impact lớn tới pipeline và thời gian phát hành, dù sản phẩm có thể đúng.
- Artifact collector không upload log: làm giảm khả năng điều tra, nhưng test vẫn có thể chạy.
- Một fixture dùng chung gây race condition: có thể làm nhiều test flaky.
- Runner bị mất khi chạy suite dài: làm gián đoạn xác minh và tiêu tốn tài nguyên.

Khi phân loại, ghi rõ impact domain là product, test infrastructure, environment hoặc process. Severity nên mô tả tác động trong domain đó. Priority được xếp theo mức độ chặn công việc, deadline và ảnh hưởng tới khả năng phát hiện defect sản phẩm.

Không gán severity sản phẩm cho lỗi của test harness. Cũng không bỏ qua lỗi infrastructure chỉ vì nó không trực tiếp làm sai hành vi người dùng; nó có thể làm nhóm mất khả năng xác minh release.

## 17. Quy trình triage defect

Triage là quá trình xem xét, phân loại, ưu tiên và phân công defect. Một quy trình thực tế có thể gồm:

1. Kiểm tra defect có đủ thông tin và không phải duplicate.
2. Xác minh test, build, environment và điều kiện tái hiện.
3. Phân loại domain: product, test, environment, dependency hoặc infrastructure.
4. Xác định impact và severity theo rubric.
5. Xác định exposure, deadline, workaround và priority.
6. Kiểm tra release blocker hoặc yêu cầu escalation.
7. Chỉ định owner và next action.
8. Ghi rationale, evidence và thời điểm review lại.
9. Theo dõi fix, regression test và trạng thái đóng.

Triage không chỉ là cuộc họp chọn P1/P2. Nó phải tạo ra quyết định có thể giải thích và hành động cụ thể.

## 18. Thu thập bằng chứng trước khi phân loại

Bằng chứng giúp giảm tranh luận dựa trên cảm giác. Một defect report nên có:

- Test ID và attempt ID.
- Run ID, commit/build và suite revision.
- Environment, worker và cấu hình.
- Preconditions, test data và seed.
- Steps to reproduce.
- Expected result và actual result.
- Tần suất tái hiện.
- Exception, stack trace và failure category.
- Log, trace, screenshot hoặc request/response đã redact.
- Hành động workaround đã thử và kết quả.

Nếu lỗi không tái hiện được, không mặc định đóng defect là invalid. Có thể chuyển sang needs-investigation, flaky-candidate hoặc inconclusive, đồng thời giữ evidence của lần phát hiện ban đầu.

## 19. Ai chịu trách nhiệm cho từng đánh giá?

Quyền quyết định tùy cơ cấu tổ chức, nhưng cần xác định trách nhiệm:

| Vai trò | Đóng góp chính |
|---|---|
| QA/test engineer | Bằng chứng, điều kiện tái hiện, phạm vi test và failure classification |
| Developer/component owner | Phân tích nguyên nhân, tác động kỹ thuật và phương án sửa |
| Product owner/business owner | Tác động nghiệp vụ, người dùng và deadline |
| Engineering/release lead | Priority, nguồn lực, release blocker và kế hoạch triển khai |
| Security/data owner | Đánh giá sự cố bảo mật, dữ liệu và yêu cầu escalation |
| Incident commander/operations | Điều phối khi lỗi đang gây ảnh hưởng production |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ. Điều quan trọng là quyết định severity và priority có rationale, owner và người có quyền chấp nhận risk. Không để người báo lỗi phải tự chịu trách nhiệm đơn phương cho mọi quyết định nghiệp vụ.

## 20. Ghi nhận rationale cho severity và priority

Không chỉ lưu S2/P1. Cần ghi vì sao defect nhận mức đó.

Ví dụ rationale:

~~~text
Severity: S2 - High
Rationale:
- Luồng tạo đơn hàng không thể hoàn tất với một nhóm customer đã xác minh.
- Không có workaround an toàn cho nhóm này.
- Dữ liệu hiện có không bị mất.

Priority: P1 - Urgent
Rationale:
- Đang ảnh hưởng production.
- Bản phát hành hotfix đã được lên lịch.
- Cần fix và regression test trước khi triển khai hotfix.

Owner: Order service team
Review trigger: exposure scope changes or workaround becomes available
~~~

Rationale giúp người khác hiểu quyết định và đánh giá lại khi có thông tin mới. Nếu severity hoặc priority thay đổi, ghi giá trị cũ, giá trị mới, người thay đổi, thời điểm và lý do.

## 21. Ví dụ phân loại theo các tổ hợp

| Tình huống | Severity tham khảo | Priority tham khảo | Lý do |
|---|---|---|---|
| Production ghi sai số dư tài khoản | S1 | P0 | Tác động dữ liệu nghiêm trọng và đang hiện hữu |
| Tính năng nguy hiểm đang tắt, chưa release, containment đã xác minh | S1 | P2 có điều kiện | Hậu quả vẫn nghiêm trọng nhưng phơi nhiễm hiện tại được kiểm soát; cần approval và deadline |
| Trang campaign sai chính tả trước sự kiện ra mắt | S4 | P1 | Tác động nhỏ nhưng deadline rất gần |
| Báo cáo nội bộ có bộ lọc phụ sai, có workaround | S3 | P2 | Tác động giới hạn, công việc vẫn tiếp tục |
| CI test harness làm fail giả toàn bộ pipeline trước release | S2 trong domain test infrastructure | P1 | Chặn khả năng xác minh và tiến độ phát hành |
| Lỗi hiển thị hiếm trên browser không còn được hỗ trợ | S4 | P3 | Phạm vi ngoài support policy, không có deadline gần |

Các mức chỉ là ví dụ. Nếu lỗi có thể ảnh hưởng an toàn, bảo mật, dữ liệu hoặc nghĩa vụ pháp lý, áp dụng quy trình escalation tương ứng trước khi dùng ma trận thông thường.

## 22. Xử lý defect trùng lặp

Nhiều test có thể phát hiện cùng một root cause. Trước khi tạo defect mới, tìm ticket hiện có theo component, symptom, stack trace, request ID và failure signature.

Khi xác định duplicate:

- Liên kết test/run mới với defect gốc.
- Giữ artifact của từng lần phát hiện.
- Ghi nhận phạm vi và tần suất mới.
- Đánh giá lại severity nếu impact scope tăng.
- Đánh giá lại priority nếu số người dùng, release hoặc deadline thay đổi.

Không đóng mất bằng chứng của defect duplicate. Một defect gốc có thể có nhiều symptom và nhiều test case liên quan.

## 23. Severity và priority thay đổi theo thời gian

Severity thường ổn định khi hiểu biết về tác động không đổi, nhưng có thể thay đổi khi điều tra phát hiện phạm vi lớn hơn hoặc nhỏ hơn. Priority có thể thay đổi thường xuyên hơn do release, exposure, workaround, deadline hoặc nguồn lực thay đổi.

Ví dụ:

- Ban đầu lỗi chỉ ảnh hưởng một tenant test; điều tra cho thấy nhiều tenant production bị ảnh hưởng: severity tăng.
- Feature flag đã tắt và không có release bật tính năng trước khi fix: priority có thể giảm theo quyết định được duyệt.
- Workaround thất bại hoặc lỗi bắt đầu ảnh hưởng production: priority tăng.
- Release đã hoàn tất và một lỗi giao diện không còn xuất hiện trong luồng đang dùng: priority có thể giảm.
- Fix gây regression nghiêm trọng: mở lại defect, cập nhật evidence và đánh giá cả hai trường.

Mọi thay đổi cần audit trail. Không sửa giá trị cũ mà không giữ lịch sử.

## 24. Liên kết severity/priority với regression testing

Sau khi defect được sửa, regression test cần xác minh hành vi lỗi đã được khắc phục và các luồng liên quan không bị ảnh hưởng.

Phạm vi regression có thể dựa trên:

- Severity và phạm vi tác động của defect.
- Component, API, data model hoặc dependency thay đổi.
- Root cause và đường code liên quan.
- Các test từng phát hiện defect.
- Các luồng có cùng invariant hoặc contract.
- Rủi ro side effect và backward compatibility.

Defect severity cao thường cần bằng chứng regression rộng hơn, nhưng priority sửa lỗi không tự quyết định phạm vi regression. Một lỗi priority thấp vẫn có thể cần test đầy đủ trước khi phát hành fix. Ghi test nào đã chạy, môi trường, revision và kết quả.

## 25. Xử lý flaky test và lỗi không ổn định

Một test lúc pass lúc fail không nên được phân loại severity/priority chỉ bằng một lần thất bại. Cần xác định lỗi nằm ở sản phẩm, test code, fixture, môi trường hay runner.

Ghi nhận:

- Attempt history và first failure.
- Seed, worker, concurrency và resource namespace.
- Failure category và thời điểm.
- Tỷ lệ tái hiện trong điều kiện tương đương.
- Có side effect hoặc data corruption không.
- Test có đang chặn release hoặc làm mất tín hiệu regression không.

Nếu flaky test làm CI không đáng tin cậy, severity trong domain test infrastructure có thể ở mức cao và priority có thể P1 vì nó chặn phát hiện lỗi. Nếu test chỉ hiếm khi fail trong một môi trường phụ, priority có thể thấp hơn nhưng vẫn cần owner và theo dõi. Không dùng retry để xóa dấu vết lần đầu.

## 26. Phân biệt defect triage với incident response

Defect triage thường quản lý sai lệch đã được ghi nhận và lên kế hoạch sửa. Incident response điều phối xử lý một sự cố đang gây ảnh hưởng hoặc có nguy cơ tức thời.

Một defect P0 có thể kích hoạt incident response, nhưng hai quy trình có mục đích khác nhau:

- Incident response tập trung giảm tác động, khôi phục dịch vụ, truyền thông và điều phối.
- Defect management tập trung root cause, fix, regression test và ngăn tái diễn.
- Sau incident, defect có thể được tạo hoặc liên kết với incident record.
- Severity/priority của defect không thay thế incident severity hoặc incident priority nếu tổ chức dùng hệ phân loại riêng.

Khi lỗi đang ảnh hưởng production, không chờ hoàn tất defect form mới bắt đầu mitigation. Ghi thông tin tối thiểu, kích hoạt quy trình incident phù hợp rồi bổ sung evidence sau.

## 27. Metrics theo dõi chất lượng triage

Một số chỉ số hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Time to triage | Thời gian từ lúc tạo defect đến khi có severity/priority và owner |
| Defect aging by severity | Tuổi defect theo mức tác động |
| SLA breach by priority | Số defect trễ thời hạn xử lý theo priority |
| Reopen rate | Tỷ lệ defect mở lại sau khi đóng |
| Priority change rate | Tần suất priority thay đổi |
| Severity change rate | Tần suất severity thay đổi sau điều tra |
| Duplicate rate | Tỷ lệ defect trùng |
| Regression escape rate | Lỗi đã sửa nhưng tái xuất hiện |
| Untriaged defect count | Defect chưa được phân loại hoặc chưa có owner |

Phân tích xu hướng theo component, release và team. Không dùng số lượng defect P0/P1 làm thước đo năng suất cá nhân; điều đó có thể khuyến khích hạ mức hoặc tránh ghi nhận lỗi.

## 28. Cấu trúc defect record

Một defect record nên giữ cả dữ liệu kỹ thuật và quyết định triage:

~~~yaml
defect:
  id: DEF-4821
  title: Retry tạo đơn hàng trùng
  domain: product
  component: order-service
  detected_by: TC-ORDER-014
  run_id: RUN-18420
  commit_sha: 8f31a2c

classification:
  severity: S1
  severity_rationale: "Có thể tạo giao dịch trùng và sai trạng thái đơn"
  priority: P0
  priority_rationale: "Đang ảnh hưởng production"
  release_blocker: true
  confidence: high

impact:
  affected_scope: "Một nhóm request retry sau timeout"
  data_integrity: at_risk
  workaround: "Tạm ngừng retry tự động cho operation này"

ownership:
  owner_team: order-service
  next_action: "Kiểm tra idempotency transaction boundary"
  review_at: "2026-12-11T12:00:00Z"

evidence:
  - "RUN-18420/TC-ORDER-014/attempt-01/test-report.xml"
  - "RUN-18420/TC-ORDER-014/attempt-01/application.log"
~~~

Đây là cấu trúc minh họa. Tên field, mức severity/priority và trạng thái dữ liệu phải theo schema của defect tracker. Không lưu secret, token hoặc dữ liệu cá nhân trong record.

## 29. Quy tắc giao tiếp khi triage

Khi trao đổi về severity và priority:

- Dùng mô tả tác động và điều kiện cụ thể.
- Nêu bằng chứng hỗ trợ mức đánh giá.
- Phân biệt sự kiện đã quan sát với giả thuyết.
- Ghi phần chưa biết và kế hoạch xác minh.
- Trình bày workaround cùng giới hạn.
- Nêu rõ ai quyết định và khi nào review lại.
- Nếu bất đồng, ghi hai quan điểm và dữ liệu cần thu thập để giải quyết.

Không dùng severity để gây áp lực cho team khác hoặc dùng priority thấp để phủ nhận tác động. Mục tiêu là thống nhất hành động phù hợp với rủi ro và thời điểm.

## 30. Những lỗi thường gặp

**Gộp severity và priority:** một trường không thể thể hiện cả tác động và thời điểm xử lý. Lưu hai thuộc tính riêng.

**Mặc định severity cao thì luôn P0:** bỏ qua exposure, containment và release context. Đánh giá priority bằng bối cảnh hiện tại và approval.

**Hạ severity vì lỗi hiếm:** bỏ qua hậu quả nếu lỗi xảy ra. Tách impact khỏi likelihood.

**Đặt priority thấp vì fix khó:** trì hoãn mà không giảm rủi ro. Xem xét mitigation, rollback hoặc containment.

**Dùng priority để thay release blocker:** mất tiêu chí phát hành. Lưu release_blocker và waiver riêng.

**Đánh giá chỉ từ exception type:** thiếu bối cảnh nghiệp vụ. Xác minh test, dữ liệu và phạm vi ảnh hưởng.

**Không ghi rationale:** người khác không thể hiểu hoặc review quyết định. Lưu lý do và evidence.

**Không đánh giá lại khi exposure thay đổi:** priority hoặc severity trở nên lỗi thời. Đặt trigger và lịch review.

**Gộp lỗi test infrastructure với product defect:** làm sai báo cáo chất lượng sản phẩm. Ghi impact domain rõ ràng.

**Retry che flaky test:** mất failure đầu và sai xu hướng. Giữ attempt history và regression evidence.

**Đóng duplicate mà không liên kết:** mất dấu vết phát hiện mới. Liên kết execution và artifact vào defect gốc.

## 31. Checklist phân loại severity và priority

**Khi tiếp nhận defect**

- [ ] Ghi test ID, run ID, commit/build và environment.
- [ ] Lưu steps to reproduce, expected và actual result.
- [ ] Thu thập log, trace, screenshot và artifact đã redact.
- [ ] Kiểm tra duplicate và defect liên quan.
- [ ] Xác định domain: product, test, environment hoặc infrastructure.

**Khi đánh giá severity**

- [ ] Xác định tác động nghiệp vụ và kỹ thuật.
- [ ] Kiểm tra tính toàn vẹn dữ liệu, bảo mật và availability.
- [ ] Đánh giá phạm vi tenant, user, region và luồng.
- [ ] Xác minh workaround/containment và giới hạn.
- [ ] Tách impact khỏi frequency/likelihood.
- [ ] Ghi severity rationale và confidence.

**Khi đánh giá priority**

- [ ] Xác định exposure hiện tại.
- [ ] Kiểm tra deadline, release và cam kết.
- [ ] Xác định blocker và công việc phụ thuộc.
- [ ] Đánh giá workaround và khả năng mitigation.
- [ ] Chỉ định owner, next action và thời hạn.
- [ ] Ghi priority rationale và decision owner.

**Trong quá trình xử lý**

- [ ] Reassess khi có evidence hoặc exposure mới.
- [ ] Giữ audit trail khi severity/priority thay đổi.
- [ ] Liên kết fix với regression tests.
- [ ] Giữ lịch sử retry và artifact của từng attempt.
- [ ] Xác minh điều kiện đóng defect và cập nhật residual risk.

## 32. Nguyên tắc vận hành

Phân biệt severity với priority khi phân loại lỗi cần tuân thủ các nguyên tắc sau:

1. **Severity đo tác động:** đánh giá hậu quả khi điều kiện lỗi xảy ra.
2. **Priority quyết định thời điểm:** sắp xếp xử lý theo exposure, deadline, release và nguồn lực.
3. **Hai trường độc lập:** không tự động suy ra trường này từ trường kia.
4. **Dựa trên bằng chứng:** ghi test, revision, environment, reproduction và impact scope.
5. **Tách impact khỏi likelihood:** lỗi hiếm vẫn có thể có severity cao.
6. **Workaround phải được xác minh:** chỉ giảm urgency khi containment thực sự có hiệu lực.
7. **Release blocker là quyết định riêng:** ghi rõ waiver và người có thẩm quyền.
8. **Phân biệt domain:** lỗi sản phẩm, test infrastructure và môi trường có tác động khác nhau.
9. **Cập nhật có lịch sử:** mọi thay đổi severity/priority cần rationale và audit trail.
10. **Nối với regression:** fix phải có test xác minh và bằng chứng đóng defect.

Khi severity mô tả đúng hậu quả và priority phản ánh đúng thời điểm cần hành động, nhóm có thể ưu tiên defect một cách nhất quán mà vẫn giữ nguyên mức độ rủi ro thực tế. Quyết định triage trở nên minh bạch, có thể xem lại khi điều kiện thay đổi và liên kết được với bằng chứng từ từng lần kiểm thử.
