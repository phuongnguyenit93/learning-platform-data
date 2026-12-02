# Phân tích sự cố timeout để quyết định thử lại, đối soát hoặc bù trừ

Khi một lời gọi API hết thời gian chờ, bên gọi chỉ biết rằng **chưa nhận được kết quả trong giới hạn đã đặt**. Điều đó không đồng nghĩa với việc bên nhận chưa xử lý yêu cầu, xử lý thất bại hoặc đã tự hoàn tác mọi thay đổi. Trong tích hợp nhiều hệ thống, suy diễn sai ở điểm này có thể dẫn đến thu tiền hai lần, tạo đơn hàng trùng, giải phóng nhầm tồn kho hoặc ghi nhận trạng thái nghiệp vụ không khớp.

Bài học thuộc chủ đề **Tình huống tổng hợp và rà soát hợp đồng API**, vận dụng kiến thức về request–response, HTTP, lỗi, tính tương thích, bảo mật và độ tin cậy để phân tích một sự cố thực tế. Mục tiêu không chỉ là chọn một mã lỗi hay tăng timeout, mà là xác định **hiệu ứng nghiệp vụ đã xảy ra đến đâu** và chọn hành động ít rủi ro nhất: **thử lại (retry), đối soát (reconciliation) hoặc bù trừ (compensation)**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt timeout ở tầng mạng, API gateway, ứng dụng và tác vụ nền; giải thích vì sao timeout thường để lại **kết quả chưa xác định**.
2. Đọc hợp đồng API để nhận diện thao tác chỉ đọc, thao tác có tác dụng phụ, hỗ trợ idempotency, truy vấn trạng thái và yêu cầu thời gian.
3. Chọn điều kiện thử lại an toàn, áp dụng retry có giới hạn, backoff, jitter và giới hạn tổng thời gian.
4. Đối soát giao dịch bằng định danh ổn định, trạng thái nguồn có thẩm quyền, webhook và nhật ký nghiệp vụ.
5. Chỉ kích hoạt bù trừ khi đã xác định hiệu ứng từng bước và việc tiếp tục quy trình không còn phù hợp.
6. Đề xuất thay đổi hợp đồng API, kiểm thử và giám sát để giảm sự cố lặp lại.

## 2. Tình huống xuyên suốt: thanh toán đơn hàng

Một hệ thống quản lý đơn hàng (OMS) gọi API của dịch vụ thanh toán để thu **350.000 VND** cho đơn **ORD-2048**. OMS đặt thời gian chờ phản hồi là **3 giây**. Bên thanh toán nhận yêu cầu, chuyển lệnh đến nhà cung cấp dịch vụ thanh toán (PSP) và PSP có thể đã ghi nhận giao dịch. Tuy nhiên, OMS bị timeout trước khi nhận được kết quả.

~~~text
OMS                     API thanh toán                 PSP
 |  POST tạo thanh toán          |                        |
 |----------------------------->|                        |
 |                              |  yêu cầu xử lý         |
 |                              |----------------------->|
 |                              |                        | ghi nhận giao dịch
 |                              |<-----------------------|
 |  hết 3 giây: TIMEOUT         |                        |
 |<--- (không có phản hồi) ------|                        |
 |                              |                        |
 |  Trạng thái OMS: CHƯA RÕ     |  Trạng thái PSP: CÓ THỂ ĐÃ THÀNH CÔNG
~~~

Tại thời điểm timeout, có ít nhất bốn khả năng: yêu cầu chưa đến dịch vụ; đã đến nhưng chưa xử lý; đã thực hiện hiệu ứng nhưng phản hồi bị chậm/mất; hoặc một bước của quy trình đã thành công trong khi bước tiếp theo thất bại. Chỉ nhìn vào exception phía OMS không thể phân biệt các khả năng ấy.

**Câu hỏi cần giải quyết:** OMS có nên gửi thêm lệnh thu tiền, chờ để kiểm tra trạng thái, hay hoàn tiền cho khách?

Một câu trả lời đúng phải dựa trên **bằng chứng về trạng thái giao dịch** và **hợp đồng API**, không dựa riêng vào việc đồng hồ đã vượt 3 giây.

## 3. Chẩn đoán timeout: thiếu phản hồi ở đâu?

### 3.1. Timeout không phải một trạng thái nghiệp vụ

