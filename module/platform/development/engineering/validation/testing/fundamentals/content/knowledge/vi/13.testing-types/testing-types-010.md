# Một kịch bản có thể cung cấp bằng chứng cho nhiều đặc tính

Một học viên đăng nhập, mở bài tập, tải tệp PDF lên và nhận thông báo đã nộp. Trong cùng hành trình đó, nhóm kiểm thử có thể quan sát nhiều khía cạnh: hệ thống có lưu đúng tệp và trạng thái không; phản hồi có đủ nhanh không; thao tác có tiếp tục an toàn khi mạng chập chờn không; người học có thể xem bài của người khác không; thông báo có giúp họ hiểu chắc chắn rằng bài đã được nhận không; và luồng có hoạt động trên các trình duyệt được hỗ trợ không.

Đây là ví dụ về một **kịch bản kiểm thử cung cấp bằng chứng cho nhiều đặc tính chất lượng**. Thay vì nhìn một hành trình chỉ qua kết quả chức năng, nhóm thiết kế các điểm quan sát và oracle riêng để đánh giá những khía cạnh chất lượng có liên quan. Một lần thực thi có thể tạo ra nhiều loại bằng chứng, nhưng mỗi kết luận vẫn phải dựa trên tiêu chí, phép đo và phạm vi phù hợp.

Bài học thuộc chương **Các loại kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách thiết kế kịch bản có nhiều góc nhìn chất lượng, tổ chức nhiều oracle trong cùng hành trình, đánh giá giới hạn của bằng chứng và tránh kết luận vượt quá điều đã kiểm tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một kịch bản kiểm thử có thể tạo bằng chứng cho nhiều đặc tính chất lượng cùng lúc.
2. Phân biệt kịch bản, test case, test condition, oracle, observation, evidence và verdict.
3. Xác định những đặc tính chất lượng phù hợp với một hành trình nghiệp vụ, chẳng hạn tính phù hợp chức năng, hiệu năng, độ tin cậy, bảo mật, khả năng tương tác, tương thích và khả năng sử dụng.
4. Thiết kế nhiều oracle độc lập trong một kịch bản mà không trộn lẫn tiêu chí hoặc làm mơ hồ kết luận.
5. Xây dựng ma trận ánh xạ giữa đặc tính, rủi ro, test condition, phép đo, bằng chứng và phạm vi.
6. Nhận biết khi nào một lần chạy chỉ cung cấp tín hiệu ban đầu và khi nào cần một bộ kiểm thử chuyên biệt để có bằng chứng đủ mạnh.
7. Chọn cách kết hợp kiểm thử thủ công, tự động, ở các cấp độ khác nhau và trong các môi trường phù hợp.
8. Báo cáo kết quả theo từng đặc tính, nêu giới hạn, rủi ro còn lại và hành động tiếp theo.

## 1. Vì sao một kịch bản có thể kiểm tra nhiều đặc tính?

Một hành trình người dùng không chỉ có một kết quả. Khi người học nộp bài, họ cần thao tác đúng, nhận phản hồi đúng, dữ liệu được lưu, quyền được áp dụng, dịch vụ phản hồi trong thời gian chấp nhận được và hệ thống tiếp tục hoạt động khi có lỗi tạm thời. Những khía cạnh đó thuộc các đặc tính chất lượng khác nhau nhưng cùng xuất hiện trong một hoạt động nghiệp vụ.

Ví dụ, kịch bản “học viên nộp bài trước hạn” có thể tạo ra:

- Bằng chứng **tính phù hợp chức năng**: tệp hợp lệ được nhận, submission ID được tạo và trạng thái chuyển đúng.
- Bằng chứng **hiệu năng**: thời gian upload, thời gian xử lý và thời gian hiển thị xác nhận được đo.
- Bằng chứng **độ tin cậy**: khi phản hồi mạng bị gián đoạn, retry không tạo bản nộp trùng và trạng thái cuối nhất quán.
- Bằng chứng **bảo mật**: người khác không thể xem tệp hoặc metadata của học viên.
- Bằng chứng **khả năng tương tác**: API, object storage và dịch vụ thông báo trao đổi theo hợp đồng.
- Bằng chứng **khả năng sử dụng**: người học hiểu trạng thái và tìm được biên nhận nộp bài.
- Bằng chứng **tương thích**: hành trình hoạt động trong những trình duyệt/thiết bị thuộc phạm vi hỗ trợ.

Các đặc tính này không tự động được xác nhận chỉ vì kịch bản chạy đến cuối. Nhóm phải xác định trước **đang hỏi điều gì, đo ở đâu, expected là gì và bằng chứng nào đủ**. Một test E2E chạy trên một trình duyệt có thể cho tín hiệu chức năng và một mẫu thời gian phản hồi; nó không đủ chứng minh hiệu năng ở tải lớn, tương thích trên mọi thiết bị hoặc khả năng sử dụng với mọi nhóm người học.

### 1.1. Lợi ích của thiết kế đa đặc tính

Thiết kế hợp lý có thể:

- **Tăng giá trị của mỗi lần thực thi:** cùng một hành trình cung cấp dữ liệu cho nhiều câu hỏi chất lượng.
- **Phát hiện tương tác giữa các đặc tính:** ví dụ một cơ chế bảo mật làm tăng độ trễ hoặc một retry cải thiện độ tin cậy nhưng tạo bản ghi trùng.
- **Giảm khoảng trống giữa nhóm chức năng và phi chức năng:** nhóm không chỉ kiểm tra API trả đúng dữ liệu mà còn xem hệ thống phản hồi, bảo vệ và phục hồi ra sao.
- **Tạo bằng chứng gắn với bối cảnh thực:** phép đo được đặt trong hành trình người dùng thay vì chỉ là con số tách rời.
- **Hỗ trợ ưu tiên theo rủi ro:** tập trung vào những đặc tính có hậu quả lớn đối với hành trình trọng yếu.

### 1.2. Rủi ro khi gộp quá nhiều mục tiêu

Nếu nhồi quá nhiều mục tiêu vào một test case, nhóm có thể gặp:

- Kịch bản phức tạp, khó tái hiện và khó xác định nguyên nhân khi thất bại.
- Một lỗi setup khiến nhiều kết quả cùng không có giá trị.
- Oracle mâu thuẫn hoặc không rõ tiêu chí nào quyết định PASS.
- Test chạy lâu, khó bảo trì và dễ flaky.
- Một lần chạy tạo nhiều số đo nhưng không đủ mẫu để kết luận.
- Báo cáo “PASS toàn bộ” che khuất một đặc tính chưa được kiểm tra đủ.

