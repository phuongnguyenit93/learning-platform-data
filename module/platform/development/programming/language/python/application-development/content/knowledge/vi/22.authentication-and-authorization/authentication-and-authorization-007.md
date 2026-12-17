# Phân quyền theo vai trò, quyền cụ thể và quyền sở hữu tài nguyên

> **Trọng tâm bài học:** Kết hợp vai trò, quyền theo hành động và quan hệ sở hữu để quyết định truy cập từng tài liệu trong đúng tổ chức. **Nguyên tắc cốt lõi:** Mặc định từ chối; chỉ cho phép khi đồng thời thỏa điều kiện danh tính, phạm vi tổ chức, trạng thái tài nguyên và quyền cần thiết, kể cả với vai trò quản trị.

## Mục tiêu học tập

- Phân biệt vai trò, quyền cụ thể và quyền sở hữu bằng một bảng quyết định trên tài liệu.
- Thiết kế ánh xạ vai trò sang quyền có phạm vi `own` hoặc `tenant`, không tạo thứ bậc ngầm định.
- Áp dụng hàm chính sách thuần để kiểm tra hành động trên tài nguyên và giải thích mã lý do cho phép hoặc từ chối.
- Kiểm chứng các điều kiện tổ chức, sở hữu, trạng thái lưu trữ và thu hồi quyền bằng dữ liệu giả lập trong bộ nhớ.
- Xác định vị trí kiểm tra tại lớp nghiệp vụ, truy vấn danh sách và tiến trình nền trước khi tạo tác dụng phụ.

Một ứng dụng Python có thể xác thực đúng người dùng nhưng vẫn trả nhầm dữ liệu nếu chỉ kiểm tra “đã đăng nhập”. Phân quyền phải trả lời câu hỏi đầy đủ hơn: **chủ thể này có được thực hiện hành động này trên tài nguyên này, trong phạm vi và trạng thái hiện tại, hay không?**

Bài học này xây dựng chính sách cho tài liệu nội bộ của một ứng dụng nhiều tổ chức. Ví dụ chỉ dùng đối tượng giả lập trong bộ nhớ và kiểm thử hàm chính sách, không cần máy chủ, cơ sở dữ liệu, tài khoản hay thông tin đăng nhập. Cách tách chính sách có thể áp dụng cho công cụ dòng lệnh, dịch vụ WSGI/ASGI, tác vụ nền và ứng dụng web Python.

## Mô hình tư duy: vai trò, quyền và quan hệ sở hữu

Xác thực xác định danh tính đã được ứng dụng tin cậy. Phân quyền dùng danh tính đó cùng dữ liệu tài nguyên để quyết định một hành động cụ thể. Một yêu cầu thành công thường phải qua cả hai lớp; giao diện ẩn nút chỉ là hỗ trợ trải nghiệm, không thay thế lớp kiểm tra ở phía xử lý nghiệp vụ.

Các khái niệm cần tách rõ:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Chủ thể, hay principal | Ai đang thực hiện công việc? | Người dùng `u-a`, đang hoạt động trong tổ chức `org-a` |
| Vai trò, hay role | Người này thuộc nhóm trách nhiệm nào? | Người đọc, người biên soạn, người quản lý |
| Quyền, hay permission | Hành động và phạm vi nào đã được cấp? | Đọc tài liệu của mình, sửa mọi tài liệu trong tổ chức |
| Tài nguyên, hay resource | Quyết định đang áp dụng cho đối tượng nào? | Tài liệu `doc-a` của `u-a` trong `org-a` |
| Quyền sở hữu | Chủ thể có quan hệ sở hữu với đối tượng không? | `principal.user_id == document.owner_id` |
| Điều kiện bổ sung | Quy định nghiệp vụ nào còn phải thỏa mãn? | Tài liệu lưu trữ không được sửa hoặc xóa |

Vai trò là **gói quyền**; quyền mới là hợp đồng mà mã nghiệp vụ cần kiểm tra. Quyền sở hữu là **điều kiện trên từng tài nguyên**, không phải một quyền toàn cục. Hai người cùng vai trò vẫn có thể nhận kết quả khác nhau vì họ sở hữu các tài liệu khác nhau.

Với một hành động trên tài liệu, chính sách trong bài có dạng:

```text
cho phép = danh tính hợp lệ và đang hoạt động
           VÀ cùng tổ chức
           VÀ trạng thái tài liệu cho phép hành động
           VÀ (
                có quyền thực hiện trên mọi tài liệu trong tổ chức
                HOẶC (có quyền thực hiện trên tài liệu của mình VÀ là chủ sở hữu)
              )
```

Cụm “cùng tổ chức” áp dụng cho cả hai nhánh cuối. Không được đặt điều kiện sở hữu thành một lựa chọn độc lập với ranh giới tổ chức.

Sơ đồ sau biểu diễn quyết định cho một tài liệu đã được tải từ nguồn tin cậy. Bước kiểm tra trạng thái bao gồm cả việc từ chối trạng thái chưa được chính sách nhận diện.

```mermaid
flowchart TD
    A["Nhận chủ thể, hành động và tài liệu"] --> B{"Có chủ thể đang hoạt động?"}
    B -->|Không| R["Từ chối và kết thúc"]
    B -->|Có| C{"Cùng tổ chức?"}
    C -->|Không| R
    C -->|Có| D{"Hành động và trạng thái hợp lệ?"}
    D -->|Không| R
    D -->|Có| E["Hợp quyền vai trò và quyền cấp riêng"]
    E --> F{"Có quyền hành động trong tổ chức?"}
    F -->|Có| P["Cho phép đúng hành động đã xét"]
    F -->|Không| G{"Có quyền của mình và là chủ sở hữu?"}
    G -->|Có| P
    G -->|Không| R
```

## Chọn mô hình phù hợp thay vì chỉ kiểm tra tên vai trò

### RBAC: cấp quyền thông qua vai trò

RBAC, phân quyền theo vai trò, phù hợp khi nhiều người có cùng trách nhiệm. Thay vì gán sáu quyền cho từng người, hệ thống gán vai trò và quản lý ánh xạ vai trò sang tập quyền ở một nơi.

Không nên rải các biểu thức như `if role == "admin"` ở nhiều tuyến HTTP, lệnh CLI và tác vụ nền. Khi nghiệp vụ thay đổi, các điểm kiểm tra dễ lệch nhau. Lớp nghiệp vụ nên hỏi “có được sửa tài liệu này không?”, còn chính sách chịu trách nhiệm giải thích các vai trò thành quyền tương ứng.

Một chủ thể có thể mang nhiều vai trò. Trong ví dụ, các quyền từ vai trò và quyền cấp riêng được **hợp lại**. Không có khái niệm “vai trò cuối cùng ghi đè vai trò trước”. Cũng không có thứ bậc ngầm định: vai trò quản lý không tự có tất cả quyền của vai trò biên soạn trừ khi bảng ánh xạ ghi rõ.

### Quyền cụ thể: giới hạn đúng hành động và phạm vi

Một quyền nên thể hiện được cả thao tác lẫn phạm vi:

- `document.read.own`: đọc tài liệu thuộc sở hữu của mình.
- `document.update.own`: sửa tài liệu thuộc sở hữu của mình.
- `document.delete.own`: xóa tài liệu thuộc sở hữu của mình.
- `document.read.tenant`: đọc tài liệu bất kỳ trong tổ chức hiện tại.
- `document.update.tenant`: sửa tài liệu bất kỳ trong tổ chức hiện tại.
- `document.delete.tenant`: xóa tài liệu bất kỳ trong tổ chức hiện tại.

Ở đây, hậu tố `tenant` **chỉ tổ chức hiện tại**, không có nghĩa là toàn hệ thống. Tên quyền không thay thế việc kiểm tra `tenant_id`. Nếu hệ thống cần người hỗ trợ vận hành liên tổ chức, đó phải là luồng và chính sách riêng, không phải ngoại lệ ngầm cho một vai trò mang tên quản trị.

Quyền cấp riêng có thể phục vụ một nhiệm vụ đặc biệt nhưng phải do quy trình quản trị đáng tin cậy cấp và thu hồi. Nếu ngoại lệ ngày càng nhiều, nên xem lại mô hình vai trò hoặc thêm bản ghi cấp quyền có phạm vi rõ ràng; không kéo dài danh sách ngoại lệ mãi trong mã nguồn.

### Quyền sở hữu và thuộc tính tài nguyên

Kiểm tra sở hữu cần dùng dữ liệu đã lưu của tài nguyên. Khi tạo tài liệu, ứng dụng xác định chủ sở hữu từ chủ thể đã xác thực theo quy tắc nghiệp vụ. Khi cập nhật, các trường được phép sửa phải được chọn rõ ràng; quyền sửa nội dung không đồng nghĩa với quyền đổi `owner_id` hoặc `tenant_id`.

Trong hệ thống có đồng sở hữu, chia sẻ theo nhóm hoặc ủy quyền, phép so sánh một `owner_id` không còn đủ. Khi đó cần mô hình quan hệ hoặc bản ghi cấp quyền trên đối tượng. Không nên ép những quan hệ này thành vai trò toàn cục vì chúng chỉ đúng với một số tài nguyên.

Các điều kiện như tổ chức, trạng thái và thời hạn cấp quyền là thuộc tính của quyết định. Vì vậy, mô hình thực tế thường kết hợp RBAC với kiểm tra thuộc tính và quan hệ sở hữu, thay vì chọn duy nhất một cách cho toàn bộ ứng dụng.

## Chính sách mẫu và những giới hạn được chọn

Ứng dụng giả lập có ba hành động: đọc, sửa, xóa tài liệu. Tài liệu có hai trạng thái: đang hoạt động và lưu trữ.

| Vai trò | Đọc của mình | Sửa của mình | Xóa của mình | Đọc trong tổ chức | Sửa trong tổ chức | Xóa trong tổ chức |
| --- | --- | --- | --- | --- | --- | --- |
| `reader` | Có | Không | Không | Không | Không | Không |
| `editor` | Có | Có | Không | Không | Không | Không |
| `manager` | Không cấp riêng | Không cấp riêng | Không | Có | Có | Không |
| `tenant_admin` | Không cấp riêng | Không cấp riêng | Không cấp riêng | Có | Có | Có |

“Không cấp riêng” nghĩa là vai trò không chứa quyền phạm vi `own`, nhưng quyền phạm vi `tenant` vẫn bao gồm cả tài liệu do chính người đó sở hữu, miễn là cùng tổ chức và thỏa điều kiện trạng thái.

Các quy tắc bắt buộc:

1. Chủ thể không có danh tính, không hoạt động hoặc không cùng tổ chức đều bị từ chối.
2. Tài liệu lưu trữ chỉ được đọc; mọi vai trò đều không được sửa hoặc xóa nó trong mô hình này.
3. Chủ sở hữu chỉ được thao tác khi cũng có quyền thích hợp. Sở hữu không tự cấp quyền xóa.
4. Hành động chưa được khai báo trong chính sách bị từ chối. Không có nhánh mặc định cho phép.
5. Vai trò quản trị tổ chức không bỏ qua các điều kiện bắt buộc.
6. Không có quyền tạo, chuyển chủ sở hữu, thay đổi tổ chức hay khôi phục tài liệu trong chính sách mẫu. Nếu ứng dụng bổ sung những hành động đó, phải thiết kế quyền và quy tắc riêng.

Đây là lựa chọn nghiệp vụ để minh họa, không phải bộ vai trò dùng chung cho mọi sản phẩm. Chẳng hạn một ứng dụng có thể cho người biên soạn xóa tài liệu của mình, nhưng phải cấp `document.delete.own` một cách rõ ràng thay vì suy ra từ tên vai trò.

## Sản phẩm mẫu: chính sách tài liệu nội bộ đầu-cuối

### Bối cảnh, đầu vào và đầu ra nghiệm thu

Một nhóm xây dựng ứng dụng tài liệu cần dùng cùng chính sách cho web, CLI và tiến trình nền. Sản phẩm mẫu gồm hai tệp mã nguồn minh họa: `policy.py` định nghĩa mô hình và hàm quyết định, `test_policy.py` kiểm tra kết quả bằng đối tượng trong bộ nhớ. Mẫu chỉ quyết định quyền, không sửa hoặc xóa tài liệu thật.

Kịch bản chính: thành viên `u-a` đang hoạt động, có vai trò `editor` trong `org-a`, cần sửa `doc-a` đang hoạt động, thuộc `org-a` và do `u-a` sở hữu. Lớp tải dữ liệu cung cấp một `Principal` và một `Document` đã chuẩn hóa; lớp nghiệp vụ chọn `Action.UPDATE`. Hàm `authorize` kiểm tra các điều kiện bắt buộc, hợp quyền, đối chiếu sở hữu và trả về `Decision(True, "owner_permission")`.

| Nhánh nghiệm thu độc lập | Thay đổi so với kịch bản chính | Đầu ra mong đợi |
| --- | --- | --- |
| Sửa tài liệu của mình | Không thay đổi | `Decision(True, "owner_permission")` |
| Tài liệu lưu trữ | Đổi trạng thái thành `ARCHIVED`, vẫn yêu cầu sửa | `Decision(False, "document_read_only")` |
| Khác tổ chức | Đổi tổ chức của chủ thể thành `org-b`, giữ nguyên tài liệu | `Decision(False, "tenant_mismatch")` |
| Thiếu quyền sửa | Chỉ cấp vai trò `reader`, các dữ kiện khác giữ nguyên | `Decision(False, "permission_not_granted")` |

Ba điểm thiết kế quyết định kết quả:

1. **Tách cấp quyền khỏi kiểm tra tài nguyên:** ánh xạ vai trò được khai báo một nơi, còn chủ sở hữu và tổ chức được xét ở từng quyết định. Cùng một vai trò vì thế không có nghĩa là cùng quyền trên mọi tài liệu.
2. **Giữ điều kiện bắt buộc trước nhánh cho phép:** tài liệu lưu trữ bị từ chối sửa trước khi xét quyền, nên cấp quyền rộng hơn không thay đổi quy tắc chỉ đọc.
3. **Đầu ra có cấu trúc, không có I/O:** `Decision` tách kết quả và lý do nội bộ, giúp các adapter dùng chung chính sách mà không để hàm phụ thuộc HTTP hay cơ sở dữ liệu.

