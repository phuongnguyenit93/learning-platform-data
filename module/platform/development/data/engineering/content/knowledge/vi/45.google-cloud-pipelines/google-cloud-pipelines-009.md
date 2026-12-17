# Ánh xạ bài giao dịch từ Cloud Storage và BigQuery sang S3, Glue Data Catalog và Athena

Một pipeline thanh toán không đúng chỉ vì truy vấn SQL trả về một con số. Nó phải giữ được cùng định nghĩa giao dịch, cùng khóa chống trùng và cùng kết quả khi tệp được gửi lại hoặc tiến trình mất phản hồi. Khi chuyển từ Google Cloud sang AWS, phần cần bảo toàn là hợp đồng dữ liệu và quy tắc công bố, không phải tên dịch vụ.

Trong phạm vi **DATA_ENGINEERING**, bài này nối thiết kế kho dữ liệu và lakehouse với xử lý theo lô, điều phối, kiểm tra chất lượng, truy vết nguồn gốc và vận hành DataOps. Spark hoặc dbt có thể đảm nhiệm bước biến đổi phù hợp với môi trường, nhưng không tự thay thế thiết kế trạng thái và chống nạp trùng.

## 1. Mục tiêu và cách ánh xạ đúng

Sau bài học, bạn có thể:

- Phân biệt nơi giữ dữ liệu, nơi giữ metadata và nơi thực thi truy vấn.
- Chuyển một đường đi Cloud Storage → BigQuery sang S3 + Glue Data Catalog + Athena mà không làm đổi nghĩa kết quả.
- Thiết kế lần nạp có thể chạy lại, kể cả khi đã công bố nhưng chưa nhận được phản hồi.
- So sánh lượng đọc mà không đánh đồng nó với tổng hóa đơn.

### 1.1. Ánh xạ theo trách nhiệm

| Trách nhiệm | Phía Google Cloud | Phía AWS trong bài này |
|---|---|---|
| Giữ tệp đầu vào bất biến | Cloud Storage | Amazon S3 |
| Lưu dữ liệu phục vụ phân tích | Bảng gốc BigQuery, hoặc tệp Cloud Storage nếu dùng bảng ngoài | Tệp Parquet trên S3 |
| Mô tả schema và vị trí dữ liệu | Metadata bảng trong BigQuery | Bảng và phân vùng trong Glue Data Catalog |
| Thực thi SQL | BigQuery | Athena |
| Giữ trạng thái lần nạp và phiên bản được công bố | Bảng điều khiển hoặc kho trạng thái được thiết kế riêng | Kho điều khiển riêng, minh họa bằng DynamoDB |
| Công bố cho người đọc | Bảng hoặc phiên bản kết quả được chọn | Chọn một snapshot S3 đã kiểm tra, rồi truy vấn qua Athena |

