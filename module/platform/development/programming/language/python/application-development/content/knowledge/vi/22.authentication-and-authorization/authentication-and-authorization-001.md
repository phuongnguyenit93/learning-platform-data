# Lập ma trận quyền nghiệp vụ theo vai trò, hành động, quyền sở hữu và trạng thái tài nguyên

> **Trọng tâm bài học:** Chuyển yêu cầu nghiệp vụ thành ma trận quyền kết hợp vai trò, hành động, quyền sở hữu và trạng thái tài nguyên. **Nguyên tắc cốt lõi:** Mặc định từ chối; chỉ cho phép khi ngữ cảnh tin cậy đáp ứng tất cả ràng buộc bắt buộc và khớp đầy đủ một quy tắc cho phép.

## Mục tiêu học tập

- Phân biệt xác thực danh tính với quyết định phân quyền trên một tài nguyên cụ thể.
- Lập ma trận quyền có đủ bốn chiều và chỉ rõ điều kiện cùng tổ chức, nhiều vai trò và phân tách nhiệm vụ.
- Hiện thực bộ đánh giá Python mặc định từ chối, trả được mã quy tắc cho các quyết định cho phép.
- Kiểm chứng các nhánh cho phép, từ chối và xung đột phiên bản bằng đối tượng giả lập trong tiến trình.
- Xác định nơi thực thi kiểm tra quyền nhất quán cho CLI, API và tác vụ nền.

## Bối cảnh và phạm vi

Một ứng dụng Python không thể quyết định quyền chỉ bằng câu hỏi “người dùng có vai trò quản lý không?”. Cùng một người có thể được xem một tài liệu đã công bố, được sửa bản nháp của mình nhưng không được sửa bản nháp của đồng nghiệp, và không được tự duyệt tài liệu của mình dù có vai trò duyệt. Trạng thái tài khoản, phạm vi tổ chức và trạng thái tài nguyên đều tham gia vào quyết định đó.

Bài học này xây dựng một ma trận quyền có thể chuyển thành chính sách Python dùng chung cho công cụ dòng lệnh, API, dịch vụ web và tác vụ nền. Trọng tâm là các kiểm tra quyền hợp lệ ở phía ứng dụng, mặc định từ chối và kiểm thử bằng dữ liệu giả lập trong bộ nhớ. Không cần máy chủ, cơ sở dữ liệu, tài khoản hay kết nối mạng để theo dõi ví dụ.

## Từ yêu cầu nghiệp vụ đến câu hỏi cấp quyền

### Xác thực không thay thế phân quyền

- **Xác thực** xác định chủ thể đang thực hiện yêu cầu. Kết quả có thể là danh tính người dùng hoặc tài khoản dịch vụ đã được hệ thống xác minh.
- **Phân quyền** quyết định chủ thể ấy có được thực hiện một hành động cụ thể trên một tài nguyên cụ thể trong ngữ cảnh hiện tại hay không.

Một danh tính đã xác thực vẫn có thể không được phép làm việc đang yêu cầu. Ngược lại, không được lấy trường `user_id`, `role` hay `organization_id` do giao diện gửi lên làm bằng chứng rằng người dùng có quyền tương ứng. Ứng dụng phải tạo ngữ cảnh danh tính từ nguồn tin cậy, sau đó kiểm tra lại tài nguyên do chính ứng dụng tải được.

Có thể mô tả quyết định như sau:

```text
cho phép = danh tính hợp lệ
           VÀ tài khoản đang hoạt động
           VÀ thuộc đúng phạm vi tổ chức
           VÀ thỏa các ràng buộc bắt buộc
           VÀ tồn tại một quy tắc cho phép khớp đủ điều kiện

không chứng minh được các điều kiện trên → từ chối
```

Bốn chiều của ma trận giải quyết những câu hỏi khác nhau:

| Chiều | Câu hỏi | Ví dụ trong bài |
|---|---|---|
| Vai trò | Chủ thể được giao trách nhiệm gì? | Người đọc, tác giả, người duyệt |
| Hành động | Chủ thể muốn làm gì về nghiệp vụ? | Xem, sửa, gửi duyệt, duyệt, trả lại, lưu trữ |
| Quyền sở hữu | Quan hệ giữa chủ thể và tài nguyên là gì? | Chính chủ, không phải chính chủ, không hạn chế theo chủ sở hữu |
| Trạng thái | Tài nguyên hiện đang ở bước nào? | Nháp, chờ duyệt, đã công bố, đã lưu trữ |

Vai trò là nền tảng của kiểm soát theo vai trò, thường gọi là RBAC. Khi xét thêm thuộc tính của chủ thể, tài nguyên và quan hệ sở hữu, chính sách không còn là một bảng vai trò đơn giản. Không cần tạo một vai trò mới cho từng tổ hợp, chẳng hạn “tác giả-sở-hữu-nháp”; nên giữ vai trò ổn định và biểu diễn điều kiện riêng.

## Tình huống: quy trình duyệt tài liệu nội bộ

Xét ứng dụng quản lý tài liệu của nhiều tổ chức. Trong mô hình tối giản này, một danh tính làm việc trong một tổ chức tại một thời điểm. Mỗi tài liệu có một tổ chức, một chủ sở hữu, một trạng thái và một số phiên bản.

### Quy ước vai trò và dữ liệu

| Giá trị trong mã | Ý nghĩa |
|---|---|
| `READER` | Người đọc tài liệu đã công bố |
| `AUTHOR` | Tác giả có thể sửa và gửi duyệt tài liệu do mình sở hữu |
| `APPROVER` | Người duyệt có thể xem tài liệu của tổ chức, duyệt hoặc trả lại tài liệu của người khác và lưu trữ tài liệu đã công bố |

Một người có thể có nhiều vai trò. Vai trò `APPROVER` không tự động bao gồm `AUTHOR`; nếu người duyệt cũng cần soạn tài liệu, họ phải được cấp cả hai. Mỗi vai trò được nêu rõ quyền xem thay vì dựa vào một hệ thống kế thừa ngầm.

Các giả định nghiệp vụ được cố định cho bài này:

1. Tài khoản phải hoạt động và có ít nhất một vai trò hợp lệ.
2. Chủ thể và tài liệu phải thuộc cùng tổ chức. Quyền sở hữu không thay thế điều kiện cùng tổ chức.
3. Quyền sở hữu được xác định bằng `actor.user_id == document.owner_id`, không suy ra từ người chỉnh sửa gần nhất hay người tạo yêu cầu.
4. Không cho phép tự duyệt hoặc tự trả lại tài liệu của mình, kể cả khi có nhiều vai trò. Đây là ràng buộc phân tách nhiệm vụ của tình huống.
5. Bài này không cung cấp hành động tạo mới, chuyển chủ sở hữu, đổi tổ chức, cấp vai trò hoặc xóa tài liệu. Không suy ra quyền cho những hành động chưa được mô tả.
6. `ARCHIVED` có nghĩa là ngừng công bố, không có nghĩa xóa dữ liệu. Tác giả vẫn xem được tài liệu của mình và người duyệt vẫn xem được tài liệu trong tổ chức.

Ở hệ thống có nhiều thành viên theo từng tổ chức, cần tra vai trò theo cặp `(user_id, organization_id)`. Danh sách vai trò của một tổ chức không phải quyền toàn cục của danh tính ấy.

### Tên hành động và trạng thái phải có nghĩa rõ ràng

