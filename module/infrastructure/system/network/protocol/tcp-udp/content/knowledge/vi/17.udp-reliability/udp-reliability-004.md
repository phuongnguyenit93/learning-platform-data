# Chống xử lý trùng bằng mã yêu cầu và tính lũy đẳng

UDP gửi các datagram độc lập và không tự bảo đảm datagram sẽ tới nơi, tới đúng một lần hoặc theo đúng thứ tự. Vì vậy, ứng dụng thường phải tự xử lý việc gửi lại khi chờ quá lâu. Nhưng gửi lại tạo ra một tình huống khó: máy chủ có thể đã thực hiện yêu cầu, chỉ là phản hồi bị mất. Nếu client gửi lại yêu cầu như một thao tác mới, máy chủ có thể thực hiện cùng một tác động lần thứ hai.

Ví dụ, client gửi yêu cầu tạo đơn hàng, máy chủ tạo đơn thành công rồi gửi phản hồi. Phản hồi bị mất trên mạng. Client không biết đơn đã được tạo nên gửi lại. Nếu máy chủ tạo đơn mới cho mỗi datagram nhận được, một thao tác của người dùng có thể tạo thành hai đơn hàng.

Cách giải quyết phổ biến là gắn **mã yêu cầu (request ID)** ổn định vào mỗi thao tác logic và thiết kế thao tác phía máy chủ có **tính lũy đẳng (idempotency)**. Khi nhận lại một yêu cầu có cùng mã, máy chủ nhận diện đó là lần thử lại và trả lại kết quả đã ghi nhận thay vì lặp lại tác động.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao retry trên UDP có thể khiến một yêu cầu được xử lý nhiều lần.
- Tạo và duy trì request ID qua tất cả lần gửi lại của cùng một thao tác.
- Phân biệt chống trùng lặp với tính lũy đẳng của thao tác.
- Thiết kế kho lưu idempotency key và kết quả xử lý ở phía máy chủ.
- Xử lý hai bản sao đến đồng thời, request ID bị dùng lại với payload khác và trường hợp máy chủ khởi động lại.
- Chọn thời hạn lưu khóa, chính sách retry và cách kiểm tra kết quả phù hợp với rủi ro nghiệp vụ.

## 1. Vì sao UDP có thể làm một thao tác được xử lý nhiều lần?

UDP không có ACK hay retransmission tích hợp ở tầng giao thức. Nếu ứng dụng cần biết yêu cầu đã được xử lý hay chưa, nó thường định nghĩa thông điệp phản hồi ở tầng ứng dụng.

Một luồng trao đổi đơn giản:

~~~text
Client                         Server
  |                               |
  |------ Request ID = R -------->|
  |                               | xử lý yêu cầu
  |                               | ghi kết quả
  |<----- Response ID = R --------|
  |                               |
~~~

Nếu phản hồi không tới client, client không thể biết chắc yêu cầu đã mất hay máy chủ đã xử lý nhưng phản hồi bị mất. Đây là trạng thái **kết quả chưa rõ (unknown outcome)**.

~~~text
Client                         Server
  |                               |
  |------ Request ID = R -------->|
  |                               | tạo đơn hàng
  |                               | lưu đơn thành công
  |<----- Response ID = R --------|  X phản hồi bị mất
  |                               |
  | timeout                       |
  |------ Request ID = R -------->|
  |                               | nhận lại cùng yêu cầu
  |                               | tra cứu kết quả đã lưu
  |<----- Response ID = R --------| trả lại kết quả cũ
  |                               |
~~~

Nếu client tạo request ID mới ở lần retry, máy chủ có thể coi đó là thao tác hoàn toàn mới. Vì vậy, request ID phải được tạo một lần cho một thao tác logic và được giữ nguyên trong mọi lần gửi lại của thao tác đó.

Một timeout chỉ cho biết client chưa nhận được phản hồi trong thời gian chờ. Nó không chứng minh máy chủ chưa nhận hoặc chưa thực hiện yêu cầu.