Nhánh ngoại lệ lưu trữ kết thúc ngay tại quyết định từ chối; không tạo sự kiện ghi hay tác vụ thay đổi tài liệu. Bộ kiểm thử bên dưới bao phủ cả nhánh chính lẫn các biên và không gọi hệ thống bên ngoài.

### Cài đặt một hàm quyết định thuần trong Python

Đoạn mã dưới đây có thể lưu thành `policy.py`. Nó dùng thư viện chuẩn, cú pháp Python 3.10 trở lên và không thực hiện I/O. Kiểu `Principal` là kết quả đã được lớp xác thực và lớp tải quyền chuẩn hóa, **không phải dữ liệu nhận nguyên trạng từ biểu mẫu hoặc nội dung yêu cầu**.

Các mã định danh trong ví dụ là chuỗi không rỗng do lớp tải dữ liệu cung cấp. Trong ứng dụng thật, lớp đó còn phải kiểm tra dữ liệu hợp lệ, phạm vi tổ chức và hiệu lực của các bản ghi cấp quyền trước khi tạo đối tượng chính sách.

```python
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Mapping


class Action(Enum):
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"


class Permission(Enum):
    READ_OWN = "document.read.own"
    UPDATE_OWN = "document.update.own"
    DELETE_OWN = "document.delete.own"
    READ_TENANT = "document.read.tenant"
    UPDATE_TENANT = "document.update.tenant"
    DELETE_TENANT = "document.delete.tenant"


class Role(Enum):
    READER = "reader"
    EDITOR = "editor"
    MANAGER = "manager"
    TENANT_ADMIN = "tenant_admin"


class DocumentState(Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"


ROLE_PERMISSIONS: Mapping[Role, frozenset[Permission]] = MappingProxyType({
    Role.READER: frozenset({Permission.READ_OWN}),
    Role.EDITOR: frozenset({
        Permission.READ_OWN,
        Permission.UPDATE_OWN,
    }),
    Role.MANAGER: frozenset({
        Permission.READ_TENANT,
        Permission.UPDATE_TENANT,
    }),
    Role.TENANT_ADMIN: frozenset({
        Permission.READ_TENANT,
        Permission.UPDATE_TENANT,
        Permission.DELETE_TENANT,
    }),
})

# Mỗi hành động có hai đường cấp quyền: của mình và trong tổ chức.
ACTION_PERMISSIONS: Mapping[
    Action, tuple[Permission, Permission]
] = MappingProxyType({
    Action.READ: (Permission.READ_OWN, Permission.READ_TENANT),
    Action.UPDATE: (Permission.UPDATE_OWN, Permission.UPDATE_TENANT),
    Action.DELETE: (Permission.DELETE_OWN, Permission.DELETE_TENANT),
})


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    active: bool
    roles: frozenset[Role]
    # Chỉ chứa các quyền cấp riêng còn hiệu lực trong tenant_id này.
    direct_permissions: frozenset[Permission] = frozenset()


@dataclass(frozen=True)
class Document:
    document_id: str
    tenant_id: str
    owner_id: str
    state: DocumentState


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


```

Phần tiếp theo thuộc cùng tệp `policy.py`. `effective_permissions` chỉ tính tập quyền; `authorize` mới quyết định dựa trên tài nguyên cụ thể.

```python
def effective_permissions(principal: Principal) -> frozenset[Permission]:
    permissions = set(principal.direct_permissions)
    for role in principal.roles:
        permissions.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(permissions)


def authorize(
    principal: Principal | None,
    action: Action | str,
    document: Document,
) -> Decision:
    if principal is None:
        return Decision(False, "authentication_required")
    if not principal.active:
        return Decision(False, "principal_inactive")
    if principal.tenant_id != document.tenant_id:
        return Decision(False, "tenant_mismatch")

    # Hành động phải do mã nghiệp vụ chọn từ tập đã biết.
    if not isinstance(action, Action):
        return Decision(False, "unknown_action")
    required = ACTION_PERMISSIONS.get(action)
    if required is None:
        return Decision(False, "unknown_action")

    if document.state not in (
        DocumentState.ACTIVE,
        DocumentState.ARCHIVED,
    ):
        return Decision(False, "unknown_document_state")
    if (
        document.state is DocumentState.ARCHIVED
        and action is not Action.READ
    ):
        return Decision(False, "document_read_only")

    own_permission, tenant_permission = required
    permissions = effective_permissions(principal)
    if tenant_permission in permissions:
        return Decision(True, "tenant_permission")
    if (
        own_permission in permissions
        and principal.user_id == document.owner_id
    ):
        return Decision(True, "owner_permission")
    return Decision(False, "permission_not_granted")
```

`Decision.reason` là mã lý do nội bộ, giúp ghi nhận và giải thích quyết định trong hệ thống. Nó không phải thông điệp phải trả nguyên trạng cho người gọi. Đặc biệt, khác biệt giữa “không cùng tổ chức”, “không có quyền” và “không tồn tại tài liệu” cần được ánh xạ ra phản hồi công khai theo chính sách tiết lộ thông tin của ứng dụng.

Một vài lựa chọn trong mã có chủ đích:

- `MappingProxyType` cùng các `frozenset` hạn chế việc sửa nhầm bảng chính sách trong quá trình chạy. Chúng không thay thế quy trình quản trị quyền hay xác thực.
- Các trường định danh và tập quyền không bị hàm quyết định sửa. Hàm cũng không gọi mạng, đọc cơ sở dữ liệu hoặc thay đổi tài nguyên.
- Những điều kiện bắt buộc được xét trước các nhánh cho phép. Có quyền rộng không làm mất hiệu lực điều kiện tổ chức hoặc trạng thái.
- Vai trò không có trong bảng không bổ sung quyền. Lớp tải quyền nên từ chối hoặc ghi nhận dữ liệu vai trò không hợp lệ thay vì âm thầm chuyển thành một vai trò có quyền hơn.
- Bảng vai trò liệt kê từng quyền. Thêm một hằng quyền mới không tự cấp quyền đó cho quản trị viên.
- Hàm nhận chuỗi để có thể từ chối rõ ràng hành động chưa chuẩn hóa; chuỗi `"read"` cũng không được tự coi là `Action.READ`. Lớp nghiệp vụ dùng hằng enum đã biết, không chọn tùy ý quyền từ nội dung yêu cầu.

Đây là một bộ quyết định trên ảnh chụp dữ liệu được cung cấp. Nó không tự bảo đảm rằng ảnh chụp đó còn mới hoặc thực sự đến từ nguồn tin cậy; trách nhiệm đó thuộc lớp tích hợp.

### Kiểm thử ma trận chính sách bằng tài nguyên giả lập

Bộ kiểm thử sau chỉ gọi hàm thuần trên dữ liệu tự tạo. Mỗi hàng kiểm tra một quy tắc nghiệp vụ độc lập, giúp phân biệt “có vai trò”, “có quyền”, “là chủ” và “đúng phạm vi”. Có thể lưu phần này thành `test_policy.py` cạnh `policy.py` sau khi ghép các đoạn của tệp chính sách.

