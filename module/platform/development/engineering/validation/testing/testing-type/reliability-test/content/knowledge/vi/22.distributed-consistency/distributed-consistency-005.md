# Trạng thái không xác định sau timeout hoặc mất phản hồi

Trong hệ thống phân tán, timeout chỉ cho biết bên gọi đã chờ quá thời hạn cho phép mà chưa nhận được kết quả. Nó không chứng minh rằng máy chủ chưa nhận yêu cầu, thao tác chưa chạy hoặc dữ liệu chưa được ghi. Máy chủ có thể đã hoàn tất giao dịch nhưng phản hồi bị mất trên mạng; thao tác cũng có thể vẫn đang chạy hoặc mới hoàn thành một phần. Vì vậy, sau timeout, trạng thái thực tế của thao tác có thể chưa được bên gọi biết đến.

Đây là một vấn đề về nhất quán phân tán: nhiều thành phần quan sát cùng một thao tác ở những thời điểm khác nhau, trong khi thông tin phản hồi có thể đến trễ, bị lặp hoặc biến mất. Trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**, nội dung này gắn với mục tiêu kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khôi phục sau sự cố. Mô tả module yêu cầu xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Việc xử lý đúng trạng thái không xác định là điều kiện để các phép đo đó phản ánh đúng kết quả nghiệp vụ, thay vì chỉ phản ánh việc một kết nối có nhận được phản hồi hay không.

Sau bài học, người học có thể:

- Giải thích vì sao timeout hoặc mất phản hồi không đồng nghĩa với thất bại của thao tác.
- Phân biệt trạng thái thực tế của thao tác với điều mà client hiện biết.
- Thiết kế cơ chế tra cứu kết quả, khóa idempotency và xử lý yêu cầu gửi lặp.
- Xây dựng kịch bản fault injection cho mất phản hồi, độ trễ, phân vùng mạng và failover.
- Đánh giá bằng chứng nhất quán, khả năng phục hồi và các SLI/SLO liên quan.

## 1. Timeout tạo ra trạng thái chưa biết

Một yêu cầu đi qua nhiều chặng: client gửi dữ liệu, gateway tiếp nhận, dịch vụ xử lý, cơ sở dữ liệu ghi nhận thay đổi, các dịch vụ phụ thuộc phát sự kiện và phản hồi quay về client. Timeout ở client chỉ đánh dấu việc chờ phản hồi đã hết hạn. Nó không cho biết yêu cầu đã dừng ở chặng nào.

Ví dụ, client gửi yêu cầu tạo thanh toán. Dịch vụ thanh toán ghi giao dịch thành công, nhưng kết nối bị ngắt trước khi phản hồi đến client. Client nhìn thấy timeout trong khi khoản thanh toán đã được ghi nhận. Nếu client gửi một yêu cầu mới với danh tính thao tác khác, hệ thống có thể thu tiền lần thứ hai.

Các tình huống thường gặp gồm:

| Điểm xảy ra lỗi | Trạng thái có thể có ở phía máy chủ | Điều client quan sát |
| --- | --- | --- |
| Yêu cầu chưa đến máy chủ | Chưa có thao tác | Timeout hoặc lỗi kết nối |
| Máy chủ đã nhận nhưng chưa xử lý | Đang chờ hoặc đã được xếp hàng | Timeout |
| Thao tác đang thực thi | Đang xử lý; có thể đã có thay đổi một phần | Timeout |
| Giao dịch đã commit nhưng phản hồi bị mất | Thành công | Timeout |
| Một dịch vụ phụ thuộc đã hoàn tất, dịch vụ khác chưa hoàn tất | Quy trình nhiều bước đang ở trạng thái trung gian | Timeout hoặc lỗi tổng thể |
| Phản hồi đến sau thời hạn của client | Thành công hoặc thất bại đã xác định | Client có thể đã bỏ chờ |

Do đó cần phân biệt hai góc nhìn:

- **Trạng thái nghiệp vụ** là điều đã thực sự xảy ra trong hệ thống, chẳng hạn giao dịch đã commit hay chưa.
- **Trạng thái nhận biết của client** là điều client có đủ bằng chứng để kết luận tại thời điểm hiện tại.

Khi hết thời gian chờ mà không có bằng chứng kết luận, trạng thái nhận biết của client là **không xác định**. Không được tự chuyển trạng thái này thành thất bại cuối cùng. Máy chủ có thể đang xử lý hoặc đã thành công.

## 2. Mô hình hóa trạng thái thao tác

Một API đáng tin cậy nên công bố vòng đời của thao tác thay vì chỉ trả về thành công hoặc thất bại tức thời. Một mô hình đơn giản có thể gồm:

| Trạng thái phía dịch vụ | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| ACCEPTED | Dịch vụ đã tiếp nhận và ghi nhận yêu cầu | Trả mã thao tác để client tra cứu |
| IN_PROGRESS | Thao tác đang được thực hiện | Tiếp tục chờ hoặc truy vấn trạng thái |
| SUCCEEDED | Kết quả đã được xác nhận và lưu bền vững | Trả lại kết quả đã lưu |
| FAILED_RETRYABLE | Thất bại tạm thời, có thể thử lại theo chính sách | Thử lại cùng danh tính thao tác |
| FAILED_FINAL | Thất bại cuối cùng, không thể tiếp tục thao tác đó | Trả nguyên nhân và hướng xử lý |

UNKNOWN thường là trạng thái nhận biết ở phía client, không nhất thiết là trạng thái nghiệp vụ được lưu trong cơ sở dữ liệu. Ví dụ, client hết hạn chờ nên đánh dấu kết quả là chưa biết; sau đó truy vấn dịch vụ và nhận được SUCCEEDED. Khi đó client cập nhật nhận biết dựa trên bằng chứng mới.

Một chuyển trạng thái cần có điều kiện rõ ràng. Chẳng hạn, chỉ ghi SUCCEEDED sau khi thay đổi nghiệp vụ đã commit theo ranh giới giao dịch được thiết kế. Chỉ ghi FAILED_FINAL khi dịch vụ xác nhận thao tác không thể hoàn tất và không còn hiệu ứng chưa được giải quyết. Nếu một quy trình gồm nhiều dịch vụ, cần thể hiện trạng thái từng bước hoặc trạng thái điều phối của quy trình; không nên báo thất bại cuối cùng chỉ vì một bước bị timeout.

## 3. Tra cứu kết quả bằng một danh tính thao tác ổn định

Client cần một danh tính ổn định cho mỗi ý định nghiệp vụ. Client tạo idempotency key trước lần gửi đầu tiên, lưu cùng yêu cầu và dùng lại đúng khóa đó qua mọi lần retry. Khi dịch vụ đã tiếp nhận, dịch vụ có thể trả operation ID riêng để tra cứu trạng thái. Hai mã có vai trò khác nhau: idempotency key giúp nhận diện request lặp; operation ID định danh bản ghi xử lý ở phía dịch vụ. Client nên lưu cả hai khi có.

Một hợp đồng API có thể hoạt động như sau:

    POST /payments
    Idempotency-Key: payment-order-8421
    Content-Type: application/json

    {
      "orderId": "order-8421",
      "amount": 125000
    }

Nếu dịch vụ tiếp nhận xử lý bất đồng bộ, phản hồi có thể cho biết yêu cầu đã được ghi nhận:

    HTTP/1.1 202 Accepted
    Location: /operations/op-7f31
    Retry-After: 2

    {
      "operationId": "op-7f31",
      "status": "ACCEPTED"
    }

Client dùng mã thao tác để kiểm tra:

    GET /operations/op-7f31

Điểm quan trọng là dịch vụ phải tra cứu được kết quả theo danh tính ổn định đó. Khi client gửi lại cùng yêu cầu và cùng idempotency key, dịch vụ trả về kết quả đã ghi nhận hoặc trạng thái đang xử lý, thay vì thực hiện hiệu ứng nghiệp vụ lần thứ hai.

