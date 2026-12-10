# Quan hệ giữa tính đúng chức năng và hành vi khi gặp sự cố

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tính đúng chức năng trong điều kiện bình thường với độ tin cậy khi hệ thống gặp lỗi.
- Xác định các bất biến nghiệp vụ phải được giữ nguyên khi dịch vụ phụ thuộc chậm, ngừng hoạt động, trả dữ liệu cũ hoặc xử lý quá tải.
- Thiết kế kịch bản kiểm thử kết hợp fault injection, chạy dài hạn, failover và phục hồi.
- Chọn SLI/SLO phản ánh kết quả nghiệp vụ thực tế, đồng thời xác minh RTO, RPO và tính nhất quán dữ liệu sau sự cố.

## 1. Tính đúng chức năng vẫn phải được giữ khi hệ thống gặp sự cố

Kiểm thử chức năng thường xác minh rằng đầu vào hợp lệ tạo ra đầu ra đúng theo đặc tả. Ví dụ, khi khách hàng đặt một sản phẩm còn hàng và thanh toán thành công, hệ thống tạo đơn hàng với số lượng, giá và trạng thái chính xác.

Kiểm thử độ tin cậy mở rộng câu hỏi đó: điều gì xảy ra nếu cơ sở dữ liệu chậm, cổng thanh toán hết thời gian chờ, một vùng triển khai mất kết nối, hàng đợi tăng nhanh hoặc một nút bị dừng đột ngột? Hệ thống có thể tạm thời giảm khả năng phục vụ, nhưng vẫn phải bảo vệ dữ liệu và các quy tắc nghiệp vụ đã cam kết.

Một phản hồi HTTP `200 OK` chưa đủ chứng minh một yêu cầu thành công. Nếu yêu cầu tạo đơn trả về `200` nhưng đơn bị ghi hai lần, tồn kho âm hoặc khách hàng bị trừ tiền hai lần thì hệ thống đã xử lý sai chức năng trong điều kiện lỗi. Tương tự, một dịch vụ có thể vẫn trả lời yêu cầu nhưng trả dữ liệu cũ đến mức gây ra quyết định nghiệp vụ sai.

Vì vậy, kết quả kiểm thử độ tin cậy cần đánh giá đồng thời các khía cạnh sau:

| Khía cạnh | Câu hỏi cần xác minh | Ví dụ bằng chứng |
| --- | --- | --- |
| Tính đúng chức năng | Kết quả và trạng thái nghiệp vụ có đúng không? | Đơn hàng không chuyển sang `PAID` khi chưa xác nhận thanh toán. |
| Tính liên tục | Dịch vụ có tiếp tục phục vụ phần chức năng được phép không? | Đọc thông tin sản phẩm vẫn hoạt động khi dịch vụ gợi ý gặp lỗi. |
| Tính nhất quán và bền vững | Dữ liệu đã xác nhận có bị mất, nhân đôi hoặc mâu thuẫn không? | Không có hai giao dịch thu tiền cho cùng một mã yêu cầu. |
| Khả năng phục hồi | Sau khi lỗi được loại bỏ, dịch vụ và dữ liệu có trở về trạng thái hợp lệ không? | Hàng đợi được xử lý hết, các bản ghi được đối soát và SLO được khôi phục. |

Độ tin cậy không có nghĩa là mọi chức năng phải luôn hoạt động bất kể tình huống. Hệ thống có thể từ chối một thao tác không an toàn, trả lỗi có thể thử lại hoặc chuyển yêu cầu sang trạng thái chờ. Điều quan trọng là hành vi đó phải được xác định trước, có giới hạn rõ ràng và không phá vỡ bất biến nghiệp vụ.

## 2. Xác định hợp đồng hành vi khi có lỗi

Trước khi tạo thử nghiệm, hãy mô tả cách từng thành phần phản ứng với các dạng lỗi phổ biến. Không nên để hành vi khi có lỗi chỉ được quyết định ngẫu nhiên bởi thư viện mạng hoặc cấu hình mặc định.

