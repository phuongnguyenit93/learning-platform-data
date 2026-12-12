# Những rủi ro contract testing phát hiện được và giới hạn bảo đảm

Contract testing kiểm tra sự thống nhất giữa một dịch vụ cung cấp (provider) và dịch vụ sử dụng nó (consumer) tại ranh giới tích hợp. Hợp đồng mô tả những tương tác mà consumer thực sự dựa vào: cách gửi request, cấu trúc message, header, mã trạng thái và dữ liệu phản hồi. Với hệ thống Java/Spring, Pact có thể ghi nhận kỳ vọng từ phía consumer, Pact Broker lưu trữ hợp đồng cùng kết quả xác minh và thông tin phiên bản triển khai, còn Spring Cloud Contract hỗ trợ mô tả hợp đồng, sinh kiểm thử phía provider và tạo stub cho consumer.

Giá trị chính của contract testing là phát hiện sớm những thay đổi khiến hai dịch vụ không còn hiểu nhau theo cách đã thỏa thuận. Kết quả kiểm thử chỉ bảo đảm cho các tương tác, dữ liệu và điều kiện đã được mô tả. Muốn đánh giá đúng mức bảo đảm, cần phân biệt rõ loại rủi ro mà kiểm thử có thể bắt được với những hành vi nằm ngoài hợp đồng.

## 1. Những rủi ro contract testing phát hiện tốt

### 1.1. Sai lệch cấu trúc API hoặc message

Hợp đồng có thể phát hiện khi một phía thay đổi hình dạng của request hoặc response mà phía còn lại đang sử dụng. Những sai lệch thường gặp gồm:

- Đổi HTTP method, đường dẫn, query parameter hoặc tên header.
- Thay đổi mã trạng thái HTTP hoặc Content-Type.
- Xóa, đổi tên hoặc thay kiểu dữ liệu của một trường trong JSON.
- Thay đổi định dạng ngày giờ, số tiền, giá trị enum hoặc cấu trúc lồng nhau.
- Thay đổi cách biểu diễn giá trị rỗng, null hoặc trường bắt buộc.
- Thay đổi tên, metadata hoặc cấu trúc payload của message bất đồng bộ.

Ví dụ, consumer đọc trường total dưới dạng số nguyên để hiển thị tổng tiền. Provider đổi response từ:

```json
{
  "id": "ORD-42",
  "total": 125000,
  "status": "PAID"
}
```

thành:

```json
{
  "id": "ORD-42",
  "total": "125000",
  "status": "PAID"
}
```

Nếu hợp đồng yêu cầu total là số, bước xác minh sẽ phát hiện kiểu dữ liệu không còn khớp. Consumer có thể gặp lỗi ép kiểu hoặc tính toán khi tích hợp thật. Tương tự, nếu provider xóa trường status mà consumer vẫn cần trường đó, provider verification sẽ thất bại với interaction tương ứng.

Một thay đổi mang tính bổ sung, chẳng hạn provider thêm trường estimatedDelivery, thường không làm hỏng consumer vốn chỉ đọc các trường đã khai báo. Vì vậy, không nên hiểu rằng mọi thay đổi schema đều là breaking change. Điều cần quan tâm là thay đổi có vi phạm kỳ vọng được ghi trong hợp đồng hay không.

### 1.2. Thay đổi phía provider làm hỏng consumer hiện có

Một provider có thể vẫn biên dịch thành công và các unit test vẫn chạy qua, nhưng thay đổi response khiến một consumer cụ thể không còn hoạt động. Contract testing hướng trực tiếp vào điểm giao tiếp này.

Giả sử checkout-web gọi order-service để đọc đơn hàng. Consumer đã công bố interaction yêu cầu:

- GET /orders/ORD-42.
- Khi đơn hàng tồn tại, provider trả HTTP 200.
- Response có id, status và total với kiểu dữ liệu mà consumer sử dụng.
- Content-Type là application/json.

Sau khi refactor, order-service vô tình trả HTTP 204 cho trường hợp thành công hoặc đổi tên status thành paymentStatus. Kiểm thử nội bộ của order-service có thể không bao phủ consumer này, nhưng xác minh hợp đồng đã công bố sẽ phát hiện sai lệch.

