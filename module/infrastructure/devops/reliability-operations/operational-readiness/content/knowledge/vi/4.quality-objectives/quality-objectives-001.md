# Chọn hành trình người dùng và chức năng cần được bảo vệ

Khi chuẩn bị đưa một dịch vụ vào production, nhóm thường bắt đầu từ danh sách API, microservice, database và workload. Danh sách đó cần thiết để hiểu kiến trúc, nhưng chưa trả lời được câu hỏi quan trọng nhất của Operational Readiness Review (ORR): **nếu một phần dịch vụ ngừng hoạt động hoặc trả về kết quả sai, người dùng sẽ không thể hoàn thành việc gì?** Muốn đặt mục tiêu chất lượng đúng, nhóm phải bắt đầu từ hành trình người dùng và chức năng mà hành trình đó cần.

Một dịch vụ có thể chứa hàng chục endpoint, nhưng chỉ một vài hành trình tạo ra kết quả nghiệp vụ cốt lõi. Ngược lại, một hành trình có thể đi qua nhiều dịch vụ và phụ thuộc bên ngoài. Vì vậy, việc chọn hành trình cần được thực hiện theo góc nhìn đầu cuối: người dùng bắt đầu từ đâu, muốn đạt kết quả gì, cần những bước nào, lỗi ở đâu làm mất kết quả và tổ chức cần bảo vệ điều gì.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hành trình và chức năng trọng yếu là cơ sở để xác định mục tiêu chất lượng, SLI/SLO, cảnh báo, runbook, năng lực và kịch bản ứng phó. Mục tiêu là bảo vệ kết quả mà người dùng và hoạt động kinh doanh phụ thuộc vào, đồng thời giúp nhóm vận hành biết phải phát hiện và xử lý điều gì trước.

## 1. Phân biệt hành trình người dùng, chức năng và thành phần kỹ thuật

Ba khái niệm này có liên quan nhưng phục vụ những câu hỏi khác nhau:

- **Hành trình người dùng (user journey):** chuỗi bước mà một người dùng hoặc hệ thống bên ngoài thực hiện để đạt một kết quả cụ thể. Ví dụ: đăng nhập, chọn sản phẩm, thanh toán và nhận xác nhận đơn hàng.
- **Chức năng (function/capability):** khả năng nghiệp vụ mà dịch vụ cung cấp tại một hoặc nhiều bước của hành trình. Ví dụ: xác thực danh tính, giữ tồn kho, tính phí, tạo đơn và thu tiền.
- **Thành phần kỹ thuật (component):** phần triển khai thực hiện hoặc hỗ trợ chức năng, như API, worker, database, queue, cache, gateway hoặc nhà cung cấp thanh toán.

Một chức năng có thể được triển khai qua nhiều thành phần; một thành phần cũng có thể hỗ trợ nhiều chức năng. Do đó, không thể mặc định một service hoặc một endpoint tương đương với một hành trình hay một mục tiêu chất lượng.

Ví dụ, người mua nhấn nút “Đặt hàng”. Yêu cầu đi qua API gateway, Order API, database, queue và worker thanh toán. Người dùng quan tâm đơn hàng có được tạo chính xác và thanh toán đúng trạng thái hay không. Việc từng endpoint trả HTTP 200 chưa chứng minh hành trình hoàn tất: worker có thể chưa xử lý sự kiện, thanh toán có thể bị ghi nhận hai lần hoặc email xác nhận có thể đến muộn.

Hãy bắt đầu bằng kết quả người dùng mong đợi, sau đó mới truy ngược đến chức năng và thành phần cần bảo vệ.

## 2. Xác định người dùng và kết quả họ cần đạt

Một hành trình chỉ có ý nghĩa khi biết ai đang thực hiện và kết quả nào được xem là thành công. Người dùng không nhất thiết là con người tương tác qua giao diện. Họ có thể là:

- Khách hàng sử dụng website hoặc ứng dụng di động.
- Nhân viên vận hành hoặc nhân viên hỗ trợ xử lý yêu cầu.
- Đối tác gọi API hoặc gửi sự kiện đến hệ thống.
- Một hệ thống nội bộ khởi chạy tác vụ theo lịch hoặc theo sự kiện.
- Quản trị viên thực hiện thao tác có ảnh hưởng đến cấu hình hoặc dữ liệu production.

Với từng nhóm, hãy trả lời:

1. Họ muốn hoàn thành công việc gì?
2. Điều kiện nào cho biết công việc đã thành công?
3. Họ có thể chờ bao lâu trước khi trải nghiệm bị xem là lỗi?
4. Nếu thao tác thất bại, họ có thể thử lại an toàn không?
5. Kết quả sai hoặc mất dữ liệu gây hậu quả gì?
6. Có phương án thay thế hoặc quy trình thủ công nào không?

