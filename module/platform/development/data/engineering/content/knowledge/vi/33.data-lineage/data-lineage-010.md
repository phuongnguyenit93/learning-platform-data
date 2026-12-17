# Sử dụng lineage để hỗ trợ kiểm toán và tái lập kết quả

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Dùng **data lineage** để giải thích một số liệu đến từ nguồn nào, được xử lý ra sao, bởi phiên chạy nào và dựa trên bằng chứng nào.
2. Phân biệt **khả năng truy vết để kiểm toán** với **khả năng tái lập kết quả**, đồng thời nhận ra những điều lineage tự nó chưa chứng minh được.
3. Thiết kế bộ metadata tối thiểu cho một quy trình ETL/ELT có thể điều tra, đối chiếu và chạy lại có kiểm soát.
4. Thực hành lần theo các phụ thuộc cấp dataset, cột và lần thực thi khi số liệu có tranh chấp.
5. Áp dụng tư duy này cho kho dữ liệu và lakehouse vận hành bằng dbt, Spark, công cụ điều phối và kiểm tra chất lượng dữ liệu.

Bài học thuộc chủ đề **Nguồn gốc dữ liệu** trong module **DATA_ENGINEERING**: thiết kế kho dữ liệu/lakehouse, xây dựng pipeline thu thập và biến đổi theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành DataOps.

## 1. Kiểm toán và tái lập đặt ra hai yêu cầu khác nhau

**Kiểm toán (auditability)** yêu cầu đưa ra **chuỗi bằng chứng có thể kiểm tra** về một kết quả: nguồn, quy tắc biến đổi, người hoặc dịch vụ kích hoạt, thời điểm, phiên chạy, chất lượng dữ liệu, các thay đổi và quyền truy cập. Câu hỏi mẫu: “Báo cáo doanh thu ngày 30/11 lấy dữ liệu từ đâu, áp dụng tỷ giá nào, do lần chạy nào xuất bản?”

**Tái lập kết quả (reproducibility)** yêu cầu có thể **tạo lại kết quả trong điều kiện đã xác định**. Câu hỏi mẫu: “Nếu chạy lại đúng dữ liệu, logic và tham số của lần công bố, chúng ta có thu được cùng doanh thu 487.500 VND không?”

Hai khái niệm liên quan nhưng không đồng nhất:

| Nội dung | Hỗ trợ kiểm toán | Hỗ trợ tái lập |
| --- | --- | --- |
| Mục đích | Chứng minh quá trình tạo và công bố số liệu | Thực thi lại để kiểm chứng kết quả |
| Bằng chứng quan trọng | Lineage, event/log, người chịu trách nhiệm, phê duyệt, kiểm thử và lịch sử thay đổi | Phiên bản nguồn, code, cấu hình, tham số, môi trường và cách ghi đầu ra |
| Kết quả đầu ra | Hồ sơ truy vết có thể được kiểm tra độc lập | Kết quả chạy lại và phép so sánh với kết quả gốc |
| Điều lineage **không** tự bảo đảm | Nguồn là đúng, chứng từ thật, quyền truy cập hợp lệ | Snapshot còn tồn tại, phép tính tất định, môi trường chạy tương đương |

Lineage là **bản đồ quan hệ và lịch sử thực thi**. Một bằng chứng kiểm toán hoàn chỉnh còn cần log đáng tin cậy, kiểm soát truy cập, quy trình quản trị và khả năng bảo toàn dữ liệu gốc. Tái lập còn cần lưu được các thành phần đầu vào có ảnh hưởng đến kết quả; chỉ lưu tên bảng hoặc mã nguồn là chưa đủ.

### Ba lớp lineage cần kết hợp

- **Dataset lineage:** `raw.orders → mart.daily_revenue_vnd` và `ref.fx_rates → mart.daily_revenue_vnd`. Hữu ích để xác định nguồn và đầu ra chịu ảnh hưởng.
- **Column lineage:** `revenue_vnd` được tính từ `amount_usd` và `vnd_per_usd`; `status` quyết định bản ghi được chọn. Hữu ích để chứng minh quy tắc tính toán và đánh giá tác động thay đổi.
- **Run lineage:** phiên chạy `run_id` nào đã đọc **phiên bản** nguồn nào, dùng tham số gì, và commit đầu ra nào. Hữu ích để gắn kết quả công bố với sự kiện thực tế.

