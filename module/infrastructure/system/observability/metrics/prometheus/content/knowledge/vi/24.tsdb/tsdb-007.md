# Tombstone và khác biệt giữa đánh dấu xóa với thu hồi dung lượng

## 1. Vấn đề thực tế: “Đã xóa dữ liệu, vì sao ổ đĩa vẫn đầy?”

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ scrape, service discovery và relabeling, thiết kế metrics/labels, truy vấn PromQL, xây dựng recording/alerting rules, quan sát qua Grafana đến quản trị TSDB và xử lý hiệu năng, cardinality. Một tình huống vận hành đặc biệt dễ gây hiểu nhầm là:

> Một metric có nhãn động tạo ra hàng triệu time series. Người vận hành gọi HTTP API xóa những series không cần thiết. Truy vấn Grafana không còn thấy dữ liệu cũ, nhưng dung lượng thư mục TSDB hoặc dung lượng ổ đĩa gần như chưa thay đổi.

Điều này **không tự chứng minh lệnh xóa bị lỗi**. Trong Prometheus TSDB, cần phân biệt:

1. **Đánh dấu xóa (logical deletion)**: dữ liệu thuộc những series/khoảng thời gian được chọn sẽ không còn được trả về như những samples hợp lệ khi truy vấn; dấu xóa có thể tồn tại dưới dạng **tombstone**.
2. **Thu hồi không gian lưu trữ (physical reclamation)**: các chunks/blocks chứa dữ liệu bị xóa được ghi lại hoặc loại bỏ để **bytes thực sự không còn cần thiết trên đĩa**.
3. **Ngăn dữ liệu xấu tiếp tục sinh ra**: nếu exporter vẫn công bố series với những nhãn cũ, Prometheus **vẫn tiếp tục ingest samples mới** sau khoảng đã xóa.

**Thông điệp trung tâm:** một series **biến mất khỏi kết quả PromQL** chưa đồng nghĩa **byte lưu trữ đã được thu hồi**; và byte được thu hồi khỏi một nhóm block chưa đồng nghĩa **dung lượng ổ đĩa toàn hệ thống sẽ giảm theo cùng tỷ lệ**.

### 1.1. Mục tiêu học tập

Sau bài thuộc chương **TSDB**, bạn sẽ:

- Hiểu Head, WAL, chunks, immutable blocks, index, tombstone, compaction và retention.
- Giải thích cách tombstone biểu diễn **series nào, khoảng thời gian nào** bị xóa.
- Phân biệt tác động của `delete_series`, `clean_tombstones`, compaction và retention tới **khả năng truy vấn** và **dung lượng đĩa**.
- Biết vì sao metadata của series có thể còn xuất hiện trong HTTP API sau khi mẫu đã bị xóa.
- Lập kế hoạch xóa dữ liệu có phạm vi hẹp, kiểm chứng trước/sau và tránh mất dữ liệu ngoài ý muốn.
- Chọn đúng giải pháp khi vấn đề thật là **cardinality**, **sai nhãn**, **ổ đĩa đầy** hay **quy định retention**.
- Hiểu giới hạn của local delete đối với WAL, backup, remote storage và những mẫu vẫn đang được scrape.

### 1.2. Những hiểu lầm phải bỏ ngay từ đầu

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Gọi `delete_series` thành công là có ngay dung lượng trống.” | **Sai** | API đánh dấu dữ liệu bị xóa; xử lý vật lý xảy ra sau đó. |
| “Có tombstone tức là chunk chứa sample đã bị xóa khỏi filesystem.” | **Sai** | Tombstone thường ghi phạm vi xóa tách khỏi chunk segments. |
| “`clean_tombstones` là một dạng PromQL để bỏ bớt series.” | **Sai** | Đây là **Admin HTTP API** có tác động tới local TSDB. |
| “Sau xóa, `/series` không bao giờ còn thấy label set đó.” | **Sai** | Series metadata có thể còn được trả lại; đây là chi tiết triển khai. |
| “Xóa dữ liệu cũ sẽ ngăn exporter tạo dữ liệu mới.” | **Sai** | Phải sửa nguồn instrumentation/relabeling để ngăn dữ liệu mới. |
| “Tombstone giống dấu stale NaN khi một target mất scrape.” | **Sai** | Staleness và deletion là hai cơ chế riêng. |
| “Retention và xóa theo selector giống nhau.” | **Sai** | Retention giới hạn lịch sử theo thời gian/dung lượng; delete API chọn series và khoảng thời gian. |

## 2. Kiến trúc TSDB: dữ liệu được lưu ở đâu?

Một local Prometheus TSDB không chỉ là một file chứa tất cả samples. Mô hình khái niệm:

```mermaid
flowchart LR
    E["Exporters /metrics"] -->|scrape| P["Prometheus ingest"]
    P --> H["Head: samples mới<br/>in-memory / chunks_head"]
    P --> W["WAL: ghi trước<br/>phục hồi khi restart"]
    H -->|block compaction| B["TSDB immutable blocks<br/>chunks + index + meta.json"]
    B --> Q["PromQL / Grafana"]
    H --> Q
    D["Admin delete_series"] --> T["Tombstones / deletion intervals"]
    T --> Q
    T --> C["Compaction / clean_tombstones"]
    C --> B
    R["Retention"] -->|loại block cũ| B
```

Sơ đồ mô tả **mối quan hệ chức năng**, không phải thứ tự I/O chính xác của một phiên bản TSDB. Ví dụ, tombstone có thể ảnh hưởng dữ liệu ở Head và block, còn WAL/head compaction có các cơ chế riêng.

### 2.1. Cấu trúc thư mục minh họa

Trong nhiều bản Prometheus, thư mục dữ liệu có dạng:

```text
/var/lib/prometheus/
├── 01K...BLOCK_A/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01K...BLOCK_B/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000001
    └── 000000002
```

Đây là sơ đồ **minh họa**, không phải cây thư mục trích xuất từ hệ thống thật. Tên block thường là ULID; không phải block nào cũng có file tombstones. Tùy phiên bản/feature, còn có thể xuất hiện những thư mục khác.

| Thành phần | Vai trò chính | Vì sao quan trọng khi xóa? |
| --- | --- | --- |
| **Head** | Tiếp nhận samples mới, duy trì dữ liệu gần hiện tại | Dữ liệu đang ingest có thể chưa nằm trong persistent block; xóa dữ liệu cũ không ngừng ingest mới. |
| **WAL** (*write-ahead log*) | Ghi nhận dữ liệu phục vụ phục hồi sau lỗi/restart | Không thể coi “đã xóa sample qua query” là WAL đã lập tức giảm kích thước. |
| **`chunks_head`** | Chunks được lưu/mmap cho dữ liệu gần hiện tại | Là một nguồn sử dụng đĩa ngoài persistent blocks. |
| **Block directory** | Lưu một khoảng lịch sử với `chunks`, `index`, `meta.json` | Dữ liệu sample đã nén có thể nằm chung segment với những series khác. |
| **`chunks/`** | Chứa dữ liệu sample nén theo chunks trong segment files | Không thể đơn giản “xóa một sample” bằng cách xóa một file chunk nếu nó còn dữ liệu khác. |
| **`index`** | Ánh xạ tên metric và labels tới series/chunks | Danh tính series có thể còn được chỉ mục biết sau logical deletion. |
| **`tombstones`** | Mô tả những khoảng mẫu đã bị đánh dấu xóa | Để query tránh trả sample bị xóa trong lúc dữ liệu vật lý chưa được viết lại. |
| **`meta.json`** | Metadata khối, khoảng thời gian, compaction và thông tin liên quan | Hữu ích khi kiểm tra block ranges; không nên tự sửa. |

Các samples thường được gom thành **block ban đầu khoảng hai giờ**, rồi các blocks nhỏ được compaction thành blocks dài hơn ở nền. Quy mô và lịch compaction thực tế phụ thuộc phiên bản/cấu hình; không coi một block luôn cố định hai giờ sau mọi lần compact.

### 2.2. Vì sao ghi dữ liệu thành immutable blocks?

TSDB hướng tới ghi liên tục và đọc dữ liệu theo thời gian với khả năng nén cao. Dữ liệu samples được nhóm vào chunks/segments và index; cách lưu này hiệu quả cho truy vấn và retention, nhưng **không tối ưu cho việc chỉnh từng sample tại chỗ** như cập nhật một dòng trong bảng quan hệ.

Nếu một chunk chứa các samples cần giữ và samples cần xóa xen kẽ, không thể lấy số byte của các samples bị xóa làm số byte có thể lập tức `unlink` khỏi filesystem. Prometheus cần cơ chế **đánh dấu xóa trước** rồi, khi thích hợp, **viết lại dữ liệu cần giữ** để loại bỏ samples không cần nữa.

### 2.3. Ba nhóm dung lượng cần theo dõi

Trước khi kết luận một thao tác cleanup “không hiệu quả”, phân biệt:

```text
Dung lượng TSDB local = persistent blocks
                      + WAL / checkpoint
                      + head chunks
                      + thư mục phụ trợ
                      + chi phí filesystem / ảnh hưởng khác
```

Thư mục **WAL và chunks_head** không phải cùng một loại dữ liệu với blocks đã được compact. Ngay cả khi cleanup làm giảm một block, tổng dung lượng vẫn có thể tiếp tục tăng do ingest mới, WAL hay những blocks khác.

## 3. Tombstone chính xác là gì?

Một **tombstone** là thông tin chỉ ra dữ liệu của **một series** bị loại khỏi truy vấn trong **một hoặc nhiều khoảng thời gian**. Ở mức cấu trúc khái niệm:

```text
Tombstone:
    series_ref  = định danh nội bộ của series trong ngữ cảnh block/Head
    min_time    = thời điểm bắt đầu khoảng đánh dấu xóa
    max_time    = thời điểm kết thúc khoảng đánh dấu xóa
```

Ví dụ:

```text
Series:
  http_requests_total{job="checkout",instance="checkout-a",route="/orders"}

Khoảng bị đánh dấu:
  10:00:00Z tới 12:00:00Z trong một ngày được chọn

Ý nghĩa:
  Các samples của series có timestamp nằm trong khoảng xóa
  sẽ không còn được query trả về như dữ liệu còn hiệu lực.
```

Đây không phải một metric tên `tombstone` được exporter công bố, cũng không phải giá trị số được gán vào từng sample.

### 3.1. Tombstone không giống staleness marker

| Tiêu chí | Tombstone | Staleness marker |
| --- | --- | --- |
| Vì sao xuất hiện? | Thao tác delete/cleanup dữ liệu TSDB | Prometheus nhận biết một series/target không còn cập nhật theo quy tắc staleness |
| Phạm vi | Một hoặc nhiều **khoảng thời gian** của series | Một mốc đánh dấu series không còn khả dụng cho instant query |
| Mục tiêu | Loại dữ liệu đã được chỉ định khỏi truy vấn và chuẩn bị cleanup | Tránh dùng sample cũ như dữ liệu hiện tại |
| Điều khiển thường gặp | Admin API `delete_series` | Scrape, service discovery, lookback/staleness |
| Có thu hồi disk ngay? | **Không** chỉ vì có tombstone | **Không** phải công cụ thu hồi dung lượng |

Ví dụ exporter biến mất khỏi service discovery, `up` có thể không còn xuất hiện trong instant vector sau staleness. Điều đó **không đồng nghĩa TSDB đã xóa toàn bộ lịch sử của exporter**. Ngược lại, khi xóa lịch sử với tombstone, exporter có thể tiếp tục gửi samples mới trong những lần scrape sau.

