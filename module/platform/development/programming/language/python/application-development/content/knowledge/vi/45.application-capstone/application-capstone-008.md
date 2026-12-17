# Kiểm chứng adapter dữ liệu, quyền sở hữu, giao dịch và migration trên dữ liệu phiên bản cũ

> **Trọng tâm bài học:** Lập chuỗi bằng chứng tĩnh nối hợp đồng adapter, phạm vi chủ sở hữu, tham số bind, giao dịch và chuyển đổi dữ liệu cũ. **Nguyên tắc cốt lõi:** Chỉ công nhận kết quả khi từng bất biến có oracle cụ thể; số tổng đúng hoặc nhãn revision đúng không thay được đối chiếu từng hàng và ranh giới giao dịch.

## Mục tiêu học tập

Sau bài học, người học cần làm được bốn việc:

- Biến yêu cầu nghiệp vụ thành bất biến có thể đối chiếu trên dữ liệu cụ thể.
- Giải thích vì sao mỗi truy vấn đọc hoặc ghi giữ đúng phạm vi chủ sở hữu và dùng giá trị được bind riêng với cấu trúc SQL.
- Mô tả trạng thái trước, trạng thái sau và trạng thái khi hủy giao dịch của một ca sử dụng nhiều bước.
- Lập bản đối chiếu migration từ fixture phiên bản cũ, bao gồm dữ liệu hợp lệ, dữ liệu rỗng và dữ liệu cũ không đáp ứng quy tắc mới.

Một ứng dụng Python có thể trả đúng kết quả khi dùng kho dữ liệu giả nhưng vẫn sai khi nối với cơ sở dữ liệu: quên điều kiện chủ sở hữu, ánh xạ nhầm trạng thái cũ, commit giữa hai thao tác hoặc làm mất dữ liệu trong migration. Trong đồ án tổng hợp, nhiệm vụ của người phát triển không dừng ở việc mô tả phương thức của repository. Cần chỉ ra **hợp đồng nào phải được giữ, dữ liệu nào làm căn cứ và trạng thái nào được phép tồn tại sau mỗi thao tác**.

Bài này xây dựng hồ sơ kiểm chứng tĩnh cho một ứng dụng quản lý công việc hư cấu. Phạm vi gồm adapter dữ liệu, kiểm tra quyền sở hữu, SQL có tham số ràng buộc, ranh giới giao dịch và chuyển đổi dữ liệu từ phiên bản cũ. Đây là phần nền dữ liệu có thể dùng chung cho công cụ dòng lệnh, API web và tác vụ nền trong ứng dụng Python.

> Tất cả tài khoản, định danh và bản ghi dưới đây là dữ liệu học tập do nhóm đồ án sở hữu. Chỉ đọc mã minh họa, bảng dữ kiện và suy luận kết quả dự kiến. Không mở kết nối, chạy SQL, chạy bộ kiểm thử, chạy migration hoặc gửi yêu cầu tới dịch vụ nào trong bài này. Các kết luận được ghi là kết quả đối chiếu tĩnh, không phải bằng chứng đã vận hành thành công trên một hệ quản trị cụ thể.

## 1. Bối cảnh và ranh giới của hồ sơ kiểm chứng

Một **fixture tĩnh** trong bài là bản mô tả cố định của schema, revision và các hàng dữ liệu. Một **oracle** là kết quả dự kiến đã được xác định từ hợp đồng, dùng để đối chiếu. Không có database thật nằm sau các bảng fixture này.

Cần tách ba mức nhận định:

| Mức nhận định | Căn cứ | Cách ghi phù hợp |
| --- | --- | --- |
| Quyết định thiết kế | Hợp đồng do đồ án chọn | “Chỉ chủ sở hữu được hoàn thành công việc” |
| Đối chiếu tĩnh | Đọc mẫu SQL, ánh xạ và bảng trạng thái | “Mẫu ghi có đủ điều kiện owner, state và version” |
| Hành vi lúc chạy | Phụ thuộc driver, kết nối, khóa và cấu hình thực tế | “Chưa được xác nhận trong bài này” |

Việc đọc thấy một khối giao dịch trong mã không tự chứng minh khả năng rollback DDL của mọi database. Tương tự, thấy khai báo khóa ngoại không tự chứng minh mọi kết nối đều đang thực thi khóa ngoại. Hồ sơ tốt nêu rõ những giới hạn này thay vì dùng một nhãn “PASS” cho tất cả.

## 2. Chốt mô hình nghiệp vụ trước khi xem adapter

### 2.1. Ứng dụng và chủ thể

Ứng dụng hư cấu **Sổ Việc** có hai người dùng:

| user_id | Tên hư cấu |
| --- | --- |
| 11 | Mai |
| 22 | Nam |

Mỗi công việc thuộc đúng một người dùng. Bài không có công việc chia sẻ, vai trò quản trị hay chuyển quyền sở hữu. Trạng thái hiện hành của công việc là `open` hoặc `done`.

`actor_id` là định danh chủ thể đã được tầng xác thực cung cấp qua ngữ cảnh tin cậy của ứng dụng. `task_id` chỉ chọn công việc; nó không cấp quyền. Một biểu mẫu hay tham số lệnh không được tự quyết định danh tính chủ thể.

Trong CLI, API và tác vụ nền, cách thu nhận ngữ cảnh có thể khác nhau, nhưng hợp đồng quyền sở hữu không đổi. Nếu chưa xác định được chủ thể hợp lệ, ca sử dụng kết thúc trước khi gọi repository. Tác vụ nền thông thường không mặc nhiên có quyền đọc tất cả công việc.

### 2.2. Bất biến của đồ án

| Mã | Bất biến | Dấu hiệu cần tìm trong thiết kế |
| --- | --- | --- |
| I1 | Mỗi công việc có đúng một chủ sở hữu tồn tại | `owner_id` bắt buộc và tham chiếu người dùng |
| I2 | Đọc chi tiết và danh sách chỉ trong phạm vi chủ thể | Điều kiện owner có trong truy vấn dữ liệu |
| I3 | Hoàn thành chỉ tác động công việc của chủ thể, đang mở và đúng phiên bản | Một điều kiện ghi kết hợp cả ba tiêu chí với khóa công việc |
| I4 | Một lần hoàn thành hợp lệ tăng version đúng một đơn vị | Version được tăng tại thao tác ghi có điều kiện |
| I5 | Hoàn thành và ghi nhật ký nghiệp vụ cùng thành công hoặc cùng không tồn tại | Một đơn vị giao dịch dùng chung kết nối |
| I6 | Migration bảo toàn ID, chủ sở hữu và tiêu đề | Có bảng đối chiếu từng hàng, không chỉ tổng số |
| I7 | Dữ liệu cũ không xác định được ý nghĩa không được tự đoán | Dừng chuyển đổi theo chính sách đã chốt |

Khóa ngoại của I1 chỉ nói chủ sở hữu có tồn tại. Nó không thay I2 hoặc I3: cả Mai và Nam đều tồn tại, nhưng điều đó không cho Mai quyền sửa công việc của Nam.

Thiết kế quyền mặc định là từ chối nếu không chứng minh được điều kiện cho phép. Quyền cần được áp dụng ở mỗi đường gọi nghiệp vụ, không chỉ ở giao diện. Đây là nguyên tắc được trình bày trong [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html); bảng I1–I7 là cách áp dụng riêng của đồ án này.

### 2.3. Hợp đồng thao tác

Bài dùng ba thao tác nhỏ, đủ để kiểm chứng các bất biến:

| Thao tác | Đầu vào đã được chuẩn hóa | Kết quả hợp đồng |
| --- | --- | --- |
| `get_owned` | `actor_id`, `task_id` | Một công việc thuộc actor hoặc `None` |
| `list_owned` | `actor_id` | Các công việc thuộc actor, sắp theo ID tăng dần |
| `complete_owned` | `actor_id`, `task_id`, `expected_version` | Phiên bản mới khi hoàn thành; nếu không thỏa điều kiện thì `TaskNotChanged` |

Tiền điều kiện: các ID và version là số nguyên dương; chủ thể đã xác thực. Sai định dạng là lỗi đầu vào, không phải `TaskNotChanged`. Bảng kết quả bên dưới chỉ dùng đầu vào đáp ứng tiền điều kiện, trừ ca được ghi rõ là thiếu chủ thể.

`TaskNotChanged` là kết quả chung cho trường hợp không có hàng ghi phù hợp: công việc không khả dụng trong phạm vi actor, đã hoàn thành hoặc version không còn khớp. Kết quả này không tiết lộ chủ sở hữu hay nội dung của một công việc ngoài phạm vi. Không thêm truy vấn không có điều kiện owner chỉ để giải thích chi tiết hơn.

Đồ án chọn chính sách **lần hoàn thành lặp lại không tạo thay đổi mới**. Không có nhật ký nghiệp vụ thứ hai, không tăng version lần nữa. Bài không hứa trả lại cùng nội dung phản hồi như lần đầu; đó sẽ là một hợp đồng idempotency khác cần thiết kế riêng.

## 3. Fixture phiên bản cũ và đích chuyển đổi

### 3.1. Fixture F1: dữ liệu cũ hợp lệ