| Dấu hiệu quan sát | Điều biết chắc | Điều chưa được phép kết luận |
| --- | --- | --- |
| Lỗi kết nối trước khi thiết lập phiên | Client không hoàn tất kết nối theo thời hạn | Mọi tầng trung gian chắc chắn chưa có bất kỳ xử lý nào |
| Read timeout sau khi đã gửi request | Client không nhận đủ phản hồi kịp thời | Server chưa nhận request hoặc chưa tạo hiệu ứng |
| Gateway trả HTTP 504 | Gateway không nhận phản hồi upstream kịp thời | Upstream đã hủy và hoàn tác giao dịch |
| Ứng dụng trả lỗi do tác vụ nền quá hạn | Bước được theo dõi chưa hoàn thành đúng hạn | Mọi bước trước đó đều thất bại |
| Client hủy request hoặc hết deadline | Bên gọi ngừng chờ kết quả | Server hoặc PSP đã dừng xử lý và rollback |

Ngay cả khi có **HTTP 408 Request Timeout**, **504 Gateway Timeout** hoặc exception timeout từ thư viện HTTP, vẫn phải kiểm tra ý nghĩa của tín hiệu đó tại đúng tầng. HTTP 408 thường liên quan đến việc máy chủ không nhận được yêu cầu đầy đủ trong thời gian cho phép; HTTP 504 mô tả một gateway/proxy chờ upstream quá lâu. Không mã nào tự chứng minh rằng hiệu ứng nghiệp vụ đã thất bại.

Với **HTTP 202 Accepted**, yêu cầu được tiếp nhận để xử lý và kết quả cuối có thể chưa sẵn sàng. Với **200/201**, cần đọc rõ hợp đồng: tài nguyên đã được tạo, lệnh đã được chấp nhận hay tiền đã thực sự được ghi nhận? Một phản hồi thành công về mặt HTTP không tự bảo đảm mọi công đoạn của giao dịch nhiều hệ thống đều đã hoàn thành.

### 3.2. Thu thập dữ kiện trước khi chọn hành động

Ở ví dụ ORD-2048, người trực vận hành hoặc bộ điều phối nên tìm:

- **Định danh nghiệp vụ:** mã đơn hàng, mã yêu cầu phía client, mã thanh toán của dịch vụ, mã tham chiếu từ PSP; số tiền, loại tiền và chủ thể thanh toán.
- **Định danh kỹ thuật:** correlation/trace ID, request ID, idempotency key, tên endpoint, phương thức HTTP và thời điểm gửi/nhận/hết hạn.
- **Dòng thời gian:** khi nào API nhận request, khi nào gọi PSP, khi nào PSP phản hồi, khi nào webhook được gửi và khi nào trạng thái nội bộ được cập nhật.
- **Hợp đồng:** endpoint có hỗ trợ truy vấn trạng thái theo mã phía client không, có bảo đảm idempotency không, thời hạn lưu khóa bao lâu và điều kiện nào cho phép retry.
- **Trạng thái ở từng hệ thống:** OMS đang chờ, dịch vụ thanh toán đang xử lý, PSP đã ủy quyền (authorized) hay đã thu tiền (captured), đơn hàng đã xác nhận hay chưa.

Không dùng log kết nối làm bằng chứng duy nhất để xác nhận một giao dịch tài chính đã thành công. Bằng chứng quyết định thường đến từ **trạng thái giao dịch có thẩm quyền của PSP**, được đối chiếu với sổ ghi nhận nội bộ và thông tin đơn hàng.

## 4. Ba lựa chọn xử lý và điều kiện áp dụng

| Lựa chọn | Khi nào phù hợp | Điều kiện bắt buộc | Sai lầm cần tránh |
| --- | --- | --- | --- |
| **Thử lại (retry)** | Lỗi tạm thời, thao tác chỉ đọc hoặc thao tác ghi có cơ chế chống lặp được hợp đồng xác nhận | Có retry budget, deadline; giữ nguyên idempotency key cho cùng một ý định nghiệp vụ khi cơ chế này còn hiệu lực | Gửi POST thu tiền lần nữa với khóa mới ngay sau timeout |
| **Đối soát (reconciliation)** | Kết quả chưa rõ; request có thể đã tạo hiệu ứng; các hệ thống trả trạng thái lệch nhau | Có mã liên kết ổn định, nguồn dữ liệu có thẩm quyền, cơ chế kiểm tra lại và đường xử lý ngoại lệ | Coi một lần 404 tức thời hay webhook chưa đến là bằng chứng giao dịch chưa tồn tại |
| **Bù trừ (compensation)** | Hiệu ứng một hay nhiều bước **đã được xác nhận**, nhưng toàn bộ quy trình không thể/không nên hoàn tất | Biết chính xác bước nào đã xảy ra, có hành động bù trừ được phép, có bảo vệ chống thực hiện bù trừ trùng | Tự động hoàn tiền chỉ vì client hết thời gian chờ |

