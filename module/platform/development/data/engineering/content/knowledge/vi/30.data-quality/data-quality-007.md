# Đặt quality gate tại thu thập, biến đổi và công bố

## 1. Quality gate là một quyết định có bằng chứng

Một phép kiểm tra trả về số lỗi. Một **quality gate** sử dụng kết quả kiểm tra, hợp đồng sản phẩm và chính sách xử lý để quyết định dữ liệu có được chuyển sang trạng thái tiếp theo hay không.

Ví dụ:

```text
kiểm tra: có 3 bản ghi vi phạm
gate: cách ly 3 bản ghi, cho phép tạo candidate để điều tra
publication gate: chặn báo cáo toàn bộ vì còn thiếu 3 expected keys
```

Không có mâu thuẫn khi một lớp vẫn tạo dữ liệu phục vụ xử lý trong khi sản phẩm cuối bị chặn. Cần phân biệt rõ vùng raw, staging/candidate và bản đã công bố.

Trong Data Engineering, gate có thể nằm ở đường thu thập theo lô hoặc streaming, phép biến đổi dbt/Spark, kho dữ liệu/lakehouse và bước đổi phiên bản serving cho consumer.

Sau bài, người học có thể:

- Chọn vị trí gate theo bằng chứng sẵn có và tác động cần ngăn.
- Tách kiểm tra cấu trúc, quy tắc nghiệp vụ và điều kiện công bố.
- Giữ quarantine cùng cân bằng dòng, không làm mất dấu dữ liệu lỗi.
- Gắn kết quả kiểm tra với đúng snapshot, reference và code.
- Thiết kế công bố có khả năng retry an toàn.
- Xử lý FAIL, UNKNOWN, dữ liệu sửa và ngoại lệ có phạm vi.
- Giải thích vì sao task thành công hoặc test xanh chưa đủ để cho phép consumer đọc.

Các tên bảng, dữ liệu, ngưỡng và policy trong bài là thiết kế minh họa. Chúng không phải quy định mặc định của mọi tổ chức.

## 2. Ba ranh giới, ba câu hỏi khác nhau

| Gate | Câu hỏi | Bằng chứng thường có | Điều chưa nên suy |
|---|---|---|---|
| Thu thập | Payload có thể được tiếp nhận/giải mã theo hợp đồng không? | Schema, encoding, checksum, key, thời gian, cấu trúc | Đã đủ mọi sự kiện hoặc đúng nghiệp vụ |
| Biến đổi | Dữ liệu đã chuẩn hóa có đúng grain và quan hệ cần thiết không? | Dedup, master, mapping, quy tắc amount/status, đối soát | Đã được phép thay bản serving |
| Công bố | Candidate cụ thể đã đáp ứng điều kiện của consumer chưa? | Snapshot, test results, completeness, lineage, output commit, quyền chuyển version | Mọi candidate sau này cũng được duyệt |

Một rule có thể được kiểm tra ở nhiều lớp nhưng với mục tiêu khác:

- Kiểm tra event ID có mặt ngay khi thu thập để giữ định danh.
- Kiểm tra uniqueness sau ghép nhiều file/source để phát hiện giao lại.
- Kiểm tra grain của output trước công bố để ngăn join nhân hàng.

Không cần chờ đến công bố mới phát hiện lỗi parse vốn đã biết từ đầu. Cũng không nên ép bước thu thập khẳng định accuracy bằng chứng từ mà nó chưa có.

Gate đặt đúng phải giảm khả năng dữ liệu lỗi lan tới consumer mà vẫn giữ khả năng sửa và tái lập.

## 3. Gate không đồng nghĩa xóa dữ liệu

Một luồng minh họa:

```mermaid
flowchart TD
    S["Payload nguồn"] --> R["Lưu raw theo snapshot"]
    R --> I["Gate thu thập"]
    I -->|đọc được| T["Chuẩn hóa và biến đổi"]
    I -->|không đọc được| Q["Quarantine có lý do và tham chiếu raw"]
    T --> G["Gate biến đổi"]
    G -->|đạt theo record| C["Candidate riêng"]
    G -->|vi phạm| Q
    C --> P["Gate công bố đúng candidate"]
    P -->|đạt mọi điều kiện bắt buộc| U["Chuyển bản serving được duyệt"]
    P -->|chưa đạt| B["Giữ bản cũ và trạng thái BLOCKED"]
    Q --> F["Điều tra / bản sửa có version"]
    F --> R
```

Mũi tên bản sửa quay lại intake biểu diễn dữ liệu sửa được tiếp nhận thành snapshot mới, không phải chỉnh âm thầm raw cũ.

Lưu raw phục vụ truy nguyên không có nghĩa dữ liệu đó đã đạt chất lượng để dùng. Raw cũng không nhất thiết giữ mọi payload vô hạn: quyền, retention và chính sách dữ liệu của môi trường vẫn áp dụng.

Nếu payload không thể tiếp nhận an toàn theo hợp đồng kỹ thuật, có thể từ chối ở ranh giới giao thức. Cần ghi receipt/error đủ để producer biết điều gì xảy ra. Không tuyên bố đã lưu bền vững khi storage chưa xác nhận.

Một batch được lưu raw thành công nhưng có dòng parse lỗi phải có trạng thái khác batch hoàn toàn hợp lệ. Receipt của thu thập không được dùng thay approval công bố.

## 4. Hợp đồng của một gate

Một gate có thể review cần đủ:

| Thành phần | Câu hỏi |
|---|---|
| Consumer và mục tiêu | Quyết định sử dụng nào được bảo vệ? |
| Đối tượng | Row, file, partition, snapshot hay toàn sản phẩm? |
| Grain | Một hàng biểu diễn điều gì? |
| Scope | Khoảng thời gian, tenant, source và version nào? |
| Rules bắt buộc | Những điều kiện nào không được thiếu? |
| Numerator/denominator | Đếm lỗi trên population nào? |
| Reference | Master/manifest/chứng cứ nào, version nào? |
| Policy | Block, quarantine, warn hay observe? |
| UNKNOWN | Khi đo không được thì quyết định ra sao? |
| Evidence | Kết quả gắn với bytes/snapshot nào? |
| Hành động | Ai thực thi việc cho qua/chặn và ở đâu? |
| Phục hồi | Retry, sửa, replay và hết hạn ngoại lệ thế nào? |

Một boolean `quality_passed=true` ở cấp dataset thường quá yếu. Không biết nó thuộc partition nào, snapshot nào, bao gồm rule nào và còn có hiệu lực không.

Rule version khác với code version của phép biến đổi. Hai thứ cùng cần lưu nếu logic kiểm tra và logic tạo dữ liệu thay đổi độc lập.

Threshold là quyết định theo nhu cầu. Không tăng threshold chỉ để một batch hiện tại đi qua mà không ghi nhận thay đổi policy và tác động consumer.

## 5. Kết quả đo và hành động gate

| Kết quả đo | Ý nghĩa | Quyết định minh họa |
|---|---|---|
| PASS | Đã đo đúng scope và đạt rule | Có thể xét các rule khác |
| FAIL | Đã đo và vi phạm | Chặn hoặc cách ly theo policy |
| UNKNOWN | Thiếu bằng chứng/lỗi hệ đo | Chặn khi bằng chứng đó bắt buộc |
| NOT_APPLICABLE | Rule không áp dụng theo hợp đồng | Chỉ chấp nhận khi lý do đã được định nghĩa |

Nếu query kiểm tra timeout, không trả “0 lỗi” vì không có result. Nếu reference chưa sẵn sàng, không coi mọi foreign key là hợp lệ. Nếu test bị skip do upstream fail, nó không phải PASS.

Hành động cũng có nhiều mức:

- **Block toàn phạm vi:** không cho một partition/batch tiếp tục hoặc công bố.
- **Quarantine theo row:** tách dòng lỗi, cho phần còn lại vào candidate nếu policy cho phép.
- **Warn:** ghi metric/cảnh báo nhưng không chặn trong scope được duyệt.
- **Observe:** thu thập bằng chứng trước khi dùng rule để quyết định.

Quarantine có thể đi kèm block sản phẩm đầy đủ. Một báo cáo chốt yêu cầu đủ expected events không được công bố đầy đủ chỉ vì các dòng đã chọn đều sạch.

