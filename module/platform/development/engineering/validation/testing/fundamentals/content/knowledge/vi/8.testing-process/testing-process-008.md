# Phân tích sai khác, báo cáo vấn đề và trao đổi kết luận

## 1. Khi kết quả kiểm thử không như mong đợi, cần làm gì?

Trong một hệ thống đặt phòng họp, tester gửi yêu cầu đặt phòng A từ 09:00 đến 10:00. API trả về thành công, giao diện hiện “Đã đặt”, nhưng khi mở danh sách lịch, phòng vẫn trống. Đây là một sai khác đáng điều tra. Tuy nhiên, chỉ từ hiện tượng này chưa thể kết luận nguyên nhân là lỗi cơ sở dữ liệu, lỗi API hay lỗi giao diện.

Một hoạt động kiểm thử có giá trị không dừng ở việc ghi **Fail**. Người kiểm thử cần xác định điều gì đã xảy ra, so sánh với căn cứ nào, thu thập bằng chứng, đánh giá ảnh hưởng, báo cáo đủ thông tin để nhóm xử lý và truyền đạt kết luận đúng phạm vi.

Trong chương **Quy trình kiểm thử** thuộc module **VALIDATION_TESTING_FUNDAMENTALS**, bài này tập trung vào ba năng lực liên kết với nhau:

- **Phân tích sai khác:** xác định expected và actual, kiểm tra điều kiện chạy, tái hiện và khoanh vùng nguyên nhân.
- **Báo cáo vấn đề:** ghi nhận hiện tượng bằng dữ liệu, bằng chứng và mức ảnh hưởng để người khác có thể điều tra.
- **Trao đổi kết luận:** truyền đạt kết quả, giới hạn và rủi ro còn lại cho đúng người, đúng thời điểm, hỗ trợ quyết định chất lượng.

Sau bài học, bạn có thể:

1. Phân biệt quan sát, sai khác, failure, defect, issue và incident.
2. Kiểm tra tính hợp lệ của oracle, precondition, dữ liệu, build và môi trường trước khi kết luận.
3. Tái hiện sai khác, thu hẹp điều kiện và ghi nhận bằng chứng có thể kiểm tra lại.
4. Phân biệt **severity** (mức độ nghiêm trọng) và **priority** (mức độ ưu tiên xử lý).
5. Viết bug report rõ ràng, trung lập, có bước tái hiện và expected/actual cụ thể.
6. Theo dõi vòng đời issue từ lúc phát hiện đến xác minh bản sửa và đóng.
7. Viết test summary nêu phạm vi, kết quả, khoảng trống và rủi ro còn lại.
8. Trao đổi bất đồng về kết quả bằng căn cứ và dữ liệu, không quy kết cá nhân.

**Tình huống xuyên suốt (giả định học tập):** dịch vụ đặt phòng họp có giao diện web, API và cơ sở dữ liệu. Các quy tắc, trạng thái và ví dụ trong bài là giả định để thực hành, không đại diện cho hệ thống của một doanh nghiệp cụ thể.

## 2. Phân biệt các khái niệm khi phát hiện sai khác

### 2.1. Observation, deviation, failure và defect

| Thuật ngữ | Ý nghĩa | Ví dụ đặt phòng |
| --- | --- | --- |
| **Observation — Quan sát** | Điều tester trực tiếp nhìn thấy hoặc ghi nhận | API trả 201; giao diện hiển thị “Đã đặt”; danh sách không có lịch mới |
| **Deviation — Sai khác** | Actual khác expected theo một căn cứ xác định | Expected có một booking Confirmed; actual không có booking |
| **Failure — Hành vi sai** | Hệ thống biểu hiện không đáp ứng hành vi được yêu cầu khi thực thi | Người dùng nhận thông báo thành công nhưng lịch không được lưu |
| **Defect / bug — Khiếm khuyết** | Sai sót trong yêu cầu, thiết kế, mã, dữ liệu hoặc cấu hình có thể gây failure | Luồng xử lý trả response trước khi ghi booking hoàn tất |
| **Issue — Vấn đề cần quản lý** | Một mục cần điều tra hoặc hành động; có thể là defect, blocker, câu hỏi hay vấn đề môi trường | Staging không kết nối được DB; test chưa thể chạy |
| **Incident — Sự cố vận hành** | Sự kiện ảnh hưởng dịch vụ đang vận hành hoặc người dùng thực tế | Sau phát hành, nhiều nhân viên không thể đặt phòng |

Một **observation** chưa tự động là defect. Ví dụ, tester thấy API trả 409 có thể là hành vi đúng nếu khung giờ vừa bị người khác đặt. Để xác định deviation, cần có expected hợp lệ và điều kiện thực thi đúng.

Một **failure** là hành vi sai quan sát được; **defect** là khiếm khuyết có thể là nguyên nhân. Trong nhiều báo cáo ban đầu, ta biết failure nhưng chưa biết defect nằm ở đâu. Hãy mô tả điều đã quan sát trước, rồi đưa giả thuyết nguyên nhân thành phần riêng.

### 2.2. Sai khác so với expected không phải lúc nào cũng là lỗi sản phẩm

| Tình huống | Có nên mở defect ngay? | Việc cần làm |
| --- | --- | --- |
| Actual khác acceptance criteria đã duyệt, test chạy đúng | Có cơ sở mở defect | Lưu bằng chứng, mức ảnh hưởng và bước tái hiện |
| Expected lấy từ tài liệu nháp, chưa được xác nhận | Chưa đủ căn cứ kết luận defect | Làm rõ yêu cầu, đánh dấu pending clarification |
| Test dùng sai tài khoản hoặc dữ liệu không đáp ứng precondition | Chưa | Sửa test data và chạy lại |
| Staging mất kết nối trước khi test chức năng | Không ghi Fail chức năng | Ghi issue môi trường, test ở trạng thái Blocked |
| UI hiển thị sai nhưng API và dữ liệu đúng | Có thể là defect UI | Ghi rõ lớp quan sát và bằng chứng từng lớp |
| Test script đọc nhầm trường response | Chưa phải defect sản phẩm | Điều tra và sửa test harness |

Nguyên tắc là **đừng biến giả định của tester thành yêu cầu**. Nếu căn cứ mâu thuẫn hoặc thiếu, hãy ghi nhận khoảng trống và xin xác nhận từ người có thẩm quyền.

## 3. Quy trình phân tích sai khác có hệ thống

### 3.1. Sáu bước từ phát hiện đến kết luận ban đầu

1. **Giữ lại hiện trạng:** không xóa dữ liệu hoặc chạy lại ngay nếu có thể làm mất dấu vết. Ghi timestamp, build, request ID và trạng thái liên quan.
2. **Xác nhận căn cứ:** xác định requirement, acceptance criteria, API contract hoặc mô hình nào tạo expected; kiểm tra phiên bản và trạng thái phê duyệt.
3. **Kiểm tra điều kiện chạy:** precondition, dữ liệu, quyền, trạng thái ban đầu, cấu hình và môi trường có đúng không?
4. **Tái hiện có kiểm soát:** thực hiện lại đúng chuỗi bước, ghi tần suất và các biến ảnh hưởng.
5. **Thu hẹp sai khác:** thay đổi từng biến có chủ đích, so sánh các lớp UI/API/service/database/log.
6. **Ghi kết luận có giới hạn:** điều gì đã xác nhận, điều gì mới là giả thuyết, điều gì chưa biết và bước tiếp theo.