### 3.2. Vì sao tombstone là một lớp tách biệt?

Tombstone cho phép TSDB **ngừng hiển thị dữ liệu đã chọn** mà chưa phải ghi lại ngay toàn bộ chunks/index. Điều này tách nhu cầu **logical correctness của query** khỏi nhu cầu **vật lý hóa thay đổi trên đĩa**.

Đặc điểm đánh đổi:

- Truy vấn phải tôn trọng khoảng xóa.
- Dữ liệu vật lý vẫn có thể chiếm chỗ trước khi được rewrite/compaction.
- Metadata của series có thể tiếp tục xuất hiện trong một số API khám phá.
- Số lượng tombstone và lượng dữ liệu đánh dấu có thể khiến công việc cleanup/compaction tốn tài nguyên.

**Không nên tạo hàng triệu thao tác xóa nhỏ theo lịch liên tục** để thay cho một chính sách ingestion/retention đúng. Nếu nguồn sinh cardinality cao chưa được sửa, tombstone sẽ không giải quyết được vấn đề tăng series dài hạn.

## 4. Một ví dụ mẫu: chỉ xóa một đoạn lịch sử

Giả sử trong một lab có series counter `lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-a"}` với các samples:

| Timestamp (UTC) | Giá trị counter |
| --- | ---: |
| 09:59 | 100 |
| 10:15 | 110 |
| 10:45 | 140 |
| 11:30 | 180 |
| 12:01 | 200 |
| 13:00 | 260 |

Người vận hành chỉ muốn xóa khoảng **10:00–12:00 UTC** trong ngày lab. Tại thời điểm ví dụ này:

| Trạng thái | 09:59 | 10:15 | 10:45 | 11:30 | 12:01 | 13:00 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước thao tác | 100 | 110 | 140 | 180 | 200 | 260 |
| Sau logical delete thành công | 100 | *ẩn* | *ẩn* | *ẩn* | 200 | 260 |

**Lưu ý:** bảng cho thấy ý nghĩa chọn khoảng xóa, không phải cam kết rằng mọi giá trị PromQL `rate()` hoặc `increase()` sau đó sẽ giống cách trừ trực tiếp hai mẫu còn lại. Các hàm range có xử lý reset và ngoại suy; khi thiếu mẫu giữa khoảng, kết quả có thể thiếu hoặc sai khác so với trước xóa.

### 4.1. Điều gì thay đổi ngay từ góc nhìn truy vấn?

- Query lấy mẫu ở 10:45 **không nên còn trả sample 140** từ dữ liệu đã bị xóa.
- Query tại 09:59 hoặc 13:00 vẫn có thể lấy sample còn hợp lệ theo quy tắc lookback/staleness, nếu không có thay đổi khác.
- Một range query nhìn qua 09:59–13:00 có thể thấy **khoảng trống dữ liệu**; vẽ đường nối trong Grafana không làm dữ liệu bị xóa tồn tại trở lại.
- Những hàm như `rate()` cần đủ mẫu không bị xóa trong cửa sổ. Sau xóa có thể xuất hiện kết quả rỗng hoặc không so sánh được với baseline.

### 4.2. Điều gì không nhất thiết thay đổi ngay?

- Kích thước file segment chứa các samples bị đánh dấu có thể **chưa giảm**.
- Index có thể vẫn chứa tên metric/labels của series đó.
- WAL/chunks_head vẫn có thể chứa những dữ liệu hoặc cấu trúc riêng, không giảm cùng nhịp.
- Nếu nguồn vẫn xuất metric, **samples mới** sau mốc xóa sẽ tiếp tục được ghi.

Đây chính là lý do phải xác minh **hai tiêu chí khác nhau**: “các mẫu mục tiêu không còn được query trả về” và “đĩa đã thu hồi được bao nhiêu byte”.

## 5. Vòng đời dữ liệu bị xóa: từ selector tới block được làm sạch

Một vòng đời rút gọn:

```mermaid
flowchart TD
    A["Chuỗi đã ingest<br/>Head / WAL / blocks"] --> B["Admin API delete_series<br/>selector + time range"]
    B --> C["Ghi nhận logical deletion<br/>tombstones / trạng thái xóa"]
    C --> D["PromQL không trả samples<br/>thuộc khoảng đã xóa"]
    C --> E{"Khi nào thu hồi vật lý?"}
    E --> F["Compaction về sau"]
    E --> G["Admin clean_tombstones<br/>theo kế hoạch"]
    F --> H["Dữ liệu giữ lại được ghi vào<br/>blocks/chunks thích hợp"]
    G --> H
    H --> I["Dữ liệu đã xóa không còn<br/>chiếm chỗ theo các blocks được xử lý"]
    I --> J["Đối chiếu dung lượng toàn TSDB<br/>bao gồm WAL/head/retention"]
```

**Không phải mọi dữ liệu đều được lưu trong cùng một giai đoạn:** Head, WAL, mmap chunks và persistent blocks có lifecycle riêng. Sơ đồ không có ý nói `clean_tombstones` sẽ làm mọi WAL segment biến mất, hay một request API là một thao tác filesystem `rm` tức thời.

### 5.1. Giai đoạn A — Dữ liệu đang được ingest

Prometheus scrape exporter theo lịch. Series có label set:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

có thể chứa samples ở Head và các blocks đã compact. Các samples mới cũng được ghi qua cơ chế WAL để hỗ trợ phục hồi sau sự cố.

### 5.2. Giai đoạn B — `delete_series` xác định phạm vi

Một yêu cầu xóa dùng:

- **`match[]`:** một hoặc nhiều series selectors.
- **`start`:** thời điểm bắt đầu; nếu không truyền, mặc định là mốc sớm nhất mà API cho phép.
- **`end`:** thời điểm kết thúc; nếu không truyền, mặc định là mốc muộn nhất mà API cho phép.

Quan trọng: **bỏ cả `start` lẫn `end`** có nghĩa yêu cầu xóa **toàn bộ lịch sử phù hợp selector trong database**, không phải chỉ “đợt dữ liệu cũ nhất”. Đây là thao tác phá hủy dữ liệu và cần quy trình phê duyệt/backup.

### 5.3. Giai đoạn C — Query không còn thấy samples đã xóa

Khi yêu cầu được thực hiện thành công, kết quả của các truy vấn sau phải được kiểm tra:

```promql
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

```promql
count_over_time(
  lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h]
)
```

Chọn **thời điểm đánh giá nằm trong khoảng bị xóa** khi đối chiếu. Không nên chỉ chạy instant query tại thời điểm hiện tại rồi kết luận xóa lịch sử thành công: instance có thể đã gửi samples mới sau mốc end và kết quả hiện tại vẫn hợp lệ.

### 5.4. Giai đoạn D — Cleanup / compaction

Tài liệu Prometheus nêu rõ: dữ liệu được đánh dấu xóa **vẫn tồn tại vật lý trên đĩa** cho tới khi những blocks liên quan được xử lý trong **compaction sau đó** hoặc bằng endpoint **`clean_tombstones`**.

Trong quá trình làm sạch, các chunks/index có thể được tái tạo để chỉ còn dữ liệu cần giữ. Việc ghi lại block có thể cần **không gian tạm thời** cho dữ liệu đầu ra trước khi khối cũ được loại bỏ. Vì thế cần dành headroom; không coi cleanup là một phương thức an toàn tuyệt đối khi filesystem đã đầy sát 100%.

### 5.5. Giai đoạn E — Retention và hoạt động đang tiếp diễn

Retention loại bỏ blocks cũ khi đến hạn. Trong lúc đó, Prometheus vẫn ingest data từ scrape jobs còn active. Vì vậy đường dung lượng tổng:

```text
Dung lượng tổng ở t2
    = dung lượng ở t1
    - dữ liệu thực sự đã được reclaim
    + dữ liệu mới ingest
    + overhead/temp files đang tồn tại
    - những blocks hết retention đã bị dọn
```

Đây là **mô hình kế toán vận hành**, không phải phương trình nội bộ chính xác của filesystem hay TSDB. Thay vì đo một con số duy nhất sau delete API, cần quan sát tốc độ ingest, kích thước từng nhóm thư mục và thời điểm hoàn tất cleanup.

## 6. Admin API `delete_series`: đánh dấu xóa theo series/time range

**Endpoint chính thức:**

```http
POST /api/v1/admin/tsdb/delete_series
PUT  /api/v1/admin/tsdb/delete_series
```

Admin APIs mặc định **không bật**. Chúng yêu cầu Prometheus chạy với cờ:

```text
--web.enable-admin-api
```

Việc bật cờ này làm lộ thêm khả năng quản trị có thể **thay đổi hoặc xóa dữ liệu**. Không bật đại trà trên Prometheus đang phục vụ production, không mở endpoint admin ra Internet. Nếu thật sự cần, quản trị qua mạng riêng, xác thực/ủy quyền ở reverse proxy, audit, change control và backup đáng tin cậy.

### 6.1. Tham số và hành vi

| Tham số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `match[]` (bắt buộc) | `lab_requests_total{job="tombstone-lab"}` | Chọn những time series có label set khớp. Có thể lặp lại để chọn **hợp** nhiều selectors. |
| `start` (tùy chọn) | `2026-11-10T10:00:00Z` | Giới hạn đầu khoảng xóa. |
| `end` (tùy chọn) | `2026-11-10T12:00:00Z` | Giới hạn cuối khoảng xóa. |

Ngày ở bảng là **mốc giả lập dùng trong bài lab**, không phải đề xuất xóa dữ liệu ở ngày hiện tại. `start`/`end` nhận RFC3339 hoặc Unix timestamp theo giây. Khi một sample nằm chính xác tại biên, cần kiểm thử ngữ nghĩa mốc biên của phiên bản API đang chạy; đừng dựa vào một trực giác “khoảng kín hay mở” để xóa dữ liệu giáp ranh quan trọng.

**Cực kỳ quan trọng:** nếu không cung cấp `start` và `end`, endpoint mặc định chọn **toàn bộ lịch sử có thể xóa** của series khớp selector. Nếu selector quá rộng như `up` hoặc `{job=~".*"}`, bạn có thể phá hủy dữ liệu vượt xa mục tiêu.

### 6.2. Ví dụ HTTP chỉ dành cho Prometheus lab cô lập

Trong một **Prometheus test instance riêng** đã bật Admin API, đã có dữ liệu lab và đã kiểm tra bản sao lưu, có thể thực hiện:

```bash
# Chỉ ví dụ, có tác động xóa dữ liệu!
# KHÔNG chạy vào Prometheus production.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST -G \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

**Phản hồi thành công được tài liệu quy định là HTTP `204 No Content`.** Phần thân response rỗng là bình thường; không chờ một JSON có `status="success"` cho endpoint này.

Lệnh này dùng `-G` cùng `--data-urlencode` để encode selector và các mốc thời gian trên URL, trong khi `-X POST` giữ HTTP method POST. Nếu client/proxy có chính sách riêng, xác nhận chính xác request tới server trước khi thực hiện với dữ liệu có giá trị.

**Không có chế độ “dry run” của `delete_series` được bảo đảm qua API.** Để đánh giá phạm vi trước khi xóa, phải dùng các endpoint đọc như `/series` và PromQL trên **cùng selector và khoảng thời gian**, rồi có người chịu trách nhiệm phê duyệt thao tác.

### 6.3. Xem trước selector trước khi xóa

Trong lab, gọi API **chỉ đọc**:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

Sau đó xác minh:

