# Thực thi và bảo trì kiểm thử là gì trong vòng đời phần mềm

**Thực thi và bảo trì kiểm thử** là hoạt động tổ chức một đợt kiểm thử có kiểm soát, thu thập bằng chứng đủ tin cậy để đánh giá phần mềm, xử lý kết quả và giữ cho bộ kiểm thử tiếp tục hữu ích khi sản phẩm thay đổi. Đây là phần vận hành của dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: từ chuẩn bị môi trường, dữ liệu và cấu hình đến chạy kiểm thử, phân tích thất bại, quản lý defect, kiểm thử hồi quy và bảo trì test suite trong CI/CD.

Một ca kiểm thử được thiết kế tốt vẫn có thể cho kết quả sai lệch nếu chạy trên môi trường không phù hợp, dùng dữ liệu không xác định, thiếu cấu hình hoặc không lưu lại bằng chứng. Tương tự, một bộ kiểm thử từng hoạt động ổn định có thể trở nên chậm, lỗi thời hoặc thường xuyên thất bại giả khi giao diện, API, dữ liệu và kiến trúc thay đổi. Vì vậy, thực thi và bảo trì phải được quản lý như một chu trình liên tục, có thể tái lập và truy vết.

## 1. Vai trò trong vòng đời phát triển phần mềm

Hoạt động kiểm thử thường trải qua các bước liên kết với nhau:

1. Phân tích yêu cầu và rủi ro để xác định phạm vi cần kiểm thử.
2. Thiết kế kịch bản, dữ liệu và tiêu chí chấp nhận.
3. Chuẩn bị môi trường, phiên bản phần mềm và cấu hình chạy.
4. Thực thi kiểm thử thủ công hoặc tự động.
5. Thu thập kết quả và bằng chứng.
6. Phân loại thất bại, tạo và theo dõi defect.
7. Kiểm thử lại phần đã sửa và chạy hồi quy cho vùng bị ảnh hưởng.
8. Cập nhật test suite, dữ liệu, tài liệu và pipeline để phù hợp với phiên bản tiếp theo.

Các bước này tạo thành vòng lặp. Một defect mới có thể làm thay đổi phạm vi hồi quy; một thay đổi sản phẩm có thể khiến test case cũ không còn đúng; một lỗi môi trường có thể yêu cầu chạy lại sau khi khôi phục dịch vụ. Kết quả của một đợt kiểm thử vì thế phải được gắn với đúng phiên bản phần mềm, môi trường, cấu hình, dữ liệu và bộ kiểm thử đã sử dụng.

### Luồng vận hành tổng quát

~~~mermaid
flowchart TD
    A["Xác định phạm vi và phiên bản"] --> B["Chuẩn bị môi trường"]
    B --> C["Chuẩn bị dữ liệu và cấu hình"]
    C --> D["Kiểm tra điều kiện bắt đầu"]
    D --> E["Thực thi test suite"]
    E --> F["Thu thập kết quả và bằng chứng"]
    F --> G["Phân tích thất bại"]
    G --> H{"Có defect sản phẩm?"}
    H -- "Có" --> I["Ghi nhận và theo dõi defect"]
    I --> J["Sửa lỗi và triển khai bản mới"]
    J --> K["Kiểm thử lại và hồi quy"]
    K --> F
    H -- "Không" --> L["Đánh giá tiêu chí kết thúc"]
    L --> M["Báo cáo và quyết định phát hành"]
    M --> N["Bảo trì test suite và pipeline"]
    N --> A
~~~

Trong luồng này, “hoàn thành chạy test” không đồng nghĩa với “đủ điều kiện phát hành”. Nhóm cần đánh giá cả độ bao phủ, mức độ nghiêm trọng của lỗi còn mở, độ tin cậy của kết quả và việc đáp ứng tiêu chí vào/ra đã thống nhất.

## 2. Phân biệt thực thi kiểm thử và bảo trì kiểm thử

**Thực thi kiểm thử** là quá trình chạy một tập test trên một bản dựng cụ thể với môi trường, dữ liệu và cấu hình xác định. Công việc bao gồm kiểm tra điều kiện bắt đầu, khởi chạy test, theo dõi tiến trình, ghi nhận trạng thái và lưu bằng chứng.

**Bảo trì kiểm thử** là quá trình giữ cho test case, mã tự động hóa, fixture, dữ liệu, môi trường và pipeline luôn chính xác, ổn định, dễ hiểu và có chi phí vận hành hợp lý. Bảo trì có thể diễn ra sau mỗi thay đổi sản phẩm hoặc theo lịch định kỳ.

Hai hoạt động tác động qua lại:

- Thực thi phát hiện test lỗi thời, dữ liệu không còn hợp lệ, thời gian chạy tăng hoặc test không ổn định.
- Bảo trì cải thiện test suite để những lần thực thi tiếp theo phản ánh đúng hành vi sản phẩm.
- Kết quả thực thi cung cấp bằng chứng để nhóm quyết định sửa sản phẩm, sửa test hay xử lý môi trường.
- Lịch sử bảo trì giúp giải thích vì sao phạm vi, kết quả hoặc thời gian chạy thay đổi giữa các lần phát hành.

## 3. Một đợt kiểm thử cần được định danh và truy vết

