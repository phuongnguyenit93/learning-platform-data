# Bàn giao mã, hướng dẫn tái chạy và kế hoạch kiểm tra ở kỳ chốt tiếp theo

## Mục tiêu học tập

Hoàn thành bài capstone này, người học có thể:

1. Đóng gói một sản phẩm phân tích để người khác có thể tiếp nhận, hiểu phạm vi và tái chạy mà không cần hỏi lại tác giả.
2. Xác định rõ đầu vào, đầu ra, grain, khóa, timezone, cutoff, snapshot và data owner của pipeline.
3. Thiết kế run manifest để truy vết code version, environment, configuration, dữ liệu nguồn và kết quả kiểm tra.
4. Tổ chức pipeline Python hoặc R theo các bước có thể kiểm tra độc lập và chạy lại an toàn.
5. Phân biệt rerun cùng snapshot, refresh dữ liệu, backfill và restatement; quản lý từng loại bằng version riêng.
6. Thiết lập kiểm tra số liệu, reconciliation, freshness, maturity, completeness và business rules trước khi phát hành.
7. Lập lịch tái chạy cho kỳ chốt tiếp theo, có mốc sơ bộ, chốt nguồn, kiểm tra, phê duyệt và phát hành.
8. Xử lý late-arriving data, lỗi nguồn, sai lệch đối soát, thay đổi schema và sự cố môi trường.
9. Bàn giao quyền sở hữu, runbook, access, secrets, monitoring và escalation.
10. Viết biên bản bàn giao cùng checklist nghiệm thu có thể dùng trong công việc thực tế.

Bài thuộc chương **Dự án tổng hợp Data Analyst** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc bàn giao:** Một kết quả phân tích chỉ thực sự vận hành được khi người tiếp nhận biết chính xác dữ liệu nào đã được dùng, chạy lại bằng cách nào, kiểm tra điều gì, kết quả nào được phép phát hành và phải làm gì khi số liệu thay đổi.

**Phạm vi ví dụ:** Bài sử dụng một pipeline phân tích tháng để minh họa, chẳng hạn báo cáo booking, thanh toán, settlement và công nợ. Các tên bảng, đường dẫn, lệnh chạy và ngưỡng trong bài là mẫu thiết kế, cần thay bằng hợp đồng dữ liệu và chính sách thực tế của tổ chức. Không có PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng.

## 1. Bối cảnh bàn giao

Một Data Analyst đã hoàn tất phân tích cho kỳ báo cáo tháng. Sản phẩm gồm truy vấn SQL, notebook Python, bảng tổng hợp, biểu đồ và một bản giải thích kết quả. Đến kỳ chốt tiếp theo, người phân tích có thể nghỉ phép hoặc chuyển sang dự án khác. Finance vẫn cần báo cáo đúng hạn; Operations cần biết những khoản chưa đối soát; người tiếp nhận phải xác định được vì sao kết quả mới khác kết quả kỳ trước.

Yêu cầu của người quản lý:

> “Hãy bàn giao đủ mã, dữ liệu đầu vào, cách tái chạy và các bước kiểm tra để một analyst khác có thể tạo lại báo cáo kỳ kế tiếp, phát hiện sai lệch và biết khi nào cần dừng phát hành.”

Một thư mục notebook đơn lẻ không đáp ứng yêu cầu này. Người tiếp nhận còn cần:

- **Mục đích và phạm vi:** báo cáo trả lời câu hỏi nào, phục vụ quyết định nào, không dùng để kết luận điều gì.
- **Hợp đồng dữ liệu:** nguồn, grain, khóa, định nghĩa metric, thời gian và trạng thái.
- **Tính tái lập:** code version, environment, parameters, snapshot và manifest.
- **Kiểm soát chất lượng:** test tự động, reconciliation, ngưỡng chấp nhận và người duyệt.
- **Vận hành:** lịch chạy, output location, log, xử lý lỗi, backfill và phát hành.
- **Quyền sở hữu:** người chạy, người xác nhận số liệu, người phê duyệt và người xử lý sự cố.

## 2. Định nghĩa rõ các kiểu chạy

Trước khi bàn giao, phải thống nhất “tái chạy” có nghĩa gì. Bốn hành động sau không giống nhau.

| Kiểu chạy | Đầu vào | Mục đích | Cách quản lý |
| --- | --- | --- | --- |
| **Reproduce** | Cùng code, config và snapshot đã dùng | Kiểm tra có tạo lại kết quả cũ không | Cùng run specification; output phải so sánh được |
| **Rerun cùng kỳ** | Cùng kỳ báo cáo nhưng snapshot mới hơn | Bổ sung late data hoặc sửa lỗi đã xác nhận | Tạo run/version mới, ghi rõ thay đổi |
| **Next-period run** | Kỳ kế tiếp và snapshot tương ứng | Tạo báo cáo tháng mới | Dùng period parameter, giữ nguyên metric contract đã duyệt |
| **Backfill/restatement** | Kỳ lịch sử và dữ liệu/code đã sửa | Sửa báo cáo cũ theo policy | Có phê duyệt, lineage, reason và restatement version |

Ví dụ: chạy lại kỳ tháng 11 với cùng snapshot để kiểm tra tính tái lập là **reproduce**. Chạy kỳ tháng 11 với bank statement đến muộn là **rerun cùng kỳ**. Chạy kỳ tháng 12 là **next-period run**. Sửa logic phân bổ refund và tính lại tháng 8–11 là **backfill/restatement**.

Không ghi đè kết quả đã phát hành mà không lưu lịch sử. Người đọc phải phân biệt được:

- bản sơ bộ (provisional);
- bản đã chốt (final);
- bản điều chỉnh (restated);
- lần chạy kỹ thuật (reproduced) để kiểm chứng.

## 3. Hợp đồng bàn giao: người nhận phải biết điều gì?

### 3.1. Một trang mô tả sản phẩm

Tạo một tài liệu ngắn ở đầu gói bàn giao, có tối thiểu:

| Trường | Nội dung cần điền |
| --- | --- |
| Tên sản phẩm | Tên báo cáo/pipeline và business owner |
| Business question | Câu hỏi mà phân tích giải đáp |
| Decision use | Quyết định nào được hỗ trợ |
| Population/scope | Thị trường, sản phẩm, khách hàng, kỳ thời gian |
| Metrics | Định nghĩa và date basis của từng KPI |
| Exclusions | Những trường hợp không nằm trong phạm vi |
| Known limitations | Dữ liệu trễ, cohort chưa mature, nguồn chưa đủ |
| Refresh cadence | Hàng ngày, hàng tuần hay theo kỳ chốt |
| Expected delivery | Thời hạn, múi giờ và người nhận |
| Owners | Business, data, analytics, approver và backup |

### 3.2. Hợp đồng dữ liệu đầu vào

Với mỗi bảng nguồn, ghi rõ:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Source/system | Dữ liệu đến từ hệ thống nào? Ai sở hữu? |
| Table/file | Đối tượng cụ thể nào được đọc? |
| Grain | Một dòng đại diện cho booking, payment, settlement, invoice hay event? |
| Primary key | Khóa duy nhất nào nhận diện một dòng? |
| Join key | Nối với bảng nào, quan hệ one-to-one hay one-to-many? |
| Event timestamp | Thời điểm nghiệp vụ nào được dùng? |
| Ingestion timestamp | Khi nào bản ghi được nạp vào warehouse? |
| Timezone | Timestamp lưu UTC hay local time? |
| Currency/unit | Đơn vị tiền, FX policy, scale và rounding? |
| Status lifecycle | Những trạng thái nào được tính hoặc loại? |
| Snapshot/as-of | Bản dữ liệu được cố định tại thời điểm nào? |
| Watermark/SLA | Nguồn cập nhật đến đâu và thường trễ bao lâu? |
| Retention/access | Ai có quyền, lưu bao lâu và được xuất những gì? |

**Không suy grain từ tên bảng.** Nếu bảng payment có nhiều attempts trên một booking, SUM trực tiếp sau khi join với adjustment lines có thể nhân giá trị booking. Người nhận phải biết grain và quy tắc aggregate trước khi chạy.

### 3.3. Hợp đồng đầu ra

Mỗi artifact cần có tên, định dạng, grain, kỳ dữ liệu và trạng thái:

| Artifact | Ví dụ | Điều kiện phát hành |
| --- | --- | --- |
| Summary table | KPI theo tháng/thị trường | Metric checks và reconciliation đạt |
| Detail table | Một dòng/booking hoặc receivable | Không lộ dữ liệu ngoài quyền |
| Dashboard extract | Aggregate đã phê duyệt | Refresh timestamp và status hiển thị |
| Exceptions | Unmatched payment/settlement | Có reason, age, owner và action |
| Run manifest | JSON/YAML metadata | Tạo được cho mỗi lần chạy |
| QA report | Test results và variance | Không có blocker chưa giải quyết |
| Decision memo | Kết quả và khuyến nghị | Business owner/approver sign-off |

