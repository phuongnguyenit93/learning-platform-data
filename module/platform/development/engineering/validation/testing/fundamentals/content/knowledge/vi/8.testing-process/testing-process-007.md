# Thực thi, ghi nhận kết quả và thu thập bằng chứng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuẩn bị dữ liệu, môi trường, phiên bản và điều kiện vào trước khi chạy một ca kiểm thử.
2. Thực thi đúng các bước, đối chiếu kết quả thực tế với kết quả mong đợi và ghi nhận trạng thái có căn cứ.
3. Thu thập bằng chứng phù hợp từ giao diện, API, log, cơ sở dữ liệu và công cụ kiểm thử.
4. Viết báo cáo kết quả và defect đủ thông tin để người khác hiểu, tái hiện và điều tra.
5. Phân biệt retest với regression test, xử lý trường hợp bị chặn hoặc không ổn định, và tổng hợp tình hình thực thi một cách trung thực.

## 1. Thực thi kiểm thử tạo ra bằng chứng như thế nào?

Thiết kế một ca kiểm thử (test case) mới mô tả **điều cần kiểm tra**: tiền điều kiện, dữ liệu, thao tác và kết quả mong đợi. Thực thi kiểm thử (test execution) là quá trình đưa ca đó vào một môi trường xác định, thực hiện thao tác và quan sát điều hệ thống thực sự làm.

Ví dụ, một thư viện có chức năng cho thành viên mượn sách. Quy tắc đã được xác nhận cho tình huống minh họa:

- Một đầu sách có một bản đang sẵn sàng cho mượn.
- Thành viên có tài khoản đang hoạt động và chưa vượt giới hạn mượn.
- Khi mượn thành công, hệ thống tạo đúng một phiếu mượn, gắn đúng thành viên và bản sách, đồng thời chuyển bản sách sang trạng thái đang được mượn.
- Khi bản sách đã được mượn, yêu cầu tiếp theo phải bị từ chối và không tạo phiếu mượn mới.
- Nếu cùng một yêu cầu được gửi lại với cùng mã nhận diện, hệ thống không tạo phiếu mượn trùng.

Một test case có thể yêu cầu: “Thành viên A mượn bản sách B khi bản sách đang sẵn sàng”. Nhưng khi thực thi, người kiểm thử phải xác minh cả thông báo trên màn hình lẫn trạng thái phiếu mượn và bản sách ở phía hệ thống. Chỉ nhìn thấy chữ “Mượn thành công” chưa đủ chứng minh giao dịch đã được lưu đúng.

~~~mermaid
flowchart TD
    A["Chọn ca kiểm thử và mục tiêu"] --> B["Kiểm tra điều kiện vào"]
    B --> C{"Dữ liệu và môi trường sẵn sàng?"}
    C -->|"Chưa"| D["Ghi BLOCKED, nêu nguyên nhân"]
    C -->|"Rồi"| E["Thực hiện từng bước"]
    E --> F["Quan sát kết quả thực tế"]
    F --> G["Thu thập bằng chứng"]
    G --> H["So sánh với expected result"]
    H --> I{"Kết quả có đủ căn cứ?"}
    I -->|"Khớp"| J["PASS"]
    I -->|"Sai lệch"| K["FAIL và tạo/ liên kết defect"]
    I -->|"Chưa đủ"| L["INCONCLUSIVE hoặc điều tra thêm"]
    J --> M["Tổng hợp và truy vết"]
    K --> M
    L --> M
    D --> M
~~~

Quy trình này có thể lặp lại. Nếu một bước phát hiện dữ liệu chuẩn bị sai, người kiểm thử cần khôi phục tiền điều kiện và chạy lại. Nếu phát hiện yêu cầu mơ hồ, cần làm rõ oracle trước khi đánh giá PASS hay FAIL.

## 2. Phân biệt test case, test run và test result

Ba khái niệm này thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Test case** | Mô tả có thể tái sử dụng về mục tiêu, tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi. | TC-LIB-01: mượn thành công một bản sách đang sẵn sàng. |
| **Test run / test execution** | Một lần thực thi test case trong môi trường và bộ dữ liệu cụ thể. | Chạy TC-LIB-01 trên staging, bản dựng 2.4.1, lúc 10:15. |
| **Test result** | Trạng thái và kết quả quan sát của lần chạy. | PASS; có phiếu mượn L-9001 và bản sách chuyển sang ON_LOAN. |

Một test case có thể được chạy nhiều lần ở các bản dựng hoặc môi trường khác nhau. Vì thế, kết quả phải gắn với **lần chạy cụ thể**, không sửa nội dung test case để biến kết quả thực tế thành kết quả mong đợi.

Ví dụ, TC-LIB-01 có kết quả PASS ở bản dựng 2.4.1 nhưng FAIL ở bản dựng 2.4.2. Cả hai kết quả đều có giá trị lịch sử. Nếu chỉ lưu kết quả mới nhất, nhóm có thể mất dấu thời điểm hồi quy xuất hiện.

## 3. Chuẩn bị trước khi chạy

