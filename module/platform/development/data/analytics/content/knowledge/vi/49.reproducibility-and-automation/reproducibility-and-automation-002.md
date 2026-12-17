# Chuyển bước làm thủ công thành hàm hoặc pipeline có thể chạy lại

## Mục tiêu học tập

Một phân tích dữ liệu có thể cho ra con số đúng trong một buổi làm việc, nhưng nếu tuần sau không ai biết đã dùng file nào, bộ lọc nào, phiên bản code nào và chạy theo thứ tự gì thì kết quả đó rất khó kiểm tra hoặc cập nhật. Việc lặp lại thao tác bằng tay còn dễ dẫn đến bỏ sót bước, chọn nhầm snapshot, ghi đè kết quả và tạo ra hai báo cáo khác nhau từ cùng một câu hỏi.

Trong chương **Tái lập và tự động hóa**, bài học này hướng dẫn biến một chuỗi thao tác phân tích thành **các hàm có trách nhiệm rõ ràng và một pipeline có thể chạy lại**. Đây là năng lực quan trọng trong **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo; sau đó đưa ra khuyến nghị có căn cứ.

Sau bài này, người học có thể:

1. Giải thích **reproducibility, repeatability, rerun, idempotency và automation**.
2. Tách thao tác đọc dữ liệu, kiểm tra, biến đổi, phân tích và xuất kết quả thành các hàm có đầu vào/đầu ra rõ.
3. Xây dựng **data contract** cho schema, grain, kiểu dữ liệu, quy tắc null, phạm vi thời gian và tính hợp lệ.
4. Ghi nhận phiên bản code, dữ liệu, cấu hình, môi trường và tham số để truy vết một lần chạy.
5. Tạo pipeline có thể chạy lại an toàn, tránh ghi một phần kết quả hoặc nhân đôi dữ liệu.
6. Thiết kế logging, error handling, validation, unit tests và integration tests.
7. Phân biệt lỗi dữ liệu, lỗi code, lỗi môi trường và lỗi hạ tầng; chọn cách retry hoặc dừng phù hợp.
8. Lập lịch chạy, xử lý dữ liệu đến muộn, backfill và theo dõi chất lượng sau tự động hóa.
9. Dùng SQL, Python/pandas và R để tái tạo một báo cáo kinh doanh.
10. Bàn giao pipeline bằng README, cấu hình, manifest, runbook và tiêu chí nghiệm thu.

**Toàn bộ dữ liệu, tên bảng, kết quả và đường dẫn trong bài là ví dụ học tập giả định.** Không có kết quả nào đại diện cho hoạt động của một công ty hoặc hệ thống thực.

## 1. Tái lập và tự động hóa giải quyết vấn đề gì?

### 1.1. Một báo cáo thủ công thường có nhiều trạng thái ẩn

Giả sử mỗi sáng thứ Hai, analyst phải:

1. Tải file đơn hàng từ hệ thống.
2. Xóa đơn hủy và dòng trùng.
3. Chuyển ngày về đúng múi giờ.
4. Trừ chiết khấu và hoàn tiền.
5. Gom doanh thu theo tuần và kênh.
6. Sao chép bảng vào spreadsheet.
7. Vẽ biểu đồ và gửi báo cáo.

Chuỗi công việc này có thể cho ra kết quả đúng, nhưng có những câu hỏi khó trả lời:

- File nguồn được tải lúc nào và có phải cùng snapshot lần trước?
- “Đơn hàng” là một order hay một dòng sản phẩm?
- Đơn hoàn tiền được trừ ở ngày đặt hàng hay ngày hoàn tiền?
- Mã hủy có thay đổi không?
- Analyst đã bỏ dòng nào và vì sao?
- Công thức spreadsheet có bị sửa?
- Nếu chạy lại cùng file, kết quả có giống hệt?
- Nếu job lỗi sau khi xuất bảng nhưng trước khi ghi metadata, người dùng có nhận một kết quả dở dang không?

**Tái lập** làm cho các điều kiện đó được ghi lại và kiểm chứng. **Tự động hóa** giúp thực thi cùng một quy trình theo lịch hoặc theo sự kiện mà không cần lặp thao tác thủ công.

### 1.2. Những khái niệm gần nhau nhưng không đồng nghĩa

| Khái niệm | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| **Reproducibility** | Người khác dùng cùng dữ liệu, code, cấu hình và môi trường có thể tái tạo kết quả | “Có thể dựng lại kết quả từ artifact đã lưu không?” |
| **Repeatability** | Cùng người/môi trường chạy lại theo quy trình xác định cho kết quả nhất quán | “Chạy lại cùng đầu vào có cho kết quả tương đương không?” |
| **Rerun** | Thực thi lại một pipeline hoặc một bước | “Có thể chạy lại mà không cần làm sạch thủ công không?” |
| **Idempotency** | Thực hiện cùng một thao tác nhiều lần không tạo thêm tác động ngoài ý muốn | “Retry có nhân đôi dòng hoặc ghi thêm doanh thu lần nữa không?” |
| **Automation** | Máy thực hiện bước theo quy tắc, lịch hoặc sự kiện | “Ai/điều gì kích hoạt, và ai nhận cảnh báo khi lỗi?” |
| **Auditability** | Có bằng chứng về dữ liệu, phiên bản, cấu hình và lịch sử thực thi | “Có thể giải thích một kết quả cũ được tạo ra thế nào không?” |

Một script chạy tự động mỗi đêm chưa chắc tái lập được nếu nó luôn đọc file mới nhất, dùng ngày hiện tại ngầm định hoặc phụ thuộc thư viện chưa khóa phiên bản. Một notebook có thể tái lập tốt nhưng chưa tự động hóa.

### 1.3. Tại sao cần chuyển từ thao tác sang hàm?

Thao tác thủ công thường phụ thuộc vào trạng thái của notebook hoặc người chạy. Một hàm có thể làm rõ:

- **Input:** nhận dữ liệu hoặc tham số nào?
- **Precondition:** dữ liệu phải đáp ứng điều kiện gì?
- **Transformation:** quy tắc nào được áp dụng?
- **Output:** trả về cấu trúc gì?
- **Failure:** điều kiện nào phải dừng?
- **Side effect:** hàm có đọc/ghi file, gửi email hoặc cập nhật hệ thống không?

Hàm nhỏ, một trách nhiệm giúp kiểm thử riêng và tái sử dụng. Không nên gom đọc file, làm sạch, tính KPI, vẽ chart và gửi email vào một hàm khổng lồ.

## 2. Một pipeline phân tích có thể chạy lại

### 2.1. Cấu trúc tổng quát

Một pipeline phân tích cơ bản có thể chia thành:

| Bước | Trách nhiệm | Artifact nên lưu |
|---|---|---|
| **Extract** | Lấy snapshot nguồn theo tham số rõ ràng | Raw snapshot, source reference |
| **Validate** | Kiểm schema, grain, completeness và quy tắc dữ liệu | QA report |
| **Transform** | Chuẩn hóa kiểu, loại trùng, áp dụng business rules | Dataset đã chuẩn hóa |
| **Analyze** | Tính KPI, phân đoạn, kiểm định hoặc dự báo | Bảng kết quả, model artifact |
| **Publish** | Xuất báo cáo và metadata | CSV/Parquet/dashboard dataset, manifest |
| **Monitor** | Kiểm freshness, volume, lỗi và drift | Log, alert, run status |

Không phải phân tích nào cũng cần đủ sáu bước. Nhưng khi có bước nào, phải định nghĩa rõ đầu vào, đầu ra và cách biết bước đó hoàn tất.

### 2.2. Sơ đồ luồng và các cổng kiểm tra

```mermaid
flowchart TD
    A["Trigger: schedule or event"] --> B["Resolve immutable input snapshot"]
    B --> C["Load data + explicit config"]
    C --> D{"Schema and data contract PASS?"}
    D -->|No| E["Fail safely + log + alert owner"]
    D -->|Yes| F["Transform with deterministic rules"]
    F --> G["Run validation and analysis"]
    G --> H{"Business and technical checks PASS?"}
    H -->|No| E
    H -->|Yes| I["Write outputs to staging"]
    I --> J["Publish manifest / completion marker"]
    J --> K["Monitor, notify and archive run"]
```

**Không công bố output trước khi pipeline hoàn tất.** Một báo cáo CSV mới nhưng manifest chưa được tạo có thể là kết quả chưa được xác nhận. Người tiêu thụ nên chỉ đọc run có trạng thái complete và checksum hợp lệ.

### 2.3. Ví dụ cấu trúc thư mục

```text
analytics-project/
  README.md
  config/
    report.json
  data/
    raw/
    reference/
  src/
    __init__.py
    pipeline.py
  tests/
    test_pipeline.py
  outputs/
    runs/
      <run_id>/
        weekly_revenue.csv
        manifest.json
  logs/
  requirements.lock
  .gitignore
```

Nguyên tắc:

- `data/raw/` là snapshot đầu vào bất biến hoặc tham chiếu đến nơi lưu snapshot; không sửa file nguồn tại chỗ.
- `config/` chứa tham số nghiệp vụ có version, ví dụ timezone, cutoff date và status được tính là doanh thu.
- `src/` chứa logic tái sử dụng, không phụ thuộc thứ tự cell notebook.
- `tests/` kiểm các quy tắc quan trọng và các tình huống biên.
- `outputs/runs/` tách kết quả theo run ID; không ghi đè artifact lịch sử nếu chưa có quy tắc retention.
- `logs/` ghi trạng thái, thời lượng và lỗi; tránh đưa dữ liệu cá nhân hoặc secrets vào log.
- `requirements.lock` ghi chính xác dependency cần thiết; dự án R có thể dùng `renv.lock`.

Không đưa dữ liệu khách hàng, access token, mật khẩu hoặc file chứa thông tin nhạy cảm vào Git. Thư mục chỉ là ví dụ; hệ thống thực có thể lưu raw data ở data warehouse hoặc object storage.

## 3. Thiết kế dữ liệu đầu vào và data contract

### 3.1. Chọn grain trước khi viết pipeline

**Grain** là đơn vị mà mỗi dòng đại diện. Ví dụ:

- Một dòng cho một đơn hàng (`order_id`).
- Một dòng cho một dòng sản phẩm (`order_id`, `line_id`).
- Một dòng cho một lần thanh toán (`payment_id`).
- Một dòng cho một sự kiện (`event_id`).

Nếu nguồn là order-line nhưng pipeline đếm dòng như order, số đơn sẽ bị phóng đại. Nếu nguồn là payment event nhưng cộng amount của mọi event, có thể đếm cả authorization và capture. **Grain phải được ghi trong contract, không suy từ tên file.**

### 3.2. Data contract tối thiểu

Ví dụ cho báo cáo doanh thu theo tuần và kênh:

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `order_id` | string | Bắt buộc, duy nhất ở grain order |
| `order_date` | ISO date | Bắt buộc, nằm trước cutoff snapshot |
| `channel` | string/category | Bắt buộc, thuộc danh sách cho phép |
| `status` | string/category | `paid`, `completed`, `cancelled` |
| `gross_amount` | numeric | Không âm |
| `discount_amount` | numeric | Không âm, không lớn hơn gross |
| `refund_amount` | numeric | Không âm, không vượt phần còn lại sau discount |

Metric contract của ví dụ:

\[
\text{Net revenue}
=\text{Gross}-\text{Discount}-\text{Refund}
\]

Chỉ order có status `paid` hoặc `completed` được tính vào doanh thu. `cancelled` bị loại khỏi sales; không được cộng giá trị của đơn hủy vào net revenue.

**Quy tắc này chỉ là định nghĩa học tập.** Trong hệ thống thật, doanh thu có thể ghi nhận theo thời điểm giao hàng, capture, invoice, refund hoặc chính sách kế toán. Phải dùng định nghĩa được business/finance owner phê duyệt.

### 3.3. Kiểm tra dữ liệu trước khi biến đổi

Một contract tốt kiểm ít nhất:

- Có đủ cột bắt buộc và không có tên cột bị đổi ngoài dự kiến.
- Grain đúng và key không null/duplicate.
- Kiểu dữ liệu có thể parse; ngày không nằm ngoài snapshot.
- Giá trị số hữu hạn, không âm và thỏa ràng buộc giữa các cột.
- Category thuộc danh sách cho phép; giá trị mới phải được review.
- Volume không đột ngột bằng 0 hoặc lệch xa ngưỡng hợp lý.
- Tổng số dòng và tổng tiền có thể đối soát với source.
- Null được phân loại thành unknown, not applicable hoặc lỗi; không tự thay bằng 0.

