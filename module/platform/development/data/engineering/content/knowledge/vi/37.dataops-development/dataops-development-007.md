# Tạo môi trường thử nghiệm với dữ liệu phù hợp

## 1. Mục tiêu bài học và bài toán DataOps

Trong **DATA_ENGINEERING**, kỹ sư thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng pipeline thu thập và biến đổi theo lô hoặc thời gian thực, điều phối bằng công cụ workflow, kiểm tra chất lượng, theo dõi lineage và vận hành bằng **dbt, Spark cùng các công cụ DataOps**. Mỗi thay đổi nhỏ như đổi kiểu cột, thêm một phép JOIN, thay logic MERGE hoặc chỉnh lịch chạy có thể ảnh hưởng dữ liệu downstream. Một môi trường thử nghiệm đáng tin cậy phải giúp phát hiện lỗi **trước khi thay đổi đi vào production**.

Hai điều kiện luôn đi cùng nhau:

- **Môi trường được cô lập**: compute, danh tính, quyền truy cập, cấu hình, dữ liệu, topic, checkpoint và đầu ra kiểm thử không vô tình tác động tới production.
- **Dữ liệu phù hợp với mục tiêu kiểm thử**: đại diện được schema, quan hệ, phân phối, trường hợp biên, biến động theo thời gian và các lỗi thực tế cần phát hiện; đồng thời đáp ứng yêu cầu bảo vệ dữ liệu.

Sau bài này, bạn có thể:

1. Xác định từng loại môi trường **local, CI, integration, staging, performance** và tiêu chí dữ liệu tương ứng.
2. Chọn giữa **dữ liệu tổng hợp nhân tạo (synthetic)**, **fixture thủ công**, **bản trích mẫu đã được xử lý phù hợp**, **dữ liệu giả lập theo phân phối** và nguồn dữ liệu kiểm thử chuyên dụng.
3. Thiết kế namespace, storage, secret, identity, schema, topic và tài nguyên tạm để job Spark/dbt chạy an toàn, tái lập.
4. Xây bộ dữ liệu thử nghiệm có **đủ trường hợp đúng/sai**, bao gồm duplicate, late arrival, CDC update, timezone boundary, orphan key và schema drift.
5. Đặt **assertion định lượng** cho đầu vào, vùng quarantine, silver, gold, quality test, lineage và khả năng chạy lại.
6. Tích hợp tạo dữ liệu, chạy thử và dọn môi trường vào CI/CD với quan sát, kiểm soát chi phí và trách nhiệm rõ ràng.

**Nguyên tắc:** “Giống production” không có nghĩa “chép dữ liệu production”. Mức độ tương đồng cần được thiết kế theo **rủi ro và lỗi cần kiểm tra**; dùng dữ liệu thật chỉ khi được phép, đã đánh giá an toàn và có biện pháp giảm thiểu thích hợp.

## 2. Môi trường thử nghiệm có vai trò gì?

Một bản build SQL chạy thành công chưa chứng minh pipeline đúng: join có thể nhân dòng, Spark có thể ghi sai partition, dbt incremental có thể bỏ dữ liệu đến muộn, CDC update có thể bị áp dụng sai thứ tự hoặc dashboard có thể nhận sai số sau full-refresh.

| Môi trường | Câu hỏi cần trả lời | Dữ liệu phù hợp | Đặc điểm vận hành |
|---|---|---|---|
| **Local development** | Logic của một hàm, parser, phép biến đổi có đúng không? | Fixture nhỏ, synthetic, dữ liệu không nhạy cảm | Chạy nhanh, dễ reset, có thể dùng engine mô phỏng |
| **CI / pull request** | Thay đổi code/model/contract có phá hành vi đã cam kết không? | Bộ fixture có seed và phiên bản cố định, ca lỗi được chủ động tạo | Tự động, cô lập theo run, kết quả quyết định merge |
| **Integration** | Các thành phần Spark, metastore, storage, dbt, scheduler có phối hợp đúng? | Dữ liệu đa bảng với quan hệ và event theo trình tự | Engine/dịch vụ tương thích mục tiêu, có quyền riêng |
| **Staging / pre-production** | Hệ thống gần production có chạy và cấp quyền đúng? | Synthetic hoặc dữ liệu đã xử lý, đủ schema/khối lượng nghiệp vụ chủ chốt | Cấu hình sát prod, tách credential và nơi lưu |
| **Performance / scale** | Throughput, skew, shuffle, partition, SLA/SLO có đạt ở tải dự kiến? | Synthetic quy mô lớn mô phỏng phân phối và kích thước bản ghi | Tài nguyên định mức, theo dõi chi phí, chạy có lịch |
| **Production canary / shadow** | Thay đổi có gây hồi quy khi vận hành thật không? | Dữ liệu theo cơ chế được phê duyệt trên production | Cần kiểm soát riêng, không coi là sandbox để thử tùy ý |

**CI nhỏ và nhanh** kiểm chứng logic thường xuyên; **staging/integration** kiểm chứng tích hợp; **performance** kiểm chứng quy mô. Không nên kỳ vọng một tập dữ liệu 20 dòng bắt được lỗi skew chỉ xuất hiện khi hàng triệu dòng cùng chung khóa.

### 2.1. Ba chiều “độ giống” cần tách riêng

1. **Độ giống cấu trúc (schema fidelity):** kiểu dữ liệu, nullability, nested fields, partition, primary/business key, version schema và quan hệ giữa bảng.
2. **Độ giống hành vi (behavioral fidelity):** thứ tự event, duplicate, late/out-of-order arrival, delete/update, retry, chạy lại, lỗi nguồn và phụ thuộc giữa job.
3. **Độ giống tải (statistical/scale fidelity):** số dòng, kích thước file, độ lệch phân phối khóa, cardinality, tỷ lệ null, kích thước payload, số partition và tốc độ sự kiện.

Một bộ test có thể có schema fidelity cao nhưng behavior/scale fidelity thấp. **Ghi rõ khả năng và giới hạn của từng bộ dữ liệu** để người review không hiểu nhầm mức độ kiểm chứng.

## 3. Chọn nguồn dữ liệu thử nghiệm

### 3.1. Những lựa chọn phổ biến

| Cách tạo dữ liệu | Mạnh nhất ở | Hạn chế | Ví dụ |
|---|---|---|---|
| **Fixture thủ công** | Trường hợp biên, số kết quả chính xác, unit/contract test | Ít phản ánh phân phối rộng | Tám event chứa duplicate, đổi trạng thái và khóa ngoại sai |
| **Synthetic sinh theo luật** | Quy mô có kiểm soát, an toàn hơn khi không lấy dữ liệu thật, chạy tái lập | Luật sinh thiếu thực tế sẽ bỏ sót lỗi | Sinh 100.000 đơn theo trạng thái và phân phối xác định |
| **Synthetic theo thống kê** | Tái hiện skew, cardinality, phân phối dung lượng, mùa vụ | Thống kê nguồn có thể nhạy cảm; dễ lộ thông tin nếu sao chép quá chi tiết | 10% khóa nhận 80% event |
| **Bản trích có xử lý bảo vệ** | Hành vi phức tạp khó mô hình hóa hoàn toàn | Rủi ro riêng tư, mất quan hệ và phân phối khi biến đổi | Trích nhất quán tập customers–orders–order_items được phép |
| **Dataset công khai hoặc mẫu của nhà cung cấp** | Thử nhanh engine, định dạng và công cụ | Khác schema và nghiệp vụ dự án | Benchmark công khai cho truy vấn phân tích |
| **Record/replay đã được cho phép** | Kiểm tra trình tự event, thay đổi giao thức | Cần loại bỏ payload nhạy cảm, khóa bí mật và thông tin định danh | Replay event giả lập vào topic dành riêng cho test |

