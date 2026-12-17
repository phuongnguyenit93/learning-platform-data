# Quản lý mã pipeline, cấu hình và schema bằng hệ thống phiên bản

Một pipeline dữ liệu có thể chạy đúng hôm nay nhưng sinh kết quả khác vào ngày mai dù không ai chủ động sửa logic biến đổi. Nguyên nhân có thể đến từ thay đổi schema ở nguồn, cấu hình kết nối trỏ nhầm môi trường, thư viện được nâng cấp ngầm, câu SQL được sửa trực tiếp trong giao diện warehouse hoặc phiên bản DAG đã triển khai không khớp với commit trên Git. Trong vận hành DataOps, câu hỏi quan trọng không chỉ là **“job có chạy thành công không?”** mà còn là **“chính xác phiên bản mã, cấu hình và hợp đồng schema nào đã tạo ra dữ liệu này?”**

**Quản lý phiên bản (version control)** giúp các thay đổi có lịch sử, người chịu trách nhiệm, đánh giá tác động và khả năng tái tạo. Tuy nhiên, chỉ đưa các tệp Python hay SQL lên Git là chưa đủ. Cần quản trị cùng lúc **mã pipeline**, **cấu hình**, **schema/contract**, **phụ thuộc môi trường** và **bản phát hành thực tế**, đồng thời liên kết các phiên bản đó với mỗi lần chạy và dữ liệu đầu ra.

Bài học thuộc chương **Phát triển theo DataOps** trong module **DATA_ENGINEERING**. Bối cảnh là thiết kế kho dữ liệu/lakehouse, xây dựng luồng batch hoặc streaming, điều phối công việc, kiểm tra chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng các công cụ DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản mã nguồn**, **phiên bản cấu hình**, **phiên bản schema/contract**, **phiên bản triển khai** và **phiên bản dữ liệu**.
2. Tổ chức repository để thay đổi pipeline, SQL/dbt, DAG, cấu hình và schema có thể được review, kiểm thử và phát hành đồng bộ.
3. Áp dụng Git workflow, pull request, kiểm tra tự động và quy tắc bảo vệ nhánh cho thay đổi Data Engineering.
4. Đánh giá thay đổi schema tương thích hay phá vỡ consumer; lập kế hoạch di trú bằng cách **mở rộng → chuyển đổi → loại bỏ**.
5. Quản lý cấu hình theo môi trường mà không lưu bí mật hoặc giá trị vận hành nhạy cảm trong repository.
6. Ghi dấu phiên bản khi chạy, theo dõi ảnh hưởng qua lineage và lập kế hoạch rollback hoặc xử lý lại dữ liệu khi triển khai lỗi.

## 2. Những thứ phải được quản lý phiên bản

Trong một hệ thống dữ liệu, có nhiều loại “version” khác nhau:

| Đối tượng | Ví dụ | Công cụ/cơ chế thường dùng | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Mã pipeline** | Python Spark job, SQL/dbt model, DAG orchestration | Git commit và release tag | Logic nào đã chạy? |
| **Cấu hình** | Lịch chạy, nguồn/đích logic, tham số chất lượng, cấu hình tài nguyên | Tệp cấu hình trong Git, GitOps hoặc hệ quản trị cấu hình | Job dùng tham số nào? |
| **Schema và data contract** | Tên/kiểu cột, optionality, compatibility policy, các quy tắc nghiệp vụ | Schema trong Git, schema registry hoặc contract registry có version | Producer/consumer kỳ vọng dữ liệu có hình dạng và ý nghĩa gì? |
| **Phụ thuộc** | Phiên bản dbt, package, Spark image, Python library | Lockfile, image digest, artifact repository | Môi trường chạy có tái tạo được không? |
| **Bản phát hành/triển khai** | Release 2.4.1 của pipeline đơn hàng trên production | Artifact bất biến, deployment record | Phiên bản nào đang phục vụ production? |
| **Dữ liệu và trạng thái bảng** | Snapshot Delta/Iceberg, partition, run output | Transaction log/snapshot/data versioning tương ứng | Dữ liệu nào được ghi, đọc hoặc phục hồi? |

**Git commit không phải là phiên bản dữ liệu.** Git quản lý file mã/cấu hình; snapshot hoặc transaction log của bảng quản lý trạng thái dữ liệu. Tương tự, **schema version không đồng nhất với release version**: có thể sửa performance của Spark job mà không đổi schema, hoặc producer đổi schema trong khi consumer vẫn dùng cùng commit.

Hãy giữ một **release manifest** liên kết các thành phần này:

~~~yaml
release:
  pipeline: orders_analytics
  release_id: orders-analytics-2.4.1
  git_commit: "a1b2c3d4"       # ví dụ minh họa
  artifact_digest: "sha256:example-pinned-image-digest"
  configuration_revision: "config-2026-12-16-01"
  input_contract: "orders.created:1.4.0"
  dbt_manifest_ref: "artifact://orders-analytics/2.4.1/manifest.json"
  target_environment: prod
  promoted_at: "2026-12-16T09:00:00Z"
~~~

Giá trị digest và đường dẫn trong ví dụ là placeholder; triển khai thực phải ghi digest đúng của artifact, đường dẫn đã được kiểm soát quyền, cùng định danh duy nhất cho lần phát hành. Không suy ra một release “có thể tái tạo” chỉ vì lưu số version mà thiếu phụ thuộc, cấu hình thực tế hoặc dữ liệu đầu vào.

## 3. Tổ chức repository cho pipeline

