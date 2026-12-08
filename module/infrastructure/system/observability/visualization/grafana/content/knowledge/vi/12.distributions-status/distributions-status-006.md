# Dùng State timeline cho các khoảng trạng thái liên tục

Một dashboard Grafana hiển thị **tỷ lệ lỗi tăng lúc 10:12**, nhưng người trực còn cần biết: **dịch vụ bắt đầu suy giảm từ lúc nào, ở trạng thái đó bao lâu, có hồi phục thật không và các dịch vụ liên quan đang ở trạng thái gì?** Đường Time series rất hữu ích cho những đại lượng liên tục như latency và request rate. Khi câu hỏi tập trung vào **trạng thái rời rạc kéo dài trong một khoảng thời gian**, **State timeline** thường diễn đạt rõ hơn.

Ví dụ, dịch vụ `checkout` lần lượt ở trạng thái `UP` từ 10:00 đến 10:05, `DEGRADED` từ 10:05 đến 10:12 và `DOWN` từ 10:12 đến 10:15. State timeline biến mỗi khoảng thành một **dải màu theo thời gian**: chiều dài dải cho biết khoảng trạng thái kéo dài, không phải độ lớn của một chỉ số số học.

Bài thuộc chương **Phân bố và trạng thái** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**: thiết kế dashboard để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** nhằm điều tra sự cố hệ thống. Trọng tâm của bài là **dữ liệu và ý nghĩa của các khoảng trạng thái liên tục**, không chỉ thao tác đổi tên visualization.

> **Nguyên tắc cốt lõi:** Một dải mang tên `UP` dài 10 phút chỉ có nghĩa “dữ liệu và quy tắc phân loại của bạn mô tả khoảng này là UP”. Nó **không tự chứng minh** rằng ứng dụng đã được kiểm tra liên tục trong từng mili giây, và không đồng nghĩa người dùng cuối luôn truy cập được dịch vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc của một **khoảng trạng thái**: entity, trạng thái, thời điểm bắt đầu, thời điểm kết thúc và bằng chứng xác nhận.
2. Phân biệt **State timeline** với **Status history**, **Time series**, **Heatmap** và **Trace view** theo câu hỏi vận hành.
3. Chuẩn bị dữ liệu Grafana dưới dạng **một cột thời gian** hoặc **hai cột bắt đầu/kết thúc** với state string, number hoặc boolean.
4. Dùng **Merge equal consecutive values, Show values, Row height, Connect null values, value mappings và thresholds** mà không che khoảng thiếu dữ liệu.
5. Biến Prometheus `up` hoặc metric có quy tắc thành dải trạng thái, đồng thời nêu được hạn chế của scrape, staleness và sampling.
6. Sử dụng log sự kiện từ Loki hoặc trace từ Tempo làm bằng chứng bổ sung mà không đồng nhất **sự kiện đơn lẻ** với **trạng thái liên tục**.
7. Kiểm tra truy vấn, data frames, transformations, time range và màu trạng thái qua **Explore và Inspect**.
8. Viết tiêu chí nghiệm thu để dashboard không báo “khỏe” giả khi mất dữ liệu quan sát.

## 2. State timeline biểu diễn điều gì?

**State timeline** là visualization cho thấy **trạng thái thay đổi theo thời gian** của một hoặc nhiều đối tượng. Mỗi đối tượng có thể chiếm một hàng; trên hàng đó, các đoạn ngang biểu diễn trạng thái theo trục thời gian.

```text
Thời gian:        10:00       10:05       10:12    10:15       10:20
                  |-----------|-----------|--------|-----------|
checkout          [   UP    ][ DEGRADED ][ DOWN ][   NO DATA  ]
payment           [           UP               ][ WARNING   ]
inventory         [      UP       ][ DOWN  ][       UP        ]

Minh họa logic: độ dài đoạn ngang tương ứng khoảng thời gian;
tên trong đoạn là trạng thái, không phải đơn vị đo liên tục.
```

Trong dữ liệu sự kiện có thứ tự:

\[
(t_0,s_0),(t_1,s_1),\ldots,(t_n,s_n)
\]

nếu mỗi bản ghi có nghĩa là **“trạng thái mới bắt đầu tại thời điểm này”**, một cách diễn giải thông dụng là:

\[
\text{state}(t)=s_i,\qquad t_i \le t < t_{i+1}.
\]

Ký hiệu khoảng nửa mở `[t_i, t_{i+1})` giúp tránh đếm hai trạng thái ở cùng một ranh giới. Tuy nhiên, **quy tắc giữ trạng thái đến lần đổi tiếp theo chỉ đáng tin nếu nguồn thật sự ghi sự kiện chuyển trạng thái và không bỏ sót các chuyển đổi**. Với dữ liệu đo định kỳ, phải bổ sung giới hạn về độ tươi và khoảng mất mẫu.

### 2.1. Một khoảng trạng thái cần những trường nào?

| Trường hoặc khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Entity/series** | Đối tượng được theo dõi | `checkout-prod`, `payment-prod` |
| **Start time** | Mốc trạng thái bắt đầu | `2026-12-08T03:05:00Z` |
| **End time** | Mốc trạng thái kết thúc, nếu có | `2026-12-08T03:12:00Z` |
| **State** | Giá trị rời rạc, có thể là string, number hoặc boolean | `UP`, `DEGRADED`, `DOWN` |
| **Nguồn quan sát** | Tín hiệu nào sinh ra trạng thái | Prometheus scrape, event log hoặc state store |
| **Quy tắc phân loại** | Cách gán trạng thái và ý nghĩa vận hành | “DOWN khi readiness check thất bại” |
| **Độ tươi của dữ liệu** | Khoảng bao lâu không có mẫu thì phải coi là chưa biết | Theo nhịp thu thập thực tế |

Người dùng nhìn thấy entity, màu và đoạn thời gian, nhưng người thiết kế còn phải biết **nguồn và quy tắc** để không diễn giải màu quá mức.

### 2.2. Khi nào State timeline có ích?

- Theo dõi **trạng thái phục vụ** của nhiều thành phần: `UP`, `DEGRADED`, `DOWN`, `UNKNOWN`.
- Theo dõi **rollout/deployment**: `PENDING`, `ROLLING_OUT`, `COMPLETE`, `FAILED`.
- Quan sát **leader/standby**, các trạng thái của queue worker hoặc một state machine đã được instrument.
- Xem **maintenance windows** hoặc các chế độ vận hành có mốc bắt đầu/kết thúc rõ.
- Đối chiếu thời điểm state đổi với lỗi metrics, log events hoặc trace của cùng incident.

Dùng State timeline khi **“trạng thái nào, bắt đầu lúc nào, kết thúc lúc nào, kéo dài bao lâu?”** là trọng tâm. Nếu câu hỏi là **“RPS tăng bao nhiêu?”**, **“latency p95 là bao nhiêu ms?”**, Time series hoặc Stat vẫn phù hợp hơn.

## 3. Khác nhau giữa State timeline, Status history và các visualization khác

Dễ nhầm nhất là **State timeline** với **Status history** vì cả hai đều có các dải/ô màu theo thời gian.

