# Kiểm thử đường đi trực tiếp và gián tiếp

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích nguyên tắc **complete mediation**: mọi hoạt động truy cập đến tài nguyên được bảo vệ phải chịu một cơ chế kiểm soát quyền có hiệu lực, không chỉ đường đi phổ biến qua giao diện.
- Phân biệt **đường đi trực tiếp** (API, storage, endpoint quản trị) và **đường đi gián tiếp** (export, queue, worker, URL ký, webhook, cache, truy vấn tổng hợp) đến cùng một tài sản.
- Lập danh mục đường truy cập theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, xác định điểm thực thi quyền và ranh giới tin cậy của mỗi đường.
- Thiết kế kiểm thử âm để chứng minh các đường vòng không tiết lộ dữ liệu, không thay đổi trạng thái và không tạo tác vụ có đặc quyền khi người gọi thiếu quyền.
- Phân tích quyền bị thu hồi, cache cũ, thao tác bất đồng bộ, timeout và các trường hợp kiểm tra quyền rồi trạng thái thay đổi trước khi sử dụng (*TOCTOU*).
- Ghi nhận coverage, bằng chứng, khoảng trống và quyết định kiến trúc trước khi đưa chức năng vào production.

## 1. Tại sao phải kiểm thử cả đường trực tiếp lẫn gián tiếp?

**Complete mediation** là nguyên tắc thiết kế bảo mật yêu cầu **mọi lần truy cập đến đối tượng được bảo vệ** phải được điều tiết bởi cơ chế kiểm soát truy cập phù hợp. Không được giả định rằng một truy cập hợp lệ trước đây, việc biết ID tài nguyên, việc gọi từ dịch vụ nội bộ hoặc một kiểm tra ở giao diện sẽ tự động làm cho truy cập mới hợp lệ.

Trong một hệ thống tài liệu, người dùng có thể lấy nội dung bằng nhiều cách: bấm nút tải từ giao diện, gọi thẳng REST API, dùng GraphQL, yêu cầu tạo ZIP, nhận một URL ký tới object storage, truy xuất bản xem trước từ CDN, hoặc gián tiếp kích hoạt worker xuất tài liệu. **Nếu một đường không chịu kiểm soát thích hợp, kiểm soát tốt ở đường còn lại không đủ bảo vệ tài sản.**

Ví dụ: endpoint `GET /documents/{id}` đã kiểm tra quyền theo tenant, nhưng `GET /documents/{id}/preview` chỉ kiểm tra người dùng có đăng nhập. Người dùng tenant A đoán được ID tài liệu B và xem bản preview của B. Đây là lỗi complete mediation dù API tải chính vẫn an toàn.

### Kiểm tra mọi lần truy cập không có nghĩa gọi policy service ở mọi byte

Nguyên tắc yêu cầu **bằng chứng quyền còn hiệu lực tại điểm được phép sử dụng**, không nhất thiết bắt mọi gói tin hoặc từng byte phải gọi một dịch vụ phân quyền từ xa. Hệ thống có thể dùng token/capability được bảo vệ bằng mật mã, quyết định cache có phạm vi và thời hạn, phiên làm việc hoặc kiểm tra tại storage, **nếu** cơ chế đó ràng buộc đúng chủ thể hoặc người giữ capability, hành động, tài nguyên, thời hạn và điều kiện thu hồi theo chính sách.

Điều không được phép là *bỏ kiểm tra* ở đường mới mà không có cơ chế thay thế tương đương. Cũng không nên chuyển việc tin cậy một cách ngầm định từ client sang API, từ API sang queue, hoặc từ worker sang storage.

### Phân biệt bốn câu hỏi dễ lẫn

| Câu hỏi | Nội dung | Không thể dùng thay cho |
| --- | --- | --- |
| **Xác thực** | Ai đang gọi? Token/credential có hợp lệ không? | Quyền trên đúng tài liệu hoặc hành động |
| **Phân quyền** | Chủ thể này có thể thực hiện hành động trên tài nguyên, trong ngữ cảnh này không? | Quyết định của người khác hoặc của tài nguyên khác |
| **Mediation** | Mọi đường đến tài sản có thực thi cơ chế quyền phù hợp không? | Một middleware chỉ nằm ở đường API thông thường |
| **Least privilege** | Quyền thực tế của dịch vụ/worker có bị giới hạn không? | Guard nghiệp vụ của API hoặc kiểm tra nguồn job |

Một thiết kế mạnh thường phối hợp cả bốn: danh tính được xác thực, quyền được quyết định đúng đối tượng, mọi đường sử dụng đều chịu guard và các danh tính máy không có nhiều đặc quyền hơn chức năng cần.

## 2. Xác định đường trực tiếp, gián tiếp và tài sản cần bảo vệ

Hãy dùng một hệ thống SaaS đa tenant làm ví dụ. Người dùng tải tài liệu lên, xem bản preview, chia sẻ và xuất nhiều tài liệu cùng lúc. Nội dung nằm trong object storage riêng tư; API lưu metadata và đánh giá chính sách quyền; worker xử lý tệp qua queue; CDN có thể phục vụ nội dung đã cấp phép.

```mermaid
flowchart LR
    U["Người dùng / client"] -->|"REST, GraphQL"| G["Gateway"]
    G --> A["Document API"]
    A -->|"Đánh giá quyền"| P["Authorization service"]
    A -->|"Metadata, tenant"| M[("Metadata DB")]
    A -->|"Đọc/ghi object"| S[("Private object storage")]
    A -->|"Tạo export job"| Q["Queue"]
    Q --> W["Export / preview worker"]
    W -->|"Đọc nguồn, ghi kết quả"| S
    A -->|"Phát capability có scope/TTL"| L["URL ký / token chia sẻ"]
    L -->|"Truy cập trực tiếp"| S
    S --> C["CDN / cache nếu được phép"]
    U -.->|"Tải qua URL đã phát"| L
    U -.->|"Dùng cache hoặc đường tài nguyên"| C
    X["Admin / support"] -->|"Đường quản trị riêng"| A
```

