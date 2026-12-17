# Khử trùng sự kiện và áp dụng thay đổi theo khóa

Một nguồn CDC có thể giao lại sự kiện khi ACK bị mất. Một phiên bản cũ có thể hoàn tất xử lý sau phiên bản mới. Nếu consumer chỉ nối tiếp mọi dòng, dữ liệu bị trùng; nếu bỏ mọi dòng cùng mã đơn, những cập nhật hợp lệ lại mất. Cần tách nhận diện sự kiện khỏi nhận diện thực thể và thứ tự trạng thái.

Trong Data Engineering, khử trùng và áp dụng thay đổi bảo vệ đường dữ liệu từ nguồn đến kho dữ liệu hoặc lakehouse. Spark, các engine được dbt sử dụng, checkpoint, bộ điều phối, kiểm tra chất lượng, lineage và DataOps phải giữ cùng hợp đồng khi xử lý theo lô hoặc theo luồng. Một câu `DISTINCT`, cấu hình unique key hoặc merge thành công chưa tự chứng minh toàn bộ cơ chế đúng.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt bản gửi lại của sự kiện với phiên bản hợp lệ mới của một thực thể.
- Xây khóa có namespace cho sự kiện và đối tượng đích.
- Xử lý cùng ID khác payload, phiên bản cũ, cùng phiên bản khác trạng thái và delete.
- Áp full-state theo phiên bản mà không dùng sai cho số gia hoặc patch.
- Thiết kế ledger, trạng thái, commit và checkpoint có đường phục hồi.
- Kiểm chứng kết quả theo khóa và giá trị thay vì chỉ số dòng cuối cùng.

## 2. Hai câu hỏi cần trả lời riêng

### 2.1. Đây có phải cùng một sự kiện không?

Một event ID ổn định trong namespace có thể giúp nhận ra cùng thay đổi được giao lại. Cùng ID và cùng payload nghiệp vụ là retry thông thường theo hợp đồng; cùng ID nhưng payload khác là xung đột nếu ID phải bất biến.

Không lấy thời điểm nhận hoặc attempt ID của pipeline làm event ID mới. Những giá trị đó thay đổi qua retry dù sự kiện nguồn không đổi.

### 2.2. Sự kiện này có được đổi trạng thái hiện tại không?

Một sự kiện chưa từng thấy vẫn có thể là phiên bản cũ của đơn. Nó có thể được giữ trong sổ sự kiện nhưng không được ghi lùi bảng hiện tại.

Ngược lại, một đơn có nhiều event ID khác nhau là bình thường nếu nó có nhiều thay đổi. Khử trùng theo riêng order_id sẽ giữ thiếu lịch sử và có thể làm trạng thái đích bị cũ.

| Trường hợp | Sổ sự kiện | Bảng trạng thái hiện tại |
|---|---|---|
| Cùng event ID, cùng payload | Không tạo sự kiện nghiệp vụ mới | Không thêm hiệu ứng |
| Cùng event ID, payload khác | Xung đột theo hợp đồng bất biến | Không tự chọn một bên |
| Event mới, version mới hơn | Giữ sự kiện được chấp nhận | Áp theo semantics nguồn |
| Event mới, version cũ hơn | Có thể giữ để truy vết/lịch sử | Không ghi lùi full-state hiện tại |
| Event mới, cùng version/cùng trạng thái | Phân loại theo hợp đồng định danh | Hiệu ứng trạng thái không đổi |
| Cùng version nhưng trạng thái khác | Xung đột cần xử lý | Không chọn theo thứ tự đến |

Một nguồn có quy tắc chặt hơn, chẳng hạn một version chỉ được có một event ID, cần thêm kiểm tra tương ứng. Không suy mọi nguồn cho phép cùng một dạng tương đương.

## 3. Định nghĩa khóa và fingerprint

### 3.1. Namespace

Trong ví dụ bài, namespace là `(source_system, tenant_id, source_table)`:

```text
Event identity = namespace + event_id
Entity key     = namespace + order_id
```

