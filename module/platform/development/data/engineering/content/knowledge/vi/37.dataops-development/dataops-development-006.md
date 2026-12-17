# Quản lý phụ thuộc và khóa phiên bản công cụ

Trong chương **Phát triển theo DataOps** của module **DATA_ENGINEERING**, việc xây dựng kho dữ liệu, lakehouse và pipeline batch/streaming không chỉ phụ thuộc vào mã SQL, dbt hoặc Spark. Kết quả còn chịu tác động của phiên bản Python, Java, thư viện biến đổi, adapter cơ sở dữ liệu, connector, image container, runtime điều phối và các phụ thuộc bắc cầu (*transitive dependencies*). Một pipeline chạy tốt trên máy phát triển vẫn có thể lỗi ở CI hoặc production khi trình quản lý gói tự lấy phiên bản mới.

**Quản lý phụ thuộc** là việc xác định thành phần nào cần thiết, quan hệ tương thích giữa chúng và ai chịu trách nhiệm cập nhật. **Khóa phiên bản** (*dependency locking*) là lưu lại một tập phiên bản cụ thể đã được giải quyết từ các ràng buộc, để môi trường khác có thể cài cùng tập đó trong các điều kiện tương ứng. Đây là nền tảng cho việc build nhất quán, thử nghiệm có ý nghĩa, truy vết sự cố và triển khai theo quy trình DataOps.

**Sau bài học, người học có thể:** phân biệt khai báo dependency và lockfile; lập bản đồ phụ thuộc Python, dbt, Airflow, Spark và container; tạo/cập nhật lock có kiểm soát; kiểm tra tương thích runtime; xây quy trình CI/CD kiểm thử, phát hành và rollback có bằng chứng; xử lý lỗ hổng bảo mật mà không để phiên bản trôi tự do.

## 1. Vì sao một thay đổi nhỏ có thể làm hỏng pipeline?

Ví dụ, ngày hôm qua một job batch dùng Python 3.11, pandas và thư viện định dạng Parquet chạy thành công. Hôm nay CI tạo môi trường mới và chạy:

```bash
python -m pip install pandas pyarrow
```

Câu lệnh không ghi nhận phiên bản cụ thể. Theo thời điểm, kho gói, nền tảng và bộ giải phụ thuộc, nó có thể chọn các phiên bản khác nhau. Hệ quả có thể là:

- Thay đổi kiểu dữ liệu hoặc hành vi chuyển đổi timestamp/null làm kết quả Parquet khác kỳ vọng.
- Thư viện mới yêu cầu Python cao hơn runtime production hoặc wheel không có cho kiến trúc CPU đang dùng.
- Adapter dbt và dbt-core không tương thích, khiến job compile hoặc model contract lỗi.
- Connector Kafka/JDBC của Spark không tương thích Scala ABI hoặc thư viện có sẵn trong cluster.
- Airflow provider mới yêu cầu phiên bản Airflow/thư viện khác và không khởi tạo được task.
- Job vẫn thành công nhưng kết quả khác do behavior thay đổi, khó quy nguyên nhân khi thiếu manifest phiên bản.

**Version drift** là chênh lệch phiên bản đang thực thi giữa các máy, môi trường hoặc lần build. **Dependency drift** còn gồm phụ thuộc gián tiếp, image nền, plugin và thư viện hệ điều hành. Mục tiêu là kiểm soát được các thay đổi đó và chứng minh phiên bản nào đã tạo ra từng bản triển khai.

Đừng đồng nhất “khóa phiên bản” với “đóng băng mãi mãi”. Lock cũ vẫn có thể có lỗ hổng hoặc mất hỗ trợ. DataOps cần **ổn định ở thời điểm triển khai** và **cập nhật có kiểm chứng**.

