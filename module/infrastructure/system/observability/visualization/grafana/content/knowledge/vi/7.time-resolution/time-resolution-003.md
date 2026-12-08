# Điều chỉnh tự làm mới theo độ mới thực tế của dữ liệu

## 1. Mục tiêu của bài học

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc các nguồn tương thích. Các dashboard đó có thể dùng Explore, panels, variables, transformations và liên kết giữa các tín hiệu để điều tra sự cố hệ thống. Trong chương **Thời gian và độ phân giải**, một quyết định vận hành quan trọng là **chọn chu kỳ tự làm mới (auto-refresh) theo tốc độ dữ liệu thật sự xuất hiện**, thay vì mặc định làm mới càng nhiều càng tốt.

Một dashboard đang mở với `Refresh = 5s` **không có nghĩa** số liệu bên dưới được cập nhật mỗi 5 giây. Nếu Prometheus scrape mỗi 30 giây, metrics phải đi qua remote-write mất thêm 45 giây và một panel sử dụng kết quả cache trong 30 giây, phần lớn các lượt refresh có thể trả lại các mẫu cũ. Ngược lại, chọn `Refresh = 10m` cho dashboard phục vụ điều tra sự cố cần phản ứng trong vài chục giây sẽ gây chậm nhận biết ngay cả khi dữ liệu đã đến.

Sau khi học xong, bạn có thể:

1. Phân biệt **chu kỳ thu thập, trễ ingest, độ mới của mẫu, bước truy vấn, cửa sổ tính toán và chu kỳ refresh**.
2. Đo gần đúng độ mới ở từng datasource, không suy diễn từ cảm giác “đồ thị có chuyển động”.
3. Chọn khoảng tự làm mới hợp lý cho dashboard Prometheus, Loki, Tempo dựa trên **nhu cầu vận hành, độ trễ quan sát được và chi phí truy vấn**.
4. Biết lúc nào nên điều chỉnh **time range kết thúc ở quá khứ** (ví dụ `now-2m`) để tránh diễn giải sai dữ liệu đến muộn.
5. Kiểm chứng lựa chọn bằng Explore/Inspect, biểu đồ thời gian và số liệu thực; phân biệt tự làm mới của dashboard với **Grafana-managed alerting**.

> Giao diện Grafana, danh sách refresh intervals và giới hạn nhỏ nhất có thể thay đổi theo phiên bản hoặc chính sách quản trị. Tên tính năng trong bài được dùng theo ý nghĩa; chỉ dùng khoảng refresh mà phiên Grafana của bạn cho phép.

## 2. Sáu khái niệm thời gian cần tách biệt

Để trả lời “khi nào có dữ liệu mới trên dashboard?”, trước hết cần hiểu mỗi khâu có đồng hồ của nó:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Chu kỳ tạo mẫu hoặc sự kiện** | Ứng dụng xuất số liệu, ghi log hoặc tạo spans với tần suất nào | Request bất kỳ lúc nào; worker cập nhật gauge theo sự kiện |
| **Chu kỳ thu thập (scrape/poll)** | Collector/backend đọc số liệu định kỳ | Prometheus scrape một target mỗi 30s |
| **Độ trễ pipeline / ingest** | Thời gian từ lúc có phép đo hoặc sự kiện đến lúc backend cho phép truy vấn thấy nó | Remote-write, queue, batch export, indexing làm chậm 20–90s |
| **Bước truy vấn (step/resolution)** | Khoảng cách giữa các điểm được backend tính cho một range query | Prometheus range query step 15s, 1m hoặc 5m |
| **Cửa sổ tính toán (range window)** | Phạm vi mẫu lịch sử dùng để tính một điểm, ví dụ `rate(...[5m])` | Một giá trị rate tại 12:10 dựa trên mẫu của 5 phút trước |
| **Chu kỳ auto-refresh** | Khoảng thời gian dashboard yêu cầu cập nhật dữ liệu khi mở và hoạt động | Trình duyệt yêu cầu refresh mỗi 30s hoặc 1m |

**Độ mới (freshness)** có thể được hiểu là **khoảng cách từ thời gian hiện tại tới timestamp mới nhất của phép đo phù hợp đã truy vấn được**. Tuy nhiên, mẫu được scrape gần đây không nhất thiết có nghĩa công việc nghiệp vụ mới diễn ra: một counter `http_requests_total` vẫn được scrape đều khi không có request mới; log có thể không xuất hiện đơn giản vì không có sự kiện.

Ba nhận định quan trọng:

- **Scrape thường xuyên hơn không bảo đảm ingest nhanh hơn:** dữ liệu có thể nằm trong queue hoặc mất thời gian truyền đến backend.
- **Refresh thường xuyên hơn không làm nguồn sinh mẫu mới:** cùng một tập điểm có thể được truy vấn nhiều lần, tiêu tốn tài nguyên nhưng không thêm thông tin.
- **Giảm step không thể tạo độ chi tiết thật ngoài dữ liệu nguồn:** một series có mẫu mỗi 60 giây không tự xuất hiện biến thiên thật ở từng giây khi bạn giảm bước query xuống 1 giây.

### 2.1. Dòng thời gian của một mẫu

Giả sử một metric có phép đo lúc 12:00:00, Prometheus scrape lúc 12:00:20, hệ thống remote-write/indexing làm cho mẫu có thể truy vấn lúc 12:01:05. Browser tự refresh ở 12:01:00 rồi 12:01:30:

```mermaid
flowchart LR
    A["Đo tại ứng dụng lúc 12:00:00"] --> B["Prometheus scrape lúc 12:00:20"]
    B --> C["Backend có mẫu lúc 12:01:05"]
    C --> D["Grafana lấy mẫu lúc 12:01:30"]
```

Ở 12:01:00, dù dashboard đã refresh, backend vẫn chưa có mẫu đó. Ở 12:01:30, dashboard mới nhìn thấy nó. **Thời điểm phát sinh sự kiện**, **thời điểm backend nhận** và **thời điểm dashboard vẽ** là ba mốc khác nhau. Thay Refresh từ 30s xuống 5s chỉ giảm phần thời gian chờ *sau khi* backend có dữ liệu; không xóa độ trễ 65s trước đó.

## 3. Độ mới của dữ liệu không đồng nghĩa với thời gian hiện tại trên trục X

Một time series panel có thể chạy đến điểm “Now” trên trục X nhưng thực tế điểm cuối cùng chỉ ở cách hiện tại vài phút. Grafana có thể vẽ trục thời gian bao gồm phần chưa có dữ liệu hoặc nối các điểm; sự liên tục của đường không chứng minh điểm mới đã đến.

Cần phân biệt ba đồng hồ:

| Đồng hồ | Bạn biết được gì? | Không suy ra được gì? |
| --- | --- | --- |
| **Event time** | Thời điểm ứng dụng ghi nhận request/log/span hoặc quan sát | Dữ liệu đã được ingest vào backend ngay lúc đó |
| **Sample/scrape time** | Thời điểm backend/collector lấy mẫu metric, hoặc timestamp được lưu cho sample | Counter đã thay đổi ở thời điểm đó hoặc người dùng vừa có giao dịch |
| **Ingest/availability time** | Thời điểm backend nhận, lập chỉ mục hoặc query trả được dữ liệu | Bản thân sự kiện mới xảy ra vào thời điểm ingest |

Nếu một log có `event_time = 14:00:00` nhưng chỉ xuất hiện trong Loki lúc 14:02:00 thì truy vấn ở 14:01 có thể không thấy log, dù bộ lọc thời gian đã bao gồm 14:00. Nếu query time range kết thúc ở `now` và log đến muộn, những gì người dùng đọc ở mép phải đồ thị có thể thay đổi trong các lượt refresh tiếp theo.

**Độ mới theo tín hiệu** cũng khác nhau: Prometheus thường có cadence scrape; Loki nhận log theo burst và batching; Tempo có độ trễ export/indexing, sampling và retention riêng. Không áp một mức “fresh” cho cả ba nếu chưa đo.

## 4. Ước lượng độ mới cho Prometheus

### 4.1. Bắt đầu từ scrape interval và pipeline

Với metrics Prometheus, xác định:

- **Scrape interval** thực tế của job/target, không chỉ giá trị mặc định toàn hệ thống. Một số job có cấu hình khác nhau.
- **Độ ổn định của scrape:** target có mất mẫu, gián đoạn hoặc scrape duration gần timeout không?
- **Đường lưu/truy vấn:** Grafana query Prometheus trực tiếp hay qua remote-write, hệ thống lưu trữ dài hạn, proxy hoặc cache?
- **Độ trễ có thể truy vấn:** mẫu mới xuất hiện trong datasource Grafana được cấu hình sau bao lâu, đặc biệt ở giờ cao điểm?

Trong Explore với Prometheus, có thể xem tuổi của mẫu gần nhất với một target có metric `up`:

```promql
time() - timestamp(up{job="api"})
```

Truy vấn này dùng **Instant** để trả về tuổi mẫu theo **giây**, giả định target có label `job="api"`. Với PromQL, `timestamp()` lấy timestamp của mẫu hiện có; `time()` là thời điểm đánh giá. Hãy xem từng label/instance để không che một target chậm. Đây là **chỉ báo tuổi mẫu**, không phải đo trực tiếp tổng độ trễ nghiệp vụ.

Giới hạn cần nhớ:

- Nếu series **không có mẫu trong khoảng lookback** hoặc đã stale, query có thể **không trả series**, chứ không trả một số tuổi lớn. Phải kiểm tra thêm `No data` và tình trạng target.
- Nếu remote backend giữ timestamp gốc từ Prometheus, tuổi mẫu có thể phản ánh cả thời gian scrape và độ trễ chuyển dữ liệu; cách vận hành phụ thuộc backend.
- Đồng hồ các máy cần đồng bộ. Clock skew có thể làm tuổi mẫu âm hoặc sai.
- `up=1` là scrape thành công, **không bảo đảm** API ứng dụng đang phục vụ người dùng tốt; một counter không đổi có thể là trạng thái hợp lệ khi không có traffic.

Có thể đặt một panel nhỏ về **sample age** và một panel trạng thái scrape bên cạnh traffic/error-rate khi điều tra dữ liệu chậm. Chỉ dùng chúng làm chẩn đoán sau khi hiểu labels và dữ liệu backend.

### 4.2. Đừng nhầm `$__interval`, `$__rate_interval` và refresh

Trong một Prometheus range query:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

