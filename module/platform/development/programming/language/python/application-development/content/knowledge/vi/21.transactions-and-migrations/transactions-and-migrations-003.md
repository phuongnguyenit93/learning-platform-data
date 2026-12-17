# Xử lý xung đột cập nhật và deadlock trong luồng ứng dụng bằng khóa hoặc kiểm tra phiên bản

> **Trọng tâm bài học:** Bảo vệ quyết định đọc rồi ghi bằng cập nhật có điều kiện, khóa trong giao dịch ngắn hoặc kiểm tra phiên bản phù hợp với nghiệp vụ. **Nguyên tắc cốt lõi:** Chỉ báo thành công sau commit; xung đột do dữ liệu cũ cần quyết định nghiệp vụ, còn lỗi giao dịch tạm thời chỉ được thử lại toàn bộ trong ngân sách có giới hạn.

## Mục tiêu học tập

- Phân biệt lost update, chờ khóa, deadlock và xung đột phiên bản qua kết quả quan sát được.
- Chọn cập nhật nguyên tử, khóa bi quan hoặc kiểm tra phiên bản theo điều kiện bất biến của luồng ứng dụng.
- Thiết kế ranh giới giao dịch, thứ tự khóa và chính sách retry không nhân đôi tác dụng bên ngoài.
- Kiểm chứng rollback, session mới và giới hạn số lần thử bằng đối tượng giả không kết nối cơ sở dữ liệu.
- Xây dựng phản hồi API hoặc CLI cho phiên bản cũ và trường hợp hết ngân sách retry.

Trong ứng dụng Python, hai yêu cầu HTTP, hai tiến trình dòng lệnh hoặc một yêu cầu API và một tác vụ nền có thể cùng sửa một bản ghi. Giao dịch giúp nhóm các thay đổi thành một đơn vị commit hoặc rollback, nhưng chỉ mở giao dịch chưa đủ để bảo đảm mọi quyết định đọc rồi ghi đều an toàn khi chạy đồng thời.

Bài này xây dựng cách xử lý phòng vệ cho ba tình huống: ghi đè thay đổi của người khác, tranh chấp tài nguyên và giao dịch bị cơ sở dữ liệu chọn làm nạn nhân của deadlock. Phạm vi là luồng ứng dụng và ranh giới giao dịch, không phải tạo deadlock thật để thử nghiệm. Những lỗi dùng trong phần thực hành đều là lỗi giả lập trong bộ nhớ.

## Bắt đầu từ điều kiện đúng của nghiệp vụ

Giả sử dịch vụ quản lý tồn kho có một bản ghi:

| Trường | Ý nghĩa | Giá trị ví dụ |
| --- | --- | ---: |
| `id` | Mã sản phẩm | 101 |
| `available` | Số đơn vị còn được phép đặt | 5 |
| `version` | Phiên bản của trạng thái hiện tại | 7 |

Điều kiện bất biến cần giữ là `available >= 0`. Một lần đặt hàng phải giảm tồn kho đúng số lượng đã chấp nhận. Ngoài ra, thao tác chỉnh sửa từ màn hình quản trị không được âm thầm ghi đè thay đổi mà người dùng chưa nhìn thấy.

Một lịch xen kẽ có thể làm mất cập nhật như sau:

1. Tác vụ A đọc `available = 5` để đặt 3 đơn vị.
2. Tác vụ B cũng đọc `available = 5` để đặt 4 đơn vị.
3. A ghi giá trị tính sẵn là `2` rồi commit.
4. B ghi giá trị tính sẵn là `1` rồi commit.

Cơ sở dữ liệu còn 1 đơn vị, nhưng ứng dụng có thể đã chấp nhận tổng cộng 7 đơn vị từ số tồn ban đầu là 5. Đây là **lost update**, tức một cập nhật bị cập nhật khác ghi đè. Ràng buộc không âm vẫn được thỏa mãn nên chỉ thêm `CHECK (available >= 0)` không chữa được lỗi này.

Trước khi chọn cơ chế, hãy hỏi:

- Người dùng muốn sửa đúng trạng thái đã xem hay muốn áp dụng một thay đổi lên trạng thái mới nhất?
- Điều kiện đúng nằm trên một hàng, nhiều hàng hay nhiều bảng?
- Khi có xung đột, có thể chờ, thử lại hay phải để người dùng quyết định?
- Luồng có gửi email, gọi cổng thanh toán hoặc phát thông điệp không?

Câu trả lời quyết định nơi đặt khóa, điều kiện cập nhật và phạm vi được phép thử lại.

## Ba công cụ khác nhau, không thay thế hoàn toàn cho nhau

| Công cụ | Cách bảo vệ | Phù hợp khi | Đánh đổi |
| --- | --- | --- | --- |
| Cập nhật có điều kiện trong một câu lệnh | Đưa điều kiện nghiệp vụ vào `WHERE` của `UPDATE` | Phép thay đổi đơn giản trên một hàng | Khó diễn đạt quy trình nhiều bước hoặc bất biến nhiều hàng |
| Khóa bi quan | Khóa hàng trước khi đọc để quyết định rồi ghi | Xung đột thường xuyên, quyết định cần nhiều bước | Có thời gian chờ, giữ tài nguyên và khả năng deadlock |
| Kiểm tra phiên bản, còn gọi là khóa lạc quan | Chỉ ghi nếu phiên bản chưa thay đổi | Xung đột tương đối ít, chỉnh sửa có thời gian suy nghĩ | Phải xử lý nhánh xung đột rõ ràng |

Tên gọi “khóa lạc quan” không có nghĩa là không dùng khóa ở cơ sở dữ liệu. Câu lệnh ghi vẫn có thể lấy khóa hàng. Điểm khác biệt là ứng dụng không giữ khóa từ lúc người dùng đọc đến lúc người dùng gửi thay đổi.

Khóa trong Python như `threading.Lock` chỉ bảo vệ các luồng chia sẻ cùng đối tượng khóa trong một tiến trình. Nó không phối hợp được nhiều worker WSGI/ASGI, nhiều container hay tác vụ nền ở máy khác. Khi dữ liệu dùng chung nằm trong cơ sở dữ liệu, cơ chế bảo vệ cuối cùng phải phối hợp tại đó hoặc tại một cơ chế phân tán được thiết kế riêng.

### Ưu tiên câu lệnh nguyên tử khi bài toán đủ đơn giản

