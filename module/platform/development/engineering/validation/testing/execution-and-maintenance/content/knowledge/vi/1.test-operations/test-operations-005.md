# Đầu vào cần nhận từ yêu cầu, kế hoạch và thiết kế kiểm thử

Một đợt kiểm thử chỉ có thể bắt đầu đáng tin cậy khi người vận hành hiểu rõ sản phẩm cần được xác minh, phạm vi đã cam kết và cách từng kết quả sẽ được đánh giá. Những thông tin này thường nằm ở ba nguồn: tài liệu yêu cầu, kế hoạch kiểm thử và thiết kế kiểm thử. Mỗi nguồn trả lời một nhóm câu hỏi khác nhau; cần tiếp nhận và đối chiếu cả ba trước khi cấu hình đợt chạy.

Trong quy trình vận hành kiểm thử, đầu vào được tiếp nhận tốt giúp chuẩn bị đúng môi trường, dữ liệu và cấu hình; thực thi đúng phạm vi; thu thập bằng chứng có thể truy vết; đồng thời phân tích thất bại và quản lý defect dựa trên tiêu chí đã thống nhất. Thiếu một đầu vào quan trọng có thể khiến một ca kiểm thử chạy được về mặt kỹ thuật nhưng kết quả không đủ căn cứ để kết luận.

## 1. Vai trò của ba nguồn đầu vào

| Nguồn | Câu hỏi cần trả lời | Thông tin chính cần nhận |
|---|---|---|
| Yêu cầu | Sản phẩm phải làm gì và điều kiện nào được xem là đúng? | Quy tắc nghiệp vụ, tiêu chí chấp nhận, ràng buộc, chất lượng mong đợi, mức độ quan trọng và phiên bản yêu cầu. |
| Kế hoạch kiểm thử | Đợt kiểm thử sẽ xác minh phần nào, theo cách nào và trong điều kiện nào? | Phạm vi, chiến lược, loại kiểm thử, mức ưu tiên, môi trường, dữ liệu, nguồn lực, lịch, tiêu chí vào/ra và cách báo cáo. |
| Thiết kế kiểm thử | Cần thực hiện những tình huống và bước nào để kiểm chứng yêu cầu? | Điều kiện kiểm thử, kịch bản, ca kiểm thử, tiền điều kiện, dữ liệu, bước thực hiện, kết quả mong đợi và liên kết truy vết. |

Có thể ghi nhớ mối quan hệ này như sau: yêu cầu xác định điều cần được đáp ứng; kế hoạch xác định cách tổ chức việc xác minh; thiết kế chuyển yêu cầu và chiến lược thành các tình huống có thể thực thi. Một kế hoạch tốt không thay thế được tiêu chí chấp nhận rõ ràng, và một danh sách ca kiểm thử đầy đủ cũng không tự xác định được phạm vi hay tiêu chí kết thúc của cả đợt.

## 2. Tiếp nhận đầu vào từ tài liệu yêu cầu

Tài liệu yêu cầu có thể là đặc tả sản phẩm, user story, ticket thay đổi, tài liệu nghiệp vụ, hợp đồng API hoặc tiêu chí nghiệm thu. Người vận hành cần nhận đúng phiên bản đã được thống nhất và xác định được yêu cầu nào thuộc phạm vi bản phát hành đang kiểm thử.

### 2.1. Thông tin nhận diện và phạm vi

Với mỗi yêu cầu, cần thu thập:

- Mã định danh duy nhất, tên và mô tả ngắn của yêu cầu.
- Sản phẩm, dịch vụ, thành phần hoặc luồng nghiệp vụ chịu tác động.
- Người hoặc vai trò sở hữu yêu cầu, người có quyền giải thích và phê duyệt.
- Phiên bản, trạng thái phê duyệt, ngày hiệu lực và lịch sử thay đổi.
- Phạm vi áp dụng theo người dùng, khu vực, nền tảng, phiên bản, gói dịch vụ hoặc loại dữ liệu.
- Các nội dung nằm ngoài phạm vi và những giả định đã được xác nhận.