Không trung bình số rule PASS để bù một điều kiện bắt buộc FAIL. Mười kiểm tra định dạng đạt không bù được việc mất một nguồn doanh thu bắt buộc.

## 6. Gate tại thu thập: nhận đúng, giữ bằng chứng

Các kiểm tra phù hợp có thể gồm:

| Rule | Đối tượng | Hành động khi không đạt |
|---|---|---|
| Encoding/format đọc được | File/message | Giữ receipt và raw nếu chính sách cho phép; từ chối parse |
| Schema/version được hỗ trợ | Payload/batch | Chặn route hoặc quarantine |
| Key bắt buộc hiện diện | Row/event | Cách ly để không tạo bản ghi vô danh |
| Kiểu số/thời gian parse được | Field/row | Không tự điền 0/giờ hiện tại |
| Event nằm trong scope khai báo | Row/partition | Cách ly hoặc route đúng kỳ theo contract |
| Checksum/manifest khớp | File/batch | Không cho candidate đọc payload không xác định |
| Receipt và offset | Luồng nhận | Chỉ xác nhận theo bảo đảm lưu trữ thực tế |

Đối với streaming, ack trước khi payload được lưu có thể làm mất dữ liệu khi collector chết. Cách ack/checkpoint phụ thuộc source/sink; không có một thứ tự generic đúng cho mọi connector.

Không dùng gate thu thập làm phép sửa dữ liệu không có chứng cứ. Cast thất bại thành NULL rồi không đếm NULL làm mất dấu lỗi; biến amount lỗi thành 0 có thể tạo tổng sai mà test kiểu số vẫn đạt.

Một record bị reject cần giữ được vị trí: source, file/offset/line, snapshot, rule và lý do. Chỉ ghi “invalid row” không đủ để producer sửa đúng dòng.

## 7. Gate tại biến đổi: đúng grain và đúng quan hệ

Ở lớp này đã có schema và tham chiếu đủ để kiểm tra sâu hơn:

- Exact duplicate và duplicate xung đột.
- Khóa đầu ra có đúng grain.
- Join có tạo cardinality ngoài hợp đồng không.
- Master có version/effective time phù hợp không.
- Domain/status và amount có nhất quán không.
- Đơn vị, currency và timezone có được chuẩn hóa đúng không.
- Số hàng/khóa/giá trị có đối soát qua từng bước.
- Dòng bị loại hoặc quarantine có còn được giải thích trong population.

Không áp `dropDuplicates(event_id)` rồi mặc định mọi duplicate là giao lại hợp lệ. Nếu cùng ID khác amount, cần policy conflict; chọn ngẫu nhiên một bản có thể làm báo cáo không tái lập.

Không coi một phép INNER JOIN thành công là relationship check. Record không match có thể bị loại khỏi output trước khi test nhìn thấy. Đếm unmatched ở đầu vào của join và kiểm tra sự bảo toàn grain.

Candidate nên được tạo ở vùng chưa được consumer đọc như bản đã duyệt. Test sau khi đã ghi đè bảng serving có thể phát hiện lỗi nhưng gate công bố đã diễn ra quá muộn.

## 8. Gate tại công bố: xác nhận đúng bản sẽ dùng

Trước khi chuyển output cho consumer, cần xác nhận:

```text
đúng product/partition/revision
AND đúng snapshot đầu vào và reference
AND đúng code/contract version
AND mọi rule bắt buộc có kết quả chấp nhận được
AND completeness/reconciliation đạt theo consumer
AND candidate thực tế khớp bằng chứng đã kiểm tra
AND sink đã commit output hợp lệ
AND còn quyền công bố revision này
```

Một lỗi thường gặp:

```text
test candidate A -> PASS
candidate bị thay thành B
publisher đọc "latest" -> công bố B
```

Gate cần gắn evidence với snapshot ID hoặc fingerprint nội dung bất biến. Publisher phải công bố **đúng candidate đã được đánh giá**, không chỉ hỏi dataset có từng pass hay chưa.

Fingerprint không tự bảo vệ trước tác nhân có thể sửa cả candidate và evidence. Nó hỗ trợ kiểm tra đồng nhất trong một ranh giới tin cậy; hệ thật cần quyền truy cập, provenance và cơ chế commit phù hợp.

Công bố cũng phải chống attempt cũ ghi đè bản mới. Kiểm tra revision/epoch hoặc compare-and-swap con trỏ trong transaction có thể là một phần giải pháp. Không chỉ “ai chạy xong sau thì thắng”.

## 9. Tình huống: ba gate trên một batch đơn hàng

Fixture tự đặt cho partition `2025-09-01` UTC. Expected registry có E1–E6; control total độc lập của đợt đã chốt là **180 VND**.

Mỗi dòng raw có sáu trường:

```text
event_id|customer_id|status|currency|amount|event_at
```

Snapshot đầu `orders-received-r1`:

```text
E1|C1|PAID|VND|100|2025-09-01T01:00:00Z
E2|C2|PAID|VND|50|2025-09-01T02:00:00Z
E2|C2|PAID|VND|50|2025-09-01T02:00:00Z
E3|C1|PAID|VND|oops|2025-09-01T03:00:00Z
E4|C9|PAID|VND|40|2025-09-01T04:00:00Z
E5|C2|REFUNDED|VND|30|2025-09-01T05:00:00Z
E6|C1|PAID|VND|0|2025-09-01T06:00:00Z
```

Hợp đồng:

| Thành phần | Quy ước |
|---|---|
| Master | C1, C2 trong `customers-v1` |
| Event key | event_id trong một partition |
| Domain status | PAID, REFUNDED |
| Domain currency | VND cho sản phẩm này |
| Dấu amount | PAID ≥0; REFUNDED ≤0 |
| Duplicate | Cùng key và toàn business payload thì loại hàng dư |
| Duplicate xung đột | Cách ly toàn nhóm của key, chặn công bố |
| Intake | Parse số nguyên/timestamp, đủ cấu trúc/key và đúng ngày |
| Transform | Kiểm tra master, domain, dấu amount, uniqueness |
| Publication | Bản đầy đủ: đúng E1–E6, không quarantine/conflict, control total180 |
| Mức0 | Amount0 là giá trị hợp lệ, không đồng nghĩa thiếu |
| Partial release | Không cho phép dưới tên sản phẩm đầy đủ trong bài |

Snapshot r1 được xử lý:

| Lớp | Kết quả |
|---|---|
| Intake | 7 raw; 6 typed rows; quarantine1 dòng E3 do amount không parse |
| Transform | Loại1 duplicate E2; quarantine E4 vì C9, E5 vì dấu amount |
| Candidate chẩn đoán | E1=100, E2=50, E6=0; 3 rows, tổng150 |
| Publication | BLOCKED: thiếu E3/E4/E5, còn quarantine, tổng không khớp180 |

Ba hàng candidate đều sạch theo rule biến đổi nhưng không đủ population để công bố sản phẩm đầy đủ.

Bản sửa `orders-received-r2`:

- E3 amount được producer sửa thành20.
- E4 customer được xác nhận/sửa thànhC1.
- E5 refund amount được xác nhận/sửa thành-30.
- Các dòng khác giữ nguyên, vẫn có một lần giao lại E2.

Sau bản sửa: 7 raw, 6 unique accepted, 1 duplicate dư, không quarantine, tổng180. Raw r1 vẫn được giữ để truy nguyên.

Các phép sửa là dữ kiện của fixture do source xác nhận. Pipeline không được tự đoán `oops=20`, `C9=C1` hoặc đảo dấu chỉ để test qua.

## 10. Cân bằng dòng và ranh giới quarantine

Fixture dùng các nhóm loại trừ nhau:

```text
raw rows
= accepted candidate rows
+ exact duplicate excess
+ intake rejected rows
+ transform rejected rows
```

Với r1:

```text
7 = 3 + 1 + 1 + 2
```

Với r2:

```text
7 = 6 + 1 + 0 + 0
```

Nếu duplicate xung đột xuất hiện, mã tham chiếu xếp mọi dòng thuộc nhóm đó vào transform rejected, không đồng thời cộng chúng vào duplicate excess. Một thiết kế khác có thể dùng nhóm riêng, nhưng tổng phải được định nghĩa không chồng lấn.

