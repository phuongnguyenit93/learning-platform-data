# Tích hợp catalog với quy trình phát triển và vận hành

## 1. Vì sao catalog phải tham gia vào vòng đời dữ liệu?

Trong Data Engineering, một bảng có thể được tạo thành công, pipeline chạy đúng lịch và dashboard vẫn hiển thị số liệu, nhưng nhóm vận hành chưa chắc trả lời được: **bảng thuộc ai, có ý nghĩa gì, dữ liệu đến từ đâu, chứa thông tin nhạy cảm hay không, thay đổi một cột sẽ ảnh hưởng đến hệ thống nào?** Data catalog giúp trả lời những câu hỏi này bằng metadata (siêu dữ liệu). Tuy nhiên, nếu catalog chỉ được cập nhật thủ công sau khi triển khai, thông tin nhanh chóng lệch khỏi hệ thống thực tế.

**Tích hợp catalog với quy trình phát triển và vận hành** là đưa việc khai báo, kiểm tra, thu thập, đồng bộ và sử dụng metadata vào các bước thường ngày: thiết kế dữ liệu, sửa mã nguồn, pull request (PR), kiểm thử, triển khai, điều phối pipeline, giám sát và xử lý sự cố. Mục tiêu là biến metadata thành một phần của sản phẩm dữ liệu có thể kiểm chứng, thay vì một trang tài liệu được viết một lần rồi bỏ quên.

Trong phạm vi **Data Engineering**, cách làm này áp dụng cho kho dữ liệu và kiến trúc lakehouse, các luồng batch hoặc streaming, công việc biến đổi bằng **dbt** và **Spark**, điều phối bằng scheduler/orchestrator, kiểm tra chất lượng dữ liệu, theo dõi lineage và các thực hành **DataOps**.

Sau bài học, người học có thể:

- Phân biệt metadata catalog với hệ thống quản lý bảng vật lý và xác định các nguồn metadata đáng tin cậy.
- Thiết kế luồng đồng bộ metadata xuyên suốt Git, CI/CD, orchestrator, công cụ biến đổi và catalog.
- Thiết lập quy tắc kiểm tra metadata trước triển khai, thu nhận lineage và trạng thái vận hành sau triển khai.
- Dùng catalog cho phân tích tác động, theo dõi chất lượng, xử lý sự cố và cải tiến mức độ tin cậy của nền tảng dữ liệu.

## 2. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Chức năng chính | Ví dụ thông tin quản lý |
| --- | --- | --- |
| **Metadata catalog phục vụ khám phá/quản trị** | Cho người dùng tìm, hiểu, đánh giá và quản trị tài sản dữ liệu | Owner, mô tả, nhãn nhạy cảm, glossary, lineage, trạng thái kiểm thử, liên kết tài liệu |
| **Metastore hoặc table catalog** | Giúp engine nhận biết và định vị bảng, schema, phiên bản/metadata vật lý | Namespace, table identifier, schema, vị trí lưu trữ, snapshot |
| **Data lineage** | Biểu diễn quan hệ phụ thuộc và luồng tạo ra dữ liệu | Bảng nguồn → tác vụ biến đổi → bảng đích; đôi khi đến mức cột |
| **Data contract** | Mô tả kỳ vọng giữa bên cung cấp và bên sử dụng dữ liệu | Tên trường, kiểu dữ liệu, tính bắt buộc, quy tắc tương thích, kỳ vọng chất lượng |
| **Data observability** | Theo dõi sức khỏe của dữ liệu và pipeline theo thời gian | Freshness, volume, tỷ lệ lỗi, schema drift, kết quả chạy, cảnh báo |

Trong lakehouse, một hệ thống có tên “catalog” có thể thực hiện nhiều chức năng. Chẳng hạn, **Iceberg REST Catalog** hỗ trợ thao tác định danh và metadata của bảng Iceberg, còn những giải pháp như **OpenMetadata** hoặc **DataHub** tập trung vào khám phá và quản trị metadata ở nhiều hệ thống. Không nên mặc định hai vai trò này tương đương hoặc tự động đồng bộ với nhau. Cần thiết kế tích hợp cụ thể và kiểm chứng các connector tương ứng.

Metadata có thể chia thành các nhóm:

1. **Kỹ thuật:** schema, kiểu dữ liệu, partition, định dạng, phiên bản, truy vấn hoặc vị trí bảng.
2. **Nghiệp vụ:** định nghĩa chỉ số, domain, thuật ngữ, người sở hữu, mô tả cột.
3. **Vận hành:** lần cập nhật gần nhất, job/run, lịch chạy, kết quả kiểm thử, cảnh báo.
4. **Quản trị:** phân loại dữ liệu, chính sách lưu giữ, quyền truy cập, mức độ tin cậy.
5. **Lineage:** nguồn, đích, phép biến đổi và quan hệ phụ thuộc.