- **`$__rate_interval`** giúp chọn cửa sổ tính `rate` thích hợp với scrape interval và độ phân giải truy vấn do Grafana biết; nó **không phải** chu kỳ auto-refresh.
- **`$__interval`** thường liên quan tới khoảng giữa các điểm theo time range, số điểm tối đa và độ rộng panel; cần hiểu query options và giới hạn datasource.
- **Refresh = 30s** nghĩa dashboard yêu cầu cập nhật định kỳ, không bắt buộc mỗi đường trên biểu đồ có điểm cách nhau 30s.
- **Min interval**, **Min step** hoặc tùy chọn tương đương (nếu datasource/panel cung cấp) có thể giới hạn độ phân giải query; đặt quá nhỏ không tự cải thiện độ mới thật.

Khi chọn rate window, phải có đủ mẫu để tính tốc độ ổn định. Nếu scrape mỗi 30s, không nên lấy một cửa sổ 5s và kỳ vọng `rate()` có ý nghĩa; các scrape có jitter hoặc mẫu thiếu càng cần cửa sổ thích hợp. Việc chọn interval và rate window là **quyết định tính toán dữ liệu**, riêng với việc chọn tần suất refresh của UI.

## 5. Đo độ trễ ingest của logs và traces

### 5.1. Loki: log đến muộn và khoảng không có sự kiện

Logs có thời gian phát sinh ở ứng dụng và thời gian hệ thống lưu trữ/indexing nhận được. Nếu pipeline có hai timestamp `event_time` và `ingested_at` trong bản ghi hoặc metadata, có thể tính **ingestion lag = ingested_at - event_time** theo từng event rồi quan sát p50/p95/p99. Không phải Loki deployment nào cũng lưu `ingested_at`; nếu thiếu, cần thu thập thời điểm ở pipeline hoặc dùng quan sát end-to-end có kiểm soát.

Trong **Explore**, lọc theo service và time range, quan sát timestamp gần đây nhất của các log *được mong đợi là thường xuyên*. Ví dụ LogQL sau chỉ lọc logs của một stream đã có label `service_name`:

```logql
{service_name="checkout"} |= "payment"
```

Nếu không có dòng mới, có thể đơn giản là không phát sinh sự kiện `payment`. Không xem “log mới nhất cách 10 phút” là hỏng pipeline khi dịch vụ hoàn toàn không có giao dịch. Để đo freshness liên tục, dùng **heartbeat log** hoặc test event có nhịp, với chi phí và chính sách logging phù hợp.

### 5.2. Tempo: độ trễ hoàn tất trace và khả năng tìm kiếm

Một trace có nhiều spans có thể chỉ hoàn thiện sau khi request kết thúc; collector có thể batch/export, backend cần ingest/index, và sampling có thể khiến một số traces không được giữ. Vì vậy, việc mở Explore và không tìm thấy trace vừa phát sinh **không tự chứng minh trace bị mất hoặc dịch vụ không phát request**.

Khi cần đo khả năng có trace để điều tra, dùng một loại giao dịch kiểm thử có timestamp/trace ID và biết sampling policy; kiểm tra **thời gian từ lúc hoàn tất giao dịch đến khi có thể truy vấn hoặc mở trace**. Đo nhiều lần để thấy phân bố độ trễ, nhất là khi pipeline tải cao.

Có thể dùng metric được tạo từ spans (nếu được cấu hình) để theo dõi latency/error rate; điều đó là **một pipeline số liệu khác**, có latency riêng. Không lấy refresh interval của bảng metrics làm bằng chứng trace Tempo đã tìm kiếm được cùng thời điểm.

### 5.3. Ví dụ đo trễ ingest với dữ liệu sự kiện lưu SQL

Nếu pipeline ghi được cả `event_time` và `ingested_at` vào bảng PostgreSQL minh họa `observed_events`, một query khám phá p95 độ trễ (giây) là:

```sql
SELECT
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_time))
  ) AS p95_ingest_lag_seconds
FROM observed_events
WHERE ingested_at >= NOW() - INTERVAL '1 hour'
  AND event_time IS NOT NULL
  AND ingested_at IS NOT NULL;
```

Giả định các timestamps cùng hệ thời gian và đồng hồ đồng bộ. Cần rà soát những giá trị âm/bất thường do clock skew, bulk backfill hoặc dữ liệu cũ được import lại. **P95** là một phân vị thống kê, không phải cam kết mọi sự kiện đến trong khoảng đó; với sự cố nghiêm trọng cần kiểm tra phần đuôi trễ và thời điểm tệ nhất.

## 6. Từ độ mới đo được đến khoảng auto-refresh

Không có một công thức duy nhất cho mọi dashboard. Hãy xuất phát từ ba đầu vào:

1. **Chu kỳ cập nhật hữu ích của nguồn (`F`):** khoảng bao lâu backend có thông tin mới đáng xem? Nếu 30s một mẫu nhưng remote-write tăng thêm độ trễ theo đợt, cần quan sát khi nào mẫu mới *có thể query*.
2. **Độ trễ end-to-end (`L`):** mẫu thường đến chậm bao lâu, và đuôi trễ bao nhiêu? Dựa trên quan sát trong môi trường thực, không chỉ cộng lý thuyết các cấu hình.
3. **Mục tiêu phản ứng (`D`):** người vận hành cần thấy thay đổi sau khi dữ liệu sẵn sàng nhanh cỡ nào, và datasource chịu được bao nhiêu truy vấn?