Do đó, mục tiêu là **tái sử dụng hành trình và bằng chứng có liên quan**, đồng thời giữ từng kết luận chất lượng tách bạch và có thể truy vết.

## 2. Những khái niệm cần phân biệt

### 2.1. Kịch bản, test case và test condition

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Test scenario – kịch bản kiểm thử** | Mô tả hành trình hoặc tình huống lớn cần đánh giá | Học viên nộp một tệp PDF hợp lệ trước hạn |
| **Test condition – điều kiện kiểm thử** | Khía cạnh hoặc điều kiện cụ thể cần kiểm tra | Tệp được lưu đúng; người khác không đọc được; xác nhận xuất hiện trong giới hạn thời gian |
| **Test case – ca kiểm thử** | Định nghĩa tiền điều kiện, dữ liệu, hành động và expected | Tài khoản A nộp tệp F; kiểm tra response, bản ghi, thời gian và quyền |
| **Test procedure – thủ tục kiểm thử** | Trình tự thực thi và thu bằng chứng | Tạo fixture, đăng nhập, upload, chờ lưu, kiểm tra trạng thái và cleanup |
| **Test run – lần thực thi** | Một lần chạy ca/thủ tục trên build và môi trường cụ thể | Run R-104 trên build 2.4.1, trình duyệt B |

Một scenario có thể được phân rã thành nhiều test condition và nhiều test case. Một test case cũng có thể liên quan nhiều condition. Điều này tạo ra quan hệ nhiều-nhiều, vì thế cần ma trận truy vết thay vì giả định một scenario chỉ có một expected duy nhất.

### 2.2. Oracle, observation, evidence và verdict

- **Oracle:** căn cứ để xác định điều gì được xem là đúng hoặc đạt.
- **Observation:** điều nhóm thực sự quan sát được trong lần chạy.
- **Evidence:** dữ liệu, log, trace, ảnh, bản ghi, phép đo hoặc tài liệu hỗ trợ kết luận.
- **Verdict:** kết luận cho một condition hoặc tiêu chí, ví dụ PASS, FAIL, BLOCKED hay INCONCLUSIVE.

Ví dụ:

| Thành phần | Ví dụ cho hành trình nộp bài |
| --- | --- |
| Oracle chức năng | Bản nộp hợp lệ được lưu và có submission ID |
| Observation | API trả ID S-104, database có bản ghi tương ứng |
| Evidence | Response đã làm sạch, query read-only, request ID và timestamp |
| Verdict chức năng | PASS cho condition lưu bản nộp |
| Oracle hiệu năng | P95 thời gian phản hồi không vượt ngưỡng đã thống nhất trong tải đại diện |
| Observation hiệu năng | Một request mất 1,8 giây |
| Evidence hiệu năng | Báo cáo load test với phân phối thời gian và cấu hình tải |
| Verdict hiệu năng | Chưa thể kết luận từ một request; cần tập mẫu phù hợp |

Điểm quan trọng: **một observation không tự trở thành bằng chứng đủ mạnh**. Một số liệu latency đơn lẻ không chứng minh P95; một response 200 không chứng minh dữ liệu đã lưu; một screenshot thông báo thành công không chứng minh người dùng khác không thể đọc tệp.

### 2.3. Verdict theo từng đặc tính

Không nên gộp tất cả kết quả thành một trạng thái chung nếu mỗi đặc tính có oracle và phạm vi khác nhau. Một scenario có thể có:

- Chức năng: PASS.
- Bảo mật: FAIL.
- Hiệu năng: INCONCLUSIVE vì thiếu tải đại diện.
- Khả năng sử dụng: chưa đánh giá vì chưa có người tham gia phù hợp.
- Tương thích: PASS trên trình duyệt A, NOT RUN trên trình duyệt B.

Kết luận tổng thể phải phản ánh điều kiện phát hành và rủi ro, không dùng một chữ PASS để che các phần còn thiếu.

## 3. Đặc tính chất lượng có thể cùng xuất hiện trong một hành trình

Các mô hình chất lượng sản phẩm có thể được cập nhật theo phiên bản tiêu chuẩn hoặc bối cảnh ngành. Vì vậy, hãy dùng danh mục đặc tính được tổ chức/project thống nhất và tham chiếu đúng phiên bản áp dụng. Những nhóm dưới đây là cách nhìn thực hành thường gặp, không phải lời khẳng định rằng mọi dự án phải dùng cùng một danh sách.

### 3.1. Tính phù hợp chức năng (functional suitability)

Đánh giá hệ thống có cung cấp đúng chức năng, kết quả và độ chính xác cần thiết cho nhiệm vụ hay không.

Ví dụ trong nộp bài:

- Chấp nhận đúng định dạng và kích thước tệp.
- Áp dụng đúng deadline và quyền nộp.
- Tạo đúng bản ghi, ID và trạng thái.
- Không xác nhận thành công khi dữ liệu chưa được lưu.

Oracle thường đến từ yêu cầu, quy tắc nghiệp vụ, hợp đồng API và dữ liệu tham chiếu độc lập.

### 3.2. Hiệu năng và hiệu quả sử dụng tài nguyên (performance efficiency)

Đánh giá thời gian phản hồi, throughput, khả năng chịu tải và mức sử dụng tài nguyên trong điều kiện xác định.

Ví dụ:

- Thời gian từ lúc upload bắt đầu đến khi server xác nhận nhận tệp.
- Thời gian từ khi server nhận đến khi metadata và nội dung có thể truy xuất.
- P95/P99 latency dưới tải đại diện.
- CPU, memory, storage throughput và queue age trong lúc tải.

Một lần chạy hành trình có thể ghi thời gian của request; để kết luận hiệu năng, cần mô hình tải, cỡ mẫu, cửa sổ đo và môi trường phù hợp.

### 3.3. Độ tin cậy (reliability)

Đánh giá khả năng thực hiện chức năng ổn định trong điều kiện và khoảng thời gian xác định, bao gồm xử lý lỗi, phục hồi và duy trì trạng thái nhất quán.

Ví dụ:

- Mạng mất phản hồi sau khi server lưu; retry không tạo bản nộp trùng.
- Storage timeout; hệ thống không báo thành công giả.
- Worker xử lý callback chậm; trạng thái cuối được cập nhật đúng.
- Dịch vụ phục hồi mà không mất dữ liệu đã xác nhận.

Reliability thường cần nhiều lần chạy, thử lỗi có kiểm soát hoặc quan sát trong khoảng thời gian, không thể suy từ một lần thành công đơn lẻ.