Một đợt kiểm thử (test run) là một lần thực thi có định danh. Khi cần điều tra một kết quả, nhóm phải trả lời được: đã kiểm thử bản dựng nào, bằng bộ test nào, trên môi trường nào, với dữ liệu và cấu hình gì, do ai hoặc pipeline nào khởi chạy, và bằng chứng nằm ở đâu.

Thông tin tối thiểu nên có trong bản ghi test run:

| Trường | Ý nghĩa |
|---|---|
| Run ID | Mã duy nhất của lần chạy |
| Build hoặc commit | Phiên bản mã nguồn hay artifact được kiểm thử |
| Branch và pull request | Nguồn thay đổi dẫn đến lần chạy |
| Test suite version | Phiên bản test case và mã tự động hóa |
| Environment | Môi trường, phiên bản dịch vụ và các phụ thuộc |
| Configuration | Feature flag, biến cấu hình, trình duyệt, locale và các tham số chạy |
| Dataset hoặc fixture | Bộ dữ liệu, phiên bản seed và cách khởi tạo |
| Trigger và actor | Sự kiện, người hoặc pipeline khởi chạy |
| Thời gian | Thời điểm bắt đầu, kết thúc và múi giờ |
| Result | Trạng thái tổng thể và trạng thái từng test |
| Evidence | Liên kết đến log, ảnh, trace, báo cáo và artifact liên quan |

Có thể xem khả năng tái lập là khả năng khôi phục được tập hợp điều kiện đã tạo ra kết quả:

**Bản dựng + bộ kiểm thử + môi trường + cấu hình + dữ liệu + cách thực thi = ngữ cảnh của test run.**

Nếu một thành phần không được ghi nhận, việc tái hiện lỗi sẽ khó hơn. Ví dụ, một test chỉ thất bại trên trình duyệt có locale tiếng Việt có thể không tái hiện được nếu báo cáo chỉ lưu tên test và trạng thái thất bại.

Cần phân biệt ba khái niệm:

- **Test run:** toàn bộ lần chạy của một suite hoặc một nhóm test.
- **Test attempt:** một lần thử thực thi một test cụ thể trong test run.
- **Retry:** lần thử lại sau một attempt thất bại hoặc bị gián đoạn.

Lịch sử retry phải được lưu. Nếu chỉ ghi kết quả cuối cùng là PASS, nhóm có thể bỏ lỡ việc test đã thất bại ở lần đầu và chỉ thành công sau khi chạy lại.

## 4. Chuẩn bị trước khi thực thi

Chuẩn bị tốt giúp giảm các kết quả không đáng tin cậy và tránh lãng phí thời gian điều tra lỗi do điều kiện chạy.

### 4.1. Xác định phạm vi và tiêu chí

Trước khi chạy, cần xác định:

- Phần chức năng, luồng nghiệp vụ và rủi ro nằm trong phạm vi.
- Test suite nào sẽ chạy: smoke, sanity, integration, end-to-end, hồi quy hoặc kiểm thử chuyên biệt.
- Bản dựng và commit mục tiêu.
- Điều kiện bắt đầu (entry criteria), chẳng hạn artifact đã được tạo, dịch vụ phụ thuộc sẵn sàng và dữ liệu đã được seed.
- Điều kiện kết thúc (exit criteria), chẳng hạn tất cả test bắt buộc đã có kết quả, defect nghiêm trọng đã được đánh giá và bằng chứng đã được lưu.
- Các giới hạn của đợt chạy, như thời gian, môi trường, trình duyệt hoặc thiết bị được hỗ trợ.

Phạm vi nên dựa trên rủi ro và tác động của thay đổi. Một sửa đổi ở cơ chế đăng nhập có thể cần hồi quy các luồng xác thực, phân quyền và phiên làm việc; một thay đổi nội dung tĩnh có thể chỉ cần kiểm tra hiển thị và liên kết liên quan.

### 4.2. Chuẩn bị môi trường

Môi trường kiểm thử cần gần với điều kiện mục tiêu ở mức phù hợp với loại kiểm thử. Những thành phần thường phải kiểm tra gồm:

- Phiên bản ứng dụng và artifact đã triển khai.
- Phiên bản cơ sở dữ liệu, schema và migration.
- Dịch vụ nội bộ, API bên ngoài, message broker, cache và hàng đợi.
- Tài khoản, vai trò và quyền truy cập dành cho kiểm thử.
- Trình duyệt, hệ điều hành, thiết bị hoặc phiên bản runtime.
- Kết nối mạng, DNS, chứng chỉ và giới hạn tài nguyên.
- Đồng hồ hệ thống, múi giờ và locale khi chức năng phụ thuộc thời gian hoặc định dạng.

Nên dùng môi trường riêng hoặc môi trường dùng chung có quy tắc đặt lịch, phân vùng dữ liệu và dọn dẹp rõ ràng. Nếu nhiều test chạy đồng thời trên cùng một tài khoản hoặc cùng một bản ghi, chúng có thể tác động lẫn nhau và tạo ra lỗi khó tái hiện.

Một bước health check nên xác nhận các dịch vụ quan trọng thực sự sẵn sàng trước khi chạy suite. “Tiến trình đã khởi động” không luôn có nghĩa là “dịch vụ đã nhận và xử lý yêu cầu được”.

