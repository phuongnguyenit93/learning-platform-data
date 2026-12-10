# Exploratory testing và quan hệ giữa học, thiết kế, thực thi

Một tester có thể bắt đầu kiểm thử khi chưa biết hết mọi hành vi của sản phẩm. Trong lúc khám phá, tester tìm hiểu quy trình nghiệp vụ, thử dữ liệu và cách sử dụng khác nhau, quan sát phản hồi, đặt câu hỏi mới rồi điều chỉnh phép thử tiếp theo. Quá trình đó được gọi là **exploratory testing (kiểm thử thăm dò)**.

Điểm cốt lõi của exploratory testing là **học hỏi, thiết kế test và thực thi test diễn ra đồng thời, liên tục ảnh hưởng lẫn nhau**. Tester không nhất thiết phải hoàn tất toàn bộ test case trước khi chạy. Kết quả của một phép thử có thể làm lộ ra giả định sai, rủi ro mới hoặc một đường đi chưa được nghĩ đến; thông tin mới lại dẫn đến test tiếp theo. Vì vậy, exploratory testing vừa tạo bằng chứng về chất lượng, vừa giúp nhóm hiểu rõ hơn sản phẩm và những điều chưa được đặc tả.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, exploratory testing bổ sung cho cách thiết kế test dựa trên yêu cầu, phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro. Nó đặc biệt hữu ích khi yêu cầu chưa đầy đủ, chức năng mới, tích hợp phức tạp hoặc hành vi thực tế khó dự đoán hoàn toàn từ tài liệu. Để kết quả có thể xem xét và truy vết, tester cần có mục tiêu khám phá, ghi lại những gì đã học, các phép thử đã thực hiện, bằng chứng thu được và câu hỏi còn mở.

## 1. Exploratory testing là gì?

Exploratory testing là phương pháp kiểm thử trong đó tester chủ động khám phá hệ thống, đồng thời thiết kế và thực hiện các phép thử dựa trên thông tin thu được trong quá trình tương tác.

Một vòng khám phá thường có dạng:

1. Đặt câu hỏi hoặc giả thuyết về hành vi của sản phẩm.
2. Chọn thao tác và dữ liệu để kiểm tra giả thuyết.
3. Thực thi trên hệ thống hoặc môi trường phù hợp.
4. Quan sát kết quả và thu thập bằng chứng.
5. So sánh với yêu cầu, quy tắc nghiệp vụ, kỳ vọng hợp lý hoặc hành vi đã biết.
6. Ghi nhận điều đã học, rủi ro và điểm chưa rõ.
7. Chọn hướng khám phá tiếp theo.

Các bước này không phải một quy trình tuyến tính chỉ chạy một lần. Kết quả ở bước 4 có thể khiến tester quay lại đặt câu hỏi mới ngay lập tức.

### 1.1. Ba hoạt động diễn ra song song

<box border radius="lg" padding={3} gap={3}>
  <title size="lg">Vòng lặp khám phá</title>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} align="center">
    **HỌC HỎI**

    <text color="secondary" size="sm">Tìm hiểu sản phẩm, người dùng, dữ liệu, quy tắc và rủi ro</text>
  </box>
  <box align="center">
    <icon name="arrow-down-up" color="secondary" size="lg"/>
  </box>
  <box background="rgba(16,185,129,0.10)" radius="md" padding={3} align="center">
    **THIẾT KẾ TEST**

    <text color="secondary" size="sm">Đặt câu hỏi, chọn dữ liệu, thao tác và cách xác minh</text>
  </box>
  <box align="center">
    <icon name="arrow-down-up" color="secondary" size="lg"/>
  </box>
  <box background="rgba(245,158,11,0.10)" radius="md" padding={3} align="center">
    **THỰC THI**

    <text color="secondary" size="sm">Tương tác, quan sát, so sánh và thu thập bằng chứng</text>
  </box>
  <text color="secondary" size="sm" textAlign="center">Kết quả thực thi tạo thông tin mới cho vòng học hỏi và thiết kế tiếp theo.</text>
</box>

- **Học hỏi (learning):** hiểu mục tiêu, người dùng, thuật ngữ, quy trình, cấu trúc dữ liệu, tích hợp, giới hạn và hành vi thực tế.
- **Thiết kế test (test design):** quyết định điều gì cần kiểm tra, vì sao, bằng dữ liệu nào, qua thao tác nào và dựa vào đâu để đánh giá kết quả.
- **Thực thi (test execution):** tương tác với phần mềm, quan sát hành vi, xác minh kết quả và lưu bằng chứng.

Ba hoạt động không có ranh giới cứng. Khi một thao tác cho kết quả bất ngờ, tester vừa học được điều mới, vừa điều chỉnh thiết kế và thực hiện phép thử tiếp theo.

### 1.2. Ví dụ ngắn

Khi khám phá chức năng đổi địa chỉ giao hàng:

- Tester học được rằng đơn đã thanh toán vẫn cho phép đổi địa chỉ trước khi kho lấy hàng.
- Từ thông tin đó, tester thiết kế phép thử đổi địa chỉ ở trạng thái đã thanh toán nhưng chưa lấy hàng.
- Khi thực thi, hệ thống cập nhật địa chỉ trên màn hình nhưng vận đơn vẫn giữ địa chỉ cũ.
- Tester phát hiện một câu hỏi mới: địa chỉ cần được đồng bộ sang dịch vụ vận chuyển ở thời điểm nào?
- Phép thử tiếp theo tập trung vào sự kiện đồng bộ, retry và trạng thái của vận đơn.

Nếu tester chỉ làm theo một kịch bản đã viết trước mà không điều chỉnh khi phát hiện mâu thuẫn, vấn đề đồng bộ có thể bị bỏ qua.

## 2. Exploratory testing không phải kiểm thử tùy hứng

Exploratory testing thường bị hiểu nhầm là mở ứng dụng rồi thao tác ngẫu nhiên. Thực tế, một phiên khám phá tốt có mục tiêu, phạm vi, giả thuyết, chiến lược và ghi chép đủ để người khác hiểu tester đã làm gì.

| Cách làm | Đặc điểm | Hạn chế hoặc giá trị |
|---|---|---|
| Exploratory testing | Học, thiết kế và thực thi đồng thời; điều chỉnh theo bằng chứng | Linh hoạt và phát hiện vấn đề ngoài kịch bản dự kiến |
| Ad hoc testing | Thao tác ít kế hoạch, thường không có mục tiêu hoặc ghi chép rõ | Có thể phát hiện lỗi tình cờ nhưng khó lặp lại và đánh giá phạm vi |
| Scripted testing | Thực thi các bước và expected result đã định nghĩa trước | Lặp lại ổn định, phù hợp hồi quy và kiểm tra quy tắc đã biết |
| Random testing | Chọn đầu vào hoặc thao tác ngẫu nhiên theo cách tạo đã định nghĩa | Có thể mở rộng không gian đầu vào, nhưng cần oracle và seed để giải thích kết quả |