| Hành động | Ý nghĩa | Có đổi trạng thái không? |
|---|---|---|
| `READ` | Xem nội dung một tài liệu | Không |
| `EDIT` | Sửa các trường nội dung được phép | Không, vẫn là bản nháp |
| `SUBMIT` | Gửi bản nháp vào hàng chờ duyệt | `DRAFT` → `IN_REVIEW` |
| `APPROVE` | Duyệt và công bố | `IN_REVIEW` → `PUBLISHED` |
| `RETURN` | Trả tài liệu để tác giả sửa tiếp | `IN_REVIEW` → `DRAFT` |
| `ARCHIVE` | Ngừng công bố và lưu trữ | `PUBLISHED` → `ARCHIVED` |

```mermaid
flowchart LR
    D["DRAFT"] --> S{"SUBMIT được phép?"}
    S -->|Có| R["IN_REVIEW"]
    R --> A{"APPROVE được phép?"}
    A -->|Có| P["PUBLISHED"]
    P --> C{"ARCHIVE được phép?"}
    C -->|Có| X["ARCHIVED"]
    R --> T{"RETURN được phép?"}
    T -->|Có| D
    S -->|Không| N["Từ chối; giữ nguyên tài liệu"]
    A -->|Không| N
    C -->|Không| N
    T -->|Không| N
```

Sơ đồ mô tả các chuyển trạng thái khi hành động được cấp quyền; nhánh “Không” không thay đổi tài liệu. Mỗi nút quyết định kiểm tra vai trò, sở hữu, trạng thái nguồn và phạm vi tổ chức. Việc tài nguyên đang chờ duyệt không đồng nghĩa mọi người đều được duyệt.

## Ma trận quyền có thể triển khai

Trong bảng dưới đây:

- “Mọi trạng thái” chỉ gồm bốn trạng thái đã định nghĩa, không bao gồm trạng thái mới được thêm trong tương lai.
- “Bất kỳ” chỉ nói về quan hệ sở hữu; không nới lỏng điều kiện cùng tổ chức.
- Một dòng là một quy tắc cho phép. Nếu không có dòng khớp, kết quả là từ chối.
- Các ràng buộc bắt buộc phía trên được kiểm tra trước khi xét các dòng cho phép.

| Mã | Vai trò | Hành động | Quan hệ sở hữu | Trạng thái hiện tại | Kết quả khi đủ điều kiện |
|---|---|---|---|---|---|
| R01 | `READER` | `READ` | Bất kỳ | `PUBLISHED` | Cho xem |
| R02 | `AUTHOR` | `READ` | Chính chủ | Mọi trạng thái | Cho xem |
| R03 | `AUTHOR` | `READ` | Bất kỳ | `PUBLISHED` | Cho xem |
| R04 | `AUTHOR` | `EDIT` | Chính chủ | `DRAFT` | Cho sửa nội dung |
| R05 | `AUTHOR` | `SUBMIT` | Chính chủ | `DRAFT` | Cho gửi duyệt |
| R06 | `APPROVER` | `READ` | Bất kỳ | Mọi trạng thái | Cho xem |
| R07 | `APPROVER` | `APPROVE` | Không phải chính chủ | `IN_REVIEW` | Cho duyệt và công bố |
| R08 | `APPROVER` | `RETURN` | Không phải chính chủ | `IN_REVIEW` | Cho trả về nháp |
| R09 | `APPROVER` | `ARCHIVE` | Bất kỳ | `PUBLISHED` | Cho lưu trữ |

Không có dòng cho phép `READER + EDIT`, `AUTHOR + EDIT + không chính chủ` hoặc `APPROVER + EDIT` khi người duyệt không đồng thời có vai trò tác giả. Đây là các trường hợp từ chối theo mặc định, không cần liệt kê vô hạn các dòng cấm.

### Cách đọc một quyết định

Giả sử tài liệu thuộc tổ chức `org-a`, chủ sở hữu là `user-a`:

- `user-a` có vai trò `AUTHOR`, tài liệu là `DRAFT`: được sửa theo R04.
- `user-a` có vai trò `AUTHOR`, tài liệu là `IN_REVIEW`: vẫn được xem theo R02 nhưng không được sửa. Tác giả chờ quyết định của người duyệt.
- `user-b` có vai trò `APPROVER`, tài liệu là `IN_REVIEW`, cùng tổ chức: được duyệt theo R07.
- `user-a` có cả `AUTHOR` và `APPROVER`: vẫn không được tự duyệt tài liệu này vì ràng buộc phân tách nhiệm vụ được xét trước.
- Người đọc cùng tổ chức chỉ xem được khi tài liệu đã `PUBLISHED`; khi đã `ARCHIVED` thì không còn dòng cho phép tương ứng.

Với nhiều vai trò, bài này dùng phép hợp các dòng cho phép **sau khi** mọi ràng buộc bắt buộc đã đạt. Không dùng thứ tự vai trò hay một phép kiểm tra “vai trò lớn nhất”. Việc thêm một vai trò không được vô hiệu hóa điều kiện phạm vi tổ chức hoặc điều kiện không tự duyệt.

### Khi nào cần tách thêm một hành động?

`EDIT` chỉ cho thay đổi nội dung trong bản nháp. Nó không bao gồm đổi chủ sở hữu, trạng thái, tổ chức hoặc quyền truy cập. Nếu sản phẩm cần các thao tác ấy, hãy định nghĩa hành động, điều kiện và dòng ma trận riêng trước khi triển khai. Tương tự, quyền đọc nội dung không tự động cho phép xuất hàng loạt hay xem trường dữ liệu hạn chế.

## Sản phẩm mẫu: chính sách duyệt tài liệu bằng Python thuần

Ví dụ dưới đây dành cho Python 3.10 trở lên, chỉ dùng thư viện chuẩn. Các lớp và hàm không mở tệp, gọi mạng hay truy cập cơ sở dữ liệu. Có thể đặt các khối mã của phần hiện thực và kiểm thử vào cùng một mô-đun khi thực hành.

Đầu vào của kịch bản là tài liệu `doc-1`, thuộc `org-a`, do `user-a` sở hữu, ở `DRAFT`, phiên bản 1. Tác giả `user-a` gửi duyệt; người duyệt `user-b` cùng tổ chức công bố; người đọc `user-r` xem bản công bố. Sản phẩm đầu ra gồm ma trận R01–R09, bộ đánh giá không có tác dụng phụ, hàm chuyển trạng thái tạo phiên bản mới và bộ kiểm thử trong bộ nhớ. Nhánh biên là người có cả hai vai trò vẫn không được tự duyệt; phiên bản cũ cũng không được ghi tiếp.

### Mô hình và danh sách quy tắc

Dùng enum để làm rõ tập giá trị, dataclass bất biến để tránh thay đổi ngữ cảnh trong lúc đánh giá, và mã quy tắc để đối chiếu với bảng nghiệp vụ. “Bất biến” ở đây là tính chất của đối tượng trong ví dụ, không phải cơ chế thay thế kiểm soát cập nhật ở cơ sở dữ liệu.

