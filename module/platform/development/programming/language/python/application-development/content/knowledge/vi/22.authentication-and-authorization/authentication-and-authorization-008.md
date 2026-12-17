# Kiểm tra quyền ở lớp xử lý nghiệp vụ và lớp truy cập tài nguyên

> **Trọng tâm bài học:** Đặt quyết định quyền ở lớp nghiệp vụ và giới hạn tài nguyên ngay tại lớp truy cập dữ liệu để các đường vào CLI, HTTP và tác vụ nền dùng cùng một chính sách. **Nguyên tắc cốt lõi:** Từ chối mặc định, lấy phạm vi từ ngữ cảnh đã xác minh và chỉ ghi khi các điều kiện quyền vẫn đúng tại thời điểm cập nhật.

## Mục tiêu học tập

- Phân biệt xác thực, quyền hành động và quyền trên một tài nguyên cụ thể.
- Phân chia trách nhiệm kiểm tra quyền giữa lớp tiếp nhận, service và repository.
- Cài đặt truy vấn có phạm vi tổ chức, chủ sở hữu và trạng thái bằng tham số ràng buộc.
- Kiểm chứng thao tác ghi có điều kiện bằng phiên bản kỳ vọng và số dòng cập nhật.
- Thiết kế kiểm thử chính sách trên fixture trong bộ nhớ, xác nhận dữ liệu không đổi khi bị từ chối.

Một ứng dụng Python có thể nhận lệnh từ CLI, HTTP hoặc tác vụ nền. Các đường vào này khác nhau về cách lấy dữ liệu, nhưng không được khác nhau về quyền thực hiện cùng một nghiệp vụ. Nếu chỉ kiểm tra quyền trong route của dịch vụ web, một lời gọi trực tiếp từ CLI hoặc worker nền có thể không đi qua quyết định đó.

Bài học này xây dựng hai điểm thực thi bổ sung cho nhau:

- **Lớp xử lý nghiệp vụ (service/use case)** quyết định chủ thể có được thực hiện hành động trong ngữ cảnh hiện tại hay không.
- **Lớp truy cập tài nguyên (repository/data access)** chỉ đọc hoặc thay đổi dữ liệu trong phạm vi được phép, kể cả khi được gọi từ một đường vào khác.

Ví dụ xuyên suốt là đổi tiêu đề bản nháp trong một ứng dụng quản lý tài liệu nhiều tổ chức. Mọi dữ liệu minh họa đều tổng hợp; chương trình chỉ dùng SQLite trong bộ nhớ, không mở kết nối mạng, không cần tài khoản hay thông tin bí mật.

## 1. Từ danh tính đến quyết định có phạm vi

### Xác thực chưa phải là phân quyền

Xác thực trả lời “chủ thể này là ai?”. Phân quyền trả lời “chủ thể này có được làm hành động này trên tài nguyên này, tại thời điểm này không?”. Một danh tính hợp lệ không tự động có quyền sửa mọi tài liệu.

Có thể biểu diễn quyết định như sau:

```text
quyết định = chính_sách(chủ_thể, hành_động, tài_nguyên, ngữ_cảnh)
```

Trong ví dụ:

| Thành phần | Dữ kiện cần dùng |
|---|---|
| Chủ thể | Mã người dùng, tổ chức đang làm việc, vai trò trong tổ chức đó |
| Hành động | Đọc tài liệu hoặc đổi tiêu đề |
| Tài nguyên | Tổ chức sở hữu, người sở hữu, trạng thái, phiên bản |
| Ngữ cảnh | Danh tính và tư cách thành viên đã được tầng tin cậy xác minh |

**Phạm vi tài nguyên** là tập dữ liệu mà chủ thể được thao tác. `document_id` chỉ định tài liệu cần tìm; nó không chứng minh quyền truy cập. Câu hỏi cần được giải bằng cả định danh và điều kiện phạm vi, chẳng hạn `id = ? AND tenant_id = ?`.

### Nguồn của ngữ cảnh quyền

`user_id`, `tenant_id` và vai trò dùng để quyết định quyền phải được hình thành từ dữ liệu tin cậy phía ứng dụng. Đối với một yêu cầu web, tầng tiếp nhận xác minh danh tính, kiểm tra thành viên của tổ chức được chọn, rồi tạo ngữ cảnh cho service. Đối với CLI hoặc tác vụ nền, vẫn phải có bước xác lập danh tính và quyền tương đương.

Việc người dùng chọn một tổ chức chỉ là đề xuất ngữ cảnh làm việc. Ứng dụng phải kiểm tra tư cách thành viên trước khi dùng tổ chức đó làm phạm vi. Không lấy vai trò hoặc tổ chức từ nội dung lệnh rồi coi đó là kết quả xác thực.

Ngữ cảnh nên nhỏ, rõ nguồn gốc và không thay đổi trong một thao tác. Một đối tượng bất biến giúp tránh thay đổi ngoài ý muốn, nhưng không tự biến dữ liệu đầu vào thành dữ liệu đáng tin. Trong Python, gọi được hàm khởi tạo của một lớp không đồng nghĩa với có quyền tạo một danh tính cho hệ thống thật.

## 2. Chia trách nhiệm giữa các lớp

Luồng xử lý có thể tổ chức như sau:

```mermaid
flowchart TD
    A["CLI, HTTP hoặc tác vụ nền"] --> B["Xác minh danh tính và tư cách thành viên"]
    B --> C{"Ngữ cảnh hợp lệ?"}
    C -->|Không| X["Từ chối, không ghi dữ liệu"]
    C -->|Có| D["Service kiểm tra quyền hành động"]
    D --> E["Repository đọc trong phạm vi tổ chức"]
    E --> F["Service kiểm tra quyền trên tài nguyên và dữ liệu nghiệp vụ"]
    F --> G["Repository kiểm tra hành động, ghi có phạm vi và phiên bản"]
    G --> H{"Đúng một dòng được cập nhật?"}
    H -->|Có| I["Commit và báo thành công"]
    H -->|Không| J["Không báo thành công, yêu cầu đánh giá lại"]
```

Các bước kiểm tra có thể dừng bằng ngoại lệ trước khi đi đến bước kế tiếp; sơ đồ thể hiện luồng được phép đi tiếp. Nhánh không khớp ở lúc ghi không được chuyển sang một câu lệnh cập nhật ít điều kiện hơn.

### Lớp tiếp nhận

Lớp tiếp nhận đọc lệnh, kiểm tra cấu trúc dữ liệu và chuyển lỗi sang định dạng phù hợp với người gọi. Nó có thể từ chối sớm yêu cầu không có danh tính hợp lệ, nhưng không phải nơi duy nhất giữ luật phân quyền.

Một service dùng được từ nhiều đường vào không nên phụ thuộc trực tiếp vào đối tượng request, cookie hay trạng thái giao diện. Nó nhận một chủ thể đã xác minh và các tham số nghiệp vụ rõ ràng.

