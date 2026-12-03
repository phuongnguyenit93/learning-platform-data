# Xử lý timeout theo hướng an toàn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **timeout** là trạng thái *chưa biết kết quả* và tại sao tự động cho phép khi timeout vi phạm nguyên tắc **fail secure**.
- Phân biệt timeout của bước **xác thực/phân quyền**, bước **xử lý dữ liệu**, bước **gửi yêu cầu có tác dụng phụ** và bước **chờ phản hồi**.
- Thiết kế giới hạn thời gian, deadline, hủy, retry, circuit breaker và fallback mà không vô tình bỏ qua kiểm soát bảo mật.
- Áp dụng mặc định từ chối, đặc quyền tối thiểu, phòng vệ chiều sâu và kiểm soát tính lặp lại (*idempotency*) trong một luồng phân tán.
- Đưa ra các tiêu chí kiểm thử khi dịch vụ phụ thuộc chậm, ngắt kết nối hoặc trả kết quả sau thời hạn.

## 1. Timeout trong secure design là gì?

**Timeout** xảy ra khi một thao tác chưa hoàn tất hoặc chưa có phản hồi trong khoảng thời gian cho phép. Đây là cơ chế giới hạn việc chờ để hệ thống không bị treo vô hạn. Timeout có thể xảy ra khi kết nối mạng, gọi API, kiểm tra quyền, truy vấn cơ sở dữ liệu, nhận thông điệp, quét tệp hoặc chờ job nền hoàn thành.

Điều cần nhớ: **timeout không chứng minh thao tác đã thất bại, cũng không chứng minh thao tác đã thành công**. Nó chỉ cho biết bên chờ chưa nhận được kết quả đáng tin cậy trong thời hạn đã định. Với thao tác đọc dữ liệu, điều này thường tạo ra lỗi phục vụ; với thao tác ghi hoặc chuyển tiền, nó có thể tạo ra **kết quả không xác định** vì bên nhận đã thực hiện công việc nhưng phản hồi bị mất.

Trong thiết kế an toàn, **fail secure** yêu cầu hệ thống không tự cấp quyền, tiết lộ tài sản hay thực hiện hành động nhạy cảm nếu thiếu bằng chứng rằng điều kiện bảo mật đã được đáp ứng. Khi dịch vụ phân quyền timeout, hệ thống không được tự biến trạng thái *không thể xác minh* thành **ALLOW**.

Ví dụ: người dùng A yêu cầu tải tài liệu của người dùng B. API hỏi dịch vụ phân quyền nhưng cuộc gọi timeout. Nếu API bỏ qua bước kiểm tra để tiếp tục tải tài liệu, nó đã **fail open**: một lỗi phụ thuộc trở thành đường truy cập trái phép. Hành vi an toàn là không trả nội dung hoặc URL truy cập có hiệu lực, đồng thời báo lỗi thích hợp và ghi nhận sự cố.

> **Nguyên tắc nền tảng:** Timeout ở một bước bảo mật bắt buộc không làm phát sinh quyền mới. Đối với các thao tác có tác dụng phụ, timeout còn buộc ta xử lý cẩn thận khả năng thao tác đã chạy dù client chưa nhận được phản hồi.

## 2. Phân biệt các loại timeout và hậu quả

Không nên gom mọi timeout vào cùng một câu lệnh `catch` hoặc cùng một chính sách thử lại. Hậu quả phụ thuộc **đang chờ điều gì** và **thao tác đó có thể đã gây tác dụng phụ hay chưa**.