Gọi **`R`** là chu kỳ refresh chọn cho dashboard. Với dashboard giám sát tổng quan, thường có thể bắt đầu từ `R` **cùng bậc với nhịp dữ liệu mới xuất hiện**. Với dashboard điều tra live quan trọng, `R` ngắn hơn nhịp dữ liệu vẫn có thể phù hợp để giảm thời gian chờ bắt gặp một mẫu vừa đến, nhưng cần kiểm chứng lợi ích thực và tải. Với báo cáo SLA theo giờ/ngày, một refresh theo phút hoặc thủ công có thể đã đủ.

Ví dụ định hướng (các số **giả định**, không phải mặc định Grafana):

| Đặc điểm nguồn và nhu cầu | Refresh khởi đầu để thử | Vì sao, và điều cần xác minh |
| --- | --- | --- |
| Prometheus scrape 15s, ingest gần tức thời, dashboard trực ca | 15–30s | Có thể nhìn thấy mẫu mới đều; kiểm tra thời gian query và chi phí |
| Prometheus scrape 30s, độ trễ remote-write dao động 20–90s | 30–60s | Refresh 5s thường hỏi lặp; kiểm tra sample age và độ trễ đuôi |
| Loki batch logs theo đợt 1–2 phút; dùng điều tra tình huống | 1–2 phút hoặc refresh thủ công trong Explore | Không có nghĩa không có log giữa các lần; xác minh độ trễ ingest |
| Tempo tìm traces thường chỉ ổn định sau 30–90s | 1 phút hoặc truy vấn theo nhu cầu | Mục tiêu là tìm trace hoàn tất; kiểm tra sampling, search lag |
| Báo cáo chi phí/historical dashboard cập nhật mỗi giờ | 15–60 phút hoặc thủ công | Truy vấn dày hơn có thể không mang lại thông tin mới |
| Dashboard sự cố hỗn hợp Prometheus + Loki + Tempo | Chọn refresh phù hợp tín hiệu cần theo dõi; tách panel/dashboard nếu cần | Ba datasource có freshness và chi phí khác nhau |

Đây là **điểm khởi đầu thử nghiệm**, cần điều chỉnh theo số panels, số người đang mở dashboard, giới hạn query, bộ nhớ/trải nghiệm UI và yêu cầu phản ứng thực tế. Grafana hoặc tổ chức có thể giới hạn các khoảng refresh được chọn.

### 6.1. Cách ước lượng thời gian “nhìn thấy thay đổi”

Với một sự kiện, độ trễ từ lúc phát sinh tới lúc xuất hiện trên panel có thể xem gần đúng:

**Độ trễ quan sát ≈ trễ dữ liệu có thể query + trễ chờ lượt refresh kế tiếp + thời gian query/render.**

Nếu dashboard refresh đều mỗi `R` giây, phần chờ lượt refresh tiếp theo có thể lên tới gần `R` trong điều kiện lý tưởng, bình quân khoảng `R/2` khi sự kiện đến ngẫu nhiên đều theo chu kỳ. Đây chỉ là **mô hình gần đúng**, không bao quát cache, lỗi query, browser bị throttling, sampling hoặc dữ liệu đến muộn.

Vì vậy, giảm `R` từ 60s xuống 10s có thể giảm phần chờ từ tối đa gần 60s xuống 10s, **nhưng không làm ngắn trễ ingest 120s**. Nếu mục tiêu phát hiện sự cố là dưới 30s trong khi dữ liệu thực chỉ query được sau 2 phút, cần cải thiện pipeline và cơ chế cảnh báo; chỉ chỉnh refresh không đáp ứng được mục tiêu.

## 7. Vì sao refresh quá nhanh làm dashboard tốn tài nguyên?

Mỗi lượt refresh có thể yêu cầu query cho nhiều panels, datasource, biến và transformations. Không phải mọi lượt đều sinh request mới y hệt vì có caching, concurrency limits hoặc tối ưu plugin, nhưng số lần yêu cầu và áp lực tiềm năng vẫn tăng khi `R` giảm.

Ví dụ đơn giản giả định **12 panels**, mỗi panel cần **một query** và không có cache:

| Refresh | Số lượt refresh trong một phút | Số query gần đúng mỗi phút |
| --- | ---: | ---: |
| 5s | 12 | 144 |
| 10s | 6 | 72 |
| 30s | 2 | 24 |
| 1m | 1 | 12 |

Chuyển từ 5s sang 1m có thể giảm số lần query dự kiến **12 lần** trong mô hình trên. Với nhiều người cùng mở dashboard, backend có thể chịu nhiều luồng truy vấn đồng thời. Số thực tế phụ thuộc cache, plugin, thời gian query, panel tạm ẩn, browser hoạt động, quy tắc variables và các cơ chế khác.

Hệ quả có thể gặp khi refresh không tương xứng:

- **Datasource quá tải:** PromQL quét nhiều series; Loki scan logs trong cửa sổ lớn; Tempo tìm trace có chi phí tìm kiếm.
- **Tranh chấp truy vấn:** nhiều lần refresh trong khi query trước chưa hoàn tất, làm tăng latency hoặc nhận lỗi timeout/throttling.
- **Giao diện khó đọc:** đường thay đổi do cửa sổ trượt và queries liên tục, người xem chưa kịp đọc; bảng thay thứ tự quá nhanh.
- **Chi phí:** query và compute nhiều hơn, nhất là backend lưu trữ trả phí theo lượng xử lý.
- **Hiệu quả thấp:** khi mẫu mới chưa ingest, refresh liên tục chỉ trả lại dữ liệu cũ hoặc cache.

