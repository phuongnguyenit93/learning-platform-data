# Quy trình chuẩn bị, kiểm tra sẵn sàng, chạy và tổng kết

Một đợt kiểm thử có giá trị khi nhóm biết rõ đang kiểm tra phiên bản nào, trong điều kiện nào, bằng dữ liệu nào, kết quả được ghi nhận ra sao và có thể tái lập khi cần. Vì vậy, thực thi kiểm thử không chỉ là khởi chạy một bộ test rồi đếm số ca thành công. Đó là một chu trình có chuẩn bị, cổng kiểm tra sẵn sàng, thực thi có kiểm soát, thu thập bằng chứng, phân tích thất bại, xử lý defect và tổng kết.

Trong vận hành kiểm thử, chu trình này kết nối công việc của tester, developer, người quản lý môi trường và pipeline CI/CD. Mỗi giai đoạn cần tạo ra đầu ra đủ rõ để người tiếp nhận có thể tiếp tục công việc mà không phải suy đoán. Bài học trình bày cách tổ chức chu trình từ đầu đến cuối, đồng thời chỉ ra cách giữ kết quả có thể tái lập và truy vết.

## 1. Nhìn tổng thể chu trình thực thi

Một chu trình tiêu chuẩn gồm sáu giai đoạn liên tiếp:

1. **Xác định phạm vi và mục tiêu:** làm rõ phiên bản, tính năng, loại kiểm thử, rủi ro và tiêu chí hoàn tất.
2. **Chuẩn bị:** thiết lập môi trường, dữ liệu, cấu hình, tài khoản, test case và công cụ quan sát.
3. **Kiểm tra sẵn sàng:** xác minh các điều kiện đầu vào trước khi tiêu tốn thời gian chạy test.
4. **Thực thi và ghi bằng chứng:** chạy theo thứ tự có chủ đích, ghi nhận kết quả và lưu dấu vết.
5. **Phân tích và xử lý:** phân loại thất bại, tạo và theo dõi defect, kiểm tra bản sửa, chạy hồi quy và điều tra flaky test.
6. **Tổng kết và bảo trì:** báo cáo trạng thái, lưu hồ sơ, ghi nhận rủi ro còn lại và cải thiện test suite cho lần chạy sau.

| Giai đoạn | Câu hỏi cần trả lời | Đầu ra tối thiểu |
|---|---|---|
| Xác định phạm vi | Kiểm tra điều gì, trên bản dựng nào, theo tiêu chí nào? | Phạm vi, mục tiêu, tiêu chí vào/ra |
| Chuẩn bị | Môi trường, dữ liệu và cấu hình đã được thiết lập chưa? | Môi trường và bộ dữ liệu đã xác định |
| Sẵn sàng | Có đủ điều kiện để kết quả đáng tin cậy không? | Kết luận sẵn sàng hoặc danh sách blocker |
| Thực thi | Test nào đã chạy và kết quả là gì? | Run ID, kết quả, log và bằng chứng |
| Phân tích | Thất bại đến từ sản phẩm hay điều kiện kiểm thử? | Phân loại, defect, kết quả retest và regression |
| Tổng kết | Có thể chấp nhận bản dựng trong phạm vi đã kiểm tra không? | Báo cáo, rủi ro còn lại và hồ sơ truy vết |

Các giai đoạn có thể lặp lại. Ví dụ, khi môi trường mất ổn định ở giữa đợt chạy, nhóm cần khôi phục môi trường và đánh giá lại readiness trước khi tiếp tục. Khi developer sửa defect, nhóm thực hiện retest và hồi quy các vùng có liên quan. Mỗi lần chạy lại cần có dấu nhận diện riêng để không làm mất lịch sử của lần chạy trước.

## 2. Xác định phạm vi và chuẩn bị đợt kiểm thử

### 2.1. Chốt mục tiêu và phạm vi

Trước khi cấu hình môi trường, người phụ trách đợt kiểm thử cần thống nhất các thông tin sau:

- **Đối tượng kiểm thử:** tên dịch vụ hoặc thành phần, phiên bản, build number, commit hoặc release candidate.
- **Mục tiêu:** xác minh chức năng mới, kiểm tra tích hợp, đánh giá bản sửa, chạy hồi quy hay xác nhận điều kiện phát hành.
- **Phạm vi bao gồm:** tính năng, luồng nghiệp vụ, API, nền tảng, trình duyệt hoặc cấu hình cần kiểm tra.
- **Phạm vi loại trừ:** phần chưa triển khai, phụ thuộc chưa sẵn sàng hoặc loại kiểm thử không nằm trong đợt này. Lý do loại trừ cần được ghi lại.
- **Rủi ro ưu tiên:** luồng có tác động lớn, thay đổi nhiều, có lịch sử lỗi hoặc phụ thuộc phức tạp.
- **Tiêu chí vào và ra:** điều kiện để bắt đầu, điều kiện để kết thúc và ngưỡng chấp nhận kết quả.

Phạm vi phải gắn với một bản dựng cụ thể. Cụm từ như “bản mới nhất” không đủ để truy vết vì bản dựng có thể thay đổi trong lúc nhóm đang kiểm thử. Nếu mã nguồn hoặc cấu hình thay đổi giữa hai lần chạy, hãy tạo một lần chạy mới và ghi nhận định danh mới.

Tiêu chí vào thường yêu cầu bản dựng đã được triển khai, các phụ thuộc chính hoạt động, test case quan trọng đã sẵn sàng và dữ liệu kiểm thử có thể sử dụng. Tiêu chí ra có thể yêu cầu hoàn tất các test bắt buộc, không còn defect nghiêm trọng chưa được chấp nhận, các thất bại đã được phân loại và rủi ro còn lại đã được người có thẩm quyền xem xét. Tiêu chí phải phù hợp với mức rủi ro của sản phẩm; không nên đặt một tỷ lệ pass chung rồi xem đó là bằng chứng duy nhất về chất lượng.

### 2.2. Lập thứ tự chạy

Thứ tự chạy nên phát hiện vấn đề nghiêm trọng sớm và sử dụng tài nguyên hợp lý. Một thứ tự thường dùng là:

1. Kiểm tra khói (smoke test) để xác minh bản dựng và các luồng cốt lõi có thể hoạt động.
2. Kiểm thử chức năng cho phần thay đổi và các luồng liên quan trực tiếp.
3. Kiểm thử tích hợp để xác minh trao đổi dữ liệu giữa các thành phần.
4. Kiểm thử hồi quy theo vùng ảnh hưởng và mức rủi ro.
5. Kiểm thử thăm dò hoặc các kiểm tra bổ sung theo tín hiệu phát sinh trong lúc chạy.

Đây là thứ tự tham khảo, không phải lịch cố định cho mọi dự án. Ví dụ, nếu mục tiêu của đợt chạy chỉ là xác nhận một bản sửa nhỏ, nhóm có thể chạy smoke test liên quan, retest defect và một tập hồi quy có mục tiêu. Với bản phát hành lớn, phạm vi hồi quy thường rộng hơn.

Mỗi test case nên có mã định danh, mục đích, điều kiện tiên quyết, dữ liệu đầu vào, các bước thực hiện và kết quả mong đợi. Test case tự động cũng cần chỉ ra assertion nào quyết định pass hoặc fail. Một thông báo “test failed” mà không có bước, điều kiện và kết quả mong đợi sẽ gây khó khăn khi điều tra.

### 2.3. Chuẩn bị môi trường

Môi trường kiểm thử cần phản ánh đủ các điều kiện có thể ảnh hưởng đến hành vi đang được kiểm tra. Ghi lại tối thiểu:

- Phiên bản ứng dụng, service, schema cơ sở dữ liệu và các dependency quan trọng.
- Loại môi trường, địa chỉ dịch vụ hoặc định danh deployment cần thiết để nhận diện môi trường.
- Trạng thái migration, cấu hình mạng, quyền truy cập và kết nối đến hệ thống phụ thuộc.
- Feature flag, biến cấu hình, giới hạn tài nguyên và chế độ chạy.
- Phiên bản runtime, hệ điều hành, trình duyệt, driver, test runner và thư viện kiểm thử khi chúng có ảnh hưởng.
- Cách khởi tạo, làm sạch và khôi phục môi trường sau khi chạy.

Không nên giả định môi trường đã đúng chỉ vì ứng dụng trả về trang chủ hoặc endpoint health check thành công. Health check cơ bản có thể không xác minh được kết nối cơ sở dữ liệu, hàng đợi, dịch vụ thanh toán giả lập hoặc quyền của tài khoản kiểm thử. Hãy kiểm tra các phụ thuộc thực sự cần cho phạm vi đợt chạy.

