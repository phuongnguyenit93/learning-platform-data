# Thông báo trạng thái suy giảm mà không báo thành công sai

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), hệ thống có thể tiếp tục phản hồi khi một dependency lỗi, một chức năng bị tắt hoặc dữ liệu chưa đồng bộ. Đây là hành vi suy giảm có kiểm soát. Tuy nhiên, nếu API hoặc giao diện báo “thành công” trong khi giao dịch mới chỉ được tiếp nhận, một bước quan trọng chưa hoàn tất hoặc dữ liệu đang ở trạng thái chưa xác định, người dùng và hệ thống gọi có thể đưa ra quyết định sai. Một thông báo rõ ràng phải phản ánh đúng kết quả nghiệp vụ tại thời điểm trả lời.

Bài học này hướng dẫn cách mô hình hóa trạng thái nghiệp vụ khi hệ thống suy giảm, phân biệt tiếp nhận yêu cầu với hoàn tất công việc, thông báo rõ chức năng bị giới hạn và dữ liệu có thể đã cũ, thiết kế retry an toàn, rồi kiểm chứng bằng fault injection. Trọng tâm là giữ sự trung thực của phản hồi trong khi hệ thống vẫn có thể cung cấp fallback, xử lý bất đồng bộ hoặc tiếp tục một phần hành trình.

Sau bài học, bạn có thể:

- Phân biệt thành công kỹ thuật, tiếp nhận yêu cầu và hoàn tất nghiệp vụ.
- Thiết kế trạng thái cho giao dịch đang chờ, hoàn tất một phần, suy giảm, thất bại hoặc chưa xác định.
- Trả thông tin rõ ràng qua API, giao diện, thông báo và sự kiện.
- Công bố giới hạn của fallback, dữ liệu cũ và chức năng tạm thời không khả dụng.
- Quy định retry, idempotency, polling và reconciliation để tránh thao tác lặp.
- Đo tỷ lệ hoàn tất thực tế thay vì chỉ đếm phản hồi HTTP thành công.
- Xây dựng kịch bản kiểm thử khi dependency, queue hoặc pipeline xử lý bị lỗi.

## 1. Vì sao thông báo sai thành công là rủi ro độ tin cậy?

Một hệ thống có thể vẫn trả lời request dù chưa đạt được mục tiêu mà người dùng yêu cầu. Ví dụ:

- API đặt hàng trả HTTP 200 ngay sau khi ghi nhận yêu cầu, nhưng chưa có đơn hàng được tạo.
- Cổng thanh toán timeout; hệ thống không biết nhà cung cấp đã thu tiền hay chưa, nhưng giao diện vẫn hiển thị “Thanh toán thành công”.
- Dịch vụ tìm kiếm trả dữ liệu từ cache cũ nhưng không thông báo thời điểm cập nhật.
- Dịch vụ gửi thông báo không khả dụng; đơn hàng đã được ghi nhận nhưng giao diện nói “Đơn hàng và email xác nhận đã gửi thành công”.
- Một quy trình gồm nhiều bước hoàn tất bước đầu nhưng thất bại ở bước sau; phản hồi chỉ hiển thị thành công chung chung.

Những tình huống này làm sai kỳ vọng và có thể gây hậu quả thứ cấp. Người dùng thử thanh toán lần nữa, hệ thống tạo giao dịch trùng; nhân viên vận hành tin rằng đơn đã hoàn tất; hệ thống gọi bỏ qua việc kiểm tra trạng thái; hoặc một dashboard báo tỷ lệ thành công cao trong khi kết quả nghiệp vụ thực tế đang giảm.

Trong kiểm thử độ tin cậy, cần đánh giá hai điều độc lập:

1. **Khả năng duy trì dịch vụ:** hệ thống còn nhận yêu cầu, trả dữ liệu hoặc cung cấp chức năng thay thế hay không?
2. **Độ chính xác của thông tin trạng thái:** phản hồi có nói đúng điều đã hoàn tất, điều đang chờ và điều chưa thể xác minh hay không?

Một hệ thống có thể suy giảm nhưng vẫn đáng tin cậy nếu thông báo chính xác và bảo toàn dữ liệu. Ngược lại, một hệ thống vẫn trả HTTP 2xx nhưng báo sai kết quả nghiệp vụ có thể gây rủi ro lớn hơn một lỗi được thông báo rõ ràng.

## 2. Phân biệt thành công kỹ thuật và thành công nghiệp vụ

HTTP response thành công chỉ mô tả kết quả của request ở một lớp giao tiếp. Nó không tự động chứng minh toàn bộ mục tiêu nghiệp vụ đã hoàn tất.

Hãy phân biệt các mốc sau:

- **Request received:** hệ thống đã nhận request.
- **Accepted:** hệ thống đã chấp nhận trách nhiệm xử lý, có thể trả mã định danh để tra cứu.
- **Processing:** công việc đang được thực hiện.
- **Committed:** thay đổi cốt lõi đã được ghi nhận bền vững theo quy tắc nghiệp vụ.
- **Completed:** toàn bộ điều kiện hoàn tất đã được đáp ứng.
- **Partially completed:** một số phần đã hoàn tất, một số phần còn thiếu hoặc thất bại.
- **Unknown:** hệ thống chưa xác minh được kết quả cuối, chẳng hạn mất kết nối sau khi gửi lệnh đến dependency.
- **Failed:** hệ thống xác định công việc không hoàn tất và không còn tiếp tục tự động theo luồng hiện tại.

