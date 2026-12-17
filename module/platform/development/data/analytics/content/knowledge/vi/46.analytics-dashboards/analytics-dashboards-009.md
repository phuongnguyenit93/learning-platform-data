# Kiểm tra tốc độ, độ chính xác và khả năng đọc trên màn hình sử dụng

> **Chương:** Dashboard phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu học tập:** lập kế hoạch kiểm thử dashboard theo ba chiều **tốc độ**, **độ chính xác dữ liệu** và **khả năng đọc/khả năng thao tác trên thiết bị thật**; định nghĩa thời điểm “dữ liệu đã hữu ích” thay vì chỉ đo response API; đo median/p95 theo thiết bị, truy vết cache và dữ liệu đến muộn; đối soát KPI với dữ liệu nguồn theo grain–timezone–filter–as-of; thiết kế kiểm thử responsive, tiếp cận, biểu đồ và trạng thái lỗi; tự lập báo cáo release gate, chạy ví dụ Python/SQL và hoàn thành bài tập có lời giải.

## 1. Dashboard tốt là dashboard giúp ra quyết định đúng ở hoàn cảnh sử dụng thực

Một dashboard có thể **rất đẹp** trên laptop của người phát triển nhưng thất bại khi trưởng nhóm mở bằng điện thoại trung cấp trong lúc xử lý sự cố:

- Tải một màn hình có số liệu cũ sau **1 giây**: nhanh nhưng **sai bối cảnh quyết định**.
- Hiển thị số liệu đúng sau **9 giây**: đúng nhưng có thể không dùng kịp.
- Hiển thị đủ nhanh và đúng, nhưng nhãn **“Doanh thu ròng”** bị cắt còn “Doanh…” trên màn hình 360 px: có nguy cơ **đọc nhầm KPI**.
- Thể hiện chuyển đổi tăng bằng màu xanh, giảm bằng đỏ, nhưng không có chữ, không có chỉ số chênh lệch: người dùng khó đọc ở chế độ tương phản thấp hoặc khi không phân biệt màu.
- Lọc kênh “Ứng dụng” làm KPI thay đổi nhưng biểu đồ xu hướng vẫn dùng “Tất cả kênh”: **mâu thuẫn logic**, dù mỗi phép tính riêng lẻ có thể đúng.

Vì vậy, **kiểm thử dashboard** không chỉ là xác nhận ứng dụng mở được, query chạy được hoặc “đồ thị trông đẹp”.

### 1.1. Ba chiều QA độc lập nhưng liên hệ nhau

| Chiều | Câu hỏi kiểm chứng | Minh chứng cần thu | Rủi ro nếu bỏ sót |
|:--|:--|:--|:--|
| **Tốc độ** | Khi nào người dùng nhìn thấy **KPI và biểu đồ chính đúng**, có thể thao tác? | `time_to_useful_ms`, p50/p95 theo thiết bị, network trace, cache state, sample size. | Chậm ở thiết bị yếu, thao tác ngắt quãng, tải giả từ cache cũ. |
| **Độ chính xác** | KPI có đúng **định nghĩa, kỳ, bộ lọc, as-of và grain** khi đối chiếu nguồn? | Metric contract, event ledger, SQL/Python reconciliation, snapshot ID, test cases. | Double count, dùng dữ liệu tương lai, sai mẫu số, số trên các widget lệch nhau. |
| **Khả năng đọc/thao tác** | Người sử dụng trên màn hình mục tiêu có đọc nhãn, nhận biết trạng thái, bấm lọc và hiểu biểu đồ? | Ma trận viewport/zoom, kiểm chữ, keyboard/focus, độ tương phản, thử tác vụ người dùng. | Che số/đơn vị, tràn ngang, tooltip không truy cập được, diễn giải sai. |

**Cách phát hành đúng:** không lấy **tốc độ nhanh** để bù một KPI sai; không lấy **đúng số** để bù dashboard không thể đọc; không lấy **màn hình desktop đẹp** làm bằng chứng mobile sử dụng được. Ba chiều cần **cổng chặn riêng** (*release gates*).

### 1.2. Tình huống xuyên suốt bài

Giả định một nhóm kinh doanh có dashboard **Doanh thu thuần theo ngày nhận thanh toán** để theo dõi số giao dịch, tiền thu và các khoản hoàn:

- KPI chính: **Net captured revenue** tính theo **cohort ngày thu tiền**.
- Bộ lọc: kỳ ngày địa phương, kênh nguồn, trạng thái chốt dữ liệu.
- Biểu đồ: cột theo ngày và bảng drill-down theo order.
- Người dùng: trưởng nhóm mở trên **desktop**, **điện thoại trung cấp** và **điện thoại cấu hình thấp**.
- Đầu ra tối thiểu: giá trị, đơn vị **VND**, thời điểm snapshot, thông tin bộ lọc và trạng thái dữ liệu, các cách xem chi tiết/ngoại lệ.

Các con số và tên giao dịch trong bài **hoàn toàn giả định**, không phải báo cáo của doanh nghiệp, chuẩn tốc độ ngành hoặc dữ liệu khách hàng thật.

### 1.3. “Đã render” khác “đã có giá trị sử dụng”

Tách các thời điểm:

```text
t0 = bắt đầu điều hướng đến dashboard.
t1 = nhận response HTML/shell.
t2 = KPI card bắt đầu vẽ skeleton hoặc placeholder.
t3 = có KPI chính và biểu đồ chính đã lấy dữ liệu
     đúng kỳ, đúng filter, đúng as-of; nhãn và đơn vị đọc được.
t4 = người dùng có thể thao tác filter, bảng và drill-down
     mà không bị overlay chặn; màn hình không giật/cập nhật
     lại thành con số khác mà không có chỉ báo.

TTFU (time to useful) := t4 - t0, nếu dashboard hợp lệ.
```

Một API phản hồi `200 OK` ở `t1` **không đồng nghĩa** dashboard đã hữu ích ở `t4`. Skeleton có thể làm giao diện có vẻ nhanh nhưng không phải dữ liệu. Nếu cache trả snapshot cũ và không báo trạng thái, **không được tính thời điểm hiển thị dữ liệu sai là hoàn thành hợp lệ**.

Trong hệ thống thật, TTFU cần được **instrument** bằng sự kiện nhất quán, ví dụ `dashboard_view_start` và `dashboard_useful_ready` kèm phiên bản dữ liệu/filters/device. Nếu KPI vẫn pending, bị lỗi, bị thay bằng `0` không có căn cứ hoặc không thể tương tác, đánh dấu **failure hoặc censored**, không loại khỏi mẫu một cách im lặng.

## 2. Hợp đồng kiểm thử: dùng trên thiết bị nào, bởi ai, lúc nào?

### 2.1. Định nghĩa một “lần mở dashboard”

Một bản ghi hiệu năng cần:

| Trường | Ý nghĩa | Kiểm tra |
|:--|:--|:--|
| `run_id` | Mã lần mở duy nhất. | Không đếm hai lần cùng run. |
| `dashboard_version` | Version frontend/query/metric. | Có thể quay lại bản cũ. |
| `device_tier` | `desktop`, `mobile_mid`, `mobile_low` theo mẫu test. | Định nghĩa tier cố định và đo thiết bị đại diện. |
| `viewport_css_px` | Kích thước viewport theo CSS pixels. | Không dùng pixel vật lý thay CSS px. |
| `network_profile` | Wi‑Fi/4G giả lập/chậm/thực. | Cố định hoặc phân tầng riêng. |
| `cache_state` | `cold` hoặc `warm`, có định nghĩa cụ thể. | Không trộn âm thầm vào một p95. |
| `filter_state` | Kỳ, kênh, trạng thái đã chọn. | Cùng workload khi so version. |
| `snapshot_id` | Phiên bản dữ liệu nhận được. | Không so tốc độ một snapshot cũ với bản mới. |
| `start_at` / `ready_at` | Mốc đầu/cuối TTFU. | Đồng hồ đo ổn định trên cùng thiết bị. |
| `time_to_useful_ms` | `ready_at-start_at`. | Không âm, không NA ở run thành công. |
| `status` | `success`, `timeout`, `inaccurate`, `blocked`. | Không loại thất bại khỏi mẫu. |
| `trace_id` | Liên kết network/backend/frontend traces. | Phân tích bottleneck. |

**Grain:** một **lần mở màn hình với một trạng thái filter và cache đã định trước**, không phải một request con. Nếu một lần mở gọi 12 API thì đó vẫn là **một trải nghiệm người dùng**, không phải 12 quan sát độc lập của TTFU.

### 2.2. Ma trận thiết bị và điều kiện dùng thật

| Ngữ cảnh kiểm | Viewport ví dụ | Tương tác bắt buộc | Nguy cơ phổ biến |
|:--|:--|:--|:--|
| Desktop, chuột/bàn phím | 1366×768 CSS px | Lọc, xem drill-down, đọc bảng. | Nhiều ô KPI nhỏ, quá tải thông tin. |
| Mobile trung cấp | 390×844 CSS px | Cuộn dọc, mở filter, đọc đồ thị. | Drawer che dữ liệu, bảng quá rộng. |
| Mobile cấu hình thấp | 360×740 CSS px | Chạm target, cuộn, xem tải theo mạng chậm. | Long tasks, JS/render nặng, nhãn bị cắt. |
| Zoom/text scaling | 200% hoặc mức tăng cỡ chữ yêu cầu | Vẫn đọc và thao tác được các tác vụ chính. | Cắt chữ, overlay đè, ngang hóa trang. |
| Bàn phím, công nghệ hỗ trợ | Theo môi trường được hỗ trợ | Tab, focus, tên control, status. | Filter không có nhãn, biểu đồ chỉ đọc bằng chuột. |

Kích thước trên là **fixture minh họa**. Trong sản phẩm thật phải chọn **thiết bị, viewport, trình duyệt, mạng và công nghệ hỗ trợ** dựa trên telemetry người sử dụng, không suy rằng mọi điện thoại có kích thước giống nhau.

### 2.3. Cổng phát hành giả định

Ví dụ một nhóm đặt **ngưỡng nội bộ** (không tuyên bố là tiêu chuẩn ngành):

- Desktop: `p95(TTFU)≤2500 ms`;
- Mobile trung cấp: `p95(TTFU)≤3500 ms`;
- Mobile cấu hình thấp: `p95(TTFU)≤5000 ms`;
- Tỷ lệ lần mở **hữu ích và đúng dữ liệu** tối thiểu **99%**, có báo cỡ mẫu và định nghĩa failure;
- **0 lỗi** ở bộ kiểm reconciliation cho KPI bắt buộc trên snapshot đã chốt;
- 100% tác vụ ưu tiên (đọc Net VND, kiểm as-of, đổi filter kỳ/kênh, tìm drill-down) hoàn thành trong các viewport mục tiêu và bàn phím theo tiêu chí test.

Ngưỡng phải được **chủ sản phẩm/vận hành phê duyệt** theo nhu cầu thật; không tự mang số của bài ví dụ làm SLA. Một p95 từ **10 runs** chỉ giúp minh họa công thức, **không đủ** để kết luận SLO production đạt với độ chắc chắn cao.

## 3. Đo tốc độ theo trải nghiệm, không theo cảm giác

### 3.1. Cấu phần có thể gây chậm

```mermaid
flowchart LR
    A["Điều hướng / auth"] --> B["Tải shell và tài nguyên"]
    B --> C["Truy vấn / cache / API"]
    C --> D["Chuyển dữ liệu và parse"]
    D --> E["Render KPI và biểu đồ"]
    E --> F["Tương tác: filter và drill-down"]
    F --> G["useful_ready đúng snapshot"]
```

Không lấy tổng thời gian từng bước cộng cơ học nếu có **nhiều task chạy song song**. TTFU là **thời gian wall-clock từ `t0` đến lúc đủ điều kiện `t4`**. Muốn tìm bottleneck, cần thêm:

- Query duration thực đo phía backend và thời gian queue;
- Server/network transfer, response size, compression;
- JS parse/execute, long tasks, hydration, chart redraw;
- Số DOM nodes/series/points được render;
- Cache hit/miss theo **đúng data version** và quyền truy cập;
- Ảnh hưởng của device CPU, nhiệt, battery mode, mạng;
- Background refresh, third-party scripts và độ dài main thread bị khóa;
- Thời gian phản hồi sau khi **đổi bộ lọc**, không chỉ first load.

Nếu trace cho thấy query chỉ **120 ms** nhưng TTFU **6200 ms**, tiếp tục tối ưu SQL chưa chắc là bước cải thiện lớn nhất. Ngược lại, nếu API p95 rất cao, CSS tối giản không giải quyết phần chờ dữ liệu.

### 3.2. Cold và warm phải được định nghĩa

“Cold” có thể nghĩa:

1. **Cache dữ liệu rỗng** ở server;
2. **Browser chưa lưu asset** (fresh profile);
3. **App mới khởi động**;
4. **OS/process vừa reset**;
5. **Không có filter kết quả đã memoized**.

Các định nghĩa đó **khác nhau**. Một benchmark phải ghi rõ loại cold/warm. Nếu so bản mới warm với bản cũ cold rồi tuyên bố cải tiến là do frontend optimization, kết luận **không được hỗ trợ**.

Quy trình test so sánh công bằng nên cố định (hoặc random hóa, cân bằng) thứ tự bản cũ/mới, thiết bị, mạng, filter, cache, dataset snapshot, user role và session. Với A/B production, phải phân tầng/kết hợp yếu tố thiết bị và không chỉ so hai tập truy cập có **cơ cấu thiết bị khác nhau**.

### 3.3. Các metric tốc độ cần đi cùng nhau

| Chỉ số | Công thức/định nghĩa | Vì sao cần |
|:--|:--|:--|
| `p50(TTFU)` | Trung vị trên các lần mở hợp lệ. | Trải nghiệm điển hình. |
| `p95(TTFU)` | Percentile 95 trên mẫu định nghĩa rõ. | Tail chậm ảnh hưởng người dùng yếu/mạng kém. |
| `success_rate` | Số run đạt trạng thái useful/eligible runs. | Tránh “nhanh” vì bỏ run lỗi. |
| `timeout_rate` | Số run hết deadline/eligible runs. | Tồn tại tail không đo bằng thời gian hoàn thành. |
| `filter_response_ms` | Đổi filter → tất cả widget trọng yếu cùng trạng thái. | Người dùng thường thao tác nhiều lần. |
| `main_thread_blocking` | Các khoảng JS chặn tương tác. | API nhanh nhưng bấm không phản hồi. |
| `data_staleness` | Thời gian giữa freshness watermark và mốc hiển thị; có định nghĩa nguồn. | Tốc độ không đổi lấy số liệu cũ. |
| `payload_bytes` | Dung lượng tải/parse ở frontend. | Liên quan mobile data/battery. |

**Cẩn trọng với timeout:** nếu một run chờ quá 30 giây rồi bị timeout, đừng xóa run khỏi dữ liệu để p95 trông tốt. Báo **failure rate**; khi tính latency trên những runs thành công, phải ghi **“conditional on success”**. Nếu cần thống kê phân phối có right-censoring, sử dụng phương pháp phù hợp và công bố giới hạn.

## 4. Bộ dữ liệu giả định để đo p50/p95 đúng theo từng nhóm thiết bị

### 4.1. Thiết kế test và cách tính percentile

Giả định đã chạy **10 lần mở có điều kiện tương đương** cho mỗi `(device_tier,version)`. Tất cả run trong ví dụ đều:

- Đo `TTFU` theo mục 1.3, đơn vị **milliseconds**;
- Thành công về kỹ thuật, nhận đúng cùng dữ liệu/filter/snapshot;
- Thuộc một profile mạng và cache được cố định theo nhóm;
- Được giả định độc lập **để luyện phép tính** (10 run trên cùng một máy thật có thể tương quan);
- Có 3 nhóm thiết bị × 2 phiên bản × 10 runs = **60 runs**.

Trong bài chọn **nearest-rank p95**:

\[
p_{95}^{NR}(x_1,\ldots,x_n)
=x_{(\lceil0,95n\rceil)}
\]

với `x_{(k)}` là phần tử thứ `k` theo thứ tự tăng (đếm từ 1). Khi `n=10`, `\lceil9,5\rceil=10` nên **p95 chính là max** của 10 run. Phần mềm thống kê có **nhiều cách nội suy percentile**; không so chênh lệch p95 khi hai hệ thống dùng **hai định nghĩa percentile khác nhau**.

### 4.2. Thời gian trước và sau tối ưu giao diện (ms)

| Device tier | Trước tối ưu (10 TTFU, ms) | Sau tối ưu (10 TTFU, ms) |
|:--|:--|:--|
| **desktop** | 950, 1100, 1200, 1300, 1450, 1500, 1600, 1750, 1900, 2200 | 600, 680, 750, 820, 900, 980, 1100, 1200, 1350, 1500 |
| **mobile_mid** | 1500, 1650, 1800, 1950, 2100, 2300, 2550, 2800, 3100, 3550 | 1100, 1250, 1350, 1500, 1700, 1800, 1950, 2200, 2600, 3100 |
| **mobile_low** | 2400, 2600, 2800, 3000, 3250, 3500, 3900, 4200, 4800, 5500 | 2700, 2800, 3000, 3150, 3600, 4100, 4600, 5300, 6000, 6900 |

Các giá trị được **sắp tăng chỉ để dễ kiểm bằng tay**. Trong thực tế phải lưu **run_id/thứ tự chạy/thời điểm cache/snapshot**, không sắp dữ liệu rồi làm mất tương quan giữa lần chạy.

### 4.3. Tính tay p50 và p95 theo nhóm

Với `n=10`, trung vị p50 là trung bình của phần tử thứ 5 và thứ 6:

```text
desktop — trước:
  p50 = (1450+1500)/2 = 1475 ms.
  p95 nearest-rank = 2200 ms.
desktop — sau:
  p50 = (900+980)/2 = 940 ms.
  p95 nearest-rank = 1500 ms.

mobile_mid — trước:
  p50 = (2100+2300)/2 = 2200 ms.
  p95 nearest-rank = 3550 ms.
mobile_mid — sau:
  p50 = (1700+1800)/2 = 1750 ms.
  p95 nearest-rank = 3100 ms.

mobile_low — trước:
  p50 = (3250+3500)/2 = 3375 ms.
  p95 nearest-rank = 5500 ms.
mobile_low — sau:
  p50 = (3600+4100)/2 = 3850 ms.
  p95 nearest-rank = 6900 ms.
```

| Device tier | p50 trước → sau | p95 trước → sau (nearest-rank) | Gate p95 nội bộ giả định | Kết luận |
|:--|:--|:--|:--|:--|
| **desktop** | **1475 → 940** | **2200 → 1500** | ≤2500 ms | **Đạt** trong mẫu. |
| **mobile_mid** | **2200 → 1750** | **3550 → 3100** | ≤3500 ms | **Đạt** trong mẫu. |
| **mobile_low** | **3375 → 3850** | **5500 → 6900** | ≤5000 ms | **Không đạt**, còn chậm hơn. |

**Phát hiện quyết định:** bản sau tối ưu cải thiện rõ desktop và mobile_mid nhưng **thoái hóa trên mobile_low**, đặc biệt phần đuôi. Nếu nhóm mobile_low là đối tượng dùng thật, không nên phát hành chỉ vì nhìn desktop đẹp hơn.

### 4.4. Gộp thiết bị có thể che mất lỗi hoặc đưa ra kết luận sai

Với đúng 30 runs mỗi version và ba nhóm thiết bị có trọng số **bằng nhau trong mẫu thử**:

```text
Gộp 30 runs — trước:
  median = 2250 ms.
  p95 nearest-rank = phần tử thứ ceil(0,95×30)=29
                   = 4800 ms.

Gộp 30 runs — sau:
  median = 1750 ms.
  p95 nearest-rank = phần tử thứ 29
                   = 6000 ms.
```

Nếu chỉ báo **median chung giảm 2250→1750**, nhóm có thể ăn mừng; nếu nhìn **p95 chung tăng 4800→6000**, câu chuyện đổi hướng. Cả hai **không thay thế** phân tách theo thiết bị. Một bản production có tỷ trọng mobile_low khác mẫu lab còn làm số chung thay đổi, kể cả khi tốc độ mỗi nhóm không đổi.

**Phân biệt:** đây là mô tả **60 phép đo giả định**, không phải ước lượng tác động có khoảng tin cậy. 10 runs/group quá ít cho tail; cần tăng mẫu, nhiều thiết bị thực, cân bằng cache/network và theo dõi cả failures.

## 5. Python: tính đúng percentile, giữ nguyên phân tầng và cảnh báo hồi quy

### 5.1. Dựng lại 60 lần mở, không cần file ngoài

Mã trong mục này dùng `Python 3` và `pandas/numpy`. Đây là **mã minh họa để người học tự chạy**, không được thực thi trong bước soạn Markdown. Các số là dữ liệu giả định, không phải benchmark đã đo trên máy người dùng.

```python
import math
import numpy as np
import pandas as pd

ttfu_ms = {
    "desktop": {
        "before": [950,1100,1200,1300,1450,1500,1600,1750,1900,2200],
        "after":  [600,680,750,820,900,980,1100,1200,1350,1500],
    },
    "mobile_mid": {
        "before": [1500,1650,1800,1950,2100,2300,2550,2800,3100,3550],
        "after":  [1100,1250,1350,1500,1700,1800,1950,2200,2600,3100],
    },
    "mobile_low": {
        "before": [2400,2600,2800,3000,3250,3500,3900,4200,4800,5500],
        "after":  [2700,2800,3000,3150,3600,4100,4600,5300,6000,6900],
    },
}

records = []
for device, versions in ttfu_ms.items():
    for version, samples in versions.items():
        for run_no, duration in enumerate(samples, start=1):
            records.append({
                "run_id": f"{device}_{version}_{run_no:02d}",
                "device_tier": device,
                "version": version,
                "run_no": run_no,
                "time_to_useful_ms": duration,
                "status": "success",  # synthetic successful runs
                "cache_state": "controlled",
                "snapshot_id": "snapshot-20261215-0000",
            })

runs = pd.DataFrame(records)
assert len(runs) == 60
assert runs["run_id"].is_unique
assert not runs["time_to_useful_ms"].isna().any()
assert (runs["time_to_useful_ms"] > 0).all()
assert set(runs["device_tier"]) == {
    "desktop", "mobile_mid", "mobile_low"
}
assert set(runs["version"]) == {"before","after"}
assert runs.groupby(
    ["device_tier","version"]
).size().eq(10).all()
assert runs["snapshot_id"].nunique() == 1
assert runs["status"].eq("success").all()
```

### 5.2. Định nghĩa p95 nearest-rank bằng code, không nhầm nội suy

```python
def nearest_rank_percentile(values, p):
    """Percentile nearest-rank; p in (0,1]."""
    vals = np.asarray(list(values), dtype=float)
    if vals.ndim != 1 or len(vals) == 0:
        raise ValueError("nonempty 1D sample required")
    if not (0 < p <= 1):
        raise ValueError("p must be in (0,1]")
    if not np.isfinite(vals).all() or np.any(vals < 0):
        raise ValueError("durations must be finite, nonnegative")
    ordered = np.sort(vals)
    # Index theo 0-based, rank theo 1-based:
    return float(ordered[math.ceil(p*len(ordered))-1])

def exact_median(values):
    vals = np.asarray(list(values), dtype=float)
    if len(vals) == 0 or not np.isfinite(vals).all():
        raise ValueError("no empty/invalid samples")
    return float(np.median(vals))

assert nearest_rank_percentile([1,2,3,4],0.95) == 4
assert exact_median([1,2,3,4]) == 2.5
assert nearest_rank_percentile(range(1,11),0.95) == 10
```

**Đừng** thay `nearest_rank_percentile` bằng `np.percentile(values,95)` mà không khai báo `method`; `numpy` thường sử dụng nội suy khác nearest-rank theo mặc định. Khi so hệ thống monitoring với SQL warehouse, phải khóa **cùng metric semantics** trước khi so số.

### 5.3. Báo cáo phân tầng và release gate giả định

```python
limits_ms = {
    "desktop": 2500,
    "mobile_mid": 3500,
    "mobile_low": 5000,
}

summary_rows = []
for (device,version), group in runs.groupby(
    ["device_tier","version"], sort=True
):
    durations = group["time_to_useful_ms"]
    p50 = exact_median(durations)
    p95 = nearest_rank_percentile(durations,0.95)
    summary_rows.append({
        "device_tier": device,
        "version": version,
        "n_successful": len(group),
        "p50_ms": p50,
        "p95_nr_ms": p95,
        "target_p95_ms": limits_ms[device],
        "p95_gate_met_on_demo": p95 <= limits_ms[device],
    })

perf_summary = pd.DataFrame(summary_rows)
expected = {
    ("desktop","before"): (1475,2200),
    ("desktop","after"): (940,1500),
    ("mobile_mid","before"): (2200,3550),
    ("mobile_mid","after"): (1750,3100),
    ("mobile_low","before"): (3375,5500),
    ("mobile_low","after"): (3850,6900),
}
for row in perf_summary.itertuples(index=False):
    target = expected[(row.device_tier,row.version)]
    assert (row.p50_ms,row.p95_nr_ms) == target

after = perf_summary[
    perf_summary["version"].eq("after")
].set_index("device_tier")
assert bool(after.loc["desktop","p95_gate_met_on_demo"])
assert bool(after.loc["mobile_mid","p95_gate_met_on_demo"])
assert not bool(after.loc["mobile_low","p95_gate_met_on_demo"])

global_before = runs.loc[
    runs["version"].eq("before"),"time_to_useful_ms"
]
global_after = runs.loc[
    runs["version"].eq("after"),"time_to_useful_ms"
]
assert exact_median(global_before) == 2250
assert exact_median(global_after) == 1750
assert nearest_rank_percentile(global_before,.95) == 4800
assert nearest_rank_percentile(global_after,.95) == 6000
print(perf_summary.to_string(index=False))
```

Nhận xét đúng phạm vi: ở **bộ số demo** hai nhóm đạt ngưỡng sau tối ưu, một nhóm thất bại. Không viết “p95 production đạt 2500 ms” từ một tập giả định n=10.

### 5.4. Kiểm thử timeout và tính đúng mẫu số

Giả sử một lô thử mobile_low thực tế có **100 lần mở**, trong đó 96 lần vào trạng thái `useful_ready` trước hạn và **4 lần timeout**:

```text
eligible_run_count = 100
success_count      = 96
timeout_count      = 4
success_rate       = 96/100 = 96%
timeout_rate       = 4/100  = 4%
```

Không được tính success rate bằng `96/96` sau khi đã loại timeout. Nếu có p95 từ **96 lần thành công**, đặt nhãn:

> “TTFU p95 của các lượt thành công, n=96/100 eligible; 4 timeout đã báo riêng.”

Không tự cho timeout có duration bằng 0. Nếu muốn tính ngưỡng SLO “95% mở hữu ích trong 5 giây”, đánh giá trực tiếp **số run vừa thành công vừa ≤5s / toàn bộ eligible**; timeout tính **không đạt**.

```python
def useful_within_rate(statuses, durations_ms, threshold_ms):
    if len(statuses) != len(durations_ms) or not statuses:
        raise ValueError("aligned nonempty runs required")
    good = 0
    for status, duration in zip(statuses,durations_ms):
        if status == "success" and duration is not None:
            if not math.isfinite(duration) or duration < 0:
                raise ValueError("invalid successful duration")
            good += int(duration <= threshold_ms)
    return good/len(statuses)

synthetic_status = ["success"]*96 + ["timeout"]*4
synthetic_latency = [3000]*96 + [None]*4
assert useful_within_rate(
    synthetic_status,synthetic_latency,5000
) == 0.96
```

Đây là **ví dụ số riêng** về mẫu số; không trộn 100 runs này vào 60 runs hiệu năng ở bảng mục 4. Khi chạy production, phân tách timeout thật, lỗi backend, data mismatch và user abort theo policy rõ.

### 5.5. Cỡ mẫu và độ ổn định p95

Với 10 runs/group, nearest-rank p95 là **max**, nên một run mạng chậm có thể làm p95 đổi mạnh. Cần:

1. Tăng số lần đo hoặc dùng telemetry đủ lượng từ người dùng thật;
2. Báo **n, percentiles, failures, confidence/uncertainty**;
3. Cân bằng thứ tự test trước/sau để giảm hiệu ứng ấm máy/cache;
4. Nhóm theo device/network/browser/role/filter và trạng thái cache;
5. Có **repeated measures hoặc thiết kế paired** nếu muốn so thực nghiệm trên cùng thiết bị và data fixture;
6. Không đổi cách tính percentile giữa các phiên bản;
7. Theo dõi **mục tiêu thực tế của user**, như đổi filter và tìm một số cụ thể, không chỉ mở trang.

Một thử nghiệm tải đẹp trên synthetic lab là **tín hiệu để điều tra**, chưa đủ chứng minh tác động tới quyết định hay hiệu suất của nhân viên trên thực địa.

## 6. Kiểm độ chính xác: bắt đầu từ hợp đồng KPI trước giao diện

### 6.1. “Doanh thu ròng” là tên chưa đủ để viết SQL

Nhóm cần chốt **metric contract** trước khi vẽ KPI:

| Thuộc tính | Hợp đồng trong ví dụ |
|:--|:--|
| Metric key | `net_captured_revenue_vnd`. |
| Mục đích | Theo dõi **tiền đã capture trừ refund** gắn về **ngày capture** của order. |
| Grain của fact nguồn | Một `event_id` duy nhất, không phải mỗi lần đồng bộ/ingest. |
| Grain KPI | `capture_date_local`, có thể lọc `channel_at_capture`. |
| Eligible | Order có event `capture` hợp lệ; `cancel` không có capture **không** tạo doanh thu. |
| Gross captured | Tổng số tiền capture của các order eligible. |
| Refund | Tổng refund event liên quan các captured orders đã **available trước as-of**. |
| Net | `gross_capture - attributed_refund`. |
| Count giao dịch | `COUNT(DISTINCT captured_order_id)`; trả đủ tiền vẫn là **order từng được capture**. |
| Timezone | `Asia/Ho_Chi_Minh` cho **capture cohort day**. |
| As-of | `2026-12-15 00:00:00+07`, chỉ dùng event **available_at≤as_of**. |
| Đơn vị | **VND**, không đồng thời chia 1.000 mà quên ghi “nghìn VND”. |
| Phân loại | Đây là chỉ số **net cash captured theo cohort**, **không mặc nhiên là doanh thu kế toán ghi nhận theo chuẩn tài chính**. |

**Quan trọng:** một refund phát sinh ngày 13/12 của order capture ngày 12/12 sẽ được **quy về cohort ngày 12/12** theo hợp đồng này. Nếu nhóm tài chính cần **dòng tiền refund theo ngày giao dịch refund** hoặc doanh thu đã ghi nhận theo kỳ kế toán, đó là **metric khác**, không sửa tên nhưng giữ query cũ.

### 6.2. Dữ liệu giả định: 7 order, 10 event IDs, 11 dòng ingest