Đầu ra phải nêu rõ bản nào là provisional/final/restated. Không để dashboard tự lấy file “mới nhất” nếu file đó chưa qua sign-off.

## 4. Cấu trúc gói bàn giao

Một cấu trúc tham khảo:

~~~text
analytics-close/
  README.md
  RUNBOOK.md
  CHANGELOG.md
  pyproject.toml
  requirements.lock
  renv.lock
  config/
    example.yaml
  sql/
    01_extract_bookings.sql
    02_extract_payments.sql
    03_reconcile_settlements.sql
  src/
    analytics_close/
      __init__.py
      validate.py
      transform.py
      reconcile.py
      report.py
      run.py
  R/
    run_close.R
    validate_inputs.R
    build_metrics.R
  tests/
    test_contract.py
    test_reconciliation.py
    test_metrics.py
  schemas/
    bookings.schema.json
    payments.schema.json
    settlements.schema.json
  docs/
    metric_dictionary.md
    data_lineage.md
    decision_memo_template.md
  examples/
    sample_manifest.json
  outputs/
    .gitkeep
~~~

Đây là mẫu tổ chức, không phải yêu cầu mọi dự án phải dùng cả Python lẫn R. Chọn một ngôn ngữ làm pipeline chính nếu đó là cách vận hành đã được nhóm thống nhất; mã của ngôn ngữ còn lại có thể là phép đối chiếu độc lập khi cần.

### 4.1. Vai trò từng thành phần

- **README:** mục đích, prerequisites, quick start, owner và đường dẫn tài liệu.
- **RUNBOOK:** các bước chạy kỳ chốt, validation, xử lý lỗi, phát hành và rollback.
- **CHANGELOG:** thay đổi logic, schema, dependency và metric definitions theo version.
- **config:** tham số không nhạy cảm như period, timezone, currency policy, input/output location và threshold đã duyệt.
- **sql:** truy vấn nguồn có version, grain và cutoff rõ.
- **src/R:** code nghiệp vụ được tách khỏi notebook khám phá.
- **tests:** kiểm tra hợp đồng, công thức, reconciliation và regression.
- **schemas:** kiểu dữ liệu, required fields, nullability và key constraints.
- **docs:** metric dictionary, lineage và mẫu memo.
- **examples:** manifest giả lập, không chứa dữ liệu nhạy cảm.
- **outputs:** kết quả của từng run; không commit dữ liệu khách hàng vào repository.

### 4.2. Notebook nên ở đâu?

Notebook hữu ích cho khám phá và diễn giải. Nhưng các bước sản xuất phải được chuyển thành hàm/module có thể gọi lại, nhận tham số rõ và trả exit status. Notebook nên:

- ghi lại câu hỏi và giả thuyết;
- gọi các hàm pipeline đã được version;
- hiển thị kiểm tra và biểu đồ;
- giải thích limitations và quyết định;
- không chứa password, token hoặc đường dẫn cá nhân của tác giả.

Không biến một notebook chạy được trên laptop thành pipeline vận hành nếu nó còn phụ thuộc biến trong memory, thứ tự chạy cell thủ công hoặc file local không được bàn giao.

## 5. Run specification và manifest

### 5.1. Mỗi lần chạy phải có danh tính

Một run nên được mô tả bằng các trường:

| Field | Ví dụ | Vì sao cần |
| --- | --- | --- |
| run_id | close-2026-11-final-v1 | Phân biệt từng lần chạy |
| period | 2026-11 | Kỳ nghiệp vụ |
| period_timezone | Asia/Ho_Chi_Minh | Quy tắc ngày bắt đầu/kết thúc |
| as_of_utc | 2026-12-03T16:59:59Z | Cutoff cố định của snapshot |
| code_version | Git commit SHA | Xác định logic đã chạy |
| config_version | close-config-v3 | Xác định tham số |
| environment | Python/R version và dependency lock | Tái tạo runtime |
| source_snapshot_ids | ID/snapshot của từng nguồn | Truy lại dữ liệu đầu vào |
| source_watermarks | Event/ingestion watermark | Xác nhận freshness |
| output_version | final-v1 | Quản lý provisional/final/restated |
| started_at / completed_at | UTC timestamps | Theo dõi vận hành |
| status | SUCCESS / FAILED / BLOCKED | Không nhầm run lỗi với run hoàn tất |
| checks | test IDs và kết quả | Bằng chứng QA |
| approver | người duyệt và thời điểm | Kiểm soát phát hành |

Ví dụ trên chỉ minh họa một kỳ tháng 11/2026. Trong vận hành, cutoff phải do data owners và business owners thống nhất; không chọn thời điểm chỉ vì dễ chạy.

### 5.2. Manifest mẫu

~~~json
{
  "run_id": "close-2026-11-final-v1",
  "period": "2026-11",
  "period_timezone": "Asia/Ho_Chi_Minh",
  "period_start_local": "2026-11-01T00:00:00+07:00",
  "period_end_exclusive_local": "2026-12-01T00:00:00+07:00",
  "as_of_utc": "2026-12-03T16:59:59Z",
  "code_version": "git-sha-recorded-at-runtime",
  "config_version": "close-config-v3",
  "environment_lock": "requirements.lock",
  "sources": [
    {
      "name": "bookings",
      "snapshot_id": "warehouse-snapshot-id",
      "event_watermark_utc": "2026-12-03T15:00:00Z",
      "ingestion_watermark_utc": "2026-12-03T16:00:00Z",
      "schema_version": "bookings-v4"
    },
    {
      "name": "payments",
      "snapshot_id": "payment-snapshot-id",
      "event_watermark_utc": "2026-12-03T14:30:00Z",
      "ingestion_watermark_utc": "2026-12-03T15:30:00Z",
      "schema_version": "payments-v2"
    }
  ],
  "outputs": [
    "monthly_summary.parquet",
    "cohort_collection.parquet",
    "exceptions.parquet",
    "qa_report.json"
  ],
  "compute_status": "SUCCESS",
  "publish_status": "PENDING",
  "approval": {
    "state": "PENDING",
    "owner_role": "Finance approver"
  }
}
~~~

Không sao chép manifest mẫu như dữ liệu thật. Snapshot IDs, commit SHA, timestamps và approval phải được ghi từ run thực tế. Không đưa access token, password, raw customer identifiers hoặc connection strings vào manifest.

### 5.3. Cutoff và timezone

Một kỳ tháng nên được biểu diễn bằng khoảng **start inclusive, end exclusive**:

\[
[period\_start,\ period\_end).
\]

Ví dụ tháng 11 theo giờ Việt Nam:

- Start: 01/11/2026 00:00:00 +07:00.
- End exclusive: 01/12/2026 00:00:00 +07:00.

Tương ứng UTC:

- Start: 31/10/2026 17:00:00Z.
- End exclusive: 30/11/2026 17:00:00Z.

Không lọc kiểu “đến 23:59:59” nếu nguồn có precision milliseconds/microseconds; record có thể rơi vào khoảng cuối giây. Chuyển local boundary sang UTC một lần, rồi dùng cùng boundary cho các nguồn. Nếu business policy dựa trên bank value date hoặc settlement date, dùng đúng field đó thay vì mặc định created_at.

### 5.4. Watermark và maturity

Watermark cho biết nguồn đã được ingest đến đâu; maturity cho biết outcome đã có đủ thời gian quan sát hay chưa. Hai điều này khác nhau:

- Booking tháng đã đóng nhưng payment có thể đến sau.
- Provider settlement có thể chậm hơn customer payment.
- Refund/dispute có thể phát sinh nhiều tuần sau.
- Một nguồn có ingestion watermark mới nhưng event data vẫn thiếu partition.

Run manifest phải lưu cả event-time watermark và ingestion-time watermark khi có. Nếu nguồn chưa đạt cutoff/SLA, run cần trạng thái **BLOCKED** hoặc **PROVISIONAL** theo policy; không điền số 0 cho dữ liệu chưa đến.

## 6. Quản lý code, environment và configuration

### 6.1. Version control

Mỗi lần phát hành logic cần:

- commit code và SQL vào repository;
- lưu commit SHA trong manifest;
- cập nhật changelog nếu đổi metric, filter, schema hoặc dependency;
- review thay đổi bởi người khác;
- chạy tests trên fixture và dữ liệu kiểm thử được phép;
- không sửa trực tiếp file production sau khi đã tạo artifact.