Ví dụ, khi người dùng đặt hàng, việc API nhận request không đồng nghĩa đơn đã được tạo. Đơn được ghi nhận có thể là kết quả cốt lõi; gửi email, cập nhật gợi ý hoặc đồng bộ search index có thể là bước phụ xử lý sau. Phản hồi cần nói rõ đơn đã được tạo hay chỉ đang chờ xử lý, và các bước phụ có bị trì hoãn hay không.

| Mốc | Điều hệ thống biết | Cách diễn đạt phù hợp |
|---|---|---|
| Request đã đến gateway | Request được nhận ở lớp giao tiếp | “Đã nhận yêu cầu” |
| Đã tạo tác vụ bền vững | Công việc có mã theo dõi, sẽ được xử lý sau | “Yêu cầu đang chờ xử lý” |
| Đã ghi đơn hàng | Đơn đã tồn tại và có thể tra cứu | “Đặt hàng thành công” |
| Đơn đã ghi nhưng thông báo lỗi | Kết quả cốt lõi hoàn tất, bước phụ chưa xong | “Đơn đã được tạo; thông báo xác nhận đang bị trì hoãn” |
| Thanh toán timeout, chưa đối soát | Chưa biết nhà cung cấp đã xử lý hay chưa | “Chưa xác định được kết quả thanh toán; vui lòng kiểm tra trạng thái trước khi thử lại” |
| Quy trình thất bại có xác nhận | Không hoàn tất theo chính sách | “Không thể hoàn tất yêu cầu” |

Không nên dùng một cờ boolean success duy nhất cho mọi tầng. Trạng thái giao tiếp, trạng thái công việc, trạng thái nghiệp vụ và trạng thái các bước phụ cần được phân biệt.

## 3. Xây dựng mô hình trạng thái nghiệp vụ rõ ràng

Trước khi viết thông báo, hãy định nghĩa trạng thái mà hệ thống có thể ở đó và điều kiện chuyển trạng thái. Trạng thái phải có ý nghĩa với người dùng và có thể được xác minh từ dữ liệu bền vững.

Một mô hình tham khảo:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| ACCEPTED | Yêu cầu đã được lưu để xử lý | Trả operation ID và hướng dẫn tra cứu |
| IN_PROGRESS | Công việc đang được thực hiện | Hiển thị đang xử lý, không yêu cầu gửi lại |
| SUCCEEDED | Điều kiện hoàn tất cốt lõi đã đạt | Hiển thị kết quả và mã tham chiếu |
| SUCCEEDED_WITH_DEGRADATION | Kết quả cốt lõi đạt, một chức năng phụ đang suy giảm | Nêu rõ phần đã xong và phần bị trì hoãn |
| PARTIALLY_COMPLETED | Một số bước đã xong, các bước khác chưa hoàn tất | Liệt kê phần hoàn tất, phần còn chờ và bước tiếp theo |
| FAILED | Đã xác định yêu cầu không hoàn tất | Nêu lỗi có thể hành động và cách thử lại nếu an toàn |
| UNKNOWN | Chưa xác định được kết quả cuối | Yêu cầu tra cứu hoặc đối soát; tránh gửi lặp |
| RECONCILIATION_REQUIRED | Cần đối soát dữ liệu hoặc dependency trước khi xác nhận | Giữ trạng thái chưa kết luận và chuyển quy trình kiểm tra |

Tùy sản phẩm, có thể gộp hoặc tách trạng thái. Điều quan trọng là trạng thái phải loại bỏ sự mơ hồ giữa “đã nhận”, “đã xử lý” và “đã hoàn tất”.

### 3.1 Mô hình chuyển trạng thái

Một luồng bất đồng bộ có thể diễn ra như sau:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> SUCCEEDED_WITH_DEGRADATION
    IN_PROGRESS --> PARTIALLY_COMPLETED
    IN_PROGRESS --> FAILED
    IN_PROGRESS --> UNKNOWN
    UNKNOWN --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> SUCCEEDED
    RECONCILIATION_REQUIRED --> FAILED
    RECONCILIATION_REQUIRED --> UNKNOWN
    PARTIALLY_COMPLETED --> IN_PROGRESS
    PARTIALLY_COMPLETED --> SUCCEEDED
~~~

Không phải mọi trạng thái đều được phép chuyển trực tiếp sang mọi trạng thái khác. Ví dụ, một giao dịch đã được xác nhận thành công không nên quay về FAILED chỉ vì email gửi sau đó bị lỗi. Trạng thái giao dịch cốt lõi và trạng thái tác vụ phụ cần có vòng đời riêng.

### 3.2 Định nghĩa điều kiện hoàn tất

Mỗi hành trình cần có điều kiện hoàn tất cụ thể. Với đơn hàng, có thể yêu cầu:

- mã đơn được ghi bền vững;
- trạng thái đơn có thể tra cứu;
- kết quả thanh toán được xác định theo chính sách;
- số lượng tồn kho được giữ hoặc trừ đúng;
- các bước bắt buộc khác đã hoàn tất.