Cân bằng dòng không chứng minh mọi expected event đã có. Một batch có thể nhận đầy đủ số raw đã gửi nhưng producer chưa gửi E6; vì vậy publication còn cần registry độc lập.

Quarantine record tối thiểu nên có:

```text
raw snapshot và vị trí dòng/file/offset
gate/rule version
reason code
event key nếu đọc được
thời điểm đánh giá
run/code/reference version
trạng thái điều tra và người sở hữu
```

Không chỉ lưu payload đã biến đổi vì có thể mất thông tin cần sửa. Cũng không sao chép toàn bộ dữ liệu nhạy cảm vào log mở rộng nếu chỉ cần tham chiếu raw.

Quarantine không được tự append lại vào accepted mỗi lần retry. Lần sửa có snapshot/revision riêng, được chạy lại các gate có liên quan và lưu lineage từ bản cũ đến bản mới.

## 11. Mô hình Python tự chứa

Người học có thể lưu toàn khối thành `three_quality_gates.py`, tự chạy bằng Python3.11. Mã không cần dbt, Spark hoặc database; nó biểu diễn ba ranh giới và điểm công bố trong một tiến trình.

Các cấu trúc Candidate/Event bất biến giúp minh họa gắn bằng chứng với nội dung. Fingerprint không phải chữ ký an ninh và bộ nhớ không phải kho công bố production.