Cùng O1 ở tenant khác là đối tượng khác. Cùng E1 ở hai nguồn không tự là cùng sự kiện. Namespace thực tế phải dựa vào phạm vi nguồn, không chỉ thêm vài trường cho đủ hình thức.

Nếu nguồn tái tạo stream hoặc tái sử dụng mã và reset version, cần định danh vòng đời/generation phù hợp được nguồn xác nhận. Không tự dùng giờ nhận làm generation để cho bản cũ vượt kiểm tra.

### 3.2. Fingerprint cần giữ ý nghĩa ổn định

Fingerprint có thể dựa trên các trường bất biến của sự kiện: khóa, thao tác, version và payload theo hợp đồng. Những metadata như ingested_at hoặc mã retry có thể không thuộc phần so cùng sự kiện.

Nếu dùng hash, phải định nghĩa kiểu, null, thứ tự và biểu diễn chuẩn. Hash khác do codec/JSON key order không nhất thiết nghĩa nghiệp vụ khác; hash giống cũng không tự chứng minh mọi điều nếu đầu vào fingerprint đã bỏ mất trường quan trọng.

Ví dụ bài dùng tuple giá trị chính xác để so, không cần một thuật toán hash cho dữ liệu nhỏ. Nền tảng lớn có thể dùng hash để hỗ trợ, nhưng cần giữ provenance và đánh giá khả năng va chạm theo thiết kế.

### 3.3. Khóa kỹ thuật mới không chống trùng nghiệp vụ

Một khóa tự tăng cho mỗi lần nhận làm mọi dòng duy nhất về kỹ thuật, kể cả khi cùng event được giao ba lần. Nó có ích cho log lần nhận, không thay event ID.

Có thể giữ cả raw grain lần nhận và sổ sự kiện grain sự kiện duy nhất. Hai lớp có count khác nhau hợp lệ nếu hợp đồng và quan hệ đối soát rõ.

## 4. Thứ tự phiên bản và loại payload

### 4.1. Full-state

Mỗi sự kiện mang đủ trạng thái những thuộc tính mà bảng hiện tại quản lý. Khi version lớn hơn được chấp nhận, trạng thái mới có thể thay trạng thái cũ.

Trong trường hợp này, bản cũ đến sau có thể không tác động bảng hiện tại. Nhưng nếu cần mọi lịch sử, vẫn phải lưu nó ở lớp phù hợp theo chính sách.

### 4.2. Số gia

Một sự kiện “cộng 20” cần được áp một lần, không phải chọn 20 làm giá trị trạng thái mới. Bỏ sự kiện version thấp chỉ vì đã thấy version cao có thể làm mất một số gia chưa được áp.

Cần sổ sự kiện đã áp, phạm vi thứ tự và cơ chế giao dịch/idempotency tương ứng. Không dùng nguyên thuật toán full-state cho một dòng kế toán điều chỉnh hoặc phép tăng bộ đếm.

### 4.3. Patch

Một patch chỉ sửa tên, patch khác chỉ sửa địa chỉ. Chọn riêng after của version cao nhất có thể không chứa thay đổi ở patch trước.

Cần áp chuỗi đúng hoặc chuẩn hóa thành trạng thái đầy đủ bằng cách có đủ thông tin. Trường vắng không tự là null; null có thể là yêu cầu xóa thuộc tính. `COALESCE(new, old)` có thể che yêu cầu đó nếu dùng máy móc.

### 4.4. Timestamp không mặc định đủ làm version

Cùng timestamp có thể có nhiều thao tác; commit muộn có thể mang thời gian nhỏ; thứ tự nhận có thể khác thứ tự nguồn. Cần metadata nguồn hoặc một thứ tự đủ phân giải được xác nhận.

Không so position của hai partition như một trục chung nếu nguồn không bảo đảm. Nếu không đủ thông tin để xác định mới/cũ, ghi đó là giới hạn phải xử lý, không tự chọn dòng đầu hoặc dòng cuối.

## 5. Ví dụ xuyên suốt

### 5.1. Hợp đồng fixture

