# Checklist để nhớ nhóm rủi ro mà không thay thế tư duy thiết kế

## Mục tiêu

Khi thiết kế test, người kiểm thử phải xem xét nhiều nguồn rủi ro: dữ liệu đầu vào, quy tắc nghiệp vụ, trạng thái, quyền truy cập, tích hợp, thời gian, lỗi một phần, đồng thời, khả năng phục hồi và trải nghiệm người dùng. Một checklist tốt giúp nhớ những nhóm tình huống dễ bị bỏ quên, nhất là khi phân tích một tính năng lớn hoặc rà soát test trước khi phát hành. Tuy nhiên, checklist chỉ là công cụ gợi ý câu hỏi. Nó không thể tự hiểu ngữ cảnh sản phẩm, xác định mọi rủi ro hoặc quyết định test nào có giá trị.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, checklist cần hỗ trợ người thiết kế chuyển rủi ro thành test condition, dữ liệu, hành động, expected result và bằng chứng có thể truy vết. Người kiểm thử phải chọn mục phù hợp, điều chỉnh theo yêu cầu và ghi lý do khi một mục không áp dụng hoặc chưa đủ thông tin. Tích tất cả ô trong danh sách không đồng nghĩa với độ bao phủ có ý nghĩa.

Bài học này trình bày cách dùng checklist như một bản đồ tư duy, các nhóm rủi ro thường gặp, cách biến câu hỏi thành test có thể thực thi, cách ưu tiên theo tác động và khả năng xảy ra, cách quản lý mục chưa rõ hoặc không áp dụng, cùng ví dụ rà soát một hành trình đặt hàng. Mục tiêu là tăng khả năng phát hiện khoảng trống mà vẫn giữ quyết định thiết kế dựa trên bằng chứng và bối cảnh thực tế.

## 1. Checklist là công cụ gợi nhớ, không phải đặc tả

Checklist là danh sách câu hỏi hoặc điểm cần xem xét để người thực hiện không bỏ quên một nhóm rủi ro. Nó có thể dùng khi đọc yêu cầu, thiết kế test, review test case, chuẩn bị exploratory testing hoặc đánh giá phạm vi trước phát hành.

Checklist không tự mô tả đầy đủ:

- Điều kiện nào thực sự tồn tại trong sản phẩm.
- Giá trị hoặc trạng thái nào là hợp lệ.
- Hành vi nào được yêu cầu khi lỗi xảy ra.
- Mức độ nghiêm trọng của từng rủi ro.
- Dữ liệu nào tạo được tình huống cần kiểm tra.
- Kết quả nào chứng minh test pass hoặc fail.

Những thông tin đó phải đến từ yêu cầu, business rule, hợp đồng, kiến trúc, dữ liệu vận hành, lịch sử lỗi và trao đổi với người có thẩm quyền.

### 1.1. Phân biệt checklist, test condition và test case

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Checklist prompt | Nhắc người kiểm thử đặt câu hỏi | “Điều gì xảy ra khi dependency timeout?” |
| Risk / test condition | Mô tả tình huống hoặc khả năng gây sai lệch | “Nhà cung cấp đã ghi nhận thanh toán nhưng phản hồi bị mất” |
| Test scenario | Mô tả mục tiêu hoặc luồng cần xác minh | “Tra cứu kết quả thanh toán trước khi thử lại cùng yêu cầu” |
| Test case | Nêu tiền điều kiện, dữ liệu, bước và kết quả cụ thể | Gửi cùng khóa idempotency sau timeout; xác minh chỉ có một giao dịch |
| Evidence | Bằng chứng thu được khi thực thi | Mã giao dịch, trạng thái đơn và correlation ID |

Không chuyển mọi dòng checklist thành một test case riêng. Một prompt có thể không áp dụng, có thể dẫn đến nhiều test condition hoặc có thể được bao phủ bằng một test đã tồn tại.

### 1.2. Checklist không chứng minh coverage

Đánh dấu “đã xem xét” chỉ cho biết nhóm đã đặt câu hỏi hoặc đánh giá một mục. Nó không chứng minh test đã được thiết kế, chạy hay pass.

Nên phân biệt các trạng thái:

- **Reviewed:** đã xem xét trong ngữ cảnh tính năng.
- **Applicable:** mục có liên quan đến sản phẩm hoặc phạm vi.
- **Test designed:** đã có scenario hoặc test case tương ứng.
- **Executed:** test đã chạy trong môi trường xác định.
- **Passed / Failed:** kết quả assertion của lần chạy.
- **Blocked:** chưa thể thực thi hoặc kết luận.
- **Not applicable:** đã đánh giá và có lý do rõ ràng để loại.
- **Needs clarification:** chưa đủ thông tin để xác định hành vi đúng.

Một checklist có tất cả mục được đánh dấu nhưng không có test, expected result hoặc bằng chứng vẫn chưa chứng minh hệ thống được kiểm tra.

## 2. Cách dùng checklist theo ngữ cảnh

Checklist có giá trị khi được dùng để mở rộng suy nghĩ từ yêu cầu cụ thể. Trước khi đánh dấu mục, người kiểm thử cần hiểu mục tiêu, phạm vi và cách sản phẩm vận hành.

### 2.1. Bắt đầu từ mục tiêu nghiệp vụ

Hãy xác định:

- Ai sử dụng chức năng và muốn đạt kết quả gì?
- Hệ thống hoặc thành phần nào nằm trong phạm vi?
- Dữ liệu và trạng thái nào tham gia?
- Quy tắc nào quyết định chấp nhận, từ chối hoặc chờ xử lý?
- Kết quả nào quan trọng đối với người dùng và hoạt động kinh doanh?
- Hậu quả nào có thể xảy ra nếu hành vi sai?

Sau đó mới dùng checklist để tìm nhánh, điều kiện và rủi ro chưa được mô tả trong luồng chính.

### 2.2. Đặt câu hỏi thay vì đánh dấu máy móc

Với mỗi prompt, hãy hỏi “điều này có thể xảy ra trong chức năng đang xét không?”, “nếu xảy ra thì tác động gì?” và “bằng chứng nào xác minh được cách xử lý?”. Ví dụ, checklist có mục “nhiều người dùng thao tác đồng thời”. Với một trang nội dung tĩnh, mục này có thể ít liên quan; với thao tác đặt chỗ cuối cùng hoặc cập nhật số dư, đây có thể là rủi ro trọng yếu.