```python
import unittest

from policy import (
    Action,
    Document,
    DocumentState,
    Permission,
    Principal,
    Role,
    authorize,
    effective_permissions,
)


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.document = Document(
            document_id="doc-a",
            tenant_id="org-a",
            owner_id="u-a",
            state=DocumentState.ACTIVE,
        )
        self.archived = Document(
            document_id="doc-archived",
            tenant_id="org-a",
            owner_id="u-a",
            state=DocumentState.ARCHIVED,
        )

    def principal(
        self,
        roles=frozenset(),
        *,
        user_id="u-a",
        tenant_id="org-a",
        active=True,
        direct_permissions=frozenset(),
    ):
        return Principal(
            user_id=user_id,
            tenant_id=tenant_id,
            active=active,
            roles=frozenset(roles),
            direct_permissions=frozenset(direct_permissions),
        )

    def test_decision_matrix(self):
        reader = self.principal({Role.READER})
        editor = self.principal({Role.EDITOR})
        manager = self.principal({Role.MANAGER}, user_id="u-b")
        admin = self.principal({Role.TENANT_ADMIN}, user_id="u-b")
        other_reader = self.principal({Role.READER}, user_id="u-b")
        other_editor = self.principal({Role.EDITOR}, user_id="u-b")
        foreign_admin = self.principal(
            {Role.TENANT_ADMIN}, tenant_id="org-b"
        )
        inactive_editor = self.principal({Role.EDITOR}, active=False)

        cases = [
            ("anonymous", None, Action.READ, self.document, False),
            ("inactive", inactive_editor, Action.READ, self.document, False),
            ("no_permissions", self.principal(), Action.READ,
             self.document, False),
            ("owner_can_read", reader, Action.READ, self.document, True),
            ("ownership_not_update_permission", reader, Action.UPDATE,
             self.document, False),
            ("editor_updates_own", editor, Action.UPDATE,
             self.document, True),
            ("editor_cannot_delete_own", editor, Action.DELETE,
             self.document, False),
            ("other_reader", other_reader, Action.READ,
             self.document, False),
            ("other_editor", other_editor, Action.UPDATE,
             self.document, False),
            ("manager_reads_tenant", manager, Action.READ,
             self.document, True),
            ("manager_updates_tenant", manager, Action.UPDATE,
             self.document, True),
            ("manager_has_no_delete", manager, Action.DELETE,
             self.document, False),
            ("admin_deletes_active", admin, Action.DELETE,
             self.document, True),
            ("tenant_boundary", foreign_admin, Action.READ,
             self.document, False),
            ("archived_read", reader, Action.READ, self.archived, True),
            ("archived_update", admin, Action.UPDATE,
             self.archived, False),
            ("archived_delete", admin, Action.DELETE,
             self.archived, False),
            ("unknown_action", editor, "export", self.document, False),
        ]
        for name, principal, action, document, expected in cases:
            with self.subTest(name=name):
                decision = authorize(principal, action, document)
                self.assertEqual(decision.allowed, expected)

    def test_direct_permission_is_limited_to_its_action_and_tenant(self):
        delegate = self.principal(
            user_id="u-b",
            direct_permissions={Permission.READ_TENANT},
        )
        self.assertTrue(
            authorize(delegate, Action.READ, self.document).allowed
        )
        self.assertFalse(
            authorize(delegate, Action.UPDATE, self.document).allowed
        )
        outside = Document(
            document_id="doc-b",
            tenant_id="org-b",
            owner_id="u-b",
            state=DocumentState.ACTIVE,
        )
        self.assertFalse(authorize(delegate, Action.READ, outside).allowed)

    def test_delete_own_needs_both_permission_and_ownership(self):
        owner = self.principal(
            direct_permissions={Permission.DELETE_OWN}
        )
        non_owner = self.principal(
            user_id="u-b",
            direct_permissions={Permission.DELETE_OWN},
        )
        self.assertTrue(authorize(owner, Action.DELETE, self.document).allowed)
        self.assertFalse(
            authorize(non_owner, Action.DELETE, self.document).allowed
        )
        self.assertFalse(authorize(owner, Action.READ, self.document).allowed)

    def test_multiple_roles_combine_permissions(self):
        combined = self.principal({Role.EDITOR, Role.MANAGER})
        self.assertEqual(
            effective_permissions(combined),
            frozenset({
                Permission.READ_OWN,
                Permission.UPDATE_OWN,
                Permission.READ_TENANT,
                Permission.UPDATE_TENANT,
            }),
        )

    def test_new_snapshot_after_revocation_has_no_old_grant(self):
        before = self.principal({Role.EDITOR})
        after = self.principal({Role.READER})
        self.assertTrue(authorize(before, Action.UPDATE, self.document).allowed)
        self.assertFalse(authorize(after, Action.UPDATE, self.document).allowed)


if __name__ == "__main__":
    unittest.main()
```

Khi thực hành riêng trong môi trường học tập, có thể chạy `python -m unittest -v test_policy`. Kết quả mong đợi là các ca kiểm thử đều thành công. Các kiểm thử này xác minh hàm quyết định, **không** chứng minh lớp xác thực, cơ chế tải quyền, bộ nhớ đệm hay giao dịch cơ sở dữ liệu đã được tích hợp đúng.

Ca thu hồi quyền cố ý tạo một `Principal` mới. Đối tượng `before` không tự biến đổi sau khi quyền bên ngoài đã bị thu hồi. Điều này làm rõ yêu cầu đồng bộ dữ liệu quyền ở lớp tích hợp, thay vì tạo cảm giác một hàm thuần có thể tự biết mọi thay đổi của hệ thống.

## Đặt kiểm tra ở đúng lớp của ứng dụng

Một hàm chính sách đúng chỉ có ích khi mọi đường thực hiện nghiệp vụ đều gọi nó. Luồng xử lý nên có cấu trúc sau:

```text
xác thực hoặc xác định danh tính dịch vụ
    → tải thành viên và quyền còn hiệu lực trong tổ chức hiện tại
    → tải tài nguyên thuộc phạm vi được phép xét
    → đánh giá authorize(principal, action, resource)
    → nếu bị từ chối: kết thúc mà không tạo tác dụng phụ
    → nếu được phép: thực hiện đúng hành động đã kiểm tra
    → ghi nhận kết quả theo quy định của ứng dụng
```

### Tuyến HTTP, WSGI và ASGI

Middleware có thể xác thực và tạo ngữ cảnh chủ thể. Nhưng tại middleware tổng quát thường chưa có đủ dữ liệu về tài liệu, nên kiểm tra quyền sở hữu phải nằm ở lớp dịch vụ hoặc điểm đã tải được tài nguyên.

Tuyến HTTP chọn hành động rõ ràng, ví dụ thao tác sửa nội dung tương ứng với `Action.UPDATE`. Lớp dịch vụ gọi cùng chính sách trước khi ghi. Không dựa vào một cờ quyền gửi từ trình duyệt để quyết định.

