# Nén block và công việc compaction chạy nền

## Mục tiêu bài học

Trong chương **TSDB** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus tiếp nhận liên tục các mẫu metrics theo mô hình chuỗi thời gian, vừa phục vụ truy vấn PromQL/Grafana và alerting rules, vừa phải tổ chức lại dữ liệu trên đĩa sao cho truy vấn, lưu trữ và khôi phục vẫn hiệu quả. Hai khái niệm thường bị nhập làm một là **nén dữ liệu** và **compaction**: chúng liên quan nhưng không đồng nghĩa.

- **Nén chunk** là cách lưu các mẫu cùng series thành một biểu diễn nhị phân gọn hơn, tận dụng tính liên tiếp của timestamps và giá trị. Với float samples, Prometheus truyền thống dùng mã hóa kiểu XOR; các phiên bản mới có thể hỗ trợ encoding khác theo cấu hình.
- **Compaction block** là quá trình nền tổ chức lại một hoặc nhiều block TSDB thành block mới, tái tạo chỉ mục/chunks, gộp những khoảng thời gian thích hợp và áp dụng những bản ghi xóa (tombstones) khi đủ điều kiện.
- **Retention** là cơ chế giữ/xóa dữ liệu cũ theo thời gian/dung lượng; không phải thao tác biến 2 giờ dữ liệu thành 2 giờ dữ liệu “ít chi tiết hơn”.
- **WAL (write-ahead log)** và **Head** giữ dữ liệu đang ghi, cho phép khôi phục sau restart; chúng khác các block bất biến đã hoàn thành.

Sau bài học, bạn có thể:

1. Giải thích luồng **scrape → Head/WAL → block ~2 giờ → compaction nhiều cấp → retention**.
2. Đọc cấu trúc thư mục TSDB, phân biệt `chunks`, `index`, `meta.json`, `tombstones`, `wal` và `chunks_head`.
3. Hiểu khác nhau giữa **mã hóa/nén samples** và **việc gộp block**, không nhầm compaction với downsampling hay remote storage.
4. Diễn giải vì sao một block mới tồn tại **cùng lúc** với các block nguồn và hậu quả cho capacity planning.
5. Tính các ví dụ dung lượng từ sample rate, retention, bytes/sample, WAL/Head và phần đệm compaction.
6. Phân tích các metrics tự giám sát của Prometheus về compaction, reload, số block, Head/WAL và lỗi.
7. Đọc danh sách block qua `/api/v1/status/tsdb/blocks` và `promtool tsdb list`, hiểu `minTime`/`maxTime`/`level`/`sources`.
8. Thiết kế retention time/size phù hợp, nhận ra điểm khác nhau giữa cấu hình Prometheus hiện hành và các cờ CLI đời cũ.
9. Phân biệt compaction thông thường với các tình huống overlap/out-of-order, delete/tombstones và backfill.
10. Thực hiện lab quan sát **read-only** trên môi trường thử nghiệm; không xóa/chỉnh các thư mục block bằng tay.
11. Xử lý sự cố: compaction chậm, fail, disk tăng đột biến, thiếu headroom, backlog block, query chậm và restart mất nhiều thời gian.
12. Viết checklist giám sát, phục hồi và bàn giao vận hành mà không hứa compaction bảo đảm durability hoặc high availability.

**Giới hạn của bài:** Các file, lệnh, tên metrics và cấu hình được trình bày cho **Prometheus server mode có local TSDB**. Grafana, Thanos, Mimir, remote write receiver, Prometheus Agent mode hoặc các phiên bản Prometheus khác có thể vận hành compaction và retention khác. Mọi lệnh can thiệp phải được kiểm tra theo phiên bản thật và trên bản sao/môi trường lab trước.

## 1. Vì sao Prometheus cần nén và compaction?

Prometheus thu một lượng lớn samples có cấu trúc gần giống nhau:

```text
http_requests_total{service="checkout",instance="a:8080"} 1000 @ 10:00:00
http_requests_total{service="checkout",instance="a:8080"} 1008 @ 10:00:15
http_requests_total{service="checkout",instance="a:8080"} 1020 @ 10:00:30
...
```

Timestamps cách nhau đều, labels hầu như lặp lại theo series, còn giá trị Counter/Gauge nhiều khi biến đổi có quy luật. Nếu lưu mỗi sample dưới dạng text đầy đủ, chi phí đĩa, index và I/O sẽ rất lớn.

Prometheus giải quyết bằng hai lớp:

1. **Chunk encoding:** lưu dãy samples của cùng series trong một hoặc nhiều chunks được mã hóa hiệu quả, tránh lặp toàn bộ labelset cho từng sample. Với float samples, kỹ thuật XOR khai thác các bit trùng nhau giữa các giá trị liên tiếp; timestamp cũng được mã hóa hiệu quả.
2. **Block layout và compaction:** dữ liệu cuối cùng được đóng thành các block theo cửa sổ thời gian, có index để tra metric/label, chunks để đọc samples và metadata để xác định khoảng dữ liệu. Công việc nền gộp các block nhỏ thành block lớn hơn, giảm số block cần quản lý và có thể giảm overhead/chunks phân mảnh.

**Không phải cứ compaction xong là số samples giảm.** Khi compaction thông thường không có thao tác xóa, số samples dữ liệu logic được giữ lại; hệ thống chỉ sắp xếp và mã hóa lại một cách thích hợp. Nó không tự tính lại sample trung bình 5 phút hay xóa những đỉnh tải để tiết kiệm đĩa.

### 1.1. Ba thước đo hiệu quả khác nhau

| Thước đo | Nói về điều gì? | Compaction/nén có thể tác động ra sao? |
| --- | --- | --- |
| Bytes/sample | Dung lượng tương đối của samples/chunks | Encoding và chunks có thể giảm overhead |
| Số block | Bao nhiêu đơn vị dữ liệu TSDB cần quản lý | Compaction gộp nhiều block thành ít block hơn |
| Thời gian truy vấn | I/O, index/chunk reads, cache, lượng series | Có thể cải thiện do ít block hơn, nhưng phụ thuộc query/cardinality |
| Thời gian ingest | Khả năng append samples/WAL/Head | Compaction dùng chung tài nguyên có thể gây cạnh tranh I/O/CPU |
| Retention age | Dữ liệu cũ được giữ bao lâu | Do retention policy, không do compression ratio |
| Durability | Khả năng sống sót khi ổ/node hỏng | Local compaction **không** tạo replication/backup |

### 1.2. Sơ đồ đường đi dữ liệu

```mermaid
flowchart LR
    A["Targets / exporters"] --> B["Scrape + sample validation"]
    B --> C["Head: mẫu mới và series đang hoạt động"]
    C --> D["WAL + chunks_head trên đĩa"]
    C --> E["Head compaction / đóng block ban đầu"]
    E --> F["Block ~2h: chunks, index, meta"]
    F --> G["Background block compaction"]
    G --> H["Block dài hơn: chunks + index mới"]
    H --> I["Retention cleanup theo time/size"]
    C --> Q["PromQL Query Engine"]
    F --> Q
    H --> Q
```

Sơ đồ là mô hình logic: WAL bảo vệ write path và Head có thể sử dụng memory-mapped chunks; cơ chế nội bộ thay đổi theo phiên bản. Người vận hành không được suy rằng dữ liệu vừa scrape đã nằm ngay trong một block bất biến dài hai giờ.

## 2. Các thành phần TSDB trước khi compaction

### 2.1. Head: vùng dữ liệu đang được ghi

**Head** là khu vực đang tiếp nhận samples của các series. Prometheus ghi samples mới theo chu kỳ scrape hoặc các đường ingest tương ứng, duy trì cấu trúc phục vụ truy vấn gần thời điểm hiện tại. Dữ liệu ở Head **chưa phải block bất biến hoàn chỉnh** trên đĩa.

Head có thể có:
- Thông tin các series đang hoạt động.
- Các chunks đang mở và chunks đã đóng nhưng còn thuộc Head.
- Metadata/index trong bộ nhớ, phục vụ append và query.
- Cơ chế bảo vệ và phục hồi liên quan WAL/Head chunks.

**Đừng đồng nhất “Head trong RAM” với “không có byte nào trên đĩa”.** Prometheus có thư mục `chunks_head` cho các Head chunks memory-mapped và thư mục `wal`; hai phần này cần disk space thực sự.

### 2.2. WAL: bảo vệ quá trình append

WAL ghi dữ liệu để Prometheus có thể replay khi restart hoặc crash trước lúc dữ liệu Head được compact thành block. Theo tài liệu lưu trữ chính thức, WAL dùng các segment files khoảng **128 MB**; server giữ ít nhất một số WAL files và có thể giữ nhiều hơn để bảo vệ khoảng dữ liệu chưa compact.

Cần hiểu ba điều:

- **WAL không phải bản sao/backup của toàn bộ TSDB.** Khi block đã được compact và các WAL segments tương ứng đã an toàn để truncate/checkpoint, chúng có thể được dọn.
- **WAL thường lớn hơn block đã nén.** Không lấy số bytes của WAL để dự đoán số bytes/sample trong block bất biến.
- **WAL replay sau restart có chi phí thời gian/CPU/RAM**, đặc biệt khi cardinality, traffic hoặc WAL backlog cao.

### 2.3. `chunks_head`: Head chunks đã được ghi/mmap

Prometheus có thể ghi những chunks đã đóng thuộc Head xuống các files memory-mapped. Chúng vẫn là một phần vòng đời Head/WAL chứ không nên coi là các **block ULID** bất biến có index/meta như block thông thường.

Nhờ mmap, không phải mọi chunk quá khứ gần đều ở trong heap, nhưng file vẫn nằm trên disk; `retention.size` không phải hard quota cắt giảm bất kỳ bytes nào ở `chunks_head` ngay lập tức.

### 2.4. Block đã hoàn tất: bất biến về mặt vận hành

Một block TSDB bình thường được nhận diện bằng **ULID** và có cấu trúc điển hình:

```text
data/
├── 01J2M6...ULID_A/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01J2M7...ULID_B/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000123
    └── checkpoint.00000012/
        └── 000000000
```

Các tên ULID/files trên là minh họa, không bảo đảm mọi phiên bản có cùng số lượng file hoặc `tombstones` luôn hiện diện.

| Thành phần | Nhiệm vụ |
| --- | --- |
| Thư mục block ULID | Định danh một block hoàn tất, phục vụ đọc |
| `chunks/` | Segment files chứa chunks dữ liệu chuỗi thời gian |
| `index` | Ánh xạ metric/labelsets và postings để tìm series/chunks |
| `meta.json` | Min/max time, stats, compaction level và sources |
| `tombstones` | Những khoảng samples được đánh dấu xóa mà chưa nhất thiết đã gỡ vật lý |
| `wal/` | Write-ahead log cho Head, phục vụ khôi phục |
| `chunks_head/` | Chunks thuộc Head được đặt trên đĩa/mmap |

Theo tài liệu Prometheus, chunk segment trong các block có thể lên đến **512 MB theo mặc định**. Đây là kích thước **segment file**, không phải “mỗi block 512 MB”.

## 3. Đọc `meta.json` để hiểu một block

Một metadata rút gọn có dạng minh họa:

```json
{
  "ulid": "01J2M7AK8D4H1CQXX6CZ9SP51P",
  "minTime": 1717200000000,
  "maxTime": 1717207200000,
  "stats": {
    "numSamples": 24000000,
    "numSeries": 100000,
    "numChunks": 150000
  },
  "compaction": {
    "level": 1,
    "sources": ["01J2M7AK8D4H1CQXX6CZ9SP51P"]
  },
  "version": 1
}
```

**Đây là JSON minh họa**, không phải metadata của một TSDB đã đọc. Các timestamps ở đơn vị **milliseconds Unix**, và `maxTime - minTime = 7.200.000 ms = 2 giờ`. Một số trường nội bộ/versions có thể khác.

### 3.1. Ý nghĩa các trường

