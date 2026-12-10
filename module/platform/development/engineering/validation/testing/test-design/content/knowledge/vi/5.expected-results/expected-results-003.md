# Kết quả trả về, thay đổi trạng thái và tác dụng phụ cần quan sát

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case chỉ có thể kết luận đúng hoặc sai khi kết quả mong đợi được mô tả rõ và có cách quan sát đáng tin cậy. Một thao tác có thể trả về phản hồi thành công nhưng không lưu dữ liệu, cập nhật sai trạng thái hoặc tạo tác dụng phụ ngoài ý muốn. Vì vậy, khi thiết kế test, cần xác định đầy đủ điều hệ thống phải trả về, trạng thái nghiệp vụ phải đạt được và những tác động khác phải xảy ra hoặc không được xảy ra.

Kết quả mong đợi (expected result) là chuẩn so sánh được suy ra từ yêu cầu, quy tắc nghiệp vụ, hợp đồng giao tiếp hoặc tiêu chí đã thống nhất. Nó giúp người thực hiện test biết cần quan sát gì, biết khi nào thao tác được xem là thành công và có đủ bằng chứng để giải thích kết luận.

## 1. Kết quả mong đợi gồm những gì?

Một hành động thường tạo ra nhiều loại kết quả. Không nên chỉ ghi một câu như “hệ thống xử lý thành công”. Hãy tách thành các phần có thể kiểm chứng:

| Thành phần | Nội dung cần xác định | Ví dụ |
|---|---|---|
| Phản hồi trực tiếp | Mã phản hồi, cấu trúc dữ liệu, nội dung hoặc thông báo trả về | API trả mã đơn và trạng thái tiếp nhận |
| Thay đổi trạng thái | Trạng thái nghiệp vụ sau hành động | Đơn chuyển sang **PENDING_PAYMENT** |
| Dữ liệu được ghi nhận | Thuộc tính nào được tạo, cập nhật hoặc giữ nguyên | Tổng tiền và danh sách dòng hàng của đơn đúng |
| Tác dụng phụ | Sự kiện, thông báo, giao dịch hoặc tài nguyên bị tác động | Hàng được giữ; sự kiện tạo đơn được phát |
| Thời gian và thứ tự | Khi nào kết quả phải xuất hiện và thứ tự giữa các bước | Sự kiện được phát trong thời hạn đã cam kết |
| Bất biến cần giữ | Điều gì không được thay đổi hoặc xảy ra | Không tạo đơn thứ hai khi gửi lại cùng yêu cầu |

Ví dụ, yêu cầu “khách hàng đặt đơn thành công” có thể cần được phân rã thành:

- Hệ thống trả về phản hồi thành công theo hợp đồng API và một mã đơn hợp lệ.
- Đơn có thể được tra cứu bằng mã vừa nhận.
- Các dòng hàng, số lượng và tổng tiền khớp với dữ liệu đầu vào cùng quy tắc tính tiền.
- Đơn ở trạng thái ban đầu được yêu cầu.
- Lượng hàng khả dụng thay đổi theo chính sách giữ hàng hoặc trừ kho.
- Thông báo hay sự kiện tích hợp được phát nếu hợp đồng quy định.
- Không tạo đơn trùng và không trừ hàng nhiều lần.

Không phải test nào cũng cần kiểm tra tất cả các thành phần. Chọn những kết quả thuộc phạm vi yêu cầu và mục tiêu của test, đồng thời không bỏ qua tác động phụ có rủi ro cao.

## 2. Phân biệt phản hồi, trạng thái và tác dụng phụ

Ba nhóm kết quả có liên hệ với nhau nhưng không thể thay thế cho nhau.

### Phản hồi trực tiếp

Phản hồi là thông tin hệ thống gửi lại cho tác nhân sau khi nhận yêu cầu hoặc hoàn thành một bước xử lý. Với API, phản hồi có thể gồm:

- Mã trạng thái giao thức theo hợp đồng.
- Cấu trúc JSON hoặc định dạng dữ liệu được công bố.
- Các trường bắt buộc, kiểu dữ liệu và giá trị.
- Mã lỗi hoặc thông tin lỗi có thể hiển thị an toàn cho người dùng.
- Header, token tiếp tục, thông tin phân trang hoặc mã tương quan nếu được yêu cầu.

