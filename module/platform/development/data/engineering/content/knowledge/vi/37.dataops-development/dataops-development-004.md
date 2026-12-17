# Tách cấu hình môi trường khỏi logic xử lý

## 1. Vấn đề trong phát triển và vận hành Data Engineering

Một pipeline dữ liệu thường đi qua ít nhất ba môi trường: **development (dev)** để phát triển, **staging** để kiểm thử tích hợp và **production (prod)** để phục vụ hoạt động thực tế. Cùng một phép biến đổi có thể đọc từ các bảng khác nhau, dùng tài khoản truy cập khác nhau, ghi vào các vùng lưu trữ khác nhau và chạy với lượng tài nguyên rất khác nhau. Nếu lập trình viên sửa trực tiếp tên database, mật khẩu, đường dẫn hoặc điều kiện nghiệp vụ trong mã mỗi khi chuyển môi trường, những rủi ro sau xuất hiện:

- Bản chạy dev vô tình đọc dữ liệu thật từ prod hoặc ghi đè bảng prod.
- Code đã kiểm thử ở staging không còn đúng nguyên dạng khi phát hành lên production.
- Secret nằm trong Git, log build hoặc notebook; việc đổi mật khẩu đòi hỏi sửa mã.
- Pipeline chạy đúng ở máy cá nhân nhưng lỗi vì dùng timezone, đường dẫn hoặc quyền truy cập khác.
- Khó xác định một lần chạy dùng **phiên bản logic** và **tập cấu hình** nào.
- Không biết lỗi xuất phát từ code, cấu hình, IAM, hạ tầng hay dữ liệu đầu vào.

**Tách cấu hình môi trường khỏi logic xử lý** là tổ chức hệ thống sao cho các quy tắc xử lý dữ liệu ổn định được viết và kiểm thử một lần, còn các tham số phụ thuộc môi trường được cung cấp qua cơ chế cấu hình có kiểm soát tại thời điểm triển khai/chạy. Mục tiêu thực tế là **cùng một artifact được promote qua dev → staging → prod**, có khả năng tái hiện, kiểm soát quyền và giảm sự khác biệt không cần thiết giữa các môi trường.

Bài học thuộc chương **Phát triển theo DataOps**, trong module `DATA_ENGINEERING`: thiết kế warehouse/lakehouse, pipeline batch hoặc streaming, kiểm tra chất lượng, điều phối, lineage và vận hành với dbt, Spark cùng hệ sinh thái DataOps.

Sau bài học, người học có thể:

1. Phân biệt logic nghiệp vụ, cấu hình môi trường, bí mật, cấu hình hạ tầng và trạng thái runtime.
2. Thiết kế cách nạp/kiểm tra cấu hình theo môi trường, tránh dùng nhầm nguồn hoặc đích.
3. Áp dụng cùng nguyên tắc cho Spark, dbt và orchestrator.
4. Đưa cấu hình vào GitOps/CI/CD, kiểm tra security, môi trường và dấu vết lần chạy.
5. Xử lý sai khác cấu hình và drift theo một quy trình vận hành có bằng chứng.

## 2. Phân biệt rõ những gì được phép thay đổi

Trước khi tạo file YAML hay biến môi trường, cần xác định **tham số nào thực sự là cấu hình**.

| Nhóm | Ví dụ | Cách quản lý đề xuất |
| --- | --- | --- |
| **Logic nghiệp vụ** | Đơn hàng `COMPLETED` được ghi nhận; `net_amount_vnd = gross_amount_vnd - discount_vnd`; grain một dòng/đơn | Mã nguồn, contract, review, unit test; thống nhất khi promote |
| **Cấu hình môi trường** | Database/schema, bucket, namespace, topic, endpoint, kích cỡ cụm, lịch kích hoạt | File profile có version hoặc manifest triển khai |
| **Secret/credential** | Password, token API, client secret, khóa riêng | Secret manager/workload identity, không đưa vào Git hoặc log |
| **Cấu hình hạ tầng** | Network, IAM role, bucket policy, cluster, KMS, Terraform module | Infrastructure as Code (IaC), review và policy-as-code |
| **Tham số nghiệp vụ có phê duyệt** | Mốc chốt kỳ báo cáo, timezone của sản phẩm dữ liệu, ngưỡng chống gian lận | Contract/config có owner và kiểm thử nghiệp vụ; không tự do đổi theo môi trường |
| **Trạng thái runtime** | Run ID, checkpoint, watermark, offset, thời điểm xử lý, schema snapshot | State store/checkpoint và metadata run, không xem là cấu hình tĩnh |

Không phải mọi giá trị có thể đặt trong file `config.yml` đều nên được xem là “cấu hình môi trường”. Nếu dev xử lý `COMPLETED` còn prod xử lý `PAID`, hai môi trường đã chạy **khác logic nghiệp vụ**. Trường hợp cố ý có phiên bản quy tắc mới cần được quản lý như một thay đổi contract/feature có kiểm soát, không âm thầm thay bằng biến môi trường.

### Một tiêu chí phân loại hữu ích

Hãy hỏi: “Nếu cùng một bản dữ liệu hợp lệ được đưa vào hai môi trường, **đầu ra nghiệp vụ kỳ vọng** có phải giống nhau không?” Nếu có, các khác biệt về cấu hình chỉ nên ảnh hưởng đến vị trí đọc/ghi, tài nguyên, lịch chạy hoặc tích hợp. Nếu đầu ra kỳ vọng khác, phải mô tả rõ khác biệt dữ liệu test hoặc thay đổi quy tắc; không dùng tên môi trường để che giấu khác biệt.

Ví dụ, staging có thể dùng dữ liệu giả lập được tổng hợp từ cùng contract, nên số dòng khác prod là bình thường; nhưng cách tính `net_amount_vnd` phải giữ nguyên.

## 3. Ví dụ xuyên suốt: pipeline xử lý đơn hàng

Giả định nhóm Data Engineering vận hành:

```text
PostgreSQL orders
    -> ingestion batch/CDC
    -> lakehouse raw.orders
    -> Spark làm sạch thành silver.orders_clean
    -> dbt tạo warehouse.mart.fct_orders
    -> dashboard doanh thu
```

Hợp đồng dữ liệu chung quy định:

- Chỉ giữ đơn hàng có trạng thái `COMPLETED`.
- `order_id` là khóa định danh duy nhất trong bảng snapshot; dữ liệu thay đổi theo thời gian cần quy tắc chọn bản cập nhật mới nhất.
- `completed_at` được biểu diễn theo UTC.
- `net_amount_vnd = gross_amount_vnd - discount_vnd` với dữ liệu hợp lệ; trong ví dụ này contract quy định `discount_vnd = null` có nghĩa **không có chiết khấu** và được thay bằng 0. Nếu nghiệp vụ coi null là “chưa biết”, tuyệt đối không tự áp dụng quy tắc đó.
- Đồng tiền là VND, kiểu tiền phải có độ chính xác thích hợp; không dùng số thực nhị phân để đối soát chính xác tiền tệ.

Bảng dưới minh họa các giá trị **khác nhau theo môi trường**. Mọi tên tài nguyên chỉ là ví dụ; cần đổi theo hệ triển khai thực tế.

| Thuộc tính | dev | staging | prod |
| --- | --- | --- | --- |
| Nguồn Spark | `dev_raw.orders` | `stg_raw.orders` | `prod_raw.orders` |
| Đích Spark | `dev_silver.orders_clean` | `stg_silver.orders_clean` | `prod_silver.orders_clean` |
| Object storage | `s3a://lake-dev/` | `s3a://lake-staging/` | `s3a://lake-prod/` |
| Checkpoint stream | `.../dev/orders/` | `.../staging/orders/` | `.../prod/orders/` |
| Workload identity | `role-orders-dev` | `role-orders-staging` | `role-orders-prod` |
| Tài nguyên Spark | Nhỏ, có hạn mức | Gần quy mô prod trong đợt thử | Theo SLA và tải thực |
| Lịch chạy | Thủ công | Thủ công/canary | Theo lịch đã duyệt |
| Dữ liệu nhạy cảm | Sinh giả lập hoặc đã ẩn danh | Bộ dữ liệu test được kiểm soát | Dữ liệu được phép xử lý theo policy |
| Logic tiền tệ | Giống nhau | Giống nhau | Giống nhau |

Đặc biệt, **dev/staging không có quyền ghi đích prod**, kể cả khi ai đó sửa nhầm đường dẫn trong config. Cấu hình là tuyến phòng vệ thứ nhất; IAM/network isolation mới là cơ chế thực thi bắt buộc.

## 4. Kiến trúc tách cấu hình theo DataOps

```mermaid
flowchart TB
    G["Git: code xử lý, tests, contract"] --> B["Build một artifact có định danh bất biến"]
    C["Git: config không chứa secret theo môi trường"] --> V["Validate schema, policy, diff"]
    I["IaC: IAM, network, compute, storage"] --> V
    S["Secret manager / workload identity"] --> R["Runtime của môi trường đã chọn"]
    B --> D["CD: dev → staging → prod"]
    V --> D
    D --> R
    R --> E["Spark / dbt / orchestrator"]
    E --> W["Warehouse / lakehouse theo môi trường"]
    E --> O["Run metadata: code SHA, config revision, env, quality"]
    O --> A["Observability, audit, lineage và rollback"]
```

Một thiết kế tốt có các nguyên tắc:

1. **Build once, deploy many:** cùng mã và dependency đã đóng gói được triển khai qua các môi trường. Nếu build lại ở từng môi trường, phải chứng minh artifact có thể tái lập tương đương.
2. **Config là dữ liệu đầu vào được kiểm tra:** có schema, kiểu, giá trị hợp lệ, environment tag, nguồn chuẩn và phiên bản; thiếu key quan trọng thì dừng trước khi xử lý.
3. **Secret được nạp tại thời điểm chạy:** thông qua identity và secret backend được quản lý; tránh chèn giá trị secret vào file artifact.
4. **Tách quyền và tài nguyên:** mỗi môi trường có danh tính thực thi, namespace, bucket/topic/checkpoint và permission độc lập.
5. **Quan sát được cấu hình hiệu lực:** mỗi run ghi lại version code, config revision và các trường không nhạy cảm đã được chuẩn hóa; không log password/token.
6. **Có đường hồi phục:** biết phiên bản code/config gần nhất đạt yêu cầu, rollback có kiểm soát và không làm hỏng trạng thái dữ liệu.

### Phân lớp cấu hình

Có thể chia thành các lớp:

```text
[Hợp đồng, logic chung trong Git]
          +
[Cấu hình mặc định không nhạy cảm được duyệt]
          +
[Profile môi trường: dev / staging / prod]
          +
[Manifest phiên bản triển khai và resource limits]
          +
[Secret/identity được cấp tại runtime]
          =
[Effective configuration của một run]
```

Không nhất thiết cho phép override mọi lớp. Một thứ tự ưu tiên dễ hiểu là **mặc định đã duyệt → profile môi trường → override triển khai nằm trong allowlist**. Secret không nên cạnh tranh với file thường để quyết định giá trị nào “thắng”. Nếu có hai giá trị cho cùng key, bộ nạp cần quy tắc rõ và log lý do thay đổi; với key nhạy cảm như đích prod, nên **cấm override tùy tiện**.

## 5. Tổ chức repository và phiên bản cấu hình

Cấu trúc dưới đây là **một ví dụ thiết kế**, không phải yêu cầu tạo thêm file trong bài học:

```text
orders-data-platform/
├── src/
│   ├── jobs/orders_clean.py        # Spark logic
│   └── config_loader.py            # kiểm tra config
├── dbt/
│   ├── models/                      # SQL và contract chung
│   └── profiles.yml.example        # template, không có secret
├── config/
│   ├── base.yml                    # quy tắc chung, key có schema
│   ├── dev.yml                     # endpoint/namespace dev
│   ├── staging.yml                 # endpoint/namespace staging
│   └── prod.yml                    # endpoint/namespace prod
├── deploy/
│   ├── dev/                         # IaC và manifest
│   ├── staging/
│   └── prod/
├── tests/
│   ├── unit/
│   ├── contracts/
│   └── integration/
└── .github/workflows/              # CI/CD minh họa
```

Nội dung config **không chứa secret** có thể quản lý bằng Git, pull request và code review. Mỗi lần phát hành cần gắn được `code_sha`, `config_sha`, `artifact_digest` và tên môi trường. Nếu cấu hình nằm ở một repository khác, cần ghi commit hoặc version chính xác của repository đó.

Không dùng `config-prod-final-v2.yml` làm cơ chế versioning. Git và release manifest cung cấp lịch sử có kiểm chứng; tên file nên ổn định.

## 6. Khai báo cấu hình không chứa secret

### 6.1. Base config chứa quy tắc chung

```yaml
# config/base.yml — tất cả giá trị là ví dụ học tập
schema_version: 1
business:
  status_completed: COMPLETED
  timezone: UTC
  currency: VND
  null_discount_means_zero: true
quality:
  require_unique_order_id: true
  require_nonnegative_net_amount: true
  required_columns:
    - order_id
    - completed_at
    - gross_amount_vnd
    - discount_vnd
```