Gửi email xác nhận có thể là bước phụ, tùy cam kết sản phẩm. Nếu bước này lỗi, đơn hàng vẫn có thể được xác nhận thành công nhưng phản hồi phải nói rõ thông báo chưa được gửi.

Với quy trình thanh toán, điều kiện thành công có thể yêu cầu xác nhận từ nhà cung cấp hoặc một trạng thái giao dịch đã được ghi nhận chắc chắn. Nếu request timeout và hệ thống không biết nhà cung cấp đã thực hiện giao dịch chưa, trạng thái phải là UNKNOWN hoặc RECONCILIATION_REQUIRED, không được tự chuyển thành FAILED hay SUCCEEDED.

### 3.3 Tách trạng thái chính và trạng thái phụ

Một đối tượng nghiệp vụ có thể có trạng thái tổng thể cùng trạng thái từng bước. Ví dụ:

| Thành phần của đơn | Trạng thái |
|---|---|
| Ghi nhận đơn | SUCCEEDED |
| Thanh toán | SUCCEEDED |
| Giữ tồn kho | SUCCEEDED |
| Gửi email | PENDING |
| Cập nhật search index | DELAYED |

Trạng thái tổng thể có thể là SUCCEEDED_WITH_DEGRADATION nếu quy tắc sản phẩm xác định email và search index là bước phụ. Nếu một bước bắt buộc chưa xong, không được gán trạng thái thành công cuối cùng.

## 4. Thiết kế phản hồi API trung thực

API cần trả cả thông tin giao tiếp và trạng thái nghiệp vụ. Hệ thống gọi phải biết request đã được tiếp nhận hay kết quả đã hoàn tất, có thể retry hay cần tra cứu trước.

### 4.1 Chọn HTTP status phù hợp

Một số nguyên tắc thường dùng:

- **200 OK:** request đã được xử lý và phản hồi thể hiện kết quả hiện tại. Chỉ dùng thông điệp thành công nếu điều kiện nghiệp vụ tương ứng thực sự đạt.
- **201 Created:** tài nguyên mới đã được tạo. Phản hồi nên có định danh và đường dẫn tra cứu.
- **202 Accepted:** request đã được chấp nhận để xử lý bất đồng bộ; chưa khẳng định công việc đã hoàn tất.
- **4xx:** request hoặc điều kiện từ phía client không đáp ứng, chẳng hạn dữ liệu không hợp lệ hoặc không được phép.
- **503 Service Unavailable:** dịch vụ hiện không thể xử lý request; có thể kèm Retry-After nếu có thể xác định thời gian chờ phù hợp.
- **504 Gateway Timeout:** gateway hoặc proxy không nhận được phản hồi kịp thời từ upstream. Timeout không tự chứng minh thao tác ở upstream chưa xảy ra.

Mã HTTP cần phản ánh ngữ nghĩa của request ở lớp API. Với công việc đã được ghi nhận bền vững và đang chờ xử lý, 202 thường phù hợp hơn việc trả 200 với thông điệp “đã hoàn tất”. Nếu tài nguyên đơn hàng đã được tạo, 201 có thể phù hợp dù một bước phụ như gửi email còn chờ. Body cần nêu rõ trạng thái của bước phụ.

Không nên dùng 206 Partial Content để biểu diễn một nghiệp vụ hoàn tất một phần. 206 có ngữ nghĩa HTTP về phản hồi một phần nội dung theo range request. Với nghiệp vụ một phần, hãy biểu diễn trạng thái trong schema phản hồi phù hợp.

### 4.2 Schema phản hồi có trạng thái

Một phản hồi nên có cấu trúc ổn định, chẳng hạn:

~~~json
{
  "operation_id": "op-73b2",
  "business_status": "SUCCEEDED_WITH_DEGRADATION",
  "outcome": {
    "order_id": "ord-2048",
    "order_created": true
  },
  "degradation": {
    "active": true,
    "features": [
      {
        "name": "email_confirmation",
        "status": "PENDING",
        "message": "Email xác nhận đang được gửi lại."
      }
    ]
  },
  "next_action": {
    "type": "NONE",
    "status_url": "/operations/op-73b2"
  },
  "updated_at": "2026-12-10T04:15:00Z"
}
~~~

Đây là ví dụ minh họa. Trường và tên trạng thái cần thống nhất trong API thực tế. Một schema tốt nên phân biệt:

- định danh thao tác và tài nguyên nghiệp vụ;
- trạng thái nghiệp vụ hiện tại;
- kết quả đã xác nhận;
- phần suy giảm hoặc bước chưa hoàn tất;
- hành động tiếp theo mà client được phép thực hiện;
- thời điểm cập nhật và mã tương quan;
- khả năng retry hoặc thời gian chờ nếu có.

Không đưa thông tin nhạy cảm nội bộ như hostname, stack trace, secret hoặc chi tiết bảo mật vào thông báo cho người dùng. Thông tin chẩn đoán đầy đủ có thể được lưu trong log và trace với quyền truy cập phù hợp.

### 4.3 Trường hợp kết quả chưa xác định