| Tình huống | Hành vi cần kiểm tra | Rủi ro chức năng cần loại trừ |
| --- | --- | --- |
| Phụ thuộc hết thời gian chờ | Dừng chờ trong giới hạn, trả trạng thái chưa xác định hoặc lỗi có thể thử lại theo hợp đồng. | Coi thao tác chưa rõ kết quả là đã thành công; thực hiện lại gây tác dụng phụ trùng lặp. |
| Phụ thuộc trả lỗi `5xx` | Áp dụng retry có giới hạn, backoff và jitter nếu thao tác an toàn để thử lại. | Retry vô hạn làm tăng tải hoặc khuếch đại sự cố. |
| Mất kết nối giữa các dịch vụ | Dùng timeout, circuit breaker hoặc hàng đợi phù hợp; thông báo rõ phần chức năng bị ảnh hưởng. | Treo request, tạo trạng thái nghiệp vụ nửa chừng hoặc mất yêu cầu đã xác nhận. |
| Dữ liệu cũ hoặc replica chậm đồng bộ | Áp dụng chính sách nhất quán phù hợp với nghiệp vụ; từ chối quyết định khi dữ liệu không đủ tin cậy. | Dùng tồn kho cũ để bán vượt số lượng hoặc ghi đè cập nhật mới hơn. |
| Gửi lại cùng một yêu cầu | Nhận diện khóa idempotency hoặc mã giao dịch để xử lý an toàn. | Tạo đơn, trừ tiền hoặc phát hành quyền truy cập nhiều lần. |
| Quá tải | Giới hạn đồng thời, backpressure, xếp hàng có giới hạn hoặc từ chối sớm. | Hàng đợi tăng không giới hạn, hết tài nguyên và làm sập cả dịch vụ phụ thuộc. |
| Một nút hoặc vùng bị lỗi | Chuyển lưu lượng sang thành phần còn khỏe và kiểm tra trạng thái sau chuyển đổi. | Mất yêu cầu đã xác nhận, ghi đồng thời gây xung đột hoặc phục vụ từ bản dữ liệu không hợp lệ. |

Hợp đồng lỗi nên nêu rõ ít nhất: loại lỗi có thể xuất hiện, thời gian chờ tối đa, số lần thử lại, trạng thái trả về, cách người gọi tiếp tục, tác dụng phụ có thể đã xảy ra và cách đối soát kết quả chưa xác định.

### Suy giảm có kiểm soát

Một hệ thống có thể tiếp tục cung cấp chức năng cốt lõi khi chức năng phụ trợ lỗi. Chẳng hạn, trang sản phẩm vẫn hiển thị giá và thông tin hàng hóa khi dịch vụ gợi ý ngừng hoạt động. Đây là suy giảm có kiểm soát nếu phần dữ liệu hiển thị vẫn chính xác và người dùng được thông báo phù hợp.

Không phải chức năng nào cũng có thể dùng dữ liệu dự phòng. Nếu dịch vụ tồn kho không trả lời, hệ thống bán hàng có thể cần từ chối xác nhận đơn thay vì tự giả định còn hàng. Nếu dịch vụ thanh toán hết thời gian chờ, trạng thái đúng có thể là `PAYMENT_PENDING` hoặc `PAYMENT_UNKNOWN` cho đến khi đối soát xong, thay vì chuyển ngay sang `PAID` hay kết luận chắc chắn rằng thanh toán thất bại.

## 3. Bắt đầu từ các bất biến nghiệp vụ

Bất biến nghiệp vụ là điều kiện phải luôn đúng dù hệ thống hoạt động bình thường hay đang phục hồi. Đây là cơ sở để viết assertion trong kiểm thử độ tin cậy. Các bất biến cần cụ thể, quan sát được và có thể kiểm tra trên dữ liệu cuối cùng.

Với quy trình đặt hàng, một số bất biến có thể là:

1. Một khóa idempotency chỉ tạo tối đa một đơn hàng nghiệp vụ.
2. Một giao dịch thanh toán chỉ được ghi nhận thành công sau khi có bằng chứng xác nhận từ nhà cung cấp thanh toán.
3. Tổng số lượng đã giữ hoặc đã bán không vượt quá chính sách tồn kho.
4. Đơn hàng không chuyển từ trạng thái cuối cùng trở lại trạng thái trước đó nếu không có một quy trình bù trừ được định nghĩa.
5. Mỗi sự kiện nghiệp vụ được xử lý theo ngữ nghĩa đã chọn; nếu hệ thống cho phép giao nhận ít nhất một lần thì consumer phải chịu được sự kiện trùng.
6. Mọi thao tác đã được xác nhận thành công phải tồn tại sau failover trong giới hạn RPO đã cam kết.