## 2. Thuật ngữ và phạm vi cần quản lý

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Direct dependency** | Thành phần dự án khai báo dùng trực tiếp | `pandas`, `dbt-postgres`, Spark Kafka connector |
| **Transitive dependency** | Thành phần được kéo vào bởi một dependency khác | Một thư viện HTTP do adapter sử dụng |
| **Version constraint** | Khoảng/điều kiện phiên bản được phép chọn | `pandas>=2.2,<3` |
| **Pin** | Chỉ định phiên bản cụ thể của một thành phần | `package==2.2.3` (ví dụ minh họa) |
| **Lockfile** | Kết quả resolve một tập phiên bản, thường kèm nguồn và hash | `requirements.txt` có hash, `uv.lock`, `poetry.lock`, `package-lock.yml` |
| **Toolchain** | Trình biên dịch, interpreter, build tool và runtime | Python, JDK, Gradle, dbt CLI, Spark runtime |
| **Artifact** | Sản phẩm build dùng để triển khai | Wheel, JAR, image container, dbt artifact |
| **Immutable reference** | Định danh nội dung cụ thể thay vì nhãn có thể đổi | OCI image digest, Git commit SHA |
| **SBOM** | Danh sách thành phần phần mềm trong artifact | Báo cáo SPDX/CycloneDX nếu hệ thống hỗ trợ |

Sơ đồ dependency đơn giản:

```mermaid
flowchart LR
    J["Job ingest / transform"] --> P["Python packages"]
    J --> D["dbt core + adapter + packages"]
    J --> S["Spark runtime + connectors"]
    J --> O["Airflow + providers"]
    P --> X["Transitive packages"]
    D --> X
    O --> X
    S --> Y["JVM / Scala / JAR libraries"]
    C["OS + container image"] --> J
    R["Lockfiles + runtime manifest"] -.-> P
    R -.-> D
    R -.-> S
    R -.-> O
    R -.-> C
```

**Phân biệt dependency của mã và dependency dữ liệu:**

- **Dependency phần mềm:** `dbt-core` phụ thuộc thư viện Python; Spark connector phụ thuộc runtime và các JAR; đây là đối tượng chính của lockfile.
- **Dependency dữ liệu:** model dbt B đọc model A; DAG ingest tạo dữ liệu trước DAG transform; đây là quan hệ lineage/điều phối. Lockfile Python **không** tự bảo đảm các bảng nguồn, schema, data contract hoặc chất lượng dữ liệu ổn định.
- **Dependency vận hành:** secret manager, schema registry, endpoint hoặc dịch vụ nguồn có version/config riêng; cần quản lý theo hợp đồng và khả năng tương thích, không thể giải quyết hết bằng trình quản lý gói.

### 2.1. Vì sao lockfile chưa phải toàn bộ môi trường?

Hai lần `pip install -r requirements.txt` từ cùng file có thể vẫn khác kết quả nếu chạy trên Python/OS/CPU khác, dùng wheel khác, cài thêm thư viện ngoài lock, hoặc dựa trên gói hệ điều hành khác. Môi trường tái tạo được cần cố định các lớp phù hợp:

| Lớp | Nên ghi nhận/khóa | Kiểm tra chính |
| --- | --- | --- |
| Ngôn ngữ/runtime | Python major/minor, Java/JDK, Scala binary version | Có tương thích các gói và cluster không? |
| Gói Python | Direct + transitive dependencies, source index và hash khi hỗ trợ | Resolver, wheel, `pip check`, smoke test |
| dbt | dbt-core, adapter, packages, macro và version config | `dbt deps`, `dbt compile`, tests |
| Spark | Spark distribution/runtime, JAR, connector, Scala/JDK | Classpath, đọc/ghi thật và restart |
| Airflow | Airflow core, providers, constraints, Python version | Parse DAG, scheduler/task integration |
| Container/OS | Base image theo digest, thư viện hệ điều hành | Cài được, quét bảo mật, hoạt động đúng platform |
| Data contract | Schema ID, format version, warehouse dialect và migration | Tương thích dữ liệu trước/sau phát hành |

**Nguyên tắc:** ghi lại cả **dải phiên bản dự kiến hỗ trợ** và **tập phiên bản thực sự đã được kiểm thử/triển khai**. Chúng có mục đích khác nhau.

## 3. Thiết kế hệ thống phụ thuộc cho repository DataOps

