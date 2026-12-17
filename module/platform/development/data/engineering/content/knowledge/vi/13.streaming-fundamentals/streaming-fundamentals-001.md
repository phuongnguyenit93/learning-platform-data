# Phân biệt event time, processing time và ingestion time

Một đơn xảy ra lúc 09:59:58, đến nền tảng lúc 10:00:02 và chỉ được một toán tử xử lý lúc 10:00:05. Nó thuộc phút nào trong báo cáo? Câu trả lời phụ thuộc chỉ số đang đo lúc nghiệp vụ xảy ra, lúc dữ liệu được nhận hay lúc hệ thống làm việc với nó.

Trong streaming, **event time**, **ingestion time** và **processing time** mô tả những mốc khác nhau. Chọn sai mốc có thể làm số liệu lệch kỳ, che backlog hoặc thay đổi kết quả khi replay. Trong Data Engineering, các quy tắc này cần được giữ qua thu thập, Spark, các mô hình SQL/dbt, kho dữ liệu hoặc lakehouse, kiểm tra chất lượng, lineage và vận hành DataOps. Xử lý nhanh không thay thế việc hiểu đúng thời gian của từng trường.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Định nghĩa ba loại thời gian theo một ranh giới quan sát cụ thể.
- Chọn mốc phù hợp với câu hỏi nghiệp vụ hoặc vận hành.
- Giải thích dữ liệu sai thứ tự, đến trễ và các thành phần độ trễ.
- Dự đoán kết quả khi nhóm cùng một tập sự kiện theo ba mốc khác nhau.
- Giữ ngữ nghĩa thời gian khi parse, chuyển múi giờ và replay.
- Thiết kế kiểm tra về đồng hồ, mốc thiếu, backlog và thời điểm công bố.

## 2. Ba khái niệm cốt lõi

| Loại | Câu hỏi | Ví dụ mốc |
|---|---|---|
| Event time | Sự việc được định nghĩa là xảy ra khi nào? | Thời điểm khách bấm đặt hàng theo hợp đồng sự kiện |
| Ingestion time | Dữ liệu đi qua ranh giới tiếp nhận nào vào lúc nào? | Thời điểm bộ tiếp nhận nền tảng ghi nhận thông điệp |
| Processing time | Đồng hồ của hệ xử lý chỉ lúc nào khi toán tử làm việc với dữ liệu? | Thời điểm toán tử tổng hợp quan sát bản ghi |

Cần ghi rõ **event nào**, **ingestion ở đâu** và **processing tại bước nào**. Một hệ thống có thể giữ nhiều mốc tiếp nhận và nhiều mốc xử lý. Không có một `ingested_at` duy nhất mang cùng nghĩa ở mọi nền tảng.

### 2.1. Event time là một lựa chọn ngữ nghĩa

Một đơn có thời điểm tạo, thanh toán, giao và hủy. Tất cả đều là các mốc nghiệp vụ, nhưng không thể dùng thay nhau trong mọi chỉ số.

“Doanh số theo ngày đặt” cần một mốc khác “giao dịch thanh toán theo ngày xác nhận”. Tên cột `timestamp` không đủ cho người dùng hiểu cần mốc nào.

Một timestamp do cơ sở dữ liệu cập nhật hoặc commit có thể là event time của một sự kiện CDC được định nghĩa tương ứng, nhưng không tự là thời điểm khách thực hiện hành động ban đầu. Cần hợp đồng nguồn xác nhận.

### 2.2. Ingestion time thuộc một ranh giới

Một thông điệp có thể được nhận tại thiết bị biên, gateway, broker, collector rồi nền tảng phân tích. Mỗi nơi có thể có một timestamp riêng.

Nếu dùng broker append time, đó là mốc broker theo semantics giao diện. Nếu producer tự gửi trường tên `ingested_at`, phải biết ai tạo và nó mô tả gì; tên không biến nó thành bằng chứng tiếp nhận của nền tảng.

Trong dự án, nên đặt tên hoặc mô tả rõ như `collector_received_at`, `broker_appended_at`, `platform_ingested_at`, thay vì gộp tất cả dưới một mốc mơ hồ.

### 2.3. Processing time không phải thời lượng xử lý

