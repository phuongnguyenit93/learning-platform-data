# Triage cùng nhóm phát triển và xử lý báo cáo trùng

Triage lỗi là quá trình cùng nhóm kiểm thử, phát triển và vận hành đánh giá báo cáo, xác định mức độ ảnh hưởng, tìm chủ sở hữu xử lý và thống nhất bước tiếp theo. Một lỗi được triage tốt có đủ bằng chứng để tái hiện, phạm vi ảnh hưởng rõ ràng và quyết định có thể truy vết. Khi nhiều người cùng báo một vấn đề, nhóm cần nhận diện báo cáo trùng để tránh điều tra và sửa cùng một nguyên nhân nhiều lần.

Trong vận hành kiểm thử, tốc độ triage quan trọng nhưng quyết định sai cũng gây tốn kém: lỗi nghiêm trọng có thể bị đánh giá thấp, hai vấn đề khác nhau có thể bị gộp nhầm, hoặc một báo cáo bị đóng mà không ai theo dõi bản sửa. Quy trình cần cân bằng giữa xử lý nhanh, bảo toàn bằng chứng và phân công trách nhiệm rõ ràng.

## 1. Triage giải quyết những câu hỏi nào?

Khi một báo cáo mới xuất hiện, nhóm cần trả lời tuần tự:

1. Đây có phải lỗi sản phẩm, lỗi test, lỗi môi trường hay báo cáo thiếu thông tin?
2. Có thể tái hiện không, trong điều kiện nào và bằng chứng nào xác nhận hiện tượng?
3. Ai hoặc nhóm nào sở hữu thành phần có khả năng gây lỗi?
4. Mức độ ảnh hưởng đến người dùng, dữ liệu, bảo mật, phát hành và hoạt động vận hành ra sao?
5. Báo cáo có trùng với defect đang tồn tại, có liên quan hay là vấn đề riêng?
6. Hành động tiếp theo là sửa, điều tra thêm, chuyển nhóm, theo dõi, gộp vào báo cáo gốc hay đóng với lý do rõ ràng?

Triage không nhất thiết phải tìm ra nguyên nhân gốc ngay trong cuộc họp đầu tiên. Kết quả tối thiểu phải là phân loại có căn cứ, chủ sở hữu tiếp theo, mức ưu tiên và yêu cầu bằng chứng còn thiếu.

## 2. Chuẩn hóa thông tin đầu vào

Một báo cáo có thể được gửi từ test runner, CI, công cụ quản lý defect, người kiểm thử hoặc người dùng nội bộ. Trước khi phân tích, chuẩn hóa thông tin để các báo cáo có thể so sánh.

| Trường | Nội dung cần có | Lý do |
|---|---|---|
| Tiêu đề | Hành vi lỗi và khu vực bị ảnh hưởng | Giúp tìm kiếm và nhận diện báo cáo tương tự |
| Môi trường | Local, test, staging, production; phiên bản và cấu hình liên quan | Phân biệt lỗi theo môi trường hoặc phiên bản |
| Phiên bản mã | Commit SHA, build ID, release hoặc artifact | Liên kết lỗi với thay đổi có thể gây ra lỗi |
| Điều kiện trước | Tài khoản, quyền, dữ liệu, trạng thái hệ thống | Cho phép người khác dựng lại trạng thái ban đầu |
| Các bước tái hiện | Hành động theo thứ tự, có đầu vào cụ thể | Làm rõ cách tạo ra lỗi |
| Kết quả mong đợi | Hành vi đúng theo yêu cầu hoặc hợp đồng | Xác định điều gì được xem là sai |
| Kết quả thực tế | Hành vi quan sát được, mã lỗi và thông báo | Tránh mô tả chung chung như “không hoạt động” |
| Tần suất | Luôn xảy ra, thỉnh thoảng, lần đầu hay sau retry | Đánh giá khả năng tái hiện và flaky behavior |
| Bằng chứng | Log, stack trace, ảnh, video, trace, request ID, báo cáo test | Hỗ trợ xác nhận và điều tra |
| Phạm vi tác động | Người dùng, chức năng, dữ liệu, khu vực, số lượng giao dịch | Đánh giá severity và phạm vi khắc phục |

Không yêu cầu người báo cáo gửi secret, token, mật khẩu hoặc dữ liệu cá nhân. Nếu log cần thiết chứa thông tin nhạy cảm, phải redaction trước khi đính kèm và lưu trong kho có quyền truy cập phù hợp.

