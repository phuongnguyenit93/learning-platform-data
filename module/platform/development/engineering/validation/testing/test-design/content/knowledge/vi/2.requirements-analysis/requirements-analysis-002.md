# Tách hành vi quan sát được khỏi mô tả cách triển khai

Trong **VALIDATION_TESTING_TEST_DESIGN**, thiết kế kiểm thử bắt đầu từ việc hiểu hệ thống phải làm gì đối với người dùng và các hệ thống liên quan. Một yêu cầu có thể đồng thời mô tả kết quả nghiệp vụ, giao diện, cấu trúc dữ liệu và cách lập trình viên dự định xây dựng chức năng. Nếu xem tất cả những chi tiết đó là tiêu chí nghiệm thu, bộ kiểm thử sẽ dễ phụ thuộc vào mã nguồn hiện tại và bỏ sót điều người dùng thực sự cần.

Tách hành vi quan sát được khỏi mô tả cách triển khai giúp chuyển yêu cầu thành test case có đầu vào, kết quả kỳ vọng và bằng chứng kiểm tra rõ ràng. Cách làm này cũng tạo nền tảng để áp dụng phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro.

## 1. Phân biệt hành vi và cách triển khai

**Hành vi quan sát được** là điều một tác nhân có thể nhận biết khi tương tác với hệ thống qua một giao diện hoặc hợp đồng đã xác định. Tác nhân có thể là người dùng, ứng dụng khách, dịch vụ tích hợp hoặc nhân viên vận hành. Hành vi thường thể hiện qua:

- **Điều kiện và ngữ cảnh:** ai thực hiện, trạng thái ban đầu ra sao, có quyền gì và dữ liệu liên quan có hợp lệ không.
- **Đầu vào và hành động:** dữ liệu được gửi, thao tác được thực hiện hoặc sự kiện được nhận.
- **Kết quả trực tiếp:** nội dung hiển thị, mã phản hồi, dữ liệu trả về hoặc thông báo lỗi.
- **Thay đổi có thể quan sát:** trạng thái nghiệp vụ thay đổi, bản ghi xuất hiện qua API tra cứu, thông báo được gửi hoặc sự kiện tích hợp được phát theo hợp đồng.
- **Ràng buộc:** giới hạn dữ liệu, quyền truy cập, thời gian phản hồi, tính duy nhất hoặc quy tắc bảo mật đã được yêu cầu.

**Mô tả cách triển khai** giải thích hệ thống tạo ra hành vi đó bằng cấu trúc và cơ chế bên trong. Ví dụ: tên lớp, tên hàm, thứ tự gọi hàm nội bộ, tên bảng, câu lệnh SQL, loại cache, thư viện, framework hoặc cách bố trí thư mục.

| Nội dung trong mô tả | Phân loại | Câu hỏi khi thiết kế kiểm thử |
|---|---|---|
| Người dùng gửi đơn hợp lệ và nhận mã đơn hàng | Hành vi | Phản hồi có mã đơn hợp lệ và có thể tra cứu được không? |
| Đơn hàng mới có trạng thái **PENDING** | Hành vi | Có thể quan sát trạng thái đó qua hợp đồng đọc đơn hàng không? |
| Hệ thống gọi **OrderService.create()** | Cách triển khai | Có yêu cầu công khai nào bắt buộc lời gọi nội bộ này không? |
| Dữ liệu được lưu trong bảng **orders** | Thường là cách triển khai | Người dùng hoặc hệ thống tích hợp cần quan sát thuộc tính nào của đơn hàng? |
| Sự kiện **OrderCreated** được phát theo schema đã công bố | Hành vi tích hợp | Bên nhận có nhận được sự kiện đúng schema và đúng dữ liệu không? |

Ranh giới phụ thuộc vào hợp đồng. Chẳng hạn, tên sự kiện và schema là chi tiết nội bộ nếu chỉ tồn tại như một lựa chọn kỹ thuật chưa được cam kết. Chúng trở thành hành vi cần kiểm thử khi tài liệu tích hợp quy định hệ thống khác sẽ nhận và sử dụng sự kiện đó.

Không phải mọi thuộc tính bên trong đều bị loại khỏi kiểm thử. Nếu yêu cầu quy định dữ liệu nhạy cảm phải được mã hóa khi lưu trữ, hệ thống phải giữ dấu vết kiểm toán, hoặc một cơ chế triển khai cụ thể là ràng buộc kiến trúc bắt buộc, nhóm cần xác định bằng chứng phù hợp để kiểm tra yêu cầu đó. Điều quan trọng là phải có căn cứ trong yêu cầu hoặc hợp đồng, thay vì tự suy ra từ mã nguồn đang có.