### 4.3. Chuẩn bị dữ liệu kiểm thử

Dữ liệu kiểm thử cần đại diện cho các trường hợp nghiệp vụ, có thể khởi tạo lại và không phụ thuộc vào trạng thái ngẫu nhiên còn sót lại từ lần chạy trước.

Các cách quản lý thường dùng:

- **Fixture cố định:** bộ dữ liệu nhỏ, có cấu trúc rõ ràng, phù hợp với test cần kết quả xác định.
- **Seed data:** dữ liệu nền được nạp trước mỗi test run hoặc trước một nhóm test.
- **Synthetic data:** dữ liệu giả lập để kiểm tra biên, tải hoặc tình huống hiếm.
- **Dữ liệu đã ẩn danh:** chỉ dùng khi cần cấu trúc gần dữ liệu thực và đã xử lý thông tin nhạy cảm theo quy định của tổ chức.
- **Factory hoặc builder:** tạo dữ liệu theo nhu cầu của test, giúp mỗi test tự khai báo điều kiện đầu vào.

Dữ liệu nên có các đặc tính:

1. Có thể tạo mới hoặc khôi phục về trạng thái ban đầu.
2. Có định danh riêng để tránh xung đột giữa các lần chạy song song.
3. Bao phủ dữ liệu hợp lệ, không hợp lệ, rỗng, biên và dữ liệu có quan hệ.
4. Có quy tắc dọn dẹp sau khi test hoàn tất.
5. Không phụ thuộc vào bản ghi do một test khác tạo ra, trừ khi quan hệ đó là chủ đích của kịch bản.

Không nên dùng dữ liệu cá nhân hoặc dữ liệu sản xuất trực tiếp trong môi trường kiểm thử nếu chưa có cơ sở và biện pháp bảo vệ phù hợp. Log và artifact cũng có thể chứa dữ liệu nhạy cảm nên cần được kiểm soát tương tự.

### 4.4. Chuẩn bị cấu hình

Cấu hình có thể làm thay đổi kết quả dù mã nguồn không đổi. Cần kiểm soát các yếu tố như:

- Endpoint và thông tin kết nối dịch vụ.
- Feature flag và biến môi trường.
- Vai trò, quyền và loại tài khoản.
- Locale, timezone và định dạng ngày giờ.
- Số luồng đồng thời, timeout, retry và giới hạn tài nguyên.
- Phiên bản trình duyệt, driver và runtime.
- Cấu hình giả lập hoặc sandbox cho các tích hợp bên ngoài.

Nên lưu snapshot cấu hình không chứa bí mật cùng test run. Secret phải được cấp qua secret manager hoặc cơ chế bảo mật của CI/CD; không ghi token, mật khẩu hay khóa riêng vào log, báo cáo hoặc repository.

### 4.5. Kiểm tra điều kiện bắt đầu

Trước khi chạy suite chính, thực hiện preflight để xác nhận:

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Artifact | Đúng build, commit và checksum mong đợi chưa? |
| Môi trường | Các dịch vụ thiết yếu có health check thành công không? |
| Dữ liệu | Seed đã hoàn tất và trạng thái ban đầu đã đúng chưa? |
| Cấu hình | Feature flag, endpoint và quyền truy cập đã đúng chưa? |
| Công cụ | Test runner, driver và dependency có đúng phiên bản không? |
| Tài nguyên | Có đủ dung lượng, kết nối và thời gian chạy không? |
| Bằng chứng | Log và artifact có được bật, ghi và lưu đúng nơi không? |

Nếu điều kiện bắt đầu không đạt, đánh dấu run là BLOCKED hoặc NOT STARTED theo quy ước của nhóm và ghi rõ nguyên nhân. Không nên coi việc không chạy được test là kết quả PASS.

## 5. Thực thi và theo dõi kết quả

Thực thi có thể là thủ công, tự động hoặc kết hợp. Kiểm thử thủ công phù hợp với đánh giá trải nghiệm, khám phá hành vi và các trường hợp cần phán đoán của con người. Kiểm thử tự động phù hợp với luồng lặp lại, kiểm tra hồi quy và các điều kiện có thể xác định bằng máy.

Khi thực thi, nhóm cần:

1. Ghi nhận run ID và xác nhận đúng bản dựng mục tiêu.
2. Chạy các kiểm tra nhanh để phát hiện lỗi triển khai hoặc lỗi môi trường sớm.
3. Chạy test theo thứ tự và mức ưu tiên đã thống nhất.
4. Theo dõi tiến trình, thời gian, tài nguyên và lỗi của dịch vụ phụ thuộc.
5. Lưu trạng thái từng test cùng log và bằng chứng tương ứng.
6. Ghi nhận retry, test bị bỏ qua và test bị chặn.
7. Tổng hợp kết quả theo suite và theo mức rủi ro.

Nên thống nhất ý nghĩa của trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Kết quả thực tế đáp ứng điều kiện mong đợi |
| FAIL | Kết quả thực tế khác điều kiện mong đợi hoặc assertion thất bại |
| BLOCKED | Không thể thực thi do phụ thuộc hoặc điều kiện bắt đầu chưa sẵn sàng |
| SKIPPED | Test được chủ động bỏ qua theo quy tắc đã biết |
| NOT RUN | Test chưa được thực thi |
| FLAKY | Kết quả thay đổi giữa các lần chạy trong điều kiện được cho là tương đương; cần điều tra |