Processing time là một thời điểm theo đồng hồ hệ xử lý. **Processing duration** là khoảng thời gian giữa hai mốc được chọn.

Nếu `processed_at - ingested_at = 30 giây`, khoảng đó có thể gồm đợi hàng đợi, lịch vi lô, chuyển mạng nội bộ, parse và chờ toán tử. Không tự kết luận CPU đã tính toán đúng 30 giây.

Muốn đo thời gian một phép tính, cần mốc bắt đầu/kết thúc hoặc metric tác vụ với ranh giới riêng. Muốn đo đến người dùng, cần thêm mốc dữ liệu được công bố/đọc được.

## 3. Một đường đi có nhiều thời điểm

```mermaid
flowchart LR
    A[Nghiệp vụ xảy ra: event_at] --> B[Đệm hoặc gửi từ nguồn]
    B --> C[Tiếp nhận: ingested_at]
    C --> D[Chờ, phân phối, parse]
    D --> E[Toán tử xử lý: operator_observed_at]
    E --> F[Ghi, commit và công bố]
    F --> G[Người dùng đọc được kết quả]
```

Ba mốc đầu/cuối liên quan nhưng không đồng nhất. Một engine có thể xử lý trong vài giây trong khi nguồn đã giữ dữ liệu nhiều giờ trước khi gửi. Một pipeline có thể xử lý xong nhưng bảng phục vụ hoặc dashboard vẫn chưa làm mới.

### 3.1. Độ trễ theo các đoạn

Với mốc và đồng hồ đã xác định:

```text
Độ trễ tới ingestion = ingested_at - event_at
Độ trễ tới toán tử sau ingestion = operator_observed_at - ingested_at
Độ trễ tới toán tử từ sự kiện = operator_observed_at - event_at
```

Theo đại số, hiệu thứ ba bằng tổng hai hiệu đầu cho cùng bản ghi. Điều đó không tự chứng minh độ chính xác đồng hồ hoặc cách diễn giải event time.

Nếu cần độ trễ đầu cuối của sản phẩm, dùng điểm kết thúc thật như published_at hoặc mốc thay đổi được đọc qua giao diện phục vụ. Không dùng operator_observed_at thay cho published_at mà không nói rõ.

### 3.2. Không chỉ nhìn trung bình

Trung bình thấp có thể che một nhóm sự kiện bị kẹt lâu. Cần xem phân vị, tuổi dữ liệu chưa được xử lý, tiến độ nguồn và những nhóm có ảnh hưởng lớn.

Chỉ tính độ trễ trên những bản đã tới đích có thể bỏ các bản đang mất/kẹt hoàn toàn. Cần số đo backlog hoặc tập kỳ vọng phù hợp để không làm chỉ số trông tốt hơn bằng cách không quan sát phần chậm nhất.

## 4. Ví dụ xuyên suốt: cùng một sự kiện, ba cửa sổ

### 4.1. Dữ kiện

Tất cả mốc dưới đây dùng ngày **01/05/2026** theo **UTC**. Amount cùng đơn vị giả định, không tự gán loại tiền. Mỗi event ID duy nhất, không có bản gửi lại hoặc cập nhật trong fixture.

- `event_at`: thời điểm sự việc nghiệp vụ xảy ra.
- `ingested_at`: thời điểm collector nền tảng nhận được.
- `operator_observed_at`: processing time khi toán tử tổng hợp của bài quan sát bản ghi.

Giả sử đồng hồ đủ chính xác để các hiệu thời gian trong ví dụ có nghĩa và mọi sự kiện đều được chấp nhận; chưa áp chính sách bỏ dữ liệu trễ.

| Event | Event time | Ingestion time | Processing time tại toán tử | Amount |
|---|---|---|---|---:|
| E1 | 09:59:58 | 10:00:02 | 10:00:05 | 100 |
| E2 | 10:00:01 | 10:00:03 | 10:00:04 | 50 |
| E3 | 09:59:59 | 10:01:00 | 10:01:10 | 30 |
| E4 | 10:00:20 | 10:00:22 | 10:02:00 | 20 |

Thứ tự theo event time là E1, E3, E2, E4. Theo ingestion là E1, E2, E4, E3. Thứ tự toán tử quan sát là E2, E1, E3, E4. Không được sắp bảng đầu vào theo một loại rồi giả định các loại khác cùng thứ tự.

