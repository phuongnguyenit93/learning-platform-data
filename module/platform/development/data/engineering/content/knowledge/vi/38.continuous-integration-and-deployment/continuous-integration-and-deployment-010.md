# Lưu metadata phiên bản mã, cấu hình, artifact và lần chạy

## 1. Vì sao Data Engineering cần truy vết theo phiên bản?

Một báo cáo doanh thu sáng nay chênh so với hôm qua dù mô hình dbt vẫn mang tên **fct_revenue_daily**. Người trực hệ thống thấy pipeline chạy thành công nhưng chưa biết: mã SQL có thay đổi không, tham số lọc dữ liệu có khác không, image Spark nào được triển khai, có phải dữ liệu nguồn được cập nhật muộn hay lần chạy đã lấy một snapshot khác?

Khi đó, log kiểu “job succeeded” chưa đủ. Để giải thích một kết quả dữ liệu, hệ thống cần liên kết được **mã nguồn → cấu hình hiệu lực → artifact đã được build → bản triển khai → lần thực thi → phiên bản đầu vào và đầu ra**.

Trong phần **CI và triển khai** của Data Engineering, đây là nền tảng cho triển khai có kiểm soát, điều tra sự cố, khôi phục, backfill, kiểm toán và khả năng tái lập kết quả. Nó áp dụng cho kho dữ liệu/lakehouse, pipeline batch, tác vụ Spark, mô hình dbt, luồng streaming, orchestration và quy trình DataOps.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phiên bản **mã**, **cấu hình**, **artifact**, **deployment**, **execution** và **dữ liệu**.
2. Thiết kế metadata tối thiểu liên kết các phiên bản thành chuỗi bằng chứng từ CI/CD đến từng lần chạy.
3. Ghi, lưu và truy vấn metadata của pipeline dbt/Spark, gồm các lần chạy lại, backfill, job streaming và kiểm tra chất lượng.
4. Đặt kiểm soát về tính bất biến, bảo mật, tính đầy đủ và lưu giữ metadata để hỗ trợ truy vết và phục hồi.

## 2. Sáu khái niệm thường bị nhầm

| Khái niệm | Trả lời câu hỏi | Định danh/metadata quan trọng |
|---|---|---|
| **Phiên bản mã (source revision)** | Logic được viết trong phiên bản mã nào? | Repository, **commit SHA đầy đủ**, đường dẫn thành phần, branch/tag để tham khảo |
| **Phiên bản cấu hình (configuration revision)** | Lần chạy nhận tham số và chính sách thực tế nào? | Nguồn cấu hình, phiên bản, **digest của cấu hình hiệu lực không chứa bí mật**, môi trường, tham số runtime |
| **Artifact** | Gói/binary/image/manifest nào thực sự được build? | URI bất biến, **content digest**, loại artifact, công cụ và dependency build |
| **Deployment** | Release nào đã được đưa tới môi trường nào, khi nào? | Deployment ID, environment, artifact digest, config revision, người/quy trình phê duyệt, trạng thái |
| **Execution/run** | Tác vụ nào đã chạy với phiên bản nào, khi nào, trạng thái gì? | Run ID, attempt ID, thời điểm, trigger, trạng thái, deployment/artifact/config, đầu vào, đầu ra, quality checks |
| **Phiên bản dữ liệu** | Dữ liệu cụ thể được đọc và sinh ra từ phiên bản nào? | Dataset ID, partition/window, snapshot/commit ID, offset hoặc watermark, thời điểm phát hành |

**Commit SHA không phải artifact digest.** Một commit có thể tạo nhiều artifact nếu khác môi trường build, dependency, cờ biên dịch hoặc base image. Ngược lại, một artifact có thể được triển khai ở nhiều môi trường với cấu hình khác nhau. **Tên Docker tag, Git branch hay chữ latest là con trỏ có thể thay đổi**; muốn truy vết chính xác phải giữ định danh nội dung bất biến bên cạnh nhãn dễ đọc.

**Deployment ID không phải run ID.** Một bản triển khai có thể tạo hàng trăm lần chạy theo lịch; một lần backfill có thể chọn phiên bản khác với deployment đang phục vụ luồng thường ngày. Nếu có retry, mỗi lần thử cần nhận diện riêng để không nhầm “job chạy một lần” với “job được thử ba lần”.

### 2.1. Ví dụ để thấy sự khác biệt

Giả sử pipeline doanh thu có:

- Commit **C1**: sửa cách loại bỏ giao dịch hủy.
- Config **K1**: múi giờ Asia/Ho_Chi_Minh, cửa sổ nhận hoàn tiền trễ 2 ngày.
- Artifact **A1**: image Spark và manifest/dbt package được build từ C1.
- Deployment **D1**: đưa A1 cùng K1 vào production.
- Run **R101**: chạy lúc 07:00 để tính dữ liệu ngày trước, đọc input snapshot **S10** và ghi output snapshot **G20**.

Chiều hôm đó, nguồn hoàn tiền bổ sung dữ liệu: vẫn C1/K1/A1/D1 nhưng run backfill **R102** đọc **S11** và tạo **G21**. Nếu chỉ so Git SHA rồi kết luận kết quả phải giống nhau, ta đã bỏ qua sự khác biệt về **phiên bản dữ liệu nguồn**.

## 3. Mô hình quan hệ metadata

Một cách hình dung đơn giản:

~~~mermaid
flowchart LR
    SRC["Source revision<br/>commit SHA"] --> BUILD["CI build record"]
    CFG["Configuration revision"] --> DEP["Deployment record"]
    BUILD --> ART["Immutable artifact<br/>content digest"]
    ART --> DEP
    DEP --> RUN["Execution / attempt"]
    RUN --> IN["Input versions<br/>snapshots, offsets"]
    RUN --> OUT["Output versions<br/>table commits"]
    RUN --> TEST["Quality and freshness results"]
    RUN --> OBS["Logs / metrics / traces"]
~~~

Sơ đồ thể hiện **quan hệ truy vết**, không nhất thiết là thứ tự thời gian của mọi hệ thống. Một số pipeline nhận input trước khi run được tạo; streaming có thể chạy liên tục và phát sinh nhiều mốc checkpoint/commit. Điểm bắt buộc là từ một kết quả dữ liệu có thể lần ngược về lần thực thi và các phiên bản đã tham gia.

### 3.1. Danh mục trường cốt lõi

| Nhóm | Trường đề xuất | Vì sao cần |
|---|---|---|
| Nhận diện tài sản | **pipeline_id**, component_id, asset_id, environment | Phân biệt pipeline và dữ liệu đích giữa các môi trường |
| Source | repository_uri, commit_sha, source_path, source_ref | Biết chính xác mã nguồn và nơi thực hiện thay đổi |
| Build | build_id, started_at, builder, build_status, dependencies_ref | Biết artifact được tạo bằng quy trình nào |
| Artifact | artifact_type, artifact_uri, artifact_digest, manifest_uri | Xác định chính xác đối tượng đã triển khai |
| Config | config_revision, effective_config_digest, config_ref, parameters | Phân biệt logic giống nhau nhưng tham số khác nhau |
| Deployment | deployment_id, environment, deployed_at, approval_ref, previous_deployment_id | Truy vết release và đường rollback |
| Run | run_id, attempt_id, logical_date/window, trigger, start/end, status | Phân biệt lịch nghiệp vụ và thời gian chạy thực |
| Đầu vào | source_asset_id, snapshot_id hoặc offset range, partition, watermark | Xác định tập dữ liệu đã đọc |
| Đầu ra | target_asset_id, snapshot/commit ID, partition, schema_version | Xác định kết quả thực sự được công bố |
| Chất lượng | test suite/version, pass/fail, metric reference, freshness result | Phân biệt chạy xong với kết quả đủ điều kiện sử dụng |
| Quan sát/kiểm toán | log_ref, trace_id, incident_id, operator/action | Mở lại bằng chứng phục vụ điều tra |

Không phải nền tảng nào cũng có snapshot ID. Khi thiếu tính năng phiên bản hóa dữ liệu, phải ghi ít nhất **phạm vi đầu vào, bản xuất hoặc mốc ghi nhận** kèm giới hạn về khả năng tái lập. Chỉ lưu câu “đọc bảng orders” không xác định được nội dung bảng tại thời điểm chạy.

### 3.2. Định danh ổn định và liên kết

- **pipeline_id/asset_id:** định danh logic bền vững, ví dụ **revenue_daily** và **lakehouse.gold.revenue_daily**.
- **build_id/deployment_id/run_id:** định danh duy nhất của mỗi sự kiện trong hệ thống cụ thể; thường cần thêm môi trường hoặc namespace.
- **attempt_id:** định danh riêng cho mỗi retry; không ghi đè toàn bộ lịch sử thất bại bằng trạng thái của lần thử sau.
- **commit_sha/digest/snapshot_id:** định danh nội dung hoặc phiên bản; giữ nguyên giá trị gốc từ hệ thống tạo ra.

Các hệ thống có thể dùng từ ngữ khác nhau cho “run”. Nếu orchestrator gán **logical date** cho một kỳ báo cáo, cần lưu thêm **actual start time**, **end time** và **trigger type**. Logical date là kỳ dữ liệu được xử lý, **không phải** mặc nhiên là lúc chương trình chạy.

## 4. Thu thập metadata ở đúng thời điểm

Metadata nên được ghi ngay ở bước sinh ra sự kiện; bổ sung bằng cách “đoán ngược” từ dashboard sau nhiều tháng dễ sai.

| Giai đoạn | Hệ thống sinh metadata | Ghi gì | Thời điểm ghi |
|---|---|---|---|
| **Commit và pull request** | Git và hệ thống review | SHA, tác giả/duyệt thay đổi, liên kết PR/ADR | Khi commit, merge hoặc phát hành |
| **CI build/test** | CI runner | Build ID, commit, tool/dependency versions, artifact digest, test results | Khi build hoàn tất, kể cả build thất bại |
| **CD deploy** | Công cụ triển khai | Environment, release, artifact digest, config revision, approval, trạng thái | Trước và sau triển khai |
| **Khởi động run** | Orchestrator/runner | Run/attempt ID, release/config sử dụng, logical date, trigger, tham số | Trước khi đọc/ghi dữ liệu hoặc khi run được khởi tạo |
| **Đọc/ghi dữ liệu** | Adapter lưu trữ, Spark/dbt, lakehouse | Input snapshot/offset, output commit/partition, schema version | Sau khi xác nhận các thao tác thực tế |
| **Hoàn tất run** | Runner, kiểm thử, DataOps | Kết quả, lỗi, quality checks, metrics và log URI | Trong nhánh success, failure hoặc canceled |