**Ưu tiên mặc định:** fixture và synthetic cho local/CI; synthetic đủ phân phối cho staging/performance; chỉ cân nhắc dữ liệu trích từ production qua quy trình được phê duyệt khi phương pháp khác không bao phủ yêu cầu và có kiểm soát riêng tư phù hợp.

### 3.2. Phân biệt che dữ liệu và ẩn danh

- **Masking/redaction:** che hoặc thay một trường như email, số điện thoại. Nếu còn key liên kết, tổ hợp thuộc tính hiếm hoặc có thể nối tới bảng khác, dữ liệu vẫn có thể nhận dạng.
- **Pseudonymization/tokenization:** thay định danh bằng token nhưng vẫn có khả năng liên kết hoặc khôi phục theo khóa/bảng ánh xạ; thường vẫn thuộc phạm vi dữ liệu cần bảo vệ.
- **Anonymization:** mục tiêu loại khả năng nhận dạng trong bối cảnh sử dụng hợp lý; cần đánh giá nguy cơ tái nhận dạng, không chỉ dùng hàm HASH.
- **Synthetic data:** do thuật toán tạo mới, nhưng nếu huấn luyện/sao chép quá sát các record hiếm hoặc lưu literal thật, vẫn có thể phát sinh rủi ro lộ dữ liệu.

Thay **customer_id** bằng SHA-256 trực tiếp từ ID thật không tự biến dataset thành ẩn danh: giá trị có thể đoán với không gian ID nhỏ, còn quan hệ giao dịch và quasi-identifier vẫn tồn tại. Đối với dữ liệu phái sinh cần giữ quan hệ, hãy dùng token theo quy trình được duyệt, tách bảng ánh xạ và hạn chế người có quyền khôi phục.

### 3.3. Quy tắc chọn nguồn theo bài toán

**Kiểm thử parser/schema:** fixture nhỏ với các kiểu hợp lệ, không hợp lệ và schema version. **Kiểm thử phép JOIN:** các bảng có key liên kết và ví dụ thiếu/nhân quan hệ. **Kiểm thử CDC:** chuỗi event có version, duplicate, delete và event đến sai thứ tự. **Kiểm thử hiệu năng:** synthetic có phân phối tương tự workload, đủ kích thước để tạo shuffle/partition thực. **Kiểm thử bảo mật:** tài khoản thử với data giả và policy gần với production, gồm cả những thao tác phải bị từ chối.

## 4. Xác định yêu cầu dữ liệu trước khi tạo môi trường

Đừng tạo data generator trước khi biết cần chứng minh điều gì. Hãy viết một **data test profile** cho mỗi pipeline hoặc data product.

| Thuộc tính | Câu hỏi gợi ý | Bằng chứng mong đợi |
|---|---|---|
| **Schema và contract** | Có nested JSON, decimal precision, timestamp timezone, enum, nullable? | Schema fixture và contract được version hóa |
| **Grain và khóa** | Một dòng/đơn, một dòng/phiên bản hay một dòng/ngày? | UNIQUE, NOT NULL, composite key/sequence |
| **Quan hệ** | Có customers → orders → order_items? Nếu parent thiếu xử lý sao? | Dataset liên kết và ca orphan có chủ đích |
| **Chất lượng** | Null, outlier, negative, duplicate, dữ liệu bẩn được xử lý thế nào? | Expected accept/reject/quarantine |
| **Thời gian** | UTC/ICT, ngày cuối tháng, DST vùng khác, late events, watermark? | Mốc event và ingest riêng biệt |
| **Thay đổi nguồn** | Thêm/xóa field, đổi type, đổi tên, enum mới? | Bộ schema version và expectation |
| **Tính tái lập** | Seed, code version, fixture version, engine version có cố định? | Có thể chạy lại và so kết quả |
| **Phân phối/tải** | File nhỏ, skew, hot key, 1% null, nhiều partition? | Profile metric của dữ liệu sinh |
| **Nhạy cảm và retention** | Dữ liệu có PII, ai được dùng, giữ bao lâu? | Phân loại, quyền, TTL và quy trình cleanup |
| **Tác động downstream** | Data product/dbt model/dashboard nào chịu ảnh hưởng? | Lineage, test contract và đối soát |

Một hồ sơ tốt không chỉ ghi “100.000 rows”. Ví dụ **“100.000 event, 40.000 order_id, 5% duplicate event, 2% update muộn, top 1% customer chiếm 30% event, mỗi hàng có order_id và timestamp hợp lệ”** phản ánh mục tiêu kiểm thử rõ hơn. Các tỷ lệ đó là **giả định tạo tải**, không phải thống kê của một doanh nghiệp cụ thể.

## 5. Kiến trúc môi trường kiểm thử tách biệt

Trong lakehouse, cô lập môi trường bao gồm nhiều lớp, không đơn thuần thêm tiền tố **test_** vào tên bảng.

~~~mermaid
flowchart LR
    G["Git / pull request"] --> C["CI orchestrator"]
    C --> P["Provision tài nguyên test"]
    P --> I["Workload identity test"]
    P --> S["Storage prefix test"]
    P --> M["Catalog/schema test"]
    P --> K["Topic / checkpoint test"]
    C --> D["Seed dữ liệu synthetic/fixture"]
    D --> S
    D --> K
    S --> T["Spark ingest/transform"]
    K --> T
    T --> M
    M --> B["dbt build + data tests"]
    B --> Q["Quality / contract / lineage reports"]
    Q --> R["Release gate"]
    R --> X["Cleanup theo run ID và TTL"]
~~~

**Ranh giới nên tách:**

1. **Compute:** job cluster, warehouse, worker pool hoặc namespace dùng quota riêng; hạn chế truy cập production endpoints.
2. **Storage:** bucket/prefix, path checkpoint, temporary files và table location riêng; không cho lệnh cleanup quét prefix ngoài run.
3. **Metadata:** catalog/database/schema riêng, tránh tạo view trỏ về production ngoài ý muốn; ghi rõ environment trong asset ID và lineage.
4. **Streaming:** topic, consumer group, schema registry subject, state store và checkpoint riêng; không để consumer thử nghiệm đọc topic nhạy cảm ngoài phạm vi.
5. **Identity & secrets:** service principal/workload identity test, token ngắn hạn, chỉ đọc secret test; tài khoản CI không mặc nhiên có quyền đọc prod.
6. **Network & integrations:** giả lập hoặc sandbox API đối tác; webhook và email thử phải dùng đích thử nghiệm, không gửi thông báo thực.
7. **Observability:** log, metric, trace và cảnh báo mang nhãn **environment/run_id**; tránh gửi sự cố test thành sự cố production.
8. **Lifecycle:** tài nguyên được tạo có owner, thời hạn, chi phí dự kiến và quy trình tự động dọn kể cả khi test thất bại.