Giả định bảy order `O1–O7`, trong đó `O3` chỉ hủy và chưa capture. `O1,O2,O4,O5,O6,O7` có capture. Bảng raw events:

| `event_id` | Order | Loại | Số tiền VND | Ngày giờ nghiệp vụ (+07) | `available_at` (+07) | Diễn giải |
|:--|:--|:--|--:|:--|:--|:--|
| E001 | O1 | `capture` | **120.000** | 11/12 10:00 | 11/12 10:01 | Capture. |
| E002 | O2 | `capture` | **200.000** | 11/12 11:00 | 11/12 11:01 | Capture. |
| E002 | O2 | `capture` | **200.000** | 11/12 11:00 | 11/12 11:01 | **Bản ingest lặp cùng event_id**. |
| E003 | O3 | `cancel` | **0** | 11/12 12:00 | 11/12 12:01 | Không có capture. |
| E004 | O4 | `capture` | **150.000** | 12/12 09:00 | 12/12 09:01 | Capture. |
| E005 | O5 | `capture` | **250.000** | 12/12 10:00 | 12/12 10:01 | Sau này hoàn toàn bộ. |
| E006 | O6 | `capture` | **180.000** | 12/12 11:00 | 12/12 11:01 | Capture. |
| E007 | O7 | `capture` | **100.000** | 12/12 13:00 | 12/12 13:01 | Capture. |
| E008 | O2 | `refund` | **50.000** | 12/12 15:00 | 12/12 15:02 | Refund một phần, quy về cohort O2. |
| E009 | O5 | `refund` | **250.000** | 13/12 09:00 | 13/12 09:10 | Refund toàn bộ, quy về cohort O5. |
| E010 | O7 | `refund` | **20.000** | 13/12 10:00 | **15/12 09:00** | **Đến muộn sau as-of**; chưa được tính ở snapshot 00:00. |

Tất cả thời điểm ghi trong bảng thuộc **tháng 12/2026** và múi giờ `Asia/Ho_Chi_Minh`. Các event IDs, order IDs là **giả định**, không đại diện dữ liệu thật.

### 6.3. Kết quả đúng ở snapshot 15/12/2026 00:00+07

Trước `as_of`:

- `E002` bị ingest lặp nhưng cùng `event_id`, nên chỉ tính **một lần**.
- `E003` là `cancel` không có capture → **không cộng** gross.
- `E010` có `business_at=13/12` nhưng `available_at=15/12 09:00`, lớn hơn cutoff 00:00 → **chưa được phép dùng**.
- 6 capture orders: `O1,O2,O4,O5,O6,O7`.
- Refund được tính tại snapshot: `E008=50.000`, `E009=250.000`.

| Cohort ngày capture (GMT+7) | Captured orders | Gross captured | Refund attributed theo as-of | **Net captured** |
|:--|--:|--:|--:|--:|
| **11/12/2026** | **2** | **320.000** | **50.000** | **270.000** |
| **12/12/2026** | **4** | **680.000** | **250.000** | **430.000** |
| **Tổng** | **6** | **1.000.000** | **300.000** | **700.000** |

\[
\boxed{
\text{Net VND as-of}
=1.000.000-300.000=700.000.
}
\]

`O5` được hoàn **250.000/250.000**, nên net của order này bằng **0**, nhưng vẫn là một order **đã capture** nếu metric count được định nghĩa như trên. Nếu muốn `active_non_refunded_orders`, phải đặt **metric key khác** và định nghĩa riêng.

### 6.4. Hai báo cáo ở hai as-of có thể cùng đúng

Sau khi `E010` đến và được ingest lúc **15/12 09:00+07**, nếu refresh một snapshot hợp lệ **16/12 00:00+07**:

```text
Gross captured = 1.000.000 VND (không đổi).
Refund attributed = 300.000 + 20.000 = 320.000 VND.
Net captured = 680.000 VND.

Ngày capture 11/12: net vẫn 270.000.
Ngày capture 12/12: net từ 430.000 → 410.000.
```

Dashboard ngày 15/12 00:00 hiển thị **700.000** và dashboard được refresh ngày 16/12 hiển thị **680.000** có thể **đều đúng theo as-of của mình**. Lỗi xảy ra khi dashboard đổi số mà **không hiển thị as-of, lý do restatement và chính sách late events**, hoặc khi một widget dùng snapshot cũ còn widget khác dùng snapshot mới.

**Không dùng `business_at≤as_of` một mình** để lọc; với dữ liệu streaming/batch late-arrival, phải xét thời điểm dữ liệu **thực sự sẵn có** (`available_at` hoặc watermark/provenance tương ứng).

### 6.5. Bẫy sai số học phổ biến

| Cách sai | Hiệu ứng trong bộ số | Cách chặn |
|:--|:--|:--|
| Cộng mọi dòng raw ingest | `E002` tính hai lần → gross phình **200.000**. | Dedup bằng khóa event ổn định trước aggregate. |
| Chỉ xét `business_at`, bỏ `available_at` | Lén tính refund E010 ở snapshot 00:00 → net bị giảm **20.000** quá sớm. | Point-in-time as-of join/filter. |
| Join captures với refunds 1:N mà không group | Một order có nhiều refund → capture bị nhân dòng. | Aggregate refund theo order trước join. |
| Lọc canceled orders nhưng giữ orders chưa capture | Đếm order không thu tiền. | Bắt đầu từ capture events eligible. |
| Group refund theo ngày refund, nhưng ghi nhãn “net theo ngày capture” | Sai phân bổ ngày/cohort. | Metric contract nêu rõ sự quy gán thời gian. |
| Tính “tổng net” bằng trung bình các ngày | `(270k+430k)/2` không phải tổng. | Sum trên additive metrics, weighted logic nếu là rate. |
| Không cho biết đơn vị | 700 có thể bị hiểu là 700 VND hoặc 700 nghìn. | Hiển thị rõ `700.000 VND`; đơn vị trong nhãn và export. |
| KPI có filter kênh nhưng chart không cùng filter | Số tổng khác chart dù query riêng đúng. | Kiểm filter parity với nguồn chung/nhất quán. |

## 7. SQL/PostgreSQL: tự dựng ledger, dedup và đối soát snapshot

### 7.1. Vì sao phải group refund trước khi join?

Một order có thể có **nhiều sự kiện refund**, vì vậy `captures LEFT JOIN refunds` theo `order_id` khi chưa aggregate có thể nhân dòng capture. Để tránh double count:

1. Lọc theo `available_at≤as_of`.
2. Dedup `event_id`, kiểm các bản ingest cùng ID có **nội dung bất biến**; dữ liệu xung đột phải đưa vào quarantine.
3. Lấy các capture eligible, bảo đảm grain/khóa order phù hợp contract.
4. Group refund theo `order_id` trước.
5. Join `captures(1/order)` với `refunds(0..1/order)` sau aggregate.
6. Group theo **ngày capture tại múi giờ báo cáo**; không dùng ngày refund.

Nếu hệ thống thật hỗ trợ **nhiều partial captures/order**, cần gộp capture và xác định một `capture_cohort_day` theo chính sách (first capture hoặc mỗi capture-tranche), không áp máy móc giả định một capture/order của bộ demo.

### 7.2. Query đầy đủ cho snapshot 15/12/2026 00:00+07

```sql
-- PostgreSQL: toàn bộ event IDs, order IDs, tiền và thời điểm
-- trong VALUES đều là dữ liệu GIẢ ĐỊNH của bài học.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-15 00:00:00+07' AS as_of_ts
),
raw_events(
    event_id,order_id,event_type,amount_vnd,
    business_at,available_at,channel_at_capture
) AS (
    VALUES
      ('E001','O1','capture',120000::numeric,
       TIMESTAMPTZ '2026-12-11 10:00+07',
       TIMESTAMPTZ '2026-12-11 10:01+07','web'),
      ('E002','O2','capture',200000::numeric,
       TIMESTAMPTZ '2026-12-11 11:00+07',
       TIMESTAMPTZ '2026-12-11 11:01+07','app'),
      -- Cùng event_id = một capture, chỉ ingest lặp.
      ('E002','O2','capture',200000::numeric,
       TIMESTAMPTZ '2026-12-11 11:00+07',
       TIMESTAMPTZ '2026-12-11 11:01+07','app'),
      ('E003','O3','cancel',0::numeric,
       TIMESTAMPTZ '2026-12-11 12:00+07',
       TIMESTAMPTZ '2026-12-11 12:01+07',NULL),
      ('E004','O4','capture',150000::numeric,
       TIMESTAMPTZ '2026-12-12 09:00+07',
       TIMESTAMPTZ '2026-12-12 09:01+07','web'),
      ('E005','O5','capture',250000::numeric,
       TIMESTAMPTZ '2026-12-12 10:00+07',
       TIMESTAMPTZ '2026-12-12 10:01+07','app'),
      ('E006','O6','capture',180000::numeric,
       TIMESTAMPTZ '2026-12-12 11:00+07',
       TIMESTAMPTZ '2026-12-12 11:01+07','web'),
      ('E007','O7','capture',100000::numeric,
       TIMESTAMPTZ '2026-12-12 13:00+07',
       TIMESTAMPTZ '2026-12-12 13:01+07','app'),
      ('E008','O2','refund',50000::numeric,
       TIMESTAMPTZ '2026-12-12 15:00+07',
       TIMESTAMPTZ '2026-12-12 15:02+07',NULL),
      ('E009','O5','refund',250000::numeric,
       TIMESTAMPTZ '2026-12-13 09:00+07',
       TIMESTAMPTZ '2026-12-13 09:10+07',NULL),
      ('E010','O7','refund',20000::numeric,
       TIMESTAMPTZ '2026-12-13 10:00+07',
       TIMESTAMPTZ '2026-12-15 09:00+07',NULL)
),
available_events AS (
    SELECT r.*
    FROM raw_events AS r
    CROSS JOIN params AS p
    WHERE r.available_at <= p.as_of_ts
),
dedup_ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.event_id
            ORDER BY e.available_at,e.business_at,e.order_id
        ) AS rn
    FROM available_events AS e
),
dedup AS (
    SELECT
        event_id,order_id,event_type,amount_vnd,
        business_at,available_at,channel_at_capture
    FROM dedup_ranked
    WHERE rn = 1
),
captures AS (
    SELECT
        order_id,amount_vnd AS gross_vnd,
        (business_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS capture_day_local,
        channel_at_capture
    FROM dedup
    WHERE event_type = 'capture'
),
refunds_by_order AS (
    SELECT order_id,SUM(amount_vnd) AS refund_vnd
    FROM dedup
    WHERE event_type = 'refund'
    GROUP BY order_id
),
order_cohorts AS (
    SELECT
        c.order_id,c.capture_day_local,c.channel_at_capture,
        c.gross_vnd,COALESCE(r.refund_vnd,0) AS refund_vnd,
        c.gross_vnd-COALESCE(r.refund_vnd,0) AS net_vnd
    FROM captures AS c
    LEFT JOIN refunds_by_order AS r
        ON c.order_id=r.order_id
)
SELECT
    capture_day_local,
    COUNT(DISTINCT order_id) AS captured_orders,
    SUM(gross_vnd) AS gross_vnd,
    SUM(refund_vnd) AS refunded_vnd,
    SUM(net_vnd) AS net_vnd
FROM order_cohorts
GROUP BY capture_day_local
ORDER BY capture_day_local;
```

**Output kỳ vọng theo bộ giả định:**

```text
capture_day_local | captured_orders | gross_vnd | refunded_vnd | net_vnd
2026-12-11        | 2               | 320000    | 50000        | 270000
2026-12-12        | 4               | 680000    | 250000       | 430000
TOTAL             | 6               | 1000000   | 300000       | 700000
```

Query hiện tại **đã biết cấu trúc demo một capture/order**. Trong hệ thống thật, cần kiểm **số capture mỗi order**, các refund event không có order hợp lệ, refund lớn hơn capture, chargeback/currency và event_id xung đột **trước khi coi nó là nguồn chân lý**.

### 7.3. So snapshot sau khi khoản hoàn đến muộn

Chỉ đổi tham số `as_of_ts` thành:

```sql
SELECT TIMESTAMPTZ '2026-12-16 00:00:00+07' AS as_of_ts;
```

Giữ nguyên **cùng logic** lọc, dedup, aggregate:

```text
2026-12-11: gross=320000,refund=50000,net=270000.
2026-12-12: gross=680000,refund=270000,net=410000.
TOTAL:      gross=1000000,refund=320000,net=680000.
```

Không “đè” dòng lịch sử của snapshot trước mà không có **version và restatement policy**: dashboard phải cho người dùng hiểu số nào đang hiển thị và vì sao thay đổi.

### 7.4. Các truy vấn QA thêm trong hệ thống thực

Các mẫu dưới đây tham chiếu bảng production **giả định** `payment_event_ledger`, không phải bảng thực có sẵn của ví dụ:

```sql
-- 1) Một event_id có nhiều bản ghi ingest.
SELECT event_id,COUNT(*) AS ingestion_rows
FROM payment_event_ledger
GROUP BY event_id
HAVING COUNT(*) > 1;

-- 2) Refund không gắn capture (cần xử lý theo policy).
WITH captured_orders AS (
    SELECT DISTINCT order_id
    FROM payment_event_ledger
    WHERE event_type='capture'
)
SELECT r.event_id,r.order_id
FROM payment_event_ledger AS r
LEFT JOIN captured_orders AS c USING (order_id)
WHERE r.event_type='refund'
  AND c.order_id IS NULL;

-- 3) Thời gian dữ liệu đến sau event: không nhất thiết lỗi,
-- nhưng cần tính lag, watermark và điểm restatement.
SELECT
    event_id,
    available_at - business_at AS arrival_lag
FROM payment_event_ledger
WHERE available_at > business_at;
```

**Khóa QA của mục 7.4 chưa đủ để tính “refund quá capture” ở production** khi có partial captures, nhiều currency hoặc nhiều cấp giao dịch. Cần nhóm đúng payment/order grain và so aggregate hợp lệ, không chỉ so từng row ngẫu nhiên.

## 8. Python/pandas: đối soát độc lập KPI và as-of trên ledger giả định

### 8.1. Dựng event table đầy đủ

Mã dưới tự khai báo toàn bộ 11 dòng ingest; không cần file nguồn. Dùng `pandas` để kiểm số học và xác nhận SQL contract.

```python
import pandas as pd
import numpy as np

# event_id, order_id, type, amount_vnd,
# business_at, available_at, channel_at_capture.
rows = [
    ("E001","O1","capture",120000,
     "2026-12-11T10:00:00+07:00","2026-12-11T10:01:00+07:00","web"),
    ("E002","O2","capture",200000,
     "2026-12-11T11:00:00+07:00","2026-12-11T11:01:00+07:00","app"),
    ("E002","O2","capture",200000,  # intentionally duplicate.
     "2026-12-11T11:00:00+07:00","2026-12-11T11:01:00+07:00","app"),
    ("E003","O3","cancel",0,
     "2026-12-11T12:00:00+07:00","2026-12-11T12:01:00+07:00",None),
    ("E004","O4","capture",150000,
     "2026-12-12T09:00:00+07:00","2026-12-12T09:01:00+07:00","web"),
    ("E005","O5","capture",250000,
     "2026-12-12T10:00:00+07:00","2026-12-12T10:01:00+07:00","app"),
    ("E006","O6","capture",180000,
     "2026-12-12T11:00:00+07:00","2026-12-12T11:01:00+07:00","web"),
    ("E007","O7","capture",100000,
     "2026-12-12T13:00:00+07:00","2026-12-12T13:01:00+07:00","app"),
    ("E008","O2","refund",50000,
     "2026-12-12T15:00:00+07:00","2026-12-12T15:02:00+07:00",None),
    ("E009","O5","refund",250000,
     "2026-12-13T09:00:00+07:00","2026-12-13T09:10:00+07:00",None),
    ("E010","O7","refund",20000,
     "2026-12-13T10:00:00+07:00","2026-12-15T09:00:00+07:00",None),
]
columns = [
    "event_id","order_id","event_type","amount_vnd",
    "business_at","available_at","channel_at_capture"
]
events = pd.DataFrame(rows,columns=columns)
events["business_at"] = pd.to_datetime(
    events["business_at"],utc=True
)
events["available_at"] = pd.to_datetime(
    events["available_at"],utc=True
)
assert len(events) == 11
assert events["event_id"].nunique() == 10
assert events["order_id"].nunique() == 7
assert events["amount_vnd"].ge(0).all()
assert set(events["event_type"]) == {
    "capture","refund","cancel"
}
assert events.loc[
    events["event_id"].eq("E002")
].shape[0] == 2
```