Một triển khai idempotency an toàn cần các thuộc tính sau:

1. **Phạm vi khóa rõ ràng:** khóa được gắn với người dùng hoặc tenant, loại thao tác và thời hạn lưu giữ phù hợp. Không để hai khách hàng khác nhau vô tình dùng chung một khóa.
2. **Ràng buộc nội dung:** lưu dấu vân tay của yêu cầu. Nếu cùng khóa nhưng payload khác, trả lỗi xung đột thay vì dùng lại kết quả không liên quan.
3. **Ghi nhận nguyên tử:** việc nhận diện khóa, tạo bản ghi thao tác và ghi nhận kết quả ban đầu phải được bảo vệ bằng giao dịch hoặc cơ chế đồng bộ tương đương. Hai request đến đồng thời không được cùng vượt qua bước kiểm tra trùng lặp.
4. **Lưu kết quả có thể phát lại:** lưu operation ID, trạng thái và phản hồi cần thiết để lần gửi lặp nhận cùng kết quả có ý nghĩa.
5. **Thời hạn lưu phù hợp:** không xóa khóa khi client vẫn có thể gửi lại yêu cầu hoặc khi kết quả còn cần cho đối soát. Thời hạn phải xét đến thời gian retry, thời gian xử lý và yêu cầu nghiệp vụ.

Ví dụ, nếu lần đầu tạo thanh toán đã thành công nhưng phản hồi bị mất, lần gửi lại cùng khóa phải trả về giao dịch đã tạo. Nếu client tạo khóa mới cho lần thử lại, dịch vụ có thể xem đó là một lệnh thanh toán mới và tạo hiệu ứng trùng lặp.

Idempotency làm cho việc gửi lặp an toàn trong phạm vi mà dịch vụ kiểm soát. Nó không tự động làm cho mọi hệ thống phụ thuộc có tính idempotent. Nếu dịch vụ gọi cổng thanh toán bên ngoài, cần truyền một mã tham chiếu ổn định sang cổng đó khi được hỗ trợ, hoặc xây dựng cơ chế đối soát trước khi thử lại.

## 4. Đọc trạng thái và bảo đảm nhất quán

Endpoint tra cứu trạng thái chỉ hữu ích nếu dữ liệu nó đọc có độ tin cậy phù hợp. Trong hệ thống dùng bản sao đọc, bản sao có thể chưa nhận được lần ghi mới. Client có thể vừa gửi yêu cầu, bị timeout, rồi truy vấn một replica đang trễ và nhận NOT_FOUND. Kết quả đó không chứng minh yêu cầu chưa từng được xử lý.

Khi tra cứu sau timeout, cần xác định rõ:

- **Nguồn dữ liệu có thẩm quyền:** trạng thái được đọc từ kho dữ liệu hoặc dịch vụ sở hữu thao tác, thay vì một bản sao có thể trễ mà không có chỉ báo.
- **Ngữ nghĩa đọc:** API có bảo đảm read-your-writes hay không; nếu đọc cuối cùng nhất quán, cần công bố khoảng trễ dự kiến và cách xử lý kết quả tạm thời.
- **Ý nghĩa của NOT_FOUND:** kết quả này có thể có nghĩa là chưa tiếp nhận, chưa đồng bộ đến replica hoặc bản ghi đã hết thời hạn lưu. Chỉ coi là chưa tiếp nhận khi hợp đồng API và nguồn đọc bảo đảm điều đó.
- **Tính nguyên tử giữa trạng thái và hiệu ứng:** trạng thái thành công phải gắn với việc ghi nhận hiệu ứng nghiệp vụ theo một ranh giới giao dịch rõ ràng.

Với thao tác quan trọng, dịch vụ có thể cung cấp operation registry được lưu bền vững và truy vấn nhất quán. Nếu quy trình kéo dài, API trả operation ID ngay khi đã ghi nhận yêu cầu, sau đó cập nhật trạng thái theo từng bước. Client có thể chờ có giới hạn, nhưng việc chờ hết hạn không làm mất danh tính thao tác.