### 5.1. Mẫu khai báo môi trường

YAML sau là **đặc tả minh họa của dự án**, không phải cú pháp chung của Kubernetes, Terraform, Spark, dbt hay cloud nào:

~~~yaml
test_environment:
  name: ci
  run_id: ci-287
  owner: team-data-commerce
  workload_identity: svc-dataops-ci
  storage:
    uri: "s3://example-dataops-test/ci/ci-287/"
  lakehouse:
    catalog: test_catalog
    schema: orders_ci_287
  streaming:
    topic: commerce.orders.ci-287
    consumer_group: orders-transform-ci-287
    checkpoint_prefix: "s3://example-dataops-test/checkpoints/ci-287/"
  data:
    fixture_version: orders-fixture-v1
    generator_seed: 2026
    contains_production_personal_data: false
  controls:
    deny_production_storage: true
    allow_production_secrets: false
    ttl_hours: 24
    max_compute_cost_usd: 20
  cleanup:
    on_success: true
    on_failure: true
    periodic_orphan_reaper: true
~~~

URI, tên role và budget đều là ví dụ. **Trường deny_production_storage trong một tệp YAML không tự thực thi bảo mật**: cần policy IAM, network, SQL/warehouse và storage thật để từ chối truy cập. **TTL** cũng không thay cho job cleanup và xác minh tài nguyên đã hết hạn.

### 5.2. Quy tắc đặt tên và phạm vi dọn dẹp

Mỗi lần chạy có một **run_id** riêng, ví dụ **ci-287**. Tất cả bảng, prefix, topic, consumer group, checkpoint, report và log có thể được gắn run_id để không đụng nhau khi hai pull request chạy đồng thời.

Trước khi dọn, kiểm tra **owner tag, environment, prefix được cho phép, run_id và thời gian hết hạn**. Không dùng wildcard mang tính phá hủy lên bucket/catalog chung. Quy trình dọn nên cho phép retry và có danh sách tài nguyên đã xóa/không thể xóa để tránh tính chi phí kéo dài.

## 6. Ví dụ xuyên suốt: dữ liệu đơn hàng cho Spark và dbt

**Bài toán giả định:** Spark đọc event đơn hàng từ topic, lưu bronze, kiểm tra hợp lệ và tạo bảng **silver.orders** một dòng cho mỗi **order_id** theo trạng thái mới nhất. dbt tạo **gold.fct_sales_daily** tổng giá trị đơn **completed** theo ngày đặt hàng tại **Asia/Ho_Chi_Minh**, chưa trừ hoàn tiền. Một số bản ghi được đưa vào **quarantine** khi thiếu khách hàng hoặc có số tiền âm.

Các định nghĩa tối thiểu:

| Trường | Kiểu minh họa | Ý nghĩa |
|---|---|---|
| **order_id** | STRING | Mã đơn, khóa logic của bảng silver |
| **customer_id** | STRING | Khóa khách hàng; phải có trong bảng customers ở ví dụ này |
| **source_version** | INTEGER | Version thay đổi **tăng đơn điệu trong từng order_id** |
| **status** | STRING | pending, completed, cancelled, refunded |
| **total_amount_vnd** | DECIMAL(20,0) | Tổng giá trị VND, không âm theo contract ví dụ |
| **ordered_at_utc** | TIMESTAMP | Thời điểm khách đặt đơn, lưu UTC; **không đổi** khi trạng thái cập nhật |
| **ingested_at_utc** | TIMESTAMP | Thời điểm event được nhận vào pipeline, lưu UTC |

**Customers fixture:** chứa **C001** và **C002**. Mã **C999** không tồn tại để tạo ca lỗi khóa ngoại; các mã này hoàn toàn giả định.

### 6.1. Bộ fixture có kiểm soát

| # | order_id | customer_id | version | status | amount VND | ordered_at UTC | ingested_at UTC |
|---:|---|---|---:|---|---:|---|---|
| 1 | O1001 | C001 | 1 | completed | 120.000 | 31/01 16:30 | 31/01 16:31 |
| 2 | O1001 | C001 | 2 | refunded | 120.000 | 31/01 16:30 | 01/02 02:05 |
| 3 | O1002 | C002 | 1 | completed | 200.000 | 31/01 17:30 | 31/01 17:35 |
| 4 | O1002 | C002 | 1 | completed | 200.000 | 31/01 17:30 | 01/02 05:00 |
| 5 | O1003 | C001 | 1 | pending | 50.000 | 01/02 04:00 | 01/02 04:01 |
| 6 | O1004 | C999 | 1 | completed | 90.000 | 01/02 07:00 | 01/02 07:02 |
| 7 | O1005 | C002 | 1 | completed | -10.000 | 01/02 07:00 | 01/02 07:02 |
| 8 | O1006 | C001 | 1 | completed | 100.000 | 01/02 12:00 | 02/02 01:00 |

Tất cả các thời điểm trong bảng thuộc **năm 2026** và là **UTC**. Dòng #4 là **sự kiện giao lặp của cùng order/version**, chỉ khác thời điểm ingest. Dòng #2 là **cập nhật hợp lệ**, không phải duplicate của dòng #1. Dòng #6 vi phạm khóa ngoại, dòng #7 vi phạm quy tắc tiền không âm, dòng #8 là **sự kiện đến muộn 13 giờ**.

**Quy tắc pipeline ví dụ:**