Tất cả sự kiện ở namespace `srcA/T1/orders`. Bảng hiện tại bắt đầu rỗng. Version là số nguyên dương tăng theo từng đơn, không cần bắt đầu từ 1 hoặc liên tục. Insert/update trong bài mang trạng thái đầy đủ amount; delete không mang amount.

Amount là số nguyên không âm theo đơn vị giả định, không tự gán loại tiền. Nguồn cho phép trạng thái được tái lập từ full-state ngay cả khi consumer chưa thấy mọi phiên bản trước; phạm vi này không áp cho patch/số gia.

### 5.2. Chuỗi lần nhận

| Lần nhận | Event | Đơn | Version | Operation | Amount |
|---:|---|---|---:|---|---:|
| 1 | E1 | O1 | 2 | insert | 100 |
| 2 | E1 | O1 | 2 | insert | 100 |
| 3 | E2 | O1 | 4 | update | 120 |
| 4 | E3 | O1 | 3 | update | 110 |
| 5 | E4 | O2 | 1 | insert | 50 |
| 6 | E5 | O2 | 2 | delete | NULL |
| 7 | E6 | O3 | 7 | delete | NULL |
| 8 | E7 | O4 | 1 | insert | 30 |
| 9 | E5 | O2 | 2 | delete | NULL |

Có 9 lần nhận, 7 event ID duy nhất. E3 là sự kiện chưa gặp nhưng cũ hơn trạng thái O1 v4. E6 xóa O3 khi bảng đích chưa có O3.

### 5.3. Trạng thái cuối

| Đơn | Version cao nhất được giữ | Đã xóa? | Amount |
|---|---:|---|---:|
| O1 | 4 | false | 120 |
| O2 | 2 | true | NULL |
| O3 | 7 | true | NULL |
| O4 | 1 | false | 30 |

Có 4 khóa trạng thái, **2 đơn hoạt động**, tổng amount hoạt động **150**. Sổ xử lý có 7 sự kiện duy nhất, gồm E3 được phân loại cũ không ghi trạng thái. Hai lần nhận giao lại không tạo event mới.

Không cộng amount của mọi sự kiện trạng thái như tổng giá trị đơn hiện tại. O1 có nhiều phiên bản; chỉ trạng thái được chọn mới đóng góp chỉ số hiện tại.

## 6. Mô hình Python nhỏ để hiểu các nhánh

Đoạn mã dưới đây là **mô hình trong bộ nhớ, một luồng thực thi**. Nó minh họa phân loại sự kiện và chuẩn bị một trạng thái mới trước khi đổi tham chiếu. Nó không cung cấp lưu bền, đồng thời, transaction cơ sở dữ liệu hoặc phục hồi sau tiến trình mất. Những phần đó được thiết kế riêng ở các mục sau.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    namespace: tuple[str, str, str]
    event_id: str
    order_id: str
    version: int
    operation: str
    amount: int | None


class ModelConsumer:
    def __init__(self):
        self.snapshot = ({}, {})  # entity state, event ledger

    def apply(self, event):
        if len(event.namespace) != 3 or not all(event.namespace):
            raise ValueError("invalid_namespace")
        if not event.event_id or not event.order_id:
            raise ValueError("missing_identity")
        if type(event.version) is not int or event.version <= 0:
            raise ValueError("invalid_version")
        if event.operation not in {"insert", "update", "delete"}:
            raise ValueError("unknown_operation")
        deleted = event.operation == "delete"
        if deleted:
            if event.amount is not None:
                raise ValueError("delete_amount_must_be_absent_in_this_contract")
        elif type(event.amount) is not int or event.amount < 0:
            raise ValueError("invalid_amount")

        state, ledger = self.snapshot
        event_key = (*event.namespace, event.event_id)
        entity_key = (*event.namespace, event.order_id)
        fingerprint = (
            event.order_id, event.version, event.operation, event.amount
        )
        if event_key in ledger:
            old_fingerprint, _ = ledger[event_key]
            if old_fingerprint != fingerprint:
                raise ValueError("same_event_id_different_payload")
            return "duplicate_event"

        proposed = (event.version, deleted, event.amount)
        current = state.get(entity_key)
        next_state = dict(state)
        if current is not None and event.version < current[0]:
            action = "ignored_stale_for_current_state"
        elif current is not None and event.version == current[0]:
            if proposed != current:
                raise ValueError("same_entity_version_different_state")
            action = "equivalent_version"
        else:
            next_state[entity_key] = proposed
            action = "applied_new_version"

        next_ledger = dict(ledger)
        next_ledger[event_key] = (fingerprint, action)
        # One reference change in this single-threaded in-memory model only.
        self.snapshot = (next_state, next_ledger)
        return action

    def report(self):
        state, ledger = self.snapshot
        active = [value for value in state.values() if not value[1]]
        return {
            "unique_events": len(ledger),
            "state_keys": len(state),
            "active_orders": len(active),
            "active_amount": sum(value[2] for value in active),
        }


