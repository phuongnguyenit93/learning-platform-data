# Kiểm thử tĩnh và kiểm thử động: khác nhau ở việc thực thi đối tượng

## 1. Hai cách tìm vấn đề trong cùng một sản phẩm

Một nhóm phát triển dịch vụ đặt phòng họp. Trước khi chạy ứng dụng, tester đọc yêu cầu và phát hiện câu “không được đặt trùng phòng” chưa nói rõ hai lịch chạm đúng biên có được xem là trùng hay không. Reviewer xem code và nhận ra phép kiểm tra khoảng thời gian dùng dấu so sánh có thể từ chối cả hai lịch liên tiếp. Sau khi ứng dụng chạy, một bài test gửi hai request gần đồng thời và phát hiện cả hai đều được xác nhận cho cùng một phòng.

Ba hoạt động trên đều giúp tìm vấn đề, nhưng chúng không giống nhau:

- **Kiểm thử tĩnh (static testing):** đánh giá một hiện vật mà không thực thi chính đối tượng kiểm thử. Ví dụ: review yêu cầu, kiểm tra mô hình, review code, phân tích tĩnh mã nguồn.
- **Kiểm thử động (dynamic testing):** thực thi đối tượng kiểm thử với dữ liệu và điều kiện cụ thể, sau đó so sánh hành vi thực tế với kết quả kỳ vọng. Ví dụ: chạy unit test, gọi API, kiểm thử giao diện, kiểm thử tải.

Sự khác biệt cốt lõi là **đối tượng kiểm thử có được thực thi hay không**. Kiểm thử tĩnh không đồng nghĩa chỉ đọc tài liệu bằng tay; kiểm thử động cũng không đồng nghĩa chỉ kiểm thử tự động. Cả hai có thể sử dụng con người và công cụ, và thường bổ sung cho nhau.

Trong chương **Kiểm thử tĩnh và động** thuộc module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp bạn lựa chọn và phối hợp hai cách tiếp cận để phát hiện defect sớm, kiểm tra hành vi thực thi và đánh giá rủi ro có căn cứ.

Sau bài học, bạn có thể:

1. Phân biệt kiểm thử tĩnh, phân tích tĩnh và kiểm thử động dựa trên việc thực thi đối tượng.
2. Nhận diện hiện vật phù hợp cho review và phân tích tĩnh: yêu cầu, thiết kế, mô hình, code, cấu hình và tài liệu.
3. Mô tả các hình thức review, vai trò tham gia và các bước thực hiện một cuộc review có ích.
4. Hiểu cách công cụ phân tích tĩnh tìm dấu hiệu bất thường và vì sao kết quả cần được đánh giá.
5. Thiết kế kiểm thử động với dữ liệu, môi trường, oracle, thao tác và điểm quan sát phù hợp.
6. Kết hợp kiểm thử tĩnh và động theo vòng đời phát triển và theo rủi ro.
7. Báo cáo đúng loại phát hiện, giới hạn bằng chứng và hành động tiếp theo.

**Tình huống xuyên suốt (giả định học tập):** dịch vụ đặt phòng họp có giao diện web, API và cơ sở dữ liệu. Các quy tắc, mã và ngưỡng trong bài là ví dụ để học, không phải quy định của một hệ thống thực tế.

## 2. Khái niệm nền tảng và ranh giới của hai cách tiếp cận

### 2.1. Kiểm thử tĩnh: đánh giá hiện vật mà không thực thi đối tượng

Kiểm thử tĩnh xem xét các hiện vật phát triển để phát hiện thiếu sót, mâu thuẫn hoặc dấu hiệu defect. Hiện vật có thể là:

- Yêu cầu nghiệp vụ, user story và acceptance criteria.
- API contract, schema, mô hình dữ liệu và mô hình trạng thái.
- Kiến trúc, sơ đồ luồng, thiết kế UI và tài liệu tích hợp.
- Mã nguồn, script triển khai, cấu hình và hạ tầng dưới dạng mã.
- Test case, test procedure, test data và tài liệu vận hành.

Ví dụ, đọc yêu cầu “hủy lịch trước giờ họp” và phát hiện không có mốc thời gian cụ thể là một hoạt động kiểm thử tĩnh. Reviewer không cần chạy ứng dụng để nhận ra yêu cầu chưa đủ rõ để xác định expected.

### 2.2. Kiểm thử động: thực thi đối tượng và quan sát hành vi

Kiểm thử động cần chạy phần mềm hoặc thành phần được kiểm tra trong một môi trường xác định. Người kiểm thử chuẩn bị:

- Build hoặc phiên bản cần kiểm tra.
- Dữ liệu và trạng thái ban đầu.
- Tài khoản, quyền và cấu hình.
- Các bước hoặc workload thực thi.
- Oracle để xác định kết quả mong đợi.
- Điểm quan sát như response, giao diện, log, dữ liệu lưu hoặc metric.

Ví dụ, gửi hai request đặt cùng phòng cùng giờ rồi truy vấn trạng thái booking cuối là kiểm thử động. Nó kiểm tra cách hệ thống thực sự xử lý request trong điều kiện cạnh tranh.

### 2.3. Bảng so sánh

| Góc nhìn | Kiểm thử tĩnh | Kiểm thử động |
| --- | --- | --- |
| **Đối tượng được đánh giá** | Hiện vật phát triển: yêu cầu, mô hình, code, cấu hình, test | Phần mềm hoặc thành phần đang thực thi |
| **Có thực thi đối tượng không?** | Không | Có |
| **Thời điểm** | Có thể bắt đầu từ rất sớm, trước khi code chạy được | Khi có thành phần thực thi hoặc môi trường mô phỏng phù hợp |
| **Cách phát hiện** | Review, phân tích quy tắc, kiểm tra cấu trúc và dấu hiệu bất thường | Chạy với dữ liệu/điều kiện, quan sát actual so với expected |
| **Loại vấn đề thường thấy** | Mơ hồ, thiếu yêu cầu, mâu thuẫn, vi phạm quy ước, đường đi nguy hiểm | Sai kết quả, sai trạng thái, lỗi tích hợp, timeout, race condition |
| **Bằng chứng** | Comment review, finding phân tích, báo cáo công cụ, quyết định sửa | Request/response, log, assertion, screenshot, trace, metric |
| **Giới hạn chính** | Không quan sát trực tiếp hành vi runtime | Chỉ kiểm tra những điều kiện đã thực thi; cần môi trường và dữ liệu |
| **Ví dụ** | Review điều kiện overlap trong code | Chạy test hai lịch chồng lấn |

