# Đầu ra gồm kết quả, bằng chứng, lỗi và quyết định tiếp theo

Một đợt kiểm thử chỉ có giá trị vận hành khi người đọc có thể trả lời được sáu câu hỏi: đã kiểm thử phần nào, trên phiên bản và môi trường nào, kết quả từng trường hợp ra sao, bằng chứng nằm ở đâu, lỗi hoặc rủi ro nào còn tồn tại, và cần quyết định hay hành động gì tiếp theo. Một dòng “test pass” không đủ để trả lời những câu hỏi đó.

Đầu ra kiểm thử cần kết nối kết quả thực thi với bằng chứng, defect và quyết định. Mối liên kết này giúp nhóm phát triển tái hiện lỗi, nhóm kiểm thử đánh giá lại sau khi sửa, người phụ trách phát hành hiểu mức độ rủi ro, và nhóm vận hành truy vết được điều gì đã xảy ra trong một pipeline cụ thể.

## 1. Mục tiêu và nguyên tắc của đầu ra kiểm thử

Đầu ra của một lần chạy kiểm thử thường gồm báo cáo tổng hợp, kết quả chi tiết theo test case, các tệp bằng chứng, danh sách defect hoặc vấn đề cần theo dõi, phân tích nguyên nhân và quyết định tiếp theo. Các phần này có thể nằm trong một hệ thống quản lý kiểm thử hoặc nhiều công cụ khác nhau, nhưng phải liên kết được với nhau bằng mã định danh ổn định.

Một đầu ra có thể sử dụng được cần đáp ứng các nguyên tắc sau:

- **Đầy đủ:** thể hiện phạm vi dự kiến, phạm vi đã thực thi, kết quả, trường hợp bị chặn, trường hợp chưa chạy và các ngoại lệ.
- **Có thể truy vết:** mỗi kết quả liên kết được với test case, yêu cầu hoặc rủi ro tương ứng, lần chạy, build và bằng chứng.
- **Có thể tái lập:** lưu đủ thông tin về mã nguồn, môi trường, dữ liệu, cấu hình và cách thực thi để nhóm khác có thể điều tra hoặc chạy lại.
- **Trung thực:** giữ lại lần chạy thất bại và các lần retry; không biến một kết quả không ổn định thành PASS chỉ vì lần chạy sau thành công.
- **Có thể hành động:** lỗi có người phụ trách, mức độ ảnh hưởng, trạng thái và bước xử lý tiếp theo; quyết định có điều kiện và người chịu trách nhiệm rõ ràng.

Cần tách biệt ba khái niệm. **Kết quả thực thi** mô tả điều gì đã xảy ra với test case. **Đánh giá chất lượng** diễn giải kết quả đó trong bối cảnh phạm vi và tiêu chí thoát. **Quyết định** xác định nhóm có thể tiếp tục, cần chấp nhận rủi ro, phải sửa lỗi hay cần chạy lại. Ba khái niệm liên quan với nhau nhưng không thể thay thế cho nhau.

## 2. Cấu trúc của một bộ đầu ra

| Thành phần | Nội dung cần có | Câu hỏi được trả lời |
|---|---|---|
| Thông tin lần chạy | Run ID, thời gian, build, commit, môi trường, bộ test và cấu hình | Lần chạy nào đã tạo ra kết quả này? |
| Báo cáo tổng hợp | Số lượng dự kiến, đã chạy, PASS, FAIL, FLAKY, BLOCKED, NOT RUN và INCONCLUSIVE | Phạm vi đã được thực thi đến đâu? |
| Kết quả chi tiết | Trạng thái từng test case, thời lượng, lần thử, thông báo lỗi | Trường hợp nào thành công hoặc thất bại? |
| Bằng chứng | Log, ảnh, video, trace, dữ liệu đầu vào và đầu ra liên quan | Có dữ liệu nào chứng minh kết quả? |
| Defect và vấn đề | Mã lỗi, mức độ, mức ưu tiên, nguyên nhân sơ bộ, người phụ trách | Điều gì cần được sửa hoặc điều tra? |
| Phân tích và quyết định | Đánh giá tiêu chí thoát, rủi ro còn lại, GO/NO-GO hoặc trạng thái tương ứng | Có thể chuyển sang bước tiếp theo không? |
| Hành động tiếp theo | Việc cần làm, người phụ trách, hạn hoàn thành, điều kiện đóng | Ai sẽ làm gì sau lần chạy này? |

