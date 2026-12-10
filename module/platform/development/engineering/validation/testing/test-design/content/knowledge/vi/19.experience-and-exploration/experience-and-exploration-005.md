# Test charter, mục tiêu và giới hạn của phiên khám phá

Kiểm thử khám phá (*exploratory testing*) là cách kiểm thử trong đó người kiểm thử học về sản phẩm, thiết kế thử nghiệm và thực thi kiểm tra trong cùng một quá trình. Thay vì làm theo một danh sách bước cố định đã chuẩn bị đầy đủ từ trước, người kiểm thử dùng hiểu biết hiện tại để chọn thao tác tiếp theo, quan sát phản hồi và điều chỉnh hướng khám phá.

Tính linh hoạt này cần một mục tiêu và ranh giới rõ ràng. Nếu chỉ mở ứng dụng rồi thao tác tùy ý, nhóm khó biết phiên kiểm thử đang tìm điều gì, phạm vi nào đã được xem xét và kết quả có ý nghĩa ra sao. **Test charter** cung cấp định hướng cho phiên khám phá: nêu mục tiêu, khu vực cần khảo sát, câu hỏi hoặc rủi ro cần làm sáng tỏ, giới hạn và bằng chứng cần thu thập.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, charter giúp biến yêu cầu và quy tắc nghiệp vụ thành một phiên kiểm thử có chủ đích. Charter không phải kịch bản từng bước. Nó xác định điều cần tìm hiểu và giới hạn công việc, để người kiểm thử có thể lựa chọn các thử nghiệm phù hợp trong khi vẫn duy trì khả năng truy vết và báo cáo kết quả.

## 1. Test charter là gì?

**Test charter** là bản mô tả ngắn gọn định hướng cho một phiên kiểm thử khám phá (*exploratory testing session*). Charter xác định:

- Khu vực, chức năng hoặc luồng nghiệp vụ cần khám phá.
- Mục tiêu hoặc câu hỏi kiểm thử cần trả lời.
- Rủi ro, giả thuyết hoặc hành vi đáng quan tâm.
- Phạm vi được phép kiểm tra và những phần nằm ngoài phạm vi.
- Điều kiện, dữ liệu và môi trường cần có.
- Giới hạn thời gian, quyền truy cập và điều kiện dừng.
- Bằng chứng và kết quả cần ghi lại sau phiên.

Ví dụ charter ngắn:

> Khám phá luồng áp dụng mã giảm giá trong giỏ hàng để tìm các trường hợp hệ thống tính sai tổng tiền khi người dùng thay đổi số lượng, địa chỉ giao hàng hoặc mã khuyến mại. Tập trung vào quy tắc cộng dồn, điều kiện tối thiểu và việc cập nhật lại tổng tiền sau mỗi thay đổi. Dùng tài khoản và dữ liệu thử nghiệm; không thực hiện thanh toán thật. Phiên kéo dài 45 phút và kết thúc bằng ghi nhận lỗi, câu hỏi còn mở và các khu vực chưa được kiểm tra.

Charter đủ cụ thể để người kiểm thử biết cần tập trung vào đâu, nhưng vẫn mở để họ chọn dữ liệu, chuỗi thao tác và phép thử tiếp theo dựa trên quan sát.

### Charter khác test case như thế nào?

| Test charter | Test case theo kịch bản |
|---|---|
| Nêu mục tiêu, phạm vi, rủi ro và câu hỏi cần khám phá | Nêu tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi cụ thể |
| Cho phép người kiểm thử điều chỉnh thao tác theo phát hiện | Thường có trình tự thực hiện xác định trước |
| Hướng tới học hỏi, tìm rủi ro và phát hiện hành vi bất ngờ | Hướng tới xác minh một điều kiện hoặc kết quả đã xác định |
| Kết quả có thể bao gồm phát hiện mới, giả thuyết và câu hỏi cần làm rõ | Kết quả thường là pass/fail hoặc trạng thái thực thi |
| Có thể tạo test case mới sau phiên | Thường được chuẩn bị trước khi thực thi |

Hai cách tiếp cận bổ trợ nhau. Khám phá có thể phát hiện một quy tắc chưa được mô tả, từ đó nhóm viết test case hồi quy để bảo vệ hành vi đã xác nhận. Ngược lại, test case hiện có giúp người kiểm thử biết luồng cơ bản và những quy tắc đã được xác minh.

## 2. Mục tiêu của phiên khám phá

Mục tiêu phải mô tả điều người kiểm thử muốn tìm hiểu hoặc xác minh. Mục tiêu tốt hướng tới hành vi, rủi ro hoặc câu hỏi có thể quan sát, thay vì chỉ nêu tên một màn hình.

Ví dụ mục tiêu còn rộng:

- Kiểm thử trang thanh toán.
- Khám phá chức năng người dùng.
- Kiểm tra API đơn hàng.

Có thể cụ thể hơn:

- Tìm các trường hợp tổng tiền thay đổi không nhất quán khi cập nhật số lượng, phí giao hàng và mã giảm giá.
- Xác định hành vi của API khi cùng một yêu cầu tạo đơn được gửi lại sau timeout.
- Khám phá cách quyền người dùng thay đổi khi tài khoản chuyển giữa hoạt động, tạm khóa và khôi phục.
- Tìm các trường hợp dữ liệu nhập có Unicode, khoảng trắng hoặc định dạng dài làm sai kết quả tìm kiếm.

### Các loại mục tiêu thường gặp

- **Tìm lỗi:** phát hiện hành vi sai, không nhất quán hoặc gây tác động ngoài ý muốn.
- **Xác minh rủi ro:** kiểm tra một rủi ro cụ thể như mất dữ liệu, tính sai tiền hoặc truy cập trái quyền.
- **Tìm hiểu hành vi:** làm rõ chức năng, trạng thái, quy tắc hoặc cách hệ thống phản hồi.
- **Kiểm tra tính dễ sử dụng:** quan sát người dùng có hiểu và hoàn thành được nhiệm vụ hay không.
- **Khảo sát độ bền:** kiểm tra cách hệ thống phản ứng với dữ liệu lạ, thao tác nhanh, gián đoạn hoặc phụ thuộc không ổn định.
- **Kiểm tra tích hợp:** tìm sai lệch giữa các thành phần, API, dịch vụ ngoài hoặc luồng sự kiện.
- **Xác minh thay đổi:** khám phá vùng có nguy cơ hồi quy sau khi sửa lỗi hoặc thay đổi cấu hình.