| Visualization | Câu hỏi chính | Điểm khác cần nhớ |
|---|---|---|
| **State timeline** | Một trạng thái **duy trì trong khoảng nào**? | Có thể **gộp các trạng thái bằng nhau liền kề** thành một dải liên tục |
| **Status history** | Từng lần quan sát/giá trị ở thời điểm nào? | Thể hiện **các ô riêng cho mỗi giá trị**; không gộp bằng nhau như State timeline |
| **Time series** | Giá trị số **tăng giảm liên tục ra sao**? | Đường/điểm có trục Y theo số, phù hợp rate/latency/CPU |
| **Stat/Gauge** | Trạng thái hoặc số liệu **hiện tại** là gì? | Thường chỉ tóm tắt một giá trị, không hiện lịch sử chuyển đổi |
| **Heatmap** | Phân bố giá trị/buckets thay đổi theo thời gian thế nào? | Màu đại diện mật độ/tần suất, không mặc nhiên là trạng thái |
| **Trace view** | Request đi qua các spans nào và chậm ở đâu? | Hiển thị cấu trúc nhân quả của **một trace**, không phải lịch sử health của toàn dịch vụ |
| **Table** | Những bản ghi và thời điểm cụ thể là gì? | Dễ kiểm toán dữ liệu gốc, nhưng kém trực quan về thời lượng |

Ví dụ một health-check được lấy mẫu mỗi 30 giây: State timeline có thể gộp 20 mẫu liên tiếp giá trị 1 thành **một dải “UP” dài 10 phút**. Status history giữ 20 ô riêng nên dễ thấy **mật độ quan sát**. Khi sự liên tục của dữ liệu nguồn quan trọng, cần kiểm tra khoảng mẫu/độ tươi; một dải dài không nhất thiết đồng nghĩa “20 lần kiểm tra thành công” nếu một số mẫu bị mất.

### 3.1. Không nhầm màu với ý nghĩa

Một trạng thái `true` ở cảm biến an toàn có thể nghĩa là **báo động đang kích hoạt**, không phải “healthy”. Tương tự `1` của Prometheus `up` nghĩa là **scrape thành công**, không phải cả luồng request đều khỏe.

Vì vậy cần đặt **value mappings**, nhãn và màu theo định nghĩa của nguồn. Không cho mọi `true` thành xanh trước khi biết nghĩa của trường.

## 4. Dạng dữ liệu thứ nhất: một timestamp cho mỗi lần thay đổi

Grafana State timeline hỗ trợ bảng có cột thời gian và các trường trạng thái theo entity. Dữ liệu có thể là chuỗi, số hoặc boolean.

Ví dụ **bảng trạng thái theo thời điểm**:

| Time (UTC) | checkout | payment |
|---|---|---|
| 10:00 | UP | UP |
| 10:05 | DEGRADED | UP |
| 10:12 | DOWN | UP |
| 10:15 | null | UP |
| 10:20 | UP | WARNING |
| 10:27 | UP | UP |

Nếu giá trị thể hiện **trạng thái mới bắt đầu tại timestamp**, có thể diễn giải trên hàng `checkout`:

- 10:00–10:05: `UP`.
- 10:05–10:12: `DEGRADED`.
- 10:12–10:15: `DOWN`.
- 10:15–10:20: **thiếu trạng thái được xác nhận**, vì có `null`.
- Từ 10:20: ghi nhận `UP`, nhưng **thời điểm kết thúc** phụ thuộc bản ghi tiếp theo hoặc cận thời gian đã được kiểm chứng.

Trong bảng ví dụ, `payment` giữ `UP` từ 10:00 đến 10:20 theo quy tắc state-change và đổi sang `WARNING` từ 10:20 đến 10:27.

**Quan trọng:** Khi là **mẫu đo định kỳ** chứ không phải sự kiện chuyển trạng thái có bảo đảm, hai timestamp liên tiếp không chứng minh state đã được quan sát không gián đoạn ở mọi thời điểm giữa chúng. Cần thiết kế giới hạn tuổi mẫu và chính sách gaps.

### 4.1. Định dạng data frame

Một khung dữ liệu (data frame) tương ứng có thể có:

- Field `Time`, kiểu **time**.
- Field `checkout`, kiểu **string**, chứa `UP/DEGRADED/DOWN/null`.
- Field `payment`, kiểu **string**, chứa trạng thái tương ứng.
- Mỗi field có cùng số hàng và cùng thứ tự mốc thời gian.

Nguồn dữ liệu có thể trả **nhiều frames**, hoặc bảng dạng long phải được chuyển sang wide/series theo entity bằng truy vấn hoặc transformations thích hợp. Không mặc định một cột `service` và một cột `state` sẽ tự thành một hàng timeline cho mỗi service trong mọi plugin/phiên bản.

### 4.2. Null khác trạng thái UNKNOWN

| Giá trị | Cách hiểu gợi ý | Khi nên dùng |
|---|---|---|
| `UP` | Có bằng chứng theo quy tắc “đang hoạt động” | State được xác nhận |
| `DOWN` | Có bằng chứng theo quy tắc “không hoạt động” | State được xác nhận |
| `DEGRADED` | Dịch vụ còn phục vụ nhưng dưới chuẩn chất lượng đã định | State được xác nhận |
| `UNKNOWN` | Có một kết quả **phân loại rõ là không xác định** | Khi pipeline có trạng thái unknown có nghĩa |
| `null` / thiếu mẫu | Không có một giá trị state tại vị trí tương ứng | Dùng để thể hiện khoảng trống cần kiểm tra |

Có thể chọn tạo một **trạng thái `UNKNOWN` tường minh** trong hệ thống theo dõi health, nhưng phải có quy tắc và thời điểm được xác nhận. Đừng chuyển mọi null thành `DOWN` hoặc `UP` bằng một value mapping chung; dữ liệu thiếu là một loại bằng chứng khác.

## 5. Dạng dữ liệu thứ hai: cột Start time và End time

Khi hệ thống lưu sẵn **những khoảng có đầu/cuối** (ví dụ maintenance window hoặc trạng thái của workflow), có thể dùng bảng với **hai cột thời gian**.

| Start time (UTC) | End time (UTC) | checkout |
|---|---|---|
| 10:00 | 10:05 | UP |
| 10:05 | 10:12 | DEGRADED |
| 10:12 | 10:15 | DOWN |
| 10:20 | 10:35 | UP |
| 10:35 | 10:40 | MAINTENANCE |

Ở đây, khoảng **10:15–10:20 không có bản ghi**, nên nên thể hiện như **khoảng thiếu**, không kéo dài trạng thái DOWN đến 10:20. Với dữ liệu có end time, thời lượng của mỗi state được xác định trực tiếp:

\[
d_i = t_{\text{end},i} - t_{\text{start},i}.
\]

Tổng thời lượng `DOWN` trong bảng là 3 phút; tổng thời lượng `DEGRADED` là 7 phút. Nhưng trước khi gọi đó là “thời gian downtime của cả ngày”, cần biết bảng có bao phủ **toàn bộ ngày** và đã xử lý cắt tại ranh giới ngày hay chưa.

### 5.1. Kiểm tra dữ liệu khoảng trước khi vẽ

- **Start < End** với mọi khoảng có độ dài dương; không có end trước start.
- Không có **khoảng chồng lấn mâu thuẫn** cho cùng entity nếu hệ thống chỉ được phép ở một state tại một thời điểm.
- Có định nghĩa rõ khi hai khoảng kề nhau có cùng state: được phép gộp hoặc cần giữ riêng do có hai phiên vận hành khác nhau?
- Timestamp có timezone hoặc định dạng chuẩn nhất quán.
- Các khoảng đi qua cận của **dashboard time range** được cắt và hiển thị đúng, không cộng quá phạm vi báo cáo.
- Khoảng cuối cùng chưa biết end time **không tự được giả định** kéo dài đến lúc hiện tại trừ khi có quy tắc xác nhận.