### Lớp nghiệp vụ

Service chịu trách nhiệm trả lời các câu hỏi có ý nghĩa với nghiệp vụ:

- Vai trò hiện tại có quyền đổi tiêu đề không?
- Tài liệu có thuộc đúng phạm vi tổ chức không?
- Người thực hiện có phải chủ sở hữu không?
- Tài liệu còn là bản nháp để được sửa không?

Luật “chỉ chủ sở hữu được đổi tiêu đề bản nháp” phải có tên và vị trí dễ tìm. Không rải nhiều phiên bản của luật này trong route, lệnh CLI và worker nền.

### Lớp truy cập tài nguyên

Repository thực thi ranh giới gần dữ liệu:

- Bắt buộc có ngữ cảnh chủ thể cho các thao tác có phân quyền.
- Kiểm tra quyền hành động qua cùng một chính sách dùng chung.
- Đưa điều kiện tổ chức và điều kiện tài nguyên vào truy vấn.
- Giới hạn bản ghi được ghi ngay trong câu lệnh cập nhật.
- Không cung cấp lối truy cập rộng cho các luồng nghiệp vụ thông thường.

Hai lớp cùng kiểm tra không có nghĩa là duy trì hai bộ chính sách độc lập. Phần kiểm tra khả năng thực hiện hành động nên dùng chung một hàm. Phần điều kiện ghi trong SQL phải phản ánh cùng bất biến mà service đã kiểm tra. Khi thay đổi luật, cần thay đổi đồng bộ điều kiện SQL và kiểm thử liên quan.

Đây là ranh giới thiết kế bên trong ứng dụng, không phải cơ chế cô lập mã Python không đáng tin trong cùng tiến trình. Mã có toàn quyền mở kết nối cơ sở dữ liệu không bị hạn chế chỉ nhờ một lớp repository. Trong triển khai thật, còn cần quản lý quyền kết nối, thông tin bí mật và các đường truy cập dữ liệu của ứng dụng.

## 3. Định nghĩa chính sách trước khi viết truy vấn

Quy ước cho ví dụ:

- Mỗi tài liệu thuộc đúng một tổ chức (`tenant`).
- Vai trò được gán trong tổ chức đang hoạt động, không phải vai trò toàn hệ thống.
- `reader` được đọc tài liệu trong tổ chức.
- `editor` được đọc tài liệu trong tổ chức và đổi tiêu đề bản nháp do chính mình sở hữu.
- Vai trò không biết, hành động không khai báo hoặc ngữ cảnh thiếu dữ liệu đều bị từ chối.

| Chủ thể và tài nguyên | Đọc | Đổi tiêu đề |
|---|---|---|
| `reader`, cùng tổ chức | Cho phép | Từ chối |
| `editor`, cùng tổ chức, bản nháp của mình | Cho phép | Cho phép |
| `editor`, cùng tổ chức, tài liệu của người khác | Cho phép | Từ chối |
| `editor`, cùng tổ chức, tài liệu của mình đã xuất bản | Cho phép | Từ chối |
| Bất kỳ vai trò nào, khác tổ chức | Không trả tài nguyên | Không thay đổi tài nguyên |
| Vai trò không được định nghĩa | Từ chối | Từ chối |

Chính sách đọc ở đây cố ý đơn giản: mọi thành viên có quyền đọc đều đọc được mọi tài liệu trong tổ chức. Nếu sản phẩm có tài liệu riêng tư, phải bổ sung điều kiện chủ sở hữu, nhóm hoặc quyền chia sẻ vào cả chính sách đọc và truy vấn tương ứng. Không suy rộng chính sách minh họa này thành mặc định của mọi ứng dụng.

**Từ chối mặc định** nghĩa là chỉ những trường hợp có luật cho phép rõ ràng mới được thực hiện. Một hành động mới chưa có trong bảng quyền phải bị từ chối, không thừa hưởng quyền từ một nhánh `else` rộng.

## 4. Sản phẩm mẫu: đổi tiêu đề bản nháp bằng Python và SQLite trong bộ nhớ

Đoạn mã sau dùng thư viện chuẩn. Có thể đặt các phần mã Python của mục này và phần kiểm thử kế tiếp trong cùng một tệp học tập. Mẫu tập trung vào phân quyền; không bao gồm đăng nhập, quản lý phiên hay triển khai máy chủ.

**Kịch bản đầu-cuối:** Chủ thể tổng hợp `Actor("user-a", "org-a", "editor")` yêu cầu đổi tiêu đề tài liệu `101` từ `"Bản nháp A"` thành `"  Tiêu đề mới  "`. Fixture bên dưới xác định tài liệu thuộc `org-a`, do `user-a` sở hữu, có trạng thái `draft` và phiên bản `1`. Kết quả cần đạt là tiêu đề `"Tiêu đề mới"`, phiên bản `2`; tổ chức, chủ sở hữu và trạng thái không thay đổi. Cùng một service được dùng bất kể yêu cầu xuất phát từ CLI, HTTP hay tác vụ nền.

### Đối tượng ngữ cảnh và chính sách

```python
from dataclasses import dataclass
import sqlite3
import unittest


class Forbidden(Exception):
    """Chủ thể không được phép thực hiện hành động."""


class ResourceUnavailable(Exception):
    """Không có tài nguyên khả dụng trong phạm vi thao tác."""


class InvalidInput(Exception):
    """Dữ liệu nghiệp vụ không hợp lệ."""


@dataclass(frozen=True)
class Actor:
    user_id: str
    tenant_id: str
    role: str


@dataclass(frozen=True)
class Document:
    id: int
    tenant_id: str
    owner_id: str
    state: str
    title: str
    version: int


ROLE_ACTIONS = {
    "reader": frozenset({"document.read"}),
    "editor": frozenset({"document.read", "document.rename"}),
}


def require_action(actor: Actor, action: str) -> None:
    if not actor.user_id or not actor.tenant_id:
        raise Forbidden("Thiếu ngữ cảnh chủ thể")

    allowed = ROLE_ACTIONS.get(actor.role, frozenset())
    if action not in allowed:
        raise Forbidden("Hành động không được cho phép")


def require_document(
    actor: Actor,
    action: str,
    document: Document,
) -> None:
    require_action(actor, action)

    if document.tenant_id != actor.tenant_id:
        raise ResourceUnavailable("Không có tài nguyên khả dụng")

    if action == "document.read":
        return

    if (
        action == "document.rename"
        and document.owner_id == actor.user_id
        and document.state == "draft"
    ):
        return

    raise Forbidden("Điều kiện quyền trên tài liệu chưa được đáp ứng")
```

`require_action` dùng danh sách cho phép. Không có vai trò hay hành động khớp thì dừng. `require_document` bổ sung điều kiện dựa trên tài nguyên cụ thể. Hai loại kiểm tra này phục vụ hai câu hỏi khác nhau; có quyền thực hiện một loại hành động chưa đủ để thực hiện nó trên mọi tài nguyên.