```python
from dataclasses import dataclass, replace
from enum import Enum


class Role(Enum):
    READER = "reader"
    AUTHOR = "author"
    APPROVER = "approver"


class Action(Enum):
    READ = "read"
    EDIT = "edit"
    SUBMIT = "submit"
    APPROVE = "approve"
    RETURN = "return"
    ARCHIVE = "archive"


class State(Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Ownership(Enum):
    ANY = "any"
    SELF = "self"
    OTHER = "other"


@dataclass(frozen=True)
class Principal:
    user_id: str
    organization_id: str
    roles: frozenset[Role]
    active: bool = True


@dataclass(frozen=True)
class Document:
    document_id: str
    organization_id: str
    owner_id: str
    state: State
    version: int


@dataclass(frozen=True)
class Rule:
    rule_id: str
    role: Role
    action: Action
    ownership: Ownership
    states: frozenset[State]


@dataclass(frozen=True)
class Decision:
    allowed: bool
    code: str
    rule_id: str | None = None


# Liệt kê tường minh để trạng thái mới không tự có quyền đọc.
ALL_CURRENT_STATES = frozenset({
    State.DRAFT,
    State.IN_REVIEW,
    State.PUBLISHED,
    State.ARCHIVED,
})
DRAFT_ONLY = frozenset({State.DRAFT})
REVIEW_ONLY = frozenset({State.IN_REVIEW})
PUBLISHED_ONLY = frozenset({State.PUBLISHED})

RULES = (
    Rule("R01", Role.READER, Action.READ,
         Ownership.ANY, PUBLISHED_ONLY),
    Rule("R02", Role.AUTHOR, Action.READ,
         Ownership.SELF, ALL_CURRENT_STATES),
    Rule("R03", Role.AUTHOR, Action.READ,
         Ownership.ANY, PUBLISHED_ONLY),
    Rule("R04", Role.AUTHOR, Action.EDIT,
         Ownership.SELF, DRAFT_ONLY),
    Rule("R05", Role.AUTHOR, Action.SUBMIT,
         Ownership.SELF, DRAFT_ONLY),
    Rule("R06", Role.APPROVER, Action.READ,
         Ownership.ANY, ALL_CURRENT_STATES),
    Rule("R07", Role.APPROVER, Action.APPROVE,
         Ownership.OTHER, REVIEW_ONLY),
    Rule("R08", Role.APPROVER, Action.RETURN,
         Ownership.OTHER, REVIEW_ONLY),
    Rule("R09", Role.APPROVER, Action.ARCHIVE,
         Ownership.ANY, PUBLISHED_ONLY),
)
```

Không dùng một số như `role_level >= 2`: vai trò tác giả và người duyệt có trách nhiệm khác nhau, không phải hai nấc của cùng một thang quyền. Danh sách `RULES` cũng không chứa một dòng cho phép mọi hành động dành riêng cho người quản lý.

### Bộ đánh giá mặc định từ chối

`authorize` nhận các đối tượng miền đã được dựng từ nguồn tin cậy. Kiểm tra kiểu trong hàm giúp từ chối các giá trị không được mô hình hỗ trợ; nó không có chức năng xác thực người dùng, giải mã phiên đăng nhập hay xác minh chứng thực.

```python
def ownership_matches(
    requirement: Ownership,
    actor: Principal,
    document: Document,
) -> bool:
    if requirement is Ownership.ANY:
        return True
    if requirement is Ownership.SELF:
        return actor.user_id == document.owner_id
    if requirement is Ownership.OTHER:
        return actor.user_id != document.owner_id
    return False


def authorize(
    actor: Principal | None,
    action: Action,
    document: Document,
) -> Decision:
    if actor is None:
        return Decision(False, "AUTHENTICATION_REQUIRED")
    if not isinstance(actor, Principal):
        return Decision(False, "INVALID_PRINCIPAL")
    if actor.active is not True:
        return Decision(False, "INACTIVE_ACCOUNT")
    if not actor.user_id or not actor.organization_id:
        return Decision(False, "INVALID_PRINCIPAL")
    if not isinstance(actor.roles, frozenset) or not actor.roles:
        return Decision(False, "INVALID_ROLES")
    if any(not isinstance(role, Role) for role in actor.roles):
        return Decision(False, "INVALID_ROLES")

    if not isinstance(document, Document):
        return Decision(False, "INVALID_RESOURCE")
    if not document.document_id or not document.owner_id:
        return Decision(False, "INVALID_RESOURCE")
    if not isinstance(action, Action):
        return Decision(False, "UNKNOWN_ACTION")
    if not isinstance(document.state, State):
        return Decision(False, "UNKNOWN_STATE")
    if actor.organization_id != document.organization_id:
        return Decision(False, "OUTSIDE_ORGANIZATION")

    # Ràng buộc bắt buộc áp dụng cho mọi vai trò và mọi dòng cho phép.
    if (
        action in {Action.APPROVE, Action.RETURN}
        and actor.user_id == document.owner_id
    ):
        return Decision(False, "SEPARATION_OF_DUTIES")

    for rule in RULES:
        if (
            rule.role in actor.roles
            and rule.action is action
            and document.state in rule.states
            and ownership_matches(rule.ownership, actor, document)
        ):
            return Decision(True, "ALLOWED", rule.rule_id)

    return Decision(False, "NO_MATCHING_RULE")
```

Hàm chỉ trả về quyết định, không sửa tài liệu và không thực hiện hành động thay người gọi. Mỗi quy tắc phải khớp **đồng thời** vai trò, hành động, trạng thái và quan hệ sở hữu. Nhiều quy tắc có thể cùng cho phép đọc một tài liệu đã công bố; mã dòng đầu tiên chỉ giúp giải thích quyết định, không làm quyền mạnh hơn.

Khi thêm một giá trị enum mới, cần xem lại ma trận và quy tắc tương ứng. Hành động mới chưa có quy tắc sẽ bị từ chối. Trạng thái mới chưa nằm trong các tập trạng thái cũng không được tự động cấp quyền.

### Gắn kiểm tra quyền với chuyển trạng thái

Cấp quyền xong không có nghĩa có thể cập nhật một trạng thái tùy ý. Hàm chuyển trạng thái dưới đây chỉ thực hiện bốn hành động đã định nghĩa và vẫn gọi lại cùng một chính sách. Số phiên bản giúp minh họa yêu cầu xử lý dữ liệu đã thay đổi; ví dụ này chỉ thao tác với đối tượng trong bộ nhớ.

```python
NEXT_STATE = {
    Action.SUBMIT: State.IN_REVIEW,
    Action.APPROVE: State.PUBLISHED,
    Action.RETURN: State.DRAFT,
    Action.ARCHIVE: State.ARCHIVED,
}


class PermissionDenied(Exception):
    pass


class VersionConflict(Exception):
    pass


def transition_document(
    actor: Principal | None,
    document: Document,
    action: Action,
    *,
    expected_version: int,
) -> Document:
    decision = authorize(actor, action, document)
    if not decision.allowed:
        raise PermissionDenied("Không được phép thực hiện hành động này")

    if action not in NEXT_STATE:
        raise ValueError("Hành động này không phải chuyển trạng thái")
    if expected_version != document.version:
        raise VersionConflict("Tài liệu đã thay đổi, cần tải lại dữ liệu")

    return replace(
        document,
        state=NEXT_STATE[action],
        version=document.version + 1,
    )
```

`READ` và `EDIT` không thuộc hàm chuyển trạng thái. Một hàm sửa nội dung riêng phải kiểm tra `Action.EDIT` trên tài liệu hiện tại, chỉ cập nhật danh sách trường cho phép, và áp dụng cơ chế kiểm soát phiên bản tương ứng. Không nhận cả đối tượng tài liệu từ phía giao diện rồi ghi đè toàn bộ các trường.

Trong cơ sở dữ liệu thật, so sánh phiên bản bằng một câu `if` trong Python chưa ngăn được cập nhật đồng thời. Việc tải trạng thái đáng tin cậy, kiểm tra quyền, kiểm tra chuyển trạng thái và ghi thay đổi phải nằm trong cơ chế nhất quán phù hợp, chẳng hạn giao dịch có khóa hoặc cập nhật có điều kiện theo phiên bản. Nếu cập nhật không thành công vì phiên bản đã đổi, phải tải lại và đánh giá lại quyền với trạng thái mới.