Mã yêu cầu và phiên bản là cơ sở để nối kết kết quả kiểm thử với đúng nội dung đã được phê duyệt. Chỉ có tên tài liệu hoặc một đường dẫn không đủ để chứng minh nhóm đang sử dụng cùng một baseline.

### 2.2. Quy tắc chức năng và tiêu chí chấp nhận

Với yêu cầu chức năng, hãy làm rõ tác nhân, điều kiện kích hoạt, đầu vào, quy tắc xử lý, đầu ra và trạng thái sau xử lý. Cần xem xét cả luồng thành công, luồng lỗi, quyền truy cập, chuyển trạng thái, xử lý dữ liệu trùng lặp và các trường hợp biên có liên quan.

Tiêu chí chấp nhận cần quan sát hoặc đo lường được. Ví dụ, câu “thanh toán phải hoạt động chính xác” chưa đủ để kết luận. Một tiêu chí cụ thể hơn có thể nêu rằng khi cổng thanh toán xác nhận giao dịch thành công, hệ thống lưu trạng thái thanh toán là `SUCCEEDED`, tạo một đơn hàng gắn với giao dịch đó và không tạo thêm đơn hàng khi nhận lại cùng một thông báo xác nhận.

Khi tiếp nhận, hãy kiểm tra:

- Mỗi tiêu chí có điều kiện đầu vào và kết quả mong đợi rõ ràng hay chưa.
- Các thuật ngữ như “nhanh”, “hợp lệ”, “đầy đủ” hoặc “thành công” đã được định nghĩa hay chưa.
- Quy tắc xử lý lỗi, dữ liệu không hợp lệ, thao tác lặp lại và quyền không đủ đã được mô tả hay chưa.
- Các tiêu chí có mâu thuẫn với nhau hoặc với hành vi hiện tại đã được xác nhận hay không.

Không tự diễn giải một câu mơ hồ thành quy tắc nghiệp vụ. Hãy ghi nhận câu hỏi, người chịu trách nhiệm xác nhận và ảnh hưởng của việc chưa có câu trả lời.

### 2.3. Yêu cầu phi chức năng và ràng buộc

Không chỉ tiếp nhận yêu cầu về chức năng. Nếu bản phát hành có yêu cầu phi chức năng, cần nhận cả chỉ số và điều kiện đo:

- Hiệu năng: thời gian phản hồi, thông lượng, số người dùng đồng thời, kích thước dữ liệu và thời lượng tải.
- Bảo mật: quyền truy cập, phân tách vai trò, bảo vệ dữ liệu, yêu cầu ghi nhận hoạt động và các quy tắc xác thực.
- Tương thích: trình duyệt, hệ điều hành, thiết bị, phiên bản ứng dụng hoặc phiên bản API được hỗ trợ.
- Độ tin cậy và khả năng phục hồi: hành vi khi dịch vụ phụ thuộc mất kết nối, timeout, retry hoặc khởi động lại.
- Khả năng sử dụng và khả năng tiếp cận: tiêu chí quan sát được, nhóm người dùng và môi trường áp dụng.
- Ràng buộc vận hành: cửa sổ bảo trì, giới hạn tài nguyên, dữ liệu được phép sử dụng, yêu cầu tuân thủ và giới hạn của hệ thống bên ngoài.

Ví dụ, “phản hồi nhanh” không thể dùng làm ngưỡng đạt/trượt nếu chưa xác định thời gian tối đa, phân vị cần đo, tải thử và môi trường đo. Các thông số này phải đến từ yêu cầu được phê duyệt hoặc quyết định được ghi nhận.

### 2.4. Rủi ro, ưu tiên và phụ thuộc

Nhận mức độ quan trọng của từng yêu cầu, hậu quả nếu lỗi xảy ra, nhóm người dùng bị ảnh hưởng, hệ thống tích hợp liên quan và các thay đổi gần đây. Những thông tin này giúp nhóm kiểm thử ưu tiên trường hợp rủi ro cao và nhận biết khi lỗi có thể bắt nguồn từ dịch vụ phụ thuộc.