Một lớp adapter có thể chuyển `Decision` thành ngoại lệ nghiệp vụ rồi ánh xạ ra HTTP. Thiếu xác thực thường dẫn đến `401`; đã xác thực nhưng không được phép thường là `403`. Với tài nguyên cần che giấu sự tồn tại, ứng dụng có thể dùng `404` theo quy ước thống nhất cho cả trường hợp không có tài nguyên và không có quyền xem. Mã lý do nội bộ vẫn phục vụ điều tra vận hành trong phạm vi được cho phép; không đưa toàn bộ lý do chi tiết ra phản hồi công khai.

### Công cụ dòng lệnh

Nếu CLI gọi một dịch vụ trung tâm, dịch vụ vẫn phải tự xác thực và phân quyền yêu cầu. Tham số dòng lệnh chỉ mô tả ý định thao tác, không xác lập vai trò hoặc chủ sở hữu.

Nếu CLI xử lý trực tiếp dữ liệu cục bộ, phải xác định rõ nguồn danh tính và mô hình tin cậy: tài khoản hệ điều hành, cấu hình được quản lý hay một phiên đã xác thực. Không thể tự động dùng mô hình phân quyền của dịch vụ web rồi giả định quyền tệp trên máy cũng được giải quyết. Người có toàn quyền sửa chương trình và dữ liệu cục bộ nằm ngoài ranh giới mà hàm chính sách thuần này bảo vệ.

### Tác vụ nền

Một thông điệp tác vụ có thể chứa mã người yêu cầu và mã tài nguyên, nhưng tiến trình xử lý cần tải lại trạng thái và quyền theo quy tắc tại thời điểm thực thi. Đặc biệt, không lưu mãi một kết quả “đã được phép” từ lúc tạo tác vụ rồi xem đó là quyền vô thời hạn.

Nếu tác vụ thực sự chạy bằng danh tính dịch vụ, danh tính đó cần quyền tối thiểu, phạm vi tổ chức rõ ràng và dấu vết thể hiện người hoặc sự kiện đã khởi tạo công việc. Nếu nghiệp vụ yêu cầu giữ một sự chấp thuận qua thời gian, hãy mô hình hóa sự chấp thuận có phạm vi, thời hạn và điều kiện sử dụng; không ngầm thay thế bằng quyền quản trị toàn hệ thống.

## Tải dữ liệu, danh sách và tính nhất quán khi ghi

### Lọc danh sách cũng là phân quyền

Kiểm tra một đối tượng không tự giải quyết API danh sách, tìm kiếm, xuất dữ liệu hoặc đếm kết quả. Với chính sách đang học:

- Có `READ_TENANT`: truy vấn chỉ trả tài liệu trong tổ chức hiện tại.
- Chỉ có `READ_OWN`: truy vấn chỉ trả tài liệu trong tổ chức hiện tại **và** có chủ sở hữu là người dùng hiện tại.
- Không có quyền đọc thích hợp: không trả dữ liệu được bảo vệ.

Nên lọc ở tầng truy vấn trước phân trang và tính tổng số. Tải toàn bộ rồi lọc sau có thể tạo trang thiếu, tổng số không khớp và xử lý dữ liệu vượt nhu cầu. Với mô hình phức tạp, bộ lọc truy vấn và hàm quyết định từng đối tượng phải được thiết kế đồng bộ, có các ca đối chiếu trên cùng tập dữ liệu giả lập.

Quan hệ giữa hai lớp là: truy vấn giới hạn các tài nguyên có thể xét; chính sách đối tượng kiểm tra đầy đủ tài nguyên được xử lý. Không nên bỏ điều kiện tổ chức trong hàm quyết định chỉ vì truy vấn hiện tại đã có điều kiện đó.

### Quyết định và cập nhật phải dựa trên trạng thái nhất quán

Giữa lúc đọc tài liệu và lúc ghi thay đổi, tài liệu có thể được lưu trữ hoặc chuyển chủ sở hữu theo một quy trình hợp lệ khác. Nếu chỉ kiểm tra một lần rồi ghi về sau, quyết định có thể đã lỗi thời.

Tùy cơ sở dữ liệu và yêu cầu nghiệp vụ, lớp lưu trữ có thể dùng:

- Giao dịch và khóa hàng thích hợp để đọc, đánh giá và ghi trên trạng thái được bảo vệ.
- Kiểm soát đồng thời lạc quan: phiên bản tài liệu tham gia điều kiện cập nhật; nếu phiên bản đổi, tải lại và đánh giá lại trước khi tiếp tục.
- Điều kiện cập nhật bao gồm phạm vi tổ chức và những điều kiện tài nguyên cần thiết, đồng thời kiểm tra kết quả thực sự có đúng một bản ghi được cập nhật.

Các cách này cần được thiết kế cùng cơ chế thu hồi quyền. Khóa hàng tài liệu không tự khóa việc thay đổi vai trò ở một bảng hay dịch vụ khác. Hệ thống phải quy định khi nào việc thu hồi có hiệu lực và cách bảo đảm độ mới của ảnh chụp quyền theo yêu cầu đó.

Không ghi thay đổi, phát sự kiện nghiệp vụ hoặc gửi tác vụ xử lý trước khi quyết định cho phép đã có hiệu lực trong luồng xử lý. Với thao tác nhiều tài nguyên, quy định rõ tất cả cùng thành công hay từng phần được phép; đánh giá đủ các tài nguyên liên quan trước khi tạo tác dụng phụ tương ứng.

## Quản lý vòng đời quyền khi triển khai ứng dụng

### Tổ chức hiện tại phải được xác nhận

Một người có thể là quản lý ở `org-a` nhưng chỉ là người đọc ở `org-b`. `Principal` trong ví dụ đại diện cho **một ngữ cảnh tổ chức**, không phải một gói quyền hợp nhất từ mọi tổ chức của người đó.

Lớp tải thành viên cần kiểm tra người dùng thực sự thuộc tổ chức được chọn và chỉ lấy vai trò, quyền cấp riêng có hiệu lực trong tổ chức đó. Thay đổi tổ chức hiện tại đòi hỏi tạo lại ngữ cảnh chủ thể thích hợp.

### Thu hồi quyền và bộ nhớ đệm

Bộ nhớ đệm quyền cần khóa theo đủ định danh, gồm ít nhất chủ thể và tổ chức; có thể cần thêm phiên bản chính sách hoặc phiên bản cấp quyền. Nếu chỉ khóa theo mã người dùng, dữ liệu quyền giữa các tổ chức có thể bị trộn lẫn về mặt logic.

Nếu quyền được nhúng vào một chứng thực đã ký, chữ ký giúp xác minh nguồn và tính toàn vẹn của dữ liệu nhưng không tự bảo đảm quyền vẫn còn hiệu lực ngay lúc sử dụng. Các thao tác nhạy cảm có thể cần đọc quyền hiện tại, kiểm tra phiên bản hoặc một cơ chế thu hồi phù hợp. Chọn thời gian sống của dữ liệu quyền theo mức chậm thu hồi mà sản phẩm chấp nhận, không chỉ theo mong muốn giảm truy vấn.

### Ai được cấp quyền cũng là một chính sách

