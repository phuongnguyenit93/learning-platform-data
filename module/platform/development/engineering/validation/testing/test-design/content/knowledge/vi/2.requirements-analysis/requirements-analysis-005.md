# Tìm yêu cầu thiếu, mâu thuẫn hoặc không đo lường được

Phân tích yêu cầu là bước biến tài liệu, quy tắc nghiệp vụ và trao đổi với bên liên quan thành một cơ sở kiểm thử đủ rõ để thiết kế test case. Trong công việc thiết kế kiểm thử, người kiểm thử cần phát hiện sớm những chỗ yêu cầu chưa nói đến, tự mâu thuẫn hoặc dùng tiêu chí không thể xác minh. Nếu các điểm này bị bỏ qua, nhóm có thể viết test case dựa trên cách hiểu riêng, tạo ra kết quả mong đợi không thống nhất hoặc bỏ sót hành vi quan trọng.

Bài học này tập trung vào ba nhóm vấn đề: **yêu cầu thiếu**, **yêu cầu mâu thuẫn** và **yêu cầu không đo lường được**. Các vấn đề liên quan như diễn đạt mơ hồ, trùng lặp, không khả thi và thiếu khả năng truy vết cũng cần được nhận diện vì chúng ảnh hưởng trực tiếp đến khả năng kiểm thử.

## 1. Vì sao phải phân tích chất lượng yêu cầu trước khi thiết kế test?

Yêu cầu là cơ sở để xác định hệ thống cần làm gì, trong điều kiện nào và kết quả nào được xem là đúng. Test case chỉ đáng tin cậy khi có thể truy ngược kết quả mong đợi về một yêu cầu đã được thống nhất.

Hãy xét câu: “Hệ thống cho phép học viên đăng ký khóa học còn chỗ và xử lý nhanh chóng.” Câu này gợi ra một chức năng, nhưng chưa đủ để kiểm thử nhất quán:

- “Học viên” là tất cả tài khoản hay chỉ tài khoản đã xác minh?
- “Còn chỗ” được kiểm tra tại thời điểm mở trang hay thời điểm xác nhận đăng ký?
- Nếu hai người đăng ký chỗ cuối cùng cùng lúc thì xử lý thế nào?
- Người học đã đăng ký khóa học có được đăng ký lại không?
- “Nhanh chóng” có nghĩa là bao lâu, trong điều kiện tải nào?

Hai người kiểm thử có thể diễn giải các câu hỏi này theo hai cách khác nhau và tạo ra hai kết quả mong đợi khác nhau. Vì vậy, phân tích yêu cầu không chỉ là đọc và tóm tắt tài liệu. Đó là quá trình kiểm tra xem mỗi quy tắc có đủ rõ, đầy đủ, nhất quán và có thể xác minh hay chưa.

Phân tích sớm mang lại các lợi ích sau:

- Giảm việc viết lại test case khi quy tắc nghiệp vụ được làm rõ muộn.
- Phát hiện rủi ro trước khi phần mềm hoàn thành hoặc trước khi dữ liệu kiểm thử được chuẩn bị.
- Giúp bên nghiệp vụ, phân tích viên, phát triển và kiểm thử thống nhất cách hiểu.
- Tạo căn cứ để xác định phạm vi, mức ưu tiên và độ bao phủ kiểm thử.
- Làm rõ những quyết định chưa được đưa ra thay vì để nhóm tự suy đoán.

## 2. Thế nào là một yêu cầu có chất lượng?

Một yêu cầu tốt cần đáp ứng nhiều đặc tính. Tùy loại yêu cầu, mức độ chi tiết có thể khác nhau, nhưng các đặc tính sau là cơ sở hữu ích để rà soát.

| Đặc tính | Câu hỏi rà soát | Dấu hiệu có vấn đề |
|---|---|---|
| Cần thiết và đúng | Yêu cầu có phản ánh nhu cầu hoặc quy tắc đã được xác nhận không? | Không rõ ai yêu cầu hoặc không có căn cứ nghiệp vụ |
| Rõ ràng, đơn nghĩa | Người đọc có hiểu cùng một cách không? | Từ ngữ như “nhanh”, “hợp lý”, “thường xuyên” không được định nghĩa |
| Đầy đủ | Đã nêu điều kiện, kết quả và ngoại lệ quan trọng chưa? | Chỉ mô tả luồng thành công |
| Nhất quán | Có xung đột với yêu cầu hoặc quy tắc khác không? | Hai tài liệu quy định hai giới hạn khác nhau |
| Khả thi | Có thể triển khai và vận hành trong ràng buộc thực tế không? | Đòi hỏi dữ liệu hoặc khả năng hệ thống không có |
| Có thể xác minh | Có thể xác định Pass/Fail bằng quan sát hoặc đo lường không? | Kết quả chỉ được mô tả là “tốt” hoặc “thân thiện” |
| Đơn nhất | Mỗi yêu cầu có tập trung vào một nghĩa vụ chính không? | Một câu gộp nhiều quy tắc độc lập |
| Có thể truy vết | Có ID, nguồn và liên kết đến mục tiêu liên quan không? | Không xác định được nguồn hoặc phạm vi bị ảnh hưởng |
| Có mức ưu tiên | Có biết yêu cầu nào quan trọng hơn khi phải lựa chọn không? | Mọi yêu cầu đều được coi là khẩn cấp |

