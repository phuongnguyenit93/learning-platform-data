# Lộ trình từ một lần chạy đáng tin cậy đến bộ kiểm thử được duy trì lâu dài

Một bộ kiểm thử chỉ tạo ra giá trị khi nhóm có thể tin vào kết quả, giải thích được vì sao một kiểm thử thất bại và tái tạo được lần chạy khi cần. Vì vậy, vận hành kiểm thử không kết thúc ở thao tác bấm nút Run. Công việc bao gồm chuẩn bị môi trường, dữ liệu và cấu hình; thực thi có kiểm soát; lưu bằng chứng; phân tích kết quả; quản lý defect; chọn kiểm thử hồi quy; xử lý flaky test; và duy trì test suite trong CI/CD.

Lộ trình trong bài bắt đầu từ một lần chạy đơn lẻ có thể tái lập, sau đó mở rộng thành quy trình lặp lại được và cuối cùng là một bộ kiểm thử có người chịu trách nhiệm, có chỉ số sức khỏe và được bảo trì thường xuyên.

## 1. Một lần chạy đáng tin cậy cần đáp ứng điều gì?

Một lần chạy đáng tin cậy có ba thuộc tính:

- **Có thể tái lập:** cùng phiên bản mã nguồn, cấu hình, dữ liệu và điều kiện môi trường thì nhóm có thể chạy lại theo cùng quy trình và hiểu được những khác biệt phát sinh.
- **Có thể truy vết:** mỗi kết quả gắn với một lần chạy cụ thể, một phiên bản sản phẩm, môi trường, cấu hình, bộ dữ liệu và các bằng chứng tương ứng.
- **Có thể chẩn đoán:** khi kết quả không như mong đợi, log và bằng chứng đủ để xác định khu vực cần điều tra, thay vì chỉ ghi nhận chung chung rằng “test failed”.

Ba thuộc tính này liên kết với nhau. Nếu không khóa được phiên bản dữ liệu hoặc cấu hình, việc chạy lại có thể tạo ra kết quả khác. Nếu không lưu mã build và định danh lần chạy, nhóm khó biết kết quả nào thuộc về bản phát hành nào. Nếu chỉ lưu trạng thái Pass/Fail mà không có log, bước tiếp theo vẫn phải đoán nguyên nhân.

Cũng cần phân biệt **kết quả kiểm thử** với **trạng thái vận hành**. Một kiểm thử Pass nghĩa là các bước và điều kiện kiểm tra đã hoàn tất, kết quả thực tế đáp ứng tiêu chí chấp nhận. Một lần chạy bị gián đoạn do môi trường không sẵn sàng không nên được ghi nhận là Pass; nó có thể là Blocked hoặc Infrastructure Error tùy quy ước của nhóm. Một kiểm thử bị bỏ qua có chủ đích phải có lý do và người hoặc quy trình cho phép.

Các trạng thái nên được định nghĩa thống nhất trong nhóm:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| Passed | Kiểm thử thực thi đầy đủ và đáp ứng tiêu chí chấp nhận. |
| Failed | Kiểm thử thực thi được nhưng kết quả thực tế không đáp ứng tiêu chí. Cần điều tra xem đây là defect sản phẩm hay lỗi của kiểm thử. |
| Blocked | Không thể bắt đầu hoặc hoàn tất do một điều kiện phụ thuộc chưa đáp ứng. |
| Skipped | Được chủ động bỏ qua theo quy tắc đã định, có lý do và phạm vi rõ ràng. |
| Aborted | Lần chạy bị dừng giữa chừng; cần ghi nhận tác nhân và phần chưa thực thi. |

Tên trạng thái có thể khác nhau giữa các công cụ, nhưng ý nghĩa phải nhất quán để báo cáo không đánh đồng lỗi sản phẩm với sự cố vận hành.

## 2. Chuẩn bị một lần chạy có thể tái lập

### 2.1. Xác định mục tiêu và phạm vi

Trước khi chuẩn bị máy chạy, hãy trả lời:

1. Đang xác minh thay đổi nào, bản build nào hoặc rủi ro nào?
2. Thành phần, luồng nghiệp vụ và tích hợp nào nằm trong phạm vi?
3. Những kiểm thử nào phải chạy, kiểm thử nào có thể bỏ qua?
4. Điều kiện nào được xem là đạt, không đạt hoặc bị chặn?
5. Ai chịu trách nhiệm khởi chạy, theo dõi và xử lý kết quả?

Phạm vi càng rõ thì việc chọn test case và phân tích tác động càng chính xác. Ví dụ, một thay đổi ở bước tính phí giao hàng có thể cần kiểm tra quy tắc tính phí, tổng tiền đơn hàng, API tạo đơn và các luồng thanh toán liên quan. Chỉ chạy kiểm thử giao diện của màn hình giỏ hàng có thể bỏ sót ảnh hưởng ở phía dịch vụ.

Mỗi test case cần có mục đích, điều kiện tiên quyết, dữ liệu đầu vào, các bước thực hiện và kết quả mong đợi. Kết quả mong đợi phải quan sát hoặc đo được. Câu “hệ thống hoạt động đúng” không đủ cụ thể; câu “tổng tiền trả về bằng tổng tiền hàng cộng phí giao hàng và thuế theo quy tắc đã cấu hình” có thể được kiểm chứng.

