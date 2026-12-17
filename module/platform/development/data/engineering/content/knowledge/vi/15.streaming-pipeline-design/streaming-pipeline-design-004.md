# Join luồng với bảng tham chiếu và join giữa các luồng

Một bản ghi quét kiện chỉ có mã hub chưa đủ cho báo cáo theo vùng vận hành. Một bản ghi kiện vào hub cũng chưa cho biết kiện mất bao lâu để rời đi. Streaming join bổ sung các quan hệ đó trong khi dữ liệu tiếp tục đến.

Khó khăn nằm ở chỗ hai phía có thể chưa đầy đủ, đến khác thứ tự và thay đổi theo thời gian. Một phép join chạy được vẫn có thể gắn sai phiên bản danh mục, nhân số dòng hoặc giữ state không giới hạn. Vì vậy, phải xác định **ghép theo khóa nào, theo thời gian nào, với bao nhiêu kết quả và khi nào được coi là đủ** trước khi chọn API.

Sau bài học, bạn có thể:

- Chọn giữa snapshot join, lookup giá trị hiện tại và temporal join theo thời gian sự kiện.
- Thiết kế khóa, tính duy nhất và khoảng hiệu lực của bảng tham chiếu.
- Viết điều kiện join hai luồng có giới hạn thời gian và dự đoán số cặp đầu ra.
- Giải thích tác động của watermark, dữ liệu muộn và nguồn nhàn rỗi đến state và outer join.
- Thiết kế đích, lineage và quy trình tính lại khi đầu vào hoặc bảng tham chiếu được sửa.

## 1. Hai câu hỏi khác nhau: làm giàu và liên hệ sự kiện

Xét hai nhu cầu của hệ thống kho vận:

1. Gắn vùng vận hành của hub vào mỗi bản ghi kiện vào hub.
2. Ghép sự kiện vào hub với các sự kiện rời hub liên quan để đo thời gian lưu.

Ở nhu cầu thứ nhất, một phía đóng vai trò bảng tham chiếu. Ta thường muốn mỗi sự kiện nhận tối đa một giá trị phù hợp. Ở nhu cầu thứ hai, cả hai phía là chuỗi sự kiện; một bản ghi có thể ghép với không, một hoặc nhiều bản ghi bên kia.

| Loại join | Câu hỏi điển hình | Quyết định thời gian quan trọng |
| --- | --- | --- |
| Luồng với snapshot tham chiếu | “Theo danh mục đã chốt, hub này thuộc vùng nào?” | Snapshot nào được dùng? |
| Luồng với lookup hiện tại | “Lúc xử lý, nguồn tra cứu đang trả vùng nào?” | Độ mới, cache và thời điểm quan sát |
| Luồng với bảng tham chiếu có phiên bản | “Khi sự kiện xảy ra, hub thuộc vùng nào?” | Khoảng hiệu lực và tiến độ dữ liệu tham chiếu |
| Join hai luồng sự kiện | “Những lần vào/rời nào liên quan trong khoảng cho phép?” | Quan hệ thời gian, độ muộn và điều kiện kết thúc chờ |

Một bảng được cập nhật liên tục không tự quyết định kiểu join. Cùng một bảng có thể được dùng dưới dạng snapshot bất biến, cache mới nhất hoặc lịch sử có phiên bản. Những cách dùng đó có ý nghĩa khác nhau.

### 1.1 Hợp đồng tối thiểu cho một phép join

Trước khi triển khai, ghi rõ:

```text
Grain bên trái và bên phải:
Khóa join, gồm phạm vi tenant và hệ thống nguồn:
Thời gian được dùng và múi giờ:
Quan hệ mong muốn: 1:1, n:1 hay n:m:
Phiên bản tham chiếu hoặc quy tắc hiệu lực:
Khoảng thời gian ghép giữa sự kiện:
Chính sách bản sao và xung đột định danh:
Cách xử lý thiếu khóa, thiếu tham chiếu, dữ liệu muộn:
Khi nào phát kết quả chưa ghép và có sửa lại hay không:
Khóa đầu ra, cách ghi đích và nguồn phục hồi:
```

Ví dụ, nếu grain là “một lần xử lý kiện tại một hub”, chỉ dùng `parcel_id` có thể ghép nhầm hai lần kiện quay lại cùng hub. Cần một định danh lượt, chẳng hạn `journey_id`, với ý nghĩa duy nhất được nguồn bảo đảm.

## 2. Dữ liệu xuyên suốt của bài

Đây là tình huống học tập độc lập. Mọi thời điểm trong các bảng sau thuộc ngày **2026-11-12, UTC**. Cột thời gian rút gọn chỉ hiển thị giờ và phút.

Nguồn có:

- Luồng A: quan sát kiện vào một lượt xử lý tại hub.
- Luồng D: quan sát kiện rời cùng lượt xử lý.
- Bảng lịch sử hub: vùng vận hành có hiệu lực theo thời gian.

Trong phạm vi ví dụ, `tenant_id=T01`, `hub_id=H01`. Khóa liên hệ sự kiện là `tenant_id + journey_id + hub_id`. Mỗi `event_id` nhận diện một sự kiện ổn định.

### 2.1 Bảng tham chiếu có lịch sử

| Hub | Ref version | Region | valid_from | valid_to |
| --- | --- | --- | --- | --- |
| H01 | H01-v1 | NORTH | 00:00 | 10:10 |
| H01 | H01-v2 | CENTRAL | 10:10 | Không có điểm kết thúc |
| H02 | H02-v1 | SOUTH | 00:00 | Không có điểm kết thúc |

Các khoảng hiệu lực là **đóng bên trái, mở bên phải**:

```text
valid_from <= event_time < valid_to
```

Nếu `valid_to` chưa có, bản ghi tiếp tục có hiệu lực sau `valid_from`. H01 ở đúng 10:10 thuộc CENTRAL. Quy ước này tránh việc hai phiên bản cùng nhận thời điểm biên.

### 2.2 Luồng vào hub

| Event | Journey | Event time | Nhận tại pipeline |
| --- | --- | --- | --- |
| A1 | J1 | 10:02 | 10:03 |
| A2 | J2 | 10:09 | 10:10 |
| A3 | J3 | 10:16 | 10:17 |

### 2.3 Luồng rời hub

| Event | Journey | Event time | Nhận tại pipeline | Ghi chú |
| --- | --- | --- | --- | --- |
| D1 | J1 | 10:07 | 10:08 | Sự kiện hợp lệ |
| D2 | J1 | 10:11 | 10:12 | Sự kiện khác D1 |
| D3 | J2 | 10:35 | 10:36 | Ngoài khoảng ghép sẽ chọn |
| D4 | J3 | 10:18 | 10:40 | Đến chậm theo đồng hồ nhận |

D1 và D2 là hai sự kiện có định danh khác nhau. Không được coi chúng là bản sao chỉ vì cùng journey. Nếu D1 được giao lại với cùng nội dung, đó mới là một bản sao của D1.