Các đặc tính này hỗ trợ lẫn nhau. Một yêu cầu có thể rõ ràng nhưng chưa đầy đủ; có thể đầy đủ nhưng không khả thi; hoặc có thể đo được nhưng mâu thuẫn với một quy tắc khác. Do đó, không nên chỉ dùng một câu hỏi “yêu cầu đã rõ chưa?” để kết luận.

## 3. Nhận diện yêu cầu thiếu

Yêu cầu thiếu (incomplete requirement) là yêu cầu chưa nêu đủ thông tin cần thiết để hiểu phạm vi, điều kiện, hành vi hoặc kết quả mong đợi. Phần thiếu có thể nằm trong một câu, một luồng nghiệp vụ, một nhóm dữ liệu hoặc toàn bộ một trường hợp ngoại lệ.

### 3.1. Các dấu hiệu thường gặp

- Chỉ mô tả luồng thành công mà không nói hệ thống xử lý dữ liệu không hợp lệ thế nào.
- Thiếu điều kiện trước, vai trò hoặc quyền của người thực hiện.
- Không nêu giới hạn đầu vào, đơn vị, định dạng hoặc quy tắc làm tròn.
- Không xác định trạng thái ban đầu và trạng thái cuối của quy trình.
- Không nói điều gì xảy ra khi dịch vụ phụ thuộc bị lỗi, hết thời gian chờ hoặc trả dữ liệu không hợp lệ.
- Không quy định hành vi khi có yêu cầu lặp lại hoặc nhiều thao tác xảy ra đồng thời.
- Không xác định dữ liệu được lưu, cập nhật, từ chối hay giữ nguyên.
- Thiếu quy tắc về thông báo, nhật ký, thông báo cho người dùng hoặc tác động phụ cần thiết.

Không phải mọi trường hợp đều cần mô tả chi tiết ở cùng một cấp. Tuy nhiên, nếu một thông tin ảnh hưởng đến hành vi cần kiểm thử hoặc tiêu chí Pass/Fail, nhóm phải xác định thông tin đó ở đâu và ai có quyền quyết định.

### 3.2. Ví dụ: đăng ký khóa học trực tuyến

Giả sử yêu cầu ban đầu viết:

> Học viên có thể đăng ký khóa học nếu khóa học còn chỗ.

Yêu cầu này chưa trả lời một số câu hỏi:

| Khía cạnh | Thông tin còn thiếu | Câu hỏi cần làm rõ |
|---|---|---|
| Điều kiện tài khoản | Tài khoản nào được đăng ký? | Tài khoản chưa xác minh hoặc bị khóa có được phép không? |
| Điều kiện khóa học | Khóa học ở trạng thái nào mới đăng ký được? | Khóa học nháp, đã bắt đầu hoặc đã kết thúc có được đăng ký không? |
| Sức chứa | Khi nào xác nhận còn chỗ? | Hệ thống giữ chỗ hay chỉ kiểm tra số chỗ tại lúc gửi yêu cầu? |
| Đăng ký lặp | Học viên đã tham gia có thể đăng ký lại không? | Có cho phép học lại hoặc đăng ký nhiều lớp cùng khóa không? |
| Điều kiện học tập | Có yêu cầu tiên quyết không? | Học viên chưa hoàn thành khóa học bắt buộc xử lý ra sao? |
| Lịch học | Có kiểm tra trùng lịch không? | Hai khóa có giờ học giao nhau có được đăng ký đồng thời không? |
| Hủy đăng ký | Có thể hủy trong điều kiện nào? | Chỗ được giải phóng và danh sách chờ được xử lý thế nào? |
| Lỗi và đồng thời | Hai người cùng chọn chỗ cuối thì sao? | Chỉ một người được xác nhận hay hệ thống có cơ chế chờ? |