Báo cáo tổng hợp giúp người ra quyết định nắm tình hình nhanh. Kết quả chi tiết và bằng chứng phục vụ điều tra. Danh sách defect và hành động bảo đảm vấn đề không biến mất sau khi báo cáo được phát hành. Không nên chỉ lưu một ảnh chụp màn hình của dashboard vì ảnh đó thường không chứa đủ dữ liệu để truy vết từng trường hợp.

## 3. Ghi lại bối cảnh thực thi để tái lập

Kết quả kiểm thử chỉ có ý nghĩa khi biết nó được tạo ra trong điều kiện nào. Mỗi lần chạy nên có một Run ID duy nhất và ghi lại ít nhất các thông tin sau:

| Nhóm thông tin | Trường nên lưu |
|---|---|
| Nhận diện | Run ID, tên suite, phiên bản test suite, người hoặc pipeline khởi chạy |
| Mã nguồn | Build number, commit SHA, nhánh, phiên bản ứng dụng hoặc gói triển khai |
| Môi trường | Tên môi trường, phiên bản dịch vụ phụ thuộc, hệ điều hành, runtime, trình duyệt hoặc thiết bị |
| Dữ liệu | Dataset hoặc fixture version, mã dữ liệu kiểm thử, trạng thái làm sạch dữ liệu |
| Cấu hình | File cấu hình hoặc phiên bản cấu hình, feature flag, biến môi trường không nhạy cảm |
| Cách chạy | Lệnh hoặc job, runner, số worker, chế độ song song, timeout, retry policy |
| Thời gian | Thời điểm bắt đầu và kết thúc, múi giờ, thời lượng |
| Tính ngẫu nhiên | Random seed hoặc thông tin đầu vào sinh ngẫu nhiên nếu có |

Không ghi mật khẩu, token, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào báo cáo và log. Nếu cần tham chiếu cấu hình nhạy cảm, hãy lưu tên hoặc phiên bản của secret trong hệ thống quản lý bí mật thay vì lưu giá trị của nó.

Các thông tin này đặc biệt quan trọng khi so sánh kết quả giữa hai lần chạy. Nếu build giống nhau nhưng dữ liệu, feature flag hoặc phiên bản dịch vụ phụ thuộc khác nhau, không thể kết luận rằng hai lần chạy được thực hiện trong cùng điều kiện.

## 4. Phân loại kết quả và tổng hợp số liệu

Mỗi test case cần có một trạng thái cuối cùng rõ ràng. Có thể sử dụng bộ trạng thái sau, miễn là nhóm thống nhất định nghĩa và áp dụng nhất quán:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| PASS | Các bước thực thi hoàn tất và kết quả thực tế đáp ứng tiêu chí mong đợi | Lưu bằng chứng và ghi nhận lần chạy thành công |
| FAIL | Kết quả thực tế không đáp ứng tiêu chí mong đợi | Thu thập bằng chứng, phân loại nguyên nhân và tạo hoặc liên kết defect |
| BLOCKED | Không thể thực thi hoặc kết luận vì điều kiện tiên quyết không sẵn sàng | Ghi rõ điều kiện bị thiếu và người cần xử lý |
| NOT RUN | Nằm trong phạm vi dự kiến nhưng chưa được thực thi | Ghi lý do, ví dụ giới hạn thời gian hoặc bị loại khỏi lịch chạy |
| FLAKY | Kết quả không ổn định giữa các lần thử trong điều kiện được cho là tương đương | Giữ lịch sử từng lần thử và mở điều tra độ ổn định |
| INCONCLUSIVE | Đã thực thi nhưng dữ liệu hoặc bằng chứng chưa đủ để kết luận PASS hay FAIL | Bổ sung bằng chứng hoặc thiết kế lại bước kiểm thử |