### 4.2. Cửa sổ một phút nửa mở

Mỗi cửa sổ gồm đầu và loại cuối: `[start, end)`. Sự kiện đúng 10:00:00 thuộc `[10:00,10:01)`, không thuộc phút trước.

| Cửa sổ UTC | Tổng theo event time | Tổng theo ingestion time | Tổng theo processing time |
|---|---:|---:|---:|
| [09:59, 10:00) | 130 | 0 | 0 |
| [10:00, 10:01) | 70 | 170 | 150 |
| [10:01, 10:02) | 0 | 30 | 30 |
| [10:02, 10:03) | 0 | 0 | 20 |
| Toàn tập | 200 | 200 | 200 |

Tổng toàn tập giống nhau vì cùng bốn sự kiện và chưa bỏ dòng. Phân bố theo phút khác vì câu hỏi khác. Một phép nhóm có thể đúng kỹ thuật nhưng sai sản phẩm nếu dùng ingestion để đặt tên là “giá trị phát sinh theo phút nghiệp vụ”.

### 4.3. Giải thích một vài dòng

E1 xảy ra trước 10:00 nhưng được nhận/xử lý sau đó. Nó góp 100 vào phút 09:59 theo event time và phút 10:00 theo hai mốc hệ thống.

E3 có event time 09:59:59 nhưng tới sau E4 dù E4 xảy ra 10:00:20. Nó là dữ liệu sai thứ tự tại ranh giới ingestion nếu xét theo event time.

E4 tới collector sau 2 giây nhưng đợi tới toán tử rất lâu. Ingestion nhanh không chứng minh toàn pipeline nhanh; cần tìm phần chờ hoặc xử lý phía sau.

## 5. Tính các đoạn độ trễ của fixture

| Event | Event → ingestion | Ingestion → toán tử | Event → toán tử |
|---|---:|---:|---:|
| E1 | 4 giây | 3 giây | 7 giây |
| E2 | 2 giây | 1 giây | 3 giây |
| E3 | 61 giây | 10 giây | 71 giây |
| E4 | 2 giây | 98 giây | 100 giây |

Trung bình theo đúng bốn bản ghi:

```text
Event → ingestion = (4 + 2 + 61 + 2) / 4 = 17,25 giây
Ingestion → toán tử = (3 + 1 + 10 + 98) / 4 = 28 giây
Event → toán tử = (7 + 3 + 71 + 100) / 4 = 45,25 giây
```

Đây là số học từ dữ kiện, không phải thời gian benchmark của một engine. Khoảng 98 giây của E4 chưa cho biết chính xác CPU, mạng nội bộ hay lịch chạy chiếm bao nhiêu; cần metric chi tiết thêm.

Đối với cùng bản ghi, các đoạn cộng đúng. Nhưng không lấy tổng các trung bình/phân vị từ những tập sự kiện khác nhau rồi suy một số độ trễ đầu cuối. Đặc biệt, P95 của tổng không mặc định bằng tổng P95 của từng đoạn.

## 6. Mã nhỏ để đối chiếu phép nhóm

Mã Python sau chỉ tính trên fixture, không mô phỏng watermark, scheduler hoặc benchmark streaming. Nó dùng datetime có offset và chuyển về UTC rõ ràng:

```python
from collections import defaultdict
from datetime import datetime, timezone


def instant(text):
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("timezone_required")
    return value.astimezone(timezone.utc)


raw_rows = [
    ("E1", "09:59:58", "10:00:02", "10:00:05", 100),
    ("E2", "10:00:01", "10:00:03", "10:00:04", 50),
    ("E3", "09:59:59", "10:01:00", "10:01:10", 30),
    ("E4", "10:00:20", "10:00:22", "10:02:00", 20),
]
rows = []
for event_id, event_clock, ingest_clock, process_clock, amount in raw_rows:
    rows.append({
        "event_id": event_id,
        "event_at": instant(f"2026-05-01T{event_clock}Z"),
        "ingested_at": instant(f"2026-05-01T{ingest_clock}Z"),
        "operator_observed_at": instant(f"2026-05-01T{process_clock}Z"),
        "amount": amount,
    })


def minute_totals(field):
    result = defaultdict(int)
    for row in rows:
        start = row[field].replace(second=0, microsecond=0)
        result[start] += row["amount"]
    return dict(sorted(result.items()))


for field in ("event_at", "ingested_at", "operator_observed_at"):
    grouped = minute_totals(field)
    assert sum(grouped.values()) == 200
    print(field, {k.isoformat(): v for k, v in grouped.items()})

for row in rows:
    to_ingest = (row["ingested_at"] - row["event_at"]).total_seconds()
    to_operator = (
        row["operator_observed_at"] - row["ingested_at"]
    ).total_seconds()
    total = (row["operator_observed_at"] - row["event_at"]).total_seconds()
    assert to_ingest + to_operator == total
    print(row["event_id"], to_ingest, to_operator, total)
```

Một phút không có sự kiện không xuất hiện trong dictionary. Bảng phần 4 hiển thị 0 cho những cửa sổ rỗng trong cùng tập đầy đủ được chọn; trong một hệ thống thật, không có dòng chưa tự chứng minh nguồn đã gửi đủ hay mốc đó thật sự bằng 0.

Mã là vật liệu để người học thực thi. Không có kết quả benchmark hoặc log chạy thực tế nào được giả định từ nó.

## 7. Chọn thời gian theo câu hỏi

| Câu hỏi | Mốc thường phù hợp để xem xét | Điều phải làm rõ |
|---|---|---|
| Hoạt động nghiệp vụ theo ngày/phút xảy ra | Event time được chủ sở hữu xác nhận | Loại sự kiện, múi giờ và dữ liệu trễ |
| Collector nhận bao nhiêu dữ liệu mỗi phút | Ingestion tại collector | Grain lần nhận hay sự kiện duy nhất |
| Một toán tử đang tiêu thụ tải theo nhịp nào | Processing time của toán tử đó | Điểm quan sát và số liệu backlog |
| Nguồn tới nền tảng chậm ở đâu | Hiệu event/commit tới ingestion phù hợp | Đồng hồ và nghĩa timestamp nguồn |
| Sau ingestion có bị nghẽn không | Ingestion tới các mốc xử lý/công bố | Lịch vi lô, hàng chờ, commit và phục vụ |
| Người dùng thấy dữ liệu sau bao lâu | Mốc nguồn được chọn tới mốc đọc được đầu ra | Toàn đường đi, không chỉ một task |

Không phải mọi chỉ số nghiệp vụ đều bắt buộc dùng event time. Một chỉ số “đã tiếp nhận hồ sơ trong ngày” có thể chủ đích dùng ingestion. Điều cần là tên, nghĩa và thời gian được thống nhất, không tự thay mốc chỉ vì dễ truy vấn hơn.

Không gọi processing time “sai” nói chung. Nó hữu ích cho câu hỏi vận hành và những sản phẩm chủ đích theo thời điểm xử lý; giới hạn cần hiểu là dữ liệu nguồn tới muộn sẽ được nhóm theo lúc hệ thống xử lý.

## 8. Sai thứ tự và đến trễ

### 8.1. Out-of-order là quan hệ giữa các sự kiện

Tại ingestion, E3 có event time cũ hơn E4 nhưng đến sau. Có thể do nguồn đệm, mạng, partition, ứng dụng offline hoặc cơ chế giao nhận. Không suy mọi sự kiện phải tới đúng thứ tự đồng hồ nghiệp vụ.

Một thứ tự per-partition có thể chỉ phản ánh thứ tự ghi vào partition, không sắp lại event time từ mọi producer. Tăng số worker cũng không tự tạo một thứ tự event time toàn cục.

### 8.2. Late phụ thuộc chính sách và tiến độ

Một sự kiện có thể được gọi là trễ so với deadline phục vụ, cửa sổ đã chốt hoặc watermark của một phép toán. Cần nói rõ trễ so với điều gì, không chỉ “timestamp cũ”.

Ví dụ độc lập trong cùng fixture: báo cáo phút 09:59 được công bố lần đầu lúc 10:00:30 theo dữ liệu đã nhận. Lúc đó E1 đã tới, E3 chưa tới. Nếu đây là chính sách công bố tạm của bài:

```text
Lần đầu phút 09:59: 100
Sau nhận E3 và chấp nhận điều chỉnh: 130
```

Không đủ để gán E3 sang phút 10:01 chỉ vì nó đến lúc đó, nếu chỉ số vẫn được định nghĩa theo event time. Cần chính sách điều chỉnh, phát hành phiên bản hoặc xử lý ngoài kỳ phù hợp.

### 8.3. Chờ lâu hơn có đánh đổi

Đợi thêm có thể nhận được nhiều dữ liệu trễ nhưng tăng độ trễ công bố và lượng trạng thái phải giữ. Không có khoảng chờ chung phù hợp mọi nguồn.

Cần dữ liệu phân bố trễ, tác động khi thiếu/sửa và mục tiêu phục vụ. Một phần trễ rất dài có thể cần đường xử lý riêng, không làm mọi người dùng chờ vô hạn.

## 9. Liên hệ với cửa sổ và watermark

Cửa sổ event time nhóm theo thời điểm nghiệp vụ. Vì luồng không có điểm kết thúc tự nhiên, hệ thống cần điều kiện phát kết quả, cập nhật, chốt hoặc giải phóng trạng thái.

Watermark trong một số engine biểu diễn tiến độ event time để hỗ trợ những quyết định đó. Cách tính, nhiều đầu vào, nguồn im lặng và hành vi dữ liệu sau ngưỡng phụ thuộc công cụ/phép toán.

Không coi một cấu hình “trễ 5 phút” là bảo đảm cứ đợi đúng 5 phút đồng hồ thực thì mọi cửa sổ đã đủ. Tiến độ có thể phụ thuộc sự kiện quan sát hoặc cơ chế nguồn/idle cụ thể.

### 9.1. Timestamp xấu có thể ảnh hưởng tiến độ

Một sự kiện mang thời gian rất xa tương lai có thể làm tiến độ event time bị diễn giải sai trong một số thiết kế nếu không có kiểm tra phù hợp. Cần xác thực miền thời gian theo hợp đồng trước các phép toán chịu ảnh hưởng.

Không mặc định mọi timestamp tương lai đều lỗi: một sự kiện hẹn lịch hoặc ngày hiệu lực tương lai có nghĩa khác một timestamp “đã xảy ra”. Hãy kiểm tra đúng semantics trường thay vì đặt một bộ lọc chung lên mọi cột thời gian.

### 9.2. Watermark không sửa mất dữ liệu nguồn

Nếu một sự kiện chưa từng được nguồn phát hoặc bị mất trước ingestion, watermark không tạo lại nó. Độ đầy đủ cần đối soát, tiến độ nguồn hoặc bằng chứng phù hợp khác.

Một kết quả đã chốt theo chính sách kỹ thuật có thể vẫn cần điều chỉnh khi nhận dữ liệu quan trọng về sau. Người dùng phải biết điều kiện công bố và giới hạn, không suy chốt là chân lý không bao giờ đổi.

## 10. Đồng hồ, múi giờ và độ chính xác

### 10.1. Timestamp cần xác định một instant khi đó là mục tiêu

Chuỗi `2026-05-01 10:00:00` chưa đủ biết đó là UTC hay giờ địa phương nếu không có hợp đồng. Dùng offset hoặc tên múi giờ/quy tắc parse được xác nhận để diễn giải.

Một instant có thể mang ngày UTC khác ngày nghiệp vụ. Ví dụ `2026-04-30T17:00:00Z` là `2026-05-01T00:00:00+07:00`. Phân vùng theo UTC và báo cáo theo ngày địa phương cần ranh giới phù hợp, không thay ý nghĩa thời gian cho tiện.

### 10.2. Ba đồng hồ có thể lệch

Event time có thể do thiết bị/ứng dụng nguồn tạo, ingestion do collector, processing do worker. Hiệu giữa chúng gồm cả sai số đồng hồ hoặc parse, không chỉ độ trễ thật.

Một chênh âm cần điều tra: sai múi giờ, đơn vị epoch, đồng hồ nguồn, trường bị gán nhầm hoặc semantics thời điểm chưa thống nhất. Không lấy trị tuyệt đối hoặc kẹp về 0 rồi coi chỉ số đã đúng.