```python
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
import hashlib
import json
import re


PRODUCT = "daily_orders"
PARTITION = "2025-09-01"
CODE_VERSION = "orders-transform-v1"
CONTRACT_VERSION = "orders-release-v1"
MASTER = frozenset({"C1", "C2"})
EXPECTED_IDS = frozenset(f"E{i}" for i in range(1, 7))
CONTROL_TOTAL = 180
START = datetime(2025, 9, 1, tzinfo=UTC)
END = START + timedelta(days=1)
REQUIRED_CHECKS = (
    "intake_no_reject",
    "transform_no_reject",
    "no_conflicting_keys",
    "exact_expected_keys",
    "row_balance",
    "control_total",
    "policy_bindings",
)

BAD_RAW = (
    "E1|C1|PAID|VND|100|2025-09-01T01:00:00Z",
    "E2|C2|PAID|VND|50|2025-09-01T02:00:00Z",
    "E2|C2|PAID|VND|50|2025-09-01T02:00:00Z",
    "E3|C1|PAID|VND|oops|2025-09-01T03:00:00Z",
    "E4|C9|PAID|VND|40|2025-09-01T04:00:00Z",
    "E5|C2|REFUNDED|VND|30|2025-09-01T05:00:00Z",
    "E6|C1|PAID|VND|0|2025-09-01T06:00:00Z",
)
FIXED_RAW = (
    BAD_RAW[0], BAD_RAW[1], BAD_RAW[2],
    "E3|C1|PAID|VND|20|2025-09-01T03:00:00Z",
    "E4|C1|PAID|VND|40|2025-09-01T04:00:00Z",
    "E5|C2|REFUNDED|VND|-30|2025-09-01T05:00:00Z",
    BAD_RAW[6],
)


def digest(value) -> str:
    content = json.dumps(
        value, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


REFERENCE_HASH = digest({
    "customer_master_version": "customers-v1",
    "customer_ids": sorted(MASTER),
})
POLICY_HASH = digest({
    "contract": CONTRACT_VERSION,
    "product": PRODUCT,
    "partition": PARTITION,
    "code": CODE_VERSION,
    "reference_hash": REFERENCE_HASH,
    "expected_ids": sorted(EXPECTED_IDS),
    "control_total_vnd": CONTROL_TOTAL,
    "partial_release": False,
    "required_checks": REQUIRED_CHECKS,
})


@dataclass(frozen=True)
class Event:
    event_id: str
    customer_id: str
    status: str
    currency: str
    amount: int
    event_at: str


@dataclass(frozen=True)
class Rejection:
    line: int
    gate: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Candidate:
    product: str
    partition: str
    source_snapshot: str
    raw_sha256: str
    reference_hash: str
    code_version: str
    contract_version: str
    raw_count: int
    duplicate_excess: int
    intake_rejected: tuple[Rejection, ...]
    transform_rejected: tuple[Rejection, ...]
    conflicting_keys: tuple[str, ...]
    events: tuple[Event, ...]


@dataclass(frozen=True)
class Evidence:
    candidate_sha256: str
    policy_sha256: str
    checks: tuple[tuple[str, str], ...]


class GateBlocked(RuntimeError):
    pass


def intake(raw: tuple[str, ...]):
    accepted: list[tuple[int, Event]] = []
    rejected: list[Rejection] = []
    for number, line in enumerate(raw, start=1):
        fields = line.split("|")
        reason = None
        event = None
        if len(fields) != 6:
            reason = "FIELD_COUNT"
        else:
            event_id, customer_id, status, currency, amount_text, event_text = fields
            if not event_id.strip():
                reason = "MISSING_EVENT_ID"
            elif re.fullmatch(r"-?[0-9]+", amount_text) is None:
                reason = "AMOUNT_PARSE"
            else:
                try:
                    stamp = datetime.fromisoformat(
                        event_text.replace("Z", "+00:00")
                    )
                    if stamp.tzinfo is None or stamp.utcoffset() is None:
                        reason = "TIMESTAMP_OFFSET_REQUIRED"
                    elif not START <= stamp < END:
                        reason = "OUTSIDE_PARTITION"
                    else:
                        event = Event(
                            event_id, customer_id, status, currency,
                            int(amount_text), stamp.astimezone(UTC).isoformat(),
                        )
                except ValueError:
                    reason = "TIMESTAMP_PARSE"
        if reason is not None:
            rejected.append(Rejection(number, "intake", (reason,)))
        else:
            if event is None:
                raise AssertionError("Parser did not return a result")
            accepted.append((number, event))
    return accepted, tuple(rejected)


def transform(snapshot: str, raw: tuple[str, ...]) -> Candidate:
    typed, intake_rejected = intake(raw)
    groups: dict[str, list[tuple[int, Event]]] = {}
    for number, event in typed:
        groups.setdefault(event.event_id, []).append((number, event))

    accepted: list[Event] = []
    rejected: list[Rejection] = []
    conflicting: list[str] = []
    duplicate_excess = 0
    for event_id, deliveries in sorted(groups.items()):
        if len({event for _, event in deliveries}) != 1:
            conflicting.append(event_id)
            rejected.extend(
                Rejection(number, "transform", ("CONFLICTING_EVENT_ID",))
                for number, _ in deliveries
            )
            continue

        duplicate_excess += len(deliveries) - 1
        number, event = deliveries[0]
        reasons = []
        if not event.customer_id or event.customer_id not in MASTER:
            reasons.append("CUSTOMER_REFERENCE")
        if event.currency != "VND":
            reasons.append("CURRENCY_DOMAIN")
        if event.status not in {"PAID", "REFUNDED"}:
            reasons.append("STATUS_DOMAIN")
        if (
            event.status == "PAID" and event.amount < 0
        ) or (
            event.status == "REFUNDED" and event.amount > 0
        ):
            reasons.append("STATUS_AMOUNT_SIGN")
        if reasons:
            rejected.append(Rejection(number, "transform", tuple(reasons)))
        else:
            accepted.append(event)

    return Candidate(
        product=PRODUCT,
        partition=PARTITION,
        source_snapshot=snapshot,
        raw_sha256=digest(raw),
        reference_hash=REFERENCE_HASH,
        code_version=CODE_VERSION,
        contract_version=CONTRACT_VERSION,
        raw_count=len(raw),
        duplicate_excess=duplicate_excess,
        intake_rejected=intake_rejected,
        transform_rejected=tuple(rejected),
        conflicting_keys=tuple(conflicting),
        events=tuple(accepted),
    )


def assess(candidate: Candidate, *, measurement_ok: bool = True) -> Evidence:
    fingerprint = digest(asdict(candidate))
    if not measurement_ok:
        return Evidence(
            fingerprint, POLICY_HASH,
            tuple((name, "UNKNOWN") for name in REQUIRED_CHECKS),
        )

    ids = [event.event_id for event in candidate.events]
    conditions = {
        "intake_no_reject": not candidate.intake_rejected,
        "transform_no_reject": not candidate.transform_rejected,
        "no_conflicting_keys": not candidate.conflicting_keys,
        "exact_expected_keys": (
            set(ids) == EXPECTED_IDS and len(ids) == len(set(ids))
        ),
        "row_balance": candidate.raw_count == (
            len(candidate.events) + candidate.duplicate_excess
            + len(candidate.intake_rejected)
            + len(candidate.transform_rejected)
        ),
        "control_total": (
            all(event.currency == "VND" for event in candidate.events)
            and sum(event.amount for event in candidate.events) == CONTROL_TOTAL
        ),
        "policy_bindings": (
            candidate.product == PRODUCT
            and candidate.partition == PARTITION
            and candidate.code_version == CODE_VERSION
            and candidate.contract_version == CONTRACT_VERSION
            and candidate.reference_hash == REFERENCE_HASH
        ),
    }
    return Evidence(
        fingerprint, POLICY_HASH,
        tuple(
            (name, "PASS" if conditions[name] else "FAIL")
            for name in REQUIRED_CHECKS
        ),
    )


class MemoryPublisher:
    def __init__(self) -> None:
        self.current: str | None = None
        self.releases: dict[str, tuple[int, Candidate]] = {}

    def publish(
        self,
        candidate: Candidate,
        evidence: Evidence,
        *,
        revision: int,
        expected_current: str | None,
    ) -> str:
        if revision <= 0:
            raise GateBlocked("Invalid publication revision")
        if evidence.candidate_sha256 != digest(asdict(candidate)):
            raise GateBlocked("Evidence belongs to different candidate content")
        if evidence.policy_sha256 != POLICY_HASH:
            raise GateBlocked("Policy version is not approved")
        checks = dict(evidence.checks)
        if (
            set(checks) != set(REQUIRED_CHECKS)
            or len(evidence.checks) != len(REQUIRED_CHECKS)
            or any(checks[name] != "PASS" for name in REQUIRED_CHECKS)
        ):
            raise GateBlocked("Mandatory checks are missing or not PASS")

        release_id = digest({
            "candidate": evidence.candidate_sha256,
            "policy": POLICY_HASH,
            "revision": revision,
        })
        if release_id == self.current:
            return "IDEMPOTENT_REPLAY"
        if expected_current != self.current:
            raise GateBlocked("Publication pointer changed; evaluate again")
        if self.current is not None:
            current_revision = self.releases[self.current][0]
            if revision <= current_revision:
                raise GateBlocked("An older revision cannot replace current")
        if release_id in self.releases:
            raise GateBlocked("Do not reactivate a historical release implicitly")

        # In-memory illustration only; a real sink needs an atomic commit.
        self.releases[release_id] = (revision, candidate)
        self.current = release_id
        return "PUBLISHED"


def expect_block(operation) -> None:
    try:
        operation()
    except GateBlocked:
        return
    raise AssertionError("Expected publication to be blocked")


def main() -> None:
    publisher = MemoryPublisher()

    bad = transform("orders-received-r1", BAD_RAW)
    bad_evidence = assess(bad)
    assert len(bad.events) == 3
    assert sum(event.amount for event in bad.events) == 150
    assert len(bad.intake_rejected) == 1
    assert len(bad.transform_rejected) == 2
    assert bad.duplicate_excess == 1
    assert dict(bad_evidence.checks)["row_balance"] == "PASS"
    expect_block(lambda: publisher.publish(
        bad, bad_evidence, revision=1, expected_current=None
    ))
    assert publisher.current is None

    fixed = transform("orders-received-r2", FIXED_RAW)
    fixed_evidence = assess(fixed)
    assert len(fixed.events) == 6
    assert sum(event.amount for event in fixed.events) == 180
    assert all(state == "PASS" for _, state in fixed_evidence.checks)
    assert publisher.publish(
        fixed, fixed_evidence, revision=2, expected_current=None
    ) == "PUBLISHED"
    current = publisher.current
    assert publisher.publish(
        fixed, fixed_evidence, revision=2, expected_current=None
    ) == "IDEMPOTENT_REPLAY"
    assert len(publisher.releases) == 1

    changed = replace(
        fixed,
        events=(replace(fixed.events[0], amount=101),) + fixed.events[1:],
    )
    expect_block(lambda: publisher.publish(
        changed, fixed_evidence, revision=3, expected_current=current
    ))
    unknown = assess(fixed, measurement_ok=False)
    expect_block(lambda: publisher.publish(
        fixed, unknown, revision=3, expected_current=current
    ))
    expect_block(lambda: publisher.publish(
        fixed, fixed_evidence, revision=3, expected_current=None
    ))
    assert publisher.current == current

    print("r1: raw=7 candidate=3 duplicate=1 intake_reject=1 transform_reject=2")
    print("r1: publication=BLOCKED candidate_total=150")
    print("r2: raw=7 candidate=6 duplicate=1 rejected=0 total=180")
    print("r2: publication=PUBLISHED replay=IDEMPOTENT_REPLAY")
    print("changed_candidate=BLOCKED unknown=BLOCKED stale_pointer=BLOCKED")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng để tự đối chiếu:

```text
r1: raw=7 candidate=3 duplicate=1 intake_reject=1 transform_reject=2
r1: publication=BLOCKED candidate_total=150
r2: raw=7 candidate=6 duplicate=1 rejected=0 total=180
r2: publication=PUBLISHED replay=IDEMPOTENT_REPLAY
changed_candidate=BLOCKED unknown=BLOCKED stale_pointer=BLOCKED
```

Mã không thực hiện công bố bên ngoài. Các thao tác dict không là transaction phân tán hoặc khóa giữa nhiều publisher. Publication gate ở đây minh họa hợp đồng mà sink thật phải cưỡng chế.

## 12. Đọc mô hình theo từng bảo đảm

### Intake không che lỗi bằng giá trị mặc định

E3 không parse amount được nên có reason `AMOUNT_PARSE` và vị trí dòng4. Nó không được thay bằng0 hoặc bỏ khỏi raw count.

Mã không lưu riêng raw vào disk vì fixture ở trong bộ nhớ; `raw_sha256` gắn candidate với raw tuple. Triển khai thật phải có raw snapshot/receipt bền vững trước khi dùng tham chiếu đó cho replay.

### Transform không chọn một duplicate xung đột tùy ý

Các event cùng key được so toàn payload chuẩn hóa. Giao lại cùng nội dung bị đếm là duplicate excess; các bản khác nhau cùng key bị cách ly toàn nhóm.

Cách phân loại này giữ cân bằng dòng. Nó không giải quyết nhiều version hợp lệ của một entity; nếu source là change log, cần thêm version/effective time vào contract và thuật toán.

### Candidate sạch theo row vẫn có thể bị chặn

R1 có3 accepted events, không có rule row nào đang fail trong chính3 hàng đó. Nhưng publication kiểm tra population, quarantine và control total nên chặn.

Một gate chỉ chạy not-null/validity trên candidate sau lọc có thể bỏ sót đúng ba event E3/E4/E5 mà consumer cần.

### Evidence gắn với nội dung và policy

Sau khi assess r2, ví dụ thay E1 thành101 nhưng giữ evidence cũ. Publisher từ chối vì fingerprint khác, trước khi coi test cũ là approval.

Hash chứa metadata nguồn, reference, code/contract và accepted/rejected evidence của candidate. Nếu một tham số thực thi quan trọng nằm ngoài fingerprint, triển khai thật phải bổ sung nó hoặc dùng snapshot identity đáng tin của sink.

### Replay giữ trạng thái nghiệp vụ

Replay r2 cùng revision trả `IDEMPOTENT_REPLAY`; số release không tăng. Checksum hoặc release key ổn định khác với run ID của attempt.

Nếu một bản mới đã thay con trỏ, replay bản lịch sử không tự được phép đưa current trở lại bản cũ. Phải có quyết định phục hồi/rollback riêng và revision phù hợp.

### Control total không chứng minh mọi amount chính xác

E1 tăng1 và E2 giảm1 có thể giữ total180. Expected keys và total đều khớp nhưng từng amount vẫn sai.

Mô hình kiểm tra cấu trúc/nghiệp vụ và đối soát total của fixture, chưa kiểm tra accuracy từng event bằng chứng từ độc lập. Không mở rộng kết luận thành “đã xác minh mọi trường đúng thực tế”.

## 13. Thực thi gate bằng dbt

dbt data tests mô tả assertion bằng query trả dòng vi phạm. Không có dòng vi phạm là đạt assertion đó trong scope đã query. Test không tự sửa dữ liệu, cách ly hoặc thay quyền công bố. [Tài liệu dbt về data tests](https://docs.getdbt.com/docs/build/data-tests).

Ví dụ singular test trên model đã được tạo ở **candidate schema**:

```sql
{{ config(severity='error', store_failures=true) }}

