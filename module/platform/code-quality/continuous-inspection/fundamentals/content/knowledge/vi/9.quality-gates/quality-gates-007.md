# Xử lý trạng thái đang chờ, đạt, không đạt và lỗi phân tích

Trong quy trình đánh giá chất lượng mã liên tục, quality gate giúp nhóm quyết định một thay đổi có đáp ứng các điều kiện chất lượng đã thống nhất hay không. Sau khi scanner gửi dữ liệu, nền tảng có thể cần thời gian để tiếp nhận báo cáo, phân tích mã, tổng hợp chỉ số và đánh giá các điều kiện. Vì vậy, trạng thái của một lần phân tích có thể thay đổi theo thời gian: đang chờ xử lý (pending), đạt (passed), không đạt (failed) hoặc gặp lỗi phân tích (analysis error).

Hiểu đúng các trạng thái này rất quan trọng khi tích hợp quality gate vào commit, pull request (PR) và CI. Nếu xem pending như passed, thay đổi có thể được hợp nhất trước khi có kết quả cuối. Nếu xem analysis error như failed, nhóm có thể sửa mã trong khi nguyên nhân thực sự nằm ở scanner, báo cáo hoặc hạ tầng. Ngược lại, bỏ qua lỗi phân tích có thể khiến một PR được chấp nhận khi các kiểm tra bắt buộc chưa hoàn tất.

## 1. Quality gate đánh giá điều gì?

**Quality gate (cổng chất lượng)** là tập hợp các điều kiện được cấu hình để đánh giá kết quả phân tích của một dự án hoặc thay đổi. Gate thường kiểm tra một số chỉ số và nhóm phát hiện, chẳng hạn:

- Không có bug hoặc vulnerability mới vượt mức độ cho phép.
- Coverage trên mã mới đạt ngưỡng đã thống nhất.
- Duplication trên mã mới không vượt giới hạn.
- Complexity hoặc các chỉ số maintainability nằm trong phạm vi chấp nhận.
- Không còn finding nghiêm trọng mới theo rule set của dự án.
- Các báo cáo bắt buộc đã được cung cấp và xử lý thành công, nếu nền tảng hỗ trợ điều kiện này.

Quality gate đánh giá dữ liệu mà hệ thống đã nhận và xử lý theo cấu hình tại thời điểm phân tích. Gate không tự chứng minh toàn bộ chương trình không có lỗi. Kết quả phụ thuộc vào quality profile, phiên bản analyzer, phạm vi mã, baseline, dữ liệu kiểm thử và các điều kiện được chọn.

### Quality profile và quality gate có vai trò khác nhau

- **Quality profile** xác định những rule nào được áp dụng khi phân tích mã.
- **Quality gate** xác định kết quả phân tích phải đáp ứng những điều kiện nào.

Ví dụ, profile có thể bật rule phát hiện lỗi tiềm ẩn và code smell. Gate có thể yêu cầu không có vulnerability mới ở mức nghiêm trọng, coverage trên mã mới đạt ngưỡng của dự án và duplication trên mã mới nằm dưới giới hạn. Thay đổi profile có thể làm số finding thay đổi; thay đổi gate có thể làm quyết định đạt/không đạt thay đổi dù dữ liệu phân tích không đổi.

## 2. Vòng đời trạng thái của một lần phân tích

Một lần phân tích thường đi qua các bước: CI khởi chạy scanner, scanner chuẩn bị metadata và gửi báo cáo, nền tảng tiếp nhận dữ liệu, analyzer hoặc dịch vụ xử lý hoàn tất công việc, sau đó quality gate được tính và trạng thái được trả về CI/PR.

```mermaid
flowchart TD
    A[CI khởi chạy scanner] --> B[Scanner gửi báo cáo và metadata]
    B --> C[Phân tích được tiếp nhận]
    C --> D[Pending: đang xử lý]
    D --> E{Đã xử lý xong?}
    E -- Chưa --> D
    E -- Có --> F{Đánh giá quality gate}
    F -- Tất cả điều kiện đạt --> G[Passed]
    F -- Có điều kiện không đạt --> H[Failed]
    C --> I[Lỗi tiếp nhận hoặc phân tích]
    I --> J[Analysis error]
    G --> K[Trả trạng thái về CI/PR]
    H --> K
    J --> L[Điều tra và khởi chạy lại khi cần]
```