- Bronze lưu toàn bộ **8 sự kiện** để truy vết; thông tin nhận diện ở đây là mã nhân tạo.
- Hai record không hợp lệ (#6 và #7) đi **quarantine** với mã lỗi tương ứng.
- Trùng **order_id + source_version** với nội dung nghiệp vụ trùng nhau được gộp khi dựng silver; nếu cùng version nhưng nội dung xung đột thì báo lỗi contract, không im lặng chọn một bản.
- Silver giữ **version lớn nhất cho mỗi order_id** hợp lệ. **O1001** có trạng thái **refunded**, không còn được tính vào doanh số completed.
- Gold nhóm theo **ngày đặt hàng Asia/Ho_Chi_Minh**; không dùng ngày ingest làm ngày bán.

**Kết quả chuẩn để kiểm thử:**

| Đầu ra | Giá trị kỳ vọng | Lý do |
|---|---:|---|
| Bronze records | **8** | Ghi nhận toàn bộ event |
| Quarantine records | **2** | O1004: orphan customer; O1005: amount âm |
| Event duplicate bị gộp | **1** | Bản lặp O1002 version 1 |
| Silver current orders | **4** | O1001, O1002, O1003, O1006 |
| Trạng thái O1001 | **refunded** | Version 2 mới hơn version 1 |
| Gold **2026-02-01** | **300.000 VND** | O1002 200.000 + O1006 100.000 |
| Gold tính O1001 vào completed | **Không** | Trạng thái hiện hành là refunded |

**Kiểm tra múi giờ:** **31/01/2026 17:30 UTC = 01/02/2026 00:30 tại Asia/Ho_Chi_Minh**. Vì vậy O1002 thuộc ngày **01/02** ở gold. Với trường hợp late arrival O1006, dữ liệu có thể đến sau thời điểm đặt hàng 13 giờ: cần kiểm tra cơ chế backfill hoặc cập nhật lại partition của ngày 01/02, tránh đóng kỳ quá sớm.

### 6.2. Vì sao fixture này hữu ích?

Tám dòng đủ để bắt nhiều lỗi nghiệp vụ mà một bộ dữ liệu ngẫu nhiên có thể không tình cờ sinh ra:

- JOIN làm rơi key hoặc chấp nhận orphan.
- Dùng **MAX(ingested_at)** thay cho version để chọn cập nhật.
- Đếm lặp một event thành hai đơn.
- Coi trạng thái **refunded** là **completed**.
- Nhóm theo ngày UTC thay vì ICT.
- Bỏ sót event đến muộn khi chạy incremental.
- Lặng lẽ bỏ record lỗi mà không ghi quarantine/audit.

Đây là fixture dành cho **contract/integration test**, chưa phải dữ liệu đủ để kiểm tra throughput lớn hoặc skew cực đoan.

## 7. Tạo và quản lý dữ liệu synthetic có thể tái lập

**Reproducibility** nghĩa là cùng input, seed, phiên bản generator, schema và cấu hình thời gian sẽ sinh ra cùng dữ liệu/kỳ vọng. Không phụ thuộc vào đồng hồ thật nếu test cần kết quả cố định.

### 7.1. Generator nhỏ bằng Python

Ví dụ chỉ dùng thư viện chuẩn để tạo **100 đơn hợp lệ**, phục vụ thử phép biến đổi cơ bản. Dùng mã định danh giả, timestamp cố định và seed cố định:

~~~python
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random

rng = Random(2026)
origin = datetime(2026, 2, 1, 0, 0, tzinfo=timezone.utc)
customer_ids = [f"C{i:03d}" for i in range(1, 11)]
statuses = ["pending", "completed", "cancelled"]

rows = []
for i in range(1, 101):
    ordered_at = origin + timedelta(minutes=i * 7)
    ingested_at = ordered_at + timedelta(minutes=rng.randint(1, 10))
    rows.append({
        "order_id": f"O{i:05d}",
        "customer_id": rng.choice(customer_ids),
        "source_version": 1,
        "status": rng.choice(statuses),
        "total_amount_vnd": rng.choice([10000, 50000, 100000]),
        "ordered_at_utc": ordered_at.isoformat(),
        "ingested_at_utc": ingested_at.isoformat(),
    })

output = Path("orders_synthetic.jsonl")
with output.open("w", encoding="utf-8") as handle:
    for row in rows:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")

print(f"Wrote {len(rows)} synthetic order events to {output}")
~~~

**Lưu ý:** đây là nguồn **hợp lệ cơ bản**, không bao gồm mọi ca lỗi ở mục 6. Muốn tạo bộ **đảm bảo phủ edge cases**, hãy ghép fixture riêng có kỳ vọng cụ thể; không trông chờ generator ngẫu nhiên tạo đúng duplicate và version conflict trong mọi lần chạy.

**Không lấy dữ liệu nhạy cảm làm seed.** Nếu một công cụ synthetic học từ production, phải đánh giá phương pháp huấn luyện, quyền truy cập, nguy cơ ghi nhớ record hiếm và việc xuất mẫu; “synthetic” tự thân không chứng minh an toàn tuyệt đối.

### 7.2. Synthetic quy mô lớn phải có profile

Một generator hiệu năng nên nhận tham số minh bạch:

~~~yaml
generator:
  version: 2
  seed: 2026
  row_count: 1000000
  customer_cardinality: 100000
  order_amount_vnd:
    min: 0
    max: 5000000
  event_profile:
    duplicates_fraction: 0.02
    late_events_fraction: 0.03
    updates_fraction: 0.05
  key_distribution:
    hot_key_fraction: 0.01
    hot_key_event_share: 0.30
  output:
    format: parquet
    target_file_size_mb: 128
~~~

Đây là **hợp đồng đầu vào giả định của generator nội bộ**, không phải cấu hình được Spark tự hiểu. Phải định nghĩa rõ các tỷ lệ là tính **trên event hay entity**, có giao nhau hay không, và sau sinh **kiểm tra lại profile thực tế**. Với 1.000.000 dòng và 3% late events, kỳ vọng xấp xỉ **30.000 event**, nhưng vì các tỷ lệ có thể cùng áp dụng trên một event nên không được cộng số phần trăm để suy ra tổng record lỗi.

Nên lưu **generator version, seed, data profile, schema version, hash của manifest và ngày sinh** cùng artifact test để phân biệt hồi quy code với thay đổi fixture.

## 8. Nếu cần dữ liệu trích mẫu: giữ quan hệ và kiểm soát riêng tư

Dữ liệu sản xuất có thể có phụ thuộc phức tạp khó tổng hợp từ đầu, như nhiều order_items trên một order hoặc lịch sử trạng thái của từng entity. Khi quy trình được phê duyệt cho phép lấy mẫu, cần thiết kế **lấy mẫu nhất quán** và **xử lý dữ liệu nhạy cảm trước khi công bố vào môi trường thử**.

### 8.1. Lấy mẫu theo entity, không theo từng bảng độc lập

Ví dụ có các bảng:

~~~text
customers(customer_id)
orders(order_id, customer_id)
order_items(order_item_id, order_id)
payments(payment_id, order_id)
~~~

Lấy ngẫu nhiên 1% ở mỗi bảng độc lập dễ tạo order không có customer, order_items không có order hoặc mất lịch sử payment. Một cách làm phù hợp là:

1. Chọn một tập **customer_id** từ hệ nguồn bằng chiến lược ổn định, ví dụ hash partition có salt trong hệ xử lý được phép.
2. Lấy toàn bộ hoặc tập **orders** cần thiết thuộc khách đã chọn.
3. Theo khóa phụ thuộc, lấy **order_items/payments** liên quan.
4. Áp dụng phép biến đổi bảo vệ đã được phê duyệt **nhất quán trên mọi bảng và mọi trường liên kết**.
5. Kiểm tra khóa ngoại, phân phối, số lượng và khả năng tái nhận dạng trước khi đưa vào môi trường thử.

Nếu yêu cầu mô phỏng lỗi orphan, hãy tạo một tập lỗi **có chủ đích, tách nhãn**. Đừng để lỗi do sampling ngẫu nhiên bị hiểu nhầm là chất lượng production.

### 8.2. Chính sách trước khi chuyển dữ liệu

Nên xác định các trường: **mục đích**, **căn cứ được phép**, **data owner/steward**, **loại dữ liệu**, **nơi nhận**, **người được truy cập**, **retention/TTL**, **quy trình xóa**, **log/audit** và **cách xử lý nếu dữ liệu bị lộ**.

Không chuyển nguyên email, số điện thoại, địa chỉ, access token, request payload hoặc dữ liệu thanh toán vào môi trường dev cá nhân. Những trường vẫn cần cho test nên được thay thế bằng giá trị giả hoặc một dạng xử lý khác đã được kiểm soát; kiểm tra **các trường tự do và JSON nested**, vì PII thường nằm ngoài những cột tên hiển nhiên.

**Lưu ý:** ngay cả khi đã thay ID, giao dịch hiếm, vị trí, thời gian chính xác và dữ liệu liên kết vẫn có thể tái xác định cá nhân. “Có masking” không phải lý do để bỏ qua đánh giá riêng tư hoặc cấp quyền mở cho tất cả.

## 9. Triển khai pipeline thử với Spark và dbt

### 9.1. Kiểm chứng biến đổi Spark bằng SQL tham khảo

Giả sử fixture được đọc vào bảng tạm **bronze_orders_events**, khách hàng vào **test_customers**. SQL dưới đây mô tả các bước làm sạch và chọn version mới nhất; cú pháp kiểu, hàm và thao tác ghi kết quả cần điều chỉnh theo engine thực tế.

~~~sql
-- Buoc 1: chi giu event hop le theo contract mau.
WITH valid_events AS (
    SELECT
        e.order_id,
        e.customer_id,
        e.source_version,
        e.status,
        e.total_amount_vnd,
        e.ordered_at_utc,
        e.ingested_at_utc
    FROM bronze_orders_events e
    JOIN test_customers c
      ON e.customer_id = c.customer_id
    WHERE e.order_id IS NOT NULL
      AND e.customer_id IS NOT NULL
      AND e.source_version >= 1
      AND e.total_amount_vnd >= 0
      AND e.status IN ('pending', 'completed', 'cancelled', 'refunded')
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC, ingested_at_utc DESC
        ) AS row_num
    FROM valid_events
)
SELECT
    order_id,
    customer_id,
    source_version,
    status,
    total_amount_vnd,
    ordered_at_utc