Một repository có thể chứa nhiều môi trường. Không nhất thiết đưa Airflow, dbt, Spark và notebook vào cùng một Python environment vì chúng có nhịp phát hành, dependency và runtime khác nhau.

Cấu trúc **minh họa** (không yêu cầu tạo thư mục này trong bài học):

```text
data-platform/
├── airflow/
│   ├── requirements.in
│   ├── requirements.txt         # lock Python cho Airflow runtime
│   └── dags/
├── dbt/
│   ├── requirements.in
│   ├── requirements.txt         # dbt-core + adapter
│   ├── packages.yml             # packages dbt được phép dùng
│   ├── package-lock.yml         # resolve bởi dbt deps khi hỗ trợ
│   └── dbt_project.yml
├── spark/
│   ├── build.gradle
│   ├── gradle.lockfile
│   └── gradle/wrapper/
├── images/
│   └── Dockerfile
└── docs/
    └── runtime-matrix.md
```

Trong thực tế, có thể dùng `pyproject.toml` + `uv.lock` hoặc `poetry.lock` thay cho cặp `requirements.in`/`requirements.txt`. Chọn **một workflow chính** cho từng môi trường và ghi rõ công cụ, version, lệnh tái tạo. Không bắt buộc mọi dự án phải dùng pip-tools.

Phân chia và chuẩn hóa metadata:

- Từng dịch vụ có **owner**, runtime, môi trường đích, file manifest/lock, registry nguồn và thời điểm cập nhật.
- Image runtime có digest; công việc Spark bổ sung Spark/Scala/JDK và JAR version; dbt bổ sung core/adapter/packages.
- Một bản triển khai phải truy được commit nguồn, version lock, checksum/digest artifact, cấu hình môi trường và version các hợp đồng dữ liệu quan trọng.
- Thư viện nội bộ cũng phải có version và nguồn phát hành; trỏ nhánh Git `main` hoặc `latest` làm dependency production khiến lịch sử khó tái hiện.
- Tài khoản CI và runtime chỉ được lấy gói từ registry tin cậy theo policy, có cơ chế kiểm soát mirror và artifact đã phê duyệt.

## 4. Khóa phụ thuộc Python bằng manifest và lockfile

### 4.1. Phân tách ràng buộc và kết quả resolve

Giả sử job Python xử lý dữ liệu CSV/Parquet. Trong môi trường Linux dùng Python 3.11 đã được chuẩn hóa, file `requirements.in` có thể khai báo:

```text
# requirements.in: constraint do nhóm chủ động hỗ trợ
pandas>=2.2,<3
pyarrow>=18,<20
```

Dải phiên bản trên **chỉ để minh họa cú pháp**; không phải tuyên bố mọi tổ hợp đều tương thích với job. Tiếp theo, trong môi trường build chuẩn đã được kiểm soát, dùng pip-tools để tạo tập resolve cụ thể:

```bash
# Dùng interpreter và môi trường ảo đã cố định cho dự án.
python -m pip install "pip-tools==7.4.1"
pip-compile --generate-hashes \
  --output-file requirements.txt requirements.in

# Trên môi trường cài mới/tái tạo, dùng tập đã khóa:
python -m pip install --require-hashes -r requirements.txt
python -m pip check
```

Các ví dụ giả định CLI `pip-tools` tương ứng đã được cài và môi trường có kết nối registry phù hợp. Version bootstrap `pip-tools==7.4.1` chỉ là ví dụ; trong CI thực tế phải quản lý cả tool bootstrap và registry mirror. Không tự chạy lệnh với quyền vào production trước khi xác định môi trường.

Kết quả `requirements.txt` được sinh ra sẽ chứa phiên bản cụ thể của direct/transitive dependencies và các hash được resolver hỗ trợ. **Không viết tay hash, không chỉnh riêng một dòng version trong lock** rồi cho rằng dependency graph vẫn nhất quán. Khi muốn nâng cấp, chỉnh input/constraint, chạy lại resolver trong môi trường kiểm soát, review diff và thử nghiệm.

Các bước kiểm soát:

1. Chốt Python version và platform build (ví dụ Linux x86_64) tương thích nơi chạy.
2. Chọn index/mirror tin cậy, xác định chính sách cho các gói không có wheel hoặc phải build từ source.
3. Chạy công cụ resolve để tạo lockfile, ghi nhận toolchain version và commit cùng mã.
4. Cài từ lock vào môi trường mới; dùng hash verification nếu workflow hỗ trợ, rồi chạy smoke/integration tests.
5. Xác minh image và môi trường sau deploy thật sự dùng lock đã được review, không cài bổ sung bằng lệnh không ghi nhận.

**Giới hạn cần nhớ:** hash của package giúp xác minh nội dung package được tải xuống, nhưng không chứng minh gói đó vô hại; yêu cầu trust, scanning và đánh giá phụ thuộc vẫn tồn tại. Lockfile Python cũng có thể cần chiến lược riêng cho các platform/Python version khác nhau. Tránh dùng cùng một lock đã kiểm thử trên Linux để mặc nhiên khẳng định Windows hoặc kiến trúc CPU khác sẽ tương thích.

### 4.2. Các lỗi phổ biến khi khóa Python

| Cách làm dễ lỗi | Vì sao không đủ | Cách khắc phục |
| --- | --- | --- |
| Chỉ khóa `pandas==...`, để phụ thuộc khác tự chọn | Transitive dependency vẫn trôi | Khóa toàn bộ dependency graph |
| Ghi `pip install -U ...` trong startup production | Mỗi lần khởi động có thể lấy gói mới | Dùng image/artifact đã build từ lock |
| Chép `pip freeze` của laptop làm production lock | Mang theo gói thử nghiệm, platform khác và gói không thuộc app | Resolve từ manifest sạch, review và test |
| Cài package ngoài lock sau khi build | Môi trường thực chạy khác manifest | Cấm cài ad hoc, verify installed distributions |
| Không khóa Python/interpreter | Dependency chọn wheel/hành vi khác | Chốt image/runtime và ma trận platform |
| Chạy `pip-sync` trên Python hệ thống dùng chung | Có thể gỡ các package không thuộc requirements | Chỉ chạy trong virtualenv/container riêng đã kiểm soát |
| Chỉ pin tên package mà không xác minh nguồn | Có thể lấy nhầm registry/package | Dùng registry tin cậy, kiểm tra namespace, hash, provenance |

## 5. Quản lý dbt: core, adapter, package và macro

Một pipeline dbt có ít nhất **hai lớp quản lý phụ thuộc**:

1. **Python runtime:** `dbt-core` và adapter như `dbt-postgres` hoặc `dbt-snowflake` được kiểm soát bằng lock Python. Cần kiểm tra version hỗ trợ nhau và warehouse thật.
2. **dbt packages:** các macro/model được khai báo trong `packages.yml`, giải quyết bởi `dbt deps`; ở những phiên bản dbt hỗ trợ, `package-lock.yml` ghi kết quả giải quyết gói.