Với thao tác “giảm tồn kho nếu còn đủ”, có thể tránh chuỗi đọc rồi ghi:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE id = :product_id
  AND available >= :quantity
RETURNING id, available, version;
```

`quantity` phải là số nguyên dương đã được kiểm tra. Một hàng trả về nghĩa là thay đổi đã được áp dụng trong giao dịch hiện tại. Không có hàng trả về nghĩa là không tìm thấy hàng phù hợp hoặc không còn đủ tồn kho. Không nên báo thành công trước khi giao dịch commit.

Trong PostgreSQL ở mức `READ COMMITTED`, điều kiện cập nhật được đánh giá lại với phiên bản hàng mới nếu phải chờ một giao dịch khác cập nhật hàng đó. Với ví dụ một hàng này, điều kiện và phép trừ nằm trong cùng một câu lệnh nên không có khoảng hở giữa việc kiểm tra tồn kho và giảm tồn kho. Không suy rộng kết luận đó thành bảo đảm cho điều kiện tổng hợp trên nhiều hàng.

## Khóa bi quan: đọc có khóa trong một giao dịch ngắn

Các ví dụ SQL dưới đây dùng PostgreSQL; ví dụ Python dùng API đồng bộ của SQLAlchemy 2.x. Cú pháp `RETURNING`, hành vi khóa và mã lỗi không phải giao diện chung của mọi hệ quản trị. Khi dùng cơ sở dữ liệu khác, cần thay phần thích nghi tương ứng.

Giả sử bảng đã có cấu trúc tương đương:

```sql
CREATE TABLE inventory (
    id BIGINT PRIMARY KEY,
    available BIGINT NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0)
);
```

Đây là định nghĩa minh họa cho bài học, không phải yêu cầu chạy DDL trên môi trường đang sử dụng. Thay đổi lược đồ thật phải đi qua migration và quy trình triển khai của ứng dụng.

### Tách nghiệp vụ khỏi việc mở giao dịch

```python
from sqlalchemy import text
from sqlalchemy.orm import Session


class ProductNotFound(Exception):
    pass


class InsufficientStock(Exception):
    pass


def reserve_with_lock(
    session: Session, product_id: int, quantity: int
) -> dict:
    # Các tham số đã được lớp đầu vào kiểm tra kiểu và giới hạn.
    if quantity <= 0:
        raise ValueError("quantity phải lớn hơn 0")

    current = session.execute(
        text("""
            SELECT id, available, version
            FROM inventory
            WHERE id = :product_id
            FOR UPDATE
        """),
        {"product_id": product_id},
    ).mappings().one_or_none()

    if current is None:
        raise ProductNotFound(product_id)
    if current["available"] < quantity:
        raise InsufficientStock(product_id)

    updated = session.execute(
        text("""
            UPDATE inventory
            SET available = available - :quantity,
                version = version + 1
            WHERE id = :product_id
            RETURNING id, available, version
        """),
        {"product_id": product_id, "quantity": quantity},
    ).mappings().one()
    return dict(updated)
```

Câu `SELECT` dùng `FOR UPDATE` khóa hàng được tìm thấy cho đến khi giao dịch kết thúc. Một giao dịch khác muốn sửa hoặc lấy khóa không tương thích trên hàng đó phải chờ hoặc nhận lỗi theo chính sách khóa. Một câu `SELECT` thông thường trong PostgreSQL vẫn có thể đọc ảnh chụp dữ liệu của nó; không nên mô tả khóa hàng là “chặn mọi thao tác đọc”.

Giữa bước đọc có khóa và bước cập nhật, một giao dịch khác không thể thay đổi hàng đó theo cách xung đột mà vẫn vượt qua khóa. Tuy nhiên, điều này chỉ hữu ích nếu hai bước thật sự dùng **cùng một kết nối và cùng một giao dịch**. Nếu đọc xong rồi commit trước khi cập nhật, sự bảo vệ đã mất.

Hàm trên không tự commit và không bắt lỗi cơ sở dữ liệu. Tầng gọi sở hữu toàn bộ đơn vị công việc:

```python
# SessionFactory là sessionmaker đã được ứng dụng cấu hình với Engine.
with SessionFactory() as session:
    with session.begin():
        result = reserve_with_lock(session, product_id=101, quantity=2)
        # Có thể ghi dòng đặt hàng liên quan trong giao dịch này.
    # Ra khỏi khối begin thành công nghĩa là commit đã hoàn tất.
    print(result)
```

Nếu có ngoại lệ trong khối `begin`, context manager rollback. Không giữ giao dịch mở khi chờ người dùng xác nhận, chờ HTTP bên ngoài hay thực hiện công việc CPU dài. Thay vì khóa trong lúc người dùng điền biểu mẫu, hãy dùng phiên bản ở lần gửi biểu mẫu.

Với ứng dụng ASGI dùng trình điều khiển bất đồng bộ, cần chuyển toàn bộ ví dụ sang `AsyncSession` và dùng `await`. Không gọi trực tiếp các truy vấn đồng bộ này trên event loop; `async` không loại bỏ tranh chấp cơ sở dữ liệu.

### Khi phải khóa nhiều hàng

Ví dụ một đơn đặt gồm sản phẩm 101 và 205. Tất cả luồng ứng dụng cần thống nhất thứ tự khóa, chẳng hạn tăng dần theo `id`:

```text
Chuẩn hóa danh sách sản phẩm, gộp ID trùng.
Sắp xếp ID tăng dần.
Bắt đầu giao dịch.
Với từng ID theo thứ tự: đọc hàng bằng SELECT có FOR UPDATE.
Kiểm tra đủ toàn bộ điều kiện của đơn đặt.
Thực hiện các thay đổi và ghi đơn đặt.
Commit.
```

Không giữ hai bản sao số lượng cho cùng một ID rồi kiểm tra độc lập vì tổng nhu cầu có thể vượt tồn kho. Nếu điều kiện của một hàng không đạt, rollback cả đơn thay vì commit phần đã làm.

Thứ tự thống nhất giảm nguy cơ chu trình chờ, nhưng không bảo đảm tuyệt đối không có deadlock. Trigger, khóa do khóa ngoại, chỉ mục và những đường ghi dữ liệu khác có thể tạo thêm tài nguyên tranh chấp. Cần áp dụng quy ước trên mọi luồng liên quan và vẫn có nhánh xử lý lỗi giao dịch.

Khóa hàng không khóa một hàng chưa tồn tại. Với quy tắc như “chỉ được có một đặt chỗ đang hoạt động cho mỗi tài nguyên”, nên biểu diễn tính duy nhất bằng ràng buộc phù hợp khi có thể. Với bất biến tổng hợp, cân nhắc khóa một hàng đại diện ổn định hoặc dùng mức cô lập phù hợp cùng khả năng thử lại, thay vì giả định `FOR UPDATE` trên một tập kết quả rỗng đã bảo vệ được quy tắc.

## Kiểm tra phiên bản: phát hiện trạng thái người dùng đã cũ

Giả sử màn hình quản trị tải `available = 5, version = 7`. Người dùng sửa số tồn thành 8. Trong lúc đó, một luồng đặt hàng đã thay đổi bản ghi sang `available = 4, version = 8`.

Nếu giao diện chỉ gửi `available = 8`, máy chủ không biết thay đổi đang dựa trên dữ liệu cũ. Nếu giao diện gửi thêm `expected_version = 7`, máy chủ có thể từ chối ghi đè:

```python
from sqlalchemy import text
from sqlalchemy.orm import Session