Viết mục tiêu theo ngôn ngữ nghiệp vụ. “POST /orders trả 201” là mô tả kỹ thuật; “khách hàng tạo được một đơn hàng hợp lệ và nhận được mã đơn duy nhất” mô tả kết quả. Mô tả thứ hai giúp nhận diện cả lỗi ứng dụng, dữ liệu, xử lý bất đồng bộ và tích hợp thanh toán.

### Mẫu mô tả hành trình

| Trường | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tên hành trình | Người dùng đang cố hoàn thành việc gì? | Đặt hàng và thanh toán |
| Người dùng/actor | Ai khởi tạo và ai nhận kết quả? | Khách hàng đã đăng nhập |
| Điểm bắt đầu | Sự kiện nào bắt đầu hành trình? | Người dùng xác nhận giỏ hàng |
| Kết quả mong đợi | Trạng thái cuối cùng nào được coi là thành công? | Đơn hợp lệ được tạo và trạng thái thanh toán rõ ràng |
| Các bước chính | Những hành động nào cần xảy ra? | Kiểm tra giá, giữ hàng, tạo đơn, thanh toán, xác nhận |
| Thời hạn kỳ vọng | Khi nào kết quả phải xuất hiện? | Xác nhận đơn trong thời gian người dùng chấp nhận |
| Hậu quả khi lỗi | Người dùng hoặc doanh nghiệp chịu ảnh hưởng gì? | Mất đơn, thu tiền sai, đặt trùng hoặc không thể giao hàng |
| Phương án suy giảm | Có cách tiếp tục hoặc phục hồi an toàn không? | Giữ trạng thái chờ thanh toán và cho phép tra cứu |

Không cần mô tả mọi thao tác giao diện. Tập trung vào các bước làm thay đổi trạng thái nghiệp vụ, dữ liệu hoặc quyết định của người dùng.

## 3. Lập danh sách hành trình và chọn hành trình trọng yếu

Hãy thu thập hành trình từ nhiều nguồn để tránh chỉ nhìn vào những gì nhóm phát triển nhớ được:

- Mục tiêu sản phẩm, quy trình nghiệp vụ và yêu cầu khách hàng.
- Phân tích sử dụng, sự kiện analytics, funnel và tỷ lệ bỏ dở.
- Ticket hỗ trợ, khiếu nại, sự cố production và phản hồi người dùng.
- API contract, luồng tích hợp, event catalog và sơ đồ kiến trúc.
- Yêu cầu hợp đồng, pháp lý, bảo mật và cam kết với đối tác.
- Kinh nghiệm của nhóm vận hành, hỗ trợ khách hàng và nhóm xử lý dữ liệu.

Tạo danh sách các hành trình từ đầu đến cuối, sau đó nhóm các biến thể có cùng kết quả nghiệp vụ. Ví dụ, thanh toán bằng thẻ và ví điện tử có thể là hai nhánh của hành trình “hoàn tất thanh toán”, nhưng cần tách riêng nếu có phụ thuộc, rủi ro hoặc cách phục hồi khác nhau.

### Tiêu chí xác định mức độ quan trọng

Không nên chỉ chọn hành trình có lượng truy cập cao nhất. Một hành trình ít được sử dụng vẫn có thể rất quan trọng nếu liên quan đến dữ liệu nhạy cảm, quyền truy cập quản trị, thanh toán, hoàn tiền hoặc phục hồi sau thảm họa.

Đánh giá mỗi hành trình theo các chiều sau:

| Tiêu chí | Câu hỏi gợi ý | Dấu hiệu cần ưu tiên |
|---|---|---|
| Giá trị nghiệp vụ | Hành trình đóng góp vào mục tiêu hoặc cam kết nào? | Tạo doanh thu, hoàn thành giao dịch, duy trì hoạt động cốt lõi |
| Tần suất sử dụng | Bao nhiêu người hoặc giao dịch phụ thuộc vào nó? | Lưu lượng cao hoặc nhiều nhóm người dùng cùng phụ thuộc |
| Mức độ ảnh hưởng | Điều gì xảy ra nếu hành trình không dùng được hoặc trả kết quả sai? | Mất tiền, mất dữ liệu, ngừng hoạt động, ảnh hưởng khách hàng lớn |
| Độ nhạy thời gian | Chậm bao lâu thì kết quả không còn hữu ích? | Giao dịch tương tác, xử lý theo hạn hoặc tác vụ thời gian thực |
| Khả năng phục hồi | Người dùng có thể thử lại hoặc hoàn tất sau đó không? | Khó khôi phục, thao tác không thể đảo ngược hoặc cần can thiệp thủ công |
| Rủi ro bảo mật và tuân thủ | Hành trình xử lý danh tính, quyền, dữ liệu nhạy cảm hay nghĩa vụ pháp lý nào? | Truy cập trái phép, lộ dữ liệu, giao dịch không hợp lệ |
| Phụ thuộc | Hành trình có đi qua nhiều nhóm hoặc nhà cung cấp không? | Nhiều điểm lỗi, khó điều phối hoặc phụ thuộc chưa có owner |