Bảng dữ liệu này chưa mô tả watermark thực tế hoặc quyết định nhận/bỏ dữ liệu muộn của engine. Khi tính quan hệ logic ban đầu, giả sử mọi sự kiện đều được giữ và xét đầy đủ. Sau đó bài mới xét những giới hạn của xử lý trực tuyến.

## 3. Join với snapshot tham chiếu

Snapshot join dùng một tập tham chiếu đã xác định cho nhiều sự kiện. Nó phù hợp khi muốn kết quả theo một phiên bản danh mục đã chốt hoặc danh mục thay đổi hiếm và được phát hành có kiểm soát.

Giả sử snapshot `hub-current-10h20` chứa H01=CENTRAL. Nếu dùng snapshot hiện hành này để làm giàu A1, A2 và A3, cả ba nhận CENTRAL. Đó là kết quả đúng với hợp đồng “theo danh mục 10:20”, nhưng không trả lời vùng có hiệu lực lúc từng sự kiện xảy ra.

### 3.1 Chốt phiên bản để có thể tái hiện

Nên lưu:

- Định danh snapshot hoặc commit của bảng.
- Thời điểm/cutoff và quy tắc chọn dữ liệu.
- Schema, khóa duy nhất và kiểm tra tính đầy đủ.
- Phiên bản query sử dụng snapshot đó.

Một đường dẫn mutable có tên `current` không phải định danh snapshot bất biến. Một object DataFrame cũng không tự là bằng chứng dữ liệu đã được đóng băng: cách đọc lại, cache và nguồn bên dưới có thể khác nhau. Nếu cần tái hiện, chọn artifact hoặc phiên bản lưu trữ có ý nghĩa bất biến rõ ràng.

