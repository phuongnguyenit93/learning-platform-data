# Theo dõi độ tươi, khối lượng và thời gian sẵn sàng

## 1. Ba tín hiệu khác nhau cần được theo dõi cùng nhau

Một bảng có bản ghi mới cách đây một phút vẫn có thể thiếu một phần dữ liệu quan trọng. Một partition có đủ số hàng vẫn có thể chưa đạt kiểm tra chất lượng. Một pipeline hoàn tất thành công vẫn có thể công bố kết quả sau lúc người dùng cần.

Theo dõi chất lượng dữ liệu vì vậy phải trả lời ba câu riêng:

| Tín hiệu | Câu hỏi |
|---|---|
| Độ tươi — freshness | Mốc cập nhật hoặc phạm vi dữ liệu được quan sát đang cũ bao lâu? |
| Khối lượng — volume | Có bao nhiêu dữ liệu ở đúng grain, partition và phiên bản đang xét? |
| Thời gian sẵn sàng — readiness time | Khi nào dữ liệu đã đủ điều kiện để consumer sử dụng? |

Ba tín hiệu không thay thế nhau. Chúng là các bằng chứng để quyết định sản phẩm dữ liệu có đáp ứng nhu cầu hay chưa.

Trong phạm vi Data Engineering, bài áp dụng cho raw/curated/serving trong kho dữ liệu hoặc lakehouse, các bước SQL/dbt/Spark và workflow điều phối. Người học sẽ:

- Chọn đúng đồng hồ, grain và phạm vi đo.
- Đo volume ở cả raw và dữ liệu unique.
- Phân biệt partition rỗng đã xác nhận với partition chưa đến.
- Xác định readiness từ commit, completeness và quality gate.
- Theo dõi từ lúc nguồn có thể dùng đến lúc sản phẩm được công bố.
- Thiết kế cảnh báo khi dữ liệu bất thường hoặc hệ quan sát không còn hoạt động.
- Giải thích kết quả bằng một fixture và mã tham chiếu có đồng hồ cố định.

Các ngưỡng và số liệu trong bài do bài học đặt ra, không phải chuẩn mặc định cho mọi hệ thống.

## 2. Bắt đầu từ lúc consumer cần dữ liệu

Không thể đặt ngưỡng freshness đúng chỉ từ tên bảng hoặc tần suất cron. Cần biết sản phẩm dùng để làm gì, phạm vi nào được yêu cầu và lúc nào kết quả phải dùng được.

Ví dụ nhu cầu:

| Consumer | Phạm vi quan tâm | Định nghĩa “kịp” có thể phù hợp |
|---|---|---|
| Màn hình vận hành trực tiếp | Event mới ở serving | Phần lớn event dùng được trong vài phút |
| Báo cáo chốt ngày | Tất cả nguồn của ngày D | Có bản đã kiểm tra trước deadline ngày D+1 |
| Dữ liệu tham chiếu | Phiên bản có hiệu lực | Đúng version trước khi consumer join |
| Backfill lịch sử | Tập partition đã yêu cầu | Hoàn tất phạm vi theo kế hoạch, không đo bằng tuổi event hiện tại |
| Nguồn chỉ hoạt động ngày làm việc | Lịch kinh doanh và cutoff | Không báo stale trong khoảng nghỉ đã khai báo |

Một event của năm trước vừa được backfill không phải dữ liệu “xấu vì event time cũ”. Nó có thể hoàn toàn đúng cho mục đích lịch sử. Ngược lại, ingest lúc hiện tại không làm một báo cáo lịch sử trở thành bằng chứng rằng luồng live đang khỏe.

Mỗi phép đo cần ghi:

```text
product / consumer
dataset / partition / snapshot
event window và timezone
as_of của phép đánh giá
loại đồng hồ
grain của khối lượng
lịch kinh doanh và deadline
ngưỡng, hành động và owner
```

Theo dõi độ tươi là một phần của đánh giá mức phù hợp mục đích; việc chọn chiều và tolerance cần dựa vào nhu cầu người sử dụng. [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework).

## 3. Các đồng hồ cần phân biệt

| Mốc | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| `event_at` | Sự kiện nghiệp vụ xảy ra | Đã được tiếp nhận hoặc xử lý |
| `received_at` | Hệ thu thập nhận được | Consumer đọc được ở serving |
| `committed_at` | Snapshot/output đã commit | Đủ population và chất lượng |
| `quality_passed_at` | Kiểm tra chặn đã đạt trên snapshot | Các nguồn khác cũng sẵn sàng |
| `ready_at` | Đủ mọi điều kiện readiness đã định nghĩa | Sản phẩm cuối đã công bố |
| `started_at` | Phép biến đổi bắt đầu | Hoàn thành hoặc đúng hạn |
| `published_at` | Bản hợp lệ đã được công bố cho consumer | Bản đó bao phủ đúng phạm vi nếu contract sai |
| `observed_at` | Hệ giám sát vừa kiểm tra | Dữ liệu vừa được cập nhật |

Một timestamp tên `updated_at` có thể mang nhiều nghĩa: thời điểm nghiệp vụ sửa bản ghi, thời điểm ETL load hoặc thời điểm metadata được ghi lại. Cần xác định semantics trước khi dùng nó làm freshness.

Cũng cần phân biệt `max(event_at)` với phạm vi được chốt. Một event có timestamp cuối ngày không chứng minh mọi event trước đó đã có. Cần manifest, registry hoặc bằng chứng coverage phù hợp.

Tất cả timestamp qua API/manifest nên có timezone. Nếu clock nguồn lệch hoặc producer gửi thời gian tương lai, phép trừ có thể ra số âm. Đó là tín hiệu cần điều tra, không phải freshness “tốt hơn 0”.

## 4. Định nghĩa freshness theo loại mốc

Một số metric hữu ích:

```text
ingestion_age = as_of - max(received_at)
event_tip_age = as_of - max(event_at)
publication_age = as_of - latest_valid_publication_at
observation_age = as_of - last_successful_observation_at
```

Mỗi metric trả lời một câu khác nhau.

### Ingestion age

Cho biết gần đây có dữ liệu được nhận ở lớp đang đo hay không. Một retry/replay có thể làm `received_at` mới mà không tạo event nghiệp vụ mới; cần tách live và backfill khi cần.

Nếu có nhiều nguồn hoặc shard, một shard chạy nhanh có thể che shard đã ngừng. Theo dõi theo chiều đủ để nhận ra nguồn bắt buộc còn thiếu.

### Event tip age

Cho biết timestamp event mới nhất trong phạm vi. Giá trị này có thể dùng phát hiện luồng ngừng, nhưng dễ bị ảnh hưởng bởi outlier tương lai hoặc dữ liệu đã mất ở phần giữa.

Không thay `max(event_at)` bằng watermark rồi khẳng định completeness. Watermark có ngữ nghĩa xử lý thời gian/state tùy engine và cấu hình; nó không mặc nhiên là chứng chỉ mọi event thực tế đã đến.

### Publication age

Cho biết consumer đang nhìn một bản công bố cũ bao lâu. Phải dùng bản hợp lệ/được chấp thuận, không phải tệp staging hoặc một attempt mới thất bại.

### Observation age

Cho biết hệ đo còn hoạt động không. Một exporter vẫn scrape được nhưng lặp lại kết quả cũ phải làm observation age tăng, thay vì tự báo freshness bình thường mãi.

Nếu không có timestamp hợp lệ, trả NULL/UNKNOWN kèm lý do. Không tự thay bằng giờ hiện tại để tránh cảnh báo.

## 5. Volume: chọn grain và lớp dữ liệu

Một pipeline có thể có đồng thời các volume:

| Volume | Ví dụ định nghĩa |
|---|---|
| Raw rows | Mọi hàng tiếp nhận, gồm giao lại |
| Unique events | Event nghiệp vụ sau dedup có kiểm soát |
| Accepted rows | Dòng được qua kiểm tra vào curated |
| Quarantined rows | Dòng lỗi được tách với lý do |
| Files/shards | Số đối tượng vật lý theo manifest |
| Bytes | Lượng dữ liệu vật lý đã nhận |
| Output records | Hạt dữ liệu consumer thực sự dùng |
| Expected keys | Tập đối tượng phải tồn tại theo registry |