File `base.yml` không khai báo database hoặc mật khẩu. Các trường `business` là mô tả contract cố định; không được override theo dev/staging/prod. Khi thay quy tắc nghiệp vụ, cập nhật phiên bản contract, tests và code review thay vì chỉ đổi profile.

### 6.2. Profile dev

```yaml
# config/dev.yml
environment: dev
io:
  source_table: dev_raw.orders
  target_table: dev_silver.orders_clean
  checkpoint_uri: s3a://lake-dev/checkpoints/orders
runtime:
  shuffle_partitions: 8
  max_parallel_jobs: 1
  schedule_enabled: false
```

### 6.3. Profile staging

```yaml
# config/staging.yml
environment: staging
io:
  source_table: stg_raw.orders
  target_table: stg_silver.orders_clean
  checkpoint_uri: s3a://lake-staging/checkpoints/orders
runtime:
  shuffle_partitions: 32
  max_parallel_jobs: 2
  schedule_enabled: false
```

### 6.4. Profile production

```yaml
# config/prod.yml
environment: prod
io:
  source_table: prod_raw.orders
  target_table: prod_silver.orders_clean
  checkpoint_uri: s3a://lake-prod/checkpoints/orders
runtime:
  shuffle_partitions: 128
  max_parallel_jobs: 8
  schedule_enabled: true
```

Các con số `shuffle_partitions` và `max_parallel_jobs` chỉ là ví dụ; cần tinh chỉnh theo tải và hạn mức. Lịch chạy `schedule_enabled` được phép khác môi trường, nhưng **định nghĩa thời gian và freshness SLO của sản phẩm** phải được quản lý rõ, tránh việc staging tình cờ bỏ qua kiểm tra SLA quan trọng.

Không đưa biến `password`, `token`, `private_key`, `dsn` kèm credential vào các profile này. Chỉ lưu **tên tham chiếu** tới secret backend nếu cần, và giới hạn việc thay tùy ý các tham chiếu nhạy cảm.

### 6.5. Bản hợp đồng schema cấu hình

Một profile phải có đủ các key được yêu cầu; bỏ sót hoặc gõ sai `target_table` không nên khiến hệ thống quay về giá trị mặc định production. Một bản specification nội bộ nên kiểm tra:

| Key | Kiểu | Ràng buộc |
| --- | --- | --- |
| `schema_version` | Integer | Phiên bản parser hỗ trợ |
| `environment` | Enum | `dev`, `staging`, `prod` |
| `io.source_table` | Identifier | Thuộc namespace của environment |
| `io.target_table` | Identifier | Thuộc namespace của environment, không trùng nguồn |
| `io.checkpoint_uri` | URI | Prefix riêng của environment, không chia sẻ state streaming |
| `runtime.shuffle_partitions` | Integer | Dương và có giới hạn hợp lý |
| `runtime.max_parallel_jobs` | Integer | Dương và không vượt hạn mức |
| `runtime.schedule_enabled` | Boolean | Giá trị true/false, không thay bằng chuỗi `"false"` |

Đối với đường dẫn `s3a://...`, tính tương thích phụ thuộc connector Hadoop/S3 và cấu hình cluster Spark. Trên nền tảng khác có thể dùng `abfss://` hay `gs://`; **định dạng URI cần được chọn theo hạ tầng**, không để logic biến đổi phải sửa mỗi khi thay cloud.

## 7. Nạp cấu hình có kiểm tra và phát hiện nhầm môi trường

Ví dụ sau dùng Python cùng thư viện **PyYAML** (phải được khai báo dependency và cố định version trong artifact triển khai). Bộ nạp minh họa không nhận tên file config tùy ý từ người dùng; nó chỉ chọn một trong ba profile đã duyệt theo `DATA_ENV`. Các kiểm tra quan trọng là environment tag, khóa bắt buộc, kiểu, định danh bảng và checkpoint tương ứng.

```python
# src/config_loader.py — minh họa, yêu cầu PyYAML
import os
import re
from pathlib import Path

import yaml

VALID_ENVS = {"dev", "staging", "prod"}
NAMESPACES = {
    "dev": ("dev_raw.", "dev_silver.", "s3a://lake-dev/"),
    "staging": ("stg_raw.", "stg_silver.", "s3a://lake-staging/"),
    "prod": ("prod_raw.", "prod_silver.", "s3a://lake-prod/"),
}
TABLE_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$")


def read_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        result = yaml.safe_load(stream)
    if not isinstance(result, dict):
        raise ValueError(f"Config không phải mapping: {path.name}")
    return result


def positive_int(value, field: str) -> int:
    # bool là subclass của int trong Python; phải loại rõ.
    if type(value) is not int or value <= 0:
        raise ValueError(f"{field} phải là số nguyên dương")
    return value


def load_config() -> dict:
    env = os.environ.get("DATA_ENV")
    if env not in VALID_ENVS:
        raise ValueError("DATA_ENV phải là dev, staging hoặc prod")

    root = Path(__file__).resolve().parents[1] / "config"
    base = read_yaml(root / "base.yml")
    profile = read_yaml(root / f"{env}.yml")

    if set(base) != {"schema_version", "business", "quality"}:
        raise ValueError("Base config có khóa thiếu hoặc ngoài schema")
    if base["schema_version"] != 1:
        raise ValueError("Phiên bản schema không được hỗ trợ")
    if set(profile) != {"environment", "io", "runtime"}:
        raise ValueError("Profile có khóa thiếu hoặc ngoài schema")
    if profile["environment"] != env:
        raise ValueError("Profile không khớp môi trường đã triển khai")

    io = profile["io"]
    runtime = profile["runtime"]
    if set(io) != {"source_table", "target_table", "checkpoint_uri"}:
        raise ValueError("Profile io không hợp lệ")
    if set(runtime) != {
        "shuffle_partitions", "max_parallel_jobs", "schedule_enabled"
    }:
        raise ValueError("Profile runtime không hợp lệ")

    src_prefix, dst_prefix, checkpoint_prefix = NAMESPACES[env]
    src = io["source_table"]
    dst = io["target_table"]
    if not all(isinstance(name, str) and TABLE_ID.fullmatch(name)
               for name in (src, dst)):
        raise ValueError("Tên bảng không hợp lệ")
    if not src.startswith(src_prefix) or not dst.startswith(dst_prefix):
        raise ValueError("Nguồn hoặc đích không thuộc môi trường hiện tại")
    if not isinstance(io["checkpoint_uri"], str) or not (
        io["checkpoint_uri"].startswith(checkpoint_prefix)
    ):
        raise ValueError("Checkpoint không thuộc môi trường hiện tại")

    positive_int(runtime["shuffle_partitions"], "shuffle_partitions")
    positive_int(runtime["max_parallel_jobs"], "max_parallel_jobs")
    if type(runtime["schedule_enabled"]) is not bool:
        raise ValueError("schedule_enabled phải là boolean")

    # Logic/contract không lấy từ profile môi trường.
    return {"environment": env, **base, **profile}
```