Exploratory testing có thể sử dụng test case, checklist, dữ liệu được chuẩn bị và công cụ tự động. Điểm phân biệt là tester vẫn chủ động học từ kết quả và điều chỉnh phép thử, thay vì chỉ thực hiện một chuỗi bước cố định.

### 2.1. Có cấu trúc nhưng không cứng nhắc

Một phiên khám phá có cấu trúc thường xác định:

- Mục tiêu hoặc câu hỏi cần trả lời.
- Phạm vi chức năng và môi trường.
- Rủi ro hoặc giả thuyết ưu tiên.
- Thời lượng hoặc giới hạn công việc.
- Dữ liệu và tài khoản cần dùng.
- Bằng chứng cần ghi nhận.
- Điều kiện dừng hoặc chuyển hướng.

Cấu trúc giúp kiểm soát phạm vi và giải thích kết quả. Tính linh hoạt cho phép tester thay đổi hướng khi có thông tin mới.

### 2.2. Khi nào nên chọn exploratory testing?

Exploratory testing đặc biệt hữu ích khi:

- Chức năng mới hoặc thay đổi lớn, tài liệu còn ít.
- Yêu cầu có chỗ mơ hồ hoặc nhiều cách hiểu.
- Có nhiều tương tác giữa dữ liệu, vai trò, trạng thái và hệ thống.
- Nhóm cần hiểu nhanh rủi ro trước khi viết bộ test hồi quy.
- Có lỗi khó tái hiện hoặc chỉ xuất hiện trong chuỗi thao tác thực tế.
- Cần đánh giá khả năng sử dụng, thông điệp lỗi và các luồng ít được dự đoán.
- Một tính năng có nhiều cấu hình mà kịch bản cố định chưa bao quát.

Exploratory testing không tự thay thế kiểm thử có thể lặp lại cho các quy tắc ổn định, kiểm thử hồi quy hoặc các yêu cầu cần bằng chứng tuân thủ theo tiêu chí định lượng.

## 3. Quan hệ giữa học hỏi, thiết kế và thực thi

Mối quan hệ giữa ba hoạt động là vòng phản hồi. Mỗi hoạt động cung cấp đầu vào cho hai hoạt động còn lại.

### 3.1. Học hỏi định hướng thiết kế

Tester cần hiểu đủ bối cảnh để chọn phép thử có ý nghĩa:

- Người dùng đang cố hoàn thành mục tiêu gì?
- Điều kiện nghiệp vụ nào chi phối hành vi?
- Dữ liệu nào có ý nghĩa đặc biệt?
- Trạng thái nào cho phép hoặc cấm thao tác?
- Thành phần nào cung cấp dữ liệu và thành phần nào là nguồn có thẩm quyền?
- Hành vi nào có thể gây thiệt hại nếu sai?
- Những giả định nào chưa được xác nhận?

Ví dụ, trước khi thử thanh toán, tester cần biết giao dịch có thể ở trạng thái PENDING, SUCCEEDED, FAILED hay EXPIRED; callback có thể đến muộn hay lặp; đơn hàng được xác nhận ở bước nào. Nếu chưa hiểu các trạng thái này, tester khó chọn phép thử có giá trị.

### 3.2. Thiết kế test tạo câu hỏi học hỏi mới

Một phép thử được thiết kế thường bộc lộ các thông tin còn thiếu. Ví dụ:

- Nếu khách hàng đổi số lượng sau khi áp dụng voucher, voucher có được tính lại không?
- Nếu phiên đăng nhập hết hạn trong lúc thanh toán, giao dịch đang chờ có tiếp tục không?
- Nếu hai nhân viên cùng sửa một hồ sơ, hệ thống giải quyết xung đột thế nào?
- Nếu dịch vụ kho trả kết quả chậm, đơn có giữ trạng thái chờ không?

Câu hỏi mới giúp xác định phần nào cần trao đổi với product owner, developer hoặc chuyên gia nghiệp vụ trước khi kết luận một hành vi là lỗi.

### 3.3. Thực thi kiểm chứng giả thuyết và cập nhật mô hình

Kết quả thực thi có thể:

- Xác nhận giả thuyết.
- Bác bỏ giả thuyết.
- Cho thấy giả thuyết chưa đủ điều kiện.
- Phát hiện hành vi khác giữa môi trường.
- Tạo thêm câu hỏi về trạng thái, dữ liệu hoặc tích hợp.

Tester cần cập nhật ghi chép và điều chỉnh các phép thử kế tiếp. Không nên giữ nguyên kế hoạch khi bằng chứng mới cho thấy nó dựa trên giả định sai.

### 3.4. Vòng lặp phản hồi

~~~mermaid
flowchart TD
    L["Học hỏi: hiểu sản phẩm và rủi ro"] --> Q["Đặt câu hỏi / giả thuyết"]
    Q --> D["Thiết kế phép thử và oracle"]
    D --> E["Thực thi trên môi trường"]
    E --> O["Quan sát và thu bằng chứng"]
    O --> A{"Điều đã biết có thay đổi?"}
    A -->|Có| U["Cập nhật hiểu biết, rủi ro và phạm vi"]
    A -->|Không| N["Ghi nhận kết quả và khoảng trống"]
    U --> Q
    N --> Q
    N --> R["Tổng hợp, báo cáo và quyết định tiếp theo"]
~~~

Sơ đồ nhấn mạnh rằng học hỏi không chỉ xảy ra ở đầu phiên. Nó tiếp tục trong suốt quá trình thực thi và cả khi phân tích kết quả.

## 4. Xây dựng mục tiêu và charter cho phiên khám phá

Một **test charter (định hướng phiên khám phá)** mô tả điều cần khám phá và lý do. Charter không phải danh sách bước chi tiết; nó đặt giới hạn và hướng tập trung để tester tự thiết kế các phép thử phù hợp.

### 4.1. Thành phần của charter

Một charter có thể gồm:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Muốn hiểu hoặc xác minh điều gì? |
| Phạm vi | Chức năng, luồng hoặc thành phần nào được kiểm tra? |
| Rủi ro | Điều gì có thể gây hậu quả lớn? |
| Góc nhìn | Kiểm tra với vai trò hoặc tình huống người dùng nào? |
| Dữ liệu | Cần tài khoản, bản ghi và trạng thái nào? |
| Điều kiện môi trường | Build, cấu hình, dependency và thiết bị nào? |
| Hướng khám phá | Các câu hỏi hoặc heuristic nên thử |
| Bằng chứng | Cần lưu log, ảnh, request, response hay dữ liệu nào? |
| Giới hạn | Thời lượng, phạm vi không kiểm tra và điều kiện dừng |

Charter nên đủ cụ thể để tránh lan man, nhưng đủ mở để tester phản ứng với điều vừa học.

### 4.2. Ví dụ charter

**Charter EX-CHK-01 — Khám phá thay đổi giỏ hàng trước thanh toán**