1. Tên metric đúng `lab_requests_total`.
2. Job đúng `tombstone-lab`.
3. Nhãn `experiment="tsdb007"` hạn chế vào dữ liệu lab, không chạm series ngoài nhóm.
4. Khoảng xóa đúng ngày và timezone.
5. Các series ảnh hưởng đúng kỳ vọng; nếu thấy cả các service không liên quan, **không được thực hiện lệnh delete**.

**Giới hạn:** `/api/v1/series` khám phá label sets dựa trên chỉ mục TSDB, và có thể trả series không có samples trong khoảng được chỉ định. Nó phù hợp để rà soát **phạm vi nhận dạng**, không chứng minh chính xác số sample sẽ xóa. Khi cần kiểm kê samples trong range, đối chiếu thêm PromQL `count_over_time()` với thời điểm đánh giá tương ứng.

### 6.4. Nhiều `match[]` là hợp phạm vi

Nếu request chứa:

```text
match[]=lab_requests_total{job="tombstone-lab"}
match[]=up{job="tombstone-lab"}
```

thì API có thể xóa **hai tập series**, không phải chỉ những series vừa là metric `lab_requests_total` vừa là `up` (một series không thể có hai metric names cùng lúc). Hãy dùng **một selector đủ cụ thể** khi có thể; nhiều selectors làm review/phê duyệt khó hơn.

### 6.5. Trả về 204 không đo được số byte thu hồi

HTTP 204 báo request xóa được xử lý thành công theo hợp đồng API. Nó **không trả số bytes freed**, không đồng nghĩa clean tombstones đã hoàn tất, và không tự cho biết đã match được bao nhiêu samples.

Cần hai phép kiểm tra độc lập:

- **Logical:** thực hiện range/instant queries xác nhận samples trong khoảng không còn xuất hiện.
- **Physical:** đo dung lượng blocks/TSDB filesystem trước/sau *khi* cleanup/compaction hoàn tất, đồng thời theo dõi ingest và WAL.

## 7. Admin API `clean_tombstones`: bước thu hồi dữ liệu trên đĩa

**Endpoint chính thức:**

```http
POST /api/v1/admin/tsdb/clean_tombstones
PUT  /api/v1/admin/tsdb/clean_tombstones
```

Đây là thao tác để **loại bỏ dữ liệu đã bị đánh dấu xóa khỏi disk và dọn các tombstones hiện có** theo hợp đồng Prometheus. Nó thường được dùng sau khi gọi `delete_series` nếu có nhu cầu thu hồi không gian sớm hơn compaction tự nhiên.

### 7.1. Khác biệt quyết định với `delete_series`

| Thuộc tính | `delete_series` | `clean_tombstones` |
| --- | --- | --- |
| Mục tiêu | Đánh dấu mẫu thuộc series/time range được chọn là đã xóa | Dọn dữ liệu đã đánh dấu và tombstones khỏi disk |
| Có tham số `match[]`? | **Có**, bắt buộc | **Không** |
| Có `start`/`end`? | **Có**, tùy chọn | **Không** |
| Phạm vi thực thi | Series/time range được chỉ rõ | Những tombstones đang tồn tại mà hệ thống cần làm sạch |
| Giá trị trả về khi thành công | HTTP 204 | HTTP 204 |
| Ý nghĩa với query | Mẫu mục tiêu không còn được trả về | Duy trì tác dụng logical deletion; thực hiện cleanup vật lý |
| Dung lượng đĩa | Không bảo đảm giảm ngay | Có mục đích thu hồi, nhưng mức giảm tổng disk phụ thuộc dữ liệu/overhead/thời điểm |

**Bẫy quan trọng:** `clean_tombstones` không có `match[]`, nghĩa là nó **không phải API dọn riêng một service**. Nếu nhiều thao tác delete của các nhóm khác đã tạo tombstones, một lần clean có thể xử lý dữ liệu tombstoned của những nhóm đó. Phải phối hợp với người sở hữu TSDB và đánh giá tải/hạn mức dung lượng trước khi chạy.

### 7.2. Ví dụ chỉ dành cho lab cô lập

```bash
# Chỉ làm sau khi delete_series đã được xác nhận trong lab.
# Lệnh này có tác động tới TSDB và có thể tiêu tốn tài nguyên.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
```

API **không nhận request body hoặc tham số selector**; HTTP `204` báo thao tác thành công. Không nên tự thêm `match[]=...` rồi giả định server giới hạn cleanup vào service đó.

### 7.3. Vì sao sau clean disk có thể vẫn chưa giảm như mong đợi?

1. Dữ liệu đã xóa chỉ là **tỷ lệ nhỏ** của tổng blocks; overhead index, metadata và blocks khác vẫn còn.
2. Một lượng lớn disk đang ở **WAL, checkpoint hoặc chunks_head**, vốn không được đo giống persistent blocks đã compact.
3. Exporter tiếp tục tạo **samples mới** ngay sau xóa.
4. Dữ liệu khác đang được ingest song song, có thể che mức giảm.
5. Compaction/cleanup có thể tạo dữ liệu trung gian và có **đỉnh dùng disk tạm thời**.
6. Có các bản **snapshot/backup** cùng volume, container layers, filesystem quota hoặc những thư mục khác không nằm trong block đang xóa.
7. Dữ liệu remote storage vẫn tồn tại ở hệ thống khác; local cleanup không làm giảm dung lượng remote.

Điều đúng cần báo cáo là: **số byte đã giảm trong persistent blocks, số byte WAL/head đang tồn tại, tổng bytes của TSDB directory và filesystem free space**, đo tại các thời điểm có chú thích, chứ không dùng một số `df` duy nhất để phủ nhận kết quả xóa logic.

### 7.4. Dọn tombstone có nên tự chạy theo cron?

Không mặc định. Nếu vấn đề là cardinality từ nhãn động, chạy `delete_series`/`clean_tombstones` hằng giờ chỉ tạo chi phí I/O, rủi ro mất dữ liệu và khó kiểm toán. Giải pháp bền vững là **chặn dữ liệu không cần thiết ở nguồn hoặc trước ingest**, cấu hình retention phù hợp, rồi đánh giá có cần xóa lịch sử hay không.

Tự động hóa deletion/cleanup phải có selector được kiểm soát, bảo vệ quyền admin, giới hạn tần suất, kiểm tra capacity và audit. Với môi trường nhiều tenant, cân nhắc quy trình do platform owner kiểm soát thay vì cho từng service tự chạy Admin API.

## 8. Retention khác deletion và cleanup thế nào?

**Retention** là chính sách giữ dữ liệu theo thời gian hoặc theo dung lượng. Nó làm việc trên vòng đời của các **blocks** ở TSDB local, thường loại những blocks cũ nhất theo chính sách. Nó không chọn “toàn bộ series có nhãn `route="/bad-path"`” như `delete_series`.

### 8.1. So sánh ba cơ chế

| Mục đích | Cơ chế phù hợp | Phạm vi tác động | Điều cần nhớ |
| --- | --- | --- | --- |
| Không cần lịch sử quá 15 ngày | **Time retention** | Các blocks đủ cũ | Dữ liệu đủ tuổi bị loại theo lịch dọn block. |
| Disk cần giới hạn các blocks | **Size retention** | Các blocks cũ nhất, theo điều kiện giới hạn | Dung lượng WAL/head vẫn tồn tại; giới hạn không phải trần tuyệt đối của cả filesystem. |
| Xóa dữ liệu sai nhãn trong giờ cụ thể | **`delete_series`** | Series selector + time range | Query không còn thấy mẫu mục tiêu nhưng đĩa chưa chắc giảm ngay. |
| Thu hồi dữ liệu đã đánh dấu xóa | **`clean_tombstones`** | Các tombstones hiện có | Có thể cần rewrite blocks, I/O và không gian tạm. |
| Ngăn một metric tiếp tục được ingest | **Exporter/config/metric relabeling** | Dữ liệu tương lai | Không xóa lịch sử đã tồn tại. |

### 8.2. Retention theo thời gian

Prometheus local storage có cấu hình retention theo thời gian. Nhiều triển khai dùng:

```text
storage.tsdb.retention.time: 15d
```

Trong các bản Prometheus, retention có thể được cấu hình bằng command-line flags hoặc các trường cấu hình theo phiên bản. **Cú pháp trong khối trên là minh họa giá trị cấu hình**, không tự giả định mỗi phiên bản đều nhận đúng khóa YAML tại vị trí bất kỳ. Hãy xem tài liệu của phiên bản Prometheus đang chạy và cơ chế quản lý config (binary, Operator/Helm, hệ thống service) trước khi chỉnh.

**Điểm chính:** retention theo thời gian không xóa riêng metric `http_requests_total`; nó loại các block có dữ liệu ngoài thời hạn. Dung lượng giảm khi blocks đủ điều kiện được loại, không phải chính xác đến mili giây mà một sample trở nên quá tuổi.

### 8.3. Retention theo dung lượng

Retention size nhằm giới hạn kích thước dữ liệu theo chính sách TSDB, nhưng tài liệu Prometheus nhấn mạnh:

- Chỉ các **persistent blocks** được xóa để thực thi size retention.
- WAL và memory-mapped head chunks **được tính vào tổng kích thước**, nhưng không bị xóa bằng logic chọn persistent block của size retention.
- Compaction có thể cần tồn tại **cả block nguồn lẫn block đầu ra**, gây mức sử dụng disk tạm thời vượt mục tiêu.

Do đó cấu hình retention size không phải một **hard quota của filesystem** có thể bảo đảm 100% không bao giờ đầy.

### 8.4. Giới hạn retention không thể cứu dữ liệu cần giữ

Khi disk sắp đầy, giảm retention time từ 30 ngày xuống 7 ngày có thể làm mất **toàn bộ lịch sử quá tuổi**. Nó không phải một cách “dọn một series gây lỗi” mà không ảnh hưởng dữ liệu khác. Nếu cần xóa một nhãn có dữ liệu nhạy cảm, retention chờ đủ lâu có thể không đáp ứng yêu cầu; phải dùng quy trình deletion/cleanup và kiểm tra cả remote copies/backups.

Khi cả time retention và size retention được cấu hình, chính sách nào thỏa điều kiện trước sẽ dẫn tới xóa blocks tương ứng. Cần kiểm tra version/config cụ thể trước khi dự báo chính xác thời điểm.

### 8.5. Ví dụ so sánh

Giả sử database có 30 ngày dữ liệu:

```text
Ngày 01 — 30: nhiều metrics/instances bình thường
Ngày 18: một metric bị lỗi nhãn route động trong 2 giờ
Retention mong muốn: chỉ giữ 15 ngày gần nhất
```

- **Retention 15d**: loại lịch sử cũ của *nhiều metrics*, không chỉ metric lỗi.
- **DeleteSeries**: có thể chọn metric lỗi cùng khoảng giờ tương ứng; dữ liệu ngoài selector/range có thể giữ.
- **CleanTombstones**: dọn dữ liệu được đánh dấu sau lệnh delete, không chọn lại theo metric.
- **Sửa instrumentation**: ngăn một đợt phát sinh hàng nghìn route values vào ngày tiếp theo.

Đây là những thao tác **bổ sung nhau**, không phải các tên khác nhau của cùng hành động.

## 9. Head, WAL và chunks_head: tại sao file vẫn lớn?

Dữ liệu đang ingest được quản lý khác với blocks đã compact. Theo tài liệu storage, WAL lưu các record phục vụ phục hồi khi Prometheus khởi động lại; `chunks_head` chứa dữ liệu Head mmap. Những thư mục này có chu kỳ tạo, checkpoint và truncate riêng.

### 9.1. WAL không phải một bản sao của persistent blocks