### 2.2. Ghi nhận baseline

Một lần chạy cần được gắn với baseline có thể nhận diện. Tối thiểu nên lưu:

| Nhóm thông tin | Giá trị cần ghi nhận |
|---|---|
| Sản phẩm | Tên dịch vụ hoặc thành phần, phiên bản, commit hoặc mã build. |
| Bộ kiểm thử | Phiên bản test suite, nhánh mã nguồn, bộ lọc hoặc tag đã chọn. |
| Môi trường | Môi trường chạy, phiên bản runtime, hệ điều hành hoặc image, vùng triển khai nếu có ảnh hưởng. |
| Cấu hình | Phiên bản cấu hình, feature flag, endpoint và các tham số có liên quan. |
| Dữ liệu | Phiên bản fixture, mã seed, trạng thái dữ liệu ban đầu và cách dọn dữ liệu. |
| Thực thi | Lệnh hoặc pipeline, người hoặc service khởi chạy, thời điểm, runner và định danh lần chạy. |

Không đưa mật khẩu, token, khóa riêng hoặc dữ liệu cá nhân nhạy cảm vào manifest, log hay ảnh chụp. Hãy lưu tham chiếu đến secret trong hệ thống quản lý bí mật và chỉ ghi tên hoặc phiên bản tham chiếu cần thiết.

Nếu một thông tin có thể làm thay đổi kết quả mà không được ghi nhận, nhóm sẽ khó giải thích vì sao hai lần chạy khác nhau. Baseline không cần chứa mọi chi tiết của hạ tầng; nó cần chứa đủ thông tin để nhận diện những yếu tố có ảnh hưởng đến kết quả.

### 2.3. Kiểm tra độ sẵn sàng của môi trường

Môi trường kiểm thử cần được kiểm tra trước khi chạy test suite. Một bước preflight thường xác minh:

- Phiên bản ứng dụng hoặc build đúng với mục tiêu.
- Các dịch vụ phụ thuộc đã sẵn sàng và có thể truy cập.
- Database, queue, cache hoặc storage ở trạng thái phù hợp.
- Tài khoản và quyền truy cập dành cho kiểm thử còn hiệu lực.
- Feature flag và cấu hình khớp với kịch bản.
- Runner còn đủ tài nguyên, dung lượng và quyền ghi artifact.
- Đồng hồ hệ thống, múi giờ và thiết lập locale không tạo ra sai lệch ngoài dự kiến.

Health check chỉ cho biết một dịch vụ có phản hồi; nó không luôn chứng minh dịch vụ đã sẵn sàng cho nghiệp vụ. Nếu test cần tạo đơn hàng, chẳng hạn, nên kiểm tra cả khả năng ghi dữ liệu và trạng thái các dịch vụ tham gia vào luồng tạo đơn.

Khi preflight thất bại, ghi nhận điều kiện chưa đáp ứng và dừng ở trạng thái phù hợp. Không tiếp tục chạy hàng loạt rồi phân loại mọi lỗi dây chuyền thành defect sản phẩm.

### 2.4. Chuẩn bị và quản lý dữ liệu

Dữ liệu kiểm thử thường là nguồn gây sai khác khó phát hiện. Một quy trình dữ liệu tốt cần quy định:

- **Nguồn dữ liệu:** fixture được quản lý trong repository, dữ liệu seed, snapshot đã làm sạch hoặc dữ liệu tổng hợp.
- **Phiên bản:** xác định bộ dữ liệu hoặc schema mà test case yêu cầu.
- **Tính cô lập:** mỗi lần chạy có namespace, tenant hoặc tập bản ghi riêng khi có thể.
- **Tính lặp lại:** có thể khởi tạo lại trạng thái ban đầu bằng seed hoặc migration được kiểm soát.
- **Dọn dẹp:** xác định dữ liệu nào được xóa, giữ lại hoặc lưu để điều tra.
- **Bảo vệ dữ liệu:** dùng dữ liệu giả lập hoặc đã ẩn danh; hạn chế quyền truy cập và thời gian lưu.

Không để test case phụ thuộc vào dữ liệu do một lần chạy trước tạo ra nếu mối phụ thuộc đó không được khai báo. Với kiểm thử song song, tránh dùng chung một bản ghi có thể bị nhiều test cập nhật đồng thời. Có thể tạo dữ liệu theo run ID hoặc cấp một bộ dữ liệu riêng cho từng worker.

### 2.5. Cố định cấu hình và phụ thuộc

Cấu hình cần được quản lý theo phiên bản và có thể đối chiếu với lần chạy. Nếu dùng feature flag, ghi nhận trạng thái flag tại thời điểm chạy. Nếu test phụ thuộc dịch vụ bên ngoài, xác định rõ đang dùng sandbox, stub hay dịch vụ thật.

Các phụ thuộc nên được cố định ở mức phù hợp, ví dụ phiên bản thư viện, container image hoặc test runner. Việc tự động lấy “latest” trong pipeline có thể làm môi trường thay đổi dù mã nguồn không đổi.

