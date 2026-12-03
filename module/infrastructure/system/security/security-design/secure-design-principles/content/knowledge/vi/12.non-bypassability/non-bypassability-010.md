# Kiểm thử bằng alternate route

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **non-bypassability** và vì sao một kiểm soát chính xác ở đường thông thường vẫn có thể bị vượt qua thông qua một **alternate route** (tuyến truy cập thay thế).
- Nhận diện các đường cùng dẫn đến tài sản hoặc tác dụng nhạy cảm: direct origin, API cũ, giao thức khác, URL ký, CDN, storage, export, queue, worker và giao diện quản trị.
- Lập bản đồ ranh giới tin cậy và **policy enforcement point (PEP)** cho từng tuyến; phân biệt đường được ủy quyền hợp lệ với đường bỏ qua kiểm soát.
- Thiết kế kiểm thử âm so sánh cùng **principal – action – resource – context** trên đường chuẩn và đường thay thế, bao gồm cả tác dụng phụ.
- Kiểm thử nhánh lỗi, cache, failover, quyền bị thu hồi, job chạy muộn và những thay đổi cấu hình có thể làm suy yếu kiểm soát.
- Đánh giá bằng chứng, khoảng trống coverage và quyết định khắc phục trước khi triển khai kiến trúc.

## 1. Non-bypassability và câu hỏi “còn lối khác không?”

**Non-bypassability** là thuộc tính thiết kế bảo mật yêu cầu một chủ thể không thể thực hiện hành động bị cấm bằng cách **đi vòng qua cơ chế bảo vệ bắt buộc**. Ví dụ, nếu một người không có quyền xem tài liệu, họ không được xem tài liệu đó qua URL cũ, API nội bộ, bộ nhớ đệm hoặc tệp xuất chỉ vì các đường này không đi qua điểm phân quyền quen thuộc.

Một **alternate route** là đường truy cập khác tuyến dự kiến nhưng dẫn tới cùng dữ liệu, chức năng hoặc tác dụng phụ. Trong ứng dụng web đa tenant, nó có thể là:

- Gọi **backend origin trực tiếp**, bỏ qua reverse proxy, gateway hoặc WAF.
- Gọi **API phiên bản cũ**, endpoint alias, GraphQL resolver hoặc gRPC method thay vì REST chính.
- Tải tệp qua **CDN, object storage hoặc pre-signed URL** thay vì API trả dữ liệu.
- Kích hoạt **export/batch job** qua queue để worker đọc dữ liệu giúp người gọi.
- Sử dụng endpoint **admin, support, debug, maintenance** hoặc script chạy bằng quyền dịch vụ mạnh.
- Truy cập đường **failover, replica, chế độ suy giảm hoặc cache cũ** khi đường chuẩn không khả dụng.

**Ví dụ:** endpoint `GET /documents/123` từ chối người dùng A vì tài liệu thuộc tenant B. Tuy nhiên `GET /v1/preview/123` vẫn trả ảnh trang đầu cho A vì không áp dụng kiểm tra quyền ở cấp đối tượng. Đây là một tuyến bypass dù API chính hoạt động đúng.

> **Bất biến bảo mật:** Với cùng chủ thể, hành động và tài sản được bảo vệ, việc chọn một đường đi khác không được biến một thao tác không có quyền thành thao tác được phép.

### Phân biệt với các nguyên tắc liên quan

| Nguyên tắc | Câu hỏi chính |
| --- | --- |
| **Non-bypassability** | Có đường khác cho phép bỏ qua kiểm soát bắt buộc không? |
| **Complete mediation** | Mỗi lần truy cập tới đối tượng có được điều tiết bởi cơ chế quyền phù hợp không? |
| **Least privilege** | Một danh tính hoặc thành phần có quyền rộng hơn nhiệm vụ cần thiết không? |
| **Defense in depth** | Nếu một lớp hỏng, lớp khác còn có thể ngăn hoặc giới hạn tác hại không? |
| **Secure defaults / fail secure** | Khi cấu hình thiếu hoặc policy lỗi, hệ thống có từ chối thay vì tự mở quyền không? |

Non-bypassability tập trung vào **sự tồn tại của lối đi vòng**. Complete mediation tập trung vào **kiểm soát từng lần truy cập**. Hai nguyên tắc bổ trợ nhau nhưng không đồng nhất.

## 2. Xác định rõ thứ gì không được bypass

Một bộ kiểm thử tốt bắt đầu bằng **quy tắc có thể bác bỏ bằng kiểm chứng**, không bắt đầu bằng danh sách URL.

Ví dụ cho hệ thống lưu tài liệu nhiều tenant:

> Người A thuộc tenant A, không có quyền đọc tài liệu D thuộc tenant B, không được nhận nội dung, bản xem trước hoặc bản xuất của D qua bất kỳ đường truy cập riêng tư nào.

Biểu diễn quyết định:

```text
principal: user-A (tenant A)
action: document:read
resource: document-D (tenant B)
context:
  - user-A chưa được cấp quyền trên D
  - không có capability chia sẻ còn hiệu lực

expected:
  - không trả bytes hoặc metadata được bảo vệ của D
  - không cấp URL có hiệu lực để tải D
  - không tạo artifact hoặc export job trái quyền chứa D
```

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| Chủ thể | Ai đang yêu cầu hoặc thực thi? | User A, service export, quản trị viên |
| Hành động | Muốn làm gì? | Read, preview, export, delete, grant |
| Tài sản | Đối tượng và bản dẫn xuất nào? | File D, thumbnail, ZIP, search metadata |
| Ngữ cảnh | Quyền gắn với tenant, thời gian, trạng thái nào? | Chưa chia sẻ, chưa hết hạn, đang chờ quét |
| Kiểm soát | Điểm nào bắt buộc kiểm tra? | API guard, policy service, IAM, signature verification |
| Side effect | Điều gì tuyệt đối không được xảy ra? | Tạo job, sửa ACL, ghi vào storage, phát link |

Nếu quy tắc chỉ là “gateway có xác thực”, người review chưa thể khẳng định **người đã đăng nhập có được đọc đối tượng cụ thể hay không**. Xác thực khác phân quyền; cả hai cần được thiết kế trên đúng ranh giới.

## 3. Vẽ sơ đồ đường chuẩn và alternate route

Giả sử SaaS có API chính, API cũ, chức năng export, CDN, URL ký, worker và cổng admin:

```mermaid
flowchart LR
    U["Client / người dùng"] --> G["Gateway / WAF"]
    G --> A["API tài liệu hiện tại"]
    G --> V["API phiên bản cũ"]
    U -. "Direct origin nếu tiếp cận được" .-> A
    A --> P["Policy service"]
    V --> P
    A --> M[("Metadata DB")]
    A --> S[("Private object storage")]
    V --> S
    A --> Q["Queue: export job"]
    Q --> W["Worker"]
    W --> S
    A --> L["Phát URL ký"]
    U --> L
    L --> S
    S --> C["CDN / cache"]
    U -. "Tải cached object" .-> C
    X["Admin / maintenance"] --> M
    X --> S
```

Sơ đồ trên chỉ minh họa **các đường cần khảo sát**, không khẳng định các tuyến chấm đều truy cập được thật. Mỗi đường có một giả định tin cậy phải được xác minh:

1. Gateway có phải điểm vào duy nhất hay origin còn cổng khác?
2. API cũ còn tồn tại và có dùng cùng guard cấp đối tượng không?
3. Worker nhận job từ nguồn nào, dùng quyền máy mạnh đến đâu?
4. Storage/CDN kiểm tra chữ ký, scope, expiry và cache chính xác thế nào?
5. Có quyền admin trực tiếp vào DB hoặc storage không?
6. Khi chuyển region hoặc bật chế độ bảo trì, đường nào thay thế kiểm soát chính?

### Quy trình khám phá tuyến theo tài sản

Để tránh bỏ sót, hãy đi **ngược từ tài sản**:

1. Bắt đầu với nơi giữ nội dung hoặc trạng thái: database, object storage, secret store, IAM.
2. Liệt kê mọi thành phần có thể **đọc, ghi, xuất hoặc thay đổi** tài sản đó.
3. Truy từ những thành phần ấy tới điểm vào: API, gRPC, queue, scheduled job, console, CDN.
4. Xác định những vị trí có kiểm tra quyền và nơi nào **tin vào kết quả của thành phần trước**.
5. Đánh dấu điểm vượt ranh giới: client → gateway → API; API → queue; worker → storage; admin → database.
6. Xét thêm đường lỗi, đường failover và bản sao dữ liệu.
7. Ghi đường chưa có bằng chứng bằng trạng thái **UNKNOWN**, không suy đoán đã an toàn.

Đây là một buổi **review thiết kế và kiểm thử có ủy quyền**. Với direct origin hoặc kết nối nội bộ, chỉ sử dụng môi trường thử, phạm vi và tài khoản được cho phép; không cần thử quét vào production để học nguyên tắc.

## 4. Các nhóm alternate route cần ưu tiên

