# Kiểm tra idempotency và tương đương giữa chạy lại với chạy lần đầu

Một tác vụ ghi dữ liệu thành công nhưng mất kết nối trước khi báo thành công cho bộ điều phối. Bộ điều phối thử lại. Nếu lần thử lại cộng thêm doanh thu, chèn thêm bản ghi hoặc gửi thêm một yêu cầu nghiệp vụ, trạng thái cuối có thể sai dù cả hai lần đều dùng cùng đầu vào.

Đây là lý do cần kiểm tra **idempotency**, thường gọi là tính lặp an toàn: áp dụng lại cùng một thao tác không tạo thêm tác động nghiệp vụ ngoài tác động đã có. Tuy vậy, một pipeline luôn bỏ qua mọi đầu vào cũng có thể “không thay đổi khi chạy lại”. Vì thế phải kiểm tra cả hai điều: lần đầu tạo kết quả đúng và các lần lặp giữ đúng kết quả đó.

Bài này đi từ định nghĩa đến một mô hình có trạng thái, thiết kế các ca thử lại tại ranh giới commit và đối chiếu với lần chạy sạch. Tình huống học tập dùng đơn hàng có revision, sự kiện gửi lại và dấu xóa. Các ví dụ SQL, Spark và lakehouse giúp xác định phần nào phải được kiểm tra trên nền tảng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tính xác định của phép biến đổi, tính lặp an toàn của thao tác và tương đương của các lịch chạy.
- Xác định đúng “cùng đầu vào”, trạng thái ban đầu và phạm vi kết quả cần so sánh.
- Thiết kế fixture cho lần đầu, thử lại, phát lại dưới batch mới và chạy lại sau lỗi.
- Kiểm tra cả bản ghi nghiệp vụ, khóa, dấu xóa, sổ sự kiện và ý định tác động bên ngoài.
- Chèn lỗi trước và sau commit để kiểm chứng hành vi khôi phục.
- Nhận ra giới hạn của UPSERT, MERGE, checkpoint và bảng ghi nhận batch.
- Giải thích điều gì đã được chứng minh bởi một phép kiểm thử và điều gì còn cần kiểm tra tích hợp.

## 1. Định nghĩa đúng thuộc tính cần kiểm tra

### 1.1. Tính xác định không đồng nghĩa tính lặp an toàn

Với một hàm thuần `f`, tính xác định nghĩa là cùng đầu vào và cùng ngữ cảnh cho cùng đầu ra:

```text
f(input, context) = cùng một kết quả ở mỗi lần gọi
```

Hàm cộng 100 vào một số là xác định. Nhưng áp dụng nó hai lần lên trạng thái sẽ cộng 200, nên thao tác đó không lặp an toàn.

Đối với một pipeline có trạng thái, gọi `T_B` là thao tác áp dụng batch B lên trạng thái S. Tính lặp an toàn cần xét:

```text
T_B(T_B(S)) ≈ T_B(S)
```

Ký hiệu `≈` nghĩa là tương đương theo những thuộc tính quan sát đã được hợp đồng xác định. Nếu mọi bit của trạng thái đều phải giống thì đó là so sánh chặt hơn; nhiều hệ thống cho phép số lần thử hoặc nhật ký vận hành tăng.

Ví dụ, một trường `attempt_count` có thể từ 1 thành 2. Điều này không nhất thiết phá tính lặp an toàn nghiệp vụ. Ngược lại, số đơn hàng tăng từ 4 thành 8 là thay đổi cần phát hiện.

### 1.2. Chạy sạch và chạy có thử lại

Gọi:

- `S0` là trạng thái ban đầu cố định.
- `B1, B2` là hai batch có đầu vào đã ghim.
- `clean` là lịch áp dụng B1 rồi B2, mỗi batch một lần.
- `retry` là lịch có thể áp dụng B1 nhiều lần và phải khôi phục sau lỗi.

Mục tiêu kiểm thử là:

```text
observable(clean(S0)) = observable(retry(S0))
```

Ngoài ra, cả hai kết quả phải khớp một oracle độc lập. Nếu chỉ so hai lịch chạy dùng cùng mã, cả hai có thể cùng sai theo một cách.

Không so lần chạy đầu từ bảng rỗng với lần chạy lại từ bảng đã có dữ liệu rồi yêu cầu mọi trạng thái trung gian giống nhau. Chúng khác điều kiện ban đầu. Cần xác định điểm cuối và phạm vi tương đương.

### 1.3. Các thuộc tính gần nhau nhưng khác nhau

| Thuộc tính | Câu hỏi |
|---|---|
| Tính xác định | Cùng input và context có tạo cùng phép biến đổi không? |
| Lặp an toàn | Áp dụng lại cùng thao tác có thêm tác động ngoài ý muốn không? |
| Đúng nghiệp vụ | Kết quả có khớp hợp đồng không? |
| Bất biến theo thứ tự | Đảo thứ tự sự kiện có đổi kết quả không? |
| Tương đương chia batch | Một batch lớn và nhiều batch nhỏ có cùng kết quả được yêu cầu không? |
| Khôi phục sau lỗi | Sau một điểm lỗi, thử lại có hội tụ về trạng thái đúng không? |
| Tính nguyên tử | Có để lộ trạng thái chỉ ghi một phần hay không? |

Không phải pipeline nào cũng bất biến theo thứ tự. Nếu hợp đồng sử dụng thứ tự nguồn, đảo thứ tự có thể thay đổi đúng hành vi. Bài này chọn revision đơn điệu để trạng thái đơn cuối cùng không phụ thuộc thứ tự các sự kiện hợp lệ, nhưng đó là một giả định cụ thể.

### 1.4. “Exactly once” cần nêu rõ phạm vi

Một tác vụ có thể được thực thi nhiều lần nhưng chỉ tạo một tác động nghiệp vụ. Ngược lại, một bộ điều phối có thể cố gắng chạy tác vụ một lần nhưng vẫn để lại tác động trùng khi mất phản hồi.

Cần hỏi “một lần” ở đâu:

- Một lần đọc sự kiện?
- Một lần gọi hàm?
- Một lần ghi mỗi khóa vào đích?
- Một lần tạo ý định gửi?
- Một lần bên nhận thực hiện tác động?

Không suy ra bảo đảm toàn hệ thống chỉ từ một thành phần. Một bảng ghi đúng không chứng minh email, yêu cầu HTTP hoặc thông báo khác cũng chỉ tác động một lần.

## 2. Xác định những gì phải giữ nguyên

Trước khi chạy kiểm thử, lập một hợp đồng tương đương.

| Nhóm | Cần đối chiếu | Có thể khác nếu hợp đồng cho phép |
|---|---|---|
| Dữ liệu nghiệp vụ | Khóa, giá trị, revision, trạng thái xóa | Không tự cho phép sai khác |
| Ràng buộc | Tính duy nhất, kiểu, miền giá trị | Không tự bỏ qua |
| Dữ liệu không thuộc phạm vi | Không bị thay đổi | Không |
| Sổ sự kiện | Mỗi event_id gắn với đúng payload | Thứ tự lưu vật lý |
| Sổ batch | Batch đã commit và dấu vân tay đầu vào | Có thêm một batch khi phát lại dưới định danh mới |
| Ý định tác động | Khóa thông điệp và nội dung duy nhất | Số lần gửi thử có thể tăng |
| Vận hành | Trạng thái hoàn tất đáng tin cậy | Log, attempt_id, thời gian chạy, metric thử lại |
| Vật lý | Không nhất thiết thuộc hợp đồng nghiệp vụ | Tên file, thứ tự file, layout, mã transaction |

Một trường thời gian không phải lúc nào cũng được bỏ qua. Nếu `published_at` là thời điểm có ý nghĩa với người sử dụng, chạy lại mà ghi một giá trị mới có thể là lỗi. Cần quyết định rõ đó là metadata vận hành của lần thử hay dữ liệu nghiệp vụ của lần công bố.

### 2.1. So sánh dữ liệu theo đúng đơn vị

Hai bảng cùng 10.000 dòng vẫn có thể khác khóa hoặc giá trị. Hai tổng tiền bằng nhau vẫn có thể có lỗi bù trừ. Một checksum tổng hợp có thể hữu ích để sàng lọc, nhưng không nên là bằng chứng duy nhất khi fixture nhỏ có thể so từng dòng.

Đối chiếu ít nhất:

- Khóa nào có mặt.
- Mỗi khóa xuất hiện bao nhiêu lần.
- Revision nào đang có hiệu lực.
- Giá trị nào thuộc bản đang có hiệu lực.
- Dấu xóa hoặc trạng thái vắng mặt có đúng hợp đồng không.
- Những bản ghi ngoài phạm vi có còn nguyên không.

Với SQL hoặc xử lý phân tán, thứ tự vật lý thường không có ý nghĩa nếu không có yêu cầu sắp xếp. Chuẩn hóa thứ tự để so sánh được, nhưng đừng chuyển thành tập rồi làm mất số lần xuất hiện của dòng trùng.

### 2.2. Cùng input phải gồm cả ngữ cảnh

Một đường dẫn file giống nhau không bảo đảm nội dung giống nhau. Một câu truy vấn giống nhau không bảo đảm bảng nguồn vẫn ở cùng snapshot.

Ngữ cảnh có thể ảnh hưởng kết quả:

- Snapshot hoặc manifest đầu vào.
- Phiên bản logic biến đổi.
- Phiên bản schema và quy tắc nghiệp vụ.
- Dữ liệu tham chiếu.
- Mốc tính toán và cửa sổ thời gian.
- Cấu hình múi giờ, đơn vị hoặc làm tròn.
- Trạng thái đích ban đầu.
- Offset/checkpoint khi chúng tham gia việc đọc nguồn.

Nếu thay một thành phần có ý nghĩa, bạn có thể đang tái tính với một hợp đồng mới chứ không còn thử lại cùng thao tác.

Airflow khuyến nghị tác vụ có kết quả ổn định khi chạy lại, đọc/ghi theo phân vùng cụ thể và tránh dùng thời gian hiện tại cho tính toán quyết định kết quả. Đây là những cách giảm ngữ cảnh thay đổi ngầm giữa các lần thử. [Airflow Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html).