### 8.2. Viết một hàm snapshot có invariant

```python
def net_by_capture_day(ledger,as_of_local):
    cutoff = pd.Timestamp(as_of_local)
    if cutoff.tzinfo is None:
        raise ValueError("as_of must include timezone")
    eligible = ledger.loc[
        ledger["available_at"].le(cutoff)
    ].copy()

    # Chống âm thầm dedup hai bản có nội dung xung đột:
    identity_cols = [
        "order_id","event_type","amount_vnd",
        "business_at","channel_at_capture"
    ]
    conflict_counts = eligible.groupby("event_id")[
        identity_cols
    ].nunique(dropna=False)
    if conflict_counts.gt(1).any().any():
        raise ValueError("conflicting payloads for event_id")

    clean = (
        eligible.sort_values(
            ["event_id","available_at"]
        )
        .drop_duplicates("event_id",keep="first")
        .copy()
    )
    captures = clean.loc[
        clean["event_type"].eq("capture")
    ].copy()
    refunds = clean.loc[
        clean["event_type"].eq("refund")
    ].copy()

    # Hợp đồng demo: một capture duy nhất mỗi order.
    if captures["order_id"].duplicated().any():
        raise ValueError("multiple captures require new contract")
    if not set(refunds["order_id"]).issubset(
        set(captures["order_id"])
    ):
        raise ValueError("refund without eligible captured order")

    refunded_by_order = (
        refunds.groupby("order_id",as_index=False)["amount_vnd"]
        .sum()
        .rename(columns={"amount_vnd":"refund_vnd"})
    )
    orders = captures.merge(
        refunded_by_order,
        on="order_id",
        how="left",
        validate="one_to_one",
    )
    orders["refund_vnd"] = (
        orders["refund_vnd"].fillna(0)
    )
    if orders["refund_vnd"].gt(
        orders["amount_vnd"]
    ).any():
        raise ValueError("refund exceeds captured amount")

    orders["net_vnd"] = (
        orders["amount_vnd"]-orders["refund_vnd"]
    )
    orders["capture_day"] = (
        orders["business_at"]
        .dt.tz_convert("Asia/Ho_Chi_Minh")
        .dt.date
    )
    by_day = (
        orders.groupby("capture_day",as_index=False)
        .agg(
            captured_orders=("order_id","nunique"),
            gross_vnd=("amount_vnd","sum"),
            refunded_vnd=("refund_vnd","sum"),
            net_vnd=("net_vnd","sum"),
        )
        .sort_values("capture_day")
        .reset_index(drop=True)
    )
    # Kiểm ràng buộc additivity.
    assert by_day["gross_vnd"].sum() == (
        orders["amount_vnd"].sum()
    )
    assert by_day["net_vnd"].sum() == (
        by_day["gross_vnd"].sum()
        - by_day["refunded_vnd"].sum()
    )
    return by_day,orders,clean
```

Trong bài toán thực, cần xử lý **chargeback, partial capture, multi-currency, tax, fees, refund reversal** bằng metric contract riêng. Hàm `net_by_capture_day` này cố ý từ chối vài trường hợp không có trong dữ liệu demo để tránh tạo ra số “hợp lệ” giả khi input thay đổi.

### 8.3. Kiểm hai snapshot và ngày capture

```python
as_of_15 = "2026-12-15T00:00:00+07:00"
as_of_16 = "2026-12-16T00:00:00+07:00"

day_15,orders_15,events_15 = net_by_capture_day(
    events,as_of_15
)
day_16,orders_16,events_16 = net_by_capture_day(
    events,as_of_16
)
assert len(events_15) == 9   # 6 captures, 1 cancel, 2 refunds.
assert len(events_16) == 10  # thêm refund E010.
assert len(orders_15) == 6
assert len(orders_16) == 6
assert "E010" not in set(events_15["event_id"])
assert "E010" in set(events_16["event_id"])
assert day_15["captured_orders"].tolist() == [2,4]
assert day_15["gross_vnd"].tolist() == [320000,680000]
assert day_15["refunded_vnd"].tolist() == [50000,250000]
assert day_15["net_vnd"].tolist() == [270000,430000]
assert day_16["net_vnd"].tolist() == [270000,410000]

totals_15 = day_15[
    ["captured_orders","gross_vnd","refunded_vnd","net_vnd"]
].sum()
totals_16 = day_16[
    ["captured_orders","gross_vnd","refunded_vnd","net_vnd"]
].sum()
assert totals_15.to_dict() == {
    "captured_orders":6,
    "gross_vnd":1000000,
    "refunded_vnd":300000,
    "net_vnd":700000,
}
assert totals_16.to_dict() == {
    "captured_orders":6,
    "gross_vnd":1000000,
    "refunded_vnd":320000,
    "net_vnd":680000,
}
print("Snapshot 15/12:",day_15.to_string(index=False))
print("Snapshot 16/12:",day_16.to_string(index=False))
```

**Lưu ý:** assertion chỉ kiểm **bộ ví dụ giả định**, không đủ để đảm bảo hệ thống production dùng đúng business recognition policy. Nó cho thấy phải khóa **as-of, idempotency, attribution và đơn vị** trước khi vẽ KPI.

### 8.4. Kiểm filter parity giữa KPI, biểu đồ và drill-down

Giả sử frontend có filter `channel_at_capture="app"` và snapshot 15/12:

```python
def filtered_totals(orders,channel):
    subset = orders.loc[
        orders["channel_at_capture"].eq(channel)
    ]
    return {
        "captured_orders":int(subset["order_id"].nunique()),
        "gross_vnd":int(subset["amount_vnd"].sum()),
        "refunded_vnd":int(subset["refund_vnd"].sum()),
        "net_vnd":int(subset["net_vnd"].sum()),
    }

assert filtered_totals(orders_15,"app") == {
    "captured_orders":3,   # O2, O5, O7.
    "gross_vnd":550000,   # 200+250+100.
    "refunded_vnd":300000,# 50+250.
    "net_vnd":250000,
}
assert filtered_totals(orders_15,"web") == {
    "captured_orders":3,   # O1, O4, O6.
    "gross_vnd":450000,
    "refunded_vnd":0,
    "net_vnd":450000,
}
assert sum(
    filtered_totals(orders_15,c)["net_vnd"]
    for c in ["app","web"]
) == 700000
```

Nếu KPI `net_vnd=250000` khi lọc app, nhưng tổng ngày trong chart vẫn bằng **700000**, dashboard đang không đồng bộ filter hoặc dữ liệu. Cần đối soát **từng widget theo cùng snapshot, cùng filter và cùng metric key**, không chỉ so KPI tổng.

## 9. Chính xác khi làm mới dữ liệu: cache, watermark và trạng thái hiển thị

### 9.1. Cache nhanh là tốt nếu vẫn đúng hợp đồng thời gian

Cache `hit` có thể giảm TTFU, nhưng key không đầy đủ sẽ trả số sai. Một cache key dashboard cần ít nhất:

```text
dashboard_id / metric_contract_version
tenant_or_authorized_scope
user_role_permission_context
timezone
date_range_start / date_range_end
channel / status / segment filters
snapshot_id / data_version / as_of policy
currency / unit
aggregation_grain
```

**Không phải mọi trường đều cần đưa nguyên văn vào chuỗi key**, nhưng chúng phải được phản ánh trong cơ chế phân vùng, quyền và invalidation. Dữ liệu của người/đơn vị khác **không được lộ** qua cache chia sẻ sai scope.

### 9.2. Chiến lược stale-while-revalidate phải được hiển thị rõ

Nếu chọn trả snapshot cũ rồi refresh nền:

- Ghi rõ **“Dữ liệu đến ...”**, freshness watermark và trạng thái **Đang cập nhật**.
- Không ghi “final” nếu snapshot còn provisional.
- Khi dữ liệu mới đến, báo đã thay snapshot hoặc so chênh theo version.
- Khi người dùng export, xuất **đúng snapshot và filter** họ đã xem, có metadata.
- Không để KPI từ snapshot mới, chart từ snapshot cũ mà không hiển thị trạng thái khác nhau.
- Nếu snapshot quá cũ so với nhu cầu ra quyết định, cần **chặn hoặc cảnh báo**, không coi tốc độ hiển thị từ cache là success hữu ích.

**Định nghĩa “fresh”** phải phụ thuộc data SLA: dashboard tài chính chốt ngày có thể chấp nhận snapshot ngày trước, trong khi dashboard incident phút hiện tại không thể.

### 9.3. Test matrix cho as-of, filter và role

| Test case | Thao tác | Expected outcome |
|:--|:--|:--|
| **A1** | Mở all channels, as-of 15/12 00:00 | Net **700.000 VND**, 6 captured orders. |
| **A2** | Chỉ channel app, cùng as-of | Net **250.000 VND**. |
| **A3** | Chỉ channel web, cùng as-of | Net **450.000 VND**. |
| **A4** | Refresh as-of 16/12 00:00 | Net **680.000 VND**. |
| **A5** | Dùng cache của as-of cũ sau refresh | Cache invalidated hoặc hiển thị rõ cũ, không giả snapshot mới. |
| **A6** | Chọn chỉ ngày capture 11/12 | Net **270.000 VND**; KPI=chart=table. |
| **A7** | Chọn chỉ ngày capture 12/12, as-of15 | Net **430.000 VND**; không group refund theo ngày refund. |
| **A8** | Export khi filter app | Vẫn **250.000 VND** và có filter/as-of trong export. |
| **A9** | User role không có quyền xem doanh thu | Không rò dữ liệu từ widget/API/cache/export. |
| **A10** | Một widget query lỗi | UI hiển thị lỗi hoặc partial status; **không gán 0**. |

Các test đều thuộc **cùng bộ dữ liệu demo**, không phải một báo cáo khách hàng thật. Một bộ E2E test chất lượng nên có cả **fixture đúng và fixture sai có chủ đích** để xác minh lỗi được phát hiện, chứ không chỉ “test vui”.

### 9.4. Missing, zero và not applicable khác nhau

| Giá trị giao diện | Ý nghĩa ví dụ | Có được tự thay thành 0? |
|:--|:--|:--|
| **0 VND** | Đã tính hợp lệ, không có net revenue trong kỳ lọc. | Giá trị zero thật. |
| **— / Chưa có dữ liệu** | Chưa đủ event hoặc không có dòng eligible. | Không, trừ khi metric contract quy định zero trên empty cohort. |
| **Đang tải** | Query chưa hoàn tất. | Không. |
| **Lỗi nguồn** | Data pipeline/API không trả được kết quả. | **Không**; phải cảnh báo. |
| **Chưa chốt** | Có số tạm, có thể restate khi late events đến. | Không; cần trạng thái freshness. |
| **Không áp dụng** | Metric không có nghĩa với tập lọc hiện tại. | Không. |

Ví dụ conversion `paid_users/eligible_users` với `eligible_users=0`: tỷ lệ **không xác định**; không mặc định 0% hay 100%. Dashboard phải thể hiện trạng thái mẫu số và tính nhất quán giữa bảng/KPI/chart.

## 10. Khả năng đọc: “nhìn thấy” không đồng nghĩa “đọc hiểu đúng”

### 10.1. Thiết kế quanh tác vụ cụ thể, không chỉ quanh pixel

Với dashboard doanh thu của bài, bốn tác vụ quan trọng:

1. **T1 — Nhận diện KPI chính:** người dùng đọc đúng **Net 700.000 VND** tại as-of 15/12 00:00.
2. **T2 — Biết số liệu thuộc kỳ/filter nào:** người dùng nhận diện ngày capture 11–12/12, mọi kênh và snapshot.
3. **T3 — Tìm ngày có net cao hơn:** đọc ngày 12/12 **430.000** so với ngày 11/12 **270.000**, có ngày và đơn vị rõ.
4. **T4 — Lọc kênh app:** hiển thị **250.000 VND**, biểu đồ/bảng theo cùng filter, nút reset hoạt động.

Tất cả phải hoàn thành ở **desktop và mobile mục tiêu** bằng chuột/chạm; với các thao tác thích hợp phải sử dụng được bằng bàn phím và công nghệ hỗ trợ.

Đánh giá “dễ đọc” chỉ bằng khảo sát thích/không thích có thể bỏ qua lỗi nghiêm trọng. Nên có **task completion**, thời gian tìm thông tin, số lỗi đọc sai, số lần bấm nhầm, phản hồi người dùng và quan sát tương tác ở thiết bị thực.

### 10.2. Thứ bậc thông tin trên màn hình nhỏ

Bố cục desktop có thể chia thành nhiều cột, nhưng mobile nên ưu tiên **dòng đọc dọc rõ ràng**:

```text
DESKTOP (minh họa 1366 CSS px)
┌────────────────────────────────────────────────────────┐
│ Dashboard doanh thu     Kỳ 11–12/12   Kênh: Tất cả     │
│ Dữ liệu đến 15/12/2026 00:00 (GMT+7) [Đã chốt snapshot]│
├──────────────────┬──────────────────┬─────────────────┤
│ Net: 700.000 VND │ Gross: 1.000.000 │ Refund: 300.000 │
│ Capture orders:6 │ (VND)            │ (VND)           │
├──────────────────┴──────────────────┴─────────────────┤
│ Net theo ngày (2 cột, nhãn trực tiếp và trục VND)      │
├────────────────────────────────────────────────────────┤
│ Bảng ngày / gross / refund / net / đơn hàng            │
└────────────────────────────────────────────────────────┘

MOBILE (minh họa 360 CSS px)
┌────────────────────────────┐
│ Doanh thu theo ngày        │
│ 11–12/12 · Tất cả kênh    │
│ Dữ liệu đến 15/12 00:00   │
│ [Bộ lọc] [Đặt lại]        │
├────────────────────────────┤
│ Doanh thu ròng            │
│ 700.000 VND               │
│ Captured orders: 6        │
├────────────────────────────┤
│ Gross: 1.000.000 VND      │
│ Refund: 300.000 VND       │
├────────────────────────────┤
│ Net theo ngày             │
│ 11/12  270.000 VND        │
│ 12/12  430.000 VND        │
│ [Xem bảng chi tiết]       │
└────────────────────────────┘
```

Đây là **sơ đồ thứ tự thông tin**, không phải ảnh chụp màn hình hoặc CSS được kiểm trên trình duyệt. Trên mobile, đưa **Net và as-of lên trước**, không bắt người dùng cuộn qua biểu đồ trang trí để tìm số quyết định.

### 10.3. Chữ, định dạng và độ tương phản

Những kiểm tra cơ bản:

- Không thu nhỏ chữ KPI/nhãn cho vừa card đến mức không đọc được trên 360 CSS px.
- Với nội dung tiếng Việt, font phải hỗ trợ đầy đủ dấu **ă, â, ê, ơ, ư, đ**, cùng dấu kết hợp.
- Nhãn không cắt mất **ý nghĩa**: “Doanh thu ròng” không nên thành “Doanh…”.
- Khi dùng rút gọn, phải giữ đầy đủ trong accessible label, tooltip có thể mở bằng bàn phím và bảng chi tiết.
- Số có dấu phân cách hàng nghìn rõ (`700.000 VND`), không dùng `700k` nếu người dùng đang so báo cáo cần chính xác từng VND.
- Không dùng **màu đơn độc** để phân biệt tăng/giảm/đang lỗi; thêm chữ, dấu (+/−), giá trị và trạng thái.
- Với tiêu chí tiếp cận, nhóm có thể thử **tương phản chữ thường tối thiểu 4,5:1**, chữ lớn tối thiểu **3:1**, cùng các điều kiện màu/focus của chuẩn áp dụng; **đạt tương phản không đồng nghĩa đã đạt toàn bộ tiêu chuẩn tiếp cận**.
- Kiểm **zoom 200%**, text scaling, hệ thống chữ lớn và layout reflow; không mất nhãn/công cụ chủ yếu.

Kích thước chữ như body **16 CSS px**, label **14–16**, nhãn KPI **24–32** chỉ là **giá trị thiết kế gợi ý** cần thử trên thiết bị thật; chúng không phải bảo đảm có thể đọc cho mọi nhóm người dùng.

### 10.4. Không đánh tráo chữ bằng biểu tượng

Một thẻ KPI:

```text
SAI:
  🔴 700K  ↓
  Không ghi chỉ số, đơn vị, kỳ hay lý do màu đỏ.

TỐT HƠN:
  Doanh thu ròng
  700.000 VND
  Kỳ nhận tiền 11–12/12/2026
  Dữ liệu đến 15/12/2026 00:00 (GMT+7)
  So kỳ trước: Chưa có kỳ so sánh phù hợp
```

Không tự bịa “giảm 12%” từ hai ngày không tương đương, hoặc dùng mũi tên tăng/giảm mà không nói **so với kỳ nào, có cùng độ dài/kỳ chốt không**.

## 11. Biểu đồ đọc được: đúng thang đo, đúng nhãn và có bảng thay thế

### 11.1. Chọn biểu đồ theo nhiệm vụ

Với hai ngày net `[270.000;430.000]`, **bar chart** có thể dùng để so mức tuyệt đối:

| Ngày capture (GMT+7) | Net (VND) |
|:--|--:|
| 11/12/2026 | **270.000** |
| 12/12/2026 | **430.000** |

- Trục Y với biểu đồ cột thể hiện mức độ nên **bắt đầu từ 0** để không phóng đại chênh lệch.
- Trục X phải ghi **ngày theo timezone dashboard**, không chỉ “11” và “12”.
- Nên có **nhãn số trực tiếp**, đặc biệt chỉ hai cột.
- Nếu có số âm do hoàn vượt thu theo ngày/cohort, biểu đồ phải biểu diễn dấu đúng, không tự clip âm về 0.
- Không dùng 3D, perspective hay diện tích hình để người xem so giá trị.
- Tránh ghép gross và net lên hai trục Y không tương đương rồi ngụ ý nhân quả giữa chúng.

Tăng tuyệt đối từ 270.000 lên 430.000 là **160.000 VND**. Nếu cần tỷ lệ:

\[
\frac{430.000-270.000}{270.000}
=\frac{160.000}{270.000}
\approx59,26\%.
\]

Đó chỉ là **tăng giữa hai ngày được chọn**, không phải growth rate tháng, tăng doanh thu doanh nghiệp nói chung hoặc hiệu ứng của một chiến dịch.

### 11.2. Tránh mô hình chart làm sai phép so

| Lỗi biểu đồ | Vì sao nguy hiểm | Cách thử |
|:--|:--|:--|
| Trục cột bắt đầu ở 260.000 | Hai giá trị trông chênh gấp nhiều lần. | Kiểm axis min, nhãn và range. |
| Tooltip có giá trị nhưng bảng/nhãn không | Mobile không hover, keyboard khó dùng. | Dùng tap, keyboard, screen reader, cung cấp bảng. |
| Chỉ màu đỏ/xanh phân nhóm | Người không phân biệt màu khó đọc. | Thử grayscale, nhãn/kiểu nét/biểu tượng đi kèm. |
| Quá nhiều trục/tick trên 360 px | Chữ chồng và bị cắt. | Dùng ít tick có đơn vị, giữ exact value ở detail. |
| “Refund” được cộng chồng lên “Net” rồi gọi tổng “Gross” mà không rõ dấu | Người xem hiểu sai thành phần cộng/trừ. | Waterfall hoặc bảng gross−refund=net, ghi công thức. |
| Chart update theo filter nhưng KPI không | Mâu thuẫn, người dùng mất lòng tin. | Cùng snapshot/filter invariants. |
| Legend tự co còn ký tự đầu | Mất nghĩa nhóm/currency. | Đổi bố cục theo dọc hoặc bảng. |
| Line chart có 2 ngày được diễn giải “xu hướng ổn định” | Thiếu dữ liệu để gọi trend. | Ghi rõ chỉ hai kỳ, không suy xu hướng dài hạn. |

### 11.3. Chart accessibility không chỉ là thêm thuộc tính alt

Một biểu đồ thực tế có thể cần:

- **Tên biểu đồ**: “Net captured revenue theo ngày nhận tiền, 11–12/12/2026, VND”.
- **Mô tả ngắn**: “11/12: 270.000 VND; 12/12: 430.000 VND”.
- **Bảng dữ liệu** để người không dùng chart truy cập cùng giá trị.
- Tên nút/bộ lọc có thể đọc bằng screen reader, trật tự focus đúng.
- Các thành phần tương tác có hỗ trợ bàn phím nếu dùng click/tap trên bar.
- Hiển thị **as-of/filter** ngay gần chart, không buộc tìm ở đầu trang.
- Dấu hiệu dữ liệu chưa final hoặc stale không chỉ là màu nền.

**Không** tự thêm một mô tả cố định rồi bỏ qua khi dữ liệu lọc đổi; accessible description và bảng phải được **cập nhật từ cùng dữ liệu/render state** với chart.

### 11.4. Tối ưu tốc độ biểu đồ không làm mất dữ liệu có ý nghĩa

Khi có hàng trăm nghìn điểm dữ liệu, một dashboard có thể:

- Aggregate server-side theo grain người dùng cần, không chuyển mọi event raw lên điện thoại.
- Giới hạn range ban đầu có giải thích (ví dụ 30 ngày gần nhất), vẫn cho drill-down đúng scope.
- Virtualize bảng dài, nhưng **export** và truy xuất chi tiết không được chỉ xuất những rows đang visible.
- Memoize/render incremental những thành phần thực sự cần; không bỏ QA khi chart update asynchronous.
- Ưu tiên KPI và chart đầu tiên, defer tab dưới màn hình nếu không có tác vụ yêu cầu tức thì.
- Caching có key và freshness watermark đúng metric contract.

Không được **giảm độ chính xác thầm lặng** bằng sampling 1% dữ liệu, làm tròn trước tổng hợp, bỏ orders hoàn tiền hoặc cắt các ngày có n nhỏ chỉ để chart nhanh hơn. Nếu dùng approximate query, cần ghi **phương pháp, sai số và các metric được phép xấp xỉ**.

## 12. Kiểm bộ lọc, thao tác và tiếp cận trên mobile

### 12.1. Filter phải là một phần của sự thật trên màn hình

Người dùng chọn:

```text
Kỳ:       11/12–12/12/2026
Timezone: Asia/Ho_Chi_Minh
Kênh:     app
As-of:    15/12/2026 00:00+07
```

Expected:

```text
KPI Net          = 250.000 VND
Gross            = 550.000 VND
Refund           = 300.000 VND
Captured orders  = 3
Chart day totals = 150.000 VND (11/12: O2 net 150.000)
                   100.000 VND (12/12: O5 net0, O7 net100.000)
                    ----------
                   250.000 VND total
```

**Chú ý phép tính:** O2 capture 200k−refund50k=150k vào ngày 11/12; O5 capture250k−refund250k=0 và O7 capture100k−refund0=100k vào ngày 12/12. Việc filter theo **kênh tại capture** không nên vô tình lọc bỏ refund vì refund event có `channel_at_capture=NULL` trong ledger; phải **join refund theo order trước, lọc theo capture channel sau**.

### 12.2. Những trạng thái UX cần QA

| Trạng thái | Người dùng cần thấy | Lỗi cần chặn |
|:--|:--|:--|
| **Initial load** | Skeleton có nhãn “Đang tải”, không là số 0. | Đếm TTFU khi skeleton vừa xuất hiện. |
| **Ready** | KPI/chart/bảng cùng filter, snapshot, đơn vị. | Một widget ở version dữ liệu khác. |
| **Filter changing** | Trạng thái đang áp dụng filter; tránh nháy số cũ như số mới. | Race: request A trả sau B ghi đè B. |
| **Empty result** | “Không có giao dịch phù hợp bộ lọc”, diễn giải zero/NA theo metric. | Vẽ cột 0 mà không biết empty vs true zero. |
| **Partial failure** | Lỗi ở widget nào, tùy chọn thử lại; cảnh báo báo cáo chưa đầy đủ. | Hiển thị KPI 0 giả để tránh “màn hình trống”. |
| **Stale data** | Thời điểm chốt, tình trạng đang làm mới. | Tốc độ giả nhanh vì cache quá cũ. |
| **Permission denied** | Thông báo quyền, không gửi/hiển thị dữ liệu. | Rò dữ liệu qua cache, export, chart tooltip. |
| **Exporting** | Snapshot/filter gắn với file xuất; tải xong có xác nhận. | Export “all” dù UI đang chọn app. |

**Race condition phổ biến:** chọn app rồi rất nhanh chọn web; response của app đến sau response web, khiến UI hiển thị net app dưới nhãn filter web. Giải pháp có thể dùng `request_id`/`AbortController`/version state để chỉ commit response còn hiệu lực, và test thao tác nhanh trong network throttling.

### 12.3. Target chạm, bàn phím và tương tác bằng screen reader

- Vùng bấm của filter, reset, close, drill-down và sort phải **đủ lớn trên điện thoại**; một mục tiêu nội bộ tham khảo là vùng tương tác khoảng **44×44 CSS px** khi phù hợp thiết kế, không khẳng định riêng kích thước này là chứng nhận một chuẩn tiếp cận.
- Nút có tên rõ: **“Chọn kênh”**, không chỉ biểu tượng phễu không nhãn.
- Focus phải nhìn thấy được; mở filter → focus vào dialog; đóng → trả focus về nút mở.
- Có thể mở/đóng bằng bàn phím, Escape khi hợp lệ, không trap focus ngoài ý muốn.
- Trạng thái chọn có text/aria tương ứng; không chỉ viền xanh.
- Bảng có headers đúng, số căn phải, đơn vị trong heading hoặc caption.
- Toast về thay đổi snapshot/filter có thể được thông báo phù hợp, nhưng không spam screen reader khi mỗi datapoint cập nhật.
- Tooltip chart phải có cách xem bằng **tap/keyboard**, không hover-only.
- Khi chạm biểu đồ để drill-down, target đủ lớn hoặc cung cấp danh sách/bảng thay thế.

Một app có thể **đạt** responsive CSS nhưng **không sử dụng được** bằng keyboard hay screen reader; phải test riêng hai chiều đó.

### 12.4. Zoom, hướng màn hình và văn bản dài

Tối thiểu thử:

```text
Viewport widths: 320, 360, 390, 768, 1366 CSS px.
Text scaling: 100%, 150%, 200% (trong môi trường hỗ trợ).
Orientation: portrait và landscape.
Input: touch, mouse, keyboard.
Content: VND số dài, negative number, tiếng Việt có dấu,
         tên kênh dài và nhãn filter đa dòng.
Network: ổn định, chậm, mất kết nối giữa filter request.
```

**Mục tiêu:** không mất tác vụ quan trọng hoặc thông tin vì layout; nếu bảng rộng cần cuộn riêng, phải có **dấu hiệu rõ có thể cuộn ngang**, cột định danh có thể cố định nếu phù hợp và không gây trap khi keyboard.

## 13. Một thiết kế responsive tối thiểu để review bằng mắt và thao tác

Mẫu HTML/CSS sau chỉ minh họa **cấu trúc semantic của một KPI và trạng thái dữ liệu**. Nó không kết nối nguồn, không tự động tính revenue và **không phải giao diện đã được kiểm WCAG**.

```html
<section aria-labelledby="revenue-title" class="dashboard-summary">
  <div class="summary-header">
    <h2 id="revenue-title">Doanh thu theo ngày nhận tiền</h2>
    <p class="snapshot-meta">
      Kỳ: 11–12/12/2026 · Kênh: Tất cả ·
      Dữ liệu đến 15/12/2026 00:00 (GMT+7)
    </p>
  </div>

  <div class="kpi-grid">
    <section aria-labelledby="net-title" class="kpi">
      <h3 id="net-title">Doanh thu ròng</h3>
      <p class="kpi-value">700.000 <span>VND</span></p>
      <p class="kpi-hint">
        Tiền capture trừ hoàn tiền theo ngày capture.
      </p>
    </section>
    <section aria-labelledby="gross-title" class="kpi">
      <h3 id="gross-title">Tiền đã capture</h3>
      <p class="kpi-value">1.000.000 <span>VND</span></p>
    </section>
    <section aria-labelledby="refund-title" class="kpi">
      <h3 id="refund-title">Tiền hoàn đã ghi nhận</h3>
      <p class="kpi-value">300.000 <span>VND</span></p>
    </section>
  </div>

  <table>
    <caption>Doanh thu ròng theo ngày capture, VND</caption>
    <thead>
      <tr><th scope="col">Ngày</th><th scope="col">Net (VND)</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">11/12/2026</th><td>270.000</td></tr>
      <tr><th scope="row">12/12/2026</th><td>430.000</td></tr>
    </tbody>
  </table>
</section>
```

```css
.dashboard-summary {
  max-width: 72rem;
  margin-inline: auto;
  padding: 1rem;
  font-family: system-ui, sans-serif;
  line-height: 1.5;
}
.summary-header h2 { margin-block: 0 0.4rem; }
.snapshot-meta { margin: 0 0 1rem; }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
}
.kpi {
  min-width: 0;
  border: 1px solid currentColor;
  border-radius: 0.5rem;
  padding: 0.8rem;
}
.kpi h3 { font-size: 1rem; margin: 0; }
.kpi-value {
  font-size: clamp(1.35rem, 3vw, 2rem);
  font-weight: 700;
  overflow-wrap: anywhere;
}
.kpi-value span { font-size: 0.75em; font-weight: 500; }
table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
th,td { padding: 0.6rem; text-align: left; }
td { text-align: right; font-variant-numeric: tabular-nums; }
tr { border-bottom: 1px solid currentColor; }
@media (max-width: 42rem) {
  .kpi-grid { grid-template-columns: 1fr; }
  .dashboard-summary { padding: 0.75rem; }
}
```

**Giới hạn có chủ ý:**

- Số là tĩnh theo **fixture as-of**, không thể đem dùng production.
- Ví dụ chưa có filter, loading state, auth/permissions, chart runtime, export và error handling.
- `border: currentColor` chỉ minh họa semantic; phải đo **tương phản thực** trong theme cụ thể.
- `overflow-wrap:anywhere` tránh tràn card nhưng **không thay** việc thiết kế cỡ chữ và layout.
- Test thực cần kiểm trên **thiết bị/trình duyệt**, với nội dung dài, text scaling và focus/keyboard.

