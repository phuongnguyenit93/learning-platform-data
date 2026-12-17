# Quản lý artifact, lịch sử thực thi và thông tin phiên bản

## 1. Vì sao cần quản lý bằng chứng của từng lần chạy?

Một pipeline có thể chạy ba lệnh liên tiếp: kiểm tra freshness, build và tạo tài liệu. Nếu đội vận hành chỉ sao chép thư mục target sau lệnh cuối, họ có thể giữ kết quả tạo tài liệu nhưng làm mất bằng chứng về lần build đã thất bại trước đó.

Một vấn đề khác xuất hiện sau khi đổi phiên bản dbt hoặc package: cùng tên model và cùng câu lệnh, nhưng SQL biên dịch, schema artifact hoặc hành vi materialization đã thay đổi. Khi đó, chỉ lưu “job thành công ngày nào” không đủ để giải thích kết quả.

Quản lý artifact tốt giúp trả lời:

- Lần gọi dbt nào tạo ra tệp này?
- Code, package, engine, adapter và cấu hình nào đã được dùng?
- Node nào có kết quả thực thi, node nào chỉ có định nghĩa trong project?
- Bộ bằng chứng có đầy đủ, hợp lệ và còn nguyên vẹn không?
- Baseline dùng cho state/defer thuộc môi trường và bản phát hành nào?
- Có thể điều tra hoặc chạy lại trong giới hạn nào?

Trong Data Engineering, các câu trả lời này nối việc biến đổi dữ liệu với điều phối, kiểm tra chất lượng, lineage và vận hành DataOps. Chúng đặc biệt cần thiết khi kho dữ liệu/lakehouse có nhiều môi trường, nhiều nhánh phát triển và các lần xử lý lại.

Bài dùng một tình huống giả lập tự chứa. Cú pháp lệnh trong tình huống theo **dbt Core 1.10**; đây là lựa chọn để học, không phải khuyến nghị phiên bản hiện hành. Với dòng dbt khác, phải kiểm tra lại lệnh, artifact và schema tương ứng.

## 2. Artifact là bằng chứng của việc gì?

### 2.1. Bốn loại thông tin cần tách

| Loại thông tin | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| Định nghĩa project | Manifest | Project hiểu model, test và quan hệ phụ thuộc ra sao? |
| Kết quả một invocation | Run results; freshness results | Lần gọi cụ thể đã kiểm tra/thực hiện những gì và kết quả ra sao? |
| Metadata được quan sát từ kho dữ liệu | Catalog | Tại lúc thu thập, relation/cột có metadata gì? |
| Ngữ cảnh do hệ thống vận hành bổ sung | Run record, revision, input snapshot, runtime lock | Vì sao lần chạy này khác lần chạy trước? |

Không loại nào thay thế toàn bộ các loại còn lại. Manifest không phải bản sao dữ liệu; catalog không phải lịch sử mọi thay đổi bảng; run results không phải ảnh chụp đầy đủ môi trường chạy.