WAL chứa dữ liệu gần đây để hạn chế mất samples khi server crash. Các WAL segments có thể khá lớn vì chứa các record chưa được nén thành block giống dữ liệu lâu dài.

Khi thực hiện deletion:

1. Query có thể không còn trả samples bị đánh dấu.
2. Dữ liệu/record liên quan có thể vẫn tồn tại trong WAL trong một khoảng, theo logic quản lý nội bộ.
3. WAL được checkpoint/truncate theo vòng đời của Head và blocks, không theo yêu cầu “xóa metric X” của một người dùng.

**Không tự xóa hoặc sửa file trong thư mục `wal/` để lấy dung lượng ngay.** Thao tác thủ công sai có thể phá tính toàn vẹn TSDB hoặc mất dữ liệu gần đây. Nếu filesystem đầy tới mức Prometheus không hoạt động, cần runbook khắc phục có backup và đánh giá mức dữ liệu chấp nhận mất, không dùng `rm -rf wal` như một bước vận hành mặc định.

### 9.2. Chunks trong Head và persistent blocks

Để tính dung lượng thực, nên theo dõi ít nhất:

```text
data/
  <ULID block>/
  <ULID block>/
  wal/
  chunks_head/
  snapshots/        (nếu đã tạo snapshot và còn giữ)
```

Snapshot có thể nằm ngay trong TSDB directory. Nếu backup/snapshot chiếm cùng filesystem, việc tạo snapshot **khi gần đầy ổ** có thể làm tình hình xấu hơn. Quy trình backup phải xét dung lượng và nơi lưu backup ngoài máy.

### 9.3. Vì sao dung lượng filesystem không bằng tổng block bytes?

Ngoài WAL/head/snapshots:

- Data directory có các file phụ trợ và metadata.
- Filesystem có overhead/metadata, reserved blocks và cách tính used/available.
- Nếu dùng container volume, mount hoặc quota riêng, `df` của mount khác với số liệu từ host root filesystem.
- Một số hệ thống có snapshot cấp volume hoặc retained deleted files; không thể suy nguyên nhân chỉ từ một con số bytes.
- Cơ chế nén/compaction làm **bytes/sample thay đổi** theo loại metric và label distributions.

Do đó, để kết luận “dọn tombstone giải phóng 10 GiB”, cần định nghĩa rõ **10 GiB ở đâu**: trong các block directories, tổng TSDB path hay filesystem khả dụng.

## 10. Metadata series có thể còn dù samples đã bị xóa

Prometheus HTTP API đưa ra cảnh báo rõ:

> Việc đánh dấu mẫu bị xóa không bảo đảm metadata của series biến mất khỏi các truy vấn metadata, kể cả sau khi dọn tombstones.

Không nên dùng một endpoint metadata để xác nhận logical deletion.

### 10.1. Phân biệt bốn loại câu hỏi

| Câu hỏi | Công cụ phù hợp | Giới hạn |
| --- | --- | --- |
| Tên metric/nhãn nào từng xuất hiện? | `/api/v1/labels`, `/api/v1/label/<name>/values` | Có thể phản ánh metadata/series lịch sử. |
| Những label sets nào khớp selector? | `/api/v1/series` | Có thể trả series không có sample hiện tại hoặc đã bị đánh dấu xóa. |
| Có samples hợp lệ trong khoảng cụ thể không? | `/api/v1/query`, `/query_range`, PromQL | Phải chọn đúng thời điểm/range, hiểu lookback/staleness. |
| Dữ liệu chiếm bao nhiêu disk? | Số liệu TSDB storage + filesystem | Cần phân tách block, WAL, Head và các snapshots. |

Ví dụ series:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

đã bị xóa mọi mẫu trong ngày 10/11, nhưng query `/series` vẫn **có thể** trả label set nếu chỉ mục còn lưu thông tin đó. Điều này không làm các samples xóa “tự quay trở lại”.

### 10.2. Kiểm chứng bằng query theo khoảng thời gian

Để kiểm tra samples xung quanh một khoảng đã xóa, dùng:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T09:30:00Z' \
  --data-urlencode 'end=2026-11-10T12:30:00Z' \
  --data-urlencode 'step=1m'
```

**Cẩn trọng về `query_range`:** một range query đánh giá biểu thức ở các bước thời gian theo `step`. Với instant selector, cơ chế **lookback** có thể chọn sample còn hợp lệ trước mốc bước, vì vậy một số bước gần rìa khoảng xóa có thể hiển thị giá trị từ sample ngoài đoạn xóa nếu chưa stale và vẫn nằm trong lookback. Nếu cần khẳng định **sample thực sự nằm trong cửa sổ**, kiểm tra timestamp sample trả về hoặc dùng `count_over_time(metric[window])` với một cửa sổ nằm hẳn bên trong đoạn cần xóa.

Ví dụ, đánh giá đúng ở 11:30 UTC:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h])' \
  --data-urlencode 'time=2026-11-10T11:30:00Z'
```

Nếu cửa sổ 10:30–11:30 đã bị xóa hoàn toàn và không còn mẫu nào, kết quả của `count_over_time` cho series có thể **vắng mặt** thay vì một số 0. Đây là khác biệt quan trọng giữa **không có dữ liệu** và **dữ liệu có giá trị bằng 0**.

### 10.3. Query tại hiện tại không xác minh xóa lịch sử

Nếu exporter tiếp tục scrape sau 12:00, instant query `lab_requests_total` tại thời điểm hiện tại vẫn có thể trả sample mới. Điều này **không phủ định việc xóa thành công samples 10:00–12:00**. Hãy luôn so đúng selector **và mốc thời gian** với yêu cầu delete.

### 10.4. Metadata không phải thước đo riêng tư/tuân thủ hoàn hảo

Nếu mục đích là loại thông tin nhạy cảm đã bị gắn vào label (ví dụ user ID, email), việc xóa samples khỏi query không tự bảo đảm **mọi bản ghi/copy** chứa label đã bị xóa trên tất cả lớp:

- Index/metadata có thể còn theo chi tiết triển khai.
- WAL/head có lifecycle riêng.
- Snapshot/backup có thể chứa dữ liệu trước khi xóa.
- Remote storage, federated/replicated Prometheus hoặc các hệ thống thu thập khác có bản sao độc lập.
- Logs, dashboards, alerts hoặc exported reports có thể đã lưu chuỗi nhãn đó.

Do đó, yêu cầu xóa dữ liệu nhạy cảm phải được quản trị như **quy trình end-to-end theo hệ thống sở hữu dữ liệu**, không chỉ gọi hai endpoints của một Prometheus.

## 11. Remote write, long-term storage và nhiều Prometheus replicas

Prometheus có thể đồng thời lưu local TSDB và **remote write** samples tới một backend như Mimir, Thanos Receive, VictoriaMetrics hoặc một dịch vụ compatible.

### 11.1. Local delete không phải remote delete

```mermaid
flowchart LR
    E["Exporter"] --> P["Prometheus ingest"]
    P --> L["Local TSDB"]
    P --> R["Remote write"]
    R --> X["Remote storage / long-term"]
    A["Local delete_series"] --> L
    C["Local clean_tombstones"] --> L
    A -. "KHÔNG tự xóa" .-> X
```

**Không suy rằng local tombstone được propagate sang remote storage.** Remote write gửi samples; một lệnh Admin API deletion ở local Prometheus không tự động biến thành lệnh xóa lịch sử trên remote backend. Mỗi hệ thống có APIs/chính sách retention/xóa riêng.

Tương tự, một Prometheus HA replica bị xóa local data **không đồng nghĩa** replica kia cũng bị xóa. Nếu dashboard query từ querier/federation hoặc một backend khác, các samples “vừa xóa” có thể vẫn được trả về vì đến từ **bản sao khác**, không phải tombstone tự mất hiệu lực.

### 11.2. Bài toán xóa theo compliance

Nếu phát hiện label `customer_email` bị ingest:

1. Ngăn instrumentation tiếp tục tạo label không phù hợp.
2. Kiểm kê mọi nơi dữ liệu được xuất: local TSDB, replicas, remote write, backups, snapshots, dashboards/export logs.
3. Xác định chính sách giữ dữ liệu và khả năng xóa ở **từng hệ thống**, theo quyền/pháp lý phù hợp.
4. Với local Prometheus, chỉ sử dụng delete/clean có phạm vi được phê duyệt.
5. Kiểm chứng sample và metadata/copy thực tế theo yêu cầu, không hứa “đã xóa hoàn toàn” nếu chưa kiểm tra remote/backups.

Đừng biến yêu cầu loại dữ liệu nhạy cảm thành một thao tác thủ công không có audit.

### 11.3. Vì sao cần phân biệt dashboard Prometheus và Grafana?

Grafana chỉ là lớp query/hiển thị trong bài toán này. Nếu dashboard dùng Prometheus datasource địa phương, nó có thể không thấy samples đã bị xóa. Nếu một panel khác trỏ tới remote backend, nó có thể vẫn thấy lịch sử cũ. Hãy kiểm tra:

- Data source UID/thực thể mà panel sử dụng.
- Query path: local Prometheus, remote-read, querier, federation hay API cache.
- Time range, query step, lookback và staleness.
- Các hệ thống recording rules có tạo series tổng hợp/copy khác trước lúc xóa không.

Không kết luận “Prometheus xóa không được” chỉ từ việc một dashboard khác vẫn còn line lịch sử.

## 12. Đo đúng hiệu quả: số series, số samples và số byte là ba thước đo khác nhau

Giả sử người vận hành xóa một giờ lịch sử của 10.000 series. Có ít nhất ba đại lượng:

1. **Series cardinality**: số label sets phân biệt.
2. **Samples được ingest/hiển thị**: số điểm dữ liệu trong một khoảng.
3. **Bytes đĩa**: chunks/index/block metadata, WAL/head, backup và filesystem.

Không có phép nhân đơn giản nào luôn chuyển chính xác “số sample bị xóa” thành “bytes được giải phóng”, vì TSDB dùng nén và chia sẻ chi phí giữa các cấu trúc.

### 12.1. Ví dụ ước lượng số mẫu bị ảnh hưởng

Giả sử:

```text
Series được chọn:          10.000
Scrape interval:           15 giây
Khoảng lịch sử cần xóa:    2 giờ = 7.200 giây
Giả sử mọi series liên tục có sample, không mất scrape
```

Số samples lý thuyết:

```text
7.200 / 15 = 480 samples/series
10.000 × 480 = 4.800.000 samples
```

Đây chỉ là **ước lượng**, chưa tính ranh giới thời gian, series sinh/chết, miss scrape, remote ingest, native histograms hay dữ liệu multi-sample cho một metric family.

Nếu một mẫu được nén hiệu quả còn 1–2 byte, mức raw chunk payload ước lượng 4,8–9,6 MB; nhưng **đây không phải dự báo chính xác dung lượng thu hồi** vì chi phí index/chunks khác nhau, compression phân phối theo series, retention, WAL/head và phần dữ liệu phải giữ chung block.

### 12.2. Metric nội bộ để theo dõi local TSDB

Khi Prometheus **scrape chính endpoint /metrics của nó**, một số metrics hữu ích (hãy xác minh tên qua `/metrics` ở phiên bản đang dùng):

```promql
prometheus_tsdb_storage_blocks_bytes
```

Đây là số bytes **các persistent blocks** đang chiếm trong local storage. Nó không phải tổng bytes của toàn bộ volume.

```promql
prometheus_tsdb_head_series
```

Phản ánh số series trong Head, hữu ích để xem ảnh hưởng của cardinality gần hiện tại; không phải số series của toàn bộ lịch sử hoặc số samples đã bị tombstoned.