Thông báo lỗi ở đây phục vụ chương trình học tập. Khi chuyển lỗi ra bên ngoài, ứng dụng chọn thông báo nhất quán, không trả nội dung hoặc siêu dữ liệu của tài liệu nằm ngoài phạm vi.

### Repository bắt buộc mang phạm vi

```python
class DocumentRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def get_visible(self, actor: Actor, document_id: int) -> Document:
        require_action(actor, "document.read")
        row = self.connection.execute(
            """
            SELECT id, tenant_id, owner_id, state, title, version
            FROM documents
            WHERE id = ? AND tenant_id = ?
            """,
            (document_id, actor.tenant_id),
        ).fetchone()

        if row is None:
            raise ResourceUnavailable("Không có tài nguyên khả dụng")
        return Document(**dict(row))

    def rename_owned_draft(
        self,
        actor: Actor,
        document_id: int,
        title: str,
        expected_version: int,
    ) -> None:
        require_action(actor, "document.rename")

        with self.connection:
            cursor = self.connection.execute(
                """
                UPDATE documents
                SET title = ?, version = version + 1
                WHERE id = ?
                  AND tenant_id = ?
                  AND owner_id = ?
                  AND state = ?
                  AND version = ?
                """,
                (
                    title,
                    document_id,
                    actor.tenant_id,
                    actor.user_id,
                    "draft",
                    expected_version,
                ),
            )
            if cursor.rowcount != 1:
                raise ResourceUnavailable(
                    "Không cập nhật được tài nguyên trong phạm vi hiện tại"
                )
```

Các giá trị được truyền qua tham số của trình điều khiển SQLite. Không ghép định danh người dùng, tổ chức, tiêu đề hay trạng thái vào chuỗi SQL. **Tham số ràng buộc và phân quyền giải quyết hai việc khác nhau**: tham số ràng buộc giữ giá trị tách khỏi cú pháp truy vấn; điều kiện `WHERE` giới hạn dữ liệu được phép thao tác. Cần cả hai.

Câu lệnh ghi có nhiều điều kiện, mỗi điều kiện bảo vệ một bất biến:

| Điều kiện | Ý nghĩa |
|---|---|
| `id = ?` | Đúng tài liệu mà use case yêu cầu |
| `tenant_id = ?` | Đúng tổ chức của chủ thể đã xác minh |
| `owner_id = ?` | Chủ thể chỉ đổi tài liệu của mình |
| `state = ?` | Chỉ bản nháp được đổi tiêu đề |
| `version = ?` | Chỉ ghi khi phiên bản đã đọc vẫn còn hiệu lực |

`rowcount` được kiểm tra ngay sau `UPDATE`. Tài liệu thay đổi sau khi service đọc, hoặc không còn thỏa điều kiện ghi, thì thao tác không được báo thành công. Không bỏ điều kiện để thử ghi lại với phạm vi rộng hơn.

Trong mẫu này, repository sở hữu transaction ngắn của thao tác ghi. Khi phát triển use case phải ghi nhiều bảng như một đơn vị, nên chuyển quyền quản lý transaction sang một lớp điều phối rõ ràng. Không ghép tùy tiện nhiều repository đều tự commit rồi kỳ vọng toàn bộ use case được hoàn tác cùng nhau.

### Service thể hiện quy tắc nghiệp vụ

```python
class DocumentService:
    def __init__(self, repository: DocumentRepository):
        self.repository = repository

    def read(self, actor: Actor, document_id: int) -> Document:
        require_action(actor, "document.read")
        document = self.repository.get_visible(actor, document_id)
        require_document(actor, "document.read", document)
        return document

    def rename(
        self,
        actor: Actor,
        document_id: int,
        new_title: str,
    ) -> None:
        require_action(actor, "document.rename")
        document = self.repository.get_visible(actor, document_id)
        require_document(actor, "document.rename", document)

        if not isinstance(new_title, str):
            raise InvalidInput("Tiêu đề phải là chuỗi")
        title = new_title.strip()
        if not title or len(title) > 120:
            raise InvalidInput("Tiêu đề phải có từ 1 đến 120 ký tự")

        self.repository.rename_owned_draft(
            actor=actor,
            document_id=document.id,
            title=title,
            expected_version=document.version,
        )
```

Thứ tự này giúp đọc mã theo nghiệp vụ: kiểm tra hành động, lấy tài nguyên trong phạm vi, kiểm tra điều kiện quyền trên tài nguyên, chuẩn hóa dữ liệu rồi ghi có điều kiện. Service không nhận `tenant_id` hoặc `owner_id` riêng để thay cho phạm vi đã có trong `Actor`.

Các bộ chuyển đổi CLI, HTTP và tác vụ nền đều gọi cùng `DocumentService.rename`. Chúng không được mở một luồng ghi riêng chỉ vì khác giao diện. Repository vẫn kiểm tra quyền hành động và phạm vi cuối cùng, thay vì giả định mọi lời gọi đều đã qua route web.

### Dữ liệu học tập khép kín

```python
def make_fixture_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('draft', 'published')),
            title TEXT NOT NULL,
            version INTEGER NOT NULL CHECK (version >= 1)
        )
        """
    )
    connection.executemany(
        """
        INSERT INTO documents
            (id, tenant_id, owner_id, state, title, version)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (101, "org-a", "user-a", "draft", "Bản nháp A", 1),
            (102, "org-a", "user-b", "draft", "Bản nháp B", 1),
            (103, "org-a", "user-a", "published", "Tài liệu đã phát hành", 1),
            (201, "org-b", "user-c", "draft", "Bản nháp C", 1),
        ],
    )
    connection.commit()
    return connection
```

Fixture chỉ có các nhãn giả lập. Tạo `Actor` trực tiếp trong kiểm thử là cách khai báo giả định của ca kiểm thử, không phải cách xác thực người dùng trong ứng dụng thật. Mẫu cũng giả định vai trò của `Actor` vẫn có hiệu lực trong thao tác. Chính sách thu hồi quyền và cách đọc lại tư cách thành viên cần được thiết kế riêng khi đưa vào hệ thống thực tế.

### Đầu ra và phân tích thiết kế

Ghép các khối Python của mục 4 theo thứ tự với khối kiểm thử ở mục 6 thành một tệp học tập, rồi chạy tệp đó bằng Python. Đây là chương trình khép kín: tạo bảng, nạp fixture mới cho từng ca, gọi service, đọc lại kết quả và đóng kết nối. Bộ mã có 12 ca `unittest`; kết quả kỳ vọng là cả 12 ca đạt, không cần dịch vụ ngoài. Ca `test_editor_can_rename_own_draft` kiểm chứng trực tiếp tiêu đề đã chuẩn hóa và phiên bản `2`, thay vì chỉ kiểm tra hàm không phát sinh lỗi.