## 3. Tình huống học tập: áp dụng sự kiện đơn hàng có revision

**Mọi mã đơn, số tiền, batch và quy tắc trong bài đều giả lập để học. Chúng không phải dữ liệu sản xuất hoặc một thiết kế giao dịch đã được triển khai.**

Một kho đích lưu phiên bản hiện hành của từng đơn. Đầu vào là sự kiện đầy đủ của một revision, không phải lệnh “cộng thêm” vào số tiền cũ.

### 3.1. Hợp đồng sự kiện

| Trường | Ý nghĩa |
|---|---|
| event_id | Định danh sự kiện ổn định khi gửi lại |
| order_id | Khóa đơn |
| revision | Số nguyên dương, biểu diễn thứ tự nghiệp vụ |
| op | UPSERT hoặc DELETE |
| amount_minor | Số nguyên không âm với UPSERT; NULL với DELETE |

Số tiền dùng đơn vị nguyên giả lập gọi là **đơn vị nhỏ**. Không có chuyển đổi tiền tệ. Số 0 là hợp lệ; boolean không được coi là số tiền hoặc revision.

Quy tắc áp dụng:

1. Event_id đã biết với cùng toàn bộ nội dung là gửi lại, không thêm tác động.
2. Event_id đã biết nhưng nội dung khác là xung đột, từ chối toàn batch.
3. Cùng order_id và revision phải có cùng op và amount. Khác nội dung là xung đột, kể cả revision đó đã bị phiên bản mới hơn thay thế.
4. Revision lớn hơn thay trạng thái hiện hành.
5. Revision nhỏ hơn được ghi nhận là sự kiện hợp lệ nhưng không làm lùi trạng thái hiện hành.
6. Revision bằng nhau với nội dung như nhau không thay trạng thái.
7. DELETE lưu một dấu xóa có revision; không xóa sạch mọi bằng chứng phiên bản.
8. Một UPSERT có revision lớn hơn dấu xóa có thể tạo lại đơn theo hợp đồng này.
9. Mọi cập nhật của một batch thành công phải được commit cùng nhau trong mô hình học tập.

Dấu xóa, hay tombstone, giữ thông tin rằng O01 đã bị xóa ở revision 3. Nếu xóa hẳn dòng mà không giữ revision ở đâu khác, bản revision 2 đến muộn có thể tạo lại đơn sai.

### 3.2. Các sổ trạng thái của mô hình

| Thành phần | Khóa | Vai trò |
|---|---|---|
| orders | order_id | Revision hiện hành, kể cả dấu xóa |
| events | event_id | Payload sự kiện đã ghi nhận |
| revisions | order_id + revision | Nội dung nghiệp vụ đã biết ở mỗi revision |
| batches | batch_id | Dấu vân tay của batch đã commit |
| outbox | event_id | Một ý định ghi nhận sự kiện cho mỗi event_id mới |

Outbox trong bài chỉ chứa thông điệp giả lập `EVENT_RECORDED`. Nó nghĩa là “sự kiện đã được ghi nhận”, không khẳng định trạng thái hiện hành đã đổi. Một sự kiện cũ hợp lệ vẫn có thể được ghi nhận mà không thay orders.

Định nghĩa này giúp so sánh rõ giữa các cách chia batch. Nếu bạn chỉ phát thông điệp khi trạng thái hiện hành đổi, lịch đến khác nhau có thể tạo lịch sử thông điệp khác dù trạng thái cuối giống nhau. Khi đó cần hợp đồng tương đương khác.

### 3.3. Phạm vi batch và dấu vân tay

Một kho trạng thái trong mô hình chỉ thuộc một pipeline giả lập `training-orders`. Batch_id có ý nghĩa trong phạm vi đó, không phải khóa duy nhất toàn cầu.

Một batch gồm:

- Batch_id.
- Pipeline_id.
- Input_snapshot.
- Transform_version.
- Danh sách sự kiện.

Dấu vân tay được tính từ ngữ cảnh và nội dung đã chuẩn hóa thứ tự. Batch cũ có cùng dấu vân tay được nhận ra là đã commit. Nếu cùng batch_id nhưng thay payload, snapshot hoặc phiên bản biến đổi, hệ thống báo xung đột thay vì bỏ qua.

Dấu vân tay không thay thế việc xác thực nguồn hay bảo mật. Nó phục vụ kiểm tra tính nhất quán của danh tính thao tác trong tình huống này.

Mô hình chỉ triển khai `orders_v1`. Ghi một transform_version khác vào metadata không làm mã tự thay đổi hành vi; phải từ chối phiên bản không được hỗ trợ.


## 4. Fixture: trạng thái ban đầu, batch và kết quả kỳ vọng

### 4.1. Trạng thái ban đầu S0

Trạng thái đầu được tạo từ hai sự kiện seed:

| event_id | Đơn | Revision | Thao tác | Số tiền |
|---|---|---:|---|---:|
| E0 | O01 | 1 | UPSERT | 1000 |
| E9 | O09 | 1 | UPSERT | 900 |

S0 có hai đơn đang hoạt động, tổng tiền 1.900 đơn vị nhỏ. O09 là bản ghi ngoài phạm vi thay đổi của hai batch chính, dùng để phát hiện ghi đè hoặc xóa nhầm.

S0 cũng có sổ sự kiện, sổ revision, outbox tương ứng và một batch seed đã commit. Không chuẩn bị một bảng orders có dữ liệu nhưng bỏ trống các sổ khác nếu hợp đồng của hệ thống yêu cầu chúng nhất quán.

### 4.2. Batch B1

| Dòng | event_id | Đơn | Revision | Thao tác | Số tiền |
|---:|---|---|---:|---|---:|
| 1 | E1 | O01 | 2 | UPSERT | 1200 |
| 2 | E2 | O02 | 1 | UPSERT | 500 |
| 3 | E2 | O02 | 1 | UPSERT | 500 |
| 4 | E3 | O03 | 1 | UPSERT | 0 |

E2 lặp y hệt có chủ đích. B1 có bốn dòng nhưng chỉ ba event_id mới.

Kết quả nghiệp vụ kỳ vọng sau B1:

| Đơn | Revision | Trạng thái | Số tiền |
|---|---:|---|---:|
| O01 | 2 | UPSERT | 1200 |
| O02 | 1 | UPSERT | 500 |
| O03 | 1 | UPSERT | 0 |
| O09 | 1 | UPSERT | 900 |

Tổng tiền đang hoạt động là `1200 + 500 + 0 + 900 = 2600`. Sổ events có năm event_id gồm hai seed và ba mới; outbox cũng có năm ý định duy nhất. Sổ batches có seed và B1.

### 4.3. Batch B2

| event_id | Đơn | Revision | Thao tác | Số tiền |
|---|---|---:|---|---|
| E4 | O01 | 3 | DELETE | NULL |
| E5 | O02 | 2 | UPSERT | 700 |

Kết quả trạng thái lưu sau B2:

| Đơn | Revision | Thao tác | Số tiền |
|---|---:|---|---|
| O01 | 3 | DELETE | NULL |
| O02 | 2 | UPSERT | 700 |
| O03 | 1 | UPSERT | 0 |
| O09 | 1 | UPSERT | 900 |

Góc nhìn người sử dụng chỉ có O02, O03 và O09, tổng tiền `700 + 0 + 900 = 1600`. Nhưng kiểm thử nội bộ vẫn phải xác nhận dấu xóa O01 revision 3 còn tồn tại.

Có bảy event_id duy nhất và bảy outbox. Có ba batch đã commit gồm seed, B1 và B2.

### 4.4. Lịch chạy cần kiểm tra

| Ca | Lịch | Kết quả cần đối chiếu |
|---|---|---|
| Lần đầu | S0 → B1 | Oracle sau B1 |
| Thử lại y hệt | S0 → B1 → B1 | Không thay trạng thái bền vững sau B1 |
| Phát lại với batch mới | S0 → B1 → B1-copy | Nghiệp vụ/sự kiện/outbox không đổi; thêm một batch mới |
| Chạy sạch | S0 → B1 → B2 | Oracle sau B2 |
| Chạy có lặp | S0 → B1 → B1 → B2 → B2 | Tương đương chạy sạch |
| Bản cũ đến sau | S0 → B1 → B2 → B1-copy | Không hồi sinh O01 hoặc hạ O02 |
| Lỗi trước commit | S0 → B1 lỗi → B1 | Tương đương lần đầu thành công |
| Lỗi sau commit | S0 → B1 commit nhưng báo lỗi → B1 | Không áp dụng tác động lần hai |
| Nội dung thay dưới cùng batch_id | S0 → B1 → B1 thay payload | Xung đột, không đổi trạng thái |
| Sự kiện xung đột trong batch mới | S0 → B1 → batch lỗi | Toàn batch bị từ chối, không commit phần đầu |

Ca “thử lại B1” và “phát lại dưới batch mới” không giống nhau. Một thiết kế chỉ dựa vào batch_id có thể qua ca đầu nhưng vẫn nhân tác động ở ca sau.

## 5. Mô hình Python có commit giả lập

Các khối Python trong phần này và phần kiểm thử có thể ghép theo thứ tự trong một file học tập. Chúng chỉ dùng thư viện chuẩn, không ghi database, không gửi thông báo và không chạy Spark.

**Mã được cung cấp để đọc và thực hành; chưa được thực thi trong quá trình biên soạn.** “Commit” dưới đây là thay một đối tượng trạng thái trong bộ nhớ, không chứng minh độ bền khi máy tắt hoặc tính nguyên tử của nhiều bảng thật.

### 5.1. Định nghĩa trạng thái và đầu vào