### Kịch bản đầu-cuối và đầu ra mong đợi

Đặt khối sau ngay dưới định nghĩa `transition_document`, trước khối kiểm thử, trong cùng mô-đun. Đây là luồng nghiệp vụ nội bộ với dữ liệu giả lập, không nhận danh tính từ mạng hoặc giao diện:

```python
def demonstrate_workflow() -> None:
    author = Principal("user-a", "org-a", frozenset({Role.AUTHOR}))
    approver = Principal("user-b", "org-a", frozenset({Role.APPROVER}))
    reader = Principal("user-r", "org-a", frozenset({Role.READER}))
    draft = Document("doc-1", "org-a", "user-a", State.DRAFT, 1)

    review = transition_document(
        author, draft, Action.SUBMIT, expected_version=1,
    )
    dual_role = replace(
        author, roles=frozenset({Role.AUTHOR, Role.APPROVER}),
    )
    self_approval = authorize(dual_role, Action.APPROVE, review)
    assert not self_approval.allowed
    assert self_approval.code == "SEPARATION_OF_DUTIES"
    print("Tự duyệt:", self_approval.code)

    try:
        transition_document(
            approver, review, Action.APPROVE, expected_version=1,
        )
    except VersionConflict:
        print("Phiên bản cũ: VERSION_CONFLICT")
    else:
        raise AssertionError("Phải phát hiện phiên bản cũ")

    published = transition_document(
        approver, review, Action.APPROVE, expected_version=2,
    )
    read_decision = authorize(reader, Action.READ, published)
    assert read_decision.allowed and read_decision.rule_id == "R01"
    assert draft.state is State.DRAFT and draft.version == 1
    assert review.state is State.IN_REVIEW and review.version == 2
    print("Công bố:", published.state.value, published.version)
    print("Người đọc:", read_decision.code, read_decision.rule_id)


demonstrate_workflow()
```

Đầu ra mong đợi khi gọi hàm minh họa:

```text
Tự duyệt: SEPARATION_OF_DUTIES
Phiên bản cũ: VERSION_CONFLICT
Công bố: published 3
Người đọc: ALLOWED R01
```

Các lựa chọn thiết kế đáng chú ý:

1. **Tách quyết định khỏi thực thi:** `authorize` trả `Decision` để CLI, API và kiểm thử dùng chung, trong khi `transition_document` luôn chặn quyết định từ chối trước khi tạo trạng thái mới.
2. **Áp dụng ràng buộc trước phép hợp vai trò:** tài khoản ngừng hoạt động, khác tổ chức hoặc tự duyệt bị từ chối trước vòng lặp quy tắc, nên thêm vai trò không gỡ bỏ ràng buộc bắt buộc.
3. **Liệt kê hành động và trạng thái tường minh:** `RULES` không tự mở rộng theo enum, còn `NEXT_STATE` chỉ chứa chuyển trạng thái đã thiết kế. Điều này buộc thay đổi nghiệp vụ phải được xem xét thay vì tự sinh quyền.
4. **Giữ đối tượng cũ và kiểm tra phiên bản:** kết quả thành công là đối tượng mới, giúp đối chiếu trước/sau. Ở nhánh phiên bản cũ, không có kết quả cập nhật; hệ thống lưu trữ thật vẫn phải bảo đảm tính nguyên tử như đã nêu trên.

## Kiểm thử bằng các đối tượng giả lập trong tiến trình

Ma trận là nguồn tạo ca kiểm thử. Mỗi dòng cần ít nhất một ca cho phép, cùng các ca thay đổi từng điều kiện quan trọng: vai trò, sở hữu, trạng thái, tổ chức và tình trạng hoạt động. Không chỉ kiểm tra rằng “người duyệt làm được”. Cũng cần kiểm tra rằng người ấy chỉ làm được đúng thao tác và đúng trạng thái.

Bộ kiểm thử sau sử dụng các lớp và hàm ở trên. Mọi mã định danh đều là nhãn giả lập, không đại diện cho tài khoản hay dịch vụ thật.

```python
import unittest


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.reader = Principal(
            "user-r", "org-a", frozenset({Role.READER})
        )
        self.author = Principal(
            "user-a", "org-a", frozenset({Role.AUTHOR})
        )
        self.approver = Principal(
            "user-b", "org-a", frozenset({Role.APPROVER})
        )
        self.draft = Document(
            "doc-1", "org-a", "user-a", State.DRAFT, version=1
        )
        self.review = replace(
            self.draft, state=State.IN_REVIEW, version=2
        )
        self.published = replace(
            self.draft, state=State.PUBLISHED, version=3
        )
        self.archived = replace(
            self.draft, state=State.ARCHIVED, version=4
        )

    def test_each_allow_rule(self):
        cases = [
            ("R01", self.reader, Action.READ, self.published),
            ("R02", self.author, Action.READ, self.draft),
            ("R03", self.author, Action.READ,
             replace(self.published, owner_id="user-c")),
            ("R04", self.author, Action.EDIT, self.draft),
            ("R05", self.author, Action.SUBMIT, self.draft),
            ("R06", self.approver, Action.READ, self.review),
            ("R07", self.approver, Action.APPROVE, self.review),
            ("R08", self.approver, Action.RETURN, self.review),
            ("R09", self.approver, Action.ARCHIVE, self.published),
        ]
        for rule_id, actor, action, document in cases:
            with self.subTest(rule=rule_id):
                decision = authorize(actor, action, document)
                self.assertTrue(decision.allowed)
                self.assertEqual(decision.rule_id, rule_id)

    def test_missing_conditions_are_denied(self):
        author_and_approver = replace(
            self.author,
            roles=frozenset({Role.AUTHOR, Role.APPROVER}),
        )
        cases = [
            ("chua_xac_thuc", None, Action.READ, self.published),
            ("tai_khoan_ngung_hoat_dong",
             replace(self.approver, active=False),
             Action.APPROVE, self.review),
            ("khac_to_chuc",
             replace(self.approver, organization_id="org-b"),
             Action.APPROVE, self.review),
            ("khong_co_vai_tro",
             replace(self.author, roles=frozenset()),
             Action.EDIT, self.draft),
            ("nguoi_doc_khong_sua", self.reader,
             Action.EDIT, self.draft),
            ("tac_gia_khong_so_huu", self.author, Action.EDIT,
             replace(self.draft, owner_id="user-c")),
            ("tac_gia_khong_sua_khi_cho_duyet", self.author,
             Action.EDIT, self.review),
            ("nguoi_duyet_khong_mac_nhien_la_tac_gia",
             self.approver, Action.EDIT,
             replace(self.draft, owner_id="user-b")),
            ("khong_duyet_ban_nhap", self.approver,
             Action.APPROVE, self.draft),
            ("khong_tu_duyet", author_and_approver,
             Action.APPROVE, self.review),
            ("khong_tu_tra_lai", author_and_approver,
             Action.RETURN, self.review),
            ("nguoi_doc_khong_xem_luu_tru", self.reader,
             Action.READ, self.archived),
        ]
        for label, actor, action, document in cases:
            with self.subTest(case=label):
                self.assertFalse(authorize(actor, action, document).allowed)

    def test_unsupported_values_are_denied(self):
        # Cố ý đưa giá trị ngoài mô hình vào kiểm thử thời gian chạy.
        self.assertFalse(
            authorize(self.author, "edit", self.draft).allowed
        )
        self.assertFalse(
            authorize(
                self.author, Action.EDIT,
                replace(self.draft, state="unknown"),
            ).allowed
        )
        self.assertFalse(
            authorize(
                replace(self.author, roles=frozenset({"unknown"})),
                Action.EDIT, self.draft,
            ).allowed
        )

    def test_transition_produces_a_new_version(self):
        result = transition_document(
            self.approver, self.review, Action.APPROVE,
            expected_version=2,
        )
        self.assertEqual(result.state, State.PUBLISHED)
        self.assertEqual(result.version, 3)
        self.assertEqual(self.review.state, State.IN_REVIEW)
        self.assertEqual(self.review.version, 2)

    def test_transition_requires_permission_and_current_version(self):
        with self.assertRaises(PermissionDenied):
            transition_document(
                self.reader, self.review, Action.APPROVE,
                expected_version=2,
            )
        with self.assertRaises(VersionConflict):
            transition_document(
                self.approver, self.review, Action.APPROVE,
                expected_version=1,
            )


if __name__ == "__main__":
    unittest.main()
```