### 4.1. Thử lại khi tính an toàn đã được xác định

Với thao tác **GET chỉ đọc** đúng hợp đồng, việc gọi lại thường không gây hiệu ứng nghiệp vụ mới; dù vậy vẫn cần hạn chế tải. Với **PUT** hoặc **DELETE**, chuẩn HTTP định nghĩa phương thức có tính idempotent ở mức hiệu ứng dự kiến, nhưng việc thử lại vẫn phải tính đến điều kiện cập nhật, phiên bản tài nguyên và logic thực tế. **POST** thường không mặc định idempotent: gửi cùng nội dung hai lần có thể tạo hai giao dịch.

Một API thanh toán có thể định nghĩa **Idempotency-Key** để nhiều lần gửi cùng một yêu cầu chỉ dẫn đến **một hiệu ứng logic**. Để dùng được bảo đảm đó:

1. Khóa đại diện cho **một ý định nghiệp vụ duy nhất** (ví dụ một lần thu tiền cho ORD-2048), được giữ nguyên trong mọi lần gửi lại cùng ý định.
2. Khóa được ràng buộc với chủ thể/tenant, loại thao tác và dấu vân tay nội dung request; cùng khóa nhưng số tiền khác phải bị phát hiện là xung đột theo hợp đồng.
3. Dịch vụ lưu trạng thái xử lý và kết quả bền vững, tránh hai luồng cùng khóa cùng tạo hiệu ứng; các cuộc gọi xuống PSP cũng phải được bảo vệ bằng cơ chế tương đương.
4. Thời hạn lưu khóa và ý nghĩa của phản hồi khi request còn đang xử lý được công bố rõ; **khóa hết hạn không còn là bảo đảm chống trùng**.
5. Client phân biệt lần gửi lại của **cùng giao dịch** với một giao dịch mới được nghiệp vụ cho phép.

**Correlation ID** giúp nối log; **idempotency key** giúp chống tạo hiệu ứng lặp. Hai giá trị có mục đích khác nhau và không thể thay thế nhau.

Khi được phép retry, áp dụng **exponential backoff có jitter** để nhiều client không đồng loạt gửi lại. Ví dụ minh họa: sau lỗi tạm thời, chờ ngẫu nhiên trong khoảng 0,5–1,5 giây, rồi 1–3 giây; giới hạn 2 lần gửi lại và một deadline tổng. Số lần, thời gian và jitter thực tế phải theo SLO của hệ thống, ngân sách tải và hợp đồng với đối tác. Nếu server gửi **Retry-After** (thường gặp với 429 hoặc 503), tuân thủ hướng dẫn đó trong phạm vi deadline. Đừng tự động retry vô hạn, đặc biệt khi PSP đang chậm.

**Lưu ý quan trọng:** nếu giao dịch trước đã được xác nhận **không có hiệu ứng** và nghiệp vụ cần thử một lần thu tiền **mới**, việc dùng khóa mới hay cũ phụ thuộc hợp đồng lưu kết quả của PSP. Một số dịch vụ sẽ trả lại kết quả thất bại trước đó khi lặp khóa cũ. Không đổi khóa khi giao dịch cũ còn **UNKNOWN**.

### 4.2. Đối soát khi kết quả chưa rõ

Đối soát là quy trình xác minh điều gì thực sự xảy ra, thường theo thứ tự:

1. Tìm giao dịch bằng **clientOperationId/merchantReference** ổn định đã gửi từ đầu, kể cả khi client không nhận được **operationId** do server phát hành.
2. Hỏi endpoint trạng thái hoặc API tra cứu giao dịch của đơn vị có thẩm quyền; phân biệt **PROCESSING**, **SUCCEEDED**, **FAILED_NO_EFFECT** và **UNKNOWN**.
3. Đối chiếu thông báo webhook **đã xác thực chữ ký**, kiểm tra sự kiện trùng hoặc đến sai thứ tự; cập nhật bằng trạng thái/version đáng tin cậy thay vì tin vào thứ tự nhận.
4. So khớp PSP với bảng giao dịch nội bộ và đơn hàng theo mã, số tiền, tiền tệ, loại thao tác; lưu bằng chứng và thời điểm quan sát.
5. Nếu vẫn chưa đủ dữ kiện, đưa giao dịch về **RECONCILING**, lên lịch kiểm tra lại có giới hạn; khi quá ngưỡng thời gian xử lý, chuyển **MANUAL_REVIEW**.