- `ulid`: định danh của block; không coi là timestamp đánh giá PromQL hoặc series ID.
- `minTime`: thời điểm bắt đầu khoảng dữ liệu mà block quản lý.
- `maxTime`: biên trên của block. Trong biểu diễn TSDB phổ biến, block bao phủ **[minTime, maxTime)** (biên trên không bao gồm); phải đọc cả hai.
- `stats.numSeries`: số series được ghi trong block, không phải số active series ngay bây giờ.
- `stats.numSamples`: số mẫu trong block, không phải tổng toàn TSDB hoặc sample ingest/s.
- `stats.numChunks`: số chunks dữ liệu, không đồng nghĩa số series.
- `compaction.level`: mức compaction; level lớn hơn **thường** biểu thị block đã được gộp/compact nhiều vòng, nhưng không tự tính được mức tiết kiệm bytes.
- `compaction.sources`: các ULID nguồn được ghi trong metadata sau các vòng compaction; dùng để kiểm tra nguồn gốc, không thể khôi phục raw source files nếu chúng đã bị cleanup.

### 3.2. `level` không phải cấp độ “nén mất dữ liệu”

Compaction level **không phải cấp độ gzip** hay “giảm sample resolution”. Block level 2 không có nghĩa chỉ còn một sample cho mỗi hai samples level 1. Đó là metadata của quy trình tổ chức lại block.

### 3.3. Vì sao block stats trước và sau có thể khác?

Khi so hai source blocks với output sau compaction:

- Số block giảm (ví dụ 3 thành 1).
- Số chunks có thể đổi do tái mã hóa/gộp.
- Index size và số postings có thể đổi.
- Tổng samples logic thường được giữ, **trừ khi** có tombstones, phạm vi dữ liệu bị loại theo chính sách hoặc trường hợp overlap/duplicate cần xử lý theo semantics cụ thể.
- `numSeries` không đơn giản bằng tổng `numSeries` các source vì cùng một series có thể xuất hiện trong nhiều blocks.

**Không yêu cầu** `output.numSeries = sum(source.numSeries)` như một invariant. Nếu một series tồn tại ở cả ba blocks, output thường chỉ có một series identity đại diện cho dữ liệu gộp trong khoảng output.

## 4. Nén chunk khác compaction block thế nào?

### 4.1. Mã hóa float samples trong chunks

Các samples thuộc một series thường có timestamp gần đều và giá trị float. Prometheus truyền thống sử dụng kỹ thuật mã hóa theo thời gian và **XOR của bit pattern float liên tiếp**; khi nhiều bit không thay đổi, số bit cần lưu có thể thấp hơn một giá trị double thô 64-bit mỗi lần.

Ví dụ logic:

```text
t0: 1717200000  value: 100.0
t1: 1717200015  value: 100.5
t2: 1717200030  value: 101.0
t3: 1717200045  value: 100.5

Không cần lặp labelset dài cho mỗi sample;
timestamps và float patterns có thể mã hóa theo quan hệ với trước đó.
```

Đây là **nguyên lý**, không mô phỏng bitstream XOR thực. Compression ratio thay đổi theo bản chất metric: Counter đều đặn có thể khác Gauge nhiễu hoặc histogram.

**Lưu ý phiên bản:** Tài liệu cấu hình Prometheus hiện hành đã mô tả tùy chọn `storage.tsdb.chunk_encoding.floats` với `xor`/`xor2` và các hạn chế tương thích khi dùng XOR2. Không khẳng định mọi Prometheus đều chỉ ghi XOR, cũng không tự bật encoding mới khi có Thanos/remote tools hoặc yêu cầu rollback phiên bản cũ.

### 4.2. Histogram không dùng đúng cùng đường mã hóa float

**Classic histogram** là nhiều series float (ví dụ `_bucket{le="..."}`, `_count`, `_sum`) và được lưu theo cơ chế float series tương ứng.

**Native histogram** là sample type đặc biệt, có layout bucket/count/sum, được mã hóa theo cơ chế histogram phù hợp. Vì vậy số bytes/sample, chi phí index, tốc độ query và cách compaction có thể khác classic histogram. Khi tính capacity phải dùng measurements thực tế, không lấy một tỷ lệ cố định 1 byte/sample cho mọi mẫu native histogram.

### 4.3. Block compaction làm những gì?

Khi compactor lựa chọn các block đủ điều kiện, nó cần:
1. Đọc metadata và xác định tập source blocks.
2. Mở index/chunk readers cho các sources.
3. Hợp nhất series/chunks theo identity/time range; xử lý overlap nếu có theo semantics compactor.
4. Áp dụng tombstones phù hợp để không mang dữ liệu đã đánh dấu xóa vào block mới.
5. Viết index, chunks, meta cho block output mới.
6. Đảm bảo block mới có thể được nạp và thay thế source blocks đúng cách.
7. Dọn source blocks sau khi output an toàn và được TSDB quản lý.

Compaction có thể giúp giảm số block cần truy cập và cải thiện bố cục chunks/index. Tuy nhiên nó cũng **tiêu thụ CPU, disk read/write và I/O bandwidth**; trong lúc chạy, ingestion và queries cùng dùng các tài nguyên đó.

### 4.4. Compaction không phải downsampling

| Tác vụ | Đầu vào → đầu ra | Có thay độ phân giải dữ liệu không? |
| --- | --- | --- |
| Chunk encoding/nén | Samples → bytes hiệu quả hơn | Thông thường không |
| TSDB block compaction | Nhiều blocks/blocks có tombstones → block mới | Thông thường không tự làm downsample |
| Retention | Blocks cũ → xóa khi hết hạn/vượt quota | Có **mất dữ liệu theo chính sách**, không phải sampling |
| Recording rule | Biểu thức PromQL → series mới theo nhịp evaluation | Có tạo **series tổng hợp riêng** |
| Downsampling của long-term backend | Dữ liệu có độ phân giải cao → dữ liệu tổng hợp ở độ phân giải thấp hơn | Có, tùy backend/chính sách |

Prometheus local block compaction **không tự biến** 15-second samples thành 5-minute averages. Thanos hoặc hệ long-term storage có thể có downsampling/compactor riêng; không áp dụng giải thích đó cho TSDB compaction tiêu chuẩn.

## 5. Từ Head sang block ban đầu khoảng 2 giờ

Tài liệu Prometheus mô tả samples được nhóm thành những block ban đầu dài khoảng **hai giờ**. Dữ liệu gần hiện tại còn ở Head, còn block đã hoàn tất được lưu thành một thư mục với ULID riêng.

### 5.1. Timeline minh họa

```text
00:00 ────── 02:00 ────── 04:00 ────── 06:00 ────── 08:00
 |  Block A ~2h  |  Block B ~2h  |  Block C ~2h  |
                                      | Head đang nhận samples gần hiện tại ...

Sau khi các block nhỏ đủ điều kiện:
[ Block A ][ Block B ][ Block C ] → [ Block mới dài hơn ]
```

Timeline là **mô hình khái niệm**. Thời điểm job scrape, xử lý WAL, lịch Head compaction, restart và các tính năng phiên bản mới có thể khiến block xuất hiện trễ hoặc có đặc điểm khác. Không coi mỗi lần đồng hồ nhảy đúng 02:00 là Prometheus bắt buộc đã hoàn tất compaction.

### 5.2. Hai giờ là **kích thước thời gian**, không phải lịch cron

Không có một cron job đơn giản “cứ đúng 2 giờ thì gộp mọi block” cho người dùng tùy ý chạy. TSDB có quá trình lập kế hoạch và chạy compaction **nội bộ**; nó xem các blocks, các khoảng thời gian, trạng thái Head và điều kiện thực tế.

Việc restart ngay trước mốc dự kiến không bắt buộc tạo block mới ngay sau startup; replay WAL/Head và lịch compaction phụ thuộc nội bộ.

### 5.3. Block mới không phải WAL checkpoint

**Head compaction** tạo block TSDB bất biến cho dữ liệu đã đến tuổi đóng block. **WAL checkpoint/truncation** quản lý lịch sử ghi cần để replay Head. Chúng phối hợp nhưng là hai tác vụ khác nhau.

Một hệ thống có nhiều WAL segments trong khi số block chưa tăng không tự khẳng định compactor bị treo; cũng có thể do mới ingest chưa đủ khoảng, Head lớn hoặc lịch nội bộ. Quan sát nhiều metrics/logs trước khi chẩn đoán.

### 5.4. Dữ liệu mới có thể được truy vấn trước khi vào block

Ngay sau scrape, Prometheus có thể phục vụ query trên Head. Người dùng Grafana không cần chờ đủ hai giờ. Nếu query “mất 2 giờ dữ liệu gần nhất”, không nên kết luận đó là hậu quả tất yếu của compaction — phải kiểm tra ingestion, WAL/Head replay, scrape, staleness và query range.

## 6. Compaction nhiều cấp (leveled compaction) của các block đã hoàn tất

Sau khi có những block ban đầu, Prometheus thực hiện **background compaction** để tổ chức lại blocks theo những khoảng thời gian dài hơn. Tài liệu storage chính thức nêu mức trần khoảng thời gian của block đã compact là **10% retention time hoặc 31 ngày, lấy giá trị nhỏ hơn**. Đây là **giới hạn** cho khoảng block, không phải cam kết block ở đĩa sẽ có đúng độ dài đó.

### 6.1. Tại sao phải gộp block nhỏ?

Giả sử retention là 30 ngày và tất cả dữ liệu chỉ giữ thành block 2 giờ:

\[
N_{\text{block}} = \frac{30 \times 24}{2} = 360
\]

Với một lượng dữ liệu lớn, 360 blocks tạo overhead khi:
- Load danh sách/metadata blocks.
- Mở nhiều index/chunk readers cho query dài.
- Quản lý postings, symbol tables, chunks và file descriptors.
- Thực hiện retention cleanup, backup, kiểm tra tính nhất quán.

Gộp các block liền kề thành block lớn hơn có thể giảm overhead về số lượng blocks. Nhưng mục tiêu không phải **cứ ít block nhất là tốt**: blocks quá dài có chi phí compaction lớn, khó xóa theo retention một cách mịn và tăng I/O đột biến.

### 6.2. Minh họa compaction theo cấp

```text
Các block ban đầu:
  [00:00-02:00] [02:00-04:00] [04:00-06:00] [06:00-08:00] ...
       level thấp          level thấp        level thấp

Compaction đủ điều kiện:
  [       block khoảng dài hơn       ] [     các block còn lại     ]

Vòng sau (khi có đủ blocks phù hợp):
  [             block dài hơn nữa                   ]
```

Các mức thời gian thực tế do planner của TSDB quyết định theo phiên bản, cấu hình và dữ liệu. Không được xem một biểu đồ cấp độ như sơ đồ “luôn chính xác ba block 2 giờ thành một block 6 giờ”; đó chỉ là ví dụ về việc gộp.

### 6.3. Tính ngưỡng trần theo retention

Nếu retention time được cấu hình:

| Retention time | 10% retention | Trần khoảng block theo tài liệu |
| --- | ---: | --- |
| 15 ngày | 1,5 ngày (36 giờ) | Tối đa 36 giờ |
| 30 ngày | 3 ngày | Tối đa 3 ngày |
| 90 ngày | 9 ngày | Tối đa 9 ngày |
| 400 ngày | 40 ngày | Tối đa 31 ngày |
| 7 ngày | 16,8 giờ | Tối đa 16,8 giờ |

**Lưu ý:** Bảng chỉ tính **giới hạn**, không phải dự báo chính xác block duration thực tế. Có thể tồn tại block nhỏ hơn, block do backfill, block cũ tạo bởi config/version khác, hoặc block đã bị giới hạn bởi chính sách riêng.

Nếu retention chủ yếu dựa trên **size** thay vì time, cần xem cách phiên bản Prometheus xác định các compaction ranges; không tự suy “block sẽ lớn bằng 10% dung lượng ổ đĩa”.

### 6.4. Compaction level khác retention tier

Một block `compaction.level=3` không có nghĩa dữ liệu “được giữ ba tháng” hoặc “đã qua ba ngày”. Level nói về quá trình compaction, còn retention quyết định điều kiện dọn xóa.

Một block có thể được giữ lâu hơn dự kiến theo time retention vì **chỉ xóa cả block khi dữ liệu của block đã hết hạn**. Nếu chỉ một phần block nằm trước ngưỡng retention, việc xóa cả block sẽ làm mất dữ liệu còn hạn; Prometheus giữ block cho đến khi đủ điều kiện theo chính sách.