Không gộp BLOCKED, SKIPPED hay NOT RUN vào PASS. Khi báo cáo tỷ lệ thành công, cần nêu rõ mẫu số và cách tính để người đọc không hiểu nhầm một suite có nhiều test chưa chạy là suite đạt chất lượng cao.

Chạy song song có thể rút ngắn thời gian, nhưng chỉ an toàn khi test độc lập về dữ liệu, tài khoản, tài nguyên và trạng thái môi trường. Với test phụ thuộc thứ tự, cần khai báo quan hệ phụ thuộc hoặc thiết kế lại để mỗi test tự chuẩn bị trạng thái của mình.

## 6. Thu thập bằng chứng và lập báo cáo

Bằng chứng giúp người khác kiểm tra lại kết quả mà không phải dựa vào mô tả chủ quan. Tùy loại test, bằng chứng có thể gồm:

- Log của ứng dụng, test runner và dịch vụ phụ thuộc.
- Ảnh chụp màn hình hoặc video của lỗi giao diện.
- HTTP request/response đã loại bỏ thông tin nhạy cảm.
- Trace phân tán, correlation ID và thời điểm xảy ra sự kiện.
- Báo cáo assertion, stack trace và thông tin test attempt.
- Trạng thái dữ liệu trước/sau, nếu được phép thu thập.
- Artifact, cấu hình và phiên bản môi trường liên quan.

Bằng chứng cần có mối liên hệ rõ ràng với run ID, test ID và attempt. Tên file có thể theo quy ước như:

~~~text
<run-id>/<test-id>/<attempt>/application.log
<run-id>/<test-id>/<attempt>/screenshot.png
<run-id>/<test-id>/<attempt>/trace.json
~~~

Khi thu thập bằng chứng, cần cân bằng giữa khả năng điều tra và bảo vệ dữ liệu. Che token, mật khẩu, cookie, thông tin định danh và dữ liệu nhạy cảm trước khi lưu hoặc chia sẻ. Quy định thời hạn lưu trữ nên phù hợp với mục đích kiểm thử, yêu cầu kiểm toán và chính sách của tổ chức.

Một báo cáo test run tốt nên cho biết phạm vi, build, môi trường, tổng số test theo từng trạng thái, thời gian chạy, defect quan trọng, test bị chặn, các retry và liên kết đến bằng chứng. Báo cáo cũng cần ghi rõ những phần không được kiểm thử để người ra quyết định hiểu giới hạn của kết quả.

## 7. Phân tích thất bại và quản lý defect

Một test FAIL là tín hiệu cần điều tra, chưa tự động chứng minh sản phẩm có defect. Nhóm cần phân loại nguyên nhân trước khi chuyển giao xử lý.

### 7.1. Phân loại nguyên nhân

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Product defect | Hành vi ứng dụng sai so với yêu cầu hoặc hợp đồng | Tạo defect, cung cấp bước tái hiện và bằng chứng |
| Environment failure | Dịch vụ, mạng, tài nguyên hoặc môi trường không sẵn sàng | Khôi phục môi trường, ghi nhận ảnh hưởng và chạy lại có kiểm soát |
| Test data issue | Dữ liệu thiếu, sai trạng thái hoặc xung đột | Sửa seed/fixture, xác minh điều kiện đầu vào |
| Test automation issue | Selector, assertion, timeout hoặc đồng bộ sai | Sửa mã test và bổ sung bằng chứng |
| Flaky behavior | Kết quả không ổn định giữa các lần chạy tương đương | Điều tra tính đồng bộ, phụ thuộc thời gian và chia sẻ trạng thái |
| External dependency | Dịch vụ bên ngoài giới hạn, gián đoạn hoặc thay đổi | Dùng sandbox/mock phù hợp hoặc ghi nhận sự cố phụ thuộc |

Khi điều tra, hãy bắt đầu từ thông tin có thể xác minh: thời điểm lỗi, build, môi trường, dữ liệu, log và bước tái hiện. So sánh lần chạy thành công gần nhất với lần thất bại giúp tìm thay đổi liên quan. Chỉ chạy lại khi có giả thuyết rõ ràng hoặc khi cần xác định tính lặp lại; chạy lại nhiều lần mà không ghi nhận attempt có thể che khuất nguyên nhân.

### 7.2. Nội dung một defect có thể tái hiện

Một defect nên có:

- Tiêu đề mô tả hành vi sai và vùng chức năng.
- Môi trường, build, commit và cấu hình.
- Điều kiện tiền đề và dữ liệu cần thiết.
- Các bước tái hiện theo thứ tự.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất xảy ra và phạm vi ảnh hưởng.
- Mức độ nghiêm trọng (severity) và độ ưu tiên xử lý (priority).
- Log, ảnh, trace hoặc liên kết đến test run.
- Người phụ trách, trạng thái và phiên bản dự kiến sửa.