## 3. Thực thi và lưu bằng chứng

### 3.1. Chạy theo một quy trình thống nhất

Một quy trình thực thi tối thiểu gồm:

1. Tạo định danh duy nhất cho lần chạy.
2. Kiểm tra preflight và lưu kết quả.
3. Khởi tạo dữ liệu và cấu hình theo baseline.
4. Thực thi đúng tập kiểm thử đã chọn.
5. Thu thập kết quả, log và artifact trong suốt quá trình.
6. Ghi nhận test case chưa chạy, bị dừng hoặc bị chặn.
7. Tổng hợp báo cáo và liên kết với baseline.

Lệnh chạy hoặc cấu hình pipeline cần được lưu trong repository hoặc tài liệu vận hành có phiên bản. Tránh để một lần chạy quan trọng phụ thuộc vào các thao tác thủ công không được ghi lại. Nếu cần thao tác thủ công, ghi rõ người thực hiện, thời điểm, bước đã làm và kết quả quan sát.

### 3.2. Bằng chứng cần có

Bằng chứng phải giúp người khác trả lời được: điều gì đã chạy, chạy trên bản nào, kết quả quan sát là gì và có thể kiểm tra lại ở đâu?

Một gói bằng chứng thường gồm:

- Báo cáo tổng hợp và kết quả theo từng test case.
- Log của test runner và log ứng dụng liên quan.
- Request/response, trace hoặc correlation ID đối với luồng phân tán, sau khi đã loại bỏ bí mật và dữ liệu nhạy cảm.
- Ảnh chụp màn hình, video hoặc file đầu ra khi chúng giúp xác minh hành vi giao diện.
- Thông tin môi trường, cấu hình, dữ liệu và mã build.
- Thời điểm bắt đầu, kết thúc, thời lượng và định danh runner.
- Lý do cho các trường hợp Blocked, Skipped hoặc Aborted.

Không phải test case nào cũng cần video hoặc ảnh chụp. Chọn bằng chứng theo rủi ro và khả năng chẩn đoán. Với API, request/response đã làm sạch và correlation ID có thể hữu ích hơn ảnh chụp. Với lỗi giao diện, ảnh chụp và browser console có thể giúp xác định trạng thái hiển thị.

Bằng chứng cần được liên kết bằng run ID hoặc một định danh tương đương. Tên file dễ hiểu, cấu trúc thư mục ổn định và thời hạn lưu rõ ràng giúp nhóm tìm lại được kết quả. Các artifact lớn có thể lưu ở kho chuyên dụng; báo cáo nên giữ liên kết và metadata.

Ví dụ manifest cho một lần chạy:

~~~yaml
run_id: qa-2026-12-11-001
service: checkout
commit: "<commit-sha>"
build: "<build-id>"
test_suite_revision: "<suite-revision>"
environment: staging
configuration_revision: "<config-revision>"
dataset_version: checkout-fixture-v3
runner: "<runner-id>"
started_at: "<timestamp-with-timezone>"
command_or_pipeline: "<reproducible-command-or-pipeline>"
result: failed
artifacts:
  report: "<report-uri>"
  logs: "<logs-uri>"
  traces: "<trace-uri>"
~~~

Đây là cấu trúc minh họa; tên trường và nơi lưu cần thống nhất với hệ thống của nhóm. Manifest không thay thế báo cáo chi tiết, nhưng tạo điểm nối giữa kết quả và những yếu tố tạo ra kết quả đó.

## 4. Phân tích thất bại trước khi mở defect

Một trạng thái Failed là tín hiệu cần điều tra, chưa phải kết luận rằng sản phẩm có lỗi. Mục tiêu của triage là phân loại nguyên nhân dựa trên bằng chứng và thu hẹp phạm vi ảnh hưởng.

### 4.1. Quy trình triage

**Bước 1 — Xác định phạm vi thất bại.** Kiểm tra một test case hay nhiều test cùng thất bại, một runner hay tất cả runner, một môi trường hay nhiều môi trường. Nhiều test không liên quan cùng lỗi ở một thời điểm thường gợi ý vấn đề môi trường hoặc phụ thuộc dùng chung.

**Bước 2 — Kiểm tra tính hợp lệ của lần chạy.** Xác nhận build, cấu hình, dữ liệu, quyền truy cập và preflight đúng như dự kiến. Nếu baseline sai hoặc môi trường chưa sẵn sàng, đánh dấu lần chạy không hợp lệ hoặc bị chặn theo quy ước.

**Bước 3 — Đọc bằng chứng theo dòng thời gian.** Đối chiếu thời điểm test bắt đầu, request được gửi, phản hồi nhận được, log ứng dụng và trace của dịch vụ liên quan. Tìm lỗi đầu tiên có ý nghĩa; lỗi xuất hiện sau đó có thể chỉ là hệ quả.

**Bước 4 — Tái hiện có kiểm soát.** Chạy lại cùng commit, cấu hình và dữ liệu trong điều kiện tương đương. Nếu kết quả thay đổi, ghi lại điều kiện khác biệt. Một lần chạy lại thành công không tự động chứng minh lần thất bại là flaky hoặc có thể bỏ qua.