Ví dụ, trạng thái đơn hàng có thể được mô hình hóa như sau:

```text
CREATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_PENDING ------> PAYMENT_UNKNOWN
   |                           |
   v                           v
PAID <------------------- RECONCILIATED
   |
   v
FULFILLMENT_PENDING

Các nhánh thất bại có thể dẫn đến CANCELLED hoặc COMPENSATION_PENDING,
tùy theo việc tồn kho và thanh toán đã phát sinh tác dụng phụ hay chưa.
```

Sơ đồ trạng thái thực tế phải theo hợp đồng của sản phẩm. Ví dụ trên nhấn mạnh rằng timeout không tự động đồng nghĩa với thanh toán thất bại: nhà cung cấp có thể đã xử lý giao dịch nhưng phản hồi không đến được hệ thống của chúng ta. Bởi vậy, cần có bước đối soát trước khi thử lại một thao tác có thể thu tiền.

Khi viết assertion, hãy kiểm tra cả phản hồi đồng bộ lẫn trạng thái lưu trữ và tác dụng phụ. Một kiểm tra chỉ đọc nội dung response sẽ bỏ sót nhiều lỗi phân tán.

## 4. Dùng SLI và SLO để đo cả kết quả nghiệp vụ

SLI (Service Level Indicator) là chỉ số đo một khía cạnh chất lượng dịch vụ. SLO (Service Level Objective) là mục tiêu đặt ra cho chỉ số đó trong một khoảng thời gian. Với kiểm thử độ tin cậy, SLI cần phản ánh việc người dùng nhận được kết quả đúng, thay vì chỉ đo tiến trình còn sống hoặc endpoint còn trả lời.

Một số SLI hữu ích:

| SLI | Cách đo gợi ý | Điều cần chú ý |
| --- | --- | --- |
| Tỷ lệ yêu cầu thành công đúng | Số yêu cầu có kết quả đúng và được lưu bền vững chia cho tổng yêu cầu hợp lệ. | Không tính mọi phản hồi `2xx` là thành công nếu trạng thái nghiệp vụ sai. |
| Độ trễ | Phân vị p50, p95, p99 từ lúc nhận yêu cầu đến khi có kết quả theo hợp đồng. | Theo dõi riêng thời gian chờ phụ thuộc và thời gian xử lý nội bộ. |
| Tỷ lệ lỗi theo phụ thuộc | Số timeout, lỗi kết nối, phản hồi lỗi hoặc kết quả không hợp lệ theo từng phụ thuộc. | Phân biệt lỗi do ứng dụng, mạng và nhà cung cấp. |
| Tính nhất quán | Số bản ghi trùng, thiếu, sai thứ tự hoặc không khớp giữa các nguồn dữ liệu. | Cần đối soát cả sau khi hệ thống đã ổn định. |
| Khả năng phục hồi | Thời gian khôi phục dịch vụ và độ trễ xử lý phần việc tồn đọng. | Không dừng đo khi endpoint vừa trả lời lại; cần kiểm tra chất lượng dữ liệu. |

Ví dụ định nghĩa một SLI cho thao tác tạo đơn:

```text
SLI_correct_order =
  số yêu cầu hợp lệ tạo đúng một đơn, có trạng thái và dữ liệu hợp lệ
  -------------------------------------------------------------------
  tổng số yêu cầu tạo đơn hợp lệ
```

SLO cụ thể phải lấy từ cam kết của sản phẩm hoặc đội vận hành. Không tự đặt một tỷ lệ phần trăm chung cho mọi hệ thống. Một SLO tốt xác định rõ phạm vi yêu cầu, cửa sổ đo, cách xử lý yêu cầu bị loại trừ và điều kiện để một yêu cầu được coi là thành công.