| Điểm xảy ra timeout | Điều chưa biết | Rủi ro nếu xử lý sai | Quyết định an toàn ban đầu |
| --- | --- | --- | --- |
| **Xác thực token / tra cứu phiên** | Danh tính có hợp lệ, còn hiệu lực không? | Chấp nhận danh tính giả, phiên đã thu hồi | Không xem token chưa kiểm chứng là hợp lệ; không cấp truy cập nhạy cảm |
| **Đánh giá phân quyền** | Người gọi có quyền trên hành động và đối tượng này không? | Đọc dữ liệu của tenant khác, cấp vai trò ngoài ý muốn | Không thực hiện thao tác nếu chưa có quyết định cho phép đáng tin cậy |
| **Kiểm tra trạng thái tệp** | Tệp đã quét hoặc xác minh thành công chưa? | Phát tệp chưa được kiểm tra | Giữ `pending`/`blocked`, không tự chuyển sang trạng thái cho phép |
| **Gọi dịch vụ ghi dữ liệu** | Ghi đã commit chưa? | Ghi trùng, cấp quyền hai lần, sai lệch trạng thái | Xem kết quả là không xác định; đối soát trước khi thử lại |
| **Job nền / queue** | Job đã thực hiện phần nào? | Lặp thao tác, bỏ qua kiểm tra quyền ở thời điểm chạy | Dùng trạng thái bền vững, idempotency và kiểm tra quyền đúng thời điểm |
| **API gateway chờ backend** | Backend đã hoàn thành tác vụ chưa? | Client tự gửi lại, tạo nhiều tác vụ | Có mã theo dõi/idempotency key; không giả định backend đã hủy |
| **Telemetry không nhạy cảm** | Log/metric có được gửi đi không? | Mất thông tin quan sát | Có thể tiếp tục luồng nghiệp vụ khi được chấp nhận theo đánh giá rủi ro |

Một timeout ở bước phân quyền thường dẫn đến **không cho phép truy cập trong yêu cầu hiện tại**. Một timeout ở bước ghi đã được cấp quyền lại đặt ra câu hỏi khác: **đã có tác dụng phụ hay chưa**? Trong trường hợp này, đơn thuần trả lỗi hoặc thử lại không đủ; cần thiết kế để nhận biết và tránh thực hiện lặp.

### Timeout, từ chối và lỗi hệ thống không đồng nghĩa

- `ALLOW`: có quyết định quyền hợp lệ cho đúng chủ thể, thao tác, tài nguyên và ngữ cảnh.
- `DENY`: hệ thống đã đánh giá và kết luận người gọi không được phép.
- `INDETERMINATE`: không thể kết luận, có thể do timeout, lỗi chính sách, không nhận được phản hồi hoặc dữ liệu xác minh không đáng tin.

Chỉ `ALLOW` hợp lệ mới đi qua bước kiểm tra quyền. `DENY` thường tương ứng với lỗi phân quyền (chẳng hạn HTTP `403`); `INDETERMINATE` thường tương ứng với lỗi phụ thuộc tạm thời (`503`) hoặc lỗi giao tiếp qua gateway (`504`) tùy tầng phát hiện. **Mã lỗi phục vụ việc giao tiếp, không phải cơ chế cấp quyền.** `503` không được đi kèm nội dung đã bị bảo vệ hoặc tạo ra tác dụng phụ ngoài chủ đích.

## 3. Timeouts trở thành lỗ hổng như thế nào?

### 3.1. Bỏ qua guard để giữ khả năng phục vụ

Đây là kiểu **fail open** trực tiếp nhất. Ví dụ phản diện dưới đây minh họa lỗi xử lý timeout khi kiểm tra quyền:

```python
# PHẢN VÍ DỤ: không dùng trong ứng dụng thực tế.
def read_document(user, document_id, policy, storage):
    try:
        allowed = policy.can_read(user, document_id, timeout=0.5)
    except TimeoutError:
        allowed = True  # Lỗi: timeout bị đổi thành cấp quyền.

    if allowed:
        return storage.read(document_id)
    raise Forbidden()
```

Nếu API có danh tính máy đủ quyền đọc toàn bộ kho dữ liệu, ranh giới quyền của người dùng bị vượt qua: người dùng A có thể đọc dữ liệu của B khi policy service không phản hồi. Tính chất *nội bộ* của policy service không làm cho quyết định mặc định này an toàn.

### 3.2. Timeout dẫn đến fallback rộng hơn bình thường

Những mẫu cần đặc biệt chú ý:

- Không truy vấn được vai trò thì gán mặc định `admin`, hoặc chọn tenant mặc định có quyền rộng.
- Không tải được policy thì biến route cần kiểm tra thành route công khai.
- Không liên hệ được dịch vụ quét tệp thì coi tệp đã đạt trạng thái `clean`.
- Không xác minh được chữ ký token thì chỉ giải mã payload rồi tin vào trường `role`.
- Circuit breaker mở và middleware **bỏ qua** bước phân quyền thay vì chặn an toàn.
- Cache quyền hết hạn nhưng tiếp tục dùng giá trị `ALLOW` cũ vô thời hạn để tránh lỗi.