**Bước 5 — Phân loại và quyết định.** Xác định đây là lỗi sản phẩm, lỗi test, lỗi dữ liệu, lỗi môi trường, lỗi phụ thuộc hay hiện tượng chưa rõ. Gán người phụ trách điều tra và lưu bằng chứng hỗ trợ.

### 4.2. Phân loại nguyên nhân

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Defect sản phẩm | Kết quả thực tế vi phạm tiêu chí chấp nhận; có thể liên hệ với logic hoặc thay đổi sản phẩm. | Mở defect, ghi bước tái hiện, mức độ ảnh hưởng và bằng chứng. |
| Defect test | Assertion sai, locator lỗi, fixture không hợp lệ hoặc test mô tả hành vi cũ. | Sửa test hoặc dữ liệu; review thay đổi và xác minh lại. |
| Dữ liệu | Bản ghi thiếu, trùng, hết hạn hoặc trạng thái ban đầu không đúng. | Tạo lại dữ liệu có kiểm soát, sửa seed hoặc quy trình cô lập. |
| Môi trường/hạ tầng | Runner hết tài nguyên, dịch vụ không sẵn sàng, mạng hoặc quyền truy cập lỗi. | Khôi phục môi trường, ghi nhận sự cố và chạy lại sau khi điều kiện được xác nhận. |
| Phụ thuộc ngoài | Sandbox, API đối tác hoặc dịch vụ dùng chung thay đổi hay gián đoạn. | Kiểm tra trạng thái phụ thuộc, dùng stub phù hợp hoặc ghi nhận giới hạn kiểm thử. |
| Flaky | Cùng đầu vào và điều kiện tương đương nhưng kết quả thay đổi giữa các lần chạy. | Thu thập dữ liệu lặp, tìm nguyên nhân không xác định và quản lý theo quy trình flaky test. |

Nếu chưa đủ bằng chứng, dùng trạng thái điều tra hoặc chưa xác định. Không ép phân loại thành defect sản phẩm chỉ để hoàn thành báo cáo.

### 4.3. Một defect có thể hành động được

Một defect tốt cần giúp kỹ sư khác hiểu và tái hiện vấn đề mà không phải hỏi lại người báo cáo. Nội dung nên có:

- Tiêu đề mô tả hành vi sai và khu vực bị ảnh hưởng.
- Phiên bản, commit/build, môi trường và cấu hình.
- Điều kiện tiên quyết và dữ liệu đã dùng.
- Các bước tái hiện theo thứ tự.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất tái hiện, phạm vi ảnh hưởng và mức độ nghiêm trọng.
- Run ID, test case ID, log, trace, ảnh chụp hoặc liên kết artifact.
- Những lần chạy lại đã thực hiện và khác biệt quan sát được.

Phân biệt **severity** và **priority**. Severity mô tả mức độ tác động của lỗi đến sản phẩm hoặc người dùng. Priority mô tả thứ tự xử lý theo quyết định của nhóm, có xét đến thời điểm phát hành, rủi ro và nguồn lực. Hai giá trị có liên quan nhưng không nhất thiết giống nhau.

Vòng đời defect thường gồm New, Triaged, Assigned, In Progress, Fixed, Ready for Retest, Verified và Closed; tên trạng thái tùy công cụ. Nếu retest thất bại, mở lại defect hoặc tạo liên kết tới lỗi mới theo quy ước. Khi đóng, lưu phiên bản đã sửa và bằng chứng xác minh.

## 5. Từ một lần chạy đến chiến lược kiểm thử hồi quy

Kiểm thử hồi quy nhằm phát hiện việc thay đổi mới làm hỏng hành vi đã hoạt động trước đó. Chạy toàn bộ suite sau mọi thay đổi có thể tốn thời gian, làm chậm phản hồi và khiến nhóm khó chú ý đến lỗi quan trọng. Chọn tập hồi quy dựa trên rủi ro, phạm vi ảnh hưởng và thời gian phản hồi cần thiết.

### 5.1. Chọn test theo tác động

Khi một thay đổi được đưa vào, xác định:

- Module, API, schema, giao diện và cấu hình đã thay đổi.
- Thành phần phụ thuộc trực tiếp hoặc chia sẻ dữ liệu với phần thay đổi.
- Luồng nghiệp vụ quan trọng đi qua các thành phần đó.
- Lỗi lịch sử, khu vực có nhiều defect hoặc phần có độ phức tạp cao.
- Tác động đến bảo mật, dữ liệu, hiệu năng và khả năng tương thích.

Dùng liên kết giữa test case, yêu cầu, component và defect để truy ra tập kiểm thử liên quan. Nếu chưa có bản đồ phụ thuộc đầy đủ, chọn phạm vi bảo thủ hơn cho thay đổi có rủi ro cao và ghi nhận khoảng trống cần cải thiện.

### 5.2. Phân tầng bộ hồi quy

Một cách tổ chức phổ biến:

| Tầng | Mục tiêu | Thời điểm phù hợp |
|---|---|---|
| Smoke | Xác minh các luồng cốt lõi và khả năng sử dụng cơ bản của build. | Sau deploy hoặc ở đầu pipeline. |
| Targeted | Kiểm tra phần thay đổi và các phụ thuộc gần. | Trong pull request hoặc sau thay đổi cụ thể. |
| Regression rộng | Bao phủ các luồng nghiệp vụ và tích hợp quan trọng trên phạm vi lớn hơn. | Sau merge, theo lịch hoặc trước release. |
| End-to-end chuyên sâu | Xác minh hành trình dài, tích hợp thật và kịch bản có chi phí cao. | Nightly, release candidate hoặc theo kế hoạch rủi ro. |

Không có một cách phân tầng duy nhất cho mọi hệ thống. Tên tầng chỉ hữu ích khi nhóm quy định rõ tập test, thời gian phản hồi, môi trường và tiêu chí chặn tương ứng.

### 5.3. Duy trì khả năng truy ngược

Mỗi test case nên có định danh ổn định, mục đích, mức rủi ro, component liên quan, owner và tag cần thiết. Tránh đặt tên test chỉ theo chi tiết triển khai dễ thay đổi. Khi một yêu cầu bị loại bỏ hoặc hành vi sản phẩm đổi, rà soát các test liên quan để cập nhật hoặc loại bỏ có kiểm soát.

Một test chỉ có giá trị nếu nó kiểm tra một rủi ro hoặc hành vi còn hiệu lực. Test lỗi thời có thể tạo cảnh báo giả, làm chậm pipeline và giảm niềm tin vào cả suite.

## 6. Nhận diện và xử lý flaky test

Flaky test là kiểm thử cho kết quả không ổn định giữa các lần chạy có điều kiện tương đương. Ví dụ, cùng một commit, cấu hình và dữ liệu nhưng test có lúc Pass, có lúc Fail mà không có thay đổi sản phẩm giải thích được.

Flakiness làm giảm độ tin cậy của pipeline. Nếu nhóm quen với việc chạy lại cho đến khi Pass, một defect thật có thể bị che khuất và thời gian phản hồi kéo dài.

### 6.1. Những nguyên nhân thường gặp

- **Đồng bộ không đúng:** test chờ một khoảng thời gian cố định thay vì chờ điều kiện nghiệp vụ thực sự hoàn tất.
- **Phụ thuộc thứ tự:** test chỉ Pass khi một test khác đã tạo dữ liệu hoặc thiết lập trạng thái trước đó.
- **Dùng chung dữ liệu:** nhiều test cập nhật cùng tài khoản, bản ghi hoặc tài nguyên.
- **Cạnh tranh tài nguyên:** test song song gây xung đột CPU, bộ nhớ, cổng mạng, khóa hoặc giới hạn dịch vụ.
- **Phụ thuộc bên ngoài:** mạng, sandbox hoặc dịch vụ đối tác có độ trễ và trạng thái thay đổi.
- **Assertion mong manh:** so sánh thời gian, thứ tự không ổn định, nội dung biến động hoặc chi tiết giao diện không thuộc hợp đồng sản phẩm.
- **Cleanup không đầy đủ:** dữ liệu hoặc trạng thái còn sót từ lần chạy trước.
- **Giới hạn thời gian sai:** timeout không phản ánh thời gian xử lý hợp lệ của hệ thống.

### 6.2. Đo lường và điều tra

Khi nghi ngờ flaky, thu thập các lần chạy lặp trong điều kiện đã cố định. Ghi nhận số lần Pass/Fail, runner, thời điểm, thời lượng, dữ liệu và log tương ứng. Ở cấp test case, có thể tính tỷ lệ flaky bằng số test case có kết quả không nhất quán qua các lần chạy lặp chia cho tổng số test case được chạy lặp trong cửa sổ quan sát. Ở cấp lần chạy, nhóm có thể theo dõi số lần thất bại được phân loại flaky trên tổng số lần chạy. Cần công bố cách lấy mẫu, điều kiện so sánh và ngưỡng cảnh báo phù hợp với hệ thống; không có một ngưỡng chung đúng cho mọi suite.

Điều tra theo thứ tự:

1. Xác minh các lần chạy thực sự dùng cùng phiên bản, cấu hình và dữ liệu.
2. So sánh thời điểm và tài nguyên giữa lần Pass và Fail.
3. Kiểm tra điều kiện chờ, timeout, thứ tự test và dữ liệu dùng chung.
4. Cô lập test khỏi suite và chạy song song để tìm phụ thuộc ẩn.
5. Thay đổi một yếu tố mỗi lần, sau đó chạy lặp để xác minh giả thuyết.
6. Ghi nguyên nhân gốc, bản sửa và bằng chứng ổn định sau sửa.

### 6.3. Quản lý tạm thời và sửa tận gốc

Nếu flaky test làm tắc pipeline, nhóm có thể quarantine theo quy trình được kiểm soát. Mỗi test bị quarantine cần có owner, ticket, lý do, ngày bắt đầu, phạm vi ảnh hưởng và hạn xem xét. Kết quả của test đó vẫn phải xuất hiện trong báo cáo để nhóm thấy khoảng trống kiểm thử.