- Mục tiêu: tìm hiểu giỏ hàng và tổng tiền có nhất quán khi người dùng thay đổi sản phẩm, số lượng và voucher hay không.
- Phạm vi: trang giỏ hàng, API tính giá và bước tạo đơn.
- Rủi ro: tổng tiền sai, voucher áp dụng sai, tồn kho bị giữ không đúng.
- Góc nhìn: khách hàng đã đăng nhập, khách chưa đăng nhập và khách có voucher.
- Hướng khám phá: thêm/xóa sản phẩm, thay số lượng, tải lại trang, mở hai tab, thay đổi voucher, để phiên hết hạn.
- Bằng chứng: request/response, giá hiển thị, tổng tiền phía server, order record và inventory reservation.
- Giới hạn: một phiên có timebox 60 phút; không thực hiện giao dịch thật.

### 4.3. Charter không phải cam kết bao phủ toàn bộ

Một charter tập trung vào một mục tiêu và rủi ro. Nó không khẳng định toàn bộ chức năng đã được kiểm thử. Nếu phạm vi phát hiện rộng hơn dự kiến, hãy ghi phần mở rộng và lý do, hoặc tạo charter tiếp theo.

## 5. Chuẩn bị trước phiên khám phá

Chuẩn bị tốt giúp giảm thời gian xử lý vấn đề môi trường và tăng chất lượng bằng chứng.

### 5.1. Hiểu sản phẩm và phạm vi

Trước khi bắt đầu, xem xét:

- Mục tiêu nghiệp vụ và người dùng mục tiêu.
- Yêu cầu, tiêu chí chấp nhận và các quyết định đã có.
- Thay đổi gần đây và khu vực bị ảnh hưởng.
- Kiến trúc hoặc sơ đồ tích hợp liên quan.
- Lỗi cũ và các điểm từng có sự cố.
- Các giới hạn đã biết của môi trường test.

Không cần đọc mọi tài liệu của sản phẩm. Hãy tìm thông tin đủ để xác định giả thuyết và rủi ro trong charter.

### 5.2. Chuẩn bị môi trường và dữ liệu

Kiểm tra:

- Build hoặc phiên bản ứng dụng.
- Cấu hình và feature flag.
- Tài khoản, vai trò và tenant.
- Dữ liệu nền và trạng thái ban đầu.
- Dependency hoặc sandbox.
- Công cụ quan sát log, network, event và database theo quyền được cấp.
- Cách khôi phục dữ liệu sau phép thử.

Nếu dùng dữ liệu chia sẻ, cần tránh làm ảnh hưởng phiên của người khác. Với thao tác có tác dụng phụ như thanh toán, gửi email hoặc tạo vận đơn, ưu tiên sandbox hoặc dữ liệu thử nghiệm được kiểm soát.

### 5.3. Xác nhận điều kiện kiểm thử

Nếu môi trường không ổn định hoặc dependency không sẵn sàng, ghi rõ trước khi diễn giải kết quả. Một timeout do môi trường không nhất thiết là lỗi sản phẩm. Cần thu bằng chứng để phân biệt lỗi chức năng, lỗi cấu hình và lỗi hạ tầng.

## 6. Chọn heuristic và hướng khám phá

**Heuristic** là quy tắc gợi ý hoặc cách đặt câu hỏi giúp tester khám phá có định hướng. Heuristic không phải quy tắc nghiệp vụ và không tự tạo expected result. Nó giúp mở rộng góc nhìn khi tài liệu chưa bao phủ hết.

### 6.1. Khám phá theo luồng nghiệp vụ

Đi theo mục tiêu người dùng từ đầu đến cuối:

- Bắt đầu từ trạng thái ban đầu.
- Thực hiện luồng chính.
- Thay đổi dữ liệu giữa chừng.
- Thử quay lại hoặc đi tiếp từ trạng thái không điển hình.
- Kiểm tra kết quả cuối ở nguồn dữ liệu có thẩm quyền.

Cách này phù hợp với quy trình như đăng ký, đặt hàng, phê duyệt, hoàn tiền hoặc quản lý hồ sơ.

### 6.2. Khám phá theo dữ liệu

Đặt câu hỏi về các dạng dữ liệu:

- Rỗng, thiếu, null hoặc giá trị mặc định.
- Giá trị nhỏ nhất, lớn nhất và sát ngưỡng.
- Ký tự Unicode, dấu tiếng Việt, khoảng trắng và chuỗi rất dài.
- Dữ liệu trùng, không trùng hoặc tham chiếu không tồn tại.
- Dữ liệu cũ, dữ liệu hết hạn và dữ liệu thay đổi giữa các bước.
- Số thập phân, làm tròn, múi giờ và định dạng.

Có thể dùng phân lớp tương đương và BVA để tạo các nhóm dữ liệu có chủ đích, sau đó khám phá các tương tác chưa rõ.

### 6.3. Khám phá theo trạng thái

Xem xét:

- Trạng thái ban đầu và trạng thái cuối.
- Hành động được phép ở mỗi trạng thái.
- Hành động không được phép.
- Chuyển trạng thái lặp.
- Hủy, hoàn tác, hết hạn và khôi phục.
- Thao tác đồng thời hoặc sự kiện đến muộn.

Một câu hỏi hữu ích là: “Điều gì xảy ra nếu người dùng quay lại bước trước sau khi hệ thống đã ghi nhận bước hiện tại?”

### 6.4. Khám phá theo vai trò và quyền

Thử cùng một hành động với các vai trò khác nhau:

- Người sở hữu dữ liệu.
- Người cùng tenant nhưng không sở hữu.
- Người thuộc tenant khác.
- Người có quyền đọc nhưng không có quyền sửa.
- Người có quyền quản trị.
- Người bị khóa hoặc vừa bị thu hồi quyền.

Kiểm tra cả giao diện và API. Việc ẩn nút trên giao diện không chứng minh backend đã từ chối thao tác trái quyền.

### 6.5. Khám phá theo tích hợp

Tập trung vào ranh giới giữa các thành phần:

- Request sai hoặc thiếu trường.
- Timeout, retry và duplicate.
- Sự kiện đến muộn hoặc sai thứ tự.
- Dữ liệu không đồng bộ.
- Dependency ngừng hoạt động rồi phục hồi.
- Phản hồi thành công về kỹ thuật nhưng nghiệp vụ chưa hoàn tất.

Đây là hướng có giá trị với hệ thống phân tán hoặc quy trình nhiều dịch vụ.

### 6.6. Dùng tour để khám phá có hệ thống

Có thể dùng các “tour” như một cách tổ chức góc nhìn:

| Tour | Cách khám phá | Ví dụ câu hỏi |
|---|---|---|
| Tour theo chức năng | Đi qua từng nhóm chức năng | Mỗi nút và thao tác chính làm gì? |
| Tour theo dữ liệu | Theo một bản ghi từ lúc tạo đến khi bị xóa/lưu trữ | Dữ liệu thay đổi ở đâu và được giữ bao lâu? |
| Tour theo vai trò | Dùng các danh tính và quyền khác nhau | Ai xem, sửa, phê duyệt hoặc xuất được dữ liệu? |
| Tour theo lỗi | Cố tình tạo điều kiện thất bại | Hệ thống phục hồi ra sao khi dependency lỗi? |
| Tour theo thời gian | Thử hết hạn, chờ, retry và thao tác muộn | Kết quả thay đổi thế nào khi thời điểm thay đổi? |
| Tour theo giao diện | Khám phá điều hướng, hiển thị và khả năng truy cập | Người dùng có thể bị lạc, hiểu sai hoặc không hoàn tất thao tác ở đâu? |

Tour giúp tạo phạm vi khám phá, nhưng mỗi phiên vẫn cần charter và câu hỏi cụ thể.

## 7. Thiết kế phép thử trong khi khám phá

Khi đã có câu hỏi, tester chọn một phép thử nhỏ đủ để phân biệt các giả thuyết. Mỗi phép thử nên có mục tiêu và một kết quả có thể quan sát.

### 7.1. Từ câu hỏi đến phép thử

Ví dụ câu hỏi: “Voucher có được tính lại khi người dùng giảm số lượng sản phẩm không?”

- Giả thuyết H1: tổng tiền và voucher được tính lại theo số lượng mới.
- Giả thuyết H2: voucher giữ giá trị cũ cho đến khi tải lại trang.
- Dữ liệu: sản phẩm có giá đã biết, voucher có điều kiện số lượng/tổng tiền.
- Thao tác: áp dụng voucher, giảm số lượng, quan sát tổng tiền và gọi API tính giá.
- Oracle: công thức và điều kiện voucher đã được xác nhận.
- Bằng chứng: UI, API response, giá trị lưu và log tính giá.

Nếu kết quả không khớp giả thuyết nào, cần tìm hiểu thêm thay vì lập tức kết luận lỗi.

### 7.2. Thay đổi một yếu tố khi cần xác định nguyên nhân

Khi một phép thử cho kết quả bất ngờ, hãy giữ các yếu tố khác ổn định và thay đổi từng yếu tố để tìm nguyên nhân. Cách này giúp phân biệt:

- Lỗi do dữ liệu.
- Lỗi do trạng thái.
- Lỗi do vai trò.
- Lỗi do cấu hình.
- Lỗi do thứ tự thao tác.
- Lỗi do dependency.

Trong khám phá, đôi khi cần thay đổi nhiều yếu tố cùng lúc để thử một tương tác. Khi đó, ghi rõ tổ hợp và tạo phép thử tách biệt sau đó để xác định yếu tố gây ra hành vi.

### 7.3. Dùng phép thử nhỏ và quan sát được

Một thao tác nhỏ giúp kết quả dễ diễn giải. Nếu một chuỗi gồm 20 thao tác cho kết quả sai, việc tìm bước gây lỗi sẽ khó hơn. Hãy chia chuỗi thành các mốc và ghi trạng thái sau những bước quan trọng.

Điều này không có nghĩa mọi test phải chỉ có một thao tác. Các quy trình cần kiểm tra chuỗi dài vẫn phải giữ trình tự; chỉ cần có điểm quan sát và bằng chứng ở các bước then chốt.

## 8. Oracle trong exploratory testing

**Test oracle** là cơ sở để đánh giá kết quả quan sát có đúng hay không. Exploratory testing thường gặp tình huống yêu cầu chưa đầy đủ, vì vậy việc chọn oracle cần được thực hiện cẩn thận.

### 8.1. Nguồn oracle

Có thể dùng:

- Yêu cầu và tiêu chí chấp nhận đã được phê duyệt.
- Quy tắc nghiệp vụ và chính sách.
- Hợp đồng API hoặc event schema.
- Bất biến dữ liệu.
- Hành vi đã được xác nhận ở phiên bản trước.
- Hành vi tương tự ở chức năng liên quan.
- Quy chuẩn bảo mật, khả năng truy cập hoặc định dạng.
- Kỳ vọng người dùng được xác nhận bởi product owner hoặc chuyên gia miền.

Nguồn oracle cần có mức tin cậy rõ. Hành vi ở phiên bản cũ không tự động là đúng nếu quy tắc đã thay đổi.

### 8.2. Khi chưa có oracle rõ ràng

Nếu chưa biết kết quả đúng, tester có thể ghi:

- Điều đã quan sát.
- Giả thuyết về kết quả mong đợi.
- Nguồn thông tin đang thiếu.
- Tác động nếu hành vi hiện tại sai.
- Người hoặc vai trò cần xác nhận.

Không nên tự biến một sở thích cá nhân thành defect. Ví dụ, việc một màn hình hiển thị cảnh báo ở vị trí khác kỳ vọng của tester chỉ là vấn đề nếu có tiêu chí giao diện, khả năng sử dụng hoặc yêu cầu liên quan.

### 8.3. Oracle dựa trên bất biến

Một bất biến là điều kiện phải luôn đúng trong phạm vi xác định. Ví dụ:

- Tổng tiền đơn không âm.
- Một transaction reference không được ghi nhận thành hai giao dịch thành công.
- Người dùng không thể đọc dữ liệu ngoài tenant.
- Số lượng đã giữ không vượt tồn kho có thể giữ.
- Đơn đã hủy không được tiếp tục đi theo luồng giao hàng thông thường.

Bất biến hữu ích khi không biết trước mọi kết quả cụ thể nhưng vẫn có thể xác định các điều kiện không được vi phạm.

### 8.4. So sánh chéo và metamorphic oracle

Khi không có kết quả chuẩn dễ xác định, có thể dùng các quan hệ giữa nhiều lần chạy:

- Tính tổng giỏ hàng trước và sau khi tải lại phải nhất quán nếu dữ liệu không đổi.
- Tính cùng một truy vấn với thứ tự tham số khác nhau phải cho kết quả tương đương nếu API quy định thứ tự không ảnh hưởng.
- Gửi lại cùng idempotency key không tạo thêm tác dụng phụ.
- Thêm một sản phẩm có giá dương phải làm tổng trước giảm giá tăng tương ứng.

Đây là các quan hệ kiểm tra, không thay thế quy tắc nghiệp vụ. Cần xác nhận điều kiện áp dụng trước khi kết luận.

## 9. Ghi chép trong phiên khám phá

Ghi chép là phần thiết yếu để biến hoạt động linh hoạt thành công việc có thể review và tiếp tục. Nếu không ghi lại, tester khác khó biết đã thử gì, dữ liệu nào được dùng và vấn đề có thể tái hiện ra sao.

### 9.1. Những gì cần ghi

