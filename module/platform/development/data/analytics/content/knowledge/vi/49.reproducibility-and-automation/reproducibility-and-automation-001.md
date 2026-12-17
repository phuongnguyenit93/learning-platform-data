# Tổ chức dự án với dữ liệu gốc, dữ liệu xử lý, mã và đầu ra

Một analyst gửi cho đồng nghiệp một biểu đồ conversion và nói: “Chạy lại notebook là ra đúng kết quả”. Nhưng notebook phụ thuộc vào một file CSV nằm trên máy cá nhân, một bảng nguồn đã bị cập nhật, một biến môi trường chưa ghi lại, và một đoạn SQL được copy từ chat. Người khác mở notebook có thể không tìm được dữ liệu, hoặc chạy được nhưng nhận ra một con số khác. Khi đó kết quả **không thể tái lập**, dù biểu đồ ban đầu trông hợp lý.

Một dự án phân tích có thể tái lập cần cho người khác biết **dữ liệu nào đã được dùng, dữ liệu đi qua những bước nào, mã và cấu hình phiên bản nào đã tạo ra kết quả, môi trường chạy ra sao, và đầu ra nào tương ứng với lần chạy đó**. Cách tổ chức thư mục là nền tảng để giữ các thông tin ấy cùng nhau.

Bài **“Tổ chức dự án với dữ liệu gốc, dữ liệu xử lý, mã và đầu ra”** thuộc chương **Tái lập và tự động hóa** của học phần **DATA_ANALYTICS**. Học phần hướng dẫn chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào cấu trúc dự án, phân lớp dữ liệu, quản lý mã và cấu hình, lưu dấu nguồn gốc, kiểm soát môi trường, và tổ chức đầu ra để kết quả có thể được kiểm tra, chạy lại và bàn giao.

**Tình huống và tên bảng, số liệu, đường dẫn, mã dự án trong bài là ví dụ hư cấu phục vụ học tập.** Chúng không phải dữ liệu, cấu trúc kho mã, chính sách lưu trữ hay quy trình nội bộ đã được xác minh của Rental App. Các ví dụ độc lập được ghi rõ; không cộng dữ liệu giữa những ví dụ khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tái lập phân tích là gì và phân biệt với việc chỉ lưu một notebook.
2. Thiết kế cấu trúc thư mục cho dự án phân tích dữ liệu.
3. Phân biệt dữ liệu **raw**, **intermediate/staging**, **processed/curated**, **features** và **outputs**.
4. Giữ dữ liệu gốc bất biến và ghi lại provenance, snapshot time, schema và nguồn.
5. Tạo manifest cho dataset gồm row count, checksum, phiên bản và điều kiện truy cập.
6. Đặt tên file, thư mục và partition nhất quán.
7. Tách code, config, dữ liệu, tài liệu, logs và kết quả.
8. Dùng relative paths và project root để tránh phụ thuộc máy cá nhân.
9. Tách logic tái sử dụng khỏi notebook khám phá.
10. Khóa dependencies và ghi môi trường Python/R.
11. Kiểm soát randomness, timezone, locale và thứ tự dữ liệu để giảm sai khác.
12. Thiết kế pipeline có thứ tự, đầu vào/đầu ra và dependency rõ ràng.
13. Viết bước xử lý idempotent và tránh ghi đè kết quả chưa hoàn tất.
14. Kiểm tra schema, uniqueness, missingness, range và reconciliation.
15. Quản lý version code riêng với version dữ liệu và version metric.
16. Chọn Git, Git LFS, DVC hoặc object storage phù hợp loại tài sản.
17. Ghi run ID, parameters, source snapshot và output manifest.
18. Lưu log, trạng thái chạy, lỗi và thông tin quan sát pipeline.
19. Tự động hóa bằng CLI, scheduler hoặc CI khi phù hợp.
20. Bảo vệ PII, credentials, secrets và quyền truy cập.
21. Thiết kế backup, retention và quy trình phục hồi.
22. Viết README, data dictionary, runbook và hướng dẫn bàn giao.
23. Tạo báo cáo/biểu đồ có thể truy về dataset và code đã tạo ra chúng.
24. Đánh giá những lỗi tổ chức khiến phân tích không tái lập.
25. Hoàn thành bài tập và tự đối chiếu kết quả.

## 2. Tái lập phân tích có nghĩa gì?

Một kết quả tái lập được là kết quả mà người đủ quyền truy cập có thể **lần theo dữ liệu, mã, cấu hình và môi trường**, sau đó chạy lại quy trình và thu được kết quả phù hợp với tiêu chí đã công bố.

Không phải mọi lần chạy đều phải tạo file byte-for-byte giống nhau. Một mô hình có GPU, thuật toán song song hoặc nguồn dữ liệu cập nhật có thể có khác biệt nhỏ. Điều quan trọng là dự án quy định **mức tái lập cần đạt**, giải thích nguồn sai khác và kiểm soát những phần có thể kiểm soát.

### 2.1. Năm lớp của tính tái lập

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Data reproducibility** | Dữ liệu nào đã được dùng? | Snapshot, source, checksum, filters |
| **Code reproducibility** | Mã nào đã biến đổi dữ liệu? | Git commit, SQL, script version |
| **Environment reproducibility** | Chạy bằng môi trường nào? | Python version, lockfile, packages |
| **Parameter reproducibility** | Những lựa chọn nào đã được đặt? | Date range, timezone, seed, thresholds |
| **Result reproducibility** | Đầu ra nào được tạo và kiểm thế nào? | Run ID, output manifest, validation |

Một README nói “cài pandas rồi chạy notebook” mới chỉ là khởi đầu. Nếu không biết **CSV nào, phiên bản nào và thời điểm chốt nào**, người khác vẫn không thể tái tạo kết quả.

### 2.2. Tái lập khác với tự động hóa

- **Tái lập (reproducibility):** có thể chạy lại và hiểu kết quả được tạo ra thế nào.
- **Tự động hóa (automation):** hệ thống tự chạy một số bước theo lịch hoặc sự kiện.
- **Orchestration:** điều phối thứ tự, dependency, retry và trạng thái giữa nhiều bước.
- **Monitoring:** quan sát việc chạy, chất lượng dữ liệu, freshness và lỗi.

Một notebook chạy thủ công có thể tái lập tốt. Một scheduler chạy mỗi giờ có thể tự động hóa rất tốt nhưng **không tái lập** nếu mỗi lần đọc một bảng mutable và không lưu snapshot/parameters.

### 2.3. Các mức độ tái lập thực tế

1. **Mức tối thiểu:** người khác tìm được mã và dữ liệu đã được phép chia sẻ.
2. **Mức có kiểm soát:** có manifest, environment, config và bước kiểm tra.
3. **Mức vận hành:** có run ID, logs, output versions, scheduler và alert.
4. **Mức kiểm toán:** có lineage, approvals, access history, immutable snapshots và retention phù hợp.

Không phải mọi bài phân tích cần mức cao nhất. Mức cần thiết phụ thuộc **tác động của quyết định, độ nhạy dữ liệu, yêu cầu kiểm toán và tần suất chạy lại**.

## 3. Bốn nguyên tắc thiết kế cấu trúc dự án

### 3.1. Tách theo vai trò của tài sản

Dữ liệu đầu vào, dữ liệu đã biến đổi, mã, cấu hình và đầu ra có vòng đời khác nhau. Để chung một thư mục khiến người dùng khó biết file nào là nguồn, file nào có thể tái tạo, file nào được phép ghi đè.

### 3.2. Giữ nguồn gốc và trạng thái bất biến

Một file raw đã được dùng trong báo cáo không nên bị sửa tại chỗ. Khi có bản mới, tạo snapshot/version mới và ghi manifest. Khi phát hiện lỗi, ghi **correction/restatement** có dấu vết, không xóa lịch sử một cách âm thầm.

### 3.3. Tái tạo được đầu ra từ đầu vào và mã

Một file processed nên có đường dẫn ngược về source, transform, config và environment. Một chart nên truy được về bảng dữ liệu/SQL/script đã tạo nó.

### 3.4. Quyền truy cập đi cùng cấu trúc

Không phải ai có thể clone repository cũng có quyền đọc dữ liệu raw. Cấu trúc thư mục giúp phân loại, nhưng **không thay thế access control ở storage/database**. File nhạy cảm không được đưa vào Git chỉ vì thư mục đã có tên `data/raw`.

## 4. Cấu trúc thư mục mẫu cho một dự án phân tích

Một cấu trúc vừa đủ để bắt đầu:

~~~text
booking-analysis/
├── README.md
├── pyproject.toml
├── uv.lock
├── .gitignore
├── .env.example
├── configs/
│   ├── analysis.yaml
│   └── data_contract.yaml
├── docs/
│   ├── data_dictionary.md
│   ├── methodology.md
│   └── runbook.md
├── data/
│   ├── raw/
│   │   └── .gitkeep
│   ├── interim/
│   │   └── .gitkeep
│   ├── processed/
│   │   └── .gitkeep
│   └── external/
│       └── .gitkeep
├── src/
│   └── booking_analysis/
│       ├── __init__.py
│       ├── ingest.py
│       ├── clean.py
│       ├── metrics.py
│       ├── validate.py
│       └── report.py
├── notebooks/
│   ├── 01_data_profile.ipynb
│   └── 02_hypothesis_exploration.ipynb
├── sql/
│   ├── extract_bookings.sql
│   └── build_cohort.sql
├── tests/
│   ├── test_schema.py
│   ├── test_metrics.py
│   └── test_reconciliation.py
├── outputs/
│   ├── tables/
│   ├── figures/
│   └── reports/
├── runs/
│   └── .gitkeep
└── logs/
    └── .gitkeep
~~~

Đây là **một gợi ý**, không phải cấu trúc bắt buộc. Dự án nhỏ có thể ít thư mục hơn; pipeline lớn có thể cần thêm `models/`, `features/`, `artifacts/`, `deploy/` hoặc thư mục riêng cho từng domain.

### 4.1. Ý nghĩa từng khu vực

| Đường dẫn | Chứa gì | Quy tắc |
|---|---|---|
| `configs/` | Parameters, date range, metric contracts | Không chứa secrets |
| `data/raw/` | Snapshot nguồn nguyên bản | Read-only/immutable theo quyền |
| `data/interim/` | Kết quả trung gian theo pipeline | Có thể tái tạo |
| `data/processed/` | Dataset sạch, chuẩn hóa, phân tích được | Có contract/version |
| `data/external/` | Dữ liệu ngoài và điều kiện license | Ghi nguồn/terms |
| `src/` | Logic xử lý tái sử dụng | Có module/function rõ |
| `notebooks/` | Khám phá, giải thích, prototype | Không là nơi duy nhất chứa logic production |
| `sql/` | Query có version | Ghi parameters/assumptions |
| `tests/` | Kiểm schema, metric, pipeline | Chạy tự động khi phù hợp |
| `outputs/` | Tables, charts, reports đã xuất | Gắn run ID/manifest |
| `runs/` | Metadata từng lần chạy | Có retention |
| `logs/` | Logs kỹ thuật và vận hành | Không ghi PII/secrets |

### 4.2. Vì sao có `.gitkeep`?

Git không theo dõi thư mục rỗng. Một file placeholder như `.gitkeep` giúp giữ cấu trúc thư mục khi clone. Nó **không phải dữ liệu và không cần chứa thông tin bí mật**.

### 4.3. Đừng tạo quá nhiều thư mục trước khi có nhu cầu

Một dự án mới không cần 40 tầng folder, nhiều loại registry hoặc một framework phức tạp. Bắt đầu từ ranh giới có ý nghĩa: **source, derived data, code, config, tests, outputs, docs**. Thêm lớp khi vòng đời, quyền truy cập hoặc quy mô thực sự đòi hỏi.

## 5. Phân lớp dữ liệu: raw, interim, processed và output

Luồng thường gặp:

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu / snapshot"] --> R["raw: bản nhận nguyên trạng"]
    R --> I["interim: staging và bước trung gian"]
    I --> P["processed: dataset đã chuẩn hóa"]
    P --> A["analysis / model / metrics"]
    A --> O["outputs: tables, figures, reports"]
    C["code + config + environment"] --> I
    C --> P
    C --> A
    M["manifest + tests + run metadata"] -.-> R
    M -.-> I
    M -.-> P
    M -.-> O
~~~

### 5.1. Raw — dữ liệu gốc

Là bản dữ liệu được nhận từ source ở trạng thái ban đầu của lần ingest/snapshot, có thể là CSV export, Parquet extract, API response hoặc database snapshot. Raw có thể cần nén, mã hóa hoặc chuyển sang storage an toàn, nhưng không được thay đổi nội dung nghiệp vụ một cách âm thầm.

**Raw không đồng nghĩa dữ liệu “đúng” hoặc “sạch”.** Nó chỉ là bản đầu vào được giữ để có thể tái kiểm và xử lý lại.

### 5.2. Interim — dữ liệu trung gian

Chứa các bước staging như parse timestamps, chuẩn hóa schema, deduplicate theo rule, nối lookup tables hoặc tách rejected rows. Một bước interim có thể phục vụ debugging và tái lập pipeline.