Severity mô tả mức tác động của lỗi; priority thể hiện thứ tự cần xử lý theo bối cảnh sản phẩm và kế hoạch phát hành. Hai thuộc tính có liên quan nhưng không nhất thiết giống nhau. Một lỗi có tác động kỹ thuật lớn nhưng ít người gặp có thể được ưu tiên khác với lỗi ảnh hưởng trực tiếp đến luồng thanh toán của nhiều người dùng.

### 7.3. Vòng đời xử lý defect

Một vòng đời phổ biến gồm: New → Triaged → In Progress → Fixed → Ready for Retest → Verified → Closed. Nếu kiểm thử lại vẫn thất bại, defect có thể quay về trạng thái cần xử lý. Nếu không tái hiện được, nhóm cần ghi rõ điều kiện đã thử và bằng chứng, sau đó thống nhất bước tiếp theo thay vì đóng lỗi chỉ dựa trên một lần chạy thành công.

Khi xác minh bản sửa:

1. Chạy lại test đã phát hiện lỗi trên đúng build chứa bản sửa.
2. Xác nhận điều kiện lỗi ban đầu không còn xảy ra.
3. Kiểm tra các trường hợp biên gần với nguyên nhân.
4. Chạy hồi quy ở vùng có thể bị ảnh hưởng.
5. Gắn kết quả mới với defect và test run cũ để giữ lịch sử.

## 8. Kiểm thử hồi quy

Kiểm thử hồi quy (regression testing) xác nhận thay đổi mới không làm hỏng hành vi đã hoạt động trước đó. Hồi quy có thể được kích hoạt bởi sửa defect, thêm tính năng, thay đổi API, nâng cấp thư viện, migration dữ liệu, cấu hình hoặc thay đổi hạ tầng.

Không phải mọi thay đổi đều cần chạy toàn bộ suite. Có thể chọn phạm vi theo:

- Thành phần hoặc dịch vụ bị thay đổi.
- Luồng nghiệp vụ phụ thuộc vào thành phần đó.
- Mức độ quan trọng và khả năng xảy ra lỗi.
- Lịch sử defect và vùng thường xuyên thay đổi.
- Hợp đồng API, schema, quyền và tích hợp liên quan.
- Chi phí chạy và thời gian phản hồi mong muốn.

Một chiến lược nhiều lớp thường hữu ích:

| Lớp kiểm thử | Mục đích | Thời điểm phù hợp |
|---|---|---|
| Smoke | Xác nhận bản dựng và các luồng cốt lõi có thể hoạt động | Sau deploy hoặc ở đầu pipeline |
| Sanity | Kiểm tra nhanh vùng vừa thay đổi | Sau một sửa đổi có phạm vi hẹp |
| Targeted regression | Kiểm tra các luồng chịu ảnh hưởng trực tiếp và phụ thuộc gần | Pull request hoặc sau sửa defect |
| Full regression | Kiểm tra phạm vi rộng trên sản phẩm | Theo lịch, trước mốc phát hành hoặc khi rủi ro cao |

Việc chọn test nên có thể giải thích và truy vết đến thay đổi hoặc rủi ro. Nếu một vùng quan trọng không có test tự động, nhóm có thể bổ sung bước kiểm tra thủ công có bằng chứng trong thời gian chờ cải thiện độ bao phủ.

## 9. Nhận diện và xử lý flaky test

Flaky test là test có thể cho kết quả khác nhau giữa các lần chạy trong điều kiện được cho là tương đương, mà không có thay đổi sản phẩm giải thích được. Flaky test làm giảm niềm tin vào pipeline: nhóm có thể bỏ qua cảnh báo thật, mất thời gian chạy lại hoặc trì hoãn phát hành.

Nguyên nhân phổ biến:

- Đồng bộ không đúng với xử lý bất đồng bộ.
- Dùng sleep cố định thay cho chờ điều kiện thực tế.
- Test phụ thuộc vào thứ tự hoặc trạng thái của test khác.
- Dữ liệu dùng chung bị thay đổi đồng thời.
- Phụ thuộc thời gian, timezone, lịch hoặc số ngẫu nhiên.
- Tài nguyên môi trường không ổn định hoặc bị quá tải.
- Tích hợp mạng và dịch vụ bên ngoài không được cô lập.
- Selector giao diện dễ thay đổi hoặc dựa vào vị trí hiển thị.

Quy trình xử lý nên có các bước:

1. Ghi nhận lịch sử PASS/FAIL theo test ID, build và môi trường.
2. Xác định điều kiện chung của các lần thất bại.
3. Thu thập log, trace, thời gian chờ và trạng thái dữ liệu.
4. Tái hiện trong môi trường kiểm soát.
5. Sửa nguyên nhân gốc, chẳng hạn đồng bộ, cô lập dữ liệu hoặc thay thế phụ thuộc không ổn định.
6. Theo dõi kết quả qua nhiều lần chạy sau sửa.
7. Gỡ trạng thái quarantine khi test đạt tiêu chí ổn định đã thống nhất.

Retry có thể hữu ích để thu thập thêm bằng chứng hoặc giảm tác động của gián đoạn tạm thời, nhưng không nên biến một test thất bại thành PASS mà không lưu lần thất bại đầu tiên. Nếu cần quarantine, phải có người phụ trách, lý do, phạm vi ảnh hưởng, ngày xem xét lại và kế hoạch khắc phục. Test bị quarantine vẫn cần được hiển thị trong báo cáo để nhóm không nhầm lẫn giữa “không kiểm tra” và “đã kiểm tra thành công”.