```python
from dataclasses import dataclass, field, asdict, replace
from copy import deepcopy
import hashlib
import json

@dataclass(frozen=True)
class Event:
    event_id: str
    order_id: str
    revision: int
    op: str
    amount_minor: object

@dataclass(frozen=True)
class Batch:
    batch_id: str
    pipeline_id: str
    input_snapshot: str
    transform_version: str
    events: tuple

@dataclass
class State:
    orders: dict = field(default_factory=dict)
    events: dict = field(default_factory=dict)
    revisions: dict = field(default_factory=dict)
    batches: dict = field(default_factory=dict)
    outbox: dict = field(default_factory=dict)

class Conflict(Exception):
    pass

class InjectedFailure(Exception):
    pass

def require_nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")

def validate_event(event):
    if not isinstance(event, Event):
        raise ValueError("expected Event")
    require_nonempty(event.event_id, "event_id")
    require_nonempty(event.order_id, "order_id")
    if type(event.revision) is not int or event.revision <= 0:
        raise ValueError("revision must be a positive integer")
    if event.op == "UPSERT":
        if type(event.amount_minor) is not int or event.amount_minor < 0:
            raise ValueError("UPSERT amount must be a nonnegative integer")
    elif event.op == "DELETE":
        if event.amount_minor is not None:
            raise ValueError("DELETE amount must be None")
    else:
        raise ValueError("unsupported op")

def validate_batch(batch):
    if not isinstance(batch, Batch):
        raise ValueError("expected Batch")
    require_nonempty(batch.batch_id, "batch_id")
    require_nonempty(batch.input_snapshot, "input_snapshot")
    if batch.pipeline_id != "training-orders":
        raise ValueError("wrong pipeline namespace")
    if batch.transform_version != "orders_v1":
        raise ValueError("unsupported transform_version")
    if not isinstance(batch.events, tuple):
        raise ValueError("events must be a fixed tuple")
    for event in batch.events:
        validate_event(event)

def fingerprint(batch):
    event_rows = [asdict(event) for event in batch.events]
    # Sắp theo JSON chuẩn để không phụ thuộc thứ tự dòng đầu vào.
    event_rows.sort(
        key=lambda row: json.dumps(row, sort_keys=True, separators=(",", ":"))
    )
    payload = {
        "pipeline_id": batch.pipeline_id,
        "input_snapshot": batch.input_snapshot,
        "transform_version": batch.transform_version,
        "events": event_rows,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
```

Dấu vân tay giữ số lần xuất hiện trong manifest. B1 đảo thứ tự vẫn có cùng fingerprint, nhưng B1 bị bớt một dòng lặp có fingerprint khác. Đây là chính sách danh tính đầu vào chặt của fixture; nó không mâu thuẫn với việc hai đầu vào đó có thể tạo cùng kết quả nghiệp vụ.

Batch_id không nằm trong hash vì nó là khóa tra sổ. Hai batch_id khác nhau có thể chỉ cùng nội dung. Mỗi bản ghi sổ vẫn gắn khóa riêng với fingerprint và được ghi cùng transaction của mô hình.

### 5.2. Áp dụng bằng bản sao rồi commit một lần

```python
class Store:
    def __init__(self):
        self.state = State()

    def apply(self, batch, fail_at=None):
        allowed_failpoints = {
            None, "after_first_event", "before_commit", "after_commit"
        }
        if fail_at not in allowed_failpoints:
            raise ValueError("unknown failpoint")
        validate_batch(batch)
        digest = fingerprint(batch)

        if batch.batch_id in self.state.batches:
            if self.state.batches[batch.batch_id] != digest:
                raise Conflict("batch_id reused with different input")
            return "ALREADY_COMMITTED"

        staged = deepcopy(self.state)

        for index, event in enumerate(batch.events):
            if event.event_id in staged.events:
                if staged.events[event.event_id] != event:
                    raise Conflict("event_id reused with different payload")
                # Gửi lại y hệt: không thêm outbox hoặc đổi orders.
            else:
                revision_key = (event.order_id, event.revision)
                revision_value = (event.op, event.amount_minor)

                if (
                    revision_key in staged.revisions
                    and staged.revisions[revision_key] != revision_value
                ):
                    raise Conflict("same order revision has conflicting data")

                staged.events[event.event_id] = event
                staged.revisions[revision_key] = revision_value

                current = staged.orders.get(event.order_id)
                if current is None or event.revision > current[0]:
                    staged.orders[event.order_id] = (
                        event.revision, event.op, event.amount_minor
                    )

                # Một ý định cho mỗi event_id mới, kể cả event cũ về revision.
                staged.outbox[event.event_id] = (
                    "EVENT_RECORDED",
                    event.order_id,
                    event.revision,
                    event.op,
                    event.amount_minor,
                )

            if fail_at == "after_first_event" and index == 0:
                raise InjectedFailure("staged first event; not committed")

        staged.batches[batch.batch_id] = digest

        if fail_at == "before_commit":
            raise InjectedFailure("all changes staged; not committed")

        # Điểm commit duy nhất của mô hình trong bộ nhớ.
        self.state = staged

        if fail_at == "after_commit":
            raise InjectedFailure("committed; caller did not receive success")

        return "COMMITTED"

def consumer_view(state):
    return tuple(sorted(
        (order_id, revision, amount)
        for order_id, (revision, op, amount) in state.orders.items()
        if op == "UPSERT"
    ))

def domain_view(state):
    # Bỏ sổ batch vì các cách chia/phát lại batch có thể khác số batch.
    # Giữ dấu xóa, sổ sự kiện, sổ revision và outbox để bắt lỗi ẩn.
    return (
        tuple(sorted(state.orders.items())),
        tuple(sorted(state.events.items())),
        tuple(sorted(state.revisions.items())),
        tuple(sorted(state.outbox.items())),
    )
```

Mọi thay đổi trước commit chỉ nằm ở `staged`. Khi có xung đột hoặc failpoint trước commit, `self.state` giữ nguyên. Sau commit, ném lỗi mô phỏng tình huống phía gọi không nhận được thành công dù trạng thái đã được áp dụng.

Điều này giúp thiết kế kiểm thử nhưng không thay thế transaction thật. Trong database, cần kiểm chứng rollback, ràng buộc và độ bền trên engine. Trong lakehouse nhiều bảng, không tự giả định việc ghi từng bảng có chung một transaction.

### 5.3. Dựng fixture và trạng thái đầu

```python
def make_batch(batch_id, snapshot, events):
    return Batch(
        batch_id=batch_id,
        pipeline_id="training-orders",
        input_snapshot=snapshot,
        transform_version="orders_v1",
        events=tuple(events),
    )

SEED = make_batch("seed", "snapshot-seed", (
    Event("E0", "O01", 1, "UPSERT", 1000),
    Event("E9", "O09", 1, "UPSERT", 900),
))

B1 = make_batch("B1", "snapshot-B1", (
    Event("E1", "O01", 2, "UPSERT", 1200),
    Event("E2", "O02", 1, "UPSERT", 500),
    Event("E2", "O02", 1, "UPSERT", 500),
    Event("E3", "O03", 1, "UPSERT", 0),
))

B2 = make_batch("B2", "snapshot-B2", (
    Event("E4", "O01", 3, "DELETE", None),
    Event("E5", "O02", 2, "UPSERT", 700),
))

def seeded_store():
    store = Store()
    store.apply(SEED)
    return store

EXPECTED_AFTER_B1 = (
    ("O01", 2, 1200),
    ("O02", 1, 500),
    ("O03", 1, 0),
    ("O09", 1, 900),
)

EXPECTED_AFTER_B2 = (
    ("O02", 2, 700),
    ("O03", 1, 0),
    ("O09", 1, 900),
)

EXPECTED_STORED_AFTER_B2 = {
    "O01": (3, "DELETE", None),
    "O02": (2, "UPSERT", 700),
    "O03": (1, "UPSERT", 0),
    "O09": (1, "UPSERT", 900),
}
```

Các expected được viết từ hợp đồng và bảng tính ở phần 4. Không lấy output của `apply` để tự tạo expected. Hàm `seeded_store` dùng chính cơ chế áp dụng để chuẩn bị S0, nên các phép kiểm thử quan trọng vẫn phải đối chiếu các giá trị seed hoặc oracle cuối độc lập; việc seed thành công không tự chứng minh seed đúng.

Sổ revisions trong mô hình giữ mọi revision đã thấy, kể cả revision cũ. Đổi chính sách lưu trữ sổ này có thể ảnh hưởng khả năng phát hiện xung đột khi phát lại dữ liệu rất cũ. Một thiết kế thật cần xác định thời gian lưu và phạm vi bảo đảm phát lại.


## 6. Các phép kiểm thử cho lần đầu và lần lặp

Mã sau dùng các định nghĩa của phần trước trong cùng file học tập. Các ca không tạo file hoặc gọi dịch vụ bên ngoài.

### 6.1. Kiểm tra kết quả đúng trước khi kiểm tra tính ổn định