Đây là ví dụ minh họa **cách tách trách nhiệm**, chưa phải schema validator đầy đủ cho production. Vì code trả về từ điển có chứa `business`/`quality`, nên trong hệ thực tế cần kiểm tra sâu các khóa, kiểu và giá trị của hai cấu trúc này (chẳng hạn bằng JSON Schema/Pydantic hoặc validator được tổ chức chấp nhận), cũng như giới hạn tài nguyên và chống khai báo đường dẫn bất thường.

Điểm mạnh của ví dụ: nếu `DATA_ENV=staging` nhưng file staging khai báo `target_table: prod_silver.orders_clean`, chương trình **fail trước khi đọc/ghi dữ liệu**. Tuy nhiên, kiểm tra chuỗi tên bảng chỉ là phòng vệ ở tầng ứng dụng. Quyền hạ tầng **phải** chặn tài khoản staging ghi vào prod ngay cả khi validator bị bỏ qua.

### Nguyên tắc mặc định

- Thiếu `DATA_ENV` thì lỗi, không mặc định `prod` hoặc `dev` tùy tiện.
- Key bắt buộc thiếu thì lỗi; không dùng silent fallback cho bucket/schema/role.
- Giá trị enum, boolean, số và URI phải được kiểm tra đúng kiểu.
- Cấm profile thay quy tắc `business` ở base.
- Không cho runtime nhập tùy ý tên file ở filesystem hoặc URL chưa được duyệt.
- Ghi `config_schema_version`, `DATA_ENV`, commit cấu hình và kết quả validation vào metadata run.

## 8. Giữ logic Spark độc lập với nơi đọc/ghi

Một thiết kế dễ kiểm thử là dùng hàm biến đổi nhận DataFrame và trả DataFrame, không tự đọc biến môi trường, không truy cập secret hoặc tự quyết định bucket. Input/output và hiệu năng do lớp chạy job quyết định.

```python
# src/jobs/orders_clean.py
from pyspark.sql import functions as F


def transform_orders(orders_df):
    # Theo contract ví dụ: discount_vnd null có nghĩa không giảm giá.
    return (
        orders_df
        .filter(F.col("status") == F.lit("COMPLETED"))
        .select(
            F.col("order_id"),
            F.col("completed_at"),
            (
                F.col("gross_amount_vnd")
                - F.coalesce(F.col("discount_vnd"), F.lit(0))
            ).cast("decimal(18,2)").alias("net_amount_vnd"),
        )
    )


def prepare_batch(spark, cfg):
    spark.conf.set(
        "spark.sql.shuffle.partitions",
        cfg["runtime"]["shuffle_partitions"]
    )
    raw = spark.table(cfg["io"]["source_table"])
    result = transform_orders(raw)
    # Kiểm tra dữ liệu và khóa trước khi giao writer xuất bản.
    return result
```

**Điều kiện sử dụng:** dữ liệu đầu vào đã tuân thủ contract về kiểu số tiền và `completed_at`, được adapter nguồn chuẩn hóa thành timestamp UTC. Với Spark, giá trị timestamp và session timezone cần được định nghĩa và kiểm thử nhất quán trước khi gọi hàm này. Không chuyển múi giờ thêm lần nữa trên giá trị vốn đã biểu diễn thời điểm UTC. Trong sản xuất, hãy thiết kế adapter chuẩn hóa timestamp theo kiểu nguồn thực tế và kiểm thử các trường hợp lệch múi giờ/giờ tiết kiệm ánh sáng (DST). **Quy tắc timezone xuất phát từ contract**, không đổi theo tên môi trường.

### Phân chia trách nhiệm trong Spark

| Thành phần | Trách nhiệm |
| --- | --- |
| `transform_orders(df)` | Lọc trạng thái, tính tiền, chọn cột theo contract |
| `source_adapter` | Ánh xạ nguồn cụ thể, kiểu dữ liệu và timestamp chuẩn |
| `config_loader` | Chọn/kiểm tra profile, chuẩn hóa giá trị cấu hình |
| `writer` | Ghi đích theo chính sách idempotency và schema hợp đồng |
| Orchestrator | Lên lịch, retry, SLA, run ID, backfill |
| Observability | Data tests, freshness, lineage, số hàng và cảnh báo |

Không tự coi `mode("append")` là idempotent. Batch retry dễ ghi trùng. Với bảng snapshot theo `order_id`, writer có thể dùng `MERGE` hoặc thay partition một cách có kiểm soát tùy engine/format; phải xử lý bản ghi nhiều phiên bản, dữ liệu đến muộn và transactional semantics.

Ở streaming, **checkpoint path, consumer group, tên sink và state store phải tách theo môi trường**. Chia sẻ checkpoint giữa dev/prod có thể gây nhận nhầm offset hoặc phá trạng thái. Việc đổi checkpoint cho cùng production job cũng không được thực hiện như một override vô hại; đó có thể là migration state, cần kế hoạch riêng.

### Unit test cho logic không cần hạ tầng production

Có thể dùng tập dữ liệu tổng hợp:

| `order_id` | `status` | `gross_amount_vnd` | `discount_vnd` | Kết quả kỳ vọng |
| --- | --- | --- | --- | --- |
| A01 | COMPLETED | 120000.00 | 20000.00 | 100000.00 |
| A02 | COMPLETED | 80000.00 | 0.00 | 80000.00 |
| A03 | CANCELED | 50000.00 | 0.00 | Bị loại |
| A04 | COMPLETED | 200000.00 | 50000.00 | 150000.00 |

Kết quả gồm **3 đơn hoàn tất**, tổng `net_amount_vnd = 330000.00 VND`. Hai môi trường chạy cùng hàm `transform_orders` trên cùng dữ liệu kiểm thử đã chuẩn hóa phải cho cùng kết quả; nếu khác, cần điều tra version thư viện, session timezone, schema, decimal precision hoặc config làm thay đổi logic.

## 9. dbt: cùng model SQL, khác target kết nối