## 2. Request ID nhận diện một thao tác logic

Request ID là mã duy nhất dùng để nhận diện một yêu cầu ở tầng ứng dụng. Mã này được gửi trong payload UDP cùng loại thao tác và dữ liệu cần xử lý.

Ví dụ thông điệp:

~~~json
{
  "version": 1,
  "request_id": "01J8M5W4QZ7R3P2A6N9T0X1BCD",
  "operation": "create_order",
  "payload": {
    "customer_id": "customer-42",
    "item_id": "item-17",
    "quantity": 2
  }
}
~~~

Máy chủ nên xác định phạm vi duy nhất của mã, chẳng hạn kết hợp:

- Tenant hoặc tài khoản đã xác thực.
- Tên dịch vụ hoặc loại thao tác.
- Request ID do client tạo.

Không nên chỉ dựa vào một ID ngắn có thể trùng giữa các client. Có thể dùng UUID ngẫu nhiên, ULID hoặc một mã ngẫu nhiên đủ dài. Mã phải được tạo một lần khi bắt đầu thao tác, lưu lại nếu client cần tiếp tục sau khi tiến trình khởi động lại, và không thay đổi khi retry.

Phân biệt hai trường hợp:

| Tình huống | Request ID |
|---|---|
| Gửi lại vì timeout, chưa biết kết quả | Giữ nguyên ID ban đầu. |
| Người dùng chủ động tạo một thao tác mới | Tạo ID mới. |
| Client khởi động lại và tiếp tục thao tác còn kết quả chưa rõ | Đọc lại ID đã lưu và tiếp tục dùng ID đó. |
| Cùng thao tác được gửi qua nhiều đường truyền hoặc worker | Các bản gửi phải mang cùng ID. |

Request ID chỉ nhận diện thao tác. Nó không phải mật khẩu, không chứng minh người gửi có quyền thực hiện thao tác và không tự ngăn giả mạo. Máy chủ vẫn phải xác thực client và kiểm tra quyền trên từng yêu cầu.

## 3. Tính lũy đẳng là gì?

Một thao tác có tính lũy đẳng nếu thực hiện một lần hay lặp lại nhiều lần với cùng đầu vào đều dẫn tới cùng trạng thái cuối cùng theo định nghĩa nghiệp vụ.

Ví dụ:

- Đặt trạng thái thiết bị thành OFF: gửi lại yêu cầu vẫn để thiết bị ở trạng thái OFF.
- Đặt cấu hình nhiệt độ thành 22°C: gửi lại vẫn giữ cấu hình 22°C.
- Ghi nhận một khoản thanh toán: nếu thao tác tạo giao dịch mới mỗi lần, nó không tự lũy đẳng; cần khóa chống trùng để một request ID chỉ tạo ra một giao dịch.

So sánh:

| Thao tác | Có lũy đẳng tự nhiên? | Lý do |
|---|---|---|
| SET trạng thái = OFF | Thường có | Lặp lại vẫn đặt cùng trạng thái. |
| SET cấu hình = 22 | Thường có | Giá trị cuối không đổi sau lần đầu. |
| INCREMENT số dư thêm 10 | Không | Mỗi lần chạy làm số dư tăng thêm 10. |
| Tạo một đơn hàng mới | Không | Mỗi lần chạy có thể tạo một đơn hàng mới. |
| Đánh dấu một bản ghi đã đọc | Phụ thuộc thiết kế | Có thể lũy đẳng nếu chỉ đặt cờ thành true; không nếu mỗi lần đều phát sinh tác động phụ. |

Tính lũy đẳng phải xét toàn bộ tác động nghiệp vụ, không chỉ câu lệnh ghi dữ liệu chính. Ví dụ, một API đặt trạng thái thiết bị thành OFF có thể lặp lại an toàn ở cơ sở dữ liệu nhưng lại gửi thông báo tính phí mỗi lần gọi. Khi đó toàn bộ thao tác vẫn chưa lũy đẳng.

