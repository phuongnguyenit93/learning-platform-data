# Phân biệt cấp độ kiểm thử, loại kiểm thử và kỹ thuật thiết kế

## Mục tiêu và phạm vi

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, thiết kế test là quá trình chuyển yêu cầu, tiêu chí chấp nhận và quy tắc nghiệp vụ thành các trường hợp kiểm thử có đầu vào, điều kiện thực hiện, kết quả mong đợi và liên kết truy vết rõ ràng. Mục tiêu là tạo ra bằng chứng đủ tin cậy rằng sản phẩm đáp ứng yêu cầu, đồng thời phát hiện sớm các sai lệch có ảnh hưởng đến người dùng và hoạt động kinh doanh.

Ba khái niệm thường bị nhầm lẫn cần được tách bạch:

- **Cấp độ kiểm thử (test level)** trả lời: kiểm thử phần nào của sản phẩm, ở phạm vi nào và thường do nhóm nào thực hiện?
- **Loại kiểm thử (test type)** trả lời: kiểm thử nhằm đánh giá đặc tính nào hoặc tìm loại rủi ro nào?
- **Kỹ thuật thiết kế kiểm thử (test design technique)** trả lời: dựa trên phương pháp nào để chọn điều kiện, dữ liệu và trường hợp kiểm thử?

Ba khái niệm này bổ sung cho nhau. Một trường hợp kiểm thử luôn có thể được mô tả bằng cả ba chiều. Ví dụ: kiểm thử chức năng ở cấp độ kiểm thử tích hợp, dùng bảng quyết định để xác minh quy tắc áp dụng mã giảm giá giữa dịch vụ giỏ hàng và dịch vụ khuyến mãi.

## 1. Cấp độ kiểm thử: phạm vi của đối tượng được kiểm tra

Cấp độ kiểm thử mô tả phạm vi và mức độ kết hợp của các thành phần được kiểm tra. Mỗi cấp độ tập trung vào một nhóm rủi ro khác nhau. Tên cấp độ có thể được tổ chức linh hoạt theo kiến trúc và quy trình của dự án, nhưng mục tiêu phân biệt phạm vi vẫn cần rõ ràng.

| Cấp độ | Đối tượng và mục tiêu | Ví dụ |
|---|---|---|
| Kiểm thử thành phần (component testing) | Kiểm tra một đơn vị hoặc thành phần riêng lẻ; tập trung vào logic nội bộ, xử lý dữ liệu và hợp đồng của thành phần. | Kiểm tra hàm tính số tiền giảm giá với các mức đơn hàng khác nhau. |
| Kiểm thử tích hợp thành phần (component integration testing) | Kiểm tra giao tiếp và tương tác giữa các thành phần hoặc module. | Xác minh module giỏ hàng gửi đúng tổng tiền và mã khách hàng đến module khuyến mãi. |
| Kiểm thử hệ thống (system testing) | Kiểm tra hệ thống hoàn chỉnh theo yêu cầu chức năng và phi chức năng. | Thực hiện luồng từ chọn sản phẩm, nhập mã giảm giá đến xác nhận đơn hàng trên môi trường tích hợp. |
| Kiểm thử tích hợp hệ thống (system integration testing) | Kiểm tra trao đổi dữ liệu và hành vi giữa hệ thống đang kiểm thử với hệ thống bên ngoài. | Xác minh đơn hàng được chuyển đúng sang cổng thanh toán và nhận lại kết quả giao dịch. |
| Kiểm thử chấp nhận (acceptance testing) | Đánh giá mức độ đáp ứng nhu cầu, quy trình và tiêu chí chấp nhận của người dùng hoặc bên nghiệp vụ. | Nhân viên vận hành xác nhận quy trình tạo đơn và áp dụng khuyến mãi đáp ứng chính sách bán hàng. |

Một số dự án có thể gộp hoặc tách cấp độ tùy kiến trúc. Chẳng hạn, sản phẩm nhỏ có thể không có một giai đoạn riêng mang tên kiểm thử tích hợp hệ thống. Điều quan trọng là xác định được đối tượng, ranh giới, phụ thuộc và tiêu chí hoàn tất của từng cấp độ.