### 6.5. Overlapping blocks là trường hợp riêng

Trong điều kiện ghi tăng dần thông thường, TSDB muốn quản lý các block có time ranges phù hợp và không bị overlap bất thường. Tuy nhiên, ingest out-of-order (nếu được cho phép), backfill hoặc thao tác từ công cụ bên ngoài có thể tạo overlapping ranges.

**Overlapping compaction**/vertical merge có quy tắc riêng, nhằm xử lý dữ liệu từ những blocks có khoảng giao nhau. Không áp dụng giả định “mọi source blocks liền nhau hoàn toàn, không trùng timestamp” cho loại compaction này.

Khi quan sát `prometheus_tsdb_vertical_compactions_total` (nếu có trong phiên bản), giá trị tăng không tự chứng minh dữ liệu hỏng; nó cho biết có những cuộc compaction liên quan overlaps. Cần đối chiếu logs, ingestion out-of-order policy và metadata trước khi kết luận.

## 7. Vòng đời một công việc background compaction

Với TSDB local, compaction được Prometheus lên kế hoạch/chạy trong nền. Đây là hoạt động phục vụ data layout, không phải task người vận hành phải bấm thủ công mỗi giờ.

### 7.1. Các giai đoạn logic

```mermaid
flowchart TD
    A["Scan/load metadata các block"] --> B{"Có nhóm block đủ điều kiện?"}
    B -->|Không| C["Giữ nguyên; tiếp tục chu kỳ vận hành"]
    B -->|Có| D["Chọn source block set"]
    D --> E["Đọc index + chunks + tombstones"]
    E --> F["Merge series/chunks; ghi index/chunks block mới"]
    F --> G{"Ghi/kiểm tra output thành công?"}
    G -->|Không| H["Ghi nhận lỗi, giữ dữ liệu nguồn; cảnh báo"]
    G -->|Có| I["Đưa block mới vào bộ dữ liệu quản lý"]
    I --> J["Dọn source blocks khi an toàn"]
    J --> K["Retention cleanup nếu đủ điều kiện"]
```

Đây là sơ đồ **khái niệm**, không phải mọi chi tiết transaction/lock của implementation. Điều người vận hành cần nhớ: **không xóa source blocks trước khi output an toàn**; quá trình cần thêm không gian đĩa tạm thời.

### 7.2. Chọn source blocks (planning)

Compactor xem:
- `minTime`/`maxTime` của các blocks.
- Duration/level/nguồn gốc từ metadata.
- Các nhóm block có thể gộp theo khoảng thời gian hợp lệ.
- Trạng thái compaction trước đó và những trường hợp overlap.
- Những tombstones đủ điều kiện khiến rewrite một block có ý nghĩa.
- Những hints/flags đặc biệt theo phiên bản như ingest out-of-order hoặc tích hợp long-term shipper.

Trong các phiên bản mới, planner còn có thể có các loại block từ partial-view data, stale/selected series hoặc các feature flags đặc thù; **không suy ra cách nhóm từ một hình minh họa cũ** nếu thực tế dùng bản Prometheus mới.

### 7.3. Đọc và gộp dữ liệu

Để gộp nhiều sources, Prometheus cần đọc index, postings, chunks và tombstones để xác định series/giá trị nào phải xuất hiện trong block mới.

Một series xuất hiện trong nhiều blocks **vẫn là cùng một series identity** nếu labelset trùng nhau. Compactor có thể tái tạo chunks/index hợp lý cho khoảng mới; query engine sau đó tìm dữ liệu thông qua block mới thay vì nhiều blocks nguồn.

Với overlap/out-of-order, điều kiện kết hợp samples phức tạp hơn, và phải theo semantics của implementation. Không tự xây một thuật toán “bỏ sample sau” để mô tả toàn bộ compaction.

### 7.4. Ghi output block và tải lại

Compactor ghi ra block mới với chunks/index/meta. Trong giai đoạn ghi, **source blocks vẫn tồn tại**. Khi output được nhận vào tập blocks đang hoạt động và quy trình đảm bảo phù hợp, source blocks mới được dọn.

**Hệ quả về disk:** Nếu source blocks đang chiếm 20 GiB, và output block sau compaction chiếm 15 GiB, có thời điểm cần khoảng **35 GiB** để chứa cả nguồn và output, chưa kể WAL, Head, temp files, hệ thống file metadata và các workload khác. Không chờ thấy output nhỏ hơn để cho rằng đĩa chắc chắn không đầy.

Đây chỉ là phép cộng capacity minh họa, không phải một cam kết peak disk tuyệt đối; thực tế phụ thuộc file lifecycle và số compactions đang diễn ra.

### 7.5. Cleanup nguồn và xác minh dữ liệu

Sau compaction thành công, số lượng block có thể giảm. Tổng số samples logic vẫn có thể được query ở cùng timestamps (trừ tombstones/retention/overlap handling). Người vận hành có thể dùng:

- `promtool tsdb list`: đọc danh sách blocks.
- `/api/v1/status/tsdb/blocks`: xem metadata loaded blocks, nếu endpoint được hỗ trợ.
- Metrics `prometheus_tsdb_compactions_total` và `prometheus_tsdb_compactions_failed_total`.
- Query baseline của một chuỗi ổn định tại timestamps trước/sau quá trình.

**Không cần xóa source directories thủ công** sau khi thấy block output. Prometheus quản lý transaction/lifecycle của TSDB; xóa nhầm có thể làm mất dữ liệu hoặc tạo trạng thái không nhất quán.

### 7.6. Công việc nền có thể cạnh tranh tài nguyên

Compaction vừa đọc nhiều chunks/index, vừa ghi block mới, nên gây:
- Disk I/O lớn hoặc latency tăng.
- CPU phục vụ merge/encoding.
- Cache/page cache pressure.
- Tạm tăng disk usage.
- Có thể tác động tới query latency hoặc ingest trong hệ hạn chế tài nguyên.

**Compaction chậm không tự đồng nghĩa compactor lỗi.** Cần so input sample rate, cardinality, disk throughput, lỗi I/O, duration và failures. Trên shared storage, I/O từ workload khác cũng ảnh hưởng.

## 8. Compaction và cơ chế xóa bằng tombstones

Một thao tác xóa series thông qua cơ chế TSDB hợp lệ không nhất thiết xóa bytes khỏi chunks ngay lập tức. Prometheus có thể ghi **tombstones** mô tả khoảng dữ liệu không còn được query.

### 8.1. Logical delete trước, physical cleanup sau

```text
Block B:
  chunks/ chứa samples
  index ánh xạ labelsets → chunks
  tombstones ghi nhận khoảng samples cần loại

Query:
  bỏ qua samples bị tombstone che

Compaction phù hợp:
  viết lại chunks/index, không mang samples bị xóa vào block mới
  khi an toàn, dọn block nguồn
```

Do vậy, nếu vừa xóa series theo API được ủy quyền mà dung lượng disk chưa giảm ngay, **không** kết luận API vô tác dụng. Phải quan sát tombstones, lịch compaction và retention cleanup.

### 8.2. Tombstone không phải “xóa toàn bộ time series database”

Tombstone gắn với các series và khoảng thời gian được chỉ định; các samples còn lại vẫn có thể tồn tại. Một số blocks có thể được rewrite để dọn tombstones theo planner; quy tắc chính xác thay đổi theo version/compaction conditions.

### 8.3. Tránh thao tác xóa tùy tiện

Các Prometheus admin APIs cho xóa series/clean tombstones là **destructive operations**, thường yêu cầu `--web.enable-admin-api` và quyền truy cập hạn chế. Bài này **không** hướng dẫn gọi các endpoints phá dữ liệu trên production.

Nếu có yêu cầu tuân thủ/xóa dữ liệu nhạy cảm:
1. Có policy, ticket và người phê duyệt.
2. Xác nhận target series/time range bằng truy vấn read-only trước.
3. Sao lưu/snapshot và hiểu hạn chế bản sao/remote store.
4. Thực hiện theo runbook phiên bản cụ thể dưới kiểm soát vận hành.
5. Kiểm tra dữ liệu còn/đã xóa trong cả Prometheus local lẫn remote systems.

**Không xóa thư mục block hoặc `tombstones` bằng file manager** để “giải phóng dung lượng”; đó là hành động không được TSDB bảo đảm an toàn.

## 9. Compaction khác checkpoint WAL và retention cleanup

Ba công việc liên quan nhưng có mục tiêu khác nhau:

| Công việc | Khi nào/đầu vào | Mục đích | Không đảm bảo điều gì? |
| --- | --- | --- | --- |
| Head compaction | Dữ liệu Head đến tuổi đóng block | Ghi block bất biến ban đầu | Không tự biến server thành HA |
| WAL checkpoint/truncation | WAL dữ liệu đã an toàn theo Head/block lifecycle | Giảm phần WAL cần replay, giữ tính phục hồi | Không phải backup lịch sử toàn bộ |
| Block compaction | Nhiều block đủ điều kiện | Sắp xếp lại dữ liệu thành block dài hơn | Không tự downsample hoặc thay retention |
| Retention cleanup | Block hết thời hạn/vượt size policy | Dọn các block cũ | Không phải quota cứng tức thì cho toàn đĩa |
| Tombstone cleanup | Dữ liệu đã được đánh dấu xóa | Làm biến mất vật lý khi được rewrite/dọn | Không bảo đảm trả dung lượng ngay lập tức |

### 9.1. Ví dụ hoạt động độc lập

Giả sử Prometheus vừa hoàn tất block 2 giờ:
- Head compaction tạo block mới.
- WAL có thể bắt đầu có segment/checkpoint mới và truncate những phần an toàn.
- Background compactor có thể **chưa** gộp block mới vì chưa có nhóm đủ điều kiện.
- Retention có thể **chưa** xóa block cũ vì chưa đến hạn.

Không nên nhìn một chỉ số, như số block hoặc dung lượng WAL, rồi kết luận tất cả công việc đã hoàn tất.

### 9.2. Vì sao disk usage tăng rồi giảm theo chu kỳ?

Có thể thấy chu kỳ:
1. WAL và Head chunks tăng khi tiếp nhận samples.
2. Head compaction ghi block, disk tạm tăng.
3. WAL checkpoint/truncation và quản lý Head giải phóng một phần.
4. Sau đó block compaction tạo output mới trong khi source còn tồn tại.
5. Retention cleanup xóa những block đã đủ điều kiện.

Đường disk usage **không bắt buộc giảm đều theo từng phút**. Cần phân biệt tăng có tính chu kỳ hợp lý với tăng liên tục do cardinality, scrape volume, tombstone backlog hoặc compaction failures.

## 10. Retention time/size và quan hệ với compaction

Retention không phải chính compaction. Tuy vậy, cách lưu giữ dữ liệu ảnh hưởng đến **mức trần độ dài block**, thời điểm xóa block và khoảng trống ổ đĩa cần cho compaction.

### 10.1. Retention time: giữ theo tuổi

Ví dụ cấu hình **Prometheus hiện hành** trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

storage:
  tsdb:
    retention:
      time: 15d
```

Đây là một **cấu hình rút gọn có thể được gộp** vào cấu hình scrape/alerting hiện có; không thay toàn bộ file production bằng đoạn này. Khi sử dụng `storage.tsdb.retention.time` của phiên bản hỗ trợ, Prometheus dọn những blocks đã **hoàn toàn** nằm ngoài khoảng retention theo cơ chế cleanup.

**Không cam kết sample đến tuổi đúng 15 ngày sẽ biến mất ngay từng giây.** Dữ liệu nằm trong block, TSDB xóa block cả khối khi đủ điều kiện. Tài liệu storage lưu ý cleanup ở nền có thể mất tới khoảng hai giờ theo chu kỳ; tài liệu cấu hình phiên bản mới còn mô tả lần reload block theo phút sau thay đổi retention. Đây là hành vi phụ thuộc version/điều kiện, không phải cam kết SLA xóa từng sample chính xác tại một thời điểm.

### 10.2. Retention size: giới hạn mức lưu của các blocks

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 40GB
```