Một tài sản dữ liệu chỉ thực sự dễ sử dụng khi người đọc kết nối được các nhóm trên. Ví dụ, tên bảng `fct_orders` không đủ để quyết định có dùng cho báo cáo doanh thu hay không; người dùng còn cần định nghĩa “đơn hàng hoàn tất”, múi giờ, độ trễ, cách xử lý hoàn tiền và owner.

## 3. Kiến trúc tích hợp theo vòng đời

Sơ đồ sau minh họa kiến trúc logic. Mũi tên biểu thị **luồng tạo/cập nhật metadata hoặc thông tin phản hồi**, không nhất thiết là đường truyền dữ liệu nghiệp vụ.

```mermaid
flowchart LR
    A["Git: SQL/dbt/Spark, YAML, data contract"] --> B["PR và CI: kiểm tra metadata, schema, test"]
    B --> C["CD: triển khai phiên bản đã duyệt"]
    C --> D["Orchestrator: Airflow hoặc hệ tương đương"]
    D --> E["Pipeline batch/stream"]
    E --> F["Warehouse / Lakehouse"]
    D --> G["Sự kiện run, trạng thái, lineage"]
    E --> G
    F --> H["Connector thu thập schema, thống kê kỹ thuật"]
    B --> I["Artifact: manifest, kết quả kiểm thử"]
    I --> J["Metadata catalog"]
    G --> J
    H --> J
    J --> K["Tìm kiếm, impact analysis, quản trị, vận hành"]
    K -. "Phản hồi vào backlog / PR" .-> A
```

### Các điểm tích hợp chính

| Giai đoạn | Metadata cần quản lý | Cơ chế thường dùng | Kết quả mong muốn |
| --- | --- | --- | --- |
| Thiết kế | Data contract, định nghĩa, owner, phân loại | YAML/SQL/schema trong Git | Có thông tin ngay khi tài sản được đề xuất |
| PR và CI | Tính hợp lệ của metadata, schema diff, test | Linter, dbt parse/build, kiểm tra policy | Ngăn thay đổi thiếu thông tin hoặc phá vỡ hợp đồng |
| CD | Commit, release, environment, phiên bản mô hình | Artifact từ build và thông tin deployment | Truy vết được mã nguồn tạo ra tài sản |
| Runtime | Run ID, job, input/output, trạng thái | OpenLineage, tích hợp orchestrator/engine | Thấy được luồng xử lý thực tế |
| Thu thập định kỳ | Bảng, cột, loại dữ liệu, tài liệu, usage | Connector/metadata ingestion | Catalog phản ánh tài sản đang tồn tại |
| Giám sát | Freshness, kết quả test, sự cố | Quality/observability integration | Cảnh báo có ngữ cảnh và owner |
| Vận hành thay đổi | Downstream dependency, tình trạng deprecation | Impact analysis, workflow phê duyệt | Giảm rủi ro khi đổi hoặc xóa bảng/cột |

**Điểm thiết kế quan trọng:** không có một nguồn duy nhất đúng cho mọi metadata. Schema vật lý nên được đối chiếu từ hệ thống lưu trữ; mô tả nghiệp vụ và ownership thường được quản lý qua Git hoặc quy trình steward; kết quả job phải đến từ hệ thống chạy thực tế. Catalog tổng hợp các nguồn đó và cần quy tắc giải quyết xung đột.

## 4. Xác định danh tính tài sản và nguồn thông tin chuẩn

Trước khi viết connector, cần thống nhất **định danh** cho dataset, job và môi trường. Nếu một bảng bị nhận diện thành ba tài sản khác nhau vì connector dùng các namespace khác nhau, lineage sẽ đứt dù từng connector hoạt động bình thường.

Một định danh có thể bao gồm:

- **Platform/system:** PostgreSQL, object storage, Spark, warehouse, hệ BI.
- **Environment:** `dev`, `staging`, `prod`; không trộn bảng thử nghiệm với bảng sản xuất.
- **Namespace:** cluster hoặc account, database, schema, bucket, project.
- **Tên tài sản:** tên bảng/view/topic/model; có quy tắc chuẩn hóa hoa/thường nhất quán.
- **Phiên bản hoặc thời điểm:** dùng khi cần theo dõi snapshot hay schema evolution; không tự tạo một dataset mới cho mọi lần job chạy nếu catalog mô hình hóa lịch sử phiên bản riêng.

Ví dụ định danh *minh họa*, cần điều chỉnh theo cách hệ catalog và connector thực tế đặt tên:

| Tài sản | Environment | Định danh logic |
| --- | --- | --- |
| Bảng đơn hàng nguồn | prod | `postgres.sales.public.orders` |
| Bảng xử lý sạch | prod | `lakehouse.silver.orders_clean` |
| Fact cho báo cáo | prod | `warehouse.mart.fct_orders` |
| Tác vụ biến đổi | prod | `airflow.commerce.build_orders_mart` |