```python
import unittest

class IdempotencyTests(unittest.TestCase):
    def test_first_run_matches_independent_expectations(self):
        store = seeded_store()
        self.assertEqual(consumer_view(store.state), (
            ("O01", 1, 1000),
            ("O09", 1, 900),
        ))

        self.assertEqual(store.apply(B1), "COMMITTED")
        self.assertEqual(consumer_view(store.state), EXPECTED_AFTER_B1)
        self.assertEqual(set(store.state.events), {"E0", "E9", "E1", "E2", "E3"})
        self.assertEqual(set(store.state.outbox), {"E0", "E9", "E1", "E2", "E3"})
        self.assertEqual(set(store.state.batches), {"seed", "B1"})
        self.assertEqual(store.state.orders["O09"], (1, "UPSERT", 900))

        store.apply(B2)
        self.assertEqual(consumer_view(store.state), EXPECTED_AFTER_B2)
        self.assertEqual(store.state.orders, EXPECTED_STORED_AFTER_B2)
        self.assertEqual(set(store.state.events), {
            "E0", "E9", "E1", "E2", "E3", "E4", "E5"
        })
        self.assertEqual(set(store.state.outbox), set(store.state.events))
        self.assertEqual(set(store.state.batches), {"seed", "B1", "B2"})

    def test_same_batch_retry_changes_no_durable_state(self):
        store = seeded_store()
        store.apply(B1)
        after_first = deepcopy(store.state)

        self.assertEqual(store.apply(B1), "ALREADY_COMMITTED")
        self.assertEqual(store.state, after_first)

    def test_replay_under_new_batch_id_does_not_duplicate_domain_effects(self):
        store = seeded_store()
        store.apply(B1)
        before = domain_view(store.state)

        replay = replace(B1, batch_id="B1-copy")
        self.assertEqual(store.apply(replay), "COMMITTED")
        self.assertEqual(domain_view(store.state), before)
        self.assertEqual(set(store.state.batches), {"seed", "B1", "B1-copy"})

    def test_retry_schedule_matches_clean_schedule(self):
        clean = seeded_store()
        clean.apply(B1)
        clean.apply(B2)

        retried = seeded_store()
        for batch in (B1, B1, B2, B2):
            retried.apply(batch)

        self.assertEqual(retried.state, clean.state)
        self.assertEqual(retried.state.orders, EXPECTED_STORED_AFTER_B2)

    def test_old_replay_does_not_resurrect_or_downgrade(self):
        store = seeded_store()
        store.apply(B1)
        store.apply(B2)
        before = domain_view(store.state)

        store.apply(replace(B1, batch_id="B1-late"))
        self.assertEqual(domain_view(store.state), before)
        self.assertEqual(store.state.orders["O01"], (3, "DELETE", None))
        self.assertEqual(store.state.orders["O02"], (2, "UPSERT", 700))

    def test_old_revision_with_new_event_id_is_recorded_without_downgrade(self):
        store = seeded_store()
        store.apply(B1)
        store.apply(B2)
        before_orders = deepcopy(store.state.orders)

        old_event = make_batch("old-new-id", "snapshot-old", (
            Event("E6", "O01", 1, "UPSERT", 1000),
        ))
        store.apply(old_event)

        self.assertEqual(store.state.orders, before_orders)
        self.assertIn("E6", store.state.events)
        self.assertEqual(store.state.outbox["E6"], (
            "EVENT_RECORDED", "O01", 1, "UPSERT", 1000
        ))
        self.assertEqual(len(store.state.outbox), 8)
```

Ca cuối không yêu cầu toàn bộ trạng thái giống trước vì có một event_id mới hợp lệ. Nó yêu cầu dữ liệu hiện hành không lùi, đồng thời sổ sự kiện/outbox ghi nhận đúng sự kiện mới theo hợp đồng.

Nếu hệ thống coi hai event_id khác nhau nhưng cùng order_id/revision là cùng một sự kiện nghiệp vụ, cần một khóa thông điệp khác. Bài này chủ động dùng event_id cho việc ghi nhận sự kiện và order_id/revision cho nội dung nghiệp vụ.

### 6.2. Kiểm tra lỗi tại ranh giới commit

```python
class FailureRecoveryTests(unittest.TestCase):
    def test_failures_before_commit_leave_state_unchanged_then_retry_converges(self):
        for failpoint in ("after_first_event", "before_commit"):
            with self.subTest(failpoint=failpoint):
                store = seeded_store()
                initial = deepcopy(store.state)

                with self.assertRaises(InjectedFailure):
                    store.apply(B1, fail_at=failpoint)

                self.assertEqual(store.state, initial)
                self.assertNotIn("B1", store.state.batches)

                store.apply(B1)
                self.assertEqual(consumer_view(store.state), EXPECTED_AFTER_B1)

                clean = seeded_store()
                clean.apply(B1)
                self.assertEqual(store.state, clean.state)

    def test_lost_success_response_after_commit_does_not_repeat_effects(self):
        store = seeded_store()
        with self.assertRaises(InjectedFailure):
            store.apply(B1, fail_at="after_commit")

        self.assertEqual(consumer_view(store.state), EXPECTED_AFTER_B1)
        self.assertIn("B1", store.state.batches)
        committed = deepcopy(store.state)

        self.assertEqual(store.apply(B1), "ALREADY_COMMITTED")
        self.assertEqual(store.state, committed)

        clean = seeded_store()
        clean.apply(B1)
        self.assertEqual(store.state, clean.state)

    def test_batch_key_cannot_hide_changed_content(self):
        store = seeded_store()
        store.apply(B1)
        before = deepcopy(store.state)

        altered = replace(B1, events=(
            Event("E1", "O01", 2, "UPSERT", 1300),
        ))
        with self.assertRaises(Conflict):
            store.apply(altered)

        self.assertEqual(store.state, before)

    def test_same_batch_id_cannot_change_snapshot(self):
        store = seeded_store()
        store.apply(B1)
        before = deepcopy(store.state)

        with self.assertRaises(Conflict):
            store.apply(replace(B1, input_snapshot="another-snapshot"))

        self.assertEqual(store.state, before)

    def test_event_conflict_rolls_back_earlier_staged_event(self):
        store = seeded_store()
        store.apply(B1)
        before = deepcopy(store.state)

        bad = make_batch("bad-event", "snapshot-bad", (
            Event("E6", "O06", 1, "UPSERT", 600),
            Event("E1", "O01", 2, "UPSERT", 9999),
        ))
        with self.assertRaises(Conflict):
            store.apply(bad)

        self.assertEqual(store.state, before)
        self.assertNotIn("E6", store.state.events)
        self.assertNotIn("O06", store.state.orders)
        self.assertNotIn("bad-event", store.state.batches)

    def test_historical_revision_conflict_is_not_silently_ignored(self):
        store = seeded_store()
        store.apply(B1)
        store.apply(B2)
        before = deepcopy(store.state)

        bad = make_batch("bad-revision", "snapshot-conflict", (
            Event("E100", "O01", 2, "UPSERT", 1201),
        ))
        with self.assertRaises(Conflict):
            store.apply(bad)

        self.assertEqual(store.state, before)
```

Ca `bad-event` rất quan trọng: sự kiện E6 hợp lệ được xử lý trước khi phát hiện E1 xung đột. Nếu implementation ghi từng dòng trực tiếp, nó có thể để lại E6 mặc dù toàn batch báo thất bại. So sánh đầy đủ trạng thái sau lỗi giúp bắt tác động một phần đó.

Một test chỉ xác nhận “có exception” chưa đủ. Exception có thể xuất hiện sau khi dữ liệu đã bị sửa. Cần kiểm tra trạng thái bền vững và sau đó thử lại theo chính sách.

### 6.3. Đảo thứ tự và thay cách chia batch

```python
class ScheduleEquivalenceTests(unittest.TestCase):
    def test_same_manifest_in_different_order_is_same_batch(self):
        store = seeded_store()
        store.apply(B1)
        before = deepcopy(store.state)

        reordered = replace(B1, events=tuple(reversed(B1.events)))
        self.assertEqual(fingerprint(reordered), fingerprint(B1))
        self.assertEqual(store.apply(reordered), "ALREADY_COMMITTED")
        self.assertEqual(store.state, before)

    def test_one_batch_and_two_batches_have_same_domain_state(self):
        split = seeded_store()
        split.apply(B1)
        split.apply(B2)

        combined = seeded_store()
        combined.apply(make_batch(
            "combined", "snapshot-combined", B1.events + B2.events
        ))

        self.assertEqual(domain_view(combined.state), domain_view(split.state))
        self.assertEqual(combined.state.orders, EXPECTED_STORED_AFTER_B2)
        self.assertNotEqual(
            set(combined.state.batches), set(split.state.batches)
        )

    def test_revision_policy_preserves_final_state_when_batches_reordered(self):
        normal = seeded_store()
        normal.apply(B1)
        normal.apply(B2)

        reversed_schedule = seeded_store()
        reversed_schedule.apply(B2)
        reversed_schedule.apply(B1)

        self.assertEqual(
            domain_view(reversed_schedule.state), domain_view(normal.state)
        )
        self.assertEqual(
            reversed_schedule.state.orders, EXPECTED_STORED_AFTER_B2
        )

    def test_empty_batch_is_committed_once(self):
        store = seeded_store()
        before_domain = domain_view(store.state)
        empty = make_batch("empty", "snapshot-empty", ())

        self.assertEqual(store.apply(empty), "COMMITTED")
        self.assertEqual(domain_view(store.state), before_domain)
        self.assertEqual(store.apply(empty), "ALREADY_COMMITTED")

```

Các phép tương đương chia batch và đảo batch chỉ đúng trong phạm vi hợp đồng đã nêu: các revision không xung đột, mỗi sự kiện là một trạng thái đầy đủ, outbox là EVENT_RECORDED và không có watermark loại bỏ sự kiện cũ.

Nếu pipeline tính tổng theo cửa sổ, dùng trạng thái trung gian hoặc bỏ dữ liệu đến quá muộn, thay cách chia batch có thể thay hành vi được phép. Khi đó cần ghim lịch nguồn, thời gian và chính sách tương ứng thay vì áp dụng máy móc phép kiểm thử trên.

Phần kế tiếp bổ sung một lớp kiểm thử cho outbox. Khi ghép mã thành một file thực hành, runner được đặt sau tất cả định nghĩa. Nếu đặt mã vào nhiều module, cần tổ chức import và discovery phù hợp. Bài học không tạo các file đó hoặc chạy bộ test.

## 7. Outbox: không nhân ý định gửi chưa đủ để chứng minh không nhân tác động

Trong mô hình, mỗi event_id có một outbox duy nhất được commit cùng dữ liệu. Điều này ngăn thao tác áp dụng batch tạo nhiều **ý định** cho cùng sự kiện. Nhưng khi tiến trình gửi gọi một hệ thống khác, vẫn tồn tại khoảng không chắc chắn:

```text
1. Bên gửi gọi bên nhận.
2. Bên nhận thực hiện tác động.
3. Phản hồi bị mất.
4. Bên gửi chưa đánh dấu đã gửi.
5. Bên gửi thử lại.
```

Nếu bên nhận không chống trùng, tác động có thể xảy ra hai lần. Đánh dấu đã gửi trước khi gọi cũng không giải quyết: tiến trình có thể chết sau đánh dấu nhưng trước khi bên nhận thực hiện, làm mất tác động.