Một repository Data Engineering có thể bố trí như sau:

~~~text
orders-analytics/
├── dags/                     # Định nghĩa luồng và lịch điều phối
│   └── orders_daily.py
├── jobs/                     # Mã Spark/ingestion và thư viện nội bộ
│   ├── ingest_orders.py
│   └── transform_orders.py
├── dbt_project/              # SQL models, tests, nguồn và macro
│   ├── models/
│   ├── macros/
│   └── dbt_project.yml
├── contracts/                # Schema và yêu cầu dữ liệu có version
│   └── orders_created_v1.yml
├── config/                   # Cấu hình phi bí mật được review
│   ├── base.yml
│   ├── dev.yml
│   └── prod.yml
├── tests/                    # Test mã, contract, chất lượng và tích hợp
├── deploy/                   # Manifest/IaC/template phát hành
├── requirements.lock         # Ví dụ tệp khóa phụ thuộc
└── README.md                 # Hướng dẫn làm việc, ownership, recovery
~~~

Đây là **cấu trúc tham khảo**, không bắt buộc mọi tổ chức dùng monorepo. Repo theo domain hoặc theo data product vẫn phù hợp nếu có ownership, convention đặt tên và cơ chế version liên thông.

### 3.1. Những gì nên đưa vào Git

- Mã SQL, Python/Scala, mô tả dbt model, định nghĩa DAG và các quy tắc kiểm tra chất lượng.
- Schema, data contract, migration script, mapping cột, ví dụ dữ liệu tổng hợp **không nhạy cảm** và test fixture.
- Cấu hình dạng khai báo không chứa bí mật: lịch chạy, ngưỡng kiểm tra, tham chiếu tới secret, tên môi trường logic.
- Hạ tầng dạng mã khi phù hợp: quyền truy cập được khai báo, resource definition, deployment pipeline, policy template.
- Tài liệu thay đổi, release note, hướng dẫn rollback, quyết định thiết kế quan trọng và tham chiếu tới migration.

### 3.2. Những gì không nên commit

- Mật khẩu, access token, private key, connection string chứa credential, tệp cấu hình có secret thực.
- Dữ liệu khách hàng thô, sample PII, dump production, log chứa token hoặc thông tin nhạy cảm.
- Artifact lớn/sinh tự động không cần review như thư mục build tạm, compiled output có thể tạo lại, checkpoint streaming và file dữ liệu.
- State runtime dễ biến động như offset, watermark, khóa tạm hoặc kết quả job; những giá trị này cần lưu trong hệ quản trị thích hợp.

Một tệp **.gitignore** chỉ ngăn thêm file chưa được theo dõi. Nếu bí mật đã commit, thêm vào .gitignore **không xóa bí mật khỏi lịch sử Git**. Cần thu hồi/đổi secret, xác định phạm vi lộ lọt và xử lý lịch sử theo quy trình được phê duyệt.

### 3.3. Tách mã chung và cấu hình môi trường

Tránh sao chép gần như toàn bộ pipeline thành ba bản **orders_dev.py**, **orders_stage.py** và **orders_prod.py**. Cách này khiến một bản sửa lỗi chỉ tới một môi trường hoặc môi trường prod chạy logic khác mà không được kiểm thử.

Ưu tiên **cùng mã và artifact**, được cấp cấu hình riêng cho dev/staging/prod. Cấu hình chỉ quyết định những gì nên khác theo môi trường (namespace, quy mô tài nguyên, lịch chạy, đường kết nối logic), không âm thầm thay đổi định nghĩa nghiệp vụ.

## 4. Git workflow cho nhóm Data Engineering

Một vòng làm việc điển hình:

~~~mermaid
flowchart LR
    A[Nhánh main được bảo vệ] --> B[Feature branch]
    B --> C[Commit thay đổi mã + config + schema]
    C --> D[Pull request và CI]
    D --> E{Checks và review đạt?}
    E -- Chưa --> B
    E -- Đạt --> F[Merge vào main]
    F --> G[Build artifact bất biến]
    G --> H[Triển khai thử nghiệm]
    H --> I[Promotion sang production]
    I --> J[Giám sát run, lineage và chất lượng]
~~~

Các nguyên tắc:

1. **Main là nguồn chuẩn của mã đã phê duyệt.** Giữ branch protection, không cho thay trực tiếp vào production ngoài quy trình khẩn cấp đã được kiểm soát.
2. **Thay đổi nhỏ, có mục đích.** PR nên nêu consumer chịu ảnh hưởng, schema diff, kế hoạch migration, rủi ro chất lượng và cách kiểm chứng.
3. **Review bởi người phù hợp.** Sửa mô hình doanh thu cần review nghiệp vụ; sửa dữ liệu nhạy cảm cần owner/steward tương ứng; sửa hạ tầng cần người phụ trách nền tảng.
4. **CI kiểm tra từ commit cụ thể.** Các test phải chạy trên chính trạng thái dự kiến merge, không chỉ trên môi trường local riêng của tác giả.
5. **Không phát hành từ một laptop không có provenance.** Build artifact từ commit đã được phê duyệt, ghi checksum/digest và liên kết với deploy record.
6. **Tách phê duyệt thay đổi mã với thao tác chạy dữ liệu quy mô lớn.** PR được merge không đồng nghĩa có thể tự động backfill mọi partition production.

Ví dụ lệnh Git cho người học:

~~~bash
git switch -c feature/orders-add-discount
git status
git add contracts/orders_created_v1.yml dbt_project/models/ tests/
git commit -m "Add validated discount field to orders pipeline"
git push -u origin feature/orders-add-discount
~~~