Kết quả mong đợi là các kiểm thử đều đạt. Các ca giá trị ngoài mô hình cố ý không khớp chú thích kiểu để kiểm tra nhánh từ chối ở thời gian chạy; chú thích kiểu tự nó không xác thực dữ liệu. Bộ kiểm thử này minh họa cách đối chiếu ma trận, không chứng minh toàn bộ hệ thống lưu trữ, đăng nhập hoặc triển khai đã an toàn.

Khi mở rộng bộ kiểm thử, hãy thêm các cặp đối chiếu như bản nháp chính chủ và bản nháp không chính chủ, hoặc cùng một người trước và sau khi tài khoản ngừng hoạt động. Đối với mỗi chuyển trạng thái, kiểm tra trạng thái nguồn, trạng thái đích, số phiên bản và việc không thay đổi dữ liệu khi bị từ chối. Các quy tắc xem trên mọi trạng thái cũng nên được kiểm tra lần lượt với cả bốn trạng thái đã công bố trong chính sách.

## Đưa ma trận vào các điểm thực thi của ứng dụng

### Một chính sách, nhiều lối vào

Lớp dịch vụ nghiệp vụ nên gọi `authorize` hoặc hàm thực thi có chứa kiểm tra quyền, thay vì để từng giao diện tự quyết định. Cấu trúc chung là:

```text
CLI / bộ xử lý HTTP / tác vụ nền
              ↓
ngữ cảnh danh tính đáng tin cậy
              ↓
tải tài nguyên theo phạm vi được phép
              ↓
dịch vụ nghiệp vụ: kiểm tra quyền + điều kiện cập nhật
              ↓
lưu kết quả nhất quán + ghi nhận quyết định cần thiết
```

- **CLI:** đầu vào dòng lệnh chỉ thể hiện yêu cầu. Dịch vụ vẫn phải gắn yêu cầu với danh tính và kiểm tra quyền. Công cụ quản trị không tự có quyền vượt mọi quy tắc chỉ vì chạy trong terminal.
- **API và dịch vụ web:** bộ xử lý xác thực tạo `Principal`; lớp dịch vụ tải tài liệu và kiểm tra hành động. WSGI hay ASGI là lựa chọn giao tiếp và mô hình thực thi máy chủ, không thay đổi các quy tắc nghiệp vụ trong ma trận.
- **Tác vụ nền:** khi đưa công việc vào hàng đợi, ghi rõ hành động và tài nguyên cần xử lý. Khi thực thi, tải lại tài nguyên và quyền hiện tại theo mô hình danh tính đã thiết kế. Không coi quyết định cho phép từ lúc xếp hàng là quyền có hiệu lực mãi mãi. Nếu dùng tài khoản dịch vụ, phải định nghĩa quyền riêng, có phạm vi cụ thể.

Không chỉ ẩn nút “Duyệt” trên giao diện. Việc ẩn nút giúp trải nghiệm dễ hiểu, còn nơi thực thi nghiệp vụ mới là nơi bắt buộc kiểm tra. Khi đóng gói ứng dụng, giữ mã chính sách và kiểm thử trong cùng quy trình phát hành để một thay đổi quyền luôn đi kèm thay đổi có thể xem xét.

### Tải tài nguyên, liệt kê và trả kết quả

Khi có cơ sở dữ liệu, điều kiện tổ chức nên hiện diện trong truy vấn theo ngữ cảnh tin cậy. Sau khi tải đối tượng, kiểm tra quyền trên chính đối tượng đó. Với danh sách hoặc tìm kiếm, áp dụng phạm vi quyền trước phân trang và tổng hợp số lượng để nội dung, số đếm và trang kết quả phản ánh cùng một chính sách. Quyền `READ` của một tài liệu không tự cấp quyền đọc mọi tài liệu trong danh sách.

Đối với yêu cầu chưa xác thực, lớp HTTP thường trả `401`. Danh tính đã xác thực nhưng không được phép thường nhận `403`. Sản phẩm có thể chọn phản hồi `404` nhất quán cho tài nguyên ngoài phạm vi được nhìn thấy để không tiết lộ sự tồn tại; lựa chọn đó phải là hợp đồng API rõ ràng, không làm thay đổi quyết định từ chối nội bộ. Không trả mã lý do nội bộ chứa chi tiết về tài liệu hoặc thành viên cho người không có quyền xem chi tiết đó.

### Cập nhật đồng thời và thay đổi quyền

Một tài liệu có thể đổi trạng thái trong lúc yêu cầu đang được xử lý. Thành viên cũng có thể bị thu hồi vai trò. Vì vậy:

- Dùng dữ liệu có độ mới phù hợp và kiểm tra ở thời điểm thực hiện hành động.
- Nếu lưu đệm quyền, xác định phạm vi, thời hạn và cách làm mất hiệu lực khi thành viên hoặc vai trò thay đổi.
- Không dùng kết quả phân quyền đã tính từ một đối tượng cũ để ghi đè đối tượng hiện tại.
- Khi thiếu dữ liệu cần thiết để chứng minh quyền, dừng thao tác và trả lỗi phù hợp; không chuyển sang cho phép để duy trì hoạt động.

Giao dịch cơ sở dữ liệu giải quyết một phần tính nhất quán, không tự thay thế chính sách. Chính sách đúng nhưng đặt xa thao tác ghi vẫn có thể cho kết quả nghiệp vụ không mong muốn khi dữ liệu thay đổi.

### Giải thích và ghi nhận quyết định

Thông tin ghi nhận hữu ích gồm mã yêu cầu, định danh chủ thể, tổ chức, định danh tài nguyên, hành động, trạng thái và phiên bản đã kiểm tra, kết quả, mã quy tắc và phiên bản chính sách nếu có. Với hành động làm đổi trạng thái, có thể ghi thêm trạng thái trước và sau khi cập nhật thành công.