Đầu vào yêu cầu có chất lượng khi người kiểm thử có thể xác định được điều kiện đúng/sai, phạm vi áp dụng và nguồn xác nhận mà không phải tự đoán quy tắc nghiệp vụ.

## 3. Tiếp nhận đầu vào từ kế hoạch kiểm thử

Kế hoạch kiểm thử mô tả cách nhóm tổ chức và kiểm soát hoạt động xác minh cho một bản phát hành hoặc phạm vi công việc. Người vận hành cần hiểu các quyết định trong kế hoạch trước khi tạo test run, phân công ca hoặc chuẩn bị môi trường.

### 3.1. Mục tiêu, phạm vi và chiến lược

Nhận rõ mục tiêu của đợt kiểm thử và danh sách thành phần nằm trong hoặc ngoài phạm vi. Kế hoạch cần chỉ ra các cấp độ và loại kiểm thử sẽ thực hiện, chẳng hạn kiểm thử tích hợp, hệ thống, hồi quy, hiệu năng hoặc bảo mật; đồng thời nêu cách lựa chọn và ưu tiên ca kiểm thử.

Kiểm tra xem chiến lược có phù hợp với thay đổi thực tế hay không. Một thay đổi ở luồng thanh toán có thể cần kiểm thử tích hợp với cổng thanh toán, kiểm thử hệ thống từ giao diện đến trạng thái đơn hàng và hồi quy các luồng đặt hàng liên quan. Nếu kế hoạch chỉ liệt kê kiểm thử giao diện, phần rủi ro tích hợp có thể chưa được bao phủ.

### 3.2. Môi trường, cấu hình và dữ liệu

Kế hoạch cần nêu môi trường dự kiến, phiên bản dịch vụ, bản build hoặc artifact, cấu hình quan trọng, feature flag, dịch vụ giả lập và các hệ thống bên ngoài. Với dữ liệu kiểm thử, cần biết nguồn tạo dữ liệu, cách làm sạch hoặc khôi phục, quy tắc ẩn danh, quyền sử dụng và người quản lý dữ liệu.

Nếu một kết quả phụ thuộc vào cấu hình, hãy nhận giá trị cấu hình hoặc nguồn xác nhận giá trị đó. Chẳng hạn, kiểm thử tính năng chỉ áp dụng khi feature flag được bật phải ghi nhận trạng thái flag trong lần chạy. Nếu môi trường thay đổi giữa hai lần chạy, kết quả cần được gắn với đúng cấu hình để có thể giải thích và tái lập.

### 3.3. Lịch, vai trò và nguồn lực

Tiếp nhận thời gian chuẩn bị, thời gian thực thi, thời hạn báo cáo, các mốc bàn giao và khoảng thời gian có thể sử dụng môi trường. Xác định ai chịu trách nhiệm chuẩn bị dữ liệu, triển khai build, cấp quyền, thực thi, phân tích log, phân loại defect và phê duyệt kết quả.

Kế hoạch cũng cần chỉ rõ công cụ quản lý test, nơi lưu bằng chứng, hệ thống theo dõi defect và kênh báo cáo chính thức. Người vận hành phải biết nơi ghi nhận kết quả để các thành viên khác có thể tiếp tục công việc mà không mất ngữ cảnh.

### 3.4. Tiêu chí bắt đầu, kết thúc và xử lý defect

Tiêu chí bắt đầu (entry criteria) xác định điều kiện tối thiểu trước khi chạy, ví dụ build đã triển khai, môi trường sẵn sàng, dữ liệu được chuẩn bị, các phụ thuộc hoạt động và bộ ca kiểm thử đã được duyệt.