ns = ("srcA", "T1", "orders")
events = [
    Event(ns, "E1", "O1", 2, "insert", 100),
    Event(ns, "E1", "O1", 2, "insert", 100),
    Event(ns, "E2", "O1", 4, "update", 120),
    Event(ns, "E3", "O1", 3, "update", 110),
    Event(ns, "E4", "O2", 1, "insert", 50),
    Event(ns, "E5", "O2", 2, "delete", None),
    Event(ns, "E6", "O3", 7, "delete", None),
    Event(ns, "E7", "O4", 1, "insert", 30),
    Event(ns, "E5", "O2", 2, "delete", None),
]
consumer = ModelConsumer()
for event in events:
    print(event.event_id, consumer.apply(event))

expected = {
    "unique_events": 7, "state_keys": 4,
    "active_orders": 2, "active_amount": 150
}
assert consumer.report() == expected

# Replay the same events: preserve the business result.
for event in events:
    consumer.apply(event)
assert consumer.report() == expected

# Conflicting payload for an already-known event must not mutate the state.
before = consumer.snapshot
try:
    consumer.apply(Event(ns, "E2", "O1", 4, "update", 130))
except ValueError as error:
    assert str(error) == "same_event_id_different_payload"
else:
    raise AssertionError("expected_event_conflict")
assert consumer.snapshot == before

# A new event ID does not make a contradictory same-version state valid.
try:
    consumer.apply(Event(ns, "E8", "O1", 4, "update", 130))
except ValueError as error:
    assert str(error) == "same_entity_version_different_state"
else:
    raise AssertionError("expected_version_conflict")
assert consumer.snapshot == before
print(consumer.report())
```

Mã dùng cú pháp kiểu hiện đại của Python; khi thực hành cần môi trường hỗ trợ. Nó là vật liệu học tập để chạy và đối chiếu, không phải kết quả thực thi đã được đo trong bài.

### 6.1. Vì sao E3 vẫn vào ledger?

E3 là một sự kiện khác đã được nhận diện và kiểm tra, nhưng không tác động bảng hiện tại vì version thấp hơn. Ghi hành động của nó giúp phân biệt “đã xét và bỏ ghi lùi” với “chưa xử lý”. Nếu replay E3, consumer không phải xem nó như một sự kiện hoàn toàn mới.

Điều này không có nghĩa đã giữ đầy đủ payload lịch sử trong mọi lớp sản xuất. Ledger có thể chỉ giữ fingerprint/tham chiếu và trạng thái; sổ sự kiện hoặc raw cần hợp đồng riêng nếu muốn tái tính lịch sử.

### 6.2. Vì sao không ghi ledger cho xung đột như sự kiện đã áp?

Một xung đột chưa được chấp nhận không được tự mang status đã áp chỉ để lần sau bỏ qua. Có thể có bảng cách ly riêng với lý do và số lần nhận, nhưng phải phân biệt với ledger hiệu ứng đã commit.

Bản thân lỗi không cần làm thay đổi trạng thái hợp lệ trong mô hình. Hệ sản xuất cần quy định chặn phạm vi nào, có cho những khóa độc lập tiếp tục không và ai xử lý.

## 7. Thuật toán sản xuất cần một ranh giới commit

Một giao thức khái niệm cho từng sự kiện hoặc đơn vị transaction phù hợp:

```text
Đọc/nhận quyền theo cơ chế đồng thời của đích.
BEGIN phạm vi giao dịch được hỗ trợ