Điểm chính là **thứ tự DOM đọc được**, headings/bảng có nhãn, KPI có đơn vị và as-of. Responsive không chỉ là giảm font hoặc ẩn hàng bằng CSS.

## 14. Kiểm thử end-to-end: dữ liệu đúng, tương tác đúng, tốc độ đo đúng

### 14.1. “Một test case” phải nói rõ điều gì?

Một test E2E tốt nên có:

```text
Test ID             : DASH-MOBILE-APP-ASOF15
Business goal       : Xem net channel app tại snapshot đã chọn.
Actor/permission    : Analyst được xem dữ liệu doanh thu.
Environment         : Mobile 360 CSS px, browser và OS đã ghi.
Network/cache       : Profile đã chốt; cold/warm được chỉ định.
Seed data           : Ledger O1..O7, snapshot as-of 15/12 00:00+07.
Starting state      : Date 11–12/12, channel all, metric v1.
Action              : Chọn filter channel app.
Expected:
    Net KPI = 250.000 VND.
    Gross = 550.000 VND.
    Refund = 300.000 VND.
    3 captured orders.
    Chart day totals = [150.000,100.000].
    Export/accessible table thống nhất.
    Nhãn as-of và filter không bị cắt.
Performance:
    Đo filter interaction → useful_ready đã cập nhật.
Evidence:
    Screenshot theo viewport, trace ID,
    payload snapshot, assertion output.
Failure policy:
    Bất kỳ widget sai snapshot/value → FAIL,
    kể cả thao tác filter nhanh.
```

Chỉ kiểm text “250.000” xuất hiện ở đâu đó trên trang là **chưa đủ**: số có thể thuộc tooltip cũ, card ẩn hoặc một phần khác. Assertion cần xác định **widget/key/role, filter state, as-of, currency**, tốt nhất cùng các structured data attributes phục vụ test.

### 14.2. Pyramid kiểm thử: cái nào tự động, cái nào người thử?

| Tầng | Ví dụ | Cơ chế | Những gì không chứng minh |
|:--|:--|:--|:--|
| **Unit contract** | `gross-refund=net`, xử lý empty numerator/denominator | Python/SQL assertions | UI hiển thị đúng. |
| **Data integration** | Dedup, event available_at, join refunds | SQL fixture/reconciliation | Tương tác người dùng. |
| **API contract** | Request filter app trả metric key/value/snapshot version | API test, schema check | Chart vẽ và đọc được. |
| **Component UI** | KPI VND, format, loading/empty/error | Component tests | Sử dụng thực trên device yếu. |
| **E2E browser** | Filter → KPI/chart/table/export nhất quán | Browser automation, trace | Người dùng hiểu biểu đồ. |
| **Performance device** | p50/p95, memory/long tasks theo tier | Device lab + real-user monitoring | Dữ liệu chính xác về định nghĩa. |
| **Human usability/accessibility** | Đọc số, focus, zoom, assistive tech | Task-based review | Hệ thống đủ nhanh trên mọi mạng. |

**Không có một tầng nào thay tất cả tầng còn lại.** Snapshot tests có thể bắt thay đổi CSS nhưng không chứng minh metric đúng; SQL assertions chứng minh số học một fixture nhưng không kiểm tooltip bị cắt.

### 14.3. Test concurrency và race condition giữa filter requests

Tình huống:

```text
t0: user chọn "app". Request A bắt đầu.
t1: user chọn "web". Request B bắt đầu.
t2: B trả về trước, UI hiển thị net web=450.000.
t3: A trả về sau, nhưng nếu không có guard,
    UI ghi đè net thành app=250.000
    trong khi dropdown vẫn hiển thị "web".
```

QA pass nếu sau `t3`:

- Filter trên UI vẫn là `web`;
- KPI và chart dùng `web`, net **450.000 VND**;
- Response A bị hủy hoặc bị bỏ qua vì đã stale đối với UI state;
- Không có lộ dữ liệu từ quyền/kênh khác;
- TTFU/filter-response measure không dừng ở t2 nếu widget còn đang dùng request version cũ.

Tối ưu tốc độ bằng caching hoặc parallel requests phải **bảo toàn tính nhất quán của state**.

### 14.4. Thử lỗi một cách chủ động

Thay vì chỉ test happy path, cần chèn lỗi vào fixture/staging:

- API 500 hoặc timeout;
- Snapshot không tồn tại/đã hết hạn;
- Một chart trả filter khác KPI;
- Event trùng ID, event đến muộn, refund không có capture;
- Missing currency, unavailable data, zero denominator;
- Network offline đúng lúc apply filter;
- Dữ liệu rất dài, số âm, chữ tiếng Việt nhiều dấu;
- Long task frontend khi render 10.000 điểm;
- Screen width nhỏ và zoom 200%;
- User đổi filter liên tục, back/forward navigation.

**Pass** nghĩa là ứng dụng **phát hiện và xử lý đúng trạng thái lỗi**: báo rõ, không giả dữ liệu, không khóa giao diện vĩnh viễn, có retry/fallback và log đủ để điều tra. Không chỉ đơn giản “không crash”.

## 15. Ma trận release gate: không có chuyện “đúng hai trong ba là đủ”

### 15.1. Ba cổng bắt buộc

| Cổng | Định nghĩa pass | Ví dụ fail gây BLOCK phát hành |
|:--|:--|:--|
| **P — Performance** | `p95` theo từng device tier trong ngân sách đã duyệt; failure/timeout rate hợp lệ; sample đủ và điều kiện benchmark rõ. | Mobile low-end p95 **6900 ms**, cao hơn ngưỡng minh họa **5000 ms**. |
| **D — Data correctness** | KPI/chart/table/export đối soát cùng snapshot/filter; event dedup, as-of, unit, timezone pass. | Display 680k nhưng header ghi as-of 15/12 00:00; hoặc app KPI 250k, chart 700k. |
| **U — Usability/readability** | Các tác vụ ưu tiên đọc được, thao tác được trên viewport/zoom/keyboard hỗ trợ; không mất đơn vị, trạng thái. | Net bị cắt chữ/đơn vị khi zoom hoặc filter không mở bằng bàn phím. |

**Release gate tổng hợp:**

\[
\boxed{
\mathrm{RELEASE\_PASS}=P\land D\land U.
}
\]

Nếu một cổng **FAIL**, kết quả là **HOLD/NO-GO** cho phạm vi phát hành có cổng bắt buộc, trừ khi có một **ngoại lệ rủi ro được phê duyệt rõ**, ghi phạm vi/nhóm bị ảnh hưởng, mitigation và thời hạn xử lý. Không tự loại mobile_low khỏi mẫu chỉ để đạt ngưỡng nếu đây là thiết bị người dùng thật.

### 15.2. Ma trận quyết định giả định của phiên bản dashboard

| Hạng mục | Kết quả minh họa | Trạng thái |
|:--|:--|:--|
| Desktop p95 | 1500 ≤2500 ms | Pass trong mẫu nhỏ |
| Mobile mid p95 | 3100 ≤3500 ms | Pass trong mẫu nhỏ |
| Mobile low p95 | **6900 >5000 ms** | **Fail** |
| Ledger net as-of15 | 700.000 VND và 6 order | Pass fixture nếu UI parity |
| Refund đến muộn | As-of16 net 680.000 VND | Pass fixture nếu restatement đúng |
| App filter | Net250k, gross550k, refund300k | Pass fixture nếu UI parity |
| Mobile zoom, keyboard | **Chưa chạy kiểm trên thiết bị thật** | **Not verified** |
| Data privacy/role | **Chưa thử trên ứng dụng thật** | **Not verified** |

**Không kết luận phát hành từ dữ liệu bài học**: đây là ví dụ cách lập bảng ra quyết định. Các mục “pass fixture” chỉ cho biết phép tính **trên dữ liệu giả định** đã nhất quán, **không phải giao diện thật đã được test**. Trạng thái phát hành tổng thể giả định là **HOLD**, vì ít nhất cổng mobile_low fail và usability chưa được xác minh.

### 15.3. Sắp thứ tự xử lý theo impact và bằng chứng

Nếu dashboard mobile_low chậm:

1. Bắt lại **trace tại đúng device tier/network/filter/snapshot** đang fail.
2. Phân biệt backend query, payload, main-thread JS, chart render, layout shift và cache.
3. Đo thay đổi từng giả thuyết, ví dụ:
   - Giảm số điểm chart gửi xuống bằng aggregate server-side đúng grain;
   - Lazy-load chi tiết sau khi KPI chính hữu ích;
   - Giảm thư viện/JS cần thiết ở lần đầu;
   - Virtualize bảng dài nhưng giữ export đầy đủ;
   - Tối ưu cache key/invalidation mà không trả snapshot sai.
4. Re-test **p50/p95/failure và dữ liệu** sau thay đổi, không chỉ thử một máy phát triển.
5. Giữ lại bảng p95 từng tier để không tối ưu desktop rồi làm mobile_low xấu thêm.

**Không suy nguyên nhân từ mỗi p95**: số p95 cho biết **nơi có triệu chứng**, còn nguyên nhân cần profiling và controlled experiments. Một đồ thị to không mặc định là nguyên nhân nếu trace cho thấy server giữ request 5 giây.

### 15.4. Rollout có điều kiện và rollback

Nếu release gate đạt và sản phẩm cho phép:

- Dùng canary cho một tỷ lệ người dùng/thiết bị đã xác định;
- Theo dõi speed, data parity, errors, missing as-of, filter mistakes và task completion;
- Có rollback toàn bộ frontend/metric/query/cache version nếu D hoặc U fail;
- Lưu log version và audit của phiên bản đã xem, tránh nhầm metric restatement với lỗi UI;
- Định nghĩa “stop” rõ trước rollout: ví dụ số lần hiển thị sai net **>0** trên các test đối soát quan trọng.

Không chứng minh tác động của dashboard lên hiệu suất quyết định chỉ bằng p95; muốn biết dashboard **giúp hành động tốt hơn** có thể cần thử nghiệm công việc, time-to-decision và outcome/SLA phù hợp.

## 16. Mẫu báo cáo QA một trang gửi người duyệt sản phẩm

> **Dashboard:** Net captured revenue theo ngày capture — phiên bản giả định v2  
> **Mục đích:** Trưởng nhóm kiểm tổng thu/hoàn, theo dõi theo ngày và kênh trước quyết định vận hành.  
> **Dữ liệu và snapshot:** 11 dòng ingest giả định, dedup thành event IDs; as-of **15/12/2026 00:00+07**, timezone `Asia/Ho_Chi_Minh`; tổng **gross 1.000.000**, **refund 300.000**, **net 700.000 VND**, **6 captured orders**.  
> **Tính đúng:** Bộ lọc app **250.000 VND**, web **450.000 VND**; refund đến muộn làm net snapshot 16/12 còn **680.000 VND**, phải hiển thị đúng as-of. Các con số chỉ mới được kiểm trên **fixture**, chưa phải giao diện production.  
> **Tốc độ:** Trong 10 runs/tier trước/sau, desktop p95 **2200→1500**, mobile mid **3550→3100**, mobile low **5500→6900 ms**; p95 tổng có thể xấu đi dù p50 chung cải thiện. Mẫu nhỏ nên chưa kết luận SLO ngoài thực địa.  
> **Khả năng đọc:** Cần xác minh thiết bị 360px và zoom/keyboard: KPI/đơn vị/as-of không bị cắt, chart có nhãn/bảng và filter đổi đồng bộ.  
> **Khuyến nghị phát hành:** **HOLD** cho nhóm mobile_low theo ngưỡng minh họa p95≤5000 ms và tới khi test readability/permission hoàn tất; đo trace, sửa bottleneck đúng tầng, kiểm regression dữ liệu và benchmark lại.  
> **Chủ sở hữu:** Product + Data + Frontend + QA cần ký nhận trên số liệu thực của môi trường triển khai, không dựa vào bài tập giả định.

Một báo cáo QA nên có:

```text
Dashboard + version:
Business owner:
Metric contract + SQL version:
Snapshot ID + as-of + timezone:
Device/browser/network/cache matrix:
n eligible / successes / failures:
TTFU p50/p95 by device and filter response:
Correctness fixture + actual reconciliation status:
Mobile/zoom/keyboard/readability task results:
Known limitations and uncertainty:
Release gates P/D/U and decision:
Blockers, owner, proposed change, re-test evidence:
Reviewed at / approved by:
```

**Trạng thái “chưa kiểm” không phải “đạt”**. Dashboard có thể chờ thêm thử nghiệm thiết bị; cách báo cáo trung thực là ghi **NOT VERIFIED**, không tô xanh dựa trên suy đoán.

## 17. Bài tập độc lập: QA dashboard chuyển đổi trên điện thoại 360 px

**Bài tập này là một ca riêng**, không gộp số liệu với bộ 60 runs và ledger O1–O7 ở trên. Bối cảnh là một dashboard hiển thị tỷ lệ hoàn tất đăng ký trên điện thoại cấu hình thấp, viewport **360×740 CSS px**.

### 17.1. Hợp đồng KPI và thời gian

- **Đơn vị đếm:** một `user_id` duy nhất thuộc cohort có event `view_signup` trong ngày **10/12/2026**, timezone `Asia/Ho_Chi_Minh`.
- **Bước `start_signup`:** user đã bắt đầu biểu mẫu **sau view**, trong vòng 24 giờ.
- **Bước `complete_signup`:** user hoàn tất sau view và sau start, trong 24 giờ từ view; bài tập giả định mọi sequence đều đúng thứ tự.
- **Chỉ số chính:** `completed_users / viewed_users`, không lấy `completed_events / view_events`.
- **Snapshot A:** `15/12/2026 00:00+07`.
- **Snapshot B:** `16/12/2026 00:00+07`.
- **As-of filter:** chỉ event có `available_at≤snapshot_as_of`; một event có `business_at` cũ nhưng đến muộn vẫn phải theo chính sách as-of.
- **Trạng thái dữ liệu:** một snapshot có thể restate nếu late event đến; không được gắn `FINAL` nếu watermark/source completeness chưa đạt policy.

### 17.2. Các event giả định

Sáu người dùng mã giả `U1–U6` đều xem trang:

| Nhóm sự kiện | Người dùng | Thời điểm sự kiện | Available_at |
|:--|:--|:--|:--|
| `view_signup` | U1, U2, U3, U4, U5, U6 | 10/12 09:00+07 | 10/12 09:01+07 |
| `start_signup` | U1, U2, U3, U5 | 10/12 09:10+07 | 10/12 09:11+07 |
| `complete_signup` — E011 | U1 | 10/12 09:30+07 | 10/12 09:31+07 |
| `complete_signup` — E012 | U2 | 10/12 09:30+07 | 10/12 09:31+07 |
| `complete_signup` — E012 (ingest lặp) | U2 | 10/12 09:30+07 | 10/12 09:31+07 |
| `complete_signup` — E013 | U5 | 10/12 09:30+07 | **15/12 09:00+07** |

Có **6 view events**, **4 start events**, **3 complete events duy nhất**, và **1 dòng ingest trùng E012**. Tổng raw records = **14**, có **13 event_ids duy nhất** khi đã nhìn đến Snapshot B. Mỗi user có đúng một view và tối đa một start/complete duy nhất trong bài; không tổng quát hóa giả định này cho sản phẩm có nhiều lần đăng ký.