Nếu nhiều nhóm dùng chung môi trường, cần thống nhất khung thời gian, quyền thay đổi dữ liệu và cách thông báo khi có deployment. Một lần triển khai khác trong lúc test đang chạy có thể làm cho kết quả không còn đại diện cho cùng một bản dựng.

### 2.4. Chuẩn bị dữ liệu và cấu hình

Dữ liệu kiểm thử phải đáp ứng được các trường hợp hợp lệ, không hợp lệ, biên và các trạng thái nghiệp vụ cần xác minh. Với mỗi tập dữ liệu, ghi lại nguồn tạo, cách nạp, điều kiện ban đầu và cách dọn dẹp. Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh; không đưa thông tin bí mật hay dữ liệu cá nhân thật vào log, ảnh chụp hoặc báo cáo nếu không có căn cứ và biện pháp bảo vệ phù hợp.

Một test case cần có dữ liệu độc lập hoặc cơ chế khôi phục trạng thái rõ ràng. Nếu test A tạo một đơn hàng và test B giả định đơn hàng đó tồn tại, thứ tự chạy có thể làm thay đổi kết quả. Quan hệ phụ thuộc như vậy phải được khai báo và kiểm soát. Khi chạy song song, mỗi worker nên dùng dữ liệu hoặc namespace riêng để tránh ghi đè lẫn nhau.

Cấu hình cũng là một phần của đầu vào kiểm thử. Hãy ghi nhận múi giờ, locale, feature flag, biến môi trường, giới hạn timeout, mức song song, số lần retry và random seed nếu công cụ có sử dụng. Thông tin xác thực nên được lấy từ kho bí mật hoặc cơ chế cấp quyền của pipeline; chỉ ghi tên tham chiếu hoặc phiên bản cấu hình vào hồ sơ, không ghi giá trị bí mật.

## 3. Kiểm tra sẵn sàng trước khi chạy

Readiness là một cổng quyết định. Mục tiêu của nó là xác nhận điều kiện chạy đã đủ ổn định để kết quả có ý nghĩa. Nhóm nên kiểm tra theo danh sách có thể đánh dấu và lưu bằng chứng, thay vì dựa vào nhận định miệng.

| Hạng mục | Cách xác minh | Nếu không đạt |
|---|---|---|
| Bản dựng | Đối chiếu build, commit hoặc release ID với phạm vi đã duyệt | Dừng và triển khai đúng bản dựng |
| Môi trường | Kiểm tra health, dependency và trạng thái migration | Ghi blocker, khôi phục rồi kiểm tra lại |
| Cấu hình | Đối chiếu feature flag, biến cấu hình, quyền và phiên bản runtime | Sửa cấu hình và lưu phiên bản đã dùng |
| Dữ liệu | Kiểm tra dữ liệu tồn tại, đúng trạng thái và có thể reset | Tạo lại hoặc khôi phục tập dữ liệu |
| Tài khoản | Xác minh vai trò và quyền của tài khoản test | Cấp đúng quyền theo quy trình quản lý truy cập |
| Test assets | Kiểm tra test case, script, dependency và expected result | Sửa hoặc đánh dấu test chưa sẵn sàng |
| Quan sát | Xác minh log, metric, trace và nơi lưu artifact | Khôi phục khả năng thu thập bằng chứng |
| Tài nguyên | Kiểm tra dung lượng, quota, kết nối và giới hạn chạy | Điều chỉnh tải hoặc lịch chạy |
| Phối hợp | Xác nhận không có deployment hoặc hoạt động xung đột | Thống nhất lịch và quyền sử dụng môi trường |

Kết quả readiness nên được ghi rõ là **READY**, **READY WITH RISK** hoặc **BLOCKED**. READY nghĩa là các điều kiện bắt buộc đã đạt. READY WITH RISK chỉ phù hợp khi sai khác đã được mô tả, có đánh giá tác động và được người có thẩm quyền chấp nhận. BLOCKED nghĩa là có điều kiện bắt buộc chưa đạt; không nên khởi chạy đợt test chính thức rồi diễn giải các lỗi do môi trường thành lỗi sản phẩm.