Chỉ ghi dữ liệu cần thiết. Không ghi mật khẩu, dữ liệu chứng thực hoặc toàn bộ nội dung tài liệu vào nhật ký cấp quyền. Giới hạn người được đọc nhật ký và thời gian lưu giữ. Mã `R07` giúp đối chiếu với ma trận trong quá trình hỗ trợ; nó không phải thông tin người dùng cần cung cấp để được cấp quyền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra đã đăng nhập rồi cho sửa tài liệu | Nhầm xác thực với phân quyền; danh tính hợp lệ chưa chứng minh quyền sửa đối tượng hiện tại | Sau bước xác thực, tải tài liệu đáng tin cậy và gọi `authorize(actor, Action.EDIT, document)` tại lớp thực thi |
| Dùng `role_level >= 2` hoặc coi `APPROVER` luôn là `AUTHOR` | Gộp trách nhiệm khác nhau thành thang cấp bậc; người duyệt nhận quyền sửa không được nghiệp vụ cấp | Kiểm tra từng dòng R01–R09 và cấp cả hai vai trò khi cần cả hai trách nhiệm, vẫn giữ ràng buộc chung |
| Tài liệu chính chủ luôn được cho phép mà bỏ qua tổ chức | Chỉ xét sở hữu; quan hệ sở hữu bị dùng thay ranh giới tổ chức | Kiểm tra `organization_id` trước vòng lặp quy tắc; ca giả lập khác tổ chức phải bị từ chối dù `owner_id` trùng |
| Một dòng cho phép theo vai trò được trả về trước khi xét tự duyệt | Thứ tự đánh giá sai khiến phép hợp vai trò bỏ qua phân tách nhiệm vụ | Đặt điều kiện `APPROVE`/`RETURN` của chính chủ trước `RULES`; kiểm tra người có cả hai vai trò vẫn nhận `SEPARATION_OF_DUTIES` |
| Dùng tập trạng thái được tạo tự động từ toàn bộ enum cho quy tắc “mọi trạng thái” | Một trạng thái mới nhận quyền cũ dù chưa có quyết định nghiệp vụ | Liệt kê `ALL_CURRENT_STATES` tường minh; khi thêm trạng thái, xem xét từng quy tắc và kiểm thử kết quả mặc định từ chối |
| Chỉ ẩn nút hoặc kiểm tra ở bộ xử lý HTTP | CLI hoặc tác vụ nền không dùng cùng điểm kiểm tra; quyết định không nhất quán giữa các lối vào | Đặt kiểm tra trong lớp dịch vụ chung, chỉ dùng giao diện để trình bày; mọi lối vào phải đi qua dịch vụ đó |
| Cho phép dựa trên tài liệu đã đọc trước đó rồi ghi đè phiên bản hiện tại | Trạng thái hoặc vai trò có thể đã đổi; kiểm tra đúng trên dữ liệu cũ vẫn dẫn đến cập nhật không đúng nghiệp vụ | Dùng dữ liệu hiện tại, cập nhật có điều kiện theo phiên bản hoặc giao dịch phù hợp; xung đột thì tải lại và đánh giá quyền lại |

## Tự lập và kiểm tra một ma trận mới

Một cách làm có thể lặp lại cho các nghiệp vụ khác:

1. Liệt kê tài nguyên và ranh giới dữ liệu: ai sở hữu, thuộc tổ chức nào, quan hệ nào có ý nghĩa.
2. Đặt tên hành động theo nghiệp vụ. Tách sửa nội dung khỏi cấp quyền, đổi chủ sở hữu hoặc chuyển trạng thái.
3. Liệt kê trạng thái hợp lệ và từng chuyển trạng thái. Không chỉ ghi trạng thái đích.
4. Chốt trách nhiệm của từng vai trò, quy tắc nhiều vai trò và các ràng buộc áp dụng cho mọi vai trò.
5. Viết các dòng cho phép với đủ bốn chiều. Diễn giải rõ “bất kỳ” và “mọi trạng thái”.
6. Thống nhất nguyên tắc mặc định từ chối và cách xử lý giá trị chưa biết.
7. Ánh xạ từng dòng vào mã quy tắc và ca kiểm thử; bổ sung các ca từ chối khi từng điều kiện không đạt.
8. Đặt kiểm tra ở lớp dịch vụ, gắn với đọc và ghi dữ liệu nhất quán, rồi áp dụng cho mọi lối vào.

Ma trận cần được người chịu trách nhiệm nghiệp vụ xác nhận. Lập trình viên không nên tự đoán rằng “người duyệt chắc chắn được sửa” hoặc “chính chủ chắc chắn làm được mọi thứ”. Một ô chưa được quyết định không phải một ô được cho phép.

## Bài thực hành

Các bài độc lập với nhau. Mọi kiểm thử chỉ dùng `Principal`, `Document` và đối tượng bất biến trong bộ nhớ của ví dụ; không dùng tài khoản, chứng thực hoặc dịch vụ thật.

### Bài 1 — Đọc quyết định từ ma trận

Giữ nguyên toàn bộ giả định của bài. Cho tài liệu `doc-1` thuộc `org-a`, chủ sở hữu `user-a`. Đánh giá các yêu cầu độc lập sau, không cộng dồn tác động giữa các dòng:

| Tình huống | Chủ thể | Trạng thái hiện tại | Hành động |
|---|---|---|---|
| A | `user-a`, `AUTHOR`, đang hoạt động, `org-a` | `ARCHIVED` | `READ` |
| B | `user-b`, `APPROVER`, đang hoạt động, `org-a` | `DRAFT` | `EDIT` |
| C | `user-a`, có cả `AUTHOR` và `APPROVER`, đang hoạt động, `org-a` | `IN_REVIEW` | `APPROVE` |
| D | `user-b`, `APPROVER`, đang hoạt động, `org-a` | `PUBLISHED` | `ARCHIVE` |
| E | `user-b`, `APPROVER`, đang hoạt động, `org-b` | `IN_REVIEW` | `RETURN` |
| F | `user-a`, `AUTHOR`, đang hoạt động, `org-a` | `PUBLISHED` | `SUBMIT` |

Với mỗi dòng, nêu cho phép hay từ chối, mã quy tắc nếu có, và trạng thái sau hành động nếu hành động được phép. Sau đó thêm một ca kiểm thử trong bộ nhớ cho D và một ca cho E.

### Bài 2 — Kiểm tra ràng buộc bắt buộc

Cho tài liệu `doc-2` thuộc `org-a`, chủ sở hữu `user-a`, trạng thái `IN_REVIEW`, phiên bản 2. Đánh giá bốn chủ thể độc lập khi thực hiện `APPROVE`: (a) không có danh tính; (b) `user-b`, `APPROVER`, `org-a`, tài khoản ngừng hoạt động; (c) `user-b`, `APPROVER`, `org-b`, đang hoạt động; (d) `user-a`, có cả `AUTHOR` và `APPROVER`, `org-a`, đang hoạt động. Đầu ra cần có mã từ chối cho từng ca và một phương thức `unittest` chứng minh cả bốn lần gọi `transition_document` đều báo `PermissionDenied`, không làm đổi trạng thái/phiên bản đầu vào.

### Bài 3 — Phủ các trạng thái đọc và phiên bản

Cho `doc-3` thuộc `org-a`, chủ sở hữu `user-a`; xét độc lập bốn trạng thái `DRAFT`, `IN_REVIEW`, `PUBLISHED`, `ARCHIVED`. Ba chủ thể đều hoạt động và cùng tổ chức: `user-r` chỉ có `READER`, `user-a` chỉ có `AUTHOR`, `user-b` chỉ có `APPROVER`. Tạo bảng 12 quyết định `READ`, ghi cả mã quy tắc hoặc mã từ chối, và viết một phương thức kiểm thử bảng đó. Với bản `IN_REVIEW` phiên bản 2 và `user-b`, thêm kiểm thử `APPROVE` với `expected_version=1`; kết quả phải là `VersionConflict`, đối tượng nguồn vẫn ở phiên bản 2.