Lệnh chỉ minh họa các bước làm việc; tên đường dẫn phải được điều chỉnh theo project thực tế. Trước commit, luôn xem **git diff --staged** để phát hiện file nhạy cảm hoặc file sinh tự động bị thêm nhầm.

### 4.1. Commit và PR cần nói được điều gì?

Thông điệp commit nên mô tả **thay đổi quan sát được**. Ví dụ: “Validate order currency before publishing sales mart” rõ hơn “fix pipeline”.

Một PR thay đổi schema nên trả lời:

| Câu hỏi review | Bằng chứng kỳ vọng |
| --- | --- |
| Thay đổi cái gì? | Diff mã, schema, cấu hình, tài liệu |
| Producer/consumer nào bị ảnh hưởng? | Danh sách phụ thuộc từ catalog/lineage và xác nhận owner |
| Tương thích theo phiên bản nào? | Schema compatibility check, test với bản cũ/mới |
| Dữ liệu đang tồn tại xử lý ra sao? | Migration, default/backfill hoặc cách giữ song song |
| Chất lượng dữ liệu có được bảo đảm? | Unit/integration/schema/data tests, negative tests |
| Phát hành và quay lui như thế nào? | Runbook, gate, thay đổi quyền, ảnh hưởng tới checkpoint/data |

## 5. Quản lý cấu hình như một phần của release

Với cùng một Spark job, chỉ cần trỏ nhầm output từ **dev.gold.sales** sang **prod.gold.sales** đã có thể gây sự cố lớn. Vì vậy cấu hình phải có chủ sở hữu, kiểm tra schema, version và khả năng truy vết.

### 5.1. Cấu hình phi bí mật và tham chiếu bí mật

Ví dụ **config/base.yml**:

~~~yaml
pipeline:
  name: orders_daily
  schedule: "0 2 * * *"
  timezone: "UTC"
  quality:
    max_invalid_record_rate: 0.005
    require_currency_allowed: true
  write_mode: merge
  input_contract_id: "orders.created"
  input_contract_version: "1.4.0"
~~~

Ví dụ **config/prod.yml**:

~~~yaml
environment: prod
source:
  table: "prod_bronze.orders"
target:
  table: "prod_gold.sales_daily"
runtime:
  worker_profile: "production-standard"
credentials:
  reference: "secret-ref://orders-analytics/prod"
~~~

Chuỗi **secret-ref://...** là tham chiếu logic minh họa, không phải bí mật và không phải giao thức chuẩn của mọi secret manager. Quy trình triển khai lấy secret bằng danh tính dịch vụ có quyền phù hợp; quyền và giá trị secret được quản lý ngoài repository.

### 5.2. Thứ tự nạp và kiểm tra cấu hình

Giả sử áp dụng **base → environment overlay → tham số được phép qua deploy**. Thứ tự này phải được mô tả và test để tránh một biến môi trường không được kiểm soát ghi đè **quality gate** hoặc đường đích. Không cho phép tham số từ người chạy job tùy ý chuyển target prod sang schema bất kỳ.

Cần validate tối thiểu:

- **Schema của config:** trường bắt buộc, kiểu, enum, timezone, ngưỡng hợp lệ.
- **Ranh giới môi trường:** namespace prod chỉ được chọn khi deploy vào prod bằng quyền được cấp.
- **Quy tắc an toàn:** không thể tắt chất lượng hoặc ghi đè retention bằng flag không được duyệt.
- **Dấu phiên bản:** ghi config revision hoặc checksum sau khi merge/resolve, đồng thời loại bỏ secret khỏi log.
- **Độ nhất quán:** cấu hình source, contract version và đích phù hợp nhau; không có hai nguồn chân lý mâu thuẫn.

**Runtime config drift** xảy ra khi người vận hành sửa lịch chạy, connection hoặc tham số trong UI nhưng không cập nhật Git. Cần phát hiện chênh lệch giữa **desired state** đã review và **actual deployed state**, sau đó đồng bộ qua quy trình kiểm soát. Không tự động ghi đè chỉnh sửa khẩn cấp khi chưa xác định lý do và mức ảnh hưởng.

## 6. Quản lý phiên bản schema và data contract

Schema là giao diện giữa producer và consumer. Một thay đổi nhỏ ở phía nguồn có thể phá toàn bộ pipeline nếu parser, dbt model, Spark job và dashboard cùng phụ thuộc vào trường đó.

### 6.1. Schema vật lý, hợp đồng và ngữ nghĩa

- **Schema vật lý:** tên trường, kiểu dữ liệu, cấu trúc lồng nhau và khả năng NULL.
- **Data contract:** có thể bổ sung khóa, miền giá trị, tính duy nhất, độ trễ, freshness, retention, owner và quy tắc thay đổi.
- **Ngữ nghĩa:** đơn vị đo, timezone, ý nghĩa trạng thái, cách tính doanh thu hoặc logic xử lý hoàn/huỷ.

Một thay đổi **giữ nguyên kiểu số** vẫn có thể phá hợp đồng: đổi **amount_minor** từ đơn vị nhỏ nhất thành đơn vị tiền chính mà không đổi tên. Máy kiểm tra kiểu dữ liệu có thể không phát hiện; review nghiệp vụ và test hợp đồng về ý nghĩa là cần thiết.

### 6.2. Các kiểu tương thích

Các thuật ngữ này mô tả năng lực đọc dữ liệu giữa **writer** và **reader** ở các phiên bản khác nhau:

| Khái niệm | Ý nghĩa tổng quát |
| --- | --- |
| **Backward compatibility** | Reader mới có thể xử lý dữ liệu do writer cũ tạo ra |
| **Forward compatibility** | Reader cũ có thể xử lý dữ liệu do writer mới tạo ra |
| **Full compatibility** | Có thể xử lý theo cả hai hướng được yêu cầu |

Quy tắc tương thích phụ thuộc **định dạng dữ liệu (Avro, Protobuf, JSON Schema...), registry, thiết lập compatibility mode và cách reader hoạt động**. “Thêm trường optional” **không mặc nhiên an toàn trong mọi hệ**; consumer có thể từ chối trường lạ, schema registry có thể áp quy tắc riêng hoặc code cũ có thể phụ thuộc việc trường không tồn tại.

Một ma trận đánh giá sơ bộ:

| Thay đổi | Nguy cơ | Điều cần xác minh |
| --- | --- | --- |
| Thêm **coupon_code** tùy chọn | Thường dễ tương thích hơn | Reader cũ bỏ qua trường mới? Reader mới chấp nhận dữ liệu cũ thiếu trường? |
| Xóa **customer_id** đang bắt buộc | Breaking | Parser, join, mô hình và downstream có còn dùng trường? |
| Đổi kiểu **amount_minor** từ long sang string | Nguy cơ phá hợp đồng | Quy tắc ép kiểu, format, test consumer và registry mode |
| Đổi tên **order_id** thành **purchase_id** | Breaking nếu không có giai đoạn chuyển tiếp | Mapping/alias song song và ngày ngừng tên cũ |
| Thêm giá trị **REFUNDED** vào enum trạng thái | Có thể breaking ở consumer dùng exhaustive match | Mã xử lý trạng thái chưa biết và hợp đồng enum |
| Đổi đơn vị, timezone hoặc nghĩa trường | Breaking về ngữ nghĩa dù schema không đổi | Contract nghiệp vụ, migration, backfill, xác nhận owner |

### 6.3. Chiến lược expand → migrate → contract

Ví dụ bảng hiện có **amount_minor**, muốn thay bằng **amount_minor_v2** do thay đổi nguồn dữ liệu:

1. **Expand:** công bố trường mới bên cạnh trường cũ, có tài liệu và cách tính. Producer và consumer kiểm thử đọc cả hai; các giá trị cũ vẫn giữ đúng ngữ nghĩa.
2. **Migrate:** cập nhật consumer từng bước, dual-read hoặc dual-write khi có thể, quan sát tỷ lệ còn sử dụng trường cũ; backfill có kiểm soát nếu cần.
3. **Contract:** chỉ xóa trường cũ khi các consumer đã xác nhận không còn phụ thuộc, đạt ngưỡng và qua thời hạn thông báo đã duyệt. Lưu dấu phiên bản và bằng chứng.

Trong thời kỳ dual-write, **không để hai giá trị bất nhất**. Phải có test kiểm tra tính tương đương hoặc quy tắc chuyển đổi theo đơn vị chính xác; nếu giá trị cùng nghĩa nhưng khác đơn vị, ghi rõ hàm biến đổi và kiểm thử miền dữ liệu biên.

~~~mermaid
flowchart LR
    A[v1: chỉ trường cũ] --> B[Expand: cũ + mới]
    B --> C[Migrate: consumer đọc trường mới]
    C --> D{Mọi consumer đã sẵn sàng?}
    D -- Chưa --> C
    D -- Có --> E[Contract: ngừng trường cũ]
    E --> F[v2: trường mới]
~~~

### 6.4. Version semantics và schema registry

Nếu dùng **major.minor.patch**, cần ghi quy ước thực tế:

- **Major:** thay đổi phá tương thích với consumer được hỗ trợ.
- **Minor:** chức năng/trường mới được chấp thuận là tương thích trong phạm vi định nghĩa.
- **Patch:** sửa tài liệu hoặc nội dung tương thích mà không đổi giao diện dữ liệu đã cam kết.

Đây là quy ước quản trị, không thay được compatibility test. Một registry có thể dùng **schema ID, subject, version số nguyên** thay cho semantic version. Hãy lưu cả định danh registry và version contract được duyệt, tránh cố quy đổi một-một khi hai cơ chế có nghĩa khác nhau.

Khi chạy streaming, schema của **message** còn phụ thuộc version tại lúc sự kiện được phát. Một pipeline có thể gặp nhiều schema ID trong cùng cửa sổ xử lý; reader cần được kiểm thử trên dữ liệu cũ/mới trong giai đoạn chuyển tiếp. Chỉ đọc schema “mới nhất” có thể khiến sự kiện lịch sử không được giải mã đúng.

## 7. Ví dụ phối hợp Git, dbt và Spark

### 7.1. dbt: model code và hợp đồng đầu ra

Ví dụ YAML khai báo một model có contract được enforce trong những phiên bản dbt và adapter hỗ trợ cơ chế này:

~~~yaml
version: 2

models:
  - name: fct_orders
    description: "Đơn hàng hợp lệ đã chuẩn hóa"
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: string
        data_tests:
          - not_null
          - unique
      - name: amount_minor
        data_type: bigint
        data_tests:
          - not_null
      - name: currency
        data_type: string
        data_tests:
          - not_null
~~~