Ở bước build nên ưu tiên **build once, promote the same artifact** qua các môi trường khi mô hình triển khai cho phép. Nếu build lại cho production, phải ghi **build mới và digest mới**; không mô tả như cùng một artifact chỉ vì chung Git tag.

### 4.1. Lưu cấu hình hiệu lực, không chỉ file gốc

Cấu hình chạy có thể đến từ file YAML, biến môi trường, tham số orchestrator, data contract, feature flag hoặc override lúc backfill. Phiên bản file cấu hình trong Git **chưa chắc phản ánh** toàn bộ giá trị mà ứng dụng đã nhận.

Thiết kế cần ghi:

1. **config_ref:** tham chiếu đến nguồn cấu hình đã kiểm soát phiên bản.
2. **effective_config_digest:** checksum của biểu diễn chuẩn hóa của phần cấu hình không nhạy cảm thực sự được áp dụng.
3. **effective_parameters:** các tham số quan trọng cho kết quả, ví dụ timezone, batch window, chiến lược incremental, ngưỡng độ mới.
4. **secret reference/version:** tham chiếu được phân quyền tới secret manager khi cần tái hiện môi trường; **không** lưu giá trị secret trong manifest/run metadata.
5. **override và nguồn gốc:** ai/điều gì cung cấp tham số thay thế, vào thời điểm nào, có được phê duyệt không.

Một **digest** chỉ hữu ích khi quy ước cách chuẩn hóa cấu hình trước khi tính nhất quán. Hai file YAML có thứ tự key khác nhau có thể tương đương về ý nghĩa nhưng khác checksum byte; đội phát triển cần công bố rõ digest tính trên **file nguyên bản** hay **cấu hình chuẩn hóa đã được áp dụng**. Không ghi nội dung bí mật ra log chỉ để tính hash.

## 5. Ví dụ: bản ghi release và lần thực thi

Các ID, địa chỉ, timestamp và giá trị digest sau đây đều **giả định** để minh họa cấu trúc, không phải bản ghi sản xuất. Trong thực tế, digest SHA-256 dùng đủ giá trị hex và lấy trực tiếp từ artifact registry; ở ví dụ dùng chuỗi lặp dễ nhận diện.

### 5.1. Release manifest ở thời điểm deploy

~~~yaml
release_id: rel-2026-12-16-001
pipeline_id: revenue_daily
environment: production
source:
  repository: git.example.invalid/data/revenue-platform
  commit_sha: "1111111111111111111111111111111111111111"
  source_ref: refs/tags/v1.8.0
build:
  build_id: build-2401
  toolchain_ref: toolchains/spark-dbt-v4
  tests_status: passed
artifact:
  type: container_image
  uri: registry.example.invalid/revenue@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
configuration:
  config_ref: configs/revenue/prod/v3
  effective_config_digest: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  timezone: Asia/Ho_Chi_Minh
  late_refund_window_days: 2
  secret_reference: managed-secret-reference-only
deployment:
  deployed_at: "2026-12-16T06:30:00+07:00"
  approval_ref: change-approval-482
  previous_release_id: rel-2026-12-12-005
  status: succeeded
~~~

**Tại sao cần cả digest lẫn URI?** URI hướng người vận hành đến nơi lấy artifact. Digest xác định nội dung để phát hiện con trỏ đã thay đổi. Khi artifact registry chỉ giữ một tag có thể bị ghi đè, không đủ bảo đảm rằng người vận hành lấy được đúng image của bản phát hành cũ.

**Tại sao cần trạng thái deploy?** Một bản build hợp lệ có thể triển khai thất bại. Metadata phải phân biệt **artifact đã được build**, **deployment đã được yêu cầu**, **deployment thành công** và **release thực sự đang phục vụ môi trường**.

### 5.2. Bản ghi run sau khi thực thi

~~~json
{
  "pipeline_id": "revenue_daily",
  "environment": "production",
  "run_id": "run-2026-12-16-0700",
  "attempt_id": "run-2026-12-16-0700-attempt-1",
  "logical_date": "2026-12-15",
  "trigger": "scheduled",
  "started_at": "2026-12-16T07:00:02+07:00",
  "ended_at": "2026-12-16T07:17:10+07:00",
  "status": "succeeded",
  "release_id": "rel-2026-12-16-001",
  "effective_config_digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "inputs": [
    {
      "asset_id": "lakehouse.silver.orders_clean",
      "snapshot_id": "snapshot-901",
      "partition": "2026-12-15"
    },
    {
      "asset_id": "lakehouse.silver.refunds_clean",
      "snapshot_id": "snapshot-441",
      "partition": "2026-12-15"
    }
  ],
  "outputs": [
    {
      "asset_id": "lakehouse.gold.revenue_daily",
      "snapshot_id": "snapshot-1201",
      "partition": "2026-12-15"
    }
  ],
  "quality": {
    "suite_ref": "quality/revenue/v5",
    "status": "passed",
    "result_ref": "observability.example.invalid/runs/run-2026-12-16-0700"
  },
  "execution_log_ref": "logs.example.invalid/revenue/run-2026-12-16-0700"
}
~~~

Bản ghi này nối được một phân vùng đầu ra với đầu vào, release, cấu hình và bằng chứng kiểm tra. Trong hệ thống thật, **run ID và URI phải chỉ tới bản ghi còn truy cập được** với quyền phù hợp. Việc điền chuỗi **status: succeeded** chưa chứng minh dữ liệu đúng; trạng thái kiểm tra chất lượng và đối soát cần ghi riêng.