select
    event_id,
    status,
    amount
from {{ ref('orders_candidate') }}
where status is null
   or status not in ('PAID', 'REFUNDED')
   or amount is null
   or (status = 'PAID' and amount < 0)
   or (status = 'REFUNDED' and amount > 0)
```

NULL được xử lý tường minh. `status not in (...)` đơn lẻ không chọn NULL theo logic ba giá trị SQL.

Một test membership phải kiểm tra cả chiều expected thiếu và chiều candidate ngoài phạm vi; chỉ so count không đủ. Một test balance phải đọc cả quarantine/duplicate metrics, không chỉ model đã lọc.

`dbt build` xử lý các resource được chọn theo DAG; error test có thể làm downstream được chọn bị skip, còn warn có hành vi khác. Selection và cấu trúc dependency ảnh hưởng những node thực sự được chạy/chặn. [Tài liệu dbt build](https://docs.getdbt.com/reference/commands/build).

Do đó cần:

1. Đặt model vào schema/version candidate mà consumer chưa dùng như bản approved.
2. Chọn đúng model, tests và dependencies theo hợp đồng.
3. Chạy build/tests trong môi trường/adapter đã chốt version.
4. Thu artifact và kiểm tra đủ required test IDs.
5. Publication task xác nhận kết quả thuộc đúng candidate.
6. Chỉ sau đó chuyển con trỏ hoặc copy/commit vào serving theo sink contract.

Một lệnh build thành công không tự là transaction công bố toàn project. Model upstream có thể đã được materialize trước một test sau đó thất bại. Nếu model đó chính là bảng serving mà consumer đang đọc, quality gate đã phát hiện quá muộn.

Severity `warn` không tự thành error theo mặc định; warning cũng có thể được nâng thành error bằng cấu hình/flag. Chính sách release phải biết cấu hình thực và không hiểu mọi warning là PASS bắt buộc. [Tham chiếu dbt severity và thresholds](https://docs.getdbt.com/reference/resource-configs/severity).

Không cấu hình mọi test thành warn chỉ để DAG tiếp tục. Nếu consumer cho phép một warning cụ thể, ghi rõ rule và điều kiện ngoại lệ thay vì miễn toàn bộ gate.

## 14. Artifact kiểm tra là bằng chứng có phạm vi

Với dbt, `run_results.json` chứa kết quả invocation và các node được thực thi, liên kết qua unique ID với manifest. Những lần chọn scope khác nhau có thể có artifact khác nhau. Publisher phải đối chiếu với danh sách required rules, không chỉ thấy một file mang tên run results. [Tài liệu dbt run results artifact](https://docs.getdbt.com/reference/artifacts/run-results-json).

Ví dụ cần phân biệt:

```text
required tests = {unique_key, exact_expected_keys, refund_sign}
observed PASS  = {unique_key, refund_sign}
```

Test exact_expected_keys bị thiếu. Không có FAIL trong observed không có nghĩa gate đủ.

Khi task chạy song song, tránh nhiều invocation cùng ghi đè một thư mục artifact chung rồi publisher đọc “file mới nhất”. Lưu theo invocation/candidate và ghi binding trong manifest release.

Nếu bật `store_failures`, dbt có thể lưu dòng test fail; kết quả của cùng test thay thế các lỗi lần trước theo cấu hình, không mặc nhiên tạo một lịch sử quarantine bất biến. Cần lưu phiên bản/retention và quyền nếu dùng nó làm bằng chứng sự cố. [Tài liệu dbt store_failures](https://docs.getdbt.com/reference/resource-configs/store_failures).

Bảng failing rows của một test không tự là quarantine có giao thức replay. Có thể cùng một event xuất hiện trong nhiều test failures; nếu cộng các bảng lỗi để đếm record bị loại sẽ dễ đếm trùng.

Cần có một model hoặc registry quyết định record disposition với reason codes rõ, và giữ phép đo riêng theo rule.

## 15. Ánh xạ sang Spark mà không làm mất dòng lỗi

Một thiết kế Spark theo các pha:

```text
read raw snapshot với schema/parse policy rõ
    -> tạo trường kết quả parse và reason
    -> ghi rejected records với raw reference
    -> chọn typed rows
    -> phát hiện exact duplicate/conflict
    -> join reference snapshot và kiểm tra cardinality
    -> tạo candidate snapshot bất biến
    -> đo/check candidate và đối soát population
    -> publication gate dùng đúng snapshot này
```

Không dùng `dropna()` như toàn bộ quality gate. Nó có thể xóa record mà không giữ reason hoặc expected population.

Nếu cast tạo NULL, cần đếm input parse failure trước khi filter. Với số lớn/decimal, cần kiểm tra precision/scale/overflow theo engine và hợp đồng amount. Fixture dùng integer để tránh bài toán rounding/currency conversion không được định nghĩa.

Một fragment batch PySpark3.5.7 có thể đo tại điểm một DataFrame đã chuẩn hóa:

```python
from pyspark.sql import Observation, functions as F

# typed_candidate must already represent one immutable candidate snapshot.
observation = Observation("candidate_rows")
observed = typed_candidate.observe(
    observation,
    F.count(F.lit(1)).alias("row_count"),
    F.sum(
        F.when(F.col("event_id").isNull(), F.lit(1)).otherwise(F.lit(0))
    ).alias("missing_event_id"),
)

# An action is needed for this illustrative batch observation.
observed.count()
metrics = observation.get
```

Fragment giả định `typed_candidate` và session đã có. Metrics chỉ áp dụng cho dữ liệu đi qua điểm observe; không bao gồm những dòng đã bị filter trước đó. Spark mô tả observe tính aggregate khi query đạt completion point. [API DataFrame.observe của Spark3.5.7](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.observe.html).

Mã fragment chỉ quan sát, chưa chặn hoặc công bố. Cần quyết định gate từ metrics, rule set và evidence, rồi dùng output snapshot đã được kiểm tra.

Nếu một count chạy trên source mutable rồi write chạy lại source sau đó, hai action có thể đọc nội dung khác. Cache cũng chưa phải giao thức snapshot bền vững qua mọi lỗi. Chốt input/candidate version và kiểm tra đúng output trước khi chuyển serving.

Đối với streaming, mỗi micro-batch/checkpoint có phạm vi riêng. Một row-level rule có thể áp ngay, còn completeness cấp ngày cần cutoff/manifest và adjustment policy. Không chặn vô hạn state của luồng chỉ vì một điều kiện chỉ có thể kết luận sau lúc chốt ngày.

## 16. Điều phối gate trong Airflow hoặc công cụ tương đương

Graph hợp đồng:

```text
capture_raw
    -> intake_disposition
    -> transform_candidate
    -> assess_candidate
    -> approve_release
    -> commit_publication
    -> verify_serving