Một blocker cần có mô tả, bằng chứng, người phụ trách và điều kiện để gỡ. Sau khi xử lý, chỉ kiểm tra lại các hạng mục bị ảnh hưởng và các phụ thuộc liên quan, nhưng phải lưu thời điểm và kết quả xác minh mới. Nếu môi trường hoặc bản dựng đã thay đổi đáng kể, hãy thực hiện lại readiness trên toàn bộ các điều kiện liên quan.

## 4. Thực thi và thu thập bằng chứng

### 4.1. Tạo định danh cho lần chạy

Mỗi lần thực thi cần có một Run ID duy nhất. Hồ sơ lần chạy nên chứa:

- Run ID, thời điểm bắt đầu và kết thúc, người hoặc pipeline khởi chạy.
- Phiên bản ứng dụng, commit, build và định danh môi trường.
- Phiên bản test suite, cấu hình, dữ liệu hoặc seed dữ liệu.
- Bộ lọc test, thứ tự chạy, mức song song và chính sách retry.
- Kết quả từng test, log, ảnh chụp, trace, báo cáo và liên kết đến artifact.

Run ID giúp liên kết kết quả với đúng bản dựng và bộ điều kiện. Khi chạy lại một test để điều tra, hãy ghi thành lần chạy bổ sung hoặc attempt có liên kết với lần chạy gốc. Không thay kết quả cũ bằng kết quả mới vì điều đó xóa mất thông tin về tính không ổn định.

### 4.2. Chạy theo kế hoạch và theo dõi tiến trình

Khởi chạy smoke test trước để phát hiện lỗi triển khai hoặc lỗi môi trường diện rộng. Khi smoke test không đạt, hãy xem xét dừng các nhóm test phụ thuộc để tránh tạo ra hàng loạt kết quả nhiễu. Nếu smoke test đạt, tiếp tục các nhóm theo thứ tự và phạm vi đã thống nhất.

Trong lúc chạy, theo dõi tỷ lệ hoàn tất, thời gian thực thi, tài nguyên, lỗi hệ thống và trạng thái các dependency. Nếu chạy song song, theo dõi cả giới hạn kết nối, quota và xung đột dữ liệu. Khi một nhóm test bị dừng giữa chừng, ghi rõ test nào chưa chạy; không gộp chúng vào nhóm pass hoặc fail.

Kết quả từng test nên dùng các trạng thái nhất quán:

- **PASS:** kết quả thực tế đáp ứng đầy đủ kết quả mong đợi.
- **FAIL:** kết quả thực tế khác kết quả mong đợi và có bằng chứng đủ để điều tra.
- **BLOCKED:** không thể thực hiện do thiếu điều kiện hoặc phụ thuộc.
- **SKIPPED:** được chủ động loại khỏi lần chạy theo quy tắc đã ghi nhận.
- **INCONCLUSIVE:** đã thực hiện nhưng bằng chứng chưa đủ để kết luận.

Không nên đánh dấu một test là PASS chỉ vì tiến trình kết thúc với mã thoát bằng 0 nếu test runner không xác nhận tất cả assertion. Tương tự, một test bị timeout do môi trường mất kết nối có thể cần phân loại BLOCKED hoặc INCONCLUSIVE sau khi điều tra, thay vì lập tức kết luận sản phẩm có defect.

### 4.3. Lưu bằng chứng có thể truy vết

Bằng chứng phải giúp người khác hiểu điều gì đã xảy ra mà không cần tái hiện ngay lập tức. Tùy loại kiểm thử, bằng chứng có thể gồm:

- Log của ứng dụng, test runner và dịch vụ phụ thuộc.
- Ảnh chụp màn hình hoặc video ngắn cho lỗi giao diện.
- Request/response, trace ID hoặc bản ghi sự kiện cho lỗi API và tích hợp.
- Kết quả truy vấn hoặc snapshot dữ liệu đã loại bỏ thông tin nhạy cảm.
- Metric về thời gian phản hồi, tài nguyên hoặc hàng đợi.
- Báo cáo test runner, stack trace, cấu hình và thông tin deployment.

Mỗi artifact cần liên kết với Run ID và test ID. Ghi thời điểm, múi giờ và tương quan request nếu có. Không chỉ lưu một ảnh chụp mà thiếu ngữ cảnh về bước đã thực hiện. Không đưa token, mật khẩu, cookie phiên hoặc dữ liệu cá nhân vào artifact. Thiết lập quyền truy cập và thời hạn lưu phù hợp với chính sách của dự án.

