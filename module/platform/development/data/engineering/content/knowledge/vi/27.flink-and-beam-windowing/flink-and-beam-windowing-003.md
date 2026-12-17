# Biểu diễn cùng phép tổng hợp bằng Beam và so sánh kết quả tạm thời với bản cập nhật muộn

## 1. Cùng một tổng, nhiều thời điểm công bố

Trong module DATA_ENGINEERING, bài này nối phép tổng hợp streaming với báo cáo, đối soát và vận hành dữ liệu trong kho/lakehouse.

Một báo cáo doanh thu theo cửa sổ có thể phát một giá trị đúng với dữ liệu đã biết, rồi sửa khi nhận thêm giao dịch đến muộn. “Đã phát” không luôn đồng nghĩa “không được sửa nữa”.

Apache Beam cho phép diễn đạt riêng bốn quyết định:

```text
Window: giao dịch thuộc nhóm thời gian nào?
Trigger: khi nào nhóm phát một pane kết quả?
Allowed lateness: còn giữ cơ hội nhận muộn đến đâu?
Accumulation mode: pane mới chứa tổng tích lũy hay phần mới?
```

Sink còn phải quyết định áp pane như thế nào. Nếu panes tích lũy là 70 rồi 90 mà sink cộng cả hai, báo cáo sai thành 160.

Bài thực hiện đúng tình huống **cua-so-doanh-thu**: chốt doanh thu khi có giao dịch đến muộn. Một đồng hồ giả lập trong một ngày UTC phát cả events và watermark toàn luồng theo thứ tự đã cho. Đơn vị amount giữ nguyên là đơn vị tiền trong đề; không tự suy là đồng, cent hay một loại tiền cụ thể.

Code Beam Python dùng cấu hình và TestStream để người học tự chạy; code reference Python mô phỏng hợp đồng giúp đối chiếu. Bài chưa thực thi các chương trình trên runner/cluster cụ thể khi soạn. Các kết quả là kỳ vọng tính từ fixture, không phải số đo runtime.

## 2. Dữ kiện cần có để tự giải bài

### 2.1. Nhật ký đầu vào đầy đủ

Thứ tự dòng là thứ tự nhận. received_at là đồng hồ nhận của bộ kiểm thử; event_at là event time; dòng watermark phát mốc tiến độ **toàn luồng đã hợp nhất**, không chứa giao dịch.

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

Có sáu lần giao event nhưng chỉ năm event_id duy nhất. E2 lần thứ hai có cùng event_at và amount, là duplicate; E5 có identity mới, không phải duplicate.

Tất cả events của fixture hợp lệ về schema và số tiền. Không có refund, amount âm, null hay sửa nội dung cùng ID. Các trường hợp đó cần contract khác nếu bổ sung; không tự đưa chúng vào phép tính này.

### 2.2. Hai cửa sổ

Cửa sổ năm phút, gồm đầu và loại cuối:

```text
W0 = [10:00:00,10:05:00)
W1 = [10:05:00,10:10:00)
```

E1, E2, E4, E5 thuộc W0. E3 đúng 10:05:00 thuộc W1.

Không phân cửa sổ bằng received_at. Nếu làm vậy, E4/E5 bị chuyển sang cửa sổ nhận sau và bài toán doanh thu event-time đã đổi.

### 2.3. Hợp đồng thời gian giữ hai phút

Quy tắc:

1. Khử trùng theo event_id trước khi tính tổng.
2. Phát bản đầu khi watermark vượt cuối cửa sổ.
3. Giữ trạng thái thêm hai phút theo watermark tính từ cuối cửa sổ.
4. Trong khoảng còn giữ, event mới hợp lệ đến muộn làm phát tổng tích lũy mới.
5. Sau thời điểm giữ, event mới quá hạn được đưa vào danh sách điều chỉnh.
6. Sink thay thế theo khóa cửa sổ, không cộng các phiên bản tổng.
7. Chạy bù dùng toàn bộ unique events để đối soát.
8. Lặp lại độc lập với thời gian giữ bằng 0.

“Giữ thêm hai phút” không phải hai phút kể từ received_at của lần phát. Với W0, horizon theo event-time progress kết thúc gần 10:07; marker 10:07:10 đã vượt rõ. Với W1, horizon kết thúc gần 10:12; marker 10:12:10 vượt rõ.

Fixture tránh đặt marker đúng biên cleanup. SDK/runner thường dùng timestamp cuối có độ phân giải nội bộ; không suy các dấu > và equality ở mọi hệ thống hoàn toàn giống nhau.

### 2.4. Các kết quả cần đạt

| Mốc quan sát | Kỳ vọng giữ 2 phút |
|---|---|
| Watermark 10:05:10 | W0 phát 70; W1 có E3 nhưng chưa phát on-time |
| E4 rồi E2 lặp | W0 thay 70 bằng 90; E2 không cộng thêm |
| Watermark 10:07:10 rồi E5 | W0 hết thời gian giữ; E5 vào điều chỉnh |
| Watermark 10:12:10 | Bản cuối luồng W0=90, W1=50, total 140 |
| Chạy bù unique events | W0=100, W1=50, total 150 |

Giữ 0 cho W0=70, W1=50, total 120; E4/E5 đều cần điều chỉnh. Không cộng hai run giữ 2 và giữ 0 thành một báo cáo.

## 3. Biểu diễn phép tính trong mô hình Beam

### 3.1. Timestamp phải gắn với element

Một PCollection element cần mang event timestamp để WindowInto gán đúng cửa sổ. Một field string tên event_at chưa tự bảo đảm Beam dùng field đó.

Trong lab:

```text
(E1,10:00:20,30) có timestamp Beam10:00:20
(E3,10:05:00,50) có timestamp Beam10:05:00
```

TestStream dùng TimestampedValue để gán timestamp, và advance_watermark_to để tiến watermark. Nó phân biệt rõ event time với processing-time advancement. [API TestStream](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.testing.test_stream.html).

Một dòng watermark của CSV được chuyển thành lệnh điều khiển TestStream, không thành element có amount 0. Nếu coi nó là giao dịch, phép tính/count và tiến độ đều bị diễn giải sai.

### 3.2. FixedWindows gán nhóm, không tự định thời điểm phát

WindowInto(FixedWindows(300)) xác định một event thuộc khoảng năm phút nào.

Sau đó:

```text
key = "revenue-all"
value = amount
CombinePerKey(sum)
```

Tất cả events trong bài đã ở một luồng doanh thu hợp nhất và không có khóa cửa hàng/tiền tệ khác. Key hằng giúp diễn đạt một tổng trên mỗi window; không tự nhóm theo event_id để tính doanh thu vì đó là khóa dedup, không phải khóa aggregate.

Nếu workload có nhiều currency/store, bổ sung đúng business key trước aggregate. Một tổng chung across currencies không có nghĩa vì chúng đều là integer.

### 3.3. Trigger tạo các pane kết quả

Pane là một lần phát kết quả cho key/window. Nó không nhất thiết là một partition, một batch hay một giao dịch riêng.

Một window có thể có:

- EARLY: phát trước watermark qua cuối window nếu cấu hình.
- ON_TIME: phát khi watermark đi qua cuối window theo trigger.
- LATE: phát sau đó khi còn chấp nhận event mới.

Bài không cấu hình early firing trước cuối window. Vì vậy bản 70 là **ON_TIME nhưng còn có thể sửa**, không phải EARLY pane trong thuật ngữ Beam.

Tên “on-time” nói về thời điểm trigger, không chứng minh tất cả sự kiện của lịch sử đã đến. Chỉ sau horizon/cleanup của contract mới gọi giá trị đã ổn định trong phạm vi late policy.

### 3.4. Allowed lateness không thay trigger