```promql
prometheus_tsdb_tombstone_cleanup_seconds_count
```

Metric histogram counter này có thể phản ánh số lần cleanup tombstones đã được ghi nhận bởi TSDB phiên bản hỗ trợ; cần đối chiếu với các metrics/chỉ báo lỗi và logs, không tự coi giá trị count tăng là “mọi bytes đã được reclaim”.

Các phiên bản/triển khai Prometheus có thể thay đổi bộ metrics nội bộ. **Không tạo dashboard dựa vào một tên metric chưa xác minh**; dùng `/metrics` và dữ liệu hiện có, vì dashboard vắng series có thể chỉ là do metric đã đổi/tắt.

### 12.3. API TSDB stats cho cardinality

Prometheus HTTP API có:

```http
GET /api/v1/status/tsdb
```

Ví dụ đọc số series trong Head:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  | jq '.data.headStats'
```

Các thống kê có thể gồm series count, chunk count, metric names có nhiều series và label value counts. **Chúng phản ánh những thống kê TSDB/Head tương ứng**, không phải “số samples còn nằm trên disk sau deletion”. Khi một label gây cardinality cao, đây là nguồn tham khảo trước khi đề xuất drop label/metric.

Một số phiên bản Prometheus mới còn có endpoint **`/api/v1/status/tsdb/blocks`** để đọc metadata các blocks được nạp. Endpoint này được tài liệu mô tả là **experimental**, nên phải kiểm tra version và response shape trước khi viết automation phụ thuộc.

### 12.4. Đo disk từ hệ điều hành

Trên máy Linux **được phép đọc thư mục TSDB** và biết đúng mountpoint:

```bash
# Ví dụ lệnh quan sát, KHÔNG xóa file.
du -sh /var/lib/prometheus
du -sh /var/lib/prometheus/wal
du -sh /var/lib/prometheus/chunks_head
df -h /var/lib/prometheus
```

Không phải mọi Prometheus dùng đường dẫn này; kiểm tra `storage.tsdb.path` thực tế, container mount và PVC. Nếu lệnh `du` trên thư mục chưa tồn tại, không tự tạo thư mục/đổi quyền chỉ để nhìn số liệu.

| Chỉ số đo | Thứ nó nói | Thứ nó không nói |
| --- | --- | --- |
| `prometheus_tsdb_storage_blocks_bytes` | Dung lượng các local blocks | Không bao gồm đầy đủ WAL, head và snapshots |
| `du -sh <data-path>` | Tổng dung lượng được tính cho đường dẫn theo filesystem | Không đo trực tiếp bytes của một metric cụ thể |
| `df -h <mount>` | Dung lượng đã dùng/còn trống trên mount | Có thể có file/dữ liệu ngoài Prometheus cùng mount |
| `prometheus_tsdb_head_series` | Cardinality của Head | Không phải số series lịch sử còn trong blocks |
| `/api/v1/status/tsdb` | Thống kê TSDB, label/metric cardinality | Không phải báo cáo số byte cleanup freed |
| `/api/v1/query_range` | Samples/giá trị có thể query trên một khoảng | Không phản ánh chính xác dung lượng vật lý |

### 12.5. Lập bảng trước/sau

Một nhật ký change nên có tối thiểu:

| Thời điểm | Query có còn mẫu trong khoảng xóa? | Block bytes | WAL/head bytes | Disk available | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| T0 — trước delete | Có | 12 GiB | 2 GiB | 5 GiB | Baseline |
| T1 — sau delete_series | Không | ~12 GiB | ~2 GiB | ~5 GiB | Logical delete đã có hiệu lực |
| T2 — trong cleanup | Không | Có thể biến động | Có thể biến động | Có thể giảm tạm | Rewrite/compaction đang diễn ra |
| T3 — sau cleanup ổn định | Không | 11,4 GiB | 2,1 GiB | 5,5 GiB | Ví dụ giả lập, có ingest mới |

**Toàn bộ con số trong bảng là mô phỏng**, không phải kết quả một lần chạy thật. Chúng minh họa vì sao không thể đo “bytes freed của tombstone” chỉ bằng cách lấy snapshot disk tại T1, và vì sao các số không nhất thiết cộng khớp đơn giản.

## 13. Xóa dữ liệu quá khứ không ngăn cardinality tương lai

Phần lớn yêu cầu xóa dữ liệu TSDB trong vận hành bắt nguồn từ một lỗi instrumentation: đưa nhãn có cardinality cao như `user_id`, `request_id`, `session_id`, raw URL path vào metrics.

### 13.1. Ví dụ lỗi URL path

**Không nên:**

```text
http_requests_total{route="/orders/1001"} 15
http_requests_total{route="/orders/1002"}  8
http_requests_total{route="/orders/1003"} 11
...
```

Với hàng triệu order IDs, mỗi giá trị mới của `route` tạo **label set mới**, kéo theo chi phí Head, WAL, index và block. Ngay cả khi xóa các series này trong quá khứ, requests ngày mai có thể tạo **lại hàng triệu series**.

**Nên:**

```text
http_requests_total{route="/orders/{orderId}",method="GET",code="200"} 1234
```

Dùng route template có số giá trị hữu hạn, và chỉ giữ các nhãn thực sự cần cho SLO/debug. Nếu còn phải phân tích request theo order ID, dùng logs/traces với quản trị dữ liệu phù hợp thay vì đưa mã định danh động vào label Prometheus.

### 13.2. Sửa từ trước khi sample vào TSDB

Thứ tự ưu tiên thông thường:

1. **Sửa instrumentation ở exporter/ứng dụng**: giảm nhãn động hoặc chuẩn hóa values.
2. **Sửa target/metric relabeling**: loại bỏ cả metric không cần thu thập hoặc giữ/đổi nhãn với hiểu biết về tính duy nhất series.
3. **Kiểm tra cardinality và ingest rate sau rollout**: Head series, sample rate, scrape health.
4. **Cân nhắc delete lịch sử** nếu dữ liệu cũ gây tổn phí hoặc vi phạm chính sách.
5. **Dọn tombstone/đợi compaction** theo nhu cầu reclaim và capacity.

**Không tùy tiện `labeldrop` một nhãn đang phân biệt series.** Ví dụ hai counters:

```text
jobs_processed_total{worker="a"} 100
jobs_processed_total{worker="b"} 200
```

nếu bỏ label `worker` trước ingest, hai label sets có thể trùng nhau và gây lỗi ingest/dữ liệu không nhất quán. Nếu cần tổng toàn service, dùng PromQL:

```promql
sum by (service) (rate(jobs_processed_total[5m]))
```

với nhãn `service` hợp lệ; đừng sửa series identity một cách mù quáng chỉ vì muốn ít series hơn.

### 13.3. Một deletion có cần stop scrape trước không?

Nếu mục tiêu là **làm sạch hoàn toàn một tập series đang được xuất liên tục**, cần xử lý source trước hoặc phối hợp rollout instrumentation sao cho dữ liệu sai không tiếp tục sinh ra.

Tuy nhiên **không phải cứ muốn xóa lịch sử là phải dừng toàn bộ scrape**. Với bài toán chỉ xóa một khoảng 10:00–12:00 của dữ liệu đã kết thúc, Prometheus vẫn có thể thu thập những samples mới ngoài khoảng. Điều cần thiết là xác định rõ mục tiêu và kiểm chứng **đúng thời gian/đúng selector**.

Nếu source vẫn phát label động, một yêu cầu xóa “tất cả history” có thể khiến người vận hành tưởng đã xử lý xong trong khi chỉ vài giây sau series lại xuất hiện.

## 14. Quy trình quản trị an toàn trước khi xóa

Một thao tác xóa dữ liệu TSDB là thay đổi **khó đảo ngược bằng API**. Khi sample đã bị xóa logic và block đã được rewrite, không có lệnh “undo tombstone” đơn giản trong HTTP API.

### 14.1. Checklist phê duyệt

Trước khi gọi Admin API trên bất kỳ môi trường có dữ liệu quan trọng nào:

- **Mục tiêu rõ**: xóa vì dữ liệu nhạy cảm, sai instrumentation, tiết kiệm disk hay tuân thủ retention?
- **Phạm vi hẹp**: tên metric, job, cluster, namespace, service, instance và mốc UTC cụ thể.
- **Đã xem trước selector** qua HTTP API đọc và PromQL, không chỉ đoán từ Dashboard.
- **Có owner và reviewer**: nhất là khi hệ thống chứa nhiều team/tenant.
- **Đã sửa hoặc có kế hoạch sửa source** nếu nhãn/metric vẫn đang sinh ra.
- **Có bản sao lưu/snapshot phù hợp** nếu dữ liệu cần khả năng phục hồi và chính sách cho phép giữ bản backup.
- **Kiểm tra dung lượng trống và I/O headroom**, kể cả trường hợp cleanup cần rewrite blocks.
- **Đã xác định phạm vi hệ thống**: local Prometheus, HA replicas, remote storage, snapshots, backup và dashboard data sources.
- **Có kế hoạch quan sát**: query samples trước/sau, metrics TSDB, logs, disk và trạng thái Prometheus.
- **Có cửa sổ bảo trì và rollback khả thi** bằng restore từ backup, không hứa một nút undo trên Admin API.

### 14.2. Snapshot và backup không phải lúc nào cũng miễn phí

Prometheus có **snapshot Admin API** để tạo snapshot nhất quán theo cơ chế TSDB. Ví dụ endpoint:

```http
POST /api/v1/admin/tsdb/snapshot
```

Nó cũng yêu cầu Admin API được bật; snapshot có thể được tạo trong thư mục `snapshots/` bên dưới data path. Phải kiểm tra lựa chọn include/skip Head, chỗ lưu trữ và dung lượng. **Không coi việc gọi snapshot khi filesystem còn 1% free là luôn an toàn.**

Nếu chính sách xóa nhằm loại dữ liệu nhạy cảm, việc lưu thêm bản backup mới chứa dữ liệu đó có thể có yêu cầu pháp lý/retention riêng. Đừng tự tạo bản sao không được phép chỉ để “có cách rollback”.

### 14.3. “Dry-run” thủ công nên gồm những gì?

Vì `delete_series` không cung cấp dry-run chính thức, quy trình xác minh phạm vi có thể gồm:

```text
1. Ghi lại selector và start/end trong một change request.
2. Gọi /api/v1/series với selector tương ứng.
3. Dùng query_range / count_over_time kiểm tra có samples trong khoảng.
4. Rà soát labels để tránh lọc nhầm nhiều tenant/cluster.
5. Đối chiếu retention, backup và remote copies.
6. Xác minh operator đang nhắm đúng Prometheus instance và data path.
7. Reviewer phê duyệt chính selector/time range đã kiểm tra.
8. Chỉ sau đó mới thực hiện mutation qua Admin API.
```

**Khác biệt quan trọng:** `/series` có thể trả metadata lịch sử mà không có sample thật trong khoảng; nó giúp đánh giá scope, không phải phép đo sample count chính xác. Để tránh nhầm, phải đọc thêm kết quả PromQL theo khoảng.

### 14.4. Ghi nhật ký thay đổi nhưng không lộ nhãn nhạy cảm

Một change record nên nêu:

```text
Reason: sửa lỗi label route động từ checkout
Scope: metric family, job/service, cluster, khoảng UTC
Approved by: platform/data owner
Before: sample query + block bytes + disk free + head series
Action: delete_series với selector/time range được review
After logical: query confirms target samples absent
After physical: cleanup/compaction status + disk comparison
Remote/backups: đã kiểm tra / xử lý riêng / ngoài phạm vi
```

Không cần chép hàng triệu giá trị label nhạy cảm vào ticket/log để chứng minh quá trình; dùng tên nhãn, phạm vi được băm/ẩn và summary được kiểm toán.

## 15. Bài lab có đối chứng: xóa logic trước, cleanup vật lý sau

**Mục tiêu của lab:** trong một Prometheus **riêng, chỉ chứa dữ liệu thử nghiệm và được phép xóa**, quan sát rõ hai mốc khác nhau:

- Sau `delete_series`: mẫu thuộc selector/time range không còn hiện trong query.
- Sau `clean_tombstones`: dữ liệu tombstoned được dọn trên disk theo cơ chế TSDB; tổng dung lượng có thể giảm theo mức có thể thực sự reclaim, nhưng không cam kết tuyến tính theo số samples.

**Không thực hiện các lệnh mutation của lab trên production.** Bài này cung cấp quy trình học, không thực thi yêu cầu xóa bất kỳ Prometheus thật nào. Để chạy lab thực tế, phải có một test instance tách biệt và dữ liệu có thể phá hủy.

### 15.1. Điều kiện lab

Giả định:

1. Prometheus chạy riêng trên VM/container lab, API chỉ nghe trên mạng kiểm soát, ví dụ `http://127.0.0.1:9090`.
2. Đã bật Admin API **chỉ tại lab** nếu muốn thử mutation.
3. Có dữ liệu metric thử nghiệm:

   ```text
   lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-a"}
   lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-b"}
   ```

