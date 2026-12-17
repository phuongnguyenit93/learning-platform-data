# Kiểm kê nguồn, pipeline, báo cáo và phụ thuộc trước di chuyển

## 1. Mục tiêu của kiểm kê

Di chuyển dữ liệu không chỉ là chép bảng từ nơi cũ sang nơi mới. Một bảng có thể được cập nhật bởi nhiều tác vụ, phục vụ một mô hình dbt, một công việc Spark, một báo cáo và một lần xuất dữ liệu cho đối tác. Chuyển đủ các tệp nhưng bỏ sót một phụ thuộc vẫn có thể làm hệ thống ngừng phục vụ hoặc trả kết quả sai.

Trong phạm vi Data Engineering, kiểm kê trước di chuyển là quá trình tạo ra một danh mục có thể kiểm chứng về:

- Dữ liệu đang có, nơi phát sinh và cách dữ liệu thay đổi.
- Pipeline thu thập, biến đổi và phân phối dữ liệu theo lô hoặc thời gian thực.
- Báo cáo, chỉ số và ứng dụng sử dụng dữ liệu.
- Quan hệ phụ thuộc giữa dữ liệu, mã xử lý, lịch chạy, hạ tầng và người chịu trách nhiệm.
- Điều kiện cần giữ nguyên khi chuyển sang kho dữ liệu hoặc kiến trúc lakehouse mới.

Đầu ra không phải chỉ là danh sách tên bảng. Đó là **danh mục tài sản, đồ thị phụ thuộc, tập bằng chứng và danh sách khoảng trống**, đủ để lập thứ tự chuyển đổi và thiết kế kiểm thử.

Sau bài học, bạn có thể:

1. Xác định phạm vi kiểm kê và quy tắc nhận diện tài sản.
2. Thu thập thông tin cho nguồn, pipeline và đầu ra tiêu thụ.
3. Kết hợp dấu vết thiết kế với dấu vết chạy thực tế để dựng lineage.
4. Nhận diện phụ thuộc ẩn và đánh dấu phần chưa được xác minh.
5. Chuyển kết quả kiểm kê thành nhóm di chuyển, điều kiện sẵn sàng và tiêu chí nghiệm thu.

## 2. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Kiểm kê | Có những tài sản nào, thuộc về ai, trạng thái ra sao? | Bảng đơn hàng, pipeline nạp, dashboard doanh thu |
| Lineage | Dữ liệu đi từ đâu tới đâu, qua bước nào? | Bảng nguồn → vùng thô → mô hình doanh thu → dashboard |
| Phân tích phụ thuộc | Một tài sản cần những gì để hoạt động? | Pipeline cần lịch chạy, quyền đọc, secret, kết nối mạng |
| Đánh giá tương thích | Đích có giữ được hành vi cần thiết không? | Kiểu số, múi giờ, collation và quyền truy cập có tương đương không? |

Kiểm kê ghi nhận các đặc tính cần bảo toàn và các rủi ro đã phát hiện. Nó cung cấp đầu vào cho đánh giá tương thích, nhưng không thay thế kiểm thử trên đích.

Ví dụ, ghi rằng một cột là `decimal(18,2)` chưa đủ để khẳng định tổng tiền trên hệ thống mới đúng. Cần biết quy tắc làm tròn, ý nghĩa giá trị âm, tiền tệ và cách báo cáo lọc bản ghi.

## 3. Chốt ranh giới trước khi thu thập

### 3.1. Xác định phạm vi bằng nghiệp vụ và kỹ thuật

Một phạm vi hữu ích có thể là:

> Di chuyển luồng đơn hàng từ cơ sở dữ liệu giao dịch tới bảng doanh thu và dashboard điều hành, bao gồm dữ liệu lịch sử, CDC, điều phối, kiểm tra chất lượng và các tác vụ xuất dữ liệu liên quan. Hệ thống thanh toán nằm ngoài phạm vi chuyển đổi, nhưng giao diện dữ liệu thanh toán vẫn là phụ thuộc phải ghi nhận.

Cần nêu rõ:

- Miền nghiệp vụ, hệ thống nguồn, môi trường và vùng triển khai.
- Các lớp dữ liệu: nguồn, raw/bronze, chuẩn hóa/silver, phục vụ/gold.
- Khoảng lịch sử phải bảo toàn và yêu cầu lưu trữ.
- Loại đầu ra: bảng, API dữ liệu, tệp xuất, báo cáo, tính năng ML nếu có.
- Nội dung nằm ngoài phạm vi nhưng vẫn liên kết với phần được chuyển.
- Thời điểm chụp danh mục và khoảng thời gian quan sát hoạt động.

