# Kiểm tra khả năng replay, phục hồi và không mất dữ liệu

Pipeline đã chạy lại thành công sau một lần dừng chưa chắc đã phục hồi đầy đủ. Nó có thể bỏ qua một khoảng nguồn do checkpoint tiến quá sớm, chỉ xây lại được bảng hiện hành nhưng mất bản ghi bị từ chối, hoặc hoàn tất với tổng số dòng đúng trong khi thiếu một khóa và thừa một khóa khác.

Để kiểm tra khả năng replay, cần nhiều hơn việc bấm chạy lại. Bạn phải xác định dữ liệu nào có thể đọc lại, điểm bắt đầu và kết thúc ở từng phân vùng, trạng thái nào đã được lưu bền vững và bằng chứng nào cho thấy mọi bản ghi trong phạm vi đều có kết quả xử lý rõ ràng.

Bài học này xây dựng một tình huống nguồn có hai phân vùng, offset không liên tiếp, sự kiện gửi lại và dữ liệu không hợp lệ. Từ đó, bạn sẽ thiết kế kiểm thử lỗi, khởi động lại, phát lại có chủ đích và đối soát để kết luận đúng phạm vi “không mất dữ liệu”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt replay, retry, phục hồi tiến trình và xây lại dữ liệu từ lịch sử.
- Ghim phạm vi phát lại bằng manifest hoặc ranh giới nguồn có thể kiểm chứng.
- Tách vị trí đã đọc, vị trí đã lưu bền vững và vị trí đã hoàn tất biến đổi.
- Thiết kế đối soát theo danh tính bản ghi, không chỉ tổng số dòng hoặc offset lớn nhất.
- Kiểm tra dữ liệu hợp lệ, bản trùng và bản cách ly mà không nhầm cách ly với mất dữ liệu.
- Chèn lỗi trước và sau commit, tạo lại tiến trình từ trạng thái bền vững và so với baseline.
- Nhận ra giới hạn của checkpoint, retention, time travel và nguồn đã compact.
- Viết kết luận phục hồi có bằng chứng và nêu đúng các phần còn chưa được chứng minh.

## 1. Replay là đọc lại lịch sử có danh tính

**Replay** là phát lại một phạm vi dữ liệu đã tồn tại để tái xử lý. Nó có thể được dùng để khôi phục sau lỗi, sửa một phép biến đổi, xây lại bảng hoặc kiểm chứng kết quả.

Không phải mọi lần chạy lại đều là cùng một loại thao tác.

| Hoạt động | Ý nghĩa |
|---|---|
| Retry | Thử lại một thao tác chưa được phía gọi xác nhận thành công |
| Resume | Tiếp tục từ trạng thái tiến độ đã lưu |
| Replay | Đọc lại một phạm vi lịch sử đã xác định |
| Rebuild | Tạo lại trạng thái đích từ lịch sử hoặc snapshot nền và phần thay đổi |
| Restore | Đưa trạng thái lưu trữ về một bản sao hoặc phiên bản trước |
| Recompute | Tính lại dữ liệu, có thể bằng logic hoặc tham chiếu mới |

Restore một bảng về phiên bản cũ không tự đọc lại các sự kiện sau phiên bản đó. Resume từ checkpoint cũng không tự lấp được dữ liệu mà nguồn đã xóa. Recompute bằng logic mới có thể cho kết quả khác đúng chủ đích, nên không thể luôn yêu cầu giống bit với kết quả trước.

### 1.1. Bốn câu hỏi trước một phép kiểm thử replay

1. **Phát lại cái gì?** Một tập file, một snapshot, một khoảng offset hay danh sách sự kiện?
2. **Phát lại từ đâu đến đâu?** Ranh giới của từng phân vùng và quy ước bao gồm/không bao gồm là gì?
3. **Phát lại vào trạng thái nào?** Đích rỗng, đích hiện hành, bản sao khôi phục hay vùng ứng viên?
4. **Thế nào là hoàn tất đúng?** Mọi bản ghi nguồn có bằng chứng, bảng nghiệp vụ đúng hay cả tác động bên ngoài cũng đúng?

Nếu không có câu trả lời, một job màu xanh chỉ chứng minh nó đã kết thúc theo cách công cụ nhận biết.

### 1.2. Khả năng đọc lại phụ thuộc nguồn còn dữ liệu

Một nguồn cho phép seek hoặc đọc theo phiên bản không đồng nghĩa mọi lịch sử luôn còn tồn tại.

Khả năng replay phụ thuộc:

- Chính sách lưu dữ liệu và metadata.
- Việc nén gộp hoặc loại bỏ bản cũ.
- Dữ liệu nguồn có bị ghi đè tại cùng đường dẫn không.
- Manifest, checksum, schema và quyền đọc còn đầy đủ không.
- Dữ liệu tham chiếu của thời điểm cần tái hiện có được giữ không.
- Trạng thái cần cho phép biến đổi có thể khôi phục hoặc tính lại không.

Một bài kiểm thử phục hồi nên chủ động có ca “nguồn không còn đủ”. Hành vi đúng có thể là dừng và báo thiếu bằng chứng, thay vì tự chuyển tới đầu hiện còn giữ và kết luận đã khôi phục.

## 2. Định nghĩa “không mất dữ liệu” bằng bằng chứng

“Không mất” phải có phạm vi. Bài này tách ít nhất ba mức:

| Mức | Điều được chứng minh |
|---|---|
| Bảo toàn đầu vào | Mọi bản ghi nguồn trong phạm vi có bản lưu thô đáng tin cậy |
| Hoàn tất phân loại | Mọi bản lưu thô có trạng thái xử lý, kể cả trùng hoặc cách ly |
| Đúng đầu ra nghiệp vụ | Những sự kiện hợp lệ tạo đúng dữ liệu, không thiếu hoặc nhân tác động |

Nếu nguồn có một dòng sai cú pháp được giữ ở vùng cách ly, dòng đó không nhất thiết đã bị mất. Nhưng nếu người dùng cần một giao dịch hợp lệ mà dòng đó chưa được sửa, yêu cầu nghiệp vụ vẫn chưa hoàn tất.

Do đó, tránh đánh đồng các trạng thái:

- Đã nhận và lưu.
- Đã kiểm tra.
- Đã cách ly với lý do và khả năng xử lý lại.
- Đã đưa vào dữ liệu nghiệp vụ.
- Đã công bố cho người dùng.
- Đã tạo tác động bên ngoài.

### 2.1. Đối soát theo hai loại danh tính

Một sự kiện nghiệp vụ có thể được chuyển tới nhiều lần. Cần phân biệt:

| Danh tính | Ví dụ | Câu hỏi |
|---|---|---|
| Lần xuất hiện ở nguồn | nguồn/partition/offset hoặc file/version/dòng | Mọi bản ghi được chuyển tới có được ghi nhận không? |
| Sự kiện nghiệp vụ | event_id ổn định | Có tạo đúng một tác động cho cùng sự kiện không? |

Nếu dùng event_id để đếm mức đầy đủ của nguồn, bạn có thể bỏ qua một lần chuyển tới mà không biết. Nếu dùng offset làm khóa nghiệp vụ, bản gửi lại tại offset khác có thể tạo thêm tác động.

Bài kiểm thử tốt giữ liên kết giữa hai loại danh tính: bản nguồn nào đóng góp cho sự kiện nào, và bản nào được đánh dấu trùng của bản nào.

### 2.2. Count đúng chưa đủ

Giả sử kỳ vọng các khóa A, B, C nhưng thực tế có A, B, D. Cùng ba dòng không chứng minh C đã được bảo toàn.

Tương tự:

- Tổng tiền có thể đúng do các lỗi bù trừ.
- Offset lớn nhất có thể đúng dù mất một bản ghi ở giữa.
- Lag bằng 0 có thể xảy ra vì checkpoint đã nhảy qua dữ liệu chưa được lưu.
- Bảng hiện hành có thể đúng nhưng lịch sử hoặc dữ liệu cách ly bị thiếu.
- Sổ “đã xử lý” có thể đầy đủ nhưng trỏ sai phiên bản đầu vào.

Với fixture nhỏ, hãy đối chiếu trực tiếp tập khóa, payload, số lần xuất hiện và trạng thái. Với dữ liệu lớn, có thể dùng phân vùng, tổng kiểm tra và checksum để thu hẹp, nhưng vẫn cần quy trình truy tìm sai khác theo danh tính.

### 2.3. Không lấy offset làm số lượng bản ghi

