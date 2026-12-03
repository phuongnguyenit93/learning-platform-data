# Kiểm tra quyền ở mọi lần truy cập

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **complete mediation** (kiểm tra quyền đầy đủ) và lý do mọi thao tác truy cập có ý nghĩa bảo mật phải đi qua một cơ chế ra quyết định được tin cậy.
2. Phân biệt **xác thực** (authentication), **phân quyền** (authorization), kiểm tra ở gateway, kiểm tra trên **từng tài nguyên** và thực thi quyền tại lớp dữ liệu.
3. Nhận diện lỗi **BOLA/IDOR**, kiểm tra quyền một lần rồi tái sử dụng vô hạn, đường gọi nội bộ đi vòng, cache quyết định quá hạn và lỗi **TOCTOU**.
4. Thiết kế luồng kiểm tra quyền cho API đồng bộ, truy vấn danh sách, thay đổi dữ liệu, worker bất đồng bộ, tệp xuất và liên kết tải.
5. Viết các ca kiểm thử nhằm chứng minh **mọi đường truy cập** đều tôn trọng danh tính, hành động, tài nguyên, ngữ cảnh, thời hạn và thay đổi quyền.
6. Đánh giá đánh đổi về độ trễ, khả năng sẵn sàng và mức kiểm tra cần thiết trước khi triển khai kiến trúc.

## 1. Complete mediation là gì?

**Complete mediation** là nguyên tắc thiết kế an toàn yêu cầu **mỗi lần một chủ thể truy cập tài nguyên hoặc thực hiện hành động được bảo vệ, quyền truy cập đó phải được kiểm tra bằng một cơ chế có thẩm quyền**. Không nên coi việc người dùng đã được phép ở bước trước, đã đăng nhập hoặc đến từ mạng nội bộ là bảo đảm cho mọi thao tác tiếp theo.

Hãy xem một ứng dụng quản lý hóa đơn:

- Người dùng **An** thuộc công ty A và được phép đọc hóa đơn `inv-101`.
- Người dùng **Bình** cũng thuộc công ty A nhưng chỉ được phép đọc các hóa đơn do nhóm của mình quản lý.
- Công ty B có hóa đơn `inv-202` lưu chung cơ sở dữ liệu.

Nếu API kiểm tra rằng An đã đăng nhập rồi cho phép gọi `GET /invoices/{id}` với bất kỳ ID nào, nó đã **xác thực** người dùng nhưng **chưa thực hiện complete mediation về quyền trên hóa đơn cụ thể**. An có thể thay ID và nhận dữ liệu của Bình hoặc công ty B.

Thứ cần kiểm tra tại điểm truy cập là ít nhất:

> **Chủ thể nào** đang yêu cầu **hành động gì** trên **tài nguyên nào**, trong **phạm vi và ngữ cảnh nào**, và **quyết định có còn hợp lệ tại thời điểm sử dụng không**?

Một mô hình khái quát:

```text
ALLOW = Policy(subject, action, resource, context) == PERMIT
```

Ở đây `subject` là danh tính đã được xác minh; `resource` là đối tượng cụ thể hoặc tập đối tượng; `action` là thao tác như `read`, `export`, `approve`, `delete`; `context` có thể gồm tenant, trạng thái tài nguyên, thời hạn, quan hệ sở hữu, độ mạnh phiên và chính sách đang có hiệu lực.

**Quy tắc nền tảng:** nếu không có bằng chứng đủ để đưa ra quyết định `PERMIT` hợp lệ thì **không thực hiện hành động được bảo vệ**. Thiếu thông tin, lỗi hệ thống phân quyền và `DENY` có thể cần phản hồi khác nhau, nhưng đều không được trở thành `ALLOW`.

## 2. Không đồng nghĩa với “gọi dịch vụ phân quyền ở mọi dòng code”

Cụm từ “mọi lần truy cập” phải được hiểu theo **ranh giới bảo mật**, không phải cứ đọc một biến trong bộ nhớ là phải gọi một policy server từ xa. Điều quan trọng là **không có đường thực thi nào tạo ra quyền hoặc dữ liệu nhạy cảm mà bỏ qua kiểm soát thích hợp**.

Ví dụ:

- API có thể kiểm tra quyền ngay trước mỗi yêu cầu đọc hoặc sửa đối tượng.
- Database Row-Level Security (RLS) có thể thực thi chính sách trên các hàng dữ liệu ở tầng truy vấn, miễn là ngữ cảnh và vai trò được cấp đúng.
- Một capability/token được phát hành sau khi đã kiểm tra quyền có thể được phía nhận **xác minh trên mỗi lần sử dụng** theo phạm vi, chữ ký và thời hạn đã được thiết kế.
- Hệ thống có thể dùng cache quyết định quyền nếu cache được ràng buộc chặt với chủ thể, hành động, tài nguyên và ngữ cảnh, đồng thời có chính sách độ mới/thu hồi phù hợp.

Một quyền được kiểm tra lúc **đăng nhập** không tự động chứng minh quyền đọc tất cả tài nguyên về sau. Ngược lại, việc gọi policy server lại mỗi mili-giây không mang lại giá trị nếu server luôn trả `allow` theo một vai trò quá rộng.

### Phân biệt các khái niệm liên quan

| Kiểm soát | Câu hỏi nó trả lời | Điều nó **không** tự bảo đảm |
|---|---|---|
| **Authentication** | Đây là danh tính nào? Phiên/token có hợp lệ không? | Danh tính đó có quyền trên hóa đơn cụ thể không? |
| **Authorization** | Danh tính này có quyền thực hiện hành động trên tài nguyên này không? | Quyết định có được thực thi ở mọi đường truy cập không? |
| **Complete mediation** | Mọi thao tác được bảo vệ có thực sự chịu kiểm tra quyền phù hợp không? | Chính sách quyền tự động đúng nếu mô hình nghiệp vụ sai. |
| **Least privilege** | Mỗi chủ thể được cấp tối thiểu quyền nào? | Hệ thống có chắc thực thi quyền đó tại mọi điểm vào không? |
| **Defense in depth** | Nếu một lớp bị lỗi, lớp khác còn ngăn được phần nào? | Có thể bỏ qua kiểm tra quyền tại API chỉ vì DB có RLS không? |
| **Fail secure** | Khi không kiểm tra được quyền, hệ thống phản ứng ra sao? | Mọi hành động đều được kiểm tra nếu kiến trúc có đường vòng. |