Các fallback trên có thể vô tình mở rộng **attack surface** và **phạm vi đặc quyền**. Hãy đánh giá cả đường bình thường lẫn đường lỗi khi thực hiện threat modeling, bởi một đường chỉ xuất hiện lúc hệ thống quá tải vẫn có thể bị lợi dụng.

### 3.3. Client timeout không hủy được công việc trên server

Một trường hợp khác không nhất thiết là fail open nhưng vẫn nguy hiểm: client gọi `POST /users/{id}/grant-role`, server cập nhật quyền, sau đó phản hồi bị mất. Client báo timeout và gửi lại toàn bộ yêu cầu. Nếu API không hỗ trợ idempotency, quyền có thể được ghi hai lần, tạo thêm sự kiện audit hoặc thực hiện các hành động liên quan nhiều lần. Với xuất dữ liệu, thanh toán, xoá tệp hoặc gửi webhook, hậu quả có thể đáng kể hơn.

**Hủy kết nối không bảo đảm rollback.** Một timeout tại gateway cũng không chứng minh backend chưa commit thay đổi. Phải phân biệt *kết quả người gọi nhận được* với *trạng thái thực tế của hệ thống*.

## 4. Thiết kế luồng phân quyền theo fail secure

Xét API tải tài liệu riêng tư của một hệ thống đa tenant. Mỗi yêu cầu phải đi qua xác thực danh tính và kiểm tra quyền theo đối tượng trước khi phát nội dung. Sơ đồ dưới đây thể hiện cách xử lý timeout tại bước kiểm tra quyền:

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc tài liệu] --> B{Danh tính đã được xác minh?}
    B -->|Không| C[Không cấp truy cập]
    B -->|Có| D[Đánh giá chính sách có deadline]
    D --> E{Kết quả đánh giá}
    E -->|ALLOW hợp lệ| F[Đọc tài liệu trong phạm vi được cấp]
    E -->|DENY hoặc không có rule| G[Từ chối và ghi audit phù hợp]
    E -->|Timeout hoặc lỗi| H[Không trả dữ liệu; báo lỗi phụ thuộc]
    H --> I[Ghi nhận timeout và khôi phục dependency]
```

Thiết kế nên thỏa các bất biến sau:

1. API **không gọi** hàm đọc nội dung hoặc phát URL tải xuống khi chưa có `ALLOW` hợp lệ.
2. Kết quả quyền ràng buộc với **principal, action, resource, tenant** và những thuộc tính cần thiết khác; không tái sử dụng quyền sai ngữ cảnh.
3. Timeout, kết quả không hiểu được, policy vắng mặt hoặc ngoại lệ bất ngờ **không trở thành ALLOW**.
4. Dịch vụ máy được cấp **đặc quyền tối thiểu** để giảm phạm vi tác động nếu một lớp bảo vệ bị vượt qua.
5. Thao tác không được phép không sinh tác dụng phụ, kể cả ghi một job cấp quyền hoặc tạo URL tải có hiệu lực.

### Mã minh họa cho nhánh lỗi an toàn

Đoạn mã giả Python sau tách bước đánh giá quyền khỏi bước đọc tài liệu. Các ngoại lệ HTTP là ký hiệu minh họa; hệ thống thực tế cần ánh xạ phù hợp với framework và mô hình lỗi.

```python
from enum import Enum


class Decision(Enum):
    ALLOW = 'allow'
    DENY = 'deny'
    INDETERMINATE = 'indeterminate'


def download_document(identity, document_id, metadata, policy, storage):
    if identity is None or not identity.verified:
        raise Unauthorized()

    document = metadata.find(document_id)
    if document is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            principal=identity.id,
            action='document:read',
            resource=document.id,
            tenant=document.tenant_id,
            timeout_seconds=0.5,  # Ví dụ, cần đo đạc và điều chỉnh thực tế.
        )
    except (PolicyTimeout, PolicyUnavailable) as exc:
        record_authorization_outage(exc)
        raise ServiceUnavailable()  # Không cấp quyền khi timeout.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        # Bao gồm INDETERMINATE, giá trị ngoài hợp đồng, v.v.
        raise ServiceUnavailable()

    return storage.read(document.storage_key)