**Cách chọn cấp độ phù hợp**

- Khi cần xác minh một phép tính hoặc nhánh xử lý độc lập, bắt đầu ở cấp độ thành phần.
- Khi lỗi có thể xuất hiện do giao diện, hợp đồng hoặc thứ tự gọi giữa các module, tập trung vào kiểm thử tích hợp thành phần.
- Khi cần chứng minh các luồng đầu cuối và yêu cầu toàn hệ thống, thực hiện kiểm thử hệ thống.
- Khi phụ thuộc vào dịch vụ, nền tảng hoặc tổ chức bên ngoài, kiểm tra tích hợp hệ thống.
- Khi cần xác nhận sản phẩm phù hợp với quy trình làm việc và mục tiêu của người dùng, tổ chức kiểm thử chấp nhận.

Không nên xem cấp độ kiểm thử là thứ bậc chất lượng. Kiểm thử hệ thống không thay thế được kiểm thử thành phần: một lỗi logic nhỏ có thể được phát hiện nhanh và dễ định vị hơn ở cấp độ thành phần. Ngược lại, tất cả thành phần riêng lẻ đều đạt kiểm thử vẫn chưa chứng minh rằng chúng phối hợp đúng khi chạy thành một hệ thống.

## 2. Loại kiểm thử: mục tiêu hoặc đặc tính cần đánh giá

Loại kiểm thử mô tả khía cạnh chất lượng mà hoạt động kiểm thử hướng đến. Một cấp độ có thể bao gồm nhiều loại kiểm thử; một loại kiểm thử cũng có thể xuất hiện ở nhiều cấp độ.

### Kiểm thử chức năng (functional testing)

Đánh giá hệ thống thực hiện những gì so với yêu cầu và quy tắc nghiệp vụ. Nội dung thường bao gồm:

- Hành vi đầu vào và đầu ra.
- Quy tắc tính toán, điều kiện cho phép hoặc từ chối.
- Luồng chính, luồng thay thế và xử lý lỗi.
- Quyền truy cập, vai trò và các quy tắc nghiệp vụ liên quan.

Ví dụ: với đơn hàng đủ điều kiện, hệ thống áp dụng mức giảm giá đúng; với đơn hàng dưới ngưỡng, hệ thống từ chối mã và giải thích nguyên nhân.

### Kiểm thử phi chức năng (non-functional testing)

Đánh giá cách hệ thống hoạt động và mức độ đáp ứng các đặc tính chất lượng. Những nhóm thường gặp gồm:

- **Hiệu năng:** thời gian phản hồi, thông lượng, khả năng chịu tải và độ ổn định dưới tải.
- **Bảo mật:** xác thực, phân quyền, bảo vệ dữ liệu và khả năng chống các hành vi khai thác.
- **Khả dụng và trải nghiệm:** mức dễ hiểu, dễ học, dễ thao tác và khả năng phục hồi khi người dùng mắc lỗi.
- **Tương thích:** hoạt động trên trình duyệt, thiết bị, hệ điều hành hoặc môi trường được hỗ trợ.
- **Độ tin cậy và khả năng phục hồi:** hành vi khi dịch vụ gián đoạn, dữ liệu lỗi hoặc một thành phần không phản hồi.
- **Khả năng tiếp cận:** khả năng sử dụng với các nhu cầu và công nghệ hỗ trợ khác nhau.

Ví dụ: kiểm tra trang thanh toán vẫn phản hồi trong ngưỡng thời gian đã thống nhất khi có lượng truy cập dự kiến; thông báo lỗi không làm lộ thông tin nhạy cảm.

### Kiểm thử cấu trúc (structural testing)

Đánh giá cấu trúc bên trong của mã hoặc thành phần, thường dựa trên tiêu chí bao phủ như:

- **Bao phủ câu lệnh (statement coverage):** các câu lệnh có thể thực thi đã được chạy hay chưa.
- **Bao phủ nhánh (branch coverage):** các nhánh quyết định, chẳng hạn đúng và sai của một điều kiện, đã được thực thi hay chưa.
- **Bao phủ điều kiện:** các điều kiện thành phần trong biểu thức logic đã nhận các giá trị cần thiết hay chưa.