Timeout là một tình huống quan trọng. Client không nhận phản hồi không có nghĩa server không thực hiện thao tác. Server có thể đã gửi yêu cầu thanh toán, nhà cung cấp đã xử lý, nhưng phản hồi bị mất trên đường về.

Phản hồi hoặc trạng thái tra cứu cần thể hiện điều này:

~~~json
{
  "operation_id": "op-91c4",
  "business_status": "UNKNOWN",
  "outcome": {
    "payment_status": "PENDING_RECONCILIATION"
  },
  "message": "Chưa xác định được kết quả thanh toán.",
  "next_action": {
    "type": "CHECK_STATUS",
    "status_url": "/operations/op-91c4",
    "do_not_resubmit": true
  }
}
~~~

Điểm quan trọng là không yêu cầu client gửi lại thao tác thanh toán như một request mới khi kết quả cũ chưa rõ. Client nên tra cứu operation ID hoặc sử dụng cùng idempotency key theo hợp đồng API.

## 5. Thông báo suy giảm trên giao diện người dùng

Thông báo cho người dùng cần trả lời ba câu hỏi:

1. Điều gì đã hoàn tất?
2. Điều gì đang bị giới hạn, chậm hoặc chưa xác định?
3. Người dùng nên làm gì tiếp theo?

Thông báo nên ngắn gọn, đúng sự thật và có hành động phù hợp. Tránh dùng thông báo thành công chung cho một quy trình chỉ mới hoàn thành một phần.

| Tình huống | Thông báo nên dùng | Hành động tiếp theo |
|---|---|---|
| Đơn đã tạo, email đang chờ | “Đơn hàng đã được tạo. Email xác nhận đang bị trì hoãn; bạn có thể xem đơn trong tài khoản.” | Xem đơn; không đặt lại |
| Thanh toán chưa xác định | “Chưa xác định được kết quả thanh toán. Vui lòng kiểm tra trạng thái giao dịch trước khi thử lại.” | Kiểm tra trạng thái |
| Dữ liệu tìm kiếm cũ | “Kết quả có thể chưa phản ánh các cập nhật mới nhất.” | Làm mới hoặc mở bản ghi nguồn |
| Một tính năng phụ tạm ngừng | “Chức năng gợi ý hiện chưa khả dụng; bạn vẫn có thể tiếp tục đặt hàng.” | Tiếp tục luồng chính |
| Yêu cầu đang xử lý | “Yêu cầu đã được tiếp nhận và đang xử lý.” | Theo dõi mã yêu cầu |
| Một phần quy trình thất bại | “Tài liệu đã tải lên, nhưng bước xác minh chưa hoàn tất.” | Chờ kiểm tra hoặc xem trạng thái |

### 5.1 Nêu rõ phạm vi suy giảm

Không nên chỉ hiển thị “Hệ thống đang gặp sự cố” nếu người dùng vẫn có thể thực hiện một số chức năng. Hãy nói rõ chức năng nào bị ảnh hưởng và chức năng nào vẫn dùng được.

Ví dụ:

- “Tra cứu lịch sử hoạt động bình thường. Báo cáo mới có thể cập nhật chậm.”
- “Bạn có thể tạo đơn hàng. Việc gửi thông báo qua email đang bị trì hoãn.”
- “Chế độ xem đang sử dụng dữ liệu cập nhật lúc 14:30.”
- “Không thể xác nhận thanh toán lúc này. Đơn chưa được xác nhận; vui lòng kiểm tra trạng thái trước khi thao tác lại.”

Thông tin “chức năng vẫn dùng được” cũng cần được kiểm chứng. Không khuyến khích người dùng tiếp tục một luồng nếu nó có thể tạo ra giao dịch không thể đối soát.

### 5.2 Gắn nhãn dữ liệu cũ hoặc dữ liệu thay thế

Nếu hệ thống trả dữ liệu từ cache, replica chậm hoặc snapshot cũ, hãy công bố mức độ mới của dữ liệu khi điều đó ảnh hưởng quyết định.

Có thể cung cấp:

- thời điểm dữ liệu được cập nhật gần nhất;
- nhãn “dữ liệu có thể chưa mới nhất”;
- nguồn dữ liệu đang dùng;
- trạng thái đồng bộ;
- cách làm mới hoặc mở bản ghi chính.

Fallback bằng dữ liệu cũ có thể giữ trải nghiệm đọc, nhưng không được trình bày như dữ liệu thời gian thực. Với các thao tác nhạy cảm như số dư, tồn kho hoặc trạng thái thanh toán, cần xác định rõ liệu dữ liệu cũ có được phép dùng để quyết định hay chỉ được hiển thị tham khảo.

### 5.3 Không che giấu bước chưa hoàn tất

Một quy trình nhiều bước nên hiển thị tiến độ theo từng phần nếu người dùng cần biết. Ví dụ, tải tệp thành công nhưng quét an toàn còn chờ thì không nên ghi “Tệp đã sẵn sàng sử dụng”. Có thể ghi “Đã tải tệp; đang kiểm tra trước khi cho phép truy cập”.

Thông báo phải thay đổi khi trạng thái thực tế thay đổi. Không giữ nhãn “Đang xử lý” mãi sau khi tác vụ đã thất bại hoặc bị đưa vào hàng đợi cần can thiệp.