Trong thử nghiệm, hãy đo SLI ở trạng thái bình thường và trong từng loại sự cố. So sánh kết quả với SLO để biết hệ thống có duy trì được cam kết hay cần chuyển sang chế độ suy giảm. Nếu dùng error budget, cần liên hệ số lỗi và thời gian suy giảm với phần ngân sách còn lại để quyết định mức độ chấp nhận rủi ro của thay đổi.

## 5. Thiết kế kịch bản kiểm thử độ tin cậy

Một kịch bản tốt nối liền điều kiện gây lỗi, hành vi mong đợi và bằng chứng xác minh. Có thể xây dựng theo trình tự sau:

1. **Chọn luồng nghiệp vụ và bất biến.** Xác định thao tác người dùng, dữ liệu đầu vào, trạng thái trước và sau, cùng những tác dụng phụ không được phép xảy ra.
2. **Chọn phụ thuộc và dạng lỗi.** Ví dụ: database chậm, API thanh toán timeout, broker tạm ngừng nhận, mất một nút hoặc replica có độ trễ cao.
3. **Đặt giới hạn thử nghiệm.** Chọn môi trường, phạm vi lưu lượng, thời lượng, mức lỗi và điều kiện dừng. Tránh để thử nghiệm ảnh hưởng người dùng hoặc hệ thống ngoài phạm vi cho phép.
4. **Ghi baseline.** Thu thập SLI, tải, độ trễ, lỗi, độ dài hàng đợi và trạng thái dữ liệu trước khi tiêm lỗi.
5. **Tiêm lỗi có kiểm soát.** Bắt đầu với một lỗi có phạm vi nhỏ, sau đó tăng cường độ hoặc kết hợp lỗi nếu cần.
6. **Quan sát trong khi lỗi tồn tại.** Xác minh phản hồi, chuyển trạng thái, retry, circuit breaker, backpressure, log, trace và metric.
7. **Loại bỏ lỗi và theo dõi phục hồi.** Đo thời gian khôi phục, xử lý backlog và độ ổn định sau khi hệ thống trở lại.
8. **Đối soát dữ liệu và tác dụng phụ.** Kiểm tra bản ghi thiếu hoặc trùng, giao dịch chưa rõ kết quả, sự kiện chưa xử lý và các bất biến nghiệp vụ.
9. **Lưu bằng chứng.** Ghi cấu hình thử nghiệm, thời điểm, mã tương quan, metric, log, trace, truy vấn đối soát và kết quả pass/fail.

Ma trận dưới đây minh họa cách biến một loại lỗi thành assertion cụ thể:

| Kịch bản | Tác động được tiêm | Kỳ vọng về hành vi | Bằng chứng pass |
| --- | --- | --- | --- |
| Thanh toán timeout | Làm chậm hoặc bỏ phản hồi từ nhà cung cấp. | Đơn ở trạng thái chờ/không xác định; không thu tiền lần hai khi client retry. | Một mã giao dịch, trạng thái được đối soát, không có charge trùng. |
| Database chậm | Tăng độ trễ truy vấn vượt ngưỡng timeout. | Request kết thúc trong giới hạn; tải không tăng vô hạn do retry. | p95/p99, số connection, tỷ lệ timeout và dữ liệu cuối cùng hợp lệ. |
| Broker tạm ngừng | Tạm dừng nhận hoặc tiêu thụ sự kiện. | Sự kiện được lưu hoặc retry theo thiết kế; backlog có giới hạn và được xử lý sau phục hồi. | Không mất sự kiện đã xác nhận, không tạo tác dụng phụ trùng. |
| Replica trễ | Tạo độ trễ đồng bộ dữ liệu. | Luồng cần dữ liệu mới dùng nguồn đọc phù hợp hoặc từ chối thao tác không an toàn. | Không có quyết định dựa trên dữ liệu cũ vi phạm bất biến. |
| Một nút bị dừng | Ngắt một instance đang nhận lưu lượng. | Lưu lượng chuyển sang nút khỏe trong giới hạn; request đang xử lý có kết quả theo hợp đồng. | Thời gian failover, tỷ lệ lỗi, không mất ghi đã xác nhận. |
| Quá tải | Tăng lưu lượng hoặc độ đồng thời vượt năng lực bình thường. | Backpressure hoặc từ chối sớm; dịch vụ phục hồi khi tải giảm. | Tài nguyên không rò rỉ, hàng đợi giảm và SLI trở về mục tiêu. |