Tên gọi và cách chuyển trạng thái có thể khác giữa các nền tảng. Có công cụ dùng `in progress`, `queued`, `success`, `failure`, `canceled` hoặc trạng thái riêng cho bước upload và bước tính gate. Khi tích hợp, cần đọc định nghĩa trạng thái của sản phẩm đang sử dụng và ánh xạ chúng vào chính sách CI của dự án.

Điều quan trọng là phân biệt **trạng thái xử lý phân tích** với **kết quả đánh giá quality gate**. Một phân tích có thể đang pending trước khi gate được tính. Khi gate đã được tính, kết quả passed hoặc failed phản ánh điều kiện chất lượng. Analysis error biểu thị hệ thống không thể hoàn tất hoặc không thể đưa ra kết luận đáng tin cậy.

## 3. Trạng thái pending (đang chờ xử lý)

**Pending** cho biết yêu cầu phân tích đã được gửi hoặc tiếp nhận nhưng kết quả cuối cùng chưa sẵn sàng. Hệ thống có thể đang xếp hàng, xử lý báo cáo, chạy analyzer, nhập coverage hoặc tính toán các chỉ số.

Pending thường xuất hiện khi:

- Scanner đã gửi báo cáo nhưng nền tảng đang xử lý bất đồng bộ.
- Dịch vụ phân tích đang có hàng đợi do nhiều dự án chạy cùng lúc.
- Báo cáo test, coverage hoặc dữ liệu từ công cụ khác đang được tiếp nhận.
- Nền tảng đang liên kết kết quả với đúng branch, PR hoặc commit.
- Quality gate chưa được tính vì các bước phân tích chưa hoàn tất.

### Cách xử lý pending

1. Xác nhận scanner đã gửi thành công và có mã hoặc định danh của lần phân tích.
2. Kiểm tra trạng thái công việc ở nền tảng bằng API, webhook, giao diện hoặc cơ chế chờ do sản phẩm hỗ trợ.
3. Chờ tới khi có kết quả cuối cùng, trong giới hạn timeout của pipeline.
4. Nếu quá thời gian chờ, kiểm tra hàng đợi, trạng thái máy chủ và log liên quan; không tự chuyển pending thành passed.
5. Đảm bảo kết quả thuộc đúng commit đang được kiểm tra.

Pending không có nghĩa mã đang đạt hoặc không đạt. Trong khi trạng thái này còn tồn tại, PR chưa có bằng chứng quality gate cuối cùng. Với branch protection, nên cấu hình required status check để chỉ hoàn tất khi kiểm tra đã có kết quả theo chính sách dự án.

## 4. Trạng thái passed (đạt)

**Passed** cho biết nền tảng đã hoàn tất các bước cần thiết và tất cả điều kiện quality gate được cấu hình đều đạt đối với lần phân tích đó.

Ví dụ, gate có thể đặt các điều kiện minh họa sau:

| Điều kiện | Ngưỡng minh họa | Kết quả |
|---|---:|---:|
| Vulnerability mới mức nghiêm trọng cao | 0 | 0 |
| Coverage trên mã mới | Tối thiểu 80% | 86% |
| Duplication trên mã mới | Tối đa 3% | 1,7% |
| Bug mới mức blocker | 0 | 0 |

Với các dữ liệu minh họa trên, quality gate đạt vì mọi điều kiện đều được đáp ứng.

### Passed có ý nghĩa trong phạm vi nào?

Passed chỉ áp dụng cho:

- Project và branch được phân tích.
- Commit hoặc revision cụ thể.
- Quality profile, analyzer version và quality gate đang có hiệu lực.
- Baseline và phạm vi mã mới được sử dụng.
- Các báo cáo đầu vào mà hệ thống đã tiếp nhận thành công.

Passed không có nghĩa toàn bộ codebase không còn nợ kỹ thuật, mọi chức năng đều đúng hoặc không có rủi ro nào khác. Một gate có thể chỉ kiểm tra mã mới và không đánh giá toàn bộ finding cũ. Một số loại kiểm thử hoặc review thủ công cũng có thể nằm ngoài gate.

### Hành động khi passed

- Xác nhận trạng thái thuộc đúng HEAD commit của PR.
- Kiểm tra các required checks khác như build, test và review đã hoàn tất.
- Cho phép quy trình hợp nhất tiếp tục theo branch protection và chính sách dự án.
- Lưu kết quả cùng revision và cấu hình để có thể truy vết.