### 2.3. Tách điều đã biết, giả định và câu hỏi mở

Đừng biến một phỏng đoán thành expected result. Ghi riêng:

- **Đã xác nhận:** có nguồn yêu cầu hoặc hợp đồng hỗ trợ.
- **Giả định tạm thời:** dùng để tiếp tục phân tích nhưng cần người có thẩm quyền xác nhận.
- **Chưa biết:** không đủ thông tin để kết luận.
- **Mâu thuẫn:** hai nguồn mô tả khác nhau.

Với giả định hoặc điểm chưa biết có ảnh hưởng đến test, ghi người cần xác nhận và quyết định cần có. Test có thể bị blocked cho đến khi oracle được làm rõ.

### 2.4. Chọn độ sâu theo rủi ro

Không phải mọi prompt cần cùng độ sâu. Với thao tác xem một nhãn không quan trọng, có thể chỉ cần kiểm tra dữ liệu cơ bản và hiển thị. Với thanh toán, quyền truy cập hoặc dữ liệu cá nhân, cần xem xét nhiều nhánh, trạng thái, retry, tác động phụ và khả năng phục hồi.

### 2.5. Giữ liên kết với nguồn

Mỗi test condition được tạo từ checklist nên liên kết đến use case, user story, acceptance criteria, business rule, hợp đồng hoặc rủi ro đã ghi nhận. Nếu không có nguồn, cần giải thích đây là test dựa trên rủi ro kỹ thuật hay giả thuyết khám phá.

## 3. Nhóm rủi ro về đầu vào và dữ liệu

Đầu vào không chỉ là giá trị người dùng nhập. Nó còn gồm dữ liệu lưu trữ, dữ liệu từ API, file import, sự kiện bên ngoài và dữ liệu được chuyển giữa các thành phần.

### 3.1. Giá trị hợp lệ và không hợp lệ

- Trường bắt buộc có bị thiếu không?
- Giá trị rỗng, chỉ có khoảng trắng và `null` có ý nghĩa khác nhau không?
- Kiểu dữ liệu có đúng schema không?
- Chuỗi có ký tự đặc biệt, Unicode hoặc dấu phân cách không?
- Giá trị có vượt miền hoặc giới hạn không?
- Có dữ liệu lặp hoặc không nhất quán giữa các trường không?

Chuyển câu hỏi thành test bằng phân lớp tương đương, giá trị biên và kiểm tra schema. Ví dụ, trường số lượng yêu cầu số nguyên dương: cần lớp hợp lệ, 0, số âm, số thập phân, thiếu trường và giá trị vượt giới hạn.

### 3.2. Giá trị biên và quy tắc làm tròn

- Hành vi thay đổi tại ngưỡng nào?
- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng được xử lý ra sao?
- Đơn vị đo, độ chính xác và cách làm tròn đã rõ chưa?
- Có tràn số hoặc mất độ chính xác khi chuyển kiểu không?
- Ngày cuối tháng, năm nhuận hoặc thời điểm hết hạn có quy tắc riêng không?

Với ngưỡng 200.000 đồng, chọn 199.999, 200.000 và 200.001 nếu đơn vị nhỏ nhất là đồng. Expected result phải theo quy tắc được phê duyệt, chẳng hạn “từ ngưỡng trở lên” hay “lớn hơn ngưỡng”.

### 3.3. Dữ liệu thiếu, dư và không biết

- Trường tùy chọn bị thiếu có dùng giá trị mặc định không?
- Trường không biết được bỏ qua, giữ lại hay từ chối?
- Trường trùng được xử lý thế nào?
- Dữ liệu có trường mới từ phiên bản tương lai không?
- Dữ liệu cũ có được chuyển đổi an toàn không?

Những câu hỏi này thường quan trọng với API, parser, import/export và tương thích phiên bản.

### 3.4. Chất lượng và tính nhất quán dữ liệu

- Mã định danh có duy nhất và giữ nguyên định dạng không?
- Quan hệ tham chiếu có trỏ đến đối tượng tồn tại không?
- Tổng, số lượng hoặc trạng thái có nhất quán giữa các bảng và dịch vụ không?
- Có dữ liệu cũ, dữ liệu mồ côi hoặc dữ liệu đã bị xóa mềm không?
- Thao tác cập nhật có vô tình ghi đè trường không liên quan không?

### 3.5. Dữ liệu nhạy cảm và dữ liệu test

- Có dùng dữ liệu thật không cần thiết trong môi trường test không?
- Log hoặc thông báo có lộ token, thông tin cá nhân hay dữ liệu thanh toán không?
- Fixture có tái lập và cô lập giữa các test không?
- Dữ liệu có thể được xóa hoặc reset sau test không?

Chỉ dùng dữ liệu giả lập hoặc đã được khử nhận dạng theo chính sách. Expected result cũng không nên chứa bí mật hoặc dữ liệu cá nhân không cần thiết.

## 4. Nhóm rủi ro về quy tắc nghiệp vụ và quyết định

Các quy tắc thường nằm rải rác trong mô tả, acceptance criteria, bảng giá, chính sách và hợp đồng. Checklist giúp phát hiện điều kiện chưa được phân tích.

### 4.1. Điều kiện chấp nhận và từ chối

- Mọi điều kiện bắt buộc đã được xác định chưa?
- Khi một điều kiện không đạt, hệ thống từ chối hay cho phép một luồng thay thế?
- Nhiều điều kiện cùng không đạt thì ưu tiên lý do nào?
- Có điều kiện ngoại lệ hoặc quyền override không?
- Kết quả có phụ thuộc vai trò, khu vực, gói dịch vụ hoặc cấu hình không?

Dùng decision table hoặc MCC/MC/DC tùy mức độ tương tác và tiêu chí cần đạt. Đừng chỉ kiểm tra trường hợp mọi điều kiện đều đúng.

### 4.2. Tính toán và phân bổ

- Công thức có thứ tự áp dụng rõ không?
- Giảm giá được áp dụng trước hay sau phí và thuế?
- Có quy tắc làm tròn, giới hạn hoặc mức tối đa không?
- Phân bổ tổng tiền cho nhiều dòng có gây sai lệch không?
- Hoàn tiền một phần hoặc nhiều lần được tính thế nào?