Nếu workflow cho phép **nhiều trạng thái đồng thời**, đừng ép chúng thành một hàng độc quyền mà không định nghĩa ưu tiên. Có thể cần một hàng cho mỗi luồng trạng thái hoặc các layers/series riêng.

### 5.2. Bảng sự kiện dạng long có thể cần chuyển đổi

Giả sử nguồn là:

| entity | event_time | new_state |
|---|---|---|
| checkout | 10:00 | UP |
| payment | 10:00 | UP |
| checkout | 10:05 | DEGRADED |
| checkout | 10:12 | DOWN |
| payment | 10:20 | WARNING |

Đây là **event log**, không phải bảng hai cột bắt đầu–kết thúc. Muốn tạo intervals đúng, cần **sắp theo entity/time và lấy thời gian của lần chuyển tiếp tiếp theo** (ví dụ hàm cửa sổ SQL `LEAD()`) hoặc dùng pipeline stateful phù hợp.

Nếu data source trả bảng dạng long, phải kiểm tra Grafana có cần **pivot/partition/transformations** để tạo field cho mỗi entity không. Không được mặc định `Join by field` theo timestamp sẽ ghép đúng khi các entity đổi trạng thái ở thời điểm khác nhau.

## 6. Ví dụ SQL: từ sự kiện chuyển trạng thái thành các khoảng

Ví dụ dưới đây là **SQL PostgreSQL minh họa, độc lập với bảng production**, nên có thể dùng để quan sát phép `LEAD()`. Tất cả timestamp đều UTC. Đây là dữ liệu mô phỏng một entity, không phải nguồn telemetry thật.

```sql
WITH state_changes AS (
  SELECT *
  FROM (
    VALUES
      (TIMESTAMPTZ '2026-12-08 03:00:00+00', 'UP'),
      (TIMESTAMPTZ '2026-12-08 03:05:00+00', 'DEGRADED'),
      (TIMESTAMPTZ '2026-12-08 03:12:00+00', 'DOWN'),
      (TIMESTAMPTZ '2026-12-08 03:15:00+00', 'UNKNOWN'),
      (TIMESTAMPTZ '2026-12-08 03:20:00+00', 'UP')
  ) AS t(changed_at, state)
),
intervals AS (
  SELECT
    changed_at AS start_time,
    LEAD(changed_at) OVER (ORDER BY changed_at) AS end_time,
    state
  FROM state_changes
)
SELECT
  start_time AS "Start time",
  end_time AS "End time",
  state AS "checkout"
FROM intervals
WHERE end_time IS NOT NULL
ORDER BY start_time;
```

Kết quả là bốn khoảng có đầu và cuối xác định:

| Start | End | checkout |
|---|---|---|
| 03:00 | 03:05 | UP |
| 03:05 | 03:12 | DEGRADED |
| 03:12 | 03:15 | DOWN |
| 03:15 | 03:20 | UNKNOWN |

Khoảng bắt đầu 03:20 **không được đưa vào** vì chưa biết end; việc loại bỏ này là một lựa chọn minh bạch của ví dụ, không phải yêu cầu bắt buộc của State timeline. Trong vận hành thật, có thể xử lý last state theo chính sách **“có hiệu lực cho tới thời điểm được xác nhận gần nhất”**, nhưng phải biết nguồn có bảo đảm không bỏ sót chuyển trạng thái hay không.

### 6.1. Dữ liệu nhiều entity: dùng PARTITION BY và khóa ổn định

Với một bảng thật `service_state_changes(entity_id, changed_at, state)`, nguyên lý tính end time là:

```sql
SELECT
  entity_id,
  changed_at AS start_time,
  LEAD(changed_at) OVER (
    PARTITION BY entity_id
    ORDER BY changed_at
  ) AS end_time,
  state
FROM service_state_changes;
```

Cần bổ sung điều kiện phạm vi, timezone và cách chuyển thành các field/frames phù hợp. Nếu hai events của **cùng entity** có timestamp trùng nhau, phải có khóa thứ tự phụ (ví dụ event sequence) hoặc quy tắc giải quyết xung đột; `ORDER BY changed_at` một mình không bảo đảm đúng thứ tự chuyển đổi khi thời điểm bằng nhau.

**Bẫy lọc time range:** nếu lọc bỏ mọi event trước thời điểm bắt đầu dashboard rồi mới chạy `LEAD()`, trạng thái đang có hiệu lực ngay lúc bắt đầu cửa sổ có thể bị mất. Thường cần lấy **lần chuyển trạng thái cuối cùng trước cận trái**, cộng các chuyển đổi trong khoảng, rồi cắt intervals theo cửa sổ hiển thị. Cách truy vấn cụ thể phụ thuộc database, quy mô và chính sách dữ liệu.

### 6.2. Phân biệt state event với snapshot định kỳ

- **State event:** “lúc 03:05 chuyển sang DEGRADED” → hợp lý để kéo dài đến chuyển đổi tiếp theo nếu event log đáng tin.
- **Snapshot:** “lúc 03:05 quan sát thấy DEGRADED” → chỉ xác nhận tại mốc đó; giữ nguyên đến snapshot tiếp theo là **một giả định**.
- **Heartbeat/health probe:** “lúc 03:05 probe thành công” → không đồng nghĩa toàn bộ đường đi của người dùng đều hoạt động; khi mất probe cần tách **UNKNOWN/NO DATA**.

Thiết kế State timeline có trách nhiệm cần công khai loại dữ liệu gốc và quy tắc kéo dài trạng thái.

## 7. Dùng Prometheus để hiển thị các trạng thái quan sát được

Prometheus đặc biệt phù hợp khi trạng thái đã được instrument dưới dạng **gauge số** hoặc có thể được phân loại bằng một biểu thức rõ ràng. Tuy nhiên nó là hệ thống **lấy mẫu**, không phải kho sự kiện state change toàn diện.

### 7.1. Ví dụ cơ bản với `up`

Trong Grafana Explore, chọn Prometheus và thử query dạng **Range**:

```promql
up{job="checkout"}
```

Trong trạng thái scrape thông thường:

- `1`: lần scrape target **thành công**.
- `0`: lần scrape target **thất bại** nhưng target vẫn được theo dõi.
- **Không có series**: target có thể đã biến mất khỏi discovery, điều kiện nhãn không khớp hoặc không có dữ liệu trong time range.

Cấu hình State timeline có thể dùng **value mappings**:

| Giá trị field | Nhãn hiển thị | Màu minh họa | Ý nghĩa chính xác |
|---:|---|---|---|
| 1 | SCRAPE OK | Xanh | Prometheus lấy được mẫu từ target |
| 0 | SCRAPE FAILED | Đỏ | Prometheus không scrape được target |
| null/không có data | NO DATA hoặc khoảng trống | Trung tính/tách biệt | Chưa có bằng chứng scrape tương ứng |

Tên **SCRAPE OK** an toàn hơn **HEALTHY**, vì target scrape thành công không bảo đảm giao dịch của người dùng thành công. Một service có thể trả HTTP 500 trên request nhưng endpoint `/metrics` vẫn được scrape bình thường.

### 7.2. Nhìn nhiều targets trên một timeline

Một query `up{job="checkout"}` thường có nhiều series khác `instance` hoặc các nhãn khác. State timeline có thể hiển thị **mỗi series/target thành một hàng**, tùy hình dạng data frame và tên hiển thị.

