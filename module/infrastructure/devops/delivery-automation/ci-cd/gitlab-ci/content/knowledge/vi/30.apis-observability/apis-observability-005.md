# Xử lý webhook lặp và kiểm tra tính hợp lệ của nguồn gửi

Webhook giúp GitLab thông báo cho hệ thống bên ngoài khi có sự kiện như push, merge request, pipeline, job hoặc release. Receiver có thể dùng sự kiện để cập nhật dashboard, tạo ticket, đồng bộ trạng thái hoặc kích hoạt workflow khác. Tuy nhiên, webhook là thông điệp qua mạng: request có thể được gửi lại khi timeout, hai sự kiện có thể đến sai thứ tự và endpoint công khai có thể nhận request giả mạo. Vì vậy, receiver cần xác thực nguồn gửi và xử lý lặp an toàn.

Bài học thuộc chương **API và quan sát** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách xác thực webhook GitLab, chống replay, khử trùng lặp và duy trì tính idempotent khi xử lý sự kiện.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao webhook có thể được gửi lại hoặc đến nhiều lần.
- Phân biệt `webhook-id`, `Idempotency-Key`, `X-Gitlab-Event-UUID` và loại event.
- Xác thực signing token bằng HMAC-SHA256 trên raw request body.
- Phân biệt signing token với secret token qua `X-Gitlab-Token`.
- Kiểm tra timestamp để giảm nguy cơ replay request.
- Lưu delivery ID bằng unique constraint để khử trùng lặp an toàn.
- Thiết kế receiver trả phản hồi nhanh và xử lý nghiệp vụ qua queue.
- Xác minh project, instance, event type và action trước khi thực hiện side effect.
- Xử lý sự kiện sai thứ tự, retry, timeout và webhook bị GitLab tạm vô hiệu hóa.
- Kiểm thử xác thực và idempotency bằng dữ liệu giả lập.

## 1. Luồng xử lý webhook

Webhook là HTTP request do GitLab gửi tới URL đã cấu hình trong project hoặc group. Payload thường là JSON mô tả sự kiện. Receiver tiếp nhận request, xác minh nó, ghi nhận delivery và chuyển công việc cho thành phần xử lý phía sau.

```text
GitLab event
    |
    v
Webhook delivery (HTTP + headers + JSON body)
    |
    v
Receiver endpoint
    |
    +--> Verify signature / secret
    +--> Check timestamp and event identity
    +--> Validate project, event and action
    +--> Store delivery in durable inbox (unique ID)
    +--> Return 2xx quickly
    |
    v
Background worker / queue
    +--> Apply idempotent business operation
    +--> Record result and observability data
```

Ví dụ: khi merge request được merged, GitLab gửi webhook tới hệ thống quản lý release. Receiver xác minh request, ghi delivery ID vào inbox và trả HTTP 200. Worker đọc inbox, cập nhật release tracker và đánh dấu sự kiện đã xử lý. Nếu GitLab gửi lại cùng delivery do lần trước timeout, receiver nhận ra ID đã tồn tại và trả 200 mà không tạo release thứ hai.

## 2. Vì sao webhook có thể bị lặp?

Không nên giả định webhook được giao đúng một lần (*exactly once*). Một request có thể đến nhiều lần trong các tình huống:

- Receiver đã xử lý xong nhưng phản hồi bị mất trên đường truyền.
- GitLab timeout khi chờ receiver và coi lần giao đó thất bại.
- Receiver trả mã lỗi hoặc bị gián đoạn khi đang ghi dữ liệu.
- Người vận hành chọn gửi lại webhook từ giao diện GitLab.
- Hệ thống trung gian/proxy thực hiện retry theo cấu hình.
- Cấu hình webhook ở cả group và project có thể khiến cùng sự kiện được gửi tới nhiều endpoint.

Tình huống phổ biến là receiver đã hoàn tất side effect nhưng GitLab không nhận được phản hồi thành công. GitLab có thể gửi lại cùng một delivery. Nếu receiver tạo ticket, phát hành package hoặc gửi thông báo mà không kiểm tra idempotency, một sự kiện có thể tạo nhiều kết quả giống nhau.

Hãy thiết kế theo nguyên tắc **at-least-once delivery có thể xảy ra**: cùng một delivery có thể được nhận nhiều lần, nhưng side effect nghiệp vụ chỉ được áp dụng một lần.

## 3. Nhận diện delivery bằng header

GitLab gửi các header mô tả loại event, webhook và định danh delivery. Một số header được bổ sung ở các phiên bản GitLab khác nhau.