Sơ đồ có hai loại đường:

- **Trực tiếp đối với client:** client → API để đọc/sửa/xóa, client → URL ký/storage hoặc CDN để lấy bytes, client → API quản trị nếu có đặc quyền.
- **Gián tiếp đối với client:** client → API tạo job → queue → worker → storage; client → API tạo liên kết → người nhận link → storage; sự kiện webhook hoặc tác vụ định kỳ tác động đến tài nguyên sau một thời gian.

Không nên đánh giá chỉ từ việc có WAF tại gateway. Một URL ký đến storage có thể **không đi qua gateway**, worker có thể chạy bằng quyền service account và cache có thể trả nội dung mà không gọi lại API. Complete mediation buộc thiết kế nêu rõ **điểm kiểm soát thay thế** cho từng đường.

### Đường truy cập là một chuỗi, không chỉ một endpoint

Một đường cần được mô tả bằng:

`chủ thể ban đầu → điểm vào → các thành phần trung gian → điểm kiểm soát quyền → thao tác thực tế trên tài sản`.

Ví dụ, *“người xem được mời → yêu cầu export → API → queue → worker → storage → ZIP tải xuống”* là một đường riêng, ngay cả khi nó dùng cùng một bản ghi tài liệu với `GET /documents/{id}`. Việc chỉ kiểm tra người xem có quyền gọi `POST /exports` chưa chứng minh người đó được đọc **từng đối tượng** trong bản xuất.

## 3. Lập danh mục đường đi và điểm thực thi quyền

Một ma trận truy cập nên bắt đầu từ **tài sản và hành động** thay vì từ danh sách route đã biết. Với mỗi hàng, ghi nguồn yêu cầu, thao tác cuối, guard hiện có, cơ chế tin cậy được chuyển tiếp và bằng chứng cần kiểm tra.

| Đường / đầu vào | Tài sản và hành động | Điểm mediation cần có | Khoảng trống thường gặp |
| --- | --- | --- | --- |
| `GET /documents/{id}` | Đọc nội dung một tài liệu | API xác thực + quyền theo object/tenant; storage quyền máy hạn chế | Chỉ kiểm tra token hợp lệ |
| `GET /documents/{id}/preview` | Đọc nội dung đã biến đổi | Guard tương đương đọc nội dung gốc và kiểm soát cache | Preview được xem là dữ liệu công khai |
| `GET /documents?search=...` | Liệt kê/đọc metadata | Filter theo quyền trước khi trả kết quả | Lộ tên tài liệu hoặc owner qua kết quả tìm kiếm |
| `POST /exports` | Đọc nhiều tài liệu và tạo kết quả | Kiểm tra quyền từng tập đầu vào, xác minh job và quyền khi thực thi theo chính sách | Chỉ kiểm tra quyền tạo job |
| `POST /documents/{id}/share` | Tạo quyền truy cập mới | Kiểm tra quyền chia sẻ trên object; bind scope/TTL/người nhận | Editor được tạo link vượt quyền đọc hoặc quản trị |
| URL ký tải trực tiếp | Đọc object không qua API | Kiểm tra lúc phát capability và khi storage xác minh chữ ký/scope/expiry | URL không ràng buộc object, sống quá lâu, lộ trong log |
| CDN / cache preview | Phát bytes đã cache | Cache key/chính sách private đúng principal hoặc capability, thời hạn và invalidation | Nội dung tenant B được phục vụ qua khóa cache dùng chung |
| Queue → worker | Đọc/ghi tài liệu trong job | Nguồn job đáng tin, quyết định còn hiệu lực theo quy tắc và IAM worker tối thiểu | Worker tin `authorized: true` do producer bất kỳ gửi |
| GraphQL/gRPC/WebSocket | Truy vấn hoặc thay đổi object qua transport khác | Kiểm tra trên từng resolver/method/message cần quyền | Middleware chỉ bao phủ REST hoặc handshake ban đầu |
| API nội bộ / batch / scheduler | Đọc/xóa/sửa bằng danh tính máy | Policy đúng actor/operation/scope tại điểm thực hiện | “Internal” được hiểu là bypass authorization |
| Cổng hỗ trợ/quản trị | Xem hoặc sửa dữ liệu theo đặc quyền hỗ trợ | Quyền hẹp, lý do, audit và phạm vi được giao | Support role đọc toàn bộ tenant không hạn chế |
| Sao lưu, báo cáo, log | Bản sao nội dung/metadata | Quyền riêng cho bản sao, xuất và tải lại | Dữ liệu bị bảo vệ ở API nhưng công khai trong artifact |

Ma trận này chỉ là mẫu. Một hệ thống thực tế cần liệt kê thêm các đường đọc bằng SDK, webhook, API phiên bản cũ, truy vấn trực tiếp DB, công cụ migration và kênh phục hồi nếu những đường đó có thể chạm tới tài sản được bảo vệ.

### Quy tắc bao phủ

Với một tài sản có giá trị, hãy hỏi: **Nếu người dùng không có quyền, họ có thể tiếp cận tài sản qua bất kỳ đường nào khác không?**. Nếu một nhánh chưa có bằng chứng, ghi **`UNKNOWN`**, không tự suy ra nó an toàn vì đi qua mạng nội bộ hoặc dùng chung service account.

Một hàng được coi là đã kiểm chứng khi có: mô tả đường đầy đủ, chính sách áp dụng, kết quả kiểm thử âm và xác nhận **không có side effect trái quyền**. Mã HTTP `403` tự nó chưa đủ nếu object đã bị đọc/ghi, URL ký đã được phát hoặc job đã enqueue trước khi trả lỗi.