Tra event identity.
Nếu đã có:
    so fingerprint và trạng thái;
    trả bằng chứng đã xử lý hoặc báo xung đột.
Nếu chưa có:
    đọc/khóa hoặc kiểm tra version hiện tại theo cơ chế phù hợp;
    xác định mới, cũ, tương đương hay xung đột;
    áp trạng thái hoặc giữ nguyên theo chính sách;
    ghi ledger cùng kết quả xử lý;
    ghi tiến độ nếu nó thuộc cùng phạm vi giao dịch.

COMMIT
```

Đây không phải một script chung cho mọi engine. Cần biết transaction, ràng buộc, khóa hoặc optimistic commit nào thực sự được hỗ trợ.

### 7.1. Check-then-insert có race

Hai worker cùng query “event chưa có”, rồi cùng áp. Một phép kiểm tra không đồng bộ không tạo duy nhất. Cần cơ chế ở ranh giới ghi hoặc điều phối có hiệu lực, cùng xử lý xung đột/retry.

Một khóa duy nhất chặn dòng ledger thứ hai chỉ bảo vệ cả hiệu ứng nếu những thay đổi dữ liệu liên quan có cùng quan hệ giao dịch/khôi phục. Nếu hiệu ứng đã được commit riêng trước khi ledger insert lỗi, dữ liệu vẫn có thể đã áp hai lần.

### 7.2. Dữ liệu và ledger ở các hệ khác nhau

Có thể dùng đầu vào bền, định danh thao tác/commit, giao thức bảng có tra trạng thái và retry idempotent. Phải thiết kế đường xử lý khi client không biết commit đã thành công hay chưa.

Không ghi ledger “done” trước dữ liệu trong một thao tác riêng rồi coi retry có thể bỏ qua. Ngược lại, dữ liệu commit nhưng ACK mất cần được nhận diện để không áp lại.

### 7.3. Nhiều sự kiện trong một transaction nguồn

Khử trùng từng event không tự bảo toàn nguyên tử nhiều khóa. Nếu sản phẩm cần transaction nguồn được công bố cùng nhau, phải gom đủ phần, giữ thứ tự liên quan và commit trong phạm vi hỗ trợ hoặc qua generation đầu ra phù hợp.

Ledger có thể ở grain event, transaction hoặc cả hai; grain phải đáp ứng hiệu ứng thực sự cần bảo vệ. Không chọn mỗi event một commit rồi tuyên bố mọi transaction nguồn đã được giữ nguyên.

## 8. Delete, tombstone và tái sử dụng mã

O2 v2 và O3 v7 giữ trạng thái đã xóa, không giữ amount hoạt động. Điều này giúp O2 v1 hoặc O3 v6 đến muộn không được coi như khóa chưa tồn tại để insert lại.

Tombstone của bảng trạng thái khác marker key/value null trong một log compact. Marker transport cần nhánh diễn giải theo giao thức, không tự tạo một delete nghiệp vụ mới hoặc cấp version mới.

### 8.1. Dọn trạng thái chống trùng có hậu quả

Nếu bỏ event ledger sau một khoảng, cùng event có thể xuất hiện lại từ raw/retry. Full-state version guard có thể tiếp tục ngăn một số hiệu ứng trạng thái, nhưng sổ sự kiện, số đếm hoặc tác động ngoài có thể bị lặp nếu không còn cơ chế khác.

Nếu bỏ cả tombstone/version cao nhất, bản cũ có thể làm sống lại đối tượng. Retention phải dựa trên khả năng phát lại và giao thức, không chọn một thời hạn chung theo cảm giác.

### 8.2. Mã được cấp lại

Nếu nguồn tạo một đơn mới dùng lại O2 và version bắt đầu lại từ 1, mô hình hiện tại không đủ để phân biệt đời mới với dữ liệu O2 cũ. Cần lifecycle/generation hoặc khóa bất biến khác từ nguồn.

Không xóa dấu version chỉ để sự kiện mới đi qua mà chưa có bằng chứng đó là một đối tượng mới. Cũng không bỏ mãi mọi sự kiện cùng khóa nếu nguồn có chính sách tái tạo hợp lệ cần được mô hình hóa.

## 9. Khử trùng theo cửa sổ trong xử lý luồng

Một engine có thể giữ state chống trùng trong cửa sổ hoặc theo watermark/retention để giới hạn tài nguyên. Nó chỉ chống trùng trong những điều kiện và khoảng nhớ được thiết kế.

Một bản phát lại rất cũ ngoài state còn giữ có thể không được nhận diện. Watermark không tự là một bảo đảm mọi sự kiện cùng ID sẽ không bao giờ quay lại. Phải xem semantics engine, cột thời gian và chính sách dữ liệu trễ.

Có thể cần một lớp ledger bền hoặc đối soát/merge ở đích theo khóa nếu yêu cầu mạnh hơn cửa sổ streaming. Điều đó có chi phí tra cứu, lưu giữ và vận hành cần đo.

Một trạng thái rất lớn cũng cần checkpoint/phục hồi phù hợp. Tệp checkpoint còn tồn tại chưa tự chứng minh ledger, source cursor và target commit cùng mốc; phải thử lỗi và đối chiếu dữ liệu.

## 10. Chuẩn bị batch để merge theo khóa

### 10.1. Hai tầng xử lý

1. Kiểm tra event identity/payload và loại bản giao lại theo hợp đồng.
2. Xác định thay đổi ứng viên theo entity key, version và loại payload trước khi merge.

Nếu một batch có nhiều version full-state cho cùng khóa và bảng đích chỉ cần hiện tại, có thể chọn version cao nhất sau khi phát hiện các xung đột. Sổ sự kiện vẫn có thể giữ mọi version cần thiết.

Nguồn merge nhiều dòng cùng khớp một đích có thể bị từ chối hoặc có hành vi giới hạn tùy engine. Không dựa vào thứ tự vật lý để hy vọng version mới được áp cuối cùng.

### 10.2. Khóa nhận diện khác điều kiện cập nhật

Điều kiện join/ON nên nhận diện đúng entity key. Điều kiện version mới hơn thuộc quyết định có được update trạng thái hay không.

Nếu đặt version mới hơn vào chính điều kiện “có cùng khóa”, một bản cũ có thể rơi sang nhánh not matched và bị insert nếu không có ràng buộc/chính sách khác chặn. Cần kiểm chứng câu lệnh thực tế trên engine.

### 10.3. Tránh dùng DISTINCT để che lỗi

`DISTINCT *` giữ nhiều bản cùng event nếu metadata nhận khác nhau. `DISTINCT order_id` lại bỏ các cập nhật hợp lệ. `SUM(DISTINCT amount)` bỏ các đơn khác nhau có cùng amount.

Chọn quy tắc khử trùng từ grain, khóa và semantics, không chọn từ việc muốn số dòng nhỏ hơn. Nếu không đủ thông tin, cần nêu xung đột/giới hạn thay vì tự chọn một dòng ngẫu nhiên.

## 11. Kiểm tra đầu cuối

| Nhóm | Kiểm tra có ý nghĩa |
|---|---|
| Namespace/khóa | Không thiếu thành phần, không gộp hai tenant/nguồn |
| Event identity | Cùng ID cùng payload là giao lại; khác payload bị phát hiện |
| Version | Bản cũ không ghi lùi; cùng version khác state không được chọn tùy ý |
| Semantics | Full-state, số gia và patch đi đúng đường xử lý |
| Delete | Delete trước insert và replay bản cũ sau delete không tái sinh sai |
| Grain | Sổ sự kiện duy nhất theo event, trạng thái duy nhất theo entity |
| Đồng thời | Hai worker cùng event không tạo hai hiệu ứng |
| Phục hồi | Lỗi sau commit trước ACK giữ kết quả nghiệp vụ |
| Retention | Bản phát lại ngoài cửa sổ được xử lý trong giới hạn đã công bố |
| Downstream | Update/xóa kỳ cũ làm mới các đầu ra liên quan |

So theo khóa và giá trị. Tổng 150 cuối cùng có thể được tạo bởi hai amount sai bù nhau; chỉ nhìn tổng không đủ.

Các test cần có kết quả kỳ vọng độc lập từ dữ kiện, không chỉ viết lại cùng thuật toán dưới một tên khác. Mô hình bộ nhớ giúp học nhánh logic nhưng không thay phép thử transaction, mất tiến trình và nhiều writer ở đích thật.

## 12. Quan sát, truy vết và trách nhiệm

Nên phân biệt số lần nhận, số event duy nhất, số event giao lại, event cũ không áp hiện tại, version tương đương, xung đột, số khóa trạng thái và số đối tượng hoạt động. Các số này khác nhau có thể đúng nếu giải thích được.

Ledger/provenance có thể giữ namespace, event/version, fingerprint theo hợp đồng, thao tác, quyết định xử lý, phiên bản mã và target commit. Không đưa toàn payload nhạy cảm vào log phổ thông chỉ để có thể tra cứu; dùng tham chiếu và nơi lưu được bảo vệ phù hợp.

Một tỷ lệ giao lại tăng có thể là phục hồi hoạt động đúng sau sự cố, hoặc một lỗi mới. Xem nguồn, khoảng thời gian và tiến độ thay vì coi mọi duplicate là cùng mức nghiêm trọng.

Xung đột chưa được xử lý cần chủ sở hữu và hành vi công bố rõ. Không để dòng ở vùng cách ly vô hạn rồi báo toàn nguồn đã đồng bộ đầy đủ.

## 13. Spark, dbt và DataOps

Spark có thể chuẩn bị event, join state hoặc merge qua giao thức bảng phù hợp. Một thao tác drop duplicates theo khóa thiếu version có thể bỏ dữ liệu hợp lệ; thứ tự chọn phải đủ và mọi xung đột phải có đường xử lý.

Mô hình dbt tăng dần cần grain, khóa và chiến lược ghi phù hợp engine. Khai báo tên unique key không tự đồng nghĩa đích cưỡng chế khóa. Cần kiểm tra đầu ra và thử retry/đồng thời theo những bảo đảm thật.

Các bảng tổng hợp downstream phải xử lý update/delete và phạm vi cũ. Chỉ append ngày hôm nay không tự sửa kết quả sau thay đổi của tháng trước. Lineage cho biết phụ thuộc; metadata khóa/ngày/phiên bản giúp tìm phạm vi tác động.

Bộ điều phối giữ ý định batch/capture ổn định qua retry. DataOps phiên bản hóa schema, quy tắc fingerprint, thứ tự, ledger, retention và runbook. Khi thay cách tạo event ID hoặc namespace, cần kế hoạch chuyển đổi; nếu không, cùng dữ liệu cũ có thể được nhận thành hàng loạt event mới.

## 14. Bài tập thực hành

### 14.1. Đề bài

Dùng chín lần nhận E1–E7 ở phần 5. Các biến thể sau độc lập, không cộng dồn:

- V1: replay nguyên chín lần nhận sau khi xử lý xong.
- V2: E2 tới lại với amount 130 thay 120.
- V3: event ID E8 mới nhưng O1 version 4 amount 130.
- V4: một event thuộc `srcB/T1/orders`, order O1 version 1 amount 80.
- V5: O3 version 6 amount 40 tới sau delete version 7.

Hãy:

1. Tính số lần nhận, event duy nhất, khóa trạng thái, đối tượng hoạt động và tổng amount của fixture chính.
2. Giải thích sự khác biệt giữa E1 gửi lại và E3 version cũ.
3. Nêu hành vi đúng cho từng biến thể.
4. Vì sao không dùng riêng order_id làm khóa chống trùng?
5. Nêu một trường hợp thuật toán max version full-state không phù hợp với số gia hoặc patch.
6. Chỉ ra điểm lỗi khi ledger và dữ liệu commit riêng, cùng hướng bảo vệ cần thiết.
7. Nêu ít nhất bốn phép thử ở đích thật vượt ngoài khả năng mô hình bộ nhớ.

### 14.2. Phần tự đối chiếu

**Câu 1:** Có 9 lần nhận, 7 event duy nhất, 4 khóa trạng thái, 2 đơn hoạt động, tổng 150. O1 v4 amount 120, O4 v1 amount 30 hoạt động; O2/O3 đã xóa. Hai bản giao lại không tạo event mới.

**Câu 2:** E1 đã có ID/payload trong ledger, nên là giao lại. E3 là event khác đã kiểm tra nhưng version 3 thấp hơn O1 v4; có thể ghi provenance/ledger cho quyết định không áp hiện tại. Hai lý do không giống nhau dù đều không đổi amount hiện tại.

**V1:** Giữ toàn bộ số liệu nghiệp vụ. Log attempt có thể tăng riêng.

**V2:** Cùng event ID nhưng payload khác, báo xung đột, không ghi đè hoặc im lặng bỏ qua.

**V3:** ID mới không hợp thức hóa cùng entity version với trạng thái khác. Báo xung đột phiên bản, giữ trạng thái hợp lệ theo chính sách.

**V4:** Namespace khác nên O1 của srcB là một đối tượng khác theo fixture. Nếu xử lý riêng biến thể này trên trạng thái chính, thêm một khóa hoạt động amount 80; tổng trở thành 230. Không gộp nó với srcA chỉ vì cùng mã O1. Liên kết thực thể giữa nguồn là bài toán khác cần bằng chứng.

**V5:** Không làm O3 sống lại vì 6 < 7; giữ dấu xóa/phiên bản. Raw hoặc ledger có thể ghi rằng đã xét bản cũ.

**Câu 4:** Một đơn có nhiều sự kiện và version hợp lệ; chống trùng riêng order_id sẽ mất cập nhật/lịch sử. Nó còn có thể trùng giữa namespace. Event identity và entity key có mục tiêu riêng.

**Câu 5:** Số gia +20 rồi +30 cần đủ đóng góp một lần mỗi sự kiện; chỉ giữ +30 sẽ mất +20. Patch tên rồi patch địa chỉ có thể cần cả hai để tạo trạng thái; after cuối không tự đầy đủ.

**Câu 6:** Ledger done trước dữ liệu có thể làm retry bỏ một hiệu ứng chưa có. Dữ liệu commit trước ledger có thể làm replay áp thêm. Dùng cùng transaction khi khả thi hoặc giao thức commit/tra trạng thái/idempotency có thể phục hồi theo kiến trúc, kèm kiểm chứng đồng thời.

**Câu 7:** Hai worker cùng event; lỗi sau dữ liệu commit trước ACK; khởi động lại với checkpoint/ledger; delete rồi replay sau retention; transaction nhiều khóa; thay schema/fingerprint; consumer out-of-order; kiểm tra ràng buộc thật được cưỡng chế. Mỗi phép thử cần trạng thái kỳ vọng theo khóa và giá trị.

## 15. Câu hỏi tự kiểm tra

- Event ledger và bảng trạng thái có thể có số dòng khác nhau hợp lệ như thế nào?
- Cùng version/cùng state nhưng event ID khác có cần kiểm tra bổ sung gì theo hợp đồng nguồn của bạn?
- Vì sao fingerprint không nên vô tình chứa metadata thay đổi qua retry?
- Khi cửa sổ chống trùng hết hạn, những bảo đảm nào còn hoặc mất?
- Một merge đúng trạng thái cuối đã bảo đảm mọi transaction và tác động ngoài nguyên tử chưa?
- Những thay đổi cấu hình nào có thể khiến cả lịch sử bị coi là event mới dù dữ liệu nghiệp vụ không đổi?

Khử trùng đúng cần biết cùng một sự kiện là gì, còn áp thay đổi đúng cần biết đối tượng và phiên bản nào được phép thắng. Khi hai lớp định danh đó được giữ cùng semantics payload, dấu xóa và giao thức commit, consumer có thể nhận dữ liệu nhiều lần mà vẫn duy trì trạng thái nghiệp vụ được kiểm chứng và truy vết rõ ràng.