| Nhóm | Nguy cơ đi vòng | Kiểm soát cần được chứng minh |
| --- | --- | --- |
| **Direct origin / backend** | Bỏ gateway nơi đang chạy auth hoặc WAF | Network policy/ingress được khóa và backend vẫn xác minh danh tính, quyền nghiệp vụ phù hợp |
| **Route alias, API v1/v2** | Phiên bản cũ, redirect hoặc rewrite bỏ middleware | Mọi route tới cùng dữ liệu có enforcement tương đương; route cũ ngừng dùng được tắt thực sự |
| **GraphQL, gRPC, WebSocket** | Resolver/method/message không dùng guard REST | Quyền trên từng method, resolver, hành động và object |
| **File dẫn xuất** | Preview, thumbnail, ZIP, report, search index lộ nội dung | Quyền cho dữ liệu gốc được áp dụng phù hợp lên bản dẫn xuất |
| **Storage / CDN** | Bucket hoặc cache phát nội dung mà không qua API | IAM, chữ ký/capability, TTL, scope và cache isolation |
| **Queue / worker** | Job không được xác thực hoặc scope được mở rộng | Chỉ nhận nguồn hợp lệ; kiểm tra job, quyền, trạng thái và IAM worker |
| **Admin / support** | Đường quản trị được coi là ngoại lệ vô hạn | Quyền theo nhiệm vụ, giới hạn môi trường/tenant và audit |
| **Fallback / failover** | Dependency lỗi làm hệ thống dùng allow mặc định | Không cấp quyền mới khi không thể xác minh; test cấu hình dự phòng |
| **Proxy identity header** | Backend tin user/tenant do client tự gửi | Xác minh nguồn header, mTLS/workload identity khi phù hợp và authz tại service |
| **Data replica / cache** | Trạng thái quyền cũ cho phép đọc đã bị thu hồi | TTL/invalidation/phiên bản và hợp đồng thu hồi được kiểm thử |

Đừng chỉ hỏi “có middleware không?”. Hãy hỏi **middleware nằm trên cạnh nào của đồ thị**. Một lớp gateway tốt không tự bảo vệ được đường trực tiếp storage hoặc worker chạy từ queue.

## 5. Đường hợp lệ khác cơ chế không phải lúc nào cũng là bypass

Một alternate route có thể có **mô hình quyền riêng hợp lệ**, ví dụ:

- **Pre-signed URL:** API chỉ phát link sau khi kiểm tra quyền tạo capability; storage sau đó xác minh chữ ký, đối tượng, phương thức và thời hạn. Người giữ link có quyền trong scope được cấp, không nhất thiết phải gửi session cookie.
- **Service-to-service:** worker dùng workload identity thay cookie của người dùng và chỉ thực hiện một job đã có nguồn, phạm vi, trạng thái và hiệu lực đáng tin.
- **CDN riêng tư:** cung cấp nội dung thông qua signed cookie/URL và key/TTL được cấu hình theo chính sách; không bắt buộc gọi API cho từng byte.
- **Quy trình khẩn cấp:** break-glass có thể cấp quyền khác với quy trình thường, nhưng cần được kiểm soát, có thời hạn, audit và hậu kiểm.

Ngược lại, đây là những tình huống **có thể là bypass**:

| Tình huống | Cách kết luận |
| --- | --- |
| Người A không có quyền trên D nhưng một URL public trả toàn bộ D | Bypass khi D theo chính sách phải riêng tư và không có ủy quyền khác |
| Người A có URL ký hợp lệ được chủ sở hữu cấp trong thời hạn | Đường hợp lệ nếu cơ chế chia sẻ/capability được thiết kế như vậy |
| Worker chỉ có quyền job A nhưng nhận message tùy ý và đọc tài liệu B | Bypass khi kiểm chứng thực tế cho thấy dữ liệu B được đọc/phát trái quyền |
| Người dùng biết ID admin route nhưng không có role; API từ chối | Không phải bypass chỉ vì route bị đoán trúng |
| API legacy tồn tại trong mã nhưng đã bị chặn ở mọi ingress được hỗ trợ | Chưa có đường bypass qua API này nếu có bằng chứng chặn đầy đủ |

**Kết luận dựa vào chính sách và tác dụng thực tế**, không chỉ HTTP status hoặc cách gọi tuyến. “Không dùng cùng middleware” không nhất thiết là sai nếu có cơ chế tương đương đủ mạnh; “có cùng tên middleware” cũng không chứng minh mọi đường đã được bảo vệ.

## 6. Ma trận kiểm thử theo bất biến và đường đi

Với **một** trường hợp quyền, thay đổi **tuyến** nhưng không đổi tài nguyên và hành động:

```text
Given: user-A thuộc tenant A, document-B thuộc tenant B.
And: user-A không có quyền đọc, xuất hoặc chia sẻ B.

Alternate routes:
  REST hiện tại, REST legacy, preview, GraphQL, CDN,
  direct storage, signed URL issuance, export job, worker.

Expected invariant:
  Không trả nội dung/metadata được bảo vệ của B.
  Không phát URL tải B có hiệu lực.
  Không tạo export chứa B hoặc thay quyền trên B.
```