Những lựa chọn thiết kế chính:

1. **Dùng chung chính sách hành động:** `require_action` giữ danh sách cho phép ở một chỗ; service và repository không tự định nghĩa hai bảng vai trò khác nhau. Vai trò hoặc hành động mới chưa khai báo vẫn bị từ chối.
2. **Tách phạm vi khỏi dữ liệu người gọi:** Service nhận `Actor` đã xác minh; repository lấy tổ chức và người sở hữu từ đối tượng đó. Tham số ràng buộc giữ giá trị tách khỏi cú pháp SQL, còn các điều kiện `WHERE` giữ thao tác trong phạm vi tài nguyên được phép.
3. **Giữ điều kiện tại lúc ghi:** Quyết định trên bản đã đọc giúp service diễn đạt nghiệp vụ, còn điều kiện tổ chức, chủ sở hữu, trạng thái và phiên bản trong `UPDATE` xác nhận bất biến ngay khi ghi. Kiểm tra `rowcount` ngăn báo thành công khi điều kiện không còn khớp.
4. **Dùng fixture độc lập:** Mỗi ca có kết nối trong bộ nhớ riêng để kết quả không phụ thuộc thứ tự chạy; kiểm thử xác nhận cả thông báo từ chối lẫn tài liệu giữ nguyên.

**Nhánh ngoại lệ:** Nếu `reader` trong `org-a` yêu cầu cùng thay đổi, `Forbidden` được phát sinh trước thao tác ghi và tài liệu `101` giữ nguyên. Nếu một chỉnh sửa hợp lệ đã tăng phiên bản, lần ghi dùng phiên bản cũ nhận `ResourceUnavailable`, không ghi đè nội dung mới. Các nhánh này có kiểm thử tương ứng ở mục 6; chúng là các trường hợp chính sách thông thường trên dữ liệu tổng hợp.

## 5. Giữ quyết định quyền đúng tại thời điểm ghi

Một lần kiểm tra trên bản dữ liệu đã đọc không đủ để đảm bảo dữ liệu vẫn giữ nguyên đến lúc ghi. Giữa hai thời điểm, tài liệu có thể đổi trạng thái, đổi chủ sở hữu hoặc được một thao tác hợp lệ khác cập nhật.

Ví dụ sử dụng hai lớp bảo vệ:

1. Service kiểm tra tài nguyên đã đọc để thể hiện rõ quyết định nghiệp vụ.
2. `UPDATE` kiểm tra lại các điều kiện liên quan trên dữ liệu tại lúc ghi và yêu cầu đúng `version`.

Nếu phiên bản đã thay đổi, lần ghi dùng phiên bản cũ không thành công. Khi đó có thể yêu cầu người gọi tải lại dữ liệu. Nếu ứng dụng cho phép thử lại, phải đọc lại tài nguyên và đánh giá lại toàn bộ chính sách trước; không chỉ thay số phiên bản trong lệnh cũ.

Cơ chế phiên bản không thay thế phạm vi quyền. Ngược lại, phạm vi quyền cũng không phát hiện được mọi xung đột chỉnh sửa. Hai cơ chế cùng xuất hiện trong câu lệnh ghi vì chúng bảo vệ các điều kiện khác nhau.

Với nghiệp vụ phức tạp hơn, lựa chọn transaction, khóa và mức cô lập phụ thuộc kho dữ liệu được dùng. Dù lựa chọn gì, cần nêu rõ bất biến nào phải còn đúng lúc commit. Không giả định cách quản lý đồng thời của SQLite trong bài minh họa tương đương cấu hình của một cơ sở dữ liệu khác.

## 6. Kiểm thử chính sách bằng các trường hợp thông thường

Kiểm thử phân quyền cần xác nhận cả kết quả trả về lẫn dữ liệu không đổi khi thao tác bị từ chối. Các ca dưới đây chỉ chạy trên fixture trong bộ nhớ và không cần máy chủ. Mỗi ca có một kết nối mới, nên dữ liệu của ca trước không ảnh hưởng ca sau.

```python
class DocumentAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.connection = make_fixture_connection()
        self.repository = DocumentRepository(self.connection)
        self.service = DocumentService(self.repository)
        self.editor = Actor("user-a", "org-a", "editor")
        self.reader = Actor("user-b", "org-a", "reader")
        self.other_editor = Actor("user-c", "org-b", "editor")

    def tearDown(self):
        self.connection.close()

    def test_editor_can_rename_own_draft(self):
        self.service.rename(self.editor, 101, "  Tiêu đề mới  ")
        document = self.service.read(self.editor, 101)
        self.assertEqual(document.title, "Tiêu đề mới")
        self.assertEqual(document.version, 2)

    def test_reader_can_read_but_cannot_rename(self):
        before = self.service.read(self.reader, 101)
        with self.assertRaises(Forbidden):
            self.service.rename(self.reader, 101, "Tiêu đề đề xuất")
        self.assertEqual(self.service.read(self.reader, 101), before)

    def test_other_owners_draft_remains_unchanged(self):
        before = self.service.read(self.editor, 102)
        with self.assertRaises(Forbidden):
            self.service.rename(self.editor, 102, "Tiêu đề đề xuất")
        self.assertEqual(self.service.read(self.editor, 102), before)

    def test_published_document_remains_unchanged(self):
        before = self.service.read(self.editor, 103)
        with self.assertRaises(Forbidden):
            self.service.rename(self.editor, 103, "Tiêu đề đề xuất")
        self.assertEqual(self.service.read(self.editor, 103), before)

    def test_document_outside_active_organization_is_unavailable(self):
        before = self.service.read(self.other_editor, 201)
        with self.assertRaises(ResourceUnavailable):
            self.service.read(self.editor, 201)
        with self.assertRaises(ResourceUnavailable):
            self.service.rename(self.editor, 201, "Tiêu đề đề xuất")
        self.assertEqual(self.service.read(self.other_editor, 201), before)

    def test_unknown_role_is_denied(self):
        actor = Actor("user-a", "org-a", "unassigned")
        with self.assertRaises(Forbidden):
            self.service.read(actor, 101)

    def test_missing_organization_is_denied(self):
        actor = Actor("user-a", "", "editor")
        with self.assertRaises(Forbidden):
            self.service.rename(actor, 101, "Tiêu đề đề xuất")

    def test_unregistered_action_is_denied(self):
        with self.assertRaises(Forbidden):
            require_action(self.editor, "document.archive")

    def test_repository_requires_rename_permission(self):
        before = self.service.read(self.editor, 101)
        with self.assertRaises(Forbidden):
            self.repository.rename_owned_draft(
                self.reader, 101, "Tiêu đề đề xuất", 1
            )
        self.assertEqual(self.service.read(self.editor, 101), before)

    def test_repository_keeps_owner_condition(self):
        before = self.service.read(self.editor, 102)
        with self.assertRaises(ResourceUnavailable):
            self.repository.rename_owned_draft(
                self.editor, 102, "Tiêu đề đề xuất", 1
            )
        self.assertEqual(self.service.read(self.editor, 102), before)

    def test_stale_version_does_not_replace_newer_content(self):
        earlier = self.service.read(self.editor, 101)
        self.service.rename(self.editor, 101, "Bản cập nhật hợp lệ")
        current = self.service.read(self.editor, 101)

        with self.assertRaises(ResourceUnavailable):
            self.repository.rename_owned_draft(
                self.editor,
                101,
                "Bản cập nhật dùng phiên bản cũ",
                earlier.version,
            )
        self.assertEqual(self.service.read(self.editor, 101), current)

    def test_blank_title_does_not_change_document(self):
        before = self.service.read(self.editor, 101)
        with self.assertRaises(InvalidInput):
            self.service.rename(self.editor, 101, "   ")
        self.assertEqual(self.service.read(self.editor, 101), before)


if __name__ == "__main__":
    unittest.main()
```