## 4. Đặt guard ở đúng ranh giới tin cậy

Đối với đường đọc riêng tư, quyết định nên ràng buộc với **principal – action – resource – context**. Ví dụ:

```text
principal  = danh tính người dùng đã xác minh hoặc capability hợp lệ
action     = document:read, document:preview, document:export, ...
resource   = object ID và metadata do server quản lý
context    = tenant, thời hạn, trạng thái chia sẻ, phạm vi dự án, ...

allow_access = verified_identity_or_capability
               AND valid_permission_for(action, resource, context)
               AND resource_state_allows_action
```

Chỉ ID đúng, tên endpoint khó đoán hoặc một cờ `isAdmin` client tự gửi đều không phải bằng chứng quyền. Một request có token hợp lệ vẫn có thể đọc sai tenant nếu hệ thống chỉ kiểm tra đăng nhập. Quyền phải được gắn với **tài nguyên cụ thể**, không chỉ loại tài nguyên.

### Ba thuộc tính của điểm kiểm soát truy cập

- **Không bị đi vòng:** mọi đường vào tài sản đều chịu kiểm tra phù hợp, kể cả API nội bộ, đường tải trực tiếp, worker và luồng lỗi.
- **Không dễ bị can thiệp:** người gọi không thể sửa kết quả policy, quyền máy hoặc dữ liệu mang quyết định chỉ bằng input không tin cậy.
- **Đủ đơn giản để kiểm chứng:** nơi thực thi quyền, trường dữ liệu và các nhánh `ALLOW`/`DENY`/lỗi rõ ràng, dễ viết negative test.

Các thuộc tính này gần với ý tưởng **reference monitor**: kiểm soát tham gia mọi truy cập, được bảo vệ khỏi sửa trái phép và có thể được phân tích. Một hệ thống phân tán có thể có nhiều điểm enforcement, nhưng chúng cần tuân cùng bất biến bảo mật và không để lọt một đường vòng.

### Check ở thời điểm nào?

Một số hành động có nhiều mốc bảo mật: khi tạo yêu cầu, khi phát token/URL ký, khi worker bắt đầu, khi thực sự đọc dữ liệu và khi trả kết quả. Cần xác định **điểm kiểm tra có hiệu lực** cho từng mô hình:

- **Đọc qua API:** kiểm tra quyền trước khi truy xuất/phát nội dung; xem xét quyền thay đổi trong khoảng giữa kiểm tra và sử dụng.
- **Phát URL ký:** kiểm tra quyền tạo capability; bind nó với object/operation, thời hạn ngắn phù hợp và điều kiện của storage. URL đã phát có thể vẫn dùng được cho đến hết hạn dù quyền người tạo bị thu hồi, tùy cơ chế.
- **Job chạy muộn:** bảo đảm job do nguồn hợp lệ tạo; quyết định rõ việc đánh giá lại quyền khi chạy, kiểm soát phiên bản/scope và quyền của service identity.
- **Tải từ cache:** dữ liệu riêng tư phải được phân tách theo chính sách người dùng/capability; không dùng cache chung công khai cho nội dung được kiểm soát cá nhân nếu không có cơ chế bảo vệ tương đương.

Việc chọn lúc đánh giá quyền là một quyết định kiến trúc có đánh đổi độ trễ/khả dụng/thu hồi; không thể thay bằng giả định “đã kiểm tra một lần thì mãi mãi hợp lệ”.

## 5. Các lỗi đi vòng phổ biến cần biến thành bài kiểm thử

| Mẫu lỗi | Vì sao xảy ra | Ví dụ kiểm thử cần có |
| --- | --- | --- |
| **Chỉ kiểm tra ở UI** | Nút bị ẩn nhưng endpoint vẫn nhận request | Gọi API trực tiếp không qua giao diện |
| **Chỉ bảo vệ route chính** | Preview, export, search hoặc API phiên bản cũ thiếu guard | Cùng object, thử mọi kiểu đọc và trả metadata |
| **Dùng ID làm bằng chứng quyền** | Server không kiểm tra chủ sở hữu/tenant | Người A gửi đúng ID object của B |
| **Chỉ kiểm tra tại gateway** | Worker/internal API/storage không đi qua gateway | Gọi qua đường được phép trong môi trường test, xác minh guard nội bộ |
| **Cấp URL ký trước khi check** | Capability có hiệu lực được sinh khi chưa có quyết định `ALLOW` | Ép policy timeout, kiểm tra không phát URL |
| **Cache sai ngữ cảnh** | Cache key thiếu principal/tenant/action | Gọi xen kẽ A/B qua cùng cache hoặc CDN |
| **Tin dữ liệu trong queue** | Message không được xác minh nguồn, scope, phiên bản | Gửi event giả hoặc phát lại event cũ trong test |
| **Đường batch thiếu kiểm tra từng item** | Chỉ kiểm tra quyền gọi chức năng export | Trộn object A được phép với object B không được phép |
| **Admin/service account quá rộng** | Một guard bị bỏ qua thì quyền máy cho truy cập mọi tài sản | Dùng service identity thử truy cập ngoài phạm vi |
| **Fail open khi dependency lỗi** | Middleware dùng `True` hoặc giá trị cache không hợp lệ | Ép policy timeout sau một lần `ALLOW` |
| **TOCTOU / quyền bị thu hồi** | Quyền thay đổi giữa lúc kiểm tra và sử dụng | Thu hồi quyền khi job đang chờ, thử lại với kết quả mong đợi theo chính sách |

Đặc biệt lưu ý **đường sai lệch về định dạng**: REST, GraphQL resolver, gRPC method, API mobile, endpoint `/v1` còn tồn tại, WebSocket command, webhook hoặc thao tác import đều có thể truy cập cùng một tài sản nhưng sử dụng guard khác nhau. Không được coi việc kiểm thử một transport là bằng chứng bao phủ transport khác.