Tại **Snapshot A 00:00 ngày 15/12**, E013 **chưa available**, nên chỉ có **2 user hoàn tất**. Tại **Snapshot B 00:00 ngày 16/12**, E013 đã available, nên có **3 user hoàn tất**. Cả hai điểm thời gian đều **đã qua cửa sổ 24 giờ sau view**, nhưng việc đến muộn chứng minh event maturity theo business time **khác** sự hoàn chỉnh của dữ liệu ingest.

### 17.3. Dữ liệu tốc độ cùng bài tập

Đây là **mười lần mở dashboard thành công trên cùng tier thiết bị**, với network/cache giả định được cố định giữa hai phiên bản. TTFU đo bằng milliseconds:

| Phiên bản | 10 lần mở, TTFU (ms) |
|:--|:--|
| **Trước** | 1800, 2000, 2250, 2500, 2700, 3000, 3400, 4000, 4700, 6000 |
| **Sau** | 1300, 1450, 1600, 1800, 2000, 2350, 2600, 3000, 3700, 5100 |

**Quy ước percentile:** p50 bằng median; p95 dùng **nearest-rank**, `rank=\lceil0,95n\rceil`. Giả định release gate p95 trên thiết bị này là **≤4500 ms** (ngưỡng nội bộ của bài tập, không phải chuẩn chung).

### 17.4. Phát hiện usability cần đánh giá

Một reviewer mở dashboard trên **360×740 CSS px**:

- Card KPI dùng chữ **“Chuyển đổi thành công”** nhưng hiển thị thành **“Chuyển…”**;
- Số được viết **“33%”** không có mẫu số hay số user;
- Dòng snapshot nằm cuối trang, không rõ số thuộc **Snapshot A hay B**;
- Nút **“Đặt lại bộ lọc”** bị sticky footer che khuất ở **zoom 200%**;
- Biểu đồ chỉ có tooltip hover, không có bảng dữ liệu.

**Không giả rằng đây là kết quả đã test trên thiết bị thật:** đây là mô tả lỗi giả định để người học quyết định cách kiểm và điều kiện phát hành.

### 17.5. Câu hỏi

1. Viết grain, target cohort, timezone, cửa sổ 24 giờ, snapshot as-of và công thức tỷ lệ chính. Tại sao không lấy `COUNT(complete events)` làm tử số?
2. Đếm **raw rows**, **distinct event_ids**, **viewed users**, **started users** và completed users ở Snapshot A.
3. Tính `view→start`, `view→complete` và `start→complete` ở **Snapshot A**; ghi rõ mẫu số.
4. Tính ba tỷ lệ tương ứng ở **Snapshot B**. Vì sao tỷ lệ chính thay đổi dù user cohort không đổi?
5. Nếu tính ngây thơ `raw complete event rows/viewed users` ở Snapshot A hoặc B mà không dedup, sẽ báo sai bao nhiêu?
6. Tính **p50/p95 nearest-rank** của bản trước và sau. Bản sau cải thiện bao nhiêu ms và bao nhiêu phần trăm theo mỗi chỉ số?
7. Bản sau có **đạt p95≤4500 ms** trên tier đã cho không? Có thể kết luận SLO production từ n=10 không?
8. Vì sao không được bỏ bản ghi timeout khỏi mẫu số nếu test thật có lỗi? Nêu ít nhất một metric kết hợp tốc độ và thành công.
9. Tìm tối thiểu **bốn lỗi readability/interaction** ở mục 17.4; nêu cách kiểm và hướng sửa không làm sai dữ liệu.
10. Nếu KPI ở Snapshot A hiển thị 2/6 nhưng chart ở Snapshot B hiển thị 3/6 trong cùng trang mà không ghi khác biệt, đó là lỗi loại gì?
11. Đề xuất **release decision P/D/U** với các bằng chứng trong đề; trạng thái nào đã biết, trạng thái nào chưa có test thực? Nếu phải chuyển quyết định cho quản lý, nên nói gì?
12. Viết một đoạn **4–6 câu** báo cáo dựa trên các phép tính, có as-of, thiết bị, lỗi và bước tiếp theo.

**Đừng xem lời giải trước khi tự tính:** trước tiên đối chiếu `event_id` và `available_at`, sau đó mới tính tỷ lệ; tốc độ có mẫu số **10 runs per version**, riêng biệt với **6 users** của KPI. Tuyệt đối không gộp hai mẫu số này.

## 18. Lời giải bài tập: từ event ledger đến quyết định release

### 18.1. Grain và số đếm theo snapshot

**Câu 1.** Grain KPI là **user duy nhất trong cohort xem trang ngày 10/12**, timezone `Asia/Ho_Chi_Minh`. Target `complete_signup` cần xảy ra trong 24 giờ sau view và theo đúng thứ tự funnel đã quy định. Snapshot A là **15/12 00:00+07**, B là **16/12 00:00+07**; chỉ dùng event available trước mỗi snapshot. Tỷ lệ:

\[
\mathrm{ViewToComplete}
=\frac{
\#\{\text{distinct users đã complete hợp lệ}\}
}{
\#\{\text{distinct users đã view hợp lệ}\}
}.
\]

**Không đếm dòng ingest** vì cùng `E012` có hai bản ghi; một user cũng có thể gửi nhiều event duplicate/retry.

**Câu 2.** Khi nhìn toàn bộ records của bài:

```text
Raw rows:             14
Distinct event IDs:   13
Distinct view users:   6
Distinct start users:  4
Distinct complete users eventual: 3

Tại Snapshot A:
  Raw rows available:        13
  Distinct event IDs:        12
  Viewed users:               6
  Started users:              4
  Completed users:            2
  E013 không có ở snapshot A.

Tại Snapshot B:
  Raw rows available:        14
  Distinct event IDs:        13
  Viewed users:               6
  Started users:              4
  Completed users:            3
  E013 đã đến, E012 vẫn chỉ đếm một.
```

### 18.2. Tỷ lệ funnel và dữ liệu đến muộn

**Câu 3.** Snapshot A:

\[
\mathrm{ViewToStart}
=\frac46
=\boxed{66,67\%}.
\]

\[
\mathrm{ViewToComplete_A}
=\frac26
=\boxed{33,33\%}.
\]

\[
\mathrm{StartToComplete_A}
=\frac24
=\boxed{50,00\%}.
\]

**Câu 4.** Snapshot B:

\[
\mathrm{ViewToStart}=\frac46=\boxed{66,67\%}
\quad(\text{không đổi}).
\]

\[
\mathrm{ViewToComplete_B}
=\frac36
=\boxed{50,00\%}.
\]

\[
\mathrm{StartToComplete_B}
=\frac34
=\boxed{75,00\%}.
\]

Cohort và window 24 giờ không đổi, nhưng `E013` có **business event time nằm trong window** và chỉ được ingest **sau Snapshot A**. Nếu snapshot A đã bị gắn `FINAL` dù nguồn còn có thể đến muộn, cần điều tra **data completeness policy**; không được tự giải thích sai khác bằng “người dùng mới chuyển đổi sau năm ngày” vì business_at của complete **vẫn là 10/12**.

**Câu 5 — lỗi không dedup:**

```text
Snapshot A:
  Raw complete rows = 3
    U1 E011 + U2 E012 + bản ingest trùng E012.
  Naive view→complete = 3/6 = 50,00%.
  Correct = 2/6 = 33,33%.
  Sai lệch = +16,67 điểm phần trăm.

Snapshot B:
  Raw complete rows = 4
    gồm E013 đến muộn.
  Naive view→complete = 4/6 = 66,67%.
  Correct = 3/6 = 50,00%.
  Sai lệch = +16,67 điểm phần trăm.
```

Tỷ lệ dùng distinct **user_id có đủ hành trình hợp lệ**, không chỉ `COUNT(DISTINCT event_id)` nếu một user có nhiều complete attempts; ở bộ này chúng tình cờ trùng sau dedup.

### 18.3. Tốc độ trước và sau, release gate

**Câu 6.** Với `n=10` và dữ liệu sắp tăng:

```text
Trước:
  Phần tử 5=2700, phần tử 6=3000.
  p50 = (2700+3000)/2 = 2850 ms.
  p95 nearest-rank = phần tử thứ 10 = 6000 ms.

Sau:
  Phần tử 5=2000, phần tử 6=2350.
  p50 = (2000+2350)/2 = 2175 ms.
  p95 nearest-rank = phần tử thứ 10 = 5100 ms.
```

Cải thiện:

\[
\Delta p50=2850-2175=\boxed{675\ \mathrm{ms}},
\quad
\frac{675}{2850}\approx\boxed{23,68\%}.
\]

\[
\Delta p95=6000-5100=\boxed{900\ \mathrm{ms}},
\quad
\frac{900}{6000}=\boxed{15,00\%}.
\]

**Câu 7.** Ngưỡng p95 nội bộ **4500 ms**, nhưng bản sau có `p95=5100 ms`:

```text
Excess over threshold = 5100−4500 = 600 ms.
Status for this lab fixture: FAIL (5100>4500).
```

Mặc dù cải thiện cả p50 và p95, **vẫn không đạt ngân sách tail**. Mười mẫu không đủ để chứng minh SLO production với độ tin cậy cao; đây là minh họa cảnh báo cần benchmark nhiều hơn và đo trên thiết bị thật.

**Câu 8.** Nếu có timeout, báo:

\[
\mathrm{UsefulWithinRate}
=\frac{\#\{\text{eligible runs có useful\_ready đúng }\le T\}}{
\#\{\text{eligible runs}\}
}.
\]

Một run timeout **không đạt**, không được xóa khỏi mẫu số. Đối với p95 chỉ tính trên run thành công, cần ghi rõ “conditional on successful runs” và báo timeout rate riêng.

### 18.4. Những lỗi khả năng đọc và trạng thái release

**Câu 9.**

| Lỗi giả định | Cách kiểm | Hướng sửa |
|:--|:--|:--|
| Nhãn “Chuyển đổi thành công” bị cắt thành “Chuyển…” | Screenshot/đọc đúng nhãn ở 360px, text scaling | Bố trí card dọc, cho nhãn nhiều dòng, không cắt mất nghĩa. |
| Số “33%” không có tử/mẫu | Kiểm người dùng giải thích metric | Hiển thị “2/6 người dùng · 33,33%” cùng kỳ và chú thích. |
| Snapshot ở cuối trang không rõ | Task xác định as-of | Đưa thời điểm chốt gần KPI, trạng thái provisional/final rõ. |
| Nút reset bị footer che ở zoom 200% | Keyboard/touch/zoom test | Reflow, tránh overlay, giữ reset reachable/focus. |
| Chart chỉ có tooltip hover | Tap/keyboard/screen reader | Bảng dữ liệu/tên biểu đồ và xem số không phụ thuộc hover. |

**Câu 10.** Khi KPI dùng Snapshot A (2/6) còn chart dùng Snapshot B (3/6) mà không ghi khác biệt, dashboard vi phạm **snapshot consistency**, có thể do caching/race condition hoặc query tách phiên bản. Dù từng widget có thể đúng trong snapshot riêng, **trang tổng thể đang gây hiểu sai**. Cần giữ một snapshot version chung hoặc thể hiện rõ khác biệt nếu nghiệp vụ cố tình so.

**Câu 11.** Kết luận:

- **Performance:** **FAIL theo gate giả định** p95 sau=5100 ms, vượt 4500.
- **Data correctness:** phép tính mẫu đã có đáp án, nhưng **chưa chứng minh UI thực hiển thị đúng**; trạng thái tối thiểu **NOT VERIFIED cho E2E**.
- **Usability/readability:** trong mô tả bài có lỗi rõ (nhãn cắt, reset che, hover-only); nếu đó là quan sát trên build phát hành thì **FAIL**; ở đây là fixture **giả định để làm QA**, chưa có run thật.
- **Release decision:** **HOLD/NO-GO theo điều kiện bài tập**; cần sửa/đo lại TTFU, kiểm đồng bộ as-of và chạy task-based test trên mobile/zoom/keyboard. Không thể biến trạng thái chưa kiểm thành pass.

**Câu 12. Kết luận mẫu:**

> “Dashboard chuyển đổi cho cohort ngày **10/12/2026** có **6 người xem** và **4 người bắt đầu**; theo snapshot **15/12 00:00+07**, có **2 người hoàn tất (33,33%)**, còn theo snapshot **16/12 00:00+07** có **3 người hoàn tất (50%)** do một event hợp lệ đến muộn. Một bản ghi hoàn tất bị ingest trùng nên phải dedup trước khi tính tỷ lệ. Trên mẫu mười lần mở mobile giả định, bản sau cải thiện median **2850→2175 ms**, nhưng p95 **5100 ms** vẫn vượt ngưỡng **4500 ms**. Màn hình mô tả còn cắt nhãn KPI, thiếu mẫu số/as-of và che nút reset ở zoom 200%; cần kiểm bằng thiết bị thật trước khi xác nhận lỗi đã hết. Đề xuất **HOLD** theo release gate của bài và kiểm lại đồng thời hiệu năng, dữ liệu cùng snapshot và khả năng thao tác.”

## 19. Python độc lập để người học tự kiểm bài tập

Đoạn code dưới **tự tạo đúng 14 dòng event** và **20 lần mở tốc độ** của bài tập, không phụ thuộc bất kỳ biến `events`, `runs` hay `net_by_capture_day` nào trong bài chính. Mục đích là giúp người học đối chiếu số học, không khẳng định đã chạy hoặc đã QA môi trường thật.

### 19.1. Dựng ledger funnel, đếm theo user và as-of