**Không nhất thiết chọn refresh chậm nhất có thể.** Nếu cần giám sát phản ứng nhanh và pipeline thật sự có dữ liệu mới, refresh ngắn có ích. Quyết định phải cân bằng **độ trễ phát hiện** với **chất lượng tín hiệu và năng lực hệ thống**.

## 8. Tùy chọn thời gian trong Grafana: vai trò từng mục

Trong dashboard Grafana, vùng điều khiển thời gian thường cho chọn **time range**, **Refresh/Auto refresh** và đôi khi có cấu hình cụ thể ở dashboard hoặc panel. Các mục cần phân biệt:

| Điều khiển | Tác dụng | Không nên hiểu là |
| --- | --- | --- |
| **Time range** như `Last 15 minutes` | Chọn khoảng thời gian truy vấn và hiển thị | Chu kỳ refresh |
| **Auto refresh** = `30s` | Yêu cầu cập nhật dashboard định kỳ khi có phiên xem phù hợp | Buộc datasource ghi mẫu mỗi 30s |
| **Refresh now** | Yêu cầu cập nhật tại thời điểm bấm | Chắc chắn có dữ liệu mới |
| **Panel time override** (nếu có) | Một panel dùng time range tương đối khác dashboard | Đổi chu kỳ ingest của datasource |
| **Max data points / Min interval / query step** | Ảnh hưởng số điểm và độ phân giải truy vấn | Tốc độ làm mới dashboard |
| **Rate window** như `[5m]` | Khoảng dữ liệu lịch sử tính một giá trị rate | Thời gian trễ ingest hoặc refresh |
| **Query cache/TTL** (nếu bật) | Có thể trả lại kết quả đã lưu trong khoảng hiệu lực | Cam kết dữ liệu luôn mới sau mỗi lượt refresh |

Các khoảng refresh sẵn có và giá trị nhỏ nhất do Grafana/configuration cho phép; không giả định mọi người đều chọn được 1s, 5s hay các giá trị tùy ý. Nếu cần đổi mặc định của dashboard, người có quyền sửa có thể đặt và **Save dashboard**, hoặc thay đổi ở nguồn provisioning/Git nếu dashboard được quản lý theo code. Khi chỉ thử nghiệm trong View, việc đổi refresh có thể là lựa chọn phiên xem và không đồng nghĩa đã thay cấu hình chung.

### 8.1. Phân biệt làm mới dashboard và dashboard variables

Một biến dashboard có thể được cấu hình **refresh on dashboard load** hoặc **on time range change**, tùy loại variable và phiên bản. Không nên mặc định rằng mọi lượt auto-refresh đều nạp lại danh sách giá trị của biến. Nếu dashboard thay service/namespace nhưng variable query vẫn chứa danh sách cũ, hãy kiểm tra cấu hình refresh của variable và query metadata, không chỉ rút ngắn chu kỳ auto-refresh.

### 8.2. Trạng thái trình duyệt ảnh hưởng auto-refresh

Auto-refresh thuộc phiên xem dashboard trong browser. Nếu browser tab bị đưa xuống nền, thiết bị ngủ, mất mạng hoặc người dùng đóng dashboard, lượt cập nhật UI có thể bị trì hoãn/tạm dừng theo browser và cách Grafana triển khai. **Không sử dụng browser auto-refresh làm công cụ đảm bảo chạy job quan trọng hoặc đánh giá alert khi không có ai mở dashboard.**

## 9. Dữ liệu đến muộn: sử dụng khoảng kết thúc ở quá khứ

Một số pipeline có thời gian xử lý đuôi dài. Nếu metrics, logs hoặc traces thường chỉ hoàn thiện sau 1–2 phút, điểm sát mép phải `now` có thể tạm thời thấp hơn thực tế hoặc thiếu. Một cách hiển thị **dữ liệu đã tương đối ổn định** là đặt điểm kết thúc time range lùi lại, ví dụ **`To: now-2m`**.

Giả sử người dùng muốn nhìn **15 phút dữ liệu đã hoàn tất**, chậm hơn hiện tại 2 phút. Có thể đặt:

```text
From: now-17m
To:   now-2m
```

Khoảng này vẫn rộng **15 phút**, chỉ dịch toàn bộ cửa sổ về quá khứ 2 phút. Nếu giữ `From: now-15m` nhưng đổi `To: now-2m` thì còn **13 phút**, không phải 15 phút.

Ưu điểm: dữ liệu có cơ hội ingest đủ, giảm kết luận sai từ các bucket chưa hoàn tất. Nhược điểm: dashboard **cố ý che hai phút mới nhất**, không phù hợp nếu người vận hành cần phát hiện một sự cố ngay lập tức.

Một số phiên bản Grafana có tùy chọn tương tự **Now delay** trong cài đặt thời gian của dashboard; nếu không có hoặc không muốn dùng, khoảng tương đối `now-…` trong time picker là cách diễn đạt trực tiếp. Cần xác minh ngữ nghĩa trong giao diện thực tế và thông báo rõ **“Dữ liệu kết thúc ở T-2m”** để tránh người xem tưởng đây là dữ liệu real-time.

### 9.1. Không lùi thời gian để che lỗi thu thập