Không phải mọi lỗi đều nên tự động sửa. Duplicate order ID có thể là lỗi dữ liệu cần dừng; còn một category mới có thể cần cập nhật contract. **Không xóa dòng lỗi âm thầm để pipeline “chạy xanh”.**

### 3.4. Bộ dữ liệu giả định cho bài thực hành

File `orders.csv` có một dòng cho mỗi order:

```csv
order_id,order_date,channel,status,gross_amount,discount_amount,refund_amount
O001,2026-11-02,app,paid,500000,20000,0
O002,2026-11-03,web,completed,350000,0,0
O003,2026-11-03,app,paid,200000,10000,0
O004,2026-11-04,web,cancelled,150000,0,0
O005,2026-11-10,app,completed,700000,50000,100000
O006,2026-11-11,web,paid,420000,20000,0
O007,2026-11-17,app,paid,300000,0,0
O008,2026-11-18,web,completed,550000,50000,50000
O009,2026-11-24,app,paid,250000,10000,0
O010,2026-11-25,web,cancelled,180000,0,0
```

Tham số báo cáo:

- Snapshot cutoff exclusive: `2026-12-01`.
- Currency: VND.
- Week bắt đầu vào thứ Hai, kết thúc Chủ nhật.
- Sales status: `paid`, `completed`.
- Canceled order không tính vào net revenue.
- Refund được trừ vào order trong ví dụ; không xử lý refund phát sinh sau kỳ.

Tám order hợp lệ cho sales, hai order bị hủy. Net revenue:

| Order | Cách tính | Net revenue (VND) |
|---|---|---:|
| O001 | 500.000 − 20.000 − 0 | **480.000** |
| O002 | 350.000 − 0 − 0 | **350.000** |
| O003 | 200.000 − 10.000 − 0 | **190.000** |
| O005 | 700.000 − 50.000 − 100.000 | **550.000** |
| O006 | 420.000 − 20.000 − 0 | **400.000** |
| O007 | 300.000 − 0 − 0 | **300.000** |
| O008 | 550.000 − 50.000 − 50.000 | **450.000** |
| O009 | 250.000 − 10.000 − 0 | **240.000** |
| **Tổng** | | **2.960.000** |

Tổng số học cần tái tạo:

\[
480.000+350.000+190.000+550.000
+400.000+300.000+450.000+240.000
=\boxed{2.960.000\text{ VND}}.
\]

Hai order cancelled có gross amount 330.000 VND nhưng **không** thuộc net sales trong định nghĩa này.

### 3.5. Kết quả tổng hợp kỳ vọng

Với tuần thứ Hai–Chủ nhật:

| Week start | Channel | Orders | Net revenue (VND) |
|---|---|---:|---:|
| 2026-11-02 | app | 2 | **670.000** |
| 2026-11-02 | web | 1 | **350.000** |
| 2026-11-09 | app | 1 | **550.000** |
| 2026-11-09 | web | 1 | **400.000** |
| 2026-11-16 | app | 1 | **300.000** |
| 2026-11-16 | web | 1 | **450.000** |
| 2026-11-23 | app | 1 | **240.000** |
| **Tổng** | | **8** | **2.960.000** |

Không có dòng `web` ở tuần bắt đầu 23/11 vì order web duy nhất trong tuần là cancelled. **Không có dòng** khác với một dòng doanh thu bằng 0: một trường hợp là không có sales order trong nhóm, trường hợp kia là có sales order nhưng tổng giá trị bằng 0.

## 4. Tách pipeline thành các hàm có trách nhiệm rõ

### 4.1. Các lớp hàm nên có

| Hàm | Làm gì | Không nên làm |
|---|---|---|
| `load_orders` | Đọc snapshot, giữ schema ban đầu | Tự quyết định status nào tính doanh thu |
| `validate_orders` | Kiểm schema, key, type, rule và cutoff | Âm thầm drop lỗi |
| `transform_orders` | Chuẩn hóa và tính net revenue | Ghi đè file raw |
| `summarize_orders` | Tạo KPI theo tuần/kênh | Đọc file hoặc gửi email |
| `build_manifest` | Ghi provenance và run identity | Chứa secrets hoặc dữ liệu cá nhân |
| `publish_outputs` | Xuất artifact có kiểm soát | Công bố một phần run chưa hoàn tất |
| `run_pipeline` | Điều phối các bước theo thứ tự | Chứa toàn bộ logic chi tiết trong một khối |

Một hàm tính toán thuần (pure function) trả cùng kết quả khi input và tham số giống nhau, không phụ thuộc biến toàn cục, thời gian hiện tại hoặc trạng thái file. Đọc/ghi file là side effect; nên đặt ở biên pipeline để dễ kiểm soát.

### 4.2. Tránh phụ thuộc vào trạng thái notebook

Notebook thường có các biến còn sót lại từ lần chạy trước. Ví dụ:

1. Chạy cell 1 tải file A.
2. Chỉnh code cell 3 nhưng không chạy lại cell 2.
3. Cell 4 dùng DataFrame cũ trong memory.
4. Xuất bảng mới nhưng một phần tính toán dùng dữ liệu cũ.

Một pipeline script nên nhận tất cả tham số rõ ràng và chạy từ đầu trong một process mới. Notebook vẫn hữu ích cho khám phá; **logic dùng định kỳ nên chuyển vào module/hàm đã kiểm thử**.

### 4.3. Cấu hình phải tách khỏi code

Ví dụ `report.json`:

```json
{
  "report_name": "weekly_net_revenue",
  "as_of_date_exclusive": "2026-12-01",
  "timezone": "Asia/Ho_Chi_Minh",
  "week_starts_on": "Monday",
  "currency": "VND",
  "sales_statuses": ["paid", "completed"],
  "code_version": "1.0.0"
}
```

Khi business rule thay đổi, hãy thay đổi config có review và version; không sửa một con số rải rác trong notebook. Cấu hình phải được validate, ghi vào manifest và được lưu cùng run.

### 4.4. Không dùng tham số ngầm định

Những yếu tố sau phải explicit:

- Cutoff date và timezone.
- Khoảng ngày được phân tích.
- Currency và quy tắc quy đổi (nếu có).
- Status được tính vào KPI.
- Quy tắc refund, cancellation và duplicate.
- Week boundary hoặc fiscal calendar.
- Random seed nếu dùng lấy mẫu hoặc mô phỏng.
- Phiên bản code, schema và metric definition.

Tránh dùng `today()` hoặc `now()` trong logic business mà không truyền `as_of_date`. Một script chạy hôm nay và tuần sau có thể đọc hai khoảng thời gian khác nhau dù người chạy tưởng đang so cùng kỳ.

## 5. Môi trường, phiên bản và provenance

### 5.1. Một kết quả tái lập cần những thành phần nào?

Một kết quả không chỉ phụ thuộc code:

\[
\text{Result}
=f(\text{data},\text{code},\text{config},
\text{environment},\text{parameters}).
\]

| Thành phần | Cần ghi nhận | Ví dụ |
|---|---|---|
| **Input data** | Source, snapshot, checksum, row count | SHA-256 của file CSV |
| **Code** | Git commit hoặc release tag, code version | v1.0.0, commit hash |
| **Config** | Tham số và business rules | Cutoff, timezone, status |
| **Environment** | Runtime và dependencies | Python version, pandas version |
| **Parameters** | Window, seed, model options | as_of_date, random_seed |
| **Output** | Schema, checksum, run ID | Summary CSV và manifest |
| **Execution** | Thời điểm, thời lượng, trạng thái, lỗi | Log run, job ID |

Không lưu secrets trong manifest. Nếu source nằm trong warehouse, lưu query version, snapshot/table partition hoặc transaction time; không cần sao chép dữ liệu nhạy cảm vào thư mục dự án.

### 5.2. Khóa dependency

Trong Python:

- Ghi version Python và package trực tiếp/phụ thuộc vào lock file.
- Dùng môi trường ảo riêng cho project.
- Pin phiên bản đã kiểm thử; không dùng phiên bản mới nhất chưa kiểm thử trong production.
- Nếu cần build lặp lại ở máy khác, lưu hash của wheel/package hoặc dùng container image theo digest.

Trong R:

- Ghi version R và package.
- Dùng renv để snapshot dependency.
- Lưu renv.lock cùng code.
- Restore environment trong quy trình setup được kiểm soát.

Một file requirements chỉ ghi package trực tiếp chưa chắc khóa toàn bộ dependency bắc cầu. Chọn cơ chế lock phù hợp với môi trường triển khai.

### 5.3. Data snapshot và checksum

Checksum giúp phát hiện file đã đổi:

\[
\text{SHA256}=\operatorname{SHA256}(\text{file bytes}).
\]

Hai file có tên và dung lượng giống nhau vẫn có thể có nội dung khác. Lưu hash, snapshot date, source reference và số dòng giúp xác nhận input của run cũ.

Checksum **không chứng minh dữ liệu đúng**; nó chỉ nhận diện chính xác một chuỗi bytes. Cần data validation và reconciliation riêng.

### 5.4. Manifest của một lần chạy

Một manifest nên có:

```json
{
  "run_id": "stable-id-derived-from-input-config-code",
  "status": "complete",
  "input": {
    "path_or_uri": "orders.csv",
    "sha256": "<computed-sha256>",
    "rows": 10
  },
  "config": {
    "as_of_date_exclusive": "2026-12-01",
    "timezone": "Asia/Ho_Chi_Minh",
    "currency": "VND",
    "sales_statuses": ["paid", "completed"]
  },
  "code_version": "1.0.0",
  "environment": {
    "python": "<runtime-version>",
    "pandas": "<package-version>"
  },
  "quality": {
    "input_rows": 10,
    "sales_orders": 8,
    "cancelled_orders": 2
  },
  "outputs": {
    "weekly_revenue.csv": "<computed-sha256>"
  }
}
```

Các giá trị trong dấu ngoặc nhọn là placeholder, không phải hash/version thật. Manifest thực phải được sinh tự động từ run. Nên phân biệt run ID (định danh input + code + config) với execution ID (mỗi lần process thực thi); một run có thể được retry nhiều lần.

### 5.5. Determinism và nguồn ngẫu nhiên

Nếu pipeline có random sampling, bootstrap, train/test split hoặc model training:

- Truyền seed rõ ràng thay vì dùng seed mặc định.
- Lưu seed trong config/manifest.
- Lưu thứ tự dữ liệu và quy tắc tie-breaking.
- Kiểm tra thư viện có dùng thuật toán nondeterministic hoặc GPU parallel không.
- Không kỳ vọng bit-for-bit giống nhau giữa mọi hệ điều hành/CPU nếu thư viện số học không bảo đảm điều đó.

Ví dụ:

```python
import numpy as np

def sample_for_review(frame, n, seed):
    if n < 0 or n > len(frame):
        raise ValueError("n must be between 0 and row count")
    rng = np.random.default_rng(seed)
    positions = rng.choice(
        len(frame), size=n, replace=False
    )
    return frame.iloc[positions].sort_index()

sample_a = sample_for_review(orders, n=3, seed=2026)
sample_b = sample_for_review(orders, n=3, seed=2026)
assert sample_a.equals(sample_b)
```

Seed giống nhau giúp tái lập lựa chọn trong cùng điều kiện và thuật toán; không bảo đảm kết quả giống nhau khi input, version hoặc thứ tự dữ liệu đổi.

### 5.6. Tách thời gian nghiệp vụ và thời gian chạy

Pipeline nên phân biệt:

- **Event time:** thời điểm nghiệp vụ xảy ra, ví dụ ngày đặt hàng.
- **Ingestion time:** thời điểm dữ liệu vào warehouse.
- **Snapshot/as-of time:** mốc dữ liệu được chốt để phân tích.
- **Execution time:** lúc job bắt đầu/chạy xong.
- **Business window:** kỳ báo cáo mà người dùng quan tâm.

Nếu dùng execution time làm cutoff nghiệp vụ, chạy lại một báo cáo tháng trước hôm nay có thể lấy thêm các bản ghi backfill và đổi kết quả mà không có giải thích. Hãy truyền snapshot/as-of explicit và lưu cả event time lẫn ingestion watermark.

## 6. Python/pandas: xây pipeline từ đầu vào đến manifest

### 6.1. Chuẩn bị môi trường và file

Ví dụ cần Python 3, pandas và NumPy. Trong project thật, tạo virtual environment và cài đúng phiên bản đã khóa theo lock file. Không cài package trong lúc job đang chạy.