### 2.4. Phân tích tĩnh là một kỹ thuật trong hoạt động kiểm thử tĩnh

**Static analysis (phân tích tĩnh)** dùng công cụ hoặc phương pháp có hệ thống để kiểm tra hiện vật mà không chạy chương trình theo luồng thực thi cần đánh giá. Công cụ có thể đọc mã nguồn, bytecode, cấu hình hoặc mô hình để tìm:

- Biến chưa được sử dụng hoặc nhánh không thể tới.
- Kiểu dữ liệu không phù hợp, giá trị có thể null.
- Rủi ro injection, xử lý bí mật không an toàn hoặc cấu hình yếu.
- Vòng lặp, độ phức tạp hoặc cấu trúc dễ gây lỗi.
- Vi phạm coding standard hoặc quy tắc kiến trúc.
- Cấu hình hạ tầng có quyền truy cập rộng hơn dự kiến.

Công cụ phân tích tĩnh vẫn cần được chạy như một chương trình, nhưng **đối tượng đang được kiểm tra không được thực thi**. Đừng nhầm “máy chạy công cụ” với “phần mềm mục tiêu được chạy”.

### 2.5. Review thủ công cũng là kiểm thử tĩnh

Con người có thể phát hiện vấn đề mà công cụ khó hiểu, chẳng hạn:

- Hai yêu cầu mô tả cùng quy tắc nhưng dùng từ khác nhau.
- Acceptance criteria bỏ sót vai trò người dùng.
- Mô hình trạng thái không có đường phục hồi sau timeout.
- Nội dung thông báo có thể khiến người dùng hiểu sai trạng thái giao dịch.
- Test case kiểm tra đúng code nhưng oracle lấy từ cùng một giả định sai.

Một review tốt cần mục tiêu, người tham gia phù hợp và cách ghi nhận phát hiện. “Đọc lướt rồi nói ổn” không phải quy trình review đáng tin cậy.

## 3. Kiểm thử tĩnh bắt đầu từ yêu cầu và thiết kế

### 3.1. Review yêu cầu trước khi triển khai

Giả sử yêu cầu viết:

> Hệ thống không cho phép đặt trùng phòng và người dùng có thể hủy lịch trước buổi họp.

Một review có thể đặt các câu hỏi:

- “Trùng” có nghĩa là cùng start/end hay mọi khoảng thời gian chồng lấn?
- Hai lịch A 09:00–10:00 và B 10:00–11:00 có hợp lệ không?
- Quy tắc áp dụng cho cùng phòng, cùng địa điểm hay mọi phòng?
- Ai được hủy: owner, admin hay người điều phối?
- Hủy trước bao lâu? Đúng tại mốc có được phép không?
- Nếu hai người gửi request cùng lúc, quy tắc nào có ưu tiên?
- Nếu API timeout nhưng server đã ghi lịch, retry phải xử lý ra sao?

Các câu hỏi giúp biến yêu cầu mơ hồ thành vấn đề cụ thể trước khi nó trở thành code và test khó hiểu.

### 3.2. Review acceptance criteria

Tiêu chí chấp nhận nên mô tả hành vi có thể quan sát. Ví dụ:

- **AC-01:** Với phòng chỉ có một suất tại một thời điểm, không có hai booking Confirmed chồng lấn.
- **AC-02:** Hai khoảng thời gian dạng [start, end) chạm nhau ở điểm cuối/đầu không bị coi là chồng lấn.
- **AC-03:** Chỉ owner hoặc role được ủy quyền mới có thể hủy booking.
- **AC-04:** Khi yêu cầu đặt bị từ chối, giao diện không hiển thị trạng thái Confirmed.

Review có thể tìm ra rằng AC-02 thiếu quy ước về múi giờ hoặc AC-03 chưa định nghĩa role ủy quyền. Những thiếu sót này nên được làm rõ với owner thay vì tester tự đặt expected.

### 3.3. Review mô hình và thiết kế

Một mô hình trạng thái đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: Đặt hợp lệ
    Draft --> Draft: Không còn chỗ / dữ liệu sai
    Confirmed --> Cancelled: Owner hủy đúng điều kiện
    Confirmed --> Confirmed: Hủy sai quyền hoặc quá hạn
    Cancelled --> Cancelled: Yêu cầu xem lại
~~~

Reviewer có thể hỏi:

- Trạng thái Draft có tồn tại trong database hay chỉ ở UI?
- Điều kiện chuyển Confirmed có được kiểm tra nguyên tử không?
- Request retry có thể tạo thêm booking không?
- Khi queue lỗi, trạng thái nào được lưu?
- Có đường chuyển tiếp nào không có người chịu trách nhiệm xử lý?
- Hành vi của UI có nhất quán với trạng thái server không?

Mô hình là hiện vật được review. Nếu mô hình chưa được phê duyệt hoặc mâu thuẫn với yêu cầu, cần ghi nhận và làm rõ.

## 4. Các hình thức review phổ biến

### 4.1. Review không chính thức (informal review)

Đây là hình thức trao đổi nhanh giữa tác giả và một hoặc vài người có kiến thức phù hợp. Ví dụ developer nhờ đồng nghiệp xem một đoạn code hoặc tester nhờ product owner kiểm tra acceptance criteria.

