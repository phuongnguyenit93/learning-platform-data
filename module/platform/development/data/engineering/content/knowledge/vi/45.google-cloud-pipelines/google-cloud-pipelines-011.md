# So sánh chi phí quét, dữ liệu di chuyển và cách chạy lại cùng kỳ trên ba phương án đám mây

## 1. Cùng kết quả nghiệp vụ, khác cách lưu và tính phí

Trong thiết kế pipeline Data Engineering, tên dịch vụ chưa đủ để quyết định chi phí hoặc độ an toàn khi chạy lại. Cần tách bốn câu hỏi:

1. Tệp gốc và dữ liệu đã chuẩn hóa nằm ở đâu?
2. Thành phần nào đọc dữ liệu để trả lời truy vấn?
3. Trạng thái nào chứng minh một lô đã được công bố?
4. Khi mất phản hồi, làm sao biết công bố đã thành công mà không cộng tiền lần nữa?

Bài này đặt ba phương án cạnh nhau: Cloud Storage và BigQuery; S3, Glue Data Catalog và Athena; Azure Data Factory, ADLS Gen2 và Synapse. Các phương án phải giữ cùng một hợp đồng đối soát, nhưng không bị ép thành ba kiến trúc giống hệt nhau.

Sau bài học, người học có thể:

- Phân biệt byte quét, byte truyền giữa vùng, dung lượng lưu và thời gian tài nguyên chạy.
- Vẽ được nơi giữ tệp, metadata, mốc đọc và trạng thái công bố trên từng nền tảng.
- Thiết kế chạy lại có tính lũy đẳng: cùng đầu vào được xử lý lại nhưng kết quả công bố không đổi.
- Giải thích vì sao giảm byte quét không đủ để kết luận giảm bao nhiêu phần trăm hóa đơn.

Đây là bài thiết kế và tính giả lập. Không cần tài khoản thanh toán, không cần tạo bucket, warehouse, Spark cluster hay tài nguyên trả phí.

## 2. Hợp đồng dữ liệu chung cho ba phương án

### 2.1. Dữ kiện bài tập

Tình huống thực hành có mã **so-sanh-ba-pipeline**. Một kỳ thanh toán nhận hai lô:

| Lô | Số lượt | Thu | Hoàn | Phí |
|---|---:|---:|---:|---:|
| A | 80 | 8.000 | 200 | 80 |
| B | 30 | 600 | 0 | 30 |

Lô B được gửi lại một lần. Khóa nhận biết một lượt gồm **mã đơn và số lần thử**. Bản gửi lại của B chứa các lượt cũ, không phải 30 lượt thanh toán mới.

Đơn vị tiền là **đơn vị giả lập**, không tự quy đổi thành VND hoặc USD. Dấu chấm trong bảng là dấu phân tách hàng nghìn. Công thức đối soát:

~~~text
thực_nhận = tổng_thu - tổng_hoàn - tổng_phí
số_lượt   = số khóa lượt hợp lệ, duy nhất trong kỳ
~~~

Đề chỉ cung cấp tổng hợp, chưa cung cấp từng bản ghi. Không suy ra mọi lượt trong A có cùng giá trị và không tự tạo mã đơn để chứng minh kết quả đã chạy thật.

### 2.2. Phân biệt bốn loại định danh

| Định danh | Ví dụ giả lập | Vai trò |
|---|---|---|
| Kỳ nghiệp vụ | `period=K` | Chọn phạm vi đối soát và phân vùng |
| Khóa lô | `(source, period, batch_id)`, với `batch_id=A/B` | Nhận ra cùng một lô khi gửi lại |
| Khóa lượt | `(order_id, attempt_no)` | Loại bản ghi lặp trong dữ liệu kỳ |
| Mã thực thi | `run_id` hoặc mã job của dịch vụ | Theo dõi một lần chạy kỹ thuật |

Giả định trong bài: hai lô A và B không trùng khóa lượt; khóa lượt duy nhất trong phạm vi nguồn và kỳ. Nếu hệ thống thực có nhiều nguồn hoặc người bán, phải bổ sung phạm vi khóa tương ứng.

Một lần chạy lại có thể có `run_id` mới nhưng phải giữ nguyên khóa lô. Không dùng thời điểm nhận tệp hoặc tên tệp có hậu tố “retry” làm khóa lô mới. Manifest của lô nên chứa đường dẫn tệp bất biến, phiên bản đối tượng, checksum nội dung, phiên bản schema và các tổng kiểm tra. Checksum dùng để kiểm tra nội dung, không thay thế hoàn toàn khóa nghiệp vụ.