class EditConflict(Exception):
    pass


def set_stock_if_current(
    session: Session,
    product_id: int,
    new_available: int,
    expected_version: int,
) -> dict:
    if new_available < 0 or expected_version < 1:
        raise ValueError("Giá trị tồn kho hoặc phiên bản không hợp lệ")

    updated = session.execute(
        text("""
            UPDATE inventory
            SET available = :new_available,
                version = version + 1
            WHERE id = :product_id
              AND version = :expected_version
            RETURNING id, available, version
        """),
        {
            "product_id": product_id,
            "new_available": new_available,
            "expected_version": expected_version,
        },
    ).mappings().one_or_none()

    if updated is None:
        raise EditConflict("Bản ghi không còn ở phiên bản đã đọc")
    return dict(updated)
```

Điều kiện `id + version` và thay đổi dữ liệu phải cùng nằm trong một câu lệnh. Cách làm “đọc phiên bản, so sánh bằng Python, sau đó cập nhật chỉ theo ID” vẫn có khoảng hở tranh chấp.

Không có hàng trả về có thể do phiên bản đã thay đổi hoặc bản ghi đã bị xóa. Ứng dụng có thể trả một thông báo xung đột chung. Nếu cần phân biệt, hãy thiết kế thêm nhánh đọc với quyền truy cập phù hợp; kết quả đọc bổ sung cũng chỉ phản ánh thời điểm đọc đó, không phải một lời hứa rằng bản ghi sẽ tiếp tục tồn tại.

### Quy ước phiên bản phải được giữ trên mọi đường ghi

- Mọi thay đổi có ý nghĩa đối với trạng thái cần bảo vệ đều phải tăng phiên bản, kể cả script quản trị, tác vụ nền và đường cập nhật có khóa.
- Giá trị phiên bản không thay thế quyền truy cập. Máy chủ vẫn phải kiểm tra người gọi có được sửa sản phẩm đó hay không.
- Dùng số nguyên tăng dần thường dễ kiểm soát hơn dấu thời gian, vốn có thể trùng hoặc khác độ chính xác giữa các tầng.
- Không cho phép client tự quyết định phiên bản tiếp theo. Client chỉ gửi phiên bản đã nhìn thấy; máy chủ thực hiện phép tăng.
- Không giữ khóa trong khoảng thời gian giữa hai yêu cầu HTTP. Mang phiên bản theo biểu mẫu hoặc biểu diễn nó thành thẻ điều kiện phù hợp trong API.

Nếu dùng cơ chế `version_id_col` của SQLAlchemy ORM thay cho SQL thủ công, phải hiểu phạm vi kiểm tra trong quá trình flush của ORM. Không mặc định rằng các câu lệnh bulk hoặc SQL trực tiếp đều tự nhận được cùng cơ chế. Ví dụ trong bài dùng SQL tường minh để chỉ rõ điều kiện bảo vệ.

### Xung đột cần người dùng quyết định khác với lỗi tạm thời

Với chỉnh sửa từ màn hình, không tự đọc phiên bản mới rồi gửi lại cùng `new_available` mà không hỏi. Làm như vậy biến phát hiện xung đột thành ghi đè tự động. Cách xử lý phù hợp là:

1. Rollback giao dịch chỉnh sửa thất bại.
2. Tải lại trạng thái hiện tại cho người dùng.
3. Cho xem dữ liệu hiện tại và thay đổi đang muốn áp dụng, nếu nghiệp vụ cần.
4. Để người dùng chọn sửa lại hoặc hủy.

Ngược lại, một thao tác nền có ý nghĩa “tính lại từ trạng thái mới nhất” có thể được phép đọc lại và tính lại trong giao dịch mới. Quyết định thử lại phải dựa trên ý nghĩa nghiệp vụ, không chỉ dựa trên việc bắt được ngoại lệ.

## Deadlock và những lỗi thường bị nhầm lẫn

Deadlock xuất hiện khi có một chu trình chờ tài nguyên: giao dịch A đang giữ tài nguyên mà B cần, đồng thời A lại chờ tài nguyên do B giữ. Cơ sở dữ liệu phát hiện chu trình và hủy một giao dịch để các giao dịch khác có thể tiếp tục. Bị chọn làm nạn nhân không nhất thiết có nghĩa là câu lệnh vừa chạy sai về cú pháp hay dữ liệu.

Không cần, và trong bài này không được, cố tạo chu trình khóa thật để học cách xử lý. Chỉ cần hiểu cách ứng dụng phản ứng với tín hiệu lỗi.

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Chờ khóa | Có chủ sở hữu khóa chưa kết thúc | Giữ giao dịch ngắn, đo thời gian chờ, đặt giới hạn thích hợp |
| Deadlock | Có chu trình chờ | Rollback giao dịch nạn nhân, cân nhắc thử lại toàn bộ |
| Lỗi tuần tự hóa | Cơ sở dữ liệu không thể giữ bảo đảm cô lập với lịch chạy đó | Đọc lại và chạy lại toàn bộ giao dịch nếu nghiệp vụ cho phép |
| Phiên bản cũ | Điều kiện cập nhật của ứng dụng không còn đúng | Báo xung đột hoặc tính lại theo quy tắc nghiệp vụ |
| Vi phạm ràng buộc | Dữ liệu không thỏa quy tắc được lưu trong lược đồ | Xử lý đúng loại vi phạm, không mặc định thử lại |
| Mất kết nối lúc commit | Có thể không biết commit đã thành công hay chưa | Đối soát theo mã thao tác; không lặp mù quáng |

Trong PostgreSQL, `40P01` biểu thị deadlock và `40001` biểu thị lỗi tuần tự hóa. Lỗi hết thời gian chờ hoặc không lấy được khóa là nhóm khác, không tự động được đưa vào cùng chính sách. Không phân loại bằng cách tìm chữ “deadlock” trong chuỗi thông báo: thông báo có thể thay đổi theo trình điều khiển hoặc ngôn ngữ.

Sau một lỗi làm giao dịch PostgreSQL thất bại, không tiếp tục gửi các câu lệnh nghiệp vụ trên giao dịch đó. Cần rollback; với chính sách dưới đây, cả session cũ cũng được đóng và mỗi lần thử tạo session mới.

## Thử lại có giới hạn tại ranh giới giao dịch

Sơ đồ dưới mô tả chính sách phục hồi của ứng dụng, không mô tả cách gây tranh chấp khóa. Nhánh lỗi được xét sau khi giao dịch lỗi đã được dọn dẹp; không dùng retry để tự động bỏ qua phiên bản người dùng đã xem.

```mermaid
flowchart TD
    A["Nhận thao tác và kiểm tra đầu vào"] --> B["Mở session và giao dịch mới"]
    B --> C["Đọc, kiểm tra điều kiện và cập nhật"]
    C --> D["Commit"]
    D --> E["Trả kết quả thành công"]
    C --> F["Lỗi: rollback và đóng session"]
    D --> F
    F --> G{"Lỗi thuộc danh sách retry và còn ngân sách?"}
    G -->|Có| H["Chờ có giới hạn sau khi trả kết nối"]
    H --> B
    G -->|Không| I["Báo xung đột hoặc chuyển lỗi cho tầng gọi"]