Dataset/column lineage có thể được **suy ra từ định nghĩa** như SQL, manifest dbt hoặc query plan. Run lineage cần thông tin **đã quan sát lúc thực thi**; không được coi một cạnh trong DAG là bằng chứng một lần chạy đã đọc hoặc ghi dữ liệu thành công.

## 2. Ví dụ xuyên suốt: số liệu doanh thu cần giải trình

Giả sử hệ thống bán hàng công bố doanh thu đã thanh toán quy đổi sang VND cho ngày nghiệp vụ **2026-11-30**. Ba dataset:

- `raw.orders`: đơn hàng đầu vào; các cột `order_id`, `paid_date`, `status`, `amount_usd`. Tiền là giá trị `DECIMAL(18,2)`, ngày nghiệp vụ đã chuẩn hóa về `Asia/Ho_Chi_Minh`.
- `ref.fx_rates`: tỷ giá tham chiếu; các cột `rate_date`, `from_currency`, `to_currency`, `vnd_per_usd`. Mỗi bộ khóa (ngày, đồng nguồn, đồng đích) phải duy nhất.
- `mart.daily_revenue_vnd`: báo cáo; gồm `business_date`, `revenue_vnd` và `paid_orders`.

Bộ dữ liệu sau **chỉ là giả định để học**, không phản ánh hệ thống thật.

| Dữ liệu `raw.orders` tại snapshot `orders-v184` | `paid_date` | `status` | `amount_usd` |
| --- | --- | --- | ---: |
| `O-101` | 2026-11-30 | PAID | 12.50 |
| `O-102` | 2026-11-30 | PAID | 7.00 |
| `O-103` | 2026-11-30 | CANCELLED | 99.00 |

Tại snapshot `rates-v37`, tỷ giá USD → VND cho ngày 2026-11-30 là **25.000 VND/USD**. Giá trị phải tính là:

\[
(12{,}50 + 7{,}00)\times25.000
= 19{,}50\times25.000
= 487.500\ \text{VND}.
\]

Đơn `O-103` bị loại vì trạng thái `CANCELLED`. Kết quả mong đợi cho ngày 2026-11-30 là **`revenue_vnd = 487500`**, **`paid_orders = 2`**.

SQL minh họa logic nghiệp vụ:

~~~sql
WITH paid AS (
    SELECT
        order_id,
        paid_date,
        CAST(amount_usd AS DECIMAL(18, 2)) AS amount_usd
    FROM raw.orders
    WHERE status = 'PAID'
      AND paid_date = DATE '2026-11-30'
),
rate AS (
    SELECT rate_date, vnd_per_usd
    FROM ref.fx_rates
    WHERE from_currency = 'USD'
      AND to_currency = 'VND'
)
SELECT
    p.paid_date AS business_date,
    SUM(
        CAST(p.amount_usd * r.vnd_per_usd AS DECIMAL(24, 0))
    ) AS revenue_vnd,
    COUNT(DISTINCT p.order_id) AS paid_orders
FROM paid AS p
JOIN rate AS r
    ON p.paid_date = r.rate_date
GROUP BY p.paid_date;
~~~

SQL này nhằm giải thích **phép biến đổi**, không tự cố định snapshot của các bảng. Trong một hệ thống thực, cần ràng buộc cách đọc `raw.orders` và `ref.fx_rates` về đúng phiên bản đầu vào được ghi trong manifest của lần chạy. Chi tiết truy vấn phiên bản phụ thuộc engine và định dạng bảng.

Điều kiện để kết quả ví dụ đúng: `order_id` duy nhất trong phạm vi nguồn, mỗi ngày có đúng một tỷ giá phù hợp, không có số tiền null/bất hợp lệ, tỷ giá là số nguyên VND/USD và phương pháp làm tròn được công bố. Nếu một ngày thiếu tỷ giá, không nên để `INNER JOIN` âm thầm loại các đơn hàng rồi vẫn cho job “thành công”; kiểm tra chất lượng phải chặn xuất bản.

### Đồ thị nguồn gốc cần lưu

~~~mermaid
flowchart LR
    ORD["raw.orders<br/>snapshot orders-v184"] --> JOB["Job: daily_revenue_vnd<br/>run: run-20261201-01"]
    FX["ref.fx_rates<br/>snapshot rates-v37"] --> JOB
    JOB --> OUT["mart.daily_revenue_vnd<br/>snapshot revenue-v82"]
    JOB -. "thông tin thực thi" .-> EVID["Run manifest + logs<br/>tests + commit record"]