Với giao diện, phản hồi có thể là thông báo, trạng thái điều khiển, nội dung trang hoặc khả năng thực hiện thao tác tiếp theo. Test chỉ nên kiểm tra nội dung, thứ tự và cách hiển thị chính xác khi yêu cầu giao diện quy định.

Phản hồi thành công không tự chứng minh nghiệp vụ đã hoàn tất. Ví dụ, một API có thể trả về mã tiếp nhận yêu cầu trong khi xử lý thực tế vẫn đang chờ. Expected result cần phân biệt “đã tiếp nhận” với “đã hoàn tất”.

### Thay đổi trạng thái và dữ liệu

Trạng thái mô tả tình trạng nghiệp vụ của đối tượng sau hành động. Dữ liệu liên quan có thể gồm:

- Đối tượng mới được tạo hoặc đối tượng cũ được cập nhật.
- Trạng thái hiện tại và thời điểm chuyển trạng thái.
- Quan hệ giữa đối tượng với người dùng, đơn hàng hoặc giao dịch.
- Giá trị tính toán như tổng tiền, số lượng, hạn sử dụng.
- Dữ liệu cần giữ nguyên khi thao tác thất bại.

Hãy kiểm tra trạng thái qua giao diện hoặc hợp đồng đọc được hỗ trợ. Với test ở cấp tích hợp hoặc kiểm thử dữ liệu, có thể dùng kênh quan sát chuyên biệt đã được xác định. Không biến tên bảng hay cấu trúc lưu trữ nội bộ thành expected result của test nghiệm thu nếu chúng không thuộc hợp đồng.

### Tác dụng phụ

Tác dụng phụ là ảnh hưởng ngoài phản hồi trực tiếp và trạng thái chính của đối tượng. Ví dụ:

- Gửi email, SMS, thông báo đẩy hoặc webhook.
- Phát sự kiện vào hàng đợi.
- Giữ, giải phóng hoặc trừ tài nguyên.
- Tạo giao dịch thanh toán, hoàn tiền hoặc bản ghi kiểm toán.
- Cập nhật bộ đếm, hạn mức hoặc trạng thái của đối tượng liên quan.
- Gọi dịch vụ ngoài hoặc tạo tác vụ nền.

Tác dụng phụ có thể là kết quả bắt buộc hoặc hành vi cần ngăn chặn. Khi yêu cầu bị từ chối, test có thể phải xác minh không có đơn mới, không trừ hàng, không gửi thông báo thành công và không tạo giao dịch.

## 3. Suy ra expected result từ nguồn có thẩm quyền

Expected result phải có căn cứ độc lập với cách chương trình hiện tại hoạt động. Các nguồn thường dùng:

1. **Yêu cầu chức năng:** mô tả hành vi, điều kiện, dữ liệu và kết quả cần đạt.
2. **Quy tắc nghiệp vụ:** công thức tính toán, giới hạn, quyền, chính sách và ngoại lệ.
3. **Hợp đồng giao tiếp:** schema API, mã phản hồi, sự kiện, webhook và cam kết tích hợp.
4. **Mô hình trạng thái:** trạng thái nguồn, sự kiện, guard, chuyển tiếp và trạng thái đích.
5. **Yêu cầu phi chức năng:** ngưỡng thời gian, tải, độ sẵn sàng, bảo mật và khả năng phục hồi.
6. **Tiêu chuẩn đã thống nhất:** quy tắc giao diện, định dạng, khả năng tiếp cận hoặc yêu cầu tuân thủ.

Nếu nguồn mâu thuẫn, hãy ghi nhận điểm chưa thống nhất và yêu cầu chủ sở hữu xác nhận. Không tự chọn một kết quả chỉ vì nó khớp với phản hồi hiện tại của ứng dụng.

### Viết kết quả ở mức kiểm chứng được

So sánh hai cách viết:

| Mô tả yếu | Mô tả có thể kiểm chứng |
|---|---|
| Đăng nhập thành công | Phiên đăng nhập được tạo; người dùng được điều hướng đến trang theo quyền đã cấp; thông tin xác thực không xuất hiện trong phản hồi |
| Đặt hàng đúng | Phản hồi có mã đơn; đơn tra cứu được với các dòng hàng và tổng tiền đúng; tồn kho thay đổi theo quy tắc giữ hàng |
| Email được gửi | Hệ thống tạo yêu cầu gửi email đến địa chỉ đã xác minh theo hợp đồng; trạng thái gửi được quan sát qua kênh hỗ trợ |
| Hủy đơn thành công | Đơn chuyển sang trạng thái hủy; lượng hàng giữ được giải phóng đúng một lần; không tạo yêu cầu vận chuyển mới |

Một expected result tốt thường nêu:

- **Đối tượng:** kết quả áp dụng cho người dùng, đơn hàng, giao dịch hay tài nguyên nào.
- **Giá trị hoặc điều kiện:** trường nào phải bằng giá trị nào, thuộc tập nào hoặc nằm trong khoảng nào.
- **Trạng thái:** trạng thái sau thao tác hoặc trạng thái phải giữ nguyên.
- **Thời điểm:** kết quả phải xuất hiện ngay hay trong thời hạn nào.
- **Số lần:** tác động phải xảy ra một lần, tối đa một lần hay theo số lượng yêu cầu.
- **Nguồn quan sát:** API, giao diện, sự kiện, báo cáo hoặc kênh kiểm tra nào chứng minh kết quả.

## 4. Chọn cách so sánh phù hợp với từng loại dữ liệu

Không phải mọi kết quả đều nên so sánh bằng phép bằng tuyệt đối. Hãy xác định cách so sánh theo quy tắc nghiệp vụ và tính chất dữ liệu.

| Loại kết quả | Cách xác minh phù hợp | Lưu ý |
|---|---|---|
| Giá trị cố định | So sánh chính xác | Dùng khi hợp đồng quy định giá trị cụ thể |
| Giá trị tính toán | Tính độc lập từ quy tắc đã thống nhất | Tránh dùng chính hàm sản phẩm làm oracle |
| Số thập phân, tiền tệ | Theo độ chính xác và quy tắc làm tròn được quy định | Không tự đặt tolerance tùy ý |
| Khoảng giá trị | Kiểm tra cận dưới, cận trên và điều kiện bao gồm cận | Gắn với đơn vị và ngưỡng trong yêu cầu |
| Thời gian | So sánh với múi giờ, độ chính xác và sai số được cho phép | Kiểm soát đồng hồ trong test |
| Danh sách không có thứ tự | So sánh tập phần tử và số lần xuất hiện | Chỉ bỏ qua thứ tự khi hợp đồng không quy định thứ tự |
| Mã định danh sinh tự động | Kiểm tra định dạng, tính duy nhất và khả năng tra cứu | Không hard-code giá trị ngẫu nhiên |
| Nội dung biến động | Kiểm tra các phần ổn định và điều kiện cần có | Ví dụ thông báo chứa tên hiển thị hoặc mã tham chiếu |

Ví dụ, nếu yêu cầu quy định tổng tiền được làm tròn đến đơn vị đồng sau khi tính giảm giá, expected result phải áp dụng đúng thứ tự phép tính và quy tắc làm tròn đó. Không dùng một khoảng sai số chung cho mọi phép tính tiền.

Với thời gian, cần xác định rõ thời điểm được lưu theo UTC hay múi giờ địa phương, độ chính xác đến giây hay mili giây, và thời hạn được tính từ sự kiện nào. Nếu hợp đồng chỉ cam kết “trong vòng 30 giây”, test cần đo từ mốc bắt đầu đã thống nhất và chấp nhận trong giới hạn đó.

## 5. Dùng test oracle để quyết định đúng hoặc sai

**Test oracle** là nguồn hoặc phương pháp xác định kết quả thực tế có đáp ứng expected result hay không. Một test oracle tốt phải độc lập đủ mức với logic đang được kiểm tra và phù hợp với phạm vi test.

Một số cách xây dựng oracle:

- **Oracle từ quy tắc:** tính kết quả bằng công thức hoặc bảng quy tắc đã được xác nhận.
- **Oracle từ hợp đồng:** so sánh phản hồi và sự kiện với schema, giá trị và điều kiện đã công bố.
- **Oracle từ mô hình:** xác định trạng thái đích dựa trên trạng thái nguồn, sự kiện và guard.
- **Oracle tham chiếu:** đối chiếu với một bộ dữ liệu chuẩn đã được phê duyệt.
- **Oracle dựa trên bất biến:** xác minh các điều kiện luôn phải đúng, ví dụ tổng số lượng phân bổ không vượt số lượng khả dụng.
- **Oracle quan hệ (metamorphic):** kiểm tra quan hệ giữa nhiều lần chạy khi không dễ biết một giá trị đầu ra tuyệt đối. Ví dụ, sắp xếp đầu vào không làm thay đổi tổng tiền của giỏ hàng.
- **Đánh giá chuyên gia hoặc người dùng:** dùng khi kết quả có tính chủ quan, nhưng cần tiêu chí và quy trình đánh giá rõ ràng.

### Ví dụ oracle độc lập

Giả sử yêu cầu quy định tổng tiền đơn hàng bằng tổng giá trị các dòng hàng sau khi áp dụng giảm giá theo từng dòng. Test nên tính expected total từ giá, số lượng và quy tắc giảm giá được xác nhận. Nếu test chỉ gọi lại cùng hàm tính tổng của ứng dụng để lấy expected value, lỗi trong hàm đó có thể xuất hiện ở cả kết quả thực tế lẫn kết quả mong đợi.

Với một danh sách kết quả tìm kiếm, nếu yêu cầu chỉ quy định các bản ghi phù hợp bộ lọc, test có thể kiểm tra mọi phần tử đều thỏa điều kiện và không có phần tử trùng. Nếu yêu cầu quy định sắp xếp theo ngày giảm dần, test cần kiểm tra thêm thứ tự.

## 6. Xác định kết quả cho trường hợp thành công và thất bại

Expected result phải mô tả cả điều được phép xảy ra và điều không được phép xảy ra. Với thao tác thất bại, trạng thái và tác dụng phụ thường quan trọng hơn một thông báo lỗi đơn lẻ.

### Trường hợp thành công

Kiểm tra:

- Phản hồi đúng hợp đồng.
- Đối tượng hoặc dữ liệu được tạo/cập nhật chính xác.
- Trạng thái chuyển đúng.
- Tác dụng phụ bắt buộc xảy ra đúng số lần và đúng đối tượng.
- Người dùng có thể tiếp tục luồng nghiệp vụ theo quyền được cấp.

### Trường hợp bị từ chối hoặc lỗi

Kiểm tra các điểm phù hợp:

- Phản hồi thể hiện đúng loại lỗi theo hợp đồng.
- Thông tin lỗi không tiết lộ dữ liệu nhạy cảm hoặc chi tiết nội bộ.
- Trạng thái đối tượng giữ nguyên hoặc chuyển sang trạng thái lỗi được quy định.
- Không tạo dữ liệu không hợp lệ.
- Không phát sinh tác dụng phụ không được phép.
- Nếu đã có tác động một phần, hệ thống thực hiện rollback, bù trừ hoặc ghi nhận trạng thái chờ xử lý theo chính sách.

Ví dụ, khi số lượng đặt hàng vượt hàng khả dụng, expected result có thể là yêu cầu bị từ chối, không tạo đơn mới và không giảm tồn kho. Nếu hệ thống giữ hàng trước rồi mới phát hiện lỗi ở bước tiếp theo, cần xác định chính sách giải phóng hàng và kiểm tra trạng thái sau cùng.

### Bảng quyết định cho kết quả

| Người dùng có quyền | Dữ liệu hợp lệ | Hàng đủ | Kết quả mong đợi |
|---|---|---|---|
| Có | Có | Có | Chấp nhận; tạo đơn và giữ hàng theo quy tắc |
| Có | Có | Không | Từ chối; không tạo đơn; không giữ hàng |
| Có | Không | Không áp dụng | Từ chối xác thực dữ liệu; không tạo đơn |
| Không | Không áp dụng | Không áp dụng | Từ chối quyền; không tiết lộ dữ liệu và không thay đổi trạng thái |

Bảng trên là ví dụ. Trong test thực tế, mã phản hồi và thứ tự kiểm tra quyền/dữ liệu phải theo hợp đồng bảo mật. Một hệ thống có thể cố ý trả cùng một phản hồi cho nhiều tình huống để tránh tiết lộ thông tin về tài nguyên.