Có thể dùng thang mức thấp/trung bình/cao để thảo luận và xếp thứ tự. Nếu tổ chức sử dụng điểm số, cần ghi rõ thang đo, trọng số và lý do; không để tổng điểm che khuất một hậu quả nghiêm trọng. Một hành trình có rủi ro mất dữ liệu hoặc truy cập trái phép phải được xem xét ngay cả khi tần suất thấp.

### Phân loại hành trình

Một cách phân loại thực dụng:

- **Cốt lõi:** trực tiếp tạo ra kết quả nghiệp vụ chính, chẳng hạn tạo đơn, thanh toán, xác nhận giao dịch hoặc xử lý yêu cầu thiết yếu.
- **Quan trọng hỗ trợ:** giúp người dùng hoàn tất hoặc theo dõi hành trình cốt lõi, chẳng hạn đăng nhập, tra cứu trạng thái, nhận thông báo hoặc hỗ trợ khách hàng.
- **Bổ trợ:** nâng cao trải nghiệm nhưng có thể tạm thời suy giảm mà không làm mất kết quả chính, chẳng hạn gợi ý sản phẩm hoặc báo cáo tùy chọn.
- **Quản trị và phục hồi:** không phải hành trình khách hàng thường xuyên nhưng cần thiết để bảo vệ dịch vụ, chẳng hạn cấp quyền, hoàn tiền, đối soát, backup và khôi phục.

Phân loại này không phải quy tắc cứng. Một chức năng “bổ trợ” có thể trở thành quan trọng trong một bối cảnh cụ thể, ví dụ tra cứu trạng thái giao dịch là cần thiết khi hệ thống đang gặp sự cố thanh toán.

## 4. Vẽ hành trình đầu cuối và xác định điểm không thể thất bại

Sau khi chọn hành trình, hãy mô tả các bước theo thứ tự thời gian. Với mỗi bước, ghi actor, hành động, kết quả, trạng thái dữ liệu, phụ thuộc và cách phát hiện lỗi.

Ví dụ hành trình đặt hàng:

~~~mermaid
flowchart TD
    A["Khách hàng xác nhận giỏ hàng"] --> B["Kiểm tra giá và tồn kho"]
    B --> C["Tạo đơn ở trạng thái chờ"]
    C --> D["Gửi yêu cầu thanh toán"]
    D --> E{"Thanh toán thành công?"}
    E -->|Có| F["Xác nhận đơn và trừ/giữ tồn kho"]
    E -->|Không rõ kết quả| G["Đối soát trạng thái giao dịch"]
    E -->|Thất bại| H["Giữ trạng thái thất bại hoặc cho thử lại an toàn"]
    G --> F
    G --> H
    F --> I["Thông báo mã đơn cho khách hàng"]
~~~

Sơ đồ này cho thấy một số điểm cần bảo vệ:

- Đơn hàng phải có định danh duy nhất và không được tạo trùng khi client retry.
- Giá và tồn kho phải được kiểm tra theo quy tắc nghiệp vụ tại thời điểm đặt hàng.
- Trạng thái thanh toán phải được xác định rõ; timeout không đồng nghĩa với thanh toán thất bại.
- Sự kiện bất đồng bộ phải được xử lý an toàn khi gửi lặp hoặc đến trễ.
- Người dùng cần nhận được kết quả có thể tra cứu, kể cả khi thông báo bị chậm.

Không phải mọi bước đều có cùng mức độ quan trọng. Gợi ý sản phẩm có thể tạm dừng mà không làm hỏng đơn hàng; xác định trạng thái thanh toán sai có thể gây thu tiền hai lần hoặc mất đối soát. Hãy đánh dấu các bước làm thay đổi trạng thái quan trọng, bước có thể gây tác động không thể đảo ngược và bước tạo ra bằng chứng cho kết quả.

### Kiểm tra cả đường đi lỗi

Với mỗi bước trọng yếu, hỏi điều gì xảy ra nếu:

- Thành phần không phản hồi hoặc phản hồi chậm.
- Yêu cầu được gửi nhiều lần.
- Kết quả bị mất trên đường truyền sau khi hệ thống đã xử lý.
- Sự kiện đến trễ, sai thứ tự hoặc được phát lại.
- Một phụ thuộc trả kết quả không rõ ràng.
- Một phần giao dịch thành công nhưng phần tiếp theo thất bại.
- Người dùng đóng trình duyệt hoặc mất kết nối giữa chừng.
- Hệ thống khởi động lại trong lúc đang xử lý.

Những tình huống này giúp xác định chức năng nào cần idempotency, trạng thái trung gian, retry có giới hạn, reconciliation, timeout, circuit breaker hoặc quy trình xử lý thủ công.

## 5. Từ hành trình đến chức năng cần được bảo vệ

Không nên cố bảo vệ mọi chức năng với cùng một mức ưu tiên. Hãy phân rã hành trình thành các chức năng và xác định hậu quả nếu từng chức năng suy giảm.