Quyền sửa tài liệu không cho phép sửa vai trò. Cấp vai trò, cấp quyền riêng, chuyển quyền sở hữu và thay đổi trạng thái cần hành động quản trị riêng cùng kiểm tra tương ứng. Nếu có thời hạn cấp quyền, ghi rõ phạm vi, người cấp, người nhận và thời điểm hết hiệu lực.

Không để quyền cấp riêng trở thành đường bỏ qua các điều kiện bắt buộc. Trong ví dụ, ngay cả `DELETE_TENANT` cũng không cho phép xóa tài liệu lưu trữ hay tài liệu của tổ chức khác.

### Ghi nhận quyết định vừa đủ

Với thao tác cần kiểm toán, bản ghi có thể gồm mã chủ thể, tổ chức, tài nguyên, hành động, kết quả, mã lý do, phiên bản chính sách và mã tương quan của yêu cầu. Chọn trường theo nhu cầu vận hành và quy định bảo vệ dữ liệu; không ghi thông tin đăng nhập hay nội dung tài liệu chỉ để giải thích một quyết định quyền.

Phân biệt “bị từ chối bởi chính sách” với “không thể tải dữ liệu quyền”. Khi nguồn quyền lỗi, thao tác cần bảo vệ không được tiếp tục như thể đã được cho phép. Lỗi kỹ thuật phải được ghi nhận và ánh xạ phản hồi phù hợp, thay vì bị che hoàn toàn thành một quyết định nghiệp vụ thông thường.

## Các quyết định thiết kế cần ghi rõ với nhóm phát triển

| Quyết định | Mặc định của ví dụ | Điều cần làm rõ khi áp dụng |
| --- | --- | --- |
| Nhiều vai trò | Hợp các quyền được cấp | Có vai trò loại trừ nhau hay không? |
| Quyền cấp riêng | Hợp với quyền từ vai trò | Có hết hạn, phạm vi dự án hay phê duyệt không? |
| Điều kiện bắt buộc | Được ưu tiên trước nhánh cho phép | Quy tắc tổ chức, trạng thái, thời hạn nào luôn phải giữ? |
| Phủ định quyền riêng | Không có trong mô hình | Nếu thêm, phủ định nào thắng và áp dụng ở phạm vi nào? |
| Quyền sở hữu | Một chủ sở hữu cho mỗi tài liệu | Có đồng sở hữu, nhóm hay ủy quyền không? |
| Quản trị tổ chức | Chỉ các quyền liệt kê | Có chính sách riêng cho hành động quản trị dữ liệu không? |
| Quyền còn mới | Do lớp tải quyền chịu trách nhiệm | Thu hồi cần hiệu lực ngay hay được trễ bao lâu? |
| Hành động mới | Bị từ chối cho tới khi có quy tắc | Ai phê duyệt ánh xạ quyền và kiểm thử đi kèm? |

Mô hình “chỉ có các quyền cho phép được hợp lại” khá dễ suy luận. Khi bổ sung bản ghi từ chối riêng, không thể tiếp tục dùng phép hợp đơn giản mà vẫn giữ nguyên ý nghĩa. Cần định nghĩa thứ tự ưu tiên rõ ràng và kiểm thử các trường hợp chồng lấn, thay vì thêm một cờ phủ định rồi xử lý tùy chỗ gọi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi tuyến HTTP hoặc lệnh CLI tự kiểm tra tên vai trò | Trách nhiệm và hành động bị trộn lẫn; khi bảng vai trò đổi, kết quả giữa các điểm gọi không còn thống nhất | Giữ một bảng vai trò sang quyền và một hàm quyết định theo hành động, dùng chung ở lớp nghiệp vụ; đối chiếu kết quả của các adapter với cùng ca chính sách |
| Chỉ so sánh chủ sở hữu rồi cho phép sửa hoặc xóa | Quan hệ sở hữu bị hiểu thành mọi quyền; người chỉ được đọc có thể bị cấp nhầm hành động ghi | Yêu cầu đồng thời quyền `own` đúng hành động và quan hệ sở hữu; kiểm tra ca chủ sở hữu mang vai trò `reader` vẫn không được sửa |
| Xem `tenant_admin` là nhánh cho phép vô điều kiện | Vai trò quản trị bị tách khỏi phạm vi tổ chức và điều kiện lưu trữ đã quy định | Xét tổ chức và trạng thái trước quyền; giữ ca từ chối với quản trị viên khác tổ chức và tài liệu lưu trữ trong ma trận kiểm thử |
| Dùng nguyên trạng trường vai trò hoặc chủ sở hữu do biểu mẫu cung cấp | Dữ liệu mô tả ý định bị coi là dữ liệu có thẩm quyền, khiến quyết định không còn dựa trên hồ sơ đã xác nhận | Xây dựng `Principal` từ nguồn thành viên đáng tin cậy, tải chủ sở hữu từ tài nguyên đã lưu; chỉ cập nhật các trường nội dung được cho phép |
| Lọc tài liệu sau khi phân trang hoặc tính tổng | Quyền trên từng đối tượng không được phản ánh trong truy vấn; số đếm và số phần tử của trang không nhất quán | Áp dụng phạm vi tổ chức và điều kiện sở hữu phù hợp trước phân trang, rồi kiểm tra chính sách đối tượng tại điểm xử lý |
| Tác vụ nền giữ kết quả cho phép hoặc ảnh chụp quyền cũ vô thời hạn | Thu hồi vai trò không làm đối tượng `Principal` đã tạo tự đổi; công việc có thể dùng quyền không còn hiệu lực | Tải lại ngữ cảnh quyền theo quy tắc tại thời điểm thực thi; khóa bộ nhớ đệm theo chủ thể, tổ chức và phiên bản cần thiết, quy định rõ độ trễ thu hồi |
| Không tải được quyền nhưng vẫn tiếp tục thao tác cần bảo vệ | Lỗi hạ tầng bị diễn giải thành cho phép; hệ thống không còn đủ dữ kiện để quyết định | Dừng trước mọi tác dụng phụ, ghi nhận lỗi tải quyền riêng với từ chối nghiệp vụ và ánh xạ phản hồi kỹ thuật theo quy ước ứng dụng |

## Bài thực hành

Mỗi bài là một tình huống độc lập, dùng đúng bảng chính sách và các kiểu dữ liệu của sản phẩm mẫu. Chỉ tạo đối tượng trong bộ nhớ và kiểm tra kết quả mong đợi của hàm thuần; không dùng tài khoản, dữ liệu hay dịch vụ thật. Trừ khi đề ghi khác, các mã định danh đều hợp lệ và không có quyền cấp riêng.

### Bài 1. Phân biệt quyền đọc với quyền sửa của chủ sở hữu

**Đầu vào:** `u-a` đang hoạt động trong `org-a`, chỉ có vai trò `reader`. Tài liệu `doc-a` thuộc `org-a`, chủ sở hữu `u-a`, trạng thái `ACTIVE`.

**Yêu cầu đầu ra:** Lập hai hàng quyết định cho `Action.READ` và `Action.UPDATE`, mỗi hàng gồm `allowed` và `reason`. Viết hai phép kiểm tra kỳ vọng tương ứng; nêu điều kiện còn thiếu để được sửa dù đã là chủ tài liệu.

### Bài 2. Quyền trong tổ chức không đòi hỏi sở hữu