## 2. Tìm phần hành vi có thể kiểm chứng

Khi đọc một câu yêu cầu, hãy đánh dấu các cụm từ mô tả kết quả mà tác nhân có thể kiểm tra. Sau đó hỏi: “Ai quan sát?”, “Quan sát qua đâu?”, “Trong điều kiện nào?” và “Bằng chứng nào chứng minh kết quả đúng?”.

Ví dụ, câu sau trộn lẫn hành vi và cách triển khai:

> Khi khách hàng xác nhận giỏ hàng, hệ thống gọi **OrderService.create()**, ghi một dòng vào bảng **orders**, giảm tồn kho trong cơ sở dữ liệu và trả về mã đơn.

Có thể tách thành các phát biểu cần xác nhận:

1. Khách hàng đã đăng nhập, giỏ hàng có sản phẩm còn đủ số lượng và dữ liệu đặt hàng hợp lệ.
2. Khi gửi yêu cầu đặt hàng, hệ thống trả về kết quả thành công cùng mã đơn hàng.
3. Đơn hàng có thể được tra cứu bằng mã vừa nhận và có trạng thái ban đầu theo quy tắc nghiệp vụ.
4. Số lượng hàng khả dụng thay đổi đúng theo chính sách giữ hàng hoặc trừ kho đã được đặc tả.
5. Nếu hợp đồng tích hợp yêu cầu phát sự kiện tạo đơn, hệ thống phát sự kiện với mã đơn và dữ liệu đúng schema.

Các phát biểu trên xác định kết quả có ý nghĩa với khách hàng hoặc bên tích hợp. Nhóm có thể thay lớp dịch vụ, đổi cơ sở dữ liệu hoặc bổ sung cache mà không phải sửa test nghiệm thu, miễn là hợp đồng quan sát được vẫn được giữ.

Để viết lại yêu cầu, có thể dùng cấu trúc:

| Thành phần | Nội dung cần làm rõ |
|---|---|
| Tác nhân | Ai hoặc hệ thống nào khởi tạo hành động? |
| Tiền điều kiện | Quyền, trạng thái và dữ liệu ban đầu cần có là gì? |
| Hành động | Tác nhân gửi dữ liệu hoặc thực hiện thao tác nào? |
| Kết quả thành công | Phản hồi và thay đổi nghiệp vụ nào phải xảy ra? |
| Kết quả thất bại | Lỗi nào được trả về và trạng thái nào phải được giữ nguyên? |
| Ràng buộc | Giới hạn, thời gian, bảo mật và quy tắc nào áp dụng? |
| Điểm quan sát | API, giao diện, sự kiện, thông báo hay kênh kiểm tra được công bố nào cung cấp bằng chứng? |

Nếu không thể xác định điểm quan sát hoặc kết quả kỳ vọng, yêu cầu chưa đủ rõ để tạo một test case đáng tin cậy. Hãy ghi lại câu hỏi cần xác nhận với chủ sở hữu nghiệp vụ hoặc người phụ trách hợp đồng; đừng tự chọn một kết quả chỉ vì nó phù hợp với cách mã nguồn hiện đang hoạt động.

## 3. Chọn điểm quan sát và nguồn kỳ vọng

Một hành vi có thể được quan sát ở nhiều lớp. Chọn điểm gần với hợp đồng mà test đang xác minh:

- **Giao diện người dùng:** nội dung, trạng thái điều khiển, thông báo và khả năng thực hiện thao tác tiếp theo. Chỉ kiểm tra vị trí hoặc màu sắc chính xác khi yêu cầu giao diện quy định chúng.
- **API:** mã HTTP, cấu trúc phản hồi, trường dữ liệu, mã lỗi và các quy tắc xác thực đầu vào.
- **Trạng thái nghiệp vụ:** kết quả tra cứu qua API hoặc giao diện được hỗ trợ, chẳng hạn đơn hàng chuyển sang **PENDING**.
- **Tích hợp:** sự kiện, webhook, tệp xuất hoặc thông báo gửi đến bên nhận theo hợp đồng đã công bố.
- **Yêu cầu phi chức năng:** thời gian phản hồi, khả năng chịu tải, bảo mật hoặc khả năng phục hồi, với ngưỡng và điều kiện đo được quy định trước.