Trong Spark, join luồng với DataFrame tĩnh có các dạng được hỗ trợ như inner và left outer; bản thân phép join này không duy trì state theo sự kiện như join hai luồng. Kiểm tra hỗ trợ của đúng phiên bản đang dùng. Xem [Spark: stream-static joins](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

“Không duy trì state join theo sự kiện” không có nghĩa danh mục không tốn tài nguyên. Nó vẫn có chi phí đọc, truyền, broadcast hoặc shuffle tùy kế hoạch.

### 3.2 Tính duy nhất của bảng tham chiếu

Nếu snapshot có hai hàng cho H01, một sự kiện A1 có thể tạo hai dòng. Broadcast làm bảng nhỏ đến gần executor hơn, nhưng không làm khóa trở nên duy nhất.

Kiểm tra hợp đồng n:1 trước khi join. SQL minh họa trên một snapshot hữu hạn:

```sql
SELECT tenant_id, hub_id, COUNT(*) AS row_count
FROM hub_snapshot
GROUP BY tenant_id, hub_id
HAVING COUNT(*) > 1;
```

Nếu bảng tham chiếu không phân biệt tenant còn luồng có phân biệt tenant, cần biết hub_id có duy nhất toàn hệ thống hay không. Bỏ tenant khỏi điều kiện để code ngắn hơn có thể gắn dữ liệu của đơn vị khác.

### 3.3 Thiếu tham chiếu

Với một hub chưa có trong danh mục:

- Inner join có thể làm sự kiện biến mất khỏi đầu ra.
- Left join giữ sự kiện và cho biết phần làm giàu chưa có.
- Một quy trình chờ/bổ sung có thể làm giàu sau khi danh mục được cập nhật.

Không tự đổi vùng thiếu thành NORTH hoặc một vùng thật. Có thể dùng trạng thái `REFERENCE_MISSING` và theo dõi tỷ lệ này theo hub, nguồn và thời gian.

Nếu dùng snapshot cố định, “chờ danh mục cập nhật” chưa làm thay đổi snapshot đó. Cần một lần chạy hoặc phiên bản đầu ra mới theo hợp đồng.

## 4. Lookup giá trị hiện có lúc xử lý

Lookup join tra bảng hoặc dịch vụ bên ngoài khi sự kiện được xử lý. Nó có thể phù hợp với việc định tuyến hiện tại, thông tin liên hệ đang dùng hoặc các thuộc tính mà người dùng muốn thấy theo thời điểm xử lý.

Ví dụ, A1 có event time 10:02 nhưng được replay lúc 11:00. Nếu lookup lúc 11:00 trả H01=CENTRAL, A1 sẽ nhận CENTRAL. Không thể suy NORTH chỉ từ việc A1 chứa timestamp 10:02; nguồn lookup phải hỗ trợ truy vấn lịch sử nếu muốn kết quả đó.

### 4.1 Cache thay đổi mức độ mới của kết quả

Cache giúp giảm tải nhưng tạo thêm một ranh giới thời gian:

```text
thay đổi ở nguồn tham chiếu
→ bản sao phục vụ lookup
→ cache của pipeline
→ kết quả đã ghi
```

Mỗi đoạn có thể chậm. TTL cache năm phút không có nghĩa mọi cập nhật xuất hiện chính xác sau năm phút. Cần xét thời điểm nạp, cơ chế hết hạn, refresh, replication và lỗi.

Negative cache cũng cần chú ý. Một hub chưa tồn tại được cache là “không tìm thấy”; hub được tạo ngay sau đó nhưng pipeline tiếp tục trả thiếu cho đến khi cache được xử lý theo chính sách.

Nên lưu `reference_version`, `lookup_observed_at` hoặc metadata tương đương nếu nguồn cung cấp, cùng trạng thái kết quả. Không hứa “giá trị mới nhất tuyệt đối” khi chỉ quan sát một replica có độ trễ.

### 4.2 Tải lookup và mức song song

Giả sử:

- 20000 sự kiện/s cần làm giàu.
- Cache hit ổn định 95%.
- Mỗi cache miss tạo một request.
- Độ trễ trung bình của request là 40 ms.

Ước tính:

```text
request_rate = 20000 × (1 - 0,95) = 1000 request/s
requests_in_flight trung bình ≈ 1000 × 0,040 = 40
```

Đây là mô hình ổn định, chưa tính burst, timeout và retry. Khi cold start, hit rate có thể gần 0, khiến tải tiến tới 20000 request/s. Cần giới hạn đồng thời, timeout, retry có backoff, đo phần đuôi độ trễ và bảo vệ nguồn tham chiếu.

Async lookup tăng khả năng sử dụng tài nguyên trong lúc chờ I/O. Nó không tự đổi một lookup hiện tại thành phép tra theo lịch sử, cũng không tự tạo tính nhất quán giữa hai lần retry.

### 4.3 Bản cập nhật tham chiếu có sửa kết quả cũ không?

Không mặc định. Một dòng đã được làm giàu rồi ghi append có thể giữ giá trị cũ mãi. Nếu muốn thay đổi tham chiếu cập nhật cả kết quả đã có, cần một thiết kế hỗ trợ tái tính, changelog hoặc backfill.

Hãy nêu rõ một trong các lời hứa:

- “Lưu giá trị quan sát tại lần xử lý.”
- “Luôn trình bày theo danh mục hiện hành.”
- “Lưu giá trị có hiệu lực lúc sự kiện.”

Ba lời hứa dẫn đến các phép join và mô hình lưu khác nhau.

## 5. Temporal join: tra phiên bản có hiệu lực tại thời điểm sự kiện

Với bài toán báo cáo lịch sử theo vùng, chọn phiên bản H01 theo event time:

| Sự kiện | Event time | Ref version | Region |
| --- | --- | --- | --- |
| A1 | 10:02 | H01-v1 | NORTH |
| A2 | 10:09 | H01-v1 | NORTH |
| A3 | 10:16 | H01-v2 | CENTRAL |

Một SQL minh họa trên tập dữ liệu hữu hạn:

```sql
SELECT
    a.event_id,
    a.journey_id,
    a.event_time,
    h.ref_version,
    h.region
FROM arrivals a
LEFT JOIN hub_history h
  ON a.tenant_id = h.tenant_id
 AND a.hub_id = h.hub_id
 AND a.event_time >= h.valid_from
 AND (h.valid_to IS NULL OR a.event_time < h.valid_to);
```

SQL này diễn đạt quan hệ mong muốn. Chuyển nó thành một streaming query cần kiểm tra khả năng của engine, dạng bảng lịch sử và cách giới hạn state. Không coi mọi range join là temporal join tối ưu sẵn có.

Flink có event-time temporal join với versioned table và cú pháp `FOR SYSTEM_TIME AS OF`; cần key và time attribute/watermark phù hợp. Khả năng này khác lookup theo processing time. Xem [Flink: temporal và lookup joins](https://nightlies.apache.org/flink/flink-docs-release-2.3/docs/sql/reference/queries/joins/).

### 5.1 Khoảng hiệu lực không được chồng nhau

Với mỗi khóa tham chiếu, cần bảo đảm:

- `valid_from < valid_to` nếu có điểm kết thúc.
- Không có hai phiên bản cùng hiệu lực tại một thời điểm.
- Các mốc có múi giờ và độ chính xác thống nhất.
- Khoảng trống có ý nghĩa hoặc được coi là lỗi chất lượng.
- Quy tắc xóa và tái tạo một khóa được mô tả rõ.

Nếu H01-v1 kết thúc ở 10:12 còn H01-v2 bắt đầu ở 10:10, sự kiện 10:11 có thể ghép hai phiên bản. Dùng `DISTINCT` không sửa được sự mâu thuẫn khi hai vùng khác nhau. Chọn ngẫu nhiên một hàng cũng không tạo hợp đồng hợp lệ.

### 5.2 Thời gian hiệu lực và thời gian hệ thống biết thông tin

Giả sử lúc 11:00 nhóm danh mục thông báo: H01 đã thuộc CENTRAL từ 10:05, không phải 10:10.

Có hai câu hỏi:

1. Theo thông tin hiện đã được sửa, vùng có hiệu lực lúc 10:09 là gì?
2. Theo thông tin hệ thống biết tại 10:20, lúc ấy đã gắn vùng gì cho sự kiện 10:09?

Câu 1 dùng lịch sử hiệu lực đã hiệu chỉnh. Câu 2 còn cần lịch sử thời điểm thông tin được ghi nhận. Nếu cần cả hai, phải giữ dữ liệu về thời gian hiệu lực và thời gian ghi nhận, hoặc artifact phiên bản đủ để tái hiện.

Watermark không sửa hộ thay đổi hồi tố. Một correction đến sau khi kết quả đã công bố cần chính sách rõ: tạo phiên bản đầu ra mới, ghi correction/retraction hoặc backfill vùng bị ảnh hưởng.

### 5.3 Dữ liệu tham chiếu cũng có thể đến muộn

A2 có thể đến trước bản cập nhật danh mục cần thiết. Nếu lập tức tra “bản tốt nhất hiện có” rồi ghi append, kết quả có thể sai dù dimension sau đó đã đầy đủ.

Một thiết kế temporal trực tuyến cần biết khi nào lịch sử bên tham chiếu đã đủ cho mốc sự kiện đang xét, hoặc phải chấp nhận kết quả tạm và có cơ chế sửa. Phải kiểm tra tiến độ của cả dữ liệu sự kiện lẫn dữ liệu tham chiếu.

Khoảng giữ lịch sử tham chiếu cũng phải bao phủ phạm vi replay. Chỉ giữ giá trị mới nhất của mỗi hub không đủ để tái tạo báo cáo lịch sử NORTH/CENTRAL của ví dụ.

## 6. Join hai luồng cần một quan hệ thời gian hữu hạn

Chọn hợp đồng cho ví dụ:

```text
Cùng tenant_id, journey_id và hub_id.
D.event_time >= A.event_time.
D.event_time <= A.event_time + 20 phút.
Mỗi cặp event_id khác nhau thỏa điều kiện tạo một dòng.
```

Giới hạn 20 phút là định nghĩa quan hệ cần phân tích, không phải ngưỡng lateness. Nó nói một sự kiện rời sau hơn 20 phút không thuộc tập cặp này, dù cả hai record đến pipeline rất nhanh.

SQL trên tập dữ liệu hữu hạn:

```sql
SELECT
    a.event_id AS arrival_id,
    d.event_id AS departure_id,
    a.journey_id,
    a.event_time AS arrived_at,
    d.event_time AS departed_at
FROM arrivals a
JOIN departures d
  ON a.tenant_id = d.tenant_id
 AND a.journey_id = d.journey_id
 AND a.hub_id = d.hub_id
 AND d.event_time >= a.event_time
 AND d.event_time <= a.event_time + INTERVAL '20' MINUTE;
```

Với mọi dữ liệu được xét đầy đủ:

| Arrival | Departure | Chênh thời gian | Kết quả |
| --- | --- | --- | --- |
| A1 | D1 | 5 phút | Ghép |
| A1 | D2 | 9 phút | Ghép |
| A2 | D3 | 26 phút | Không ghép |
| A3 | D4 | 2 phút | Ghép |

Inner join có **ba dòng**. A1 tạo hai dòng vì có hai sự kiện rời khác nhau thỏa điều kiện.

### 6.1 Join n:m không tự chọn “bản tốt nhất”

Nếu cùng khóa có hai arrival và ba departure đều thỏa điều kiện, có thể có tới `2 × 3 = 6` cặp.

Nếu nghiệp vụ chỉ muốn một departure cho mỗi arrival, cần bổ sung quy tắc:

- Departure sớm nhất sau arrival?
- Departure có loại quét xác nhận cuối?
- Một departure chỉ được dùng cho một arrival?
- Khi hai departure có cùng event time, phân xử bằng gì?
- Bao giờ đủ dữ liệu để biết một ứng viên là lựa chọn cuối cùng?

Đó là bài toán lựa chọn hoặc liên kết có ràng buộc, không được giải quyết chỉ bằng equi-join.

Lọc “dòng đầu tiên nhận được” dễ phụ thuộc thứ tự mạng. Chọn nhỏ nhất theo event time có ý nghĩa xác định hơn, nhưng có thể phải chờ hoặc sửa kết quả khi sự kiện sớm hơn đến muộn.

Nếu chỉ cần biết arrival có ít nhất một departure phù hợp, một semi join hoặc một cờ tồn tại theo khóa có thể phù hợp hơn việc xuất mọi cặp. Khả năng streaming của kiểu join cần được kiểm tra theo engine và phiên bản.

### 6.2 Khóa đầu ra phải phản ánh grain cặp

Với đầu ra gồm mọi cặp, khóa logic có thể là:

```text
(join_contract_version, arrival_event_id, departure_event_id)
```

Nếu upsert đầu ra chỉ theo journey_id, cặp A1–D2 có thể ghi đè A1–D1. Nếu append không quản lý retry, một cặp có thể xuất hiện nhiều lần.

Bản sao của D1 cần được nhận diện bằng định danh và nội dung trước hoặc tại ranh giới phù hợp. Không dùng `DISTINCT journey_id` để chống bản sao vì nó cũng loại các sự kiện D2 hợp lệ.

Phạm vi dedup phải bao phủ kịch bản retry/replay cần hỗ trợ. Một state dedup đã hết hạn không tự nhận ra bản sao lịch sử được phát lại nhiều tháng sau.

## 7. Vì sao join hai luồng cần state?

Khi A1 đến lúc 10:03, D1 và D2 có thể chưa đến. Bộ xử lý giữ A1 để ghép với sự kiện rời sau này. Ngược lại, departure có thể đến pipeline trước arrival tương ứng, nên cũng cần giữ dữ liệu ở phía D.

```mermaid
flowchart LR
    A[Luồng arrival] --> SA[State arrival theo khóa và thời gian]
    D[Luồng departure] --> SD[State departure theo khóa và thời gian]
    SA --> J[Điều kiện khóa và khoảng thời gian]
    SD --> J
    J --> O[Các cặp hoặc kết quả chưa ghép]
    WA[Tiến độ event time] --> C[Quyết định hoàn tất và dọn state]
    C --> SA
    C --> SD
```

Nếu chỉ join theo khóa mà không có ranh giới thời gian, một sự kiện cũ có thể ghép với một sự kiện cùng khóa ở tương lai rất xa. Để giữ mọi khả năng đó, state có thể tiếp tục tăng.

Đặt TTL để xóa state sau 20 phút processing time không tự tương đương với quan hệ event-time 20 phút. Một sự kiện có thể đến muộn, pipeline có thể dừng, hoặc event time có thể chạy chậm hơn đồng hồ máy.

### 7.1 Hai loại khoảng thời gian phải tách riêng

| Khoảng | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Khoảng join | Hai sự kiện xa nhau tối đa bao lâu vẫn liên quan? | Departure trong 20 phút sau arrival |
| Độ muộn chấp nhận | Chấp nhận dữ liệu đến lệch tiến độ event time đến mức nào? | Theo chính sách của từng đầu vào |
| Thời gian xử lý | Hệ thống mất bao lâu để tính và ghi kết quả? | Commit sau khi nhận 2 giây |
| Thời gian lưu nguồn | Còn có thể đọc lại đầu vào trong bao lâu? | Archive hoặc retention của broker |

Tăng độ muộn không làm D3 cách A2 26 phút trở thành cặp hợp lệ trong quan hệ 20 phút. Tăng khoảng join lên 30 phút sẽ đổi tập kết quả nghiệp vụ và thường tăng state.

### 7.2 Lập luận dọn state từ điều kiện join

Đặt `a` là thời gian của một arrival và `d` là thời gian departure. Điều kiện là:

```text
a <= d <= a + H
H = 20 phút
```

Đối với một arrival cụ thể, departure còn có thể ghép có thời gian đến `a + H`. Khi chính sách tiến độ cho phép kết luận không còn departure được chấp nhận trong vùng này, arrival không cần giữ cho các cặp tương lai nữa.

Đối với một departure tại `d`, arrival phù hợp phải nằm trong `[d - H, d]`. Khi không còn arrival được chấp nhận với thời gian đến `d`, departure không còn cần cho cặp tương lai.

Đây là cách suy luận về ý nghĩa, không phải công thức cấu hình dọn state áp dụng giống nhau cho mọi engine. Engine có thể dùng watermark chung, toán tử riêng và chu kỳ batch khác nhau. Cần kiểm tra kế hoạch và đo state thật.

## 8. Watermark là tiến độ theo chính sách, không phải đồng hồ đếm ngược

Watermark cho phép engine quyết định phạm vi event time được coi là đã đủ tiến triển để hoàn tất hoặc dọn state theo hợp đồng lateness.

Không suy từ “đã qua 20 phút đồng hồ” rằng một arrival không thể có departure. Cũng không suy từ thời gian nhận 10:40 rằng D4 chắc chắn bị loại. D4 có event time 10:18; việc nó còn được xét phụ thuộc watermark thực tế và chính sách toán tử.

### 8.1 Minh họa hai trạng thái tiến độ

Giữ nguyên A3 lúc 10:16 và D4 lúc 10:18:

- Trường hợp X: khi D4 được xử lý, hệ thống vẫn nhận dữ liệu thuộc mốc 10:18 và state A3 còn đó. Cặp A3–D4 có thể được tạo.
- Trường hợp Y: phạm vi liên quan đã được đóng theo chính sách và state cần thiết không còn. Kết quả trực tuyến có thể thiếu cặp đó; phải dùng đường xử lý muộn hoặc tính lại đã thiết kế.

Trong Spark, dữ liệu chậm hơn ngưỡng watermark không được bảo đảm vẫn được xử lý; không phải mọi record vượt ngưỡng đều chắc chắn bị loại. Join hai luồng cần điều kiện thời gian và watermark thích hợp để dọn state. Xem [Spark: stream-stream joins](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Không viết phép đối soát dựa trên giả định mọi record quá ngưỡng bị drop đúng tại một thời điểm wall clock cố định.

### 8.2 Hai luồng có thể tiến rất khác nhau

Giả sử phía A có dữ liệu đến event time 10:16 với delay 5 phút, còn D có dữ liệu đến event time 10:35 với delay 10 phút.

Các ứng viên tiến độ tính đơn giản là:

```text
A: 10:16 - 5 phút  = 10:11
D: 10:35 - 10 phút = 10:25
```

Chúng chưa đủ để kết luận toán tử đang dùng watermark nào. Cần xét cách engine phối hợp nhiều đầu vào, chu kỳ cập nhật và tiến độ của các partition.

Với Spark, chính sách nhiều watermark mặc định chọn minimum; đổi sang maximum có thể làm phía chậm mất thêm dữ liệu. Xem [Spark: multiple watermarks](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Vì vậy, không lấy riêng ứng viên 10:25 của D để tuyên bố D4 chắc chắn bị bỏ trong một query đang bị phía A giữ tiến độ ở 10:11.

### 8.3 Nguồn nhàn rỗi và sự cố nguồn

Một partition không nhận dữ liệu mới có thể giữ tiến độ chung lại. Khi đó state và thời gian chờ outer join tăng, dù phần lớn các partition khác vẫn chạy tốt.

Flink cung cấp phát hiện idleness để không cho một đầu vào nhàn rỗi giữ watermark mãi; watermark alignment giúp hạn chế độ lệch tiến độ của các nguồn được hỗ trợ. Hai cơ chế xử lý các tình huống khác nhau. Xem [Flink: idleness và watermark alignment](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/event-time/generating_watermarks/).

Đánh dấu idle là một quyết định về tiến độ, không chứng minh nguồn không còn dữ liệu cũ. Khi nguồn hoạt động lại, dữ liệu cũ có thể chịu chính sách lateness. Cần kiểm tra đường phục hồi khi đầu vào im lặng do lỗi chứ không phải vì không có sự kiện.

Không phát sinh sự kiện nghiệp vụ giả với timestamp tương lai chỉ để đẩy watermark. Nếu dùng heartbeat hoặc tín hiệu tiến độ, phải có ngữ nghĩa nguồn và hỗ trợ của connector/engine phù hợp.

## 9. Outer join: “chưa thấy” và “không còn chờ” khác nhau

Left outer join giữ arrival ngay cả khi chưa có departure phù hợp. Nhưng với luồng không dừng, bộ xử lý cần một điều kiện để kết luận đã chờ đủ.

Với A2 lúc 10:09 và khoảng 20 phút:

```text
Các departure hợp lệ nằm trong [10:09, 10:29].
D3 lúc 10:35 không thỏa điều kiện.
```

Nếu D còn có thể đưa tới một record 10:25 được chấp nhận, A2 vẫn có thể ghép. Kết quả `A2, NULL` theo mô hình chốt cuối chỉ được phát khi toán tử đã có đủ tiến độ để đóng khả năng đó.

Giả sử theo mô hình logic, phía D đã vượt 10:29 và không còn chấp nhận sự kiện trong vùng có thể ghép A2; các điều kiện engine còn lại cũng đạt. Khi đó mới có cơ sở phát unmatched cho A2. Đây là điều kiện ngữ nghĩa, không phải cam kết độ trễ chính xác ở một hệ thống cụ thể.

### 9.1 Hai hợp đồng đầu ra hợp lệ

**Kết quả chốt theo watermark:** đợi đủ tiến độ rồi phát bản ghi chưa ghép. Nó ít đòi sửa dòng cũ hơn nhưng có độ trễ, và vẫn chỉ đúng trong phạm vi lateness đã cam kết.

**Kết quả tạm có thể sửa:** phát trạng thái chờ ngay, sau đó cập nhật thành matched hoặc expired. Nó cho người dùng thông tin sớm hơn, nhưng sink và người đọc phải hiểu upsert, retraction hoặc phiên bản kết quả.

Không kết hợp hai cách một cách mơ hồ. Nếu đã append `A2,NULL` rồi append thêm `A2,Dx`, một người dùng cộng dòng có thể đếm A2 hai lần. Cần grain và khóa kết quả rõ ràng.

Trong Spark micro-batch, outer NULL phụ thuộc watermark và có thể chậm khi không có dữ liệu mới. Xem [Spark: outer join caveats](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

### 9.2 NULL không chứng minh sự kiện ngoài đời không tồn tại

Một kết quả unmatched có thể có các diễn giải:

- Không có departure trong khoảng được định nghĩa.
- Departure có nhưng đến sau giới hạn chấp nhận.
- Một nguồn bị mất phạm vi dữ liệu.
- Khóa bị sai khiến không ghép được.
- Departure hợp lệ ngoài khoảng 20 phút.

Do đó, nên công bố các trường như `join_status`, `join_contract_version`, frontier hoặc thời điểm kết luận, và chất lượng nguồn. Gọi tất cả unmatched là “kiện chưa rời hub” sẽ sai với D3 trong ví dụ.

Một nhãn chính xác hơn là “chưa có departure phù hợp trong phạm vi và chính sách của phép join”.

## 10. Ước tính state, cardinality và chi phí phân phối

### 10.1 Ước tính state từ tốc độ và thời gian giữ

Một mô hình sơ bộ:

```text
N_A ≈ λ_A × T_A
N_D ≈ λ_D × T_D

State_serialized ≈ N_A × bytes_A + N_D × bytes_D
```

`T_A` và `T_D` là thời gian giữ hiệu dụng của từng phía, chịu tác động của điều kiện join, độ muộn, lệch tiến độ, partition idle và backpressure. Không mặc định cả hai bằng đúng 20 phút.

Giả sử đo được:

| Tham số | Giá trị |
| --- | --- |
| Tốc độ A | 2000 record/s |
| Tốc độ D | 1500 record/s |
| Thời gian giữ A | 30 phút |
| Thời gian giữ D | 15 phút |
| Kích thước serialized cần giữ mỗi record | 400 byte |

Tính:

```text
N_A = 2000 × 1800 = 3600000 record
N_D = 1500 × 900  = 1350000 record

Tổng = 4950000 record
Byte sơ bộ = 4950000 × 400 = 1980000000 byte
           ≈ 1,84 GiB
```

Đây chưa bao gồm index, khóa, bộ đệm, metadata, lưu checkpoint và phần tạm khi cập nhật. Một state backend có thể lưu chủ yếu trên đĩa; số byte serialized không trực tiếp là yêu cầu RAM. Cần đo với phân bố khóa và backend thật.

### 10.2 Hot key có thể vừa tốn state vừa làm nổ đầu ra

Nếu một khóa có 100 arrival và 200 departure cùng nằm trong vùng ghép, có thể tạo 20000 cặp. Tổng throughput trung bình không cho thấy riêng khóa đó có thể quá tải.

Các biện pháp cần đúng ngữ nghĩa:

- Chọn key đủ phân biệt lượt xử lý.
- Loại bản sao theo định danh sự kiện.
- Giữ khoảng join theo quan hệ thật.
- Giảm cột lưu trong state khi vẫn đủ tái dựng đầu ra.
- Dùng mô hình chọn một đối tác nếu nghiệp vụ thực sự yêu cầu.

Không thêm salt độc lập cho hai phía rồi mong các cặp vẫn gặp nhau. Một chiến lược phân tán hot key phải bảo đảm đối tác được định tuyến hoặc nhân bản đúng; nhân bản cũng tăng chi phí và đòi quản lý bản sao kết quả.

### 10.3 Broadcast, shuffle và bộ nhớ

Với tham chiếu nhỏ, broadcast có thể giảm shuffle. Với bảng lớn hoặc lịch sử nhiều phiên bản, broadcast có thể không phù hợp. Bảng “nhỏ theo số khóa” vẫn có thể lớn theo tổng version hoặc payload.

Join hai luồng thường cần dữ liệu cùng khóa tới nơi xử lý tương ứng. Theo dõi phân bố partition, state theo task, shuffle, checkpoint và sink. Thêm task không sửa được key quá thô hoặc một phép join n:m ngoài ý muốn.

## 11. Từ đặc tả đến triển khai có thể kiểm chứng

Không bắt đầu bằng việc chọn một hàm join bất kỳ rồi chỉnh dần đến khi job chạy. Có thể triển khai theo các bước sau.

### 11.1 Chốt quan hệ trên một tập dữ liệu hữu hạn

Dùng các bảng ở mục 2 và SQL hữu hạn để xác định:

- Snapshot hiện tại gắn CENTRAL cho cả ba arrival.
- Temporal enrichment gắn NORTH cho A1/A2, CENTRAL cho A3.
- Inner interval join tạo ba cặp.
- Nếu xét đầy đủ và chốt unmatched, left outer tạo thêm A2–NULL.
- Nếu thêm bản sao D1 mà không xử lý, ngữ nghĩa nhiều tập của join có thể tạo thêm một dòng A1–D1.

Tập kết quả hữu hạn này là chuẩn đối chiếu cho **quan hệ logic**. Kết quả trực tuyến còn chịu chính sách nhận dữ liệu muộn và điều kiện tiến độ.

### 11.2 Chuẩn hóa dữ liệu trước phép join

Kiểm tra:

1. Key không rỗng và có cùng quy tắc chuẩn hóa ở hai phía.
2. Timestamp giải mã đúng, có múi giờ và không bị nhầm giây/mili giây.
3. Event_id ổn định; bản sao cùng nội dung khác với xung đột cùng định danh.
4. Bảng tham chiếu thỏa tính duy nhất hoặc không chồng khoảng.
5. Các trường dùng để tính kết quả vẫn còn sau khi rút gọn payload.

Không bỏ tenant hoặc đổi chữ hoa/thường tùy tiện nếu nguồn coi chúng là một phần danh tính. Không thay timestamp lỗi bằng thời gian nhận hiện tại rồi để nó đẩy tiến độ event time.

Record timestamp quá xa tương lai có thể ảnh hưởng watermark và làm dữ liệu khác trông như quá muộn. Cần quy tắc kiểm tra hợp lý dựa trên đặc điểm nguồn, cùng đường xử lý lỗi có bằng chứng.

### 11.3 Chọn phép toán đúng dạng thay đổi

Hai luồng trong ví dụ là sự kiện append-only sau quản lý bản sao. Một topic CDC có update và delete không tự là cùng loại dữ liệu.

Nếu một “bản ghi arrival” bị sửa thời gian sau khi đã join, cần biết engine sẽ:

- Xem đó là sự kiện mới độc lập.
- Cập nhật hàng hiện có.
- Phát retraction cho cặp cũ và tạo cặp mới.
- Hay không hỗ trợ trực tiếp dạng thay đổi đó.

Flink interval join yêu cầu đầu vào append-only có time attribute; một số kiểu join trên dynamic table có hành vi và state khác. Xem [Flink: interval joins](https://nightlies.apache.org/flink/flink-docs-release-2.3/docs/sql/reference/queries/joins/).

Không gửi changelog vào một toán tử chỉ được thiết kế cho append-only rồi hy vọng event_id khiến mọi cập nhật tự được hiểu.

### 11.4 Đừng thay interval join bằng bucket thời gian tùy ý

Giả sử arrival 10:19 và departure 10:21, cùng khóa. Hai sự kiện cách nhau hai phút nên thỏa quan hệ trong 20 phút.

Nếu chỉ join khi hai sự kiện nằm cùng tumbling window 20 phút, một bên có thể nằm trong [10:00,10:20), bên kia trong [10:20,10:40). Cặp hợp lệ bị mất.

Window join có thể đúng khi chính cửa sổ là đơn vị nghiệp vụ. Nó không mặc nhiên tương đương với mọi điều kiện “cách nhau tối đa H”. Nếu dùng phân bucket để tối ưu, phải xét đủ bucket lân cận và giữ lại điều kiện thời gian gốc.

### 11.5 Kiểm tra kế hoạch và giới hạn hỗ trợ

Đối chiếu tài liệu của đúng phiên bản engine, connector và sink:

- Loại join, output mode và chuỗi toán tử có được hỗ trợ không?
- Watermark gắn vào đúng cột thời gian chưa?
- Điều kiện có giúp engine suy ra cách dọn state không?
- Có shuffle hoặc broadcast ngoài dự kiến không?
- Tham chiếu có thực sự đọc theo phiên bản đã chốt không?
- Checkpoint và state có tương thích với thay đổi query dự kiến không?

Một kế hoạch vật lý khác với suy đoán ban đầu là tín hiệu cần tìm hiểu. Không sửa giới hạn lateness chỉ để làm số state nhỏ hơn mà chưa xác nhận tác động dữ liệu.

## 12. Thiết kế đích và khả năng sửa kết quả

### 12.1 Kết quả enrichment cần giữ dấu vết tham chiếu

Một dòng làm giàu nên có đủ metadata để trả lời nó đã dùng dữ liệu nào:

```json
{
  "event_id": "A2",
  "hub_id": "H01",
  "event_time": "2026-11-12T10:09:00Z",
  "region": "NORTH",
  "reference_version": "H01-v1",
  "reference_dataset_version": "hub-history-release-7",
  "enrichment_mode": "event_time_as_of",
  "join_contract_version": 1,
  "transform_version": "arrival-enrichment-v3"
}
```

Các định danh artifact ở đây là ký hiệu minh họa. Nếu dùng lookup không có version, phải thừa nhận giới hạn tái hiện và lưu bằng chứng có thể quan sát được, thay vì tự gán một version giả.

### 12.2 Kết quả join cặp và kết quả tổng hợp có grain khác nhau

Với ba cặp của ví dụ:

- Số cặp bằng 3.
- Số arrival có ít nhất một departure phù hợp bằng 2.
- Số journey có ít nhất một cặp bằng 2.
- Tổng thời gian của ba cặp là `5 + 9 + 2 = 16 phút`.

Trung bình 16/3 phút là trung bình **theo cặp**, không phải thời gian trung bình của ba kiện. Nếu muốn thời gian lưu của mỗi lượt xử lý, cần quy tắc chọn departure trước khi tính.

Khi gắn vùng theo thời gian arrival, hai cặp A1 nằm ở NORTH và cặp A3 ở CENTRAL. Đếm hai dòng NORTH thành “hai kiện” là sai; đó là hai cặp cho một arrival.

### 12.3 Changelog và idempotency của sink

Nếu engine phát các thay đổi đầu ra, sink cần hiểu đúng insert/update/delete hoặc cơ chế phiên bản. Append mọi thông điệp thay đổi rồi coi đó là bảng kết quả hiện hành sẽ làm sai số liệu.

Nếu đầu ra là cặp bất biến theo hợp đồng, khóa cặp và phiên bản phép join giúp retry không tạo cặp logic mới. Nếu đầu ra là một trạng thái theo arrival, khóa và cơ chế update cần phản ánh việc trạng thái chờ chuyển sang matched/expired.

“Engine xử lý đúng một lần” không tự làm mọi API bên ngoài an toàn khi gọi lại. Cần kiểm tra miền giao dịch, checkpoint, xác nhận ghi và hành vi retry của từng đích.

Không gửi thông báo “kiện chưa rời hub” trực tiếp từ một dòng NULL tạm thời khi chưa có quy tắc nghiệp vụ cho hành động đó. Một kết quả phân tích và một hành động bên ngoài có yêu cầu công bố khác nhau.

## 13. Replay, backfill và sửa danh mục

### 13.1 Muốn tái hiện phải giữ đủ hai phía

Để dựng lại join A–D, cần:

- Phạm vi nguồn và định danh nguồn của cả A lẫn D.
- Schema, quy tắc giải mã và phiên bản logic.
- Khoảng join, quy tắc biên, khóa và chính sách bản sao.
- Dữ liệu tham chiếu nếu kết quả được làm giàu.
- Mục tiêu tính lại: quan hệ logic đầy đủ hay tái hiện đúng chính sách trực tuyến đã áp dụng.
- Đích riêng hoặc cơ chế thay thế kết quả có kiểm soát.

Giữ A đủ lâu nhưng D đã mất không đủ phục hồi cặp. Với temporal enrichment, giữ sự kiện nhưng chỉ còn danh mục mới nhất cũng không đủ tái hiện phiên bản cũ.

### 13.2 Hai kiểu tính lại có thể cho kết quả khác

**Tính quan hệ logic từ archive đầy đủ:** dùng toàn bộ dữ liệu hợp lệ trong phạm vi và quan hệ thời gian, kể cả dữ liệu từng đến quá muộn với đường trực tuyến.

**Tái hiện hành vi trực tuyến:** cần thêm thứ tự nhận, lịch sử tiến độ hoặc bằng chứng quyết định nhận/bỏ và phiên bản cấu hình. Chỉ sắp lại dữ liệu theo event time có thể tạo kết quả khác đường chạy thật.

Ví dụ, batch từ archive có thể tạo A3–D4 trong khi đường online trước đó không giữ được cặp này. Chênh lệch có thể đúng với hai mục tiêu khác nhau, nhưng phải được công bố.

### 13.3 Khi hub bị sửa hiệu lực hồi tố

Với correction “H01 thuộc CENTRAL từ 10:05”:

- A1 lúc 10:02 vẫn NORTH.
- A2 lúc 10:09 đổi từ NORTH sang CENTRAL trong lịch sử đã hiệu chỉnh.
- A3 lúc 10:16 vẫn CENTRAL.

Phạm vi cần tính lại nên được xác định bằng key và khoảng hiệu lực thay đổi, rồi đối chiếu các đầu ra phụ thuộc. Nếu báo cáo tổng hợp đã được phát, phải cập nhật hoặc tạo phiên bản báo cáo mới cùng dấu vết correction.

Không sửa trực tiếp một danh mục rồi giả định mọi bảng downstream tự thay đổi. Cũng không xóa toàn bộ dấu vết version cũ nếu người dùng cần giải thích báo cáo đã phát hành.

### 13.4 Checkpoint không thay thế archive

Checkpoint chứa tiến độ và state để phục hồi một query trong điều kiện được engine hỗ trợ. Archive phục vụ đọc lại dữ liệu nguồn. Hai loại artifact có mục đích khác nhau.

Thay đổi key join, kiểu state, khoảng ghép hoặc ngữ nghĩa tham chiếu có thể cần một thế hệ query và đích mới. Không mặc định tiếp tục được với checkpoint cũ. Cần xem quy tắc nâng cấp của engine và kiểm tra bằng một đợt phục hồi có giới hạn.

## 14. Vận hành và diễn tập lỗi

### 14.1 Theo dõi theo từng phía và từng key nóng

| Tín hiệu | Điều cần tìm hiểu |
| --- | --- |
| Số record và tốc độ vào A/D | Một phía ngừng hay lệch tải không? |
| Tiến độ event time, watermark và độ lệch hai phía | State bị giữ vì nguồn nào? |
| State row/byte theo toán tử và partition | Có tăng không giới hạn hoặc hot key không? |
| Dữ liệu quá muộn, timestamp lỗi và phạm vi thiếu | Kết quả online đang bỏ qua phần nào? |
| Tỷ lệ matched/unmatched theo khóa và thời gian | Nguồn đổi hành vi hay khóa bị sai? |
| Fan-out đầu ra trên mỗi event | Cardinality có vượt hợp đồng không? |
| Reference missing và khoảng hiệu lực chồng nhau | Danh mục có đủ và nhất quán không? |
| Cache hit, lookup latency, timeout, request rate | Nguồn tra cứu có bị quá tải không? |
| Commit, checkpoint, retry và tiến độ đích | Phục hồi có thể theo kịp không? |

Không chỉ nhìn tổng số dòng đầu ra. Tăng số cặp có thể do nhiều sự kiện thật hơn, bản sao hoặc bảng tham chiếu trùng khóa.

Một cảnh báo outer join chậm nên phân biệt pipeline tính chậm với watermark không tiến. Tăng CPU có thể không giúp khi toán tử đang chờ một nguồn không có tiến độ.

### 14.2 Bộ diễn tập tối thiểu

1. Dùng bộ dữ liệu mục 2 để xác nhận quan hệ logic.
2. Đảo thứ tự nhận A/D nhưng giữ trong phạm vi chấp nhận; kiểm tra tập cặp.
3. Phát lại D1 cùng định danh và nội dung; kiểm tra bản sao.
4. Đưa D4 vào hai lịch tiến độ khác nhau để kiểm tra chính sách dữ liệu muộn.
5. Cho một partition ngừng, rồi hoạt động lại với dữ liệu cũ.
6. Tạo tham chiếu thiếu và khoảng hiệu lực chồng nhau.
7. Dừng sau khi sink commit nhưng trước khi tiến độ được xác nhận.
8. Sửa hiệu lực H01 từ 10:10 thành 10:05 và chạy backfill có đối soát.
9. Đo state, checkpoint, độ trễ unmatched và tải lookup khi cold start.

Mỗi diễn tập cần ghi đầu vào, cấu hình, phiên bản query, frontier, kết quả mong đợi và bằng chứng quan sát. Một phép thử trên dữ liệu nhỏ xác nhận ý nghĩa; benchmark với phân bố thật xác nhận khả năng vận hành. Hai việc bổ sung cho nhau.

## 15. Bài tập

Làm trước khi xem phần gợi ý đáp án.

### Bài 1 — Chọn ý nghĩa join

Chọn cách join thích hợp và nêu dữ liệu phải giữ cho từng yêu cầu:

a. Mọi báo cáo của đợt chạy dùng danh mục hub release-7.

b. Khi phát hành nhãn giao hàng, lấy thông tin liên hệ đang được hệ thống phục vụ.

c. Báo cáo sự kiện theo vùng có hiệu lực lúc sự kiện xảy ra.

d. Ghép lần kiện vào hub với lần rời trong tối đa 20 phút theo event time.

### Bài 2 — Tính kết quả làm giàu

Dùng A1–A3 và lịch sử hub ở mục 2.

a. Temporal join theo event time gắn region nào cho mỗi arrival?

b. Dùng snapshot hiện hành 10:20 thì kết quả ra sao?

c. Một sự kiện ở đúng 10:10 ghép phiên bản nào?

d. Vì sao điều kiện `event_time <= valid_to` có thể sai ở điểm biên?

### Bài 3 — Cardinality của join hai luồng

Dùng mọi dữ liệu A1–A3 và D1–D4, giả sử được giữ đầy đủ.

a. Inner join theo quan hệ 20 phút có những cặp nào?

b. Left outer có thêm dòng nào sau khi chốt unmatched?

c. Số cặp và số arrival có ít nhất một cặp có bằng nhau không?

d. Nếu D1 được giao lại một lần mà không có quản lý bản sao, quan hệ nhiều tập có thể tăng bao nhiêu dòng?

### Bài 4 — Watermark và kết luận muộn

D4 có event time 10:18, nhận lúc 10:40. Ứng viên watermark của A là 10:11, của D là 10:25.

a. Chỉ từ thời gian nhận có khẳng định D4 bị loại không?

b. Nếu query dùng minimum của hai ứng viên làm watermark chung, có nên lấy riêng 10:25 để khẳng định D4 chắc chắn bị loại không?

c. Khi một nguồn idle làm tiến độ không tăng, outer NULL có thể bị ảnh hưởng thế nào?

### Bài 5 — Ước tính state và lookup

a. Với tốc độ và thời gian giữ ở mục 10.1, tính tổng record và byte serialized sơ bộ.

b. Với 20000 sự kiện/s, cache hit 95%, mỗi miss một request, tính request/s.

c. Vì sao hai con số trên chưa đủ để cấp tài nguyên production?

### Bài 6 — Phát hiện thiết kế sai

Nhóm đề xuất:

```text
- Dùng parcel_id làm key cho mọi lần quay lại hub.
- Join khi cùng cửa sổ tumbling 20 phút.
- Xóa state sau 20 phút processing time.
- Append ngay arrival,NULL để báo chưa có departure.
- Khi có departure thì append thêm dòng matched.
- Đếm số dòng thành số kiện.
```

Nêu ít nhất năm vấn đề và cách sửa theo mục tiêu của bài.

### Bài 7 — Correction và replay

Lúc 11:00, nhóm danh mục sửa: H01 thuộc CENTRAL từ 10:05.

a. Trong lịch sử đã hiệu chỉnh, arrival nào đổi region?

b. Chỉ giữ danh mục mới nhất có đủ giải thích báo cáo đã phát lúc 10:20 không?

c. Nêu các artifact và quyết định cần có trước khi backfill.

## 16. Gợi ý đáp án

### Bài 1

a. Snapshot join với artifact hoặc phiên bản release-7 đã chốt, khóa tham chiếu duy nhất và metadata phiên bản.

b. Lookup theo giá trị phục vụ tại processing time; cần hợp đồng độ mới, cache, lỗi lookup và bằng chứng quan sát. Nếu yêu cầu “đúng tuyệt đối tại thời điểm phát hành”, còn phải xác định cơ chế nhất quán của nguồn phục vụ.

c. Temporal/as-of join với lịch sử hiệu lực và phạm vi giữ đủ cho replay; cần giải thích cách nhận correction hồi tố.

d. Stream-stream interval join có key đúng lượt xử lý, quan hệ event-time và chính sách watermark/state phù hợp.

### Bài 2

a. A1=NORTH, A2=NORTH, A3=CENTRAL.

b. Cả ba nhận CENTRAL theo snapshot đã cho. Nó trả lời một câu hỏi khác với câu a.

c. H01-v2, CENTRAL.

d. Nếu phiên bản cũ gồm điểm kết thúc 10:10 và phiên bản mới cũng gồm điểm bắt đầu 10:10, sự kiện ở biên có thể ghép hai hàng. Dùng khoảng [valid_from, valid_to) đã thỏa thuận.

### Bài 3

a. A1–D1, A1–D2 và A3–D4. A2–D3 cách 26 phút nên không thỏa.

b. Thêm A2–NULL; tổng bốn dòng theo quan hệ left outer hoàn chỉnh.

c. Không. Có ba cặp nhưng chỉ hai arrival có cặp là A1 và A3.

d. Có thể thêm một dòng A1–D1, thành bốn dòng inner join nếu bản sao được chấp nhận như một phần tử nữa. Định danh sự kiện và phép ghi idempotent cần xử lý điều này theo hợp đồng.

### Bài 4

a. Không. Cần watermark, state còn giữ và chính sách toán tử.

b. Không. Minimum của hai giá trị là 10:11; còn phải xét cách engine áp dụng watermark theo toán tử và chu kỳ. Không suy quyết định bỏ record từ một ứng viên riêng lẻ.

c. Việc kết luận unmatched có thể chậm và state có thể tiếp tục tăng. Chính sách idleness cần đi cùng cách xử lý dữ liệu cũ khi nguồn hoạt động lại; nó không chứng minh dữ liệu bị thiếu là không tồn tại.

### Bài 5

a. A giữ 3600000 record; D giữ 1350000; tổng 4950000. Nhân 400 byte được 1980000000 byte, xấp xỉ 1,84 GiB.

b. `20000 × 0,05 = 1000 request/s`.

c. State chưa gồm metadata, index, buffer, checkpoint, overhead backend và skew. Tải lookup chưa gồm cold cache, burst, retry, timeout và độ trễ phần đuôi. Cần đo theo phân bố thật và khả năng của sink/nguồn tra cứu.

### Bài 6

Các vấn đề và hướng sửa:

- Parcel_id có thể ghép nhầm các lượt; dùng key đủ phân biệt tenant, lượt và hub.
- Cùng tumbling window không tương đương cách nhau tối đa 20 phút; giữ điều kiện interval đúng, xử lý biên bucket nếu tối ưu.
- TTL processing time không chứng minh event time đã đủ; suy cách giữ/dọn state từ quan hệ và tiến độ.
- Append NULL tức thì tạo kết quả tạm nhưng chưa có giao thức sửa; chọn chờ kết quả chốt hoặc dùng trạng thái có version/upsert/retraction.
- Append matched sau NULL làm người đọc dễ đếm hai lần; thiết kế grain, key và cách thay thế rõ ràng.
- Số dòng cặp khác số kiện; chọn phép đếm distinct hoặc bước chọn một departure theo định nghĩa nghiệp vụ.
- Cần quản lý bản sao, dữ liệu muộn, nguồn thiếu và retry tại sink.

### Bài 7

a. A2 lúc 10:09 đổi từ NORTH sang CENTRAL. A1 vẫn NORTH, A3 vẫn CENTRAL.

b. Không. Cần version danh mục hoặc lịch sử thời điểm hệ thống biết thông tin để tái hiện báo cáo cũ. Danh mục mới nhất chỉ mô tả trạng thái đang có theo cách lưu của nó.

c. Cần lịch sử/snapshot tham chiếu trước và sau correction, phạm vi sự kiện bị ảnh hưởng, đầu vào raw, schema, query và join contract version. Phải chọn tính lại theo sự thật đã sửa hay tái hiện báo cáo cũ, chọn đích/phiên bản đầu ra, cơ chế công bố và phép đối soát. Ghi lineage để người dùng thấy vì sao kết quả thay đổi.