Không bỏ một hệ thống khỏi đồ thị chỉ vì nó nằm ngoài phạm vi di chuyển. Có thể gắn nhãn `external_dependency` và chỉ kiểm kê giao diện liên quan, thay vì mở rộng toàn bộ dự án.

### 3.2. Quy định mức chi tiết

Thường bắt đầu ở cấp tài sản:

- Một bảng hoặc một tập dữ liệu có hợp đồng riêng.
- Một pipeline có thể vận hành độc lập.
- Một mô hình dbt, một job Spark hoặc một tác vụ xuất dữ liệu.
- Một báo cáo và tập dữ liệu ngữ nghĩa mà báo cáo dựa vào.

Sau đó đi xuống cấp cột cho dữ liệu nhạy cảm, khóa nối, chỉ số trọng yếu hoặc phép biến đổi dễ sai. Không cần lập lineage cấp cột cho mọi trường ngay từ đầu, nhưng phải ghi rõ phần nào chưa có.

### 3.3. Chọn khoảng quan sát có lý do

Bảy ngày log có thể thấy tác vụ hàng ngày nhưng bỏ sót tác vụ cuối tháng, đóng sổ quý hoặc quy trình khôi phục chỉ chạy khi có sự cố. Khoảng quan sát phải bao phủ chu kỳ nghiệp vụ liên quan; phần không có log cần bổ sung bằng cấu hình, lịch vận hành và xác nhận của chủ sở hữu.

Không kết luận “không dùng” chỉ vì không thấy truy vấn trong một cửa sổ ngắn.

## 4. Thiết kế danh mục để kiểm toán và cập nhật được

### 4.1. Tách tài sản, quan hệ và bằng chứng

Một cấu trúc thực dụng gồm ba tập dữ liệu:

| Tập | Khóa chính gợi ý | Nội dung |
|---|---|---|
| `assets` | `asset_id` | Tên, loại, chủ sở hữu, đặc tính, phạm vi di chuyển |
| `dependencies` | `edge_id` | Tài sản tiền đề, tài sản phụ thuộc, loại quan hệ |
| `evidence` | `evidence_id` | Nguồn bằng chứng, thời điểm, phạm vi quan sát, người xác minh |

Có thể triển khai bằng các bảng, tệp có kiểm soát phiên bản hoặc công cụ catalog. Điều quan trọng là dữ liệu có cấu trúc, có người duy trì và không phụ thuộc vào trí nhớ của một cá nhân.

Không dùng tên hiển thị làm định danh duy nhất. `orders` ở môi trường thử nghiệm khác với `orders` ở production.

Ví dụ định danh:

```text
table:prod:erp:public:orders
dataset:prod:lake:bronze:orders
pipeline:prod:ingestion:orders_cdc
model:prod:analytics:fct_revenue
report:prod:bi:revenue_daily
```

Nếu tài sản được đổi tên hoặc chuyển nền tảng, giữ một định danh ổn định và lưu riêng các địa chỉ vật lý trước/sau. Cần có bảng ánh xạ khi quy tắc định danh cũ chứa đường dẫn vật lý không còn phù hợp.

### 4.2. Các trường tối thiểu của một tài sản

| Nhóm | Trường nên ghi |
|---|---|
| Nhận diện | ID, loại, tên đầy đủ, môi trường, miền nghiệp vụ |
| Trách nhiệm | Chủ sở hữu nghiệp vụ, chủ sở hữu kỹ thuật, đầu mối vận hành |
| Phạm vi | Chuyển, giữ nguyên, dừng, chờ quyết định; lý do |
| Hoạt động | Lịch chạy hoặc cách phát sự kiện, lần quan sát gần nhất |
| Quy mô | Số bản ghi, kích thước, tốc độ tăng, thời điểm và phương pháp đo |
| Cam kết | Độ trễ cho phép, thời hạn có dữ liệu, mức quan trọng |
| Dữ liệu | Schema, khóa, lịch sử, cách cập nhật/xóa, phân loại nhạy cảm |
| Xác minh | Trạng thái kiểm chứng, bằng chứng, ngày rà soát tiếp theo |

“Owner” nên là vai trò hoặc nhóm có trách nhiệm thực tế, kèm đầu mối liên hệ phù hợp. Một địa chỉ nhóm không hoạt động không giải quyết được vấn đề không có người nghiệm thu.

### 4.3. Không biến ước lượng thành sự thật

Mỗi số đo nên có ít nhất:

```yaml
asset_id: table:prod:erp:public:orders
measurement:
  name: row_count
  value: 12500000
  method: metadata_estimate
  measured_at: "2026-03-01T02:00:00Z"
  confidence: estimated
```

Số bản ghi ước lượng từ catalog không tương đương kết quả đếm chính xác. Kích thước vật lý của tệp nén không tương đương kích thước dữ liệu logic. Hai hệ thống có mức nén khác nhau có thể có dung lượng khác nhau dù dữ liệu tương đương.

## 5. Kiểm kê nguồn dữ liệu

### 5.1. Nguồn quan hệ

Với cơ sở dữ liệu quan hệ, ghi nhận:

- Máy chủ hoặc dịch vụ, database, schema, bảng, view, materialized view.
- Khóa chính, khóa duy nhất, khóa ngoại và mức độ thực thi các ràng buộc.
- Kiểu dữ liệu, độ chính xác số, khả năng NULL, giá trị mặc định.
- Múi giờ, encoding, quy tắc so sánh chuỗi và biểu diễn ngày giờ.
- Chỉ mục, phân vùng và đặc tính ảnh hưởng tới cách trích xuất.
- Thay đổi dữ liệu: chỉ thêm mới, cập nhật tại chỗ, soft delete hay hard delete.
- Cột đánh dấu cập nhật, sequence hoặc vị trí log dùng cho incremental/CDC.
- View, trigger, thủ tục và logic nằm trong cơ sở dữ liệu.
- Giới hạn tải lên hệ thống nguồn, thời gian được phép trích xuất và phương án tạo snapshot nhất quán.

Ví dụ SQL sau là **mẫu khám phá metadata**, cần điều chỉnh theo hệ quản trị và quyền được cấp:

```sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    ordinal_position
FROM information_schema.columns
WHERE table_schema = 'sales'
ORDER BY table_name, ordinal_position;
```

Truy vấn này chỉ cho thấy đối tượng tài khoản hiện tại được phép nhìn thấy. Nó không chứng minh đã kiểm kê hết database, không cung cấp toàn bộ thủ tục hoặc quyền, và không đo dữ liệu đang được sử dụng.

Không chạy quét toàn bảng production chỉ để “làm danh mục”. Ưu tiên metadata, thống kê sẵn có và truy vấn được kiểm soát; khi cần đo chính xác phải thống nhất thời điểm, tải và quyền truy cập.

### 5.2. Tệp, object storage và lakehouse

Không chỉ ghi tên bucket hoặc thư mục. Cần biết:

- Mẫu đường dẫn, quy ước phân vùng và cách phát hiện tệp mới.
- Định dạng tệp, codec, schema, quy tắc evolution.
- Tệp tạm, tệp hoàn tất, marker và cơ chế ghi đè.
- Tính nguyên tử mà pipeline đang giả định khi đọc một lô.
- Tệp nhỏ, dữ liệu trùng, dữ liệu đến muộn, bản ghi lỗi.
- Chính sách vòng đời, lưu giữ và quyền sở hữu.
- Với bảng lakehouse: định dạng bảng, catalog, metadata, snapshot/version và các job bảo trì có liên quan.

Sao chép tệp dữ liệu của một bảng lakehouse chưa chắc tạo ra một bảng có thể đọc đúng. Cần kiểm kê cả metadata quản lý bảng, tham chiếu vị trí và các ràng buộc của cơ chế commit.

### 5.3. API, sự kiện và luồng CDC

Với API, cần ghi lại endpoint nghiệp vụ, phân trang, giới hạn gọi, cách xử lý thay đổi, điều kiện truy xuất lịch sử và thời hạn hiệu lực của cursor.

Với hệ thống sự kiện hoặc CDC, cần ghi:

- Topic/stream, partition, khóa sự kiện, hợp đồng schema.
- Retention và giới hạn đọc lại dữ liệu.
- Offset, log position hoặc cursor đã xử lý; cách gắn chúng với trạng thái đích.
- Thời điểm tạo snapshot và cơ chế nối snapshot với dòng thay đổi.
- Semantics cập nhật, xóa, tombstone và sự kiện phát lại.
- Cam kết thứ tự thực tế, phạm vi thứ tự và cách xử lý trùng.
- Checkpoint, state store, watermark, dữ liệu đến muộn và sink.
- Chính sách thay đổi schema, tương thích producer/consumer.

Checkpoint của engine cũ không mặc nhiên dùng được cho engine hoặc cấu hình mới. Kiểm kê phải ghi nhận trạng thái cần tái tạo, không hứa hẹn có thể sao chép checkpoint là tiếp tục an toàn.