Để người trực đọc được:

1. Giữ nhãn phân biệt target cần theo dõi, ví dụ `instance` hoặc `pod`.
2. Dùng **Display name/field overrides** để hiện tên hàng theo nhãn có thật.
3. Không dùng `sum(up)` rồi gọi đó là trạng thái của từng target; tổng có thể che một target thất bại khi các target khác vẫn bình thường.
4. Nếu muốn trạng thái **toàn service**, phải định nghĩa rõ “còn ít nhất một target sống”, “tất cả targets đều sống” hay “đủ số replicas sẵn sàng”; chúng là các tiêu chí khác nhau.
5. Kiểm tra chính sách khi target biến mất khỏi query, không tự quy **vắng mặt** thành 1.

### 7.3. Độ phân giải có thể che một lần chuyển trạng thái ngắn

Giả sử Prometheus scrape mỗi 15 giây nhưng panel trên khoảng 7 ngày chọn step vài phút. State timeline có thể **không hiện một giai đoạn DOWN ngắn** giữa các mốc đánh giá, tùy biểu thức và cách backend trả kết quả. Ngược lại, một trạng thái `1` có thể kéo dài trên hình do cơ chế lookback/staleness hoặc cách nối các điểm.

Cần kiểm tra:

- **Scrape interval** của nguồn.
- **Query step / Min step / Max data points** của panel.
- **Dashboard time range** và vùng zoom.
- **Lookback/staleness**, khoảng thiếu mẫu và series biến mất.
- Tùy chọn **Merge equal consecutive values** và **Connect null values**.
- Dữ liệu thực trong **Explore** và **Inspect → Data**.

**Một dải kéo dài không phải chứng nhận giám sát liên tục.** Nó là cách hiển thị những điểm/trạng thái đã nhận từ truy vấn và chính sách nối/gộp.

### 7.4. Tạo trạng thái từ một metric số

Giả sử service có metric **tỷ lệ 5xx** đã được tính trong Prometheus:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

Query trả **phần trăm lỗi**, không phải state tự nhiên. Nếu dashboard cần trạng thái rời rạc có thể định nghĩa ngưỡng *minh họa*:

- **OK** khi tỷ lệ 5xx thấp hơn **0,5%**.
- **DEGRADED** khi từ **0,5% đến dưới 2%**.
- **CRITICAL** khi bằng hoặc lớn hơn **2%**.

Trong State timeline, khi nhận **time series số**, Grafana có thể dùng **thresholds** và cách tô màu để tạo vùng trạng thái rời rạc. Nhưng để có **nhãn trạng thái rõ**, phải kiểm tra value mappings/field options và cách panel hiển thị giá trị trong phiên bản đang dùng.

**Không được dùng query này để khẳng định “OK” khi thiếu mẫu số:** không traffic, không có series 5xx hoặc dữ liệu thiếu có thể tạo response rỗng/không xác định. Nếu tiêu chí sản xuất cần trạng thái khỏe dựa trên nhiều SLI, nên tính state ở lớp monitoring có định nghĩa rõ và xử lý thiếu dữ liệu tường minh.

### 7.5. State timeline của sự cố khác alert state timeline

Một dải CRITICAL được tô bởi threshold **không tự tạo alert rule**. Grafana Alerting có evaluation, trạng thái No Data/Error, thời gian chờ, notification policy và quyền riêng. Có thể hiển thị các bản ghi alert state trên State timeline khi có nguồn dữ liệu phù hợp, nhưng phải dùng **lịch sử trạng thái alert thật**, không suy ra rằng đổi màu panel đồng nghĩa một alert đã firing.

## 8. Loki: từ log chuyển trạng thái thành lịch sử trạng thái

Loki lưu các **dòng log có timestamp và labels**. Nếu ứng dụng ghi log mỗi khi một state machine chuyển trạng thái, đó là nguồn rất hữu ích để dựng timeline. Nhưng log thông thường như “request timeout” **không nhất thiết là sự kiện chuyển trạng thái của cả service**.

### 8.1. Ví dụ sự kiện có cấu trúc

Giả sử ứng dụng ghi các dòng JSON:

```json
{"event":"state_transition","service":"checkout","from":"UP","to":"DEGRADED","time":"2026-12-08T03:05:00Z"}
{"event":"state_transition","service":"checkout","from":"DEGRADED","to":"DOWN","time":"2026-12-08T03:12:00Z"}
{"event":"state_transition","service":"checkout","from":"DOWN","to":"UP","time":"2026-12-08T03:20:00Z"}
```

Trong Explore với Loki, một query **minh họa** có thể tìm những sự kiện đã được ghi:

```logql
{service_name="checkout"} | json | event="state_transition"
```

Lưu ý: nhãn `service_name`, trường JSON `event` và schema `to` chỉ hợp lệ nếu thực tế pipeline đã ingest như vậy. LogQL trên dùng để **tìm các dòng event**; nó không tự tính end time, không tự pivot nhiều service và không tự biến log stream thành bảng intervals mà State timeline cần.

### 8.2. Pipeline đúng để tạo timeline từ events

```mermaid
flowchart LR
    A["Ứng dụng phát state_transition"] --> B["Collector / Loki"]
    B --> C["LogQL: tìm events đúng entity & time"]
    C --> D["Parse timestamp, entity, new_state"]
    D --> E["Sắp xếp + xác định next event / end time"]
    E --> F["Bảng/frames interval hợp lệ"]
    F --> G["Grafana State timeline"]
    G --> H["Data link: xem log và trace quanh lúc chuyển"]
```

Bước chuyển **events → intervals** có thể thực hiện ở backend truy vấn khác, trong pipeline chuẩn hóa hoặc bằng transformation khi khả năng phiên bản/plugin thực sự đáp ứng. Không giả định mọi query LogQL thô đều đủ để dựng liên tục từ event log.

**Các bẫy cần giải quyết:**

- **Thiếu lần chuyển trạng thái trước cận trái** khiến không biết state đầu khoảng.
- Events **đến muộn hoặc đảo thứ tự** gây khoảng âm/chồng.
- Một event ghi lặp bởi collector khiến có nhiều transition trùng.
- Khác nhau giữa **event time** trong JSON và timestamp do Loki lưu.
- Một log event bị mất khiến trạng thái có thể bị kéo dài sai đến lần chuyển sau.
- Không có bảo đảm rằng mỗi lỗi request làm service đổi sang trạng thái DOWN.

### 8.3. Không suy diễn liên tục từ việc “không có log lỗi”

Query:

```logql
{service_name="checkout"} |= "error"
```

chỉ trả các **dòng log khớp từ khóa**, không mô tả service đang ở trạng thái UP giữa hai dòng lỗi. Thiếu log lỗi có thể là bình thường, nhưng cũng có thể do collector mất kết nối hoặc log hết retention.

Nếu mục tiêu là **tốc độ xuất hiện log lỗi**, dùng LogQL metric query như `rate()` hoặc `count_over_time()` và **Time series**. Chỉ phân loại thành trạng thái liên tục khi có quy tắc về cửa sổ, điều kiện và mức độ tin cậy.

## 9. Tempo: traces và spans không mặc định là trạng thái dịch vụ liên tục

Tempo lưu trace của từng request; span có start/end time, duration, name và attributes. Vì vậy về mặt thời gian, mỗi span cũng là **một khoảng**. Tuy nhiên **ý nghĩa của khoảng span khác khoảng trạng thái dịch vụ**.