4. Có samples trong khoảng ngày `2026-11-10T10:00:00Z` đến `2026-11-10T12:00:00Z`. Nếu lab không có dữ liệu lịch sử tại ngày đó, **phải thay cả selector và timestamps bằng dữ liệu test có thật**, không chạy lệnh xóa với ngày bất kỳ rồi coi kết quả là kiểm chứng.
5. Các dữ liệu ngoài `experiment="tsdb007"` trong lab không thuộc phạm vi xóa.
6. Biết thư mục TSDB path của **test instance** và có disk headroom đủ.

Nếu chưa có datasets lịch sử phù hợp, có thể dùng một test fixture hợp lệ của Prometheus, hoặc chỉ làm **phần đọc/suy luận** mà không cần dùng Admin API. Không tự sửa file WAL hoặc từng block để “tiêm” samples, vì đó không phải cách tạo dữ liệu an toàn.

### 15.2. Bước 1 — Rà soát series labels

Dùng endpoint chỉ đọc:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

Ghi lại những label sets trả về. Nếu không có series phù hợp hoặc có series ngoài phạm vi dự kiến, **không tiếp tục mutation** cho tới khi hiểu nguyên nhân. Nếu có nhãn `cluster`/`tenant`, thêm chúng vào selector để không vô tình xóa dữ liệu của nguồn khác.

### 15.3. Bước 2 — Đo samples còn ở khoảng sẽ xóa

Dùng instant query đánh giá tại 11:30 UTC với cửa sổ hoàn toàn nằm trong đoạn 10:00–12:00:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h])' \
  --data-urlencode 'time=2026-11-10T11:30:00Z'
```

**Kỳ vọng trước xóa:** một hoặc nhiều kết quả có số mẫu lớn hơn 0 nếu lab thật có dữ liệu trong khoảng 10:30–11:30 UTC. Số mẫu không nhất thiết bằng scrape interval lý tưởng vì có thể có miss scrape hoặc series xuất hiện muộn.

Đọc thêm một query ngoài khoảng xóa, ví dụ tại 13:00 UTC, để có đối chứng về dữ liệu **phải được giữ lại**.

### 15.4. Bước 3 — Đo block bytes, Head và filesystem

Trên Prometheus test:

```promql
prometheus_tsdb_storage_blocks_bytes
```

```promql
prometheus_tsdb_head_series
```

Trên host Linux được cấp quyền đọc:

```bash
du -sh /var/lib/prometheus
du -sh /var/lib/prometheus/wal
du -sh /var/lib/prometheus/chunks_head
df -h /var/lib/prometheus
```

Ghi chú T0: thời điểm, scrape interval, ingest rate và các số liệu baseline. Đổi đường dẫn theo test instance thật. Nếu dữ liệu nằm trên Docker/Kubernetes persistent volume, xác định **mountpoint** chính xác để không so nhầm filesystem host với PVC.

### 15.5. Bước 4 — Thực hiện logical deletion (chỉ lab)

Sau khi selector, time range và khả năng phục hồi được xác nhận:

```bash
# DESTRUCTIVE: chỉ chạy trên Prometheus lab cô lập!
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST -G \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

**Kỳ vọng:** HTTP `204`. Nếu nhận lỗi 4xx/5xx, không lặp lại vô tội vạ; kiểm tra Admin API enabled, quyền, selector, disk status và server logs. Không bật Admin API cho một production instance chỉ để thử bài lab.

### 15.6. Bước 5 — Xác nhận logical deletion, không nhầm với metadata

Chạy lại query `count_over_time(...[1h])` tại 11:30 UTC ở bước 2. Nếu tất cả samples trong cửa sổ đã xóa:

- Vector của series bị xóa **có thể rỗng**, không nhất thiết là một giá trị số 0.
- Query ngoài khoảng xóa vẫn nên có samples tương ứng nếu dữ liệu test thật có và không bị ảnh hưởng.
- `/series` **vẫn có thể trả** metadata của label set, nên nó không phải bằng chứng xóa thất bại.

Ghi chú T1: so `prometheus_tsdb_storage_blocks_bytes` và `df` với T0. Nếu hầu như chưa giảm, điều này **phù hợp cơ chế tombstone** vì compaction/cleanup chưa làm việc vật lý.

### 15.7. Bước 6 — Dọn tombstones (chỉ lab)

Khi test instance có disk headroom và không có workload khác cần ưu tiên:

```bash
# DESTRUCTIVE / I/O-INTENSIVE: không chạy trên production.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
```

**Kỳ vọng:** HTTP `204`. Endpoint không nhận selector, vì thế trong lab cô lập phải chắc chắn **mọi tombstone hiện có đều thuộc dữ liệu test chấp nhận xử lý**. Nếu I/O/disk cao, quan sát logs/metrics của server và tránh gọi nhiều lần liên tục.

### 15.8. Bước 7 — Đo lại disk sau cleanup

Lặp lại các phép đo từ bước 3, ghi chú T2/T3. Quan sát:

1. Dung lượng block bytes thay đổi bao nhiêu.
2. Tổng TSDB path và WAL/head thay đổi thế nào.
3. Filesystem available tăng hay không.
4. Có compaction/cleanup đang chạy hoặc lỗi I/O không.
5. Những series khác trong lab có còn mẫu hợp lệ không.

Nếu dữ liệu bị xóa chỉ chiếm ít bytes, hoặc WAL/head/data mới tăng song song, disk free có thể thay đổi ít. **Không kết luận cleanup thất bại chỉ vì số GB free không tăng mạnh**; phân tích đúng dữ liệu/khu vực đĩa đã tác động.

### 15.9. Bước 8 — Kiểm tra vấn đề quay lại

Nếu exporter lab vẫn xuất:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

thì các samples có timestamp **sau** khoảng đã xóa vẫn có thể xuất hiện. Đọc instant query hiện tại để thấy dữ liệu mới và nhấn mạnh: **tombstone không phải filter ingest**. Muốn dừng phát sinh, tắt fixture hoặc thay đổi exporter/relabeling của lab có kiểm soát.

### 15.10. Tiêu chí đạt

Một bài lab thành công phải có:

- Selector và khoảng xóa được ghi rõ, đã kiểm tra phạm vi trước mutation.
- Query xác nhận samples mục tiêu **không còn được trả về** sau delete.
- Query xác nhận samples **ngoài phạm vi xóa** không bị tác động ngoài ý muốn.
- Bảng đo disk/head/blocks trước và sau, kèm giải thích nếu kết quả không tuyến tính.
- Giải thích đúng vai trò `clean_tombstones`, compaction và WAL.
- Đánh giá nguồn có tiếp tục ingest series bị xóa hay không.
- Không đưa ra tuyên bố “remote storage/backups cũng đã xóa” nếu chưa kiểm tra.

**Không được lấy một response HTTP 204 làm toàn bộ bằng chứng hoàn thành.** Nó chỉ là một mắt xích trong quá trình kiểm chứng.

## 16. Runbook: đã xóa nhưng disk chưa giảm hoặc dữ liệu vẫn xuất hiện

Runbook vận hành nên tách ba tình huống khác nhau:

1. **Logical deletion không hiệu lực theo kỳ vọng**: query vẫn thấy samples nằm trong phạm vi xóa.
2. **Logical deletion hiệu lực, physical cleanup chưa rõ**: query không thấy dữ liệu nhưng bytes block/disk chưa giảm.
3. **Cleanup đã thực hiện nhưng dữ liệu “quay lại”**: exporter vẫn tiếp tục ingest mới, hoặc dashboard query hệ thống/copy khác.

```mermaid
flowchart TD
    A["Xóa TSDB: dữ liệu/dung lượng bất thường"] --> B{"Đã nhắm đúng Prometheus, selector, UTC time?"}
    B -->|Không| C["Dừng mutation; kiểm tra URL,<br/>tenant, match[], start/end và backup"]
    B -->|Có| D{"Query samples trong khoảng xóa còn không?"}
    D -->|Còn| E["Kiểm tra HTTP 204, Admin API,<br/>query lookback và datasource/replica"]
    D -->|Đã mất| F{"Đang đánh giá dung lượng nào?"}
    F -->|Chỉ df tổng| G["Tách blocks, WAL, chunks_head,<br/>snapshots và ingest mới"]
    F -->|Block bytes| H{"Cleanup/compaction đã hoàn tất?"}
    H -->|Chưa| I["Theo dõi capacity, I/O,<br/>retention và lỗi cleanup"]
    H -->|Rồi| J["Ước lượng tỷ lệ dữ liệu xóa<br/>và đối chiếu block byte trước/sau"]
    J --> K["Nếu metric xuất hiện mới:<br/>sửa exporter/relabeling"]
```

### 16.1. Trường hợp A — `delete_series` trả lỗi

Kiểm tra:

- Admin API đã được bật **ở đúng test/server** chưa?
- URL có trỏ đúng Prometheus và đúng reverse proxy path không?
- Có quyền gọi mutation không? Có bị proxy, network policy, TLS chặn không?
- `match[]` có phải series selector hợp lệ và được URL encode đúng không?
- `start`/`end` có đúng định dạng/timezone và phạm vi không?
- Prometheus có lỗi storage/permission/I/O không?

Không lặp lại một lệnh xóa rộng sau lỗi vì có thể request trước đã có tác động một phần hoặc response bị mất trên đường về. Với mutation quan trọng, cần kiểm tra **trạng thái thực tế** trước retry, không suy từ lỗi client kết nối đơn thuần.

### 16.2. Trường hợp B — HTTP 204 nhưng samples “vẫn còn”

Trước hết hỏi **chúng nằm ở thời điểm nào**:

- Nếu samples mới có timestamp **sau end**, chúng nằm ngoài phạm vi xóa; exporter có thể tiếp tục ingest.
- Nếu một Grafana panel query remote storage, local deletion không áp dụng cho bản sao.
- Nếu có hai Prometheus HA replicas, có thể một replica chưa được xóa.
- Nếu query là instant selector trong khoảng xóa, lookback có thể trả sample **từ trước khoảng xóa**; phải xem timestamp thật.
- Nếu data source hoặc selector không đúng server/tenant, bạn đang kiểm tra **database khác**.