Ví dụ: với điều kiện kiểm tra tài khoản đang hoạt động và đơn hàng đủ ngưỡng, cần có dữ liệu khiến từng nhánh xử lý được thực thi. Bao phủ cấu trúc giúp phát hiện vùng mã chưa được kiểm tra, nhưng tỷ lệ bao phủ cao tự nó không chứng minh kết quả mong đợi đúng hoặc yêu cầu đã đầy đủ.

### Kiểm thử liên quan đến thay đổi (change-related testing)

Đánh giá tác động của một thay đổi đối với sản phẩm hiện tại:

- **Kiểm thử xác nhận (confirmation testing):** chạy lại trường hợp từng phát hiện lỗi để xác minh lỗi đã được sửa.
- **Kiểm thử hồi quy (regression testing):** kiểm tra những khu vực liên quan để phát hiện tác dụng phụ do thay đổi gây ra.

Ví dụ: sau khi sửa công thức giảm giá, chạy lại trường hợp đã lỗi để xác nhận kết quả đúng; đồng thời kiểm tra tổng tiền, thuế, phí vận chuyển và dữ liệu gửi sang thanh toán để phát hiện hồi quy.

Các loại kiểm thử có thể giao nhau. Một bài kiểm tra bảo mật API có thể là kiểm thử phi chức năng ở cấp độ kiểm thử hệ thống hoặc tích hợp hệ thống. Một bài kiểm tra cấu trúc có thể được dùng khi kiểm thử thành phần. Vì vậy, không nên ép mỗi test case vào đúng một nhãn duy nhất nếu nó phục vụ nhiều mục tiêu.

## 3. Kỹ thuật thiết kế kiểm thử: cách chọn trường hợp kiểm thử

Kỹ thuật thiết kế giúp chuyển yêu cầu thành tập dữ liệu và tình huống có chủ đích. Có thể chia thành ba nhóm lớn: kỹ thuật hộp đen, kỹ thuật hộp trắng và kỹ thuật dựa trên kinh nghiệm.

### 3.1. Kỹ thuật hộp đen (black-box techniques)

Kỹ thuật hộp đen dựa trên yêu cầu, quy tắc và hành vi quan sát được. Người thiết kế không cần biết cấu trúc mã nội bộ.

**Phân lớp tương đương (equivalence partitioning)**

Chia miền đầu vào hoặc đầu ra thành các lớp mà các giá trị trong cùng lớp được kỳ vọng xử lý tương tự. Chọn một hoặc một số đại diện từ mỗi lớp để giảm số lượng trường hợp mà vẫn bao phủ các hành vi khác nhau.

Ví dụ, quy tắc mã giảm giá chỉ áp dụng khi mã hợp lệ, còn hiệu lực và đơn hàng đạt ngưỡng tối thiểu 500.000 đồng. Có thể phân lớp tổng tiền đơn hàng như sau:

| Lớp | Miền giá trị | Kỳ vọng |
|---|---|---|
| Không hợp lệ | Nhỏ hơn 500.000 đồng | Từ chối mã do chưa đạt ngưỡng. |
| Hợp lệ | Từ 500.000 đồng trở lên | Tiếp tục kiểm tra các điều kiện còn lại và áp dụng mức giảm nếu tất cả đều đạt. |
| Không hợp lệ về dữ liệu | Rỗng, không phải số hoặc giá trị âm | Từ chối dữ liệu hoặc báo lỗi xác thực theo hợp đồng đầu vào. |

Một lớp có thể cần tách thêm nếu các giá trị bên trong tạo ra hành vi khác nhau. Ví dụ, đơn hàng rất lớn có thể chạm mức giảm tối đa, nên cần một lớp hoặc điểm kiểm tra riêng.

**Phân tích giá trị biên (boundary value analysis)**

Lỗi thường tập trung ở ranh giới giữa hai lớp, đặc biệt tại điều kiện lớn hơn, nhỏ hơn hoặc bằng. Với ngưỡng tối thiểu 500.000 đồng, các giá trị cần kiểm tra gồm:

| Giá trị đầu vào | Kỳ vọng |
|---:|---|
| 499.999 đồng | Không đủ điều kiện. |
| 500.000 đồng | Đủ điều kiện. |
| 500.001 đồng | Đủ điều kiện. |

Nếu công thức giảm giá là 10% và giới hạn tối đa 150.000 đồng, điểm chuyển sang mức giảm tối đa xảy ra tại tổng tiền 1.500.000 đồng. Nên kiểm tra 1.499.999, 1.500.000 và 1.500.001 đồng để phát hiện lỗi làm tròn hoặc dùng sai toán tử ở ranh giới. Với đầu vào có nhiều chiều, cần xem xét biên của từng chiều và các kết hợp có rủi ro cao; không mặc định chỉ kiểm tra ba giá trị là đủ.

**Bảng quyết định (decision table testing)**

Dùng khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Mỗi cột biểu diễn một quy tắc; mỗi hàng biểu diễn một điều kiện hoặc hành động. Bảng giúp phát hiện tổ hợp bị bỏ sót và làm rõ các điều kiện ưu tiên.

Giả sử chính sách mã giảm giá có các quy tắc: mã phải hợp lệ và còn hiệu lực; tài khoản chưa dùng mã; đơn hàng đạt tối thiểu 500.000 đồng; không có mã khác đang được áp dụng. Mã hợp lệ giảm 10%, tối đa 150.000 đồng.

| Điều kiện / Quy tắc | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| Mã hợp lệ và đang hoạt động | Có | Không | Có | Có | Có | Có |
| Mã còn hạn | Có | - | Không | Có | Có | Có |
| Tài khoản chưa sử dụng mã | Có | - | - | Không | Có | Có |
| Đơn hàng đạt ngưỡng tối thiểu | Có | - | - | - | Không | Có |
| Đang có mã khác được áp dụng | Không | - | - | - | - | Có |
| Hành động mong đợi | Áp dụng mã | Từ chối | Từ chối | Từ chối | Từ chối | Từ chối |

Dấu gạch ngang biểu thị điều kiện không ảnh hưởng đến kết quả của quy tắc đó. Nếu nhiều điều kiện cùng không đạt, cần xác định rõ thứ tự ưu tiên hoặc nguyên nhân được trả về theo yêu cầu. Khi tạo test case thực tế, cần kiểm tra thông báo hoặc mã lỗi cụ thể cho từng nguyên nhân, không chỉ xác minh rằng thao tác bị từ chối.

**Kiểm thử chuyển trạng thái (state transition testing)**

Dùng khi hành vi phụ thuộc vào trạng thái hiện tại và sự kiện xảy ra. Kỹ thuật này kiểm tra trạng thái hợp lệ, chuyển tiếp hợp lệ, chuyển tiếp không hợp lệ và các chuỗi sự kiện.

Ví dụ vòng đời đơn hàng:

| Trạng thái hiện tại | Sự kiện | Trạng thái kế tiếp mong đợi |
|---|---|---|
| Giỏ hàng | Xác nhận đặt hàng | Chờ thanh toán |
| Chờ thanh toán | Thanh toán thành công | Đã thanh toán |
| Chờ thanh toán | Hủy đơn hợp lệ | Đã hủy |
| Đã thanh toán | Yêu cầu hoàn tiền được chấp thuận | Đã hoàn tiền |
| Đã hủy | Gửi lại sự kiện thanh toán thành công cũ | Không được tự chuyển thành đã thanh toán; xử lý theo quy tắc chống sự kiện trùng |

Cần kiểm tra cả đường chuyển trạng thái hợp lệ và các sự kiện đến sai thời điểm. Ví dụ, một đơn đã hủy không được tạo trạng thái thanh toán thành công chỉ vì nhận lại một thông điệp cũ. Nếu hệ thống hỗ trợ xử lý lặp an toàn, kết quả sau khi gửi cùng một sự kiện nhiều lần phải tuân theo quy tắc idempotency đã xác định.

**Kiểm thử theo ca sử dụng (use-case testing)**

Thiết kế test theo luồng tương tác giữa tác nhân và hệ thống. Bắt đầu từ luồng thành công, sau đó mở rộng các luồng thay thế và ngoại lệ.