Không so 100 file với 100 giao dịch rồi gọi là “đủ volume”. Byte/file count hữu ích cho hạ tầng nhưng không thay event population.

Một cân bằng dòng có thể là:

```text
raw_received =
    accepted_unique
  + exact_duplicate_excess
  + quarantined
  + explicitly_excluded
```

Các nhóm phải loại trừ nhau theo policy. Nếu một bản ghi vừa duplicate vừa invalid, cần quy tắc phân loại/đếm để không cộng hai lần.

Raw volume tăng trong khi unique không tăng có thể là replay hoặc nguồn giao lại. Unique giảm trong khi raw không đổi có thể do duplicate chiếm chỗ hoặc filter mới. Vì vậy một metric row count duy nhất thường chưa đủ.

Không đặt `count > 0` làm điều kiện readiness chung. Một partition hợp lệ không phát sinh dữ liệu có thể có zero rows và manifest xác nhận đầy đủ.

## 6. Hai cách đánh giá volume không nên trộn

### So với hợp đồng chính xác

Nếu có manifest/registry đã chốt:

```text
key_coverage =
    số expected key đã quan sát
    / số expected key
```

Đo cả key thiếu và key ngoài phạm vi. Count khớp nhưng tập key khác vẫn là lỗi.

Nếu expected count = 0, một tỷ lệ observed/expected không có mẫu số hợp lệ. Hãy đánh giá tập rỗng theo bằng chứng: nguồn đã chốt, zero confirmed và output thực không có key ngoài kỳ vọng.

### So với baseline thống kê

Nếu chưa có exact expected population, có thể so observed volume với baseline cùng lịch/nhóm:

```text
volume_ratio = observed / baseline
relative_deviation = (observed - baseline) / baseline
```

Đây là detector bất thường, chưa phải bằng chứng completeness. Một chiến dịch bán hàng có thể làm volume tăng thật; một mất mát 20% có thể nằm trong dải thống kê rộng.

Cần ghi baseline gồm những ngày nào, có cùng weekday/giờ/mùa vụ không và có loại các đợt sự cố/backfill không. Không để cửa sổ baseline tự học ngay dữ liệu đang hỏng rồi nhanh chóng coi volume thiếu là bình thường.

Nếu baseline bằng 0 hoặc quá ít lịch sử, dùng nhánh riêng: exact contract, ngưỡng tuyệt đối, trạng thái chưa đủ bằng chứng hoặc review của owner.

## 7. Readiness là hợp đồng sử dụng

Một partition được coi sẵn sàng khi có đủ các bằng chứng của consumer, chẳng hạn:

```text
ready =
    đúng partition và snapshot
    AND nguồn đã chốt phạm vi
    AND expected keys đã có, không có key ngoài phạm vi
    AND output đã commit
    AND kiểm tra chặn đạt trên chính snapshot
    AND schema/quyền đọc đáp ứng consumer
```

Bài giản lược schema/quyền đọc thành điều kiện đã được xác nhận trước khi manifest được đưa vào fixture. Trong hệ thật, cần chỉ rõ ai chịu trách nhiệm cho các điều kiện đó.

Thời điểm ready:

```text
ready_at =
    mốc đầu tiên mà mọi điều kiện bắt buộc cùng đúng
```

Nếu các điều kiện được ghi ở những thời điểm khác nhau, có thể tính từ bằng chứng bất biến đã chốt, hoặc theo dõi transition trong registry. Không lấy giờ giám sát vừa chạy làm `ready_at` nếu dữ liệu thực đã sẵn sàng sớm hơn.

Readiness hiện tại có thể bị thu hồi nếu snapshot bị phát hiện lỗi. Khi đó cần lịch sử trạng thái và publication policy, không sửa một timestamp cũ để che việc thu hồi.

Một task producer success chỉ là bằng chứng đủ mạnh nếu hợp đồng task bao trọn các điều kiện trên. Tên task hoặc state xanh không tự tạo hợp đồng đó.

## 8. Từ input readiness tới sản phẩm công bố

Với nhiều input:

```text
all_inputs_ready_at = max(ready_at của mọi dependency bắt buộc)
eligible_at = max(all_inputs_ready_at, not_before)
queue_delay = started_at - eligible_at
processing_and_publish_time = published_at - started_at
deadline_lateness = max(0, published_at - deadline)
```

Công thức giả định các input cùng partition/snapshot compatibility theo hợp đồng và không bị thu hồi trong khoảng xét.

Một report thiếu một input bắt buộc chưa được coi ready chỉ vì những input còn lại vừa update. Một input tùy chọn cần chính sách khác được viết rõ.

Để lập ngân sách:

```text
latest_planned_input_ready_at =
    deadline - queue_budget - processing_and_publish_budget
```

Đây là mốc kế hoạch, không phải deadline nghiệp vụ mới. Vượt nó tạo cảnh báo nguy cơ trễ; chỉ `published_at > deadline` mới là bằng chứng công bố thực tế đã muộn.

Không cộng các percentile của từng đoạn rồi gọi tổng là cùng percentile nếu chưa có bằng chứng phân bố và tương quan. Ngân sách là lựa chọn thiết kế; SLO đầu cuối cần đo ở đầu cuối.

Một SLI readiness đúng hạn nên có mẫu số các nghĩa vụ sản phẩm theo lịch/registry, kể cả những ngày chưa có run. Nếu chỉ đếm run đã thành công, ngày không được tạo run sẽ biến mất khỏi tỷ lệ.

## 9. Tình huống xuyên suốt: báo cáo ngày với ba nguồn

Tình huống tự đặt:

| Thuộc tính | Hợp đồng |
|---|---|
| Sản phẩm | `daily_sales` |
| Partition nghiệp vụ | `2025-08-04` |
| Event window | [2025-08-04 00:00Z, 2025-08-05 00:00Z) |
| Timezone | UTC |
| Dependencies bắt buộc | orders, payments, refunds cùng kỳ/đợt chốt |
| Not before | 2025-08-05 06:00Z |
| Deadline công bố | 2025-08-05 06:30Z |
| Ngân sách kế hoạch | Queue 2 phút + xử lý/công bố 10 phút |
| Mốc input ready theo kế hoạch | 06:18Z |
| Hai thời điểm quan sát | 06:20Z và 06:40Z |

Expected registry đã chốt các key cho ba nguồn. Snapshot/manifest cùng thuộc đợt chốt `close-2025-08-04-r1`. Các ID và count trong bảng là dữ liệu học tập, không lấy từ một hệ thực.

### Quan sát lần đầu lúc 06:20

| Input | Expected unique | Raw rows | Observed unique | Last received | Commit | Quality passed | Bằng chứng |
|---|---:|---:|---:|---|---|---|---|
| orders | 100 | 105 | 100 | 06:18 | 06:08 | 06:10 | Có 5 hàng giao lại cùng payload, manifest complete |
| payments | 80 | 60 | 60 | 06:19 | Chưa có | Chưa đạt bước chốt | Thiếu 20 expected keys, manifest chưa complete |
| refunds | 0 | 0 | 0 | NULL | 06:04 | 06:05 | Nguồn đã xác nhận zero, manifest complete |

Cả ba source scope đã được producer chốt lúc 05:55, nhưng việc truyền/commit đầy đủ sang lớp consumer chưa xong đối với payments.

Kết luận:

- Orders có ingestion age 2 phút, exact key coverage 100%, ready_at 06:10.
- Payments có ingestion age 1 phút nhưng coverage chỉ 60/80 = 75%, chưa ready.
- Refunds không có row timestamp để tính ingestion age; nó có trạng thái empty confirmed và ready_at 06:05.
- Raw orders/expected = 105%, trong khi unique/expected = 100%; raw tăng không có nghĩa phát sinh thêm 5 giao dịch.
- Sản phẩm vẫn chờ payments và đã vượt mốc input-ready kế hoạch 06:18, nên cần cảnh báo nguy cơ trễ.
- Deadline 06:30 chưa qua lúc 06:20; chưa được ghi là công bố thực tế đã trễ.