Không dùng nhãn “latest code” làm bằng chứng phiên bản. Hãy ghi SHA hoặc release tag bất biến.

### 6.2. Environment lock

Python cần khóa Python version và package versions; R cần khóa R version và package environment (ví dụ renv). Không chỉ ghi “cài pandas” vì phiên bản dependency có thể thay đổi behavior.

Ví dụ requirements đã khóa:

~~~text
python==3.12.*
pandas==2.2.3
numpy==2.1.3
pyarrow==18.1.0
~~~

Các phiên bản trên là ví dụ minh họa, không phải khuyến nghị tương thích đã kiểm thử cho mọi project. Trong gói bàn giao thực tế, dùng lockfile được tạo từ environment đã chạy và được phê duyệt.

Với R:

- ghi R version;
- lưu renv.lock;
- khôi phục package từ lockfile;
- kiểm tra system dependencies và database drivers;
- ghi locale/timezone;
- không dựa vào package đã cài thủ công ngoài project.

### 6.3. Configuration tách khỏi code

Ví dụ config không chứa bí mật:

~~~yaml
period: "2026-11"
timezone: "Asia/Ho_Chi_Minh"
currency_reporting: "VND"
as_of_utc: "2026-12-03T16:59:59Z"
input:
  bookings: "warehouse://approved/bookings"
  payments: "warehouse://approved/payments"
  settlements: "warehouse://approved/settlements"
output_root: "approved-report-store"
quality:
  max_unmatched_amount_vnd: 10000000
  require_source_watermark: true
  fail_on_duplicate_primary_key: true
~~~

Các threshold chỉ là placeholder. Finance/Risk/Data owners phải phê duyệt theo materiality, SLA và currency. Không để analyst tự tăng tolerance sau khi thấy reconciliation fail.

### 6.4. Secrets và quyền truy cập

- Lấy credentials từ secret manager hoặc cơ chế cấp quyền của tổ chức.
- Không lưu password/API token trong code, notebook, config hoặc manifest.
- Không gửi raw customer data qua kênh bàn giao không được phê duyệt.
- Cấp quyền theo nguyên tắc tối thiểu cần thiết (least privilege).
- Dùng service account có owner và quy trình rotation.
- Kiểm tra quyền đọc source và quyền ghi output trước kỳ chốt.
- Thu hồi quyền của người rời dự án theo quy trình access review.

## 7. Thiết kế pipeline có thể tái chạy

### 7.1. Các bước độc lập

~~~mermaid
flowchart TD
    A["Receive period + cutoff + snapshot IDs"] --> B["Preflight: access, schema, freshness"]
    B --> C{"Preflight PASS?"}
    C -- "No" --> X["BLOCKED: record reason and owner"]
    C -- "Yes" --> D["Extract immutable source snapshots"]
    D --> E["Validate keys, grain, timestamps, currency"]
    E --> F{"Data contract PASS?"}
    F -- "No" --> X
    F -- "Yes" --> G["Transform and aggregate"]
    G --> H["Reconcile totals and business rules"]
    H --> I{"QA PASS?"}
    I -- "No" --> Y["FAILED: quarantine outputs and investigate"]
    I -- "Yes" --> J["Write run-specific artifacts + manifest"]
    J --> K["Independent review and approval"]
    K --> L{"Approved?"}
    L -- "No" --> Z["PENDING: do not publish"]
    L -- "Yes" --> M["Publish immutable version"]
~~~

Mỗi bước nên có input/output rõ. Khi lỗi, người nhận biết lỗi ở extract, validation, transform, reconciliation hay approval, thay vì chỉ thấy một notebook dừng ở cell cuối.

### 7.2. Idempotency và immutable outputs

Một pipeline idempotent cho cùng run specification và cùng snapshot phải tạo ra kết quả logic giống nhau. Để đạt điều đó:

1. Chỉ đọc input snapshot đã xác định, không truy vấn “current table” thay đổi trong khi pipeline chạy.
2. Sort hoặc aggregate có quy tắc ổn định trước khi hash/serialize nếu thứ tự dòng không có ý nghĩa.
3. Không dùng random sampling hoặc random seeds không được ghi nhận.
4. Không append kết quả vào một bảng mà không có partition/run key và deduplication.
5. Mỗi run ghi vào thư mục/version riêng.
6. Chỉ publish sau khi toàn bộ validation pass và approver xác nhận.
7. Rerun cùng run ID không ghi đè artifact đã phát hành; so sánh với output trước hoặc tạo attempt ID riêng theo policy.

Một pattern an toàn:

~~~text
outputs/
  2026-11/
    run-2026-12-03T170000Z/
      attempt-01/
        manifest.json
        qa_report.json
        monthly_summary.parquet
        exceptions.parquet
      published/
        final-v1/
~~~

Đường dẫn chỉ là ví dụ. Quy tắc quan trọng là **run artifact bất biến**, bản publish có version và manifest trỏ đến đúng input/code/config.

### 7.3. Tách compute khỏi publish

Pipeline nên tạo artifact trong staging trước. Nếu một test fail:

- ghi log và QA report;
- đánh dấu run FAILED/BLOCKED;
- giữ artifact debug trong khu vực được kiểm soát nếu policy cho phép;
- không cập nhật dashboard hoặc bảng consumer-facing;
- giao exception cho owner.

Nếu pass:

- tạo manifest hoàn chỉnh;
- chạy review độc lập;
- nhận sign-off;
- publish version bất biến;
- lưu link/version trong run registry.

## 8. Mẫu code Python cho validation và run manifest

Các khối dưới đây là **skeleton để thích nghi**, không phải pipeline đã kết nối warehouse. Người tiếp nhận phải thay tên cột, storage, authentication và source snapshot theo data contract được duyệt. Code trong bài chưa được thực thi.

### 8.1. Kiểm tra schema, khóa và timestamp

~~~python
from pathlib import Path
import hashlib
import json
import platform
from datetime import datetime, timezone

import numpy as np
import pandas as pd


def require_columns(frame, required, table_name):
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(
            f"{table_name}: missing columns {missing}"
        )


def require_unique_non_null(frame, key, table_name):
    if frame[key].isna().any():
        raise ValueError(f"{table_name}: null values in {key}")
    duplicates = frame.loc[
        frame[key].duplicated(keep=False), key
    ]
    if not duplicates.empty:
        raise ValueError(
            f"{table_name}: duplicate {key}; "
            f"sample={duplicates.head(5).tolist()}"
        )


def require_utc_timestamp(frame, column, table_name):
    dtype = frame[column].dtype
    if not isinstance(dtype, pd.DatetimeTZDtype):
        raise ValueError(
            f"{table_name}.{column}: timezone-aware datetime required"
        )
    if str(dtype.tz) != "UTC":
        raise ValueError(
            f"{table_name}.{column}: expected UTC, got {dtype.tz}"
        )
    if frame[column].isna().any():
        raise ValueError(
            f"{table_name}.{column}: null or invalid timestamps"
        )


def validate_bookings(bookings):
    require_columns(
        bookings,
        ["booking_id", "confirmed_at_utc",
         "gross_value", "currency", "booking_status"],
        "bookings",
    )
    require_unique_non_null(bookings, "booking_id", "bookings")
    require_utc_timestamp(
        bookings, "confirmed_at_utc", "bookings"
    )
    if bookings["gross_value"].isna().any():
        raise ValueError("bookings: null gross_value")
    if (bookings["gross_value"] < 0).any():
        raise ValueError(
            "bookings: negative gross_value needs explicit review"
        )
    if bookings["currency"].isna().any():
        raise ValueError("bookings: missing currency")


def validate_payments(payments):
    require_columns(
        payments,
        ["allocation_id", "booking_id", "amount",
         "received_at_utc", "currency"],
        "payment_allocations",
    )
    require_unique_non_null(
        payments, "allocation_id", "payment_allocations"
    )
    require_utc_timestamp(
        payments, "received_at_utc", "payment_allocations"
    )
    if payments["amount"].isna().any():
        raise ValueError("payment_allocations: null amount")


def validate_references(bookings, payments):
    known_bookings = set(bookings["booking_id"])
    orphan = ~payments["booking_id"].isin(known_bookings)
    if orphan.any():
        examples = payments.loc[orphan, "booking_id"].head(5).tolist()
        raise ValueError(
            f"payment_allocations: unknown booking references {examples}"
        )
~~~

**Lưu ý timestamp:** Không tự gắn UTC cho timestamp local không có timezone. Trước khi gọi validator, chuyển local time bằng timezone chính xác và kiểm tra ambiguous/nonexistent times nếu có DST. Ví dụ trên yêu cầu đầu vào đã chuẩn hóa UTC; nó không tự chuyển đổi dữ liệu.