## 10. Bảo trì test suite

Test suite cần được xem như mã nguồn sản phẩm: có chủ sở hữu, review, lịch sử thay đổi và tiêu chí chất lượng. Mục tiêu là giữ test đúng với yêu cầu hiện tại, đủ ổn định để tin cậy và đủ nhanh để cung cấp phản hồi kịp thời.

Các hoạt động bảo trì thường xuyên:

- Cập nhật test khi yêu cầu, giao diện, API hoặc quy tắc nghiệp vụ thay đổi.
- Loại bỏ test trùng lặp hoặc không còn giá trị kiểm tra.
- Sửa assertion quá chặt khiến thay đổi hợp lệ bị báo lỗi.
- Cải thiện selector, helper và cấu trúc fixture để dễ đọc.
- Tách dữ liệu và trạng thái để test có thể chạy độc lập.
- Cập nhật dependency, runtime, driver và công cụ báo cáo.
- Theo dõi thời gian chạy, độ ổn định và mức sử dụng của từng test.
- Lưu hướng dẫn chạy cục bộ, quy ước dữ liệu và cách điều tra lỗi.
- Gắn test với yêu cầu, defect, thành phần hoặc rủi ro tương ứng.

Không nên xóa test chỉ vì test thường xuyên thất bại hoặc làm pipeline chậm. Trước khi loại bỏ, cần xác định test có đang bảo vệ một hành vi quan trọng hay không, có test khác bao phủ cùng rủi ro hay không, và việc thay thế có được ghi nhận hay không.

Một test suite hữu ích thường có các đặc điểm:

| Đặc điểm | Biểu hiện |
|---|---|
| Chính xác | Assertion phản ánh yêu cầu và hành vi cần bảo vệ |
| Ổn định | Kết quả ít biến động khi điều kiện chạy không đổi |
| Độc lập | Test tự chuẩn bị và dọn dẹp trạng thái cần thiết |
| Dễ hiểu | Tên, bước và dữ liệu thể hiện rõ mục đích |
| Có thể truy vết | Liên kết được với yêu cầu, defect hoặc rủi ro |
| Có chi phí hợp lý | Thời gian chạy và công bảo trì tương xứng với giá trị |
| Có khả năng chẩn đoán | Khi thất bại, bằng chứng giúp tìm nguyên nhân |

## 11. Tích hợp thực thi và bảo trì vào CI/CD

CI/CD giúp chạy kiểm thử nhất quán theo các sự kiện của vòng đời phát triển. Một pipeline có thể chia kiểm thử thành nhiều tầng để cân bằng tốc độ phản hồi và độ bao phủ.

| Điểm kích hoạt | Nhóm kiểm thử gợi ý | Mục tiêu |
|---|---|---|
| Commit hoặc pull request | Unit, lint, kiểm tra hợp đồng và smoke nhỏ | Phản hồi sớm cho người phát triển |
| Sau build hoặc deploy lên môi trường kiểm thử | Integration và smoke | Xác nhận artifact và dịch vụ hoạt động |
| Theo lịch | Regression rộng, kiểm thử tương thích hoặc tải | Phát hiện lỗi tích lũy và xu hướng suy giảm |
| Trước phát hành | Bộ kiểm thử theo rủi ro và tiêu chí release | Cung cấp bằng chứng cho quyết định phát hành |

Một cấu trúc pipeline minh họa:

~~~yaml
pipeline:
  build:
    steps:
      - compile
      - package
  test:
    preflight:
      - verify_artifact
      - check_environment
      - seed_test_data
    stages:
      - name: smoke
        required: true
      - name: targeted_regression
        required: true
      - name: full_regression
        trigger: scheduled_or_release
    artifacts:
      - test_report
      - application_logs
      - failure_traces
  publish:
    condition: required_checks_passed
~~~

Đây là cấu trúc khái niệm, không phải cấu hình dùng trực tiếp cho một nền tảng CI cụ thể. Khi triển khai, cần ánh xạ các bước vào công cụ đang dùng và bảo đảm:

- Mỗi job nhận đúng artifact và cấu hình có phiên bản.
- Dữ liệu được tạo riêng hoặc phân vùng khi chạy song song.
- Job có timeout, giới hạn tài nguyên và xử lý dọn dẹp.
- Log và báo cáo được lưu kể cả khi job thất bại.
- Secret được cấp qua cơ chế bảo mật, không ghi vào output.
- Retry được ghi nhận và có giới hạn rõ ràng.
- Điều kiện chặn phát hành được xác định trước, không thay đổi tùy tiện sau khi thấy kết quả.
- Pipeline phân biệt lỗi kiểm thử, lỗi hạ tầng và lỗi cấu hình để chuyển đúng người xử lý.

Không nên đặt tất cả test vào một job duy nhất nếu điều đó khiến phản hồi quá chậm hoặc khó xác định nguyên nhân. Có thể tách job theo loại test, vùng dịch vụ hoặc mức độ rủi ro, nhưng phải giữ được liên kết giữa kết quả từng job và test run tổng thể.

## 12. Chỉ số theo dõi chất lượng vận hành