Đặt **SQL model** và **file YAML** của model trong cùng PR, vì sửa logic trả về cột nhưng quên cập nhật contract sẽ tạo mismatch khi build. Test **unique** cũng cần đúng mức hạt: nếu mỗi **order_id** có nhiều sự kiện trạng thái, không thể áp unique trên bảng event mà chưa xác định một hàng đại diện cho mỗi đơn.

Các bài kiểm tra data quality và contract của dbt **không tự bảo vệ nguồn streaming**, không tự kiểm tra semantic của đơn vị tiền và không đảm bảo publish theo giao dịch. Nếu model được publish trước khi test chạy, consumer có thể đọc dữ liệu chưa được kiểm chứng. Thiết kế **candidate → test → promote** khi yêu cầu độ tin cậy cao, theo khả năng thực tế của warehouse.

### 7.2. Spark: schema tường minh và phiên bản nguồn

Ví dụ đọc JSON ở ingestion với schema đã được kiểm soát:

~~~python
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType, TimestampType
)

orders_schema = StructType([
    StructField("event_id", StringType(), False),
    StructField("order_id", StringType(), False),
    StructField("amount_minor", LongType(), False),
    StructField("currency", StringType(), False),
    StructField("occurred_at", TimestampType(), False),
    StructField("coupon_code", StringType(), True),  # Trường mới tùy chọn
])

raw = spark.read.schema(orders_schema).json(input_path)

# Schema khai báo không thay thế validation dữ liệu thực:
validated = raw.withColumn(
    "is_valid",
    F.col("event_id").isNotNull()
    & F.col("order_id").isNotNull()
    & F.col("amount_minor").isNotNull()
    & (F.col("amount_minor") >= 0)
    & F.col("currency").isin("VND", "USD")
)
~~~

Trong Spark, khai báo **nullable=False** là metadata trong schema và **không nên coi là bảo đảm mọi dữ liệu đọc từ nguồn đều đã đạt hợp đồng**. Tùy nguồn và chế độ parse, trường sai, thiếu hoặc không parse được có thể thành NULL hoặc bị xử lý theo cơ chế khác; cần kiểm tra fail/quarantine rõ ràng. Nếu dùng schema registry/serialized event, phải xác định cách giải mã và xác thực version trước khi tạo DataFrame.

Với Structured Streaming, kiểm tra cả:

- Schema evolution có được nguồn/sink và phiên bản Spark thực tế hỗ trợ không; trường mới có gây mất dữ liệu do parser bỏ qua không?
- Checkpoint/state cũ có tương thích với logic hoặc stateful operation mới không?
- Có cần triển khai job song song với checkpoint mới, dual-read/dual-write hoặc kế hoạch di chuyển state không?
- Replay từ offset lịch sử có còn giải mã được schema ID cũ không?

**Rollback mã không mặc nhiên rollback checkpoint hoặc trạng thái stream.** Không xóa checkpoint để “chạy lại từ đầu” nếu chưa đánh giá offset, deduplication, transaction của sink và nguy cơ phát bản ghi trùng.

### 7.3. Orchestrator: DAG và cấu hình run

DAG có thể sử dụng biến môi trường hoặc tham số runtime. Nên giữ **định nghĩa DAG trong Git**, ghim version của job được gọi và ghi:

- DAG ID, task ID, lịch chạy, timezone, dependency và retry policy.
- Job artifact version/digest, config revision, input contract/schema version.
- Data interval, logical date, run ID, trạng thái và đường dẫn log có kiểm soát.
- Dataset input/output, schema version, kết quả chất lượng và mã release.

**Đổi code DAG trong repo không bảo đảm worker đang chạy đã nhận cùng phiên bản**: hệ điều phối có cơ chế nạp/sync riêng và những run đang hoạt động có thể dùng code/artifact cũ. Phải xác minh deployed revision và lưu provenance ở từng run.

## 8. Kiểm thử trong CI/CD cho thay đổi mã, cấu hình và schema

Một pipeline CI hữu ích nên có các lớp kiểm tra:

| Giai đoạn | Kiểm tra | Lỗi muốn bắt sớm |
| --- | --- | --- |
| **Static** | Lint SQL/Python/YAML, format, import, secrets scan | Cú pháp sai, lộ credential |
| **Config validation** | Schema cấu hình, tên môi trường, ngưỡng, quyền override | Trỏ nhầm môi trường, ngưỡng vô hiệu |
| **Schema compatibility** | Diff schema/contract, backward/forward theo policy | Xóa/đổi trường phá consumer |
| **Unit test** | Hàm mapping, timezone, currency, NULL/edge cases | Logic biến đổi sai |
| **Integration test** | dbt compile/build trên môi trường thử, Spark với fixture nhỏ | Parser, join hoặc model mismatch |
| **Data quality test** | Uniqueness, freshness, giá trị, phân phối, đối soát | Dữ liệu sai dù job chạy thành công |
| **Lineage & privacy gate** | Nguồn/đích mới có owner, PII classification, consumer impact | Bỏ sót downstream hoặc quyền truy cập |
| **Deployment smoke test** | Job khởi động, quyền kết nối, input/output đúng, publish candidate | Lỗi cấu hình triển khai |

Không nhất thiết chạy toàn bộ Spark cluster cho mọi thay đổi nhỏ; dùng test nhanh trước, test tích hợp sâu theo rủi ro. Tuy nhiên với **thay đổi schema phá vỡ**, nhất thiết kiểm thử reader cũ/mới và consumer quan trọng trước khi phát hành.

### 8.1. Ma trận kiểm thử compatibility

Giả sử producer đang ở v1 và chuẩn bị phát v2:

| Reader | Dữ liệu writer v1 | Dữ liệu writer v2 |
| --- | --- | --- |
| **Consumer v1** | Baseline phải đạt | Kiểm tra forward compatibility |
| **Consumer v2** | Kiểm tra backward compatibility | Phiên bản mới phải đạt |

Đừng chỉ kiểm thử **v2 reader + v2 data**. Trong giai đoạn rolling deploy, consumer cũ có thể tiếp tục đọc dữ liệu mới và consumer mới có thể replay dữ liệu lịch sử.

### 8.2. Quality gate cho một PR

Một chính sách CI **minh họa**, dùng ngôn ngữ cấu hình trung lập để giải thích:

~~~yaml
quality_gates:
  on_pull_request:
    - validate_config_schema
    - lint_and_unit_tests
    - secret_scan
    - validate_contract_compatibility
    - run_dbt_compile_and_tests
    - run_spark_fixture_tests
    - require_data_owner_review_if_breaking
  on_release:
    - build_immutable_artifact
    - attach_git_commit_and_contract_version
    - run_environment_smoke_tests
    - verify_lineage_and_quality_before_publish
~~~

Đây **không phải cú pháp CI của GitHub Actions, GitLab hoặc một công cụ cụ thể**. Trong thực tế cần ánh xạ sang job, quyền chạy, môi trường và kết quả kiểm tra. Các job bắt buộc phải là **required checks** trong quy tắc merge; nếu chỉ chạy nhưng có thể bỏ qua kết quả, quality gate thiếu hiệu lực.

## 9. Triển khai, promotion và rollback

### 9.1. Build once, promote

Quy trình dễ kiểm chứng là tạo một artifact bất biến từ commit đã review rồi **promote chính artifact đó** qua các môi trường. Điều chỉnh cấu hình theo môi trường bằng cơ chế đã version và phê duyệt.

~~~text
Commit đã được review
   → CI + kiểm tra contract
   → artifact và digest bất biến
   → dev smoke test
   → staging: test trên dữ liệu giả lập / đã giảm nhạy cảm
   → production: deploy có gate
   → publish dữ liệu đã kiểm chứng
   → quan sát chất lượng + lineage + hiệu năng
~~~

Tạo bản build khác nhau cho staging và prod từ cùng tên tag nhưng không có digest kiểm chứng có thể khiến hai môi trường chạy hai artifact khác nhau. Lưu **artifact digest**, **configuration checksum**, **schema/contract version** và **deployed revision** trong release record.

### 9.2. Rollback mã khác rollback schema và dữ liệu

| Phần cần phục hồi | Có thể quay lại bằng cách nào? | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Code/job artifact** | Deploy lại artifact trước đó | Code cũ có đọc được schema/data mới không? |
| **Cấu hình** | Quay về config revision đã duyệt | Secret, nguồn/đích và permission đã đổi không? |
| **Schema** | Migration tương thích, alias hoặc restore có điều kiện | Cột đã xóa, writer mới và dữ liệu đã ghi có làm reader cũ lỗi không? |
| **Dữ liệu bảng** | Restore snapshot hoặc sửa/backfill phần bị ảnh hưởng | Có mất thay đổi hợp lệ sau snapshot, ảnh hưởng downstream/export không? |
| **Streaming state** | Phương án tương thích checkpoint/state, replay có kiểm soát | Mất offset, trùng bản ghi, state format thay đổi |

Do đó, thay đổi nguy cơ cao nên có **kế hoạch tiến/lùi** trước triển khai. Có trường hợp rollback không đủ an toàn, phải **roll forward** bằng bản sửa tương thích và dữ liệu hiệu chỉnh.

### 9.3. Sửa nóng production có kiểm soát

Nếu gặp sự cố khẩn cấp, nhóm có thể cần thao tác nhanh. Cần ghi lại **thay đổi đã áp dụng, thời điểm, người phê duyệt, trạng thái deployed thực tế**; sau đó hợp thức hóa qua commit/PR và đối soát drift. Không để một bản vá trong UI production trở thành cấu hình bí mật mà Git không biết.

## 10. Truy vết một kết quả đến đúng phiên bản tạo ra nó

Khi dashboard doanh thu sai, chỉ biết “pipeline daily đã chạy” là chưa đủ. Một bản ghi **run provenance** có thể tham chiếu:

~~~yaml
run:
  run_id: "orders-daily-20261216-0200"
  pipeline: orders_daily
  environment: prod
  release_id: orders-analytics-2.4.1
  git_commit: "a1b2c3d4"
  image_digest_ref: "release-manifest://orders-analytics-2.4.1"
  config_revision: "config-2026-12-16-01"
  schema_subject: "orders.created"
  schema_id: "registry-id-104"
  contract_version: "1.4.0"
  data_interval_start: "2026-12-15T00:00:00Z"
  data_interval_end: "2026-12-16T00:00:00Z"
  input_snapshot_ref: "snapshot://bronze.orders/2026-12-16"
  output_snapshot_ref: "snapshot://gold.sales_daily/2026-12-16"
  validation_result_ref: "quality-report://orders-daily/20261216-0200"
~~~

Các giá trị trên là ví dụ, không tương ứng với tài sản thực tế. Nếu job đọc nhiều bảng hoặc nhiều schema ID, provenance phải ghi **danh sách đầu vào** và các phiên bản thực tế. Với nguồn streaming, một run có thể đọc nhiều schema ID; không được ghi một ID giả định chỉ để đơn giản hóa.