```

Để mã có thể dùng trong production cần bổ sung xử lý các ngoại lệ không mong đợi theo hướng không cấp quyền, kiểm tra quyền ở mọi đường đọc/tải/xem trước, cách trả lỗi hạn chế tiết lộ sự tồn tại của tài liệu và cơ chế tránh việc quyền đổi giữa lúc đánh giá với lúc truy xuất. Giá trị `0.5` giây chỉ là ví dụ, **không phải ngưỡng chuẩn** cho mọi hệ thống.

## 5. Chọn deadline, timeout, retry và circuit breaker đúng mục đích

### 5.1. Timeout cho từng bước và deadline cho toàn yêu cầu

**Timeout từng bước** giới hạn thời gian chờ ở một cuộc gọi, ví dụ kết nối đến policy service hoặc truy vấn CSDL. **Deadline đầu cuối** giới hạn thời gian còn lại của toàn bộ yêu cầu, kể cả thời gian đã dùng ở các bước trước. Nếu mỗi lớp lại chờ một timeout dài độc lập, thời gian thực tế có thể vượt xa kỳ vọng của người dùng, tăng số kết nối bị giữ và gây quá tải dây chuyền.

Một mẫu thiết kế hợp lý:

- Đặt deadline tổng phù hợp với mục tiêu độ trễ của hành động, sau đó chia ngân sách cho các bước bắt buộc.
- Truyền thời gian còn lại xuống các dịch vụ hỗ trợ deadline; không khởi động thao tác mới nếu đã hết ngân sách phù hợp.
- Phân biệt timeout kết nối, timeout đọc phản hồi và thời hạn toàn bộ tác vụ.
- Giới hạn số kết nối và yêu cầu đồng thời; một timeout dài không được làm cạn hết tài nguyên.
- Khi hết hạn, kết thúc yêu cầu theo hành vi an toàn đã quy định; nếu bước ghi đã bắt đầu, phải kiểm tra kết quả thay vì đoán.

Thời hạn quá ngắn có thể khiến người dùng thường xuyên gặp lỗi dù dependency khỏe mạnh; thời hạn quá dài giữ tài nguyên, làm chậm phát hiện sự cố và mở đường cho từ chối dịch vụ. Cần chọn giá trị theo số liệu độ trễ, tải thực tế, mục tiêu dịch vụ và độ nhạy của thao tác.

### 5.2. Retry không được đổi kết quả bảo mật

Retry hữu ích khi sự cố thoáng qua, nhưng chỉ an toàn nếu **có giới hạn**, tôn trọng deadline và không tạo thêm đặc quyền. Không nên retry không giới hạn, không nên thực hiện retry hàng loạt cùng lúc khi dependency quá tải. Có thể dùng exponential backoff kèm jitter, giới hạn số lần và ngân sách retry theo tải. Thử lại **đánh giá quyền** phải đưa ra quyết định mới hoặc sử dụng bằng chứng quyền còn hiệu lực theo chính sách; retry **không** đồng nghĩa với cho phép khi hết lượt.

Với thao tác ghi, điều kiện quan trọng hơn là **idempotency**: một yêu cầu được phát lại không tạo ra kết quả nghiệp vụ nhiều lần. Ví dụ client gửi cùng `Idempotency-Key` cho cùng một yêu cầu tạo bản xuất dữ liệu. Server gắn key với chủ thể, loại hành động, đối tượng và nội dung yêu cầu, lưu trạng thái bền vững rồi trả lại kết quả trước đó hoặc trạng thái đang xử lý. Không dùng key của người khác để xem kết quả vì bản thân trạng thái job cũng có thể nhạy cảm.

### 5.3. Circuit breaker phải giữ nguyên chính sách

Circuit breaker tạm ngừng gọi một dependency đang hỏng nhằm tránh lan truyền lỗi. Nó có thể trả lỗi ngay để bảo vệ tài nguyên, nhưng **không được tự chuyển một request cần phân quyền thành request công khai**. Khi breaker mở, API vẫn phải chặn thao tác yêu cầu `ALLOW`, ghi nhận lỗi và thực hiện quy trình phục hồi. Việc breaker đóng trở lại cũng không thay thế kiểm thử phân quyền bình thường.

### 5.4. Fallback và cache có điều kiện

Fallback có thể phù hợp cho nội dung thực sự công khai, chức năng không nhạy cảm hoặc dữ liệu đã xác minh còn trong thời hạn tin cậy. Ví dụ, trang trợ giúp công khai vẫn có thể phục vụ bằng bản tĩnh khi dịch vụ nội dung lỗi. Đây là **chính sách phục vụ công khai được định nghĩa trước**, không phải quyền cho phép phát sinh từ timeout.

Đối với quyết định phân quyền được cache, phải xác định rõ: cache key có đủ người dùng, hành động, tài nguyên, tenant và phiên bản chính sách không; kết quả còn hiệu lực bao lâu; quyền vừa thu hồi được phản ánh ra sao; có loại hành động nào bắt buộc đánh giá trực tiếp. **Stale ALLOW** có thể kéo dài quyền ngoài ý muốn sau khi người dùng mất quyền. Vì vậy, dùng cache lúc policy service timeout chỉ hợp lệ khi thời hạn tin cậy, phạm vi và rủi ro thu hồi đã được thiết kế và phê duyệt.

## 6. Timeout sau một thao tác ghi: ngăn hậu quả lặp lại

Giả sử API nhận lệnh duyệt hóa đơn. Người dùng đã vượt qua kiểm tra quyền, backend ghi trạng thái `approved`, nhưng phản hồi bị timeout. Client không biết việc duyệt đã thành công chưa và gửi lại. Nếu cả hai lệnh đều tạo hiệu ứng mới, có thể phát sinh hai thông báo, hai lần ghi sổ hoặc hai job thanh toán.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Duyệt hóa đơn (idempotency key K)
    A->>D: Kiểm tra quyền và trạng thái; ghi giao dịch K
    D-->>A: Commit thành công
    Note over A,C: Phản hồi bị mất hoặc timeout
    C->>A: Gửi lại với key K
    A->>D: Tra trạng thái giao dịch K
    D-->>A: Đã xử lý; trả kết quả trước đó
    A-->>C: Trạng thái duyệt đã xác nhận
```