### Ví dụ: API tạo đơn khi cổng thanh toán timeout

Giả sử client gửi yêu cầu tạo đơn với `Idempotency-Key` duy nhất. Dịch vụ đơn hàng giữ tồn kho rồi gọi cổng thanh toán. Cổng thanh toán xử lý giao dịch nhưng phản hồi bị mất trên đường truyền.

Một kiểm thử phù hợp cần xác minh:

- Client nhận trạng thái chờ hoặc kết quả chưa xác định theo hợp đồng; hệ thống không báo đã thanh toán khi chưa có xác nhận.
- Client gửi lại cùng khóa idempotency thì hệ thống trả về cùng kết quả logic hoặc cùng mã đơn, không tạo đơn mới.
- Dịch vụ đối soát giao dịch bằng mã tham chiếu hoặc khóa idempotency với nhà cung cấp trước khi quyết định thử lại.
- Nếu thanh toán đã thành công, đơn được cập nhật nhất quán sang trạng thái đã thanh toán đúng một lần.
- Nếu thanh toán thất bại, hệ thống thực hiện quy trình giải phóng tồn kho hoặc bù trừ đã định nghĩa.
- Sự kiện phát ra sau giao dịch không bị mất giữa bước ghi dữ liệu và bước gửi message. Nếu dùng transactional outbox, kiểm tra bản ghi outbox được phát lại an toàn.

Pseudocode minh họa các assertion chính:

```python
response = create_order(
    cart_id="cart-123",
    idempotency_key="request-abc",
)

assert response.status in {"PAYMENT_PENDING", "PAYMENT_UNKNOWN"}

retry_response = create_order(
    cart_id="cart-123",
    idempotency_key="request-abc",
)

assert retry_response.order_id == response.order_id
assert count_orders(idempotency_key="request-abc") == 1
assert count_successful_charges(reference="request-abc") <= 1

reconcile_payment(reference="request-abc")
assert order_state_is_consistent(response.order_id)
assert inventory_invariant_holds()
```

Đây là pseudocode; tên trạng thái, API và cách truy vấn phải được thay bằng hợp đồng thực tế của hệ thống. Điều cần giữ là kiểm tra kết quả cuối cùng sau đối soát, không chỉ kiểm tra response đầu tiên.

## 6. Kiểm thử nhất quán dữ liệu và failover

Hệ thống phân tán thường có nhiều bản sao hoặc nhiều nơi lưu trạng thái: cơ sở dữ liệu chính, replica đọc, cache, broker và dịch vụ phụ thuộc. Khi một thành phần mất kết nối, các bản sao có thể tạm thời khác nhau. Kiểm thử phải xác định mức nhất quán nào được yêu cầu cho từng luồng.

Với dữ liệu quan trọng như số dư, quyền truy cập, tồn kho hoặc trạng thái thanh toán, hãy xác định:

- **Nguồn dữ liệu có thẩm quyền:** thành phần nào quyết định trạng thái cuối cùng.
- **Độ trễ chấp nhận được:** người dùng có thể thấy dữ liệu cũ trong bao lâu và trong trường hợp nào.
- **Quy tắc ghi đồng thời:** cập nhật xung đột được phát hiện, từ chối hay hợp nhất ra sao.
- **Xử lý sự kiện trùng và sai thứ tự:** consumer có idempotent không; sự kiện cũ có thể ghi đè trạng thái mới không.
- **Đối soát:** cách tìm bản ghi thiếu, bản ghi trùng, giao dịch chưa kết thúc và sự kiện còn tồn đọng.

Trong thử nghiệm failover, cần quan sát cả thời điểm chuyển đổi lẫn dữ liệu sau chuyển đổi. Một endpoint hoạt động trở lại chưa chứng minh failover thành công nếu các ghi đã xác nhận bị mất hoặc replica mới chứa trạng thái không nhất quán.