Để **tái tạo kết quả**, cần xét thêm tính xác định của code, thứ tự/độ trễ sự kiện, UDF bên ngoài, timezone, tham số runtime và trạng thái dữ liệu tại lúc chạy. Ghim commit và image digest giúp tái tạo môi trường, nhưng **chưa bảo đảm tái lập kết quả bit-for-bit** nếu input hoặc logic có thành phần không xác định.

### 10.1. Liên kết với lineage

Ở mỗi lần triển khai, cập nhật catalog hoặc hệ lineage từ input/output thực tế và manifest của dbt/Spark. Khi một cột thay đổi:

- Truy ngược **producer và schema version** đã cung cấp cột.
- Truy xuôi **model, report, API, feature, export** đang phụ thuộc vào cột.
- Xác định **release và run** đã tạo ra dữ liệu có thể bị ảnh hưởng.
- Kiểm tra có consumer nào đang dùng **định nghĩa cũ** hoặc không thuộc vùng quan sát của công cụ lineage.

Lineage không tự chứng minh đầy đủ chỉ vì có graph. Đối với thay đổi quan trọng, cần đối chiếu với danh sách consumer do owner xác nhận.

## 11. Bài thực hành: thay đổi schema sự kiện đơn hàng

**Bối cảnh giả định:** Nhóm Data Engineering quản lý luồng **orders.created v1** trong production. Producer ghi sự kiện vào streaming; Spark đọc schema rồi ghi bronze/silver; dbt tổng hợp thành mart doanh thu; một dashboard đọc mart mỗi sáng. Mã, DAG và cấu hình của consumer nằm trong Git. Contract hiện tại có các trường:

| Trường | Kiểu/điều kiện | Ý nghĩa |
| --- | --- | --- |
| **event_id** | string, bắt buộc | Định danh duy nhất của sự kiện |
| **order_id** | string, bắt buộc | Mã đơn |
| **amount_minor** | long, bắt buộc, không âm | Giá trị tiền theo đơn vị nhỏ nhất |
| **currency** | string, bắt buộc, VND hoặc USD | Loại tiền |
| **occurred_at** | timestamp UTC, bắt buộc | Thời điểm phát sinh nghiệp vụ |

Các tình huống thay đổi độc lập, mỗi tình huống cần được đánh giá riêng:

1. **Thay đổi A:** producer đề xuất thêm **coupon_code** kiểu string, cho phép vắng mặt/null.
2. **Thay đổi B:** producer muốn đổi tên **amount_minor** thành **amount** và đồng thời đổi đơn vị từ **đơn vị nhỏ nhất** sang **đơn vị tiền chính**, không gửi trường cũ.
3. **Thay đổi C:** một kỹ sư sửa **config/prod.yml** để đổi **target** sang bảng mới, nhưng không cập nhật PR; sau đó chỉnh trực tiếp target trong UI của orchestrator.

Ràng buộc: reader v1 có thể từ chối trường lạ nếu cấu hình parser quá chặt; Spark job cũ yêu cầu **amount_minor**; dashboard đang dùng doanh thu từ mart; production chỉ được thay đổi qua PR đã review và release được ghi manifest. Trong bài tập, không có dữ liệu cá nhân thực hoặc môi trường live.

### Yêu cầu

1. Với thay đổi A, nêu điều kiện để có thể coi là tương thích. Thiết kế ma trận test reader v1/v2 với sự kiện writer v1/v2.
2. Với thay đổi B, phân tích **hai loại breaking change** xảy ra; viết kế hoạch **expand → migrate → contract** để producer và consumer chuyển phiên bản an toàn.
3. Với thay đổi C, mô tả vì sao đây là **configuration drift**, cần đối soát desired/actual state ra sao và những kiểm tra nào phải chạy trước khi áp dụng giá trị mới.
4. Lập danh sách tệp trong repository cần sửa cho thay đổi A/B, ngoài mã Spark.
5. Đề xuất **năm quality gate** cho PR thay đổi B, gồm ít nhất một test xác nhận reader cũ xử lý writer mới và một kiểm tra tác động downstream.
6. Giả sử release mới thất bại sau khi một phần dữ liệu đã được ghi vào silver. Vì sao **git revert** một commit chưa chắc đủ để phục hồi? Nêu thêm thao tác dữ liệu và bước xác minh cần thiết.
7. Đề xuất các trường cần lưu vào run provenance để một tuần sau điều tra được đúng phiên bản tạo ra mart.

### Gợi ý tự đối chiếu

**Câu 1.** A có thể tương thích **nếu** consumer cũ bỏ qua trường không biết và consumer mới chấp nhận event cũ không có **coupon_code**; schema registry và serializer/deserializer cũng cần chấp nhận thay đổi. Ma trận gồm bốn tổ hợp reader/writer v1/v2. Trường mới optional giúp giảm rủi ro nhưng **không đủ để tự kết luận**.

**Câu 2.** B đồng thời **đổi tên trường bắt buộc** và **đổi ngữ nghĩa/đơn vị**, nên vừa có rủi ro parser vừa có rủi ro tính sai doanh thu. Bổ sung **amount** song song **amount_minor** với quy tắc chuyển đổi được tài liệu hóa; cập nhật Spark/dbt và test số tiền theo currency; chuyển dần consumer; quan sát usage và chỉ bỏ trường cũ sau phê duyệt. Không ép kiểu hoặc tự nhân/chia mà thiếu thỏa thuận đơn vị và quy tắc làm tròn.