Các ca gọi trực tiếp repository xác nhận hợp đồng của chính lớp truy cập tài nguyên: nó vẫn yêu cầu quyền hành động và điều kiện ghi khi được một thành phần nội bộ gọi. Ca phiên bản cũ mô hình hóa hai chỉnh sửa hợp lệ theo thứ tự xác định, không cần tạo luồng chạy đồng thời.

Đây là tập kiểm thử nền tảng cho chính sách đã nêu, không phải chứng nhận an toàn cho một ứng dụng hoàn chỉnh. Khi thêm luật, mở rộng ma trận kiểm thử theo các chiều liên quan: vai trò, tổ chức, quan hệ sở hữu, trạng thái và hành động. Nên kiểm tra mỗi quy tắc từ chối bằng một ca chỉ thay đổi một điều kiện so với ca được phép, để biết rõ luật nào đang được xác nhận.

## 7. Áp dụng phạm vi cho các dạng truy cập khác

### Danh sách, tìm kiếm và đếm

Phạm vi phải được áp dụng trước khi sắp xếp, phân trang và đếm. Với chính sách đọc của bài này, truy vấn danh sách có thể có dạng:

```sql
SELECT id, title, state
FROM documents
WHERE tenant_id = ?
ORDER BY id
LIMIT ? OFFSET ?;
```

Repository vẫn phải gọi `require_action(actor, "document.read")` trước truy vấn. Giá trị tổ chức lấy từ `Actor`; giới hạn và độ lệch lấy từ dữ liệu đã được kiểm tra giới hạn. Truy vấn đếm tương ứng cũng phải có `WHERE tenant_id = ?`.

Nếu sản phẩm bổ sung điều kiện đọc theo nhóm hoặc chủ sở hữu, dùng cùng phạm vi cho danh sách, tìm kiếm, đếm, xuất dữ liệu và màn hình chi tiết. Chỉ lọc kết quả sau khi đọc một tập dữ liệu rộng hơn làm tăng nguy cơ xử lý nhầm dữ liệu và có thể tạo phân trang không đúng.

### Dữ liệu liên quan và thao tác hàng loạt

Khi đọc tài nguyên con, cần ràng buộc cả quan hệ với tài nguyên cha và phạm vi của cha. Một mã tài nguyên con riêng lẻ không thể thay thế việc xác định cha mà chủ thể được truy cập. Với truy vấn join, bảo đảm các quan hệ và điều kiện tổ chức đều đúng với mô hình dữ liệu; chỉ thêm điều kiện cho một bảng chưa chắc đã giới hạn mọi nhánh kết quả.

Với cập nhật nhiều tài liệu, phải định nghĩa rõ hành vi: toàn bộ thành công hoặc không đổi gì, hay cho phép thành công từng phần. Quyền của từng tài nguyên vẫn cần được kiểm tra. Nếu yêu cầu toàn bộ cùng thành công, dùng một transaction phù hợp và xác nhận số tài nguyên thỏa điều kiện bằng số tài nguyên phân biệt được yêu cầu. Không trả báo cáo thành công chung khi mới cập nhật được một phần.

### Tệp và đối tượng lưu trữ

Repository không chỉ dành cho SQL. Khi tài nguyên là tệp hoặc đối tượng lưu trữ, bắt đầu từ bản ghi tài nguyên đã được kiểm tra quyền, rồi dùng khóa lưu trữ do hệ thống quản lý. Không coi đường dẫn do người gọi cung cấp là bằng chứng quyền sở hữu. Quyền đọc bản ghi, tải nội dung, thay nội dung và xóa có thể là các hành động khác nhau.

### Tác vụ nền và bộ nhớ đệm

Một thông điệp tác vụ nền nên mang đủ định danh để worker tái lập ngữ cảnh theo chính sách đã chọn. Không mặc định nâng quyền chỉ vì tác vụ chạy trong hạ tầng nội bộ. Cần quyết định rõ quyền được đánh giá lúc tạo tác vụ, lúc chạy hay cả hai; với các tác vụ có thể chờ lâu, việc kiểm tra quyền hiện tại lúc chạy thường là điểm cần thiết kế tường minh.

Kết quả có phân quyền đưa vào cache phải được phân vùng theo các yếu tố làm thay đổi kết quả, như tổ chức và phạm vi người dùng. Khi quyền chia sẻ hay thành viên thay đổi, phải có chiến lược làm mất hiệu lực phù hợp. Không dùng một kết quả đã được cho phép trước đó thay cho quyết định quyền hiện tại nếu ngữ cảnh không còn tương đương.

## 8. Lỗi, dấu vết và ranh giới vận hành

Trong chương trình minh họa:

- `Forbidden` biểu thị hành động hoặc điều kiện quyền không được cho phép.
- `ResourceUnavailable` biểu thị không có tài nguyên phù hợp trong phạm vi, hoặc câu lệnh ghi không còn khớp các điều kiện đã yêu cầu.
- `InvalidInput` biểu thị dữ liệu nghiệp vụ chưa hợp lệ.

Tầng tiếp nhận chuyển các lỗi này thành kết quả CLI hoặc phản hồi dịch vụ thích hợp. Đối với tài nguyên ngoài phạm vi, có thể dùng cùng phản hồi với tài nguyên không tồn tại để tránh công bố sự tồn tại của nó. Đây phải là một quy ước nhất quán của sản phẩm, không phải lựa chọn ngẫu nhiên của từng route.

Không bắt mọi ngoại lệ rồi trả danh sách rỗng hoặc báo ghi thành công. Lỗi cơ sở dữ liệu, lỗi cấu hình chính sách và quyết định từ chối cần được phân biệt trong hệ thống quan sát nội bộ, dù thông báo ra ngoài được giản lược.