~~~mermaid
flowchart TD
    A["Phát hiện observation bất thường"] --> B["Bảo toàn bằng chứng"]
    B --> C["Kiểm tra căn cứ và expected"]
    C --> D{"Precondition và môi trường hợp lệ?"}
    D -- "Không" --> E["Sửa điều kiện hoặc ghi Blocked/Environment issue"]
    D -- "Có" --> F["Tái hiện và thu hẹp biến"]
    F --> G["So sánh UI / API / dữ liệu / log"]
    G --> H{"Có sai khác với căn cứ?"}
    H -- "Chưa rõ" --> I["Bổ sung dữ liệu hoặc yêu cầu làm rõ"]
    H -- "Có" --> J["Ghi issue/defect với bằng chứng"]
    J --> K["Triage, xử lý, retest và regression"]
    K --> L["Cập nhật kết luận và rủi ro còn lại"]
~~~

Không phải lúc nào cũng cần đi qua từng bước một cách máy móc. Khi phát hiện sự cố nghiêm trọng đang ảnh hưởng người dùng, việc thông báo và giảm tác động có thể cần thực hiện ngay, song vẫn phải giữ bằng chứng và cập nhật hồ sơ sau đó.

### 3.2. Xác minh expected trước khi tranh luận actual

Hãy tìm câu trả lời cho các câu hỏi:

- Expected lấy từ **ID yêu cầu hoặc hợp đồng nào**?
- Nguồn đó thuộc phiên bản nào và đã được phê duyệt chưa?
- Expected áp dụng cho vai trò, trạng thái, thời gian và môi trường nào?
- Có ngoại lệ hoặc điều kiện loại trừ không?
- Nếu hai nguồn mâu thuẫn, ai có quyền chốt?

Ví dụ, tester kỳ vọng người dùng có thể hủy phòng đến trước giờ họp 60 phút, nhưng acceptance criteria nói phải hủy trước ít nhất 120 phút. Không thể mở defect chỉ vì actual từ chối yêu cầu ở mốc 90 phút. Cần dùng baseline có thẩm quyền hoặc làm rõ xung đột.

### 3.3. Kiểm tra precondition và dữ liệu

Trước khi kết luận, xác minh:

- Tài khoản đúng vai trò và trạng thái xác thực.
- Phòng còn trống tại thời điểm bắt đầu test.
- Booking chưa tồn tại hoặc chưa bị hủy từ lần chạy trước.
- Khoảng thời gian, offset và múi giờ được thiết lập đúng.
- Dữ liệu seed, cache và queue không giữ trạng thái cũ ngoài dự kiến.
- Feature flag, cấu hình, migration và phiên bản dịch vụ đúng với phạm vi.
- Test procedure không vô tình gửi request nhiều lần hoặc đọc nhầm dữ liệu.

**Không xóa dấu vết trước khi lưu lại.** Nếu cần reset để tái hiện, hãy lưu ID bản ghi và trạng thái ban đầu, sau đó dùng dataset độc lập hoặc quy trình cleanup có thể kiểm soát.

## 4. Tái hiện sai khác và khoanh vùng nguyên nhân

### 4.1. Tái hiện không chỉ là “bấm lại xem có lỗi không”

Một bước tái hiện hữu ích cần mô tả:

- **Điểm bắt đầu:** trạng thái ban đầu của hệ thống và dữ liệu.
- **Tài khoản/role:** quyền nào được dùng.
- **Input:** giá trị cụ thể, không chỉ nói “điền thông tin hợp lệ”.
- **Chuỗi thao tác:** thứ tự, số lần, thời gian chờ và thao tác đồng thời.
- **Môi trường:** build, browser, API version, DB/schema, config.
- **Expected và actual:** kết quả cần có và kết quả đã quan sát.
- **Tần suất:** xảy ra bao nhiêu lần trong bao nhiêu lần thử.

Thay vì ghi “đôi khi đặt phòng lỗi”, hãy ghi: “Trên build B, với hai tài khoản A và C, cùng gửi yêu cầu ROOM-7, 09:00–10:00 ngày thử gần đồng thời; 2/10 lần có hai response 201, nhưng trạng thái cuối có hai booking Confirmed.” Đây là mô tả có thể điều tra hơn nhiều.

### 4.2. Dùng đối chứng để thay đổi từng biến

Giả sử một lịch mới không xuất hiện trong danh sách sau khi API trả 201. Có thể thử các đối chứng:

| Lần thử | Biến được thay đổi | Điều cần quan sát |
| --- | --- | --- |
| A | Giữ nguyên request, refresh danh sách sau khi chờ xử lý | Có phải độ trễ đồng bộ hoặc cache? |
| B | Gọi API truy vấn booking bằng bookingId từ response | Bản ghi tồn tại nhưng danh sách không hiển thị? |
| C | Dùng tài khoản có quyền xem toàn bộ lịch | Có phải vấn đề quyền lọc dữ liệu? |
| D | Tạo booking bằng luồng khác trong cùng môi trường | Có phải chỉ endpoint này gặp lỗi? |
| E | So sánh build trước và sau thay đổi | Sai khác bắt đầu từ phiên bản nào? |

Mỗi đối chứng nên trả lời một giả thuyết. Nếu cùng lúc thay build, tài khoản, dữ liệu và môi trường, ta khó biết biến nào tạo ra khác biệt.

### 4.3. So sánh theo từng lớp

| Lớp | Điều cần đối chiếu | Ví dụ bằng chứng |
| --- | --- | --- |
| **UI/client** | Người dùng nhập gì, thấy thông báo gì, trạng thái màn hình ra sao? | Screenshot/video, browser console, network trace |
| **API/gateway** | Request có đúng schema và auth? Response có đúng contract? | Request/response đã ẩn bí mật, correlation ID |
| **Application/service** | Luồng nghiệp vụ đã chạy đến bước nào? | Structured log, trace span, event ID |
| **Database** | Bản ghi có được commit? Trạng thái cuối có đúng? | Query được cấp quyền, transaction log, audit |
| **Queue/worker** | Công việc nền có được nhận và xử lý? | Message ID, retry count, consumer lag |
| **External dependency** | Đối tác trả gì, timeout hoặc lỗi nào? | Sanitized response, status, timestamp |

Không phải tester luôn có quyền đọc mọi lớp. Hãy xin log hoặc hỗ trợ từ người sở hữu thành phần, chỉ thu thập dữ liệu được phép và không đưa thông tin nhạy cảm vào ticket công khai.

### 4.4. Phân biệt symptom, cause và root cause

