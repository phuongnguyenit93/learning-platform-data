# Gửi một giao dịch sau khi cửa sổ đã hết hạn lưu và đối chiếu với báo cáo điều chỉnh theo lô

## 1. Mục tiêu và cách thực hành

Khi một cửa sổ đã hết thời gian giữ, sự kiện tới sau không còn được cộng vào trạng thái streaming của cửa sổ đó. Điều này không có nghĩa giao dịch biến mất khỏi nguồn hoặc không còn cần báo cáo. Một luồng Data Engineering cần giải thích được phần chênh giữa số live và số tính lại từ lịch sử.

Bài dùng tình huống **`cua-so-doanh-thu` — Chốt doanh thu khi có giao dịch đến muộn** đã được cung cấp. Trọng tâm là:

- Đưa E5 tới sau watermark làm W0 hết thời gian giữ.
- Phân biệt giao dịch mới quá hạn với E2 lặp.
- Giữ danh sách điều chỉnh hoặc dùng nhật ký đầu vào để đối chiếu.
- Tính lại từ toàn bộ sự kiện duy nhất.
- Phát bản thay thế theo khóa cửa sổ và kiểm soát phát lại.
- Lặp thí nghiệm với thời gian giữ 0.

Phần tham chiếu dùng Python 3.11 thuần để mô tả chính xác hợp đồng. Phần engine dùng **Apache Beam Python SDK 2.78.0 với DirectRunner và TestStream**; Flink được trình bày bằng cấu hình window/side output tương ứng. Package Beam được cố định tại [bản 2.78.0](https://pypi.org/project/apache-beam/2.78.0/).

Mã và assertion trong bài **chưa được chạy khi biên soạn**. Kết quả số là kỳ vọng suy ra từ dữ liệu và hợp đồng, không phải chứng nhận runner hay benchmark. Mô hình Python là oracle của bài, không được gọi là một engine streaming production.

Ngày UTC `2025-01-01` được tự chọn làm mốc chuyển HH:mm:ss thành Unix timestamp. Đề chỉ yêu cầu cùng một ngày UTC; việc chọn ngày không thay đổi thứ tự hoặc khoảng thời gian. `amount` giữ nguyên đơn vị trong dữ kiện, không tự gán là đồng hay cent.

## 2. Dữ liệu cần giữ nguyên

Các dòng dưới đây theo thứ tự nhận của **một luồng đã hợp nhất**. Dòng watermark mang tiến độ toàn luồng do bộ kiểm thử phát:

```csv
kind,received_at,event_id,event_at,amount,watermark
event,10:01:00,E1,10:00:20,30,
event,10:03:00,E2,10:02:00,40,
event,10:05:10,E3,10:05:00,50,
watermark,10:05:20,,,,10:05:10
event,10:05:30,E4,10:04:00,20,
event,10:05:40,E2,10:02:00,40,
watermark,10:07:30,,,,10:07:10
event,10:08:00,E5,10:04:50,10,
watermark,10:12:30,,,,10:12:10
```

Hợp đồng của thí nghiệm:

- Cửa sổ năm phút theo event time, gồm đầu và loại cuối.
- Dedup theo event_id trước tổng.
- Bản đầu khi watermark vượt cuối cửa sổ.
- Giữ thêm hai phút theo watermark; sự kiện mới hợp lệ tới trong khoảng giữ làm phát tổng tích lũy cập nhật.
- Khi hết thời gian giữ, mọi sự kiện **mới** quá hạn cần được ghi riêng.
- Các bản tổng thay thế theo khóa cửa sổ, không cộng như các giao dịch mới.

Ký hiệu:

```text
W0 = [10:00:00, 10:05:00)
W1 = [10:05:00, 10:10:00)
```

E3 có event time đúng 10:05:00 nên thuộc W1. E4 và E5 đều thuộc W0 nhưng đến khi cửa sổ ở hai giai đoạn khác nhau.

Không sắp xếp lại trace theo event_at trước khi chạy streaming. Nếu làm vậy, E5 có thể tới trước watermark và thí nghiệm không còn khảo sát sự kiện quá hạn.

## 3. Bốn loại bản ghi và kết quả không được trộn

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Giao dịch mới được nhận vào cửa sổ | E1, E2, E3; thêm E4 nếu giữ hai phút | Cộng một lần vào tổng |
| Bản sao giống hệt | E2 ở 10:05:40 | Không cộng; giữ audit duplicate |
| Giao dịch mới quá hạn | E5; thêm E4 nếu giữ 0 | Ghi điều chỉnh hoặc đối chiếu từ raw |
| Bản tổng được phát | W0=70 rồi W0=90 | Thay thế theo khóa và phiên bản |

Nếu E2 lặp được ghi vào danh sách “cần cộng thêm”, báo cáo điều chỉnh sẽ sai. Dedup không được quên E2 chỉ vì state W0 đã bị dọn.

Tương tự, số tổng 70 không phải một giao dịch đầu vào. Khi nhận bản 90, bảng phục vụ phải thay 70 bằng 90. Cộng 70 + 90 làm đếm lại phần doanh thu cũ.

Trong trường hợp cùng event_id nhưng timestamp/amount khác, cần quy tắc xung đột hoặc version nghiệp vụ. Mã tham chiếu của bài báo lỗi, không tự chọn một bản. Dữ kiện đã cho chỉ có bản sao E2 giống hệt.

## 4. Chứng minh E5 đến sau khi cửa sổ hết thời gian giữ

Với thời gian giữ hai phút:

```text
W0 end exclusive:        10:05:00
Hạn giữ theo hợp đồng:   10:07:00
Watermark trước E5:      10:07:10
E5 received_at:          10:08:00
E5 event_at:             10:04:50
```

Watermark 10:07:10 được nhận ở 10:07:30, trước E5 trong trace. Vì nó đã vượt cả end W0 và end cộng hai phút, E5 không còn được sửa accumulator W0.

E4 khác:

```text
Watermark hiện hành lúc E4 đến: 10:05:10
Hạn giữ W0:                    10:07:00
E4 received_at:                10:05:30
```

E4 đến sau lần phát đầu nhưng trước hạn giữ theo watermark, nên có thể thay W0 từ 70 thành 90.

Không dùng phép tính “received_at trừ event_at có lớn hơn hai phút không” để quyết định điều này. Đề quy định thời gian giữ theo **watermark và cuối cửa sổ**, không phải TTL tính từ từng sự kiện hoặc đồng hồ xử lý.

Ở Flink, timer cửa sổ dùng ranh giới nội bộ end-1 millisecond; Beam dùng ranh giới timestamp của window/runner. Fixture đặt các watermark cách xa điểm biên nên không phụ thuộc khác biệt đó. Các test đúng bằng end hoặc đúng bằng cleanup boundary cần hợp đồng riêng.

## 5. Đề đối chiếu: đừng xem đáp án thay cho quan sát

Trước khi chạy mã, người học cần dự đoán:

1. Bản tổng nào được phát tại watermark đầu?
2. E4 có sửa bản tổng không?
3. E2 lặp thuộc danh sách nào?
4. Khi watermark 10:07:10 đi qua, W0 còn state để sửa không?
5. Sau khi gửi E5, W0 thay đổi hay có một record điều chỉnh?
6. Tại watermark cuối, W1 là bao nhiêu?
7. Nếu chạy bù từ unique raw, W0 có khác live không?

Sau đó mới đối chiếu với phần số liệu ở cuối luồng thực hành. Khi ghi biên bản, phân biệt:

| Nhãn | Ý nghĩa |
|---|---|
| Kỳ vọng | Suy ra từ hợp đồng và dữ liệu |
| Quan sát | Thực sự thu từ một lần chạy engine |
| Chênh lệch | Quan sát khác kỳ vọng, cần giải thích |
| Chưa kiểm tra | Chưa có bằng chứng chạy cho điều kiện đó |

Không dùng oracle Python tự tạo để tuyên bố Beam hoặc Flink đã thực thi đúng. Oracle giúp xác định kỳ vọng; test engine mới kiểm tra triển khai cụ thể.

## 6. Tạo nhật ký đầu vào có thể replay

Hai khối Python ở mục 6–8 nối theo thứ tự trong một tệp lab `reconcile_reference.py`. Phần đầu:

```python
import csv
from io import StringIO
from datetime import datetime, timezone

DAY = "2025-01-01"
WINDOW_SECONDS = 5 * 60

TRACE_CSV = """kind,received_at,event_id,event_at,amount,watermark
event,10:01:00,E1,10:00:20,30,
event,10:03:00,E2,10:02:00,40,
event,10:05:10,E3,10:05:00,50,
watermark,10:05:20,,,,10:05:10
event,10:05:30,E4,10:04:00,20,
event,10:05:40,E2,10:02:00,40,
watermark,10:07:30,,,,10:07:10
event,10:08:00,E5,10:04:50,10,
watermark,10:12:30,,,,10:12:10
"""

def at(hhmmss):
    value = datetime.fromisoformat(
        f"{DAY}T{hhmmss}+00:00"
    )
    return int(value.timestamp())

def clock(seconds):
    return datetime.fromtimestamp(
        seconds, timezone.utc
    ).strftime("%H:%M:%S")

def window_key(event_time):
    start = (event_time // WINDOW_SECONDS) * WINDOW_SECONDS
    return (start, start + WINDOW_SECONDS)

def read_trace():
    result = []
    previous_received = None

    for raw in csv.DictReader(StringIO(TRACE_CSV)):
        row = {
            "kind": raw["kind"],
            "received_at": at(raw["received_at"])
        }
        if previous_received is not None:
            assert row["received_at"] >= previous_received
        previous_received = row["received_at"]

        if row["kind"] == "event":
            row.update({
                "event_id": raw["event_id"],
                "event_at": at(raw["event_at"]),
                "amount": int(raw["amount"])
            })
        elif row["kind"] == "watermark":
            row["watermark"] = at(raw["watermark"])
        else:
            raise ValueError(row["kind"])

        result.append(row)

    return result

TRACE = read_trace()
```

Nhật ký này có cả thứ tự, timestamp nhận và watermark. Nếu chỉ lưu năm event duy nhất mà mất lịch watermark, vẫn tính được batch truth nhưng không tái tạo được chính xác việc event nào được streaming chấp nhận lúc đến.

Ngược lại, chỉ lưu các dòng output tổng không đủ biết giao dịch nào tạo phần thiếu. Một tổng chênh 10 không tự chứng minh event_id gây ra nó là E5 nếu không có lineage hoặc raw input phù hợp.

Trong vận hành cần source locator ổn định, phiên bản schema, policy và ranh giới snapshot. Danh sách Python ở đây chỉ dành cho chín record điều khiển/đầu vào hữu hạn, không phải thiết kế lưu raw production.

## 7. Mô hình tham chiếu: phát, giữ, hết hạn và điều chỉnh

Nối các hàm sau vào tệp lab. Chúng thực hiện hợp đồng theo từng dòng nhận; không gọi Flink hoặc Beam:

```python
def simulate(keep_seconds):
    if keep_seconds not in (0, 120):
        raise ValueError("Lab chỉ khảo sát giữ 0 hoặc 120 giây")

    seen = {}
    states = {}
    panes = []
    latest = {}
    adjustments = []
    duplicates = []
    history = []
    watermark = None

    def emit(key, state, row):
        state["revision"] += 1
        state["fired"] = True
        output = {
            "window": key,
            "revision": state["revision"],
            "amount": state["amount"],
            "members": tuple(sorted(state["members"])),
            "observed_at": row["received_at"],
            "watermark": watermark
        }
        panes.append(output)
        latest[key] = output

    for row in TRACE:
        if row["kind"] == "watermark":
            new_watermark = row["watermark"]
            if watermark is not None and new_watermark < watermark:
                raise ValueError("Watermark không được lùi")
            watermark = new_watermark

            removed = []
            for key in sorted(list(states)):
                state = states[key]

                # Hợp đồng oracle dùng 'vượt' theo nghĩa >.
                if watermark > key[1] and not state["fired"]:
                    emit(key, state, row)

                if watermark > key[1] + keep_seconds:
                    del states[key]
                    removed.append(key)

            history.append({
                "received_at": row["received_at"],
                "watermark": watermark,
                "active_windows": tuple(sorted(states)),
                "removed_windows": tuple(removed)
            })
            continue

        event_id = row["event_id"]
        fingerprint = (row["event_at"], row["amount"])

        if event_id in seen:
            if seen[event_id] != fingerprint:
                raise ValueError(f"Payload xung đột: {event_id}")
            duplicates.append(dict(row))
            continue

        # Dedup sống độc lập với state của cửa sổ.
        seen[event_id] = fingerprint
        key = window_key(row["event_at"])

        expired = (
            watermark is not None
            and watermark > key[1] + keep_seconds
        )
        if expired:
            adjustments.append({
                **row,
                "window": key,
                "watermark": watermark,
                "reason": "NEW_EVENT_AFTER_WINDOW_RETENTION"
            })
            continue

        state = states.setdefault(
            key,
            {
                "amount": 0,
                "members": set(),
                "revision": 0,
                "fired": False
            }
        )
        state["amount"] += row["amount"]
        state["members"].add(event_id)

        if watermark is not None and watermark > key[1]:
            emit(key, state, row)

    return {
        "keep_seconds": keep_seconds,
        "panes": panes,
        "latest": latest,
        "adjustments": adjustments,
        "duplicates": duplicates,
        "history": history,
        "seen_ids": tuple(sorted(seen))
    }


def batch_truth():
    unique = {}

    for row in TRACE:
        if row["kind"] != "event":
            continue

        event_id = row["event_id"]
        if event_id in unique:
            previous = unique[event_id]
            if (
                previous["event_at"],
                previous["amount"]
            ) != (
                row["event_at"],
                row["amount"]
            ):
                raise ValueError(f"Payload xung đột: {event_id}")
            continue

        unique[event_id] = dict(row)

    totals = {}
    for row in unique.values():
        key = window_key(row["event_at"])
        item = totals.setdefault(
            key,
            {"amount": 0, "members": set()}
        )
        item["amount"] += row["amount"]
        item["members"].add(row["event_id"])

    truth = {
        key: {
            "amount": item["amount"],
            "members": tuple(sorted(item["members"]))
        }
        for key, item in totals.items()
    }
    return truth, unique


def reconcile(latest):
    truth, unique = batch_truth()
    report = []

    for key in sorted(set(truth) | set(latest)):
        expected = truth.get(
            key, {"amount": 0, "members": ()}
        )
        live = latest.get(
            key, {"amount": 0, "members": ()}
        )

        expected_ids = set(expected["members"])
        live_ids = set(live["members"])

        if not live_ids <= expected_ids:
            raise AssertionError(
                "Live có event_id không thuộc snapshot chuẩn"
            )

        live_amount_from_ids = sum(
            unique[event_id]["amount"]
            for event_id in live_ids
        )
        if live["amount"] != live_amount_from_ids:
            raise AssertionError(
                "Tổng live không khớp các event_id đã ghi nhận"
            )

        missing_ids = sorted(expected_ids - live_ids)
        missing_amount = sum(
            unique[event_id]["amount"]
            for event_id in missing_ids
        )
        delta = expected["amount"] - live["amount"]

        if missing_amount != delta:
            raise AssertionError(
                "Chênh lệch không chỉ do các sự kiện chưa tính"
            )

        report.append({
            "window": key,
            "live_amount": live["amount"],
            "batch_amount": expected["amount"],
            "delta": delta,
            "missing_ids": tuple(missing_ids)
        })

    return report
```

Oracle giữ `members` để kiểm chứng đúng E5 là phần thiếu. Đây là bằng chứng thuận tiện cho năm event_id của fixture. Không giữ toàn bộ id của mọi cửa sổ lớn trong RAM chỉ để bắt chước lab; sản xuất có thể dùng bảng lineage/accepted-event bền vững hoặc đối chiếu theo source locator.

Hàm batch bỏ qua các dòng watermark và thứ tự đến khi tính số chuẩn toàn lịch sử. Nó vẫn kiểm tra xung đột event_id, không `dropDuplicates` một cách tùy ý khi payload khác.

`reconcile` có điều kiện mạnh: live phải là tập con hợp lệ của snapshot unique và tổng phải khớp các id đó. Nếu không đúng, nó báo lỗi thay vì gán mọi chênh lệch là “late data”.

Trường hợp dữ liệu nguồn có sửa/xóa, nhiều currency, khoản âm hợp lệ hoặc nhiều phiên bản giao dịch cần một hợp đồng khác. Bài không dùng các tình huống đó để giải thích số 140/150.

## 8. Assertion cho oracle và báo cáo theo lô

Nối phần kiểm tra dưới đây để có một chương trình tham chiếu tự chứa:

```python
def verify_reference():
    w0 = (at("10:00:00"), at("10:05:00"))
    w1 = (at("10:05:00"), at("10:10:00"))

    keep_two = simulate(120)
    keep_zero = simulate(0)

    assert [
        (row["window"], row["amount"])
        for row in keep_two["panes"]
    ] == [
        (w0, 70),
        (w0, 90),
        (w1, 50)
    ]

    assert [
        (row["window"], row["amount"])
        for row in keep_zero["panes"]
    ] == [
        (w0, 70),
        (w1, 50)
    ]

    assert [
        row["event_id"]
        for row in keep_two["adjustments"]
    ] == ["E5"]

    assert [
        row["event_id"]
        for row in keep_zero["adjustments"]
    ] == ["E4", "E5"]

    for result in (keep_two, keep_zero):
        assert [
            row["event_id"]
            for row in result["duplicates"]
        ] == ["E2"]

    assert sum(
        row["amount"]
        for row in keep_two["latest"].values()
    ) == 140

    assert sum(
        row["amount"]
        for row in keep_zero["latest"].values()
    ) == 120

    truth, unique = batch_truth()
    assert len(unique) == 5
    assert truth[w0]["amount"] == 100
    assert truth[w1]["amount"] == 50

    report_two = reconcile(keep_two["latest"])
    report_zero = reconcile(keep_zero["latest"])

    assert [
        (row["delta"], row["missing_ids"])
        for row in report_two
    ] == [(10, ("E5",)), (0, ())]

    assert [
        (row["delta"], row["missing_ids"])
        for row in report_zero
    ] == [(30, ("E4", "E5")), (0, ())]

    for label, result, report in [
        ("L=120", keep_two, report_two),
        ("L=0", keep_zero, report_zero)
    ]:
        print(label)
        for row in report:
            start, end = row["window"]
            print({
                "window": f"[{clock(start)},{clock(end)})",
                **{
                    key: value
                    for key, value in row.items()
                    if key != "window"
                }
            })

    return keep_two, keep_zero


if __name__ == "__main__":
    verify_reference()
```

Các assertion là tiêu chí để người học tự chạy, chưa phải kết quả đã thực thi. Thời gian tính toán của script này không đo chi phí Flink hoặc Beam.

Chạy lại script tạo lại state tham chiếu từ trace, không ghi thêm giao dịch vào một sink thật. Không dùng việc replay oracle nhiều lần để tuyên bố cơ chế ghi production đã idempotent.

Bảng báo cáo điều chỉnh có dạng:

| Chính sách | Cửa sổ | Live | Batch unique | Chênh cần giải thích | Event_id chưa tính |
|---|---|---:|---:|---:|---|
| Giữ 2 phút | W0 | 90 | 100 | +10 | E5 |
| Giữ 2 phút | W1 | 50 | 50 | 0 | Không |
| Giữ 0 | W0 | 70 | 100 | +30 | E4, E5 |
| Giữ 0 | W1 | 50 | 50 | 0 | Không |

Cột `batch_amount` là giá trị đích sau đối soát. Cột `delta` là chênh lệch so với baseline live đã cố định. Chúng là hai cách biểu diễn khác nhau và có yêu cầu retry khác nhau.

## 9. Bằng chứng cần có trước khi gửi E5 trong engine

Một test engine cần dựng đúng thứ tự:

```text
E1 → E2 → E3
→ watermark 10:05:10
→ E4 → E2 lặp
→ watermark 10:07:10
→ E5
→ watermark 10:12:10
```

Điều cần chứng minh ở điểm ngay trước E5:

- W0 đã phát 70 rồi được cập nhật 90 ở chính sách giữ hai phút.
- Watermark của luồng đã vượt hạn giữ W0.
- State cửa sổ không còn nhận cập nhật W0 theo policy.
- Dấu dedup của E2 vẫn còn để không tạo adjustment giả.
- Raw event E5 vẫn được lưu trong nguồn kiểm thử/audit.

Không gọi `sleep(120)` rồi gửi E5 như một kiểm tra event-time expiration. Processing time tiến không tự thay watermark của nguồn.

Khi source là tập hữu hạn, cuối nguồn có thể làm watermark lên vô hạn. Nếu chỉ nhìn output cuối, bạn không biết E5 đã được xử lý trước hay sau watermark 10:07:10. Cần TestStream hoặc nguồn kiểm thử có tín hiệu watermark rõ.

Trong Beam, TestStream cho phép thêm event có timestamp rồi advance watermark theo các bước. Xem [API TestStream 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.testing.test_stream.html).

Bài dùng đúng watermark toàn luồng đã cho. Nó không đo việc các partition nguồn thực tế phối hợp watermark, idleness hoặc network delay. Những yếu tố đó cần một test khác có nhiều input và hợp đồng riêng.

## 10. Thiết lập tương ứng trong Flink

Với Flink DataStream 1.20.x, cấu hình điều kiện phát và nơi nhận quá hạn là:

```java
// uniqueEvents đã có event timestamp từ event_at,
// watermark đúng theo các control record,
// và đã dedup event_id trước cửa sổ.

OutputTag<Event> adjustments =
    new OutputTag<Event>("expired-new-events") {};

SingleOutputStreamOperator<Revenue> totals =
    uniqueEvents
        .keyBy(event -> "ALL")
        .window(
            TumblingEventTimeWindows.of(Time.minutes(5))
        )
        .trigger(EventTimeTrigger.create())
        .allowedLateness(Time.minutes(2))
        .sideOutputLateData(adjustments)
        .aggregate(
            new SumAmount(),
            new IncludeWindowAndRevision()
        );

DataStream<Event> expiredEvents =
    totals.getSideOutput(adjustments);
```

Đây là **khối cấu hình operator**, không phải một chương trình Java đầy đủ. `Event`, `Revenue`, `SumAmount` và `IncludeWindowAndRevision` là các kiểu/hàm ứng dụng cần triển khai theo schema và hợp đồng đã nêu.

`SumAmount` cộng amount của unique events; hàm bổ sung metadata phải mang start/end window và version phát. Không purge accumulator sau bản 70 nếu cần bản sau là 90.

Gắn `expiredEvents` với một sink bền vững hoặc sink kiểm thử. Với trace giữ hai phút, nhánh đó cần có E5. Giữ bằng không thì cấu hình `Time.minutes(0)`, nhánh có E4 và E5. E2 phải bị dedup trước đó.

Flink cho phép nhận dữ liệu quá muộn qua `sideOutputLateData`; trigger event time có thể phát cập nhật khi record muộn còn được giữ. Xem [window và late side output của Flink](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/).

Việc chỉ khai báo OutputTag nhưng không đọc/gắn sink không đáp ứng yêu cầu lưu danh sách điều chỉnh. Nhánh duplicate cần được lưu khác với nhánh sự kiện mới quá hạn.

Một cửa sổ đã phát bản đầu chưa chắc đã hết vòng đời. E4 là kiểm tra cho sự khác biệt đó; E5 là kiểm tra sau khi hết vòng đời.

Phần Beam tiếp theo đưa ra một pipeline TestStream đầy đủ để khảo sát cùng trace, đồng thời dùng audit và batch reconciliation khi không có nhánh quá hạn trực tiếp.

## 11. Chuẩn bị Beam TestStream và state khử trùng

Phần engine có thể đặt trong tệp riêng `beam_expired_event_lab.py`, cùng thư mục với `reconcile_reference.py`. Trong môi trường Python 3.11 riêng, người học chuẩn bị:

```powershell
python -m pip install apache-beam==2.78.0
```

Đây là lệnh hướng dẫn, chưa được chạy trong quá trình viết bài. Không cài chồng dependency lên môi trường production đang hoạt động.

Các khối mục 11–14 nối thành một tệp engine lab:

```python
from typing import Tuple

import apache_beam as beam
from apache_beam import coders, pvalue
from apache_beam.options.pipeline_options import PipelineOptions
from apache_beam.testing.test_stream import TestStream
from apache_beam.testing.util import assert_that, equal_to
from apache_beam.transforms.trigger import (
    AfterWatermark, AfterCount, AccumulationMode
)
from apache_beam.transforms.userstate import (
    ReadModifyWriteStateSpec
)
from apache_beam.transforms.window import (
    FixedWindows, TimestampedValue
)

from reconcile_reference import (
    TRACE, at, simulate, reconcile
)


def build_test_stream():
    pair_coder = coders.TupleCoder(
        (coders.StrUtf8Coder(), coders.VarIntCoder())
    )
    stream = TestStream(coder=pair_coder)

    for row in TRACE:
        if row["kind"] == "watermark":
            stream = stream.advance_watermark_to(
                row["watermark"]
            )
        else:
            stream = stream.add_elements([
                TimestampedValue(
                    (row["event_id"], row["amount"]),
                    row["event_at"]
                )
            ])

    return stream.advance_watermark_to_infinity()


class DeduplicateEvent(beam.DoFn):
    SEEN = ReadModifyWriteStateSpec(
        "event-fingerprint",
        coders.StrUtf8Coder()
    )

    def process(
        self,
        element,
        timestamp=beam.DoFn.TimestampParam,
        seen=beam.DoFn.StateParam(SEEN)
    ):
        event_id, amount = element
        fingerprint = f"{timestamp.micros}:{amount}"
        previous = seen.read()

        if previous is not None:
            if previous != fingerprint:
                raise ValueError(
                    f"Payload xung đột: {event_id}"
                )
            yield pvalue.TaggedOutput(
                "duplicates", element
            )
            return

        seen.write(fingerprint)
        yield element
```

Input là cặp `(event_id, amount)`, có timestamp đi kèm do TestStream gán từ event_at. `received_at` không được dùng như event timestamp; toàn bộ trace gốc vẫn ở module tham chiếu để audit.

Trước khi chia fixed window, DoFn dùng event_id làm khóa của state ở phạm vi GlobalWindow mặc định. DoFn không đặt timer xóa dấu đã thấy trong lab hữu hạn. Vì vậy E2 còn được nhận diện sau khi cửa sổ báo cáo đã hết hạn ở chế độ giữ 0.

ReadModifyWriteStateSpec là API state giá trị của Beam; xem [Beam user state 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.userstate.html).

Không sao chép chính sách “giữ mọi id đến hết đời job” sang production. Cần định nghĩa horizon dedup, chi phí state, replay và xung đột event_id. TTL của dedup và allowed lateness của báo cáo là hai quyết định khác nhau.

Terminal watermark kết thúc TestStream được dùng để hoàn thành test. Ba watermark trong trace đã đủ xử lý cả hai cửa sổ; không dùng riêng output sau infinity để kết luận E5 được gửi đúng lúc. Việc E5 được thêm sau advance 10:07:10 nằm ngay trong builder kiểm thử.

## 12. Kết hợp tổng và bằng chứng membership cho fixture nhỏ

Nối tiếp tệp engine:

```python
class SumWithEvidence(beam.CombineFn):
    def create_accumulator(self):
        return {}

    def add_input(self, accumulator, event):
        event_id, amount = event

        if event_id in accumulator:
            if accumulator[event_id] != amount:
                raise ValueError(
                    f"Amount xung đột: {event_id}"
                )
        else:
            accumulator[event_id] = amount

        return accumulator

    def merge_accumulators(self, accumulators):
        merged = {}
        for accumulator in accumulators:
            for event_id, amount in accumulator.items():
                if event_id in merged:
                    if merged[event_id] != amount:
                        raise ValueError(
                            f"Amount xung đột: {event_id}"
                        )
                else:
                    merged[event_id] = amount
        return merged

    def extract_output(self, accumulator):
        return (
            sum(accumulator.values()),
            tuple(sorted(accumulator))
        )


class DescribePane(beam.DoFn):
    def process(
        self,
        element,
        window=beam.DoFn.WindowParam,
        pane=beam.DoFn.PaneInfoParam
    ):
        business_key, value = element
        amount, members = value

        window_key = (
            window.start.micros // 1_000_000,
            window.end.micros // 1_000_000
        )

        yield (
            window_key,
            int(pane.index),
            amount,
            tuple(members)
        )
```

Accumulator giữ map event_id → amount chỉ để đưa bằng chứng vào kết quả lab. Năm id của fixture làm cấu trúc này nhỏ và hữu hạn.

Production có thể chỉ cần sum trong state, còn accepted-event ledger lưu ở storage có khả năng đối chiếu. Giữ mọi id trong mỗi cửa sổ lớn sẽ làm tăng state và chi phí checkpoint; không coi evidence accumulator là tối ưu mặc định.

Dedup chính đã nằm trước cửa sổ. Việc combiner kiểm tra id lần nữa giúp phép merge evidence nhất quán; không thay thế dedup trước late filtering. Nếu chỉ dedup trong combiner, một bản sao tới sau expiry không nhất thiết còn có dấu để được phân loại đúng.

Output chứa pane index để chọn bản cuối trong **một lần test cùng epoch**. Không dùng pane index đơn lẻ làm version duy nhất xuyên mọi restart, runner và backfill.

Tuple window là [start,end) theo giây UTC. Sử dụng epoch integer giúp tránh so sánh chuỗi giờ bị mất ngày/múi giờ.

## 13. Gắn trigger, thời gian giữ và đối chiếu pane

```python
class CheckEngineReport:
    def __init__(self, keep_seconds):
        self.keep_seconds = keep_seconds

    def __call__(self, actual_rows):
        rows = list(actual_rows)
        expected = simulate(self.keep_seconds)

        actual_content = sorted(
            (row[0], row[2], tuple(row[3]))
            for row in rows
        )
        expected_content = sorted(
            (
                row["window"],
                row["amount"],
                row["members"]
            )
            for row in expected["panes"]
        )

        assert actual_content == expected_content

        latest = {}
        for key, pane_index, amount, members in rows:
            candidate = {
                "window": key,
                "revision": pane_index,
                "amount": amount,
                "members": tuple(members)
            }
            previous = latest.get(key)

            if (
                previous is None
                or pane_index > previous["revision"]
            ):
                latest[key] = candidate
            elif pane_index == previous["revision"]:
                assert (
                    amount,
                    tuple(members)
                ) == (
                    previous["amount"],
                    previous["members"]
                )

        actual_report = reconcile(latest)
        expected_report = reconcile(expected["latest"])
        assert actual_report == expected_report

        total = sum(
            item["amount"] for item in latest.values()
        )
        assert total == (
            140 if self.keep_seconds == 120 else 120
        )


def run_beam_lab(keep_seconds):
    if keep_seconds not in (0, 120):
        raise ValueError(keep_seconds)

    options = PipelineOptions([
        "--runner=DirectRunner",
        "--streaming"
    ])

    with beam.Pipeline(options=options) as pipeline:
        source = pipeline | "InputTrace" >> build_test_stream()

        keyed = (
            source
            | "DeclareEventKey" >> beam.Map(
                lambda value: value
            ).with_output_types(Tuple[str, int])
        )

        branches = (
            keyed
            | "Deduplicate" >> beam.ParDo(
                DeduplicateEvent()
            ).with_outputs(
                "duplicates", main="unique"
            )
        )

        report_input = (
            branches.unique
            | "KeyRevenue" >> beam.Map(
                lambda event: ("ALL", event)
            ).with_output_types(
                Tuple[str, Tuple[str, int]]
            )
        )

        pane_totals = (
            report_input
            | "FiveMinuteWindows" >> beam.WindowInto(
                FixedWindows(5 * 60),
                trigger=AfterWatermark(
                    late=AfterCount(1)
                ),
                allowed_lateness=keep_seconds,
                accumulation_mode=(
                    AccumulationMode.ACCUMULATING
                )
            )
            | "SumAndEvidence" >> beam.CombinePerKey(
                SumWithEvidence()
            )
            | "DescribePane" >> beam.ParDo(
                DescribePane()
            )
        )

        assert_that(
            pane_totals,
            CheckEngineReport(keep_seconds),
            label="CheckPanesAndReconciliation"
        )

        duplicate_ids = (
            branches.duplicates
            | "DuplicateIds" >> beam.Map(
                lambda event: event[0]
            )
        )

        assert_that(
            duplicate_ids,
            equal_to(["E2"]),
            label="CheckDuplicateClassification"
        )
```

Cấu hình có:

| Thành phần | Lựa chọn |
|---|---|
| Window | FixedWindows 300 giây |
| Early firing | Không cấu hình |
| Main firing | AfterWatermark |
| Late firing | AfterCount(1), nhận từng sự kiện mới được phép |
| Accumulation | ACCUMULATING |
| Allowed lateness | 120 hoặc 0 giây |
| Dedup | Trước window, giữ cả test |
| Expired-event side output | Không có trong WindowInto/Combine của ví dụ |
| Điều chỉnh | Raw trace + membership output + batch reconciliation |

AfterWatermark hỗ trợ nhánh late trigger; accumulating panes giữ ý nghĩa tổng tích lũy. Xem [API trigger của Beam](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.trigger.html).

Cấu hình này không yêu cầu một final pane rỗng để chốt thêm lần nữa. Matcher đang kiểm tra đúng các bản tổng không rỗng của hợp đồng. Nếu runner hoặc cấu hình khác phát thêm pane, cần đọc pane metadata và điều kiện closing; không âm thầm xóa output khác rồi báo cùng số lần phát.

`assert_that` materialize đầu ra kiểm thử để đối chiếu, chỉ phù hợp tập nhỏ của bài. Nó không là sink production hoặc cách thu toàn bộ stream thực về driver. Xem [Beam testing utilities](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.testing.util.html).

## 14. Chạy hai lần engine độc lập

Phần cuối tệp engine:

```python
if __name__ == "__main__":
    run_beam_lab(120)
    run_beam_lab(0)
```

Hai pipeline độc lập không dùng chung state; đầu vào mỗi pipeline là nguyên trace. Chạy `reconcile_reference.py` giúp kiểm tra oracle riêng; chạy `beam_expired_event_lab.py` mới kiểm tra thực thi Beam cụ thể.

Nếu lỗi cài đặt, serialization, coder, runner hoặc state API xảy ra, dừng để điều tra. Không coi bất kỳ exception nào là “E5 đã bị loại đúng”.

Khi test hoàn tất thành công, các assertion kiểm tra:

- Các pane có tổng và membership đúng.
- E2 chỉ xuất hiện ở duplicate một lần.
- Bản cuối theo từng window đúng.
- Chênh lệch batch được gắn đúng E5 hoặc E4/E5.
- Thêm E5 không tạo một pane W0 mới ngoài kỳ vọng.

Test này **không** đo commit đích bền vững, failure recovery, scaling hoặc throughput. Nó dùng raw trace được đóng băng để làm rõ hậu quả của expiry.

Không dùng output của oracle thay cho `actual_rows` trong matcher. Nếu thay như vậy, chương trình chỉ tự kiểm tra mô hình với chính nó và không còn bằng chứng về Beam.

## 15. Vì sao danh sách điều chỉnh của Beam được dựng bằng đối chiếu?

Pipeline Beam phía trên không có nhánh từ window operator trả E5 đã bị loại. Cả E5 và các record khác vẫn có trong nhật ký `TRACE`; kết quả pane lưu membership của phần được tính.

Với L=2:

```text
Unique input W0:       E1, E2, E4, E5
Members bản cuối W0:  E1, E2, E4
Phần thiếu:           E5
Amount phần thiếu:    10
```

Với L=0:

```text
Unique input W0:       E1, E2, E4, E5
Members bản cuối W0:  E1, E2
Phần thiếu:           E4, E5
Amount phần thiếu:    30
```

Đây là cách đối chiếu được hợp đồng cho phép khi công cụ không trực tiếp xuất record quá hạn. Nó không tạo một API late side output mà Beam chưa có trong cấu hình đó.

Trong sản xuất, “unique input trừ accepted ledger” cần cùng snapshot và cùng phạm vi. Một event chưa được xử lý do backlog không được gán nhầm là “đã quá hạn”. Cần xác nhận progress/commit bao phủ phạm vi trước khi tính thiếu.

Nếu chỉ có tổng theo cửa sổ mà không có membership/accepted ledger, có thể tính chênh tiền nhưng chưa chắc xác định từng event gây ra. Nhiều tổ hợp giao dịch khác nhau có thể cho cùng tổng 10.

Bài giữ membership vì fixture nhỏ. Với hệ thống lớn, lưu bảng accepted-event/source-position hoặc dùng audit tại ranh giới lọc có thể tốt hơn giữ mọi id trong accumulator.

## 16. Đọc kết quả khi giữ hai phút

Các kết quả cần tự đối chiếu:

| Mốc trong trace | Doanh thu hiện tại | Điều chỉnh | Duplicate |
|---|---|---|---|
| Watermark 10:05:10 | W0=70; W1 chưa phát | Chưa có | Chưa có |
| E4 lúc 10:05:30 | W0 thay thành 90 | Chưa có | Chưa có |
| E2 lúc 10:05:40 | Không đổi W0 | Không có giao dịch mới | E2 |
| Watermark 10:07:10 | W0 hết thời gian giữ | Chưa có record mới quá hạn | E2 |
| E5 lúc 10:08:00 | W0 vẫn 90 | E5=10 | E2 |
| Watermark 10:12:10 | W0=90, W1=50 | E5=10 | E2 |

Số lần phát doanh thu **không rỗng** theo cấu hình của bài:

```text
W0: 70 → 90     : 2 lần
W1: 50          : 1 lần
Toàn luồng      : 3 lần
```

Tổng bản cuối là `90 + 50 = 140`. Tổng ba bản phát là 210 nhưng không có ý nghĩa doanh thu mới, vì 70 đã được thay bằng 90.

Danh sách điều chỉnh có đúng E5, không có E2. Tổng lượng cần bổ sung từ nguồn unique là 10; batch truth là 150.

Ở mốc watermark đầu, cửa sổ đã **phát bản đầu** chứ chưa phải kết thúc mọi cơ hội cập nhật. Hai khái niệm “đã phát” và “hết thời gian giữ” cần hiện rõ trong tài liệu sản phẩm; gọi cả hai là “đã chốt” mà không định nghĩa có thể gây nhầm.

## 17. Kết quả khi thời gian giữ bằng không

Thay `keep_seconds` bằng 0 trong oracle và Beam; với Flink thay allowed lateness về 0. Giữ nguyên dedup và thứ tự trace.

| Cửa sổ | Live cuối | Batch unique | Delta |
|---|---:|---:|---:|
| W0 | 70 | 100 | +30 |
| W1 | 50 | 50 | 0 |
| Cả hai | 120 | 150 | +30 |

Hai event mới quá hạn là E4=20 và E5=10. E2 lặp vẫn được bỏ bởi dedup ở trước cửa sổ.

Số lần phát không rỗng giảm thành hai: W0=70 và W1=50. Không có bản cập nhật W0=90 trong lần chạy này.

So sánh hai chính sách:

| Đại lượng | Giữ 2 phút | Giữ 0 |
|---|---:|---:|
| Bản đầu W0 | 70 | 70 |
| Bản cuối W0 | 90 | 70 |
| Bản cuối W1 | 50 | 50 |
| Tổng live | 140 | 120 |
| Tổng adjustment mới | 10 | 30 |
| Số bản doanh thu không rỗng | 3 | 2 |
| Duplicate bị bỏ | E2 | E2 |

Giảm thời gian giữ không làm bản đầu xuất hiện sớm hơn trên trace này. Nó giảm khả năng sửa bản đầu, chuyển thêm E4 sang quy trình batch.

Không kết luận “giữ 0 tốt hơn vì ít state” hoặc “giữ 2 tốt hơn vì tổng lớn hơn” chỉ từ fixture. Cần SLA, độ trễ thực của nguồn, chi phí giữ state và quy trình đối soát.

## 18. Đo riêng lần phát và chi phí state

Độ trễ theo đồng hồ giả lập:

| Cửa sổ | End | Watermark làm phát đầu | received_at control | Chậm sau end |
|---|---|---|---|---|
| W0 | 10:05:00 | 10:05:10 | 10:05:20 | 20 giây |
| W1 | 10:10:00 | 10:12:10 | 10:12:30 | 2 phút 30 giây |

Đây là thời gian của đề, không phải processing latency thật. Lần cập nhật W0=90 xảy ra theo mốc nhận E4 lúc 10:05:30, sau bản đầu 10 giây trong đồng hồ giả lập.

Chi phí state cần tách:

| State | Giữ 2 phút | Giữ 0 |
|---|---|---|
| Tổng/membership W0 sau watermark đầu | Còn giữ để nhận E4 | Có thể dọn theo policy |
| Tổng/membership W1 | Còn giữ đến tiến độ phù hợp | Còn giữ đến tiến độ phù hợp |
| Dedup E2 | Giữ để bỏ bản sao | Vẫn phải giữ độc lập |
| Audit/raw | Giữ đủ để đối chiếu | Giữ đủ để đối chiếu |
| Điều chỉnh | Ít hơn trong fixture | Thêm E4 cần xử lý |

Mô hình Python có `history` để xem các cửa sổ còn sống sau mỗi watermark. Đó là state **của oracle**, không phải byte state được runner báo.

Nếu tự đo engine, ghi thêm số key/window state, byte, thời gian checkpoint, thời gian phục hồi và kích thước evidence/ledger. Không lấy số lượng dict Python làm byte RocksDB hoặc byte state Beam runner.

Accumulator `SumWithEvidence` giữ membership để kiểm chứng nên nặng hơn sum thuần. Khi so hai chính sách, giữ cùng một kiểu accumulator; đừng so một bên sum thuần với một bên lưu toàn bộ id rồi quy mọi chênh cho allowed lateness.

## 19. Tạo báo cáo điều chỉnh từ một snapshot đã hoàn tất

Một báo cáo batch nên xác định rõ baseline:

```text
Raw snapshot:
  Phạm vi nguồn đã cố định, gồm E1–E5 và bản sao E2.

Unique rule:
  event_id; payload giống nhau mới là duplicate.

Live baseline:
  Bản cuối theo từng cửa sổ của epoch/policy đã chọn.

Completion boundary:
  Đã quan sát watermark cuối 10:12:10
  và đầu ra liên quan đã được commit/thu thập.

Kết quả:
  Giá trị batch chuẩn và delta theo từng window.
```

Nếu lấy raw snapshot mới hơn live progress, bạn có thể thấy “phần thiếu” chỉ vì query chưa xử lý kịp. Trước khi gán reason quá hạn, cần bằng chứng event đã tới sau expiry hoặc trace/progress xác nhận chính sách loại nó.

Báo cáo giữ hai phút có thể biểu diễn:

```text
report_id: reconcile-cua-so-doanh-thu-L120-snapshot1
baseline_epoch: live-L120
source_snapshot: trace-v1
window: W0
live_amount: 90
batch_amount: 100
delta: 10
supporting_event_ids: [E5]
reason: NEW_EVENT_AFTER_WINDOW_RETENTION
```

Báo cáo giữ 0 là baseline khác, với live 70, batch 100, delta 30 và hai id E4/E5. Không dùng delta 30 của policy 0 để cộng vào live 90 của policy 2.

Nếu snapshot có sửa dữ liệu, không mặc định “toàn bộ delta dương là late revenue”. Cần kiểm tra dedup, update, delete, currency, schema, filter và phiên bản logic. Các guard của oracle bắt một số bất nhất, không bao phủ mọi trường hợp sản xuất.

Không tính một delta toàn bảng rồi phân bổ ngẫu nhiên xuống cửa sổ. Khóa cửa sổ phải được giữ trong báo cáo để sửa đúng phần dữ liệu.

## 20. Hai cách công bố: thay giá trị hay áp dụng delta

### Cách A — Thay bằng giá trị batch chuẩn

Theo khóa `(report_epoch, business_key, window_start, window_end)`, lưu giá trị batch_amount mới.

```text
W0 live:    90
W0 batch:  100

Công bố:
  W0 = 100 của phiên bản đối soát,
  không phải W0 = 90 + 100.
```

Một lần ghi lại cùng phiên bản và cùng nội dung là no-op; nội dung khác cùng version cần được báo xung đột. Các request cũ không được làm lùi phiên bản.

Có thể ghi một bảng đối soát/epoch riêng rồi chuyển người đọc qua phiên bản đã xác nhận. Việc công bố nhiều cửa sổ cần ranh giới nhất quán nếu reader yêu cầu một snapshot đồng bộ.

### Cách B — Áp dụng khoản delta có định danh

Nếu đích giữ một bảng số dư và cần cộng +10, phải chống áp dụng lại cùng correction:

```text
Trong một transaction của đích:
  nếu correction_id chưa được áp dụng:
      tăng W0 thêm 10
      ghi correction_id vào ledger
  nếu đã áp dụng:
      không tăng lần nữa
Commit cả dữ liệu và ledger cùng nhau.
```

Chỉ unique constraint ở bảng ledger chưa đủ nếu cập nhật số tiền và dấu ledger được commit rời nhau. Lỗi ở giữa có thể làm cộng lặp hoặc bỏ khoản chưa áp dụng.

`correction_id` phải gắn baseline, source snapshot, policy và khóa window. UUID mới ở mỗi lần retry làm cùng khoản +10 trông như một yêu cầu mới.

Hai cách đều có thể hợp lệ theo sản phẩm. Phép thay giá trị thường dễ suy luận hơn cho báo cáo tổng; delta hữu ích khi đích có giao thức điều chỉnh rõ, nhưng cần kiểm tra baseline và retry chặt chẽ.

Không dùng cùng một cột amount để khi thì mang tổng 100, khi thì mang delta 10 mà không có loại record. Schema cần nói rõ semantics.

## 21. Tái chạy báo cáo điều chỉnh mà không cộng hai lần

Ví dụ lỗi:

```text
Lần 1:
  Batch tìm thấy E5 và cộng +10 vào W0, thành 100.
  Driver lỗi trước khi ghi "đã xong".

Lần 2:
  Chạy lại cùng batch và lại cộng +10.
  W0 thành 110.
```

Nguồn unique không ngăn lỗi này, vì cùng event chỉ xuất hiện một lần trong snapshot nhưng hiệu ứng đích đã được áp dụng hai lần.

Các điều kiện cần có:

- Định danh snapshot và report ổn định qua retry.
- Output deterministic cho cùng snapshot/logic.
- Cơ chế commit nguyên tử hoặc idempotent ở đích.
- Reader biết epoch/version nào đang có hiệu lực.
- Audit lưu correction đã công bố và transaction liên quan.

Với output tổng, có thể dùng conditional upsert theo version hoặc publish snapshot mới. Với delta, gắn idempotency key vào khoản điều chỉnh và ledger transaction.

Không dùng biến Python `processed = set()` làm ledger bền vững. Driver restart sẽ quên set. Không dựa vào “thư mục đã tồn tại” nếu thư mục có thể thuộc ghi dở hoặc chưa được publish nhất quán.

Pane index trong Beam và revision trong Flink chỉ có ý nghĩa trong scope đã xác định. Khi replay từ state mới, số thứ tự có thể bắt đầu lại. Namespace epoch giúp phân biệt replay với retry.

Mã kiểm thử của bài không thực hiện commit production. Việc assert cùng số liệu khi chạy lại test chỉ chứng minh dữ liệu tính toán, chưa chứng minh external sink không có hiệu ứng lặp.

## 22. So sánh Spark, Flink và Beam theo đúng phạm vi

| Thành phần | Flink DataStream | Beam với cấu hình của bài | Spark Structured Streaming |
|---|---|---|---|
| Phát đầu theo watermark | EventTimeTrigger | AfterWatermark | Output theo mode và micro-batch, không cùng API trigger |
| Nhận muộn sau bản đầu | Allowed lateness và trigger | Allowed lateness + late trigger | Không có cặp main firing/allowed lateness giống hệt |
| Tổng tích lũy | Accumulator không purge | ACCUMULATING panes | Aggregate value cần được sink diễn giải đúng |
| Sự kiện mới quá hạn | sideOutputLateData | Raw/audit reconciliation trong ví dụ | Raw/audit reconciliation nếu không có toán tử tùy chỉnh |
| Watermark điều khiển của trace | Có thể phát qua nguồn/generator kiểm thử | TestStream | Không đưa cột CSV thành API advance-watermark native |
| Bản cuối theo hợp đồng | Có thể cấu hình trực tiếp cho fixture | Kiểm tra bằng TestStream | Cần adapter/state machine nếu muốn đúng lịch control |

Spark `withWatermark` suy ra tiến độ từ event time và hoạt động cùng kế hoạch micro-batch. Không gán trực tiếp “giữ hai phút sau bản đầu” cho tham số delay của nó. Xem [DataFrame.withWatermark 3.5.10](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Chuẩn đối chiếu bản cuối:

| Chính sách/sản phẩm | W0 | W1 | Tổng |
|---|---:|---:|---:|
| Live theo hợp đồng, giữ 2 phút | 90 | 50 | 140 |
| Live theo hợp đồng, giữ 0 | 70 | 50 | 120 |
| Batch từ unique raw | 100 | 50 | 150 |

Các số này áp dụng khi triển khai **cùng hợp đồng**. Với Spark native aggregate khác cơ chế, không khẳng định nó tự cho 140/120 chỉ bằng cách đặt một chuỗi delay. Nếu dùng adapter theo trace, ghi rõ đó là logic ứng dụng và kiểm chứng riêng.

Spark batch có thể tính chuẩn 100/50 từ unique raw, nhưng phép tính batch không tái tạo các lần phát 70→90. Đây là sản phẩm đối soát, không phải bằng chứng cùng semantics streaming.

Số lần phát cần ghi riêng: Flink/Beam cấu hình một main pane, late mỗi record hợp lệ và không early pane có kỳ vọng 3 bản không rỗng với L=2, 2 bản với L=0. Spark có thể phát số bản khác theo batch và mode dù final value trùng.

Không xếp hạng engine từ chín dòng trace. Ca này kiểm tra semantics và audit, không đo throughput, latency hạ tầng hoặc chi phí toàn cụm.

## 23. Những kiểm tra giúp phân biệt lỗi thực sự

| Quan sát | Điều cần kiểm tra |
|---|---|
| W0 thành 130 ở L=2 | E2 có bị cộng hai lần không? |
| E5 làm W0 thành 100 ngay trong live L=2 | E5 có thật sự tới sau watermark cleanup không? |
| Adjustment L=0 có E2 | Dedup đã quên dấu khi window hết hạn? |
| Sum các pane thành 210 | Có đang cộng các bản tổng thay vì lấy bản cuối không? |
| Batch W0 thành 140 | Raw E2 lặp có bị bỏ trước tổng không? |
| Delta W0=10 nhưng thiếu event_id | Có đủ accepted ledger/membership để kết luận nguyên nhân không? |
| Live tổng 150 trên một lần replay khác | Có vô tình sort theo event_at trước khi xử lý không? |
| Chờ lâu rồi E5 vẫn vào window | Có đang dùng processing time thay watermark không? |
| Sau rerun, bảng thành 110 | Khoản correction +10 có bị áp dụng hai lần không? |
| Native Spark khác số lần phát | Đã cố định mode, batch boundary và adapter control chưa? |

Không tìm cách “đạt số 140” bằng cách hardcode bỏ E5. Cần điều kiện thời gian tổng quát; thay đổi thứ tự watermark/event phải làm mô hình phản ứng theo hợp đồng.

Không gọi mọi dòng không có ở live là quá hạn. Nó có thể là duplicate, invalid, chưa xử lý, cửa sổ chưa phát hoặc lỗi sink. Cần phân loại bằng dữ kiện.

Trong thí nghiệm này, raw events đều hợp lệ và watermark cuối đủ xa cho cả W0/W1. Các điều kiện đó giúp gắn phần thiếu với expiry; dữ liệu thực thường cần nhiều kiểm tra hơn.

## 24. Bài tập

Làm phần đề trước rồi xem phần tự đối chiếu.

### Bài 1 — Gửi E5 đúng thời điểm

- Watermark gần nhất trước E5 là bao nhiêu?
- Hạn giữ W0 theo hợp đồng hai phút là mốc nào?
- Vì sao chờ hai phút processing time chưa thay cho hai dòng control trong trace?
- Nếu đưa E5 trước watermark 10:07:10, bạn đang kiểm tra cùng tình huống không?

### Bài 2 — Tính live và batch

- Nêu các event_id tạo W0=90 trong live giữ hai phút.
- Nêu các event_id tạo W0=100 trong batch.
- Chênh theo W0/W1 và chênh toàn luồng là bao nhiêu?
- Bản sao E2 có thuộc adjustment không?

### Bài 3 — Giữ bằng không

- E4 được streaming nhận hay đưa vào adjustment?
- E2 lặp cần được phân loại thế nào?
- Số bản doanh thu không rỗng là bao nhiêu?
- Tính tổng live, adjustment mới và batch unique.

### Bài 4 — Membership và nguyên nhân

Bạn chỉ có live W0=90, batch W0=100.

- Hai số đó có tự chứng minh E5 là nguyên nhân duy nhất không?
- Cần thêm bằng chứng nào?
- Vì sao source snapshot phải khớp với progress/commit live?

### Bài 5 — Tổng hay delta?

Report chứa `batch_amount=100`, `delta=10`, baseline live=90.

- Có được append 100 rồi cộng với live 90 không?
- Nếu áp delta 10 hai lần, kết quả sai thành bao nhiêu?
- Nêu hai cách công bố có thể tái chạy an toàn.

### Bài 6 — Batch chưa xong

Raw snapshot đã có E5, nhưng live chưa qua watermark cuối và W1 chưa phát.

- Có được gọi toàn bộ số chưa có ở sink là dữ liệu quá hạn không?
- Cần ranh giới hoàn tất nào trước khi reconciliation?
- Cửa sổ chưa phát và cửa sổ đã hết hạn khác nhau ra sao?

### Bài 7 — So sánh framework

- Trong cấu hình Flink, đâu là nơi lấy record quá hạn?
- Trong Beam của bài, danh sách E5 được xác định thế nào?
- Vì sao Spark watermark delay không tự là Flink allowed lateness?
- Nêu bản cuối chuẩn từng cửa sổ cho ba sản phẩm.

### Bài 8 — Chi phí state và dedup

Một người muốn xóa dấu event_id ngay khi W0 hết thời gian giữ để tiết kiệm state.

- E2 lặp trong chế độ L=0 có thể bị phân loại sai thế nào?
- Horizon dedup có cần giống allowed lateness không?
- Evidence accumulator của lab có phù hợp giữ mọi id trên bảng rất lớn không?

## 25. Tự đối chiếu

**Bài 1.** Watermark trước E5 là 10:07:10, đã vượt hạn W0 10:07:00. Processing time không tự là event-time progress. Đưa E5 trước control đó làm thay lịch đến và không còn cùng test “sau expiry”; phải tính kỳ vọng mới.

**Bài 2.** Live W0 có E1/E2/E4, tổng 90. Batch thêm E5, tổng 100. Chênh W0=10, W1=0, toàn luồng=10. E2 lặp là duplicate, không phải adjustment mới.

**Bài 3.** E4 vào adjustment, E2 vẫn bị dedup. Có hai bản không rỗng: W0=70 và W1=50. Live=120, adjustment mới=30 từ E4/E5, batch unique=150.

**Bài 4.** Chưa. Có thể có nhiều tổ hợp giao dịch hoặc lỗi khác cho cùng chênh 10. Cần raw unique, accepted ledger/membership hoặc trace phân loại, cùng policy và completion boundary. Raw mới hơn progress có thể chứa backlog chưa xử lý, không phải dữ liệu bị loại.

**Bài 5.** Không, 100 là giá trị thay thế; cộng với 90 thành 190 là sai semantics. Delta +10 lặp làm W0=110. Có thể publish snapshot/version tổng chuẩn bằng upsert có kiểm soát hoặc áp correction id cùng ledger và cập nhật nguyên tử.

**Bài 6.** Không. W1 có thể chưa có output vì chưa đủ watermark, không phải event bị loại. Cần snapshot và tiến độ/commit bao phủ phạm vi; với ca này watermark cuối và output tương ứng phải được xác nhận. “Chưa phát” còn có khả năng hoàn tất theo tiến độ, “hết hạn” là không còn nhận sửa cửa sổ theo policy.

**Bài 7.** Flink dùng getSideOutput của OutputTag đã gắn trên window bằng sideOutputLateData. Beam của bài đối chiếu raw unique với membership bản cuối. Spark dùng cơ chế theo event time/micro-batch khác và không nhận trực tiếp control watermark của trace. Chuẩn: L=2 là 90/50, tổng 140; L=0 là 70/50, tổng 120; batch là 100/50, tổng 150.

**Bài 8.** E2 có thể bị quên và ghi nhầm thành event mới quá hạn. Dedup horizon là hợp đồng riêng, cần bao phủ bản sao/replay thích hợp; không mặc định bằng thời gian giữ window. Evidence map giữ mọi id chỉ hợp lý cho fixture nhỏ; sản xuất cần thiết kế state và audit theo quy mô.

## 26. Biên bản kết quả nên tách ba sản phẩm

Kết thúc thực hành, một biên bản có thể ghi:

```text
Context: cua-so-doanh-thu

Live L=120:
  W0=90, W1=50, tổng=140
  Các bản không rỗng: W0 70→90, W1 50

Live L=0:
  W0=70, W1=50, tổng=120
  Các bản không rỗng: W0 70, W1 50

Batch unique:
  W0=100, W1=50, tổng=150

Điều chỉnh:
  L=120: E5, +10
  L=0: E4 và E5, +30

Duplicate:
  E2 lần nhận 10:05:40, không cộng thêm

Bằng chứng engine:
  Tự điền version, runner, log/pane/side output,
  không thay bằng kết quả oracle.

Công bố:
  Tự điền snapshot/epoch, baseline và cơ chế chống phát lại.
```

Một sự kiện quá hạn có thể bị cửa sổ streaming từ chối nhưng vẫn thuộc doanh thu cần đối soát. Giữ raw có thể replay, phân loại duplicate đúng và công bố bản điều chỉnh theo khóa/phiên bản giúp giải thích được chênh lệch giữa 140, 120 và 150.