### 7.1. Mô phỏng bên nhận có khóa chống trùng

Mã dưới đây chỉ là đối tượng giả trong bộ nhớ, không gửi thông báo thật.

```python
class FakeReceiver:
    def __init__(self):
        self.effects = {}
        self.attempts = {}

    def accept(self, message_id, payload):
        self.attempts[message_id] = self.attempts.get(message_id, 0) + 1
        if message_id in self.effects:
            if self.effects[message_id] != payload:
                raise Conflict("message_id reused with different payload")
            return "DUPLICATE"
        self.effects[message_id] = payload
        return "APPLIED"

class FakeDispatcher:
    def __init__(self):
        self.acknowledged = set()

    def dispatch(self, state, receiver, fail_after_receive=None):
        for message_id, payload in sorted(state.outbox.items()):
            if message_id in self.acknowledged:
                continue
            receiver.accept(message_id, payload)
            if message_id == fail_after_receive:
                raise InjectedFailure("receiver applied; sender lost response")
            self.acknowledged.add(message_id)

class OutboxDeliveryTests(unittest.TestCase):
    def test_retry_can_repeat_delivery_without_repeating_effect(self):
        store = seeded_store()
        store.apply(B1)
        receiver = FakeReceiver()
        dispatcher = FakeDispatcher()

        with self.assertRaises(InjectedFailure):
            dispatcher.dispatch(
                store.state, receiver, fail_after_receive="E0"
            )

        self.assertEqual(len(receiver.effects), 1)
        self.assertNotIn("E0", dispatcher.acknowledged)

        dispatcher.dispatch(store.state, receiver)

        self.assertEqual(receiver.effects, store.state.outbox)
        self.assertEqual(len(receiver.effects), 5)
        self.assertEqual(receiver.attempts["E0"], 2)
        self.assertEqual(dispatcher.acknowledged, set(store.state.outbox))

if __name__ == "__main__":
    unittest.main()
```

Ca này cố ý có hai lần gọi với E0 nhưng một tác động được lưu. Số lần thử tăng là bằng chứng hoạt động, không phải lỗi trùng nghiệp vụ.

Trong một hệ thống thật, khóa chống trùng của bên nhận và việc thực hiện tác động phải có quan hệ nguyên tử phù hợp; sổ chống trùng phải bền vững. Hai dictionary trong ví dụ không bảo đảm điều đó khi tiến trình hoặc máy mất dữ liệu.

Khối `unittest.main()` nằm sau các lớp kiểm thử, nên khi ghép mã theo thứ tự trong bài, runner có thể thấy cả các ca trạng thái lẫn ca outbox. Không có kết quả chạy thực tế nào được khẳng định ở đây.

### 7.2. Phạm vi và hạn lưu khóa

Một message_id cần có namespace trong triển khai thật, chẳng hạn pipeline + loại thông điệp + event_id. Nếu chỉ dùng E1 cho nhiều sản phẩm, các sự kiện khác nhau có thể bị nhầm là trùng.

Nếu bên nhận chỉ giữ khóa chống trùng trong bảy ngày nhưng pipeline cho phép phát lại lịch sử một tháng, tính lặp an toàn của tác động ngoài có thể không còn được bảo đảm. Hạn lưu, phạm vi phát lại và chính sách tái tính phải tương thích.

Không tự đổi message_id mỗi lần thử gửi. Một UUID mới theo attempt_id biến cùng tác động thành nhiều yêu cầu khác nhau ở bên nhận. Ngược lại, không dùng một khóa quá rộng khiến các tác động nghiệp vụ khác nhau bị bỏ qua.


## 8. Kiểm tra SQL: UPSERT cần đi cùng hợp đồng

### 8.1. Chèn lặp và cộng dồn lặp

Hai thao tác thường gây lỗi:

```sql
-- Chèn thêm cùng dữ liệu ở mỗi lần thử.
insert into order_facts(order_id, revision, amount_minor)
select order_id, revision, amount_minor
from candidate_orders;

-- Cộng lại cùng một delta ở mỗi lần thử.
update daily_totals
set amount_minor = amount_minor + :batch_amount
where business_date = :business_date;
```

Câu thứ nhất có thể thêm dòng trùng nếu thiếu ràng buộc. Câu thứ hai có thể nhân tổng ngay cả khi chỉ có một dòng mỗi ngày. Tính duy nhất của khóa không đủ để bảo đảm phép cập nhật lặp an toàn.

Một phương án cho tổng hợp là tính lại giá trị của đúng phạm vi từ nguồn đã ghim rồi thay thế, thay vì cộng lại một delta không được ghi nhận. Một phương án khác là ghi nhận event/delta bằng khóa ổn định và chỉ áp dụng phần chưa có trong cùng cơ chế nguyên tử. Mỗi phương án cần ca kiểm thử phù hợp.

### 8.2. UPSERT theo revision trong PostgreSQL

Đoạn sau minh họa riêng phép ghi trạng thái hiện hành trên PostgreSQL trong **phiên kiểm thử riêng**. Nó chưa triển khai sổ event, sổ batch, outbox hoặc kiểm tra xung đột đầy đủ của mô hình Python. Không dùng đoạn này như một giải pháp hoàn chỉnh.

```sql
begin;

create temporary table training_orders (
    order_id text primary key,
    revision integer not null check (revision > 0),
    op text not null check (op in ('UPSERT', 'DELETE')),
    amount_minor bigint,
    check (
        (op = 'UPSERT' and amount_minor is not null and amount_minor >= 0)
        or
        (op = 'DELETE' and amount_minor is null)
    )
) on commit drop;

insert into training_orders(order_id, revision, op, amount_minor)
values
    ('O01', 1, 'UPSERT', 1000),
    ('O09', 1, 'UPSERT', 900);

insert into training_orders as target
    (order_id, revision, op, amount_minor)
values
    ('O01', 2, 'UPSERT', 1200),
    ('O02', 1, 'UPSERT', 500),
    ('O03', 1, 'UPSERT', 0)
on conflict (order_id) do update
set revision = excluded.revision,
    op = excluded.op,
    amount_minor = excluded.amount_minor
where excluded.revision > target.revision;

-- Chạy lại đúng cùng dữ liệu.
insert into training_orders as target
    (order_id, revision, op, amount_minor)
values
    ('O01', 2, 'UPSERT', 1200),
    ('O02', 1, 'UPSERT', 500),
    ('O03', 1, 'UPSERT', 0)
on conflict (order_id) do update
set revision = excluded.revision,
    op = excluded.op,
    amount_minor = excluded.amount_minor
where excluded.revision > target.revision;

select order_id, revision, op, amount_minor
from training_orders
order by order_id;

rollback;
```

Kết quả dự kiến của SELECT là bốn dòng đúng như oracle sau B1. Bảng tạm và rollback giúp phạm vi thực hành rõ; bài học chưa thực thi câu lệnh.