### 8.2. Reconciliation có tolerance rõ

~~~python
def reconcile_ar(
    ar,
    tolerance_vnd=1,
    opening_col="opening_ar_vnd",
    new_col="new_obligations_vnd",
    credits_col="credit_notes_vnd",
    cash_col="cash_applied_vnd",
    closing_col="reported_closing_ar_vnd",
):
    required = [
        opening_col, new_col, credits_col, cash_col, closing_col
    ]
    require_columns(ar, required, "ar_rollforward")
    if ar[required].isna().any().any():
        raise ValueError("ar_rollforward: missing financial values")

    result = ar.copy()
    result["calculated_closing_ar_vnd"] = (
        result[opening_col] + result[new_col]
        - result[credits_col] - result[cash_col]
    )
    result["variance_vnd"] = (
        result[closing_col] - result["calculated_closing_ar_vnd"]
    )

    failures = result["variance_vnd"].abs() > tolerance_vnd
    if failures.any():
        raise ValueError(
            "AR reconciliation failed: "
            + result.loc[failures, "variance_vnd"].to_string()
        )
    return result


def assert_golden_metric(actual, expected, tolerance, metric_name):
    if not np.isclose(actual, expected, atol=tolerance, rtol=0):
        raise AssertionError(
            f"{metric_name}: actual={actual}, expected={expected}, "
            f"tolerance={tolerance}"
        )
~~~

Tiền tệ nên được lưu bằng kiểu decimal hoặc integer minor units theo currency; ví dụ dùng float trong minh họa không phải khuyến nghị cho ledger chính thức. Tolerance phải có owner và policy; không tăng tolerance tùy tiện để test pass.

### 8.3. Hash input và ghi manifest

~~~python
def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(path, manifest):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(
            manifest, ensure_ascii=False,
            indent=2, sort_keys=True
        ),
        encoding="utf-8",
    )
    temporary.replace(path)


def build_manifest(
    run_id, period, as_of_utc, code_version,
    config_version, input_paths, output_paths, checks,
):
    return {
        "run_id": run_id,
        "period": period,
        "as_of_utc": as_of_utc,
        "code_version": code_version,
        "config_version": config_version,
        "python_version": platform.python_version(),
        "pandas_version": pd.__version__,
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "inputs": {
            str(path): sha256_file(path)
            for path in input_paths
        },
        "outputs": {
            str(path): sha256_file(path)
            for path in output_paths
        },
        "checks": checks,
        "compute_status": "SUCCESS",
        "publish_status": "PENDING",
    }
~~~

Manifest production nên có cả start/end timestamps, source snapshot IDs, watermarks, dependency lock checksum, config checksum, environment, reviewer và approval state. Skeleton trên chỉ minh họa cách hash file; không dùng đường dẫn nhạy cảm hoặc ghi secret vào manifest.

### 8.4. Orchestration mẫu

~~~python
def run_close(
    bookings_path,
    payments_path,
    ar_path,
    output_dir,
    run_id,
    period,
    as_of_utc,
    code_version,
    config_version,
):
    output = Path(output_dir)
    # A run directory is immutable: never overwrite an existing run.
    output.mkdir(parents=True, exist_ok=False)

    bookings = pd.read_parquet(bookings_path)
    payments = pd.read_parquet(payments_path)
    ar = pd.read_parquet(ar_path)

    validate_bookings(bookings)
    validate_payments(payments)
    validate_references(bookings, payments)
    ar_checked = reconcile_ar(ar)

    # Domain-specific transformations belong in reviewed functions.
    # This example exports validated inputs and the AR check only.
    ar_result = output / "ar_reconciliation.parquet"
    ar_checked.to_parquet(ar_result, index=False)

    checks = {
        "booking_schema": "PASS",
        "booking_key": "PASS",
        "payment_schema": "PASS",
        "payment_key": "PASS",
        "payment_booking_reference": "PASS",
        "ar_rollforward": "PASS",
        "approval": "PENDING",
    }
    manifest = build_manifest(
        run_id=run_id,
        period=period,
        as_of_utc=as_of_utc,
        code_version=code_version,
        config_version=config_version,
        input_paths=[bookings_path, payments_path, ar_path],
        output_paths=[ar_result],
        checks=checks,
    )
    write_manifest(output / "manifest.json", manifest)
    return manifest
~~~

Đây là khung orchestration có chủ ý giới hạn. Nó chưa extract dữ liệu từ warehouse, chưa tự xác nhận source watermarks, chưa tính toàn bộ business metrics và chưa publish. Trước khi dùng, phải bổ sung các bước đó cùng quyền truy cập, snapshot IDs, test và sign-off. Nếu lỗi xảy ra sau khi tạo output directory, giữ run ở trạng thái failed/quarantined theo policy; không xóa dấu vết.

### 8.5. Lệnh chạy và cách tái tạo

Một lệnh chạy cần nêu rõ period, cutoff, snapshot và output:

~~~powershell
python -m analytics_close.run --period 2026-11 --as-of-utc 2026-12-03T16:59:59Z --booking-snapshot booking-snapshot-id --payment-snapshot payment-snapshot-id --config config/example.yaml --run-id close-2026-11-final-v1
~~~

Đây là **command contract minh họa**; module/CLI phải được triển khai và kiểm thử trong repository thực tế trước khi đưa vào RUNBOOK. Không thay snapshot ID bằng giá trị “latest” nếu muốn reproduce.

## 9. Mẫu tái chạy bằng R

Nếu pipeline chính dùng R, có thể đóng gói cùng hợp đồng dữ liệu và manifest. Không cần chuyển toàn bộ dự án sang hai ngôn ngữ; hãy chọn một implementation production và dùng implementation còn lại cho đối chiếu khi có lợi ích rõ.

### 9.1. Validation và AR reconciliation bằng base R

~~~r
require_columns <- function(data, required, table_name) {
  missing <- setdiff(required, names(data))
  if (length(missing) > 0L) {
    stop(
      table_name, ": missing columns: ",
      paste(missing, collapse=", ")
    )
  }
}

require_unique_non_null <- function(data, key, table_name) {
  values <- data[[key]]
  if (any(is.na(values))) {
    stop(table_name, ": null key in ", key)
  }
  if (anyDuplicated(values) > 0L) {
    stop(table_name, ": duplicate key in ", key)
  }
}

require_utc_time <- function(data, column, table_name) {
  values <- data[[column]]
  if (!inherits(values, "POSIXct")) {
    stop(table_name, ".", column, ": POSIXct required")
  }
  tz <- attr(values, "tzone")
  if (is.null(tz) || !identical(tz, "UTC")) {
    stop(table_name, ".", column, ": UTC timezone required")
  }
  if (any(is.na(values))) {
    stop(table_name, ".", column, ": missing/invalid timestamp")
  }
}

validate_bookings <- function(bookings) {
  require_columns(
    bookings,
    c("booking_id", "confirmed_at_utc",
      "gross_value", "currency", "booking_status"),
    "bookings"
  )
  require_unique_non_null(bookings, "booking_id", "bookings")
  require_utc_time(bookings, "confirmed_at_utc", "bookings")
  if (any(is.na(bookings$gross_value))) {
    stop("bookings: missing gross_value")
  }
  if (any(bookings$gross_value < 0)) {
    stop("bookings: negative gross_value requires review")
  }
  if (any(is.na(bookings$currency))) {
    stop("bookings: missing currency")
  }
  invisible(TRUE)
}

reconcile_ar <- function(ar, tolerance_vnd=1) {
  required <- c(
    "opening_ar_vnd", "new_obligations_vnd",
    "credit_notes_vnd", "cash_applied_vnd",
    "reported_closing_ar_vnd"
  )
  require_columns(ar, required, "ar_rollforward")
  if (any(!complete.cases(ar[required]))) {
    stop("ar_rollforward: missing financial values")
  }
  ar$calculated_closing_ar_vnd <- (
    ar$opening_ar_vnd + ar$new_obligations_vnd -
    ar$credit_notes_vnd - ar$cash_applied_vnd
  )
  ar$variance_vnd <- (
    ar$reported_closing_ar_vnd - ar$calculated_closing_ar_vnd
  )
  if (any(abs(ar$variance_vnd) > tolerance_vnd)) {
    stop("AR reconciliation failed")
  }
  ar
}
~~~

Khi đọc CSV, cần parse timestamp với timezone đã được xác nhận. Không dựa vào timezone mặc định của máy chạy. Với tiền, ưu tiên decimal/integer minor units hoặc kiểu số chính xác phù hợp; base R double trong ví dụ chỉ là minh họa.