### 5.3. Retry phải được lưu dưới attempt riêng

Ví dụ run **R200** được thử hai lần:

| Run | Attempt | Kết quả | Ý nghĩa |
|---|---|---|---|
| R200 | A1 | Failed lúc 07:12 | Thất bại do thiếu quyền đọc một nguồn |
| R200 | A2 | Succeeded lúc 07:30 | Chạy lại sau khi khôi phục quyền |

Không xóa bản ghi A1 chỉ vì A2 thành công; lỗi ban đầu rất hữu ích khi điều tra sự cố. Run có thể có trạng thái tổng cuối cùng là **succeeded**, nhưng cần giữ lịch sử từng attempt, thông số áp dụng và xác nhận rằng lần thử thứ hai không tạo đầu ra trùng. Nếu retry thay đổi config hoặc artifact, phải ghi rõ sự khác biệt thay vì mặc định mọi attempt cùng phiên bản.

## 6. Thiết kế nơi lưu metadata và bất biến

Một hệ thống khả dụng thường có hai tầng:

- **Tầng bản ghi bất biến hoặc append-only:** build, release, deployment event, run/attempt và phiên bản dữ liệu được ghi bằng ID ổn định; sửa lỗi bằng sự kiện bổ sung hoặc bản sửa có lưu lịch sử.
- **Tầng chỉ mục/truy vấn:** bảng hoặc API cho biết pipeline nào đang chạy, run gần nhất, release production hiện hành và liên kết tới log/catalog. Đây là góc nhìn được tổng hợp từ bản ghi gốc.

Không nhất thiết mọi tổ chức phải dùng event sourcing. Điều cần giữ là **khả năng tra lại trạng thái tại thời điểm sự kiện** và tránh ghi đè bằng dữ liệu hiện tại làm mất lịch sử.

### 6.1. Bảng dữ liệu khái niệm

| Bảng/collection | Khóa chính | Khóa tham chiếu quan trọng |
|---|---|---|
| **builds** | build_id | commit_sha, artifact_digest, toolchain_ref |
| **artifacts** | artifact_digest | artifact_uri, build_id |
| **deployments** | deployment_id | artifact_digest, config_revision, environment, release_id |
| **runs** | run_id | pipeline_id, deployment_id, logical_date, trigger |
| **run_attempts** | attempt_id | run_id, actual_config_digest, status, timestamps |
| **run_inputs** | run_id + input_asset_id + version_ref | snapshot/offset/window đã đọc |
| **run_outputs** | run_id + output_asset_id + version_ref | commit/snapshot, partition đã ghi |
| **run_checks** | run_id + check_id + check_version | trạng thái, result_ref, thời điểm |

Schema trên chỉ là thiết kế minh họa. Với nhiều namespace hoặc môi trường, khóa toàn cục có thể cần thêm account, tenant hoặc environment. Trong thực tế nên có ràng buộc tham chiếu và kiểm tra định danh để run không tham chiếu tới release/artifact chưa tồn tại.

### 6.2. Đảm bảo tính toàn vẹn

1. **Build ID liên kết đúng commit và digest.** Cùng một digest có thể được tái sử dụng, nhưng không suy ngược tùy tiện rằng mọi bản ghi digest đó đều xuất phát từ một lần build duy nhất.
2. **Artifact được lưu bất biến và kiểm tra digest khi lấy ra.** Gắn chữ ký/phê duyệt và chính sách provenance nếu tổ chức yêu cầu.
3. **Deployment luôn ghi digest thực tế đã phát hành** và trạng thái sau triển khai; không chỉ ghi tên tag dự kiến.
4. **Run lưu release và config thực tế tại lúc bắt đầu**, sau đó bổ sung input/output đã quan sát được.
5. **Bản ghi có timestamp, người/hệ thống tạo, trạng thái và dấu vết thay đổi** để phát hiện sự kiện thiếu hoặc ghi muộn.
6. **Giữ bản ghi lỗi và hủy**, không chỉ lưu các run thành công. Điều tra cần thấy sự kiện xảy ra trước phục hồi.

Trường hợp metadata được ghi bất đồng bộ, run có thể đã kết thúc trước khi một hệ thống nhận đủ thông tin. Cần quy định **trạng thái tạm thời/incomplete**, retry ghi metadata có tính idempotent và kiểm tra đối soát sau cùng. Không nên coi bản ghi thiếu input snapshot là hợp lệ chỉ vì run báo thành công.

## 7. Tích hợp dbt, Spark và hệ thống điều phối

### 7.1. Với dbt

Một quy trình dbt có thể tạo nhiều artifact kỹ thuật, thường gồm:

- **manifest.json:** mô tả cấu trúc dự án đã parse, model, dependency và thông tin cấu hình/định nghĩa được dbt ghi nhận.
- **run_results.json:** kết quả của tác vụ thực thi/kiểm thử tương ứng với invocation, gồm trạng thái và thời gian cho các node được chạy.
- **Catalog/artifacts khác:** bổ sung thông tin schema, tài liệu hoặc dữ liệu quan sát tùy thao tác, adapter và cấu hình.

Nên lưu các artifact này cùng **dbt invocation ID**, **commit SHA**, **version dbt/adapter**, **target/environment** và run ID của orchestrator. Bản build dbt cần ánh xạ được từ model logic tới model đã chạy thật; một manifest được sinh ở CI **không tự chứng minh** production đã chạy theo manifest đó.