| Header | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `webhook-id` | ID duy nhất của message; giữ nguyên qua retry | Khóa idempotency chính trên phiên bản hỗ trợ |
| `Idempotency-Key` | ID tương thích cũ, nhất quán qua retry | Fallback cho receiver hỗ trợ phiên bản cũ |
| `webhook-timestamp` | Unix timestamp lúc request được tạo | Kiểm tra độ mới và giảm replay |
| `webhook-signature` | HMAC-SHA256 signature khi cấu hình signing token | Xác minh nguồn gửi và tính toàn vẹn body |
| `X-Gitlab-Event` | Tên loại event, ví dụ `Push Hook` | Chọn bộ xử lý event |
| `X-Gitlab-Event-UUID` | ID event; webhook đệ quy có thể dùng chung giá trị | Correlate event, không thay delivery ID |
| `X-Gitlab-Webhook-UUID` | ID webhook đã cấu hình | Xác định webhook nào gửi request |
| `X-Gitlab-Instance` | URL/hostname instance gửi webhook | Kiểm tra instance sau khi xác thực chữ ký |
| `X-Gitlab-Token` | Secret token dạng plain text nếu được cấu hình | Xác thực kiểu legacy |

`webhook-id` và `Idempotency-Key` có cùng ý nghĩa định danh delivery trong tài liệu GitLab; `webhook-id` là header nên ưu tiên trên phiên bản mới. `X-Gitlab-Event-UUID` không phải khóa idempotency phù hợp cho mọi delivery: các webhook đệ quy có thể chia sẻ event UUID. Không dùng riêng tên event, commit SHA hoặc project ID để khử trùng lặp vì nhiều event hợp lệ có thể cùng giá trị đó.

Các mốc phiên bản đáng chú ý:

- `Idempotency-Key` được giới thiệu từ GitLab 17.4.
- `webhook-id` và `webhook-timestamp` được giới thiệu từ GitLab 19.0.
- Signing token và `webhook-signature` được giới thiệu trong GitLab 19.0; signing token generally available từ GitLab 19.1.

Nếu receiver phải hỗ trợ nhiều phiên bản GitLab, xác định header có sẵn và triển khai fallback có kiểm soát. Không giả định instance cũ gửi đầy đủ header của phiên bản mới.

## 4. Ưu tiên signing token để xác thực webhook

Từ GitLab 19.1, webhook signing token đã generally available. Signing token dùng HMAC-SHA256 trên message gồm delivery ID, timestamp và raw body. Receiver có thể xác minh cả nguồn gửi lẫn tính toàn vẹn của payload.

Signing token được cấu hình trong Settings > Webhooks. GitLab chỉ hiển thị token khi tạo; cần lưu nó an toàn ở phía receiver. Token có dạng `whsec_<base64-key>` và phần key được base64 decode trước khi tính HMAC.

Khi signing token được cấu hình, GitLab gửi `webhook-id`, `webhook-timestamp` và `webhook-signature`. Chữ ký có định dạng `v1,{base64_signature}`; header có thể chứa nhiều chữ ký cách nhau bằng dấu cách.

GitLab tính chữ ký trên chuỗi byte:

```text
{webhook-id}.{webhook-timestamp}.{raw-request-body}
```

Receiver phải dùng chính raw body nhận được. Nếu parse JSON rồi serialize lại, khoảng trắng, thứ tự key hoặc cách escape có thể thay đổi và làm chữ ký không khớp.

### Ví dụ xác minh HMAC-SHA256 bằng Python

```python
import base64
import hashlib
import hmac
import time


def verify_gitlab_signature(
    signing_token: str,
    webhook_id: str,
    webhook_timestamp: str,
    raw_body: bytes,
    signature_header: str,
) -> bool:
    if not all((signing_token, webhook_id, webhook_timestamp, signature_header)):
        return False

    try:
        encoded_key = signing_token.removeprefix("whsec_")
        secret_key = base64.b64decode(encoded_key, validate=True)
    except (ValueError, TypeError):
        return False

    if len(secret_key) != 32:
        return False
    signed_message = (
        webhook_id.encode("utf-8") + b"." + webhook_timestamp.encode("utf-8")
        + b"." + raw_body
    )
    digest = hmac.new(secret_key, signed_message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode("ascii")
    return any(
        hmac.compare_digest(expected, item)
        for item in signature_header.split()
    )


def timestamp_is_fresh(webhook_timestamp: str, max_age_seconds: int = 300) -> bool:
    try:
        timestamp_value = int(webhook_timestamp)
    except (ValueError, TypeError):
        return False
    return abs(int(time.time()) - timestamp_value) <= max_age_seconds
```