BLOCKED và NOT RUN không phải là PASS. Chúng cũng không tự động chứng minh sản phẩm có lỗi. Báo cáo phải giữ riêng hai trạng thái này để người đọc thấy phần phạm vi chưa được kiểm chứng.

Nếu hệ thống cho phép retry, cần lưu từng attempt cùng thời điểm, runner, log và kết quả. Ví dụ, lần đầu FAIL nhưng lần thứ hai PASS thì kết quả cuối không nên bị ghi đè thành PASS một cách âm thầm. Trường hợp đó cần được đánh dấu FLAKY hoặc một trạng thái tương đương theo quy ước của nhóm, đồng thời giữ lại cả hai attempt để điều tra.

### 4.1. Các chỉ số cơ bản

Giả sử mỗi test case trong phạm vi có đúng một trạng thái tổng hợp cuối cùng:

- **Tổng dự kiến:** tất cả test case thuộc phạm vi của lần chạy, kể cả trường hợp chưa chạy hoặc bị chặn.
- **Đã thực thi:** PASS + FAIL + FLAKY + INCONCLUSIVE.
- **Độ bao phủ thực thi:** số test case đã thực thi chia cho tổng số test case dự kiến.
- **Tỷ lệ PASS:** số PASS chia cho số đã thực thi.
- **Tỷ lệ FAIL:** số FAIL chia cho số đã thực thi.
- **Tỷ lệ FLAKY:** số FLAKY chia cho số đã thực thi.
- **Tỷ lệ BLOCKED:** số BLOCKED chia cho tổng số test case dự kiến.

Khi mẫu số bằng 0, ghi N/A thay vì hiển thị 0%. Mỗi báo cáo cần ghi rõ cách tính và phạm vi áp dụng. Nếu nhóm dùng một công thức khác, phải công bố công thức đó để tránh so sánh sai giữa các dashboard.

Tỷ lệ PASS cao không đủ để kết luận đợt kiểm thử thành công. Một test case quan trọng bị FAIL có thể khiến phát hành không đạt tiêu chí, dù phần lớn test case khác đều PASS. Tương tự, độ bao phủ thấp hoặc nhiều trường hợp BLOCKED có thể làm giảm độ tin cậy của kết quả.

## 5. Thu thập và quản lý bằng chứng

Bằng chứng là dữ liệu hỗ trợ xác minh một kết quả hoặc tái hiện một vấn đề. Tùy loại kiểm thử, bằng chứng có thể gồm:

- Log của test runner, ứng dụng, dịch vụ và pipeline.
- Ảnh chụp màn hình hoặc video ghi lại hành vi giao diện.
- Trace, stack trace, thông tin request/response và mã tương quan giữa các dịch vụ.
- Dữ liệu đầu vào, dữ liệu đầu ra, fixture hoặc trạng thái dữ liệu liên quan.
- Báo cáo hiệu năng, metric, profile hoặc kết quả kiểm tra tài nguyên.
- Kết quả truy vấn hoặc snapshot trạng thái hệ thống tại thời điểm kiểm thử, khi được phép lưu trữ.

Một tệp bằng chứng chỉ hữu ích khi người khác biết nó thuộc lần chạy và test case nào. Mỗi bằng chứng nên có các thuộc tính:

| Thuộc tính | Mục đích |
|---|---|
| Evidence ID | Định danh duy nhất để tham chiếu trong báo cáo và defect |
| Run ID | Liên kết với lần chạy tạo ra bằng chứng |
| Test case ID và attempt | Xác định trường hợp và lần thử tương ứng |
| Loại bằng chứng | Log, screenshot, trace, video, dữ liệu hoặc báo cáo |
| Thời điểm | Xác định thời gian thu thập và đối chiếu với log hệ thống |
| Nguồn | Runner, dịch vụ, pipeline hoặc công cụ tạo tệp |
| Đường dẫn hoặc URL | Vị trí truy cập có phân quyền |
| Mô tả ngắn | Giải thích bằng chứng chứng minh điều gì |

Nên tổ chức bằng chứng theo Run ID, test case ID và attempt. Ví dụ:

~~~text
RUN-2026-0412/
  summary/
    execution-report.html
  TC-ORDER-014/
    attempt-1/
      runner.log
      request-response.json
      trace.zip
    attempt-2/
      runner.log
  TC-USER-008/
    attempt-1/
      screenshot.png
~~~

Tên thư mục chỉ là ví dụ; điều quan trọng là quy ước phải ổn định và được áp dụng tự động nếu có thể. Báo cáo nên chứa liên kết trực tiếp đến bằng chứng thay vì yêu cầu người đọc tự tìm trong thư mục lớn.

Trước khi kết thúc lần chạy, cần kiểm tra rằng tệp tồn tại, mở được, không bị cắt cụt và có quyền truy cập phù hợp. Với log hoặc tệp lớn, cần giữ phần thô ở kho lưu trữ và trích dẫn đoạn liên quan trong defect. Không chỉnh sửa bằng chứng gốc theo cách làm mất dấu nguồn; nếu cần che dữ liệu nhạy cảm, lưu bản đã xử lý theo quy trình và giữ khả năng truy vết đến nguồn được bảo vệ.

## 6. Ghi nhận, phân tích và quản lý defect

Không phải mọi FAIL đều là defect của sản phẩm. Nguyên nhân có thể đến từ mã ứng dụng, test script, môi trường, dữ liệu, dịch vụ phụ thuộc, cấu hình hoặc giới hạn thời gian. Phân loại đúng trước khi chuyển giao giúp giảm việc mở lỗi sai nhóm và tránh lãng phí thời gian điều tra.

Khi một test case FAIL, thực hiện lần lượt:

1. Xác nhận test case, phiên bản ứng dụng, dữ liệu và điều kiện tiên quyết đúng với kế hoạch.
2. Kiểm tra log và bằng chứng để xác định bước đầu tiên có sai lệch.
3. Thử tái hiện trong cùng điều kiện hoặc môi trường tương đương.
4. So sánh với kết quả của build hoặc lần chạy trước để xác định thay đổi liên quan.
5. Phân loại nguyên nhân sơ bộ: sản phẩm, test script, môi trường, dữ liệu, cấu hình, dịch vụ phụ thuộc hoặc timing/concurrency.
6. Tạo defect mới hoặc liên kết với defect đã tồn tại; tránh tạo nhiều lỗi trùng cho cùng một nguyên nhân.
7. Ghi lại phần chưa chắc chắn để người nhận tiếp tục điều tra, thay vì khẳng định nguyên nhân khi chưa có bằng chứng.

Một defect có chất lượng nên có:

- Mã defect và tiêu đề mô tả hiện tượng.
- Mức độ ảnh hưởng (severity) và mức ưu tiên xử lý (priority).
- Điều kiện tiên quyết, môi trường, build và dữ liệu liên quan.
- Các bước tái hiện ngắn gọn, có thể thực hiện lại.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất tái hiện hoặc thông tin về tính không ổn định.
- Test case ID, Run ID, attempt và Evidence ID.
- Phạm vi ảnh hưởng, rủi ro và cách khắc phục tạm thời nếu có.
- Người phụ trách, trạng thái và bước tiếp theo.