### Diễn biến phục hồi

- Payments nhận 20 keys còn thiếu lúc/sau khoảng 06:25; last received = 06:25.
- Snapshot payments commit lúc 06:26.
- Quality gate của snapshot đó đạt lúc 06:27.
- Toàn bộ input ready lúc 06:27.
- Biến đổi bắt đầu 06:28, công bố hợp lệ 06:38.
- Quan sát lúc 06:40 ghi nhận bản công bố đã trễ 8 phút.

Đây là cùng một nghĩa vụ được theo dõi qua thời gian, không phải hai báo cáo được cộng dồn.

## 10. Bảng kết quả cần đối chiếu

| Metric | Lúc 06:20 | Lúc 06:40 |
|---|---|---|
| Orders raw/unique | 105/100 | 105/100 |
| Payments raw/unique | 60/60 | 80/80 |
| Payments missing keys | 20 | 0 |
| Payments ingestion age | 1 phút | 15 phút |
| Refunds ingestion age | UNKNOWN: no row timestamp | Vẫn UNKNOWN theo metric hàng |
| Refunds readiness | READY, empty confirmed | READY, empty confirmed |
| Toàn bộ input | Chưa ready | Ready_at 06:27 |
| Sản phẩm công bố | Chưa | Published_at 06:38 |
| Nguy cơ so ngân sách | Có | Đã có kết quả thực tế |
| Trễ công bố thực tế | Chưa xác định; deadline chưa qua | 8 phút |

Lúc 06:40 payments không có row mới 15 phút không có nghĩa báo cáo ngày chưa usable. Nó đã chốt đúng snapshot. Nếu áp freshness 5 phút của một luồng live cho partition ngày đã chốt, hệ thống có thể phát cảnh báo sai.

Ngược lại, nếu bảng payments còn phục vụ consumer live, cần một monitor riêng cho phạm vi live. “Báo cáo ngày đã ready” không miễn mọi yêu cầu cập nhật của bảng.

Volume/readiness được gắn theo phiên bản và phạm vi, không phải một state duy nhất áp cho mọi cách sử dụng dataset.

## 11. Mã tham chiếu với đồng hồ cố định

Người học có thể lưu khối sau thành `freshness_volume_readiness.py`, tự chạy bằng Python 3.11. Mã không gọi database, không sleep, không tự hỏi đồng hồ hiện tại.

Nó tạo các key trong fixture để kiểm tra tập thiếu/thừa chính xác, thay vì chỉ so hai count. Ngữ nghĩa metadata là:

- `source_closed_at`: expected scope đã được producer chốt.
- `manifest_complete`: producer/consumer xác nhận snapshot đầy đủ theo giao thức.
- `committed_at`: snapshot đã công bố vật lý.
- `quality_passed_at`: quality gate của snapshot đó đạt.
- `empty_confirmed`: bằng chứng nguồn không phát sinh khi expected set rỗng.

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