Revision nguồn hư cấu là `r1_tasks`. Schema logic của bảng `tasks` phiên bản 1:

```text
id         : số nguyên, khóa chính
owner_id   : số nguyên, chủ sở hữu theo quy tắc nghiệp vụ cũ
title      : văn bản
done       : số nguyên, quy ước cũ 0 = chưa xong, 1 = đã xong
```

Bản cũ chưa bảo đảm đầy đủ các ràng buộc vật lý mới. Vì vậy, hồ sơ migration phải đối chiếu dữ liệu thực tế được mô tả trong fixture, không giả định mọi hàng cũ đều hợp lệ chỉ vì mã cũ từng ghi được chúng.

Bảng `users` có đúng hai hàng 11 và 22 ở trên. Bảng `tasks` có đúng bốn hàng sau:

| id | owner_id | title | done |
| --- | --- | --- | --- |
| 101 | 11 | Soạn lịch tuần | 0 |
| 102 | 22 | Gửi bản tổng kết | 1 |
| 103 | 11 | Ghi chú 'bản nháp' tiếng Việt | 1 |
| 104 | 22 | Kiểm tra gói phát hành | 0 |

Chưa có bảng nhật ký nghiệp vụ trong revision cũ. Tiêu đề của hàng 103 là văn bản bình thường, có dấu nháy đơn và ký tự tiếng Việt để đối chiếu khả năng giữ nguyên dữ liệu. Nó không phải chỉ dẫn hay một đoạn SQL.

Các số tổng kiểm tra từ F1:

- Có 2 người dùng và 4 công việc.
- Tập ID công việc là `{101, 102, 103, 104}`.
- Mỗi chủ sở hữu có 2 công việc.
- Có 2 hàng `done = 0` và 2 hàng `done = 1`.

### 3.2. Schema đích phiên bản 2

Revision đích hư cấu là `r2_task_state`. Bảng `tasks` đích có:

| Trường | Quy tắc đích |
| --- | --- |
| `id` | Khóa chính, giữ nguyên từ v1 |
| `owner_id` | Bắt buộc, tham chiếu `users.id`, giữ nguyên chủ sở hữu |
| `title` | Văn bản bắt buộc, giữ nguyên nội dung |
| `state` | Bắt buộc, chỉ nhận `open` hoặc `done` |
| `version` | Số nguyên dương, khởi tạo bằng 1 cho mỗi hàng chuyển từ v1 |

Một chỉ mục `(owner_id, id)` phục vụ truy vấn theo chủ sở hữu rồi theo ID. Chỉ mục hỗ trợ truy cập dữ liệu, không thay điều kiện quyền sở hữu.

Bảng mới `task_events` có khóa sự kiện do kho dữ liệu cấp, `task_id` tham chiếu công việc, `actor_id` tham chiếu người dùng, `action` và `new_version`. Đối với ca sử dụng trong bài, `action` là `completed`. Ràng buộc duy nhất `(task_id, new_version)` bổ sung bảo vệ để không lưu hai sự kiện cho cùng phiên bản công việc. Nó không thay điều kiện owner hoặc ranh giới giao dịch.

Migration không tạo sự kiện hoàn thành trong quá khứ. V1 không lưu ai thực hiện hoặc lần hoàn thành nào; việc dựng thêm lịch sử như vậy sẽ bịa dữ kiện. Vì thế `task_events` rỗng ngay sau khi nâng cấp F1.

### 3.3. Oracle sau migration F1

Quy tắc ánh xạ là `0 → open`, `1 → done`, `version → 1`; ba trường `id`, `owner_id`, `title` được sao chép không biến đổi.

| id | owner_id | title | state | version |
| --- | --- | --- | --- | --- |
| 101 | 11 | Soạn lịch tuần | open | 1 |
| 102 | 22 | Gửi bản tổng kết | done | 1 |
| 103 | 11 | Ghi chú 'bản nháp' tiếng Việt | done | 1 |
| 104 | 22 | Kiểm tra gói phát hành | open | 1 |

Sau chuyển đổi: 4 công việc, 2 `open`, 2 `done`, tổng version bằng 4, nhật ký có 0 sự kiện. Những số này hỗ trợ phát hiện sai lệch tổng thể nhưng không đủ chứng minh bảo toàn ownership. Nếu hai hàng bị đổi chéo owner, tổng số theo owner vẫn có thể bằng 2. Do đó phải so cả ánh xạ `id → owner_id` và nội dung từng hàng.

## 4. Đặt adapter ở đúng ranh giới

Trong kiến trúc đồ án, **port** mô tả điều ứng dụng cần; **adapter** chuyển yêu cầu đó thành thao tác của công nghệ lưu trữ. Repository cụ thể không nên quyết định định dạng HTTP, mã thoát CLI hoặc tự chọn danh tính chủ thể.

```text
CLI / API / tác vụ nền
        │ ngữ cảnh chủ thể đã xác thực + dữ liệu đã chuẩn hóa
        ▼
Ca sử dụng của ứng dụng
        │ mở một đơn vị giao dịch khi có ghi
        ▼
Port công việc + port nhật ký
        │ cùng một kết nối trong ca ghi
        ▼
Adapter SQL + bộ ánh xạ hàng dữ liệu
        │
        ▼
Schema được hỗ trợ ở revision r2_task_state
```

Sơ đồ sau bổ sung nhánh quyết định cho **ca ghi trong mô hình**, để người đọc đối chiếu nơi được phép kết luận thành công. Các mũi tên mô tả hợp đồng, không ghi nhận một lần vận hành:

```mermaid
flowchart TD
    A["Đầu vào CLI, API hoặc tác vụ nền"] --> B{"Có chủ thể tin cậy?"}
    B -->|Không| N["Từ chối trước repository"]
    B -->|Có| C["Ca sử dụng mở đơn vị giao dịch"]
    C --> D["Port công việc và adapter SQL"]
    D --> E["Bind giá trị; giữ owner, state, version trong điều kiện ghi"]
    E --> F{"Xác nhận đúng một hàng?"}
    F -->|Không| O["Không thêm sự kiện; kết thúc không thành công"]
    F -->|Có| G["Ghi sự kiện trên cùng kết nối"]
    G --> H{"Commit được xác nhận?"}
    H -->|Có| I["Công nhận task và sự kiện cùng được giữ"]
    H -->|Chưa rõ| J["Ghi kết quả chưa xác định; không báo đã rollback"]
```

Nhánh lỗi trước commit tuân theo bảng mục 7.3: yêu cầu hủy giao dịch và không công bố thành công. Nhánh không xác định số hàng là lỗi adapter, khác với số hàng bằng 0 dẫn tới `TaskNotChanged`.

Một hợp đồng kiểu dữ liệu tối thiểu có thể được đọc như sau. Đây chỉ là mô tả giao diện, không phải chương trình để chạy:

```python
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class Task:
    id: int
    owner_id: int
    title: str
    state: Literal["open", "done"]
    version: int


class Tasks(Protocol):
    def get_owned(self, actor_id: int, task_id: int) -> Task | None: ...

    def list_owned(self, actor_id: int) -> tuple[Task, ...]: ...

    def complete_owned(
        self, actor_id: int, task_id: int, expected_version: int
    ) -> int: ...
```

`Literal` và chú thích kiểu không tự kiểm tra dữ liệu đọc từ database lúc chạy. Bộ ánh xạ vẫn phải xử lý state không thuộc tập cho phép, version không hợp lệ hoặc thiếu trường như một lỗi lưu trữ/schema không tương thích; không tự thay thành `open` hay `version = 1` trong adapter hiện hành.

Điều này giữ trách nhiệm rõ ràng:

- Migration chịu trách nhiệm chuyển biểu diễn v1 sang v2 theo quy tắc đã phê duyệt.
- Adapter v2 chỉ chấp nhận dữ liệu và schema nằm trong hợp đồng v2.
- Ca sử dụng điều phối tác vụ và giao dịch.
- Tầng đầu vào trình bày kết quả cho người dùng, không nhận đối tượng hàng SQL hoặc kết nối từ adapter.

Một adapter trong bộ nhớ có thể giúp diễn giải hợp đồng nhưng không chứng minh được hành vi khóa, khóa ngoại, commit hoặc DDL của adapter SQL. Hai adapter nên cùng giữ ý nghĩa nghiệp vụ; không cần ép cấu trúc cài đặt bên trong giống nhau.

## 5. Đọc SQL theo hai lớp: phạm vi quyền và cách bind giá trị

Các mẫu dưới đây dùng cú pháp SQL văn bản với tham số đặt tên của SQLAlchemy 2.0. Chúng là tài liệu đối chiếu, không được thực thi trong bài. `:actor_id` là vị trí bind, còn tên bảng và cột là phần cấu trúc đã cố định trong mã.

SQLAlchemy mô tả cách truyền dictionary tham số riêng cho `text()` và ranh giới giao dịch trong [Working with Transactions and the DBAPI](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html). Dấu tham số ở đây là cú pháp của SQLAlchemy; không sao chép nguyên sang một driver khác rồi giả định giống nhau.

### 5.1. Đọc một công việc

```sql
SELECT id, owner_id, title, state, version
FROM tasks
WHERE id = :task_id
  AND owner_id = :actor_id
```