Quy tắc **nguồn chuẩn** (source of truth) nên được công bố rõ:

| Thuộc tính | Nguồn đề xuất | Cách xử lý khi có xung đột |
| --- | --- | --- |
| Schema hiện hữu | Database/lakehouse đang chạy | Ghi nhận khác biệt với contract; không âm thầm sửa contract |
| Mô tả, owner, domain | Metadata được duyệt qua Git/steward | Chỉ cho phép cập nhật theo workflow có kiểm soát |
| Phân loại nhạy cảm | Chính sách quản trị và kết quả quét đã được xác nhận | Ưu tiên nhãn có mức bảo vệ cao hơn trong khi chờ rà soát |
| Run status, thời gian chạy | Orchestrator/engine | Gắn với run ID và timestamp cụ thể |
| Lineage thiết kế | Manifest/dbt DAG | Phân biệt với lineage runtime quan sát được |
| Chất lượng và freshness | Hệ thống kiểm thử/observability | Lưu thời điểm đo, ngữ cảnh môi trường và kết quả |

Không dùng việc “đồng bộ hai chiều tất cả trường” làm mặc định: owner có thể bị job ingestion ghi đè, rồi người chỉnh trên UI lại ghi ngược vào Git. Nên chỉ rõ trường nào quản lý ở đâu, thời điểm đồng bộ, quyền sửa và cách ghi audit log.

## 5. Đưa metadata vào repository và pull request

Metadata quan trọng phải được khai báo cùng với định nghĩa transform để reviewer đánh giá trong một thay đổi. Với dbt, ví dụ sau dùng `config.meta` để lưu thuộc tính có cấu trúc của model; các khóa như `owner`, `domain`, `classification` là **quy ước nội bộ minh họa**, không phải những chuẩn mà mọi catalog tự hiểu.

```yaml
# models/marts/commerce/fct_orders.yml
version: 2

models:
  - name: fct_orders
    description: >
      Mỗi dòng là một đơn hàng hoàn tất; doanh thu không bao gồm
      đơn đã hủy. Thời điểm báo cáo được chuẩn hóa về UTC.
    config:
      meta:
        owner: team-data-commerce
        domain: Commerce
        classification: internal
        business_term: completed_order
        expected_freshness_minutes: 60
    columns:
      - name: order_id
        description: Khóa định danh duy nhất của đơn hàng.
        data_tests:
          - not_null
          - unique
      - name: completed_at
        description: Thời điểm đơn hàng hoàn tất theo UTC.
        data_tests:
          - not_null
      - name: net_amount
        description: Giá trị ròng sau chiết khấu, tính bằng VND.
```

Ví dụ này cho thấy metadata và phép kiểm thử nằm gần mã tạo bảng. Để các trường `meta` xuất hiện đúng trong catalog, hệ thống phải có **quy tắc ánh xạ** từ artifact dbt sang các trường của catalog. Không nên giả định rằng đặt một khóa tùy ý trong YAML sẽ tự sinh owner, glossary hay SLA trên mọi sản phẩm.

Trong mỗi PR thay đổi dataset nên xem xét:

1. **Ngữ nghĩa:** grain, đơn vị, múi giờ, cách lọc, cách tính chỉ số, quan hệ với glossary.
2. **Hợp đồng:** thêm/xóa/đổi tên cột, kiểu dữ liệu, nullability, khóa, cách thông báo đến consumer.
3. **Quản trị:** owner, domain, nhãn PII, retention, dữ liệu nào được phép xuất hiện trong bản dùng chung.
4. **Chất lượng:** kiểm thử schema và dữ liệu, dữ liệu mẫu an toàn, freshness kỳ vọng.
5. **Ảnh hưởng:** dashboard, model và pipeline downstream; kế hoạch migration/deprecation nếu breaking change.

Một quy tắc đơn giản cho CI là: model sản xuất thiếu mô tả, owner hoặc classification thì **không được merge**. Nhưng việc thêm trường mới không phải lúc nào cũng tương thích: ví dụ một consumer đọc `SELECT *` theo vị trí cột có thể bị ảnh hưởng. Cần xét hành vi thật của hệ tiêu thụ.

### Ví dụ linter metadata từ artifact dbt

Sau khi chạy `dbt parse`, dbt tạo `target/manifest.json`. Script minh họa dưới đây kiểm tra model thuộc package `analytics` (thay bằng tên package thực tế). Nó không cần kết nối trực tiếp đến catalog.