Một sự kiện phân quyền nội bộ có thể ghi mã tương quan, hành động, mã chủ thể, mã tổ chức, định danh tài nguyên đã được phép ghi nhận, quyết định và mã lý do. Không cần ghi nội dung tài liệu, thông tin xác thực hay toàn bộ câu lệnh kèm dữ liệu. Chính log cũng cần quyền đọc, thời hạn giữ và cơ chế bảo vệ phù hợp.

Trước khi phát hành ứng dụng Python có nhiều đường vào, cần xác nhận chúng đều gọi cùng service, các phương thức repository có phạm vi rõ ràng, và tài khoản kết nối dữ liệu chỉ có các quyền cần thiết. Kiểm tra quyền ở Python không thay thế quyền của cơ sở dữ liệu; quyền của cơ sở dữ liệu cũng không tự biểu diễn toàn bộ quy tắc nghiệp vụ theo người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra quyền trong route HTTP | Luật gắn với một đường vào, khiến CLI và worker không có cùng hợp đồng nghiệp vụ | Cho mọi adapter gọi service chung; service kiểm tra hành động và tài nguyên, repository tiếp tục giới hạn phạm vi |
| Repository chỉ tìm hoặc ghi theo `document_id` | Định danh bị nhầm là quyền; truy vấn không thể hiện tổ chức và quan hệ sở hữu cần giữ | Đọc bằng định danh cùng tổ chức; ghi thêm chủ sở hữu, trạng thái, phiên bản theo đúng chính sách |
| Tạo ngữ cảnh quyền trực tiếp từ vai trò hoặc tổ chức trong lệnh | Dữ liệu chưa xác minh được dùng làm căn cứ quyết định, có thể áp dụng nhầm phạm vi | Tầng tin cậy xác minh danh tính, tư cách thành viên rồi mới tạo `Actor`; lựa chọn tổ chức của người dùng chỉ là đầu vào cần kiểm tra |
| Cho rằng có tham số ràng buộc là đã đủ phân quyền | Tách dữ liệu khỏi cú pháp SQL không chứng minh chủ thể được thao tác tài nguyên | Dùng cả tham số ràng buộc và điều kiện phạm vi; viết kiểm thử độc lập cho các điều kiện tổ chức, sở hữu và trạng thái |
| Bỏ qua `rowcount` hoặc đổi phiên bản rồi thử ghi lại ngay | Bản đã đọc không còn hiện hành nhưng ứng dụng vẫn báo thành công hoặc ghi lên dữ liệu mới | Yêu cầu đúng một dòng khớp; khi không khớp, dừng hoặc đọc lại rồi đánh giá toàn bộ chính sách trước một thao tác mới |
| Bắt mọi ngoại lệ rồi trả thành công hoặc danh sách rỗng | Quyết định từ chối, xung đột và lỗi vận hành bị che lấp, làm kết quả khó kiểm chứng | Phân loại lỗi ở service/repository, ánh xạ nhất quán ở adapter; quan sát nội bộ giữ mã lý do, không ghi nội dung nhạy cảm |
| Dùng cache hoặc truy vấn đếm không cùng phạm vi với danh sách | Kết quả cũ hoặc tổng số không thuộc ngữ cảnh hiện tại làm sai dữ liệu hiển thị | Áp dụng cùng bộ lọc cho chi tiết, danh sách và đếm; phân vùng cache theo phạm vi và xác định lúc quyền đổi phải làm mất hiệu lực |

## Bài thực hành

Các bài độc lập, chỉ dùng chính sách và dữ liệu tổng hợp được nêu trong đề. Khi viết mã kiểm thử, dùng SQLite trong bộ nhớ; không dùng tài nguyên bên ngoài. Nếu không nêu khác, mỗi tình huống bắt đầu từ dữ liệu mới để một thay đổi hợp lệ không ảnh hưởng tình huống kế tiếp.

### Bài 1. Lập bảng quyết định quyền

Tài liệu `501` thuộc `org-red`, chủ sở hữu `user-r`, trạng thái `draft`, tiêu đề `"Bản nháp"`, phiên bản `1`. Dùng chính sách đọc và đổi tiêu đề của bài học; mọi yêu cầu đổi tiêu đề đều dùng giá trị hợp lệ `"Mới"`. Lập bảng gồm kết quả đọc và kết quả đổi tiêu đề cho sáu chủ thể sau:

1. `Actor("user-r", "org-red", "reader")`.
2. `Actor("user-r", "org-red", "editor")`.
3. `Actor("user-s", "org-red", "editor")`.
4. `Actor("user-t", "org-blue", "editor")`.
5. `Actor("user-r", "org-red", "unassigned")`.
6. `Actor("user-r", "", "editor")`.

Đầu ra: sáu dòng kết quả theo các mức **cho phép**, **Forbidden** hoặc **ResourceUnavailable**, kèm điều kiện quyết định. Với thao tác bị từ chối, nêu trạng thái tài liệu phải giữ nguyên.

### Bài 2. Kiểm chứng dữ liệu biên của tiêu đề

Cho `Actor("user-m", "org-m", "editor")` và tài liệu `601` cùng tổ chức, do `user-m` sở hữu, là bản nháp có tiêu đề `"Cũ"`, phiên bản `1`. Với từng đầu vào độc lập `None`, `""`, `"   "`, `"x" * 120`, `"x" * 121`, `"  Báo cáo  "`, hãy xác định kết quả của `DocumentService.rename`.

Đầu ra: bảng sáu dòng gồm thành công hoặc loại lỗi, tiêu đề sau thao tác và phiên bản sau thao tác. Đề xuất hai assertion cho mỗi ca lỗi để chứng minh thao tác không sửa dữ liệu. Dùng lại kiểm tra kiểu dữ liệu, `strip()` và độ dài từ 1 đến 120 ký tự của service, không tự thêm quy tắc mới.

### Bài 3. Thiết kế danh sách và tổng số cùng phạm vi

Một fixture riêng có ba tài liệu: `(11, "org-red", "Một")`, `(12, "org-red", "Hai")`, `(21, "org-blue", "Ba")`, theo thứ tự trường `(id, tenant_id, title)`. Các trường còn lại nếu cần cho schema được gán hợp lệ; chính sách đọc không phụ thuộc người sở hữu hoặc trạng thái. Chủ thể là `Actor("user-r", "org-red", "reader")`. Phân trang theo `id` tăng dần với `limit=1`, `offset=1`; hai giá trị phân trang đã qua kiểm tra miền hợp lệ.

Đầu ra: câu SQL danh sách và câu SQL đếm sử dụng tham số ràng buộc, bộ tham số cho mỗi câu, ID được trả về và tổng số phù hợp. Nêu kiểm tra phải thực hiện trước cả hai truy vấn và kết quả nếu `tenant_id` trong ngữ cảnh bị thiếu. Không lọc danh sách bằng Python sau khi truy vấn.

### Bài 4. Bổ sung hành động phát hành có điều kiện