Những câu hỏi này không có nghĩa mọi hệ thống đều phải hỗ trợ tất cả hành vi được liệt kê. Mục tiêu là xác định quy tắc nào cần có quyết định rõ ràng. Một câu trả lời được xác nhận có thể là “không hỗ trợ đăng ký lại” hoặc “không kiểm tra trùng lịch”; điều quan trọng là nhóm không tự suy diễn từ sự im lặng của tài liệu.

### 3.3. Cách tìm phần bị thiếu

Có thể rà soát yêu cầu theo các góc nhìn sau:

1. **Tác nhân và quyền:** Ai thực hiện? Vai trò nào được phép? Vai trò nào bị từ chối?
2. **Điều kiện trước:** Dữ liệu, trạng thái, cấu hình hoặc quyền nào phải tồn tại trước thao tác?
3. **Kích hoạt và đầu vào:** Sự kiện nào bắt đầu xử lý? Đầu vào có kiểu, miền giá trị, đơn vị và định dạng gì?
4. **Luồng chính:** Hệ thống thực hiện những bước nào khi mọi điều kiện đều hợp lệ?
5. **Luồng thay thế và ngoại lệ:** Điều gì xảy ra khi một điều kiện không đạt, dữ liệu sai hoặc thành phần phụ thuộc gặp lỗi?
6. **Kết quả và tác động:** Trạng thái, dữ liệu, thông báo, giao dịch hoặc thông báo sự kiện nào được tạo ra?
7. **Ranh giới và thời gian:** Có giới hạn số lượng, thời hạn, thứ tự hoặc thời gian chờ nào?
8. **Đồng thời và lặp lại:** Điều gì xảy ra khi thao tác gửi lại, xử lý trùng hoặc nhiều người cùng thực hiện?
9. **Yêu cầu phi chức năng:** Có yêu cầu về hiệu năng, bảo mật, khả năng truy cập, độ tin cậy hoặc lưu giữ dữ liệu không?

Không cần thêm tất cả các câu hỏi vào mọi yêu cầu. Hãy chọn những góc nhìn phù hợp với chức năng và rủi ro của nó.

## 4. Nhận diện yêu cầu mâu thuẫn

Yêu cầu mâu thuẫn (conflicting requirement) xuất hiện khi hai hay nhiều quy định không thể đồng thời được đáp ứng trong cùng điều kiện, hoặc khi các nguồn tài liệu đưa ra hành vi khác nhau cho một tình huống.

Mâu thuẫn có thể nằm trong cùng một tài liệu, giữa các tài liệu, giữa yêu cầu và tiêu chí chấp nhận, hoặc giữa yêu cầu mới với quy tắc đang vận hành.

### 4.1. Dấu hiệu mâu thuẫn

- Hai giới hạn khác nhau được áp dụng cho cùng một đối tượng và cùng điều kiện.
- Một yêu cầu cho phép hành động nhưng yêu cầu khác cấm hành động đó.
- Hai quy tắc quy định thứ tự xử lý khác nhau.
- Trạng thái được mô tả là vừa hợp lệ vừa không hợp lệ trong cùng điều kiện.
- Yêu cầu chức năng xung đột với yêu cầu bảo mật, quyền riêng tư hoặc vận hành.
- Tài liệu mới sửa một quy tắc nhưng tài liệu cũ vẫn được tham chiếu ở nơi khác.

Cần phân biệt mâu thuẫn thật với các quy tắc có phạm vi khác nhau. Ví dụ, giới hạn đăng ký có thể khác nhau theo loại khóa học hoặc nhóm học viên. Trước khi kết luận, hãy so sánh đối tượng, điều kiện, thời điểm áp dụng, phạm vi và phiên bản của từng quy tắc.

### 4.2. Ví dụ về giới hạn sức chứa

Giả sử hai nguồn mô tả cùng một lớp học:

- Tài liệu yêu cầu chức năng ghi: mỗi lớp có tối đa 30 học viên.
- Tiêu chí chấp nhận của user story ghi: học viên thứ 31 vẫn có thể đăng ký nếu lớp chưa bắt đầu.
- Quy tắc vận hành ghi: sau khi lớp đạt sức chứa, hệ thống chuyển các đăng ký tiếp theo vào danh sách chờ.

Nếu ba quy tắc này cùng áp dụng cho một lớp, nhóm chưa thể xác định kết quả mong đợi cho yêu cầu đăng ký tiếp theo. Người kiểm thử không nên tự chọn một tài liệu theo cảm tính.

