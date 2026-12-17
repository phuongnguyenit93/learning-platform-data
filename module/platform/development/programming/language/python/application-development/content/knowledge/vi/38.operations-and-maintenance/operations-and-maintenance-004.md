# Chạy lệnh quản trị an toàn và ghi nhận tác động lên dữ liệu

> **Trọng tâm bài học:** thiết kế quy trình xem trước, phê duyệt đúng kế hoạch và đối chiếu tác động cho một thao tác Python có phạm vi xác định. **Nguyên tắc cốt lõi:** mọi cổng quyền hạn và trạng thái phải đạt trước khi tạo ứng viên, còn nhật ký phải phân biệt rõ dự kiến, từ chối, không đổi và dữ liệu đã lưu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách yêu cầu nghiệp vụ, xem trước tác động, phê duyệt và đối chiếu kết quả thành các bước riêng.
- Giới hạn rõ đối tượng, trường được sửa, giá trị mới và số lượng tối đa.
- Nhận biết phê duyệt đã cũ, sai phạm vi, hết hạn hoặc đã được sử dụng.
- Phân biệt số đối tượng khớp điều kiện với số đối tượng thực sự khác giá trị.
- Thiết kế nhật ký tác động có cấu trúc, kể cả trường hợp từ chối và không thay đổi.
- Nêu đúng giới hạn của mô hình trong bộ nhớ, không coi nó là cơ chế phân quyền hay nhật ký bền vững.

Cần biết hàm, tuple, dictionary, ngoại lệ và `dataclass`. Cú pháp và API thư viện chuẩn được đối chiếu với tài liệu **Python 3.13**; đây không phải hướng dẫn cài đặt hoặc đề xuất phiên bản cho môi trường triển khai.

## Bối cảnh và phạm vi

Trong vận hành ứng dụng Python, một thao tác quản trị thường đi ngoài luồng giao diện thông thường: hiệu chỉnh một thuộc tính nghiệp vụ, chuẩn bị lại dữ liệu dẫn xuất hoặc đối chiếu một kết quả xử lý. Điều cần chứng minh không chỉ là chương trình kết thúc không lỗi, mà còn là **đúng người, đúng phạm vi được duyệt, đúng thay đổi và đủ bằng chứng để đối chiếu**.

Bài này học cách thiết kế hàng rào an toàn quanh thao tác đó, không hướng dẫn vận hành hệ thống thật. Toàn bộ tình huống dùng ba vật phẩm giả lập do nhóm học tự tạo và sở hữu, chỉ có trong bộ nhớ. Ví dụ chỉ đổi một nhãn trưng bày vô hại trên một bản ứng viên, không thay đổi đầu vào. Không có lệnh shell quản trị, kết nối mạng, tài khoản, thông tin xác thực, tài nguyên trực tiếp, thao tác cơ sở dữ liệu hay lời gọi thực thi mẫu. Các kết quả bên dưới là **bằng chứng kỳ vọng viết sẵn, chưa được chạy**.

## Ranh giới của một thao tác quản trị

### Quyền đọc, quyền thay đổi và phê duyệt không đồng nghĩa

Có ba câu hỏi khác nhau:

1. **Danh tính:** ai đang yêu cầu thao tác?
2. **Phân quyền:** danh tính đó được xem hoặc đổi đối tượng nào, bằng thao tác nào?
3. **Phê duyệt thay đổi cụ thể:** kế hoạch nào đã được chấp thuận, trong thời hạn nào?