Không nên tái sử dụng trạng thái passed của commit trước sau khi PR có commit mới. Mỗi revision mới cần có kết quả tương ứng hoặc cơ chế nền tảng xác nhận rõ kết quả hiện tại vẫn còn hiệu lực.

## 5. Trạng thái failed (không đạt)

**Failed** cho biết phân tích đã hoàn tất, quality gate đã được đánh giá và ít nhất một điều kiện cấu hình không được đáp ứng.

Ví dụ:

| Điều kiện | Ngưỡng | Kết quả | Đánh giá |
|---|---:|---:|---|
| Vulnerability mới nghiêm trọng | 0 | 1 | Không đạt |
| Coverage trên mã mới | Tối thiểu 80% | 76% | Không đạt |
| Duplication trên mã mới | Tối đa 3% | 1,5% | Đạt |

Chỉ cần một điều kiện bắt buộc không đạt, gate tổng thể có thể chuyển sang failed theo logic cấu hình.

### Cách xử lý failed

1. Mở chi tiết quality gate để xác định điều kiện nào thất bại.
2. Kiểm tra metric, finding, phạm vi mã mới và baseline tương ứng.
3. Xác định vấn đề phát sinh từ thay đổi hiện tại hay đã tồn tại trước đó.
4. Giao owner xử lý: sửa bug/vulnerability, bổ sung test, giảm duplication hoặc cải thiện cấu trúc mã khi phù hợp.
5. Chạy lại các kiểm tra liên quan và đẩy revision mới.
6. Xác nhận quality gate được tính lại trên đúng revision mới và đã chuyển sang trạng thái cuối.

Failed là kết quả chất lượng, không nhất thiết là lỗi kỹ thuật của pipeline. Scanner có thể chạy thành công, báo cáo được nhập đầy đủ và analyzer hoàn tất, nhưng mã vẫn không đáp ứng điều kiện gate. Trong trường hợp này, cần xử lý finding hoặc metric vi phạm.

### Không nên sửa gate để che giấu lỗi

Không nên hạ ngưỡng, tắt rule hoặc thay baseline chỉ để làm một PR chuyển sang passed. Nếu điều kiện gate không còn phù hợp, cần có đề xuất thay đổi, bằng chứng, người phê duyệt và đánh giá ảnh hưởng tới các dự án khác. Với finding thật, hướng xử lý ưu tiên là sửa nguyên nhân và xác minh lại.

## 6. Trạng thái analysis error (lỗi phân tích)

**Analysis error** cho biết hệ thống không thể hoàn tất phân tích hoặc không thể tạo ra kết quả quality gate đáng tin cậy. Trạng thái này khác với failed: failed là phân tích hoàn tất nhưng mã không đạt điều kiện; analysis error là quy trình phân tích gặp lỗi kỹ thuật hoặc thiếu dữ liệu cần thiết.

Nguyên nhân thường gặp:

- Scanner không thể kết nối tới máy chủ phân tích hoặc bị từ chối xác thực.
- Token hết hạn, thiếu quyền hoặc project key không hợp lệ.
- Phiên bản scanner, analyzer, plugin hoặc schema báo cáo không tương thích.
- Build không tạo được bytecode hoặc metadata cần thiết cho analyzer.
- Đường dẫn source, test hoặc coverage report sai; báo cáo thiếu, hỏng hoặc không đọc được.
- Báo cáo gắn với commit khác hoặc metadata branch/PR không hợp lệ.
- Dịch vụ phân tích gặp lỗi nội bộ, hết tài nguyên hoặc xử lý vượt timeout.
- Quá trình tiếp nhận hoặc tính quality gate thất bại.

### Phân biệt analysis error với failed

| Tiêu chí | Failed | Analysis error |
|---|---|---|
| Phân tích | Đã hoàn tất | Không hoàn tất hoặc kết quả không đáng tin cậy |
| Quality gate | Đã được tính | Có thể chưa được tính hoặc không thể xác nhận |
| Nguyên nhân | Một hay nhiều điều kiện chất lượng không đạt | Lỗi scanner, cấu hình, báo cáo, kết nối hoặc dịch vụ |
| Bằng chứng chính | Điều kiện gate thất bại và metric/finding liên quan | Log lỗi, trạng thái job, báo cáo đầu vào và lỗi xử lý |
| Hành động | Sửa mã hoặc kiểm thử theo điều kiện vi phạm | Khắc phục lỗi kỹ thuật rồi chạy lại phân tích |