Tiêu chí kết thúc (exit criteria) xác định khi nào có thể kết luận đợt kiểm thử, ví dụ các ca ưu tiên cao đã có kết quả, mức bao phủ yêu cầu trọng yếu đạt mục tiêu và defect nghiêm trọng đã được xử lý hoặc có quyết định chấp nhận rủi ro. Các ngưỡng cụ thể phải lấy từ kế hoạch được phê duyệt; không tự đặt ngưỡng khi báo cáo.

Kế hoạch cần thống nhất cách ghi nhận, phân loại, ưu tiên, giao xử lý và xác minh lại defect. Cần phân biệt mức độ nghiêm trọng của tác động (severity) với độ ưu tiên xử lý (priority), đồng thời xác định thông tin tối thiểu phải có trong báo cáo lỗi: môi trường, phiên bản, bước tái hiện, kết quả thực tế, kết quả mong đợi, bằng chứng và tần suất xảy ra.

### 3.5. Hồi quy, tự động hóa và báo cáo

Nhận quy tắc chọn bộ hồi quy khi có thay đổi, các ca được tự động hóa, điều kiện chạy trong CI/CD, cách xử lý ca bị bỏ qua hoặc flaky test và người chịu trách nhiệm bảo trì suite. Một ca thất bại do môi trường hoặc dữ liệu không ổn định cần được phân loại rõ; không tự động xem mọi lần chạy lại thành công là bằng chứng rằng lỗi đã được giải quyết.

Kế hoạch cũng cần nêu nội dung báo cáo: tiến độ, số ca theo trạng thái, mức bao phủ, defect theo mức độ, rủi ro còn mở, các giới hạn kiểm thử và khuyến nghị phát hành. Báo cáo phải gắn với cùng phạm vi và baseline đã dùng để thực thi.

## 4. Tiếp nhận đầu vào từ thiết kế kiểm thử

Thiết kế kiểm thử chuyển yêu cầu và chiến lược thành các điều kiện, kịch bản và ca kiểm thử cụ thể. Đây là nguồn trực tiếp để người vận hành xác định cần chạy gì, chuẩn bị dữ liệu nào và đánh giá kết quả ra sao.

### 4.1. Điều kiện và kịch bản kiểm thử

Điều kiện kiểm thử (test condition) mô tả một đặc tính hoặc quy tắc cần xác minh. Kịch bản kiểm thử (test scenario) mô tả một tình huống sử dụng hoặc luồng nghiệp vụ ở mức tổng quát. Một điều kiện có thể được xác minh bởi nhiều kịch bản; một kịch bản có thể được triển khai thành nhiều ca để bao phủ các dữ liệu và nhánh xử lý khác nhau.

Kiểm tra thiết kế có bao phủ:

- Luồng chính và kết quả thành công.
- Luồng thay thế, lỗi nghiệp vụ và lỗi kỹ thuật.
- Giá trị biên, dữ liệu thiếu, sai định dạng hoặc vượt giới hạn.
- Vai trò và quyền truy cập khác nhau.
- Trạng thái trước/sau, thao tác lặp, retry và xử lý đồng thời nếu liên quan.
- Các yêu cầu phi chức năng được giao cho đợt kiểm thử.

### 4.2. Thông tin bắt buộc của một ca kiểm thử

Một ca có thể thực thi và đánh giá được thường cần có:

| Trường | Nội dung cần nhận |
|---|---|
| Test case ID và tên | Mã duy nhất, tên mô tả mục tiêu xác minh. |
| Liên kết yêu cầu | ID và phiên bản yêu cầu hoặc tiêu chí chấp nhận được kiểm chứng. |
| Tiền điều kiện | Trạng thái hệ thống, tài khoản, quyền, dữ liệu và dịch vụ phụ thuộc trước khi chạy. |
| Dữ liệu kiểm thử | Giá trị đầu vào, nguồn dữ liệu, cách tạo và yêu cầu dọn dẹp. |
| Bước thực hiện | Hành động rõ ràng, theo thứ tự, đủ để người khác thực hiện lại. |
| Kết quả mong đợi | Kết quả quan sát được tại giao diện, API, cơ sở dữ liệu, log hoặc hệ thống liên quan. |
| Mức ưu tiên và loại kiểm thử | Cơ sở sắp xếp thứ tự chạy và phân loại phạm vi xác minh. |
| Hậu điều kiện | Trạng thái cần khôi phục hoặc dữ liệu cần xóa sau khi chạy. |
| Bằng chứng | Ảnh chụp, request/response, log, báo cáo hoặc định danh artifact cần lưu. |