```

Một nhánh điều tra/cảnh báo có thể chạy khi có lỗi. Nó không được vô tình làm publisher chạy dù approval thất bại.

Cần kiểm tra:

- Task nào trả descriptor immutable, task nào tạo dữ liệu?
- Khi một test skip hoặc lỗi query, approval nhận trạng thái gì?
- Retry assess có đánh giá đúng snapshot hay lại đọc latest?
- Retry publication có cùng release key và target partition không?
- Task cleanup chạy sau failure có làm mất candidate/quarantine cần điều tra không?
- Workflow success có thật sự gắn với publication đã verify không?

Airflow xác định trạng thái DagRun dựa trên các leaf task. Một leaf dùng `all_done` rồi success có thể làm trạng thái tổng gây hiểu nhầm khi upstream lỗi. Không dùng màu tổng của DAG làm bằng chứng gate đã pass. [Tài liệu Airflow3.4.1 về DagRun status](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/dag-run.html#dag-run-status).

Một task thông báo/cleanup có thể dùng trigger rule phù hợp mục đích của nó. Publisher vẫn phải kiểm tra approval record, required checks và candidate binding tại ranh giới ghi.

Khi gọi remote Spark/dbt job, lỗi observer khác lỗi phép kiểm tra. Không có result vì mạng lỗi phải là UNKNOWN/ERROR kỹ thuật, không phải zero failures. Giữ remote job ID để retry việc theo dõi thay vì gửi thêm job không kiểm soát.

## 17. Commit công bố và lỗi giữa chừng

Một giao thức công bố thường cần hai pha logic:

1. Ghi output/candidate version bất biến, kiểm tra output đó.
2. Chuyển con trỏ hoặc commit version được consumer đọc.

Nếu sink là PostgreSQL và pointer/evidence cùng database, có thể dùng một transaction cho metadata release cùng thao tác công bố phù hợp. Transaction có ngữ nghĩa all-or-nothing và không để session khác thấy các thay đổi chưa commit. [Tài liệu PostgreSQL16 về transactions](https://www.postgresql.org/docs/16/tutorial-transactions.html).

Pseudocode, chưa phải SQL service chạy hoàn chỉnh:

```text
BEGIN
    khóa publication pointer của product/partition
    đọc lại revision hiện tại và quyền công bố
    xác nhận required evidence cho candidate version này
    xác nhận candidate đã commit và không thể bị writer khác sửa
    nếu cùng release đã current:
        trả idempotent replay
    nếu expected pointer khác current:
        từ chối, yêu cầu đánh giá xung đột
    nếu revision không được phép:
        từ chối
    ghi release record và chuyển pointer
COMMIT
```

Pointer/evidence nằm ở database không làm việc ghi hàng nghìn object ở một hệ khác tự tham gia transaction đó. Có thể chuẩn bị immutable data trước rồi commit pointer sau; cần đảm bảo consumer chỉ đọc object được pointer đã commit tham chiếu.

Các điểm lỗi:

| Điểm lỗi | Hệ quả cần xử lý |
|---|---|
| Trước output commit | Không công bố; dọn/giữ staging theo policy |
| Output commit, trước approval | Có candidate, consumer chưa được chuyển |
| Approval có, candidate bị thu hồi | Publisher phải từ chối hoặc yêu cầu đánh giá lại |
| Pointer đã commit, phản hồi bị mất | Retry tìm cùng release key, không append/tăng tổng |
| Thông báo publication bị mất | Đối soát release registry, không tạo bản mới chỉ để phát lại message |
| Verify serving lỗi | Điều tra bản công bố/caching/đường đọc; không giả rằng chưa có commit |

Consumer phải theo giao thức publication. Nếu nó trực tiếp quét mọi staging file trong bucket, một pointer được bảo vệ không ngăn nó dùng dữ liệu chưa được duyệt.

Một bản cũ còn tốt có thể tiếp tục được phục vụ khi bản mới blocked, nhưng cần hiển thị tuổi/partition/revision của bản cũ. “Giữ bản cũ” không cho phép gọi nó là dữ liệu mới đúng hạn.

## 18. Quarantine, bản sửa và replay

Một dòng bị cách ly chưa kết thúc vòng đời. Nó cần owner và trạng thái:

```text
DETECTED
    -> INVESTIGATING
    -> SOURCE_CORRECTED hoặc ACCEPTED_EXCEPTION hoặc NOT_IN_SCOPE
    -> REPROCESSED
    -> RESOLVED_WITH_EVIDENCE
```

Đây là quy ước minh họa, không phải các state bắt buộc của công cụ.

Với fixture:

| Dòng | Lý do | Nơi sửa hợp lệ | Bằng chứng khi xử lý lại |
|---|---|---|---|
| E3 | Amount không parse | Producer xác nhận20 trong snapshot r2 | Raw r1/r2, event key, correction reference |
| E4 | Customer không match master | Producer/reference owner xác nhậnC1 | Master snapshot và quyết định sửa linkage |
| E5 | Dấu amount mâu thuẫn status | Producer xác nhận refund-30 | Chứng cứ trạng thái/amount |
| E2 dư | Giao lại cùng payload | Dedup tự động theo hợp đồng | Raw count, duplicate excess và fingerprint |

Không sửa source snapshot r1 tại chỗ rồi giữ cùng ID. Nếu cần lưu bản điều chỉnh, dùng revision hoặc snapshot mới có lineage. Bản sửa phải được đánh giá lại tại các gate chịu ảnh hưởng.

Một lookup master mới có thể làm E4 match mà không đổi raw. Khi đó reference version thay đổi, evidence cũ không tự áp cho kết quả mới. Cần ghi rõ output nào dùng master nào.

Replay từ raw có thể là:

- Cùng code/reference để tái lập quyết định cũ.
- Code/reference mới để đánh giá lại theo hợp đồng mới.
- Một phạm vi key/partition được chấp thuận để phục hồi.

Ba trường hợp cần định danh khác nhau trong audit. Không gọi mọi lần chạy lại là cùng ý định nếu inputs hoặc policy đã đổi.

Quarantine có retention và quyền đọc riêng. Raw pointer hết hạn trong khi sự cố còn mở làm mất khả năng điều tra. Cần cân bằng retention với nhu cầu phục hồi và chính sách dữ liệu thực tế, không hứa lưu vô hạn.

## 19. Ngoại lệ và công bố tạm thời phải tường minh

Nếu consumer cần dữ liệu sớm dù chưa đầy đủ, có thể có sản phẩm/bản tạm:

```text
product = daily_orders_provisional
state = PROVISIONAL
scope = E1,E2,E6 trong snapshot r1
excluded = E3,E4,E5, có reason
expires_at = thời điểm phải đối soát lại
```

Đây là một quyết định khác với công bố `daily_orders` đầy đủ. Consumer cần hiểu sự khác biệt và không được dùng tổng150 như tổng đã chốt180.

Mô hình Python **không triển khai partial release**. Publisher của nó từ chối r1. Muốn thêm bản tạm phải tạo contract và rule set riêng, không sửa danh sách FAIL thành PASS.

Một ngoại lệ cụ thể nên có:

| Field | Mục đích |
|---|---|
| Product/consumer | Ngoại lệ được phép dùng ở đâu |
| Candidate/snapshot | Không miễn cho mọi bản tương lai |
| Rule và lý do | Bằng chứng nào chưa đạt/chưa có |
| Impact | Khóa/partition/đại lượng bị ảnh hưởng |
| Decision owner | Ai chịu trách nhiệm chấp nhận sử dụng |
| Điều kiện hạn chế | Consumer không được suy gì từ bản này |
| Thời hạn | Khi nào hết hiệu lực |
| Kế hoạch sửa | Bản thay thế và cách thông báo |

Không sửa tên severity toàn project chỉ để một release đi qua. Cũng không dùng “tạm thời” mà không có owner/thời hạn, vì nó có thể thành đường bỏ qua gate lâu dài.

Nếu một điều kiện không thể được miễn theo hợp đồng sản phẩm, gate phải tiếp tục chặn. Thời gian cạn không tự làm dữ liệu đầy đủ hoặc có giá trị chính xác hơn.

## 20. Ưu tiên rule và chi phí kiểm tra

Không phải mọi rule đều cần chạy toàn bộ ở mọi lớp. Chọn vị trí dựa trên:

- Khi nào có đủ bằng chứng để kết luận.
- Chi phí phát hiện sớm so với tác động nếu lỗi đi tiếp.
- Khả năng sửa và replay từ điểm đó.
- Chi phí scan/state/latency.
- Consumer nào bị ảnh hưởng.
- Rule có thể chạy trên metadata, mẫu hay toàn population.

Ví dụ phân bổ:

| Rule | Thu thập | Biến đổi | Công bố |
|---|---|---|---|
| Payload parse | Chặn/cách ly ngay | Xác nhận typed input | Kiểm tra số reject còn tồn |
| Exact duplicate | Giữ delivery metadata | Dedup có fingerprint | Kiểm tra grain cuối |
| Expected keys | Có thể mới biết một phần | Đo tiến độ | Bắt buộc đúng tập khi chốt |
| Relationship | Chưa có master có thể UNKNOWN | Join đúng version, kiểm tra unmatched/cardinality | Xác nhận reference binding |
| Business total | Chưa biết output | Đối soát từng bước | So control total của bản sẽ công bố |
| Serving contract | Chưa áp dụng | Chuẩn bị candidate | Commit/quyền/schema/path consumer |

Một rule row có thể được tính cùng pass xử lý dữ liệu để giảm scan; một rule exact population có thể cần aggregate/anti-join riêng. Tối ưu không được đổi mẫu số hoặc lọc mất lỗi.

Sampling có thể dùng để quan sát, điều tra hoặc ước lượng với giới hạn. Nó không đủ bảo đảm “không có duplicate nào” trong toàn bảng nếu rule yêu cầu tuyệt đối. Ghi rõ rule sample hay full scan.

Với streaming, chặn toàn luồng khi một row lỗi có thể làm dữ liệu tốt phía sau bị dồn. Row quarantine phù hợp trong một số hợp đồng, nhưng readiness/completeness của sản phẩm cuối vẫn phải biết số lượng đã bị cách ly.

Một metric quan sát không nhất thiết phải trở thành gate ngay. Có thể thu baseline trước khi đặt threshold, nhưng phải nêu chưa dùng nó để chặn/cấp quyền công bố.

## 21. Quan sát gate như một phần sản phẩm dữ liệu

Metric nên gồm:

| Nhóm | Ví dụ |
|---|---|
| Luồng dữ liệu | Raw, accepted, duplicate excess, quarantine theo stage |
| Rule | PASS/FAIL/UNKNOWN, số lỗi và mẫu số |
| Công bố | Candidate blocked/released, revision hiện tại |
| Độ trễ | Từ raw đến candidate, từ candidate đến approval/publish |
| Phục hồi | Tuổi quarantine, số lần replay và tiến độ sửa |
| Hệ đo | Lần kiểm tra thành công gần nhất, lỗi connector/reference |
| Sử dụng | Consumer đang đọc bản nào, có còn dùng bản tạm/cũ không |

Một sự cố cần truy theo:

```text
product/partition
    -> release hoặc blocked candidate
    -> required rule results
    -> input/reference snapshot
    -> raw location / rejected keys
    -> run/attempt/code