Với thao tác không lũy đẳng như tạo đơn hàng hoặc cộng số dư, máy chủ cần cơ chế chống trùng theo request ID. Tính lũy đẳng của nghiệp vụ và kho request ID thường được dùng cùng nhau.

## 4. Quy trình chống trùng ở phía máy chủ

Một thiết kế cơ bản lưu request ID, dấu vân tay của yêu cầu, trạng thái xử lý và phản hồi đã tạo.

| Trường dữ liệu | Mục đích |
|---|---|
| Scope / Client ID | Giới hạn phạm vi duy nhất của request ID. |
| Request ID | Nhận diện một thao tác logic. |
| Request hash | Phát hiện cùng ID nhưng nội dung yêu cầu khác. |
| Status | Cho biết yêu cầu đang xử lý hay đã hoàn tất. |
| Response | Lưu kết quả để trả lại khi nhận bản sao. |
| Created / Expires At | Quản lý thời điểm tạo và thời hạn lưu khóa. |

Luồng xử lý:

1. Xác thực client, kiểm tra quyền và xác thực cấu trúc datagram.
2. Đọc request ID và tính hash từ nội dung yêu cầu đã chuẩn hóa.
3. Tra cứu khóa theo phạm vi client, loại thao tác và request ID.
4. Nếu chưa tồn tại, giành quyền xử lý khóa một cách nguyên tử.
5. Thực hiện tác động nghiệp vụ và lưu kết quả cùng bản ghi idempotency trong một giao dịch nhất quán.
6. Khi hoàn tất, trả phản hồi có cùng request ID.
7. Nếu nhận lại cùng request ID và cùng request hash, trả kết quả đã lưu mà không thực hiện tác động lần nữa.
8. Nếu cùng request ID nhưng request hash khác, từ chối bằng lỗi xung đột.

Quy trình này cần được thực hiện ở máy chủ. Nếu chỉ client tự ghi nhớ request ID mà server không lưu trạng thái chống trùng, server vẫn có thể thực hiện một thao tác nhiều lần.

## 5. Lưu kết quả nguyên tử để tránh lỗi khi máy chủ gặp sự cố

Điểm khó nhất là thời điểm máy chủ thực hiện tác động và ghi nhận request ID. Nếu hai việc này tách rời, máy chủ có thể gặp sự cố ở giữa.

Ví dụ lỗi:

~~~text
1. Server tạo đơn hàng thành công.
2. Server chưa kịp lưu request ID đã xử lý.
3. Tiến trình bị dừng hoặc máy chủ khởi động lại.
4. Client retry cùng request ID.
5. Server không tìm thấy khóa và tạo đơn hàng thứ hai.
~~~

Với dữ liệu nằm trong cùng cơ sở dữ liệu quan hệ, nên đặt bản ghi idempotency, tác động nghiệp vụ và kết quả phản hồi trong cùng một transaction. Một ràng buộc UNIQUE trên khóa idempotency giúp chỉ một worker giành được quyền tạo bản ghi cho một request ID.

Ví dụ cấu trúc bảng SQL:

~~~sql
CREATE TABLE idempotency_records (
    client_scope   TEXT NOT NULL,
    operation      TEXT NOT NULL,
    request_id     TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    status         TEXT NOT NULL,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (client_scope, operation, request_id)
);
~~~

Mã giả cho xử lý phía server:

~~~text
handle(request):
    authenticate_and_authorize(request)

    key = (client_scope, operation, request.request_id)
    digest = hash(canonicalize(request))

    BEGIN TRANSACTION

    record = find_idempotency_record(key)

    if record exists:
        if record.request_hash != digest:
            ROLLBACK
            return CONFLICT

        if record.status == COMPLETED:
            saved_response = record.response
            COMMIT
            return saved_response

        if record.status == IN_PROGRESS:
            COMMIT
            return IN_PROGRESS

    else:
        insert_record(key, digest, status=IN_PROGRESS)

    result = apply_business_change(request)
    response = build_response(request.request_id, result)

    update_record(
        key,
        status=COMPLETED,
        response=response
    )

    COMMIT
    return response