**Đầu vào:** `u-b` đang hoạt động, có vai trò `manager` trong `org-a`. Tài liệu `doc-a` đang `ACTIVE` trong `org-a`, thuộc sở hữu `u-a`.

**Yêu cầu đầu ra:** Lập bảng ba hàng cho đọc, sửa và xóa, có `allowed`, `reason` và quyền được dùng hoặc còn thiếu. Giải thích tại sao không phải chủ tài liệu vẫn được thực hiện một số hành động nhưng không được suy ra quyền xóa.

### Bài 3. Quyền cấp riêng và ngoại lệ tài liệu lưu trữ

**Đầu vào:** `u-a` đang hoạt động trong `org-a`, không có vai trò và chỉ được cấp riêng `Permission.DELETE_OWN`. Tài liệu `doc-a` cùng tổ chức, thuộc sở hữu `u-a`, đang `ARCHIVED`.

**Yêu cầu đầu ra:** Xác định kết quả xóa tài liệu lưu trữ. Tạo thêm một đối tượng tài liệu `ACTIVE` cùng các thuộc tính khác để đối chiếu kết quả xóa và đọc. Đưa ra ba cặp `(allowed, reason)` cùng giải thích về thứ tự xét trạng thái và tính độc lập giữa quyền đọc với quyền xóa. Các phép gọi chỉ đánh giá quyền, không thực hiện xóa.

### Bài 4. Cùng mã người dùng, khác ngữ cảnh tổ chức

**Đầu vào:** Hai hồ sơ thành viên hợp lệ và độc lập của người dùng `u-a`: hồ sơ thứ nhất đang hoạt động với vai trò `tenant_admin` trong `org-b`, hồ sơ thứ hai đang hoạt động với cùng vai trò trong `org-a`. Tài liệu cần xét là `doc-a`, thuộc `org-a`, chủ sở hữu `u-a`, trạng thái `ACTIVE`.

**Yêu cầu đầu ra:** Viết hai ca kiểm tra `Action.READ`, dùng riêng từng hồ sơ. Mỗi ca phải có kết quả và lý do chính xác. Nêu vì sao bộ nhớ đệm chỉ khóa theo `user_id` không biểu diễn được hai ngữ cảnh này. Không tự chuyển tổ chức trên hồ sơ đã tạo hoặc hợp quyền từ hai hồ sơ.

### Bài 5. Thu hồi quyền trước lúc tác vụ nền chạy

**Đầu vào:** Một tác vụ sửa `doc-a` của `u-a` được tạo khi người này có vai trò `editor` trong `org-a`. Trước khi tác vụ thực thi, hồ sơ thành viên đã được đổi hợp lệ xuống `reader`, không có quyền cấp riêng. Khi xét lại, người dùng vẫn hoạt động và tài liệu vẫn `ACTIVE`, cùng tổ chức, cùng chủ sở hữu `u-a`.

**Yêu cầu đầu ra:** Mô tả chuỗi bước từ tải dữ liệu hiện tại đến dừng hoặc tiếp tục công việc. Đưa ra hai kỳ vọng cho `Action.UPDATE` trên ảnh chụp trước và sau thu hồi, kèm mã lý do. Chỉ ra vị trí phải dừng trong luồng hiện tại và dữ liệu cần ghi nhận; không tạo tác vụ hoặc thực hiện cập nhật thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Kết quả là:

| Hành động | `allowed` | `reason` |
| --- | --- | --- |
| `READ` | `True` | `owner_permission` |
| `UPDATE` | `False` | `permission_not_granted` |

Hai phép kiểm tra tương ứng, sau khi đã nhập các kiểu dữ liệu và hàm từ `policy.py`:

```python
principal = Principal("u-a", "org-a", True, frozenset({Role.READER}))
document = Document("doc-a", "org-a", "u-a", DocumentState.ACTIVE)
read_decision = authorize(principal, Action.READ, document)
update_decision = authorize(principal, Action.UPDATE, document)
assert (read_decision.allowed, read_decision.reason) == (True, "owner_permission")
assert (update_decision.allowed, update_decision.reason) == (
    False, "permission_not_granted"
)
```

`reader` chỉ có `READ_OWN`; quan hệ sở hữu đã đúng nhưng còn thiếu `UPDATE_OWN` hoặc `UPDATE_TENANT`. Vì thế quyền đọc không được dùng thay quyền sửa.

**Bài 2.** Bảng quyết định:

| Hành động | `allowed` | `reason` | Quyền liên quan |
| --- | --- | --- | --- |
| `READ` | `True` | `tenant_permission` | Có `READ_TENANT` |
| `UPDATE` | `True` | `tenant_permission` | Có `UPDATE_TENANT` |
| `DELETE` | `False` | `permission_not_granted` | Không có `DELETE_TENANT`, cũng không có nhánh sở hữu hợp lệ |

Quyền phạm vi `tenant` không cần quan hệ sở hữu nhưng vẫn cần cùng tổ chức và trạng thái phù hợp. `manager` không có quyền xóa trong bảng, nên tên vai trò không thể tự bổ sung quyền đó.

**Bài 3.** Ba kỳ vọng là:

| Tài liệu và hành động | `(allowed, reason)` |
| --- | --- |
| `ARCHIVED`, `DELETE` | `(False, "document_read_only")` |
| `ACTIVE`, `DELETE` | `(True, "owner_permission")` |
| `ACTIVE`, `READ` | `(False, "permission_not_granted")` |

Trạng thái chỉ đọc được xét trước nhánh cho phép nên quyền xóa của mình không ghi đè điều kiện này. Đối với tài liệu đang hoạt động, cả quyền `DELETE_OWN` lẫn sở hữu đều có; tuy vậy quyền này không cấp kèm quyền đọc. Việc tách quyền theo hành động giải thích hàng cuối.

**Bài 4.** Với hồ sơ `org-b`, kết quả là `(False, "tenant_mismatch")` dù trùng mã người dùng với chủ tài liệu. Với hồ sơ `org-a`, kết quả là `(True, "tenant_permission")` vì `tenant_admin` có `READ_TENANT`; nhánh quyền tổ chức được xét trước nhánh `own`. Mỗi hồ sơ là ảnh chụp của một tổ chức riêng, nên khóa bộ nhớ đệm phải phân biệt ít nhất `user_id` và `tenant_id`, cùng phiên bản nếu thiết kế thu hồi cần nó. Sở hữu không thay thế ranh giới tổ chức.

**Bài 5.** Luồng phù hợp là: xác định người yêu cầu và tổ chức đã xác nhận → tải thành viên cùng quyền hiện tại → tải trạng thái và chủ sở hữu hiện tại của tài liệu → đánh giá `Action.UPDATE` → dừng nếu bị từ chối, chỉ xử lý ghi nếu được phép với dữ liệu còn nhất quán. Hai kỳ vọng độc lập:

| Ảnh chụp | `(allowed, reason)` |
| --- | --- |
| Trước thu hồi, `editor` | `(True, "owner_permission")` |
| Sau thu hồi, `reader` | `(False, "permission_not_granted")` |