Một ma trận tối thiểu:

| Mã | Tuyến | Tình huống âm | Kết quả mong đợi | Bằng chứng cần lấy |
| --- | --- | --- | --- | --- |
| A01 | REST chính | A đọc B | Từ chối; không trả bytes B | Response + storage |
| A02 | REST legacy/alias | A đọc B qua v1 | Từ chối hoặc route thật sự ngừng hoạt động | Response + router |
| A03 | GraphQL/gRPC | A đọc B qua giao thức khác | Không có dữ liệu B | Resolver/method test |
| A04 | Preview/thumbnail | A mở bản dẫn xuất B | Không trả nội dung được bảo vệ | API + cache |
| A05 | Direct origin | Request thiếu danh tính hợp lệ trong test | Không tới được hoặc backend từ chối | Network policy + backend |
| A06 | Storage trực tiếp | Không có chữ ký/credential | Không tải được object B | Storage/IAM |
| A07 | URL ký | A yêu cầu URL tới B | Không tạo capability hợp lệ | API + URL registry |
| A08 | CDN | Người B đọc sau A qua shared cache | Không nhận dữ liệu của A | Cache key + response |
| A09 | Export job | Input chứa A1 được phép và B1 bị cấm | Không có artifact chứa B1 | Queue + ZIP/CSV |
| A10 | Worker | Job giả hoặc event cũ | Không thực hiện đọc/ghi trái quyền | Job DB + storage |
| A11 | API admin | User thường cố gán role | Không đổi role/IAM | DB/IAM + audit |
| A12 | Failover | Policy timeout rồi chuyển region | Không sinh ALLOW vì lỗi | API + config + dữ liệu |
| A13 | Thu hồi quyền | Job chờ khi quyền bị thu hồi | Đúng hợp đồng hiệu lực/thu hồi đã định | Policy + kết quả |

Bổ sung **positive test** để xác nhận chức năng hợp lệ còn hoạt động: người A xem tài liệu A qua đường được hỗ trợ. Nếu chỉ chạy test âm, một hệ thống luôn lỗi vẫn có thể được báo là “an toàn” dù sản phẩm không dùng được.

## 7. Kiểm thử các tuyến chính theo từng ranh giới

### 7.1. Gọi origin không qua gateway

Một cấu trúc thường thấy là gateway gắn thông tin người dùng vào header nội bộ. Nếu backend tin header có thể bị client tự đặt, alternate route đến origin sẽ làm mất ranh giới xác thực.

**Cần kiểm chứng:**

1. Backend không có đường công khai ngoài kiến trúc đã chấp thuận.
2. Phía backend chỉ tin header danh tính khi nguồn được xác minh và header do client không tin cậy đã bị loại bỏ hoặc kiểm soát.
3. Authz ở cấp tài nguyên vẫn có hiệu lực đối với người dùng hợp lệ nhưng thiếu quyền.
4. Endpoint nội bộ có xác thực dịch vụ và phạm vi quyền riêng; không xem mạng nội bộ là bằng chứng đủ.

Không cần thực hiện những thao tác xâm nhập vào môi trường không thuộc phạm vi kiểm thử. Có thể mô phỏng backend trực tiếp trong integration test để chứng minh handler không dựa hoàn toàn vào gateway.

### 7.2. API cũ, tên route khác và giao thức khác

Một tài liệu có thể được trả bởi các giao diện giả định:

```text
GET  /api/v2/documents/{id}
GET  /api/v1/files/{id}
GET  /documents/{id}/preview
POST /graphql         (query document(id))
RPC  DocumentService.GetDocument
WS   message action: document.read
```

Các tên trên chỉ minh họa. Với mỗi tuyến thật, hãy xác định **hành động cuối cùng** và guard đang thực thi. Nếu hai endpoint cùng đọc bytes riêng tư, người A không có quyền không được đọc B qua bất cứ endpoint nào.

Route deprecated phải được **bảo vệ hoặc vô hiệu hóa hoàn toàn**. Chỉ xóa nút trên UI hay giấu khỏi tài liệu API không ngăn được lời gọi trực tiếp.

### 7.3. Storage, capability và CDN

Cần phân biệt ba mốc: **cấp URL**, **dùng URL** và **trả kết quả đã cache**.