| Chức năng | Vai trò trong hành trình | Hậu quả nếu lỗi | Hướng bảo vệ |
|---|---|---|---|
| Xác thực và phân quyền | Xác định đúng người dùng và quyền thao tác | Người dùng hợp lệ không truy cập được hoặc người không có quyền truy cập trái phép | Bảo vệ luồng đăng nhập, kiểm tra quyền, giám sát lỗi xác thực và kiểm soát truy cập |
| Kiểm tra giá và tồn kho | Bảo đảm đơn được tạo theo dữ liệu hợp lệ | Giá sai, bán vượt tồn hoặc đơn không thể thực hiện | Kiểm tra tính nhất quán, concurrency và xử lý xung đột |
| Tạo đơn | Ghi nhận ý định mua hàng và định danh giao dịch | Mất đơn hoặc tạo trùng | Giao dịch dữ liệu, idempotency key và kiểm tra trạng thái |
| Thanh toán | Thu tiền và liên kết kết quả với đơn | Thu tiền sai, không xác định được kết quả hoặc mất doanh thu | Idempotency, reconciliation, timeout rõ ràng và theo dõi phụ thuộc |
| Cập nhật trạng thái | Phản ánh kết quả cuối cùng | Người dùng thấy trạng thái sai hoặc các hệ thống không đồng bộ | State transition hợp lệ, event processing an toàn và phát hiện sai lệch |
| Thông báo | Giúp người dùng biết kết quả | Chậm thông báo hoặc tăng yêu cầu hỗ trợ | Retry, dead-letter handling và khả năng tra cứu trạng thái |
| Tra cứu đơn | Cho phép xác nhận và tiếp tục xử lý | Người dùng không biết giao dịch đã hoàn tất hay chưa | Read path có độ sẵn sàng phù hợp và thông tin trạng thái nhất quán |

Một chức năng có thể cần nhiều loại bảo vệ. Ví dụ, thanh toán cần cả độ sẵn sàng, tính đúng đắn, chống gửi lặp, bảo mật và khả năng đối soát. Chỉ đo uptime của Payment API sẽ không phát hiện được giao dịch được ghi nhận sai.

### Xác định mức suy giảm có thể chấp nhận

Với mỗi chức năng, phân biệt:

- **Bắt buộc hoạt động:** nếu thiếu, hành trình cốt lõi không thể hoàn tất hoặc có thể gây hậu quả nghiêm trọng.
- **Có thể suy giảm:** chức năng vẫn hữu ích ở mức thấp hơn, ví dụ tra cứu chậm hơn hoặc tạm ẩn gợi ý.
- **Có thể trì hoãn:** kết quả có thể được xử lý bất đồng bộ sau khi bước chính hoàn tất, ví dụ gửi email xác nhận.
- **Có thể tắt an toàn:** chức năng có thể bị vô hiệu hóa mà không làm hỏng dữ liệu hoặc giao dịch chính.

Đối với chức năng có thể trì hoãn hoặc tắt, cần xác định giới hạn thời gian, cách lưu công việc, cách khôi phục và tín hiệu báo khi thời gian chờ vượt ngưỡng. “Có thể tắt” không có nghĩa được phép bỏ qua các kiểm soát bảo mật hoặc tính toàn vẹn dữ liệu.

## 6. Xác định mục tiêu chất lượng từ nhu cầu người dùng

Sau khi biết hành trình và chức năng trọng yếu, chuyển kỳ vọng nghiệp vụ thành thuộc tính chất lượng có thể đo hoặc kiểm chứng.

| Thuộc tính | Câu hỏi từ góc nhìn người dùng | Ví dụ tín hiệu |
|---|---|---|
| Availability | Người dùng có thể hoàn thành bước cần thiết không? | Tỷ lệ giao dịch hợp lệ hoàn tất thành công |
| Latency | Kết quả đến có đủ nhanh không? | Thời gian hoàn tất p50/p95/p99 theo hành trình |
| Correctness | Kết quả có đúng với yêu cầu nghiệp vụ không? | Tỷ lệ đơn có trạng thái hợp lệ, tỷ lệ sai lệch đối soát |
| Durability | Kết quả đã xác nhận có được lưu giữ không? | Số giao dịch đã xác nhận bị mất hoặc không truy xuất được |
| Consistency | Các bước và hệ thống liên quan có cùng phản ánh trạng thái không? | Tỷ lệ trạng thái đơn và thanh toán không khớp |
| Security | Chỉ đúng chủ thể mới được thực hiện thao tác? | Tỷ lệ truy cập trái phép được ngăn chặn, sự kiện phân quyền bất thường |
| Recoverability | Dịch vụ có thể phục hồi trong thời gian chấp nhận được? | Thời gian khôi phục, kết quả restore test và khả năng đối soát |
| Capacity | Dịch vụ có chịu được tải dự kiến và đỉnh tải không? | Throughput, queue lag, saturation và tỷ lệ từ chối có kiểm soát |