**Test oracle** là nguồn dùng để quyết định kết quả thực tế đúng hay sai. Nguồn này phải xuất phát từ yêu cầu, quy tắc nghiệp vụ, tiêu chuẩn giao diện hoặc hợp đồng tích hợp đã được thống nhất. Không dùng hành vi tình cờ của bản triển khai làm chuẩn kỳ vọng.

Ví dụ, nếu yêu cầu nói tổng tiền bằng tổng giá trị các dòng hàng sau khi áp dụng giảm giá, test cần tính kết quả từ quy tắc đã thống nhất. Không nên lấy trực tiếp giá trị do hàm nội bộ hiện tại trả về làm expected result, vì cách đó có thể lặp lại cùng một lỗi trong cả chương trình và test.

Với xử lý bất đồng bộ, hãy xác định điều kiện hoàn tất và giới hạn chờ theo yêu cầu. Chẳng hạn: sau khi yêu cầu tạo đơn được chấp nhận, sự kiện phải xuất hiện trong kênh tích hợp trong thời hạn đã quy định. Tránh dùng một khoảng chờ tùy ý rồi kết luận hệ thống sai khi chưa có căn cứ về thời gian cam kết.

## 4. Từ hành vi đến test case

Xét yêu cầu minh họa:

> Khách hàng đã đăng nhập có thể đặt đơn khi giỏ hàng không rỗng và tất cả sản phẩm còn đủ hàng. Hệ thống trả về mã đơn; đơn mới có trạng thái **PENDING**. Nếu có sản phẩm không đủ hàng, hệ thống từ chối đặt đơn và không tạo đơn mới.

Trước tiên, chuyển yêu cầu thành các điều kiện có thể quan sát:

- Giỏ hàng rỗng hoặc không rỗng.
- Số lượng yêu cầu của từng sản phẩm có nằm trong lượng hàng khả dụng hay không.
- Phản hồi có thể hiện thành công hoặc từ chối đúng quy tắc.
- Đơn hàng có được tạo hay không.
- Trạng thái và số lượng hàng khả dụng có thay đổi đúng quy tắc hay không.

Sau đó áp dụng kỹ thuật thiết kế phù hợp:

**Phân lớp tương đương và giá trị biên.** Với số lượng đặt mua, các lớp có thể gồm số lượng hợp lệ, số lượng bằng không, số lượng âm và số lượng vượt lượng hàng khả dụng. Nếu quy tắc cho phép tối đa **M** sản phẩm mỗi dòng, cần kiểm tra ít nhất các giá trị **M - 1**, **M** và **M + 1**. Chỉ dùng các mốc này sau khi giới hạn **M** đã được xác nhận trong yêu cầu.

**Bảng quyết định.** Khi kết quả phụ thuộc vào nhiều điều kiện, liệt kê các tổ hợp để tránh bỏ sót:

| Giỏ hàng có sản phẩm | Tất cả sản phẩm đủ hàng | Kết quả mong đợi |
|---|---|---|
| Có | Có | Chấp nhận đặt đơn, trả mã đơn |
| Có | Không | Từ chối, không tạo đơn |
| Không | Không áp dụng | Từ chối, không tạo đơn |

**Chuyển trạng thái.** Với đơn hàng, xác định các trạng thái và chuyển đổi hợp lệ, ví dụ **PENDING** sang **PAID** khi thanh toán thành công. Kiểm tra cả chuyển đổi hợp lệ lẫn hành động bị cấm theo quy tắc nghiệp vụ. Không giả định mọi trạng thái hoặc tên trạng thái đều đúng nếu tài liệu chưa quy định.

**Kiểm thử theo rủi ro.** Ưu tiên tình huống có tác động lớn như tạo đơn trùng khi khách hàng gửi lại yêu cầu, nhận đơn dù kho không đủ hàng, hoặc báo thành công nhưng không thể tra cứu đơn. Cân nhắc xác suất xảy ra, mức độ ảnh hưởng và khả năng phát hiện để chọn độ sâu kiểm thử.

Một test case cần ghi rõ tiền điều kiện, dữ liệu đầu vào, hành động, kết quả kỳ vọng và yêu cầu nguồn. Ví dụ:

~~~text
ID: TC-ORD-002
Yêu cầu: REQ-ORD-01
Mục tiêu: Từ chối đơn khi một sản phẩm không đủ hàng
Tiền điều kiện:
  - Khách hàng đã đăng nhập.
  - Giỏ hàng có sản phẩm A, số lượng yêu cầu là 3.
  - Số lượng hàng khả dụng của A là 2.
Thực hiện:
  - Gửi yêu cầu đặt đơn với giỏ hàng hiện tại.
Kết quả kỳ vọng:
  - Hệ thống trả về kết quả từ chối theo hợp đồng lỗi đã công bố.
  - Không có đơn hàng mới được tạo cho yêu cầu này.
  - Số lượng hàng khả dụng không bị giảm do yêu cầu thất bại.
Bằng chứng:
  - Phản hồi API.
  - Kết quả tra cứu đơn hàng theo kênh được hỗ trợ.
  - Trạng thái tồn kho quan sát được qua giao diện hoặc API nghiệp vụ.
~~~

Mã lỗi và cấu trúc phản hồi cụ thể cần lấy từ hợp đồng API thực tế. Ví dụ trên không tự đặt ra một mã HTTP hoặc thông báo lỗi chưa được đặc tả.

## 5. Giữ test ổn định khi triển khai thay đổi

Test ở mỗi cấp có mục tiêu quan sát khác nhau:

- **Unit test** có thể kiểm tra trực tiếp hàm, lớp và nhánh xử lý vì mục tiêu là xác minh đơn vị mã nhỏ. Các chi tiết nội bộ phù hợp với phạm vi này.
- **Integration test** xác minh các thành phần hoặc hệ thống phối hợp đúng qua ranh giới tích hợp. Có thể kiểm tra hợp đồng dữ liệu, giao dịch, sự kiện hoặc cách xử lý lỗi giữa các thành phần.
- **Acceptance test / end-to-end test** tập trung vào hành vi người dùng hoặc bên tích hợp nhìn thấy qua các giao diện được hỗ trợ.

Không nên để test nghiệm thu phụ thuộc vào tên hàm nội bộ, thứ tự gọi phương thức riêng tư, tên bảng hoặc khóa cache nếu các chi tiết đó không thuộc hợp đồng. Ví dụ, một test chỉ đạt khi hàm **OrderService.create()** được gọi đúng một lần có thể thất bại sau khi nhóm chuyển sang kiến trúc xử lý khác, dù khách hàng vẫn nhận được đúng một đơn hàng. Với mục tiêu nghiệm thu, điều cần kiểm chứng là kết quả cuối cùng và quy tắc không tạo đơn trùng.

Mock cũng cần được dùng đúng phạm vi. Ở unit test, mock một cổng thanh toán có thể giúp kiểm tra cách đơn vị xử lý kết quả thành công hoặc thất bại. Nhưng ở test tích hợp, nếu thay toàn bộ cổng thanh toán bằng mock thì test không còn chứng minh được hợp đồng kết nối thực tế. Hãy chọn test double theo mục tiêu và ghi rõ phần nào đã được thay thế.

## 6. Truy vết từ yêu cầu đến bằng chứng

Mỗi test case nên liên kết ngược đến mã yêu cầu hoặc quy tắc nghiệp vụ. Một chuỗi truy vết hữu ích là:

**Yêu cầu → Hành vi quan sát được → Điều kiện kiểm thử → Test case → Kết quả và bằng chứng**

Ví dụ:

| Yêu cầu | Hành vi cần xác minh | Test case | Bằng chứng |
|---|---|---|---|
| REQ-ORD-01 | Đặt đơn thành công khi hàng đủ | TC-ORD-001 | Phản hồi tạo đơn và kết quả tra cứu đơn |
| REQ-ORD-02 | Từ chối khi hàng không đủ | TC-ORD-002 | Phản hồi lỗi, không có đơn mới, tồn kho không giảm |
| REQ-ORD-03 | Đơn mới có trạng thái ban đầu đúng | TC-ORD-003 | Trạng thái qua API tra cứu |

Truy vết hai chiều giúp phát hiện yêu cầu chưa có test và test không có căn cứ. Khi yêu cầu thay đổi, nhóm có thể xác định test case nào cần cập nhật. Khi một test thất bại, mã yêu cầu và bằng chứng giúp phân biệt lỗi nghiệp vụ, lỗi tích hợp hay lỗi trong chính kịch bản kiểm thử.

## 7. Những lỗi thường gặp