```python
import math
from statistics import median
import pandas as pd

VIEW_AT = "2026-12-10T09:00:00+07:00"
VIEW_AVAILABLE = "2026-12-10T09:01:00+07:00"
START_AT = "2026-12-10T09:10:00+07:00"
START_AVAILABLE = "2026-12-10T09:11:00+07:00"
COMPLETE_AT = "2026-12-10T09:30:00+07:00"
COMPLETE_AVAILABLE = "2026-12-10T09:31:00+07:00"

practice_events = []
for seq,user in enumerate(
    ["U1","U2","U3","U4","U5","U6"],start=1
):
    practice_events.append(
        (f"E{seq:03d}",user,"view_signup",
         VIEW_AT,VIEW_AVAILABLE)
    )
for seq,user in zip(
    range(7,11),["U1","U2","U3","U5"]
):
    practice_events.append(
        (f"E{seq:03d}",user,"start_signup",
         START_AT,START_AVAILABLE)
    )
practice_events += [
    ("E011","U1","complete_signup",
     COMPLETE_AT,COMPLETE_AVAILABLE),
    ("E012","U2","complete_signup",
     COMPLETE_AT,COMPLETE_AVAILABLE),
    # Bản ingest lặp E012, KHÔNG phải một complete mới.
    ("E012","U2","complete_signup",
     COMPLETE_AT,COMPLETE_AVAILABLE),
    ("E013","U5","complete_signup",
     COMPLETE_AT,"2026-12-15T09:00:00+07:00"),
]
cols = [
    "event_id","user_id","event_type",
    "event_at","available_at"
]
log = pd.DataFrame(practice_events,columns=cols)
for name in ["event_at","available_at"]:
    log[name] = pd.to_datetime(log[name],utc=True)

assert len(log) == 14
assert log["event_id"].nunique() == 13
assert log["user_id"].nunique() == 6
assert log["event_type"].value_counts().to_dict() == {
    "view_signup":6,
    "start_signup":4,
    "complete_signup":4,  # Có bản ingest lặp.
}

def funnel_as_of(log_table,as_of_local):
    cutoff = pd.Timestamp(as_of_local)
    if cutoff.tzinfo is None:
        raise ValueError("Need timezone-aware as_of")
    available = log_table.loc[
        log_table["available_at"].le(cutoff)
    ].copy()
    # Kiểm một event_id không có payload xung đột.
    invariant_cols = ["user_id","event_type","event_at"]
    conflicts = available.groupby("event_id")[
        invariant_cols
    ].nunique(dropna=False).gt(1)
    if conflicts.any().any():
        raise ValueError("conflicting duplicated event_id")
    available = (
        available.sort_values(["event_id","available_at"])
        .drop_duplicates("event_id",keep="first")
    )

    def first_by_user(event_name):
        return (
            available.loc[
                available["event_type"].eq(event_name)
            ]
            .groupby("user_id")["event_at"]
            .min()
        )

    views = first_by_user("view_signup")
    starts = first_by_user("start_signup")
    completes = first_by_user("complete_signup")
    viewed = len(views)
    started = 0
    finished = 0
    for user,view_at in views.items():
        start_at = starts.get(user,pd.NaT)
        end_of_window = view_at + pd.Timedelta(hours=24)
        started_ok = (
            pd.notna(start_at)
            and view_at <= start_at < end_of_window
        )
        if started_ok:
            started += 1
            complete_at = completes.get(user,pd.NaT)
            if (
                pd.notna(complete_at)
                and start_at <= complete_at < end_of_window
            ):
                finished += 1
    if viewed == 0:
        return {
            "viewed":0,"started":0,"completed":0,
            "view_to_complete":None,
            "available_unique_events":len(available),
        }
    return {
        "viewed":viewed,
        "started":started,
        "completed":finished,
        "view_to_start":started/viewed,
        "view_to_complete":finished/viewed,
        "start_to_complete": (
            finished/started if started else None
        ),
        "available_unique_events":len(available),
    }

snapshot_a = funnel_as_of(
    log,"2026-12-15T00:00:00+07:00"
)
snapshot_b = funnel_as_of(
    log,"2026-12-16T00:00:00+07:00"
)
assert snapshot_a["available_unique_events"] == 12
assert snapshot_b["available_unique_events"] == 13
assert (snapshot_a["viewed"],
        snapshot_a["started"],
        snapshot_a["completed"]) == (6,4,2)
assert (snapshot_b["viewed"],
        snapshot_b["started"],
        snapshot_b["completed"]) == (6,4,3)
assert math.isclose(
    snapshot_a["view_to_complete"],1/3
)
assert math.isclose(
    snapshot_b["view_to_complete"],1/2
)
assert math.isclose(
    snapshot_a["start_to_complete"],1/2
)
assert math.isclose(
    snapshot_b["start_to_complete"],3/4
)
assert math.isclose(
    snapshot_a["view_to_start"],2/3
)
assert math.isclose(
    snapshot_b["view_to_start"],2/3
)
print("Snapshot A:",snapshot_a)
print("Snapshot B:",snapshot_b)
```

**Giải thích:** hàm tạo funnel dùng `user_id` và thứ tự `view→start→complete`, không chỉ tổng event types. Điều này giúp nhận đúng **grain**. Với hệ thống thật, còn cần quy tắc **first eligible journey, multiple sessions, identity continuity, event late arrival và cohort maturity**; bài tập chỉ có một lượt/người nên chưa minh họa hết.

### 19.2. Kiểm raw count bị thổi bởi duplicate

```python
def naive_raw_complete_rows(ledger,as_of_local):
    cutoff = pd.Timestamp(as_of_local)
    available = ledger.loc[
        ledger["available_at"].le(cutoff)
    ]
    return int(
        available["event_type"].eq(
            "complete_signup"
        ).sum()
    )

assert naive_raw_complete_rows(
    log,"2026-12-15T00:00:00+07:00"
) == 3
assert naive_raw_complete_rows(
    log,"2026-12-16T00:00:00+07:00"
) == 4
assert math.isclose(3/6-2/6,1/6)
assert math.isclose(4/6-3/6,1/6)

print("Wrong if not dedup A:",3/6)
print("Correct A:",snapshot_a["view_to_complete"])
print("Wrong if not dedup B:",4/6)
print("Correct B:",snapshot_b["view_to_complete"])
```

**Chú ý:** đếm `DISTINCT event_id` chỉ loại **retry/ingest trùng**. Nếu cùng user hoàn thành nhiều lần với các event IDs hợp lệ, phải quyết định **distinct users hoặc attempts** theo KPI contract, không coi mọi event riêng là một “người dùng mới”.

### 19.3. Tính percentile độc lập và release gate

```python
before_ms = [
    1800,2000,2250,2500,2700,
    3000,3400,4000,4700,6000
]
after_ms = [
    1300,1450,1600,1800,2000,
    2350,2600,3000,3700,5100
]
assert len(before_ms) == len(after_ms) == 10
assert all(v>0 for v in before_ms+after_ms)

def p_nearest_rank(values,p):
    if not values or not (0<p<=1):
        raise ValueError("bad percentile input")
    ordered = sorted(values)
    return ordered[math.ceil(p*len(ordered))-1]

before_p50 = median(before_ms)
after_p50 = median(after_ms)
before_p95 = p_nearest_rank(before_ms,.95)
after_p95 = p_nearest_rank(after_ms,.95)
assert before_p50 == 2850
assert after_p50 == 2175
assert before_p95 == 6000
assert after_p95 == 5100

absolute_p50_saved = before_p50 - after_p50
absolute_p95_saved = before_p95 - after_p95
relative_p50_saved = absolute_p50_saved/before_p50
relative_p95_saved = absolute_p95_saved/before_p95
assert absolute_p50_saved == 675
assert absolute_p95_saved == 900
assert math.isclose(
    relative_p50_saved,0.23684210526315788
)
assert math.isclose(relative_p95_saved,0.15)

P95_GATE_MS = 4500
perf_pass = after_p95 <= P95_GATE_MS
assert perf_pass is False
print(
    "Before p50/p95:",before_p50,before_p95
)
print(
    "After p50/p95:",after_p50,after_p95
)
print(
    "Relative improvements:",
    100*relative_p50_saved,100*relative_p95_saved
)
print("P gate pass?",perf_pass)
```

### 19.4. Bài học về ba trạng thái release

Trong một hệ thống thật, cần có enum:

```text
PASS          : Đã kiểm với bằng chứng đạt tiêu chí.
FAIL          : Có bằng chứng vi phạm tiêu chí.
NOT_VERIFIED  : Chưa kiểm đủ, không thể coi là PASS.
```

Không ép `NOT_VERIFIED` thành `PASS` khi tổng hợp. Một phương án an toàn:

```python
def release_decision(performance,data,usability):
    valid = {"PASS","FAIL","NOT_VERIFIED"}
    statuses = (performance,data,usability)
    if any(s not in valid for s in statuses):
        raise ValueError("Unknown QA status")
    if all(s == "PASS" for s in statuses):
        return "GO"
    return "HOLD"

assert release_decision(
    "FAIL","NOT_VERIFIED","NOT_VERIFIED"
) == "HOLD"
assert release_decision(
    "PASS","PASS","NOT_VERIFIED"
) == "HOLD"
assert release_decision(
    "PASS","PASS","PASS"
) == "GO"
```

**Hàm chỉ là policy demo**; các ngoại lệ release risk acceptance phải được định nghĩa ngoài code, có người phê duyệt và bằng chứng. Không sửa `perf_pass` thành `True` chỉ để phù hợp deadline phát hành.

## 20. Checklist cuối: có thật sự dùng được trên màn hình mục tiêu?

### 20.1. Chuẩn bị benchmark tốc độ

- [ ] Xác định **tác vụ chính** người dùng cần hoàn tất, không đo “có trang HTML” thay “dữ liệu hữu ích”.
- [ ] TTFU có `start/end event` rõ: đúng KPI, chart, filter, as-of và có thể thao tác.
- [ ] Ghi `run_id, device_tier, viewport, browser, OS, network, cache, snapshot, filter, version`.
- [ ] Không dùng network timing/backend p95 làm proxy hoàn toàn cho trải nghiệm frontend.
- [ ] Có benchmark riêng **desktop, mobile_mid, mobile_low** và các tier thực tế khác nếu người dùng cần.
- [ ] Phân biệt **cold vs warm**, kiểm cache key/TTL/invalidation.
- [ ] Ghi **n** mỗi nhóm, cách chọn mẫu, điều kiện so phiên bản và các thất bại.
- [ ] Khóa định nghĩa **p50, p95 nearest-rank hay interpolated**, không so các thuật toán percentile khác nhau.
- [ ] Báo timeout/failure rate, không xóa run lỗi khỏi mẫu số của success rate.
- [ ] Có kiểm **filter-response latency**, không chỉ initial load.
- [ ] Kiểm main-thread blocking, chart render, payload size, long tasks và network profile.
- [ ] Có **trace** cho phần đuôi chậm, kiểm trên thiết bị thật nếu định phát hành cho nhóm đó.
- [ ] Không cho median chung tốt che mobile_low p95 xấu hoặc thay đổi cơ cấu thiết bị.
- [ ] Không suy kết luận production từ 10 runs giả định; tăng sample và xem bất định.

### 20.2. Hợp đồng dữ liệu và tính chính xác

- [ ] Metric key, tử/mẫu hoặc gross/refund/net được định nghĩa, có unit và owner.
- [ ] Biết metric tính **theo ngày gì**: event business day, capture cohort day hay ngày ghi nhận kế toán.
- [ ] Timezone là `Asia/Ho_Chi_Minh` hoặc timezone được duyệt, không trộn UTC date với local date.
- [ ] Có `snapshot_id, as_of, available_at, source watermark` và chính sách restatement/late events.
- [ ] Dedup stable IDs trước aggregate; event_id trùng nhưng payload xung đột phải được xử lý.
- [ ] Join fact với dimension ở **đúng grain**, không nhân tiền/giao dịch khi dimension 1:N.
- [ ] Kiểm refund theo đúng order, loại canceled không capture, tránh double count full/partial refund.
- [ ] Không tự đổi VND thành nghìn/triệu VND mà quên nhãn đơn vị.
- [ ] Các trạng thái `0`, empty, NA, API error, provisional, final khác nhau và được hiển thị rõ.
- [ ] Chart và KPI đối soát **cùng filter, cohort, snapshot, metric version**.
- [ ] Khi filter channel app, KPI/net trong chart/table/export đều nhất quán theo capture channel.
- [ ] Cache có phân vùng theo quyền truy cập, filter, snapshot/timezone và metric semantics; không lộ dữ liệu chéo.
- [ ] Không dùng tốc độ cache trả snapshot cũ làm bằng chứng dashboard ready đúng dữ liệu.
- [ ] Có QA cho ngày đến muộn, refund phát sinh sau capture, dữ liệu trùng và outlier.
- [ ] Snapshot lịch sử không bị “sửa im lặng” mà không lưu version hoặc giải thích restatement.

### 20.3. Khả năng đọc, tương tác và tiếp cận

- [ ] Người dùng nhận ra **tên KPI, giá trị, đơn vị, kỳ và as-of** trong vùng màn hình đầu.
- [ ] Mobile ưu tiên KPI và filter chính trước phần chi tiết; không bắt cuộn qua đồ trang trí.
- [ ] Kiểm ở kích thước viewport và text scaling mục tiêu, gồm **360 CSS px, zoom 200%** khi liên quan.
- [ ] Văn bản tiếng Việt có dấu và nhãn dài không bị cắt mất nghĩa; số lớn có phân cách, không rơi chữ.
- [ ] Đã kiểm **tương phản thực tế**, màu không là tín hiệu duy nhất, trạng thái có text.
- [ ] Không dùng cột bar có trục bị cắt để phóng đại chênh lệch; đơn vị/trục/ngày được hiển thị.
- [ ] Tooltip chart không hover-only; có **bảng dữ liệu/nhãn thay thế** và tương tác keyboard khi cần.
- [ ] Nút filter/reset, bảng, drill-down reachable với touch và keyboard; focus nhìn thấy.
- [ ] Không có overlay/sticky footer che action ở zoom/text scaling.
- [ ] Khi filter đổi nhanh, response cũ không ghi đè state mới.
- [ ] Loading/empty/error/permission states rõ và có thể phục hồi, không ngụy trang lỗi thành zero.
- [ ] Export có đúng **filter, snapshot, unit, timezone**, không chỉ số dòng đang visible do virtualization.
- [ ] Có kiểm trên thiết bị thật và/hoặc người dùng đại diện, không chỉ ảnh desktop co nhỏ.

### 20.4. Báo cáo và quyết định phát hành

- [ ] Kết quả ba cổng **P (performance), D (data correctness), U (usability)** được công bố riêng.
- [ ] Có giá trị `PASS, FAIL, NOT_VERIFIED` đúng theo bằng chứng, không tô xanh những chỗ chưa test.
- [ ] Có thử ít nhất một **lỗi dữ liệu có chủ ý** để xem hệ thống phát hiện đúng.
- [ ] Có baseline, scope, n, tác vụ, phương pháp percentile, trace/screenshots và người kiểm.
- [ ] Có quyền hạn ký duyệt, ticket lỗi, mức nghiêm trọng, owner, thời hạn và kế hoạch test lại.
- [ ] Bản phát hành mới không được cải thiện desktop bằng cách làm mobile nhóm trọng yếu xấu đi mà không có quyết định rủi ro rõ.
- [ ] Mọi test fixture dùng dữ liệu giả định/đã ẩn PII, quyền xem dashboard/export được kiểm riêng.
- [ ] Nếu thử nghiệm hồi cứu, không dùng actual đến sau as-of để tuyên bố dashboard khi đó chính xác.
- [ ] Có kế hoạch canary, rollback và giám sát dữ liệu/performance sau phát hành.
- [ ] Không biến việc viết bài và readback thành tuyên bố đã chạy E2E/Content QA: đây là hai công đoạn khác nhau.

### 20.5. Mẫu kết luận ngắn của chuyên viên phân tích

> “Dashboard cần đạt đồng thời **tốc độ, tính đúng của chỉ số và khả năng đọc trên thiết bị mục tiêu**. Ở bộ số TTFU giả định 60 runs, bản mới cải thiện desktop và mobile trung cấp nhưng mobile cấu hình thấp xấu đi từ p95 **5500 lên 6900 ms**, vượt ngưỡng nội bộ minh họa **5000 ms**. Ở bộ ledger giả định, snapshot **15/12 00:00+07** có net **700.000 VND** sau khi dedup và trừ refund đúng, còn snapshot **16/12** là **680.000 VND** vì một sự kiện hoàn tiền đến muộn; cả KPI, biểu đồ, bảng và xuất dữ liệu phải phản ánh cùng bộ lọc/as-of. Mọi con số, snapshot và tiêu chí ở đây là **fixture học tập**, không phải kết quả kiểm trên ứng dụng thật. Trước khi phát hành cần trace nhóm mobile yếu, sửa bottleneck đúng tầng, đối soát KPI và thử đọc/thao tác tại viewport/zoom/keyboard mà người dùng thực sự sử dụng.”

**Ghi nhớ:** Dashboard hỗ trợ quyết định chỉ hữu ích khi **nhanh đủ để dùng**, **đúng theo hợp đồng dữ liệu**, và **đọc–thao tác được trên màn hình thực tế**. Đo API latency không thay TTFU; p50 tốt không xóa lỗi p95 của nhóm mobile thấp; số dashboard “đúng” mà không có `as_of`/filter/grain vẫn có thể làm người dùng hiểu sai. Với DATA_ANALYTICS, một lần QA thành công là một **chuỗi chứng cứ kiểm được** từ event nguồn → metric contract → query/snapshot → widget/filter → thao tác của người sử dụng → quyết định phát hành, không phải chỉ là một giao diện trông đẹp.