Đặt CSV mẫu ở đường dẫn data/raw/orders.csv. Cấu trúc cột giống mục 3.4. Tách phần tính toán khỏi phần đọc/ghi file để có thể test bằng DataFrame trong memory.

### 6.2. Các hàm load và validate

```python
from pathlib import Path
import hashlib
import json
import logging
import os
import platform
import tempfile

import numpy as np
import pandas as pd

CODE_VERSION = "1.0.0"
SALES_STATUSES = {"paid", "completed"}
ALLOWED_CHANNELS = {"app", "web"}
REQUIRED_COLUMNS = {
    "order_id", "order_date", "channel", "status",
    "gross_amount", "discount_amount", "refund_amount",
}
AMOUNT_COLUMNS = [
    "gross_amount", "discount_amount", "refund_amount"
]

def load_orders(path):
    return pd.read_csv(
        path,
        dtype={
            "order_id": "string",
            "channel": "string",
            "status": "string",
            "order_date": "string",
        },
    )

def validate_orders(frame, as_of_date_exclusive):
    missing = REQUIRED_COLUMNS-set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if frame.empty:
        raise ValueError("Input has no rows")

    out = frame.copy()
    out["order_id"] = out["order_id"].astype("string").str.strip()
    for col in ["channel", "status"]:
        out[col] = out[col].astype("string").str.strip().str.lower()
        if out[col].isna().any() or out[col].eq("").any():
            raise ValueError(f"Null or blank value in {col}")

    if out["order_id"].duplicated().any():
        raise ValueError("Duplicate order_id at order grain")
    if not out["channel"].isin(ALLOWED_CHANNELS).all():
        raise ValueError("Unknown channel")
    if not out["status"].isin(
        SALES_STATUSES | {"cancelled"}
    ).all():
        raise ValueError("Unknown order status")

    out["order_date"] = pd.to_datetime(
        out["order_date"],
        format="%Y-%m-%d",
        errors="coerce",
    )
    if out["order_date"].isna().any():
        raise ValueError("Invalid order_date")
    cutoff = pd.Timestamp(as_of_date_exclusive)
    if (out["order_date"] >= cutoff).any():
        raise ValueError("Order date is on/after exclusive cutoff")

    for col in AMOUNT_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce")
        values = out[col].to_numpy(dtype="float64")
        if not np.isfinite(values).all():
            raise ValueError(f"Null or non-finite amount in {col}")
        if (out[col] < 0).any():
            raise ValueError(f"Negative amount in {col}")

    if (
        out["discount_amount"]+out["refund_amount"]
        > out["gross_amount"]
    ).any():
        raise ValueError("Discount plus refund exceeds gross")

    return out
```

Hàm validate **raise error khi contract fail**. Nếu muốn quarantine record, phải có chính sách rõ: lưu dòng lỗi, lý do, số lượng, owner và quyết định có được phép tiếp tục không. Không âm thầm bỏ chúng khỏi báo cáo.

### 6.3. Transform và summarize

```python
def transform_orders(validated):
    out = validated.copy()
    out["is_sale"] = out["status"].isin(SALES_STATUSES)
    out["net_revenue"] = np.where(
        out["is_sale"],
        out["gross_amount"]
        -out["discount_amount"]
        -out["refund_amount"],
        0.0,
    )
    # W-SUN means a Monday-to-Sunday period.
    out["week_start"] = (
        out["order_date"]
        .dt.to_period("W-SUN")
        .dt.start_time
        .dt.strftime("%Y-%m-%d")
    )
    return out

def summarize_orders(transformed):
    sales = transformed.loc[transformed["is_sale"]].copy()
    if sales.empty:
        raise ValueError("No eligible sales orders")

    result = (
        sales.groupby(
            ["week_start", "channel"],
            as_index=False,
            sort=True,
        )
        .agg(
            orders=("order_id", "nunique"),
            gross_revenue=("gross_amount", "sum"),
            discounts=("discount_amount", "sum"),
            refunds=("refund_amount", "sum"),
            net_revenue=("net_revenue", "sum"),
            average_order_value=("net_revenue", "mean"),
        )
        .sort_values(["week_start", "channel"])
        .reset_index(drop=True)
    )
    money_columns = [
        "gross_revenue", "discounts", "refunds",
        "net_revenue", "average_order_value",
    ]
    result[money_columns] = result[money_columns].round(2)
    return result
```

Thứ tự sort cố định giúp kết quả dễ so sánh. Nếu báo cáo cần hiển thị cả tổ hợp tuần/kênh không có order, hãy tạo calendar/channel dimension rồi left join; đừng nhầm nhóm không tồn tại với nhóm có doanh thu bằng 0.

### 6.4. Hash file và ghi output an toàn

```python
def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def atomic_write_csv(frame, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temp_name = handle.name
        frame.to_csv(temp_name, index=False, encoding="utf-8")
        os.replace(temp_name, destination)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)

def atomic_write_json(data, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temp_name = handle.name
            json.dump(
                data, handle, ensure_ascii=False,
                sort_keys=True, indent=2,
            )
            handle.write("\n")
        os.replace(temp_name, destination)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
```

`os.replace` trên cùng filesystem giúp thay file đích sau khi file tạm đã ghi xong, tránh để người đọc thấy một file CSV mới chỉ ghi một nửa. Việc ghi nhiều file không tự tạo thành một transaction; pipeline cần một **completion marker/manifest được publish cuối cùng**.

### 6.5. Định danh run và publish manifest cuối cùng

```python
def run_pipeline(input_path, output_root, as_of_date_exclusive):
    input_path = Path(input_path)
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)

    logging.info("Loading input snapshot")
    input_hash_before = sha256_file(input_path)
    raw = load_orders(input_path)
    input_hash_after = sha256_file(input_path)
    if input_hash_before != input_hash_after:
        raise RuntimeError("Input changed while pipeline was running")

    validated = validate_orders(raw, as_of_date_exclusive)
    transformed = transform_orders(validated)
    summary = summarize_orders(transformed)

    config = {
        "as_of_date_exclusive": as_of_date_exclusive,
        "timezone": "Asia/Ho_Chi_Minh",
        "currency": "VND",
        "sales_statuses": sorted(SALES_STATUSES),
        "week_rule": "Monday-Sunday",
    }
    identity = {
        "input_sha256": input_hash_after,
        "config": config,
        "code_version": CODE_VERSION,
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
    identity_bytes = json.dumps(
        identity, sort_keys=True
    ).encode("utf-8")
    run_id = hashlib.sha256(identity_bytes).hexdigest()[:16]

    run_dir = output_root/run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir/"weekly_revenue.csv"
    manifest_path = run_dir/"manifest.json"

    # Remove an old completion marker before replacing artifacts.
    if manifest_path.exists():
        manifest_path.unlink()

    atomic_write_csv(summary, csv_path)
    manifest = {
        "run_id": run_id,
        "status": "complete",
        "input": {
            "path_or_name": input_path.name,
            "sha256": input_hash_after,
            "rows": int(len(raw)),
        },
        "config": config,
        "code_version": CODE_VERSION,
        "environment": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "quality": {
            "input_rows": int(len(raw)),
            "sales_orders": int(transformed["is_sale"].sum()),
            "cancelled_orders": int(
                transformed["status"].eq("cancelled").sum()
            ),
            "net_revenue_total": float(
                transformed["net_revenue"].sum()
            ),
        },
        "outputs": {
            "weekly_revenue.csv": sha256_file(csv_path),
        },
    }
    # Publish this marker only after all output files are complete.
    atomic_write_json(manifest, manifest_path)
    logging.info("Completed run_id=%s", run_id)
    return run_id, summary, manifest
```

Run ID được tạo từ input hash, config và code/runtime version. Cùng các thành phần đó sẽ tạo cùng ID; thay đổi file hoặc config tạo ID khác. **Execution time** được ghi trong log, không đưa vào identity để một lần retry có thể nhận diện cùng run. Manifest được ghi sau CSV; consumer chỉ đọc thư mục có manifest ở trạng thái complete và checksum output đúng.

Nếu job dừng giữa chừng sau khi xóa manifest, thư mục không có completion marker và không được xem là run thành công. Khi retry, pipeline ghi lại output và publish manifest. Trong môi trường nhiều worker, cần thêm lock/atomic directory promotion để tránh hai process cùng ghi một run đồng thời.

**Lưu ý về version:** phải tăng CODE_VERSION hoặc gắn Git commit vào identity khi logic thay đổi. Nếu sửa code nhưng giữ nguyên version, run ID có thể trỏ tới hai cách tính khác nhau.

### 6.6. Entry point và cách chạy

Thêm phần cuối vào file src/pipeline.py:

```python
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--as-of-date-exclusive", required=True)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    run_pipeline(
        input_path=args.input,
        output_root=args.output_root,
        as_of_date_exclusive=args.as_of_date_exclusive,
    )
```

Ví dụ gọi từ thư mục project:

```bash
python -m src.pipeline ^
  --input data/raw/orders.csv ^
  --output-root outputs/runs ^
  --as-of-date-exclusive 2026-12-01
```

Đây là cú pháp nhiều dòng của Windows CMD; trong PowerShell có thể nhập cùng lệnh trên một dòng hoặc dùng ký tự nối dòng phù hợp. Trong production, truyền config theo version thay vì sao chép tham số qua nhiều nơi.

## 7. Kiểm thử để biết pipeline có thể chạy lại an toàn

### 7.1. Các tầng kiểm thử

| Loại kiểm thử | Phạm vi | Ví dụ |
|---|---|---|
| **Unit test** | Một hàm riêng | Tính net revenue của một order |
| **Contract test** | Schema và quy tắc đầu vào | Duplicate key, status lạ, ngày ngoài cutoff |
| **Integration test** | Các bước nối với nhau | Load → validate → transform → summarize |
| **Regression test** | Kết quả so với benchmark đã duyệt | Tổng net revenue của snapshot cố định |
| **Idempotency test** | Chạy lại cùng run | Không nhân đôi record hoặc thay đổi output |
| **Operational test** | Hành vi khi lỗi | Input thiếu, output path không ghi được, retry |

Không nên chỉ kiểm thử rằng code “chạy không báo lỗi”. Một pipeline có thể chạy thành công nhưng tính sai do denominator, timezone hoặc status mapping.

### 7.2. Unit test cho business rule

Ví dụ với pytest:

```python
import pandas as pd
import pytest

from src.pipeline import (
    load_orders,
    validate_orders,
    transform_orders,
    summarize_orders,
    run_pipeline,
)

@pytest.fixture
def orders():
    return load_orders("data/raw/orders.csv")

@pytest.fixture
def orders_csv():
    return "data/raw/orders.csv"

def sample_frame():
    return pd.DataFrame([
        ["O1","2026-11-02","app","paid",100,10,0],
        ["O2","2026-11-03","web","completed",200,0,20],
        ["O3","2026-11-04","web","cancelled",300,0,0],
    ], columns=[
        "order_id","order_date","channel","status",
        "gross_amount","discount_amount","refund_amount",
    ])

def test_net_revenue_excludes_cancelled():
    checked = validate_orders(
        sample_frame(), "2026-12-01"
    )
    transformed = transform_orders(checked)
    result = summarize_orders(transformed)
    assert int(result["orders"].sum()) == 2
    assert float(result["net_revenue"].sum()) == 270.0

def test_duplicate_order_id_fails():
    frame = sample_frame()
    frame = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="Duplicate order_id"):
        validate_orders(frame, "2026-12-01")

def test_refund_and_discount_cannot_exceed_gross():
    frame = sample_frame()
    frame.loc[0, "refund_amount"] = 95
    with pytest.raises(ValueError, match="exceeds gross"):
        validate_orders(frame, "2026-12-01")

def test_order_on_cutoff_is_rejected():
    frame = sample_frame()
    frame.loc[0, "order_date"] = "2026-12-01"
    with pytest.raises(ValueError, match="exclusive cutoff"):
        validate_orders(frame, "2026-12-01")
```

Ở ví dụ test đầu, net sales là **90 + 180 = 270**; order cancelled có gross 300 nhưng không tính. Đây là kiểm tra một business rule cụ thể, không thay thế kiểm tra tổng snapshot 10 dòng.

### 7.3. Regression test cho snapshot cố định

Với file toy ở mục 3, kết quả cần đối chiếu:

- Input rows: **10**.
- Sales orders: **8**.
- Cancelled orders: **2**.
- Net revenue: **2.960.000 VND**.
- Summary groups: **7** (tuần/kênh có ít nhất một sales order).