Với Pact, consumer test tạo pact mô tả các interaction mà consumer cần. Provider verification chạy những interaction đó trên provider thật trong môi trường kiểm thử. Khi nhiều consumer cùng sử dụng một provider, mỗi pact được công bố cung cấp thêm bằng chứng về kỳ vọng của một consumer. Pact Broker tập hợp các pact và kết quả verification để nhóm phát triển xem phiên bản provider nào tương thích với các phiên bản consumer đã biết.

### 1.3. Consumer xây dựng request sai hoặc xử lý response không đúng kỳ vọng

Kiểm thử hợp đồng phía consumer cũng phát hiện những giả định sai khi consumer tạo request hoặc đọc response. Ví dụ:

- Consumer gửi thiếu header mà hợp đồng yêu cầu.
- Consumer dùng sai tên query parameter hoặc sai định dạng giá trị.
- Consumer gửi body thiếu trường bắt buộc.
- Consumer giả định response có một trường hoặc một giá trị cụ thể nhưng hợp đồng không phản ánh đúng giả định đó.
- Consumer không xử lý đúng response lỗi mà nó đã khai báo là một interaction cần hỗ trợ.

Stub được sinh từ hợp đồng giúp consumer kiểm thử với response có hình dạng ổn định. Với Pact, mock server có thể phục vụ response theo interaction trong consumer test. Với Spring Cloud Contract, stub được sinh từ contract có thể được consumer dùng thông qua cơ chế stub runner. Cách này giúp nhóm consumer phát triển và kiểm thử mà không phải chờ provider triển khai xong.

Cần nhớ rằng consumer test chạy qua với stub chỉ chứng minh consumer tương tác đúng với stub theo hợp đồng. Nó chưa chứng minh provider đang chạy thật thực hiện đúng hợp đồng; việc đó cần provider verification.

### 1.4. Provider không đáp ứng được trạng thái dữ liệu đã thỏa thuận

Một interaction thường chỉ có ý nghĩa khi dữ liệu hoặc trạng thái nghiệp vụ được chuẩn bị trước. Ví dụ, kiểm tra GET /orders/ORD-42 cần có đơn hàng ORD-42 tồn tại; kiểm tra hủy đơn cần có một đơn hàng đang ở trạng thái cho phép hủy.

Pact hỗ trợ khai báo provider state cho interaction. Phía provider thiết lập trạng thái tương ứng trước khi chạy xác minh. Trong Java, có thể dùng state handler để tạo dữ liệu kiểm thử:

```java
@State("đơn hàng ORD-42 tồn tại")
void orderExists() {
    orderRepository.save(
        new Order("ORD-42", "PAID", 125000)
    );
}
```

Đoạn mã minh họa cách chuẩn bị dữ liệu cho một trạng thái provider; cách cấu hình chính xác phụ thuộc phiên bản Pact JVM và bộ kiểm thử đang dùng.

Provider state được thiết kế tốt giúp phát hiện lỗi như endpoint không tìm thấy dữ liệu dù fixture đã được chuẩn bị, mapping dữ liệu sai hoặc logic truy vấn không đáp ứng interaction. Nó cũng làm cho kiểm thử có thể lặp lại. Nếu các test phụ thuộc vào dữ liệu ngẫu nhiên, thứ tự chạy hoặc một cơ sở dữ liệu dùng chung, kết quả có thể chập chờn và khó xác định nguyên nhân.

Contract testing cũng có thể mô tả các trạng thái khác nhau như đơn hàng không tồn tại, đơn hàng đã thanh toán hoặc đơn hàng không thể hủy. Nhờ đó, hợp đồng không chỉ kiểm tra đường đi thành công mà còn ghi nhận một số tình huống lỗi quan trọng.

### 1.5. Sai lệch hợp đồng của message bất đồng bộ

Với tích hợp qua message broker, ranh giới hợp đồng gồm payload và metadata của message. Ví dụ, order-service phát sự kiện OrderPaid và billing-service tiêu thụ sự kiện đó. Contract testing có thể phát hiện khi:

- Tên hoặc cấu trúc message thay đổi.
- Trường orderId bị xóa hoặc đổi kiểu.
- Header hoặc metadata mà consumer cần không còn được gửi.
- Provider phát giá trị không đáp ứng matcher đã khai báo.
- Consumer giả định một trường có mặt nhưng provider không cung cấp.

Loại kiểm thử này hữu ích với các hệ thống event-driven, nơi producer và consumer được triển khai độc lập. Tuy vậy, hợp đồng message thường mô tả hình dạng và kỳ vọng của message; nó không tự chứng minh broker giao message đúng một lần, đúng thứ tự hoặc không bị mất.