### 9.2. Rscript entry point minh họa

~~~r
args <- commandArgs(trailingOnly=TRUE)
if (length(args) != 3L) {
  stop(
    "Usage: Rscript R/run_close.R ",
    "<period> <as_of_utc> <input_dir>"
  )
}

period <- args[[1]]
as_of_utc <- args[[2]]
input_dir <- args[[3]]

if (!grepl("^[0-9]{4}-[0-9]{2}$", period)) {
  stop("period must use YYYY-MM")
}

as_of <- as.POSIXct(
  as_of_utc,
  format="%Y-%m-%dT%H:%M:%SZ",
  tz="UTC"
)
if (is.na(as_of)) {
  stop("as_of_utc must be an ISO UTC timestamp")
}

bookings <- read.csv(
  file.path(input_dir, "bookings.csv"),
  stringsAsFactors=FALSE
)
ar <- read.csv(
  file.path(input_dir, "ar_rollforward.csv"),
  stringsAsFactors=FALSE
)

bookings$confirmed_at_utc <- as.POSIXct(
  bookings$confirmed_at_utc,
  format="%Y-%m-%dT%H:%M:%SZ",
  tz="UTC"
)

validate_bookings(bookings)
ar_checked <- reconcile_ar(ar)

run_id <- paste0(
  "close-", period, "-",
  format(as_of, "%Y%m%dT%H%M%SZ", tz="UTC")
)
output_dir <- file.path("outputs", period, run_id)
if (dir.exists(output_dir)) {
  stop("Run output already exists; use a new attempt ID")
}
dir.create(output_dir, recursive=TRUE)

write.csv(
  ar_checked,
  file.path(output_dir, "ar_reconciliation.csv"),
  row.names=FALSE,
  na=""
)
writeLines(
  c(
    paste("run_id:", run_id),
    paste("period:", period),
    paste("as_of_utc:", as_of_utc),
    "status: COMPUTED_NOT_APPROVED"
  ),
  file.path(output_dir, "run_summary.txt")
)
~~~

Đây là entry point tối giản: nó chưa đọc snapshot IDs, chưa hash input/output, chưa ghi lockfile checksum, chưa kiểm tra watermark và chưa publish. Bản production phải bổ sung những phần này trước khi được đưa vào lịch chạy.

### 9.3. Lệnh chạy R

~~~powershell
Rscript R/run_close.R 2026-11 2026-12-03T16:59:59Z data/frozen/close-2026-11
~~~

Để tái lập môi trường R, lưu R version và renv.lock; restore dependencies trong project environment. Không cài package tùy tiện vào library dùng chung rồi coi đó là environment đã khóa.

## 10. Kiểm tra chất lượng trước khi phát hành

### 10.1. Test pyramid

| Loại kiểm tra | Kiểm tra điều gì? | Ví dụ |
| --- | --- | --- |
| Unit tests | Hàm biến đổi riêng lẻ | Công thức net obligation, timezone boundary |
| Contract tests | Schema, required fields, key, grain | Booking ID duy nhất, amount numeric |
| Integration tests | Các nguồn nối với nhau | Payment allocation có booking reference hợp lệ |
| Reconciliation tests | Tổng số liệu khớp nguồn đối soát | AR roll-forward, provider-to-bank variance |
| Regression tests | Kết quả không đổi ngoài thay đổi đã duyệt | Fixture golden outputs |
| Smoke tests | Pipeline có thể chạy đầu-cuối | Một kỳ nhỏ/partition test |
| Operational tests | Log, manifest, permissions, retries | Không ghi đè run, lỗi có status |
| Security/privacy checks | Output và logs không lộ dữ liệu | PII masking, secret scan, access review |

Không chỉ kiểm tra code chạy hết. Pipeline có thể chạy thành công nhưng lấy nhầm ngày, duplicate rows hoặc bỏ sót một nguồn.

### 10.2. Ma trận validation cho kỳ chốt

| Check ID | Kiểm tra | PASS | FAIL/BLOCK khi |
| --- | --- | --- | --- |
| SRC-01 | Source snapshot | Snapshot ID cố định, đúng period | Source thay đổi giữa run |
| SRC-02 | Watermark | Đạt cutoff/SLA đã duyệt | Partition thiếu hoặc trễ |
| SCH-01 | Schema | Required columns/types hợp lệ | Cột thiếu/đổi type ngoài contract |
| KEY-01 | Primary key | Unique, non-null theo grain | Duplicate/null chưa giải thích |
| REF-01 | Referential integrity | Orphan trong tolerance và có reason | Orphan vượt policy hoặc không rõ |
| TIME-01 | Timestamp | UTC/timezone và boundary hợp lệ | Local/UTC lẫn lộn hoặc parse lỗi |
| CUR-01 | Currency | Native currency và FX policy hợp lệ | Cộng nhiều currency chưa chuẩn hóa |
| REC-01 | AR roll-forward | Variance trong tolerance được duyệt | Chênh vượt tolerance |
| REC-02 | Provider-to-bank | Match/exception được phân loại | Chênh không giải thích vượt materiality |
| MET-01 | Business metrics | Công thức/denominator đúng contract | Metric thay đổi không có approval |
| REG-01 | Regression | Golden fixture khớp hoặc variance có giải thích | Chênh ngoài ngưỡng |
| SEC-01 | Privacy/access | Chỉ output được phép | PII/secret lộ hoặc quyền vượt mức |

### 10.3. Không dùng một tolerance cho mọi thứ

Tolerance cần phụ thuộc:

- đơn vị (VND, %, số dòng, số ngày);
- quy mô và materiality;
- rounding/FX policy;
- source latency và SLA;
- rủi ro nghiệp vụ nếu sai;
- owner có quyền phê duyệt.

Ví dụ, số lượng booking canonical thường yêu cầu khớp chính xác sau deduplication; chênh lệch bank reconciliation có thể có tolerance tiền nhỏ đã phê duyệt; freshness cần đo bằng phút/giờ/ngày theo SLA. Ghi cả giá trị actual, expected, variance và tolerance; chỉ ghi PASS/FAIL là chưa đủ để điều tra.

### 10.4. Regression baseline

Lưu một fixture nhỏ, ẩn danh hoặc tổng hợp, có expected outputs:

- row counts và distinct keys;
- sums theo currency;
- booking/AR/payment metrics;
- unmatched exception counts;
- schema version;
- manifest structure.

Khi code thay đổi, chạy fixture trước. Nếu output đổi, xác định đó là bug hay logic change đã được phê duyệt. Không cập nhật golden output chỉ để test xanh; phải có reviewer và changelog giải thích.

## 11. Lịch tái chạy ở kỳ chốt tiếp theo

### 11.1. Lịch làm việc tương đối theo ngày chốt

Gọi **T** là thời điểm kết thúc kỳ theo business timezone. Lịch dưới đây là mẫu, cần thay theo SLA của Finance, nguồn dữ liệu và quy trình duyệt.

| Mốc | Việc cần làm | Người phụ trách | Điều kiện hoàn tất |
| --- | --- | --- | --- |
| T−5 đến T−3 | Xác nhận kỳ, cutoff, metric contract, schema changes và owners | Analytics + Finance | Run specification được duyệt |
| T−2 | Kiểm tra quyền truy cập, source availability, dependency lock và storage | Data Engineering | Preflight PASS |
| T | Đóng cửa sổ nghiệp vụ theo period end exclusive | Finance/Business owner | Cutoff được ghi nhận |
| T+1 | Chụp snapshot nguồn, ghi IDs/watermarks, chạy provisional | Data Engineering + Analyst | Manifest và preliminary QA |
| T+2 | Reconcile booking, payment, settlement, bank và AR | Analyst + Finance Ops | Exceptions có amount/reason/owner |
| T+3 | Xử lý exception, kiểm tra late-arriving data và rerun có version | Data owners | Không còn blocker chưa giải thích |
| T+4 | Đóng snapshot final theo SLA, chạy regression và independent review | Analyst + Reviewer | QA report PASS |
| T+5 | Business sign-off, publish final, lưu manifest và handoff | Finance approver + Analytics | Artifact final có version |
| T+30 hoặc muộn hơn | Cập nhật cohort outcome D30 sau khi đủ maturity | Analytics + Data Engineering | Matured cohort report riêng |

Không bắt buộc T+5 hoặc T+30 cho mọi doanh nghiệp. Đây là nhịp minh họa để phân biệt **financial period close** với **outcome maturity**. Báo cáo cash theo bank value date có thể final sớm theo statement SLA, trong khi collection D30 của booking cuối kỳ phải chờ thêm thời gian.

### 11.2. Tách provisional, final và matured outcomes