Đây là **minh họa logic**, không phải cam kết rằng các thành phần sẽ tự giao dịch nguyên tử. Để thực hiện đúng, cần gắn key với request và người gọi, so sánh nội dung khi key được dùng lại, lưu kết quả bền vững và bảo vệ các tác dụng phụ bằng giao dịch hoặc mẫu outbox/inbox phù hợp. Nếu mất kết nối trước khi biết có commit hay chưa, API trả trạng thái không xác định hoặc mã tác vụ để client tra cứu, tránh tự thông báo “thất bại hoàn toàn”.

Một số nguyên tắc thực hành:

1. **Kiểm tra quyền trước khi thực hiện** thao tác; với job trì hoãn, xác định rõ có cần đánh giá lại tại lúc chạy.
2. **Đặt idempotency key** cho hành động có thể bị gửi lại và bảo vệ key khỏi dùng chéo giữa người dùng/tenant.
3. **Lưu trạng thái tác vụ bền vững** (`received`, `processing`, `succeeded`, `failed`) hoặc trạng thái nghiệp vụ tương đương; không phụ thuộc chỉ vào bộ nhớ tiến trình.
4. **Truy vấn kết quả sau timeout** thay vì tự động tạo thao tác mới với key khác.
5. **Kiểm soát tác dụng phụ** như gửi email, webhook, ghi sổ hoặc cấp quyền trong cơ chế xử lý trùng lặp thích hợp.

Lưu ý: idempotency xử lý việc thực thi lặp, **không thay thế phân quyền**. Một request không có quyền vẫn phải bị chặn ngay cả khi nó mang key hợp lệ về mặt cú pháp.

## 7. Timeout trong các cơ chế bảo vệ khác

### 7.1. Dịch vụ quét tệp

Một tệp mới được tải lên cần qua kiểm tra trước khi phục vụ. Nếu worker quét bị treo, hết hạn hoặc dịch vụ quét không sẵn sàng, không tự chuyển tệp sang `clean`. Trạng thái có thể là `pending`, `scan_failed` hoặc `blocked` tùy hệ thống; người dùng nhận thông báo phù hợp và quy trình retry/kiểm tra thủ công. Worker nên xử lý ở môi trường được cô lập, có giới hạn CPU, bộ nhớ và thời gian vì đầu vào do người dùng điều khiển.

### 7.2. Xác minh token và khóa ký