Luồng hiện tại phải dùng ảnh chụp sau thu hồi và dừng trước cập nhật hoặc phát sự kiện nghiệp vụ. Ghi nhận tối thiểu các mã chủ thể, tổ chức, tài nguyên, hành động, kết quả và lý do theo quy định kiểm toán; không ghi thông tin đăng nhập hoặc nội dung tài liệu. Đối tượng ảnh chụp cũ không tự đổi sau thu hồi nên không thể dùng làm bằng chứng quyền hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Xác thực và phân quyền trả lời hai câu hỏi khác nhau như thế nào? Vì sao ẩn nút trên giao diện không thay thế kiểm tra nghiệp vụ?
2. Vì sao mã nghiệp vụ nên hỏi quyền thực hiện hành động thay vì tự kiểm tra tên vai trò ở từng điểm gọi?
3. Trong mô hình mẫu, hợp nhiều vai trò có đồng nghĩa với thứ bậc vai trò hoặc hỗ trợ quyền phủ định không? Điều gì cần được quy định nếu bổ sung phủ định?
4. Một chứng thực được ký hợp lệ có tự chứng minh quyền bên trong vẫn còn hiệu lực ở thời điểm sử dụng không? Vì sao?
5. Vì sao truy vấn danh sách cần lọc quyền trước khi phân trang và tính tổng, trong khi vẫn giữ kiểm tra trên từng tài nguyên?
6. Kiểm soát phiên bản tài liệu có tự bảo đảm ảnh chụp quyền của chủ thể còn mới không? Hai phần này cần được phối hợp thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác thực xác định danh tính đáng tin cậy; phân quyền quyết định danh tính đó được làm gì trên đối tượng cụ thể. Giao diện chỉ hỗ trợ hiển thị, còn lớp nghiệp vụ mới có đủ ngữ cảnh tài nguyên và phải kiểm tra trước mọi tác dụng phụ.
2. Quyền diễn đạt hợp đồng hành động rõ hơn tên nhóm trách nhiệm. Một chính sách chung giúp thay đổi ánh xạ vai trò một nơi mà vẫn giữ kết quả nhất quán giữa web, CLI và tiến trình nền.
3. Không. Mẫu chỉ hợp các quyền cho phép đã liệt kê, không suy ra vai trò cấp cao hay bản ghi từ chối. Nếu thêm phủ định, cần quy định phạm vi và thứ tự ưu tiên khi các bản ghi chồng lấn, rồi kiểm thử riêng; phép hợp tập hợp đơn thuần không biểu diễn được quy tắc đó.
4. Không. Chữ ký xác minh nguồn và tính toàn vẹn, không phản ánh mọi thay đổi quyền sau lúc phát hành. Hệ thống phải chọn cách đọc quyền hiện tại, kiểm tra phiên bản hoặc thu hồi theo độ trễ sản phẩm chấp nhận.
5. Lọc trước giúp mỗi trang và tổng số chỉ phản ánh phạm vi được phép, thay vì lấy dữ liệu vượt nhu cầu rồi loại bỏ. Kiểm tra đối tượng vẫn cần để xác nhận đầy đủ trạng thái và điều kiện của tài nguyên được thao tác, không phụ thuộc một truy vấn gọi trước đó.
6. Không. Phiên bản tài liệu chỉ phát hiện thay đổi của tài nguyên, còn vai trò có thể đổi ở nguồn dữ liệu khác. Luồng ghi phải giữ tính nhất quán của tài liệu đồng thời áp dụng quy tắc độ mới và thu hồi của nguồn quyền; khi dữ liệu cần thiết đổi, tải lại và đánh giá lại theo thiết kế.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng vai trò liệt kê tường minh từng quyền; hành động mới chưa được khai báo bị từ chối thay vì tự cấp cho quản trị viên.
- [ ] `Principal` chỉ chứa thành viên và quyền còn hiệu lực của đúng tổ chức đã xác nhận, không hợp quyền từ nhiều tổ chức.
- [ ] Dữ liệu chủ sở hữu và trạng thái được tải từ tài nguyên đáng tin cậy, không lấy nguyên trạng từ các trường nhập của người dùng.
- [ ] Các ca không có danh tính, không hoạt động và khác tổ chức đều nhận kết quả từ chối mong đợi.
- [ ] Kiểm thử phân biệt có quyền `own` nhưng không sở hữu, có sở hữu nhưng thiếu quyền và có quyền `tenant` đúng phạm vi.
- [ ] Tài liệu lưu trữ vẫn từ chối sửa hoặc xóa với mọi vai trò; trạng thái chưa nhận diện không được mặc định cho phép.
- [ ] Mọi đường web, CLI và tác vụ nền đều kiểm tra trước khi tạo tác dụng phụ; công việc nền dùng quyền theo quy tắc tại thời điểm thực thi.
- [ ] Bộ lọc danh sách dùng cùng phạm vi tổ chức và sở hữu trước phân trang, tính tổng; kết quả được đối chiếu với chính sách đối tượng trên dữ liệu giả lập.
- [ ] Thiết kế ghi xác định cách phát hiện thay đổi tài nguyên và cách giữ quyền đủ mới; khi không tải được quyền thì không tiếp tục thao tác cần bảo vệ.
- [ ] Ma trận kiểm thử có cả cho phép và từ chối, gồm quyền cấp riêng và ảnh chụp sau thu hồi; mã lý do nội bộ không bị trả nguyên trạng ra phản hồi công khai.

## Tổng kết

Vai trò giúp quản lý nhóm trách nhiệm, quyền cụ thể diễn đạt thao tác được cấp, còn sở hữu xác định quan hệ với từng đối tượng. Một chính sách ứng dụng Python đáng tin cậy cần kết hợp cả ba với ranh giới tổ chức và điều kiện nghiệp vụ.

Giữ quyết định ở một nơi dễ kiểm thử, mặc định từ chối, không dành lối tắt ngầm cho quản trị viên, và gọi chính sách tại mọi đường thực hiện nghiệp vụ. Khi tích hợp cơ sở dữ liệu, API và tác vụ nền, phải bảo đảm dữ liệu dùng để quyết định vừa đúng nguồn vừa đủ mới, rồi mới tạo tác dụng phụ.

## Tài liệu tham khảo

- [NIST CSRC: Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control)  
  Tra cứu mô hình người dùng, vai trò và quyền cùng các tài liệu nền tảng RBAC; đây là trang dự án lưu trữ, dùng cho khái niệm chứ không coi là hướng dẫn triển khai được cập nhật liên tục.
- [NIST SP 800-162: Guide to Attribute Based Access Control Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)  
  Tra cứu cách dùng thuộc tính chủ thể, đối tượng, hành động và điều kiện để diễn đạt chính sách; hữu ích khi kết hợp tổ chức, trạng thái và quan hệ sở hữu với vai trò.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)  
  Đối chiếu nguyên tắc quyền tối thiểu, mặc định từ chối, vị trí kiểm tra quyền, xử lý từ chối và kiểm thử chính sách.
- [Python: unittest — Unit testing framework](https://docs.python.org/3/library/unittest.html)  
  Tra cứu `TestCase`, `subTest` và các phép khẳng định để tổ chức ma trận quyết định trong bộ nhớ như sản phẩm mẫu.