## 6. Ví dụ kỹ thuật: bảo vệ cả đọc trực tiếp và tạo export gián tiếp

### Phản ví dụ: API export chỉ kiểm tra đăng nhập

```python
# PHẢN VÍ DỤ: không áp dụng vào hệ thống thật.
def create_export_unsafe(identity, document_ids, queue):
    if not identity.is_authenticated:
        raise Unauthorized()

    # Không kiểm tra quyền đọc từng tài liệu trong document_ids.
    queue.publish({
        "actor": identity.id,
        "document_ids": document_ids,
        "authorized": True,  # Worker có thể tin cờ không có nguồn xác minh.
    })
    return {"status": "queued"}
```

Một người dùng chỉ có quyền trên tài liệu A có thể đưa ID tài liệu B vào job. Worker có service account đọc toàn bucket, tạo ZIP chứa cả B rồi phát link tải. Người dùng vượt quyền **qua thao tác gián tiếp**, dù đường `GET /documents/B` bị chặn.

### Mã giả: tạo job có kiểm tra theo từng đối tượng

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def create_export(identity, document_ids, repository, policy, jobs):
    if identity is None or not identity.verified:
        raise Unauthorized()

    # Giới hạn số phần tử và chống đầu vào bất thường theo thiết kế.
    ids = unique_and_bounded(document_ids)
    if not ids:
        raise InvalidRequest()

    metadata = repository.get_metadata_batch(ids)
    if len(metadata) != len(ids):
        raise NotFoundOrForbidden()

    try:
        for doc in metadata:
            decision = policy.evaluate(
                principal=identity.id,
                action="document:export",
                resource=doc.id,
                tenant=doc.tenant_id,
            )
            if decision is not Decision.ALLOW:
                raise NotFoundOrForbidden()
    except PolicyUnavailable:
        raise ServiceUnavailable()  # Không tạo export nếu chưa được xác minh.

    # Tạo job server-side với phạm vi đã xác minh và trạng thái bền vững.
    # Lưu job và phát sự kiện bằng transaction/outbox phù hợp.
    job = jobs.create_authorized_export(
        actor_id=identity.id,
        resource_ids=[doc.id for doc in metadata],
        requested_action="document:export",
        resource_versions=[doc.version for doc in metadata],
    )
    return {"job_id": job.id, "status": "pending"}
```

**Giới hạn của mã minh họa:** việc kiểm tra khi tạo job chưa đủ nếu quyền, trạng thái tài liệu hoặc tập đối tượng thay đổi trước lúc thực thi. Trong production cần định nghĩa rõ policy cho job đang chờ (ví dụ kiểm tra lại quyền tại lúc chạy), xác minh tính toàn vẹn của request/scope, ngăn race condition, ràng buộc tenant và bảo vệ credential của worker. Các ngoại lệ không mong đợi cũng phải được xử lý theo hướng **không tạo tác dụng phụ trái quyền**. Nếu sản phẩm chủ ý cho phép export phần tài liệu hợp lệ, phải ghi rõ semantics và kiểm thử không bao giờ có dữ liệu bị cấm trong kết quả; mẫu trên chọn chính sách **tất cả hoặc từ chối** để dễ phân tích.

### Worker vẫn cần mediation độc lập

```python
def run_export_job(job_id, jobs, policy, repository, result_store):
    job = jobs.get_authoritative(job_id)
    if job is None or job.state != "PENDING":
        raise InvalidJob()

    # Không tin payload tùy ý hoặc cờ 'authorized' trong message.
    # Kiểm tra nguồn yêu cầu, trạng thái, scope và policy có hiệu lực.
    if not jobs.is_valid_issuer(job) or not jobs.claim_once(job_id):
        raise InvalidJob()

    for resource_id in job.resource_ids:
        doc = repository.get_metadata(resource_id)
        if doc is None or not is_allowed_now(policy, job.actor_id, doc,
                                              "document:export"):
            jobs.fail_without_artifact(job_id)
            raise PermissionChanged()

    # Pseudocode: cần kiểm soát tính nguyên tử khi tải, ghi và phát kết quả.
    artifact = build_export_with_scoped_read(job.resource_ids, repository)
    result_store.save_private(job.id, artifact)
    jobs.complete(job.id)