Trong quy trình nhiều dịch vụ, không phải lúc nào cũng có một giao dịch phân tán bao trùm tất cả bước. Có thể dùng saga để ghi nhận tiến độ và hành động bù trừ. Ví dụ, nếu giữ chỗ thành công nhưng thu tiền thất bại cuối cùng, hệ thống phát hành hành động hủy giữ chỗ. Hành động bù trừ cũng cần idempotent, có trạng thái riêng và có thể được thử lại. Chỉ kết luận quy trình đã được khôi phục khi trạng thái của các bước và hành động bù trừ đã được đối soát.

## 5. Retry an toàn và kiểm soát tải

Retry giúp vượt qua lỗi tạm thời, nhưng retry thiếu kiểm soát có thể khuếch đại sự cố. Khi một dịch vụ đang quá tải, hàng loạt client cùng timeout rồi gửi lại ngay có thể tạo thêm tải, khiến thời gian phản hồi tăng và gây thêm timeout.

Một chính sách retry nên có:

- **Điều kiện thử lại:** chỉ thử lại lỗi được phân loại là tạm thời hoặc kết quả chưa xác định có thể được giải quyết an toàn bằng cùng operation ID/idempotency key.
- **Backoff tăng dần:** tăng khoảng chờ giữa các lần thử, thường kết hợp jitter để các client không đồng loạt gửi lại.
- **Giới hạn số lần và ngân sách retry:** đặt giới hạn theo request hoặc theo thời gian; khi hết ngân sách, chuyển sang tra cứu trạng thái hoặc trả kết quả chưa xác định có hướng dẫn tiếp theo.
- **Deadline tổng thể:** tổng thời gian thử lại và truy vấn phải nằm trong thời hạn nghiệp vụ chấp nhận được.
- **Phân loại lỗi:** lỗi xác thực hoặc dữ liệu không hợp lệ thường không nên retry; lỗi quá tải có thể cần backoff; timeout của thao tác có side effect cần tra cứu trước khi tạo thao tác mới.

Không phải thao tác nào cũng có thể gửi lặp an toàn. Một lệnh tăng số dư, gửi email hoặc tạo đơn hàng có thể tạo thêm hiệu ứng nếu xử lý hai lần. Với thao tác không có idempotency, client cần tra cứu hoặc đối soát trước khi thử lại. Nếu không có cách xác định kết quả, phải giữ trạng thái chưa biết và chuyển sang quy trình xử lý phù hợp, thay vì đoán rằng thao tác thất bại.

Đối với thông điệp bất đồng bộ, producer có thể phát lại sau khi không nhận được xác nhận. Consumer nên ghi nhận event ID đã xử lý cùng với thay đổi nghiệp vụ trong cùng ranh giới giao dịch, để thông điệp lặp không tạo hiệu ứng lặp. Mẫu transactional outbox giúp lưu sự kiện cùng giao dịch nghiệp vụ; publisher có thể gửi lặp, còn consumer deduplicate theo event ID. Cơ chế này tạo hiệu ứng xử lý một lần ở cấp nghiệp vụ trong phạm vi các ràng buộc đã thiết kế, dù việc truyền thông điệp vẫn có thể là ít nhất một lần.

## 6. Kiểm thử trạng thái không xác định

Kiểm thử cần tạo lỗi tại những ranh giới mà kết quả có thể đã thay đổi nhưng phản hồi chưa đến client. Chỉ kiểm thử trường hợp máy chủ từ chối yêu cầu hoặc trả HTTP 500 là chưa đủ, vì trường hợp nguy hiểm thường là thao tác đã commit nhưng client không biết.

Một quy trình kiểm thử có thể thực hiện theo các bước:

1. Chọn thao tác có side effect, xác định dữ liệu nguồn, các dịch vụ phụ thuộc và ranh giới commit.
2. Ghi lại trạng thái ban đầu, mã thao tác, trace ID và các chỉ số liên quan.
3. Chạy một yêu cầu bình thường để có đường cơ sở về kết quả và độ trễ.
4. Dùng fault injection đặt lỗi tại một điểm cụ thể, chẳng hạn cắt phản hồi sau commit, trì hoãn phản hồi vượt timeout hoặc làm gián đoạn kết nối đến dịch vụ phụ thuộc.
5. Quan sát điều client nhận được, sau đó truy vấn cùng operation ID và kiểm tra dữ liệu có thẩm quyền.
6. Gửi lại yêu cầu với cùng idempotency key, rồi xác minh số lượng hiệu ứng nghiệp vụ và kết quả trả về.
7. Khôi phục phụ thuộc hoặc nút bị lỗi, kiểm tra các bước đang chờ được tiếp tục hay đối soát đúng cách.
8. Thu thập bằng chứng, đối chiếu với SLI/SLO và lặp lại đủ lâu để phát hiện lỗi tích lũy hoặc retry storm.

Bảng dưới đây gợi ý các kịch bản trọng yếu:

| Kịch bản fault injection | Điều cần xác minh | Bằng chứng mong đợi |
| --- | --- | --- |
| Mất request trước khi dịch vụ nhận | Client có thể xác định yêu cầu chưa được tiếp nhận theo hợp đồng API | Không có operation record hoặc side effect; lần gửi hợp lệ sau đó tạo đúng một thao tác |
| Mất response sau khi commit | Timeout không tạo giao dịch thứ hai | Một bản ghi nghiệp vụ; lần retry cùng khóa trả kết quả cũ |
| Trì hoãn xử lý vượt client timeout | Thao tác vẫn được tra cứu trong khi đang chạy | Operation ID ổn định; trạng thái chuyển từ IN_PROGRESS sang kết quả cuối |
| Hai request cùng khóa đến đồng thời | Chỉ một thao tác nghiệp vụ được tạo | Một operation record và một hiệu ứng; các request nhận cùng danh tính kết quả |
| Cùng khóa nhưng payload khác | Không tái sử dụng kết quả cho yêu cầu khác | Lỗi xung đột có thể quan sát; dữ liệu gốc không bị thay đổi |
| Replica đọc bị trễ | Kết quả đọc cũ không bị nhầm là bằng chứng chưa xử lý | Chỉ báo nguồn đọc/độ trễ; tra cứu có thẩm quyền xác nhận trạng thái |
| Dịch vụ phụ thuộc mất kết nối giữa quy trình | Trạng thái trung gian được lưu và có thể tiếp tục hoặc bù trừ | Nhật ký bước, trạng thái saga, sự kiện và hành động bù trừ khớp nhau |
| Failover khi thao tác đang xử lý | Không mất bản ghi đã commit và không tạo hiệu ứng lặp sau phục hồi | Operation record, log giao dịch và dữ liệu sau failover được đối chiếu |
| Quá tải gây nhiều timeout | Retry không làm tải tăng mất kiểm soát | Retry rate, queue depth, latency, error rate và số thao tác trùng nằm trong ngưỡng |

### Các bất biến cần kiểm tra

Một bài kiểm thử đáng tin cậy cần kiểm tra các bất biến nghiệp vụ, không chỉ kiểm tra mã HTTP:

- Một idempotency key hợp lệ chỉ tạo tối đa một hiệu ứng nghiệp vụ trong phạm vi khóa.
- Mọi thao tác đã được xác nhận thành công đều có dữ liệu bền vững tương ứng.
- Retry cùng danh tính không làm thay đổi payload gốc hoặc tạo một operation ID mới ngoài hợp đồng.
- Trạng thái FAILED_FINAL không che giấu side effect chưa được đối soát.
- Khi hệ thống phục hồi, các bản ghi thao tác, sự kiện và dữ liệu nghiệp vụ hội tụ theo quy tắc đã công bố.
- Một thao tác đang UNKNOWN ở client vẫn có thể được tra cứu hoặc chuyển sang quy trình đối soát.

