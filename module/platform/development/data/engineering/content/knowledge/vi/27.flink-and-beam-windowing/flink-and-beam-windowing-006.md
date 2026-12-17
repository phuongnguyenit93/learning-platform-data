# Đối chiếu Spark, Flink và Beam trên cùng nhật ký khi chính sách nhận dữ liệu muộn thay đổi

## 1. So sánh kết quả cần bắt đầu từ hợp đồng thời gian

Cùng một nhật ký giao dịch có thể tạo ra hai báo cáo luồng hợp lệ: tổng 140 khi giữ cửa sổ thêm hai phút và tổng 120 khi thời gian giữ bằng 0. Báo cáo chạy bù từ đầy đủ sự kiện duy nhất là 150. Ba con số này có ý nghĩa khác nhau; sự khác biệt không tự chứng minh engine tính sai.

Trong module **DATA_ENGINEERING**, việc đối chiếu cần nối được luồng thu thập, phép tổng hợp, bảng báo cáo trong kho dữ liệu/lakehouse, nhật ký điều chỉnh và tác vụ chạy bù. Đây cũng là cơ sở kiểm tra chất lượng, theo dõi nguồn gốc dữ liệu và vận hành DataOps.

Bài dùng tình huống **cua-so-doanh-thu** để trả lời bốn câu hỏi:

1. Khi đổi chính sách nhận muộn, sự kiện nào thay đổi đường đi?
2. Spark, Flink và Beam có thực sự dùng cùng tiến độ thời gian hay chỉ có tham số cùng ghi “hai phút”?
3. Bản cuối theo từng cửa sổ, số lần phát và chi phí state thay đổi thế nào?
4. Replay hoặc backfill công bố lại đầu ra ra sao để không cộng trùng, không ghi lùi?

Tài liệu cung cấp một reference model Python có thể tự chạy và các mẫu cấu hình để đối chiếu engine. **Các chương trình chưa được thực thi trên Spark, Flink hoặc Beam khi soạn bài**. Kết quả số là kỳ vọng suy ra từ dữ kiện. Không gọi chúng là benchmark, log cluster hoặc bằng chứng ba triển khai native đã chạy giống nhau.

## 2. Nhật ký và hợp đồng phải giữ nguyên

### 2.1. Toàn bộ đầu vào

Dùng đồng hồ giả lập trong cùng một ngày UTC. Thứ tự dòng là thứ tự nhận. Amount giữ nguyên là **đơn vị tiền theo trường amount**; đề không cung cấp loại tiền hay phép quy đổi.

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

Dòng `watermark` là control record phát tiến độ **toàn luồng đã hợp nhất**. Nó không là giao dịch có amount 0 và không tự trở thành event có timestamp mới nhất.

Ba loại thời gian/phạm vi cần tách rõ:

| Dữ kiện | Vai trò |
|---|---|
| received_at | Thứ tự và thời điểm nhận của harness |
| event_at | Timestamp dùng gán cửa sổ |
| watermark | Tiến độ do harness cung cấp, điều khiển firing/admission/cleanup |

Không suy watermark từ max(event_at) của các event trong bảng. Nếu dùng cách tạo watermark đó, phải báo là thí nghiệm khác.

### 2.2. Khóa và hai cửa sổ

Tất cả events trong fixture thuộc một business key doanh thu hợp nhất, gọi là `revenue-all`. `event_id` dùng khử trùng, không phải key để tách năm tổng doanh thu khác nhau.

Cửa sổ năm phút theo event time, gồm đầu và loại cuối:

```text
W0 = [10:00:00, 10:05:00)
W1 = [10:05:00, 10:10:00)

W0: E1, E2, E4, E5
W1: E3
```

E3 đúng 10:05:00 thuộc W1. E4/E5 vẫn thuộc W0 dù nhận sau 10:05. Không chuyển giao dịch muộn sang cửa sổ nhận để làm báo cáo có vẻ đầy đủ.

### 2.3. Hai policy, hai lần chạy độc lập

**P120 — giữ 120 giây theo watermark:**

- Dedup event_id trước tổng hợp và trước phân loại adjustment.
- Phát bản đầu khi watermark vượt cuối cửa sổ.
- Giữ aggregate state tới horizon cuối cửa sổ cộng 120 giây.
- Unique event tới sau lần phát đầu nhưng còn trong horizon làm phát tổng tích lũy mới.
- Unique event tới sau horizon được ghi riêng để điều chỉnh.
- Sink thay thế giá trị theo key/window, không cộng các phiên bản tổng.

**P0 — giữ 0 giây:**

Cùng mọi quy tắc khác, nhưng không có khoảng giữ sau khi watermark qua cuối cửa sổ. E4/E5 quá hạn. Dedup vẫn phải nhớ E2; giảm aggregate retention không tự xóa yêu cầu identity.

Hai policy chạy trên state và output namespace riêng. Không chạy P120 rồi đổi biến thành 0 trong cùng state và coi đó là một phép chạy lại độc lập.

### 2.4. “Hai phút” được tính từ đâu?

Với W0:

```text
window end         = 10:05:00
P120 horizon       = 10:07:00
marker phát đầu    = 10:05:10
marker qua horizon = 10:07:10
```

Horizon không là received_at của lần phát đầu cộng hai phút. Nó cũng không là điều kiện “event_at cách watermark dưới hai phút” cho từng record. Đây là horizon của **cửa sổ** trên trục tiến độ event time.

Ở các API thực tế, timestamp cuối cửa sổ và dấu bằng tại cleanup phụ thuộc độ phân giải/quy tắc SDK. Fixture có markers cách biên 10 giây, nên không cần quyết định equality ở đúng 10:05:00 hoặc 10:07:00 để giải các con số.

### 2.5. Tổng raw, unique và backfill

Có sáu event deliveries:

```text
30 + 40 + 50 + 20 + 40 + 10 = 190
```

E2 lần thứ hai có cùng ID và payload, nên loại 40:

```text
unique event IDs = 5
unique amount   = 150

backfill W0 = 30 + 40 + 20 + 10 = 100
backfill W1 = 50
backfill total = 150
```

Fixture không có cùng ID khác payload. Reference model sẽ báo conflict nếu gặp trường hợp đó, thay vì âm thầm chọn một phiên bản. Chính sách correction/version nghiệp vụ là một thiết kế riêng nếu được bổ sung.

## 3. Bảng đối chiếu chuẩn của tình huống

### 3.1. Timeline P120

| Bước nhận | Watermark hiệu lực sau bước | Diễn biến aggregate | Current đã công bố | Adjustment mới |
|---|---|---|---|---|
| E1, nhận 10:01:00 | Chưa có marker qua end | W0 = 30 | Chưa có | Không |
| E2, nhận 10:03:00 | Như trước | W0 = 70 | Chưa có | Không |
| E3, nhận 10:05:10 | Như trước | W1 = 50, W0 = 70 | Chưa có | Không |
| Marker nhận 10:05:20 | 10:05:10 | W0 phát 70, còn giữ | W0 = 70 | Không |
| E4, nhận 10:05:30 | 10:05:10 | W0 cộng 20, phát 90 | W0 = 90 | Không |
| E2 lặp, nhận 10:05:40 | 10:05:10 | Dedup, không cộng 40 | W0 = 90 | Không |
| Marker nhận 10:07:30 | 10:07:10 | W0 hết horizon | W0 = 90 | Không |
| E5, nhận 10:08:00 | 10:07:10 | W0 không nhận thêm | W0 = 90 | E5 = 10 |
| Marker nhận 10:12:30 | 10:12:10 | W1 phát 50; qua horizon W1 | W0 = 90, W1 = 50 | Không |