Một kỳ chốt có thể có nhiều trạng thái hợp lệ:

| Artifact | Khi phát hành | Nội dung |
| --- | --- | --- |
| Provisional close | Sau snapshot đầu tiên | Số liệu ban đầu, ghi rõ nguồn còn chờ |
| Final financial close | Khi source cutoff và reconciliation đạt | Kết quả theo ledger/date basis đã chốt |
| Matured cohort update | Sau D7/D30/D60 follow-up | Collection behavior của cohort đã đủ tuổi |
| Restated close | Khi có correction được phê duyệt | Bản điều chỉnh có lý do và lineage |

Không giữ báo cáo tài chính ở trạng thái provisional chỉ vì D30 chưa mature nếu hai sản phẩm có định nghĩa và lịch phát hành khác nhau. Thay vào đó, gắn maturity label vào từng metric và công bố cohort update theo lịch riêng.

### 11.3. Checklist trước khi nhấn Run

- [ ] Kỳ và timezone đúng; start inclusive/end exclusive.
- [ ] Snapshot IDs đã chốt cho từng source.
- [ ] Event/ingestion watermarks đạt SLA hoặc được đánh dấu provisional.
- [ ] Code commit và lockfile đã xác nhận.
- [ ] Config version và thresholds đã được duyệt.
- [ ] Service account còn quyền đọc nguồn và ghi output.
- [ ] Output run path chưa tồn tại và đủ dung lượng.
- [ ] Không có thay đổi schema/metric chưa review.
- [ ] Người reviewer và approver sẵn sàng nhận kết quả.

### 11.4. Checklist sau khi Run

- [ ] Run status SUCCESS; process exit code bằng 0.
- [ ] Manifest có input/output hashes, snapshot IDs, code/config versions và timestamps.
- [ ] Source freshness và maturity hiển thị rõ.
- [ ] Schema, uniqueness, references, currency và timestamp checks PASS.
- [ ] AR/payment/settlement/bank reconciliation đạt tolerance.
- [ ] Regression tests khớp hoặc variance có giải thích.
- [ ] Exceptions có owner, age, materiality và next action.
- [ ] Output chưa publish cho tới khi reviewer/approver sign-off.
- [ ] Bản phát hành có version, as-of date và đường dẫn truy vết.

## 12. Xử lý late data, backfill và thay đổi logic

### 12.1. Late-arriving records

Khi một payment hoặc bank statement đến sau cutoff:

1. Ghi nhận source, event time, ingestion time, amount, currency và reference.
2. Xác định bản ghi thuộc period nào theo metric contract.
3. Đánh giá materiality và ảnh hưởng tới KPI/decision.
4. Giữ snapshot cũ; tạo snapshot/run version mới nếu cần tính lại.
5. Chạy lại validation và reconciliation.
6. Lưu variance giữa bản cũ và bản mới.
7. Xin phê duyệt restatement nếu bản đã phát hành bị ảnh hưởng.

Không sửa trực tiếp file final đã phát hành. Không đổi cutoff hồi tố để “đưa” bản ghi vào một kỳ nếu accounting/business policy không cho phép.

### 12.2. Backfill/restatement decision

| Tình huống | Hướng xử lý |
| --- | --- |
| Late event nhỏ hơn materiality, không đổi quyết định | Ghi exception và đưa vào kỳ/refresh theo policy |
| Late event vượt materiality | Tạo rerun version, so sánh và xin sign-off |
| Bug trong code ảnh hưởng metric lịch sử | Backfill các kỳ liên quan theo phạm vi được duyệt |
| Schema đổi nhưng metric không đổi | Version schema, kiểm tra contract, chạy regression |
| Metric definition đổi | Tạo metric version mới, restate khi cần và thông báo consumer |
| Source snapshot không thể tái tạo | Đánh dấu limitation; không tuyên bố reproduce chính xác |

### 12.3. Báo cáo variance giữa hai run

Mỗi rerun cần có bảng:

| Metric | Previous version | New version | Absolute variance | Relative variance | Reason |
| --- | ---: | ---: | ---: | ---: | --- |
| GBV | … | … | … | … | late booking/status fix |
| Customer cash | … | … | … | … | bank statement received |
| Closing AR | … | … | … | … | allocation correction |
| Unmatched amount | … | … | … | … | reference mapping |

Giải thích variance bằng source record category và logic thay đổi. Nếu không xác định được lý do, giữ trạng thái investigation; không ghi “data updated” chung chung.

### 12.4. Schema evolution

Khi source thêm/bỏ/đổi kiểu cột:

- phát hiện bằng schema contract;
- xác định thay đổi backward-compatible hay breaking;
- kiểm tra downstream SQL/Python/R;
- cập nhật schema version và changelog;
- thêm fixture/test cho trường hợp mới;
- chạy song song hoặc shadow run nếu rủi ro cao;
- chỉ promote khi owner duyệt.

Không tự động bỏ cột lạ hoặc tự ép kiểu dữ liệu không rõ ý nghĩa để pipeline tiếp tục chạy.

## 13. Runbook sự cố

| Triệu chứng | Nguyên nhân có thể | Hành động đầu tiên | Khi nào cần dừng phát hành? |
| --- | --- | --- | --- |
| Source snapshot trễ | Upstream job hoặc provider file chưa đến | Kiểm tra watermark, hỏi data owner, ghi provisional | Khi thiếu nguồn trọng yếu |
| Duplicate keys | Retry/CDC hoặc join sai grain | Xác minh source keys và dedup policy | Khi ảnh hưởng totals/metric |
| Orphan payments | Mapping ID, late booking hoặc nguồn thiếu | Triage theo age/provider/reference | Khi vượt tolerance hoặc không phân loại được |
| AR variance | Thiếu allocation, credit note hoặc adjustment | Đối chiếu ledger và as-of | Khi vượt materiality |
| Bank mismatch | Batch payout, FX, fees hoặc bank posting delay | So statement và value date | Khi khoản trọng yếu chưa giải thích |
| Unexpected KPI shift | Schema, business mix hoặc code regression | Compare snapshots, segments và code diff | Khi không xác định được driver |
| Environment failure | Package/driver/permission | Restore lockfile, kiểm tra service account | Khi không thể reproduce approved environment |
| Output path exists | Rerun cùng run ID | Dùng attempt/version mới theo policy | Không ghi đè artifact cũ |
| Manifest missing | Run bị ngắt hoặc writer lỗi | Giữ run quarantined, tạo incident | Không publish khi thiếu lineage |
| PII/secret xuất hiện trong log | Logging/access bug | Chặn phân phối, xử lý theo privacy incident process | Dừng ngay và escalate |

### 13.1. Incident record tối thiểu

Mỗi incident cần ghi:

- incident ID và thời điểm phát hiện;
- run ID, period, snapshot và code version;
- symptom, severity và phạm vi ảnh hưởng;
- metric/artifact bị ảnh hưởng;
- owner và người escalation;
- hành động đã thực hiện, thời điểm và kết quả;
- quyết định hold/rerun/restatement;
- nguyên nhân gốc và biện pháp ngăn tái diễn.

Không sửa dữ liệu nguồn trực tiếp để làm pipeline pass. Sửa phải đi qua owner của hệ thống nguồn hoặc quy trình correction được phê duyệt.

## 14. Bàn giao ownership và quyền vận hành

### 14.1. Ma trận trách nhiệm gợi ý

| Công việc | Data Analyst | Data Engineering | Finance/Data owner | Approver |
| --- | --- | --- | --- | --- |
| Metric definitions | R | C | A/R | C |
| Source schema/watermark | C | R | A/R | I |
| SQL/transform logic | R | C | C | I |
| Pipeline scheduling/runtime | C | R | C | I |
| Reconciliation | R | C | A/R | I |
| QA review | R | C | C | A |
| Publish report | R | C | C | A |
| Incident response | R | R | A/R theo nguồn | I |
| Restatement approval | C | C | R | A |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối), C = Consulted, I = Informed. Mỗi việc chỉ nên có một A được chỉ định rõ. Bảng là mẫu; thay bằng RACI thực tế của tổ chức.

### 14.2. Backup và bus factor

Không để chỉ một người biết:

- nguồn dữ liệu và cách xin quyền;
- định nghĩa metric và ngoại lệ;
- cách restore environment;
- lệnh chạy và output location;
- ngưỡng QA/reconciliation;
- lịch phát hành và người phê duyệt.

Người backup cần thực hiện một lần dry run có reviewer quan sát, không chỉ đọc README. Nếu chỉ tác giả gốc có thể tái tạo kết quả, bàn giao chưa hoàn tất.

### 14.3. Access handoff

Trước ngày chuyển giao:

1. Liệt kê service accounts, data roles, warehouse schemas và output destinations.
2. Xác định quyền cần cho runner, reviewer và approver.
3. Kiểm tra credential rotation và expiry.
4. Xác nhận người backup có quyền cần thiết.
5. Thu hồi access cá nhân không còn cần thiết.
6. Lưu contact/escalation path cho nguồn do nhóm khác sở hữu.

Không gửi credential qua README, email/plain text hoặc manifest. Chuyển quyền qua hệ thống quản lý access được phê duyệt.

## 15. README và biên bản bàn giao mẫu

### 15.1. README quick start

~~~text
PROJECT:
OWNER:
BACKUP:
BUSINESS QUESTION:
DECISION USE:
REPORT PERIOD / TIMEZONE:
METRIC CONTRACT:

INPUT SOURCES:
  source name:
  owner/contact:
  table/file:
  grain/key:
  snapshot/watermark:
  freshness SLA:

ENVIRONMENT:
  Python or R version:
  dependency lockfile:
  system/database drivers:
  restore command:

CONFIGURATION:
  example config path:
  period parameter:
  as-of cutoff:
  approved thresholds:
  secret manager reference (no secret value):

RUN:
  preflight:
  command:
  expected runtime:
  output path:
  manifest location:

VALIDATION:
  test command:
  required checks:
  reconciliation owners:
  blocker criteria:

PUBLISH:
  reviewer:
  approver:
  consumer destination:
  version naming:

SUPPORT:
  source owner:
  pipeline owner:
  finance owner:
  incident escalation:
~~~

### 15.2. Biên bản bàn giao

~~~text
HANDOFF ID:
PROJECT / REPORT:
PERIOD COMPLETED:
NEXT PERIOD:
HANDOFF DATE:
OUTGOING OWNER:
INCOMING OWNER:
BACKUP:

DELIVERABLES:
  code repository + commit:
  SQL version:
  environment lock:
  configuration:
  metric dictionary:
  lineage:
  runbook:
  test suite:
  latest manifest:
  latest approved output:

REPRODUCIBILITY:
  input snapshot IDs:
  input hashes:
  cutoff/timezone:
  code/config version:
  expected output hashes or golden metrics:
  reproduce result:

KNOWN LIMITATIONS:
OPEN EXCEPTIONS:
PENDING DECISIONS:
NEXT CLOSE DATE / CUTOFF:
NEXT CLOSE CHECKLIST OWNER:
APPROVAL:
  incoming owner:
  reviewer:
  business approver:
ACCEPTANCE DATE:
~~~

### 15.3. Tiêu chí bàn giao đạt

Chỉ đánh dấu accepted khi người nhận:

- có thể truy cập đúng source và output theo quyền;
- restore được environment từ lockfile;
- chạy reproduce trên snapshot đã lưu;
- so sánh kết quả với golden outputs;
- hiểu các metric và date basis;
- biết phân loại provisional/final/restated;
- xử lý được ít nhất một tình huống lỗi giả lập;
- biết gọi đúng source owner, reviewer và approver.

“Đã gửi code” hoặc “đã chia sẻ notebook” không phải tiêu chí nghiệm thu.

## 16. Bài tập thực hành và đáp án

**Quy tắc:** Bài A–F dùng cùng một tình huống bàn giao minh họa trong tài liệu. Nếu đề bài thay đổi snapshot hoặc cutoff, chỉ áp dụng thay đổi được nêu trong bài đó; không cộng dồn các tình huống độc lập.

### Bài A — Xác định kiểu chạy

Một báo cáo tháng 11 đã final. Người tiếp nhận thực hiện bốn hành động:

1. Chạy lại với cùng commit, config và snapshot để kiểm tra tính tái lập.
2. Nạp bank statement đến muộn, tạo snapshot mới và tính lại tháng 11.
3. Chạy tháng 12 bằng cùng logic đã duyệt.
4. Sửa logic phân loại refund và tính lại các tháng 8–11.

Hãy phân loại từng hành động là reproduce, rerun cùng kỳ, next-period run hay backfill/restatement. Nêu output version cần tạo và vì sao không được ghi đè bản final cũ.

### Bài B — Kiểm tra cutoff và maturity

Kỳ tháng 11 dùng giờ Asia/Ho_Chi_Minh, bắt đầu 01/11/2026 00:00 và kết thúc 01/12/2026 00:00 (exclusive).

1. Chuyển hai boundary sang UTC.
2. Vì sao end-exclusive an toàn hơn cutoff 30/11 23:59:59?
3. Một payment có event time 30/11 23:58 +07:00 nhưng ingestion time 03/12. Nó thuộc kỳ nào theo event-time contract?
4. Nếu source watermark chỉ đến 29/11, run có thể final không?
5. Một booking cuối tháng cần theo dõi collection D30. Vì sao financial close có thể final trước khi D30 cohort report final?
6. Nêu dữ liệu cần lưu trong manifest để giải thích late arrival.

### Bài C — Data contract và validation

Input có:

- bookings: booking_id, confirmed_at_utc, gross_value, currency;
- payments: allocation_id, booking_id, amount, received_at_utc, currency;
- AR: opening, new obligations, credit notes, cash applied, closing.

1. Nêu grain và primary key của mỗi bảng.
2. Nêu 5 contract checks cần chạy trước transform.
3. Vì sao payments không bắt buộc unique theo booking_id?
4. Nêu cách phát hiện orphan payment references.
5. AR opening 2,6; new obligations 12,0; credit notes 0,6; cash applied 7,0; reported closing 7,2. Tính closing expected và variance.
6. Nếu tolerance được duyệt là 0,01 tỷ, check PASS hay FAIL?
7. Nêu lý do không tự tăng tolerance sau khi thấy FAIL.

### Bài D — Reproducibility và idempotency

Một pipeline có run ID cố định. Khi chạy lần hai, nó append thêm các rows vào bảng summary. Cùng code và snapshot nhưng tổng KPI tăng gấp đôi.

1. Xác định lỗi thiết kế.
2. Đề xuất cách làm output idempotent.
3. Nêu 6 trường trong manifest cần có.
4. Vì sao không dùng tên file latest.csv làm lineage?
5. Nếu rerun cùng run ID nhưng output path đã tồn tại, nên làm gì?
6. Phân biệt code version, config version và source snapshot ID.

### Bài E — Lập lịch kỳ chốt

Giả sử period end là T, Finance yêu cầu final report sau khi source SLA đạt. Hãy lập lịch từ T−3 đến T+5 gồm preflight, snapshot, provisional, reconciliation, exception resolution, regression, independent review và sign-off. Nêu riêng lịch matured D30 nếu cohort cuối kỳ chưa đủ tuổi.

### Bài F — Incident và quyền sở hữu

Trong ngày chốt:

- payment source watermark chậm;
- bank reconciliation có variance vượt materiality;
- người analyst chính nghỉ phép;
- dashboard consumer tự động refresh theo file mới nhất.

1. Nêu thứ tự hành động để tránh publish sai.
2. Ai cần được thông báo và ai có quyền quyết định hold?
3. Vì sao không đổi file latest để dashboard đọc output provisional?
4. Nêu thông tin trong incident record.
5. Đề xuất biện pháp giảm bus factor.
6. Viết điều kiện để resume/publish.

### Rubric tự chấm

| Tiêu chí | Trọng số gợi ý |
| --- | ---: |
| Run types, cutoff và manifest | 20% |
| Data contracts và validation | 20% |
| Idempotency, versioning và reproducibility | 20% |
| Next-close calendar và incident response | 20% |
| Ownership, security và acceptance | 20% |

<details>
<summary>Đáp án và hướng dẫn tự đối chiếu</summary>

### Bài A

1. Cùng code/config/snapshot: **reproduce**. Tạo run attempt hoặc reproduction record mới, so sánh output hashes/golden metrics.
2. Bank statement mới cho tháng 11: **rerun cùng kỳ**. Lưu snapshot mới, manifest mới và variance report; nếu bản cũ đã final, phê duyệt restatement khi material.
3. Tháng 12: **next-period run**. Giữ metric contract, period parameter và snapshot riêng.
4. Sửa refund logic và tính lại tháng 8–11: **backfill/restatement**. Cần code version mới, scope kỳ, reason, approval và output versions.
5. Không ghi đè vì bản đã phát hành là bằng chứng lịch sử của quyết định; cần giữ lineage và cho người đọc biết số thay đổi vì dữ liệu hay logic.

### Bài B