### 1.6. Phát hiện rủi ro tương thích giữa các phiên bản dịch vụ

Khi một provider có nhiều consumer, chỉ chạy test của provider có thể bỏ sót kỳ vọng riêng của từng consumer. Quản lý hợp đồng theo phiên bản giúp nhóm biết thay đổi mới có tương thích với các consumer đã công bố hay không.

Một luồng CI/CD thường gồm:

1. Consumer chạy contract test và công bố pact hoặc contract cùng thông tin phiên bản.
2. Provider chạy verification đối với các hợp đồng liên quan và công bố kết quả.
3. Pipeline ghi nhận phiên bản build, branch và phiên bản đang triển khai theo quy ước của nhóm.
4. Trước khi triển khai, pipeline hỏi Pact Broker bằng cơ chế như can-i-deploy để kiểm tra bằng chứng tương thích giữa phiên bản dự kiến và các phiên bản liên quan đã được ghi nhận.

Nếu một consumer đang triển khai vẫn phụ thuộc vào response cũ, còn provider mới không còn đáp ứng interaction đó, kết quả tương thích có thể chặn việc triển khai. Điều này giúp phát hiện rủi ro ở thời điểm ra quyết định phát hành, thay vì đợi lỗi xuất hiện sau khi hai dịch vụ gặp nhau trong production.

Cơ chế này chỉ có giá trị khi các nhóm công bố pact, chạy provider verification và ghi nhận thông tin triển khai đầy đủ. Broker không tự biết một dịch vụ nào đang chạy nếu pipeline không cập nhật dữ liệu đó.

## 2. Ví dụ: một thay đổi API và những gì kiểm thử phát hiện

Giả sử checkout-web chỉ cần đọc mã đơn hàng, trạng thái thanh toán và tổng tiền. Hợp đồng rút gọn cho interaction có thể được hiểu như sau:

```text
Consumer: checkout-web
Provider: order-service
Provider state: đơn hàng ORD-42 đã tồn tại

Request:
  GET /orders/ORD-42

Expected response:
  HTTP 200
  Content-Type: application/json
  {
    "id": "ORD-42",
    "status": "PAID",
    "total": 125000
  }
```

Provider thay đổi response theo các trường hợp sau:

| Thay đổi của provider | Hợp đồng có thể phát hiện? | Lý do |
|---|---|---|
| Đổi total từ number thành string | Có | Kiểu dữ liệu không còn khớp matcher |
| Xóa trường id | Có | Consumer đang yêu cầu trường này |
| Trả HTTP 204 thay cho HTTP 200 | Có | Mã trạng thái của interaction thay đổi |
| Đổi tên status thành paymentStatus | Có | Trường consumer cần không còn hiện diện |
| Thêm trường estimatedDelivery | Thường không | Consumer không phụ thuộc trường mới |
| Trả total sai về mặt nghiệp vụ nhưng vẫn là number | Không nhất thiết | Hình dạng dữ liệu vẫn có thể khớp |
| Trả đơn hàng của khách khác nhưng cấu trúc giống hệt | Không nhất thiết | Hợp đồng cấu trúc không tự chứng minh quyền sở hữu dữ liệu |

Bảng này cho thấy giá trị và giới hạn của hợp đồng cùng lúc. Nó bắt được thay đổi ở giao diện mà consumer dựa vào. Nó không thể suy ra rằng 125000 là số tiền đúng, hoặc đơn hàng được trả về thuộc đúng người dùng, nếu những quy tắc đó không được biểu diễn thành interaction và assertion phù hợp.

Với Spring Cloud Contract, một contract DSL rút gọn cho response này có thể được viết như sau:

```groovy
Contract.make {
    description "Lấy thông tin đơn hàng ORD-42"

    request {
        method GET()
        urlPath("/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ORD-42",
            status: "PAID",
            total: 125000
        )
    }
}
```

Từ contract, Spring Cloud Contract có thể sinh kiểm thử phía provider và stub để consumer sử dụng. Kiểm thử được sinh xác minh response thực tế của provider trong điều kiện test đã cấu hình. Stub giúp consumer kiểm thử độc lập theo cùng mô tả. Cả hai đều phụ thuộc vào chất lượng contract và cách chuẩn bị dữ liệu test.

## 3. Những giới hạn bảo đảm cần hiểu rõ