Một lần chạy đáng tin cậy bắt đầu từ việc xác nhận điều kiện đầu vào. Chuẩn bị thiếu có thể tạo ra lỗi giả, kết quả không lặp lại được hoặc dữ liệu thử làm ảnh hưởng lần chạy sau.

### 3.1. Xác nhận phạm vi và tiêu chí

Trước tiên, xác định:

- Ca kiểm thử thuộc yêu cầu, quy tắc hoặc rủi ro nào.
- Phiên bản ứng dụng và thành phần nào nằm trong phạm vi.
- Điều kiện nào phải đúng trước khi chạy.
- Kết quả mong đợi được lấy từ tài liệu hoặc nguồn nào.
- Cần quan sát ở đâu để chứng minh kết quả: giao diện, API, phiếu mượn, trạng thái bản sách hay log.
- Trường hợp nào được coi là PASS, FAIL, BLOCKED hoặc chưa thể kết luận.

Nếu yêu cầu nói “mượn nhanh chóng” nhưng không có ngưỡng thời gian, người kiểm thử chưa thể tự đặt một con số rồi coi đó là tiêu chí đã được phê duyệt. Cần yêu cầu chủ sản phẩm xác định điều kiện đo và ngưỡng chấp nhận.

### 3.2. Kiểm tra môi trường và phiên bản

Ghi lại các thông tin có thể ảnh hưởng đến kết quả:

| Nhóm thông tin | Ví dụ cần ghi |
| --- | --- |
| Ứng dụng | Tên dịch vụ, phiên bản hoặc build number, commit/release identifier nếu có. |
| Môi trường | Local, test, staging; địa chỉ môi trường theo quy ước nội bộ. |
| Thành phần phụ thuộc | Phiên bản API, dịch vụ danh mục sách, dịch vụ thành viên, cơ sở dữ liệu hoặc hàng đợi liên quan. |
| Thiết bị và trình duyệt | Hệ điều hành, loại thiết bị, trình duyệt và phiên bản khi chúng ảnh hưởng kết quả. |
| Cấu hình | Feature flag, giới hạn mượn, múi giờ, cấu hình tích hợp hoặc dữ liệu giả lập. |
| Thời điểm | Ngày giờ và múi giờ; đặc biệt quan trọng với hạn mượn, thời gian hết hạn và tác vụ định kỳ. |

Không ghi chung chung “đã test trên staging” nếu nhiều bản dựng hoặc cấu hình khác nhau cùng tồn tại. Khi một defect chỉ xuất hiện trên một phiên bản API hoặc một trình duyệt, thông tin môi trường giúp khoanh vùng nhanh hơn.

### 3.3. Chuẩn bị và cô lập dữ liệu

Với tình huống mượn sách, dữ liệu trước khi chạy TC-LIB-01 có thể gồm:

| Đối tượng | Trạng thái cần chuẩn bị |
| --- | --- |
| Thành viên A | Tài khoản hoạt động, đăng nhập được, chưa vượt giới hạn mượn. |
| Bản sách B | Đang sẵn sàng cho mượn, chưa gắn với phiếu mượn đang hiệu lực. |
| Phiếu mượn của A | Không có phiếu nào cho bản sách B. |
| Môi trường | Các dịch vụ thành viên, danh mục và lưu phiếu mượn có thể truy cập. |

Trước khi chạy, xác minh trạng thái thật từ nguồn dữ liệu được phép truy cập. Không chỉ dựa vào dữ liệu hiển thị trên một trang có thể dùng cache.

Sau khi chạy, xác định cách dọn dẹp hoặc hoàn nguyên dữ liệu. Nếu không thể xóa lịch sử nghiệp vụ, có thể dùng tài khoản và bản sách thử riêng, hoặc quy trình reset được phê duyệt. Không tùy tiện sửa dữ liệu trực tiếp trong cơ sở dữ liệu nếu việc đó làm mất dấu vết hoặc phá vỡ tính nhất quán.

**Nguyên tắc quan trọng:** mỗi lần chạy cần có dữ liệu đủ độc lập để kết quả không bị ảnh hưởng bởi lần chạy trước. Với kiểm thử đồng thời, cần ghi rõ số bản sách và số yêu cầu tham gia; không để một tác vụ nền ngoài dự kiến thay đổi dữ liệu giữa chừng.

### 3.4. Kiểm tra điều kiện vào (entry criteria)

Điều kiện vào là những điều kiện cần có trước khi bắt đầu một hoạt động kiểm thử. Ví dụ:

- Bản dựng đúng đã được triển khai và có thể truy cập.
- Dịch vụ phụ thuộc cần thiết đang hoạt động.
- Tài khoản và dữ liệu thử đã được chuẩn bị.
- Quy tắc và kết quả mong đợi đã đủ rõ.
- Công cụ thu thập bằng chứng có thể hoạt động.
- Không có đợt triển khai hoặc tác vụ bảo trì làm thay đổi môi trường trong lúc chạy.

Nếu điều kiện thiết yếu chưa đáp ứng, ghi BLOCKED với nguyên nhân cụ thể. Không chạy bằng một môi trường khác rồi gắn kết quả đó cho bản dựng đang được yêu cầu kiểm tra.