```

Mẫu sau chỉ thử lại hai mã lỗi đã xác định. Phần lấy `sqlstate` hỗ trợ hai cách thuộc tính thường gặp ở trình điều khiển PostgreSQL; đây là lớp thích nghi cần được kiểm tra khi chọn driver thực tế.

```python
import random
import time
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

T = TypeVar("T")
RETRYABLE_SQLSTATES = {"40P01", "40001"}


def sqlstate_of(exc: DBAPIError) -> str | None:
    original = exc.orig
    return (
        getattr(original, "sqlstate", None)
        or getattr(original, "pgcode", None)
    )


def run_transaction(
    session_factory: Callable[[], Session],
    work: Callable[[Session], T],
    *,
    attempts: int = 3,
    base_delay: float = 0.05,
    max_delay: float = 0.5,
) -> T:
    if attempts < 1 or base_delay < 0 or max_delay < 0:
        raise ValueError("Cấu hình thử lại không hợp lệ")

    for attempt in range(attempts):
        try:
            with session_factory() as session:
                with session.begin():
                    result = work(session)
                # Chỉ trả về sau khi commit thành công.
                return result
        except DBAPIError as exc:
            code = sqlstate_of(exc)
            if code not in RETRYABLE_SQLSTATES:
                raise
            if attempt + 1 == attempts:
                raise

            # Tới đây giao dịch đã rollback và session đã đóng.
            ceiling = min(max_delay, base_delay * (2 ** attempt))
            time.sleep(random.uniform(0.0, ceiling))

    raise AssertionError("Vòng lặp phải return hoặc raise")
```

Ví dụ gọi:

```python
result = run_transaction(
    SessionFactory,
    lambda session: reserve_with_lock(session, 101, 2),
)
```

Điểm quan trọng của mẫu:

- `try` bao quanh cả việc thực thi lẫn commit. Một số lỗi chỉ xuất hiện khi commit.
- Thử lại **toàn bộ giao dịch**, bao gồm các lần đọc quyết định nghiệp vụ. Chỉ chạy lại câu `UPDATE` cuối cùng có thể tái sử dụng giả định đã cũ.
- Không thử lại `InsufficientStock`, `EditConflict`, lỗi kiểm tra đầu vào hoặc mọi `DBAPIError` một cách đại trà.
- Chờ sau khi đã rollback và trả kết nối, không ngủ trong lúc giữ khóa.
- Có số lần thử tối đa; độ trễ tăng dần có nhiễu ngẫu nhiên để các worker không đồng loạt tranh lại cùng tài nguyên.
- Kết quả trả về nên là dữ liệu đơn giản như `dict`, không phải đối tượng ORM còn trông chờ session mở để lazy-load.

Số lần thử và độ trễ ở đây chỉ là giá trị minh họa. Luồng API cần một ngân sách thời gian tổng phù hợp với timeout của yêu cầu. Nhiều tầng cùng thử lại có thể nhân số lần gọi lên ngoài dự kiến. Chọn một tầng sở hữu retry và phối hợp với deadline, chính sách hàng đợi cùng giới hạn số kết nối. Trong ứng dụng bất đồng bộ, dùng chờ bất đồng bộ thay cho `time.sleep`.

### Không để thử lại nhân đôi tác dụng bên ngoài

Hàm `work` có thể được gọi nhiều lần. Vì vậy không đặt những hành động không thể rollback bằng cơ sở dữ liệu vào giữa nó, ví dụ gửi email xác nhận, thu tiền hoặc phát thông điệp ra hệ thống ngoài.

Một thiết kế thường dùng là ghi thay đổi nghiệp vụ và một bản ghi **outbox** trong cùng giao dịch. Worker khác đọc outbox sau commit rồi gửi ra ngoài. Outbox không tự biến việc giao nhận thành “đúng một lần”: bên nhận vẫn cần chống xử lý trùng hoặc dùng khóa idempotency phù hợp.

Cũng cần phân biệt:

- Thử lại sau deadlock hoặc lỗi tuần tự hóa đã xác định: giao dịch thất bại phải được chạy lại từ đầu.
- Client gửi lại yêu cầu vì không nhận được phản hồi: lần trước có thể đã commit.

Đối với trường hợp thứ hai, dùng mã thao tác ổn định, ràng buộc duy nhất trong cơ sở dữ liệu và khả năng đọc lại kết quả đã lưu. Mã này phải được giữ nguyên giữa các lần thử và cần gắn với nội dung yêu cầu để không tái dùng cho một thao tác khác. Không sinh mã thao tác mới trong mỗi vòng retry. Khi mất kết nối khiến kết quả commit không rõ, đối soát bằng mã này trước khi quyết định làm lại.

## Đưa kết quả ra API, CLI và tác vụ nền

Một lỗi ở tầng lưu trữ không nên trở thành một traceback khó hiểu với người dùng:

| Kết quả nghiệp vụ | API web | Công cụ dòng lệnh | Tác vụ nền |
| --- | --- | --- | --- |
| Thành công sau commit | Trả dữ liệu và phiên bản mới | Báo thành công | Xác nhận hoàn tất |
| Phiên bản cũ | Có thể dùng `409 Conflict`; nếu dùng `If-Match`, áp dụng ngữ nghĩa `412 Precondition Failed` | Báo dữ liệu đã đổi, yêu cầu đọc lại | Ghi nhận xung đột để tính lại hoặc xử lý theo chính sách |
| Không đủ tồn kho | Trả lỗi nghiệp vụ phù hợp hợp đồng API | Thông báo rõ không đủ số lượng | Không lặp vô hạn cùng yêu cầu không đổi |
| Hết ngân sách thử lỗi tạm thời | Có thể trả `503 Service Unavailable` theo hợp đồng dịch vụ | Mã thoát khác 0, thông báo có thể thử sau | Đưa về chính sách retry có giới hạn hoặc hàng đợi lỗi |

Đây là các lựa chọn thiết kế, không phải ánh xạ bắt buộc cho mọi dịch vụ. Không trả nguyên câu SQL, tham số nhạy cảm hoặc chi tiết nội bộ của driver ra client. Với hàng đợi, chỉ xác nhận thông điệp sau khi biết kết quả giao dịch; đồng thời xử lý được trường hợp worker dừng sau commit nhưng trước khi xác nhận thông điệp.

## Kiểm thử an toàn với lỗi giả lập

Không cần hai kết nối khóa chéo nhau. Bài kiểm thử dưới đây kiểm tra ranh giới retry bằng một session giả, không mở kết nối mạng, không dùng cơ sở dữ liệu và không tạo deadlock. Nó giả định các định nghĩa `run_transaction`, `EditConflict` ở trên đã nằm trong module kiểm thử hoặc được import vào.

```python
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy.exc import DBAPIError