**404 ngay sau khi tạo** không nhất thiết chứng minh giao dịch chưa tồn tại: chỉ mục tra cứu có thể cập nhật trễ hoặc lệnh còn trong hàng đợi. Chỉ được diễn giải “không có hiệu ứng” khi API nguồn **có bảo đảm rõ ràng** về tính đầy đủ và độ nhất quán của kết quả tra cứu.

Đối với thanh toán, cần phân biệt **AUTHORIZED** (giữ/ủy quyền tiền), **CAPTURED** (đã thu) và **SETTLED** (đã quyết toán) nếu PSP dùng các trạng thái này. Không gộp các trạng thái đó thành một chữ “thành công” khi quyết định hoàn tiền hay xác nhận đơn.

### 4.3. Bù trừ khi đã có hiệu ứng một phần

Bù trừ là **hành động nghiệp vụ mới** để xử lý hậu quả của bước đã hoàn tất, không phải đảo ngược thời gian hoặc rollback xuyên qua các hệ thống.

Ví dụ quy trình đặt hàng:

~~~text
1. Giữ tồn kho  ->  2. Thu tiền  ->  3. Xác nhận đơn
~~~

Nếu **thu tiền đã thành công** nhưng không thể xác nhận đơn vì giữ tồn kho thất bại, hệ thống có thể chọn một trong hai hướng dựa vào quy tắc nghiệp vụ:

- **Tiếp tục hoàn tất (forward recovery):** sửa lỗi cập nhật đơn hoặc giữ hàng thay thế để hoàn thành giao dịch hợp lệ.
- **Bù trừ:** hoàn/huỷ khoản thu tiền (tùy giai đoạn thanh toán), giải phóng phần giữ hàng còn hiệu lực, cập nhật trạng thái đơn và thông báo kết quả.

Mỗi lệnh hoàn/huỷ tiền phải có **mã bù trừ và bảo vệ idempotency riêng**, liên kết đến giao dịch gốc. Hoàn tiền là giao dịch mới và có thể tốn thời gian, phí hoặc thất bại; không được khẳng định tiền đã về tài khoản chỉ vì API hoàn tiền trả **202 Accepted**.

Nếu lệnh bù trừ bị timeout, phải **đối soát chính lệnh bù trừ đó** trước khi gửi lại. Với hành động không thể đảo ngược (gửi hàng, gửi SMS, xuất hóa đơn tùy quy trình), cần biện pháp xử lý nghiệp vụ hoặc can thiệp thủ công thay vì giả định có thể rollback.

## 5. Cây quyết định tại thời điểm timeout

~~~mermaid
flowchart TD
    A["Timeout khi gọi API"] --> B{"Có bằng chứng trạng thái cuối<br/>từ nguồn có thẩm quyền?"}
    B -->|"Đã hoàn tất"| C["Ghi nhận kết quả, không tạo hiệu ứng lần nữa"]
    B -->|"Đã thất bại và xác nhận không có hiệu ứng"| D{"Cần thực hiện lại và được phép?"}
    D -->|"Có"| E["Tạo lần thực hiện hợp lệ mới theo hợp đồng và retry budget"]
    D -->|"Không"| F["Kết thúc theo trạng thái thất bại"]
    B -->|"Chưa rõ hoặc đang xử lý"| G{"Có cơ chế retry idempotent<br/>còn hiệu lực?"}
    G -->|"Có"| H["Có thể gửi lại CÙNG khóa, có giới hạn"]
    G -->|"Không"| I["Đối soát bằng mã nghiệp vụ / PSP / webhook"]
    H --> I
    I --> J{"Kết quả đối soát"}
    J -->|"Thành công toàn bộ"| C
    J -->|"Còn đang xử lý / chưa rõ"| K["Hẹn đối soát tiếp hoặc chuyển MANUAL_REVIEW"]
    J -->|"Hiệu ứng một phần đã xác nhận"| L{"Có thể hoàn tất quy trình hợp lệ?"}
    L -->|"Có"| M["Khôi phục tiến trình còn thiếu"]
    L -->|"Không"| N["Bù trừ có kiểm soát, rồi đối soát kết quả"]