def ts(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Offset required")
    return result


DAY_START = ts("2025-08-04T00:00:00Z")
DAY_END = ts("2025-08-05T00:00:00Z")
SOURCE_CLOSED = ts("2025-08-05T05:55:00Z")
NOT_BEFORE = ts("2025-08-05T06:00:00Z")
DEADLINE = ts("2025-08-05T06:30:00Z")
PLANNED_READY = DEADLINE - timedelta(minutes=12)


@dataclass(frozen=True)
class Row:
    event_id: str
    event_at: datetime
    received_at: datetime


@dataclass(frozen=True)
class Evidence:
    dataset: str
    snapshot: str
    expected_ids: frozenset[str]
    rows: tuple[Row, ...]
    source_closed_at: datetime
    manifest_complete: bool
    committed_at: datetime | None
    quality_passed_at: datetime | None
    empty_confirmed: bool = False


def make_rows(
    prefix: str,
    numbers: list[int],
    final_number: int,
    last_received: datetime,
) -> tuple[Row, ...]:
    result = []
    for position, number in enumerate(numbers):
        event_at = (
            DAY_END - timedelta(minutes=1)
            if number == final_number
            else DAY_START + timedelta(minutes=number)
        )
        received_at = last_received - timedelta(
            seconds=len(numbers) - position - 1
        )
        result.append(Row(
            event_id=f"{prefix}{number:03d}",
            event_at=event_at,
            received_at=received_at,
        ))
    return tuple(result)


def fixture(recovered: bool) -> tuple[Evidence, ...]:
    orders = make_rows(
        "O", list(range(1, 101)), 100,
        ts("2025-08-05T06:08:00Z"),
    )
    # Five deliveries after readiness, without changing event content.
    repeated_deliveries = tuple(
        Row(
            row.event_id,
            row.event_at,
            ts("2025-08-05T06:18:00Z") - timedelta(seconds=4 - index),
        )
        for index, row in enumerate(orders[:5])
    )
    orders_raw = orders + repeated_deliveries
    payment_partial = make_rows(
        "P", list(range(1, 60)) + [80], 80,
        ts("2025-08-05T06:19:00Z"),
    )
    payment_missing = make_rows(
        "P", list(range(60, 80)), 80,
        ts("2025-08-05T06:25:00Z"),
    )
    payments = payment_partial + payment_missing if recovered else payment_partial
    return (
        Evidence(
            dataset="orders",
            snapshot="orders-r1",
            expected_ids=frozenset(f"O{i:03d}" for i in range(1, 101)),
            rows=orders_raw,
            source_closed_at=SOURCE_CLOSED,
            manifest_complete=True,
            committed_at=ts("2025-08-05T06:08:00Z"),
            quality_passed_at=ts("2025-08-05T06:10:00Z"),
        ),
        Evidence(
            dataset="payments",
            snapshot="payments-r1",
            expected_ids=frozenset(f"P{i:03d}" for i in range(1, 81)),
            rows=payments,
            source_closed_at=SOURCE_CLOSED,
            manifest_complete=recovered,
            committed_at=ts("2025-08-05T06:26:00Z") if recovered else None,
            quality_passed_at=ts("2025-08-05T06:27:00Z") if recovered else None,
        ),
        Evidence(
            dataset="refunds",
            snapshot="refunds-r1",
            expected_ids=frozenset(),
            rows=(),
            source_closed_at=SOURCE_CLOSED,
            manifest_complete=True,
            committed_at=ts("2025-08-05T06:04:00Z"),
            quality_passed_at=ts("2025-08-05T06:05:00Z"),
            empty_confirmed=True,
        ),
    )


def inspect(evidence: Evidence, as_of: datetime) -> dict:
    if evidence.source_closed_at > as_of:
        raise ValueError("Future source-close evidence")
    for value in (evidence.committed_at, evidence.quality_passed_at):
        if value is not None and value > as_of:
            raise ValueError("Future metadata evidence")

    rows = tuple(row for row in evidence.rows if row.received_at <= as_of)
    by_id: dict[str, Row] = {}
    for row in rows:
        if not DAY_START <= row.event_at < DAY_END:
            raise ValueError("Event outside required partition")
        if row.received_at < row.event_at:
            raise ValueError("Negative ingestion delay")
        previous = by_id.get(row.event_id)
        if previous is not None and previous.event_at != row.event_at:
            raise ValueError("Conflicting duplicate event content")
        # received_at is delivery metadata, not business payload.
        if previous is None or row.received_at < previous.received_at:
            by_id[row.event_id] = row

    observed = set(by_id)
    missing = evidence.expected_ids - observed
    unexpected = observed - evidence.expected_ids
    expected_count = len(evidence.expected_ids)
    unique_count = len(observed)
    if expected_count == 0:
        coverage = None
        volume_state = (
            "EMPTY_CONFIRMED"
            if evidence.empty_confirmed and not observed
            else "EMPTY_UNCONFIRMED_OR_UNEXPECTED"
        )
    else:
        coverage = len(observed & evidence.expected_ids) / expected_count
        volume_state = "MATCH" if not missing and not unexpected else "MISMATCH"

    latest_received = max((row.received_at for row in rows), default=None)
    latest_event = max((row.event_at for row in rows), default=None)
    ingestion_age_s = (
        int((as_of - latest_received).total_seconds())
        if latest_received is not None else None
    )
    event_tip_age_s = (
        int((as_of - latest_event).total_seconds())
        if latest_event is not None else None
    )

    keys_ok = (
        not missing and not unexpected
        and (expected_count > 0 or evidence.empty_confirmed)
    )
    ready = (
        keys_ok
        and evidence.manifest_complete
        and evidence.committed_at is not None
        and evidence.quality_passed_at is not None
    )
    ready_at = (
        max(
            evidence.source_closed_at,
            evidence.committed_at,
            evidence.quality_passed_at,
        )
        if ready else None
    )
    latest_first_received = max(
        (row.received_at for row in by_id.values()), default=None
    )
    if ready and latest_first_received is not None and latest_first_received > ready_at:
        raise ValueError(
            "A required event first arrived after declared snapshot readiness"
        )
    return {
        "dataset": evidence.dataset,
        "snapshot": evidence.snapshot,
        "raw_count": len(rows),
        "unique_count": unique_count,
        "duplicate_excess": len(rows) - unique_count,
        "expected_count": expected_count,
        "missing_count": len(missing),
        "unexpected_count": len(unexpected),
        "key_coverage": coverage,
        "volume_state": volume_state,
        "ingestion_age_s": ingestion_age_s,
        "event_tip_age_s": event_tip_age_s,
        "ready": ready,
        "ready_at": ready_at,
    }


def product_state(
    inputs: list[dict],
    as_of: datetime,
    *,
    started_at: datetime | None = None,
    published_at: datetime | None = None,
) -> dict:
    ready_times = [item["ready_at"] for item in inputs]
    all_ready = all(value is not None for value in ready_times)
    inputs_ready_at = max(ready_times) if all_ready else None
    eligible_at = max(inputs_ready_at, NOT_BEFORE) if all_ready else None
    if started_at is not None:
        if eligible_at is None or started_at < eligible_at or started_at > as_of:
            raise ValueError("Invalid start evidence")
    if published_at is not None:
        if started_at is None or not started_at <= published_at <= as_of:
            raise ValueError("Invalid publication evidence")

    if published_at is not None:
        status = "PUBLISHED_ON_TIME" if published_at <= DEADLINE else "PUBLISHED_LATE"
    elif as_of > DEADLINE:
        status = "MISSED_DEADLINE"
    elif not all_ready:
        status = "WAITING_INPUT"
    elif as_of < NOT_BEFORE:
        status = "WAITING_TIME"
    else:
        status = "ELIGIBLE_NOT_PUBLISHED"

    planned_risk = (
        published_at is None
        and (
            (inputs_ready_at is None and as_of > PLANNED_READY)
            or (inputs_ready_at is not None and inputs_ready_at > PLANNED_READY)
        )
    )
    return {
        "status": status,
        "inputs_ready_at": inputs_ready_at,
        "eligible_at": eligible_at,
        "planned_risk": planned_risk,
        "queue_delay_s": (
            int((started_at - eligible_at).total_seconds())
            if started_at is not None else None
        ),
        "processing_publish_s": (
            int((published_at - started_at).total_seconds())
            if published_at is not None else None
        ),
        "deadline_lateness_s": (
            max(0, int((published_at - DEADLINE).total_seconds()))
            if published_at is not None else None
        ),
    }


def main() -> None:
    first_time = ts("2025-08-05T06:20:00Z")
    first = [inspect(item, first_time) for item in fixture(False)]
    initial = product_state(first, first_time)
    assert first[0]["raw_count"] == 105
    assert first[0]["unique_count"] == 100
    assert first[0]["duplicate_excess"] == 5
    assert first[0]["ingestion_age_s"] == 120
    assert first[1]["key_coverage"] == 0.75
    assert first[1]["missing_count"] == 20
    assert first[1]["ingestion_age_s"] == 60
    assert first[1]["ready"] is False
    assert first[2]["volume_state"] == "EMPTY_CONFIRMED"
    assert first[2]["ingestion_age_s"] is None
    assert first[2]["ready"] is True
    assert initial["status"] == "WAITING_INPUT"
    assert initial["planned_risk"] is True

    final_time = ts("2025-08-05T06:40:00Z")
    final = [inspect(item, final_time) for item in fixture(True)]
    complete = product_state(
        final, final_time,
        started_at=ts("2025-08-05T06:28:00Z"),
        published_at=ts("2025-08-05T06:38:00Z"),
    )
    assert final[1]["unique_count"] == 80
    assert final[1]["ingestion_age_s"] == 900
    assert final[1]["ready_at"] == ts("2025-08-05T06:27:00Z")
    assert complete["inputs_ready_at"] == ts("2025-08-05T06:27:00Z")
    assert complete["queue_delay_s"] == 60
    assert complete["processing_publish_s"] == 600
    assert complete["deadline_lateness_s"] == 480
    assert complete["status"] == "PUBLISHED_LATE"

    for label, observations in (("06:20", first), ("06:40", final)):
        for item in observations:
            print(
                f"{label} {item['dataset']}: "
                f"raw={item['raw_count']} unique={item['unique_count']} "
                f"missing={item['missing_count']} "
                f"ingestion_age_s={item['ingestion_age_s']} "
                f"ready={item['ready']}"
            )
    print("06:20 product=WAITING_INPUT planned_risk=True")
    print("06:40 product=PUBLISHED_LATE lateness_s=480")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng để người học tự đối chiếu:

```text
06:20 orders: raw=105 unique=100 missing=0 ingestion_age_s=120 ready=True
06:20 payments: raw=60 unique=60 missing=20 ingestion_age_s=60 ready=False
06:20 refunds: raw=0 unique=0 missing=0 ingestion_age_s=None ready=True
06:40 orders: raw=105 unique=100 missing=0 ingestion_age_s=1320 ready=True
06:40 payments: raw=80 unique=80 missing=0 ingestion_age_s=900 ready=True
06:40 refunds: raw=0 unique=0 missing=0 ingestion_age_s=None ready=True
06:20 product=WAITING_INPUT planned_risk=True
06:40 product=PUBLISHED_LATE lateness_s=480
```

Trong fixture, mọi order unique đã được nhận trước hoặc đúng 06:08; snapshot đạt quality/readiness lúc 06:10. Năm lần giao lại xuất hiện gần 06:18 chỉ làm raw ingestion activity mới hơn, không đổi nội dung snapshot đã chốt. Mã phân biệt received_at của lần giao với event content, giữ lần nhận đầu tiên theo key để kiểm tra readiness.

Khi đưa vào production, không dùng raw `max(received_at)` để suy lại ready_at của snapshot. Theo dõi ingestion activity và snapshot readiness bằng hai registry/bằng chứng riêng.

## 12. Registry nghĩa vụ giúp nhìn thấy cả dữ liệu chưa đến

Một monitor chỉ chạy `GROUP BY partition` trên bảng dữ liệu sẽ không tạo hàng cho partition không có dữ liệu. Nếu nghĩa vụ chưa được tạo thành run, dashboard có thể không biết nó đang thiếu.

Cần một nguồn kỳ vọng độc lập với sự tồn tại của dữ liệu:

| Registry | Trách nhiệm |
|---|---|
| Nghĩa vụ sản phẩm | Product/partition nào phải được công bố, deadline nào |
| Dependencies | Dataset/snapshot nào bắt buộc cho từng nghĩa vụ |
| Expected scope | Keys, shard, offset hoặc manifest phải có |
| Quan sát | Snapshot nào đã thấy, lúc nào, bằng chứng gì |
| Công bố | Output version nào đã hợp lệ và consumer đọc được |

Một schema khái niệm:

```text
product_obligation(
    product, partition, close_id,
    not_before, deadline, policy_version
)

required_input(
    product, partition, close_id,
    dataset, required_snapshot_or_compatibility_rule
)

partition_observation(
    dataset, partition, snapshot, observed_at,
    raw_rows, unique_rows, missing_keys, unexpected_keys,
    latest_received_at, latest_event_at
)

readiness_evidence(
    dataset, partition, snapshot,
    source_closed_at, manifest_complete,
    committed_at, quality_state, quality_evaluated_at,
    empty_confirmed, ready_at
)

publication(
    product, partition, close_id, output_version,
    input_snapshot_vector, published_at, status
)
```

Các bảng là thiết kế minh họa, không phải schema bắt buộc của một công cụ.

Khi join, bắt đầu từ nghĩa vụ/dependency rồi LEFT JOIN quan sát. Đừng bắt đầu từ các dòng đã thành công rồi hỏi phần nào còn thiếu.

Phải giữ snapshot vector của một bản công bố. Một input mới update không chứng minh bản report người dùng đang đọc đã dùng input đó. Lineage cần liên kết input đã chọn tới output thực tế.

Nếu metadata được cập nhật không nguyên tử cùng data, cần giao thức chốt và đối soát. Có timestamp `committed_at` trong một bảng không tự chứng minh đối tượng dữ liệu tương ứng đọc được.

## 13. SQL đo raw, unique và freshness theo phạm vi

Các fragment sau dùng PostgreSQL và giả định các bảng đã tồn tại. Chúng minh họa phép đo, không tự tạo database hoặc là một pipeline hoàn chỉnh.

Giả định:

- `quality_monitor.raw_events` có dataset, partition_date, snapshot_id, event_id, event_at, received_at.
- `quality_monitor.required_partition` lưu dataset/partition/snapshot cần đánh giá.
- `quality_monitor.expected_event` là registry có khóa unique theo dataset/partition/snapshot/event.
- As-of được truyền cố định cho lần đánh giá.
- Các field không parse được, missing event ID và duplicate conflict được kiểm tra riêng; query dưới không thay bước đó.

### Xuất cả partition không có row

```sql
WITH parameters AS (
    SELECT TIMESTAMPTZ '2025-08-05T06:20:00+00:00' AS as_of
),
observed AS (
    SELECT r.dataset,
           r.partition_date,
           r.snapshot_id,
           count(*) AS raw_rows,
           count(DISTINCT r.event_id) AS unique_rows,
           max(r.received_at) AS latest_received_at,
           max(r.event_at) AS latest_event_at
    FROM quality_monitor.raw_events r
    CROSS JOIN parameters p
    WHERE r.received_at <= p.as_of
    GROUP BY r.dataset, r.partition_date, r.snapshot_id
)
SELECT q.dataset,
       q.partition_date,
       q.snapshot_id,
       coalesce(o.raw_rows, 0) AS observed_raw_rows,
       coalesce(o.unique_rows, 0) AS observed_unique_rows,
       extract(epoch FROM (p.as_of - o.latest_received_at)) AS ingestion_age_seconds,
       extract(epoch FROM (p.as_of - o.latest_event_at)) AS event_tip_age_seconds,
       CASE
           WHEN o.latest_received_at IS NULL THEN 'NO_ROW_TIMESTAMP'
           WHEN o.latest_received_at > p.as_of THEN 'INVALID_FUTURE_TIME'
           ELSE 'MEASURED'
       END AS ingestion_age_state
FROM quality_monitor.required_partition q
CROSS JOIN parameters p
LEFT JOIN observed o
  ON o.dataset = q.dataset
 AND o.partition_date = q.partition_date
 AND o.snapshot_id = q.snapshot_id
WHERE q.product = 'daily_sales'
  AND q.partition_date = DATE '2025-08-04';
```

`coalesce(count,0)` ở đây chỉ nói query không quan sát được row ở phạm vi đó. Nó không biến một lỗi scan hoặc nguồn chưa xác nhận thành empty confirmed. Nếu query/connector thất bại, toàn lần quan sát phải ghi UNKNOWN/measurement failure, không phát zero giả.

Vì đã giới hạn `received_at <= as_of`, query này không đưa row tương lai vào metric. Cần một rule riêng phát hiện các timestamp nguồn/arrival bất hợp lý ngoài dữ liệu được chọn. Không suy nhánh CASE trong query đã phát hiện mọi clock anomaly.

Nếu raw lưu nhiều snapshot hoặc revision, các điều kiện scope phải tường minh. Không trộn rows của bản trước với bản mới để làm volume có vẻ đủ.

### Expected keys chưa quan sát

```sql
WITH observed_keys AS (
    SELECT DISTINCT dataset, partition_date, snapshot_id, event_id
    FROM quality_monitor.raw_events
    WHERE received_at <= TIMESTAMPTZ '2025-08-05T06:20:00+00:00'
)
SELECT e.dataset, e.partition_date, e.snapshot_id, e.event_id
FROM quality_monitor.expected_event e
LEFT JOIN observed_keys o
  ON o.dataset = e.dataset
 AND o.partition_date = e.partition_date
 AND o.snapshot_id = e.snapshot_id
 AND o.event_id = e.event_id
WHERE e.partition_date = DATE '2025-08-04'
  AND o.event_id IS NULL;
```

Thêm phép anti-join theo chiều ngược để phát hiện key không được kỳ vọng. So count alone sẽ bỏ sót trường hợp thiếu key A nhưng thừa key B.

Trong dữ liệu lớn, expected có thể là offset/shard manifest thay vì danh sách từng key. Cần chọn bằng chứng đủ mạnh theo source contract và ghi giới hạn của phép đo.

## 14. Freshness với dbt: cấu hình một mốc cụ thể

dbt có cấu hình freshness sử dụng mốc load và ngưỡng tuổi để đánh giá nguồn/model trong phạm vi phiên bản hỗ trợ. Tài liệu nêu `loaded_at_field`, `loaded_at_query`, ngưỡng warn/error và các khác biệt phiên bản. Đây là phép kiểm tra một mốc mới nhất, chưa tự chứng minh đủ partition hoặc population. [Tham chiếu dbt freshness](https://docs.getdbt.com/reference/resource-configs/freshness).

Ví dụ cho **dbt v2.0+**, trong một project/adapter đã được cấu hình:

```yaml
version: 2

sources:
  - name: operational_ingestion
    schema: raw_app
    tables:
      - name: payment_deliveries
        config:
          loaded_at_field: received_at
          freshness:
            warn_after:
              count: 5
              period: minute
            error_after:
              count: 15
              period: minute
```

Lệnh tương ứng nhánh v2:

```bash
dbt freshness --select source:operational_ingestion.payment_deliveries
```

Đây là fragment khai báo source, không bao gồm profile, adapter hoặc model. Chốt phiên bản thực tế trước khi dùng. Các bản dbt khác có vị trí cấu hình/lệnh phù hợp riêng; không tự coi snippet này chạy nguyên trên mọi bản.

Ngưỡng 5/15 phút dành cho một source hoạt động liên tục trong ví dụ. Không dùng nó để gắn lỗi cho refunds zero đã chốt hoặc payments partition ngày đã ready từ 06:27. Nếu cùng physical table phục vụ cả live và báo cáo, đặt scope/monitor riêng.

Một filter scan có thể giúp giảm chi phí, nhưng thay đổi phạm vi mà timestamp mới nhất được lấy. Nếu filter chỉ nhìn “ngày hiện tại”, nó có thể bỏ qua partition bắt buộc của báo cáo hôm trước. Cần test lại ngữ nghĩa sau khi tối ưu query.

Freshness check không tự điều phối mọi hành động sau khi có kết quả. Workflow phải đọc artifact/result, ánh xạ mức cảnh báo/chặn theo sản phẩm và giữ bằng chứng đúng run/snapshot.

## 15. Volume baseline theo mùa vụ

Không có một mức row count tốt cho mọi ngày. Baseline cần phản ánh chu kỳ nguồn và hành vi thực.

Một phương pháp khởi đầu minh họa:

1. Chọn các partition lịch sử đã hoàn tất và được chấp thuận.
2. Chỉ so cùng grain, nguồn, ngày trong tuần và khung thời gian có liên quan.
3. Tách live khỏi backfill/replay.
4. Tính median hoặc dải thống kê phù hợp.
5. Giữ ngưỡng tuyệt đối để diễn giải khi volume rất nhỏ.
6. Version baseline và quan sát false positive/false negative.

Ví dụ baseline unique của những ngày tương đương là [98, 100, 102, 100]. Median = 100. Volume 60 cho ratio 0,6 và relative deviation -40%.

Nếu policy minh họa cảnh báo ngoài [0,8;1,2], 60 là bất thường. Nhưng “volume nằm trong dải” không chứng minh đủ expected keys. Với exact registry 80 và quan sát 60, coverage vẫn là 75% dù baseline thống kê nào cho phép.

Trước khi so, chốt cùng mức trưởng thành dữ liệu:

| So sánh | Ý nghĩa |
|---|---|
| Partition hôm nay mới nhận 10 phút với ngày cũ đã chốt | Dễ báo thiếu giả |
| Partition cùng 10 phút kể từ cutoff | Có thể phù hợp để theo dõi tiến độ đến |
| Partition đã chốt so với các partition đã chốt | Phù hợp kiểm tra volume cuối |
| Raw rows đã replay so với unique history | Sai grain |
| Unique live so với unique live đã hoàn tất | Có thể dùng nếu source/contract tương đương |

Khi schema, source hoặc business flow thay đổi, baseline cũ có thể không còn so được. Một thay đổi volume cần được phân loại là lỗi dữ liệu, thay đổi thực tế hay thay đổi phép đo.

Không lấy trung bình lịch sử chứa một sự cố dài làm chuẩn mới mà không review. Cũng không xóa mọi điểm bất thường khỏi history để đồ thị đẹp; giữ lịch sử và đánh dấu lý do loại khỏi tập huấn luyện baseline.

## 16. Đo streaming: tiến độ xử lý chưa bằng readiness sản phẩm

Trong streaming, có thể theo dõi:

| Tín hiệu | Câu hỏi |
|---|---|
| Input rows/rate | Query có đang nhận dữ liệu theo phạm vi connector không? |
| Processing rate/trigger duration | Engine xử lý có theo kịp tải không? |
| Source offsets/backlog | Còn bao nhiêu tiến độ nguồn chưa xử lý? |
| Event-time distribution | Event đến thuộc thời điểm nào? |
| Watermark/state | Engine đang quản lý dữ liệu muộn và state theo cấu hình nào? |
| Sink commit/output version | Consumer có đọc được kết quả nào? |

Spark Structured Streaming cung cấp progress/status, gồm các trường về số input, tốc độ và duration qua `lastProgress`, `recentProgress` hoặc listener. Chúng hữu ích cho quan sát engine nhưng cần liên kết với output và nghĩa vụ dữ liệu của consumer. [Tài liệu Spark 3.5.7 về monitoring streaming queries](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#monitoring-streaming-queries).

Ví dụ đọc progress trong một ứng dụng đã có `query`:

```python
progress = query.lastProgress
if progress is not None:
    observed = {
        "query_id": progress.get("id"),
        "query_run_id": progress.get("runId"),
        "input_rows": progress.get("numInputRows"),
        "input_rows_per_second": progress.get("inputRowsPerSecond"),
        "processed_rows_per_second": progress.get("processedRowsPerSecond"),
        "duration_ms": progress.get("durationMs"),
    }
    print(observed)
```

Fragment không tạo Spark session/query, không xuất metric và không kiểm tra sink đã công bố. `numInputRows` của một trigger không phải volume unique của toàn ngày.

Một luồng ít sự kiện có thể có input rate bằng 0 hợp lệ. Cần source activity contract, heartbeat hoặc registry để phân biệt “không phát sinh” với “đứt nguồn”.

Một watermark không tự chứng minh mọi event trong population đã đến và không phải timestamp publication. Theo dõi sink commit và event coverage bằng bằng chứng riêng.

Đối với source offsets, độ chênh offset có thể đo tiến độ connector, chưa chắc tương đương chính xác số record usable nếu có filter, giao lại hoặc loại bản ghi. Nêu rõ đơn vị backlog.

## 17. Monitor cũng phải được theo dõi

Có ít nhất ba lỗi quan sát:

- Collector không chạy nên không có series mới.
- Exporter vẫn bị scrape nhưng phục vụ kết quả cũ.
- Query chạy nhưng không có quyền/timeout nên không xác nhận được dữ liệu.

Không đổi cả ba thành volume 0 hoặc freshness bình thường.

Một bộ metric khái niệm:

```text
dq_observation_success_unixtime
dq_observation_attempt_unixtime
dq_observation_error_total
dq_ingestion_age_seconds
dq_observed_unique_rows
dq_missing_expected_keys
dq_overdue_obligation_count
```

`dq_observation_success_unixtime` phải giữ thời điểm phép đo dữ liệu thành công, không cập nhật chỉ vì Prometheus scrape exporter. Nếu exporter trả lại cache cũ, giá trị này vẫn cũ.

Hai lớp cảnh báo minh họa trong PromQL:

```promql
time() - dq_observation_success_unixtime{
  product="daily_sales",
  environment="lab"
} > 300
```

```promql
absent_over_time(
  dq_observation_success_unixtime{
    product="daily_sales",
    environment="lab"
  }[5m]
)
```

Biểu thức đầu bắt dữ liệu quan sát quá cũ khi series còn tồn tại. Biểu thức thứ hai bắt việc không có sample trong khoảng chọn cho selector cụ thể. Prometheus cung cấp `absent`/`absent_over_time` cho các trường hợp không có series. [Tài liệu Prometheus về query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).

Một selector gộp nhiều dataset có thể vẫn có sample của dataset khỏe và bỏ sót dataset biến mất. Với nhiều nghĩa vụ, cần registry/inventory và join expected set hoặc rule theo định danh cần thiết; không giả định một `absent` tổng sẽ tìm mọi nhãn thiếu.

Không dùng event ID, run ID hoặc mọi partition lịch sử làm label metric không giới hạn. Giữ label theo product/nguồn/môi trường/rule có cardinality được quản lý; chi tiết lịch sử nằm trong registry/log/artifact có thể truy vấn.

## 18. Thiết kế cảnh báo gắn với hành động

Một cảnh báo có ích phải nói được ai cần làm gì trước thời điểm nào.

| Nhóm cảnh báo | Ví dụ | Người xử lý |
|---|---|---|
| Quan sát mất hiệu lực | Không có đánh giá thành công trong 5 phút | Đội monitor/platform |
| Freshness live | Không có dữ liệu live theo lịch hoạt động | Đội ingest/source |
| Volume | Thiếu expected keys hoặc lệch baseline | Đội source và product |
| Readiness | Đã commit nhưng quality gate chưa đạt | Đội biến đổi/chất lượng |
| Nguy cơ deadline | Qua 06:18 mà input chưa ready | Owner sản phẩm cùng đội phụ thuộc |
| Deadline thực tế | Qua 06:30 chưa công bố hoặc công bố muộn | Owner vận hành sản phẩm |

Lúc 06:20 trong fixture, cảnh báo nên có nội dung như:

```text
Product: daily_sales
Partition: 2025-08-04 UTC
State: WAITING_INPUT, planning risk
Blocking input: payments-r1
Expected/observed unique: 80/60
Missing keys: 20
Latest raw arrival: 06:19Z
Required publication deadline: 06:30Z
Latest planned input-ready time: 06:18Z
Evidence observed at: 06:20Z
Action owner: payment ingestion + report owner
```

Thông tin “latest arrival mới một phút” giúp điều tra, không làm cảnh báo thiếu keys bị hạ thành bình thường.

Có thể yêu cầu điều kiện tồn tại qua vài lần quan sát để giảm flapping. Tuy nhiên delay của alert cộng với nhịp thu thập và thời gian phản hồi phải nằm trong ngân sách; một `for: 10m` không phù hợp khi chỉ còn 5 phút tới deadline.

Ví dụ rule minh họa khi exporter đã tính nghĩa vụ theo registry:

```yaml
groups:
  - name: data-readiness-lab
    rules:
      - alert: DataObservationStale
        expr: time() - dq_observation_success_unixtime{product="daily_sales",environment="lab"} > 300
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Không có quan sát dữ liệu thành công đủ mới"

      - alert: DataObligationOverdue
        expr: dq_overdue_obligation_count{product="daily_sales",environment="lab"} > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Có nghĩa vụ dữ liệu quá hạn chưa được đáp ứng"
```

Đây là fragment Prometheus rule, chưa có exporter, scrape target, routing hoặc kênh gửi. `for` yêu cầu biểu thức duy trì trong khoảng đó trước khi alert firing; cần tính thêm evaluation/scrape delay. [Tài liệu Prometheus về alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

Nếu exporter không xuất series, hai rule trên có thể không firing vì không có phần tử đầu vào. Cần lớp absent/inventory đã nêu ở mục trước, không chỉ stale-value rule.

Dùng grouping/routing để giảm nhiều thông báo từ cùng nguyên nhân, nhưng không xóa bằng chứng của từng nghĩa vụ bị ảnh hưởng. Một sự cố payments có thể chặn nhiều sản phẩm; lineage giúp gửi một thông tin nguyên nhân kèm danh sách impact.

## 19. Khi nào được coi cảnh báo đã phục hồi?

Cần phân biệt:

```text
detector recovered
    != dữ liệu lịch sử đã được sửa
    != deadline đã được đáp ứng
    != consumer đã đọc bản đúng
```

Payments nhận đủ lúc 06:25 có thể làm volume mismatch hết. Quality/readiness chỉ đạt 06:27. Report công bố 06:38 vẫn là một lần vi phạm deadline dù monitor hiện tại đã thấy bản mới.

Giữ ít nhất:

- Thời điểm bắt đầu sự cố được quan sát.
- Thời điểm điều kiện dữ liệu trở lại hợp lệ.
- Những partition/output bị ảnh hưởng.
- Thời điểm bản sửa hoặc bản công bố dùng được.
- Deadline đã lỡ và thời lượng.
- Quyết định đối với consumer đang giữ bản cũ.
- Nguyên nhân và hành động phòng ngừa.

Nếu chỉ xóa alert sau lần ingest tiếp theo, dashboard có thể nhìn hoàn toàn xanh trong khi báo cáo sai/thiếu còn được cache. Phục hồi cần đối chiếu publication và consumer path theo hợp đồng.

Một backfill sửa ngày cũ không nên làm latest live freshness được reset. Gắn phạm vi và loại workload để biết hoạt động nào phục hồi nghĩa vụ nào.

## 20. Dashboard nên giúp trả lời câu hỏi cụ thể

Có thể tổ chức một màn hình sản phẩm với ba vùng:

| Vùng | Nội dung | Ý nghĩa |
|---|---|---|
| Nghĩa vụ | Partition, deadline, trạng thái công bố, dependency chặn | Người dùng đang chờ điều gì? |
| Chất lượng dữ liệu | Raw/unique/expected, missing/unexpected, manifest và quality | Vì sao chưa sẵn sàng? |
| Hạ tầng/quan sát | Last successful evaluation, queue/runtime, nguồn/API | Lỗi nằm ở dữ liệu hay hệ đo/thực thi? |

Không chỉ dùng một màu tổng. Màu xanh của source activity không nên che trạng thái volume mismatch. Màu UNKNOWN cần khác PASS và FAIL.

Với fixture, dashboard tại 06:20 nên làm nổi:

```text
daily_sales / 2025-08-04:
    publication: chưa có
    dependency: payments thiếu 20 expected keys
    planning risk: đã qua 06:18
    deadline: còn 10 phút
    latest observation: 06:20, đo thành công

orders:   unique100/expected100, raw105, ready06:10
payments: unique60/expected80, raw60, chưa ready
refunds:  expected0/observed0, empty confirmed, ready06:05
```

Tại 06:40, không cần coi refund stale vì thiếu row timestamp. Cần ghi report đã publish06:38, trễ8 phút, input cuối ready06:27 và pipeline dùng11 phút từ lúc input ready tới công bố.

Theo dõi volume theo chart có thể hữu ích với lịch sử dài, nhưng với một sự cố cụ thể bảng evidence thường giúp hành động nhanh hơn. Biểu đồ không thay metadata phiên bản, snapshot và lý do.

## 21. Runbook điều tra các mẫu tín hiệu

### Fresh nhưng thiếu volume

Ví dụ payments06:20: raw vừa đến nhưng chỉ60/80 keys.

Kiểm tra shard/offset nào còn thiếu, expected registry đã chốt chưa, filter/dedup có làm mất record không và collector có nhìn đủ nguồn không. Không tăng freshness threshold để “sửa” thiếu volume.

Nếu nguồn chỉ gửi một phần cuối của ngày, max event time vẫn có thể mới. Dùng expected scope và source completeness thay vì chỉ min/max timestamp.

### Volume đủ nhưng chưa ready

Kiểm tra commit, manifest, schema, quality gate và quyền đọc. Count đúng không vượt qua một quality failure.

Nếu mọi bằng chứng đã đạt nhưng registry chưa có ready transition, kiểm tra giao thức ghi metadata và bộ đối soát. Tránh tạo lại phép biến đổi lớn chỉ để làm mới timestamp.

### Zero volume

Xác định lịch/nghĩa vụ có yêu cầu phát sinh không, nguồn đã xác nhận empty chưa và query quan sát có thành công không.

- Empty confirmed: giữ manifest và coi readiness theo contract.
- Missing/unknown: tiếp tục theo dõi hoặc cảnh báo khi tới mốc.
- Query lỗi: báo measurement failure.
- Calendar không áp dụng: ghi NOT_APPLICABLE theo lịch, không tạo zero giả.

### Input ready nhưng report chưa công bố

Đo từ ready đến queue/start/publish. Kiểm tra scheduler, quota, job ngoài, quality output và publication commit.

Một asset/sự kiện chỉ nên đánh thức công việc sau điều kiện producer đã cam kết. Airflow có thể phát asset update khi task producer thành công; cần bảo đảm task đó bao trọn contract và downstream ghép đúng partition/snapshot. [Tài liệu Airflow về asset-aware scheduling](https://airflow.apache.org/docs/apache-airflow/3.4.1/authoring-and-scheduling/asset-scheduling.html).

Không coi mọi asset update cùng URI là chứng minh đủ input của một ngày nếu chưa có mapping ngày/version.

### Freshness đột nhiên âm

Kiểm tra clock, timezone, cột được chọn và giá trị tương lai. Không dùng `max(0,age)` để che lỗi mà không giữ metric anomaly.

Có thể cần tolerance clock skew, nhưng tolerance phải có lý do/đơn vị và ghi rõ. Không áp một khoảng cho mọi source một cách ngầm định.

### Metric vẫn xanh nhưng người dùng báo dữ liệu cũ

Kiểm tra monitor nhìn raw hay serving, bản output/version nào đang được consumer đọc, cache/replica lag và last successful evaluation. Có thể exporter đang lặp lại kết quả cũ hoặc query nhầm một bảng.

Đối chiếu từ consumer path ngược lineage đến input, không chỉ nhìn scheduler task success.

## 22. Giới hạn và cách mở rộng mô hình

Mã tham chiếu là mô hình hợp đồng nhỏ, không phải dịch vụ giám sát:

| Giản lược | Cần bổ sung khi triển khai |
|---|---|
| Expected key sets nằm trong bộ nhớ | Registry/manifest bền vững, quyền và retention |
| Một snapshot/đợt chốt | Version, revision và compatibility giữa nguồn |
| Không có quality failure chi tiết | Rule results, severity và mẫu lỗi |
| Không có revoked evidence | Lịch sử thu hồi và publication policy |
| Không có monitor outage | Quan sát attempt/success/error và alert riêng |
| Dữ liệu nhỏ | Truy vấn có chỉ mục, metadata/batch digest phù hợp |
| Không có lịch nghỉ | Calendar, timezone và business cutoff |
| Không có tranh chấp công bố | Commit/version pointer và khóa ý định |
| Metadata thời gian được tin | Clock quality, event semantics và kiểm chứng producer |
| Một consumer | Nhiều hợp đồng sử dụng cùng dataset |

Hàm inspect kiểm tra content event bằng ID và event time vì fixture không có amount/payload khác. Trong nguồn thật, fingerprint phải bao gồm đúng thuộc tính hoặc version dùng để phát hiện duplicate conflict. Received time của lần giao thường không phải business content.

Readiness timestamp trong fixture được tính từ bằng chứng đã biết. Với hệ phân tán, có thể có độ trễ ghi nhận metadata; hãy giữ `evidence_effective_at` và `observed_at` riêng khi cần. Không dùng backdated metadata để tuyên bố SLO đúng hạn nếu consumer thực tế chưa đọc được dữ liệu lúc đó.

Không phải mọi completeness đều có thể được đo chính xác bằng keys. Nguồn mở liên tục cần hợp đồng cutoff/offset/watermark với giới hạn rõ và quy trình late data. Tên metric phải phản ánh mức bảo đảm đó.

## 23. Bài tập thực hành

Dùng đúng fixture, đơn vị và as-of của bài.

1. Lúc06:20, ingestion age của orders và payments là bao nhiêu? Nguồn nào chưa ready?
2. Vì sao payments có freshness tốt nhưng readiness không đạt?
3. Orders có105 raw và100 unique. Raw/expected105% có cho phép kết luận thêm5 event nghiệp vụ không?
4. Refunds có0 rows và không có `max(received_at)`. Điều gì cho phép coi nó ready?
5. Nếu không có empty confirmation, count0 có được biến thành readiness PASS không?
6. Với deadline06:30, queue budget2 phút và processing/publish budget10 phút, mốc input ready kế hoạch là khi nào?
7. Lúc06:20 đã được kết luận report công bố trễ8 phút chưa? Vì sao?
8. Payments ready06:27, start06:28, publish06:38. Tính queue delay, processing/publish time và lateness.
9. Lúc06:40 payments ingestion age15 phút. Có nên áp rule live5 phút để kết luận partition báo cáo đã chốt không usable không?
10. Nếu expected80 và observed80 nhưng thiếuP060, thừaX001, count có phát hiện completeness chính xác không?
11. Một exporter tiếp tục trả metric cũ mỗi lần scrape. `absent_over_time` có đủ phát hiện không? Cần metric nào nữa?
12. Nếu cả dataset A/B dùng chung selector và A còn xuất metric, một absent query tổng có tìm B biến mất không?
13. Một backfill lịch sử tạo received_at mới. Cần tách phạm vi nào để không làm live freshness xanh giả?
14. Baseline median100, observed60. Tính ratio và deviation. Đó là bằng chứng chính xác thiếu40 event hay dấu hiệu cần điều tra?
15. Viết một runbook cho một sản phẩm của bạn: nghĩa vụ, freshness clock, volume grain, readiness predicate, deadline, alert owner và bằng chứng phục hồi.

Một bài mở rộng là làm một nguồn có max event time tương lai rồi kiểm tra hệ đo không báo “siêu tươi”. Bài khác là giữ count không đổi nhưng thay key để xác nhận volume check có lớp membership.

## 24. Tự đối chiếu

1. Orders2 phút, payments1 phút. Payments chưa ready vì thiếu20 expected keys và chưa có commit/quality pass.
2. Freshness đo lần nhận mới nhất; readiness yêu cầu đúng tập dữ liệu và các bằng chứng hoàn tất. Một phần dữ liệu vừa đến không đại diện toàn snapshot.
3. Không. Năm hàng là giao lại cùng event content; unique vẫn100. Cần phân biệt raw deliveries và business events.
4. Expected set rỗng đã được source chốt, empty confirmed, manifest complete, commit và quality pass. Không dựa vào một timestamp hàng không tồn tại.
5. Không. Có thể là dữ liệu chưa đến hoặc phép đo không đủ bằng chứng. Trạng thái cần UNKNOWN/chờ hoặc FAIL theo deadline/policy.
6. 06:18, bằng06:30 trừ12 phút.
7. Chưa. Deadline chưa qua và publication chưa có. Có planning risk vì input chưa ready sau06:18; số trễ8 phút chỉ được biết từ publish06:38.
8. Queue1 phút, xử lý/công bố10 phút, lateness8 phút. Từ input ready tới publish là11 phút.
9. Không cho cùng hợp đồng báo cáo ngày. Nó đã ready theo snapshot chốt; consumer live có thể có monitor khác và vẫn cần kiểm tra riêng.
10. Không. Count khớp nhưng membership sai. Cần missing/unexpected key checks.
11. Không nếu sample vẫn liên tục xuất hiện. Dùng timestamp của last successful data observation để tính observation age, cùng lỗi query và lớp absent.
12. Không đủ. Cần expected inventory/registry hoặc selector/rule theo định danh bắt buộc để nhận ra series B thiếu.
13. Tách live/backfill, event scope, snapshot/partition và lớp đang đo; received_at mới của replay không chứng minh luồng live có event mới.
14. Ratio0,6, deviation-40%. Là dấu hiệu bất thường theo baseline; muốn nói thiếu chính xác phải có exact expected population/contract.
15. Hồ sơ đạt khi người trực biết dữ liệu nào đáng ra phải tồn tại, tín hiệu nào đang không đạt, ai xử lý và tiêu chí phục hồi là gì.

Trong báo cáo, ghi cả giá trị và mẫu số/đơn vị. “Volume75%” chưa đủ nếu người đọc không biết75% của expected keys, raw baseline hay shard count.

## 25. Mẫu hồ sơ theo dõi và báo cáo

```yaml
monitor_contract:
  product: daily_sales
  partition: "2025-08-04"
  close_id: close-2025-08-04-r1
  timezone: UTC
  event_window:
    start: "2025-08-04T00:00:00Z"
    end_exclusive: "2025-08-05T00:00:00Z"
  not_before: "2025-08-05T06:00:00Z"
  publication_deadline: "2025-08-05T06:30:00Z"
  planned_input_ready_by: "2025-08-05T06:18:00Z"
  inputs: [orders, payments, refunds]
  expected_scope: sealed_key_registry
  raw_volume_grain: received_delivery
  unique_volume_grain: business_event
  empty_policy: explicit_source_confirmation_required

observation_0620:
  observed_at: "2025-08-05T06:20:00Z"
  measurement_state: SUCCESS
  orders:
    raw_rows: 105
    unique_rows: 100
    expected_rows: 100
    duplicate_excess: 5
    ingestion_age_seconds: 120
    ready_at: "2025-08-05T06:10:00Z"
  payments:
    raw_rows: 60
    unique_rows: 60
    expected_rows: 80
    missing_keys: 20
    ingestion_age_seconds: 60
    ready_at: null
  refunds:
    raw_rows: 0
    unique_rows: 0
    expected_rows: 0
    ingestion_age_seconds: null
    ingestion_age_reason: NO_ROW_TIMESTAMP
    empty_confirmed: true
    ready_at: "2025-08-05T06:05:00Z"
  product_state: WAITING_INPUT
  planning_risk: true

final_observation:
  observed_at: "2025-08-05T06:40:00Z"
  inputs_ready_at: "2025-08-05T06:27:00Z"
  started_at: "2025-08-05T06:28:00Z"
  published_at: "2025-08-05T06:38:00Z"
  product_state: PUBLISHED_LATE
  deadline_lateness_seconds: 480
  output_version: "<tham chiếu bản thực sự công bố>"
  input_snapshot_vector: "<tham chiếu đã được dùng>"
  incident_owner: "<người chịu trách nhiệm>"
```

Đây là hồ sơ review của fixture, không phải file cấu hình có thể nạp vào một orchestrator hay thư viện. Báo cáo thực cần rule/code version, registry/master version, query evidence và trạng thái hệ đo.

Khi chưa tự chạy mã hoặc hệ thống thật, ghi kết quả là kỳ vọng/chưa đo. Không dùng bảng trong bài làm bằng chứng triển khai đã đạt SLO.

Một báo cáo có ích phải giúp consumer phân biệt ba trạng thái: dữ liệu đang đến gần đây, phạm vi dữ liệu đã đủ và kết quả đã thực sự sẵn sàng đúng lúc họ cần.