def fake_database_error(code: str) -> DBAPIError:
    original = RuntimeError("Lỗi giao dịch giả lập, không có SQL thực thi")
    original.sqlstate = code
    return DBAPIError(None, None, original, False)


class FakeSession:
    def __init__(self):
        self.closed = False
        self.events = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.closed = True
        self.events.append("close")
        return False

    def begin(self):
        session = self

        class Transaction:
            def __enter__(self):
                session.events.append("begin")
                return self

            def __exit__(self, exc_type, exc, tb):
                session.events.append("rollback" if exc_type else "commit")
                return False

        return Transaction()


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.sessions = []

    def factory(self):
        session = FakeSession()
        self.sessions.append(session)
        return session

    def test_transient_error_restarts_whole_work(self):
        calls = []

        def work(session):
            calls.append(session)
            if len(calls) == 1:
                raise fake_database_error("40P01")
            return {"available": 3}

        def check_before_wait(_delay):
            self.assertTrue(self.sessions[0].closed)
            self.assertEqual(
                self.sessions[0].events,
                ["begin", "rollback", "close"],
            )

        with patch.object(time, "sleep", side_effect=check_before_wait) as sleep:
            result = run_transaction(self.factory, work)

        self.assertEqual(result, {"available": 3})
        self.assertEqual(len(calls), 2)
        self.assertIsNot(calls[0], calls[1])
        self.assertEqual(self.sessions[1].events, ["begin", "commit", "close"])
        sleep.assert_called_once()

    def test_business_conflict_is_not_retried(self):
        def work(session):
            raise EditConflict("Phiên bản giả lập đã cũ")

        with patch.object(time, "sleep") as sleep:
            with self.assertRaises(EditConflict):
                run_transaction(self.factory, work)
        self.assertEqual(len(self.sessions), 1)
        sleep.assert_not_called()

    def test_unknown_database_error_is_not_retried(self):
        def work(session):
            raise fake_database_error("23505")

        with patch.object(time, "sleep") as sleep:
            with self.assertRaises(DBAPIError):
                run_transaction(self.factory, work)
        self.assertEqual(len(self.sessions), 1)
        sleep.assert_not_called()

    def test_retry_stops_at_budget(self):
        def work(session):
            raise fake_database_error("40001")

        with patch.object(time, "sleep") as sleep:
            with self.assertRaises(DBAPIError):
                run_transaction(self.factory, work, attempts=3)
        self.assertEqual(len(self.sessions), 3)
        self.assertTrue(all(session.closed for session in self.sessions))
        self.assertEqual(sleep.call_count, 2)
```

`23505` ở bài kiểm thử là nhãn lỗi giả lập ngoài danh sách retry, không phải một câu lệnh cố gây vi phạm dữ liệu. Bản giả chỉ xác nhận luồng điều khiển của ứng dụng; nó không chứng minh hành vi khóa thật của một hệ quản trị.

Có thể kiểm tra nhánh phiên bản cũ cũng bằng đối tượng giả trả về “không có hàng”:

```python
class EmptyUpdateResult:
    def mappings(self):
        return self

    def one_or_none(self):
        return None


fake_session = SimpleNamespace(
    execute=lambda statement, parameters: EmptyUpdateResult()
)

try:
    set_stock_if_current(fake_session, 101, 8, expected_version=7)
except EditConflict:
    print("Đúng kỳ vọng: không coi cập nhật rỗng là thành công")
else:
    raise AssertionError("Phải phát hiện xung đột")