~~~

Đây là **quy tắc phân luồng**, không phải một máy trạng thái cứng áp dụng cho mọi API. Một yêu cầu đã được xử lý có thể cần chờ thời gian nhất định trước khi nguồn có thẩm quyền hiển thị kết quả; việc retry hay đối soát phải tính đến tính nhất quán đó.

## 6. Thiết kế hợp đồng API để xử lý timeout có cơ sở

Một hợp đồng API dễ vận hành cần định nghĩa trước cách bên gọi theo dõi **cùng một thao tác**, kể cả khi mất phản hồi đầu tiên. Dưới đây là **thiết kế minh họa**, không phải quy tắc có sẵn ở mọi cổng thanh toán.

### 6.1. Yêu cầu có hai định danh phục vụ hai mục đích

~~~http
POST /v1/payment-operations HTTP/1.1
Content-Type: application/json
Idempotency-Key: pay-ORD-2048-01
X-Correlation-ID: trace-7e92

{
  "clientOperationId": "client-pay-ORD-2048-01",
  "orderId": "ORD-2048",
  "amount": 350000,
  "currency": "VND",
  "action": "CAPTURE"
}
~~~

- **clientOperationId** được client tạo trước khi gửi, để **tra cứu** khi chưa nhận được ID của server.
- **Idempotency-Key** gắn với cùng ý định thu tiền để **chặn tạo hiệu ứng trùng** trong phạm vi và thời hạn thỏa thuận.
- **X-Correlation-ID** dùng để liên kết log và trace. Nếu không có khả năng chống trùng ở PSP hoặc trong hàng đợi nội bộ, chỉ thêm header idempotency ở lớp ngoài là chưa đủ.

### 6.2. Phản hồi xác nhận đã nhận, không ngầm khẳng định thu tiền thành công

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/payment-operations/op-458

{
  "operationId": "op-458",
  "clientOperationId": "client-pay-ORD-2048-01",
  "state": "PROCESSING",
  "statusUrl": "/v1/payment-operations/op-458",
  "pollAfterSeconds": 2
}
~~~

Khi client timeout và **không có** mã **op-458**, hợp đồng cần hỗ trợ cách tra cứu bằng định danh client đã gửi:

~~~http
GET /v1/payment-operations/by-client-id/client-pay-ORD-2048-01 HTTP/1.1
~~~

Ví dụ kết quả sau khi PSP xác nhận thu tiền:

~~~json
{
  "operationId": "op-458",
  "clientOperationId": "client-pay-ORD-2048-01",
  "state": "SUCCEEDED",
  "paymentId": "pmt-9021",
  "providerState": "CAPTURED",
  "amount": 350000,
  "currency": "VND",
  "updatedAt": "2026-11-27T13:00:10Z"
}
~~~

Khi nguồn còn mơ hồ, API nên giữ **PROCESSING** hoặc **UNKNOWN/RECONCILING** thay vì trả **FAILED** một cách vội vàng. Nếu trả **FAILED_NO_EFFECT**, hợp đồng phải nói rõ loại bằng chứng và phạm vi bảo đảm để bên gọi biết có thể khởi tạo lần mới an toàn hay chưa.

### 6.3. Các điều khoản cần rà soát trong API contract

| Điều khoản | Câu hỏi phải trả lời trước khi vận hành |
| --- | --- |
| Định nghĩa thành công | 202 chỉ là đã nhận lệnh, hay đã thu tiền? 200/201 mô tả mốc nghiệp vụ nào? |
| Idempotency | Khóa có bắt buộc không, ràng buộc theo tenant và nội dung ra sao, tồn tại bao lâu, đang xử lý thì trả gì? |
| Truy vấn trạng thái | Có tra cứu được bằng ID do client biết trước không? Khi nào đọc được kết quả? 404 có nghĩa gì? |
| State machine | Phân biệt PROCESSING, SUCCEEDED, FAILED_NO_EFFECT, UNKNOWN; trạng thái nào là kết thúc? |
| Retry | Phương thức nào được phép gửi lại, mã lỗi nào có khả năng tạm thời, có Retry-After/deadline không? |
| Đối soát | PSP/webhook/sổ giao dịch nào là nguồn chuẩn; quy tắc chống sự kiện trùng và trễ là gì? |
| Bù trừ | Hành động hoàn/huỷ nào hợp lệ theo từng trạng thái, ai có quyền, xử lý timeout lúc bù trừ ra sao? |
| Tương thích | Nếu bổ sung trạng thái mới, client cũ có coi nhầm UNKNOWN thành FAILED hay không? |
| Bảo mật và quan sát | Xác thực, phân quyền tenant, chữ ký webhook, mã che dữ liệu nhạy cảm, trace và audit trail được quy định thế nào? |