Có thể thêm test:

```python
def test_toy_snapshot_reconciles(orders):
    checked = validate_orders(orders, "2026-12-01")
    transformed = transform_orders(checked)
    result = summarize_orders(transformed)

    assert len(checked) == 10
    assert int(transformed["is_sale"].sum()) == 8
    assert int(transformed["status"].eq("cancelled").sum()) == 2
    assert int(result["orders"].sum()) == 8
    assert int(result["net_revenue"].sum()) == 2_960_000
    assert len(result) == 7
```

Tham số orders ở test phải được load từ fixture có checksum hoặc dựng từ dữ liệu cố định; không dùng file “latest” có thể thay đổi ngoài ý muốn.

### 7.4. Kiểm idempotency và run identity

Test logic:

1. Chạy pipeline với cùng input, config và version.
2. Lưu run ID, summary và output hash.
3. Chạy lại cùng đầu vào.
4. So run ID, số dòng, giá trị và hash output.
5. Xác minh không có thêm bản ghi trùng hoặc side effect lặp.

```python
def test_same_input_same_run_id(tmp_path, orders_csv):
    run1, summary1, manifest1 = run_pipeline(
        orders_csv, tmp_path, "2026-12-01"
    )
    run2, summary2, manifest2 = run_pipeline(
        orders_csv, tmp_path, "2026-12-01"
    )

    assert run1 == run2
    pd.testing.assert_frame_equal(summary1, summary2)
    assert (
        manifest1["outputs"]["weekly_revenue.csv"]
        == manifest2["outputs"]["weekly_revenue.csv"]
    )
```

Đây là test cho output xác định. Nếu pipeline gửi email, tạo ticket hoặc ghi vào bảng downstream, phải dùng idempotency key/outbox/deduplication cho side effect đó; run ID một mình không ngăn một email gửi hai lần.

### 7.5. Test tình huống biên

Nên kiểm:

- Input rỗng.
- Thiếu cột hoặc thêm cột không mong đợi.
- ID null/duplicate.
- Ngày sai format, ngày bằng/sau cutoff.
- Amount âm, null, vô cực hoặc không parse được.
- Refund/discount lớn hơn gross.
- Status hoặc channel mới.
- Không có sales order sau filter.
- Output directory không ghi được.
- Job bị ngắt trước khi manifest được publish.
- Input thay đổi giữa lúc đọc và lúc tính hash.

**Một lỗi nên có thông báo đủ cụ thể để xử lý**, nhưng không log thông tin nhạy cảm. Đối với dữ liệu không hợp lệ, dừng hoặc quarantine theo contract; không tự biến lỗi thành số 0.

## 8. R base: đóng gói cùng quy trình thành các hàm

### 8.1. Load và validate

Ví dụ dùng base R. Đặt file toy vào data/raw/orders.csv.

```r
CODE_VERSION <- "1.0.0"
SALES_STATUSES <- c("paid","completed")
ALLOWED_CHANNELS <- c("app","web")
AMOUNT_COLUMNS <- c(
  "gross_amount","discount_amount","refund_amount"
)

load_orders_r <- function(path) {
  read.csv(
    path,
    stringsAsFactors=FALSE,
    colClasses=c(
      order_id="character",
      order_date="character",
      channel="character",
      status="character"
    )
  )
}

validate_orders_r <- function(x,as_of_date_exclusive) {
  required <- c(
    "order_id","order_date","channel","status",
    AMOUNT_COLUMNS
  )
  missing <- setdiff(required,names(x))
  if (length(missing)>0) {
    stop(paste("Missing columns:",paste(missing,collapse=", ")))
  }
  if (nrow(x)==0) stop("Input has no rows")

  x$order_id <- trimws(as.character(x$order_id))
  x$channel <- tolower(trimws(as.character(x$channel)))
  x$status <- tolower(trimws(as.character(x$status)))

  if (anyNA(x$order_id) || any(x$order_id=="")) {
    stop("Null or blank order_id")
  }
  if (anyDuplicated(x$order_id)) {
    stop("Duplicate order_id at order grain")
  }
  if (!all(x$channel %in% ALLOWED_CHANNELS)) {
    stop("Unknown channel")
  }
  if (!all(x$status %in% c(SALES_STATUSES,"cancelled"))) {
    stop("Unknown order status")
  }

  x$order_date <- as.Date(
    x$order_date,format="%Y-%m-%d"
  )
  if (anyNA(x$order_date)) stop("Invalid order_date")
  cutoff <- as.Date(as_of_date_exclusive)
  if (any(x$order_date>=cutoff)) {
    stop("Order date is on/after exclusive cutoff")
  }

  for (col in AMOUNT_COLUMNS) {
    x[[col]] <- suppressWarnings(as.numeric(x[[col]]))
    if (anyNA(x[[col]]) || any(!is.finite(x[[col]]))) {
      stop(paste("Null or non-finite amount in",col))
    }
    if (any(x[[col]]<0)) {
      stop(paste("Negative amount in",col))
    }
  }

  if (any(
    x$discount_amount+x$refund_amount>x$gross_amount
  )) {
    stop("Discount plus refund exceeds gross")
  }
  x
}
```

### 8.2. Transform và summarize

```r
transform_orders_r <- function(x) {
  x$is_sale <- x$status %in% SALES_STATUSES
  x$net_revenue <- ifelse(
    x$is_sale,
    x$gross_amount-x$discount_amount-x$refund_amount,
    0
  )

  weekday <- as.POSIXlt(
    x$order_date,tz="UTC"
  )$wday
  days_since_monday <- (weekday+6L) %% 7L
  x$week_start <- x$order_date-days_since_monday
  x
}

summarize_orders_r <- function(x) {
  sales <- x[x$is_sale,,drop=FALSE]
  if (nrow(sales)==0) stop("No eligible sales orders")
  sales$orders <- 1L

  out <- aggregate(
    sales[c(
      "orders","gross_amount","discount_amount",
      "refund_amount","net_revenue"
    )],
    by=list(
      week_start=sales$week_start,
      channel=sales$channel
    ),
    FUN=sum
  )
  names(out)[names(out)=="gross_amount"] <- "gross_revenue"
  names(out)[names(out)=="discount_amount"] <- "discounts"
  names(out)[names(out)=="refund_amount"] <- "refunds"
  out$average_order_value <- (
    out$net_revenue/out$orders
  )
  out <- out[
    order(out$week_start,out$channel),
    ,drop=FALSE
  ]
  rownames(out) <- NULL
  out
}
```

### 8.3. Kiểm tra kết quả R

```r
orders_r <- load_orders_r("data/raw/orders.csv")
checked_r <- validate_orders_r(
  orders_r,"2026-12-01"
)
transformed_r <- transform_orders_r(checked_r)
summary_r <- summarize_orders_r(transformed_r)

stopifnot(
  nrow(checked_r)==10L,
  sum(transformed_r$is_sale)==8L,
  sum(transformed_r$status=="cancelled")==2L,
  sum(summary_r$orders)==8L,
  sum(summary_r$net_revenue)==2960000,
  nrow(summary_r)==7L
)
print(summary_r)
```

### 8.4. Publish output và manifest

R base có thể lưu manifest bằng RDS hoặc DCF. Ví dụ dưới dùng hash MD5 sẵn có trong package tools để minh họa nhận diện input/output; với yêu cầu integrity/security production, dùng SHA-256 từ công cụ được quản lý hoặc package phù hợp.

```r
run_pipeline_r <- function(
  input_path,output_root,as_of_date_exclusive
) {
  dir.create(
    output_root,recursive=TRUE,showWarnings=FALSE
  )
  input_hash <- unname(tools::md5sum(input_path))
  raw <- load_orders_r(input_path)
  checked <- validate_orders_r(
    raw,as_of_date_exclusive
  )
  transformed <- transform_orders_r(checked)
  summary <- summarize_orders_r(transformed)

  config <- list(
    as_of_date_exclusive=as_of_date_exclusive,
    timezone="Asia/Ho_Chi_Minh",
    currency="VND",
    sales_statuses=sort(SALES_STATUSES),
    week_rule="Monday-Sunday"
  )
  identity_text <- paste(
    input_hash,
    as_of_date_exclusive,
    config$timezone,
    config$currency,
    paste(config$sales_statuses,collapse=","),
    config$week_rule,
    CODE_VERSION,
    R.version.string,
    sep="|"
  )
  identity_path <- tempfile()
  writeLines(identity_text,identity_path,useBytes=TRUE)
  identity_hash <- unname(tools::md5sum(identity_path))
  unlink(identity_path)
  run_id <- substr(identity_hash,1,16)
  run_dir <- file.path(output_root,run_id)
  dir.create(
    run_dir,recursive=TRUE,showWarnings=FALSE
  )
  csv_path <- file.path(run_dir,"weekly_revenue.csv")
  manifest_path <- file.path(run_dir,"manifest.R")

  if (file.exists(manifest_path)) {
    unlink(manifest_path)
  }
  write.csv(
    summary,csv_path,
    row.names=FALSE,fileEncoding="UTF-8"
  )
  manifest <- list(
    run_id=run_id,
    status="complete",
    input_name=basename(input_path),
    input_md5=input_hash,
    input_rows=nrow(raw),
    sales_orders=sum(transformed$is_sale),
    cancelled_orders=sum(transformed$status=="cancelled"),
    net_revenue_total=sum(transformed$net_revenue),
    config=config,
    code_version=CODE_VERSION,
    r_version=R.version.string,
    output_md5=unname(tools::md5sum(csv_path))
  )
  # Write the completion manifest last.
  dput(manifest,file=manifest_path)
  invisible(list(
    run_id=run_id,
    summary=summary,
    manifest=manifest
  ))
}
```

Trong ví dụ R, run ID chỉ là composite identifier minh họa, không phải hash bảo mật của code/config. Khi chạy production, lưu Git commit, dependency lock và checksum mạnh hơn. Nếu hai process có thể cùng ghi một run, cần lock hoặc cơ chế staging/promotion. Consumer chỉ đọc run có manifest hoàn tất và checksum output khớp.

### 8.5. Kiểm tra R với stopifnot

```r
stopifnot(
  sum(summary_r$net_revenue)==2960000,
  sum(summary_r$orders)==8,
  all(summary_r$orders>0)
)

bad <- orders_r
bad$order_id[2] <- bad$order_id[1]
duplicate_fails <- try(
  validate_orders_r(bad,"2026-12-01"),
  silent=TRUE
)
stopifnot(inherits(duplicate_fails,"try-error"))
```

R base hỗ trợ assertions đơn giản. Dự án lớn có thể dùng testthat để tổ chức test fixtures, nhóm test và báo cáo rõ hơn; không cần chuyển mọi phép kiểm vào một script chạy production.

## 9. SQL: tính toán lặp lại an toàn ở tầng dữ liệu

### 9.1. Truy vấn tổng hợp xác định

Giả sử bảng nguồn có đúng một dòng cho mỗi order, và schema đã được kiểm tra. Một truy vấn PostgreSQL minh họa:

```sql
SELECT
  date_trunc('week',order_date)::date AS week_start,
  channel,
  COUNT(DISTINCT order_id) AS orders,
  SUM(gross_amount) AS gross_revenue,
  SUM(discount_amount) AS discounts,
  SUM(refund_amount) AS refunds,
  SUM(
    gross_amount-discount_amount-refund_amount
  ) AS net_revenue
FROM orders
WHERE status IN ('paid','completed')
  AND order_date < DATE '2026-12-01'
GROUP BY 1,2
ORDER BY 1,2;
```

PostgreSQL dùng tuần bắt đầu thứ Hai cho date_trunc('week', ...). Truy vấn giả định order_date là date/timestamp đã chuẩn hóa và refund thuộc cùng order/kỳ. Nếu refund đến sau, cần định nghĩa accounting event riêng thay vì trừ trực tiếp trong order snapshot.

### 9.2. Idempotent khi ghi kết quả vào bảng

Nếu kết quả được lưu vào bảng summary, cần một key ổn định, ví dụ:

```sql
-- The target has a unique key on
-- (snapshot_date, week_start, channel).
BEGIN;

DELETE FROM weekly_revenue
WHERE snapshot_date=DATE '2026-12-01';

INSERT INTO weekly_revenue (
  snapshot_date,week_start,channel,
  orders,net_revenue
)
SELECT
  DATE '2026-12-01',
  date_trunc('week',order_date)::date,
  channel,
  COUNT(DISTINCT order_id),
  SUM(gross_amount-discount_amount-refund_amount)
FROM orders
WHERE status IN ('paid','completed')
  AND order_date<DATE '2026-12-01'
GROUP BY 1,2,3;

COMMIT;
```