Không nên chấp nhận kết quả mong đợi chỉ ghi “hoạt động đúng” hoặc “hiển thị bình thường”. Kết quả cần mô tả trạng thái hoặc giá trị có thể đối chiếu. Nếu phải xác minh ở nhiều lớp, thiết kế cần chỉ rõ lớp nào là nguồn kết luận chính.

### 4.3. Dữ liệu, khả năng lặp lại và tự động hóa

Thiết kế cần nêu dữ liệu đại diện cho trường hợp kiểm thử, cách tạo trạng thái ban đầu và cách xử lý dữ liệu sau chạy. Tránh phụ thuộc vào dữ liệu dùng chung có thể bị người khác thay đổi trong lúc thực thi. Với ca tự động hóa, nhận thêm định danh suite, tag, tham số, timeout, retry policy, điều kiện chạy và liên kết tới pipeline nếu có.

Một ca được xem là có thể tái lập khi người khác có thể dựng lại điều kiện đầu vào, sử dụng đúng phiên bản và cấu hình, thực hiện cùng các bước và so sánh với cùng tiêu chí mong đợi. Nếu kết quả phụ thuộc thời gian, dữ liệu ngẫu nhiên hoặc dịch vụ ngoài, thiết kế phải chỉ ra cách kiểm soát hoặc ghi nhận yếu tố đó.

## 5. Đối chiếu ba nguồn trước khi thực thi

Tiếp nhận riêng từng tài liệu chưa đủ. Người vận hành cần kiểm tra sự nhất quán giữa yêu cầu, kế hoạch và thiết kế để phát hiện khoảng trống trước khi tạo test run.

### 5.1. Kiểm tra truy vết từ yêu cầu đến ca kiểm thử

Mỗi yêu cầu trong phạm vi cần được liên kết tới ít nhất một điều kiện hoặc kịch bản kiểm thử phù hợp. Các ca kiểm thử phải chỉ rõ chúng xác minh yêu cầu nào. Với yêu cầu trọng yếu, cần kiểm tra cả chiều ngược lại: tiêu chí chấp nhận nào chưa có ca kiểm thử tương ứng?

Ví dụ bảng truy vết tối thiểu:

| Requirement ID | Tiêu chí chấp nhận | Scenario ID | Test case ID | Kết quả thực thi | Bằng chứng / Defect |
|---|---|---|---|---|---|
| REQ-PAY-014 | Thanh toán thành công tạo đúng một đơn hàng | SC-PAY-03 | TC-PAY-021 | Chưa chạy | Chưa có |
| REQ-PAY-014 | Thông báo thành công gửi lặp không tạo đơn trùng | SC-PAY-04 | TC-PAY-022 | Chưa chạy | Chưa có |
| REQ-PAY-014 | Thanh toán thất bại không đánh dấu đơn hàng đã thanh toán | SC-PAY-05 | TC-PAY-023 | Chưa chạy | Chưa có |

Các mã trong bảng chỉ là ví dụ. Trong dự án thực tế, phải dùng ID từ hệ thống quản lý yêu cầu và kiểm thử. Khi thực thi, cập nhật kết quả, mã lần chạy, liên kết bằng chứng và defect tương ứng để giữ được chuỗi truy vết.

### 5.2. Kiểm tra tính nhất quán giữa kế hoạch và thiết kế