## 5. Phân tích thất bại và quản lý defect

### 5.1. Phân loại trước khi kết luận

Một test thất bại là tín hiệu cần điều tra, chưa tự động đồng nghĩa với defect của sản phẩm. Trước khi tạo defect, hãy xác định nhóm nguyên nhân có khả năng nhất:

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Defect sản phẩm | Hành vi thực tế sai với yêu cầu; có thể tái hiện trong điều kiện hợp lệ | Ghi defect với bước tái hiện và bằng chứng |
| Defect test | Assertion sai, selector lỗi, dữ liệu kỳ vọng không đúng hoặc test không độc lập | Sửa test, xác minh lại rồi chạy lại |
| Môi trường | Service ngừng, mạng lỗi, tài nguyên cạn hoặc dependency không sẵn sàng | Khôi phục môi trường và đánh giá phạm vi bị ảnh hưởng |
| Dữ liệu | Thiếu bản ghi, trạng thái sai, dữ liệu dùng chung bị thay đổi | Khôi phục hoặc tạo dữ liệu đúng điều kiện |
| Cấu hình | Sai flag, quyền, endpoint, timeout hoặc phiên bản | Sửa cấu hình, lưu dấu thay đổi và chạy lại có kiểm soát |
| Flaky test | Cùng đầu vào và bản dựng nhưng kết quả lúc đạt lúc không | Điều tra tính không xác định và độ cô lập của test |

Quy trình điều tra nên bắt đầu bằng việc giữ nguyên bằng chứng của lần thất bại đầu tiên. Sau đó kiểm tra log, trace, trạng thái môi trường, dữ liệu và thay đổi gần nhất. Có thể chạy lại để thu thập thêm tín hiệu, nhưng cần ghi rõ đó là attempt chẩn đoán. Nếu lần chạy lại thành công, kết quả ban đầu vẫn phải được giữ và test cần được xem xét về độ ổn định.

Khi có thể tái hiện, hãy thực hiện với cùng build, cấu hình và dữ liệu. Nếu không thể tái hiện, ghi lại khác biệt giữa hai lần chạy và các yếu tố chưa kiểm soát. Tránh thay đổi nhiều biến cùng lúc vì sẽ khó xác định nguyên nhân.

### 5.2. Tạo defect đủ thông tin

Một defect có thể hành động được cần tối thiểu:

- Tiêu đề mô tả hành vi sai và điều kiện quan trọng.
- Môi trường, phiên bản, build hoặc commit liên quan.
- Điều kiện tiên quyết, dữ liệu và các bước tái hiện cụ thể.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất tái hiện, phạm vi ảnh hưởng và mức độ nghiêm trọng.
- Run ID, test ID, log, trace, ảnh chụp hoặc artifact liên quan.
- Thông tin bổ sung đã loại trừ, chẳng hạn trạng thái dependency hoặc cấu hình.

**Severity** mô tả mức tác động của lỗi đến hệ thống hoặc người dùng. **Priority** mô tả thứ tự cần xử lý theo kế hoạch và nguồn lực. Hai thuộc tính có liên quan nhưng không đồng nghĩa: một lỗi có severity cao thường cần ưu tiên cao, song quyết định cuối cùng còn phụ thuộc phạm vi phát hành, khả năng giảm thiểu và rủi ro kinh doanh.

Trạng thái defect thường đi qua các bước như New, Triaged, In Progress, Fixed, Ready for Retest, Verified và Closed. Tên trạng thái tùy công cụ quản lý, nhưng cần thống nhất ý nghĩa và điều kiện chuyển trạng thái. Nếu không tái hiện được hoặc không phải lỗi sản phẩm, hãy đóng theo trạng thái phù hợp và ghi lý do; không xóa dấu vết của lần phát hiện.

### 5.3. Retest và kiểm thử hồi quy

Retest xác minh lỗi đã báo có được sửa hay chưa. Hãy chạy lại đúng kịch bản tái hiện trên bản dựng chứa bản sửa và xác nhận kết quả mong đợi. Nếu vẫn thất bại, cập nhật defect bằng bằng chứng mới và chuyển lại cho người xử lý.