Một số nền tảng có thể biểu diễn lỗi scanner ở trạng thái job riêng thay vì gọi là analysis error. Vì vậy, cần xem trạng thái cụ thể ở từng lớp: CI job, scanner, ingestion, server-side analysis và quality gate.

### Quy trình điều tra analysis error

1. **Xác định giai đoạn lỗi:** build, test, scanner khởi chạy, upload, tiếp nhận báo cáo, phân tích phía máy chủ hay tính gate.
2. **Đọc log:** tìm mã lỗi, thời điểm, project key, analysis ID hoặc correlation ID. Không đưa token và dữ liệu nhạy cảm vào log chia sẻ.
3. **Kiểm tra kết nối và quyền:** xác nhận endpoint, chứng thực, quyền project và trạng thái dịch vụ.
4. **Kiểm tra đầu vào:** xác nhận source path, test report, coverage report, bytecode và metadata đều tồn tại, đúng định dạng và thuộc cùng revision.
5. **Kiểm tra phiên bản:** so sánh scanner, analyzer, plugin và schema với phiên bản được hỗ trợ.
6. **Khắc phục và chạy lại:** sửa cấu hình hoặc môi trường, sau đó chạy phân tích mới trên đúng commit.
7. **Xác minh kết quả:** chờ trạng thái cuối cùng và xác nhận gate được tính thành công.

Không nên sửa mã ứng dụng chỉ để xử lý lỗi upload, lỗi xác thực hoặc thiếu artifact. Cũng không nên đánh dấu passed khi không có bằng chứng rằng phân tích đã hoàn tất.

## 7. Bảng quyết định hành động theo trạng thái

| Trạng thái | Ý nghĩa | PR/CI nên làm gì? | Việc tiếp theo |
|---|---|---|---|
| Pending | Phân tích đang được xử lý | Giữ trạng thái chờ, chưa cho qua required check | Chờ kết quả hoặc điều tra nếu timeout |
| Passed | Tất cả điều kiện gate được cấu hình đều đạt | Cho phép tiếp tục nếu các required checks khác cũng đạt | Lưu kết quả theo revision |
| Failed | Phân tích xong nhưng có điều kiện gate không đạt | Đánh dấu required check thất bại | Sửa finding/metric và chạy lại |
| Analysis error | Không thể hoàn tất hoặc xác nhận kết quả phân tích | Đánh dấu kiểm tra chưa thành công theo chính sách CI | Điều tra hạ tầng, cấu hình hoặc báo cáo rồi chạy lại |

Trong một số sản phẩm, trạng thái `canceled`, `skipped`, `not computed` hoặc `no analysis` có thể xuất hiện. Nhóm cần quy định cách xử lý riêng. Ví dụ, job bị hủy không phải passed; kiểm tra bị bỏ qua cũng không nên tự động được coi là đạt nếu đó là required check.

## 8. Tích hợp trạng thái quality gate vào CI và pull request

Scanner thường gửi dữ liệu tới nền tảng và có thể kết thúc trước khi phân tích phía máy chủ hoàn tất. Vì vậy, pipeline cần một bước nhận trạng thái cuối cùng bằng webhook, API hoặc cơ chế chờ chính thức của công cụ.

Luồng tham khảo:

```mermaid
sequenceDiagram
    participant Dev as Lập trình viên
    participant CI as CI Pipeline
    participant Scan as Scanner
    participant Platform as Nền tảng chất lượng
    participant PR as Pull Request
    Dev->>CI: Push commit mới
    CI->>CI: Build, test và tạo coverage report
    CI->>Scan: Chạy phân tích với commit SHA
    Scan->>Platform: Gửi báo cáo và metadata
    Platform-->>Scan: Xác nhận đã tiếp nhận / analysis ID
    Scan-->>CI: Trả thông tin theo dõi
    CI->>Platform: Chờ hoặc truy vấn trạng thái gate
    Platform-->>CI: Pending, sau đó Passed / Failed / Error
    CI->>PR: Cập nhật required status check
    PR-->>Dev: Hiển thị kết quả và liên kết báo cáo
```