Theo schema hiện hành, `size` nhận đơn vị như `B`, `KB`, `MB`, `GB`, `TB`; các đơn vị này được Prometheus cấu hình theo **lũy thừa 2** (ví dụ 1KB=1024 B, dù ký hiệu đơn vị không ghi `KiB`). Hãy ghi rõ số bytes tính toán khi làm capacity planning.

Khi **cùng cấu hình time và size**, điều kiện nào đến trước có thể quyết định block nào cần được dọn. Nghĩa là đặt 15 ngày **không đảm bảo** giữ đủ 15 ngày nếu size quota đã buộc xóa các blocks cũ hơn.

Quan trọng hơn, `retention.size` **không phải hard disk quota bảo vệ toàn bộ data directory trong mọi thời điểm**:

- Blocks tạm trong compaction có thể khiến kích thước sử dụng vượt ngưỡng.
- WAL, checkpoint và `chunks_head` vẫn cần không gian đĩa.
- Chỉ những **persistent blocks** đủ điều kiện được xóa để đáp ứng size retention.
- File system overhead, logs, snapshot, OS, các pod khác cũng dùng dung lượng.

Đừng đặt retention size đúng bằng dung lượng volume rồi tin compactor sẽ tự xử lý khi disk sắp đầy.

### 10.3. Tài liệu cũ và cờ CLI đã bị deprecated

Một số hệ vẫn khởi chạy bằng:

```text
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=40GB
```

Nhưng tài liệu **CLI Prometheus latest hiện hành** đã gắn **[DEPRECATED]** cho hai flags này và hướng dẫn dùng `storage.tsdb.retention.time`/`storage.tsdb.retention.size` trong cấu hình YAML.

Điều cần làm:
1. Xem `prometheus --version`.
2. Đọc đúng tài liệu/schema **của phiên bản đang chạy**.
3. Nếu phiên bản hỗ trợ `storage.tsdb.retention`, ưu tiên phương thức hiện hành, test cấu hình.
4. Nếu triển khai qua **Prometheus Operator**, dùng fields của Prometheus CRD phù hợp; không chỉnh trực tiếp file/args do Operator quản lý và để bị reconcile.
5. Không đồng thời đặt YAML và CLI với giá trị trái ngược mà không hiểu **ưu tiên cấu hình**.
6. Nếu version cũ chưa hỗ trợ field YAML, đừng sao chép snippet mới làm server không khởi động.

**Đối với `--storage.tsdb.path`:** đây vẫn là startup flag quan trọng để chọn thư mục dữ liệu trong server mode. Nó **không** tương đương retention policy.

### 10.4. Tại sao không bật compaction “nhiều hơn” để giữ lâu hơn?

Compaction chỉ sắp xếp dữ liệu còn hợp lệ. Muốn giữ dữ liệu lâu hơn, cần:
- Tăng retention time/size với sizing thực tế.
- Có đủ disk và tài nguyên query.
- Hoặc thiết kế **long-term storage** như Thanos/Mimir theo nhu cầu.

**Không** thay retention bằng cách tự chỉnh duration blocks cho thật dài. Block quá lớn có thể làm xóa theo thời gian mất độ mịn và tạm ngốn disk nhiều khi compaction, đặc biệt với backfill.

### 10.5. Thay đổi retention có thể xóa dữ liệu thật

Giảm `retention.time` hoặc `retention.size` có thể khiến những block cũ bị xóa ở vòng cleanup tiếp theo. Đó là **thay đổi chính sách bảo toàn dữ liệu**, không phải chỉ tối ưu hiệu năng.

Trước khi giảm retention:
- Xác nhận yêu cầu SLO, pháp lý, lưu trữ và backup.
- Xem block age, kích thước và lượng dữ liệu sẽ mất.
- Kiểm tra remote storage có giữ dữ liệu độc lập hay không.
- Lập phương án rollback lưu ý **không thể khôi phục block đã xóa chỉ bằng việc tăng retention lại**.
- Triển khai theo change management.

## 11. Dự toán dung lượng: tại sao phải chừa headroom?

Tài liệu Prometheus nêu tỷ lệ **khoảng 1–2 bytes/sample** như một ước lượng trung bình cho các block dữ liệu local; công thức đơn giản:

\[
\text{block bytes} \approx
\text{retention seconds}
\times \text{ingested samples/second}
\times \text{bytes/sample}
\]

Đây là công thức **ước lượng**, không gồm toàn bộ WAL, Head chunks, index overhead theo workload, compaction temporary files, snapshot, filesystem overhead hoặc các công cụ khác.

### 11.1. Ví dụ 1: tính samples/second

Giả sử có **50.000 active series**, mỗi series một float sample mỗi **15 giây**:

\[
R = \frac{50\,000}{15}
  \approx 3\,333{,}33\ \text{samples/s}
\]

Với retention 30 ngày:

\[
T = 30 \times 24 \times 3600 = 2\,592\,000\ \text{s}
\]

Giả sử mức trung bình đo được là **1,5 bytes/sample** (chỉ để minh họa):

\[
D = 3\,333{,}33 \times 2\,592\,000 \times 1{,}5
  \approx 12\,960\,000\,000\ \text{bytes}
\]

Tức khoảng **12,96 GB thập phân** hoặc **12,07 GiB** dung lượng mẫu đã nén theo mô hình đơn giản.

**Không** cấp một volume đúng 12,07 GiB. Chưa có ngân sách WAL/Head, compaction source+output, index, các series churn hoặc spike ingestion.

### 11.2. Ví dụ 2: tăng cardinality gấp ba

Nếu sau một thay đổi instrumentation, mỗi request path được gắn user ID khiến số active series từ 50.000 lên 150.000, giữ nguyên scrape interval:

\[
R' = \frac{150\,000}{15} = 10\,000\ \text{samples/s}
\]

Ở cùng retention và giả định bytes/sample, block estimate:

\[
D' \approx 38{,}88\ \text{GB}
\]

Dữ liệu block ước tính tăng gấp ba, nhưng **tài nguyên không nhất thiết chỉ tăng gấp ba**. Churn series khiến index, Head, WAL, memory, GC và các công việc compaction có thể tốn hơn đáng kể.

**Ưu tiên giảm cardinality không cần thiết** hơn là chỉ tăng disk/retention size. Đó là biện pháp bền vững khi một nhãn động làm bùng nổ series.

### 11.3. Ví dụ 3: dự phòng cho compaction

Giả sử volume cấp cho Prometheus có **100 GiB**. Tài liệu Prometheus hiện hành khuyến nghị khi dùng size retention nên đặt ngưỡng ở mức **tối đa khoảng 80–85% disk được cấp**, để chừa **15–20%** tạm cho các cuộc compaction.

```text
Allocated volume:    100 GiB
Target block budget:  <= 80-85 GiB
Nominal free buffer:  >= 15-20 GiB
Additional risks:       WAL/Head peak, compaction temp, snapshots, OS logs
```

**80–85% là hướng dẫn, không phải bảo đảm an toàn tuyệt đối.** Nếu WAL/Head peaks đã dùng 18 GiB, một compaction cần 12 GiB tạm, cộng logs 2 GiB, buffer 15 GiB là không đủ. Phải đo thực tế trong giờ traffic cao và chọn budget thấp hơn/volume lớn hơn.

### 11.4. Phân biệt budget blocks và budget filesystem

| Hạng mục | Có thể tăng vào lúc nào? | Có thể bị giới hạn bằng retention.size ngay? |
| --- | --- | --- |
| Completed blocks | Ingest/Head compaction, block compaction | Chỉ whole-block cleanup theo policy |
| WAL + checkpoint | Append, checkpoint/replay | Không thể xóa tùy tiện để ép hard quota |
| `chunks_head` | Chunk closure/mmap Head | Không thể coi như một block cũ tùy ý xóa |
| Compaction output in progress | Đang ghi block mới | Tồn tại cùng source blocks |
| Snapshots/backups | Backup chạy trong data volume | Không mặc định do TSDB retention quản lý |
| OS/container logs | Workload ngoài TSDB | Không thuộc retention local TSDB |
| FS metadata/inodes | Nhiều files/chunks/index | Cần tính theo filesystem thực |

### 11.5. Không lấy disk usage giảm đều làm SLO

Dung lượng TSDB có thể tăng/giảm theo chu kỳ Head compaction, block merge và retention. Đặt alert “disk không được tăng 1% trong 1 giờ” sẽ gây nhiễu. Giám sát hợp lý hơn:
- Disk free/available và xu hướng dự báo cạn.
- Mức sử dụng `wal`, `chunks_head` và block files theo thời gian.
- Compaction failures/latency.
- Scrape ingestion rate, active series và churn.
- Dữ liệu còn query được trên khoảng retention kỳ vọng.

## 12. Self-metrics cần theo dõi cho compaction

Prometheus thường scrape chính mình qua `/metrics`. Các tên sau được tham chiếu từ mã/monitoring mixins của Prometheus hiện hành; **xác nhận tên, nhãn và HELP/TYPE trên phiên bản đang chạy** trước khi đưa vào recording/alerting rules.

### 12.1. Nhóm compaction core

| Metric | Dạng | Cách hiểu |
| --- | --- | --- |
| `prometheus_tsdb_compactions_total` | Counter | Số lần compaction đã được thực thi |
| `prometheus_tsdb_compactions_triggered_total` | Counter | Số lần compaction được kích hoạt/scheduled theo logic TSDB |
| `prometheus_tsdb_compactions_failed_total` | Counter | Số lần compaction thất bại |
| `prometheus_tsdb_compaction_duration_seconds` | Histogram | Phân phối duration của các cuộc compaction |
| `prometheus_tsdb_compaction_populating_block` | Gauge | Bằng 1 khi đang có block được ghi bởi compactor |
| `prometheus_tsdb_vertical_compactions_total` | Counter | Số compactions xử lý overlapping blocks |
| `prometheus_tsdb_reloads_failures_total` | Counter | Số lần reload blocks từ disk bị lỗi |
| `prometheus_tsdb_blocks_loaded` | Gauge | Số completed blocks đang được load |

Một số metrics có thể có labels `job`, `instance`, `partition` hoặc khác tùy môi trường; không gộp Prometheus HA replicas thành một chuỗi khi mục tiêu là chẩn đoán từng server.

### 12.2. Compaction count trong thời gian gần đây

```promql
increase(prometheus_tsdb_compactions_total[6h])

increase(prometheus_tsdb_compactions_triggered_total[6h])
```

Counter tăng có nghĩa một sự kiện tương ứng đã xảy ra trong cửa sổ. **Một khoảng tăng bằng 0 không tự chứng minh compactor treo**: có thể đơn giản là chưa đủ block hoặc chưa có việc cần chạy. Để chẩn đoán cần xem `blocks_loaded`, thời gian hoạt động, ingestion, logs và retention.

### 12.3. Cảnh báo compaction failures

```promql
increase(prometheus_tsdb_compactions_failed_total[3h]) > 0
```

Câu query này phù hợp để phát hiện **ít nhất một failure** trong ba giờ gần đây. Theo các Prometheus mixins chính thức, đây cũng là hướng tiếp cận của cảnh báo **PrometheusTSDBCompactionsFailing**; ngưỡng, cửa sổ và `for` có thể được điều chỉnh theo yêu cầu vận hành.

**Không hứa metric luôn tồn tại trong mọi Prometheus-compatible backend.** Đọc exporter/Prometheus `/metrics` trước. Một failure đơn lẻ rồi tự hồi phục cũng cần phân biệt với chuỗi failures liên tục dẫn tới disk pressure.

### 12.4. Thời gian compaction trung bình

Từ histogram:

```promql
rate(prometheus_tsdb_compaction_duration_seconds_sum[6h])
/
rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
```

Kết quả có đơn vị **seconds mỗi compaction** (trung bình theo events trong cửa sổ), không phải latency của một HTTP request hoặc số seconds compaction đang chạy. Khi `_count` không tăng trong cửa sổ, phép chia có thể rỗng/NaN; đó là tình huống **không có compaction để tính trung bình**, không phải duration=0.

Có thể xem histogram buckets theo percentile khi đủ số mẫu:

```promql
histogram_quantile(
  0.95,
  sum by (le,job,instance) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[24h])
  )
)
```

**P95 khi số compactions rất ít không ổn định.** Trước khi đưa vào alert production, đo tần suất compaction thực và chọn cửa sổ phù hợp; không lấy percentile trên một hoặc hai events làm chỉ tiêu quyết định.

### 12.5. Xem trạng thái ghi block

```promql
prometheus_tsdb_compaction_populating_block
```

Nếu metric là 1, compactor đang viết một block vào thời điểm scrape. Nếu bằng 0, chỉ biết không thấy pha đó tại timestamp scrape — **không** chứng minh compaction subsystem hoàn toàn idle hoặc không có việc phải chạy.

Không lấy việc `populating_block=1` một vài phút làm bằng chứng hang. Đối chiếu thời gian ghi block, disk write throughput, size sources và logs.

### 12.6. Dấu hiệu reload lỗi và số block

```promql
prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_reloads_failures_total[1h])
```

- `blocks_loaded` tăng kéo dài bất thường có thể đến từ ingest, compaction backlog, retention policy hoặc các blocks backfilled; một số lượng cố định như “hơn 100 là lỗi” không áp dụng mọi hệ.
- `reloads_failures_total` tăng cần kiểm tra disk/permissions/block metadata và logs. Nếu hệ không thể reload blocks, queries lịch sử có nguy cơ thiếu dữ liệu.

### 12.7. Ghép với ingestion và Head metrics

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

process_resident_memory_bytes
```

`prometheus_tsdb_head_series` cho biết số series được theo dõi trong Head; nó không tương đương tổng số series trên toàn retention. `head_samples_appended_total` giúp xem ingestion throughput trong Head; trong một số phiên bản có labels tách loại samples, cần xử lý labels đúng.

**Số series trong Head tăng** và **compaction duration tăng** có thể có liên hệ với cardinality/churn, nhưng không tự chứng minh compaction là nguyên nhân duy nhất của memory pressure. Phải phân tích các labels, scrape targets và app changes.

### 12.8. PromQL dashboard mẫu

Tạo một dashboard tự giám sát Prometheus tối thiểu:

| Panel | Query | Kiểu |
| --- | --- | --- |
| Compactions 6h | `increase(prometheus_tsdb_compactions_total[6h])` | Stat/Instant |
| Failures 3h | `increase(prometheus_tsdb_compactions_failed_total[3h])` | Stat/Instant hoặc Range |
| Loaded blocks | `prometheus_tsdb_blocks_loaded` | Time series/Range |
| Compaction duration p95 | `histogram_quantile(0.95,sum by(le)(rate(prometheus_tsdb_compaction_duration_seconds_bucket[24h])))` | Time series/Range, có chú thích ít mẫu |
| Head series | `prometheus_tsdb_head_series` | Time series/Range |
| Samples appended/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Time series/Range |
| Memory RSS | `process_resident_memory_bytes` | Time series/Range, bytes |
| Disk available | `node_filesystem_avail_bytes` | Time series/Range, chọn đúng mount/volume |

Không gộp các server/replicas nếu muốn tìm **node nào compaction fail**. Giữ `instance`/`pod`/`cluster` từ đúng nguồn và đọc lại nhãn sau aggregation.

## 13. Xem blocks qua API và promtool — ưu tiên kiểm tra chỉ đọc

Không cần can thiệp vào các file trong thư mục `data` để biết TSDB đã compact hay chưa. Ưu tiên HTTP API, self-metrics, logs và công cụ TSDB **trên bản sao/snapshot**.

### 13.1. Kiểm tra Prometheus version và build info

```bash
prometheus --version
promtool --version

curl -s 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

Các lệnh trên là ví dụ cho môi trường đã cài binary/client và có quyền query server. Thay URL bằng endpoint thực, tuân thủ TLS/auth của hệ thống.

**Tại sao phải xem version?** API block metadata, flag retention, encoding chunks và tên self-metrics thay đổi theo bản phát hành. Ví dụ endpoint đọc block `/api/v1/status/tsdb/blocks` được tài liệu API hiện hành ghi là **mới từ v3.6.0 và experimental**.

### 13.2. API liệt kê blocks đang được nạp

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Phản hồi thành công (rút gọn minh họa):

```json
{
  "status": "success",
  "data": {
    "blocks": [
      {
        "ulid": "01JZ8JKZY6XSK3PTDP9ZKRWT60",
        "minTime": 1750860620060,
        "maxTime": 1750867200000,
        "stats": {
          "numSamples": 13701,
          "numSeries": 716,
          "numChunks": 716
        },
        "compaction": {
          "level": 1,
          "sources": [
            "01JZ8JKZY6XSK3PTDP9ZKRWT60"
          ]
        },
        "version": 1
      }
    ]
  }
}
```

Cấu trúc trên được minh họa theo **tài liệu Prometheus HTTP API**, không phải kết quả thực của môi trường người học.

Quan sát:
- `ulid` và `compaction.sources` để hiểu block lineage.
- `minTime` và `maxTime` ở **milliseconds**, không phải seconds.
- Khoảng `maxTime-minTime` giúp so duration block.
- `compaction.level` và `stats` để thấy những block đã được gộp.
- Nhiều block có thời gian gần nhau là bình thường; **overlap** cần xem xét theo out-of-order/backfill và loại block cụ thể.

**Giới hạn:** Endpoint ở mức **experimental**; có thể trả HTTP 404 trên bản Prometheus cũ hoặc implementation khác. Không coi 404 là database hỏng. Không thiết kế hệ giám sát quan trọng phụ thuộc chặt vào JSON schema chưa ổn định.

### 13.3. TSDB stats cho Head và cardinality

```bash
curl -G 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

Endpoint trả `headStats` và thống kê về metric names/label pairs có số lượng series lớn. Cần phân biệt:
- `headStats.numSeries` mô tả **Head** tại thời điểm snapshot, không phải toàn bộ retention.
- `seriesCountByMetricName` cho biết metric nào đang chiếm nhiều series.
- `labelValueCountByLabelName` giúp tìm nhãn có nhiều giá trị.
- `seriesCountByLabelValuePair` giúp tìm label value phổ biến.

Nếu compaction chậm đồng thời Head series tăng mạnh, các số liệu này giúp điều tra **cardinality/churn**, nhưng phải so với baseline lịch sử trước khi quy trách nhiệm.

### 13.4. Promtool TSDB list trên bản sao

Theo CLI `promtool` hiện hành:

```bash
promtool tsdb list -r ./tsdb-snapshot
```

Lệnh liệt kê block metadata, với `-r` hiển thị số dễ đọc. `./tsdb-snapshot` là một **đường dẫn minh họa tới dữ liệu snapshot/copy được phép đọc**, không phải thư mục worker đã tạo hay có sẵn.

Không nên trỏ một workflow phân tích nặng vào data directory đang live nếu chưa đánh giá khóa file, consistency và khả năng công cụ truy cập đồng thời. **Dùng snapshot hoặc bản sao nhất quán** khi phù hợp.

### 13.5. Promtool TSDB analyze để tìm cardinality/churn

```bash
promtool tsdb analyze ./tsdb-snapshot
```

Với bản promtool phù hợp, lệnh phân tích block (thường mặc định block mới nhất trong đường dẫn) và có thể báo các nhóm label/value pairs tạo nhiều series, churn hoặc compaction efficiency. Đây là cách bổ sung khi metrics tự giám sát cho thấy áp lực storage.

Nên kiểm tra `promtool tsdb analyze --help` vì các flags và output thay đổi theo phiên bản. Không copy một kết luận “top 10 label pairs” từ block cũ rồi mặc định nó phản ánh toàn hệ thống hiện tại.

### 13.6. Nếu có thắc mắc về WAL replay

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/walreplay'
```

Endpoint có thể cho biết trạng thái/progress replay của WAL. Nó đặc biệt hữu ích khi Prometheus chưa ready sau restart và chưa có data đủ để query; không nên gán chậm khởi động hoàn toàn cho compaction nếu phần lớn thời gian đang replay WAL.

### 13.7. Tránh ngộ nhận metadata là một trace từng sample

`minTime`/`maxTime`, `numSamples` và `compaction.level` không cho bạn biết chính xác **mọi giá trị** của một series trong block. Muốn xác nhận metric có được giữ nguyên qua compaction, chạy PromQL read-only trên **same labelset, same timestamp, same range**, hoặc dùng công cụ dump trên copy khi được phép.

## 14. Lab quan sát compaction an toàn, không thay đổi TSDB

### 14.1. Mục tiêu

Trong một môi trường **Prometheus staging đã có lịch sử block**:
1. Xem số blocks hiện tại.
2. So các block theo time ranges và compaction levels.
3. Quan sát self-metrics compaction và loaded blocks.
4. So dữ liệu query trước/sau một vòng compaction tự nhiên.
5. Tính headroom đĩa đủ an toàn.

**Lab không yêu cầu chờ một chu kỳ 2 giờ bắt buộc.** Nếu staging đã có dữ liệu nhiều ngày, có thể khảo sát blocks có sẵn và các counter lịch sử. Không được kích hoạt thao tác destructive hoặc ép nén trên production chỉ để làm bài.

### 14.2. Điều kiện trước lab

- Có quyền đọc Prometheus API và dashboard TSDB tự giám sát.
- Biết Prometheus version, `storage.tsdb.path` và chính sách retention.
- Có một snapshot/bản sao an toàn nếu dùng `promtool tsdb list/analyze`.
- Có quyền đọc disk capacity metrics của volume đúng.
- Không làm lab trên một TSDB đang báo lỗi I/O nghiêm trọng nếu thao tác có nguy cơ tăng tải.
- Ghi timestamp UTC của các quan sát để đối chiếu.

### 14.3. Bước 1 — Ghi baseline

Chạy lần lượt trong Prometheus expression browser:

```promql
prometheus_tsdb_blocks_loaded

prometheus_tsdb_head_series

prometheus_tsdb_compactions_total

prometheus_tsdb_compactions_failed_total

prometheus_tsdb_reloads_failures_total
```

Ghi labels `job`, `instance`, `cluster`/`pod` nếu có. Nếu Prometheus server chưa scrape chính nó, metric không xuất hiện; đó là **điều kiện lab chưa đủ**, không phải compactor lỗi.

### 14.4. Bước 2 — Đọc block metadata

Thử:

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Nếu server hỗ trợ endpoint, ghi lại một bảng:

| ULID | Duration | Level | Samples | Sources |
| --- | --- | --- | ---: | --- |
| Block A | ~2h | 1 | Ví dụ 24M | 1 |
| Block B | ~2h | 1 | Ví dụ 23M | 1 |
| Block C | Dài hơn | 2+ | Ví dụ 71M | Nhiều |

Bảng trên **hoàn toàn minh họa**. Duration được tính từ hai timestamp milliseconds, không phải `ULID`. Nếu API không có, dùng `promtool tsdb list` trên snapshot hợp lệ hoặc chỉ xem `blocks_loaded`/metrics.

### 14.5. Bước 3 — Kiểm tra có compaction gần đây không

```promql
increase(prometheus_tsdb_compactions_total[6h])

increase(prometheus_tsdb_compactions_failed_total[6h])

rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
```

**Đọc đúng kết quả:**
- Compactions count 0: có thể chưa đến lịch hoặc chưa đủ block.
- Failures count >0: xem logs và disk I/O; có thể recover sau.
- Duration histogram count tăng: đã có compaction duration observations trong khoảng, nhưng chưa tự nói có lỗi.

### 14.6. Bước 4 — Đối chứng query trước/sau

Chọn một metric/labelset ổn định trên staging:

```promql
up{job="prometheus"}

process_cpu_seconds_total{job="prometheus"}

count_over_time(up{job="prometheus"}[1h])
```

Ghi **evaluation timestamp và labels** cố định. Sau khi một block liên quan được compact tự nhiên (nếu lab có điều kiện), query lại tại **cùng timestamp** và đối chiếu sample values.

**Không** so query “now” trước và “now” sau compaction: hai lần “now” là hai thời điểm khác nhau. Và không suy “không thấy data trong Head” là mất data nếu đang query ngoài retention.

### 14.7. Bước 5 — Dự toán headroom

