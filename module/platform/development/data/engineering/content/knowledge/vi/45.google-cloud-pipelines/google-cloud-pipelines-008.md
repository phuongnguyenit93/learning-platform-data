# Mô phỏng thiếu tệp, load job lỗi hoặc vượt quota rồi khôi phục, backfill và so sánh mart với kết quả chuẩn

## 1. Mục tiêu và giới hạn thực hành

Một pipeline chỉ được xem là khôi phục khi dữ liệu đúng đã đến người dùng, không phải khi nút tác vụ chuyển sang màu xanh. Bài này xây dựng một bài diễn tập có thể lặp lại cho pipeline theo lô trên Google Cloud:

```text
Cloud Storage → kiểm tra manifest → BigQuery staging
              → chuẩn hóa, khử trùng → mart ứng viên
              → đối chiếu chuẩn → công bố mart
```

Trong phạm vi DATA_ENGINEERING, đây là phần vận hành của thiết kế kho dữ liệu: bảo vệ tính đầy đủ khi thu thập, biến đổi có thể chạy lại, kiểm tra chất lượng và lưu nguồn gốc của từng lần backfill. Cách tổ chức staging, kiểm thử và công bố cũng dùng được khi Spark xử lý lớp trung gian hoặc dbt xây dựng mart.

Sau bài học, bạn cần làm được:

- Phân biệt thiếu đầu vào, lỗi dữ liệu của load job, giới hạn tốc độ và quota dài hạn.
- Tiêm lỗi có kiểm soát rồi chứng minh pipeline đã chặn dữ liệu không đầy đủ.
- Khôi phục đúng điểm lỗi, không tạo bản ghi trùng do retry.
- Backfill một khoảng ngày xác định mà không làm thay đổi ngày ngoài phạm vi.
- So sánh mart theo khóa, chỉ tiêu và nguồn gốc với một bộ kết quả chuẩn độc lập.

**Đây là thiết kế diễn tập, không phải yêu cầu gây lỗi trên hệ thống thật.** Dùng fixture trong bộ nhớ và adapter giả lập cho lưu trữ, load job, quota và đồng hồ. Không xóa object thật, không cố tiêu thụ hết quota, không gọi API hoặc đổi hạn mức để làm bài. SQL ở phần sau là tài liệu tham chiếu cho GoogleSQL; bài viết này không thực thi SQL hay tạo tài nguyên. Nếu chuyển thành bài lab có thực thi, chỉ dùng môi trường thử nghiệm được cấp phép và có giới hạn chi phí riêng.

## 2. Hợp đồng dữ liệu của bài diễn tập

### 2.1. Quy tắc nghiệp vụ

Hệ thống tổng hợp đơn hàng theo ngày nghiệp vụ và kênh bán:

| Thuộc tính | Quy ước |
|---|---|
| Khóa của một đơn | `(business_date, order_id)` |
| Ngày nghiệp vụ | Có sẵn trong nguồn; không suy từ thời gian chạy pipeline |
| Phiên bản mới nhất | Bản có `updated_at` lớn nhất trong cùng khóa đơn |
| Bản lặp giống hệt | Được loại trước khi chọn phiên bản mới nhất |
| Cùng khóa và `updated_at`, nhưng khác nội dung | Lỗi xung đột, phải chặn thay vì chọn ngẫu nhiên |
| Đơn được tính doanh thu | Phiên bản mới nhất có `status = PAID` |
| Tiền | Số nguyên VND, không dùng số thực |
| Grain của mart | Một hàng cho mỗi `(business_date, channel)` có đơn PAID |
| Kênh hợp lệ | `app`, `web` |
| Trạng thái hợp lệ | `PAID`, `CANCELLED` |

Trong fixture, ngày của một đơn không thay đổi và không có hoàn tiền hay thuế. `CANCELLED` không đóng góp vào số đơn đã thanh toán hoặc doanh thu. Đây là quy ước của bài, không phải mô hình đầy đủ của mọi hệ thống thương mại.

### 2.2. Manifest kỳ vọng

Manifest do phía nguồn phát hành sau khi hoàn tất xuất dữ liệu. Nó là hợp đồng đầu vào, không phải danh sách được suy ra từ các file tình cờ tìm thấy.

| Ngày | Tên file trong snapshot | Số hàng dữ liệu, không tính header |
|---|---|---:|
| 2026-01-12 | `orders_20260112_a.csv` | 3 |
| 2026-01-12 | `orders_20260112_b.csv` | 3 |
| 2026-01-13 | `orders_20260113_a.csv` | 3 |
| 2026-01-13 | `orders_20260113_b.csv` | 2 |

Trong adapter giả lập, dùng các tên trên làm khóa object. Mỗi mục manifest có tên, số hàng kỳ vọng và digest của byte nội dung chuẩn. Tính digest từ chính fixture đã chốt; không nhập một chuỗi checksum tùy ý rồi xem đó là bằng chứng toàn vẹn. Số hàng kỳ vọng được đối chiếu sau parse/load, không thay thế kiểm tra digest.

Một manifest cho mỗi ngày còn có:

- `manifest_id`, `manifest_revision` và thời điểm đóng snapshot;
- `schema_version = orders_v1`;
- danh sách file chính xác, không có wildcard;
- trạng thái nguồn đã hoàn tất xuất dữ liệu;
- quy tắc xử lý phiên bản sửa chữa.