Các điểm cần lưu ý:

- Đọc body dưới dạng bytes trước khi parse JSON.
- Giữ nguyên giá trị timestamp dạng chuỗi khi dựng message ký.
- Decode phần key sau tiền tố `whsec_` bằng Base64.
- Dùng `hmac.compare_digest` để so sánh constant-time.
- Không giả định signature header chỉ có một chữ ký trong tương lai.
- Giới hạn kích thước body và từ chối request thiếu header bắt buộc.
- Không ghi signing token hoặc signature đầy đủ vào log.

Đây là hàm xác minh cốt lõi; endpoint production còn cần quản lý secret rotation, clock synchronization, xử lý lỗi, giới hạn request và lưu delivery ID bền vững.

## 5. Kiểm tra timestamp để giảm replay attack

Chữ ký hợp lệ chứng minh request được tạo bởi bên nắm signing key và body không bị sửa sau khi ký. Tuy nhiên, kẻ tấn công có thể phát lại nguyên request hợp lệ nếu lấy được request cũ. `webhook-timestamp` giúp receiver giới hạn thời gian chấp nhận request mới.

Ví dụ receiver chấp nhận request mới trong khoảng 5 phút quanh thời gian hiện tại. Ngưỡng thực tế phải phù hợp với độ lệch đồng hồ, độ trễ mạng và chính sách retry của tổ chức.

Quy trình nên là:

1. Xác minh chữ ký trên raw body.
2. Đọc delivery ID và kiểm tra xem ID đã được ghi nhận chưa.
3. Nếu ID đã tồn tại, trả phản hồi thành công mà không thực hiện side effect lần nữa.
4. Nếu ID chưa tồn tại, kiểm tra timestamp có nằm trong cửa sổ chấp nhận không.
5. Nếu timestamp quá cũ hoặc nằm quá xa trong tương lai, từ chối và ghi nhận sự kiện bảo mật.
6. Nếu hợp lệ, ghi delivery vào inbox một cách nguyên tử rồi đưa vào queue.

Thứ tự duplicate và timestamp cần được thiết kế cẩn thận. Retry hợp lệ có thể giữ nguyên delivery ID và timestamp ban đầu. Nếu delivery đã được ghi nhận, receiver có thể xác minh chữ ký rồi trả thành công cho duplicate đã biết dù timestamp đã cũ. Với delivery ID chưa từng thấy nhưng timestamp quá cũ, không tự động xử lý; ghi log và dùng quy trình replay có kiểm soát nếu cần.

Đồng hồ receiver cần được đồng bộ bằng NTP hoặc cơ chế tương đương. Clock drift có thể khiến request hợp lệ bị từ chối hoặc làm cửa sổ chống replay mất ý nghĩa.

## 6. Secret token legacy và `X-Gitlab-Token`

Trước signing token, GitLab hỗ trợ trường Secret token. GitLab gửi giá trị này trong header `X-Gitlab-Token` dưới dạng plain text. Receiver so sánh header với secret lưu phía server.

```python
import hmac


def verify_legacy_secret(expected_secret: str, received_token: str | None) -> bool:
    if not expected_secret or not received_token:
        return False
    return hmac.compare_digest(expected_secret, received_token)
```

Secret token xác thực người gửi biết một giá trị bí mật, nhưng không ký body. Nếu request bị lộ và bị sửa trong một kênh không an toàn, receiver không có bằng chứng mật mã về tính toàn vẹn của payload. Vì vậy:

- Dùng HTTPS với xác minh TLS được bật.
- Không đặt secret token trong URL hoặc query string.
- Không ghi `X-Gitlab-Token` vào access log hoặc application log.
- Lưu token trong secret manager hoặc biến môi trường bảo vệ.
- Dùng constant-time comparison.
- Ưu tiên signing token cho webhook mới trên phiên bản GitLab hỗ trợ.

Không coi `X-Gitlab-Event`, `X-Gitlab-Instance`, IP nguồn hoặc User-Agent là bằng chứng xác thực độc lập. Những trường này hỗ trợ kiểm tra bổ sung nhưng không thay thế chữ ký hoặc secret.

## 7. Chuyển từ secret token sang signing token

GitLab hỗ trợ cấu hình đồng thời secret token và signing token để chuyển đổi không gián đoạn. Trong giai đoạn chuyển tiếp:

1. Cấu hình signing token cho webhook và giữ secret token hiện tại.
2. Cập nhật receiver để xác minh `webhook-signature` khi header có mặt.
3. Với instance cũ chưa gửi chữ ký, tạm thời xác minh `X-Gitlab-Token` theo policy tương thích.
4. Theo dõi tỷ lệ request xác minh thành công bằng signing token.
5. Sau khi mọi sender/receiver đã hỗ trợ, gỡ secret token legacy.

Không dùng fallback secret token nếu request có `webhook-signature` nhưng chữ ký sai. Trường hợp đó phải bị từ chối; nếu cho phép fallback, kẻ tấn công có thể cố tình gửi chữ ký sai để hạ cấp cơ chế xác thực.

Nếu thay đổi URL webhook qua API, cần lưu ý một số cập nhật URL có thể làm GitLab reset secret token hoặc custom settings liên quan. Sau khi thay URL, xác minh lại cấu hình token, signing token và custom headers.

## 8. Khử trùng lặp bằng database inbox

Không nên chỉ lưu delivery ID trong memory hoặc cache tạm vì process có thể restart, nhiều instance receiver có thể chạy song song và cache có thể hết hạn. Dùng database bền vững với unique constraint trên delivery ID.

```sql
CREATE TABLE webhook_inbox (
    delivery_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    project_id BIGINT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'pending',
    processed_at TIMESTAMPTZ
);
```

Receiver ghi event bằng thao tác insert có conflict handling:

```sql
INSERT INTO webhook_inbox (delivery_id, event_type, project_id, payload)
VALUES (:delivery_id, :event_type, :project_id, :payload)
ON CONFLICT (delivery_id) DO NOTHING;
```

Nếu insert tạo row mới, delivery được ghi nhận và worker có thể xử lý. Nếu unique key đã tồn tại, đây là delivery lặp; receiver không tạo công việc thứ hai và có thể trả HTTP 200.

Trong hệ thống nhiều GitLab instance hoặc nhiều webhook source, nên namespace khóa bằng instance/project/webhook khi cần. Chọn khóa theo guarantee thực tế của sender và kiến trúc receiver.

### Không đánh dấu đã xử lý trước khi lưu bền vững

Một lỗi thường gặp là ghi delivery ID vào cache rồi mới xử lý nghiệp vụ. Nếu process crash giữa hai bước, lần retry sẽ bị coi là duplicate dù side effect chưa hoàn tất. Inbox pattern giúp tách việc nhận event khỏi việc xử lý:

- Transaction ghi delivery vào inbox.
- Chỉ trả 2xx sau khi dữ liệu đã được lưu bền vững.
- Worker lấy các bản ghi `pending`.
- Worker thực hiện nghiệp vụ theo cách idempotent.
- Transaction cập nhật trạng thái `processed` và kết quả.
- Nếu worker crash, bản ghi còn pending hoặc được retry theo lease/timeout.

Nếu queue và database khác nhau, dùng transactional outbox hoặc cơ chế bảo đảm không mất sự kiện giữa hai hệ thống. Không trả 2xx trước khi event đã được lưu ở nơi có thể khôi phục.

## 9. Ví dụ endpoint nhận webhook

Ví dụ dưới đây minh họa luồng FastAPI. Hàm `store_inbox_if_new` đại diện cho thao tác database transaction với unique constraint như phần trước.

```python
import json
import os

from fastapi import FastAPI, Request, Response

app = FastAPI()
SIGNING_TOKEN = os.environ["GITLAB_WEBHOOK_SIGNING_TOKEN"]
EXPECTED_PROJECT_ID = 12345
ALLOWED_EVENTS = {"Push Hook", "Merge Request Hook", "Pipeline Hook"}


@app.post("/webhooks/gitlab")
async def receive_gitlab_webhook(request: Request):
    raw_body = await request.body()
    if len(raw_body) > 1_000_000:
        return Response(status_code=413)

    headers = request.headers
    delivery_id = headers.get("webhook-id") or headers.get("idempotency-key")
    timestamp = headers.get("webhook-timestamp")
    signature = headers.get("webhook-signature")
    if not delivery_id or not timestamp or not signature:
        return Response(status_code=401)

    if not verify_gitlab_signature(
        SIGNING_TOKEN, delivery_id, timestamp, raw_body, signature
    ):
        return Response(status_code=401)

    # Một retry đã được ghi nhận vẫn được ACK dù timestamp gốc đã cũ.
    if await delivery_already_recorded(delivery_id):
        return Response(status_code=200)
    if not timestamp_is_fresh(timestamp):
        return Response(status_code=401)

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        return Response(status_code=400)
    if not isinstance(payload, dict):
        return Response(status_code=400)

    event_type = headers.get("x-gitlab-event", "")
    project_id = (payload.get("project") or {}).get("id")
    if event_type not in ALLOWED_EVENTS or project_id != EXPECTED_PROJECT_ID:
        return Response(status_code=403)

    await store_inbox_if_new(
        delivery_id=delivery_id,
        event_type=event_type,
        project_id=project_id,
        payload=payload,
    )
    # Delivery mới và duplicate đã xác thực đều nhận ACK thành công.
    return Response(status_code=200)
```