## 6. Retry an toàn và tránh tạo tác động lặp

Thông báo sai trạng thái thường dẫn đến retry không an toàn. Khi client không biết thao tác đã xảy ra hay chưa, gửi lại có thể tạo bản ghi hoặc tác động trùng.

### 6.1 Idempotency key

Idempotency key giúp nhận diện các lần gửi lại cùng một thao tác logic. Server lưu key cùng kết quả hoặc trạng thái của thao tác. Khi nhận lại cùng key, server trả trạng thái đã lưu hoặc kết quả hiện tại thay vì thực hiện tác động mới.

Một hợp đồng API cần quy định:

- client tạo và gửi key cho thao tác có thể gây tác động;
- key được gắn với phạm vi người dùng hoặc tài nguyên phù hợp;
- server lưu key bền vững trong thời hạn đã định;
- cùng key và cùng nội dung được xem là cùng một thao tác;
- cùng key nhưng payload khác phải bị từ chối hoặc xử lý theo quy tắc rõ;
- thời hạn lưu key phải dài hơn cửa sổ retry và đối soát cần thiết.

Idempotency không có nghĩa mọi lỗi đều có thể retry ngay. Nếu kết quả đang UNKNOWN, hệ thống cần tra cứu hoặc tiếp tục cùng operation trước khi cho phép một thao tác mới.

### 6.2 Retry-After và backoff

Khi hệ thống từ chối tạm thời, có thể cung cấp Retry-After nếu biết thời điểm thử lại phù hợp. Client nên dùng exponential backoff và jitter để tránh nhiều client đồng loạt retry.

Phân biệt:

- **Retry an toàn:** thao tác idempotent hoặc server có thể nhận diện cùng operation.
- **Retry có điều kiện:** cần tra cứu trạng thái hoặc đối soát trước.
- **Không retry:** lỗi dữ liệu đầu vào, quyền truy cập hoặc điều kiện nghiệp vụ cần người dùng sửa.
- **Retry sau thời gian chờ:** dependency đang quá tải hoặc circuit breaker đang mở.

Không khuyến khích retry vô hạn. Giới hạn số lần, tổng thời gian và ngân sách retry; ghi nhận khi thao tác cần can thiệp thủ công.

### 6.3 Polling và callback

Với tác vụ bất đồng bộ, client có thể tra cứu operation ID hoặc nhận callback/webhook khi trạng thái thay đổi. API cần quy định:

- URL trạng thái và quyền truy cập;
- khoảng polling tối thiểu hoặc Retry-After;
- trạng thái cuối và trạng thái có thể tiếp tục;
- thời hạn giữ operation record;
- xác thực callback và chống xử lý trùng;
- cách client xử lý callback đến trễ hoặc sai thứ tự.

Không trả 202 rồi để client không có cách biết công việc đã hoàn tất hay thất bại. Operation status cần được lưu bền vững và có thể truy vấn.

## 7. Xử lý suy giảm ở quy trình nhiều bước

Một hành trình nhiều bước có thể có các kết quả khác nhau. Cần xác định bước nào là bắt buộc, bước nào có thể trì hoãn, bước nào có thể bù trừ và bước nào cần đối soát.

Ví dụ quy trình tạo đơn:

1. Kiểm tra dữ liệu và tồn kho.
2. Ghi nhận đơn ở trạng thái chờ.
3. Gửi yêu cầu thanh toán.
4. Xác nhận kết quả thanh toán.
5. Chuyển đơn sang trạng thái đã xác nhận.
6. Phát event để gửi thông báo và cập nhật hệ thống phụ.

Nếu bước 3 timeout, trạng thái thanh toán có thể UNKNOWN. Đơn không nên hiển thị là đã xác nhận. Hệ thống có thể giữ đơn ở trạng thái chờ đối soát và kiểm tra nhà cung cấp bằng transaction ID.

Nếu bước 4 thành công nhưng bước 6 thất bại, đơn có thể đã được xác nhận. Thông báo cần nói đơn đã được tạo, còn thông báo hoặc cập nhật hệ thống phụ đang chờ. Không đảo trạng thái đơn sang FAILED chỉ vì một tác vụ phụ thất bại.

### 7.1 Saga và compensation

Trong quy trình phân tán, saga có thể thực hiện các bước cục bộ và dùng compensation khi cần hoàn tác. Phản hồi nên phản ánh trạng thái của saga:

- đang chờ bước tiếp theo;
- một bước thất bại và đang chạy compensation;
- compensation hoàn tất;
- compensation thất bại và cần đối soát;
- toàn bộ quy trình hoàn tất.

Không tuyên bố đã hoàn tiền chỉ vì yêu cầu hoàn tiền được gửi. Chỉ xác nhận hoàn tiền khi trạng thái được ghi nhận theo tiêu chí đã thống nhất. Nếu nhà cung cấp chưa trả kết quả, hãy dùng trạng thái chờ.

### 7.2 Partial success có điều kiện

Một phần kết quả chỉ được gọi là thành công một phần khi hệ thống xác định được phần nào đã hoàn tất và phần nào chưa. Ví dụ, một yêu cầu nhập dữ liệu có 100 bản ghi, 97 bản ghi hợp lệ và 3 bản ghi bị từ chối. Phản hồi nên nêu số lượng và cung cấp chi tiết lỗi có thể tra cứu.