Với **409 Conflict**, cần kiểm tra nguyên nhân: khóa idempotency đã dùng với nội dung khác, thao tác đang xử lý hay xung đột phiên bản? Mỗi trường hợp cần hành động khác nhau. **400/422** về dữ liệu không hợp lệ thường cần sửa request; retry y hệt không giải quyết lỗi. **429/502/503/504** có thể là tín hiệu tạm thời nhưng chỉ retry **khi hiệu ứng của thao tác được bảo vệ**.

Nếu thiết kế hệ thống nhận request rồi xuất bản sự kiện, nên dùng mẫu **transactional outbox** hoặc cơ chế lưu bền tương đương để tránh tình huống đã ghi giao dịch vào database nhưng mất thông điệp gửi đến worker. Khi hệ thống nhận sự kiện hoặc webhook nhiều lần, consumer cần xử lý idempotent và lưu trạng thái đã áp dụng. Những cơ chế này bổ sung cho idempotency tại API, không tự thay thế hợp đồng đối soát PSP.

## 7. Mẫu xử lý ở phía client và bộ điều phối

Mã giả sau giả định API có **tra cứu trạng thái theo clientOperationId**, retry cùng khóa khi idempotency còn hiệu lực, và nguồn có thẩm quyền phân biệt thất bại **không có hiệu ứng**. Các hàm biểu thị thao tác nghiệp vụ, không phụ thuộc một ngôn ngữ lập trình cụ thể.

~~~text
onPaymentTimeout(intent):
    status = paymentApi.lookupByClientOperationId(intent.clientOperationId)

    if status == SUCCEEDED:
        markPaymentSucceeded(intent.orderId)
        return

    if status == FAILED_NO_EFFECT:
        if businessStillRequiresPayment(intent.orderId):
            createAuthorizedNewAttemptAfterCheckingContract(intent)
        else:
            markPaymentFailed(intent.orderId)
        return

    if status == PROCESSING:
        scheduleReconciliation(intent, boundedBackoff)
        return

    if status == UNKNOWN or status == NOT_FOUND_WITHOUT_ABSENCE_GUARANTEE:
        if sameKeyRetryIsSupportedAndValid(intent) and retryBudgetAvailable(intent):
            retryWithSameIdempotencyKeyAndSamePayload(intent)
        scheduleReconciliation(intent, boundedBackoff)
        return

    if status == CONFIRMED_PARTIAL_EFFECT:
        evaluateForwardRecoveryOrCompensation(intent)
        return

    moveToManualReview(intent)
~~~

Chú ý: **thử lại cùng khóa** có thể trả về kết quả cũ, báo “đang xử lý” hoặc kết quả cuối, tùy hợp đồng. Sau mỗi lần thử, client vẫn cần đọc trạng thái và khử trùng lặp ở phía mình. Không đánh dấu giao dịch thành công chỉ vì đã gửi lại request mà không có lỗi kết nối.

Một bộ điều phối đáng tin cậy thường lưu **ý định nghiệp vụ**, **mã lần thử**, **thời hạn**, **số lần retry**, **trạng thái quan sát gần nhất**, **nguồn xác nhận** và **lịch sử chuyển trạng thái**. Chuyển trạng thái nên chịu kiểm soát đồng thời (chẳng hạn phiên bản bản ghi hoặc compare-and-set) để webhook và tiến trình đối soát không cùng xử lý một giao dịch hai lần.

## 8. Phân tích ba diễn biến của cùng sự cố

### Diễn biến A — Thu tiền đã thành công, phản hồi bị mất

- 10:00:00 — OMS gửi lệnh thu tiền với khóa **pay-ORD-2048-01**.
- 10:00:03 — OMS timeout, hiển thị trạng thái **đang xác minh**.
- 10:00:04 — PSP xác nhận khoản tiền đã được **CAPTURED**.
- 10:00:05 — Dịch vụ thanh toán nhận webhook, tra cứu PSP và cập nhật **SUCCEEDED**.
- 10:00:06 — OMS đối soát theo **clientOperationId**, ghi nhận đã thanh toán.