## 6. Kiểm kê pipeline theo hành vi, không chỉ tên job

Một tên job không cho biết đủ cách dữ liệu được tạo ra. Mỗi pipeline cần một hồ sơ vận hành.

| Hạng mục | Câu hỏi phải trả lời |
|---|---|
| Đầu vào/đầu ra | Đọc và ghi tài sản nào? Có tạo bảng hoặc đường dẫn động không? |
| Mã và cấu hình | Mã ở đâu, phiên bản nào, cấu hình nào làm thay đổi hành vi? |
| Kích hoạt | Theo lịch, sự kiện, phụ thuộc upstream hay thao tác thủ công? |
| Trạng thái | Full load, incremental, CDC hay xử lý có state? |
| Ghi dữ liệu | Append, overwrite, merge/upsert; khóa chống trùng là gì? |
| Chạy lại | Có idempotent không; chạy lại có tăng gấp đôi kết quả không? |
| Thời gian | Logical date, múi giờ, cửa sổ dữ liệu, độ trễ và thời gian chạy? |
| Điều phối | Thứ tự task, sensor, retry, timeout, giới hạn đồng thời? |
| Chất lượng | Test schema, uniqueness, freshness, reconciliation nào đang có? |
| Vận hành | Log, metric, cảnh báo, runbook và người xử lý sự cố? |
| Khôi phục | Backfill, replay, dữ liệu cách ly và cơ chế phục hồi? |

### 6.1. Với dbt

Kiểm kê mô hình, source, seed, snapshot, test, macro và các tham chiếu giữa chúng. Ghi thêm:

- Materialization và chiến lược incremental.
- Unique key, điều kiện lấy phần dữ liệu mới và xử lý cập nhật muộn.
- Biến, cấu hình môi trường, package và adapter ảnh hưởng tới SQL.
- Hook hoặc macro sinh truy vấn ngoài quan hệ được khai báo rõ.
- Quy tắc freshness và chủ sở hữu các đầu ra nghiệp vụ.

Đồ thị từ các tham chiếu mô hình là bằng chứng tốt về thiết kế, nhưng không tự mô tả mọi truy cập ngoài dbt hoặc mọi câu SQL động.

### 6.2. Với Spark

Ghi phiên bản chạy, thư viện bổ sung, UDF, cấu hình session quan trọng, nơi đọc/ghi và chiến lược phân vùng. Với Structured Streaming, bổ sung checkpoint, state, chế độ đầu ra, watermark và tính chất của sink.

Một pipeline có thể không phụ thuộc bảng nào trong SQL nhưng vẫn phụ thuộc tệp cấu hình, bảng ánh xạ tải từ thư viện hoặc dữ liệu đọc trong UDF. Đó là lý do phải xem cả mã, cấu hình và dấu vết thực thi.

### 6.3. Với công cụ điều phối

Đồ thị task của công cụ điều phối cho biết **phụ thuộc thực thi**; lineage cho biết **phụ thuộc dữ liệu**. Hai đồ thị liên quan nhưng không đồng nhất.

Ví dụ, task kiểm tra quyền chạy trước task nạp dữ liệu là một cạnh điều phối, không phải nguồn dữ liệu của bảng đích. Ngược lại, một báo cáo đọc bảng trực tiếp có thể không xuất hiện trong DAG điều phối.

## 7. Kiểm kê báo cáo và lớp ngữ nghĩa

Một báo cáo có thể mở được sau di chuyển nhưng vẫn dùng sai dữ liệu, sai múi giờ hoặc sai quyền.

Với mỗi đầu ra tiêu thụ, ghi nhận:

- Người sử dụng, chủ sở hữu và quyết định nghiệp vụ mà nó hỗ trợ.
- Bảng, view, mô hình ngữ nghĩa hoặc bản trích xuất đang đọc.
- Chế độ đọc trực tiếp, cache, extract và lịch làm mới.
- Chỉ số, chiều phân tích, bộ lọc mặc định và quy tắc làm tròn.
- Múi giờ nghiệp vụ, kỳ kế toán và ý nghĩa của “ngày”.
- Bộ lọc cấp hàng/cột, nhóm người dùng và quy tắc che dữ liệu.
- Cách xác thực, tài khoản dịch vụ và tham chiếu kết nối.
- Subscription, lịch gửi tệp, bản xuất và ứng dụng nhúng.
- Tiêu chí nghiệm thu, người ký xác nhận và thời điểm cần dữ liệu.