- Charter hoặc mục tiêu phiên.
- Thời gian, tester và môi trường.
- Build, cấu hình và feature flag.
- Tài khoản, vai trò, tenant và dữ liệu nền.
- Các câu hỏi hoặc giả thuyết.
- Thao tác theo thứ tự.
- Kết quả quan sát và expected result.
- Bằng chứng: ảnh, video, request, response, log, event hoặc ID bản ghi.
- Defect hoặc điểm đáng ngờ.
- Điều đã học và câu hỏi mới.
- Phạm vi chưa kiểm tra, bị blocked hoặc cần xác nhận.

Không nhất thiết ghi mọi lần click. Hãy ghi đủ để giải thích phép thử, tái hiện vấn đề và đánh giá mức độ khám phá.

### 9.2. Phân biệt sự kiện, diễn giải và giả thuyết

Ví dụ:

- **Sự kiện:** sau khi giảm số lượng từ 3 xuống 2, giao diện vẫn hiển thị tổng tiền cũ.
- **Diễn giải:** giao diện có thể chưa cập nhật trạng thái tính giá.
- **Giả thuyết:** API tính giá chưa được gọi lại sau thao tác giảm số lượng.
- **Bước xác minh:** kiểm tra network request và response sau khi giảm số lượng.

Tách bốn nội dung này giúp tránh báo cáo giả thuyết như một sự thật đã được chứng minh.

### 9.3. Mẫu ghi chép phiên

| Trường | Nội dung |
|---|---|
| Session ID | Mã phiên duy nhất |
| Charter ID | Mục tiêu khám phá |
| Tester | Người thực hiện |
| Date / Duration | Thời gian và timebox |
| Build / Environment | Phiên bản và môi trường |
| Data / Accounts | Dữ liệu và danh tính sử dụng |
| Question / Hypothesis | Câu hỏi hoặc giả thuyết |
| Actions | Các thao tác quan trọng |
| Observed result | Kết quả thực tế |
| Expected / Oracle | Cơ sở đánh giá |
| Evidence | Link hoặc ID bằng chứng |
| Findings | Defect, rủi ro hoặc điểm cần xác nhận |
| Learning | Điều mới được hiểu |
| Follow-up | Phép thử hoặc câu hỏi tiếp theo |

## 10. Session-based test management

**Session-based test management (SBTM)** là cách tổ chức exploratory testing theo các phiên có timebox, charter và ghi chép. SBTM giúp cân bằng giữa tính linh hoạt và khả năng quản lý tiến độ.

### 10.1. Cấu trúc một phiên

Một phiên có thể kéo dài 45–90 phút tùy phạm vi và độ phức tạp. Không có thời lượng bắt buộc cho mọi dự án.

- **Setup:** kiểm tra build, môi trường và dữ liệu.
- **Charter review:** xác nhận mục tiêu và rủi ro.
- **Exploration:** học, thiết kế và thực thi các phép thử.
- **Note taking:** ghi thao tác, bằng chứng và phát hiện.
- **Debrief:** tổng hợp điều đã học, coverage, vấn đề và bước tiếp theo.

### 10.2. Phân bổ thời gian minh họa

| Hoạt động | Thời lượng gợi ý trong phiên 60 phút |
|---|---:|
| Setup và xác nhận dữ liệu | 5 phút |
| Đọc charter và chọn hướng | 5 phút |
| Khám phá | 35 phút |
| Ghi nhận, tái hiện và thu bằng chứng | 10 phút |
| Debrief | 5 phút |

Đây là phân bổ tham khảo. Với lỗi phức tạp, phần tái hiện có thể cần nhiều thời gian hơn. Nếu phiên phải kéo dài, ghi rõ lý do và điều chỉnh phạm vi.

### 10.3. Debrief sau phiên

Sau mỗi phiên, trả lời:

- Mục tiêu charter đã được xử lý đến đâu?
- Điều gì đã được học?
- Các rủi ro nào đã được kiểm tra?
- Có defect nào cần báo cáo?
- Có giả thuyết nào bị bác bỏ?
- Còn câu hỏi hoặc dependency nào chưa giải quyết?
- Nên tiếp tục bằng phiên khám phá, test case cố định hay thay đổi yêu cầu?

Debrief không chỉ báo số lượng bug. Nó giúp nhóm quyết định bước tiếp theo dựa trên bằng chứng.

## 11. Quan hệ với các kỹ thuật test design có cấu trúc

Exploratory testing và kỹ thuật kiểm thử dựa trên đặc tả không loại trừ nhau. Kỹ thuật có cấu trúc giúp tạo điểm bắt đầu; khám phá giúp kiểm tra các giả định, tương tác và khoảng trống mà đặc tả chưa mô tả.

| Kỹ thuật | Cách dùng trong khám phá |
|---|---|
| Phân lớp tương đương | Chọn đại diện cho các lớp dữ liệu và thử xem hành vi có thực sự tương đương không |
| Boundary Value Analysis | Khám phá sát dưới, đúng tại và sát trên các ngưỡng |
| Decision table | Dùng các điều kiện và quy tắc để tìm tổ hợp chưa được làm rõ |
| State transition | Thử hành động hợp lệ, không hợp lệ, lặp, muộn và chuyển trạng thái bất thường |
| Pairwise / t-way | Chọn tổ hợp tham số có hệ thống khi không thể thử toàn bộ |
| Risk-based testing | Ưu tiên charter và phép thử theo hậu quả, khả năng và độ khó phát hiện |
| Data-flow testing | Theo dõi dữ liệu qua các bước, nơi tạo, biến đổi và sử dụng |
| Structural coverage | Dùng báo cáo node, branch hoặc condition để tìm khu vực mã chưa được đi qua |

### 11.1. Dùng kỹ thuật cấu trúc để đặt câu hỏi

Ví dụ, một bảng quyết định cho phép đổi địa chỉ dựa trên trạng thái đơn, trạng thái thanh toán và trạng thái lấy hàng. Exploratory testing có thể:

- Thử từng quy tắc đã biết.
- Tìm tổ hợp chưa được đặc tả.
- Kiểm tra hệ thống phản hồi khi dữ liệu trạng thái không nhất quán.
- Quan sát tác dụng phụ trên dịch vụ vận chuyển.
- Hỏi product owner về kết quả mong đợi khi hai điều kiện xung đột.

Kỹ thuật cấu trúc tạo phạm vi; khám phá kiểm tra giả định và làm rõ những điểm chưa biết.

### 11.2. Chuyển phát hiện thành test hồi quy

Khi exploratory testing phát hiện defect:

1. Tái hiện vấn đề bằng dữ liệu và bước cụ thể.
2. Xác định điều kiện tối thiểu để kích hoạt.
3. Ghi expected result từ yêu cầu hoặc quyết định được xác nhận.
4. Tạo test case ổn định để bảo vệ hành vi sau khi sửa.
5. Thêm test vào suite phù hợp và liên kết defect.
6. Giữ lại charter nếu còn rủi ro khám phá rộng hơn.

Không phải mọi thao tác trong phiên đều cần chuyển thành test hồi quy. Ưu tiên các phát hiện quan trọng, quy tắc ổn định và luồng có nguy cơ tái phát.