**Quyết định:** Đối soát rồi hoàn tất đơn, **không thu tiền lần hai và không hoàn tiền** nếu không có nguyên nhân nghiệp vụ khác. Nếu webhook đến trùng, xử lý idempotent để không chuyển trạng thái hoặc phát sinh sự kiện hoàn tất hai lần.

### Diễn biến B — Không thể tìm thấy giao dịch ngay sau timeout

OMS tra cứu sau một giây và nhận **404**, trong khi hệ thống PSP cập nhật chỉ mục tra cứu bất đồng bộ. Không có hợp đồng nào bảo đảm kết quả 404 tại thời điểm này nghĩa là request chưa được thực thi.

**Quyết định:** Giữ **RECONCILING**. Nếu hợp đồng idempotency còn hiệu lực và ngân sách cho phép, có thể gửi lại **cùng payload, cùng key**; đồng thời tiếp tục tra cứu theo thời gian được quy định. Nếu không có idempotency, ưu tiên tra cứu/đối soát, không tự phát sinh lệnh thu tiền mới. Khi hết ngưỡng xử lý, đưa vào **MANUAL_REVIEW** với bằng chứng đầy đủ.

### Diễn biến C — Đã thu tiền nhưng không thể hoàn tất đơn

PSP xác nhận **CAPTURED**. Sau đó, OMS phát hiện đơn không còn đáp ứng điều kiện giao hàng và không thể tiếp tục quy trình hợp lệ. Khoản thu tiền là hiệu ứng **đã xác nhận**; lỗi không còn chỉ là timeout của request ban đầu.

**Quyết định:** Nếu quy tắc nghiệp vụ không cho phép hoàn tất đơn bằng cách khác, khởi tạo **hoàn tiền/bù trừ** với mã riêng, kiểm soát chống trùng, ghi nhận **COMPENSATION_PENDING** đến khi PSP xác nhận kết quả. Nếu chính lệnh hoàn tiền timeout, tra cứu trạng thái của lệnh hoàn tiền trước khi gửi lại. Chỉ chuyển sang **COMPENSATED** sau xác nhận có thẩm quyền.

Bảng diễn biến này cho thấy **cùng một timeout ban đầu** có thể dẫn tới ba quyết định khác nhau. Căn cứ thay đổi là kết quả đối soát và trạng thái các bước nghiệp vụ.

## 9. Kiểm thử và giám sát để tránh tái diễn

### 9.1. Ca kiểm thử quan trọng

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Server xử lý thành công nhưng response tới client bị mất | Client tìm lại giao dịch cũ; chỉ có một lần thu tiền |
| Hai request đồng thời dùng cùng idempotency key và payload | Không tạo hai hiệu ứng; phản hồi theo trạng thái đã công bố |
| Cùng key nhưng số tiền khác | Bị từ chối/xác định xung đột, không âm thầm dùng lại kết quả sai |
| Hết TTL lưu idempotency key | Client không mù quáng retry giao dịch chưa rõ; có cơ chế đối soát |
| Webhook đến trễ, trùng hoặc đảo thứ tự | Không ghi đè trạng thái mới bằng trạng thái cũ; không phát sinh thao tác trùng |
| GET trạng thái tạm thời trả 404 vì eventual consistency | Không kết luận FAILED_NO_EFFECT nếu hợp đồng không bảo đảm |
| Thu tiền thành công, xác nhận đơn thất bại | Khôi phục hợp lệ hoặc bù trừ đúng một lần; lưu dấu vết |
| Lệnh hoàn tiền bị timeout | Đối soát chính lệnh hoàn tiền; không hoàn tiền lần hai |
| Retry storm khi PSP trả 503/429 | Retry có backoff, jitter, Retry-After và giới hạn tải/deadline |
| Client phiên bản cũ gặp trạng thái UNKNOWN mới | Xử lý trạng thái không nhận biết theo hướng an toàn, không mặc định là FAILED |

### 9.2. Dữ liệu vận hành nên có

