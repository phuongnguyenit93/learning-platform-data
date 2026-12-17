# Đóng gói artifact có thể truy vết và tái sử dụng giữa môi trường

Một pipeline Spark được kiểm thử thành công ở staging nhưng cho kết quả khác trên production, dù cả hai lần triển khai đều mang nhãn “release 2.1.0”. Điều tra cho thấy staging dùng gói Python được CI tạo từ commit đã review, còn production cài lại dependencies từ Internet rồi tự đóng gói từ cùng tag. Một thư viện phụ đã có phiên bản mới; hai bản triển khai vì thế chứa **mã thực thi khác nhau**. Tag giống nhau không bảo đảm artifact giống nhau.

Trong **CI và triển khai (Continuous Integration and Deployment)**, một yêu cầu cốt lõi của Data Engineering là biến mã đã được kiểm thử thành **artifact phát hành bất biến**, có thể xác định chính xác nguồn gốc, kiểm tra tính toàn vẹn và **promote cùng một nội dung** qua các môi trường. Điều này đặc biệt quan trọng với kho dữ liệu và lakehouse, pipeline batch/streaming, điều phối tác vụ, kiểm tra chất lượng, lineage và vận hành bằng dbt, Spark cùng các công cụ DataOps.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **source**, **build artifact**, **release**, **deployment**, **runtime configuration**, **run** và **data snapshot**.
2. Lựa chọn dạng đóng gói phù hợp cho Spark, dbt, code ingestion và định nghĩa DAG; xác định những thành phần bắt buộc phải có trong artifact.
3. Thiết kế quy trình **build once, promote many** dựa trên registry, digest, manifest và bằng chứng kiểm thử.
4. Ghi **provenance** để trả lời ai tạo artifact, từ commit nào, bằng builder nào, với dependency và schema/contract nào.
5. Tách cấu hình theo môi trường và secret khỏi artifact; phát hiện trường hợp production chạy khác bản staging đã kiểm chứng.
6. Đặt quality gate trước phát hành, theo dõi bản đang chạy, rollback code an toàn và liên kết artifact với dữ liệu do pipeline tạo ra.

## 2. Hiểu đúng artifact và chuỗi phát hành

**Artifact** là đầu ra đóng gói của một quy trình build có định danh và có thể lưu trong registry hoặc kho lưu trữ được quản trị. Ví dụ:

| Thành phần kỹ thuật | Artifact thường gặp | Nội dung cần lưu ý |
| --- | --- | --- |
| **Spark/Python** | Wheel, zip package, container image | Mã Python, dependency được ghim, phiên bản runtime tương thích |
| **Spark/Scala/Java** | JAR, fat JAR, container image | Bytecode, thư viện, phiên bản Spark/Scala/Java tương thích |
| **dbt** | Gói mã dự án hoặc image chứa project + dependency | SQL models, macros, tests, cấu hình project, package locks |
| **Ingestion/CDC** | Container image hoặc gói connector | Parser, thư viện, entrypoint, schema/contract tham chiếu |
| **Orchestrator** | Gói DAG hoặc image triển khai DAG | Định nghĩa công việc, dependency tới artifact job, plugin/version tương thích |
| **Deployment** | Manifest/IaC bundle, chart version | Cách triển khai artifact vào môi trường; có version riêng |
| **Metadata phục vụ truy vết** | Build manifest, SBOM, attestation, test report | Bằng chứng đi kèm artifact; thường là tài sản phát hành riêng |

Không phải mọi tệp do một job sinh ra đều là **artifact có thể triển khai**. File log, checkpoint streaming, snapshot bảng và dữ liệu đầu ra có vòng đời khác. Có thể version và truy vết chúng, nhưng **không được coi snapshot dữ liệu là phiên bản mã**, hoặc đưa checkpoint vào image chỉ để “đóng gói cho đủ”.

### 2.1. Sáu định danh không thể thay thế nhau

| Khái niệm | Ví dụ minh họa | Trả lời câu hỏi |
| --- | --- | --- |
| **Git commit** | 6fc0a12 | Mã nguồn nào là đầu vào build? |
| **Artifact digest** | sha256:DIGEST_A | Chính xác nội dung gói nào? |
| **Release ID** | orders-pipeline-2.1.0 | Phiên bản sản phẩm dữ liệu nào được phát hành theo quy trình? |
| **Deployment revision** | prod-deploy-207 | Artifact nào, cấu hình nào đang chạy ở môi trường này? |
| **Run ID** | orders-20261216-0200 | Lần thực thi cụ thể nào tạo kết quả? |
| **Data snapshot/offset** | gold.orders snapshot 814 / topic offset range | Trạng thái dữ liệu nào được đọc hoặc ghi? |

**Tên release và tag có thể trỏ đến nội dung thay đổi nếu governance cho phép sửa tag.** Digest nội dung được dùng để xác minh byte thực tế của artifact, vì thế nên dùng digest làm danh tính triển khai. Đối với container nhiều kiến trúc CPU, cần biết đang so sánh **digest của image index** hay **digest của image theo platform**; không so nhầm hai loại để kết luận các bản build giống hoặc khác.

### 2.2. Ba thuộc tính phải được phân biệt

- **Immutability (bất biến):** artifact đã xuất bản không bị ghi đè nội dung ở cùng định danh đáng tin cậy.
- **Integrity (toàn vẹn):** digest hoặc chữ ký xác nhận artifact được lấy đúng như phiên bản đã duyệt, không bị thay thế trên đường đi.
- **Reproducibility (khả năng tái tạo):** có đủ mã, dependency, builder và thông số để build lại artifact một cách kiểm chứng được; nếu yêu cầu byte-for-byte thì phải kiểm soát cả timestamp, ordering và yếu tố không xác định.