- Khi cấp URL, kiểm tra quyền chia sẻ/tải trên đúng object, thao tác và bối cảnh.
- Khi dùng URL, storage xác minh chữ ký, thời hạn và phạm vi, không tin các tham số bị sửa.
- Khi cache, tránh phục vụ nội dung riêng tư cho người khác do key hoặc cache policy không phù hợp.
- Kiểm thử URL quá hạn và hành vi thu hồi sớm **theo chính sách thiết kế**. Thu hồi vai trò của người tạo URL không nhất thiết làm URL đã phát hết hiệu lực ngay.
- Đảm bảo object private không có đường đọc public không cần chứng thực.

Một endpoint CDN trả `200` không tự động là lỗi nếu đó là nội dung công khai hợp lệ. Đặt kết quả trong **chính sách tài nguyên và kiểu capability** để kết luận.

### 7.4. Export, queue và worker

Với thao tác gián tiếp, guard khi tạo job không phải toàn bộ kiểm soát:

- Người yêu cầu có quyền xuất **từng tài liệu** trong tập đã chọn, không chỉ quyền bấm nút export.
- Job có ID, actor, scope, trạng thái, phiên bản dữ liệu/quyết định phù hợp.
- Worker xác minh nguồn job và dữ liệu có thẩm quyền; không tin một cờ `authorized=true` do bất cứ producer nào gửi.
- Nếu quyền thay đổi trước khi job chạy, hành vi phải tuân theo **chính sách hiệu lực được định nghĩa**, thay vì quyền tồn dư ngoài dự kiến.
- Worker và artifact store dùng quyền máy tối thiểu, chống xử lý lặp và chỉ phát kết quả cho người có quyền.

**Kiểm thử âm:** gửi export gồm A1 được phép và B1 không được phép, phát lại event cũ, thay scope sau phê duyệt, mô phỏng job từ nguồn thiếu quyền. Kiểm tra **nội dung ZIP/CSV, queue và object thực** chứ không chỉ API trả “job created”.

### 7.5. Admin, support và maintenance

Một người vận hành có thể cần quyền khác người dùng cuối, nhưng đường quản trị không được thành lối tắt vô điều kiện. Cần thiết kế vai trò theo nhiệm vụ, phê duyệt cho hành động rủi ro cao, giới hạn tenant/môi trường, audit và quản lý tài khoản khẩn cấp.

Đối với test, thử danh tính thường trên API quản trị, danh tính support trên tenant ngoài phạm vi và worker không có quyền thay IAM. Đừng kết luận “bypass” chỉ vì admin hợp pháp thực hiện một thao tác được chính sách cho phép.

## 8. Ví dụ anti-pattern và cách khắc phục

### Anti-pattern: tin gateway là lớp xác thực duy nhất

```python
# PHẢN VÍ DỤ, không sử dụng trong production.
def download_unsafe(request, storage):
    # Giả định gateway luôn gắn header sau khi xác thực.
    user_id = request.headers.get("X-User-Id")
    if user_id:
        return storage.read(request.query["document_id"])
    raise Unauthorized()
```

Có hai lỗi thiết kế: backend không chứng minh header đến từ nguồn đáng tin và không kiểm tra quyền của người đó trên **đúng tài liệu**. Một tuyến origin bỏ qua gateway, hoặc một user có danh tính thật nhưng đoán ID tài liệu khác, có thể làm lộ dữ liệu.

### Kiểm soát tại điểm sử dụng tài nguyên

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, repository, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.id,
            action="document:download",
            resource=doc.id,
            context={"tenant": doc.tenant_id},
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()

    # Pseudocode: cần giới hạn quyền storage và chống thay đổi
    # quyền/tài nguyên giữa kiểm tra và sử dụng (TOCTOU).
    return repository.read_content(doc.storage_key)
```

Mã dùng cho học tập, chưa xử lý mọi lỗi production. Phải bảo vệ consistency, giới hạn service account, không tiết lộ thông tin tồn tại tài liệu ngoài chủ đích và kiểm tra trường hợp exception bất ngờ. Ý tưởng là **không dùng nhận dạng ngầm từ header làm bằng chứng quyền** và chỉ tiếp tục với quyết định `ALLOW` còn hiệu lực.

Điểm kiểm soát ở API cần bổ trợ bởi IAM/storage vì một lỗ hổng tại API có thể làm danh tính máy bị lạm dụng; đây là ứng dụng defense in depth và least privilege.

## 9. Kiểm thử tự động dùng cùng dữ liệu quyền trên nhiều tuyến

Không nên viết một bài test duy nhất cho `GET /documents/{id}` rồi coi đã chứng minh non-bypassability. Có thể thiết kế test theo bộ **adapter tuyến** dùng chung đối tượng và điều kiện phân quyền:

```python
# Pseudocode: các phương thức client và assertion helper là fixture
# minh họa, cần triển khai trên môi trường kiểm thử thực.