Ví dụ ca sử dụng “Đặt hàng có mã giảm giá”:

1. Người dùng đăng nhập và mở giỏ hàng.
2. Người dùng nhập mã giảm giá.
3. Hệ thống kiểm tra hiệu lực, điều kiện tài khoản và giá trị đơn hàng.
4. Hệ thống hiển thị số tiền được giảm và tổng tiền mới.
5. Người dùng xác nhận đơn hàng và tiếp tục thanh toán.

Các luồng thay thế gồm mã sai, mã hết hạn, đơn hàng chưa đạt ngưỡng, tài khoản đã dùng mã, hoặc dịch vụ khuyến mãi không phản hồi. Mỗi luồng cần có kết quả mong đợi và cách hệ thống phục hồi.

### 3.2. Kỹ thuật hộp trắng (white-box techniques)

Kỹ thuật hộp trắng dựa trên cấu trúc triển khai. Chúng hữu ích khi cần bảo đảm các đường xử lý quan trọng được thực thi.

- **Kiểm thử câu lệnh:** chọn dữ liệu để chạy các câu lệnh có thể thực thi.
- **Kiểm thử nhánh:** chọn dữ liệu để đi qua từng kết quả của điều kiện, chẳng hạn cả nhánh đúng và nhánh sai.
- **Kiểm thử điều kiện:** kiểm tra các điều kiện thành phần trong biểu thức logic nhận giá trị phù hợp.

Ví dụ, logic áp dụng mã có thể kiểm tra đồng thời trạng thái mã, thời hạn và ngưỡng đơn hàng. Một test case chỉ làm cho toàn bộ biểu thức trả về đúng chưa chắc đã kiểm tra được từng điều kiện độc lập. Cần đọc tiêu chí bao phủ đang áp dụng để chọn bộ dữ liệu phù hợp.

Kỹ thuật hộp trắng không thay thế kiểm thử dựa trên yêu cầu. Mã có thể được thực thi đầy đủ nhưng vẫn triển khai sai quy tắc nghiệp vụ; ngược lại, một test case hộp đen có thể phát hiện hành vi sai mà người thiết kế chưa biết vị trí lỗi trong mã.

### 3.3. Kỹ thuật dựa trên kinh nghiệm (experience-based techniques)

Dùng kiến thức miền nghiệp vụ, lịch sử lỗi và trực giác có căn cứ để tìm tình huống dễ bị bỏ sót.

- **Dự đoán lỗi (error guessing):** suy nghĩ về các sai sót thường gặp như nhập khoảng trắng, ký tự Unicode, gửi yêu cầu hai lần, mất kết nối giữa chừng hoặc làm tròn sai tiền tệ.
- **Kiểm thử thăm dò (exploratory testing):** vừa tìm hiểu sản phẩm, vừa thiết kế và thực hiện test dựa trên kết quả quan sát; cần ghi lại mục tiêu, dữ liệu và phát hiện để có thể tái hiện.
- **Kiểm thử theo danh sách kiểm tra (checklist-based testing):** sử dụng danh sách các điểm cần xác minh, chẳng hạn quyền truy cập, thông báo lỗi, ghi log, khả năng khôi phục và tính nhất quán dữ liệu.

Kinh nghiệm giúp tăng khả năng phát hiện lỗi bất ngờ, nhưng không nên thay thế việc phân tích yêu cầu và lưu lại bằng chứng. Một phát hiện từ kiểm thử thăm dò cần được chuyển thành trường hợp có thể tái hiện khi phù hợp.

## 4. Kết hợp cấp độ, loại và kỹ thuật trong cùng một kế hoạch

Hãy xem ba chiều như ba câu hỏi độc lập khi lập kế hoạch:

| Chiều phân loại | Câu hỏi cần trả lời | Ví dụ với mã giảm giá |
|---|---|---|
| Cấp độ | Phạm vi nào đang được kiểm tra? | Kiểm thử tích hợp giữa giỏ hàng và dịch vụ khuyến mãi. |
| Loại | Đặc tính hoặc mục tiêu nào cần đánh giá? | Kiểm thử chức năng về điều kiện áp dụng mã. |
| Kỹ thuật | Dùng cách nào để chọn test case? | Bảng quyết định cho tổ hợp mã hợp lệ, hạn dùng, tài khoản và ngưỡng đơn hàng. |