**Ưu điểm:** ít thủ tục, phản hồi nhanh, dễ áp dụng thường xuyên.

**Giới hạn:** chất lượng phụ thuộc người review, có thể thiếu hồ sơ và dễ bỏ sót nếu không có mục tiêu rõ.

Dù informal, vẫn nên nói rõ hiện vật, câu hỏi cần review và ghi lại phát hiện quan trọng.

### 4.2. Walkthrough

Trong walkthrough, **tác giả dẫn người tham gia đi qua hiện vật** theo một kịch bản hoặc trình tự, giải thích ý tưởng và nhận phản hồi.

Ví dụ tác giả trình bày luồng retry đặt phòng:

1. Client gửi request với idempotency key.
2. API xác thực và kiểm tra request.
3. Service ghi nhận yêu cầu.
4. Worker xử lý và cập nhật trạng thái.
5. Client truy vấn kết quả.

Người tham gia có thể hỏi điều gì xảy ra khi client mất mạng sau bước 3 hoặc worker xử lý hai lần.

Walkthrough phù hợp để chia sẻ hiểu biết, tìm thiếu sót và thu thập ý kiến. Nó không nhất thiết có tính độc lập hoặc mức nghiêm ngặt như inspection.

### 4.3. Technical review

Technical review tập trung đánh giá hiện vật theo tiêu chí kỹ thuật và thường có người review có chuyên môn phù hợp. Mục tiêu có thể là:

- Đánh giá giải pháp có đáp ứng yêu cầu và kiến trúc không.
- Tìm lỗi thiết kế, rủi ro tích hợp và điểm khó bảo trì.
- Xem xét các trade-off và giả định.
- Đưa ra khuyến nghị hoặc quyết định kỹ thuật theo thẩm quyền.

Ví dụ kiến trúc sư và developer review chiến lược transaction/locking cho việc đặt phòng đồng thời.

### 4.4. Inspection

Inspection là hình thức review **có cấu trúc và quy trình rõ**, thường có vai trò được phân công, tiêu chí vào/ra và ghi nhận finding. Mục tiêu là phát hiện defect có hệ thống, không chỉ thảo luận ý kiến.

Một inspection có thể có:

- Moderator/leader điều phối.
- Author giải thích hiện vật nhưng không áp đặt kết luận.
- Reviewer kiểm tra theo vai trò hoặc checklist.
- Recorder ghi nhận finding.
- Quy tắc chuẩn bị, họp review, sửa và follow-up.

Inspection thường tốn công hơn, nên phù hợp với hiện vật hoặc rủi ro quan trọng, nơi chi phí bỏ sót cao.

### 4.5. So sánh hình thức review

| Hình thức | Mục tiêu nổi bật | Mức cấu trúc | Tình huống phù hợp |
| --- | --- | --- | --- |
| Informal review | Phản hồi nhanh, chia sẻ hiểu biết | Thấp | Review thay đổi nhỏ, hỏi ý kiến |
| Walkthrough | Tác giả dẫn giải và thu phản hồi | Trung bình | Luồng nghiệp vụ, thiết kế, tài liệu mới |
| Technical review | Đánh giá kỹ thuật và trade-off | Trung bình đến cao | Kiến trúc, API, thiết kế quan trọng |
| Inspection | Tìm defect có hệ thống theo quy trình | Cao | Yêu cầu quan trọng, code nhạy cảm, tiêu chuẩn cần tuân thủ |

Tên gọi và quy trình có thể khác nhau giữa tổ chức. Điều cần thiết là mọi người hiểu **mục tiêu, vai trò và cách xử lý finding** của hình thức đang dùng.

## 5. Quy trình review có cấu trúc

### 5.1. Các hoạt động chính

Một quy trình review điển hình có thể gồm:

1. **Planning:** xác định mục tiêu, phạm vi, hiện vật, người tham gia, thời gian và tiêu chí.
2. **Kick-off:** giải thích bối cảnh, phiên bản, cách review và quy tắc ghi nhận.
3. **Individual preparation:** mỗi reviewer đọc hiện vật, đối chiếu checklist và ghi finding độc lập.
4. **Review meeting:** phân loại, làm rõ và thống nhất finding; tránh biến buổi họp thành tranh luận cá nhân.
5. **Rework:** author sửa các vấn đề đã được chấp nhận hoặc phản hồi quyết định.
6. **Follow-up:** moderator/owner kiểm tra việc xử lý, xác nhận điều kiện kết thúc và lưu kết quả.

Không phải review nào cũng cần họp. Với pull request nhỏ, review có thể diễn ra bất đồng bộ; với inspection quan trọng, quy trình thường được kiểm soát chặt hơn.

### 5.2. Vai trò trong review

| Vai trò | Trách nhiệm |
| --- | --- |
| **Author** | Tạo hiện vật, giải thích bối cảnh, xử lý finding |
| **Moderator / review leader** | Chuẩn bị và điều phối, giữ review đúng mục tiêu |
| **Reviewer** | Kiểm tra độc lập theo chuyên môn và tiêu chí |
| **Recorder / scribe** | Ghi finding, câu hỏi, quyết định và trạng thái |
| **Manager / owner** | Bảo đảm nguồn lực, phạm vi và xử lý vấn đề vượt thẩm quyền |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng cần tránh xung đột khiến review mất tính khách quan. Với hiện vật rủi ro cao, có reviewer độc lập giúp phát hiện giả định mà tác giả đã quen nên không còn nhìn thấy.

### 5.3. Checklist review ví dụ cho yêu cầu đặt phòng

- Từ ngữ “trùng”, “đã đặt”, “hủy”, “còn chỗ” có định nghĩa không?
- Có quy tắc biên thời gian, timezone và daylight saving nếu áp dụng không?
- Có mô tả vai trò, quyền và owner không?
- Có xử lý retry, timeout, request đồng thời và lỗi dịch vụ phụ thuộc không?
- Expected có quan sát được ở API, UI hoặc dữ liệu không?
- Tiêu chí hiệu năng có tải, percentile, thời lượng và môi trường không?
- Các yêu cầu có mâu thuẫn hoặc trùng lặp không?
- Có requirement ID, owner và phiên bản hiệu lực không?