Dùng API đọc `query_range`, `count_over_time` và các phép đối chứng ngoài range, rồi mới quyết định có cần một thao tác sửa phạm vi được phê duyệt hay không.

### 16.3. Trường hợp C — Samples mất nhưng `/series` vẫn có label

Đây có thể là hành vi **được tài liệu dự báo**: metadata series không được bảo đảm biến mất sau logical deletion, thậm chí sau cleanup. Kiểm tra **samples thật**, không yêu cầu API danh sách nhãn phải rỗng tuyệt đối nếu hợp đồng API không đảm bảo điều đó.

Nếu mục tiêu là xóa dữ liệu nhạy cảm khỏi **tất cả nơi lưu**, phải quản lý riêng index/backup/remote/logs theo quy trình. Không tuyên bố tuân thủ hoàn tất chỉ từ một metric/query.

### 16.4. Trường hợp D — Dung lượng `df` không giảm

Kiểm tra theo thứ tự:

1. Dung lượng persistent blocks trước/sau có giảm không?
2. WAL/chunks_head chiếm bao nhiêu và đang tăng không?
3. Cleanup đã được thực thi/thành công hay đang chờ compaction?
4. Nguồn vẫn ingest bao nhiêu sample/giây?
5. Có snapshot/backup hoặc thư mục khác trên cùng mount không?
6. Có peak disk tạm trong quá trình rewrite/compaction không?
7. Dữ liệu bị xóa có thực sự chiếm tỷ lệ đáng kể của tổng block bytes không?

**Quan trọng:** đừng tự xoá block ULID directories hoặc WAL segments bằng shell chỉ vì thấy chúng lớn. Tài liệu Prometheus cảnh báo cách xử lý corrupt storage bằng việc xóa thủ công là **biện pháp cuối cùng có mất dữ liệu**, không phải phương án dọn tombstones tiêu chuẩn.

### 16.5. Trường hợp E — Cần lấy lại không gian ngay vì disk đầy

Một cluster đang gần cạn dung lượng là trường hợp **nhiều rủi ro hơn**, không phải lý do để chạy `clean_tombstones` vô điều kiện. Cleanup/compaction có thể tốn disk I/O và cần chỗ cho blocks trung gian.

Hướng xử lý theo mức ưu tiên:

- Xác định đúng mount, dung lượng còn lại và thành phần lớn nhất (blocks, WAL, snapshots, dữ liệu ngoài Prometheus).
- Ngăn nguồn metrics cardinality cao tiếp tục phát sinh nếu xác định rõ thủ phạm, có rollback và quyền thay đổi cấu hình.
- Nếu cần, mở rộng volume/dung lượng khả dụng bằng phương án hạ tầng được cho phép.
- Đánh giá retention theo chính sách, hiểu rằng giảm retention sẽ xóa lịch sử nhiều metrics.
- Chỉ thực hiện deletion/cleanup khi có dung lượng tạm và phạm vi được phê duyệt.
- Giám sát query health, scrape ingestion, compaction errors và khả năng khởi động lại của Prometheus.

**Không cam kết một lệnh Admin API sẽ lập tức cứu một ổ đĩa đầy 100%.** Khi hạ tầng có vấn đề nghiêm trọng, lựa chọn ít phá hủy dữ liệu hơn (capacity/ingest control) có thể quan trọng hơn ép cleanup.

## 17. Bài toán tính toán: vì sao 50% mẫu bị xóa không có nghĩa 50% disk được thu hồi?

Giả sử một TSDB lab có:

```text
Persistent blocks: 10 GiB
WAL và chunks_head: 2 GiB
Snapshots trên cùng volume: 3 GiB
Dữ liệu khác trên cùng filesystem: 1 GiB
Tổng phần sử dụng trong ví dụ: 16 GiB
```

Trong 10 GiB persistent blocks, nhóm samples của metric lỗi có “trọng số bytes” thực sự ước lượng **2 GiB**, nhưng chỉ có **một nửa samples** của nhóm ấy bị xóa. Người vận hành dự đoán:

```text
"Đã xóa 50% samples của metric lỗi,
vậy tổng disk chắc phải giảm 50%!"
```

Đó là suy luận sai:

1. Dữ liệu lỗi chỉ chiếm một phần của blocks: **2/10 GiB**.
2. Xóa một nửa samples của nhóm không đồng nghĩa tiết kiệm đúng một nửa bytes đã nén vì chunk boundaries/index overhead.
3. WAL/head và snapshots vẫn có phần sử dụng đĩa riêng.
4. Compaction có thể cần disk tạm trước khi xóa blocks cũ.
5. Ingest mới có thể làm dung lượng tăng song song.

**Ước lượng minh họa rất thô**, nếu đúng là có thể tiết kiệm 1 GiB từ block dữ liệu lỗi và không có thay đổi khác:

```text
Trước: 16 GiB
Sau cleanup: 15 GiB
Tỷ lệ giảm toàn volume: 1 / 16 ≈ 6,25%
```

Như vậy một thao tác loại **50% samples của riêng metric lỗi** chỉ làm giảm khoảng **6,25%** dung lượng giả lập, không phải 50%. Trong thực tế kết quả có thể khác, thậm chí `df` gần như đứng yên nếu dữ liệu mới/overhead tăng cùng lúc.

### 17.1. Bảng đối chứng logical và physical

| Chỉ số | Trước xóa | Sau `delete_series` | Sau `clean_tombstones`/compaction |
| --- | --- | --- | --- |
| Samples mục tiêu còn trong query | Có | **Không** | **Không** |
| Tombstones của khoảng xóa | Chưa có | Có thể có | Được xử lý/dọn khi cleanup hoàn tất |
| Chunk data đã bị xóa vật lý | Chưa | **Không bảo đảm** | Dữ liệu đã xóa được dọn khỏi disk theo phạm vi xử lý |
| Index/label metadata còn trả được | Có | Có thể còn | Vẫn có thể còn theo chi tiết triển khai |
| Bytes persistent blocks | Baseline | Có thể gần như không đổi | Có thể giảm; phụ thuộc mức và bố cục dữ liệu |
| WAL/chunks_head | Theo vòng đời ingest | Không tự động rỗng | Không tự động rỗng |
| Samples mới từ exporter | Tiếp tục xuất hiện | **Vẫn có thể xuất hiện** | **Vẫn có thể xuất hiện** |
| Remote storage/backups | Có thể giữ bản sao | Không bị xóa tự động | Không bị xóa tự động |

### 17.2. Tại sao không đo bytes bằng `count_over_time()`?

`count_over_time(metric[1h])` đếm samples trong một range; nó không biết:

- Các samples đang nén hiệu quả tới mức nào.
- Index đã chứa nhiều labels và postings ra sao.
- Dữ liệu bị xóa nằm gọn trong một chunk hay xen với những samples còn giữ.
- Các blocks đang có bao nhiêu nguồn/mức compaction.
- WAL/head, snapshots và remote storage chiếm bao nhiêu.

PromQL cung cấp thông tin tốt để **xác minh logical visibility**, còn filesystem/TSDB metrics cung cấp thông tin cho **physical storage**. Đây là hai bằng chứng bổ sung, không phải hai cách viết khác nhau của cùng phép đếm.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — API nào thay đổi khả năng nhìn thấy dữ liệu?

Một nhóm muốn loại samples của:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

trong một giờ cụ thể.

**Câu hỏi:** Dùng `delete_series` hay `clean_tombstones` đầu tiên?

**Đáp án:** Dùng **`delete_series`** với `match[]`, `start` và `end` sau khi kiểm tra phạm vi. Endpoint này đánh dấu mẫu bị xóa logic. Chỉ khi muốn chủ động dọn dữ liệu đã đánh dấu khỏi đĩa và có đủ capacity mới cân nhắc **`clean_tombstones`**; nó không chọn selector mới.

### Bài 2 — HTTP 204 có nghĩa gì?

Lệnh `POST /api/v1/admin/tsdb/delete_series` trả `204 No Content`.

**Đáp án:** API đã xử lý yêu cầu thành công theo hợp đồng HTTP; **không** có nghĩa ngay lập tức freed 10 GiB, không nói số sample match được, không chứng minh remote copies đã bị xóa. Cần query theo range để xác minh logical deletion và đo storage sau cleanup/compaction.

### Bài 3 — Hậu quả của việc bỏ `start`/`end`

Một người gọi:

```text
POST /api/v1/admin/tsdb/delete_series
match[]=up{job="checkout"}
```

mà không truyền `start`/`end`.

**Đáp án:** Yêu cầu có thể đánh dấu xóa **toàn bộ lịch sử có thể xóa của các series `up{job="checkout"}`** trong local database, không chỉ 5 phút cuối. Đây là thao tác có rủi ro lớn và không được thực hiện trên production nếu chưa có phạm vi, owner, backup và change control.

### Bài 4 — Vì sao `/series` vẫn có nhãn sau xóa?

Một metric đã không còn samples trong range, nhưng:

```http
GET /api/v1/series?match[]=lab_requests_total{job="tombstone-lab"}
```

vẫn thấy label set.

**Đáp án:** Metadata/series index có thể còn được trả theo chi tiết triển khai; tài liệu API cảnh báo điều này **ngay cả sau clean tombstones**. Kiểm tra samples bằng `/query`/`query_range` với đúng thời điểm, không dựa vào danh sách label sets.

### Bài 5 — Đĩa chưa giảm sau delete

Ngay sau logical deletion, Grafana không còn thấy samples cũ nhưng `df` còn gần 90% used.

**Đáp án:** Không đủ bằng chứng nói delete thất bại. Dữ liệu đã đánh dấu có thể vẫn nằm trong persistent block chunks; WAL/head/snapshots chiếm chỗ khác. Cần so `prometheus_tsdb_storage_blocks_bytes`, WAL/head bytes, trạng thái compaction/clean và tốc độ ingest mới. Không tự xóa WAL.

### Bài 6 — Tại sao clean không có `match[]`?

Nhóm A đã xóa metric A, nhóm B đã xóa metric B; cả hai có tombstones. Nhóm A định gọi:

```text
POST /api/v1/admin/tsdb/clean_tombstones
```

và nghĩ sẽ chỉ dọn metric A.

**Đáp án:** Sai. Endpoint **không nhận selector/time range**, nên có thể xử lý những tombstones hiện có thuộc cả A và B. Phải phối hợp owner TSDB, đánh giá I/O/headroom và kế hoạch maintenance trước khi chạy.

### Bài 7 — Dữ liệu mới xuất hiện sau delete

Một exporter vẫn công bố:

```text
http_requests_total{user_id="u-12345"}
```

và Prometheus scrape mỗi 15 giây. Người vận hành xóa toàn bộ lịch sử hiện có, sau đó thấy series lại có sample mới.

**Đáp án:** Delete API không ngăn **ingestion tương lai**. Cần sửa instrumentation để bỏ `user_id` hoặc không xuất metrics có cardinality không phù hợp; nếu cần xóa lịch sử, thực hiện quy trình riêng sau khi đã ổn định nguồn.

### Bài 8 — Tính số sample lý thuyết

Có 2.000 series, scrape đều đặn mỗi 30 giây, muốn xóa 3 giờ lịch sử.

**Đáp án:**

```text
3 giờ = 10.800 giây
10.800 / 30 = 360 samples / series
2.000 × 360 = 720.000 samples
```

Đây là ước lượng trong điều kiện đủ scrape, không phải số samples TSDB chắc chắn sẽ xóa, và cũng không trực tiếp cho số bytes có thể reclaim.