```

Các ca nên bổ sung trong bộ kiểm thử ứng dụng gồm: không đủ tồn kho không tạo đơn; lỗi commit không trả thành công; mọi đường ghi đều tăng phiên bản; hết số lần thử không phát thông điệp bên ngoài; cùng mã thao tác không tạo hai đơn. Dùng mock hoặc kho dữ liệu thử nghiệm riêng cho các kiểm tra thông thường, không cố ý tạo tranh chấp khóa trên hệ thống thật.

## Triển khai và quan sát mà không che giấu lỗi thiết kế

Nếu bổ sung cột phiên bản vào ứng dụng đang chạy, chỉ thêm cột chưa đủ. Cần kế hoạch tương thích giữa phiên bản ứng dụng cũ và mới, cách khởi tạo giá trị cho hàng có sẵn, và thời điểm bảo đảm mọi đường ghi đều tăng phiên bản. Nếu còn writer cũ không tăng phiên bản, điều kiện lạc quan có thể bỏ sót thay đổi. Đánh giá khóa do migration, kích thước bảng và khả năng quay lui trước khi triển khai; không gộp thay đổi lược đồ dài vào giao dịch xử lý yêu cầu.

Khi vận hành, nên theo dõi:

- Thời lượng giao dịch và thời gian chờ khóa, đặc biệt phần đuôi chậm.
- Số lỗi theo SQLSTATE và tên thao tác nghiệp vụ.
- Số lần thử trên mỗi thao tác, tỷ lệ thành công sau retry và tỷ lệ hết ngân sách.
- Tần suất xung đột phiên bản, tách khỏi deadlock.
- Điểm nóng dữ liệu, kích thước lô và số giao dịch đồng thời.

Log mỗi lần thử với mã tương quan và số thứ tự lần thử, không ghi nguyên dữ liệu khách hàng. Tránh đưa mã sản phẩm hoặc mã thao tác có số lượng giá trị rất lớn thành nhãn metric. Nếu retry tăng đột biến, không chỉ tăng số lần thử: hãy kiểm tra giao dịch giữ khóa quá lâu, thứ tự khóa không thống nhất, chỉ mục phục vụ điều kiện truy vấn và tác vụ nền cập nhật theo lô quá lớn.

## Ví dụ hoàn chỉnh: chỉnh tồn kho từ biểu mẫu đã cũ

**Bối cảnh và đầu vào:** Quản trị viên đang xem sản phẩm 101 có `available=5, version=7` và muốn đặt tồn kho thành 8. Trước khi biểu mẫu được gửi, một lần bán hợp lệ đã giảm tồn xuống 4 và tăng phiên bản lên 8. Kết quả cần đạt là từ chối bản sửa dựa trên phiên bản 7, giữ nguyên dữ liệu hiện tại và chỉ chấp nhận sau khi người dùng xem lại rồi xác nhận phiên bản 8.

Sản phẩm dưới đây là một chương trình Python độc lập, chỉ dùng thư viện chuẩn. Kho dữ liệu giả chỉ mô phỏng kết quả thao tác có điều kiện trong **một luồng**, không mở cơ sở dữ liệu hay chứng minh tính nguyên tử khi chạy đồng thời. Khi tích hợp thật, thay `update_if_current` bằng câu `UPDATE` có điều kiện phiên bản ở phần trên, trong giao dịch, và chỉ tạo phản hồi thành công sau commit. Quyền sửa sản phẩm phải được lớp xác thực kiểm tra trước khi gọi nghiệp vụ.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Stock:
    available: int
    version: int


class VersionConflict(Exception):
    pass


class MemoryInventory:
    def __init__(self):
        self.stock = Stock(available=5, version=7)

    def apply_sale_mock(self, quantity: int) -> None:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("Số lượng bán phải là số nguyên dương")
        if quantity > self.stock.available:
            raise ValueError("Không đủ tồn kho")
        self.stock = Stock(
            self.stock.available - quantity, self.stock.version + 1
        )

    def update_if_current(self, expected: int, new_available: int) -> Stock:
        if type(expected) is not int or expected < 1:
            raise ValueError("Phiên bản không hợp lệ")
        if type(new_available) is not int or new_available < 0:
            raise ValueError("Tồn kho mới không hợp lệ")
        if self.stock.version != expected:
            raise VersionConflict("Dữ liệu đã thay đổi, hãy xem lại")
        self.stock = Stock(new_available, self.stock.version + 1)
        return self.stock


def edit_response(repo, expected: int, new_available: int) -> dict:
    try:
        stock = repo.update_if_current(expected, new_available)
    except VersionConflict:
        return {"status": 409, "message": "Dữ liệu đã thay đổi, hãy xem lại"}
    return {
        "status": 200,
        "available": stock.available,
        "version": stock.version,
    }


repo = MemoryInventory()
repo.apply_sale_mock(1)
conflict = edit_response(repo, expected=7, new_available=8)
assert conflict["status"] == 409
assert repo.stock == Stock(4, 8)
print(conflict["status"], repo.stock.available, repo.stock.version)

# Mô phỏng người dùng đã tải lại, xem dữ liệu và xác nhận sửa.
accepted = edit_response(repo, expected=8, new_available=8)
assert accepted == {"status": 200, "available": 8, "version": 9}
assert repo.stock == Stock(8, 9)
print(accepted["status"], repo.stock.available, repo.stock.version)
```

Đầu ra hoàn chỉnh:

```text
409 4 8
200 8 9
```

**Phân tích thiết kế:**

1. Phiên bản đã xem đi cùng lệnh sửa, thay vì để máy chủ lấy phiên bản mới thay thế. Nhờ đó lần bán chen giữa được phát hiện, không bị ghi đè âm thầm.
2. Mọi thay đổi trong kho giả đều tăng phiên bản và tạo một `Stock` bất biến mới. Điều này giúp kiểm tra rõ trạng thái trước/sau; trên kho thật, mọi writer cũng phải giữ quy ước phiên bản.
3. Nhánh xung đột trả thông báo nghiệp vụ, không nằm trong vòng retry deadlock. Lần sửa thứ hai chỉ hợp lệ vì có bước xem lại và xác nhận được mô phỏng rõ ràng, không phải máy chủ tự gửi lại.
4. Kho giả được tách khỏi hàm tạo phản hồi để có thể thay bằng repository thật mà không trộn thông báo cho người dùng với chi tiết SQL. Mô hình `409` ở đây là lựa chọn của hợp đồng API, không phải một HTTP server đang chạy.