## 7. Đo lường SLI/SLO và bằng chứng phục hồi

Nếu chỉ đo tỷ lệ HTTP 2xx ở máy chủ, hệ thống có thể báo tốt dù người dùng thường xuyên gặp timeout. Ngược lại, nếu chỉ đếm timeout ở client là thất bại cuối cùng, số liệu có thể không phản ánh việc thao tác đã hoàn tất sau đó. Cần theo dõi cả trải nghiệm phía client và kết quả nghiệp vụ đã xác minh.

Các SLI hữu ích gồm:

| SLI | Cách quan sát | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ thao tác được giải quyết | Số thao tác đạt kết quả cuối trong thời hạn / tổng thao tác hợp lệ | Đo khả năng hoàn thành nghiệp vụ |
| Tỷ lệ kết quả chưa xác định | Số thao tác vẫn chưa thể kết luận sau ngưỡng thời gian / tổng thao tác | Đo lượng công việc cần đối soát |
| Tỷ lệ thao tác trùng | Số side effect trùng được phát hiện / tổng thao tác | Đo hiệu quả idempotency và deduplication |
| Độ trễ hoàn tất | Thời gian từ lúc tiếp nhận đến khi có kết quả cuối | Đo tốc độ xử lý end-to-end |
| Thời gian hội tụ sau lỗi | Thời gian để trạng thái giữa các thành phần khớp theo quy tắc | Đo khả năng phục hồi nhất quán |
| Tỷ lệ mất hoặc sai lệch dữ liệu | Số thao tác đã xác nhận nhưng thiếu hoặc sai dữ liệu sau đối soát | Đo tính toàn vẹn dữ liệu |

SLO cần nêu rõ cửa sổ đo, mẫu số, thời hạn hoàn tất và cách xử lý thao tác bị hủy hợp lệ. Ví dụ, một SLO có thể yêu cầu ít nhất 99,9% thao tác hợp lệ đạt trạng thái cuối trong 30 giây, đồng thời tỷ lệ thao tác trùng phải bằng 0 trong tập kiểm thử. Con số là mục tiêu minh họa; nhóm vận hành cần đặt ngưỡng dựa trên yêu cầu sản phẩm và dữ liệu đường cơ sở.

Khi kiểm thử failover hoặc khôi phục sau sự cố, cần lưu bằng chứng đủ để trả lời: thao tác đã được tiếp nhận chưa, dữ liệu nào đã commit, bước nào còn dang dở, sự kiện nào được phát lại và trạng thái cuối có khớp không. Có thể dùng:

- Trace ID, operation ID và idempotency key để nối log giữa client, gateway và các dịch vụ.
- Thời điểm tiếp nhận, bắt đầu xử lý, commit, phát sự kiện và hoàn tất.
- Bản ghi giao dịch, operation registry, outbox/inbox và audit log.
- Phiên bản dữ liệu, sequence number, offset hoặc watermark đồng bộ của replica.
- Kết quả đối soát trước và sau failover, gồm số lượng bản ghi và các bất biến nghiệp vụ.
- Thời gian phát hiện, thời gian khôi phục dịch vụ và thời gian giải quyết hết thao tác đang chờ.

RTO đo thời gian cần để khôi phục dịch vụ về mức hoạt động chấp nhận được. RPO mô tả lượng dữ liệu có thể mất theo mục tiêu khôi phục. Với bài kiểm thử này, cần xác minh cả hai khía cạnh: dịch vụ có thể tiếp nhận và giải quyết lại thao tác trong mục tiêu RTO hay không; các thao tác đã được xác nhận commit có còn nguyên vẹn trong giới hạn RPO hay không. Một client timeout không tự chứng minh đã mất dữ liệu, cũng không chứng minh dữ liệu đã được lưu. Chỉ đối chiếu bản ghi bền vững và trạng thái sau phục hồi mới cung cấp bằng chứng.