Kiểm tra đầu vào phải so sánh **tập file kỳ vọng với tập file nhận được**. Có ba file trong bốn file không có nghĩa là dữ liệu đã sẵn sàng. Tệp ngoài danh sách không tự động được đưa vào load.

Với Cloud Storage, lưu generation/checksum trong lineage và dùng tên object bất biến. Không đưa generation number vào URI của BigQuery load job. Xem [Load CSV data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv).

### 2.3. Fixture đầu vào đầy đủ

Mỗi block là một file UTF-8, có một dòng header. Thời gian `updated_at` đều là UTC. Các ca lỗi ở phần 5 dùng bản sao của fixture này.

**orders_20260112_a.csv**

```csv
order_id,business_date,channel,amount_vnd,status,updated_at
O101,2026-01-12,web,100000,PAID,2026-01-12T09:00:00Z
O102,2026-01-12,app,200000,PAID,2026-01-12T10:00:00Z
O103,2026-01-12,web,50000,CANCELLED,2026-01-12T11:00:00Z
```

**orders_20260112_b.csv**

```csv
order_id,business_date,channel,amount_vnd,status,updated_at
O102,2026-01-12,app,180000,PAID,2026-01-12T12:00:00Z
O104,2026-01-12,app,120000,PAID,2026-01-12T13:00:00Z
O104,2026-01-12,app,120000,PAID,2026-01-12T13:00:00Z
```

**orders_20260113_a.csv**

```csv
order_id,business_date,channel,amount_vnd,status,updated_at
O201,2026-01-13,web,70000,PAID,2026-01-13T09:00:00Z
O202,2026-01-13,app,300000,PAID,2026-01-13T10:00:00Z
O203,2026-01-13,web,90000,CANCELLED,2026-01-13T11:00:00Z
```

**orders_20260113_b.csv**

```csv
order_id,business_date,channel,amount_vnd,status,updated_at
O204,2026-01-13,web,130000,PAID,2026-01-13T12:00:00Z
O205,2026-01-13,app,50000,PAID,2026-01-13T13:00:00Z
```

## 3. Thiết kế điểm kiểm soát trước khi tiêm lỗi

### 3.1. Tách trạng thái pipeline khỏi trạng thái dịch vụ

Một mô hình điều phối tối thiểu:

```mermaid
flowchart TD
    A[Kiểm tra manifest] --> B{Đủ file và đúng snapshot?}
    B -- Không --> W[WAITING_INPUT hoặc BLOCKED_INPUT]
    B -- Có --> C[READY]
    C --> D[Gửi hoặc tra cứu load job]
    D --> E{Kết quả xác định?}
    E -- Chưa --> P[LOAD_PENDING: tra cứu cùng job ID]
    P --> D
    E -- Lỗi dữ liệu --> F[LOAD_FAILED: sửa đầu vào]
    E -- Giới hạn tạm thời --> R[RETRY_WAIT: backoff có giới hạn]
    R --> D
    E -- Quota dài hạn --> Q[PAUSED_QUOTA]
    E -- Thành công --> G[LOADED]
    G --> H[TRANSFORMED]
    H --> I{Quality và đối chiếu chuẩn đạt?}
    I -- Không --> V[VALIDATION_FAILED]
    I -- Có --> J[VALIDATED]
    J --> K[Công bố nguyên tử]
    K --> L[PUBLISHED]
```