Đây là skeleton để giải thích thứ tự xử lý; cần triển khai database transaction, exception handling, timestamp policy và queue thật trước khi dùng production. Nếu delivery ID thiếu thì từ chối request hoặc áp dụng fallback đã thiết kế cho phiên bản GitLab cũ. Không dùng chuỗi rỗng làm khóa chung cho mọi request.

Với receiver chỉ hỗ trợ GitLab 19.1+, có thể yêu cầu signing token và các header tương ứng. Nếu cần hỗ trợ instance cũ, triển khai nhánh legacy riêng và ghi rõ mức đảm bảo thấp hơn. Không để request thiếu chữ ký tự động đi qua chỉ vì payload JSON trông hợp lệ.

## 10. Xác minh project và event sau khi xác thực request

Chữ ký hợp lệ xác nhận request đến từ bên nắm signing key của webhook đã cấu hình. Receiver vẫn cần kiểm tra payload có thuộc project, group và loại event mà endpoint được phép xử lý hay không.

Các kiểm tra thường dùng:

- `X-Gitlab-Instance` có thuộc danh sách instance được phép không.
- `project.id` hoặc định danh project trong payload có đúng project đã cấu hình không.
- `project.path_with_namespace` có đúng namespace mong đợi không.
- `X-Gitlab-Event` có thuộc allowlist event endpoint cần nhận không.
- `object_kind` có phù hợp với event type không.
- `object_attributes.action`, trạng thái pipeline/job hoặc ref có nằm trong action được xử lý không.
- Branch/tag có nằm trong phạm vi cho phép không, ví dụ chỉ xử lý release tag protected.
- Resource ID có hợp lệ và thuộc project đã xác minh không.

Không tin payload chỉ vì nó chứa `project.id` đúng; request phải được xác thực chữ ký trước. Ngược lại, chữ ký hợp lệ cũng không có nghĩa mọi action trong payload đều được phép kích hoạt side effect. Xác thực nguồn và authorization nghiệp vụ là hai bước riêng.

## 11. Kiểm tra IP và network như lớp phòng vệ bổ sung

Có thể giới hạn endpoint chỉ nhận kết nối từ dải IP GitLab hoặc network nội bộ đã biết. Tuy nhiên, IP allowlist không nên là cơ chế xác thực duy nhất:

- GitLab.com có thể thay đổi dải IP theo tài liệu nhà cung cấp.
- Traffic có thể đi qua proxy, load balancer hoặc NAT.
- Một địa chỉ IP hợp lệ không chứng minh payload không bị giả mạo.
- IP allowlist sai có thể làm webhook thất bại và bị tạm vô hiệu hóa.

Với GitLab Self-Managed, có thể giới hạn nguồn theo network topology của tổ chức. Với GitLab.com, theo dõi danh sách IP chính thức và cập nhật firewall theo quy trình. Luôn kết hợp TLS, signing token và kiểm tra payload.

## 12. Xử lý sự kiện đến sai thứ tự

Webhook có thể đến trễ hoặc không theo thứ tự mà hệ thống nghiệp vụ mong đợi. Ví dụ pipeline chuyển sang `success`, nhưng một event `running` cũ đến sau do mạng chậm. Nếu receiver cập nhật trạng thái chỉ theo thứ tự nhận, dashboard có thể quay ngược trạng thái.

Các biện pháp:

- Lưu thời điểm event và trạng thái trước/sau nếu payload cung cấp.
- Dùng resource ID để correlate các event thuộc cùng pipeline, job, merge request hoặc deployment.
- Không ghi đè trạng thái terminal mới hơn bằng event cũ.
- Với quyết định quan trọng, truy vấn trạng thái hiện tại từ GitLab API sau khi xác thực webhook.
- Dùng version, timestamp hoặc transition rule của nghiệp vụ thay vì chỉ dựa vào thời điểm request tới.
- Ghi lại event đến trễ để điều tra.