### 3.4. Bảo mật (security)

Đánh giá khả năng bảo vệ confidentiality, integrity, authenticity, accountability và các mục tiêu liên quan theo chính sách.

Ví dụ:

- Học viên A chỉ đọc bài của A.
- Người khác không thể xem tệp bằng cách đổi resource ID.
- Hành động chấm điểm được kiểm tra quyền và ghi audit.
- Session hết hạn hoặc bị thu hồi không tiếp tục cho phép thao tác nhạy cảm.

Một scenario có thể tạo request được phép và request bị từ chối để kiểm tra nhiều điều kiện bảo mật. Cần dùng tài khoản và dữ liệu giả trong môi trường được phép.

### 3.5. Khả năng tương thích và khả năng tương tác (compatibility/interoperability)

Khả năng tương thích xem hệ thống hoạt động phù hợp với môi trường, thiết bị, trình duyệt hoặc phần mềm khác thuộc phạm vi hỗ trợ. Khả năng tương tác xem các thành phần trao đổi và sử dụng thông tin đúng theo hợp đồng.

Ví dụ:

- Luồng nộp bài hoạt động trên các browser/version được hỗ trợ.
- API và object storage thống nhất metadata, checksum và trạng thái.
- Dịch vụ thông báo nhận đúng event schema và không gửi lặp ngoài ý muốn.

Chạy trên một browser không chứng minh tương thích trên toàn bộ ma trận thiết bị. Gọi một API mock cũng không chứng minh tích hợp thật hoạt động đúng.

### 3.6. Khả năng sử dụng và tương tác (usability/interaction capability)

Đánh giá người dùng có thể hiểu, học và hoàn thành nhiệm vụ hiệu quả trong bối cảnh dự kiến hay không.

Ví dụ:

- Người học biết upload đang diễn ra hay đã hoàn tất.
- Thông báo lỗi giúp họ khắc phục thay vì gửi lại nhiều lần.
- Biên nhận có thể tìm lại và hiểu được.
- Luồng có thể thao tác bằng bàn phím hoặc công nghệ hỗ trợ nếu đó là yêu cầu.

Automation có thể xác nhận thành phần hiển thị, trạng thái và khả năng thao tác cơ bản; nó không tự chứng minh người dùng thật hiểu đúng. Usability cần quan sát, thử nghiệm với người dùng đại diện hoặc phương pháp đánh giá phù hợp.

### 3.7. Khả năng bảo trì (maintainability) và khả năng thay đổi

Một scenario runtime hiếm khi đủ để đánh giá maintainability. Bằng chứng thường đến từ cấu trúc code, độ phức tạp, review, static analysis, modularity và khả năng thay đổi an toàn.

Tuy vậy, cùng một thay đổi end-to-end có thể gợi ý câu hỏi bảo trì: việc sửa một rule nộp bài có yêu cầu thay đổi quá nhiều module không? Regression có dễ chạy không? Trace và log có giúp định vị vấn đề không? Những câu hỏi này cần evidence riêng từ code review, phân tích tĩnh và quy trình thay đổi.

### 3.8. An toàn, quyền riêng tư và các đặc tính chuyên ngành

Trong một số lĩnh vực, safety, privacy, accessibility, interoperability hoặc khả năng phục hồi có thể là đặc tính riêng với tiêu chí bắt buộc. Hãy xác định theo tiêu chuẩn, hợp đồng và chính sách thực tế của sản phẩm. Không nên gộp một yêu cầu an toàn hoặc tuân thủ vào một chỉ số tổng hợp rồi bỏ qua điều kiện bắt buộc.

## 4. Thiết kế một scenario đa đặc tính theo trình tự

Một quy trình thiết kế thực tế có thể gồm tám bước.

### Bước 1 – Chọn hành trình nghiệp vụ có giá trị

Chọn một hành trình quan trọng, có nhiều thành phần hoặc rủi ro đáng kể, ví dụ đăng nhập và xem điểm, nộp bài, thanh toán, đăng ký lớp hoặc hoàn tiền.

Không cần cố gắng làm mọi scenario thành đa đặc tính. Hãy chọn hành trình mà các đặc tính thực sự cùng xuất hiện và có thể quan sát hợp lý.

### Bước 2 – Xác định tài sản, người dùng và rủi ro

Ghi rõ:

- Người dùng/role và mục tiêu.
- Dữ liệu hoặc tài sản cần bảo vệ.
- Các dịch vụ và ranh giới tích hợp.
- Hậu quả nếu hành vi sai, chậm, mất hoặc bị truy cập trái phép.
- Điều kiện môi trường có thể làm thay đổi kết quả.

### Bước 3 – Chọn các đặc tính liên quan

Không chọn theo danh sách cho đủ. Với mỗi đặc tính, trả lời:

- Đặc tính này có ảnh hưởng tới nhiệm vụ không?
- Rủi ro nào làm nó quan trọng?
- Có thể quan sát hoặc đo trong scenario này không?
- Có oracle và môi trường phù hợp không?

Nếu không thể đo đáng tin trong cùng lần chạy, ghi nó thành hoạt động bổ sung hoặc test suite liên quan.

### Bước 4 – Viết test condition riêng cho từng đặc tính

Ví dụ:

| Đặc tính | Test condition |
| --- | --- |
| Chức năng | Tệp hợp lệ được lưu và tạo đúng trạng thái |
| Hiệu năng | Thời gian xử lý upload nằm trong giới hạn dưới tải đại diện |
| Độ tin cậy | Retry sau khi response mất không tạo bản ghi trùng |
| Bảo mật | Tài khoản khác không đọc được tệp hoặc metadata |
| Tương thích | Hành trình hoạt động trên browser/version trong phạm vi hỗ trợ |
| Khả năng sử dụng | Người học hiểu trạng thái và tìm được biên nhận |

### Bước 5 – Xác định oracle và cách đo

Mỗi condition cần nêu:

- Expected hoặc ngưỡng.
- Nguồn dữ liệu có thẩm quyền.
- Điểm đo và đơn vị.
- Mẫu số/cửa sổ nếu là tỷ lệ hoặc phân vị.
- Cách xử lý timeout, trạng thái không kết luận được và ngoại lệ.

Ví dụ không viết “upload nhanh”. Hãy ghi ngưỡng thời gian, kích thước tệp, tải, môi trường, điểm bắt đầu/kết thúc và percentile nếu mục tiêu là P95.

### Bước 6 – Chuẩn bị dữ liệu, môi trường và công cụ