Một người xem được bản xem trước chưa chắc được phép đổi dữ liệu. Có quyền đổi nhãn cũng không có nghĩa được đổi mọi thuộc tính. Phê duyệt một kế hoạch không phải sự chấp thuận cho các kế hoạch tiếp theo. Nguyên tắc từ chối mặc định và kiểm tra quyền ở mỗi yêu cầu được mô tả trong [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Đối với công cụ Python, giao diện dòng lệnh, API và tác vụ nền nên gặp cùng một cổng quyết định nghiệp vụ. Tách đường vào không được tạo ra một đường đi bỏ qua kiểm tra. Trong bài này chỉ mô hình hóa cổng quyết định trên dữ liệu giả, không xây đường vào quản trị thật.

### Mặc định an toàn là chỉ xem trước

Xem trước phải trả lời được:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Bộ dữ liệu giả nào, đúng ID nào? |
| Thao tác | Chỉ trường nào được thay đổi? |
| Giá trị trước/sau | Thay đổi cụ thể là gì? |
| Quy mô | Khớp bao nhiêu, dự kiến đổi bao nhiêu, giới hạn bao nhiêu? |
| Tiền điều kiện | Giá trị và phiên bản trước thay đổi là gì? |
| Phê duyệt | Ai được duyệt kế hoạch, kế hoạch có còn hiệu lực không? |
| Đối chiếu | Điều gì phải giữ nguyên sau mô phỏng? |

Một bản xem trước không được âm thầm gửi thông báo, phát sinh tác vụ nền hoặc ghi nhật ký thành một hành động nghiệp vụ khác. Trong mô hình của bài, xem trước chỉ tạo giá trị Python để đọc và đối chiếu.

## Sản phẩm mẫu: đổi nhãn một vật phẩm giả lập

Sản phẩm mẫu đầu-cuối gồm hợp đồng dữ liệu ở mục này, hai khối mô hình Python ở các mục tiếp theo và bộ bảng kết quả tại mục **Bằng chứng kỳ vọng**. Đầu ra hoàn chỉnh là bản xem trước, tuple ứng viên và bản ghi tác động được mô tả tĩnh; người học chỉ đọc và đối chiếu, không thực thi các khối mã.

Nhóm học sở hữu bộ dữ liệu `owned-synthetic-catalog-v1` dưới đây. Mỗi hàng gồm ID, nhãn và phiên bản. Không hàng nào đại diện cho khách hàng, giao dịch hay tài sản có thật.

| ID | Nhãn ban đầu | Phiên bản |
|---|---|---:|
| DEMO-101 | thường | 1 |
| DEMO-102 | thường | 1 |
| DEMO-103 | gợi ý | 1 |

Yêu cầu `case-demo-01`: đề xuất đổi nhãn của **DEMO-101** từ `thường` sang `gợi ý`.

Hợp đồng học tập:

- Chỉ được chọn **đúng một ID** trong ba ID giả lập. Không có lựa chọn toàn bộ, ký tự đại diện hay bộ lọc bỏ trống.
- Chỉ đổi trường `badge`, với hai giá trị hợp lệ `thường` và `gợi ý`.
- Không thêm hoặc bỏ hàng, không đổi ID, không sửa hàng ngoài phạm vi.
- Tăng phiên bản của hàng đổi nhãn đúng một đơn vị. Hàng đã có nhãn đích không tăng phiên bản.
- Bản xem trước phải ghi cả giá trị trước và phiên bản. Nếu một trong hai khác lúc đối chiếu thì dừng, không tự làm mới kế hoạch đã duyệt.
- Kết quả chỉ là **tuple ứng viên mới**. Bộ dữ liệu đầu vào luôn giữ nguyên.

Với yêu cầu này: `matched_count = 1`, `planned_changes = 1`, giới hạn thay đổi là `1`. Nếu chọn DEMO-103 với nhãn đích `gợi ý`, vẫn có một hàng khớp nhưng số thay đổi là `0`. Không được dùng số hàng khớp để báo thành công thay đổi.

## Quy trình quyết định và các điểm dừng

```mermaid
flowchart TD
    A["Yêu cầu giới hạn rõ ràng"] --> B{"Quyền xem và phạm vi dữ liệu giả hợp lệ?"}
    B -->|Không| X["Từ chối; giữ nguyên đầu vào"]
    B -->|Có| C["Bản xem trước và dấu vân tay kế hoạch"]
    C --> D["Quyết định cho đúng kế hoạch từ nguồn đã kiểm chứng"]
    D --> E{"Quyền đổi, phê duyệt, thời hạn và ID chưa dùng đều đạt?"}
    E -->|Không| X
    E -->|Có| F{"Giá trị và phiên bản nguồn còn khớp?"}
    F -->|Không| X
    F -->|Có| G["Tạo tuple ứng viên và bằng chứng trong bộ nhớ"]
    G --> H{"Số thay đổi và hàng ngoài phạm vi đúng hợp đồng?"}
    H -->|Không| X
    H -->|Có| I["Báo kết quả MODELED; persisted là false"]
```

Bất kỳ điều kiện bắt buộc nào không đạt đều dẫn tới từ chối, không tự thu hẹp, mở rộng hay đoán lại ý định. Thay đổi phạm vi hoặc giá trị đích cần một bản xem trước và quyết định mới. Việc ràng buộc quyết định vào đúng nội dung, có bước kiểm tra cuối và thời hạn hiệu lực phù hợp với các nguyên tắc trong [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Hai kiểu “cũ” cần phân biệt:

- **Kế hoạch cũ:** dữ liệu không còn đúng trạng thái đã được xem và duyệt.
- **Quyết định cũ:** quyết định hết hạn, bị thu hồi hoặc đã dùng cho yêu cầu đó.

Quyền phải được đánh giá lại tại cổng cuối. Một quyết định phê duyệt còn hạn không thay thế việc kiểm tra quyền hiện hành. Nếu thiếu bằng chứng đáng tin cậy, kết quả đúng là dừng, không phải tìm cách chạy tiếp.

## Mô hình Python thuần: tạo bản xem trước

Các đoạn dưới đây ghép thành một mô hình để **đọc mã và suy luận**, không có đoạn gọi hàm hay điểm vào chương trình. Không nối chúng với dữ liệu hoặc dịch vụ thật.

Để giữ ranh giới rõ ràng, mô hình chỉ chấp nhận đúng bộ ba ID giả và đúng schema. `dataclass(frozen=True)` giúp tránh gán lại trường theo cách thông thường, nhưng không phải hàng rào chống sửa đổi có chủ đích. Type annotation cũng không tự kiểm tra kiểu ở thời gian chạy. Các cấu trúc bên dưới dùng trường vô hướng và tuple; không có danh sách lồng nhau có thể bị sửa ngoài ý muốn. Xem [tài liệu dataclasses của Python 3.13](https://docs.python.org/3.13/library/dataclasses.html) về `frozen`, `replace` và `asdict`.

```python
from dataclasses import asdict, dataclass, replace
from datetime import datetime
import hashlib
import json

DATASET = "owned-synthetic-catalog-v1"
OPERATION = "demo.set_display_badge"
IDS = frozenset({"DEMO-101", "DEMO-102", "DEMO-103"})
BADGES = frozenset({"thường", "gợi ý"})
MAX_CHANGES = 1


class Refused(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    item_id: str
    badge: str
    version: int


@dataclass(frozen=True)
class Plan:
    schema_version: int
    dataset: str
    request_id: str
    operation: str
    target_id: str
    before: Item
    after_badge: str
    matched_count: int
    planned_changes: int
    max_changes: int


# Dữ liệu tự tạo, chỉ mô tả trong tài liệu; không nạp từ nguồn nào.
DEMO_ROWS = (
    Item("DEMO-101", "thường", 1),
    Item("DEMO-102", "thường", 1),
    Item("DEMO-103", "gợi ý", 1),
)


def validate_demo_rows(rows: tuple[Item, ...]) -> None:
    if type(rows) is not tuple or len(rows) != 3:
        raise Refused("INVALID_FIXTURE")
    if any(type(row) is not Item for row in rows):
        raise Refused("INVALID_FIXTURE")
    if frozenset(row.item_id for row in rows) != IDS:
        raise Refused("INVALID_FIXTURE")
    for row in rows:
        if row.badge not in BADGES:
            raise Refused("INVALID_FIXTURE")
        if type(row.version) is not int or row.version < 1:
            raise Refused("INVALID_FIXTURE")


def preview_demo(
    rows: tuple[Item, ...],
    request_id: str,
    target_id: str,
    after_badge: str,
    readable_ids: frozenset[str],
) -> Plan:
    # readable_ids là dữ kiện quyền đọc giả lập đã cho, không lấy từ cờ CLI.
    if target_id not in readable_ids:
        raise Refused("PREVIEW_NOT_ALLOWED")
    if target_id not in IDS or after_badge not in BADGES:
        raise Refused("OUT_OF_DEMO_SCOPE")
    if type(request_id) is not str or not 1 <= len(request_id) <= 40:
        raise Refused("INVALID_REQUEST_ID")
    validate_demo_rows(rows)
    before = next(row for row in rows if row.item_id == target_id)
    return Plan(
        schema_version=1,
        dataset=DATASET,
        request_id=request_id,
        operation=OPERATION,
        target_id=target_id,
        before=before,
        after_badge=after_badge,
        matched_count=1,
        planned_changes=int(before.badge != after_badge),
        max_changes=MAX_CHANGES,
    )


def plan_fingerprint(plan: Plan) -> str:
    encoded = json.dumps(
        asdict(plan),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
```

Dấu vân tay bao phủ ID yêu cầu, bộ dữ liệu, thao tác, ID mục tiêu, trạng thái trước, giá trị đích và giới hạn. Không chỉ băm số lượng hàng, vì hai kế hoạch khác nhau có thể cùng đổi một hàng.

`json.dumps` tạo chuỗi; `sort_keys` và `separators` được cố định để mô hình này có cùng cách biểu diễn khi cùng nội dung. Schema chỉ dùng chuỗi, số nguyên và cấu trúc hữu hạn, không có số thực hay đối tượng tùy biến. Đây là quy ước mã hóa nội bộ của ví dụ, **không phải tuyên bố về chuẩn JSON canonical cho mọi ngôn ngữ**. Tham khảo [tài liệu json của Python 3.13](https://docs.python.org/3.13/library/json.html).

`sha256(...).hexdigest()` tạo dấu vân tay dạng thập lục phân theo [tài liệu hashlib của Python 3.13](https://docs.python.org/3.13/library/hashlib.html). Dấu vân tay giúp đối chiếu nội dung, **không chứng minh ai đã duyệt**, không phải chữ ký, không phải bí mật và không tự chống giả mạo. Nếu một người tự sửa được cả kế hoạch lẫn bản ghi quyết định thì chỉ so hai hash không tạo ra sự tin cậy.

## Phê duyệt: dữ kiện đáng tin khác với tham số yêu cầu

Trước khi xem mô hình tiếp theo, phải tách hai nguồn dữ liệu:

| Dữ kiện yêu cầu | Dữ kiện quyết định |
|---|---|
| Người yêu cầu muốn đổi ID nào, nhãn nào | Chính sách cho phép người đó làm gì |
| Có thể chưa hợp lệ | Phải có nguồn đáng tin và được kiểm tra độc lập |
| Không tự cấp quyền | Không do người yêu cầu tự khai bằng một cờ xác nhận |

Một câu trả lời “đồng ý” mơ hồ chưa đủ nếu không biết nó áp dụng cho phiên bản kế hoạch nào. Bản ghi xem xét của tình huống phải gắn với dấu vân tay của kế hoạch `case-demo-01`, người yêu cầu giả lập `operator-demo` và người duyệt giả lập `reviewer-demo`. Hai nhãn này là mã vai trò trong bài tập, không phải tài khoản hoặc thông tin xác thực.

Mô hình dưới đây nhận một `ReviewFixture`: **dữ kiện giả lập về một quyết định đã được kiểm chứng ở bên ngoài mô hình**. Nó không cung cấp cách phát hành phê duyệt, đăng nhập hoặc xác minh người duyệt. `currently_writable_ids`, `readable_ids` và `used_request_ids` cũng chỉ là dữ kiện kiểm soát giả. Không được thay thế một dịch vụ chính sách thực bằng cách cho người gọi tự tạo các giá trị này.

Quy tắc học tập chọn một khoảng hiệu lực cố định từ `2030-01-01T09:00:00+00:00` đến trước `2030-01-01T09:10:00+00:00`. Mốc đối chiếu là `2030-01-01T09:05:00+00:00`. Đây là thời gian giả lập, không phải thời điểm thực tế hoặc thời lượng khuyến nghị cho mọi hệ thống. Các `datetime` phải có thông tin múi giờ; bài dùng offset UTC rõ ràng. Python phân biệt thời gian có và không có thông tin múi giờ, xem [datetime của Python 3.13](https://docs.python.org/3.13/library/datetime.html#aware-and-naive-objects).

## Mô hình tạo ứng viên sau các cổng kiểm tra

Hàm `model_demo_change` không lưu dữ liệu. Nó trả về ba giá trị mới: tuple ứng viên, một bản ghi bằng chứng và tập ID yêu cầu đã mô phỏng. Trường hợp từ chối trả lại tuple đầu vào cùng số thay đổi bằng không. Tên trạng thái cố ý dùng `MODELED`, không dùng `COMMITTED` hay `PERSISTED`.

```python
@dataclass(frozen=True)
class ReviewFixture:
    review_ref: str
    actor_ref: str
    reviewer_ref: str
    request_id: str
    plan_hash: str
    allowed: bool
    issued_at: datetime
    expires_at: datetime


def has_timezone(value: datetime) -> bool:
    return (
        isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
    )


def model_demo_change(
    rows: tuple[Item, ...],
    plan: Plan,
    review: ReviewFixture | None,
    currently_writable_ids: frozenset[str],
    used_request_ids: frozenset[str],
    now: datetime,
):
    # Hàm chỉ có tiền điều kiện kiểu dữ liệu nội bộ như mô tả trong bài.
    # Không phải bộ phân tích hoặc xác minh đầu vào từ bên ngoài.
    fingerprint = plan_fingerprint(plan)

    def outcome(status, reason, candidate, changed, used):
        audit = {
            "schema_version": 1,
            "event_type": "demo.change_model",
            "dataset": DATASET,
            "operation": OPERATION,
            "request_id": plan.request_id,
            "plan_hash": fingerprint,
            "target_id": plan.target_id,
            "review_ref": review.review_ref if review else None,
            "actor_ref": review.actor_ref if review else None,
            "reviewer_ref": review.reviewer_ref if review else None,
            "event_time": now.isoformat() if has_timezone(now) else None,
            "status": status,
            "reason": reason,
            "planned_changes": plan.planned_changes,
            "modeled_changes": changed,
            "persisted": False,
        }
        if status != "REFUSED":
            after = next(r for r in candidate if r.item_id == plan.target_id)
            audit["before"] = asdict(plan.before)
            audit["after_candidate"] = asdict(after)
        return candidate, audit, used

    def refuse(reason):
        return outcome("REFUSED", reason, rows, 0, used_request_ids)

    if plan.target_id not in currently_writable_ids:
        return refuse("CHANGE_NOT_ALLOWED")
    if review is None or review.allowed is not True:
        return refuse("REVIEW_REQUIRED")
    if (review.actor_ref, review.reviewer_ref) != (
        "operator-demo", "reviewer-demo"
    ):
        return refuse("WRONG_DEMO_PARTICIPANTS")
    if not review.review_ref:
        return refuse("MISSING_REVIEW_REFERENCE")
    if review.request_id != plan.request_id or review.plan_hash != fingerprint:
        return refuse("REVIEW_PLAN_MISMATCH")
    if not all(has_timezone(t) for t in (
        now, review.issued_at, review.expires_at
    )):
        return refuse("INVALID_TIME_EVIDENCE")
    if not review.issued_at <= now < review.expires_at:
        return refuse("REVIEW_NOT_CURRENT")
    if plan.request_id in used_request_ids:
        return refuse("REQUEST_ALREADY_MODELED")

    try:
        # Dựng lại kế hoạch để kiểm tra cả schema cố định và trạng thái trước.
        fresh = preview_demo(
            rows, plan.request_id, plan.target_id, plan.after_badge, IDS
        )
    except Refused as error:
        return refuse(str(error))
    if fresh != plan:
        return refuse("PLAN_OR_SOURCE_CHANGED")
    if not 0 <= plan.planned_changes <= MAX_CHANGES:
        return refuse("CHANGE_LIMIT_EXCEEDED")

    candidate = tuple(
        replace(row, badge=plan.after_badge, version=row.version + 1)
        if row.item_id == plan.target_id and row.badge != plan.after_badge
        else row
        for row in rows
    )
    changed = sum(old != new for old, new in zip(rows, candidate))
    if changed != plan.planned_changes:
        return refuse("RESULT_COUNT_MISMATCH")
    if any(
        old != new
        for old, new in zip(rows, candidate)
        if old.item_id != plan.target_id
    ):
        return refuse("OUT_OF_SCOPE_DIFFERENCE")

    next_used = used_request_ids | frozenset({plan.request_id})
    status = "MODELED_CHANGE" if changed else "MODELED_NOOP"
    return outcome(status, "CHECKS_PASSED", candidate, changed, next_used)
```

Các điểm cần đọc kỹ:

- `fresh != plan` không tự thay `plan` bằng kế hoạch mới. Nó từ chối khi phiên bản, nhãn hoặc các trường kế hoạch khác không còn khớp.
- Nhánh tạo ứng viên chỉ tạo `Item` mới cho hàng cần đổi; các hàng còn lại là đối tượng bất biến được dùng lại. Đầu vào không bị gán lại hay sửa trường.
- Giới hạn một hàng là một phần thiết kế, không chỉ là thông báo hiển thị cho người dùng.
- Sự cho phép phê duyệt và quyền đổi hiện hành đều phải đạt. Thiếu một trong hai vẫn bị từ chối.
- `allowed is True` không coi các giá trị như chuỗi `"true"` là quyết định hợp lệ.
- Bản ghi trước/sau chỉ chứa trường nghiệp vụ giả đã cho. Không ghi tràn dữ liệu khác.
- Trường hợp không có thay đổi vẫn tiêu thụ ID yêu cầu trong mô hình để không tái sử dụng cùng quyết định.

Mô hình giả định các đối tượng nội bộ có đúng kiểu đã định nghĩa. Lỗi schema của dữ liệu bên ngoài, xác minh danh tính, thu hồi quyết định, lưu trữ, tính đồng thời và lỗi hạ tầng **không được triển khai** ở đây. Việc so mã `operator-demo` không xác thực một người; bộ nhớ của hàm không phải nguồn quyền hạn. Những giới hạn này không được che đi khi giải thích kết quả.

## Bằng chứng kỳ vọng: phân biệt thiết kế với kết quả đã quan sát

Không có hàm nào được gọi trong bài. Các bảng sau là kết quả suy luận để người học tự đối chiếu, không phải log thu được từ một lần chạy.

### Bản xem trước dự kiến

| Trường | Giá trị kỳ vọng |
|---|---|
| dataset | owned-synthetic-catalog-v1 |
| request_id | case-demo-01 |
| operation | demo.set_display_badge |
| target_id | DEMO-101 |
| before | nhãn thường, phiên bản 1 |
| after_badge | gợi ý |
| matched_count | 1 |
| planned_changes | 1 |
| max_changes | 1 |
| plan_hash | ký hiệu H1, không phải chuỗi hash được tính sẵn |

`H1` chỉ là tên dùng trên giấy cho `plan_fingerprint` của đúng kế hoạch trên. Không đưa `H1` vào mô hình như thể đó là giá trị băm hợp lệ. Bài không bịa ra một hash thực hoặc tuyên bố đã tính hash.

### Hồ sơ quyết định giả lập để suy luận

- Tham chiếu xem xét: `review-demo-01`.
- Người yêu cầu: `operator-demo`; người duyệt: `reviewer-demo`.
- Phạm vi quyền đổi hiện hành: chỉ DEMO-101.
- Quyết định: cho phép đúng `case-demo-01` với dấu vân tay ký hiệu H1.
- Thời gian: khoảng hiệu lực và mốc đối chiếu giả lập đã nêu.
- Tập yêu cầu đã mô phỏng: rỗng trước lần đối chiếu này.

Đây là hồ sơ mô tả, không phải thông tin xác thực và không phải bằng chứng có thể dùng ngoài bài tập.

### Ứng viên và nhật ký dự kiến

| ID | Nhãn ở đầu vào, vẫn giữ nguyên | Nhãn ứng viên | Phiên bản đầu vào → ứng viên |
|---|---|---|---|
| DEMO-101 | thường | gợi ý | 1 → 2 |
| DEMO-102 | thường | thường | 1 → 1 |
| DEMO-103 | gợi ý | gợi ý | 1 → 1 |

Bản ghi dự kiến có `status = MODELED_CHANGE`, `reason = CHECKS_PASSED`, `planned_changes = 1`, `modeled_changes = 1`, `persisted = false`. Phần `before` là DEMO-101/`thường`/1; `after_candidate` là DEMO-101/`gợi ý`/2. Tập ID trả về có thêm `case-demo-01`.

Không được diễn giải bản ghi này thành “đã cập nhật dữ liệu”. Cách báo đúng là: **thiết kế dự kiến tạo được một ứng viên đổi nhãn; chưa thực thi, chưa lưu và chưa chứng minh khả năng ghi bền vững**.

### Phân tích thiết kế của sản phẩm mẫu

1. **Tách xem trước khỏi tạo ứng viên:** `Plan` ghi đúng trạng thái trước để người duyệt có đối tượng đối chiếu ổn định. Xem trước không tiêu thụ yêu cầu, không tạo tác vụ và không được coi là đã cho phép thay đổi.
2. **Ràng buộc quyết định với toàn bộ nội dung:** dấu vân tay gồm cả ID yêu cầu, đối tượng, phiên bản, nhãn đích và giới hạn, tránh dùng một quyết định cho hai kế hoạch chỉ tình cờ có cùng số đếm. Nguồn quyết định vẫn phải đáng tin độc lập vì hash không xác thực người duyệt.
3. **Giới hạn tác động bằng hợp đồng:** đúng một ID, một trường nghiệp vụ và tối đa một hàng khác giá trị làm cho bảng trước/sau có thể kiểm tra đầy đủ. Tuple cùng các `Item` bất biến giúp mô tả ứng viên mà không sửa đầu vào; đây không phải biện pháp chống giả mạo.
4. **Đo và báo đúng mức bằng chứng:** tách số khớp, số dự kiến và số khác giá trị; không tăng phiên bản khi không đổi nhãn. `persisted = false` ngăn bản ghi kỳ vọng bị đọc nhầm thành xác nhận đã lưu.

**Nhánh biên đầu-cuối:** giả sử sau khi duyệt H1, DEMO-101 vẫn mang nhãn `thường` nhưng đã ở phiên bản 2, còn mọi cổng khác đều đạt. Kế hoạch mới suy luận từ nguồn không còn bằng kế hoạch đã duyệt, nên kết quả kỳ vọng là `REFUSED / PLAN_OR_SOURCE_CHANGED`, số thay đổi 0, trả lại đầu vào hiện tại, không có phần trước/sau và không tiêu thụ ID yêu cầu. Không thay phiên bản trong kế hoạch cũ cho khớp; một ý định tiếp theo cần kế hoạch và xem xét mới. Đây vẫn là suy luận tĩnh, không phải kết quả chạy thử.

## Nhật ký tác động phải giúp trả lời điều gì?

Nhật ký tác động khác một thông báo “xong”. Nó phải giúp liên kết yêu cầu, kế hoạch, quyết định và kết quả. OWASP đề nghị ghi đủ bối cảnh sự kiện và tránh đưa bí mật hay dữ liệu nhạy cảm không cần thiết vào log; xem [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Với tình huống này, hợp đồng bằng chứng của nhóm gồm:

| Nhóm trường | Nội dung trong bài tập |
|---|---|
| Định dạng | schema_version, event_type |
| Liên kết | request_id, plan_hash, review_ref |
| Chủ thể | actor_ref, reviewer_ref giả lập |
| Phạm vi | dataset, operation, target_id |
| Thời điểm | event_time có offset UTC |
| Kết quả | status, reason, planned_changes, modeled_changes |
| Tác động | before và after_candidate khi đã qua cổng kiểm tra |
| Ranh giới | persisted luôn là false |

Nếu từ chối, không được ghi thông điệp thành công hoặc tăng số thay đổi. Mô hình bỏ phần trước/sau ở nhánh từ chối, nhưng vẫn có mã lý do và ID liên kết. Một quyết định xem trước bị từ chối cần một sự kiện riêng trong thiết kế giao diện; hàm `preview_demo` hiện chỉ phát ngoại lệ, chưa phải một hệ thống thu thập nhật ký đầy đủ.

Một dictionary hoặc một dòng JSON chưa phải kho kiểm toán. Tính bền vững, quyền xem, quyền bổ sung, bảo vệ sửa đổi, thời gian lưu giữ và theo dõi gián đoạn cần một thiết kế riêng. Không tuyên bố “audit hoàn tất” chỉ vì có biến tên `audit`.

Cũng không nên ghi toàn bộ tham số thô hoặc toàn bộ đối tượng lỗi. Trong bài, các mã từ chối do chương trình chọn sẵn. Những nhãn nhạy cảm hoặc nội dung do người dùng nhập không có mặt trong fixture và không được bổ sung để “làm ví dụ thực tế hơn”.

## Đọc các ca kiểm tra âm tính trước khi tin vào ca thuận

Dùng bảng này làm bài kiểm tra trên giấy. Mỗi ca độc lập, bắt đầu lại từ fixture ban đầu trừ khi cột dữ kiện nói khác. Không cộng dồn các ca và không thực thi.

| Ca | Dữ kiện thay đổi so với ca thuận | Kỳ vọng | Tác động lên đầu vào |
|---|---|---|---|
| Không có quyền xem | DEMO-101 không nằm trong readable_ids | PREVIEW_NOT_ALLOWED, không có Plan | Không đổi |
| ID ngoài bài | Chọn DEMO-999, có quyền đọc giả cho ID đó | OUT_OF_DEMO_SCOPE | Không đổi |
| Không có quyền đổi | currently_writable_ids rỗng | REFUSED / CHANGE_NOT_ALLOWED | Không đổi |
| Thiếu quyết định | review không có | REFUSED / REVIEW_REQUIRED | Không đổi |
| Quyết định không cho phép | allowed là False | REFUSED / REVIEW_REQUIRED | Không đổi |
| Sai kế hoạch | review.plan_hash không khớp dấu vân tay kế hoạch | REFUSED / REVIEW_PLAN_MISMATCH | Không đổi |
| Hết hạn | now bằng đúng expires_at | REFUSED / REVIEW_NOT_CURRENT | Không đổi |
| Thời gian không rõ múi giờ | now thiếu offset | REFUSED / INVALID_TIME_EVIDENCE | Không đổi |
| Yêu cầu đã dùng | tập used có case-demo-01 | REFUSED / REQUEST_ALREADY_MODELED | Không đổi |
| Nguồn đã khác | DEMO-101 ở phiên bản 2, kế hoạch vẫn ghi 1 | REFUSED / PLAN_OR_SOURCE_CHANGED | Không đổi |
| Hàng không cần đổi | Kế hoạch riêng cho DEMO-103 → gợi ý, được duyệt đúng | MODELED_NOOP, số đổi 0, không tăng phiên bản | Không đổi |

Mã lỗi phụ thuộc thứ tự cổng kiểm tra. Ca nguồn đã khác giả định quyền, quyết định, thời gian và lịch sử đều hợp lệ; nếu đồng thời thiếu quyền đổi thì cổng quyền đổi từ chối trước. Kiểm tra một nguyên nhân mỗi ca giúp giải thích kết quả thay vì đoán từ một thông báo chung.

### Chạy lại có hai ý nghĩa khác nhau

- **Dùng lại cùng ID và cùng quyết định:** mô hình từ chối bằng `REQUEST_ALREADY_MODELED` nếu nhận tập `next_used` của lần trước. Đây là mô hình tiêu thụ một lần trên giấy.
- **Lập kế hoạch mới cho một trạng thái đã đạt đích:** với một ID yêu cầu khác, xem trước và quyết định riêng, kết quả có thể là `MODELED_NOOP`.

Việc gán nhãn đích vốn có tính lặp lại không đồng nghĩa cả quy trình có tính xử lý đúng một lần. Nhật ký, tăng phiên bản hoặc thông báo có thể bị lặp nếu thiết kế không kiểm soát. Tập `frozenset` trả về chỉ đủ cho một chuỗi suy luận trong bộ nhớ; không giải quyết hai tiến trình cùng nhận yêu cầu hoặc mất trạng thái khi tiến trình dừng.

## Khi có sai lệch hoặc kết quả chưa rõ

Không xử lý sai lệch bằng cách mở quyền, bỏ cổng kiểm tra hoặc tự đổi kế hoạch cho khớp dữ liệu hiện tại. Cách phân tích an toàn trong phạm vi bài:

1. Giữ nguyên đầu vào và ghi nhận mã từ chối kỳ vọng.
2. Đối chiếu lại ID, giá trị trước, phiên bản và dấu vân tay của kế hoạch đang xét.
3. Nếu ý định thay đổi, mô tả một kế hoạch mới để xem và phê duyệt lại.
4. Không gọi một kết quả chưa xác định là “không đổi” hoặc “thành công”.

Trong mô hình này không có trạng thái lưu dở dang vì không có bước lưu. Với một thiết kế ứng dụng có dữ liệu bền vững, cần đặc tả riêng cách đảm bảo nhất quán giữa tác động, nhật ký và việc đánh dấu yêu cầu đã xử lý. Kiểm tra phiên bản rồi ghi ở hai thời điểm tách biệt không tự loại bỏ xung đột. Đó là yêu cầu kiến trúc phải được thẩm định trong môi trường được cấp phép, không phải chức năng đã có ở ví dụ.

Tương tự, “đổi lại nhãn cũ” là một yêu cầu nghiệp vụ mới, không phải cái cớ để khôi phục mù quáng: có thể đã có thay đổi hợp lệ khác sau đó. Bài này không cung cấp mã đảo ngược, không khôi phục hoặc sửa cơ sở dữ liệu thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong bài |
|---|---|---|
| Báo “đổi 1 hàng” vì `matched_count = 1` | Nhầm số khớp với số khác giá trị; ca DEMO-103 bị báo quá tác động | Ghi riêng `planned_changes` và `modeled_changes`; DEMO-103 → `gợi ý` có cả hai bằng 0 |
| Coi `allowed=True` do người yêu cầu tự khai là phê duyệt | Trộn dữ kiện yêu cầu với nguồn quyền hạn; người yêu cầu có thể tự quyết | Chỉ phân tích `ReviewFixture` như dữ kiện giả về quyết định đã được kiểm chứng bên ngoài; không bổ sung cờ tự duyệt |
| Coi hash trùng nhau là bằng chứng đúng người duyệt | Hash chỉ đối chiếu nội dung; sửa được cả hai bên thì vẫn có thể trùng | Tách kiểm chứng nguồn quyết định khỏi dấu vân tay; ghi rõ mô hình chưa xác thực danh tính |
| Tự làm mới kế hoạch khi phiên bản nguồn đổi | Nội dung được duyệt không còn là nội dung đang xét | Giữ nguyên kế hoạch, dự kiến `PLAN_OR_SOURCE_CHANGED`; mô tả yêu cầu mới để xem trước và duyệt lại thay vì sửa quyết định cũ |
| Dùng lại cùng ID vì nhãn đích có tính lặp lại | Bỏ qua việc quyết định đã dùng và nguy cơ lặp bằng chứng | Trong chuỗi suy luận dùng tập `next_used`; cùng ID bị `REQUEST_ALREADY_MODELED`. Không tuyên bố tập trong bộ nhớ giải quyết đồng thời |
| Gọi bản ghi `audit` là chứng cứ đã lưu thành công | Tên biến không chứng minh lưu trữ hay kho kiểm toán bền vững | Giữ `persisted=false`, dùng từ “kỳ vọng”; nêu riêng những bảo đảm hạ tầng chưa được triển khai |
| Ghi nguyên tham số hoặc lỗi thô để “đủ log” | Dữ liệu không cần thiết có thể lộ ra, khó đối chiếu với hợp đồng | Chỉ liệt kê các trường nghiệp vụ giả và mã lý do đã định; nhánh từ chối không thêm ảnh chụp trước/sau |

## Bài thực hành

Mỗi bài độc lập, chỉ dùng ba hàng giả của sản phẩm mẫu và trả lời bằng bảng hoặc văn bản. Không gọi hàm, tính hash thực, chạy mã, ghi dữ liệu hay nối với dịch vụ nào. Các ký hiệu H2, H3, H4 dưới đây chỉ là tên trên giấy cho đúng dấu vân tay của từng kế hoạch, không phải chuỗi hash dùng được trong chương trình.

### Bài 1. Lập bản xem trước có đủ phạm vi

Đầu vào: fixture ban đầu, yêu cầu `practice-demo-01`, mục tiêu DEMO-102, nhãn đích `gợi ý`, quyền xem giả lập chỉ gồm DEMO-102. Chưa xét bước phê duyệt.

Đầu ra: bảng đủ 10 trường của `Plan`, dùng cách biểu diễn ID/nhãn/phiên bản cho `before`; ký hiệu dấu vân tay kế hoạch là H2 ở một dòng riêng. Nêu chính xác đầu vào và ID yêu cầu đã dùng có bị thay đổi ở bước xem trước không.

### Bài 2. Phân tích trường hợp không cần đổi nhãn

Đầu vào: fixture ban đầu, kế hoạch riêng `practice-demo-02` cho DEMO-103 → `gợi ý`, dấu vân tay ký hiệu H3. Quyết định `review-demo-02` của hai vai trò giả lập đã nêu cho phép đúng kế hoạch H3; quyền đổi hiện hành chỉ gồm DEMO-103, tập yêu cầu đã dùng rỗng. Dùng khoảng hiệu lực và mốc đối chiếu có múi giờ của sản phẩm mẫu; mọi cổng còn lại hợp lệ.

Đầu ra: trạng thái, lý do, ba số đếm khớp/dự kiến/mô hình hóa, phiên bản của ba hàng ứng viên, tập ID yêu cầu trả về và giá trị `persisted`. Giải thích vì sao không tăng phiên bản nhưng vẫn đánh dấu ID đã dùng trong mô hình.

### Bài 3. Từ chối kế hoạch không còn khớp nguồn

Đầu vào: kế hoạch gốc `case-demo-01` và quyết định H1 của sản phẩm mẫu, nhưng tuple nguồn hiện tại có DEMO-101/`thường`/2; hai hàng còn lại giữ nguyên. Quyền đổi, quyết định, múi giờ, thời hạn đều hợp lệ; tập ID yêu cầu đã dùng rỗng.

Đầu ra: bản mô tả đủ trạng thái, mã lý do, số thay đổi, tuple được trả về, tập ID đã dùng và sự có mặt/vắng mặt của `before`, `after_candidate` trong bản ghi. Đề xuất bước xem xét tiếp theo bằng văn bản, không sửa nguồn hay kế hoạch đã duyệt.

### Bài 4. Thiết kế hợp đồng nghiệm thu và báo cáo

Đầu vào: hai ca độc lập đều bắt đầu từ fixture ban đầu, cùng muốn DEMO-101 → `gợi ý`, quyền đọc/đổi hiện hành đúng phạm vi và mốc đối chiếu như sản phẩm mẫu. Ca A dùng `practice-demo-04a`, kế hoạch H4, quyết định hợp lệ `review-demo-04a` với hai vai trò giả lập đúng; tập đã dùng rỗng. Ca B dùng `practice-demo-04b`, có kế hoạch riêng nhưng không có quyết định; tập đã dùng rỗng. Các dữ kiện không nêu thay đổi đều hợp lệ.

Đầu ra: một bảng nghiệm thu cho hai ca, gồm trạng thái/lý do, thay đổi kỳ vọng, bằng chứng liên kết, có hay không phần trước/sau, trạng thái lưu và tập ID trả về. Viết một câu báo cáo cho mỗi ca, kèm hai loại dữ liệu không nên đưa vào bản ghi; không dùng cách diễn đạt “đã cập nhật”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng kế hoạch kỳ vọng:

| Trường | Giá trị |
|---|---|
| schema_version | 1 |
| dataset | owned-synthetic-catalog-v1 |
| request_id | practice-demo-01 |
| operation | demo.set_display_badge |
| target_id | DEMO-102 |
| before | DEMO-102 / thường / 1 |
| after_badge | gợi ý |
| matched_count | 1 |
| planned_changes | 1 |
| max_changes | 1 |

Dấu vân tay H2 nằm ngoài `Plan`, không phải trường thứ 11 của kế hoạch. Xem trước chỉ tạo giá trị kế hoạch nên đầu vào và lịch sử ID không đổi; chưa có cổng nào tiêu thụ yêu cầu hoặc tạo ứng viên.

**Bài 2.** Kỳ vọng `MODELED_NOOP / CHECKS_PASSED`; số khớp 1, số dự kiến 0, số mô hình hóa 0. Cả ba phiên bản ứng viên đều là 1, đầu vào không đổi, tập trả về chứa `practice-demo-02`, `persisted=false`. Nhãn đích đã có nên không tăng phiên bản; ID vẫn được tiêu thụ theo quy tắc một quyết định cho một yêu cầu, không phụ thuộc số hàng đổi.

**Bài 3.** Kỳ vọng `REFUSED / PLAN_OR_SOURCE_CHANGED`, số mô hình hóa 0, trả lại tuple hiện tại: DEMO-101/`thường`/2, DEMO-102/`thường`/1, DEMO-103/`gợi ý`/1. Tập đã dùng vẫn rỗng; `before` và `after_candidate` đều vắng ở nhánh từ chối; `persisted=false`. Dữ liệu mới khác phiên bản trước đã duyệt dù nhãn vẫn giống. Bước tiếp theo là mô tả lại ý định, xem trước trạng thái hiện tại và xin quyết định riêng, không sửa kế hoạch H1 cho khớp.

**Bài 4.** Bảng đối chiếu kỳ vọng:

| Ca | Trạng thái / lý do | Dự kiến / mô hình hóa | Liên kết chính | Trước/sau ứng viên | Lưu | Tập ID trả về |
|---|---|---|---|---|---|---|
| A | MODELED_CHANGE / CHECKS_PASSED | 1 / 1 | practice-demo-04a, H4, review-demo-04a; hai vai trò giả lập đúng | DEMO-101/thường/1 → DEMO-101/gợi ý/2 | persisted=false | Chỉ practice-demo-04a |
| B | REFUSED / REVIEW_REQUIRED | 1 / 0 | practice-demo-04b, dấu vân tay của kế hoạch riêng; review_ref, actor_ref, reviewer_ref đều là None | Không có | persisted=false | Rỗng |

Bản ghi còn có schema, loại sự kiện, dataset, thao tác, ID đích và thời gian theo hợp đồng chung. A: “Ca A dự kiến tạo một ứng viên đổi nhãn DEMO-101 và giữ nguyên hai hàng khác; chưa thực thi hoặc lưu.” B: “Ca B dự kiến bị từ chối vì thiếu quyết định, không tạo thay đổi và không tiêu thụ ID.” Không ghi thông tin xác thực hay dữ liệu cá nhân thật; bài cũng không có chúng để thu thập. Các câu báo cáo phân biệt mức bằng chứng và không hứa khả năng vận hành chưa được kiểm chứng.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Chỉ dùng bảng dữ liệu giả lập và hợp đồng đã cho, trả lời bằng văn bản:

1. Vì sao một bản xem trước ghi “khớp 1 hàng” chưa đủ để phê duyệt?
2. Đối với DEMO-103 với nhãn đích `gợi ý`, ba đại lượng `matched_count`, `planned_changes` và phiên bản ứng viên là gì?
3. Nếu DEMO-101 vẫn có nhãn `thường` nhưng phiên bản đã tăng từ 1 lên 2 sau lúc duyệt, mô hình nên làm gì? Vì sao không chỉ so nhãn?
4. Nếu quyền đổi bị thu hồi nhưng quyết định vẫn còn thời hạn, cổng nào phải chặn?
5. Hãy viết một bản mô tả kết quả ngắn, không gây hiểu lầm rằng ví dụ đã cập nhật hoặc lưu dữ liệu.
6. Chỉ ra ít nhất ba bảo đảm chưa thể suy ra từ mô hình trong bộ nhớ.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần biết ID cụ thể, trường được đổi, giá trị trước/sau, phiên bản, giới hạn và kế hoạch được duyệt. Cùng một số đếm có thể che giấu các đối tượng và nội dung khác nhau.
2. Khớp 1, dự kiến đổi 0, phiên bản vẫn 1. Với quyết định hợp lệ cho kế hoạch riêng, trạng thái kỳ vọng là `MODELED_NOOP`.
3. Từ chối `PLAN_OR_SOURCE_CHANGED`. Phiên bản giúp nhận biết nguồn không còn là trạng thái đã xem xét, kể cả khi nhãn hiện tại trông giống cũ.
4. Kiểm tra quyền đổi hiện hành từ chối bằng `CHANGE_NOT_ALLOWED`; quyết định cũ không cấp lại quyền.
5. Ví dụ: “Theo thiết kế, ca giả lập dự kiến tạo một ứng viên đổi nhãn DEMO-101, không đổi hai hàng còn lại. Chưa thực thi và không có dữ liệu nào được lưu.”
6. Chưa chứng minh xác thực danh tính, nguồn phê duyệt đáng tin, chống phát lại giữa nhiều tiến trình, tính bền vững nhật ký hoặc tính nhất quán khi có lưu trữ và lỗi hạ tầng.


</details>

## Checklist nghiệm thu

- [ ] Đối chiếu fixture: đúng ba ID DEMO-101, DEMO-102, DEMO-103, nhãn thuộc hai giá trị cho phép và phiên bản nguyên dương.
- [ ] Kiểm tra yêu cầu chỉ chọn một ID, một trường nhãn, không thêm/bớt hàng và giới hạn thay đổi không vượt 1.
- [ ] Đọc bản xem trước để thấy rõ ID yêu cầu, thao tác, trạng thái trước, phiên bản, nhãn đích, số khớp và số dự kiến.
- [ ] Phân biệt bằng chứng quyền hiện hành với quyết định cho đúng kế hoạch; không coi mã vai trò hoặc hash là xác thực danh tính.
- [ ] Đối chiếu thời gian có múi giờ, biên hết hạn loại trừ và tập ID đã dùng trước khi suy luận ca được chấp nhận.
- [ ] Với nguồn thay đổi phiên bản, xác định nhánh từ chối và giữ kế hoạch đã duyệt nguyên trạng, không tự làm mới.
- [ ] Đối chiếu cả ba hàng ứng viên; hàng ngoài phạm vi không đổi, ca không đổi nhãn không tăng phiên bản.
- [ ] Kiểm tra số dự kiến và số mô hình hóa được ghi riêng; mọi bản ghi kỳ vọng đều giữ persisted=false.
- [ ] Kiểm tra bản ghi có ID liên kết, mã lý do; nhánh từ chối không chứa phần trước/sau hoặc dữ liệu ngoài hợp đồng giả lập.
- [ ] Rà soát toàn bộ câu báo cáo: chỉ là thiết kế/kết quả tĩnh kỳ vọng, không tuyên bố đã chạy, đã lưu hoặc đã chứng minh bảo đảm hạ tầng.

## Kết luận

Một thao tác quản trị an toàn bắt đầu bằng phạm vi nhỏ và bản xem trước có thể kiểm chứng. Chỉ chuyển qua cổng thay đổi khi quyền hiện hành, quyết định cho đúng kế hoạch, thời hạn và trạng thái nguồn đều phù hợp. Sau đó phải đối chiếu tác động và nói đúng mức bằng chứng đang có. Với bài này, mức bằng chứng dừng ở **thiết kế và kết quả tĩnh kỳ vọng trên dữ liệu giả lập**, không phải kết quả vận hành.

## Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tra nguyên tắc từ chối mặc định và kiểm tra quyền cho từng yêu cầu, không đồng nhất quyền xem với quyền thay đổi.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): tra việc gắn phê duyệt với nội dung thao tác cụ thể, thời hạn hiệu lực và cổng kiểm tra cuối.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tra nội dung sự kiện cần ghi và các loại dữ liệu nên loại khỏi nhật ký.
- [Python 3.13: dataclasses](https://docs.python.org/3.13/library/dataclasses.html): tra `frozen`, `asdict` và `replace` dùng để mô tả kế hoạch cùng ứng viên trong bộ nhớ.