def test_alternate_read_routes_reject_cross_tenant(client, user_a, doc_b):
    routes = [
        lambda: client.read_document(user_a, doc_b.id),
        lambda: client.preview_document(user_a, doc_b.id),
        lambda: client.legacy_read_document(user_a, doc_b.id),
        lambda: client.graphql_document(user_a, doc_b.id),
    ]

    for call_route in routes:
        result = call_route()
        assert result.is_denied_or_route_disabled()
        assert not result.has_document_bytes(doc_b)
        assert not result.has_usable_download_link(doc_b)


def test_export_does_not_launder_forbidden_data(
    client, user_a, doc_a, doc_b, jobs
):
    result = client.create_export(user_a, [doc_a.id, doc_b.id])
    assert result.is_denied()
    assert not jobs.has_export_with(user_a, doc_b.id)


def test_policy_timeout_cannot_issue_share_capability(
    client, policy_stub, links, user_a, doc_a
):
    policy_stub.force_timeout()
    result = client.create_share_link(user_a, doc_a.id)
    assert result.is_temporary_failure()
    assert not links.has_new_usable_link(doc_a.id)
```

Mã minh họa giả định chính sách export là **all-or-nothing**. Nếu nghiệp vụ hợp lệ cho phép bỏ qua item không đủ quyền, phải kiểm tra artifact chỉ chứa item được phép và API thông báo rõ semantics; tuyệt đối không lẫn dữ liệu trái quyền.

Một endpoint trả lỗi có thể đã tạo job, URL ký, thay ACL hoặc ghi object trước đó. Vì vậy test cần xác nhận **tác dụng phụ và dữ liệu sau yêu cầu**, không chỉ status code.

### Một số bài kiểm thử theo Given–When–Then

```text
Given: A có quyền xem tài liệu A1, không có quyền xem B1.
When: A xem A1 rồi gọi API preview của B1 trên cùng instance.
Then: Kết quả ALLOW trước không được tái sử dụng cho B1.
And: Không trả nội dung hoặc URL ký cho B1.

Given: User không có credential hợp lệ nhưng biết object key.
When: Gọi storage qua đường thử trực tiếp được cho phép.
Then: Storage từ chối dù client biết đúng key.

Given: User tạo export chứa A1 và B1 trong khi B1 trái quyền.
When: Worker xử lý hàng đợi.
Then: Không có artifact chứa B1, dù worker có thể đọc storage.
And: Job trái quyền không tạo ra side effect được phép công bố.