Expected value nên được tính độc lập từ quy tắc hoặc ví dụ chuẩn đã xác minh. Tránh dùng lại chính hàm tính toán của SUT làm oracle.

### 4.3. Quy tắc có ngoại lệ

- Có khách hàng, vai trò hoặc loại giao dịch được miễn điều kiện không?
- Ngoại lệ có thời hạn hoặc giới hạn số lần không?
- Có thứ tự ưu tiên giữa quy tắc chung và quy tắc riêng không?
- Một ngoại lệ có được áp dụng đồng thời với ưu đãi khác không?

### 4.4. Quy tắc chưa rõ hoặc mâu thuẫn

- Thuật ngữ như “nhanh”, “hợp lệ”, “tối đa” đã có định nghĩa đo được chưa?
- Tài liệu có nêu rõ timezone, đơn vị và thời điểm quyết định không?
- Acceptance criteria có mâu thuẫn với hợp đồng API không?
- Khi hai nguồn khác nhau, nguồn nào có thẩm quyền?

Không tạo expected result tùy ý để lấp khoảng trống. Ghi câu hỏi và liên kết với test đang chờ làm rõ.

## 5. Nhóm rủi ro về trạng thái và vòng đời

Một hành động có thể hợp lệ ở trạng thái này nhưng bị cấm ở trạng thái khác. Checklist trạng thái giúp phát hiện những test chỉ kiểm tra một đường đi.

### 5.1. Trạng thái ban đầu và trạng thái cuối

- Trạng thái ban đầu có thể được tạo ổn định không?
- Tiền điều kiện có được kiểm tra không?
- Hậu điều kiện thành công đã rõ chưa?
- Khi thất bại, dữ liệu phải giữ nguyên hoặc chuyển sang trạng thái nào?
- Có trạng thái tạm thời như `PENDING`, `UNKNOWN` hoặc `RETRYING` không?

### 5.2. Chuyển trạng thái hợp lệ và không hợp lệ

- Mọi chuyển tiếp quan trọng có test không?
- Có hành động nào bị cấm ở trạng thái hiện tại không?
- Có thể chuyển lùi hoặc bỏ qua bước không?
- Sự kiện đến sai thứ tự được xử lý thế nào?
- Trạng thái cuối có cho phép thao tác tiếp theo như trả hàng hoặc hỗ trợ không?

Dùng state transition table hoặc model-based testing nếu trạng thái và sự kiện đủ phức tạp.

### 5.3. Lặp lại và trạng thái đã hoàn tất

- Gửi lại thao tác đã thành công có tạo tác động trùng không?
- Hủy hai lần có trả kết quả ổn định không?
- Sự kiện đến muộn có làm trạng thái quay lùi không?
- Đối tượng đã đóng hoặc xóa có thể bị sửa lại không?

### 5.4. Tách trạng thái của các đối tượng liên quan

Đơn hàng, thanh toán, tồn kho, vận chuyển và thông báo có thể có vòng đời riêng. Một đối tượng thành công không có nghĩa tất cả đối tượng liên quan đã hoàn tất. Test cần kiểm tra quan hệ và thời điểm đồng bộ theo hợp đồng.

## 6. Nhóm rủi ro về quyền truy cập và bảo vệ dữ liệu

Quyền không chỉ quyết định nút nào được hiển thị. Nó phải được thực thi tại ranh giới có thẩm quyền, thường là phía máy chủ hoặc dịch vụ.

### 6.1. Danh tính và vai trò

- Người dùng đã xác thực hay chưa?
- Vai trò có quyền đúng với hành động không?
- Quyền có bị thu hồi trong lúc phiên đang hoạt động không?
- Tài khoản bị khóa hoặc vô hiệu hóa có còn thực hiện được thao tác không?
- Vai trò quản trị có bị giới hạn theo tổ chức, khu vực hoặc đối tượng không?

### 6.2. Quyền trên từng đối tượng

- Người dùng có phải chủ sở hữu dữ liệu không?
- Người dùng thuộc tenant hoặc tổ chức nào?
- ID hợp lệ nhưng thuộc tài khoản khác có bị truy cập không?
- Chia sẻ dữ liệu có phạm vi và thời hạn rõ không?
- Quyền có được kiểm tra lại khi trạng thái đối tượng thay đổi không?

### 6.3. Kiểm tra từ chối an toàn

- Yêu cầu không có quyền có bị từ chối theo hợp đồng không?
- Trạng thái và dữ liệu có giữ nguyên không?
- Có side effect như tạo giao dịch hoặc phát sự kiện không?
- Phản hồi có tiết lộ sự tồn tại hoặc nội dung dữ liệu ngoài quyền không?
- Log có ghi nhận đủ để điều tra mà không lộ bí mật không?

Test phân quyền nên dùng ít nhất hai danh tính và đối tượng thuộc các phạm vi khác nhau. Chỉ kiểm tra giao diện ẩn nút là chưa đủ.

## 7. Nhóm rủi ro về tích hợp và ranh giới hệ thống

Mỗi lần dữ liệu hoặc điều khiển đi qua ranh giới hệ thống đều có thể gặp lỗi hợp đồng, mất kết nối, dữ liệu sai hoặc trạng thái không đồng bộ.

### 7.1. Hợp đồng request/response

- Schema, kiểu, trường bắt buộc và enum có đúng không?
- Mã lỗi kỹ thuật và mã lỗi nghiệp vụ có phân biệt không?
- API có xử lý trường không biết hoặc phiên bản mới không?
- Timeout, retry và rate limit được quy định chưa?
- Dữ liệu trả về có đúng đơn vị và timezone không?

### 7.2. Dependency không sẵn sàng

- Dependency timeout trước khi thực hiện tác động thì sao?
- Dependency đã thực hiện tác động nhưng phản hồi bị mất thì sao?
- Dependency trả lỗi tạm thời hay lỗi vĩnh viễn?
- Phản hồi chậm hoặc đến sau khi người dùng đã thử lại được xử lý thế nào?
- Có circuit breaker, hàng đợi hoặc cơ chế fallback không?

### 7.3. Sự kiện và thông điệp

- Sự kiện có thể đến trùng hoặc sai thứ tự không?
- Consumer có xử lý idempotent không?
- Payload có đúng schema và chữ ký không?
- Sự kiện không hợp lệ được từ chối hoặc đưa vào hàng chờ lỗi thế nào?
- Có thể truy vết cùng một nghiệp vụ qua correlation ID không?