Nếu hệ thống chưa biết một bản ghi đã commit hay chưa do timeout, không tính nó vào nhóm thành công hoặc thất bại đã xác định. Đưa vào trạng thái chưa xác định và đối soát.

## 8. Đo lường thông báo và trạng thái trong SLI/SLO

Để tránh dashboard báo thành công sai, SLI cần đo kết quả nghiệp vụ cuối cùng và phân biệt các trạng thái trung gian.

Một số chỉ số hữu ích:

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Business completion rate | Số operation đạt trạng thái hoàn tất / số operation hợp lệ | Tỷ lệ mục tiêu thực sự đạt |
| Accepted-to-completed latency | Thời gian từ ACCEPTED đến trạng thái cuối | Độ trễ xử lý bất đồng bộ |
| Unknown outcome rate | Số operation ở UNKNOWN / tổng operation | Mức độ kết quả chưa xác định |
| Partial completion rate | Số operation hoàn tất một phần / tổng operation | Tần suất quy trình suy giảm |
| Degradation duration | Thời gian chức năng ở chế độ suy giảm | Mức kéo dài của suy giảm |
| Reconciliation backlog | Số operation cần đối soát và tuổi lớn nhất | Rủi ro giao dịch chưa rõ |
| False-success rate | Số phản hồi báo thành công nhưng điều kiện nghiệp vụ chưa đạt / số phản hồi báo thành công | Mức sai lệch trạng thái nghiêm trọng |
| Duplicate side-effect rate | Số tác động trùng sau retry hoặc replay | Hiệu quả idempotency và xử lý sự kiện |

SLO có thể áp dụng cho tỷ lệ hoàn tất, thời gian xử lý hoặc thời gian thông báo trạng thái. Ví dụ minh họa:

- Ít nhất 99,9% yêu cầu đặt hàng hợp lệ đạt trạng thái đã xác nhận hoặc được thông báo rõ trạng thái chưa xác định trong cửa sổ đo.
- 95% tác vụ được chấp nhận có trạng thái cuối trong vòng 30 giây.
- Không có phản hồi SUCCEEDED nếu điều kiện hoàn tất nghiệp vụ chưa được xác minh.
- Các operation UNKNOWN được đưa vào reconciliation trong giới hạn thời gian đã định.

Các con số phải dựa trên yêu cầu sản phẩm và năng lực thực tế. Một SLO chỉ đo tỷ lệ HTTP 2xx có thể khuyến khích hệ thống trả thành công quá sớm. Hãy phân loại phản hồi và đo outcome theo định nghĩa nghiệp vụ.

## 9. Quan sát và cảnh báo trạng thái suy giảm

Metric, log và trace cần liên kết được phản hồi người dùng với kết quả cuối cùng.

Ghi nhận tối thiểu:

- operation ID, business transaction ID và trace ID;
- trạng thái trước và sau mỗi bước;
- thời điểm tiếp nhận, commit, hoàn tất và đối soát;
- dependency và bước đang chờ;
- fallback được sử dụng và thời điểm dữ liệu của fallback;
- retry count, idempotency key reference và kết quả retry;
- lý do từ chối hoặc chuyển trạng thái UNKNOWN;
- trạng thái thông báo đã gửi đến client.

Cảnh báo nên tập trung vào những trạng thái có thể gây hậu quả:

- tỷ lệ UNKNOWN tăng;
- reconciliation backlog hoặc tuổi giao dịch chưa rõ vượt ngưỡng;
- phản hồi thành công không khớp trạng thái tài nguyên;
- tỷ lệ partial completion tăng;
- dữ liệu fallback quá cũ;
- callback hoặc notification bị trễ;
- số lần retry tăng và tạo tác động phụ.

Không ghi idempotency key bí mật, token hoặc dữ liệu cá nhân nhạy cảm vào log. Có thể ghi một fingerprint hoặc mã tham chiếu đã được thiết kế để truy vết an toàn.

## 10. Thiết kế kịch bản kiểm thử khi hệ thống suy giảm

Mỗi kịch bản cần có giả thuyết, fault, trạng thái mong đợi, thông báo mong đợi, hành động client và bằng chứng. Kiểm tra cả phía server lẫn phía người dùng.

| Kịch bản | Fault/điều kiện | Trạng thái đúng | Điều cần xác minh |
|---|---|---|---|
| Dependency chậm | Cổng thanh toán timeout | UNKNOWN hoặc PENDING_RECONCILIATION | Không báo thanh toán thành công/thất bại khi chưa biết |
| Email lỗi | Nhà cung cấp email không khả dụng | Đơn SUCCEEDED, email PENDING/DELAYED | Thông báo đơn đã tạo và email bị trì hoãn |
| Search index chậm | Consumer backlog tăng | Dữ liệu tìm kiếm DELAYED | Hiển thị thời điểm dữ liệu và không khẳng định realtime |
| Queue đầy | Worker không xử lý kịp | ACCEPTED chỉ khi công việc đã được lưu bền vững; nếu không thì REJECTED | Không trả accepted nếu request chưa được lưu |
| Một phần batch lỗi | Một số bản ghi hợp lệ, số khác bị từ chối | PARTIALLY_COMPLETED | Nêu số lượng và chi tiết từng nhóm |
| Mất phản hồi sau commit | Server đã commit nhưng response bị mất | Tra cứu cùng operation ID cho ra SUCCEEDED | Retry không tạo giao dịch trùng |
| Compensation chậm | Một bước saga lỗi, hoàn tác đang chạy | COMPENSATING hoặc RECONCILIATION_REQUIRED | Không báo quy trình đã rollback hoàn toàn trước xác nhận |
| Cache cũ | Nguồn chính không truy cập được | DEGRADED với freshness metadata | Người dùng biết dữ liệu không mới nhất |
| Restore sau sự cố | Một phần dữ liệu cần đối soát | UNKNOWN/RECONCILIATION_REQUIRED | Không mở lại hành trình với trạng thái giả định |