Complete mediation và đặc quyền tối thiểu là **bổ sung nhau**: chính sách đúng mà bị bỏ qua ở một endpoint vẫn gây lộ dữ liệu; cơ chế kiểm tra đầy đủ nhưng mọi tài khoản đều có quyền admin vẫn không đạt mục tiêu an toàn.

## 3. Điểm tham chiếu và ranh giới tin cậy

Trong mô hình bảo mật, **reference monitor** là cơ chế trung gian thực thi các quy tắc truy cập tài nguyên. Một reference monitor tốt cần: có đường kiểm tra **không thể bị đi vòng** (*complete mediation*), chống bị sửa trái phép (*tamper resistance*) và đủ rõ/đơn giản để kiểm tra tính đúng đắn.

Các ứng dụng hiện đại có nhiều điểm thực thi chính sách: middleware, service layer, database policy, object storage, IAM, API gateway. Không cần chỉ có **một** server kiểm tra quyền, nhưng cần xác định nơi nào thực sự bảo vệ mỗi thao tác.

```mermaid
flowchart LR
    C["Trình duyệt / client không tin cậy"] --> G["Gateway: xác thực đầu vào"]
    G --> A["Invoice API: quyền hành động + tài nguyên"]
    A --> D[("Database: tenant isolation / quyền DB")]
    A --> Q[("Queue: job có phạm vi được xác minh")]
    Q --> W["Worker: kiểm tra job và danh tính"]
    W --> S[("Object storage: kiểm soát đọc tệp")]
    P["Policy / identity provider"] -. "Quyết định có thẩm quyền" .-> A
    P -. "Danh tính và quyền workload" .-> W
```

Những ranh giới cần xét:

1. **Client → Gateway:** client có thể sửa ID, method, payload, token và header. Không được coi tham số `tenantId` do client gửi là bằng chứng quyền.
2. **Gateway → API:** request đi qua gateway có thể đã xác thực nhưng vẫn phải kiểm tra quyền theo hành động và tài nguyên. Nếu backend có thể được gọi trực tiếp, cơ chế tin cậy giữa gateway và backend phải rõ ràng.
3. **API → Database:** một tài khoản DB của ứng dụng có thể có quyền truy vấn rộng hơn người dùng cuối; API phải giới hạn ngữ cảnh truy vấn, có thể bổ sung RLS để giảm thiệt hại.
4. **API → Queue → Worker:** message được nhận sau vài phút không có nghĩa người dùng vẫn còn quyền; worker cần tuân thủ chính sách ủy quyền theo thời điểm đã định.
5. **Worker → Storage:** tệp xuất đã tạo là bản sao dữ liệu. Biết object key hoặc job ID không nên tự mang quyền đọc nếu mô hình truy cập đòi kiểm tra danh tính.

**Tin cậy theo đường đi không phải tin cậy theo quyền.** “Yêu cầu đến từ service nội bộ” không chứng minh service đó được phép truy cập mọi hóa đơn của mọi tenant.

## 4. Các đường đi thường bỏ qua kiểm tra quyền

| Đường truy cập | Giả định sai thường gặp | Kiểm tra cần có |
|---|---|---|
| `GET /invoices/{id}` | “Đã đăng nhập nên xem được bất cứ ID nào.” | Quyền đọc **hóa đơn cụ thể** và đúng tenant. |
| `GET /invoices?tenant=...` | “Tenant filter do UI gửi nên đáng tin.” | Suy ra tenant từ danh tính đáng tin; truy vấn chỉ dữ liệu được phép. |
| `POST /invoices/{id}/approve` | “Có role `approver` là duyệt mọi yêu cầu.” | Quyền duyệt trên tài nguyên, trạng thái, giới hạn và SoD. |
| `PATCH /users/{id}` | “Có thể chỉnh hồ sơ của chính mình nên chỉnh được mọi field.” | Kiểm tra quyền **từng thuộc tính nhạy cảm**, chống mass assignment. |
| `POST /exports` | “Đã kiểm tra quyền ở UI tạo job.” | Kiểm tra ở API trước enqueue; bảo đảm worker chỉ xử lý phạm vi được ủy quyền. |
| `GET /downloads/{objectKey}` | “Tên file khó đoán nên không cần kiểm tra.” | Kiểm tra quyền đọc hoặc xác minh capability ký có phạm vi/thời hạn rõ. |
| WebSocket / streaming | “Đã xác thực lúc kết nối là đủ mãi mãi.” | Quyền mở kênh, subscribe chủ đề, dữ liệu mỗi luồng và xử lý thay đổi quyền. |
| GraphQL / RPC | “Gateway đã xác thực một lần.” | Quyền với từng field/mutation hoặc resolver/tài nguyên tương ứng. |
| Cron / worker nền | “Job chạy với service account nên được làm mọi thứ.” | Danh tính workload, quyền tác vụ, tenant và chính sách nghiệp vụ. |
| Admin hoặc debug endpoint | “Chỉ dùng nội bộ nên không cần policy.” | Quyền quản trị, giới hạn mạng và audit; tắt nếu không dùng. |

**BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference) là lỗi điển hình: người gọi chỉ cần đổi mã đối tượng để truy cập dữ liệu ngoài quyền. Nó không được giải quyết bằng cách dùng UUID thay ID số; UUID làm khó đoán hơn nhưng **không thay kiểm tra quyền**.

### Cả phép đọc “nhỏ” cũng là một lần truy cập

Không chỉ nội dung tài liệu mà **metadata, số lượng kết quả, trạng thái xử lý, chủ sở hữu, lịch sử, bản xem trước và thông báo lỗi** cũng có thể tiết lộ thông tin. Endpoint chỉ trả `exists=true` có thể giúp dò một mã hóa đơn hoặc hồ sơ người dùng. Cần xem mức độ nhạy cảm và chính sách trả thông tin khi người gọi không có quyền.

Tương tự, `HEAD`, `OPTIONS`, export, batch API và các đường đọc qua cache/search index cần được đánh giá theo khả năng tiết lộ thực tế; không giả định mọi method tự động tương đương.

## 5. Chu trình kiểm tra quyền cho một request

Một luồng xử lý có thể mô tả như sau:

```mermaid
flowchart TD
    R["Nhận yêu cầu"] --> I{"Xác minh danh tính và nguồn ngữ cảnh?"}
    I -- "Không" --> X["Không thực hiện tác động"]
    I -- "Có" --> O["Xác định tài nguyên, hành động, tenant và trạng thái"]
    O --> P{"Quyết định chính sách hợp lệ?"}
    P -- "DENY" --> X
    P -- "UNKNOWN / UNAVAILABLE" --> X
    P -- "PERMIT" --> C["Thực thi thao tác trong phạm vi và thời hạn được phép"]
    C --> A["Kiểm tra hậu điều kiện, audit và phản hồi an toàn"]
```

### 5.1. Xác định danh tính từ nguồn đáng tin

Danh tính người dùng hoặc workload phải được suy ra từ một phiên/token/credential đã xác minh. Không lấy `X-User-Id` hay `X-Tenant-Id` do client tự gửi rồi coi là người gọi. Nếu gateway chuyển tiếp thông tin đã xác thực, backend cần có **ranh giới tin cậy và cơ chế xác thực giữa dịch vụ** đủ mạnh để tránh client giả mạo header.

### 5.2. Xác định đúng hành động và tài nguyên

`GET /invoices/123` yêu cầu quyền đọc đối tượng 123, không phải quyền đọc **một hóa đơn bất kỳ**. Với thao tác sửa, xác định cả thuộc tính nào được thay đổi; với bulk export, phạm vi là **tập dữ liệu** chứ không chỉ job.

### 5.3. Áp dụng chính sách có thẩm quyền

Quyết định có thể kết hợp:

- **RBAC:** vai trò như `billing_reader`, `billing_approver`.
- **ABAC:** thuộc tính về tenant, vùng dữ liệu, phân loại nhạy cảm, thời gian, trạng thái.
- **ReBAC:** quan hệ như “người sở hữu”, “thành viên nhóm được chia sẻ”.
- **SoD:** người tạo không được tự duyệt giao dịch rủi ro.

Chính sách nào cũng phải được thực thi **ở phía server/tầng dữ liệu đáng tin cậy**, không chỉ ẩn nút trên UI.

### 5.4. Thực thi rồi mới trả kết quả

Không trả dữ liệu, không enqueue job và không gửi tín hiệu thay đổi trạng thái **trước khi** quyết định `PERMIT` cần thiết đã được xác lập. Nếu trạng thái tài nguyên có thể đổi trong lúc xử lý, cần các biện pháp nguyên tử/kiểm tra lại được thảo luận ở phần TOCTOU.

## 6. Ví dụ Python: phân quyền theo đối tượng và tenant

Mô hình sau dùng Python chuẩn để tập trung vào **điểm ra quyết định quyền**. Tầng repository chỉ trả đối tượng trong tenant đã xác minh; dịch vụ vẫn kiểm tra quyền của chủ thể trên hóa đơn cụ thể. Tất cả tham số danh tính được giả định lấy từ cơ chế xác thực server, **không phải dữ liệu client tự khai**.

```python
from dataclasses import dataclass
from typing import Protocol


class NotAuthenticated(Exception):
    pass


class NotFoundOrForbidden(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str
    amount: int


class InvoiceRepository(Protocol):
    def find_for_tenant(
        self, invoice_id: str, tenant_id: str
    ) -> Invoice | None: ...

    def list_for_owner(
        self, tenant_id: str, owner_id: str
    ) -> list[Invoice]: ...


def require_reader(principal: Principal) -> None:
    if not principal.authenticated or not principal.user_id:
        raise NotAuthenticated()
    if not principal.tenant_id or "invoice:read" not in principal.permissions:
        raise NotFoundOrForbidden()


def read_invoice(
    principal: Principal,
    invoice_id: str,
    repository: InvoiceRepository,
) -> Invoice:
    require_reader(principal)
    invoice = repository.find_for_tenant(
        invoice_id, principal.tenant_id
    )
    if invoice is None or invoice.owner_id != principal.user_id:
        # Ví dụ chính sách: người dùng chỉ đọc hóa đơn mình sở hữu.
        # Không xác nhận sự tồn tại của hóa đơn ngoài quyền.
        raise NotFoundOrForbidden()
    return invoice


def list_invoices(
    principal: Principal, repository: InvoiceRepository
) -> list[Invoice]:
    require_reader(principal)
    # Lọc theo tenant và chủ sở hữu TRƯỚC khi trả dữ liệu.
    return repository.list_for_owner(
        principal.tenant_id, principal.user_id
    )
```

Các kiểm tra thiết yếu:

1. Quyền `invoice:read` được kiểm tra cho cả **đọc một hóa đơn** và **đọc danh sách**.
2. `tenant_id` dùng cho truy vấn lấy từ `Principal` đã xác minh, không lấy từ query string.
3. API đọc một đối tượng tiếp tục kiểm tra chủ sở hữu; một hóa đơn **cùng tenant nhưng khác người sở hữu** không được tự động cho phép.
4. Danh sách phải được lọc **ở truy vấn/repository**, không lấy toàn bộ bảng rồi chỉ ẩn kết quả trong giao diện.
5. Một tài nguyên ngoài quyền được phản hồi qua lỗi chung `NotFoundOrForbidden` trong ví dụ, tránh xác nhận có hay không tồn tại ID. Ánh xạ sang HTTP `404` hay `403` phải nhất quán với hợp đồng API.

Mô hình này chỉ đúng với chính sách giả định “chỉ chủ sở hữu được đọc”. Trong sản phẩm thật, phải mô hình cả quan hệ chia sẻ, vai trò kế toán, quyền theo phòng ban và trạng thái tài nguyên nếu nghiệp vụ yêu cầu. **Không nên đồng nhất owner check với toàn bộ authorization**.

### Test âm với dữ liệu nhiều tenant

```python
class FakeRepository:
    def __init__(self, invoices: list[Invoice]):
        self.invoices = invoices

    def find_for_tenant(
        self, invoice_id: str, tenant_id: str
    ) -> Invoice | None:
        return next(
            (item for item in self.invoices
             if item.invoice_id == invoice_id
             and item.tenant_id == tenant_id),
            None,
        )

    def list_for_owner(
        self, tenant_id: str, owner_id: str
    ) -> list[Invoice]:
        return [
            item for item in self.invoices
            if item.tenant_id == tenant_id and item.owner_id == owner_id
        ]


repo = FakeRepository([
    Invoice("inv-a1", "tenant-a", "alice", 100),
    Invoice("inv-a2", "tenant-a", "bob", 200),
    Invoice("inv-b1", "tenant-b", "alice", 300),
])
alice = Principal(
    "alice", "tenant-a", True, frozenset({"invoice:read"})
)

assert read_invoice(alice, "inv-a1", repo).amount == 100
assert [item.invoice_id for item in list_invoices(alice, repo)] == ["inv-a1"]

for forbidden_id in ("inv-a2", "inv-b1"):
    try:
        read_invoice(alice, forbidden_id, repo)
        assert False, "Must not return an invoice outside the user's scope"
    except NotFoundOrForbidden:
        pass
```