```python
# scripts/check_model_metadata.py
import json
from pathlib import Path

manifest = json.loads(
    Path("target/manifest.json").read_text(encoding="utf-8")
)

errors = []
for node in manifest.get("nodes", {}).values():
    if node.get("resource_type") != "model":
        continue
    if node.get("package_name") != "analytics":
        continue

    meta = (node.get("config") or {}).get("meta") or {}
    name = node["unique_id"]

    if not (node.get("description") or "").strip():
        errors.append(f"{name}: thiếu description")

    for field in ("owner", "domain", "classification"):
        if not str(meta.get(field) or "").strip():
            errors.append(f"{name}: thiếu meta.{field}")

    for column_name, column in (node.get("columns") or {}).items():
        if not (column.get("description") or "").strip():
            errors.append(f"{name}.{column_name}: thiếu description")

if errors:
    raise SystemExit("Metadata check failed:\n" + "\n".join(errors))

print("Metadata check passed")
```

Linter trên chỉ kiểm tra **sự hiện diện**. Trong hệ thống thực tế cần bổ sung kiểm tra giá trị hợp lệ (owner có nằm trong danh bạ nhóm, domain có thuộc taxonomy được duyệt, classification có nằm trong danh sách chuẩn), hợp đồng schema và phạm vi model cần kiểm. Test này không chứng minh được mô tả là đúng nghiệp vụ.

Một chuỗi CI tham khảo:

```text
Pull request
  -> kiểm tra cấu trúc YAML/SQL
  -> dbt deps + dbt parse
  -> kiểm tra manifest.json và data contract
  -> chạy dbt build/test trên môi trường CI phù hợp
  -> so sánh schema và downstream impact
  -> lưu artifact + trạng thái kiểm tra vào hệ CI
  -> review và merge nếu mọi điều kiện đạt
```

Lệnh `dbt build` cần profile, quyền truy cập và dataset thử nghiệm phù hợp. Khi dùng tính năng so sánh trạng thái (`state:modified`), CI cần manifest từ lần triển khai chuẩn làm mốc so sánh; không có artifact chuẩn thì không thể kết luận chỉ phần nào thay đổi.

## 6. Kết nối dbt, Spark và orchestrator với catalog

### 6.1. Metadata thiết kế từ dbt

Artifact như `manifest.json` mô tả nodes, quan hệ `ref`/`source`, cấu hình và metadata của project; `catalog.json` từ `dbt docs generate` có thêm thông tin về cấu trúc quan sát được khi adapter truy vấn được hệ dữ liệu; `run_results.json` chứa kết quả lệnh chạy tương ứng. Cần kiểm tra **artifact nào được sinh bởi lệnh và phiên bản dbt đang dùng**, rồi gắn nó với build ID, commit SHA và environment.

Mô hình tích hợp thường là:

1. CI/CD xuất artifact của đúng bản triển khai.
2. Connector dbt/metadata ingestion đọc artifact.
3. Catalog ánh xạ model, cột, mô tả và quan hệ phụ thuộc.
4. Connector warehouse/lakehouse đối chiếu bảng vật lý.
5. Hệ thống ghi nhận chênh lệch (model khai báo có nhưng chưa tạo, schema vật lý khác mô hình).

**Lineage từ `ref` là lineage được suy ra từ mô hình**. Nếu job thực tế đọc thêm bảng ngoài định nghĩa hoặc dùng SQL động, lineage thiết kế có thể thiếu quan hệ. Vì vậy cần kết hợp với dữ liệu runtime.

### 6.2. Metadata runtime từ Spark, Airflow và pipeline streaming

Với một tác vụ Spark chạy trong Airflow, cần phân biệt:

- **DAG/task:** việc gì được lên lịch, phụ thuộc vào task nào.
- **Run:** lần thực thi cụ thể, có run ID, thời gian bắt đầu/kết thúc và trạng thái.
- **Dataset:** input/output thực tế của lần chạy.
- **Column lineage:** cột đích phụ thuộc vào cột nguồn nào, nếu công cụ phát hiện được.
- **Chất lượng:** kiểm thử nào đã chạy, trên dataset/version nào, đạt hay không.

**OpenLineage** là một đặc tả trao đổi sự kiện lineage theo job/run/dataset. Có thể dùng integration tương thích của orchestrator hoặc engine để phát sự kiện vào một backend, rồi kết nối backend đó tới catalog. Cần cấu hình cụ thể theo phiên bản integration đang triển khai; không mặc định chỉ cần cài package là mọi câu SQL/Spark đều sinh lineage ở mức cột.

Một sự kiện runtime nên cho phép truy vết tối thiểu:

```text
environment: prod
job: commerce.build_orders_mart
run_id: <mã run duy nhất>
start_time / end_time: <thời điểm có múi giờ>
status: COMPLETE | FAIL | ...
inputs:  postgres.sales.public.orders
outputs: warehouse.mart.fct_orders
build_ref: <commit SHA hoặc release ID nếu có>
```

Đây là **minh họa trường thông tin mong muốn**, không phải payload JSON chính thức của OpenLineage. Muốn phát sự kiện hợp lệ cần tuân thủ schema hiện hành của đặc tả, xác định đúng namespace và dùng producer/library tương thích.