## 12. Phát hiện, tái hiện và báo cáo defect

Một quan sát bất thường chỉ trở thành defect có chất lượng khi có bằng chứng, điều kiện tái hiện và cơ sở đánh giá.

### 12.1. Phân biệt defect với câu hỏi

| Loại ghi nhận | Ý nghĩa | Hành động |
|---|---|---|
| Defect đã xác nhận | Hành vi vi phạm yêu cầu hoặc quy tắc đã biết | Tạo bug với bằng chứng |
| Suspicion | Có dấu hiệu bất thường nhưng chưa đủ bằng chứng | Thiết kế phép thử xác minh |
| Question | Hành vi hoặc quy tắc chưa được xác định | Hỏi người có thẩm quyền |
| Improvement idea | Đề xuất cải thiện trải nghiệm hoặc khả năng sử dụng | Ghi riêng để đánh giá |
| Environment issue | Lỗi do môi trường hoặc dependency | Xác minh và chuyển đúng nhóm phụ trách |

### 12.2. Nội dung bug report

- Tiêu đề mô tả kết quả sai.
- Môi trường, build và cấu hình.
- Tiền điều kiện và dữ liệu.
- Các bước tái hiện tối thiểu.
- Expected result và nguồn oracle.
- Actual result.
- Tần suất tái hiện.
- Mức độ ảnh hưởng và phạm vi dữ liệu.
- Ảnh, video, request/response, log và correlation ID.
- Session ID và Charter ID liên quan.

### 12.3. Giảm bước để tái hiện

Khi phát hiện lỗi trong một chuỗi dài:

1. Giữ lại dữ liệu và trạng thái có liên quan.
2. Bỏ các thao tác không cần thiết.
3. Thử tái hiện từ trạng thái gần lỗi hơn.
4. Thay đổi từng yếu tố để tìm điều kiện kích hoạt.
5. Xác nhận vấn đề vẫn xảy ra với chuỗi tối thiểu.
6. Ghi lại các điều kiện cần thiết và điều kiện chỉ tình cờ có mặt.

Một bug report với các bước ngắn, dữ liệu xác định và bằng chứng rõ giúp developer điều tra nhanh hơn.

## 13. Ví dụ xuyên suốt: khám phá quy trình thanh toán đơn hàng

Giả sử sản phẩm có quy trình:

1. Khách hàng tạo giỏ hàng.
2. Hệ thống tính tổng tiền và áp dụng voucher.
3. Khách hàng chọn phương thức thanh toán.
4. Payment service tạo giao dịch.
5. Provider gửi callback.
6. Order service cập nhật trạng thái.
7. Notification service gửi thông báo.

### 13.1. Mục tiêu và rủi ro

Mục tiêu khám phá là hiểu liệu tổng tiền, giao dịch và trạng thái đơn có nhất quán khi người dùng thay đổi dữ liệu hoặc provider phản hồi bất thường không.

Rủi ro chính:

- Thu sai tiền.
- Áp dụng voucher sai điều kiện.
- Ghi nhận thanh toán hai lần.
- Đơn được xác nhận khi giao dịch chưa thành công.
- Callback đến muộn làm ghi đè trạng thái mới.
- Thông báo không phản ánh trạng thái thật.
- Tồn kho bị giữ hoặc giải phóng sai.

### 13.2. Charter

**EX-PAY-01 — Khám phá tính nhất quán của thanh toán**

- Phạm vi: giỏ hàng, tạo payment intent, callback và trạng thái đơn.
- Góc nhìn: khách hàng có voucher, khách hàng không có voucher và tài khoản bị khóa.
- Dữ liệu: đơn có tổng tiền xác định, voucher có ngưỡng, các phương thức thanh toán được hỗ trợ.
- Dependency: payment provider sandbox và notification test sink.
- Hướng khám phá: sửa giỏ trước/sau khi tạo giao dịch; gửi callback thành công, thất bại, lặp và muộn; tải lại trang; mở hai phiên.
- Oracle: quy tắc tính tiền, hợp đồng payment và mô hình trạng thái đơn.
- Bằng chứng: orderId, paymentId, eventId, request/response, ledger và notification record.

### 13.3. Chuỗi khám phá mẫu

| Lượt | Câu hỏi | Phép thử | Điều học được hoặc hướng tiếp theo |
|---|---|---|---|
| 1 | Tổng tiền có cập nhật sau khi đổi số lượng? | Tạo giỏ, áp voucher, giảm số lượng | Kiểm tra lại điều kiện voucher và API tính giá |
| 2 | Payment intent có dùng tổng tiền mới? | Tạo intent sau khi thay đổi giỏ | Đối chiếu amount trong intent với order total |
| 3 | Callback lặp có ghi nhận hai lần? | Gửi cùng eventId hai lần | Kiểm tra idempotency và tác dụng phụ |
| 4 | Callback thất bại đến sau callback thành công? | Gửi success rồi gửi failure muộn | Kiểm tra quy tắc trạng thái cuối |
| 5 | Đơn bị hủy trong lúc thanh toán chờ? | Tạo giao dịch pending rồi hủy đơn | Xác minh xử lý giao dịch đến muộn |
| 6 | Thông báo có khớp trạng thái? | Theo dõi event và notification sink | Kiểm tra nội dung, đối tượng và thời điểm gửi |

Mỗi lượt có thể tạo thêm câu hỏi. Ví dụ, nếu callback lặp không tạo payment record trùng nhưng gửi hai email, phạm vi khám phá tiếp theo chuyển sang deduplication của notification service.

### 13.4. Ghi nhận một phát hiện mẫu

**Quan sát:** sau khi provider gửi cùng callback thành công hai lần, order vẫn ở CONFIRMED nhưng notification sink ghi nhận hai thông báo xác nhận.

**Giả thuyết:** Payment service đã xử lý idempotent, nhưng Notification service chưa deduplicate theo event ID hoặc order event.

**Phép thử xác minh:**

- Lưu event ID và correlation ID.
- Gửi lại cùng callback.
- Đếm event OrderConfirmed được phát.
- Kiểm tra notification record theo event ID và order ID.
- Lặp lại với callback có event ID khác nhưng cùng transaction reference theo hợp đồng.

**Expected result cần xác nhận:** một thông báo xác nhận cho một sự kiện nghiệp vụ duy nhất, theo chính sách thông báo đã được phê duyệt.

Nếu chính sách cho phép nhiều thông báo ở các kênh khác nhau, cần phân biệt số thông báo theo kênh với thông báo trùng. Không kết luận defect chỉ từ số lượng tổng.

### 13.5. Chuyển phát hiện thành test cố định

Sau khi quy tắc deduplication được xác nhận, tạo test hồi quy:

- Tiền điều kiện: đơn ở PENDING_PAYMENT, payment intent hợp lệ.
- Hành động: gửi callback thành công với event ID cố định hai lần.
- Expected: một giao dịch thành công, đơn CONFIRMED, một sự kiện xác nhận theo hợp đồng và không có thông báo trùng.
- Bằng chứng: payment ledger, order state, event log và notification record.