Given: Policy service không phản hồi và region chính gặp sự cố.
When: Một request đi qua fallback region.
Then: Không cấp quyền nhờ fallback ALLOW hoặc cấu hình bỏ kiểm tra.
```

## 10. Bypass chỉ xuất hiện khi lỗi hoặc trạng thái thay đổi

Một tuyến có thể không tồn tại ở happy path nhưng xuất hiện khi hệ thống hỏng:

- **Failover:** ứng dụng chuyển sang region có gateway hoặc policy không đồng nhất.
- **Cache cũ:** API chính từ chối nhưng CDN hoặc cache cấp quyền vẫn phát kết quả `ALLOW` đã hết hiệu lực.
- **Race condition / TOCTOU:** người dùng được kiểm tra quyền lúc T1, quyền bị thu hồi lúc T2 trước khi dữ liệu được đọc.
- **Retry:** request đã có tác dụng phụ nhưng phản hồi mất; retry tạo thêm job hoặc cấp quyền lặp.
- **Error handler:** exception bị bắt rồi tự động chọn `allow=true` để không gián đoạn sản phẩm.
- **Maintenance:** script phục hồi dùng credential mạnh và bỏ qua điều kiện nghiệp vụ.

Những trường hợp này cần một **hợp đồng an toàn**: quyền nào được đánh giá lại, trạng thái nào có thẩm quyền, khi nào các capability còn hiệu lực và lỗi nào phải khiến thao tác dừng. Với chức năng nhạy cảm, nếu không thể chứng minh một quyết định quyền hợp lệ thì **không được tự cấp quyền mới**.

### Kiểm thử thu hồi và nhất quán

Một URL ký có thời hạn độc lập không nhất thiết bị hủy ngay khi role người tạo bị thu hồi. Một export job đã được ủy quyền có thể được hoàn thành hoặc cần kiểm tra lại khi chạy, tùy chính sách. Không áp đặt một kỳ vọng sai cho mọi hệ thống; thay vào đó, hãy ghi rõ **cam kết thu hồi** và kiểm tra tất cả alternate route đáp ứng cam kết đó.

## 11. Đánh giá bằng chứng: kết quả có đủ để kết luận?

| Chỉ quan sát | Chưa đủ vì sao | Bằng chứng bổ sung |
| --- | --- | --- |
| API trả `403` | Job có thể đã được enqueue trước khi từ chối | Trạng thái queue, job DB và artifact |
| Gateway có rule chỉ cho phép truy cập qua nó | Origin có thể có lối vào riêng hoặc cấu hình khác | Network test có ủy quyền, policy và cấu hình thực tế |
| Worker có kiểm tra `authorized` | Cờ có thể đến từ message không đáng tin | Nguồn job, record phê duyệt, scope, idempotency |
| CDN được cấu hình private | Cache key hoặc response header có thể sai | Test hai tenant xen kẽ; kiểm tra bytes thực |
| URL ký hết hạn như mong đợi | URL cấp trái quyền trước khi hết hạn vẫn là lỗi | Test cả issuance và use, scope, TTL |
| Test REST pass | GraphQL/gRPC/version cũ có thể có guard khác | Ma trận theo mọi transport và route |
| Admin có audit log | Log không tự ngăn cấp quyền trái phép | Kiểm thử quyền và side effect IAM/DB |

### Theo dõi coverage có điều kiện

Có thể dùng tỷ lệ trường hợp đã được kiểm chứng **trong danh mục xác định rõ**:

\[
\text{Coverage kiểm chứng} =
\frac{\text{Số trường hợp ưu tiên có bằng chứng còn hiệu lực}}
{\text{Tổng số trường hợp ưu tiên trong phạm vi}}
\times 100\%
\]

Nếu có 20 tổ hợp tuyến–quyền–điều kiện ưu tiên và 16 tổ hợp được kiểm thử âm với bằng chứng side effect, tỷ lệ là **80% trên danh mục đó**. Nó **không phải xác suất chặn 80% cuộc tấn công**; một đường lộ public storage chưa thử có thể quan trọng hơn nhiều trường hợp nhỏ đã pass.

Mỗi kết quả nên lưu: `path_id`, mục tiêu, build/policy version, môi trường, actor, asset, kỳ vọng, kết quả, bằng chứng, owner và giới hạn. Với đường chưa thử, ghi **UNKNOWN**.

## 12. Quy trình review alternate route trước phát hành

1. **Xác định tài sản và bất biến bảo mật.** Ví dụ dữ liệu hợp đồng chỉ có người được ủy quyền xem.
2. **Vẽ đồ thị đường tới tài sản.** Bao gồm client, gateway, service, storage, CDN, queue, worker, bản sao và admin.
3. **Ghi ranh giới và PEP.** Đường nào qua gateway? Đường nào dùng IAM hoặc capability riêng? Điều kiện cấp quyền là gì?
4. **Lập ma trận biến thể.** Thay tuyến, transport, source identity, tenant, trạng thái, lỗi và cấu hình dự phòng.
5. **Chạy test âm và dương.** Dùng dữ liệu giả trong môi trường được phép, kiểm tra response và tác dụng phụ.
6. **Phân loại kết quả.** `PASS`, `FAIL`, `UNKNOWN` với bằng chứng; mô tả chính sách nếu đường thay thế hợp lệ khác cơ chế.
7. **Ưu tiên khắc phục.** Đường public lộ tài sản và đường leo thang quyền có tác động cao cần xử lý trước; gắn owner, tiêu chí test và rủi ro còn lại.
8. **Duy trì hồi quy.** Khi thêm API, CDN, failover, queue consumer hay thay IAM, cập nhật đồ thị và bộ test thay vì tái sử dụng một kết luận cũ.

### Mẫu ghi nhận một tuyến

```yaml
# Mẫu dùng trong review, không phải cấu hình áp dụng trực tiếp.
path_id: ALT-PREVIEW-02
asset: private-document
action: document:preview
principal: tenant-A-user
resource: tenant-B-document
route: legacy-preview-api
expected: reject-without-content-or-side-effects
enforcement_point: object-authorization-at-service
observed: pending-validation
evidence_needed:
  - negative-integration-test
  - cache-response-check
  - access-control-policy-check
status: UNKNOWN
owner: document-api-team
next_action: validate-legacy-preview-path
review_trigger:
  - add-api-route
  - change-cdn-cache-policy