## 4. Thực thi test case một cách có kiểm soát

### 4.1. Đọc lại ca kiểm thử trước khi thao tác

Trước mỗi lần chạy:

1. Xác nhận ID và phiên bản test case.
2. Đọc mục tiêu và quy tắc cần kiểm tra.
3. Kiểm tra tiền điều kiện và dữ liệu thực tế.
4. Xác nhận môi trường, build và tài khoản.
5. Chuẩn bị điểm quan sát và nơi lưu bằng chứng.
6. Thực hiện đúng trình tự đã mô tả; ghi nhận mọi sai khác so với quy trình dự kiến.

Nếu người chạy phải tự đoán một bước, đó có thể là dấu hiệu test case chưa đủ rõ. Ghi lại điểm mơ hồ và đề xuất cập nhật sau khi xác nhận với người sở hữu yêu cầu; không tự âm thầm thay đổi kỳ vọng trong lúc chạy.

### 4.2. Ghi nhận từng bước và kết quả thực tế

Ví dụ TC-LIB-01:

| Trường | Nội dung |
| --- | --- |
| Mục tiêu | Xác minh thành viên hợp lệ có thể mượn một bản sách đang sẵn sàng. |
| Tiền điều kiện | A đăng nhập; A chưa vượt giới hạn; B đang AVAILABLE; chưa có phiếu mượn hiệu lực cho B. |
| Bước 1 | Mở trang chi tiết bản sách B. |
| Mong đợi 1 | Trang hiển thị B đang sẵn sàng cho mượn. |
| Thực tế 1 | Ghi trạng thái và ảnh/chứng cứ quan sát được. |
| Bước 2 | Chọn Mượn và xác nhận thao tác. |
| Mong đợi 2 | Hệ thống trả xác nhận và mã phiếu mượn. |
| Thực tế 2 | Ghi thông báo, mã trả về, thời điểm và phản hồi API nếu có. |
| Bước 3 | Mở phiếu mượn và kiểm tra trạng thái bản sách. |
| Mong đợi 3 | Có đúng một phiếu gắn A với B; B chuyển sang ON_LOAN. |
| Thực tế 3 | Đối chiếu dữ liệu ở nguồn có thẩm quyền. |

Không viết kết quả thực tế theo kiểu “đúng như mong đợi” nếu chưa mô tả điều đã quan sát. Một ghi nhận tốt giúp người khác hiểu tại sao người chạy đánh giá PASS.

### 4.3. Phân biệt kết quả quan sát với suy luận

Ví dụ:

- **Quan sát:** màn hình hiển thị “Mượn thành công” và mã phiếu L-9001.
- **Quan sát:** API trả mã phiếu L-9001, trạng thái CONFIRMED.
- **Quan sát:** nguồn dữ liệu được phép truy cập có một phiếu L-9001 gắn đúng thành viên A và bản sách B.
- **Suy luận có căn cứ:** các điều kiện của TC-LIB-01 được đáp ứng.

Nếu chỉ có quan sát thứ nhất, chưa thể kết luận dữ liệu đã được lưu đúng. Trong báo cáo, nên viết rõ “đã quan sát” và “đã suy ra” để tránh biến giả thuyết thành sự thật.

## 5. Chọn trạng thái kết quả đúng

Tên trạng thái có thể khác giữa các công cụ quản lý kiểm thử, nhưng ý nghĩa cần nhất quán trong nhóm.

| Trạng thái | Khi nào sử dụng | Ví dụ |
| --- | --- | --- |
| **PASS** | Đã chạy đủ điều kiện; kết quả thực tế khớp toàn bộ tiêu chí cần kiểm tra và có bằng chứng phù hợp. | Có đúng một phiếu mượn, bản sách chuyển ON_LOAN và dữ liệu khớp. |
| **FAIL** | Có sai lệch đã xác minh giữa kết quả thực tế và kỳ vọng. | Giao diện báo thành công nhưng không có phiếu mượn được lưu. |
| **BLOCKED** | Không thể thực thi hoặc đánh giá vì thiếu điều kiện thiết yếu. | Dịch vụ đăng nhập của môi trường test không hoạt động. |
| **NOT RUN** | Ca chưa được thực thi. | Ca kiểm thử nằm trong kế hoạch nhưng chưa đến lượt chạy. |
| **INCONCLUSIVE** | Đã chạy nhưng bằng chứng không đủ tin cậy để quyết định PASS hay FAIL. | Log bị mất, không xác định được request đã commit hay chưa. |
| **SKIPPED** | Ca được chủ động bỏ qua theo quyết định có ghi nhận. | Ca chỉ áp dụng cho thiết bị không nằm trong phạm vi phát hành hiện tại. |

Không nên dùng BLOCKED thay cho FAIL khi đã quan sát được hành vi sai. Ví dụ, nếu API trả thành công nhưng dữ liệu lưu có phiếu trùng, đó là FAIL; việc khó truy cập log bổ sung không làm biến mất sai lệch đã có bằng chứng.