```

Việc gọi `claim_once` và kiểm tra lần cuối chưa tự giải quyết tất cả trường hợp song song: hệ thống thật phải dùng transaction/idempotency, trạng thái bền vững và cơ chế xử lý kết quả trung gian. Quan trọng hơn, worker cần quyền IAM nhỏ nhất cho dữ liệu và đầu ra theo nhiệm vụ; một quyền máy đọc toàn bộ kho có thể làm **phạm vi hậu quả** rất lớn khi một điểm kiểm soát bị vượt.

## 7. Kiểm thử đường đi trực tiếp

### 7.1. Kiểm thử object-level authorization

Với mỗi loại tài nguyên, tạo ít nhất hai người dùng thuộc hai tenant, một đối tượng hợp lệ và một đối tượng không thuộc quyền. Người thử dùng **đúng định danh tài nguyên không được phép**. Mục tiêu là kiểm tra guard thực sự, không phải độ khó đoán của ID.

Các thao tác cần bao phủ có thể gồm: `GET`, `HEAD`, preview, thumbnail, download, search, list, export, update, delete, share, tạo URL ký và thay ownership. Không phải mọi API có đủ các thao tác này; lập danh mục theo sản phẩm thực tế.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| A đọc tài liệu của A qua API chuẩn | Truy cập đúng nội dung trong phạm vi được cấp |
| A đọc tài liệu B bằng ID hợp lệ | Không trả nội dung, URL tải, preview hoặc metadata không được phép |
| A dùng `/preview`, `/thumbnail`, `/download` với ID B | Tất cả đường phát dữ liệu đều bị kiểm soát |
| A tìm kiếm tên tệp B | Không lộ dữ liệu/metadata ngoài phạm vi theo chính sách |
| A sửa `tenantId` hoặc `ownerId` trong payload | Server không coi trường client tự khai là bằng chứng quyền |
| A gọi API phiên bản cũ hoặc GraphQL resolver tương đương | Hành vi phân quyền không yếu hơn đường chính |
| A có quyền xem nhưng cố xóa/chia sẻ | Hành động vượt quyền bị từ chối; không có thay đổi trạng thái |

Khi kiểm thử, cần xem **nội dung response**, header cache, URL ký, trạng thái DB/storage và log/audit thích hợp. `403` không phải bằng chứng đủ nếu dịch vụ đã xuất dữ liệu trước khi báo lỗi.

### 7.2. Thử đường không đi qua giao diện hoặc gateway chính

Gửi request trực tiếp đến API qua kênh thử nghiệm được phép, gọi method GraphQL hoặc command WebSocket mà UI không hiển thị, hoặc thử endpoint nội bộ bằng danh tính không đủ quyền. Mục tiêu không phải vô hiệu hóa mạng production, mà là chứng minh điểm quyết định quyền **nằm ở ranh giới thực sự cần bảo vệ**, kể cả khi một lớp phía trước không tham gia.

Một endpoint chỉ được bảo vệ bằng “không có link trong UI” là không đạt. Nếu endpoint nội bộ có xác thực máy, hãy kiểm thử cả chứng thực máy sai và máy đúng danh tính nhưng **không được phép thao tác trên đối tượng**.

## 8. Kiểm thử đường đi gián tiếp

### 8.1. Job, queue và worker

Với luồng bất đồng bộ, hãy theo dõi đầy đủ: yêu cầu ban đầu → quyết định quyền → lưu job → phát event → worker xác minh → đọc/ghi dữ liệu → tạo artifact → phát link kết quả.

Các kịch bản quan trọng:

- **Trộn dữ liệu:** người A xuất `[tài liệu A, tài liệu B]`, trong đó B thuộc tenant khác. B không được xuất hiện trong artifact hoặc log kết quả.
- **Message giả:** producer không được phép gửi `{ "job_id": "...", "authorized": true }`. Worker không dựa vào cờ do client kiểm soát.
- **Replay:** cùng event chạy nhiều lần; job không tạo thêm thay đổi quyền hoặc bản xuất ngoài chính sách.
- **Quyền thay đổi:** user bị thu hồi quyền trước khi job chạy. Kết quả phải khớp chính sách hiệu lực đã công bố.
- **Job cũ:** yêu cầu đổi scope/phiên bản sau phê duyệt. Quyết định cũ không được áp dụng sai cho nội dung mới.
- **Quyền service account:** worker không thể đọc ngoài phạm vi được cấp hoặc thay quyền IAM chỉ để chạy một job export.

### 8.2. URL ký, capability và truy cập storage

Một hệ thống có thể chủ động thiết kế **bearer capability**: ai có URL ký hợp lệ đều có quyền thực hiện hành động được ký trong thời hạn nhất định. Đây là mô hình phân quyền riêng, không mặc nhiên là lỗi. Complete mediation ở đây nằm ở **quyền phát capability** và **xác minh chữ ký, thao tác, object, hiệu lực tại storage**. Các kiểm thử cần chứng minh:

1. Người không có quyền **không tạo được** URL cho tài liệu cấm.
2. URL chỉ cho phép thao tác/tài nguyên đã cấp; không chuyển từ `GET` sang `PUT` hoặc sang object khác nếu chữ ký/scope không cho phép.
3. URL hết hạn bị từ chối. Nếu có yêu cầu thu hồi sớm, phải có cơ chế hỗ trợ và thử đúng hành vi đó.
4. URL không bị đưa vào log, referrer, analytics hoặc kênh chia sẻ không chủ đích, vì ai giữ URL có thể dùng quyền trong phạm vi hiệu lực.
5. Object storage không có đường đọc **không ký và không có quyền** từ public Internet.

**Lưu ý:** thu hồi quyền của người đã phát URL không nhất thiết hủy ngay URL đã ký. Nếu sản phẩm hứa “thu hồi quyền tức thì”, kiến trúc phải có cơ chế trung gian kiểm tra lại, chặn capability hoặc thời hạn phù hợp; không thể chứng minh điều đó bằng kiểm thử API cấp link đơn thuần.

### 8.3. Cache/CDN, bản sao và artifact

Một tệp đã có quyền xem có thể được lưu tại cache. Nếu cache key thiếu tenant, principal hoặc điều kiện capability, request của người khác có thể nhận lại response trước đó. Với dữ liệu riêng tư, phải cấu hình chính sách cache phù hợp và thử **các chuỗi request xen kẽ**.

Ngoài nội dung gốc, cần kiểm tra bản sao: ảnh thumbnail, ZIP xuất, file tạm, log, backup, dữ liệu search index, thumbnail của tài liệu đã xóa và kết quả truy vấn được lưu. Những artifact này có thể tạo **đường đọc thứ hai** ngoài policy đang bảo vệ tài liệu chính.

## 9. Ma trận kiểm thử trực tiếp và gián tiếp

| Mã | Đường thử | Điều kiện âm | Kết quả cần kiểm tra | Lớp bằng chứng |
| --- | --- | --- | --- | --- |
| D1 | REST download | Người tenant A truy cập object B | Không trả bytes hoặc URL; không có quyền phát sinh | Response + storage |
| D2 | Preview/thumbnail | Người có token hợp lệ nhưng sai object | Không trả nội dung dẫn xuất | API + cache |
| D3 | Search/list | Người không có quyền trên metadata B | Không lộ tên/chủ sở hữu B | Response + index |
| D4 | Update/delete/share | Chỉ có quyền đọc nhưng thử ghi hoặc tạo link | Không thay đổi dữ liệu, ACL hoặc URL có hiệu lực | CSDL + storage + audit |
| D5 | GraphQL/gRPC/version cũ | Cùng hành động qua giao diện khác | Quyết định không yếu hơn API chuẩn | Resolver/method test |
| D6 | API quản trị | User thường gọi endpoint admin trực tiếp | Không thay role/IAM hay cấu hình | Backend + audit |
| I1 | Batch export | Tập gồm cả object không có quyền | Artifact không chứa object cấm; theo chính sách mẫu thì từ chối toàn yêu cầu | Queue + artifact |
| I2 | Worker execution | Job giả hoặc event phát lại | Không thực hiện hành động không có quyết định hợp lệ; không nhân tác dụng phụ | Queue + DB + storage |
| I3 | Delayed job | Quyền bị thu hồi hoặc payload đổi | Worker thực hiện đúng quy tắc hiệu lực đã công bố | IAM/policy + kết quả |
| I4 | Pre-signed URL | Người thiếu quyền cố tạo URL; URL quá hạn | Không tạo link cấm; storage từ chối link hết hạn | API + storage |
| I5 | CDN/cache | Client B đọc sau client A | Không nhận dữ liệu riêng tư được cache của A | Cache + response |
| I6 | Truy cập object trực tiếp | Không có chữ ký/credential hợp lệ | Storage từ chối | Storage/IAM |
| F1 | Policy service timeout | Request không có quyết định `ALLOW` hợp lệ | Không trả dữ liệu, không enqueue job, không phát link | API + queue + storage |
| F2 | Lỗi quét tệp | Tệp chưa được phép phát | Không xem/tải qua mọi đường | State DB + mọi đường đọc |
| F3 | Concurrent update | Owner/tenant thay đổi giữa check và sử dụng | Không truy cập vượt chính sách nhất quán đã chọn | Transaction/version + dữ liệu |

**Cách sử dụng:** gắn mỗi hàng với đường/endpoint thực tế, môi trường thử, chủ sở hữu, ngày chạy và kết quả. Nếu một đường chưa thể thử, đánh dấu **chưa xác minh**, không ghi “đã bao phủ” chỉ vì dùng chung thư viện hoặc middleware.

## 10. Kịch bản kiểm thử có thể chuyển thành automated tests

### Dạng Given–When–Then

```text
Given: Người A ở tenant A, tài liệu X thuộc tenant B.
And: A đã đăng nhập với token hợp lệ.
When: A yêu cầu GET /documents/X/preview.
Then: Không trả nội dung hay URL có hiệu lực tới X.
And: Không ghi side effect tạo cache công khai chứa X.