**Severity** mô tả mức độ nghiêm trọng của tác động lên sản phẩm hoặc người dùng. **Priority** thể hiện thứ tự cần xử lý theo kế hoạch và bối cảnh phát hành. Một lỗi có severity cao thường cần ưu tiên cao, nhưng hai khái niệm vẫn cần được ghi riêng. Ví dụ, lỗi ảnh hưởng nghiêm trọng đến một luồng ít được sử dụng có thể có severity cao; nhóm phát hành vẫn phải xem xét phạm vi người dùng, khả năng giảm thiểu và cam kết vận hành khi quyết định thứ tự xử lý.

Vòng đời defect thường đi qua các trạng thái như New, Triaged, Assigned, In Progress, Fixed, Ready for Retest, Verified và Closed. Nếu kiểm thử lại vẫn thất bại, chuyển về trạng thái phù hợp như Reopened và đính kèm bằng chứng mới. Chỉ đóng defect khi đã xác minh bản sửa trên build xác định, kết quả đáp ứng tiêu chí và các kiểm thử hồi quy liên quan không phát hiện tác động phụ.

## 7. Xử lý kiểm thử không ổn định (flaky test)

Flaky test là test case cho kết quả khác nhau giữa các lần chạy trong điều kiện được cho là tương đương, mà không có thay đổi có chủ đích giải thích sự khác biệt. Nguyên nhân phổ biến gồm phụ thuộc vào thời gian, race condition, dữ liệu dùng chung, thứ tự chạy, dịch vụ bên ngoài, tài nguyên runner hoặc thao tác chờ không phù hợp.

Một retry thành công chỉ cung cấp thêm dữ liệu chẩn đoán; nó không chứng minh test đã ổn định. Khi phát hiện flaky test:

1. Lưu toàn bộ attempt, bao gồm lần thất bại đầu tiên và lần retry.
2. Ghi nhận build, runner, thời điểm, dữ liệu, cấu hình và mức độ song song.
3. So sánh log và trace giữa các attempt để tìm điểm khác nhau.
4. Kiểm tra tính cô lập dữ liệu, điều kiện đồng bộ, timeout và phụ thuộc bên ngoài.
5. Tạo defect bảo trì test suite hoặc vấn đề hạ tầng, chỉ liên kết defect sản phẩm khi có bằng chứng phù hợp.
6. Giao chủ sở hữu và thời hạn xử lý; theo dõi tần suất tái diễn.

Nếu phải quarantine một flaky test để pipeline tiếp tục, cần ghi rõ lý do, người phê duyệt, phạm vi ảnh hưởng, cách kiểm soát rủi ro và thời hạn xem xét lại. Test bị quarantine phải tiếp tục được theo dõi trong báo cáo để không làm mất tín hiệu chất lượng. Không nên retry vô hạn hoặc tự động bỏ qua lỗi cho đến khi pipeline xanh, vì cách đó che khuất tình trạng thực tế của test suite.

Có thể theo dõi tỷ lệ flaky theo test case, suite, runner và khoảng thời gian. Xu hướng tăng thường là dấu hiệu cần điều tra dữ liệu dùng chung, tài nguyên CI hoặc thay đổi trong test framework. Khi sửa xong, chạy lặp lại trong điều kiện đại diện và xác nhận kết quả ổn định trước khi bỏ quarantine.

## 8. Đưa ra quyết định sau kiểm thử

Quyết định phải dựa trên tiêu chí thoát đã thống nhất trước khi chạy, mức độ quan trọng của các luồng, chất lượng bằng chứng và rủi ro còn lại. Không nên quyết định chỉ dựa vào màu xanh hoặc tỷ lệ PASS trên dashboard.

Một bộ quyết định thường dùng:

| Quyết định | Điều kiện điển hình | Hành động |
|---|---|---|
| GO | Phạm vi bắt buộc đã được kiểm tra; tiêu chí thoát đạt; không còn lỗi chặn phát hành; bằng chứng đầy đủ | Chuyển sang bước tiếp theo theo quy trình |
| GO WITH RISK | Không có điều kiện NO-GO; còn rủi ro đã được mô tả, đánh giá và người có thẩm quyền chấp nhận | Ghi người chấp nhận, biện pháp giảm thiểu và hạn xử lý |
| NO-GO | Có lỗi nghiêm trọng, luồng bắt buộc thất bại hoặc tiêu chí thoát không đạt | Dừng phát hành hoặc quay lại bước sửa lỗi |
| BLOCKED | Không thể thực thi đủ do môi trường, dữ liệu, quyền truy cập hoặc phụ thuộc chưa sẵn sàng | Giao xử lý điều kiện bị chặn rồi lên lịch chạy lại |
| INCONCLUSIVE | Bằng chứng mâu thuẫn, phạm vi quá thiếu hoặc không đủ cơ sở đánh giá | Bổ sung kiểm thử hoặc bằng chứng trước khi quyết định |

Ví dụ về tiêu chí thoát có thể gồm: tất cả test case bắt buộc đã thực thi; các luồng nghiệp vụ quan trọng đạt; không còn defect ở mức nghiêm trọng bị mở; các lỗi mức thấp còn lại có phương án xử lý; tỷ lệ flaky nằm trong ngưỡng nhóm đã thống nhất; và bằng chứng của các trường hợp thất bại có thể truy cập. Ngưỡng cụ thể phải xuất phát từ chính sách chất lượng của dự án, không tự đặt sau khi đã thấy kết quả.

Mỗi quyết định cần ghi người đưa ra hoặc phê duyệt, thời điểm, phiên bản được đánh giá, căn cứ, rủi ro được chấp nhận và điều kiện cần hoàn thành trước mốc tiếp theo. Nếu quyết định thay đổi sau khi có bản sửa hoặc dữ liệu mới, hãy tạo một bản ghi quyết định mới và liên kết với lần chạy mới; không âm thầm sửa lịch sử của quyết định cũ.

## 9. Quy trình tạo đầu ra từ đầu đến cuối

### Trước khi chạy

- Chốt phạm vi, bộ test, phiên bản test suite và tiêu chí thoát.
- Xác nhận build, môi trường, dữ liệu, cấu hình và dịch vụ phụ thuộc.
- Kiểm tra runner, quyền truy cập, dung lượng lưu trữ và đồng bộ thời gian.
- Tạo Run ID; ghi lại thông tin nền để có thể tái lập.
- Xác định nơi lưu báo cáo, log và bằng chứng; kiểm tra quyền đọc.

### Trong khi chạy

- Ghi nhận trạng thái của từng test case và thời lượng thực thi.
- Thu thập log, trace, ảnh hoặc dữ liệu liên quan tại thời điểm phát sinh.
- Giữ lại lịch sử từng attempt nếu có retry.
- Ghi rõ trường hợp BLOCKED, NOT RUN hoặc INCONCLUSIVE cùng lý do.
- Phân loại và chuyển giao lỗi theo quy trình; không kết luận nguyên nhân khi dữ liệu chưa đủ.

### Sau khi chạy

- Đối chiếu số lượng test case dự kiến với tổng trạng thái cuối cùng; kiểm tra số liệu không bị thiếu hoặc đếm trùng.
- Kiểm tra các liên kết bằng chứng, Run ID, test case ID và defect ID.
- Tổng hợp kết quả, độ bao phủ, tỷ lệ PASS/FAIL/FLAKY và phần chưa được kiểm chứng.
- Đánh giá tiêu chí thoát và ghi quyết định cùng người chịu trách nhiệm.
- Tạo danh sách hành động tiếp theo có chủ sở hữu và thời hạn.
- Lưu báo cáo và bằng chứng theo chính sách lưu trữ của dự án.

## 10. Tích hợp đầu ra vào CI/CD

Trong CI/CD, mỗi pipeline run nên tạo ra một bộ kết quả có thể truy cập từ chính job hoặc build đã chạy. Có thể dùng định dạng kết quả tiêu chuẩn như JUnit XML để công cụ CI đọc trạng thái test case, kết hợp với báo cáo HTML, log và artifact riêng cho bằng chứng. Dù dùng công cụ nào, cần giữ liên kết từ pipeline run đến test case, attempt, defect và artifact.