Đừng chỉ đếm dashboard. Một tập dữ liệu ngữ nghĩa có thể phục vụ nhiều dashboard, trong khi một dashboard có thể kết hợp nhiều nguồn khác nhau.

Ví dụ, chỉ số “doanh thu” cần được mô tả rõ:

> Tổng giá trị đơn hàng hợp lệ sau khi trừ hoàn trả, tính theo ngày ghi nhận nghiệp vụ tại múi giờ đã thống nhất, loại bỏ đơn thử nghiệm.

Nếu không chốt định nghĩa, đối chiếu tổng tiền giữa nguồn và đích có thể thất bại vì hai phía dùng hai khái niệm khác nhau, chứ không phải lỗi sao chép.

## 8. Dựng đồ thị phụ thuộc

### 8.1. Thống nhất chiều cạnh

Trong bài này, cạnh `A → B` có nghĩa là **B phụ thuộc vào A**.

```mermaid
flowchart LR
    S["CSDL đơn hàng"] --> C["Pipeline CDC"]
    C --> R["Dữ liệu raw"]
    R --> M["Mô hình doanh thu"]
    FX["Tỷ giá"] --> M
    M --> D["Dashboard"]
    M --> E["Tệp xuất cuối tháng"]
    K["Quyền và kết nối"] -.-> C
    O["Lịch điều phối"] -.-> M
```

Các cạnh nên có loại rõ ràng:

- `data`: dữ liệu đầu vào.
- `control`: phải hoàn tất trước khi chạy.
- `runtime`: cần thư viện, engine, cấu hình hoặc state.
- `access`: cần quyền, kết nối hoặc định danh.
- `delivery`: cần cơ chế phát hành tới người nhận.

Không trộn mọi cạnh vào một danh sách không phân loại rồi suy ra thứ tự sao chép dữ liệu.

### 8.2. Ghép bằng chứng tĩnh và động

| Nguồn bằng chứng | Tìm được gì | Có thể bỏ sót gì |
|---|---|---|
| Catalog/schema | Đối tượng và cấu trúc đã khai báo | Truy cập ngoài hệ thống, tài sản không đủ quyền thấy |
| Repository/cấu hình | Quan hệ dự kiến, lịch và logic xử lý | SQL động, cấu hình runtime, mã đã không còn chạy |
| Log chạy/query history | Quan hệ thực sự quan sát được | Job hiếm chạy, log hết hạn, truy cập không được ghi |
| Công cụ BI | Nguồn của báo cáo, lịch refresh, semantic model | Tệp xuất thủ công, bản sao ở hệ thống khác |
| Phỏng vấn chủ sở hữu | Quy trình nghiệp vụ và phụ thuộc ẩn | Thông tin dựa vào trí nhớ chưa được kiểm chứng |

Một quan hệ có thể có nhiều bằng chứng. Khi bằng chứng mâu thuẫn, lưu cả mâu thuẫn và người cần xác minh, không chọn tùy ý một nguồn là “đúng”.

Ví dụ cấu trúc một cạnh:

```yaml
edge_id: dep-revenue-dashboard
upstream_asset_id: model:prod:analytics:fct_revenue
downstream_asset_id: report:prod:bi:revenue_daily
dependency_type: data
evidence_ids:
  - bi-datasource-export-2026-03-01
  - query-log-window-2026-02
verification_status: verified
verified_by_role: analytics_owner
```

Các trạng thái như `discovered`, `needs_confirmation`, `verified` và `not_observed` phải có định nghĩa. `not_observed` chỉ nói về cửa sổ quan sát, không có nghĩa là không tồn tại.

### 8.3. Tìm phụ thuộc ẩn có chủ đích

Một vòng rà soát nên hỏi:

- Có notebook cá nhân, script trên máy riêng hoặc tác vụ hệ điều hành không?
- Có bảng ánh xạ, tệp cấu hình hay spreadsheet dùng để sửa dữ liệu không?
- Có consumer đọc trực tiếp bảng nguồn thay vì lớp phục vụ không?
- Có stored procedure, trigger, UDF hoặc câu SQL ghép chuỗi không?
- Có tác vụ chạy cuối tháng, theo quý, khi đối soát hoặc khi khôi phục không?
- Có luồng ghi ngược về nguồn, xuất cho đối tác hoặc cập nhật hệ thống khác không?
- Có phụ thuộc DNS, mạng riêng, chứng thư, secret, khóa mã hóa hoặc tài khoản dịch vụ không?

Chỉ lưu **tham chiếu** tới secret hoặc khóa, vai trò và quyền cần thiết. Không đưa giá trị mật khẩu, token hay dữ liệu cá nhân thật vào danh mục.