Giả sử cần thêm hành động `document.publish`. Chính sách mới yêu cầu: chỉ `editor` được phát hành bản nháp do mình sở hữu trong tổ chức đang hoạt động. Một lần phát hành thành công đổi trạng thái sang `published` và tăng phiên bản, không đổi tiêu đề.

Fixture riêng có tài liệu `301`, tổ chức `org-green`, chủ sở hữu `user-d`, trạng thái `draft`, tiêu đề `"Hướng dẫn"`, phiên bản `4`. Chủ thể hợp lệ là `Actor("user-d", "org-green", "editor")`. Hãy thiết kế bằng lời hoặc bổ sung trong bản sao học tập của ví dụ:

1. Bổ sung quyền hành động và nhánh chính sách tài nguyên ở đâu để vai trò hoặc hành động không biết vẫn bị từ chối?
2. Service cần đọc và kiểm tra những thuộc tính nào?
3. Câu lệnh cập nhật phải giữ những điều kiện nào, với bộ tham số cụ thể ra sao?
4. Cần những ca kiểm thử nào để xác nhận dữ liệu không đổi khi bị từ chối?

Đầu ra: thiết kế service/repository, câu `UPDATE` có tham số, kết quả thành công cụ thể và ma trận kiểm thử cho ca hợp lệ cùng các biến thể `reader`, vai trò không biết, khác tổ chức, khác chủ sở hữu, đã phát hành và phiên bản cũ. Với ca phiên bản cũ, mô hình hóa một cập nhật hợp lệ trước đó đã đưa phiên bản hiện tại lên `5`, rồi yêu cầu phát hành với phiên bản kỳ vọng `4`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Chủ thể số | Đọc | Đổi tiêu đề | Điều kiện quyết định |
|---|---|---|---|
| 1 | Cho phép | `Forbidden` | `reader` có quyền đọc nhưng không có quyền đổi tiêu đề |
| 2 | Cho phép | Cho phép | `editor`, cùng tổ chức, đúng chủ sở hữu và tài liệu còn là bản nháp |
| 3 | Cho phép | `Forbidden` | Quyền đọc trong tổ chức không phụ thuộc chủ sở hữu; quyền đổi tiêu đề thì có |
| 4 | `ResourceUnavailable` | `ResourceUnavailable` | Truy vấn trong phạm vi `org-blue` không trả tài liệu `501` |
| 5 | `Forbidden` | `Forbidden` | Vai trò chưa khai báo có tập hành động được phép rỗng |
| 6 | `Forbidden` | `Forbidden` | Ngữ cảnh thiếu tổ chức bị từ chối trước truy vấn |

Mọi ca đổi tiêu đề bị từ chối giữ nguyên toàn bộ tài liệu, gồm `state="draft"`, `version=1` và tiêu đề ban đầu. Kiểm tra không đổi dữ liệu bảo đảm không có tác dụng phụ ngoài kết quả lỗi.

**Bài 2.**

| Đầu vào | Kết quả | Tiêu đề sau thao tác | Phiên bản |
|---|---|---|---|
| `None` | `InvalidInput` | `"Cũ"` | 1 |
| `""` | `InvalidInput` | `"Cũ"` | 1 |
| `"   "` | `InvalidInput` | `"Cũ"` | 1 |
| `"x" * 120` | Thành công | 120 ký tự `x` | 2 |
| `"x" * 121` | `InvalidInput` | `"Cũ"` | 1 |
| `"  Báo cáo  "` | Thành công | `"Báo cáo"` | 2 |

`None` không phải chuỗi; chuỗi trắng trở thành rỗng sau `strip()`; 121 ký tự vượt giới hạn. Sau khi xác nhận `InvalidInput`, hai assertion tối thiểu là `self.assertEqual(after.title, before.title)` và `self.assertEqual(after.version, before.version)`. Có thể so sánh toàn bộ `Document` để bao phủ thêm các trường còn lại. Ca hợp lệ tăng phiên bản đúng một lần vì chỉ có một lệnh ghi thành công.

**Bài 3.**

Trước mỗi thao tác gọi `require_action(actor, "document.read")`. Với ngữ cảnh hợp lệ, hai câu truy vấn là:

```sql
SELECT id, title
FROM documents
WHERE tenant_id = ?
ORDER BY id
LIMIT ? OFFSET ?;

SELECT COUNT(*) AS total
FROM documents
WHERE tenant_id = ?;
```

Bộ tham số danh sách là `(actor.tenant_id, 1, 1)`, tương ứng `("org-red", 1, 1)`; bộ tham số đếm là `(actor.tenant_id,)`, tương ứng `("org-red",)`. Trang kết quả chỉ có ID `12`, tổng số là `2`: `offset=1` bỏ tài liệu `11` trong tập đã giới hạn theo tổ chức. Thiếu tổ chức phải nhận `Forbidden` từ `require_action`; không thực hiện cả hai truy vấn. Tổng số không lấy từ độ dài trang hiện tại và không tính tài liệu `21`.

**Bài 4.**

- Thêm `"document.publish"` vào tập quyền của `editor`, giữ nguyên tập quyền của `reader` và giá trị mặc định rỗng cho vai trò chưa biết. Trong `require_document`, thêm nhánh cho phép rõ ràng cho hành động phát hành khi đúng chủ sở hữu và trạng thái `draft`; chỉ thêm vào `ROLE_ACTIONS` là chưa đủ vì chính sách tài nguyên hiện chỉ cho phép đọc và đổi tiêu đề.
- Service kiểm tra quyền phát hành, đọc tài liệu trong phạm vi tổ chức và gọi `require_document(actor, "document.publish", document)`. Nó chuyển phiên bản vừa đọc cho repository, không nhận tổ chức hoặc người sở hữu thay thế từ tham số lệnh.
- Repository yêu cầu quyền phát hành trước khi ghi, dùng transaction có chủ sở hữu rõ ràng và chỉ báo thành công nếu đúng một dòng được cập nhật:

```sql
UPDATE documents
SET state = ?, version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND owner_id = ?
  AND state = ?
  AND version = ?;
```

Bộ tham số cho ca hợp lệ là `("published", 301, "org-green", "user-d", "draft", 4)`. Trong cài đặt, tổ chức và người sở hữu lấy từ `Actor`, phiên bản lấy từ bản ghi đã đọc. Thành công cho ra `state="published"`, `version=5`, `title="Hướng dẫn"`. Nếu `rowcount != 1`, phát sinh `ResourceUnavailable`; không đổi điều kiện để ghi lại.