```python
beam.WindowInto(
    FixedWindows(300),
    trigger=AfterWatermark(late=AfterCount(1)),
    accumulation_mode=AccumulationMode.ACCUMULATING,
    allowed_lateness=120,
)
```

Bốn thành phần có vai trò riêng:

| Thành phần | Ý định của bài |
|---|---|
| FixedWindows(300) | Nhóm event-time năm phút |
| AfterWatermark | Phát bản đầu khi watermark qua cuối window |
| late=AfterCount(1) | Sau on-time, một unique late element đủ làm late trigger |
| ACCUMULATING | Pane sau mang tổng của input đã chấp nhận tích lũy |
| allowed_lateness=120 | Giữ cơ hội late updates tới horizon của window |

AfterWatermark không có late trigger có thể kết thúc mà không phát các late updates cần thiết. Chỉ tăng allowed_lateness chưa nói đầy đủ lịch phát kết quả. [API trigger Beam Python](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.trigger.html).

AfterCount(1) diễn đạt điều kiện theo một element sau dedup. Nó không hứa một RPC/commit sink riêng lập tức trong wall time; runner có thể xử lý bundle, backpressure và scheduling. Trong TestStream có E4 riêng giữa các lệnh control, kỳ vọng quan sát late pane 90.

### 3.5. Accumulating và discarding tạo payload khác nhau

Với E1=30, E2=40 đã có bản đầu 70, E4=20 tới khi W0 còn sống:

```text
ACCUMULATING:
  pane0 = 70
  pane1 = 90

DISCARDING:
  pane0 = 70
  pane1 = 20
```

Cả hai có thể được sử dụng trong một protocol phù hợp, nhưng contract bài yêu cầu tổng tích lũy và replacement, nên chọn ACCUMULATING.

Nếu sink replacement nhận 20 từ discarding, W0 sai thành 20. Nếu sink cộng nhận 70 rồi 90 từ accumulating, W0 sai thành 160.

Accumulating không tự deduplicate E2. Nó chỉ quyết định giữ đóng góp giữa các lần trigger; dedup identity vẫn phải xảy ra riêng trước sum.

### 3.6. Không dùng pane index như “mức trễ”

Pane index tăng theo số lần phát trong key/window. Nó không là số phút trễ, không là batch ID global và không tự sống ổn định qua một job replay mới.

PaneInfo giúp trace timing/index/is_first/is_last theo runner/trigger. Không dùng is_last như bảo đảm business finality duy nhất: trigger còn late firings hoặc cleanup có thể không phát một pane mới đúng tại horizon.

Muốn báo cáo “không còn nhận sửa theo contract”, theo dõi watermark/horizon và metadata publication phù hợp. Không bắt buộc tạo một bản 90 mới khi cleanup nếu giá trị không đổi và trigger không yêu cầu.



## 4. Khử trùng, late update và sự kiện quá hạn

### 4.1. E2 lặp khác E4/E5

E2 lần thứ hai có identity/payload đã thấy. Nó không thêm 40, không tạo late pane và không được coi là adjustment mới.

E4/E5 có ID mới. E4 tới khi W0 còn giữ ở cấu hình 2 phút, còn E5 tới sau horizon. Ở cấu hình 0, cả E4/E5 quá hạn nhưng E2 vẫn chỉ là duplicate.

Có hai lifecycle riêng:

```text
seen[event_id] → payload để nhận diện trùng/conflict
aggregate[key, window] → tổng và metadata lần phát
```

Dọn aggregate W0 không có nghĩa được quên mọi event_id cần cho replay/dedup. Lab giữ seen state ở GlobalWindow cho đúng năm IDs của fixture, không đặt TTL. Đây là lựa chọn cho test hữu hạn, không phải thiết kế state bounded cho luồng vô hạn.

Nếu cùng E2 nhưng amount 41 thay 40, lab báo conflict. Product cho phép correction cần version/identity và cách cập nhật đóng góp cũ riêng, không âm thầm bỏ payload mới hoặc thay ledger mà quên aggregate.

### 4.2. Diễn biến giữ 2 phút

Trước marker đầu:

```text
W0 có E1/E2 → total70
W1 có E3    → total50
```

E3 tới received_at 10:05:10 không tự phát watermark. Marker 10:05:10 xuất hiện ở dòng control received_at 10:05:20 mới làm W0 phát 70 ON_TIME. W0 còn giữ tới horizon 10:07.

E4 nhận 10:05:30, event_at 10:04. Watermark vẫn 10:05:10, nằm sau end nhưng trước horizon W0:

```text
70 +20 =90 → late pane90 → thay W0=70 bằng90
```

E2 lặp nhận 10:05:40 bị dedup; W0 giữ 90 và không phát thêm.

Marker 10:07:10 vượt horizon W0. Cleanup không nhất thiết tạo thêm pane 90 nếu trigger không yêu cầu. Giá trị cuối trong phạm vi late policy là 90.

E5 nhận 10:08, event_at 10:04:50, amount 10. Nó mới nhưng window đã hết hạn:

```text
report W0 vẫn90
adjustment = E5, windowW0, amount10
```

Không chuyển E5 sang W1 theo received_at và không cộng nó vào report mà vẫn gọi total 140.

Marker 10:12:10 làm W1 phát 50 và đi qua horizon của W1. Report cuối theo khóa là 90/50, total 140.

### 4.3. Bản cuối luồng khác chạy bù

Chạy bù toàn unique events:

```text
W0=30+40+20+10=100
W1=50
total150
```

Khoảng thiếu 10 đúng bằng E5. E2 duplicate 40 không được cộng thêm vào backfill hoặc adjustment.

Trong cấu hình bài không có early firing, các logical panes cần quan sát:

| Window | Payload/timing |
|---|---|
| W0 | 70 ON_TIME, 90 LATE |
| W1 | 50 ON_TIME |
| Tổng | 3 logical panes |

Tổng payload 70+90+50=210 không phải doanh thu. Sink lấy bản hiện tại mỗi window:90+50=140.

Physical delivery/retry và pane bổ sung do closing policy nếu có phải ghi riêng. Không thêm một lần phát 90 vào expected chỉ vì state được dọn.

### 4.4. Chạy lại giữ 0

Tại marker 10:05:10, W0 phát 70 rồi không còn khoảng giữ. E4 trở thành adjustment 20. E2 vẫn duplicate. E5 là adjustment 10. W1 cuối phát 50.

| Đại lượng | Giữ 2 phút | Giữ 0 |
|---|---:|---:|
| W0 cuối luồng | 90 | 70 |
| W1 cuối luồng | 50 | 50 |
| Tổng luồng | 140 | 120 |
| Adjustment IDs | E5 | E4, E5 |
| Adjustment amount | 10 | 30 |
| Logical panes theo cấu hình | 3 | 2 |
| Backfill unique | 150 | 150 |

Hai run độc lập. Không cộng 140 và 120, cũng không coi giữ 0 là xóa E4/E5 khỏi raw history.

Giữ 2 tăng thời gian aggregate state và một late replacement, nhưng giảm adjustment từ 30 xuống 10. Đây không là số đo MiB/CPU. Cần cardinality, row width, state backend/runner, checkpoint và sink metrics để đánh giá chi phí thực.

Giảm aggregate horizon không tự giảm dedup horizon. Lab vẫn phải nhận ra E2 khi window đã hết hạn trong cấu hình 0.

## 5. Reference model cho hợp đồng đã giao

### 5.1. Vai trò và giới hạn

Code Python dưới đây là oracle của fixture, không phải Beam runner. Nó dùng marker toàn luồng được giao, không suy watermark từ max event_at.

Giờ được đổi thành số giây từ 00:00 UTC của cùng ngày giả lập, không thêm ngày lịch nghiệp vụ.