Nên có quy tắc dọn dẹp/retention. Không cần giữ mọi file tạm mãi, nhưng phải giữ **metadata đủ để tái tạo** và bằng chứng phù hợp với mức rủi ro.

### 5.3. Processed — dữ liệu đã xử lý

Là dữ liệu có cấu trúc, chất lượng và semantics được công bố rõ hơn để phân tích. Ví dụ: mỗi hàng là một booking start hợp lệ, có cohort week, region-at-start, first valid confirmation time và cờ confirmed≤24h.

Processed không phải lúc nào cũng là “final truth”. Nếu eligibility hoặc metric definition đổi, phải tạo phiên bản mới hoặc ghi rõ transformation change.

### 5.4. Features và model inputs

Với dự án machine learning, có thể tách `features/` hoặc quản lý feature store. Feature phải có **point-in-time correctness**: chỉ dùng thông tin sẵn có tại thời điểm dự đoán, tránh leakage từ tương lai.

### 5.5. Outputs — kết quả phân tích

Chứa bảng tổng hợp, biểu đồ, báo cáo, model predictions, diagnostics hoặc memo. Output cần liên kết với **run ID, input snapshot, code revision và config**, nếu không thì người xem không biết kết quả được tạo từ lần chạy nào.

## 6. Raw data: giữ nguyên, ghi nguồn và không âm thầm ghi đè

Một lần extract nên được coi là một **snapshot có danh tính**, không chỉ là một file có tên `latest.csv`.

Thông tin cần lưu cùng raw snapshot:

- Source system/table/API hoặc người cung cấp.
- Extraction timestamp và snapshot/as-of timestamp.
- Timezone và time range được trích.
- Query hoặc request parameters, filter và exclusions.
- Schema/column types tại thời điểm nhận.
- Row count, file count, size và checksum.
- Version/ID của source nếu có.
- Data owner, access class và license/retention constraints.
- Mã run/ingestion và trạng thái completeness.
- Thông tin lỗi, late arrival hoặc các phần không được trích.

### 6.1. Naming convention có thể sắp xếp được

Ví dụ:

~~~text
bookings__source-prod__asof-20261130T235900+0700__extract-v001.parquet
~~~

Tên trên có thể giúp nhận biết domain, nguồn, snapshot time và extract version. Trong thực tế nên dùng **UTC timestamp hoặc quy ước timezone nhất quán**, tránh ký tự/định dạng khiến công cụ khó xử lý. Tên file không thay thế manifest.

Tránh những tên mơ hồ:

~~~text
data.csv
data_new.csv
data_final.csv
data_final_latest2.csv
really_final.csv
~~~

Tên “final” không cho biết data snapshot, schema hoặc logic.

### 6.2. Raw snapshot mới thì tạo bản mới

Khi source có dữ liệu mới, tạo snapshot mới với ID khác. Nếu cần cập nhật lịch sử do late-arriving events, ghi rõ đó là **snapshot mới của cùng khoảng event time** và giữ dấu vết snapshot trước theo retention policy.

Không dùng script làm:

~~~python
# Anti-pattern: overwrites the only raw copy.
df = transform(pd.read_csv("data/raw/bookings.csv"))
df.to_csv("data/raw/bookings.csv", index=False)
~~~

Làm vậy sẽ mất đầu vào nguyên gốc và khiến việc kiểm tra transformation sau này khó hoặc không thể.

## 7. Manifest: mô tả chính xác dataset đang được dùng

Manifest là file metadata đi cùng dataset, ghi **dataset là gì, đến từ đâu, được tạo khi nào, có schema nào và được kiểm soát bằng cách nào**. Có thể dùng YAML, JSON, TOML hoặc metadata registry; điều quan trọng là cấu trúc ổn định và được cập nhật tự động khi có thể.

### 7.1. Ví dụ manifest YAML

~~~yaml
dataset_id: bookings_raw_2026_11_30_v001
layer: raw
source:
  system: "booking_warehouse"
  object: "canonical_booking_events"
  query_id: "extract_bookings_v001"
snapshot:
  event_time_from: "2026-11-01T00:00:00+07:00"
  event_time_to_exclusive: "2026-12-01T00:00:00+07:00"
  as_of: "2026-11-30T23:59:00+07:00"
  extracted_at: "2026-12-01T01:15:00+07:00"
  timezone: "Asia/Ho_Chi_Minh"
file:
  path: "data/raw/bookings__asof-20261130T235900+0700.parquet"
  format: "parquet"
  rows: 10000
  bytes: 1842000
  sha256: "illustrative_checksum_not_real"
schema_version: "booking_events_v3"
filters:
  environment: "production"
  include_test_users: false
  include_cancelled: true
quality:
  extraction_status: "complete"
  watermark: "2026-12-01T00:05:00+07:00"
access:
  classification: "restricted"
  owner_role: "data_owner"
  retention_policy: "follow_source_policy"
notes: "Synthetic training example; not a real dataset manifest"
~~~

Giá trị checksum trong ví dụ là placeholder, **không phải checksum thật**. Một manifest production phải được tạo từ file thực và kiểm lại.

### 7.2. Snapshot time khác extraction time

- **Event-time range:** khoảng thời gian sự kiện được chọn.
- **As-of/snapshot time:** dữ liệu được xem là hoàn chỉnh tới mốc nào theo quy ước.
- **Extracted-at:** thời điểm file được tạo/tải xuống.
- **Watermark:** mốc event time nguồn đã bao phủ theo pipeline.

Ví dụ extract lúc01:15 nhưng as-of23:59 hôm trước; không được hiểu hai mốc này giống nhau. Late-arriving events có thể khiến snapshot cùng event range được tạo lại ở ngày sau với dữ liệu khác.

### 7.3. Checksum giúp xác minh tính toàn vẹn

Checksum như SHA-256 tạo fingerprint từ bytes của file. Nếu file thay đổi, checksum thường thay đổi. Nó hữu ích để phát hiện **file bị thay thế hoặc hỏng**, nhưng không chứng minh dữ liệu đúng về nghiệp vụ, đầy đủ hay hợp pháp.

~~~python
from hashlib import sha256
from pathlib import Path

def file_sha256(path: Path) -> str:
    digest = sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()

# Use on an authorized local snapshot.
# Never print sensitive file contents.
snapshot_path = Path(
    "data/raw/bookings_snapshot.parquet"
)

checksum = file_sha256(snapshot_path)
print(checksum)
~~~

Đoạn code chỉ tính hash; trong pipeline cần lưu hash cùng file/manifest và có quyền truy cập phù hợp.

### 7.4. Kiểm tra row count và schema cũng cần thiết

Một file có checksum ổn định vẫn có thể thiếu một vùng hoặc một ngày. Manifest nên được kết hợp với data quality tests như expected columns, unique keys, range, null rates và reconciliation với nguồn.

## 8. Naming, partitioning và định dạng file

### 8.1. Quy ước tên

Một quy ước dễ hiểu thường có:

`<domain>__<dataset>__<grain>__<snapshot-or-period>__<version>.<ext>`

Ví dụ hư cấu:

~~~text
bookings__starts__user-grain__2026-11__v001.parquet
bookings__cohort-region__week-2026-11-02__v001.parquet
booking_metrics__confirmed-24h__asof-2026-12-01__v002.csv
~~~

Tên nên ổn định, dễ sort và không mang dữ liệu cá nhân. Tránh đưa email, phone, customer name hoặc token vào tên file.

### 8.2. Partitioning

Khi dataset lớn, chia theo partition phù hợp với truy vấn phổ biến:

~~~text
data/processed/booking_starts/
├── cohort_year=2026/
│   ├── cohort_month=11/
│   │   ├── region=north/
│   │   └── region=south/
│   └── cohort_month=12/
└── _manifest.yaml
~~~

Partition có thể giúp đọc một phần dữ liệu, nhưng chia quá nhỏ tạo **small files problem** và tăng overhead. Chọn partition dựa vào filter/query pattern, kích thước và khả năng quản lý; không partition theo user ID hoặc thuộc tính nhạy cảm một cách tùy tiện.

### 8.3. Chọn định dạng

| Định dạng | Điểm mạnh | Khi phù hợp | Hạn chế |
|---|---|---|---|
| **CSV** | Dễ đọc, phổ biến | Trao đổi bảng nhỏ | Không lưu type/metadata tốt, lớn và chậm |
| **Parquet** | Columnar, nén tốt, giữ schema | Dataset phân tích lớn | Không tiện đọc bằng mắt, schema evolution cần quản lý |
| **JSON/JSONL** | Linh hoạt, hợp API/event | Nested records, logs | Schema/type không nhất quán nếu thiếu contract |
| **Feather/Arrow** | Đọc/ghi nhanh giữa Python/R | Workflow phân tích | Cần tương thích version |
| **Excel** | Dễ cho người dùng nghiệp vụ | Bảng trình bày nhỏ | Không phù hợp làm canonical raw hoặc pipeline lớn |
| **Database table** | Truy vấn và phân quyền tập trung | Nhiều consumer/large data | Cần snapshot, query version và access governance |

Chọn format theo **mục tiêu, quy mô, schema, hệ sinh thái và quyền**, không theo thói quen cá nhân.

### 8.4. Schema evolution

Nếu nguồn thêm, đổi tên hoặc đổi kiểu cột, phải ghi schema version và xử lý migration rõ. Một cột `booking_id` từ integer thành string có thể làm join, sort hoặc leading zeros thay đổi. Không tự cast để “cho chạy được” mà không kiểm semantics.

## 9. Processed data phải có contract

Một processed dataset nên có tài liệu tối thiểu:

- Dataset ID và business name.
- Grain: một hàng đại diện cho cái gì.
- Primary key/unique key.
- Column names, types và definitions.
- Unit, timezone, event-time logic.
- Eligibility và exclusions.
- Null/zero/cancelled/reopened behavior.
- Deduplication rule.
- Source datasets và transformation lineage.
- Data owner, refresh cadence và snapshot.
- Quality tests và accepted tolerances.
- Version và compatibility/breaking changes.

### 9.1. Ví dụ contract cho booking starts

~~~yaml
dataset_id: booking_starts_processed_v001
grain: "one row per eligible unique booking start"
primary_key:
  - booking_id
columns:
  booking_id:
    type: string
    nullable: false
  booking_started_at:
    type: timestamp_with_timezone
    nullable: false
  region_at_start:
    type: string
    nullable: false
  first_valid_confirmed_at:
    type: timestamp_with_timezone
    nullable: true
  confirmed_within_24h:
    type: boolean
    nullable: false
rules:
  confirmation_window_hours: 24
  boundary: "inclusive"
  timezone: "Asia/Ho_Chi_Minh"
  duplicate_policy: "one canonical start per booking_id"
  zero_denominator: "rate is null / N/A"
tests:
  - "booking_id is unique"
  - "confirmed_within_24h implies a valid confirmation timestamp"
  - "event timestamp is not before booking start"
notes: "Illustrative contract only"
~~~

Contract làm rõ dataset được phép dùng cho câu hỏi nào. Nếu một bảng đổi grain từ booking start sang user-day, downstream metric cần được đánh giá lại.

### 9.2. Một tên cột chưa đủ là định nghĩa

`conversion_rate` có thể có hàng chục cách hiểu. Cần định nghĩa numerator, denominator, eligible population, attribution, time window, timezone và treatment of missing events. Data dictionary và code phải cùng một semantics.

## 10. Mã nguồn: tách logic, cấu hình và trình bày

### 10.1. Chia module theo trách nhiệm

Một cấu trúc Python có thể như sau:

~~~text
src/booking_analysis/
├── __init__.py
├── paths.py
├── ingest.py
├── clean.py
├── contracts.py
├── metrics.py
├── validate.py
├── charts.py
└── report.py
~~~

- `ingest.py`: đọc snapshot có quyền, xác minh manifest.
- `clean.py`: parse, chuẩn hóa, deduplicate theo contract.
- `contracts.py`: schema/metric definitions.
- `metrics.py`: tính chỉ số tái sử dụng.
- `validate.py`: assertions và data quality checks.
- `charts.py`: trực quan hóa.
- `report.py`: tạo bảng/summary.
- `paths.py`: resolve project paths, không hard-code máy cá nhân.

Một module nên có nhiệm vụ đủ rõ để test. Tránh file `all_analysis_final.py` chứa 1.500 dòng, vừa tải dữ liệu, sửa schema, tính KPI, vẽ chart và gửi báo cáo.

### 10.2. Config không phải code

Parameters thay đổi theo run nên đưa vào config:

~~~yaml
project: booking-analysis
analysis_id: booking-confirmation-weekly
snapshot_id: bookings_2026_11_30_v001
period:
  start: "2026-11-01"
  end_exclusive: "2026-12-01"
  timezone: "Asia/Ho_Chi_Minh"
metrics:
  confirmation_window_hours: 24
  grain: "unique_booking_start"
filters:
  include_test_users: false
random_seed: 20261130
output:
  format: "parquet"
notes: "Illustrative config"
~~~

Không nên sửa source code mỗi lần đổi date range hoặc threshold. Config cần được validate; giá trị nguy hiểm/không hợp lệ không nên được chấp nhận âm thầm.