FROM ranked
WHERE row_num = 1;
~~~

Đoạn SQL trên để **minh họa kết quả silver**, chưa xử lý đầy đủ xung đột payload ở cùng version và chưa tạo quarantine. Trong pipeline thật, phải thêm bước phát hiện **order_id + source_version có payload nghiệp vụ khác nhau**, kiểm tra null/type/schema và ghi lý do loại bỏ rõ ràng. Đừng dùng lựa chọn “record ingest muộn nhất” để lặng lẽ giải quyết xung đột sự kiện.

Nếu source hỗ trợ **event sequence/transaction version**, sử dụng thứ tự nguồn đáng tin cậy để xác định bản mới; timestamp ingest chỉ dùng làm tie-breaker khi hợp đồng cho phép. Với CDC có delete/tombstone, mô hình silver phải xử lý hành động delete và không tái tạo dòng từ event cũ.

### 9.2. Tổng hợp gold theo ngày nghiệp vụ

Với Spark SQL có session timezone được cấu hình **UTC**, ý tưởng tổng hợp là:

~~~sql
WITH completed_orders AS (
    SELECT
        CAST(
            from_utc_timestamp(ordered_at_utc, 'Asia/Ho_Chi_Minh')
            AS DATE
        ) AS order_date,
        total_amount_vnd
    FROM silver_orders
    WHERE status = 'completed'
)
SELECT
    order_date,
    SUM(total_amount_vnd) AS gross_sales_vnd
FROM completed_orders
GROUP BY order_date;
~~~

Hàm chuyển múi giờ và kiểu **TIMESTAMP** có khác biệt theo engine. Trong thực tế, phải kiểm chứng **cách parser lưu UTC, timezone của Spark session và logic đặt ngày** trước khi sử dụng. Không nhóm trực tiếp theo **DATE(ordered_at_utc)** nếu định nghĩa sản phẩm dùng ngày tại Việt Nam.

**Assertion cho fixture:** có đúng **một dòng order_date = 2026-02-01** với **gross_sales_vnd = 300000**; ngày đặt hàng không được thay bằng ngày ingest và trạng thái refunded không được cộng vào completed.

### 9.3. dbt model contract và data tests

Ví dụ file **models/schema.yml** của dự án dbt:

~~~yaml
version: 2

models:
  - name: fct_sales_daily
    description: >
      Mot dong cho moi ngay dat hang theo Asia/Ho_Chi_Minh;
      chi gom don completed, chua tru hoan tien.
    columns:
      - name: order_date
        description: Ngay dat hang theo gio Viet Nam
        data_tests:
          - not_null
          - unique
      - name: gross_sales_vnd
        description: Tong gia tri don completed theo VND
        data_tests:
          - not_null
~~~

Kiểm tra **not_null/unique** là nền tảng nhưng **chưa chứng minh số tổng đúng**. Cần bổ sung assertion kết quả fixture **2026-02-01 → 300000 VND**, ràng buộc trạng thái nguồn, đối soát số đơn, phát hiện duplicate và kiểm tra accepted_values/relationships trên model thích hợp.

Có thể dùng **dbt seed** để nạp các CSV test phù hợp và **dbt build** cho các model/test trong schema thử. Vì tên profile, adapter, selector và quyền target khác nhau, câu lệnh thực thi mẫu phải được cấu hình theo dự án thay vì chạy trực tiếp vào production:

~~~bash
dbt seed --target ci
dbt build --target ci --select +fct_sales_daily
~~~

**Target ci** phải ánh xạ tới **catalog/schema/test warehouse và credential riêng**. Chỉ đặt tên target là “ci” không đảm bảo an toàn nếu cấu hình vẫn trỏ tới production.

### 9.4. Kiểm thử tính tái lập và chạy lại

Với cùng fixture và code:

1. Chạy toàn bộ pipeline vào schema test rỗng; lưu output manifest và chỉ số.
2. Chạy lại **cùng tập event**. Nếu pipeline yêu cầu idempotent, số dòng silver/gold và tổng tiền **không được tăng**.
3. Gửi lại event **O1002 version 1**; nó không được tạo đơn mới.
4. Gửi event update **O1001 version 2** sau version 1; silver phải là refunded.
5. Thử rollback/rebuild từ bronze: kết quả đã được kiểm chứng phải giống đường incremental trong phạm vi cùng snapshot đầu vào.

Nếu job incremental có side effect tới hệ bên ngoài, cần giả lập hoặc sandbox để lần chạy lại không gửi giao dịch/thông báo thực.

## 10. Các tình huống biên phải có trong dữ liệu thử

### 10.1. Chất lượng và schema

| Tình huống | Fixture cần tạo | Kết quả mong đợi |
|---|---|---|
| **Null bắt buộc** | order_id hoặc ordered_at null | Reject/quarantine theo contract |
| **Khóa ngoại thiếu** | customer_id = C999 khi customers không có C999 | Quarantine hoặc xử lý theo policy đã định |
| **Duplicate** | Cùng order_id + source_version + payload, ingest lần nữa | Không đếm thêm đơn |
| **Version conflict** | Cùng key/version nhưng status hoặc amount khác | Báo lỗi nguồn, không chọn ngẫu nhiên |
| **Kiểu dữ liệu sai** | amount = "one hundred"; timestamp không parse được | Reject rõ lý do |
| **Decimal vượt precision** | Giá trị vượt DECIMAL(20,0) hoặc scale sai | Validation lỗi, tránh làm tròn im lặng |
| **Enum lạ** | status = "chargeback_pending" khi contract chưa hỗ trợ | Reject/cảnh báo và xử lý thay đổi contract |
| **Schema evolution** | Thêm field tùy chọn, đổi field bắt buộc, đổi tên | Tương thích hoặc fail có kiểm soát theo schema version |
| **Nested field thiếu** | shipping.address không có city theo quy tắc yêu cầu | Kết quả đúng quy tắc nullable và DLQ |
| **Boundary timestamp** | 31/01 17:30 UTC thuộc 01/02 ICT | Nhóm đúng ngày nghiệp vụ |