Model tạo emissions, current report, adjustments, duplicate IDs và backfill. Nó không mô phỏng checkpoint/network/bundle/watermark propagation.

### 5.2. Code tự chứa

```python
from collections import defaultdict

ROWS = [
    ("event", "10:01:00", "E1", "10:00:20", 30, None),
    ("event", "10:03:00", "E2", "10:02:00", 40, None),
    ("event", "10:05:10", "E3", "10:05:00", 50, None),
    ("watermark", "10:05:20", None, None, None, "10:05:10"),
    ("event", "10:05:30", "E4", "10:04:00", 20, None),
    ("event", "10:05:40", "E2", "10:02:00", 40, None),
    ("watermark", "10:07:30", None, None, None, "10:07:10"),
    ("event", "10:08:00", "E5", "10:04:50", 10, None),
    ("watermark", "10:12:30", None, None, None, "10:12:10"),
]


def seconds(text):
    hour, minute, second = map(int, text.split(":"))
    return hour * 3600 + minute * 60 + second


def clock(value):
    return (
        f"{value // 3600:02d}:"
        f"{value % 3600 // 60:02d}:"
        f"{value % 60:02d}"
    )


def window_key(event_at):
    start = seconds(event_at) // 300 * 300
    return (start, start + 300)


def run_contract(keep_seconds):
    seen = {}
    active = {}
    current = {}
    emissions = []
    adjustments = []
    duplicates = []
    watermark = -1

    def emit(key, value, timing, observed_at):
        current[key] = value
        emissions.append(
            (clock(key[0]), clock(key[1]), value, timing, observed_at)
        )

    for kind, received_at, event_id, event_at, amount, marker in ROWS:
        if kind == "watermark":
            new_watermark = seconds(marker)
            assert new_watermark >= watermark
            watermark = new_watermark

            for key in sorted(list(active)):
                state = active[key]
                if not state["fired"] and watermark > key[1]:
                    emit(key, state["total"], "ON_TIME", received_at)
                    state["fired"] = True

                # Markers của fixture cách xa equality cleanup.
                if watermark > key[1] + keep_seconds:
                    del active[key]
            continue

        payload = (event_at, amount)
        if event_id in seen:
            if seen[event_id] != payload:
                raise ValueError("Conflicting event identity")
            duplicates.append(event_id)
            continue

        # Dedup trước phân loại late và trước sum.
        seen[event_id] = payload
        key = window_key(event_at)

        if watermark > key[1] + keep_seconds:
            adjustments.append((event_id, key, amount, received_at))
            continue

        state = active.setdefault(key, {"total": 0, "fired": False})
        state["total"] += amount
        if state["fired"]:
            emit(key, state["total"], "LATE", received_at)

    backfill = defaultdict(int)
    for event_at, amount in seen.values():
        backfill[window_key(event_at)] += amount

    return {
        "current": current,
        "emissions": emissions,
        "adjustments": adjustments,
        "duplicates": duplicates,
        "backfill": dict(backfill),
    }


w0 = (seconds("10:00:00"), seconds("10:05:00"))
w1 = (seconds("10:05:00"), seconds("10:10:00"))

two_minutes = run_contract(120)
zero_minutes = run_contract(0)

assert two_minutes["current"] == {w0: 90, w1: 50}
assert zero_minutes["current"] == {w0: 70, w1: 50}
assert two_minutes["duplicates"] == ["E2"]
assert zero_minutes["duplicates"] == ["E2"]

assert [row[0] for row in two_minutes["adjustments"]] == ["E5"]
assert [row[0] for row in zero_minutes["adjustments"]] == ["E4", "E5"]
assert len(two_minutes["emissions"]) == 3
assert len(zero_minutes["emissions"]) == 2
assert two_minutes["backfill"] == {w0: 100, w1: 50}
assert zero_minutes["backfill"] == {w0: 100, w1: 50}

for label, result in [("keep120", two_minutes), ("keep0", zero_minutes)]:
    stream_total = sum(result["current"].values())
    adjustment_total = sum(row[2] for row in result["adjustments"])
    backfill_total = sum(result["backfill"].values())
    assert stream_total + adjustment_total == backfill_total == 150

    print(label)
    print("emissions:", result["emissions"])
    print("stream total:", stream_total)
    print("adjustments:", result["adjustments"])
    print("backfill total:", backfill_total)
```

### 5.3. Đối chiếu chính xác nghĩa là giữ timeline

Model chỉ cập nhật watermark ở các dòng control. Một adapter dùng max(event_at)−delay tự động là cơ chế khác; các mốc có thể khác và làm admission/firing khác.

Nếu muốn so hai generator, đặt tên/report thành hai thí nghiệm. Không thay generator rồi vẫn khẳng định đã dùng nguyên watermark fixture.

Model cũng dedup trước late classification. Trong giữ 0, E2 lặp không thành adjustment 40 dù W0 không còn aggregate state.

### 5.4. Nơi giữ events quá hạn trong Beam lab