~~~

Ở cấp cột, `revenue_vnd` phụ thuộc trực tiếp vào `raw.orders.amount_usd` và `ref.fx_rates.vnd_per_usd`. Các cột `status`, `paid_date`, `rate_date`, `from_currency`, `to_currency` cũng ảnh hưởng kết quả thông qua lọc hoặc ghép. Do đó hồ sơ kiểm toán không thể chỉ liệt kê hai cột tham gia phép nhân.

## 3. Cấu thành một bộ bằng chứng lineage có thể kiểm tra

Một **evidence bundle** là tập metadata liên kết được với nhau cho một bản công bố hoặc lần chạy. Tối thiểu nên trả lời sáu câu hỏi:

| Câu hỏi kiểm toán | Metadata/bằng chứng đề xuất | Khi thiếu thì có rủi ro gì? |
| --- | --- | --- |
| **Số liệu nào?** | Tên dataset, khóa hoặc phân vùng đích, phiên bản commit, định nghĩa chỉ tiêu | Không biết đang giải trình bản công bố nào |
| **Đến từ đâu?** | Dataset và phiên bản/snapshot nguồn, khoảng dữ liệu, phiên bản tài liệu tham chiếu | Nguồn cập nhật làm mất trạng thái đã dùng |
| **Được tính thế nào?** | Mã/SQL đã biên dịch, Git commit, manifest dbt, ánh xạ cột, tham số | Không thể phân biệt các phiên bản quy tắc tính |
| **Ai chạy, khi nào?** | Job, `run_id`, attempt, tác nhân kích hoạt, UTC timestamps, môi trường | Gộp nhầm các lần chạy hoặc thiếu trách nhiệm truy vết |
| **Chất lượng ra sao?** | Data-quality assertions, kết quả test, row count, cảnh báo, xử lý ngoại lệ | Job kết thúc thành công nhưng dữ liệu sai |
| **Bản nào được công bố?** | Giao dịch/commit đích, trạng thái publish, bản ghi phê duyệt nếu áp dụng | Không chứng minh được output đã xuất bản chính là bản đã kiểm tra |

Lưu ý **thời điểm chạy** khác **ngày nghiệp vụ**. Chạy ngày 2026-12-01 có thể tạo báo cáo cho 2026-11-30. Audit cũng cần phân biệt `run_id` với `attempt` khi có retry hoặc chạy lại để sửa lỗi.

### Manifest minh họa của một lần chạy

Các định danh và số liệu sau là **giả định**; chuỗi `<digest-...>` là chỗ giữ chỗ cho checksum thực, không phải checksum đã được tính.

~~~json
{
  "job": {
    "namespace": "prod.finance",
    "name": "daily_revenue_vnd",
    "source_revision": "git:6d17c29",
    "compiled_sql_sha256": "<digest-compiled-sql>",
    "runtime_image_digest": "<digest-runtime-image>"
  },
  "run": {
    "run_id": "run-20261201-01",
    "attempt": 1,
    "triggered_by": "svc-scheduler",
    "started_at_utc": "2026-12-01T01:04:12Z",
    "ended_at_utc": "2026-12-01T01:07:45Z",
    "status": "SUCCEEDED",
    "business_date": "2026-11-30",
    "business_timezone": "Asia/Ho_Chi_Minh"
  },
  "inputs": [
    {
      "dataset": "raw.orders",
      "snapshot_id": "orders-v184"
    },
    {
      "dataset": "ref.fx_rates",
      "snapshot_id": "rates-v37"
    }
  ],
  "output": {
    "dataset": "mart.daily_revenue_vnd",
    "business_date": "2026-11-30",
    "committed_snapshot_id": "revenue-v82",
    "row_count": 1,
    "canonical_content_sha256": "<digest-output-content>"
  },
  "quality": {
    "orders_unique": "PASS",
    "fx_rate_unique": "PASS",
    "fx_rate_complete": "PASS",
    "revenue_nonnegative": "PASS",
    "expected_output_date": "PASS"
  },
  "evidence": {
    "job_logs": "log-ref:run-20261201-01",
    "test_report": "test-ref:run-20261201-01",
    "publish_record": "commit-ref:revenue-v82"
  }
}
~~~