PostgreSQL cung cấp `ON CONFLICT` để chọn hành động thay cho lỗi xung đột ràng buộc, và nhánh DO UPDATE có thể kèm điều kiện WHERE. Đây là cơ chế ghi; việc xác định khóa, payload và revision nào hợp lệ vẫn thuộc thiết kế của bạn. [Tài liệu INSERT của PostgreSQL](https://www.postgresql.org/docs/current/sql-insert.html).

### 8.3. Những lỗi UPSERT này vẫn có thể che

Điều kiện `excluded.revision > target.revision` giữ bản mới không bị bản cũ ghi đè. Nhưng nếu cùng revision mà số tiền khác, câu lệnh chỉ không cập nhật; nó chưa báo xung đột.

Ví dụ:

```text
Đích: O01 revision 2 amount 1200
Nguồn: O01 revision 2 amount 9999
```

Theo hợp đồng bài học, đây là lỗi cần từ chối. Không cập nhật không đồng nghĩa đã xử lý đúng. Cần kiểm tra nội dung cùng revision và sổ lịch sử phù hợp, đồng thời bảo đảm kiểm tra và ghi không bị đua giữa các tiến trình.

Một câu SELECT kiểm tra trước rồi một câu INSERT sau có thể bị thay trạng thái ở giữa nếu không có transaction, isolation hoặc cơ chế khóa phù hợp. Ca đơn tiến trình trong bộ nhớ không kiểm chứng được ranh giới này.

Các ca tích hợp tối thiểu cho writer thật nên xác nhận:

- Lần đầu ghi đúng.
- Lần thứ hai không thêm dòng hoặc thay giá trị bất ngờ.
- Revision cũ không hạ trạng thái.
- Cùng revision khác payload bị phát hiện theo hợp đồng.
- Lỗi giữa các thay đổi không để lại một phần ngoài chính sách.
- Hai người ghi cùng phạm vi có hành vi được định nghĩa.

Không dùng số dòng “affected” làm bằng chứng duy nhất. Một hệ thống có thể thực hiện cập nhật vật lý dù giá trị nghiệp vụ không đổi; hệ thống khác có thể báo 0 cập nhật cho cùng dữ liệu. Đọc lại trạng thái và đối chiếu hợp đồng mới là bước chính.

## 9. Kiểm tra Spark và lakehouse: ranh giới bảo đảm nằm ở writer

### 9.1. foreachBatch không tự giải quyết mọi lần thử lại

Spark cung cấp DataFrame của microbatch và một batch identifier cho hàm `foreachBatch`. Tài liệu nêu mặc định cơ chế này có bảo đảm ghi at-least-once; việc chống trùng theo batch identifier có thể dùng để xây dựng cách ghi phù hợp. [Structured Streaming: foreachBatch](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html#using-foreach-and-foreachbatch).

Điều cần kiểm thử là nội dung của writer, không chỉ việc hàm được gọi:

```python
# Khung minh họa cần một ứng dụng Spark và writer đã triển khai.
# Không phải chương trình chạy độc lập.
def write_microbatch(batch_df, batch_id):
    logical_key = ("training-orders", stream_generation, batch_id)
    # writer phải xác nhận input và commit tác động theo hợp đồng.
    writer.apply(logical_key, batch_df)
```

`stream_generation` và `writer` trong khung là các phụ thuộc cần được triển khai, không phải biến có sẵn của Spark. Khung không cung cấp một cách ghi hoàn chỉnh.

Batch_id nên được đặt trong namespace của luồng/checkpoint thích hợp. Không mặc nhiên coi một số batch là danh tính toàn cầu qua mọi ứng dụng hoặc mọi lần tạo lại trạng thái luồng.

Checkpoint giúp phục hồi tiến trình đọc và trạng thái liên quan theo khả năng nền tảng. Nó không tự làm một lệnh HTTP trong foreachBatch có tính lặp an toàn. Xóa hoặc thay checkpoint là một kịch bản khôi phục khác cần kiểm tra riêng, không phải thao tác sửa lỗi mặc định.

### 9.2. MERGE không đồng nghĩa idempotency

Một MERGE có thể lặp an toàn nếu cùng dữ liệu được ghi về cùng khóa với giá trị xác định. Nhưng MERGE cũng có thể chứa:

```sql
-- Biểu thức minh họa nguy cơ, không phải câu lệnh hoàn chỉnh.
when matched then update set
    total_amount = target.total_amount + source.delta_amount
```

Nếu cùng delta được áp dụng lại, tổng tiếp tục tăng. Tên lệnh không thay thế việc phân tích tác động.

Delta Lake nhắc rõ rằng MERGE trong foreachBatch phải được thiết kế idempotent vì khởi động lại có thể áp dụng cùng batch nhiều lần. [Delta Lake: upsert từ streaming query](https://docs.delta.io/delta-update/#upsert-from-streaming-queries-using-foreachbatch).

Trước MERGE, còn phải xử lý trường hợp nhiều dòng nguồn cùng khớp một khóa đích theo ngữ nghĩa của engine. Không tùy ý chọn một dòng bằng thứ tự vật lý. Fixture cần có bản gửi lại y hệt và hai payload xung đột để phân biệt khử lặp với mất dữ liệu.

### 9.3. Ghi nhiều bảng cần kiểm thử từng điểm khôi phục

Một pipeline có thể ghi:

1. Bảng đơn.
2. Bảng tổng hợp.
3. Sổ batch.
4. Outbox.

Nếu mỗi bước commit riêng, lỗi sau bước 1 có thể để lại bảng đơn mới nhưng tổng hợp cũ. Thử lại có thể sửa được hoặc làm nhân tổng, tùy cách triển khai.

Một ma trận lỗi nên chỉ rõ:

| Điểm lỗi giả lập | Bằng chứng cần đọc lại |
|---|---|
| Trước ghi dữ liệu | Không có tác động mới |
| Sau bảng đơn, trước tổng hợp | Phạm vi nào đã commit; cơ chế tiếp tục hoặc bù ra sao |
| Sau tổng hợp, trước sổ batch | Thử lại có cộng hoặc phát tác động lần hai không |
| Sau sổ batch, trước outbox | Có nguy cơ bỏ sót ý định gửi không |
| Sau mọi commit, trước phản hồi | Thử lại có nhận ra kết quả đã hoàn tất không |
| Trong lúc công bố manifest | Người đọc có thấy trạng thái nửa cũ nửa mới không |

Mô hình Python gom tất cả vào một điểm commit nên không mô phỏng các trạng thái một phần này. Nếu nền tảng không có transaction chung, thiết kế phải định nghĩa trạng thái trung gian, cách nhận ra công việc còn thiếu và điều kiện công bố. Kiểm thử theo đúng thiết kế đó thay vì giả định một transaction xuyên mọi hệ thống.

### 9.4. Tương đương vật lý và tương đương logic

Hai lần ghi lakehouse có thể tạo tên file hoặc số lượng file khác nhau nhưng cùng bảng logic. Không so đường dẫn file như oracle nghiệp vụ nếu hợp đồng không yêu cầu.

Ngược lại, nếu người dùng đọc trực tiếp một danh sách file hoặc manifest được công bố, phần công bố đó là bề mặt quan sát có ý nghĩa. Cần bảo đảm không có file tạm hoặc dữ liệu chưa hoàn tất bị đọc như đầu ra chính thức.

Ghi lại snapshot/version đích dùng để đối chiếu. Nếu bảng tiếp tục bị tác vụ khác cập nhật trong lúc kiểm thử, phép so sánh có thể không còn nói về cùng trạng thái.

## 10. Phân biệt thử lại, phát lại và tái tính

| Hoạt động | Điều được giữ | Điều có thể thay | Kỳ vọng |
|---|---|---|---|
| Thử lại một lần thất bại | Danh tính thao tác, input và logic | Attempt_id, log | Hoàn tất cùng tác động |
| Phát lại cùng sự kiện | Event_id/payload ổn định | Batch_id hoặc lịch đến | Không nhân tác động đã định |
| Chạy lại một khoảng đã ghim | Snapshot, cửa sổ, logic | Thời điểm vận hành | Kết quả nghiệp vụ tương đương |
| Tái tính với logic mới | Dữ liệu lịch sử có thể giữ | Transform_version | Có thể đổi kết quả đúng chủ đích |
| Bổ sung dữ liệu đến muộn | Phạm vi thời gian có thể giữ | Input snapshot | Kết quả có thể đổi có căn cứ |

Nếu đầu vào thay đổi, không yêu cầu đầu ra bất biến một cách máy móc. Cần xác nhận thay đổi đúng theo revision, cửa sổ và chính sách.

Đổi logic rồi dùng lại batch_id cũ có thể khiến hệ thống bỏ qua công việc cần tính lại. Tạo batch_id mới nhưng không bảo vệ tác động ngoài có thể gửi lại thông điệp lịch sử. Quy trình tái tính cần danh tính và chính sách công bố riêng.

### 10.1. Không tự bỏ qua mọi khác biệt metadata

Một số trường có thể được chuẩn hóa hoặc loại khỏi phép so sánh, nhưng danh sách phải có lý do:

| Trường | Cách xét |
|---|---|
| attempt_id | Thường khác giữa các lần thử; không dùng làm khóa nghiệp vụ |
| last_attempt_at | Có thể tăng; đối chiếu định nghĩa vận hành |
| business_effective_at | Thường phải giữ theo input nghiệp vụ |
| first_published_at | Nếu hợp đồng giữ lần công bố đầu thì không được ghi lại |
| source_snapshot | Phải đúng snapshot được ghim |
| transform_version | Phải đúng phiên bản dùng để tính |
| deleted_revision | Phải giữ để ngăn bản cũ hồi sinh |

Một hàm “xóa mọi cột timestamp trước so sánh” có thể che lỗi quan trọng. Chỉ loại những trường đã được hợp đồng cho phép khác.

### 10.2. Đầu vào rỗng cũng cần kiểm tra

Trong mô hình, batch rỗng hợp lệ được ghi nhận một lần và không thay domain. Nhưng một pipeline sản xuất có thể kỳ vọng dữ liệu bắt buộc cho mỗi ngày; tập rỗng khi đó là lỗi.

Phải phân biệt:

- Đọc thành công và nguồn thật sự rỗng.
- Không đọc được nguồn.
- Chỉ đọc một phần.
- Chưa thực hiện bước đọc.
- Danh sách file rỗng do đang trỏ sai vị trí.

“Không có dòng mới” không được dùng để đánh dấu batch hoàn tất khi chưa có bằng chứng đọc đúng nguồn và phạm vi.


## 11. Quy trình kiểm thử trên một hệ thống thực tế

### 11.1. Chuẩn bị baseline có thể tái tạo

1. Chọn một namespace kiểm thử riêng cho bảng, đường dẫn, checkpoint và sổ gửi.
2. Ghim input snapshot hoặc manifest, phiên bản mã và dữ liệu tham chiếu.
3. Chuẩn bị S0 đầy đủ, gồm dữ liệu nghiệp vụ và trạng thái điều khiển cần thiết.
4. Chạy lịch sạch và lưu bằng chứng trạng thái đã commit.
5. Đối chiếu lịch sạch với oracle.
6. Khởi tạo lại từ S0 độc lập cho mỗi lịch lỗi/thử lại.
7. So lịch thử lại với baseline theo hợp đồng tương đương.
8. Đọc cả bề mặt người dùng và trạng thái nội bộ bảo vệ lần phát lại sau.

Không dùng kết quả của một ca trước làm trạng thái đầu của ca sau trừ khi chuỗi đó là phần được mô tả của ca. Kiểm thử phải chạy riêng được và không phụ thuộc thứ tự runner.

### 11.2. Chèn lỗi ở nơi có ý nghĩa

Một lỗi được chèn trước khi writer bắt đầu chỉ kiểm tra đường thử lại đơn giản. Những điểm khó thường nằm sau tác động nhưng trước xác nhận.

Hãy chọn failpoint gắn với một ranh giới có thể đọc bằng chứng:

- Sau khi chuẩn bị dữ liệu nhưng trước ghi.
- Sau ghi một phần nếu thiết kế cho phép trạng thái trung gian.
- Sau commit dữ liệu nhưng trước cập nhật xác nhận của phía gọi.
- Sau bên nhận thực hiện tác động nhưng trước bên gửi ghi nhận thành công.
- Sau tiến trình khởi động lại và đọc trạng thái bền vững.

Một exception giả không hoàn toàn tương đương việc tiến trình bị dừng đột ngột, mất kết nối hoặc lỗi lưu trữ. Phép kiểm thử tích hợp cần mô phỏng các kiểu lỗi phù hợp với cơ chế phục hồi cần chứng minh. Không biến một ca trong bộ nhớ thành tuyên bố rằng hệ thống chịu được mọi lỗi.

Chỉ chạy thao tác chèn lỗi trong môi trường đã được thiết kế cho kiểm thử với dữ liệu giả lập hoặc phạm vi được cho phép. Bài này không thực hiện chèn lỗi trên dịch vụ nào.

### 11.3. Khởi động lại tiến trình để kiểm tra độ bền

Nếu bộ test giữ toàn bộ sổ chống trùng trong cùng bộ nhớ với writer, nó có thể qua nhưng thất bại ngay khi tiến trình khởi động lại.

Một ca khôi phục bền vững nên:

1. Commit hoặc gây lỗi tại điểm đã chọn.
2. Kết thúc instance writer hiện tại.
3. Tạo instance mới chỉ từ trạng thái đã lưu bền vững.
4. Gửi lại cùng thao tác.
5. Đọc lại đích, sổ điều khiển và tác động liên quan.
6. Đối chiếu với baseline sạch.

Không chuyển một tập `seen_ids` trong bộ nhớ từ instance cũ sang mới nếu hệ thống thật không lưu nó theo cách đó. Fixture phải tái tạo cách khôi phục thực tế.

### 11.4. Đồng thời là một chiều kiểm thử riêng

Mô hình Store trong bài là đơn tiến trình, xử lý tuần tự. Nó không bảo vệ hai writer cùng đọc “batch chưa có” rồi cùng ghi.

Các ca đồng thời có thể gồm:

- Hai lần áp dụng cùng batch_id và cùng payload.
- Cùng batch_id nhưng payload khác nhau.
- Hai batch khác nhau chứa cùng event_id.
- Hai revision khác nhau của cùng order_id.
- Cùng order_id/revision nhưng payload khác.

Kỳ vọng cần được xác định trước. Với hợp đồng bài học, cùng dữ liệu chỉ có một tác động; dữ liệu xung đột phải được phát hiện; revision cuối không bị lùi. Triển khai cần cơ chế transaction, uniqueness, khóa hoặc xử lý xung đột phù hợp nền tảng.

Một test chạy hai tác vụ song song một lần và tình cờ qua chưa chứng minh không có race condition. Cần thiết kế điểm đồng bộ hoặc tình huống cạnh tranh có thể tái hiện, cùng bằng chứng về ràng buộc của hệ thống lưu trữ.

### 11.5. Báo cáo kết quả theo phạm vi đã chứng minh

Một báo cáo kiểm thử hữu ích ghi:

| Mục | Nội dung |
|---|---|
| Ca | Lần đầu, thử lại hay lỗi sau commit |
| Ngữ cảnh | Input snapshot, code/config, S0 |
| Lịch thao tác | Batch và attempt theo thứ tự |
| Failpoint | Vị trí chèn lỗi và bằng chứng đã chạm điểm đó |
| Trạng thái commit | Những phần đã hoặc chưa bền vững |
| Oracle | Bảng/khóa/giá trị và ràng buộc mong đợi |
| Sai khác được phép | Metadata nào được loại, vì sao |
| Kết quả | Khớp hoặc khác ở thuộc tính nào |
| Giới hạn | Chưa kiểm tra concurrency, restart hoặc tác động ngoài nào |

Không viết “idempotency PASS” chỉ vì lần hai không ném lỗi. Không viết “exactly once toàn hệ thống” từ một phép so sánh bảng.

## 12. Những thiết kế sai thường được test bỏ sót

| Thiết kế hoặc phép kiểm tra yếu | Điều bị bỏ sót | Ca cần bổ sung |
|---|---|---|
| Nếu batch_id có rồi thì return, không kiểm tra input | Batch_id tái sử dụng với dữ liệu khác | Cùng khóa, fingerprint khác |
| Sổ batch commit trước dữ liệu | Lỗi sau sổ làm retry bỏ qua dữ liệu thiếu | Failpoint sau đánh dấu, trước dữ liệu |
| Dữ liệu commit trước sổ, không có cơ chế khôi phục | Retry áp dụng lại tác động | Lỗi sau dữ liệu, trước sổ |
| UPSERT nhưng cộng thêm delta | Tổng bị nhân khi chạy lại | Đọc giá trị sau lần hai |
| Xóa cả tombstone | Bản cũ làm hồi sinh đơn | Phát lại bản cũ sau DELETE |
| Lấy “latest” từ nguồn mỗi attempt | Hai lần không còn cùng input | Đổi nguồn giữa attempts và kiểm tra ghim snapshot |
| Chỉ kiểm tra count | Sai khóa hoặc sai giá trị | So từng khóa và payload |
| Bỏ mọi metadata trước so sánh | Che revision, snapshot hoặc thời gian nghiệp vụ sai | Danh sách loại trừ có lý do |
| Outbox không trùng nên kết luận tác động ngoài không trùng | Mất phản hồi sau bên nhận thực hiện | Gửi lại cùng message_id với receiver chống trùng |
| Khóa chống trùng là attempt_id | Mỗi retry thành yêu cầu mới | Hai attempt, cùng thao tác nghiệp vụ |
| Sổ chống trùng chỉ ở bộ nhớ | Mất bảo vệ sau restart | Instance mới từ trạng thái bền vững |
| Chỉ chạy lại ngay lập tức | Bỏ sót phát lại sau bản sửa hoặc dấu xóa | B1 → B2 → B1-copy |

Một bộ test mạnh cũng cần phát hiện implementation “không làm gì”. Oracle lần đầu, kiểm tra thay đổi từ S0 và các khóa mới là điểm neo cho mọi ca ổn định.

## 13. Bài tập thực hành

Các bài sử dụng hợp đồng của tình huống học tập, trừ khi đề ghi riêng một thiết kế khác. Không cần truy cập hệ thống ngoài hoặc chạy mã để giải.

### Bài 1. Phân biệt các thuộc tính

Xét bốn thao tác:

- A: hàm thuần trả `amount * 2`.
- B: mỗi lần chạy cập nhật `total = total + 500`.
- C: mỗi lần chạy đặt `total = 500` cho đúng khóa ngày đã ghim.
- D: mỗi lần chạy không làm gì.

Hãy xác định thao tác nào có thể xác định, thao tác nào lặp an toàn trên trường total và thao tác nào vẫn có thể sai nghiệp vụ. Viết điều kiện kiểm tra để loại D khi pipeline phải nhận đơn mới.

### Bài 2. Tính trạng thái sau lịch phát lại

Bắt đầu từ S0, chạy:

```text
B1
B1
B2
B1-copy   # cùng sự kiện với B1 nhưng batch_id mới
```

Hãy ghi:

1. Trạng thái orders, gồm cả dấu xóa.
2. Consumer view và tổng tiền.
3. Số event_id duy nhất, outbox và batch đã commit.
4. Khác biệt nào so với lịch sạch B1 → B2 được phép?

Vì sao không thể chỉ so số dòng trong consumer view?

### Bài 3. Lỗi trước commit và sau commit

Có ba lần thử độc lập, mỗi lần bắt đầu từ S0:

- F1: B1 lỗi sau sự kiện đầu tiên ở vùng staged.
- F2: B1 lỗi ngay trước commit.
- F3: B1 đã commit nhưng mất phản hồi thành công.

Với mỗi trường hợp, xác định trạng thái bền vững ngay sau lỗi, kết quả của lần thử lại và bằng chứng cần đối chiếu. Vì sao “phía gọi nhận exception” không đủ để kết luận chưa có tác động?

### Bài 4. Batch_id và event_id bị dùng lại

Sau khi B1 thành công, xét từng batch mới độc lập:

- X1: dùng lại batch_id B1 nhưng E1 có amount 1300.
- X2: batch_id mới, chứa E1 với amount 1300.
- X3: batch_id mới, chứa E100 cho O01 revision 2 với amount 1201.
- X4: batch_id mới, chứa E100 cho O01 revision 2 với amount 1200.

Hãy cho biết trường hợp nào xung đột, trường hợp nào hợp lệ và thành phần trạng thái nào có thể thay đổi. Nếu X2 có một sự kiện hợp lệ mới đứng trước E1, sự kiện trước đó có được commit không?

### Bài 5. Dấu xóa và bản cũ đến muộn

Một implementation xóa hẳn O01 khi nhận DELETE revision 3, đồng thời không giữ revision đã xóa ở bất kỳ nơi nào khác.

Sau đó nhận một sự kiện mới E6 cho O01 revision 1 amount 1000.

Hãy chỉ ra kết quả sai có thể xảy ra, oracle đúng theo hợp đồng và fixture tối thiểu để phát hiện. Trong mô hình của bài, E6 có tạo thêm outbox không? Vì sao điều đó không đồng nghĩa O01 được tạo lại?

### Bài 6. Oracle và phạm vi tương đương

Một đội chỉ kiểm tra:

```text
count(target_after_retry) == count(target_after_first)
sum(amount_after_retry) == sum(amount_after_first)
```

Một lỗi làm O01 giảm 100 và O02 tăng 100, số dòng không đổi. Một lỗi khác xóa tombstone nhưng giữ consumer view như cũ.

Hai phép kiểm tra có phát hiện không? Hãy đề xuất phép đối chiếu cho:

- Cùng batch chạy lại.
- Cùng sự kiện dưới batch_id mới.
- Một batch lớn so với hai batch nhỏ.
- Các trường attempt_id và business_effective_at.

### Bài 7. Outbox và mất phản hồi

Một outbox có một thông điệp M1. Bên nhận thực hiện tác động nhưng phản hồi bị mất. Bên gửi thử lại.

Hãy phân tích ba thiết kế:

1. Mỗi attempt tạo message_id mới.
2. Giữ M1 nhưng bên nhận không chống trùng.
3. Giữ M1 và bên nhận ghi khóa chống trùng nguyên tử với tác động.

Trong thiết kế thứ ba, số lần gọi có thể là 2 nhưng số tác động là bao nhiêu? Cần test gì nếu sổ chống trùng của bên nhận bị xóa sau một thời hạn?

### Bài 8. Đánh giá tuyên bố về Spark và MERGE

Một writer foreachBatch dùng MERGE:

```text
Khóa khớp: business_date
Khi khớp: total = target.total + source.delta
Khi chưa khớp: chèn source.delta
```

Người viết nói “có checkpoint và MERGE nên không cần test chạy lại”.

Hãy chỉ ra thiếu sót, thiết kế fixture tối thiểu với giá trị cụ thể và nêu hai hướng sửa ở mức nguyên tắc. Bổ sung một failpoint sau đích commit nhưng trước phía gọi nhận thành công. Nếu writer còn ghi bảng tổng hợp và outbox ở transaction riêng, cần thêm những ca nào?

## 14. Đáp án và hướng dẫn giải

### Đáp án bài 1

A có thể là hàm xác định với input cố định. Tuy nhiên, biểu thức `f(f(x)) = f(x)` không đúng nói chung vì nhân đôi hai lần thành nhân bốn. Nếu A chỉ tính lại từ nguồn bất biến rồi ghi đè cùng kết quả, thao tác ghi tổng thể lại có thể lặp an toàn. Phải xác định thao tác đang xét.

B có thể xác định như một chuyển trạng thái nhưng không lặp an toàn: chạy hai lần cộng 1000.

C lặp an toàn trên total nếu cùng khóa, cùng giá trị và không có tác động khác bị nhân. Nó vẫn có thể sai nghiệp vụ nếu tổng đúng phải là 700 hoặc nếu đã ghi nhầm ngày.

D lặp an toàn theo nghĩa không thay trạng thái, nhưng sai khi hợp đồng yêu cầu nhận dữ liệu mới.

Để loại D, đối chiếu lần đầu với oracle có thay đổi cụ thể: O02 xuất hiện revision 1 amount 500, O01 lên revision 2 amount 1200, hoặc toàn bộ EXPECTED_AFTER_B1. Không chỉ kiểm tra hai lần cho cùng kết quả.

### Đáp án bài 2

Orders cuối:

```text
O01: revision 3, DELETE, None
O02: revision 2, UPSERT, 700
O03: revision 1, UPSERT, 0
O09: revision 1, UPSERT, 900
```

Consumer view có O02, O03 và O09, tổng 1600 đơn vị nhỏ.

Có 7 event_id duy nhất và 7 outbox. Có 4 batch đã commit: seed, B1, B2 và B1-copy. Lần thử lại cùng B1 không thêm batch; B1-copy là thao tác mới nhưng các event_id của nó đều đã được ghi nhận.

So với lịch sạch, domain_view phải giống. Sổ batches có thêm B1-copy là khác biệt được phép. Attempt log nếu được triển khai có thể nhiều hơn, nhưng không được thay dữ liệu nghiệp vụ.

Chỉ so ba dòng consumer view sẽ không phát hiện sai giá trị, sai revision hoặc mất tombstone O01. Dấu xóa không hiện trong consumer view nhưng bảo vệ lần phát lại sau.

### Đáp án bài 3

| Trường hợp | Ngay sau lỗi | Lần thử lại |
|---|---|---|
| F1 | Toàn bộ trạng thái vẫn là S0; B1 chưa có trong sổ | COMMITTED, đúng oracle B1 |
| F2 | Toàn bộ trạng thái vẫn là S0; B1 chưa có trong sổ | COMMITTED, đúng oracle B1 |
| F3 | B1 đã có hiệu lực và có trong sổ | ALREADY_COMMITTED, không đổi trạng thái |

F1 và F2 cần so đầy đủ trạng thái với bản chụp S0, không chỉ kiểm tra thiếu B1 trong ledger. Một triển khai sai có thể chưa ghi ledger nhưng đã sửa orders.

F3 cần xác nhận trạng thái đã đúng B1, rồi phát lại và so toàn bộ trạng thái không đổi. Sau đó đối chiếu với một lần sạch từ S0.

Exception mô tả điều phía gọi biết, không mô tả chắc chắn transaction ở đích. Nếu mất phản hồi sau commit, phía gọi không biết thành công nhưng đích đã thay đổi. Chính khoảng không chắc chắn này đòi hỏi khóa thao tác và cơ chế đối chiếu bền vững.

### Đáp án bài 4

- X1 xung đột batch_id/fingerprint; không đổi trạng thái.
- X2 xung đột event_id/payload; không đổi trạng thái.
- X3 xung đột order_id/revision đã biết; không đổi trạng thái.
- X4 hợp lệ: E100 mới nhưng cùng nội dung revision 2. Orders không đổi; events, outbox và sổ batch thêm bản ghi mới theo hợp đồng.

X4 minh họa việc định danh sự kiện và revision nghiệp vụ khác nhau. Nếu mong muốn không thêm outbox cho X4, cần đổi định nghĩa outbox hoặc khóa thông điệp; không sửa expected tùy ý.

Trong X2, sự kiện hợp lệ đứng trước chỉ được staged. Khi phát hiện E1 xung đột, toàn batch bị từ chối nên sự kiện trước không được commit, không có outbox hoặc batch ledger mới.

### Đáp án bài 5

Nếu không giữ dấu xóa hoặc revision đã xóa ở đâu khác, writer có thể thấy O01 “chưa tồn tại” và chèn revision 1. Đó là hồi sinh dữ liệu cũ.

Oracle đúng là O01 vẫn có trạng thái lưu `(3, DELETE, None)` và không có trong consumer view.

Fixture tối thiểu:

1. UPSERT O01 revision 1.
2. DELETE O01 revision 3.
3. Phát lại revision 1 dưới event_id mới.
4. Đọc cả consumer view và trạng thái revision đã xóa.

Theo mô hình, E6 là event_id mới hợp lệ với nội dung revision 1 khớp lịch sử, nên có thêm outbox EVENT_RECORDED. Nó chỉ ghi nhận sự kiện đến, không phải thông báo rằng trạng thái đơn đã đổi. Orders vẫn giữ revision 3.

### Đáp án bài 6

Hai phép kiểm tra không phát hiện lỗi bù 100 giữa hai đơn. Chúng cũng không phát hiện mất tombstone nếu chỉ xét dòng đang hoạt động.

Đối chiếu phù hợp:

- Cùng batch chạy lại: trong mô hình, toàn bộ State bền vững phải bằng nhau sau lần đầu.
- Sự kiện dưới batch mới: domain_view bằng nhau, sổ batch có thêm khóa mới với fingerprint đúng.
- Một batch lớn và hai batch nhỏ: domain_view bằng nhau theo hợp đồng của fixture; ledger batch khác có chủ đích.
- Attempt_id: có thể khác nếu là metadata vận hành được định nghĩa.
- Business_effective_at: phải giữ theo dữ kiện nghiệp vụ, không bỏ khỏi so sánh chỉ vì là timestamp.

Cần oracle độc lập cho lần đầu, đối chiếu khóa/revision/payload/dấu xóa và ràng buộc duy nhất. Tổng và count chỉ là kiểm tra phụ.

### Đáp án bài 7

1. Message_id mới mỗi attempt khiến bên nhận coi là hai yêu cầu khác nhau; chống trùng theo message_id không giúp gộp chúng.
2. Giữ M1 nhưng bên nhận không chống trùng vẫn có thể tạo hai tác động.
3. Giữ M1 và bên nhận ràng buộc khóa chống trùng với tác động có thể cho hai lần gọi nhưng một tác động trong phạm vi bảo đảm đã thiết kế.

Ca mất phản hồi cần xác nhận lần đầu tác động đã xảy ra nhưng bên gửi chưa ghi nhận, rồi thử lại đúng M1/payload và đọc số tác động thực tế. Không chỉ kiểm tra trạng thái “đã gửi” của bên gửi.

Nếu sổ khóa có hạn lưu, test phát lại sau hạn đó theo chính sách. Hệ thống có thể cần hạn chế phạm vi phát lại, lưu khóa lâu hơn hoặc dùng một định danh nghiệp vụ bền vững ở tầng khác. Không khẳng định bảo đảm một lần vượt quá thời gian lưu mà không có cơ chế hỗ trợ.

### Đáp án bài 8

MERGE đang cộng delta vào trạng thái, nên không lặp an toàn chỉ nhờ tên lệnh. Checkpoint không tự chống tác động ghi tùy chỉnh khi cùng microbatch được áp dụng lại.

Fixture tối thiểu:

```text
Đích đầu ngày D: total = 1000
Batch B: delta = 200
Sau lần đầu: 1200
Sau thử lại cùng B: vẫn phải 1200
Thiết kế cộng trực tiếp sai có thể cho 1400
```

Hai hướng sửa:

- Tính lại tổng tuyệt đối của đúng phạm vi từ nguồn đã ghim rồi thay bằng kết quả xác định.
- Ghi nhận delta/event bằng khóa ổn định và chỉ áp dụng phần chưa được nhận, với tính nguyên tử giữa ghi nhận và tác động.

Failpoint sau commit nhưng trước phản hồi phải cho đích 1200 ngay sau lỗi; lần retry giữ 1200. Nếu ledger commit riêng, cần test mất phản hồi khi ledger chưa được cập nhật.

Với nhiều đích commit riêng, thêm lỗi sau từng đích và trước đích kế tiếp; đọc lại từng bảng/outbox, rồi chạy lại để xác nhận không nhân, không thiếu và có thể công bố một trạng thái nhất quán theo thiết kế. Không suy ra transaction xuyên các đích từ checkpoint.

## 15. Tự đối chiếu trước khi kết luận lặp an toàn

Bạn nên trả lời được:

- Thao tác nào đang được lặp và danh tính của nó là gì?
- Input, snapshot, logic và dữ liệu tham chiếu có thật sự giữ nguyên không?
- Lần đầu đã được đối chiếu với một oracle độc lập chưa?
- Những trường nào bắt buộc giống và những trường nào được phép khác?
- Có kiểm tra phát lại dưới batch_id mới, bản cũ sau bản sửa và sau dấu xóa không?
- Có chèn lỗi sau tác động nhưng trước phản hồi không?
- Có đọc lại trạng thái sau exception thay vì chỉ kiểm tra exception không?
- Sổ chống trùng có sống qua restart và có hạn lưu phù hợp không?
- Các tác động ngoài và các writer đồng thời đã được kiểm tra trong phạm vi nào?

Một kết luận tốt nêu đúng thuộc tính và ranh giới: cùng thao tác, cùng ngữ cảnh, cùng tác động nghiệp vụ, kể cả khi phải thử lại. Đó là cơ sở để người vận hành khôi phục pipeline mà không biến việc chạy lại thành một nguồn sai lệch dữ liệu mới.