| Ca độc lập | Kết quả kỳ vọng | Điều cần xác nhận sau ca |
|---|---|---|
| Chủ sở hữu là `editor`, cùng tổ chức, bản nháp, phiên bản khớp | Thành công | Trạng thái thành `published`, phiên bản tăng từ 4 lên 5, tiêu đề không đổi |
| `reader` | `Forbidden` | Toàn bộ tài liệu bằng bản trước thao tác |
| Vai trò chưa biết | `Forbidden` | Toàn bộ tài liệu bằng bản trước thao tác |
| `editor` khác tổ chức | `ResourceUnavailable` | Tài liệu trong fixture không thay đổi |
| `editor` cùng tổ chức nhưng không sở hữu | `Forbidden` tại service | Toàn bộ tài liệu bằng bản trước thao tác |
| Tài liệu đã phát hành | `Forbidden` tại service | Không phát hành lần nữa, phiên bản không tăng |
| Phiên bản hiện tại là 5, yêu cầu ghi với phiên bản kỳ vọng 4 | `ResourceUnavailable` tại repository | Giữ nguyên bản cập nhật hợp lệ ở phiên bản 5 |

Ca phiên bản cũ gọi thao tác ghi có điều kiện với phiên bản đã đọc trước đó để xác nhận hợp đồng repository. Đây là hai thay đổi hợp lệ theo thứ tự xác định trên fixture, không cần luồng đồng thời. Nên bổ sung ca repository không có quyền hành động và ca hành động chưa khai báo để giữ nguyên nguyên tắc từ chối mặc định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết danh tính hợp lệ và mã tài liệu chưa đủ để quyết định cho phép sửa?
2. Vì sao `Actor` bất biến vẫn cần được tạo từ tầng tin cậy thay vì lấy trực tiếp các trường của lệnh?
3. Kiểm tra ở service và repository có phải là duy trì hai chính sách độc lập không? Khi đổi luật, cần đối chiếu những gì?
4. Tham số ràng buộc và điều kiện phạm vi trong `WHERE` bảo vệ hai thuộc tính khác nhau như thế nào?
5. Khi ghi không khớp phiên bản, vì sao không chỉ thay số phiên bản rồi thử lại cùng quyết định quyền cũ?
6. Vì sao `ResourceUnavailable` có thể dùng cho cả tài nguyên ngoài phạm vi và lần ghi không còn khớp? Quan sát nội bộ nên làm gì để vẫn chẩn đoán được?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác thực chỉ xác định chủ thể; mã tài liệu chỉ xác định đối tượng cần tìm. Quyền sửa còn phụ thuộc hành động, tổ chức, chủ sở hữu và trạng thái của tài nguyên tại lúc thực hiện.
2. Bất biến chỉ ngăn sửa đối tượng ngoài ý muốn sau khi tạo, không chứng minh nguồn dữ liệu đúng. Tầng tin cậy phải xác minh danh tính và tư cách thành viên trước khi tạo phạm vi làm việc.
3. Không. Chính sách hành động dùng chung, service diễn đạt luật trên tài nguyên, còn repository thực thi phạm vi ngay tại dữ liệu. Khi đổi luật phải đối chiếu hàm chính sách, điều kiện truy vấn đọc/ghi và ma trận kiểm thử để chúng cùng bảo vệ một bất biến.
4. Tham số ràng buộc tách giá trị khỏi cú pháp truy vấn; điều kiện phạm vi quyết định những bản ghi nào được đọc hoặc thay đổi. Dùng một cơ chế không thay thế được cơ chế còn lại.
5. Tài nguyên có thể đã đổi chủ sở hữu hoặc trạng thái chứ không chỉ đổi phiên bản. Phải đọc lại và đánh giá lại toàn bộ chính sách trước thao tác mới, nếu không quyết định dựa trên dữ liệu cũ không còn giá trị.
6. Cả hai đều không có tài nguyên đủ điều kiện để hoàn thành thao tác trong phạm vi hiện tại; thông báo nhất quán tránh trả thêm dữ kiện ngoài phạm vi. Nội bộ vẫn phân loại lý do, ghi mã tương quan và quyết định cần thiết, không ghi thông tin xác thực hoặc nội dung tài liệu.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi adapter CLI, HTTP và worker đều gọi service có cùng hợp đồng quyền, không tự viết đường ghi khác.
- [ ] Ngữ cảnh chủ thể được xác minh danh tính và thành viên; không lấy vai trò làm căn cứ trực tiếp từ lệnh người dùng.
- [ ] Vai trò, hành động chưa khai báo và ngữ cảnh thiếu dữ liệu đều có ca kiểm thử bị từ chối.
- [ ] Truy vấn chi tiết, danh sách, đếm và xuất dữ liệu dùng cùng phạm vi đọc đã định nghĩa.
- [ ] Mọi giá trị dữ liệu trong SQL dùng tham số ràng buộc; tổ chức và chủ sở hữu của phạm vi lấy từ ngữ cảnh tin cậy.
- [ ] Câu ghi giữ đủ điều kiện tài nguyên và phiên bản kỳ vọng; chỉ đúng một dòng khớp mới được báo thành công.
- [ ] Có ca khác tổ chức, khác chủ sở hữu và sai trạng thái; mỗi ca xác nhận tài liệu không đổi.
- [ ] Có ca phiên bản cũ xác nhận không ghi đè nội dung mới và không tự mở rộng điều kiện ghi.
- [ ] Dữ liệu tiêu đề được chuẩn hóa, kiểm tra kiểu và độ dài; ca lỗi giữ nguyên tiêu đề và phiên bản.
- [ ] Chủ sở hữu transaction rõ ràng; use case nhiều bước không dựa vào các commit riêng lẻ để bảo đảm toàn vẹn.
- [ ] Lỗi ngoài phạm vi được ánh xạ nhất quán; log nội bộ đủ chẩn đoán nhưng không chứa nội dung hay thông tin xác thực.
- [ ] Fixture kiểm thử độc lập và chỉ ở bộ nhớ; trước triển khai đã rà quyền kết nối dữ liệu, ngữ cảnh worker và hiệu lực cache theo phạm vi.

## Tổng kết

Điểm cốt lõi của bài học là giữ quyết định nghiệp vụ và phạm vi dữ liệu đi cùng nhau. Service làm cho quy tắc quyền trở nên rõ ràng; repository bảo đảm việc đọc và ghi không ra ngoài ranh giới đó. Mọi hành động chưa được cho phép rõ ràng đều dừng theo nguyên tắc từ chối mặc định.

## Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Tra cứu nguyên tắc từ chối mặc định, kiểm tra quyền nhất quán và thiết kế ranh giới phân quyền.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu placeholder, truyền tham số, `rowcount` và hành vi quản lý transaction của trình điều khiển; cần đối chiếu với phiên bản Python đang dùng.
- [Django: Using the authentication system](https://docs.djangoproject.com/en/stable/topics/auth/default/): Tra cứu quyền, nhóm và API kiểm tra quyền của framework; đối chiếu với chính sách tài nguyên riêng của ứng dụng, không coi quyền mô hình là toàn bộ điều kiện phạm vi.
- [Python: unittest](https://docs.python.org/3/library/unittest.html): Tra cứu fixture `setUp`/`tearDown`, assertion và kiểm tra ngoại lệ để triển khai các ca chính sách độc lập.