Nếu sample age đột nhiên tăng từ 30s lên 10m, việc chuyển `To: now-10m` có thể khiến đường nhìn đẹp nhưng **mất tín hiệu pipeline đang hỏng**. Trước khi áp dụng trễ hiển thị, phân biệt **độ trễ pipeline bình thường** với **mất dữ liệu bất thường**, và có panel/alert độc lập đo sức khỏe ingest khi cần.

Một thiết kế tốt có thể tách:

- **Dashboard vận hành gần thời gian thực:** chấp nhận điểm cuối có thể chưa hoàn tất, hiển thị rõ sample age/ingest lag và refresh phù hợp.
- **Dashboard phân tích đã ổn định:** dùng cửa sổ kết thúc trễ một chút để số liệu tổng hợp đáng tin hơn.

## 10. Tránh nhầm auto-refresh với Grafana-managed alerting

Một dashboard chỉ tự refresh khi có phiên xem hoạt động; **Grafana-managed alert rules** được backend đánh giá theo **evaluation interval và lịch riêng**, ngay cả khi không ai mở dashboard. Với datasource hỗ trợ alert evaluation, alert không được quyết định bởi refresh interval của một trang UI.

| Cơ chế | Lịch chạy | Vai trò |
| --- | --- | --- |
| Dashboard auto-refresh | Do phiên xem/thiết lập dashboard và browser quyết định | Cho **con người** xem diễn biến và điều tra |
| Grafana-managed alert evaluation | Theo cấu hình evaluation group/rule trên backend | Đánh giá điều kiện và gửi cảnh báo theo rule |
| Prometheus recording/alert rules (nếu dùng) | Theo evaluation interval của Prometheus | Tính trước metrics hoặc đánh giá cảnh báo ở Prometheus |
| Scrape/ingest | Theo nguồn, collector, pipeline | Quyết định dữ liệu nào hiện diện để query |

Nếu alert “trễ”, kiểm tra chu kỳ đánh giá rule, thời gian `for`/pending, query, data lag, datasource, notification pipeline và lịch thực tế. Đổi dashboard refresh từ 1m xuống 5s **không tự làm alert được đánh giá 12 lần thường xuyên hơn**.

Ngược lại, một dashboard refresh 5m cũng không có nghĩa hệ thống alert chỉ kiểm tra mỗi 5m. Hai cơ chế có mục tiêu khác nhau nhưng nên dựa trên **cùng định nghĩa SLI, độ mới dữ liệu và cách xử lý no-data**.

## 11. Quan hệ giữa refresh, độ phân giải và time range

Trên một màn hình rộng 1.000 điểm, panel hiển thị `Last 24 hours` có thể yêu cầu các giá trị cách nhau vài phút, trong khi cùng panel ở `Last 30 minutes` có thể hiển thị độ phân giải nhỏ hơn nhiều. Grafana thường tính step/interval theo **khoảng xem, giới hạn điểm và các ràng buộc datasource**, không đơn giản bằng refresh.

Thử xét các trường hợp:

- **Scrape 30s; refresh 10s; query step 2m:** dashboard có thể truy vấn lại mỗi 10s nhưng kết quả theo step 2m; các điểm có thể thay đổi do cửa sổ trượt và phép tổng hợp, nhưng dashboard không thể cho thấy mọi biến động 30s một cách nguyên vẹn.
- **Scrape 60s; refresh 5s; query step 5s:** các điểm đánh giá quá dày có thể dùng cùng mẫu gần nhất hoặc nhận giá trị tính lại trên cùng dữ liệu; đường mịn hơn không chứng minh nguồn có mẫu mới 5s một lần.
- **Loki có log burst:** refresh 30s có thể hiển thị một loạt log mới rồi nhiều lượt không thay đổi; đó có thể là hoạt động bình thường. Chỉ đánh giá lag sau khi biết có sự kiện mới đáng mong đợi.

Nếu muốn điều tra spike ngắn, hãy **thu hẹp time range**, kiểm tra step, query windows và dữ liệu nguồn. Đừng chỉ tăng refresh frequency. Nếu dữ liệu đã được downsample hoặc retention tier làm giảm độ phân giải lịch sử, Grafana không thể khôi phục mẫu chi tiết đã không còn trong backend.

## 12. Quy trình điều chỉnh refresh trên một dashboard thực tế

Thực hành trên dashboard **được phép sửa** hoặc bản sao trong môi trường học tập. Quy trình sau áp dụng cho một dashboard Prometheus có mở rộng sang Loki/Tempo.

### Bước 1: Ghi mục tiêu sử dụng

Nêu rõ đây là dashboard nào: giám sát trực ca, theo dõi deploy, điều tra incident hay báo cáo lịch sử. Chọn **độ trễ quan sát có thể chấp nhận**, ví dụ “người trực ca cần nhìn thấy metrics đã ingest trong vòng 30s sau khi backend có dữ liệu”. Đây là mục tiêu UI, tách biệt với thời gian thu thập/ingest.

### Bước 2: Đo cadence và lag ở nguồn

Kiểm tra scrape interval thực tế của Prometheus, thời điểm sample mới nhất trong Explore và tuổi mẫu theo `time() - timestamp(up{...})` nếu phù hợp. Với Loki/Tempo, dùng event hoặc trace có thời điểm phát sinh biết trước để đo lúc query nhìn thấy nó. Thu thập nhiều mẫu thời gian, đặc biệt trong giờ cao điểm; ghi nhận **p50, p95 và trường hợp trễ bất thường** nếu có đủ dữ liệu.