### Bài 4 — Thiết kế mở rộng có giới hạn

Nghiệp vụ mới yêu cầu `RESTORE`: chỉ `APPROVER` đang hoạt động, cùng tổ chức và **không phải chính chủ** được khôi phục tài liệu `ARCHIVED` thành `DRAFT`. Không sửa quyền đọc hoặc quyền sửa hiện có; `AUTHOR` không được tự khôi phục. Đầu vào là ma trận R01–R09 và các tập trạng thái hiện tại. Đầu ra cần có dòng R10 đủ bốn chiều, danh sách thay đổi tối thiểu trong mô hình/chính sách/chuyển trạng thái, và bảng nghiệm thu ít nhất năm ca độc lập gồm một ca cho phép và các ca từ chối. Không thực hiện mở rộng này vào ví dụ gốc khi giải các bài khác.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.**

- **A:** Cho phép theo R02. Tác giả xem được tài liệu của mình đã lưu trữ; trạng thái vẫn `ARCHIVED`.
- **B:** Từ chối với `NO_MATCHING_RULE`. Vai trò người duyệt không tự bao gồm quyền sửa của tác giả; trạng thái vẫn `DRAFT`.
- **C:** Từ chối với `SEPARATION_OF_DUTIES` trước khi xét dòng cho phép; trạng thái vẫn `IN_REVIEW`.
- **D:** Cho phép theo R09. Trạng thái chuyển thành `ARCHIVED`; phiên bản phải tăng một sau thao tác thành công.
- **E:** Từ chối với `OUTSIDE_ORGANIZATION` trước khi xét R08; trạng thái vẫn `IN_REVIEW`.
- **F:** Từ chối với `NO_MATCHING_RULE`. R05 chỉ áp dụng cho `DRAFT`; trạng thái vẫn `PUBLISHED`.

Có thể thêm phương thức sau vào `AuthorizationTests` để kiểm chứng D và E bằng fixture sẵn có:

```python
def test_exercise_1_d_and_e(self):
    archived = transition_document(
        self.approver, self.published, Action.ARCHIVE,
        expected_version=3,
    )
    self.assertEqual(archived.state, State.ARCHIVED)
    self.assertEqual(archived.version, 4)
    other_org = replace(self.approver, organization_id="org-b")
    decision = authorize(other_org, Action.RETURN, self.review)
    self.assertEqual(decision.code, "OUTSIDE_ORGANIZATION")
    with self.assertRaises(PermissionDenied):
        transition_document(
            other_org, self.review, Action.RETURN, expected_version=2,
        )
    self.assertEqual(self.review.state, State.IN_REVIEW)
    self.assertEqual(self.review.version, 2)
```

**Bài 2.** Các mã lần lượt là `AUTHENTICATION_REQUIRED`, `INACTIVE_ACCOUNT`, `OUTSIDE_ORGANIZATION`, `SEPARATION_OF_DUTIES`. Đây đều là ràng buộc trước vòng lặp quy tắc; trường hợp có cả hai vai trò không làm mất ràng buộc cuối. Phương thức kiểm thử độc lập sau có thể đặt vào lớp `AuthorizationTests`:

```python
def test_exercise_2_required_constraints(self):
    document = Document("doc-2", "org-a", "user-a", State.IN_REVIEW, 2)
    approver = Principal("user-b", "org-a", frozenset({Role.APPROVER}))
    owner = Principal(
        "user-a", "org-a", frozenset({Role.AUTHOR, Role.APPROVER}),
    )
    cases = [
        (None, "AUTHENTICATION_REQUIRED"),
        (replace(approver, active=False), "INACTIVE_ACCOUNT"),
        (replace(approver, organization_id="org-b"),
         "OUTSIDE_ORGANIZATION"),
        (owner, "SEPARATION_OF_DUTIES"),
    ]
    for actor, code in cases:
        with self.subTest(code=code):
            self.assertEqual(authorize(actor, Action.APPROVE, document).code,
                             code)
            with self.assertRaises(PermissionDenied):
                transition_document(
                    actor, document, Action.APPROVE, expected_version=2,
                )
            self.assertEqual(document.state, State.IN_REVIEW)
            self.assertEqual(document.version, 2)
```

**Bài 3.** Bảng dự kiến:

| Chủ thể | `DRAFT` | `IN_REVIEW` | `PUBLISHED` | `ARCHIVED` |
|---|---|---|---|---|
| `READER` | Từ chối: `NO_MATCHING_RULE` | Từ chối: `NO_MATCHING_RULE` | Cho phép: R01 | Từ chối: `NO_MATCHING_RULE` |
| `AUTHOR` chính chủ | Cho phép: R02 | Cho phép: R02 | Cho phép: R02 | Cho phép: R02 |
| `APPROVER` | Cho phép: R06 | Cho phép: R06 | Cho phép: R06 | Cho phép: R06 |

Ở bản công bố chính chủ, tác giả khớp cả R02 và R03 nhưng R02 đứng trước, nên mã giải thích là R02. Điều này không tạo thêm quyền. Phương thức kiểm thử bao phủ 12 ô và nhánh phiên bản cũ:

```python
def test_exercise_3_read_matrix_and_version(self):
    reader = Principal("user-r", "org-a", frozenset({Role.READER}))
    author = Principal("user-a", "org-a", frozenset({Role.AUTHOR}))
    approver = Principal("user-b", "org-a", frozenset({Role.APPROVER}))
    states = (State.DRAFT, State.IN_REVIEW, State.PUBLISHED, State.ARCHIVED)
    rows = (
        (reader, (None, None, "R01", None)),
        (author, ("R02", "R02", "R02", "R02")),
        (approver, ("R06", "R06", "R06", "R06")),
    )
    for actor, rule_ids in rows:
        for state, rule_id in zip(states, rule_ids):
            with self.subTest(user=actor.user_id, state=state):
                document = Document("doc-3", "org-a", "user-a", state, 2)
                decision = authorize(actor, Action.READ, document)
                self.assertEqual(decision.allowed, rule_id is not None)
                self.assertEqual(decision.rule_id, rule_id)
                expected_code = "ALLOWED" if rule_id else "NO_MATCHING_RULE"
                self.assertEqual(decision.code, expected_code)
    review = Document("doc-3", "org-a", "user-a", State.IN_REVIEW, 2)
    with self.assertRaises(VersionConflict):
        transition_document(
            approver, review, Action.APPROVE, expected_version=1,
        )
    self.assertEqual(review.state, State.IN_REVIEW)
    self.assertEqual(review.version, 2)
```

**Bài 4.** R10 là `APPROVER | RESTORE | OTHER | ARCHIVED | DRAFT`. Giữ các điều kiện tài khoản, danh tính và cùng tổ chức đang có. Để diễn đạt rõ nguyên tắc không tự khôi phục, mở rộng ràng buộc phân tách nhiệm vụ cho `RESTORE`, thay vì chỉ dựa vào việc không khớp R10.

| Thành phần | Thay đổi tối thiểu và lý do |
|---|---|
| `Action` | Thêm thành viên `RESTORE = "restore"` để hành động có định danh riêng |
| Tập trạng thái | Thêm `ARCHIVED_ONLY = frozenset({State.ARCHIVED})`; không sửa tập trạng thái của quyền đọc |
| `RULES` | Bổ sung `Rule("R10", Role.APPROVER, Action.RESTORE, Ownership.OTHER, ARCHIVED_ONLY)`; không dùng `Ownership.ANY` |
| Ràng buộc bắt buộc | Thêm `Action.RESTORE` vào tập hành động không được thực hiện trên tài liệu chính chủ |
| `NEXT_STATE` | Bổ sung ánh xạ `Action.RESTORE` đến `State.DRAFT`; hàm hiện tại vẫn kiểm tra quyền và phiên bản trước khi tạo bản mới |