**Phân biệt metadata được tuyên bố và bằng chứng được quan sát:** cấu hình `inputs` ghi “dự kiến đọc snapshot X” chưa đủ. Với pipeline kiểm toán được, phải đối chiếu actual read snapshot từ engine, log hoặc khả năng truy vết của storage; đối chiếu output commit thực tế và thời điểm commit. Nếu hệ thống chỉ ghi được tên bảng mà không biết phiên bản, hãy để trạng thái “chưa xác minh phiên bản”, không điền phiên bản suy đoán.

Nếu dùng chuẩn sự kiện như **OpenLineage**, có thể phát sự kiện về job, run, input và output dataset, kèm các facets metadata mà runtime/integration hỗ trợ. Không phải mọi tích hợp đều phát đầy đủ snapshot, column lineage hoặc checksum; phải kiểm tra từng nguồn metadata. Trong dbt, `manifest.json` hỗ trợ mô tả mô hình và phụ thuộc, `run_results.json` hỗ trợ thông tin thực thi/kiểm thử. Trong Spark, query plan, event log và lịch sử commit của bảng lakehouse có thể cung cấp các mảnh bổ sung. Công cụ điều phối liên kết các mảnh này theo job/run.

## 4. Quy trình dùng lineage để kiểm toán một kết quả

Giả sử bộ phận tài chính hỏi: “Vì sao báo cáo đã công bố ngày 2026-11-30 bằng 487.500 VND?”

### Bước 1 — Xác định đúng bản kết quả được hỏi

Lấy tên chỉ tiêu, ngày nghiệp vụ và **phiên bản xuất bản**: `mart.daily_revenue_vnd`, `business_date=2026-11-30`, `revenue-v82`. Không trả lời chỉ từ giá trị đang nhìn thấy trong bảng hiện tại vì bảng có thể đã được sửa sau đó.

### Bước 2 — Truy ngược dataset và column lineage

Từ bảng đích, tìm job tạo ra nó và các nguồn `raw.orders`, `ref.fx_rates`. Từ `revenue_vnd`, truy các cột tính giá trị và các điều kiện lọc, ghép, nhóm. Nếu định nghĩa logic đã thay đổi, lấy đúng **phiên bản code** của lần chạy, không lấy bản HEAD hiện tại.

### Bước 3 — Gắn output với run thực sự đã commit

Dựa trên lịch sử bảng đích hoặc publish record, xác định `run-20261201-01` là lần chạy tạo `revenue-v82`. Một lần chạy `FAILED` hoặc một attempt chỉ ghi vào vùng tạm không được xem là nguồn gốc của bản công bố. Nếu có nhiều run cùng ngày, cần truy run **cuối cùng đã publish đúng phiên bản đang giải trình**.

### Bước 4 — Xác minh nguồn và phép tính

Đối chiếu các snapshot `orders-v184` và `rates-v37`, kiểm tra ba đơn hàng, trạng thái thanh toán, tỷ giá, điều kiện join, phép nhân và tổng. Từ dữ liệu ví dụ:

- `O-101`: 12,50 × 25.000 = 312.500 VND.
- `O-102`: 7,00 × 25.000 = 175.000 VND.
- `O-103`: trạng thái `CANCELLED`, không được cộng.
- Tổng: **487.500 VND**, số đơn hợp lệ: **2**.

Lưu một truy vấn đối soát hoặc artifact tính toán để người kiểm tra có thể tự thực hiện lại. Không nên chỉ chụp màn hình báo cáo vì màn hình không chứng minh được nguồn và điều kiện tính.

### Bước 5 — Xem chất lượng, ngoại lệ và quyền công bố

Kiểm tra test về uniqueness, completeness, phạm vi giá trị, số dòng, tỷ giá thiếu, số tiền âm, log lỗi và ngoại lệ đã được chấp thuận. Nếu phải có phê duyệt trước khi công bố, liên kết bản ghi phê duyệt với output commit cụ thể. Ghi rõ test nào chạy, test nào không chạy; “job success” không đồng nghĩa “mọi kiểm soát đều đã đạt”.

### Bước 6 — Đóng gói bằng chứng có thể truy cập lại

Tạo một bộ tham chiếu thống nhất tới manifest, compiled SQL/code revision, snapshot, quality report, log/run và publish record. Bảo quản bằng chứng theo chính sách lưu giữ; kiểm soát ai có quyền sửa/xóa; ghi nhận thay đổi và bảo vệ tính toàn vẹn bằng cơ chế phù hợp (ví dụ lưu trữ bất biến, nhật ký chỉ-ghi-thêm hoặc chữ ký/checksum có kiểm soát). **Hash chỉ giúp phát hiện khác biệt; nó không tự chứng minh một người có quyền hợp pháp để phê duyệt hoặc dữ liệu nguồn là chính xác.**