Đối chiếu loại kiểm thử trong kế hoạch với loại và môi trường của từng ca. Nếu kế hoạch yêu cầu kiểm thử hồi quy trên hai trình duyệt nhưng thiết kế chỉ có ca cho một trình duyệt, cần ghi nhận phần chưa bao phủ. Nếu kế hoạch quy định chỉ dùng dữ liệu giả lập, ca kiểm thử không được âm thầm phụ thuộc vào dịch vụ thật.

Kiểm tra thêm mức ưu tiên: ca có rủi ro cao theo thiết kế cần được phản ánh trong thứ tự thực thi và lịch của kế hoạch. Nếu kế hoạch đặt tiêu chí kết thúc dựa trên mức bao phủ yêu cầu, bảng truy vết phải cung cấp dữ liệu để tính mức bao phủ đó.

### 5.3. Kiểm tra baseline và thay đổi

Ghi lại phiên bản hoặc mã revision của yêu cầu, kế hoạch và thiết kế. Xác minh các tài liệu đang nói về cùng bản phát hành, cùng phạm vi và cùng thay đổi. Khi yêu cầu thay đổi sau khi thiết kế đã được duyệt, cần đánh giá tác động tới kịch bản, dữ liệu, cấu hình, bộ hồi quy và các lần chạy trước.

Không gộp kết quả từ hai baseline khác nhau thành một kết luận duy nhất nếu chưa giải thích rõ khác biệt. Nếu ca được cập nhật trong khi đợt chạy đang diễn ra, cần ghi nhận phiên bản ca đã dùng cho từng lần thực thi.

## 6. Ví dụ tiếp nhận đầu vào cho luồng thanh toán

Giả sử nhóm chuẩn bị kiểm thử thay đổi xử lý callback từ cổng thanh toán. Trước khi chạy, người vận hành tiếp nhận và đối chiếu các thông tin sau.

**Từ yêu cầu:** `REQ-PAY-014` quy định khi cổng thanh toán xác nhận thành công, hệ thống phải ghi nhận giao dịch thành công và tạo một đơn hàng gắn với giao dịch. Nếu cùng callback được gửi lại, hệ thống không tạo đơn hàng thứ hai. Callback thất bại không được làm đơn hàng chuyển sang trạng thái đã thanh toán. Chủ sở hữu nghiệp vụ xác nhận các trạng thái và quy tắc này trong phiên bản yêu cầu đang có hiệu lực.

**Từ kế hoạch:** luồng thanh toán được đánh giá là rủi ro cao; đợt kiểm thử bao gồm kiểm thử tích hợp với sandbox của cổng thanh toán và kiểm thử hệ thống qua luồng đặt hàng. Kế hoạch xác định build, môi trường, feature flag, tài khoản thử nghiệm, dữ liệu đơn hàng, tiêu chí bắt đầu, tiêu chí kết thúc, người xử lý defect và nơi lưu request/response cùng log. Các ca thanh toán và callback lặp được ưu tiên chạy trước.

**Từ thiết kế:**

| Test case | Tiền điều kiện và thao tác chính | Kết quả mong đợi |
|---|---|---|
| TC-PAY-021 — Callback thành công | Có giao dịch đang chờ; gửi callback thành công với mã giao dịch hợp lệ. | Giao dịch chuyển sang `SUCCEEDED`; đúng một đơn hàng được liên kết và có trạng thái thanh toán phù hợp. |
| TC-PAY-022 — Callback thành công gửi lặp | Thực hiện TC-PAY-021, sau đó gửi lại cùng callback với cùng định danh giao dịch. | Hệ thống trả kết quả xử lý phù hợp với hợp đồng tích hợp; không tạo đơn hàng thứ hai và không ghi nhận thanh toán trùng. |
| TC-PAY-023 — Callback thất bại | Có giao dịch đang chờ; gửi callback thất bại theo dữ liệu sandbox. | Giao dịch được ghi nhận thất bại theo quy tắc; đơn hàng không bị đánh dấu đã thanh toán. |