Nếu thiếu thông tin, ghi rõ trường nào cần bổ sung và ai sẽ cung cấp. Trạng thái “Need information” nên có câu hỏi cụ thể, ví dụ cần commit SHA hoặc bước tái hiện thứ ba, thay vì chỉ trả lại báo cáo với nhận xét “thiếu chi tiết”.

## 3. Phân loại lỗi trước khi giao xử lý

Không phải mọi test thất bại đều là defect của sản phẩm. Phân loại ban đầu giúp tránh chuyển nhầm việc cho nhóm phát triển.

| Loại | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Product defect | Hành vi thực tế khác yêu cầu hoặc hợp đồng đã thống nhất | Giao nhóm sở hữu thành phần để phân tích và sửa |
| Test defect | Assertion sai, test dùng dữ liệu không phù hợp hoặc kiểm tra sai hợp đồng | Giao người sở hữu test suite để sửa test |
| Test data issue | Dữ liệu thiếu, bẩn, trùng hoặc không đúng phiên bản | Làm mới/cô lập dữ liệu và xác minh lại test |
| Environment/infrastructure issue | Runner, database, network, service phụ trợ hoặc cấu hình không sẵn sàng | Giao nhóm vận hành môi trường; giữ log hạ tầng |
| Flaky test | Cùng commit và điều kiện nhưng kết quả không ổn định | Ghi tỷ lệ, seed, worker, timing và mở điều tra tính ổn định |
| Configuration/deployment issue | Sai biến, feature flag, migration, artifact hoặc cấu hình triển khai | Kiểm tra pipeline và cấu hình phát hành |
| Insufficient information | Chưa đủ bằng chứng để xác nhận hoặc phân loại | Yêu cầu bổ sung có mục tiêu và giữ trạng thái chờ thông tin |

Một lỗi có thể có nhiều lớp nguyên nhân. Ví dụ, test thất bại do database hết kết nối có thể là vấn đề cấu hình pool, quá tải dịch vụ hoặc test rò rỉ kết nối. Không nên kết luận chỉ từ thông báo cuối cùng; cần kiểm tra log ứng dụng và hạ tầng.

## 4. Đánh giá severity và priority

Severity mô tả mức độ nghiêm trọng của tác động; priority mô tả thứ tự cần xử lý trong kế hoạch công việc. Hai khái niệm liên quan nhưng không đồng nhất.

**Severity** thường xem xét:

- Có làm mất dữ liệu, sai dữ liệu hoặc ảnh hưởng tính toàn vẹn không?
- Có gây gián đoạn dịch vụ, mất chức năng cốt lõi hoặc làm nhiều người dùng không thể tiếp tục không?
- Có ảnh hưởng bảo mật, quyền truy cập hoặc rò rỉ thông tin không?
- Có workaround an toàn và thực tế không?
- Phạm vi ảnh hưởng là một trường hợp hiếm, một nhóm người dùng hay toàn hệ thống?

**Priority** thường xem xét thêm:

- Có chặn phát hành, chặn công việc của nhóm hoặc chặn một luồng nghiệp vụ quan trọng không?
- Thời điểm xử lý có phụ thuộc release, cam kết dịch vụ hoặc sự kiện sắp tới không?
- Có thể triển khai workaround trong thời gian chờ sửa không?
- Chi phí sửa và rủi ro hồi quy là bao nhiêu?

Ví dụ, lỗi hiển thị nhỏ trên một màn hình ít dùng có thể có severity thấp nhưng priority tăng nếu đang ảnh hưởng bản demo hoặc mốc phát hành. Ngược lại, lỗi có severity cao nhưng chỉ tái hiện trên cấu hình thử nghiệm không đại diện có thể cần điều tra khẩn trương để xác định mức ảnh hưởng thực tế trước khi quyết định lịch sửa. Lỗi bảo mật hoặc mất dữ liệu cần quy trình xử lý chuyên biệt theo chính sách tổ chức.

Có thể dùng thang mức do tổ chức quy định, chẳng hạn Critical/High/Medium/Low cho severity và P0/P1/P2/P3 cho priority. Không tự gán ý nghĩa cứng cho các mã này nếu nhóm chưa có định nghĩa. Mỗi mức cần mô tả tiêu chí, người có quyền quyết định và thời hạn phản hồi tương ứng.

## 5. Tổ chức buổi triage liên chức năng