Xóa và nạp lại **một snapshot partition** trong cùng transaction khiến lần chạy lại không cộng dồn bản ghi của lần trước. Nếu lỗi trước COMMIT, database rollback. Cần quyền transaction phù hợp và unique constraint; không xóa toàn bảng nếu chỉ cập nhật một kỳ.

### 9.3. Kiểm tra contract bằng SQL

```sql
SELECT order_id,COUNT(*) AS rows_per_order
FROM orders
GROUP BY order_id
HAVING COUNT(*)>1;

SELECT COUNT(*) AS invalid_amount_rows
FROM orders
WHERE gross_amount<0
   OR discount_amount<0
   OR refund_amount<0
   OR discount_amount+refund_amount>gross_amount;

SELECT status,COUNT(*) AS rows
FROM orders
GROUP BY status
ORDER BY status;
```

Các query kiểm tra phải được đưa vào pipeline hoặc data quality job; chỉ chạy thủ công khi có sự cố không bảo đảm chúng luôn được thực hiện.

## 10. Lập lịch và điều phối pipeline

### 10.1. Phân biệt script và orchestrator

Script thực hiện logic của một job. Orchestrator quản lý **khi nào chạy, chạy sau bước nào, retry ra sao, lưu trạng thái và thông báo lỗi**.

| Thành phần | Ví dụ |
|---|---|
| Trigger | Mỗi ngày 06:00, hoặc khi partition nguồn sẵn sàng |
| Dependency | Chạy sau khi warehouse load hoàn tất |
| Task | Extract, validate, transform, summarize, publish |
| Schedule | Cron, Windows Task Scheduler hoặc workflow scheduler |
| State | Pending, running, success, failed, skipped |
| Retry policy | Số lần, loại lỗi được retry, backoff |
| Alert | Gửi tới owner khi run fail hoặc trễ SLA |
| Backfill | Chạy lại một khoảng ngày đã xác định |

Với job nhỏ, cron hoặc Windows Task Scheduler có thể đủ. Khi có nhiều phụ thuộc, backfill, SLA và nhiều nhóm sử dụng, dùng workflow orchestrator phù hợp với hạ tầng. **Không cần đưa một công cụ lớn vào chỉ để chạy một script đơn giản.**

### 10.2. DAG mô tả thứ tự phụ thuộc

```mermaid
flowchart LR
    A["Warehouse snapshot ready"] --> B["Validate source partition"]
    B --> C["Build clean orders"]
    C --> D["Aggregate weekly revenue"]
    D --> E["Reconcile totals"]
    E --> F["Publish dataset + manifest"]
    F --> G["Refresh dashboard"]
    F --> H["Notify report owner"]
```

Task chỉ bắt đầu khi dependency đã thành công. Nếu bước validate fail, dashboard không được refresh bằng dữ liệu cũ nhưng hiển thị ngày mới. Dashboard nên thể hiện thời điểm dữ liệu cuối cùng được publish thành công.

### 10.3. Lập lịch theo dữ liệu sẵn sàng, không chỉ theo đồng hồ

Một job chạy lúc 06:00 không có nghĩa snapshot hôm trước đã hoàn tất. Nguồn có thể:

- Đến muộn do batch upstream.
- Được backfill sau khi job đã chạy.
- Chưa hoàn tất đối soát.
- Có partition mới nhưng schema chưa tương thích.

Nên kiểm watermark hoặc trạng thái upstream trước khi chạy. Nếu dữ liệu chưa sẵn sàng, job có thể chờ trong giới hạn đã định, chuyển trạng thái delayed và báo owner. **Không đọc partition “mới nhất” mà không biết partition đó đã complete chưa.**

### 10.4. Ví dụ lịch chạy và thời hạn

Một báo cáo weekly có thể được thiết kế:

| Mốc | Quy tắc |
|---|---|
| Chủ nhật 23:59 | Kết thúc business week |
| Thứ Hai 03:00 | Nguồn warehouse dự kiến hoàn tất |
| Thứ Hai 04:00 | Kiểm watermark và source QA |
| Thứ Hai 04:15 | Chạy transform/summary |
| Thứ Hai 04:30 | Reconciliation và publish |
| Thứ Hai 05:00 | Dashboard refresh |
| Thứ Hai 06:00 | Người dùng nhận báo cáo |

Đây là lịch minh họa. Nếu upstream chưa hoàn tất, báo cáo phải giữ trạng thái cũ và nêu freshness; không giả vờ đã có số mới.

### 10.5. Idempotency ở cấp task và partition

Một job chạy lại có thể:

- Ghi đè một file output.
- Nạp lại một partition theo snapshot.
- Upsert theo khóa business.
- Tạo một run ID mới nếu input/config/code thay đổi.

Chọn cách dựa trên output contract. Với bảng summary theo snapshot, thường có thể **replace một partition trong transaction**. Với event append-only, cần event ID và deduplication key. Với side effect như gửi email, lưu notification ID để tránh gửi lặp khi retry.

### 10.6. “Exactly once” không tự nhiên có được

Hệ thống phân tán thường phải xử lý tình huống task đã ghi dữ liệu nhưng worker mất kết nối trước khi nhận ACK. Orchestrator có thể chạy lại task vì tưởng lần trước chưa hoàn tất. Vì vậy:

- Thiết kế task theo hướng **at-least-once + idempotent effect**.
- Ghi nhận run/partition/event key.
- Đặt transaction boundary.
- Publish completion marker sau khi output hoàn chỉnh.
- Dùng outbox/deduplication cho thông báo hoặc tích hợp bên ngoài.

Không khẳng định “job chạy đúng một lần” nếu không có cơ chế bảo đảm và kiểm thử tương ứng.

## 11. Dữ liệu đến muộn, backfill và thay đổi quy tắc

### 11.1. Late-arriving data

Một order có order date thuộc tuần trước nhưng được ingest sau khi báo cáo tuần đã publish. Khi đó:

- Snapshot cũ không chứa order đó.
- Snapshot mới có thể làm doanh thu kỳ trước thay đổi.
- Nếu ghi đè output mà không lưu version, người dùng không giải thích được tại sao số cũ khác số mới.

Hãy định nghĩa **late-arrival policy**:

1. Chốt watermark và grace period.
2. Xác định partition nào được mở lại.
3. Tạo version mới của output hoặc revision log.
4. Lưu số cũ, số mới và lý do thay đổi.
5. Thông báo owner/consumer nếu thay đổi vượt ngưỡng.

### 11.2. Backfill là một lần chạy có tham số riêng

Backfill không nên là sửa code tạm rồi chạy lại thủ công. Hãy truyền:

- Start date và end date (exclusive).
- Snapshot/as-of time hoặc source version.
- Config version và code version.
- Partition list.
- Chế độ dry run nếu hỗ trợ.
- Người yêu cầu và lý do backfill.

Kết quả backfill phải lưu run ID riêng và chỉ publish partition sau khi kiểm tra xong. Không chạy toàn bộ lịch sử nếu chỉ cần một tuần.

### 11.3. Khi nào cần reprocess?

| Tình huống | Cách xử lý |
|---|---|
| Nguồn đến muộn nhưng logic không đổi | Reprocess partition bị ảnh hưởng |
| Lỗi bug trong transform | Tăng code version, backfill phạm vi ảnh hưởng |
| Business definition thay đổi | Tăng metric/schema version, tạo series mới hoặc revision có thông báo |
| Dependency thay đổi | Re-run regression tests, ghi environment version |
| Source correction | Lưu snapshot/hash mới, chạy lại partition liên quan |
| Chỉ thay cách vẽ chart | Không nhất thiết reprocess raw/metric nếu dataset không đổi |

**Không ghi đè lịch sử mà không giữ provenance.** Một thay đổi định nghĩa net revenue có thể làm series cũ và mới không còn so sánh trực tiếp.

### 11.4. Quản lý version của metric và schema

Khi đổi:

- Status được tính vào doanh thu.
- Cách xử lý refund/cancel.
- Timezone và week boundary.
- Grain từ order-line sang order.
- Currency conversion.

hãy tăng version metric hoặc schema, ghi effective date và backfill policy. Dashboard phải cho người xem biết phiên bản định nghĩa nào đang được sử dụng.

### 11.5. Ví dụ revision log

```text
Metric: weekly_net_revenue
Metric version: v1 -> v2
Effective date: 2026-12-01
Reason: refund event is now attributed by refund_date
Affected partitions: 2026-W44 to 2026-W48
Old output: retained under prior run_id
New output: published under new run_id
Owner: Analytics metric owner
Review: Finance + Data Steward
```

Đây là mẫu nội dung; không phải thay đổi đã xảy ra. Khi logic đổi, người dùng cần biết **điều gì thay đổi và series nào bị ảnh hưởng**.

## 12. Retry, logging và xử lý lỗi

### 12.1. Phân loại lỗi trước khi retry

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| **Data contract/permanent** | Thiếu cột, duplicate key, amount âm | Dừng, lưu QA report, alert owner; không retry vô hạn |
| **Transient infrastructure** | Network timeout, warehouse tạm unavailable | Retry có giới hạn và backoff |
| **Permission/configuration** | Credential hết hạn, thiếu quyền | Dừng và chuyển owner/admin xử lý |
| **Code defect** | Type error, schema assumption sai | Dừng, tạo incident/issue, sửa code và test |
| **Resource exhaustion** | Memory/disk/quota | Dừng an toàn, điều chỉnh partition/resource |
| **External dependency** | API rate limit, upstream chưa xong | Respect retry-after hoặc dependency policy |

Retry không làm một lỗi dữ liệu trở nên đúng. Một file thiếu cột sẽ tiếp tục thiếu cột dù chạy lại 20 lần.

### 12.2. Exponential backoff

Với lỗi transient, số lần chờ có thể tăng theo cấp số nhân:

\[
t_k=\min(t_{\max},t_0\cdot2^k)+J_k,
\]

trong đó `t_0` là thời gian chờ đầu, `t_max` là giới hạn, `J_k` là jitter ngẫu nhiên nhỏ để nhiều job không retry cùng lúc. Cần đặt số lần tối đa, timeout tổng và deadline.

Không retry khi:

- Data contract fail.
- Authentication/permission fail mà chưa sửa.
- Code lỗi deterministic.
- Hành động bên ngoài không idempotent và không có dedup key.

### 12.3. Logging đủ dùng

Một log record nên có:

- run ID và execution ID.
- task name, status, start/end time, duration.
- input snapshot, row count và hash.
- output location/hash.
- số dòng reject/quarantine và lý do.
- exception class/message đã được làm sạch.
- code/config/environment version.
- owner hoặc alert routing key.

Không ghi mật khẩu, token, email/điện thoại hoặc raw record nhạy cảm. Log nên phục vụ điều tra mà không trở thành bản sao dữ liệu cá nhân.

### 12.4. Một mẫu logging Python

```python
import logging
import time

logger = logging.getLogger("analytics_pipeline")

def run_task(task_name, function, *args, **kwargs):
    started = time.monotonic()
    logger.info("task_started name=%s", task_name)
    try:
        result = function(*args, **kwargs)
    except Exception:
        elapsed = time.monotonic()-started
        logger.exception(
            "task_failed name=%s duration_seconds=%.3f",
            task_name, elapsed,
        )
        raise
    elapsed = time.monotonic()-started
    logger.info(
        "task_succeeded name=%s duration_seconds=%.3f",
        task_name, elapsed,
    )
    return result
```

Hàm này ghi thời lượng bằng monotonic clock, phù hợp đo duration dù đồng hồ hệ thống thay đổi. Nó không nuốt exception; lỗi được raise lại để orchestrator đánh dấu task fail và xử lý theo policy.

### 12.5. Trạng thái run rõ ràng

Một run có thể dùng trạng thái:

```text
PENDING
  -> RUNNING
      -> SUCCEEDED
      -> FAILED
      -> CANCELLED
      -> RETRY_WAIT
      -> BLOCKED
```

Chỉ trạng thái SUCCEEDED/complete mới được tiêu thụ như kết quả cuối. RETRY_WAIT không phải thành công; BLOCKED cần một dependency owner; FAILED phải có lỗi và runbook.

## 13. Monitoring: biết pipeline đang khỏe hay đang sai

### 13.1. Theo dõi cả vận hành và chất lượng dữ liệu