Ví dụ, mô hình **fct_revenue_daily** được chạy trong một workflow có Spark upstream. Hệ thống metadata có thể ghi **dbt invocation ID** vào attempt của bước dbt, còn **orchestrator run ID** đại diện toàn luồng. Khi model thất bại, người trực mở đúng run_results và liên hệ log với input snapshot của Silver.

**Lưu ý bảo mật:** artifact dbt có thể chứa SQL đã biên dịch, tham số, tên đối tượng hoặc cấu hình nội bộ. Kiểm tra nội dung và phân quyền nơi lưu artifact; không tự động phát hành chúng lên kho tài liệu công khai.

### 7.2. Với Spark

Một Spark job có thể ghi:

- Spark application ID, orchestrator run/attempt ID và phiên bản code/image;
- phiên bản Spark, Java/Python và dependency quan trọng nếu ảnh hưởng đến kết quả;
- tham số truyền vào, timezone, cấu hình shuffle hoặc resource liên quan để giải thích hiệu năng;
- các phiên bản bảng nguồn, phạm vi partition, checkpoint/offset đã dùng;
- output commit/snapshot, chất lượng dữ liệu và tham chiếu Spark event log.

Metadata phải phản ánh **công việc thực tế**, không chỉ cấu hình dự kiến. Ví dụ, câu lệnh đọc bảng không có time travel có thể thấy một phiên bản dữ liệu khác giữa hai lần chạy. Muốn so sánh chính xác cần lưu snapshot được đọc hoặc thiết kế đầu vào bất biến.

### 7.3. Với orchestration

Orchestrator là điểm phù hợp để tạo **run ID** toàn pipeline, lưu **logical date**, **trigger**, **deployment/config ref** và tổng hợp kết quả các bước. Mỗi step vẫn cần ID/attempt riêng: sự cố có thể nằm ở ingestion, transform, dbt test hay publish.

Khi chạy thủ công hoặc backfill, lưu **người hoặc hệ thống khởi chạy**, **lý do**, **khoảng dữ liệu**, **tham số override**, **phê duyệt liên quan** và **liên kết incident/change request**. Không để backfill xuất hiện như một lần chạy theo lịch thông thường.

## 8. Dữ liệu đầu vào và đầu ra cũng phải có phiên bản

Một trong những sai lầm phổ biến là phiên bản mã và container được lưu rất kỹ, nhưng metadata chỉ ghi **input table name** mà không biết nội dung dữ liệu ở thời điểm xử lý.

### 8.1. Batch và lakehouse

Với bảng hỗ trợ snapshot/commit (tùy table format), nên ghi:

- **Asset ID** của bảng, schema version và **snapshot/commit ID** đã đọc;
- phân vùng hoặc khoảng thời gian được xử lý, đồng thời ghi rõ timezone;
- thời điểm đánh dấu watermark nếu việc nạp incremental phụ thuộc vào watermark;
- **output snapshot/commit ID** sau khi dữ liệu được ghi thành công;
- quan hệ lineage ở cấp tài sản và, khi có thể, cấp run.

Snapshot ID giúp tìm đúng ảnh chụp dữ liệu **khi còn được hệ thống lưu giữ**. Nếu snapshot đã bị dọn theo retention, metadata vẫn còn bằng chứng lịch sử nhưng không bảo đảm có thể đọc lại dữ liệu cũ.

### 8.2. Streaming

Job streaming có thể chạy nhiều ngày mà không kết thúc theo một run hằng ngày. Vì vậy có thể dùng:

- **deployment/run segment** nhận diện tiến trình đang chạy với image/config nào;
- **micro-batch/epoch ID** và khoảng **offset** theo topic/partition hoặc định danh nguồn tương đương;
- **checkpoint version/location** kèm chính sách truy cập;
- **watermark/event-time cutoff** đã áp dụng;
- **output commit/snapshot** tương ứng với micro-batch hoặc khoảng offset;
- lịch sử **restart/rebalance/config change** nếu chúng ảnh hưởng đến tiến trình.

Offset là vị trí trong log nguồn, **không luôn đồng nghĩa** toàn bộ dữ liệu nguồn còn có thể replay: retention của broker, compaction, thay đổi schema hoặc hệ thống ngoài có thể ngăn tái phát. Ghi checkpoint path mà không có quyền và chính sách lưu thích hợp cũng chưa đủ để phục hồi.

### 8.3. Chất lượng và trạng thái công bố

Một run kỹ thuật **succeeded** nhưng test **failed** không nên tự động được xem như dữ liệu đủ điều kiện công bố. Hãy tách:

- **execution_status:** job hoàn thành, lỗi hay hủy;
- **validation_status:** kiểm tra chất lượng, đối soát và freshness có đạt không;
- **publication_status:** dữ liệu đã được công bố/được phép sử dụng, tạm giữ hay đã bị thu hồi.

Cần ghi **phiên bản bộ kiểm thử**. Hai lần chạy có cùng dữ liệu và cùng mã nhưng khác bộ quy tắc chất lượng có thể cho kết luận pass/fail khác nhau.

## 9. Truy vết một sự cố và quyết định rollback

Giả sử Finance phát hiện **gold.revenue_daily** cho ngày 2026-12-15 tăng bất thường sau lần chạy lúc 07:00 ngày 2026-12-16. Hệ thống có hai bản ghi:

| Trường | Run R101 (trước) | Run R102 (sau) |
|---|---|---|
| Commit SHA | C1 | C1 |
| Artifact digest | A1 | A1 |
| Config digest | K1 | K2 |
| Input orders snapshot | S10 | S10 |
| Input refunds snapshot | F10 | F11 |
| Output snapshot | G20 | G21 |
| Validation | Passed | Failed: doanh thu chênh đối soát |

Kết luận đầu tiên phải là: **mã và artifact không đổi; cấu hình và snapshot hoàn tiền đã đổi**. Chưa thể biết nguyên nhân là cửa sổ nhận refund mới trong K2, dữ liệu của F11 hay sự tương tác giữa hai yếu tố. Cần kiểm tra lần lượt thay đổi cấu hình, chênh lệch dữ liệu nguồn, kết quả kiểm thử và quan hệ giữa những thay đổi.

Quy trình xử lý có cơ sở:

1. **Đóng băng việc công bố** dữ liệu chưa đạt kiểm tra theo quy trình, ghi incident và các ID đã liên quan.
2. **Đối chiếu metadata:** commit, artifact, config, input snapshot, quality suite và output snapshot; không chỉ nhìn log thành công.
3. **Phân biệt nguyên nhân:** có thể thử chạy trên môi trường được phép với một yếu tố được cố định; kiểm chứng tính tái lập trước khi kết luận.
4. **Lựa chọn khôi phục:** nếu K2 gây sai, xem xét phục hồi config K1; nếu F11 chứa bản ghi nguồn lỗi, xử lý hoặc cô lập nguồn và tính lại theo quy tắc được duyệt.
5. **Xác nhận dữ liệu:** so với số liệu đối soát, kiểm tra downstream và ghi rõ output version mới trước khi phát hành lại.
6. **Ghi lại hành động:** run ID khôi phục, release/config được dùng, input/output version, kiểm thử, phê duyệt và thời gian đóng sự cố.

**Rollback code không tự động rollback dữ liệu.** Khi bảng gold đã được ghi bằng phiên bản sai, việc triển khai lại image cũ không xóa hoặc sửa những bản ghi đã công bố. Phải có kế hoạch khôi phục dữ liệu, kiểm tra chiến lược incremental, chống trùng, ảnh hưởng đến downstream và quyền phê duyệt. Ngược lại, rollback dữ liệu mà không ghi lại phiên bản code/config đang chạy có thể khiến lỗi xuất hiện lần nữa ở lần chạy tiếp theo.

## 10. Kiểm tra tự động trong CI/CD và DataOps

Để metadata tin cậy, cần kiểm tra **tại thời điểm tạo** và **sau khi chạy**.

| Thời điểm | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| CI | Commit SHA đầy đủ; build ID; artifact digest; dependency/toolchain reference | Artifact truy về được mã và môi trường build |
| CI | Manifest hợp lệ về cấu trúc; không có secret, token hoặc dữ liệu khách hàng trong log | Metadata an toàn, có thể đọc bằng máy |
| CD | Digest artifact thực sự triển khai khớp manifest; config revision và môi trường được ghi | Không triển khai nhầm nội dung từ tag thay đổi |
| CD | Quyền phê duyệt, mục tiêu deploy và đường rollback được liên kết | Có bằng chứng về phát hành và hướng khôi phục |
| Run start | Run ID và attempt ID riêng, release/config/trigger/logical date được gắn | Biết chính xác tác vụ được yêu cầu như thế nào |
| Run finish | Input/output version, quality results, logs và status đầy đủ | Có chuỗi provenance để điều tra kết quả |
| DataOps | Phát hiện run thiếu release ref, thiếu snapshot, thiếu quality result hoặc metadata ghi muộn | Cảnh báo và xử lý metadata không đầy đủ |
| Định kỳ | Kiểm tra artifact/URI còn truy cập được, retention và phân quyền | Bằng chứng vẫn sử dụng được trong thời hạn quy định |

### 10.1. Mẫu mã kiểm tra tính đầy đủ

Đây là **Python minh họa cho một quy tắc kiểm tra metadata đã thu thập**, không phải chương trình hoàn chỉnh kết nối với orchestrator:

~~~python
def validate_run_record(record: dict) -> list[str]:
    required = [
        "pipeline_id",
        "run_id",
        "attempt_id",
        "release_id",
        "effective_config_digest",
        "started_at",
        "status",
    ]

    errors = [
        f"Thiếu {name}"
        for name in required
        if not record.get(name)
    ]

    if record.get("status") == "succeeded":
        if not record.get("ended_at"):
            errors.append("Run thành công phải có ended_at")
        if not record.get("inputs"):
            errors.append("Run thành công thiếu input provenance")
        if not record.get("outputs"):
            errors.append("Run thành công thiếu output provenance")
        if not record.get("quality"):
            errors.append("Run thành công thiếu quality result")

    return errors
~~~

Kiểm tra trên **không chứng minh** tính đúng của toàn bộ trường. Trong production cần schema version, kiểu dữ liệu, thời điểm hợp lệ, liên kết ID có tồn tại, checksum thực, kiểm soát thông tin nhạy cảm và trường hợp pipeline cố tình không tạo output (ví dụ run kiểm tra hoặc dry-run). Không giả định tất cả job thành công luôn tạo một bảng đích.