Một hành trình thường cần nhiều mục tiêu chất lượng cùng lúc. Availability cao nhưng correctness thấp vẫn là trải nghiệm thất bại. Hệ thống có thể phản hồi nhanh bằng cách trả về trạng thái mặc định sai; điều đó không được xem là thành công.

### Chuyển kỳ vọng thành SLI

SLI (Service Level Indicator) là chỉ số đo một khía cạnh của chất lượng dịch vụ. Chọn SLI từ kết quả hành trình, xác định chính xác sự kiện nào được tính là thành công và mẫu số gồm những yêu cầu nào.

Ví dụ, với hành trình đặt hàng:

- **Tỷ lệ hoàn tất đơn hợp lệ:** số hành trình tạo được đơn hợp lệ và có trạng thái cuối cùng đúng chia cho số hành trình đủ điều kiện.
- **Độ trễ hoàn tất:** thời gian từ lúc người dùng xác nhận đến lúc kết quả đơn có thể được tra cứu.
- **Tỷ lệ giao dịch không trùng:** số giao dịch không bị tạo hoặc thu tiền trùng chia cho tổng giao dịch.
- **Tỷ lệ trạng thái được đối soát:** số giao dịch có trạng thái đơn và thanh toán khớp sau thời hạn quy định chia cho tổng giao dịch cần đối soát.

Phải định nghĩa cách xử lý yêu cầu bị hủy hợp lệ, người dùng rời đi, giao dịch bị từ chối theo nghiệp vụ và lỗi do hệ thống. Nếu mẫu số không rõ, SLI có thể làm đẹp số liệu bằng cách loại các trường hợp lỗi cần được tính.

### Từ SLI đến SLO

SLO (Service Level Objective) đặt mục tiêu cho SLI trong một cửa sổ thời gian cụ thể. Mức mục tiêu phải dựa trên nhu cầu người dùng, tác động nghiệp vụ, dữ liệu vận hành, khả năng kỹ thuật và chi phí để đạt được.

Không có một tỷ lệ availability hoặc ngưỡng latency phù hợp cho mọi hành trình. Hãy xem:

- Mức chậm trễ người dùng có thể chấp nhận.
- Hậu quả của một giao dịch lỗi hoặc kết quả không chính xác.
- Mức chất lượng hiện tại và biến động theo tải.
- Cam kết hợp đồng, quy định hoặc yêu cầu nghiệp vụ.
- Chi phí và độ phức tạp khi nâng mục tiêu.
- Khả năng đo lường và hành động khi SLO có nguy cơ bị vi phạm.

SLO cần mô tả SLI, mục tiêu, cửa sổ đo, phạm vi áp dụng và cách loại trừ trường hợp không thuộc trách nhiệm hệ thống. Nếu mục tiêu chưa có đủ dữ liệu để chốt, ghi rõ đây là mục tiêu ban đầu, chủ sở hữu và thời điểm xem xét lại. Không trình bày một con số giả định như cam kết đã được phê duyệt.

## 7. Ưu tiên bảo vệ theo mức độ quan trọng của hành trình

Khi nguồn lực có hạn, nhóm cần biết chức năng nào phải được bảo vệ trước. Có thể dùng ma trận định hướng:

| Mức ưu tiên | Đặc điểm | Cách tiếp cận |
|---|---|---|
| P0 – Sống còn | Lỗi có thể gây mất dữ liệu, giao dịch sai, truy cập trái phép hoặc dừng hoạt động cốt lõi | Bảo vệ tính đúng đắn và an toàn; cảnh báo trực tiếp; runbook và phương án phục hồi đã kiểm chứng |
| P1 – Cốt lõi | Lỗi làm người dùng không hoàn thành hành trình quan trọng hoặc gây tác động lớn | SLO rõ ràng, giám sát đầu cuối, trực vận hành và xử lý sự cố ưu tiên |
| P2 – Hỗ trợ | Lỗi làm trải nghiệm giảm hoặc tăng thao tác thủ công nhưng kết quả chính còn được bảo toàn | Cho phép suy giảm có kiểm soát, theo dõi backlog và thời hạn phục hồi |
| P3 – Bổ trợ | Chức năng có thể tạm dừng mà ít ảnh hưởng đến kết quả nghiệp vụ chính | Có thể tắt an toàn, khôi phục sau và theo dõi lỗi ở mức phù hợp |

Tên mức ưu tiên chỉ là quy ước minh họa. Tổ chức cần thống nhất ý nghĩa, quyền escalation và thời gian phản hồi cho từng mức. Không gán P0 chỉ để thu hút sự chú ý; mức ưu tiên phải dựa trên tác động và được owner xác nhận.

Đối với hành trình có nhiều chức năng, ưu tiên toàn hành trình theo điểm nghẽn và hậu quả của từng bước. Một chức năng P3 ở luồng khác có thể là phụ thuộc bắt buộc của một hành trình P1. Phải xét mối quan hệ thực tế thay vì giữ nhãn ưu tiên cố định cho mọi ngữ cảnh.