### 10.1 Kiểm tra phản hồi bất đồng bộ

1. Gửi một request hợp lệ.
2. Làm chậm worker để công việc chưa hoàn tất.
3. Xác minh API trả ACCEPTED/202 và operation ID.
4. Kiểm tra body không dùng từ “hoàn tất” hoặc “thành công” sai thời điểm.
5. Tra cứu operation status trong lúc chờ.
6. Cho worker hoàn tất hoặc thất bại.
7. Xác minh trạng thái cuối được cập nhật và client nhận được thông tin mới.

### 10.2 Kiểm tra timeout sau khi dependency có thể đã thực hiện tác động

1. Gửi thao tác có idempotency key.
2. Cho dependency thực hiện tác động nhưng làm mất phản hồi trả về.
3. Xác minh server chuyển sang UNKNOWN hoặc RECONCILIATION_REQUIRED.
4. Gửi lại cùng operation hoặc tra cứu trạng thái.
5. Đối soát với dependency bằng transaction reference.
6. Xác minh không phát sinh tác động lần hai và trạng thái cuối phản ánh đúng kết quả.

### 10.3 Kiểm tra fallback và dữ liệu cũ

1. Ghi nhận timestamp/version của dữ liệu nguồn.
2. Làm cho nguồn chính không khả dụng.
3. Cho hệ thống trả fallback nếu chính sách cho phép.
4. Xác minh phản hồi có nhãn degraded và thời điểm dữ liệu.
5. Kiểm tra chức năng ghi hoặc quyết định quan trọng có bị chặn nếu dữ liệu cũ không đủ an toàn.
6. Khôi phục nguồn chính và xác minh dữ liệu đồng bộ trở lại.

### 10.4 Kiểm tra partial completion

1. Tạo batch có nhiều mục với kết quả khác nhau.
2. Làm một nhóm xử lý thành công và một nhóm gặp lỗi có kiểm soát.
3. Xác minh response liệt kê đúng số lượng, định danh và trạng thái từng nhóm.
4. Thử lại phần lỗi bằng cơ chế idempotent.
5. Đối soát không có mục thành công bị xử lý lặp.
6. Xác minh batch chỉ chuyển sang trạng thái hoàn tất khi mọi điều kiện bắt buộc đạt.

## 11. Ví dụ tổng hợp: đơn hàng được tạo nhưng thanh toán chưa rõ

Giả sử người dùng xác nhận đơn hàng. Order API ghi nhận yêu cầu, tạo operation ID, rồi gọi cổng thanh toán. Cổng thanh toán có thể đã xử lý giao dịch nhưng phản hồi bị timeout.

**Phản hồi không phù hợp:** “Thanh toán thành công” hoặc “Thanh toán thất bại, vui lòng thử lại”. Cả hai đều khẳng định điều chưa được xác minh.

**Phản hồi phù hợp:** “Yêu cầu thanh toán đã được gửi nhưng chưa xác định được kết quả. Mã giao dịch của bạn là TX-2048. Vui lòng kiểm tra trạng thái trước khi thử lại.”

Luồng xử lý:

1. Server lưu operation và idempotency key.
2. Server gửi yêu cầu đến nhà cung cấp với external reference.
3. Request timeout; server lưu trạng thái UNKNOWN.
4. API trả operation ID và URL tra cứu, không báo thành công.
5. Reconciliation worker truy vấn trạng thái nhà cung cấp hoặc nhận callback đã xác thực.
6. Nếu nhà cung cấp xác nhận thanh toán, server cập nhật SUCCEEDED và xác nhận đơn theo quy tắc.
7. Nếu nhà cung cấp xác nhận không thanh toán, server cập nhật FAILED hoặc cho phép thử lại theo chính sách.
8. Nếu chưa thể xác minh, giữ trạng thái UNKNOWN và thông báo rõ việc đang đối soát.

Bằng chứng cần có: operation ID, idempotency reference, external transaction ID, log timeout, callback hoặc kết quả truy vấn, trạng thái database trước/sau và số tác động thanh toán. Kiểm tra rằng một lần timeout không dẫn đến hai lần thu tiền.

## 12. Tiêu chí đánh giá

Một bài kiểm thử thông báo suy giảm chỉ đạt khi nội dung và trạng thái phản ánh đúng dữ liệu thực tế.