Cách xử lý:

1. Ghi lại nguyên văn các phát biểu và nguồn của chúng.
2. Xác nhận chúng có cùng phạm vi, đối tượng và phiên bản hay không.
3. Nêu tình huống cụ thể khiến các quy tắc cho kết quả khác nhau.
4. Đánh giá tác động đến nghiệp vụ, dữ liệu, người dùng và test case.
5. Gửi câu hỏi đến chủ sở hữu yêu cầu hoặc người có thẩm quyền quyết định.
6. Ghi nhận quyết định, người xác nhận, ngày hiệu lực và tài liệu cần cập nhật.
7. Rà soát lại các test case và liên kết bị ảnh hưởng.

Không nên giải quyết mâu thuẫn bằng cách âm thầm chọn quy tắc xuất hiện gần nhất, quy tắc có vẻ hợp lý nhất hoặc quy tắc dễ triển khai nhất. Nếu cần đưa ra giả định tạm thời để tiếp tục công việc, phải ghi rõ giả định, phạm vi áp dụng, người chấp thuận và những test case đang phụ thuộc vào giả định đó.

### 4.3. Phân biệt mâu thuẫn với ngoại lệ có chủ đích

Hai yêu cầu khác nhau không nhất thiết mâu thuẫn nếu chúng có điều kiện áp dụng khác nhau.

Ví dụ:

- Học viên thông thường chỉ được đăng ký tối đa ba khóa trong một học kỳ.
- Học viên thuộc chương trình đặc biệt được đăng ký tối đa năm khóa nếu có phê duyệt.

Đây có thể là hai quy tắc hợp lệ nếu điều kiện về chương trình và phê duyệt được định nghĩa rõ. Nếu yêu cầu không nói cách xác định nhóm đặc biệt hoặc cách xử lý khi thiếu phê duyệt, vấn đề có thể là thiếu thông tin hoặc mơ hồ thay vì mâu thuẫn trực tiếp.

## 5. Nhận diện yêu cầu không đo lường được

Yêu cầu không đo lường được (non-measurable requirement) là yêu cầu không cung cấp tiêu chí đủ khách quan để xác định hệ thống đã đáp ứng hay chưa. Một yêu cầu có thể mô tả đúng mong muốn nhưng vẫn chưa thể chuyển thành kết quả kiểm thử có thể đánh giá.

### 5.1. Các từ ngữ dễ gây khó khăn

| Cách viết chưa đo lường được | Vấn đề cần làm rõ |
|---|---|
| Hệ thống phản hồi nhanh | Thời gian phản hồi tối đa, phân vị, tải và môi trường đo |
| Giao diện thân thiện | Nhiệm vụ nào, nhóm người dùng nào, tiêu chí hoàn thành nào |
| Dữ liệu được bảo mật | Dữ liệu nào, khỏi tác nhân nào, biện pháp và kết quả cần xác minh |
| Hệ thống hoạt động ổn định | Tỷ lệ sẵn sàng, thời gian quan sát và cách tính thời gian gián đoạn |
| Tìm kiếm cho kết quả chính xác | Định nghĩa mức liên quan, dữ liệu kiểm tra và tiêu chí đánh giá |
| Hỗ trợ nhiều người dùng | Số người dùng đồng thời, kiểu tải và hành vi cần duy trì |
| Thông báo được gửi kịp thời | Thời hạn, điểm bắt đầu tính và trường hợp loại trừ |

Các từ như “nhanh”, “ổn định” hoặc “dễ sử dụng” không nhất thiết phải loại bỏ. Chúng có thể giữ vai trò mục tiêu định tính, nhưng cần được bổ sung tiêu chí có thể quan sát nếu dùng để nghiệm thu hoặc xác định Pass/Fail.

### 5.2. Chuyển mong muốn thành tiêu chí có thể kiểm chứng

Một yêu cầu đo lường được thường xác định:

- **Đối tượng đo:** thao tác, giao dịch, màn hình, dữ liệu hoặc người dùng nào?
- **Chỉ số:** thời gian, số lượng, tỷ lệ, trạng thái, độ chính xác hoặc điều kiện nào?
- **Ngưỡng hoặc điều kiện đạt:** giá trị tối đa, tối thiểu, khoảng cho phép hoặc quy tắc so sánh nào?
- **Điều kiện đo:** tải, thiết bị, môi trường, dữ liệu và cấu hình nào?
- **Cách quan sát:** log, API, giao diện, báo cáo, dữ liệu lưu trữ hay công cụ đo nào?
- **Quy tắc tính:** thời điểm bắt đầu, thời điểm kết thúc, mẫu số, cửa sổ đo và cách xử lý ngoại lệ nào?