Ví dụ:
- Volume Prometheus: 100 GiB.
- `retention.size` dự định 80 GiB.
- WAL+Head peak trong ngày: 10 GiB.
- Các file khác/snapshot/log: 4 GiB.
- Source block set được compact: 6 GiB, output tạm 5 GiB.

Công thức sơ bộ:

```text
Potential extra during compaction: ~5 GiB output
Unmanaged by block retention:      ~10 GiB WAL+Head + 4 GiB others
Disk capacity headroom:            must cover all peaks and safety margin
```

Với budget block 80 GiB, cộng WAL+Head 10 GiB, others 4 GiB và extra output 5 GiB là **99 GiB**, chỉ còn 1 GiB, **quá rủi ro**. Hãy giảm block budget hoặc tăng volume sau khi đo thực tế.

Bài toán không nhằm tính quota chính xác cho mọi TSDB; nó dạy rằng **retention.size ≠ tổng disk hard limit**.

### 14.8. Bước 6 — Ghi PASS/NEEDS_REVIEW

| Kiểm tra | PASS khi |
| --- | --- |
| Block metadata | Xem được block ULID/range/level bằng nguồn hỗ trợ |
| Metrics | Self-metrics compaction/Head tồn tại và labels xác nhận được |
| Failures | Không có lỗi chưa được xử lý trong khoảng giám sát |
| Baseline | Có timestamp/selector cố định để đối chứng |
| Storage | Có headroom đo theo peak thực, không chỉ retention.size |
| Safety | Không chỉnh sửa block/WAL/tombstone live |
| Handover | Có ghi version, giới hạn API, định nghĩa metrics và tình trạng thực nghiệm |

Nếu môi trường chưa có Prometheus version hỗ trợ block API, mục đó có thể được đánh dấu **NOT_APPLICABLE** thay vì FAIL; nếu chưa có staging hoặc quyền giám sát, ghi **INSUFFICIENT_DATA** thay vì tự báo PASS.

## 15. Backfill, overlapping blocks và long-term integrations

### 15.1. Backfill là cách tạo block lịch sử, không phải nén hàng ngày

Prometheus hỗ trợ `promtool tsdb create-blocks-from openmetrics` cho tình huống import dữ liệu lịch sử theo định dạng OpenMetrics. Việc này có thể tạo **block mới** rồi được server compactor xử lý sau.

**Không sao chép block backfill vào thư mục data đang chạy mà không kiểm tra overlap.** Tài liệu storage cảnh báo backfill khoảng dữ liệu gần Head/WAL (ví dụ vài giờ mới nhất) có thể gây overlap; cần dùng quy trình import/offline chính thức và hiểu hậu quả retention.

### 15.2. Block quá dài không phải luôn tốt

Promtool có các tùy chọn tạo block dài hơn cho backfill một tập dữ liệu lớn. Nhưng việc này có các đánh đổi:

- Time-based retention phải giữ **cả block** nếu vẫn còn sample chưa hết hạn.
- Size-based retention phải xóa **cả block** dù chỉ vượt ngưỡng chút ít.
- Query/compaction trên block quá lớn có thể tốn tài nguyên.
- Long-term storage như Thanos/Mimir có thể có kỳ vọng riêng về block durations.

Tài liệu Prometheus không khuyến nghị tùy tiện dùng block durations lớn trong production. Với backfill, cần nghiệm thu trên staging và kiểm tra tương thích.

### 15.3. Prometheus local khác Thanos/Mimir compactor

| Hệ thống | Nhiệm vụ compactor | Điều không được giả định |
| --- | --- | --- |
| Prometheus local TSDB | Gộp/viết lại blocks trong một server lưu trữ local | Không tự tạo object storage LTS hoặc replica |
| Thanos compactor | Quản lý blocks ở object storage, có thể có downsampling/retention tùy thành phần | Không coi mọi Thanos compaction giống local TSDB |
| Mimir/Cortex compactor | Quản lý dữ liệu blocks trong kiến trúc phân tán/tenanted | Không lấy Prometheus local flags để cấu hình component phân tán |
| Agent mode | Chủ yếu WAL gửi remote, không phải server TSDB query local hoàn chỉnh | Không kỳ vọng đầy đủ local blocks/compaction như server mode |

Nếu Thanos sidecar thực hiện upload blocks, một số phiên bản Prometheus còn có cơ chế **delay compaction level đầu** liên quan xác nhận upload từ shipper metadata. Đây là tính năng tích hợp chuyên biệt; đừng bật bằng cách đoán flags chỉ vì cần nén nhanh hơn.

### 15.4. Out-of-order ingestion và overlapping compaction

Một server nhận samples có timestamp không tăng theo thứ tự (nếu policy/version cho phép) có thể sử dụng cấu trúc và block compaction chuyên biệt. Hậu quả:

- Có thể xuất hiện blocks có khoảng thời gian giao nhau.
- Compactor có thể cần vertical merge thay vì chỉ nối các khối liền kề.
- Chi phí query/merge và quy tắc duplicate sample phức tạp hơn.
- Backfill/remote systems có thể tạo tình huống khác người mới vận hành chưa dự tính.

Cần xem `prometheus_tsdb_vertical_compactions_total`, metrics/rejection logs và chính sách out-of-order thực, **không xóa một block overlapped** bằng tay.

### 15.5. Khi nào cần snapshot trước điều tra?

Snapshot được Prometheus khuyến nghị cho backup nhất quán. Một số endpoint admin snapshot chỉ hoạt động khi `--web.enable-admin-api`, có thể có tham số `skip_head`:

- **Không skip Head:** snapshot nhằm bao gồm cả dữ liệu gần đây theo cơ chế hỗ trợ.
- **Skip Head:** chỉ bảo toàn phần block đã hoàn tất; có thể bỏ dữ liệu gần thời điểm hiện tại.
- Snapshot có thể tạo thêm dung lượng trên cùng filesystem; phải có headroom và policy cleanup.
- Backup muốn đạt mục tiêu khôi phục phải được **copy ra vị trí an toàn** ngoài volume gốc.

Không bật admin API công khai hoặc gọi snapshot trên production nếu chưa có quyền/runbook/đủ không gian. Backup trực tiếp bằng file copy trong lúc TSDB đang ghi có rủi ro consistency, đặc biệt với Head/WAL; hãy dùng snapshot hoặc phương pháp backup được tài liệu chính thức khuyến nghị.

## 16. Khi compaction thất bại: dữ liệu có mất ngay không?

Không thể suy từ một failure rằng dữ liệu đang lưu lập tức biến mất. Thông thường source blocks vẫn là nguồn dữ liệu trong quá trình compaction thất bại, nhưng:
- Những lần compaction tiếp theo có thể tiếp tục fail.
- Disk usage có thể tăng vì block/WAL/temporary files không được dọn như kỳ vọng.
- Query latency và startup/reload có thể xấu đi.
- Nếu disk đầy hoặc filesystem lỗi, ingestion mới có nguy cơ thất bại và dữ liệu có thể mất.

Một failure đơn lẻ có thể tạm thời, nhưng **failure kéo dài cùng disk pressure** là dấu hiệu rủi ro vận hành cần xử lý theo runbook. Không hứa “compaction fail luôn an toàn tuyệt đối” hoặc “compaction fail chắc chắn làm hỏng block”.

## 17. Runbook xử lý sự cố TSDB compaction

### 17.1. Mục tiêu runbook

Khi nhận alert về disk pressure hoặc compaction failures, cần trả lời theo thứ tự:
1. **Prometheus còn phục vụ query và ingest không?**
2. **Dữ liệu đã mất hay chỉ block layout chưa được tối ưu?**
3. **Disk còn đủ để hoàn tất compaction tiếp theo không?**
4. **Sự cố đến từ TSDB, filesystem, cardinality, cấu hình retention hay workload khác?**
5. **Cần hành động khẩn cấp nào an toàn trước khi thay đổi dữ liệu?**

Không khởi đầu bằng hành động xóa block/WAL vì đó là biện pháp có nguy cơ làm mất dữ liệu.

### 17.2. Bảng triệu chứng

| Dấu hiệu | Những khả năng cần phân biệt | Bước đầu nên kiểm tra |
| --- | --- | --- |
| `compactions_failed_total` tăng | Disk I/O error, permission, corruption, low space, bug | Logs đúng thời điểm, free space, version |
| `compactions_total` không tăng nhiều giờ | Không có blocks đủ điều kiện hoặc compactor không chạy | Loaded blocks/time ranges, ingestion, logs |
| `blocks_loaded` tăng liên tục | High ingestion/backfill, slow compaction, retention chưa cleanup | Block API metadata, compaction duration |
| Disk tăng mạnh trong vài phút | Source+output cùng tồn tại, WAL/Head peak, snapshots | Disk usage theo thư mục, compaction phase |
| Disk vẫn đầy dù đã giảm `retention.size` | WAL/Head không thuộc block deletion, cleanup theo block, temp files | WAL/chunks_head sizes, block age, headroom |
| Query lịch sử chậm hơn | Nhiều blocks, high cardinality, disk I/O contention | Query stats, loaded blocks, compaction metrics |
| Query mất dữ liệu mới nhất | Scrape/ingest/Head/WAL vấn đề, không nhất thiết compaction | `up`, Head append rate, readiness, logs |
| Restart mất thời gian | WAL replay, Head series/cardinality lớn, disk chậm | `/api/v1/status/walreplay`, startup logs |
| Block overlap được phát hiện | Out-of-order, backfill, compactor xử lý vertical merge | Metadata source/time, out-of-order config |
| `tombstones` đã có nhưng disk chưa giảm | Logical delete chưa rewrite/cleanup | Compaction schedule, block age, API |
| Retention xóa sớm hơn mong đợi | Size policy thắng time policy | Cấu hình time+size, disk/cardinality trend |
| Retention giữ block cũ hơn ngưỡng | Whole-block expiration và cleanup trễ | `minTime`/`maxTime`, thời điểm cleanup |
| NFS-mounted volume xuất hiện lỗi | Filesystem không được local TSDB hỗ trợ đầy đủ | Filesystem type, vendor/support, migrate plan |
| Sau đổi chunk encoding không thể downgrade | Version/storage compatibility mới | Kiểm tra encoding feature và kế hoạch rollback |

### 17.3. Bước 1 — Phân loại tác động

Kiểm tra:
- Prometheus `/-/ready` và `/metrics` theo quyền cho phép.
- `up{job="prometheus"}` nếu self-scrape đang cấu hình.
- Scrape target failures/`up` của workload quan trọng.
- Một PromQL query “now” và một query historical trong retention.
- Disk availability, errors, pod restarts/container OOM.

**Không** suy “Prometheus DOWN” chỉ từ một alert compaction failure. Nhưng nếu disk gần 100% hoặc Prometheus mất readiness, cần ưu tiên giảm rủi ro ingest/data loss.

### 17.4. Bước 2 — Kiểm tra phiên bản và chính sách retention

Đọc:
- Version và release notes liên quan.
- `storage.tsdb.path` (đúng volume/persistent disk).
- `storage.tsdb.retention.time`/`size` trong YAML phiên bản hỗ trợ hoặc CLI legacy tương ứng.
- Mô hình lưu trữ: local server mode, container volume, Operator, Thanos sidecar, remote storage.
- Có snapshot/backup gần nhất không, và recovery objective là gì.

Nếu retention vừa được giảm, disk cleanup có thể sắp xóa block cũ; cần xác nhận đó là hành vi được phê duyệt.

### 17.5. Bước 3 — Đọc self-metrics và block metadata

```promql
prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_compactions_failed_total[3h])

increase(prometheus_tsdb_reloads_failures_total[3h])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_head_series
```

Sau đó đọc API `/api/v1/status/tsdb/blocks` nếu có. Xem:
- Các blocks level 1 quá nhiều không?
- Có các blocks rất cũ chưa xóa không?
- Metadata có những khoảng overlap giải thích được không?
- `numSeries`/`numSamples` trên block có tăng theo đợt deploy không?
- Có failures cùng lúc với I/O errors hoặc disk full không?

### 17.6. Bước 4 — So nguồn ingest/cardinality