### Nguyên tắc tích hợp

- **Gắn với commit SHA:** build, test, scanner và báo cáo phải thuộc cùng revision.
- **Chờ trạng thái cuối:** không kết thúc job thành công ngay sau khi scanner upload nếu quality gate được tính bất đồng bộ.
- **Có timeout hợp lý:** nếu vượt giới hạn, báo rõ trạng thái timeout hoặc chưa có kết quả; không tự chuyển sang passed.
- **Ánh xạ trạng thái rõ ràng:** pending tiếp tục chờ; passed thành công; failed thất bại theo gate; analysis error thất bại hoặc cần retry theo chính sách.
- **Chống kết quả cũ:** khi PR có commit mới, kết quả của commit cũ không được dùng thay cho kết quả của HEAD mới.
- **Giữ log truy vết:** lưu analysis ID, project, commit, thời gian và liên kết tới báo cáo.
- **Bảo vệ nhánh:** cấu hình quality gate là required status check nếu chính sách yêu cầu trước khi hợp nhất.

### Pseudocode xử lý trạng thái

Đoạn mã sau mô tả logic tổng quát; API, tên trường và mã trạng thái thực tế phụ thuộc nền tảng:

```text
analysis = submit_analysis(project, commit_sha, reports)

while not analysis.is_terminal():
    if elapsed_time() > configured_timeout:
        mark_ci_failed("Quality analysis timed out")
        stop

    analysis = get_analysis_status(analysis.id)

if analysis.status == "PASSED":
    mark_quality_gate_success()
else if analysis.status == "FAILED":
    publish_gate_conditions()
    mark_quality_gate_failed()
else if analysis.status == "ERROR":
    publish_diagnostic_link()
    mark_analysis_error()
else:
    mark_unresolved_status_as_not_passed()
```

Trong triển khai thật, nên dùng webhook hoặc cơ chế chờ được hỗ trợ thay vì truy vấn quá dày. Nếu phải polling, đặt khoảng chờ, timeout và retry có giới hạn để không tạo tải không cần thiết cho nền tảng.

## 9. Ví dụ xử lý một pull request

Giả sử một PR bổ sung chức năng tạo báo cáo. Pipeline build và test thành công, scanner upload báo cáo thành công, nhưng nền tảng đang xử lý.

**Tình huống 1: Pending rồi passed.** CI giữ required check ở trạng thái chờ. Khi nền tảng hoàn tất và mọi điều kiện gate đạt, CI cập nhật trạng thái thành thành công. PR có thể tiếp tục khi các kiểm tra khác cũng đạt.

**Tình huống 2: Pending rồi failed.** Phân tích hoàn tất nhưng coverage trên mã mới thấp hơn ngưỡng hoặc có vulnerability mới. CI đánh dấu gate không đạt và đính kèm liên kết tới điều kiện vi phạm. Tác giả bổ sung kiểm thử hoặc sửa lỗ hổng, đẩy commit mới và chờ kết quả mới.

**Tình huống 3: Scanner upload xong nhưng analysis error.** Nền tảng không đọc được coverage report vì đường dẫn sai hoặc schema không tương thích. CI đánh dấu bước phân tích chưa thành công và cung cấp log chẩn đoán. Tác giả hoặc người quản trị pipeline sửa đường dẫn/phiên bản, sau đó chạy lại phân tích. Không cần thay đổi logic nghiệp vụ nếu mã không phải nguyên nhân.

**Tình huống 4: Kết quả passed thuộc commit cũ.** Sau khi gate đạt, tác giả tiếp tục push một commit sửa typo hoặc cập nhật mã. Kết quả cũ không còn đại diện cho HEAD mới. CI cần chạy hoặc xác nhận phân tích mới trên revision mới trước khi branch protection cho phép hợp nhất.

## 10. Xử lý timeout, retry và sự cố tạm thời

Phân tích bất đồng bộ có thể chậm do tải hệ thống hoặc lỗi kết nối. Nhóm cần phân biệt timeout của CI với trạng thái cuối của nền tảng.