## 5. Quy trình tái lập kết quả có kiểm soát

**Định nghĩa “tái lập” trước khi chạy:** tái lập số học cho cùng một ngày, hay tái lập chính xác từng byte file? Hai mức này khác nhau. Trong kho dữ liệu, thường kiểm tra **tương đương ngữ nghĩa** (cùng khóa, cùng giá trị đã chuẩn hóa, cùng điều kiện tính) thay vì yêu cầu file Parquet có byte giống nhau sau một lần chạy Spark khác.

### Các bước thực hiện

1. **Chọn một kết quả gốc có định danh:** `revenue-v82`, phân vùng `2026-11-30` và bộ test tương ứng. Cố định đây là mốc đối chiếu.
2. **Khôi phục chính xác snapshot nguồn:** `orders-v184` và `rates-v37`. Trong lakehouse có time travel, dùng snapshot/version ID nếu còn được giữ; nếu đã vacuum/xóa hoặc nguồn ngoài không lưu lịch sử, phải nêu rõ **không thể tái lập chính xác** từ bằng chứng hiện có.
3. **Lấy đúng code và logic đã chạy:** Git commit, phiên bản mô hình dbt và compiled SQL. Không dựa vào nhánh mã hiện tại; model hoặc macro dbt có thể đã thay đổi.
4. **Khôi phục tham số và môi trường ảnh hưởng kết quả:** ngày nghiệp vụ, múi giờ, cấu hình làm tròn, precision/scale, engine/version, UDF, image/container và các lookup cấu hình. Pin dependency khi cần.
5. **Cô lập vùng đầu ra:** chạy vào schema/phân vùng kiểm thử, không ghi đè `revenue-v82` hoặc bảng đã công bố. Đặc biệt quan trọng với backfill và `MERGE` incremental.
6. **Chạy lại với quan sát đầy đủ:** ghi `replay_run_id` mới, tham chiếu `original_run_id`, snapshot đầu vào, metadata và kiểm thử chất lượng tương tự lần gốc.
7. **So sánh đầu ra sau chuẩn hóa:** đối chiếu bộ khóa, số dòng, tổng doanh thu, phân bố/null và hash nội dung đã sắp xếp/canonicalize khi thích hợp. Dữ liệu ví dụ phải ra `2026-11-30, 487500, 2`.
8. **Ghi nhận kết luận:** “MATCH”, “DIFFERENT” hoặc “NOT_REPRODUCIBLE”, kèm nguyên nhân, độ lệch, mảnh bằng chứng thiếu và người kiểm tra; giữ lịch sử, không sửa âm thầm kết quả gốc.

### Các điều kiện dễ phá vỡ tính tái lập

| Tình huống | Tại sao gây khác biệt? | Cách kiểm soát |
| --- | --- | --- |
| Đọc bảng nguồn ở trạng thái mới nhất | Dữ liệu đến muộn/chỉnh sửa, tỷ giá thay đổi | Pin snapshot/commit ID và lưu lịch sử đủ lâu |
| Dùng `CURRENT_DATE`, `NOW()`, `RAND()` hoặc dịch vụ ngoài | Giá trị phụ thuộc thời điểm hoặc trạng thái bên ngoài | Cố định seed, tham số thời gian, lưu response/version hoặc loại bỏ nguồn bất định |
| Biến đổi số thực phân tán, thứ tự cộng thay đổi | Phép cộng floating-point có thể không kết hợp chính xác; execution plan khác | Ưu tiên `DECIMAL` cho tiền, quy ước rounding, kiểm tra mức tương đương phù hợp |
| Dùng `ROW_NUMBER` mà không có khóa sắp xếp phân định duy nhất | Hàng được chọn có thể thay đổi giữa lần chạy | Bổ sung tiêu chí `ORDER BY` xác định thứ tự rõ ràng |
| Backfill/`MERGE` trên đích đang thay đổi | Trộn kết quả cũ và mới, chạy lại có thể nhân bản bản ghi | Khóa nghiệp vụ ổn định, thao tác idempotent, transaction/commit atomic |
| SQL hoặc macro dbt thay đổi | Quy tắc biến đổi mới có thể tạo số khác | Pin Git revision và artifact build/compiled SQL |
| Snapshot bị hết hạn lưu giữ | Không còn đúng dữ liệu tại thời điểm gốc | Chính sách retention, archive/snapshot bảo vệ, ghi rõ giới hạn |
| Phụ thuộc vào UDF, thư viện, timezone hoặc locale | Cùng SQL nhưng kết quả khác môi trường | Lưu phiên bản runtime và cấu hình ảnh hưởng tính toán |