Ví dụ:

```text
Trace 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay     [---------------- 420 ms ----------------]
  inventory reserve      [--- 45 ms ---]
  payment authorize            [----------- 260 ms -----------]
    db query                         [-- 35 ms --]
```

Nếu mục tiêu là **“request này chậm ở đâu?”**, dùng **Trace view** sẽ giữ quan hệ cha–con và ngữ cảnh spans. Dùng State timeline để vẽ cùng các spans như một trạng thái `UP` của service là không có cơ sở.

Lý do:

- Trace có thể bị **sampling**, không bao phủ mọi request.
- Một request có nhiều spans và nhiều service, không có khái niệm mỗi thời điểm chỉ một state của cả hệ thống.
- Span status `ERROR` không tự đồng nghĩa dịch vụ DOWN cho mọi request đang diễn ra.
- Retention/tenant và instrumentation có thể tạo khoảng thiếu hoàn toàn khác với outage.

Nếu cần một **State timeline của rollout, deployment hoặc health dựa trên traces**, hãy tạo/thu thập một **metric hoặc state event có định nghĩa rõ** từ pipeline tương thích, nêu mức sampling và giới hạn, rồi kiểm chứng tính đầy đủ. Liên kết từ một dải `DEGRADED` sang **Loki logs và Tempo trace** để điều tra request cụ thể thường hữu ích hơn việc ép spans thành state của service.

## 10. Các tùy chọn State timeline quan trọng trong Grafana

Trong panel editor, chọn visualization **State timeline** và kiểm tra những tùy chọn được phiên bản đang dùng hỗ trợ. Tên menu/khả năng có thể khác nhau theo phiên bản, data source và plugin.

### 10.1. Merge equal consecutive values

Khi bật **Merge equal consecutive values**, các state giống nhau liên tiếp có thể được gộp thành một vùng kéo dài. Ví dụ:

| Time | checkout |
|---|---|
| 10:00 | UP |
| 10:01 | UP |
| 10:02 | UP |
| 10:03 | DOWN |

Kết quả mong muốn:

- 10:00–10:03: một vùng **UP**.
- Từ 10:03: vùng **DOWN** cho đến khi có ranh giới được biết.

**Lợi ích:** timeline gọn, nhìn rõ thời lượng các trạng thái.

**Rủi ro:** người xem không còn thấy trực tiếp có bao nhiêu mẫu/heartbeat đã chứng minh vùng UP ấy. Nếu số lần kiểm tra rất quan trọng, dùng thêm **Status history, Table, metric số mẫu hoặc data quality panel**. Gộp bằng nhau là lựa chọn hiển thị, không thay thế việc xác minh tính liên tục ở backend.

### 10.2. Show values và độ dễ đọc

Tùy chọn **Show values** thường có các cách thể hiện như Auto/Always/Never:

- **Auto:** hiện nhãn khi vùng đủ rộng.
- **Always:** cố hiện nhãn trong các vùng, nhưng có thể chật/khó đọc khi chuyển đổi liên tục.
- **Never:** ẩn chữ trong dải; khi đó cần legend, tooltip và mapping rõ.

Khi điều tra một lỗi kéo dài vài giây trên timeline vài ngày, chữ trong vùng có thể không hiện vì vùng quá hẹp. Dùng **zoom time range và hover tooltip** để đọc, không coi vùng không có chữ là không có state.

### 10.3. Row height, Page size và thứ tự entity

- **Row height:** điều chỉnh độ dày dải theo tỷ lệ của hàng.
- **Page size/pagination:** có thể giới hạn số series/hàng hiển thị mỗi trang.
- **Display name:** giúp tên entity rõ nghĩa hơn, ví dụ `checkout / prod / pod-a`.
- **Field overrides:** áp đặt màu/nhãn cho đúng field hoặc nhóm series.
- **Legend/tooltip:** trình bày state label, màu và giá trị thực theo khả năng UI.

Một panel có 300 pod dễ trở nên khó đọc. Nên nhóm/lọc theo service, cluster, namespace, owner hoặc dùng **drill-down**. Chú ý: nếu panel có pagination, **một trang không chứa toàn bộ entities**; không được kết luận “không có pod DOWN” chỉ vì những hàng DOWN nằm ở trang khác hoặc bị lọc khỏi query.

### 10.4. Connect null values và Disconnect values

Tùy chọn **Connect null values** có thể cho phép không nối, nối hoặc chỉ nối khoảng trống nhỏ hơn một ngưỡng; **Disconnect values** có thể tạo ranh giới đứt đoạn theo điều kiện thời gian, tùy phiên bản.

Đây là nhóm tùy chọn có tác động **lớn đến sự tin cậy** của timeline:

| Cấu hình | Hình ảnh có thể xuất hiện | Nguy cơ |
|---|---|---|
| **Không nối null** | Khoảng thiếu được giữ rõ | Dễ nhận biết mất dữ liệu nhưng cần giải thích vì sao |
| **Luôn nối null** | Một dải kéo qua khoảng thiếu | Có thể tạo ấn tượng trạng thái đã được xác nhận liên tục |
| **Nối null với threshold thời gian** | Chỉ lấp gap ngắn theo quy tắc | Cần giải thích tại sao gap ngắn được phép bỏ qua |
| **Disconnect theo khoảng thời gian** | Ngắt dải khi sự gián đoạn quá lớn | Hữu ích với dữ liệu đo định kỳ nhưng cần kiểm chứng giá trị ngưỡng |

**Khuyến nghị vận hành:** với health/availability, nên **giữ khoảng thiếu có thể nhận ra** hoặc có chính sách tối đa độ tươi (freshness/TTL) rất rõ. Không chọn “Always connect” chỉ để panel trông đẹp, vì có thể che mất outage của telemetry pipeline.

### 10.5. Value mappings, thresholds và Color scheme

Có thể có state **string, number hoặc boolean**:

- String `UP` → hiển thị “Hoạt động”, màu xanh.
- String `DEGRADED` → “Suy giảm”, màu cam.
- String `DOWN` → “Mất phục vụ”, màu đỏ.
- Number `1`/`0` → “Scrape OK”/“Scrape failed” trong trường hợp Prometheus `up`.
- Boolean `true`/`false` → map theo **ý nghĩa thực của field**, không tự coi true là healthy.

Các cơ chế tùy chọn:

1. **Value mappings:** ánh xạ giá trị cụ thể, khoảng giá trị, regex hoặc special value sang nhãn/màu khi UI hỗ trợ.
2. **Thresholds:** biến dải giá trị số thành các mức màu/phân vùng rõ ràng.
3. **Color scheme:** quy định cách panel lấy màu (từ mapping, bảng màu hoặc thresholds theo khả năng phiên bản).
4. **Field overrides:** tùy chỉnh riêng từng entity/series khi các state có nghĩa khác nhau.

**Không dựa duy nhất vào màu.** Cần nhãn, tooltip hoặc legend, và thống nhất một màu cho một state trên toàn dashboard. Nếu dùng thresholds để tạo `OK/DEGRADED/CRITICAL` từ metric số, phải ghi rõ ngưỡng, cửa sổ tính và xử lý No Data.

### 10.6. Một ví dụ mapping cho health state