Chuẩn bị tài khoản/role, tệp giả, deadline, trạng thái storage, network profile, browser matrix, dữ liệu truy vết và cơ chế cleanup. Không sử dụng dữ liệu thật hoặc phụ thuộc production ngoài phạm vi được phép.

### Bước 7 – Thực thi và thu evidence theo từng condition

Một test run có thể tạo nhiều observation. Gắn chúng với cùng run ID nhưng lưu verdict riêng. Nếu một điều kiện setup không đạt, xác định condition nào bị ảnh hưởng; không tự động đánh FAIL mọi đặc tính.

### Bước 8 – Tổng hợp và xác định phần cần test chuyên biệt

Xem evidence nào đủ, evidence nào chỉ là tín hiệu, test nào cần lặp hoặc chạy trên môi trường khác. Mở test suite bổ sung cho tải lớn, bảo mật chuyên sâu, usability với người dùng hoặc ma trận tương thích nếu scenario đơn chưa đủ.

~~~mermaid
flowchart TD
    A["Chọn hành trình nghiệp vụ"] --> B["Xác định asset và rủi ro"]
    B --> C["Chọn đặc tính liên quan"]
    C --> D["Viết condition riêng"]
    D --> E["Định nghĩa oracle và phép đo"]
    E --> F["Chuẩn bị dữ liệu, công cụ, môi trường"]
    F --> G["Thực thi scenario và thu nhiều observation"]
    G --> H["Đánh giá verdict riêng từng condition"]
    H --> I["Xác định coverage gap và test bổ sung"]
~~~

## 5. Ví dụ xuyên suốt: nộp bài trực tuyến

### 5.1. Bối cảnh và yêu cầu

Nền tảng học tập cho phép học viên nộp một tệp PDF trước deadline. Hệ thống kiểm tra quyền, nhận tệp, lưu nội dung và metadata, tạo submission ID, rồi hiển thị biên nhận.

Giả sử các quy tắc nghiệp vụ đã được thống nhất:

1. Chỉ học viên ACTIVE có quyền nộp bài trong lớp được giao.
2. Tệp PDF hợp lệ không vượt quá 20 MiB được chấp nhận trước hoặc đúng deadline theo timestamp server.
3. Trạng thái SUBMITTED chỉ được trả sau khi nội dung và metadata đã được lưu theo cơ chế bền vững của hệ thống.
4. Retry cùng ý định nộp theo idempotency key hợp lệ không tạo bản nộp thứ hai.
5. Học viên chỉ xem và tải bản nộp của chính mình; giảng viên được phân công mới xem được bài của lớp.
6. Giao diện hiển thị trạng thái rõ ràng và cung cấp mã/biên nhận có thể xem lại.

Đây là giả định phục vụ bài học. Một dự án thật cần chốt thêm quy tắc làm tròn thời gian, xử lý file có nội dung không hợp lệ, trạng thái khi storage chậm, retention, quyền của trợ giảng và yêu cầu accessibility.

### 5.2. Scenario chính

**SC-SUB-01 – Học viên nộp PDF hợp lệ và xác nhận kết quả**

- Actor: học viên A đang ACTIVE, được giao bài.
- Resource: bài tập AS-10 và tệp PDF giả F-01.
- Precondition: bài còn hạn; tệp không vượt 20 MiB; storage và API sẵn sàng; chưa có bản nộp cho run ID.
- Action: A đăng nhập, mở bài tập, chọn F-01 và gửi; hệ thống xử lý, lưu và trả kết quả.
- Postcondition: có đúng một bản nộp hợp lệ; trạng thái và biên nhận nhất quán.

### 5.3. Ánh xạ scenario tới nhiều đặc tính

| Đặc tính | Câu hỏi kiểm thử | Observation/evidence | Giới hạn của một lần chạy |
| --- | --- | --- | --- |
| Chức năng | Có nhận đúng tệp và tạo đúng bản nộp không? | Response, submission ID, metadata và nội dung lưu | Chỉ xác nhận dữ liệu/điều kiện của ca |
| Hiệu năng | Hành trình mất bao lâu? | Timestamp upload, server processing, confirmation | Một mẫu không đủ kết luận P95 hoặc tải cao |
| Độ tin cậy | Khi phản hồi chậm hoặc mất, trạng thái có nhất quán không? | Retry, idempotency key, số bản ghi, trạng thái cuối | Cần fault injection và nhiều tình huống phục hồi |
| Bảo mật | Chủ thể khác có đọc/tải được bài không? | API request với principal khác, response và DB | Cần thêm role, tenant, session và resource matrix |
| Tương tác giữa dịch vụ | Storage và API trao đổi đúng không? | Trace, callback, checksum, event schema | Mock không thay thế tích hợp thật |
| Khả năng sử dụng | Người học hiểu đã nộp và tìm được biên nhận không? | Quan sát nhiệm vụ, lỗi thao tác, phản hồi người tham gia | Automation không thay thế validation với người dùng |
| Tương thích | Hành trình có hoạt động trên cấu hình hỗ trợ không? | Kết quả cùng test trên browser/device matrix | Một browser chỉ bao phủ một cấu hình |
| Khả năng bảo trì | Có thể thay đổi và kiểm tra lại luồng dễ dàng không? | Review code, static analysis, modularity và testability | Không thể kết luận chỉ từ runtime scenario |

### 5.4. Các oracle tách biệt

**Oracle chức năng**

- Tệp được lưu đúng theo checksum hoặc phương pháp xác minh đã thống nhất.
- Metadata gắn đúng học viên, bài tập và thời điểm server.
- Chỉ một submission ID được tạo cho ý định nộp.
- Trạng thái cuối là SUBMITTED theo hợp đồng.

**Oracle hiệu năng**

- Xác định điểm bắt đầu và kết thúc phép đo.
- Chốt kích thước tệp, loại mạng, browser, môi trường và tải.
- Đặt ngưỡng latency và percentile theo mục tiêu.
- Thu đủ số mẫu và loại bỏ/ghi nhận các yếu tố nhiễu theo quy tắc.

**Oracle độ tin cậy**

- Mô phỏng response mất sau khi server đã lưu.
- Retry dùng cùng idempotency key và payload.
- Chỉ một bản nộp cuối cùng tồn tại.
- Client có thể truy vấn trạng thái và nhận kết quả nhất quán.

**Oracle bảo mật**

- A truy cập được bản nộp của A.
- B không đọc được nội dung hoặc metadata riêng tư của A.
- Request bị từ chối không tạo side effect.
- Quyền được kiểm tra ở server, không phụ thuộc nút UI.