## 8. Ví dụ: chọn hành trình cần bảo vệ cho dịch vụ đặt hàng

Giả sử dịch vụ cung cấp các khả năng tìm kiếm sản phẩm, đăng nhập, tạo đơn, thanh toán, tra cứu đơn và gợi ý sản phẩm. Nhóm lập danh sách:

| Hành trình | Kết quả người dùng mong đợi | Mức quan trọng minh họa | Lý do |
|---|---|---|---|
| Đăng nhập | Truy cập tài khoản đúng người và đúng quyền | P1 | Là điều kiện cho các thao tác cần danh tính |
| Tìm kiếm và xem sản phẩm | Tìm được thông tin sản phẩm | P2 | Quan trọng cho khám phá, có thể suy giảm một phần |
| Đặt hàng và thanh toán | Tạo đơn hợp lệ, thanh toán có trạng thái rõ | P0/P1 | Liên quan trực tiếp đến giao dịch và tính đúng đắn tài chính |
| Tra cứu đơn | Xem được trạng thái đơn đã tạo | P1/P2 | Giảm bất định và hỗ trợ xử lý khi giao dịch chậm |
| Gợi ý sản phẩm | Nhận đề xuất phù hợp | P3 | Có thể tắt mà không làm hỏng đơn hàng |
| Hoàn tiền và đối soát | Khôi phục đúng trạng thái tài chính | P0/P1 | Tác động trực tiếp đến tiền và nghĩa vụ với khách hàng |

Mức ưu tiên chỉ mang tính minh họa. Trong một hệ thống khác, đăng nhập có thể là P0 nếu lỗi phân quyền gây rủi ro nghiêm trọng; tra cứu đơn có thể là P1 trong giai đoạn xảy ra sự cố thanh toán vì nó giúp người dùng xác định giao dịch đã hoàn tất hay chưa.

Với hành trình đặt hàng, nhóm có thể chọn các mục tiêu:

| Bước | Kết quả cần bảo vệ | SLI gợi ý | Failure mode cần kiểm tra |
|---|---|---|---|
| Kiểm tra giỏ hàng | Giá và tồn kho hợp lệ | Tỷ lệ kiểm tra thành công; độ trễ kiểm tra | Dữ liệu tồn kho cũ, giá thay đổi giữa lúc kiểm tra và tạo đơn |
| Tạo đơn | Một yêu cầu hợp lệ tạo đúng một đơn | Tỷ lệ tạo đơn đúng; tỷ lệ đơn trùng | Client retry, timeout sau khi ghi, transaction lỗi một phần |
| Thanh toán | Trạng thái tiền và đơn nhất quán | Tỷ lệ kết quả thanh toán được xác định; tỷ lệ giao dịch cần đối soát | Timeout không rõ kết quả, callback trùng, nhà cung cấp chậm |
| Xác nhận | Người dùng tra cứu được kết quả đúng | Độ trễ đến trạng thái có thể tra cứu; tỷ lệ trạng thái sai | Queue backlog, worker dừng, event đến trễ |
| Thông báo | Người dùng nhận thông tin sau khi kết quả đã được xác lập | Độ trễ gửi thông báo; backlog thông báo | Email/SMS provider lỗi, gửi lặp |

Từ bảng này, nhóm có thể đặt alert cho lỗi tạo đơn và sai lệch thanh toán ở mức ưu tiên cao, trong khi backlog thông báo có thể có ngưỡng thời gian dài hơn. Nhóm cũng cần runbook cho việc đối soát giao dịch chưa rõ kết quả và phát lại sự kiện an toàn. Cảnh báo phải phản ánh tác động lên hành trình, không chỉ phản ánh một CPU hoặc pod đang bất thường.

## 9. Bảo vệ hành trình trong tình huống suy giảm

Chọn hành trình giúp nhóm thiết kế cách dịch vụ phản ứng khi một chức năng hoặc phụ thuộc không hoạt động. Với mỗi hành trình trọng yếu, xác định:

- **Graceful degradation:** chức năng nào có thể tắt, giới hạn hoặc thay thế tạm thời?
- **Fallback:** có nguồn dữ liệu hoặc quy trình thay thế nào an toàn không?
- **Retry:** thao tác nào có thể thử lại, với giới hạn và backoff ra sao?
- **Idempotency:** làm sao bảo đảm yêu cầu lặp không tạo thêm tác động?
- **Queue và backlog:** công việc nào được trì hoãn, thời hạn tối đa và cách xử lý khi tồn đọng?
- **Reconciliation:** cách phát hiện và sửa trạng thái không khớp giữa các hệ thống.
- **Manual operation:** có thể chuyển sang thao tác thủ công không, ai được phép và cách ghi nhận audit?
- **Recovery:** điều kiện nào cho phép mở lại chức năng và xác nhận dữ liệu đã nhất quán?