Buổi triage nên có đại diện đủ để quyết định về chất lượng, mã nguồn, môi trường và mức độ ảnh hưởng. Thành phần thường gồm:

- **QA/test owner:** xác nhận bước tái hiện, phạm vi test, kết quả mong đợi và bằng chứng.
- **Developer/component owner:** đánh giá mã nguồn, thay đổi gần đây, khả năng tái hiện và hướng sửa.
- **CI/operations owner:** xác minh runner, môi trường, dependency, dữ liệu và dịch vụ phụ trợ.
- **Product/business representative:** làm rõ mức ảnh hưởng nghiệp vụ, workaround và ưu tiên phát hành khi cần.
- **Triage facilitator:** giữ nhịp cuộc họp, ghi quyết định, người phụ trách và hạn xử lý.

Không phải báo cáo nào cũng cần tất cả vai trò. Lỗi UI đơn giản có thể chỉ cần QA và developer; lỗi chỉ xuất hiện trên CI có thể cần thêm người sở hữu runner hoặc môi trường.

Một agenda ngắn có thể gồm:

1. Xem báo cáo mới và kiểm tra tính đầy đủ.
2. Xác nhận phân loại: product, test, data, environment, flaky hay chưa rõ.
3. Xem bằng chứng và khả năng tái hiện.
4. Đánh giá severity, priority và ảnh hưởng đến release.
5. Tìm báo cáo trùng hoặc defect liên quan.
6. Chốt owner, hành động tiếp theo, hạn phản hồi và điều kiện đóng.

Không dành cả buổi họp để tranh luận nguyên nhân khi chưa có bằng chứng. Nếu cần điều tra sâu, tạo một action item có người phụ trách và thời hạn cập nhật; sau đó đưa kết quả trở lại triage.

## 6. Tìm báo cáo trùng một cách có kiểm soát

Hai báo cáo có tiêu đề giống nhau chưa chắc là cùng một lỗi; hai tiêu đề khác nhau có thể mô tả cùng một nguyên nhân. Trước khi đánh dấu duplicate, so sánh nội dung kỹ thuật và điều kiện xảy ra.

Các tín hiệu hữu ích gồm:

- Cùng component, endpoint, màn hình hoặc luồng nghiệp vụ.
- Cùng exception type, error code hoặc phần stack trace đặc trưng.
- Cùng bước tái hiện và kết quả thực tế.
- Cùng commit, build, phiên bản hoặc thời điểm bắt đầu xuất hiện.
- Cùng request ID, trace, log signature hoặc tài nguyên gây lỗi khi có thể liên kết.
- Cùng điều kiện môi trường, dữ liệu, quyền và cấu hình.
- Cùng nguyên nhân gốc đã được xác nhận hoặc cùng thay đổi mã được xác định là nguồn gây lỗi.

Tiêu đề, nhãn và từ khóa chỉ dùng để tìm ứng viên. Không tự động gộp chỉ vì hai báo cáo có cùng cụm từ như “timeout”, “login failed” hoặc cùng một exception phổ biến.

Quy trình tìm kiếm đề xuất:

1. Tìm theo component, chức năng và cụm từ mô tả hành vi.
2. Tìm theo error code, exception type, stack frame hoặc endpoint.
3. Lọc theo phiên bản, build, môi trường và khoảng thời gian.
4. Mở báo cáo ứng viên và so sánh bước tái hiện, expected/actual, dữ liệu và bằng chứng.
5. Xác định cùng nguyên nhân, cùng biểu hiện hay chỉ có liên quan.
6. Nếu chưa đủ bằng chứng, gắn nhãn “possibly related” hoặc liên kết để điều tra; chưa đánh dấu duplicate.

## 7. Phân biệt duplicate, related và distinct

| Quyết định | Khi nào dùng | Cách quản lý |
|---|---|---|
| Duplicate | Hai báo cáo mô tả cùng một vấn đề đã được xác nhận hoặc cùng defect gốc | Chọn một báo cáo canonical; liên kết các báo cáo còn lại tới báo cáo đó |
| Related | Có liên quan về thành phần, nguyên nhân tiềm năng hoặc triệu chứng nhưng chưa chứng minh là cùng lỗi | Giữ ticket riêng và tạo liên kết quan hệ |
| Distinct | Nguyên nhân, điều kiện hoặc hành vi lỗi khác nhau | Quản lý như defect độc lập |
| Cannot reproduce | Chưa tái hiện được với bằng chứng hiện có | Ghi điều kiện đã thử, yêu cầu bổ sung hoặc theo dõi thêm; không coi là duplicate |
| Not a defect | Hành vi đúng theo yêu cầu hoặc test expectation sai | Đóng với lý do và bằng chứng, có thể tạo task sửa test/tài liệu |