Với streaming, một job có thể chạy liên tục trong nhiều ngày. Không thể dùng “job hoàn tất” để biểu diễn freshness của topic hay bảng sink. Cần telemetry riêng về watermark, consumer lag, checkpoint, số bản ghi và độ trễ đến dữ liệu cuối; gắn các chỉ số này với dataset đúng môi trường.

### 6.3. Đồng bộ theo lịch và theo sự kiện

| Cơ chế | Phù hợp với | Ưu điểm | Điểm cần xử lý |
| --- | --- | --- | --- |
| **Quét/ingestion định kỳ (pull)** | Schema bảng, metadata warehouse, usage, BI inventory | Dễ vận hành và đối chiếu toàn bộ | Metadata cập nhật trễ; chi phí quét; quyền truy cập |
| **Phát metadata/sự kiện (push)** | Deployment, lineage, run status, kiểm thử | Cập nhật nhanh, có ngữ cảnh run | Lỗi mạng, mất/trùng sự kiện, thứ tự đến |
| **Hybrid** | Nền tảng có nhiều nguồn và công cụ | Kết hợp tốc độ với khả năng tái đối chiếu | Cần định danh thống nhất và chính sách xung đột |

Kiến trúc phổ biến là **push sự kiện khi chạy** và **pull định kỳ để đối chiếu**. Consumer phải chấp nhận gửi lại cùng sự kiện (at-least-once delivery): dùng khóa tự nhiên/ID ổn định, upsert/idempotency và mốc thời gian để tránh tạo nhiều bản ghi trùng. Cần theo dõi ingestion lag và hàng đợi retry; sự kiện đến muộn không được ghi đè trạng thái mới hơn của cùng một run/dataset.

## 7. Tích hợp catalog vào CI/CD và quy trình phát hành

Một quy trình triển khai dữ liệu có thể áp dụng **metadata gates** theo mức độ rủi ro, thay vì chặn mọi thay đổi bằng cùng một bộ luật.

| Mức thay đổi | Gate khuyến nghị | Quy trình phát hành |
| --- | --- | --- |
| Sửa mô tả hoặc owner, không đổi dữ liệu | Kiểm tra taxonomy, quyền sửa, định dạng | Đồng bộ metadata sau merge |
| Thêm cột không nhạy cảm | Kiểm tra contract, schema, test, thông báo consumer nếu cần | Deploy rồi kiểm chứng schema thực tế |
| Đổi loại dữ liệu / đổi tên / bỏ cột | Phân tích lineage downstream, xác nhận compatibility, migration | Phát hành có phiên bản hoặc giai đoạn chuyển tiếp |
| Thêm nguồn có PII | Đánh giá phân loại, quyền truy cập và chính sách lưu giữ | Phê duyệt theo quy trình quản trị trước khi cấp quyền |
| Thay đổi lớn về lịch chạy | Kiểm tra freshness SLO, dependencies, runbook | Theo dõi chặt lần chạy đầu sau deploy |

Luồng phát hành ví dụ:

```text
PR #184 (commit abc123)
  -> CI kiểm tra metadata và data tests
  -> reviewer phê duyệt thay đổi hợp đồng
  -> CD triển khai model dbt phiên bản abc123
  -> orchestrator thực thi run 7f...
  -> connector nhập manifest + run + schema thực tế
  -> catalog hiển thị phiên bản, owner, lineage và kiểm thử
  -> kiểm chứng sau triển khai: asset prod tồn tại và lineage nối đúng
```

Mã commit và run ở đây là dữ liệu minh họa. **Đánh dấu “đã deploy” chỉ khi deploy thực tế thành công**; kết quả CI hay artifact trong PR chưa chứng minh catalog đang đại diện cho trạng thái production. Nếu catalog đồng bộ bất đồng bộ, pipeline CD có thể kiểm tra một mốc hoàn tất ingestion trước khi công bố thành công, hoặc đưa trạng thái “đang đồng bộ” vào kiểm tra sau triển khai.

### Quy tắc versioning và deprecation

Khi consumer đang dùng `fct_orders`, việc đổi `net_amount` thành `revenue` không nên xóa cột cũ ngay. Có thể:

1. Thêm `revenue` và công bố thời hạn dùng song song.
2. Ghi chú cột `net_amount` đã deprecated trong contract và catalog.
3. Xác định dashboard/model downstream qua lineage; liên hệ owner.
4. Quan sát mức sử dụng trong giai đoạn chuyển đổi.
5. Chỉ xóa cột sau khi consumer đã chuyển và kiểm thử compatibility đạt.

Lineage không phải lúc nào cũng đầy đủ; cần đối chiếu usage logs, ownership và xác nhận của consumer trước khi xóa dữ liệu quan trọng.