Với dbt, cần tránh hard-code `prod_warehouse`, `dev_schema` hay credentials vào file model. Sử dụng `source()` và `ref()` để biểu diễn dependency logic, còn kết nối/namespace được khai báo qua **profile** hoặc cấu hình triển khai.

### Model phụ thuộc nguồn logic

```sql
-- models/marts/fct_orders.sql
SELECT
    order_id,
    completed_at,
    net_amount_vnd
FROM {{ ref('orders_clean') }}
```

Dòng `ref('orders_clean')` là quan hệ logic đến model dbt trong project. dbt sẽ xác định database/schema thực tế từ cấu hình target và các quy tắc generate schema được áp dụng. Nếu `orders_clean` do Spark tạo ở ngoài dbt, cần khai báo nó như **source** và gọi `source('silver', 'orders_clean')` thay vì dùng `ref()` cho model không tồn tại trong project. Không nên “tạo ref giả” chỉ để SQL biên dịch.

Ví dụ khai báo source độc lập môi trường:

```yaml
# models/sources.yml
version: 2

sources:
  - name: silver
    database: "{{ env_var('DBT_SOURCE_DATABASE') }}"
    schema: "{{ env_var('DBT_SOURCE_SCHEMA') }}"
    tables:
      - name: orders_clean
        description: "Đơn hàng đã chuẩn hóa do Spark xuất bản."
```

Khi đó model SQL đọc bằng `{{ source('silver', 'orders_clean') }}`, không cần if/else theo `target.name` để thay business filter.

### Profile mẫu sử dụng biến môi trường

```yaml
# profiles.yml — minh họa cho dbt-postgres adapter
analytics:
  target: deployed
  outputs:
    deployed:
      type: postgres
      host: "{{ env_var('DBT_HOST') }}"
      port: 5432
      user: "{{ env_var('DBT_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PASSWORD') }}"
      dbname: "{{ env_var('DBT_DATABASE') }}"
      schema: "{{ env_var('DBT_SCHEMA') }}"
      threads: 4
```

Cùng một profile template có thể chạy trên dev/staging/prod khi deployment inject **bộ biến môi trường và identity tương ứng**. Ví dụ minh họa dùng adapter PostgreSQL; BigQuery, Snowflake, Databricks, Redshift và các adapter khác có cấu trúc profile riêng. Cần theo đúng schema và cách xác thực của adapter thực tế.

Biến có tiền tố `DBT_ENV_SECRET_` là cơ chế hỗ trợ bảo vệ secret của dbt trong các ngữ cảnh cho phép (đặc biệt profiles/packages); **không** sử dụng secret trong model SQL và không xem cơ chế che log của dbt là đủ để bảo vệ credential khỏi mọi tiến trình trên máy chạy. Ưu tiên workload identity/secret backend thích hợp nếu platform hỗ trợ.

**Lưu ý quan trọng về nguồn dữ liệu:** trong ví dụ pipeline trước, `orders_clean` là sản phẩm do Spark xuất bản. Vì vậy, file model hoàn chỉnh nên dùng:

```sql
-- models/marts/fct_orders.sql (phiên bản phù hợp với Spark source)
SELECT
    order_id,
    completed_at,
    net_amount_vnd
FROM {{ source('silver', 'orders_clean') }}
```

Khi chuyển target, dbt chỉ thay thông tin kết nối và namespace theo deployment, không sửa model SQL. Model vẫn cần tests, contract, data quality và quyền tương ứng với target.

### Các điểm dễ nhầm của dbt

- `profiles.yml` chứa thông tin kết nối, `dbt_project.yml` quản lý project/materialization; chúng phục vụ vai trò khác nhau.
- `target.name` hữu ích cho lựa chọn cấu hình có kiểm soát, nhưng dùng nó để đổi cách tính KPI làm môi trường không còn tương đương.
- Với dbt mặc định, custom schema thường được ghép với target schema. Vì vậy cần xác minh tên schema thực tế sau `dbt compile`, thay vì giả định `+schema: marts` luôn ghi đúng `marts`.
- Giới hạn quyền database user của từng môi trường; một sai sót cấu hình không nên đủ để sửa đối tượng prod.
- CI có thể chạy `dbt parse`, `dbt compile`, `dbt build` hoặc state-based selection tùy mục tiêu và hạ tầng; cần phân biệt kiểm tra cấu trúc với kiểm thử trên dữ liệu thực.

## 10. Orchestrator: tách lịch chạy, connection và run context

Orchestrator như Airflow có nhiệm vụ lập lịch, quản lý dependency, retry, backfill và quan sát job. Các tham số sau có thể khác môi trường:

| Thuộc tính | dev/staging | prod |
| --- | --- | --- |
| Lịch | Tắt hoặc chạy theo thử nghiệm | Theo lịch đã duyệt |
| Connection | Identity và endpoint test | Identity production |
| Retry/resource | Hạn mức nhỏ, thử lỗi có kiểm soát | Phù hợp SLA |
| Alert routing | Nhóm phát triển/test | On-call, kênh sự cố |
| Dataset input/output | Namespace riêng | Namespace production |
| Run state | DB state/checkpoint riêng | Nhà quản trị state chính thức |

Nhưng cấu trúc DAG/job dependency phải được quản lý cùng mã nguồn. Không nên copy ba phiên bản DAG `orders_dev.py`, `orders_stg.py`, `orders_prod.py` rồi sửa logic độc lập. Có thể dùng một factory/definition tạo DAG hoặc một package job chung với deployment profile, miễn đảm bảo **không tạo tác dụng phụ khi parser/scheduler tải DAG**.

### Ví dụ manifest triển khai orchestrator (mang tính minh họa)

```yaml
# deploy/prod/orders-pipeline.yml — schema nội bộ
environment: prod
job_name: orders_clean
artifact_digest: sha256:<digest-duoc-ghi-nhan-tu-build>
schedule: "0 * * * *"
runtime_profile: config/prod.yml
workload_identity: role-orders-prod
connection_refs:
  source: secret://orders/prod/source
  warehouse: secret://orders/prod/warehouse
alert_route: data-platform-oncall
```

Các trường `runtime_profile`, `connection_refs` và `artifact_digest` cần cơ chế deploy có khả năng diễn giải; đây **không phải schema YAML chuẩn của Airflow**. Các URI `secret://...` là tham chiếu giả lập, không phải một backend secret mặc định.

Airflow Connections/Variables hoặc secret backend có thể cấp endpoint và credential, nhưng phải dùng đúng cơ chế của phiên bản Airflow được vận hành. Không nên gọi API secret trong giai đoạn import DAG nếu có thể khiến scheduler chậm hoặc mất ổn định; giải quyết các giá trị cần runtime trong quá trình task thực thi khi thích hợp.