Bộ tham số của ca Mai đọc công việc 101:

```json
{"task_id": 101, "actor_id": 11}
```

Khóa chính bảo đảm nhiều nhất một hàng phù hợp. Không có hàng thì ánh xạ thành `None`. Vì owner đã nằm trong truy vấn, adapter không cần lấy một hàng ngoài phạm vi rồi mới lọc sau khi dựng đối tượng.

### 5.2. Đọc danh sách

```sql
SELECT id, owner_id, title, state, version
FROM tasks
WHERE owner_id = :actor_id
ORDER BY id ASC
```

Với `actor_id = 11`, thứ tự oracle là `[101, 103]`; với `actor_id = 22`, thứ tự là `[102, 104]`. Thứ tự được hợp đồng quy định rõ, không dựa vào thứ tự lưu vật lý.

Nếu sau này thêm đếm tổng, phân trang hoặc xuất dữ liệu, truy vấn đếm và truy vấn xuất cũng phải cùng phạm vi owner. Một danh sách đã lọc đúng nhưng số tổng được tính cho toàn bộ người dùng vẫn không giữ trọn hợp đồng dữ liệu.

### 5.3. Ghi hoàn thành có điều kiện

```sql
UPDATE tasks
SET state = 'done',
    version = version + 1
WHERE id = :task_id
  AND owner_id = :actor_id
  AND state = 'open'
  AND version = :expected_version
```

Bộ tham số cho Mai hoàn thành công việc 101 từ version 1:

```json
{"task_id": 101, "actor_id": 11, "expected_version": 1}
```

`state = 'done'` và `state = 'open'` là hằng nghiệp vụ do mã kiểm soát. Các giá trị biến thiên được bind riêng. Không ghép `actor_id`, `task_id`, version hoặc tiêu đề vào câu SQL bằng nối chuỗi, định dạng chuỗi hay thay thế ký tự thủ công.

Ba lớp trong điều kiện ghi phục vụ ba mục đích khác nhau:

1. `id` xác định công việc.
2. `owner_id` giới hạn quyền đối với công việc đó.
3. `state` và `version` giới hạn chuyển trạng thái hợp lệ, tránh ghi đè một trạng thái không còn đúng với tiền đề của lệnh.

Một lần đọc có owner trước đó không thay thế điều kiện owner tại lần ghi. Cũng không dùng mô hình “đọc version rồi ghi không có version”. Điều kiện cần giữ phải nằm trong chính thao tác ghi có điều kiện.

### 5.4. Diễn giải số hàng phù hợp

Đối với mẫu UPDATE đơn, adapter cần cơ chế đã được driver hỗ trợ để xác định có đúng một hàng phù hợp. Quy ước thiết kế:

| Số hàng phù hợp đáng tin cậy | Diễn giải của adapter |
| --- | --- |
| 1 | Thành công; version mới là `expected_version + 1` |
| 0 | `TaskNotChanged`; không thêm sự kiện hoàn thành |
| Lớn hơn 1 | Vi phạm bất biến hoặc lỗi câu lệnh; hủy giao dịch |
| Không xác định | Lỗi hợp đồng driver/adapter; không báo thành công |