Kiểm thử hồi quy kiểm tra xem thay đổi có làm hỏng hành vi vốn đang hoạt động hay không. Phạm vi hồi quy nên dựa trên vùng mã thay đổi, luồng dữ liệu, dependency, giao diện liên quan và lịch sử lỗi. Một bản sửa ở phần tính giá có thể cần kiểm tra lại tính toán, thuế, giảm giá, tổng đơn hàng và các API sử dụng cùng quy tắc. Không nên chỉ chạy lại đúng một test đã thất bại rồi kết luận toàn bộ vùng chức năng an toàn.

Kết quả retest và regression phải gắn với build mới. Khi bản sửa được triển khai, môi trường có thể thay đổi; do đó cần xác minh lại các điều kiện readiness bị tác động trước khi chạy. Chỉ đóng defect sau khi bằng chứng cho thấy bản sửa đáp ứng điều kiện xác minh và không còn vấn đề liên quan chưa được xử lý.

## 6. Xử lý flaky test và bảo trì test suite

Flaky test là test có kết quả không ổn định giữa các lần chạy trong điều kiện được cho là tương đương. Hiện tượng này làm giảm độ tin cậy của pipeline: nhóm có thể bỏ qua lỗi thật vì nghĩ đó là nhiễu, hoặc mất thời gian điều tra các cảnh báo không tái hiện.

Nguyên nhân thường gặp gồm:

- Phụ thuộc vào thời gian cố định, sleep tùy ý hoặc thứ tự thực thi.
- Dùng chung dữ liệu, tài khoản, file hoặc tài nguyên giữa các test.
- Chờ điều kiện bất đồng bộ không đúng cách.
- Phụ thuộc mạng hoặc dịch vụ bên ngoài thiếu cơ chế kiểm soát.
- Dùng random data mà không lưu seed hoặc không thể tái tạo.
- Test dựa vào trạng thái còn sót lại từ lần chạy trước.
- Selector giao diện không ổn định hoặc assertion quá nhạy với thay đổi trình bày.

Khi nghi ngờ flaky test, giữ lại lịch sử các lần chạy, so sánh build, môi trường, thời gian, seed và log. Thử chạy lặp có kiểm soát để đo tần suất, nhưng không dùng retry vô hạn để biến fail thành pass. Cách sửa bền vững thường là chờ theo điều kiện thực tế, cô lập dữ liệu, làm rõ dependency, kiểm soát thời gian và random seed, hoặc thay assertion dựa trên tín hiệu ổn định hơn.

Nếu phải tạm cách ly test để giữ pipeline hoạt động, cần ghi lý do, người phụ trách, ngày cách ly, ticket theo dõi và thời hạn xem xét. Test bị cách ly vẫn phải xuất hiện trong báo cáo chất lượng suite; không được biến việc cách ly thành cách che giấu lỗi. Chỉ đưa test trở lại gate bắt buộc sau khi nguyên nhân đã được xử lý và test đạt qua các lần chạy xác minh phù hợp.

Bảo trì test suite là công việc liên tục. Nhóm nên định kỳ:

- Xóa hoặc cập nhật test trùng lặp, lỗi thời và không còn đại diện cho yêu cầu.
- Sửa test có thời gian chạy dài bất thường hoặc phụ thuộc không cần thiết.
- Kiểm tra dữ liệu test, fixture, tài khoản và cơ chế cleanup.
- Theo dõi tỷ lệ flaky, tỷ lệ pass, thời gian chạy và số test bị quarantine.
- Cập nhật test khi API, schema, giao diện hoặc quy tắc nghiệp vụ thay đổi.
- Kiểm tra chất lượng báo cáo và khả năng truy cập artifact trong CI/CD.

### 6.1. Tổ chức test trong CI/CD

Pipeline nên phân tầng theo tốc độ phản hồi và mức rủi ro. Ví dụ:

| Điểm kích hoạt | Nhóm kiểm thử phù hợp | Mục tiêu |
|---|---|---|
| Mỗi pull request | Lint, unit test và smoke test nhanh | Phát hiện lỗi sớm trước khi hợp nhất |
| Sau khi triển khai lên môi trường tích hợp | Integration test và API test | Xác minh hợp đồng và tương tác giữa thành phần |
| Theo lịch hoặc sau thay đổi lớn | Bộ hồi quy rộng hơn | Phát hiện lỗi tích lũy và tương tác ít gặp |
| Trước phát hành | Bộ test theo tiêu chí release và các kiểm tra rủi ro cao | Cung cấp bằng chứng cho quyết định phát hành |