Ví dụ, câu “trang danh sách khóa học phải tải nhanh” có thể được chuyển thành tiêu chí dạng:

> Trong môi trường kiểm thử đã thống nhất, với bộ dữ liệu và mức tải được xác định, 95% yêu cầu tải trang danh sách khóa học hoàn tất trong không quá 2 giây, tính từ lúc gửi yêu cầu đến khi nội dung chính sẵn sàng.

Con số 2 giây và mức tải phải được bên liên quan xác nhận dựa trên mục tiêu sản phẩm và khả năng vận hành. Đây là ví dụ về cấu trúc tiêu chí, không phải ngưỡng mặc định phù hợp với mọi hệ thống. Nếu chỉ đo thời gian phản hồi máy chủ nhưng người dùng vẫn phải chờ nội dung hiển thị, phép đo có thể chưa phản ánh đúng mục tiêu.

### 5.3. Viết tiêu chí chấp nhận theo tình huống

Cấu trúc Given–When–Then giúp nêu rõ điều kiện, hành động và kết quả:

~~~gherkin
Scenario: Đăng ký khi lớp còn chỗ
  Given học viên có tài khoản hợp lệ
    And lớp học đang mở đăng ký
    And lớp còn ít nhất một chỗ
  When học viên xác nhận đăng ký
  Then hệ thống tạo một bản ghi đăng ký
    And số chỗ còn lại giảm đi một
    And học viên nhìn thấy trạng thái đăng ký thành công
~~~

Để tiêu chí này có thể dùng làm cơ sở kiểm thử, nhóm vẫn cần làm rõ cách định nghĩa “tài khoản hợp lệ”, thời điểm giữ chỗ, tính duy nhất của bản ghi và cách xử lý đăng ký đồng thời. Given–When–Then giúp trình bày quy tắc, nhưng không tự bổ sung những quyết định nghiệp vụ còn thiếu.

Với yêu cầu phi chức năng, có thể dùng cấu trúc tương tự nhưng phải nêu rõ điều kiện đo và chỉ số. Ví dụ: “Trong điều kiện tải X đã thống nhất, ít nhất Y% yêu cầu hoàn tất trong Z giây”. Các tham số X, Y và Z cần được xác nhận, quản lý phiên bản và đo bằng cách có thể lặp lại.

## 6. Phân biệt các loại vấn đề dễ nhầm lẫn

Một câu yêu cầu có thể gặp nhiều vấn đề cùng lúc. Việc phân loại đúng giúp gửi câu hỏi đến đúng người và tránh sửa sai phần nội dung.

| Loại vấn đề | Ý nghĩa | Ví dụ | Hướng xử lý |
|---|---|---|---|
| Thiếu (incomplete) | Chưa có thông tin cần thiết | Không nêu điều kiện hủy đăng ký | Bổ sung quy tắc còn thiếu |
| Mâu thuẫn (conflicting) | Các quy tắc không thể cùng đúng trong một phạm vi | Hai nguồn đưa ra sức chứa khác nhau | Xác định chủ sở hữu và chốt quy tắc |
| Mơ hồ (ambiguous) | Có nhiều cách hiểu hợp lý | “Đăng ký sớm” không có mốc thời gian | Định nghĩa thuật ngữ và điều kiện |
| Không đo lường được (not measurable) | Không có tiêu chí Pass/Fail khách quan | “Tìm kiếm chính xác” | Xác định chỉ số và ngưỡng |
| Trùng lặp (duplicate) | Nhiều yêu cầu diễn đạt cùng nghĩa | Hai mục cùng quy định khóa tài khoản khi bị đình chỉ | Hợp nhất hoặc xác định nguồn chuẩn |
| Không khả thi (infeasible) | Không đáp ứng được ràng buộc thực tế | Yêu cầu thời gian xử lý thấp hơn giới hạn phụ thuộc đã biết | Phân tích ràng buộc và thương lượng |
| Không truy vết được (untraceable) | Không rõ nguồn hoặc mục tiêu | Yêu cầu không có ID, chủ sở hữu | Bổ sung nguồn, ID và liên kết |

Ví dụ, “Hệ thống phải luôn phản hồi tức thì” vừa mơ hồ vì “tức thì” chưa có định nghĩa, vừa không đo lường được vì thiếu ngưỡng và điều kiện đo. Nếu một tài liệu khác quy định thời gian phản hồi tối đa khác, vấn đề mâu thuẫn cũng xuất hiện. Có thể ghi nhận nhiều nhãn cho cùng một phát hiện khi chúng mô tả các khía cạnh khác nhau.