Ví dụ `packages.yml`:

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.3.0", "<2.0.0"]
```

Sau khi chọn version dbt có hỗ trợ lockfile và giải quyết thành công, commit `packages.yml` cùng `package-lock.yml` theo hướng dẫn version đang dùng. Các version ở đây minh họa cú pháp phạm vi cho phép, **không** bảo đảm mọi package version đều chạy với mọi dbt-core/adapter.

```bash
# Chạy trong môi trường dbt đã cài từ Python lock.
dbt --version
dbt deps
dbt parse
dbt compile
# dbt test cần connection và dữ liệu kiểm thử phù hợp.
```

**Điểm dễ bỏ sót:** macro package thay đổi có thể làm SQL biên dịch khác đi **dù model SQL của nhóm không đổi**. Kiểm tra diff của `manifest.json`/compiled SQL trong PR nâng cấp là một biện pháp tốt; chạy lại các data tests liên quan đến null, uniqueness, incremental merge, source freshness và quyền tạo bảng/view.

Nếu dùng package từ Git, khóa **commit SHA bất biến** trong cơ chế package tương ứng; một tham chiếu branch/tag có thể bị thay thế hoặc di chuyển theo cách quản trị repository. Kiểm tra chính sách công cụ trước khi dùng package private, token hoặc URL chứa credential.

Không coi `require-dbt-version` trong `dbt_project.yml` là lockfile. Nó là ràng buộc tương thích cho dbt-core; bản core thực sự cài vẫn phải được cố định tại môi trường Python.

## 6. Quản lý Airflow và provider trong orchestration

Airflow thường có tập phụ thuộc rộng và nhạy cảm với Python version. Phải đồng bộ:

- Phiên bản Airflow core và Python runtime.
- Constraints phù hợp với release/phiên bản Python theo tài liệu chính thức của release đang dùng.
- Các Airflow providers được cài và API hook/operator mà DAG sử dụng.
- Thư viện riêng trong task; nếu xung đột với scheduler, chạy task trong môi trường/container cô lập thay vì nhồi mọi thư viện vào scheduler image.

Ví dụ cách **tư duy cấu hình**, không phải URL cài đặt cố định:

```text
Airflow release: A.B.C
Python runtime: 3.x
Official constraints: constraints-A.B.C/constraints-3.x.txt
Providers: phiên bản được resolver chọn và đã kiểm thử
Deployment image: registry + immutable digest
```

CI phải bảo đảm file constraints đúng release và tương ứng Python version. Nếu dùng remote constraints URL, tải từ nguồn đã phê duyệt và xác minh tính toàn vẹn theo chính sách; có thể lưu artifact kiểm soát nội bộ để tránh build hôm nay khác build ngày mai. Constraints là ảnh chụp resolver theo phạm vi dự án; **không thay thế** việc pin image và thử task thật.

Các kiểm thử đáng có trước nâng cấp: DAG parse, import provider, connection backend, scheduler/executor, task retries, template rendering, serialization, job idempotency và phục hồi sau restart. Đặc biệt kiểm tra khi provider đổi API hoặc lược bỏ cấu hình cũ.

## 7. Spark, JVM, Scala và connector

Môi trường Spark thường chứa **hai hệ quản lý phụ thuộc**: Python package cho PySpark và JAR/JVM dependency trên Spark classpath. Vì thế `requirements.txt` không giải quyết vấn đề JDBC driver, Kafka connector hay Scala ABI.

| Thành phần | Cần tương thích với |
| --- | --- |
| Spark cluster/runtime | Phiên bản Spark, Hadoop/distribution, Java và triển khai cloud |
| Scala binary ABI | Artifact hậu tố `_2.12` hoặc `_2.13` phù hợp runtime; không tự đổi hậu tố |
| Kafka/Spark connector | Phiên bản Spark, Scala ABI và thư viện đi kèm |
| JDBC driver | Server/protocol, Java runtime và cách cấu hình TLS |
| Iceberg/Delta/Hudi connector | Phiên bản Spark, format/table features và runtime extension |
| Python client | PySpark và Python runtime phù hợp với cluster/server |
| Native dependencies | Thư viện OS, Arrow, codec, driver hệ thống |

Ví dụ một nhóm dùng Spark cluster build theo Scala 2.12 nhưng kéo connector artifact có hậu tố `_2.13`. Dù phiên bản connector nhìn “mới hơn”, classpath có thể gặp lỗi `NoClassDefFoundError`, `ClassNotFoundException` hoặc `NoSuchMethodError`. Không chữa bằng cách tiếp tục nâng connector ngẫu nhiên; kiểm tra ma trận tương thích và thành phần đã có trong runtime.

Với dự án JAR sử dụng Gradle, có thể bật dependency locking và lưu lockfile tương ứng:

```groovy
// build.gradle: ví dụ một dự án Gradle/Groovy.
dependencyLocking {
    lockAllConfigurations()
}
```

```bash
# Chỉ chạy ở dự án đã khai báo dependencies và Gradle wrapper.
./gradlew dependencies --write-locks
```

Workflow thực tế phải commit `gradle.lockfile` và Gradle Wrapper được kiểm soát; xác minh version plugin, repository và dependency của build script theo cơ chế tương ứng. Lệnh Gradle trên chỉ là minh họa, không thay thế cấu hình resolve cho project thật. Dependency locking cũng không bảo đảm rằng JAR có sẵn trên Spark cluster sẽ giống hệt JAR tại local.

**Kiểm thử quan trọng:** dùng cùng Spark/Scala/JDK như môi trường đích, đọc/ghi một dataset mẫu (có null và timestamp), thử checkpoint/replay nếu streaming, quan sát classpath, schema evolution và data quality. Không chỉ kiểm tra job startup thành công.

## 8. Image container, hệ điều hành và artifact bất biến

Một Dockerfile dùng tag như `python:3.11-slim` cho phép image nền thay đổi nội dung theo thời gian. Để build dễ tái hiện, dùng image đã được duyệt và **digest**:

```dockerfile
# Minh họa cú pháp: thay bằng digest thực đã được phê duyệt.
FROM registry.example.org/data/python-runtime@sha256:<verified-digest>

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes \
    -r /app/requirements.txt
