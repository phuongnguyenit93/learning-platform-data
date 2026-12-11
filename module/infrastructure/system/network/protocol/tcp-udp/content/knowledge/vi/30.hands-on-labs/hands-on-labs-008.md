# Thử retry và chống xử lý trùng cho thông điệp UDP

UDP gửi datagram độc lập và không tự xác nhận rằng peer đã nhận hoặc xử lý thông điệp. Nếu client gửi một yêu cầu nhưng không nhận phản hồi, client không thể biết chắc yêu cầu đã bị mất trên đường truyền, server chưa xử lý, hay server đã xử lý xong nhưng phản hồi bị mất.

Vì vậy, retry UDP cần được thiết kế ở tầng ứng dụng. Một client có thể gửi lại yêu cầu sau timeout, nhưng việc gửi lại có thể khiến server thực hiện cùng một thao tác nhiều lần. Để tránh tác dụng phụ trùng lặp, mỗi thao tác logic cần một **request ID ổn định**; server lưu kết quả theo ID và trả lại kết quả cũ khi nhận bản gửi lại.

Bài thực hành này tạo một UDP client/server chạy trên loopback. Server tăng một bộ đếm khi nhận lệnh, lưu kết quả theo request ID và cố ý bỏ phản hồi đầu tiên. Client timeout rồi gửi lại đúng thông điệp cũ. Server nhận ra bản trùng và gửi lại phản hồi đã lưu mà không tăng bộ đếm lần thứ hai.

## 1. Điều gì có thể xảy ra khi gửi UDP?

Giả sử client gửi một yêu cầu `increment counter` đến server. Có nhiều kết quả khác nhau:

| Tình huống | Điều client quan sát | Điều server có thể đã làm |
|---|---|---|
| Request bị mất | Không nhận ACK | Chưa nhận và chưa xử lý |
| Request đến, server xử lý, ACK bị mất | Không nhận ACK | Đã thực hiện thao tác |
| Request đến trễ | Timeout trước khi request tới | Có thể xử lý sau timeout |
| ACK đến trễ | Client đã retry hoặc chuyển bước | Server có thể đã xử lý request trước đó |
| Request bị gửi lại và đến nhiều lần | Có thể nhận nhiều phản hồi | Có nguy cơ thực hiện thao tác nhiều lần nếu không chống trùng |

UDP không cung cấp ACK, sequence number hay retransmission ở tầng vận chuyển. Ứng dụng tự định nghĩa các trường này nếu nghiệp vụ cần.

Điểm khó nhất là **timeout không chứng minh thao tác thất bại**. Nếu server đã commit nhưng ACK bị mất, client phải retry với cùng ID hoặc hỏi trạng thái của thao tác; không được tự tạo một ID mới cho cùng hành động logic.

## 2. Phân biệt retry, duplicate detection và idempotency

Ba khái niệm có liên quan nhưng không giống nhau:

- **Retry:** gửi lại yêu cầu khi chưa nhận được phản hồi trong thời hạn.
- **Duplicate detection:** nhận diện một yêu cầu đã từng được xử lý, thường bằng request ID hoặc sequence number.
- **Idempotency:** bảo đảm gửi cùng một thao tác logic nhiều lần không tạo thêm tác dụng phụ sau lần đầu; các lần sau trả lại kết quả đã ghi nhận.

Ví dụ, thao tác đặt giá trị nhiệt độ mục tiêu thành 22°C có thể idempotent nếu cùng một lệnh được áp dụng nhiều lần vẫn cho cùng trạng thái. Thao tác cộng thêm 1 vào bộ đếm không idempotent: thực hiện hai lần sẽ tạo kết quả khác. Request ID cùng kho lưu kết quả giúp server chỉ thực hiện một lần đối với cùng thao tác logic.

| Cách làm | Khi request bị retry | Kết quả |
|---|---|---|
| Không có request ID | Server không nhận ra bản gửi lại | Có thể thực hiện trùng |
| Tạo ID mới cho mỗi lần retry | Mỗi bản gửi trông như thao tác mới | Dedupe không có tác dụng |
| Giữ nguyên ID, server chỉ nhớ ID | Có thể bỏ qua bản trùng | Cần lưu cả kết quả để phản hồi lại |
| Giữ nguyên ID, lưu ID + fingerprint + kết quả | Bản trùng được nhận diện và trả lại kết quả cũ | Phù hợp hơn cho thao tác có tác dụng phụ |