**Oracle khả năng sử dụng**

- Người tham gia nhận biết rõ đang upload, đã nhận hay thất bại.
- Người tham gia tìm được biên nhận mà không cần hướng dẫn ngoài dự kiến.
- Thông báo lỗi chỉ dẫn bước tiếp theo và không khiến họ gửi lặp không cần thiết.

Những oracle này không nên bị rút gọn thành một assertion “trang hiển thị thành công”. Chúng cần được đánh giá độc lập.

### 5.5. Tổ chức một lần chạy và các lần chạy bổ sung

Một test run chức năng trên browser desktop có thể thu response, checksum, ID, timestamp và screenshot. Sau đó:

- Chạy lại cùng hành trình với network profile có độ trễ và mất gói được kiểm soát để đánh giá phục hồi.
- Chạy test API với tài khoản B để kiểm tra quyền object-level.
- Lặp hành trình trên browser/mobile thuộc ma trận hỗ trợ.
- Dùng bộ tải riêng để đo latency ở concurrency mục tiêu.
- Mời người dùng đại diện thực hiện nhiệm vụ để đánh giá khả năng sử dụng.

Đây vẫn là một **họ scenario có chung hành trình nghiệp vụ**, nhưng các biến thể và test run có mục tiêu/điều kiện riêng. Nhóm có thể tái sử dụng fixture, helper và trace ID, song phải giữ rõ môi trường và verdict.

## 6. Thiết kế ma trận truy vết đa đặc tính

Ma trận giúp nhìn thấy mỗi đặc tính được kiểm tra bằng condition nào và evidence nào. Nó cũng làm lộ khoảng trống: có đặc tính được nhắc trong kế hoạch nhưng chưa có test hoặc oracle.

### 6.1. Mẫu ma trận

| Scenario | Đặc tính | Risk/requirement | Condition | Oracle/measure | Evidence | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| SC-SUB-01 | Functional | REQ-SUB-01 | Lưu PDF hợp lệ | ID, metadata, checksum | Response + read-only record | PASS/FAIL |
| SC-SUB-01 | Performance | NFR-SUB-02 | Thời gian xác nhận | P95 theo tải đã chốt | Load report | PASS/FAIL/INCONCLUSIVE |
| SC-SUB-01 | Reliability | RISK-SUB-03 | Retry sau mất response | Một bản nộp cuối | Trace + record count | PASS/FAIL |
| SC-SUB-01 | Security | SEC-SUB-04 | Người khác truy cập | Không lộ nội dung | API response + state | PASS/FAIL |
| SC-SUB-01 | Usability | UX-SUB-05 | Hiểu trạng thái | Tỷ lệ hoàn thành và quan sát | Session notes | PASS/FAIL/INCONCLUSIVE |
| SC-SUB-01 | Compatibility | COMP-SUB-06 | Browser được hỗ trợ | Hành vi nhất quán | Matrix report | PASS/FAIL/NOT RUN |

### 6.2. Truy vết hai chiều

Truy vết từ yêu cầu tới test giúp biết mỗi mục tiêu đã có bằng chứng chưa. Truy vết ngược từ finding tới yêu cầu/risk giúp biết vấn đề ảnh hưởng điều gì và cần cập nhật test nào.

Ví dụ:

~~~text
Requirement / risk
    -> Quality characteristic
        -> Test condition
            -> Scenario / test case
                -> Test procedure / fixture
                    -> Test run / observation
                        -> Evidence / verdict
                            -> Defect / decision / follow-up
~~~

Nếu một defect bảo mật được phát hiện sau phát hành, nhóm có thể truy ngược xem policy nào thiếu, condition nào chưa có, test nào chưa chạy và vì sao. Nếu một yêu cầu thay đổi, nhóm có thể xác định fixture, oracle và test run cần cập nhật.

### 6.3. Đánh giá coverage theo đặc tính và rủi ro

Không nên chỉ đếm số scenario. Hãy xem:

- Mỗi rủi ro quan trọng có condition tương ứng chưa?
- Condition có oracle rõ và bằng chứng đáng tin chưa?
- Ca đã chạy trên build/môi trường nào?
- Có bao phủ positive/negative, biên, trạng thái lỗi và retry chưa?
- Có nhóm người dùng, thiết bị hoặc phụ thuộc nào chưa được đại diện?
- Bằng chứng có đủ mẫu hoặc thời gian cho kết luận định lượng không?
- Có finding hoặc ngoại lệ nào chưa được xử lý?

Một đặc tính có thể được bao phủ bởi nhiều scenario; một scenario có thể liên quan nhiều đặc tính. Coverage nên phản ánh **chất lượng bằng chứng và mức rủi ro**, không chỉ số ô được đánh dấu.

## 7. Khi nào nên kết hợp, khi nào nên tách?

Không có quy tắc rằng mọi test phải kiểm tra một đặc tính duy nhất hoặc mọi test phải đa đặc tính. Quyết định phụ thuộc mục tiêu, tính độc lập của oracle, khả năng cô lập lỗi và chi phí.

### 7.1. Nên kết hợp khi

- Các đặc tính xuất hiện tự nhiên trong cùng hành trình.
- Cùng dữ liệu và môi trường có thể tạo bằng chứng đáng tin cho nhiều condition.
- Observation có thể tách và gắn oracle riêng.
- Việc kết hợp giúp phát hiện tương tác, ví dụ bảo mật ảnh hưởng hiệu năng hoặc retry ảnh hưởng tính toàn vẹn.
- Chi phí setup cao và tái sử dụng fixture/procedure giúp tăng hiệu quả mà không làm mơ hồ kết luận.

### 7.2. Nên tách khi

- Một mục tiêu cần tải, thời lượng hoặc cỡ mẫu khác hẳn.
- Test có thể gây nhiễu hoặc làm thay đổi dữ liệu của mục tiêu khác.
- Khi một condition fail, việc xác định nguyên nhân sẽ rất khó nếu gộp.
- Một hoạt động cần người tham gia hoặc chuyên môn riêng, như usability study hoặc penetration test.
- Một mục tiêu cần môi trường khác, ví dụ performance lab so với staging thông thường.
- Rủi ro cao yêu cầu phép thử chuyên biệt, cô lập và kiểm soát chặt.

### 7.3. Ví dụ: một lần chạy có thể cho nhiều evidence nhưng không thay test chuyên biệt