### 7.4. Đồng bộ dữ liệu giữa hệ thống

- Có độ trễ nhất quán được chấp nhận không?
- Hệ thống nào là nguồn có thẩm quyền cho từng trường?
- Khi dữ liệu xung đột, quy tắc giải quyết là gì?
- Đối soát có thể chạy lặp an toàn không?
- Khi một bước thành công và bước sau thất bại, trạng thái trung gian được lưu thế nào?

## 8. Nhóm rủi ro về lỗi, gián đoạn và phục hồi

Test không nên chỉ xác minh cách hệ thống hoạt động khi mọi dependency đều khỏe. Cần xem xét lỗi ở từng ranh giới có tác động và cách hệ thống trở lại trạng thái nhất quán.

### 8.1. Lỗi trước, trong và sau tác động

- Lỗi xảy ra trước khi ghi dữ liệu thì trạng thái nào được giữ?
- Lỗi xảy ra sau khi dependency đã thực hiện tác động thì kết quả được xác định thế nào?
- Một phần giao dịch đã hoàn tất thì có bù trừ hoặc tiếp tục không?
- Có thể tạo bản ghi mồ côi hoặc tác động trùng không?

### 8.2. Retry và idempotency

- Retry có dùng cùng mã yêu cầu hoặc khóa idempotency không?
- Cùng khóa nhưng payload khác được xử lý ra sao?
- Retry sau khi tác động đã thành công có tạo giao dịch mới không?
- Có giới hạn số lần thử hoặc backoff không?
- Sau khi hết số lần thử, hệ thống chuyển sang trạng thái nào?

### 8.3. Phục hồi

- Người dùng có thể tra cứu kết quả sau khi mất kết nối không?
- Hệ thống có tiếp tục từ bước đã lưu không?
- Có quy trình đối soát hoặc thao tác bù trừ không?
- Hàng đợi lỗi có thể phát lại an toàn không?
- Trạng thái cuối sau phục hồi có hội tụ đúng không?

### 8.4. Tính toàn vẹn khi từ chối hoặc thất bại

Với mỗi test lỗi, xác định dữ liệu phải giữ nguyên, tác động được phép, tác động bị cấm và cách xác minh. Không kết luận xử lý lỗi đúng chỉ vì giao diện hiển thị một thông báo.

## 9. Nhóm rủi ro về thời gian, đồng thời và thứ tự

Thời gian và thứ tự sự kiện có thể làm thay đổi tính hợp lệ của thao tác.

### 9.1. Thời hạn và thời điểm biên

- Hành động ngay trước, đúng tại và ngay sau hạn có kết quả nào?
- Mốc thời gian được tính theo thời điểm client gửi, server nhận hay xử lý hoàn tất?
- Múi giờ và độ chính xác timestamp có rõ không?
- Có năm nhuận, cuối tháng, chuyển ngày hoặc daylight saving time không?
- Đồng hồ các hệ thống có thể lệch nhau không?

### 9.2. Thao tác đồng thời

- Hai người dùng có thể cùng sửa hoặc đặt tài nguyên cuối không?
- Có nguy cơ lost update hoặc ghi đè dữ liệu không?
- Hai yêu cầu giống nhau đến gần như đồng thời có tạo tác động trùng không?
- Thứ tự xử lý có ảnh hưởng đến kết quả không?
- Bất biến về số dư, tồn kho hoặc số lượng giữ có được duy trì không?

### 9.3. Race condition và sự kiện đến muộn

- Một sự kiện cũ đến sau sự kiện mới có làm trạng thái lùi không?
- Callback đến trước response đồng bộ có được xử lý không?
- Người dùng hủy đúng lúc dependency hoàn tất thì kết quả nào có thẩm quyền?
- Hai tiến trình cùng xử lý một bản ghi có khóa hoặc cơ chế phối hợp không?

### 9.4. Tính tái lập

Dùng đồng hồ giả, fixture và cơ chế đồng bộ khi có thể. Tránh dựa vào `sleep` cố định nếu có thể chờ một điều kiện hoặc sự kiện cụ thể. Ghi lại thời điểm, timezone, thứ tự sự kiện và dữ liệu ban đầu để có thể tái lập lỗi.

## 10. Nhóm rủi ro về cấu hình, tương thích và môi trường

Hành vi có thể thay đổi theo cấu hình, phiên bản, thiết bị, trình duyệt, locale hoặc môi trường triển khai.

### 10.1. Cấu hình

- Cấu hình mặc định có an toàn và đúng không?
- Thiếu hoặc sai cấu hình có được phát hiện sớm không?
- Hai cờ tính năng tương tác có tạo trạng thái không mong muốn không?
- Thay đổi cấu hình có áp dụng ngay hay chỉ ở phiên mới?
- Cấu hình khác nhau giữa môi trường test và production có ảnh hưởng kết quả không?

### 10.2. Tương thích phiên bản

- Client cũ gọi API mới có được hỗ trợ không?
- Dữ liệu cũ có đọc được sau migration không?
- Trường mới có giá trị mặc định phù hợp không?
- Schema event thay đổi có làm consumer cũ lỗi không?
- Rollback phiên bản có giữ được khả năng đọc dữ liệu đã ghi không?

### 10.3. Nền tảng và locale

- Khác biệt trình duyệt, thiết bị hoặc hệ điều hành có ảnh hưởng hành vi không?
- Format ngày, số, tiền và ngôn ngữ có đúng locale không?
- Unicode có hiển thị và lưu trữ chính xác không?
- Màn hình nhỏ, bàn phím hoặc công nghệ hỗ trợ có làm người dùng không hoàn tất được tác vụ không?

Chỉ mở rộng ma trận môi trường theo đối tượng người dùng, cam kết hỗ trợ và rủi ro. Không cần kiểm tra mọi tổ hợp trình duyệt, thiết bị và cấu hình nếu không có căn cứ.

## 11. Nhóm rủi ro về trải nghiệm và khả năng quan sát

Một hành vi kỹ thuật đúng vẫn có thể khiến người dùng không biết chuyện gì đã xảy ra hoặc không thể tiếp tục.

### 11.1. Phản hồi và trạng thái giao diện