Vì compaction chi phí tỷ lệ với dữ liệu và cấu trúc index/chunks, phải điều tra:
- Số active series thay đổi từ bao nhiêu lên bao nhiêu?
- Metrics nào có nhiều series nhất?
- Labels nào mới xuất hiện sau deployment?
- Có thêm targets/exporters hoặc thay scrape_interval không?
- Remote write/federation/backfill có tạo ingress khác thông thường không?

Dùng `/api/v1/status/tsdb` để tìm cardinality theo metric/label. Một label `user_id`/`session_id` hoặc raw path tăng đột ngột thường là vấn đề **instrumentation**, không thể sửa triệt để chỉ bằng tăng disk.

### 17.7. Bước 5 — Disk đầy: làm gì và không làm gì?

**Nên làm:**
- Kiểm tra filesystem, free space, inode usage và I/O errors.
- Tìm nguồn tiêu thụ disk là TSDB block, WAL, Head, snapshot hay logs.
- Đối chiếu disk headroom với output compaction còn cần.
- Xem khả năng mở rộng volume an toàn theo nền tảng và quy trình change management.
- Kiểm tra xem có snapshots/backups ngoài nhu cầu trên **cùng volume** cần dời theo chính sách không.
- Giảm nguồn sinh cardinality/ingestion bất thường ở phía ứng dụng nếu có thể triển khai an toàn.

**Không nên làm:**
- Xóa tay một block ULID, WAL segment hoặc `chunks_head` đang được sử dụng.
- Chạy nhiều công cụ phân tích/compaction nặng cùng lúc trên disk sắp đầy.
- Bật admin delete/clean tombstones công khai để “dọn tạm”.
- Đặt retention.size chính bằng tổng disk rồi hy vọng Prometheus tự dọn.
- Giả định thay retention sẽ xóa block ngay trong vài giây.

### 17.8. Bước 6 — Compaction fail do disk/permission/corruption

Khi logs cho thấy block write, fsync, rename, reload hoặc checksum error:
1. Xác định lỗi thuộc **đĩa/OS/filesystem/quyền** hay dữ liệu block.
2. Lưu lại thông tin/backup/snapshot phù hợp và ngừng các thay đổi phá dữ liệu.
3. Kiểm tra mount permissions, file ownership, disk space và lỗi I/O.
4. Ghi Prometheus version và block ULID bị ảnh hưởng.
5. Theo hướng dẫn vendor/official docs, cân nhắc phục hồi từ backup.
6. Chỉ với phê duyệt của người chịu trách nhiệm dữ liệu mới thực hiện các bước phá hủy/khôi phục có thể mất samples.

Tài liệu Prometheus có nhắc xóa file hỏng là biện pháp **cuối cùng nếu không có backup**, cùng cảnh báo mất dữ liệu tương ứng. Bài này không đưa lệnh xóa, để tránh việc người học vô ý phá TSDB thật.

### 17.9. Bước 7 — Không sử dụng “compaction không chạy” như điều kiện alert độc lập

Một khoảng dài không có compaction có thể là bình thường nếu server ít dữ liệu hoặc chưa đủ blocks. Alert kiểu:

```promql
increase(prometheus_tsdb_compactions_total[1h]) == 0
```

**không phải** một cảnh báo đáng tin áp dụng cho mọi Prometheus. Nó phụ thuộc cadence, runtime, retention và ingest. Ưu tiên failures, disk pressure, reload errors và backlog so với baseline thực tế.

### 17.10. Bước 8 — Ghi bằng chứng trước/sau thay đổi

Mẫu biên bản:

```text
Incident timestamp UTC:
Prometheus version / mode:
Data directory / volume:
Retention time / size:
Disk total / free / inode state:
Loaded block count:
Block time ranges and compaction levels:
Compactions in last 3h / failures:
Reload failures:
Head series / samples appended per second:
WAL+chunks_head estimated peak:
Recent deploy / new labels / changed scrape interval:
Baseline PromQL query and fixed timestamp:
Backup/snapshot/recovery status:
Action authorized:
Post-action evidence:
Owner and follow-up:
```

Có đủ bằng chứng giúp phân biệt lỗi do compaction với lỗi ingestion hoặc cấu hình retention, tránh thay sai hệ thống.

## 18. Tình huống thực hành có đáp án

### Bài 1 — 360 blocks trong 30 ngày

Giả sử chỉ có các blocks dài hai giờ trên 30 ngày retention. Có khoảng bao nhiêu blocks?

**Đáp án:** `30 × 24 / 2 = 360`. Compaction nhiều cấp có thể giảm số blocks. Đây chỉ là phép đếm lý tưởng, chưa tính Head, block lịch sử/backfill, retention và planner thực tế.

### Bài 2 — Compaction có phải lấy mẫu một trên mười không?

Có 10 triệu samples trong ba blocks nguồn. Sau gộp, số block từ 3 giảm thành 1. Người học nói “chỉ còn 1 triệu samples vì compaction nén 10:1”.

**Đáp án:** Sai. Compaction thông thường **không downsample** và không bỏ chín trên mười samples. Bytes/chunks/index và số block có thể giảm; tổng samples logic được giữ trừ những cases như tombstones hoặc dữ liệu cần xử lý đặc biệt.

### Bài 3 — 15 ngày retention sẽ có đúng block 36 giờ?

Một người tính 10% của 15 ngày là 36 giờ và nói compactor “sẽ luôn tạo block 36 giờ”.

**Đáp án:** 36 giờ là **mức trần theo tài liệu**, không phải lịch/duration block cố định. Planner dùng các khoảng phù hợp và có thể tạo blocks ngắn hơn. Phải xem metadata thực.

### Bài 4 — Disk tăng khi compaction dù block output nhỏ hơn

Ba source blocks tổng 20 GiB, output 15 GiB. Vì sao disk có thể cần khoảng 35 GiB trong khi cuối cùng chỉ cần 15 GiB?

**Đáp án:** Trong lúc viết output, source blocks vẫn còn để đảm bảo an toàn. Dung lượng tạm có thể bằng **source + output**, chưa kể WAL/Head/metadata. Chỉ sau khi output an toàn và dọn nguồn, disk mới có thể giảm.

### Bài 5 — Retention size bằng 100% volume

Prometheus có volume 100 GiB, quản trị viên đặt `storage.tsdb.retention.size=100GB` vì nghĩ giới hạn sẽ bảo vệ volume.

**Đáp án:** Không an toàn. Size policy không phải hard quota cho WAL/Head/compaction temp, và chỉ xóa completed blocks. Theo hướng dẫn official, cân nhắc tối đa 80–85% disk và tính Head/WAL/snapshot peaks thực tế; nhiều hệ cần budget thấp hơn.

### Bài 6 — Hai chính sách retention

`retention.time=30d` và `retention.size=20GB`. Metrics đã bị xóa sau 12 ngày khi disk bị đầy block quota.

**Đáp án:** Có thể đúng theo chính sách: **time hoặc size, điều kiện nào chạm trước** có thể khiến các blocks cũ bị xóa. Không cam kết đủ 30 ngày khi có size cap.

### Bài 7 — `prometheus_tsdb_compactions_total` không tăng sau một giờ

Người trực kết luận compactor hỏng.

**Đáp án:** Chưa đủ chứng cứ. Có thể chưa có block set đủ điều kiện, workload ít hoặc TSDB vừa khởi động. Kiểm tra `blocks_loaded`, metadata ranges, ingestion, logs, failure count và kỳ vọng theo phiên bản.

### Bài 8 — Failure counter tăng

`increase(prometheus_tsdb_compactions_failed_total[3h])=2`.

**Đáp án:** Có hai lần compaction failures được counter ghi nhận trong ba giờ (theo cách `increase` extrapolate), cần điều tra logs cùng timestamp, disk I/O/permissions/reload; không mặc nhiên có dữ liệu đã mất ngay.

### Bài 9 — `compaction_duration_seconds_count` bằng 0 trong một giờ

Một dashboard lấy duration average `rate(_sum)/rate(_count)` và thấy NaN.

**Đáp án:** Có thể không có compaction observations trong cửa sổ nên mẫu số bằng 0. Đó là “không đủ sự kiện để tính duration trung bình”, không phải duration thật là 0 hoặc compactor bắt buộc bị lỗi.

### Bài 10 — Một series xuất hiện trong ba blocks

Mỗi source block có `numSeries=1000` với cùng các labelsets. Output có thể có `numSeries=1000` thay vì 3000 không?

**Đáp án:** Có. Series identity trùng nhau qua thời gian có thể được merge. `numSeries` của block output không phải tổng đơn giản số series từng block nguồn.

### Bài 11 — Tombstones và dung lượng

Sau thao tác xóa series có phê duyệt, query không còn thấy samples nhưng disk usage ít thay đổi.

**Đáp án:** Hệ thống có thể áp dụng **logical delete/tombstone** trước, rồi được rewrite/clean khi compaction thích hợp. Không xóa file `tombstones` hoặc block thủ công.

### Bài 12 — WAL lớn hơn các blocks

Một file WAL tăng mạnh, trong khi những blocks đã compact chiếm ít dung lượng tương ứng.

**Đáp án:** WAL lưu dữ liệu append/chưa compact theo định dạng phục hồi và thường tốn bytes hơn blocks đã nén. Phải so tốc độ ingest, Head lifecycle, checkpoint, replay và WAL size peaks; không gọi ngay là hỏng nén.

### Bài 13 — Backup chỉ copy các thư mục ULID

Người học copy các completed blocks nhưng bỏ WAL/chunks_head, rồi nói backup bảo toàn toàn bộ samples tới thời điểm copy.

**Đáp án:** Không đúng. Dữ liệu Head gần hiện tại chưa được đóng thành blocks có thể không có trong bản sao. Dùng snapshot/backup được hỗ trợ và hiểu `skip_head`; phương án bỏ WAL/Head có thể chấp nhận mất phần dữ liệu chưa compact nhưng phải ghi rõ RPO.

### Bài 14 — API block trả 404

Prometheus 3.5 hoặc một backend tương thích trả 404 cho `/api/v1/status/tsdb/blocks`.

**Đáp án:** Endpoint block metadata được tài liệu Prometheus ghi **mới từ 3.6.0, experimental**. 404 có thể chỉ do phiên bản/backend không hỗ trợ; dùng `promtool tsdb list` trên snapshot hoặc self-metrics, không kết luận TSDB hỏng.

### Bài 15 — Block compaction level lớn hơn 1

Một block có `compaction.level=3`. Có phải nó giữ dữ liệu giảm độ phân giải ba lần?

**Đáp án:** Không. Level thể hiện lịch sử/độ sâu compaction; không phải hệ số downsampling hoặc cấp độ gzip. Kiểm tra `minTime/maxTime`, sources, chunk stats và dữ liệu query thực.

### Bài 16 — Query chậm khi compaction

Trong lúc `prometheus_tsdb_compaction_populating_block=1`, query latency tăng và disk write throughput cao.

**Đáp án:** Có thể có contention I/O/CPU/page cache khi compactor ghi block, nhưng còn nhiều tác nhân. So baseline trước/sau, workload khác, slow query logs và hiệu năng disk; không tự disable compaction trên production.

### Bài 17 — Backfill block trùng với Head

Một nhóm muốn import dữ liệu của giờ gần nhất vào TSDB đang ingest bằng promtool.

**Đáp án:** Rủi ro overlap với Head/WAL. Tài liệu Prometheus cảnh báo tránh backfill khoảng rất gần hiện tại (ví dụ ba giờ cuối) theo quy trình bình thường; phải dùng staging/offline, kế hoạch import và xác minh block ranges.

### Bài 18 — Cardinality bùng nổ sau rollout

Sau thêm label `user_id`, `prometheus_tsdb_head_series` tăng mạnh, disk compaction phải ghi nhiều, CPU cao.

**Đáp án:** Trước tiên xử lý nguồn cardinality/churn từ instrumentation. Thêm disk chỉ là biện pháp giảm áp lực tạm thời; không giải quyết lượng series mới tạo liên tục. Đối chiếu `/api/v1/status/tsdb` với deployment.

### Bài 19 — Đếm retention theo giây