Request ID phải được tạo một lần cho mỗi thao tác logic, trước lần gửi đầu tiên. Tất cả lần retry của thao tác đó dùng cùng ID và cùng nội dung nghiệp vụ.

## 3. Giao thức ứng dụng cho bài lab

Bài lab dùng JSON nhỏ trong một UDP datagram. Client gửi:

~~~json
{
  "client_id": "sensor-A",
  "request_id": "a-unique-operation-id",
  "operation": "increment_counter",
  "payload": {
    "value": 1
  }
}
~~~

Server trả phản hồi:

~~~json
{
  "client_id": "sensor-A",
  "request_id": "a-unique-operation-id",
  "status": "committed",
  "result": {
    "counter": 1
  }
}
~~~

Các trường có vai trò:

| Trường | Mục đích |
|---|---|
| `client_id` | Phân vùng request ID theo client hoặc principal |
| `request_id` | Định danh duy nhất của thao tác logic |
| `operation` | Loại thao tác server được yêu cầu |
| `payload` | Tham số nghiệp vụ |
| `status` | Trạng thái xử lý mà ứng dụng định nghĩa |
| `result` | Kết quả cần trả lại khi retry |

Server cũng tính fingerprint từ toàn bộ request đã chuẩn hóa. Nếu cùng `(client_id, request_id)` xuất hiện với fingerprint khác, server từ chối vì một ID không được đại diện cho hai nội dung khác nhau.

Trong hệ thống thật, `client_id` phải gắn với danh tính đã xác thực. Không tin một trường client ID do mạng gửi lên nếu chưa có cơ chế xác thực phù hợp.

## 4. Server UDP: lưu kết quả và bỏ qua tác dụng phụ trùng

Lưu đoạn sau thành `udp_server.py`. Server bind vào loopback port `9100`. Để minh họa ACK bị mất, server cố ý không gửi phản hồi cho thao tác hợp lệ đầu tiên sau khi đã lưu kết quả. Khi client retry cùng request ID, server trả lại kết quả đã lưu và không tăng bộ đếm lần nữa.

~~~python
import hashlib
import json
import socket

HOST = "127.0.0.1"
PORT = 9100
MAX_DATAGRAM = 1200

# Demo only: in-memory state is lost when the process restarts.
dedupe_store = {}
counter = 0
drop_first_ack = True