Checklist nên hỗ trợ tư duy, không thay thế hiểu biết nghiệp vụ. Nếu một câu hỏi không áp dụng, ghi lý do thay vì đánh dấu đạt một cách máy móc.

## 6. Phân tích tĩnh bằng công cụ

### 6.1. Công cụ phân tích tĩnh có thể phát hiện gì?

Tùy ngôn ngữ và cấu hình, công cụ có thể kiểm tra:

- **Syntax và type:** lỗi cú pháp, kiểu dữ liệu không tương thích.
- **Nullability:** biến hoặc tham chiếu có khả năng null.
- **Control flow:** nhánh không thể tới, điều kiện dư thừa.
- **Data flow:** dữ liệu không đáng tin đi tới nơi nhạy cảm.
- **Security patterns:** một số kiểu injection, hard-coded secret, cấu hình yếu.
- **Code quality:** độ phức tạp, duplicate code, vi phạm quy ước.
- **Dependency/configuration:** phiên bản thư viện có cảnh báo hoặc cấu hình có rủi ro.

Ví dụ công cụ có thể cảnh báo dữ liệu request được nối trực tiếp vào câu SQL, hoặc nhánh xử lý lỗi không bao giờ được gọi.

### 6.2. Static analysis không chứng minh chương trình đúng

Kết quả công cụ cần được đánh giá:

- **False positive:** cảnh báo nhưng không có defect trong bối cảnh thực tế.
- **False negative:** defect tồn tại nhưng công cụ không phát hiện.
- **Finding cần ngữ cảnh:** công cụ thấy pattern nguy hiểm nhưng mức ảnh hưởng phụ thuộc dữ liệu và đường đi.
- **Rule/configuration gap:** công cụ không bật rule cần thiết hoặc không hiểu framework tùy chỉnh.
- **Suppression không hợp lý:** cảnh báo bị tắt mà không có lý do và owner.

Một finding nên có vị trí, rule, mức độ, đường dữ liệu nếu có, cách tái kiểm tra và quyết định xử lý. Đừng coi số lượng cảnh báo là số defect chính xác.

### 6.3. Ví dụ code và review tĩnh

Giả sử API nhận thời gian bắt đầu và kết thúc:

~~~python
def is_valid_booking(start_at, end_at):
    if end_at >= start_at:
        return True
    return False
~~~

Review tĩnh có thể hỏi:

- Có cho phép start_at bằng end_at không?
- Đối tượng datetime có cùng timezone/offset không?
- Thời lượng tối thiểu và tối đa nằm ở đâu?
- Dữ liệu có thể null hoặc không parse được không?
- Có kiểm tra khung giờ vận hành không?
- Có xử lý khoảng thời gian chồng lấn với booking hiện tại không?

Đoạn code trên không nhất thiết sai theo mọi đặc tả, nhưng **chưa thể hiện đủ quy tắc** nếu yêu cầu còn các điều kiện khác. Reviewer cần đối chiếu căn cứ thay vì đoán.

### 6.4. Ví dụ phân tích tĩnh phát hiện vấn đề bảo mật

~~~python
def find_booking(cursor, booking_id):
    query = "SELECT * FROM bookings WHERE id = '" + booking_id + "'"
    cursor.execute(query)
    return cursor.fetchone()
~~~

Cách nối chuỗi trực tiếp từ dữ liệu đầu vào vào SQL là một dấu hiệu rủi ro injection. Review hoặc static analysis có thể cảnh báo mà không cần chạy request độc hại.

Một hướng triển khai an toàn hơn là dùng parameterized query:

~~~python
def find_booking(cursor, booking_id):
    cursor.execute(
        "SELECT * FROM bookings WHERE id = ?",
        (booking_id,),
    )
    return cursor.fetchone()
~~~

Cú pháp placeholder tùy driver cơ sở dữ liệu. Đây là ví dụ minh họa; dự án cần theo API chính thức của thư viện đang dùng và vẫn phải có kiểm thử động về phân quyền, dữ liệu và hành vi thực tế.

## 7. Kiểm thử động: thực thi để kiểm tra hành vi

### 7.1. Các thành phần của một phép kiểm thử động

Một test case động cần xác định:

- **Test object:** ứng dụng, component, API hoặc luồng được chạy.
- **Test basis/oracle:** yêu cầu và quy tắc dùng để xác định expected.
- **Preconditions:** trạng thái ban đầu, quyền và dữ liệu.
- **Test data:** giá trị đầu vào, dữ liệu liên quan và biến thể.
- **Environment:** build, cấu hình, browser, DB và dịch vụ phụ thuộc.
- **Steps/workload:** thao tác hoặc tải thực thi.
- **Expected result:** kết quả và side effect được chấp nhận.
- **Actual/evidence:** response, UI, log, dữ liệu cuối, metric.

Nếu thiếu oracle hoặc precondition, test có thể chạy nhưng không tạo ra kết luận đáng tin cậy.

### 7.2. Ví dụ test case động: đặt phòng chồng lấn

**TC-BOOK-OVERLAP-01 — Không xác nhận lịch chồng lấn cùng phòng**

- **Test basis:** yêu cầu giả định: không có hai booking Confirmed chồng lấn cho cùng phòng.
- **Precondition:** ROOM-A có booking Confirmed từ 09:00 đến 10:00; tài khoản B có quyền đặt phòng.
- **Input:** yêu cầu đặt ROOM-A từ 09:30 đến 10:30 cùng ngày, timezone đã chốt.
- **Steps:** đăng nhập B → gửi yêu cầu đặt → ghi response → truy vấn trạng thái cuối.
- **Expected:** request bị từ chối theo contract; không có booking Confirmed mới chồng lấn.
- **Actual:** ghi sau khi thực thi.
- **Evidence:** request ID, response, timestamp, booking records và build.
- **Cleanup:** dữ liệu test được xóa/đánh dấu theo quy trình được phép.