Một nguyên nhân gốc có thể tạo nhiều triệu chứng khác nhau. Ví dụ một lỗi trong service xác thực có thể làm login thất bại, refresh token thất bại và API trả 401. Nếu các triệu chứng có tác động và cách xác minh khác nhau, có thể cần nhiều ticket liên kết tới một root-cause issue thay vì gộp hết thành một báo cáo không thể theo dõi từng luồng.

Ngược lại, hai báo cáo cùng hiển thị thông báo timeout có thể do hai nguyên nhân khác nhau: một request bị deadlock ở database, request còn lại bị DNS lỗi. Cùng triệu chứng không đủ để kết luận duplicate.

## 8. Chọn báo cáo canonical và liên kết báo cáo trùng

Khi xác nhận duplicate, chọn một báo cáo chính (canonical/master issue) làm nơi theo dõi trạng thái sửa. Nên ưu tiên báo cáo có:

- Bằng chứng tái hiện đầy đủ và ổn định.
- Phạm vi tác động, môi trường và phiên bản rõ ràng.
- Log, trace, stack trace và liên kết tới lần chạy CI liên quan.
- Lịch sử trao đổi, owner và quyết định triage đã được ghi nhận.
- Mô tả đủ rộng để đại diện vấn đề mà không xóa mất khác biệt quan trọng.

Trước khi đóng báo cáo duplicate, thực hiện:

1. Ghi ID của báo cáo canonical trong trường liên kết hoặc nội dung quan hệ.
2. Giữ nguyên người báo cáo, thời điểm, môi trường và bằng chứng riêng của báo cáo phụ.
3. Thông báo rõ báo cáo nào đang theo dõi việc sửa và nơi cập nhật trạng thái.
4. Ghi nhận số lượng báo cáo/khách hàng bị ảnh hưởng nếu có ý nghĩa.
5. Kiểm tra quy trình hệ thống để báo cáo phụ không bị tính nhầm là defect đã được sửa độc lập.

Không xóa báo cáo phụ hoặc sao chép toàn bộ nội dung vào báo cáo chính rồi bỏ mất nguồn gốc. Các báo cáo trùng có thể cho biết tần suất, phạm vi và mức độ ảnh hưởng lớn hơn dự kiến. Giữ các liên kết giúp nhóm truy vết được ai đã gặp vấn đề, ở phiên bản nào và bằng chứng nào hỗ trợ quyết định.

## 9. Ví dụ nhận diện báo cáo trùng

Giả sử có hai báo cáo:

**DEF-1842 – Thanh toán thẻ trả 504 khi xác nhận đơn**

- Môi trường: staging, build `2026.12.11.4`.
- Bước: tạo đơn, chọn thẻ thử nghiệm, xác nhận thanh toán.
- Kết quả: API `/payments/confirm` trả 504.
- Bằng chứng: trace `tr-91ab`, stack trace dừng tại `PaymentGatewayClient.waitForResult`.

**DEF-1870 – Checkout bị treo sau khi bấm Xác nhận**

- Môi trường: staging, cùng build `2026.12.11.4`.
- Bước: tạo đơn với cùng loại thẻ thử nghiệm, xác nhận thanh toán.
- Kết quả: giao diện chờ rồi hiển thị lỗi gateway timeout.
- Bằng chứng: request ID liên kết tới trace cùng endpoint và cùng exception signature.

Hai báo cáo có tiêu đề và góc nhìn khác nhau nhưng cùng build, bước nghiệp vụ, endpoint, trace và nguyên nhân được developer xác nhận. Có thể chọn một báo cáo làm canonical, ví dụ DEF-1842, rồi đánh dấu DEF-1870 là duplicate và liên kết về DEF-1842. Cần giữ ảnh giao diện và request ID riêng của DEF-1870 vì chúng chứng minh triệu chứng ở phía người dùng.

Nếu DEF-1870 xảy ra ở build khác, endpoint khác hoặc trace cho thấy lỗi DNS thay vì gateway client, cần giữ ticket riêng hoặc đánh dấu related cho đến khi có bằng chứng rõ ràng.

## 10. Giao tiếp quyết định và phân công trách nhiệm