Quality gate phải có quy tắc rõ: nhóm test nào bắt buộc, điều kiện fail pipeline, cách xử lý test bị block và ai có quyền chấp nhận ngoại lệ. Nếu pipeline cho phép retry, hãy hiển thị cả kết quả ban đầu và kết quả retry. Một test chỉ pass sau retry vẫn là tín hiệu cần theo dõi.

Nên xuất artifact ngay cả khi pipeline thất bại, miễn là có thể làm an toàn. Đặt tên artifact có Run ID, build và nhóm test; bảo đảm log và báo cáo có thể truy cập từ job tương ứng. Việc giữ lại bằng chứng giúp developer điều tra mà không cần chạy lại toàn bộ pipeline.

## 7. Tổng kết và đóng đợt kiểm thử

Kết thúc thực thi không có nghĩa là kết thúc trách nhiệm. Người phụ trách cần đối chiếu kết quả với phạm vi và tiêu chí đã thống nhất, kiểm tra các test chưa chạy, phân loại thất bại, cập nhật defect và xác định rủi ro còn lại.

Một báo cáo tổng kết nên có:

1. **Thông tin nhận diện:** tên đợt chạy, Run ID, build, commit, môi trường và khoảng thời gian.
2. **Phạm vi:** tính năng, loại test, nền tảng và phần bị loại trừ có lý do.
3. **Mức độ hoàn tất:** tổng số test và số lượng PASS, FAIL, BLOCKED, SKIPPED, INCONCLUSIVE.
4. **Phân tích:** nhóm nguyên nhân thất bại, defect mới/còn mở, kết quả retest và hồi quy.
5. **Chất lượng suite:** test flaky, test cách ly, thời gian chạy và vấn đề hạ tầng ảnh hưởng kết quả.
6. **Bằng chứng:** liên kết đến báo cáo, log, trace, ảnh chụp và artifact theo quyền truy cập.
7. **Rủi ro còn lại:** tác động, phạm vi chưa được kiểm tra, biện pháp giảm thiểu và người chấp nhận rủi ro.
8. **Kết luận:** đạt, đạt có điều kiện hoặc chưa đạt theo tiêu chí đã thống nhất; nêu rõ căn cứ cho kết luận.

Không chỉ báo cáo một tỷ lệ pass. Ví dụ, 98% test pass vẫn có thể là kết quả không đạt nếu 2% còn lại thuộc luồng thanh toán cốt lõi. Ngược lại, một số test bị block do môi trường có thể không phản ánh defect sản phẩm, nhưng vẫn làm giảm mức độ bao phủ và cần được nêu rõ. Báo cáo cần phân biệt chất lượng sản phẩm với độ tin cậy của điều kiện kiểm thử.

Sau khi báo cáo, lưu hồ sơ theo quy tắc của dự án, cập nhật trạng thái defect và theo dõi các hành động còn mở. Thu hồi dữ liệu tạm, reset tài khoản hoặc môi trường khi cần, và xác nhận không còn tiến trình kiểm thử gây ảnh hưởng đến nhóm khác. Những bài học về môi trường, dữ liệu, thời gian chạy và flaky test nên được chuyển thành cải tiến cụ thể cho test suite hoặc pipeline.

## 8. Ví dụ thực tế: kiểm thử luồng tạo đơn hàng

Giả sử nhóm chuẩn bị kiểm thử một bản dựng mới của dịch vụ đặt hàng. Phạm vi gồm tạo đơn, áp dụng mã giảm giá và tính tổng tiền qua API. Mục tiêu là xác minh thay đổi về quy tắc giảm giá không làm sai tổng tiền hoặc ảnh hưởng đến luồng tạo đơn.

**Chuẩn bị:** nhóm chốt build và commit, tạo môi trường tích hợp, xác minh migration, cấu hình feature flag giảm giá và tạo tập dữ liệu tổng hợp gồm khách hàng, sản phẩm, tồn kho và mã giảm giá còn hiệu lực. Mỗi lần chạy có namespace dữ liệu riêng. Test case bao gồm đơn không giảm giá, mã hợp lệ, mã hết hạn, giá trị đơn ở ngưỡng tối thiểu và trường hợp tồn kho không đủ.