- Người dùng có biết yêu cầu đang xử lý, thành công, bị từ chối hay chưa xác định không?
- Thông báo có chỉ rõ hành động tiếp theo khi cần không?
- Nút thao tác có bị gửi lặp khi người dùng bấm nhiều lần không?
- Khi dữ liệu trống hoặc lỗi, giao diện có trạng thái phù hợp không?
- Nội dung lỗi có hữu ích mà không tiết lộ thông tin nhạy cảm không?

### 11.2. Tiếp tục và phục hồi từ góc nhìn người dùng

- Người dùng có thể tìm lại kết quả sau khi đóng hoặc tải lại trang không?
- Dữ liệu đã nhập có được giữ theo chính sách không?
- Có thể quay lại bước trước mà không làm mất dữ liệu quan trọng không?
- Người dùng có phân biệt được giao dịch đã hoàn tất với giao dịch đang xác minh không?

### 11.3. Khả năng quan sát và chẩn đoán

- Có correlation ID hoặc mã tham chiếu để liên kết các bước không?
- Log có ghi đủ trạng thái và nguyên nhân nhưng không chứa bí mật không?
- Có thể phân biệt lỗi người dùng, lỗi nghiệp vụ và lỗi dependency không?
- Có dấu hiệu đo lường để nhận ra lỗi xảy ra thường xuyên không?

Test design có thể xác minh các mã hoặc sự kiện quan sát được theo hợp đồng. Việc đánh giá dashboard, cảnh báo và quy trình vận hành có thể cần test riêng ở phạm vi phù hợp.

## 12. Nhóm rủi ro về khả năng sử dụng và tiếp cận

Không phải mọi vấn đề trải nghiệm đều có thể được kết luận bằng assertion kỹ thuật. Checklist giúp xác định nơi cần usability testing hoặc accessibility testing.

- Người dùng có hiểu nhãn, hướng dẫn và thông báo không?
- Tác vụ có thể hoàn thành bằng bàn phím không?
- Thành phần có tên accessible và thứ tự focus hợp lý không?
- Màu sắc có phải tín hiệu duy nhất để truyền trạng thái không?
- Lỗi nhập liệu có chỉ rõ trường và cách sửa không?
- Nội dung có hoạt động với zoom hoặc kích thước màn hình được hỗ trợ không?
- Có thao tác gây mất dữ liệu mà không có xác nhận hoặc khả năng khôi phục không?

Các prompt này có thể dẫn đến test tự động, kiểm tra thủ công, usability session hoặc đánh giá theo tiêu chuẩn tiếp cận. Không đánh dấu “dễ dùng” chỉ vì một test giao diện pass.

## 13. Biến một mục checklist thành test có thể thực thi

Một prompt chỉ trở thành test khi đã xác định tình huống, dữ liệu, hành động, oracle và bằng chứng.

### 13.1. Chuỗi chuyển đổi

`Checklist prompt → Context → Risk → Test condition → Scenario → Data → Action → Expected result → Assertion → Evidence`

Ví dụ prompt: “Dependency có thể timeout sau khi đã thực hiện tác động không?”

1. **Context:** hệ thống gọi nhà cung cấp thanh toán.
2. **Risk:** nhà cung cấp thu tiền nhưng SUT không nhận phản hồi, người dùng gửi lại và bị thu tiền hai lần.
3. **Test condition:** giao dịch đã thành công ở nhà cung cấp, phản hồi về SUT bị mất.
4. **Scenario:** tra cứu hoặc retry cùng yêu cầu sau timeout.
5. **Data:** mã giao dịch, mã đơn và khóa idempotency đã xác định.
6. **Action:** gửi yêu cầu, làm mất response rồi gửi lại cùng khóa.
7. **Expected result:** hệ thống nhận ra giao dịch đã xử lý, không tạo lần thu tiền thứ hai.
8. **Assertion:** số giao dịch thành công là một; đơn liên kết đúng giao dịch; trạng thái cuối nhất quán.
9. **Evidence:** mã giao dịch, correlation ID, trạng thái đơn và bản ghi xử lý.

### 13.2. Ví dụ test case hoàn chỉnh

**TC-RISK-PAY-07 — Không thu tiền hai lần khi response đầu bị mất**

- **Nguồn:** quy tắc thanh toán, hợp đồng idempotency và kịch bản timeout.
- **Mục tiêu:** xác minh retry sau khi dependency đã thực hiện tác động không tạo giao dịch trùng.
- **Tiền điều kiện:** giỏ hàng hợp lệ; sandbox thanh toán có thể ghi nhận giao dịch thành công nhưng làm mất response về SUT.
- **Dữ liệu:** một đơn có tổng tiền cố định; cùng mã yêu cầu và khóa idempotency cho lần gửi lại.
- **Hành động:** gửi yêu cầu thanh toán; xác nhận nhà cung cấp đã ghi nhận thành công; chặn response; gửi lại cùng yêu cầu theo cơ chế sản phẩm.
- **Kết quả kỳ vọng:** SUT tra cứu hoặc nhận lại kết quả đã xử lý theo hợp đồng; không phát sinh lần thu tiền thứ hai; trạng thái đơn được cập nhật nhất quán.
- **Assertion:** chỉ có một giao dịch thanh toán thành công; giao dịch liên kết đúng đơn; không có đơn trùng; phản hồi retry theo hợp đồng.
- **Bằng chứng:** mã giao dịch, correlation ID, trạng thái thanh toán và đơn, số lượng bản ghi liên quan.
- **Giới hạn:** nếu hợp đồng không hỗ trợ cùng khóa hoặc tra cứu giao dịch, cần xác nhận quy tắc thực tế trước khi chốt expected result.

### 13.3. Một prompt có thể tạo nhiều test

Prompt “dữ liệu không hợp lệ” có thể tạo test cho kiểu sai, giá trị biên, thiếu trường, chuỗi Unicode và dữ liệu lặp. Chọn lớp theo hợp đồng và rủi ro; không tạo test cho mọi giá trị có thể tưởng tượng.

Ngược lại, một test có thể bao phủ nhiều prompt nếu cùng một hành động và dữ liệu tạo ra bằng chứng đáng tin cho các rủi ro đó. Hãy ghi rõ mục tiêu để tránh đếm coverage trùng lặp.

## 14. Ví dụ rà soát checklist cho hành trình đặt hàng

Giả sử hành trình gồm xem giỏ, xác nhận địa chỉ, thanh toán, tạo đơn và theo dõi giao hàng. Dùng checklist để mở rộng ngoài happy path.