### 3.1. Chỉ kiểm tra những interaction đã được mô tả

Contract testing không tự khám phá toàn bộ API hoặc toàn bộ cách các dịch vụ đang giao tiếp. Nếu một consumer chưa công bố pact, một endpoint không có interaction, hoặc một nhánh xử lý chưa được mô tả, thay đổi ở đó có thể không xuất hiện trong kết quả.

Một hợp đồng có một interaction GET đơn hàng không đại diện cho tất cả các thao tác khác như tạo đơn, cập nhật địa chỉ, hoàn tiền hay hủy đơn. Tương tự, một ví dụ thành công không bao phủ response lỗi, quyền truy cập bị từ chối hoặc dữ liệu biên.

Vì vậy, số lượng pact hay số lượng interaction không tự phản ánh mức bao phủ rủi ro. Nhóm cần đối chiếu hợp đồng với danh sách consumer, luồng nghiệp vụ quan trọng và các trường hợp lỗi thực tế.

### 3.2. Khớp cấu trúc không đồng nghĩa đúng ngữ nghĩa nghiệp vụ

Đây là giới hạn dễ bị hiểu nhầm nhất. Provider có thể trả đúng kiểu dữ liệu, đúng tên trường và đúng mã trạng thái nhưng vẫn trả kết quả sai về nghiệp vụ.

Ví dụ, response có status là PAID nhưng khoản thanh toán thực tế chưa được ghi nhận; total là một số hợp lệ nhưng đã tính thiếu thuế; hoặc endpoint trả đúng cấu trúc đơn hàng nhưng lấy nhầm dữ liệu của khách hàng khác. Nếu contract chỉ kiểm tra hình dạng response, những lỗi này vẫn có thể vượt qua.

Có thể bổ sung interaction và assertion cho những quy tắc quan sát được ở ranh giới dịch vụ, chẳng hạn trường hợp không có quyền truy cập phải trả 403 hoặc đơn hàng đã hủy không được phép thanh toán. Tuy nhiên, contract test vẫn không thay thế unit test cho quy tắc miền, kiểm thử tích hợp với cơ sở dữ liệu hoặc kiểm thử nghiệp vụ xuyên suốt.

### 3.3. Không chứng minh toàn bộ luồng end-to-end

Một contract test thường cô lập một consumer-provider interaction. Nó không chứng minh toàn bộ chuỗi dịch vụ hoạt động đúng khi kết nối thật.

Ví dụ, checkout-web có thể giao tiếp đúng với order-service và order-service có thể đáp ứng đúng hợp đồng với payment-service. Nhưng luồng checkout vẫn có thể thất bại vì:

- Dịch vụ trung gian định tuyến sai hoặc cấu hình sai.
- Một bước trong workflow không được gọi hoặc được gọi sai thứ tự.
- Dữ liệu bị biến đổi sai giữa nhiều dịch vụ.
- Cấu hình DNS, TLS, gateway, service discovery hoặc network policy có vấn đề.
- Cơ sở dữ liệu hoặc message broker trong môi trường tích hợp không sẵn sàng.

Cần có integration test và một số end-to-end test có chọn lọc để xác minh những luồng kết nối thực tế này.

### 3.4. Không bảo đảm các thuộc tính phi chức năng

Contract test chủ yếu xác minh hành vi tại ranh giới theo những điều kiện đã khai báo. Nó không tự chứng minh:

- Độ trễ đáp ứng SLA dưới tải thực tế.
- Khả năng chịu tải đồng thời hoặc hành vi khi tăng đột biến traffic.
- Độ sẵn sàng, khả năng phục hồi sau lỗi hoặc failover.
- Timeout, retry, circuit breaker và backpressure hoạt động đúng trong mọi tình huống.
- Không xảy ra race condition, deadlock hoặc cạn kiệt connection pool.

Một provider trả response đúng trong vài mili giây ở môi trường test vẫn có thể quá tải khi production có hàng nghìn request đồng thời. Các thuộc tính này cần kiểm thử hiệu năng, tải, độ bền và khả năng phục hồi riêng.

### 3.5. Không thay thế kiểm thử bảo mật

Hợp đồng có thể ghi nhận một số hành vi bảo mật ở API, ví dụ request không có token nhận 401 hoặc người dùng không đủ quyền nhận 403. Đây là các interaction có ích và nên được kiểm tra.