Các trạng thái trên là thiết kế của bài lab. Trong BigQuery, job có `PENDING`, `RUNNING`, `DONE`; `DONE` vẫn có thể là thất bại nếu có `status.errorResult`. Tham khảo [Manage jobs](https://docs.cloud.google.com/bigquery/docs/managing-jobs).

Điều kiện đi tiếp cần tường minh:

```text
load_ok =
    job.state == DONE
    AND job.errorResult không tồn tại
    AND loaded_rows == manifest.expected_rows

publish_ok =
    tất cả ngày trong phạm vi có đầu vào hoàn chỉnh
    AND chất lượng raw/canonical/mart đạt
    AND đối chiếu chuẩn không có chênh lệch
    AND giữ được quyền công bố độc quyền cho bảng đích
```

Load job thành công chưa chứng minh nghiệp vụ đúng: giá trị tiền âm hoặc kênh không hợp lệ vẫn có thể parse được. Vì vậy kiểm tra chất lượng không chỉ nằm ở bước load.

### 3.2. Phân biệt lần chạy logic và lần thử kỹ thuật

Ghi ít nhất các định danh sau:

| Định danh | Ý nghĩa |
|---|---|
| `run_id` | Một lần xử lý logic của một phạm vi và snapshot |
| `partition_date` | Ngày nghiệp vụ đang được xử lý |
| `manifest_revision` | Phiên bản đầu vào đã cố định |
| `attempt` | Lần thử có kết quả xác định trong cùng bước |
| `job_id` | Định danh job ở dịch vụ |
| `transform_version` | Phiên bản SQL, dbt model hoặc mã Spark |
| `publication_id` | Phiên bản mart được phép phục vụ |

Ví dụ quy ước định danh nội bộ:

```text
logical_key = hash(pipeline, business_date, manifest_digest, schema_version)
job_id      = "load_" + logical_key + "_a01"
staging     = vùng riêng cho logical_key và attempt
```

Nếu timeout, tra cứu bằng **cùng project, location và job ID** trước khi gửi lại. Xem [Running jobs programmatically](https://docs.cloud.google.com/bigquery/docs/running-jobs).

`jobs.insert` với cùng ID có tính idempotent. Job đã thất bại cần attempt/ID mới để thực thi lại; đầu vào đổi cần manifest revision mới. Load job thất bại không nạp một phần dữ liệu. Xem [tài liệu load CSV](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv).

**Suy luận thiết kế:** tính nguyên tử từng job không bao phủ workflow. Nếu a thành công, b lỗi, staging vẫn có thể chứa a. Bài này chọn một load job cho snapshot của mỗi ngày và staging riêng; mart không đọc vùng đang load.

### 3.3. Chính sách retry theo nguyên nhân

| Nhóm lỗi | Tín hiệu cần lưu | Hành động trong bài lab |
|---|---|---|
| Thiếu file theo manifest | Tên file còn thiếu, deadline đầu vào | Chờ có giới hạn; quá hạn chuyển blocked, không load phần còn lại |
| CSV/schema không hợp lệ | Reason, vị trí lỗi, schema, digest | Không retry mù; sửa nguồn hoặc parser theo hợp đồng |
| Chưa rõ job đã được nhận | Job ID đã cấp, lỗi mạng | Tra cứu/reconcile trước khi gửi lại |
| Giới hạn tốc độ ngắn hạn | `rateLimitExceeded`, scope, message | Giảm đồng thời, backoff có jitter và giới hạn số lần |
| Quota dài hạn | `quotaExceeded`, tên quota, scope | Tạm dừng; phân tích tải và khả năng phục hồi, không retry liên tục |
| Không đủ quyền | `accessDenied` hoặc lỗi quyền tương ứng | Dừng nhánh, xử lý quyền tối thiểu; không coi mọi HTTP 403 là quota |

Google phân biệt `rateLimitExceeded` với `quotaExceeded`; cần đọc reason và message để xác định hạn mức và cách xử lý. Không hard-code một con số quota cho mọi project. Gộp các load nhỏ và giảm tốc độ gửi có thể giảm áp lực quota. Xem [Troubleshoot quota and limit errors](https://docs.cloud.google.com/bigquery/docs/troubleshoot-quotas).

Ca lỗi dùng schema tường minh và `maxBadRecords = 0`, không bỏ qua cột lạ. Cho phép bỏ dòng có thể làm load thành công nhưng thiếu dữ liệu. Xem [các tùy chọn CSV](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv#csv_options).

## 4. Chuẩn bị môi trường mô phỏng

### 4.1. Thành phần cần có

Không cần tài khoản Google Cloud để mô phỏng luồng điều khiển. Test harness có thể gồm:

1. **Object store giả:** map từ tên file sang byte nội dung.
2. **Manifest validator:** so sánh tập file, digest, schema và ngày.
3. **Load adapter giả:** trả trạng thái job theo kịch bản, ghi dữ liệu vào staging trong bộ nhớ khi thành công.
4. **Đồng hồ ảo:** ghi thời gian chờ, không thực sự ngủ.
5. **Transformer:** áp dụng quy tắc ở mục 2.1.
6. **Publisher giả:** thay thế phạm vi dữ liệu nguyên tử, có thể mô phỏng rollback.
7. **Assertion runner:** so sánh kết quả và lưu bằng chứng.

Các response giả phải gắn `simulated = true`. Một lỗi giả chỉ kiểm chứng cách pipeline ra quyết định, không chứng minh quota thực tế, IAM hay đường truyền của Google Cloud đã được kiểm thử.

### 4.2. Trạng thái ban đầu cho mỗi ca độc lập

Mỗi ca M, L, Q bắt đầu từ một bản sao mới:

- Kho object chứa bốn fixture chuẩn trước khi áp dụng lỗi.
- Staging rỗng.
- Mart chưa có dữ liệu ngày 12 và 13.
- Mart có một hàng ngoài phạm vi để thử bảo vệ dữ liệu:

| business_date | channel | paid_orders | revenue_vnd |
|---|---|---:|---:|
| 2026-01-11 | app | 1 | 9000 |

Phạm vi backfill là `[2026-01-12, 2026-01-14)`: gồm ngày 12 và 13, không gồm ngày 14. Ngày 11 là hàng bảo vệ, không tham gia tổng doanh thu của phạm vi backfill.

Bản chuẩn được giữ riêng, chỉ đọc. Không sửa fixture chuẩn để làm test lỗi; không chạy ca L trên dữ liệu còn sót của ca M.

### 4.3. Mã giả của một lần xử lý

```text
execute_date(date, manifest_revision):
    manifest = read_fixed_manifest(date, manifest_revision)
    missing, unexpected, changed = validate_objects(manifest)

    if missing hoặc changed:
        record_input_failure(...)
        return BLOCKED_INPUT

    context = get_or_create_load_context(manifest)
    outcome = reconcile_or_submit(context)  # ID được lưu trước lần gửi

    if outcome chưa xác định:
        return LOAD_PENDING
    if outcome là rateLimitExceeded:
        schedule_bounded_retry(context)
        return RETRY_WAIT
    if outcome là quotaExceeded:
        return PAUSED_QUOTA
    if outcome là lỗi xác định khác:
        return LOAD_FAILED

    assert staging_rows(context) == manifest.expected_rows
    canonical = validate_and_choose_latest(staging(context))
    candidate = aggregate_paid_orders(canonical)
    validate_candidate(candidate)
    return VALIDATED(candidate, lineage=context)

backfill(start_inclusive, end_exclusive):
    acquire_publication_ownership()
    candidates = execute_date cho từng ngày trong khoảng
    if bất kỳ ngày nào chưa VALIDATED:
        giữ nguyên mart đã công bố
        return NOT_PUBLISHED

    compare_with_independent_expected(candidates)
    atomic_replace_range(start_inclusive, end_exclusive, candidates)
    record_publication_and_lineage()
    return PUBLISHED
```

Trong bài này công bố cả khoảng một lần, sau khi mọi ngày đều đạt. Có thể thiết kế công bố từng ngày trong hệ thống khác, nhưng phải công bố rõ ngày nào hoàn tất và consumer chỉ đọc những ngày đủ điều kiện.

## 5. Tiêm lỗi, chẩn đoán và khôi phục

### 5.1. Ca M: thiếu một file bắt buộc

**Tiêm lỗi:** bỏ khóa `orders_20260112_b.csv` khỏi map object của bản sao diễn tập. Manifest vẫn yêu cầu file đó.

**Lần chạy thất bại phải chứng minh:**

- Validator báo thiếu đúng file b của ngày 12.
- Không gửi load job cho ngày 12.
- Không công bố cả khoảng backfill.
- Hàng bảo vệ ngày 11 giữ nguyên.
- Thông báo có ngày nghiệp vụ, manifest revision, file thiếu và deadline; không ghi nội dung nhạy cảm của file vào log.

Nếu chỉ đọc file a ngày 12, bạn sẽ thấy hai đơn PAID với doanh thu 300000 VND. Con số này có vẻ hợp lý nhưng thiếu đơn O104 và bỏ qua bản sửa mới nhất của O102. Do đó kiểm tra `revenue_vnd > 0` sẽ không phát hiện thiếu dữ liệu.

**Khôi phục:**

1. Đưa lại đúng byte của file b chuẩn vào map.
2. Kiểm tra lại toàn bộ manifest ngày 12, không chỉ sự tồn tại của file.
3. Chạy lại từ cổng đầu vào; nếu ngày 13 đã có candidate hợp lệ cùng snapshot và phiên bản biến đổi, có thể tái sử dụng candidate đó.
4. Đối chiếu cả khoảng, rồi mới công bố.
5. Chạy backfill cùng khoảng thêm lần nữa và xác nhận mart không tăng hàng hoặc tăng doanh thu.

Nếu nhà cung cấp gửi một file b đã sửa nội dung, đây là snapshot revision mới, không phải khôi phục nguyên trạng. Phải lưu cả revision cũ và mới trong lineage.

### 5.2. Ca L: load job lỗi vì dữ liệu không hợp lệ

**Tiêm lỗi:** trong bản sao `orders_20260113_b.csv`, đổi `amount_vnd` của O204 từ `130000` thành `NOT_A_NUMBER`.

Có hai cổng cần phân biệt:

- Nếu manifest vẫn giữ digest chuẩn, bài test phải dừng ở kiểm tra toàn vẹn trước load.
- Để thực sự thử nhánh **load lỗi**, tạo manifest lỗi riêng cho ca L với digest khớp byte lỗi, nhưng vẫn giữ schema `amount_vnd: INTEGER`. Adapter giả lập quá trình parse theo schema và trả job `DONE` có `errorResult`.

Không bỏ qua kiểm tra checksum trong thiết kế chỉ để buộc lỗi đi sâu hơn.

**Bằng chứng trước khôi phục:**

```json
{
  "simulated": true,
  "scenario": "L",
  "partition_date": "2026-01-13",
  "state": "LOAD_FAILED",
  "job_status": "DONE",
  "error_reason": "invalid",
  "field": "amount_vnd",
  "publication_changed": false
}
```

Đây là event của test harness, không phải bản sao nguyên văn phản hồi Google Cloud. Không phụ thuộc vào một câu thông báo lỗi cố định của dịch vụ.

**Khôi phục:**

1. Giữ lại kết quả lỗi và manifest lỗi để điều tra.
2. Thay bằng file chuẩn, lập revision sửa chữa với digest tương ứng.
3. Cấp logical key/attempt phù hợp cho đầu vào mới; không cố sửa cấu hình một job ID đã kết thúc.
4. Load vào staging riêng; kiểm tra 5 hàng nguồn của ngày 13.
5. Biến đổi, đối chiếu và công bố theo cùng quy tắc với ca M.

Không vá trực tiếp `130000` vào mart rồi bỏ qua nguồn: lần backfill kế tiếp sẽ lại tái tạo lỗi từ đầu vào cũ.

**Test phụ bắt buộc:** giả lập adapter cho phép bỏ một hàng lỗi và trả load thành công. Kiểm tra số hàng phải chặn trường hợp chỉ còn 4/5 hàng của ngày 13. Mục tiêu là phát hiện “thành công nhưng thiếu dữ liệu”.

### 5.3. Ca Q: giới hạn tốc độ và quota

Không tạo hàng nghìn request thật để chạm quota. Cấu hình adapter trả hai kết quả từ chối tạo load job theo mẫu rút gọn:

```json
{
  "simulated": true,
  "http_status": 403,
  "error": {
    "reason": "rateLimitExceeded",
    "message": "Short-term submission limit in test adapter"
  },
  "accepted_job": false
}
```

Lần gửi thứ ba được chấp nhận và hoàn tất bình thường. Trong ca này `accepted_job = false` là thông tin do adapter chủ động biết, không phải giả định áp dụng cho mọi timeout mạng.

Chính sách thử nghiệm:

```text
max_total_attempts = 4       # gồm lần đầu
base_delay_seconds = 1
delay_cap_seconds = 30
overall_deadline_seconds = 60

delay(k) = min(30, 1 * 2^k) + jitter
k = 0 cho lần chờ đầu tiên
jitter thuộc [0, 1] giây
```

Dùng nguồn jitter cố định trong test. Khi jitter bằng 0 và dịch vụ phản hồi tức thì, đồng hồ ảo ghi các thời điểm gửi là 0, 1, 3 giây. Đây là tham số lab, không phải thời gian chờ chuẩn cho mọi quota của Google Cloud.

**Assertion cần có:**

- Có đúng ba lần gửi trong ca thành công, hai lần chờ.
- Không có vòng lặp không giới hạn.
- Không để SDK retry bên trong và scheduler retry bên ngoài nhân số lần gửi ngoài dự kiến.
- Số task đồng thời không vượt ngưỡng cấu hình của harness.
- Hết deadline hoặc hết số lần thử thì dừng nhánh, không công bố.
- Sau load thành công, kết quả mart bằng chuẩn, không nhân ba dữ liệu.

**Biến thể quota dài hạn:** adapter trả `quotaExceeded`. Pipeline chuyển `PAUSED_QUOTA`, lưu quota/scope từ message và chờ điều kiện tiếp tục. Sau tín hiệu giả `quota_available`, reconcile trạng thái rồi backfill. Không dùng lịch 1, 2, 4 giây cho mọi lỗi quota. Trong vận hành thật, khoảng chờ, gộp batch và phương án tăng quota phải dựa vào hạn mức cụ thể, như hướng dẫn trong [tài liệu xử lý quota BigQuery](https://docs.cloud.google.com/bigquery/docs/troubleshoot-quotas).

### 5.4. Ca bổ sung: phản hồi load thành công bị mất

Cho adapter nhận job, hoàn tất load nhưng làm rơi phản hồi đầu tiên.

Kết quả đúng là:

1. Ledger đã lưu job ID trước khi gửi.
2. Task thức lại và tra cứu đúng job.
3. Nhận trạng thái thành công, kiểm tra staging rồi đi tiếp.
4. Số lần load có hiệu lực vẫn bằng một.

Kết quả sai thường gặp là sinh job ID mới và append lại toàn bộ dữ liệu. Khử trùng trong mart có thể che lỗi này, nhưng raw count và lineage vẫn phải phát hiện nó.

## 6. Backfill có phạm vi và công bố an toàn

### 6.1. Lập kế hoạch trước khi chạy lại

Một kế hoạch backfill phải chứa:

```text
phạm vi:              [2026-01-12, 2026-01-14)
snapshot:             manifest revision được cố định cho từng ngày
schema:               orders_v1
biến đổi:             phiên bản đã ghi trong run
phương thức thay thế: thay toàn bộ hàng mart trong phạm vi
cổng công bố:         mọi ngày đạt kiểm tra và không có diff
ngoài phạm vi:        giữ nguyên
đồng thời:            một chủ công bố cho bảng mart
```

Không dùng `CURRENT_DATE()` làm ngày backfill. Việc chạy lại ngày cũ vào một ngày khác phải tạo cùng kết quả với cùng snapshot và phiên bản mã.

Trong fixture này, tổng hợp chỉ phụ thuộc từng ngày nên phạm vi hai ngày là đủ. Nếu mart có chỉ tiêu lũy kế, cửa sổ 7 ngày, dimension thay đổi theo thời gian, dữ liệu đến muộn hoặc đơn chuyển ngày, cần tính lại các ngày phụ thuộc. Không mặc định phạm vi nguồn bị lỗi cũng chính là toàn bộ phạm vi downstream bị ảnh hưởng.

### 6.2. Tạo candidate trước, thay thế sau

Với backfill toàn ngày, thay thế hàng trong phạm vi thường dễ kiểm chứng hơn append. Khóa mart là `(business_date, channel)`. Candidate phải có đủ dữ liệu của phạm vi, không chỉ các hàng “đã thay đổi”.

GoogleSQL sau chỉ minh họa công bố bằng **bảng tạm**, sau khi `candidate` đã đạt kiểm tra ở mục 7:

```sql
CREATE TEMP TABLE published (
  business_date DATE,
  channel STRING,
  paid_orders INT64,
  revenue_vnd INT64
);

INSERT INTO published
VALUES (DATE '2026-01-11', 'app', 1, 9000);

-- Hai lần công bố cùng candidate để thử tính idempotent.
FOR pass IN (SELECT 1 AS n UNION ALL SELECT 2 AS n) DO
  BEGIN TRANSACTION;

  DELETE FROM published
  WHERE business_date >= DATE '2026-01-12'
    AND business_date < DATE '2026-01-14';

  INSERT INTO published
    (business_date, channel, paid_orders, revenue_vnd)
  SELECT business_date, channel, paid_orders, revenue_vnd
  FROM candidate;

  COMMIT TRANSACTION;
END FOR;

ASSERT (
  SELECT COUNT(*)
  FROM published
  WHERE business_date = DATE '2026-01-11'
    AND channel = 'app'
    AND paid_orders = 1
    AND revenue_vnd = 9000
) = 1 AS 'Ngay ngoai pham vi bi thay doi';

ASSERT (SELECT COUNT(*) FROM published) = 5
  AS 'Replay lam tang so hang';
```

Hai lệnh xóa/chèn phải nằm trong cùng transaction. Trong BigQuery, transaction hỗ trợ DML và có thể commit hoặc rollback các thay đổi cùng nhau; không đưa DDL tạo bảng permanent vào transaction. Xem [Multi-statement transactions](https://docs.cloud.google.com/bigquery/docs/transactions).

Trong publisher giả, tiêm thêm lỗi giữa xóa và chèn rồi xác nhận rollback giữ nguyên phiên bản mart cũ. Với triển khai thật, không để hai backfill hoặc live run cùng sửa một bảng mart mà thiếu cơ chế điều phối. Snapshot candidate cũng phải bất biến trong lúc kiểm tra và công bố.

Ghi `PUBLISHED` sau khi đã xác nhận commit. Nếu mất phản hồi commit, cần đối chiếu publication ledger và dữ liệu trước khi kết luận thất bại. Việc thay lại cùng snapshot có tính idempotent vẫn phải tôn trọng quyền công bố và phiên bản đang phục vụ.

## 7. Đối chiếu mart với kết quả chuẩn

### 7.1. Việc người học cần làm trước khi xem đáp án

Từ bốn file ở mục 2, tự tính:

1. Tổng hàng raw của từng ngày.
2. Số đơn sau khi chọn phiên bản mới nhất.
3. Số đơn PAID và doanh thu theo ngày, kênh.
4. Những hàng mart sẽ sai nếu không lấy phiên bản mới nhất.
5. Những assertion sẽ thất bại khi thiếu file hoặc bỏ một hàng parse lỗi.

Bản chuẩn phải được tính độc lập từ fixture đã chốt và quy tắc nghiệp vụ. Không dùng chính model đang kiểm thử để sinh cả `actual` lẫn `expected`, vì cùng một lỗi có thể xuất hiện ở hai phía.

### 7.2. Phần tự đối chiếu

| Lớp | Ngày 12 | Ngày 13 | Cả phạm vi |
|---|---:|---:|---:|
| Hàng raw | 6 | 5 | 11 |
| Phiên bản phân biệt sau bỏ bản lặp giống hệt | 5 | 5 | 10 |
| Đơn mới nhất | 4 | 5 | 9 |
| Đơn PAID mới nhất | 3 | 4 | 7 |
| Doanh thu PAID, VND | 400000 | 550000 | 950000 |

Giải thích ngày 12:

- O102 được tính 180000, không phải 200000 và không cộng hai phiên bản.
- O104 có hai hàng raw giống hệt nhưng chỉ là một đơn 120000.
- O103 bị hủy nên không góp vào mart.

**Mart chuẩn của phạm vi backfill:**

| business_date | channel | paid_orders | revenue_vnd |
|---|---|---:|---:|
| 2026-01-12 | app | 2 | 300000 |
| 2026-01-12 | web | 1 | 100000 |
| 2026-01-13 | app | 2 | 350000 |
| 2026-01-13 | web | 2 | 200000 |

Hàng ngày 11 không nằm trong bảng chuẩn này. Nếu tính cả hàng bảo vệ trong mart đã công bố thì có 5 hàng và doanh thu 959000 VND, nhưng số đối chiếu backfill vẫn là 4 hàng và 950000 VND.

### 7.3. SQL tham chiếu tự chứa cho đường biến đổi chuẩn

Script sau dùng bảng tạm để diễn đạt fixture, logic và assertions. Nó không mô phỏng API Cloud Storage hay BigQuery load; các lỗi tải phải được kiểm tra qua adapter ở mục 5. Nếu chạy script trong BigQuery, đó vẫn là thực thi truy vấn có sử dụng tài nguyên, chỉ thực hiện trong lab được phép.

```sql
CREATE TEMP TABLE raw_fixture (
  source_file STRING,
  order_id STRING,
  business_date DATE,
  channel STRING,
  amount_vnd INT64,
  status STRING,
  updated_at TIMESTAMP
);

INSERT INTO raw_fixture VALUES
  ('12_a', 'O101', DATE '2026-01-12', 'web', 100000, 'PAID',
   TIMESTAMP '2026-01-12 09:00:00+00'),
  ('12_a', 'O102', DATE '2026-01-12', 'app', 200000, 'PAID',
   TIMESTAMP '2026-01-12 10:00:00+00'),
  ('12_a', 'O103', DATE '2026-01-12', 'web', 50000, 'CANCELLED',
   TIMESTAMP '2026-01-12 11:00:00+00'),
  ('12_b', 'O102', DATE '2026-01-12', 'app', 180000, 'PAID',
   TIMESTAMP '2026-01-12 12:00:00+00'),
  ('12_b', 'O104', DATE '2026-01-12', 'app', 120000, 'PAID',
   TIMESTAMP '2026-01-12 13:00:00+00'),
  ('12_b', 'O104', DATE '2026-01-12', 'app', 120000, 'PAID',
   TIMESTAMP '2026-01-12 13:00:00+00'),
  ('13_a', 'O201', DATE '2026-01-13', 'web', 70000, 'PAID',
   TIMESTAMP '2026-01-13 09:00:00+00'),
  ('13_a', 'O202', DATE '2026-01-13', 'app', 300000, 'PAID',
   TIMESTAMP '2026-01-13 10:00:00+00'),
  ('13_a', 'O203', DATE '2026-01-13', 'web', 90000, 'CANCELLED',
   TIMESTAMP '2026-01-13 11:00:00+00'),
  ('13_b', 'O204', DATE '2026-01-13', 'web', 130000, 'PAID',
   TIMESTAMP '2026-01-13 12:00:00+00'),
  ('13_b', 'O205', DATE '2026-01-13', 'app', 50000, 'PAID',
   TIMESTAMP '2026-01-13 13:00:00+00');

ASSERT (SELECT COUNT(*) FROM raw_fixture) = 11
  AS 'Sai tong hang raw';

ASSERT (
  SELECT COUNTIF(
    order_id IS NULL OR business_date IS NULL OR updated_at IS NULL
    OR channel IS NULL OR channel NOT IN ('app', 'web')
    OR status IS NULL OR status NOT IN ('PAID', 'CANCELLED')
    OR amount_vnd IS NULL OR amount_vnd < 0
  )
  FROM raw_fixture
) = 0 AS 'Du lieu vi pham hop dong';

CREATE TEMP TABLE canonical AS
SELECT DISTINCT
  order_id, business_date, channel, amount_vnd, status, updated_at
FROM raw_fixture;

ASSERT (
  SELECT COUNT(*)
  FROM (
    SELECT business_date, order_id, updated_at
    FROM canonical
    GROUP BY business_date, order_id, updated_at
    HAVING COUNT(*) > 1
  )
) = 0 AS 'Cung phien ban nhung noi dung xung dot';

CREATE TEMP TABLE latest AS
SELECT *
FROM canonical
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY business_date, order_id
  ORDER BY updated_at DESC
) = 1;

ASSERT (SELECT COUNT(*) FROM latest) = 9
  AS 'Sai so don moi nhat';

CREATE TEMP TABLE candidate AS
SELECT
  business_date,
  channel,
  COUNT(*) AS paid_orders,
  SUM(amount_vnd) AS revenue_vnd
FROM latest
WHERE status = 'PAID'
GROUP BY business_date, channel;

CREATE TEMP TABLE expected (
  business_date DATE,
  channel STRING,
  paid_orders INT64,
  revenue_vnd INT64
);

INSERT INTO expected VALUES
  (DATE '2026-01-12', 'app', 2, 300000),
  (DATE '2026-01-12', 'web', 1, 100000),
  (DATE '2026-01-13', 'app', 2, 350000),
  (DATE '2026-01-13', 'web', 2, 200000);

ASSERT (
  SELECT COUNT(*)
  FROM (
    SELECT business_date, channel FROM candidate
    GROUP BY business_date, channel HAVING COUNT(*) > 1
  )
) = 0 AS 'Trung khoa mart actual';

ASSERT (
  SELECT COUNT(*)
  FROM (
    SELECT business_date, channel FROM expected
    GROUP BY business_date, channel HAVING COUNT(*) > 1
  )
) = 0 AS 'Trung khoa mart expected';

CREATE TEMP TABLE diff AS
SELECT
  COALESCE(a.business_date, e.business_date) AS business_date,
  COALESCE(a.channel, e.channel) AS channel,
  a.paid_orders AS actual_orders,
  e.paid_orders AS expected_orders,
  a.revenue_vnd AS actual_revenue,
  e.revenue_vnd AS expected_revenue
FROM candidate AS a
FULL OUTER JOIN expected AS e
  ON a.business_date = e.business_date AND a.channel = e.channel
WHERE a.business_date IS NULL
   OR e.business_date IS NULL
   OR a.paid_orders IS DISTINCT FROM e.paid_orders
   OR a.revenue_vnd IS DISTINCT FROM e.revenue_vnd;

SELECT * FROM diff ORDER BY business_date, channel;

ASSERT (SELECT COUNT(*) FROM diff) = 0
  AS 'Mart khac ket qua chuan';

ASSERT (SELECT SUM(paid_orders) FROM candidate) = 7
  AS 'Sai tong don PAID';

ASSERT (SELECT SUM(revenue_vnd) FROM candidate) = 950000
  AS 'Sai tong doanh thu';
```

Bản script minh họa kiểm tra tổng raw. Trong harness phải bổ sung số hàng từng file/ngày theo manifest, vì tổng 11 vẫn có thể đúng khi mất một hàng ở file này nhưng lặp một hàng ở file khác.

Muốn thử đoạn công bố ở mục 6.2, đặt nó sau script này trong cùng phiên thực thi bảng tạm. Sau replay, chạy lại phép đối chiếu bằng cách lấy `actual` từ `published` trong đúng phạm vi ngày 12–13. Số hàng bằng 5 chưa đủ: nội dung từng hàng và hàng ngoài phạm vi đều phải đúng.

### 7.4. Vì sao cần nhiều tầng so sánh?

- **Tổng hàng:** phát hiện thiếu hoặc tăng dữ liệu rõ ràng.
- **Khóa duy nhất:** phát hiện hai hàng cùng grain trước khi join.
- **Đối chiếu toàn bộ khóa:** phát hiện hàng thừa, hàng thiếu và sai chỉ tiêu.
- **Tổng chỉ tiêu:** kiểm tra nhanh quy mô sai lệch.
- **Nguồn gốc:** xác nhận đang so cùng snapshot, phạm vi và phiên bản logic.
- **Replay:** phát hiện tác dụng phụ dù lần chạy đầu đúng.
- **Ngoài phạm vi:** phát hiện backfill xóa hoặc ghi nhầm ngày.

Nếu hoán đổi doanh thu giữa app và web trong cùng ngày, tổng doanh thu toàn ngày vẫn đúng nhưng đối chiếu theo khóa sẽ thất bại. Với fixture dùng INT64 VND, so sánh chính xác; không đặt tolerance tùy tiện. Với số đo thực trong bài toán khác, phải quy định trước sai số tuyệt đối/tương đối và cách xử lý NULL.

## 8. Bằng chứng vận hành và tiêu chí hoàn thành

### 8.1. Hồ sơ cho mỗi lần diễn tập

Lưu trong kết quả test, không lẫn với dữ liệu sản xuất:

| Nhóm | Nội dung |
|---|---|
| Kịch bản | M, L, Q; cờ mô phỏng; lỗi được tiêm ở đâu |
| Đầu vào | Ngày, manifest revision, danh sách và digest file |
| Điều phối | run ID, attempt, job ID, trạng thái trước/sau, thời gian ảo |
| Lỗi | Reason, scope/quota nếu có, quyết định retry/pause/block |
| Chất lượng | Raw count, canonical count, số đơn mới nhất, duplicate/conflict |
| Đối chiếu | Khóa khác biệt, actual/expected và kết quả assertion |
| Công bố | Publication ID, phạm vi thay thế, phiên bản mã |
| Bảo vệ | Mart không đổi khi lỗi, ngày ngoài phạm vi giữ nguyên |
| Replay | Số lần load có hiệu lực và mart sau chạy lại |

Không cần lưu toàn bộ payload đơn hàng vào log. Một đường dẫn fixture, digest, khóa lỗi cần thiết và job ID thường đủ cho bài diễn tập. Trong pipeline dùng dbt hoặc Spark, gắn phiên bản model/job và artifact kiểm thử tương ứng vào cùng lineage.

### 8.2. Ma trận nghiệm thu

| Kiểm thử | Trước khôi phục | Sau khôi phục |
|---|---|---|
| Thiếu file | Chặn ở manifest; chưa công bố | Đủ snapshot, mart khớp chuẩn |
| File sai digest | Chặn trước load | Revision và digest được xác nhận |
| Parse lỗi | Job thất bại; không retry mù | Load bản sửa, đủ số hàng |
| Bỏ qua một hàng lỗi | Load có thể xanh nhưng quality chặn | Không còn thiếu hàng |
| Rate limit | Chờ có giới hạn, giảm áp lực | Thành công trong ngân sách thử |
| Quota dài hạn | Pause, không tạo bão retry | Tiếp tục sau điều kiện phục hồi |
| Timeout sau submit | Tra cứu cùng ID | Một load có hiệu lực |
| Xung đột cùng phiên bản | Chặn ở canonical | Có quy tắc/nguồn sửa rõ ràng |
| Lỗi giữa xóa và chèn | Rollback, mart cũ còn nguyên | Công bố nguyên tử |
| Backfill lần hai | Không nhân đôi dữ liệu | Vẫn 4 hàng, 950000 VND trong phạm vi |
| Ngày ngoài phạm vi | Không bị ghi đè | Hàng ngày 11 vẫn là 9000 VND |

Một bài diễn tập đạt khi có bằng chứng cho cả **lần thất bại được chặn đúng** và **lần khôi phục đúng dữ liệu**. Chỉ chạy happy path, chỉ thấy job DONE, hoặc chỉ kiểm tra tổng doanh thu đều chưa đủ.

## 9. Câu hỏi tự kiểm tra

1. Vì sao đổi job ID ngay sau timeout có thể tạo load lặp?
2. Vì sao một load job nguyên tử không bảo đảm cả pipeline nhiều job nguyên tử?
3. Tại sao thiếu file b ngày 12 không thể xử lý bằng cách chấp nhận doanh thu 300000 VND?
4. Khi nào sửa file buộc phải tạo manifest revision mới?
5. Retry ngắn hạn và khôi phục sau quota dài hạn khác nhau ở điều kiện nào?
6. Nếu O102 chuyển sang ngày khác hoặc mart tính trung bình trượt 7 ngày, kế hoạch backfill phải đổi ra sao?
7. Khi tổng doanh thu đúng nhưng app/web sai, assertion nào sẽ tìm được lỗi?
8. Nếu công bố xong nhưng task mất phản hồi, cần kiểm tra gì trước lần chạy lại?

Điểm cốt lõi là giữ một chuỗi bằng chứng xuyên suốt: **snapshot đầu vào cố định → load có thể xác định kết quả → biến đổi đúng grain → đối chiếu độc lập → công bố có phạm vi → replay không đổi kết quả**.