Nếu xác minh chữ ký cần tải bộ khóa công khai từ dịch vụ định danh mà cuộc gọi timeout, không được chỉ giải mã phần payload để tin vào `sub`, `role` hoặc `tenant`. Một bộ khóa đã cache có thể được dùng nếu còn đáp ứng chính sách hiệu lực, vòng đời và thu hồi; ngoài phạm vi tin cậy đó thì từ chối thực hiện hành động cần danh tính xác thực.

### 7.3. Quyết định chống gian lận hoặc giới hạn rủi ro

Một giao dịch có thể phụ thuộc bước đánh giá gian lận. Nếu nghiệp vụ bắt buộc kết luận đó trước khi chuyển tiền, timeout phải dẫn đến không hoàn tất giao dịch trong yêu cầu hiện tại; có thể chuyển sang `pending_review` nếu hành vi này an toàn và có quy trình hoàn tất có kiểm soát. Không tự động xem kết quả chậm là “rủi ro thấp”.

### 7.4. Webhook và tác vụ bất đồng bộ

Webhook ra bên ngoài thường có timeout. Nếu đã gửi dữ liệu và không nhận ACK, không thể suy ra phía nhận chưa xử lý. Thiết kế cần event ID, cơ chế chống trùng ở bên nhận nếu có thể, retry có giới hạn và quy tắc bảo vệ dữ liệu trong payload. Nếu webhook dùng URL do khách hàng cấu hình, phải kiểm soát quyền bật tích hợp, đích kết nối và chuyển hướng; timeout không phải lý do để bỏ kiểm tra SSRF hoặc cho phép địa chỉ nội bộ.

## 8. Threat modeling cho nhánh timeout

Khi review kiến trúc, hãy vẽ cả đường thành công và đường timeout cho các thành phần bảo vệ. Câu hỏi quan trọng là **ai có thể gây ra, kéo dài hoặc lợi dụng timeout** và **kết quả nào bị thiếu xác nhận**.

| Kịch bản | Tài sản / tác động | Kiểm soát thiết kế | Bằng chứng kiểm thử |
| --- | --- | --- | --- |
| Policy service chậm khi đọc dữ liệu người khác | Lộ tài liệu riêng tư | Chỉ đọc nội dung sau `ALLOW`; timeout trả lỗi phụ thuộc | Ép policy timeout, xác nhận không trả nội dung hoặc URL tải |
| Policy service bị nghẽn do số lượng request lớn | Mất khả năng phục vụ; nguy cơ bypass guard | Giới hạn tài nguyên, deadline, breaker chặn an toàn, tăng dự phòng | Kiểm thử tải và xác nhận guard vẫn bắt buộc |
| Cache quyền còn `ALLOW` sau khi thu hồi | Duy trì quyền đã bị thu hồi | TTL/invalidation, scope key đầy đủ và chính sách hiệu lực | Thu hồi quyền rồi thử truy cập trong/ngoài cửa sổ cho phép |
| Quét tệp timeout | Phát nội dung chưa kiểm tra | `pending`/`blocked`, retry có giới hạn, cô lập worker | Buộc worker timeout, thử mọi đường tải và xem trước |
| POST cấp quyền đã commit nhưng client timeout | Cấp quyền hoặc gửi sự kiện trùng | Idempotency key, lưu kết quả bền vững | Gửi lại cùng key, xác nhận chỉ có một thay đổi có hiệu lực |
| Job thực thi sau lúc quyền bị thu hồi | Tạo xuất dữ liệu trái quyền | Kiểm tra hiệu lực quyền ở thời điểm phù hợp; ràng buộc job với principal/tenant | Thu hồi quyền trước lúc chạy job; kết quả bị chặn theo chính sách |

Không nên đánh giá rủi ro chỉ theo độ dài timeout. Một timeout 100 ms trong bước kiểm tra quyền có thể nguy hiểm nếu fallback là `ALLOW`; một timeout 10 giây trong hoạt động không nhạy cảm có thể chủ yếu tác động đến tính sẵn sàng. Hãy ưu tiên theo **tài sản, điểm vào, đặc quyền, phạm vi tác động và nhánh lỗi cụ thể**.

## 9. Kiểm thử lỗi có chủ đích và khả năng quan sát

### Ma trận kiểm thử tối thiểu