COPY src/ /app/src/
```

Chuỗi `<verified-digest>` là placeholder, **không phải digest thực thi được**. Phải lấy digest từ registry tin cậy, kiểm tra kiến trúc image/manifest và quét lỗ hổng trước khi deploy. Trong thực tế cần quản lý cả tool build, package hệ điều hành và quy trình sản sinh image; pin base image chưa bảo đảm toàn bộ bước build là deterministic nếu vẫn chạy `apt install` không kiểm soát phiên bản hoặc tải file từ URL thay đổi.

**Quy tắc phát hành:** build **một lần** để tạo artifact/image digest, quét và kiểm thử artifact đó, rồi promote **cùng digest** qua staging → production. Nếu rebuild độc lập giữa các môi trường, có thể tạo image khác dù cùng commit. Giữ lại thông tin commit, lock checksum, SBOM, manifest runtime và ID pipeline để truy vết.

```mermaid
flowchart LR
    A["PR: đổi manifest/lock"] --> B["CI: resolve có kiểm soát"]
    B --> C["Review diff + kiểm tra bảo mật"]
    C --> D["Build image/artifact"]
    D --> E["Unit + integration + data tests"]
    E --> F["Staging / canary"]
    F --> G["Promote cùng digest"]
    G --> H["Observe + rollback có kiểm soát"]