Mỗi báo cáo sau triage cần có một trạng thái và một người chịu trách nhiệm tiếp theo. Ví dụ luồng trạng thái:

```text
New
  -> Triaged
      -> Assigned
      -> Need information
      -> Duplicate (linked to canonical issue)
      -> Cannot reproduce (with evidence and next action)
      -> Not a defect (with rationale)
  -> In progress
  -> Fixed / Ready for verification
  -> Verified
  -> Closed
```

Tên trạng thái có thể khác theo công cụ. Điều quan trọng là mỗi chuyển trạng thái có điều kiện rõ ràng:

- **New → Triaged:** báo cáo đủ thông tin để phân loại sơ bộ.
- **Triaged → Assigned:** đã có nhóm hoặc cá nhân nhận trách nhiệm.
- **Need information:** nêu rõ thông tin cần bổ sung và người cung cấp.
- **Duplicate:** đã xác định canonical issue và lưu liên kết.
- **Cannot reproduce:** ghi lại môi trường, phiên bản, dữ liệu và số lần đã thử; có quyết định theo dõi hoặc yêu cầu thêm bằng chứng.
- **Fixed / Ready for verification:** có commit/build chứa bản sửa và hướng xác minh.
- **Verified:** test xác nhận bản sửa trên điều kiện liên quan và regression cần thiết đã đạt.
- **Closed:** có bằng chứng xác minh hoặc lý do đóng hợp lệ.

Khi giao việc, tránh chỉ ghi tên nhóm chung. Cần có owner cụ thể hoặc vai trò chịu trách nhiệm, hành động kế tiếp và thời điểm cập nhật. Nếu defect thuộc nhiều thành phần, chọn một owner điều phối và tạo task phụ cho các nhóm liên quan.

## 11. Xác minh bản sửa và xử lý báo cáo trùng đang mở

Khi canonical issue được sửa, nhóm cần xác định những báo cáo liên kết nào cần xác minh lại. Không phải mọi duplicate đều có cùng khả năng tái hiện hoặc cùng phạm vi phiên bản.

Quy trình xác minh:

1. Ghi commit, build hoặc release chứa bản sửa.
2. Chạy test tái hiện nguyên nhân gốc và các test liên quan tới triệu chứng khác nhau.
3. Kiểm tra trên môi trường/phiên bản từng bị ảnh hưởng khi có thể.
4. Chạy regression test để xác nhận bản sửa không gây lỗi mới.
5. Cập nhật canonical issue với kết quả, log và artifact.
6. Thông báo kết quả cho các báo cáo phụ theo quy trình của nhóm và đóng chúng với liên kết canonical.

Nếu một báo cáo duplicate vẫn tái hiện sau bản sửa, không ép đóng theo trạng thái của canonical. Mở lại hoặc tạo defect mới có liên kết, ghi rõ build, môi trường và bằng chứng cho thấy vấn đề còn tồn tại hoặc có nguyên nhân khác.

## 12. Các sai lầm thường gặp khi triage

- **Gộp theo tiêu đề:** làm mất các lỗi khác nguyên nhân nhưng dùng từ mô tả giống nhau.
- **Đóng duplicate mà không liên kết:** người báo cáo không biết defect gốc ở đâu và nhóm mất dữ liệu về phạm vi ảnh hưởng.
- **Đóng vì không tái hiện một lần:** bỏ qua lỗi phụ thuộc thời gian, tải, dữ liệu hoặc thứ tự.
- **Nhầm severity với priority:** làm sai thứ tự xử lý hoặc đánh giá thấp tác động.
- **Không có owner:** báo cáo được thảo luận nhưng không có ai chịu trách nhiệm cho bước tiếp theo.
- **Chỉ lưu log của báo cáo chính:** mất bằng chứng riêng từ các môi trường và người báo cáo khác nhau.
- **Đóng toàn bộ duplicate khi canonical được đánh dấu fixed:** bỏ qua khác biệt phiên bản hoặc triệu chứng chưa được xác minh.
- **Triage quá lâu khi thiếu dữ liệu:** cuộc họp tranh luận thay cho việc giao action item cụ thể.
- **Dùng retry làm tiêu chí đóng:** che giấu flaky test và mất bằng chứng lần thất bại ban đầu.

## 13. Mẫu ghi nhận kết quả triage

Có thể dùng mẫu sau trong công cụ quản lý defect hoặc biên bản triage:

```text
Defect ID:
Summary:
Classification: Product / Test / Data / Environment / Flaky / Other
Severity:
Priority:
Affected component:
Affected version/build:
Affected environment:
Reproduction status: Reproducible / Intermittent / Not reproduced / Unknown
Reproduction steps:
Expected result:
Actual result:
Evidence: logs / trace / screenshot / test report / run ID
Duplicate check: No match / Duplicate of <ID> / Related to <ID>
Canonical issue (if duplicate):
Impact and workaround:
Owner:
Next action:
Due/update time:
Decision and rationale:
Verification criteria:
```

Không nhất thiết mọi trường đều bắt buộc với mọi loại defect. Tuy nhiên, các trường phân loại, tác động, owner, bước tiếp theo và quyết định duplicate cần được điền trước khi kết thúc triage.

## 14. Chỉ số theo dõi chất lượng triage

Để cải thiện quy trình, theo dõi một số chỉ số theo thời gian:

| Chỉ số | Cách hiểu | Dùng để phát hiện |
|---|---|---|
| Time to triage | Thời gian từ khi báo cáo được tạo đến khi có phân loại/owner | Hàng đợi báo cáo hoặc thiếu người triage |
| Time to assign | Thời gian đến khi có owner nhận trách nhiệm | Vấn đề về ownership hoặc phân tuyến |
| Time to reproduce | Thời gian để xác nhận có thể tái hiện | Chất lượng bằng chứng, môi trường và dữ liệu |
| Duplicate rate | Tỷ lệ báo cáo được xác nhận là trùng | Mức độ trùng lặp trong báo cáo và khả năng tìm kiếm |
| Reopen rate | Tỷ lệ defect bị mở lại sau khi đóng | Chất lượng sửa, tiêu chí xác minh hoặc quyết định đóng |
| Aging by severity | Tuổi của defect theo mức nghiêm trọng | Lỗi quan trọng bị tồn đọng |
| Missing-information rate | Tỷ lệ báo cáo phải yêu cầu bổ sung dữ liệu | Chất lượng form và hướng dẫn báo lỗi |

Không tối ưu một chỉ số riêng lẻ bằng cách tạo hành vi sai lệch. Ví dụ, giảm time to triage bằng cách đánh dấu mọi báo cáo là duplicate hoặc cannot reproduce sẽ làm số liệu đẹp nhưng chất lượng quyết định giảm. Nên kết hợp thời gian với tỷ lệ mở lại, độ đầy đủ bằng chứng và kết quả xác minh.

## 15. Checklist triage và xử lý báo cáo trùng

- [ ] Báo cáo có bước tái hiện, expected/actual, phiên bản và môi trường.
- [ ] Log và artifact đã được kiểm tra, làm sạch thông tin nhạy cảm.
- [ ] Đã phân biệt product defect với test/data/environment/configuration issue.
- [ ] Severity và priority được đánh giá theo tiêu chí của nhóm.
- [ ] Có owner, hành động tiếp theo và thời điểm cập nhật.
- [ ] Đã tìm báo cáo tương tự theo component, triệu chứng, error signature và phiên bản.
- [ ] Duplicate được xác nhận bằng bằng chứng, không chỉ dựa vào tiêu đề.
- [ ] Đã phân biệt duplicate, related và distinct.
- [ ] Báo cáo canonical giữ bằng chứng chính; báo cáo phụ vẫn giữ nguồn gốc và liên kết.
- [ ] Các báo cáo liên kết được xác minh theo phiên bản và điều kiện bị ảnh hưởng.
- [ ] Bản sửa có test xác nhận và regression evidence trước khi đóng.
- [ ] Quyết định triage, lý do và thay đổi trạng thái được lưu để truy vết.

## Kết luận

Triage hiệu quả cần sự phối hợp giữa QA, phát triển, vận hành và đại diện nghiệp vụ khi cần. Chuẩn hóa báo cáo, phân loại đúng, đánh giá severity/priority và giao owner rõ ràng giúp vấn đề tiến tới hành động cụ thể. Xử lý duplicate phải dựa trên bằng chứng về hành vi, điều kiện và nguyên nhân; báo cáo phụ cần được liên kết với một canonical issue nhưng vẫn giữ thông tin về người báo cáo, môi trường và tác động riêng. Khi quyết định, bản sửa và xác minh đều được ghi nhận, nhóm tránh điều tra lặp lại và giữ được lịch sử lỗi có thể truy vết.