Phiên khám phá tìm ra rủi ro; test cố định bảo vệ quy tắc đã được làm rõ.

## 14. Làm việc theo cặp và theo nhóm

Exploratory testing có thể được thực hiện bởi một tester hoặc nhiều người cùng khám phá.

### 14.1. Pair testing

Trong pair testing:

- Một người điều khiển ứng dụng hoặc công cụ.
- Người còn lại quan sát, đặt câu hỏi, ghi nhận và đề xuất hướng thử.
- Hai người luân phiên vai trò.
- Cùng thống nhất oracle và bằng chứng trước khi báo defect.

Cách làm này hữu ích khi sản phẩm phức tạp hoặc cần kết hợp kiến thức nghiệp vụ và kỹ thuật. Cần tránh để một người chỉ thao tác còn người kia không tham gia suy luận.

### 14.2. Mob testing

Mob testing có nhiều người cùng khám phá một mục tiêu, thường có một người điều khiển tại một thời điểm. Nhóm có thể gồm tester, developer, product owner và chuyên gia nghiệp vụ.

Lợi ích:

- Làm rõ quy tắc ngay trong phiên.
- Kết hợp nhiều góc nhìn.
- Tìm được các giả định không thống nhất.
- Chia sẻ cách tái hiện và quan sát lỗi.

Cần có người điều phối, mục tiêu và ghi chép chung để tránh thảo luận lan man.

### 14.3. Chia charter theo rủi ro

Nếu nhiều tester cùng làm, chia charter theo rủi ro hoặc góc nhìn, ví dụ:

- Một người khám phá quyền và tenant.
- Một người khám phá dữ liệu và giá trị biên.
- Một người khám phá callback, retry và đồng bộ.
- Một người khám phá khả năng sử dụng và thông điệp lỗi.

Các charter cần tránh xung đột dữ liệu hoặc thao tác cùng một tài khoản nếu môi trường không hỗ trợ chạy song song.

## 15. Đo lường và đánh giá chất lượng phiên khám phá

Exploratory testing khó đánh giá chỉ bằng số lượng test case hoặc số bug tìm được. Cần xem cả phạm vi, chất lượng bằng chứng và thông tin mới mà phiên tạo ra.

### 15.1. Các chỉ số hữu ích

- Số charter đã hoàn thành hoặc còn một phần.
- Rủi ro đã khám phá và mức độ còn lại.
- Các quy tắc hoặc giả định được xác nhận.
- Defect đã xác nhận và mức độ nghiêm trọng.
- Các câu hỏi nghiệp vụ còn mở.
- Tỷ lệ phát hiện có thể tái hiện.
- Thời gian từ phát hiện đến khi có bằng chứng đủ.
- Các khu vực chưa được khám phá và lý do.
- Test hồi quy được tạo từ phát hiện quan trọng.

Không nên dùng số lượng bug làm chỉ tiêu duy nhất. Một phiên tìm ít bug nhưng làm rõ rủi ro lớn, xác nhận oracle và phát hiện khoảng trống yêu cầu vẫn có thể tạo giá trị cao.

### 15.2. Đánh giá chất lượng ghi chép

Một phiên có ghi chép tốt cho phép người khác:

- Hiểu mục tiêu.
- Biết build, môi trường và dữ liệu.
- Xem tester đã làm gì.
- Phân biệt quan sát với giả thuyết.
- Tái hiện defect.
- Hiểu điều đã học và bước tiếp theo.

Nếu ghi chép chỉ có “đã test thanh toán, không thấy lỗi”, nhóm không thể đánh giá phạm vi hoặc mức độ tin cậy.

### 15.3. Coverage của exploratory testing

Không có một tỷ lệ duy nhất đại diện cho mọi phiên khám phá. Có thể theo dõi coverage theo:

- Chức năng và luồng nghiệp vụ.
- Vai trò và phạm vi quyền.
- Trạng thái và chuyển trạng thái.
- Lớp dữ liệu và giá trị biên.
- Tích hợp và dependency.
- Rủi ro và giả thuyết.
- Node/branch hoặc các chỉ số cấu trúc khi có mục tiêu tương ứng.

Cần ghi rõ định nghĩa của từng phạm vi. Không cộng các số liệu khác bản chất thành một tỷ lệ coverage tổng thiếu ý nghĩa.

## 16. Giới hạn và rủi ro của exploratory testing

Exploratory testing có giá trị nhưng không tự giải quyết mọi vấn đề.

### 16.1. Phụ thuộc kỹ năng và hiểu biết của tester

Hai tester có thể khám phá các hướng khác nhau dựa trên kinh nghiệm. Điều này tạo góc nhìn đa dạng nhưng cũng khiến kết quả khó so sánh nếu không có charter và ghi chép.

Cách giảm rủi ro:

- Chia sẻ hiểu biết nghiệp vụ.
- Dùng charter và heuristic.
- Ghi các giả định.
- Pair hoặc review chéo.
- Tạo test hồi quy cho quy tắc quan trọng đã xác nhận.

### 16.2. Khó lặp lại nếu dữ liệu không được ghi

Một lỗi có thể phụ thuộc vào trạng thái, thời gian hoặc thứ tự thao tác. Nếu không lưu dữ liệu và bằng chứng, tester có thể không tái hiện được.

Cần ghi:

- ID đối tượng và tài khoản.
- Timestamp và timezone.
- Request/response.
- Event ID và correlation ID.
- Cấu hình và feature flag.
- Các bước và trạng thái trước/sau.

### 16.3. Có thể bỏ sót yêu cầu kiểm tra bắt buộc

Khám phá linh hoạt không bảo đảm mọi tiêu chí chấp nhận đều được kiểm tra. Các yêu cầu bắt buộc, quy tắc pháp lý hoặc điều kiện release cần có test được truy vết và xác nhận riêng.

### 16.4. Khó tạo expected result khi yêu cầu mơ hồ

Khi oracle chưa rõ, tester có thể ghi nhận câu hỏi và rủi ro, nhưng không nên tự kết luận hành vi là đúng hoặc sai. Cần có quyết định từ người có thẩm quyền.

### 16.5. Chi phí và thời gian có thể khó dự đoán