```

## 9. Quy trình nâng cấp phụ thuộc an toàn trong DataOps

### Bước 1 — Xác định phạm vi và mục đích thay đổi

Ghi dependency cần đổi, phiên bản trước/sau, lý do (bản vá bảo mật, tính năng, sửa lỗi, hết hỗ trợ), runtime, chủ sở hữu và danh sách pipeline/consumer chịu ảnh hưởng. Dùng lockfile, SBOM, catalog và mã nguồn để tìm các service cùng dùng gói. Xác định thay đổi **direct** hay phát sinh từ transitive.

### Bước 2 — Cập nhật có kiểm soát

- Điều chỉnh manifest/constraint theo thay đổi đã định.
- Regenerate lockfile bằng công cụ chuẩn trên runtime chuẩn.
- Review diff: direct/transitive nào đổi, thêm/bớt bao nhiêu gói, nguồn/hashes thay đổi thế nào.
- Kiểm tra release notes, API migration, compatibility matrix, CVE và các quyền mới của công cụ.
- Giữ thay đổi đủ nhỏ để quy nguyên nhân; gom những thay đổi bắt buộc tương thích cùng nhau.

Có thể dùng bot tạo PR nâng phiên bản định kỳ, nhưng bot **chỉ đề xuất**; PR vẫn phải được kiểm thử và review.

### Bước 3 — Kiểm thử theo cấp độ rủi ro

| Lớp kiểm thử | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Resolver/installation | Cài lại từ lock có thành công trên môi trường sạch? | Hash verification, `pip check`, dependency tree |
| Unit/static | Hàm biến đổi và import/API còn đúng? | Python tests, lint, dbt parse/compile |
| Integration | Kết nối thật qua adapter/provider/driver hoạt động? | dbt warehouse, Spark JDBC, Airflow task |
| Data contract/quality | Kết quả dữ liệu và schema còn đúng? | Row count, null/unique, metric, JSON/Parquet schema |
| Batch reliability | Re-run/backfill có idempotent? | Retry sau fail giữa chừng, đối soát partition |
| Streaming reliability | Restart/upgrade có làm mất/nhân bản dữ liệu? | Checkpoint, state, late events, offset/lag |
| Performance | Thời gian/chi phí còn trong SLA? | Runtime, memory, shuffle, query cost |
| Security | Không kéo về gói yếu/lạ, secret có bị log? | Dependency scanner, provenance, redaction |

Không thể chỉ dựa vào `dbt compile` hoặc `pytest` khi thay Spark connector hoặc provider Airflow: cần kiểm thử trên runtime phù hợp. Với thay đổi format table, serializer hoặc checkpoint state, phải xác minh khả năng downgrade/rollback trước khi thay thế version cũ.

### Bước 4 — Triển khai từng giai đoạn và theo dõi

Triển khai trước cho môi trường thử nghiệm, chạy cùng input snapshot hoặc dữ liệu đại diện, rồi triển khai canary theo asset/workload nếu có thể. Trước khi chuyển production, xác định **tiêu chí chấp nhận** và **điều kiện dừng**.

| Tín hiệu | Điều cần quan sát |
| --- | --- |
| Job health | Error rate, retries, task failure, thời gian chạy |
| Chất lượng dữ liệu | Số dòng, giá trị null, khóa trùng, số liệu đối chiếu |
| dbt | Tests, model freshness, compiled SQL, incremental materialization |
| Spark | Executor failure, classpath errors, memory/shuffle, checkpoint và lag |
| Airflow | DAG parse/import error, scheduling delay, provider task error |
| Supply chain | Version đang chạy, digest artifact, CVE và chính sách ký/xác minh |
| Rollback | Artifact cũ còn dùng được, schema/format đã thay đổi có tương thích không? |

**Rollback image về version cũ không luôn đủ.** Nếu bản mới đã ghi bảng với schema hoặc tính năng format không được bản cũ hiểu, hay đã thay checkpoint state không tương thích, job cũ có thể không chạy được. Cần migration tương thích, snapshot/quy trình khôi phục đã thử hoặc kế hoạch forward fix.

### Bước 5 — Giám sát định kỳ và lưu bằng chứng

Sau phát hành, cập nhật inventory runtime thực chạy, lock checksum, SBOM, owner, policy ngoại lệ, ngày rà soát dependency, kết quả test và ngày hết hỗ trợ. Dùng lịch cập nhật có kiểm soát và quy trình **vá bảo mật khẩn cấp** khi có lỗ hổng nghiêm trọng; không trì hoãn chỉ vì “đã khóa phiên bản”.

Một thay đổi chưa được chứng minh là an toàn nên ở trạng thái chờ/failed, không ghi hoàn thành chỉ vì lockfile đã được commit. Các ngoại lệ (bắt buộc dùng phiên bản cũ) phải có phạm vi, lý do, người duyệt, biện pháp giảm rủi ro và thời hạn rà soát.

## 10. Tình huống thực hành: nâng cấp đồng thời ba pipeline

Nhóm dữ liệu vận hành các workload giả định sau:

| Workload | Runtime và phụ thuộc hiện có |
| --- | --- |
| Ingestion Airflow | Python 3.11; Airflow và providers trong image đã được kiểm thử |
| Biến đổi dbt | Python 3.11; dbt-core, dbt-postgres, dbt-utils; build bảng silver/gold |
| Spark streaming | Spark cluster dùng Scala binary 2.12; Kafka connector đúng ABI; ghi Parquet/iceberg vào lakehouse |

Trong một PR, nhóm đề xuất:

1. Đổi `pip install pandas==...` thành `pip install -U pandas` trong startup Airflow task.
2. Thay `packages.yml` của dbt để luôn lấy bản macro mới nhất, không lưu kết quả resolve.
3. Thay JAR connector Spark từ artifact `_2.12` sang artifact `_2.13` vì version có số lớn hơn.
4. Rebuild image từ base tag `python:3.11-slim` nhưng không ghi digest.
5. Cập nhật production ngay sau khi `dbt compile` thành công, không chạy test dữ liệu hoặc thử restart stream.

**Yêu cầu:**

- Xác định ít nhất **sáu** điểm làm môi trường thiếu nhất quán hoặc có nguy cơ lỗi.
- Thiết kế một cách chia manifest/lock/artifact hợp lý cho ba workload. Vì sao không nên áp cùng một Python lock cho mọi dịch vụ?
- Đề xuất năm phép kiểm thử quan trọng, trong đó có **data quality**, **compatibility Spark/JVM**, **Airflow provider** và **streaming replay**.
- Viết chuỗi bước để tạo PR nâng dependency, triển khai staging, promote artifact và thu hồi khi lỗi.
- Giải thích vì sao việc có lockfile vẫn không đủ nếu CI dùng image tag trôi hoặc production cài thêm gói ngoài lock.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- `pip install -U` tạo phụ thuộc trôi; không khóa transitive; dbt packages không được resolve/kiểm thử cố định; Spark connector khác Scala binary ABI; base image tag thay đổi; không có digest build; chỉ compile dbt nên không kiểm tra data/consumer; triển khai thẳng production thiếu canary/rollback.
- Tách Airflow scheduler/task image, dbt runtime, Spark/JVM classpath; mỗi runtime có manifest và lock tương ứng, đồng thời dùng version matrix cho dịch vụ đích. Airflow và dbt có thể cần các phiên bản Python library xung đột hoặc nhịp nâng cấp khác.
- Chạy cài sạch từ lock + `pip check`, DAG parse và task provider thật, dbt deps/compile/tests + đối soát dữ liệu, Spark connector đúng Spark/Scala/JDK và read/write, thử restart/checkpoint/replay và metric lag/số dòng, kiểm tra image digest.
- Tạo PR chứa manifest+lock diff, review CVE/compatibility, build một artifact, test staging/canary, promote cùng digest, theo dõi data quality/SLA và chỉ rollback khi tương thích schema/checkpoint hoặc có kế hoạch migration.
- Lock một lớp không khóa lớp khác: base OS, Python runtime, JAR hoặc package được cài thêm sau build có thể khác môi trường được kiểm thử.

</details>

## 11. Checklist kiểm soát phụ thuộc trước khi đưa vào production

- [ ] Mỗi workload có owner, runtime, toolchain và ma trận tương thích được ghi nhận.
- [ ] Có manifest các dependency trực tiếp và lockfile/chiến lược khóa transitive rõ ràng.
- [ ] Không cài `latest` hoặc `pip install -U` ở startup production; dependency từ nguồn được phê duyệt.
- [ ] Python/interpreter, dbt-core/adapter/packages, Airflow/providers, Spark/Scala/JDK và connector được kiểm tra phù hợp.
- [ ] Base image/artifact có digest bất biến; build một lần, promote cùng artifact qua môi trường.
- [ ] PR nâng phiên bản có diff lock, release notes/compatibility, kiểm tra lỗ hổng và người review.
- [ ] CI cài từ môi trường sạch, test compile/runtime, data contract, chất lượng dữ liệu, batch/replay và performance phù hợp.
- [ ] Có SBOM/provenance hoặc bằng chứng thành phần tương đương, liên kết commit → lock → artifact → deployment.
- [ ] Có ngưỡng dừng, rollout/canary và phương án rollback xét cả schema/format/checkpoint.
- [ ] Có lịch cập nhật dependency định kỳ, quy trình vá khẩn cấp và quản lý ngoại lệ hết hạn.
- [ ] Trạng thái version thật sự đang chạy có thể tra cứu để điều tra sự cố sau phát hành.

**Ghi nhớ:** khóa phiên bản là phương tiện tạo ra một tập phụ thuộc xác định để kiểm thử và tái tạo, còn DataOps bảo đảm tập đó được xây dựng, phát hành, giám sát và nâng cấp có kiểm soát. Một pipeline đáng tin cậy cần **đúng mã + đúng dữ liệu + đúng công cụ/runtime + đúng artifact đã được kiểm chứng**.