Trong Kafka, offset xác định vị trí trong từng partition. Vị trí consumer và vị trí đã commit là hai khái niệm khác nhau; offset cũng không được bảo đảm liên tiếp, chẳng hạn khi dữ liệu đã compact hoặc có transaction. [KafkaConsumer: offsets and position](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Vì vậy, `end_offset - start_offset` không tự là số bản ghi mà ứng dụng phải nhận trong mọi tình huống. Bạn cần bằng chứng phù hợp với nguồn, isolation và phạm vi đang kiểm tra.

Một manifest fixture có thể liệt kê rõ từng bản ghi mong đợi. Trong hệ thống lớn, bằng chứng nguồn có thể là manifest file, snapshot đã chụp, bản xuất kiểm chứng hoặc cơ chế kiểm kê có hợp đồng tương đương. Không khẳng định mọi nguồn đều có sẵn danh sách đầy đủ như fixture.

## 3. Các mốc tiến độ phải được tách riêng

Một pipeline có thể có nhiều con trỏ:

| Mốc | Ý nghĩa |
|---|---|
| Fetched | Đã được đọc vào tiến trình hoặc bộ đệm |
| Raw durable | Đã lưu thô bền vững với danh tính nguồn |
| Classified | Đã có trạng thái nhận/trùng/cách ly |
| Derived committed | Đã tạo đúng dữ liệu dẫn xuất |
| Published | Đã công bố phiên bản hoàn chỉnh |
| External effect acknowledged | Tác động ngoài đã được xác nhận theo giao thức |

Đẩy con trỏ nguồn sau fetched nhưng trước raw durable có thể tạo khoảng mất: sau crash, nguồn bắt đầu từ điểm mới trong khi các dòng chỉ ở RAM đã biến mất.

Đẩy con trỏ sau raw durable nhưng trước biến đổi có thể an toàn cho bảo toàn đầu vào **nếu** bản thô đủ để tiếp tục biến đổi và có cơ chế phát hiện phần chưa hoàn tất. Nó không chứng minh bảng dẫn xuất đã đầy đủ ngay lúc đó.

### 3.1. Định nghĩa checkpoint của bài

Trong mô hình học tập, checkpoint là bản đồ:

```text
partition -> vị trí bắt đầu đọc tiếp
```

Checkpoint chỉ tiến sau khi mọi bản ghi đã xác định của phần nguồn tương ứng có bản thô. Dữ liệu dẫn xuất có tiến độ riêng, không được suy ra từ checkpoint thu thập.

Đây là checkpoint của ứng dụng giả lập, không phải cấu trúc nội bộ checkpoint Spark hoặc một lệnh commit Kafka thực tế.

### 3.2. Ranh giới theo phân vùng là một vector

Nguồn có hai phân vùng. Không có một offset duy nhất mô tả tiến độ chung:

```text
partition 0: [100, 109)
partition 1: [20, 30)
```

Dấu ngoặc vuông bên trái là bao gồm; ngoặc tròn bên phải là không bao gồm. Số 109 và 30 là ranh giới cắt của fixture. Chúng không biểu thị số dòng.

Nếu partition 0 hoàn tất nhưng partition 1 chưa xong, toàn phạm vi chưa hoàn tất. Lấy giá trị lớn nhất trong hai checkpoint không có ý nghĩa để kết luận cả nguồn đã được xử lý.

### 3.3. Đóng phạm vi trước khi đánh giá hoàn tất

Khi nguồn tiếp tục có dữ liệu mới, cần một mốc cắt đã xác định cho mỗi phân vùng hoặc một manifest bất biến. Dữ liệu sau mốc cắt thuộc phạm vi khác.

Nếu vừa đếm nguồn vừa để nó tăng, đầu vào của phép đối soát có thể di chuyển liên tục. Không biết phạm vi đang so thì không thể giải thích thiếu/thừa.

Với event time, dữ liệu đến muộn có thể có thời điểm nghiệp vụ trước mốc cắt nhưng offset sau mốc cắt. Cần phân biệt phạm vi theo vị trí thu thập với phạm vi theo thời gian nghiệp vụ. Bài này ghim theo danh tính nguồn và chưa áp dụng watermark.


## 4. Fixture tự chứa: tám bản nguồn trên hai phân vùng

**Toàn bộ dữ liệu, giới hạn và mốc thời gian dưới đây là giả lập để học. Không có dữ liệu sản xuất, thông tin cá nhân hay cam kết phục hồi của một dịch vụ thực tế.**

Nguồn được định danh là `training-source-generation-1`. Danh tính nguồn bao gồm cả generation để tránh nhầm offset cũ với một nguồn đã được tạo lại.

### 4.1. Manifest đã ghim

| Partition | Offset | event_id | order_id | amount_minor | Ý nghĩa |
|---:|---:|---|---|---:|---|
| 0 | 100 | E01 | O01 | 100 | Hợp lệ |
| 0 | 102 | E02 | O02 | 200 | Hợp lệ |
| 0 | 105 | E02 | O02 | 200 | Cùng sự kiện được chuyển tới lần nữa |
| 0 | 108 | E03 | O03 | 300 | Hợp lệ |
| 1 | 20 | E04 | O04 | 400 | Hợp lệ |
| 1 | 21 | E05 | O05 | -1 | Số tiền không hợp lệ |
| 1 | 25 | E06 | O06 | 0 | Số tiền 0 hợp lệ |
| 1 | 29 | E07 | O07 | 700 | Hợp lệ |

Đơn vị số tiền là **đơn vị nhỏ giả lập**, kiểu số nguyên. Không có chuyển đổi tiền tệ. Số âm bị cách ly; số 0 hợp lệ. Mã đơn chỉ để minh họa, không có cập nhật revision hoặc dấu xóa trong fixture này.

Các offset 101, 103 hoặc 22 không có bản ghi trong manifest. Chúng không phải bản ghi bị pipeline làm mất. Ngược lại, nếu bản tại offset 102 không được lưu thì đó là thiếu một bản ghi được kỳ vọng rõ ràng.

### 4.2. Quy tắc của tầng thu thập

1. Danh tính một bản nguồn là `(source_generation, partition, offset)`.
2. Bản thô lưu toàn bộ payload dùng trong fixture.
3. Gặp lại cùng danh tính và cùng payload không tạo thêm bản thô.
4. Cùng danh tính nhưng payload khác là xung đột, không âm thầm ghi đè.
5. Checkpoint chỉ tiến sau khi các bản của đoạn đã đọc được lưu.
6. Nếu phần nguồn cần đọc không còn trong nguồn mà cũng chưa có bản thô, dừng và báo thiếu.
7. Không tự nhảy tới dữ liệu mới nhất để tiếp tục rồi gọi đó là phục hồi đầy đủ.

Trong mô hình, bản thô và con trỏ của đoạn được commit cùng nhau. Đây là một giả định để học và kiểm thử. Một hệ thống lưu chúng ở các dịch vụ khác nhau phải có cơ chế và ca khôi phục riêng.

### 4.3. Quy tắc của tầng biến đổi

Các bản thô được xét theo thứ tự ổn định partition rồi offset:

- Lần đầu thấy event_id, kiểm tra payload.
- Số tiền phải là số nguyên không âm; boolean không được coi là số tiền.
- Event_id đã biết với cùng payload là DUPLICATE.
- Event_id với payload khác là xung đột, dừng lần xây dữ liệu ứng viên.
- Sự kiện hợp lệ đầu tiên được ACCEPTED và tạo một dòng facts theo event_id.
- Sự kiện không hợp lệ được REJECTED, có lý do và liên kết về bản thô.
- Mỗi danh tính nguồn có đúng một trạng thái.
- Việc phát lại cùng dữ liệu không làm facts tăng thêm dòng.

Bài này không có hai event_id hợp lệ khác nhau đại diện cho cùng giao dịch. Nếu nguồn cho phép điều đó, cần thêm khóa nghiệp vụ và chính sách xử lý; không suy ra event_id tự giải quyết mọi bản trùng nghiệp vụ.

### 4.4. Oracle độc lập

Sau khi hoàn tất phạm vi:

| Đại lượng | Giá trị kỳ vọng |
|---|---:|
| Bản nguồn trong manifest | 8 |
| Bản thô theo danh tính nguồn | 8 |
| ACCEPTED | 6 |
| DUPLICATE | 1 |
| REJECTED | 1 |
| Facts theo event_id hợp lệ | 6 |
| Event_id phân biệt, kể cả E05 bị từ chối | 7 |
| Tổng tiền facts | 1700 |

Tổng tiền là `100 + 200 + 300 + 400 + 0 + 700 = 1700`. Bản E02 tại offset 105 không cộng thêm 200. E05 không đóng góp số tiền âm vào facts.

Facts kỳ vọng:

```text
E01 -> O01, 100
E02 -> O02, 200
E03 -> O03, 300
E04 -> O04, 400
E06 -> O06, 0
E07 -> O07, 700
```

Phân loại kỳ vọng:

```text
(0, 100) ACCEPTED
(0, 102) ACCEPTED
(0, 105) DUPLICATE, tham chiếu (0, 102)
(0, 108) ACCEPTED
(1, 20)  ACCEPTED
(1, 21)  REJECTED, reason=INVALID_AMOUNT
(1, 25)  ACCEPTED
(1, 29)  ACCEPTED
```

Checkpoint cuối:

```text
partition 0 -> 109
partition 1 -> 30
```

Hai phương trình dùng cùng đơn vị:

```text
8 lần xuất hiện ở nguồn
  = 6 ACCEPTED + 1 DUPLICATE + 1 REJECTED

6 dòng facts
  = 6 sự kiện hợp lệ phân biệt
```

Không viết `8 = 6 facts + 1 rejected` rồi bỏ qua bản trùng. Bản trùng không tạo facts nhưng vẫn cần bằng chứng đã nhận.

## 5. Mô hình Python: lưu thô trước, xây dẫn xuất sau

Các khối mã tiếp theo có thể ghép theo thứ tự trong một file học tập. Chúng dùng thư viện chuẩn và dữ liệu trong bộ nhớ. **Mã chưa được thực thi trong quá trình biên soạn.**

Mô hình có thể sao chụp trạng thái để tạo một Worker mới. Điều đó minh họa sự phân biệt RAM của worker với trạng thái được xem là bền vững; nó không chứng minh lưu trữ thật chịu được mất điện hoặc lỗi đĩa.

### 5.1. Kiểu dữ liệu và fixture

```python
from dataclasses import dataclass, field, replace
from copy import deepcopy
from collections import Counter

SOURCE_ID = "training-source-generation-1"
START = {0: 100, 1: 20}
END = {0: 109, 1: 30}

@dataclass(frozen=True)
class Record:
    partition: int
    offset: int
    event_id: str
    order_id: str
    amount_minor: object

    @property
    def coord(self):
        return (self.partition, self.offset)

@dataclass
class Durable:
    source_id: str = SOURCE_ID
    raw: dict = field(default_factory=dict)
    cursor: dict = field(default_factory=lambda: dict(START))
    facts: dict = field(default_factory=dict)
    status: dict = field(default_factory=dict)
    quarantine: dict = field(default_factory=dict)

class MissingSource(Exception):
    pass

class Conflict(Exception):
    pass

class InjectedFailure(Exception):
    pass

MANIFEST = (
    Record(0, 100, "E01", "O01", 100),
    Record(0, 102, "E02", "O02", 200),
    Record(0, 105, "E02", "O02", 200),
    Record(0, 108, "E03", "O03", 300),
    Record(1, 20, "E04", "O04", 400),
    Record(1, 21, "E05", "O05", -1),
    Record(1, 25, "E06", "O06", 0),
    Record(1, 29, "E07", "O07", 700),
)

EXPECTED_BY_COORD = {record.coord: record for record in MANIFEST}
EXPECTED_FACTS = {
    "E01": ("O01", 100),
    "E02": ("O02", 200),
    "E03": ("O03", 300),
    "E04": ("O04", 400),
    "E06": ("O06", 0),
    "E07": ("O07", 700),
}

EXPECTED_STATUS = {
    (0, 100): ("ACCEPTED", None),
    (0, 102): ("ACCEPTED", None),
    (0, 105): ("DUPLICATE", (0, 102)),
    (0, 108): ("ACCEPTED", None),
    (1, 20): ("ACCEPTED", None),
    (1, 21): ("REJECTED", "INVALID_AMOUNT"),
    (1, 25): ("ACCEPTED", None),
    (1, 29): ("ACCEPTED", None),
}
```

Source_id không được lặp trong từng khóa dictionary vì một đối tượng Durable chỉ thuộc một source generation. Trong triển khai nhiều nguồn, khóa đầy đủ phải có namespace tương ứng. Không trộn hai nguồn chỉ vì cùng partition và offset.

Manifest trong fixture đã có đầy đủ payload để oracle kiểm tra cả danh tính lẫn nội dung. Một manifest vận hành có thể giữ checksum thay cho payload, nhưng phải xác định checksum tính trên biểu diễn nào và cách đối chiếu khi schema thay đổi.

### 5.2. Thu thập một đoạn nguồn

Hàm `ingest` dùng manifest để biết chính xác các bản phải có trong đoạn. Đây là khả năng của bộ kiểm thử nhỏ, không phải một API Kafka.

```python
class Worker:
    def __init__(self, durable=None):
        self.durable = deepcopy(durable) if durable is not None else Durable()
        if self.durable.source_id != SOURCE_ID:
            raise ValueError("wrong source generation")

    def ingest(self, partition, stop, available, fail_at=None):
        if fail_at not in (None, "before_commit", "after_commit"):
            raise ValueError("unknown ingest failpoint")
        if partition not in START:
            raise ValueError("unknown partition")

        begin = self.durable.cursor[partition]
        if type(stop) is not int or not (begin <= stop <= END[partition]):
            raise ValueError("stop must stay inside the pinned range")

        expected = [
            record for record in MANIFEST
            if record.partition == partition and begin <= record.offset < stop
        ]
        staged = deepcopy(self.durable)

        for record in expected:
            coord = record.coord

            if coord in staged.raw:
                if staged.raw[coord] != record:
                    raise Conflict("raw payload differs from pinned manifest")
                # Đã có bản bền vững: không cần nguồn còn giữ bản đó.
                continue

            if coord not in available:
                raise MissingSource(f"source record unavailable: {coord}")
            if available[coord] != record:
                raise Conflict("available payload differs from pinned manifest")

            staged.raw[coord] = record

        staged.cursor[partition] = stop

        if fail_at == "before_commit":
            raise InjectedFailure("raw and cursor not committed")

        self.durable = staged

        if fail_at == "after_commit":
            raise InjectedFailure("raw and cursor committed; response lost")

    def rewind(self):
        # Chỉ lùi con trỏ trong mô hình học tập; không xóa bản thô.
        self.durable.cursor = dict(START)

    def snapshot(self):
        return deepcopy(self.durable)
```

Nếu một đoạn có offset không chứa bản ghi theo manifest, con trỏ vẫn có thể đi qua đoạn đó. Tính đầy đủ được xét trên danh sách bản được kỳ vọng, không phải quy tắc “mọi số nguyên phải có một dòng”.

Khi con trỏ đã tới END, gọi lại cùng stop là một đoạn rỗng. Nếu trạng thái thô bị xóa nhưng con trỏ vẫn ở END, hàm không tự biết phải đọc lại đoạn cũ. Kiểm thử đối soát ở phần sau sẽ phát hiện sai lệch đó. Cần một bước phục hồi có chủ đích, không nhầm “không có gì mới” với “mọi thứ đã đủ”.

### 5.3. Xây lại bảng dẫn xuất từ bản thô

Trong mô hình, dữ liệu ứng viên được xây lại toàn bộ từ raw, không cộng dồn vào facts cũ. Bộ fixture đủ nhỏ để cách làm này rõ ràng. Đây không phải khuyến nghị luôn xây lại toàn bộ dữ liệu sản xuất.

```python
def rebuild(worker, fail_at=None):
    if fail_at not in (None, "before_commit", "after_commit"):
        raise ValueError("unknown rebuild failpoint")

    staged = deepcopy(worker.durable)
    facts = {}
    status = {}
    quarantine = {}
    seen_events = {}

    for coord, record in sorted(staged.raw.items()):
        payload = (record.order_id, record.amount_minor)

        if record.event_id in seen_events:
            previous_payload, first_coord = seen_events[record.event_id]
            if previous_payload != payload:
                raise Conflict("event_id reused with different payload")
            status[coord] = ("DUPLICATE", first_coord)
            continue

        seen_events[record.event_id] = (payload, coord)

        amount_valid = (
            type(record.amount_minor) is int
            and record.amount_minor >= 0
        )
        if not amount_valid:
            status[coord] = ("REJECTED", "INVALID_AMOUNT")
            quarantine[coord] = ("INVALID_AMOUNT", record)
            continue

        facts[record.event_id] = payload
        status[coord] = ("ACCEPTED", None)

    staged.facts = facts
    staged.status = status
    staged.quarantine = quarantine

    if fail_at == "before_commit":
        raise InjectedFailure("derived candidate not committed")

    worker.durable = staged

    if fail_at == "after_commit":
        raise InjectedFailure("derived committed; response lost")

def business_view(durable):
    return tuple(sorted(durable.facts.items()))

def ingest_all(worker, available):
    worker.ingest(0, END[0], available)
    worker.ingest(1, END[1], available)
```

Hàm chỉ tạo dữ liệu dẫn xuất từ phần raw đang có. Nó không tự tuyên bố phần raw đó đã đầy đủ theo manifest. Điều kiện công bố phải kiểm tra độ phủ trước, tránh công bố một bảng nhỏ đúng với dữ liệu đã nhận nhưng thiếu một phân vùng.

Quy tắc envelope của fixture giả định partition, offset, event_id và order_id đã hợp lệ trong manifest. Mã không phải bộ giải mã tổng quát cho mọi đầu vào hỏng. Nếu cần thử lỗi parser, schema hoặc event_id thiếu, hãy đặt fixture ở ranh giới đó và định nghĩa cách giữ nguyên bằng chứng thô.


## 6. Đối soát trước khi kết luận hoàn tất

### 6.1. Bốn hướng tìm sai khác

Một phép đối soát danh tính nên tìm cả hai chiều:

```text
Manifest - Raw       -> bản nguồn còn thiếu
Raw - Manifest       -> bản ngoài phạm vi hoặc sai danh tính
Raw - Classification -> bản đã lưu nhưng chưa phân loại
Classification - Raw -> trạng thái không còn bằng chứng nguồn
```

Sau đó kiểm tra payload và ý nghĩa phân loại. Hai tập khóa giống nhau nhưng nội dung khác vẫn là lỗi.

Đối với fixture này, có thể viết một hàm đối chiếu rõ ràng với oracle:

```python
def reconcile(durable):
    expected_keys = set(EXPECTED_BY_COORD)
    raw_keys = set(durable.raw)
    status_keys = set(durable.status)

    changed_payloads = sorted(
        coord for coord in expected_keys & raw_keys
        if durable.raw[coord] != EXPECTED_BY_COORD[coord]
    )
    counts = Counter(value[0] for value in durable.status.values())

    return {
        "missing_raw": sorted(expected_keys - raw_keys),
        "unexpected_raw": sorted(raw_keys - expected_keys),
        "changed_payloads": changed_payloads,
        "unclassified_raw": sorted(raw_keys - status_keys),
        "orphan_status": sorted(status_keys - raw_keys),
        "status_counts": dict(counts),
        "cursor_at_end": durable.cursor == END,
        "facts_match": durable.facts == EXPECTED_FACTS,
        "status_match": durable.status == EXPECTED_STATUS,
        "quarantine_match": durable.quarantine == {
            (1, 21): (
                "INVALID_AMOUNT",
                EXPECTED_BY_COORD[(1, 21)],
            )
        },
    }

def ready_for_training_publication(durable):
    report = reconcile(durable)
    no_gaps = all(
        report[name] == []
        for name in (
            "missing_raw", "unexpected_raw", "changed_payloads",
            "unclassified_raw", "orphan_status",
        )
    )
    return (
        no_gaps
        and report["cursor_at_end"]
        and report["facts_match"]
        and report["status_match"]
        and report["quarantine_match"]
    )
```

Hàm ready là oracle cho fixture học tập cố định, không phải cổng công bố tổng quát. Trong sản phẩm thật, cần áp dụng hợp đồng, kiểm tra chất lượng và phạm vi đã được xác định của từng lần chạy.

`cursor_at_end` là một bằng chứng phụ. Độ phủ raw và kết quả biến đổi phải được xác nhận riêng. Một cursor tiến quá sớm có thể làm trường này đúng trong khi missing_raw vẫn dài.

### 6.2. Dữ liệu cách ly không phải một “lỗ đen”

Một bản bị REJECTED cần có:

- Danh tính nguồn.
- Payload thô hoặc tham chiếu đáng tin cậy.
- Lý do và phiên bản quy tắc.
- Thời điểm/lần đánh giá.
- Trạng thái tiếp nhận xử lý nếu có quy trình sửa.
- Liên kết giữa bản gốc và kết quả đánh giá lại.

Fixture giữ Record ngay trong quarantine để người học đọc được. Với dữ liệu nhạy cảm, không sao chép toàn bộ payload vào thông báo hoặc kênh chung; dùng kho có kiểm soát quyền và tham chiếu phù hợp.

Nếu raw có đủ tám dòng nhưng quarantine bị mất, bạn còn có thể xây lại từ raw nếu logic và ngữ cảnh vẫn còn. Tuy vậy, không được coi kết quả vận hành hiện tại là đã hoàn tất khi một bản không có trạng thái giải thích được.

### 6.3. “Không mất” không có nghĩa mọi bản đều vào facts

Trong fixture:

- Sáu sự kiện hợp lệ đóng góp facts.
- Một lần xuất hiện trùng có trạng thái và liên kết tới bản đầu.
- Một bản sai số tiền được giữ và cách ly.
- Không có bản nguồn nào trong manifest biến mất khỏi bằng chứng.

Theo hợp đồng bài này, đó là bảo toàn và phân loại đầy đủ. Một sản phẩm thực tế có thể yêu cầu sửa E05 trước khi công bố toàn bộ kết quả. Quyết định chất lượng đó phải được nêu riêng, không thay số lượng facts cho bằng chứng bảo toàn đầu vào.

## 7. Kiểm thử phục hồi từ các điểm lỗi

Các lớp kiểm thử tiếp theo dùng mã ở phần trước. Chúng chưa được chạy trong quá trình biên soạn.

### 7.1. Baseline sạch có oracle độc lập

```python
import unittest

class ReplayRecoveryTests(unittest.TestCase):
    def assert_complete(self, worker):
        state = worker.durable
        self.assertEqual(state.raw, EXPECTED_BY_COORD)
        self.assertEqual(state.cursor, END)
        self.assertEqual(state.facts, EXPECTED_FACTS)
        self.assertEqual(state.status, EXPECTED_STATUS)
        self.assertEqual(state.quarantine, {
            (1, 21): ("INVALID_AMOUNT", EXPECTED_BY_COORD[(1, 21)])
        })
        self.assertEqual(
            Counter(value[0] for value in state.status.values()),
            Counter({"ACCEPTED": 6, "DUPLICATE": 1, "REJECTED": 1}),
        )
        self.assertEqual(sum(amount for _, amount in state.facts.values()), 1700)
        self.assertTrue(ready_for_training_publication(state))

    def clean_worker(self):
        worker = Worker()
        ingest_all(worker, EXPECTED_BY_COORD)
        rebuild(worker)
        self.assert_complete(worker)
        return worker

    def test_clean_run_matches_manifest_and_oracle(self):
        self.clean_worker()

    def test_raw_completion_is_not_derived_completion(self):
        worker = Worker()
        ingest_all(worker, EXPECTED_BY_COORD)

        self.assertEqual(worker.durable.cursor, END)
        self.assertEqual(worker.durable.raw, EXPECTED_BY_COORD)
        self.assertEqual(worker.durable.facts, {})
        self.assertFalse(ready_for_training_publication(worker.durable))

        rebuild(worker)
        self.assert_complete(worker)
```

Ca thứ hai ngăn một lỗi kết luận: cursor đã hoàn tất nhưng facts chưa được tạo. Việc thu thập thành công không thay thế bước biến đổi và đối soát.

### 7.2. Lỗi ở hai phía của commit thu thập

```python
class IngestionFailureTests(ReplayRecoveryTests):
    def test_failure_before_raw_commit_preserves_initial_state(self):
        worker = Worker()
        initial = worker.snapshot()

        with self.assertRaises(InjectedFailure):
            worker.ingest(
                0, 106, EXPECTED_BY_COORD, fail_at="before_commit"
            )

        self.assertEqual(worker.durable, initial)

        # Tạo worker mới từ phần trạng thái được xem là đã lưu.
        restarted = Worker(worker.snapshot())
        ingest_all(restarted, EXPECTED_BY_COORD)
        rebuild(restarted)
        self.assert_complete(restarted)

    def test_lost_response_after_raw_commit_resumes_without_loss(self):
        worker = Worker()

        with self.assertRaises(InjectedFailure):
            worker.ingest(
                0, 106, EXPECTED_BY_COORD, fail_at="after_commit"
            )

        self.assertEqual(worker.durable.cursor, {0: 106, 1: 20})
        self.assertEqual(set(worker.durable.raw), {
            (0, 100), (0, 102), (0, 105)
        })

        restarted = Worker(worker.snapshot())
        ingest_all(restarted, EXPECTED_BY_COORD)
        rebuild(restarted)
        self.assert_complete(restarted)

        clean = self.clean_worker()
        self.assertEqual(restarted.durable, clean.durable)

    def test_one_partition_complete_does_not_hide_the_other(self):
        worker = Worker()
        worker.ingest(0, END[0], EXPECTED_BY_COORD)
        rebuild(worker)

        self.assertEqual(worker.durable.cursor, {0: 109, 1: 20})
        self.assertEqual(len(worker.durable.raw), 4)
        self.assertEqual(len(worker.durable.facts), 3)
        self.assertFalse(ready_for_training_publication(worker.durable))

        restarted = Worker(worker.snapshot())
        ingest_all(restarted, EXPECTED_BY_COORD)
        rebuild(restarted)
        self.assert_complete(restarted)
```

Mốc stop 106 bao gồm các offset 100, 102 và 105, nhưng không bao gồm 108. Nó không có nghĩa đã đọc sáu dòng. Sau lỗi mất phản hồi, worker mới đọc tiếp 108 từ partition 0 và toàn bộ partition 1.

Các lớp ví dụ kế thừa helper và các ca baseline của lớp trước để bài tự chứa. Một bộ mã sản phẩm có thể tách helper vào lớp mixin hoặc hàm riêng để tránh chạy lặp các ca kế thừa; cấu trúc đó không thay đổi nội dung các điều kiện cần kiểm tra.

### 7.3. Lỗi khi xây dữ liệu dẫn xuất

```python
class DerivationFailureTests(ReplayRecoveryTests):
    def test_failure_before_derived_commit_keeps_raw_for_rebuild(self):
        worker = Worker()
        ingest_all(worker, EXPECTED_BY_COORD)
        after_raw = worker.snapshot()

        with self.assertRaises(InjectedFailure):
            rebuild(worker, fail_at="before_commit")

        self.assertEqual(worker.durable, after_raw)
        self.assertEqual(len(worker.durable.raw), 8)
        self.assertEqual(worker.durable.facts, {})

        restarted = Worker(worker.snapshot())
        rebuild(restarted)
        self.assert_complete(restarted)

    def test_failure_after_derived_commit_is_safe_to_rebuild(self):
        worker = Worker()
        ingest_all(worker, EXPECTED_BY_COORD)

        with self.assertRaises(InjectedFailure):
            rebuild(worker, fail_at="after_commit")

        self.assert_complete(worker)
        committed = worker.snapshot()

        restarted = Worker(committed)
        rebuild(restarted)

        self.assertEqual(restarted.durable, committed)
        self.assert_complete(restarted)
```

Trong mô hình, rebuild thay thế dữ liệu dẫn xuất bằng một ứng viên xác định nên có thể gọi lại. Nếu triển khai thật cộng thêm vào tổng hoặc append lại cùng dữ liệu, cần kiểm thử riêng để phát hiện trùng hoặc nhân số tiền.

Exception không cho biết chắc trạng thái đã commit hay chưa. Phải đọc lại phần được lưu rồi quyết định tiếp tục. Ca “sau commit” cố ý có dữ liệu hoàn tất dù phía gọi nhận lỗi.

## 8. Kiểm thử replay và thiếu nguồn

### 8.1. Replay từ đầu vào còn giữ và replay từ raw

```python
class ReplayRangeTests(ReplayRecoveryTests):
    def test_rewind_and_replay_preserve_completed_state(self):
        worker = self.clean_worker()
        baseline = worker.snapshot()

        worker.rewind()
        ingest_all(worker, EXPECTED_BY_COORD)
        rebuild(worker)

        self.assertEqual(worker.durable, baseline)

    def test_raw_is_sufficient_when_source_records_are_no_longer_available(self):
        worker = self.clean_worker()
        baseline = worker.snapshot()

        # Làm mất phần dẫn xuất để mô phỏng nhu cầu xây lại.
        damaged = worker.snapshot()
        damaged.facts = {}
        damaged.status = {}
        damaged.quarantine = {}
        restarted = Worker(damaged)

        restarted.rewind()
        ingest_all(restarted, available={})
        rebuild(restarted)

        self.assertEqual(restarted.durable, baseline)
        self.assert_complete(restarted)

    def test_fresh_rebuild_from_retained_source_matches_baseline(self):
        baseline = self.clean_worker()

        fresh = Worker()
        ingest_all(fresh, EXPECTED_BY_COORD)
        rebuild(fresh)

        self.assertEqual(fresh.durable, baseline.durable)
```

`rewind` chỉ có trong mô hình để kiểm tra con đường đọc lại. Nó không xóa raw hoặc trạng thái chống trùng. Trong vận hành thật, lùi offset hoặc đổi checkpoint là một thao tác có phạm vi và ảnh hưởng riêng; không tự coi đó là bước đầu tiên của mọi sự cố.

Ca raw-sufficient chứng minh khả năng xây lại của fixture khi có đủ bản thô và logic. Nó không chứng minh mọi phép biến đổi có thể bỏ nguồn tham chiếu. Nếu cần bảng tỷ giá lịch sử hoặc schema riêng, chúng cũng phải được giữ và được đưa vào ngữ cảnh khôi phục.

### 8.2. Thiếu một bản nguồn phải thất bại rõ ràng

```python
class MissingSourceTests(ReplayRecoveryTests):
    def test_missing_expected_record_does_not_advance_cursor(self):
        available = dict(EXPECTED_BY_COORD)
        del available[(0, 102)]
        worker = Worker()
        initial = worker.snapshot()

        with self.assertRaises(MissingSource):
            worker.ingest(0, END[0], available)

        self.assertEqual(worker.durable, initial)
        self.assertFalse(ready_for_training_publication(worker.durable))

    def test_payload_change_at_same_source_coordinate_is_a_conflict(self):
        available = dict(EXPECTED_BY_COORD)
        available[(0, 102)] = replace(
            available[(0, 102)], amount_minor=999
        )
        worker = Worker()
        initial = worker.snapshot()

        with self.assertRaises(Conflict):
            worker.ingest(0, END[0], available)

        self.assertEqual(worker.durable, initial)

    def test_cursor_at_end_cannot_hide_missing_raw(self):
        broken = Durable()
        broken.cursor = dict(END)
        worker = Worker(broken)

        ingest_all(worker, EXPECTED_BY_COORD)
        rebuild(worker)

        # ingest không đọc quá khứ khi cursor đã ở cuối.
        self.assertEqual(worker.durable.cursor, END)
        self.assertEqual(len(reconcile(worker.durable)["missing_raw"]), 8)
        self.assertFalse(ready_for_training_publication(worker.durable))
```

Ca cuối cố ý tạo trạng thái sai để kiểm tra bộ đối soát, không mô tả một cách khôi phục hợp lệ. Nó cho thấy job có thể “không còn dữ liệu mới” và kết thúc mà vẫn thiếu toàn bộ phạm vi.

Không sửa thiếu raw bằng cách chỉ ghi các dòng trạng thái giả hoặc ép phép đối soát bỏ qua. Cần tìm lại nguồn/backup có căn cứ hoặc báo phạm vi không thể phục hồi.

### 8.3. Restart phải bắt đầu từ trạng thái bền vững thật

`Worker(snapshot)` trong ví dụ là mô phỏng nhỏ. Với hệ thống thật, ca tích hợp cần:

1. Chạy đến đúng failpoint.
2. Ghi nhận các transaction hoặc snapshot thực sự đã commit.
3. Dừng instance cũ.
4. Tạo instance mới mà không mang theo bộ nhớ chưa lưu.
5. Đọc trạng thái từ kho bền vững và nguồn còn giữ.
6. Tiếp tục đến ranh giới cắt đã ghim.
7. Đối soát với baseline sạch và manifest.

Nếu test truyền nguyên bộ đệm RAM chưa commit cho instance mới, nó đã giúp hệ thống giữ dữ liệu bằng cách mà vận hành thật không có. Kết quả đó không chứng minh phục hồi sau crash.

Khi muốn thực hành mọi lớp Python trong một file, đặt khối chạy ở cuối sau tất cả định nghĩa:

```python
if __name__ == "__main__":
    unittest.main()
```

Đây là hướng dẫn tổ chức ví dụ, không phải nhật ký chạy hoặc khẳng định các ca đã được thực thi.


## 9. SQL đối soát theo danh tính, không chỉ tổng dòng

Mô hình sau là **fixture PostgreSQL độc lập** để đọc và thực hành. Nó tạo manifest và raw ngay trong CTE, trong đó raw thiếu offset 102 nhưng có một bản ngoài phạm vi ở offset 999. Tổng số dòng vẫn bằng tám.

```sql
with manifest(partition_id, source_offset, event_id) as (
    values
        (0, 100, 'E01'),
        (0, 102, 'E02'),
        (0, 105, 'E02'),
        (0, 108, 'E03'),
        (1, 20,  'E04'),
        (1, 21,  'E05'),
        (1, 25,  'E06'),
        (1, 29,  'E07')
),
raw_landing(partition_id, source_offset, event_id) as (
    values
        (0, 100, 'E01'),
        (0, 105, 'E02'),
        (0, 108, 'E03'),
        (1, 20,  'E04'),
        (1, 21,  'E05'),
        (1, 25,  'E06'),
        (1, 29,  'E07'),
        (1, 999, 'EXTRA')
)
select
    coalesce(m.partition_id, r.partition_id) as partition_id,
    coalesce(m.source_offset, r.source_offset) as source_offset,
    m.event_id as expected_event_id,
    r.event_id as actual_event_id,
    case
        when m.source_offset is null then 'UNEXPECTED_RAW'
        when r.source_offset is null then 'MISSING_RAW'
        when m.event_id is distinct from r.event_id then 'PAYLOAD_MISMATCH'
    end as discrepancy
from manifest as m
full outer join raw_landing as r
  on m.partition_id = r.partition_id
 and m.source_offset = r.source_offset
where m.source_offset is null
   or r.source_offset is null
   or m.event_id is distinct from r.event_id
order by partition_id, source_offset;
```

Kết quả dự kiến bằng suy luận:

| Partition | Offset | Kỳ vọng | Thực tế | Sai khác |
|---:|---:|---|---|---|
| 0 | 102 | E02 | NULL | MISSING_RAW |
| 1 | 999 | NULL | EXTRA | UNEXPECTED_RAW |

Hai phía có cùng count nhưng không cùng danh tính. Một phép anti-join một chiều chỉ tìm thiếu có thể bỏ qua dữ liệu ngoài phạm vi; cần kiểm tra cả thừa và nội dung sai.

### 9.1. Kiểm tra tính duy nhất trước join

Nếu raw có hai dòng cùng danh tính nguồn, phép join đối soát có thể nhân dòng. Kiểm tra ràng buộc trước hoặc cùng bộ đối soát:

```sql
-- Cần thay raw_landing bằng bảng/CTE của phiên kiểm thử.
select
    source_generation,
    partition_id,
    source_offset,
    count(*) as copies
from raw_landing
group by source_generation, partition_id, source_offset
having count(*) <> 1;
```

Đoạn này là mẫu truy vấn cho một bảng có lược đồ tương ứng, không chạy độc lập sau CTE ở trên vì CTE chỉ tồn tại trong câu lệnh của nó. Source_generation được thêm vào khóa khi triển khai nhiều nguồn.

Một bảng có primary key phù hợp có thể ngăn bản trùng vật lý, nhưng vẫn cần kiểm tra xung đột payload khi cùng khóa được gửi lại. `ON CONFLICT DO NOTHING` có thể làm mất tín hiệu rằng nguồn đã thay nội dung nếu không có bước đối chiếu.

### 9.2. Đối soát sau biến đổi

Đối với đầu ra facts, khóa là event_id. Đối với bằng chứng nguồn, khóa là source coordinate. Không ghép hai bảng chỉ theo order_id rồi giả định một dòng mỗi đơn nếu hợp đồng không bảo đảm.

Các truy vấn hoặc phép kiểm tra cần trả lời:

- Có raw nào không có status?
- Có status nào không có raw?
- Bản ACCEPTED có đúng facts theo event_id không?
- Bản DUPLICATE có trỏ tới một bản đầu với cùng payload không?
- Bản REJECTED có lý do và bằng chứng raw không?
- Có facts nào không có một sự kiện nguồn hợp lệ tương ứng không?
- Số lần xuất hiện và nội dung có đúng oracle không?

Một tổng hợp dashboard có thể trình bày kết quả, nhưng bằng chứng chi tiết phải đủ để tìm lại bản sai. Không chỉ ghi “8 bản đã xử lý” mà không có danh tính hoặc phạm vi.

## 10. Retention, checkpoint và lịch sử trên nền tảng thực tế

### 10.1. Offset reset không khôi phục dữ liệu đã mất

Kafka có chính sách `auto.offset.reset` khi không có vị trí khởi đầu hoặc vị trí hiện tại không còn trên broker. Các lựa chọn như earliest, latest hoặc none điều khiển cách xử lý trường hợp này; chúng không tạo lại dữ liệu đã bị xóa. [Kafka Consumer Configs](https://kafka.apache.org/41/configuration/consumer-configs/).

Nếu replay cần offset 100 nhưng nguồn hiện chỉ giữ từ 108, reset earliest sẽ bắt đầu từ phần sớm nhất còn giữ, không phải lịch sử cần thiết đã biến mất. Reset latest có thể bỏ qua cả phần còn giữ. Đối với kiểm thử không mất dữ liệu, phải phát hiện chênh lệch phạm vi và tìm nguồn thay thế có bằng chứng.

Compaction cũng cần hiểu theo mục tiêu. Một nguồn giữ trạng thái mới nhất theo khóa có thể đủ để dựng trạng thái hiện hành, nhưng không nhất thiết đủ để tái tạo mọi sự kiện lịch sử. Không dùng snapshot hiện tại thay cho audit log nếu yêu cầu là giữ toàn bộ lịch sử.

### 10.2. Checkpoint Spark giữ tiến độ và trạng thái trong phạm vi được hỗ trợ

Structured Streaming sử dụng checkpoint và write-ahead log để phục hồi tiến độ và trạng thái của query. Tuy nhiên, việc khởi động lại từ cùng checkpoint có giới hạn tương thích khi thay nguồn, đầu ra hoặc các thao tác có trạng thái. [Spark: checkpointing và recovery semantics](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html#recovering-from-failures-with-checkpointing).

Các ca tích hợp nên tách:

| Kịch bản | Điều cần chứng minh |
|---|---|
| Restart cùng logic và checkpoint | Tiếp tục đúng phạm vi, không thiếu/trùng tác động |
| Checkpoint bị mất nhưng raw còn | Xây lại theo cơ chế đã thiết kế |
| Checkpoint còn nhưng nguồn hết retention | Phát hiện thiếu và dừng/khôi phục từ nguồn khác |
| Đổi logic hoặc schema trạng thái | Có kế hoạch tương thích hoặc tái xây phù hợp |
| Đổi namespace replay | Không dùng nhầm checkpoint hoặc đích cũ |
| Nguồn có dữ liệu đến muộn | Hành vi phù hợp watermark/cửa sổ đã công bố |

Xóa checkpoint có thể làm đọc lại nhiều dữ liệu, thay đổi batch identifier hoặc mất trạng thái cần thiết. Không xem đó là một hành động vô hại mặc định. Trong kiểm thử, dùng checkpoint riêng và mô tả rõ trạng thái bắt đầu.

Một query có checkpoint không tự bảo đảm tác động HTTP hoặc một writer tùy chỉnh được thực hiện một lần. Cần kiểm tra sink và bên nhận trong phạm vi của chúng.

### 10.3. Time travel, restore và backup phục vụ mục tiêu khác nhau

Một lakehouse có lịch sử phiên bản có thể hỗ trợ đọc lại dữ liệu cũ khi các file và metadata cần thiết còn tồn tại. Nhưng khả năng đó có hạn theo chính sách lưu.

Delta Lake mô tả việc VACUUM loại bỏ các file không còn được tham chiếu theo retention, và cảnh báo rằng việc đọc lại các phiên bản cũ liên quan có thể không còn thực hiện được sau đó. Lịch sử thao tác không tự bảo đảm mọi file dữ liệu lịch sử vẫn còn. [Delta Lake utility commands](https://docs.delta.io/delta-utility/).

Vì vậy, một ca kiểm thử khôi phục nên xác nhận bằng cách đọc thật trong môi trường kiểm thử:

- Phiên bản nguồn/raw cần cho replay còn đọc được.
- Schema và metadata cần giải mã còn đầy đủ.
- Phiên bản đích dùng làm baseline còn tái tạo được.
- Bản backup hoặc snapshot khôi phục thực sự dùng được.
- Các phụ thuộc nhiều bảng có cùng mốc nhất quán theo thiết kế.

Restore một bảng không tự đồng bộ lại checkpoint, sổ gửi, bảng phụ và dữ liệu tham chiếu. Sau restore, một tiến trình có thể nghĩ rằng các sự kiện đã được xử lý trong khi bảng đã quay về trước các sự kiện đó. Đây là ca trạng thái lệch cần kiểm thử riêng.

### 10.4. Ngân sách thời gian lưu phải bao phủ nhu cầu khôi phục

Một cách suy nghĩ về thời gian lưu cần thiết:

```text
thời gian giữ dữ liệu cần xét
  >= độ trễ phát hiện
   + độ trễ quyết định/bắt đầu khôi phục
   + thời gian replay
   + biên dự phòng đã chọn
```

Đây là khung lập kế hoạch, không phải công thức bảo đảm mọi sự cố. Các thành phần cần dựa trên yêu cầu thực tế, tốc độ nguồn và giới hạn lưu trữ.

Ví dụ học tập:

- Phát hiện có thể mất 2 giờ.
- Chờ bắt đầu xử lý tối đa 1 giờ.
- Replay dự kiến 3 giờ.
- Biên dự phòng 2 giờ.

Tổng là 8 giờ. Nếu nguồn chỉ giữ 6 giờ và không có raw/backup đủ phạm vi, kế hoạch có thể thiếu dữ liệu trước khi replay hoàn tất. Không phải cứ tăng retention tùy ý là đủ; còn phải kiểm tra tốc độ đọc lại và các phụ thuộc.

Nếu tốc độ replay không vượt tốc độ phát sinh mới trong một kịch bản cần bắt kịp, backlog có thể không giảm. Phép kiểm thử hiệu năng phục hồi cần đo được tốc độ và điểm cắt, tách khỏi phép kiểm tra logic trên tám dòng.

## 11. Thiết kế một cuộc diễn tập phục hồi có bằng chứng

### 11.1. Chuẩn bị bề mặt kiểm thử riêng

Trong môi trường kiểm thử đã được thiết kế, chuẩn bị:

- Nguồn hoặc bản sao nguồn có phạm vi xác định.
- Raw, đích và vùng cách ly riêng.
- Checkpoint/consumer namespace riêng.
- Phiên bản mã, cấu hình, schema và dữ liệu tham chiếu.
- Manifest hoặc bằng chứng nguồn đủ để đối soát.
- Baseline sạch và kết quả kỳ vọng.
- Những failpoint cụ thể có thể chứng minh đã chạm tới.
- Cách dọn dẹp chỉ tài nguyên của ca kiểm thử.

Không dùng một consumer group vận hành đang phục vụ người dùng làm con trỏ replay trong bài thực hành. Bài này chỉ mô tả quy trình và không thay đổi consumer, checkpoint hoặc dữ liệu bên ngoài.

### 11.2. Ma trận lỗi tối thiểu

| Điểm lỗi | Sau restart cần kiểm tra |
|---|---|
| Sau fetch, trước raw commit | Bản chỉ ở RAM được đọc lại; checkpoint không bỏ qua |
| Sau raw commit, trước phản hồi | Không mất raw, không nhân danh tính |
| Sau raw, trước biến đổi | Phát hiện phần chưa phân loại và tiếp tục |
| Trong biến đổi, trước commit ứng viên | Đầu ra cũ/ứng viên có trạng thái rõ; không công bố nửa chừng |
| Sau derived commit, trước phản hồi | Replay không nhân facts hoặc tổng |
| Sau công bố, trước xác nhận vận hành | Xác nhận được phiên bản đã công bố |
| Sau mất một phần checkpoint | Dừng hoặc tái xây theo kế hoạch; không giả định dữ liệu đủ |
| Sau nguồn hết retention | Báo phạm vi không khôi phục được từ nguồn chính |
| Trong khi ghi quarantine | Bản lỗi vẫn có bằng chứng và trạng thái nhất quán |

Nếu hệ thống ghi nhiều kho riêng, thêm lỗi giữa từng commit. Mô hình raw/cursor nguyên tử trong bài không chứng minh tính nguyên tử xuyên các dịch vụ.

### 11.3. So baseline và kịch bản lỗi từ cùng mốc

Một trình tự có thể là:

1. Chụp S0 và manifest M.
2. Chạy sạch tới mốc cắt để tạo baseline B.
3. Khởi tạo lại một bản S0 độc lập.
4. Chạy đến failpoint, làm tiến trình mất bộ nhớ.
5. Khởi động instance mới từ trạng thái bền vững.
6. Resume hoặc replay theo kế hoạch.
7. Đối soát source → raw → status → facts.
8. So kết quả với B và oracle.
9. Ghi thời gian phục hồi và những khác biệt được phép.
10. Chỉ kết luận trong phạm vi các nguồn, sink và lỗi đã kiểm tra.

So hai lần chạy dùng cùng logic là chưa đủ nếu logic có lỗi cố hữu. Oracle fixture và bằng chứng nguồn độc lập giữ vai trò điểm neo.

### 11.4. Công bố sau replay

Một replay có thể hoàn tất tính toán nhưng chưa sẵn sàng phục vụ. Trước công bố, cần xác nhận đúng phạm vi và các điều kiện của sản phẩm:

- Độ phủ bản nguồn.
- Độ đầy đủ phân loại.
- Chất lượng và ràng buộc dữ liệu.
- Tính nhất quán giữa các bảng phụ thuộc.
- Dữ liệu ngoài phạm vi không bị sửa.
- Phiên bản ứng viên và cách chuyển người đọc sang phiên bản đó.
- Chính sách với dữ liệu cách ly hoặc ngoại lệ nếu có.

Nếu replay đang dùng logic mới, báo cáo cần phân biệt thay đổi đúng chủ đích với sai khác bất ngờ. Không dùng từ “khôi phục giống hệt” khi thực tế đang tái tính một kết quả mới.


## 12. Đo mức phục hồi và nhận biết giới hạn bằng chứng

### 12.1. Thời gian phục hồi và phạm vi có thể khôi phục

Hai câu hỏi vận hành thường được đặt ra:

- Mất bao lâu để hệ thống trở lại một trạng thái phục vụ đúng yêu cầu?
- Có thể khôi phục tới mốc dữ liệu nào mà còn đủ bằng chứng?

Có thể dùng các mục tiêu phục hồi như RTO và RPO khi tổ chức đã định nghĩa chúng. Trong bài này, không có cam kết thời gian của một dịch vụ thật.

Một phép kiểm thử nên ghi các mốc riêng:

| Mốc | Ví dụ cần đo |
|---|---|
| Sự cố bắt đầu | Khi tiến trình ngừng hoặc tác động lỗi xảy ra |
| Phát hiện | Khi hệ thống hoặc người vận hành nhận biết |
| Bắt đầu khôi phục | Khi quy trình phục hồi thực sự chạy |
| Đủ raw | Khi phạm vi nguồn đã được bảo toàn |
| Đủ dẫn xuất | Khi facts và status đã hoàn tất |
| Đối soát đạt | Khi bằng chứng xác nhận không còn sai khác ngoài chính sách |
| Phục vụ lại | Khi người dùng đọc đúng phiên bản đã xác minh |

Không kết thúc đồng hồ tại lúc job khởi động lại nếu người dùng vẫn đọc dữ liệu thiếu. Không gọi RPO bằng 0 chỉ vì consumer lag bằng 0. Cần biết phạm vi đầu vào nào đã được bảo toàn và kết quả nào đã được xác minh.

### 12.2. Số liệu cần giúp tìm vấn đề, không che vấn đề

Các số liệu có ích gồm:

- Số bản nguồn kỳ vọng, số raw thực có và danh tính còn thiếu.
- Tiến độ từng partition theo ranh giới đã ghim.
- Số raw chưa có trạng thái.
- Số bản cách ly chưa được xử lý theo quy trình.
- Số event_id hợp lệ và số facts.
- Sai khác payload hoặc checksum theo phạm vi.
- Độ trễ từ raw đến dẫn xuất.
- Tốc độ replay và backlog còn lại.
- Phiên bản mã, snapshot và checkpoint đang dùng.
- Tình trạng công bố của ứng viên.

Một tỷ lệ hoàn tất 99,99% có thể vẫn che một bản ghi quan trọng. Đối với fixture tám dòng, cần chỉ ra chính xác bản nào thiếu. Đối với sản phẩm thật, ngưỡng cho phép và ảnh hưởng phải theo hợp đồng, không dựa vào việc tỷ lệ nhìn có vẻ cao.

### 12.3. Kết luận chỉ bao phủ phần đã quan sát

Fixture bắt đầu từ một manifest đã được công nhận là nguồn kỳ vọng. Nó không chứng minh rằng một sự kiện đã được ứng dụng phía trước tạo nhưng chưa bao giờ vào manifest sẽ không bị mất.

Muốn mở rộng bằng chứng tới đầu nguồn, cần thêm mối liên kết:

```text
sự kiện đã được bên tạo chấp nhận
  -> bản ghi ở nguồn truyền
  -> bản thô
  -> trạng thái xử lý
  -> dữ liệu nghiệp vụ
  -> tác động/công bố cần thiết
```

Mỗi mũi tên cần một danh tính và cơ chế đối soát thích hợp. Không thể chứng minh một phần chưa có dữ liệu quan sát chỉ bằng tổng ở phần sau.

Cũng cần phân biệt mất dữ liệu với dữ liệu chưa đến. Một bản có event time cũ nhưng chưa được chuyển tới trước mốc cắt không thuộc cùng phạm vi offset đã ghim. Nó có thể cần một lần xử lý đến muộn sau đó; báo cáo phải ghi rõ quy ước.

## 13. Các sai lầm dễ làm phép kiểm thử replay mất giá trị

| Sai lầm | Hậu quả | Cách kiểm tra tốt hơn |
|---|---|---|
| Chỉ khởi động lại và thấy job xanh | Có thể bỏ qua dữ liệu | Đối soát manifest tới từng tầng |
| Dùng max(offset) làm bằng chứng đủ | Không thấy lỗ ở giữa hoặc partition thiếu | Đối chiếu danh tính và vector tiến độ |
| Lấy hiệu hai offset làm count | Sai với offset không liên tiếp | Dùng bằng chứng nguồn phù hợp |
| Reset tới latest khi không có checkpoint | Có thể bỏ toàn bộ phạm vi cần replay | Phát hiện thiếu vị trí và áp dụng kế hoạch rõ |
| Commit tiến độ sau fetch | Mất dữ liệu chỉ ở RAM khi crash | Chèn lỗi trước raw commit |
| Raw đủ nên cho công bố | Dẫn xuất hoặc cách ly có thể chưa hoàn tất | Kiểm tra trạng thái và facts |
| Chỉ so tổng/count | Có thể thiếu khóa và thừa khóa khác | So hai chiều theo danh tính và payload |
| Chuyển dữ liệu thành tập quá sớm | Che bản trùng vật lý | Kiểm tra cardinality theo đúng khóa |
| Bỏ dòng lỗi không lưu bằng chứng | Không thể giải thích hoặc xử lý lại | Quarantine liên kết raw và lý do |
| Giữ checkpoint nhưng restore đích về cũ | Tiến độ và dữ liệu lệch nhau | Ca khôi phục nhiều thành phần |
| Có history nên nghĩ luôn time travel được | File dữ liệu có thể đã hết retention | Đọc lại phiên bản trong ca kiểm thử |
| Truyền RAM chưa commit cho worker mới | Mô phỏng phục hồi tốt hơn thực tế | Chỉ khôi phục từ trạng thái bền vững |
| Replay dùng “latest” của bảng tham chiếu | Không tái hiện cùng logic nghiệp vụ | Ghim phiên bản tham chiếu |
| Đổi logic rồi đòi mọi output giống cũ | Nhầm tái tính với phục hồi | Xác định oracle mới và sai khác chủ đích |

Một bộ kiểm thử phục hồi cần có cả ca tích cực và tiêu cực. Ca nguồn thiếu phải chứng minh hệ thống **không** tuyên bố hoàn tất sai. Việc phát hiện đúng một blocker về dữ liệu có thể là kết quả kiểm thử tốt, dù quy trình khôi phục chưa thể tiếp tục.

## 14. Bài tập thực hành

Các bài tập sử dụng fixture của bài, trừ khi đề nêu một tình huống riêng. Không cần truy cập dịch vụ bên ngoài hoặc chạy mã để giải.

### Bài 1. Đối soát theo đúng đơn vị

Với manifest tám bản của bài:

1. Tính số lần xuất hiện ở nguồn, số event_id phân biệt, số ACCEPTED, DUPLICATE, REJECTED và số facts.
2. Tính tổng tiền facts.
3. Viết phương trình đối soát theo lần xuất hiện nguồn.
4. Giải thích vì sao `109 - 100 + 30 - 20` không phải count đầu vào.
5. Nêu một ví dụ count đúng nhưng vẫn thiếu dữ liệu.

### Bài 2. Mất phản hồi sau raw commit

Worker bắt đầu từ trạng thái rỗng, đọc partition 0 tới stop 106. Raw và cursor đã commit nhưng phản hồi bị mất.

Hãy xác định:

- Những bản raw đã có.
- Cursor của hai partition.
- Những bản worker mới cần đọc để hoàn tất phạm vi.
- Có cần đọc lại bản ở offset 100 không?
- Bằng chứng nào xác nhận sau rebuild không mất và không nhân dữ liệu?

Nếu phía gọi chỉ biết có exception, có được khẳng định raw chưa ghi không?

### Bài 3. Checkpoint cuối nhưng dữ liệu thiếu

Một hệ thống báo:

```text
cursor = {0: 109, 1: 30}
raw có 7 dòng, thiếu (0, 102)
facts có E01, E02, E03, E04, E06, E07
status có đủ 7 dòng raw đang tồn tại
```

E02 vẫn có trong facts nhờ bản gửi lại ở (0, 105).

Hãy phân biệt:

1. Bảng nghiệp vụ có thể trông đúng không?
2. Bảo toàn đầu vào theo manifest có đạt không?
3. Cổng công bố của fixture có được qua không?
4. Phép kiểm tra nào phát hiện sai lệch?
5. Vì sao chỉ kiểm tra facts và tổng tiền là chưa đủ?

### Bài 4. Retention không đủ

Một lần replay cần phạm vi partition 0 `[100, 109)` và partition 1 `[20, 30)`. Nguồn hiện còn:

```text
partition 0: các bản tại 108
partition 1: các bản tại 25, 29
```

Xét hai trạng thái độc lập:

- A: raw đã giữ đủ tám bản trong manifest.
- B: raw chỉ có (0, 100), (0, 105), (1, 20), (1, 25), (1, 29).

Với mỗi trạng thái, có thể khôi phục từ raw và phần nguồn còn lại hay không? Những danh tính nào vẫn thiếu ở B sau khi dùng mọi phần còn giữ? Reset earliest có tự sửa được không?

### Bài 5. Dữ liệu lỗi và khả năng xử lý lại

Bản E05 tại (1, 21) có số tiền -1. Một đội bỏ dòng này khỏi mọi đầu ra và báo “7/7 sự kiện còn lại thành công”.

Hãy chỉ ra vấn đề của mẫu số và bằng chứng. Thiết kế trạng thái REJECTED/quarantine tối thiểu.

Sau đó một sự kiện sửa hợp lệ đến tại một danh tính nguồn mới. Vì sao không nên ghi đè payload -1 ở danh tính cũ? Cần liên kết gì để người đọc hiểu bản gốc và bản sửa?

### Bài 6. Restore đích và checkpoint lệch nhau

Một pipeline từng xử lý hoàn tất manifest. Bảng facts được restore về phiên bản chỉ có E01 và E02, nhưng checkpoint vẫn ở END và raw còn đủ tám bản.

Hãy đề xuất trình tự phục hồi có thể kiểm chứng mà không tự xóa raw. Cần đọc lại nguồn chính không? Nếu chỉ gọi ingest_all rồi thấy không có dữ liệu mới, điều gì vẫn chưa được sửa?

Bổ sung ca kiểm thử nếu raw cũng thiếu một bản và nguồn đã hết retention cho bản đó.

### Bài 7. Thiết kế ca crash và bằng chứng restart

Một test làm như sau:

```text
1. Đọc tám bản vào một list RAM.
2. Gây exception trước khi ghi raw.
3. Tạo worker mới nhưng truyền list RAM đó vào.
4. Worker mới hoàn tất và output đúng.
5. Kết luận phục hồi sau crash không mất dữ liệu.
```

Kết luận có được hỗ trợ không? Viết lại ca kiểm thử cho:

- Lỗi trước raw commit.
- Lỗi sau raw commit nhưng trước phản hồi.
- Lỗi sau raw nhưng trước derived commit.

Với mỗi ca, ghi trạng thái được phép mang sang instance mới và oracle cần đối chiếu.

### Bài 8. Báo cáo phạm vi phục hồi

Một cuộc diễn tập có dữ kiện giả lập:

- Mất 2 giờ để phát hiện sự cố.
- Chờ 1 giờ để bắt đầu khôi phục.
- Replay dự kiến mất 3 giờ.
- Biên dự phòng được chọn là 2 giờ.
- Nguồn giữ 6 giờ; raw chỉ giữ một phần.
- Job báo thành công và consumer lag bằng 0.
- Chưa chạy đối soát danh tính, chưa xác nhận quarantine hoặc phiên bản công bố.

Hãy:

1. Tính nhu cầu thời gian lưu theo khung trong bài.
2. Nêu vì sao không thể kết luận RPO bằng 0 hoặc không mất dữ liệu.
3. Liệt kê bằng chứng cần bổ sung.
4. Viết một kết luận ngắn, chính xác, phân biệt điều đã biết và điều chưa được chứng minh.
5. Nêu một trường hợp cần kiểm thử thêm ngoài fixture tám dòng.

## 15. Đáp án và hướng dẫn giải

### Đáp án bài 1

Kết quả:

| Đại lượng | Giá trị |
|---|---:|
| Lần xuất hiện nguồn | 8 |
| Event_id phân biệt | 7 |
| ACCEPTED | 6 |
| DUPLICATE | 1 |
| REJECTED | 1 |
| Facts | 6 |

Tổng facts là 1700 đơn vị nhỏ.

Phương trình:

```text
8 = 6 ACCEPTED + 1 DUPLICATE + 1 REJECTED
```

Hiệu offset là `9 + 10 = 19`, không phải tám bản. Manifest có khoảng trống hợp lệ giữa các offset; không có yêu cầu mỗi số nguyên trong khoảng đều tương ứng một bản ứng dụng được kỳ vọng.

Ví dụ count đúng nhưng thiếu dữ liệu: raw thiếu (0, 102) và thêm bản ngoài phạm vi (1, 999). Count vẫn tám nhưng danh tính sai. Một ví dụ khác là cùng khóa nhưng payload bị đổi; chỉ so khóa cũng chưa đủ.

### Đáp án bài 2

Raw đã commit:

```text
(0, 100), (0, 102), (0, 105)
```

Cursor là `{0: 106, 1: 20}`.

Worker mới cần lấy (0, 108) và bốn bản của partition 1: 20, 21, 25, 29. Nó không cần đọc lại offset 100 để resume theo cursor đã commit. Một replay có chủ đích có thể lùi đọc, nhưng phải giữ cùng danh tính và không nhân raw/facts.

Bằng chứng cuối:

- Raw bằng manifest trên cả khóa và payload.
- Cursor bằng END.
- Mỗi raw có đúng status.
- Facts đúng sáu sự kiện và tổng 1700.
- E02 có một lần ACCEPTED và một lần DUPLICATE.
- E05 có REJECTED cùng quarantine.
- Kết quả tương đương baseline sạch và oracle.

Exception chỉ nói phía gọi chưa nhận thành công. Raw có thể đã commit; cần đọc lại trạng thái bền vững, không suy đoán từ exception.

### Đáp án bài 3

Facts có thể đúng vì E02 vẫn được tạo từ bản tại offset 105. Tổng tiền 1700 và sáu event_id chưa phát hiện việc mất bản chuyển tới tại offset 102.

Bảo toàn đầu vào theo manifest chưa đạt. Cổng fixture không được qua vì missing_raw có (0, 102), đồng thời phân loại không còn khớp oracle: (0, 105) sẽ được xem là bản đầu nếu xây lại từ raw thiếu.

Phép đối soát Manifest - Raw phát hiện danh tính thiếu. So EXPECTED_STATUS cũng phát hiện cách liên kết bản đầu/trùng khác oracle. Nếu facts chỉ là một phần yêu cầu sản phẩm, nó có thể tạm đúng, nhưng không được dùng để tuyên bố không mất đầu vào.

Điều này không có nghĩa mọi ứng dụng cần lưu mọi lần chuyển tới trùng mãi mãi. Nó nghĩa là hợp đồng của fixture đã yêu cầu kiểm kê tám bản, và kết luận phải tôn trọng phạm vi đó.

### Đáp án bài 4

A có đủ raw nên có thể xây lại dẫn xuất theo mô hình, dù nguồn chính không còn toàn bộ lịch sử. Cần giữ logic/schema/ngữ cảnh tương ứng và đối soát raw với manifest.

B có các bản raw:

```text
(0, 100), (0, 105), (1, 20), (1, 25), (1, 29)
```

Nguồn bổ sung được (0, 108). Các bản (1, 25) và (1, 29) đã có nên không thêm độ phủ. Sau khi kết hợp, vẫn thiếu:

```text
(0, 102)
(1, 21)
```

Không thể kết luận khôi phục đầy đủ từ những phần hiện có. Cần backup hoặc một nguồn thay thế có bằng chứng chứa hai bản đó. Nếu không có, phải báo phạm vi không thể phục hồi theo yêu cầu.

Reset earliest chỉ chọn vị trí sớm nhất còn đọc được. Nó không tạo lại hai bản đã hết retention. Trong mô hình học tập, ingest kiểm tra cả đoạn trước khi commit nên một đoạn thiếu có thể bị từ chối toàn bộ; việc “kết hợp tối đa” ở trên là phân tích độ phủ, không phải khẳng định hàm đã commit một phần.

### Đáp án bài 5

Đội đã loại chính dữ liệu không xử lý được khỏi mẫu số rồi tuyên bố thành công. Manifest có tám lần xuất hiện và bảy event_id phân biệt, trong đó E05 là một sự kiện phải được giải thích. “Bảy sự kiện còn lại” cũng không khớp cách đếm nếu bỏ E05 khỏi bảy event_id.

Một trạng thái tối thiểu gồm:

- Source generation, partition 1, offset 21.
- Event_id E05 và payload thô hoặc tham chiếu có kiểm soát.
- Status REJECTED.
- Reason INVALID_AMOUNT và phiên bản quy tắc.
- Định danh lần đánh giá, thời điểm và trạng thái xử lý lại nếu có.
- Liên kết tới bản sửa hoặc quyết định tiếp theo.

Không ghi đè -1 tại danh tính nguồn cũ vì đó là bằng chứng về điều thực sự đã nhận. Bản sửa tại vị trí mới cần danh tính mới, quan hệ tới E05/bản gốc và quy tắc nghiệp vụ xác định cách thay thế hoặc bù.

Fixture hiện tại không triển khai bản sửa nghiệp vụ. Nếu thêm, phải quyết định event_id mới hay revision, cách cập nhật facts và cách giữ lịch sử; không tự đổi payload cũ để làm oracle đẹp hơn.

### Đáp án bài 6

Có thể:

1. Ghim bản facts ứng viên và phạm vi cần khôi phục.
2. Xác nhận raw đủ tám bản và payload đúng manifest.
3. Tạo instance mới từ trạng thái bền vững có raw đầy đủ.
4. Chạy rebuild bằng đúng phiên bản logic.
5. Đối chiếu facts, status, quarantine và manifest.
6. Xác nhận phiên bản hoàn chỉnh trước khi công bố.

Không cần đọc nguồn chính trong mô hình nếu raw đã đủ và còn các ngữ cảnh cần thiết. Chỉ ingest_all ở cursor END không làm gì để sửa facts cũ; cần bước xây lại dẫn xuất.

Nếu raw thiếu một bản và nguồn đã hết retention, ca kiểm thử phải xác nhận đối soát báo thiếu và cổng giữ lại. Không được cho qua chỉ vì checkpoint END hoặc restore đã chạy thành công. Cần tìm nguồn thay thế hoặc báo blocker rõ danh tính/phạm vi không thể phục hồi.

### Đáp án bài 7

Kết luận không được hỗ trợ. Test đã mang dữ liệu chưa commit qua “crash” bằng list RAM, trong khi crash thật làm mất bộ nhớ đó.

Ba ca sửa:

| Ca | Trạng thái mang sang instance mới | Oracle |
|---|---|---|
| Trước raw commit | Chỉ trạng thái bền vững ban đầu; không có tám bản RAM | Đọc lại nguồn, raw/status/facts khớp manifest và baseline |
| Sau raw commit, mất phản hồi | Raw và cursor thực sự đã commit | Resume không thiếu/trùng; cuối cùng đúng oracle |
| Sau raw, trước derived commit | Raw/cursor đã commit; dẫn xuất ở phiên bản cũ hoặc chưa có | Rebuild từ raw, không công bố trước khi đối soát đạt |

Cần chứng minh failpoint đã được chạm và chỉ snapshot bền vững được dùng để khởi động lại. Với hệ thống thật, tạo tiến trình/instance mới và đọc lại kho lưu trữ; không chuyển đối tượng bộ nhớ từ instance cũ nếu đó không phải cơ chế lưu thật.

### Đáp án bài 8

Nhu cầu theo khung là:

```text
2 + 1 + 3 + 2 = 8 giờ
```

Nguồn giữ sáu giờ, nên nếu không có raw/backup đủ phạm vi thì kế hoạch có rủi ro thiếu dữ liệu. Đây là đánh giá theo dữ kiện giả lập, chưa phải cam kết thời gian phục hồi.

Lag bằng 0 và job thành công không chứng minh độ phủ. Cursor có thể đã nhảy qua dữ liệu; quarantine hoặc dẫn xuất có thể thiếu; phiên bản phục vụ có thể chưa được xác nhận. Vì vậy chưa đủ căn cứ kết luận RPO bằng 0 hoặc không mất dữ liệu.

Cần bổ sung:

- Ranh giới nguồn/manifest và tình trạng retention từng phần.
- Đối soát source/raw theo danh tính và payload.
- Raw/status/quarantine/facts cùng phiên bản đã kiểm chứng.
- Bằng chứng restart từ trạng thái bền vững.
- Baseline/oracle và sai khác được phép.
- Phiên bản đã công bố và thời điểm phục vụ lại.
- Phạm vi upstream/downstream chưa bao phủ.

Một kết luận chính xác:

> Job đã kết thúc và lag quan sát được bằng 0. Chưa đối soát đầy đủ danh tính nguồn, dữ liệu cách ly và phiên bản công bố, nên chưa xác nhận phục hồi không mất dữ liệu. Phạm vi cần tám giờ lưu theo kế hoạch giả lập trong khi nguồn chỉ giữ sáu giờ; cần kiểm tra raw hoặc backup bổ sung trước khi kết luận.

Các ca ngoài fixture có thể là replay dữ liệu lớn để đo thời gian bắt kịp, thay schema trạng thái Spark, sự kiện đến muộn theo watermark, mất checkpoint, nguồn compact hoặc tác động bên ngoài sau commit. Mỗi ca cần oracle và phạm vi riêng.

## 16. Tự đối chiếu trước khi xác nhận replay và phục hồi

Bạn nên có thể chỉ ra:

- Phạm vi nguồn bất biến và ranh giới của từng phân vùng.
- Bằng chứng rằng dữ liệu cần phát lại còn đọc được hoặc đã có bản thô đủ.
- Vị trí nào đã fetched, raw durable, derived committed và published.
- Danh tính nào được dùng cho lần xuất hiện nguồn và sự kiện nghiệp vụ.
- Cách giải thích mọi bản nhận, trùng hoặc bị cách ly.
- Kết quả sau restart từ trạng thái bền vững, không mang RAM chưa commit.
- Sai khác giữa lịch sạch và lịch lỗi/thử lại.
- Điều kiện công bố sau replay và các giới hạn retention.
- Các tầng upstream, sink hoặc tác động ngoài chưa được kiểm tra.

Một kết luận “không mất dữ liệu” có giá trị khi từng bản trong phạm vi đã được bảo toàn và giải thích bằng bằng chứng. Replay và phục hồi chỉ hoàn tất khi dữ liệu, tiến độ và phiên bản phục vụ cùng khớp hợp đồng đã xác định.