SQLAlchemy lưu ý `rowcount` thể hiện số hàng khớp điều kiện; giá trị có thể không khả dụng với một số driver, `RETURNING` hoặc thao tác nhiều bộ tham số. Không coi `-1` là thành công hay là không có hàng. Xem [Getting Affected Row Count from UPDATE, DELETE](https://docs.sqlalchemy.org/en/20/tutorial/data_update.html#getting-affected-row-count-from-update-delete).

Bài chọn một UPDATE đơn, không dùng `executemany` và không dùng `RETURNING`. Khi đọc bản cài đặt thực tế, vẫn phải tìm chính sách xử lý driver không cung cấp số đếm phù hợp. Nếu đổi sang cách xác nhận bằng `RETURNING`, hợp đồng xác nhận cần được mô tả lại theo backend, không chỉ giữ nguyên suy luận từ `rowcount`.

### 5.5. Tách quyền sở hữu khỏi bind SQL

Bind tham số và kiểm tra owner giải quyết hai yêu cầu độc lập. Một câu SQL bind đủ giá trị nhưng thiếu owner vẫn sai quyền. Một câu có owner nhưng tự ghép giá trị vào SQL vẫn không đạt quy tắc ràng buộc tham số của đồ án.

Tên cột sắp xếp không phải giá trị dữ liệu để bind như `task_id`. Bài cố định `ORDER BY id ASC`. Nếu đồ án sau này cho chọn kiểu sắp xếp, lựa chọn từ giao diện phải được ánh xạ qua tập tên cột cố định do mã kiểm soát; không đưa nguyên một chuỗi tùy ý vào cấu trúc truy vấn.

Đối với tiêu đề `Ghi chú 'bản nháp' tiếng Việt`, oracle là giữ nguyên chuỗi. Không xóa dấu nháy, mất dấu tiếng Việt hoặc biến dữ liệu này thành cú pháp SQL. Trường hợp này chỉ đối chiếu văn bản thông thường; không cần dữ liệu bất thường để giải thích nguyên tắc bind.

## 6. Quyền sở hữu phải còn đúng sau ánh xạ và trả kết quả

Một truy vấn đúng chưa đủ nếu các bước sau đó trộn dữ liệu giữa các chủ thể. Dùng bảng điểm kiểm tra sau khi đọc mã adapter:

| Ranh giới | Điều cần đối chiếu tĩnh |
| --- | --- |
| Tạo đối tượng kết quả | `owner_id` lấy từ đúng hàng, không lấy từ biến toàn cục |
| Bộ nhớ đệm, nếu có | Khóa cache và việc phục vụ kết quả giữ phạm vi chủ thể |
| Danh sách | Không nối thêm dữ liệu không được lọc từ nguồn khác |
| Nhật ký kỹ thuật | Không ghi toàn bộ tiêu đề hoặc nội dung ngoài phạm vi |
| Kết quả không thành công | Không đưa hàng bị từ chối vào thông báo lỗi |
| Tái sử dụng repository | Không mang actor hoặc kết nối của yêu cầu cũ sang yêu cầu mới |

Trong bài này không cài cache. Nếu bản đồ án có cache, đó là một thành phần phải được bổ sung vào hồ sơ phạm vi, không thể coi là đã được xác nhận bởi các mẫu SQL trên.

Với API, `None` hoặc `TaskNotChanged` cần được chuyển thành phản hồi theo hợp đồng của API. Với CLI, cần thông báo ngắn gọn và mã thoát phù hợp. Không đưa exception thô của database ra ngoài. Quyết định có phân biệt “không khả dụng” với “xung đột phiên bản” ở giao diện phải được chốt riêng; bài giữ kết quả ghi chung để không cần thêm phép đọc không giới hạn.

## 7. Một ca sử dụng ghi là một đơn vị giao dịch

### 7.1. Thành công gồm những thay đổi nào?

Ca sử dụng “hoàn thành công việc” gồm:

- Cập nhật đúng một công việc từ `open` sang `done`, tăng version.
- Thêm đúng một sự kiện `completed` với task, actor và version mới.

Mẫu dữ liệu của sự kiện cho công việc 101:

```text
(task_id=101, actor_id=11, action=completed, new_version=2)
```

Mẫu chèn, chỉ dùng để đọc đối chiếu:

```sql
INSERT INTO task_events (task_id, actor_id, action, new_version)
VALUES (:task_id, :actor_id, 'completed', :new_version)
```

Đơn vị giao dịch được mô tả bằng giả mã, không phải lệnh chạy:

```text
BẮT ĐẦU ĐƠN VỊ GIAO DỊCH
    lấy một kết nối thuộc đơn vị này
    thực hiện ghi hoàn thành có điều kiện
    nếu không xác nhận được đúng một hàng:
        phát tín hiệu không hoàn thành, không ghi sự kiện
    nếu ghi hợp lệ:
        thêm sự kiện trên cùng kết nối
    chỉ công bố kết quả thành công sau khi commit hoàn tất
NẾU CÓ LỖI TRƯỚC KHI COMMIT HOÀN TẤT
    yêu cầu hủy giao dịch theo cơ chế của thư viện
    không công bố thành công
KẾT THÚC VÀ GIẢI PHÓNG KẾT NỐI
```

Ở SQLAlchemy, `Engine.begin()` là một cách biểu diễn phạm vi quản lý kết nối và commit/rollback của khối. Adapter không được tự commit giữa hai bước; lỗi phải đi tới bộ điều phối giao dịch. Chi tiết khối này có trong [tài liệu giao dịch SQLAlchemy](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html#committing-changes).

### 7.2. Bảng trước/sau của ca thành công

Mỗi bảng trong phần này bắt đầu độc lập từ oracle F1 sau migration:

| Thời điểm logic | Công việc 101 | Số sự kiện của 101 | Có được trả thành công không? |
| --- | --- | --- | --- |
| Trước ca sử dụng | `open`, version 1, owner 11 | 0 | Chưa |
| Sau UPDATE, trước INSERT, chưa commit | Thay đổi đang chờ trong giao dịch | 0 | Không |
| Sau INSERT, trước commit | Thay đổi đang chờ trong giao dịch | 1 đang chờ | Không |
| Sau commit được xác nhận | `done`, version 2, owner 11 | 1 | Có |

Các trạng thái trung gian không phải trạng thái bền vững mà hợp đồng cho phép công bố ra ngoài. Cách kết nối khác quan sát dữ liệu trong thời gian này phụ thuộc mức cô lập và backend; bài không suy ra khả năng nhìn thấy chỉ từ bảng logic.

Sau ca thành công, các hàng 102, 103, 104 không thay đổi. Toàn bộ fixture có 1 `open`, 3 `done`, tổng version bằng 5 và 1 sự kiện. Đây là kết quả dự kiến của **riêng ca hoàn thành 101**, không cộng thêm các ca khác.

### 7.3. Bảng nhánh không thành công

| Điểm dừng giả định khi đọc luồng | Kết quả bền vững theo hợp đồng | Kết quả ca sử dụng |
| --- | --- | --- |
| UPDATE không có hàng phù hợp | Không đổi task, không có sự kiện mới | `TaskNotChanged` |
| Không xác định được số hàng | Không giữ thay đổi của đơn vị giao dịch | Lỗi lưu trữ/hợp đồng adapter |
| Thêm sự kiện không thành công sau UPDATE | Task 101 vẫn `open`, version 1; sự kiện vẫn 0 sau hủy thành công | Không thành công |
| Có lỗi khác trước commit | Không giữ phần thay đổi đã thực hiện trong đơn vị | Không thành công |
| Commit được xác nhận thành công | Giữ cả task lẫn sự kiện | Thành công |
| Mất xác nhận ở thời điểm commit | Chưa biết trạng thái bền vững chỉ từ phía gọi | Kết quả chưa xác định, không tự báo đã rollback |

Hàng cuối rất quan trọng: việc phía gọi gặp exception không luôn chứng minh database chưa commit. Khi kết quả commit chưa xác định, cần chính sách đối soát của ứng dụng; không tự lặp lại các hiệu ứng bên ngoài. Với lệnh hoàn thành này, điều kiện state/version và ràng buộc sự kiện giúp tránh tạo thêm một chuyển trạng thái giống hệt, nhưng chưa phải cam kết xử lý chính xác một lần cho mọi tác vụ.

Không gửi email, gọi dịch vụ bên ngoài hoặc xuất bản thông báo rồi coi rollback database có thể thu hồi chúng. Nếu mở rộng đồ án sang các hiệu ứng đó, cần thiết kế giao nhận riêng, chẳng hạn ghi ý định gửi trong cùng giao dịch; phần đó nằm ngoài phạm vi bài.

### 7.4. Vì sao version không thay thế giao dịch?

`expected_version` giúp thao tác ghi phát hiện tiền đề đã cũ. Nó không gộp UPDATE và INSERT sự kiện thành một đơn vị. Ngược lại, một giao dịch bao quanh hai câu lệnh không tự phát hiện việc người dùng đang hoàn thành dựa trên một phiên bản đã cũ nếu điều kiện version bị bỏ đi.

Phân biệt bốn khái niệm khi giải thích bản thiết kế:

- **Ownership:** chủ thể có được tác động lên hàng này không?
- **Chuyển trạng thái:** hàng đang ở trạng thái cho phép thao tác không?
- **Kiểm soát phiên bản:** lệnh có dựa trên phiên bản phù hợp không?
- **Tính nguyên tử:** các thay đổi liên quan có cùng được giữ hoặc cùng bị hủy không?

Không dùng kết luận về một khái niệm để thay cho ba khái niệm còn lại.

## 8. Ma trận allow/deny tĩnh trên fixture đã nâng cấp

Quy ước: mỗi dòng A01–A11 bắt đầu từ bản oracle F1 v2 nguyên vẹn, không thừa hưởng thay đổi của dòng trước. `ALLOW` là hợp đồng cho phép; `DENY` là hợp đồng không cho thao tác đó tạo kết quả dữ liệu hoặc thay đổi tương ứng. Đây là đối chiếu trên các quan hệ đã biết trong fixture, không phải yêu cầu dò tìm tài nguyên.

| Mã | Chủ thể và thao tác | Kết quả dự kiến | Trạng thái dữ liệu |
| --- | --- | --- | --- |
| A01 | Mai đọc 101 | ALLOW: trả 101, owner 11, `open`, v1 | Không đổi |
| A02 | Mai đọc 102 | DENY: `None`, không có nội dung 102 trong kết quả | Không đổi |
| A03 | Nam đọc 102 | ALLOW: trả 102, owner 22, `done`, v1 | Không đổi |
| A04 | Mai đọc danh sách | ALLOW: đúng `[101, 103]` | Không đổi |
| A05 | Nam đọc danh sách | ALLOW: đúng `[102, 104]` | Không đổi |
| A06 | Thiếu chủ thể xác thực, yêu cầu danh sách | DENY trước repository | Không đổi |
| A07 | Mai hoàn thành 101 với expected v1 | ALLOW: version mới 2 | Chỉ 101 thành `done`, v2; thêm 1 sự kiện cho actor 11 |
| A08 | Mai hoàn thành 102 với expected v1 | DENY: `TaskNotChanged` | Cả 4 task giữ nguyên; 0 sự kiện |
| A09 | Mai hoàn thành 103 với expected v1 | DENY: `TaskNotChanged` vì trạng thái không mở | Cả 4 task giữ nguyên; 0 sự kiện |
| A10 | Mai hoàn thành 101 với expected v2 | DENY: `TaskNotChanged` vì version không khớp | Cả 4 task giữ nguyên; 0 sự kiện |
| A11 | Nam hoàn thành 104 với expected v1 | ALLOW: version mới 2 | Chỉ 104 thành `done`, v2; thêm 1 sự kiện cho actor 22 |

Với A08, “task 102 thuộc Nam” là dữ kiện của bảng học tập, không phải điều adapter được phép tiết lộ cho Mai. Bản đối chiếu có thể biết nguyên nhân từ fixture; kết quả công khai vẫn giữ hợp đồng chung.

### 8.1. Cách tự giải một dòng

Với A07, thay các giá trị đã biết vào bốn điều kiện của mẫu UPDATE:

```text
id = 101                     đúng
owner_id = 11                đúng
state = open                 đúng
version = expected_version   1 = 1, đúng
```

Có đúng một hàng ứng viên theo khóa chính. Oracle là ghi được một hàng, tăng version thành 2 và ghi sự kiện cùng giao dịch.

Với A09, owner đúng nhưng `state = open` sai. Toàn bộ điều kiện kết hợp không thỏa, nên không có ghi và không có sự kiện. Không rút gọn hợp đồng thành “đúng owner là được hoàn thành”.

### 8.2. Chuỗi hai lệnh, không phải hai ca độc lập

Chuỗi S1 bắt đầu từ F1 v2. Mai gửi hai lệnh nghiệp vụ liên tiếp cùng chọn 101 và expected version 1:

| Bước | Đầu vào logic | Kết quả dự kiến | Trạng thái sau bước |
| --- | --- | --- | --- |
| S1.1 | Hoàn thành 101, expected 1 | ALLOW | 101 `done`, v2; 1 sự kiện |
| S1.2 | Hoàn thành 101, expected 1 | `TaskNotChanged` | Vẫn `done`, v2; vẫn 1 sự kiện |

Đây là suy luận tuần tự. Nó giải thích vì sao điều kiện phiên bản và trạng thái ngăn thêm một chuyển đổi trùng trong mô hình đã chốt. Nó không xác nhận hành vi đồng thời, thời gian chờ khóa, retry hay mức cô lập của một hệ quản trị.

### 8.3. Đọc lại dữ liệu sau chuyển đổi trạng thái

Sau S1, danh sách của Mai vẫn có đúng ID `[101, 103]`; chỉ state/version của 101 thay đổi. Danh sách của Nam vẫn có `[102, 104]` với nội dung cũ. Một thao tác cập nhật không được làm thay đổi thành viên của tập công việc thuộc owner nếu hợp đồng không có chuyển quyền.

## 9. Lập bản đồ migration trước khi nói đến công cụ

Migration phải trả lời hai câu hỏi riêng:

1. Cấu trúc nào cần thay đổi để biểu diễn mô hình v2?
2. Mỗi giá trị v1 được hiểu và chuyển như thế nào?

Việc có thể tạo một schema v2 rỗng không trả lời câu hỏi thứ hai. Đồ án cần một đường đi từ `r1_tasks` có dữ liệu cũ tới `r2_task_state`, không chỉ một mô tả tạo mới.

### 9.1. Quy tắc chuyển đổi có miền xác định

| Dữ kiện nguồn | Đích hoặc quyết định |
| --- | --- |
| `done = 0` | `state = open` |
| `done = 1` | `state = done` |
| `done` khác 0/1 hoặc thiếu giá trị | Không đoán; fixture không đủ điều kiện nâng cấp |
| `owner_id` có người dùng tương ứng | Sao chép nguyên owner |
| Không xác định được người dùng của owner | Không tự gán sang tài khoản khác |
| `id`, `title` hợp lệ theo quy tắc nguồn/đích | Giữ nguyên |
| Hàng v1 hợp lệ, chưa có version | Khởi tạo `version = 1` |
| Lịch sử thao tác không được v1 lưu | Không dựng thêm sự kiện lịch sử |

Không dùng quy tắc “mọi giá trị khác 0 đều là done”. Trong hợp đồng cũ, chỉ 0 và 1 có ý nghĩa được xác định. Một phép biến đổi làm chương trình tiếp tục chạy nhưng đổi ý nghĩa dữ liệu vẫn là migration sai.

### 9.2. Trình tự logic để đối chiếu tĩnh

```text
Nguồn r1_tasks
    │
    ├─ xác nhận đúng revision nguồn và đủ cấu trúc nguồn
    ├─ phân loại toàn bộ dữ liệu theo các quy tắc chuyển đổi
    │      └─ nếu còn hàng chưa xác định: dừng, không công nhận nâng cấp
    ├─ mở rộng cấu trúc cần cho biểu diễn v2
    ├─ chuyển đổi dữ liệu hợp lệ theo ánh xạ đã chốt
    ├─ đối chiếu ID, ownership, title, state, version và số lượng
    ├─ hoàn thiện các ràng buộc đích và cấu trúc nhật ký
    └─ chỉ công nhận r2_task_state sau khi mọi điều kiện hoàn tất
Đích r2_task_state
```

Đây là trình tự thiết kế. Việc các bước được gói trong một giao dịch DDL/DML hay chia thành nhiều bước có checkpoint tùy backend và quy mô. Khi chia bước, trạng thái trung gian và điều kiện ứng dụng được phép phục vụ phải được mô tả; không để ứng dụng v2 phục vụ trên một cấu trúc mới chỉ được chuyển một phần.

Đối với đồ án nhỏ này, chọn cửa sổ bảo trì có kiểm soát: không có ghi nghiệp vụ trong thời gian chuyển đổi. Trước khi vận hành thật cần có bản sao lưu và kế hoạch khôi phục đã xác nhận phù hợp môi trường; bài chỉ ghi yêu cầu, không thực hiện các thao tác đó.

### 9.3. Ràng buộc vật lý cần nằm trong hồ sơ

Không chỉ kiểm tra “cột state đã tồn tại”. Bảng đích phải thể hiện đầy đủ:

- Khóa chính và tập ID được giữ nguyên.
- Owner và title không rỗng theo nghĩa `NOT NULL` đã chốt.
- Owner tham chiếu đúng người dùng.
- State chỉ thuộc tập `open`, `done` và không nhận NULL.
- Version có giá trị dương và được ứng dụng xử lý như số nguyên.
- Chỉ mục phục vụ truy vấn đã được giữ hoặc tạo theo thiết kế.
- Bảng sự kiện và các ràng buộc liên quan tồn tại, nhưng không bịa lịch sử cũ.

`CHECK` và `NOT NULL` có vai trò riêng; không suy ra NULL bị cấm chỉ từ một điều kiện so sánh. Mặt khác, chi tiết thực thi kiểu dữ liệu khác nhau giữa các hệ quản trị nên khai báo “INTEGER” không phải chứng cứ duy nhất cho toàn bộ quy tắc dữ liệu.

Nếu dùng SQLite, việc thực thi khóa ngoại là thuộc tính cần được cấu hình cho từng kết nối; thay đổi thiết lập trong một giao dịch đang mở không có hiệu lực như một thay đổi hợp lệ ngoài giao dịch. Đừng giả định chỉ cần thấy `FOREIGN KEY` trong schema là đủ. Tham khảo [SQLite Foreign Key Support](https://www.sqlite.org/foreignkeys.html#fk_enable).

### 9.4. Những giới hạn của Alembic cần nhận diện

Alembic có thể sinh bản migration ứng viên từ chênh lệch schema, nhưng kết quả phải được người phát triển đọc và sửa. Không kỳ vọng công cụ tự hiểu `done` đổi thành `state`, suy ra quy tắc 0/1 hoặc quyết định dữ liệu nào phải được giữ. Xem [Auto Generating Migrations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).

Tài liệu [Data Migrations — General Techniques](https://alembic.sqlalchemy.org/en/latest/cookbook.html#data-migrations-general-techniques) tách vấn đề chuyển dữ liệu khỏi migration schema và nhấn mạnh thiết kế theo ứng dụng. Trong hồ sơ này, bảng ánh xạ và oracle là quyết định nghiệp vụ độc lập với cách đóng gói migration.

Với SQLite, một số thay đổi cấu trúc cần luồng tạo bảng thay thế rồi sao chép dữ liệu; Alembic mô tả cơ chế này trong [Batch Migrations](https://alembic.sqlalchemy.org/en/latest/batch.html). Khi đọc kế hoạch kiểu đó, phải đối chiếu cả khóa, chỉ mục và ràng buộc, không chỉ các cột nhìn thấy.

Khả năng giao dịch SQLite còn phụ thuộc chế độ của driver. Tài liệu [SQLAlchemy SQLite dialect](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#transactions-with-sqlite-and-the-sqlite3-driver) và [sqlite3 của Python 3.12](https://docs.python.org/3.12/library/sqlite3.html#transaction-control) giải thích các chế độ kiểm soát giao dịch. Vì thế không viết kết luận chung rằng mọi DDL SQLite đều đã nằm trong rollback chỉ nhờ một context manager.

## 10. Các fixture cũ bổ sung và kết quả chuyển đổi dự kiến

Những fixture sau là **các ca độc lập**, không cộng dồn. Tên revision và dữ liệu được ghi trực tiếp trong đề; không cần tìm tệp hay kết nối khác.

### 10.1. Dữ kiện nguồn

| Fixture | Revision nguồn | Bảng users | Bảng tasks nguồn |
| --- | --- | --- | --- |
| F1 | `r1_tasks` | 11, 22 | Đúng 4 hàng ở mục 3 |
| F2 | `r1_tasks` | 11, 22 | Rỗng, nhưng schema v1 vẫn đầy đủ |
| F3 | `r1_tasks` | 11, 22 | 4 hàng F1 và thêm `(105, 11, 'Việc cũ chưa rõ trạng thái', 2)` |
| F4 | `r1_tasks` | 11, 22 | 4 hàng F1 và thêm `(106, 33, 'Việc cũ thiếu chủ sở hữu hợp lệ', 0)` |

Trong F3, `done = 2` không có ý nghĩa theo hợp đồng nguồn. Trong F4, `owner_id = 33` không có hàng người dùng tương ứng. Đây là dữ liệu cũ không nhất quán do đề bài hư cấu cung cấp; không có hành động tìm kiếm tài khoản hoặc tài nguyên bên ngoài nào.

### 10.2. Đề tự đối chiếu

Không xem phần đáp án ngay. Với mỗi fixture, hãy viết:

1. Có đủ tiền điều kiện để công nhận migration hoàn tất không?
2. Tổng số công việc đích dự kiến là bao nhiêu nếu thành công?
3. Nếu không thể hoàn tất, dữ kiện nào chưa xác định và có được tự thay thế nó không?
4. Revision được phép công nhận cuối cùng là gì?
5. Những trường nào phải được giữ nguyên từng hàng?

Riêng F1, hãy đối chiếu ánh xạ owner và state của cả bốn ID. Riêng F2, giải thích vì sao dữ liệu rỗng vẫn cần đối chiếu schema và revision.

### 10.3. Phần tự đối chiếu

<details>
<summary>Đáp án đối chiếu F1–F4 và năm yêu cầu ở mục 10.2</summary>

| Fixture | Quyết định dự kiến | Dữ liệu đích được công nhận | Revision được công nhận |
| --- | --- | --- | --- |
| F1 | Cho phép hoàn tất theo ánh xạ đã chốt | 4 task đúng bảng mục 3.3; 0 sự kiện | `r2_task_state` |
| F2 | Cho phép hoàn tất | 0 task, 2 users, 0 sự kiện; schema v2 đầy đủ | `r2_task_state` |
| F3 | Từ chối hoàn tất vì `done = 2` chưa có ánh xạ | Không công nhận kết quả chuyển đổi một phần; không tự chuyển 105 thành done | Giữ nguồn `r1_tasks`, không đánh dấu đích |
| F4 | Từ chối hoàn tất vì owner 33 không hợp lệ | Không gán 106 cho Mai hoặc Nam, không tự tạo người dùng mới | Giữ nguồn `r1_tasks`, không đánh dấu đích |

Với F3 và F4, chính sách của bài là phát hiện không hợp lệ ở bước phân loại trước khi thay đổi dữ liệu. Nếu một cài đặt đã thay đổi cấu trúc trước khi phát hiện, chỉ từ bài này không thể kết luận trạng thái vật lý đã khôi phục hoàn toàn. Khi đó hồ sơ phải ghi trạng thái trung gian chưa được công nhận, ngừng phục vụ và nêu yêu cầu khôi phục theo khả năng giao dịch của môi trường. Không được đổi nhãn revision để che một chuyển đổi dở dang.

F2 giúp tránh một nhầm lẫn phổ biến: “không có hàng dữ liệu” không có nghĩa “không cần migration”. Adapter v2 vẫn đòi cột state/version, ràng buộc đích và bảng nhật ký đúng hợp đồng.

Với F1, ánh xạ owner là `{101: 11, 102: 22, 103: 11, 104: 22}`; state tương ứng là `open, done, done, open`. Mỗi hàng giữ nguyên `id`, `owner_id`, `title` và nhận version 1, vì v1 không có version. Với F2, không có hàng task để đổi nhưng hai người dùng vẫn được giữ. Với F3/F4, không có tổng số task đích nào được công nhận; các trường nguồn vẫn phải được bảo toàn khi dừng trước thay đổi. Không tự thay giá trị 2 hoặc owner 33 để tạo một kết quả đích có vẻ hợp lệ.

</details>

## 11. Kiểm chứng kết hợp: migration đúng nhưng adapter còn phải đúng

Sau khi F1 được chuyển sang oracle v2, áp dụng ma trận A01–A11 với đúng dữ liệu đó. Đây là bước nối giữa hai hồ sơ, không phải một lần chạy chương trình.

Bảng truy vết ngắn:

| Yêu cầu | Bằng chứng tĩnh | Kết quả dự kiến liên quan |
| --- | --- | --- |
| Bảo toàn ownership qua migration | So từng cặp `(id, owner_id)` trước/sau | 101/103 vẫn của Mai; 102/104 vẫn của Nam |
| Đọc đúng phạm vi sau nâng cấp | Mẫu SELECT có owner, bộ ánh xạ không trộn hàng | A01–A05 |
| Không cho hoàn thành việc ngoài owner | Điều kiện owner trong UPDATE | A08 không thay đổi dữ liệu |
| Không hoàn thành lại việc cũ đã done | Ánh xạ `1 → done` và điều kiện `state = open` | A09 không tạo sự kiện |
| Version ban đầu nhất quán | Mỗi hàng F1 bắt đầu v1 | A07 thành công với v1, A10 không khớp v2 |
| Thay đổi task và sự kiện nguyên tử | Cùng kết nối, cùng đơn vị giao dịch, không commit ở repository | Bảng nhánh mục 7 |
| Không bịa lịch sử | Nhật ký rỗng sau migration | Chỉ ca nghiệp vụ mới tạo sự kiện |

Một migration nhầm mọi trạng thái thành `open` có thể vẫn giữ đúng owner, nhưng A09 sẽ có oracle sai. Một migration giữ đủ 4 hàng nhưng đổi owner của 101 và 102 có thể giữ tổng số, nhưng A01/A02 không còn đúng. Một adapter bỏ kiểm tra version có thể không lộ sai qua thao tác đọc, nhưng vi phạm A10. Vì vậy, hồ sơ cần các bằng chứng bổ sung cho nhau.

### 11.1. Revision và khả năng phục vụ

Đồ án chốt adapter hiện hành chỉ phục vụ schema `r2_task_state`. Bản dữ liệu ở `r1_tasks`, revision không nhận diện hoặc chuyển đổi chưa hoàn tất không được coi là sẵn sàng cho ca sử dụng v2. Thay vì âm thầm tự tạo cột trong mỗi yêu cầu, ứng dụng cần một quyết định sẵn sàng rõ ràng ở ranh giới vận hành.

Không coi việc ghi một nhãn revision là bằng chứng dữ liệu đã được chuyển đổi. Trong thiết kế migration, nhãn chỉ được công nhận khi cấu trúc và các bất biến dữ liệu đã đáp ứng điều kiện đích.

Nếu triển khai cuốn chiếu cần cả ứng dụng cũ và mới cùng hoạt động, phải thiết kế thêm giai đoạn tương thích. Bài này không giả định khả năng đó: nó đã chọn không có ghi nghiệp vụ trong cửa sổ chuyển đổi.

### 11.2. Downgrade và khôi phục không đồng nghĩa

Ở thời điểm vừa chuyển F1 sang v2, `open/done` còn ánh xạ ngược được thành 0/1. Nhưng sau A07, v2 đã có version 2 và một sự kiện mà v1 không có cấu trúc tương ứng. Hạ schema có thể làm mất lịch sử/version dù vẫn giữ được trạng thái công việc.

Do đó, chính sách của đồ án không hứa downgrade không mất dữ liệu. Hồ sơ cần nêu rõ giới hạn và chọn kế hoạch khôi phục phù hợp, đồng thời phân biệt dữ liệu mới phát sinh sau nâng cấp với bản sao lưu trước nâng cấp. Khôi phục bản cũ không tự giữ lại các ghi mới.

Không xóa dữ liệu không hiểu, không bỏ ràng buộc để công nhận migration thành công và không chọn một tài khoản mặc định cho owner chưa xác định. Những thay đổi dữ liệu mang tính nghiệp vụ như vậy cần quyết định riêng, ngoài hợp đồng bài này.

## 12. Hoàn thiện hồ sơ đồ án mà không phóng đại mức xác nhận

Một hồ sơ kiểm chứng tĩnh ngắn nhưng đầy đủ nên có các phần sau:

| Thành phần | Nội dung tối thiểu |
| --- | --- |
| Phạm vi | Ứng dụng hư cấu, chủ thể, thao tác và revision hỗ trợ |
| Hợp đồng | Tiền điều kiện, kết quả, các bất biến I1–I7 |
| Dữ liệu nguồn | Schema v1 và fixture F1–F4 đủ để tự suy luận |
| SQL và ánh xạ | Mẫu đọc/ghi, tham số tách riêng, quy tắc xử lý kết quả |
| Giao dịch | Đơn vị ghi, kết nối chung, thời điểm trả thành công và nhánh chưa xác định |
| Migration | Ánh xạ từng trường, điều kiện dừng, schema/revision đích |
| Oracle | Bảng v2, ma trận allow/deny, chuỗi S1 và số tổng đối chiếu |
| Giới hạn | Chưa xác nhận driver, khóa, isolation, rollback DDL và hiệu năng lúc chạy |

Mẫu kết luận phù hợp với phạm vi bài:

```text
Đã đối chiếu tĩnh:
- Mẫu đọc/ghi bao gồm phạm vi owner theo hợp đồng.
- Giá trị đầu vào được mô tả bằng tham số bind riêng.
- Ca hoàn thành đòi ghi task và sự kiện trong cùng đơn vị giao dịch.
- F1/F2 có oracle chuyển đổi xác định; F3/F4 không đủ điều kiện hoàn tất.
- Không dựng lịch sử cũ và không thay owner khi thiếu dữ kiện.

Chưa xác nhận bằng vận hành:
- Hành vi driver và cấu hình kết nối cụ thể.
- Cơ chế khóa, mức cô lập, lỗi commit và rollback DDL thực tế.
- Hiệu năng, giới hạn tài nguyên và khả năng phục hồi của môi trường triển khai.
```

Không ghi “đã chạy migration thành công” hoặc “tất cả ca kiểm thử đều đạt” khi chỉ mới đọc mẫu và điền bảng. Hồ sơ này chuẩn bị một nền tảng có thể kiểm tra và chuyển giao; việc xác nhận lúc chạy là công việc riêng, cần môi trường và phạm vi được phép tương ứng.

## Sản phẩm mẫu: hồ sơ nghiệm thu tĩnh Sổ Việc

### Kịch bản đầu-cuối và sản phẩm bàn giao

Nhóm đồ án cần xác định adapter v2 có hợp đồng nhất quán với dữ liệu được chuyển từ F1 hay không. Đầu vào là đúng hai người dùng 11/22, bốn hàng F1 ở mục 3.1, revision `r1_tasks`, các mẫu SQL ở mục 5 và đơn vị giao dịch ở mục 7. Không có dịch vụ hay cơ sở dữ liệu thật. Sản phẩm bàn giao là **bộ tiêu chí chấp nhận cùng snapshot oracle hoàn chỉnh** dưới đây, dùng để đọc và đánh dấu bằng tay, không phải chương trình hoặc báo cáo chạy thử.

| Mốc | Given: dữ kiện đã chốt | When: thao tác được mô tả | Then: kết quả dự kiến phải đối chiếu |
| --- | --- | --- | --- |
| C1 | F1 v1; chưa có lịch sử | Áp dụng trên giấy ánh xạ 0/1 | Bốn hàng đúng mục 3.3; owner/title/ID không đổi; tất cả version 1; 0 sự kiện |
| C2 | Oracle C1; chưa công nhận sẵn sàng | Đọc hồ sơ schema/revision đích | Chỉ công nhận phục vụ v2 nếu đủ ràng buộc mục 9.3 và `r2_task_state`; không chỉ đổi nhãn |
| C3 | Oracle C1; actor 11 đã xác thực | Đối chiếu `list_owned(11)` | Đúng `[101, 103]` theo ID; không đổi dữ liệu |
| C4 | Oracle C1; actor 11, task 101, expected 1 | Đối chiếu ca hoàn thành có commit được xác nhận | Snapshot dưới đây; chỉ 101 tăng version; đúng một sự kiện; sau đó mới được báo thành công |
| C5 | Snapshot sau C4 | Đối chiếu lần hoàn thành thứ hai của 101, expected 1 | `TaskNotChanged`; snapshot giữ nguyên; không có sự kiện thứ hai |

**Snapshot oracle sau C4 và C5**, không cộng thêm A11 hoặc một ca độc lập khác:

| id | owner_id | title | state | version |
| --- | --- | --- | --- | --- |
| 101 | 11 | Soạn lịch tuần | done | 2 |
| 102 | 22 | Gửi bản tổng kết | done | 1 |
| 103 | 11 | Ghi chú 'bản nháp' tiếng Việt | done | 1 |
| 104 | 22 | Kiểm tra gói phát hành | open | 1 |

Nhật ký có đúng một sự kiện nghiệp vụ `(task_id=101, actor_id=11, action=completed, new_version=2)`; khóa sự kiện do kho cấp không được suy đoán từ fixture. Tổng đối chiếu là 2 users, 4 task, 1 `open`, 3 `done`, tổng version 5 và 1 sự kiện. Danh sách Mai vẫn `[101, 103]`, Nam vẫn `[102, 104]`. Nhãn của hồ sơ là **đã đối chiếu tĩnh**, không phải “đã chạy đạt”.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Tách cấu trúc SQL khỏi giá trị:** C4 đối chiếu nguyên mẫu UPDATE cố định với bộ bind `actor_id=11`, `task_id=101`, `expected_version=1`. Điều này giữ cách truyền dữ liệu độc lập với cấu trúc, nhưng quyền vẫn cần điều kiện owner; bind không cấp quyền.
2. **Giữ điều kiện ở lần ghi:** C4 cần đồng thời owner 11, state `open` và version 1. C5 không thể tăng version lần nữa vì tiền đề không còn đúng; một lần đọc hợp lệ trước đó không thay được điều kiện ghi.
3. **Một kết quả nghiệp vụ, một giao dịch:** Snapshot chỉ được công nhận sau xác nhận commit của cả task và sự kiện trên cùng kết nối. Nếu chỉ task được giữ mà thiếu sự kiện thì I5 sai, dù số task vẫn bằng 4.
4. **Tương thích là điều kiện sẵn sàng:** C2 đòi cả schema và nội dung đạt v2. Adapter không tự chữa v1 khi phục vụ yêu cầu; cửa sổ chuyển đổi không có ghi nghiệp vụ nên không cần giả định ứng dụng cũ/mới cùng ghi tương thích.

Nhánh ngoại lệ độc lập bắt đầu lại từ C1: nếu sau UPDATE 101, việc thêm sự kiện thất bại và hủy giao dịch được xác nhận, oracle trở về `open`, version 1, 0 sự kiện; không công nhận snapshot C4. Nếu mất xác nhận lúc commit thì ghi **chưa xác định**, không suy ra đã quay về C1. Với dữ kiện tĩnh A08, actor 11 không có quyền hoàn thành 102: kết quả vẫn là `TaskNotChanged`, không đưa tiêu đề hoặc owner của 102 vào phản hồi. Đây là kết quả từ chối dự kiến trên bản ghi đã biết, không phải hướng dẫn gửi yêu cầu thử vào một hệ thống.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong hồ sơ |
| --- | --- | --- |
| Bind đủ tham số rồi coi như đã kiểm tra quyền | Bind giải quyết cách truyền giá trị, không chứng minh quan hệ chủ thể với hàng | Đối chiếu riêng điều kiện `owner_id = :actor_id` trong cả SELECT và UPDATE; A02/A08 phải giữ kết quả từ chối |
| Chỉ lọc owner khi đọc trước, bỏ owner/version ở lần ghi | Tiền đề lần đọc không bảo đảm điều kiện tại lần ghi; vi phạm I3 | Dùng nguyên điều kiện kết hợp id, owner, state, version ở mục 5.3 để suy oracle; không thay bằng kết quả đọc cũ |
| Xóa dấu nháy trong tiêu đề 103 để “làm sạch SQL” | Làm thay đổi dữ liệu nghiệp vụ và không tạo được ranh giới bind đúng | Giữ nguyên `Ghi chú 'bản nháp' tiếng Việt`; đối chiếu giá trị riêng với cấu trúc SQL cố định, không tự escape hoặc nối chuỗi |
| Coi `rowcount = -1` là có hàng hoặc không có hàng | Driver không xác định số đếm, nên chưa đủ căn cứ chọn thành công hay `TaskNotChanged` | Ghi lỗi hợp đồng adapter, không ghi thêm sự kiện hoặc báo thành công; phân biệt với số đếm đáng tin cậy bằng 0 |
| Repository tự commit task trước khi ghi sự kiện | Lỗi ở bước sau có thể để lại task đã đổi nhưng thiếu lịch sử | Quyền commit thuộc đơn vị giao dịch dùng chung kết nối; chỉ công bố sau xác nhận commit cả hai bước |
| Thấy đủ 4 hàng và revision đích rồi công nhận migration | Tổng số và nhãn không phát hiện đổi chéo owner hoặc mất dấu tiếng Việt | So từng ID với owner/title và ánh xạ state/version; đối chiếu ràng buộc schema riêng với revision |
| Tự đổi F3 thành done hoặc gán F4 cho Mai | Dữ kiện chưa có ý nghĩa/chủ sở hữu hợp lệ; “sửa” như vậy là đổi nghiệp vụ | Từ chối hoàn tất trước thay đổi, giữ `r1_tasks`; ghi rõ hàng 105 hoặc 106 cần quyết định riêng |
| Có exception lúc commit nên kết luận chắc chắn rollback | Phía gọi có thể thiếu thông tin xác nhận dù dữ liệu đã commit | Ghi kết quả chưa xác định và yêu cầu chính sách đối soát riêng; không công bố thành công, không khẳng định đã hủy |

## Bài thực hành

Chỉ lập bảng hoặc văn bản từ dữ kiện trong bài. Mỗi bài là một ca độc lập; không dùng kết quả của bài trước, không chạy mã, SQL, kiểm thử hoặc migration.

### Bài 1. Ánh xạ một hàng và nhận diện tham số

Đầu vào: hàng F1 `(103, 11, "Ghi chú 'bản nháp' tiếng Việt", 1)`, schema v1 và quy tắc mục 3.3. Mô tả ca `get_owned(actor_id=11, task_id=103)` theo mẫu mục 5.1. Đầu ra: đủ năm trường của hàng v2, dictionary tham số đọc, hai thành phần cấu trúc SQL cố định và kết quả đọc dự kiến. Giải thích có được sửa dấu nháy trong title hay không.

### Bài 2. Phân loại điều kiện và kết quả từ chối

Đầu vào: oracle F1 v2, actor đã xác thực. Ba ca **độc lập** là Mai hoàn thành 104 expected 1; Nam hoàn thành 104 expected 2; Nam hoàn thành 104 expected 1. Đầu ra: bảng ba dòng nêu điều kiện owner/state/version đúng hay sai, kết quả hợp đồng, trạng thái 104 và số sự kiện sau mỗi ca. Nêu thông tin nào không được đưa ra ngoài trong ca sai owner.

### Bài 3. Phân biệt hủy được xác nhận với kết quả chưa rõ

Đầu vào: oracle F1 v2, actor 11 hoàn thành 101 expected 1. Xét ba nhánh độc lập: (a) UPDATE xác nhận một hàng, INSERT lỗi và hủy giao dịch được xác nhận; (b) cả hai thao tác được mô tả là xong nhưng mất xác nhận lúc commit; (c) cơ chế số đếm trả `-1` sau UPDATE. Đầu ra: trạng thái được phép kết luận của 101/sự kiện, kết quả ca sử dụng và lý do cho từng nhánh. Không bổ sung thao tác kết nối hay đối soát thực tế.

### Bài 4. Lập quyết định migration và khả năng phục vụ

Đầu vào: bốn fixture độc lập F1–F4 ở mục 10; adapter chỉ hỗ trợ `r2_task_state`; không có ghi nghiệp vụ trong cửa sổ chuyển đổi. Đầu ra: bảng quyết định cho từng fixture gồm đủ điều kiện hoàn tất hay không, tổng task/sự kiện đích được công nhận, revision được công nhận và điều kiện sẵn sàng v2. Với F1, liệt kê ánh xạ owner theo ID và ba trường cần bảo toàn; với F2, nêu hai kiểm tra schema dù không có task. Kết thúc bằng một câu phân biệt downgrade với khôi phục sau khi đã phát sinh sự kiện mới.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Hàng v2 là `id=103`, `owner_id=11`, `title="Ghi chú 'bản nháp' tiếng Việt"`, `state=done`, `version=1`. Dictionary đọc là `{"task_id": 103, "actor_id": 11}`. Tên bảng `tasks` và các cột/điều kiện của mẫu SELECT là cấu trúc cố định, không do hai giá trị bind quyết định. Kết quả là task 103 vì owner khớp; không sửa dấu nháy vì title là dữ liệu cần giữ nguyên, không phải cú pháp SQL.

**Bài 2.** Mỗi hàng dưới đây dùng lại F1 v2 ban đầu:

| Ca | Owner / state / version | Kết quả | 104 và nhật ký sau ca |
| --- | --- | --- | --- |
| Mai, 104, expected 1 | Sai / đúng / đúng | `TaskNotChanged` vì toàn bộ điều kiện không thỏa | `open`, v1, owner 22; 0 sự kiện |
| Nam, 104, expected 2 | Đúng / đúng / sai | `TaskNotChanged` vì version không khớp | `open`, v1, owner 22; 0 sự kiện |
| Nam, 104, expected 1 | Đúng / đúng / đúng | Version mới 2, chỉ báo thành công sau commit xác nhận | `done`, v2, owner 22; 1 sự kiện `(104, 22, completed, 2)` |

Trong ca sai owner, kết quả chung không kèm title hoặc owner của 104. Nguyên nhân chi tiết chỉ được suy từ fixture học tập, không cần thêm truy vấn không giới hạn để giải thích cho Mai.

**Bài 3.** (a) Kết luận 101 vẫn `open`, v1 và 0 sự kiện sau hủy đã được xác nhận; ca không thành công vì I5 không cho giữ một nửa thay đổi. (b) Chưa xác định snapshot bền vững từ thông tin phía gọi: không báo thành công, cũng không khẳng định `open`, v1 hoặc 0 sự kiện; phải ghi thiếu xác nhận commit. (c) `-1` là số đếm chưa xác định, không phải 0 hoặc 1; dừng nhánh thành công, không thêm sự kiện và yêu cầu hủy theo cơ chế giao dịch. Chỉ công nhận không giữ thay đổi khi việc hủy có căn cứ xác nhận; nếu chưa có thì ghi chưa đủ bằng chứng về snapshot cuối.

**Bài 4.**

| Fixture | Hoàn tất dự kiến | Task / sự kiện đích được công nhận | Revision và điều kiện sẵn sàng |
| --- | --- | --- | --- |
| F1 | Có theo ánh xạ đã chốt | 4 / 0 | `r2_task_state`; đối chiếu đủ dữ liệu từng hàng, schema và ràng buộc đích |
| F2 | Có dù nguồn tasks rỗng | 0 / 0 | `r2_task_state`; vẫn cần state/version và bảng sự kiện/ràng buộc đúng v2 |
| F3 | Không, hàng 105 có done 2 | Không công nhận snapshot đích | Giữ `r1_tasks` theo chính sách dừng trước thay đổi; không sẵn sàng v2 |
| F4 | Không, hàng 106 có owner 33 không tồn tại | Không công nhận snapshot đích | Giữ `r1_tasks` theo chính sách dừng trước thay đổi; không sẵn sàng v2 |

F1 giữ `{101: 11, 102: 22, 103: 11, 104: 22}` và nguyên `id`, `owner_id`, `title`; vì tổng số không phát hiện mọi đổi chéo nên phải so theo ID. F2 vẫn giữ 2 users và cần đối chiếu cấu trúc, không thể lấy tập task rỗng làm bằng chứng schema đã đạt. Downgrade có thể bỏ version/lịch sử mới, còn khôi phục bản trước nâng cấp không tự bảo toàn các ghi mới; không được hứa hai việc này tương đương hoặc không mất dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao F1 sau migration có 4 task và vẫn 2 task mỗi owner nhưng chưa đủ chứng minh ownership được giữ nguyên?
2. Nếu mẫu UPDATE bind mọi giá trị nhưng không chứa owner, nó đáp ứng bất biến nào và còn thiếu điều gì?
3. Vì sao sau A07 không được phép có 101 ở `done`, v2 nhưng nhật ký vẫn rỗng khi ca sử dụng đã báo thành công?
4. Vì sao F3 không được chuyển `done = 2` thành `done` chỉ để thỏa tập state mới?
5. Nếu không nhận được xác nhận commit, có được ghi “mọi thay đổi đã rollback” không?
6. Vì sao tạo schema v2 rỗng không thay được hồ sơ nâng cấp từ F1?

<details>
<summary>Đáp án định hướng Câu hỏi 1–6</summary>

1. Số tổng không phát hiện mọi hoán đổi giữa các hàng. Cần so ánh xạ từng `id → owner_id` và nội dung phải bảo toàn.
2. Bind đáp ứng cách đưa giá trị vào SQL, nhưng không chứng minh quyền sửa một hàng. Điều kiện owner vẫn bắt buộc; thiếu nó vi phạm I3.
3. I5 yêu cầu task và sự kiện cùng được giữ. Nếu ca sử dụng đã xác nhận thành công mà chỉ task được lưu, ranh giới giao dịch hoặc cách công bố kết quả không đáp ứng hợp đồng.
4. Hợp đồng v1 chỉ xác định 0 và 1. Giá trị 2 chưa có ý nghĩa được phê duyệt; tự ép nó sang một trạng thái là thay dữ kiện nghiệp vụ, không phải chỉ sửa cấu trúc.
5. Không. Kết quả commit có thể chưa xác định từ phía gọi. Cần phân biệt lỗi đã xác nhận hủy với mất thông tin xác nhận.
6. Schema rỗng không cho thấy quy tắc ánh xạ 0/1, bảo toàn tiêu đề/owner, xử lý hàng cũ không hợp lệ hay chính sách lịch sử. Những điều đó nằm trong đường nâng cấp dữ liệu cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bất biến I1–I7 có dữ kiện nguồn và oracle cụ thể, không chỉ nhận xét chung.
- [ ] Actor lấy từ ngữ cảnh xác thực tin cậy; thiếu actor kết thúc trước repository như A06.
- [ ] Mẫu đọc chi tiết/danh sách và mẫu ghi đều giữ phạm vi owner; không bổ sung truy vấn bỏ owner để giải thích lỗi.
- [ ] Giá trị biến thiên nằm trong bộ bind riêng; tiêu đề 103 giữ nguyên dấu nháy và tiếng Việt; cấu trúc SQL được cố định.
- [ ] Điều kiện ghi chứa đủ id, owner, state, expected version; phân biệt số đếm 0, 1 và chưa xác định.
- [ ] Task và sự kiện dùng cùng kết nối, cùng đơn vị giao dịch; chỉ công bố thành công sau commit xác nhận.
- [ ] Nhánh lỗi INSERT và mất xác nhận commit có kết luận khác nhau; không biến thiếu xác nhận thành khẳng định đã rollback.
- [ ] F1 được so từng ID với owner/title/state/version; số tổng 4 task và tổng version 4 chỉ là kiểm tra bổ sung sau migration.
- [ ] F2 vẫn có oracle schema/ràng buộc/revision; F3/F4 dừng trước thay đổi, không gán trạng thái hoặc owner mặc định.
- [ ] Ma trận A01–A11 dùng lại F1 v2 cho mỗi dòng; chỉ S1 và C4→C5 là chuỗi có kế thừa trạng thái.
- [ ] Điều kiện sẵn sàng chỉ chấp nhận v2 hoàn chỉnh; giới hạn tương thích, downgrade và khôi phục được ghi rõ.
- [ ] Kết luận gắn nhãn đối chiếu tĩnh, nêu phần chưa xác nhận driver/isolation/DDL; không kèm thông tin đăng nhập, kết nối thật hoặc tuyên bố đã chạy đạt.

## Tổng kết

Điểm cốt lõi của bài là giữ một chuỗi lập luận xuyên suốt: **hợp đồng nghiệp vụ → dữ kiện nguồn → mẫu truy cập dữ liệu → ranh giới giao dịch → ánh xạ migration → oracle sau chuyển đổi**. Mỗi mắt xích phải giải thích được bằng các dữ kiện đã biết, và mỗi kết luận phải đúng với mức bằng chứng thực sự đang có.

## Tài liệu tham khảo

1. [SQLAlchemy 2.0 — Working with Transactions and the DBAPI](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html). Tra cứu `text()`, truyền tham số riêng và phạm vi commit/rollback của `Engine.begin()`; không suy từ ví dụ này ra hành vi mọi driver.
2. [SQLAlchemy 2.0 — Getting Affected Row Count from UPDATE, DELETE](https://docs.sqlalchemy.org/en/20/tutorial/data_update.html#getting-affected-row-count-from-update-delete). Tra cứu số hàng khớp, ý nghĩa `-1` và giới hạn phụ thuộc driver khi diễn giải `rowcount`.
3. [Alembic — Auto Generating Migrations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html). Tra cứu phạm vi bản migration ứng viên và trách nhiệm đọc/sửa thủ công; công cụ không quyết định ý nghĩa dữ liệu cũ cho ứng dụng.
4. [Alembic Cookbook — Data Migrations: General Techniques](https://alembic.sqlalchemy.org/en/latest/cookbook.html#data-migrations-general-techniques). Tra cứu sự khác nhau giữa chuyển schema và chuyển dữ liệu, cùng giới hạn downgrade và nhu cầu thiết kế riêng cho từng ứng dụng.
5. [Python 3.12 — sqlite3: Transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control). Tra cứu khác biệt giữa điều khiển giao dịch qua `autocommit` và cơ chế legacy; dùng để nhận diện giới hạn của kết luận rollback trong hồ sơ.
6. [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html#fk_enable). Tra cứu điều kiện thực thi khóa ngoại theo kết nối và giới hạn thay đổi thiết lập khi giao dịch đang mở; khóa ngoại không thay quyền sở hữu nghiệp vụ.