## 7. Kiểm tra thay đổi trạng thái và bất biến

Khi thao tác tác động đến một đối tượng có vòng đời, expected result cần chỉ rõ trạng thái nguồn và trạng thái đích.

Ví dụ:

~~~text
Trạng thái ban đầu: PENDING_PAYMENT
Sự kiện: paymentConfirmed
Guard:
  - Mã đơn khớp.
  - Số tiền và loại tiền khớp.
  - Giao dịch đã được xác thực.
Trạng thái mong đợi: PAID
Tác dụng phụ:
  - Ghi nhận giao dịch cho đúng đơn.
  - Phát sự kiện thanh toán nếu hợp đồng yêu cầu.
  - Không ghi nhận cùng giao dịch lần thứ hai.
~~~

Ngoài trạng thái đích, hãy xác định **bất biến (invariant)**: điều kiện phải luôn đúng trước và sau thao tác. Ví dụ:

- Tổng số lượng hàng đã giữ và đã bán không vượt lượng hàng được phép phân bổ.
- Một mã giao dịch chỉ được liên kết với một kết quả ghi nhận theo chính sách đã công bố.
- Người dùng chỉ có thể đọc hoặc thay đổi tài nguyên thuộc phạm vi quyền của họ.
- Tổng tiền thanh toán được ghi nhận khớp với số tiền phải thu hoặc quy tắc đối soát.
- Đơn đã hủy không được tiếp tục đi vào luồng giao hàng thông thường.

Kiểm tra bất biến đặc biệt hữu ích khi nhiều sự kiện xảy ra đồng thời hoặc nhiều bước cập nhật các đối tượng liên quan. Một test có thể thấy trạng thái cuối đúng nhưng bất biến bị vi phạm trong một bước trung gian; với yêu cầu về tính nhất quán hoặc an toàn, cần quan sát cả điều kiện đó.

## 8. Xác định tác dụng phụ và số lần thực hiện

Với mỗi tác dụng phụ, ghi rõ:

1. Tác nhân hoặc hệ thống nhận tác động.
2. Nội dung dữ liệu được gửi hoặc cập nhật.
3. Điều kiện kích hoạt.
4. Số lần được phép xảy ra.
5. Thời hạn hoặc thứ tự phải đáp ứng.
6. Cách quan sát và xác minh.
7. Hành vi khi tác dụng phụ thất bại.

Ví dụ với email xác nhận:

- Người nhận là địa chỉ email đã được xác minh trong hồ sơ.
- Nội dung chứa mã tham chiếu đúng của yêu cầu.
- Yêu cầu gửi được tạo sau khi đăng ký thành công.
- Việc gửi lại cùng một yêu cầu không tạo nhiều thông báo ngoài chính sách.
- Nếu dịch vụ email tạm thời không khả dụng, trạng thái tác vụ và chính sách thử lại phải theo hợp đồng.

Không phải lúc nào test cũng cần xác minh email đã đến hộp thư người dùng. Nếu mục tiêu là kiểm thử tích hợp với bộ gửi thư, có thể quan sát yêu cầu gửi tại hệ thống nhận thử nghiệm. Nếu mục tiêu là kiểm thử đầu cuối, cần xác định kênh kiểm tra việc nhận thư và giới hạn môi trường.

### Tác dụng phụ phải không xảy ra

Các khẳng định phủ định cần được ghi cụ thể:

- Không tạo bản ghi mới.
- Không gửi thông báo thành công.
- Không trừ tiền hoặc giữ hàng.
- Không phát sự kiện nghiệp vụ thành công.
- Không cập nhật đối tượng của người dùng khác.
- Không ghi nhận một giao dịch trùng.

“Không xảy ra” vẫn cần bằng chứng. Hãy xác định kênh kiểm tra và khoảng thời gian quan sát phù hợp. Không thể kết luận một sự kiện không bao giờ được phát chỉ vì chưa nhìn thấy nó ngay sau khi gửi yêu cầu.

## 9. Kết quả đồng bộ và bất đồng bộ

Với xử lý đồng bộ, phản hồi thường xuất hiện trong cùng yêu cầu. Tuy nhiên, phản hồi có thể chỉ xác nhận hệ thống đã tiếp nhận, chưa xác nhận toàn bộ tác vụ hoàn tất.