| State gốc | Display text | Màu minh họa | Điều kiện áp dụng |
|---|---|---|---|
| `UP` | Đang hoạt động | Xanh | Có state event/metric xác nhận |
| `DEGRADED` | Suy giảm | Cam | Theo tiêu chí chất lượng đã định nghĩa |
| `DOWN` | Không phục vụ | Đỏ | Theo health/availability check rõ nghĩa |
| `MAINTENANCE` | Bảo trì | Xanh lam hoặc tím | Theo lịch/quy trình bảo trì chính thức |
| `UNKNOWN` | Chưa xác định | Xám | Không đủ bằng chứng để kết luận |
| `null` | Khoảng thiếu | Khoảng trống/kiểu riêng | Không tự gán thành UP |

Màu trên là **quy ước minh họa**; nên tuân thủ quy tắc thiết kế/màu hiện có của tổ chức. Việc state chuyển đỏ trong panel **không tự gửi cảnh báo**; Alerting là cấu hình khác.

## 11. Những lỗi dữ liệu có thể tạo timeline sai mà vẫn trông hợp lý

### 11.1. Nhầm một sample với một interval được bảo đảm

Nếu prometheus scrape lúc 10:00 và 10:10 đều có `up=1` nhưng **mất toàn bộ scrape giữa hai mốc**, nối thành dải xanh 10 phút che mất khoảng không quan sát.

**Kiểm tra:** scrape interval, series count, khoảng cách timestamps, staleness, Connect null values và biến dashboard. Không đưa “UP 10 phút liên tục” vào báo cáo khi chỉ xác nhận được hai mẫu.

### 11.2. Thiếu state đầu khoảng

Khi chọn time range 10:00–11:00, state cuối cùng trước cận trái có thể bắt đầu lúc 09:45. Nếu query chỉ lấy transitions có timestamp **sau 10:00**, timeline có thể bị trống 10:00–10:20 dù state thực tế đã có hiệu lực từ trước.

**Giải pháp:** với event-sourced states, lấy **latest transition trước cận trái** một cách có kiểm soát và cắt interval theo time range; không kéo một event cũ vô hạn khi không có bằng chứng nó còn hiệu lực.

### 11.3. Event đến muộn, trùng hoặc đảo thứ tự

- **Out of order:** thời gian ingest không phải event time; cần sắp theo thời gian sự kiện và khóa thứ tự.
- **Duplicate events:** một lần chuyển bị ghi hai lần, có thể tạo đoạn 0 giây hoặc thừa dải.
- **Overlapping intervals:** hai trạng thái mâu thuẫn trên cùng entity, cần quy tắc giải quyết.
- **Missing transition:** dải trước bị kéo dài quá mức, không thể phát hiện chỉ bằng màu.
- **Clock skew:** các máy ghi thời gian lệch nhau khiến state của service và deployment không căn khớp.

Không nên dùng Join by field để ghép hai chuỗi có time không đồng nhất rồi tự thay `null` bằng trạng thái cũ mà chưa có quy tắc đảm bảo.

### 11.4. Một entity có nhiều nguồn định nghĩa trạng thái

Service có thể có:

- Kubernetes pod readiness.
- Prometheus scrape status.
- Synthetic HTTP probe từ ngoài cluster.
- Error ratio theo requests thực tế.
- Circuit breaker state.

Những giá trị đó không thay thế cho nhau. Nếu một hàng tên `checkout health` được tạo từ `up`, hãy ghi **“scrape status”**; nếu được tạo từ SLI thật, ghi công thức và phạm vi. Trộn các nguồn mà không có thứ tự ưu tiên có thể sinh những trạng thái không thể giải thích.

### 11.5. Cắt khoảng tại ranh giới time range

Một khoảng `DOWN` bắt đầu trước khi dashboard mở có thể chỉ hiển thị phần giao với khoảng đang xem. **Độ dài dải trên panel** lúc đó là thời lượng **nằm trong cửa sổ** chứ không nhất thiết bằng **toàn bộ thời lượng sự cố**.

Muốn báo cáo MTTR/downtime, cần đọc các mốc thực của event/interval, xác định phạm vi đo, policy bảo trì, mức độ đầy đủ và cách cắt khoảng. Không ước lượng chính xác phút từ chiều rộng pixel khi có nguồn timestamp để tính.

## 12. Kiểm tra bằng Explore và Inspect khi State timeline không như mong đợi

Một quy trình gỡ lỗi nên đi từ kết quả query đến cách vẽ.

### Bước 1 — Xác nhận câu hỏi và định nghĩa state

Trước khi mở editor, hãy viết:

- Đang theo dõi **đối tượng nào**?
- State nghĩa là gì và ai/cái gì quyết định state?
- Đây là **transition events** hay **snapshot/probe samples**?
- Khoảng thiếu dữ liệu sẽ hiển thị ra sao?
- Người trực cần biết **thời lượng liên tục**, số lần đổi hay phân bố trạng thái?

Không có những câu trả lời này, cùng một biểu đồ có thể được đọc thành nhiều kết luận mâu thuẫn.

### Bước 2 — Kiểm tra query gốc trong Explore

Với Prometheus, bắt đầu:

```promql
up{job="checkout"}
```

Chọn range query và mốc thời gian có dữ liệu. Với Loki, truy vấn event log có structured field; với Tempo, mở một trace cụ thể chỉ để bổ sung bằng chứng chứ không dùng làm bản ghi health.

Xem:

- Query có lỗi không? Data source và tenant có đúng không?
- Timestamp và nhãn entity có thật không?
- Có các điểm null hoặc thiếu mẫu không?
- Khoảng quan sát có đủ lớn để thấy một lần chuyển đổi không?

### Bước 3 — Inspect → Query / Query inspector

Ở panel, mở **Inspect → Query** hoặc chức năng tương ứng của phiên bản và so với Explore:

- Ref IDs, data source UID, query text.
- Macro/variables sau nội suy (nếu công cụ cung cấp), ví dụ `$service`.
- Time range, query mode, step/interval và max data points.
- Response, lỗi, thời gian thực thi.
- Số series hoặc labels bị lọc mất.

Một query chạy Range trên 1 giờ có thể khác kết quả Instant query hiện thời. Nếu dashboard dùng biến service còn Explore dùng label cố định, không thể coi là hai phép kiểm thử tương đương.

### Bước 4 — Inspect → Data và kiểm tra transformations

Cần xem **data frames thực sự được truyền đến visualization**:

1. Có field **time** hợp lệ không?
2. Có **state value** kiểu string/number/boolean không?
3. Có cột **End time** không; start/end có hợp lệ không?
4. Có hàng/field nào là null?
5. Entity được tách thành các series/hàng đúng không?
6. Các timestamps có được sắp xếp và cùng timezone không?
7. Transformations có làm mất field hoặc trùng hàng không?

Nếu nguồn trả bảng dạng long với `entity, timestamp, state`, phải kiểm tra transformation **Partition by values / pivot** hoặc cách tái cấu trúc tương thích; đừng giả định table data source tự sinh đúng timeline.

### Bước 5 — So biểu đồ với bảng interval

Dùng **Table** hoặc kết quả query gốc để lập một bảng:

| Entity | Start | End | State | Expected duration |
|---|---|---|---|---|
| checkout | 10:00 | 10:05 | UP | 5 phút |
| checkout | 10:05 | 10:12 | DEGRADED | 7 phút |
| checkout | 10:12 | 10:15 | DOWN | 3 phút |

So các ranh giới và dải màu với bảng. Nếu một dải DOWN kéo đến 10:20 dù bảng chỉ kết thúc 10:15, cần xem field End time, chuyển đổi/null và Connect null values.

### Bước 6 — Thử các tùy chọn hiển thị một cách có kiểm soát