Test này cần thực thi hệ thống để xác minh hành vi. Review yêu cầu hoặc code không thể thay thế hoàn toàn việc kiểm tra kết quả trong môi trường chạy.

### 7.3. Dynamic testing không chỉ là end-to-end

Kiểm thử động có thể diễn ra ở nhiều cấp:

| Cấp độ | Đối tượng chạy | Ví dụ |
| --- | --- | --- |
| **Unit/component** | Hàm hoặc component nhỏ | Kiểm tra hàm xác định hai khoảng thời gian chồng lấn |
| **Integration** | Hai hay nhiều thành phần kết hợp | Booking service ghi DB và phát event |
| **System** | Hệ thống hoàn chỉnh | Người dùng tìm, đặt và xem booking |
| **Acceptance** | Sản phẩm trong kịch bản nghiệp vụ/người dùng | Nhân viên hoàn thành quy trình đặt phòng |
| **Performance** | Hệ thống dưới workload | Đo p95 API tìm phòng ở tải tham chiếu |
| **Security dynamic tests** | Ứng dụng đang chạy trong phạm vi được phép | Thử quyền truy cập API theo role |
| **Recovery/resilience** | Hệ thống khi thành phần gặp lỗi | Dừng instance trong môi trường test và đo phục hồi |

Các cấp độ này mô tả phạm vi tích hợp hoặc mục đích kiểm tra; tất cả đều có thể là kiểm thử động vì đối tượng được thực thi.

## 8. Static và dynamic bổ sung cho nhau như thế nào?

### 8.1. Cùng một rủi ro, hai loại bằng chứng

Rủi ro: hai người cùng đặt một phòng ở cùng thời điểm.

**Kiểm thử tĩnh có thể:**

- Review yêu cầu để xác định “chồng lấn” và quy tắc khoảng thời gian.
- Review thiết kế transaction, lock hoặc unique/exclusion constraint.
- Review code để tìm khoảng cách giữa bước kiểm tra chỗ trống và bước ghi booking.
- Phân tích đường xử lý retry và trạng thái lỗi.

**Kiểm thử động có thể:**

- Chạy hai request gần đồng thời.
- Thử retry sau timeout.
- Kiểm tra response của từng request.
- Đọc trạng thái booking cuối và xác nhận không có hai lịch Confirmed.
- Lặp lại trên cấu hình và tải đại diện.

Kiểm thử tĩnh giúp tìm **điểm yếu tiềm ẩn trong hiện vật**; kiểm thử động cho thấy **hành vi thực tế trong điều kiện đã tạo**.

### 8.2. Ma trận lựa chọn

| Câu hỏi/rủi ro | Kiểm thử tĩnh | Kiểm thử động |
| --- | --- | --- |
| Yêu cầu có mơ hồ? | Review wording, biên và ngoại lệ | Chạy thử để phát hiện hành vi chưa được đặc tả, sau khi có oracle |
| Logic có thể sai? | Review code, control/data flow, static analysis | Unit test với dữ liệu biên |
| API có tuân thủ contract? | Review schema và contract | Gửi request hợp lệ/không hợp lệ, kiểm tra response |
| Quyền có đúng? | Review role model, route và policy | Gọi API bằng các role khác nhau, kiểm tra side effect |
| Có lỗi đồng thời? | Review transaction và concurrency design | Gửi request đồng thời và kiểm tra dữ liệu cuối |
| Hiệu năng có đạt? | Review kiến trúc và điểm nghẽn tiềm năng | Load/soak/stress test và đo metric |
| UI dễ hiểu? | Review nội dung, luồng và prototype | Quan sát người dùng thực hiện tác vụ |

### 8.3. Sơ đồ phối hợp trong vòng đời phát triển

~~~mermaid
flowchart TD
    A["Nhu cầu / yêu cầu"] --> B["Review yêu cầu và acceptance criteria"]
    B --> C["Thiết kế / mô hình / API contract"]
    C --> D["Review thiết kế và phân tích tĩnh"]
    D --> E["Viết mã và cấu hình"]
    E --> F["Review code và static analysis"]
    F --> G["Unit / integration / system test"]
    G --> H["Kiểm thử acceptance, hiệu năng, bảo mật theo rủi ro"]
    H --> I["Tổng hợp bằng chứng và rủi ro còn lại"]
    I --> J["Quyết định / phản hồi / cải tiến"]
~~~

Static và dynamic không nhất thiết diễn ra thành hai giai đoạn tách biệt. Review yêu cầu có thể tiếp tục khi test động phát hiện một hành vi chưa được đặc tả; phân tích tĩnh có thể chạy trong CI mỗi lần thay đổi code; test động cũng có thể chạy song song theo pipeline.

## 9. Phát hiện nào nên được ghi nhận và xử lý ra sao?

### 9.1. Phát hiện từ kiểm thử tĩnh

Một finding từ review hoặc static analysis có thể là:

- **Defect đã xác định:** ví dụ yêu cầu mâu thuẫn với chính sách đã phê duyệt.
- **Potential defect:** code có pattern nguy hiểm, cần kiểm tra ngữ cảnh.
- **Question/clarification:** chưa đủ căn cứ để kết luận, cần owner làm rõ.
- **Improvement suggestion:** đề xuất nâng chất lượng, không nhất thiết là lỗi.
- **False positive:** cảnh báo không áp dụng trong ngữ cảnh đã xác minh.

Nên ghi finding với hiện vật, vị trí/ID, căn cứ, mô tả, ảnh hưởng, bằng chứng và người xử lý. Không biến mọi cảnh báo của công cụ thành bug severity cao.

### 9.2. Phát hiện từ kiểm thử động

Một failure động cần ghi:

- Build và môi trường.
- Test ID, test basis và phiên bản oracle.
- Preconditions, dữ liệu và steps.
- Expected/actual.
- Request ID, timestamp, log, screenshot hoặc trạng thái cuối.
- Tần suất tái hiện và điều kiện đối chứng.
- Severity/priority đề xuất và ảnh hưởng.

Nếu actual khác expected nhưng test dùng sai dữ liệu hoặc môi trường, trước hết sửa điều kiện test và ghi issue phù hợp; không quy kết ngay cho sản phẩm.

### 9.3. Một vấn đề có thể bắt đầu từ static rồi được xác nhận dynamic

Ví dụ reviewer thấy code so sánh khoảng thời gian bằng điều kiện không xử lý đúng trường hợp chạm biên. Nhóm có thể:

1. Ghi finding review và liên kết yêu cầu/model.
2. Tạo test case cho hai lịch liên tiếp và hai lịch chồng lấn.
3. Chạy test trên implementation hiện tại.
4. Nếu actual lệch expected, mở defect với bằng chứng runtime.
5. Sau sửa, chạy retest và regression.
6. Cập nhật review finding và test result.

Không bắt buộc mọi finding tĩnh phải có failure động mới được xử lý. Nếu yêu cầu hoặc code rõ ràng vi phạm một quy tắc bắt buộc, nhóm có thể sửa trước khi runtime failure xảy ra.

## 10. Chọn thời điểm và mức độ kiểm tra theo rủi ro

### 10.1. Kiểm tra càng sớm, chi phí sửa thường càng thấp

Một lỗi trong yêu cầu có thể lan qua thiết kế, code, test case, tài liệu và đào tạo. Nếu phát hiện khi review yêu cầu, nhóm thường chỉ cần làm rõ và cập nhật hiện vật. Nếu phát hiện sau phát hành, có thể phải sửa code, dữ liệu, hỗ trợ người dùng và xử lý tác động vận hành.

Điều này không có nghĩa mọi lỗi tĩnh luôn rẻ hơn lỗi động; chi phí còn phụ thuộc phạm vi và thời điểm. Tuy vậy, **tìm thiếu sót sớm giúp tránh xây dựng trên giả định sai**.

### 10.2. Ưu tiên static hay dynamic?

| Rủi ro/điều kiện | Hoạt động nên ưu tiên |
| --- | --- |
| Yêu cầu mơ hồ, mâu thuẫn | Review yêu cầu, workshop với owner |
| Thuật toán phức tạp hoặc code nhạy cảm | Review thiết kế/code và static analysis, sau đó unit test |
| Tích hợp nhiều dịch vụ | Review contract/architecture và integration test |
| Race condition hoặc timeout | Review thiết kế đồng thời và dynamic test có điều phối |
| Bảo mật và phân quyền | Review threat model/policy, static analysis và dynamic authorization test |
| Hiệu năng dưới tải | Review kiến trúc, capacity assumptions và load test |
| Khả năng sử dụng | Review prototype/content và usability test với người dùng phù hợp |
| Môi trường triển khai | Review IaC/configuration và dynamic deployment/health checks |

Không nên chọn một phương pháp chỉ vì công cụ đã có sẵn. Hãy hỏi **loại bằng chứng nào trả lời được claim và giảm rủi ro cụ thể**.

### 10.3. Risk-based combination

Với rủi ro cao, nên dùng nhiều lớp bằng chứng độc lập khi phù hợp:

- Review yêu cầu và thiết kế để tìm giả định thiếu.
- Static analysis để tìm pattern có khả năng gây lỗi.
- Unit test để kiểm tra logic nhỏ và biên.
- Integration/system test để kiểm tra hành vi trong môi trường.
- Monitoring hoặc diễn tập phục hồi để xem hệ thống khi vận hành.

Không phải cứ nhiều lớp là bảo đảm tuyệt đối. Các lớp có thể cùng dựa trên một oracle sai hoặc cùng bỏ qua một điều kiện. Cần đánh giá **tính độc lập và chất lượng của bằng chứng**.

## 11. Tổ chức công việc và lưu kết quả

### 11.1. Kế hoạch kiểm thử nên ghi cả hoạt động tĩnh và động

| Trường | Ví dụ |
| --- | --- |
| Requirement / Risk ID | BR-03: không đặt lịch chồng lấn |
| Static activity | Review định nghĩa overlap và transaction design |
| Static owner | Developer, architect, QA reviewer |
| Static exit/evidence | Finding được ghi, câu hỏi được chốt, design được cập nhật |
| Dynamic activity | Unit overlap, integration concurrency, system booking flow |
| Dynamic owner | QA/test engineer và developer hỗ trợ |
| Environment/data | Staging test, hai tài khoản, phòng có một suất |
| Expected evidence | Review record, test report, request/response, trạng thái DB |
| Residual risk | Chưa kiểm tra tải production hoặc failover nếu nằm ngoài phạm vi |

### 11.2. Review finding record

~~~text
Finding ID:
Artifact / version / location:
Review type:
Reviewer / date:
Basis / requirement:
Description:
Evidence or example:
Potential impact:
Classification (defect / question / improvement / false positive):
Owner:
Action / due date:
Resolution / follow-up:
~~~

### 11.3. Dynamic test record

~~~text
Test ID:
Requirement / risk / oracle:
Test object:
Build / environment / configuration:
Preconditions:
Test data:
Steps / workload:
Expected result:
Actual result:
Status (Pass / Fail / Blocked / Not Run):
Evidence (logs, request ID, screenshot, metrics):
Limitations:
Defect / follow-up:
~~~

### 11.4. Chỉ số cần theo dõi

Với hoạt động tĩnh, có thể theo dõi:

- Số finding theo loại và mức ảnh hưởng.
- Tỷ lệ finding được xử lý hoặc còn mở.
- Thời gian từ review đến resolution.
- Tỷ lệ finding bị mở lại hoặc xác định false positive.
- Các loại hiện vật và yêu cầu đã được review.