Nếu cùng khóa lô nhưng checksum khác, đưa vào vùng cách ly để điều tra. Nếu cùng khóa lượt nhưng các số tiền khác nhau, không tùy tiện giữ dòng đến sau. Đó là xung đột dữ liệu cần quy tắc sửa sai rõ ràng, không phải bản sao có thể bỏ qua.

### 2.3. Chọn đơn vị công bố: một phiên bản kết quả của kỳ

Để so sánh dễ kiểm chứng, mỗi phương án tạo một **release**, tức phiên bản kết quả bất biến của kỳ:

~~~text
rA  = H(K, tập_lô={A},   transform_version=v1)
rAB = H(K, tập_lô={A,B}, transform_version=v1)
~~~

`H` biểu diễn hàm tạo định danh ổn định trên danh sách lô đã sắp xếp, kèm định danh nội dung đầu vào. Không dùng thứ tự tệp được liệt kê làm thứ tự ngẫu nhiên cho hàm này.

- Sau A, release chứa dữ liệu hợp lệ của A.
- Sau B, release chứa hợp nhất A và B, không chỉ riêng B.
- Khi B phát lại, tập lô vẫn là `{A,B}`; không sinh ra tập `{A,B,B}`.

Bài chọn dựng lại snapshot của một kỳ để dễ giải thích ranh giới công bố. Pipeline lớn có thể dùng cập nhật tăng dần hoặc định dạng bảng có giao dịch, nhưng vẫn phải chứng minh cùng bất biến nghiệp vụ. Dựng snapshot cũng có chi phí đọc, ghi và lưu nhiều phiên bản; không được bỏ những chi phí đó khỏi phép so sánh.

## 3. Google Cloud: tệp gốc trên Cloud Storage, đích nạp là bảng BigQuery

### 3.1. Sơ đồ thiết kế

~~~mermaid
flowchart LR
    S["Cloud Storage: raw/period=K/batch=A hoặc B/"]
    L["Load job có job_id được ghi nhận"]
    T["BigQuery staging: riêng theo lô"]
    V["Biến đổi, loại trùng, kiểm tra"]
    R["BigQuery curated: period và release_id"]
    C["BigQuery control: batch_ledger và published_period"]
    Q["View báo cáo: chỉ release đã công bố"]
    S --> L --> T --> V --> R
    V --> C
    R --> Q
    C --> Q
~~~