- Bật/tắt **Merge equal consecutive values** để xem hệ thống đang gộp gì.
- Đổi **Connect null values** để kiểm tra gap có bị ẩn không; chọn phương án theo chính sách.
- Tăng độ rộng thời gian hoặc zoom vào một transition ngắn.
- Xem **value mappings**, thresholds và color scheme.
- Đọc tooltip ở mốc đầu/cuối, không chỉ nhìn màu.
- Kiểm tra khi chuyển time range tuyệt đối/tương đối.

Chỉ thay một nhóm cấu hình mỗi lần để xác định nguyên nhân.

## 13. Ví dụ dashboard điều tra sự cố checkout

Giả sử từ 10:00 đến 10:40 có các quan sát:

- `checkout` chuyển `UP → DEGRADED` lúc 10:05, `DEGRADED → DOWN` lúc 10:12, trở lại `UP` lúc 10:20.
- `payment` giữ trạng thái `UP` đến 10:14 rồi chuyển `WARNING`.
- Prometheus cho thấy error ratio 5xx tăng cùng giai đoạn.
- Loki có log `payment gateway timeout` lúc 10:11 và log có `trace_id`.
- Tempo giữ lại một trace của request lỗi.

Bố cục gợi ý:

```mermaid
flowchart TB
    D["Dashboard: Checkout incident"] --> S["State timeline:\nservice state theo khoảng"]
    D --> M["Time series:\nRPS, error ratio, p95 latency"]
    D --> T["Table:\ntransitions và duration"]
    S --> L["Loki Explore:\nlog quanh transition"]
    M --> L
    L --> R["Tempo Trace:\nrequest cụ thể"]
```

Cách đọc:

1. **State timeline** giúp biết dịch vụ được phân loại DOWN từ 10:12 đến 10:20 (nếu dữ liệu state events xác nhận).
2. **Time series** giúp đo tỷ lệ lỗi và latency, không dựa vào tên/màu state để suy ra mức lỗi.
3. **Table** giúp kiểm chứng event time, end time và thời lượng 8 phút của interval DOWN, nếu dữ liệu đầy đủ.
4. **Loki/Tempo** giúp tìm dấu vết liên quan, nhưng không mặc định một log timeout hoặc một trace lỗi là nguyên nhân duy nhất.
5. Khi có khoảng thiếu telemetry, State timeline cần hiển thị **UNKNOWN/gap** theo chính sách, không vẽ đoạn xanh nối qua.

### 13.1. Data links và variables

- Truyền `service`, `environment`, `namespace` và khoảng thời gian sang Explore/Loki đúng nhãn thực.
- Prometheus có thể dùng `service` trong khi Loki dùng `service_name`, Tempo có `resource.service.name`; cần **ánh xạ rõ**, không chờ Grafana tự đoán.
- Nếu link tới trace ID, chỉ mở được trace còn trong retention và user có quyền tương ứng.
- Khi link từ một đoạn trạng thái, nên thu hẹp time range quanh transition/interval với khoảng đệm phù hợp để xem cả log trước và sau sự kiện.
- Không nhúng token/credential vào URL link hoặc dashboard JSON.

### 13.2. Quyền truy cập và provisioning

Cấu hình State timeline là một phần dashboard/panel. Khi đưa vào vận hành:

- Xác minh quyền folder/dashboard, quyền query data sources và tenant.
- Nếu dashboard quản lý bằng **provisioning/GitOps**, lưu query, transformations, value mappings, thresholds, color scheme, UID và panel links trong nguồn cấu hình chính.
- Test lại sau triển khai: tên entity có đổi do labels mới? UID data source có hợp lệ? Không bị mất mappings hay đổi chính sách null?
- Lưu mô tả state và chủ sở hữu quy tắc phân loại. Nếu có thay đổi semantics của state, review cùng người dùng mục tiêu thay vì chỉ đổi màu.
- Một trạng thái DOWN được vẽ đỏ **không tạo alert rule**; nếu cần thông báo, thiết kế Grafana Alerting riêng với chính sách No Data/Error.

## 14. Bài thực hành: dựng State timeline và kiểm chứng khoảng trạng thái

### Điều kiện

Có Grafana và ít nhất một data source hợp lệ. Có thể làm phần A với bảng trạng thái từ nguồn SQL tương thích hoặc một nguồn thử có thể tạo data frame có thời gian và string state; phần B dùng Prometheus, phần C dùng Loki/Tempo nếu hạ tầng đã có. Không thay đổi dữ liệu production để tạo sự cố.

### Phần A — Dựng timeline từ state events đã biết

1. Chuẩn bị một bảng có các mốc chuyển trạng thái cho `checkout`: 10:00 UP, 10:05 DEGRADED, 10:12 DOWN, 10:15 UNKNOWN, 10:20 UP.
2. Chuyển thành một bảng có **Time và state**, hoặc **Start time/End time và state**, theo format được State timeline hỗ trợ.
3. Trong **Explore**, chạy query nguồn, xem bảng và các field types.
4. Tạo **State timeline** panel, đặt tên “Checkout service state — observed transitions”.
5. Đặt value mappings, màu và Show values; xác minh đoạn 10:05–10:12 kéo dài **7 phút**, đoạn 10:12–10:15 kéo dài **3 phút**.
6. Bật/tắt **Merge equal consecutive values** bằng cách thêm một vài bản ghi UP liền nhau trong nguồn thử; quan sát thay đổi số dải.
7. Tạo một khoảng null hoặc một gap explicit 10:15–10:20; kiểm tra cấu hình Connect null values và giải thích vì sao không thể tự coi khoảng đó là UP/DOWN.
8. Mở **Inspect → Data**, đối chiếu bảng nguồn, kiểm tra start/end và labels.

**Lưu ý:** nếu dùng bảng SQL ở mục 6, đoạn cuối không có end time được loại khỏi ví dụ query, vì vậy cần bổ sung end time **có căn cứ** hoặc ghi rõ phần chưa quan sát. Không tự điền “NOW()” và gọi phần đó là downtime đã xác minh.

### Phần B — Dùng Prometheus để kiểm tra scrape status

1. Trong Explore, chọn Prometheus và chạy `up{job="checkout"}` sau khi thay `job` đúng môi trường thực.
2. Tạo State timeline cho các series/instances, map **1 = SCRAPE OK**, **0 = SCRAPE FAILED**.
3. Ghi scrape interval và query step. Quan sát các vùng liên tục và những lần đổi 1/0.
4. Thử một khoảng time range có dữ liệu thưa hoặc target biến mất (nếu lab có), so kết quả trong Inspect/Data và cách panel biểu diễn.
5. Giải thích vì sao trạng thái SCRAPE OK không bảo đảm tỷ lệ HTTP 5xx thấp, và vì sao mất series không phải là UP.
6. Nếu có metric dịch vụ và quyền phù hợp, thử tạo các trạng thái theo ngưỡng error ratio với định nghĩa minh họa; kiểm tra trường hợp zero traffic/No Data.

### Phần C — Từ Loki event đến trạng thái, dùng Tempo để điều tra

1. Nếu ứng dụng đã ghi sự kiện `state_transition`, tìm trong Loki bằng LogQL tương ứng và kiểm tra timestamp/field.
2. Ghi lại điều kiện cần để sắp thứ tự và tính end time; nêu việc phải lấy transition trước cận trái.
3. Nếu hiện có pipeline/table trả intervals, đưa nó vào State timeline và so với log events.
4. Nếu log có trace ID hợp lệ, mở trace trong Tempo để xem request liên quan.
5. Giải thích vì sao spans của trace không phải health intervals của cả service, đặc biệt khi sampling hoạt động.