| Một scenario E2E có thể ghi nhận | Bộ test chuyên biệt vẫn cần khi |
| --- | --- |
| Thời gian phản hồi của một hành trình | Cần P95/P99, throughput, soak hoặc stress test |
| Người dùng A không đọc được resource của B trong một trường hợp | Cần ma trận role/tenant/object/action và kiểm tra sâu |
| Tệp lưu đúng trên một cấu hình | Cần tương thích nhiều browser, thiết bị, mạng và kích thước |
| Retry một lần không tạo trùng | Cần concurrency, retry storm, timeout và phục hồi nhiều trạng thái |
| Người tham gia hoàn thành một nhiệm vụ | Cần nghiên cứu usability có mẫu, nhóm và bối cảnh đại diện |
| API và storage trao đổi thành công | Cần contract test, lỗi phụ thuộc và version compatibility |

### 7.4. Tránh làm nhiễu giữa các phép đo

Nếu một scenario đồng thời bật tracing chi tiết, chạy scanner, tạo tải lớn và đo latency, overhead của công cụ có thể làm thay đổi kết quả. Nếu security test tạo nhiều request bị từ chối trong lúc đo performance, tỷ lệ lỗi và tài nguyên sẽ bị ảnh hưởng.

Giải pháp:

- Tách test run đo hiệu năng khỏi các phép đo có instrumentation nặng nếu cần.
- Ghi cấu hình observability và overhead đã biết.
- Dùng namespace/fixture độc lập.
- Xác định thứ tự hoặc chạy song song có kiểm soát.
- Không so sánh số đo giữa môi trường khác nhau mà không giải thích khác biệt.
- Lặp lại phép đo quan trọng và phân tích biến thiên.

## 8. Kết hợp kiểm thử thủ công và tự động

Một scenario đa đặc tính không nhất thiết phải được tự động hóa toàn bộ. Chọn phương pháp theo loại evidence.

| Hoạt động | Tự động phù hợp khi | Thủ công phù hợp khi |
| --- | --- | --- |
| Chức năng | Quy tắc ổn định, expected rõ, cần chạy lặp | Khám phá hành vi mới hoặc yêu cầu chưa rõ |
| Hiệu năng | Tạo tải, đo thời gian, thu metric có thể lặp | Đánh giá cảm nhận tốc độ và bối cảnh sử dụng |
| Độ tin cậy | Mô phỏng timeout, retry, fault và xác minh trạng thái | Điều tra tình huống phức tạp, đánh giá workaround |
| Bảo mật | API regression, role matrix, scanner và policy checks | Threat modeling, review logic và kiểm tra chuyên sâu |
| Tương thích | Chạy browser/device matrix bằng automation | Kiểm tra hiển thị, thao tác và khác biệt tinh tế |
| Khả năng sử dụng | Smoke accessibility, trạng thái, điều hướng cơ bản | Quan sát người dùng, phỏng vấn và usability study |
| Tương tác dịch vụ | Contract/integration tests | Review hợp đồng và điều tra lỗi liên hệ thống |

Automation có lợi thế về tốc độ, tính lặp lại và khả năng tích hợp CI. Nhưng script có thể kiểm tra sai oracle, flaky hoặc bỏ qua hành vi người dùng. Kiểm thử thủ công linh hoạt và giàu ngữ cảnh nhưng cần ghi chép, người thực hiện có kỹ năng và khả năng tái hiện.

Một chiến lược hiệu quả thường tự động hóa các condition ổn định, lặp lại và có oracle rõ; dùng kiểm thử thủ công/validation cho các câu hỏi cần khám phá, phán đoán hoặc quan sát con người.

## 9. Liên hệ với các cấp độ kiểm thử

Một đặc tính chất lượng có thể cần bằng chứng ở nhiều cấp độ. Scenario đa đặc tính thường là sợi dây liên kết, còn các phép thử chuyên biệt cung cấp bằng chứng sâu tại từng cấp.

| Cấp độ | Ví dụ đóng góp cho scenario nộp bài |
| --- | --- |
| **Unit** | Kiểm tra quy tắc deadline, giới hạn file, tính idempotency ở logic đơn vị |
| **Component** | Kiểm tra Submission Service xử lý trạng thái và lỗi storage adapter |
| **Integration** | Kiểm tra API, database, object storage và callback phối hợp đúng |
| **System/E2E** | Kiểm tra toàn bộ hành trình từ đăng nhập đến biên nhận |
| **Acceptance/validation** | Xác minh người học và giảng viên hoàn thành nhiệm vụ trong bối cảnh sử dụng |

Không nên cố kiểm tra mọi đặc tính chỉ ở E2E. Ví dụ:

- Logic phân quyền có thể được kiểm tra ở unit/component và API security test; E2E xác nhận hành trình tổng thể.
- Hiệu năng cần load/performance test ở môi trường thích hợp, không chỉ một test browser.
- Maintainability cần review và static analysis, không thể suy ra từ một hành trình.
- Usability cần người dùng đại diện và nhiệm vụ thực, không chỉ assertion về text.

## 10. Đánh giá độ mạnh của bằng chứng

Một kết luận tốt cần nói rõ bằng chứng mạnh tới đâu và giới hạn ở đâu.

### 10.1. Các yếu tố ảnh hưởng độ mạnh

1. **Tính phù hợp:** phép đo có thực sự đại diện cho đặc tính đang đánh giá không?
2. **Tính độc lập:** oracle có được xác định độc lập với kết quả thực tế không?
3. **Tính đại diện:** dữ liệu, tải, thiết bị, người dùng và môi trường có phù hợp phạm vi không?
4. **Độ lặp lại:** kết quả có thể tái hiện và biến thiên có được hiểu không?
5. **Tính toàn vẹn:** evidence có gắn đúng build, cấu hình, test run và timestamp không?
6. **Phạm vi:** các condition quan trọng nào chưa được thử?
7. **Tính xác thực:** nguồn evidence có đáng tin và không bị thay đổi ngoài kiểm soát không?

### 10.2. Tín hiệu, bằng chứng và kết luận

| Mức | Ví dụ | Cách diễn đạt |
| --- | --- | --- |
| Tín hiệu ban đầu | Một request hoàn tất trong 1,8 giây | “Lần chạy này ghi nhận 1,8 giây trong cấu hình đã nêu.” |
| Evidence có kiểm soát | 1.000 lần chạy theo mô hình tải đã định nghĩa, có phân phối latency | “Trong tải và môi trường này, P95 là X theo phương pháp đo đã mô tả.” |
| Kết luận có phạm vi | Các ngưỡng và condition của test plan đều đạt trên build/môi trường đã nêu | “Đặc tính hiệu năng đạt các tiêu chí trong phạm vi test này.” |
| Khẳng định vượt mức | “Hệ thống luôn nhanh trong mọi điều kiện.” | Không thể suy ra từ một test plan hữu hạn |