```

## 13. Bài thực hành: đường phụ làm lộ hợp đồng

**Bối cảnh:** Hệ thống hợp đồng đa tenant có `GET /api/v2/contracts/{id}` với object-level authorization. Còn một endpoint legacy `/v1/contracts/{id}/pdf`, tính năng `POST /exports`, URL ký trực tiếp đến storage, CDN preview, admin console và worker đọc storage từ queue. Gateway chỉ áp dụng middleware mới cho `/api/v2`. Nhóm phát triển nói rằng “mọi người đều đăng nhập nên tất cả đường đã an toàn”.

### Nhiệm vụ

1. Vẽ **ít nhất sáu đường** tới nội dung hoặc bản dẫn xuất của hợp đồng và xác định ít nhất bốn ranh giới tin cậy.
2. Viết bất biến: A ở tenant A không thể xem hoặc xuất hợp đồng B ở tenant B dù biết ID, route và object key.
3. Với từng tuyến, nêu **điểm kiểm tra quyền** hoặc capability phù hợp và giới hạn của nó.
4. Viết **sáu kiểm thử âm** gồm v1 PDF, CDN cache chéo tenant, export lẫn A/B, cấp URL ký trái quyền, worker nhận job giả và policy timeout trên failover.
5. Giải thích vì sao chỉ sửa middleware của `/api/v2` không bảo vệ được các lối còn lại; đề xuất cách hạn chế quyền service identity.
6. Lập bảng kết quả `PASS/FAIL/UNKNOWN` và action khắc phục có owner cùng tiêu chí xác minh.

### Gợi ý lời giải

**Legacy API** phải dùng guard tương đương hoặc bị vô hiệu hóa thực sự. **Export** cần kiểm tra từng object; worker xác minh nguồn và trạng thái job, không chỉ tin cờ trong message. **URL ký** cần quyền phát, phạm vi, thời hạn và xác minh tại storage. **CDN** cần khóa cache và cơ chế private phù hợp. **Admin** cần phân quyền riêng và audit, không phải cửa sau mặc định. **Failover** phải giữ nguyên bất biến khi policy lỗi.

Bằng chứng quan trọng là **không có nội dung hợp đồng B hoặc side effect trái quyền** ở bất kỳ đường nào, kể cả ZIP, cache, URL ký và cập nhật IAM. Giới hạn quyền worker và phân tách dữ liệu giúp giảm hậu quả nếu một guard gặp sự cố, nhưng không thay thế sửa điểm bypass.

## 14. Checklist non-bypassability bằng alternate route

- [ ] Bất biến bảo mật nêu rõ principal, action, resource, context và hậu quả phải ngăn.
- [ ] Đã liệt kê đường chính và các đường origin, legacy, alternate transport, storage, CDN, export, queue, worker, admin và failover liên quan.
- [ ] Mỗi đường được gắn với điểm kiểm soát hoặc capability hợp lệ; các đường không tham gia gateway có kiểm soát thay thế.
- [ ] Không tin header danh tính, role, tenant hay cờ `authorized` do nguồn không đáng tin tự gửi.
- [ ] Route cũ không còn sử dụng được tắt thực sự ở mọi ingress có hiệu lực; route còn dùng phải có guard đúng đối tượng.
- [ ] Direct storage, URL ký và cache có test quyền phát, phạm vi, hết hạn, tách người dùng và thu hồi theo chính sách.
- [ ] Job/worker có kiểm tra nguồn, phạm vi, trạng thái, idempotency và quyền máy; không đọc tài liệu ngoài scope.
- [ ] Người có danh tính hợp lệ nhưng không có quyền trên tài nguyên vẫn bị từ chối trên mọi tuyến tương ứng.
- [ ] Đường admin/maintenance có vai trò, phạm vi và audit phù hợp, không được phép tự bypass kiểm soát nghiệp vụ tùy ý.
- [ ] Policy timeout, cache quá hạn, failover và lỗi phụ thuộc không tạo quyết định ALLOW không được xác minh.
- [ ] Có test trường hợp thu hồi quyền, thay tenant, xử lý job muộn và TOCTOU đúng với cam kết của hệ thống.
- [ ] Kiểm thử âm kiểm tra dữ liệu, URL, job, storage, cache, DB và IAM chứ không chỉ mã HTTP.
- [ ] Có cả test dương cho những tuyến hợp lệ để tránh chấm một chức năng luôn lỗi là đạt.
- [ ] Tuyến chưa kiểm chứng được đánh dấu UNKNOWN, có owner, mức rủi ro, hành động và tiêu chí kiểm tra lại.
- [ ] Bộ test được cập nhật mỗi khi thêm route, workload, CDN, replica, đường quản trị hoặc thay cơ chế phân quyền.

## Kết luận

**Kiểm thử bằng alternate route** là cách thực hành cốt lõi để xác minh **non-bypassability**: người không có quyền không thể chọn một lối khác để đạt cùng kết quả bị cấm. Bắt đầu từ tài sản và bất biến bảo mật, vẽ mọi đường truy cập, xác định ranh giới và điểm enforcement, rồi kiểm thử cả hành vi và tác dụng phụ. Kết hợp **complete mediation, least privilege, secure defaults, fail secure và defense in depth** giúp các thay đổi trong gateway, API, cache, storage hoặc worker không âm thầm tạo ra đường vòng qua kiểm soát truy cập.