**Nhánh biên:** `new_available=-1` hoặc phiên bản không hợp lệ làm phát sinh `ValueError` trước khi gán `self.stock`, nên trạng thái không đổi. Lớp đầu vào chuyển lỗi này thành phản hồi kiểm tra dữ liệu, không retry. Nếu bản ghi thật đã bị xóa, cập nhật có điều kiện cũng có thể trả rỗng; theo hợp đồng của bài, xử lý như xung đột chung chứ không báo thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đọc tồn kho, trừ trong Python rồi `UPDATE` chỉ theo ID | Giá trị đọc có thể đã cũ; hai lần ghi đều không âm nhưng tổng lượng đã nhận vượt tồn | Với một hàng, đặt phép trừ và `available >= :quantity` trong cùng `UPDATE`; kiểm tra hàng trả về và commit trước khi báo thành công |
| So sánh phiên bản trong Python, sau đó ghi chỉ theo ID | Có khoảng hở giữa kiểm tra và ghi; kiểm tra không bảo vệ được thay đổi tiếp theo | Đưa cả `id` và `version` vào điều kiện của chính câu `UPDATE`, đồng thời tăng phiên bản |
| Dùng `threading.Lock` để bảo vệ dữ liệu của nhiều worker | Mỗi tiến trình có khóa riêng nên worker khác vẫn sửa được cùng hàng | Dùng điều kiện cập nhật hoặc khóa tại cơ sở dữ liệu; không coi khóa cục bộ là ranh giới toàn hệ thống |
| Commit sau `SELECT FOR UPDATE`, rồi mới quyết định cập nhật | Khóa đã được nhả trước khi hoàn tất quyết định, làm mất sự bảo vệ | Giữ đọc có khóa, kiểm tra và mọi ghi liên quan trong cùng giao dịch ngắn |
| Bắt mọi ngoại lệ rồi retry, kể cả `EditConflict` | Lỗi dữ liệu không tự hết; retry có thể biến xung đột thành ghi đè hoặc lặp vô ích | Chỉ retry mã lỗi tạm thời đã cho phép; trả xung đột phiên bản cho người dùng xem lại |
| Chỉ retry câu ghi cuối hoặc tiếp tục trên giao dịch đã lỗi | Quyết định cũ được dùng lại hoặc giao dịch không còn chấp nhận câu lệnh | Rollback, đóng session rồi chạy lại toàn bộ đơn vị công việc bằng session mới |
| Gửi email trong `work` hoặc trả kết quả trước commit | Rollback không thu hồi email; commit có thể thất bại sau khi đã thông báo thành công | Ghi outbox cùng giao dịch, gửi sau commit với chống trùng; chỉ trả kết quả sau khi khối `begin` kết thúc thành công |

## Bài thực hành

Các bài chỉ yêu cầu phân tích, viết mã hoặc kiểm thử bằng mock trong bộ nhớ. Không mở kết nối để cố tạo deadlock, không chạy tải tranh chấp trên dịch vụ hay cơ sở dữ liệu thật.

1. **Cơ bản, cập nhật nguyên tử:** Một hàng có `id=101, available=5, version=7`. Yêu cầu thứ nhất đặt 3 đơn vị; sau khi nó commit, yêu cầu thứ hai đặt thêm 3 đơn vị. Viết câu SQL có điều kiện với tham số ràng buộc, nêu hàng trả về và trạng thái cuối của mỗi yêu cầu. Bổ sung quy tắc cho đầu vào `quantity=0`.
2. **Biên, phiên bản cũ:** Kho giả cho sản phẩm 205 đang ở `available=12, version=3`. Biểu mẫu gửi `new_available=10, expected_version=2`. Viết hai ca kiểm thử bằng mock: ca đầu nhận kết quả cập nhật rỗng, ca sau nhận hàng `{id: 205, available: 10, version: 4}` khi người dùng đã xem lại và gửi phiên bản 3. Đầu ra cần chứng minh ca đầu phát sinh `EditConflict`, ca sau trả đúng dữ liệu; không tự đổi phiên bản trong lần gửi đầu.
3. **Ngoại lệ, ranh giới retry:** Dùng `FakeSession` và `fake_database_error`, không dùng driver kết nối. Với `attempts=3`, xét độc lập ba kịch bản: `work` nhận `40P01` lần đầu rồi trả `{available: 3}`; nhận `23505` ngay lần đầu; nhận `40001` cả ba lần. Viết các assertion về số session, số lần chờ, kết quả hoặc lỗi cuối. Mỗi session lỗi phải có thứ tự sự kiện `begin`, `rollback`, `close` trước lần thử mới.
4. **Tổng hợp, đơn nhiều dòng:** Đơn `REQ-A` có các dòng `(205, 2), (101, 1), (205, 1)`. Tồn kho ban đầu của 101 là 5 và của 205 là 2. Thiết kế thứ tự khóa, bước kiểm tra, rollback và outbox; nêu trạng thái cuối khi không đủ hàng. Xét thêm ca độc lập mà tồn của 205 ban đầu là 5: nêu tồn sau commit và tiêu chí chống tạo hai đơn khi client gửi lại cùng `REQ-A`. Đầu ra là luồng xử lý và ít nhất ba điều kiện nghiệm thu, không cần SQL gây tranh chấp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Dùng câu `UPDATE inventory SET available = available - :quantity, version = version + 1 WHERE id = :product_id AND available >= :quantity RETURNING id, available, version` với `product_id=101, quantity=3`. Lần đầu trả `{id: 101, available: 2, version: 8}` và giữ trạng thái này sau commit. Lần hai trả rỗng vì 2 nhỏ hơn 3; trạng thái vẫn là `2, 8`, không được chấp nhận thêm 3 đơn vị. Từ chối `quantity=0` ở lớp đầu vào trước SQL, vì phép đặt hàng phải là số nguyên dương chứ không phải một lần tăng phiên bản không có ý nghĩa.
2. Cho kết quả `one_or_none()` của chuỗi xử lý cập nhật trả `None`, rồi dùng `assertRaises(EditConflict)` khi gọi `set_stock_if_current(fake_session, 205, 10, 2)`. Mock chỉ xác nhận nhánh điều khiển; thêm assertion rằng tham số gửi đi vẫn có `expected_version=2`, không bị thay bằng 3. Ca độc lập thứ hai trả dict đã cho và gọi hàm với `expected_version=3`; khẳng định kết quả bằng `{id: 205, available: 10, version: 4}`. Phiên bản tăng ở kho dữ liệu, không do client quyết định. Không có hàng trả về không đủ để kết luận bản ghi bị xóa.
3. Kịch bản `40P01` cần 2 session khác nhau, 1 lần chờ, trả `{available: 3}`; session thứ nhất rollback/đóng, session thứ hai commit/đóng. Kịch bản `23505` cần 1 session, 0 lần chờ và ném lại `DBAPIError`, vì mã này không thuộc danh sách retry. Kịch bản `40001` cần 3 session, 2 lần chờ và ném lỗi cuối, không chờ sau lần thử cuối. Patch `time.sleep` để không chờ thật và kiểm tra session cũ đã đóng trước lúc chờ; cả ba ca không tạo bất kỳ truy vấn mạng nào.
4. Gộp dòng thành `{101: 1, 205: 3}`, rồi khóa hàng 101 trước 205 theo thứ tự thống nhất. Ca tồn 205 bằng 2 không đủ 3 nên rollback cả đơn; tồn vẫn là 101 bằng 5, 205 bằng 2, không có đơn hoặc outbox được commit. Ca độc lập có tồn 205 bằng 5 thành công với tồn mới 101 bằng 4, 205 bằng 2. Các điều kiện nghiệm thu: (a) không có cập nhật một phần khi thiếu một mặt hàng; (b) đơn và outbox cùng commit hoặc cùng rollback; (c) cùng mã `REQ-A` và cùng nội dung trả lại kết quả đã lưu thay vì tạo đơn mới, còn khác nội dung phải bị từ chối. Ràng buộc duy nhất bảo vệ mã thao tác, bên nhận chống xử lý trùng; nếu gặp lỗi tạm thời thì thử lại toàn bộ giao dịch, không chỉ dòng sản phẩm cuối.