dbt có nhiều artifact, với schema được phiên bản hóa độc lập. Metadata thường có các thông tin như dbt_version, dbt_schema_version, generated_at và invocation_id. Trường cụ thể cần được đọc theo schema, không mặc định mọi tệp có cấu trúc giống nhau. [Tổng quan artifact của dbt](https://docs.getdbt.com/reference/artifacts/dbt-artifacts).

### 2.2. Manifest: định nghĩa project, không phải danh sách thành công

manifest.json mô tả các tài nguyên, cấu hình và quan hệ phụ thuộc mà dbt hiểu. Nó có thể chứa nhiều tài nguyên hơn tập được chọn chạy. Sự xuất hiện của một model trong manifest không chứng minh relation tương ứng vừa được build thành công. [Cấu trúc và phạm vi manifest](https://docs.getdbt.com/reference/artifacts/manifest-json).

Ứng dụng vận hành thường dùng manifest để:

- Bổ sung tên, loại tài nguyên, package và đường dẫn khi đọc kết quả node.
- Tra quan hệ upstream/downstream để điều tra tác động.
- Làm đầu vào state comparison trong một quy trình đã kiểm soát.

Phải giữ đúng manifest gắn với ngữ cảnh thực thi. Không lấy manifest mới nhất trên nhánh chính rồi dùng nó để diễn giải một kết quả cũ mà không ghi nhận khác biệt.

### 2.3. Run results: kết quả của một lần gọi

run_results.json chứa metadata, args, elapsed_time và results theo node của invocation tương ứng. Các kết quả liên kết với manifest qua unique_id; adapter_response có thể khác theo adapter. Nhiều lệnh khác nhau có thể tạo run results, nên phải xem cả loại lệnh đã chạy. [Tài liệu run results](https://docs.getdbt.com/reference/artifacts/run-results-json).

Ví dụ:

- Kết quả từ build dùng để phân tích các tài nguyên được build/test trong lần gọi đó.
- Kết quả từ compile không chứng minh dữ liệu đã được ghi vào bảng.
- Kết quả từ bước tạo tài liệu không thay thế kết quả build trước nó.

Không diễn giải mọi status=success theo cùng một nghĩa mà bỏ qua command và loại node.

### 2.4. Freshness và catalog có mục đích riêng

Freshness results ghi kết quả kiểm tra độ mới theo nguồn/phạm vi được cấu hình. Trong tình huống dbt Core 1.10, bước dbt source freshness được theo dõi qua sources.json. Đây là kết quả kiểm tra tại một thời điểm, không phải chứng nhận dữ liệu luôn mới.

Các dòng dbt mới có thể bổ sung artifact và thay đổi lệnh freshness; chẳng hạn tài liệu dbt v2 phân biệt freshness.json với sources.json dành cho sources. Collector phải nhận diện hợp đồng theo engine/version thay vì chỉ chờ một tên tệp cố định. [Phạm vi sources.json](https://docs.getdbt.com/reference/artifacts/sources-json).

Catalog ghi metadata relation/cột lấy từ hệ thống dữ liệu. Những thống kê sẵn có phụ thuộc nền tảng và loại relation; thiếu thống kê không được đổi thành số 0. Nó không chứa toàn bộ bản ghi của các bảng đó. [Tài liệu catalog](https://docs.getdbt.com/reference/artifacts/catalog-json).

Trong fixture Core 1.10, catalog được lấy ở bước docs generate. Không suy rằng mọi phiên bản hoặc mọi cấu hình tạo tài liệu đều sinh đúng bộ tệp như fixture.

### 2.5. Logs và các tệp phụ trợ

Logs bổ sung tiến trình, lỗi và các sự kiện có thể không còn trong artifact cuối. Nên lưu cùng ngữ cảnh invocation, đặc biệt với trường hợp process dừng sớm. Định dạng logs có thể thay đổi theo dòng engine; parser của JSON logs cần hợp đồng riêng, không dùng một schema cho mọi phiên bản. [Định dạng logs](https://docs.getdbt.com/reference/global-configs/logs).

Các tệp compiled SQL, run SQL hoặc trang tài liệu có thể giúp điều tra. Tuy nhiên, chúng có thể chứa tên hệ thống hoặc literal nhạy cảm; không mặc định công khai chỉ vì chúng là output của công cụ.

partial_parse.msgpack trong dbt Core 1.x là cache nội bộ hỗ trợ parsing. Nó có vai trò khác với manifest JSON được lưu để trao đổi/điều tra. Không dùng cache làm bản lưu duy nhất của project state hay coi đó là định dạng trao đổi dài hạn. [Cơ chế partial parsing](https://docs.getdbt.com/reference/parsing).

## 3. Các loại “phiên bản” không có cùng ý nghĩa

### 3.1. Tách từng lớp phiên bản

| Lớp | Ví dụ minh họa | Cần lưu ở đâu? |
|---|---|---|
| Code của project | Git commit C1 | Run/invocation provenance |
| Runtime engine | dbt Core 1.10.0 | Môi trường khóa và metadata khi có |
| Adapter | Tên và phiên bản cài thực tế | Runtime inventory |
| Package dbt | Tập dependency đã resolve | package-lock và digest |
| Schema artifact | Manifest v12; run results v6 | metadata.dbt_schema_version |
| Parser của tổ chức | artifact-loader 3.2 | Bản ghi ingestion/normalized |
| Model version | Phiên bản model nếu project sử dụng | Metadata model theo thiết kế project |
| Dữ liệu đầu vào | Snapshot/cutoff/partition set | Provenance của run |
| Chính sách công bố | release-policy-4 | Bản ghi quyết định publication |

Hai artifact dùng cùng schema chưa chắc do cùng engine version tạo. Cùng engine version cũng chưa chứng minh package, code và input giống nhau.

Số v12 của manifest không có nghĩa project đang chạy dbt phiên bản 12. Schema manifest và phiên bản dbt liên quan nhưng không bằng nhau. [Quan hệ phiên bản manifest và dbt](https://docs.getdbt.com/reference/artifacts/manifest-json).

### 3.2. Đọc schema từ chính tệp

Đoạn sau chỉ là **trích phần metadata** của một manifest giả lập, không phải manifest hoàn chỉnh:

```json
{
  "metadata": {
    "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
    "dbt_version": "1.10.0",
    "generated_at": "2026-12-03T00:08:40Z",
    "invocation_id": "58ad8c61-0e01-4ab6-8cc5-000000001102"
  }
}
```

Run results tương ứng dùng schema riêng:

```json
{
  "metadata": {
    "dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v6.json",
    "dbt_version": "1.10.0",
    "generated_at": "2026-12-03T00:08:40Z",
    "invocation_id": "58ad8c61-0e01-4ab6-8cc5-000000001102"
  }
}
```

Collector dùng **artifact type + schema URL đã được kiểm soát** để chọn validator/parser phù hợp. Không suy schema từ tên file hoặc đọc con số v12 rồi dùng cùng bộ parser cho run results v6.

Có thể đối chiếu cấu trúc với [schema manifest v12](https://schemas.getdbt.com/dbt/manifest/v12.json) và [schema run results v6](https://schemas.getdbt.com/dbt/run-results/v6.json). Không tự sửa giá trị dbt_schema_version trong raw artifact để parser cũ chấp nhận nó.

### 3.3. Git commit là cần nhưng chưa đủ

Cùng commit có thể chạy ra SQL khác khi:

- Package được resolve khác.
- Biến runtime, target hoặc cấu hình environment thay đổi.
- Adapter/engine thay đổi.
- Source relation/cutoff khác.
- Macro đọc metadata hiện tại từ warehouse.
- Đầu vào incremental đã có trạng thái đích khác.

Vì thế cần ghi commit cùng trạng thái working tree và bundle code thực sự được dùng nếu cho phép chạy với thay đổi chưa commit. Nếu quy trình sản xuất yêu cầu checkout sạch, phải thực thi điều kiện đó ở runner; một trường “clean=true” không có kiểm chứng chỉ là lời khai.

Không ghi nhãn nhánh như main thay cho commit bất biến. Nhánh có thể di chuyển; commit là định danh code rõ hơn.

### 3.4. Khóa dependency và runtime

package-lock.yml lưu phiên bản/revision đã resolve của các package dbt. Đưa lock file vào quản lý phiên bản và lưu digest gắn với run giúp biết chính xác tập dependency đã dùng. Chạy deps với ý định nâng cấp là thay đổi cần được ghi nhận, không coi là bước vô hình. [Cài package có kết quả dự đoán được](https://docs.getdbt.com/reference/commands/deps).

Lock package dbt không khóa mọi thư viện của môi trường. Cần thêm cơ chế khóa runtime phù hợp: environment lock, image digest hoặc bản ghi cài đặt có thể tái dựng. Ghi adapter version từ môi trường thực tế; không giả định mọi artifact đều có trường đó.

Trong môi trường Core do đội tự quản, require-dbt-version có thể giới hạn khoảng phiên bản project chấp nhận. Nó là kiểm tra tương thích, không tự cài hoặc khóa một runtime duy nhất. Các môi trường dùng release track có cơ chế riêng cần kiểm tra. [Cấu hình require-dbt-version](https://docs.getdbt.com/reference/project-configs/require-dbt-version).

## 4. Tình huống: ba lệnh làm mất bằng chứng của build

### 4.1. Dữ kiện đầy đủ

Một pipeline bán hàng cần tạo mart_daily_orders cho kỳ nghiệp vụ **02/12/2026**. Đây là fixture độc lập; mọi mốc thực thi sau dùng UTC.

```text
Job: orders_daily
Environment: prod
Logical run: ORD-2026-12-02
Input snapshot: orders-snapshot-482
Project: commerce_ops
Runtime: dbt Core 1.10.0 trong môi trường đã khóa
Code ban đầu: C1
Code sau sửa: C2
Package lock: P27, không đổi giữa hai attempt
```

C1 và C2 là nhãn của hai commit khác nhau trong bài; hệ thống thật phải lưu commit đầy đủ. P27 là nhãn của một lock snapshot bất biến, không phải số phiên bản package.

Attempt A1 chạy ba invocation:

| Bước | Invocation rút gọn | Bắt đầu–kết thúc UTC ngày 03/12/2026 | Kết quả process |
|---|---|---|---|
| source freshness | F1 | 00:05:00–00:05:08 | Thành công |
| build | B1 | 00:05:10–00:08:40 | Không thành công |
| docs generate | D1 | 00:08:45–00:09:05 | Thành công |

Các invocation ID đầy đủ dùng chung tiền tố giả lập và phần đuôi riêng:

```text
F1 = 58ad8c61-0e01-4ab6-8cc5-000000001101
B1 = 58ad8c61-0e01-4ab6-8cc5-000000001102
D1 = 58ad8c61-0e01-4ab6-8cc5-000000001103
B2 = 58ad8c61-0e01-4ab6-8cc5-000000001201
```

Không được thay ID do dbt sinh bằng mã F1/B1 của orchestrator. Các mã ngắn ở đây chỉ giúp đọc bài.

### 4.2. Kết quả build B1

Trong fixture, build B1 có bốn kết quả:

| unique_id rút gọn | Loại | Kết quả |
|---|---|---|
| model.commerce_ops.stg_orders | Model | success |
| model.commerce_ops.fct_orders | Model | success |
| model.commerce_ops.mart_daily_orders | Model | success |
| test.commerce_ops.unique_order_key | Test | fail, 17 vi phạm |

ID test trong bảng là ID fixture rút gọn để học; ID thực tế cần lấy nguyên văn từ artifact.

Ba model thực thi thành công không làm build được chấp nhận: test bắt buộc đã fail. D1 thành công cũng không xóa kết quả B1. Chưa có publication cho attempt A1.

### 4.3. Những tệp đã sinh trong hợp đồng fixture

Bảng này liệt kê **chỉ bộ tệp được chọn lưu trong bài**, không phải toàn bộ output của mọi lệnh dbt:

| Invocation | Bộ tệp được fixture yêu cầu lưu |
|---|---|
| F1 | manifest.json, sources.json |
| B1 | manifest.json, run_results.json |
| D1 | manifest.json, run_results.json, catalog.json, index.html |
| B2 ở attempt A2 | manifest.json, run_results.json |

Mỗi dòng dùng thư mục làm việc riêng hoặc được thu nhận ngay sau invocation trước khi lệnh tiếp theo có thể ghi đè.

Sau khi sửa code thành C2, attempt A2 chỉ chạy build B2 lúc 00:20:00–00:23:00. Nó dùng cùng input snapshot và P27; cả bốn kết quả đều được chấp nhận theo chính sách fixture. Publication PUB-482 được tạo sau validation riêng lúc 00:23:10.

B2 là invocation mới, không sửa lại artifact B1 để “cập nhật thành công”.

### 4.4. Sai lầm khi chỉ giữ target cuối cùng

Nếu A1 dùng chung target và chỉ upload sau D1:

- manifest/run_results cuối có thể là của D1.
- sources.json còn trong thư mục có thể là của F1.
- Sự cùng tồn tại của các tệp không chứng minh chúng thuộc một invocation.
- Bằng chứng run results của B1 có thể đã bị thay thế.
- Một người đọc nhầm D1 success thành build success có thể kết luận sai về chất lượng dữ liệu.

dbt có thể ghi artifact vào target path cấu hình và có lựa chọn tắt ghi JSON. Do đó, cần lưu cấu hình ghi artifact cùng command; tệp cũ còn trong target không chứng minh lệnh mới đã tạo tệp đó. [Write JSON và target path](https://docs.getdbt.com/reference/global-configs/json-artifacts).

Đừng khắc phục bằng cách đổi invocation_id của những tệp cũ cho giống nhau. Phải giữ provenance thực và báo bộ bằng chứng thiếu hoặc không đồng nhất.


## 5. Định danh và provenance của một bộ artifact

### 5.1. Cấp job, run, attempt và invocation

Một cấu trúc định danh hữu ích:

```text
orders_daily
  └── logical run ORD-2026-12-02
        ├── attempt A1
        │     ├── invocation F1
        │     ├── invocation B1
        │     └── invocation D1
        └── attempt A2
              └── invocation B2
```

Job là định nghĩa công việc. Run logic biểu diễn một ý định xử lý phạm vi nghiệp vụ. Attempt là một lần thử của orchestrator. Invocation là một lần gọi dbt.

Một attempt có thể có nhiều invocation; một invocation có thể có nhiều node results. Không dùng một UUID duy nhất thay cho mọi cấp.

Khi chưa biết invocation_id vì dbt lỗi trước lúc lấy được metadata, runner vẫn cần run/attempt/step ID để lưu log và trạng thái. Không tạo một invocation_id giả rồi trình bày như ID do dbt xác nhận.

### 5.2. Provenance envelope là hợp đồng của tổ chức

Envelope dưới đây là cấu trúc **do hệ thống vận hành thiết kế**, không phải schema artifact gốc của dbt:

```json
{
  "envelope_version": 1,
  "environment": "prod",
  "job_name": "orders_daily",
  "logical_run_id": "ORD-2026-12-02",
  "attempt_id": "A1",
  "step_id": "build",
  "dbt_invocation_id": "58ad8c61-0e01-4ab6-8cc5-000000001102",
  "code_revision_ref": "C1",
  "working_tree_verified_clean": true,
  "runtime_lock_ref": "runtime-locked-27",
  "dbt_engine": "dbt-core",
  "dbt_version": "1.10.0",
  "package_lock_ref": "P27",
  "input_snapshot_ref": "orders-snapshot-482",
  "business_date": "2026-12-02",
  "command_kind": "build",
  "selection": "orders_pipeline",
  "started_at": "2026-12-03T00:05:10Z",
  "ended_at": "2026-12-03T00:08:40Z",
  "process_outcome": "non_success",
  "artifact_collection_state": "validated"
}
```

Các ref C1, P27 và runtime-locked-27 trong fixture phải trỏ tới bản ghi bất biến. Triển khai thật nên lưu commit/digest đầy đủ hoặc một tham chiếu giải được tới chúng.

runtime lock cần truy ra engine, adapter và dependency thực tế. Không ghi adapter_version tùy đoán chỉ để envelope đủ trường.

Những dữ kiện như exit_code, target, flags, vars an toàn, collector version và runner image digest có thể được bổ sung theo hợp đồng. Nếu thiếu giá trị, ghi unknown/missing có lý do; không dùng chuỗi rỗng với nhiều nghĩa.

### 5.3. Danh mục tệp và checksum

Mỗi bundle cần một danh mục cho biết:

| Trường | Mục đích |
|---|---|
| artifact_type và tên tệp | Phân loại, không chỉ dựa vào hậu tố JSON |
| object URI/key bất biến | Nơi lưu đúng bản đã thu nhận |
| size_bytes | Phát hiện tệp rỗng hoặc sai truyền tải |
| SHA-256 đầy đủ | So sánh nội dung sau sao chép/khôi phục |
| schema URL khi có | Chọn validator/parser |
| invocation_id quan sát được | Đối chiếu với envelope và các tệp cùng invocation |
| source/generated/collected time | Phân biệt thời gian tạo và thời gian thu nhận |
| validation state | Hợp lệ, thiếu, lỗi parse, schema chưa hỗ trợ |
| sensitivity/retention class | Kiểm soát truy cập và thời hạn lưu |

Không dùng generated_at làm khóa duy nhất: hai tệp khác loại có thể cùng timestamp, còn thời gian thu nhận có thể bị trễ.

Checksum phát hiện nội dung khác với bản tham chiếu. Nó **không tự chứng minh ai tạo tệp**, code đó đã được phê duyệt hay dữ liệu đúng. Muốn bảo vệ nguồn gốc, cần thêm quyền ghi, quy trình tin cậy và cơ chế xác thực phù hợp.

Tệp sau khi nén có checksum khác byte stream JSON gốc. Ghi rõ checksum áp dụng cho object nén hay nội dung sau giải nén; không so hai loại rồi báo hỏng.

### 5.4. Không ghép artifact chỉ vì thời gian gần nhau

Để ghép kết quả B1 với metadata project:

1. Xác định environment, run/attempt/step và invocation từ provenance.
2. Kiểm tra metadata artifact khi schema có các trường tương ứng.
3. Kiểm tra revision/runtime/input scope theo nguồn thu nhận.
4. Chọn manifest đã xác nhận thuộc cùng ngữ cảnh B1.
5. Nối node result bằng unique_id trong manifest đó.

invocation_id khớp là bằng chứng quan trọng, nhưng collector vẫn cần nguồn và kiểm chứng; một trường JSON có thể bị sửa. Cùng timestamp hoặc cùng tên model là bằng chứng yếu hơn nhiều.

Nếu tệp thiếu ID theo schema/nguồn đang hỗ trợ, phải ghi cách liên kết thay thế và mức tin cậy. Không tự coi thiếu bằng chứng là khớp.

## 6. Lưu bền vững mà không ghi đè lịch sử

### 6.1. Thư mục làm việc khác kho artifact

target và logs là output trong quá trình thực thi. Kho artifact dài hạn là nơi lưu snapshot đã thu nhận, có inventory và quyền truy cập.

Một bố cục minh họa:

```text
artifact-store/
  commerce_ops/
    prod/
      ORD-2026-12-02/
        A1/
          F1/<invocation-id>/
          B1/<invocation-id>/
          D1/<invocation-id>/
        A2/
          B2/<invocation-id>/
```

Các tên ngắn F1/B1 trong đường dẫn giúp người đọc; invocation ID đầy đủ và identity trong index vẫn là thông tin cần giữ.

Tránh object key chỉ như prod/manifest.json hoặc latest/run_results.json làm nơi lưu duy nhất. Chúng không biểu diễn lịch sử khi có nhiều lần chạy và có thể bị hai writer cập nhật cùng lúc.

### 6.2. Dùng output path riêng theo step

Ví dụ lệnh minh họa trong container CI Linux:

```bash
dbt build   --target prod   --selector orders_pipeline   --vars '{"business_date": "2026-12-02", "input_snapshot": "orders-snapshot-482"}'   --target-path /workspace/run-output/ORD-2026-12-02/A1/build/target   --log-path /workspace/run-output/ORD-2026-12-02/A1/build/logs
```

orders_pipeline là selector giả lập được project định nghĩa. --vars chỉ tác động tới input nếu code/macro thực sự dùng các biến đó; truyền tên snapshot không tự làm bảng nguồn trở nên bất biến.

Đường dẫn trên là ví dụ, chưa phải script triển khai đầy đủ. Runner cần checkout đúng code, chuẩn bị runtime, cấp credential và kiểm soát việc chạy lại.

Lệnh freshness và docs ở cùng attempt dùng output path khác. Nếu môi trường buộc dùng chung path, thu nhận và xác minh từng invocation trước khi cho phép lệnh sau ghi vào đó.

Nếu tắt ghi JSON, ghi rõ chính sách và bộ bằng chứng thay thế. Không lấy artifact còn sót từ invocation trước làm output của invocation mới.

### 6.3. Quy trình thu nhận theo trạng thái

Một quy trình có thể dùng các trạng thái do tổ chức quy định:

```text
registered → collecting → validated → committed
                   └──→ incomplete / invalid / upload_failed
```

Ý nghĩa:

- registered: có bản ghi ý định thực thi/thu nhận.
- collecting: đang đọc và chuyển các tệp đã ổn định.
- validated: kiểm tra kỹ thuật theo hợp đồng đã đạt.
- committed: bundle đã được công bố cho consumer của kho artifact.
- incomplete: thiếu bằng chứng mong đợi.
- invalid: nội dung hoặc liên kết không qua kiểm chứng.
- upload_failed: thu nhận thất bại ở tầng lưu trữ.

Các trạng thái này khác với dbt node status và process outcome. Bundle B1 có thể committed và đầy đủ dù build không thành công. Ngược lại, build thành công có thể chưa có bundle đầy đủ do upload lỗi.

### 6.4. Không dùng “thư mục đã tồn tại” làm tín hiệu hoàn tất

Một giao thức thu nhận an toàn hơn:

1. Đợi invocation kết thúc hoặc xác định runner đã bị dừng.
2. Đóng/freeze output cần thu nhận theo cơ chế runner.
3. Tính inventory và checksum từ tập tệp ổn định.
4. Upload vào prefix mới, không ghi đè bundle đã committed.
5. Đọc/kiểm tra metadata lưu trữ và nội dung theo mức xác minh đã chọn.
6. Ghi một completion record trỏ tới inventory đã xác minh.
7. Chỉ sau đó cập nhật index để consumer nhìn thấy bundle hoàn tất.

Không giả định đổi tên cả thư mục là một thao tác nguyên tử trên mọi object store. Giao thức cần dựa trên bảo đảm thực tế của hệ thống lưu trữ và điều kiện cập nhật index.

completion record chỉ nói quá trình thu nhận đã đạt điều kiện; nó không tự nói build hay dữ liệu thành công.

### 6.5. Lưu cả đường lỗi

Collector nên chạy theo cơ chế cleanup/finally của runner cho cả lệnh thành công và thất bại. Phải lưu riêng process exit/outcome và collector outcome.

Nếu process bị kill hoặc máy mất kết nối, cleanup có thể không chạy. Một bộ giám sát khác cần phát hiện step bắt đầu nhưng chưa có kết thúc/bundle sau khoảng thời gian được định nghĩa.

Không yêu cầu mọi lệnh lỗi phải có run_results hợp lệ. Có thể lỗi trước khi artifact được sinh. Trong trường hợp đó, giữ log/runner event còn có và đánh dấu thiếu bằng chứng; không tạo results rỗng để coi như không có lỗi.

Nếu upload thất bại sau dbt success, chính sách orchestrator có thể coi job chưa hoàn thành về mặt vận hành. Tuy nhiên, đừng thay exit code dbt bằng exit code uploader rồi làm mất nguyên nhân; lưu cả hai.

## 7. Kiểm chứng và tiếp nhận lịch sử thực thi

### 7.1. Kiểm tra theo nhiều lớp

| Lớp kiểm tra | Ví dụ điều kiện | Điều chưa được chứng minh |
|---|---|---|
| Tệp/object | Tồn tại, kích thước, checksum đúng | JSON hợp lệ hoặc dữ liệu đúng |
| Cú pháp | JSON parse được | Đúng schema/đúng invocation |
| Schema | Cấu trúc hợp lệ với schema được hỗ trợ | Ngữ nghĩa kết hợp đúng |
| Nhất quán | Type, invocation, revision/provenance khớp | Query đã cho kết quả nghiệp vụ đúng |
| Đầy đủ | Đủ artifact theo hợp đồng command/version | Publication được chấp thuận |
| Chính sách công bố | Validation nghiệp vụ và điều kiện release | Khả năng tái tạo vĩnh viễn dữ liệu cũ |

Khi có lỗi ở lớp nào, giữ lý do và nguồn. Không gộp mọi lỗi thành “artifact invalid” khiến người trực không biết cần lấy lại tệp hay sửa parser.

### 7.2. Hợp đồng bộ tệp phải phụ thuộc command/version

Ví dụ trong fixture:

```text
Core 1.10 + source freshness:
  yêu cầu manifest + sources theo hợp đồng đã kiểm chứng của runner

Core 1.10 + build:
  yêu cầu manifest + run results khi invocation tới giai đoạn sinh chúng

Core 1.10 + docs generate:
  bộ đã chọn gồm manifest + run results + catalog + index

Process dừng sớm:
  lưu những gì có; đánh dấu incomplete nếu thiếu bằng chứng yêu cầu
```

Không đòi catalog ở mọi build chỉ vì docs invocation có nó. Không coi một artifact tùy chọn vắng mặt là lỗi nếu hợp đồng đúng không yêu cầu.

Với schema không được parser hỗ trợ, vẫn lưu raw có kiểm soát nếu tệp qua kiểm tra lưu trữ. Đánh dấu unsupported và chặn diễn giải sai; không biến thành danh sách node rỗng.

### 7.3. Parser có phiên bản và đường nâng cấp

Một pipeline tiếp nhận có thể gồm:

```text
Raw artifact bất biến
       ↓
Registry artifact type + schema URL
       ↓
Validator/parser được cho phép
       ↓
Bản ghi chuẩn hóa + parser_version + raw_digest
       ↓
Index, lịch sử node và các truy vấn
```

Dùng schema đã kiểm soát trong registry; không tùy ý tải và thực thi logic từ một URL bất kỳ trong tệp chưa tin cậy. JSON schema là hợp đồng cấu trúc, không phải giấy phép để tin toàn bộ nội dung.

Khi nâng parser, có thể xử lý lại raw cũ vào một phiên bản normalized mới. Giữ raw_digest và parser_version để biết báo cáo được tạo theo cách nào.

Nếu parser phát hiện một trường mới chưa ảnh hưởng nghĩa cốt lõi, chính sách có thể cho phép giữ unknown field. Nếu đổi nghĩa trường hoặc cấu trúc bắt buộc, phải có mapping/kiểm chứng rõ. Không dùng quy tắc “ignore mọi thứ parser không hiểu” để giữ dashboard luôn xanh.

### 7.4. Tiếp nhận lặp lại phải idempotent

Network retry có thể làm cùng bundle được gửi nhiều lần. Trong fixture, collector gửi bundle B1 hai lần do lần đầu bị timeout phản hồi. Không vì thế tạo hai invocation B1.

Phân biệt:

- Cùng identity và cùng digest: nhận lặp; trả kết quả đã có.
- Cùng identity nhưng digest khác: xung đột; giữ bằng chứng và điều tra.
- Invocation mới của attempt sau: lịch sử mới, không phải duplicate.

Một khóa artifact phù hợp có thể gồm project, environment, invocation_id và artifact_type; inventory có thể thêm object version/digest. Nếu một loại artifact có nhiều phần hợp lệ, hợp đồng phải định nghĩa thêm part/sequence.

Không dùng last-write-wins để lặng lẽ thay raw artifact B1 bằng nội dung khác cùng tên.

### 7.5. Dữ liệu đến muộn và bản ghi thiếu

Runner event có thể đến trước artifact; logs có thể được đẩy lên sau. Index cần lưu cả event_time và collected_at/ingested_at để giải thích độ trễ.

Consumer có thể thấy:

```text
B1: process non_success, artifact committed
B2: process success, artifact đang collecting
Publication: chưa xác nhận cho B2
```

Đây không phải mâu thuẫn. Từng trục trạng thái trả lời một câu hỏi riêng.

Khi artifact đến muộn, cập nhật collection state và derived history bằng upsert theo khóa. Không tạo một run mới chỉ vì ingestion date khác execution date.


## 8. Thiết kế lịch sử để tra cứu đúng lần thực thi

### 8.1. Raw, index và dữ liệu chuẩn hóa có vai trò khác nhau

| Lớp | Chứa gì? | Nguyên tắc |
|---|---|---|
| Raw store | Byte stream gốc, logs, inventory/provenance | Bất biến sau commit; truy cập có kiểm soát |
| Artifact index | Vị trí, digest, schema, trạng thái kiểm chứng | Tìm được đúng object và nguồn |
| Invocation history | Command, run/attempt, runtime/revision, outcome | Một bản ghi cho một invocation |
| Node history | Kết quả node theo invocation | Không ghi đè lịch sử bằng lần mới |
| Release registry | Bộ bằng chứng đã được chấp thuận để sử dụng | Trỏ tới định danh bất biến, có quyết định rõ |

Raw store giúp điều tra khi parser có lỗi. Bảng normalized giúp truy vấn hiệu quả. Release registry cho biết bằng chứng nào được chọn làm baseline hoặc gắn với publication; nó không đồng nghĩa mọi artifact đã upload đều là release.

Không nhất thiết để tất cả trong một database. Quan trọng là có khóa liên kết, quyền sở hữu và khả năng kiểm tra tính nhất quán.

### 8.2. Khóa của lịch sử node phải có invocation

Một khóa phổ biến cho node history:

```text
project + environment + invocation_id + unique_id
```

Nếu cơ chế thực thi đang dùng cho phép nhiều execution/batch của cùng node cần được theo dõi riêng, mở rộng mô hình bằng định danh thích hợp. Không gộp các lần thực hiện chỉ để giữ một dòng.

unique_id giúp nối artifact trong ngữ cảnh project. Nó không tự là định danh vĩnh viễn cho một khái niệm nghiệp vụ sau mọi lần rename, chuyển package hoặc thay model version.

Nếu cần xem lịch sử “đơn hàng” qua nhiều tên model, duy trì mapping semantic có hiệu lực theo thời gian và lý do thay đổi. Không ghép chỉ vì tên gần giống rồi gọi đó là lineage đã xác nhận.

### 8.3. Nối node result với manifest đã gắn invocation

SQL dưới đây dùng PostgreSQL và các bảng **do tổ chức thiết kế**, không phải bảng hệ thống có sẵn trong dbt.

Giả định:

- node_result đã dedup theo khóa lịch sử node.
- invocation_manifest có đúng một mapping đã kiểm chứng cho mỗi invocation.
- node_definition có khóa manifest_digest + unique_id.
- manifest_digest là digest của snapshot raw được mapping tham chiếu.

```sql
SELECT
    r.invocation_id,
    r.unique_id,
    r.status,
    d.resource_type,
    d.original_file_path,
    CASE
        WHEN d.unique_id IS NULL THEN 'missing_definition'
        ELSE 'matched'
    END AS definition_link_state
FROM artifact_history.node_result AS r
JOIN artifact_history.invocation_manifest AS im
  ON im.project_name = r.project_name
 AND im.environment = r.environment
 AND im.invocation_id = r.invocation_id
LEFT JOIN artifact_history.node_definition AS d
  ON d.manifest_digest = im.manifest_digest
 AND d.unique_id = r.unique_id
WHERE r.project_name = 'commerce_ops'
  AND r.environment = 'prod'
  AND r.invocation_id =
      '58ad8c61-0e01-4ab6-8cc5-000000001102';
```

Dùng LEFT JOIN ở định nghĩa để phát hiện kết quả không tìm thấy node. Không inner join rồi âm thầm làm biến mất các kết quả thiếu mapping.

SQL này giả định mapping invocation_manifest đã tồn tại. Cần kiểm tra riêng invocation chưa có mapping; không dùng kết quả truy vấn rỗng làm bằng chứng rằng invocation không chạy node nào.

Không nối node_result với mọi manifest từng có cùng unique_id: một kết quả có thể bị nhân thành nhiều dòng và nhận metadata sai revision.

### 8.4. Lưu các lần thất bại và ghi chú hiệu chỉnh

B1 và B2 đều phải tồn tại trong lịch sử:

| Invocation | Code | Process | Test bắt buộc | Publication |
|---|---|---|---|---|
| B1 | C1 | non_success | Fail, 17 vi phạm | Không |
| B2 | C2 | success | Được chấp nhận | PUB-482 sau validation |

Không thay trạng thái B1 thành success vì B2 đã thành công. Nếu phát hiện parser cũ diễn giải sai một trường, giữ raw và ghi phiên bản normalized/annotation đã hiệu chỉnh.

Một cơ chế hiệu chỉnh cần có người/hệ thống thực hiện, thời điểm, lý do và phiên bản parser/chính sách. Việc sửa metadata vận hành không được làm mất dấu bản gốc đã dùng cho quyết định trước đây.

### 8.5. Đếm đúng đối tượng

Trong fixture:

- Có 1 run logic, 2 attempt và 4 invocation.
- Có 2 build invocation: B1, B2.
- Có 10 artifact được chọn lưu theo inventory: 2 + 2 + 4 + 2.
- Collector gửi lại bundle B1 không làm tăng các số trên.
- Chỉ có 1 publication được xác nhận: PUB-482.

Không dùng COUNT số tệp làm số lần chạy. Không dùng số invocation thành công của freshness/docs để tính tỷ lệ build thành công.

Nếu phân tích lịch sử test, phải xem test đã được chọn và có kết quả hay chưa. Manifest có một test không có nghĩa test đó đã chạy trong tất cả invocation.

## 9. Chọn baseline cho state và defer

### 9.1. Baseline phải là một tham chiếu có kiểm soát

Một record baseline minh họa:

```json
{
  "baseline_id": "commerce-prod-release-482",
  "environment": "prod",
  "build_invocation_alias": "B2",
  "manifest_ref": "immutable-object-for-B2-manifest",
  "publication_id": "PUB-482",
  "code_revision_ref": "C2",
  "package_lock_ref": "P27",
  "accepted_at": "2026-12-03T00:23:10Z",
  "policy_version": "release-policy-4"
}
```

Đây là record nội bộ. Hệ thống thật phải giải được manifest_ref tới object/digest chính xác, không chỉ tới một URL có nội dung thay đổi.

Không chọn “manifest có generated_at lớn nhất” làm baseline sản xuất. Một invocation mới hơn có thể thuộc docs, compile, một build lỗi hoặc một nhánh khác.

Một manifest sau build thành công cũng chưa tự bảo đảm mọi tài nguyên trong nó đã tồn tại hoặc vừa được cập nhật. Chấp thuận baseline cần xét phạm vi đã build, trạng thái relation và chính sách release.

### 9.2. State comparison và defer khác mục đích

State comparison dùng một manifest trước đó để xét thay đổi định nghĩa theo cơ chế dbt. Defer có thể dùng manifest để giải tham chiếu tới relation ở môi trường khác theo điều kiện của dbt. Hai mục đích có thể dùng cùng baseline hoặc các baseline riêng được cấu hình rõ.

Defer không phải khôi phục dữ liệu về thời điểm manifest được tạo. Nó có thể đọc các relation hiện đang tồn tại và có thể trộn dữ liệu từ môi trường hiện tại với môi trường tham chiếu. [Cơ chế và lưu ý của defer](https://docs.getdbt.com/reference/node-selection/defer).

Vì vậy, provenance của CI cần ghi state/defer baseline ID và digest, bên cạnh revision đang kiểm tra.

### 9.3. Không để state input bị output ghi đè

Manifest được ghi lại khi parsing, vì vậy dùng cùng target directory cho --state và output có thể làm mất baseline đang muốn so sánh. Tách thư mục baseline chỉ đọc khỏi target output. [Cảnh báo ghi đè manifest khi state comparison](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Ví dụ Core 1.10, baseline đã được lấy và kiểm chứng trước khi chạy:

```bash
dbt build   --target ci   --select "state:modified+"   --state /workspace/baselines/commerce-prod-release-482   --defer   --target-path /workspace/ci-output/pr-73/attempt-1/target   --log-path /workspace/ci-output/pr-73/attempt-1/logs
```

Thư mục --state chứa manifest của baseline đã chọn; nó không phải target output của lệnh hiện tại. Selector trong ví dụ chỉ minh họa cách dùng baseline, không phải bảo đảm bao phủ đủ mọi thay đổi của mọi project.

Trước khi chạy, kiểm tra tương thích schema/runtime, environment của baseline, quyền đọc relation được defer và chính sách kiểm tra trên dữ liệu trộn môi trường.

### 9.4. Con trỏ “latest” cần có lịch sử và điều kiện cập nhật

Có thể cung cấp alias như latest-accepted-prod cho tiện tra cứu, nhưng:

- Alias phải trỏ tới một baseline bất biến.
- Consumer nên resolve một lần đầu job rồi lưu baseline ID/digest đã dùng.
- Promotion phải kiểm tra điều kiện chấp thuận và cập nhật có kiểm soát.
- Giữ lịch sử ai/điều kiện nào đổi con trỏ từ release trước sang release sau.
- Job đang chạy không tự đổi baseline giữa chừng chỉ vì alias đã được cập nhật.

Đổi alias trở lại release trước chỉ đổi tham chiếu metadata. Nó không tự rollback bảng incremental, source, dashboard hay dữ liệu đã công bố.

### 9.5. Biết giới hạn của state selection

state:modified không có nghĩa “mọi ảnh hưởng dữ liệu đều được phát hiện”. Có các giới hạn theo loại tài nguyên, macro, vars và cấu hình. Kiểm tra behavior của đúng phiên bản, đặc biệt khi thay đổi dependency hoặc input runtime. [Các giới hạn state comparison](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Không dùng một kết quả “không có node modified” làm bằng chứng rằng snapshot đầu vào không đổi, dữ liệu vẫn đúng hoặc không cần kiểm tra nghiệp vụ.

## 10. Khả năng tái hiện có nhiều mức

### 10.1. Điều tra, tái biên dịch và tái tạo dữ liệu khác nhau

| Mức | Điều muốn làm | Điều kiện tiêu biểu |
|---|---|---|
| Điều tra | Biết lệnh/node/kết quả đã xảy ra | Artifact, logs, provenance, query mapping khi cần |
| Tái biên dịch | Tạo lại SQL với ngữ cảnh tương đương | Code, runtime, packages, vars/config và metadata phụ thuộc |
| Chạy lại logic | Thực thi cùng ý định xử lý | Các điều kiện trên cùng nguồn/đích và quyền phù hợp |
| Tái tạo kết quả dữ liệu | Thu lại kết quả tương đương đã công bố | Input bất biến, trạng thái đích, logic và điều kiện thực thi cần thiết |

Đừng hứa mức cuối chỉ vì còn manifest và run results.

### 10.2. Những thứ artifact không chứa thay cho hệ thống dữ liệu

Artifact không tự lưu:

- Toàn bộ dữ liệu nguồn tại cutoff cũ.
- Trạng thái bảng incremental trước lần chạy.
- Các thay đổi dữ liệu đến muộn sau snapshot.
- Giá trị của mọi external service, clock hoặc hàm không xác định.
- Credential có thể tái sử dụng trong tương lai.
- Toàn bộ cấu hình/hành vi của warehouse ở thời điểm đó.

Không lưu credential vào bundle để “tái hiện đầy đủ”. Thay vào đó, lưu danh tính/role hoặc tham chiếu cấu hình an toàn cần thiết, rồi cấp quyền mới theo quy trình khi phục hồi.

Nếu input snapshot chỉ là tên nhưng dữ liệu bên dưới có thể bị sửa, nó không bảo đảm tái tạo. Cần cơ chế snapshot/versioning thực của nền tảng và retention đáp ứng thời gian điều tra.

### 10.3. Replay có kiểm soát

Một quy trình replay nên:

1. Chọn run/invocation và bộ raw đã kiểm chứng.
2. Resolve đúng code/runtime/package lock.
3. Xác định input snapshot và trạng thái đích cần thiết.
4. Dùng môi trường cô lập, quyền/phạm vi phù hợp.
5. Ghi một invocation mới với replay_of trỏ về lần cũ.
6. So sánh kết quả theo tiêu chí nghiệp vụ, không chỉ exit code.
7. Giữ kết luận về phần đã tái hiện và phần còn khác biệt.

replay_of là metadata do tổ chức thiết kế. Không tái sử dụng invocation_id cũ hoặc ghi đè artifact cũ.

Trong fixture, replay B1 bằng C2 không phải tái hiện nguyên logic C1. Nó là thử logic đã sửa trên input tương ứng, cần được gọi và ghi nhận đúng.

## 11. Nâng phiên bản mà không làm đứt lịch sử

### 11.1. Thay đổi producer và consumer phải được quản lý cùng nhau

Nâng dbt/adapter có thể tác động tới:

- Cấu trúc hoặc nội dung artifact.
- Cách biên dịch/materialization.
- Cấu hình và command được hỗ trợ.
- Định dạng logs.
- Khả năng state/defer hoặc công cụ đọc artifact.

Trước khi thay producer, kiểm tra các consumer: parser nội bộ, lịch sử node, tài liệu, catalog/lineage, CI và nơi dùng baseline.

Cùng schema URL không đủ chứng minh mọi hành vi producer không đổi. Ngược lại, schema đổi không có nghĩa không thể tiếp nhận; cần kiểm tra mapping thay vì đoán.

### 11.2. Ma trận tương thích

Một bảng do đội vận hành duy trì có thể gồm:

| Producer | Artifact/schema | Parser | Đọc/chuẩn hóa | State/defer | Điều kiện |
|---|---|---|---|---|---|
| Runtime đang dùng | Manifest schema S1 | Parser P1 | Đã xác minh | Đã xác minh riêng | Phạm vi được ghi |
| Runtime ứng viên | Manifest schema S2 | Parser P2 | Đang kiểm tra | Chưa kết luận | Chưa promote |
| Runtime cũ cần điều tra | Run results schema R1 | Parser legacy được lưu | Chỉ đọc lịch sử | Không áp dụng | Giữ raw |

S1/S2/R1/P1/P2 là nhãn minh họa, không phải số phiên bản dbt thực. Phải điền kết quả kiểm chứng thực tế trước khi dùng bảng làm quyết định.

“Đọc được JSON” khác với “đọc đúng kết quả”. Cần xác minh trạng thái, node mapping, các giá trị null và các trường có đơn vị/ý nghĩa khác nhau.

### 11.3. Quy trình chuyển đổi

Một quy trình nâng cấp hợp lý:

1. Lưu bộ fixture raw đại diện: thành công, test fail, lỗi sớm, selector nhỏ và freshness/docs theo nhu cầu.
2. Chạy producer ứng viên trong môi trường kiểm soát với phạm vi input rõ.
3. Xác minh inventory, schema, provenance và consumer.
4. Đối chiếu khác biệt SQL/kết quả nghiệp vụ cùng điều kiện phù hợp.
5. Thử state/defer với baseline đã chọn thay vì giả định tương thích.
6. Quy định thời gian chuyển tiếp và phương án quay lại runtime/consumer trước.
7. Promote bằng một release mới và tiếp tục giữ raw cũ.

Không đổi nhãn schema của raw cũ thành schema mới để trông đồng nhất. Nếu cần mô hình chuẩn chung, tạo derived representation có lineage tới raw và parser version.

Các bước này là hướng dẫn vận hành khi triển khai thực tế, không phải tuyên bố ví dụ trong bài đã được chạy trên hệ thống thật.


## 12. Retention, truy cập và phục hồi

### 12.1. Retention theo mục đích sử dụng

Không có một số ngày phù hợp cho mọi artifact. Cần xét:

- Thời gian cần điều tra lỗi hoặc hồi quy.
- Vòng đời baseline đang được state/defer sử dụng.
- Thời gian hỗ trợ các release/runtime cũ.
- Kích thước logs/SQL và chi phí lưu trữ.
- Mức nhạy cảm và chính sách dữ liệu của tổ chức.
- Khả năng truy xuất khi storage chuyển sang lớp lưu trữ chậm.

Một chính sách có thể tách hot index, raw artifact, logs chi tiết và baseline đang còn hiệu lực. Mọi mốc thời gian trong chính sách phải có owner và lý do, không lấy một con số minh họa làm mặc định bắt buộc.

Nếu xóa raw nhưng còn normalized, việc điều tra lại/parser replay bị hạn chế. Nếu xóa inventory/provenance nhưng giữ JSON, tệp vẫn tồn tại nhưng có thể khó chứng minh thuộc lần chạy nào.

### 12.2. Baseline cần được ghim khỏi xóa tự động

Trước khi dọn artifact, kiểm tra các tham chiếu còn dùng:

```text
Release registry → manifest object
CI run đang chạy → resolved baseline
Incident đang điều tra → raw bundle
Historical report → parser version + raw digest
```

Một baseline đang active không nên bị xóa chỉ vì tuổi vượt retention chung. Cơ chế pin cần có chủ sở hữu và quy trình bỏ pin để tránh lưu vĩnh viễn không kiểm soát.

Khi archive thay vì xóa, kiểm tra consumer có thể lấy lại artifact trong thời gian đáp ứng của job. “Còn trong storage” chưa đủ nếu truy xuất mất nhiều giờ nhưng CI cần đọc ngay.

### 12.3. Quyền đọc/ghi và dữ liệu nhạy cảm

Artifact có thể chứa SQL, cấu hình, metadata tên database/schema, mô tả nghiệp vụ, messages và các giá trị runtime. Không đưa secret vào custom metadata hoặc vars chỉ vì muốn ghi provenance.

Thiết kế quyền theo vai trò:

- Runner/collector ghi bundle của phạm vi được giao.
- Consumer đọc các bundle cần cho công việc.
- Quản trị retention/promotion có quyền được kiểm soát riêng.
- Trang tài liệu công khai chỉ dùng nội dung đã được xem xét phù hợp.

Không cần phát credential sản xuất cho công cụ chỉ đọc lịch sử artifact.

Nếu tạo bản che thông tin để chia sẻ, lưu nó là **derived artifact** với digest riêng và quan hệ tới nguồn có kiểm soát. Đừng sửa raw đã commit rồi tiếp tục dùng checksum cũ.

Nếu một secret đã bị ghi vào artifact, cần xử lý theo quy trình sự cố thực tế, gồm thu hồi/thay secret và quản lý các bản sao. Che giao diện không làm secret biến mất khỏi object raw.

### 12.4. Kiểm tra khả năng phục hồi

Định kỳ thử lấy một bundle đã lưu/archive, kiểm tra digest, resolve provenance và chạy parser phù hợp trên bản sao đọc. Mục tiêu là biết quy trình phục hồi hoạt động trước khi có sự cố.

Một lần phục hồi thành công cần trả lời được:

1. Đã lấy đúng invocation và đúng các tệp chưa?
2. Checksum so với inventory còn khớp không?
3. Có giải được code/runtime/package/input references không?
4. Parser cũ hoặc parser tương thích còn dùng được không?
5. Kết luận có nêu rõ giới hạn về dữ liệu và quyền hiện tại không?

Không cần chạy lại query sản xuất để kiểm tra riêng khả năng khôi phục artifact.

### 12.5. Theo dõi kho artifact như một phần của pipeline

Các tín hiệu hữu ích:

| Tín hiệu | Ý nghĩa cần điều tra |
|---|---|
| Step kết thúc nhưng quá hạn chưa có bundle | Collector/upload có thể lỗi |
| Tăng schema unsupported | Producer đổi trước consumer |
| Cùng identity có digest khác | Ghi đè/xung đột nguồn |
| Digest hoặc inventory không khớp | Truyền tải/nội dung có vấn đề |
| Baseline tham chiếu object không truy xuất được | CI/defer có nguy cơ không chạy |
| Node results không tìm thấy manifest mapping | Lịch sử thiếu ngữ cảnh |
| Raw có nhưng normalized lag lớn | Dashboard/lịch sử đọc chậm do ingestion |
| Retention xóa object vẫn còn tham chiếu | Chính sách dọn dữ liệu làm đứt bằng chứng |

Cảnh báo cần chỉ ra identity, loại lỗi, thời điểm, owner và cách lấy lại/đối soát bằng chứng. Không tự đánh dấu build thất bại chỉ từ một cảnh báo lag; giữ các trục outcome và collection riêng.

## 13. Bài tập thực hành

Các bài tập dùng duy nhất fixture orders_daily trong bài. Không cần chạy dbt hoặc truy cập một warehouse thật.

### Bài 1 — Chọn bằng chứng phù hợp

Bạn cần biết:

1. Quan hệ phụ thuộc của các model theo code C1.
2. Test nào làm build B1 không được chấp nhận.
3. Kết quả freshness của nguồn ở bước F1.
4. Metadata cột được quan sát khi D1 tạo catalog.
5. Input snapshot và runtime của B1.

Chọn nguồn bằng chứng chính cho từng câu hỏi và nêu một giới hạn của nguồn đó.

### Bài 2 — Chỉ còn target sau D1

A1 dùng chung target và chỉ upload sau D1. manifest.json và run_results.json có invocation_id của D1; sources.json có invocation_id của F1. Một báo cáo dùng status success của D1 để đánh dấu A1 build success.

Chỉ ra hai vấn đề về provenance/kết luận. Có thể sửa bằng cách đổi invocation_id của sources.json thành D1 không? Nêu cách xử lý lịch sử bị thiếu và cách ngăn lỗi tái diễn.

### Bài 3 — Đếm lịch sử và nhận lặp

Theo đúng inventory được chọn ở mục 4.3, tính số:

- Run logic.
- Attempt.
- Invocation.
- Build invocation.
- Artifact được chọn lưu, không tính logs/envelope/index vận hành bổ sung.
- Publication được xác nhận.

Collector gửi lại nguyên bundle B1 hai lần nữa với cùng digest. Các số trên có tăng không? Nếu lần gửi sau có cùng identity nhưng digest khác thì xử lý thế nào?

### Bài 4 — Bộ tệp không đồng nhất

Envelope khai B1/C1/prod. run_results có invocation_id B1. manifest lại có invocation_id B2 và provenance nguồn cho biết nó thuộc code C2 ở attempt A2.

Bạn có nên nối hai tệp vì cùng chứa model.commerce_ops.fct_orders không? Nêu các kiểm tra cần làm và trạng thái tạm thời hợp lý.

### Bài 5 — Baseline bị ghi đè

Một CI command dùng cùng /workspace/target cho --state và --target-path, đồng thời baseline được chọn bằng “manifest có thời gian tạo mới nhất”.

Đề xuất cách chọn baseline, tách input/output và ghi provenance của CI. Giải thích vì sao đổi alias baseline về release cũ không rollback dữ liệu.

### Bài 6 — Nâng runtime trước parser

Runtime mới tạo một schema chưa có trong registry parser. JSON parse được và checksum khớp inventory. Một kỹ sư đề nghị đổi schema URL về schema cũ, bỏ trường chưa hiểu và đưa results rỗng vào bảng lịch sử để job tiếp tục.

Đánh giá đề nghị này. Nêu cách lưu raw, trạng thái tiếp nhận và việc cần làm trước khi cho consumer tin kết quả.

### Bài 7 — Tái hiện có giới hạn

Bạn còn manifest, run results và commit C1 của B1. Runtime lock không còn, packages từng được resolve lại, input snapshot đã hết retention và bảng incremental đích đã thay đổi.

Có thể hứa tái tạo chính xác kết quả B1 không? Nêu việc vẫn làm được, phần thiếu và cách ghi nhận một lần replay mới.

### Bài 8 — Retention và phục hồi

Một chính sách giả lập giữ raw thông thường 30 ngày. Baseline production đang active được tạo 45 ngày trước và một CI job đã resolve tới baseline đó. Bộ dọn dữ liệu muốn xóa mọi object cũ hơn 30 ngày.

Đề xuất điều kiện dọn phù hợp, cách quản lý pin/reference và một phép kiểm tra phục hồi artifact không cần chạy query sản xuất. Nêu điều cần kiểm tra nếu chuyển baseline sang archive có thời gian truy xuất dài.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

1. Dùng manifest đã xác nhận thuộc ngữ cảnh C1; nó mô tả định nghĩa/DAG, không chứng minh model đã build thành công.
2. Dùng run_results B1, đối chiếu manifest B1 để nhận diện test. Fixture có test fail với 17 vi phạm; không dùng kết quả D1 thay thế.
3. Dùng sources.json của F1 và cấu hình freshness tương ứng. Đây là kiểm tra tại thời điểm F1, không chứng nhận nguồn luôn mới.
4. Dùng catalog D1 cùng metadata/provenance của lần thu thập. Nó là metadata quan sát được, không phải bản sao dữ liệu bảng.
5. Dùng provenance B1 và tham chiếu runtime/input đã kiểm chứng; artifact dbt riêng lẻ không tự chứa đủ toàn bộ môi trường.

Các nguồn cần được nối theo identity và provenance, không chỉ vì nằm chung folder.

### Bài 2

Vấn đề thứ nhất là bundle đang trộn nhiều invocation. Vấn đề thứ hai là dùng thành công của tạo tài liệu để suy build thành công. B1 trong fixture không được chấp nhận vì test fail.

Không đổi invocation_id của nguồn cũ để làm chúng khớp. Giữ các tệp còn có và gắn về đúng invocation. Tìm lại B1 từ nguồn lưu trữ, runner/logs hoặc hệ thống có thẩm quyền nếu còn; nếu không lấy lại được, ghi missing/incomplete và giới hạn kết luận.

Ngăn tái diễn bằng output path riêng hoặc thu nhận từng invocation trước lệnh kế tiếp, inventory/provenance và kiểm tra command/version. Lịch sử process, collection và publication cần riêng biệt.

### Bài 3

```text
Run logic:                    1
Attempt:                      2
Invocation:                   4  (F1, B1, D1, B2)
Build invocation:             2  (B1, B2)
Artifact theo inventory:     10  (2 + 2 + 4 + 2)
Publication được xác nhận:    1  (PUB-482)
```

Nhận lặp cùng identity/digest không làm tăng số lịch sử. Có thể tăng bộ đếm delivery/retry của collector, nhưng đó là chỉ số khác.

Cùng identity nhưng khác digest là xung đột cần giữ bằng chứng và điều tra. Không chọn bản đến sau để ghi đè lặng lẽ; không tự gán invocation mới cho nội dung xung đột.

### Bài 4

Không nối chỉ vì unique_id giống nhau. Tên node có thể tồn tại qua nhiều revision, còn manifest đang không khớp invocation/provenance.

Kiểm tra object key/digest, metadata invocation, nguồn thu nhận, revision, environment và mapping từ runner. Lấy lại manifest B1 nếu có. Đánh dấu bundle/mapping inconsistent hoặc incomplete theo hợp đồng, và chặn kết luận normalized dựa trên phép nối sai.

Không “sửa” metadata raw để biến B2 thành B1. Nếu có cơ chế liên kết thay thế được xác minh, phải ghi bằng chứng và mức tin cậy rõ ràng.

### Bài 5

Chọn baseline từ release registry đã được chấp thuận và tương thích với công việc CI. Resolve tới manifest/digest bất biến một lần đầu job; lưu baseline ID/digest cùng revision/runtime/input scope của CI.

Dùng một thư mục baseline chỉ đọc và một output path riêng cho invocation hiện tại. Không chọn chỉ theo timestamp mới nhất; manifest mới nhất có thể đến từ invocation lỗi hoặc từ lệnh không build dữ liệu.

Đổi alias chỉ đổi tham chiếu metadata. Các bảng nguồn/đích, trạng thái incremental và dữ liệu đã công bố cần quy trình phục hồi/rollback riêng nếu muốn thay đổi.

### Bài 6

Không chấp nhận đề nghị đổi schema URL hoặc tạo results rỗng. Nó làm sai provenance và có thể biến “không đọc được kết quả” thành “không có kết quả”.

Giữ raw bất biến có kiểm soát cùng inventory/digest; đánh dấu schema unsupported ở lớp diễn giải. Không công bố lịch sử node như đã được đọc thành công.

Bổ sung validator/parser cho schema mới, kiểm chứng mapping và các tình huống đại diện, ghi parser_version rồi xử lý lại raw. Quyết định promote consumer/producer phải theo kết quả tương thích thực tế.

### Bài 7

Không thể hứa tái tạo chính xác chỉ từ bộ còn lại. Còn có thể điều tra định nghĩa project và kết quả đã ghi theo mức artifact hỗ trợ, nhưng thiếu runtime/package/input và trạng thái đích khiến việc chạy lại không tương đương.

Tìm các tham chiếu hoặc bản lưu còn có; ghi rõ thứ gì đã mất và thứ gì chỉ được xấp xỉ. Nếu chạy lại, dùng môi trường kiểm soát, invocation ID mới và replay_of trỏ B1, kèm toàn bộ điều kiện mới.

Không gọi kết quả khác input/runtime là “đã tái tạo chính xác B1”. Không ghi đè B1 bằng kết quả replay.

### Bài 8

Giới hạn 30 ngày là quy tắc thông thường của fixture, cần ngoại lệ theo reference/pin. Baseline active 45 ngày và baseline đã resolve cho CI chưa được xóa chỉ dựa trên tuổi.

Dùng release registry/reference index để tìm object còn sử dụng; pin có owner, lý do và điều kiện hết hiệu lực. Sau khi thay baseline, kiểm tra các job đang chạy và yêu cầu điều tra trước khi bỏ pin/dọn.

Phép kiểm tra phục hồi có thể lấy bundle vào bản sao đọc, xác minh checksum/inventory, resolve provenance và parse bằng parser tương thích. Không cần thực thi lại model.

Nếu archive có độ trễ truy xuất dài, kiểm tra SLA của CI, cơ chế prefetch/cache hoặc giữ bản phục vụ baseline đang active ở lớp truy xuất phù hợp. Artifact còn lưu nhưng không lấy được kịp vẫn có thể làm job hỏng.

## 15. Giới hạn của ví dụ

Các ID, thời điểm, kết quả và hợp đồng lưu trữ trong bài là fixture học tập. Lệnh và SQL minh họa chưa được thực thi trên warehouse hoặc runner thật.

Khi triển khai, kiểm tra đúng engine/adapter/version, artifact schema, command behavior và hệ thống lưu trữ đang dùng. Việc readback/checksum/schema thành công chỉ xác minh các lớp kỹ thuật tương ứng; chất lượng dữ liệu và publication vẫn cần bằng chứng, tiêu chí và quyết định riêng.