Không phải event type nào cũng có sequence number tổng quát. Nếu payload không cung cấp thứ tự đáng tin cậy, truy vấn trạng thái resource hiện tại hoặc thiết kế state machine chỉ cho phép transition hợp lệ.

## 13. Tránh webhook loop và side effect lặp

Một receiver có thể gọi GitLab API để tạo comment, cập nhật issue hoặc thay đổi trạng thái pipeline. Những hành động đó có thể tạo thêm webhook, dẫn đến vòng lặp.

Ví dụ: issue webhook kích hoạt receiver, receiver thêm comment vào issue, comment tạo note webhook, note webhook lại kích hoạt receiver. Để tránh vòng lặp:

- Chỉ đăng ký event cần nhận.
- Lọc event type và action trước khi xử lý.
- Không phản hồi lại cùng loại event do chính integration tạo ra nếu không cần.
- Ghi correlation ID và nguồn hành động của integration.
- Dùng marker trong nội dung hoặc metadata khi phù hợp để nhận diện hành động tự tạo.
- Thiết kế side effect idempotent theo resource/action, không chỉ theo delivery ID.
- Giới hạn số bước và có circuit breaker khi phát hiện loop.

`X-Gitlab-Event-UUID` có thể giúp correlate các webhook liên quan, nhưng webhook đệ quy có thể chia sẻ event UUID. Không coi header này là bằng chứng duy nhất rằng hai request là cùng một delivery.

## 14. Trả HTTP response nhanh và dùng queue

Webhook endpoint không nên thực hiện công việc nặng trong request path. GitLab khuyến nghị receiver phản hồi nhanh bằng HTTP 200 hoặc 201; receiver chậm hoặc không ổn định có thể làm delivery thất bại và webhook bị tự động vô hiệu hóa.

Thiết kế nên:

1. Đọc body có giới hạn kích thước.
2. Xác minh chữ ký/secret và kiểm tra định dạng cơ bản.
3. Kiểm tra event/project được phép.
4. Ghi event vào inbox hoặc queue bền vững.
5. Trả 200/201 sớm sau khi đã lưu an toàn.
6. Xử lý nghiệp vụ ở worker nền.

Không đợi worker hoàn tất gửi email, cập nhật nhiều hệ thống hoặc chạy deployment rồi mới trả response. Nếu receiver trả 2xx trước khi event được lưu bền vững, crash sau đó có thể làm mất event. Nếu trả lỗi sau khi side effect đã thành công, sender có thể retry và tạo duplicate.

GitLab xem response không hợp lệ, mã 4xx/5xx hoặc timeout là delivery failure. Theo tài liệu hiện hành, webhook bị tạm vô hiệu hóa sau bốn lần liên tiếp thất bại; thời gian tạm dừng ban đầu là một phút và có thể tăng dần tới 24 giờ. Sau 40 lần thất bại liên tiếp, webhook bị vô hiệu hóa vĩnh viễn và cần được re-enable. Sau khi sửa endpoint, gửi test request và xác nhận response 2xx.

Không trả 500 chỉ vì delivery là duplicate đã được xử lý. Duplicate hợp lệ cần được xác nhận thành công để GitLab dừng retry.

## 15. Retry, gửi lại và xử lý duplicate

GitLab cung cấp trang Recent events để xem request/response details và có thể gửi lại một delivery. Khi gửi lại, GitLab dùng cùng dữ liệu và cùng `Idempotency-Key` cho delivery đó. Receiver cần coi đây là cùng một delivery và trả thành công nếu đã xử lý.

Một số nguyên tắc:

- Ghi nhận delivery ID trước khi bắt đầu side effect.
- Dùng unique constraint để chống hai request giống nhau đến đồng thời.
- Với duplicate đã ghi nhận, trả 2xx và không enqueue lại công việc.
- Nếu worker thất bại sau khi nhận event, retry worker dựa trên trạng thái inbox; không yêu cầu GitLab gửi lại nếu event đã được lưu bền vững.
- Nếu cần replay nghiệp vụ, tạo một operation mới có audit trail thay vì xóa idempotency record rồi gửi lại request cũ.
- Giữ idempotency record đủ lâu để bao phủ cửa sổ retry và thời gian replay mà tổ chức cho phép.

### Delivery dedupe và business idempotency

Hai lớp này giải quyết hai vấn đề khác nhau:

| Lớp | Khóa/định danh | Mục đích |
| --- | --- | --- |
| Delivery dedupe | `webhook-id` hoặc `Idempotency-Key` | Không xử lý cùng một HTTP delivery nhiều lần |
| Business idempotency | Resource ID + action/version hoặc operation key | Không tạo side effect trùng khi hai delivery khác nhau cùng mô tả một thay đổi nghiệp vụ |