Chỉ số giúp nhận biết xu hướng và điểm nghẽn, nhưng cần được diễn giải cùng bối cảnh. Một vài chỉ số hữu ích:

| Chỉ số | Cách hiểu | Cách sử dụng |
|---|---|---|
| Execution rate | Tỷ lệ test đã thực thi trên tổng test dự kiến | Phát hiện phạm vi chưa được chạy |
| Pass rate | Tỷ lệ PASS trên mẫu số đã công bố | Theo dõi kết quả, luôn nêu cách tính |
| Failure rate | Tỷ lệ FAIL trên số attempt hoặc test run | Phát hiện vùng lỗi tăng |
| Flaky rate | Tỷ lệ test có kết quả không ổn định trong cửa sổ theo dõi | Ưu tiên xử lý test thiếu tin cậy |
| Duration | Thời gian chạy, có thể theo dõi median và percentile cao | Tìm suite hoặc job làm chậm phản hồi |
| Defect reopen rate | Tỷ lệ defect đã xác minh nhưng bị mở lại | Đánh giá chất lượng sửa lỗi và retest |
| Escaped defects | Defect được phát hiện sau khi phát hành | Nhận diện khoảng trống trong kiểm thử |
| Evidence completeness | Tỷ lệ kết quả có đủ liên kết và bằng chứng bắt buộc | Đánh giá khả năng truy vết |

Ví dụ, pass rate tăng chưa chắc phản ánh chất lượng tốt hơn nếu nhiều test đã bị bỏ qua hoặc quarantine. Thời gian chạy giảm có thể do tối ưu hiệu quả, nhưng cũng có thể do một nhóm test không còn được thực thi. Vì vậy, nên xem các chỉ số cùng nhau và phân đoạn theo sản phẩm, suite, môi trường, nhánh và giai đoạn pipeline.

## 13. Ví dụ vận hành: kiểm thử luồng tạo đơn hàng

Giả sử nhóm vừa thay đổi luồng tạo đơn hàng. Mục tiêu của đợt kiểm thử là xác nhận người dùng có thể tạo đơn với dữ liệu hợp lệ, hệ thống từ chối dữ liệu không hợp lệ và các luồng liên quan vẫn hoạt động.

**Chuẩn bị:** nhóm xác định build cần kiểm thử, triển khai lên môi trường tích hợp, kiểm tra API đơn hàng và dịch vụ tồn kho, seed một sản phẩm còn hàng, tạo tài khoản có quyền mua và cấu hình phương thức thanh toán sandbox.

**Preflight:** health check của các dịch vụ đạt yêu cầu; migration hoàn tất; feature flag đúng; dữ liệu có thể được khởi tạo lại; test runner ghi được log và báo cáo. Run ID được tạo và liên kết với commit.

**Thực thi:** chạy smoke cho luồng đăng nhập và truy cập danh mục, sau đó chạy test tạo đơn hợp lệ, số lượng vượt tồn kho, địa chỉ thiếu trường bắt buộc và gửi yêu cầu lặp. Mỗi test sử dụng dữ liệu riêng để tránh xung đột khi chạy song song.

**Phân tích:** nếu test tạo đơn hợp lệ thất bại vì API trả lỗi máy chủ, nhóm đối chiếu trace giữa dịch vụ đơn hàng và tồn kho. Nếu lỗi xuất phát từ dịch vụ tồn kho chưa sẵn sàng, run được đánh dấu bị ảnh hưởng bởi môi trường. Nếu dịch vụ hoạt động nhưng đơn hàng bị tạo hai lần khi gửi yêu cầu lặp, nhóm tạo defect sản phẩm với request ID, log và bước tái hiện.

**Kiểm thử lại và hồi quy:** sau khi sửa cơ chế chống tạo đơn trùng, nhóm chạy lại test liên quan, kiểm tra trường hợp gửi lại sau timeout và hồi quy các luồng tạo đơn, cập nhật tồn kho, hủy đơn. Kết quả mới được liên kết với defect và run ban đầu.

**Bảo trì:** nếu giao diện thay đổi làm selector cũ không còn ổn định, nhóm cập nhật selector dựa trên thuộc tính có ý nghĩa, bổ sung bằng chứng khi thất bại và theo dõi độ ổn định trong các lần chạy tiếp theo.

Ví dụ này cho thấy một lần chạy chỉ có giá trị khi nhóm phân biệt được lỗi sản phẩm với lỗi điều kiện chạy, lưu được bằng chứng và dùng kết quả để cải thiện cả sản phẩm lẫn test suite.

## 14. Phối hợp trách nhiệm

Tùy quy mô nhóm, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, trách nhiệm cần rõ để lỗi không bị bỏ sót giữa các bước.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| QA hoặc test engineer | Xác định phạm vi, chuẩn bị test, thực thi, phân tích và báo cáo |
| Developer | Điều tra defect mã nguồn, sửa lỗi và hỗ trợ kiểm thử lại |
| Platform hoặc DevOps | Duy trì môi trường, pipeline, quyền truy cập và lưu trữ artifact |
| Product owner hoặc người phụ trách nghiệp vụ | Làm rõ hành vi mong đợi, mức tác động và tiêu chí chấp nhận |
| Release owner | Đánh giá bằng chứng, rủi ro còn lại và điều kiện phát hành |