## 7. Quy trình rà soát và làm rõ yêu cầu

Một quy trình có cấu trúc giúp nhóm xử lý phát hiện nhất quán và bảo đảm quyết định cuối cùng được phản ánh vào test case.

### Bước 1: Thu thập nguồn và xác định phạm vi

Tập hợp các nguồn được phép dùng làm cơ sở: yêu cầu, user story, tiêu chí chấp nhận, quy tắc nghiệp vụ, đặc tả giao diện hoặc API, tài liệu vận hành và quyết định đã được phê duyệt. Ghi lại phiên bản, ngày hiệu lực, người sở hữu và phạm vi áp dụng.

Không coi mọi ghi chú hoặc trao đổi chưa xác nhận là yêu cầu chính thức. Nếu hai nguồn có mức thẩm quyền khác nhau, cần biết quy trình của tổ chức quy định nguồn nào có quyền quyết định.

### Bước 2: Tách yêu cầu thành các phát biểu có thể rà soát

Một câu dài có thể chứa nhiều quy tắc. Hãy tách chúng thành các phát biểu nhỏ, mỗi phát biểu mô tả một nghĩa vụ hoặc điều kiện chính. Gắn ID tạm hoặc ID chính thức để dễ thảo luận và truy vết.

Ví dụ, câu “Học viên hợp lệ có thể đăng ký lớp còn chỗ và nhận email xác nhận” có thể tách thành:

- Điều kiện tài khoản được phép đăng ký.
- Điều kiện lớp được mở đăng ký.
- Quy tắc kiểm tra và giữ chỗ.
- Quy tắc tạo bản ghi đăng ký.
- Điều kiện gửi email xác nhận.
- Hành vi khi gửi email thất bại.

Việc tách giúp phát hiện yêu cầu nào chưa được mô tả và tránh một test case phải xác minh quá nhiều hành vi độc lập.

### Bước 3: Rà soát theo checklist chất lượng

Với từng phát biểu, kiểm tra tính rõ ràng, đầy đủ, nhất quán, khả thi, đo lường được, đơn nhất và truy vết được. Đánh dấu câu hỏi chưa có câu trả lời thay vì tự điền bằng giả định.

### Bước 4: Đối chiếu chéo

So sánh các yêu cầu liên quan theo cùng một đối tượng và điều kiện. Đối chiếu luồng giao diện với quy tắc nghiệp vụ, API với dữ liệu, yêu cầu chức năng với yêu cầu phi chức năng, và yêu cầu mới với quy tắc đã được phê duyệt.

Đặc biệt kiểm tra các con số, đơn vị, giới hạn, vai trò, trạng thái và thời điểm hiệu lực. Đây là những nơi dễ phát sinh sai khác giữa tài liệu.

### Bước 5: Đặt câu hỏi làm rõ có trọng tâm

Một câu hỏi tốt cần chỉ ra:

- Nội dung hoặc ID yêu cầu đang được xem xét.
- Điểm chưa rõ hoặc hai phát biểu đang khác nhau.
- Tình huống cụ thể khiến nhóm không xác định được hành vi.
- Các phương án cần người có thẩm quyền lựa chọn, nếu có.
- Ảnh hưởng đến thiết kế, dữ liệu hoặc kế hoạch kiểm thử.

Ví dụ:

> Với yêu cầu REQ-COURSE-12, hai học viên có thể gửi đăng ký đồng thời khi lớp chỉ còn một chỗ. Hệ thống cần xác nhận một đăng ký và từ chối đăng ký còn lại, hay đưa một yêu cầu vào danh sách chờ? Quyết định này ảnh hưởng đến kết quả mong đợi, trạng thái chỗ còn lại và cách kiểm tra xử lý đồng thời.

Câu hỏi nêu tình huống và tác động cụ thể sẽ dễ được trả lời hơn câu chung chung “Quy tắc đăng ký đã đầy đủ chưa?”.

### Bước 6: Ghi nhận quyết định và cập nhật nguồn

Lưu câu trả lời cùng người xác nhận, ngày quyết định, phạm vi và nguồn được cập nhật. Nếu câu trả lời làm thay đổi yêu cầu, cần sửa tài liệu chuẩn hoặc tạo phiên bản mới theo quy trình quản lý thay đổi. Không để quyết định chỉ tồn tại trong tin nhắn hoặc trí nhớ của một thành viên.