**Ví dụ sai lệch:** nếu một người chạy lại với snapshot tỷ giá mới `rates-v38`, trong đó tỷ giá 2026-11-30 đã sửa thành **26.000 VND/USD**, doanh thu sẽ là **507.000 VND**; chênh **19.500 VND** so với 487.500 VND. Dataset lineage có thể vẫn y hệt, code cũng không đổi, nhưng **run lineage và snapshot nguồn đã khác**. Đây không tự động là bug: cần xác định mục đích là tái lập bản công bố cũ hay tính lại theo dữ liệu đã hiệu chỉnh.

### So sánh đúng cách

Với bảng quan hệ, so sánh trên **khóa nghiệp vụ** và giá trị sau chuẩn hóa. Nếu dùng checksum, cần xác định thứ tự bản ghi, biểu diễn null, timezone, encoding, precision và cách chuẩn hóa số thập phân trước khi hash. Hash của **toàn bộ file Parquet** có thể khác vì encoding, partitioning hoặc metadata dù hàng/cột logic giống nhau.

Có thể dùng các phép kiểm tra theo thứ tự:

1. Schema/kiểu dữ liệu và số dòng.
2. Tập khóa nghiệp vụ và tính duy nhất.
3. Giá trị chính xác theo khóa, sau khi thống nhất kiểu số và cách làm tròn.
4. Tổng hợp và business invariants (như tổng doanh thu, tổng số đơn).
5. Canonical content digest nếu hệ thống đã định nghĩa rõ cách chuẩn hóa.

Khi bản tái lập và bản gốc khác nhau, lưu cả hai kết quả, diff có ý nghĩa nghiệp vụ và bằng chứng run. Việc chạy lại chỉ giúp kiểm chứng; **không được tự coi kết quả chạy lại là số liệu chính thức đã sửa** nếu chưa đi qua quy trình công bố.

## 6. Liên hệ với dbt, Spark, điều phối tác vụ và DataOps

### 6.1. dbt: kiểm soát logic và kiểm thử

Với ELT trên warehouse, mô hình dbt có thể khai báo quan hệ nguồn/đích và phụ thuộc qua `ref()`/`source()`. `manifest.json` phản ánh đồ thị model và metadata biên dịch của dự án; `run_results.json` cho biết kết quả thực thi/test của một invocation. Tùy nền tảng và cách lưu artifact, cần thêm query history/transaction log để biết **snapshot dữ liệu thực sự được đọc** và **commit đầu ra**.

Ví dụ quy tắc data-quality cần có:

- `unique` và `not_null` cho `order_id` tại cấp đơn hàng theo khóa nghiệp vụ.
- `unique` cho tổ hợp `(rate_date, from_currency, to_currency)` ở bảng tỷ giá.
- Kiểm tra mỗi đơn PAID trong ngày có tỷ giá phù hợp (không để join thiếu làm giảm doanh thu).
- Kiểm tra kiểu `DECIMAL`, số tiền, giá trị âm bất thường, đếm đơn và tổng theo ngày.

Một lệnh `dbt build` thành công chứng minh các tác vụ được chạy có trạng thái tương ứng; cần giữ **artifact của chính invocation** đó để đối chiếu, thay vì dùng artifact đã bị lần chạy sau ghi đè.

### 6.2. Spark/lakehouse: định danh snapshot và commit

Trong Spark, ngoài mã và cấu hình job, cần xem query plan hoặc sự kiện đọc/ghi, phiên bản bảng Delta/Iceberg/Hudi khi có, phân vùng được xử lý và transaction/commit đích. Metadata nên chỉ rõ snapshot thực tế trước và sau commit.

Không được giả định **mỗi job đọc một snapshot duy nhất** nếu công việc đọc nhiều bảng hoặc đọc lặp khi nguồn thay đổi. Cần ghi snapshot tương ứng **cho từng input**; nếu engine không bảo đảm đọc nhất quán tại một mốc xuyên nhiều bảng, phải nêu giới hạn và cách xử lý.