Tuy nhiên, contract test không tự đánh giá toàn diện xác thực, phân quyền, rò rỉ dữ liệu, injection, quản lý secret, cấu hình TLS hay các lỗ hổng phụ thuộc. Một response đúng schema vẫn có thể chứa dữ liệu nhạy cảm không được phép trả về. Kiểm thử bảo mật và kiểm tra quyền truy cập theo danh tính, vai trò và phạm vi dữ liệu vẫn cần thiết.

### 3.6. Provider state và dữ liệu kiểm thử có thể không đại diện production

Provider verification thường chuẩn bị dữ liệu hoặc trạng thái riêng để mỗi interaction chạy ổn định. Cách làm này tăng tính lặp lại nhưng cũng tạo ra khoảng cách với production.

Nếu fixture quá đơn giản, kiểm thử có thể bỏ qua ràng buộc dữ liệu, phân quyền hoặc trạng thái phức tạp. Nếu state handler phụ thuộc vào dịch vụ bên ngoài không ổn định, kết quả có thể thất bại vì môi trường thay vì vì hợp đồng. Nếu các interaction dùng chung dữ liệu có thể thay đổi, thứ tự chạy test có thể ảnh hưởng kết quả.

Nên tạo provider state độc lập, có thể lặp lại và chỉ chuẩn bị những điều kiện cần thiết cho interaction. Với dữ liệu động như ID hoặc timestamp, sử dụng matcher phù hợp để kiểm tra đặc tính cần thiết thay vì khóa cứng một giá trị ngẫu nhiên. Các quy tắc dữ liệu quan trọng vẫn cần được kiểm tra ở tầng phù hợp.

### 3.7. Matcher quá chặt hoặc quá lỏng làm sai lệch tín hiệu

Matcher quyết định mức độ linh hoạt khi so sánh kết quả thực tế với hợp đồng.

- Matcher quá chặt có thể khiến thay đổi vô hại, chẳng hạn giá trị timestamp hoặc ID được sinh động, làm test thất bại liên tục.
- Matcher quá lỏng có thể chỉ kiểm tra một trường là chuỗi mà không kiểm tra giá trị thuộc tập enum hợp lệ, khiến thay đổi có ý nghĩa bị bỏ lọt.
- Mô tả response quá lớn có thể ràng buộc consumer vào các trường mà nó không thực sự sử dụng, làm provider khó tiến hóa.
- Mô tả quá ít có thể bỏ qua một header, trường hoặc mã lỗi mà consumer thật sự phụ thuộc.

Nên ghi hợp đồng quanh những giả định thực sự của consumer. Dùng matcher kiểu dữ liệu cho giá trị động, matcher tập giá trị khi consumer phụ thuộc vào enum, và kiểm tra cụ thể các trường có ý nghĩa đối với hành vi. Khi một thay đổi cần được xem là breaking change, hợp đồng phải thể hiện được ràng buộc đó.

### 3.8. Kết quả tương thích phụ thuộc vào dữ liệu phiên bản và kỷ luật CI/CD

Pact Broker hỗ trợ tra cứu pact, verification result và thông tin triển khai. Tuy nhiên, kết quả can-i-deploy chỉ phản ánh dữ liệu đã được công bố và ghi nhận. Nếu một consumer không publish pact, provider không chạy verification, pipeline gắn nhầm version hoặc môi trường triển khai không cập nhật deployment record, bức tranh tương thích sẽ thiếu.

Ngoài ra, một verification thành công là bằng chứng rằng phiên bản provider được kiểm tra đáp ứng các pact được chọn trong điều kiện test đó. Nó không tự chứng minh chính artifact đó đã được triển khai, cấu hình production giống môi trường test hoặc mọi dependency đều sẵn sàng. Nhóm cần gắn version nhất quán với artifact, công bố kết quả kiểm thử và ghi nhận triển khai sau khi phát hành.

Spring Cloud Contract cũng cần quy trình quản lý contract và stub rõ ràng. Consumer dùng stub từ artifact repository cần biết stub thuộc phiên bản nào; provider cần chạy các kiểm thử được sinh từ contract tương ứng. Việc tạo stub thành công tự nó không xác minh provider đang chạy.

## 4. Thiết kế contract test để có tín hiệu đáng tin cậy

Để contract testing phát hiện đúng rủi ro và giảm nhiễu, nhóm phát triển nên:

1. **Xác định consumer và interaction quan trọng.** Lập danh sách dịch vụ đang gọi provider, endpoint hoặc message được dùng, cùng các trường và mã lỗi consumer thực sự phụ thuộc.
2. **Viết contract theo nhu cầu của consumer.** Chỉ ràng buộc những phần consumer cần; tránh sao chép toàn bộ response lớn nếu consumer chỉ sử dụng một phần nhỏ.
3. **Bao phủ cả thành công và lỗi có ý nghĩa.** Thêm interaction cho dữ liệu không tồn tại, request không hợp lệ, thiếu quyền hoặc trạng thái nghiệp vụ bị từ chối khi consumer cần xử lý các trường hợp đó.
4. **Chuẩn bị provider state cô lập.** Mỗi interaction cần trạng thái xác định, có thể tái tạo và không phụ thuộc thứ tự chạy.
5. **Chọn matcher theo rủi ro.** Kiểm tra chặt trường và giá trị ảnh hưởng đến logic consumer; cho phép biến thiên ở những giá trị thực sự động.
6. **Tự động hóa cả hai phía.** Consumer tạo và công bố contract; provider xác minh contract trong CI. Với Pact, công bố pact và verification result lên Broker; với Spring Cloud Contract, quản lý contract, kiểm thử provider được sinh và stub theo phiên bản.
7. **Đặt cổng tương thích trước triển khai.** Dùng dữ liệu version và deployment record nhất quán để kiểm tra phiên bản dự kiến có tương thích với các dịch vụ đang triển khai hay không.
8. **Kết hợp với các tầng kiểm thử khác.** Dùng unit test cho quy tắc nghiệp vụ, integration test cho dependency thật, end-to-end test cho luồng trọng yếu, và kiểm thử chuyên biệt cho hiệu năng, bảo mật, độ bền.

Khi contract test thất bại, cần phân loại nguyên nhân trước khi sửa. Có thể provider đã vô tình phá vỡ contract; consumer đã thay đổi kỳ vọng nhưng chưa công bố contract mới; provider state chuẩn bị thiếu; stub hoặc pact đã lỗi thời; hoặc môi trường test đang gặp sự cố. Không nên tự động nới matcher chỉ để làm pipeline xanh, vì việc đó có thể che mất thay đổi phá vỡ tích hợp.

## 5. Cách diễn giải đúng kết quả kiểm thử

Một lần contract verification thành công có nghĩa là provider đã đáp ứng những interaction được kiểm tra, với dữ liệu trạng thái và matcher của lần chạy đó. Một lần thất bại cho thấy có sai lệch cần điều tra giữa contract, consumer, provider hoặc môi trường kiểm thử. Cả hai kết quả đều có phạm vi cụ thể.

Có thể dùng bảng sau khi đánh giá mức bảo đảm:

| Câu hỏi | Contract testing cung cấp bằng chứng | Kiểm thử bổ sung thường cần |
|---|---|---|
| Consumer gửi request đúng định dạng đã thỏa thuận? | Có, nếu interaction được mô tả | Integration test cho cấu hình kết nối thật |
| Provider trả response tương thích với consumer? | Có, qua provider verification | E2E cho luồng nhiều dịch vụ |
| Dữ liệu trả về đúng quy tắc nghiệp vụ? | Chỉ khi quy tắc được thể hiện rõ trong contract/assertion | Unit test, domain test, integration test |
| Người dùng chỉ truy cập được dữ liệu được phép? | Chỉ kiểm tra được các trường hợp quyền đã mô tả | Security test và authorization test |
| Hệ thống chịu được tải cao? | Không | Load/stress test |
| Message được giao đúng thứ tự và không mất? | Không chỉ từ việc khớp payload | Integration test với broker, resilience test |
| Phiên bản sắp triển khai tương thích với consumer đã ghi nhận? | Có điều kiện, nếu Broker có đủ pact, verification và deployment record | Kiểm tra pipeline và xác minh môi trường triển khai |

Contract testing nên được xem là lớp bảo vệ tại ranh giới giữa các dịch vụ. Nó đặc biệt hiệu quả để phát hiện thay đổi giao diện gây lỗi cho consumer và để cung cấp bằng chứng tương thích trước khi triển khai độc lập. Mức bảo đảm cuối cùng vẫn đến từ việc chọn đúng interaction, duy trì dữ liệu phiên bản đáng tin cậy và kết hợp hợp đồng với các kiểm thử xác minh nghiệp vụ, hệ thống và môi trường thực tế.