### 10.3. Không để secret trong config

`configs/analysis.yaml` có thể commit nếu không chứa thông tin nhạy cảm. API keys, passwords, connection strings, private tokens và credentials phải được cấp qua secret manager hoặc môi trường được kiểm soát, không ghi vào source, notebook outputs, logs hay manifest.

Tạo file `.env.example` chỉ với tên biến và placeholder, không chứa giá trị bí mật thực.

## 11. Relative paths và project root

Đường dẫn tuyệt đối như:

~~~python
data_path = "C:/Users/Alex/Desktop/booking.csv"
~~~

chỉ hoạt động trên máy cụ thể. Khi đồng nghiệp clone dự án hoặc chạy trên CI, đường dẫn đó không tồn tại.

### 11.1. Dùng root tương đối

Với project package, có thể resolve root dựa trên file module:

~~~python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

input_path = RAW_DIR / "bookings_snapshot.parquet"
output_path = (
    PROCESSED_DIR / "booking_starts.parquet"
)
~~~

Chỉ số `parents[2]` phụ thuộc vị trí module; phải kiểm bằng cấu trúc thực. Trong project package chuẩn, có thể dùng package resource hoặc project-root utility. Không mặc định current working directory luôn là repository root.

### 11.2. Không dùng path phụ thuộc thứ tự chạy notebook

Notebook thường được mở từ nhiều thư mục. Cách dùng `Path("../data/raw/x.csv")` có thể đúng khi chạy từ notebook folder nhưng sai khi scheduler gọi từ root. Hãy resolve một root thống nhất và truyền path/config rõ ràng.

### 11.3. Kiểm file tồn tại trước khi đọc/ghi

~~~python
from pathlib import Path

def require_file(path: Path) -> Path:
    if not path.is_file():
        raise FileNotFoundError(
            f"Required input file not found: {path}"
        )
    return path

def ensure_output_dir(path: Path) -> Path:
    path.mkdir(
        parents=True,
        exist_ok=True,
    )
    return path
~~~

Thông báo lỗi nên nêu **đường dẫn và bước thất bại**, nhưng không in nội dung file hoặc credentials.

## 12. Tái lập môi trường Python và R

### 12.1. Ghi phiên bản runtime

Tối thiểu cần biết Python/R version, hệ điều hành/architecture khi có ảnh hưởng, dependencies trực tiếp và lockfile. Một file `requirements.txt` chỉ ghi package names không nhất thiết khóa dependency tree hoặc binary builds.

Ví dụ khai báo Python:

~~~toml
[project]
name = "booking-analysis"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
dependencies = [
  "pandas>=2.2,<3",
  "numpy>=2.0,<3",
  "pyarrow>=17,<20",
  "matplotlib>=3.9,<4",
]

[project.optional-dependencies]
dev = [
  "pytest>=8,<9",
  "ruff>=0.7,<1",
]
~~~

Đây là **version ranges minh họa**, không phải lockfile. Sau khi chọn công cụ quản lý môi trường, tạo lockfile phù hợp và commit file lock theo quy ước nhóm.

### 12.2. Vì sao cần lockfile?

Nếu hôm nay cài package version A, tháng sau dependency cập nhật và version B đổi default/algorithm, kết quả có thể khác. Lockfile ghi cụ thể phiên bản dependency đã giải quyết, giúp dựng lại môi trường gần hơn. Vẫn cần ghi runtime/platform và biết những dependency native/hệ thống có thể thay đổi.

### 12.3. R project

Một dự án R có thể quản lý dependencies bằng `renv`:

~~~text
r-project/
├── renv.lock
├── renv/
├── .Rprofile
├── R/
├── data/
├── notebooks/
├── reports/
└── tests/
~~~

`renv.lock` lưu package versions và nguồn tương ứng. Với R cần ghi thêm R version, repository snapshot/CRAN source khi quan trọng và system libraries nếu package phụ thuộc native code.

### 12.4. Container có cần thiết không?

Container hữu ích khi cần runtime đồng nhất, system libraries và deploy nhất quán. Nhưng container **không tự khóa dữ liệu đầu vào**, credentials, random seed, source snapshot hoặc network responses. Một image đã version vẫn có thể truy vấn bảng mutable và cho kết quả khác.

## 13. Randomness, thời gian và tính xác định

### 13.1. Random seed

Các bước sampling, train/test split, bootstrap hoặc thuật toán stochastic nên ghi seed:

~~~python
import numpy as np

RANDOM_SEED = 20261130

rng = np.random.default_rng(RANDOM_SEED)

sample_indices = rng.choice(
    10000,
    size=1000,
    replace=False,
)
~~~

Seed giúp tái tạo sequence trong môi trường tương thích, nhưng không bảo đảm kết quả byte-for-byte giống nhau qua mọi phiên bản thư viện, nền tảng hoặc thuật toán song song.

### 13.2. Thời gian phải có timezone và cutoff

Không chỉ ghi “tháng 11”. Ghi event-time range, end-exclusive/inclusive, timezone và as-of. Với cohort 30/11, booking phát sinh gần nửa đêm có thể rơi vào ngày/tháng khác nếu timezone không rõ.

Nên dùng quy ước khoảng nửa mở:

\[
[start,\ end)
\]

Ví dụ từ 01/11 00:00 tới 01/12 00:00 **không bao gồm** mốc 01/12. Quy tắc này tránh overlap giữa hai kỳ liên tiếp.

### 13.3. Thứ tự dữ liệu và phép tính song song

Nếu thuật toán phụ thuộc thứ tự, hãy sort theo key ổn định trước khi xử lý. Với distributed aggregation, floating-point summation có thể khác rất nhỏ do thứ tự cộng. Chọn tolerance phù hợp và kiểm bằng metric/business thresholds, không đòi mọi số thực khớp tuyệt đối khi thuật toán không bảo đảm.

### 13.4. Locale và encoding

Ghi encoding (thường UTF-8), decimal separator, timezone, locale khi parse ngày/số. Chuỗi `01/02/2026` có thể là ngày 1/2 hoặc 2/1 tùy locale; parse mơ hồ mà không khai báo có thể đổi cohort.

## 14. Pipeline: mô tả dependency thay vì chạy theo trí nhớ

Một pipeline phân tích thường gồm các bước:

~~~mermaid
flowchart TD
    A["Extract source snapshot"] --> B["Validate raw manifest/schema"]
    B --> C["Stage / normalize"]
    C --> D["Deduplicate / apply business rules"]
    D --> E["Build processed dataset"]
    E --> F["Compute metrics / features"]
    F --> G["Validate outputs / reconcile"]
    G --> H["Publish tables, figures, report"]
    C --> X["Rejected rows + quality report"]
    D --> X
    M["Config + code revision + environment"] -.-> C
    M -.-> D
    M -.-> F
    R["Run metadata + logs"] -.-> H
~~~

Mỗi node cần khai báo:

- **Inputs:** dataset ID, snapshot/version, schema.
- **Transformation:** script/query và code revision.
- **Parameters:** config, filters, date range, random seed.
- **Outputs:** path/table ID, schema và version.
- **Validation:** tests và acceptance criteria.
- **Failure behavior:** dừng, retry, quarantine hay cảnh báo.
- **Owner:** người chịu trách nhiệm vận hành.

### 14.1. Một bước phải có thể chạy độc lập khi cần

Nếu bước build metrics chỉ hoạt động sau khi analyst chạy 18 cell notebook theo đúng thứ tự, logic đó khó bảo trì. Nên đóng gói thành function/script có input/output rõ, rồi notebook gọi lại để khám phá hoặc trình bày.

### 14.2. DAG và dependency

DAG (directed acyclic graph) mô tả bước nào cần bước nào. Ví dụ `build_metrics` phụ thuộc `build_processed`; không thể chạy trước khi processed dataset hợp lệ. DAG tránh chạy thủ công sai thứ tự và hỗ trợ chỉ chạy lại những node bị ảnh hưởng.

### 14.3. Không chạy lại upstream không cần thiết

Nếu chỉ thay chart title, không nhất thiết trích lại raw data. Nếu thay dedup rule, cần rebuild mọi output phụ thuộc processed dataset. Dependency graph giúp xác định **blast radius** và tiết kiệm compute mà vẫn đúng.

## 15. Idempotency và atomic writes

Một bước xử lý **idempotent** khi chạy lại với cùng input, code và config không tạo tác động lặp hoặc làm trạng thái sai. Với batch pipeline, lý tưởng là cùng một run identity tạo cùng logical output.

Ví dụ lỗi:

~~~python
# Anti-pattern: appends the same batch on every retry.
existing = pd.read_parquet(output_path)
combined = pd.concat([existing, incoming])
combined.to_parquet(output_path)
~~~

Nếu scheduler retry, cùng batch có thể bị thêm lần nữa.

Cách tiếp cận tốt hơn phụ thuộc storage: overwrite **một partition do run sở hữu**, dùng merge theo key, hoặc ghi output versioned mới rồi cập nhật pointer sau khi validate.

### 15.1. Ghi file tạm rồi publish nguyên tử

~~~python
from pathlib import Path
import os

def write_parquet_atomically(df, output_path: Path):
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = output_path.with_suffix(
        output_path.suffix + ".tmp"
    )

    df.to_parquet(temp_path, index=False)

    # In a real pipeline, validate temp_path before replace.
    os.replace(temp_path, output_path)
~~~

`os.replace` có hành vi atomic phù hợp trên cùng filesystem trong nhiều môi trường local, nhưng object storage/cloud warehouse có semantics khác. Cần kiểm atomicity, locking và concurrent writers theo nền tảng. Với file rất lớn, temp file nên nằm cùng volume và cần cleanup khi job thất bại.

### 15.2. Chống chạy trùng

Nếu hai scheduler instance chạy cùng một partition, cả hai có thể ghi đè kết quả của nhau. Cần một trong các cơ chế: scheduler concurrency limits, lock/lease, unique run ID, partition ownership hoặc transactional commit. **Idempotent không tự giải quyết race condition.**

### 15.3. Retry có giới hạn và phân loại lỗi

- Lỗi mạng tạm thời có thể retry với backoff.
- Schema mismatch không nên retry vô hạn; cần fail fast và báo owner.
- Permission denied cần xử lý access, không thử credential khác ngoài quy định.
- Data quality fail có thể quarantine hoặc dừng publish.
- Output đã publish một phần phải có trạng thái incomplete và không được coi là complete.

## 16. Run ID: nhận diện một lần chạy

Mỗi lần chạy nên có ID duy nhất và metadata. Ví dụ:

~~~text
run_id: booking-weekly__20261201T011500Z__a1b2c3d
~~~

Một run manifest có thể ghi:

~~~yaml
run_id: "booking-weekly__20261201T011500Z__a1b2c3d"
status: "succeeded"
started_at: "2026-12-01T01:15:00Z"
finished_at: "2026-12-01T01:16:42Z"
git_commit: "a1b2c3d"
config_version: "analysis-v003"
environment_lock: "uv.lock"
input_datasets:
  - dataset_id: "bookings_raw_2026_11_30_v001"
    sha256: "illustrative_hash"
output_datasets:
  - dataset_id: "booking_cohort_metrics_2026_11_v001"
    path: "outputs/tables/booking_cohort_metrics.parquet"
parameters:
  timezone: "Asia/Ho_Chi_Minh"
  confirmation_window_hours: 24
quality_status: "passed"
notes: "Synthetic run manifest; placeholder values"
~~~

Không nên chỉ ghi “chạy lúc 1 giờ sáng”. Cần run ID liên kết **input snapshot, commit, config, environment, output và trạng thái validation**.

### 16.1. Run status rõ ràng

Một trạng thái có thể gồm `queued`, `running`, `succeeded`, `failed`, `cancelled`, `partial`. Chỉ trạng thái `succeeded` khi tất cả bước bắt buộc và quality gates hoàn thành. Output của run partial không nên được dùng như report chính thức.

### 16.2. Không ghi thông tin nhạy cảm trong run manifest

Run metadata không cần chứa row-level PII, raw query credentials hoặc nội dung secret. Dùng dataset ID, access-controlled reference và query hash/approved query ID. Logs/metadata cũng là dữ liệu cần quản trị.

## 17. Output: kết quả phải mang theo provenance

Không chỉ lưu `report.pdf` hoặc `chart.png`. Một output package tốt có:

1. Output ID/run ID.
2. Tên metric/model/report và version.
3. Input dataset IDs + snapshot IDs.
4. Code commit và config version.
5. Environment/lockfile reference.
6. Parameters, date range, timezone và as-of.
7. Validation/test summary.
8. Creation timestamp.
9. Owner và access classification.
10. Liên kết tới source/methodology nếu được phép.

### 17.1. Ví dụ output layout

~~~text
outputs/
└── booking-weekly/
    └── run_id=booking-weekly__20261201T011500Z__a1b2c3d/
        ├── tables/
        │   └── cohort_region_metrics.parquet
        ├── figures/
        │   └── confirmation_rate_by_region.png
        ├── reports/
        │   └── executive_summary.md
        ├── manifest.yaml
        └── validation.json
~~~