E3 tới không tự làm W0 phát. Tới dòng marker tiếp theo, harness mới báo tiến độ 10:05:10.

Khi marker cuối vượt cả end và horizon W1, W1 vẫn phải công bố 50 đã nhận trước đó rồi hoàn tất lifecycle theo contract. Không xóa pending accepted aggregate trước khi phát chỉ vì một bước watermark nhảy qua nhiều mốc.

### 3.2. Timeline P0 khác ở đúng những điểm nào?

Tại marker đầu, W0 phát 70 nhưng không còn khoảng nhận muộn. E4 được ghi adjustment 20. E2 lặp vẫn bị dedup và không tạo adjustment. E5 là adjustment 10. Marker cuối công bố W1 = 50.

| Đại lượng | P120 | P0 | Giải thích chênh lệch |
|---|---:|---:|---|
| W0 cuối luồng | 90 | 70 | E4 được P120 nhận thêm |
| W1 cuối luồng | 50 | 50 | E3 không bị policy này loại |
| Tổng current | 140 | 120 | Chênh đúng 20 của E4 |
| Unique events vào aggregate | 4 | 3 | Khác admission của E4 |
| Adjustment IDs | E5 | E4, E5 | E2 không thuộc adjustment |
| Adjustment amount | 10 | 30 | Chênh 20 |
| Backfill unique total | 150 | 150 | Không đổi raw history |

P0 không nói E4/E5 là giao dịch vô giá trị. Nó chỉ nói báo cáo streaming theo policy này không nhận chúng vào aggregate đã đóng.

### 3.3. Đếm lần phát khác đếm phiên bản còn giữ

Theo cấu hình không early firing và cập nhật mỗi unique late event:

```text
P120:
  W0: 70 ON_TIME
  W0: 90 LATE
  W1: 50 ON_TIME
  → 3 lần phát logic, 2 rows current

P0:
  W0: 70 ON_TIME
  W1: 50 ON_TIME
  → 2 lần phát logic, 2 rows current
```

Bản 70 là **ON_TIME** theo thuật ngữ Beam, nhưng còn tạm thời về nghiệp vụ ở P120. Không có EARLY trigger trong thí nghiệm này. Late update là 90, không phải 20, vì payload là cumulative total.

Không tự thêm một pane 90 ở lúc cleanup W0. GC là một thay đổi lifecycle state, không mặc nhiên là một lần công bố cùng số tiền. Nếu runner/closing policy thực tế phát thêm, ghi riêng để giải thích.

Các counts trên là logical emissions theo hợp đồng/cấu hình. Retries của sink, bundle deliveries và micro-batch rows không tự tương đương với pane count.

### 3.4. Điều kiện bảo toàn cuối fixture

Sau marker cuối, tất cả cửa sổ trong fixture đã đủ tiến độ để công bố và qua horizon:

```text
P120: current 140 + adjustments 10 = unique 150
P0:   current 120 + adjustments 30 = unique 150
```

Trước khi W1 phát, không áp phương trình này cho riêng current output mà quên 50 đang chờ công bố. Một bộ đối soát online cần thêm trạng thái accepted nhưng chưa công bố và định nghĩa cách tránh đếm lại các window đã có current row.


## 4. Reference model chung để kiểm tra hai policy

### 4.1. Model kiểm tra điều gì?

Model thực hiện admission/firing theo các control rows đã giao. Nó giúp kiểm tra phép tính, identity, horizon và replacement bằng cùng một định nghĩa cho mọi engine.

Đây là chương trình Python thuần dùng thư viện chuẩn. Có thể lưu và tự chạy nguyên khối. Không cần cài Spark/Flink/Beam và cũng vì thế **không kiểm tra được implementation của ba engine**.

Giờ được đổi sang số giây từ nửa đêm UTC của cùng ngày giả lập. Không tự thêm ngày lịch kinh doanh. Trong một integration test dùng Unix timestamp, có thể ánh xạ các số giây đó vào một ngày neo kỹ thuật thống nhất cho mọi công cụ.

### 4.2. Code tự chứa

```python
import csv
from collections import defaultdict
from io import StringIO

JOURNAL = """kind,received_at,event_id,event_at,amount,watermark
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


def seconds(text):
    hour, minute, second = map(int, text.split(":"))
    assert 0 <= hour < 24
    assert 0 <= minute < 60 and 0 <= second < 60
    return hour * 3600 + minute * 60 + second


def clock(value):
    return (
        f"{value // 3600:02d}:"
        f"{value % 3600 // 60:02d}:"
        f"{value % 60:02d}"
    )


def event_window(event_time):
    start = event_time // 300 * 300
    return (start, start + 300)


def replay_contract(retention_seconds):
    assert retention_seconds in (0, 120)
    rows = list(csv.DictReader(StringIO(JOURNAL)))
    seen = {}
    active = {}
    current = {}
    local_ordinal = defaultdict(int)
    emissions = []
    adjustments = []
    duplicates = []
    accepted_ids = []
    snapshots = []
    raw_amount = 0
    watermark = -1
    previous_receive = -1

    def emit(key, total, timing, received_at):
        ordinal = local_ordinal[key]
        local_ordinal[key] += 1
        emissions.append({
            "window": key,
            "total": total,
            "timing": timing,
            "ordinal_in_this_run": ordinal,
            "received_at": received_at,
        })
        # Cumulative pane: thay giá trị, không cộng vào current.
        current[key] = total

    for sequence, row in enumerate(rows, start=1):
        received_at = row["received_at"]
        received_seconds = seconds(received_at)
        assert received_seconds >= previous_receive
        previous_receive = received_seconds

        if row["kind"] == "watermark":
            new_watermark = seconds(row["watermark"])
            assert new_watermark > watermark
            watermark = new_watermark

            # Phát các window đang chờ trước khi dọn state.
            for key in sorted(list(active)):
                state = active[key]
                if not state["first_emitted"] and watermark > key[1]:
                    emit(key, state["total"], "ON_TIME", received_at)
                    state["first_emitted"] = True

                if watermark > key[1] + retention_seconds:
                    del active[key]

        elif row["kind"] == "event":
            event_id = row["event_id"]
            event_time = seconds(row["event_at"])
            amount = int(row["amount"])
            raw_amount += amount
            payload = (event_time, amount)

            if event_id in seen:
                if seen[event_id] != payload:
                    raise ValueError(
                        f"Conflicting payload for {event_id}"
                    )
                duplicates.append(event_id)
            else:
                # Ghi identity trước phân loại quá hạn.
                seen[event_id] = payload
                key = event_window(event_time)

                if watermark > key[1] + retention_seconds:
                    adjustments.append({
                        "event_id": event_id,
                        "window": key,
                        "amount": amount,
                        "received_at": received_at,
                        "watermark_at_decision": watermark,
                        "reason": "AFTER_WINDOW_HORIZON",
                    })
                else:
                    accepted_ids.append(event_id)
                    state = active.setdefault(
                        key,
                        {"total": 0, "first_emitted": False},
                    )
                    state["total"] += amount
                    if state["first_emitted"]:
                        emit(
                            key,
                            state["total"],
                            "LATE",
                            received_at,
                        )
        else:
            raise ValueError("Unknown journal record kind")

        snapshots.append({
            "sequence": sequence,
            "received_at": received_at,
            "active_aggregates": len(active),
            "seen_ids": len(seen),
            "current_total": sum(current.values()),
        })

    backfill = defaultdict(int)
    for event_time, amount in seen.values():
        backfill[event_window(event_time)] += amount

    return {
        "retention_seconds": retention_seconds,
        "current": current,
        "emissions": emissions,
        "adjustments": adjustments,
        "duplicates": duplicates,
        "accepted_ids": accepted_ids,
        "seen": seen,
        "raw_amount": raw_amount,
        "backfill": dict(backfill),
        "snapshots": snapshots,
    }


def report_signature(result):
    return [
        (clock(start), clock(end), total)
        for (start, end), total in sorted(result["current"].items())
    ]


def emission_signature(result):
    return [
        (
            clock(row["window"][0]),
            clock(row["window"][1]),
            row["total"],
            row["timing"],
            row["ordinal_in_this_run"],
        )
        for row in result["emissions"]
    ]


def verify_fixture(result):
    keep = result["retention_seconds"]
    w0 = (seconds("10:00:00"), seconds("10:05:00"))
    w1 = (seconds("10:05:00"), seconds("10:10:00"))

    expected_current = {
        120: {w0: 90, w1: 50},
        0: {w0: 70, w1: 50},
    }
    expected_adjustments = {
        120: [("E5", 10)],
        0: [("E4", 20), ("E5", 10)],
    }
    expected_emissions = {
        120: [
            ("10:00:00", "10:05:00", 70, "ON_TIME", 0),
            ("10:00:00", "10:05:00", 90, "LATE", 1),
            ("10:05:00", "10:10:00", 50, "ON_TIME", 0),
        ],
        0: [
            ("10:00:00", "10:05:00", 70, "ON_TIME", 0),
            ("10:05:00", "10:10:00", 50, "ON_TIME", 0),
        ],
    }

    assert result["current"] == expected_current[keep]
    assert emission_signature(result) == expected_emissions[keep]
    assert [
        (row["event_id"], row["amount"])
        for row in result["adjustments"]
    ] == expected_adjustments[keep]

    assert result["duplicates"] == ["E2"]
    assert len(result["seen"]) == 5
    assert result["raw_amount"] == 190
    assert result["backfill"] == {w0: 100, w1: 50}

    unique_total = sum(amount for _, amount in result["seen"].values())
    stream_total = sum(result["current"].values())
    adjustment_total = sum(row["amount"] for row in result["adjustments"])
    assert unique_total == 150
    assert stream_total + adjustment_total == unique_total
    assert (
        len(result["accepted_ids"]) + len(result["adjustments"])
        == len(result["seen"])
    )

    # Số aggregate logic, không là số state rows vật lý của engine.
    assert result["snapshots"][3]["active_aggregates"] == (
        2 if keep == 120 else 1
    )
    assert result["snapshots"][-1]["active_aggregates"] == 0
    assert result["snapshots"][-1]["seen_ids"] == 5


if __name__ == "__main__":
    # Hai lần chạy mới, không truyền state từ run trước sang run sau.
    for retention in (120, 0):
        result = replay_contract(retention)
        verify_fixture(result)
        print(f"P{retention}")
        print("current:", report_signature(result))
        print("emissions:", emission_signature(result))
        print(
            "adjustments:",
            [
                (row["event_id"], row["amount"])
                for row in result["adjustments"]
            ],
        )
        print("stream total:", sum(result["current"].values()))
        print("backfill total:", sum(result["backfill"].values()))
```