## 8. Dùng catalog trong giám sát và xử lý sự cố

Catalog hữu ích nhất khi một cảnh báo pipeline dẫn thẳng đến **tài sản**, **owner** và **phạm vi ảnh hưởng**.

Giả sử lúc 09:00 UTC, pipeline tạo `warehouse.mart.fct_orders` thất bại. Quy trình phản ứng mẫu:

1. **Nhận cảnh báo:** phát hiện task thất bại hoặc dataset trễ quá ngưỡng freshness.
2. **Định vị:** mở tài sản trong catalog, xem owner, lịch chạy, run ID và hệ thống nguồn.
3. **Truy nguyên upstream:** kiểm tra ingest `postgres.sales.public.orders`, bảng trung gian, kết quả data tests và thay đổi schema gần nhất.
4. **Đánh giá downstream:** tìm dashboard và sản phẩm dữ liệu phụ thuộc, phân biệt tác động chắc chắn và lineage chưa đầy đủ.
5. **Phối hợp:** liên hệ owner, công bố phạm vi và độ trễ dự kiến qua kênh vận hành được tổ chức sử dụng.
6. **Khắc phục:** retry/backfill có kiểm soát hoặc rollback phiên bản transform; kiểm chứng tính đúng của dữ liệu, không chỉ trạng thái job.
7. **Đóng sự cố:** ghi nguyên nhân, khoảng dữ liệu bị ảnh hưởng, PR sửa lỗi, thay đổi kiểm thử/contract và cập nhật runbook trong catalog.

Catalog nên liên kết đến runbook, dashboard giám sát và hệ thống sự cố, nhưng không nên lưu mật khẩu, token hay toàn bộ dữ liệu nhạy cảm trong mô tả hoặc payload sự kiện.

**Ba mốc thời gian cần phân biệt:**

- `last_metadata_sync`: lần cuối catalog lấy metadata thành công.
- `last_pipeline_run`: lần job gần nhất thực thi (có thể thất bại).
- `last_data_update` hoặc business freshness: thời điểm dữ liệu thực tế có giá trị mới theo định nghĩa nghiệp vụ.

Catalog vừa đồng bộ 1 phút trước **không** có nghĩa dữ liệu trong bảng cũng mới 1 phút. Nhầm hai mốc thời gian này có thể dẫn đến đánh giá sai SLA.

### Chỉ số vận hành có thể đo

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Độ bao phủ | % dataset production có owner và description | Mức hoàn thiện metadata |
| Chất lượng | % dataset trọng yếu có test và kết quả mới | Khả năng đánh giá độ tin cậy |
| Lineage | % pipeline trọng yếu có quan hệ input/output được xác nhận | Độ bao phủ phân tích tác động |
| Độ trễ catalog | Thời gian từ thay đổi production đến khi catalog phản ánh | Đánh giá hiệu quả đồng bộ |
| Khả năng vận hành | Thời gian tìm được owner/nguồn gốc khi có incident | Catalog có giúp rút ngắn xử lý sự cố không |
| Tính chính xác | % asset được lấy mẫu có schema/owner đúng so với nguồn chuẩn | Tránh “đầy metadata nhưng sai” |

Ví dụ SLO *tham khảo để tự điều chỉnh*: 99% lần triển khai model quan trọng được phản ánh trong catalog trong 15 phút, và 100% bảng dữ liệu nhạy cảm production có owner cùng nhãn phân loại. Các con số này chỉ là mục tiêu giả định, không phải chuẩn chung cho mọi tổ chức.

## 9. Bảo mật, governance và quyền truy cập

Metadata vẫn có thể nhạy cảm: tên bảng chứa thông tin dự án, mô tả lộ logic nghiệp vụ, sample value có thể chứa PII, lineage có thể tiết lộ cấu trúc hệ thống. Do đó:

- **Phân quyền hiển thị metadata:** ai được xem schema, mô tả, lineage, truy vấn mẫu và usage.
- **Phân quyền sửa metadata:** owner/steward được sửa trường nào, ghi audit trail ra sao.
- **Không nhầm tag với enforcement:** gắn nhãn `restricted` trong catalog chưa tự động ngăn truy vấn bảng. Phải cấu hình quyền thực tế ở engine, storage, BI và các hệ thống truy cập.
- **Hạn chế thu thập dữ liệu mẫu:** tắt hoặc mask profiling/sample đối với cột nhạy cảm; chỉ cho phép connector có quyền tối thiểu cần thiết.
- **Quản lý secret:** credential connector lấy từ secret manager và luân chuyển định kỳ; không commit token vào YAML hay đính kèm trong sự kiện lineage.
- **Kiểm soát thay đổi:** ghi ai sửa owner, tag, policy, glossary; phân biệt thay đổi thủ công với đồng bộ tự động.
- **Xử lý vòng đời:** quy tắc xóa/ẩn tài sản đã ngừng dùng và thời gian giữ lịch sử để đáp ứng nhu cầu kiểm toán.