Ví dụ nhóm vận hành đo được:

| Đặc điểm | Quan sát giả định |
| --- | --- |
| Scrape interval API | 30s |
| Metrics sample age tại nơi Grafana query | Thường 40–80s |
| Log ingestion lag | Đa số 1–2 phút |
| Tempo trace search lag | Thường 30–90s |
| Nhu cầu điều tra khi có sự cố | Xem metrics mới sớm; logs/traces có thể chậm hơn |

### Bước 3: Thiết lập mức khởi đầu

Trong **dashboard time picker**, chọn khoảng như `Last 30 minutes`, rồi chọn **Refresh** = `30s` hoặc `1m` để thử với dữ liệu giả định trên. Giữ cùng bộ lọc service/environment khi so sánh các mức refresh. Nếu cần dữ liệu đã đầy đủ để so sánh báo cáo, thử một time range lùi 2 phút; nếu cần giám sát gần thời gian thực, giữ `now` và thể hiện độ trễ.

Không đổi đồng thời refresh, step, time range và query: như vậy sẽ khó biết yếu tố nào khiến panel thay đổi.

### Bước 4: Quan sát vài chu kỳ

Mở Explore/Inspect và quan sát timestamp/giá trị mới nhất, lỗi truy vấn, thời gian hoàn tất query, số series, trạng thái cache nếu có. Ghi lại **lần nào thực sự xuất hiện mẫu mới**, không chỉ đếm số lần spinner quay. So với chu kỳ 5s và 30s, liệu thông tin mới tới sớm hơn bao nhiêu, có đáng chi phí hay không?

Nếu panel có nhiều queries hoặc transformations, đo cả độ trễ render; tránh hiểu thời gian UI vẽ xong là độ trễ scrape.

### Bước 5: Kiểm tra thời điểm mới nhất và dữ liệu trống

Ở time range `now`, kiểm tra điểm cuối có bị thiếu hoặc thấp bất thường do late arrival không. So sánh với khoảng kết thúc `now-2m` nếu các pipeline thường đến muộn. Xem **No data** khác **giá trị 0**; không làm đầy các khoảng thiếu bằng zero để đồ thị trông liên tục.

### Bước 6: Kiểm tra tải và giới hạn

Theo dõi query duration, backend throttling/timeout, số panels và số người xem đồng thời. Nếu giảm refresh từ 1m xuống 10s mà không giảm được thời gian nhìn thấy mẫu mới một cách có ý nghĩa, quay về mức tiết kiệm hơn. Với dashboard nhiều nguồn, cân nhắc **tách dashboard giám sát live và dashboard phân tích logs/traces** để không áp một refresh quá dày cho tất cả queries nặng.

### Bước 7: Lưu và xác minh lại

Nếu đã chọn được mức phù hợp, lưu cấu hình dashboard trong Grafana theo quyền hoặc cập nhật **nguồn provisioning/Git** được quản lý. Reload và kiểm tra time range, refresh, panel overrides và các đường links sang Explore. Ghi chú trong mô tả dashboard về **độ trễ dự kiến của dữ liệu** và chu kỳ refresh để người dùng hiểu giới hạn của số liệu.

## 13. Case study: dashboard gọi mỗi 5 giây nhưng số liệu chỉ đổi theo phút

Một dịch vụ thanh toán có dashboard Grafana gồm 12 panels: RPS, tỷ lệ lỗi, p95 latency, worker queue, vài panel logs và bảng truy vấn trace. Grafana được đặt `Refresh = 5s`. Prometheus scrape mỗi 60s; chuỗi metrics được đẩy qua hệ thống lưu trữ có độ trễ end-to-end khoảng 30–75s; logs và traces thường sẵn sàng sau 1–2 phút.

Khi phân tích một khung 10 phút, đội vận hành thấy nhiều lượt refresh **không có mẫu mới**, trong khi backend phải xử lý lại các query nặng. Họ đặt hai giả thuyết: refresh quá dày so với dữ liệu, và phần sát “now” có dữ liệu chưa đầy đủ.

Một hướng xử lý:

1. **Xác nhận freshness:** dùng thời điểm sample gần nhất trên datasource Grafana đang dùng, kiểm tra trong giờ cao điểm, đo chậm trễ thực tế của logs/traces. Không chỉ xem scrape interval.
2. **Thử Refresh = 1m:** phù hợp để kiểm chứng khi metrics có mẫu mới khoảng một phút/lần; so sánh thời gian xuất hiện mẫu mới và tải query với Refresh = 5s.
3. **Điều chỉnh cách nhìn dữ liệu đến muộn:** với báo cáo cần độ đầy đủ, thử cửa sổ kết thúc `now-2m`; với giám sát live, giữ `now` nhưng bổ sung chỉ báo sample age/ingest lag.
4. **Tách mục tiêu:** giữ các panel metrics quan trọng ở dashboard trực ca; chuyển các truy vấn logs/traces đắt đỏ sang dashboard điều tra hoặc Explore chạy theo nhu cầu, có liên kết và time range phù hợp.
5. **Xác minh hiệu quả:** kiểm tra RPS/error-rate/p95 vẫn phản ánh sự cố theo yêu cầu và số request tới backend giảm đáng kể. Nếu mục tiêu cảnh báo dưới một phút nhưng metrics thường đến trễ hơn một phút, cải thiện pipeline và evaluation rule trước khi hứa đáp ứng mục tiêu.