### 10.2. Streaming, retry và thời gian

- **Out-of-order:** version 3 đến trước version 2; trạng thái cuối không được lùi về version 2.
- **Late event:** một event đến sau watermark hoặc thời điểm đóng kỳ; hệ thống cần quy tắc bù/trễ rõ ràng.
- **At-least-once delivery:** event được giao lại sau retry; thao tác downstream phải idempotent hoặc có key dedup.
- **Poison message:** event liên tục parse lỗi; chuyển DLQ/quarantine và có ngưỡng cảnh báo, không kẹt toàn stream vô thời hạn.
- **Restart từ checkpoint:** dừng và chạy lại consumer; không mất record hoặc đếm đôi trong phạm vi semantic guarantee đã công bố.
- **Backfill:** phát lại toàn bộ một partition cũ; kết quả golden phải không sai lệch khi đã xác định quy tắc update.
- **Schema compatibility:** producer mới thêm field, consumer cũ vẫn xử lý theo chính sách tương thích hoặc fail có giải thích.
- **Clock skew:** event time và ingest time có thể lệch; không mặc định timestamp từ client luôn chính xác.

**Exactly-once** là thuộc tính của chuỗi **nguồn → xử lý → sink** với các giả định và hỗ trợ cụ thể; không được tuyên bố “đảm bảo exactly-once” chỉ vì bật checkpoint. Test nên so sánh **số bản ghi và trạng thái đầu ra khi retry/restart** với hợp đồng đã công bố.

### 10.3. Performance: skew và small files

Với Spark, dữ liệu test phải đủ lớn để kiểm tra **join skew**, số lượng partition, kích thước file, shuffle spill, chi phí scan và hiệu năng MERGE. Hai bộ dữ liệu cùng một triệu dòng nhưng một bộ phân bố khóa đều, bộ còn lại tập trung vào một customer_id sẽ có hành vi join khác nhau.

Tạo ít nhất hai profile: **baseline phân bố đều** và **skew stress**; đo p50/p95 runtime, bytes shuffled, số task bị lệch, file count, throughput và khả năng đáp ứng SLO. Không đưa con số “nhanh” vào gate nếu chưa xác định môi trường compute, giới hạn tài nguyên và dung sai giữa các lần chạy.

## 11. Luồng CI/CD cho dữ liệu thử nghiệm

Một workflow DataOps nên coi **môi trường và fixture là mã nguồn có version**, đồng thời coi việc dọn tài nguyên là phần bắt buộc của job.

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["Lint SQL/Python/YAML + schema validation"]
    B --> C["Provision isolated test resources"]
    C --> D["Seed synthetic/fixture version"]
    D --> E["Run Spark ingest + transforms"]
    E --> F["Run dbt models + tests"]
    F --> G["Contract, quality, lineage và assertions"]
    G --> H{"Kết quả đạt?"}
    H -- "Không" --> I["Block release + lưu bằng chứng"]
    H -- "Có" --> J["Approve quality gate"]
    I --> K["Cleanup / TTL check"]
    J --> K
~~~

### 11.1. Trình tự chạy đề xuất

1. **Validate đầu vào:** kiểm tra YAML/JSON/CSV schema, dữ liệu không chứa secret/PII thật, kiểm tra compatibility và hash artifact.
2. **Provision:** tạo schema/bucket prefix/topic/checkpoint riêng theo run_id, áp dụng IAM và quota test.
3. **Seed:** nạp fixture cố định, thêm synthetic profile nếu cần; kiểm tra số dòng seed, khóa quan hệ và metadata.
4. **Execute:** chạy job Spark, dbt, kiểm tra workflow DAG và đường dữ liệu từ nguồn tới sink.
5. **Assert:** so sánh với expected result, kiểm tra quarantine, quality, schema, lineage, idempotency, log và quyền.
6. **Report:** xuất số liệu test, log lỗi đã redacted, code commit, fixture version, run_id và tên môi trường.
7. **Cleanup:** hủy tài nguyên tạm ở cả nhánh thành công và thất bại; job dọn rác độc lập xử lý môi trường bị bỏ quên.

Nếu test thất bại, cần giữ **báo cáo và metadata vừa đủ để điều tra**, không nhất thiết giữ dữ liệu nhạy cảm hoặc toàn bộ cluster đang chạy. Có thể lưu mẫu đã redacted và manifest để tái tạo test về sau.

### 11.2. Quality gate theo mức rủi ro

| Mức kiểm tra | Gate điển hình | Chạy khi nào |
|---|---|---|
| **Static/contract** | SQL parse, schema hợp lệ, không tham chiếu prod ngoài whitelist | Mọi PR |
| **Unit/fixture** | Kết quả đúng 8→2 quarantine→4 silver→300.000 VND gold | Mọi PR ảnh hưởng logic |
| **Integration** | Kết nối và quyền Spark/metastore/dbt/stream hoạt động | PR thay code tích hợp hoặc trước merge |
| **Idempotency/replay** | Chạy lại không đếm đôi, update version đúng | Khi đổi CDC/incremental |
| **Security** | Principal CI bị từ chối đọc/ghi production, secret không lộ log | Khi đổi IAM/connector/target |
| **Performance** | Chỉ số nằm trong ngưỡng đã định cho profile tải | Có lịch hoặc khi đổi code có rủi ro hiệu năng |
| **Staging acceptance** | SLO, quan sát, rollback/restore, data product contract | Trước release ảnh hưởng rộng |

Gate cần **fail rõ ràng** nếu không tạo được môi trường hoặc thiếu nguồn kiểm thử bắt buộc; không biến lỗi “không chạy được test” thành “pass” chỉ vì không có assertion thất bại.

## 12. DataOps observability ngay từ môi trường test

Môi trường thử nghiệm là nơi kiểm tra không chỉ dữ liệu, mà cả **khả năng giải thích và vận hành khi có lỗi**.

### 12.1. Những tín hiệu cần thu

| Nhóm | Ví dụ đo | Khi nào coi là vấn đề |
|---|---|---|
| **Ingest completeness** | Số event nguồn, bronze, reject, duplicate | Mất event không có lý do |
| **Freshness / lag** | event_at, ingested_at, commit_at, available_at | Dữ liệu trễ hơn SLO theo mốc đo |
| **Quality** | NOT NULL, UNIQUE, relationships, accepted_values, reconciliation | Test bắt buộc lỗi hoặc quarantine vượt ngưỡng |
| **Pipeline health** | Retry, timeout, checkpoint recovery, batch ID | Job bị lặp side effect hoặc không khôi phục đúng |
| **Lineage** | Source → Spark → silver → dbt → gold | Thiếu liên kết khi model thay đổi |
| **Schema drift** | Version nguồn và bản được áp dụng, field type | Schema không tương thích mà pipeline vẫn báo xanh |
| **Runtime/cost** | CPU, memory, shuffle, file count, chi phí theo run | Vượt ngân sách hay phát sinh small-file pathology |
| **Security** | Access denied expected/unexpected, identity, resource | Đường prod truy cập thành công ngoài ý định |