Retention 15 ngày, một block có `minTime` 15 ngày 2 giờ trước, `maxTime` 14 ngày 22 giờ trước. Có xóa ngay vì minTime đã quá tuổi không?

**Đáp án:** Không. Block vẫn chứa dữ liệu còn trong retention, nên không được xóa cả block chỉ vì `minTime` quá tuổi. Cần điều kiện **toàn bộ block hết hạn** theo chính sách và cleanup schedule.

### Bài 20 — Thanos/Mimir có cần dùng đúng flag compactor local?

Một operator copy `--storage.tsdb.retention.time` từ Prometheus local sang Thanos compactor.

**Đáp án:** Không nên. Long-term systems có cấu trúc/flags/retention riêng; sử dụng tài liệu thành phần/version đang vận hành. Prometheus local block compaction không đồng nhất với downsampling, object-store compaction hoặc retention của Mimir/Thanos.

### Bài 21 — Nén tốt hơn có làm WAL crash-safe hơn?

Nếu bật chunk encoding mới, có thể tắt WAL vì block nén hiệu quả hơn không?

**Đáp án:** Không. Chunk encoding nhắm vào format lưu samples, còn WAL bảo vệ write path trước khi Head được đóng block. Tắt/xóa WAL tùy tiện không được thay thế bằng nén tốt hơn.

### Bài 22 — Khi nào chứng nhận compaction hoạt động tốt?

Một hệ có `compactions_failed_total=0` nhưng disk luôn 98% đầy, không có backup và tăng cardinality.

**Đáp án:** Không thể gọi healthy chỉ vì failure counter bằng 0. Cần xét disk headroom, ingest, block age/loaded count, query/backup integrity, retention, failure/reload counters và sự tăng trưởng series. Kết luận nên là **NEEDS_ACTION** do rủi ro disk/data loss.

## 19. Thiết kế alerting và dashboard cho TSDB compaction

### 19.1. Cảnh báo dựa trên sự kiện lỗi, không chỉ “compaction chậm”

Một rule tham khảo:

```yaml
groups:
  - name: prometheus-tsdb-health
    interval: 30s
    rules:
      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total[3h]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus TSDB compaction thất bại trên {{ $labels.instance }}'
          description: >-
            Có lỗi compaction trong 3 giờ gần đây.
            Kiểm tra disk availability, I/O errors,
            permissions, block reload và server logs.
          runbook_url: 'https://runbooks.example.org/prometheus/tsdb-compaction'
```

Đây là **rule minh họa**. Prometheus mixins thực tế có thể dùng khoảng `[3h]`/`for:4h` hoặc quy tắc phù hợp khác; mỗi đội cần chọn độ nhạy theo mục tiêu và tránh spam khi một failure tạm thời tự phục hồi. `$labels.instance` chỉ có nếu self-metric result thực sự giữ nhãn đó.

`increase` là phép ước tính/extrapolation trên Counter, có thể tạo số không nguyên. Annotation không nên khẳng định “đúng N file đã hỏng” nếu chỉ có failure counter.

### 19.2. Giám sát reload failures riêng

```yaml
- alert: PrometheusTSDBReloadFailures
  expr: |
    increase(prometheus_tsdb_reloads_failures_total[3h]) > 0
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: 'Prometheus TSDB block reload lỗi trên {{ $labels.instance }}'
    description: 'Kiểm tra block metadata, disk/permissions và server logs.'
```

Đây là **fragment của danh sách `rules:`**, không phải một YAML file hoàn chỉnh. Mất khả năng reload blocks có thể ảnh hưởng query trên dữ liệu lịch sử, nên không nên gộp sự kiện này vào một alert chung “compaction slow”.

### 19.3. Disk space alert phải nhìn đúng volume

Một ví dụ PromQL, với Node Exporter đang xuất metrics của đúng filesystem chứa Prometheus:

```promql
(
  node_filesystem_avail_bytes{
    instance="node-a:9100",
    mountpoint="/prometheus-data"
  }
  /
  node_filesystem_size_bytes{
    instance="node-a:9100",
    mountpoint="/prometheus-data"
  }
) < 0.15
```

Biểu thức báo tỷ lệ available dưới 15% trên **filesystem được chọn**. Không áp dụng nguyên văn label `instance="node-a:9100"` hay `mountpoint="/prometheus-data"` nếu volume thật được mount ở vị trí khác hoặc Prometheus chạy container với PVC.

**Dữ liệu cần đối chứng:** Filesystem size/available, WAL+Head peaks, nguồn disk ngoài TSDB và compaction temp. Alert 15% là **ngưỡng ví dụ**, không phải đảm bảo đã đủ dung lượng cho một compaction lớn.

### 19.4. Dashboard bốn góc nhìn

| Góc nhìn | Ví dụ metric/query | Câu hỏi |
| --- | --- | --- |
| Dòng dữ liệu | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Có đang ingest và tăng tải bất thường? |
| Trạng thái blocks | `prometheus_tsdb_blocks_loaded` | Số block có biến động theo baseline không? |
| Chất lượng compaction | `increase(prometheus_tsdb_compactions_failed_total[3h])`, duration histogram | Có lỗi hoặc thời gian xử lý tăng? |
| Dung lượng/sức khỏe host | `node_filesystem_avail_bytes`, `process_resident_memory_bytes` | Có đủ tài nguyên và disk headroom? |

Một số server không export đủ metrics theo phiên bản/chế độ. Không ép dashboard dùng fallback `or vector(0)` cho tất cả panels: **No data khác sample 0** và có thể là mất self-scrape.

### 19.5. Đánh giá tính hiệu lực của alert

Trước production:
- Chạy `promtool check rules` trên file hoàn chỉnh.
- Kiểm tra selector labels đúng Prometheus self-scrape, không áp dụng cho nhầm server.
- Test tình huống Counter tăng, Counter đứng yên, missing data, server restart.
- Kiểm tra `for` và thông báo có phản ánh đúng số phút/cửa sổ.
- Bảo vệ Alertmanager routing/inhibition và runbook URL.
- Giám sát compaction failures cùng disk pressure, không thay thế cái này bằng cái kia.

## 20. Checklist nghiệm thu vận hành compaction

- [ ] Biết local TSDB dùng **Head, WAL, chunks_head và completed blocks** với nhiệm vụ khác nhau.
- [ ] Phân biệt **chunk compression** với **block compaction**, không gọi compaction là downsampling.
- [ ] Hiểu samples gần hiện tại vẫn query được từ Head trước khi tạo block.
- [ ] Hiểu initial block khoảng hai giờ và việc đóng block không phải cron cố định.
- [ ] Biết block ULID có `chunks`, `index`, `meta.json`, `tombstones` nếu tương ứng.
- [ ] Biết `minTime/maxTime` của block tính milliseconds, interval có biên trên không bao gồm.
- [ ] Hiểu `numSeries` các source blocks không cộng trực tiếp để thành output `numSeries`.
- [ ] Đọc `compaction.level` và `sources` như metadata lineage, không coi level là tỷ lệ nén.
- [ ] Hiểu compactor gộp blocks theo **leveled compaction** và các điều kiện planner.
- [ ] Biết giới hạn khoảng block **10% retention time hoặc 31 ngày, lấy nhỏ hơn**, không ép block có đúng duration đó.
- [ ] Đã phân biệt compaction thông thường với overlap/out-of-order/backfill.
- [ ] Biết compaction ghi output khi source blocks còn tồn tại, nên disk tạm tăng.
- [ ] Không xóa tay thư mục ULID, `wal`, `chunks_head` hoặc tombstone files.
- [ ] Biết tombstone là logical delete, physical cleanup có thể đến sau.
- [ ] Biết checkpoint/truncation WAL khác block compaction và retention cleanup.
- [ ] Biết retention time xóa cả block khi đủ điều kiện, không xóa samples lẻ đúng giây.
- [ ] Biết time/size retention có thể cùng áp dụng và **điều kiện chạm trước** gây xóa blocks cũ.
- [ ] Hiểu retention size không phải hard cap cho WAL/Head/compaction/backup.
- [ ] Đã kiểm tra phiên bản Prometheus và cách cấu hình retention YAML/CLI phù hợp; không dùng flags deprecated theo thói quen.
- [ ] Có ngân sách disk cho blocks, WAL/Head peak, output compaction, snapshots, logs và filesystem.
- [ ] Đã so mức budget 80–85% guideline với peak thực tế; giảm quota nếu chưa đủ headroom.
- [ ] Có quan sát self-metrics compaction total/triggered/failed/duration và loaded blocks.
- [ ] Có giám sát Head series, samples appended/s, memory và disk để phát hiện cardinality.
- [ ] Không kết luận compactor lỗi chỉ vì một giờ không có sự kiện compaction.
- [ ] Không coi một failure counter tăng là bằng chứng dữ liệu đã mất ngay, nhưng có runbook.
- [ ] Đã biết `/api/v1/status/tsdb/blocks` là endpoint **experimental, từ v3.6**, không phụ thuộc cứng mọi phiên bản.
- [ ] Có thể đọc block metadata bằng `promtool tsdb list` trên snapshot/copy phù hợp.
- [ ] Biết dùng `promtool tsdb analyze` để tìm cardinality/churn trên block phù hợp.
- [ ] Ghi Prometheus version, time range, cluster/instance khi so self-metrics.
- [ ] Có ít nhất một PromQL baseline **cố định timestamp** để xác minh dữ liệu sau compaction.
- [ ] Có chiến lược backup nhất quán và hiểu Head/WAL có thể không nằm trong bản copy block thô.
- [ ] Không mặc định local compaction tạo HA, backup hoặc long-term storage.
- [ ] Không sao chép flags/retention/downsampling của Thanos/Mimir vào Prometheus local.
- [ ] Có giới hạn quyền admin API và kiểm soát các thao tác delete/snapshot.
- [ ] Có quy trình xử lý disk full, I/O errors, corruption và owner phê duyệt phục hồi.
- [ ] Đã thử bảng tình huống trên staging hoặc xác nhận những điểm không có dữ liệu là **INSUFFICIENT_DATA**.
- [ ] Có dashboard, alerts và runbook cho compaction failures, reload failures, disk headroom và ingest.
- [ ] Có ghi kết luận vận hành rõ: **PASS / NEEDS_ACTION / INSUFFICIENT_DATA**, không tự coi “không thấy lỗi” là PASS.

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB layout, Head/WAL, blocks 2h, compaction up to 10% retention/31d, WAL/Head disk overhead, size-retention budget và snapshot/corruption guidance.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.tsdb.retention.time`, `storage.tsdb.retention.size`, `stale_series_compaction_threshold` và `chunk_encoding.floats` ở các phiên bản có hỗ trợ.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, retention flags đã deprecated ở bản hiện hành, admin API và các tùy chọn server.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `/api/v1/status/tsdb/blocks`, `/api/v1/status/walreplay` và admin snapshot; nêu rõ endpoint block experimental từ v3.6.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, `tsdb analyze`, backfill OpenMetrics và các công cụ kiểm tra.
- [Prometheus — TSDB format specification](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): cấu trúc file TSDB, chunks, index, meta và tombstones; kiểm tra commit/version tương ứng.
- [Prometheus — TSDB compactor source](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go): các mức compaction, overlapping behavior và tên `prometheus_tsdb_compactions_total`/`duration_seconds`.
- [Prometheus — TSDB DB source](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): `prometheus_tsdb_compactions_failed_total`, `blocks_loaded`, `reloads_failures_total` và các metrics quản lý blocks.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): các tính năng thử nghiệm có thể ảnh hưởng Head/compaction như delayed compaction.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): khác biệt TSDB format và khả năng downgrade giữa các phiên bản.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): nguyên tắc thiết kế series và tránh cardinality không cần thiết.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label cardinality, đơn vị và cấu trúc metric.
- [Prometheus Operator — TSDB compaction runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheustsdbcompactionsfailing/): ví dụ kiểm tra compactions failing trong môi trường Operator.
- [Prometheus Operator — TSDB reload runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheustsdbreloadsfailing/): ý nghĩa reload failures và hướng xử lý.
- [Thanos — Compactor](https://thanos.io/tip/components/compact.md/): đối chiếu với compactor của hệ long-term storage, không nhầm với Prometheus local TSDB.