**Câu 3.** Giá trị prod thực tế đã lệch bản cấu hình được version trong Git. Cần ghi rõ deployed target, revision, thay đổi UI, người thao tác và tác động; review PR và cập nhật cấu hình chuẩn; validate namespace, quyền ghi, schema, partition và chất lượng trước promotion.

**Câu 4.** Tối thiểu gồm **contracts/schema**, **dbt models và tests**, **config version/contract reference**, **DAG hoặc deployment manifest nếu có thay đổi input/output**, **fixture/test integration**, **tài liệu migration và release note**.

**Câu 5.** Gồm schema compatibility matrix; unit/fixture test chuyển đơn vị và dữ liệu NULL/edge; dbt compile + contract/data tests; kiểm tra lineage và consumer phụ thuộc; smoke test staging với artifact đã ghim; có thể thêm kiểm tra PII/secret và quyền export.

**Câu 6.** Revert mã không xóa dữ liệu đã ghi, không tự phục hồi schema, checkpoint, offset hoặc bản export downstream. Cần xác định partition/snapshot bị ảnh hưởng, dừng publish, dùng transaction/snapshot hoặc backfill có kiểm soát, đối soát số lượng/tổng tiền và kiểm chứng consumer trước khi đóng sự cố.

**Câu 7.** Ghi run ID, data interval, môi trường, commit, release/artifact digest, config revision/checksum, schema ID và contract version, input/output snapshot hoặc offset, kết quả quality gate, job/DAG task và liên kết lineage.

## 12. Những sai lầm thường gặp

1. **Chỉ version code mà bỏ config:** job cùng commit có thể chạy với ngưỡng hoặc đích khác nhau. Cần giữ revision và resolved config được kiểm tra.
2. **Đưa secret hoặc dữ liệu production vào repo:** làm tăng phạm vi lộ lọt và gây khó khăn khi chia sẻ. Dùng secret manager và dữ liệu test tổng hợp.
3. **Sửa trực tiếp production mà không ghi về Git:** desired state và actual state lệch nhau, lần deploy sau có thể đảo ngược bản sửa. Cần audit và quy trình đồng bộ.
4. **Chỉ test producer mới với consumer mới:** bỏ qua thời gian rolling deploy và việc replay dữ liệu cũ. Kiểm tra cả bốn tổ hợp tương thích cần thiết.
5. **Xem thay đổi kiểu dữ liệu là toàn bộ thay đổi schema:** đổi nghĩa trường với cùng kiểu vẫn có thể phá báo cáo. Ghi ngữ nghĩa và test nghiệp vụ.
6. **Nghĩ optional field luôn tương thích:** reader strict, registry rule hoặc logic consumer có thể không chấp nhận. Kiểm tra theo codec và cài đặt thực tế.
7. **Rollback code nhưng quên dữ liệu:** bảng đã ghi, partition, export, checkpoint và consumer có thể đã nhận kết quả lỗi. Kế hoạch phục hồi cần bao phủ cả dữ liệu.
8. **Không ghim phụ thuộc và artifact:** cùng tag nhưng build sau có phiên bản thư viện khác. Lưu lockfile, digest và provenance của build.
9. **Coi commit đồng nghĩa phiên bản đang chạy:** orchestrator có thể chưa nạp mã mới, hoặc run đang dùng artifact trước. Theo dõi deployed revision từng môi trường và từng run.
10. **Bỏ review consumer khi thay đổi schema:** một dashboard hoặc API ngoài repository có thể phụ thuộc vào trường cũ. Kết hợp lineage, catalog và owner xác nhận.
11. **Đưa checkpoint streaming vào Git hoặc xóa tùy tiện:** checkpoint là trạng thái runtime, thay đổi thiếu kiểm soát có thể gây trùng/mất dữ liệu. Quản lý và di chuyển state riêng.
12. **Không biết test nào thật sự là required check:** CI đỏ nhưng vẫn merge được thì gate không có hiệu lực. Thiết lập quyền merge/deploy phù hợp với mức rủi ro.

## 13. Câu hỏi ôn tập

1. Một pipeline có cùng Git commit nhưng hai lần chạy cho kết quả khác nhau. Bạn cần thu thập thêm những version hoặc input nào trước khi kết luận có lỗi?
2. Vì sao schema registry version, semantic version của data contract và Git tag không nên bị coi là một giá trị duy nhất?
3. Trong tình huống nào việc thêm trường optional vẫn làm consumer bị lỗi?
4. Một kỹ sư sửa câu SQL trực tiếp trên warehouse UI nhưng không sửa repository. Làm sao phát hiện, ghi nhận và khôi phục sự nhất quán?
5. Để đổi tên và đổi đơn vị của trường tiền, cần những kiểm tra nào ngoài schema type check?
6. Làm sao truy từ một số liệu trên dashboard về release, run, input snapshot và contract phiên bản đã tạo ra nó?
7. Khi nào nên rollback artifact trước đó, khi nào phải roll forward bằng migration hoặc backfill?
8. Với Spark Structured Streaming, tại sao rollback commit có thể không giúp job đọc lại checkpoint cũ một cách an toàn?

**Ghi nhớ:** DataOps chỉ thật sự có khả năng tái tạo khi **mã pipeline, cấu hình, schema/contract, phụ thuộc và bản triển khai** cùng có lịch sử kiểm chứng được, được kiểm thử trước khi promote và gắn với mỗi lần chạy. Git là nền tảng cho mã và cấu hình, còn registry, artifact digest, snapshot dữ liệu, lineage và audit record hoàn thiện chuỗi bằng chứng để phát hành, điều tra và phục hồi pipeline an toàn.