### 14.1. Rà soát theo nhóm

| Nhóm | Câu hỏi áp dụng | Rủi ro được nhận diện | Hướng test |
|---|---|---|---|
| Dữ liệu | Số lượng có thể vượt tồn không? | Đặt hàng vượt khả dụng | BVA và assertion tồn kho |
| Nghiệp vụ | Đổi địa chỉ có thay đổi phí không? | Tổng tiền cũ được dùng sau khi đổi địa chỉ | Decision table và kiểm tra tính lại |
| Trạng thái | Có thể hủy sau khi bàn giao không? | Cho phép chuyển trạng thái sai | State transition test |
| Quyền | Người khác có xem được đơn không? | Rò rỉ dữ liệu đơn | API authorization test |
| Tích hợp | Thanh toán timeout sau khi thu tiền thì sao? | Thu tiền trùng | Integration và idempotency test |
| Phục hồi | Ứng dụng đóng sau khi tạo đơn thì sao? | Người dùng tạo lại đơn | Resume/lookup test |
| Đồng thời | Hai người mua đơn vị tồn cuối cùng thì sao? | Vượt tồn | Concurrency test |
| Thời gian | Mã giảm giá hết hạn lúc xác nhận thì sao? | Quyết định không nhất quán tại biên | Clock-controlled BVA |
| Cấu hình | Phương thức giao hàng bị tắt giữa phiên thì sao? | Chọn phương thức không còn hỗ trợ | Config/state transition test |
| Trải nghiệm | Người dùng có biết thanh toán đang xác minh không? | Gửi lại do không rõ trạng thái | UI state and recovery test |

### 14.2. Phân loại quyết định

| Mục | Trạng thái đánh giá | Lý do / hành động |
|---|---|---|
| Số lượng vượt tồn | Applicable | Thiết kế test với tồn khả dụng và yêu cầu lớn hơn tồn |
| Quyền xem đơn | Applicable | Dùng hai tài khoản và xác minh không lộ dữ liệu |
| Timeout sau khi thu tiền | Applicable | Cần sandbox có thể mô phỏng tác động trước khi mất response |
| Hỗ trợ ngoại tuyến hoàn toàn | Not applicable cho luồng này | Sản phẩm không cam kết đặt hàng offline; ghi căn cứ từ phạm vi |
| Chính sách hủy sau bàn giao | Needs clarification | Chưa có quy tắc rõ về hủy hay trả hàng |
| Hai người mua đơn vị cuối | Applicable, high risk | Cần môi trường đồng thời và assertion bất biến tồn kho |

Ví dụ cho thấy checklist có thể tạo ra ba loại kết quả: test được thiết kế, mục không áp dụng có lý do và câu hỏi cần làm rõ. Không phải mọi prompt đều phải trở thành test case.

### 14.3. Đừng kết luận chỉ từ việc đi hết hành trình

Một test end-to-end thành công chứng minh đường đi đó hoạt động trong điều kiện đã chọn. Nó không tự bao phủ các tình huống vượt tồn, quyền sai, timeout, retry, trạng thái không hợp lệ hoặc đồng thời. Dùng checklist để phát hiện các nhánh này, sau đó chọn tầng kiểm thử phù hợp. Không cần chạy mọi biến thể qua UI nếu API, component hoặc integration test có thể xác minh chính xác hơn.

## 15. Ưu tiên các rủi ro tìm được từ checklist

Sau khi rà soát, không nên coi mọi mục có mức ưu tiên ngang nhau. Sắp xếp theo tác động và khả năng xảy ra, đồng thời xem xét khả năng phát hiện và phục hồi.

### 15.1. Đánh giá tác động

Hãy xem xét hậu quả nếu lỗi xảy ra:

- Mất tiền hoặc giao dịch trùng.
- Lộ dữ liệu hoặc vi phạm quyền.
- Mất dữ liệu hoặc dữ liệu không thể khôi phục.
- Người dùng không hoàn thành được mục tiêu chính.
- Trạng thái giữa các hệ thống không nhất quán.
- Vi phạm cam kết dịch vụ hoặc yêu cầu pháp lý.
- Ảnh hưởng nhiều người dùng hoặc hoạt động vận hành.

### 15.2. Đánh giá khả năng xảy ra

Thông tin hữu ích gồm lịch sử lỗi, độ phức tạp logic, số lần thực hiện, độ mới của thay đổi, số dependency và điều kiện môi trường. Không nên chỉ dựa vào cảm giác “hiếm” hoặc “thường gặp”.

### 15.3. Xem xét khả năng phát hiện và phục hồi

Một lỗi khó phát hiện hoặc khó khôi phục có thể cần ưu tiên cao hơn lỗi có cùng tác động nhưng dễ phát hiện và tự phục hồi. Xem xét log, cảnh báo, đối soát, thao tác bù trừ và khả năng người dùng tra cứu kết quả.

### 15.4. Ma trận ưu tiên minh họa

| Rủi ro | Tác động | Khả năng | Ưu tiên tham khảo | Bằng chứng cần có |
|---|---|---|---|---|
| Thu tiền trùng sau timeout | Rất cao | Trung bình | Rất cao | Một giao dịch, trạng thái đơn nhất quán |
| Người khác xem được đơn | Rất cao | Thấp đến trung bình | Rất cao | Từ chối và không lộ dữ liệu |
| Vượt tồn khi đặt đồng thời | Cao | Trung bình | Cao | Bất biến tồn kho sau cạnh tranh |
| Phí giao hàng sai sau đổi địa chỉ | Trung bình đến cao | Trung bình | Cao | Phí và tổng tiền được tính lại |
| Thông báo giao hàng chậm | Trung bình | Trung bình | Trung bình | Trạng thái và thời điểm cập nhật |
| Biểu tượng phụ sai | Thấp | Trung bình | Thấp | Hiển thị đúng theo thiết kế |

Các mức chỉ minh họa. Nhóm cần dùng thang đo và tiêu chí chấp nhận rủi ro của dự án. Không biến điểm số thành quyết định tự động nếu chưa có chính sách.

## 16. Mẫu checklist có thể tái sử dụng

Mẫu dưới đây dùng để review một tính năng. Hãy điều chỉnh câu hỏi theo loại sản phẩm, mức rủi ro và phạm vi. Với mỗi dòng, ghi trạng thái, nguồn, quyết định và bằng chứng.