Cloud Storage giữ tệp gốc; load job đưa dữ liệu vào bảng native BigQuery. Đây không phải external table: dữ liệu đã nạp có bản lưu trong BigQuery. BigQuery cũng hỗ trợ external table đọc tệp Cloud Storage mà không nạp vào storage của BigQuery, nhưng đó là một lựa chọn khác cần ghi rõ trên sơ đồ, không được tính như bảng native. Xem [nạp CSV từ Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv) và [external table trên Cloud Storage](https://docs.cloud.google.com/bigquery/docs/external-data-cloud-storage).

Các tên sau là tên logic minh họa, không phải tài nguyên đã tạo:

- Tệp gốc: `gs://payment-raw-example/raw/period=K/batch=B/part-000.parquet`.
- Staging: bảng riêng cho khóa lô hoặc có cột khóa lô để lọc chính xác.
- Curated: bảng có cột kỳ, `release_id`, khóa lượt và các giá trị đối soát.
- Trạng thái bền vững: `control.batch_ledger` và `control.published_period`.
- Điểm truy vấn: view nối curated với `published_period` theo cả kỳ và release.

### 3.2. Ranh giới nạp và công bố

Load thành công chỉ chứng minh staging đã sẵn sàng, chưa chứng minh báo cáo được phép nhìn thấy lô. Một trình tự thiết kế:

1. Ghi nhận khóa lô và manifest; kiểm tra lại trạng thái nếu đã tồn tại.
2. Nạp staging theo định danh công việc đã ghi nhận. Khi mất phản hồi của load job, tra job đó trước khi gửi lại một yêu cầu nạp khác.
3. Tạo release ứng viên từ tập lô được chấp nhận; kiểm tra khóa, số lượt và tổng tiền.
4. Ghi đầy đủ dữ liệu ứng viên nhưng chưa chuyển con trỏ công bố.
5. Trong một giao dịch DML, cập nhật con trỏ kỳ sang release mới và trạng thái các lô liên quan. Chỉ sau commit, view báo cáo mới chọn release mới.

BigQuery hỗ trợ giao dịch nhiều câu lệnh để commit hoặc rollback thay đổi DML trên nhiều bảng. Trong thiết kế này, các bảng và view được tạo trước; không coi thao tác nạp từ object storage là một phần của giao dịch DML. Xem [giao dịch nhiều câu lệnh](https://docs.cloud.google.com/bigquery/docs/transactions).

Mỗi kỳ chỉ có một publisher tại một thời điểm. Không dựa riêng vào khai báo khóa để ngăn hai lần công bố cạnh tranh. Nếu publisher bị mất quyền sở hữu, nó không được tiếp tục cập nhật con trỏ.

Nếu mất phản hồi sau commit, đọc `published_period[K]` và ledger để xác minh `rAB` đã được công bố. Không chạy một phép cộng B lên tổng hiện tại chỉ vì orchestration báo timeout. Khi không chắc trạng thái load, ghi lại và tra `job_id`; tài liệu Google khuyến nghị cấp định danh job khi gửi yêu cầu nạp qua API. Xem [hướng dẫn nạp Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv).

## 4. AWS: S3 giữ dữ liệu, Glue giữ metadata, Athena thực thi truy vấn

### 4.1. Sơ đồ thiết kế

~~~mermaid
flowchart LR
    S["S3 raw/period=K/batch=A hoặc B/"]
    E["Tác vụ biến đổi: tạo snapshot và kiểm tra"]
    R["S3 curated/period=K/release_id=rAB/"]
    G["Glue Data Catalog: schema, location, partition"]
    D["DynamoDB control: ledger và published K"]
    A["Ứng dụng lấy release đã công bố một lần"]
    Q["Athena: truy vấn đúng period và release"]
    O["S3 query-results: kết quả truy vấn"]
    S --> E --> R
    R --> G
    E --> D
    D --> A --> Q
    G --> Q
    R --> Q --> O
~~~

Athena dùng Glue Data Catalog để lưu metadata như tên bảng, cột và thông tin schema cho dữ liệu trong S3. Data Catalog không phải nơi giữ toàn bộ bản ghi thanh toán. Xem [Athena và Glue Data Catalog](https://docs.aws.amazon.com/athena/latest/ug/data-sources-glue.html).

Ví dụ vị trí:

~~~text
s3://payment-example/raw/period=K/batch=B/part-000.parquet
s3://payment-example/curated/period=K/release_id=rAB/part-000.parquet
s3://payment-example/query-results/
~~~

Đăng ký bảng curated với schema và partition `period`, `release_id`. Tác vụ biến đổi có thể dùng Spark/Glue; trong bài thiết kế chỉ cần mô tả logic, không cần chạy dịch vụ. Không để crawler vô tình gộp thư mục raw, staging và curated thành cùng một bảng.

### 4.2. Công bố bằng một bản ghi điều khiển có điều kiện

Bài chọn DynamoDB làm kho trạng thái do ứng dụng quản lý, với các yêu cầu thiết kế:

- Ledger ghi khóa lô, checksum, trạng thái, release và tổng kiểm tra.
- `published[K]` ghi release đã công bố và phiên bản trạng thái.
- Một thao tác ghi có điều kiện/giao dịch trên kho control phải bảo đảm cập nhật ledger và con trỏ nhất quán, đồng thời từ chối publisher dùng phiên bản cũ.
- Artifact trên S3 và metadata cần thiết trong Glue phải hoàn chỉnh, đọc kiểm tra được trước khi chuyển con trỏ.

Đây là giao thức công bố do pipeline thiết kế, không phải tính năng tự chống lặp của S3 hoặc Glue. Ứng dụng đọc release đã công bố một lần, rồi gửi truy vấn Athena có bộ lọc cả kỳ lẫn release:

~~~sql
-- Minh họa Athena SQL; K và rAB là giá trị giả lập.
SELECT
    COUNT(*) AS attempt_count,
    SUM(gross_amount) AS gross_amount,
    SUM(refund_amount) AS refund_amount,
    SUM(fee_amount) AS fee_amount,
    SUM(gross_amount - refund_amount - fee_amount) AS net_amount
FROM payments_curated
WHERE period = 'K'
  AND release_id = 'rAB';
~~~

Athena không tự tra DynamoDB chỉ vì bảng control được vẽ cạnh Data Catalog. Nếu người học dùng SQL trực tiếp, phải nhận release từ manifest công bố rồi đưa vào truy vấn. Không truy vấn wildcard mọi release và cộng cả `rA` lẫn `rAB`.

Athena có `ClientRequestToken` để một yêu cầu `StartQueryExecution` được gửi lại trả về cùng `QueryExecutionId` theo hợp đồng API. Cơ chế đó bảo vệ việc gửi lại yêu cầu kỹ thuật, không tự loại các lượt thanh toán trùng trong S3. Xem [StartQueryExecution](https://docs.aws.amazon.com/athena/latest/APIReference/API_StartQueryExecution.html).

Thư mục kết quả truy vấn phải tách khỏi thư mục dữ liệu nguồn. Athena có thể lưu kết quả trong S3 theo vị trí cấu hình; kết quả này cũng cần phân quyền và chính sách lưu giữ. Xem [vị trí kết quả Athena](https://docs.aws.amazon.com/athena/latest/ug/query-results-specify-location-console.html).

## 5. Azure: Data Factory điều phối, ADLS giữ tệp, Synapse serverless truy vấn

### 5.1. Sơ đồ thiết kế

~~~mermaid
flowchart LR
    S["ADLS Gen2 raw: tệp A và B bất biến"]
    C["Azure SQL control: manifest, ledger, mốc đọc"]
    F["Data Factory: Lookup, Copy, kiểm tra và gọi biến đổi"]
    R["ADLS Gen2 curated: snapshot theo release"]
    V["Synapse serverless: view riêng cho release"]
    P["Azure SQL control: published_view và committed_seq"]
    U["Ứng dụng lấy published_view rồi truy vấn Synapse"]
    S --> F
    C --> F
    F --> R --> V
    V --> P --> U
    U --> V
~~~

Ở phương án được chọn, Data Factory điều phối lần nạp từ vùng raw sang vùng curated trên ADLS; tác vụ Spark được gọi khi cần hợp nhất và loại trùng. Synapse **serverless SQL pool** là đích truy vấn qua view đọc Parquet, không phải một bảng native được Copy activity nạp trực tiếp vào. Không trộn phương án này với dedicated SQL pool rồi dùng chung mô hình giá.

Ví dụ vị trí giả lập:

~~~text
abfss://payments@storageexample.dfs.core.windows.net/raw/period=K/batch=B/
abfss://payments@storageexample.dfs.core.windows.net/curated/period=K/release_id=rAB/
Azure SQL: control.batch_manifest, control.batch_ledger, control.watermark
Synapse serverless: report_K_rAB
~~~

Synapse serverless hỗ trợ view bao truy vấn `OPENROWSET` trên storage; view có thể dùng data source và đường dẫn tương đối. Xem [view trên dữ liệu ngoài của Synapse](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/create-use-views).

### 5.2. Mốc đọc không phải trạng thái “Copy đã chạy”

Trong bài giả lập, manifest nguồn có số thứ tự ổn định:

~~~text
source_seq=1 -> lô A
source_seq=2 -> lô B
~~~

Đây là **giả định bổ sung của thiết kế**, không phải cột đã có sẵn trong tệp đề bài. B phát lại vẫn có cùng khóa lô và cùng `source_seq=2`. Nếu nguồn thực không cấp chuỗi thứ tự đáng tin cậy, dùng danh sách object-version đã chấp nhận và đối chiếu manifest; không tự lấy thời gian sửa tệp làm bảo đảm chống bỏ sót.

Mốc đọc được lưu trong bảng control Azure SQL, không chỉ trong biến của một lần chạy ADF. Mẫu incremental-copy chính thức của Microsoft dùng control table bên ngoài để giữ high-watermark; việc áp dụng manifest tuần tự cho tệp trong bài là lựa chọn thiết kế của chúng ta. Xem [mẫu control table cho delta copy](https://learn.microsoft.com/en-us/azure/data-factory/solution-template-delta-copy-with-control-table).

Trình tự công bố:

1. Lookup đọc mốc đã commit và ledger, chọn lô chưa công bố.
2. Copy đưa tệp cần thiết vào vùng làm việc riêng; tác vụ biến đổi dựng snapshot kỳ từ các lô hợp lệ.
3. Kiểm tra dữ liệu và hoàn tất thư mục release bất biến.
4. Tạo view có tên theo release, chẳng hạn `report_K_rAB`, chỉ đọc đúng thư mục đó; chạy kiểm tra đối soát qua view.
5. Trong một giao dịch control Azure SQL, cập nhật `published_view`, ledger và `committed_seq` từ 1 lên 2.
6. Ứng dụng đọc tên view đã công bố một lần cho toàn bộ lần lập báo cáo.

Việc tạo view và ghi control không nằm trong một giao dịch phân tán tự động. Tính an toàn đến từ **chuẩn bị đầy đủ trước, công bố bằng một con trỏ sau**. View đã chuẩn bị nhưng chưa được control công bố không được ứng dụng sử dụng. Giữ nguyên release cũ đủ lâu cho những truy vấn còn đang đọc.

Nếu mất phản hồi sau bước 5, đọc lại control. Khi `published_view=report_K_rAB` và `committed_seq=2`, chỉ trả lại kết quả đã commit. Không nạp B vào đích lần nữa. `ADF RunId` mới không biến B thành lô mới.

## 6. Bảng so sánh trách nhiệm và trạng thái

| Câu hỏi | Google Cloud đã chọn | AWS đã chọn | Azure đã chọn |
|---|---|---|---|
| Tệp gốc ở đâu? | Cloud Storage raw | S3 raw | ADLS Gen2 raw |
| Dữ liệu truy vấn ở đâu? | Bảng native BigQuery | Parquet trên S3 curated | Parquet trên ADLS curated |
| Metadata truy vấn ở đâu? | Dataset, schema, view BigQuery | Glue Data Catalog | Database/view Synapse serverless |
| Ledger và con trỏ ở đâu? | Các bảng control BigQuery | DynamoDB control | Azure SQL control |
| Mốc nguồn là gì? | Manifest/lô đã công bố | Manifest/lô đã công bố | `committed_seq` và manifest trong control |
| Khóa nhận biết B phát lại? | Khóa lô + checksum; khóa lượt | Khóa lô + checksum; khóa lượt | Khóa lô + checksum; khóa lượt |
| Công bố như thế nào? | Giao dịch cập nhật con trỏ và ledger; view lọc release | Ghi control có điều kiện sau khi S3 và Glue sẵn sàng | Giao dịch control sau khi tệp và view release sẵn sàng |
| Người đọc chọn phiên bản nào? | View theo con trỏ kỳ | Release lấy từ control một lần | View release lấy từ control một lần |

Metadata, nhật ký chạy và ledger không thay thế lẫn nhau:

- Catalog biết một bảng được định nghĩa ở đâu, không tự chứng minh lô B chỉ xuất hiện một lần.
- Job thành công không tự chứng minh kết quả đã công bố.
- Watermark cho biết tiến độ nguồn theo giao thức đã chọn, không thay thế kiểm tra khóa lượt.
- Log tạm thời không đủ cho quyết định chạy lại nếu không thể truy vấn bền vững sau sự cố.

## 7. So sánh byte quét mà không đánh đồng hóa đơn

### 7.1. Bài tính giả lập

Giả sử một lượt truy vấn:

- Đọc cả kỳ: **12 GiB**.
- Lọc đúng phân vùng: **3 GiB**.
- Có **20 lượt** tương đương, không hưởng cache hoặc tái sử dụng kết quả trong mô hình tính.

| Cách đọc | GiB/lượt | Số lượt | Tổng GiB |
|---|---:|---:|---:|
| Đọc cả kỳ | 12 | 20 | 240 |
| Lọc đúng phân vùng | 3 | 20 | 60 |
| Chênh lệch | 9 | 20 | 180 |

~~~text
240 - 60 = 180 GiB giảm đọc
180 / 240 = 75% giảm lượng đọc của workload giả lập
~~~

**Không kết luận hóa đơn giảm 75%.** Số 75% chỉ mô tả phép đo byte đọc được cho trước, không bao gồm lưu trữ, truyền dữ liệu, nạp, biến đổi, orchestrator, catalog, control hay tài nguyên đã đặt trước.

GiB là đơn vị nhị phân: `1 GiB = 2^30 byte`; `1 TiB = 1.024 GiB`. Vì vậy:

~~~text
240 GiB = 0,234375 TiB
 60 GiB = 0,05859375 TiB
180 GiB = 0,17578125 TiB
~~~

Không lấy đơn giá ghi “TB” rồi nhân với số TiB nếu chưa xác minh quy ước đơn vị của nhà cung cấp.

### 7.2. Chỉ số của ba bộ máy không đồng nhất

| Phương án | Cần ghi nhận khi đo thật | Điều không được suy ra |
|---|---|---|
| BigQuery | Byte processed, byte billed, chế độ giá, thời gian/slot sử dụng khi phù hợp | Dung lượng Parquet trên Cloud Storage chính là byte tính phí truy vấn native |
| Athena | `DataScannedInBytes`, thời gian, chế độ tính theo truy vấn hay capacity | Mọi truy vấn đều tính phí trực tiếp theo byte quét trong mọi chế độ |
| Synapse serverless | Data processed và thông tin truy vấn | Data processed chỉ là kích thước tệp đầu vào được đọc |

BigQuery có mô hình on-demand theo TiB và mô hình capacity theo slot-hour; storage được tính riêng. Với on-demand, cần phân biệt byte xử lý và byte được tính phí, đồng thời xét các quy tắc của biểu giá. Xem [giá BigQuery](https://cloud.google.com/bigquery/pricing) và [ước lượng, kiểm soát chi phí](https://docs.cloud.google.com/bigquery/docs/best-practices-costs).

Athena cung cấp giá theo dữ liệu quét hoặc capacity reservation; chi phí S3 và Glue có thể phát sinh riêng. Không lấy một công thức theo byte để tính toàn bộ kiến trúc. Xem [giá Athena](https://aws.amazon.com/athena/pricing/) và [thống kê thực thi truy vấn](https://docs.aws.amazon.com/athena/latest/APIReference/API_QueryExecutionStatistics.html).

Synapse serverless mô tả data processed gồm dữ liệu đọc từ storage, metadata, dữ liệu trung gian và dữ liệu ghi ra trong trường hợp như CETAS. Do đó hai truy vấn cùng đọc 3 GiB đầu vào chưa chắc có cùng lượng data processed. Xem [quản lý chi phí serverless SQL pool](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/data-processed).

Số 12/3 GiB là dữ kiện mô phỏng chung của bài, không phải benchmark xác nhận ba nền tảng có cùng bộ đếm tính phí.

### 7.3. Đo tối ưu đúng cách

Tách hai việc: đúng kết quả và ít đọc hơn.

1. Giữ cùng release, cột được chọn, điều kiện nghiệp vụ và định dạng dữ liệu khi so sánh.
2. Viết bộ lọc trực tiếp lên cột hoặc đường dẫn phân vùng; không chỉ đổi tên thư mục rồi giả định bộ máy sẽ bỏ qua phần còn lại.
3. Kiểm tra kế hoạch và chỉ số thực thi; ghi rõ cache bật hay tắt.
4. Đối chiếu tổng tiền và số lượt trước/sau tối ưu.
5. Tính cả chi phí tạo snapshot, chuyển đổi Parquet, sắp xếp/compact và lưu phiên bản.

Partition pruning giúp Athena giới hạn dữ liệu phải đọc khi truy vấn có bộ lọc phù hợp. Với Synapse serverless, cần thiết kế view trên thư mục phân vùng và kiểm chứng khả năng loại phân vùng; không mặc định mọi external table đều có cùng hành vi. Xem [phân vùng Athena](https://docs.aws.amazon.com/athena/latest/ug/partitions.html) và [view phân vùng Synapse](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/create-use-views).

## 8. Tách riêng dữ liệu di chuyển, lưu trữ và thời gian chạy

### 8.1. Giả định vùng và ngày tham khảo

Để hoàn thành bài thiết kế mà không triển khai thật, dùng giả định:

- Google Cloud: bucket, dataset và xử lý trong `us-central1`.
- AWS: S3, catalog, xử lý và control trong `us-east-1`.
- Azure: ADLS, Synapse, Data Factory Integration Runtime và control trong East US, với cấu hình cần được kiểm chứng khi triển khai.
- Ba phương án là ba mô hình độc lập, không phải pipeline chuyển dữ liệu qua cả ba cloud.
- Không có sao chép liên vùng được chủ ý cấu hình trong sơ đồ. Đây là giả định, chưa phải bằng chứng hóa đơn truyền dữ liệu bằng 0.

Ngày tham khảo tài liệu và mô hình giá: **16/12/2026**. Bài không chốt đơn giá tiền tệ, không đưa báo giá và không kết luận cloud nào rẻ nhất. Khi làm dự toán thật, ghi lại vùng, SKU/chế độ giá, đơn vị tính, tiền tệ, thuế, ngày tra và chính sách chiết khấu của từng khoản.

Ngay cả với Google Cloud, cần kiểm tra quy tắc location/colocation thay vì chỉ thấy hai dịch vụ cùng nhà cung cấp rồi cho rằng không có phí truyền. Xem [BigQuery locations](https://docs.cloud.google.com/bigquery/docs/locations).

### 8.2. Bảng thu thập chi phí phải nộp

| Nhóm | Đơn vị cần ghi | Bằng chứng cần có | Giá trị ở bài mô phỏng |
|---|---|---|---|
| Đọc truy vấn | GiB đọc và đơn vị billing thực | Chỉ số job, release, SQL, chế độ giá | 240 hoặc 60 GiB theo đề |
| Truyền giữa vùng | Byte/GiB theo từng cặp vùng và hướng | Vị trí nguồn/đích, log hoặc báo cáo sử dụng | Chưa đo; không lấy 180 GiB làm số truyền giảm |
| Lưu trữ | GiB-tháng hoặc đơn vị thực của biểu giá | Raw, staging, curated, phiên bản cũ, kết quả, control | Chưa đo |
| Thời gian chạy | Slot-hour, DPU-hour, DIU-hour, vCore-hour hoặc đơn vị thích hợp | Loại tài nguyên, số lượng, thời gian và thời gian nhàn rỗi có tính phí | Chưa đo; không cộng các đơn vị khác nhau |
| Điều phối và thao tác | Lượt activity, request, catalog/control và đơn vị tương ứng | Cấu hình, số lần chạy lại, biểu giá | Chưa đo |

Một tệp được đọc lại 20 lần có thể đóng góp byte quét 20 lần nhưng chỉ được lưu một bản. Ngược lại, tạo raw, curated và nhiều release làm tăng dung lượng lưu dù báo cáo chỉ chọn một release.

Một Spark job rút từ 10 phút xuống 5 phút không bảo đảm giảm một nửa chi phí nếu còn khởi động, số worker thay đổi hoặc có mức tính tối thiểu. Đồng thời, không cộng “phút ADF” với “phút Spark” rồi nhân một đơn giá chung.

Dạng công thức dự toán:

~~~text
Tổng chi phí
  = truy vấn hoặc công suất truy vấn đã chọn
  + truyền dữ liệu theo tuyến và hướng
  + lưu trữ theo lượng và thời gian
  + compute nạp/biến đổi
  + điều phối, request, catalog và control
~~~

Công thức chỉ cho biết các nhóm cần thu thập. Chưa có đơn giá và lượng sử dụng từng nhóm thì chưa có tổng tiền đáng tin cậy.

## 9. Chạy lại sau khi mất phản hồi

### 9.1. Quy trình dùng chung

Mã giả dưới đây mô tả giao thức, không phải chương trình triển khai:

~~~text
receive(batch_key, manifest)
verify manifest và nội dung bất biến

nếu cùng batch_key nhưng nội dung khác:
    cách ly; không cập nhật mốc nguồn

giành quyền publisher của kỳ, có cơ chế chặn chủ sở hữu cũ
đọc trạng thái bền vững

nếu ledger chứng minh batch đã được công bố:
    trả release đã commit; không cộng lại dữ liệu

candidate_batches = tập lô đã commit hợp với lô được chấp nhận
release_id = định danh ổn định(candidate_batches, transform_version)

nếu artifact của release chưa hoàn chỉnh:
    dựng lại ở vùng chưa công bố
kiểm tra khóa, số lượt, tổng tiền, manifest và đường truy vấn

commit con trỏ + ledger + mốc nguồn trong kho control đã chọn
nếu mất phản hồi:
    đọc lại trạng thái commit
    chỉ retry phần chưa được chứng minh hoàn tất
~~~

Kho control và nơi giữ tệp không tự có một giao dịch chung. Vì vậy, vùng làm việc phải tách khỏi vùng đã công bố; artifact đầy đủ có trước, con trỏ công bố có sau. Snapshot đã công bố không bị ghi đè bằng đầu ra dở dang của một lần retry.

### 9.2. Kịch bản lỗi bắt buộc

| Điểm lỗi | Cách phục hồi | Điều người đọc được thấy |
|---|---|---|
| Chỉ mới chép được một phần tệp B | Giữ con trỏ cũ; dựng lại staging hoặc snapshot ứng viên | Release sau A |
| Tệp release B đầy đủ nhưng chưa commit công bố | Kiểm tra artifact và metadata, rồi thử commit có điều kiện | Release cũ cho tới commit |
| Công bố rAB thành công nhưng mất phản hồi | Đọc con trỏ và ledger; trả lại rAB đã commit | Kết quả A+B, không cộng B lần nữa |
| B phát lại với cùng khóa và nội dung | Nhận biết đã commit; bỏ qua biến đổi nếu không cần | Không đổi |
| Hai publisher cùng xử lý kỳ K | Chỉ một publisher được quyền commit phiên bản kế tiếp | Không có release trộn dở |
| Cùng khóa lô B nhưng nội dung bị sửa | Cách ly và báo xung đột | Không đổi cho tới khi có quyết định sửa dữ liệu |

Chứng cứ commit ở từng phương án:

- **Google Cloud:** con trỏ kỳ và ledger trong BigQuery cùng phản ánh giao dịch đã commit.
- **AWS:** bản ghi công bố và ledger trong kho control phản ánh release hoàn chỉnh; tra thêm trạng thái query nếu phản hồi Athena bị mất.
- **Azure:** giao dịch control đã ghi view release, ledger và mốc đọc. Copy activity thành công đơn lẻ chưa đủ.

Giữ nguyên `transform_version` khi thử lại cùng một phép biến đổi. Nếu thay logic nghiệp vụ, đó là tái xử lý có phiên bản mới, cần đối soát và công bố lại có chủ ý.

## 10. Thực hành tự làm

### 10.1. Đề bài

Dùng đúng dữ kiện A, B và lần phát lại B ở mục 2. Không tạo tài nguyên trả phí.

Nộp bốn phần:

1. **Ba sơ đồ**, mỗi sơ đồ ghi rõ đường tệp, nơi lưu trạng thái bền vững, khóa lô, khóa lượt và đường công bố. AWS phải có Glue Data Catalog; Azure phải có lần nạp do Data Factory điều phối và vị trí mốc đọc.
2. **Bảng đối soát** sau A, sau B và sau B phát lại, gồm số lượt duy nhất, thu, hoàn, phí và thực nhận.
3. **Bảng lượng sử dụng**, tính 20 lượt đọc cả kỳ và lọc phân vùng; để riêng truyền giữa vùng, lưu trữ và thời gian chạy. Khoản chưa đo phải ghi “chưa đo” hoặc giả định có giải thích, không ghi như kết quả đo.
4. **Kịch bản mất phản hồi sau công bố**, chỉ ra chính xác đọc trạng thái nào để không nạp/cộng B lần nữa.

Ghi rõ vùng giả định, đơn vị tiền giả lập, GiB/TiB và ngày tham khảo giá. Nếu chọn external BigQuery hoặc dedicated Synapse thay cho phương án trong bài, phải sửa đường đi dữ liệu và mô hình chi phí tương ứng, không chỉ thay nhãn dịch vụ.

### 10.2. Tự đối chiếu kết quả

Chỉ xem bảng này sau khi đã tự tính:

| Trạng thái công bố | Lượt duy nhất | Tổng thu | Tổng hoàn | Tổng phí | Thực nhận |
|---|---:|---:|---:|---:|---:|
| Sau A | 80 | 8.000 | 200 | 80 | 7.720 |
| Sau A+B | 110 | 8.600 | 200 | 110 | 8.290 |
| Sau A+B và B phát lại | 110 | 8.600 | 200 | 110 | 8.290 |

~~~text
A:   8.000 - 200 - 80  = 7.720
B:     600 -   0 - 30  =   570
A+B: 7.720 + 570       = 8.290
~~~

Nếu kết quả cuối là 140 lượt và 8.860 thực nhận, B đã bị tính thêm một lần. Nếu số lượt đúng nhưng thực nhận sai, kiểm tra xem chống lặp đã áp dụng nhất quán cho cả lượt, hoàn và phí hay chưa.

Đối chiếu bài tính đọc: `20 × 12 = 240 GiB`, `20 × 3 = 60 GiB`, chênh lệch `180 GiB`. Kết quả này không cung cấp dung lượng truyền liên vùng, dung lượng lưu hoặc phần trăm giảm tổng hóa đơn.

## 11. Checklist vận hành và kết luận

Trước khi chấp nhận một thiết kế, kiểm tra:

- [ ] Có manifest và khóa lô ổn định qua các lần phát lại.
- [ ] Có quy tắc cho khóa lượt trùng và nội dung xung đột.
- [ ] Đọc/ghi staging không làm người dùng thấy dữ liệu chưa hoàn chỉnh.
- [ ] Có một chứng cứ commit bền vững để phục hồi sau timeout.
- [ ] Mốc đọc chỉ tiến sau khi công bố được xác nhận.
- [ ] Truy vấn chỉ đọc một release của kỳ, không cộng chồng snapshot.
- [ ] Có log liên kết kỳ, khóa lô, run, release và chỉ số đọc mà không lộ dữ liệu thanh toán nhạy cảm.
- [ ] Có chính sách giữ release cũ và dọn artifact mồ côi sau khoảng an toàn cho người đọc.
- [ ] Chi phí tách theo byte quét, truyền, lưu, compute và điều phối.
- [ ] Có bằng chứng kết quả không đổi sau B phát lại.

Điểm chung quan trọng nhất không phải là tên dịch vụ. Đó là hợp đồng: **một lô gửi lại không tạo thêm lượt nghiệp vụ; chỉ dữ liệu đã kiểm tra mới được công bố; và mỗi loại lượng sử dụng được đo theo đúng đơn vị của nó**.