Với hoạt động động, có thể theo dõi:

- Test Pass/Fail/Blocked/Not Run theo build.
- Coverage theo yêu cầu, rủi ro, trạng thái và môi trường.
- Defect leakage, retest và regression.
- Flaky test rate và thời gian chạy.
- Kết quả metric hiệu năng, bảo mật và độ tin cậy.

Không dùng số finding thấp để kết luận review tốt; có thể nhóm chưa review đủ hoặc reviewer chưa có chuyên môn. Cũng không dùng số failure cao để đánh giá tester kém; bộ test có thể đang tìm được vấn đề quan trọng trước phát hành.

## 12. Những giới hạn cần hiểu rõ

### 12.1. Kiểm thử tĩnh không quan sát trực tiếp runtime

Review và static analysis có thể tìm ra nhiều vấn đề trước khi chạy, nhưng thường không chứng minh được:

- Hành vi thật khi nhiều request đến đồng thời.
- Timing, latency, throughput và resource usage.
- Tương tác thực giữa dịch vụ, DB và network.
- Hành vi UI trên thiết bị và trình duyệt thực.
- Cách hệ thống phục hồi sau sự cố runtime.

Một thiết kế transaction trông hợp lý vẫn có thể có lỗi khi triển khai hoặc cấu hình.

### 12.2. Kiểm thử động không thay thế review

Dynamic test chỉ kiểm tra điều kiện đã chạy. Nó có thể bỏ qua:

- Yêu cầu thiếu hoặc mâu thuẫn chưa được biến thành test.
- Nhánh hiếm chưa kích hoạt.
- Mã nguy hiểm nhưng chưa tạo failure trong dataset.
- Lỗi tài liệu hoặc hợp đồng khiến các nhóm hiểu sai.
- Vấn đề maintainability có thể làm thay đổi sau này khó khăn.

Nhiều test Pass không chứng minh không có defect. Review tĩnh giúp tìm các khoảng trống mà bộ test động chưa bao phủ.

### 12.3. Không phải mọi finding đều có cùng mức chắc chắn

- Review finding có thể là dấu hiệu cần xác minh thêm.
- Static analysis có thể tạo false positive hoặc bỏ sót.
- Dynamic failure cần kiểm tra oracle và điều kiện chạy.
- Một test Pass chỉ hỗ trợ kết luận trong phạm vi test.
- Một defect có thể tồn tại mà chưa tạo failure.

Báo cáo phải thể hiện đúng trạng thái: **đã xác nhận**, **nghi ngờ**, **cần làm rõ**, hoặc **chưa kiểm tra**.

## 13. Ví dụ tích hợp: kết hợp static và dynamic cho lỗi đặt trùng phòng

### 13.1. Test basis giả định

- **BR-01:** Không có hai booking Confirmed chồng lấn cho cùng phòng.
- **BR-02:** Khoảng thời gian được biểu diễn [start, end); hai khoảng chạm biên không chồng lấn.
- **BR-03:** Chỉ owner hoặc role được ủy quyền mới được hủy booking.
- **API-01:** Tạo booking thành công trả bookingId và trạng thái Confirmed.
- **API-02:** Nếu khung đã bị chiếm, request cạnh tranh bị từ chối theo contract.

### 13.2. Hoạt động tĩnh

1. Review BR-01 để xác định “chồng lấn” và phạm vi phòng.
2. Review BR-02 để xác nhận quy tắc khoảng nửa mở và timezone.
3. Review thiết kế kiểm tra availability và transaction commit.
4. Review role model để đảm bảo API hủy kiểm tra owner/ủy quyền.
5. Chạy static analysis trên code và cấu hình liên quan; phân loại finding.

**Đầu ra:** yêu cầu/mô hình được làm rõ, finding code/design được ghi, câu hỏi mở có owner.

### 13.3. Hoạt động động

**TC-STATIC-DYNAMIC-01 — Hai request đặt cùng phòng gần đồng thời**

- **Precondition:** ROOM-A còn trống; hai tài khoản Employee có quyền đặt.
- **Input:** cùng khoảng 09:00–10:00, hai request độc lập với idempotency key khác nhau.
- **Steps:** ghi trạng thái ban đầu → gửi hai request gần đồng thời → chờ xử lý hoàn tất → kiểm tra response và trạng thái cuối.
- **Expected:** tối đa một booking Confirmed cho ROOM-A/09:00–10:00; request còn lại bị từ chối theo contract.
- **Evidence:** request IDs, timestamps, responses, booking records và build.
- **Actual:** ghi sau khi thực thi.

Kết quả dynamic cung cấp bằng chứng về hành vi chạy. Nếu test phát hiện hai booking Confirmed, nhóm có một failure cụ thể để điều tra; review thiết kế và code giúp khoanh vùng nguyên nhân.

### 13.4. Phân tích kết quả

| Kết quả | Diễn giải | Hành động |
| --- | --- | --- |
| Review phát hiện thiết kế thiếu xử lý cạnh tranh; dynamic test chưa chạy | Có rủi ro thiết kế, chưa có runtime failure được quan sát | Làm rõ/sửa thiết kế, sau đó tạo và chạy test |
| Review không tìm thấy vấn đề; dynamic test phát hiện hai booking | Có failure thực tế dù review không phát hiện | Báo defect, điều tra code/config/DB |
| Static analysis cảnh báo nhưng reviewer xác nhận không áp dụng | False positive trong ngữ cảnh đã hiểu | Ghi lý do suppression theo quy trình |
| Dynamic test Pass trên một lần chạy | Lần chạy đạt trong điều kiện cụ thể | Xem xét số lần, tải và điều kiện cạnh tranh bổ sung |
| Yêu cầu chưa định nghĩa lịch chạm biên | Chưa có oracle đầy đủ | Yêu cầu owner chốt trước kết luận Pass/Fail |

## 14. Bài thực hành: chọn phương pháp cho một thay đổi mới