Một phiên có thể có nhiều mục tiêu liên quan, nhưng nên chọn một mục tiêu chính và giới hạn số mục tiêu phụ. Nếu charter cố bao quát mọi khía cạnh của một hệ thống lớn, người kiểm thử sẽ khó ưu tiên và khó kết luận phiên đã đạt mục đích hay chưa.

## 3. Viết mục tiêu theo câu hỏi có thể điều tra

Một cách hữu ích là chuyển mục tiêu thành câu hỏi:

- Điều gì xảy ra nếu người dùng thay đổi dữ liệu sau khi hệ thống đã tính kết quả?
- Hệ thống có duy trì cùng một quy tắc khi thao tác qua giao diện và API không?
- Khi một bước thất bại, dữ liệu trước đó có bị thay đổi một phần không?
- Người dùng có thể thực hiện hành động khi trạng thái hoặc quyền thay đổi giữa phiên không?
- Khi gửi lại yêu cầu, hệ thống có tạo tác động trùng không?
- Kết quả có nhất quán giữa các trang, bộ lọc hoặc cách sắp xếp không?

Một câu hỏi tốt giúp người kiểm thử lựa chọn dữ liệu và phép thử. Nó cũng giúp debrief đánh giá câu hỏi đã được trả lời, còn bằng chứng nào thiếu và câu hỏi mới nào xuất hiện.

### Kết hợp mục tiêu với rủi ro

Mục tiêu nên ưu tiên theo tác động nếu lỗi xảy ra, khả năng xảy ra và khả năng phát hiện. Ví dụ, lỗi hiển thị một biểu tượng ít quan trọng có thể có mức ưu tiên thấp hơn lỗi tính sai tổng thanh toán hoặc cho phép tài khoản không có quyền truy cập dữ liệu.

Có thể dùng bảng đơn giản:

| Rủi ro | Tác động | Khả năng xảy ra | Ưu tiên khám phá |
|---|---|---|---|
| Tổng tiền bị tính sai khi đổi mã giảm giá | Cao | Trung bình | Cao |
| Người dùng xem được đơn của người khác | Rất cao | Thấp đến trung bình | Cao |
| Nhãn phụ bị lệch trên màn hình nhỏ | Thấp | Trung bình | Thấp hơn |

Điểm số chỉ hỗ trợ thảo luận. Nếu lỗi có thể gây lộ dữ liệu, mất tiền hoặc vi phạm quyền, tác động có thể đủ để ưu tiên ngay cả khi xác suất thấp.

## 4. Phạm vi và giới hạn của phiên

Phạm vi (*scope*) xác định phần hệ thống mà phiên được phép và dự kiến khám phá. Giới hạn (*boundary*) làm rõ điểm bắt đầu, điểm kết thúc và những nội dung không thuộc phiên.

Một charter nên nêu:

- **In scope:** chức năng, luồng, vai trò, dữ liệu hoặc điều kiện sẽ khảo sát.
- **Out of scope:** phần không được kiểm tra trong phiên này và lý do.
- **Điểm vào:** trang, API, sự kiện, tài khoản hoặc trạng thái bắt đầu.
- **Điểm ra:** kết quả hoặc trạng thái cần đạt để kết thúc luồng.
- **Ranh giới phụ thuộc:** dịch vụ ngoài, môi trường, quyền hoặc dữ liệu mà phiên không kiểm soát.
- **Ranh giới thay đổi:** phần nào có thể được sửa trong môi trường thử nghiệm và phần nào không được phép tác động.

Ví dụ:

| Hạng mục | Phạm vi |
|---|---|
| In scope | Áp dụng, thay thế và gỡ mã giảm giá; tính lại tổng tiền; kiểm tra điều kiện tối thiểu |
| Out of scope | Thanh toán qua ngân hàng thật; hoàn tiền; kiểm thử tải lớn |
| Điểm vào | Giỏ hàng đã có ít nhất một sản phẩm |
| Điểm ra | Tổng tiền và trạng thái mã giảm giá được hiển thị nhất quán |
| Phụ thuộc | Dịch vụ giá và khuyến mại trên môi trường test |
| Giới hạn tác động | Không tạo giao dịch tiền thật hoặc gửi thông báo tới khách hàng thật |

Out of scope không có nghĩa là chức năng đó không quan trọng. Nó cho biết phần đó sẽ được kiểm tra ở một phiên, kế hoạch hoặc loại test khác.

### Tránh phạm vi quá rộng

“Khám phá toàn bộ quy trình đặt hàng” có thể gồm tìm kiếm, giỏ hàng, tồn kho, khuyến mại, thanh toán, giao hàng, hủy và hoàn tiền. Trong một phiên ngắn, phạm vi này khó tạo ra bằng chứng sâu.

Có thể chia thành các charter nhỏ hơn:

- Tính nhất quán giá và khuyến mại trong giỏ hàng.
- Giữ tồn kho khi hai người đặt sản phẩm cuối cùng.
- Xử lý retry khi tạo đơn sau timeout.
- Hành vi hủy đơn trước và sau khi thanh toán xác nhận.

Phạm vi nhỏ hơn giúp người kiểm thử theo dõi trạng thái, dữ liệu và oracle tốt hơn.

## 5. Ranh giới giữa khám phá và kiểm thử có kịch bản

Kiểm thử khám phá không có nghĩa là bỏ qua yêu cầu hoặc làm việc không có kế hoạch. Người kiểm thử vẫn cần biết mục tiêu, quy tắc đã xác nhận, dữ liệu được phép và rủi ro. Điểm khác biệt là trình tự thao tác có thể được điều chỉnh khi có thông tin mới.

Một phiên có thể kết hợp:

- Một số test case đã có để thiết lập trạng thái nền.
- Thử nghiệm khám phá để kiểm tra biến thể và tương tác chưa được mô tả.
- Kiểm tra xác nhận lại phát hiện bằng chuỗi thao tác có thể tái hiện.
- Ghi nhận test case hồi quy sau khi lỗi được xác nhận và sửa.

Không nên biến charter thành danh sách hàng chục bước cố định. Nếu từng bước và kết quả đều được xác định trước, đó có thể là một test case hoặc test procedure. Charter nên giữ đủ không gian để người kiểm thử học hỏi và đổi hướng.

### Những gì không nên xem là khám phá có cấu trúc

- Thao tác ngẫu nhiên mà không có mục tiêu hoặc ghi chép.
- Lặp lại các bước đã tự động hóa mà không tìm hiểu thêm rủi ro.
- Chỉ kiểm tra giao diện mà không quan sát dữ liệu hoặc kết quả nghiệp vụ khi mục tiêu cần các bằng chứng đó.
- Tiếp tục thử sau khi hết thời gian hoặc vượt ranh giới an toàn đã thỏa thuận.
- Ghi “không thấy lỗi” mà không nêu phạm vi, dữ liệu và giới hạn của phiên.

## 6. Timebox và giới hạn thời gian

Phiên khám phá thường được giới hạn thời gian (*timebox*) để duy trì trọng tâm và tạo điểm dừng rõ ràng. Timebox có thể là 30, 45, 60 hoặc 90 phút tùy độ phức tạp và mục tiêu.

Timebox không có nghĩa phải dừng ngay cả khi đang ở giữa một thao tác không an toàn. Người kiểm thử cần dừng hoặc đưa hệ thống về trạng thái an toàn trước, rồi ghi nhận phần việc còn lại.

### Cấu trúc một timebox

Ví dụ phiên 60 phút:

| Hoạt động | Thời lượng gợi ý | Mục tiêu |
|---|---:|---|
| Chuẩn bị | 5 phút | Kiểm tra môi trường, tài khoản, dữ liệu và charter |
| Khám phá chính | 40 phút | Thực hiện thử nghiệm theo mục tiêu, điều chỉnh theo quan sát |
| Xác minh phát hiện | 10 phút | Tái hiện các hành vi đáng chú ý, thu thập bằng chứng |
| Debrief | 5 phút | Tóm tắt kết quả, rủi ro còn lại và bước tiếp theo |

Đây là cách phân bổ tham khảo. Nếu cần thời gian thiết lập dài, có thể chuẩn bị trước ngoài timebox theo quy trình dự án. Cần ghi rõ thời gian thực tế để người đọc hiểu mức độ khảo sát.

### Khi nào dừng sớm?

Có thể kết thúc trước thời hạn khi:

- Mục tiêu đã được trả lời đủ bằng chứng.
- Phát hiện một lỗi nghiêm trọng khiến tiếp tục có thể gây tác động ngoài ý muốn.
- Môi trường hoặc dịch vụ phụ thuộc không khả dụng.
- Thiếu quyền, dữ liệu hoặc điều kiện cần thiết.
- Rủi ro phát sinh vượt phạm vi được phép.
- Không thể tiếp tục mà không thay đổi hệ thống ngoài quyền của phiên.

Khi dừng sớm, ghi lý do và phần chưa kiểm tra. Không nên ghi “hoàn thành” nếu mục tiêu chỉ được khảo sát một phần.

## 7. Ràng buộc an toàn và giới hạn tác động

Charter cần làm rõ những hành động nào được phép, đặc biệt khi hệ thống có dữ liệu hoặc tích hợp thật. Ranh giới này bảo vệ dữ liệu, tài khoản, khách hàng và dịch vụ phụ thuộc.

Ví dụ các giới hạn có thể cần nêu:

- Chỉ dùng tài khoản và dữ liệu thử nghiệm.
- Không gửi email, SMS hoặc thông báo tới người dùng thật.
- Không thực hiện thanh toán, hoàn tiền hoặc chuyển tiền thật.
- Không xóa hoặc sửa dữ liệu ngoài tập dữ liệu được cấp.
- Không tạo tải lớn hoặc chạy lặp vô hạn trên dịch vụ dùng chung.
- Không kiểm tra truy cập vào dữ liệu của người dùng khác nếu không có môi trường và ủy quyền phù hợp.
- Không thay đổi cấu hình, feature flag hoặc quyền quản trị ngoài phạm vi.

Nếu một thao tác có thể tạo tác động không thể đảo ngược, charter nên xác định người có quyền phê duyệt và cơ chế khôi phục. Nếu chưa có quyền hoặc môi trường an toàn, đưa hành động đó ra ngoài phạm vi và ghi thành rủi ro cần kiểm tra riêng.

## 8. Chuẩn bị dữ liệu và trạng thái bắt đầu

Khám phá có thể linh hoạt, nhưng dữ liệu đầu vào cần được kiểm soát đủ để kết quả có thể hiểu và tái hiện.

Charter nên chỉ ra:

- Tài khoản hoặc vai trò cần có.
- Trạng thái ban đầu của đối tượng.
- Dữ liệu chuẩn bị trước và dữ liệu có thể thay đổi trong phiên.
- Cấu hình, locale, múi giờ hoặc feature flag liên quan.
- Dữ liệu biên hoặc dữ liệu đại diện.
- Nguồn dữ liệu được phép sử dụng.
- Cách làm sạch hoặc khôi phục dữ liệu sau phiên.

Ví dụ cho charter khuyến mại:

| Loại dữ liệu | Chuẩn bị |
|---|---|
| Tài khoản | Người mua thông thường và người mua có hạng thành viên |
| Sản phẩm | Sản phẩm đủ điều kiện, không đủ điều kiện và sản phẩm có giới hạn tồn kho |
| Mã giảm giá | Mã còn hiệu lực, hết hạn, đã đạt giới hạn sử dụng và mã có mức tối thiểu |
| Giỏ hàng | Giỏ một sản phẩm, nhiều sản phẩm và tổng tiền sát ngưỡng |
| Địa chỉ | Khu vực hỗ trợ và khu vực không hỗ trợ |
| Thời gian | Đồng hồ test hoặc dữ liệu thời hạn được kiểm soát nếu cần |