Với xử lý bất đồng bộ, cần tách:

- **Acknowledgement:** hệ thống đã nhận yêu cầu.
- **Completion:** công việc đã hoàn tất.
- **Observable outcome:** trạng thái, sự kiện hoặc kết quả cuối có thể được quan sát.

Ví dụ, API trả mã yêu cầu sau khi xếp tác vụ vào hàng đợi. Expected result tức thời là yêu cầu được chấp nhận và có mã tham chiếu. Kết quả cuối có thể là email đã được gửi hoặc tác vụ chuyển sang trạng thái hoàn tất trong thời hạn được cam kết.

### Chờ điều kiện thay vì chờ một khoảng cố định

Nếu có thể, test nên lặp việc kiểm tra một điều kiện có giới hạn thời gian thay vì ngủ một khoảng cố định rồi mới kiểm tra. Ví dụ:

~~~text
Gửi yêu cầu tạo báo cáo.
Lấy mã tác vụ từ phản hồi.
Trong thời hạn 30 giây theo yêu cầu:
  - Tra cứu trạng thái tác vụ.
  - Nếu trạng thái COMPLETED, lấy kết quả và xác minh nội dung.
  - Nếu trạng thái FAILED, kết luận theo hợp đồng lỗi.
  - Nếu hết thời hạn mà chưa hoàn tất, ghi nhận timeout.
~~~

Khoảng 30 giây ở đây chỉ là ví dụ; test thật phải dùng giới hạn được quy định. Khi kiểm tra bất đồng bộ, cần phân biệt timeout của test với trạng thái thất bại của nghiệp vụ. Một tác vụ vẫn có thể hoàn tất sau khi test đã hết thời gian chờ.

### Nhất quán cuối cùng

Một số hệ thống cập nhật dữ liệu qua nhiều thành phần và chỉ đạt trạng thái nhất quán sau một khoảng thời gian. Nếu yêu cầu cho phép eventual consistency, expected result phải quy định:

- Trường nào có thể cập nhật trễ.
- Trạng thái trung gian nào hợp lệ.
- Thời hạn tối đa để đạt trạng thái cuối.
- Cách xử lý khi vượt thời hạn.
- Có được phép hiển thị dữ liệu cũ trong thời gian chuyển tiếp hay không.

Không đánh dấu lỗi chỉ vì một bản đọc tức thời chưa thấy dữ liệu nếu hợp đồng cho phép độ trễ. Đồng thời, không dùng “eventual” làm lý do bỏ qua một ngưỡng thời gian đã cam kết.

## 10. Ví dụ test case đầy đủ

### Đặt hàng thành công

~~~text
ID: TC-EXP-001
Mục tiêu: Xác minh phản hồi, trạng thái và tác động phụ khi đặt đơn hợp lệ
Yêu cầu: REQ-ORDER-01
Tiền điều kiện:
  - Người dùng đã đăng nhập và có quyền đặt hàng.
  - Sản phẩm A có 5 đơn vị khả dụng.
  - Giỏ hàng chứa 2 đơn vị A, đơn giá 100000 VND.
Đầu vào:
  - Gửi yêu cầu đặt hàng với giỏ hàng hiện tại.
Kết quả mong đợi:
  - Phản hồi thành công theo hợp đồng, có mã đơn hợp lệ.
  - Đơn tra cứu được với 2 đơn vị sản phẩm A.
  - Tổng tiền bằng 200000 VND nếu chưa có phí hoặc giảm giá khác.
  - Trạng thái đơn là PENDING_PAYMENT theo quy tắc minh họa.
  - Lượng hàng khả dụng giảm hoặc được giữ đúng 2 đơn vị
    theo chính sách tồn kho đã xác nhận.
  - Sự kiện tạo đơn được phát nếu hợp đồng yêu cầu.
  - Không tạo đơn thứ hai cho cùng yêu cầu.
Bằng chứng:
  - Phản hồi API.
  - Kết quả tra cứu đơn.
  - Lượng hàng qua kênh nghiệp vụ được hỗ trợ.
  - Sự kiện tích hợp nếu thuộc phạm vi test.
~~~

### Đặt hàng thất bại do không đủ hàng