</details>

## Câu hỏi tự kiểm tra

1. Màn hình tải phiên bản 7, tác vụ nền cập nhật lên 8. Vì sao máy chủ không nên tự thay `expected_version` thành 8 rồi ghi lại thay đổi cũ?
2. Một giao dịch giảm tồn kho và gửi email, sau đó lỗi giả lập `40P01` được trả về. Đặt email ở đâu để retry không gửi hai lần?
3. Hai đường nghiệp vụ cần khóa cùng hai sản phẩm. Quy ước thứ tự nào cần thống nhất và vì sao vẫn phải giữ nhánh retry?
4. Sau câu `UPDATE` có điều kiện `version = :expected_version`, không có hàng trả về. Có thể kết luận chắc chắn bản ghi đã bị xóa không?
5. Vì sao ràng buộc `available >= 0` không phát hiện lost update trong ví dụ mở đầu?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Tự thay phiên bản bỏ qua quyết định của người dùng về dữ liệu họ chưa xem. Cần rollback, cho xem trạng thái hiện tại rồi để họ sửa lại hoặc hủy; nếu không, phát hiện phiên bản cũ không còn ngăn được ghi đè.
2. Ghi ý định gửi vào outbox cùng giao dịch nghiệp vụ và gửi sau commit. Vì email không rollback được và giao nhận có thể lặp, cần chống xử lý trùng ở bước gửi hoặc bên nhận, không chỉ chuyển câu lệnh gửi ra một hàm khác.
3. Gộp ID trùng và khóa theo ID tăng dần trên mọi đường ghi liên quan. Quy ước giảm chu trình chờ nhưng trigger, khóa ngoại hoặc đường ghi khác vẫn có thể tạo tranh chấp, nên vẫn phải xử lý lỗi giao dịch và giới hạn retry.
4. Không. Hàng có thể đã đổi phiên bản hoặc đã bị xóa. Trả xung đột chung là lựa chọn hợp lệ; nếu đọc thêm để phân biệt thì phải kiểm tra quyền truy cập và không coi kết quả đó là bảo đảm cho tương lai.
5. Cả hai giá trị ghi đè là 2 và 1 đều không âm nên ràng buộc vẫn đạt, dù tổng lượng đã chấp nhận là 7 từ tồn ban đầu 5. Cần bảo vệ phép kiểm tra và cập nhật, không chỉ kiểm tra giá trị cuối của từng lần ghi.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi nghiệp vụ ghi nêu rõ điều kiện bất biến và phạm vi một hàng hay nhiều hàng.
- [ ] Lớp đầu vào từ chối số lượng không nguyên/dương và phiên bản không hợp lệ trước khi mở giao dịch ghi.
- [ ] Phép kiểm tra nghiệp vụ và cập nhật cùng nằm trong câu lệnh nguyên tử hoặc trong một giao dịch giữ khóa phù hợp.
- [ ] Mọi writer, gồm tác vụ nền và công cụ quản trị, đều tăng phiên bản của dữ liệu cần bảo vệ.
- [ ] Danh sách nhiều sản phẩm đã gộp ID trùng và mọi đường ghi dùng cùng thứ tự lấy khóa.
- [ ] Retry chỉ nhận mã lỗi đã cho phép, tạo session mới, đọc lại toàn bộ và không vượt ngân sách/deadline.
- [ ] Mock xác nhận rollback và đóng session xảy ra trước chờ; lỗi nghiệp vụ và mã lỗi lạ không bị retry.
- [ ] Nhánh lỗi commit không trả thành công và trường hợp kết quả commit không rõ có đường đối soát theo mã thao tác.
- [ ] Tác dụng bên ngoài được tách khỏi phần có thể retry; outbox và phía nhận có chính sách chống xử lý trùng.
- [ ] Phản hồi xung đột không tự ghi đè phiên bản mới, không lộ SQL hay dữ liệu nhạy cảm; kiểm thử dùng mock không tạo tranh chấp thật.

## Tổng kết

Cốt lõi là đặt điều kiện đúng ngay trong thao tác dữ liệu, giữ ranh giới giao dịch rõ ràng và phân biệt xung đột cần quyết định nghiệp vụ với lỗi giao dịch được phép thử lại. Khóa giúp tuần tự hóa phần quyết định ngắn; phiên bản giúp phát hiện trạng thái đã cũ; retry có giới hạn giúp phục hồi khi cơ sở dữ liệu buộc một giao dịch phải bắt đầu lại.

## Tài liệu tham khảo

- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): Tra cứu các mức khóa hàng, thời gian giữ khóa và nguyên tắc phòng tránh deadlock.
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): Đối chiếu hành vi `READ COMMITTED`, việc đánh giá lại điều kiện ghi và giới hạn của các mức cô lập.
- [SQLAlchemy 2.0: Transactions and Connection Management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html): Tra cứu ranh giới `Session.begin()`, commit, rollback và vòng đời session.
- [SQLAlchemy 2.0: Configuring a Version Counter](https://docs.sqlalchemy.org/en/20/orm/versioning.html): Kiểm tra cách dùng `version_id_col` và phạm vi áp dụng khi ORM flush so với cập nhật hàng loạt.