Không nên chuẩn bị mọi biến thể trước nếu mục tiêu là khám phá. Hãy chuẩn bị đủ dữ liệu để bắt đầu, sau đó tạo thêm dữ liệu có chủ đích theo phát hiện.

## 9. Môi trường và phụ thuộc

Kết quả khám phá có thể bị ảnh hưởng bởi môi trường. Charter cần ghi phiên bản ứng dụng, môi trường, cấu hình và các dịch vụ ngoài có liên quan.

Những điều cần xác định:

- Môi trường dev, test, staging hay sandbox.
- Phiên bản build hoặc commit được kiểm tra.
- Feature flag và cấu hình quan trọng.
- Dịch vụ ngoài thật hay giả lập.
- Dữ liệu đã được seed hoặc reset chưa.
- Có tác vụ nền, đồng bộ hoặc queue ảnh hưởng tới trạng thái không.
- Có giới hạn rate limit, timeout hoặc quota cần tuân thủ không.
- Cách thu thập log, request ID, trace hoặc ảnh chụp màn hình.

Nếu dịch vụ phụ thuộc lỗi, cần phân biệt lỗi của sản phẩm với lỗi môi trường. Ghi lại thời điểm, request ID và trạng thái dịch vụ nếu có thể. Không kết luận chức năng sai chỉ từ một phản hồi lỗi không ổn định của môi trường.

## 10. Heuristic và hướng khám phá

Charter xác định mục tiêu; heuristic giúp người kiểm thử chọn thao tác tiếp theo. Heuristic là gợi ý có hệ thống, không phải danh sách bắt buộc phải chạy hết.

### Khám phá theo dữ liệu

- Tập rỗng, một phần tử, nhiều phần tử.
- Giá trị nhỏ nhất, lớn nhất và sát ngưỡng.
- Thiếu trường, `null`, chuỗi rỗng và giá trị mặc định.
- Unicode, khoảng trắng, ký tự đặc biệt và độ dài lớn.
- Dữ liệu trùng, thứ tự khác nhau và dữ liệu không nhất quán.

### Khám phá theo trạng thái

- Trạng thái ban đầu, trạng thái đang xử lý và trạng thái cuối.
- Hành động lặp lại hoặc hành động sai thứ tự.
- Chuyển trạng thái sau khi quyền hoặc dữ liệu thay đổi.
- Hủy, timeout, retry và khôi phục.
- Nhiều người dùng hoặc tiến trình cùng thao tác trên một tài nguyên.

### Khám phá theo luồng

- Đi đường bình thường rồi thay đổi một yếu tố.
- Bắt đầu ở giữa luồng nếu có thể chuẩn bị trạng thái hợp lệ.
- Thử quay lại, làm mới, mở tab khác hoặc gửi lại yêu cầu.
- Thực hiện thao tác nhanh hoặc thay đổi dữ liệu khi yêu cầu đang xử lý.
- Kiểm tra sự nhất quán giữa UI, API, dữ liệu và sự kiện.

### Khám phá theo rủi ro

- Quyền truy cập và phân tách dữ liệu.
- Tiền, giá, phí, khuyến mại và hoàn tiền.
- Tính duy nhất, idempotency và xử lý đồng thời.
- Mất dữ liệu, cập nhật một phần và khôi phục.
- Giới hạn tài nguyên, timeout và retry.
- Tích hợp với hệ thống ngoài.

Người kiểm thử nên ghi lại heuristic nào đã dẫn tới phát hiện để nhóm có thể học từ phiên và thiết kế phiên tiếp theo.

## 11. Giữ mục tiêu khi đổi hướng khám phá

Trong một phiên, một phát hiện có thể dẫn tới hướng thử nghiệm mới. Đây là đặc điểm bình thường của khám phá, nhưng mọi lần đổi hướng cần được liên hệ với mục tiêu hoặc rủi ro của charter.

Ví dụ, khi thử áp dụng mã giảm giá, người kiểm thử phát hiện tổng tiền chỉ cập nhật sau khi tải lại trang. Có thể mở rộng để kiểm tra:

- Tổng tiền ở UI có khớp API không?
- Nếu thay đổi số lượng trước khi tải lại, mã giảm giá được tính trên giá trị nào?
- Nếu gửi hai yêu cầu cập nhật gần nhau, phản hồi cũ có ghi đè kết quả mới không?
- Nếu làm mới trang, trạng thái mã giảm giá có được khôi phục đúng không?

Các hướng này vẫn liên quan đến tính nhất quán của giá và khuyến mại. Nếu phát hiện dẫn tới một chủ đề khác hẳn, chẳng hạn cấu hình email marketing, hãy ghi thành câu hỏi hoặc charter mới thay vì để phiên hiện tại mất trọng tâm.

### Ghi lại quyết định đổi hướng

Khi đổi hướng, ghi:

- Quan sát nào kích hoạt hướng mới?
- Hướng mới liên quan mục tiêu chính ra sao?
- Có cần thêm dữ liệu, quyền hoặc môi trường không?
- Có làm vượt timebox hoặc phạm vi không?
- Có nên tạo charter riêng cho phiên tiếp theo không?

Nếu hướng mới làm thay đổi đáng kể phạm vi, cần xin quyết định từ người sở hữu kiểm thử hoặc người quản lý phiên trước khi tiếp tục.

## 12. Ví dụ charter hoàn chỉnh: khám phá mã giảm giá

### Bối cảnh

Một cửa hàng trực tuyến cho phép người mua áp dụng mã giảm giá vào giỏ hàng. Tổng tiền phụ thuộc vào sản phẩm đủ điều kiện, số lượng, mức giảm, ngưỡng tối thiểu, hạng thành viên và khu vực giao hàng.

### Charter