### 6.3. Scheduler/orchestrator: nối các sự kiện

Hệ điều phối (ví dụ Airflow hoặc dịch vụ tương đương) liên kết lịch chạy, DAG/task, retry, tham số và kết quả. Tuy nhiên, “task A chạy trước task B” chưa đủ để chứng minh B đã đọc bản dữ liệu do A ghi; cần liên kết **input/output dataset và commit**. Một attempt thất bại rồi retry thành công cần hai bản ghi attempt và một liên kết tới lần publish thực tế.

### 6.4. Streaming: checkpoint, offset và window

Với pipeline thời gian thực, “run” có thể kéo dài liên tục. Muốn truy lại một lô kết quả cần biết phiên bản job, **source topic/partition/offset**, checkpoint hoặc micro-batch, watermark, cửa sổ sự kiện, chính sách dữ liệu đến muộn và sink commit. Reprocess cùng các offset chưa chắc tái lập nếu có trạng thái ngoài, cấu hình watermark thay đổi hoặc sink không idempotent.

**Nguyên tắc chung:** metadata phải đi cùng thực thi để xác định **dữ liệu nào đã thực sự tham gia tạo bản công bố**, còn SQL/code cho biết **quy tắc dự kiến**.

## 7. Thiết kế truy vết cho kiểm toán đáng tin cậy

Một hệ thống có đồ thị lineage đẹp vẫn có thể thất bại khi kiểm toán nếu bằng chứng bị mất, bị ghi đè hoặc không thể kiểm chứng.

### 7.1. Định danh và liên kết nhất quán

Đặt namespace cho môi trường/nguồn, tên dataset rõ ràng, ID job ổn định, `run_id` duy nhất cho mỗi run, `attempt` cho retry, `snapshot_id` hoặc `commit_id` cho dữ liệu. Lưu tham chiếu hai chiều: output commit → producer run và producer run → exact inputs/outputs. Một snapshot đích có thể là kết quả của nhiều thao tác hệ thống; mô hình metadata phải mô tả phạm vi chính xác thay vì đoán một quan hệ 1–1.

### 7.2. Tính toàn vẹn và tính sẵn có của bằng chứng

- Log, manifest và báo cáo chất lượng phải được lưu đủ lâu cho chu kỳ cần đối chiếu; thời hạn phụ thuộc yêu cầu nghiệp vụ và chính sách nội bộ.
- Quản lý quyền xem/sửa/xóa và lưu dấu hoạt động đối với bằng chứng; dữ liệu chứng minh nên tách khỏi vùng mà pipeline có thể tự do ghi đè.
- Dùng checksum/chữ ký hoặc lưu trữ bất biến khi phù hợp, đồng thời bảo vệ khóa và quy trình xác minh.
- Không đưa mật khẩu, token, số thẻ hoặc thông tin cá nhân không cần thiết vào lineage event/log. Bảo vệ thông tin nhạy cảm trong dữ liệu nguồn và cả metadata lineage.
- Theo dõi **độ phủ metadata**: bao nhiêu output có producer run, bao nhiêu input có snapshot ID, bao nhiêu run có quality report và commit record.

### 7.3. Ranh giới giữa bằng chứng và khẳng định

Một hồ sơ có thể chứng minh “run X đọc snapshot Y và ghi bản Z” nếu có log/commit đáng tin cậy. Nhưng nó **chưa chứng minh** người nhập dữ liệu nguồn không gian lận, chính sách thu thập dữ liệu hợp lệ, hay công thức doanh thu đã được phê duyệt. Những kết luận này cần bằng chứng và quy trình riêng (chứng từ, phân quyền, phê duyệt logic, kiểm soát thay đổi, đối soát độc lập).

Khi không thể xác minh, nên ghi trạng thái **UNKNOWN/INCOMPLETE** thay vì kết luận “không có phụ thuộc” hoặc “đã tái lập thành công”.

## 8. Bài tập thực hành tự kiểm tra

Dùng lại dữ liệu ví dụ ở mục 2. Giả sử nhóm vận hành phát hiện bảng công bố ngày `2026-11-30` có `revenue_vnd = 487500` và hai đơn đã thanh toán.

**Bài 1 — Lập hồ sơ kiểm toán.** Liệt kê ít nhất sáu trường metadata bắt buộc để giải thích doanh thu của bản `revenue-v82`. Trường nào giúp trả lời câu hỏi “lần nào tạo ra bản đích”, trường nào trả lời “dùng phiên bản nguồn nào”?