**Backfill** là quyết định vận hành độc lập: cấu hình dev/staging không được phép chỉ định backfill production. Với pipeline có partition, nên truyền mốc xử lý do orchestrator quản lý và kiểm tra tính idempotent thay vì dùng tùy tiện `datetime.now()` trong business logic.

## 11. Secret, identity và ranh giới bảo mật

Nguyên tắc tách cấu hình **không có nghĩa** đem secret sang file YAML khác rồi commit vào Git.

| Cơ chế | Dùng cho | Nguy cơ cần quản lý |
| --- | --- | --- |
| Biến môi trường không nhạy cảm | Tên môi trường, schema logic, hạn mức tài nguyên | Override thiếu kiểm soát, thiếu validation |
| Biến môi trường chứa secret | Tương thích với nhiều ứng dụng | Có thể lộ qua process dump, debug, CI log và phân quyền máy chủ |
| Secret manager | Lưu và cấp secret, audit, rotation | IAM, network, phiên bản/expiry và lỗi lấy secret |
| Workload identity/role ngắn hạn | Truy cập storage/warehouse/cloud service không hard-code password | Trust policy, scope, TTL, khả năng bị assume-role sai |
| KMS/encryption | Mã hóa dữ liệu và secret | Phân quyền khóa, quy trình rotate và phục hồi |

Ưu tiên cơ chế danh tính ngắn hạn hoặc secret backend thay vì password tĩnh khi khả thi. Nếu dùng biến môi trường cho `DBT_ENV_SECRET_PASSWORD`, giá trị phải được CI/CD hoặc runtime inject từ secret backend theo quyền tối thiểu và không xuất ra log/artifact.

### Bảo vệ khỏi nhầm môi trường

Nên có ít nhất ba lớp:

1. **Validation:** `DATA_ENV=staging` chỉ được tham chiếu `stg_*` và `lake-staging`.
2. **Identity/IAM:** service principal staging không có quyền đọc/ghi sản phẩm production ngoài những tình huống được phê duyệt riêng.
3. **Network/tài nguyên:** tài khoản cloud, bucket, network, database/schema, KMS và endpoint production được cô lập phù hợp.

Với PII, dev nên dùng dữ liệu tổng hợp/ẩn danh theo quy trình đã phê duyệt; không coi một bảng tên `dev_customers` là an toàn nếu dữ liệu thật đã được copy vào đó.

Một override `--target=prod` không thể là cách đơn giản để người dùng cá nhân chuyển một job dev vào production. Mọi thay đổi prod cần đi qua deployment identity, phê duyệt và audit log của pipeline phát hành.

## 12. CI/CD: build một lần, promote qua các môi trường

```mermaid
flowchart TD
    PR["Pull request: code + config diff"] --> UT["Lint, unit tests, kiểm tra schema config"]
    UT --> POL["Policy: namespace, IAM refs, secret scan"]
    POL --> BUILD["Build artifact bất biến + digest"]
    BUILD --> DEV["Deploy dev + integration tests"]
    DEV --> STG["Deploy staging + contract/data tests"]
    STG --> GATE{"Chấp thuận phát hành?"}
    GATE -- "Không" --> FIX["Sửa, tạo release mới"]
    FIX --> PR
    GATE -- "Có" --> PROD["Deploy prod với profile prod"]
    PROD --> VERIFY["Kiểm tra run, config, lineage, quality"]
    VERIFY --> ROLLBACK{"Đạt SLO và kiểm thử?"}
    ROLLBACK -- "Không" --> RB["Rollback/khắc phục có kiểm soát"]
    ROLLBACK -- "Có" --> DONE["Đánh dấu release khỏe"]
```

Ở mỗi bước, phải biết artifact digest và config revision được dùng. Không thay code trong artifact giữa staging và prod. Khi cần sửa giá trị `shuffle_partitions` production, cập nhật config qua PR, xác minh diff, review và phát hành như một thay đổi cấu hình có traceability.

### Ma trận kiểm tra

| Mức kiểm tra | Chứng minh điều gì? | Ví dụ |
| --- | --- | --- |
| **Static config schema** | Mọi profile có key và kiểu hợp lệ | `schedule_enabled` là boolean; không thiếu `target_table` |
| **Cross-environment guard** | Không có nguồn/đích/checkpoint trộn môi trường | Staging không tham chiếu `prod_silver` |
| **Secret scan** | Không đưa credential rõ ràng vào Git/artifact | Không có token/password thật trong config |
| **Unit tests** | Logic nghiệp vụ độc lập hạ tầng | 3 đơn hoàn tất → tổng 330000 VND với dữ liệu mẫu |
| **Integration tests** | Kết nối, quyền và format đúng môi trường | Spark đọc/ghi staging qua identity staging |
| **Contract/data quality** | Schema, grain, khóa và định nghĩa nghiệp vụ đúng | Unique `order_id`; `net_amount_vnd >= 0` nếu contract yêu cầu |
| **Deployment policy** | Chỉ release được duyệt mới vào prod | Artifact digest, config SHA, approval |
| **Post-deploy smoke** | Bản đã chạy thực sự đúng target và không làm hỏng dữ liệu | Kiểm tra bảng đích, freshness, lineage và job result |
| **Drift detection** | Hạ tầng/config runtime còn khớp khai báo | So IAM, bucket policy, config của cluster |
| **Rollback rehearsal** | Có thể trở lại release trước một cách an toàn | Thử trên staging, kể cả migration schema/state |

Điểm cần phân biệt: **CI pass không đồng nghĩa prod được cấu hình đúng**. Sau deployment cần đọc lại cấu hình hiệu lực và tài nguyên thực tế; quan sát run ID, namespace, role, schema, job status và kết quả data tests.

## 13. Theo dõi configuration drift và thay đổi khẩn cấp

**Configuration drift** xảy ra khi trạng thái thực của hệ thống khác với trạng thái mong muốn đã khai báo. Ví dụ:

- Một người sửa trực tiếp quyền bucket bằng console nhưng không cập nhật IaC.
- Tại production, biến `DBT_SCHEMA` bị thay bằng `analytics_test` mà không có PR.
- Spark cluster nâng phiên bản connector khiến cùng một cấu hình đọc dữ liệu khác đi.
- Một job chạy bằng service account không còn được quản lý theo release manifest.
- Lịch Airflow bị tắt trên UI, trong khi YAML Git vẫn ghi `schedule_enabled: true`.

Muốn phát hiện drift, cần định nghĩa **nguồn chuẩn** và cách so sánh:

| Đối tượng | Nguồn khai báo | Nguồn thực tế để đối chiếu |
| --- | --- | --- |
| Resource/IAM | IaC và policy repo | Cloud control plane, IAM audit |
| Deployment | Release manifest, artifact digest | Container/job spec được triển khai |
| Environment | Profile đã duyệt, secret reference | Config snapshot đã redaction của run |
| dbt | Project/profile template và target env vars | dbt run metadata, schema/database nơi model xuất bản |
| Spark | Version code, cluster config đã duyệt | Job submission, Spark conf và sink metadata |
| Scheduler | DAG/deployment spec | Lịch, trạng thái DAG, task/connection thực tế |

Có thể tổ chức kiểm tra drift định kỳ và sau mỗi deploy. Phát hiện khác biệt phải phân loại mức độ: thay tài nguyên compute có thể làm giảm hiệu năng; đổi sink prod sang dev hoặc mở quyền đọc PII là vấn đề bảo mật và tính đúng dữ liệu.

**Cách xử lý thay đổi khẩn cấp:** ghi ticket, người phê duyệt, thời điểm, config trước/sau và kế hoạch đồng bộ trở lại Git/IaC. Không để thao tác chỉnh tay không có bản ghi trở thành trạng thái lâu dài.

## 14. Ghi metadata cấu hình để điều tra sự cố

Một bản log run nên cho phép tái dựng *mã nào*, *cấu hình nào*, *môi trường nào* và *dữ liệu đầu vào nào* đã được dùng, trong giới hạn bảo mật.

Ví dụ bản ghi metadata giả lập:

```json
{
  "run_id": "orders-clean-2027-04-12T02:00:00Z",
  "environment": "prod",
  "service": "DATA_ENGINEERING",
  "artifact_digest": "sha256:build-example-digest",
  "code_revision": "commit-example-abc123",
  "config_revision": "commit-example-def456",
  "config_schema_version": 1,
  "source_table": "prod_raw.orders",
  "target_table": "prod_silver.orders_clean",
  "workload_role": "role-orders-prod",
  "business_contract_version": "orders-clean-v1",
  "status": "SUCCEEDED",
  "row_count_out": 125000,
  "data_quality_status": "PASSED"
}
```

Đây là schema nội bộ minh họa, các digest/commit giả định không phải giá trị hash thực. Không lưu token, mật khẩu, connection string đầy đủ hoặc phần cấu hình chứa secret. Nếu cần so sánh **effective config**, tạo một snapshot **đã loại secret** và băm dạng chuẩn hóa ổn định; hash hữu ích để so sánh phiên bản nhưng không thay thế lưu cấu hình gốc có kiểm soát.

Khi điều tra một lần chạy lỗi:

1. Xác định run ID, code SHA, config revision và môi trường.
2. So với lần chạy gần nhất thành công: thay code, config, secret version, IAM, dependency hay data input?
3. Kiểm tra config đã được validate, đúng source/target và không bị drift.
4. So runtime credentials/permission với yêu cầu tối thiểu của job.
5. Kiểm tra kết quả data quality, số dòng, watermark, schema và lineage.
6. Nếu cần rollback, đánh giá trạng thái đã ghi, checkpoint/offset và dữ liệu chậm trước khi dùng lại artifact cũ.

Rollback code/config không tự hoàn tác dữ liệu đã ghi. Với streaming và migrations, có thể cần phục hồi trạng thái/checkpoint hoặc backfill có kiểm soát.

## 15. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Tình huống | Cách xử lý |
| --- | --- | --- |
| Hard-code nguồn/đích | Spark đọc `prod_raw.orders` dù chạy dev | Tách profile, namespace validation và IAM isolation |
| Đặt password trong Git | `config/prod.yml` chứa DSN có mật khẩu | Secret manager/workload identity, rotate secret đã lộ |
| Nếu/else đổi logic theo môi trường | Dev tính `gross-discount`, prod dùng `gross` | Chuẩn hóa contract và hàm transform, unit test chung |
| Có default prod khi thiếu env | `DATA_ENV` rỗng vẫn chọn production | Fail fast, chỉ chấp nhận enum tường minh |
| Override không có allowlist | Operator sửa `target_table` bằng CLI | Policy và validator cho trường được phép override |
| Chia sẻ streaming checkpoint | Dev dùng checkpoint prod | Tách state path, role, consumer group và storage |
| Cùng tên schema cho cả ba target | Job staging ghi lẫn bảng dev | Tách namespace và kiểm tra target thực tế |
| Chỉ kiểm tra config bằng mắt | `"false"` được hiểu truthy trong code | Validate kiểu và schema tự động |
| Build lại ở mỗi environment | Khác dependency hoặc code giữa staging và prod | Đóng gói một artifact có digest; promote artifact |
| Chỉ ghi code SHA | Không biết config prod đã đổi lúc nào | Ghi config revision và snapshot đã redaction |
| Đồng bộ config bằng copy tay | Staging/prod lệch nhau và không ai biết | IaC/GitOps, drift detection, review |
| Coi rollback là khôi phục dữ liệu | Dữ liệu đã bị ghi sai không được sửa | Runbook rollback + kiểm tra dữ liệu, backfill hoặc restore |
| Dùng dữ liệu prod ở dev cho tiện | Lộ PII, sai quyền và retention | Dùng synthetic/masked data đã được phê duyệt |
| Tắt test khi lên prod | Prod không kiểm tra hợp đồng/quality | Quản lý test theo rủi ro, giữ invariant nghiệp vụ |

## 16. Bài thực hành: thiết kế pipeline dùng chung code cho ba môi trường

### Đề bài

Nhóm vận hành pipeline đơn hàng như phần 3. Ba profile sẽ được triển khai với giá trị:

| Key | dev | staging | prod |
| --- | --- | --- | --- |
| `DATA_ENV` | `dev` | `staging` | `prod` |
| `source_table` | `dev_raw.orders` | `stg_raw.orders` | `prod_raw.orders` |
| `target_table` | `dev_silver.orders_clean` | `stg_silver.orders_clean` | `prod_silver.orders_clean` |
| `checkpoint_uri` | `s3a://lake-dev/checkpoints/orders` | `s3a://lake-staging/checkpoints/orders` | `s3a://lake-prod/checkpoints/orders` |
| `shuffle_partitions` | 8 | 32 | 128 |
| `schedule_enabled` | false | false | true |

Pipeline áp dụng **cùng logic**: giữ `COMPLETED`, tính `net_amount_vnd = gross_amount_vnd - discount_vnd`; theo contract minh họa, null discount nghĩa là 0. Dữ liệu kiểm thử:

| Đơn | Trạng thái | Gross (VND) | Discount (VND) |
| --- | --- | --- | --- |
| A01 | COMPLETED | 120000.00 | 20000.00 |
| A02 | COMPLETED | 80000.00 | 0.00 |
| A03 | CANCELED | 50000.00 | 0.00 |
| A04 | COMPLETED | 200000.00 | 50000.00 |

Trong một PR, người phát triển vô tình sửa `config/staging.yml` thành:

```yaml
environment: staging
io:
  source_table: stg_raw.orders
  target_table: prod_silver.orders_clean
  checkpoint_uri: s3a://lake-prod/checkpoints/orders
runtime:
  shuffle_partitions: 32
  max_parallel_jobs: 2
  schedule_enabled: false
```

Ngoài ra, một notebook muốn thêm dòng `if DATA_ENV == "dev": net_amount_vnd = gross_amount_vnd` để chạy nhanh hơn khi thử nghiệm.

**Yêu cầu thực hiện:**

1. Phân loại các trường cấu hình trên thành nhóm logic nghiệp vụ, môi trường, runtime và secret.
2. Chỉ ra hai lỗi trộn môi trường trong profile staging và hai lớp bảo vệ giúp ngăn thao tác sai đi tới dữ liệu prod.
3. Giải thích vì sao điều kiện `if DATA_ENV == "dev"` trong notebook không được phép nhập vào hàm transform chung.
4. Thiết kế `config/base.yml`, `config/staging.yml` và các luật validator đủ để bắt lỗi.
5. Đề xuất ba kiểm thử logic và ba kiểm tra integration/deployment cho pipeline.
6. Cho biết kết quả đầu ra kỳ vọng trên dữ liệu mẫu, kể cả số dòng và tổng số tiền.
7. Xác định trường nào trong run metadata cần lưu để tái hiện phát hành; mô tả cách xử lý secret.
8. Nếu production chạy lỗi sau khi tăng `shuffle_partitions`, trình bày cách xác định nguyên nhân và rollback cấu hình an toàn.
9. Với một stream cùng logic, giải thích vì sao không nên đổi `checkpoint_uri` tùy tiện khi nâng cấp pipeline.

### Gợi ý tự đối chiếu

- **Logic cố định:** `COMPLETED`, công thức tiền, xử lý null theo contract và quy tắc khóa là phần phải thống nhất. Tên bảng/bucket, kích cỡ Spark, lịch chạy và workload identity là cấu hình theo môi trường; password/token chỉ lấy từ secret backend.
- **Sai môi trường:** staging đang trỏ `prod_silver.orders_clean` và `s3a://lake-prod/checkpoints/orders`. Validator phải chặn ngay; IAM của staging cũng không được có quyền ghi prod.
- **Không đổi logic vì dev:** điều kiện mới sẽ bỏ chiết khấu trong dev, làm dev không còn kiểm tra được phép tính đang chạy ở prod; có thể tối ưu kích cỡ dữ liệu test/tài nguyên thay vì thay công thức.
- **Kết quả sample:** A01 = 100000.00 VND, A02 = 80000.00 VND, A03 bị lọc, A04 = 150000.00 VND; **3 dòng, tổng 330000.00 VND**.
- **Unit tests:** lọc trạng thái, công thức số tiền/decimal và xử lý null theo contract. **Integration:** profile namespace, xác thực quyền staging vào bucket staging và đối chiếu source/target + data contract sau deploy.
- **Traceability:** `artifact_digest`, `code_revision`, `config_revision`, `schema_version`, `environment`, source/target, run ID, quality status; secret được tham chiếu/quản lý riêng, không hiện trong log.
- **Sự cố config:** so config SHA với bản thành công; rollback manifest qua CD sau đánh giá dữ liệu đã ghi, tài nguyên và run state; theo dõi chất lượng sau rollback.
- **Streaming:** checkpoint lưu offset/state cần gắn với logic và sink, chia sẻ hoặc thay path có thể tạo lại dữ liệu/trùng/khuyết; phải kiểm thử migration checkpoint và idempotency.

Một thiết kế đạt yêu cầu phải giải quyết đồng thời **tính đúng nghiệp vụ**, **cách triển khai lặp lại được** và **quyền hạn tối thiểu**; một validator đơn lẻ không thể bù cho quyền truy cập hạ tầng quá rộng.

## 17. Checklist áp dụng trong dự án DataOps

- [ ] Có hợp đồng dữ liệu và logic biến đổi rõ ràng, độc lập môi trường.
- [ ] Có base config/schema và profile `dev`, `staging`, `prod` được review.
- [ ] Không lưu secret thật trong Git, artifact, log, notebook hoặc query text.
- [ ] Key bắt buộc không có default nguy hiểm; nạp sai môi trường sẽ fail fast.
- [ ] Source/target/namespace/checkpoint được validate theo environment.
- [ ] Workload identity và IAM của các môi trường được cô lập đúng mục đích.
- [ ] Hàm Spark/SQL/dbt model dùng nguồn logic, có unit test nghiệp vụ.
- [ ] Lớp orchestration chỉ quản lịch, dependency, retry/backfill và run context.
- [ ] Artifact có version/digest; pipeline CD promote đúng artifact đã test.
- [ ] Config diff, secret scan, schema validation, contract tests và policy checks chạy trong CI.
- [ ] Sau deploy có kiểm tra target thực, quality, lineage, freshness và runtime config.
- [ ] Mỗi run ghi code/config revision, environment, identity tham chiếu và kết quả test đã redaction.
- [ ] Có drift detection, quy trình xử lý thay đổi ngoài Git và runbook rollback/data recovery.
- [ ] Checkpoint và state streaming không dùng chung giữa các môi trường.

## 18. Tổng kết

Tách cấu hình môi trường khỏi logic xử lý là nền tảng để phát triển Data Engineering theo **DataOps**: người làm dữ liệu viết, review và kiểm thử quy tắc nghiệp vụ một lần; hệ thống CI/CD chọn đúng profile, identity và tài nguyên để triển khai cùng artifact ở dev, staging và prod.

Phân tách có hiệu lực khi đi kèm **kiểm tra schema cấu hình**, **quyền hạ tầng độc lập**, **secret management**, **traceability** và **giám sát drift**. Với dbt, Spark, kho dữ liệu và lakehouse, giá trị lớn nhất là giảm thay đổi bằng tay trong lúc triển khai, phát hiện sớm truy cập nhầm môi trường và tái hiện được nguyên nhân khi pipeline hoặc dữ liệu có vấn đề.