### 10.2. Truy vấn metadata minh họa

Với mô hình lưu trữ giả định có bảng **runs** và **deployments**, truy vấn sau giúp tìm các run thành công mà thiếu phiên bản cấu hình:

~~~sql
SELECT
    r.pipeline_id,
    r.run_id,
    r.started_at,
    r.release_id
FROM runs AS r
WHERE r.status = 'succeeded'
  AND r.environment = 'production'
  AND (
    r.effective_config_digest IS NULL
    OR TRIM(r.effective_config_digest) = ''
  );
~~~

Schema bảng **runs** là minh họa; khi triển khai có thể dùng database riêng, catalog, API orchestrator hoặc metadata store. Cần định nghĩa các loại run ngoại lệ để tránh báo động giả.

## 11. Quy tắc bảo mật và lưu giữ metadata

Metadata có vẻ chỉ là “thông tin về dữ liệu”, nhưng một số trường có thể bộc lộ **tên bảng nhạy cảm, kiến trúc nội bộ, truy vấn SQL, đường dẫn hệ thống, tài khoản hoặc lịch xử lý**. Vì vậy:

- **Không lưu mật khẩu, API key, private key hoặc giá trị secret** trong release manifest, artifact hay run record. Chỉ giữ tham chiếu tới secret manager và phiên bản khi cần, với quyền xem phù hợp.
- **Tách metadata công khai nội bộ với metadata hạn chế:** mọi người có thể cần biết bản phát hành và trạng thái, nhưng SQL chứa thông tin nhạy cảm, log lỗi hoặc đường dẫn truy cập sản xuất có thể chỉ dành cho đội vận hành.
- **Không đưa bản ghi khách hàng vào log minh họa:** lưu số lượng, mã lỗi, schema, hash an toàn theo chính sách và ID tương quan khi thích hợp.
- **Có chính sách retention riêng** cho metadata, artifact, bản ghi kiểm thử và dữ liệu nguồn; các thời hạn có thể khác nhau. Lưu manifest lâu hơn dữ liệu không bảo đảm chạy lại được nếu input snapshot đã hết hạn.
- **Ghi nhận quyền truy cập và thay đổi metadata:** ai đọc/sửa bản ghi nhạy cảm, khi nào và vì sao nếu hệ thống yêu cầu kiểm toán.
- **Bảo đảm liên kết không bị mục nát:** giữ artifact trong registry có chính sách retention, backup metadata cần thiết và kiểm tra những URI được runbook/incident dùng để điều tra.

Không nên nhúng nguyên chuỗi connection string vào effective configuration dù đã bỏ password, vì có thể chứa thông tin nội bộ hoặc giá trị nhạy cảm khác. Tùy chính sách, chỉ ghi mã cấu hình, digest và một số tham số nghiệp vụ đã được phép công bố.

## 12. Các bẫy về khả năng tái lập

| Tình huống | Vì sao metadata thường chưa đủ | Cách cải thiện |
|---|---|---|
| Cùng Git SHA nhưng kết quả khác | Dependency, config, timezone, dữ liệu nguồn hoặc runtime khác | Ghi artifact digest, effective config, toolchain và input snapshot |
| Cùng artifact nhưng chạy lại ra khác | Input thay đổi, thứ tự xử lý, random seed, API ngoài, dữ liệu đến muộn | Định danh đầu vào, ghi các yếu tố phi xác định và kiểm tra độ ổn định |
| Chỉ giữ tag latest | Tag có thể trỏ sang image mới | Lưu digest bất biến cùng URI |
| Chỉ giữ tên file cấu hình | Override runtime có thể thay giá trị | Ghi digest cấu hình hiệu lực và tham số đã cho phép |
| Retry ghi đè run cũ | Mất bằng chứng lần thử thất bại và thay đổi tham số | Lưu attempt riêng, có mốc thời gian và trạng thái |
| Chỉ lưu logical date | Không biết run thực chạy lúc nào hoặc backfill lúc nào | Lưu trigger, started_at, ended_at và khoảng xử lý |
| Chỉ lưu version của bảng nguồn hiện tại | Không biết run đã đọc snapshot nào | Ghi input snapshot/commit/offset tại lúc xử lý |
| Đánh đồng job succeeded với dữ liệu đúng | DQ test, đối soát và publish có thể thất bại | Lưu riêng execution, validation và publication status |
| Lưu digest nhưng xóa artifact sớm | Không thể lấy lại đúng gói đã phát hành | Quy định retention artifact và kiểm tra khả năng truy xuất |
| Bỏ qua schema version của metadata | Tool mới không đọc đúng run record cũ | Version hóa schema, quy tắc tương thích và migration |

**Giới hạn quan trọng:** có đủ metadata là điều kiện rất hữu ích để truy vết, nhưng **không bảo đảm** kết quả chạy lại trùng từng byte. Điều đó còn phụ thuộc tính xác định của phép tính, quyền truy cập dữ liệu gốc, snapshot còn tồn tại, môi trường runtime và trạng thái hệ thống ngoài.

## 13. Bài thực hành: tìm nguyên nhân kết quả doanh thu thay đổi

### Tình huống

Pipeline **revenue_daily** chạy dbt để tính bảng gold sau khi Spark chuẩn hóa đơn hàng/hoàn tiền. Finance yêu cầu dữ liệu của ngày trước sẵn sàng trước **08:30 Asia/Ho_Chi_Minh**. Orchestrator có metadata sau:

| Thuộc tính | Run A | Run B | Run C |
|---|---|---|---|
| Run ID | R501 | R502 | R503 |
| Loại kích hoạt | Scheduled | Manual backfill | Scheduled |
| Logical date | 2026-12-14 | 2026-12-14 | 2026-12-15 |
| Commit | C7 | C7 | C8 |
| Artifact digest | A7 | A7 | A8 |
| Config digest | K3 | K4 | K4 |
| Orders snapshot | O31 | O31 | O32 |
| Refunds snapshot | F21 | F22 | F22 |
| Output snapshot | G41 | G42 | G43 |
| Execution | Succeeded | Succeeded | Succeeded |
| Validation | Passed | Failed | Passed |

Giả định **C7/C8, A7/A8, K3/K4** là các định danh trừu tượng được hệ thống lưu bản đầy đủ; snapshot nào cũng được tham chiếu trong metadata. Run B được yêu cầu để tính lại ngày 2026-12-14 vì hoàn tiền đến muộn; B vẫn tạo output dù kiểm tra chất lượng không đạt. Chính sách công bố yêu cầu cả execution lẫn validation đều đạt.

### Yêu cầu thực hành

1. Có thể kết luận Run B khác Run A do thay đổi mã không? Nêu **tất cả yếu tố đã đổi** giữa hai run và yếu tố còn giữ nguyên.
2. Run B có nên được đánh dấu **published** không, dù execution thành công? Cần lưu thêm thông tin nào để điều tra?
3. Muốn tái hiện Run A, cần lấy những định danh phiên bản nào và cần xác minh thêm điều kiện gì?
4. Giả sử attempt đầu của Run C thất bại, attempt sau thành công. Đề xuất cách lưu để không mất lịch sử thất bại.
5. Đề xuất ít nhất **ba kiểm tra tự động** để bảo đảm các bản ghi run và release có đủ metadata.

### Gợi ý tự đối chiếu

**1.** A và B cùng commit C7, artifact A7, orders O31 và cùng kỳ báo cáo. B khác **cấu hình K4 thay K3** và **refunds snapshot F22 thay F21**; output cũng chuyển từ G41 sang G42. Chưa thể quy nguyên nhân chất lượng thất bại cho một trong hai yếu tố khi chưa có bằng chứng so sánh.

**2.** B không nên công bố theo chính sách đã nêu, vì **validation failed**. Cần lưu loại kiểm tra thất bại, kết quả đối soát, version của bộ quality test, log/incident, quyền phê duyệt và trạng thái publication riêng.

**3.** Cần commit đầy đủ của C7, artifact digest và nội dung A7, cấu hình hiệu lực K3, input snapshots O31/F21, tham số chạy, lịch/ngày nghiệp vụ, phiên bản dependency/runtime, bộ kiểm thử và quy tắc ghi đầu ra. Phải xác minh snapshots và artifact vẫn tồn tại, có quyền đọc và phép tính đủ xác định.

**4.** Ghi Run C là **R503**, attempt **R503-A1 failed** và **R503-A2 succeeded**, mỗi attempt có timestamp, lỗi, log URI, release/config và input/output thực tế. Ghi trạng thái tổng của R503 riêng.

**5.** Kiểm tra tham chiếu release tới artifact digest và commit hợp lệ; chạy thành công phải có phiên bản input/output và quality result; mọi run có run ID/attempt ID duy nhất, logical date/trigger rõ ràng; kiểm tra chênh lệch config lúc deploy và lúc chạy.

## 14. Checklist triển khai metadata cho pipeline

- [ ] CI ghi **commit SHA đầy đủ**, build ID, toolchain/dependency và digest của artifact được tạo.
- [ ] CD ghi **deployment ID, môi trường, artifact digest thực tế**, config revision, thời điểm và kết quả triển khai.
- [ ] Run có **run ID, attempt ID, logical date, trigger, started_at, ended_at** và trạng thái riêng.
- [ ] Run được liên kết với **release và cấu hình hiệu lực** đã dùng, kể cả override khi backfill.
- [ ] Đầu vào/đầu ra lưu **asset ID và snapshot, commit, offset hoặc cửa sổ dữ liệu** phù hợp với công nghệ.
- [ ] Có **chỉ số kiểm tra chất lượng, phiên bản bộ test, trạng thái công bố** và liên kết log/metric.
- [ ] Retry, backfill, rollback và incident có lịch sử riêng, không ghi đè bằng trạng thái cuối.
- [ ] Manifest và metadata được version hóa, kiểm tra tham chiếu, có cơ chế xử lý ghi thiếu/ghi muộn.
- [ ] Artifact và metadata được lưu trong thời hạn thích hợp, có kiểm soát quyền và không chứa giá trị secret.
- [ ] Người trực có thể bắt đầu từ **một bảng/kỳ dữ liệu** và lần ngược tới run, deployment, artifact, config, source revision và input snapshot.

**Điểm cần nhớ:** phiên bản mã chỉ trả lời **logic nào được viết**; artifact cho biết **gói nào được tạo và triển khai**; cấu hình cho biết **điều kiện nào được áp dụng**; metadata lần chạy cùng phiên bản dữ liệu cho biết **điều gì thực sự xảy ra**. Chỉ khi nối được các lớp bằng định danh tin cậy, một pipeline Data Engineering mới có cơ sở vững chắc để điều tra, khôi phục và vận hành theo DataOps.