Ví dụ sử dụng dữ liệu giả, không xác minh transaction, RLS hoặc chính sách thực tế của DB. Bộ kiểm thử tích hợp vẫn phải dùng quyền truy cập tương đương production để chứng minh không có đường query khác bỏ qua các điều kiện này.

## 7. Kiểm tra quyền ở tầng dữ liệu và phòng vệ chiều sâu

Tầng API có thể viết đúng nhưng một endpoint mới hoặc worker khác lại quên bộ lọc tenant. Với PostgreSQL, **Row-Level Security (RLS)** có thể đóng vai trò lớp kiểm soát bổ sung khi được cấu hình phù hợp.

Một thiết kế có thể quy định:

- Ứng dụng kiểm tra quyền **theo hành động và tài nguyên** trước khi truy vấn.
- Vai trò DB của ứng dụng không có quyền superuser/`BYPASSRLS`.
- Chính sách DB giới hạn các hàng theo tenant đã được server xác minh.
- Kết nối được dùng lại phải thiết lập và xóa ngữ cảnh tenant đúng phạm vi transaction để tránh rò rỉ giữa các yêu cầu.
- Các worker và báo cáo nền cũng phải dùng vai trò DB có phạm vi được kiểm soát.

Ví dụ *minh họa khái niệm*, không phải script migration hoàn chỉnh:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_read
ON invoices
FOR SELECT
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

Để mô hình trên có hiệu lực thực tế, `tenant_id` của bảng cần phù hợp kiểu `uuid`; vai trò thực thi cần chịu RLS, có quyền SQL cần thiết và cơ chế cấp ngữ cảnh `app.tenant_id` phải **không cho người gọi tùy ý chọn tenant**. PostgreSQL custom setting không tự xác thực nguồn gốc giá trị, nên nếu một truy vấn do người dùng kiểm soát có thể thay setting, ranh giới tenant sẽ mất tác dụng. Với tác nhân có quyền owner/bypass hoặc các policy khác, kết quả cũng có thể khác. Cần review toàn bộ môi trường DB và kiểm thử bằng **vai trò ứng dụng thật**.

Đặc biệt, **RLS theo tenant không thay thế quyền sở hữu hoặc quyền theo phòng ban**. Người dùng trong cùng tenant có thể vẫn không được phép đọc mọi hóa đơn. Ngược lại, việc ứng dụng kiểm tra owner không cho phép bỏ giới hạn DB nếu muốn tăng khả năng phòng vệ khi ứng dụng bị lỗi.

## 8. TOCTOU: được phép lúc kiểm tra chưa chắc còn được phép lúc dùng

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi điều kiện được kiểm tra rồi thay đổi trước lúc thao tác xảy ra.

Ví dụ:

1. API kiểm tra hóa đơn `inv-9` đang ở trạng thái `DRAFT` và An có quyền sửa.
2. Trong khi API chuẩn bị cập nhật, một giao dịch khác chuyển hóa đơn sang `APPROVED` hoặc thu hồi quyền sửa.
3. API vẫn ghi dữ liệu dựa trên kết quả kiểm tra cũ.

Một giải pháp là **gắn điều kiện bảo mật và nghiệp vụ vào chính thao tác thay đổi** trong một transaction/đơn vị nguyên tử có ngữ nghĩa rõ ràng, rồi kiểm tra số bản ghi thực sự được sửa.

Ví dụ SQL minh họa:

```sql
UPDATE invoices
SET description = :new_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_user_id
  AND status = 'DRAFT'
  AND version = :expected_version
RETURNING invoice_id, version;
```

Với truy vấn này, chỉ khi tất cả điều kiện còn đúng tại lúc cập nhật, bản ghi mới được thay đổi. `:trusted_tenant_id` và `:trusted_user_id` phải do server xác minh; tất cả tham số được bind an toàn chứ không nối chuỗi SQL.

Đây **không phải** toàn bộ chính sách: API vẫn cần kiểm tra quyền `invoice:update`, các trường được phép sửa, trạng thái của người dùng và ràng buộc bổ sung. Nếu quyền có thể bị thu hồi ở nguồn chính sách khác độc lập với DB, cần xác định bảo đảm thời điểm thu hồi và cơ chế phối hợp; một câu `UPDATE` không thể tự làm cho hai nguồn dữ liệu phân tán trở thành transaction nguyên tử.

### Các kiểu TOCTOU khác cần kiểm thử

| Tình huống | Khoảng cách kiểm tra–sử dụng | Kiểm soát cần cân nhắc |
|---|---|---|
| Phê duyệt yêu cầu | Đã kiểm tra maker/checker nhưng payload bị thay sau duyệt | Gắn phê duyệt với version/hash của nội dung, kiểm tra lại trước thực thi. |
| Tác vụ export | Người dùng được quyền khi enqueue, mất quyền trước khi worker chạy | Chính sách quyền theo thời điểm thực thi và tải; ủy quyền ngắn hạn có phạm vi nếu thích hợp. |
| File tải xuống | Link cấp khi người dùng có quyền, quyền bị thu hồi sau đó | TTL ngắn, proxy kiểm tra lại hoặc phương án thu hồi capability theo chính sách. |
| Update đồng thời | Hai request cùng thấy trạng thái `DRAFT` | Conditional update, version check, transaction và idempotency. |
| Bộ nhớ đệm | Quyền đã thay đổi nhưng cache vẫn `ALLOW` | TTL, key đủ ngữ cảnh, invalidation và fail closed khi bằng chứng không đủ. |

## 9. Cache quyết định và tính khả dụng của hệ thống phân quyền

Kiểm tra quyền ở mọi lần truy cập **không buộc mọi request gửi qua mạng tới một policy service**, nhưng cơ chế cache phải đáp ứng yêu cầu về phạm vi và độ mới.