Đo thời lượng nội bộ của một tiến trình có thể dùng đồng hồ đơn điệu theo môi trường. Không trực tiếp trừ một số đo monotonic với timestamp UTC của nguồn; chúng không cùng mốc tham chiếu.

### 10.3. Đơn vị và phần giây

Epoch cần đơn vị giây/mili giây/micro giây và mốc rõ. Độ dài chuỗi chỉ là dấu hiệu khảo sát, không bảo đảm đơn vị.

Chuyển kiểu giảm độ chính xác có thể làm nhiều sự kiện thành cùng timestamp. Không dùng thời gian đó làm khóa duy nhất hoặc tie-break phiên bản nếu nguồn không bảo đảm. Giữ định danh sự kiện và thứ tự nguồn riêng khi cần.

### 10.4. Những trường thời gian thiếu

Không tự thay event time thiếu bằng giờ hiện tại mà vẫn đặt tên như thời điểm nghiệp vụ đã biết. Có thể cách ly, gắn trạng thái thiếu, dùng fallback được công bố hoặc chặn phạm vi theo chính sách.

Nếu fallback được phép, giữ cờ nguồn thời gian và quy tắc áp dụng. Người dùng phải biết nhóm nào là event time thật và nhóm nào là một đại diện khác.

## 11. Replay và khả năng tái hiện

### 11.1. Event time có thể ổn định qua replay

Nếu giữ cùng payload và mốc event gốc, nhóm theo event time trên cùng tập đủ dữ liệu có thể tạo lại các cửa sổ 130 và 70 của fixture, dù replay chạy ngày hôm sau.

Điều đó cần cùng logic, múi giờ, phạm vi, chống trùng và quy tắc chấp nhận dữ liệu. Chỉ giữ event time không bảo đảm kết quả luôn giống nếu watermark/state, dữ liệu tham chiếu hoặc phiên bản logic đã khác.

### 11.2. Processing time của replay là thời gian xử lý mới

Một event được xử lý hôm sau có processing time mới. Nếu nhóm theo processing time thực của replay, các cửa sổ sẽ chuyển theo lúc replay; không tự tái hiện báo cáo cũ.

Có thể giữ `original_operator_observed_at` để đối chiếu lịch sử, nhưng nó là metadata của lần chạy trước, không phải processing time hiện tại của lần replay.

### 11.3. Ingestion time cần nói là lần nào

Nếu replay đọc raw đã lưu, có thể giữ mốc collector nhận ban đầu và thêm `replayed_at` hoặc `reingested_at` cho ranh giới mới. Nếu ghi đè ingested_at thành giờ replay, không còn cùng nghĩa để đo độ trễ nhận ban đầu.

Một hệ có thể chủ đích dùng thời điểm tiếp nhận mới, nhưng phải đặt tên/tài liệu rõ. Không giả định ingestion time bất biến ở mọi hệ chỉ vì event time gốc được giữ.

### 11.4. Giao lại khác sự kiện mới

Bản gửi lại có event ID cũ và event time gốc không được tự trở thành hoạt động nghiệp vụ mới vì ingested_at mới hơn. Khử trùng phải có grain/định danh phù hợp; ba loại thời gian không tự thay event ID.

Nếu cần phân tích số lần tiếp nhận hoặc retry, có thể giữ raw grain lần nhận cùng metric riêng. Không trộn count đó với số sự kiện duy nhất.

## 12. Thiết kế schema và hợp đồng thời gian

| Trường minh họa | Nghĩa cần mô tả |
|---|---|
| `event_at` | Loại sự kiện, nguồn tạo thời gian, định dạng/múi giờ và độ chính xác |
| `source_committed_at` | Mốc nguồn xác nhận ghi nếu giao diện cung cấp đúng nghĩa |
| `collector_received_at` | Ranh giới collector cụ thể, mốc được gán khi nào |
| `operator_observed_at` | Toán tử/lần chạy quan sát, không lẫn với kết thúc toàn pipeline |
| `published_at` | Khi phiên bản đầu ra được công bố theo giao thức |
| `business_date` | Quy tắc lịch và múi giờ dẫn xuất từ mốc nào |
| `time_quality_status` | Thiếu, parse lỗi, fallback hoặc vấn đề miền theo chính sách |