### Bài 9 — Tại sao retention 7 ngày không tương đương delete một metric?

Một metric lỗi chỉ tồn tại trong hai giờ ngày hôm qua, nhưng operator muốn sửa bằng cách giảm retention từ 30 ngày xuống 7 ngày.

**Đáp án:** Retention 7 ngày sẽ loại những blocks quá tuổi của **toàn bộ metrics**, không chọn riêng metric lỗi trong hai giờ hôm qua; dữ liệu sai hôm qua vẫn nằm trong khoảng 7 ngày và có thể chưa bị loại. Muốn loại series/time range cụ thể, cần delete/cleanup; song song phải sửa nguyên nhân phát sinh.

### Bài 10 — Local Prometheus đã xóa, Grafana vẫn thấy series

Grafana panel A dùng local Prometheus, panel B dùng long-term storage qua remote-write/querier. Operator xóa local history.

**Đáp án:** Panel B vẫn có thể thấy lịch sử từ remote backend. Local `delete_series` **không tự truyền lệnh xóa** tới remote storage hay HA replica. Phải xác minh data source/query path và dùng chính sách/API xóa phù hợp của từng hệ thống nếu có yêu cầu.

### Bài 11 — Disk còn 1% có nên clean ngay?

Một host gần đầy ổ và có nhiều tombstones.

**Đáp án:** Không thể coi `clean_tombstones` luôn là cách cứu nhanh. Cleanup/compaction có thể cần I/O và chỗ tạm, khiến hệ thống rủi ro hơn. Kiểm tra mount/blocks/WAL, ngăn ingest gây hại, cân nhắc mở rộng disk và lập kế hoạch cleanup sau khi có đủ headroom. Không xóa thư mục block/WAL thủ công như bước đầu.

### Bài 12 — Tombstone có phải stale marker?

Một target `checkout-old` đã rời discovery. Operator nghĩ nó đã bị tombstoned tự động vì `up{instance="checkout-old"}` không còn trong instant query.

**Đáp án:** Không. **Staleness** khiến sample cũ không được dùng như hiện tại; lịch sử có thể vẫn nằm trong TSDB cho đến retention/deletion. Tombstone biểu diễn **khoảng mẫu được đánh dấu xóa** theo cơ chế xóa, không phải trạng thái target ngừng scrape.

### Bài 13 — Vì sao disk giảm 1 GiB chứ không giảm 8 GiB?

Thư mục TSDB có 16 GiB dữ liệu; một metric lỗi chiếm 2 GiB trong persistent blocks. Operator xóa khoảng một nửa samples của metric này và kỳ vọng toàn disk giảm 50%.

**Đáp án:** 50% ở đây chỉ là **tỷ lệ samples của metric lỗi**, không phải 50% của toàn filesystem. Nếu giả sử có thể tiết kiệm 1 GiB sau cleanup và dữ liệu khác không thay đổi, tổng giảm từ 16 xuống 15 GiB (6,25%), chưa tính tác động nén/chunk overhead. Không dự báo bytes freed từ % samples bị xóa.

### Bài 14 — Dữ liệu được đánh dấu xóa trong quá khứ nhưng instant query hôm nay có mẫu

Bạn xóa 10:00–12:00 UTC ngày 10/11, hôm nay instant query vẫn trả giá trị counter tăng.

**Đáp án:** Hoàn toàn có thể đúng. Những samples hôm nay nằm **ngoài thời gian đã xóa** và tiếp tục được ingest từ exporter. Muốn xác minh delete thành công, query trong khoảng 10:00–12:00 ngày 10/11 và kiểm tra timestamp sample thực tế.

### Bài 15 — Xóa dữ liệu nhạy cảm đã đủ chưa?

Một team phát hiện email khách hàng nằm trong nhãn `email`, gọi `delete_series` và `clean_tombstones` ở một Prometheus local.

**Đáp án:** Chưa thể khẳng định mọi bản sao đã xóa. Có thể còn metadata/index theo chi tiết triển khai, backup/snapshot, remote storage, logs, dashboard exports hoặc replica khác. Cần ngăn nhãn email mới, xác định hệ thống sở hữu dữ liệu và thực thi quy trình tuân thủ ở **mọi nơi lưu** theo quyền và chính sách.

### Bài 16 — Tự động xóa theo lịch có phải chiến lược chống cardinality?

Một cron job mỗi đêm xóa mọi series có `user_id` rồi clean tombstones.

**Đáp án:** Không phải chiến lược bền vững. Cách này vẫn cho phép cardinality cao xuất hiện suốt ngày, gây tải Head/WAL/TSDB, tăng I/O và nguy cơ xóa nhầm dữ liệu. Cần sửa exporter/metrics design, loại bỏ nhãn động trước ingest và đo kết quả bằng Head series/ingest metrics; deletion chỉ là xử lý lịch sử có mục tiêu.

## 19. Checklist an toàn trước và sau thao tác

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Mục tiêu deletion rõ? | Phân biệt xóa lịch sử, giảm disk, sửa cardinality, dữ liệu nhạy cảm |
| Đã biết TSDB nào? | Prometheus instance, tenant/cluster, data path và datasource đúng |
| Admin API có được bảo vệ? | Không mở công khai; có quyền, audit và quy trình cho thao tác thay đổi dữ liệu |
| Chỉ thao tác trên dữ liệu được phép? | Lab cô lập cho đào tạo; production phải có phê duyệt riêng |
| Selector đủ hẹp? | Có metric/job/namespace/service/experiment hoặc labels phân biệt thích hợp |
| `match[]` được đọc đúng? | Nhiều `match[]` chọn hợp các tập series, không phải giao |
| Có chỉ định thời gian? | `start`/`end` rõ RFC3339/UTC, kiểm tra tác động lên cả khoảng |
| Có nhớ mặc định thời gian? | Bỏ cả start/end có thể xóa toàn bộ history phù hợp |
| Đã có read-only preview? | `/series` và PromQL kiểm tra scope, tránh nhận nhầm metadata là sample |
| Đã kiểm tra dữ liệu ngoài phạm vi? | Có mẫu đối chứng trước/sau khoảng xóa |
| Có backup/snapshot phù hợp? | Khả năng phục hồi và chính sách dữ liệu được xác minh |
| Disk đủ cho compaction/cleanup? | Có headroom tạm, không cố cleanup khi filesystem cạn |
| Đã xử lý nguồn phát sinh? | Exporter/metric labels không tiếp tục tạo cardinality xấu |
| `delete_series` trả kết quả hợp lệ? | Kiểm tra HTTP status, log và phạm vi thực tế |
| Đã xác minh query logic? | Samples mục tiêu không còn; data ngoài selector/range còn |
| Không nhầm metadata? | `/series` có thể vẫn liệt kê label set sau xóa |
| Có kế hoạch cleanup? | Hiểu `clean_tombstones` không có selector, thời điểm và tải phù hợp |
| Đã đo bytes đúng nơi? | Persistent blocks, WAL/head, snapshots, TSDB path và filesystem |
| Đã tính ingest mới? | Có số liệu tại T0/T1/T2 và ghi nhận tốc độ nhập samples |
| Retention có rõ? | Chính sách time/size không bị nhầm với delete theo metric |
| Remote/HA replicas có kiểm kê? | Không giả định local delete lan sang hệ thống khác |
| Compliance có kiểm chứng? | Backup, index, remote, logs, dashboards được xử lý theo yêu cầu |
| Không sửa block/WAL thủ công? | Chỉ dùng công cụ, quy trình khôi phục chính thức |
| Có thể giải thích kết quả? | Phân biệt logical visibility và physical reclamation bằng bằng chứng |

## 20. Tóm tắt và quy tắc quyết định

Hãy nhớ mô hình hai giai đoạn:

```text
Yêu cầu xóa dữ liệu
         |
         v
delete_series(selector, time range)
         |
         v
LOGICAL DELETION
  - samples mục tiêu không còn query được
  - tombstone ghi nhận khoảng xóa
  - bytes vật lý có thể vẫn còn
         |
         v
compaction hoặc clean_tombstones
         |
         v
PHYSICAL RECLAMATION
  - dữ liệu đã đánh dấu được loại khỏi disk theo block cleanup
  - block bytes có thể giảm
  - WAL/head/snapshots/remote copies vẫn cần xem riêng
         |
         v
Sửa ingestion/retention và quan sát
  - ngăn dữ liệu xấu tái xuất hiện
  - kiểm chứng ổ đĩa, scrape và query health
```

**Tóm tắt năm điểm quan trọng:**

1. **Tombstone là dấu xóa logic, không phải thao tác `unlink` chunk file tức thời.** Sau `delete_series`, mẫu mục tiêu biến khỏi query nhưng có thể vẫn chiếm bytes trong blocks.
2. **`clean_tombstones` và compaction tạo cơ hội thu hồi dung lượng vật lý.** Endpoint cleanup không nhận `match[]` riêng, có thể tốn I/O và cần đủ disk headroom.
3. **Đừng đánh giá bằng một thước đo duy nhất.** Query xác minh logical deletion; block/WAL/head metrics và filesystem xác minh physical storage. Metadata series vẫn có thể tồn tại sau khi mẫu đã bị xóa.
4. **Retention, ingestion và remote storage là những cơ chế riêng.** Retention loại block đủ điều kiện; sửa exporter/relabeling chặn dữ liệu mới; xóa local không tự xóa remote copies, backups hoặc HA replica khác.
5. **Xóa dữ liệu là thao tác cần quản trị.** Rà soát selector/time range, quyền, backup, disk headroom, audit và mục tiêu trước khi gọi Admin API; không có lệnh undo đơn giản hoặc cam kết tự động giải phóng toàn bộ dung lượng mong muốn.

Với góc nhìn TSDB này, đội vận hành có thể trả lời chính xác các câu hỏi: “Dữ liệu còn được query không?”, “Dữ liệu vật lý còn nằm ở đâu?”, “Khi nào dung lượng được thu hồi?” và “Điều gì ngăn vấn đề tái diễn?”. Những câu trả lời đó là nền tảng để vận hành Prometheus an toàn trước biến động cardinality, retention và áp lực disk.

### Tài liệu tham khảo chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): block layout, tombstone files, WAL, Head, compaction, time/size retention và disk sizing.
- [Prometheus — HTTP API: TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis): điều kiện bật admin API, snapshot, Delete Series và Clean Tombstones.
- [Prometheus — HTTP API: Delete Series](https://prometheus.io/docs/prometheus/latest/querying/api/#delete-series): `match[]`, `start`, `end`, HTTP 204 và cảnh báo metadata có thể còn.
- [Prometheus — HTTP API: Clean Tombstones](https://prometheus.io/docs/prometheus/latest/querying/api/#clean-tombstones): API không nhận tham số, dọn dữ liệu bị đánh dấu xóa khỏi disk.
- [Prometheus — HTTP API: TSDB Stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): thống kê series/head/cardinality để điều tra nguyên nhân.
- [Prometheus — Command-line Flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.enable-admin-api`, data path và các lựa chọn TSDB theo phiên bản.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): quyền truy cập HTTP/admin endpoints và bảo vệ dữ liệu vận hành.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): lookback/staleness và ý nghĩa truy vấn instant/range khi kiểm tra xóa.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): danh tính series theo metric name và label set.
- [Prometheus — TSDB format documentation](https://github.com/prometheus/prometheus/tree/main/tsdb/docs/format): tài liệu định dạng blocks, WAL và tombstone records khi cần nghiên cứu sâu, không phải hướng dẫn chỉnh file thủ công.