## 8. Những lỗi thiết kế thường gặp

- **Coi timeout là thất bại:** client tạo yêu cầu mới và gây side effect trùng. Hãy giữ operation ID và tra cứu kết quả.
- **Tạo idempotency key mới mỗi lần retry:** dịch vụ không nhận ra các lần gửi thuộc cùng một ý định nghiệp vụ. Hãy tạo khóa một lần cho một thao tác logic.
- **Đọc trạng thái từ replica trễ mà không xét ngữ nghĩa:** NOT_FOUND tạm thời bị coi là chưa xử lý. Hãy dùng nguồn có thẩm quyền hoặc công bố rõ tính nhất quán của endpoint.
- **Trả thành công trước khi ghi bền vững:** client nhận xác nhận nhưng failover làm mất trạng thái. Hãy xác định ranh giới commit và chỉ xác nhận theo cam kết đó.
- **Đánh dấu thất bại khi một bước phụ thuộc timeout:** quy trình có thể đã hoàn tất một phần. Hãy lưu trạng thái từng bước và thiết kế retry hoặc hành động bù trừ.
- **Retry đồng loạt, không giới hạn:** tải tăng đúng lúc hệ thống yếu nhất. Hãy dùng backoff, jitter, deadline và retry budget.
- **Xóa bản ghi dedup quá sớm:** một yêu cầu cũ được gửi lại sau khi khóa hết hạn và tạo hiệu ứng mới. Hãy đặt thời hạn lưu dựa trên vòng đời retry và nghĩa vụ đối soát.

## 9. Bài tập vận dụng

Một dịch vụ đặt vé nhận yêu cầu giữ chỗ và trừ tiền. Dịch vụ đã ghi nhận thanh toán, nhưng client bị timeout trước khi nhận phản hồi. Sau đó, client gửi lại yêu cầu và hệ thống đang có replica đọc bị trễ.

Hãy thiết kế kịch bản kiểm thử và trả lời:

1. Client cần lưu những định danh nào trước lần gửi đầu tiên để có thể truy vấn và retry an toàn?
2. Khi truy vấn trả NOT_FOUND từ replica trễ, cần kiểm tra nguồn dữ liệu hoặc bằng chứng nào trước khi kết luận thao tác chưa được tiếp nhận?
3. Nếu retry cùng idempotency key, dịch vụ phải trả về kết quả nào? Nếu payload khác nhưng dùng lại khóa thì sao?
4. Cần tiêm lỗi ở đâu để chứng minh phản hồi có thể mất sau commit mà không tạo lần trừ tiền thứ hai?
5. Sau failover, cần đối chiếu những bản ghi và chỉ số nào để xác nhận thao tác đã phục hồi trong mục tiêu RTO/RPO?

Một lời giải tốt phải chỉ ra được ranh giới commit, nguồn trạng thái có thẩm quyền, cách ngăn side effect trùng và bằng chứng xác minh sau phục hồi. Nếu không thể kết luận ngay, hệ thống cần giữ trạng thái chưa xác định, tiếp tục tra cứu hoặc chuyển sang đối soát có kiểm soát.

## Kết luận

Timeout và mất phản hồi tạo ra khoảng trống thông tin giữa client và trạng thái thực tế của hệ thống. Để xử lý khoảng trống đó, cần một danh tính thao tác ổn định, cơ chế idempotency, endpoint tra cứu có ngữ nghĩa nhất quán, retry có giới hạn và khả năng đối soát quy trình nhiều bước. Kiểm thử phải chủ động làm mất phản hồi sau commit, tạo request lặp, gây trễ replica và thực hiện failover; sau đó xác minh bất biến dữ liệu, SLI/SLO và bằng chứng khôi phục. Khi đó, trạng thái chưa biết được quản lý như một tình huống có thể quan sát và giải quyết, thay vì trở thành nguyên nhân gây giao dịch trùng hoặc sai lệch dữ liệu.