Không nhất thiết lưu mọi mốc ở mọi bảng. Có thể giữ ở metadata/lần chạy hoặc lớp raw phù hợp. Mục tiêu là đủ cho câu hỏi và khả năng truy vết, không thêm cột mà không ai biết nghĩa.

Quyền và retention áp dụng cho mốc thời gian nếu chúng kết hợp với định danh/sự kiện có ý nghĩa nhạy cảm. Không cần đưa payload đầy đủ vào log để có thể đo latency.

## 13. Vận hành với Spark, dbt và DataOps

Trong Spark hoặc engine streaming khác, xác định timestamp field, kiểu, múi giờ phiên, semantics cửa sổ và cấu hình chấp nhận trễ. Processing time có thể được engine dùng ở một toán tử cụ thể; không tự lấy một cột `now()` do mô hình downstream tạo rồi gọi đó là thời điểm nguồn được xử lý lần đầu.

Các mô hình dbt trên bảng đã công bố cần dùng đúng cột ngày/thời gian theo định nghĩa chỉ số. Cast timestamp thành date có thể phụ thuộc phiên/múi giờ tùy engine; phải kiểm chứng, đặc biệt khi model chạy ở môi trường khác hoặc nạp bù.

Bộ điều phối nên truyền ngày, ranh giới hoặc mốc chốt cố định khi cần tái hiện. Một job chạy lại hôm nay không nên tự chuyển báo cáo hôm qua thành phạm vi của ngày chạy chỉ vì dùng thời gian hiện tại.

DataOps phiên bản hóa schema, quy tắc parse, múi giờ, watermark, cổng chất lượng và metric. Lineage cần nối đầu ra với trường thời gian nguồn và logic dẫn xuất để khi ngày báo cáo lệch, nhóm tìm được ranh giới đã đổi nghĩa.

Theo dõi các đoạn latency cùng backlog giúp khoanh vùng: E3 gợi ý chậm trước ingestion, E4 gợi ý chậm sau collector tới toán tử trong fixture. Chưa đủ để kết luận nguyên nhân cụ thể nếu không có số đo bước trung gian.

## 14. Kiểm tra cần thiết

| Trường hợp | Điều cần chứng minh |
|---|---|
| Đúng ranh giới phút/ngày | Chỉ thuộc một cửa sổ theo quy tắc nửa mở |
| UTC khác ngày địa phương | Ngày nghiệp vụ được tính đúng |
| Dữ liệu sai thứ tự | Event-time grouping không biến thành grouping theo arrival ngoài chủ đích |
| Timestamp thiếu/không hợp lệ | Có lý do và hành vi rõ, không thay âm thầm bằng now |
| Epoch khác đơn vị | Phát hiện/chuyển đúng theo hợp đồng |
| Đồng hồ lệch | Latency âm hoặc tương lai được điều tra, không che bằng trị tuyệt đối |
| Backlog | Ingestion còn nhanh nhưng thời gian tới toán tử/công bố tăng được nhận biết |
| Replay | Giữ mốc gốc cần thiết, tách processing/ingestion mới |
| Bản giao lại | Không tạo hoạt động nghiệp vụ mới chỉ vì timestamp tiếp nhận mới |
| Dữ liệu trễ sau chốt | Áp đúng cập nhật, cách ly hoặc điều chỉnh đã thống nhất |

So giá trị theo event ID và cửa sổ, không chỉ tổng toàn tập. Tổng 200 của ba cách nhóm không chứng minh mọi dòng đã vào đúng phút nghiệp vụ.

Một kiểm tra cột có kiểu timestamp không tự chứng minh event time đúng nghĩa hoặc đồng hồ đáng tin. Cần hợp đồng và các trường hợp có khả năng phân biệt lỗi.

## 15. Bài tập thực hành

### 15.1. Đề bài

Dùng đúng E1–E4 và giả định đồng hồ ở phần 4.