Một job có thể chạy thành công nhưng dữ liệu sai hoặc thiếu. Monitoring nên có:

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| **Reliability** | Success rate, failure count, retry count | Job có hoàn thành không? |
| **Freshness** | Snapshot age, ingestion watermark, last successful publish | Dữ liệu có mới đúng hạn không? |
| **Latency** | Runtime, queue wait, upstream delay | Báo cáo có kịp SLA không? |
| **Volume** | Row count, distinct key count, partition count | Số dòng có bất thường không? |
| **Quality** | Null, duplicate, invalid amount, unknown category | Dữ liệu có thỏa contract không? |
| **Reconciliation** | Tổng orders, gross/net amount so với source | Có mất hoặc nhân đôi dữ liệu không? |
| **Drift** | Channel/status mix, distribution, KPI shift | Quy trình hoặc nguồn có thay đổi không? |
| **Cost** | Compute time, memory, warehouse credits | Job có tốn tài nguyên bất thường không? |
| **Consumer** | Dashboard refresh, report delivery, downstream success | Người dùng có nhận artifact đúng không? |

### 13.2. Threshold cần có bối cảnh

Một rule “row count phải lớn hơn 0” chỉ phát hiện job rỗng; nó không phát hiện volume giảm 80%. Có thể kết hợp:

- Hard constraint: duplicate key = 0; amount âm = 0.
- Range: row count nằm trong dải dự kiến theo ngày trong tuần.
- Change threshold: volume giảm hơn ngưỡng so với baseline lịch sử.
- Freshness: watermark trước giờ publish.
- Reconciliation: tổng source và output lệch không vượt tolerance đã duyệt.

Ngưỡng phải dựa trên lịch sử, mùa vụ và rủi ro nghiệp vụ. Đừng đặt threshold quá nhạy làm alert liên tục hoặc quá rộng khiến lỗi lớn không được phát hiện.

### 13.3. Alert phải có người nhận và hành động

Một alert hữu ích nêu:

1. Job/run ID và task fail.
2. Thời điểm và snapshot bị ảnh hưởng.
3. Loại lỗi và tác động tới output.
4. Link tới log/QA report/runbook.
5. Owner nhận xử lý và thời hạn phản hồi.
6. Trạng thái báo cáo downstream: stale, blocked hay unavailable.

“Pipeline failed” không đủ nếu không ai biết phải làm gì tiếp. Cần route theo domain owner, không gửi mọi cảnh báo cho cả công ty.

### 13.4. SLO cho pipeline

Ví dụ các mục tiêu dịch vụ có thể thống nhất:

- 99% scheduled runs hoàn tất trước 06:00 trong một tháng.
- 100% published output có manifest, source hash và config version.
- Critical data-contract failures không publish output mới.
- Alert cho job trễ được gửi tới owner trong một khoảng thời gian quy định.

Các tỷ lệ trên là ví dụ để thảo luận. Chọn SLO dựa trên mức độ quan trọng, chi phí downtime và khả năng upstream.

### 13.5. Bảng run history

Một bảng lịch sử run có thể lưu:

| Trường | Ví dụ |
|---|---|
| run_id | Stable ID từ input/config/code |
| execution_id | ID của process cụ thể |
| started_at / finished_at | UTC timestamp |
| status | success / failed / retry_wait |
| source_snapshot | Partition hoặc snapshot ID |
| input_hash | SHA-256 |
| code_version | Git commit/tag |
| config_version | Version cấu hình |
| rows_in / rows_out | Số dòng |
| output_hash | Checksum |
| error_class | Loại lỗi đã phân loại |
| owner | Vai trò nhận xử lý |

Run history giúp trả lời “báo cáo này được tạo từ dữ liệu nào?” và “tại sao lần chạy trước khác lần này?”.

## 14. CI/CD và thay đổi pipeline có kiểm soát

### 14.1. Quy trình phát hành

Một thay đổi pipeline nên đi qua:

1. Developer sửa code/config và cập nhật version khi business logic đổi.
2. Pull request mô tả thay đổi, metric bị ảnh hưởng và backfill cần thiết.
3. CI cài environment đã khóa, chạy unit/contract/integration/regression tests.
4. Review data contract, security và quyền truy cập.
5. Chạy staging trên snapshot kiểm thử hoặc dữ liệu đã được kiểm soát.
6. So output với baseline/benchmark; giải thích mọi chênh lệch.
7. Approve và deploy đúng môi trường.
8. Monitor lần chạy đầu, giữ rollback version.

Không để job production tự lấy code chưa review từ nhánh phát triển.

### 14.2. Phân biệt môi trường

| Môi trường | Mục đích | Dữ liệu |
|---|---|---|
| **Development** | Phát triển hàm, thử logic | Fixture/synthetic hoặc dữ liệu đã được phép |
| **Test/CI** | Chạy test tự động | Fixture cố định, không chứa secrets |
| **Staging** | Kiểm tích hợp và hiệu năng gần production | Snapshot được phê duyệt, access giới hạn |
| **Production** | Lịch chạy và publish chính thức | Source thật theo quyền được cấp |

Không copy dữ liệu cá nhân từ production sang laptop chỉ để test nếu có fixture/ẩn danh phù hợp.

### 14.3. Khi business rule đổi

Ví dụ status mới `partially_refunded` xuất hiện:

- Data contract phải xác định status mới thuộc nhóm nào.
- Business/Finance owner duyệt cách tính net revenue.
- Test fixture có case mới.
- Metric version được cập nhật nếu định nghĩa thay đổi.
- Backfill phạm vi ảnh hưởng được xác định.
- Dashboard ghi thời điểm/version thay đổi.

Không sửa một điều kiện filter trong production rồi chờ xem số liệu thay đổi ra sao.

### 14.4. Rollback

Một rollback plan cần:

- Version trước còn artifact và dependency lock.
- Cách khôi phục config đã duyệt.
- Danh sách output/partition bị ảnh hưởng.
- Người có quyền kích hoạt.
- Cách ngăn consumer đọc output lỗi.
- Kế hoạch backfill sau khi sửa.

Rollback code không tự khôi phục dữ liệu downstream đã bị ghi sai. Cần có transaction, snapshot hoặc partition rebuild phù hợp.

## 15. Bảo mật và quản trị dữ liệu trong pipeline

### 15.1. Least privilege

Pipeline chỉ nên có quyền cần thiết:

- Đọc đúng schema/table hoặc object prefix.
- Ghi đúng output location.
- Không dùng tài khoản cá nhân làm service identity.
- Không cấp quyền xóa raw source nếu job chỉ cần đọc.
- Tách quyền dev/staging/prod.
- Xoay vòng credentials và dùng secret manager.

### 15.2. Bảo vệ thông tin nhạy cảm

- Không đưa PII vào log, filename, manifest hoặc exception message.
- Mask hoặc tokenize identifier khi không cần nhận diện trực tiếp.
- Mã hóa dữ liệu khi truyền và lưu theo policy.
- Đặt retention cho raw snapshot, log và output.
- Kiểm soát ai có thể tải file và xem dashboard.
- Audit truy cập và hành động ghi/xóa.

### 15.3. Không đưa secrets vào code/config version control

Không commit password, token, private key hoặc connection string chứa credentials. Config có thể chứa tên secret reference; runtime lấy secret từ secret manager theo identity được cấp quyền.

### 15.4. Retention và reproducibility

Giữ raw snapshot và output mãi mãi không phải lúc nào cũng hợp lệ hoặc tiết kiệm. Hãy xác định:

- Thời gian giữ theo yêu cầu pháp lý/chính sách.
- Snapshot nào cần giữ để audit.
- Cách xóa dữ liệu nhạy cảm khi hết hạn.
- Manifest nào có thể giữ lâu hơn vì không chứa PII.
- Quy trình tái tạo từ nguồn đã lưu nếu snapshot bị xóa.

**Reproducibility không phải lý do để giữ dữ liệu cá nhân vô thời hạn.** Cần cân bằng auditability, privacy, retention và chi phí.

## 16. Chuyển quy trình thủ công thành pipeline theo từng bước

### 16.1. Bước 1 — Quan sát và ghi lại quy trình hiện tại

Trước khi viết code, lập inventory:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Trigger | Báo cáo chạy khi nào và ai yêu cầu? |
| Input | File/table/API nào, snapshot nào? |
| Manual steps | Người phân tích đang làm những bước gì? |
| Business rules | Filter, join, dedupe, metric definitions |
| Decisions | Bước nào cần judgment của chuyên gia? |
| Output | Bảng, chart, dashboard, email hay file? |
| Consumer | Ai dùng kết quả và để quyết định gì? |
| Failure modes | Điều gì thường sai, ai xử lý? |
| Time/cost | Mất bao lâu, bao nhiêu người và compute? |

Đừng tự động hóa một quy trình chưa hiểu rõ. Nếu hai analyst đang áp dụng hai định nghĩa khác nhau, việc tự động hóa chỉ khiến sự khác biệt đó chạy nhanh hơn.

### 16.2. Bước 2 — Chuẩn hóa định nghĩa và đầu vào

- Chốt grain và data contract.
- Chốt cutoff, timezone, status mapping và metric version.
- Phân biệt missing, zero và not applicable.
- Xác định source of truth và cách snapshot.
- Đặt tiêu chí reconciliation và người phê duyệt.

Nếu business rule còn tranh luận, ghi rõ phần chưa quyết và giữ nó ở trạng thái manual review; không tự chọn một cách tính rồi coi là chuẩn.

### 16.3. Bước 3 — Tách logic thành hàm

Chuyển từng phép tính độc lập thành function:

- Hàm parse/validate.
- Hàm chuẩn hóa category.
- Hàm deduplicate theo key.
- Hàm tính metric.
- Hàm tổng hợp theo kỳ/segment.
- Hàm kiểm reconciliation.

Đưa I/O ra ngoài pure functions. Hàm nên nhận tham số explicit thay vì đọc biến global hoặc đọc ngày hiện tại.

### 16.4. Bước 4 — Tạo benchmark và test

Chọn một hoặc nhiều snapshot đã được review:

1. Lưu input snapshot/checksum.
2. Lưu kết quả đã được business owner duyệt.
3. Viết assertions cho row count, key uniqueness, totals và metric values.
4. Thêm edge cases.
5. Chạy test sau mỗi thay đổi code/config.

Benchmark phải có người xác nhận. Không dùng output của chính code mới làm “expected result” nếu chưa đối chiếu độc lập.

### 16.5. Bước 5 — Thêm provenance và output contract

Tạo run ID, manifest, log và output schema. Xác định:

- Output lưu ở đâu và ai được đọc?
- Output có immutable hay có thể thay thế?
- Consumer nhận thông báo khi nào?
- Có completion marker không?
- Cách phát hiện output đã bị sửa?
- Giữ lịch sử trong bao lâu?

### 16.6. Bước 6 — Chạy song song với quy trình cũ

Trong một khoảng thời gian:

- Chạy pipeline tự động.
- Tính báo cáo thủ công theo cách hiện tại.
- So sánh các số chính và các dòng bất thường.
- Điều tra chênh lệch thay vì sửa để hai bảng giống nhau.
- Ghi nhận lỗi, thời gian và chi phí vận hành.

Khi đạt tiêu chí nghiệm thu, business owner mới chấp thuận chuyển consumer sang output tự động. Giữ một phương án quay lại trong thời gian đầu.

### 16.7. Bước 7 — Tự động hóa lịch và thông báo

Chỉ sau khi logic và data contract ổn định mới thêm scheduler/orchestrator:

- Trigger và dependency.
- Timeout, retry và backoff.
- State và completion marker.
- Alert route và runbook.
- Backfill/reprocess.
- Monitoring và SLO.

### 16.8. Bước 8 — Vận hành và cải tiến

Định kỳ xem:

- Job có còn chạy đúng SLA?
- Volume/schema có drift?
- Metric definition có thay đổi?
- Chi phí compute và maintenance có tăng?
- Có thể xóa bước hoặc artifact cũ?
- Người owner còn đúng vai trò?
- Có cần version mới hoặc deprecate pipeline?

**Tự động hóa là một sản phẩm cần bảo trì**, không phải script viết một lần rồi bỏ quên.

### 16.9. Tiêu chí nghiệm thu một pipeline mới

Một pipeline có thể được coi là sẵn sàng khi:

- Tái tạo được benchmark từ snapshot đã khóa.
- Contract fail thì job dừng và báo lỗi rõ.
- Chạy lại cùng input/config/code không tạo duplicate.
- Output chỉ được publish khi mọi bước cần thiết thành công.
- Manifest lưu input hash, config, code và environment version.
- Có test unit/integration/regression phù hợp.
- Có logging, monitoring, alert owner và runbook.
- Có quyền truy cập tối thiểu và không lộ secrets/PII.
- Có cách backfill, rollback và xử lý late-arriving data.
- Consumer hiểu freshness, metric definition và trạng thái output.

## 17. Tài liệu bàn giao và runbook

### 17.1. README của pipeline

README nên trả lời:

1. Pipeline giải quyết câu hỏi kinh doanh nào?
2. Ai là business owner, technical owner và support contact?
3. Input source, grain, schema và snapshot rule là gì?
4. Metric/business rules ở version nào?
5. Cách setup environment và restore dependencies?
6. Cách chạy local, test, staging và production?
7. Output ở đâu, manifest có cấu trúc gì?
8. Lịch chạy, deadline và freshness SLA?
9. Backfill và rerun thế nào?
10. Những cảnh báo, giới hạn và privacy constraints nào?

### 17.2. Runbook khi job thất bại

```text
Pipeline: weekly_net_revenue
Owner: Analytics Engineering / Data Analyst on-call
Business owner: Finance reporting owner

1. Find the failed run_id and execution_id.
2. Check the failed task and error_class.
3. Confirm source snapshot and upstream watermark.
4. Check manifest: absent means run is not published.
5. For contract errors, stop and contact data owner.
6. For transient errors, retry within approved retry policy.
7. For code/config errors, open an issue and deploy a tested version.
8. Validate row counts, net revenue and output checksum.
9. Publish only after QA passes.
10. Notify consumers if the report is stale or revised.
11. Record incident, cause, fix and affected snapshots.
```

Runbook phải chứa liên hệ/đường dẫn thực tế khi triển khai. Không ghi credential, token hoặc thông tin cá nhân vào tài liệu này.

### 17.3. Decision log

Một decision log lưu:

- Ai phê duyệt business rule hoặc schema change?
- Lý do thay đổi.
- Effective date.
- Pipeline/metric version bị ảnh hưởng.
- Snapshot và partition cần backfill.
- Kết quả kiểm thử và reviewer.
- Consumer đã được thông báo chưa?

Decision log giúp người phân tích sau này hiểu tại sao số liệu lịch sử thay đổi.

### 17.4. Ownership không thể chỉ thuộc analyst viết code

| Vai trò | Trách nhiệm lâu dài |
|---|---|
| Business owner | Định nghĩa metric, phê duyệt thay đổi và chấp nhận output |
| Data owner/steward | Source contract, quality, access và lineage |
| Analytics owner | Logic phân tích, test, metric version và diễn giải |
| Platform/engineering | Runtime, scheduler, deployment, reliability |
| Consumer/dashboard owner | Refresh, display freshness và xử lý downstream |

Một pipeline quan trọng cần người thay thế, không phụ thuộc vào một cá nhân duy nhất biết cách chạy thủ công.

## 18. Sai lầm thường gặp khi tái lập và tự động hóa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ lưu code, không lưu input snapshot | Không dựng lại được kết quả cũ | Lưu source reference, snapshot và checksum |
| Dùng file “latest” | Cùng lệnh nhưng dữ liệu khác | Chọn partition/snapshot explicit |
| Dùng ngày hiện tại ngầm định | Backfill không tái lập | Truyền as-of và business window |
| Không khóa dependency | Môi trường mới cho kết quả khác hoặc lỗi | Lock package/runtime |
| Chạy cell notebook tùy ý | Dùng state cũ trong memory | Chuyển logic định kỳ thành module/script |
| Hàm làm quá nhiều việc | Khó test và tái sử dụng | Tách pure function và I/O |
| Không có data contract | Schema drift lọt qua | Validate cột, grain, type và domain |
| Drop lỗi âm thầm | Mất dữ liệu mà không ai biết | Fail/quarantine có lý do và owner |
| Null bị thay bằng 0 | Sai metric | Phân biệt unknown, zero, not applicable |
| Đếm event thay vì entity | Nhân đôi KPI | Khóa grain và deduplicate |
| Không ghi timezone/week boundary | Số theo kỳ khác nhau | Chốt timezone/calendar |
| Dùng random seed mặc định | Kết quả lấy mẫu thay đổi | Truyền và lưu seed |
| Sort không ổn định | Output khác thứ tự | Stable sort và tie-break |
| Retry mọi loại lỗi | Tốn tài nguyên, che lỗi gốc | Phân loại transient/permanent |
| Không idempotent | Retry nhân đôi dữ liệu hoặc email | Run key, upsert/transaction/outbox |
| Ghi output trực tiếp | File dở dang được đọc | Staging, atomic write, completion marker |
| Manifest được ghi trước dữ liệu | Run báo complete khi output chưa xong | Publish marker cuối cùng |
| Không hash output | Không phát hiện artifact bị đổi | Lưu checksum và verify khi đọc |
| Chỉ test happy path | Lỗi biên vào production | Test duplicate, null, cutoff, no data |
| Benchmark không được duyệt | So code với một đáp án sai | Independent review và version benchmark |
| Job chạy đúng lịch nhưng upstream chưa xong | Báo cáo stale/incomplete | Check watermark/dependency |
| Backfill không có phạm vi | Ghi đè hoặc xử lý quá nhiều dữ liệu | Partition/date range explicit |
| Không version metric | Series lịch sử đổi nghĩa | Metric version/effective date |
| Log toàn bộ raw row | Lộ PII/secrets | Log metadata, mask và access control |
| Không có owner alert | Lỗi không được xử lý | Route theo domain, deadline và runbook |
| Chỉ đo success/failure | Không phát hiện drift | Freshness, volume, quality, reconciliation |
| Không có rollback | Khó phục hồi output sai | Versioned artifacts và partition rebuild |
| Đưa scheduler vào quá sớm | Tự động hóa quy trình chưa ổn định | Chuẩn hóa/test logic trước |
| Coi automation là “set and forget” | Rule/schema lỗi theo thời gian | Monitoring và periodic review |
| Giữ dữ liệu vô thời hạn để tái lập | Vi phạm retention/privacy | Policy snapshot, retention và deletion |
| Không thông báo consumer khi backfill | Người dùng so các series khác version | Revision log và freshness label |

### 18.1. Câu hỏi kiểm tra trước khi bật lịch

1. Nếu job chạy hai lần, điều gì xảy ra với output và side effect?
2. Nếu upstream trễ, pipeline dừng hay đọc dữ liệu chưa hoàn tất?
3. Nếu schema đổi, ai nhận alert?
4. Nếu job fail sau khi ghi CSV, consumer có thể đọc nhầm không?
5. Nếu chạy lại snapshot tháng trước, có thể chỉ định chính xác input và config không?
6. Nếu owner nghỉ, ai có thể xử lý?
7. Nếu metric definition đổi, làm sao phân biệt series cũ và mới?

Nếu chưa trả lời được, pipeline chưa sẵn sàng chạy không giám sát.

## 19. Bài tập tự luyện

Các bài 1–20 dùng cùng bộ dữ liệu order giả định ở mục 3.4 khi đề không nêu bộ dữ liệu khác. Hãy tự giải trước khi xem đáp án ở mục 20.

### Bài 1 — Phân biệt khái niệm

Giải thích sự khác nhau giữa reproducibility, repeatability, rerun, idempotency và automation. Cho một ví dụ về script tự động nhưng không reproducible.

### Bài 2 — Vẽ pipeline

Một báo cáo tuần cần tải dữ liệu, kiểm schema, tính net revenue, tổng hợp theo channel, kiểm tổng và publish. Hãy sắp xếp thành các task, ghi input/output mỗi task và vẽ dependency.

### Bài 3 — Xác định grain

Một file có 3 dòng cho order A vì order có 3 sản phẩm. Nếu COUNT(*) được dùng làm số order thì sai thế nào? Nêu khóa phù hợp và cách tính order count.

### Bài 4 — Kiểm data contract

Một input có duplicate order_id, channel mới `partner`, refund âm và order_date bằng cutoff exclusive. Mỗi trường hợp nên xử lý thế nào? Có nên tự xóa các dòng đó không?

### Bài 5 — Tính net revenue

Tính net revenue cho O001, O005, O008 và tổng 8 sales orders. Hai order cancelled có được tính không?

### Bài 6 — Đối chiếu summary

Nêu số order và net revenue của từng tuần/kênh. Vì sao summary có 7 nhóm thay vì 8 nhóm của lưới 4 tuần × 2 kênh?

### Bài 7 — Pure function và side effect

Phân loại load file, validate DataFrame, tính net revenue, ghi CSV, gửi email và tạo manifest. Bước nào nên là pure function? Bước nào có side effect?

### Bài 8 — Tham số ngầm định

Một script dùng ngày hiện tại làm cutoff và tự đọc file mới nhất trong thư mục. Vì sao chạy lại tháng trước có thể cho kết quả khác? Hãy sửa interface của hàm.

### Bài 9 — Manifest

Liệt kê ít nhất tám trường cần lưu trong manifest để tái lập một kết quả và giải thích mỗi trường giúp kiểm tra điều gì.

### Bài 10 — Checksum

Hai file cùng tên và kích thước nhưng checksum khác nhau. Điều đó nói lên gì? Checksum có chứng minh file đúng nghiệp vụ không?

### Bài 11 — Unit test

Với ba order: paid 100−10−0; completed 200−0−20; cancelled 300−0−0. Tính net sales và viết hai assertions quan trọng.

### Bài 12 — Test lỗi

Viết test để xác nhận pipeline dừng khi order_id bị duplicate và khi discount + refund vượt gross. Tại sao test happy path là chưa đủ?

### Bài 13 — Idempotency

Chạy cùng input/config/code hai lần. Kỳ vọng run ID, summary và output hash ra sao? Nếu pipeline gửi email thì cần bổ sung cơ chế nào?

### Bài 14 — Phân loại lỗi và retry

Phân loại các tình huống: warehouse timeout, thiếu cột, credential hết hạn, bug TypeError và API rate limit. Trường hợp nào retry, trường hợp nào phải dừng?

### Bài 15 — Lịch chạy và watermark

Job được lên lịch 06:00 nhưng warehouse partition chưa complete. Hãy mô tả hành vi đúng của orchestrator và trạng thái báo cáo.

### Bài 16 — Late arrival và backfill

Một order ngày 28/11 đến warehouse ngày 02/12 sau khi báo cáo tháng 11 đã publish. Hãy mô tả cách reprocess, version output và thông báo consumer.

### Bài 17 — SQL rerun

Vì sao INSERT append vào bảng weekly summary mỗi lần chạy có thể nhân đôi dữ liệu? Đề xuất cách thay một snapshot partition an toàn.

### Bài 18 — Bảo mật

Một analyst ghi token API và email khách hàng vào log để dễ debug. Nêu rủi ro và cách thay thế.

### Bài 19 — CI/CD

Một thay đổi business rule từ status `completed` sang thêm `partially_refunded` cần qua những bước review/test/deploy nào? Khi nào phải backfill?

### Bài 20 — Bàn giao pipeline

Viết checklist ngắn cho README/runbook của một pipeline được lên lịch hằng tuần. Phải có owner, input, config, output, freshness, lỗi, rerun, backfill và rollback.

## 20. Đáp án và cách tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm</summary>

**Bài 1 — Khái niệm.**

- **Reproducibility:** người khác có cùng input, code, config và environment tái tạo được kết quả.
- **Repeatability:** cùng quy trình chạy lại trong điều kiện xác định cho kết quả nhất quán.
- **Rerun:** hành động thực thi pipeline lần nữa.
- **Idempotency:** retry cùng thao tác không tạo thêm tác động ngoài ý muốn.
- **Automation:** hệ thống tự thực hiện theo schedule/event.

Ví dụ script tự động nhưng không reproducible: mỗi đêm đọc file mới nhất trong folder và dùng ngày hiện tại làm cutoff; không lưu snapshot/hash/config/version. Script chạy tự động nhưng không thể dựng lại chính xác kết quả tháng trước.

**Bài 2 — Pipeline.**

1. Extract: source snapshot → raw dataset.
2. Validate: raw dataset → QA status/report.
3. Transform: raw + config → clean orders.
4. Analyze: clean orders → weekly/channel summary.
5. Reconcile: summary + source totals → PASS/FAIL.
6. Publish: summary + manifest → output complete.