Retry có thể hữu ích để thu thập thêm bằng chứng hoặc giảm tác động của sự cố hạ tầng đã được nhận diện. Tuy nhiên, retry không được biến một lần Fail thành Pass mà không lưu kết quả ban đầu. Nếu pipeline cho phép retry, báo cáo cần thể hiện số lần thử, kết quả từng lần và quy tắc quyết định trạng thái cuối.

Mục tiêu cuối cùng là loại bỏ nguyên nhân: đồng bộ theo điều kiện, cô lập dữ liệu, sửa assertion, kiểm soát phụ thuộc hoặc điều chỉnh tài nguyên. Quarantine chỉ là biện pháp tạm thời; test cần có kế hoạch quay lại suite chính hoặc được loại bỏ có lý do rõ ràng.

## 7. Đưa test suite vào CI/CD

CI/CD giúp chạy kiểm thử tự động theo sự kiện, chuẩn hóa môi trường và cung cấp phản hồi sớm. Để pipeline hữu ích, cần đặt đúng tập test ở đúng giai đoạn và quy định rõ cách xử lý kết quả.

### 7.1. Gắn tầng kiểm thử với điểm kích hoạt

Một cấu trúc tham khảo:

| Giai đoạn pipeline | Tập kiểm thử | Mục đích |
|---|---|---|
| Pull request | Lint, unit test, kiểm thử nhanh và targeted | Phản hồi sớm cho người thay đổi mã nguồn. |
| Sau merge | Smoke và integration test quan trọng | Xác minh build tích hợp trên nhánh chính. |
| Nightly hoặc theo lịch | Regression rộng, test dài và kiểm thử tương thích | Phát hiện hồi quy trên phạm vi lớn hơn. |
| Release candidate | Bộ kiểm thử theo rủi ro, end-to-end và kiểm tra môi trường gần production | Cung cấp bằng chứng trước phát hành. |
| Sau deploy | Smoke hoặc kiểm tra xác nhận có kiểm soát | Xác minh dịch vụ đã triển khai hoạt động ở mức cơ bản. |

Đây là mẫu tổ chức, không phải quy tắc bắt buộc. Nhóm có thể điều chỉnh theo thời gian chạy, mức độ rủi ro, kiến trúc và chi phí môi trường.

### 7.2. Định nghĩa quality gate

Một quality gate tốt có điều kiện rõ ràng, ví dụ:

- Build và preflight hợp lệ.
- Các test bắt buộc trong tầng hiện tại đã thực thi.
- Không có defect chặn phát hành chưa được chấp thuận xử lý.
- Tỷ lệ hoặc danh sách test flaky được hiển thị và nằm trong chính sách đã thống nhất.
- Artifact và báo cáo được lưu thành công.
- Kết quả có thể truy về commit và run ID.

Không dùng duy nhất tỷ lệ Pass tổng thể làm cổng chất lượng. Một suite có nhiều test Pass vẫn có thể bỏ sót một luồng thanh toán quan trọng đang Fail. Hãy xác định các test quan trọng phải Pass, quy tắc xử lý Blocked và cơ chế chấp thuận ngoại lệ.

Ngoại lệ cần có người phê duyệt, lý do, phạm vi, thời hạn và rủi ro chấp nhận. Ngoại lệ hết hạn phải được xem xét lại; không để một quyết định tạm thời trở thành cấu hình vĩnh viễn.

### 7.3. Báo cáo và lưu artifact

Pipeline nên xuất báo cáo máy có thể đọc và báo cáo dễ xem cho người vận hành. Mỗi lần chạy cần liên kết đến:

- Commit/build và pipeline run.
- Danh sách test đã chạy, chưa chạy và trạng thái từng test.
- Log, trace và artifact liên quan.
- Defect hoặc incident đã được liên kết.
- Thời lượng và thông tin runner.
- Lý do retry, quarantine hoặc chấp thuận ngoại lệ.

Quy định thời hạn lưu theo giá trị điều tra, yêu cầu vận hành và chính sách dữ liệu. Giữ lâu hơn cho release quan trọng hoặc sự cố nghiêm trọng; tránh lưu vô hạn dữ liệu nhạy cảm hoặc artifact không còn giá trị.

### 7.4. Kiểm soát chạy song song

Chạy song song rút ngắn thời gian pipeline nhưng làm tăng nguy cơ xung đột dữ liệu và tài nguyên. Trước khi tăng mức song song, xác minh test độc lập, dữ liệu được cô lập, cleanup an toàn và dịch vụ phụ thuộc chịu được tải.

Khi một test chỉ thất bại trong chế độ song song, kiểm tra race condition, khóa, giới hạn kết nối và việc dùng chung tài nguyên. Không kết luận ngay rằng runner không ổn định.

## 8. Bảo trì test suite như một phần của phát triển sản phẩm

Test suite là mã nguồn và cần được review, refactor, version hóa và phân công trách nhiệm như mã sản phẩm.

### 8.1. Tiêu chuẩn cho một test dễ bảo trì

Một test tốt nên:

- Có tên thể hiện hành vi hoặc rủi ro được xác minh.
- Có setup và teardown rõ ràng, có thể chạy độc lập.
- Dùng dữ liệu tối thiểu và có cơ chế cô lập.
- Kiểm tra kết quả quan sát được thay vì chi tiết triển khai không ổn định.
- Có assertion cụ thể, thông báo lỗi đủ ngữ cảnh.
- Tái sử dụng helper chung khi điều đó làm test dễ đọc hơn.
- Tránh phụ thuộc ngầm vào thứ tự chạy hoặc trạng thái toàn cục.
- Có owner và liên kết tới yêu cầu, component hoặc rủi ro tương ứng.

Không trừu tượng hóa quá sớm. Helper quá tổng quát có thể che khuất hành vi thực sự đang được kiểm tra. Ưu tiên mã rõ ràng, ít phụ thuộc và dễ chẩn đoán.

### 8.2. Rà soát định kỳ

Trong mỗi chu kỳ bảo trì, xem xét:

- Test không còn đại diện cho hành vi hiện hành.
- Test trùng lặp nhưng không bổ sung phạm vi rủi ro.
- Test thường xuyên flaky hoặc có thời lượng tăng bất thường.
- Fixture, mock, stub và dữ liệu seed đã lỗi thời.
- Thư viện, runner, container image và schema cần nâng cấp.
- Test không có owner hoặc không có liên kết với yêu cầu.
- Artifact, log hoặc dữ liệu lưu vượt thời hạn cần thiết.

Khi xóa test, ghi rõ lý do và xác nhận phạm vi được thay thế hoặc rủi ro đã không còn. Không xóa một test chỉ vì nó thường xuyên Fail; trước tiên phải xác định nó đang phát hiện defect thật hay bản thân test đã lỗi thời.

### 8.3. Phân công trách nhiệm

Mỗi test hoặc nhóm test quan trọng cần có người chịu trách nhiệm. Owner theo dõi flaky test, lỗi test, thời lượng, cập nhật fixture và thay đổi sản phẩm có ảnh hưởng. Nhóm QA, phát triển và vận hành cần thống nhất ai phân loại lỗi môi trường, ai sửa test, ai xử lý defect sản phẩm và ai chấp thuận ngoại lệ release.

Trách nhiệm rõ ràng giúp kết quả Failed có đường xử lý. Một báo cáo tốt nhưng không có người tiếp nhận vẫn không cải thiện chất lượng.

## 9. Theo dõi sức khỏe của quy trình kiểm thử

Chỉ số nên giúp nhóm ra quyết định và cải thiện quy trình, không trở thành mục tiêu để tối ưu hình thức.

| Chỉ số | Điều nó cho biết | Cách sử dụng |
|---|---|---|
| Tỷ lệ Pass theo tầng | Mức độ ổn định của từng tập test trong một khoảng thời gian. | Đọc cùng danh sách test quan trọng và nguyên nhân Fail. |
| Tỷ lệ flaky | Mức độ không ổn định của test trong điều kiện tương đương. | Ưu tiên điều tra test gây nhiễu pipeline. |
| Thời lượng và phân vị cao | Chi phí phản hồi của suite, đặc biệt ở các lần chạy chậm. | Tìm test hoặc phụ thuộc làm kéo dài pipeline. |
| Thời gian phân loại thất bại | Thời gian từ lúc có kết quả đến khi xác định được nhóm nguyên nhân. | Đánh giá chất lượng log, artifact và quy trình triage. |
| Thời gian xử lý defect | Thời gian từ khi ghi nhận đến khi xác minh sửa lỗi. | Phát hiện điểm nghẽn trong phối hợp và retest. |
| Tuổi của test bị quarantine | Thời gian một khoảng trống kiểm thử còn tồn tại. | Nhắc owner xử lý hoặc quyết định có căn cứ. |
| Tỷ lệ test có owner và liên kết | Mức độ truy vết và khả năng tiếp nhận công việc. | Tìm nhóm test chưa có người chịu trách nhiệm. |

Phải đọc các chỉ số trong ngữ cảnh. Tỷ lệ Pass tăng có thể do chất lượng tốt lên, nhưng cũng có thể do test bị bỏ qua hoặc quarantine quá nhiều. Thời lượng giảm có thể đến từ tối ưu hóa, nhưng cũng có thể do một số test quan trọng không còn chạy. Vì vậy, luôn xem số liệu cùng danh sách test, trạng thái ngoại lệ và lịch sử thay đổi suite.

## 10. Ví dụ xuyên suốt: điều tra lỗi trong luồng tạo đơn

Giả sử pipeline chạy test tạo đơn hàng và một test báo Failed vì tổng tiền trả về khác kết quả mong đợi.

**Chuẩn bị:** Nhóm ghi nhận commit, build, môi trường staging, phiên bản cấu hình phí giao hàng và phiên bản fixture. Test dùng một địa chỉ giao hàng có dữ liệu vùng rõ ràng, tạo đơn bằng dữ liệu riêng theo run ID.

**Thực thi:** Lần chạy lưu request, response đã làm sạch, correlation ID, log dịch vụ tính phí và báo cáo test. Run ID liên kết toàn bộ artifact.