1. Start UTC: **31/10/2026 17:00:00Z**. End exclusive UTC: **30/11/2026 17:00:00Z**.
2. End-exclusive bao gồm mọi precision trước boundary và loại chính xác boundary của kỳ kế tiếp; 23:59:59 có thể bỏ sót milliseconds/microseconds.
3. Theo event-time contract, payment thuộc kỳ tháng 11; ingestion trễ phải được ghi nhận và có thể khiến run provisional hoặc rerun/restatement.
4. Không final nếu source trọng yếu chưa đạt watermark/SLA và policy không có ngoại lệ được duyệt. Đánh dấu blocked/provisional.
5. Financial close theo bank value date/ledger có thể chốt khi statement và reconciliation đủ; D30 booking cohort cần đủ 30 ngày follow-up từ booking cuối cùng cộng ingestion buffer.
6. Manifest: event time, ingestion time, source watermark, snapshot ID, as-of cutoff, timezone, run ID và late-arrival reason/source reference.

### Bài C

1. Bookings: một dòng/booking, key booking_id. Payments: một dòng/allocation, key allocation_id; booking_id có thể lặp. AR: một dòng/period hoặc receivable line tùy contract; phải xác định key rõ.
2. Required columns/types, key uniqueness/nulls, UTC timestamps, currency validity, non-negative/valid amount, referential integrity, source watermark. Chỉ cần năm nhưng nên kiểm tra tất cả phù hợp.
3. Một booking có thể nhiều payment allocations/partial payments/retries; uniqueness phải theo allocation/payment ID chứ không phải booking_id.
4. LEFT JOIN payments sang bookings và lọc booking_id không tìm thấy; phân loại orphan theo age/source.
5. Expected closing \(2,6+12,0-0,6-7,0=\boxed{7,0}\) tỷ. Variance reported−expected \(7,2-7,0=\boxed{+0,2}\) tỷ.
6. \(0,2>0,01\), nên **FAIL** và chặn publish cho đến khi giải thích/điều chỉnh theo quy trình.
7. Tăng tolerance sau khi thấy lỗi làm thay đổi policy theo kết quả; che giấu lỗi và phá tính độc lập của control. Owner phải duyệt threshold trước kỳ.

### Bài D

1. Append không kiểm soát khiến mỗi run cộng lại dữ liệu đã ghi, tạo duplicate outputs.
2. Ghi vào run-specific immutable path/table partition keyed by run_id; overwrite staging có kiểm soát hoặc atomic replace cho target được version; không append lặp nếu không có merge key/dedup policy.
3. Ví dụ: run_id, period, cutoff/timezone, code SHA, config version, source snapshot IDs, watermarks, dependency lock, input/output hashes, checks, status và approval.
4. latest.csv có thể đổi nội dung mà không giữ lịch sử; không xác định snapshot, code hay config nào tạo ra nó.
5. Không ghi đè. Tạo attempt ID mới hoặc chạy compare-only theo policy, giữ artifact cũ.
6. Code version xác định logic; config version xác định tham số/threshold; source snapshot ID xác định dữ liệu đầu vào.

### Bài E

Ví dụ:

- T−3: xác nhận period/timezone, definitions, owners, config và source SLA.
- T−2: preflight quyền, schema, dependency, output path.
- T: cutoff end-exclusive và ghi run specification.
- T+1: freeze snapshot/watermarks, chạy provisional.
- T+2: reconciliation và phân loại exceptions.
- T+3: owner xử lý exception, snapshot mới nếu có late data; rerun có version.
- T+4: final snapshot theo SLA, regression/smoke tests, reviewer độc lập.
- T+5: approver sign-off, publish final, lưu manifest/runbook.
- D30: lên lịch theo ngày booking cuối cohort +30 ngày + ingestion buffer, không mặc nhiên T+30 nếu booking cohort có thời điểm cuối kỳ cụ thể.

### Bài F

1. Tạm chặn publish/consumer refresh; ghi run blocked/provisional; báo data owner về watermark; Finance Ops và approver về variance; kiểm tra dashboard pin version.
2. Data Engineering xử lý watermark; Finance Ops/Data owner xử lý variance; Analytics lead/approver quyết định hold/publish; backup analyst tiếp nhận run.
3. File latest có thể khiến consumer đọc bản provisional như final, không có version/approval gate.
4. Incident ID, period/run/snapshot/code, symptom, amount/metric impact, severity, owners, timestamps, actions, status, decision và root cause.
5. Backup thực hiện dry run, docs/runbook, service account, ownership map, access review và shared knowledge.
6. Source watermark đạt hoặc ngoại lệ được phê duyệt; variance đã match/giải thích trong tolerance; tests pass; reviewer sign-off; dashboard trỏ đúng immutable final version.

</details>

## 17. Checklist nghiệm thu và bàn giao cho kỳ kế tiếp

### 17.1. Gói bàn giao

- [ ] README mô tả business question, scope, owner và backup.
- [ ] Metric dictionary ghi rõ grain, event date, timezone, currency và công thức.
- [ ] Data contract ghi source, schema, keys, watermark và SLA.
- [ ] SQL/Python/R được version control và review.
- [ ] Environment được khóa bằng lockfile.
- [ ] Config mẫu không chứa secret.
- [ ] Runbook có lệnh chạy, output location, checks và incident response.
- [ ] Manifest mẫu cùng một manifest thật của lần chạy gần nhất.
- [ ] QA report, golden fixture và regression tests.
- [ ] Bản output final được phê duyệt và có version.

### 17.2. Tái chạy được

- [ ] Người nhận restore được environment.
- [ ] Người nhận có quyền truy cập nguồn và output.
- [ ] Reproduce cùng snapshot tạo kết quả tương đương.
- [ ] Input snapshot IDs và hashes được lưu.
- [ ] Cutoff/timezone/maturity được áp dụng nhất quán.
- [ ] Run mới không ghi đè artifact cũ.
- [ ] Failed run không tự publish.
- [ ] Rerun/restatement tạo version và variance report.

### 17.3. Sẵn sàng cho kỳ chốt tiếp theo

- [ ] Period, cutoff và calendar đã xác nhận với Finance.
- [ ] Data owners xác nhận nguồn và SLA.
- [ ] Schema/dependency/access preflight PASS.
- [ ] Source snapshots và watermarks được ghi.
- [ ] Provisional/final/matured artifacts được phân biệt.
- [ ] Reconciliation thresholds được phê duyệt.
- [ ] Reviewer, approver và backup đã được chỉ định.
- [ ] Dashboard pin đúng version đã sign-off.
- [ ] Late-data và escalation process đã rõ.

### 17.4. Tiêu chí hoàn tất

Bàn giao chỉ được chấp nhận khi người nhận có thể tự chạy lại một kỳ đã đóng, giải thích các variance chính, chỉ ra nguồn của từng metric, xử lý được một lỗi giả lập và tạo run manifest đầy đủ. Nếu người nhận vẫn cần tác giả cũ cung cấp đường dẫn, snapshot, công thức hoặc thao tác thủ công, bàn giao chưa đạt.

## 18. Những điều cần nhớ

1. **Bàn giao là chuyển quyền sở hữu kết quả và quy trình.** Chia sẻ notebook chưa đủ.
2. **Mỗi run cần danh tính và lineage.** Lưu period, cutoff, timezone, code, config, environment, source snapshots và output hashes.
3. **Tách reproduce, rerun, next-period và backfill.** Chúng có mục đích và quy tắc version khác nhau.
4. **Giữ snapshot bất biến.** Không dùng bảng nguồn thay đổi liên tục để chứng minh một kết quả cũ có thể tái lập.
5. **Thiết kế idempotent.** Rerun không nhân đôi dữ liệu và không ghi đè bản final.
6. **Validation phải chặn phát hành.** Schema, freshness, keys, currency, reconciliation và privacy đều có điều kiện PASS/BLOCK.
7. **Financial close khác outcome maturity.** Một báo cáo kỳ có thể final trong khi cohort D30 còn chờ.
8. **Late data cần version và variance.** Không sửa âm thầm output đã công bố.
9. **Có owner, backup và runbook.** Người khác phải có thể vận hành khi tác giả vắng mặt.
10. **Chỉ publish bản đã duyệt.** Dashboard và consumer phải trỏ đúng immutable approved version.

**Kết luận:** Một capstone phân tích hoàn chỉnh phải kết thúc bằng một gói bàn giao có thể tái lập và vận hành. Người nhận cần biết dữ liệu nào đã được dùng, logic nào tạo kết quả, cách chạy kỳ tiếp theo, các kiểm tra nào bắt buộc phải đạt, cách xử lý khi nguồn trễ hoặc số liệu lệch và ai có quyền phê duyệt phát hành. Khi các điều kiện đó được đáp ứng, pipeline mới thực sự sẵn sàng cho kỳ chốt kế tiếp.