Một phát hiện mới có thể mở rộng phạm vi. Timebox và charter giúp kiểm soát phiên, còn debrief giúp quyết định có cần phiên tiếp theo hay không.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Bắt đầu mà không có mục tiêu | Thao tác lan man, khó đánh giá kết quả | Viết charter hoặc câu hỏi khám phá |
| Coi exploratory testing là random clicking | Không có chiến lược hoặc bằng chứng | Dùng heuristic, rủi ro và ghi chép |
| Chỉ học ở đầu phiên | Bỏ qua thông tin mới từ thực thi | Cập nhật giả thuyết sau mỗi phát hiện |
| Giữ kế hoạch dù bằng chứng đã thay đổi | Tiếp tục test trên giả định sai | Điều chỉnh hướng khám phá có ghi lý do |
| Không xác định oracle | Nhầm sở thích với defect | Dùng yêu cầu, bất biến hoặc xác nhận nghiệp vụ |
| Chỉ ghi số lượng bug | Bỏ qua giá trị học hỏi và rủi ro còn lại | Debrief theo mục tiêu, bằng chứng và câu hỏi |
| Không lưu dữ liệu và môi trường | Khó tái hiện | Ghi build, config, account, IDs và logs |
| Gộp quan sát với giả thuyết | Báo cáo kết luận thiếu căn cứ | Tách fact, interpretation và hypothesis |
| Không chuyển phát hiện quan trọng thành hồi quy | Lỗi có thể tái phát | Tạo test cố định sau khi quy tắc được xác nhận |
| Dùng exploratory testing thay mọi test scripted | Khó bảo đảm yêu cầu bắt buộc được kiểm tra | Kết hợp khám phá với test có truy vết |
| Chạy song song trên dữ liệu dùng chung | Kết quả nhiễu hoặc ảnh hưởng lẫn nhau | Cô lập tài khoản và dữ liệu |
| Không tổng kết phiên | Nhóm không biết điều gì đã học | Debrief và xác định follow-up |

## 18. Mẫu hồ sơ exploratory testing

Có thể sử dụng các mẫu sau để chuẩn hóa cách ghi nhận.

### 18.1. Test charter

| Trường | Nội dung |
|---|---|
| Charter ID / Title | Mã và tên mục tiêu |
| Product / Feature | Sản phẩm hoặc chức năng |
| Mission | Điều cần học hoặc xác minh |
| Risks | Rủi ro ưu tiên |
| Scope | Khu vực trong phạm vi |
| Out of scope | Khu vực không kiểm tra |
| Personas / Roles | Vai trò và góc nhìn |
| Data | Dữ liệu và trạng thái cần chuẩn bị |
| Environment | Build, cấu hình, dependency |
| Heuristics | Các hướng khám phá |
| Oracle | Nguồn đánh giá kết quả |
| Timebox | Thời lượng dự kiến |
| Evidence | Bằng chứng cần thu |

### 18.2. Session report

| Trường | Nội dung |
|---|---|
| Session ID | Mã phiên |
| Charter ID | Charter được thực hiện |
| Tester / Pair | Người tham gia |
| Start / End | Thời điểm |
| Build / Environment | Phiên bản và môi trường |
| Work completed | Các hướng đã khám phá |
| Findings | Defect và điểm đáng ngờ |
| Learning | Thông tin mới |
| Coverage notes | Khu vực đã và chưa khám phá |
| Blockers | Dependency hoặc điều kiện cản trở |
| Open questions | Câu hỏi chưa có kết luận |
| Follow-up | Phiên hoặc test tiếp theo |

### 18.3. Exploration note

~~~text
Session: EX-PAY-01-S02
Charter: EX-PAY-01
Build: test-build-245
Environment: payment-sandbox

Question:
Callback success được gửi lặp có tạo notification trùng không?

Setup:
ORDER-1001 ở PENDING_PAYMENT
PAYMENT-1001 ở trạng thái chờ
Event ID: EVT-9001

Actions:
1. Gửi callback success EVT-9001.
2. Chờ order chuyển CONFIRMED.
3. Gửi lại cùng callback EVT-9001.
4. Kiểm tra payment ledger, event log và notification sink.

Observed:
Order chỉ có một trạng thái CONFIRMED.
Notification sink có hai record xác nhận.

Interpretation:
Có khả năng notification consumer xử lý trùng sự kiện.

Next:
Kiểm tra event ID tại consumer và xác minh chính sách deduplication.
~~~

### 18.4. Kết nối với test case cố định

| Finding ID | Rule / Requirement | Test Case ID | Regression suite |
|---|---|---|---|
| FIND-PAY-01 | Một callback không tạo giao dịch trùng | TC-PAY-IDEMP-01 | Payment integration |
| FIND-PAY-02 | Thông báo không bị gửi trùng theo chính sách | TC-NOTI-DEDUP-02 | Notification integration |
| FIND-ORD-03 | Đơn hết hạn không được xác nhận bởi callback muộn | TC-ORD-LATE-03 | Order lifecycle |

Các ID là ví dụ. Dự án cần dùng quy ước định danh đã thống nhất.

## 19. Checklist trước, trong và sau phiên

**Trước phiên**
- Charter có mục tiêu và rủi ro rõ chưa?
- Build, môi trường và dependency đã sẵn sàng chưa?
- Tài khoản, vai trò và dữ liệu có đúng trạng thái không?
- Có oracle hoặc nguồn cần xác nhận không?
- Có cách thu thập bằng chứng và khôi phục dữ liệu không?

**Trong phiên**
- Mỗi phép thử có câu hỏi hoặc giả thuyết không?
- Có ghi thao tác và kết quả quan trọng không?
- Quan sát, diễn giải và giả thuyết có được tách riêng không?
- Khi phát hiện thông tin mới, hướng khám phá có được điều chỉnh không?
- Có lưu ID, timestamp, request, response và log cần thiết không?
- Có kiểm tra tác dụng phụ và trạng thái dữ liệu không?

**Sau phiên**
- Mục tiêu charter đã được xử lý đến đâu?
- Điều gì đã được học và điều gì còn chưa rõ?
- Defect có thể tái hiện với bước và dữ liệu tối thiểu không?
- Oracle và expected result có đủ căn cứ không?
- Rủi ro còn lại đã được ghi chưa?
- Phát hiện nào cần chuyển thành test hồi quy?
- Có cần charter hoặc quyết định nghiệp vụ tiếp theo không?

## 20. Kết luận

Exploratory testing là cách kiểm thử trong đó học hỏi, thiết kế test và thực thi diễn ra đồng thời. Tester tìm hiểu sản phẩm và rủi ro, đặt câu hỏi, chọn phép thử, quan sát kết quả rồi cập nhật hiểu biết và hướng khám phá. Cách làm này đặc biệt hữu ích khi yêu cầu chưa đầy đủ, hệ thống có nhiều tương tác hoặc hành vi thực tế khó dự đoán hoàn toàn từ kịch bản cố định.

Để exploratory testing tạo ra kết quả có thể đánh giá, cần có charter, oracle, dữ liệu và môi trường xác định, ghi chép rõ ràng và debrief sau phiên. Các kỹ thuật như phân lớp tương đương, BVA, decision table, state transition, pairwise và risk-based testing giúp định hướng khám phá; các phát hiện quan trọng cần được tái hiện, xác nhận quy tắc và chuyển thành test hồi quy phù hợp. Khi vòng học hỏi–thiết kế–thực thi được duy trì bằng bằng chứng và truy vết, nhóm vừa phát hiện vấn đề vừa nâng cao hiểu biết về sản phẩm và chất lượng của chiến lược kiểm thử.