Trước khi chạy, người vận hành kiểm tra mỗi ca có dữ liệu và mã giao dịch riêng phù hợp, sandbox đang hoạt động, cấu hình callback trỏ đúng môi trường và log có thể tra cứu bằng mã giao dịch. Khi chạy, lưu build, cấu hình, thời điểm, dữ liệu định danh, request/response và log. Nếu kết quả sai, tạo defect gắn với test case, requirement, lần chạy và bằng chứng. Nhờ đó, nhóm có thể xác định lỗi nằm ở quy tắc nghiệp vụ, tích hợp, cấu hình hay dữ liệu.

## 7. Xử lý khi đầu vào thiếu, mơ hồ hoặc mâu thuẫn

Không tự bổ sung quy tắc nghiệp vụ hoặc tự thay đổi phạm vi để làm cho ca kiểm thử có vẻ thực thi được. Hãy ghi nhận vấn đề ngay tại nguồn và đánh giá ảnh hưởng tới khả năng bắt đầu hoặc kết luận đợt kiểm thử.

Một bản ghi vấn đề đầu vào nên có:

- Mã vấn đề và tài liệu/phiên bản liên quan.
- Nội dung còn thiếu, mơ hồ hoặc mâu thuẫn; trích dẫn ID yêu cầu, tiêu chí hay ca bị ảnh hưởng.
- Câu hỏi cần người có thẩm quyền trả lời và quyết định cần được xác nhận.
- Ảnh hưởng nếu chưa giải quyết: không thể chuẩn bị dữ liệu, không xác định được kết quả mong đợi, thiếu bao phủ, hoặc không thể đánh giá tiêu chí kết thúc.
- Người phụ trách, thời hạn, trạng thái và liên kết tới quyết định cuối cùng.

Phân loại ảnh hưởng để xử lý:

| Tình trạng | Cách xử lý vận hành |
|---|---|
| Thiếu thông tin làm thay đổi cách xác định đạt/trượt hoặc có nguy cơ bỏ sót yêu cầu trọng yếu | Đánh dấu là blocker cho phạm vi liên quan; yêu cầu chủ sở hữu xác nhận trước khi chạy hoặc trước khi kết luận. |
| Thiếu thông tin có thể cô lập và không ảnh hưởng phần kiểm thử đã rõ | Ghi nhận phạm vi bị ảnh hưởng, tiếp tục phần độc lập nếu kế hoạch cho phép và báo cáo giới hạn. |
| Hai tài liệu đưa ra quy tắc khác nhau | Tạm dừng ca bị ảnh hưởng, xác định chủ sở hữu và yêu cầu chốt baseline có hiệu lực. |
| Thay đổi đến sau khi test run bắt đầu | Ghi nhận thời điểm và phiên bản thay đổi, phân tích tác động, quyết định ca cần cập nhật hoặc chạy lại. |

Chỉ người có thẩm quyền mới có thể xác nhận cách hiểu nghiệp vụ hoặc chấp nhận rủi ro thay cho tiêu chí đã thống nhất. Người vận hành ghi lại quyết định và cập nhật liên kết truy vết để các lần chạy sau sử dụng cùng một căn cứ.

## 8. Checklist bàn giao đầu vào cho đợt thực thi

Trước khi chuyển sang chuẩn bị môi trường và chạy kiểm thử, hãy xác nhận các điểm sau:

- [ ] Đã xác định bản phát hành, build và baseline tài liệu đang kiểm thử.
- [ ] Yêu cầu trong phạm vi có ID, chủ sở hữu, trạng thái phê duyệt và tiêu chí chấp nhận có thể kiểm chứng.
- [ ] Ràng buộc, yêu cầu phi chức năng, rủi ro và phụ thuộc liên quan đã được ghi nhận.
- [ ] Kế hoạch nêu rõ mục tiêu, phạm vi trong/ngoài, chiến lược, loại kiểm thử và thứ tự ưu tiên.
- [ ] Môi trường, cấu hình, feature flag, dữ liệu, công cụ, lịch và người phụ trách đã được xác định.
- [ ] Entry criteria, exit criteria, quy trình defect, hồi quy và báo cáo đã được thống nhất.
- [ ] Ca kiểm thử có tiền điều kiện, dữ liệu, bước thực hiện, kết quả mong đợi và hậu điều kiện cần thiết.
- [ ] Yêu cầu trọng yếu được liên kết tới kịch bản và ca kiểm thử; khoảng trống bao phủ đã được xử lý hoặc ghi nhận.
- [ ] Các tài liệu nhất quán về phiên bản, phạm vi và hành vi mong đợi.
- [ ] Blocker đã được giải quyết hoặc có quyết định được ghi nhận theo thẩm quyền.
- [ ] Nơi lưu kết quả, log, bằng chứng và defect đã sẵn sàng; mã lần chạy có thể liên kết với baseline.