| Trường | Nội dung |
|---|---|
| Charter ID | `CH-PRICE-01` |
| Tên | Khám phá tính nhất quán khi áp dụng mã giảm giá |
| Mục tiêu chính | Tìm trường hợp tổng tiền hoặc trạng thái mã giảm giá không nhất quán khi người mua thay đổi giỏ hàng |
| Câu hỏi | Hệ thống có tính lại giảm giá đúng khi thay đổi số lượng, sản phẩm, địa chỉ hoặc mã không? |
| Rủi ro | Thu sai tiền, áp dụng mã không hợp lệ, giữ giảm giá sau khi không còn đủ điều kiện |
| In scope | Áp dụng, thay thế, gỡ mã; thay đổi số lượng; thêm/xóa sản phẩm; thay đổi địa chỉ; làm mới trang |
| Out of scope | Thanh toán thật, hoàn tiền, kiểm thử tải và chiến dịch marketing |
| Điểm vào | Giỏ hàng có ít nhất một sản phẩm thử nghiệm |
| Điểm ra | Tổng tiền, mức giảm và trạng thái mã được xác minh sau thao tác |
| Dữ liệu | Mã hợp lệ, hết hạn, đạt ngưỡng, sản phẩm đủ/không đủ điều kiện |
| Vai trò | Người mua thường và thành viên |
| Môi trường | Staging với dịch vụ khuyến mại test |
| Timebox | 60 phút |
| Giới hạn | Không thực hiện thanh toán thật; chỉ dùng dữ liệu test |
| Bằng chứng | Request/response, ảnh màn hình, mã đơn thử nghiệm, log và ghi chú thao tác |

### Hướng khám phá gợi ý

1. Áp dụng mã hợp lệ vào giỏ một sản phẩm.
2. Thay đổi số lượng để đi qua ngưỡng tối thiểu.
3. Thêm sản phẩm không đủ điều kiện rồi quan sát cách tính giảm giá.
4. Thay mã đang áp dụng bằng mã khác.
5. Gỡ mã và xác minh tổng tiền trở về đúng.
6. Thay đổi địa chỉ hoặc hạng thành viên nếu chúng ảnh hưởng điều kiện.
7. Làm mới trang hoặc mở lại giỏ hàng để kiểm tra trạng thái được khôi phục.
8. Gửi thao tác cập nhật gần nhau nếu môi trường cho phép và kiểm tra kết quả cuối.

Đây là gợi ý khám phá, không phải thứ tự bắt buộc. Người kiểm thử có thể đổi thứ tự hoặc chọn nhánh khác khi quan sát thấy hành vi đáng chú ý.

### Tiêu chí hoàn thành phiên

- Đã khảo sát ít nhất các lớp mã hợp lệ và không hợp lệ thuộc phạm vi.
- Đã kiểm tra việc tính lại tổng sau các thay đổi chính trong giỏ.
- Đã ghi nhận các sai lệch, phát hiện và câu hỏi chưa được trả lời.
- Mỗi phát hiện quan trọng có bước tái hiện và bằng chứng.
- Đã ghi rõ các nhánh chưa kiểm tra do hết thời gian hoặc thiếu dữ liệu.

Tiêu chí này không khẳng định toàn bộ quy tắc khuyến mại đã được bao phủ. Nó xác định mức công việc tối thiểu cần báo cáo trong phiên.

## 13. Ví dụ charter hoàn chỉnh: retry khi tạo đơn

### Bối cảnh

API tạo đơn có thể bị timeout khi client chờ phản hồi. Client có thể gửi lại cùng yêu cầu. Rủi ro chính là tạo hai đơn hoặc thu tiền hai lần nếu lần đầu đã được xử lý nhưng phản hồi bị mất.

### Charter

| Trường | Nội dung |
|---|---|
| Charter ID | `CH-ORDER-RETRY-02` |
| Mục tiêu | Khám phá tính idempotent của việc tạo đơn khi request bị gửi lại |
| Câu hỏi | Gửi lại cùng idempotency key có tạo thêm đơn hoặc giao dịch không? |
| Rủi ro | Đơn trùng, giữ tồn kho trùng, thu tiền trùng hoặc trạng thái đơn không nhất quán |
| In scope | Timeout, retry cùng key, retry với payload khác, phản hồi chậm và trạng thái đơn sau xử lý |
| Out of scope | Thanh toán ngân hàng thật, kiểm thử tải lớn, thay đổi cấu hình production |
| Dữ liệu | Một giỏ hàng test, tài khoản test, key duy nhất cho từng tình huống |
| Môi trường | Sandbox với payment stub hoặc cổng thanh toán test |
| Timebox | 45 phút |
| Giới hạn | Không tạo giao dịch tài chính thật; không gửi request lặp không giới hạn |
| Bằng chứng | Idempotency key, request ID, order ID, payment reference, log và thời điểm |

### Hướng khám phá

- Gửi yêu cầu thành công và gửi lại cùng key.
- Mô phỏng timeout sau khi server đã ghi nhận đơn.
- Gửi lại cùng key với payload giống hệt.
- Gửi lại cùng key nhưng payload thay đổi.
- Gửi hai yêu cầu cùng key gần như đồng thời.
- Dùng key mới để xác minh yêu cầu mới được xem là một thao tác khác.
- Kiểm tra trạng thái cuối của đơn, tồn kho và giao dịch test.

### Bằng chứng cần xác minh

- Số đơn logic được tạo.
- Số lần giữ tồn kho hoặc tạo giao dịch.
- Phản hồi cho lần gửi lại.
- Quan hệ giữa request ID, idempotency key và order ID.
- Trạng thái cuối cùng sau khi các xử lý bất đồng bộ hoàn tất.

Nếu hệ thống quy định payload khác nhau với cùng key phải bị từ chối, charter cần ghi rõ đây là một hành vi mong đợi. Không được coi mọi phản hồi khác nhau là lỗi nếu hợp đồng cho phép một kết quả cụ thể.

## 14. Vai trò trong phiên khám phá

Phiên có thể do một người thực hiện hoặc nhiều người phối hợp. Vai trò cần được xác định đủ rõ để biết ai quyết định phạm vi, ai thực thi và ai nhận kết quả.