### 4.3. Vì sao giữ seen IDs sau khi aggregate hết hạn?

Tại P0, W0 hết khoảng giữ ngay ở marker đầu. E2 lặp tới sau đó vẫn phải được nhận diện bằng ledger identity, không bị ghi nhầm vào adjustment 40.

Model giữ toàn bộ năm IDs trong bộ nhớ cho fixture hữu hạn. Đây là **đặc tính của test**, không phải giải pháp bounded-state cho nguồn vô hạn.

Trong hệ thực tế, dedup horizon cần gắn với khoảng retry/replay được hỗ trợ hoặc dựa vào kho identity bền vững phù hợp. Không thể vừa xóa ID tùy ý vừa hứa nhận ra mọi bản lặp về sau.

Cũng cần phân biệt:

```text
aggregate W0 được dọn
    ≠ row báo cáo W0 bị xóa
    ≠ identity E1/E2 được phép quên
    ≠ raw event journal được phép mất
```

### 4.4. Giới hạn của oracle

Code không mô phỏng micro-batch scheduling, bundle, checkpoint, state backend, network retry hoặc watermark holds. `ordinal_in_this_run` chỉ là số thứ tự phát logic của key/window trong một run model, không là durable sink revision.

Khi dùng model làm expected result cho native integration test:

- So từng window và adjustment identity.
- Kiểm tra semantics phát trước khi so số lần phát.
- Không bắt thứ tự tổng thể giữa output của các windows nếu engine không hứa điều đó.
- Ghi actual result từ engine riêng; không chạy oracle rồi gắn ba nhãn Spark/Flink/Beam lên cùng một output.

## 5. Thiết kế phép so sánh có thể tái lập

### 5.1. Tách hai câu hỏi

**Phép so sánh A — cùng contract:** mọi triển khai phải nhận đúng event/control order, sử dụng cùng watermark hiệu lực và quy tắc P120/P0. Nếu dùng custom adapter, tên kết quả phải thể hiện adapter đó.

**Phép so sánh B — cấu hình native:** dùng API thông thường của từng hệ rồi quan sát hành vi thật. Watermark generation, output mode và trigger có thể khác, nên báo cáo cả khác biệt thay vì ép mọi row thành 140/120.

A kiểm tra một yêu cầu nghiệp vụ đã cố định. B giải thích engine/API cụ thể phục vụ yêu cầu đó thế nào. Không lấy kết luận của A làm số đo của B.

### 5.2. Manifest của một run

Không cần tạo file manifest trong bài; đây là các thông tin cần lưu khi người học thực hiện thí nghiệm:

| Nhóm | Giá trị cần ghi |
|---|---|
| Input | Fixture id cua-so-doanh-thu, nội dung/phiên bản journal, source offsets nếu có |
| Thời gian | UTC, timestamp assignment, control markers, quy tắc biên |
| Identity | event_id, cách phát hiện cùng ID khác payload, dedup lifecycle |
| Policy | P120 hoặc P0, window 300 giây, horizon, late admission |
| Firing | On-time/late trigger hoặc output mode thực tế |
| Payload | Cumulative total hay delta |
| Runtime | Engine/SDK/runner version, mode, parallelism và batch boundaries nếu liên quan |
| Output | Business key/window, generation, revision/idempotency contract |
| Evidence | Expected reference, actual executed, hoặc chưa chạy |
| Chi phí | Logical emissions, physical retries, state/checkpoint/sink metrics riêng |

Đổi một mục ảnh hưởng thời gian hoặc identity phải tạo một nhãn run mới. Đặc biệt, P0 và P120 cần generation riêng để so sánh.

### 5.3. Watermark ở nguồn chưa đủ

Fixture mô tả merged-stream progress. Một triển khai test cần bảo đảm marker thực sự tới aggregate sau các events đứng trước nó và trước các events đứng sau nó.

Trong hệ nhiều inputs/partitions, operator progress có thể chịu ảnh hưởng của nhánh chậm hoặc watermark hold. Không lấy “đã gửi marker tại source” thay cho bằng chứng aggregate đã nhận tiến độ tương ứng.

Khi xuất bằng chứng, ghi điểm quan sát. `received_at = 10:05:20` nói harness nhận control row ở thời điểm đó; không hứa mọi sink đã commit bản 70 đúng ngay tại 10:05:20.

### 5.4. Một định dạng kết quả chung

Native outputs có thể được chuẩn hóa về hai bảng khác grain:

```text
publication_history:
  engine_run, policy, generation, business_key,
  window_start, window_end, cumulative_total,
  logical_firing_reason, local_sequence,
  stable_publication_id, publication_revision

event_audit:
  engine_run, policy, event_id, source_position,
  event_at, received_at, target_window,
  decision, decision_progress, amount, reason
```