- **Symptom — Triệu chứng:** điều người dùng/tester thấy, ví dụ UI hiện “Đã đặt” nhưng danh sách trống.
- **Proximate cause — Nguyên nhân gần:** điều trực tiếp dẫn đến symptom, ví dụ UI đánh dấu thành công ngay khi nhận response 201.
- **Root cause — Nguyên nhân gốc:** điểm trong quy trình hoặc thiết kế cho phép lỗi xuất hiện, ví dụ hợp đồng response không phân biệt “đã nhận yêu cầu” với “đã commit giao dịch”, và kiểm tra tích hợp thiếu bước xác nhận trạng thái cuối.

Phân tích nguyên nhân gốc cần bằng chứng từ nhiều lớp và sự hiểu biết của người sở hữu thành phần. Không nên coi phương pháp “5 Whys” là phép chứng minh: nó giúp đặt câu hỏi nối tiếp, nhưng câu trả lời vẫn cần được xác minh.

### 4.5. Mẫu 5 Whys minh họa

1. **Vì sao danh sách không có lịch?** Vì dữ liệu booking chưa được commit khi danh sách được truy vấn.
2. **Vì sao response thành công trước khi commit?** Vì handler gửi response sau khi đẩy công việc vào queue.
3. **Vì sao UI hiển thị “Đã đặt”?** Vì UI diễn giải HTTP 201 thành trạng thái Confirmed.
4. **Vì sao trạng thái được hiểu như vậy?** Vì contract và UI mapping chưa phân biệt Accepted/Pending với Confirmed.
5. **Vì sao thiếu phân biệt?** Vì tiêu chí trạng thái cuối chưa được thống nhất và test tích hợp không xác minh chuyển trạng thái.

Đây là **giả thuyết phân tích minh họa**, không phải nguyên nhân đã xác nhận. Cần kiểm tra contract, log, queue, commit và test để xác định nguyên nhân thực.

## 5. Thu thập và bảo vệ bằng chứng

### 5.1. Một gói bằng chứng tối thiểu

| Nhóm | Thông tin nên lưu |
| --- | --- |
| **Định danh** | Issue ID, test ID, requirement ID, run ID |
| **Phiên bản** | Build/commit, API version, config, feature flag |
| **Thời gian** | Timestamp có timezone hoặc UTC, thời điểm từng bước |
| **Điều kiện** | Tài khoản/role thử nghiệm, dữ liệu, trạng thái ban đầu |
| **Thực thi** | Steps, số lần chạy, thời gian chờ, concurrency |
| **Kết quả** | Expected, actual, status và tần suất tái hiện |
| **Dấu vết kỹ thuật** | Request ID, correlation ID, response, log, trace, DB state được phép |
| **Tệp đính kèm** | Screenshot, video, report, sanitized payload nếu cần |
| **Giới hạn** | Điều kiện chưa tái hiện, lớp chưa quan sát, quyền truy cập còn thiếu |

Không phải issue nào cũng cần tất cả loại log. Chọn bằng chứng **liên quan trực tiếp đến hiện tượng** và đủ để người khác kiểm tra.

### 5.2. Bằng chứng phải có tính toàn vẹn và bảo mật

- Dùng tài khoản, dữ liệu giả lập hoặc đã ẩn danh.
- Che token, session cookie, mật khẩu, khóa API và thông tin xác thực.
- Không đính kèm dữ liệu cá nhân hoặc nội dung nhạy cảm nếu không cần.
- Không gửi dump cơ sở dữ liệu hoặc log rộng hơn phạm vi được phép.
- Ghi thời điểm và nguồn thu thập; giữ liên kết tới run/build.
- Tránh chỉnh sửa ảnh/log theo cách làm thay đổi ý nghĩa; nếu đã cắt/ẩn thông tin, ghi rõ.
- Lưu bằng chứng theo quyền truy cập và thời hạn lưu trữ của tổ chức.

Một screenshot có thể minh họa triệu chứng, nhưng không thay thế được response hoặc trạng thái dữ liệu nếu claim liên quan tới việc ghi nhận giao dịch.

### 5.3. Phân biệt bằng chứng trực tiếp và suy luận

Ví dụ:

- **Bằng chứng trực tiếp:** response có status 201 và bookingId B-123; truy vấn trạng thái tại thời điểm T không tìm thấy B-123.
- **Suy luận:** có thể việc commit bị chậm hoặc thất bại.
- **Chưa xác định:** queue có nhận message không; transaction có rollback không; danh sách có lọc theo quyền không.

Báo cáo nên gắn nhãn rõ **Observed**, **Suspected** và **Unknown**. Việc phân biệt này giúp tránh biến giả thuyết thành “sự thật” trong trao đổi.

## 6. Đánh giá mức độ nghiêm trọng và mức ưu tiên xử lý

### 6.1. Severity và priority không giống nhau

- **Severity — Mức độ nghiêm trọng:** failure gây hậu quả lớn đến đâu đối với người dùng, dữ liệu, nghiệp vụ, bảo mật hoặc vận hành?
- **Priority — Mức độ ưu tiên:** cần xử lý sớm đến mức nào so với công việc và rủi ro khác?

Một lỗi có severity cao thường cần chú ý, nhưng priority còn phụ thuộc thời điểm phát hành, mức phơi nhiễm, workaround, phạm vi người dùng và cam kết kinh doanh. Một lỗi ít nghiêm trọng nhưng xuất hiện trên trang đăng nhập chính trước buổi ra mắt có thể được ưu tiên cao hơn một lỗi nặng ở chức năng hiếm dùng nhưng chưa được bật.

### 6.2. Thang severity minh họa

Mỗi tổ chức có thể định nghĩa thang khác nhau. Ví dụ:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **S1 — Critical** | Gây rủi ro nghiêm trọng, mất dữ liệu lớn, vi phạm bảo mật nghiêm trọng hoặc hệ thống trọng yếu không hoạt động | Người dùng không có quyền xem được dữ liệu lịch riêng tư của toàn tổ chức |
| **S2 — High** | Chức năng quan trọng hỏng, nhiều người bị ảnh hưởng, không có workaround hợp lý | Không thể đặt phòng trong giờ làm việc; tạo lịch trùng gây xung đột |
| **S3 — Medium** | Một phần chức năng sai, phạm vi hoặc tác động giới hạn, có workaround | Bộ lọc phòng theo sức chứa trả kết quả sai nhưng vẫn có thể tìm bằng cách khác |
| **S4 — Low** | Tác động nhỏ, chủ yếu thẩm mỹ hoặc bất tiện không cản trở nhiệm vụ chính | Nhãn phụ lệch nhẹ, không gây nhầm lẫn hay vi phạm tiêu chí tiếp cận |

Không gán mức chỉ dựa trên cảm giác. Hãy mô tả hậu quả, phạm vi, khả năng tái hiện và căn cứ chính sách severity của nhóm.

### 6.3. Priority minh họa

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **P0 — Immediate** | Cần hành động khẩn cấp, có thể dừng phát hành hoặc giảm tác động ngay | Rò rỉ dữ liệu đang diễn ra |
| **P1 — Next / urgent** | Cần xử lý trước mốc phát hành hoặc trong chu kỳ hiện tại | Luồng đặt phòng chính thất bại trên build release |
| **P2 — Planned** | Đưa vào kế hoạch gần, có workaround hoặc phạm vi hạn chế | Bộ lọc phụ hoạt động chưa chính xác |
| **P3 — Backlog** | Có thể lên lịch sau theo năng lực và tác động | Sai lệch hiển thị nhỏ ở màn hình ít dùng |