- **CI timeout nhưng phân tích vẫn chạy:** kiểm tra analysis ID và trạng thái trên nền tảng trước khi khởi chạy một phân tích trùng lặp.
- **Upload thất bại:** xác minh kết nối và quyền; chỉ gửi lại khi biết cơ chế tiếp nhận có hỗ trợ retry an toàn hoặc idempotency.
- **Server quá tải:** kiểm tra thông báo dịch vụ, hàng đợi và hướng dẫn vận hành; dùng retry có giới hạn với backoff nếu được hỗ trợ.
- **Báo cáo thiếu:** chạy lại job tạo artifact, kiểm tra đường dẫn và đảm bảo artifact được truyền giữa các job.
- **Gate không được cập nhật về PR:** kiểm tra webhook, quyền tích hợp, trạng thái check và commit SHA được liên kết.

Retry không nên che giấu lỗi cấu hình cố định. Ví dụ, token hết hạn hoặc project key sai sẽ không được giải quyết bằng cách gửi lại liên tục. Cần khắc phục nguyên nhân trước khi retry.

## 11. Chính sách khi quality gate không có kết quả

Mỗi tổ chức cần quy định rõ cách xử lý khi trạng thái chưa có kết quả hoặc phân tích gặp lỗi. Đối với kiểm tra bắt buộc trước khi hợp nhất, chính sách an toàn thường là giữ PR ở trạng thái chưa đủ điều kiện cho tới khi có kết quả xác thực.

Một số nguyên tắc quản trị:

- Không coi pending, canceled, skipped hoặc analysis error là passed.
- Không cho phép merge khi required quality check chưa hoàn tất, trừ ngoại lệ được phê duyệt theo chính sách.
- Phân biệt lỗi chất lượng mã với lỗi hạ tầng để giao đúng nhóm xử lý.
- Nếu cho phép fail-open trong tình huống khẩn cấp, phải có người có thẩm quyền phê duyệt, lý do, phạm vi, thời hạn và kế hoạch chạy bù kiểm tra.
- Với hệ thống quan trọng hoặc xử lý dữ liệu nhạy cảm, cân nhắc fail-closed đối với kiểm tra bảo mật bắt buộc.
- Theo dõi các lần fail-open và thời gian kiểm tra bù để tránh ngoại lệ trở thành cách vận hành thường xuyên.

Fail-open và fail-closed là lựa chọn chính sách, không phải thuộc tính mặc định của mọi công cụ. Cần cân bằng tính liên tục của phát triển với mức rủi ro khi thiếu bằng chứng chất lượng.

## 12. Checklist vận hành quality gate

- [ ] Quality gate có điều kiện rõ ràng, ngưỡng và phạm vi mã mới được thống nhất.
- [ ] Quality profile và quality gate được quản lý riêng, có phiên bản và chủ sở hữu.
- [ ] Scanner gửi báo cáo thành công và gắn với đúng project, branch, PR và commit SHA.
- [ ] Pipeline chờ trạng thái cuối khi nền tảng xử lý bất đồng bộ.
- [ ] Pending không được hiểu là passed.
- [ ] Passed chỉ được chấp nhận khi tất cả điều kiện bắt buộc đã được đánh giá.
- [ ] Failed hiển thị điều kiện và metric/finding cụ thể để tác giả xử lý.
- [ ] Analysis error được phân biệt với failed và có thông tin chẩn đoán.
- [ ] Báo cáo test/coverage bắt buộc được xác minh; dữ liệu thiếu không bị âm thầm xem là đạt.
- [ ] Timeout, retry và webhook/polling có giới hạn và có thể truy vết.
- [ ] Kết quả cũ không được dùng thay cho kết quả của HEAD commit mới.
- [ ] Branch protection yêu cầu quality check theo chính sách dự án.
- [ ] Ngoại lệ fail-open có phê duyệt, thời hạn và kế hoạch kiểm tra bù.

## Kết luận

Pending cho biết phân tích chưa hoàn tất; passed cho biết mọi điều kiện quality gate đã cấu hình đều đạt trên revision được kiểm tra; failed cho biết phân tích hoàn tất nhưng có ít nhất một điều kiện chất lượng không đạt; analysis error cho biết hệ thống không thể hoàn tất hoặc xác nhận kết quả do lỗi kỹ thuật hay thiếu dữ liệu. Khi CI phân biệt rõ bốn trạng thái, chờ kết quả cuối, gắn kết quả với đúng commit và xử lý lỗi theo nguyên nhân, quality gate trở thành một kiểm soát đáng tin cậy trong quy trình commit, PR và CI.