Nếu một mục chưa đạt, ghi rõ phạm vi bị ảnh hưởng và quyết định có được phép tiếp tục hay không theo kế hoạch. Không đánh dấu toàn bộ đợt kiểm thử là sẵn sàng chỉ vì một số ca có thể chạy độc lập.

## 9. Mẫu ghi nhận thông tin đầu vào

Có thể dùng mẫu sau trong phiếu bàn giao hoặc test run. Thay các giá trị trong dấu ngoặc bằng thông tin thực tế và liên kết tới nguồn chính thức.

```yaml
release:
  name: "<tên bản phát hành>"
  build: "<build hoặc artifact>"
  environment: "<môi trường>"

baselines:
  requirements: "<phiên bản hoặc revision>"
  test_plan: "<phiên bản hoặc revision>"
  test_design: "<phiên bản hoặc revision>"

scope:
  included: "<thành phần và luồng trong phạm vi>"
  excluded: "<thành phần ngoài phạm vi>"
  requirement_ids:
    - "<REQ-ID>"

execution:
  test_levels: "<cấp độ kiểm thử>"
  test_types: "<loại kiểm thử>"
  entry_criteria: "<liên kết hoặc tiêu chí đã xác nhận>"
  exit_criteria: "<liên kết hoặc tiêu chí đã xác nhận>"
  test_data: "<nguồn dữ liệu và cách chuẩn bị>"
  configuration: "<cấu hình và feature flag>"

traceability:
  test_run_id: "<RUN-ID>"
  test_case_ids:
    - "<TC-ID>"
  evidence_location: "<nơi lưu bằng chứng>"
  defect_tracker: "<liên kết hệ thống defect>"

readiness:
  blockers: "<không có hoặc danh sách vấn đề>"
  decision: "<ready / ready-with-limitations / blocked>"
  approved_by: "<người xác nhận>"
  approved_at: "<thời điểm xác nhận>"
```

Mẫu này là bản ghi bàn giao, không thay thế các tài liệu nguồn. Khi thông tin thay đổi, cập nhật liên kết và revision tương ứng để có thể xác định chính xác dữ liệu nào đã được dùng trong từng lần chạy.

## 10. Kết quả cần có sau bước tiếp nhận

Kết thúc bước tiếp nhận, người vận hành cần có một bộ đầu vào đủ để chuyển sang chuẩn bị và thực thi: baseline yêu cầu đã xác định; kế hoạch có phạm vi, chiến lược và tiêu chí kiểm soát; thiết kế có các ca kiểm thử truy vết được; các phụ thuộc về môi trường, cấu hình và dữ liệu đã rõ; cùng danh sách vấn đề còn mở và quyết định về mức độ sẵn sàng.

Trong suốt đợt kiểm thử, hãy giữ liên kết giữa yêu cầu, ca kiểm thử, test run, bằng chứng và defect. Đây là cơ sở để tái lập kết quả, phân tích thất bại, lựa chọn kiểm thử hồi quy và bảo trì test suite trong CI/CD. Một kết luận kiểm thử chỉ có ý nghĩa khi người đọc biết nhóm đã kiểm thử phiên bản nào, theo tiêu chí nào, trong điều kiện nào và dựa trên bằng chứng nào.