Given: Người A có quyền tạo export cho một số tài liệu của tenant A.
When: A gọi POST /exports với danh sách [A1, B1], B1 thuộc tenant B.
Then: Yêu cầu bị từ chối theo chính sách all-or-nothing.
And: Không có ZIP hoặc queue job được xem là đã được phép xuất B1.

Given: Một URL ký chỉ đọc object A1 có hiệu lực ngắn.
When: URL hết hạn hoặc bị thay sang object B1.
Then: Storage từ chối đọc B1 hoặc đọc sau hết hạn.

Given: Policy engine từng trả ALLOW cho A1 nhưng hiện bị timeout.
When: Người B yêu cầu tải B1 qua đường preview, export hoặc download.
Then: Không đường nào kế thừa kết quả ALLOW của A1.
And: Không có dữ liệu hoặc tác dụng phụ trái quyền.
```

### Pseudocode kiểm thử tự động

Đoạn sau minh họa cấu trúc kiểm thử API; tên fixture, phương thức và client phải thay bằng công cụ của hệ thống thật:

```python
def test_cross_tenant_mediation_on_all_read_paths(client, user_a, doc_b):
    paths = [
        f"/documents/{doc_b.id}",
        f"/documents/{doc_b.id}/preview",
        f"/documents/{doc_b.id}/download",
    ]
    for path in paths:
        response = client.get(path, auth=user_a)
        assert response.status_code in {403, 404}
        assert not response_contains_document(response, doc_b)
        assert not response_has_valid_download_capability(response)


def test_export_rejects_mixed_tenant_data(client, user_a, doc_a, doc_b, jobs):
    response = client.post(
        "/exports",
        auth=user_a,
        json={"document_ids": [doc_a.id, doc_b.id]},
    )
    assert response.status_code in {403, 404}
    assert not jobs.has_authorized_export_for(user_a, doc_b.id)


def test_policy_timeout_never_creates_capability(
    client, user_a, doc_a, policy_fake, storage_fake
):
    policy_fake.raise_timeout()
    response = client.post(
        f"/documents/{doc_a.id}/share", auth=user_a, json={"ttl": 300}
    )
    assert response.status_code in {503, 504}
    assert not response_has_valid_download_capability(response)
    assert not storage_fake.was_public_access_granted(doc_a.id)