Task publish chỉ chạy sau khi reconcile PASS. Dashboard/notification chạy sau manifest.

**Bài 3 — Grain.** COUNT(*) cho 3 dòng order A sẽ đếm 3 order trong khi thực tế chỉ có 1 order. Grain nguồn là order line; key dòng có thể là (order_id, line_id). Số order phải dùng COUNT(DISTINCT order_id) hoặc aggregate về order grain trước.

**Bài 4 — Contract.**

- Duplicate order ID: dừng hoặc quarantine theo policy, kiểm nguồn; không tự xóa một dòng vì chưa biết dòng nào đúng.
- Channel mới: fail/hold hoặc quarantine cho tới khi owner duyệt category và cập nhật contract.
- Refund âm: fail vì vi phạm rule; kiểm nguồn.
- Ngày bằng cutoff exclusive: không thuộc snapshot theo định nghĩa; nếu record đúng kỳ sau thì đưa vào run tương ứng, không lén kéo vào kỳ trước.

Không xóa dòng âm thầm; mọi reject phải có reason/count/owner.

**Bài 5 — Net revenue.**

- O001: 500.000−20.000−0 = **480.000 VND**.
- O005: 700.000−50.000−100.000 = **550.000 VND**.
- O008: 550.000−50.000−50.000 = **450.000 VND**.
- Tổng 8 sales orders: **2.960.000 VND**.

O004 và O010 cancelled nên bị loại khỏi sales theo business rule toy.

**Bài 6 — Summary.**

| Week start | Channel | Orders | Net revenue |
|---|---|---:|---:|
| 2026-11-02 | app | 2 | 670.000 |
| 2026-11-02 | web | 1 | 350.000 |
| 2026-11-09 | app | 1 | 550.000 |
| 2026-11-09 | web | 1 | 400.000 |
| 2026-11-16 | app | 1 | 300.000 |
| 2026-11-16 | web | 1 | 450.000 |
| 2026-11-23 | app | 1 | 240.000 |

Có 7 nhóm vì tuần cuối không có web sales order hợp lệ; O010 là web nhưng cancelled, nên bị loại. Không tạo nhóm zero một cách tự động.

**Bài 7 — Pure function/side effect.**

- Load file: I/O, side effect.
- Validate DataFrame: nên là pure function, trả lỗi hoặc dữ liệu đã xác thực.
- Tính net revenue: pure function.
- Ghi CSV: I/O, side effect.
- Gửi email: external side effect, cần dedup/idempotency key.
- Tạo manifest: nếu chỉ build object từ input thì pure; ghi manifest ra disk là side effect.

**Bài 8 — Tham số ngầm định.** Ngày hiện tại và file latest thay đổi giữa các lần chạy; dữ liệu đến muộn hoặc file được thay thế làm output thay đổi. Hàm nên nhận rõ input snapshot/path/version, hash, start/end date hoặc as-of cutoff, timezone và config version. Không resolve latest một cách ngầm định.

**Bài 9 — Manifest.** Tối thiểu: run ID, execution ID, input URI/snapshot, input hash, input row count, code commit/version, config/version, runtime/dependency versions, parameters/cutoff/seed, output URI/hash, row counts/QA summary, status, started/finished time và owner. Các trường này lần lượt giúp nhận diện đầu vào, logic, môi trường, tham số, artifact và tình trạng thực thi.

**Bài 10 — Checksum.** File bytes khác nhau; tên và size không đủ để chứng minh nội dung giống. Checksum không chứng minh amount, status hoặc business rule đúng; cần validation, reconciliation và review độc lập.

**Bài 11 — Unit test.**

- Paid: 100−10−0 = 90.
- Completed: 200−0−20 = 180.
- Cancelled: không tính sales.
- Net sales = **270**.

Assertions có thể là `orders == 2` và `net_revenue == 270`; thêm kiểm tra cancelled bị loại và không có duplicate key.

**Bài 12 — Test lỗi.**

```python
def test_duplicate_fails(frame):
    duplicate = pd.concat(
        [frame,frame.iloc[[0]]],
        ignore_index=True,
    )
    with pytest.raises(ValueError,match="Duplicate order_id"):
        validate_orders(duplicate,"2026-12-01")

def test_amount_constraint_fails(frame):
    invalid = frame.copy()
    invalid.loc[0,"discount_amount"] = 80
    invalid.loc[0,"refund_amount"] = 30
    with pytest.raises(ValueError,match="exceeds gross"):
        validate_orders(invalid,"2026-12-01")
```

Happy path không kiểm các input xấu hoặc tình huống biên; lỗi có thể lọt vào production dù dữ liệu mẫu bình thường chạy được.

**Bài 13 — Idempotency.** Với cùng input hash, config, code/runtime version, run ID nên giống nhau; summary và output hash phải giống. Nếu gửi email, dùng notification ID/outbox keyed by run ID + recipient + message version; kiểm tra đã gửi trước khi gửi lại. Không dựa vào retry behavior của scheduler.

**Bài 14 — Retry.**

- Warehouse timeout: lỗi transient, retry có giới hạn/backoff.
- Thiếu cột: lỗi contract/permanent, dừng và báo source owner.
- Credential hết hạn: dừng, cấp/rotate credential; không retry vô hạn.
- TypeError: code defect, dừng, sửa code và test.
- API rate limit: tôn trọng Retry-After/backoff; retry theo policy của API.

**Bài 15 — Watermark.** Orchestrator kiểm trạng thái upstream, chờ trong deadline cho phép. Nếu vẫn chưa complete, đánh dấu delayed/blocked, alert owner và giữ output thành công trước đó với nhãn stale/as-of cũ. Không publish partition chưa hoàn tất.

**Bài 16 — Late arrival.** Lưu source snapshot mới/hash mới; xác định partition tháng 11 bị ảnh hưởng; tạo run/version mới, reprocess partition, kiểm reconciliation, giữ output cũ và manifest cũ, publish revision mới sau QA. Thông báo consumer về thay đổi, ngày snapshot và metric version; không âm thầm ghi đè.

**Bài 17 — SQL rerun.** Append sẽ chèn lại cùng các tuần/kênh mỗi lần chạy, nhân đôi số liệu. Dùng khóa snapshot_date + week_start + channel; trong transaction xóa partition snapshot đó rồi insert lại hoặc upsert có xử lý stale rows. Commit sau khi kiểm tra; rollback nếu lỗi.

**Bài 18 — Bảo mật.** Token có thể bị dùng để truy cập hệ thống; email khách hàng là PII. Không ghi chúng vào log. Thay bằng request ID, masked identifier, secret reference và error class; lưu token trong secret manager, cấp least privilege, redact log và audit access.

**Bài 19 — CI/CD.** Business/Finance owner xác định nghĩa status mới; cập nhật data contract, metric version và test fixture; chạy unit/contract/regression/integration tests; review impact; chạy staging và so kết quả; approve deploy; monitor. Backfill nếu định nghĩa mới làm thay đổi output của kỳ cũ hoặc cần tính lại partition đã publish. Lưu revision log và thông báo consumer.

**Bài 20 — Bàn giao.** README/runbook nên có:

- Mục đích, câu hỏi kinh doanh, business owner và technical owner.
- Source, snapshot, schema, grain, contract và config.
- Runtime/dependencies/lock file và cách setup.
- Lệnh chạy, lịch, dependency và output path.
- Manifest/run ID/checksum và cách xác nhận publish.
- Freshness/SLO, monitoring và alert owner.
- Phân loại lỗi, retry policy và runbook.
- Rerun/idempotency, backfill/late-arrival và revision policy.
- Quyền truy cập, secrets, privacy và retention.
- Rollback, version cũ, decision log và contact thay thế.

</details>

## Checklist trước khi bật một pipeline định kỳ

### A. Logic và dữ liệu

- [ ] Câu hỏi kinh doanh, consumer và quyết định được ghi rõ.
- [ ] Grain và key của mỗi bảng được định nghĩa.
- [ ] Data contract có schema, type, domain, null, duplicate và range checks.
- [ ] Business rules, metric definition, timezone và cutoff được version hóa.
- [ ] Snapshot/source reference và checksum được lưu.
- [ ] Late-arriving data và backfill policy được xác định.
- [ ] Reconciliation có benchmark đã được owner duyệt.
- [ ] Unknown/missing không bị tự thay bằng zero.

### B. Code và môi trường

- [ ] Logic được tách thành hàm có input/output rõ.
- [ ] Pure calculation tách khỏi I/O và side effects.
- [ ] Không phụ thuộc trạng thái notebook hoặc biến global.
- [ ] Config và parameters được truyền explicit.
- [ ] Runtime/package versions được khóa.
- [ ] Random seed và nondeterminism được xử lý khi cần.
- [ ] Code version/Git commit được ghi trong manifest.

### C. Tái lập và publish

- [ ] Run ID phản ánh input, config và code/environment version.
- [ ] Execution ID phân biệt các lần process retry.
- [ ] Output sort/schema/format ổn định.
- [ ] Ghi file qua staging/atomic replacement hoặc transaction.
- [ ] Completion marker/manifest được publish cuối cùng.
- [ ] Consumer chỉ đọc run complete và verify output hash.
- [ ] Rerun cùng input không tạo duplicate hoặc side effect lặp.
- [ ] Output cũ được giữ hoặc version hóa theo retention policy.

### D. Kiểm thử và vận hành

- [ ] Unit, contract, integration và regression tests phù hợp.
- [ ] Có test duplicate, null, cutoff, invalid amount, empty input.
- [ ] Có test idempotency và failure recovery.
- [ ] Scheduler chờ upstream watermark.
- [ ] Retry chỉ áp dụng cho lỗi transient; có backoff/limit.
- [ ] Logging có run ID, task, duration, status và error class.
- [ ] Monitoring có success, freshness, volume, quality, reconciliation và cost.
- [ ] Alert có owner, deadline, link runbook và downstream status.
- [ ] Có SLO và cách xử lý stale report.

### E. Bảo mật và bàn giao

- [ ] Least privilege cho source, output và service identity.
- [ ] Secrets nằm trong secret manager, không nằm trong code/log.
- [ ] PII được hạn chế/mask; retention/deletion được xác định.
- [ ] README có setup, config, lệnh chạy và output.
- [ ] Runbook có retry, rerun, backfill, rollback và escalation.
- [ ] Có business owner, technical owner và người thay thế.
- [ ] Có review/approval trước production deployment.
- [ ] Có revision log khi metric/schema/business rule thay đổi.

### F. Đối soát bộ dữ liệu học tập

- [ ] Input có **10 orders** và grain là một dòng mỗi order.
- [ ] **8 sales orders** (paid/completed), **2 cancelled orders**.
- [ ] O001 **480.000 VND**, O005 **550.000 VND**, O008 **450.000 VND** net revenue.
- [ ] Tổng net revenue **2.960.000 VND**.
- [ ] Summary có **7 nhóm tuần/kênh**.
- [ ] Các giá trị theo nhóm là 670.000, 350.000, 550.000, 400.000, 300.000, 450.000 và 240.000 VND.
- [ ] Cutoff exclusive là **2026-12-01**; tuần bắt đầu thứ Hai.
- [ ] Các số liệu và mã ví dụ đều là **dữ liệu giả định**.
- [ ] Bài đã hoàn tất viết Knowledge STEP 4; **chưa thực hiện Content QA STEP 6**.

## Ghi nhớ

**Một pipeline có thể chạy lại không chỉ là một script được đặt lịch.** Nó cần đầu vào có thể nhận diện, data contract rõ ràng, code và dependency có version, tham số explicit, hàm có trách nhiệm riêng, kiểm thử, output idempotent và provenance đủ để giải thích mỗi lần chạy. Trong ví dụ học tập, mười order tạo ra **tám sales orders**, hai order cancelled và **2.960.000 VND net revenue** theo quy tắc đã định nghĩa. SQL, Python/pandas và R đều có thể tái tạo kết quả này khi cùng snapshot, cutoff và metric rules. Khi tự động hóa, cần kiểm upstream watermark, late-arriving data, retry, atomic publish, manifest, monitoring, access control và runbook. Nếu pipeline thất bại, output chưa có completion marker không được coi là kết quả mới; nếu business rule đổi, phải version hóa và ghi revision/backfill. Trong **DATA_ANALYTICS**, khả năng tái lập giúp người khác kiểm tra, cập nhật và tin cậy kết quả; tự động hóa giúp thực thi đều đặn, nhưng **chỉ data quality, provenance và decision rules mới khiến kết quả đáng dùng**.