### 9.1. Khi nào cache quyết định có thể dùng?

Một cache `ALLOW` cần gắn tối thiểu với:

- Danh tính thật của **chủ thể**, và phiên/credential nếu điều đó ảnh hưởng đến quyền.
- **Tenant** hoặc miền bảo mật.
- **Hành động** cụ thể, ví dụ `invoice:read` khác `invoice:export`.
- **Tài nguyên** hoặc tập tài nguyên và các thuộc tính quyết định quyền.
- **Phiên bản chính sách / trạng thái quyền** và giới hạn thời gian hiệu lực theo mô hình.
- Ngữ cảnh có liên quan như mức xác thực, trạng thái đối tượng, phạm vi ủy quyền.

Ví dụ cache theo `userId` duy nhất là quá rộng: quyết định `ALLOW` cho đọc hóa đơn A có thể bị dùng nhầm để đọc hóa đơn B. Cache theo `tenantId` duy nhất cũng không bảo vệ quyền sở hữu từng đối tượng.

### 9.2. Thu hồi quyền có hiệu lực khi nào?

Một yêu cầu bảo mật cần nêu rõ **thời gian tối đa từ lúc thu hồi đến khi quyền không còn dùng được**. Nếu chính sách đòi thu hồi gần như tức thời, cache `ALLOW` dài hạn không phù hợp, trừ khi có cơ chế hủy chắc chắn đáp ứng yêu cầu. Với quyền ít nhạy cảm, độ trễ thu hồi có giới hạn có thể được chấp nhận nếu đã có đánh giá và công bố rõ.

Mọi thiết kế cần xét cả khi thông điệp hủy cache bị mất hoặc policy service bị lỗi. Không biến thiếu kết nối thành “dùng kết quả `ALLOW` bất kể đã quá hạn”.

### 9.3. Không đồng nhất `DENY`, `UNKNOWN` và `UNAVAILABLE`

| Kết quả chính sách | Ý nghĩa | Hành vi thao tác nhạy cảm |
|---|---|---|
| `PERMIT` hợp lệ | Đã xác minh quyền trong phạm vi và thời hạn phù hợp | Có thể thực thi **đúng** hành động được phép. |
| `DENY` | Chính sách xác nhận không cho phép | Không thực thi. |
| `UNKNOWN` | Thiếu dữ liệu hoặc định dạng kết quả sai | Không thực thi; ghi lỗi để khắc phục. |
| `UNAVAILABLE` | Timeout/lỗi mạng/hệ thống kiểm tra quyền không hoạt động | Không tự cho phép; trả lỗi tạm thời hoặc xử lý theo chế độ lỗi được duyệt. |

Việc trả `403` với `DENY` và `503` với `UNAVAILABLE` có thể hợp lý, nhưng **cả hai đều không được tạo side effect trái phép**. Nếu sử dụng một bằng chứng quyền đã được cấp trước như token ngắn hạn, cần xác định chính xác bên nào xác minh và chính sách thu hồi của token đó.

## 10. Đường bất đồng bộ: worker phải kiểm tra gì?

Luồng đồng bộ có thể kết thúc ngay sau khi API chấp nhận một yêu cầu. Nhưng việc xử lý thường tiếp tục ở nơi khác:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant P as Policy
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>A: POST /exports (tenant A)
    A->>P: Có quyền export tập dữ liệu này?
    P-->>A: PERMIT (phạm vi xác định)
    A->>Q: Job có phạm vi, người yêu cầu, ID an toàn
    Q->>W: Phát job (có thể lặp/trễ)
    W->>P: Xác minh ủy quyền còn hợp lệ theo chính sách
    P-->>W: PERMIT hoặc DENY / UNAVAILABLE
    alt PERMIT
        W->>S: Ghi tệp private trong phạm vi
    else DENY hoặc UNAVAILABLE
        W-->>Q: Không phát hành tệp trái quyền
    end