**Triage:** Kỹ sư xác nhận build và dữ liệu đúng. Trace cho thấy dịch vụ tính phí trả về một mức phí khác. Nhóm kiểm tra cấu hình vùng giao hàng và phát hiện fixture dùng mã vùng cũ. Cùng test chạy với fixture được cập nhật cho kết quả ổn định.

**Quyết định:** Nếu quy tắc sản phẩm đúng và fixture đã lỗi thời, đây là defect của dữ liệu kiểm thử; cập nhật fixture và review thay đổi. Nếu dịch vụ tính phí trả sai theo cấu hình hợp lệ, mở defect sản phẩm với request, response, trace và bước tái hiện. Hai tình huống có cùng biểu hiện ban đầu nhưng yêu cầu xử lý khác nhau.

**Hồi quy và bảo trì:** Gắn test với component tính phí và luồng tạo đơn. Bổ sung trường hợp biên cho vùng giao hàng, kiểm tra tính độc lập của dữ liệu và đưa test vào tầng regression phù hợp. Nếu test chỉ lúc Pass lúc Fail do dữ liệu dùng chung, điều tra và cô lập dữ liệu thay vì tăng retry.

Ví dụ này cho thấy giá trị của baseline, bằng chứng và phân loại nguyên nhân: nhóm có thể đi từ một kết quả Failed đến quyết định sửa đúng thành phần, đồng thời giữ lại kiến thức để những lần chạy sau dễ chẩn đoán hơn.

## 11. Checklist vận hành

### Trước khi chạy

- [ ] Mục tiêu, phạm vi, test bắt buộc và tiêu chí chấp nhận đã rõ.
- [ ] Commit, build, test suite revision và cấu hình đã được ghi nhận.
- [ ] Môi trường và các phụ thuộc đã qua preflight.
- [ ] Dữ liệu có phiên bản, được cô lập và có kế hoạch cleanup.
- [ ] Runner có đủ tài nguyên và quyền lưu artifact.
- [ ] Run ID và nơi lưu báo cáo đã sẵn sàng.

### Trong khi chạy

- [ ] Thực thi đúng tập test và cấu hình đã chọn.
- [ ] Theo dõi lỗi môi trường, tài nguyên và phụ thuộc.
- [ ] Thu thập log, trace và artifact có liên kết với run ID.
- [ ] Ghi rõ test bị bỏ qua, bị chặn hoặc bị dừng cùng lý do.
- [ ] Giữ lại kết quả từng lần thử nếu có retry.

### Sau khi chạy

- [ ] Báo cáo có trạng thái theo từng test và tổng hợp theo tầng.
- [ ] Kết quả được phân loại trước khi mở defect.
- [ ] Defect có bước tái hiện, expected/actual và bằng chứng.
- [ ] Test flaky có owner, ticket và hạn xem xét.
- [ ] Artifact được lưu theo chính sách và không chứa secret.
- [ ] Kết quả được liên kết với commit/build và có thể truy lại.
- [ ] Các thay đổi test, fixture hoặc cấu hình đã được review.

## 12. Lộ trình trưởng thành

Có thể triển khai theo từng mức để quy trình tiến bộ mà không tạo gánh nặng quá lớn ngay từ đầu:

1. **Mức 1 — Chạy có kiểm soát:** thống nhất test case, môi trường, dữ liệu, cấu hình, trạng thái và cách lưu bằng chứng cho một lần chạy.
2. **Mức 2 — Tái lập và truy vết:** tự động hóa setup/cleanup, tạo run ID, lưu baseline và liên kết báo cáo với commit/build.
3. **Mức 3 — Triage có quy trình:** chuẩn hóa phân loại thất bại, mẫu defect, retest và quy tắc xử lý flaky test.
4. **Mức 4 — Hồi quy theo rủi ro:** phân tầng suite, liên kết test với component và đưa các tập test phù hợp vào từng giai đoạn CI/CD.
5. **Mức 5 — Bảo trì liên tục:** theo dõi sức khỏe suite, phân công owner, rà soát test lỗi thời, kiểm soát quarantine và cải thiện thời gian phản hồi.

Mỗi mức cần có bằng chứng hoàn thành, chẳng hạn một manifest chạy có thể tái lập, một defect được truy vết đầy đủ, một test flaky đã xử lý nguyên nhân hoặc một pipeline có quality gate được định nghĩa. Nhóm có thể vận hành nhiều mức khác nhau cho các dịch vụ khác nhau tùy rủi ro.

## Kết luận

Một lần chạy đáng tin cậy là nền móng của vận hành kiểm thử. Khi môi trường, dữ liệu, cấu hình và phiên bản được kiểm soát; khi kết quả có bằng chứng và có thể truy vết; nhóm có thể phân tích thất bại dựa trên dữ kiện. Từ đó, defect được xử lý đúng nơi, kiểm thử hồi quy được chọn theo rủi ro, flaky test được quản lý có trách nhiệm và test suite được bảo trì như một phần của sản phẩm.

Đích đến không chỉ là một pipeline màu xanh. Đích đến là một quy trình mà nhóm hiểu rõ điều gì đã được kiểm tra, mức độ tin cậy của kết quả, những rủi ro còn lại và hành động tiếp theo cần thực hiện.