### 14.1. Tình huống

Nhóm bổ sung chức năng **đổi phòng cho một booking đã Confirmed**. Các quy tắc giả định:

- Người đặt hoặc Admin được ủy quyền có thể đổi phòng.
- Phòng mới phải còn trống trong toàn bộ khoảng thời gian.
- Nếu đổi thất bại, booking cũ vẫn giữ nguyên phòng và trạng thái.
- Sau khi đổi thành công, danh sách và thông báo phản ánh phòng mới.
- Hệ thống không được tạo hai booking Confirmed cho cùng một phòng và khoảng chồng lấn.

**Nhiệm vụ:**

1. Nêu ít nhất bốn hiện vật cần review tĩnh trước khi triển khai.
2. Viết ba câu hỏi review có thể phát hiện mơ hồ hoặc thiếu sót trong yêu cầu.
3. Chọn một hình thức review phù hợp cho API contract và giải thích.
4. Đề xuất ba kiểm tra static analysis hoặc review code.
5. Thiết kế hai test case động: một ca đổi thành công và một ca đổi thất bại do phòng mới bị chiếm.
6. Nêu một ca concurrency hoặc retry cần kiểm tra.
7. Chỉ ra bằng chứng nào cần thu từ API, UI và dữ liệu cuối.
8. Giải thích vì sao review Pass không loại bỏ nhu cầu dynamic test, và dynamic test Pass không chứng minh toàn bộ thiết kế không có defect.
9. Viết một kết luận ngắn nếu static review đạt nhưng test đổi phòng thất bại.

### 14.2. Gợi ý đáp án

| Hạng mục | Gợi ý |
| --- | --- |
| Hiện vật review | Acceptance criteria, API contract, state model, data model, authorization policy, thiết kế transaction |
| Câu hỏi review | Nếu phòng mới bị chiếm giữa lúc kiểm tra và commit thì sao? Booking cũ có được giữ nguyên không? Admin delegate được xác định thế nào? |
| Review contract | Technical review hoặc walkthrough có API owner và consumer tham gia |
| Static checks | Null/validation path, quyền truy cập, transaction boundary, xử lý exception và dữ liệu nhạy cảm |
| Dynamic success | Đổi từ ROOM-A sang ROOM-B còn trống; response và trạng thái cuối phản ánh ROOM-B |
| Dynamic failure | ROOM-B đã bị chiếm; response từ chối và booking cũ vẫn Confirmed ở ROOM-A |
| Concurrency/retry | Hai request cùng chuyển sang ROOM-B hoặc retry cùng key sau timeout |
| Evidence | Request/response, booking ID, room ID trước/sau, status, log/trace, build và timestamp |
| Kết luận | “Review các hiện vật đã đạt checklist trong phạm vi; tuy nhiên test động đổi phòng thất bại ở điều kiện phòng mới bị chiếm, nên chưa thể kết luận chức năng đáp ứng yêu cầu. Cần xử lý failure, retest và regression.” |

### 14.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân loại đúng hoạt động theo việc có thực thi đối tượng hay không.
- Review gắn với căn cứ và câu hỏi cụ thể.
- Test động có precondition, dữ liệu, expected, actual và evidence.
- Chọn phương pháp theo rủi ro chứ không theo thói quen.
- Kết luận tách biệt finding, failure, giả thuyết và giới hạn.

## 15. Mẫu ngắn dùng trong dự án

### 15.1. Review plan

~~~text
Review ID:
Artifact / version:
Review objective:
Basis / requirement:
Review type:
Participants and roles:
Checklist / focus areas:
Preparation deadline:
Review findings location:
Acceptance / exit criteria:
Owner for rework:
Follow-up date:
~~~

### 15.2. Static analysis finding

~~~text
Finding ID:
Tool / rule / version:
Artifact / file / location:
Description:
Evidence / data-flow path:
Potential impact:
False-positive assessment:
Decision (fix / accept / suppress / investigate):
Owner:
Resolution / follow-up:
~~~

### 15.3. Dynamic test record

~~~text
Test ID:
Requirement / risk:
Test object:
Build / environment:
Preconditions:
Test data:
Steps / workload:
Expected:
Actual:
Status:
Evidence:
Limitations:
Defect / follow-up:
~~~

## 16. Tổng kết: hai cách tiếp cận, một mục tiêu chất lượng

**Kiểm thử tĩnh** đánh giá hiện vật mà không thực thi đối tượng; nó giúp phát hiện sớm yêu cầu mơ hồ, thiết kế thiếu sót, vấn đề trong code và cấu hình. **Kiểm thử động** thực thi phần mềm hoặc thành phần với dữ liệu và điều kiện xác định để quan sát hành vi thực tế.

Hai cách tiếp cận không thay thế nhau:

- Review tốt không chứng minh mọi đường chạy đều đúng.
- Static analysis không phát hiện được mọi defect và có thể tạo false positive.
- Dynamic test chỉ bao phủ những điều kiện đã chạy và phụ thuộc oracle.
- Kết hợp review, phân tích tĩnh, unit/integration/system test và đánh giá theo rủi ro tạo ra bằng chứng đa dạng hơn.

Khi chọn hoạt động kiểm thử, hãy hỏi:

1. **Đối tượng nào đang được đánh giá?**
2. **Có cần thực thi đối tượng để quan sát claim không?**
3. **Có thể phát hiện vấn đề sớm bằng review hoặc phân tích tĩnh không?**
4. **Dữ liệu, môi trường và oracle nào cần cho kiểm thử động?**
5. **Bằng chứng nào còn thiếu và rủi ro nào chưa được kiểm chứng?**

Mục tiêu không phải chọn static hay dynamic như hai phương án đối lập. Mục tiêu là sử dụng đúng cách tiếp cận ở đúng thời điểm, để phát hiện vấn đề sớm, xác minh hành vi và truyền đạt giới hạn của bằng chứng một cách chính xác.