Các ca dưới đây độc lập, tất cả tài liệu đều có phiên bản 4 và lời gọi dùng `expected_version=4`:

| Chủ thể / tài liệu | Kết quả dự kiến | Vì sao |
|---|---|---|
| `APPROVER`, hoạt động, cùng tổ chức, không chính chủ, `ARCHIVED` | Cho phép R10, chuyển `DRAFT`, phiên bản 5 | Khớp đủ bốn chiều và ràng buộc chung |
| `APPROVER`, hoạt động, cùng tổ chức, chính chủ, `ARCHIVED` | `SEPARATION_OF_DUTIES`, giữ nguyên | Không được tự khôi phục |
| `AUTHOR`, hoạt động, cùng tổ chức, không chính chủ, `ARCHIVED` | `NO_MATCHING_RULE`, giữ nguyên | Vai trò không khớp R10 |
| `APPROVER`, hoạt động, cùng tổ chức, không chính chủ, `PUBLISHED` | `NO_MATCHING_RULE`, giữ nguyên | Sai trạng thái nguồn |
| `APPROVER`, hoạt động, khác tổ chức, không chính chủ, `ARCHIVED` | `OUTSIDE_ORGANIZATION`, giữ nguyên | Ranh giới tổ chức được kiểm tra trước |
| `APPROVER`, ngừng hoạt động, cùng tổ chức, không chính chủ, `ARCHIVED` | `INACTIVE_ACCOUNT`, giữ nguyên | Tài khoản chưa đạt ràng buộc bắt buộc |

Khi viết kiểm thử, dùng `authorize` để kiểm tra mã và `transition_document` để kiểm tra kết quả mới hoặc `PermissionDenied`; mỗi ca từ chối phải xác nhận nguồn không đổi. Chạy lại các ca R01–R09 để nghiệm thu rằng quyền cũ không bị nới rộng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao danh tính đã xác thực chưa đủ để quyết định quyền sửa một tài liệu?
2. Khi một người có cả `AUTHOR` và `APPROVER`, các dòng cho phép được kết hợp như thế nào và ràng buộc nào vẫn áp dụng?
3. “Bất kỳ” ở cột sở hữu có cho phép xem tài liệu của tổ chức khác không? Vì sao?
4. Điều gì xảy ra khi thêm một trạng thái enum mới nhưng chưa đưa nó vào các tập trạng thái của quy tắc?
5. Vì sao `EDIT` không nên cho phép sửa luôn chủ sở hữu hoặc trạng thái tài liệu?
6. Vì sao kiểm tra phiên bản trong Python chưa đủ cho cơ sở dữ liệu có cập nhật đồng thời, và tác vụ nền cần đánh giá quyền vào lúc nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Xác thực chỉ xác định chủ thể. Quyền sửa còn phụ thuộc vai trò, sở hữu, trạng thái tài liệu, tổ chức và tài khoản hoạt động; phải kiểm tra chúng trên tài nguyên đáng tin cậy.
2. Dùng phép hợp các dòng cho phép sau khi đạt ràng buộc chung, không lấy vai trò có “cấp cao nhất”. Người nhiều vai trò vẫn không được tự duyệt/tự trả lại, không vượt phạm vi tổ chức và không được dùng tài khoản ngừng hoạt động.
3. Không. “Bất kỳ” chỉ bỏ giới hạn sở hữu của dòng ấy; điều kiện cùng tổ chức đã được kiểm tra trước khi xét dòng cho phép.
4. Bộ đánh giá không tìm được dòng có trạng thái mới nên từ chối. Tập trạng thái liệt kê tường minh buộc người thiết kế phải quyết định và kiểm thử quyền mới, thay vì tự cấp theo tên enum.
5. Sửa nội dung và quản lý quyền/chuyển trạng thái có điều kiện nghiệp vụ khác nhau. Tách hành động và danh sách trường được cập nhật giúp quyền sửa bản nháp không kéo theo quyền đổi phạm vi hoặc người sở hữu.
6. Giữa so sánh và ghi, một tiến trình khác có thể đã cập nhật dữ liệu; cần giao dịch hoặc cập nhật có điều kiện nguyên tử. Tác vụ nền phải tải lại tài nguyên và quyền hiện tại lúc thực thi, vì quyền ở thời điểm xếp hàng không có hiệu lực vô thời hạn.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi dòng ma trận chỉ rõ vai trò, hành động, quan hệ sở hữu và tập trạng thái nguồn.
- [ ] “Bất kỳ” chỉ nói về sở hữu và “mọi trạng thái” chỉ gồm các trạng thái được liệt kê tường minh.
- [ ] Ngữ cảnh danh tính và vai trò được tạo từ nguồn tin cậy, không từ các trường tự khai của giao diện.
- [ ] Tài khoản hoạt động và cùng tổ chức là ràng buộc bắt buộc trước mọi quy tắc cho phép.
- [ ] Ca nhiều vai trò vẫn bị từ chối khi tự duyệt hoặc tự trả lại tài liệu chính chủ.
- [ ] Hành động, trạng thái hoặc vai trò ngoài mô hình không dẫn đến kết quả cho phép.
- [ ] Mỗi dòng R01–R09 có ca cho phép đối chiếu mã quy tắc và các ca từ chối cho điều kiện không đạt.
- [ ] Mỗi chuyển trạng thái kiểm tra trạng thái đích, phiên bản tăng và dữ liệu nguồn không đổi khi bị từ chối.
- [ ] CLI, API và tác vụ nền dùng cùng lớp dịch vụ có kiểm tra quyền tại thời điểm thực thi.
- [ ] Thiết kế lưu trữ thật có cơ chế nguyên tử cho đọc/kiểm tra/ghi và đánh giá lại sau xung đột phiên bản.
- [ ] Hợp đồng phản hồi bên ngoài không tiết lộ mã lý do nội bộ hoặc chi tiết tài nguyên ngoài quyền xem.
- [ ] Nhật ký chỉ chứa dữ liệu cần để đối chiếu quyết định, không chứa mật khẩu, chứng thực hay nội dung tài liệu.

## Tổng kết

Điểm cốt lõi là biến câu “vai trò này có quyền” thành mệnh đề đủ điều kiện: **ai, làm gì, trên tài nguyên thuộc về ai, ở trạng thái nào và trong phạm vi nào**. Một ma trận rõ nghĩa, bộ đánh giá mặc định từ chối và kiểm thử bám từng dòng giúp quyền nghiệp vụ nhất quán từ công cụ dòng lệnh đến dịch vụ web Python.

## Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Tra nguyên tắc mặc định từ chối, kiểm tra quyền trên mỗi yêu cầu và thiết kế kiểm tra tập trung ở phía ứng dụng.
- [NIST SP 800-162: Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): Tra mô hình quyết định dựa trên thuộc tính chủ thể, đối tượng, hành động và ngữ cảnh để diễn giải các chiều ngoài vai trò.
- [Python: enum](https://docs.python.org/3/library/enum.html): Tra cách khai báo tập hành động, vai trò và trạng thái tường minh trong mô hình Python.
- [Python: unittest](https://docs.python.org/3/library/unittest.html): Tra `subTest`, các phép xác nhận và `assertRaises` để kiểm chứng từng dòng ma trận cùng nhánh từ chối/xung đột.