### Phần D — Kiểm thử bằng người trực và lưu dashboard

1. Đặt **hai hoặc ba entity** trong cùng panel, xác minh hàng và màu không bị nhầm.
2. Đổi biến service/environment và kiểm tra tên hàng, time range, transformations.
3. So sánh **State timeline** với **Status history** trên cùng dữ liệu khi môi trường hỗ trợ; mô tả khác biệt giữa gộp liên tiếp và ô cho từng mẫu.
4. Tạo data link/drill-down từ State timeline sang Explore/logs/trace theo quyền được cấp.
5. **Save** dashboard, reload; đọc lại query, mappings, null policy, field overrides và data links.
6. Nếu provisioning được dùng, kiểm tra bản triển khai giữ nguyên hành vi và user mục tiêu có thể xem.

### Phiếu nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| **AC-01** | Phân biệt State timeline (khoảng kéo dài) với Status history (từng mẫu/ô) |
| **AC-02** | Nhận ra hai dạng dữ liệu Time + states hoặc Start/End + states, với field types hợp lệ |
| **AC-03** | Đọc đúng ranh giới và thời lượng của ít nhất hai intervals có end time xác định |
| **AC-04** | Giải thích được khi nào Merge equal consecutive values có ích và khi nào che mật độ mẫu |
| **AC-05** | Kiểm chứng null, unknown, mất series và query error không bị biến thành “UP” giả |
| **AC-06** | Value mappings và màu tương ứng định nghĩa state thật, không suy luận true/1 luôn healthy |
| **AC-07** | Khi dùng Prometheus `up`, nói đúng đây là scrape status, không tự suy ra availability người dùng |
| **AC-08** | Khi dùng Loki/Tempo, tách event log và spans khỏi state intervals đã được chứng minh |
| **AC-09** | Kiểm tra được Query inspector, Inspect → Data, time range, labels và transformations |
| **AC-10** | Sau Save/readback, dashboard giữ mappings, gaps, overrides, link và quyền xem phù hợp |

## 15. Checklist trước khi bàn giao một State timeline

- [ ] Mỗi hàng biểu diễn đúng **một entity/đối tượng** với tên rõ nghĩa.
- [ ] Định nghĩa từng state và **nguồn tạo state** được ghi trong panel description hoặc tài liệu vận hành.
- [ ] Đã xác định dữ liệu là **transition events** hay **snapshots/probes định kỳ**.
- [ ] Bảng có timestamp thực, timezone rõ và có field state kiểu hợp lệ.
- [ ] Với intervals, mọi Start/End đúng thứ tự, không chồng mâu thuẫn và xử lý hợp lý cận time range.
- [ ] Có chính sách cho **state đầu cửa sổ, state cuối chưa biết end, trạng thái UNKNOWN**.
- [ ] Đã phân biệt **null/No Data** với UP/DOWN; không nối qua mất mẫu vô hạn.
- [ ] **Merge equal consecutive values** được chọn có lý do; không dùng dải dài để khẳng định số lần probe thành công.
- [ ] Đã kiểm tra **Connect null values/Disconnect values** theo cadence và dữ liệu thực.
- [ ] **Value mappings/thresholds/màu** rõ ràng, nhất quán và không chỉ dựa vào màu.
- [ ] Dải ngắn có thể đọc qua **zoom và tooltip**, Show values không gây quá tải chữ.
- [ ] Khi có nhiều entity, đã kiểm tra **pagination/filter** không che các hàng quan trọng.
- [ ] Đã đối chiếu ít nhất một transition với **Explore, Query inspector, Inspect → Data**.
- [ ] Nếu dùng Loki/Tempo, không gọi log line/span là trạng thái dịch vụ liên tục nếu chưa được mô hình hóa.
- [ ] Links sang metrics/logs/traces giữ đúng service/time range và không lộ secret.
- [ ] Dashboard được Save, reload, kiểm tra **quyền truy cập, data source UID và provisioning**.

## 16. Câu hỏi tự kiểm tra

1. Chiều dài dải trên State timeline đại diện điều gì? Có phải độ lớn của metric không?
2. Vì sao State timeline phù hợp với `UP → DEGRADED → DOWN` hơn Time series nếu mục tiêu là thời gian duy trì trạng thái?
3. Cột Start time và End time khác gì với một bảng chỉ có timestamp chuyển state?
4. Khi event cuối trong khoảng không có event kế tiếp, có thể khẳng định trạng thái đó kéo dài đến hiện tại không?
5. Vì sao cần lần chuyển trạng thái **trước cận trái** khi query event log trong một time range?
6. Khác nhau giữa `UNKNOWN` tường minh và một field `null` là gì?
7. Merge equal consecutive values thay đổi dữ liệu gốc hay chỉ cách vùng trạng thái được hiển thị?
8. Khi nào Status history cho biết mật độ lấy mẫu tốt hơn State timeline?
9. Vì sao `up=1` trong Prometheus nên được đặt nhãn “scrape OK” thay vì mặc định “dịch vụ khỏe”?
10. Nếu một target biến mất khỏi service discovery, việc không có `up` có tương đương `up=0` không?
11. Khi log Loki có các sự kiện state_transition, bước gì cần làm để biến events thành khoảng có end time?
12. Tại sao một span trong Tempo có start/end không tự là trạng thái health của dịch vụ?
13. Điều gì xảy ra khi Connect null values luôn bật trên một đoạn mất dữ liệu thu thập kéo dài?
14. Khi hai events của cùng entity cùng timestamp, cần thêm điều kiện gì để xác định state nào có hiệu lực?
15. Vì sao một dải DOWN kéo dài 8 phút trên cửa sổ hiện tại chưa chắc là thời gian downtime của cả incident?
16. Một dải màu đỏ trong State timeline có tự tạo Grafana Alerting rule hay không?
17. Nếu dashboard dùng variables và provisioning, các thuộc tính nào phải được readback sau triển khai?

## Ghi nhớ

**State timeline phù hợp khi dữ liệu biểu diễn các trạng thái rời rạc kéo dài qua thời gian**, với entity, start/end hoặc chuỗi timestamp chuyển trạng thái có ý nghĩa rõ ràng. Grafana có thể gộp những trạng thái bằng nhau liền kề để thể hiện một dải liên tục; điều đó giúp nhìn thấy **khoảng kéo dài**, nhưng **không tự chứng minh dữ liệu nguồn liên tục và đầy đủ**.

Hãy kiểm chứng theo chuỗi **nguồn state → query → data frames/intervals → transformations → value mappings/thresholds → State timeline**. Giữ ranh giới, null và UNKNOWN minh bạch; đối chiếu với **Prometheus metrics, Loki events và Tempo traces** khi điều tra. Một timeline tốt giúp người trực biết trạng thái **nào, từ khi nào, đến khi nào, bằng chứng nào xác nhận**, chứ không chỉ nhìn một dải màu.

## Tài liệu tham khảo

- [Grafana Docs — State timeline](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/state-timeline/): định dạng dữ liệu một/hai cột thời gian; merge, null handling, labels, thresholds và cấu hình panel.
- [Grafana Labs — Read states over time](https://grafana.com/docs/learning-paths/explore-distribution-and-status-over-time/read-states-over-time/): phân biệt cách đọc State timeline và Status history.