| Tiêu chí | Điều kiện đạt |
|---|---|
| Tính chính xác | Không có thông báo hoàn tất khi điều kiện nghiệp vụ chưa đạt |
| Tính đầy đủ | Phần hoàn tất, phần đang chờ, phần lỗi và giới hạn được nêu rõ |
| Tính nhất quán | API, UI, event và operation status không mâu thuẫn |
| Khả năng hành động | Người dùng biết tra cứu, chờ, thử lại hoặc liên hệ hỗ trợ khi nào |
| Retry an toàn | Idempotency và trạng thái UNKNOWN ngăn tác động trùng |
| Dữ liệu fallback | Có freshness/version và giới hạn sử dụng |
| Khả năng truy vết | Có operation ID, trace và timeline trạng thái |
| Đo lường | SLI đo business outcome và false-success rate |
| Phục hồi | Trạng thái suy giảm được cập nhật sau khi dependency phục hồi |
| Đối soát | Giao dịch chưa rõ được xử lý theo chính sách và có bằng chứng |

Một lần thử không đạt nếu phản hồi báo SUCCEEDED nhưng bản ghi nghiệp vụ chưa tồn tại, trạng thái thanh toán chưa xác định hoặc bước bắt buộc chưa hoàn tất. Một lần thử cũng không đạt nếu UI hiển thị dữ liệu fallback như dữ liệu mới nhất mà không nêu giới hạn.

## 13. Sai lầm thường gặp

- **Dùng HTTP 200 như bằng chứng nghiệp vụ thành công:** mã HTTP chỉ mô tả kết quả giao tiếp. Đo và trả trạng thái nghiệp vụ riêng.
- **Trả 202 nhưng không có operation ID:** client không thể tra cứu tiến độ. Cung cấp định danh và endpoint trạng thái.
- **Gọi timeout là thất bại chắc chắn:** upstream có thể đã thực hiện tác động. Dùng UNKNOWN và reconciliation.
- **Dùng một cờ success cho cả quy trình:** bước phụ lỗi có thể làm sai trạng thái giao dịch chính. Tách trạng thái theo bước.
- **Thông báo fallback mà không nêu dữ liệu cũ:** người dùng có thể ra quyết định dựa trên thông tin lỗi thời. Hiển thị freshness và nguồn.
- **Cho retry ngay khi kết quả chưa rõ:** có thể tạo giao dịch trùng. Tra cứu hoặc dùng cùng idempotency key.
- **Giữ thông báo đang xử lý vô thời hạn:** người dùng không biết công việc đã thất bại hay cần can thiệp. Có timeout nghiệp vụ và trạng thái cuối/đối soát.
- **Dùng partial success không có chi tiết:** client không biết mục nào đã hoàn tất. Cung cấp trạng thái từng phần và mã tham chiếu.
- **API và UI dùng định nghĩa khác nhau:** dashboard hoặc client có thể hiểu cùng operation theo cách khác nhau. Dùng một mô hình trạng thái và schema thống nhất.
- **Chỉ kiểm tra câu chữ:** thông báo có thể nghe hợp lý nhưng không khớp dữ liệu thực. Kiểm thử cả trạng thái bền vững, event và side effect.

## 14. Checklist hoàn tất

Trước khi kết luận hệ thống thông báo suy giảm chính xác, hãy xác nhận:

- [ ] Đã định nghĩa rõ điều kiện hoàn tất cho từng hành trình quan trọng.
- [ ] Đã phân biệt accepted, in progress, succeeded, partial, failed và unknown.
- [ ] Trạng thái giao dịch chính được tách khỏi trạng thái tác vụ phụ.
- [ ] API phân biệt tiếp nhận yêu cầu với hoàn tất và cung cấp operation ID khi cần.
- [ ] UI nói rõ điều đã xong, điều bị giới hạn và hành động tiếp theo.
- [ ] Dữ liệu fallback có nhãn freshness/version và giới hạn sử dụng.
- [ ] Timeout sau khi gửi dependency không bị tự động coi là thất bại hoặc thành công.
- [ ] Retry có idempotency, backoff và quy tắc tra cứu trạng thái.
- [ ] Partial completion liệt kê phần hoàn tất và phần còn lại.
- [ ] SLI đo business completion, unknown outcome và false-success rate.
- [ ] API, UI, event và log có trạng thái nhất quán, cùng mã tương quan.
- [ ] Đã kiểm thử dependency timeout, queue backlog, mất response sau commit, fallback và reconciliation.
- [ ] Bằng chứng cho thấy không có giao dịch hoặc side effect bị nhân đôi.
- [ ] Báo cáo nêu rõ giới hạn và hành động khắc phục.

## Kết luận

Thông báo suy giảm đáng tin cậy phải phản ánh đúng trạng thái nghiệp vụ mà hệ thống đã xác minh. Việc phân biệt request được nhận, công việc đang xử lý, kết quả hoàn tất, thành công một phần và kết quả chưa xác định giúp người dùng cũng như hệ thống gọi chọn hành động an toàn. Khi API, giao diện và sự kiện cùng dùng một mô hình trạng thái, có operation ID, idempotency, reconciliation và SLI đo kết quả thực, hệ thống có thể tiếp tục cung cấp dịch vụ trong điều kiện suy giảm mà không báo thành công sai.