- **Trace phân tán** qua OMS, API gateway, dịch vụ thanh toán và worker; lưu correlation ID cùng mã nghiệp vụ.
- **Audit trail** ghi sự kiện nhận lệnh, áp dụng idempotency, gọi PSP, nhận webhook, đối soát, bù trừ và người thực hiện thao tác thủ công.
- **Chỉ số**: tỷ lệ timeout theo endpoint, số retry cho một ý định nghiệp vụ, độ trễ đối soát, giao dịch UNKNOWN quá hạn, xung đột idempotency, sai lệch với PSP và số bù trừ cần xử lý tay.
- **Cảnh báo** khi trạng thái **RECONCILING/COMPENSATION_PENDING** vượt SLO, số giao dịch lệch giữa hệ thống tăng hoặc xuất hiện giao dịch trùng.
- **Bảo mật**: hạn chế quyền tra cứu theo merchant/tenant, xác minh chữ ký webhook, không ghi token, thông tin thẻ hoặc dữ liệu cá nhân nhạy cảm vào log; che thông tin theo chính sách lưu trữ.

Tăng timeout có thể giảm số lỗi quan sát được trong một số điều kiện nhưng **không giải quyết nguyên nhân mất tính chắc chắn** khi các hệ thống hoạt động bất đồng bộ. Giải pháp lâu dài là cung cấp đường tra cứu, idempotency, trạng thái có nghĩa và cơ chế khôi phục rõ ràng.

## 10. Bài tập ra quyết định

**Bài 1.** Một GET tra cứu danh mục hàng hóa bị read timeout, không có thay đổi dữ liệu nào theo hợp đồng. Nên làm gì?

**Gợi ý:** Có thể retry GET với backoff, jitter, deadline và giới hạn lần thử; nếu vẫn lỗi, trả trạng thái dịch vụ tạm thời không khả dụng hoặc dùng dữ liệu cache theo chính sách.

**Bài 2.** POST thu tiền không hỗ trợ idempotency bị timeout. Một lần truy vấn ngay sau đó trả 404, PSP đồng bộ dữ liệu chậm. Có được gửi POST mới không?

**Gợi ý:** Chưa. 404 không chứng minh không có giao dịch; cần đối soát theo mã tham chiếu, chờ nguồn có thẩm quyền hoặc chuyển xử lý thủ công. Chỉ lập giao dịch mới khi đã xác minh giao dịch cũ không tạo hiệu ứng và nghiệp vụ cho phép.

**Bài 3.** Thanh toán đã CAPTURED, đơn hàng không thể hoàn tất; gọi API hoàn tiền lại bị timeout. Hãy mô tả hai bước tiếp theo.

**Gợi ý:** Ghi nhận yêu cầu bù trừ ở trạng thái chờ, tra cứu chính giao dịch hoàn tiền bằng ID/khóa đã dùng. Khi trạng thái vẫn chưa rõ, đối soát theo lịch; chỉ retry cùng khóa khi hợp đồng bảo đảm idempotency. Không tạo hoàn tiền mới với khóa khác khi lần trước chưa được xác minh.

## 11. Checklist rà soát sự cố trước khi đóng ticket

- [ ] Xác định đúng thao tác, thời điểm timeout, hệ thống gọi/nhận và **hiệu ứng nghiệp vụ có thể xảy ra**.
- [ ] Đã liên kết request, giao dịch và webhook bằng các định danh ổn định; xác minh nguồn dữ liệu đáng tin cậy.
- [ ] Không suy luận “chưa thực thi” chỉ từ timeout, 504, 404 tạm thời hoặc việc chưa nhận webhook.
- [ ] Nếu retry, phương thức và idempotency được xác nhận, payload/key phù hợp, có backoff và giới hạn.
- [ ] Nếu còn UNKNOWN, có trạng thái theo dõi, lịch đối soát, SLA và điểm chuyển xử lý thủ công.
- [ ] Nếu có bù trừ, hiệu ứng gốc đã được xác nhận, thao tác bù trừ độc lập được bảo vệ chống trùng và đã kiểm chứng kết quả.
- [ ] Đã cập nhật contract, test và giám sát nếu sự cố cho thấy thiếu cách truy vấn, thiếu trạng thái hoặc thiếu cơ chế khôi phục.

**Nguyên tắc sử dụng trong mọi tình huống:** **Timeout = chưa biết kết quả** cho đến khi có bằng chứng phù hợp. **Retry** khi cùng ý định nghiệp vụ được bảo vệ khỏi tác dụng phụ trùng; **đối soát** khi chưa rõ trạng thái; **bù trừ** khi hiệu ứng đã xác nhận cần được xử lý theo quy tắc nghiệp vụ.