```

Không chỉ lưu phần trăm fail. R1 có intake reject1/7, transform reject2/5 unique typed và candidate3/6 expected; ba mẫu số khác nhau. Người dùng cần biết con số đang đo bước nào.

Trong fixture:

```text
raw=7
intake_typed=6
unique_typed=5
transform_accepted=3
publication_expected=6
```

Nếu báo transform accepted rate là3/6, đó là tỷ lệ trên typed deliveries có duplicate; nếu báo3/5, đó là trên unique typed events. Chọn metric có ý nghĩa và đặt tên rõ.

Một quality gate bị lỗi phép đo phải có cảnh báo kỹ thuật riêng. Không gọi query timeout là “dữ liệu không có lỗi” hoặc chỉ báo “producer gửi dữ liệu xấu” khi reference service đang hỏng.

Chi tiết lỗi cần quyền phù hợp. Event IDs có cardinality cao nên được giữ trong audit/queryable store, không đưa mọi ID vào label metric của hệ giám sát.

## 22. Runbook khi một gate không đạt

### Bước1: xác định gate và bản dữ liệu

Ghi product, partition, raw/candidate ID, rule set, code và reference version. Xác nhận error thuộc gate nào, không chỉ đọc thông điệp cuối của orchestrator.

Nếu evidence không gắn đúng candidate, đây là vấn đề bằng chứng/công bố; không cần chờ producer sửa dữ liệu trước khi sửa binding.

### Bước2: tách lỗi dữ liệu khỏi lỗi thực thi

| Quan sát | Phân loại ban đầu |
|---|---|
| Parser trả reason AMOUNT_PARSE | Dòng không hợp lệ theo schema |
| Query check timeout | Chưa có kết quả, lỗi đo |
| Missing expected keys | Thiếu population hoặc registry/scope cần điều tra |
| Master không truy cập được | UNKNOWN reference, khác orphan đã quan sát |
| Test artifact của invocation khác | Evidence binding sai |
| Output hash đổi | Candidate đã đổi hoặc metadata/path nhầm |
| Pointer revision đổi | Có publisher khác hoặc bản mới đã được công bố |

Một orphan có thể do source sai hoặc dimension lag. Điều tra owner/version/time trước khi sửa bất kỳ ID nào.

### Bước3: bảo vệ consumer

Chặn bản mới chưa đạt, giữ trạng thái bản cũ và cảnh báo freshness/coverage theo hợp đồng. Nếu cần thu hồi bản đã công bố, dùng quy trình có version, impact và thông tin tới consumer.

Không dựa vào việc UI workflow đang đỏ để ngăn một consumer có quyền đọc thẳng staging.

### Bước4: sửa và chạy lại đúng phạm vi

Sửa source/logic/reference theo ownership, tạo version mới nếu cần, đánh giá các rule ảnh hưởng và commit đúng output. Giữ baseline/evidence cũ để so sánh.

Không xóa quarantine sau khi retry bắt đầu; chỉ giải quyết sau khi xác nhận bản sửa đã đáp ứng hợp đồng và audit có liên kết.

### Bước5: xác nhận phục hồi

Dữ liệu mới đã pass chưa đủ nếu pointer chưa chuyển hoặc consumer vẫn cache bản cũ. Xác nhận đường đọc serving, key/count/total cần thiết và release ID mà consumer nhận được.

Đóng sự cố sau khi có bằng chứng về phạm vi đã sửa và những phần chưa sửa. Một batch sau sạch không tự sửa batch cũ.

## 23. Các tình huống cần tự đối chiếu khi triển khai

| Tình huống | Kết quả mong đợi |
|---|---|
| Amount không parse | Raw giữ dấu vết, intake quarantine; không cast thành0 |
| Hai delivery cùng event/payload | Dedup có count, không tạo hai business rows |
| Hai delivery cùng ID khác payload | Conflict có bằng chứng; không chọn bản tùy ý |
| Join mất record | Population/balance phát hiện, không chỉ test candidate sạch |
| Join nhân record | Grain/uniqueness/cardinality không đạt |
| Test bắt buộc không được chọn | Gate không đủ required set |
| Reference unavailable | UNKNOWN theo policy, không PASS |
| R1 chỉ có3/6 accepted | Closed product bị chặn |
| R2 đủ6, total180 | Được đánh giá để công bố theo contract |
| Candidate bị thay sau test | Publisher từ chối evidence cũ |
| Publisher phản hồi lỗi sau commit | Retry tìm cùng release, không append |
| Attempt cũ chạy sau revision mới | Không được hạ current revision |
| Cảnh báo/cleanup success sau gate fail | Không biến thành quyền công bố |
| Snapshot/reference đổi | Evidence phải đánh giá lại theo binding mới |
| Consumer đọc staging trực tiếp | Vi phạm đường đọc publication, phải xử lý quyền/thiết kế |

Đây là ma trận xác minh cho người triển khai; tài liệu chưa thực thi các tình huống trên hạ tầng thật.

Không viết một test chỉ kiểm tra hàm return `True` đúng như code đang hard-code. Cần lỗi đối chứng làm rule fail, kiểm tra side effects ở sink và bằng chứng consumer không nhận bản blocked.

## 24. Giới hạn của mô hình và phạm vi kết luận

Mô hình Python minh họa:

- Parse failure có vị trí dòng.
- Dedup exact và conflict tách biệt.
- Semantic quarantine.
- Cân bằng dòng và membership của candidate.
- Control total.
- Evidence gắn candidate/policy.
- Release replay và pointer conflict.

Nó chưa có:

| Phần chưa cài | Điều cần thêm |
|---|---|
| Raw persistence thật | Receipt, manifest, object/version identity |
| Database/transaction | Khóa/concurrency và commit trên sink |
| Identity/ACL | Ai được ghi candidate/evidence/pointer |
| Chữ ký/tamper resistance | Provenance và quyền quản lý evidence |
| Deadline/expiry | Approval hết hạn và reference bị thu hồi |
| Nhiều partition | Registry nghĩa vụ và quyền công bố theo scope |
| Accuracy từng trường | Reference độc lập và coverage |
| Dữ liệu lớn | Scan/state/digest phù hợp quy mô |
| Remote job lifecycle | Job ID, reconnect/cancel và đối soát |
| Consumer cache/replica | Xác nhận bản dùng được ở đường đọc cuối |
| Late data/điều chỉnh | Revision và policy công bố lại |

Hàm assess được tin là chạy đúng rule trên candidate do transform tạo; publisher không tái chạy mọi phép biến đổi. Đây là ranh giới tin cậy cần được cưỡng chế trong hệ thật. Nếu ai có thể tự tạo evidence PASS tùy ý bằng cùng quyền publisher, gate không còn bảo vệ được sản phẩm.

Fingerprint của fixture dùng toàn payload nhỏ. Với bảng lớn, có thể dùng snapshot commit ID và manifest thống kê/digest có cơ sở. Không lấy một hash của tên bảng hoặc câu SQL làm bằng chứng nội dung bảng đã bất biến.

Kết luận hợp lệ sau khi người học tự chạy là các ca mô hình đáp ứng những kiểm tra đã liệt kê. Chưa thể kết luận một pipeline production đã có quality gate an toàn nếu chưa kiểm tra sink, quyền, retry và consumer path.

## 25. Bài tập thực hành

Dùng dữ kiện fixture, trừ khi đề nói khác.

1. Một batch lưu raw thành công nhưng E3 không parse amount. Intake receipt có cho phép báo cáo đầy đủ được công bố không?
2. Viết cân bằng dòng của r1 và r2. Vì sao duplicate excess không được cộng lần nữa vào transform rejected?
3. R1 candidate cóE1/E2/E6, mọi hàng accepted đều hợp lệ. Vì sao publication vẫn BLOCKED?
4. Test `unique(event_id)` chạy sau INNER JOIN customer có phát hiện E4 đã bị rơi khỏi output không?
5. Nếu E2 xuất hiện hai lần với amount50 và55, chính sách của mô hình làm gì?
6. Publisher nhận candidate có E1=101 nhưng evidence của candidate cũ E1=100. Nó phải kiểm tra gì trước khi commit?
7. Required checks có7 ID nhưng artifact chỉ chứa6 PASS, không có FAIL. Gate có đạt không?
8. Query kiểm tra membership timeout. Có được ghi zero failures và tiếp tục vì “không thấy lỗi” không?
9. Sau publish r2, retry cùng revision và candidate có được append thêm6 hàng vào bảng serving không?
10. Pointer đã đổi từ bảnA sangB trong lúc publisher cũ chuẩn bị commit. Vì sao cần expected-current/revision check?
11. E1 tăng1, E2 giảm1, tổng vẫn180. Control-total pass có chứng minh accuracy từng amount không?
12. `dbt build` fail một test sau khi model đã materialize. Nếu model đó là bảng consumer đang đọc, publication gate đã đủ sớm chưa?
13. `store_failures` có tự tạo một lịch sử quarantine bất biến cho mọi invocation không?
14. Một exception được chấp thuận cho r1. Cần những thông tin nào để nó không trở thành đường bỏ qua gate cho mọi bản sau?
15. Thiết kế ba gate cho một sản phẩm của bạn, chỉ ra rule, scope, bằng chứng, hành động, owner và cách replay.

Bài mở rộng: thêm một dòng REFUNDED có amount0 hoặc một record ngoài ngày. Xác định rule nào nên đánh giá và cập nhật expected/contract một cách tường minh trước khi thay fixture thực hành.

## 26. Tự đối chiếu

1. Không. Receipt xác nhận tiếp nhận theo contract, không xác nhận mọi nội dung usable. E3 còn quarantine và sản phẩm thiếu population bắt buộc.
2. R1:7=3accepted+1duplicate+1intake reject+2transform reject. R2:7=6accepted+1duplicate. Các nhóm loại trừ nhau; duplicate đã được giải thích riêng.
3. ThiếuE3/E4/E5 so registry, còn quarantine và total150 không khớp180. Row validity không thay population completeness.
4. Không tự đủ. E4 có thể đã biến mất trước test. Cần unmatched/balance/membership tại ranh giới join và registry độc lập.
5. Cách ly toàn nhómE2 và ghi conflicting key, không chọn dòng đầu/cuối ngẫu nhiên. Publication bị chặn.
6. Binding giữa evidence và fingerprint/snapshot candidate, policy/version, required checks và quyền revision. Evidence cũ không áp cho payload mới.
7. Không. Thiếu một kiểm tra bắt buộc là thiếu bằng chứng, dù những kiểm tra quan sát được đều PASS.
8. Không. Đó là UNKNOWN/measurement error. Nếu membership là bắt buộc thì gate chặn theo policy.
9. Không. Cùng release đã current phải là replay idempotent hoặc verify cùng kết quả; không tạo thêm tác động nghiệp vụ.
10. Để một attempt cũ không ghi đè bản mới hoặc quyết định dựa trên trạng thái đã hết hiệu lực. Kiểm tra này phải được thực thi nguyên tử ở nơi quản lý pointer.
11. Không. Hai lỗi bù nhau giữ tổng; cần row-level reference/accuracy hoặc đối soát chi tiết phù hợp.
12. Chưa. Consumer đã có thể thấy model chưa qua toàn gate. Cần vùng candidate và bước công bố tách rõ.
13. Không. Theo cấu hình, kết quả failure của cùng test có thể thay thế lần trước. Cần versioned audit/quarantine nếu muốn giữ lịch sử.
14. Product/consumer, candidate/snapshot, rule, owner, lý do/impact, thời hạn, hạn chế dùng và kế hoạch sửa. Không chỉ đổi severity toàn project.
15. Thiết kế đạt khi người khác biết dữ liệu nào được phép đi tiếp, bản nào consumer đọc, và cách xác nhận sửa mà không mất dấu raw/quarantine.

Một dấu hiệu thiết kế chưa đủ là câu “nếu task xanh thì publish”. Cần thay bằng required evidence và candidate identity có thể kiểm tra.

## 27. Mẫu hồ sơ gate và báo cáo fixture

```yaml
product: daily_orders
partition: "2025-09-01"
timezone: UTC
contract_version: orders-release-v1
partial_release_allowed: false