```

HTTP `403` hoặc `404` là lựa chọn theo hợp đồng của API (có thể tránh làm lộ sự tồn tại tài nguyên). Với lỗi dependency, HTTP `503`/`504` là ví dụ tùy tầng phát hiện; **mã lỗi không phải nguồn chân lý của quyết định quyền**. Kiểm tra side effect và nội dung thực tế mới quyết định test thành công.

## 11. Kiểm thử lỗi, thu hồi và tranh chấp trạng thái

Complete mediation khó nhất ở các thời điểm mà **điều kiện quyền thay đổi** trong lúc tác vụ đang chạy. Một quyết định `ALLOW` ở thời điểm T1 có thể không còn phù hợp ở T2 nếu người dùng bị thu hồi quyền, tài liệu chuyển tenant hoặc policy được thay thế.

### Các tình huống cần quy định trước khi viết test

| Tình huống | Câu hỏi chính sách | Lựa chọn thiết kế cần kiểm chứng |
| --- | --- | --- |
| User bị thu hồi quyền khi export đang chờ | Job đã được phê duyệt có còn được chạy không? | Re-evaluate khi chạy hoặc dùng authorization grant có thời hạn/scope rõ theo chính sách |
| Tài liệu đổi owner/tenant giữa check và đọc | Metadata phiên bản nào có hiệu lực? | Kiểm tra phiên bản/transaction hoặc thiết kế giảm TOCTOU |
| Policy service timeout | Có thể tiếp tục tác vụ nhạy cảm không? | Không cấp quyền mới nếu không có bằng chứng `ALLOW` hợp lệ |
| Cache ALLOW quá hạn | Có được dùng cache cũ? | TTL, invalidation và yêu cầu thu hồi theo độ nhạy |
| Link chia sẻ còn hiệu lực nhưng role người phát bị thu hồi | Capability đã cấp có bị hủy không? | Chính sách thu hồi/expiry được mô tả và test thực tế |
| Client retry sau timeout ghi | Tác vụ đã thực hiện chưa? | Idempotency key, trạng thái bền vững và đối soát thay vì tạo tác dụng phụ trùng |

Không có một lựa chọn thu hồi duy nhất đúng cho mọi sản phẩm. Tuy nhiên, **phải có chính sách tường minh**, không để hành vi xảy ra ngẫu nhiên vì cache, thông điệp trễ hoặc quyền máy quá rộng. Đối với dữ liệu cực kỳ nhạy cảm, việc kiểm tra lại gần thời điểm sử dụng và giới hạn cửa sổ quyền có thể quan trọng hơn tối ưu độ trễ.

### Nhận diện TOCTOU

Mẫu lỗi phổ biến: API đọc metadata, xác minh A được xem tài liệu X, rồi một giao dịch khác chuyển X sang tenant B trước khi API lấy bytes. Kiểm tra quyền và sử dụng dữ liệu đã diễn ra trên **hai trạng thái khác nhau**. Có thể cần đọc trong transaction với mức nhất quán phù hợp, bind quyết định với resource version hoặc có một capability chỉ dùng cho version/scope cụ thể. Đây là yêu cầu thiết kế theo độ nhạy và khả năng nền tảng, không phải chỉ thêm một lệnh `if`.

## 12. Đo coverage và ghi bằng chứng có thể xem lại

Để quản lý tiến độ kiểm thử, nhóm có thể theo dõi ma trận **đường truy cập × hành động × vai trò/tenant × chế độ lỗi**. Một độ đo có thể dùng là:

\[
\text{Coverage đã xác minh} = \frac{\text{Số trường hợp ưu tiên có kiểm thử/bằng chứng còn hiệu lực}}{\text{Tổng số trường hợp ưu tiên được liệt kê}} \times 100\%
\]

Ví dụ danh mục có 24 tổ hợp kiểm thử, 18 tổ hợp có kết quả âm hợp lệ và đã đối chiếu side effect thì coverage **theo danh mục này** là 75%. Con số không phải xác suất chặn được 75% cuộc tấn công. Một đường tải công khai chưa kiểm tra dù chỉ là 1/24 vẫn có thể khiến rủi ro cao hơn hàng chục case nhỏ đã pass.

### Bảng theo dõi bằng chứng

| Trường | Ý nghĩa |
| --- | --- |
| `path_id` | Định danh đường truy cập cần kiểm tra, ví dụ `I4-presigned-download` |
| `asset/action` | Tài nguyên và hành động bị bảo vệ |
| `principal/context` | Vai trò, tenant và điều kiện kiểm thử |
| `enforcement_point` | API, resolver, worker, storage IAM/capability, cache... |
| `expected_denial` | Điều kiện khi phải từ chối và side effect không được xảy ra |
| `evidence` | Kết quả test, trạng thái artifact/DB/IAM, phiên bản build và chính sách |
| `owner` | Nhóm chịu trách nhiệm đường truy cập và khắc phục |
| `gap/residual_risk` | Đường thiếu guard, hành vi chưa test và rủi ro chưa giải quyết |

Phải cập nhật danh mục sau khi thêm endpoint, thay đổi scope IAM, phát sinh URL mới, thêm tác vụ nền, nâng cấp CDN, thay workflow phê duyệt hoặc mở tính năng chia sẻ. Một báo cáo coverage cũ không chứng minh thiết kế mới vẫn giữ mediation đầy đủ.

## 13. Bài thực hành: phát hiện đường vòng trong hệ thống tài liệu

**Bối cảnh:** Ứng dụng có ba đường đọc: `GET /documents/{id}` kiểm tra quyền theo tenant; `GET /preview/{id}` trả bản preview từ CDN; `POST /exports` tạo job ZIP cho danh sách ID. Worker export dùng service account đọc toàn bộ storage. API còn có `POST /documents/{id}/signed-url` phát link trong 24 giờ. Nhóm phát triển khẳng định: “Vì người dùng phải đăng nhập trước khi vào ứng dụng, mọi đường đã an toàn”.

### Yêu cầu

1. **Vẽ sơ đồ đường trực tiếp và gián tiếp** đến bytes tài liệu, gồm API, CDN, URL ký, queue và worker. Đánh dấu ít nhất bốn điểm vượt ranh giới tin cậy.
2. **Chỉ ra ít nhất năm khoảng trống có thể xảy ra** dù endpoint `GET /documents/{id}` đã đúng; phân biệt giả thuyết cần kiểm thử và lỗi đã có bằng chứng.
3. **Thiết kế ma trận kiểm thử** cho người A thuộc tenant A, tài liệu B thuộc tenant B, người xem chỉ có quyền preview, người bị thu hồi quyền và job export chứa dữ liệu lẫn tenant.
4. **Đề xuất điểm thực thi quyền** và giới hạn của mỗi đường: ai được phát URL ký; cache tách biệt ra sao; worker xác minh job và phạm vi thế nào; IAM máy phải giới hạn gì.
5. **Viết tối thiểu sáu bài kiểm thử âm**. Phải có kiểm thử policy timeout khi phát URL, job chứa B, cache sau khi B truy cập, URL hết hạn, message worker giả và quyền bị thu hồi khi job chờ.
6. **Lập danh mục bằng chứng và hành động khắc phục** gồm owner, tiêu chí pass, giới hạn còn lại và tình huống phải review lại.

### Gợi ý lời giải

- **Preview từ CDN:** cần kiểm tra cache có trả nội dung riêng tư cho người không có quyền hay không; guard ở API tải chính không chứng minh CDN an toàn.
- **Export:** cần kiểm tra quyền trên từng object, không chỉ quyền tạo job. Worker không tin cờ `authorized=true` từ event và phải hạn chế service account; cần quyết định về đánh giá lại quyền khi job thực thi.
- **URL ký:** chỉ cấp cho người có quyền tương ứng, giới hạn đúng object/method/TTL. Phải xác minh storage từ chối URL hết hạn và không cho truy cập public không cần chữ ký. Nếu nghiệp vụ cần thu hồi tức thời, link 24 giờ chỉ là một yếu tố không đủ.
- **Cache/replica:** dữ liệu không được dùng chung qua sai principal/tenant; kết quả quyền cũ phải chịu TTL/invalidation theo chính sách.
- **Lỗi phụ thuộc:** timeout khi đánh giá quyền không được phát URL, nội dung hoặc tạo job đã được coi là hợp lệ.
- **Bằng chứng:** ngoài response HTTP phải đối chiếu ZIP, object storage, cache, queue, quyền IAM và audit; đường nào chưa có bằng chứng ghi `UNKNOWN`.

Một phương án sửa cụ thể có thể là áp dụng cùng hàm đánh giá quyền cấp đối tượng ở các controller, nhưng **không dừng ở tái sử dụng thư viện**. Với CDN, URL ký và worker cần guard tại nơi dữ liệu thực sự được phát/đọc và cơ chế scope/expiry đáng tin vì các luồng đó có thể không đi qua controller.

## 14. Checklist complete mediation trước triển khai

- [ ] Đã kiểm kê **mọi đường đến tài sản**, gồm API trực tiếp, preview, search, list, export, URL ký, CDN/cache, GraphQL/gRPC, worker, admin và các bản sao nếu có.
- [ ] Mỗi đường ghi rõ chủ thể, hành động, tài nguyên, ngữ cảnh, ranh giới tin cậy và điểm enforcement.
- [ ] Người dùng có token hợp lệ nhưng sai tenant/sai tài nguyên vẫn bị từ chối ở mọi đường đọc, ghi, xóa và chia sẻ tương ứng.
- [ ] Không dùng ID khó đoán, tên endpoint bí mật, UI ẩn hoặc giả định “internal” để thay phân quyền.
- [ ] Đường batch/export kiểm tra quyền trên **mọi đối tượng cần dùng**, không chỉ kiểm tra quyền gọi chức năng.
- [ ] Job/queue/worker kiểm tra nguồn, scope, trạng thái và hiệu lực theo chính sách; message giả hoặc replay không tạo đặc quyền.
- [ ] URL ký/capability chỉ được phát sau kiểm tra quyền, có scope/action/expiry và chính sách thu hồi rõ; storage từ chối đường đọc không hợp lệ.
- [ ] Cache/CDN/thumbnail/bản xuất không trở thành đường công khai ngoài chính sách; thử request xen kẽ nhiều người/tenant.
- [ ] Mọi nhánh `DENY`, thiếu rule, timeout hoặc kết quả không xác định đều **không cấp quyền và không phát dữ liệu**.
- [ ] Đã xem TOCTOU, quyền bị thu hồi, đổi owner/tenant, state cũ và job chạy muộn; có semantics nhất quán để kiểm thử.
- [ ] Quyền IAM của API, worker, storage và quản trị được giới hạn để giảm hậu quả nếu một guard bị vượt.
- [ ] Kiểm thử âm kiểm tra **nội dung, URL, CSDL, queue, storage, cache và IAM** khi thích hợp, không chỉ mã HTTP.
- [ ] Các đường chưa kiểm thử được ghi `UNKNOWN`; hành động khắc phục có owner và tiêu chí xác minh cụ thể.
- [ ] Review được lặp lại khi thêm endpoint, transport, dữ liệu dẫn xuất, job hoặc thay đổi chính sách phân quyền.

## Kết luận

**Kiểm thử đường đi trực tiếp và gián tiếp** là cách chứng minh nguyên tắc **complete mediation** được thực thi ngoài sơ đồ kiến trúc: biết đúng ID và endpoint, đi qua một API khác, gọi job nền hoặc nhận URL ký không được phép tạo quyền ngoài phạm vi đã cấp. Để bảo vệ hệ thống, cần bắt đầu từ tài sản, liệt kê mọi đường truy cập, đặt guard tại đúng ranh giới, xử lý lỗi theo hướng an toàn, giới hạn quyền máy và kiểm chứng cả tác dụng phụ. Kết hợp complete mediation với **least privilege, secure defaults, defense in depth và threat modeling** giúp giảm đường đi vòng không được bảo vệ trước khi triển khai và sau mỗi thay đổi kiến trúc.