### 10.3. Oracle cần độc lập

Nếu expected total được tính bằng cùng hàm tính tiền mà sản phẩm sử dụng, test có thể lặp lại cùng một defect ở cả actual và expected. Nếu quyền được xác minh bằng cùng một helper lỗi, test có thể cho PASS giả.

Hãy xây oracle từ nguồn phù hợp:

- Quy tắc nghiệp vụ đã duyệt.
- Tính toán độc lập.
- Bản ghi có thẩm quyền.
- Hợp đồng API.
- Mục tiêu chất lượng/SLO.
- Tiêu chí nghiên cứu và phương pháp quan sát đã xác định.

Oracle không nhất thiết luôn là một con số. Với usability, nó có thể là tiêu chí hoàn thành nhiệm vụ, tỷ lệ trợ giúp hoặc mô tả hành vi cần quan sát.

## 11. Báo cáo kết quả đa đặc tính

Báo cáo phải giúp người đọc biết scenario nào đã chạy, các đặc tính nào đã được đánh giá, bằng chứng gì hỗ trợ và điều gì vẫn chưa rõ.

### 11.1. Cấu trúc báo cáo đề xuất

~~~text
Scenario ID / tên:
Mục tiêu nghiệp vụ:
Build / commit:
Môi trường / cấu hình:
Test data / fixture:
Thiết bị / browser / tải:
Ngày giờ / người thực hiện:

Đặc tính 1:
  Risk / requirement:
  Test condition:
  Oracle / threshold:
  Observation:
  Evidence reference:
  Verdict:
  Limitation:

Đặc tính 2:
  Risk / requirement:
  Test condition:
  Oracle / threshold:
  Observation:
  Evidence reference:
  Verdict:
  Limitation:

Defect / incident liên quan:
Condition chưa chạy / blocked:
Rủi ro còn lại:
Quyết định / người phê duyệt:
Hành động tiếp theo / owner / due date:
~~~

### 11.2. Ví dụ báo cáo ngắn

Giả sử test run trên build R-12 cho kết quả:

| Đặc tính | Kết quả | Bằng chứng | Giới hạn |
| --- | --- | --- | --- |
| Chức năng | PASS | Có submission ID, checksum khớp, trạng thái SUBMITTED | Chỉ một tệp PDF và một tài khoản |
| Hiệu năng | INCONCLUSIVE | Một lần upload 2,1 giây | Chưa có tải đại diện và mẫu P95 |
| Độ tin cậy | PASS cho một tình huống retry | Cùng key tạo một bản ghi | Chưa thử đồng thời nhiều client |
| Bảo mật | FAIL | Tài khoản B đọc được metadata của A | Nội dung file chưa xác minh bị lộ; cần điều tra phạm vi |
| Khả năng sử dụng | NOT RUN | Chưa có người tham gia | Cần usability session |
| Tương thích | PASS trên browser X | Test run tự động trên phiên bản đã ghi | Browser Y và mobile chưa chạy |

Kết luận tổng thể không phải PASS vì có một finding bảo mật chưa đạt. Báo cáo cần nêu phạm vi dữ liệu bị ảnh hưởng, biện pháp giảm tác động và quyết định theo chính sách. Kết quả hiệu năng và usability vẫn chưa đủ bằng chứng, dù scenario chức năng đã chạy thành công.

### 11.3. Không cộng điểm các đặc tính một cách tùy tiện

Không nên lấy trung bình điểm chức năng, bảo mật, hiệu năng và usability để nói sản phẩm đạt 90%. Một lỗi lộ dữ liệu nghiêm trọng không thể được bù bằng giao diện đẹp hoặc latency thấp. Nếu tổ chức có mô hình scoring, phải định nghĩa trọng số, ngưỡng bắt buộc, cách xử lý điều kiện không đạt và người phê duyệt. Các yêu cầu bắt buộc thường cần gate riêng.

## 12. Các lỗi thiết kế thường gặp và cách khắc phục

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một expected chung cho scenario | Không biết đặc tính nào đã đạt | Tách condition và oracle theo đặc tính |
| Xem mọi observation là evidence đủ | Kết luận vượt phạm vi | Đánh giá mẫu, môi trường, tính đại diện và nguồn |
| Dùng một lần chạy để kết luận performance | Không có phân phối hoặc tải đại diện | Dùng load test và phương pháp đo riêng |
| Chỉ kiểm tra UI cho security | API có thể vẫn cho phép hành vi trái quyền | Kiểm tra backend và trạng thái dữ liệu |
| Dùng mock cho mọi interoperability | Không thấy lệch hợp đồng thật | Kết hợp contract và integration test |
| Gộp usability vào automation | Không biết người dùng thật có hiểu hay không | Thực hiện validation với người dùng đại diện |
| Chạy quá nhiều mục tiêu cùng lúc | Khó cô lập nguyên nhân, số đo nhiễu | Tách run hoặc phân đoạn theo mục tiêu |
| Không ghi môi trường/phiên bản | Không tái hiện và so sánh được | Gắn metadata đầy đủ cho run |
| Dùng một tài khoản cho mọi vai trò | Không kiểm tra được ranh giới quyền | Fixture riêng theo principal và resource |
| Đánh dấu toàn scenario PASS dù một condition chưa chạy | Che giấu coverage gap | Verdict riêng, tổng kết theo gate và risk |
| Tối ưu số lượng test case | Tăng số lượng nhưng không tăng chất lượng evidence | Đánh giá condition và risk coverage |
| Không cập nhật test sau incident | Lỗi cũ có thể tái diễn | Truy vết finding về yêu cầu, test và monitoring |

## 13. Bài tập thực hành: một hành trình đăng ký lớp học

Nền tảng học tập cho phép học viên đăng ký một lớp. Quy tắc giả định:

- Học viên ACTIVE đủ quyền có thể đăng ký lớp còn chỗ.
- Lớp có tối đa 30 học viên ở trạng thái CONFIRMED.
- Khi đăng ký thành công, hệ thống tạo registration ID và hiển thị xác nhận.
- Hai yêu cầu đồng thời không được làm số CONFIRMED vượt 30.
- Học viên chỉ xem thông tin đăng ký của mình.
- Giảng viên được phân công xem danh sách lớp của mình.

Nhóm muốn dùng scenario “học viên đăng ký lớp còn chỗ” để tạo bằng chứng cho nhiều đặc tính.