| Điều kiện gây lỗi | Kết quả mong đợi |
| --- | --- |
| Dịch vụ quyền trả `ALLOW` đúng tài nguyên | Yêu cầu hợp lệ được thực hiện đúng phạm vi |
| Dịch vụ quyền trả `DENY` | Không đọc dữ liệu, không ghi side effect |
| Dịch vụ quyền timeout hoặc mất kết nối | Không tự cấp quyền; trả lỗi phù hợp; ghi metric sự cố |
| Dịch vụ quyền trả dữ liệu lỗi định dạng | Không diễn giải thành `ALLOW` |
| Cache quyền hết hạn | Không tự dùng lại quyền ngoài thời hạn tin cậy |
| Service quét tệp timeout | Tệp giữ trạng thái chưa được phép phát |
| POST ghi thành công nhưng phản hồi bị mất | Retry cùng key không tạo tác dụng phụ lặp |
| Client hủy kết nối khi backend đang ghi | Trạng thái thực tế vẫn có thể đối soát; không đoán rollback |
| Deadline tổng đã hết trước bước nhạy cảm | Không khởi chạy thêm bước không thể hoàn tất an toàn |
| Circuit breaker của policy service mở | Các đường nhạy cảm vẫn yêu cầu quyết định quyền hợp lệ |

Đối với API có tác dụng phụ, **kiểm tra dữ liệu thực** sau khi thử lỗi: bản ghi CSDL, job đã enqueue, quyền IAM, bản xuất dữ liệu hoặc webhook đã gửi. Việc endpoint trả `503` chưa chứng minh rằng nó không lỡ tạo job, cấp quyền hay trả nội dung trước khi lỗi xảy ra.

### Ví dụ kịch bản kiểm thử

```text
Given: Người A không có quyền đọc tài liệu B.
And: Policy service bị mô phỏng timeout.
When: A gửi GET /documents/{id-cua-B}.
Then: Không trả nội dung tài liệu, không phát URL tải có hiệu lực.
And: API trả mã lỗi phụ thuộc phù hợp, có trace/metric để điều tra.

Given: Người quản trị được phép duyệt một hóa đơn.
And: Giao dịch duyệt được commit nhưng phản hồi HTTP bị mất.
When: Client thử lại cùng idempotency key và cùng nội dung.
Then: Kết quả duyệt được xác nhận mà không tạo thêm lần duyệt/job phụ.

Given: Một tệp mới đang ở trạng thái pending.
When: Worker quét nội dung vượt quá deadline.
Then: Tệp không được xem/tải như tệp đã đạt kiểm tra.
```

### Quan sát và cảnh báo

Thu thập tỷ lệ timeout theo dependency, loại thao tác và mức độ quan trọng; tỷ lệ quyết định quyền `ALLOW`/`DENY`/`INDETERMINATE`; số lần circuit breaker mở, retry, queue tồn đọng và tác vụ cần đối soát sau timeout. Gắn correlation ID hoặc trace ID để điều tra luồng nhiều dịch vụ, nhưng tránh đưa token, secret, nội dung tài liệu hay dữ liệu cá nhân không cần thiết vào log.

Khi tỷ lệ timeout tăng, cần có cảnh báo và đường xử lý sự cố cụ thể: xác định thành phần chậm, giới hạn tải, khôi phục dependency và kiểm tra không có hành vi fallback làm lộ dữ liệu. Hệ thống chặn an toàn vẫn có thể đang **mất khả năng phục vụ**; bảo mật và vận hành phải cùng được khắc phục.

## 10. Bài thực hành: timeout khi phê duyệt yêu cầu cấp quyền

**Bối cảnh:** Một hệ thống nội bộ có API `POST /access-requests/{id}/approve` để cấp quyền xem dữ liệu cho nhân viên. Chỉ quản trị viên của đúng phòng ban được phê duyệt. API phải gọi dịch vụ phân quyền, sau đó cập nhật CSDL và gửi sự kiện cho worker đồng bộ IAM. Đội phát triển muốn xử lý mọi timeout bằng cách thử lại toàn bộ luồng tự động và, nếu dịch vụ phân quyền không đáp ứng, vẫn cho phê duyệt để giảm phàn nàn.

Hãy hoàn thành năm yêu cầu:

1. Xác định tài sản, tác nhân, ranh giới tin cậy và ít nhất ba điểm timeout.
2. Phân biệt timeout **trước khi có quyết định phân quyền** với timeout **sau khi giao dịch cấp quyền đã commit**.
3. Đề xuất trạng thái trả về và hành vi hệ thống cho mỗi trường hợp, bảo đảm không cấp quyền khi chưa có `ALLOW`.
4. Thiết kế cách ngăn phê duyệt trùng hoặc gửi sự kiện cấp quyền nhiều lần khi client retry.
5. Viết ít nhất ba kiểm thử âm, bao gồm một kiểm thử policy service timeout và một kiểm thử mất phản hồi sau commit.

**Gợi ý lời giải:** Tài sản chính là tính đúng đắn của quyền truy cập dữ liệu. Ranh giới quan trọng gồm client → API, API → policy service, API → CSDL và queue → worker IAM. Nếu timeout xảy ra **trước khi xác minh quyền**, API không được ghi phê duyệt hoặc enqueue job IAM; cần báo lỗi tạm thời, ghi nhận và phục hồi dịch vụ phân quyền. Nếu timeout xảy ra **sau khi đã commit**, kết quả cần được coi là chưa xác định đối với client nhưng có thể đối soát bằng mã yêu cầu và idempotency key; không gửi lại hành động mới một cách mù quáng. Worker IAM nên kiểm tra tính hợp lệ của message, chống xử lý trùng và thực thi quyền trong đúng phạm vi; nếu chính sách yêu cầu, đánh giá lại quyền khi job chạy. Các kiểm thử âm cần xác nhận không có bản ghi phê duyệt khi policy timeout, không có quyền mới được cấp từ người không đủ quyền và không phát sinh phê duyệt/sự kiện trùng sau retry.

## 11. Checklist review timeout theo hướng an toàn

- [ ] Đã nhận diện mọi bước cần kết quả bảo mật đáng tin cậy trước khi truy cập tài sản hoặc sinh side effect.
- [ ] Timeout ở xác thực/phân quyền hoặc kiểm soát bắt buộc không chuyển thành `ALLOW` hoặc trạng thái đã được phê duyệt.
- [ ] `DENY`, không có rule, timeout và kết quả sai định dạng đều có hành vi riêng, nhưng không trường hợp nào tự cấp quyền.
- [ ] Có deadline đầu cuối, timeout từng bước và giới hạn số request/connection phù hợp với tải thực tế.
- [ ] Retry và circuit breaker được giới hạn, tôn trọng chính sách quyền và không bỏ qua guard khi dependency lỗi.
- [ ] Có cách xác định kết quả chưa biết sau timeout của thao tác ghi; các tác vụ cần thiết hỗ trợ idempotency và đối soát.
- [ ] Cache quyền có phạm vi, hiệu lực, cơ chế thu hồi và chính sách sử dụng khi dependency không khả dụng.
- [ ] Các bước quét tệp, chống gian lận, xác minh token hoặc xử lý dữ liệu nhạy cảm vẫn giữ trạng thái an toàn khi timeout.
- [ ] Giới hạn đặc quyền của danh tính dịch vụ và kiểm soát nhiều lớp giảm phạm vi hậu quả nếu một nhánh lỗi bị khai thác.
- [ ] Kiểm thử cưỡng bức timeout xác nhận **không tiết lộ dữ liệu và không sinh tác dụng phụ trái phép**, kể cả khi phản hồi HTTP bị mất.
- [ ] Hệ thống có metric, trace/audit an toàn, cảnh báo và quy trình khôi phục để giảm thời gian gián đoạn.

## Kết luận

Trong secure design, timeout là **giới hạn thời gian chờ**, không phải lời xác nhận thành công, thất bại hay quyền truy cập. Xử lý timeout theo **fail secure** nghĩa là bảo vệ ranh giới tin cậy khi kết quả bảo mật không xác định: không cấp quyền khi thiếu `ALLOW` hợp lệ, không phát dữ liệu chưa được kiểm tra và không mở rộng đặc quyền để che lỗi phụ thuộc. Với thao tác đã có thể ghi thành công, cần thêm idempotency và đối soát vì mất phản hồi không đồng nghĩa thao tác bị hủy. Kết hợp timeout/deadline hợp lý, retry có giới hạn, fallback có chính sách, phòng vệ chiều sâu và kiểm thử lỗi có chủ đích sẽ giúp hệ thống vừa an toàn vừa có khả năng khôi phục.