Priority cũng là thang quy ước minh họa. Một issue có thể được đánh giá lại khi biết thêm số người bị ảnh hưởng, workaround, thời điểm phát hành hoặc rủi ro mới.

### 6.4. Ví dụ severity và priority khác nhau

| Vấn đề | Severity có thể đánh giá | Priority có thể đánh giá | Lý do |
| --- | --- | --- | --- |
| Dữ liệu lịch riêng tư bị lộ với tài khoản không liên quan | S1 | P0/P1 | Hậu quả nghiêm trọng và cần giảm tác động ngay |
| Nút phụ lệch 2 px ở trang ít dùng | S4 | P3 | Tác động thấp, không ảnh hưởng tác vụ |
| Luồng đặt phòng chính không hoạt động trước ngày triển khai | S2 | P1 | Chức năng quan trọng, thời điểm gần |
| Một báo cáo cũ hiển thị sai trong màn hình nội bộ ít dùng | S3 | P2/P3 | Phụ thuộc người dùng và quyết định nghiệp vụ |

Severity và priority nên được ghi riêng. Tester cung cấp bằng chứng và đề xuất; owner hoặc quy trình triage của tổ chức có trách nhiệm chốt mức xử lý.

## 7. Viết bug report để người khác có thể hành động

### 7.1. Cấu trúc một báo cáo vấn đề tốt

Một issue report nên có:

1. **Tiêu đề:** nêu đối tượng và hành vi sai cụ thể.
2. **Bối cảnh:** build, môi trường, phiên bản, vai trò và dữ liệu.
3. **Liên kết căn cứ:** requirement, acceptance criteria, API contract, test ID.
4. **Preconditions:** trạng thái ban đầu cần thiết.
5. **Steps to reproduce:** các bước có thứ tự, input cụ thể.
6. **Expected result:** kết quả theo căn cứ có thẩm quyền.
7. **Actual result:** điều đã quan sát, không trộn giả thuyết.
8. **Reproducibility:** tần suất, số lần thử, điều kiện xảy ra.
9. **Evidence:** request ID, response, log, screenshot/video đã làm sạch.
10. **Impact:** ai hoặc quy trình nào bị ảnh hưởng; workaround nếu có.
11. **Severity / priority:** theo định nghĩa của nhóm, có căn cứ.
12. **Related items:** issue trùng, test run, change hoặc incident liên quan.

### 7.2. Tiêu đề tốt và tiêu đề khó hành động

| Tiêu đề yếu | Tiêu đề cụ thể hơn |
| --- | --- |
| Đặt phòng bị lỗi | API trả 201 nhưng booking không xuất hiện trong danh sách sau khi xử lý hoàn tất |
| Không hoạt động | Tài khoản Viewer vẫn hủy được booking do tài khoản khác tạo |
| Lỗi giờ | Lịch 09:00 +07:00 được hiển thị thành 02:00 UTC mà không chuyển đổi về giờ địa phương |
| App chậm | p95 API tìm phòng tăng lên 4,8 giây ở tải 50 người dùng ảo trên build X |
| Không đúng | Retry cùng Idempotency-Key tạo hai booking Confirmed cho cùng một yêu cầu |

Tiêu đề không cần dài, nhưng nên nói được **điều gì sai và ở đâu**.

### 7.3. Mẫu bug report hoàn chỉnh

**BUG-BOOKING-001 — API báo tạo lịch thành công nhưng booking không tồn tại sau khi xử lý hoàn tất**

| Trường | Nội dung minh họa |
| --- | --- |
| **Requirement / Test** | BR-01: tạo booking hợp lệ phải lưu một lịch Confirmed; TC-BOOK-CREATE-01 |
| **Build / environment** | booking-demo-X, staging-test, API v1; cấu hình ghi kèm run |
| **Account / role** | Tài khoản A, role Employee, dữ liệu giả lập |
| **Precondition** | ROOM-A còn trống 09:00–10:00; chưa có booking cùng khoảng |
| **Steps** | 1. Gửi POST tạo booking. 2. Ghi response và bookingId. 3. Chờ thời gian xử lý nền theo quy trình test. 4. Truy vấn booking bằng ID và mở danh sách. |
| **Expected** | Theo contract của ví dụ: sau khi hoàn tất, booking có tồn tại và trạng thái Confirmed; UI hiển thị đúng trạng thái cuối. |
| **Actual (giả lập)** | Response 201 và bookingId B-123; sau thời gian chờ đã định, truy vấn không tìm thấy B-123; danh sách vẫn trống. |
| **Frequency** | 3/10 lần trên build và điều kiện được ghi; cần kiểm tra thêm |
| **Evidence** | Request/correlation ID, response đã ẩn dữ liệu nhạy cảm, timestamp, log worker, kết quả truy vấn được phép, screenshot |
| **Impact** | Người dùng có thể tin rằng đã đặt phòng nhưng thực tế chưa có lịch |
| **Severity / priority đề xuất** | S2/P1 nếu xảy ra trên luồng đặt chính trước phát hành; cần triage xác nhận |
| **Suspected cause** | Có thể response được gửi trước khi giao dịch hoàn tất hoặc worker không commit; chưa xác nhận |

Bảng trên là **case giả lập để học cách viết báo cáo**, không phải kết quả chạy một sản phẩm thật. Dòng “Suspected cause” phải được phân biệt với “Actual”; người nhận issue không nên xem giả thuyết như kết luận đã chứng minh.

### 7.4. Một báo cáo tốt không đổ lỗi cá nhân

Nên viết:

- “Response 201 được trả trước khi trạng thái Confirmed có thể truy vấn.”
- “Với role Viewer, API DELETE trả 200; trạng thái booking chuyển sang Cancelled.”
- “Lỗi xuất hiện 3/10 lần trong điều kiện đã ghi.”

Tránh viết:

- “Developer làm sai.”
- “Code rất tệ.”
- “Tester trước đó bỏ sót lỗi.”
- “Chắc chắn DB bị lỗi” khi chưa có bằng chứng.

Mục tiêu của issue report là giúp nhóm hiểu và xử lý **hành vi hệ thống**, không phán xét người tạo ra nó.

## 8. Vòng đời issue và cách theo dõi

### 8.1. Một workflow tham khảo

~~~mermaid
flowchart TD
    A["New: tạo issue và bằng chứng"] --> B["Triage: xác nhận, phân loại, ưu tiên"]
    B --> C{"Quyết định"}
    C -- "Defect hợp lệ" --> D["Assigned / In Progress"]
    C -- "Thiếu thông tin" --> E["Need Info / Blocked"]
    C -- "Không phải defect" --> F["Rejected / Not a bug"]
    C -- "Đã tồn tại" --> G["Duplicate"]
    D --> H["Fixed / Ready for retest"]
    H --> I["Retest trên build mới"]
    I --> J{"Kết quả"}
    J -- "Đạt" --> K["Verified / Closed"]
    J -- "Còn lỗi" --> L["Reopened"]
    L --> D
    E --> B