Tương tự, không dùng PASS để làm đẹp báo cáo khi ca chưa chạy hoặc chỉ kiểm tra được một phần điều kiện. Nếu ca có nhiều tiêu chí và chỉ một số tiêu chí được quan sát, ghi rõ phần chưa kiểm tra và xử lý theo quy ước trạng thái của nhóm.

## 6. Thu thập bằng chứng kiểm thử

**Bằng chứng kiểm thử (test evidence)** là dữ liệu, hiện vật hoặc thông tin ghi nhận hỗ trợ việc đánh giá kết quả thực thi. Bằng chứng giúp trả lời: điều gì đã xảy ra, trong môi trường nào, với dữ liệu nào, vào thời điểm nào và vì sao kết luận được đưa ra.

### 6.1. Các loại bằng chứng thường gặp

| Loại bằng chứng | Thường hỗ trợ xác minh điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| Ảnh chụp màn hình | Nội dung, trạng thái và thông báo người dùng nhìn thấy. | Không chứng minh dữ liệu backend đã được lưu đúng. |
| Video thao tác | Trình tự hành động và biểu hiện giao diện theo thời gian. | Khó quan sát chi tiết request hoặc trạng thái lưu; cần ghi thời điểm. |
| API request/response | Dữ liệu gửi, phản hồi, mã trạng thái, mã tương quan. | Phản hồi thành công chưa luôn chứng minh giao dịch đã bền vững. |
| Log ứng dụng | Nhánh xử lý, lỗi, cảnh báo và mã tương quan. | Log có thể thiếu, trễ hoặc không phản ánh toàn bộ trạng thái. |
| Truy vấn dữ liệu được cấp quyền | Bản ghi, trạng thái và quan hệ sau thao tác. | Cần biết nguồn dữ liệu có thẩm quyền và thời điểm đọc phù hợp. |
| Log công cụ tự động | Bước đã chạy, assertion, lỗi và thời lượng. | Assertion chỉ có giá trị nếu kiểm tra đúng điều kiện cần thiết. |
| Trace/metrics | Đường đi qua dịch vụ, thời gian và lỗi ở các thành phần. | Có thể cần ghép với request ID và dữ liệu nghiệp vụ. |

Không phải ca nào cũng cần mọi loại bằng chứng. Chọn loại phù hợp với khẳng định cần chứng minh. Để xác minh thông báo hiển thị, ảnh chụp có thể đủ. Để xác minh không tạo phiếu trùng, cần điểm quan sát dữ liệu hoặc cơ chế kiểm chứng tương đương.

### 6.2. Một gói bằng chứng tối thiểu

Với một lần chạy có kết quả quan trọng, gói bằng chứng thường nên có:

1. **Nhận diện lần chạy:** run ID, test case ID, người thực thi hoặc tác nhân tự động.
2. **Thời gian:** thời điểm bắt đầu/kết thúc, múi giờ hoặc quy ước thời gian.
3. **Môi trường:** build, cấu hình, thiết bị/trình duyệt và dịch vụ liên quan.
4. **Dữ liệu:** định danh dữ liệu thử, tiền điều kiện đã xác minh và các giá trị đầu vào.
5. **Kết quả:** expected result, actual result và trạng thái cuối.
6. **Hiện vật:** ảnh, log, request/response, trace hoặc tham chiếu đến nguồn dữ liệu.
7. **Liên kết:** yêu cầu, quy tắc, defect hoặc lần chạy trước có liên quan.

Tên tệp bằng chứng nên có quy ước để tìm lại được, ví dụ: mã test case, run ID, thời điểm và loại hiện vật. Không dùng tên chung như screenshot-final.png cho nhiều lần chạy vì rất dễ ghi đè hoặc nhầm bằng chứng.

### 6.3. Giữ bằng chứng có ngữ cảnh và toàn vẹn

- Ghi nhận bằng chứng gần thời điểm thực thi; tránh chụp lại sau khi trạng thái đã thay đổi.
- Không cắt bỏ phần thông tin cần thiết để hiểu lỗi. Nếu cần che dữ liệu, giữ đủ ngữ cảnh kỹ thuật nhưng loại bỏ phần nhạy cảm.
- Giữ liên kết giữa ảnh, request, log và run ID để người điều tra ghép đúng một lần chạy.
- Không chỉnh sửa nội dung log hoặc ảnh theo cách làm thay đổi ý nghĩa. Nếu tạo bản đã che dữ liệu, giữ nguyên bản gốc trong nơi lưu trữ được kiểm soát theo chính sách và ghi rõ bản đã xử lý.
- Ghi rõ nguồn và thời điểm lấy dữ liệu; một ảnh không có môi trường hoặc thời gian có thể khó sử dụng.
- Chỉ lưu bằng chứng ở nơi được phép; không đưa mật khẩu, token, cookie, khóa truy cập hoặc dữ liệu cá nhân không cần thiết vào báo cáo.

Khi cần chia sẻ log hoặc ảnh cho nhóm khác, kiểm tra và loại bỏ thông tin xác thực, dữ liệu cá nhân và dữ liệu thật không thuộc phạm vi. Bằng chứng phải đủ để điều tra nhưng chỉ chứa thông tin cần thiết.