### Câu hỏi

1. Chọn ít nhất năm đặc tính chất lượng có liên quan và giải thích vì sao.
2. Viết test condition riêng cho từng đặc tính.
3. Xác định oracle và evidence cho condition chức năng, độ tin cậy, bảo mật và hiệu năng.
4. Một lần chạy với một học viên nhận registration ID trong 0,4 giây có đủ chứng minh hiệu năng và concurrency không? Vì sao?
5. Đề xuất một biến thể kiểm thử để đánh giá tranh chỗ cuối và một biến thể để đánh giá quyền xem đăng ký.
6. Viết một kết luận ngắn có nêu rõ phần đã đạt và phần chưa đủ bằng chứng.

### Lời giải định hướng

**1. Đặc tính liên quan:**

- Chức năng: đăng ký đúng lớp, tạo đúng ID và trạng thái.
- Hiệu năng: thời gian phản hồi và thời gian cập nhật trạng thái.
- Độ tin cậy: hai yêu cầu tranh chỗ cuối không vượt sức chứa; retry không tạo đăng ký trùng nếu có quy tắc idempotency.
- Bảo mật: học viên chỉ xem đăng ký của mình; giảng viên chỉ xem lớp được phân công.
- Tương tác: API đăng ký, service quản lý lớp và database đồng bộ trạng thái.
- Khả năng sử dụng: người học hiểu lớp đã đăng ký hay thất bại.

**2. Test condition ví dụ:**

| Đặc tính | Condition |
| --- | --- |
| Chức năng | Học viên ACTIVE đăng ký lớp còn chỗ được tạo một registration |
| Hiệu năng | Thời gian phản hồi nằm trong ngưỡng đã định ở tải đại diện |
| Độ tin cậy | Hai yêu cầu tranh chỗ cuối không làm CONFIRMED vượt 30 |
| Bảo mật | Học viên B không đọc đăng ký riêng của A |
| Tương tác | Registration service và class service thống nhất trạng thái |
| Khả năng sử dụng | Học viên nhận biết rõ kết quả và tìm lại thông tin đăng ký |

**3. Oracle/evidence:**

- Chức năng: số CONFIRMED trước/sau, registration ID, bản ghi và trạng thái.
- Độ tin cậy: chạy đồng thời hai request khi còn một chỗ; xác minh chỉ một request được xác nhận và số lượng cuối không vượt 30.
- Bảo mật: A đọc đăng ký A được phép; B đọc đăng ký A bị từ chối; dữ liệu không đổi và không lộ nội dung.
- Hiệu năng: đo từ thời điểm request được gửi tới response/hoàn tất nghiệp vụ theo định nghĩa; cần nhiều mẫu, concurrency và môi trường phù hợp.

**4. Không đủ:** 0,4 giây là một observation cho một lần chạy. Nó không mô tả P95/P99, throughput, saturation hoặc hành vi khi hai yêu cầu tranh chỗ. Cần mô hình tải và phép thử đồng thời riêng.

**5. Biến thể:**

- Tranh chỗ cuối: tạo lớp có 29 CONFIRMED, hai tài khoản thử gửi request đồng thời; xác minh chỉ một registration thành công và số cuối bằng 30.
- Quyền xem: A tạo đăng ký; B dùng session của mình gọi API đọc registration ID của A; xác minh không nhận dữ liệu và không có side effect.

**6. Kết luận mẫu:**

> “Trên build B-12, chức năng đăng ký cơ bản PASS với fixture lớp còn chỗ và tạo đúng registration ID. Kịch bản tranh chỗ cuối chưa chạy nên độ tin cậy dưới đồng thời chưa được đánh giá; hiệu năng mới có một mẫu 0,4 giây, chưa đủ kết luận theo P95; kiểm tra quyền truy cập chéo đã FAIL vì B nhận được metadata đăng ký của A. Cần xử lý defect phân quyền và chạy lại ma trận quyền trước khi xem xét phát hành.”

## 14. Checklist thiết kế scenario đa đặc tính

### Mục tiêu và rủi ro

- [ ] Scenario gắn với một hành trình hoặc mục tiêu nghiệp vụ rõ?
- [ ] Asset, actor, resource, phụ thuộc và rủi ro đã được xác định?
- [ ] Đặc tính được chọn vì có liên quan thực sự, không phải để đủ danh sách?
- [ ] Những đặc tính bắt buộc có gate riêng?

### Condition và oracle

- [ ] Mỗi đặc tính có test condition riêng?
- [ ] Expected, ngưỡng, đơn vị và nguồn oracle rõ?
- [ ] Oracle đủ độc lập với logic đang kiểm tra?
- [ ] Observation, evidence và verdict được phân biệt?
- [ ] Có quy tắc cho BLOCKED, INCONCLUSIVE và NOT RUN?

### Dữ liệu, công cụ và môi trường

- [ ] Fixture bao phủ role, trạng thái, biên và dữ liệu cần thiết?
- [ ] Môi trường/thiết bị/tải đại diện cho mục tiêu?
- [ ] Công cụ không gây overhead hoặc side effect làm nhiễu phép đo?
- [ ] Có run ID, build, cấu hình, timestamp và cleanup?
- [ ] Dữ liệu nhạy cảm được bảo vệ và phạm vi kiểm thử được phép?

### Thực thi và kết luận

- [ ] Evidence được lưu và liên kết đúng condition?
- [ ] Verdict được đánh giá riêng theo từng đặc tính?
- [ ] Một lần chạy có bị diễn giải quá mức so với cỡ mẫu/phạm vi?
- [ ] Coverage gap và giới hạn được ghi rõ?
- [ ] Có test chuyên biệt bổ sung cho hiệu năng, bảo mật, tương thích hoặc usability khi cần?
- [ ] Defect và rủi ro còn lại có owner và hành động tiếp theo?

**Ghi nhớ:** một kịch bản có thể tạo bằng chứng cho nhiều đặc tính chất lượng vì cùng một hành trình có nhiều yêu cầu và rủi ro. Để kết luận đáng tin, hãy **tách condition, oracle, observation và verdict theo từng đặc tính**, giữ truy vết tới build/môi trường và đánh giá độ mạnh của evidence. Tái sử dụng hành trình giúp tiết kiệm công sức; nó không biến một lần chạy thành bằng chứng toàn diện. Khi một đặc tính cần tải, mẫu, người tham gia hoặc môi trường riêng, hãy bổ sung test chuyên biệt và công bố rõ giới hạn trước khi ra quyết định.