### Bước 7: Cập nhật thiết kế kiểm thử và truy vết

Rà soát test condition, test case, dữ liệu, kết quả mong đợi và mức ưu tiên bị ảnh hưởng. Bổ sung trường hợp mới nếu quyết định tạo ra nhánh hoặc trạng thái mới; bỏ hoặc sửa trường hợp cũ nếu nó dựa trên quy tắc đã thay đổi. Giữ liên kết từ yêu cầu đến test case để có thể kiểm tra tác động về sau.

## 8. Ghi nhận phát hiện để theo dõi đến khi được giải quyết

Không nên chỉ ghi “yêu cầu chưa rõ” trong ghi chú cá nhân. Hãy dùng một bản ghi phát hiện có cấu trúc để các bên có thể theo dõi, quyết định và kiểm tra lại.

| Trường thông tin | Nội dung |
|---|---|
| Finding ID | Mã duy nhất của phát hiện |
| Requirement ID | Yêu cầu hoặc tiêu chí bị ảnh hưởng |
| Nguồn và phiên bản | Tài liệu, mục, phiên bản hoặc đường dẫn |
| Loại vấn đề | Thiếu, mâu thuẫn, mơ hồ, không đo lường được, trùng lặp... |
| Nội dung hiện tại | Trích dẫn ngắn phần cần rà soát |
| Tình huống minh họa | Điều kiện khiến vấn đề ảnh hưởng đến hành vi |
| Tác động | Rủi ro đối với chức năng, dữ liệu, người dùng hoặc kiểm thử |
| Câu hỏi / đề xuất | Thông tin cần xác nhận hoặc phương án cần xem xét |
| Người quyết định | Chủ sở hữu nghiệp vụ hoặc người có thẩm quyền |
| Trạng thái | Mới, đang làm rõ, đã quyết định, đã cập nhật, chấp nhận rủi ro |
| Liên kết kiểm thử | Test condition và test case bị ảnh hưởng |

Ví dụ một phát hiện:

| Trường | Giá trị minh họa |
|---|---|
| Finding ID | FIND-COURSE-04 |
| Requirement ID | REQ-COURSE-12 |
| Loại vấn đề | Thiếu / mơ hồ |
| Nội dung hiện tại | “Đăng ký khi lớp còn chỗ” |
| Tình huống | Hai yêu cầu đăng ký đến đồng thời khi còn một chỗ |
| Tác động | Chưa xác định được số đăng ký hợp lệ và trạng thái sức chứa sau xử lý |
| Câu hỏi | Hệ thống xác nhận theo thứ tự tiếp nhận hay đưa yêu cầu còn lại vào danh sách chờ? |
| Trạng thái | Đang làm rõ |

Bản ghi này không tự thay thế yêu cầu chính thức. Khi có quyết định, hãy cập nhật nguồn yêu cầu và giữ lại lịch sử phát hiện để biết vì sao test case đã thay đổi.

## 9. Chuyển yêu cầu đã làm rõ thành cơ sở kiểm thử

Sau khi các điểm quan trọng được giải quyết, hãy kiểm tra lại xem yêu cầu đã đủ để thiết kế test chưa. Một yêu cầu có thể xem là sẵn sàng cho thiết kế kiểm thử khi:

- Có ID hoặc cách nhận diện ổn định.
- Có nguồn, phiên bản và người sở hữu.
- Xác định rõ tác nhân, điều kiện áp dụng và hành vi cần có.
- Các đầu vào quan trọng có kiểu, miền giá trị, đơn vị hoặc quy tắc hợp lệ.
- Kết quả mong đợi có thể quan sát hoặc đo lường.
- Ngoại lệ quan trọng và các trạng thái liên quan đã được xem xét.
- Không còn mâu thuẫn chưa giải quyết trong phạm vi đang kiểm thử.
- Các giả định còn lại được ghi rõ và được người có thẩm quyền chấp thuận.
- Có liên kết đến mục tiêu nghiệp vụ và các yêu cầu liên quan.

Không phải mọi yêu cầu đều phải có mọi chi tiết ngay trong một câu. Thông tin có thể nằm ở tài liệu liên kết, mô hình trạng thái, bảng quy tắc hoặc tiêu chí chấp nhận. Điều cần bảo đảm là người thiết kế và người thực hiện có thể tìm được nguồn chuẩn, hiểu cùng một quy tắc và xác định kết quả kiểm tra.