- **Người sở hữu charter:** xác nhận mục tiêu, rủi ro, phạm vi và giới hạn.
- **Người kiểm thử:** điều khiển phiên, chọn thử nghiệm, quan sát và ghi bằng chứng.
- **Người ghi chép (*scribe*):** ghi thao tác, kết quả, thời điểm và câu hỏi trong phiên pair testing.
- **Chuyên gia nghiệp vụ hoặc kỹ thuật:** hỗ trợ giải thích quy tắc, dữ liệu hoặc kiến trúc khi cần.
- **Người debrief:** cùng đánh giá kết quả, quyết định bước tiếp theo và xác nhận các phát hiện cần xử lý.

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Điều quan trọng là không để trách nhiệm phê duyệt phạm vi hoặc quyết định tác động ngoài môi trường bị mơ hồ.

### Pair testing và mob testing

Trong pair testing, hai người cùng khám phá một mục tiêu; một người có thể điều khiển thao tác và người còn lại quan sát, đặt câu hỏi, ghi chép. Mob testing mở rộng cách làm này cho một nhóm. Charter giúp nhóm duy trì cùng mục tiêu và tránh nhiều người cùng thử các hướng không liên quan.

Nếu có nhiều người, cần thống nhất cách ghi ID phiên, dữ liệu, phát hiện và người chịu trách nhiệm. Không nên để hai người thay đổi cùng một dữ liệu dùng chung mà không biết tác động của nhau.

## 15. Ghi chép trong phiên

Ghi chép tốt giúp biến những quan sát ngắn thành bằng chứng có thể xem xét lại. Không cần ghi mọi thao tác nhỏ theo kiểu nhật ký dài, nhưng phải đủ thông tin để tái hiện phát hiện quan trọng.

Các nội dung nên ghi:

- Thời gian bắt đầu và kết thúc.
- Charter ID và mục tiêu.
- Phiên bản, môi trường và cấu hình.
- Tài khoản, vai trò và dữ liệu test đã dùng.
- Hướng khám phá hoặc heuristic được áp dụng.
- Thao tác đáng chú ý và trạng thái trước/sau.
- Kết quả quan sát và kỳ vọng liên quan.
- Bằng chứng: ảnh, request/response, log, ID giao dịch hoặc trace.
- Câu hỏi mới, giả thuyết và rủi ro chưa được làm rõ.
- Lý do dừng hoặc đổi hướng.

### Phân biệt quan sát, giả thuyết và kết luận

Ví dụ:

- **Quan sát:** tổng tiền trên trang giỏ hàng không đổi ngay sau khi gỡ mã giảm giá.
- **Giả thuyết:** giao diện chưa cập nhật state sau phản hồi API.
- **Kiểm tra tiếp:** tải lại trang và đọc tổng tiền qua API.
- **Kết luận tạm thời:** API trả tổng mới nhưng UI vẫn hiển thị tổng cũ cho tới khi làm mới.
- **Bằng chứng:** ảnh màn hình, response của API, thời gian và request ID.

Phân biệt các lớp này giúp tránh báo cáo giả thuyết như một lỗi đã được xác nhận.

## 16. Xác minh và báo cáo phát hiện

Một phát hiện trong phiên khám phá có thể là lỗi, câu hỏi nghiệp vụ, rủi ro, hành vi bất ngờ nhưng hợp lệ hoặc vấn đề môi trường. Cần phân loại trước khi chuyển thành bug.

### Khi nào đủ bằng chứng để báo lỗi?

Thông thường cần:

- Bước tái hiện hoặc chuỗi thao tác có thể lặp lại.
- Tiền điều kiện, dữ liệu và môi trường.
- Hành vi thực tế.
- Hành vi mong đợi hoặc quy tắc nguồn.
- Bằng chứng hỗ trợ.
- Mức độ ảnh hưởng và phạm vi có thể xảy ra.

Nếu chưa có expected result rõ vì quy tắc chưa được xác nhận, hãy ghi là câu hỏi hoặc phát hiện cần làm rõ, không tự tạo quy tắc mới.

### Mẫu ghi nhận phát hiện

| Trường | Nội dung |
|---|---|
| Finding ID | Mã phát hiện duy nhất |
| Session / Charter ID | Phiên và charter liên quan |
| Tóm tắt | Hành vi quan sát được |
| Mức độ | Tác động và mức ưu tiên đề xuất |
| Tiền điều kiện | Tài khoản, trạng thái, dữ liệu và cấu hình |
| Bước tái hiện | Chuỗi thao tác tối thiểu |
| Kết quả thực tế | Phản hồi, trạng thái và tác động quan sát |
| Kết quả mong đợi | Quy tắc hoặc yêu cầu làm oracle |
| Bằng chứng | Ảnh, log, request, response, trace hoặc ID |
| Tính tái hiện | Luôn xảy ra, thỉnh thoảng hoặc chưa xác nhận |
| Trạng thái | Bug, câu hỏi, rủi ro hoặc vấn đề môi trường |
| Bước tiếp theo | Điều tra, test hồi quy, xác nhận nghiệp vụ hoặc phiên khác |

### Tái hiện tối thiểu

Khi tìm thấy hành vi bất thường, hãy rút ngắn chuỗi thao tác nhưng vẫn giữ được lỗi. Một chuỗi ngắn giúp developer hiểu nguyên nhân và giảm nhiễu từ các bước không liên quan. Không làm mất bằng chứng ban đầu trước khi đã lưu dữ liệu cần thiết.

## 17. Debrief sau phiên

Debrief là phần trao đổi sau phiên để tóm tắt đã khám phá điều gì, phát hiện nào quan trọng và bước tiếp theo là gì. Đây không chỉ là báo cáo thời lượng.

Các câu hỏi debrief:

1. Mục tiêu chính đã được trả lời đến mức nào?
2. Khu vực nào đã được khám phá và khu vực nào chưa?
3. Phát hiện nào đã được xác nhận, phát hiện nào còn là giả thuyết?
4. Rủi ro nào đã giảm và rủi ro nào vẫn còn?
5. Có quy tắc nghiệp vụ hoặc hành vi nào chưa rõ?
6. Có test case hồi quy nào cần tạo?
7. Có cần charter hoặc phiên tiếp theo không?
8. Dữ liệu và môi trường đã được khôi phục chưa?