**Không chỉ đo số job thành công.** Một job kết thúc exit code 0 nhưng ghi 0 dòng vì đọc nhầm prefix vẫn có thể là thất bại nghiêm trọng. Cần quality assertion theo dữ liệu và kiểm tra metadata **đúng environment**.

### 12.2. Run manifest để truy nguyên

Một test report hữu ích chứa:

~~~yaml
run_id: ci-287
commit: example-sha
environment: ci
fixture_version: orders-fixture-v1
generator_seed: 2026
schema_version: orders-event-v2
pipeline:
  spark_job: orders-transform
  dbt_selector: +fct_sales_daily
results:
  bronze_events: 8
  quarantine_events: 2
  silver_current_orders: 4
  gold_sales_2026_02_01_vnd: 300000
checks:
  schema: passed
  data_quality: passed
  idempotency: passed
  production_access_denied: passed
resource_cleanup:
  state: completed
~~~

Đây là **mẫu báo cáo kỳ vọng**, không phải kết quả đã chạy. Trường **resource_cleanup: completed** chỉ được đặt sau khi công cụ xác nhận dọn xong. Tập hợp run manifest và lineage giúp phân biệt thay đổi dữ liệu đầu vào với thay đổi code, engine hoặc cấu hình.

## 13. Vận hành an toàn: danh tính, quyền và vòng đời

### 13.1. Quyền tối thiểu

Một job chạy ở CI có thể cần **CREATE/INSERT/SELECT/DROP** trong **schema test của chính run**, quyền ghi prefix riêng và quyền tạo topic test. Nó không cần quyền đọc PII production, sửa catalog chung, xóa backup hoặc truy vấn mọi schema.

Phải kiểm tra cả **SQL access** và **object storage access**: người dùng bị DENY qua view/SQL có thể vẫn đọc file nếu storage credential cấp quá rộng. Cần role riêng cho fixture generator, Spark transform, dbt test, CI deploy và cleanup, hoặc một thiết kế quyền tối thiểu tương đương có chủ sở hữu rõ ràng.

### 13.2. Dữ liệu test cũng có vòng đời

Cho mỗi môi trường, xác định:

- **Người sở hữu và mục đích** tạo môi trường.
- **Thời gian tối đa tồn tại** của compute, schema, topic, file, checkpoint, log và cache.
- **Quyền truy cập, phân loại và mã hóa** phù hợp với loại dữ liệu thực sự dùng.
- **Cách xóa**, xử lý object version/snapshot và bằng chứng dọn thực tế.
- **Quy định cho artifact test**, nhất là log lỗi hoặc dữ liệu quarantine có thể chứa payload.
- **Ngân sách/quota**, chống job test vô hạn, và cảnh báo tài nguyên mồ côi.

Nếu dữ liệu đã được trích từ nguồn nhạy cảm, thêm yêu cầu audit đường chuyển, phê duyệt owner, retention, danh sách principal và giới hạn export. Xử lý masking/anonymization phải được kiểm tra lại sau mỗi lần refresh.

### 13.3. Môi trường test không được gửi tác động thật

Giả sử pipeline có bước gửi email, gọi API thanh toán, kích hoạt webhook hay ghi dòng vào hệ thống vận hành. Trong integration test, dùng **mock/sandbox endpoint** hoặc hàng đợi thử nghiệm. Một tài khoản dịch vụ test truy cập được địa chỉ production có thể tạo side effect ngay cả khi dữ liệu đầu vào hoàn toàn giả.

**Không dùng cờ “dry_run: true” làm lớp bảo vệ duy nhất** nếu job vẫn có credential thật; nên chặn ở cả policy, endpoint và mạng khi khả thi.

## 14. Đo xem môi trường thử nghiệm có “phù hợp” chưa

Không nên đánh giá chỉ bằng số test được viết. Các chỉ số giúp xem xét:

| Metric | Cách đo có mẫu số | Ý nghĩa |
|---|---|---|
| **Scenario coverage** | Tình huống rủi ro đã có fixture và assertion / tổng tình huống đã xác định | Có bỏ sót duplicate, late, schema drift? |
| **Contract coverage** | Data contract bắt buộc được kiểm thử / tổng contract trong phạm vi | Bảo vệ cam kết dữ liệu |
| **Referential integrity** | Relationship hợp lệ trong dữ liệu **được kỳ vọng hợp lệ** / tổng relationship cần hợp lệ | Phân biệt lỗi chủ động và lỗi tạo data |
| **Deterministic replay rate** | Lần chạy lại cho cùng kết quả / tổng lần replay với input/cấu hình cố định | Đánh giá tái lập |
| **Quarantine assertion pass** | Ca lỗi được phân loại đúng / tổng ca lỗi được đưa vào | Kiểm tra xử lý data bẩn |
| **Telemetry completeness** | Run có đủ dữ liệu log, metric, lineage / tổng run được yêu cầu | Phát hiện job “xanh” nhưng thiếu bằng chứng |
| **Cleanup success rate** | Môi trường hết hạn được dọn và xác minh / tổng môi trường tới hạn | Kiểm soát chi phí và tồn lưu dữ liệu |
| **CI duration/cost** | p50/p95 phút chạy và chi phí trên mỗi run | Tránh test quá nặng làm chậm phát triển |

Ví dụ nhóm có **20 tình huống rủi ro** được thống nhất, trong đó **15** có fixture, assertion và kết quả kỳ vọng thì **scenario coverage = 15/20 = 75%**. Nếu chỉ 8/15 ca được chạy trên engine tích hợp thật, cần hiển thị thêm **integration coverage** thay vì quảng bá 75% như đã kiểm thử end-to-end.

Đối với kiểm thử hiệu năng, hãy so **cùng cấu hình tài nguyên, cùng workload và profile dữ liệu**. Nếu nâng compute gấp đôi, thời gian giảm không thể được diễn giải đơn giản là code đã tối ưu.