## 7. Đối chiếu expected result và actual result

Một lần chạy được đánh giá bằng cách so sánh **kết quả mong đợi (expected result)** với **kết quả thực tế (actual result)** tại đúng điểm quan sát.

Ví dụ với TC-LIB-02: bản sách B đang ON_LOAN, thành viên C gửi yêu cầu mượn.

| Điểm kiểm tra | Mong đợi | Thực tế giả định | Đánh giá |
| --- | --- | --- | --- |
| Phản hồi API | Từ chối vì bản sách không sẵn sàng | API trả lỗi không thể mượn | Khớp nếu mã/lý do theo hợp đồng |
| Phiếu mượn mới | Không tạo phiếu mới | Không có phiếu mới | Khớp |
| Trạng thái bản sách | Vẫn ON_LOAN | Vẫn ON_LOAN | Khớp |
| Thông báo giao diện | Giải thích bản sách đang được mượn | Hiển thị “Không thể mượn sách” | Có thể chưa khớp nếu tiêu chí yêu cầu thông báo cụ thể |

Nếu tiêu chí chấp nhận chỉ yêu cầu người dùng biết thao tác thất bại, thông báo tổng quát có thể đạt. Nếu tiêu chí yêu cầu lý do cụ thể, thông báo chung là sai lệch. Người kiểm thử không nên tự nới lỏng tiêu chí sau khi nhìn thấy kết quả.

### 7.1. Kiểm tra từng assertion, không chỉ kết quả cuối

Một ca có thể chứa nhiều assertion:

- Phản hồi có trạng thái phù hợp.
- Mã phiếu có định dạng hợp lệ.
- Phiếu gắn đúng thành viên và bản sách.
- Bản sách chuyển đúng trạng thái.
- Không phát sinh phiếu thứ hai.

Nếu chỉ assertion đầu tiên PASS, không được đánh dấu cả ca PASS khi các điều kiện còn lại chưa kiểm tra. Công cụ tự động đôi khi dừng ngay ở assertion đầu tiên bị lỗi; báo cáo cần cho biết những bước sau chưa được thực thi.

### 7.2. Phân biệt lỗi sản phẩm và lỗi của lần chạy

Một ca có thể thất bại vì:

- **Defect sản phẩm:** logic sai, dữ liệu không nhất quán, phản hồi không theo hợp đồng.
- **Vấn đề môi trường:** dịch vụ test ngừng hoạt động, cấu hình sai hoặc dữ liệu dùng chung bị thay đổi.
- **Sai sót thao tác:** người chạy nhập nhầm dữ liệu hoặc không tuân thủ bước.
- **Vấn đề công cụ:** script sai selector, hết thời gian chờ quá ngắn hoặc không lưu được artifact.
- **Yêu cầu/oracle chưa rõ:** kỳ vọng mâu thuẫn hoặc thiếu điều kiện.

Không phải mọi lần chạy không PASS đều là defect sản phẩm. Nhưng cần ghi nhận sự cố thực thi để nhóm có thể xử lý; không âm thầm bỏ lần chạy rồi chạy lại cho tới khi xanh mà không lưu lịch sử.

## 8. Ghi nhận và báo cáo defect

Khi đã xác minh có sai lệch so với yêu cầu, hãy tạo báo cáo defect có thể tái hiện.

### 8.1. Các trường thông tin hữu ích

| Trường | Nội dung cần ghi |
| --- | --- |
| Tiêu đề | Tóm tắt hành vi sai, đối tượng và điều kiện nổi bật. |
| Mã liên kết | Test case ID, run ID, yêu cầu/quy tắc liên quan. |
| Môi trường | Build, môi trường, thiết bị, trình duyệt, cấu hình. |
| Tiền điều kiện | Dữ liệu và trạng thái ban đầu đã xác minh. |
| Bước tái hiện | Các thao tác theo đúng thứ tự, đủ cụ thể để lặp lại. |
| Mong đợi | Trích hoặc diễn giải chính xác tiêu chí đã được phê duyệt. |
| Thực tế | Điều quan sát được, gồm mã phản hồi, trạng thái và giá trị cụ thể. |
| Tần suất | Luôn xảy ra, thỉnh thoảng, hoặc chỉ tái hiện theo điều kiện cụ thể. |
| Bằng chứng | Ảnh, video, log, request ID, trace hoặc dữ liệu sau thao tác. |
| Mức độ | Severity và priority theo quy ước của nhóm. |

Ví dụ defect dựa trên một kết quả giả định:

> **Tiêu đề:** [Mượn sách] API báo mượn thành công nhưng không tạo phiếu mượn  
> **Môi trường:** Staging, build 2.4.2, API lending v1  
> **Tiền điều kiện:** Thành viên A hoạt động; bản sách B ở trạng thái AVAILABLE; chưa có phiếu mượn hiệu lực cho B  
> **Bước tái hiện:** Đăng nhập A; mở chi tiết B; gửi yêu cầu mượn; mở danh sách phiếu mượn của A  
> **Mong đợi:** Một phiếu mượn mới gắn A với B; B chuyển sang ON_LOAN; phản hồi trả mã phiếu  
> **Thực tế:** API trả thành công và mã tham chiếu R-8102, nhưng không tìm thấy phiếu mượn tương ứng; B vẫn AVAILABLE  
> **Bằng chứng:** run ID, request ID, phản hồi API đã che thông tin xác thực, log theo mã tương quan và trạng thái dữ liệu trước/sau  
> **Liên kết:** TC-LIB-01, quy tắc tạo phiếu mượn

Đây là ví dụ minh họa, không phải defect đã được phát hiện ở một hệ thống thật. Báo cáo ghi điều đã quan sát; không vội kết luận nguyên nhân là lỗi transaction hay lỗi cơ sở dữ liệu trước khi điều tra.

### 8.2. Severity và priority

- **Severity (mức độ nghiêm trọng)** mô tả ảnh hưởng của defect tới người dùng, dữ liệu, hoạt động hoặc yêu cầu.
- **Priority (mức độ ưu tiên)** mô tả mức cấp thiết cần xử lý theo kế hoạch, thời điểm phát hành và nguồn lực.

Một lỗi nghiêm trọng có thể được ưu tiên xử lý ngay. Một lỗi ít nghiêm trọng nhưng xuất hiện ở luồng chính trước ngày phát hành cũng có thể được nâng priority. Cần theo quy ước của tổ chức, không tự gán nhãn chỉ dựa vào cảm giác.

### 8.3. Triage và theo dõi vòng đời defect

Khi nhận báo cáo, nhóm thường:

1. Kiểm tra báo cáo có đủ thông tin và bằng chứng không.
2. Xác nhận có thể tái hiện trên môi trường phù hợp.
3. Phân loại nguồn gốc: sản phẩm, môi trường, dữ liệu, công cụ hay yêu cầu.
4. Đánh giá tác động và mức ưu tiên.
5. Giao người xử lý, theo dõi trạng thái và bản dựng sửa lỗi.
6. Chạy retest và kiểm thử hồi quy liên quan trước khi đóng defect.

Nếu không tái hiện được, không nên tự động đóng lỗi là “không hợp lệ”. Cần xem lại môi trường, thời điểm, dữ liệu, tính ngẫu nhiên và chất lượng bằng chứng; có thể yêu cầu bổ sung thông tin hoặc theo dõi thêm.

## 9. Retest, regression và kiểm tra lại sau sửa lỗi

Hai hoạt động thường bị nhầm:

| Hoạt động | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Retest (kiểm thử xác nhận sửa lỗi)** | Lỗi cụ thể đã được sửa chưa? | Chạy lại đúng TC-LIB-01 từng tạo ra defect trên bản dựng đã sửa. |
| **Regression test (kiểm thử hồi quy)** | Thay đổi có làm hỏng hành vi khác vốn đang đúng không? | Chạy TC-LIB-02, kiểm tra từ chối khi bản sách đã được mượn, và ca gửi lại request. |

Quy trình đề xuất:

1. Xác nhận bản dựng chứa bản sửa và môi trường đã triển khai đúng phiên bản.
2. Kiểm tra dữ liệu đầu vào đã được reset về điều kiện tái hiện defect.
3. Chạy lại ca gốc và đối chiếu đúng tiêu chí đã thất bại trước đó.
4. Nếu PASS, lưu bằng chứng mới và liên kết với defect; không xóa kết quả FAIL cũ.
5. Chạy các ca hồi quy liên quan theo phạm vi ảnh hưởng của bản sửa.
6. Nếu vẫn FAIL, bổ sung bằng chứng mới và cập nhật defect; nếu môi trường không hợp lệ, ghi BLOCKED thay vì tuyên bố bản sửa sai.

Retest PASS không đồng nghĩa toàn bộ hệ thống đã ổn định. Nó chỉ xác nhận điều kiện cụ thể được kiểm tra đã đạt trên bản dựng và môi trường đó.

## 10. Xử lý kiểm thử không ổn định và chạy lại

Một test không ổn định (flaky test) có thể lúc PASS, lúc FAIL với cùng mã và dữ liệu tưởng như giống nhau. Nguyên nhân có thể là thời gian chờ, thứ tự xử lý bất đồng bộ, dữ liệu dùng chung, phụ thuộc mạng, tác vụ nền hoặc lỗi đồng bộ.

Khi gặp kết quả không ổn định:

- Giữ lại log và bằng chứng của lần FAIL đầu tiên.
- Ghi rõ điều kiện và số lần lặp; không chỉ lưu lần cuối cùng PASS.
- Xác định dữ liệu có bị chia sẻ giữa các ca hoặc bị tác vụ nền thay đổi không.
- Kiểm tra đồng hồ, độ trễ, timeout, thứ tự sự kiện và trạng thái phụ thuộc.
- Tách vấn đề môi trường/công cụ khỏi defect sản phẩm bằng thử nghiệm có kiểm soát.
- Chỉ chạy lại theo chính sách đã định; ghi rõ mỗi lần chạy là một run riêng.