Một pipeline có thể chia cổng kiểm soát theo mức độ rủi ro:

- **Smoke test:** xác nhận hệ thống khởi động và các luồng tối thiểu hoạt động trước khi chạy bộ kiểm thử lớn.
- **Test bắt buộc:** kiểm tra các luồng quan trọng và điều kiện chặn phát hành.
- **Regression test:** đánh giá các chức năng hiện có có bị ảnh hưởng bởi thay đổi mới hay không.
- **Kiểm thử chuyên sâu:** chạy các kiểm tra mở rộng như hiệu năng, tương thích hoặc độ bền theo lịch và theo mức rủi ro.

Quy tắc pipeline cần chỉ rõ trạng thái nào làm job thất bại, trạng thái nào làm job bị chặn và cách xử lý test bị quarantine. Ví dụ, FAIL ở test bắt buộc có thể làm pipeline dừng; BLOCKED do môi trường nên tạo tín hiệu cần xử lý hạ tầng; FLAKY phải được ghi nhận và chuyển đến quy trình điều tra. Việc retry chỉ nên có giới hạn và mục đích rõ ràng.

Artifact cần có chính sách lưu trữ phù hợp. Bằng chứng của lần chạy thất bại hoặc lần chạy dùng để quyết định phát hành thường cần được giữ lâu hơn log tạm thời. Nếu artifact hết hạn, báo cáo nên thể hiện trạng thái lưu trữ và đường dẫn thay thế theo quy định. Điều này giúp nhóm vẫn truy vết được kết quả khi cần điều tra sự cố sau phát hành.

## 11. Mẫu báo cáo một lần chạy kiểm thử

Có thể dùng mẫu dưới đây làm điểm khởi đầu. Điều chỉnh các trường theo loại kiểm thử và công cụ của dự án, nhưng cần giữ các liên kết định danh.

~~~markdown
# Báo cáo kiểm thử

## 1. Thông tin lần chạy
- Run ID:
- Test suite / phiên bản:
- Build / commit:
- Môi trường:
- Dataset / cấu hình:
- Pipeline hoặc người khởi chạy:
- Thời gian bắt đầu / kết thúc:

## 2. Phạm vi
- Phạm vi dự kiến:
- Phạm vi loại trừ và lý do:
- Tiêu chí thoát:

## 3. Tổng hợp kết quả
- Tổng dự kiến:
- PASS:
- FAIL:
- FLAKY:
- BLOCKED:
- NOT RUN:
- INCONCLUSIVE:
- Độ bao phủ thực thi:
- Tỷ lệ PASS:

## 4. Kết quả cần chú ý
| Test case | Trạng thái | Attempt | Evidence ID | Defect ID | Ghi chú |
|---|---|---|---|---|---|

## 5. Defect và rủi ro
| Defect ID | Severity | Priority | Trạng thái | Chủ sở hữu | Rủi ro |
|---|---|---|---|---|---|

## 6. Bằng chứng
| Evidence ID | Test case / attempt | Loại | Liên kết | Mô tả |
|---|---|---|---|---|

## 7. Quyết định
- Quyết định: GO / GO WITH RISK / NO-GO / BLOCKED / INCONCLUSIVE
- Căn cứ:
- Rủi ro được chấp nhận:
- Người phê duyệt:
- Thời điểm:

## 8. Hành động tiếp theo
| Công việc | Chủ sở hữu | Hạn hoàn thành | Điều kiện hoàn tất |
|---|---|---|---|
~~~

Báo cáo phải được lưu cùng hoặc liên kết đến dữ liệu chi tiết. Các trường không áp dụng nên ghi N/A kèm lý do khi cần, thay vì để trống khiến người đọc không biết dữ liệu bị thiếu hay không liên quan.