Một gói bất biến **không tự bảo đảm an toàn hoặc đúng nghiệp vụ**. Nó vẫn cần qua test, kiểm tra policy, đánh giá dependency và xác thực provenance. Ngược lại, hai artifact có cùng mã logic vẫn có thể khác byte do cơ chế build; vì vậy **cùng Git commit chưa đủ** để chứng minh đã promote cùng artifact.

## 3. Kiến trúc build một lần, promote nhiều lần

Quy trình điển hình:

~~~mermaid
flowchart TD
    A[PR và commit đã review] --> B[CI: lint, unit, schema, integration tests]
    B --> C[Build tại builder được quản lý]
    C --> D[Ghi artifact và digest]
    C --> E[Provenance, SBOM, test report]
    D --> F[Artifact registry bất biến]
    E --> F
    F --> G[Dev: deploy theo digest]
    G --> H[Staging: promote cùng digest]
    H --> I{Gate và phê duyệt}
    I -- Đạt --> J[Production: promote cùng digest]
    I -- Không --> K[Giữ release, sửa rồi build mới]
    J --> L[Run provenance, quality, lineage]
~~~

Nguyên tắc vận hành:

1. **CI build từ commit xác định**, dùng dependency đã ghim và builder được quản lý. Không build tùy tiện từ máy cá nhân rồi đặt chung nhãn release.
2. **Tạo artifact một lần** sau khi kiểm thử tương ứng; lưu vào registry có quyền ghi hạn chế và quy tắc không ghi đè bản đã phát hành.
3. **Gắn metadata và bằng chứng**: digest, commit, ngày build, builder, dependency, contract/schema, test results và người/luồng phê duyệt.
4. **Deploy bằng digest**, không chỉ theo tag dạng latest hoặc tên phiên bản có thể bị đổi đích.
5. **Promotion chuyển tham chiếu đến cùng artifact**, còn cấu hình runtime được chọn và phê duyệt theo từng môi trường.
6. **Mọi lần triển khai và chạy phải ghi lại** artifact digest cùng cấu hình thực tế; khi nghi ngờ drift, đối chiếu registry, deployment và run record.

**Build once** có thể khó thực hiện nếu gói mã bị biên dịch gắn cứng địa chỉ môi trường. Hãy thiết kế artifact trung lập môi trường ngay từ đầu: cấu hình connection, catalog/schema, account, resource sizing và secret được đưa vào tại **deploy/runtime**, không ghi cứng vào SQL hoặc code tại build. Những thành phần bắt buộc khác nhau giữa các nền tảng vẫn phải được quản lý rõ, không tự gọi hai gói có byte khác nhau là “cùng artifact”.

## 4. Chọn phạm vi đóng gói cho pipeline dữ liệu

### 4.1. Đóng gói điều thực sự cần thiết

Artifact có thể bao gồm:

- **Entrypoint** có định danh rõ: module chạy Spark, CLI ingestion hoặc runner dbt.
- **Mã biến đổi**: Python/Scala, SQL, macros và thư viện nội bộ được tham chiếu.
- **Dependency lock / runtime constraints**: phiên bản thư viện, adapter, Python/Java/Spark tương thích.
- **Schema/contract cần tại runtime**: schema hoặc tham chiếu bất biến tới registry version đã duyệt.
- **Metadata phiên bản**: build information, release ID/digest hoặc đường tham chiếu tới manifest.
- **Tệp tài nguyên** cần cho xử lý: mapping tĩnh, query template, cấu hình phi bí mật không phụ thuộc môi trường.

Không đưa vào artifact:

- Credential, private key, token, connection string chứa mật khẩu hoặc bản sao dữ liệu thật chưa được phép.
- Tham số dev/prod ghi cứng như URL cơ sở dữ liệu hoặc bucket đích nếu có thể khiến cùng image không deploy được nhiều môi trường.
- Checkpoint, offset, state runtime, dữ liệu tạm, log, dump dữ liệu, profile local hoặc cache build không cần thiết.

### 4.2. Hai cách tổ chức release

**Một artifact bao trọn job:** ví dụ image chứa code Spark, thư viện và entrypoint cho pipeline đơn hàng. Thuận lợi vì một digest mô tả phần lớn thực thi; đổi mã ở một job nhỏ có thể làm phải build image lớn.

**Release bundle gồm nhiều artifact bất biến:** ví dụ một wheel Spark, một gói dbt và một gói DAG, mỗi gói có digest riêng. Release manifest pin từng thành phần và version tương thích, tránh chỉ ghi “dùng bản mới nhất”. Cách này cho phép nâng từng thành phần độc lập nếu hợp đồng giữa chúng được kiểm tra.

Chọn cách nào phụ thuộc cách triển khai, mức chia sẻ thư viện và ranh giới ownership. Với cả hai cách, **điều được promote phải được định danh đầy đủ** và không bị CI tự thay dependency trong quá trình deploy.

## 5. Ví dụ: đóng gói Spark job bằng Python wheel

Giả sử nhóm có một job đọc bronze đơn hàng, chuẩn hóa và ghi silver. Một cấu trúc tối giản:

~~~text
orders-pipeline/
├── pyproject.toml
├── src/
│   └── orders_pipeline/
│       ├── __init__.py
│       ├── main.py
│       └── transforms.py
├── tests/
│   ├── test_transforms.py
│   └── test_contract.py
├── contracts/
│   └── orders.created.v1.yml
└── deploy/
    └── release-manifest.yml
~~~

Một cấu hình build wheel rút gọn theo chuẩn Python packaging:

~~~toml
[build-system]
requires = ["setuptools>=69,<80", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "orders-pipeline"
version = "2.1.0"
requires-python = ">=3.11,<3.13"
dependencies = []

[tool.setuptools.packages.find]
where = ["src"]
~~~

Các giới hạn phiên bản ở trên chỉ minh họa; trong thực tế phải chọn phiên bản tương thích với cluster Spark, builder và dependency. **Khoảng phiên bản trong pyproject chưa đủ để ghim toàn bộ dependency**: cần lockfile, wheelhouse hoặc image với các phiên bản và hash đã xác minh. Khi chạy Spark, phải xác định cách phân phối package tới cả **driver và executors**; một wheel đã build không tự có mặt trên mọi executor.

Một job CI minh họa quá trình kiểm thử và build:

~~~bash
python -m pip install --upgrade build
python -m pytest tests/
python -m build --wheel --outdir dist
python -m pip hash dist/*.whl
~~~

Lệnh ví dụ mô tả thao tác local/CI; trên Windows PowerShell việc triển khai glob với lệnh ngoài cần điều chỉnh. Trong CI thực, bản thân công cụ build và test, index package, image builder và môi trường phải được pin để hạn chế drift. **Hash được tính sau build** cần được lưu trong manifest và xác minh khi tải artifact về để triển khai.

### 5.1. Tránh build tại production

Không nên để job production chạy **pip install** tự động từ package index để lấy dependency “mới nhất”, rồi build tại chỗ mỗi lần chạy. Điều này vừa tạo độ trễ và rủi ro mạng, vừa làm mất khả năng trả lời **bản nào thật sự được thực thi**. Thay vào đó, CI tạo wheel hoặc image, đẩy vào registry; deploy chỉ lấy đúng digest/version đã được phê duyệt.

Nếu dùng container để đóng gói Spark job, hãy ghim **base image digest** và dependency; đồng thời kiểm tra compatibility giữa image và Spark runtime. Một image chứa PySpark version A chưa chắc chạy an toàn trên cluster sử dụng Spark version B.

## 6. Ví dụ: bundle dự án dbt và DAG điều phối

### 6.1. dbt có những thành phần nào cần pin?

Đối với dbt, một bundle có thể chứa **models, macros, tests, seeds phù hợp, dbt_project.yml**, cùng file khóa package và dependency runtime. CI kiểm tra SQL và manifest của dự án trước khi phát hành.

Tuy nhiên, **compiled SQL và một số generated artifact của dbt có thể phụ thuộc target, adapter, environment variables và trạng thái database tại compile**. Do đó không mặc định đem manifest được compile cho dev sang prod rồi coi đó là SQL đã kiểm chứng cho prod.

Cách tiếp cận an toàn:

1. Đóng gói **source project + dependency được pin** thành một gói bất biến.
2. Cấu hình **target/profile/credentials** được cấp riêng theo môi trường, qua secret manager và deployment config.
3. Khi compile hoặc chạy ở một môi trường, ghi **source artifact digest, config revision, dbt/adapter version, target và manifest/run results** tương ứng.
4. Thực hiện kiểm tra compatibility và smoke test cho target đích; dùng gate trước khi publish data product quan trọng.

Nếu dự án có logic chọn code khác nhau theo target, tính “cùng artifact” chỉ xác nhận **cùng source bundle**. Nó **không** chứng minh compiled SQL hay hành vi thực thi giống hệt giữa hai môi trường. Cần theo dõi phần khác biệt và tránh nhánh nghiệp vụ ẩn theo target khi có thể.

### 6.2. DAG điều phối được ghim ra sao?

Một DAG có thể gọi ba loại công việc: ingestion image, Spark wheel và dbt bundle. Thay vì cấu hình “latest”, deploy manifest nên pin **định danh bất biến của từng component**.

~~~yaml
pipeline_release:
  id: orders-analytics-2.1.0
  components:
    ingest:
      artifact_ref: registry.example/orders-ingest@sha256:DIGEST_INGEST
    spark_transform:
      artifact_ref: registry.example/orders-spark@sha256:DIGEST_SPARK
    dbt_project:
      artifact_ref: artifact://orders-dbt/releases/2.1.0
      checksum_ref: registry.example/checksums/orders-dbt-2.1.0
    orchestrator:
      dag_bundle_ref: artifact://orders-dags/releases/2.1.0
      checksum_ref: registry.example/checksums/orders-dags-2.1.0
  contract:
    id: orders.created
    version: 1.4.0
~~~

Những URI và digest viết hoa là **placeholder** để mô tả cấu trúc. Ở triển khai thật, trường digest cần là giá trị hợp lệ do registry cấp; với gói không dùng OCI, phải ghi checksum nội dung thực tế và xác minh khi tải. Một **reference** chưa ghim hash hoặc chưa bảo đảm bất biến vẫn có thể bị thay nội dung trong tương lai.

Khi DAG được đồng bộ vào orchestrator, phải xác minh revision đang được scheduler/worker nạp. Deploy thành công gói DAG **không đủ** nếu task runtime vẫn gọi một image cũ, package Python cũ hoặc tham số sai môi trường.

## 7. Provenance: chứng minh artifact đến từ đâu

**Provenance** là bằng chứng mô tả chuỗi tạo ra artifact. Một release chất lượng cần trả lời:

- **Nguồn:** repository, Git commit, nhánh/tag và trạng thái review.
- **Build:** pipeline/build job ID, builder identity, định nghĩa build và thời điểm.
- **Vật liệu:** dependency lock, base image, package digest, schema/contract được tham chiếu.
- **Đầu ra:** tên artifact, URI registry và digest nội dung.
- **Kiểm tra:** unit/integration/contract/security scan, kết quả và phạm vi chạy.
- **Phê duyệt:** người hoặc quy trình cho phép promotion, mốc triển khai và điều kiện rollback.

Một manifest minh họa:

~~~yaml
release_id: orders-analytics-2.1.0
source:
  repository: "git.example/data/orders-analytics"
  commit: "6fc0a12"                      # minh họa
build:
  workflow_run: "ci-build-5821"
  builder_ref: "trusted-builder-v3"
  dependency_lock_digest: "sha256:LOCK_DIGEST"
artifacts:
  - name: orders-spark
    uri: "registry.example/orders-spark"
    digest: "sha256:ARTIFACT_DIGEST_A"
  - name: orders-dbt
    uri: "artifact://orders-dbt/releases/2.1.0"
    digest: "sha256:ARTIFACT_DIGEST_B"
evidence:
  test_report_ref: "reports://orders-analytics/2.1.0/tests"
  sbom_ref: "reports://orders-analytics/2.1.0/sbom"
  provenance_ref: "attestations://orders-analytics/2.1.0/build"
  contract_ref: "contracts://orders.created/1.4.0"
approved_release_state: ready_for_promotion
~~~

**Đây là schema nghiệp vụ minh họa**, chưa phải attestation theo một chuẩn cụ thể. Không có bằng chứng ký số, chỉ viết một YAML “builder là đáng tin” chưa đủ để chứng minh provenance. Hệ thống trưởng thành có thể dùng **attestation được ký bởi danh tính CI**, kiểm chứng chữ ký và mối liên kết **artifact digest ↔ build run ↔ source commit** tại điểm triển khai.

### 7.1. Vai trò của checksum, chữ ký và SBOM

| Cơ chế | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| **Hash/digest nội dung** | Bytes tải về có trùng artifact đã phê duyệt không? | Không cho biết ai đã tạo hoặc có an toàn không |
| **Chữ ký/attestation** | Bằng chứng được ký bởi danh tính được tin cậy không? | Cần kiểm chứng danh tính, chính sách và nội dung claim |
| **SBOM** | Artifact chứa những thành phần/phụ thuộc nào? | Danh sách phụ thuộc không chứng minh toàn bộ hành vi runtime hoặc mã không có lỗi |
| **Test report** | Các phép kiểm tra nào đã chạy và đạt? | Chỉ có ý nghĩa với commit/artifact và môi trường test được ghi rõ |
| **Vulnerability scan** | Có lỗ hổng đã biết trong phạm vi máy quét không? | Kết quả thay đổi theo thời gian; không chứng minh không có lỗ hổng |

Nên xem **artifact digest** là khóa liên kết các bằng chứng. Nếu test report thuộc digest A nhưng deploy digest B, không được coi B đã qua test A. Khi scan được chạy lại sau build do phát hiện lỗ hổng mới, báo cáo mới phải vẫn trỏ về digest chính xác thay vì thay đổi artifact cũ.

### 7.2. Quyền ghi và chính sách lưu giữ registry

Artifact registry nên có:

- Quyền đẩy/publish thuộc về pipeline CI đã xác thực; quyền promote/deploy tách biệt theo môi trường.
- Quy tắc không ghi đè artifact đã phát hành; tag thay đổi phải được quản trị hoặc tránh dùng tag làm khóa triển khai.
- Retention đủ để rollback và điều tra, kết hợp chính sách loại bỏ artifact không còn dùng.
- Audit cho publish, download, promotion và thay đổi quyền.
- Kiểm tra digest/chữ ký ngay khi deploy, không chỉ tại thời điểm build.

Không nên cho runtime job quyền ghi vào registry phát hành nếu nó chỉ cần tải artifact về chạy.

## 8. Cấu hình theo môi trường: khác nhau nhưng phải truy vết

Mục tiêu **tái sử dụng cùng artifact** không có nghĩa mọi môi trường dùng chung database, credential hoặc kích thước cluster. Khác biệt cấu hình phải được **khai báo, kiểm tra và truy vết**.

| Thành phần | Giữ giống giữa môi trường | Cấu hình riêng theo môi trường |
| --- | --- | --- |
| Mã Python/SQL/dbt | Artifact digest, logic đã review | Target/profile, namespace, connection |
| Data contract | Version/compatibility được release chấp nhận | Danh tính nguồn và quyền đọc trong từng môi trường |
| Resource | Cấu trúc job và giới hạn tương thích | Spark executor sizing, concurrency, quota |
| Data quality | Quy tắc nghiệp vụ cốt lõi | Ngưỡng khác nhau chỉ khi được phê duyệt và có lý do |
| Secrets | Chỉ có **reference và cơ chế nhận dạng** trong manifest | Giá trị secret thực do secret manager quản lý |
| Observability | Cùng schema log/provenance/metrics | Endpoint giám sát, tên môi trường, on-call routing |

Ví dụ YAML cấu hình deploy, được version riêng và **không chứa secret**:

~~~yaml
environment: prod
artifact:
  release_id: orders-analytics-2.1.0
  expected_digest: "sha256:ARTIFACT_DIGEST_A"
runtime:
  input_table: prod_bronze.orders
  output_table: prod_silver.orders
  spark_profile: production-standard
  secret_ref: "secret-ref://data/orders/prod"
quality:
  contract_ref: "contracts://orders.created/1.4.0"
  stop_on_schema_violation: true
~~~

Giá trị **expected_digest** là một placeholder cần thay bằng digest thật. Có thể version file cấu hình trong Git hoặc một registry riêng; sau khi merge overlay và override được phép, nên lưu **resolved config revision/checksum** vào deployment/run record. Với cấu hình chứa giá trị nhạy cảm, chỉ ghi checksum đã tính theo quy trình an toàn hoặc tham chiếu tới secret version; **không xuất giá trị secret ra log** để tạo bằng chứng.

### 8.1. Ba kiểu drift cần phát hiện

1. **Artifact drift:** staging chạy digest A, production chạy digest B dù nhãn release như nhau.
2. **Configuration drift:** file Git định nghĩa output table X nhưng UI orchestrator đang sử dụng Y.
3. **Dependency/runtime drift:** cùng wheel nhưng cluster dùng Spark/Java/adapter khác ngoài phạm vi được kiểm thử.

Các kiểm tra nên so **desired state từ deployment manifest đã duyệt** với **actual state từ control plane và run metadata**. Nếu không khớp, đưa về trạng thái cần điều tra; không “sửa” bằng cách tự sửa nhãn release để che khác biệt.

## 9. CI gate cho artifact trước khi phát hành

Đóng gói thành công chỉ chứng minh có tệp đầu ra. CI/CD cần thêm các cổng chất lượng:

| Gate | Kiểm tra | Lý do |
| --- | --- | --- |
| **Source & review** | Commit đã qua PR và branch policy | Không phát hành mã chưa được duyệt |
| **Static/unit tests** | Lint, unit tests, định dạng config | Bắt lỗi sớm trước build |
| **Schema/contract** | Reader-writer compatibility, data contract tests | Tránh phá ingestion/consumer |
| **Integration** | Spark/dbt/job tests với dữ liệu tổng hợp | Kiểm tra tương tác với runtime/warehouse |
| **Dependency & secret** | Dependency lock, SBOM, secret scan, scan lỗ hổng theo policy | Giảm nguy cơ chuỗi cung ứng và lộ bí mật |
| **Build/provenance** | Artifact digest, build run, source commit và attestation | Truy vết đúng tệp đã build |
| **Registry** | Upload bất biến, tải về và xác minh checksum | Kiểm tra lưu trữ/khả năng tiêu thụ artifact |
| **Deployment** | Phê duyệt môi trường, digest match, config schema, quyền | Không promote nhầm phiên bản hoặc môi trường |
| **Data quality** | Kiểm tra dữ liệu candidate trước publish | Job chạy được chưa chắc dữ liệu đúng |
| **Runtime & rollback** | Smoke test, metric, alert, rollback/forward plan | Bảo vệ khả năng vận hành |

**Mỗi gate cần gắn với chính artifact hoặc release manifest được promote.** Nếu chạy test trước build, phải xác nhận build xuất phát đúng commit đã test. Với test chạy trên image/wheel, dùng chính digest sẽ promote để tránh thay dependency giữa test và deploy.

### 9.1. Minh họa chính sách promotion

~~~yaml
promotion_policy:
  release: orders-analytics-2.1.0
  required:
    - source_commit_approved
    - immutable_artifact_digest_present
    - dependency_lock_verified
    - contract_tests_passed
    - integration_tests_passed
    - provenance_verified
    - staging_smoke_passed
  promotion:
    source: staging
    target: prod
    require_same_artifact_digest: true
    require_target_config_validation: true
    require_owner_approval_for_breaking_change: true
~~~

Đây là **pseudo-configuration** để mô tả quy tắc, không phải cú pháp GitHub Actions/GitLab/Argo hay một công cụ cụ thể. Trong hệ thống thật phải biến từng mục thành check bắt buộc và quyền chặn deploy tương ứng.

### 9.2. Trình tự phát hành và kiểm tra sau deploy

1. CI build artifact và tính digest; đẩy vào registry; phát hành metadata và test report.
2. Triển khai ở dev bằng digest; xác nhận entrypoint, kết nối và kết quả fixture.
3. Promote **chính digest đó** sang staging với cấu hình riêng; chạy integration, contract/data tests và smoke test.
4. Khi đạt gate, tạo deployment revision prod tham chiếu digest; xác minh quyền, target namespace, contract và cấu hình đã duyệt.
5. Chạy canary hoặc batch/partition giới hạn nếu phù hợp; theo dõi dữ liệu **candidate** trước khi publish cho consumer.
6. Lưu run ID, artifact digest, config checksum, input/output snapshot hoặc offset, contract version, data quality result và đường dẫn lineage.
7. Nếu có lỗi, ngừng publish/rollback hoặc roll forward theo runbook; xác minh vùng dữ liệu đã ảnh hưởng.

Không coi **deploy thành công** là **data product đã hợp lệ**. Một job có thể khởi chạy đúng image nhưng ghi thiếu đơn hàng, dùng sai timezone, không giữ uniqueness hoặc đẩy dữ liệu nhạy cảm sang đích sai.

## 10. Rollback và phục hồi: artifact không phải toàn bộ trạng thái

Giả sử image phiên bản 2.1.0 tạo dữ liệu sai vào bảng silver. Việc deploy lại image 2.0.9 có thể khôi phục logic chạy mới, nhưng **không tự xóa hay sửa dữ liệu sai đã ghi**.

| Phần trạng thái | Cơ chế quay về hoặc khắc phục | Rủi ro |
| --- | --- | --- |
| **Artifact mã** | Promote lại digest cũ đã được duyệt | Mã cũ còn tương thích schema hiện tại? |
| **Cấu hình** | Restore revision trước hoặc hotfix có review | Có thay đổi quyền, connection hoặc target không? |
| **Schema** | Migration tương thích, alias, dual-read/write | Xóa cột hoặc đổi nghĩa có thể không đảo ngược được |
| **Dữ liệu lakehouse** | Snapshot restore hoặc correction/backfill được kiểm soát | Có thể làm mất giao dịch hợp lệ sau snapshot |
| **Checkpoint streaming** | Kế hoạch state migration/replay cụ thể | Trùng, mất hoặc sai thứ tự sự kiện |
| **Downstream export** | Phát hành lại/đính chính và thông báo consumer | Người nhận đã dùng dữ liệu cũ |

Một rollback tốt phải có **phạm vi**, **người phê duyệt**, **bằng chứng trước/sau**, **khả năng chạy idempotent** và **đối soát dữ liệu**. Không xóa checkpoint streaming vì muốn “làm lại từ đầu”; checkpoint thuộc trạng thái runtime và có thể chứa thông tin offset/state không tương thích với mã cũ.

Nếu thay đổi schema đã làm bản cũ không thể chạy, có thể cần **roll forward bằng một bản sửa tương thích** cùng migration dữ liệu. Phải tạo artifact mới có digest mới và chạy lại gate phù hợp, không ghi đè artifact cũ trong registry.

## 11. Truy vết từ kết quả dữ liệu ngược về artifact

Một người dùng báo cáo doanh thu ngày 16/12/2026 sai. Câu hỏi “pipeline được triển khai phiên bản nào?” mới chỉ bắt đầu cuộc điều tra. Để có **run provenance**, cần ít nhất:

~~~yaml
run:
  run_id: orders-daily-20261216-0200
  environment: prod
  pipeline: orders_daily
  deployed_release: orders-analytics-2.1.0
  artifact_digest: "sha256:ARTIFACT_DIGEST_A"
  source_commit: "6fc0a12"
  deployment_revision: prod-deploy-207
  resolved_config_ref: config://orders/prod/revision-45
  contract_ref: "contracts://orders.created/1.4.0"
  runtime_ref: "spark-runtime://prod/profile-7"
  data_interval_start: "2026-12-15T00:00:00Z"
  data_interval_end: "2026-12-16T00:00:00Z"
  input_snapshot_ref: "snapshot://bronze.orders/813"
  output_snapshot_ref: "snapshot://silver.orders/814"
  quality_result_ref: "quality://orders-daily/20261216-0200"
  lineage_event_ref: "lineage://orders-daily/20261216-0200"
~~~

Tất cả định danh trong ví dụ là **minh họa**. Nếu job đọc nhiều nguồn hoặc nhiều schema ID, cần ghi **danh sách đầu vào và phiên bản thực sự được đọc**, cùng timestamp và offset/range phù hợp. Nếu dùng runtime UDF ngoài, API hoặc bảng tham chiếu biến động, cần theo dõi nguồn phụ thuộc ấy để giải thích thay đổi kết quả.

Một cách lần theo sự cố:

1. Từ dashboard/tập dữ liệu bị sai, xác định **table snapshot, partition, data interval** và run đã ghi nó.
2. Từ run record, lấy **artifact digest, config revision, contract version và input snapshot/offset**.
3. Từ artifact digest, tìm release manifest, CI run, source commit, dependency/SBOM và test results.
4. Đối chiếu với run trước đó: khác nhau do **artifact**, **cấu hình**, **schema/input** hay **trạng thái runtime**?
5. Dùng lineage xác định consumer downstream và kế hoạch correction/backfill, rồi ghi lại bằng chứng khắc phục.

Ngay cả khi code được pin, hai lần chạy có thể sinh output khác do dữ liệu đến muộn, API bên ngoài thay đổi, phép xử lý không xác định thứ tự, timezone hoặc trạng thái biến động. Vì vậy **artifact identity** là điều kiện cần cho khả năng điều tra, **chưa đủ** để bảo đảm kết quả bit-for-bit giống nhau.

## 12. Bài thực hành: phát hiện artifact drift trước triển khai production

**Bối cảnh giả định:** Nhóm Data Engineering phát hành **orders-analytics-2.1.0**, gồm Spark job chuẩn hóa đơn hàng và dbt mart doanh thu. CI đã kiểm thử từ Git commit **6fc0a12**; release được duyệt để promote qua môi trường. Trong bảng dưới, **D-A** và **D-B** là **nhãn tượng trưng cho hai digest nội dung khác nhau**, không phải giá trị SHA-256 hợp lệ.

| Môi trường | Release label | Source commit | Spark artifact digest | Config revision | Kiểm thử |
| --- | --- | --- | --- | --- | --- |
| **dev** | 2.1.0 | 6fc0a12 | D-A | dev-config-12 | Unit + integration PASS |
| **staging** | 2.1.0 | 6fc0a12 | D-A | stage-config-18 | Contract + data smoke PASS |
| **prod (đề xuất)** | 2.1.0 | 6fc0a12 | **D-B** | prod-config-45 | Chưa deploy |

Release manifest do CI phát hành trỏ tới **D-A**, các báo cáo kiểm thử cũng tham chiếu **D-A**. Lý do phát sinh **D-B**: một người vận hành rebuild tại máy riêng từ cùng Git commit và tải dependency có phiên bản khác. Bản đóng gói lại chưa có attestation CI; không có bằng chứng nó tương đương byte hoặc hành vi với D-A. Production dùng namespace **prod_bronze.orders** và **prod_gold.sales_daily**; staging dùng namespace riêng; cả hai được kỳ vọng dùng **cùng contract orders.created v1.4.0**.

Đồng thời, một thay đổi cấu hình mới yêu cầu nâng số executor của Spark ở production từ **4 lên 8**; không đổi logic nghiệp vụ. Chính sách nhóm cho phép cấu hình tài nguyên riêng từng môi trường nhưng yêu cầu configuration revision phải được review và smoke test.

### Yêu cầu

1. Có được deploy **D-B** vào production dưới release label **2.1.0** vì Git commit giống staging không? Giải thích bằng định danh artifact và bằng chứng kiểm thử.
2. Muốn phát hành theo nguyên tắc **build once, promote many**, hãy chỉ rõ artifact nào cần dùng tại production và những kiểm tra bắt buộc trước khi deploy.
3. Việc production dùng **8 executors**, staging dùng **4 executors** có làm mất nguyên tắc tái sử dụng artifact không? Cần kiểm tra và lưu thêm metadata nào?
4. Giả sử registry phát hiện image có tag **orders:2.1.0** bị sửa để trỏ từ D-A sang D-B. Hãy đề xuất biện pháp kỹ thuật ngăn lần sau và cách xác minh tính toàn vẹn ngay trước deploy.
5. Một run production với D-A thành công về trạng thái job nhưng ghi **11.900 đơn** trong khi baseline của batch sau dedup kỳ vọng **12.000 đơn**. Có được publish gold không? Đề xuất kiểm tra dữ liệu và đường xử lý.
6. Nếu bản phát hành gây lỗi và nhóm quyết định quay lại **2.0.9**, vì sao chỉ deploy lại digest cũ là chưa đủ? Nêu ba loại trạng thái hoặc tài sản phải xem xét.
7. Thiết kế tối thiểu một **release manifest** và một **run record** để điều tra được tình huống sau hai tuần.

### Gợi ý tự đối chiếu

**Câu 1.** **Không.** D-B khác nội dung D-A; test report và attestation thuộc D-A không thể tự chuyển sang D-B. Cùng commit không ngăn dependency hoặc builder thay đổi kết quả.

**Câu 2.** Production dùng **D-A từ registry**, đối chiếu với release manifest, xác minh checksum/chữ ký/provenance theo policy, xác nhận quality gate staging, cấu hình prod, quyền vào namespace, schema/contract và kế hoạch rollback. Nếu phải sửa mã hoặc dependencies, build artifact **mới** với danh tính và quy trình kiểm thử mới.

**Câu 3.** **Không nhất thiết.** Số executor là cấu hình runtime theo môi trường; nếu image/bundle vẫn là D-A thì nguyên tắc artifact được giữ. Tuy nhiên phải validate cấu hình, tác động đến song song hóa, tài nguyên, thứ tự và khả năng xác định của output; lưu **prod-config-45**, resolved config và runtime profile trong deployment/run record.

**Câu 4.** Bảo vệ registry khỏi ghi đè tag đã phát hành, dùng digest bất biến trong manifest và deploy, giới hạn quyền publish, xác minh attestation/digest tại điểm chạy; audit việc sửa tag. Không dùng riêng tag **orders:2.1.0** để xác định bytes.

**Câu 5.** **Chưa được tự động publish.** Số thiếu là **12.000 − 11.900 = 100 đơn**, tương đương **100 / 12.000 ≈ 0,83%** so với baseline. Cần kiểm tra định nghĩa dedup, late events, partition/window, record quarantine, completeness và số liệu tổng tiền; chỉ promote dữ liệu khi đạt quality gate hoặc có phê duyệt ngoại lệ hợp lệ.

**Câu 6.** Phải xem xét ít nhất **schema/contract hiện có**, **snapshot/partition dữ liệu đã ghi**, **checkpoint hoặc offset của streaming** nếu áp dụng, và **consumer/export đã đọc dữ liệu**. Code rollback không tự sửa dữ liệu đã phát hành; cần đối soát và correction/backfill hoặc phương án roll forward.

**Câu 7.** Release manifest tối thiểu chứa **source commit, build run/builder, artifact URI+digest, dependency lock, contract version, test report, provenance và trạng thái phê duyệt**. Run record chứa **run ID, deployed digest, config revision, runtime profile, input/output snapshot/offset, quality result, data interval, contract version và lineage link**.

## 13. Kiểm tra hồi quy và quan sát DataOps

Các test nên được giữ lại từ những sự cố packaging/deployment thật:

| Test | Điều kiện đạt | Lỗi muốn bắt |
| --- | --- | --- |
| **Digest consistency** | Dev/staging/prod tham chiếu đúng digest được promote | Rebuild lén hoặc tag trỏ sai |
| **Provenance verification** | Attestation khớp artifact digest và trusted builder | Artifact không rõ nguồn |
| **Config boundary** | Prod chỉ dùng nguồn/đích có quyền và cấu hình đã review | Ghi nhầm dev/prod |
| **Contract compatibility** | Đọc được dữ liệu/schema các version được hỗ trợ | Reader lỗi khi producer đổi schema |
| **Dependency consistency** | Runtime nằm trong dải tương thích đã kiểm thử | Lệch Spark/Java/Python/adapter |
| **Data quality** | Candidate đạt kiểm tra completeness, uniqueness, freshness và ngữ nghĩa | Job xanh nhưng dữ liệu sai |
| **Rollback rehearsal** | Có thể trở lại bản chạy an toàn và xử lý trạng thái dữ liệu | Rollback code gây lỗi thứ cấp |
| **Run provenance** | Từ output suy ra đúng artifact/config/input | Không điều tra được sự cố |

Metric hữu ích gồm **tỷ lệ deployment đúng digest**, **tỷ lệ artifact có provenance và SBOM**, **số lần cấu hình drift**, **số promotion bị chặn**, **thời gian truy nguồn một run**, **số rollback cần data correction** và **tỷ lệ candidate không đạt quality gate**.

Đừng đánh giá CI/CD chỉ bằng tốc độ deploy hoặc số build thành công. Một nền tảng dữ liệu trưởng thành còn cần chứng minh **đúng artifact đã được review và kiểm thử thực sự đang chạy**, dữ liệu được xuất bản đúng hợp đồng, và khi xảy ra sự cố có thể truy lại nguồn và khôi phục một cách có kiểm soát.

## 14. Lỗi thường gặp cần tránh

1. **Build lại tại mỗi môi trường:** dependency hoặc builder khác nhau tạo nhiều artifact cho cùng tag. Build một lần và promote cùng digest.
2. **Dùng latest hoặc tag có thể bị thay:** không thể biết chính xác bytes được triển khai. Pin digest và kiểm tra registry immutability.
3. **Lưu commit nhưng không lưu digest:** commit là nguồn mã, không chứng minh artifact cuối cùng giống nhau. Gắn digest vào release, deployment và run.
4. **Nhúng connection/secret vào image:** không thể tái sử dụng an toàn, dễ lộ thông tin. Dùng runtime configuration và secret manager.
5. **Thiếu lockfile hoặc dependency pin:** package hôm nay và ngày mai có thể khác. Pin dependencies và builder, ghi SBOM/provenance.
6. **Coi compiled dbt output luôn trung lập môi trường:** target/adapter có thể thay đổi SQL hoặc manifest. Promote source bundle bất biến và theo dõi runtime compilation.
7. **Không kiểm tra artifact tại điểm deploy:** registry hoặc tag có thể trỏ sang bản khác sau khi CI chạy. Xác minh digest/chữ ký trước khi chạy.
8. **Coi kết quả build/test trên commit là test của mọi image có cùng commit:** artifact có thể chứa dependencies khác. Liên kết test report với digest thực.
9. **Rollback code nhưng bỏ qua dữ liệu, schema và checkpoint:** phục hồi logic không tự xóa kết quả sai. Cần runbook cho data correction.
10. **Không lưu run provenance:** có release manifest nhưng không biết run nào dùng bản nào. Ghi artifact/config/input/output từ hệ thực thi.
11. **Chỉ kiểm tra trạng thái job:** Spark/dbt chạy thành công vẫn có thể xuất dữ liệu thiếu hoặc sai. Có data quality gate trước publish.
12. **Tự tin vào dấu “có SBOM” mà bỏ qua nội dung:** SBOM có thể thiếu hoặc không khớp digest. Kiểm chứng phạm vi và nguồn bằng chứng.

## 15. Câu hỏi ôn tập

1. Cùng Git commit nhưng hai image có digest khác nhau. Những thành phần nào của quy trình build có thể giải thích sự khác biệt?
2. Artifact image và data snapshot đều có version. Vì sao chúng không thể thay thế nhau khi muốn khôi phục báo cáo bị sai?
3. Bằng chứng tối thiểu nào giúp chứng minh một artifact đang chạy trên production đã được staging kiểm thử?
4. Khi nào việc đổi cấu hình theo môi trường là hợp lệ, và khi nào nó trở thành configuration drift nguy hiểm?
5. dbt source bundle có digest giống nhau ở dev và prod nhưng compiled SQL khác. Điều này có nhất thiết là vi phạm build once không? Cần ghi thêm gì để giải thích?
6. Tại sao digest và chữ ký là hai lớp bằng chứng khác nhau?
7. Khi tăng số executor Spark, điều gì có thể ảnh hưởng tới thứ tự/độ xác định của phép biến đổi và cách bạn kiểm thử?
8. Những dữ liệu nào phải có trong run provenance để truy ngược từ bảng gold về source commit, artifact, contract, cấu hình và dữ liệu đầu vào?
9. Nếu production đã ghi 100 bản ghi sai trước khi phát hiện lỗi, bạn sẽ tổ chức rollback hoặc correction thế nào để tránh mất dữ liệu hợp lệ?

**Ghi nhớ:** Đóng gói artifact trong CI/CD của Data Engineering có giá trị khi **nội dung có thể định danh bằng digest, nguồn gốc có bằng chứng, dependencies được kiểm soát, bản phát hành bất biến và được promote nguyên vẹn qua các môi trường**. Cấu hình runtime, schema, dữ liệu và checkpoint có vòng đời riêng nhưng phải được ghi cùng release/run để bảo đảm kiểm thử, vận hành, truy vết và phục hồi dữ liệu đáng tin cậy.