1. Liệt kê thứ tự sự kiện theo ba mốc.
2. Tính tổng amount từng phút theo event, ingestion và processing time.
3. Tính ba đoạn latency cho E3/E4; chỉ ra nơi cần điều tra trước và sau collector.
4. Báo cáo phút 09:59 công bố tạm lúc 10:00:30 theo những event đã nhận. Giá trị đầu và giá trị sau chấp nhận E3 là bao nhiêu?
5. Replay ngày 02/05, giữ event time gốc nhưng dùng processing time mới. Những phép nhóm nào có thể giữ cùng cửa sổ cũ và cần điều kiện gì?
6. Một nguồn gửi `2026-05-01 10:00:00` không offset và không hợp đồng múi giờ. Có thể tự coi UTC để tính latency không?
7. Vì sao operator_observed_at trừ ingested_at không tự là thời gian CPU xử lý?
8. Nêu ít nhất bốn kiểm tra schema/metric phù hợp khi đưa ví dụ vào một pipeline thật.

### 15.2. Phần tự đối chiếu

**Câu 1:** Event: E1/E3/E2/E4. Ingestion: E1/E2/E4/E3. Processing tại toán tử: E2/E1/E3/E4. Không suy một thứ tự đại diện mọi tầng.

**Câu 2:** Event minute 09:59 là 130, 10:00 là 70. Ingestion 10:00 là 170, 10:01 là 30. Processing 10:00 là 150, 10:01 là 30, 10:02 là 20. Tổng mỗi cách 200 trong cùng tập đủ bốn event.

**Câu 3:** E3 có 61 giây tới collector, 10 giây từ collector tới toán tử, tổng 71. E4 là 2, 98 và 100 giây. Cần điều tra trước collector cho E3, sau collector tới toán tử cho E4, nhưng chưa biết nguyên nhân chính xác chỉ từ ba mốc.

**Câu 4:** E1 đã tới nên đầu là 100; sau E3 được chấp nhận, event-time total của phút đó là 130. Không chuyển 30 của E3 sang phút nhận nếu chỉ số vẫn theo lúc nghiệp vụ xảy ra.

**Câu 5:** Event-time grouping có thể giữ cửa sổ cũ nếu cùng tập chấp nhận, logic, múi giờ, chống trùng, dữ liệu tham chiếu và quy tắc liên quan. Processing-time grouping thật sẽ theo lần xử lý mới. Ingestion grouping có giữ cũ hay không tùy đang dùng ingestion ban đầu đã lưu hay ingestion tại ranh giới replay mới; cần tên/nghĩa rõ.

**Câu 6:** Chưa đủ thông tin. Cần xác nhận múi giờ/độ lệch và nghĩa trường từ nguồn. Múi giờ mặc định của máy không tự là bằng chứng UTC.

**Câu 7:** Khoảng đó có thể gồm hàng chờ, lịch vi lô, mạng, parse và chờ toán tử, cộng sai số đồng hồ nếu có. Đo CPU hoặc runtime cần metric/mốc khác có ranh giới phù hợp.

**Câu 8:** Kiểu/offset/đơn vị thời gian, ranh giới cửa sổ, timestamp thiếu/tương lai, latency âm, replay giữ mốc gốc, dedup, metric backlog và mốc công bố. Chọn những kiểm tra gắn với hợp đồng và hậu quả lỗi của sản phẩm.

## 16. Câu hỏi tự kiểm tra

- Event time của một đơn nên là lúc tạo, commit, thanh toán hay giao trong chỉ số đang dùng?
- Ingestion time của broker và collector có thể khác nhau hợp lệ thế nào?
- Vì sao một phần tử có timestamp mới nhất không chứng minh mọi dữ liệu cũ hơn đã đủ?
- Một watermark đã tiến có tự chứng minh nguồn không còn sự kiện cũ nào không?
- Khi replay, những trường nào phải được giữ và những mốc mới nào nên ghi riêng?
- Phân vị từng đoạn độ trễ có thể được cộng để suy phân vị đầu cuối không, và vì sao?

Phân biệt ba loại thời gian giúp dữ liệu được nhóm đúng nghĩa và sự cố được khoanh đúng ranh giới. Khi mỗi mốc có nguồn tạo, kiểu, múi giờ và chính sách replay rõ ràng, Data Engineer có thể cân đối độ mới với dữ liệu trễ, giải thích kết quả theo kỳ và đo mức phục vụ từ nguồn tới người dùng.