~~~

Tên trạng thái có thể khác nhau giữa Jira, GitHub Issues hoặc công cụ nội bộ. Điều quan trọng là mọi người hiểu **ý nghĩa, điều kiện chuyển và người chịu trách nhiệm**.

### 8.2. Điều kiện chuyển trạng thái cần rõ

| Trạng thái | Ý nghĩa | Điều kiện/việc cần làm |
| --- | --- | --- |
| **New / Open** | Issue vừa được ghi nhận | Có mô tả tối thiểu và người tiếp nhận |
| **Triage** | Đang xác nhận tính hợp lệ, phạm vi và mức độ | Kiểm tra expected, trùng lặp, severity/priority |
| **Need Info / Blocked** | Thiếu thông tin hoặc phụ thuộc | Ghi rõ thông tin cần bổ sung và owner |
| **Assigned / In Progress** | Có người chịu trách nhiệm điều tra/sửa | Cập nhật phân tích, liên kết thay đổi |
| **Fixed / Ready for retest** | Có bản sửa sẵn sàng xác minh | Ghi build, môi trường, phạm vi sửa |
| **Verified** | Tester xác minh hành vi đã đạt trong điều kiện test | Retest pass, bằng chứng lưu |
| **Closed** | Issue được kết thúc theo quy trình | Không còn hành động cần thiết hoặc quyết định đã được ghi |
| **Reopened** | Sai khác vẫn tồn tại hoặc tái xuất hiện | Bổ sung bằng chứng và điều kiện chạy |
| **Duplicate** | Trùng với issue đã có | Liên kết issue gốc, giữ dấu vết |
| **Rejected / Not a bug** | Không phải defect theo căn cứ hiện hành | Nêu lý do và nguồn expected |

Không nên chuyển **Fixed** thẳng thành **Closed** nếu quy trình yêu cầu tester retest. Người sửa có thể đã triển khai thay đổi nhưng chưa chứng minh hành vi đúng.

### 8.3. Tiêu chí đóng issue

Một defect có thể đóng khi:

- Căn cứ và hành vi cần sửa đã rõ.
- Bản sửa có trong build xác định.
- Retest đúng điều kiện gốc đạt.
- Regression test liên quan đạt ở phạm vi đã thống nhất.
- Không còn side effect hoặc issue liên quan chưa được đánh giá.
- Bằng chứng, build và người xác minh được lưu.

Nếu không thể retest vì môi trường không sẵn sàng, cần để trạng thái phù hợp như Blocked/Ready for retest và nêu rõ lý do, không ghi Verified.

## 9. Retest và regression testing sau khi có bản sửa

### 9.1. Retest trả lời câu hỏi nào?

**Retest (confirmation testing)** kiểm tra xem failure cụ thể đã được khắc phục hay chưa. Hãy dùng lại điều kiện kích hoạt đã ghi trong bug report:

- Cùng loại dữ liệu hoặc giá trị biên.
- Cùng trạng thái ban đầu.
- Cùng chuỗi thao tác.
- Build có bản sửa và cấu hình được ghi nhận.
- Cùng oracle đã được xác nhận.

Nếu bug report chỉ nói “đôi khi xảy ra”, nhưng chưa có điều kiện tái hiện, retest có thể khó kết luận. Cần bổ sung cách kích hoạt hoặc dấu vết từ môi trường.

### 9.2. Regression testing trả lời câu hỏi nào?

**Regression testing** tìm những ảnh hưởng ngoài ý muốn do thay đổi gây ra. Sau khi sửa luồng commit booking, có thể cần kiểm tra:

- Tạo booking bình thường.
- Retry cùng key.
- Hai request cạnh tranh.
- Hủy booking và trạng thái sau hủy.
- Danh sách, bộ lọc và thông báo.
- Các tích hợp dùng chung luồng lưu lịch.

Retest tập trung vào **failure đã báo**; regression tập trung vào **vùng có thể bị ảnh hưởng bởi thay đổi**. Hai hoạt động bổ sung nhau.

### 9.3. Ví dụ ghi nhận xác minh bản sửa

| Trường | Giá trị |
| --- | --- |
| Defect | BUG-BOOKING-001 |
| Build sửa | booking-demo-Y |
| Retest | TC-BOOK-CREATE-01, cùng dữ liệu và precondition đã ghi |
| Actual mới | Booking B-123 tồn tại và Confirmed sau khi xử lý hoàn tất |
| Regression | Retry, danh sách, hủy, xử lý cạnh tranh |
| Kết quả | Retest Pass; regression theo danh sách đã chạy Pass |
| Giới hạn | Chưa thử failover và tải cao nếu nằm ngoài phạm vi |

Không nên viết “đã fix hoàn toàn” nếu mới chạy một ca. Hãy ghi **đã xác minh trường hợp nào** và **còn giới hạn gì**.

## 10. Trao đổi kết luận với từng đối tượng

### 10.1. Người nhận khác nhau cần thông tin khác nhau

| Người nhận | Điều họ cần biết | Cách trình bày phù hợp |
| --- | --- | --- |
| **Developer / kỹ sư** | Bước tái hiện, input, actual, log/request ID, build và điều kiện | Mô tả kỹ thuật ngắn, dữ liệu cụ thể, evidence liên quan |
| **Product owner / nghiệp vụ** | Hành vi ảnh hưởng quy tắc và người dùng, quyết định cần chốt | Dùng ngôn ngữ nghiệp vụ, trích requirement và ví dụ |
| **Test lead / QA lead** | Phạm vi kiểm thử, defect, test còn Blocked, rủi ro chưa phủ | Test summary, severity, coverage và đề xuất |
| **Project manager / delivery lead** | Ảnh hưởng lịch, phụ thuộc, lựa chọn và quyết định | Tác động đến mốc bàn giao, owner, thời hạn, phương án |
| **Operations / support** | Triệu chứng vận hành, phạm vi ảnh hưởng, cách nhận biết và workaround | Điều kiện xảy ra, tín hiệu giám sát, hướng xử lý được duyệt |
| **Người ra quyết định phát hành** | Bằng chứng đạt/chưa đạt, rủi ro còn lại, lựa chọn | Kết luận ngắn, căn cứ, mức chắc chắn và quyết định cần có |

Không cần gửi mọi log cho mọi người. Hãy giữ bản ghi đầy đủ trong issue và tóm tắt phần cần thiết cho từng vai trò.

### 10.2. Cấu trúc trao đổi một kết luận

Một thông điệp ngắn nên trả lời:

1. **Kết luận chính:** hiện đang đạt, không đạt hay chưa đủ bằng chứng?
2. **Phạm vi:** build, môi trường, chức năng và test nào?
3. **Bằng chứng:** số liệu hoặc issue quan trọng nào hỗ trợ kết luận?
4. **Ảnh hưởng:** người dùng, dữ liệu, nghiệp vụ hoặc tiến độ bị tác động ra sao?
5. **Khoảng trống:** điều gì chưa chạy, chưa rõ hoặc chưa tái hiện?
6. **Hành động/decision:** ai cần làm gì, trước thời điểm nào, ai có quyền chấp nhận rủi ro?