### 8.4. Không giả định mọi đồ thị đều là DAG

Một DAG xử lý thông thường có thể sắp thứ tự theo phụ thuộc. Tuy nhiên, toàn bộ hệ thống có thể có vòng lặp do ghi ngược dữ liệu, đối soát hoặc pipeline nhiều giai đoạn.

Cần phân biệt vòng lặp hợp lệ trong thiết kế với chu trình vô tình tạo deadlock. Với nhóm tài sản phụ thuộc vòng, xác định ranh giới vận hành, trạng thái ban đầu và giao diện chuyển đổi chung; không chỉ chạy một thuật toán sắp thứ tự rồi bỏ qua phần không sắp được.

Khóa ngoại cũng không tự biến thành cạnh lịch chạy. Nó là bằng chứng về quan hệ dữ liệu và điều kiện toàn vẹn cần xem xét.

## 9. Phân loại rủi ro và chọn nhóm di chuyển

Sau khi có đồ thị, phân loại theo ít nhất bốn trục:

1. **Tác động nghiệp vụ:** ai bị ảnh hưởng, hạn chót nào bị đe dọa?
2. **Mức phức tạp:** state, CDC, SQL đặc thù, dữ liệu lớn, nhiều consumer.
3. **Mức chưa biết:** thiếu owner, lineage chưa xác minh, không có log.
4. **Yêu cầu kiểm soát:** dữ liệu nhạy cảm, quyền, lưu giữ, khả năng phục hồi.

Không lấy dung lượng làm tiêu chí duy nhất. Một bảng tỷ giá nhỏ có thể ảnh hưởng mọi chỉ số tài chính; một bảng log lớn có thể ít consumer và dễ chuyển hơn.

### 9.1. Tạo nhóm chuyển đổi theo phụ thuộc

Một nhóm di chuyển nên có:

- Tài sản đầu vào và đầu ra rõ ràng.
- Chủ sở hữu có thể nghiệm thu.
- Phụ thuộc cần sẵn sàng trước khi chuyển.
- Điểm đối chiếu nguồn/đích và điều kiện dừng.
- Cách quay lại luồng cũ hoặc phục hồi khi có lỗi.

Có thể cần chuyển nền tảng truy cập, kết nối và dữ liệu tham chiếu trước, rồi nạp lịch sử, đồng bộ thay đổi, chạy song song và chuyển consumer. Đây là khung lập kế hoạch, không phải thứ tự cứng cho mọi hệ thống.

Nếu đích có thể chạy song song, consumer chưa nhất thiết phải chuyển cùng lúc với pipeline sản xuất dữ liệu. Danh mục phải ghi rõ giai đoạn nào dùng nguồn cũ, giai đoạn nào dùng đích mới để tránh gọi nhầm “đã di chuyển”.

### 9.2. Chuyển thuộc tính kiểm kê thành tiêu chí kiểm thử

| Thuộc tính đã ghi | Kiểm thử cần lập kế hoạch |
|---|---|
| Unique key của bảng đích | Không trùng khóa sau nạp lịch sử và chạy incremental |
| Có hard delete tại nguồn | Bản ghi xóa được phản ánh đúng ở đích |
| Dashboard cần dữ liệu lúc 08:00 | Pipeline và refresh hoàn tất trước thời hạn |
| Chỉ số theo ngày nghiệp vụ | Đúng múi giờ, ranh giới ngày và dữ liệu đến muộn |
| Có phân quyền cấp hàng | Người dùng chỉ thấy đúng tập bản ghi được phép |
| Có tác vụ cuối tháng | Đối chiếu được đầu ra của chu kỳ cuối tháng |
| Consumer dùng schema cố định | Hợp đồng cột, kiểu và semantics được bảo toàn |

Row count bằng nhau không đủ chứng minh dữ liệu đúng. Cần đối chiếu theo phân vùng, khóa, giá trị tổng hợp, quy tắc nghiệp vụ và trạng thái cập nhật/xóa.

## 10. Đo độ phủ và quyết định kiểm kê đủ hay chưa

Không thể đo chính xác “phần trăm toàn bộ tài sản trong hệ thống” nếu chưa biết toàn bộ mẫu số. Thay vào đó, đo độ phủ trên những tập đã xác định và công khai giới hạn.

Các chỉ số hữu ích:

- Tỷ lệ tài sản đã có chủ sở hữu được xác nhận.
- Tỷ lệ pipeline trong phạm vi đã có đầu vào và đầu ra được xác minh.
- Tỷ lệ consumer trọng yếu đã có chủ sở hữu và tiêu chí nghiệm thu.
- Số phụ thuộc ngoài phạm vi chưa có đầu mối.
- Số tài sản có bằng chứng cũ hơn mốc quy định.
- Số khoảng trống có thể chặn lập kế hoạch hoặc chuyển đổi.

Công thức ví dụ:

```text
Độ phủ xác minh pipeline
= số pipeline trong danh sách phạm vi có I/O được xác minh
  / tổng số pipeline đã xác định trong danh sách phạm vi
```

Kèm theo kết quả phải ghi ngày chốt danh sách và các nguồn khám phá đã sử dụng. Tỷ lệ 100% trên danh sách thiếu không chứng minh đã kiểm kê đầy đủ.

Một cổng sẵn sàng phù hợp có thể yêu cầu mọi đầu ra trọng yếu có owner, lineage đã được kiểm chứng và tiêu chí nghiệm thu; mọi khoảng trống còn lại có người xử lý, thời hạn và quyết định chấp nhận rủi ro. Không có ngưỡng chung như “đủ 95% thì luôn được chuyển”.

## 11. Bài thực hành: phát hiện rủi ro trong danh mục

### 11.1. Tình huống

Dữ liệu dưới đây là tình huống giả định, không phải số đo của hệ thống thật. Nhóm chuẩn bị chuyển luồng doanh thu từ kho cũ sang lakehouse.

Danh sách phạm vi được chốt ngày 01/03/2026:

| ID | Tài sản | Thông tin đã có |
|---|---|---|
| S1 | Bảng đơn hàng | Có cập nhật và hard delete; có khóa đơn hàng |
| S2 | Tệp tỷ giá hằng ngày | Có đường dẫn nhưng chưa xác nhận người chịu trách nhiệm |
| P1 | Pipeline CDC đơn hàng | S1 → D1; đầu vào/đầu ra đã xác minh |
| D1 | Bảng raw đơn hàng | Do P1 ghi; lịch sử cần giữ 24 tháng |
| P2 | Mô hình doanh thu | D1 và S2 → D2; đầu vào/đầu ra đã xác minh |
| D2 | Bảng doanh thu theo ngày | Dùng ngày nghiệp vụ theo múi giờ Asia/Ho_Chi_Minh |
| P3 | Job xuất cuối tháng | Cấu hình nói đọc D2; chưa có bằng chứng chạy hoặc xác nhận |
| R1 | Dashboard doanh thu | Đọc D2; owner đã xác nhận; cần dữ liệu trước 08:00 |
| R2 | Tệp xuất cuối tháng | Do P3 tạo; chưa xác định người nghiệm thu |

Giả định bổ sung:

- Có 3 pipeline trong phạm vi đo: P1, P2 và P3.
- Chỉ P1 và P2 đạt tiêu chí “I/O đã xác minh”.
- Có 2 đầu ra tiêu thụ trọng yếu: R1 và R2. Chỉ R1 có owner được xác nhận.
- Log đang có chỉ bao phủ 7 ngày gần nhất.
- Retention của luồng CDC là 72 giờ; thời lượng nạp lịch sử chưa được đo.
- Danh mục chưa ghi vị trí log dùng để nối snapshot với CDC.

### 11.2. Yêu cầu

1. Vẽ đồ thị dữ liệu theo quy ước upstream → downstream.
2. Tính độ phủ xác minh pipeline và độ phủ owner của đầu ra trọng yếu.
3. Nêu ít nhất bốn khoảng trống ảnh hưởng kế hoạch di chuyển.
4. Chọn bằng chứng cần bổ sung cho P3.
5. Đề xuất tiêu chí nghiệm thu cho R1 và một điều kiện cần chốt trước khi lập lịch nạp lịch sử.

Hãy tự giải trước khi đọc phần đối chiếu.

### 11.3. Gợi ý tự đối chiếu

Đồ thị dữ liệu:

```text
S1 → P1 → D1 → P2 → D2 → R1
S2 ───────────→ P2
D2 → P3 → R2
```

Cạnh D2 → P3 đang là quan hệ khai báo chưa được xác minh. Đồ thị nên thể hiện trạng thái đó, thay vì vẽ mọi cạnh với cùng mức tin cậy.

Độ phủ:

- Pipeline: 2/3, xấp xỉ **66,7%** trên danh sách phạm vi đã chốt.
- Owner của đầu ra trọng yếu: 1/2, tức **50%**.

Các khoảng trống gồm:

- Chưa xác nhận owner của S2, nên chưa rõ ai bảo đảm tỷ giá đúng và đến đúng hạn.
- Chưa xác minh I/O thực tế của P3.
- Chưa xác định người nghiệm thu R2.
- Chưa có kế hoạch phản ánh hard delete của S1 trên đích.
- Chưa có mốc nối snapshot với CDC.
- Chưa đo thời lượng nạp lịch sử và khả năng giữ đủ sự kiện CDC trong suốt quá trình.
- Chưa đủ bằng chứng hoạt động chu kỳ cuối tháng; 7 ngày log không đủ để loại bỏ P3.

Với P3, cần kiểm tra lịch cấu hình, mã xử lý, bản ghi chạy cuối tháng nếu còn lưu, đầu ra đã phát hành và xác nhận của người vận hành/người sử dụng. Nếu log đã hết hạn, ghi rõ khoảng trống và thỏa thuận cách xác minh bổ sung; không tự kết luận job đã ngừng dùng.

R1 cần tiêu chí về số liệu doanh thu theo ngày nghiệp vụ, xử lý cập nhật/xóa, quyền truy cập và dữ liệu sẵn sàng trước 08:00. Mỗi phép đối chiếu phải dùng cùng khoảng dữ liệu và mốc chốt, tránh so một nguồn đang thay đổi với một bản đích chưa đồng bộ.

Trước khi lập lịch nạp lịch sử, phải chốt cách tạo snapshot nhất quán và giữ hoặc thu nhận đủ thay đổi kể từ mốc nối. Nếu nạp và bắt kịp CDC có thể vượt 72 giờ, cần một cơ chế lưu giữ/thu nhận phù hợp đã được xác minh. Không thể kết luận an toàn chỉ từ con số retention.

## 12. Bộ đầu ra bàn giao và cách duy trì

Bộ bàn giao nên có:

1. Danh mục tài sản với ID, phạm vi, owner và thời điểm xác minh.
2. Đồ thị phụ thuộc có loại cạnh, bằng chứng và trạng thái tin cậy.
3. Ánh xạ tài sản cũ sang tài sản đích, kể cả phần chưa quyết định.
4. Danh sách khoảng trống/rủi ro có người xử lý và thời hạn.
5. Nhóm di chuyển dự kiến, phụ thuộc chặn và tiêu chí sẵn sàng.
6. Danh sách kiểm thử và người nghiệm thu cho đầu ra trọng yếu.

Sau khi chốt một baseline, vẫn tiếp tục cập nhật thay đổi: bảng mới, pipeline đổi lịch, consumer mới, quyền thay đổi hoặc schema evolution. Có thể kết hợp thông tin từ CI/CD, catalog, log runtime và rà soát owner. Baseline là mốc tham chiếu để so sánh, không phải lý do ngừng ghi nhận thay đổi.

Đừng để danh mục thành một bản trình bày chỉ đúng vào ngày họp. Mỗi thay đổi ảnh hưởng phạm vi hoặc tiêu chí nghiệm thu cần được truy vết tới quyết định di chuyển tương ứng.

## 13. Checklist trước khi chuyển sang lập kế hoạch chi tiết

- [ ] Phạm vi và các hệ thống ngoài phạm vi đã được ghi rõ.
- [ ] ID phân biệt đúng môi trường, hệ thống và đối tượng.
- [ ] Nguồn có schema, semantics cập nhật/xóa và yêu cầu lịch sử.
- [ ] Pipeline có I/O, trạng thái, lịch, hành vi chạy lại và điểm quan sát.
- [ ] Luồng thời gian thực có retention, mốc nối, offset/checkpoint và cách replay.
- [ ] Báo cáo có định nghĩa chỉ số, lịch refresh, quyền và người nghiệm thu.
- [ ] Phụ thuộc dữ liệu, điều phối, runtime và quyền được phân loại.
- [ ] Job hiếm chạy và consumer ngoài công cụ BI đã được xem xét.
- [ ] Quan hệ suy đoán khác với quan hệ đã được xác minh.
- [ ] Các số đo có phương pháp, thời điểm và mức tin cậy.
- [ ] Khoảng trống trọng yếu có owner, hạn xử lý và quyết định rõ ràng.
- [ ] Có cách cập nhật danh mục khi hệ thống tiếp tục thay đổi.

**Điểm cần nhớ:** kiểm kê tốt không hứa rằng hệ thống đã được hiểu hoàn toàn. Nó làm rõ điều đã biết, bằng chứng của điều đó và những điều chưa biết có thể khiến việc di chuyển thất bại.