Chạy lại nhiều lần rồi chỉ báo lần PASS cuối có thể che giấu defect thực tế. Nếu sản phẩm chỉ lỗi trong một tỷ lệ nhỏ lần chạy, tỷ lệ đó vẫn có ý nghĩa và cần được điều tra.

## 11. Tổng hợp kết quả thực thi và báo cáo kiểm thử

### 11.1. Chỉ số cần đọc cùng mẫu số

Một báo cáo vòng chạy có thể tổng hợp:

| Chỉ số | Cách hiểu |
| --- | --- |
| Tổng số ca trong phạm vi | Số test case được lập kế hoạch cho vòng chạy. |
| Đã thực thi | Số ca đã có ít nhất một lần chạy được ghi nhận. |
| PASS / FAIL | Số ca có kết quả tương ứng trong phạm vi và quy ước báo cáo đã nêu. |
| BLOCKED / NOT RUN / SKIPPED | Phần chưa cung cấp bằng chứng PASS/FAIL và lý do. |
| Defect mới / đang mở / đã xác nhận sửa | Tình hình sai lệch cần xử lý. |
| Bao phủ yêu cầu/rủi ro | Quy tắc và rủi ro có test, đã chạy và có bằng chứng phù hợp. |

Ví dụ: 40 ca trong kế hoạch; 32 đã chạy; 25 PASS, 7 FAIL; 3 BLOCKED; 5 NOT RUN. Khi đó:

- Tỷ lệ thực thi trên kế hoạch = 32/40 = **80%**.
- Tỷ lệ PASS trong số đã thực thi = 25/32 ≈ **78,1%**.
- 8 ca chưa thực thi; trong đó 3 BLOCKED và 5 NOT RUN.

Không tính BLOCKED hoặc NOT RUN thành PASS. Cũng không diễn giải 78,1% PASS là “chất lượng phần mềm đạt 78,1%”. Tỷ lệ này chỉ mô tả kết quả trong tập ca và lần chạy được báo cáo; mức bao phủ yêu cầu, mức độ rủi ro và chất lượng bằng chứng cần được đọc riêng.

### 11.2. Mẫu tóm tắt vòng kiểm thử

Một báo cáo ngắn có thể gồm:

**Phạm vi:** chức năng mượn sách và cập nhật trạng thái bản sách.  
**Bản dựng/môi trường:** build, staging, dịch vụ liên quan.  
**Kết quả:** tổng ca, đã chạy, PASS, FAIL, BLOCKED, NOT RUN.  
**Defect nổi bật:** tiêu đề, mức độ, trạng thái xử lý và liên kết bằng chứng.  
**Rủi ro còn lại:** quy tắc chưa được kiểm tra, môi trường không ổn định, điểm quan sát chưa đủ.  
**Đề xuất:** điều cần sửa, ca cần retest/regression, quyết định cần chủ sản phẩm hoặc quản lý phát hành xác nhận.

Kết luận phải nêu phạm vi và giới hạn. Ví dụ: “Trong vòng chạy trên build 2.4.2, các ca mượn thành công và từ chối cơ bản đã được thực thi; còn hai ca kiểm tra đồng thời bị BLOCKED do môi trường không cung cấp dữ liệu độc lập. Chưa có đủ bằng chứng để kết luận về giới hạn mượn trong tình huống cạnh tranh.”

### 11.3. Điều kiện kết thúc (exit criteria)

Điều kiện kết thúc là tiêu chí được thống nhất để quyết định hoạt động kiểm thử có thể kết thúc hoặc chuyển sang quyết định phát hành. Ví dụ:

- Các ca rủi ro cao đã chạy và có kết quả được ghi nhận.
- Không còn defect mức nghiêm trọng chưa được xử lý, hoặc rủi ro đã được người có thẩm quyền chấp nhận.
- Các ca BLOCKED/NOT RUN có lý do và phương án xử lý.
- Bằng chứng quan trọng được lưu và liên kết với run/defect.
- Mức bao phủ và rủi ro còn lại được báo cáo.

Không có một điều kiện kết thúc duy nhất cho mọi dự án. Người kiểm thử cung cấp bằng chứng; quyết định chấp nhận rủi ro hoặc phát hành thuộc trách nhiệm của vai trò được tổ chức giao.

## 12. Những lỗi thường gặp khi thực thi và ghi nhận