Nếu một câu hỏi chưa được trả lời nhưng không ảnh hưởng đến phạm vi hiện tại, có thể ghi nhận và quản lý như một điểm tồn đọng. Nếu nó ảnh hưởng trực tiếp đến hành vi hoặc kết quả Pass/Fail, cần xử lý trước khi xem test case phụ thuộc vào nó là hoàn chỉnh.

## 10. Checklist thực hành

Trước khi chuyển một nhóm yêu cầu sang thiết kế test case, hãy rà soát các câu hỏi sau:

**Về tính đầy đủ**

- Ai thực hiện và cần quyền gì?
- Điều kiện trước và dữ liệu đầu vào đã rõ chưa?
- Luồng thành công, luồng thay thế và ngoại lệ quan trọng đã được mô tả chưa?
- Trạng thái, tác động dữ liệu và phản hồi sau thao tác đã rõ chưa?
- Các trường hợp lặp lại, đồng thời, hết thời gian hoặc lỗi phụ thuộc đã được xem xét chưa?

**Về tính nhất quán**

- Các giới hạn, đơn vị, tên trạng thái và thuật ngữ có thống nhất không?
- Yêu cầu có xung đột với tiêu chí chấp nhận hoặc quy tắc khác không?
- Các ngoại lệ có điều kiện và phạm vi áp dụng rõ không?
- Phiên bản và nguồn có đang được dùng đúng không?

**Về khả năng đo lường**

- Có thể xác định kết quả Pass/Fail bằng tiêu chí khách quan không?
- Các từ định tính đã được làm rõ bằng chỉ số hoặc tiêu chí quan sát chưa?
- Điều kiện đo, dữ liệu, môi trường và cách tính đã được xác định chưa?
- Có nguồn đáng tin cậy để quan sát kết quả không?

**Về quản lý và truy vết**

- Mỗi yêu cầu có ID, nguồn và người sở hữu không?
- Phát hiện chưa giải quyết có người phụ trách và trạng thái theo dõi không?
- Quyết định làm rõ có được lưu trong nguồn chuẩn không?
- Test case và kết quả mong đợi đã được cập nhật theo quyết định mới chưa?

## 11. Những sai sót thường gặp khi rà soát yêu cầu

**Tự suy đoán phần còn thiếu:** Người kiểm thử điền vào khoảng trống bằng hành vi quen thuộc từ dự án trước. Điều này có thể tạo ra test case không phản ánh nghiệp vụ hiện tại. Hãy đặt câu hỏi, ghi giả định và xin xác nhận.

**Chỉ rà soát câu chữ:** Một yêu cầu có thể viết rất rõ nhưng vẫn thiếu ngoại lệ, trạng thái hoặc điều kiện vận hành. Hãy kiểm tra cả hành vi theo luồng và tác động dữ liệu.

**Coi mọi khác biệt là mâu thuẫn:** Quy tắc có thể khác nhau theo vai trò, loại sản phẩm, thời gian hoặc phiên bản. Hãy so sánh phạm vi trước khi kết luận.

**Dùng con số tùy ý để làm yêu cầu có vẻ đo được:** Một ngưỡng hiệu năng hoặc tỷ lệ lỗi không có căn cứ có thể dẫn đến nghiệm thu sai. Hãy để chủ sở hữu yêu cầu xác nhận mục tiêu, điều kiện đo và ngưỡng.

**Ghi nhận phát hiện nhưng không theo đến quyết định:** Nếu câu trả lời không được cập nhật vào tài liệu chuẩn, thành viên khác vẫn có thể sử dụng cách hiểu cũ. Hãy theo dõi đến khi nguồn yêu cầu và test case liên quan được cập nhật.

**Đánh đồng độ bao phủ tài liệu với độ sẵn sàng kiểm thử:** Một yêu cầu đã có ID và được liên kết với test case vẫn có thể không kiểm thử được nếu kết quả mong đợi chưa rõ. Hãy đánh giá chất lượng nội dung, không chỉ sự tồn tại của liên kết.

## Kết luận

Tìm yêu cầu thiếu, mâu thuẫn hoặc không đo lường được giúp nhóm xây dựng một cơ sở kiểm thử đáng tin cậy. Người kiểm thử cần rà soát điều kiện, đầu vào, luồng ngoại lệ, giới hạn, trạng thái và kết quả; đối chiếu các nguồn để phát hiện xung đột; chuyển mong muốn định tính thành tiêu chí có thể xác minh; và theo dõi câu hỏi đến khi có quyết định chính thức. Khi yêu cầu đã rõ và truy vết được, test case mới có thể phản ánh đúng quy tắc nghiệp vụ và cho kết quả Pass/Fail nhất quán.