### Kết quả phiên không chỉ là số bug

Một phiên có thể không phát hiện lỗi nhưng vẫn tạo giá trị nếu:

- Làm rõ một quy tắc chưa được mô tả.
- Xác nhận một rủi ro quan trọng đã được kiểm soát trong phạm vi đã khảo sát.
- Tìm ra điểm yếu của dữ liệu hoặc môi trường test.
- Tạo test case cho một hành vi trước đó chưa được kiểm tra.
- Xác định được khu vực cần điều tra sâu hơn.

Ngược lại, số lượng bug cao không tự chứng minh phiên có chất lượng nếu phát hiện trùng lặp, thiếu bằng chứng hoặc không liên quan mục tiêu.

## 18. Đánh giá mức độ hoàn thành và độ bao phủ của phiên

Không nên đo chất lượng phiên khám phá chỉ bằng số lỗi hoặc phần trăm coverage. Có thể đánh giá theo nhiều khía cạnh:

- Mục tiêu đã được khảo sát đến đâu.
- Các rủi ro ưu tiên đã được kiểm tra chưa.
- Các lớp dữ liệu, trạng thái hoặc nhánh quan trọng đã được thử chưa.
- Chất lượng bằng chứng và khả năng tái hiện.
- Những câu hỏi còn mở và lý do chưa giải quyết.
- Test case hoặc tài liệu mới được tạo sau phiên.
- Mức độ tuân thủ phạm vi, timebox và giới hạn an toàn.

### Trạng thái kết quả gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| Hoàn thành mục tiêu | Đã có bằng chứng đủ trả lời câu hỏi chính trong phạm vi |
| Hoàn thành một phần | Đã khảo sát một phần, còn nội dung quan trọng chưa kiểm tra |
| Bị chặn | Không thể tiếp tục do môi trường, quyền, dữ liệu hoặc phụ thuộc |
| Dừng vì rủi ro | Dừng để tránh tác động ngoài giới hạn hoặc lỗi nghiêm trọng |
| Cần phiên tiếp theo | Phát hiện hoặc câu hỏi mới cần một charter khác |

Ghi trạng thái cùng lý do. “Hoàn thành mục tiêu” chỉ áp dụng cho mục tiêu và phạm vi đã ghi, không có nghĩa toàn bộ chức năng đã được xác minh.

## 19. Duy trì và cải thiện charter

Charter có thể được cập nhật trước hoặc trong phiên khi có thông tin mới, nhưng cần lưu thay đổi quan trọng để hiểu phạm vi thực tế. Nếu mục tiêu hoặc ranh giới thay đổi đáng kể, hãy ghi phiên bản hoặc tạo charter mới.

Nên cập nhật charter khi:

- Quy tắc nghiệp vụ được làm rõ hoặc thay đổi.
- Phát hiện mới làm thay đổi ưu tiên rủi ro.
- Môi trường hoặc dữ liệu không đáp ứng điều kiện ban đầu.
- Một phụ thuộc không khả dụng.
- Phạm vi cần thu hẹp hoặc mở rộng.
- Phiên tiếp theo cần tập trung vào một nhánh mới.

Sau nhiều phiên, nhóm có thể xem lại charter cũ để phát hiện vùng đã được khám phá nhiều lần và vùng vẫn ít bằng chứng. Không nên dùng charter cũ như tài liệu bất biến nếu chức năng, phiên bản hoặc rủi ro đã thay đổi.

### Liên kết charter với test case và yêu cầu

Charter nên có ID và liên kết tới:

- Yêu cầu, quy tắc hoặc tiêu chí chấp nhận.
- Rủi ro và giả thuyết.
- Phiên khám phá đã thực hiện.
- Phát hiện và câu hỏi được tạo.
- Test case hồi quy hoặc test tự động sau phiên.
- Phiên bản sản phẩm và cấu hình đã kiểm tra.

Liên kết này giúp nhóm biết test nào xuất phát từ khám phá và vì sao nó được thêm vào bộ kiểm thử.

## 20. Mẫu test charter có thể tái sử dụng

```text
CHARTER ID:
TÊN PHIÊN:
NGƯỜI SỞ HỮU:
NGƯỜI THỰC HIỆN / SCRIBE:

BỐI CẢNH:
  Chức năng hoặc thay đổi cần khám phá.

MỤC TIÊU CHÍNH:
  Điều cần tìm hiểu hoặc rủi ro cần kiểm tra.

CÂU HỎI / GIẢ THUYẾT:
  Những câu hỏi có thể điều tra và bằng chứng cần tìm.

IN SCOPE:
  Luồng, vai trò, dữ liệu, trạng thái và cấu hình được phép.

OUT OF SCOPE:
  Nội dung không thuộc phiên và lý do.

ĐIỂM VÀO / ĐIỂM RA:
  Trạng thái bắt đầu và điều kiện kết thúc.

DỮ LIỆU / TIỀN ĐIỀU KIỆN:
  Tài khoản, vai trò, dữ liệu nền, trạng thái và cách khôi phục.

MÔI TRƯỜNG / PHỤ THUỘC:
  Phiên bản, cấu hình, dịch vụ ngoài và giới hạn kỹ thuật.

HEURISTIC GỢI Ý:
  Các hướng thử nghiệm có thể dùng, không phải bước bắt buộc.

TIMEBOX:
  Thời gian và cách phân bổ dự kiến.

GIỚI HẠN / ĐIỀU KIỆN DỪNG:
  Tác động không được phép, ngưỡng dừng và cách xử lý khi bị chặn.

BẰNG CHỨNG CẦN LƯU:
  Request, response, log, ảnh, ID và trạng thái.

TIÊU CHÍ DEBRIEF:
  Câu hỏi đã trả lời, rủi ro còn lại và bước tiếp theo.
```

### Mẫu báo cáo phiên