Output path có run ID giúp giữ các lần chạy song song. Một alias `latest/` có thể tiện cho consumer, nhưng alias chỉ nên cập nhật sau khi output mới **đã validate và publish thành công**. Đừng để dashboard đọc một thư mục đang ghi dở.

### 17.2. Tách bảng phân tích và bảng trình bày

- Bảng **analysis output** giữ grain, schema và dữ liệu đủ để tái kiểm.
- Bảng **presentation output** có thể làm tròn, đổi nhãn, sắp xếp hoặc pivot cho báo cáo.

Không dùng bảng đã làm tròn cho tính toán tiếp theo nếu độ chính xác bị mất. Lưu đơn vị và rounding rules.

### 17.3. Lưu chart có thể truy về dữ liệu

Chart cần title, unit, legend, period, metric definition/version, as-of và nguồn trong caption hoặc metadata đi kèm. Ảnh chart một mình không đủ để tái tạo giá trị nếu không có bảng/manifest tương ứng.

## 18. Notebook: nơi khám phá, không phải kho dữ liệu bí mật

Notebook hữu ích cho:

- Data profiling và khám phá phân phối.
- Thử giả thuyết, kiểm tra segment.
- Minh họa phân tích cho stakeholder.
- Lưu diễn giải và chart gắn với code.

Nhưng notebook dễ trở nên không tái lập nếu cell chạy sai thứ tự, output cũ còn sót, hidden state tồn tại hoặc đường dẫn cục bộ.

### 18.1. Quy tắc làm việc với notebook

1. Đặt tên có thứ tự và mục đích, ví dụ `01_profile.ipynb`, `02_cohort_analysis.ipynb`.
2. Dùng một kernel/environment được ghi lại.
3. Khởi động kernel sạch và chạy từ đầu trước khi chia sẻ.
4. Xóa output chứa PII/secret trước khi commit hoặc export.
5. Không đặt toàn bộ production pipeline trong cell 37.
6. Đưa logic lặp lại vào `src/`, notebook import function.
7. Ghi input snapshot/config/run ID ở đầu notebook.
8. Tránh ghi đè raw hoặc processed canonical từ notebook.
9. Lưu output được duyệt ở `outputs/`, không dựa vào cell output duy nhất.
10. Nếu notebook tạo báo cáo chính thức, kiểm tra nó trong pipeline automation.

### 18.2. Kiểm notebook từ đầu đến cuối

Một cách đơn giản là restart kernel và chạy tất cả cells theo thứ tự. Trong automation có thể dùng công cụ thực thi notebook phù hợp, nhưng cần kiểm environment, timeout và dữ liệu truy cập. **Notebook mở được không đồng nghĩa notebook chạy được từ đầu.**

## 19. Tổ chức SQL cùng dự án

SQL cần version như Python:

~~~text
sql/
├── extract_bookings.sql
├── stage_booking_events.sql
├── build_booking_starts.sql
└── metrics/
    ├── confirmed_24h.sql
    └── cohort_conversion.sql
~~~

Mỗi query nên ghi:

- Mục đích/business question.
- Source tables và expected schema.
- Parameters (date, timezone, cohort).
- Grain đầu ra.
- Filter/exclusion và dedup logic.
- Query owner, version/commit.
- Cách kiểm số lượng/reconciliation.
- Permission assumptions.

Không copy SQL vào notebook mà không lưu nơi quản lý version. Một thay đổi nhỏ ở `JOIN`, filter hoặc window có thể đổi denominator đáng kể.

### 19.1. Parameterize thay vì sửa literal nhiều nơi

~~~sql
-- Illustrative SQL with named parameters.
SELECT
    DATE_TRUNC(
        'week',
        booking_started_at
    ) AS cohort_week,
    COUNT(DISTINCT booking_id) AS booking_starts
FROM canonical_booking_starts
WHERE booking_started_at >= :start_at
  AND booking_started_at < :end_at
  AND is_eligible = TRUE
GROUP BY 1
ORDER BY 1;
~~~

Cú pháp bind parameters khác nhau theo SQL engine/client. Dùng parameter binding an toàn; không nối chuỗi input người dùng trực tiếp vào SQL. Ghi timezone và semantics của `booking_started_at` trong contract.

## 20. Feature engineering và chống data leakage

Nếu dự án tạo mô hình dự báo/score, thư mục processed/features cần giữ:

- Feature name và definition.
- Event time và availability time.
- Lookback window.
- Entity/grain.
- Missingness/default policy.
- Source/version và transformation.
- Training cutoff/as-of.
- Label window và target definition.
- Split strategy, seed và evaluation period.

### 20.1. Point-in-time correctness

Giả sử dự báo khả năng booking được xác nhận tại **thời điểm booking start**. Không được dùng `confirmed_at` hoặc một feature chỉ xuất hiện sau khi booking đã xác nhận để dự báo outcome đó. Feature leakage làm kết quả offline đẹp nhưng không thể triển khai đúng trong thực tế.

### 20.2. Lưu split và seed

Train/validation/test split phải được xác định theo unit và thời gian phù hợp. Nếu có nhiều booking của cùng user, random row split có thể đưa cùng user vào cả train và test. Với dự báo theo thời gian, thường cần time-based split. Ghi split IDs/seed và không tái sử dụng test set để tune liên tục.

## 21. Git quản lý mã và tài liệu, không mặc định quản lý mọi dữ liệu

Git phù hợp để version:

- Source code Python/R/SQL.
- Config không chứa secrets.
- Data contracts, schemas, tests.
- README, methodology, runbook.
- Notebook đã làm sạch output nhạy cảm.
- Small fixtures/synthetic datasets không nhạy cảm.
- Các script tạo hoặc validate dữ liệu.

Git thường **không phù hợp để commit raw data lớn, file nhạy cảm hoặc output thay đổi liên tục**. Repository sẽ phình, clone chậm, review khó và dữ liệu có thể bị giữ trong lịch sử Git ngay cả khi xóa ở commit mới.

### 21.1. Commit nên giải thích thay đổi

Một commit có ý nghĩa trả lời:

- Thay đổi logic nào?
- Vì sao cần?
- Metric/schema nào bị ảnh hưởng?
- Tests nào đã chạy?
- Có cần backfill hoặc cập nhật tài liệu?

Tên commit như `fix` hoặc `final` không giúp reviewer hiểu thay đổi.

### 21.2. Branch, pull request và review

Một workflow phổ biến:

1. Tạo branch cho một thay đổi có scope rõ.
2. Sửa code/config/tests/docs cùng nhau.
3. Chạy format/lint/tests phù hợp.
4. Mở pull request kèm business impact và migration notes.
5. Reviewer kiểm logic, data contract, permissions và backward compatibility.
6. Merge sau khi checks đạt.
7. Ghi commit/release ID vào run manifest.

Không lưu credentials trong commit. Nếu secret đã bị commit, xóa file ở commit sau **không đủ**; cần rotate/revoke secret và xử lý lịch sử theo quy trình bảo mật.

## 22. Version dữ liệu: Git commit không cho biết dataset nào đã dùng

Code commit `a1b2c3d` có thể chạy hôm nay trên bảng mới và tuần sau trên bảng đã thay đổi. Vì vậy cần version dữ liệu độc lập.

Các lựa chọn:

| Cách quản lý | Phù hợp | Cần lưu ý |
|---|---|---|
| Immutable snapshot trong warehouse | Bảng lớn, query tập trung | Lưu snapshot/table version và access |
| Object storage với versioning | File lớn, nhiều định dạng | Lifecycle, permission, manifest |
| DVC | Gắn version dữ liệu/artifact với Git metadata | Cần remote storage và quy trình lock |
| Git LFS | File binary lớn vừa phải | Quota, bandwidth, retention |
| Content-addressed storage | Nhận diện theo hash | Cần metadata/lookup và lifecycle |
| Database time travel/snapshot | Có hỗ trợ native | Retention giới hạn, semantics tùy nền tảng |

Chọn một nguồn sự thật cho dataset version; không để cùng file có ba bản khác nhau trong laptop, shared drive và repository mà không biết bản nào là canonical.

### 22.1. DVC và Git LFS khác nhau thế nào?

- **Git LFS** lưu nội dung file lớn qua storage riêng, Git repository giữ pointer.
- **DVC** quản lý pipeline/data artifacts bằng metadata/hash, có thể gắn dependencies và outputs vào workflow.

Cả hai không thay thế data catalog, permission, privacy, backup hay manifest. Chọn theo kích thước, số người dùng, hạ tầng và khả năng vận hành.

### 22.2. Không version dữ liệu bằng cách chỉ đổi tên file

`dataset_v1.csv`, `dataset_v2.csv` không đủ nếu không biết nội dung khác gì, source snapshot nào và rule nào tạo ra chúng. Cần **dataset ID, hash, schema, transformation version, as-of và manifest**.

## 23. Quản lý artifacts và model outputs

Với phân tích dự báo/ML, artifacts có thể gồm:

- Trained model binary.
- Preprocessing/encoder/scaler.
- Feature schema.
- Training data snapshot ID.
- Hyperparameters và random seed.
- Evaluation metrics, test set period.
- Code commit/environment.
- Model version, approval/status.
- Prediction outputs và as-of.
- Model card/limitations khi cần.

Không lưu model binary mà thiếu preprocessing artifact; model có thể không nhận cùng feature order/type lúc inference. Không dùng lại một artifact mới cho report lịch sử nếu không ghi version.

### 23.1. Model version không phải run ID

- **Run ID:** một lần thực thi cụ thể.
- **Dataset version:** dữ liệu đầu vào/đầu ra.
- **Code commit:** mã nguồn.
- **Model version:** artifact được phê duyệt/đăng ký.
- **Report version:** bản báo cáo được công bố.

Một model version có thể được tạo bởi một training run cụ thể; một model có thể được đánh giá qua nhiều runs. Cần liên kết nhưng không gộp ID.

## 24. .gitignore và các loại file không nên commit

Ví dụ:

~~~gitignore
# Local environments
.venv/
venv/
.Rproj.user/
__pycache__/
.pytest_cache/

# Secrets and local settings
.env
.env.*
!.env.example
*.pem
*.key