RTO và RPO là hai tiêu chí phục hồi cần phân biệt:

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ sau sự cố. Khi đo, cần xác định mốc bắt đầu sự cố và mốc dịch vụ đáp ứng lại điều kiện phục vụ đã cam kết.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu. Khi xác minh, so sánh các ghi đã được xác nhận trước sự cố với dữ liệu sau phục hồi.

Ví dụ, nếu một dịch vụ có RTO mục tiêu 15 phút và RPO mục tiêu 5 phút theo cam kết nội bộ, kịch bản kiểm thử cần chứng minh thời gian phục hồi thực tế không vượt các giới hạn đó và lượng dữ liệu mất nằm trong giới hạn RPO. Đây chỉ là số liệu minh họa; phải dùng mục tiêu đã được chủ dịch vụ phê duyệt.

Một quy trình kiểm tra sau failover có thể gồm:

1. Ghi lại mã và thời điểm của các giao dịch đã được xác nhận trước sự cố.
2. Thực hiện failover theo cơ chế vận hành dự kiến.
3. Đo thời gian cho đến khi luồng nghiệp vụ quan trọng phục vụ lại đúng hợp đồng.
4. Đọc lại các giao dịch đã xác nhận và xác định bản ghi nào thiếu, trùng hoặc sai trạng thái.
5. Chạy đối soát giữa dữ liệu chính, bản sao, sự kiện và các dịch vụ liên quan.
6. Xác nhận backlog được xử lý, không còn ghi đè sai thứ tự và SLI trở lại mục tiêu.

Không nên đánh giá RTO chỉ bằng thời điểm tiến trình khởi động hoặc load balancer đánh dấu nút khỏe. Mốc kết thúc phải phản ánh khả năng hoàn thành giao dịch nghiệp vụ đúng và an toàn.

## 7. Chạy dài hạn để tìm lỗi tích lũy

Kiểm thử chạy dài hạn (soak hoặc endurance test) duy trì tải trong một khoảng thời gian đủ dài để bộc lộ vấn đề không xuất hiện trong bài kiểm thử ngắn. Mục tiêu là quan sát xem độ tin cậy và tính đúng chức năng có suy giảm theo thời gian hay không.

Các vấn đề nên theo dõi gồm:

- Rò rỉ bộ nhớ, file handle, connection hoặc thread khiến dịch vụ suy giảm dần.
- Hàng đợi tăng liên tục vì tốc độ xử lý thấp hơn tốc độ tiếp nhận.
- Retry tích lũy làm tăng tải lên một phụ thuộc vốn đã yếu.
- Cache hết hạn hoặc replica cập nhật chậm tạo ra kết quả không nhất quán.
- Job định kỳ chạy trùng, bỏ lỡ hoặc xử lý lại dữ liệu đã hoàn tất.
- Log, metric hoặc trace tăng quá mức làm cạn tài nguyên quan sát.
- Circuit breaker liên tục đóng/mở khiến lưu lượng dao động và người dùng nhận kết quả không ổn định.

Trong một bài chạy dài hạn, nên có các điểm kiểm tra định kỳ: tỷ lệ thành công đúng, độ trễ, tài nguyên, độ dài hàng đợi, tỷ lệ retry, số giao dịch chờ và các bất biến dữ liệu. Có thể tiêm một lỗi ngắn trong giai đoạn chạy để xác minh hệ thống phục hồi mà không để lại lỗi tích lũy.

Điều kiện pass không chỉ là tiến trình vẫn chạy đến cuối bài test. Hệ thống phải giữ các SLI trong ngưỡng đã xác định, không tăng trưởng tài nguyên bất thường, không tích tụ backlog không thể xử lý và không tạo sai lệch dữ liệu qua nhiều chu kỳ.

## 8. Đánh giá kết quả và lưu bằng chứng

Một kết quả kiểm thử độ tin cậy nên phân biệt rõ ba nhóm:

- **Đúng trong lúc lỗi:** hành vi trả về, trạng thái và tác dụng phụ tuân theo hợp đồng khi lỗi đang tồn tại.
- **Đúng sau phục hồi:** dữ liệu được đối soát, backlog được xử lý, các tác dụng phụ hoàn tất hoặc được bù trừ và SLI trở lại mục tiêu.
- **Đúng trong giới hạn cam kết:** thời gian gián đoạn, độ trễ, lượng dữ liệu mất và mức suy giảm không vượt SLO, RTO hoặc RPO đã thống nhất.