~~~

Đây là luồng khái niệm; triển khai thực tế cần xử lý tranh chấp UNIQUE, khóa hàng, isolation level và lỗi transaction theo cơ sở dữ liệu đang dùng. Không được để hai worker cùng thấy một khóa chưa tồn tại rồi cùng thực hiện tác động.

Với transaction có tác động bên ngoài cơ sở dữ liệu, chẳng hạn gọi cổng thanh toán hoặc điều khiển thiết bị, một transaction SQL đơn lẻ không thể tự bảo đảm nguyên tử xuyên qua dịch vụ bên ngoài. Khi đó cần thêm một trong các cơ chế như transactional outbox, inbox ở dịch vụ nhận, khóa idempotency được hỗ trợ bởi dịch vụ bên ngoài hoặc quy trình đối soát. Phải xác định rõ ranh giới nào được bảo đảm chống trùng.

## 6. Xử lý hai bản sao đến đồng thời

Hai datagram có cùng request ID có thể đến máy chủ gần như cùng lúc. Chỉ kiểm tra kiểu “nếu chưa có thì tạo” là không đủ:

~~~text
Worker A: tra cứu -> chưa có
Worker B: tra cứu -> chưa có
Worker A: tạo đơn
Worker B: tạo đơn
~~~

Cả hai worker đều có thể vượt qua bước kiểm tra trước khi một worker ghi khóa. Kết quả là tác động bị lặp.

Cần một cơ chế giành quyền nguyên tử, ví dụ:

- Khóa chính hoặc UNIQUE constraint cho bộ khóa idempotency.
- INSERT có xử lý xung đột.
- Transaction với khóa hàng hoặc mức cô lập phù hợp.
- Một bản ghi IN_PROGRESS mà chỉ một worker có quyền chuyển sang xử lý.

Khi một bản sao khác đến trong lúc yêu cầu đầu tiên đang xử lý, máy chủ có thể trả trạng thái IN_PROGRESS để client chờ và retry sau, hoặc giữ yêu cầu chờ kết quả trong giới hạn thời gian. Khi đã hoàn tất, các bản sao tiếp theo nhận cùng phản hồi đã lưu.

Lưu ý về transaction: trong mô hình một transaction ngắn ở mục trước, bản ghi IN_PROGRESS chưa commit thường chưa hiển thị cho transaction khác. Bản sao đồng thời có thể phải chờ ràng buộc UNIQUE hoặc transaction của worker đầu tiên; sau khi transaction đó commit, worker còn lại đọc kết quả COMPLETED. Trạng thái IN_PROGRESS chỉ có thể được worker khác nhìn thấy sớm nếu thiết kế chủ động commit một bản ghi giữ chỗ riêng trước khi thực hiện công việc. Hai mô hình này có quy trình khóa và phục hồi khác nhau, không nên trộn lẫn.

Không nên giữ transaction hoặc khóa cơ sở dữ liệu trong thời gian chờ mạng không giới hạn. Nếu tác động kéo dài, cần thiết kế lease, heartbeat, phục hồi worker bị chết và quy tắc xác định khi nào một bản ghi IN_PROGRESS có thể được tiếp quản. Việc tiếp quản phải bảo đảm worker cũ không thể tiếp tục tạo tác động sau khi mất quyền xử lý.

## 7. Cùng request ID nhưng payload khác

Một lỗi thiết kế phổ biến là chỉ kiểm tra request ID mà không kiểm tra nội dung yêu cầu. Client có thể vô tình tái sử dụng ID cho một thao tác khác, hoặc một bên gửi không đáng tin cậy có thể cố tình gửi nội dung khác dưới ID đã tồn tại.

Ví dụ:

~~~text
Request ID = R
Lần 1: create_order, item = A, quantity = 1
Lần 2: create_order, item = B, quantity = 5
~~~

Máy chủ không được trả kết quả của lần 1 như thể đó là kết quả của lần 2, cũng không được thực hiện lần 2 dưới khóa cũ. Máy chủ nên tính request hash từ biểu diễn chuẩn hóa của thao tác và payload, sau đó so sánh hash khi nhận lại cùng khóa.

Nếu ID giống nhưng hash khác, trả lỗi xung đột như IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST. Client cần điều tra lỗi quản lý ID và tạo request ID mới cho thao tác logic mới.

Việc chuẩn hóa phải có quy tắc rõ ràng: cùng một yêu cầu không được tạo hash khác chỉ vì thứ tự trường JSON, khoảng trắng hoặc cách biểu diễn tương đương. Có thể chuẩn hóa cấu trúc, phiên bản giao thức và các trường có ý nghĩa trước khi băm. Không đưa các trường biến động như thời điểm gửi lại vào hash nếu chúng không phải nội dung nghiệp vụ.

## 8. Client retry bằng cùng request ID

Client cần phân biệt thao tác mới với lần gửi lại. Request ID phải được tạo trước lần gửi đầu và gắn với toàn bộ dữ liệu của thao tác. Khi timeout, client gửi lại đúng request ID và cùng nội dung nghiệp vụ.

Ví dụ Python minh họa gửi lại một thông điệp UDP:

~~~python
import json
import socket
import uuid

request = {
    "version": 1,
    "request_id": str(uuid.uuid4()),
    "operation": "set_device_state",
    "payload": {
        "device_id": "device-17",
        "state": "OFF"
    }
}

wire_data = json.dumps(
    request,
    separators=(",", ":"),
    sort_keys=True
).encode("utf-8")

server_address = ("192.0.2.10", 9000)
attempt_delays = [1.0, 2.0, 4.0]

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(attempt_delays[0])

    for attempt, delay in enumerate(attempt_delays, start=1):
        sock.sendto(wire_data, server_address)

        try:
            response_data, source = sock.recvfrom(2048)
            response = json.loads(response_data.decode("utf-8"))

            if response.get("request_id") != request["request_id"]:
                continue

            print("Result:", response)
            break
        except socket.timeout:
            if attempt == len(attempt_delays):
                print("Outcome unknown; keep request ID for later reconciliation")
                break

            sock.settimeout(attempt_delays[attempt])
~~~

Trong ví dụ, cùng một byte sequence được gửi lại nên request ID và payload không thay đổi. Đây là ví dụ minh họa retry; ứng dụng thực tế còn cần:

- Xác thực phản hồi và kiểm tra đúng request ID.
- Kiểm tra địa chỉ nguồn hoặc xác thực mật mã theo mô hình bảo mật.
- Dùng thời gian chờ tổng thể và số lần retry có giới hạn.
- Thêm jitter để nhiều client không đồng loạt gửi lại.
- Tuân thủ giới hạn tốc độ và congestion control ở tầng ứng dụng.
- Lưu request ID cùng trạng thái thao tác nếu cần phục hồi sau khi client khởi động lại.

Khi hết số lần retry, không nên tự động tạo một request ID mới để thử lại thao tác chưa rõ kết quả. Hãy giữ trạng thái UNKNOWN và dùng cùng khóa để tra cứu hoặc tiếp tục retry trong chính sách cho phép.

## 9. Thời hạn lưu idempotency key

Kho chống trùng không thể xóa khóa quá sớm. Nếu client có thể retry trong 24 giờ nhưng server xóa khóa sau 5 phút, một bản retry đến muộn có thể bị xử lý như thao tác mới.

Thời hạn lưu nên dựa trên:

- Khoảng thời gian client được phép retry.
- Thời gian tối đa datagram hoặc bản sao có thể còn tồn tại trong hệ thống.
- Thời gian gián đoạn, hàng đợi và khôi phục của dịch vụ.
- Yêu cầu nghiệp vụ về việc không tạo trùng, chẳng hạn thanh toán hoặc tạo đơn.
- Quy tắc lưu trữ và quyền riêng tư của dữ liệu.

| Chính sách | Hệ quả |
|---|---|
| TTL quá ngắn | Khóa hết hạn trước khi retry đến; thao tác có thể chạy lại. |
| TTL đủ dài theo retry horizon | Các lần retry trong khoảng cho phép được nhận diện. |
| Lưu bền vững theo nghiệp vụ | Phù hợp khi trùng lặp có tác động lớn và cần đối soát dài hạn. |
| Xóa khóa ngay khi gửi phản hồi | Nguy hiểm vì phản hồi có thể bị mất và client vẫn retry. |

Không có một TTL phù hợp cho mọi hệ thống. Với thao tác có hậu quả tài chính, có thể cần một mã giao dịch nghiệp vụ bền vững và ràng buộc duy nhất lâu dài, ngay cả khi bản ghi phản hồi idempotency đã hết hạn.

## 10. Chống trùng không đồng nghĩa bảo đảm exactly-once

Trong hệ thống phân tán, client không thể luôn biết một thao tác đã được thực hiện hay chưa chỉ từ việc không nhận được phản hồi. UDP cũng không thể tự bảo đảm một datagram được giao đúng một lần.

Các thuật ngữ cần phân biệt:

- **At-most-once:** hệ thống cố gắng không thực hiện một thao tác quá một lần; một yêu cầu có thể không được thực hiện nếu mất gói hoặc lỗi.
- **At-least-once:** client retry cho đến khi nhận được kết quả hoặc hết chính sách retry; server có thể nhận nhiều bản sao.
- **Effectively-once:** hệ thống có thể nhận và xử lý nhiều lần gửi nhưng dùng idempotency và lưu trạng thái nguyên tử để tạo ra một tác động nghiệp vụ duy nhất trong phạm vi bảo đảm đã định nghĩa.
- **Exactly-once end-to-end:** không nên tuyên bố chỉ dựa trên UDP retry và request ID; tác động bên ngoài, crash, timeout và ranh giới transaction vẫn có thể tạo ra tình huống không chắc chắn.

Một thiết kế thực tế thường chấp nhận truyền ít nhất một lần trong giới hạn retry, sau đó dùng khóa idempotency để chống lặp tác động. Kết quả là hiệu ứng gần như một lần trong phạm vi dữ liệu và thời hạn được bảo vệ, chứ không phải lời hứa rằng mạng chỉ chuyển đúng một datagram.

## 11. Bảo mật và lạm dụng request ID

Request ID không phải cơ chế xác thực. Nếu máy chủ chấp nhận mọi datagram chỉ vì nó chứa một ID hợp lệ, kẻ tấn công có thể giả mạo yêu cầu, chiếm khóa của client khác hoặc làm đầy kho idempotency.

Cần cân nhắc:

- Xác thực thông điệp bằng HMAC hoặc chữ ký số, hoặc dùng một kênh bảo mật phù hợp như DTLS khi yêu cầu bảo mật datagram.
- Ràng buộc khóa với danh tính client đã xác thực, tenant và loại thao tác.
- Giới hạn kích thước payload, số lượng khóa mới và tốc độ yêu cầu.
- Không cho phép một client tra cứu hoặc lấy lại kết quả của client khác.
- Có chính sách chống replay và giới hạn thời gian hợp lý nếu giao thức cần.
- Không dùng request ID dễ đoán làm bằng chứng quyền truy cập.

Một request ID trùng có thể đến từ retry hợp lệ hoặc từ một nguồn giả mạo. Server cần xác thực người gửi trước khi tiết lộ phản hồi đã lưu hoặc thực hiện nghiệp vụ.

## 12. Kiểm thử và chẩn đoán

Để kiểm tra cơ chế chống trùng, hãy thử các tình huống sau trong môi trường kiểm thử:

| Tình huống | Kết quả mong đợi |
|---|---|
| Gửi cùng request ID và payload hai lần tuần tự | Tác động nghiệp vụ chỉ xảy ra một lần; lần sau trả lại kết quả đã lưu. |
| Gửi hai bản sao cùng lúc | Chỉ một worker thực hiện tác động; worker còn lại nhận IN_PROGRESS hoặc kết quả đã hoàn tất. |
| Cùng request ID nhưng payload khác | Server trả lỗi xung đột, không thực hiện thao tác thứ hai. |
| Mất phản hồi sau khi server commit | Client retry cùng ID; server trả lại phản hồi đã lưu. |
| Server khởi động lại sau commit | Khóa và kết quả vẫn tồn tại nếu dùng lưu trữ bền vững. |
| Client khởi động lại trong khi kết quả chưa rõ | Client khôi phục request ID cũ và tiếp tục tra cứu hoặc retry. |
| Retry sau khi khóa hết TTL | Hành vi phải khớp chính sách nghiệp vụ; không được bất ngờ tạo tác động trùng. |

Dùng tcpdump để xác nhận các lần retry thực sự mang cùng request ID trong payload. Wireshark có thể giúp kiểm tra số lượng datagram, thời điểm gửi, địa chỉ nguồn/đích và phản hồi. Tuy nhiên, bản bắt gói không cho biết chắc chắn một transaction cơ sở dữ liệu đã commit; cần đối chiếu log ứng dụng và bản ghi idempotency.

Log nên ghi request ID, client scope, operation, trạng thái xử lý, kết quả và thời điểm. Tránh ghi bí mật hoặc toàn bộ payload nhạy cảm. Khi điều tra, một chuỗi log có cùng request ID giúp phân biệt một thao tác được retry nhiều lần với nhiều thao tác mới.

## 13. Những nhầm lẫn thường gặp

- **UDP chỉ gửi một datagram nên không thể xử lý trùng.** Sai; ứng dụng có thể retry và mạng cũng có thể tạo ra tình huống bản sao được xử lý.
- **Mỗi lần retry phải tạo request ID mới.** Sai; retry cùng một thao tác phải giữ nguyên ID.
- **Chỉ lưu request ID là đủ.** Chưa đủ; cần xác định phạm vi khóa, kiểm tra payload, trạng thái và kết quả.
- **Kiểm tra khóa rồi mới xử lý là an toàn khi có nhiều worker.** Sai; cần giành quyền nguyên tử để ngăn hai worker cùng xử lý.
- **Gửi lại cùng ID luôn an toàn.** Chỉ an toàn nếu server ràng buộc ID với cùng nội dung và lưu tác động cùng kết quả đúng cách.
- **Timeout nghĩa là server chưa thực hiện thao tác.** Sai; phản hồi có thể bị mất sau khi server đã commit.
- **Idempotency key có thể thay thế xác thực.** Sai; nó chỉ nhận diện thao tác và không chứng minh danh tính hay quyền của người gửi.
- **Có idempotency là đã bảo đảm exactly-once.** Sai; bảo đảm chỉ có hiệu lực trong phạm vi transaction, dịch vụ và thời hạn đã thiết kế.

## Kết luận

UDP không tự cung cấp giao hàng đúng một lần. Khi ứng dụng cần retry, hãy tạo một request ID cho mỗi thao tác logic và giữ nguyên ID đó qua mọi lần gửi lại. Máy chủ cần ràng buộc ID với client, loại thao tác và hash của payload; giành quyền xử lý nguyên tử; lưu tác động nghiệp vụ cùng kết quả; rồi trả lại kết quả cũ khi nhận bản sao. Kết hợp chính sách retry có giới hạn, thời hạn lưu khóa phù hợp và xác thực thông điệp sẽ giúp hệ thống xử lý mất phản hồi mà không lặp lại tác động nghiệp vụ ngoài ý muốn.