def encode_json(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def make_error(client_id, request_id, message):
    return {
        "client_id": client_id,
        "request_id": request_id,
        "status": "rejected",
        "error": message,
    }


def main():
    global counter, drop_first_ack

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP server listening on {HOST}:{PORT}")

        while True:
            raw, peer = sock.recvfrom(MAX_DATAGRAM + 1)

            if len(raw) > MAX_DATAGRAM:
                print("Dropped oversized datagram from", peer)
                continue

            try:
                request = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                sock.sendto(encode_json(make_error("", "", "invalid JSON")), peer)
                continue

            if not isinstance(request, dict):
                sock.sendto(encode_json(make_error("", "", "request must be an object")), peer)
                continue

            client_id = request.get("client_id")
            request_id = request.get("request_id")

            if not isinstance(client_id, str) or not client_id or len(client_id) > 64:
                sock.sendto(encode_json(make_error("", "", "invalid client_id")), peer)
                continue

            if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
                sock.sendto(encode_json(make_error(client_id, "", "invalid request_id")), peer)
                continue

            # Canonical serialization makes the fingerprint independent
            # of JSON whitespace and object-key order.
            fingerprint = hashlib.sha256(encode_json(request)).hexdigest()
            dedupe_key = (client_id, request_id)

            if dedupe_key in dedupe_store:
                saved_fingerprint, saved_response = dedupe_store[dedupe_key]

                if fingerprint != saved_fingerprint:
                    response = make_error(
                        client_id,
                        request_id,
                        "request_id reused with different content",
                    )
                    sock.sendto(encode_json(response), peer)
                    print("Rejected reused ID with changed payload:", dedupe_key)
                    continue

                # Duplicate: return the previous result without re-running
                # the operation or changing the counter.
                print("Duplicate request; returning cached result:", dedupe_key)
                sock.sendto(encode_json(saved_response), peer)
                continue

            operation = request.get("operation")
            payload = request.get("payload", {})

            if operation != "increment_counter" or not isinstance(payload, dict):
                response = make_error(client_id, request_id, "unsupported operation")
                sock.sendto(encode_json(response), peer)
                continue

            value = payload.get("value")
            if not isinstance(value, int) or isinstance(value, bool):
                response = make_error(client_id, request_id, "value must be an integer")
                sock.sendto(encode_json(response), peer)
                continue

            # Apply the side effect once for this key in this running demo.
            counter += value
            response = {
                "client_id": client_id,
                "request_id": request_id,
                "status": "committed",
                "result": {"counter": counter},
            }

            # Save fingerprint and result before sending the ACK.
            dedupe_store[dedupe_key] = (fingerprint, response)
            print(f"Applied operation once. counter={counter}, key={dedupe_key}")

            if drop_first_ack:
                drop_first_ack = False
                print("DEMO: intentionally dropping the first ACK")
                continue

            sock.sendto(encode_json(response), peer)


if __name__ == "__main__":
    main()
~~~

Điểm quan trọng là server lưu fingerprint và response **trước khi** gửi ACK. Nếu ACK bị mất, bản retry tìm thấy khóa đã lưu và nhận lại response cũ. Với code demo, kho dedupe và bộ đếm chỉ nằm trong RAM; restart server sẽ xóa chúng.

## 5. Client UDP: timeout và retry cùng request ID

Lưu đoạn sau thành `udp_client.py`. Client tạo request ID một lần, serialize request một lần rồi gửi lại đúng các byte đó khi timeout. Server cố ý bỏ ACK đầu tiên nên lần gửi đầu sẽ timeout; lần retry tiếp theo nhận response đã lưu.

~~~python
import json
import socket
import uuid

SERVER = ("127.0.0.1", 9100)
CLIENT_ID = "sensor-A"
ACK_TIMEOUT_SECONDS = 1.0
MAX_ATTEMPTS = 4


def main():
    request_id = str(uuid.uuid4())

    request = {
        "client_id": CLIENT_ID,
        "request_id": request_id,
        "operation": "increment_counter",
        "payload": {"value": 1},
    }
    packet = json.dumps(
        request, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")

    print("Operation request_id:", request_id)

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(ACK_TIMEOUT_SECONDS)

        for attempt in range(1, MAX_ATTEMPTS + 1):
            print(f"Attempt {attempt}/{MAX_ATTEMPTS}: sending same request ID")
            sock.sendto(packet, SERVER)

            try:
                raw_response, peer = sock.recvfrom(2048)
            except socket.timeout:
                print("ACK timeout; the operation result is unknown")
                continue

            if peer != SERVER:
                print("Ignoring response from unexpected peer:", peer)
                continue

            try:
                response = json.loads(raw_response.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                print("Ignoring malformed response")
                continue

            if response.get("request_id") != request_id:
                print("Ignoring response for another request")
                continue

            if response.get("client_id") != CLIENT_ID:
                print("Ignoring response for another client")
                continue

            if response.get("status") == "committed":
                print("Operation committed:", response["result"])
            else:
                print("Operation rejected:", response.get("error"))
            break
        else:
            print(
                "No valid ACK after all attempts. "
                "The final operation status is unknown; query by request_id."
            )


if __name__ == "__main__":
    main()
~~~

Mọi lần retry dùng cùng `request_id` và cùng `packet`. Không tạo UUID mới bên trong vòng lặp. Nếu tạo ID mới cho mỗi lần gửi, server sẽ xem mỗi lần retry là một thao tác khác và có thể tăng bộ đếm nhiều lần.

## 6. Chạy bài lab và quan sát ACK bị mất

Mở hai terminal trong cùng thư mục.

Terminal 1 — chạy server:

~~~bash
python udp_server.py
~~~

Kết quả ban đầu:

~~~text
UDP server listening on 127.0.0.1:9100
~~~

Terminal 2 — chạy client:

~~~bash
python udp_client.py
~~~

Client sẽ gửi lần đầu, chờ ACK và timeout. Server đã tăng counter, lưu kết quả rồi cố ý bỏ ACK. Client gửi lại cùng request ID; server nhận diện duplicate và gửi response đã lưu.

Kết quả client dự kiến:

~~~text
Operation request_id: <generated-id>
Attempt 1/4: sending same request ID
ACK timeout; the operation result is unknown
Attempt 2/4: sending same request ID
Operation committed: {'counter': 1}
~~~

Kết quả server dự kiến:

~~~text
Applied operation once. counter=1, key=('sensor-A', '<generated-id>')
DEMO: intentionally dropping the first ACK
Duplicate request; returning cached result: ('sensor-A', '<generated-id>')
~~~

Giá trị counter vẫn là 1. Server không chạy lại thao tác khi nhận bản retry.

Chạy một client mới sẽ tạo request ID mới và thực hiện một thao tác mới, vì vậy counter tăng lên 2. Đó là hành vi đúng: hai ID khác nhau biểu thị hai thao tác logic khác nhau.

## 7. Thử nghiệm các tình huống lỗi

### Thử A — ACK bị mất sau khi server đã xử lý

Đây là tình huống được mô phỏng mặc định. Server lưu kết quả, bỏ ACK đầu tiên và trả kết quả cũ khi client retry. Kỳ vọng: counter chỉ tăng một lần.

### Thử B — Client retry nhiều lần

Có thể giảm timeout client xuống 0.1 giây hoặc tăng tải để quan sát nhiều lần gửi. Tất cả lần retry phải giữ nguyên request ID. Server có thể nhận một hoặc nhiều bản sao; mỗi bản sao hợp lệ đều nhận cùng kết quả đã lưu.

### Thử C — Cùng ID nhưng payload khác

Giữ nguyên `client_id` và `request_id` của một request đã xử lý, nhưng đổi `payload.value` từ 1 thành 5. Server tính fingerprint khác và trả `rejected`. Nó không được thực hiện thao tác thứ hai.

Một request ID chỉ đại diện cho một nội dung logic. Tái sử dụng ID cho payload khác là lỗi protocol hoặc dấu hiệu client có bug.

### Thử D — Server không chạy

Dừng server rồi chạy client. Client sẽ timeout hết số lần thử. Kết quả thao tác chưa được xác nhận. Sau khi server khởi động lại, client có thể retry cùng request ID nếu thao tác chưa hết deadline và chính sách cho phép.

Trong ví dụ demo, restart server làm mất bộ đếm và dedupe store. Hệ thống thật phải lưu trạng thái bền vững nếu cần phục hồi qua restart.

### Thử E — Gửi lại bằng request ID mới

Thay client để tạo UUID mới cho mỗi lần retry. Server sẽ xem mỗi packet là một thao tác mới và counter tăng nhiều lần. Đây là lỗi thường gặp khi retry một thao tác có tác dụng phụ.

## 8. Quan sát UDP packet bằng Wireshark hoặc tcpdump

Bắt capture trên loopback trước khi chạy client.

Linux:

~~~bash
# Xem UDP port 9100
sudo tcpdump -ni lo -nn -tttt 'udp port 9100'

# Lưu packet để mở bằng Wireshark
sudo tcpdump -ni lo -s 0 -w udp-retry-lab.pcap 'udp port 9100'
~~~

Windows: chọn Npcap Loopback Adapter trong Wireshark, sau đó dùng display filter:

~~~text
udp.port == 9100
~~~

Trong capture, bạn sẽ thấy client gửi request datagram, server không gửi phản hồi đầu tiên, client gửi lại request và server gửi response. Nếu payload chưa mã hóa, Wireshark có thể hiển thị JSON. Kiểm tra `request_id` trong từng datagram để xác nhận các lần gửi thuộc cùng thao tác.

UDP không có sequence number ở header. Request ID ở payload là trường do ứng dụng định nghĩa; Wireshark không tự hiểu ngữ nghĩa idempotency của nó nếu không có dissector riêng.

## 9. Thiết kế timeout và backoff

Không nên retry liên tục trong một vòng lặp không có giới hạn. Retry quá nhanh có thể tạo thêm tải khi server hoặc mạng đang quá tải.

Một chính sách cơ bản:

1. Đặt timeout ACK phù hợp với RTT và thời gian xử lý dự kiến.
2. Khi timeout, gửi lại cùng request ID và cùng nội dung.
3. Tăng thời gian chờ theo exponential backoff.
4. Thêm jitter ngẫu nhiên để nhiều client không đồng loạt retry.
5. Giới hạn số lần thử hoặc deadline tổng.
6. Sau khi hết retry, đánh dấu trạng thái là **unknown/pending**, không tự kết luận thao tác thất bại.
7. Tra cứu trạng thái theo request ID hoặc chờ một cơ chế reconciliation.

Ví dụ lịch chờ minh họa với timeout ban đầu 0.5 giây, hệ số tăng 2 và giới hạn 4 giây:

| Lần thử | Thời gian chờ ACK trước lần kế tiếp |
|---:|---:|
| 1 | 0.5 giây |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| Sau giới hạn | Dừng hoặc chuyển sang tra cứu trạng thái |

Đây chỉ là ví dụ, không phải thông số mặc định cho mọi ứng dụng. Chọn timeout theo RTT, thời gian xử lý, deadline nghiệp vụ và đặc tính mạng. Có thể dùng full jitter: chọn ngẫu nhiên khoảng từ 0 đến giá trị backoff hiện tại.

## 10. Request ID, sequence number và ACK khác nhau thế nào?

| Trường | Mục đích | Phạm vi |
|---|---|---|
| Request ID | Nhận diện một thao tác logic qua các lần retry | Từng yêu cầu nghiệp vụ |
| Sequence number | Biểu thị thứ tự trong một luồng hoặc phiên | Một client/session/stream |
| ACK ID | Chỉ ra yêu cầu nào đã được nhận hoặc xử lý | Phản hồi cho request cụ thể |
| Timestamp | Ghi thời điểm tạo/gửi để đo trễ hoặc áp dụng deadline | Quan sát và policy |
| Idempotency key | Khóa để server tra cứu kết quả thao tác đã thực hiện | Tác dụng phụ nghiệp vụ |

Request ID không tự sắp xếp datagram. Nếu ứng dụng cần thứ tự, nó phải thêm sequence number và quy tắc xử lý out-of-order. Một request có thể đến sau request tiếp theo; server cần quyết định có buffer, từ chối hay xử lý độc lập.

ACK cũng cần định nghĩa rõ nghĩa:

- `received`: server đã nhận và parse request.
- `accepted`: server đã nhận trách nhiệm xử lý hoặc xếp hàng.
- `committed`: tác dụng phụ đã được lưu bền vững theo cam kết của ứng dụng.
- `completed`: toàn bộ công việc bất đồng bộ đã hoàn tất.
- `rejected`: request không được chấp nhận hoặc không hợp lệ.

Không trả `committed` trước khi trạng thái nghiệp vụ thực sự được commit. Nếu server xử lý bất đồng bộ, có thể trả `accepted` cùng job ID và cung cấp API/query status để client theo dõi kết quả cuối.

## 11. Chống trùng trong hệ thống thật

Kho dedupe trong RAM chỉ đủ cho bài lab. Production cần quyết định:

- Khóa dedupe có phạm vi theo tenant, client, tài khoản hay loại thao tác?
- Request ID được lưu bao lâu?
- Kết quả response có được lưu để trả lại khi retry không?
- Nếu cùng ID nhưng payload khác, hệ thống trả lỗi nào?
- Hai worker nhận cùng request đồng thời thì khóa hoặc transaction nào ngăn cả hai cùng xử lý?
- Server crash ở giữa thao tác thì lần retry tiếp theo khôi phục ra sao?
- Khi hết thời hạn lưu ID, client cũ còn có thể retry không?

Một bảng idempotency trong database có thể có cấu trúc khái quát:

~~~sql
CREATE TABLE idempotency_records (
    principal_id   VARCHAR(128) NOT NULL,
    request_id     VARCHAR(128) NOT NULL,
    request_hash   CHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (principal_id, request_id)
);
~~~

Khi xử lý request, server cần phối hợp lưu idempotency record và tác dụng phụ trong cùng transaction nếu chúng thuộc cùng database:

1. Xác thực principal và kiểm tra request.
2. Bắt đầu transaction.
3. Tạo hoặc khóa record `(principal_id, request_id)`.
4. Nếu record đã hoàn tất và hash trùng, đọc response đã lưu.
5. Nếu record tồn tại nhưng hash khác, rollback và từ chối.
6. Nếu là request mới, thực hiện thay đổi nghiệp vụ.
7. Lưu kết quả response và trạng thái committed.
8. Commit transaction.
9. Sau commit mới gửi ACK `committed`.

Unique constraint giúp xử lý race giữa hai bản retry đến gần như đồng thời. Ứng dụng phải xử lý unique-key conflict bằng cách đọc record đã được worker khác tạo, không được tiếp tục thực hiện side effect lần nữa.

Nếu side effect nằm ngoài database, ví dụ gọi dịch vụ thanh toán hoặc điều khiển thiết bị, transaction database đơn thuần không thể bao trọn thao tác bên ngoài. Cần idempotency key được dịch vụ đích hỗ trợ, transactional outbox, workflow có trạng thái hoặc cơ chế reconciliation phù hợp.

## 12. Vì sao không thể hứa “exactly once” chỉ bằng UDP retry?

Mạng có thể mất request, mất ACK, nhân bản datagram hoặc đảo thứ tự. Client có thể retry vì không biết server đã xử lý chưa. Không có cách nào để client suy ra kết quả chắc chắn chỉ từ việc ACK không đến.

Một thiết kế thực tế thường đạt được:

- **At-least-once delivery attempt:** client retry đến khi nhận phản hồi hoặc hết deadline; server có thể nhận nhiều bản.
- **At-most-once side effect trong phạm vi kho idempotency:** server dùng khóa duy nhất và lưu kết quả để không áp dụng lại thao tác đã commit.
- **Kết quả có thể truy vấn:** client tra cứu trạng thái bằng request ID khi ACK không đến.

“Exactly once” ở mức nghiệp vụ chỉ có thể được mô hình hóa khi trạng thái dedupe và side effect được phối hợp bền vững, đồng thời mọi hệ thống phụ thuộc cũng hỗ trợ idempotency hoặc reconciliation. Chỉ thêm ACK và retry vào UDP không tạo ra bảo đảm exactly-once.

## 13. Bảo vệ retry khỏi overload và lạm dụng

Retry làm tăng lưu lượng. Khi server chậm hoặc mạng mất packet, nhiều client cùng retry có thể tạo retry storm.

Các biện pháp nên có:

- Exponential backoff và jitter.
- Giới hạn số lần retry và deadline tổng.
- Rate limit theo client/principal.
- Giới hạn kích thước datagram và số request đang chờ.
- Giới hạn số ID dedupe và thời gian lưu.
- Theo dõi tỷ lệ timeout, retry, duplicate và request bị từ chối.
- Không gửi ACK phản hồi lớn cho request nhỏ không xác thực; tránh khuếch đại lưu lượng.
- Xác thực thông điệp bằng DTLS hoặc cơ chế mật mã phù hợp khi cần.
- Chống replay theo principal, request ID, deadline và chính sách nghiệp vụ.

Không dùng checksum UDP như cơ chế xác thực. Checksum phát hiện một số lỗi dữ liệu; nó không chứng minh người gửi là ai và không chống giả mạo.

## 14. Đo và chẩn đoán hành vi retry

Ghi log theo request ID để ghép các lần gửi và xử lý:

| Metric/log | Câu hỏi cần trả lời |
|---|---|
| `requests_received_total` | Server nhận bao nhiêu datagram? |
| `requests_committed_total` | Bao nhiêu thao tác mới đã commit? |
| `duplicate_requests_total` | Bao nhiêu bản retry/duplicate được nhận diện? |
| `ack_timeout_total` | Client timeout bao nhiêu lần? |
| `retry_attempts_total` | Mỗi request cần bao nhiêu lần gửi? |
| `request_processing_seconds` | Server xử lý mất bao lâu? |
| `idempotency_conflict_total` | Có ID bị tái sử dụng với payload khác không? |
| `pending_unknown_total` | Có bao nhiêu request hết retry nhưng chưa xác định kết quả? |

Một request ID có nhiều lần receive nhưng chỉ một lần committed là dấu hiệu dedupe đang hoạt động. Nếu receive và committed tăng cùng số lần retry, cần kiểm tra khóa idempotency, transaction và cách client tạo ID.

Capture bằng tcpdump/Wireshark cho biết datagram có được gửi/nhận ở điểm quan sát hay không. Log ứng dụng cho biết request đã parse, commit hoặc bị từ chối. Cần kết hợp cả hai để phân biệt packet loss với ACK loss và lỗi xử lý.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tạo request ID mới ở mỗi retry | Server coi mỗi lần là thao tác mới | Tạo ID một lần trước vòng retry |
| Server thực hiện side effect trước khi lưu idempotency record | Crash có thể khiến retry thực hiện side effect lần nữa | Ghi record và side effect trong cùng transaction nếu có thể |
| Chỉ lưu request ID, không lưu response | Server biết request trùng nhưng không thể trả kết quả cũ chính xác | Lưu fingerprint, status và response |
| Cùng ID nhưng payload khác | Một khóa đại diện cho hai ý nghĩa | So sánh fingerprint và từ chối xung đột |
| ACK chỉ có nghĩa “đã nhận” nhưng client hiểu là “đã commit” | Client báo thành công quá sớm | Định nghĩa trạng thái ACK rõ ràng |
| Retry liên tục không backoff | Tạo retry storm và tăng congestion | Backoff, jitter, rate limit và deadline |
| Dedupe cache hết hạn quá sớm | Request cũ có thể thực hiện lại | Chọn retention theo retry window và rủi ro nghiệp vụ |
| Chỉ lưu dedupe trong RAM | Restart làm mất lịch sử | Dùng kho bền vững cho side effect quan trọng |
| Tin client_id do packet tự khai | Client giả mạo hoặc va chạm namespace | Gắn khóa idempotency với principal đã xác thực |
| Gọi retry là exactly-once | Bỏ qua crash window và hệ thống phụ thuộc | Mô tả chính xác delivery attempt, idempotent effect và reconciliation |

## 16. Checklist thiết kế UDP retry

- [ ] Mỗi thao tác logic có request ID duy nhất.
- [ ] Client tạo ID một lần và giữ nguyên ID qua mọi lần retry.
- [ ] Retry gửi lại cùng nội dung hoặc cùng fingerprint.
- [ ] Server lưu fingerprint và response của thao tác đã xử lý.
- [ ] Bản trùng nhận lại response cũ mà không lặp side effect.
- [ ] Cùng ID nhưng nội dung khác bị từ chối.
- [ ] Dedupe và side effect được commit nhất quán.
- [ ] ACK phân biệt received, accepted, committed và completed.
- [ ] Timeout, backoff, jitter, retry limit và deadline được định nghĩa.
- [ ] Client có cách query trạng thái khi kết quả không xác định.
- [ ] Dedupe record có retention phù hợp với thời hạn retry.
- [ ] Có xác thực, rate limit và giới hạn datagram.
- [ ] Metrics theo dõi retry, duplicate, commit và conflict.

## 17. Tự kiểm tra

1. **Client timeout sau khi gửi UDP request.** Không thể kết luận server chưa xử lý; request hoặc ACK có thể đã bị mất.
2. **Client retry với cùng request ID và cùng payload.** Server nhận diện bản trùng và trả kết quả đã lưu.
3. **Client tạo ID mới cho cùng thao tác sau timeout.** Server có thể thực hiện side effect lần thứ hai.
4. **Cùng request ID nhưng payload khác.** Server nên từ chối vì ID đã được gắn với nội dung khác.
5. **Server gửi ACK `received`.** Client chỉ biết server đã nhận; chưa thể kết luận nghiệp vụ đã commit.
6. **Server gửi ACK `committed` trước khi transaction commit.** ACK có thể sai nếu server crash hoặc transaction rollback.
7. **Server lưu dedupe record sau side effect rồi crash ở giữa.** Retry có thể lặp side effect; cần transaction hoặc idempotency ở dịch vụ đích.
8. **Nhiều client retry cùng lúc.** Backoff, jitter và rate limit giúp giảm retry storm.
9. **Dedupe record đã hết hạn nhưng client vẫn retry.** Side effect có thể chạy lại; retention phải bao phủ retry window và rủi ro nghiệp vụ.
10. **Server nhận ba bản giống nhau nhưng chỉ commit một lần.** Đây là hành vi mong đợi của deduplication/idempotency.

UDP không bảo đảm delivery hoặc loại bỏ bản trùng. Retry giúp client tiếp tục khi phản hồi không đến, nhưng cũng có thể gửi lại một thao tác đã được server thực hiện. Hãy tạo request ID một lần cho mỗi thao tác, giữ nguyên ID và payload qua các lần retry, lưu fingerprint cùng kết quả ở server, và chỉ gửi ACK `committed` sau khi trạng thái nghiệp vụ đã được lưu bền vững. Khi hết thời hạn mà chưa có phản hồi, giữ trạng thái chưa xác định và tra cứu bằng request ID thay vì tạo một thao tác mới.