~~~text
ID: TC-EXP-002
Mục tiêu: Không tạo đơn khi lượng hàng khả dụng thấp hơn số lượng yêu cầu
Yêu cầu: REQ-ORDER-02
Tiền điều kiện:
  - Người dùng có quyền đặt hàng.
  - Sản phẩm A có 1 đơn vị khả dụng.
Đầu vào:
  - Gửi yêu cầu đặt 2 đơn vị A.
Kết quả mong đợi:
  - Phản hồi từ chối theo hợp đồng.
  - Không có đơn mới được tạo cho yêu cầu này.
  - Lượng hàng khả dụng vẫn là 1 nếu chính sách quy định giữ nguyên.
  - Không phát sự kiện tạo đơn thành công.
  - Không gửi thông báo xác nhận đặt hàng.
Bằng chứng:
  - Phản hồi API.
  - Kết quả tra cứu đơn.
  - Trạng thái tồn kho và kênh quan sát sự kiện/thông báo.
~~~

### Gửi lặp cùng một yêu cầu

~~~text
ID: TC-EXP-003
Mục tiêu: Ngăn tác động trùng khi client thử lại cùng yêu cầu
Yêu cầu: REQ-ORDER-03
Tiền điều kiện:
  - Người dùng có giỏ hàng hợp lệ.
  - Cơ chế idempotency được quy định trong hợp đồng.
Đầu vào:
  - Gửi cùng nội dung và cùng idempotency key nhiều lần.
Kết quả mong đợi:
  - Các phản hồi tuân theo chính sách trả kết quả của yêu cầu lặp.
  - Chỉ có một đơn được tạo cho key đó.
  - Hàng chỉ được giữ/trừ một lần.
  - Tác dụng phụ chỉ xảy ra theo số lần được hợp đồng cho phép.
Bằng chứng:
  - Mã đơn từ các phản hồi.
  - Kết quả tra cứu đơn.
  - Lượng hàng và sự kiện nghiệp vụ liên quan.
~~~

Các giá trị, trạng thái và mã yêu cầu trong ví dụ chỉ minh họa cách viết. Test thực tế phải dùng quy tắc và mã được xác nhận trong sản phẩm.

## 11. Truy vết expected result đến yêu cầu và bằng chứng

Một chuỗi truy vết hữu ích là:

**Yêu cầu → Quy tắc → Kết quả mong đợi → Test case → Điểm quan sát → Bằng chứng**

Ví dụ:

| Yêu cầu minh họa | Kết quả mong đợi | Test case | Bằng chứng |
|---|---|---|---|
| REQ-ORDER-01 | Đơn hợp lệ được tạo và tra cứu được | TC-EXP-001 | Phản hồi và kết quả tra cứu đơn |
| REQ-ORDER-02 | Đơn không được tạo khi thiếu hàng | TC-EXP-002 | Phản hồi, truy vấn đơn và tồn kho |
| REQ-ORDER-03 | Yêu cầu lặp không tạo đơn trùng | TC-EXP-003 | Mã đơn, trạng thái và tác dụng phụ |

Truy vết hai chiều giúp phát hiện:

- Yêu cầu chưa có expected result hoặc chưa có test.
- Test case không có nguồn kỳ vọng rõ ràng.
- Kết quả có yêu cầu nhưng không có điểm quan sát.
- Bằng chứng không đủ để kết luận test đạt hoặc không đạt.
- Thay đổi yêu cầu chưa được phản ánh trong test liên quan.

Khi test thất bại, ghi lại giá trị thực tế, giá trị mong đợi, dữ liệu đầu vào, trạng thái ban đầu, thời điểm và môi trường. Với lỗi bất đồng bộ, cần ghi cả mốc gửi, mốc nhận và trạng thái trung gian đã quan sát. Bằng chứng cần đủ để người khác tái hiện và xác minh kết luận.

## 12. Những lỗi thường gặp khi viết kết quả mong đợi