Ví dụ một pipeline event và một deployment event có delivery ID khác nhau nhưng đều có thể dẫn đến cùng thao tác cập nhật release tracker. Chỉ dedupe theo delivery ID chưa chắc ngăn được hai thao tác nghiệp vụ trùng; cần khóa idempotency theo release/deployment/resource.

## 16. Kiểm thử webhook receiver

Nên có test cho cả request hợp lệ, request giả mạo và request lặp.

| Test case | Kết quả mong đợi |
| --- | --- |
| Chữ ký đúng, timestamp mới, project hợp lệ | Ghi inbox và trả 2xx |
| Chữ ký sai | Từ chối, không ghi inbox và không có side effect |
| Thiếu `webhook-id` hoặc timestamp | Từ chối theo policy phiên bản |
| Body bị sửa sau khi ký | Chữ ký không khớp, từ chối |
| Timestamp quá cũ và delivery ID chưa biết | Từ chối hoặc chuyển quy trình ngoại lệ có kiểm soát |
| Cùng delivery ID được gửi hai lần | Chỉ một bản ghi/side effect; cả hai request nhận phản hồi thành công nếu request xác thực hợp lệ |
| Hai request cùng ID đến đồng thời | Unique constraint chỉ cho phép một insert |
| Project ID ngoài allowlist | Từ chối sau khi xác thực request |
| Event type không được đăng ký | Bỏ qua hoặc từ chối theo contract endpoint; không có side effect |
| Event cũ đến sau event mới | State machine không quay lùi trạng thái |
| Worker crash sau khi nhận | Inbox giữ trạng thái để worker retry an toàn |
| GitLab test webhook | Receiver trả 2xx và event xuất hiện trong inbox |

Test chữ ký nên dùng signing key giả lập trong môi trường test. Tạo raw body, webhook ID và timestamp, tính HMAC đúng công thức rồi gửi request. Sau khi tạo chữ ký, thay đổi một byte trong body để xác nhận receiver từ chối request đã bị sửa.

Không ghi signing token hoặc secret token vào test report. Nếu cần kiểm tra cấu hình production, dùng chức năng Test của GitLab với event mẫu và xem Request details/Recent events; không copy token thật vào ticket hoặc chat.

## 17. Quan sát và vận hành webhook

Receiver nên ghi metadata đủ để điều tra nhưng không lưu bí mật:

- `webhook-id` hoặc `Idempotency-Key`.
- `X-Gitlab-Event` và `X-Gitlab-Webhook-UUID`.
- Project ID, resource ID và action đã được xác thực.
- Kết quả xác minh chữ ký, timestamp và policy.
- Thời điểm nhận, thời gian xử lý và HTTP response.
- Trạng thái inbox/worker: pending, processing, processed, failed.
- Số lần retry worker và nguyên nhân lỗi.
- Correlation ID giữa webhook, queue message và operation nghiệp vụ.

Không ghi raw signing token, `X-Gitlab-Token`, private key hoặc toàn bộ payload nếu payload có dữ liệu cá nhân. Nếu cần lưu payload để audit, giới hạn quyền, thời hạn và trường dữ liệu theo policy.

Các chỉ số hữu ích:

- Số webhook nhận theo event type/project.
- Tỷ lệ signature verification failure.
- Số duplicate delivery và business duplicate.
- Tuổi lớn nhất của event đang pending.
- Queue lag và thời gian xử lý worker.
- Tỷ lệ HTTP 2xx, 4xx, 5xx và timeout.
- Số webhook bị GitLab tạm/vĩnh viễn disable.
- Số event bị từ chối do timestamp hoặc project không hợp lệ.

Alert khi tỷ lệ xác thực thất bại tăng đột biến, queue backlog kéo dài hoặc endpoint bắt đầu trả lỗi. Không alert cho từng duplicate bình thường; theo dõi tỷ lệ và xu hướng.

