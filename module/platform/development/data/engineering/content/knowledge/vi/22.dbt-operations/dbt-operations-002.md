# Điều phối chạy dbt theo độ sẵn sàng của nguồn

## 1. Chạy đúng giờ chưa chắc đọc đúng dữ liệu

Một job dbt khởi động lúc 08:00 có thể chạy thành công trong khi pipeline nguồn vẫn nạp dở. Một bảng có timestamp rất mới cũng có thể chỉ chứa một phần dữ liệu của kỳ báo cáo. Nếu điều phối chỉ dựa trên lịch hoặc giá trị lớn nhất của cột thời gian, báo cáo có thể công bố số liệu thiếu mà không có lỗi SQL.

Điều phối theo độ sẵn sàng nghĩa là trước khi cho phép một phạm vi dbt chạy, hệ thống xác nhận đúng các đầu vào mà phạm vi đó cần:

- Đúng kỳ nghiệp vụ và phạm vi dữ liệu.
- Đúng batch hoặc phiên bản đã được công bố.
- Đã hoàn tất theo hợp đồng ingestion.
- Truy cập được và có cấu trúc phù hợp.
- Đạt những kiểm tra đầu vào bắt buộc.
- Có thể được đọc ổn định trong suốt lần chạy.

Sau đó, điều phối còn phải quản lý retry, cạnh tranh giữa các job, công bố kết quả và trạng thái của sản phẩm tiêu thụ.

Bài học dùng một tình huống tự chứa về công nợ hóa đơn. Ví dụ SQL và cấu hình hướng đến PostgreSQL với dbt CLI. Các nguyên tắc vẫn hữu ích khi nguồn do Spark hoặc công cụ khác nạp vào lakehouse; cách xác định snapshot, quyền và commit phải theo nền tảng thực tế.

Mục tiêu là thiết kế được điều kiện cho phép chạy có ý nghĩa, phân biệt freshness với completeness, giữ đúng đầu vào qua retry và không công bố báo cáo khi một nhánh bắt buộc chưa sẵn sàng.

## 2. Những khái niệm cần tách rõ

### 2.1. Freshness: dữ liệu gần nhất đã cũ bao lâu?

Một phép đo freshness thường dựa trên thời điểm tải mới nhất hoặc metadata của nền tảng. Nó hữu ích để phát hiện nguồn không được cập nhật đúng nhịp.

Ví dụ, lúc 01:00 UTC, bảng có bản ghi mới nhất được tải lúc 00:48 UTC. Tuổi dữ liệu theo phép đo đó là 12 phút.

Điều này không chứng minh bảng đã có đủ mọi dòng của ngày nghiệp vụ cần dùng. Một dòng mới có thể đến trước hàng nghìn dòng còn lại.