1. **Biến thiết kế kỹ thuật thành tiêu chí nghiệm thu.** Ví dụ, yêu cầu test phải xác nhận một bảng cụ thể được cập nhật dù hợp đồng nghiệp vụ chỉ yêu cầu đơn hàng có thể tra cứu. Hãy kiểm tra qua điểm quan sát được công bố, trừ khi cấu trúc lưu trữ là ràng buộc được yêu cầu rõ ràng.
2. **Dùng kết quả của chương trình làm expected result.** Điều này có thể khiến test lặp lại lỗi của chương trình. Hãy suy ra expected result từ quy tắc độc lập đã được thống nhất.
3. **Chỉ kiểm tra phản hồi trực tiếp.** Một API có thể trả về thành công nhưng trạng thái nghiệp vụ không được cập nhật. Hãy kiểm tra cả tác động có ý nghĩa nếu yêu cầu quy định tác động đó.
4. **Bỏ qua trường hợp thất bại và tác động phụ.** Khi thao tác bị từ chối, cần xác minh những gì không được xảy ra, chẳng hạn không tạo bản ghi hoặc không trừ tồn kho.
5. **Đưa giả định vào test mà chưa xác nhận.** Mã lỗi, giới hạn số lượng, thời gian xử lý và chính sách thử lại phải có nguồn rõ ràng.
6. **Dùng kiểm tra nội bộ ở sai cấp.** Spy hoặc mock lời gọi nội bộ có thể hữu ích cho unit test, nhưng thường không chứng minh được hành vi đầu cuối.

## 8. Danh sách rà soát trước khi viết test

- [ ] Đã xác định tác nhân, tiền điều kiện, đầu vào và hành động.
- [ ] Kết quả kỳ vọng mô tả hành vi hoặc ràng buộc có căn cứ.
- [ ] Mỗi kết quả có điểm quan sát và nguồn kỳ vọng cụ thể.
- [ ] Trường hợp thành công, thất bại và tác động phụ quan trọng đều được xem xét.
- [ ] Đã chọn phân lớp tương đương, giá trị biên, bảng quyết định hoặc chuyển trạng thái khi phù hợp.
- [ ] Độ ưu tiên phản ánh rủi ro nghiệp vụ và kỹ thuật.
- [ ] Test case có mã truy vết về yêu cầu và có thể tái hiện bằng dữ liệu xác định.
- [ ] Các chi tiết triển khai chỉ được kiểm tra khi chúng là mục tiêu của cấp test hoặc là ràng buộc được yêu cầu.

## 9. Bài tập áp dụng

Một yêu cầu ghi: “Khi người dùng nhập email hợp lệ chưa được sử dụng và gửi biểu mẫu đăng ký, hệ thống tạo tài khoản và thông báo đăng ký thành công. Nếu email đã được sử dụng, hệ thống từ chối đăng ký.”

Hãy thực hiện các bước sau:

1. Gạch chân hành vi quan sát được và khoanh các chi tiết triển khai nếu có.
2. Viết lại yêu cầu thành tiền điều kiện, đầu vào, hành động, kết quả thành công và kết quả thất bại.
3. Xác định điểm quan sát để kiểm tra tài khoản được tạo và trường hợp email trùng không tạo tài khoản thứ hai.
4. Tạo các lớp tương đương cho email hợp lệ, email sai định dạng và email đã tồn tại; bổ sung giá trị biên nếu yêu cầu có quy định giới hạn độ dài.
5. Gán mã yêu cầu và mã test case, rồi ghi nguồn expected result.

**Tiêu chí tự đánh giá:** Người khác có thể thực hiện test mà không cần đọc mã nguồn; kết quả đúng sai được quyết định từ yêu cầu đã thống nhất; mỗi test có đầu vào, điều kiện, kết quả kỳ vọng và bằng chứng; thay đổi cách lưu trữ hoặc tên lớp không làm test nghiệm thu mất ý nghĩa nếu hành vi công khai vẫn giữ nguyên.

Tách hành vi khỏi cách triển khai là bước phân tích giúp test tập trung vào giá trị mà hệ thống cam kết cung cấp. Khi mỗi hành vi được diễn đạt bằng điều kiện rõ ràng, điểm quan sát xác định và nguồn kỳ vọng độc lập, nhóm có thể thiết kế test case có độ bao phủ hữu ích, dễ truy vết và bền vững trước thay đổi kỹ thuật.