Cùng một quy tắc có thể được kiểm tra ở nhiều cấp độ. Ở cấp độ thành phần, kiểm tra hàm tính giảm giá với các biên số tiền. Ở cấp độ tích hợp, xác minh dữ liệu tài khoản và tổng tiền được truyền chính xác giữa các dịch vụ. Ở cấp độ hệ thống, thực hiện toàn bộ luồng đặt hàng. Ở cấp độ chấp nhận, xác nhận quy trình và thông báo phù hợp với chính sách bán hàng.

Một kế hoạch tốt không cần lặp lại mọi test case ở mọi cấp độ. Hãy đặt kiểm tra gần nơi có thể phát hiện lỗi sớm nhất, sau đó bổ sung các kiểm tra tích hợp và đầu cuối để xác minh rủi ro phát sinh từ tương tác giữa các thành phần.

## 5. Chuyển yêu cầu thành test case có thể truy vết

Một test case có thể được ghi theo cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Test case ID | Mã duy nhất, ổn định để tham chiếu, ví dụ TC-COUPON-001. |
| Requirement / rule ID | Yêu cầu hoặc quy tắc được kiểm tra, ví dụ REQ-COUPON-01. |
| Mục tiêu | Hành vi hoặc rủi ro cần xác minh. |
| Cấp độ và loại | Phạm vi và mục tiêu kiểm thử. |
| Kỹ thuật | Cách chọn dữ liệu hoặc tình huống. |
| Tiền điều kiện | Trạng thái tài khoản, cấu hình, dữ liệu và môi trường cần có. |
| Dữ liệu đầu vào | Giá trị cụ thể, bao gồm dữ liệu biên hoặc dữ liệu lỗi. |
| Các bước thực hiện | Thao tác theo thứ tự đủ để người khác tái hiện. |
| Kết quả mong đợi | Kết quả quan sát được, chính xác và có thể xác minh. |
| Kết quả thực tế | Ghi nhận khi thực thi; đối chiếu với kết quả mong đợi. |
| Mức ưu tiên / rủi ro | Thứ tự thực hiện dựa trên tác động và khả năng xảy ra lỗi. |
| Bằng chứng | Log, ảnh chụp, phản hồi API hoặc dữ liệu liên quan khi cần. |

Ví dụ rút gọn:

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-COUPON-001 |
| Requirement | REQ-COUPON-01: Mã hợp lệ giảm 10% cho đơn hàng từ 500.000 đồng, mức giảm tối đa 150.000 đồng. |
| Cấp độ / loại | Kiểm thử thành phần / chức năng. |
| Kỹ thuật | Phân tích giá trị biên. |
| Tiền điều kiện | Mã DISCOUNT10 đang hoạt động, còn hạn; tài khoản chưa sử dụng mã. |
| Dữ liệu | Tổng tiền hàng 500.000 đồng. |
| Bước thực hiện | Tính hoặc yêu cầu áp dụng mã cho đơn hàng có tổng tiền nêu trên. |
| Kết quả mong đợi | Mã được chấp nhận; số tiền giảm là 50.000 đồng; tổng tiền sau giảm là 450.000 đồng. |

Kết quả mong đợi nên cụ thể đến mức có thể phân biệt đúng và sai. Câu “hệ thống xử lý thành công” thường chưa đủ. Cần nêu rõ trạng thái, số tiền, thông báo, bản ghi hoặc phản hồi nào phải xuất hiện.

**Ma trận truy vết (traceability matrix)** liên kết yêu cầu với điều kiện kiểm thử, test case và kết quả thực thi. Ví dụ:

| Yêu cầu | Điều kiện kiểm thử | Test case minh họa |
|---|---|---|
| REQ-COUPON-01: Đạt ngưỡng tối thiểu | Ngay dưới, đúng tại và ngay trên 500.000 đồng | TC-COUPON-001, TC-COUPON-002, TC-COUPON-003 |
| REQ-COUPON-02: Giảm 10%, tối đa 150.000 đồng | Điểm trước, tại và sau mức chạm trần | TC-COUPON-004, TC-COUPON-005, TC-COUPON-006 |
| REQ-COUPON-03: Mã còn hiệu lực | Mã còn hạn, hết hạn và bị vô hiệu hóa | TC-COUPON-007, TC-COUPON-008, TC-COUPON-009 |
| REQ-COUPON-04: Mỗi tài khoản chỉ dùng một lần | Chưa dùng và đã dùng mã | TC-COUPON-010, TC-COUPON-011 |

Ma trận giúp trả lời hai câu hỏi quan trọng: mỗi yêu cầu đã có kiểm thử tương ứng chưa, và mỗi test case đang chứng minh yêu cầu nào? Khi yêu cầu thay đổi, có thể xác định những test case cần cập nhật hoặc chạy lại. Khi test case không còn liên kết với yêu cầu hay rủi ro nào, cần xem xét liệu nó có còn mục đích kiểm thử rõ ràng hay không.

## 6. Thiết kế và ưu tiên kiểm thử theo rủi ro

Không phải mọi chức năng đều có mức độ quan trọng như nhau. Kiểm thử theo rủi ro ưu tiên những khu vực mà lỗi có khả năng xảy ra và gây hậu quả lớn.

Có thể đánh giá rủi ro bằng hai yếu tố:

- **Khả năng xảy ra:** xác suất hoặc mức dễ phát sinh lỗi, dựa trên độ phức tạp, thay đổi gần đây, lịch sử lỗi và số lượng phụ thuộc.
- **Mức độ tác động:** hậu quả đối với người dùng, doanh thu, dữ liệu, vận hành, tuân thủ hoặc uy tín nếu lỗi xảy ra.

Một cách xếp hạng đơn giản là điểm rủi ro = khả năng xảy ra × mức độ tác động, với thang điểm đã được nhóm thống nhất. Điểm số hỗ trợ thảo luận và sắp xếp ưu tiên; nó không thay thế phán đoán chuyên môn.

Ví dụ:

| Khu vực | Khả năng | Tác động | Ưu tiên minh họa | Lý do |
|---|---|---|---|---|
| Tính số tiền giảm và tổng tiền phải trả | Trung bình | Cao | Cao | Có thể làm sai số tiền khách hàng phải thanh toán. |
| Kiểm tra mã hết hạn | Trung bình | Cao | Cao | Có thể cho phép áp dụng khuyến mãi trái chính sách. |
| Hiển thị nội dung trợ giúp ít sử dụng | Thấp | Thấp | Thấp hơn | Tác động hạn chế đến giao dịch chính. |
| Gửi sự kiện thanh toán lặp | Trung bình | Cao | Cao | Có nguy cơ cập nhật trạng thái hoặc ghi nhận giao dịch sai. |

Khi ưu tiên, cân nhắc cả độ bao phủ và chi phí thực hiện. Những luồng thanh toán, phân quyền, dữ liệu nhạy cảm và tính toán tài chính thường cần được kiểm tra sớm và lặp lại sau thay đổi. Những khu vực ít rủi ro vẫn cần có kiểm tra phù hợp, nhưng có thể dùng phạm vi nhỏ hơn.

Rủi ro cũng định hướng việc chọn kỹ thuật. Quy tắc có nhiều điều kiện kết hợp phù hợp với bảng quyết định; quy trình có trạng thái phù hợp với kiểm thử chuyển trạng thái; đầu vào số có ngưỡng phù hợp với phân lớp tương đương và giá trị biên. Khu vực mới thay đổi hoặc có lịch sử lỗi có thể cần thêm kiểm thử thăm dò và hồi quy.

## 7. Quy trình thực hành thiết kế test

Có thể áp dụng trình tự sau cho một yêu cầu hoặc tính năng:

1. **Đọc và làm rõ yêu cầu:** xác định tác nhân, mục tiêu, quy tắc, điều kiện trước và sau, ngoại lệ, giới hạn dữ liệu và tiêu chí chấp nhận. Ghi nhận điểm mơ hồ cần người phụ trách nghiệp vụ xác nhận.
2. **Xác định điều kiện kiểm thử:** chia yêu cầu thành hành vi có thể kiểm chứng. Tách luồng thành công, luồng thay thế, lỗi và các quy tắc liên quan.
3. **Chọn cấp độ:** xác định thành phần, tích hợp, hệ thống hay chấp nhận là nơi phù hợp để kiểm tra từng rủi ro.
4. **Chọn loại kiểm thử:** quyết định cần đánh giá chức năng, phi chức năng, cấu trúc hay tác động của thay đổi.
5. **Chọn kỹ thuật thiết kế:** dùng phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, ca sử dụng, tiêu chí hộp trắng hoặc kinh nghiệm tùy bản chất yêu cầu.
6. **Tạo test data và kết quả mong đợi:** chọn dữ liệu đại diện, biên, không hợp lệ và tổ hợp quan trọng. Tính trước kết quả hoặc xác định nguồn chuẩn để đối chiếu.
7. **Đánh giá rủi ro và ưu tiên:** xem xét khả năng xảy ra, tác động, phụ thuộc, lịch sử lỗi và chi phí kiểm thử.
8. **Thiết lập truy vết và rà soát:** liên kết test case với yêu cầu, kiểm tra tính rõ ràng, khả năng tái hiện, tính độc lập cần thiết và những khoảng trống bao phủ.

Trước khi bàn giao, hãy kiểm tra rằng mỗi test case có tiền điều kiện phù hợp, dữ liệu đầu vào cụ thể, các bước có thể thực hiện, kết quả mong đợi đo được và liên kết đến yêu cầu hoặc rủi ro. Đồng thời, bảo đảm các quy tắc quan trọng có cả trường hợp chấp nhận và từ chối; các ranh giới, chuyển trạng thái và nhánh xử lý có rủi ro đã được xem xét.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Cấp độ kiểm thử và loại kiểm thử là một. | Cấp độ nói về phạm vi đối tượng; loại nói về mục tiêu hoặc đặc tính được đánh giá. |
| Kiểm thử hệ thống bao gồm nên không cần kiểm thử thành phần. | Kiểm thử ở phạm vi nhỏ giúp phát hiện và định vị lỗi sớm; kiểm thử hệ thống xác minh hành vi tổng thể. |
| Có test case cho mọi yêu cầu là đã đủ bao phủ. | Cần xem chất lượng test case, các điều kiện, biên, tổ hợp, trạng thái và rủi ro mà chúng thực sự kiểm tra. |
| Kiểm thử hộp đen không cần hiểu nghiệp vụ. | Kỹ thuật hộp đen vẫn cần yêu cầu và quy tắc đủ rõ để xác định đầu vào, kết quả mong đợi. |
| Bao phủ câu lệnh cao đồng nghĩa sản phẩm đúng. | Bao phủ cấu trúc chỉ cho biết phần mã nào đã được thực thi theo tiêu chí; nó không chứng minh kết quả nghiệp vụ đúng. |
| Kiểm thử hồi quy và kiểm thử xác nhận giống nhau. | Xác nhận tập trung vào lỗi đã sửa; hồi quy tìm tác động ngoài dự kiến của thay đổi. |
| Số lượng test case càng nhiều thì chất lượng càng cao. | Test case cần có mục tiêu, dữ liệu phân biệt được hành vi và giá trị phát hiện lỗi; nhiều trường hợp trùng lặp có thể làm tăng chi phí mà ít tăng độ bao phủ. |

## Kết luận

Cấp độ kiểm thử, loại kiểm thử và kỹ thuật thiết kế là ba chiều khác nhau của cùng một hoạt động. Xác định đúng cấp độ giúp đặt kiểm tra vào phạm vi phù hợp; chọn đúng loại giúp tập trung vào đặc tính chất lượng cần đánh giá; chọn đúng kỹ thuật giúp tạo ra dữ liệu và tình huống có khả năng phát hiện lỗi cao.

Khi kết hợp các kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro với test case có kết quả mong đợi rõ ràng và truy vết được, nhóm có thể xây dựng bộ kiểm thử gọn hơn, có mục tiêu hơn và cung cấp bằng chứng đáng tin cậy hơn về chất lượng sản phẩm.