# Local raw/derived data
data/raw/**
data/interim/**
data/processed/**
!data/raw/.gitkeep
!data/interim/.gitkeep
!data/processed/.gitkeep

# Generated outputs and logs
outputs/**
runs/**
logs/**
*.log

# Notebook checkpoints
.ipynb_checkpoints/
~~~

Đây chỉ là **mẫu khởi đầu**. Nếu dự án cần track một số small fixture hoặc manifest, hãy whitelist rõ thay vì vô tình bỏ cả metadata quan trọng. `.gitignore` chỉ ngăn file chưa được track; nó **không xóa file đã commit trước đó** và không thay thế quyền storage.

### 24.1. Phân biệt output tạm và output đã công bố

Không phải mọi file `outputs/` đều cần commit. Output có thể lớn và dễ tái tạo, nên lưu ở artifact store/controlled storage với manifest. Báo cáo đã phê duyệt có thể được version ở nơi quản lý tài liệu, tùy chính sách.

## 25. Privacy, access và secrets

### 25.1. Phân loại dữ liệu trước khi tổ chức

| Lớp | Ví dụ | Quy tắc |
|---|---|---|
| Public | Tài liệu công khai | Chia sẻ theo license |
| Internal | Metric aggregate nội bộ | Chỉ người được phép |
| Confidential | Financial/operational detail | Least privilege, audit |
| Restricted/PII | Email, phone, user-level events | Storage được kiểm soát, mục đích hợp lệ |

Phân loại thực tế phải theo policy của tổ chức và luật áp dụng. **Tên thư mục không tạo ra quyền bảo vệ.**

### 25.2. Data minimization

Chỉ trích những trường cần cho câu hỏi. Nếu chỉ phân tích cohort theo ngày/vùng, không cần copy tên, email, số điện thoại hay nội dung tin nhắn. Dùng pseudonymous ID khi được phép; pseudonymization **không đồng nghĩa anonymization** nếu vẫn có thể liên kết lại.

### 25.3. Secret management

- Không commit API keys/passwords/token.
- Không ghi credentials trong notebook outputs, logs, error messages hoặc run manifests.
- Dùng secret manager/credential provider được phê duyệt.
- Dùng service account với quyền tối thiểu và rotation.
- Không chia sẻ file `.env` thật qua chat hoặc repository.
- Khi nghi lộ secret, revoke/rotate và báo đúng kênh bảo mật.

### 25.4. Kiểm quyền trên các bản sao

Raw, processed, notebook cache, temporary files, exports và backups đều có thể chứa dữ liệu nhạy cảm. Quyền của bảng nguồn **không tự lan truyền** sang file CSV đã tải về. Kiểm storage ACL, encryption, retention, download/export và deletion obligations ở từng lớp.

## 26. Automation: từ lệnh chạy thủ công tới lịch chạy

Một quy trình nên được tự động hóa khi có bước lặp lại, ổn định, có input/output rõ và tiêu chí kiểm. Không tự động hóa một quy trình chưa hiểu semantics.

### 26.1. CLI entry point

Ví dụ một lệnh thống nhất:

~~~bash
python -m booking_analysis.run \
  --config configs/analysis.yaml \
  --snapshot bookings_raw_2026_11_30_v001 \
  --run-id booking-weekly-20261201-a1b2c3d
~~~

Lệnh là ví dụ minh họa; package/arguments cần được triển khai phù hợp dự án. CLI giúp scheduler, CI và analyst gọi cùng một entry point, thay vì copy lệnh từ notebook.

### 26.2. Scheduler/orchestrator

Scheduler có thể chạy theo lịch, event hoặc dependency. Orchestrator còn theo dõi DAG, retry, backfill, concurrency và trạng thái. Chọn công cụ theo số bước, yêu cầu SLA, khả năng quản trị và chi phí; một cron job đơn giản có thể đủ cho pipeline nhỏ.

### 26.3. Lịch chạy không đồng nghĩa dữ liệu mới

Một job chạy mỗi ngày vẫn có thể đọc source snapshot cũ hoặc nguồn chưa hoàn chỉnh. Cần kiểm source watermark/freshness và cohort maturity trước khi publish.

### 26.4. Backfill phải là chế độ được thiết kế

Backfill một khoảng lịch sử có thể tạo tải lớn, cập nhật outputs đã công bố và kích hoạt alerts. Cần xác định partition, idempotency, run IDs, concurrency limits, approval và cách thông báo. Không chạy backfill rộng chỉ vì một script nhận tham số date range.

## 27. Testing: kiểm mã và kiểm dữ liệu

Một dự án tái lập nên có nhiều tầng tests:

1. **Unit tests:** function tính metric, parse date, transform nhỏ.
2. **Schema tests:** columns, types, nullability.
3. **Key/grain tests:** unique IDs, duplicate rate.
4. **Business-rule tests:** eligibility, windows, cancellations.
5. **Reconciliation tests:** totals khớp source/partition.
6. **Integration tests:** các bước pipeline nối đúng.
7. **Regression tests:** output không thay đổi ngoài dự kiến.
8. **Access/security tests:** quyền và export behavior.
9. **Reproducibility test:** clean environment chạy lại từ snapshot cố định.
10. **Smoke tests:** pipeline hoạt động với sample nhỏ trước khi chạy lớn.

### 27.1. Golden data fixtures

Dùng tập dữ liệu nhỏ, **synthetic hoặc đã được phép**, có kết quả kỳ vọng để test logic. Không đưa PII production vào repository chỉ để tạo test fixture.

### 27.2. Tolerance và regression

Với floating-point hoặc ML, có thể so trong tolerance đã nêu, nhưng tolerance phải phản ánh sai số chấp nhận được về nghiệp vụ. Không tăng tolerance chỉ để test pass khi kết quả thay đổi đáng kể.

### 27.3. Test không thể chứng minh mọi thứ

Unit tests pass không chứng minh source đầy đủ, randomization hợp lệ hoặc metric có ý nghĩa kinh doanh. Kết hợp code tests với data validation, domain review và source reconciliation.

## 28. Logging và observability: biết pipeline đã làm gì

Một log tốt giúp trả lời **bước nào chạy, dùng run ID nào, input/output nào, mất bao lâu và lỗi ở đâu**. Nó không nên trở thành nơi dump toàn bộ dữ liệu.

### 28.1. Structured logging

Thay vì chỉ ghi:

~~~text
Done
~~~

nên ghi các trường có cấu trúc:

~~~json
{
  "timestamp": "2026-12-01T01:16:42Z",
  "level": "INFO",
  "run_id": "booking-weekly__20261201T011500Z__a1b2c3d",
  "step": "build_processed",
  "dataset_id": "bookings_processed_v001",
  "input_rows": 10000,
  "output_rows": 9850,
  "duration_seconds": 18.4,
  "status": "succeeded",
  "quality_status": "passed"
}
~~~

Đây là log **giả định**. Trong hệ thống thực, phải xem access class và tránh ghi row values, user IDs, raw SQL parameters nhạy cảm hoặc secrets.

### 28.2. Metrics vận hành

Một pipeline có thể theo dõi:

- Run success/failure rate.
- Duration theo từng step.
- Input/output row counts.
- Data freshness/lag và source watermark.
- Duplicate/null/schema drift rates.
- Quarantine/rejected rows.
- Backfill volume và compute cost.
- Time-to-detect và time-to-restore.
- Số output được publish/partial.

Các metric này giúp phân biệt **pipeline xanh** với **dữ liệu thực sự đáng tin**.

### 28.3. Alert có hành động

Alert nên nêu:

1. Run ID và bước lỗi.
2. Dataset/source bị ảnh hưởng.
3. As-of/watermark và mức lag.
4. Mức độ/consumer chịu ảnh hưởng.
5. Owner/on-call và runbook.
6. Hành động tạm thời: dừng publish, quarantine, retry hay rollback.

Alert “job failed” không đủ nếu người trực không biết output nào đã được tạo một phần.

## 29. Documentation: README, data dictionary và runbook

### 29.1. README trả lời câu hỏi bắt đầu

Một README tốt cho dự án phân tích nên có:

- Dự án trả lời câu hỏi kinh doanh nào?
- Phạm vi, owner và người dùng.
- Cấu trúc thư mục.
- Nguồn dữ liệu, quyền và cách yêu cầu truy cập.
- Cách dựng environment.
- Cách cấu hình snapshot/date range.
- Lệnh chạy từ đầu.
- Các bước pipeline và outputs.
- Tests/quality gates.
- Hạn chế và known issues.
- Cách báo lỗi, liên hệ owner.

### 29.2. Data dictionary

| Field | Ví dụ định nghĩa |
|---|---|
| `booking_id` | ID duy nhất của booking theo source contract |
| `booking_started_at` | Thời điểm booking start theo event time |
| `region_at_start` | Region được gán tại start |
| `first_valid_confirmed_at` | Timestamp confirmation hợp lệ đầu tiên |
| `confirmed_within_24h` | Boolean theo rule inclusive 24h |
| `cohort_week` | Tuần chứa booking start theo timezone contract |

Một dictionary cần có **type, nullable, grain, source, allowed values, units và semantics**. Đừng chỉ ghi tên cột.

### 29.3. Methodology và runbook khác nhau

- **Methodology:** giải thích câu hỏi, định nghĩa, giả định, estimator, giới hạn.
- **Runbook:** hướng dẫn thao tác khi chạy, lỗi, recovery, escalation.
- **Data dictionary:** mô tả fields và dataset contract.
- **Changelog:** ghi thay đổi định nghĩa, schema, pipeline và outputs.

Một file README dài không nhất thiết thay được bốn tài liệu có mục đích riêng.

## 30. Backup, retention và phục hồi

### 30.1. Backup cần bảo vệ những gì?

Không chỉ raw files. Cần xem:

- Raw snapshots và manifests.
- Code/config/lockfiles.
- Processed datasets cần lưu lâu.
- Output đã được phê duyệt.
- Model artifacts và evaluation.
- Metadata/lineage/run logs.
- Catalog/permissions/configuration nếu thuộc scope backup.

### 30.2. Retention theo mục đích và quy định

Không giữ mọi file vô hạn chỉ để “phòng khi cần”. Retention phải cân nhắc audit, reproducibility, storage cost, privacy, legal hold và source policy. Khi hết hạn, deletion phải áp dụng tới **replicas, caches, exports và backups** theo quy trình được duyệt.

### 30.3. Restore drill

Backup chỉ đáng tin khi đã thử restore. Một restore drill có thể kiểm:

1. Có tìm được snapshot đúng theo dataset ID/run ID không?
2. Hash có khớp manifest không?
3. Có quyền/credentials hợp lệ để đọc không?
4. Environment/code/config có thể dựng lại không?
5. Pipeline chạy được từ snapshot đã khôi phục không?
6. Output reconciliation có đạt không?
7. Có biết báo cáo/consumer nào cần phát hành lại không?

Không thể khôi phục dữ liệu bị xóa hợp lệ chỉ để phục vụ phân tích nếu việc đó vi phạm retention/deletion policy.

## 31. Collaboration và bàn giao

Một dự án nhiều người cần thống nhất:

- Folder ownership và naming.
- Branch/PR/review rules.
- Data access request.
- Dataset contracts.
- Code owners/approvers.
- Environment setup.
- Run ID và output convention.
- Changelog và deprecation.
- Incident channels/on-call.
- Handoff criteria.

### 31.1. Không để mỗi analyst tạo một “bản sạch” khác nhau

Nếu mỗi notebook tự deduplicate hoặc tự map region, kết quả sẽ lệch. Tạo **canonical transformation** được quản lý version; các analyst dùng chung hoặc ghi rõ lý do khi cần một population khác.

### 31.2. Bàn giao một dự án không chỉ là gửi notebook

Gói bàn giao nên có:

- Repository/commit hoặc release tag.
- Dataset IDs và access route (không gửi raw data không được phép).
- Lockfile và lệnh setup.
- Config mẫu.
- Pipeline entry point.
- Output manifest.
- Tests/validation evidence.
- README/data dictionary/methodology.
- Runbook, owner và backup.
- Known limitations/next review.

### 31.3. Ownership khi người viết rời dự án

Mỗi tài sản quan trọng cần owner role/team và người thay thế. Credentials phải được quản lý tập trung; không dựa vào token cá nhân của người đã nghỉ. Chạy lại phải dùng service identity được duyệt, không mượn tài khoản cá nhân.

## 32. Case xuyên suốt: booking analysis snapshot (hư cấu)

Tình huống minh họa: nhóm phân tích muốn tính tỷ lệ booking được xác nhận trong24h theo tuần và vùng, rồi xuất bảng cho executive summary.

### 32.1. Input snapshot

- Snapshot ID: `bookings_raw_2026_11_30_v001`.
- Event range: **01/11/2026 00:00 đến 01/12/2026 00:00**, end-exclusive.
- As-of: **30/11/2026 23:59 +07**.
- Extracted-at: **01/12/2026 01:15 +07**.
- Timezone: **Asia/Ho_Chi_Minh**.
- Row count giả định: **10.000 raw event rows**.
- File format: Parquet.
- Hash: placeholder trong manifest; cần tính từ bytes thực.
- Source status: giả định extraction complete; phải kiểm watermark trước khi publish.

### 32.2. Data layers của case

| Layer | Dataset ID giả định | Grain |
|---|---|---|
| Raw | `bookings_raw_2026_11_30_v001` | Source event row |
| Interim | `booking_events_staged_run_a1b2` | Parsed event row |
| Processed | `booking_starts_processed_v001` | One eligible booking start |
| Analysis | `booking_week_region_metrics_v001` | One week-region aggregate |
| Output | `booking_summary_run_a1b2` | Published report package |

Không được ghi “10.000 bookings” khi đó là **10.000 raw event rows**. Một booking có thể có nhiều events; số booking starts hợp lệ chỉ xác định sau canonicalization/dedup theo contract.

### 32.3. Pipeline logic

1. Kiểm manifest, checksum, schema và event range của raw snapshot.
2. Parse timestamps với timezone và reject invalid records có lý do.
3. Chuẩn hóa event names/status và map IDs theo canonical rules.
4. Deduplicate theo event ID/booking ID và business event semantics.
5. Xây một hàng trên mỗi eligible booking start.
6. Xác định first valid confirmation timestamp.
7. Tính `confirmed_within_24h` với inclusive window.
8. Gán cohort week theo booking start và Asia/Ho_Chi_Minh.
9. Aggregate numerator/denominator theo week-region.
10. Reconcile với raw/canonical totals và chạy quality tests.
11. Publish output theo run ID cùng manifest.
12. Tạo chart/report tham chiếu đúng snapshot, code commit và config.

### 32.4. Các con số chưa được phép suy ra

Từ **10.000 raw event rows** không thể tự suy ra số booking starts, unique users, conversion rate hay confirmation rate. Cần canonical IDs, eligibility rules, numerator/denominator và source completeness. Bài không đưa số thật cho những metrics đó để tránh biến dữ liệu minh họa thành kết luận.

## 33. Ví dụ code: một pipeline nhỏ có input/output rõ

Các đoạn code dưới đây là **mẫu học tập**, không chạy trong quá trình soạn bài. Chúng giả định dataset đã được cấp quyền và canonicalization được thực hiện theo contract.

### 33.1. Đọc config và resolve paths

~~~python
from pathlib import Path
import yaml
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

def load_config(config_path: Path) -> dict:
    with config_path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        config = yaml.safe_load(stream)

    if not isinstance(config, dict):
        raise ValueError(
            "Config must be a mapping"
        )

    return config

def get_raw_path(snapshot_id: str) -> Path:
    # In production, resolve a controlled storage URI
    # from a catalog/manifest rather than guessing a filename.
    return (
        PROJECT_ROOT
        / "data"
        / "raw"
        / f"{snapshot_id}.parquet"
    )
~~~

Không hard-code credentials trong config. Trong hệ thống lớn, `snapshot_id` nên resolve qua catalog/storage API có access control, thay vì tin mọi tên file do người dùng truyền.

### 33.2. Kiểm schema và grain sau canonicalization

~~~python
REQUIRED_COLUMNS = {
    "booking_id",
    "booking_started_at",
    "region_at_start",
    "first_valid_confirmed_at",
}

def validate_processed_bookings(
    df: pd.DataFrame,
) -> None:
    missing = REQUIRED_COLUMNS-set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    if df["booking_id"].isna().any():
        raise ValueError(
            "booking_id contains nulls"
        )

    if df["booking_id"].duplicated().any():
        raise ValueError(
            "Expected one row per booking_id"
        )

    if df["booking_started_at"].isna().any():
        raise ValueError(
            "booking_started_at is required"
        )
~~~

Validation này kiểm một phần contract, không thay source reconciliation, event-time validation hoặc review của data owner.

### 33.3. Tính metric theo cùng grain

~~~python
def add_confirmation_flag(
    df: pd.DataFrame,
    window_hours: int = 24,
) -> pd.DataFrame:
    if window_hours <= 0:
        raise ValueError(
            "window_hours must be positive"
        )

    result = df.copy()

    elapsed = (
        result["first_valid_confirmed_at"]
        - result["booking_started_at"]
    )

    result["confirmed_within_window"] = (
        elapsed.ge(pd.Timedelta(0))
        & elapsed.le(
            pd.Timedelta(hours=window_hours)
        )
    )

    return result

def aggregate_week_region(
    df: pd.DataFrame,
) -> pd.DataFrame:
    result = df.copy()

    result["cohort_week"] = (
        result["booking_started_at"]
        .dt.tz_convert("Asia/Ho_Chi_Minh")
        .dt.to_period("W-SUN")
        .dt.start_time
    )

    summary = (
        result.groupby(
            ["cohort_week", "region_at_start"],
            as_index=False,
        )
        .agg(
            starts=("booking_id", "nunique"),
            confirmed=(
                "confirmed_within_window",
                "sum",
            ),
        )
    )

    summary["rate"] = (
        summary["confirmed"]
        / summary["starts"].replace(0, float("nan"))
    )

    return summary
~~~

Trong pandas, thao tác `to_period` có thể loại timezone và tạo cảnh báo; code production nên xử lý rõ local calendar boundaries và kiểm lại tuần bắt đầu/kết thúc. Đoạn code chỉ minh họa cấu trúc function; không thay thế test timezone trên dữ liệu thật.

## 34. Ví dụ code: điều phối pipeline và ghi output có kiểm soát

### 34.1. Một entry point có thể tái chạy

~~~python
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone

@dataclass(frozen=True)
class RunContext:
    run_id: str
    snapshot_id: str
    config_path: Path
    started_at_utc: datetime

def create_run_context(
    run_id: str,
    snapshot_id: str,
    config_path: Path,
) -> RunContext:
    if not run_id or not snapshot_id:
        raise ValueError(
            "run_id and snapshot_id are required"
        )

    if not config_path.is_file():
        raise FileNotFoundError(config_path)

    return RunContext(
        run_id=run_id,
        snapshot_id=snapshot_id,
        config_path=config_path,
        started_at_utc=datetime.now(timezone.utc),
    )
~~~

Trong hệ thống thật, `run_id` thường được tạo từ scheduler/orchestrator hoặc UUID/ULID; không nên dùng timestamp duy nhất nếu có thể chạy song song trong cùng mili-giây. Metadata run phải được lưu ở nơi có quyền và retention phù hợp.

### 34.2. Thứ tự pipeline

~~~python
def run_analysis(context: RunContext):
    config = load_config(context.config_path)
    raw_path = get_raw_path(context.snapshot_id)

    raw_df = pd.read_parquet(
        require_file(raw_path)
    )

    # Each function records its inputs/outputs
    # and applies the declared data contract.
    staged_df = stage_events(raw_df, config)
    validate_staged_events(staged_df, config)

    processed_df = build_booking_starts(
        staged_df, config
    )
    validate_processed_bookings(processed_df)

    metric_df = build_weekly_metrics(
        processed_df, config
    )
    validate_metrics(metric_df, config)

    publish_run_outputs(
        metric_df, context, config
    )
~~~

Các function `stage_events`, `build_booking_starts`, `validate_metrics` và `publish_run_outputs` là **interface minh họa**; cần định nghĩa implementation trong dự án thực. Ví dụ nhấn mạnh một entry point, một config và validation giữa các bước.

### 34.3. Không publish trước khi validation xong

Một nguyên tắc quan trọng là **write → validate → commit/publish**. Nếu validation fail, output nằm ở staging/temporary location và run status phải là failed/partial. Consumer chỉ đọc pointer tới một version đã publish.

## 35. Tự động hóa trong CI/CD

Một CI pipeline cho dự án phân tích có thể:

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["Lint and static checks"]
    B --> C["Unit + schema tests"]
    C --> D["Small synthetic integration run"]
    D --> E{"All checks pass?"}
    E -->|"No"| F["Fail build; report logs"]
    E -->|"Yes"| G["Review / approve"]
    G --> H["Build versioned artifact"]
    H --> I["Deploy scheduler / publish"]
    I --> J["Monitor run and data quality"]
~~~

### 35.1. CI nên chạy gì?

- Format/lint/static type checks nếu có.
- Unit tests không cần dữ liệu nhạy cảm.
- Schema/contract tests với fixtures được phép.
- SQL lint/compile tests nếu có.
- Notebook clean execution trên sample data khi cần.
- Reproducibility smoke test.
- Security/dependency scans theo policy.
- Build/package checks.

### 35.2. CI không nên tự động tải production PII về runner

Runner có thể có logs, caches và artifacts được lưu lâu. Nếu integration test cần dữ liệu thật, phải dùng identity, environment, permission và storage đã được phê duyệt. Dùng synthetic fixtures hoặc sanitized sample khi đủ để kiểm logic.

### 35.3. Deploy scheduler không có nghĩa chạy được mọi dữ liệu

Sau deploy vẫn cần kiểm service identity, secrets, source access, output permissions, schema drift, quotas, concurrency và alert routing. Build xanh chỉ chứng minh checks trong CI đã đạt, không chứng minh source tương lai luôn khỏe.

## 36. Ví dụ R: cấu trúc tương đương

Một project R có thể dùng:

~~~text
booking-analysis-r/
├── README.md
├── renv.lock
├── .Rprofile
├── .gitignore
├── config/
│   └── analysis.yml
├── R/
│   ├── ingest.R
│   ├── clean.R
│   ├── metrics.R
│   └── validate.R
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
├── notebooks/
├── reports/
├── tests/
└── outputs/
~~~

### 36.1. Dùng project-relative paths

~~~r
# Install/use the here package in the locked environment.
library(here)
library(readr)

raw_path <- here(
  "data", "raw", "bookings_snapshot.csv"
)

if (!file.exists(raw_path)) {
  stop("Required snapshot is missing")
}

bookings <- read_csv(
  raw_path,
  show_col_types = FALSE
)
~~~

`here()` tìm project root theo marker của project; không thay thế data catalog hay permission. Đảm bảo package version được quản lý trong `renv.lock`.

### 36.2. Chạy script với config

~~~r
library(yaml)

config <- read_yaml(
  here("config", "analysis.yml")
)

stopifnot(
  config$metrics$confirmation_window_hours > 0
)
~~~

Dù dùng Python hay R, các nguyên tắc vẫn như nhau: **data layers, manifest, code/config separation, locked environment, deterministic parameters, tests và output provenance**.

## 37. Các anti-pattern khiến dự án không tái lập

| Anti-pattern | Vì sao nguy hiểm | Cách thay |
|---|---|---|
| `data.csv` được thay mỗi tuần | Không biết snapshot cũ | Immutable snapshot + manifest |
| Sửa raw tại chỗ | Mất nguồn gốc | Raw read-only, derived layer |
| Hard-code đường dẫn laptop | Người khác không chạy được | Project-relative paths |
| Notebook chứa logic duy nhất | Khó test, khó automation | Tách module/function |
| Không có lockfile | Dependencies trôi | Environment lock |
| Không ghi timezone/as-of | Cohort khác nhau | Explicit time contract |
| Append khi retry | Duplicate outputs | Idempotent partition/merge |
| Dùng `latest` không pin snapshot | Input đổi ngoài ý muốn | Snapshot ID/run manifest |
| Commit raw PII vào Git | Rò rỉ, retention khó | Controlled storage/access |
| Ghi token trong notebook | Secret exposure | Secret manager |
| Không lưu config/seed | Không lặp lại lựa chọn | Versioned parameters |
| Output không có run ID | Không truy nguồn | Output manifest |
| Test chỉ kiểm code | Source có thể sai | Data QA/reconciliation |
| Lấy test set để tune | Evaluation leakage | Freeze test set |
| Dashboard đọc output đang ghi | Partial/corrupt result | Validate rồi publish |
| Xóa dashboard output cũ | Mất audit | Retention/archive policy |

### 37.1. “Chạy lại được trên máy tôi” chưa phải tiêu chí bàn giao

Máy cá nhân có thể giữ package, environment variables, cache, file tạm và quyền truy cập mà dự án không khai báo. Một kiểm tra tốt là **clone sạch trong môi trường mới, lấy snapshot đúng theo ID, dựng environment từ lockfile và chạy từ entry point**.

### 37.2. Đừng nhầm reproducibility với correctness

Có thể tái lập một phép tính sai một cách hoàn hảo. Reproducibility giúp truy lại và lặp lại; correctness cần contract, validation, domain review và source evidence.

## 38. Quy trình tái lập từ một checkout sạch

Một người nhận bàn giao nên có thể làm theo:

1. Clone repository hoặc lấy release tag đã được phê duyệt.
2. Xác nhận commit/release ID.
3. Đọc README, data contract và access instructions.
4. Dựng environment từ lockfile/runtime version.
5. Xin quyền tới snapshot bằng access route được duyệt.
6. Xác minh dataset ID, manifest, checksum, schema và as-of.
7. Chọn config/parameters đã lưu của run cần tái tạo.
8. Chạy smoke tests và unit tests.
9. Chạy pipeline từ CLI/orchestrator entry point.
10. Kiểm output manifest, quality gates và reconciliation.
11. So output với baseline trong tolerance đã công bố.
12. Lưu run ID mới, logs và khác biệt nếu có.
13. Nếu kết quả khác, điều tra snapshot, late arrivals, code/environment, parameters và nondeterminism.
14. Chỉ chia sẻ/publish sau khi người có thẩm quyền xác nhận đúng scope.

### 38.1. Nếu output không giống hệt thì sao?

Đầu tiên phân loại sai khác:

- **Input changed:** snapshot/as-of khác.
- **Code changed:** commit khác.
- **Config changed:** filters/date/threshold/seed khác.
- **Environment changed:** package/runtime/OS khác.
- **Data source changed:** late events/schema/source updates.
- **Nondeterminism:** parallel execution, stochastic algorithm.
- **Output formatting:** rounding/order/metadata.

Không sửa kết quả bằng tay để làm giống bản cũ. Hãy xác định **đâu là lần chạy cần tái tạo**, và chênh lệch nào là hợp lệ/không hợp lệ theo mục tiêu.

## 39. Chọn mức đầu tư theo rủi ro

| Loại dự án | Mức tổ chức phù hợp |
|---|---|
| Khám phá ad hoc, dữ liệu public | README ngắn, notebook sạch, source URL/date, environment |
| Phân tích lặp hàng tuần | Project structure, raw snapshots, manifest, config, scripts, tests |
| KPI executive hoặc báo cáo tài chính | Immutable snapshots, data contract, approvals, reconciliation, run manifest, access control |
| Experiment/A-B test | Assignment snapshot, pre-specified analysis, code/env, outcome window, seed/split, decision log |
| Forecast/model | Point-in-time data, feature/label version, train/test splits, model artifact, backtest |
| Data nhạy cảm/regulated | Controlled storage, least privilege, audit, retention, secure runner, formal recovery |

Không phải cứ dùng DVC, Docker, orchestration platform hay model registry là dự án sẽ chuyên nghiệp. **Công cụ phải phục vụ một yêu cầu tái lập hoặc vận hành cụ thể**, có người sở hữu và chi phí duy trì phù hợp.

## 40. Hoàn thiện ví dụ timezone và manifest validation

### 40.1. Gán cohort week mà không làm mất timezone âm thầm

Trong ví dụ pandas trước đó, `to_period()` có thể bỏ timezone. Một cách rõ ràng hơn là chuyển sang timezone nghiệp vụ, bỏ timezone chỉ trong bước xác định calendar boundary, rồi gắn lại timezone:

~~~python
local_start = (
    processed["booking_started_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
)

week_start_local_naive = (
    local_start
    .dt.tz_localize(None)
    .dt.to_period("W-SUN")
    .dt.start_time
)

processed["cohort_week"] = (
    week_start_local_naive
    .dt.tz_localize("Asia/Ho_Chi_Minh")
)
~~~

Đây là một cách triển khai minh họa. Phải test mốc đầu tuần, cuối tuần, sự kiện sát nửa đêm và DST nếu timezone có daylight-saving. Đừng dùng phép đổi timezone chỉ để làm timestamp hiển thị đẹp; cohort assignment là business rule.

### 40.2. Kiểm checksum khi nạp snapshot

~~~python
def verify_snapshot(
    path: Path,
    expected_sha256: str,
) -> None:
    actual = file_sha256(path)

    if actual.lower() != expected_sha256.lower():
        raise ValueError(
            "Snapshot checksum does not match manifest"
        )
~~~

Checksum mismatch nên dừng pipeline và điều tra file/version/storage. Không cập nhật manifest thành hash mới để “cho qua” nếu chưa xác định lý do file đổi.

### 40.3. Manifest phải được tạo từ output thực

Ví dụ một output writer có thể lưu row count và hash sau khi publish file:

~~~python
import json

def write_output_manifest(
    output_path: Path,
    dataset_id: str,
    run_id: str,
    row_count: int,
    code_revision: str,
) -> dict:
    manifest = {
        "dataset_id": dataset_id,
        "run_id": run_id,
        "path": str(output_path),
        "rows": int(row_count),
        "sha256": file_sha256(output_path),
        "code_revision": code_revision,
    }

    manifest_path = output_path.with_suffix(
        output_path.suffix + ".manifest.json"
    )

    manifest_path.write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return manifest
~~~

Đoạn code cần import `json` và chỉ là minh họa. Trong pipeline thật, manifest cũng cần schema, source snapshot IDs, config, environment, timestamps, validation results và access metadata. Ghi manifest sau khi file đã ghi hoàn tất và kiểm được.

## 41. Một workflow chuẩn từ câu hỏi đến bàn giao

| Bước | Việc làm | Tài sản được tạo/cập nhật | Kiểm tra |
|---|---|---|---|
| **1. Scope** | Chốt business question, population, decision | `docs/methodology.md` | Scope/owner rõ |
| **2. Access** | Xin quyền source và xác định retention | Access record | Least privilege |
| **3. Snapshot** | Extract raw theo time range/as-of | Raw + manifest | Hash/schema/watermark |
| **4. Stage** | Parse/normalize/reject invalid | Interim + logs | Schema/timezone |
| **5. Curate** | Canonicalize/dedup/eligibility | Processed + contract | Grain/unique key |
| **6. Analyze** | Tính metric/model/segment | Code + config | Unit/business tests |
| **7. Validate** | Reconcile và review assumptions | Validation report | Golden tests/tolerance |
| **8. Publish** | Tạo tables/charts/reports | Output package | Run manifest |
| **9. Review** | Peer/domain/decision owner review | Review record | Interpretation/limitations |
| **10. Maintain** | Monitor, backfill, retire | Logs/changelog/runbook | Owner/SLO/retention |

### 41.1. Những thứ cần pin cho một lần chạy

Một lần chạy cần xác định đủ:

\[
Run = f(DataSnapshot,\ CodeRevision,\ Config,\ Environment,\ Parameters)
\]

Đây là biểu diễn khái niệm. Với mô hình stochastic, có thể cần thêm seed và runtime/platform. Với nguồn API/database, cần cả source version/watermark hoặc snapshot reference. Nếu một thành phần thay đổi, run mới phải được nhận diện.

### 41.2. Quy tắc xuất bản

Chỉ publish khi:

- Inputs đã được xác minh và có quyền.
- Pipeline hoàn thành các bước bắt buộc.
- Quality gates pass hoặc exception được owner chấp thuận, có ghi rõ.
- Outputs đã được ghi và có manifest.
- Report/consumer đọc đúng version.
- Run status được cập nhật.
- Owner chịu trách nhiệm vận hành sau publish.

Không dùng alias `latest` để che một run lỗi hoặc partial.

## 42. Các lỗi bàn giao thường gặp và cách khắc phục

### 42.1. “File có rồi” nhưng không biết nguồn

**Triệu chứng:** `processed.csv` có trong folder, nhưng không ai biết source, snapshot hay transformation.

**Khắc phục:** yêu cầu manifest, source IDs, code revision, config version và output lineage; nếu không xác định được, không dùng như canonical input cho quyết định trọng yếu.

### 42.2. “Notebook chạy được” nhưng kernel state cũ

**Triệu chứng:** một cell đọc biến đã được tạo ở lần chạy trước; restart kernel thì lỗi.

**Khắc phục:** restart-and-run-all, tách logic reusable thành module, lưu environment, snapshot và parameters.

### 42.3. “Cùng commit” nhưng kết quả khác

**Triệu chứng:** code không đổi, nhưng output thay đổi theo ngày.

**Khắc phục:** kiểm source table mutable, snapshot/as-of, late events, config defaults, random seed, environment và external API response.

### 42.4. “Job xanh” nhưng output sai

**Triệu chứng:** scheduler báo succeeded nhưng row count tụt, một region mất hoặc denominator bằng0.

**Khắc phục:** quality gates phải nằm **trước publish**; job success không đồng nghĩa business data quality pass.

### 42.5. “Xóa file là xóa dữ liệu”

**Triệu chứng:** PII đã commit rồi được xóa ở branch mới.

**Khắc phục:** coi Git history, cache, artifact, backup và fork là các bản sao; xử lý theo security incident, rotate credentials nếu cần và áp dụng deletion/retention đúng thẩm quyền.

### 42.6. “Một người có thể chạy” nhưng không thể bàn giao

**Triệu chứng:** chỉ người tạo dự án có token, đường dẫn, hoặc kiến thức về cell thứ tự mới chạy được.

**Khắc phục:** service identity được duyệt, runbook, README, owner/backup, clean checkout test và quyền dữ liệu minh bạch.

## 43. Bài tập thực hành

### Quy ước của case

Các câu 1–40 dùng **case booking analysis hư cấu** ở mục32: raw snapshot ID `bookings_raw_2026_11_30_v001`, event range **01/11/2026 00:00 đến 01/12/2026 00:00** theo Asia/Ho_Chi_Minh, as-of **30/11/2026 23:59 +07**, extract lúc **01/12/2026 01:15 +07**, **10.000 raw event rows** trong Parquet. Dataset raw chưa có số booking starts, unique users hay confirmed counts. Những con số đó **không được tự suy ra**. Câu 41–50 là tình huống độc lập. Mọi mã, đường dẫn và dữ liệu đều là ví dụ học tập.

1. Tái lập phân tích có nghĩa gì? Nêu bốn yếu tố cần lưu để người khác chạy lại.
2. Phân biệt reproducibility, automation và orchestration.
3. Kể tên năm lớp của tính tái lập.
4. Trong cấu trúc dự án mẫu, raw, interim, processed và outputs chứa gì?
5. Vì sao raw data nên bất biến?
6. Raw data có đồng nghĩa dữ liệu sạch/đúng không?
7. Nêu ít nhất sáu trường metadata nên có trong raw manifest.
8. Phân biệt event-time range, as-of, extracted-at và source watermark.
9. Checksum SHA-256 giúp xác minh điều gì và không chứng minh điều gì?
10. Vì sao không nên dùng các tên file `data_final_latest2.csv`?
11. Khi nào nên partition dataset? Nêu một rủi ro của partition quá nhỏ.
12. So sánh CSV và Parquet trong bối cảnh phân tích dữ liệu.
13. Một processed dataset cần có những nội dung nào trong data contract?
14. Grain “one row per booking start” khác “one row per event” ra sao?
15. Vì sao `conversion_rate` không phải định nghĩa metric đầy đủ?
16. Nêu ba trách nhiệm nên tách thành module trong `src/`.
17. Vì sao parameters nên nằm trong config thay vì sửa code mỗi lần?
18. Những thông tin nào tuyệt đối không nên ghi vào config được commit?
19. Vì sao absolute paths làm dự án khó tái lập?
20. Một cách resolve project root bằng Python là gì?
21. Lockfile giải quyết vấn đề gì? Nó không bảo đảm điều gì?
22. Trong R, `renv.lock` có vai trò gì?
23. Random seed giúp tái lập phần nào và giới hạn ở đâu?
24. Vì sao phải ghi timezone và end-exclusive date range?
25. Định nghĩa idempotency bằng ví dụ batch pipeline.
26. Vì sao retry một script append có thể nhân đôi dữ liệu?
27. Nêu một cách publish output an toàn sau validation.
28. Một run manifest nên liên kết những thành phần nào?
29. Phân biệt run ID, dataset version, code commit và model version.
30. Vì sao chart/report phải có output provenance?
31. Nêu bốn quy tắc khi chia sẻ notebook.
32. Tại sao SQL cần được version và parameterize?
33. Point-in-time correctness giúp tránh lỗi gì trong forecasting/ML?
34. Phân biệt Git, Git LFS và DVC ở mức khái quát.
35. Vì sao xóa secret khỏi commit mới chưa xử lý hết rò rỉ?
36. Nêu ba cách giảm rủi ro privacy khi tạo dataset phân tích.
37. CI pipeline cho dự án phân tích nên chạy những tests nào?
38. Tại sao “job succeeded” chưa đủ để publish output?
39. Với case mục32, 10.000 là số **raw event rows** hay unique bookings? Có thể suy ra booking starts không?
40. Hãy mô tả pipeline case mục32 từ raw snapshot đến output report, nêu ít nhất bảy bước.
41. **Tình huống độc lập:** cùng một Git commit nhưng kết quả tuần này khác tuần trước. Nêu ít nhất năm nguyên nhân cần kiểm.
42. **Tình huống độc lập:** backup có file và manifest nhưng chưa từng restore. Có thể kết luận hệ thống phục hồi được không? Vì sao?
43. **Tình huống độc lập:** notebook chạy được trên máy tác giả nhưng lỗi trên CI. Nêu thứ tự kiểm tra hợp lý.
44. **Tình huống độc lập:** source thêm cột và đổi kiểu `booking_id`. Những contract/tests nào cần xem?
45. **Tình huống độc lập:** scheduler retry cùng batch hai lần. Nêu ba cơ chế ngăn duplicate output.
46. **Tình huống độc lập:** report output bị ghi đè trước khi validation hoàn tất. Đề xuất cơ chế publish an toàn.
47. **Tình huống độc lập:** một raw file chứa email/phone được commit vào Git. Cần xử lý những nơi lưu bản sao nào?
48. Viết một cấu trúc thư mục tối thiểu cho project phân tích lặp hàng tuần.
49. Viết các trường chính của manifest cho một output đã publish.
50. Viết một **runbook 8–10 bước** để đồng nghiệp tái tạo một report từ clean checkout, không đưa PII hoặc credentials vào Git.

## 44. Gợi ý tự đối chiếu và đáp án

Các đáp án dưới đây áp dụng cho **case hư cấu** trong bài. Câu trả lời có thể khác cách diễn đạt nếu vẫn nêu đúng dữ kiện, phân biệt nguồn với suy luận và không tự tạo ra số chưa được cung cấp.

1. Tái lập là khả năng người khác truy lại và chạy lại quy trình để có kết quả phù hợp tiêu chí. Cần ít nhất **data snapshot, code revision, config/parameters, environment**; thêm output manifest/run ID và validation để kiểm.
2. **Reproducibility** là chạy lại có thể kiểm; **automation** là bước được chạy tự động; **orchestration** là điều phối dependency, thứ tự, retry và trạng thái. Có automation mà không có snapshot/version thì chưa chắc tái lập.
3. **Data, code, environment, parameters, results reproducibility**.
4. **Raw:** đầu vào nguyên trạng; **interim:** bước staging/parse; **processed:** dataset chuẩn hóa theo contract; **outputs:** bảng/biểu đồ/báo cáo/model artifacts.
5. Để giữ bằng chứng nguồn và có thể chạy lại transformation. Sửa raw tại chỗ làm mất khả năng biết kết quả đến từ bản nào.
6. Không. Raw chỉ là bản đầu vào được nhận ở snapshot; có thể chứa duplicates, nulls, invalid timestamps hoặc sai nghiệp vụ.
7. Ví dụ source/system/table, query ID/parameters, event range, as-of, extracted-at, timezone, schema version, row count, size, checksum, watermark, access classification, owner/retention.
8. **Event range:** sự kiện được chọn; **as-of:** mốc dữ liệu được coi là snapshot; **extracted-at:** lúc tạo file; **watermark:** event time nguồn đã bao phủ. Chúng không nhất thiết trùng.
9. Hash giúp phát hiện bytes thay đổi/hỏng so với fingerprint đã ghi. Nó **không chứng minh** dataset đầy đủ, đúng nghiệp vụ, không PII hay được phép sử dụng.
10. Vì không biết version, period, source và semantics; tên “final” không chứng minh final. Dùng dataset ID/snapshot/as-of/version và manifest.
11. Khi dataset lớn và query thường lọc theo partition key như date/region phù hợp. Quá nhiều partition nhỏ tạo small-files overhead và làm metadata/query chậm.
12. CSV dễ đọc/trao đổi nhưng không giữ schema/types tốt, thường lớn hơn. Parquet columnar, nén tốt và giữ schema phù hợp analytics, nhưng cần công cụ đọc và quản lý schema evolution.
13. Dataset ID/name, grain, primary key, columns/types/nullability, unit/timezone, eligibility/exclusions, dedup/null/zero rules, source/lineage, refresh/as-of, owner, tests và version.
14. Một booking có thể phát sinh nhiều event. Event grain đếm từng event row; booking-start grain chỉ một observation cho mỗi eligible booking start theo contract.
15. Thiếu numerator, denominator, population, window, grain, timezone, eligibility, exclusions, source và treatment of missing/zero.
16. Ví dụ `ingest.py`, `clean.py`, `metrics.py`, `validate.py`, `charts.py`; mỗi module có trách nhiệm rõ.
17. Để cùng code chạy trên date range, threshold hay snapshot khác nhau mà không sửa logic; config được version và lưu theo run.
18. Passwords, API keys, tokens, private keys, connection strings và thông tin bí mật. Dùng secret manager/identity được cấp.
19. Mỗi máy có folder khác nhau; CI/scheduler không có path cá nhân. Dùng root tương đối và snapshot/catalog reference.
20. Ví dụ `Path(__file__).resolve().parents[2]`, tùy vị trí module; phải kiểm lại cấu trúc project.
21. Lockfile khóa phiên bản dependency đã resolve để dựng môi trường tương thích. Nó không khóa data snapshot, OS/system libraries, network responses, secrets hay đảm bảo mọi thuật toán deterministic.
22. `renv.lock` ghi package versions và nguồn trong R project, giúp restore môi trường package gần với lần chạy đã ghi.
23. Seed giúp tái tạo chuỗi random/sampling trong môi trường tương thích; không đảm bảo byte-for-byte qua mọi platform, library version, GPU hoặc parallel implementation.
24. Timezone xác định calendar/cohort boundaries; end-exclusive range tránh overlap giữa hai kỳ liền nhau và làm rõ event ở đúng boundary thuộc kỳ nào.
25. Idempotency nghĩa chạy lại cùng batch không nhân đôi tác động. Ví dụ merge theo unique key hoặc replace đúng partition thay vì append vô điều kiện.
26. Retry có thể đọc lại cùng input và append thêm lần nữa, làm duplicate rows/overcount.
27. Ghi vào temporary/versioned location, validate checksum/schema/row counts/tests, rồi atomically replace pointer hoặc commit/publish version mới.
28. Run ID, input dataset/snapshot IDs, code commit, config, environment lock, parameters/seed, timestamps, output IDs/paths, validation status và owner.
29. **Run ID** là một lần chạy; **dataset version** là một snapshot/data artifact; **code commit** là revision mã; **model version** là artifact mô hình được quản lý/phê duyệt.
30. Để biết chart/report được tạo từ snapshot, code, config, environment và metric version nào; nếu không, không truy nguồn hoặc tái tạo được.
31. Ví dụ: restart-and-run-all; pin environment; ghi input snapshot/config/run ID; tách logic vào src; xóa PII/secrets khỏi outputs; không ghi đè raw.
32. Query là một phần logic tạo data; join/filter/window thay đổi denominator. Parameter binding giúp chạy với date/snapshot rõ và tránh SQL injection do nối input string.
33. Tránh dùng thông tin chỉ xuất hiện sau thời điểm dự báo để tạo feature, làm offline score cao giả nhưng không thể có ở inference.
34. **Git** quản lý code/docs nhỏ; **Git LFS** giữ file binary lớn qua storage riêng với pointer trong Git; **DVC** quản lý metadata/hash và pipeline/artifacts gắn với remote storage.
35. Secret vẫn nằm trong lịch sử commit, fork, clone, cache và artifact. Cần revoke/rotate, xử lý history theo quy trình, kiểm replicas và thông báo security owner.
36. Data minimization; pseudonymize khi được phép; controlled storage/RLS; encryption; least privilege; retention/deletion; không commit PII; audit export/backups.
37. Lint/static checks, unit, schema/contract, SQL tests, integration trên synthetic fixtures, notebook clean run khi cần, security/dependency scan, build/package và reproducibility smoke tests.
38. Có thể chạy thành công về kỹ thuật nhưng thiếu region, source stale, duplicate, denominator0 hoặc output partial. Cần quality gates và reconciliation trước publish.
39. **10.000 raw event rows**, không phải 10.000 unique bookings. Không thể suy số booking starts nếu chưa canonicalize/deduplicate theo booking IDs và eligibility.
40. Ví dụ: (1) kiểm raw manifest/hash/schema; (2) parse/timezone; (3) normalize events; (4) dedup/canonicalize; (5) tạo one-row-per-eligible-start; (6) xác định first valid confirmation; (7) tạo confirmed≤24h flag/cohort week; (8) aggregate numerator/denominator; (9) reconcile/tests; (10) publish outputs+manifest.
41. Kiểm snapshot/source table mutable, as-of/watermark/late arrivals, config, environment/package, random seed, API response, locale/timezone và nondeterminism.
42. Không. Chưa từng restore thì chưa chứng minh có thể phục hồi. Cần drill để xác minh snapshot/hash, quyền, environment, code/config, output reconciliation và consumer handoff.
43. Kiểm lần lượt: repository root/relative paths; runtime/package versions/lockfile; secrets/access; config/parameters; notebook kernel state/output; input snapshot/schema; system libraries; test fixture và logs.
44. Schema version/contract, type casting, uniqueness/leading zeros, join keys, primary key, downstream SQL/model, serialization, schema tests và migration/backfill. Không tự cast nếu chưa xác minh semantics.
45. Idempotent upsert/merge theo key; replace partition thuộc run; unique run/batch ID + dedupe; lock/concurrency limit/transactional commit.
46. Ghi output vào staging/versioned path, validate trước, tạo manifest, rồi atomically update pointer/alias. Consumer chỉ đọc run status succeeded.
47. Kiểm repository history, branches/tags, forks/clones, CI logs/artifacts/caches, object storage, backups, notebook outputs và exports. Revoke/rotate secrets nếu có, báo đúng security/privacy owner và áp dụng deletion process.
48. Ví dụ: `README.md, pyproject.toml/lockfile, configs/, data/raw/, data/interim/, data/processed/, src/, sql/, tests/, outputs/, runs/, logs/, docs/`. Có thể rút gọn nếu dự án nhỏ.
49. Output ID/path, run ID, dataset/input snapshots, code commit, config, environment lock, parameters/as-of/timezone, schema/row count/hash, tests/validation, created-at, owner/access class.
50. Một runbook 8–10 bước: (1) clone đúng repo/release; (2) đọc README và contract; (3) xin quyền snapshot; (4) dựng env từ lockfile; (5) kiểm ID/manifest/hash/as-of; (6) nạp config đã lưu; (7) chạy tests; (8) gọi CLI/orchestrator; (9) kiểm output manifest/reconciliation; (10) lưu run ID/logs, review/publish theo quyền. Không copy PII/credentials vào Git hoặc chat.

## 45. Checklist nghiệm thu một dự án phân tích có thể tái lập

### 45.1. Scope và cấu trúc

- [ ] Business question, population, unit of analysis và output được xác định.
- [ ] Có một project root rõ ràng và folder layout có mục đích.
- [ ] Raw/interim/processed/features/outputs được phân biệt.
- [ ] Mỗi dataset có grain và owner.
- [ ] Tên file/dataset có domain, period/snapshot và version.
- [ ] Không có các bản `final_final_latest` không rõ provenance.
- [ ] Không tạo thư mục phức tạp vượt nhu cầu hiện tại.

### 45.2. Dữ liệu và provenance

- [ ] Raw snapshot được giữ nguyên và có access control.
- [ ] Source/table/API, query ID và filters được ghi.
- [ ] Event range, as-of, extracted-at và timezone được phân biệt.
- [ ] Manifest có dataset ID, schema, row count, size và checksum.
- [ ] Watermark/completeness status được lưu.
- [ ] Processed dataset có contract/grain/keys/columns/rules.
- [ ] Có dedup, null, range, eligibility và reconciliation tests.
- [ ] Late arrivals/backfills có snapshot/restatement history.
- [ ] Không suy unique entities từ raw event row count.
- [ ] Data access, license, retention và classification được ghi.

### 45.3. Code, config và environment

- [ ] Logic tái sử dụng được tách khỏi notebook.
- [ ] SQL và code được version trong repository.
- [ ] Parameters/date range/thresholds nằm trong config có validation.
- [ ] Không hard-code path theo máy cá nhân.
- [ ] Environment runtime/dependencies có lockfile phù hợp.
- [ ] Python/R version và system requirements cần thiết được ghi.
- [ ] Random seed, timezone, locale và sorting rules được lưu.
- [ ] Không commit secrets, credentials hoặc PII.
- [ ] `.gitignore` đã được kiểm; file đã track không bị coi là an toàn chỉ vì thêm ignore rule.
- [ ] Version code riêng với version dataset, metric, model và report.

### 45.4. Pipeline và automation

- [ ] Có entry point/CLI và thứ tự pipeline rõ.
- [ ] DAG/dependencies được khai báo.
- [ ] Các bước có input/output/schema rõ.
- [ ] Retry an toàn, idempotency và concurrency được xử lý.
- [ ] Temporary outputs chỉ publish sau validation.
- [ ] Run ID liên kết input snapshots, code, config và environment.
- [ ] Logs/metrics/alerts có owner và runbook.
- [ ] Scheduler kiểm source freshness/maturity, không chỉ giờ chạy.
- [ ] Backfill có partition, concurrency, approvals và output policy.
- [ ] CI chạy lint, tests, smoke/integration phù hợp.
- [ ] Integration runner có quyền được duyệt và không tải PII tùy tiện.

### 45.5. Outputs và bàn giao

- [ ] Output có run ID, dataset IDs, code revision và config.
- [ ] Có as-of, timezone, schema, row count và hash khi phù hợp.
- [ ] Có validation summary và status.
- [ ] Chart/report có title, units, metric definition và source.
- [ ] Analysis outputs không bị làm tròn trước khi dùng tính tiếp.
- [ ] Notebook chạy được từ kernel sạch.
- [ ] README/data dictionary/methodology/runbook có nội dung đủ.
- [ ] Clean checkout test được thực hiện trong môi trường mới.
- [ ] Owner, backup và access route được ghi.
- [ ] Hạn chế, known issues và cách báo lỗi được bàn giao.

### 45.6. Security, backup và maintenance

- [ ] Least privilege áp dụng ở source, storage, runner, exports và backups.
- [ ] PII được tối thiểu hóa; pseudonymization không bị gọi nhầm anonymization.
- [ ] Secrets được cấp qua cơ chế an toàn và có rotation.
- [ ] Logs/metadata không ghi sensitive values.
- [ ] Retention/deletion áp dụng cả cache, replica và export theo policy.
- [ ] Backup bao gồm metadata/manifest/lockfile cần thiết.
- [ ] Restore drill được thử và có bằng chứng.
- [ ] Dashboard/output cũ được archive/deprecate theo dependency inventory.
- [ ] Có người sở hữu xử lý incident và quality drift.
- [ ] Không publish khi quality gates fail hoặc output partial chưa được phê duyệt.

## 46. Tổng kết

Một dự án phân tích có thể tái lập phải trả lời được **dữ liệu nào đã được dùng, dữ liệu đã biến đổi thế nào, mã và cấu hình nào đã chạy, môi trường nào đã tạo kết quả, và output nào tương ứng với lần chạy đó**. Cấu trúc thư mục làm rõ ranh giới giữa **raw, interim, processed, code, config, tests và outputs**. Manifest và checksum giúp nhận diện snapshot; data contract mô tả grain/semantics; lockfile và parameters giữ môi trường/lựa chọn; run ID và output manifest nối các thành phần thành một chuỗi provenance.

Trong case booking **hư cấu**, snapshot có **10.000 raw event rows** cho khoảng **01/11–01/12/2026**, as-of **30/11/2026 23:59 +07**, extract **01/12/2026 01:15 +07**. Chừng đó chỉ cho biết kích thước raw extract; chưa thể kết luận có 10.000 bookings hoặc tính conversion. Pipeline cần kiểm snapshot/schema, parse timezone, canonicalize và deduplicate, tạo một hàng cho mỗi booking start hợp lệ, tính outcome theo cửa sổ, aggregate theo cohort-region, reconcile và publish kèm manifest/run ID. Đầu ra chỉ đáng dùng khi dữ liệu, mã, config, environment và quality checks có thể truy vết.

Tái lập không đồng nghĩa tự động hóa, và **chạy lại được không đồng nghĩa kết quả đúng**. Một scheduler có thể chạy đều nhưng đọc dữ liệu mutable; một notebook có thể chạy nhưng phụ thuộc hidden state; một test có thể pass nhưng source thiếu region. Vì vậy cần kết hợp immutable snapshots, lineage, data QA, versioning, idempotency, clean-run tests, access control, logs, restore drills và owner rõ ràng. Chỉ thêm Docker, DVC hay orchestrator khi công cụ giải quyết nhu cầu thực tế và có người duy trì.

**Ghi nhớ cuối bài:** giữ dữ liệu gốc, biến đổi bằng mã có version, lưu cấu hình/môi trường, kiểm đầu vào và đầu ra, gắn run ID/provenance, rồi mới publish. Khi một đồng nghiệp có thể lấy đúng snapshot được phép, dựng lại môi trường, chạy pipeline và giải thích được mọi khác biệt, dự án mới thực sự sẵn sàng để tái lập và bàn giao.