**Bài 2 — Truy vấn phụ thuộc.** Nhà cung cấp tỷ giá sửa số liệu trong `ref.fx_rates`. Hãy chỉ ra ít nhất hai cột nguồn ảnh hưởng trực tiếp/gián tiếp đến `revenue_vnd` và cho biết cần tìm những run hoặc phân vùng đích nào để đánh giá tác động.

**Bài 3 — Tái lập.** Một nhân viên chạy lại code tại cùng Git commit nhưng dùng snapshot mới `rates-v38` có tỷ giá 26.000 VND/USD. Kết quả có bằng bản công bố cũ không? Có đủ cơ sở kết luận pipeline bị lỗi không?

**Bài 4 — Thiếu bằng chứng.** Bộ hồ sơ chỉ còn tên bảng nguồn, Git commit và log “SUCCESS”; snapshot `orders-v184` đã bị xóa, không có archive hay dữ liệu tương đương. Nhóm có thể cam kết tái lập chính xác số liệu cũ không? Cần ghi nhận thiếu sót thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Cần ít nhất output dataset/partition và commit `revenue-v82`, `run_id`/attempt, code revision hoặc compiled SQL hash, input snapshot `orders-v184` và `rates-v37`, tham số/ngày nghiệp vụ, log thời điểm, kết quả quality test và publish record. `run_id` + commit liên kết bản đích với lần tạo; input snapshot IDs mô tả phiên bản nguồn.
- **Bài 2:** `amount_usd` và `vnd_per_usd` tạo giá trị trực tiếp; `status`, `paid_date`, `rate_date` và khóa tiền tệ ảnh hưởng lọc/ghép. Tìm những bản công bố đã dùng snapshot tỷ giá bị sửa hoặc phụ thuộc ngày/tỷ giá liên quan; xác định run thực sự commit các bản đó.
- **Bài 3:** Kết quả mới: `19.50 × 26000 = 507000` VND, tăng **19.500 VND**. Đây là dữ liệu đầu vào khác, nên không phải tái lập cùng điều kiện; chưa đủ bằng chứng kết luận logic sai. Muốn tái lập bản cũ phải dùng `rates-v37` và các điều kiện gốc.
- **Bài 4:** Không thể cam kết tái lập chính xác khi snapshot nguồn thiết yếu không còn và không có cách phục hồi tương đương đáng tin cậy. Có thể kiểm toán phần metadata còn lại nhưng phải ghi rõ `NOT_REPRODUCIBLE`/`INCOMPLETE_EVIDENCE`, lý do, mức ảnh hưởng và cải thiện retention về sau.

</details>

## 9. Checklist trước khi kết luận “kiểm toán được và tái lập được”

| Điều cần xác nhận | Trạng thái kỳ vọng |
| --- | --- |
| Bản công bố có dataset, phân vùng/khóa và commit ID xác định | Có |
| Đồ thị lineage xác định đầy đủ nguồn, job và quan hệ cột liên quan | Có hoặc ghi rõ lỗ hổng |
| Output commit liên kết được tới run/attempt thực sự đã ghi dữ liệu | Có |
| Input thực sự đọc có snapshot/version/offset có thể truy xuất | Có |
| Code, compiled SQL, tham số và môi trường ảnh hưởng kết quả được lưu | Có |
| Snapshot và artifact còn trong thời hạn lưu giữ | Có |
| Có quality checks và kết quả kiểm tra cho chính run đó | Có |
| Bằng chứng được bảo vệ, có quyền truy cập phù hợp và lịch sử thay đổi | Có |
| Đã tái chạy cô lập và so sánh đầu ra theo tiêu chí xác định | Có, nếu tuyên bố “đã tái lập” |
| Những phần chưa kiểm chứng được ghi rõ, không suy diễn | Có |

**Ghi nhớ:** Data lineage giúp đi từ **bản kết quả → phép biến đổi → nguồn dữ liệu → lần chạy và bằng chứng**. Kiểm toán cần chứng minh đường đi và các kiểm soát liên quan; tái lập cần khôi phục **đúng dữ liệu, logic, tham số và môi trường**, rồi đối chiếu kết quả. Khi thiếu snapshot hoặc bằng chứng thực thi, hãy nêu giới hạn thay vì khẳng định khả năng tái lập.