**Readiness:** nhóm kiểm tra endpoint, kết nối cơ sở dữ liệu, trạng thái tồn kho, quyền của tài khoản test và khả năng truy cập log. Build ID khớp kế hoạch, dữ liệu đã reset và không có deployment đồng thời nên đợt chạy được đánh dấu READY.

**Thực thi:** smoke test xác nhận dịch vụ có thể tạo đơn. Sau đó nhóm chạy các test API và hồi quy liên quan. Mỗi kết quả gắn với Run ID, test ID, request/response đã loại bỏ thông tin nhạy cảm và trace ID. Các test độc lập được chạy song song với dữ liệu tách biệt.

**Điều tra:** test áp dụng mã giảm giá hợp lệ trả về tổng tiền cao hơn kết quả mong đợi. Nhóm giữ lại request, response, log và trace; chạy lại cùng build và dữ liệu để xác định lỗi có tái hiện không. Lỗi tiếp tục xuất hiện, trong khi môi trường và dữ liệu vẫn đạt readiness. Nhóm tạo defect với công thức tính kỳ vọng, kết quả thực tế, bước tái hiện và liên kết Run ID. Sau khi developer sửa, nhóm triển khai build mới, kiểm tra readiness liên quan, retest trường hợp lỗi và chạy hồi quy cho đơn không giảm giá, mã hết hạn, ngưỡng tối thiểu và tồn kho.

**Tổng kết:** báo cáo nêu rõ build ban đầu và build đã sửa, kết quả của từng lần chạy, defect đã xác minh, phạm vi hồi quy và các test chưa chạy. Nếu tất cả test bắt buộc đạt và không còn rủi ro vượt ngưỡng chấp nhận, nhóm có thể kết luận đợt kiểm thử đạt theo tiêu chí đã đặt ra. Hồ sơ vẫn giữ cả lần chạy thất bại ban đầu để truy vết lịch sử thay đổi.

Ví dụ này cho thấy mỗi quyết định đều dựa trên một điều kiện và bằng chứng: readiness xác nhận đầu vào, Run ID xác định lần chạy, defect mô tả sai lệch, retest xác minh bản sửa và regression đánh giá tác động lan truyền.

## 9. Danh sách kiểm tra nhanh

### Trước khi chạy

- [ ] Đã xác định build, commit, phạm vi, mục tiêu và tiêu chí vào/ra.
- [ ] Môi trường và các dependency cần thiết đã được xác minh.
- [ ] Dữ liệu, tài khoản, quyền và cấu hình đã sẵn sàng.
- [ ] Test case, script, expected result và thứ tự chạy đã được rà soát.
- [ ] Log, metric, trace và nơi lưu artifact đã hoạt động.
- [ ] Không có hoạt động khác làm thay đổi môi trường trong lúc chạy.
- [ ] Readiness đã được ghi là READY hoặc READY WITH RISK có người chấp nhận.

### Trong khi chạy

- [ ] Mỗi lần chạy có Run ID và nhận diện được build, môi trường, cấu hình.
- [ ] Kết quả từng test được ghi bằng trạng thái nhất quán.
- [ ] Artifact liên kết với Run ID và test ID.
- [ ] Thất bại đầu tiên được giữ lại trước khi chạy lại để điều tra.
- [ ] Test bị block, skip hoặc dừng giữa chừng được ghi rõ.

### Sau khi chạy

- [ ] Thất bại đã được phân loại theo nguyên nhân có bằng chứng.
- [ ] Defect có bước tái hiện, kết quả mong đợi/thực tế và artifact liên quan.
- [ ] Bản sửa đã được retest và vùng ảnh hưởng đã được hồi quy.
- [ ] Flaky test và test bị cách ly có người phụ trách, lý do và thời hạn xem xét.
- [ ] Báo cáo thể hiện phạm vi, kết quả, defect, độ bao phủ và rủi ro còn lại.
- [ ] Hồ sơ đã được lưu; dữ liệu và môi trường tạm đã được xử lý theo quy định.

Một chu trình thực thi tốt để lại ba thứ có thể kiểm chứng: điều kiện chạy được mô tả rõ, kết quả gắn với bằng chứng và quyết định cuối cùng có căn cứ. Khi duy trì được ba yếu tố này qua từng đợt chạy, nhóm có thể tái lập sự cố, đánh giá bản sửa đáng tin cậy và cải thiện test suite trong CI/CD theo thời gian.