**Điều học được:** 5s là nhịp **yêu cầu cập nhật UI**, không phải nhịp **backend có dữ liệu mới**. Tăng tần suất chỉ có ích khi giảm được thời gian chờ những thông tin thực sự mới với chi phí chấp nhận được.

## 14. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| “Scrape 30s thì dashboard refresh 1s sẽ gần realtime” | Nhiều query lặp mà không có mẫu mới | Đo availability lag rồi chọn refresh theo nhu cầu |
| Đồng nhất `Refresh` với `$__interval` hoặc `$__rate_interval` | Đổi refresh nhưng tưởng đã đổi độ phân giải/rate window | Tách rõ tính toán truy vấn và lịch UI |
| Dùng `up=1` như bằng chứng ứng dụng vừa có giao dịch | Kết luận freshness nghiệp vụ sai | Xem traffic hoặc event heartbeat khi phù hợp |
| Log không đến trong một phút thì kết luận pipeline hỏng | Dịch vụ có thể không tạo log | Dùng sự kiện kiểm thử/cadence có kiểm soát |
| Không thấy trace vừa tạo thì kết luận mất trace | Sampling, batching hoặc search lag có thể là nguyên nhân | Kiểm tra trace ID, retention, sampling và ingestion |
| Đặt Refresh = 5s cho 20 panel query nặng trong giờ cao điểm | Tăng tải, timeout hoặc throttling | Ước lượng query cadence và đo chi phí thực |
| Lùi thời gian về `now-5m` để che khoảng trống | Không thấy mất dữ liệu sát hiện tại | Theo dõi freshness/no-data độc lập |
| Đặt `To: now-2m` nhưng giữ `From: now-15m` rồi gọi là “15 phút” | Cửa sổ thực chỉ còn 13 phút | Dời cả hai đầu: `now-17m` đến `now-2m` |
| Nghĩ dashboard đóng thì auto-refresh vẫn đánh giá alert | Nhầm lịch UI với backend evaluation | Thiết lập và kiểm tra alert rule riêng |
| Tự làm mới nhanh nhưng panel vẫn có dữ liệu cũ do cache | Tưởng giảm refresh không hiệu quả hoặc pipeline hỏng | Kiểm tra TTL/query response, metadata và timestamp nguồn |
| Điền dữ liệu thiếu thành zero | Che scrape gap và lỗi pipeline | Phân biệt 0, null, stale, No data |
| Đổi cùng lúc refresh, query step và time range | Không biết nguyên nhân hiệu quả thay đổi | Thử nghiệm từng biến có mục tiêu |

## 15. Checklist và bài tập thực hành

Trước khi cấu hình auto-refresh cho một dashboard Grafana, hãy kiểm tra:

- [ ] Đã biết **mục tiêu giám sát** và độ trễ hiển thị tối đa có thể chấp nhận.
- [ ] Đã biết hoặc đo được **scrape/event cadence** và **ingestion lag** của từng datasource chính.
- [ ] Đã phân biệt **sample time, event time, thời gian có thể query, step và rate window**.
- [ ] Đã xem thời điểm **mẫu mới nhất** trong Explore/Inspect, không chỉ tin vào số Refresh.
- [ ] Đã cân nhắc **số panel, số người xem, query duration, cache, retention và chi phí**.
- [ ] Đã kiểm tra **no-data** và các bucket chưa hoàn tất gần `now`; chỉ dùng Now delay khi có mục đích.
- [ ] Đã tách **lịch alert evaluation** khỏi lịch dashboard auto-refresh.
- [ ] Đã thử lại sau khi lưu cấu hình, kể cả dashboard có provisioning hoặc phân quyền.

**Bài tập 1 — chọn nhịp làm mới:** Một hệ thống có Prometheus scrape mỗi 30s, sample age thường 45–90s; Loki logs có độ trễ ingest trung vị 80s; Tempo traces tìm được sau 30–120s. Dashboard có 16 panels và được 8 người trực cùng mở. Hãy đề xuất mức refresh khởi đầu, cách đo lợi ích giữa `15s`, `30s` và `1m`, và khi nào nên tách những panel log/trace nặng. Giải thích vì sao chỉ nhìn scrape interval sẽ chưa đủ.

**Bài tập 2 — cửa sổ thời gian:** Dashboard cần hiển thị đúng **20 phút dữ liệu kết thúc cách hiện tại 3 phút**. Viết giá trị `From` và `To` thích hợp; giải thích khoảng nào người dùng đang cố ý không nhìn thấy. Gợi ý: `From: now-23m`, `To: now-3m`.

**Bài tập 3 — phát hiện pipeline trễ:** Khi trực ca, panel báo không có lỗi suốt 4 phút; song sample age tăng từ 30s lên 6m. Hãy nêu ít nhất ba bước điều tra ở datasource/pipeline, giải thích vì sao chưa thể kết luận tỷ lệ lỗi bằng 0, và cho biết giảm Refresh từ 1m xuống 5s có sửa được vấn đề hay không.

**Ghi nhớ:** chọn auto-refresh dựa trên **thời điểm dữ liệu thực sự truy vấn được, yêu cầu phản ứng của con người và chi phí hệ thống**. Tự làm mới là cơ chế cập nhật *góc nhìn của người dùng*; nó không tạo dữ liệu mới, không tự sửa pipeline trễ, và không thay thế alerting.