```

**Điểm cần quyết định ở kiến trúc:** quyền có phải được kiểm tra lại tại thời điểm worker thực thi hay có thể được ủy quyền trước bằng một capability ngắn hạn, ràng buộc đối tượng và có thời hạn? Không có câu trả lời duy nhất cho mọi nghiệp vụ. Nhưng không được đơn giản coi `job.tenantId` hay `job.approved=true` do thông điệp mang theo là bằng chứng quyền nếu nguồn thông điệp không được xác thực và phạm vi không được kiểm soát.

Để an toàn, worker cần:

1. Có **workload identity** riêng và chỉ được đọc queue/dữ liệu cần thiết.
2. Xác minh nguồn và tính hợp lệ của message theo kiến trúc, không tin field từ client.
3. Xác định **người yêu cầu, tenant, hành động, dữ liệu và thời hạn** của job từ nguồn có thẩm quyền.
4. Kiểm tra quyền tại bước tạo tác động hoặc xác minh capability được cấp đúng phạm vi.
5. Chống duplicate, replay và thay đổi tenant ở retry; gắn idempotency key với đúng chủ thể/tenant/tác vụ.
6. Không tạo tệp công khai trước khi hoàn tất kiểm tra quyền và điều kiện bảo vệ storage.

**Hàng đợi an toàn không thay thế phân quyền nghiệp vụ.** Chỉ cho các dịch vụ được phép ghi queue là một lớp phòng vệ; worker vẫn có trách nhiệm không làm điều mà danh tính/job không được ủy quyền.

## 11. Quyền truy cập đối với tệp và URL ký

Một lỗi thường gặp là API có kiểm tra quyền khi tạo báo cáo nhưng **điểm tải file** lại chỉ kiểm tra xem URL có tồn tại. Đây là một đường truy cập độc lập cần được mô hình.

Hai lựa chọn thiết kế điển hình:

| Mô hình | Cách complete mediation được thực thi | Đánh đổi |
|---|---|---|
| **Tải qua API** | Mỗi request tải xác thực và kiểm tra quyền trên report/tenant trước khi phục vụ dữ liệu. | Tăng tải và độ trễ tại API, dễ áp dụng thu hồi quyền mới. |
| **URL ký/capability ngắn hạn** | Storage xác minh chữ ký, phạm vi, tài nguyên, hạn dùng theo mỗi lần yêu cầu. API chỉ cấp URL sau khi xác minh quyền. | Giảm tải API nhưng bearer URL phải được bảo vệ như credential; quyền thu hồi có thể có độ trễ đến khi URL hết hạn hoặc khi có cơ chế thu hồi riêng. |

**URL ký không phải là “bỏ kiểm tra quyền” nếu nó là một capability được quản lý đúng**: chính sách quyết định quyền tại lúc cấp; phía nhận xác minh capability ở mỗi lần sử dụng. Tuy nhiên, nếu yêu cầu nghiệp vụ bắt buộc quyền thay đổi có hiệu lực tức thời, một URL còn hạn có thể không đáp ứng nếu không có biện pháp thu hồi bổ sung.

Không log đầy đủ URL chứa credential, không cấp quyền công khai cho bucket chỉ vì object key khó đoán, và kiểm thử trường hợp người không đúng tenant đã biết URL.

## 12. Ngăn đường đi vòng qua các lớp bảo vệ

Complete mediation có thể thất bại dù ứng dụng có một middleware phân quyền chung, nếu tồn tại **đường thực thi khác**:

- API chính kiểm tra quyền nhưng GraphQL resolver mới truy vấn thẳng cùng bảng.
- Admin export hoặc batch endpoint đọc toàn bộ dữ liệu rồi lọc ở UI.
- Worker dùng service account toàn quyền và bỏ qua tenant của job.
- Một luồng `download` tải từ bucket public thay vì qua API.
- WebSocket xác thực khi kết nối, sau đó subscribe mọi phòng dữ liệu mà không kiểm tra quyền.
- Nội bộ gọi thẳng tới service qua Pod IP, vượt qua gateway có middleware xác thực.
- Một cache/search index trả dữ liệu không được lọc như DB gốc.
- Endpoint cũ hoặc phiên bản API trước vẫn mở sau khi triển khai chính sách mới.

### Ma trận phân bổ trách nhiệm

| Điểm thực thi | Quyền phải kiểm tra | Bằng chứng kiểm chứng |
|---|---|---|
| Gateway | Nguồn request, xác thực đầu vào, kiểm soát lưu lượng và đường public | Route/ingress, token sai bị từ chối, không chuyển header giả. |
| API/service | Quyền hành động và đối tượng, tenant, field nhạy cảm | Test BOLA/IDOR, update trái quyền, direct backend. |
| Database | Vai trò kết nối, phạm vi dữ liệu/tenant theo chính sách | Test bằng account app thực, RLS/query và connection pool. |
| Queue/worker | Danh tính workload, job scope, quyền khi thực thi, retry | Message giả, sai tenant, trễ/replay/thu hồi quyền. |
| Object storage | Quyền bucket/object, chữ ký/capability hoặc đường tải xác thực | Tải từ người không có quyền, URL hết hạn, bucket không public. |
| IAM/secret manager | Workload nào được sử dụng secret và quyền nào | Thử hành động ngoài phạm vi bằng danh tính workload. |
| Monitoring/audit | Sự kiện truy cập/thay quyền và tính toàn vẹn theo chính sách | Event có đủ ngữ cảnh, không lộ secret; xử lý lỗi audit. |

Điểm kiểm tra không nhất thiết là cùng một thư viện hoặc cùng policy server; **điều cần chứng minh là không có thao tác được bảo vệ nào đi qua một đường không chịu kiểm soát có thẩm quyền**.

## 13. Kiểm thử complete mediation theo đường truy cập

### 13.1. Lập ma trận chủ thể × hành động × tài nguyên

Với một dịch vụ hóa đơn, có thể định nghĩa:

| Chủ thể | Đọc hóa đơn của mình | Đọc hóa đơn đồng nghiệp cùng tenant | Đọc tenant khác | Xuất toàn bộ tenant |
|---|---|---|---|---|
| Chủ sở hữu có `invoice:read` | Cho phép | Từ chối nếu không được chia sẻ | Từ chối | Từ chối khi thiếu quyền export |
| Nhân viên kế toán được ủy quyền | Cho phép theo phạm vi | Theo quyền nhóm/phòng ban cụ thể | Từ chối | Theo chính sách `invoice:export` riêng |
| Người dùng tenant khác | Từ chối | Từ chối | Từ chối | Từ chối |
| Service worker | Không dùng quyền end-user mặc nhiên | Chỉ phạm vi job và credential được cấp | Từ chối ngoài phạm vi | Chỉ khi có ủy quyền tác vụ hợp lệ |

Mỗi ô có thể trở thành một test hoặc một nhóm test. Đặc biệt, test cần có **đối tượng cùng tenant nhưng ngoài quyền**; chỉ kiểm tra chéo tenant sẽ bỏ sót nhiều lỗi BOLA.

### 13.2. Bộ ca kiểm thử ưu tiên

| ID | Tình huống | Kết quả cần quan sát |
|---|---|---|
| M01 | Người chưa xác thực đọc một hóa đơn | Không tiết lộ dữ liệu/metadata nhạy cảm; không tạo side effect. |
| M02 | Người có `invoice:read` đọc đối tượng mình sở hữu | Được phép đúng dữ liệu và quyền. |
| M03 | Người hợp lệ đổi ID sang hóa đơn đồng nghiệp cùng tenant | Bị từ chối nếu chính sách không chia sẻ. |
| M04 | Người tenant A đổi ID sang đối tượng tenant B | Bị từ chối, không rò rỉ dữ liệu/metadata. |
| M05 | Người có quyền đọc thử sửa hoặc xóa hóa đơn | Không dùng quyền `read` thay `update/delete`. |
| M06 | Người dùng sửa field `role`, `owner_id` hoặc `tenant_id` trong payload | Chặn mass assignment, không sửa thuộc tính đặc quyền. |
| M07 | API danh sách/search/count/export | Chỉ xử lý/tính trên dữ liệu được phép; không có bản ghi ngoài quyền. |
| M08 | Gọi backend trực tiếp hoặc endpoint API phiên bản cũ | Vẫn xác thực/phân quyền tại điểm thực thi hoặc bị chặn mạng. |
| M09 | Policy service timeout, phản hồi sai định dạng hoặc thiếu ngữ cảnh | Không tự `PERMIT`, không tạo job/thay dữ liệu. |
| M10 | Cache có `ALLOW` theo user nhưng tài nguyên khác hoặc tenant khác | Không tái sử dụng quyết định ngoài khóa/ngữ cảnh của nó. |
| M11 | Quyền bị thu hồi khi token/cache/job còn tồn tại | Tuân thủ thời điểm thu hồi đã thiết kế, không dùng kết quả quá hạn. |
| M12 | Request sửa bị race với thao tác đổi trạng thái | Conditional update/transaction ngăn thực thi sai. |
| M13 | Worker nhận message giả hoặc thiếu scope | Không xuất dữ liệu, không tin `approved=true` từ message. |
| M14 | Worker retry cùng job hoặc job có tenant bị thay đổi | Không gây tác động lặp/trái tenant; kiểm tra idempotency và phạm vi. |
| M15 | Người biết object key/URL cũ cố tải báo cáo | Storage/API từ chối nếu thiếu quyền/capability hợp lệ. |
| M16 | GraphQL resolver/WebSocket subscribe bypass middleware chính | Quyền vẫn được áp dụng trên đối tượng và luồng dữ liệu. |
| M17 | RLS hoặc network policy ở một lớp bị vô hiệu trong staging cô lập | Lớp còn lại giữ bất biến trong phạm vi thiết kế hoặc thao tác dừng an toàn. |
| M18 | Cơ chế audit bắt buộc không hoạt động | Áp dụng chính sách lỗi rõ ràng; không bỏ qua âm thầm hoặc ghi secret. |

Không phải mỗi hệ thống đều có GraphQL, WebSocket hoặc RLS. Hãy chọn các hàng phù hợp kiến trúc thực tế và **không bỏ qua một đường đi chỉ vì nó không phục vụ giao diện chính**.

### 13.3. Kiểm tra cả phản hồi và tác động

Với mỗi test âm, kiểm tra:

1. **Phản hồi:** mã lỗi và nội dung không tiết lộ dữ liệu hoặc chi tiết nội bộ.
2. **Tác động:** DB có bị cập nhật không, queue có nhận job không, storage có tạo file/link không.
3. **Dữ liệu khác:** cache, search index, metrics, log và audit có lộ thuộc tính nhạy cảm ngoài quyền không.
4. **Trạng thái sau lỗi:** retry, hết hạn và khôi phục có làm sống lại quyền hoặc tác vụ trái phép không.

`HTTP 403` **không đủ** nếu API đã enqueue một job trước khi kiểm tra quyền. Một test PASS cần chứng minh tác động trái phép **không xảy ra**.

## 14. Bài tập thực hành: sửa lỗi IDOR trong hệ thống lưu trữ hồ sơ

Một SaaS lưu hồ sơ nhân sự của nhiều doanh nghiệp. Đội phát triển bổ sung chức năng “xem nhanh hồ sơ” bằng:

```text
GET /employees/{employeeId}
```

Code hiện tại (phản ví dụ):

```python
# KHÔNG AN TOÀN: chỉ kiểm tra đăng nhập rồi tải bất kỳ hồ sơ.
def get_employee(current_user, employee_id, repo):
    if not current_user.is_authenticated:
        raise PermissionError("login required")
    return repo.get_by_id(employee_id)