Ví dụ, khi nhà cung cấp thanh toán không trả lời, không nên tự động coi giao dịch là thất bại và cho phép người dùng thanh toán lại ngay. Hệ thống có thể lưu trạng thái “đang xác minh”, tra cứu giao dịch với nhà cung cấp và chỉ cho phép hành động tiếp theo khi trạng thái đã rõ. Đây là bảo vệ tính đúng đắn của hành trình, dù nó có thể làm tăng thời gian hoàn tất.

## 10. Chuyển hành trình thành giám sát và cảnh báo

Sau khi xác định mục tiêu, thiết kế quan sát theo cách người dùng trải nghiệm dịch vụ:

1. Gắn correlation ID hoặc trace context xuyên suốt các bước của hành trình.
2. Ghi nhận sự kiện bắt đầu, các mốc quan trọng và kết quả cuối cùng.
3. Định nghĩa SLI từ sự kiện nghiệp vụ có thể kiểm chứng.
4. Kết hợp metric đầu cuối với tín hiệu từng thành phần để khoanh vùng nguyên nhân.
5. Thiết lập cảnh báo theo tác động, mức độ nghiêm trọng và thời gian kéo dài.
6. Định tuyến đến nhóm trực chịu trách nhiệm và liên kết với runbook phù hợp.

Ví dụ, CPU của worker tăng không nhất thiết là sự cố người dùng. Nhưng nếu độ trễ hoàn tất đơn tăng, backlog vượt thời hạn xử lý và SLO hành trình có nguy cơ vi phạm, đó là tín hiệu cần hành động.

Nên phân biệt:

- **Cảnh báo triệu chứng:** người dùng không hoàn thành được hành trình, tỷ lệ lỗi tăng hoặc độ trễ vượt mục tiêu.
- **Cảnh báo nguyên nhân:** database connection pool cạn, queue backlog tăng hoặc nhà cung cấp timeout.
- **Cảnh báo xu hướng:** dung lượng, lưu lượng hoặc error budget đang tiến đến giới hạn.

Cảnh báo triệu chứng giúp xác định tác động; cảnh báo nguyên nhân giúp khoanh vùng; cảnh báo xu hướng giúp hành động trước khi người dùng bị ảnh hưởng. Mỗi cảnh báo cần có owner, mức độ, điều kiện kích hoạt, cách xác nhận và liên kết xử lý.

## 11. Xác minh hành trình trước khi đưa vào production

Mục tiêu chất lượng phải được kiểm chứng qua các kịch bản phản ánh hành vi thực tế. Có thể dùng:

- **Journey test:** tự động hóa luồng đầu cuối với dữ liệu và điều kiện gần với production.
- **Synthetic monitoring:** mô phỏng thao tác người dùng theo lịch để phát hiện lỗi từ bên ngoài.
- **Load test:** kiểm tra hành trình dưới tải bình thường, đỉnh tải và tình huống tăng tải bất thường.
- **Failure injection/game day:** mô phỏng phụ thuộc chậm, worker dừng, queue đầy hoặc mất kết nối database trong môi trường kiểm soát.
- **Data integrity test:** kiểm tra đơn trùng, trạng thái không khớp, giao dịch thiếu hoặc dữ liệu không thể khôi phục.
- **Recovery exercise:** thực hành rollback, restore, reconciliation và đưa dịch vụ về trạng thái phục vụ an toàn.

Kết quả kiểm chứng phải chỉ rõ phiên bản, môi trường, dữ liệu thử, điều kiện tải, failure mode và kết luận. Một test chỉ xác nhận API trả về thành công chưa đủ để chứng minh hành trình đầu cuối đạt yêu cầu.

### Bảng kiểm tra cho mỗi hành trình

| Câu hỏi | Bằng chứng mong đợi |
|---|---|
| Người dùng và kết quả thành công đã rõ chưa? | Mô tả journey và tiêu chí hoàn tất |
| Các bước và phụ thuộc đã được xác định chưa? | Journey map, dependency map và owner |
| Chức năng trọng yếu và failure mode đã rõ chưa? | Danh sách chức năng, tác động và kịch bản lỗi |
| Mục tiêu chất lượng có thể đo được không? | SLI/SLO, định nghĩa mẫu số và cửa sổ đo |
| Có tín hiệu phát hiện tác động không? | Dashboard, journey metric, synthetic test và alert |
| Có người nhận và xử lý cảnh báo không? | Lịch trực, routing và runbook |
| Có cách suy giảm hoặc phục hồi an toàn không? | Fallback, retry, idempotency, reconciliation và recovery plan |
| Có kiểm chứng trên môi trường phù hợp không? | Kết quả journey test, load test, failure exercise hoặc restore test |

## 12. Hồ sơ cần lưu trong ORR

Kết quả chọn hành trình và chức năng cần bảo vệ nên được lưu cùng hồ sơ dịch vụ. Một bản ghi hữu ích có thể gồm:

| Trường | Nội dung |
|---|---|
| Journey ID và tên | Mã ổn định và tên hành trình |
| Actor và mục tiêu | Người dùng/hệ thống và kết quả mong muốn |
| Điều kiện thành công | Trạng thái nghiệp vụ được coi là hoàn tất |
| Các bước chính | Thứ tự hành động và điểm thay đổi trạng thái |
| Chức năng trọng yếu | Khả năng cần bảo vệ ở từng bước |
| Thành phần và phụ thuộc | API, worker, dữ liệu, queue, nền tảng và nhà cung cấp |
| Mức độ quan trọng | Mức ưu tiên và lý do dựa trên tác động |
| Quality objectives | Availability, latency, correctness, durability, security, recoverability và capacity khi áp dụng |
| SLI/SLO | Định nghĩa, nguồn đo, cửa sổ, mục tiêu và owner |
| Failure modes | Cách lỗi xảy ra, tác động và khả năng phát hiện |
| Biện pháp bảo vệ | Fallback, retry, idempotency, cảnh báo, runbook và recovery |
| Bằng chứng xác minh | Test, dashboard, alert, diễn tập và ngày kiểm tra |
| Owner và ngày xác nhận | Người chịu trách nhiệm, nhóm hỗ trợ và thời điểm rà soát |

Hồ sơ cần được cập nhật khi hành trình, người dùng, phụ thuộc hoặc quy tắc nghiệp vụ thay đổi. Nếu một chức năng mới được thêm vào luồng cốt lõi, phải xem lại mục tiêu chất lượng và cảnh báo liên quan trước khi phát hành.

## 13. Những sai lầm thường gặp

**Bắt đầu từ danh sách microservice.** Cách này dễ bỏ sót kết quả nghiệp vụ và các bước bất đồng bộ. Hãy mô tả hành trình trước rồi ánh xạ xuống thành phần.

**Chỉ ưu tiên theo lưu lượng.** Tần suất cao là một yếu tố, nhưng hậu quả của mất dữ liệu, sai giao dịch hoặc truy cập trái phép có thể nghiêm trọng dù xảy ra ít. Xem xét đầy đủ mức ảnh hưởng và khả năng phục hồi.

**Coi phản hồi HTTP thành công là hoàn tất.** Hành trình có thể tiếp tục qua queue hoặc nhà cung cấp. Định nghĩa thành công ở trạng thái nghiệp vụ cuối cùng mà người dùng có thể xác nhận.

**Đặt cùng một SLO cho mọi chức năng.** Tìm kiếm, thanh toán, gợi ý và gửi thông báo có nhu cầu khác nhau. Mục tiêu phải phản ánh kết quả và hậu quả của từng chức năng.

**Chỉ đo availability.** Một hệ thống sẵn sàng nhưng tạo đơn trùng hoặc ghi sai trạng thái vẫn thất bại. Cần đo correctness, consistency, latency và khả năng phục hồi khi phù hợp.

**Không xét retry và trạng thái không rõ ràng.** Timeout không luôn đồng nghĩa thao tác chưa xảy ra. Với thao tác tạo giao dịch hoặc thay đổi dữ liệu, phải có idempotency và reconciliation.

**Bỏ qua hành trình quản trị và phục hồi.** Cấp quyền, hoàn tiền, đối soát và restore có thể ít xảy ra nhưng rất quan trọng để vận hành an toàn.

**Không gắn cảnh báo với người chịu trách nhiệm.** Một dashboard đẹp không giúp xử lý sự cố nếu không có owner, lịch trực, ngưỡng và runbook.

## 14. Tiêu chí hoàn tất bước chọn hành trình

Bước chọn hành trình và chức năng cần bảo vệ hoàn tất khi:

- Các nhóm người dùng hoặc actor và kết quả họ mong đợi đã được mô tả.
- Danh sách hành trình đã được lập và hành trình trọng yếu được chọn theo tác động, tần suất, thời gian, khả năng phục hồi và rủi ro.
- Các bước đầu cuối, chức năng nghiệp vụ, thành phần và phụ thuộc đã được ánh xạ.
- Chức năng bắt buộc, có thể suy giảm, có thể trì hoãn hoặc có thể tắt an toàn đã được phân biệt.
- Failure mode quan trọng và hậu quả đối với người dùng đã được ghi nhận.
- Mục tiêu chất lượng và SLI/SLO có định nghĩa, nguồn đo, owner và cách xác minh.
- Dashboard, cảnh báo, runbook và phương án suy giảm/phục hồi gắn với các hành trình trọng yếu.
- Có bằng chứng kiểm thử hoặc kế hoạch kiểm chứng phù hợp trước khi phát hành.
- Service owner và các nhóm liên quan đã xác nhận mức độ quan trọng, ranh giới và trách nhiệm.

Khi nhóm có thể chỉ ra người dùng đang cố hoàn thành điều gì, bước nào bảo đảm kết quả, lỗi nào gây tác động và tín hiệu nào cho biết hành trình đang gặp vấn đề, mục tiêu chất lượng mới thực sự hướng vào điều cần bảo vệ trong production.