| Nhóm | Prompt rà soát | Trạng thái | Ghi chú / test ID |
|---|---|---|---|
| Mục tiêu | Mục tiêu và hậu điều kiện thành công đã rõ chưa? |  |  |
| Mục tiêu | Tác nhân, vai trò và ranh giới hệ thống đã xác định chưa? |  |  |
| Dữ liệu | Thiếu, rỗng, null, sai kiểu và ngoài miền đã được xem xét chưa? |  |  |
| Dữ liệu | Giá trị biên, đơn vị, độ chính xác và làm tròn đã rõ chưa? |  |  |
| Dữ liệu | Unicode, encoding, dữ liệu trùng và quan hệ tham chiếu có liên quan không? |  |  |
| Nghiệp vụ | Điều kiện chấp nhận, từ chối và ngoại lệ đã được xác định chưa? |  |  |
| Nghiệp vụ | Nhiều điều kiện cùng không đạt có thứ tự ưu tiên không? |  |  |
| Nghiệp vụ | Công thức và tác động phụ có oracle độc lập không? |  |  |
| Trạng thái | Trạng thái đầu, cuối và trạng thái tạm thời đã rõ chưa? |  |  |
| Trạng thái | Chuyển tiếp hợp lệ, không hợp lệ và sự kiện lặp đã được xem xét chưa? |  |  |
| Quyền | Vai trò, chủ sở hữu, tenant và quyền bị thu hồi đã được kiểm tra chưa? |  |  |
| Quyền | Từ chối có giữ nguyên dữ liệu và không lộ thông tin không? |  |  |
| Tích hợp | Schema, lỗi, timeout, rate limit và phiên bản dependency đã rõ chưa? |  |  |
| Tích hợp | Sự kiện trùng, sai thứ tự hoặc payload không hợp lệ có được xử lý không? |  |  |
| Phục hồi | Lỗi trước/sau tác động và thất bại một phần đã được xem xét chưa? |  |  |
| Phục hồi | Retry, idempotency, đối soát và thao tác bù trừ đã rõ chưa? |  |  |
| Đồng thời | Cạnh tranh tài nguyên, lost update và bất biến đã được xem xét chưa? |  |  |
| Thời gian | Hết hạn, timezone, clock skew và thời điểm biên có liên quan không? |  |  |
| Cấu hình | Cấu hình mặc định, cờ tính năng và thay đổi cấu hình có ảnh hưởng không? |  |  |
| Tương thích | Client cũ, schema mới, migration và rollback có liên quan không? |  |  |
| Trải nghiệm | Người dùng hiểu trạng thái, lỗi và bước tiếp theo không? |  |  |
| Quan sát | Có mã tương quan, log an toàn và bằng chứng chẩn đoán không? |  |  |
| Truy vết | Mỗi test liên kết với yêu cầu, rule hoặc rủi ro nguồn chưa? |  |  |
| Thực thi | Dữ liệu, reset, môi trường và dependency có thể tái lập không? |  |  |

### 16.1. Quy ước trạng thái cho mẫu

Có thể dùng các giá trị sau:

- `APPLICABLE`: có liên quan và cần phân tích tiếp.
- `TEST_DESIGNED`: đã có test condition hoặc test case.
- `EXECUTED`: đã thực thi.
- `PASSED` / `FAILED`: kết quả thực thi.
- `BLOCKED`: chưa thể thực thi hoặc kết luận.
- `N/A`: không áp dụng, phải có lý do.
- `CLARIFY`: cần xác nhận yêu cầu hoặc oracle.

Không dùng `N/A` để che một tình huống khó tạo dữ liệu hoặc khó kiểm thử. Nếu có thể xảy ra nhưng chưa có môi trường, dùng `BLOCKED` và ghi cách giải quyết.

### 16.2. Trường thông tin cho mỗi mục

Với các mục quan trọng, lưu thêm:

- Checklist ID và phiên bản.
- Feature hoặc use case được rà soát.
- Requirement / rule / risk ID.
- Trạng thái áp dụng.
- Lý do áp dụng hoặc loại trừ.
- Test scenario và test case liên quan.
- Người xác nhận giả định hoặc quyết định.
- Kết quả, bằng chứng và ngày đánh giá.

## 17. Dùng checklist trong exploratory testing

Checklist cũng có thể làm nguồn gợi ý cho exploratory testing. Thay vì chạy một danh sách bước cố định, tester dùng prompt để khám phá một khu vực trong timebox, ghi lại hành động, quan sát và câu hỏi phát sinh.

### 17.1. Tạo charter khám phá

Một charter nên có:

- Mục tiêu khám phá.
- Khu vực hoặc luồng trong phạm vi.
- Nhóm rủi ro được ưu tiên.
- Dữ liệu và môi trường cần dùng.
- Thời lượng hoặc giới hạn phiên.
- Bằng chứng cần ghi nhận.

Ví dụ:

> Khám phá hành trình áp dụng mã ưu đãi để tìm lỗi tại ngưỡng, khi mã hết hạn, khi thay đổi giỏ và khi gửi lại thao tác. Ghi lại dữ liệu, trạng thái trước/sau và mọi khác biệt so với quy tắc đã xác nhận.

### 17.2. Ghi lại khám phá có cấu trúc

Trong phiên, ghi:

- Hành động hoặc chuỗi thao tác.
- Dữ liệu và trạng thái ban đầu.
- Kết quả quan sát.
- Quy tắc hoặc kỳ vọng bị vi phạm.
- Bằng chứng và bước tái lập.
- Câu hỏi hoặc rủi ro mới phát hiện.

Một phát hiện cần được chuyển thành test hồi quy khi đã xác định được điều kiện và expected result. Nếu chưa biết hành vi đúng, tạo issue hoặc câu hỏi cần làm rõ thay vì tự viết assertion.

### 17.3. Checklist không giới hạn khám phá

Trong exploratory testing, tester có thể đi theo tín hiệu mới phát hiện. Checklist giúp tránh quên nhóm rủi ro nhưng không nên ngăn việc theo đuổi một hành vi bất thường có giá trị. Sau phiên, cập nhật checklist hoặc test suite nếu phát hiện rủi ro mới.

## 18. Đánh giá chất lượng checklist

Checklist cần được duy trì như một tài sản sống. Một danh sách quá dài, trùng lặp hoặc xa ngữ cảnh có thể làm người dùng đánh dấu máy móc.