gates:
  intake:
    scope: raw_snapshot
    rules:
      - supported_structure
      - required_event_key
      - amount_integer_parse
      - timestamp_offset_and_partition
    failure_action: quarantine_with_raw_reference
  transform:
    grain: unique_business_event
    reference: customers-v1
    rules:
      - exact_duplicate_disposition
      - conflicting_duplicate_rejection
      - customer_reference
      - status_currency_domain
      - status_amount_sign
    failure_action: quarantine_and_block_complete_release
  publication:
    candidate_binding_required: true
    approved_policy_binding_required: true
    expected_keys: [E1, E2, E3, E4, E5, E6]
    required_quarantine_count: 0
    expected_total_vnd: 180
    required_checks_complete: true
    unknown_required_check_action: block
    retry: idempotent_release
    pointer_update: atomic_expected_current_and_revision_check

observed_or_expected_fixture_results:
  source_r1:
    raw_count: 7
    intake_typed_count: 6
    intake_rejected: 1
    duplicate_excess: 1
    transform_rejected: 2
    candidate_count: 3
    candidate_total_vnd: 150
    publication: BLOCKED
  source_r2:
    raw_count: 7
    intake_rejected: 0
    duplicate_excess: 1
    transform_rejected: 0
    candidate_count: 6
    candidate_total_vnd: 180
    publication: PUBLISHED_WHEN_ALL_REQUIRED_EVIDENCE_PASSES
```

Đây là hồ sơ review, không phải YAML nạp trực tiếp vào dbt/Airflow hoặc service publication.

Trong báo cáo cá nhân, phân biệt “expected fixture result” với kết quả tự thực hiện. Khi chưa chạy, không dùng các giá trị kỳ vọng làm bằng chứng production PASS.

Một báo cáo triển khai còn cần:

- Raw/candidate/output snapshot IDs hoặc artifact references.
- Required rule IDs và kết quả đầy đủ.
- Invocation/run/attempt, code và reference version.
- Cân bằng dòng cùng key/total checks.
- Quarantine reasons và owner.
- Publication revision/current pointer.
- Bằng chứng retry, stale evidence và lỗi commit.
- Những điều chưa xác minh hoặc phạm vi chưa cho phép dùng.

Đặt quality gate ở ba ranh giới giúp giữ dữ liệu để sửa, ngăn lỗi đi tiếp đúng lúc và chỉ công bố bản đã có bằng chứng đáp ứng nhu cầu của consumer.