## 18. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Mọi request đều sai chữ ký | Dùng JSON đã parse/serialize thay raw body, sai key decode hoặc sai message format | Dùng raw bytes, bỏ prefix `whsec_`, dựng `id.timestamp.body` đúng thứ tự |
| Chữ ký hợp lệ nhưng timestamp bị từ chối | Clock drift hoặc cửa sổ freshness quá hẹp | Đồng bộ clock và điều chỉnh policy theo retry/latency |
| Duplicate tạo nhiều ticket | Không dùng delivery ID hoặc dedupe chỉ trong memory | Dùng inbox DB với unique constraint và business idempotency |
| Event bị mất sau khi trả 2xx | Trả response trước khi ghi bền vững | Ghi inbox/queue durable trước khi ACK |
| Webhook bị retry liên tục | Receiver timeout hoặc trả 4xx/5xx | Trả 2xx nhanh sau khi nhận bền vững; chuyển xử lý nặng sang worker |
| Webhook bị GitLab disable | Nhiều lần delivery liên tiếp thất bại | Sửa endpoint, dùng Test webhook và xác nhận 2xx để re-enable |
| Request từ project khác kích hoạt workflow | Chưa kiểm tra project/namespace sau xác thực | Dùng allowlist project ID và event/action |
| Event status quay ngược | Webhook đến sai thứ tự | Dùng state transition, timestamp/resource version hoặc truy vấn GitLab API |
| Receiver tạo webhook loop | Side effect của integration tạo event mới cùng loại | Lọc event, dùng correlation và business idempotency |
| Secret token bị lộ trong log | Log toàn bộ headers | Redact `X-Gitlab-Token`; rotate secret |
| Receiver từ chối webhook từ GitLab.com | IP allowlist cũ hoặc proxy thay đổi | Cập nhật dải IP chính thức, giữ signature verification làm cơ chế chính |

## 19. Quy trình triển khai an toàn

Trước khi bật webhook cho workflow production, thực hiện theo thứ tự:

1. Xác định event cần nhận và project/group được phép gửi.
2. Chọn signing token nếu GitLab instance hỗ trợ; nếu dùng legacy secret token, ghi nhận giới hạn bảo mật.
3. Cấu hình HTTPS và xác minh TLS ở cả hai phía.
4. Lưu signing key/secret trong secret manager và giới hạn người có quyền đọc.
5. Triển khai receiver có xác minh chữ ký trên raw body.
6. Kiểm tra timestamp, delivery ID, project ID, event type và action.
7. Ghi inbox bằng unique constraint trước khi trả 2xx.
8. Dùng worker queue để xử lý side effect theo cách idempotent.
9. Thử request hợp lệ, chữ ký sai, body bị sửa, timestamp cũ và duplicate song song.
10. Kiểm tra log/metrics, timeout và khả năng re-enable webhook.
11. Giới hạn quyền API token mà worker sử dụng; không dùng token quản trị nếu chỉ cần quyền project nhỏ.
12. Theo dõi delivery và định kỳ xoay signing key theo quy trình.

## Checklist hoàn thành

- [ ] Giải thích được vì sao webhook có thể được gửi nhiều lần.
- [ ] Dùng `webhook-id` hoặc `Idempotency-Key` làm delivery key.
- [ ] Phân biệt delivery ID với `X-Gitlab-Event-UUID`.
- [ ] Xác minh HMAC-SHA256 trên raw body khi dùng signing token.
- [ ] Dùng constant-time comparison và kiểm tra timestamp.
- [ ] Hiểu giới hạn của secret token qua `X-Gitlab-Token`.
- [ ] Kiểm tra project, instance, event type và action sau khi xác thực.
- [ ] Lưu inbox bền vững với unique constraint trước khi ACK.
- [ ] Xử lý duplicate và side effect theo cách idempotent.
- [ ] Trả HTTP 2xx nhanh và chuyển xử lý nặng sang queue.
- [ ] Xử lý event sai thứ tự và ngăn webhook loop.
- [ ] Có test cho chữ ký sai, replay, duplicate song song và worker retry.
- [ ] Theo dõi delivery failure, queue lag và trạng thái webhook.

## Tài liệu tham khảo

- [GitLab Docs: Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/) — cấu hình signing token, secret token, delivery headers, xác minh HMAC, retry và yêu cầu receiver.
- [GitLab Docs: Webhook events](https://docs.gitlab.com/user/project/integrations/webhook_events/) — các event type và payload.
- [GitLab Docs: Troubleshooting webhooks](https://docs.gitlab.com/user/project/integrations/webhooks_troubleshooting/) — chẩn đoán các tình huống giao webhook.
- [GitLab Docs: Project webhooks API](https://docs.gitlab.com/api/project_webhooks/) — quản lý webhook qua API.

Khi receiver xác thực request trước khi tin payload, lưu delivery ID bền vững và xử lý side effect theo cách idempotent, webhook có thể được retry mà không tạo kết quả trùng. Điều đó giúp tích hợp GitLab ổn định hơn trước timeout, request giả mạo và thay đổi trạng thái trong hệ thống bên ngoài.