Ví dụ:

> Trên build booking-demo-X tại staging-test, 42/45 test đặt phòng đã có kết quả: 39 Pass và 3 Fail. Một failure làm API báo tạo thành công nhưng booking không tồn tại sau khi xử lý hoàn tất; issue BUG-BOOKING-001 đang chờ điều tra. Hai ca còn lại liên quan retry và đồng thời. Có 3 test Blocked do môi trường tích hợp. Chưa đủ bằng chứng để xác nhận luồng đặt phòng an toàn cho phát hành; cần xác minh lỗi lưu lịch, chạy lại retry/concurrency và đánh giá rủi ro còn lại trước quyết định.

Câu này cho biết **điều đã biết và chưa biết** mà không khẳng định mọi chức năng đều lỗi hoặc an toàn.

### 10.3. Khi có bất đồng về expected hoặc mức độ ảnh hưởng

- Trích nguồn căn cứ và phiên bản, không tranh luận dựa trên trí nhớ.
- Đưa ra input, bước tái hiện và actual có thể kiểm tra lại.
- Tách câu hỏi nghiệp vụ khỏi câu hỏi kỹ thuật.
- Nếu expected chưa rõ, mở câu hỏi cho owner; không ép kết luận Fail.
- Nếu severity/priority khác nhau, nêu hậu quả, số người ảnh hưởng, workaround và mốc phát hành.
- Ghi quyết định, người quyết định và lý do để tránh tranh luận lặp lại.

Ví dụ developer nói “API trả 201 là đúng”, còn tester nói “đặt lịch chưa lưu nên sai”. Hai bên cần xem contract: 201 trong hợp đồng có nghĩa **đã tạo tài nguyên** hay chỉ **đã nhận yêu cầu xử lý**? Nếu response body trả bookingId và status Confirmed nhưng dữ liệu không tồn tại, đó là sai khác đáng điều tra. Nếu contract chỉ xác nhận Accepted, UI có thể đang diễn giải sai trạng thái; căn cứ quyết định cần được xem xét.

### 10.4. Ngôn ngữ trung lập và chính xác

| Nên viết | Tránh viết |
| --- | --- |
| “Tôi quan sát thấy…” | “Bạn làm hỏng…” |
| “Actual khác expected tại…” | “Code sai rõ ràng…” |
| “Giả thuyết hiện tại là…, cần kiểm tra…” | “Chắc chắn do database…” |
| “Chưa tái hiện lại trong 5 lần thử ở build…” | “Không còn lỗi nữa…” |
| “Bằng chứng hiện có chưa đủ để kết luận…” | “Test vô dụng…” |
| “Cần xác nhận quy tắc với owner…” | “Tôi nghĩ hệ thống phải…” |

Cách diễn đạt trung lập không làm giảm tính nghiêm trọng. Nó giúp nhóm tập trung vào bằng chứng và hành động cần thiết.

## 11. Test summary: báo cáo cả kết quả và giới hạn

### 11.1. Nội dung cần có

Một test summary nên bao gồm:

- **Phạm vi:** tính năng, yêu cầu, rủi ro và phần không thuộc phạm vi.
- **Build/environment:** phiên bản, cấu hình và dữ liệu tham chiếu.
- **Thực thi:** số test Pass, Fail, Blocked, Not Run và cách tính tỷ lệ.
- **Defect:** số issue theo severity/priority, trạng thái, rủi ro.
- **Coverage:** yêu cầu/rủi ro nào có bằng chứng, cấp độ và môi trường nào đã chạy.
- **Giới hạn:** dữ liệu thiếu, môi trường chưa đại diện, flaky test, yêu cầu chưa rõ.
- **Kết luận:** trạng thái theo tiêu chí và phạm vi đã đánh giá.
- **Đề xuất:** việc tiếp theo, owner, thời hạn hoặc quyết định cần có.

### 11.2. Ví dụ số liệu không nên diễn giải sai

Giả sử có 60 test case trong phạm vi:

| Trạng thái | Số lượng |
| --- | ---: |
| Pass | 42 |
| Fail | 3 |
| Blocked | 8 |
| Not Run | 7 |
| Tổng | 60 |

Có thể báo:

- Tỷ lệ Pass trên các ca có kết quả Pass/Fail: \(42/(42+3)=93{,}3\%\).
- Tỷ lệ Pass trên toàn bộ phạm vi: \(42/60=70\%\).
- Có 15 ca chưa có kết quả Pass/Fail (8 Blocked, 7 Not Run).

Hai tỷ lệ dùng mẫu số khác nhau. **93,3% không phải xác suất hệ thống an toàn 93,3%**, và 70% cũng không phải tỷ lệ chức năng hoạt động. Báo cáo phải giải thích mẫu số và các ca chưa chạy.

### 11.3. Mẫu test summary ngắn

~~~text
Sản phẩm / chức năng:
Build / môi trường:
Phạm vi và test basis:
Tổng test case:
Pass / Fail / Blocked / Not Run:
Pass rate và mẫu số:
Defect đáng chú ý (ID, severity, priority, status):
Rủi ro quan trọng đã có bằng chứng:
Rủi ro / yêu cầu chưa được kiểm tra:
Giới hạn dữ liệu, môi trường hoặc oracle:
Kết luận trong phạm vi:
Đề xuất / người phụ trách / thời hạn:
Quyết định cần người có thẩm quyền:
~~~

Một test summary tốt có thể ngắn, nhưng phải giúp người đọc hiểu **điều gì đã được xác minh** và **điều gì còn chưa chắc chắn**.

## 12. Theo dõi issue và chỉ số chất lượng mà không chạy theo con số

### 12.1. Một số chỉ số hữu ích

| Chỉ số | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| **Open defects by severity** | Defect còn mở theo mức nghiêm trọng | Không chỉ đếm tổng, cần xem phạm vi và tác động |
| **Defect age** | Thời gian issue tồn tại | Issue lâu có thể bị bỏ quên hoặc chờ phụ thuộc |
| **Reopen rate** | Tỷ lệ issue đã đóng rồi mở lại | Có thể chỉ ra tiêu chí sửa/xác minh chưa đủ |
| **Defect leakage** | Defect được phát hiện sau một giai đoạn hoặc sau phát hành | Phải định nghĩa mẫu số và nguồn ghi nhận |
| **Mean time to triage** | Thời gian từ lúc tạo đến lúc được phân loại | Nhanh nhưng phân loại sai không phải cải thiện |
| **Retest turnaround** | Thời gian từ bản sửa sẵn sàng đến khi retest | Phụ thuộc môi trường và quyền ưu tiên |
| **Flaky test rate** | Tỷ lệ test cho kết quả không ổn định trong điều kiện tương đương | Cần phân biệt test không ổn định và sản phẩm có race condition |
| **Blocked test count/age** | Số lượng và thời gian test bị chặn | Giúp nhận diện phụ thuộc môi trường hoặc quyết định |

### 12.2. Không dùng chỉ số để tạo động cơ sai

Một số cách dùng metric có thể phản tác dụng:

- Đặt mục tiêu “mỗi tester phải tìm 10 bug” khiến issue nhỏ hoặc trùng lặp tăng.
- Đánh giá developer theo số bug được gán có thể khiến nhóm né báo cáo.
- Chỉ nhìn số issue đã đóng khiến nhóm ưu tiên lỗi dễ thay vì lỗi quan trọng.
- Chỉ nhìn pass rate làm người dùng muốn bỏ các test khó hoặc đánh dấu Blocked không đúng.

Metric nên hỗ trợ phát hiện xu hướng và điểm nghẽn, không thay thế đánh giá chuyên môn. Kết hợp **mức ảnh hưởng, rủi ro, chất lượng bằng chứng và bối cảnh**.

## 13. Những tình huống đặc biệt cần xử lý rõ

### 13.1. Không tái hiện được

Nếu một failure được báo từ production nhưng staging không tái hiện:

1. Thu thập timestamp, request/correlation ID, build và cấu hình từ lần xảy ra.
2. Xác định dữ liệu và trạng thái trước/sau; dùng bản sao đã ẩn danh nếu được phép.
3. So sánh version, timezone, tải, queue, dependency và feature flag.
4. Kiểm tra log/trace trong khoảng thời gian liên quan.
5. Tái tạo timing hoặc dữ liệu trong môi trường an toàn.
6. Ghi rõ “chưa tái hiện” cùng số lần và điều kiện thử; không kết luận “không tồn tại”.

Một lỗi không ổn định vẫn có thể nghiêm trọng. Nếu có dấu hiệu ảnh hưởng người dùng hoặc dữ liệu, cần phối hợp với owner vận hành để điều tra theo quy trình sự cố.

### 13.2. Issue trùng lặp

Khi phát hiện issue tương tự:

- So sánh **trigger, actual, build, phạm vi và nguyên nhân đã xác nhận**.
- Nếu thực sự cùng một vấn đề, liên kết duplicate với issue gốc.
- Giữ lại thông tin đặc thù nếu issue mới có thêm môi trường, tần suất hoặc ảnh hưởng.
- Không đóng issue chỉ vì tiêu đề giống nhau.

Hai lỗi cùng hiện tượng “không đặt được phòng” có thể có nguyên nhân và cách xử lý khác nhau.

### 13.3. “Works as designed” hoặc expected chưa đúng

Nếu nhóm cho rằng actual là hành vi được thiết kế:

- Yêu cầu chỉ ra căn cứ thiết kế/contract có hiệu lực.
- So sánh với yêu cầu nghiệp vụ và mục tiêu sử dụng.
- Nếu tài liệu không thống nhất, mở câu hỏi làm rõ.
- Ghi quyết định “Not a bug / Requirement change” cùng người phê duyệt.
- Nếu thay đổi yêu cầu, đánh giá tác động đến test case và kết quả cũ.

Không nên dùng nhãn “Works as designed” để bỏ qua một hành vi gây hại khi chính thiết kế cần được xem xét.

### 13.4. Phát hiện incident trong môi trường production

Nếu test hoặc người dùng phát hiện vấn đề đang ảnh hưởng production:

- Thông báo ngay qua **kênh incident/escalation đã được tổ chức quy định**.
- Ưu tiên bảo vệ người dùng và giảm tác động theo hướng dẫn của người có thẩm quyền.
- Ghi thời gian, phạm vi, triệu chứng, tín hiệu và hành động đã thực hiện.
- Giữ bằng chứng cần thiết nhưng không thu thập vượt quyền hoặc làm lộ dữ liệu.
- Phân biệt **incident đang diễn ra** với **defect/điều tra nguyên nhân**; chúng liên kết nhưng không phải cùng một bản ghi trong mọi quy trình.
- Sau khi ổn định, bổ sung phân tích nguyên nhân, hành động khắc phục và test hồi quy.

Tester không tự thực hiện thay đổi production hoặc gửi thông báo ra ngoài nếu không được phân quyền. Vai trò của tester là cung cấp thông tin chính xác và phối hợp theo quy trình.

## 14. Bài thực hành: phân tích sai khác và báo cáo issue

### 14.1. Tình huống

Một ứng dụng đặt phòng có quy tắc giả định:

- Một phòng chỉ có tối đa một booking Confirmed cho cùng khoảng thời gian.
- API tạo lịch hợp lệ trả 201 và bookingId.
- Khi hai request độc lập đặt cùng phòng/giờ gần đồng thời, chỉ một request được Confirmed; request còn lại phải nhận lỗi xung đột.
- Giao diện chỉ hiển thị “Đã đặt” khi trạng thái cuối đã Confirmed.

Tester quan sát:

- Hai request được gửi từ hai tài khoản khác nhau.
- Cả hai response đều trả 201 và hai bookingId khác nhau.
- Danh sách sau đó hiển thị hai lịch Confirmed cùng phòng và giờ.
- Hiện tượng tái hiện 2/5 lần trên staging build X.

**Nhiệm vụ:**

1. Viết rõ **observation, expected, actual và deviation**.
2. Chỉ ra điều gì đã biết, điều gì là giả thuyết nguyên nhân và điều gì chưa biết.
3. Nêu ít nhất bốn thông tin cần bổ sung trước hoặc trong triage.
4. Viết tiêu đề bug report có thể hành động.
5. Đề xuất severity và priority, giải thích theo bối cảnh.
6. Nêu hai phép đối chứng để khoanh vùng nguyên nhân.
7. Viết test case retest và ba ca regression liên quan.
8. Soạn một đoạn test summary cho người ra quyết định phát hành.
9. Nếu developer cho rằng đây chỉ là lỗi dữ liệu staging, cần bằng chứng gì để xác nhận hoặc bác bỏ nhận định?

### 14.2. Gợi ý phân tích

| Thành phần | Nội dung gợi ý |
| --- | --- |
| **Observation** | Hai request độc lập nhận 201 với hai bookingId; dữ liệu cuối có hai booking Confirmed chồng lấn |
| **Expected** | Tối đa một booking Confirmed cho phòng và khoảng đó; request cạnh tranh bị từ chối theo contract |
| **Actual** | Hai booking Confirmed cùng phòng/giờ |
| **Deviation** | Vi phạm quy tắc không đặt trùng |
| **Known** | Tái hiện 2/5 lần trên build X, staging; hai tài khoản thử |
| **Suspected** | Race condition, thiếu ràng buộc/transaction hoặc kiểm tra chỗ trống không nguyên tử |
| **Unknown** | DB schema/constraint, transaction isolation, queue, service version và thứ tự commit |
| **Evidence** | Request IDs, timestamp, response, booking records, logs/trace và cấu hình |

Một severity có thể là **High** vì gây xung đột lịch và ảnh hưởng nhiều người dùng. Priority có thể là **Urgent** nếu đây là luồng cốt lõi trước phát hành. Cần dùng thang và quyền quyết định của tổ chức; đây chỉ là đề xuất theo tình huống giả định.

### 14.3. Các phép đối chứng có ích