dbt có cấu hình kiểm tra freshness cho sources; cách cấu hình và lệnh sử dụng phụ thuộc phiên bản/engine. [Tài liệu freshness](https://docs.getdbt.com/reference/resource-configs/freshness).

### 2.2. Completeness: phạm vi yêu cầu đã đủ theo hợp đồng chưa?

Completeness trả lời câu hỏi “đã nhận đủ phần cần nhận chưa”, ví dụ:

- Đã nhận đủ các file thuộc manifest của ngày D.
- Đã xử lý tới một offset được producer công bố.
- Đã có đủ partition bắt buộc.
- Một snapshot đã hoàn tất với số lượng/đối chiếu được xác nhận.
- Producer đã đóng batch và không bổ sung ngầm vào nó nữa.

Một count hoặc checksum là bằng chứng hỗ trợ khi có kỳ vọng độc lập. Count không tự chứng minh dữ liệu đầy đủ nếu không biết cần bao nhiêu và vì sao.

Một file `_SUCCESS` hoặc một trường status chỉ có giá trị khi quy trình ghi nó bảo đảm đúng điều kiện hoàn tất. Đặt tên marker không tạo ra bảo đảm.

### 2.3. Readiness: có thể dùng cho công việc cụ thể không?

Readiness kết hợp yêu cầu của người tiêu thụ. Một source có thể đủ cho job A nhưng chưa đủ cho job B.

Ví dụ:

- Tổng hóa đơn chỉ cần nguồn hóa đơn.
- Báo cáo công nợ cần hóa đơn, thanh toán và danh mục khách.
- Báo cáo tài chính của một ngày có thể cần các nguồn cùng phạm vi/cutoff đã thống nhất.
- Một job backfill cần snapshot lịch sử, không nhất thiết yêu cầu timestamp tải mới trong vài phút gần đây.

Không có một cờ “ready toàn hệ thống” phù hợp mọi công việc.

### 2.4. Chất lượng và công bố kết quả là hai bước khác

Nguồn ready không có nghĩa model dbt chắc chắn đúng. Model vẫn cần build, tests, đối chiếu và điều kiện chấp nhận.

Build thành công không có nghĩa dashboard đã refresh. Một bộ nhiều model được tạo cũng không tự là một publication nguyên tử cho người đọc.

Một chuỗi khái niệm:

```text
Nguồn được công bố hoàn tất
→ đầu vào của run được xác định
→ kiểm tra readiness
→ build dbt
→ kiểm tra/chấp nhận output
→ công bố bộ dữ liệu
→ cập nhật consumer
```

Điều phối cần biết bằng chứng của từng bước thay vì dùng một trạng thái success chung cho mọi ý nghĩa.

## 3. Fixture: báo cáo công nợ cho một ngày nghiệp vụ

### 3.1. Kỳ dữ liệu và mục tiêu

Ngày nghiệp vụ cần xử lý là **04/10/2026**. Báo cáo phải được người dùng nhận trước **08:00 ngày 05/10/2026, Asia/Ho_Chi_Minh**, tương đương **01:00 UTC** cùng ngày.

Mọi mốc thời gian kỹ thuật trong bài ghi theo UTC, trừ khi nêu rõ giờ địa phương. Không lấy thời điểm job bắt đầu làm ngày nghiệp vụ cần xử lý.

Fixture có ba batch nguồn được yêu cầu:

| Nguồn | Batch được chọn | Dataset date | Số dòng hoàn chỉnh | Tổng tiền đối chiếu |
|---|---|---|---:|---:|
| invoices | INV_20261004_r1 | 2026-10-04 | 3 | 450000 đồng |
| payments | PAY_20261004_r1 | 2026-10-04 | 4 | 340000 đồng |
| customers | CUS_20261004_r1 | 2026-10-04 | 2 | Không áp dụng |

Tên batch có revision r1 để phân biệt một lần công bố với một bản sửa sau. Không suy revision lớn nhất bằng cách sắp xếp tên chuỗi; tập đầu vào được chọn phải được ghi rõ.

Dataset date của customers ở đây là snapshot khách được chấp nhận cho kỳ báo cáo. Không giả định một dimension luôn phải có cùng ngày với mọi fact ở tất cả hệ thống; đó là hợp đồng cụ thể của fixture.

### 3.2. Hóa đơn

| invoice_id | customer_id | amount_vnd |
|---|---|---:|
| I1 | C1 | 100000 |
| I2 | C1 | 200000 |
| I3 | C2 | 150000 |

Một dòng/hóa đơn. Khóa không null/duy nhất, tiền không null/không âm.

### 3.3. Thanh toán

| payment_id | invoice_id | paid_amount_vnd |
|---|---|---:|
| P1 | I1 | 60000 |
| P2 | I1 | 30000 |
| P3 | I2 | 200000 |
| P4 | I3 | 50000 |

Một dòng/giao dịch thanh toán. Một hóa đơn có thể có nhiều thanh toán. Không join hóa đơn trực tiếp vào các dòng thanh toán rồi sum amount hóa đơn, vì I1 sẽ bị đếm hai lần.

Fixture chỉ xét thanh toán hợp lệ đã chuẩn hóa, không có hủy/hoàn tiền hoặc nhiều tiền tệ. Mọi payment tham chiếu hóa đơn thuộc phạm vi đã xác định.

### 3.4. Khách hàng

| customer_id | customer_name |
|---|---|
| C1 | An |
| C2 | Bình |

Danh mục snapshot có khóa duy nhất và bao phủ mọi khách của ba hóa đơn.

### 3.5. Output mong đợi khi cả ba nguồn hoàn chỉnh

Theo hóa đơn:

| invoice_id | invoice_amount_vnd | paid_amount_vnd | outstanding_vnd |
|---|---:|---:|---:|
| I1 | 100000 | 90000 | 10000 |
| I2 | 200000 | 200000 | 0 |
| I3 | 150000 | 50000 | 100000 |

Theo khách:

| customer_id | invoice_count | invoice_amount_vnd | paid_amount_vnd | outstanding_vnd |
|---|---:|---:|---:|---:|
| C1 | 2 | 300000 | 290000 | 10000 |
| C2 | 1 | 150000 | 50000 | 100000 |

Tổng: **3 hóa đơn**, **450000 đồng hóa đơn**, **340000 đồng thanh toán**, **110000 đồng còn lại**.

Đây là oracle của fixture. Không đóng cứng số dòng/tổng này cho mọi ngày production.

## 4. Timeline cho thấy freshness chưa đủ

### 4.1. Nguồn đến không đồng thời

Ngày 05/10/2026:

| Thời điểm UTC | Sự kiện |
|---|---|
| 00:35 | Snapshot customers hoàn tất và được công bố |
| 00:40 | Batch invoices hoàn tất và được công bố |
| 00:48 | Payments đã có P1/P2/P3, chưa có P4; timestamp tải mới nhất là 00:48 |
| 00:52 | P4 đã có; producer xác nhận và công bố batch payments r1 hoàn chỉnh |
| 01:00 | Hạn sản phẩm sẵn sàng cho người dùng |

Giả sử lúc 00:49, kiểm tra freshness cho phép dữ liệu trong vòng 60 phút. Payments có tuổi chỉ 1 phút nên không bị xem là cũ.

Tuy nhiên batch mới có 3/4 dòng và tổng thanh toán 290000. Nếu build sớm, báo cáo có thể cho công nợ:

```text
450000 - 290000 = 160000 đồng
```

Nó cao hơn kết quả đúng **50000 đồng**, đúng bằng P4 chưa tới. SQL có thể chạy thành công, các khóa đang có vẫn duy nhất và timestamp nguồn vẫn mới.

### 4.2. Điều kiện đúng cho báo cáo công nợ

Trước khi chạy phạm vi công nợ, phải có:

1. INV r1, PAY r1 và CUS r1 đúng ngày 04/10.
2. Mỗi batch đã được producer công bố hoàn tất theo hợp đồng.
3. Số lượng/đối chiếu và các kiểm tra chất lượng bắt buộc đạt.
4. Các batch đó có thể được đọc ổn định, không bị sửa trong lúc build.
5. Danh tính runtime truy cập được đúng relation/cột.
6. Không có writer khác đang xử lý/công bố cùng phạm vi ngoài thiết kế.

Trạng thái lúc 00:49 là **chờ payments**, không phải “fresh nên chạy”.

Lúc 00:52 nguồn đủ theo fixture; vẫn phải tính thời gian build, tests và cập nhật consumer để biết có kịp 01:00 không. Nguồn ready trước deadline không tự bảo đảm sản phẩm kịp deadline.

## 5. Thiết kế hợp đồng công bố nguồn

### 5.1. Control record phải gắn với dữ liệu cụ thể

Một bản ghi batch có thể chứa:

```text
source_name
dataset_date
batch_id
producer_generation
status
declared_row_count
declared_total_vnd
completed_at
schema_version
data_location_or_snapshot_id
content_fingerprint
```

Không phải mọi trường đều bắt buộc ở mọi nền tảng; phải có đủ để nhận diện phạm vi và xác minh điều kiện mà job cần.

Hợp đồng của fixture:

- Khóa control là source_name + dataset_date + batch_id.
- Một batch chỉ chuyển sang PUBLISHED sau khi dữ liệu đã commit/hiển thị đúng với marker.
- PUBLISHED chỉ batch đầy đủ theo phạm vi được producer xác nhận.
- Dữ liệu của batch được giữ bất biến; bản sửa có batch/revision mới.
- Reader có thể ghim đúng batch/snapshot, không đọc một con trỏ bị đổi ngầm.
- Counts/totals trong control đến từ manifest/đối soát của producer; consumer đối chiếu lại trên phạm vi đã ghim.
- Không có hai control record mâu thuẫn cho cùng định danh.

Một trường status trong bảng không tự làm được những việc đó. Pipeline ingestion phải thực thi và kiểm chứng giao thức công bố.

### 5.2. Cơ chế hoàn tất theo loại nguồn

| Loại nguồn | Bằng chứng có thể phù hợp |
|---|---|
| Tệp theo batch | Manifest liệt kê đủ tệp/partition, marker sau commit, checksum/count theo hợp đồng |
| Database snapshot | Snapshot ID hoặc staging generation đã đóng và được công bố |
| Luồng CDC | Offset/cutoff đã xác nhận, không dùng đơn thuần max timestamp của event |
| API phân trang | Đã nhận đủ trang/phạm vi, token/cursor và quy tắc nguồn được xử lý |
| Bảng lakehouse | Snapshot/commit đã hoàn tất, cùng manifest phạm vi khi có nhiều bảng |
| Nguồn không có marker | Cần thiết kế bằng chứng thay thế và giới hạn rõ; polling row count ổn định chưa chắc đủ |

Một table snapshot nguyên tử không tự xác nhận ba bảng nguồn thuộc cùng bộ kỳ dữ liệu. Cần chọn một bộ đầu vào tương thích theo công việc.

### 5.3. Batch rỗng hợp lệ phải có cách biểu diễn

Nếu một ngày thực sự không có thanh toán, batch hoàn chỉnh có thể có 0 dòng và tổng 0. “Không thấy dòng” cũng có thể là ingestion chưa chạy.

Một marker hợp lệ với expected count 0 giúp phân biệt hai tình huống. Không dùng điều kiện `count(*) > 0` làm quy tắc readiness phổ quát.

Freshness theo max timestamp trên một batch rỗng không có timestamp dòng để đo. Khi đó cần chính sách riêng dựa trên control/metadata hoàn tất; không bịa một dòng giao dịch để làm freshness pass.

Fixture chính có 4 thanh toán, nhưng thiết kế điều phối phải xử lý được ngày rỗng theo hợp đồng thực tế.

### 5.4. Phân biệt sự kiện đánh thức với bằng chứng sẵn sàng

Một event “payments completed” có thể bị gửi lặp, đến muộn hoặc đến trước khi consumer nhìn thấy dữ liệu do lỗi thứ tự công bố.

Event nên đánh thức bộ đánh giá readiness. Bộ đánh giá đọc lại control/data theo hợp đồng, kiểm tra đúng batch và quyết định. Không coi việc nhận event là đủ để bỏ qua mọi kiểm tra.

Tương tự, cron tạo cơ hội đánh giá theo thời gian; cron không chứng minh nguồn hoàn tất.

## 6. Ghim đầu vào trước khi build

### 6.1. Giải quyết khoảng cách giữa kiểm tra và sử dụng

Giả sử job kiểm tra một view tên latest lúc 00:52, thấy r1. Lúc 00:53 ingestion đổi view sang r2 trong khi dbt đang đọc. Nếu các model đọc ở những thời điểm khác nhau, chúng có thể dùng các phiên bản khác nhau.

Cần có một trong những cách phù hợp nền tảng:

- Đọc theo batch_id bất biến trong bảng chứa nhiều batch.
- Đọc snapshot/time-travel được giữ trong thời gian run.
- Tạo các binding/view theo run trỏ cố định tới dữ liệu bất biến.
- Sử dụng transaction/snapshot đọc có phạm vi đủ nếu engine và cách chạy thực sự hỗ trợ.
- Materialize một bộ input riêng đã được xác định và kiểm tra.

Không chỉ kiểm tra “latest ready” rồi đọc “latest” nhiều lần mà không biết nó có thể đổi hay không.

### 6.2. Binding của fixture

Run R42 chọn bộ đầu vào:

```text
business_date = 2026-10-04
invoices = INV_20261004_r1
payments = PAY_20261004_r1
customers = CUS_20261004_r1
input_schema = inputs_r42
candidate_schema = candidate_r42
```

Trong schema inputs_r42, bước chuẩn bị đáng tin cậy tạo các relation chỉ đọc invoices/payments/customers. Mỗi relation trỏ đúng batch đã chọn và không bị thay định nghĩa trong khi R42 chạy.

Đây là một khả năng giả định phải được triển khai bằng cơ chế của nền tảng. dbt source YAML và tên schema không tự tạo tính bất biến.

Runtime dbt có quyền đọc inputs_r42 và ghi candidate_r42, không tự thay binding nguồn hoặc schema phục vụ hiện tại.

### 6.3. Bản ghi run giữ toàn bộ bộ input

Ngoài ID R42, lưu:

- Source generation/snapshot/batch của từng nhánh.
- Ngày nghiệp vụ, revision mã và phiên bản dbt/adapter.
- Kết quả readiness/freshness gắn với đúng lần kiểm tra.
- Selector và target/schema đầu ra.
- Run attempt, lock/fencing token nếu thiết kế sử dụng.
- Trạng thái build/validation/publication/consumer.

Một timestamp “run lúc 00:52” không đủ để tái hiện đầu vào nếu chỉ còn các bảng latest đã thay đổi.

## 7. Một cổng readiness có thể kiểm tra được

### 7.1. Hai giai đoạn: tìm batch rồi xác minh dữ liệu đã ghim

Một trình tự phù hợp:

1. Điều phối nhận ngày nghiệp vụ và bộ nguồn bắt buộc.
2. Đọc control để chọn đúng các batch PUBLISHED tương thích.
3. Ghi bộ lựa chọn vào run plan bất biến.
4. Chuẩn bị binding chỉ đọc theo plan.
5. Đối chiếu dữ liệu đã ghim với control/manifest và các điều kiện chất lượng.
6. Chỉ chuyển run sang READY khi mọi nguồn bắt buộc đạt.

Nếu một control chưa PUBLISHED, chưa cần build model công nợ. Có thể chờ với trạng thái rõ ràng.

Nếu control đã PUBLISHED nhưng dữ liệu không khớp, đó là vi phạm hợp đồng hoặc vấn đề hiển thị dữ liệu. Không tiếp tục vì “producer đã báo xong”.

### 7.2. SQL đối chiếu cho fixture

Giả sử có bảng control `ops.source_batches` với các cột `source_name, dataset_date, batch_id, status, declared_row_count, declared_total_vnd, completed_at`. Khóa source/date/batch được kiểm soát duy nhất.

Mỗi relation inputs_r42 có thêm dataset_date, batch_id và _loaded_at ngoài cột nghiệp vụ đã liệt kê. Các relation này đã được binding cố định theo run plan.

Truy vấn PostgreSQL minh họa:

```sql
with required as (
    select *
    from (
        values
            (
                'invoices',
                date '2026-10-04',
                'INV_20261004_r1',
                3::bigint,
                450000::numeric
            ),
            (
                'payments',
                date '2026-10-04',
                'PAY_20261004_r1',
                4::bigint,
                340000::numeric
            ),
            (
                'customers',
                date '2026-10-04',
                'CUS_20261004_r1',
                2::bigint,
                null::numeric
            )
    ) as x(
        source_name,
        dataset_date,
        batch_id,
        expected_rows,
        expected_total_vnd
    )
),

observed as (
    select
        'invoices' as source_name,
        count(*) as observed_rows,
        coalesce(sum(amount_vnd), 0)::numeric
            as observed_total_vnd,
        count(*) filter (
            where dataset_date is distinct from date '2026-10-04'
               or batch_id is distinct from 'INV_20261004_r1'
        ) as invalid_scope_rows
    from inputs_r42.invoices

    union all

    select
        'payments',
        count(*),
        coalesce(sum(paid_amount_vnd), 0)::numeric,
        count(*) filter (
            where dataset_date is distinct from date '2026-10-04'
               or batch_id is distinct from 'PAY_20261004_r1'
        )
    from inputs_r42.payments

    union all

    select
        'customers',
        count(*),
        null::numeric,
        count(*) filter (
            where dataset_date is distinct from date '2026-10-04'
               or batch_id is distinct from 'CUS_20261004_r1'
        )
    from inputs_r42.customers
)

select
    r.source_name,
    r.dataset_date,
    r.batch_id,
    o.observed_rows,
    o.observed_total_vnd,
    case
        when m.batch_id is null then 'MISSING_CONTROL'
        when m.status is distinct from 'PUBLISHED'
            then 'NOT_PUBLISHED'
        when m.completed_at is null then 'MISSING_COMPLETION_TIME'
        when o.invalid_scope_rows <> 0 then 'WRONG_SCOPE'
        when m.declared_row_count is distinct from r.expected_rows
            then 'MANIFEST_COUNT_MISMATCH'
        when m.declared_total_vnd is distinct from r.expected_total_vnd
            then 'MANIFEST_TOTAL_MISMATCH'
        when o.observed_rows is distinct from r.expected_rows
            then 'DATA_COUNT_MISMATCH'
        when o.observed_total_vnd is distinct from r.expected_total_vnd
            then 'DATA_TOTAL_MISMATCH'
        else 'READY'
    end as readiness_result
from required as r
left join ops.source_batches as m
    on m.source_name = r.source_name
   and m.dataset_date = r.dataset_date
   and m.batch_id = r.batch_id
join observed as o
    on o.source_name = r.source_name
order by r.source_name
```

Kết quả phải có đúng **3 dòng** cho ba yêu cầu, mỗi dòng READY. Một control thiếu vẫn tạo dòng MISSING_CONTROL nhờ bắt đầu từ danh sách required.

Không dùng một inner join chỉ trên những batch đã có rồi kết luận “mọi dòng trả về đều ready”, vì nguồn thiếu có thể biến mất khỏi kết quả.

### 7.3. Các giới hạn của cổng minh họa

Số 3/4/2 và các tổng trong SQL là oracle fixture. Trong hệ thống thật, danh sách required và kỳ vọng phải được xây từ run plan/manifest đã xác thực, không hard-code các số này cho mọi ngày.

SQL chưa thay thế những kiểm tra:

- Khóa không null/duy nhất.
- Amount không null/không âm.
- Payment tham chiếu đúng hóa đơn.
- Customer bao phủ các invoice.
- Schema/version tương thích.
- Fingerprint hoặc các đối soát sâu hơn theo hợp đồng.
- Khả năng đọc ổn định và quyền thực tế.

Count và sum đúng vẫn có thể chứa hai sai lệch bù nhau. Nếu producer công bố sai chính dữ kiện kỳ vọng, consumer cần các đối soát độc lập phù hợp mức rủi ro.

Trường hợp không query được control hoặc input không phải READY. Nó là lỗi kiểm tra cần được phân loại; không chuyển mặc định sang cho phép chạy.

## 8. Source freshness trong dbt là một tín hiệu bổ sung

### 8.1. Ví dụ YAML cho dbt v1.10 trở lên

Cấu hình dưới đây minh họa cú pháp config của các phiên bản dbt v1.10+ tương thích với adapter đang dùng:

```yaml
version: 2

sources:
  - name: billing_inputs
    schema: "{{ env_var('DBT_INPUT_SCHEMA') }}"
    config:
      loaded_at_field: _loaded_at
      freshness:
        warn_after: {count: 60, period: minute}
        error_after: {count: 90, period: minute}
    tables:
      - name: invoices
      - name: payments
      - name: customers
```

DBT_INPUT_SCHEMA được điều phối cấp giá trị inputs_r42 cho run đã ghim. Biến này là địa chỉ cấu hình, không tạo hay khóa các relation.

Freshness config chỉ rõ timestamp tải, không dùng ngày phát sinh hóa đơn làm thời điểm ingestion. Các bản ghi fixture có _loaded_at theo UTC, phù hợp cách xử lý thời gian của adapter.

Ở những phiên bản khác, vị trí loaded_at_field/freshness và khả năng dùng metadata nền tảng có thể khác. Đối chiếu tài liệu phiên bản trước khi sao chép YAML. [Cấu hình sources và freshness](https://docs.getdbt.com/docs/build/sources).

### 8.2. Lệnh theo engine/phiên bản

Với workflow dbt v1 của ví dụ:

```bash
dbt source freshness --select "source:billing_inputs" --target prod
```

Trong dbt v2, tài liệu hướng tới lệnh top-level; nếu mục tiêu chỉ là nguồn, có thể chỉ rõ loại tài nguyên:

```bash
dbt freshness --resource-type source --select "source:billing_inputs" --target prod
```

Dùng cú pháp mà bộ phiên bản thực tế hỗ trợ. Không trộn hai ví dụ thành một yêu cầu phải chạy cả hai. [Tài liệu lệnh source/freshness](https://docs.getdbt.com/reference/commands/source).

Những câu lệnh được trình bày để thực hành trong môi trường đã cấu hình. Bài không khẳng định đã chạy trên warehouse thật.

### 8.3. Đọc artifact đúng invocation và đủ nguồn

Kết quả freshness có thể được ghi trong artifact tương ứng của engine. sources.json mô tả các nguồn được kiểm tra, giá trị max_loaded_at, thời điểm kiểm tra và trạng thái; dbt v2 còn có freshness.json cho phạm vi được hỗ trợ. [Tài liệu sources artifact](https://docs.getdbt.com/reference/artifacts/sources-json).

Điều phối cần kiểm tra:

1. Artifact có thuộc lệnh vừa chạy và run/attempt dự định không?
2. Nó được tạo thành công, parse được và đúng schema/version không?
3. Mọi source bắt buộc có kết quả không?
4. Có error/runtime error hoặc warn cần xử lý theo chính sách không?
5. Source được kiểm tra có đúng binding/batch mà build sẽ đọc không?

Không dùng file còn sót từ run hôm qua khi lệnh hiện tại lỗi. Không coi việc artifact tồn tại là bằng chứng kiểm tra mới đã hoàn tất.

Mỗi run/attempt nên có nơi lưu artifact riêng theo cơ chế runner. Một lệnh sau có thể ghi lại artifact trong target; lưu bằng chứng trước khi chuyển bước nếu cần giữ lịch sử.

### 8.4. Warn không phải một quyết định nghiệp vụ tự động

Chính sách có thể quy định một cảnh báo freshness là chặn đối với một báo cáo quan trọng, hoặc vẫn cho chạy nếu nguồn đúng batch và chậm trong giới hạn được chấp nhận.

Phải định nghĩa rõ:

- Warn nào được cho qua và ai chịu trách nhiệm?
- Error/runtime error có chặn không?
- Deadline tổng thể là bao nhiêu?
- Batch rỗng hoặc backfill xử lý freshness thế nào?
- Những nguồn không cấu hình freshness có được kiểm tra bằng cách khác không?

Không chỉ dùng exit code chung rồi bỏ qua nội dung từng nguồn. Exit code và khả năng nâng warning thành lỗi còn tùy lệnh/cờ/phiên bản; kiểm tra quy ước của môi trường đang chạy.

### 8.5. Freshness filter không giới hạn dữ liệu model

Một freshness filter có thể giới hạn phần dữ liệu dùng cho phép đo. Nó không tự làm model chỉ đọc đúng ngày/batch đó.

Tương tự, nguồn historical batch có timestamp tải cũ có thể bị coi là stale theo lịch hiện tại nhưng vẫn là input đúng cho backfill. Chọn chính sách theo mục tiêu, không tắt mọi kiểm tra chỉ vì một trường hợp lịch sử.

Một timestamp ở tương lai do lệch đồng hồ cũng cần được phát hiện. Không xem “tuổi âm” là một độ mới rất tốt.

## 9. Hai lớp đồ thị: ingestion và dbt

### 9.1. Đồ thị vận hành bên ngoài

Điều phối trước dbt phải mô tả những việc như:

```text
Load invoices → publish invoice batch
Load payments → publish payment batch
Load customers → publish customer snapshot

Cả ba publication phù hợp
→ bind inputs của run
→ readiness gate
→ dbt build
```

`source()` khai báo model phụ thuộc một bảng nguồn. Nó không tự chạy công cụ ingestion hoặc chờ batch hoàn tất; source do hệ thống Extract/Load tạo và dbt tham chiếu để biến đổi. [Hướng dẫn sources](https://docs.getdbt.com/docs/build/sources).

Một ref đầy đủ trong project không thay được những cạnh vận hành phía trước nguồn.

### 9.2. Đồ thị dbt của fixture

| Mã | Model | Cha trực tiếp |
|---|---|---|
| A | stg_invoices | source invoices |
| B | stg_payments | source payments |
| C | stg_customers | source customers |
| D | int_invoice_balances | A và B |
| E | mart_customer_receivables | D và C |
| F | mart_invoice_volume | A |

```mermaid
flowchart LR
    SI["invoices"] --> A["A: stg_invoices"]
    SP["payments"] --> B["B: stg_payments"]
    SC["customers"] --> C["C: stg_customers"]
    A --> D["D: int_invoice_balances"]
    B --> D
    D --> E["E: mart_customer_receivables"]
    C --> E
    A --> F["F: mart_invoice_volume"]
```

E cần cả ba nguồn. F chỉ cần invoices. Nếu payments chậm, có thể xây F theo một sản phẩm/chính sách riêng nhưng không gắn nhãn E đã sẵn sàng.

Fixture có 6 model, 5 cạnh model-to-model. Không tính source/tests vào các con số này.

### 9.3. Chọn phạm vi có chủ đích

Để xây đầy đủ báo cáo công nợ:

```bash
dbt ls --resource-type model --select "+mart_customer_receivables" --output name
```

Tập là A, B, C, D, E. F không cần cho E.

Nếu chỉ lấy nhánh thay đổi từ payments:

```bash
dbt ls --resource-type model --select "source:billing_inputs.payments+" --output name
```

Tập model là B, D, E. A và C không thuộc hậu duệ của payments nhưng vẫn cần làm đầu vào cho D/E. Phải đã có đúng phiên bản hoặc được chọn thêm.

Điều phối nên tính tập nguồn bắt buộc từ mục tiêu/phạm vi thực thi và các relation thực sự sẽ đọc, không chỉ từ source vừa phát event. [Tài liệu source selector](https://docs.getdbt.com/reference/node-selection/methods).

Một selector có thể đúng về DAG nhưng không đủ cho schema candidate mới.

### 9.4. source_status:fresher không thay readiness

Các cơ chế chọn theo kết quả freshness trước đó có thể giúp tránh rebuild nguồn không đổi trong những workflow phù hợp. Nhưng “fresher” không tự có nghĩa:

- Đủ ngày 04/10.
- Đủ 4 thanh toán.
- Cùng snapshot khách.
- Có mọi relation upstream trong vùng mới.
- Đã đạt các kiểm tra chấp nhận.

Dùng chúng như một tín hiệu chọn phạm vi sau khi hiểu artifact, bộ input và hợp đồng dữ liệu, không thay thế cổng hoàn tất nguồn.

Defer cũng không tạo snapshot nguồn bất biến. Nó có thể giải một số ref về relation ngoài target theo điều kiện, làm một run đọc trộn môi trường. Nếu dùng, phải ghi đúng Relation/version được đọc và xác nhận tương thích với bộ input. [Tài liệu defer](https://docs.getdbt.com/reference/node-selection/defer).

## 10. Model tính công nợ đúng grain

### 10.1. Staging giữ đúng bộ input đã ghim

Ba model staging đọc invoices/payments/customers từ source billing_inputs, chọn các cột nghiệp vụ đã định nghĩa. Ví dụ invoices:

```sql
{{ config(materialized='view') }}

select
    invoice_id,
    customer_id,
    amount_vnd
from {{ source('billing_inputs', 'invoices') }}
```

Payments trả payment_id, invoice_id, paid_amount_vnd; customers trả customer_id, customer_name. Các kiểu/khóa phải được kiểm tra ở input và staging theo adapter PostgreSQL.

Không thêm một filter “ngày hiện tại” vào model rồi vô tình loại ngày nghiệp vụ đã truyền trong run plan. Binding đã xác định đúng snapshot.

### 10.2. Tổng hợp thanh toán trước khi join hóa đơn

`int_invoice_balances.sql`:

```sql
{{ config(materialized='table') }}

with payment_totals as (
    select
        p.invoice_id,
        sum(p.paid_amount_vnd) as paid_amount_vnd
    from {{ ref('stg_payments') }} as p
    group by p.invoice_id
)

select
    i.invoice_id,
    i.customer_id,
    i.amount_vnd as invoice_amount_vnd,
    coalesce(p.paid_amount_vnd, 0) as paid_amount_vnd,
    i.amount_vnd - coalesce(p.paid_amount_vnd, 0)
        as outstanding_vnd
from {{ ref('stg_invoices') }} as i
left join payment_totals as p
    on i.invoice_id = p.invoice_id
```

Một hóa đơn không có thanh toán trong một **batch hoàn chỉnh** có thể có paid=0. Không dùng coalesce như lý do chấp nhận một batch payments chưa nạp đủ.

### 10.3. Mart theo khách

`mart_customer_receivables.sql`:

```sql
{{ config(materialized='table') }}

select
    c.customer_id,
    c.customer_name,
    count(*) as invoice_count,
    sum(b.invoice_amount_vnd) as invoice_amount_vnd,
    sum(b.paid_amount_vnd) as paid_amount_vnd,
    sum(b.outstanding_vnd) as outstanding_vnd
from {{ ref('int_invoice_balances') }} as b
join {{ ref('stg_customers') }} as c
    on b.customer_id = c.customer_id
group by
    c.customer_id,
    c.customer_name
```

Inner join ở đây dựa trên điều kiện coverage khách đã được kiểm tra và phải chặn nếu thiếu. Nếu sản phẩm muốn giữ khách chưa có hóa đơn hoặc cho phép unknown customer, cần một hợp đồng và SQL khác; không suy điều đó từ fixture.

Build hoàn chỉnh:

```bash
dbt build --select "+mart_customer_receivables" --target prod
```

Target prod của ví dụ được cấu hình để đầu ra là candidate_r42, với source schema inputs_r42. Tên target không tự bảo đảm vùng ghi; cần xác nhận cấu hình và quyền thực tế trước khi thực thi.

Build thực hiện các tài nguyên được chọn theo DAG và các quy tắc test của cấu hình. Nó không tự gọi pipeline nguồn hoặc công bố nhiều bảng như một transaction chung. [Tài liệu build](https://docs.getdbt.com/reference/commands/build).

## 11. Tổ chức điều phối thành các trạng thái có ý nghĩa

### 11.1. Không gộp chờ nguồn với lỗi biến đổi

Một state machine minh họa:

```mermaid
flowchart TD
    N["NEW: có yêu cầu xử lý kỳ"] --> W["WAITING_INPUT: chờ đủ nguồn"]
    W --> R["READY: bộ input đã ghim và đạt cổng"]
    W --> T["BLOCKED: hết hạn hoặc vi phạm hợp đồng"]
    R --> B["BUILDING: dbt đang chạy"]
    B --> V["VALIDATING: kiểm tra kết quả"]
    B --> F["FAILED: lỗi thực thi cần phân loại"]
    V --> F
    V --> P["PUBLISHED: bộ đầu ra đã công bố"]
    P --> C["CONSUMER_READY: consumer đã cập nhật"]
```

Trong triển khai thật, có thể thêm trạng thái riêng cho publication/refresh đang thực hiện, canceled hoặc retryable failure. Điều quan trọng là không đánh dấu PUBLISHED ngay khi tiến trình dbt bắt đầu hoặc chỉ khi một bảng đã được tạo.

WAITING_INPUT không phải lỗi SQL. FAILED cũng không mặc nhiên có nghĩa đầu ra chưa từng bị ghi.

### 11.2. Pseudocode điều phối, không phải API có sẵn của dbt

```text
on_schedule_or_source_event(product, business_date):

    required = resolve_required_inputs(product, business_date)
    plan = discover_exact_published_batches(required)

    if plan thiếu một nguồn bắt buộc:
        record_waiting_with_reason()
        schedule_next_check_with_deadline()
        return

    run_key = identity(
        product,
        business_date,
        ordered_input_batch_set,
        code_revision,
        relevant_configuration
    )

    if publication_receipt_exists(run_key):
        reconcile_consumer_refresh_if_needed()
        return

    claim_execution_for_run_key()

    try:
        bindings = create_or_verify_immutable_run_bindings(plan)
        readiness = evaluate_all_required_inputs(plan, bindings)

        if not every_required_input_ready(readiness):
            record_blocked_or_waiting(readiness)
            return

        execute_dbt_in_candidate(bindings, run_key)
        verify_current_invocation_results()
        validate_output_against_plan()

        publish_candidate_with_concurrency_control(run_key)
        refresh_consumer_idempotently_if_needed(run_key)
        verify_consumer_reads_accepted_publication()

    finally:
        release_execution_claim_according_to_protocol()
```

Các hàm trên là khái niệm cần được triển khai bằng orchestrator, database/catalog và hệ thống quản lý run của tổ chức. Không thể copy đoạn này rồi coi đã có một pipeline chạy được.

Claim/lock, receipt và publication phải có thao tác nguyên tử thực sự tương ứng. Một dictionary lưu trong bộ nhớ của một worker không đủ để phối hợp nhiều worker hoặc phục hồi sau restart.

### 11.3. Lịch và event có thể cùng đánh thức một bộ đánh giá

Một thiết kế thực tế có thể:

- Dùng lịch tạo run cho ngày nghiệp vụ cần xử lý.
- Dùng event từ ingestion để đánh thức sớm khi nguồn thay đổi.
- Có lần kiểm tra định kỳ để bù event bị mất.
- Dùng cùng run_key để ngăn nhiều trigger tạo nhiều publication cho cùng bộ input.

Event nên chứa source/date/batch/generation, không chỉ một chuỗi “load done”. Đối chiếu lại với run plan trước khi tác động.

Một event cho ngày 03/10 không được dùng để giải phóng run ngày 04/10 chỉ vì nó đến sau. Một event r2 không được âm thầm thay input r1 của run đang chạy.

### 11.4. Xác định ngày nghiệp vụ độc lập với thời gian chạy

Một retry chạy lúc 02:00 vẫn thuộc ngày nghiệp vụ 04/10 nếu đó là yêu cầu gốc. Một backfill tháng trước không được đổi date theo current_date của worker.

Run plan cần chứa timezone/lịch nghiệp vụ phù hợp. Các ngày cuối tuần, ngày không có dữ liệu hoặc thay đổi múi giờ phải được xử lý theo nguồn và sản phẩm, không suy đơn giản “lấy ngày hệ thống trừ 1” cho mọi nơi.

Trong fixture, ngày dữ liệu là 04/10 và timezone sản phẩm là Asia/Ho_Chi_Minh. Các timestamp kiểm tra kỹ thuật dùng UTC để so sánh rõ.

## 12. Chờ, timeout và ngân sách thời gian

### 12.1. Phân biệt các loại timeout

| Loại | Ý nghĩa |
|---|---|
| Thời hạn chờ nguồn | Chờ điều kiện readiness tới lúc nào? |
| Timeout một lần query | Một phép kiểm tra có bị treo không? |
| Timeout build | Tiến trình/db query được chạy tối đa bao lâu? |
| Thời hạn sản phẩm | Khi nào dữ liệu phải được người dùng nhận? |
| Hạn giữ input/candidate | Snapshot/binding còn tồn tại đủ lâu để retry không? |

Hết thời hạn chờ nguồn không được chuyển thành “cứ chạy với những gì đang có” nếu sản phẩm yêu cầu đủ nguồn.

Một query timeout cần được phân loại: không query được không đồng nghĩa batch thiếu. Cả hai đều có thể chặn readiness, nhưng cần đầu mối xử lý khác nhau.

### 12.2. Tính cả thời gian phía sau nguồn

Một kế hoạch giả định cho R42:

| Bước | Khoảng UTC |
|---|---|
| Payments công bố, bắt đầu đánh giá/bind input | 00:52–00:53 |
| Build dbt | 00:53–00:56 |
| Đối chiếu/chấp nhận output | 00:56–00:57 |
| Công bố bộ dữ liệu | 00:57–00:58 |
| Refresh và xác nhận consumer | 00:58–00:59 |

Fixture hoàn tất trước 01:00. Các khoảng là dữ kiện giả định để học cách lập ngân sách, không phải cam kết runtime của dbt.

Nếu nguồn chỉ sẵn sàng lúc 00:59 và các bước sau vẫn mất 7 phút, deadline đã không khả thi theo kế hoạch này. Cần báo chậm, giữ trạng thái phục vụ phù hợp hoặc áp dụng chính sách thay thế đã được định nghĩa; không che bằng việc khởi động job trước 01:00.

Một ngân sách nên có buffer dựa trên dữ liệu vận hành, không chỉ lấy thời gian tốt nhất từng quan sát.

### 12.3. Chờ mà không lãng phí tài nguyên

Khi cần polling, chọn khoảng kiểm tra và backoff phù hợp, có giới hạn, jitter khi nhiều job cùng chờ và một deadline rõ. Không query count toàn bảng mỗi giây chỉ để biết marker đã xuất hiện.

Ưu tiên kiểm tra control/manifest nhỏ, sau đó làm kiểm tra dữ liệu sâu khi có khả năng nguồn đã hoàn tất. Với orchestrator hỗ trợ sensor hoặc cơ chế chờ không giữ worker, đánh giá cách dùng phù hợp thay vì chiếm một slot tính toán trong nhiều giờ.

Phải bảo đảm một job đang chờ vẫn có trạng thái và cảnh báo; việc giải phóng worker không có nghĩa bỏ theo dõi.

### 12.4. Nhánh độc lập có thể chạy sớm nhưng không thay mục tiêu chính

F/mart_invoice_volume chỉ đọc invoices, nên khi invoices ready có thể xây F để phục vụ sản phẩm tổng hóa đơn riêng.

Nhưng E/mart_customer_receivables cần payments và customers. Không dùng việc F đã hoàn tất để báo “kỳ công nợ đã xong”.

Nếu muốn công bố một báo cáo tạm chỉ có hóa đơn, phải có sản phẩm/nhãn/phạm vi khác rõ ràng. Không tự gán missing payments thành 0 trong báo cáo công nợ chính thức.

## 13. Retry, trigger trùng và writer cạnh tranh

### 13.1. Run key khác attempt ID

Một run logic có thể có nhiều attempt. Trong fixture, run_key nhận diện:

```text
Sản phẩm công nợ
+ ngày 2026-10-04
+ INV_r1/PAY_r1/CUS_r1
+ code revision và cấu hình liên quan
```

Attempt 1 hoặc attempt 2 là những lần thực hiện của cùng ý định. Không thêm một random attempt ID vào khóa chống trùng rồi vô tình biến mọi retry thành một lần xử lý mới.

Nếu PAY r2 được phát hành, đó là bộ input khác và có run_key mới. Cần một correction run có chính sách rõ, không sửa plan r1 đã lưu.

### 13.2. Khi nào có thể retry?

| Tình huống | Cách xử lý cần xem xét |
|---|---|
| Chưa có marker nguồn | Chờ/kiểm tra lại tới deadline |
| Control đã PUBLISHED nhưng count sai | Chặn, điều tra hợp đồng/visibility; không retry vô hạn để che |
| Lỗi mạng tạm khi kiểm tra | Retry có giới hạn, giữ trạng thái chưa xác minh |
| Lỗi SQL/schema/quyền rõ | Sửa nguyên nhân trước, không lặp máy móc |
| Mất phản hồi gần commit | Xác minh DB/job/run receipt trước quyết định |
| Test output fail | Không công bố; phân biệt lỗi dữ liệu, mã và phạm vi |
| Publication đã xong, consumer refresh lỗi | Tiếp tục bước consumer phù hợp; không mặc định rebuild mọi thứ |
| Event trùng sau khi đã công bố | Tra receipt và trả trạng thái/reconcile, không tạo bản công bố mới tùy ý |

Retry cần cùng input bất biến và cùng ý định, trừ khi người điều phối tạo run/correction mới có ghi nhận.

### 13.3. Idempotency không tự đến từ lệnh build

Table models trên cùng bộ input/cùng mã có thể dựng lại cùng kết quả logic, nhưng cần xác minh hooks, khóa, quyền và cơ chế công bố.

Incremental models cần kiểm tra thêm replay, unique key, update/delete và checkpoint. Một append chạy lại có thể tạo trùng. Một post-hook gửi thông báo có thể lặp ngay cả khi bảng cuối không đổi.

Không gọi “retry-safe” chỉ vì lần chạy bình thường đã thành công. Phải có trường hợp kiểm tra tương ứng với kiểu ghi và side effects thực tế.

### 13.4. Một writer cho đích và publication có kiểm soát

Fixture dùng candidate riêng cho mỗi run và chỉ một writer cho candidate đó. Nơi trỏ dữ liệu đang phục vụ cần kiểm soát cạnh tranh riêng.

Nếu worker mất lease nhưng vẫn tiếp tục chạy, worker mới có thể cùng tác động. Một fencing token chỉ có giá trị khi thao tác có tác động thực sự kiểm tra/thi hành token; chỉ in token trong log không ngăn writer cũ.

Với nhiều ngày/backfill cùng chạy, khóa theo ngày có thể chưa đủ nếu tất cả đều thay cùng một con trỏ “current”. Phải xác định tài nguyên chia sẻ và chính sách thứ tự công bố, tránh job ngày cũ chạy xong sau làm lùi dữ liệu đang phục vụ.

Không khóa toàn hệ thống vô hạn để giải mọi race. Chọn phạm vi đúng theo tài nguyên và giao thức; ghi rõ thứ tự nếu một run cần nhiều khóa.

### 13.5. Checkpoint ingest, apply và publish không phải một mốc

Ingestion có thể đã xử lý/công bố PAY r1, trong khi dbt R42 vẫn fail hoặc output chưa được công bố.

Cần phân biệt:

- Producer đã công bố phạm vi nguồn nào.
- Model đã áp dụng/được xác nhận tới input nào.
- Người đọc đang dùng publication nào.
- Consumer đã refresh publication nào.

Không lùi checkpoint ingestion chỉ vì dashboard refresh lỗi. Không tiến checkpoint model chỉ vì source mới có mặt.

Các mốc thuộc trách nhiệm khác nhau và cần được nối bằng record/run ID, không gộp thành một timestamp duy nhất.

## 14. Chấp nhận, công bố và cập nhật người tiêu thụ

### 14.1. Cổng output của R42

Trước publication, kiểm tra:

- Staging có 3 invoices, 4 payments, 2 customers đúng batch/date.
- Khóa invoices/payments/customers đúng grain.
- Không có payment thiếu invoice hoặc invoice thiếu customer.
- D có 3 dòng, mỗi invoice một dòng.
- E có 2 khách, invoice_count tổng 3.
- Tổng hóa đơn 450000, paid 340000, outstanding 110000.
- Từng hóa đơn/khách đúng bảng oracle.
- Mã nguồn, input plan và kết quả run đúng bộ phiên bản.
- Không có test/error/skip bắt buộc chưa được giải quyết.

Không chỉ so tổng cuối; hai lỗi có thể bù nhau. Một phép cộng đúng không chứng minh dữ liệu được phân bổ đúng theo khách.

### 14.2. Lưu kết quả build theo đúng invocation

run_results.json lưu trạng thái và thời gian của các node liên quan tới invocation. Cần liên kết nó với manifest, mã, target và run/attempt của điều phối. [Tài liệu run results](https://docs.getdbt.com/reference/artifacts/run-results-json).

Phải kiểm tra cả tài nguyên bắt buộc bị thiếu, lỗi, skip hoặc chưa chạy theo selection. Không coi một file có vài node success là toàn bộ sản phẩm đã hoàn tất.

Data test fail sau khi model ghi không tự rollback mọi tài nguyên đã commit. Vì vậy candidate nên được tách khỏi dữ liệu đang phục vụ nếu yêu cầu không cho người đọc thấy kết quả chưa chấp nhận.

### 14.3. Publication không chỉ là một cờ trong bảng log

Giả sử P41 đang phục vụ ngày cũ. R42 xây candidate_r42 và sau chấp nhận sẽ công bố P42 cho ngày 04/10.

Cơ chế công bố phải bảo đảm người đọc chọn đúng bộ đã chấp nhận, chẳng hạn qua một manifest/con trỏ nguyên tử phù hợp nền tảng hoặc một cơ chế schema/view/snapshot được thiết kế và kiểm tra. Không giả định đổi nhiều view độc lập tự trở thành một giao dịch chung.

Nếu reader thực hiện nhiều query, nó cần cách giữ cùng publication theo yêu cầu sản phẩm. Nếu mỗi query tự đọc current mới nhất, một lần chuyển publication giữa các query có thể tạo kết quả trộn.

Một cờ PUBLISHED nhưng consumer vẫn đọc relation candidate dở hoặc bảng cũ không đạt mục tiêu.

### 14.4. Nếu payments trễ qua deadline

Giả sử PAY r1 chỉ được công bố lúc 01:05:

- Không có đủ đầu vào để hoàn thành báo cáo đúng 01:00.
- Giữ P41 theo chính sách phục vụ đã định, với ngày dữ liệu/trạng thái chậm hiển thị rõ.
- Ghi nhận deadline breach và nguồn payments là điều kiện đang chặn.
- Tiếp tục xử lý khi nguồn đạt điều kiện, nếu chính sách cho phép.
- Không đổi ngày dữ liệu của P41 thành 04/10 hoặc ghi missing payments=0 để giả hoàn tất.
- Sau khi P42 được chấp nhận và consumer cập nhật, ghi thời điểm phục hồi thực tế.

Cảnh báo phải mang thông tin hành động: sản phẩm/ngày, nguồn/batch thiếu, deadline, thời điểm quan sát và đầu mối. Không cần gửi dữ liệu cá nhân hoặc toàn bộ dòng giao dịch trong thông báo.

### 14.5. Correction r2 sau publication

Giả sử PAY r2 bổ sung một thanh toán 10000 cho I3. Đây là bộ thay thế đầy đủ có 5 dòng, tổng 350000, được producer công bố theo hợp đồng.

Một run mới có thể chọn INV r1, PAY r2 và CUS r1 **nếu hợp đồng sản phẩm xác nhận bộ đó tương thích**. Không có yêu cầu mọi nguồn phải cùng hậu tố r2; cần đúng bộ nội dung/cutoff.

Kết quả correction:

```text
Invoice:    450000
Paid:       350000
Outstanding:100000
```

C1 giữ outstanding 10000; C2 giảm từ 100000 xuống 90000. Ghi nhận publication mới và làm mới consumer theo quy trình.

Không âm thầm sửa PAY r1, vì retry R42 sau đó không còn đọc cùng dữ liệu. Không cộng thêm toàn bộ PAY r2 như một delta nếu r2 là ảnh thay thế đầy đủ; phải giữ đúng grain và strategy.

## 15. Bộ kiểm tra vận hành trước khi tin pipeline

| Trường hợp | Kỳ vọng |
|---|---|
| Đủ ba marker đúng batch | Được xét tiếp tới kiểm tra data/quality |
| Payments có timestamp mới nhưng chưa hoàn tất | WAITING/BLOCKED, không build công nợ |
| Marker của ngày trước đến muộn | Không giải phóng ngày hiện tại |
| Marker PUBLISHED nhưng count sai | Chặn và báo vi phạm hợp đồng |
| Thiếu control record | Có kết quả MISSING, không biến mất khỏi tập required |
| Batch rỗng hợp lệ | Xử lý theo manifest count 0, không coi là missing |
| Event gửi lặp | Một run logic/receipt, không publication tùy ý nhiều lần |
| Event bị mất | Lịch/đối soát định kỳ vẫn tìm được batch khi đến hạn |
| Source latest đổi trong lúc run | Binding đã ghim không đổi theo |
| Lệnh freshness lỗi nhưng artifact cũ còn | Không sử dụng artifact cũ như pass mới |
| DB mất phản hồi gần commit | Xác minh kết quả, không suy lỗi mạng bằng chưa ghi |
| Test sau build fail | Không công bố candidate |
| Refresh BI lỗi sau publication | Giữ publication, retry/reconcile consumer phù hợp |
| Worker cũ còn chạy sau mất lease | Cơ chế cạnh tranh ngăn tác động không còn quyền |
| Backfill ngày cũ hoàn tất muộn | Không làm lùi con trỏ current ngoài chính sách |
| Correction batch mới | Run/input/publication mới, không sửa lịch sử r1 ngầm |

Các kiểm tra nên thực hiện ở môi trường thử với dữ liệu tổng hợp và những điểm lỗi được kiểm soát. Không cần phá dữ liệu production để chứng minh một tình huống.

## 16. Bài tập

Các bài dùng fixture ngày 04/10/2026, tiền theo đồng Việt Nam.

### Bài 1 — Freshness và completeness

Lúc 00:49, payments có P1/P2/P3, max _loaded_at là 00:48. Ngưỡng freshness cho phép 60 phút.

1. Tuổi dữ liệu theo phép đo là bao nhiêu?
2. Batch đã đủ điều kiện công nợ chưa?
3. Nếu tính với ba thanh toán này, paid và outstanding là bao nhiêu?
4. Chênh lệch so kết quả đúng là bao nhiêu?
5. Bằng chứng nào còn thiếu dù freshness có thể pass?

### Bài 2 — Thiết kế control và cổng readiness

1. Vì sao cần source/date/batch thay vì chỉ source name?
2. Nếu một control record thiếu, tại sao phải xuất hiện một kết quả MISSING?
3. Nếu query chỉ inner join các batch PUBLISHED có sẵn, điều gì có thể bị bỏ sót?
4. Count/sum đúng có tự chứng minh mọi dòng đúng không?
5. Một ngày payments thật sự rỗng cần được phân biệt với ingestion chưa chạy bằng cách nào?

### Bài 3 — Ghim input

Một job kiểm tra latest payments là r1, rồi trong lúc build ingestion chuyển latest sang r2.

1. Run có nguy cơ đọc những bộ dữ liệu nào?
2. Nêu hai cách ghim đầu vào phù hợp.
3. Tên schema inputs_r42 có tự tạo bảo đảm bất biến không?
4. Retry R42 nên đọc r1 hay tự đổi sang r2?
5. Khi nào nên tạo run mới?

### Bài 4 — Phạm vi DAG

Theo A–F:

1. Model upstream của E là những node nào, gồm E?
2. Model downstream của source payments là gì?
3. Vì sao A/C vẫn cần khi chỉ chọn nhánh payments?
4. Payments chậm có thể xây F không, với điều kiện nào?
5. F hoàn tất có cho phép báo công nợ E đã xong không?

### Bài 5 — Tính output và tránh nhân dòng

1. Tính paid/outstanding của I1/I2/I3.
2. Tính output theo C1/C2.
3. Vì sao phải aggregate payments theo invoice trước join?
4. Nếu join I1 trực tiếp với P1/P2 rồi sum invoice amount, hóa đơn I1 bị tính thành bao nhiêu?
5. Coalesce payment null thành 0 có làm một batch chưa đầy đủ trở nên hợp lệ không?

### Bài 6 — Deadline và trạng thái

1. Theo timeline 00:52→00:59 của bài, run có kịp 01:00 không?
2. Nếu nguồn chỉ ready lúc 00:59 và các bước sau mất 7 phút, lúc nào sản phẩm mới có thể hoàn tất theo ước tính?
3. Chỉ bắt đầu build trước 01:00 có đủ để báo đạt deadline không?
4. Nếu nguồn đến lúc 01:05, nên làm gì với P41 đang phục vụ?
5. Thông báo chậm cần những thông tin hành động nào?

### Bài 7 — Retry và correction

1. Event PAY r1 bị gửi hai lần có cần hai run logic khác nhau không?
2. Nếu publication đã xong nhưng refresh lỗi, có mặc định rebuild mọi model không?
3. Mất phản hồi gần commit có chứng minh database chưa ghi không?
4. PAY r2 là ảnh thay thế đầy đủ 5 dòng/tổng 350000; có được append toàn bộ nó như delta vào thanh toán r1 không?
5. Tính outstanding mới của C1/C2 và tổng.
6. Vì sao r2 cần input/run/publication mới?

### Bài 8 — Viết điều kiện cho phép chạy

Thiết kế một run plan/cổng điều phối ngắn gồm:

- Ngày nghiệp vụ và deadline có timezone.
- Các nguồn bắt buộc và batch/snapshot.
- Bằng chứng completeness, freshness và chất lượng.
- Cách ghim input.
- Phạm vi dbt và candidate.
- Chính sách chờ/retry/lock.
- Điều kiện output/publication/consumer.
- Bằng chứng cần lưu và cách xử lý deadline breach.

Không cần tạo job thật hoặc gửi cảnh báo để trả lời.

## 17. Hướng dẫn tự đối chiếu

### Đáp án bài 1

Tuổi dữ liệu là 1 phút. Freshness theo ngưỡng có thể không cảnh báo, nhưng batch còn thiếu P4 và chưa được công bố hoàn chỉnh.

Ba payment hiện có tổng `60000 + 30000 + 200000 = 290000`. Công nợ sớm là 160000, cao hơn kết quả đúng 110000 một khoản 50000.

Cần marker/cutoff hoàn tất đúng batch, đối chiếu đủ 4 dòng/tổng 340000, kiểm tra chất lượng và khả năng đọc ổn định. Timestamp mới chỉ trả lời một câu hỏi về tuổi dữ liệu.

### Đáp án bài 2

Source/date/batch phân biệt kỳ và revision. Một marker của ngày trước hoặc một batch khác không được giải phóng công việc hiện tại.

Cổng phải bắt đầu từ danh sách nguồn required, để nguồn thiếu vẫn có kết quả. Inner join chỉ trên những gì đã tới có thể trả một tập đều PUBLISHED nhưng thiếu chính payments.

Count/sum có thể đúng do sai lệch bù nhau; cần khóa, quan hệ và đối soát phù hợp. Batch 0 dòng phải có manifest/control hoàn tất với phạm vi và count 0 được xác nhận, không chỉ một bảng đang rỗng.

### Đáp án bài 3

Run có thể đọc r1 ở model này và r2 ở model khác, hoặc kiểm tra r1 rồi dùng r2 mà không có bằng chứng tương ứng.

Có thể lọc theo batch_id bất biến, dùng snapshot/time-travel được ghim, hoặc binding theo run trỏ cố định. Mỗi cách phải được nền tảng thực thi thật.

Tên schema không đủ; định nghĩa relation và dữ liệu phải được giữ ổn định. Retry cùng run R42 dùng bộ r1 đã chọn. Nếu cần xử lý r2, tạo correction run với plan/kiểm tra/publication tương ứng.

### Đáp án bài 4

Upstream của E gồm A, B, C, D, E. Nhánh payments có B, D, E.

A là input khác của D; C là input khác của E, nên vẫn cần relation đúng phiên bản. Một selector downstream không tự tạo mọi cha bổ sung.

F có thể được xây khi invoices đã ready, nếu nó phục vụ một mục tiêu độc lập và các điều kiện của sản phẩm đó đạt. F xong không chứng minh công nợ E xong vì E còn cần payments/customers.

### Đáp án bài 5

| Hóa đơn | Paid | Outstanding |
|---|---:|---:|
| I1 | 90000 | 10000 |
| I2 | 200000 | 0 |
| I3 | 50000 | 100000 |

C1 có 2 hóa đơn, invoice 300000, paid 290000, outstanding 10000. C2 có 1 hóa đơn, invoice 150000, paid 50000, outstanding 100000.

Aggregate payments trước join đưa nó về grain một dòng/invoice. Nếu I1 join hai payment rồi sum amount invoice, 100000 bị cộng hai lần thành 200000.

Coalesce chỉ có ý nghĩa với dữ liệu hoàn chỉnh theo hợp đồng. Nó không phân biệt “không có thanh toán” với “chưa nạp thanh toán” nếu readiness chưa được xác minh.

### Đáp án bài 6

R42 theo timeline hoàn tất lúc 00:59, trước 01:00.

Nếu ready lúc 00:59 và phía sau cần 7 phút, ước tính hoàn tất 01:06. Bắt đầu trước deadline không đủ; mục tiêu là người dùng nhận sản phẩm sẵn sàng theo định nghĩa.

Nếu nguồn đến 01:05, giữ P41 theo chính sách với ngày dữ liệu/trạng thái chậm rõ ràng; không giả P41 là ngày 04/10. Ghi breach, tiếp tục xử lý có kiểm soát và xác nhận phục hồi khi publication/consumer đạt.

Thông tin cần gồm sản phẩm/kỳ, nguồn và batch đang chặn, thời điểm kiểm tra, deadline, trạng thái hiện tại và đầu mối/bước xử lý.

### Đáp án bài 7

Event trùng không cần một ý định xử lý mới nếu bộ input/mã/cấu hình không đổi. Dùng run_key/receipt và cơ chế claim để chống chạy/công bố trùng.

Refresh lỗi sau publication cần retry/reconcile consumer theo thiết kế; không mặc định chạy lại mọi model. Mất phản hồi không chứng minh chưa commit, cần kiểm tra kết quả/receipt/trạng thái liên quan.

PAY r2 là ảnh đầy đủ thay thế nên append cả tập vào r1 có thể đếm trùng các payment đã có. Phải áp dụng như bộ input correction theo grain và strategy đúng.

Sau correction: C1 outstanding 10000, C2 outstanding 90000, tổng 100000. Invoice vẫn 450000, paid 350000.

Run mới giữ lịch sử input r1 có thể tái hiện và chỉ rõ kết quả nào thuộc r2. Không sửa ngầm dữ liệu/binding của R42.

### Đáp án bài 8

Một mô tả đủ rõ:

```text
Mục tiêu:
  Công nợ ngày 2026-10-04.
  Sản phẩm sẵn sàng trước 2026-10-05 08:00 Asia/Ho_Chi_Minh.

Inputs:
  INV_20261004_r1 / PAY_20261004_r1 / CUS_20261004_r1.
  Control PUBLISHED, đúng ngày/generation và phạm vi.
  Counts/totals/khóa/quan hệ/schema đạt theo hợp đồng.

Binding:
  Input relations theo run, bất biến.
  Runtime chỉ đọc, giữ đủ lâu cho retry.

Thực thi:
  Upstream của mart_customer_receivables.
  Candidate riêng; đúng mã/adapter/target và quyền.
  Một writer cho candidate, publication có kiểm soát cạnh tranh.

Chờ/retry:
  Chờ nguồn thiếu tới deadline đã tính ngân sách phía sau.
  Retry lỗi tạm có giới hạn, không retry lỗi hợp đồng mù quáng.
  Event trùng dùng cùng run_key; input mới tạo run mới.

Chấp nhận:
  3 invoice, 2 khách; 450000/340000/110000.
  So từng khóa, tests bắt buộc đã thực thi.
  Công bố bộ đầu ra rồi xác nhận consumer đọc đúng bộ đó.

Bằng chứng:
  Input plan, readiness/freshness invocation, run results,
  validation, receipt publication và trạng thái consumer.

Nếu trễ:
  Giữ bộ đã chấp nhận theo chính sách với ngày dữ liệu rõ.
  Báo nguồn đang chặn, ghi deadline breach và thời điểm phục hồi.
```

Mức chi tiết của triển khai có thể khác, nhưng mỗi điều kiện cho phép chạy phải có cách xác minh và đầu mối chịu trách nhiệm.

## 18. Câu hỏi tự kiểm tra trước khi bật lịch production

- Ngày nghiệp vụ của run được xác định ở đâu?
- Những nguồn nào bắt buộc cho đúng mục tiêu?
- Nguồn mới nhất có thực sự hoàn tất đúng kỳ không?
- Marker/cutoff dựa trên hợp đồng nào và được ghi sau dữ liệu như thế nào?
- Batch rỗng, ngày không có dữ liệu và nguồn lịch sử được xử lý ra sao?
- Đầu vào có bị đổi giữa gate, build và retry không?
- Selector có đủ các cha mà model/test thực sự đọc không?
- Hệ thống phân biệt chờ nguồn, lỗi kiểm tra, lỗi build và lỗi refresh không?
- Event trùng hoặc worker mất lease có tạo nhiều writer/publication không?
- Deadline đã tính cả validation, công bố và cập nhật consumer chưa?
- Khi job fail, ai biết dữ liệu nào đã ghi và bộ nào đang phục vụ?
- Có đủ bằng chứng để tái hiện một run và tạo correction mà không sửa lịch sử ngầm không?

Điều phối theo readiness biến “đến giờ thì chạy” thành một quyết định dựa trên bộ đầu vào cụ thể và điều kiện của sản phẩm. dbt xử lý đồ thị biến đổi; hợp đồng nguồn, cách ghim input và giao thức vận hành giúp đồ thị đó đọc đúng dữ liệu rồi đưa kết quả đã được chấp nhận tới người dùng.