WindowInto/CombinePerKey chuẩn của lab không cung cấp output tag tự động mang mọi element bị loại vì quá allowed lateness. WindowInto cấu hình chiến lược window, không có tùy chọn tương đương sideOutputLateData của Flink window API. [WindowInto Python](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.core.html#apache_beam.transforms.core.WindowInto).

Theo yêu cầu tình huống, dùng nhật ký input đầy đủ và markers để đối chiếu. Adjustments của reference model là danh sách audit đó.

Không gọi danh sách này là side output đã lấy từ Beam runner. Nó là replay audit theo contract, cần nguồn raw/control/version đủ để tái lập.

Nếu product cần adjustment stream trực tiếp, có thể thiết kế admission/state/timer riêng hoặc pipeline audit có tiến độ được kiểm soát. Đó là logic bổ sung cần kiểm tra, không chỉ thêm `.with_outputs("late")` vào combine.

Cũng không lấy raw IDs trừ pane IDs: aggregate panes không mang toàn bộ membership events. Cần metadata/audit đúng grain để phân biệt E5 quá hạn với E2 duplicate.


## 6. Lab Beam Python: cùng fixture, hai lần chạy độc lập

### 6.1. Phạm vi phiên bản và cách dùng

Lab nhắm API **Apache Beam Python 2.78.0** và chọn rõ `BundleBasedDirectRunner` cho kiểm thử streaming cục bộ. `DirectRunner` là một runner lựa chọn triển khai; chỉ viết tên chung không đủ mô tả môi trường đã chạy. [Tài liệu Direct runner 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.runners.direct.direct_runner.html).

Người học có thể cài trong môi trường Python tương thích với bản Beam này:

```text
python -m pip install "apache-beam==2.78.0"
```

Đặt code mục 5.2 và code dưới đây trong cùng một chương trình: lab tái sử dụng `ROWS`, `seconds`, `clock`, `w0` và `w1`. Chạy chương trình sẽ thực hiện reference model trước, rồi hai pipeline Beam. Không cần Kafka, sink ngoài hay chờ bằng `sleep`.

Code là bài thực hành để tự chạy, chưa có kết quả thực thi được ghi nhận trong tài liệu. Khi chuyển runner, phải kiểm tra khả năng hỗ trợ TestStream, keyed state, triggers, allowed lateness và streaming assertions.

### 6.2. Nguồn TestStream giữ nguyên thứ tự

Ở đây, số giây từ nửa đêm được dùng như timestamp Unix của ngày neo kỹ thuật 0. Đây chỉ là phép ánh xạ nhất quán để chạy test; đề không cung cấp và bài không gán thêm ngày lịch kinh doanh.

```python
import json
from typing import Tuple

import apache_beam as beam
from apache_beam.coders import StrUtf8Coder
from apache_beam.options.pipeline_options import PipelineOptions
from apache_beam.runners.direct.direct_runner import BundleBasedDirectRunner
from apache_beam.testing.test_stream import TestStream
from apache_beam.testing.util import assert_that, equal_to
from apache_beam.transforms.trigger import (
    AccumulationMode,
    AfterCount,
    AfterWatermark,
)
from apache_beam.transforms.userstate import ReadModifyWriteStateSpec
from apache_beam.transforms.window import (
    FixedWindows,
    GlobalWindows,
    TimestampedValue,
)
from apache_beam.utils.windowed_value import PaneInfoTiming


def make_test_stream():
    stream = TestStream().advance_watermark_to(0)
    previous_receive = seconds(ROWS[0][1])

    for kind, received_at, event_id, event_at, amount, marker in ROWS:
        receive = seconds(received_at)
        elapsed = receive - previous_receive
        assert elapsed >= 0
        if elapsed:
            stream = stream.advance_processing_time(elapsed)
        previous_receive = receive

        if kind == "watermark":
            stream = stream.advance_watermark_to(seconds(marker))
        else:
            stream = stream.add_elements([
                TimestampedValue(
                    (event_id, (event_at, amount)),
                    seconds(event_at),
                )
            ])

    # Chỉ kết thúc harness; không thêm một giao dịch/marker nghiệp vụ.
    return stream.advance_watermark_to_infinity()
```

`advance_processing_time` giữ khoảng cách giữa các `received_at` để fixture dễ truy vết. Trigger của lab không dùng processing time, nên các khoảng này không quyết định admission của E4/E5. Bỏ chúng vẫn phải giữ nguyên thứ tự element và watermark.

Marker cuối được giao, `10:12:10`, đã vượt horizon của cả hai cửa sổ. `advance_watermark_to_infinity()` chỉ đóng TestStream và cho assertions hoàn tất; không được lấy thao tác này làm bằng chứng nguồn production sẽ tự phát watermark khi idle hoặc khi không còn event. [API điều khiển TestStream](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.testing.test_stream.html).

### 6.3. Dedup theo ID trước khi windowed aggregate

```python
class DeduplicateFiniteFixture(beam.DoFn):
    SEEN = ReadModifyWriteStateSpec("seen_payload", StrUtf8Coder())

    def process(self, element, seen=beam.DoFn.StateParam(SEEN)):
        event_id, (event_at, amount) = element
        canonical_payload = json.dumps(
            [event_at, amount],
            separators=(",", ":"),
        )
        old_payload = seen.read()

        if old_payload is None:
            seen.write(canonical_payload)
            # ParDo giữ timestamp của input khi yield giá trị thông thường.
            yield element
        elif old_payload != canonical_payload:
            raise ValueError(
                f"Conflicting payload for event_id={event_id}"
            )
        # Cùng ID/cùng payload: không yield gì.


class DescribePane(beam.DoFn):
    def process(
        self,
        element,
        window=beam.DoFn.WindowParam,
        pane=beam.DoFn.PaneInfoParam,
    ):
        business_key, total = element
        timing_name = {
            PaneInfoTiming.EARLY: "EARLY",
            PaneInfoTiming.ON_TIME: "ON_TIME",
            PaneInfoTiming.LATE: "LATE",
            PaneInfoTiming.UNKNOWN: "UNKNOWN",
        }[pane.timing]

        start = window.start.micros // 1_000_000
        end = window.end.micros // 1_000_000
        yield (
            business_key,
            clock(start),
            clock(end),
            total,
            pane.index,
            timing_name,
        )
```

Input của DoFn là KV với key `event_id`. State thuộc key/window; dùng `GlobalWindows` trước dedup để E2 còn được nhận diện khi aggregate W0 đã hết hạn. `ReadModifyWriteStateSpec` cung cấp ô value state đọc/ghi cho DoFn. [API state Python 2.78.0](https://beam.apache.org/releases/pydoc/2.78.0/apache_beam.transforms.userstate.html).

State này giữ năm unique IDs tới cuối fixture, kể cả ID của E5 bị aggregate loại sau đó. Không có TTL hoặc garbage collection riêng cho ledger trong code. Với nguồn vô hạn, số IDs có thể tăng vô hạn; cần thiết kế dedup horizon/replay contract và kho identity phù hợp trước khi dùng production.

Không chuyển sang dedup theo từng fixed window rồi mặc nhiên cho rằng đã đáp ứng mọi replay. Window GC có thể làm mất ID cần nhận diện. Nếu có TTL, một duplicate xuất hiện sau TTL phải được xử lý theo quy tắc đã công bố, không thể đồng thời hứa nhớ trùng mãi và state hữu hạn miễn phí.

### 6.4. Pipeline và assertions trên panes

```python
def check_panes_and_current(expected_panes, expected_report, expected_total):
    def matcher(actual):
        actual = list(actual)

        # Kiểm tra multiset: không yêu cầu thứ tự giao giữa các windows.
        equal_to(expected_panes)(actual)

        current = {}
        revision = {}
        for key, start, end, total, index, timing in actual:
            window_key_text = (key, start, end)
            if index > revision.get(window_key_text, -1):
                revision[window_key_text] = index
                current[window_key_text] = total

        assert current == expected_report, (current, expected_report)
        assert sum(current.values()) == expected_total

    return matcher


def run_beam_case(keep_seconds):
    if keep_seconds == 120:
        trigger = AfterWatermark(late=AfterCount(1))
        expected_panes = [
            ("revenue-all", "10:00:00", "10:05:00", 70, 0, "ON_TIME"),
            ("revenue-all", "10:00:00", "10:05:00", 90, 1, "LATE"),
            ("revenue-all", "10:05:00", "10:10:00", 50, 0, "ON_TIME"),
        ]
        expected_report = {
            ("revenue-all", "10:00:00", "10:05:00"): 90,
            ("revenue-all", "10:05:00", "10:10:00"): 50,
        }
        expected_total = 140
    elif keep_seconds == 0:
        trigger = AfterWatermark()
        expected_panes = [
            ("revenue-all", "10:00:00", "10:05:00", 70, 0, "ON_TIME"),
            ("revenue-all", "10:05:00", "10:10:00", 50, 0, "ON_TIME"),
        ]
        expected_report = {
            ("revenue-all", "10:00:00", "10:05:00"): 70,
            ("revenue-all", "10:05:00", "10:10:00"): 50,
        }
        expected_total = 120
    else:
        raise ValueError("This fixture defines only keep=120 or keep=0")

    options = PipelineOptions(["--streaming"])
    with beam.Pipeline(
        runner=BundleBasedDirectRunner(),
        options=options,
    ) as pipeline:
        delivered = (
            pipeline
            | "Fixture" >> make_test_stream()
            | "DedupGlobalWindow" >> beam.WindowInto(GlobalWindows())
            | "DeclareEventKeyType" >> beam.Map(
                lambda item: item
            ).with_output_types(Tuple[str, Tuple[str, int]])
        )

        unique = (
            delivered
            | "Deduplicate" >> beam.ParDo(DeduplicateFiniteFixture())
        )

        totals = (
            unique
            | "RevenueKey" >> beam.Map(
                lambda item: ("revenue-all", item[1][1])
            ).with_output_types(Tuple[str, int])
            | "FiveMinuteWindows" >> beam.WindowInto(
                FixedWindows(300),
                trigger=trigger,
                accumulation_mode=AccumulationMode.ACCUMULATING,
                allowed_lateness=keep_seconds,
            )
            | "RevenueSum" >> beam.CombinePerKey(sum)
        )

        panes = totals | "DescribePanes" >> beam.ParDo(DescribePane())

        assert_that(
            panes,
            check_panes_and_current(
                expected_panes,
                expected_report,
                expected_total,
            ),
            label="CheckFixturePanes",
        )


if __name__ == "__main__":
    run_beam_case(120)
    run_beam_case(0)
```

Hai lời gọi tạo **hai pipeline mới**, nên không chia sẻ state và không cộng dồn outputs. Type hints làm rõ key dedup là string và key aggregate là string; keyed state cần coder key xác định được.

Assertions kiểm tra multiset panes vì Beam không hứa một thứ tự tổng thể của mọi output giữa windows. Với cùng window trong fixture này, pane index biểu diễn thứ tự phát cần đối chiếu; bản report lấy index lớn hơn trong **chính run kiểm thử đó**.

Kỳ vọng ba panes và hai panes gắn với fixture, trigger không early và late count một đã chọn. Khi chạy runner khác hoặc thay closing policy, ghi rõ pane thực tế, bao gồm pane đóng rỗng/lặp nếu có; không chỉnh expected cho qua mà bỏ qua khác biệt về contract. Khả năng thực hiện windowing và triggers phụ thuộc runner. [Bảng khả năng theo event time](https://beam.apache.org/documentation/runners/capability-matrix/where-in-event-time/).

Lab không lấy adjustments từ `totals`. Các asserts về E5 hoặc E4/E5 ở mục 5 là audit trên input journal. `equal_to` kiểm tra pane payload không chứng minh Beam đã xuất một native late-data stream.

### 6.5. Đọc kết quả theo đúng lớp

Khi tự chạy, phân biệt:

| Lớp | Cần quan sát |
|---|---|
| Nguồn test | Thứ tự six event deliveries và ba watermark markers được giữ |
| Dedup | Năm unique IDs; E2 lần hai không qua sum |
| Window/trigger | W0 70 ON_TIME rồi 90 LATE ở run 120 |
| Cleanup | W0 không nhận E5; không cần pane mới chỉ vì GC |
| Sink mô phỏng trong matcher | Latest W0/W1 cho total 140 hoặc 120 |
| Audit reference | IDs điều chỉnh và tổng thiếu so với backfill |

Một assertion thất bại là thông tin cần điều tra. Trước tiên xem SDK/runner/version, timestamp, propagated input watermark và trigger state; không kết luận số tiền của fixture thay đổi.


## 7. Sink thay thế tổng và replay an toàn

### 7.1. Grain của báo cáo

Một row báo cáo đại diện cho:

```text
business_key + window_start + window_end + policy/generation
```

Ở fixture, business key là `revenue-all`. Hai timestamps window phải có ý nghĩa event time và UTC nhất quán. Chỉ dùng chuỗi `10:00` làm khóa trong một hệ thống nhiều ngày sẽ làm các ngày đè nhau; fixture dùng cùng một ngày giả lập nên có thể hiển thị giờ để đọc.

Ví dụ payload khái niệm cho lần sửa W0:

```json
{
  "business_key": "revenue-all",
  "window_start": "10:00:00",
  "window_end": "10:05:00",
  "total": 90,
  "pane_timing": "LATE",
  "pane_index_in_run": 1,
  "policy": "keep120",
  "generation": "generation-do-bo-kiem-thu-quan-ly",
  "publication_revision": 2
}
```

`publication_revision` là version do protocol công bố quản lý bền vững theo key/window/generation; không phải field Beam tự sinh trong code mục 6. Hai revisions ví dụ 1 và 2 có thể ánh xạ lần phát 70 và 90 trong fixture, nhưng hệ production phải giữ được identity/revision khi retry.

### 7.2. Quy tắc nhận update

Một sink có thể áp protocol sau trong một thao tác atomic theo khóa:

```text
Nếu generation không phải đích đang xây dựng/đang được phép ghi:
    từ chối hoặc cách ly

Nếu chưa có row:
    insert total và revision

Nếu incoming.revision > stored.revision:
    replace total bằng incoming.total
    replace revision

Nếu incoming.revision == stored.revision:
    cùng payload → retry, không đổi
    khác payload → conflict, không âm thầm chọn một bản

Nếu incoming.revision < stored.revision:
    bỏ/cách ly bản cũ, không kéo báo cáo lùi
```

Mục đích là đồng thời xử lý retry và giao lệch thứ tự. Chỉ có `UPSERT total` nhưng không chống stale update có thể làm bản 70 đến lại sau bản 90 rồi đè báo cáo về 70.

Một outbox/publication ledger bền vững có thể gắn retry với cùng logical publication ID và revision; retry phải dùng lại identity đã cấp, không tạo version cao mới cho payload cũ. Việc này cần phối hợp checkpoint/transaction hoặc cơ chế idempotency cụ thể của sink. Chọn accumulating panes không tự cung cấp toàn bộ protocol đó.

Pane index trong lab đủ để tái dựng current trong một test run. Nó không tự trở thành version toàn cục qua job mới, thay topology, replay hoặc backfill. Không dùng `pane.index = 0` của một job replay để tranh chấp trực tiếp với `pane.index = 1` của job cũ.

### 7.3. Cộng doanh thu sau khi chọn phiên bản

Với giữ 120 giây:

```text
Lịch sử công bố:
  W0: 70 → 90
  W1: 50

Bảng hiện hành:
  W0: 90
  W1: 50

SUM(bảng hiện hành.total) = 140
```

Nếu cần lưu mọi pane để audit, dùng bảng history riêng với key/version. Query tiêu dùng phải chọn bản được công nhận mới nhất cho mỗi key/window trước khi SUM; `SUM` thẳng history cho 210.

Một view current theo window và một history có version giúp nhìn thấy cả số công bố hiện tại lẫn quá trình sửa. Không yêu cầu người đọc báo cáo tự biết 70 là bản cũ để trừ bằng tay.

### 7.4. Chạy bù là xây lại dữ liệu ở phạm vi rõ ràng

Backfill có đủ năm unique events nên W0 phải là 100. Có hai cách công bố hợp lệ nếu protocol thực hiện đúng:

- Thay tổng W0 từ 90 thành 100; chênh lệch kinh tế là 10.
- Tạo một output generation backfill chứa W0 = 100, W1 = 50, đối chiếu rồi chuyển con trỏ báo cáo sang generation đó.

Không append thêm một row cộng 100 vào W0 = 90. Không áp thêm adjustment E5 sau khi full backfill đã chứa E5.

Replay giữ nguyên cả input journal, markers và contract có thể tái lập report 140. Full backfill dùng tất cả unique events tạo 150 là mục tiêu khác. Nếu replay chỉ còn events nhưng mất markers/thứ tự, không hứa tái lập mọi pane của run streaming ban đầu.

Khi so giữ 0 với giữ 120, dùng namespace/generation riêng. Mỗi generation phải có policy version và metadata input snapshot/offset để biết báo cáo nào đang được đọc.

### 7.5. Adjustment phải có identity và lineage

Một adjustment audit cần tối thiểu:

| Field | Ý nghĩa |
|---|---|
| event_id, event_at, amount | Sự kiện gốc và giá trị |
| target business key/window | Nơi giá trị bị thiếu |
| received_at | Thời điểm nhận trong journal |
| watermark lúc phân loại | Căn cứ admission |
| policy/version và generation | Quy tắc của lần chạy |
| reason | Quá horizon, khác với duplicate/conflict |
| source position hoặc journal reference | Truy ngược bản gốc và replay |

Trong giữ 120: chỉ E5, amount 10, target W0. Trong giữ 0: E4 amount 20 và E5 amount 10. E2 lần lặp thuộc duplicate audit, không là một khoản điều chỉnh 40.

Nếu lưu raw journal trong lakehouse rồi xây bảng current/history và bảng đối soát, phải giữ đúng các grain này. Tác vụ điều phối backfill chỉ cutover sau khi kiểm tra unique total 150, report cộng adjustments bằng 150, và không có conflict identity. Kiểm tra chất lượng có thể chạy sau tác vụ streaming/backfill; tên công cụ không thay thế điều kiện đối soát.

## 8. So sánh Flink, Beam và Spark mà không đổi hợp đồng ngầm

### 8.1. Điều kiện để gọi là “cùng bài toán”

Trước khi so output, cố định:

1. Cùng input/order và event timestamps.
2. Cùng dedup identity/payload policy.
3. Cùng **tiến độ watermark hiệu lực tại aggregate**.
4. Cùng cửa sổ nửa mở năm phút.
5. Cùng điểm phát đầu và horizon nhận muộn.
6. Cùng cumulative update và replacement sink.
7. Cùng mục tiêu replay hoặc full backfill.

“Đều window năm phút” và “đều đặt hai phút” chưa đáp ứng các điều kiện này. Hai phút có thể là watermark delay ở một API, còn ở API khác là thời gian cho phép sau end trên watermark đã có.

Các marker trong đề là tiến độ toàn luồng hợp nhất. Khi triển khai nhiều source/partition, cần kiểm tra cách tổng hợp tiến độ, watermark hold và input idle; không thay chúng bằng max timestamp của một partition rồi coi là cùng fixture.

### 8.2. Ánh xạ Flink DataStream

Ở phạm vi **Flink 1.20**, sơ đồ sau thể hiện cấu hình cần có, không phải chương trình Java hoàn chỉnh:

```text
source/harness phát event timestamps + các watermark đã giao
    → dedup(event_id) trước window
    → keyBy(revenue business key)
    → TumblingEventTimeWindows(5 phút)
    → EventTimeTrigger
    → allowedLateness(2 phút)
    → sideOutputLateData(lateTag)
    → incremental sum + window metadata
    → replacement sink

lateTag → adjustment/audit sink có identity
```

Window API hỗ trợ giữ state theo allowed lateness, late firings và lấy dữ liệu quá hạn bằng side output đã cấu hình. Late firing là bản cập nhật của kết quả đã phát nên consumer phải xử lý cập nhật. [Window và late-data API Flink 1.20](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/).

Với event-time trigger thông thường và aggregate còn giữ, E4 làm đánh giá lại window đã qua end; sum tích lũy cần còn đóng góp 70 để cho 90. Không bọc trigger bằng purging behavior xóa phần tích lũy rồi vẫn kỳ vọng cùng tổng. Phân biệt firing với purging là phần cần đọc trong cấu hình triển khai.

Để kiểm tra đúng bài, harness một merged stream phải phát ba markers theo CSV, không dùng generator max timestamp trừ delay. Timestamp resolution và mốc `window.maxTimestamp` nội bộ cần ghi nhận; markers cách biên 10 giây tránh phụ thuộc equality của fixture.

Với giữ 0, cấu hình không giữ late state: E4/E5 đi nhánh quá hạn; E2 bị dedup từ trước nên không xuất hiện như khoản điều chỉnh. Đây là kỳ vọng hợp đồng cho test Flink, chưa là log thực thi cluster trong bài.

### 8.3. Spark Structured Streaming: watermark delay không phải allowed lateness của Beam

Phạm vi đối chiếu là **Spark 3.5.7**. `withWatermark(event_at, "2 minutes")` mô tả delay so với event-time progress Spark quan sát; nó không đọc field `watermark` của CSV thành lệnh điều khiển source. Watermark thực tế còn được cập nhật theo tiến độ query, không phải một đồng hồ received_at. [API withWatermark](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Vì thế đoạn cấu hình quen thuộc:

```text
withWatermark(event_at, "2 minutes")
groupBy(window(event_at, "5 minutes"))
sum(amount)
```

không tự biểu diễn hai pha: “phát khi marker vượt end, rồi giữ thêm hai phút theo chính marker đó”.

Trong query chuẩn, Update công bố rows thay đổi theo các micro-batches; Append cho window aggregation có watermark đợi điều kiện finalization để append. Chúng không là các Beam pane triggers ON_TIME/LATE. [Watermark và output modes Spark 3.5.7](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html).

Đặc biệt, max event_at của fixture chỉ tới 10:05:00. Không được coi marker cuối 10:12:10 là một event có timestamp mới để ép max tiến lên mà vẫn nói đã giữ nguyên input events. Tạo dummy event còn có thể làm thay count/tổng nếu không có logic loại bỏ rõ.

Để so đúng **hợp đồng được giao**, có thể xây adapter/state machine nhận event/control records, dedup trước admission, rồi thực hiện quy tắc mục 5. Nếu đặt trong ứng dụng Spark, đó là **custom contract adapter**, không phải kết quả native mặc định của ba dòng cấu hình trên. Adapter còn phải kiểm soát order/control progress giữa micro-batches; một DataFrame thông thường không tự hứa thứ tự toàn cục của các dòng CSV.

Không cần biến phần đối chiếu này thành lab Spark thứ hai. Điều bắt buộc là không báo 140 hoặc 120 như kết quả đo của native Spark khi chưa có cấu hình và log tương ứng.

### 8.4. Bảng kết quả theo cùng contract

Các con số dưới đây là kỳ vọng tính từ fixture:

| Công cụ/biểu diễn | Giữ 120: W0/W1/total | Giữ 0: W0/W1/total | Cách có adjustments |
|---|---|---|---|
| Beam với TestStream, trigger và dedup trong lab | 90 / 50 / 140 | 70 / 50 / 120 | Audit input journal/reference model |
| Flink với explicit-watermark harness và cấu hình trên | 90 / 50 / 140 | 70 / 50 / 120 | Native late side output sau dedup |
| Spark qua custom contract adapter/reference | 90 / 50 / 140 | 70 / 50 / 120 | Adapter/audit do ứng dụng thiết kế |
| Spark native chỉ window + withWatermark | Chưa xác định từ contract này | Chưa xác định từ contract này | Cần audit raw và cấu hình riêng |

Dòng Spark adapter là expected contract, không phải bằng chứng đã chạy adapter. Cả ba phiên bản native cụ thể đều chưa được thực thi trong lúc soạn bài.

Backfill unique theo event-time windows vẫn là W0 = 100, W1 = 50, total 150 ở mọi triển khai thực hiện đúng phép tính và dedup. Sự bằng nhau của backfill không chứng minh các streaming emissions giống nhau.

### 8.5. Số lần phát và chi phí state

| Tiêu chí | Beam lab | Flink khớp contract | Spark native window aggregation |
|---|---|---|---|
| Lần phát logic giữ 120 | 3 panes: 70, 90, 50 | 3 cập nhật cần có: 70, 90, 50 | Phụ thuộc batches/output mode, không suy là 3 |
| Lần phát logic giữ 0 | 2 panes: 70, 50 | 2 cập nhật cần có: 70, 50 | Không suy là 2 |
| Aggregate state giữ thêm | W0 tới horizon khoảng 10:07 | Cùng horizon nếu watermark khớp | Phụ thuộc watermark/query state policy |
| Dedup state | Ledger GlobalWindow của finite lab | Cần lifecycle ledger riêng | Cần lifecycle dedup riêng |
| Quá hạn | Audit journal | Side output đã cấu hình | Audit/custom logic |
| Consumer | Replacement theo window/version | Replacement theo window/version | Theo output mode và sink contract |

Số lần ghi vật lý có thể cao hơn số lần phát logic do retries. Một sink write bị retry không là một pane doanh thu mới. Đo emission count, retry count và committed replacement count ở ba metrics khác nhau.

State footprint không chỉ là hai row tổng. Cần tính accumulator, trigger/timer metadata, IDs dedup, input audit, checkpoint và pending sink writes. Với sum có thể giữ accumulator nhỏ thay vì mọi event, nhưng dedup ledger vẫn có chi phí theo số IDs.

Ở fixture, giữ 120 giây thêm một lần thay W0 và giảm khoản cần điều chỉnh từ 30 xuống 10. Không có dữ liệu để kết luận “tốn gấp đôi RAM” hoặc công cụ nào nhanh hơn. Muốn benchmark, cố định cardinality, tốc độ, skew, backend, runner, checkpoint và sink rồi đo riêng.


## 9. Quan sát và đối soát khi tự chạy

### 9.1. Log đủ để giải thích một lần sửa

Một record quan sát pane nên chứa:

```text
pipeline/SDK/runner version
policy và generation
business key, window start/end
pane total, timing, index, is_first/is_last
publication ID/revision và sink outcome
watermark/progress được runner quan sát ở operator liên quan
```

Không phải mọi runner đều cho đọc input watermark trực tiếp trong user DoFn. Nếu không có API thích hợp, dùng runner diagnostics/test harness và ghi rõ nguồn metric; không giả field `watermark` tự tồn tại trong `PaneInfo`.

Với E4, câu chuyện cần khớp: event timestamp thuộc W0, ID mới, marker hiệu lực đã qua end nhưng chưa qua horizon, aggregate còn 70, late trigger phát 90, sink thay bản trước.

Với E5, pane output không đủ để chứng minh nó quá hạn vì không có pane mang ID E5. Cần raw journal và policy/control progress hoặc admission audit. Khi có tiến độ bị hold ở transform trung gian, phải phân biệt watermark source phát với watermark aggregate thực sự nhận.

### 9.2. Những count kiểm tra được từ fixture

| Chỉ số | Giữ 120 | Giữ 0 |
|---|---:|---:|
| Event deliveries, không gồm control rows | 6 | 6 |
| Unique event IDs | 5 | 5 |
| Duplicate deliveries | 1 | 1 |
| Unique events được cộng vào báo cáo luồng | 4 | 3 |
| Unique events cần adjustment | 1 | 2 |
| Tổng amount của raw deliveries | 190 | 190 |
| Duplicate amount bị loại | 40 | 40 |
| Unique amount/backfill | 150 | 150 |
| Tổng report current cuối fixture | 140 | 120 |
| Tổng adjustment cuối fixture | 10 | 30 |

Sau marker cuối, mọi window của fixture đã qua horizon. Khi đó đối soát:

```text
190 − 40 = 150
140 + 10 = 150          # keep120
120 + 30 = 150          # keep0
```

Không áp phương trình `report + adjustments = unique total` ở mọi thời điểm trước marker cuối mà bỏ qua các window đang chờ phát. Trước khi W1 phát, 50 của E3 đã được chấp nhận nhưng chưa nằm trong current output.

Có thể bổ sung bucket “accepted nhưng chưa công bố” để theo dõi liên tục. Phân loại này phải tránh cộng hai lần một window đã phát nhưng vẫn còn retained state.

### 9.3. Phân biệt trạng thái nghiệp vụ và state runtime

Sau marker 10:05:10:

- Giữ 120: W0 đã công bố nhưng còn retained state; W1 đang chờ.
- Giữ 0: W0 đã công bố và hết khoảng giữ; W1 đang chờ.

Sau marker 10:07:10, aggregate W0 đã đủ điều kiện cleanup ở cả hai run. Sau marker 10:12:10, W1 cũng đã qua horizon. Đây là điều kiện logic của bài; việc giải phóng tài nguyên vật lý có thể diễn ra theo runner scheduling/backend.

Bảng current vẫn giữ row W0 sau khi aggregate state W0 được dọn. Nếu xóa row báo cáo theo window GC, tổng sẽ mất 90 hoặc 70 dù nghiệp vụ chỉ yêu cầu dừng nhận sửa.

Ledger dedup trong lab còn năm IDs; nó khác current report và khác aggregate state. Không dùng một metric “số state rows” không phân loại để suy độ trễ hay độ đầy đủ.

### 9.4. Các lỗi làm một test có vẻ đúng

| Quan sát | Lỗi có thể bị che |
|---|---|
| Backfill ra 150 | Streaming có thể vẫn cộng các panes thành 210 |
| Current ra 140 | Có thể không log được E5 hoặc mất lineage điều chỉnh |
| E2 không làm tăng tổng | Có thể chỉ vì đã bị loại do late, chưa thực sự dedup |
| Pane đầu 70 | Có thể bị gắn sai EARLY và hiểu sai trigger |
| Không còn pending test | Có thể do infinity kết thúc harness, không phải watermark production |
| Chỉ so total | Có thể E3 bị xếp sai cửa sổ nhưng tổng toàn cục vẫn bằng nhau |
| Đổi keep từ 120 sang 0 trong cùng state | Hai thí nghiệm không còn độc lập |

Vì vậy assertions nên kiểm tra từng window, identity bị loại và timing chứ không chỉ tổng cuối. Code reference và Beam có vai trò khác nhau; sự đồng ý của reference với phép tính tay không thay thế việc tự chạy Beam.

### 9.5. Từ lab tới tác vụ DataOps

Trong phạm vi module **DATA_ENGINEERING**, thiết kế cần nối luồng thu thập với kho dữ liệu/lakehouse, kiểm tra chất lượng, nguồn gốc dữ liệu và vận hành tác vụ chạy bù.

Một chuỗi công việc hợp lý cho chính fixture là:

```text
raw event/control journal bất biến
    → dedup và streaming aggregate
    → current report + publication history
    → audit late/duplicate/conflict
    → backfill unique theo input snapshot
    → đối soát từng window và total
    → cutover generation đã kiểm tra
```

Tác vụ điều phối cần xác định snapshot/offset đầu vào và policy version trước khi chạy lại. Các kiểm tra chất lượng ở tầng bảng, chẳng hạn triển khai bằng SQL/dbt, có thể kiểm tra unique key, không trộn generation và số chênh với backfill. Spark hoặc công cụ batch có thể xây backfill; điều này không làm native Spark streaming tự có trigger của Beam.

Nếu đối soát thất bại, giữ bằng chứng input/control và publication history để phân tích. Không sửa amount hoặc xóa E5 khỏi raw nhằm ép report bằng 150.

## 10. Bài tập tự làm

Dùng duy nhất fixture **cua-so-doanh-thu**, cùng ngày UTC, cùng markers và cùng đơn vị amount. Thực hiện trước khi đọc phần tự đối chiếu.

### Bài 1 — Grain và biên cửa sổ

Liệt kê các unique event IDs thuộc W0/W1 và tính backfill từng window. Giải thích vì sao E3 không thuộc W0 dù chỉ đúng ở ranh giới, và vì sao E5 không được chuyển sang W1 theo giờ nhận.

### Bài 2 — Điền cấu hình Beam

Viết các giá trị window, trigger, accumulation mode và allowed lateness để nhận bản đầu khi watermark qua end rồi cập nhật mỗi unique late element trong thời gian giữ hai phút.

Bản 70 thuộc timing nào? Có cần phát một EARLY pane để gọi báo cáo là tạm thời không?

### Bài 3 — Vẽ timeline giữ 120 giây

Sau từng marker và sau E4/E2/E5, ghi report current, aggregate W0 còn được sửa hay không, và adjustment IDs. Đếm logical emissions của toàn fixture theo cấu hình lab.

### Bài 4 — Chạy độc lập với giữ 0

Tính W0/W1, tổng current, IDs/số tiền adjustment và emissions. Giải thích vì sao E2 không trở thành adjustment mới dù W0 đã hết hạn.

### Bài 5 — Phát hiện sink sai

Một sink append các cumulative panes 70, 90 và 50 rồi dùng SUM để làm báo cáo. Tính con số nó đưa ra, con số đúng và phần dư.

Sau đó, sink nhận lại bản 70 sau bản 90. Nêu điều kiện version/idempotency cần có để tránh giảm W0. Không dùng “exactly once của engine” như câu trả lời duy nhất.

### Bài 6 — Accumulating khác discarding

Chỉ đổi accumulation mode thành discarding nhưng giữ tình huống E4 hợp lệ. Payload late pane của W0 sẽ là bao nhiêu theo mô hình hai panes của bài? Nếu sink vẫn replacement, W0 sai ra sao? Nêu hai protocol payload/sink có thể dùng và protocol đề yêu cầu.

### Bài 7 — Đọc bảng so sánh công cụ

Một báo cáo ghi: “Spark withWatermark hai phút, Flink allowedLateness hai phút và Beam allowed_lateness 120 đều cho đúng ba emissions từ CSV.” Chỉ ra những thông tin còn thiếu hoặc suy luận sai.

Làm thế nào trình bày con số 90/50/140 cho Spark mà không nhận nhầm nó là kết quả native đã đo?

### Bài 8 — Replay, backfill và chi phí

Thiết kế ngắn cách chạy bù đủ unique events rồi công bố tổng 150 an toàn từ current 140. Nêu khóa, generation/version và cách tránh áp E5 hai lần.

So giữ 0 với giữ 120: cái gì tăng/giảm theo fixture, cái gì chưa thể định lượng? Dùng phương trình raw/unique/report/adjustment để kiểm tra cả hai run.

## 11. Tự đối chiếu

### Đáp án 1

W0 có E1/E2/E4/E5:

```text
30 + 40 + 20 + 10 = 100
```

W1 chỉ E3, tổng 50. Unique backfill total 150.

Cửa sổ nửa mở loại timestamp đúng end; E3 timestamp 10:05:00 nên thuộc [10:05,10:10). E5 timestamp 10:04:50 thuộc W0; received_at 10:08 chỉ quyết định thứ tự nhận và là dữ kiện audit, không đổi event-time window.

### Đáp án 2

```python
beam.WindowInto(
    FixedWindows(300),
    trigger=AfterWatermark(late=AfterCount(1)),
    accumulation_mode=AccumulationMode.ACCUMULATING,
    allowed_lateness=120,
)
```

Cần dedup trước khi cấu hình này nhận input vào sum. Bản 70 là ON_TIME. Nó còn sửa được theo contract dù không có EARLY pane; “tạm thời” là cách dùng nghiệp vụ, không tự đổi timing enum.

Allowed lateness không tự chỉ định cách late data làm phát output. Accumulating cũng không khử trùng.

### Đáp án 3

| Điểm quan sát | Current W0/W1 | W0 còn nhận unique late event? | Adjustments |
|---|---|---|---|
| Sau marker 10:05:10 | 70 / chưa phát | Có | Không |
| Sau E4 | 90 / chưa phát | Có | Không |
| Sau E2 lặp | 90 / chưa phát | Có, nhưng E2 là duplicate | Không |
| Sau marker 10:07:10 | 90 / chưa phát | Không | Không |
| Sau E5 | 90 / chưa phát | Không | E5: 10 |
| Sau marker 10:12:10 | 90 / 50 | Không | E5: 10 |

Ba logical emissions là W0 70 ON_TIME, W0 90 LATE, W1 50 ON_TIME. Cleanup W0 không bắt buộc phát lặp 90. Current total cuối là 140; cộng audit adjustment 10 đối chiếu ra 150.

### Đáp án 4

Giữ 0 cho W0 = 70, W1 = 50, total 120. Adjustment E4 = 20 và E5 = 10, tổng 30. Có hai emissions: W0 70 và W1 50, đều ON_TIME theo trigger lab.

Dedup identity có lifecycle riêng với aggregate. E2 đã được thấy nên bị loại trước phân loại quá hạn; không được biến duplicate 40 thành khoản doanh thu cần điều chỉnh. Nếu ledger đã bị dọn cùng W0 và không nhận diện được E2, triển khai đó không đáp ứng contract fixture.

### Đáp án 5

Sink sai tính:

```text
70 + 90 + 50 = 210
```

Current đúng là 90 + 50 = 140. Phần dư 70 chính là phiên bản W0 cũ bị cộng lại.

Trong một generation, sink cần publication revision tăng có thứ tự theo window và stable retry identity. Bản 70 revision cũ đến sau bản 90 phải bị bỏ/cách ly, cùng revision/cùng payload là no-op, cùng revision/khác payload là conflict.

Không suy version bền vững qua replay từ pane index. Job mới nên xây generation riêng hoặc tham gia protocol version đã thiết kế rõ; sink và publisher phải giữ mapping retry/revision nhất quán.

### Đáp án 6

Late pane W0 mang 20 trong discarding, thay vì 90 trong accumulating. Replacement sink nhận 20 sẽ ghi W0 = 20, làm mất phần 70 đã tính trước.

Hai protocol có thể là:

- Cumulative payload 70 rồi 90, sink replacement có version/idempotency.
- Delta payload 70 rồi 20, sink cộng delta đúng một lần theo stable delta identity.

Đề yêu cầu protocol đầu. Delta cũng cần chống retry trùng; phép cộng giao hoán không có nghĩa một delta giao hai lần được phép tính hai lần.

### Đáp án 7

Nhận định đồng nhất ba tham số “hai phút” thiếu cơ chế tạo/lan truyền watermark và semantics output. Marker CSV là control tiến độ đã giao; Spark native không nhận trực tiếp marker đó qua withWatermark. Trigger micro-batch và output mode của Spark cũng không tự bằng AfterWatermark/late trigger.

Cần ghi SDK/runner/version, input timestamp assignment, dedup lifecycle, effective watermark tại aggregate, late admission, accumulation và sink semantics. Số emissions không suy từ total cuối.

Có thể ghi “Spark custom contract adapter/reference expected: W0 = 90, W1 = 50, total = 140” và chỉ báo actual sau khi có adapter, cấu hình và log chạy. Nếu đo native Spark bằng max-event-time watermark khác, trình bày thành thí nghiệm riêng và không khẳng định giữ nguyên contract.

### Đáp án 8

Khóa báo cáo gồm business key/window cùng policy/generation. Đọc raw snapshot, dedup năm IDs, aggregate event-time để xây generation backfill: W0 = 100, W1 = 50. Đối chiếu total 150 rồi công bố/cutover generation đã kiểm tra.

Nếu chọn sửa generation hiện có theo protocol, thay W0 từ 90 thành 100 với revision hợp lệ; chênh là 10. Không cộng thêm 100 và không áp E5 lần nữa vì full backfill đã chứa E5. Adjustment audit được đánh dấu đã đối soát/bao phủ theo snapshot và identity phù hợp, không xóa raw event.

So với giữ 0, giữ 120 kéo dài aggregate state W0, thêm một logical late emission, tăng report current 20 và giảm adjustment 20. Không đổi unique backfill 150 và không cho phép quên dedup E2. Chưa định lượng RAM, CPU, checkpoint size hoặc latency vật lý.

Các phương trình cuối fixture:

```text
raw deliveries: 30 + 40 + 50 + 20 + 40 + 10 = 190
unique:         190 − 40 = 150

keep120:        (90 + 50) + 10 = 150
keep0:          (70 + 50) + (20 + 10) = 150
```

Replay streaming giữ nguyên journal/markers/policy nhằm tái lập 140 hoặc 120. Backfill đầy đủ nhằm tái lập lịch sử unique 150; phải ghi rõ mục tiêu trước khi so các kết quả.