Người tạo defect cần cung cấp thông tin đủ để tái hiện; người sửa lỗi cần chỉ ra bản dựng chứa bản sửa; người kiểm thử lại cần xác nhận đúng bản dựng và cập nhật kết quả. Việc phân công rõ ràng giúp giữ liên tục chuỗi bằng chứng từ yêu cầu đến quyết định phát hành.

## 15. Checklist vận hành một test run

**Trước khi chạy**

- [ ] Xác định phạm vi, rủi ro, build và test suite.
- [ ] Xác nhận entry criteria và tiêu chí kết thúc.
- [ ] Kiểm tra môi trường, dịch vụ phụ thuộc và tài nguyên.
- [ ] Khởi tạo dữ liệu, xác nhận cấu hình và quyền truy cập.
- [ ] Kiểm tra test runner, dependency và cơ chế lưu bằng chứng.
- [ ] Tạo run ID và ghi nhận ngữ cảnh thực thi.

**Trong khi chạy**

- [ ] Theo dõi trạng thái từng test và từng attempt.
- [ ] Ghi nhận retry, blocked, skipped và lỗi hạ tầng.
- [ ] Lưu log, trace, ảnh và báo cáo theo test ID.
- [ ] Theo dõi tài nguyên và tác động của chạy song song.
- [ ] Không thay đổi điều kiện chạy mà không ghi nhận.

**Sau khi chạy**

- [ ] Tổng hợp kết quả theo suite và mức độ rủi ro.
- [ ] Phân loại thất bại trước khi tạo hoặc chuyển defect.
- [ ] Liên kết defect với test run và bằng chứng.
- [ ] Chạy retest và regression theo phạm vi ảnh hưởng.
- [ ] Dọn dữ liệu và tài nguyên tạm theo quy trình.
- [ ] Cập nhật test suite, trạng thái flaky và hướng dẫn vận hành.
- [ ] Lưu báo cáo để có thể truy vết về sau.

## 16. Những sai lầm vận hành thường gặp

**Chạy test trên môi trường không được định danh:** kết quả không thể so sánh giữa các lần chạy. Cần lưu phiên bản và cấu hình môi trường trong test run.

**Dùng chung dữ liệu cho nhiều test:** tạo xung đột và lỗi phụ thuộc thứ tự. Cần cô lập dữ liệu, dùng định danh riêng và dọn dẹp có kiểm soát.

**Chỉ lưu trạng thái cuối cùng sau retry:** che khuất lần thất bại đầu tiên. Cần lưu từng attempt và giải thích lý do retry.

**Coi mọi FAIL là defect sản phẩm:** làm sai lệch số liệu và chuyển việc đến nhầm nhóm. Cần phân loại nguyên nhân dựa trên bằng chứng.

**Bỏ qua test flaky:** làm giảm niềm tin vào pipeline và có thể che mất lỗi thật. Cần theo dõi, giao chủ sở hữu và xử lý nguyên nhân gốc.

**Chạy toàn bộ regression sau mọi thay đổi:** kéo dài phản hồi và tiêu tốn tài nguyên. Cần lựa chọn theo rủi ro, đồng thời duy trì các mốc chạy hồi quy rộng.

**Xóa test lỗi thời mà không đánh giá độ bao phủ:** có thể tạo khoảng trống kiểm thử. Cần xác nhận hành vi được bảo vệ, test thay thế và liên kết truy vết trước khi loại bỏ.

**Không lưu bằng chứng hoặc không gắn với build:** khiến nhóm không thể tái hiện và kiểm toán kết quả. Cần chuẩn hóa run ID, test ID và liên kết artifact.

## 17. Nguyên tắc vận hành cốt lõi

Một quy trình thực thi và bảo trì kiểm thử đáng tin cậy cần duy trì các nguyên tắc sau:

1. **Có thể tái lập:** ghi nhận đủ build, suite, môi trường, cấu hình và dữ liệu để hiểu điều kiện tạo ra kết quả.
2. **Có thể truy vết:** liên kết yêu cầu, test, run, attempt, defect, bản sửa và bằng chứng.
3. **Có thể chẩn đoán:** thất bại phải đi kèm thông tin giúp xác định nguyên nhân.
4. **Có tính độc lập:** test hạn chế phụ thuộc vào thứ tự, trạng thái dùng chung và dữ liệu còn sót.
5. **Có kiểm soát thay đổi:** test suite, fixture, dependency và pipeline được cập nhật cùng sản phẩm.
6. **Có phản hồi phù hợp:** test nhanh chạy ở điểm cần phản hồi sớm; test rộng chạy theo lịch hoặc mốc rủi ro.
7. **Có trách nhiệm rõ ràng:** defect, flaky test, môi trường và bằng chứng đều có người phụ trách.

Thực thi kiểm thử cung cấp bằng chứng về chất lượng của một phiên bản tại một tập hợp điều kiện cụ thể. Bảo trì kiểm thử giữ cho bằng chứng đó tiếp tục đáng tin cậy qua các lần thay đổi. Khi hai hoạt động được vận hành cùng nhau, nhóm có thể phát hiện lỗi sớm, điều tra nhanh, giảm kết quả giả và đưa ra quyết định phát hành dựa trên dữ liệu có thể kiểm chứng.