### 18.1. Câu hỏi có cụ thể và có thể hành động không?

Prompt “kiểm tra bảo mật” quá rộng. Có thể cụ thể hóa thành “người dùng A có thể đọc đơn thuộc người dùng B qua API bằng cách thay ID không?”. Prompt tốt giúp tester xác định dữ liệu và hành động tiếp theo.

### 18.2. Có phân biệt phổ quát và phụ thuộc ngữ cảnh không?

Một số câu hỏi thường có ích với nhiều sản phẩm, như dữ liệu sai hoặc quyền truy cập. Một số chỉ áp dụng khi có thanh toán, đồng bộ hoặc thời hạn. Gắn nhãn theo nhóm sản phẩm hoặc điều kiện áp dụng để tránh checklist phình lớn.

### 18.3. Có trùng lặp hoặc mâu thuẫn không?

Gộp các prompt cùng mục tiêu nhưng giữ các khác biệt tạo ra hành vi khác nhau. Ví dụ, “timeout trước tác động” và “timeout sau khi dependency đã thực hiện tác động” không nên gộp thành một câu hỏi chung vì expected result và rủi ro khác nhau.

### 18.4. Có liên kết với lỗi thực tế không?

Sau sự cố hoặc lỗi production, xem checklist có prompt nào có thể giúp phát hiện sớm không. Thêm câu hỏi đủ cụ thể và liên kết với test hồi quy. Không thêm một dòng quá hẹp chỉ để mô tả đúng một bug nếu nó không giúp nhận diện một nhóm rủi ro có thể tái diễn.

### 18.5. Có tiêu chí để loại bỏ mục lỗi thời không?

Khi kiến trúc hoặc sản phẩm thay đổi, một số prompt không còn áp dụng. Review định kỳ, ghi phiên bản và chủ sở hữu. Loại hoặc điều chỉnh mục đã lỗi thời theo quy trình quản lý checklist.

## 19. Lỗi thường gặp khi dùng checklist

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi checklist là đặc tả | Tự tạo expected result không có căn cứ | Xác nhận quy tắc từ nguồn có thẩm quyền |
| Đánh dấu tất cả mục là đã kiểm tra sau khi đọc | Nhầm review với test coverage | Phân biệt reviewed, designed, executed và passed |
| Chuyển mọi prompt thành một test | Suite dài, trùng lặp và thiếu trọng tâm | Nhóm theo mục tiêu, rule và rủi ro |
| Bỏ qua mục vì khó tạo dữ liệu | Che giấu khoảng trống môi trường | Ghi blocked và kế hoạch tạo fixture |
| Dùng một checklist giống nhau cho mọi sản phẩm | Nhiều mục không liên quan, tester đánh dấu máy móc | Tailor theo loại chức năng và ranh giới hệ thống |
| Chỉ dùng happy path | Bỏ sót nhánh từ chối, gián đoạn và phục hồi | Dùng prompt để tìm điểm quyết định và lỗi |
| Không ghi lý do N/A | Không thể review quyết định loại trừ | Ghi phạm vi và căn cứ không áp dụng |
| Chỉ ưu tiên theo tần suất | Bỏ sót lỗi hiếm nhưng hậu quả nghiêm trọng | Kết hợp tác động, khả năng và khả năng phục hồi |
| Không cập nhật sau sự cố | Checklist không học từ lỗi đã xảy ra | Bổ sung prompt và regression test có căn cứ |
| Không liên kết với nguồn | Khó chứng minh vì sao test tồn tại | Gắn requirement, rule hoặc risk ID |
| Coi checklist hoàn tất là release an toàn | Bỏ qua kết quả test và rủi ro còn lại | Đánh giá bằng chứng, defect và tiêu chí release riêng |

## 20. Checklist cuối cùng cho người thiết kế test

Trước khi kết thúc phân tích một tính năng, hãy tự hỏi:

- [ ] Tôi đã hiểu mục tiêu người dùng, phạm vi và hậu điều kiện chưa?
- [ ] Tôi đã phân biệt yêu cầu xác nhận, giả định và điểm chưa rõ chưa?
- [ ] Tôi đã xem xét dữ liệu hợp lệ, không hợp lệ, thiếu, dư và giá trị biên chưa?
- [ ] Tôi đã tìm các quy tắc chấp nhận, từ chối, ngoại lệ và tương tác điều kiện chưa?
- [ ] Tôi đã xem xét trạng thái, chuyển tiếp hợp lệ và không hợp lệ chưa?
- [ ] Tôi đã xem xét vai trò, quyền trên đối tượng và dữ liệu nhạy cảm chưa?
- [ ] Tôi đã xem xét lỗi dependency, timeout trước/sau tác động và thất bại một phần chưa?
- [ ] Tôi đã xem xét retry, idempotency, sự kiện trùng và phục hồi chưa?
- [ ] Tôi đã xem xét thời gian, đồng thời và thứ tự sự kiện khi có liên quan chưa?
- [ ] Tôi đã xem xét cấu hình, tương thích và khác biệt môi trường theo phạm vi hỗ trợ chưa?
- [ ] Tôi đã xem xét trạng thái giao diện, khả năng tiếp tục và thông tin chẩn đoán chưa?
- [ ] Mỗi rủi ro quan trọng đã được chuyển thành test condition, dữ liệu và oracle chưa?
- [ ] Expected result có nguồn độc lập và assertion đủ phân biệt đúng/sai chưa?
- [ ] Mỗi test có liên kết đến yêu cầu, rule hoặc rủi ro chưa?
- [ ] Mục không áp dụng, blocked hoặc cần làm rõ có lý do và người phụ trách chưa?
- [ ] Các rủi ro còn lại đã được báo cáo để quyết định phù hợp chưa?

Checklist giúp nhớ những câu hỏi quan trọng trong thiết kế test, nhưng chất lượng đến từ cách người kiểm thử hiểu câu trả lời và chuyển chúng thành bằng chứng. Hãy dùng danh sách để mở rộng phân tích, loại mục không phù hợp bằng lý do rõ ràng, đào sâu nơi có rủi ro cao và giữ truy vết từ nguồn đến test. Một checklist được hoàn thành không tự chứng minh sản phẩm an toàn; test case có oracle tốt, kết quả thực thi đáng tin và rủi ro còn lại được nhìn nhận trung thực mới tạo nên cơ sở đánh giá.