Không yêu cầu mọi engine có sẵn cùng field. `logical_firing_reason` có thể được adapter suy từ hợp đồng; phải ghi đó là metadata bổ sung, không giả là Beam PaneInfo nguyên bản của Spark.

Aggregate output không chứa đủ membership IDs để suy chính xác tất cả bị loại. Event audit cần nguồn riêng: side output có cấu hình, admission log hoặc replay input/control journal.


## 6. Spark: tách watermark delay khỏi hợp đồng phát hai pha

### 6.1. Mẫu native cần được gọi đúng tên

Phạm vi API được đối chiếu là **Spark Structured Streaming 3.5.7**. `withWatermark` dùng event-time progress mà query quan sát cùng delay threshold để xác định watermark; nó không đọc một cột CSV tên `watermark` thành control tiến độ của engine. [API withWatermark 3.5.7](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Mẫu sau chỉ minh họa phần native aggregation, không là chương trình hoàn chỉnh. `unique_events` giả định đã thực hiện dedup theo đúng contract và có `event_at` kiểu timestamp UTC, `business_key`, `amount`:

```python
from pyspark.sql import functions as F

native_totals = (
    unique_events
    .withWatermark("event_at", "2 minutes")
    .groupBy(
        F.window("event_at", "5 minutes"),
        F.col("business_key"),
    )
    .agg(F.sum("amount").alias("total"))
)

# Sau đó chọn output mode/sink/checkpoint cụ thể khi triển khai.
# Không coi field watermark của CSV là input cho withWatermark.
```

Mẫu này không tự bảo đảm “phát khi marker qua end, rồi giữ thêm 120 giây theo marker”. Đổi chuỗi delay từ `"2 minutes"` thành `"0 seconds"` chưa là phép triển khai trực tiếp P120/P0 của bài.

### 6.2. Vì sao fixture cho thấy khác biệt?

Max event timestamp của tất cả giao dịch chỉ là 10:05:00, tại E3:

```text
max event_at               = 10:05:00
max event_at − 120 giây     = 10:03:00

marker đầu được đề cung cấp = 10:05:10
marker cuối được cung cấp   = 10:12:10
```

Phép trừ này minh họa cơ chế delay; watermark query thực tế còn phụ thuộc tiến độ xử lý. Nó cho thấy không thể mặc nhiên lấy marker 10:12:10 làm watermark native khi engine chỉ quan sát event timestamps tới 10:05:00.

Các dòng watermark không là events doanh thu. Tạo dummy event có event_at 10:12:10 để đẩy max đã thay input và cần một protocol riêng; nếu dummy lọt vào aggregate, count/tổng cũng bị đổi.

Không có giao dịch mới sau E5 không có nghĩa event-time progress tự chạy theo wall clock tới 10:12:10. Idle source, cuối file test và marker tiến độ là những khái niệm khác nhau.

### 6.3. Output mode ảnh hưởng “lần phát”

Trong Structured Streaming, Update xuất các rows được cập nhật theo lần xử lý; Append của window aggregation có watermark chờ điều kiện hoàn tất trước khi append kết quả. Đây không phải trigger ON_TIME/LATE như Beam. [Output modes và xử lý late data Spark 3.5.7](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html).

Vì thế:

| Lựa chọn | Cần kiểm tra khi đối chiếu |
|---|---|
| Update | Batch nào phát W0? Có phát trước marker đầu không? Mỗi batch gộp bao nhiêu events? |
| Append | Watermark có đủ tiến độ để công bố W0/W1 không? Có pha 70 rồi sửa 90 không? |
| Sink foreachBatch/custom | Có replacement/idempotency theo key/version hay đang append mọi total? |

Không đếm số micro-batches rồi gọi là số logical window firings. Một batch có thể cập nhật nhiều windows; nhiều events có thể được gộp trong một lần cập nhật.

Ngay cả khi current cuối cùng tình cờ bằng 140, vẫn phải kiểm tra W0/W1, E4/E5 và tiến độ thực tế để chứng minh cùng contract.

### 6.4. Cách đưa Spark vào phép so sánh A

Nếu muốn Spark thực hiện đúng markers của fixture, cần **custom contract adapter** hoặc một lớp admission/firing có state do ứng dụng thiết kế:

```text
ordered event/control journal
    → ledger dedup
    → control-progress state
    → per-window total và first-emitted flag
    → P120/P0 admission
    → cumulative publications + adjustment audit
```

Logic mục 4 chính là đặc tả nhỏ cho adapter đó. Khi phân tán, phải xác định ownership của key và order giữa control/events; thứ tự dòng CSV không tự thành global order của một DataFrame.

Kết quả được ghi là:

```text
Spark + contract adapter, P120:
expected W0=90, W1=50, total=140

Spark + contract adapter, P0:
expected W0=70, W1=50, total=120
```

Đó là **expected**, không phải actual đã đo. Nếu chỉ dùng mẫu native mục 6.1, điền “chưa xác định theo contract này” thay cho khẳng định 140/120.

Spark native window aggregation không tự cung cấp một late-data side output mang các records bị loại. Theo yêu cầu bài, giữ raw journal để audit, hoặc thiết kế admission logging riêng. Một metric đếm dropped rows không đủ khôi phục event IDs/amounts cần điều chỉnh.

## 7. Flink: explicit watermark, late firing và side output

### 7.1. Ánh xạ cấu hình

Phạm vi đối chiếu là **Flink DataStream 1.20**. Mẫu Java dưới đây là sơ đồ API, chưa bao gồm source, class event, hàm dedup/aggregate và sink:

```java
// events: event timestamps và explicit watermarks theo đúng journal.
// Trong harness, giữ một merged source có order đã kiểm soát.

var unique = events
    .keyBy(Event::eventId)
    .process(new DeduplicateByEventId());

var totals = unique
    .keyBy(event -> "revenue-all")
    .window(TumblingEventTimeWindows.of(Time.minutes(5)))
    .trigger(EventTimeTrigger.create())
    .allowedLateness(Time.seconds(keepSeconds)) // 120 hoặc 0
    .sideOutputLateData(lateTag)
    .aggregate(new SumAmount(), new AttachWindowMetadata());

var adjustments = totals.getSideOutput(lateTag);
```

Allowed lateness giữ window state sau lần phát chính; late events còn được chấp nhận có thể tạo late firings. `sideOutputLateData` và `getSideOutput` lấy các records quá hạn nếu đã cấu hình tag. Metadata window cần được gắn vào result payload để sink có khóa phù hợp. [Window API Flink 1.20](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/).

`SumAmount` cần tích lũy amount trong window. `AttachWindowMetadata` cần xuất business key, start/end và total; chỉ xuất mỗi số 90 sẽ không đủ replacement theo window.

### 7.2. Firing không có nghĩa xóa tổng cũ

`EventTimeTrigger` trả về FIRE khi event tới một window đã qua end, trong phạm vi window operator còn chấp nhận. Code trigger không yêu cầu purging ở nhánh đó. [Mã nguồn EventTimeTrigger nhánh Flink 1.20](https://raw.githubusercontent.com/apache/flink/release-1.20/flink-streaming-java/src/main/java/org/apache/flink/streaming/api/windowing/triggers/EventTimeTrigger.java).

Để P120 có 70 rồi 90, aggregate phải còn phần 70 khi E4 tới. Không thay bằng purging trigger hoặc tự clear accumulator sau lần phát đầu mà vẫn đòi cumulative payload 90.

E2 lặp phải bị loại ở dedup upstream. Nếu dedup chỉ dựa vào state của window đã GC, P0 có thể phân loại sai E2 thành late adjustment.

Harness cần phát **các watermark đã giao**, không tự thay bằng bounded-out-of-orderness generator từ max event_at. API/generator khác có thể hợp lý trong production nhưng không là cùng thí nghiệm.

### 7.3. Kỳ vọng và giới hạn quan sát

| Policy | Publications theo contract | Nhánh quá hạn sau dedup |
|---|---|---|
| P120 | W0 70, W0 90, W1 50 | E5 = 10 |
| P0 | W0 70, W1 50 | E4 = 20, E5 = 10 |

Đây là expected cho harness/configuration đã mô tả. Bài chưa chạy Flink để ghi actual.

Flink window dùng timestamp cuối có độ phân giải nội bộ; cần ghi event timestamp unit khi xây harness. Markers cách biên 10 giây của fixture tránh phụ thuộc equality tại end/cleanup.

Side output là bằng chứng record-level hữu ích nhưng vẫn cần identity/idempotency ở adjustment sink. Retry một record E5 không được biến thành hai khoản điều chỉnh 10.

## 8. Beam: window, trigger, accumulation và runner

### 8.1. Beam là mô hình cần gắn với runner

Nêu “Beam” chưa đủ mô tả môi trường chạy. Cần ghi SDK version, ngôn ngữ và runner. Bài dùng phạm vi **Beam Python 2.78.0** cho mẫu cấu hình; không khẳng định mọi runner hỗ trợ giống nhau.

Nếu Beam chạy trên Flink runner, đó là một Beam pipeline trên runtime tương ứng, không tự bằng chương trình native Flink DataStream ở mục 7. Khả năng windowing và event-time behavior phải được kiểm tra theo runner. [Bảng khả năng Beam theo event time](https://beam.apache.org/documentation/runners/capability-matrix/where-in-event-time/).

### 8.2. Cấu hình khớp P120/P0

`unique_events` trong mẫu là PCollection đã dedup theo event_id, còn giữ đúng Beam element timestamp lấy từ event_at. Mẫu minh họa phần windowed aggregation, không là pipeline hoàn chỉnh:

```python
import apache_beam as beam
from apache_beam.transforms.trigger import (
    AccumulationMode,
    AfterCount,
    AfterWatermark,
)
from apache_beam.transforms.window import FixedWindows

trigger = (
    AfterWatermark(late=AfterCount(1))
    if keep_seconds == 120
    else AfterWatermark()
)

totals = (
    unique_events
    | "RevenueKey" >> beam.Map(
        lambda event: ("revenue-all", event["amount"])
    )
    | "FiveMinutes" >> beam.WindowInto(
        FixedWindows(300),
        trigger=trigger,
        accumulation_mode=AccumulationMode.ACCUMULATING,
        allowed_lateness=keep_seconds,
    )
    | "RevenueTotal" >> beam.CombinePerKey(sum)
)
```

`AfterWatermark` xác định on-time firing; nhánh late count một cho phép mỗi unique late element đủ điều kiện phát bản tích lũy. `AccumulationMode.ACCUMULATING` giữ các đóng góp cho panes sau. [API trigger Beam Python 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.trigger.html).

Allowed lateness cho phép trigger còn phản ứng với dữ liệu muộn trong horizon; nó không tự thay thế việc chọn trigger. State/window lifecycle cần được hiểu cùng late policy. [Beam programming guide về late data](https://beam.apache.org/documentation/programming-guide/#handling-late-data).

P120 cho 70 rồi 90 ở W0. Nếu dùng discarding, late payload cho phần mới là 20 và consumer protocol đã đổi. Accumulating không tự dedup E2.

### 8.3. Đưa journal vào TestStream

Trong test Beam, control rows nên thành `advance_watermark_to`, events thành `TimestampedValue`. Đoạn builder dưới đây tái sử dụng `JOURNAL` và `seconds` ở mục 4:

```python
from apache_beam.testing.test_stream import TestStream
from apache_beam.transforms.window import TimestampedValue


def beam_fixture_source():
    stream = TestStream().advance_watermark_to(0)
    for row in csv.DictReader(StringIO(JOURNAL)):
        if row["kind"] == "watermark":
            stream = stream.advance_watermark_to(
                seconds(row["watermark"])
            )
        else:
            stream = stream.add_elements([
                TimestampedValue(
                    {
                        "event_id": row["event_id"],
                        "event_at": row["event_at"],
                        "amount": int(row["amount"]),
                    },
                    seconds(row["event_at"]),
                )
            ])
    return stream.advance_watermark_to_infinity()
```

Builder giữ order và event timestamps. Không advance processing time vì trigger bài không dùng processing time; received_at vẫn nằm trong journal để audit.

Watermark infinity chỉ kết thúc TestStream. Marker cuối 10:12:10 đã vượt horizon của W0/W1. Không coi infinity là marker nghiệp vụ bổ sung hoặc cơ chế production tự flush khi idle. [API TestStream 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.testing.test_stream.html).

Giữa source và `totals` còn cần dedup keyed state hoặc identity store thật. Không dùng một Python set toàn cục trên workers rồi coi đó là dedup phân tán có checkpoint. Với fixture hữu hạn có thể giữ ledger ID ở GlobalWindow; phải ghi rõ việc giữ năm IDs không chứng minh state bounded cho nguồn vô hạn.

### 8.4. Lấy pane metadata và audit record quá hạn

Sau combine, có thể dùng DoFn với `WindowParam` và `PaneInfoParam` để xuất window start/end, total, pane index/timing. `WindowInto` trong API này cấu hình windowing strategy, không có tham số late-data side output tương đương Flink. [API WindowInto và DoFn](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.core.html#apache_beam.transforms.core.WindowInto).

Vì vậy trong phép đối chiếu này:

```text
Beam publications:
  lấy từ output aggregate với pane/window metadata

Beam adjustments:
  audit input/control journal theo P120/P0
  hoặc logic admission riêng nếu được triển khai và kiểm thử
```

Không gọi adjustments của reference model là “side output Beam đã xuất”. Cũng không suy E5 bị loại bằng cách lấy raw event IDs trừ pane IDs vì aggregate panes không chứa toàn bộ membership.

Với cùng contract, expected Beam là W0/W1 = 90/50 ở P120 và 70/50 ở P0. Ba hoặc hai logical panes cần được đối chiếu với cấu hình/runner; physical retries và closing panes nếu có được ghi riêng.


## 9. Bảng đối chiếu kết quả và mức bằng chứng

### 9.1. Kết quả cuối theo từng cửa sổ

| Biểu diễn/triển khai | P120: W0 / W1 / total | P0: W0 / W1 / total | Mức bằng chứng trong bài |
|---|---|---|---|
| Reference contract | 90 / 50 / 140 | 70 / 50 / 120 | Kỳ vọng từ fixture, có code để tự chạy |
| Flink với explicit-watermark harness và cấu hình mục 7 | 90 / 50 / 140 | 70 / 50 / 120 | Expected cho contract; chưa chạy native |
| Beam với TestStream, dedup và trigger mục 8 | 90 / 50 / 140 | 70 / 50 / 120 | Expected cho contract; chưa chạy runner |
| Spark + custom contract adapter | 90 / 50 / 140 | 70 / 50 / 120 | Expected của adapter; chưa có actual |
| Spark native chỉ withWatermark + window | Chưa xác định theo contract này | Chưa xác định theo contract này | Phải chạy với cấu hình/batches và tiến độ thật |

Backfill đầy đủ unique events có expected W0 = 100, W1 = 50, total = 150 ở cả ba công cụ nếu cùng phép tính/dedup.

“Expected” không trở thành “actual” vì có nhiều công cụ được liệt kê trong bảng. Khi người học chạy, thêm cột actual, run ID và dẫn tới log/config cụ thể; để trống/ghi chưa chạy nếu chưa có bằng chứng.

### 9.2. Lần phát trung gian cần báo riêng

| Trường hợp | Publications cần có trong contract | Current rows cuối | Điều không được suy |
|---|---|---:|---|
| P120 | W0 70, W0 90, W1 50 | 2 | Ba publications không là doanh thu 210 |
| P0 | W0 70, W1 50 | 2 | Hai current rows không nói có hai lần ghi vật lý |
| Spark native Update | Tùy batch boundaries | Tùy query tiến độ | Không tự tương đương ba hoặc hai panes |
| Retry/capture sink | Có thể giao lại cùng publication | Vẫn theo key/version | Không đếm retry như late revenue mới |

Có thể báo hai counts cho P120:

```text
tổng logical emissions = 3
các emissions thay thế sau bản đầu = 1
```

Cách này tránh từ “trung gian” bị hiểu là chỉ bản 70 hoặc mọi output chưa hết horizon. Nêu định nghĩa count trước khi so sánh.

Nếu một runner phát thêm closing pane cùng giá trị, ghi nó vào actual emission trace và giải thích trigger/closing policy. Giá trị current có thể vẫn đúng nhưng số lần phát đã khác; không lặng lẽ loại record khỏi bằng chứng.

### 9.3. Bộ kiểm tra tương đương tối thiểu

Theo thứ tự:

1. Đối chiếu journal và timestamp assignment.
2. Đối chiếu duplicate E2 không vào sum/adjustments.
3. Đối chiếu effective watermark và admission của E4/E5.
4. Đối chiếu current **từng window**, không chỉ total.
5. Đối chiếu adjustment IDs/amount và backfill.
6. Đối chiếu lịch phát sau khi xác nhận semantics tương đương.
7. Đối chiếu sink commits/retries và state metrics bằng đơn vị rõ ràng.

Nếu bước 3 khác, không tiếp tục gọi emission count là phép so sánh cùng contract. Có thể tiếp tục phép đo native, nhưng phải gắn nhãn khác.

## 10. Chi phí giữ state: điều gì biết được từ fixture?

### 10.1. Ba loại dữ liệu không dùng chung một TTL

| Loại | Mục đích | Lifecycle liên quan |
|---|---|---|
| Aggregate state | Cộng tiền và phát lại theo window | P120/P0 horizon |
| Identity ledger | Nhận duplicate/conflict | Dedup/replay contract riêng |
| Report current/history | Dữ liệu người dùng đọc và publication audit | Lưu trữ báo cáo/version |
| Raw/control journal | Tái lập input và căn cứ tiến độ | Retention phục vụ lineage/backfill |

Một cấu hình aggregate giữ 0 không tự khiến cả bốn loại biến mất. Ngược lại, giữ raw lâu không tự làm window operator nhận lại E5 vào current.

### 10.2. Số aggregate logic đang sống

Reference model có thể đếm các key/window đang giữ accumulator:

| Mốc | P120 | P0 |
|---|---:|---:|
| Sau E1 | 1 | 1 |
| Sau E3, trước marker đầu | 2 | 2 |
| Sau marker 10:05:10 | 2 | 1 |
| Sau E4 | 2 | 1 |
| Sau marker 10:07:10 | 1 | 1 |
| Sau marker 10:12:10 | 0 | 0 |

W0 ở P120 vẫn sống sau lần công bố đầu; P0 đã hết khoảng giữ. W1 ở cả hai run giữ 50 chờ tiến độ đủ để công bố.

Đây là số aggregate logic của fixture, **không phải** số rows nội bộ state store, số bytes hoặc số timers của engine. Native implementation có thể có metadata, partial accumulators, trigger state và checkpoint representation khác nhau.

Sau marker cuối, current report vẫn có hai rows dù active aggregate count là 0. Ledger finite của model vẫn có năm IDs. Ba con số không mâu thuẫn vì chúng đo ba loại dữ liệu.

### 10.3. Đánh đổi quan sát được

Khi tăng từ P0 lên P120:

```text
thêm 1 unique event được nhận vào report: E4
thêm 1 late replacement: 70 → 90
report tăng 20: 120 → 140
adjustment giảm 20: 30 → 10
giữ W0 lâu hơn trên trục watermark
backfill vẫn 150
```

Không có dữ kiện để quy đổi thành phần trăm CPU, MiB RAM hay độ trễ commit. Các amounts là giá trị doanh thu, không là kích thước state.

Muốn đo tài nguyên cần ghi riêng engine/runner, business-key cardinality, window concurrency, lượng ID dedup, tốc độ/skew, state backend, checkpoint, sink throughput và retry. Chỉ đổi retention trong khi các điều kiện khác thay đổi sẽ không cô lập được nguyên nhân.

Watermark có thể đứng yên dù wall clock tiến. Vì vậy “giữ thêm hai phút event-time progress” không bảo đảm state được dọn sau đúng 120 giây wall time. Bài dùng markers rõ để kiểm soát điều kiện này.

### 10.4. Metrics phải cùng nghĩa trước khi xếp hạng

| Metric | So sánh hợp lệ |
|---|---|
| Accepted unique events | 4 ở P120, 3 ở P0 theo contract |
| Late adjustment unique IDs | 1 ở P120, 2 ở P0 |
| Logical publications | 3 và 2 theo cấu hình đã cố định |
| Physical sink attempts | Đo riêng, có thể gồm retries |
| Current report total | 140 và 120, sau chọn phiên bản |
| State bytes/checkpoint bytes | Số đo runtime có cấu hình/đơn vị rõ |
| Watermark lag | Ghi điểm quan sát và định nghĩa lag |

Không xếp hạng tốc độ Spark/Flink/Beam từ fixture sáu deliveries hoặc từ khác biệt API. Bài kiểm tra semantics và đối soát; benchmark hiệu năng cần workload và cách đo riêng.

## 11. Đổi policy đang chạy khác với chạy lại từ đầu

### 11.1. P0 sang P120 không tự hồi phục lịch sử

Trong P0, W0 đã hết khoảng giữ trước E4. Tăng retention về sau không tạo lại accumulator 70 đã dọn và không tự đưa E4 từ adjustment vào aggregate cũ.

Nếu mục tiêu là tính lại như thể P120 đã áp dụng từ đầu, cần replay phần input thích hợp theo contract hoặc xây generation mới. State migration/hot reconfiguration có yêu cầu riêng từng engine; không suy hỗ trợ tự động từ việc code có một biến `keepSeconds`.

### 11.2. P120 sang P0 không tự làm W0 từ 90 về 70

Nếu E4 đã được chấp nhận và W0 đã công bố 90, giảm thời gian giữ không tự rút đóng góp 20 khỏi báo cáo lịch sử.

Muốn một kết quả P0 độc lập là 70/50, phải xây kết quả với policy P0 từ đầu. Không dùng thao tác cleanup state như một phép sửa doanh thu đã công bố.

### 11.3. Ba mục tiêu chạy lại

| Mục tiêu | Đầu vào và quy tắc | Kết quả kỳ vọng |
|---|---|---|
| Replay streaming P120 | Journal/order/markers và P120 giữ nguyên | 90/50, total 140 |
| Replay streaming P0 | Journal/order/markers và P0 giữ nguyên | 70/50, total 120 |
| Full backfill unique | Toàn bộ unique events, aggregate event-time đầy đủ | 100/50, total 150 |

Nếu chỉ có events mà mất control markers/order, vẫn có thể tính backfill 150, nhưng không đủ căn cứ hứa tái lập mọi pane của streaming run trước.

Replay generation mới cần ledger dedup của nó hoặc đọc từ canonical unique dataset phù hợp. Đưa toàn bộ history vào một ingestion ledger đang đánh dấu mọi ID là đã xử lý có thể làm tất cả bị suppress; đó không là một lần recompute đúng.

## 12. Công bố lại an toàn

### 12.1. Khóa, generation và revision

Grain báo cáo:

```text
generation + business_key + window_start + window_end
```

Trong hệ nhiều ngày, window timestamps phải có ngày/UTC nhất quán; chuỗi “10:00” một mình không đủ khóa toàn lịch sử. Fixture chỉ dùng giờ vì tất cả thuộc cùng ngày giả lập.

Một publication còn cần stable publication ID và revision theo window trong generation. Revision phải sống đủ bền qua retry theo protocol đã thiết kế. Không dùng mỗi Beam pane index, Spark batch ID hoặc Flink firing count làm version nghiệp vụ xuyên mọi job replay.

Run P120, run P0 và backfill có generation riêng. Consumer đọc generation đã được công nhận qua view/metadata pointer được quản lý.

### 12.2. Replacement phải chống cả retry và giao lệch thứ tự

Một quy tắc sink theo khóa có thể là:

```text
chưa có row:
    insert total, revision, publication identity

incoming revision lớn hơn stored:
    replace total và metadata

incoming revision bằng stored:
    cùng payload/identity hợp lệ → retry, không đổi
    payload mâu thuẫn → conflict

incoming revision nhỏ hơn stored:
    bỏ/cách ly bản cũ, không ghi lùi
```

Cần thực hiện atomically bằng transaction/CAS/upsert có điều kiện hoặc cơ chế tương đương của sink. Pseudocode quy tắc không tự cung cấp transaction.

Ví dụ P120:

```text
nhận W0 total70 revision1 → current70
nhận W0 total90 revision2 → current90
retry W0 total90 revision2 → current90
bản W0 total70 revision1 tới lại → current90
```

Retry phải gửi lại revision/identity đã cấp. Nếu publisher cấp revision cao hơn cho payload cũ mỗi lần gửi lại, một bản 70 có thể được hiểu nhầm là update mới và đè 90.

Engine checkpoint không tự làm mọi thao tác ra ngoài trở thành idempotent. Sink contract phải được thiết kế cùng publication protocol.

### 12.3. Không SUM cumulative history

P120 history chứa 70, 90, 50:

```text
SUM(history) = 210        # sai grain cho doanh thu hiện hành
SUM(latest per window) = 90 + 50 = 140
```

Nếu lưu mọi publication để audit, current view cần chọn revision được công nhận theo key/window/generation trước khi SUM. Không trộn P0 vào P120 và không chọn một bản bất kỳ khi revision conflict.

Một query current đã chuẩn hóa cũng phải trả đúng hai windows. Total đúng nhưng W0/W1 sai vẫn là lỗi, chẳng hạn gán E3 theo received_at hoặc xử lý biên không đúng.

### 12.4. Backfill và adjustment chỉ áp một lần

Backfill đủ unique events cho W0 = 100. Từ P120, phần thiếu là 10; từ P0, phần thiếu là 30.

Hai cách công bố cần được chọn rõ:

- Xây generation backfill 100/50, kiểm tra rồi cutover consumer.
- Thay window totals của generation được phép sửa bằng revisions hợp lệ, với audit phạm vi input đã bao phủ.

Không cộng thêm 100 vào row W0 đang là 90. Không vừa thay W0 thành 100 vừa áp thêm E5 = 10. Điều chỉnh E4/E5 cũng cần stable event identity, target window, policy và trạng thái đã bao phủ bởi backfill.

Lưu raw/control journal để có thể giải thích vì sao một khoản đi vào streaming report hoặc adjustment. Không xóa E5 khỏi lịch sử để làm hai báo cáo có vẻ bằng nhau.

### 12.5. Đưa đối soát vào chuỗi tác vụ

Một chuỗi thực hành phù hợp:

```text
raw journal bất biến
    → identity/dedup layer
    → streaming current + publication history
    → late/duplicate/conflict audit
    → backfill theo snapshot có version
    → quality checks từng window và total
    → công bố generation đã kiểm tra
```

Có thể dùng Spark cho backfill và SQL/dbt cho kiểm tra ở tầng bảng; điều đó không làm native Spark streaming tự nhận các markers của bài.

Các checks cần gắn với policy:

- Key current duy nhất trong generation.
- E2 duplicate không tạo doanh thu/adjustment mới.
- P120 có 90/50 và adjustment E5 = 10.
- P0 có 70/50 và adjustments E4/E5 = 30.
- Backfill có 100/50 và total 150.
- Publication revisions không conflict; retries không đổi current.
- Report, audit và raw input có lineage tới cùng snapshot/policy.

Nếu fail, dừng cutover generation đó và giữ bằng chứng để phân tích. Đây là điều kiện chất lượng của tác vụ, không phải chỉnh số liệu để ép pass.


## 13. Bài tập tự làm

Chỉ dùng fixture **cua-so-doanh-thu**, cùng ngày UTC, cùng thứ tự dòng và cùng amount. Không tự thêm giao dịch để đẩy watermark. Làm trước khi đọc phần tự đối chiếu.

### Bài 1 — Chuẩn hóa dữ kiện trước khi so engine

Lập bảng gồm W0/W1, các unique IDs trong mỗi window và backfill total. Cho biết:

- Có bao nhiêu event deliveries, unique IDs và control rows?
- E3 nằm ở đâu?
- Max event_at là bao nhiêu và khác marker cuối ra sao?
- E2 lần hai phải đi vào bucket nào?

### Bài 2 — So P120 và P0 theo admission

Với mỗi policy, xác định E4/E5 được nhận vào aggregate hay adjustment. Tính current W0/W1, total, adjustment IDs/amount và chênh giữa hai policies.

Giải thích vì sao hai policy có backfill giống nhau nhưng current khác nhau.

### Bài 3 — Diễn giải “giữ hai phút”

Viết horizon P120 của W0 và W1. Phân biệt horizon với received_at của lần phát đầu cộng hai phút.

Bản 70 của W0 có timing nào trong Beam? Khi marker cuối nhảy qua cả end và horizon W1, điều gì phải xảy ra với 50 đã được chấp nhận?

### Bài 4 — Chỉnh báo cáo so sánh sai

Một nhóm ghi:

> “Chúng tôi đặt Spark withWatermark hai phút, Flink allowedLateness hai phút và Beam allowed_lateness 120. Vì vậy cả ba chắc chắn phát đúng 70, 90, 50 từ CSV này.”

Viết lại nhận định thành một báo cáo có mức bằng chứng đúng. Nêu những cấu hình/evidence còn thiếu, và phân biệt Spark native với Spark contract adapter.

### Bài 5 — Đếm đúng lần phát và tổng

Lập bảng cho P120/P0 gồm logical emissions, số lần thay thế sau bản đầu, số rows current cuối và total current.

Một sink SUM toàn bộ cumulative history P120 sẽ ra bao nhiêu? Có thể suy số physical sink attempts hoặc số micro-batches từ logical emission count không?

### Bài 6 — State và duplicate sau cleanup

Ngay sau marker đầu, có bao nhiêu aggregate logic đang giữ ở mỗi policy? Sau marker cuối thì sao? Current report và ledger IDs của finite reference model còn gì?

Nếu một triển khai P0 đã quên E2 khi W0 cleanup rồi đưa E2 lặp vào adjustment 40, nó vi phạm yêu cầu nào?

### Bài 7 — Policy migration và replay

Một job đã chạy P0 và đưa E4 vào adjustment. Sau đó đổi retention thành 120. Có thể tuyên bố job đã có report như một lần chạy P120 từ đầu không?

Lập kế hoạch ngắn cho ba mục tiêu: replay P0, replay P120, và full backfill. Nêu dữ liệu/control cần giữ và cách tách output generation.

### Bài 8 — Công bố backfill không cộng trùng

Current P120 là 90/50. Hãy công bố kết quả backfill 100/50 theo một trong hai protocol đã học, đồng thời xử lý:

- Bản 70 cũ tới lại sau bản 90.
- Retry của cùng bản 90.
- E5 đã có trong full backfill.
- Đối soát raw 190, duplicate 40 và unique 150.

Chỉ ra những chi phí đã thấy khi chuyển P0 sang P120 và những chi phí còn cần đo runtime.

## 14. Tự đối chiếu

### Đáp án 1

| Window | Unique IDs | Backfill |
|---|---|---:|
| W0 [10:00,10:05) | E1, E2, E4, E5 | 100 |
| W1 [10:05,10:10) | E3 | 50 |

Có sáu event deliveries, năm unique IDs, ba control rows. E3 timestamp đúng 10:05:00 thuộc W1 vì biên cuối W0 bị loại.

Max event_at là 10:05:00. Marker cuối là 10:12:10, lớn hơn max event_at và được harness cung cấp riêng. Không lấy marker đó làm event timestamp của một giao dịch mới.

E2 lần hai là duplicate cùng payload. Nó không thêm 40 vào aggregate, backfill hoặc adjustment.

### Đáp án 2

| Đại lượng | P120 | P0 |
|---|---|---|
| E4 | Aggregate W0 | Adjustment 20 |
| E5 | Adjustment 10 | Adjustment 10 |
| Current W0/W1 | 90/50 | 70/50 |
| Current total | 140 | 120 |
| Adjustment IDs | E5 | E4, E5 |
| Adjustment amount | 10 | 30 |

Chênh current 20 và chênh adjustment ngược chiều 20 đều là E4. Duplicate policy không đổi.

Backfill dùng đầy đủ unique history nên đều là W0 = 100, W1 = 50, total = 150. Retention thay đường đi streaming, không xóa các events thật khỏi raw input.

### Đáp án 3

P120 horizon W0 là khoảng 10:07:00; W1 là khoảng 10:12:00. Markers 10:07:10 và 10:12:10 vượt rõ các mốc này.

Horizon được tính từ window end trên trục watermark, không từ received_at của publication. Marker đầu được nhận 10:05:20; điều đó không biến horizon W0 thành 10:07:20.

Bản 70 là ON_TIME, còn có thể sửa ở P120. Không có EARLY trigger trong cấu hình bài.

W1 đã nhận E3 = 50 trước marker cuối. Khi watermark qua end và horizon trong cùng một bước, contract phải phát bản đầu 50 rồi hoàn tất cleanup phù hợp; không được xóa accepted aggregate trước khi công bố.

### Đáp án 4

Một cách viết đúng:

“Với cùng explicit-watermark contract, kỳ vọng P120 là W0 70 rồi 90 và W1 50; P0 là W0 70 và W1 50. Flink cần harness timestamps/watermarks, dedup upstream, event-time firing, allowed lateness, cumulative aggregate và side-output audit. Beam cần timestamped input, nguồn progress, dedup, window/trigger/accumulation/lateness và runner hỗ trợ. Các expected chưa thay thế actual logs.”

Spark withWatermark dùng delay theo event-time progress query quan sát, không trực tiếp nhận các markers CSV. Nếu dùng native query, phải ghi batches/output mode/effective watermark và kết quả đo riêng. Nếu dùng custom contract adapter, gắn nhãn adapter và ghi expected 90/50/140 hoặc 70/50/120; không gọi đó là native default đã chạy.

Cần bổ sung version/runtime, source order, timestamp unit/UTC, identity lifecycle, trigger/output mode, sink protocol và actual publication/audit trace.

### Đáp án 5

| Metric | P120 | P0 |
|---|---:|---:|
| Logical emissions | 3 | 2 |
| Lần thay thế sau bản đầu | 1 | 0 |
| Current rows cuối | 2 | 2 |
| Current total | 140 | 120 |

P120 history SUM ra 70 + 90 + 50 = 210. Current phải chọn W0 bản 90 và W1 bản 50 rồi SUM thành 140.

Không suy physical sink attempts vì có retries. Không suy micro-batch count vì batch có thể gộp nhiều records/windows và Spark output mode không tự tương đương Beam panes.

Nếu actual runner có thêm closing pane, cần báo actual count riêng với nguyên nhân; current có thể vẫn là 140.

### Đáp án 6

Sau marker đầu: P120 có hai aggregate logic W0/W1; P0 chỉ còn W1. Sau marker cuối: cả hai có 0 aggregate logic đang giữ trong model.

Current report cuối vẫn có hai rows. Ledger finite vẫn nhớ năm unique IDs. Đây là ba lifecycle khác nhau, nên cleanup aggregate không xóa row doanh thu và không tự quyết định dedup retention.

Đưa E2 lặp vào adjustment vi phạm dedup trước phân loại/aggregation. E2 không là unique late event mới và không được tạo khoản điều chỉnh 40. Triển khai cần ledger identity đủ cho khoảng replay/duplicate đã cam kết.

### Đáp án 7

Không thể tuyên bố chỉ đổi retention đã hồi phục kết quả P120. W0 state có thể đã bị dọn và E4 đã được phân loại theo P0. Tăng thời gian giữ không tự tái tạo accumulator hoặc phát lại raw event.

Kế hoạch:

- Replay P0: cùng journal/order/markers, fresh state/ledger phù hợp, generation P0 mới; expected 70/50/120.
- Replay P120: cùng journal/order/markers nhưng policy P120, fresh state/ledger phù hợp, generation P120 mới; expected 90/50/140.
- Full backfill: snapshot đầy đủ unique events, aggregate event-time không loại E4/E5 theo streaming horizon; generation backfill 100/50/150.

Giữ input/control history và policy/runtime manifest để tái lập. Nếu chỉ còn event history, có căn cứ tính unique backfill nhưng chưa đủ tái lập mọi streaming firing.

Cần output namespace rõ và cutover có điều kiện; không cộng kết quả của các generations.

### Đáp án 8

Có thể chọn generation backfill mới: đọc raw snapshot, dedup E2, tính W0 = 100 và W1 = 50, kiểm tra rồi chuyển current view sang generation đó. Hoặc thay window total bằng revision hợp lệ theo protocol được phép sửa.

Trong một generation, bản 70 revision cũ tới sau 90 phải bị từ chối/cách ly. Retry cùng bản 90 với cùng revision/payload là no-op. Cùng revision khác payload là conflict. Không cấp version cao mới cho payload 70 cũ chỉ vì nó được retry.

E5 đã nằm trong W0 = 100 nên không cộng adjustment 10 thêm lần nữa. Full replacement và áp delta adjustment phải có phạm vi/identity rõ; không thực hiện cả hai cho cùng đóng góp.

Đối soát:

```text
raw deliveries = 190
duplicate E2    = 40
unique total   = 150

P120 current   = 90 + 50 = 140
P120 audit     = 10
140 + 10       = 150

P0 current     = 70 + 50 = 120
P0 audit       = 20 + 10 = 30
120 + 30       = 150

backfill       = 100 + 50 = 150
```

Chuyển P0 sang P120 trong phép chạy độc lập làm W0 state giữ lâu hơn theo watermark, thêm một late replacement, nhận thêm E4 = 20 và giảm adjustment từ 30 xuống 10.

Chưa có số đo state bytes, CPU, checkpoint size, sink retry cost hoặc latency. Cần đo runtime với cấu hình/workload được kiểm soát; không suy các tài nguyên đó từ số tiền 20 hoặc số emissions 3 so với 2.