1. **Chỉ ghi “thành công” hoặc “thất bại”.** Câu này không cho biết phản hồi, trạng thái, dữ liệu và tác dụng phụ cần kiểm tra.
2. **Chỉ kiểm tra phản hồi trực tiếp.** Phản hồi có thể đúng nhưng dữ liệu chưa được lưu hoặc tác động phụ bị thiếu.
3. **Chỉ kiểm tra trạng thái cuối.** Một tác dụng phụ trùng hoặc không được phép vẫn có thể xảy ra trên đường đi.
4. **Dùng mã nguồn làm oracle.** Expected result được lấy từ cùng logic đang kiểm tra có thể lặp lại cùng lỗi.
5. **Đặt giá trị kỳ vọng tùy ý.** Mã lỗi, ngưỡng thời gian, sai số số học và thứ tự dữ liệu cần có nguồn.
6. **Không mô tả điều không được xảy ra.** Với trường hợp thất bại, cần xác minh không tạo dữ liệu hoặc không phát tác dụng phụ sai.
7. **Không phân biệt tiếp nhận với hoàn tất.** Đặc biệt quan trọng với hàng đợi và xử lý nền.
8. **Dùng khoảng chờ cố định không có căn cứ.** Điều này gây test chập chờn hoặc che giấu lỗi vượt thời hạn.
9. **So sánh dữ liệu biến động bằng giá trị cố định.** Mã định danh, thời gian và nội dung cá nhân hóa cần kiểm tra theo quy tắc phù hợp.
10. **Không ghi lại bằng chứng.** Kết luận test không thể tái hiện hoặc kiểm tra độc lập.

## 13. Danh sách rà soát trước khi chạy test

- [ ] Expected result có nguồn từ yêu cầu, quy tắc hoặc hợp đồng đã thống nhất.
- [ ] Đã xác định phản hồi trực tiếp và phân biệt tiếp nhận với hoàn tất.
- [ ] Đã nêu trạng thái và dữ liệu cần thay đổi hoặc giữ nguyên.
- [ ] Đã xác định tác dụng phụ bắt buộc và tác dụng phụ bị cấm.
- [ ] Giá trị, công thức, sai số, thứ tự và thời hạn có căn cứ.
- [ ] Có điểm quan sát phù hợp cho từng kết quả.
- [ ] Trường hợp thất bại có kiểm tra trạng thái và tác động phụ không mong muốn.
- [ ] Xử lý bất đồng bộ có điều kiện hoàn tất và giới hạn chờ rõ.
- [ ] Test oracle độc lập đủ mức với logic đang kiểm tra.
- [ ] Test case liên kết với yêu cầu và ghi lại bằng chứng cần thu thập.

## 14. Bài tập áp dụng

Một chức năng đăng ký tài khoản có yêu cầu minh họa:

- Người dùng gửi email hợp lệ chưa được sử dụng và mật khẩu đáp ứng chính sách.
- Hệ thống tạo tài khoản ở trạng thái chờ xác minh.
- Hệ thống tạo yêu cầu gửi email xác minh.
- Nếu email đã tồn tại, hệ thống từ chối theo chính sách bảo mật và không tạo tài khoản thứ hai.

Hãy thực hiện:

1. Viết expected result riêng cho phản hồi, trạng thái tài khoản, dữ liệu được lưu và tác dụng phụ gửi email.
2. Xác định những điều phải giữ nguyên khi email đã tồn tại hoặc dữ liệu không hợp lệ.
3. Chọn điểm quan sát cho tài khoản và yêu cầu gửi email.
4. Xác định oracle cho định dạng email, chính sách mật khẩu và trạng thái tài khoản.
5. Viết một test thành công, một test thất bại và một test gửi lặp.
6. Ghi mã yêu cầu, test ID, giá trị thực tế cần thu thập và bằng chứng dùng để kết luận.

**Tiêu chí tự đánh giá:** Người thực hiện khác có thể chạy test mà không phải đoán kết quả; mỗi khẳng định có căn cứ và điểm quan sát; test kiểm tra cả điều phải xảy ra lẫn điều không được xảy ra; kết quả bất đồng bộ có thời hạn rõ và bằng chứng có thể truy vết.

Kết quả mong đợi cần mô tả toàn bộ hành vi có ý nghĩa của một thao tác: phản hồi trực tiếp, thay đổi trạng thái và tác dụng phụ. Khi mỗi phần có nguồn kỳ vọng, điểm quan sát và bằng chứng phù hợp, test case sẽ đưa ra kết luận rõ ràng, hỗ trợ tìm nguyên nhân lỗi và giữ được khả năng truy vết khi yêu cầu hoặc cách triển khai thay đổi.