- Chạy hai request **tuần tự** với cùng dữ liệu để so sánh với concurrency.
- Chạy lại với **phòng khác** hoặc khung giờ không chồng lấn để xem phạm vi.
- Ghi build, DB schema, transaction và log trên mỗi lần chạy.
- Dùng công cụ điều phối để tạo thời điểm gửi gần đồng thời và ghi lại độ lệch thời gian.
- Kiểm tra dữ liệu cuối sau khi tất cả xử lý nền hoàn tất.

Không nên chỉ tăng số lần chạy mà không giữ điều kiện, vì kết quả sẽ khó giải thích.

### 14.4. Ví dụ test case retest và regression

**Retest — TC-BOOK-CONCURRENT-01**

- Precondition: phòng P trống, một chỗ, hai tài khoản hợp lệ.
- Steps: gửi hai request độc lập gần đồng thời cùng phòng/giờ; đợi xử lý hoàn tất.
- Expected: tối đa một booking Confirmed; response và dữ liệu cuối tuân thủ contract.
- Evidence: build sửa, request ID, response, timestamp, trạng thái cuối.
- Result: Not Run cho đến khi chạy trên build có bản sửa.

**Regression gợi ý:**

1. **TC-BOOK-SINGLE-01:** một request hợp lệ vẫn tạo booking bình thường.
2. **TC-BOOK-IDEMPOTENCY-01:** retry cùng key/payload không tạo booking mới.
3. **TC-BOOK-OVERLAP-01:** khoảng thời gian chồng lấn bị từ chối, khoảng chạm biên theo quy tắc được chấp nhận.

### 14.5. Ví dụ test summary

> Trên staging build X, nhóm đã thực hiện 5 lần kiểm tra đặt phòng đồng thời với hai tài khoản thử. Có 2/5 lần tạo ra hai booking Confirmed cùng phòng và khung giờ, trái với quy tắc sức chứa đã xác nhận. Issue BUG-BOOKING-CONCURRENCY đang được triage; giả thuyết hiện tại là lỗi xử lý cạnh tranh nhưng nguyên nhân gốc chưa xác nhận. Cần kiểm tra transaction, dữ liệu và cấu hình DB, sau đó retest trên build sửa và chạy regression cho tạo lịch đơn, retry và overlap. Chưa đủ bằng chứng để kết luận luồng đặt phòng an toàn cho phát hành.

### 14.6. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân biệt điều quan sát được với giả thuyết.
- Expected có nguồn căn cứ rõ.
- Bước tái hiện cụ thể, có dữ liệu và trạng thái ban đầu.
- Evidence đủ để người khác điều tra nhưng không làm lộ dữ liệu nhạy cảm.
- Severity và priority có lý do, không chỉ gắn nhãn.
- Kết luận nêu rõ phạm vi, tần suất và khoảng trống.
- Có hành động tiếp theo và người chịu trách nhiệm.

## 15. Mẫu sử dụng trong công việc

### 15.1. Mẫu issue report

~~~text
Issue ID / Title:
Requirement / Acceptance Criteria / Test ID:
Build / Environment / Config:
Account / Role:
Preconditions:
Test data:
Steps to reproduce:
Expected result:
Actual result:
Frequency / Reproducibility:
Evidence (request ID, logs, screenshots, sanitized payload):
Impact / Affected users:
Severity:
Priority:
Workaround:
Suspected cause (if any; clearly labeled as hypothesis):
Unknowns / Questions:
Owner / Next action:
~~~

### 15.2. Mẫu ghi nhận phân tích sai khác

~~~text
Observation:
Expected:
Source / version of expected:
Actual:
Deviation:
Preconditions verified:
Environment / build:
Reproduction attempts:
Variables changed / control cases:
Evidence collected:
Known facts:
Suspected causes:
Unknowns:
Conclusion within current evidence:
Next step / owner:
~~~

### 15.3. Mẫu trao đổi kết luận

~~~text
Kết luận chính:
Phạm vi build / môi trường / chức năng:
Bằng chứng quan trọng:
Defect và mức ảnh hưởng:
Test Pass / Fail / Blocked / Not Run:
Rủi ro chưa được kiểm chứng:
Giới hạn của kết luận:
Hành động cần thực hiện:
Người phụ trách / thời hạn:
Quyết định cần người có thẩm quyền:
~~~

## 16. Những sai lầm thường gặp khi phân tích và báo cáo

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ ghi “không hoạt động” | Người nhận không thể tái hiện | Ghi precondition, input, steps, expected và actual |
| Đưa giả thuyết thành nguyên nhân đã xác nhận | Điều tra sai hướng | Tách Observed, Suspected, Unknown |
| Không kiểm tra oracle | Mở defect dựa trên giả định | Xác minh nguồn và phiên bản expected |
| Chỉ đính kèm screenshot | Thiếu bằng chứng cho API/dữ liệu | Thêm request ID, response, state và log phù hợp |
| Ghi “luôn xảy ra” sau một lần thử | Phóng đại tần suất | Báo số lần xảy ra trên tổng số lần chạy |
| Đóng issue khi developer báo đã sửa | Chưa có bằng chứng retest | Chỉ Verified sau khi test lại theo quy trình |
| Nhầm severity với priority | Ưu tiên xử lý không nhất quán | Đánh giá hậu quả và tính khẩn cấp riêng |
| Chỉ báo số test Pass | Che khuất Blocked, Not Run và rủi ro | Công khai mẫu số, khoảng trống và build |
| Tranh luận bằng cảm tính hoặc quy lỗi cá nhân | Giảm hợp tác, chậm xử lý | Dùng căn cứ, bằng chứng và ngôn ngữ trung lập |
| Xem “không tái hiện” là “không có lỗi” | Có thể bỏ qua lỗi hiếm hoặc phụ thuộc timing | Ghi điều kiện đã thử và tiếp tục thu thập dữ liệu |

## 17. Tổng kết: kết luận tốt phải truy về bằng chứng

Phân tích sai khác bắt đầu bằng việc xác định **expected có căn cứ** và **actual được quan sát**, sau đó kiểm tra điều kiện chạy, tái hiện và thu hẹp nguyên nhân. Bug report tốt mô tả hiện tượng bằng dữ liệu có thể kiểm tra lại, phân biệt sự thật với giả thuyết, đánh giá mức ảnh hưởng và chỉ ra bước tiếp theo. Trao đổi kết luận tốt nêu rõ **đã kiểm tra gì, trên build nào, kết quả ra sao, điều gì chưa biết và rủi ro nào còn lại**.

Hãy giữ ba nguyên tắc trong công việc:

1. **Mô tả trước, giải thích sau:** ghi điều quan sát được trước khi kết luận nguyên nhân.
2. **Căn cứ trước, đánh giá sau:** expected phải gắn với nguồn có thẩm quyền và phiên bản rõ.
3. **Bằng chứng trước, quyết định sau:** Pass, Fail, Blocked và mức sẵn sàng phát hành phải phản ánh đúng phạm vi đã kiểm chứng.

Mục tiêu cuối cùng không phải tạo thật nhiều ticket hay chứng minh ai đúng trong một cuộc tranh luận. Mục tiêu là giúp nhóm hiểu chính xác hành vi của sản phẩm, xử lý rủi ro quan trọng và đưa ra quyết định chất lượng có trách nhiệm.