| Cách làm dễ gây sai lệch | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chạy ca khi chưa kiểm tra tiền điều kiện | Kết quả không phản ánh mục tiêu cần kiểm thử. | Xác minh dữ liệu và trạng thái trước mỗi run. |
| Chỉ chụp màn hình thông báo thành công | Không chứng minh dữ liệu đã lưu đúng. | Chọn thêm API/log/dữ liệu theo khẳng định cần kiểm tra. |
| Ghi “PASS” mà không có actual result | Người khác không thể đánh giá căn cứ. | Ghi kết quả quan sát và liên kết bằng chứng. |
| Gộp nhiều lần chạy vào một bản ghi | Mất lịch sử và khó nhận diện flaky test. | Mỗi lần thực thi có run ID và kết quả riêng. |
| Chỉ lưu lần chạy lại thành công | Che mất lần FAIL ban đầu. | Giữ tất cả kết quả và lý do chạy lại. |
| Dùng BLOCKED cho một sai lệch đã quan sát | Làm sai báo cáo chất lượng. | Dùng FAIL khi có sai lệch; BLOCKED khi không thể thực thi/đánh giá. |
| Đóng defect ngay sau khi retest PASS | Có thể bỏ sót tác động phụ của bản sửa. | Chạy regression theo rủi ro trước khi đóng. |
| Đưa token hoặc dữ liệu thật vào ảnh/log | Tạo rủi ro lộ thông tin. | Che thông tin, lưu ở nơi được phép, chỉ giữ dữ liệu cần thiết. |
| Báo tỷ lệ PASS như điểm chất lượng | Gây hiểu nhầm về phạm vi và mức bao phủ. | Nêu mẫu số, trạng thái chưa chạy và rủi ro còn lại. |

## 13. Bài tập thực hành

### Bài tập 1 — Xác định trạng thái lần chạy

TC-LIB-01 yêu cầu tạo đúng một phiếu mượn và chuyển bản sách sang ON_LOAN. API trả thành công, giao diện hiện mã phiếu, nhưng nguồn dữ liệu được cấp quyền không truy cập được do dịch vụ dữ liệu đang bảo trì. Bạn ghi trạng thái nào và cần làm gì tiếp?

**Gợi ý tự đối chiếu:** Chưa đủ bằng chứng cho toàn bộ tiêu chí. Nếu không thể quan sát phần dữ liệu thiết yếu vì phụ thuộc môi trường, ghi BLOCKED hoặc INCONCLUSIVE theo quy ước nhóm; nêu rõ phần đã quan sát và phần chưa xác minh. Không đánh dấu PASS chỉ dựa vào thông báo.

### Bài tập 2 — Phân biệt FAIL và BLOCKED

Trường hợp A: API trả thành công nhưng không tạo phiếu mượn. Trường hợp B: môi trường không thể đăng nhập nên chưa tới được bước mượn. Hãy phân loại.

**Gợi ý tự đối chiếu:** A là FAIL nếu dữ liệu và bằng chứng xác nhận sai lệch so với yêu cầu. B là BLOCKED vì điều kiện môi trường ngăn thực thi ca.

### Bài tập 3 — Chọn bằng chứng

Bạn cần chứng minh một request gửi hai lần chỉ tạo một phiếu mượn. Hãy đề xuất ít nhất ba loại bằng chứng và giải thích vai trò từng loại.

**Gợi ý tự đối chiếu:** Request/response có cùng request ID chứng minh hai lần gửi; log hoặc trace theo mã tương quan giúp nối hai lần gửi với xử lý; dữ liệu phiếu mượn xác nhận chỉ có một bản ghi và cùng mã phiếu. Ảnh giao diện có thể bổ sung trải nghiệm nhưng không đủ một mình.

### Bài tập 4 — Retest và regression

Defect về việc một bản sách có thể được mượn hai lần đã được sửa. Nêu một ca retest và hai ca regression phù hợp.

**Gợi ý tự đối chiếu:** Retest chạy lại đúng tình huống đã tạo defect để xác nhận bản sách chỉ có một phiếu mượn. Regression có thể gồm mượn bản sách AVAILABLE thành công và từ chối mượn khi bản sách ON_LOAN; có thể bổ sung kiểm tra gửi lại request không tạo phiếu trùng.

### Bài tập 5 — Diễn giải số liệu

Vòng chạy có 50 ca: 35 PASS, 5 FAIL, 4 BLOCKED, 6 NOT RUN. Tính tỷ lệ thực thi và tỷ lệ PASS trong số đã thực thi. Nêu một giới hạn của hai con số này.

**Gợi ý tự đối chiếu:** Đã thực thi 40/50 = **80%**. PASS trong số đã thực thi là 35/40 = **87,5%**. Hai con số không cho biết các rủi ro quan trọng đã được bao phủ hay chưa; cần xem thêm mức độ và nội dung của từng ca.

## Ghi nhớ để áp dụng

Một lần thực thi đáng tin cậy cần có **điều kiện vào rõ ràng, môi trường và dữ liệu xác định, thao tác có thể lặp lại, kết quả thực tế được đối chiếu với oracle, và bằng chứng gắn với đúng lần chạy**. PASS, FAIL, BLOCKED và NOT RUN phải phản ánh đúng điều đã xảy ra.

Khi có sai lệch, hãy ghi nhận hiện tượng và bằng chứng trước khi kết luận nguyên nhân. Sau khi sửa, retest xác nhận lỗi cụ thể và regression kiểm tra tác động liên quan. Báo cáo tốt không chỉ đếm số ca PASS; nó giúp nhóm hiểu điều đã được kiểm chứng, điều chưa thể kiểm chứng và rủi ro còn lại để đưa ra quyết định chất lượng có trách nhiệm.