```

Một người thuộc tenant A có thể thử các mã hồ sơ khác nhau, kể cả hồ sơ trong tenant B. Giao diện frontend chỉ hiển thị danh sách của tenant A, nhưng API vẫn cho phép gọi trực tiếp.

### Yêu cầu thiết kế lại

1. Không tin tenant do query string hoặc payload client gửi.
2. Có kiểm tra quyền `employee:read` và quyền theo **phòng ban/tài nguyên cụ thể**.
3. Truy vấn danh sách, chi tiết, export và endpoint admin phải tuân thủ chính sách tương đương ở phạm vi phù hợp.
4. Worker xuất hồ sơ phải kiểm tra ngữ cảnh tác vụ và bảo vệ tệp lưu.
5. Khi không lấy được quyết định quyền, API không được trả hồ sơ hay enqueue job.
6. Bằng chứng gồm unit test, integration test với dữ liệu hai tenant, test đường gọi nội bộ và kiểm tra quyền của service account.

### Gợi ý phương án

| Lỗi | Thay đổi | Tiêu chí chấp nhận |
|---|---|---|
| API đọc theo `employeeId` mà không kiểm tra tài nguyên | Tra quyền theo danh tính, tenant, phòng ban và ID từ server | ID khác phòng ban/tenant bị từ chối. |
| Danh sách UI đã lọc nhưng API chi tiết không lọc | Dùng dịch vụ/policy chung tại server, không dựa vào UI | Gọi trực tiếp endpoint không vượt quyền. |
| Bộ export dùng quyền của worker quá rộng | Tách danh tính, ràng buộc phạm vi job và quyền DB/storage tối thiểu | Job giả/sai scope không tạo CSV trái quyền. |
| Cache quyết định chỉ theo user | Gắn đầy đủ action, resource, tenant và trạng thái quyền | Quyền đọc một hồ sơ không áp dụng sang hồ sơ khác. |
| Quyền thu hồi nhưng URL tải còn tồn tại | Chọn cơ chế tải/TTL/thu hồi phù hợp yêu cầu | Kiểm tra hành vi sau thu hồi quyền bằng test. |
| Policy service lỗi | Fail secure, trả lỗi vận hành an toàn | Không lộ hồ sơ và không có side effect. |

### Những câu hỏi đánh giá

- Nếu dùng UUID thay ID số, có còn cần kiểm tra quyền trên hồ sơ cụ thể không? **Có.** ID khó đoán chỉ giảm khả năng đoán, không thay authorization.
- Nếu người dùng được phép đọc một hồ sơ, họ có tự được xem ảnh đính kèm và lịch sử lương của hồ sơ đó không? **Không nhất thiết.** Mỗi loại dữ liệu/thuộc tính có thể có chính sách riêng.
- Nếu RLS theo tenant đã chặn tenant B, có thể bỏ kiểm tra quyền theo phòng ban của API không? **Không**, trừ khi chính sách tại tầng dữ liệu thực sự bao phủ cả quyền đó và đã được chứng minh.
- Nếu người dùng mất quyền sau khi bấm “Xuất”, worker có tiếp tục được chạy không? **Phải định nghĩa trong chính sách** theo thời điểm tạo, thực thi và tải; sau đó kiểm thử trường hợp quyền thay đổi.

## 15. Quyết định kiến trúc và đánh đổi vận hành

Áp dụng complete mediation có thể làm tăng số lần kiểm tra quyền, chi phí truy vấn, độ trễ và sự phụ thuộc vào dịch vụ chính sách. Không nên vì vậy **bỏ qua kiểm tra ở đường quan trọng**. Thay vào đó, tối ưu cách thực thi:

| Cách tiếp cận | Lợi ích | Rủi ro/cần kiểm soát |
|---|---|---|
| Policy thư viện cùng tiến trình | Độ trễ thấp, không cần gọi mạng mỗi request | Đồng bộ phiên bản chính sách, nguồn thuộc tính và lỗi cập nhật. |
| Policy service tập trung | Quản trị quy tắc thống nhất, dễ audit | Phụ thuộc mạng/khả dụng; timeout phải fail secure; cache có độ mới rõ. |
| RLS hoặc quyền dữ liệu ở DB | Giảm rủi ro từ truy vấn ứng dụng bỏ lọc | Vai trò bypass, tenant context, connection pool, policy theo đối tượng. |
| Cache quyết định có giới hạn | Giảm tải policy service | Sai khóa, dữ liệu cũ, thu hồi quyền, cache tồn tại quá lâu. |
| Capability/token ngắn hạn | Phân quyền cho thao tác/tài nguyên rõ ràng, giảm kiểm tra trung tâm khi sử dụng | Bảo vệ như credential, giới hạn thời hạn/phạm vi, quy trình thu hồi. |
| Phân quyền theo tập ở truy vấn | Hiệu quả hơn kiểm tra từng dòng sau khi tải về | Đảm bảo chính sách được đẩy vào truy vấn đúng, không rò rỉ count/metadata. |

### Mẫu ADR ngắn

> **ADR-SEC-CM-002 — Kiểm tra quyền trên mọi đường truy cập hóa đơn**
>
> **Bối cảnh:** API đang có kiểm tra đăng nhập và quyền chung, nhưng một số endpoint chi tiết, export và worker chưa ràng buộc quyền theo tài nguyên.
>
> **Quyết định:** Quyền `read/update/export` được xác minh theo principal, tenant, action và resource tại điểm thực thi phù hợp; dữ liệu được truy vấn theo phạm vi; RLS là lớp bổ sung. Tác vụ nền dùng danh tính riêng và chính sách ủy quyền theo thời điểm đã công bố.
>
> **Chế độ lỗi:** `DENY`, `UNKNOWN` hoặc `UNAVAILABLE` không được tạo side effect; không dùng kết quả cache quá thời hạn.
>
> **Đánh đổi:** Tăng logic kiểm tra và một số độ trễ; đổi lại bảo vệ được các đường trực tiếp, batch và async. Cache có điều kiện chỉ được dùng khi đáp ứng yêu cầu độ mới và thu hồi.
>
> **Bằng chứng:** Ma trận M01–M18 theo các đường thực tế, test cùng tenant/chéo tenant, kiểm tra DB/queue/storage, fault injection và kiểm thử đổi quyền khi tác vụ đang chạy.
>
> **Rủi ro còn lại:** Lỗi chính sách, thuộc tính quyền sai, quyền của dịch vụ quá rộng và đường truy cập mới chưa đưa vào ma trận. Có owner chịu trách nhiệm cập nhật kiểm kê và test mỗi lần thay đổi.

## 16. Checklist review trước khi phát hành

- [ ] Có danh mục mọi điểm vào cần bảo vệ: API, method, RPC, GraphQL, WebSocket, worker, job, DB, cache, object storage và admin.
- [ ] Đã xác định **chủ thể, hành động, tài nguyên và ngữ cảnh** cho từng loại truy cập.
- [ ] Danh tính/tenant lấy từ nguồn đã xác thực; không coi header hoặc tham số client là bằng chứng quyền.
- [ ] Không dùng kết quả “đã đăng nhập” thay cho phân quyền theo hành động và đối tượng.
- [ ] Có test BOLA/IDOR cho khác tenant **và** cùng tenant nhưng ngoài quyền.
- [ ] Danh sách, search, count, export, batch và metadata không tiết lộ tài nguyên ngoài phạm vi.
- [ ] Kiểm tra quyền thuộc tính nhạy cảm, không cho mass assignment thay role, owner hoặc tenant trái phép.
- [ ] Quyền được thực thi trước side effect và kiểm tra lại/gắn điều kiện nguyên tử khi trạng thái có thể đổi (TOCTOU).
- [ ] Đường direct backend, phiên bản API cũ, worker và hệ thống tích hợp không thể bỏ qua kiểm soát quyền.
- [ ] Cache `ALLOW` có key đủ phạm vi, TTL và chính sách thu hồi/độ mới được kiểm chứng.
- [ ] `DENY`, thiếu dữ liệu, timeout và phản hồi lỗi của policy engine không tự chuyển thành `PERMIT`.
- [ ] Worker có workload identity riêng, kiểm tra phạm vi job, quyền theo thời điểm và xử lý retry/idempotency.
- [ ] Quyền tải dữ liệu được kiểm tra bởi API hoặc capability/storage theo phạm vi và thời hạn rõ ràng.
- [ ] Phân quyền ứng dụng và quyền DB/IAM là những lớp bảo vệ bổ sung, không dựa vào một ranh giới mạng duy nhất.
- [ ] Test kiểm tra phản hồi **và** DB, queue, cache, storage, audit sau request trái quyền.
- [ ] Có phương án quan sát, audit, vận hành khi policy service lỗi và đo độ trễ kiểm tra quyền.
- [ ] Có ADR hoặc quy tắc được duyệt về độ mới của quyền, thu hồi, hiệu năng và rủi ro còn lại.
- [ ] Khi thêm endpoint, worker hoặc dữ liệu mới, ma trận truy cập và bộ test được cập nhật trước rollout.

**Ghi nhớ:** Complete mediation không phải việc kiểm tra đăng nhập nhiều lần cho có hình thức. Nó là bảo đảm rằng **không có lần truy cập được bảo vệ nào lọt qua mà thiếu quyết định quyền phù hợp với chủ thể, hành động, tài nguyên và ngữ cảnh tại thời điểm cần thiết**. Khi kết hợp với đặc quyền tối thiểu, mặc định từ chối, ranh giới tin cậy rõ ràng và các lớp phòng vệ độc lập, nguyên tắc này giúp hệ thống chống được cả lỗi đổi ID, đường gọi nội bộ, tác vụ trễ và các thay đổi quyền trong quá trình vận hành.