```text
SESSION ID:
CHARTER ID:
NGÀY / TIMEBOX DỰ KIẾN:
THỜI GIAN THỰC TẾ:
MÔI TRƯỜNG / BUILD:
NGƯỜI THAM GIA:

MỤC TIÊU ĐÃ KHẢO SÁT:
PHẠM VI ĐÃ THỰC HIỆN:
HEURISTIC ĐÃ DÙNG:
PHÁT HIỆN ĐÃ XÁC NHẬN:
CÂU HỎI / GIẢ THUYẾT CÒN MỞ:
RỦI RO CÒN LẠI:
KHU VỰC CHƯA KIỂM TRA:
LÝ DO DỪNG / ĐỔI HƯỚNG:
BẰNG CHỨNG / LIÊN KẾT:
TEST CASE HỒI QUY CẦN TẠO:
TRẠNG THÁI PHIÊN:
BƯỚC TIẾP THEO / NGƯỜI PHỤ TRÁCH:
```

## 21. Sai lầm thường gặp

- **Charter chỉ ghi tên chức năng.** Người kiểm thử không biết cần tìm hiểu điều gì.
- **Mục tiêu quá chung.** Không thể đánh giá phiên đã đạt kết quả hay chưa.
- **Phạm vi quá rộng.** Thời gian bị chia nhỏ và thiếu bằng chứng sâu.
- **Không ghi out of scope.** Dễ vô tình thực hiện thao tác có tác động ngoài ý muốn.
- **Biến charter thành kịch bản cố định.** Làm mất khả năng điều chỉnh theo phát hiện.
- **Không có timebox.** Phiên kéo dài mà không có điểm kết thúc hoặc ưu tiên rõ.
- **Không chuẩn bị dữ liệu và trạng thái.** Người kiểm thử mất thời gian tìm điều kiện bắt đầu hoặc không thể tái hiện.
- **Không nêu môi trường và phụ thuộc.** Lỗi môi trường có thể bị nhầm thành lỗi sản phẩm.
- **Không kiểm soát tác động.** Có thể gửi thông báo, tạo giao dịch hoặc sửa dữ liệu thật.
- **Đổi hướng mà không ghi lý do.** Kết quả cuối không còn phản ánh mục tiêu ban đầu.
- **Ghi giả thuyết như lỗi đã xác nhận.** Báo cáo gây hiểu nhầm và khó điều tra.
- **Chỉ báo cáo số bug.** Bỏ qua giá trị học hỏi, rủi ro còn lại và test mới.
- **Không debrief.** Phát hiện không được chuyển thành hành động hoặc test hồi quy.
- **Không khôi phục dữ liệu.** Phiên sau có thể bị ảnh hưởng bởi trạng thái còn sót.

## 22. Quy trình chuẩn bị và thực hiện một phiên khám phá

1. **Chọn mục tiêu.** Xác định chức năng, rủi ro hoặc câu hỏi cần làm sáng tỏ.
2. **Xác nhận quy tắc nguồn.** Thu thập yêu cầu, tiêu chí chấp nhận và những điều đã biết.
3. **Viết charter.** Ghi mục tiêu, câu hỏi, in scope, out of scope và điểm vào/điểm ra.
4. **Xác định giới hạn.** Thống nhất timebox, tác động không được phép và điều kiện dừng.
5. **Chuẩn bị môi trường và dữ liệu.** Xác nhận build, cấu hình, vai trò, trạng thái nền và cách khôi phục.
6. **Chọn heuristic khởi đầu.** Dựa trên rủi ro và các lớp dữ liệu/trạng thái quan trọng.
7. **Thực hiện và quan sát.** Chọn thao tác tiếp theo dựa trên kết quả, ghi lại thay đổi đáng chú ý.
8. **Đổi hướng có kiểm soát.** Liên hệ hướng mới với mục tiêu; tạo charter khác nếu phạm vi thay đổi đáng kể.
9. **Xác minh phát hiện.** Tái hiện tối thiểu, đối chiếu oracle và thu thập bằng chứng.
10. **Kết thúc an toàn.** Dừng thao tác, khôi phục dữ liệu và xác nhận không còn tác động ngoài ý muốn.
11. **Debrief.** Đánh giá mục tiêu, phát hiện, câu hỏi mở và rủi ro còn lại.
12. **Chuyển kết quả thành công việc tiếp theo.** Tạo bug, câu hỏi nghiệp vụ, test case hồi quy hoặc charter mới.

## 23. Checklist rà soát charter

Trước khi bắt đầu, hãy xác nhận:

- Charter có ID, bối cảnh và mục tiêu chính rõ ràng.
- Mục tiêu được viết thành hành vi, rủi ro hoặc câu hỏi có thể điều tra.
- Phạm vi in scope và out of scope được nêu cụ thể.
- Điểm vào, điểm ra và trạng thái ban đầu có thể chuẩn bị.
- Dữ liệu, vai trò và cấu hình cần thiết đã được xác định.
- Môi trường và phụ thuộc đã sẵn sàng hoặc có phương án xử lý khi bị chặn.
- Timebox và cách phân bổ thời gian hợp lý.
- Giới hạn tác động, quyền và điều kiện dừng rõ ràng.
- Có hướng heuristic để bắt đầu nhưng vẫn cho phép điều chỉnh.
- Bằng chứng cần lưu và nguồn oracle được xác định.
- Tiêu chí debrief và trạng thái hoàn thành một phần đã rõ.
- Có cách khôi phục dữ liệu và liên kết kết quả với yêu cầu/rủi ro.

Test charter tạo ra ranh giới cần thiết để khám phá có mục tiêu mà vẫn linh hoạt. Khi mục tiêu, câu hỏi, phạm vi, timebox và giới hạn tác động được xác định rõ, người kiểm thử có thể điều chỉnh thử nghiệm theo phát hiện mà không đánh mất trọng tâm. Việc ghi bằng chứng và debrief sau phiên giúp chuyển hiểu biết mới thành lỗi có thể tái hiện, quy tắc cần làm rõ và test case hồi quy có giá trị.