Bằng chứng nên bao gồm cấu hình và phạm vi fault injection, thời gian bắt đầu/kết thúc, lưu lượng thử nghiệm, dashboard SLI, log và trace có mã tương quan, trạng thái trước/sau, kết quả truy vấn đối soát, cùng các sai lệch đã phát hiện. Ghi rõ phiên bản ứng dụng, cấu hình và dữ liệu thử nghiệm để có thể tái hiện.

Một số lỗi đánh giá thường gặp:

| Cách đánh giá chưa đủ | Vì sao chưa đủ | Cách bổ sung |
| --- | --- | --- |
| Chỉ kiểm tra HTTP `200` | Phản hồi thành công có thể đi kèm dữ liệu sai hoặc tác dụng phụ trùng. | Kiểm tra trạng thái nghiệp vụ, dữ liệu lưu trữ và tác dụng phụ. |
| Chỉ kiểm tra health check | Health check có thể xanh trong khi luồng nghiệp vụ quan trọng bị lỗi. | Thực hiện synthetic transaction hoặc kiểm thử luồng nghiệp vụ có assertion. |
| Chỉ kiểm tra trong lúc tiêm lỗi | Lỗi dữ liệu hoặc backlog có thể chỉ lộ ra sau khi phụ thuộc hoạt động lại. | Đối soát và đo SLI sau phục hồi. |
| Bật nhiều lỗi cùng lúc ngay từ đầu | Khó xác định nguyên nhân và khó quy kết kết quả. | Bắt đầu với lỗi đơn lẻ, sau đó tăng độ phức tạp có kiểm soát. |
| Retry không giới hạn | Có thể khuếch đại sự cố và làm mất khả năng phục hồi. | Dùng timeout, backoff, jitter, giới hạn retry và cơ chế ngắt mạch phù hợp. |
| Chỉ quan sát log | Log riêng lẻ không cho biết xu hướng hoặc mức ảnh hưởng toàn dịch vụ. | Kết hợp metric, trace, trạng thái dữ liệu và đối soát nghiệp vụ. |

## 9. Checklist trước khi kết thúc một bài kiểm thử

- [ ] Luồng nghiệp vụ, bất biến và trạng thái hợp lệ đã được xác định.
- [ ] Từng phụ thuộc quan trọng có timeout, retry và hành vi lỗi được mô tả.
- [ ] SLI/SLO dùng để đánh giá đã có định nghĩa và phạm vi đo rõ ràng.
- [ ] Kịch bản fault injection có phạm vi, cường độ, thời lượng và điều kiện dừng.
- [ ] Hệ thống được quan sát cả trong thời gian lỗi và sau khi loại bỏ lỗi.
- [ ] Retry và yêu cầu gửi lại không gây tác dụng phụ trùng lặp.
- [ ] Dữ liệu, sự kiện và giao dịch đã xác nhận được đối soát sau failover.
- [ ] RTO và RPO được đo theo mốc nghiệp vụ và dữ liệu thực tế.
- [ ] Bài chạy dài hạn kiểm tra tài nguyên, backlog và sai lệch tích lũy.
- [ ] Bằng chứng đủ để tái hiện, giải thích pass/fail và theo dõi khắc phục.

## Kết luận

Tính đúng chức năng và độ tin cậy gắn chặt với nhau: hệ thống chỉ đáng tin khi vẫn bảo vệ được quy tắc nghiệp vụ trong lúc phụ thuộc lỗi, tải tăng, nút chuyển đổi hoặc dữ liệu được phục hồi. Một bài kiểm thử tốt xác minh cả phản hồi tức thời, trạng thái cuối cùng, tính nhất quán và thời gian phục hồi. SLI/SLO, fault injection, kiểm thử chạy dài hạn, failover cùng bằng chứng RTO/RPO giúp biến yêu cầu “hệ thống phải đáng tin” thành những điều kiện có thể đo và xác nhận.