BigQuery có thể nạp tệp Cloud Storage vào lưu trữ của BigQuery, hoặc truy vấn tệp qua bảng ngoài mà không nạp vào lưu trữ đó. Hai đường đi này không có cùng nơi lưu dữ liệu. Xem [nạp dữ liệu vào BigQuery](https://docs.cloud.google.com/bigquery/docs/loading-data) và [bảng ngoài trên Cloud Storage](https://docs.cloud.google.com/bigquery/docs/external-data-cloud-storage).

Ở AWS, Athena sử dụng Glue Data Catalog cho metadata như tên bảng, cột và thông tin truy cập dữ liệu S3. Vì vậy, “đưa vào Catalog” không có nghĩa “đã chuyển các dòng giao dịch vào Glue”. Xem [Athena dùng Glue Data Catalog](https://docs.aws.amazon.com/athena/latest/ug/data-sources-glue.html).

**Điểm quan trọng:** S3 + Glue Data Catalog + Athena gần với mô hình truy vấn tệp ngoài hơn là bản sao một-một của bảng gốc BigQuery. Glue Data Catalog cũng không đồng nghĩa với một Glue ETL job hoặc một hệ thống điều phối.

## 2. Hợp đồng dữ liệu của kỳ thanh toán

Dùng nhánh Google Cloud → AWS trong tình huống `so-sanh-ba-pipeline`. Cả hai nền tảng phải xử lý cùng hai lô:

| Lô | Số lượt | Thu | Hoàn | Phí |
|---|---:|---:|---:|---:|
| A | 80 | 8.000 | 200 | 80 |
| B | 30 | 600 | 0 | 30 |

Lô B được gửi lại một lần. Khóa nhận biết **một lượt** là cặp `(order_id, attempt_no)`, tức mã đơn và số lần thử.

Quy ước của bài:

- Tiền là **đơn vị tiền giả lập**, không phải một đồng tiền được suy đoán từ dấu chấm. Dùng kiểu số nguyên theo đơn vị nhỏ nhất hoặc `DECIMAL`, không dùng số thực nhị phân để cộng tiền.
- Hai lô thuộc cùng kỳ ký hiệu `p_demo`. Ký hiệu này không hàm ý một ngày cụ thể.
- 80 khóa của A và 30 khóa của B không giao nhau. Lần gửi lại B chứa cùng các khóa và cùng nội dung tiền.
- Dữ liệu thiếu khóa, sai kiểu, có giá trị rỗng bắt buộc hoặc mâu thuẫn nội dung phải được chặn trước công bố.
- Công thức đối soát: **thực nhận = tổng thu − tổng hoàn − tổng phí**.

Nếu cần dựng dữ liệu chi tiết để tự thử, có thể dùng **fixture giả lập bổ sung**: A có mã `A-001` đến `A-080`, mỗi lượt thu 100, phí 1; hai lượt đầu hoàn 100 mỗi lượt, các lượt khác hoàn 0. B có mã `B-001` đến `B-030`, mỗi lượt thu 20, phí 1, hoàn 0. Tất cả có `attempt_no = 1`. Đây chỉ là cách phân bổ tổng tiền để tạo dữ liệu luyện tập, không phải chi tiết có sẵn từ hệ thống thanh toán thật.

Không bỏ `attempt_no` khỏi khóa: cùng một đơn có hai lần thử khác nhau vẫn có thể là hai lượt hợp lệ theo hợp đồng này.

## 3. Sơ đồ tham chiếu phía Google Cloud

```mermaid
flowchart LR
    IN["Tệp A, B và bản gửi lại B"] --> GCS["Cloud Storage: raw bất biến"]
    GCS --> LOAD["Nạp vào staging BigQuery"]
    LOAD --> NATIVE["Bảng gốc BigQuery"]
    GCS --> EXT["Bảng ngoài BigQuery: tham chiếu tệp"]
    NATIVE --> CHECK["Chuẩn hóa, khử trùng, đối soát"]
    EXT --> CHECK
    CHECK --> RELEASE["Phiên bản kết quả đã kiểm tra"]
    CTRL["Trạng thái riêng: manifest, lô đã nhận, phiên bản công bố"] -. điều khiển .-> CHECK
    RELEASE --> READER["Người đọc dùng đúng phiên bản được công bố"]
```

Hai nhánh “nạp vào bảng gốc” và “bảng ngoài” là **hai lựa chọn**, không phải yêu cầu thực thi cả hai rồi cộng kết quả.

- Với bảng gốc, dữ liệu truy vấn đã nằm trong BigQuery sau bước nạp.
- Với bảng ngoài, tệp vẫn nằm trong Cloud Storage; cần bảo vệ tập tệp của phiên bản khỏi thay đổi trong lúc đọc.
- Dù chọn nhánh nào, vẫn phải có định danh lô, khóa lượt, bằng chứng đối soát và quy tắc chạy lại.

Khi thiết kế AWS tương ứng, hãy chép lại các bất biến này trước khi thay dịch vụ. Không chuyển một thao tác append của BigQuery thành “thêm mọi tệp vào S3” rồi kỳ vọng SQL tự hiểu tệp nào là bản phát lại.

## 4. Sơ đồ đích AWS: tách dữ liệu, metadata và trạng thái

Thiết kế dưới đây là **một phương án minh họa do bài học lựa chọn**, không phải cơ chế chống trùng tự động do ba dịch vụ cung cấp.

```mermaid
flowchart LR
    IN["A, B và bản gửi lại B"] --> RAW["S3 raw: tệp bất biến"]
    RAW --> JOB["Tác vụ biến đổi: đọc manifest, kiểm tra khóa"]
    MAN["S3 manifest: danh sách tệp và checksum"] --> JOB
    JOB --> SNAP["S3 curated: snapshot Parquet hoàn chỉnh"]
    SNAP --> VERIFY["Kiểm tra schema, khóa và tổng tiền"]
    VERIFY --> REG["Đăng ký phân vùng đã chuẩn bị"]
    REG --> CAT["Glue Data Catalog: schema, partition, location"]
    CTRL["DynamoDB: lô đã nhận và current_release"] -. điều khiển .-> JOB
    VERIFY -. đủ điều kiện công bố .-> CTRL
    READER["Ứng dụng đọc current_release"] --> CTRL
    READER --> ATH["Athena: truy vấn ghim release_id"]
    CAT -. metadata .-> ATH
    SNAP --> ATH
    ATH --> OUT["S3 riêng cho kết quả truy vấn"]
```

Mũi tên nét đứt biểu thị metadata hoặc điều khiển. Các dòng giao dịch không đi xuyên qua Glue Data Catalog. Tác vụ biến đổi có thể là Spark, một ETL job hoặc chương trình khác; không bắt buộc dùng crawler để tạo schema nếu hợp đồng đã rõ.

### 4.1. Quy hoạch đường dẫn

Các tên bucket sau là placeholder dùng cho thiết kế, không phải tài nguyên đã tạo:

```text
s3://de-lab-placeholder/raw/settlement/period=p_demo/batch_id=a/data.csv
s3://de-lab-placeholder/raw/settlement/period=p_demo/batch_id=b/data.csv

s3://de-lab-placeholder/manifests/settlement/p_demo/a.json
s3://de-lab-placeholder/manifests/settlement/p_demo/b.json

s3://de-lab-placeholder/curated/settlement/settlement_period=p_demo/release_id=r_a/
s3://de-lab-placeholder/curated/settlement/settlement_period=p_demo/release_id=r_ab/

s3://de-lab-query-results-placeholder/settlement/
```

- `raw`: bằng chứng đầu vào, không ghi đè tùy tiện.
- `manifests`: xác định chính xác bộ tệp được chấp nhận; không dùng “mọi tệp tìm thấy dưới prefix” làm định nghĩa lô.
- `curated`: mỗi release là một **ảnh chụp đầy đủ của kỳ** tại thời điểm đó. `r_a` chứa 80 lượt; `r_ab` chứa 110 lượt.
- Kết quả truy vấn: vùng riêng, không đặt dưới location của bảng dữ liệu. Tệp kết quả SQL không phải bản dữ liệu chuẩn để nhập trở lại pipeline.

Bài này chọn Athena với vị trí kết quả truy vấn trên S3 do người dùng cấu hình. Có thể tìm vị trí thực tế qua thông tin lần chạy truy vấn; xem [vị trí tệp kết quả Athena](https://docs.aws.amazon.com/athena/latest/ug/querying-finding-output-files.html). Đây là cấu hình của bài, không phải khẳng định mọi chế độ Athena đều dùng cùng một cách quản lý kết quả.

### 4.2. Không dùng timestamp tệp làm định danh nghiệp vụ

Một tệp được sao chép có thể có tên hoặc thời điểm sửa đổi mới nhưng vẫn mang cùng lô B. Ngược lại, một đường dẫn cũ có thể bị ghi đè với nội dung khác. Vì vậy:

| Cấp nhận biết | Giá trị đề xuất | Mục đích |
|---|---|---|
| Lượt nghiệp vụ | `(order_id, attempt_no)` | Không cộng một lượt hai lần |
| Lô | `source_system + period + batch_id` | Nhận biết phát lại cùng lô |
| Nội dung lô | Checksum của manifest chuẩn hóa và checksum các tệp | Phân biệt phát lại với sửa dữ liệu |
| Release | Hash từ tập lô đã chấp nhận, checksum và phiên bản biến đổi | Nhận biết cùng một kết quả logic |
| Lần chạy | `run_id` mới cho mỗi lần thực thi | Theo dõi vận hành, không dùng để chống trùng nghiệp vụ |

Tạo checksum nội dung theo quy ước rõ ràng, chẳng hạn SHA-256; không mặc định ETag là checksum nội dung phù hợp cho mọi cách tải tệp. Trong ví dụ, `r_a` và `r_ab` là nhãn ngắn dễ đọc thay cho hash release thực tế.

Cùng `batch_id` và cùng checksum là phát lại. Cùng `batch_id` nhưng khác checksum phải chuyển sang luồng xử lý sửa đổi hoặc cách ly, không âm thầm coi là dữ liệu mới.

## 5. Biến đổi và kiểm tra trước khi công bố

### 5.1. Schema tối thiểu

| Trường | Kiểu gợi ý | Điều kiện |
|---|---|---|
| `order_id` | Chuỗi | Không rỗng |
| `attempt_no` | Số nguyên | Có giá trị theo hợp đồng nguồn |
| `gross_amount` | `DECIMAL(20,2)` | Không null |
| `refund_amount` | `DECIMAL(20,2)` | Không null |
| `fee_amount` | `DECIMAL(20,2)` | Không null |
| `settlement_period` | Chuỗi phân vùng | Đúng kỳ được xử lý |
| `release_id` | Chuỗi phân vùng | Chỉ một phiên bản trong mỗi truy vấn công bố |

Manifest và nhật ký lineage giữ thêm đường dẫn tệp, checksum, schema version, phiên bản mã biến đổi, tập lô đầu vào và thời điểm kiểm tra. Không cần nhét toàn bộ lịch sử chạy vào từng dòng nghiệp vụ.

### 5.2. Thứ tự xử lý

1. Chỉ nhận manifest đã hoàn tất và xác minh đủ tệp, kích thước, checksum.
2. Chuẩn hóa kiểu tiền và khóa theo hợp đồng. Không đổi mã đơn một cách có thể làm hai mã khác nhau trở thành một.
3. Loại bản sao **giống hệt nhau** trên các cột nghiệp vụ.
4. Nếu cùng khóa nhưng khác thu, hoàn hoặc phí, chặn công bố và ghi lý do. Không dùng “dòng đến sau thắng” nếu nguồn chưa có quy tắc sửa đổi đáng tin cậy.
5. Tạo snapshot đầy đủ từ tập lô đã chấp nhận, không cộng thêm tổng B vào một tổng không biết đã bao gồm B hay chưa.
6. Kiểm tra số khóa, tổng tiền, số dòng bị cách ly và lineage.
7. Chỉ sau đó mới cho release đủ điều kiện công bố.

Ví dụ SQL kiểm tra mâu thuẫn trên một bảng staging **đã giới hạn đúng kỳ và đúng tập lô trong manifest**:

```sql
WITH business_rows AS (
    SELECT DISTINCT
        order_id,
        attempt_no,
        gross_amount,
        refund_amount,
        fee_amount
    FROM staging_accepted
)
SELECT order_id, attempt_no, COUNT(*) AS payload_variants
FROM business_rows
GROUP BY order_id, attempt_no
HAVING COUNT(*) > 1;
```

Kết quả phải rỗng. Sau khi đã kiểm tra null, kiểu dữ liệu và mâu thuẫn, tập `business_rows` là đầu vào tạo snapshot của bài. Đây là khử trùng trên nội dung nghiệp vụ; nếu đưa `run_id` hoặc thời điểm nhận vào phép `DISTINCT`, các bản phát lại sẽ không còn giống nhau.

Tổng đúng chưa chứng minh dữ liệu đúng: hai dòng sai có thể bù trừ tiền. Cần kiểm tra cả tính duy nhất của khóa và tổng đối soát.

## 6. Đăng ký bảng và truy vấn snapshot bằng Athena

Đoạn SQL dưới đây là **mẫu thiết kế**, chưa được chạy và không yêu cầu tạo tài nguyên trả phí. Nó giả định database `de_lab` đã tồn tại, tệp Parquet có schema khớp và người chạy có các quyền cần thiết.

```sql
CREATE EXTERNAL TABLE IF NOT EXISTS de_lab.settlement_snapshot (
    order_id       string,
    attempt_no     int,
    gross_amount   decimal(20,2),
    refund_amount  decimal(20,2),
    fee_amount     decimal(20,2)
)
PARTITIONED BY (
    settlement_period string,
    release_id        string
)
STORED AS PARQUET
LOCATION 's3://de-lab-placeholder/curated/settlement/';
```

Đây là khai báo metadata tham chiếu tệp, không phải lệnh tải CSV hoặc biến CSV thành Parquet. Xem [cú pháp CREATE TABLE của Athena](https://docs.aws.amazon.com/athena/latest/ug/create-table.html).

Sau khi snapshot `r_ab` hoàn chỉnh, đăng ký chính xác location của phân vùng:

```sql
ALTER TABLE de_lab.settlement_snapshot
ADD IF NOT EXISTS
PARTITION (
    settlement_period = 'p_demo',
    release_id = 'r_ab'
)
LOCATION
's3://de-lab-placeholder/curated/settlement/settlement_period=p_demo/release_id=r_ab/';
```

`IF NOT EXISTS` không chứng minh một phân vùng đã tồn tại có location đúng. Khi chạy lại, cần đối chiếu location và schema đang đăng ký với manifest. Không cho crawler sửa tùy ý schema hoặc location của release đã công bố.

Athena hỗ trợ phân vùng dạng Hive và đăng ký phân vùng; điều kiện lọc phân vùng giúp giới hạn dữ liệu quét. Xem [phân vùng dữ liệu trong Athena](https://docs.aws.amazon.com/athena/latest/ug/partitions.html).

Người đọc lấy `current_release` từ kho điều khiển rồi ghim giá trị đó vào truy vấn. Với trạng thái sau B:

```sql
SELECT
    COUNT(*) AS attempt_count,
    SUM(gross_amount) AS gross_total,
    SUM(refund_amount) AS refund_total,
    SUM(fee_amount) AS fee_total,
    SUM(gross_amount - refund_amount - fee_amount) AS net_total
FROM de_lab.settlement_snapshot
WHERE settlement_period = 'p_demo'
  AND release_id = 'r_ab';
```

Kiểm tra khóa riêng trên cùng release:

```sql
SELECT order_id, attempt_no, COUNT(*) AS copies
FROM de_lab.settlement_snapshot
WHERE settlement_period = 'p_demo'
  AND release_id = 'r_ab'
GROUP BY order_id, attempt_no
HAVING COUNT(*) <> 1;
```

Không được bỏ `release_id` rồi cộng cả `r_a` và `r_ab`: hai snapshot chứa dữ liệu lịch sử chồng nhau. Việc đăng ký được một partition cũng chưa đồng nghĩa partition đó đã được công bố cho báo cáo.

### Vì sao không bê nguyên MERGE từ BigQuery?

Bảng Parquet ngoài thông thường trong ví dụ không tự có cơ chế upsert theo khóa. Nếu chọn thiết kế dùng `MERGE INTO` của Athena, phải chọn loại bảng và engine tương ứng: tài liệu AWS nêu hỗ trợ giao dịch này cho **Apache Iceberg trên Athena engine version 3**. Xem [MERGE INTO](https://docs.aws.amazon.com/athena/latest/ug/merge-into-statement.html).

Bài này cố ý chọn snapshot bất biến để trình bày ranh giới công bố. Iceberg có thể là lựa chọn khác, nhưng vẫn cần xử lý đầu vào trùng và phục hồi khi mất phản hồi.

## 7. Trạng thái lần nạp và điểm công bố

### 7.1. Ba loại trạng thái không được trộn lẫn

| Loại | Ví dụ | Có đủ chứng minh kết quả nghiệp vụ đã công bố? |
|---|---|---|
| Trạng thái thực thi | Job thành công, truy vấn có QueryExecutionId | Không |
| Metadata dữ liệu | Bảng Glue có partition `r_ab` | Không |
| Trạng thái công bố | Kỳ `p_demo` đang trỏ tới release đã kiểm tra | Có, trong hợp đồng đọc được quy định dưới đây |

Phương án minh họa dùng **một bản ghi điều khiển cho một kỳ**. Bản ghi chứa cả danh sách lô được chấp nhận và con trỏ release:

```json
{
  "period": "p_demo",
  "version": 2,
  "accepted_batches": {
    "a": "sha256-cua-manifest-a",
    "b": "sha256-cua-manifest-b"
  },
  "current_release": "r_ab",
  "transform_version": "v1",
  "attempt_count": 110,
  "net_total": "8290.00"
}
```

Các chuỗi checksum chỉ là placeholder. Với hai lô nhỏ, lưu tập lô trong một bản ghi giúp giải thích ranh giới cập nhật. Hệ thống lớn phải thiết kế nhật ký và giới hạn kích thước trạng thái riêng, không phát triển vô hạn map này.

### 7.2. Công bố bằng cập nhật có điều kiện

Quy trình logic:

```text
đọc trạng thái kỳ ở version = v

nếu batch_id đã có và checksum khớp:
    trả kết quả đã công bố, không append
nếu batch_id đã có nhưng checksum khác:
    cách ly, yêu cầu quy trình sửa đổi

xác định tập lô mới = tập đã chấp nhận + lô mới
tính release_id ổn định từ tập lô, checksum và transform_version
tạo đủ snapshot bất biến trong vùng riêng của release
kiểm tra khóa, tổng tiền, manifest và metadata partition

cập nhật MỘT bản ghi điều khiển nếu version vẫn bằng v:
    accepted_batches = tập lô mới
    current_release = release_id
    attempt_count, net_total = tổng đã kiểm tra
    version = v + 1

nếu điều kiện không còn đúng:
    đọc lại trạng thái, nhận biết phát lại hoặc lập kế hoạch lại
```

Điều kiện phiên bản ngăn một tiến trình cũ công bố đè lên kết quả mới. DynamoDB có [condition expression cho cập nhật có điều kiện](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html). Thiết kế của bài dùng nó như thao tác so sánh-và-đổi trên bản ghi điều khiển, không giả định có giao dịch chung xuyên S3, Glue và Athena.

**Điểm công bố là cập nhật thành công bản ghi điều khiển**, sau khi tệp và metadata đã sẵn sàng. Đăng ký partition là bước chuẩn bị trước đó. Người đọc hợp lệ phải:

1. Đọc con trỏ hiện tại.
2. Giữ nguyên release đã đọc trong suốt truy vấn.
3. Chỉ đọc snapshot bất biến đó.

Nếu đọc trực tiếp mọi partition hoặc tự chọn prefix “mới nhất”, người đọc đã bỏ qua hợp đồng công bố. Muốn dùng công cụ BI chỉ kết nối SQL, cần thêm lớp phục vụ hoặc cơ chế chọn release phù hợp; một dashboard không tự đọc được DynamoDB chỉ nhờ có bảng Glue.

Việc chuẩn bị metadata có thể thành công mà cập nhật con trỏ thất bại, để lại release chưa công bố. Đây là dữ liệu mồ côi có thể dọn sau, không phải lý do để trả tổng chưa kiểm tra cho người dùng. Chỉ dọn snapshot khi chắc chắn không còn người đọc đang ghim nó và đã hết thời hạn lưu giữ.

### 7.3. Mất phản hồi sau công bố

Giả sử sau A đã công bố `r_a`. Tác vụ B tạo đủ `r_ab`, đối soát đúng và cập nhật bản ghi điều khiển thành công; phản hồi gửi về tiến trình gọi bị mất.

Khi chạy lại B:

1. Không suy ra “timeout nghĩa là chưa ghi”.
2. Đọc trực tiếp bản ghi điều khiển với chế độ nhất quán mạnh trong thiết kế một vùng này.
3. Nếu B và checksum của B đã có trong `accepted_batches`, xác nhận lô đã được công bố. Trả lại release đang hợp lệ; không thêm 30 lượt lần nữa.
4. Nếu cập nhật trước chưa thành công, chỉ tái sử dụng snapshot chuẩn bị khi manifest, checksum, kiểm tra chất lượng và location đều khớp. Sau đó thử công bố có điều kiện theo trạng thái mới nhất.
5. Nếu có tác vụ khác đã đổi version, đọc lại và lập kế hoạch lại; không đưa con trỏ quay về release cũ.

DynamoDB hỗ trợ `ConsistentRead=true` trên các thao tác đọc phù hợp của bảng; đây không phải tính năng của mọi chỉ mục. Xem [read consistency của DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html).

Nếu mất phản hồi khi gửi truy vấn Athena, `ClientRequestToken` ổn định cho **cùng một yêu cầu truy vấn và bộ tham số** có thể giúp lấy lại cùng `QueryExecutionId`. Nhưng token này không thay cho khóa lượt hay nhật ký lô. Xem [StartQueryExecution](https://docs.aws.amazon.com/athena/latest/APIReference/API_StartQueryExecution.html).

Nếu thêm Glue ETL job, bookmark chỉ hỗ trợ xác định dữ liệu nguồn cần đọc lại theo cơ chế của job. AWS lưu ý rằng rewind hoặc reset bookmark không dọn tệp đích. Vì vậy, không coi bookmark là bằng chứng rằng lần chạy lại không tạo đầu ra trùng. Xem [Glue job bookmarks](https://docs.aws.amazon.com/glue/latest/dg/monitor-continuations.html).

## 8. So sánh lượng quét và chi phí một cách có trách nhiệm

Đây là **bài tính giả lập độc lập với kích thước thật của 110 lượt**:

- Đọc cả kỳ: 12 GiB mỗi lượt truy vấn.
- Lọc đúng phân vùng: 3 GiB mỗi lượt.
- Thực hiện 20 lượt giống nhau, giả định mỗi lượt đều phát sinh mức đọc đã cho.

Bảng ghi nhận phải tách các đại lượng:

| Khoản | Đơn vị cần lưu | Cách ghi trong thiết kế |
|---|---|---|
| Dữ liệu quét bởi truy vấn | GiB hoặc byte | Theo từng truy vấn, engine và chế độ tính phí |
| Dữ liệu truyền giữa vùng | Byte và cặp vùng nguồn–đích | Ghi riêng, không lấy byte quét thay thế |
| Dữ liệu lưu | Byte, thời gian giữ và lớp lưu trữ | Bao gồm raw, curated, snapshot cũ và kết quả SQL |
| Tài nguyên xử lý | Thời gian cùng đơn vị tài nguyên tương ứng | Ví dụ DPU-giờ nếu dùng job phù hợp; không chỉ ghi “chạy 10 phút” |
| Dịch vụ phụ trợ | Yêu cầu API, catalog, kho trạng thái, khóa mã hóa nếu có | Đưa vào dự toán riêng |

Athena có các cách tính phí dựa trên dữ liệu quét hoặc tài nguyên xử lý tùy lựa chọn sử dụng; xem [trang giá Athena](https://aws.amazon.com/athena/pricing/). Không mặc định mọi workload đều cùng đơn giá trên một TB.

**Giả định của bản thiết kế:** mỗi phương án đặt lưu trữ và xử lý tại một vùng tương thích trong cùng nền tảng, dự kiến Singapore; khi triển khai phải xác minh mã vùng và khả năng cung cấp dịch vụ. Đây là so sánh hai cách triển khai độc lập, **không thực hiện chuyển dữ liệu giữa hai cloud**. Bảng thiết kế ghi truyền giữa vùng dự kiến bằng 0 theo giả định đồng vị trí, không khẳng định mọi chi phí mạng bằng 0.

Ngày tham khảo tài liệu và cơ sở tra giá: **16/12/2026**. Bài không chốt đơn giá tiền tệ và không tính hóa đơn. Khi cần dự toán thật, phải bổ sung vùng chính xác, chế độ tính phí, loại tài nguyên, thời gian giữ và quy tắc làm tròn; đổi GiB sang đơn vị tính tiền theo định nghĩa của từng nhà cung cấp. Một GiB bằng 2^30 byte, không tự coi là một GB thập phân.

## 9. Bài thực hành thiết kế

### Đề bài

Hoàn thành phần ánh xạ Google Cloud → AWS của tình huống `so-sanh-ba-pipeline`, không tạo tài nguyên trả phí:

1. Vẽ sơ đồ tham chiếu Cloud Storage → BigQuery và sơ đồ AWS. Ở sơ đồ AWS phải nhìn thấy đường dẫn S3, schema/location trong Glue Data Catalog và truy vấn Athena.
2. Chú thích nơi giữ tệp, nơi giữ trạng thái, ba cấp khóa: lượt, lô và release; chỉ rõ thao tác nào là công bố.
3. Dựng manifest A, B và bản phát lại B với cùng định danh nội dung. Nếu tạo dữ liệu chi tiết, ghi rõ dùng fixture giả lập ở phần 2.
4. Điền bảng đối soát sau A, sau B và sau phát lại B. Kiểm tra cả số lượt, tổng thu, hoàn, phí và thực nhận.
5. Viết kịch bản mất phản hồi ngay sau cập nhật con trỏ. Nêu bằng chứng dùng để phân biệt “chưa công bố” với “đã công bố nhưng mất phản hồi”.
6. Tính tổng lượng quét của 20 lượt trong hai cách đọc. Tách các dòng truyền giữa vùng, lưu trữ và thời gian tài nguyên xử lý; nếu chưa đo thì ghi “chưa đo”, không tự điền số.
7. Ghi giả định vùng, đơn vị, ngày tham khảo và giới hạn của bản thiết kế.

Trong bộ bài so sánh ba pipeline, nhánh Azure được thiết kế riêng. Bài này tập trung bảo toàn ngữ nghĩa khi đổi Cloud Storage/BigQuery sang S3/Glue Data Catalog/Athena, không cần dựng thêm dịch vụ Azure để chứng minh ánh xạ này.

### Tự đối chiếu

Chỉ xem phần này sau khi tự lập bảng.

| Mốc đã công bố | Lô logic có hiệu lực | Lượt | Thu | Hoàn | Phí | Thực nhận |
|---|---|---:|---:|---:|---:|---:|
| Sau A | A | 80 | 8.000 | 200 | 80 | 7.720 |
| Sau B | A + B | 110 | 8.600 | 200 | 110 | 8.290 |
| Sau phát lại B | A + B | 110 | 8.600 | 200 | 110 | 8.290 |

Tính riêng B: `600 − 0 − 30 = 570`. Vì vậy sau B: `7.720 + 570 = 8.290`. Nếu sau phát lại thành 140 lượt và 8.860 thực nhận, thiết kế đã cộng B hai lần.

Phần lượng quét:

```text
Đọc cả kỳ:          12 × 20 = 240 GiB
Lọc đúng phân vùng:  3 × 20 =  60 GiB
Chênh lệch:        240 − 60 = 180 GiB
```

Có thể nói giảm 75% **lượng quét theo giả định**, nhưng không được kết luận giảm 75% hóa đơn. Bài chưa cung cấp dung lượng lưu, lượng truyền thực tế hay thời gian tài nguyên xử lý để tính tổng tiền.

Kịch bản chạy lại đạt yêu cầu khi chỉ ra rằng `accepted_batches` và `current_release` được cập nhật cùng bản ghi điều khiển; B đã hiện diện với checksum khớp thì trả lại kết quả, không append. Nếu chỉ kiểm tra “job báo thành công” hoặc “tệp đã có trên S3”, bằng chứng chưa đủ.

## 10. Checklist hoàn thành

- [ ] Phân biệt được bảng gốc BigQuery với bảng ngoài, không ánh xạ cả hai thành cùng một mô hình lưu trữ.
- [ ] Tệp dữ liệu nằm trên S3; Glue giữ metadata; Athena thực thi SQL.
- [ ] Schema và location được kiểm tra, không coi crawler là bộ kiểm tra chất lượng nghiệp vụ.
- [ ] Khóa lượt giữ cả mã đơn và số lần thử; lô và release có định danh ổn định.
- [ ] Snapshot bất biến được chuẩn bị xong trước khi cập nhật con trỏ công bố.
- [ ] Truy vấn người đọc ghim đúng kỳ và đúng release, không cộng các snapshot chồng nhau.
- [ ] Phát lại B và mất phản hồi sau công bố đều không làm đổi 110 lượt, 8.290 thực nhận.
- [ ] Có thể truy ngược release tới manifest, tệp nguồn và phiên bản biến đổi.
- [ ] So sánh 240 với 60 GiB nhưng vẫn ghi riêng truyền vùng, lưu trữ và xử lý.
- [ ] Không có tuyên bố đã chạy cloud, đã đo hiệu năng hay đã xác nhận hóa đơn khi mới làm thiết kế.