## 15. Sai lầm thường gặp và cách xử lý

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chép toàn bộ production vào dev để “giống thật” | Rủi ro PII, chi phí cao, quyền khó quản lý | Ưu tiên fixture/synthetic; chỉ trích mẫu qua quy trình được phê duyệt |
| Dữ liệu ngẫu nhiên không có seed/version | Test chập chờn, khó tái tạo lỗi | Cố định seed, manifest và phiên bản generator |
| Chỉ có ca dữ liệu sạch | Không phát hiện quarantine, retry, schema drift | Thiết kế edge-case fixture với expected result |
| Lấy mẫu độc lập từng bảng | Mất khóa ngoại, sai phân phối quan hệ | Lấy mẫu theo entity rồi mở rộng tới bảng con |
| Thay ID bằng HASH rồi coi ẩn danh | Vẫn có khả năng liên kết/tái nhận dạng | Đánh giá riêng tư và chọn kỹ thuật phù hợp |
| Dùng chung credential test và production | Lỗi hoặc xâm nhập test ảnh hưởng prod | Workload identity, secrets và policy tách biệt |
| Test dbt chỉ bằng NOT NULL/UNIQUE | Số liệu tổng hợp sai vẫn có thể pass | Golden fixture, reconciliation và semantic tests |
| Không kiểm tra timezone | Dồn đơn sai ngày, đặc biệt cuối tháng | Fixture có boundary UTC → local |
| Không thử duplicate/update/late events | MERGE/incremental sai mà không biết | Test version ordering, replay và watermark |
| Chạy lại tăng số dòng | Pipeline không idempotent | Kiểm thử replay, unique key và side effect |
| Staging chỉ chứa vài dòng | Không phát hiện skew, small files, bottleneck | Performance profile đủ quy mô và phân phối |
| Fail test vẫn để lại cluster/topic | Chi phí, dữ liệu thử tồn lưu | Cleanup on failure và orphan reaper |
| Ghi dữ liệu nhạy cảm trong log/quarantine | Tạo thêm nơi rò rỉ | Redact, phân quyền, retention riêng |
| Gọi nhầm API production trong test | Phát sinh giao dịch hoặc thông báo thật | Mock/sandbox, network policy và credential test |

## 16. Bài thực hành: tạo môi trường CI cho pipeline đơn hàng

### 16.1. Đề bài

Bạn phụ trách pipeline **API/topic → Spark bronze/silver → dbt gold → BI**. Nhóm yêu cầu khi mở pull request thay đổi logic xử lý đơn, CI phải chạy đầy đủ fixture ở mục 6, tạo tài nguyên tạm và chứng minh không có truy cập production trái phép.

**Ràng buộc:**

- Mỗi CI run có **run_id** riêng và có thể chạy song song.
- Test dùng mã khách hàng nhân tạo **C001/C002**, không dùng PII thật.
- Topic, storage prefix, schema, checkpoint, service identity và output phải phân biệt với production.
- Cửa sổ xử lý ví dụ cần nhận được event O1006 **đến muộn 13 giờ**.
- Logic silver áp dụng **source_version lớn nhất**, không nhân đôi event.
- Gold nhóm ngày theo **Asia/Ho_Chi_Minh**.
- Môi trường được dọn sau khi kết thúc; có cơ chế xử lý tài nguyên mồ côi.

### 16.2. Việc cần làm

1. Vẽ sơ đồ ranh giới môi trường, ghi rõ **nơi chứa dữ liệu, credential, topic, checkpoint, catalog/schema và report**.
2. Viết đặc tả tạo môi trường theo **run_id**, timeout, TTL, quyền đọc/ghi và điều kiện từ chối production.
3. Tạo tập **customers C001/C002** và tám event ở mục 6 bằng fixture dạng CSV/JSONL; định nghĩa schema và expected output.
4. Lập kiểm tra **bronze = 8**, **quarantine = 2**, **silver = 4**, **O1001.status = refunded** và **gold 2026-02-01 = 300000 VND**.
5. Chạy lại cùng event hoặc mô phỏng replay để kiểm tra **idempotency**; bổ sung ca xung đột cùng version nhưng payload khác.
6. Đề xuất một profile synthetic quy mô lớn để thử skew/partition và ghi cách xác minh phân phối thực tế.
7. Thiết kế job cleanup, logging, lineage, bằng chứng pass/fail, quyền và chi phí cho lần chạy.

### 16.3. Gợi ý tự đối chiếu

- Bản ghi **O1002** lặp có cùng key/version/payload và chỉ được tính **một đơn** ở silver.
- Bản **O1001 version 2** thay đổi trạng thái thành **refunded**; bản version 1 không còn là trạng thái hiện hành. Đây là cập nhật, không phải lỗi duplicate.
- **O1004** bị loại do thiếu parent customer; **O1005** do tổng tiền âm; cả hai vẫn xuất hiện trong log/quarantine với mã lỗi.
- **O1006** đến muộn nhưng ngày nghiệp vụ vẫn là **01/02/2026 ICT**. Có thể phải cập nhật lại partition ngày đó.
- **O1002** đặt lúc 17:30 UTC ngày 31/01, tức 00:30 ICT ngày 01/02; chỉ dùng DATE UTC sẽ ra sai.
- Tổng completed của ngày 01/02 ở trạng thái cuối là **200.000 + 100.000 = 300.000 VND**; không cộng đơn refunded/pending.
- Một lần chạy “pass” phải có **assertion kết quả**, **audit đúng môi trường**, **bằng chứng quyền production bị từ chối** và **cleanup đã được xác minh**.

## 17. Checklist đưa vào dự án

Trước khi tuyên bố môi trường thử nghiệm sẵn sàng, kiểm tra:

- [ ] Đã xác định loại môi trường và mục tiêu của mỗi bộ test.
- [ ] Fixture có schema/contract, seed, version, owner và expected results.
- [ ] Có cả dữ liệu hợp lệ và ca lỗi **có chủ đích**, phân biệt rõ kết quả kỳ vọng.
- [ ] Dữ liệu có quan hệ hợp lệ ở những dòng phải hợp lệ; orphan được chủ động tạo để test.
- [ ] Có ca duplicate, update, late, timezone, schema drift và replay cho pipeline cần chúng.
- [ ] Synthetic hiệu năng có profile cardinality, skew, size và có kiểm tra sau sinh.
- [ ] Không đưa secret/PII thật vào file thử; dữ liệu trích đã được phê duyệt và kiểm tra riêng tư.
- [ ] Compute, storage, warehouse, topic, checkpoint và credential tách biệt production.
- [ ] CI không thể đọc/ghi tài nguyên production ngoài phạm vi được phép.
- [ ] Spark/dbt tests xác nhận **dữ liệu đúng**, không chỉ code compile hoặc job exit 0.
- [ ] Môi trường chạy lại cho kết quả ổn định; khi fixture thay đổi có manifest và review.
- [ ] Có log, metric, quality, lineage, chi phí, báo cáo CI và điều kiện chặn release.
- [ ] Có cleanup sau success/failure, TTL, orphan reaper và bằng chứng tài nguyên đã được dọn.

## 18. Tổng kết

**Tạo môi trường thử nghiệm với dữ liệu phù hợp** là thiết kế đồng thời **đường chạy kỹ thuật, tập dữ liệu có ý nghĩa và cơ chế kiểm chứng**. Một môi trường test tốt không cần sao chép dữ liệu production; nó cần tái hiện đủ những rủi ro mà thay đổi hiện tại có thể tạo ra, từ duplicate, CDC, late event, timezone, JOIN, quality, quyền truy cập tới hành vi ở quy mô lớn.

Trong kiến trúc data warehouse/lakehouse, hãy dùng **fixture nhỏ có kết quả chuẩn** cho CI, **synthetic có profile được kiểm tra** cho integration/performance, **danh tính và tài nguyên riêng** cho mọi run, cùng **Spark/dbt assertions, lineage, observability và cleanup** trong vòng đời DataOps. Mỗi lần chạy phải để lại bằng chứng **đã kiểm thử gì, với dữ liệu nào, kết quả nào và môi trường nào** để nhóm có thể tin cậy quyết định triển khai.