## 12. Ví dụ đọc và diễn giải kết quả

Giả sử một bộ regression có 120 test case. Sau lần chạy, báo cáo ghi nhận:

| Trạng thái | Số lượng |
|---|---:|
| PASS | 111 |
| FAIL | 2 |
| FLAKY | 1 |
| INCONCLUSIVE | 2 |
| BLOCKED | 3 |
| NOT RUN | 1 |
| **Tổng dự kiến** | **120** |

Có 116 test case đã thực thi. Độ bao phủ thực thi là 116/120, xấp xỉ 96,7%. Tỷ lệ PASS là 111/116, xấp xỉ 95,7%. Ba test case BLOCKED và một test case NOT RUN cho thấy vẫn còn bốn trường hợp chưa được kiểm chứng đầy đủ.

Một trong hai test case FAIL thuộc luồng nghiệp vụ bắt buộc và có bằng chứng cho thấy phản hồi thực tế khác với hợp đồng API đã xác định. Nhóm tạo defect, liên kết log request/response và trace với Run ID, đồng thời xác nhận lỗi có thể tái hiện trên cùng build. Dù tỷ lệ PASS vượt 95%, quyết định phù hợp vẫn là NO-GO nếu tiêu chí thoát yêu cầu luồng bắt buộc phải đạt.

Hành động tiếp theo cần cụ thể: nhóm phát triển điều tra defect đã liên kết; nhóm kiểm thử giữ lại bộ dữ liệu và bước tái hiện; chủ sở hữu môi trường xử lý ba trường hợp BLOCKED; người phụ trách test suite điều tra test FLAKY. Sau khi có bản sửa và điều kiện môi trường sẵn sàng, chạy lại test liên quan cùng regression cần thiết, tạo Run ID mới và đưa ra quyết định dựa trên bằng chứng mới. Lần chạy cũ vẫn được giữ để truy vết lịch sử.

Ví dụ này cho thấy báo cáo tốt không chỉ trả lời “bao nhiêu test đã pass”. Nó giải thích phần nào đã được kiểm chứng, phần nào chưa, lỗi nào ảnh hưởng đến quyết định và ai cần hành động tiếp theo.

## 13. Kiểm tra chất lượng trước khi phát hành báo cáo

Trước khi đánh dấu một lần chạy là hoàn tất, người vận hành nên xác nhận:

- [ ] Run ID, build, commit, môi trường, dữ liệu và cấu hình được ghi đủ.
- [ ] Tổng số trạng thái khớp với phạm vi dự kiến; trường hợp loại trừ có lý do.
- [ ] PASS, FAIL, FLAKY, BLOCKED, NOT RUN và INCONCLUSIVE được phân biệt nhất quán.
- [ ] Mọi FAIL quan trọng đều có bằng chứng và defect hoặc ghi chú điều tra tương ứng.
- [ ] Lịch sử retry được giữ lại; không ghi đè thất bại ban đầu.
- [ ] Liên kết bằng chứng mở được và người nhận có quyền truy cập.
- [ ] Defect có mức độ, người phụ trách và bước tiếp theo.
- [ ] Tiêu chí thoát được đánh giá; quyết định có căn cứ và người chịu trách nhiệm.
- [ ] Rủi ro được chấp nhận có biện pháp giảm thiểu và thời hạn xem xét.
- [ ] Các hành động sau kiểm thử có chủ sở hữu và hạn hoàn thành.

Đầu ra kiểm thử hoàn chỉnh tạo thành một chuỗi có thể truy vết: **yêu cầu hoặc rủi ro → test case → lần thực thi → bằng chứng → defect hoặc kết quả → kiểm thử lại và hồi quy → quyết định**. Khi chuỗi này được duy trì nhất quán qua các lần chạy và trong CI/CD, nhóm có thể tái lập kết quả, xử lý lỗi có căn cứ, theo dõi độ ổn định của test suite và đưa ra quyết định phát hành dựa trên dữ liệu.