Ví dụ, nguồn `orders` có `customer_email` thì cột đó có thể cần nhãn PII và hạn chế profiling, trong khi fact doanh thu đã loại bỏ email có thể được phân loại khác. Phân loại phải theo **dữ liệu thật, các phép biến đổi và quy định áp dụng**, không tự suy từ tên bảng.

## 10. Các lỗi tích hợp thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Một dataset xuất hiện nhiều lần | Namespace, hoa/thường hoặc environment không thống nhất | So sánh ID ở connector và sự kiện; chuẩn hóa trước khi đồng bộ |
| Catalog có schema cũ | Ingestion lỗi/chạy chậm, connector thiếu quyền | Kiểm tra log ingestion, watermark, schema vật lý và retry |
| Có bảng nhưng không thấy lineage | Chỉ ingest schema, chưa có manifest hoặc sự kiện runtime | Kiểm tra nguồn lineage, ID input/output, cấu hình producer |
| Lineage trỏ sang `dev` | Namespace không mang môi trường hoặc mapping sai | Sửa quy tắc định danh; đối chiếu ít nhất một run production |
| Owner bị đổi ngược sau khi sửa trên UI | Hai nguồn cùng ghi một field | Chọn source of truth và áp dụng quyền/ưu tiên đồng bộ |
| Job xanh nhưng dữ liệu sai | Chỉ giám sát trạng thái chạy, thiếu data tests | Bổ sung kiểm thử nghiệp vụ, freshness, volume và ngưỡng phát hiện bất thường |
| Dữ liệu đã đổi nhưng tag chưa đổi | Quy trình review thiếu policy hoặc connector không đồng bộ tag | Đặt policy gate trong PR; có kiểm tra reconciliation |
| Dashboard mất dữ liệu sau khi đổi cột | Không đánh giá tác động, lineage/usage thiếu | Dùng migration có chuyển tiếp và kiểm tra consumer trước deploy |
| Event runtime trùng hoặc đến sai thứ tự | Retry, giao nhận ít nhất một lần | Dùng run ID, idempotent upsert, timestamp và luật sắp xếp |
| Catalog không truy cập được | Service catalog hoặc backend ingestion gián đoạn | Pipeline dữ liệu cần cơ chế lỗi độc lập; lưu sự kiện tạm, retry và cảnh báo |

Cần xác định ngay từ thiết kế **hành vi khi catalog không sẵn sàng**. Ví dụ, runtime lineage có thể được đẩy qua queue có retry; job không nên bị thất bại chỉ vì không gửi được metadata giám sát, trừ khi chính sách dữ liệu bắt buộc gate đồng bộ. Ngược lại, các kiểm tra bảo mật/hợp đồng quan trọng trong CI có thể được cấu hình **fail closed** để ngăn triển khai khi không xác minh được.

## 11. Bài thực hành: nối metadata với pipeline đơn hàng

### Bối cảnh

Nhóm Data Engineering vận hành pipeline minh họa:

```text
PostgreSQL sales.public.orders
    -> lakehouse.bronze.orders_raw
    -> Spark: lakehouse.silver.orders_clean
    -> dbt: warehouse.mart.fct_orders
    -> dashboard doanh thu
```

Hệ thống dùng orchestrator điều phối dữ liệu theo lô, repo Git quản lý dbt và cấu hình, catalog dùng để tra cứu tài sản. Giả định mô hình `fct_orders` có grain **một dòng trên mỗi đơn hàng hoàn tất**, trường `order_id`, `completed_at` (UTC) và `net_amount` (VND); bảng nguồn có `customer_email` là dữ liệu nhạy cảm. Đây là dữ liệu ví dụ cho bài tập, không đại diện schema của một hệ thống thực tế.

**Yêu cầu thực hiện:**

1. Liệt kê các dataset/job cần đăng ký, định danh theo environment, owner và domain.
2. Viết YAML model dbt có description, meta và kiểm thử ít nhất khóa duy nhất, thời điểm bắt buộc.
3. Đề xuất gate CI chặn PR nếu thiếu metadata hoặc thay đổi schema phá vỡ consumer.
4. Xác định metadata lấy từ manifest dbt, warehouse schema, orchestrator và sự kiện lineage.
5. Mô tả cách phát hiện việc `net_amount` bị đổi tên, tìm downstream bị ảnh hưởng và phát hành an toàn.
6. Thiết kế cảnh báo khi `fct_orders` không có dữ liệu mới trong 90 phút, lưu ý phân biệt lần đồng bộ catalog với freshness dữ liệu.
7. Đề xuất bằng chứng để kiểm tra toàn bộ tích hợp sau một lần triển khai.

### Cách tự đối chiếu

Một phương án đạt yêu cầu nên thể hiện được các điểm sau:

| Hạng mục | Minh chứng mong đợi |
| --- | --- |
| Inventory | Tối thiểu nguồn, bronze, silver, fact, job và dashboard có ID/owner rõ ràng |
| Git/CI | Metadata ở repo; linter đọc artifact; test dữ liệu; schema compatibility và PR review |
| Ingestion | dbt manifest để lấy logic và mô tả; database/lakehouse để đối chiếu schema; runtime để lấy run và input/output |
| Lineage | Có đường nguồn → transform → fact → dashboard; phân biệt thiết kế và thực thi |
| Quản trị | `customer_email` được phân loại và kiểm soát truy cập; không đưa PII vào sample metadata |
| Vận hành | Cảnh báo freshness 90 phút dựa trên dữ liệu, liên kết đến owner, runbook và run ID |
| Thay đổi | Có impact analysis, giai đoạn duy trì cột cũ và xác nhận consumer chuyển đổi |
| Readback | Sau triển khai thấy đúng environment, mã phiên bản, schema, run mới, test và timestamp cập nhật |

Tình huống đối chiếu: nếu sau deploy, catalog có `warehouse.mart.fct_orders` nhưng không thấy nguồn `orders_clean`, cần kiểm tra trước tiên **manifest, cấu hình phát lineage và cách định danh hai dataset**. Không kết luận rằng dữ liệu thực tế không phụ thuộc vào bảng upstream chỉ vì catalog chưa hiển thị cạnh lineage.

## 12. Lộ trình áp dụng trong một nhóm Data Engineering

Thay vì đưa mọi hệ thống vào catalog cùng lúc, có thể triển khai theo các mốc có thể kiểm chứng:

**Giai đoạn 1 — Chuẩn hóa và thu thập**

- Chọn một data product quan trọng; chuẩn hóa namespace, environment, owner, domain và phân loại.
- Kết nối một hệ lưu trữ chính và công cụ biến đổi; đồng bộ schema, mô tả, lineage thiết kế.
- Đặt chỉ số độ bao phủ và cơ chế đối chiếu metadata với hệ thống nguồn.

**Giai đoạn 2 — Tích hợp delivery**

- Đặt metadata khai báo vào Git; bắt buộc kiểm tra thông tin quan trọng trong CI.
- Liên kết artifact với phiên bản deploy; chỉ ghi nhận trạng thái production sau khi deploy xong.
- Triển khai quy trình tương thích schema và thông báo breaking change.

**Giai đoạn 3 — Tích hợp runtime và vận hành**

- Gắn run ID, input/output, trạng thái, kiểm thử và freshness với dataset.
- Tích hợp cảnh báo, incident, runbook và impact analysis.
- Bổ sung reconciliation và theo dõi lỗi ingestion/event để tránh catalog bị cũ mà không ai biết.

**Giai đoạn 4 — Mở rộng quản trị**

- Chuẩn hóa glossary và taxonomy, đưa steward vào quy trình thay đổi.
- Đối chiếu chính sách truy cập của catalog với hệ dữ liệu thực.
- Đo thời gian phát hiện/sửa sự cố, độ chính xác metadata và cải tiến các điểm gây chậm.

### Checklist khi một tài sản được công bố

- [ ] Có định danh đúng hệ thống và môi trường; không trùng với asset khác.
- [ ] Có owner, domain, mô tả nghiệp vụ, grain, đơn vị/múi giờ cần thiết.
- [ ] Có schema, contract, nhãn phân loại và policy truy cập phù hợp.
- [ ] Có kiểm thử chất lượng và quy tắc freshness được thực thi.
- [ ] Có lineage upstream/downstream ở mức khả dụng và ghi rõ giới hạn.
- [ ] Có liên kết repo, bản triển khai, job/run, dashboard liên quan và runbook.
- [ ] Đã kiểm chứng asset production sau deploy; ingestion không báo lỗi.
- [ ] Có quy trình cập nhật, deprecation và xử lý sự cố khi thông tin thay đổi.

## 13. Ghi nhớ cốt lõi

Một catalog đáng tin cậy là kết quả của **quy trình kỹ thuật có trách nhiệm**: metadata được khai báo cùng mã nguồn, được kiểm tra trong CI, được đối chiếu với hệ đang chạy, được bổ sung sự kiện từ runtime và được người vận hành dùng khi thay đổi hoặc xử lý lỗi.

Để triển khai hiệu quả, hãy bắt đầu từ **định danh nhất quán, nguồn chuẩn cho từng field, quy tắc đồng bộ và phép đo độ chính xác**. Khi các nền tảng đó rõ ràng, kết nối dbt, Spark, orchestrator, warehouse/lakehouse và công cụ DataOps vào catalog mới tạo được một bức tranh có giá trị về dữ liệu từ lúc được thiết kế đến khi phục vụ người sử dụng.

