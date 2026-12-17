# Đọc manifest, run results và các artifact phục vụ tự động hóa

Trong một pipeline dữ liệu, thông báo “dbt chạy xong” chưa đủ để quyết định mở dữ liệu cho báo cáo. Người vận hành cần biết mã nguồn nào được dùng, tài nguyên nào thuộc phạm vi chạy, tài nguyên nào đã được xử lý, test nào thất bại và kết quả đó có thực sự thuộc môi trường đang xét hay không. Artifact là dữ liệu có cấu trúc để trả lời các câu hỏi này.

Bài học thuộc phần **Chất lượng trong dbt** của module **DATA_ENGINEERING**. Trọng tâm là đọc artifact để hỗ trợ kiểm soát chất lượng, theo dõi phụ thuộc và điều phối tác vụ trong kho dữ liệu hoặc lakehouse. Với các hệ thống dùng Spark hay nhiều công cụ DataOps, artifact dbt vẫn chỉ mô tả phần công việc thuộc dbt; cần ghép thêm bằng chứng từ những thành phần còn lại của pipeline.

Sau bài học, người học có thể:

- Phân biệt mô tả dự án trong `manifest.json` với kết quả của một invocation trong `run_results.json`.
- Dùng `unique_id` để nối kết quả về đúng model hoặc test, đồng thời kiểm tra nguồn gốc của cả bộ artifact.
- Đọc trạng thái, thời gian và thông tin adapter mà không suy diễn vượt quá dữ liệu có sẵn.
- Thiết kế báo cáo chất lượng, lưu lịch sử và cổng kiểm tra tự động có trạng thái không đủ bằng chứng.
- Chọn đúng artifact bổ sung cho metadata vật lý, freshness và so sánh trạng thái dự án.

> Tất cả JSON, lệnh, mã giả và kết quả trong bài là ví dụ học tập, chưa được thực thi. Các đoạn JSON được ghi rõ là bản chiếu rút gọn, không phải artifact đầy đủ để đưa qua trình kiểm tra JSON Schema. Ví dụ chính dùng tên trường thuộc họ schema manifest v12 và run-results v6, cùng metadata phiên bản dbt giả định `1.10.0`; đây không phải yêu cầu cài đặt hay khuyến nghị phiên bản mới nhất. Khi áp dụng, phải kiểm tra schema và hành vi của đúng dbt engine, phiên bản và adapter đang dùng.

## 1. Artifact trả lời những câu hỏi khác nhau

Một artifact là ảnh chụp metadata hoặc kết quả tại một thời điểm. Nó có thể là đầu vào của báo cáo vận hành, trình tổng hợp lineage, bộ kiểm tra pull request hoặc hệ thống điều phối. Artifact không tự trở thành lịch sử nếu mỗi lần chạy đều ghi đè cùng một đường dẫn.

| Nguồn bằng chứng | Câu hỏi chính | Giới hạn cần nhớ |
|---|---|---|
| `manifest.json` | Dự án đã được phân tích có những tài nguyên và phụ thuộc nào? | Có model trong manifest không đồng nghĩa model đã chạy thành công |
| `run_results.json` | Invocation này ghi nhận kết quả gì cho từng tài nguyên? | Không mô tả đầy đủ mọi tài nguyên trong dự án |
| `catalog.json` | Có metadata vật lý nào được truy vấn từ warehouse? | Chỉ phản ánh lần thu thập đó, quyền truy cập đó và đối tượng thấy được |
| Artifact freshness | Dữ liệu được kiểm tra mới/cũ thế nào theo cấu hình freshness? | Không thay thế toàn bộ test chất lượng hoặc giám sát ingestion |
| Log có cấu trúc | Quá trình đi đến kết quả đã xảy ra thế nào? | Cần giữ định danh và thời gian để đối chiếu với artifact |
| Metadata của orchestrator | Task nào, môi trường nào, lần thử nào đã tạo bộ bằng chứng? | Không thay thế nội dung kết quả chi tiết của dbt |

Tên mặc định như `target/manifest.json` hữu ích khi phát triển, nhưng là vị trí làm việc có thể được ghi lại bởi lệnh sau. Tài liệu dbt mô tả artifact, metadata chung và việc mỗi loại artifact có schema riêng trong [About dbt artifacts](https://docs.getdbt.com/reference/artifacts/dbt-artifacts). Hãy lấy `metadata.dbt_schema_version` làm chỉ dẫn về cấu trúc thay vì suy ra schema từ tên tệp hoặc đoán theo một phiên bản dbt bất kỳ.

Ví dụ một chuỗi công việc có thể gồm build, tạo tài liệu và kiểm tra freshness. Đây là ba invocation có mục tiêu khác nhau. Nếu chỉ tải “tệp mới nhất trong target” sau cả chuỗi, người vận hành có thể lấy mô tả của lệnh sau ghép với kết quả của lệnh trước. Cần lưu và phân loại artifact theo từng bước ngay từ lúc sản xuất.

## 2. Một bộ dữ kiện xuyên suốt: B17

Giả sử dự án học tập có tên `quality_shop`. Dữ liệu đơn hàng đi qua staging, fact và mart; một model khách hàng nằm ngoài phạm vi chạy lần này.

```mermaid
flowchart LR
    S["source raw.orders"] --> A["stg_orders"]
    A --> N["test not_null order_id"]
    A --> B["fct_orders"]
    B --> U["test unique order_id"]
    B --> V["test accepted_values status"]
    B --> C["mart_daily_orders"]
    D["dim_customers: ngoài phạm vi B17"]
```

Sơ đồ thể hiện quan hệ dữ liệu và phụ thuộc test được khai báo. Các cạnh test không biểu diễn một bảng đầu vào bổ sung. Việc test nào chặn tài nguyên phía sau trong một lệnh build còn phụ thuộc cơ chế chọn tài nguyên và quy tắc của phiên bản dbt; bảng kết quả dưới đây mới là bằng chứng cho điều đã xảy ra trong B17.

**B17** là tên bộ artifact của ví dụ, do hệ thống điều phối đặt. Manifest và run results trong bộ này có cùng invocation:

```text
invocation_id = b1700000-0000-4000-8000-000000000017
project       = quality_shop
environment   = qa
command       = build
plan_id       = P17
```

Các giá trị `environment`, `plan_id` và tên bộ B17 là metadata do hệ thống điều phối quản lý, không phải các trường bắt buộc sẵn có ở mọi artifact dbt. Metadata bên ngoài còn lưu revision mã nguồn, profile/target đã chọn, phiên bản adapter, cấu hình chọn tài nguyên và attempt của task. Bài học không giả định rằng chỉ từ `invocation_id` có thể suy ra tất cả các thuộc tính này.

Kế hoạch P17 đã được xác lập cho ví dụ gồm sáu tài nguyên:

| Tài nguyên | Vai trò | Kết quả trong B17 | Giây | `failures` |
|---|---|---|---:|---:|
| `stg_orders` | Model staging | `success` | 1.2 | `null` |
| `not_null_stg_orders_order_id` | Data test | `pass` | 0.3 | 0 |
| `fct_orders` | Model fact | `success` | 2.8 | `null` |
| `unique_fct_orders_order_id` | Data test | `fail` | 0.4 | 2 |
| `accepted_values_fct_orders_status` | Data test | `warn` | 0.5 | 1 |
| `mart_daily_orders` | Model mart | `skipped` | 0.0 | `null` |

Trong ví dụ, tổng `execution_time` của các kết quả là **5.2 giây**, còn `elapsed_time` của invocation là **5.0 giây**. Hai test trên fact có thể chạy đồng thời; tổng thời gian từng tài nguyên không nhất thiết bằng thời gian thực của toàn invocation. Thời gian 0.0 của mart bị bỏ qua không có nghĩa là mart được cập nhật tức thì.

Manifest còn chứa `dim_customers`, nhưng P17 không yêu cầu tài nguyên đó. Việc nó không có kết quả trong B17 là điều bình thường. Ngược lại, nếu `mart_daily_orders` thuộc P17 nhưng thiếu hẳn kết quả, hệ thống phải ghi nhận thiếu bằng chứng, không tự gán `success`.

## 3. Bắt đầu bằng metadata và schema

Trước khi đi vào `nodes` hoặc `results`, cần trả lời: đang đọc đúng loại tệp, đúng định dạng, đúng môi trường và đúng lần chạy hay chưa?

Một bản chiếu metadata của manifest B17:

```json
{
  "metadata": {
    "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
    "dbt_version": "1.10.0",
    "generated_at": "2026-06-02T02:00:00Z",
    "invocation_id": "b1700000-0000-4000-8000-000000000017",
    "project_name": "quality_shop",
    "adapter_type": "postgres"
  }
}
```

Bản chiếu metadata tương ứng của run results:

```json
{
  "metadata": {
    "dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v6.json",
    "dbt_version": "1.10.0",
    "generated_at": "2026-06-02T02:00:05Z",
    "invocation_id": "b1700000-0000-4000-8000-000000000017"
  },
  "args": {
    "which": "build",
    "target": "qa"
  },
  "elapsed_time": 5.0
}
```

`generated_at` khác nhau là hợp lý vì hai tệp không nhất thiết được ghi đúng cùng một thời điểm. Khi đã kiểm tra kiểu thời gian và nguồn gốc, có thể dùng thời điểm để phát hiện artifact quá cũ; không dùng “hai timestamp gần nhau” làm bằng chứng duy nhất rằng hai tệp thuộc cùng invocation.

### 3.1 Ba lớp kiểm tra riêng biệt

1. **Đọc được:** tệp tồn tại, không rỗng và giải mã JSON thành công.
2. **Hiểu được:** loại artifact và schema nằm trong phạm vi parser đã hỗ trợ; các trường cần dùng có đúng kiểu và ý nghĩa.
3. **Dùng được cho quyết định:** artifact thuộc đúng bộ chạy, môi trường, revision, lệnh và kế hoạch cần kiểm tra.

Một JSON hợp lệ có thể là artifact cũ. Một artifact đúng schema có thể đến từ môi trường phát triển. Một bộ artifact đúng invocation có thể là kết quả của lệnh compile, không phải bằng chứng rằng test đã chạy. Các lớp kiểm tra này giải quyết những câu hỏi khác nhau.

### 3.2 Đừng gộp phiên bản dbt với phiên bản artifact

`dbt_version` định danh phần mềm sản xuất artifact. `dbt_schema_version` định danh họ cấu trúc của artifact đó. Manifest v12 không có nghĩa là run results cũng dùng v12. Parser có thể hỗ trợ một tập schema cụ thể, ví dụ manifest v12 và run-results v6, rồi báo “schema chưa hỗ trợ” nếu gặp giá trị khác.

Tập schema được hỗ trợ cần đi cùng hợp đồng trường dữ liệu. Một trường tùy chọn được thêm vào không nhất thiết làm hỏng parser chỉ đọc một số trường, nhưng parser không được tự bỏ qua mọi thay đổi về kiểu hoặc ý nghĩa. Hãy giữ bản schema tin cậy và bộ fixture đã phê duyệt cùng mã của công cụ tích hợp; không tải rồi thực thi nội dung tùy ý từ một URL trong tệp đầu vào.

Hai nguồn đối chiếu cấu trúc cho ví dụ là [manifest v12 JSON Schema](https://schemas.getdbt.com/dbt/manifest/v12.json) và [run-results v6 JSON Schema](https://schemas.getdbt.com/dbt/run-results/v6.json). Đoạn ví dụ trong bài cố ý chỉ hiển thị các trường cần giải thích; không dùng nó để kết luận rằng các trường bị lược bỏ là không bắt buộc trong artifact thật.
## 4. Đọc manifest như bản mô tả dự án đã được phân tích

Manifest là điểm bắt đầu khi cần biết kết quả đang thuộc tài nguyên nào, nằm ở tệp nào và phụ thuộc vào đâu. Tài liệu [Manifest JSON file](https://docs.getdbt.com/reference/artifacts/manifest-json) mô tả các nhóm tài nguyên và bản đồ phụ thuộc. Trong tích hợp, cần phân biệt các dictionary thay vì tìm mọi đối tượng ở cùng một chỗ.

### 4.1 Các nhóm thường dùng

| Nhóm | Công dụng điển hình | Điều không nên giả định |
|---|---|---|
| `nodes` | Tìm model, test, seed, snapshot và các loại node được schema hỗ trợ | Không phải mọi node đều là một bảng vật lý |
| `sources` | Tìm khai báo nguồn và thuộc tính liên quan | Khai báo nguồn không chứng minh ingestion đã hoàn tất |
| `macros` | Phân tích phần logic dùng lại | Macro không phải kết quả chạy của từng model |
| `docs` | Nội dung khối tài liệu đã phân tích | Có docs block không đồng nghĩa mọi cột đều được mô tả đầy đủ |
| `exposures` | Liên hệ khai báo đến đối tượng tiêu thụ phía sau | Không tự chứng minh dashboard bên ngoài đang dùng đúng bảng |
| `parent_map`, `child_map` | Duyệt phụ thuộc trực tiếp theo định danh | Một cạnh không chứa toàn bộ thông tin mapping từng cột |
| `disabled` | Tra cứu tài nguyên bị vô hiệu hóa theo cấu trúc của schema | Không trộn tài nguyên disabled vào tập cần chạy mặc định |

Những nhóm như semantic models, metrics, groups hoặc saved queries còn tùy phiên bản và tính năng dự án. Công cụ chỉ cần model và data test nên khai báo rõ phạm vi đó, không tuyên bố đã kiểm tra toàn bộ chất lượng của mọi loại tài nguyên trong manifest.

### 4.2 `unique_id` là khóa nối, tên hiển thị là thuộc tính

Các định danh trong B17 được quy ước cụ thể như sau. Chúng được tạo cho bài tập và không phải giá trị cần tự dựng lại bằng cách ghép chuỗi trong hệ thống thật.

| Nhãn ngắn trong bài | `unique_id` |
|---|---|
| Staging | `model.quality_shop.stg_orders` |
| Test not null | `test.quality_shop.not_null_stg_orders_order_id.e5f6` |
| Fact | `model.quality_shop.fct_orders` |
| Test unique | `test.quality_shop.unique_fct_orders_order_id.a1b2` |
| Test accepted values | `test.quality_shop.accepted_values_fct_orders_status.c3d4` |
| Mart | `model.quality_shop.mart_daily_orders` |
| Dimension ngoài P17 | `model.quality_shop.dim_customers` |
| Nguồn orders | `source.quality_shop.raw.orders` |

Hai package có thể có model cùng `name`. Phiên bản model, cấu hình test hoặc tên sinh tự động cũng có thể ảnh hưởng đến định danh. Vì vậy:

- Nối bằng chính chuỗi `unique_id` do artifact cung cấp.
- Hiển thị thêm `name`, `package_name`, `resource_type` và `original_file_path` cho người vận hành.
- Không dùng phép tách dấu chấm để suy toàn bộ cấu trúc của mọi loại tài nguyên.
- Không coi `unique_id` là khóa nghiệp vụ vĩnh viễn qua mọi lần đổi tên hoặc tái cấu trúc dự án.

Trong lịch sử dài hạn, một thay đổi định danh có thể cần bảng ánh xạ do nhóm dự án quản lý. Nếu không có ánh xạ, nên trình bày “tài nguyên xuất hiện/mất đi” thay vì tự kết luận đó là cùng một model được đổi tên.

### 4.3 Đọc node của model và test

Bản chiếu rút gọn hai node trong manifest:

```json
{
  "nodes": {
    "model.quality_shop.fct_orders": {
      "unique_id": "model.quality_shop.fct_orders",
      "resource_type": "model",
      "name": "fct_orders",
      "package_name": "quality_shop",
      "original_file_path": "models/marts/fct_orders.sql",
      "description": "Một dòng cho mỗi đơn hàng theo khóa của nguồn học tập.",
      "config": {
        "enabled": true,
        "materialized": "table"
      },
      "depends_on": {
        "nodes": ["model.quality_shop.stg_orders"]
      }
    },
    "test.quality_shop.unique_fct_orders_order_id.a1b2": {
      "unique_id": "test.quality_shop.unique_fct_orders_order_id.a1b2",
      "resource_type": "test",
      "name": "unique_fct_orders_order_id",
      "package_name": "quality_shop",
      "original_file_path": "models/marts/orders.yml",
      "column_name": "order_id",
      "config": {
        "enabled": true,
        "severity": "error"
      },
      "depends_on": {
        "nodes": ["model.quality_shop.fct_orders"]
      }
    }
  }
}
```

Từ hai node này có thể định tuyến cảnh báo về tệp khai báo và model liên quan. Chưa thể kết luận dữ liệu fact đang duy nhất: điều đó cần kết quả test của invocation phù hợp.

Với test đối chiếu giữa hai model hoặc một singular test tham chiếu nhiều nguồn, `depends_on.nodes` có thể có nhiều phần tử. Chọn phần tử đầu tiên làm “model bị lỗi” là một quy tắc tự đặt dễ sai. Báo cáo có thể liệt kê tất cả phụ thuộc và dùng metadata được chuẩn hóa trong dự án để xác định nhóm chịu trách nhiệm.

### 4.4 Bản đồ phụ thuộc và phạm vi ảnh hưởng

Bản chiếu một phần `child_map`:

```json
{
  "child_map": {
    "model.quality_shop.fct_orders": [
      "test.quality_shop.unique_fct_orders_order_id.a1b2",
      "test.quality_shop.accepted_values_fct_orders_status.c3d4",
      "model.quality_shop.mart_daily_orders"
    ]
  }
}
```

Duyệt tiếp các child có thể tạo danh sách tài nguyên khai báo ở phía sau fact. Danh sách đó là **phạm vi có khả năng bị ảnh hưởng trong đồ thị**, không tự chứng minh mọi bảng phía sau đã sai, đã bị ghi lại hoặc đã được người dùng đọc. Để điều tra một sự cố, ghép đồ thị với kết quả chạy, lịch điều phối, trạng thái publish và bằng chứng sử dụng thực tế.

Nếu tự viết thuật toán duyệt, cần tập `visited` để tránh xử lý lặp và giới hạn loại tài nguyên theo mục tiêu. Một báo cáo “model downstream” nên tách model khỏi test, source và exposure. Không cộng số test vào số bảng bị ảnh hưởng.

### 4.5 SQL đã biên dịch và relation có giới hạn

Một node có thể chứa mã nguồn và, tùy giai đoạn xử lý, mã đã biên dịch. Không có `compiled_code` không tự chứng minh model có lỗi; node đó có thể chưa được biên dịch trong invocation đang xét. Ngược lại, có SQL đã biên dịch không chứng minh SQL đã thực thi thành công.

Không phải mọi model đều có relation độc lập trong warehouse. Model `ephemeral` được tích hợp vào SQL của tài nguyên tiêu thụ theo cơ chế của dbt, nên công cụ liệt kê bảng không được coi nó như một bảng riêng. Khi đọc `relation_name`, còn cần kiểm tra kiểu tài nguyên, materialization, trạng thái chạy và target. Một chuỗi tên relation có thể mô tả đối tượng dự kiến chứ chưa phải bằng chứng đối tượng đó đang tồn tại và được cập nhật đúng dữ liệu.

## 5. Đọc run results như kết quả của một invocation

`run_results.json` có danh sách `results`; từng phần tử mang `unique_id` thay vì lặp toàn bộ node của manifest. Tài liệu [Run results JSON file](https://docs.getdbt.com/reference/artifacts/run-results-json) mô tả các trường runtime. Với bài học này, chỉ diễn giải kết quả của lệnh build đã khai báo trong B17; không áp cùng quy tắc cho mọi lệnh tạo artifact.

Bản chiếu các kết quả B17:

```json
{
  "elapsed_time": 5.0,
  "results": [
    {
      "unique_id": "model.quality_shop.stg_orders",
      "status": "success",
      "execution_time": 1.2,
      "failures": null
    },
    {
      "unique_id": "test.quality_shop.not_null_stg_orders_order_id.e5f6",
      "status": "pass",
      "execution_time": 0.3,
      "failures": 0
    },
    {
      "unique_id": "model.quality_shop.fct_orders",
      "status": "success",
      "execution_time": 2.8,
      "failures": null
    },
    {
      "unique_id": "test.quality_shop.unique_fct_orders_order_id.a1b2",
      "status": "fail",
      "execution_time": 0.4,
      "failures": 2
    },
    {
      "unique_id": "test.quality_shop.accepted_values_fct_orders_status.c3d4",
      "status": "warn",
      "execution_time": 0.5,
      "failures": 1
    },
    {
      "unique_id": "model.quality_shop.mart_daily_orders",
      "status": "skipped",
      "execution_time": 0.0,
      "failures": null
    }
  ]
}
```

Danh sách có thể chứa mục `skipped`; một mục kết quả không đồng nghĩa SQL của tài nguyên đã được thực thi. Tài nguyên không được chọn cũng không nhất thiết có mục kết quả để thể hiện rằng nó “không chạy”. Chính vì vậy, muốn đánh giá mức hoàn tất phải biết tập dự kiến của invocation.

### 5.1 Trạng thái phải đi cùng loại tài nguyên và lệnh

| Tình huống phổ biến trong build/run/test | Cách đọc | Quyết định cần tránh |
|---|---|---|
| Model `success` | Tác vụ model được dbt báo thành công trong invocation đó | Kết luận tất cả quy tắc nghiệp vụ đã đạt |
| Test `pass` | Test đạt theo phép tính và ngưỡng cấu hình | Kết luận mọi dữ liệu trong miền đều đúng |
| Test `fail` | Test vượt ngưỡng được xử lý là thất bại | Đổi thành pass chỉ vì model cha đã success |
| Test `warn` | Có kết quả cảnh báo theo cấu hình và chính sách cảnh báo áp dụng | Tự bỏ qua cảnh báo mà không có chính sách |
| `error` | Xử lý gặp lỗi, chẳng hạn lỗi biên dịch, truy vấn hoặc quyền | Diễn giải như một kết quả test đã đo được bằng 0 |
| `skipped` | Tài nguyên không hoàn tất tác vụ như một mục thành công | Đánh đồng với đã cập nhật hoặc đã kiểm thử |
| Không có mục kết quả | Chưa có bằng chứng kết quả trong tệp đang đọc | Tự tạo `pass`, `success` hoặc `skipped` |

Bảng là tập tình huống của phạm vi bài, không phải enum đầy đủ cho mọi schema và mọi command. Parser gặp trạng thái chưa hiểu phải lưu giá trị gốc và báo chưa hỗ trợ, thay vì mặc định cho qua. Các trạng thái trong artifact freshness cần bộ diễn giải riêng.

Một invocation compile thành công không đủ chứng minh model đã được tạo hay test dữ liệu đã chạy. Việc diễn giải kết quả cần kiểm tra command thực tế và loại công việc trước khi áp quy tắc “model success, test pass”. Các cờ làm warning trở thành lỗi cũng phải được ghi nhận cùng lệnh và exit code; không suy ra exit code chỉ bằng cách đếm một loại status.

### 5.2 `failures` không phải lúc nào cũng là số bản ghi sai

`failures: 0` và `failures: null` có ý nghĩa khác nhau. Số 0 có thể là kết quả phép tính của một test đã chạy; null có thể là không áp dụng hoặc chưa có số đo tương ứng. Không dùng phép thay mọi null bằng 0 trước khi phân tích.

Trong B17, `failures = 2` của test unique chỉ là giá trị phép tính failure của test theo cấu hình giả định. Một test uniqueness có thể trả một dòng cho mỗi nhóm khóa trùng; một test khác có thể dùng phép tổng hợp tùy chỉnh. Không có dữ liệu và định nghĩa test thì chưa biết có bao nhiêu dòng nguồn sai, bao nhiêu khách hàng ảnh hưởng hay giá trị kinh doanh liên quan.

Tương tự, `warn` cùng `failures = 1` là thông tin để triage; nó không tự cho biết mức độ thiệt hại. Muốn xem bản ghi vi phạm cần truy vấn điều tra hoặc cơ chế lưu failure đã được cấu hình, với quyền truy cập phù hợp. Artifact kết quả không tự chứa toàn bộ dữ liệu vi phạm.

### 5.3 `message`, `adapter_response` và thời gian

`message` giúp con người hiểu ngữ cảnh lỗi nhưng không phải giao thức ổn định để suy trạng thái bằng chuỗi như “có chữ ERROR”. Hãy ưu tiên trường có cấu trúc; giữ message gốc để điều tra và giới hạn độ dài khi hiển thị.

Các khóa trong `adapter_response` phụ thuộc adapter và loại thao tác. Một giá trị `rows_affected = -1` có thể biểu thị không xác định hoặc không áp dụng, không phải số dòng âm. Không suy tổng số dòng trong bảng từ mọi phản hồi tạo view, merge hoặc materialization tùy chỉnh; cũng không tự so sánh bytes processed giữa các adapter như cùng một đơn vị đo.

`execution_time` phục vụ phân tích thời gian từng tài nguyên, còn `elapsed_time` phản ánh toàn invocation. Mảng `timing`, khi có dữ liệu phù hợp, giúp phân biệt các giai đoạn như compile và execute. Không cộng thời gian của các thread rồi gọi đó là thời gian người dùng chờ, và không suy chi phí tiền chỉ từ giây chạy.

Với B17, báo cáo đúng là: hai model có kết quả success; một model thuộc kế hoạch bị skipped; ba test có một pass, một fail và một warn. Đây là kết quả chất lượng chưa đạt chính sách nghiêm ngặt của ví dụ, dù fact đã được tạo thành công.
## 6. Nối manifest với run results đúng cách

Khóa nối từng tài nguyên là `run_results.results[].unique_id` với khóa tương ứng của `manifest.nodes` trong phạm vi build của bài. Trước phép nối, phải xác minh hai tệp là một bộ bằng chứng tương thích.

### 6.1 Quy trình đọc một bộ build

```mermaid
flowchart TD
    A["Nhận bộ artifact đã lưu"] --> B{"JSON và schema được hỗ trợ?"}
    B -- Không --> X["Bằng chứng chưa dùng được"]
    B -- Có --> C{"Đúng bộ chạy, target, revision và command?"}
    C -- Không --> X
    C -- Có --> D["Nối results với nodes bằng unique_id"]
    D --> E{"Định danh hợp lệ, không trùng, đủ phạm vi dự kiến?"}
    E -- Không --> X
    E -- Có --> F["Phân loại trạng thái theo loại tài nguyên"]
    F --> G["Áp chính sách chất lượng và phát hành quyết định"]
```

Nếu hệ thống có một artifact manifest baseline cho so sánh trạng thái và một manifest hiện tại cho nối runtime, cần đặt tên vai trò rõ ràng. Invocation của manifest baseline khác invocation hiện tại là điều bình thường, nhưng baseline không được dùng thay manifest tương ứng của bộ build chỉ vì nó chứa node có cùng tên.

### 6.2 Kiểm tra nguồn gốc không dừng ở invocation

Với B17, chính sách yêu cầu manifest và run results mang cùng `invocation_id`, đồng thời trùng với invocation được envelope B17 ghi nhận. Nếu một producer hoặc chế độ xử lý đã xác định có quy ước khác, phải có quy tắc tương thích riêng được kiểm chứng; không âm thầm bỏ qua mismatch.

Cùng invocation là điều kiện hữu ích nhưng chưa xác thực toàn bộ nội dung. Một người có quyền sửa hai tệp vẫn có thể sửa metadata cho khớp. Vì vậy bộ artifact cần được lấy từ nơi lưu tin cậy, kèm checksum và metadata của pipeline. Checksum giúp phát hiện nội dung đổi so với giá trị đã lưu ở nguồn tin cậy; checksum do cùng nguồn không đáng tin tự cung cấp không tự tạo ra tính xác thực.

Một envelope do orchestrator quản lý có thể có bản chiếu như sau:

```json
{
  "bundle_id": "B17",
  "producer": "qa-build-job",
  "task_run_id": "qa-orders-20260602-attempt-1",
  "environment": "qa",
  "revision": "training-revision-r17",
  "plan_id": "P17",
  "command": "build",
  "expected_invocation_id": "b1700000-0000-4000-8000-000000000017",
  "process_exit_code": 1,
  "collection_status": "complete"
}
```

Đây là hợp đồng của ví dụ, không phải một artifact chuẩn của dbt. Nó còn cần ánh xạ các tệp, checksum, thời điểm thu thập và schema được chấp nhận khi triển khai thật. `process_exit_code = 1` trong envelope là dữ kiện giả định của B17, không được tính ngược từ một status riêng lẻ.

Không mặc định `args.target` là nguồn duy nhất xác định môi trường: alias target, cấu hình profile và cách cấp credential đều có thể ảnh hưởng đích thực tế. Hệ thống điều phối nên lưu ngữ cảnh đã chọn ở mức đủ kiểm tra mà không ghi mật khẩu hay token. Một bundle dùng cho gate production không được chấp nhận chỉ vì đường dẫn thư mục có chữ `prod`.

### 6.3 Kiểm tra tập kết quả

Đặt:

- `E`: tập định danh dự kiến từ kế hoạch của invocation.
- `R`: tập định danh có trong `results` sau khi đã kiểm tra không trùng.
- `M`: tập định danh node hỗ trợ trong manifest hiện tại.

Các phép kiểm tra tập hợp thường cần là:

```text
result_without_node = R - M
missing_result      = E - R
unexpected_result   = R - E
```

`result_without_node` thường báo bộ artifact sai cặp, parser hiểu sai nhóm tài nguyên hoặc một khác biệt producer cần điều tra. Không bỏ các mục đó bằng một phép inner join rồi báo tỷ lệ pass trên phần còn lại.

`missing_result` có thể do artifact chưa hoàn tất, task bị hủy, tập dự kiến sai hoặc hành vi engine chưa được xử lý đúng. Cần giữ nguyên nhãn thiếu kết quả cho đến khi có đủ bằng chứng giải thích. `unexpected_result` không mặc nhiên là lỗi dbt: lệnh có thể chọn thêm phụ thuộc, test gián tiếp hoặc hook mà cách lập E chưa bao quát. Chính sách cần phân loại, không tự xóa những kết quả ngoài dự kiến.

E không phải toàn bộ `manifest.nodes`. Cũng không nên tự suy E bằng cách tìm chuỗi selector trong tên node: selector có ngữ nghĩa đồ thị, giao/hợp tập, loại tài nguyên và lựa chọn test gián tiếp. Có thể dùng bước lập kế hoạch tương thích với engine đang chạy và lưu chính tập kết quả chọn đã xác định. Với ví dụ B17, P17 đã cho E một cách tường minh nên không cần thực thi bộ chọn để giải bài.

### 6.4 Dùng `jq` để khám phá, chưa phải cổng kiểm tra hoàn chỉnh

Đoạn lệnh dưới đây chỉ minh họa phép left join từ kết quả sang manifest của một bundle đã kiểm tra. Lệnh chưa được thực thi và cần cài `jq` nếu áp dụng.

```sh
jq -r --slurpfile mf bundle-B17/manifest.json '
  .results[] as $r
  | ($mf[0].nodes[$r.unique_id] // null) as $n
  | [
      $r.unique_id,
      ($n.resource_type // "UNKNOWN_NODE"),
      ($n.original_file_path // ""),
      $r.status,
      ($r.failures | if . == null then "NA" else tostring end),
      ($r.execution_time | tostring)
    ]
  | @tsv
' bundle-B17/run_results.json
```

Dùng `NA` cho null giúp tránh làm mất khác biệt với failure bằng 0. `UNKNOWN_NODE` giữ lại định danh không nối được để người đọc thấy vấn đề. Lệnh không tự kiểm tra schema, invocation, tập dự kiến, định danh trùng hay tính xác thực của artifact; phải hoàn thành các bước đó trước khi dùng kết quả cho một quyết định tự động.

Khi chuyển message hoặc tên tài nguyên sang HTML, CSV, SQL hay dòng lệnh, còn phải xử lý đúng ngữ cảnh đầu ra. Nội dung artifact là dữ liệu để đọc; không ghép nó thành lệnh shell để thực thi.

## 7. Chuẩn hóa cho hệ thống giám sát

Lưu artifact gốc và bảng chuẩn hóa phục vụ hai mục tiêu khác nhau. Bản gốc giữ ngữ cảnh để đọc lại khi parser thay đổi. Bảng chuẩn hóa giúp truy vấn, so sánh và đặt cảnh báo nhanh hơn.

### 7.1 Hạt dữ liệu của bảng kết quả

Trong phạm vi một `run_results.json` đã được xác minh, bài học yêu cầu mỗi `unique_id` xuất hiện tối đa một lần. Nếu nhận kết quả trùng, dừng chuẩn hóa hoặc đưa bundle vào khu vực kiểm tra; không giữ ngẫu nhiên bản đầu hay bản cuối. Trường hợp phiên bản hỗ trợ cấu trúc microbatch hoặc thông tin chi tiết khác cần đọc đúng trường tương ứng, không tự xem mọi bản trùng cấp cao nhất là nhiều batch hợp lệ.

Một bảng kết quả chuẩn hóa có thể giữ:

| Trường do hệ thống phân tích đặt | Nguồn/ý nghĩa |
|---|---|
| `bundle_id` | Bộ artifact đã lưu, kèm liên kết đến bản gốc |
| `task_run_id`, `attempt` | Định danh lần chạy và lần thử của orchestrator |
| `environment`, `revision` | Ngữ cảnh đã xác minh từ producer |
| `invocation_id` | Invocation dbt tương ứng |
| `unique_id` | Tài nguyên được ghi nhận kết quả |
| `resource_type`, `package_name` | Thuộc tính đọc từ manifest |
| `original_file_path` | Định tuyến điều tra về mã nguồn |
| `raw_status` | Trạng thái nguyên gốc trong artifact |
| `execution_time_seconds` | Thời gian node, không phải thời gian toàn job |
| `failures_value` | Giữ null, 0 và số dương riêng biệt |
| `artifact_schema` | Schema thực tế của tệp kết quả |
| `parser_version`, `policy_version` | Phiên bản xử lý và chính sách quyết định |

Khóa lưu trữ có thể gồm hệ thống nguồn, môi trường, invocation và unique_id, tùy cách bảo đảm tính duy nhất trong tổ chức. Không dùng riêng `unique_id` làm khóa bảng lịch sử vì nó xuất hiện qua nhiều invocation. Nếu nạp lại cùng bundle, cơ chế idempotent phải tránh tạo thêm dòng đếm trùng.

Trạng thái `not_reported` có thể hữu ích trong bảng so sánh với E. Đây là nhãn do công cụ phân tích sinh ra cho tài nguyên thiếu kết quả, không phải status gốc của dbt. Nên đặt nó ở trường như `evidence_state`, không viết lại artifact nguồn để giả rằng dbt đã phát ra status đó.

### 7.2 Không để mẫu số trôi giữa các báo cáo

B17 có ba test được báo cáo: một pass, một fail và một warn. Nếu định nghĩa tỷ lệ pass nghiêm ngặt là số test có `status = pass` chia số test được báo cáo, giá trị là:

```text
strict_test_pass_ratio = 1 / 3 = 33.3% (làm tròn một chữ số thập phân)
```

Chỉ số này không phải tỷ lệ dữ liệu đúng và không bao quát test chưa được khai báo. Nếu một dashboard bỏ warn khỏi mẫu số, nó sẽ hiển thị 1/2 = 50%; đó là một định nghĩa khác. Không so sánh hai tỷ lệ mà không công bố cách xử lý warn, error, skipped và thiếu kết quả.

Ba model thuộc P17 có hai success và một skipped. Tỷ lệ model success trên tập dự kiến là 2/3 = 66.7%. Dùng hai model có thực thi rồi tính 2/2 = 100% sẽ che mất mart chưa hoàn tất nếu người đọc tưởng mẫu số là toàn P17.

Tập ba model P17 có test khai báo trực tiếp cho staging và fact theo đồ thị đã cho. Chỉ số “model có ít nhất một test trực tiếp” là 2/3 = 66.7% nếu chính sách tính đúng như vậy. Nó vẫn không nói rằng mỗi cột quan trọng đã có test, test phù hợp nghiệp vụ hoặc test đã pass. Một model chỉ có test đơn giản có thể đạt chỉ số hiện diện test nhưng còn thiếu quy tắc đối soát quan trọng.

### 7.3 Phân tích thời gian và độ ổn định

Khi tính p50, p95 hoặc xu hướng thời gian của một model, cần nhóm các invocation có bối cảnh đủ tương đồng: môi trường, materialization, kiểu full refresh hay incremental, lượng dữ liệu và trạng thái kết quả. Model thất bại sau 0.2 giây không phải bằng chứng rằng nó nhanh hơn một lần thành công trong 30 giây.

Với test chập chờn, cần lịch sử đủ nhiều và định nghĩa rõ mẫu số lần thực sự có kết quả. Không tính các lần bị skipped thành pass và không xem một lần retry pass là bằng chứng lần fail trước không tồn tại. Dashboard có thể hiển thị cả trạng thái cuối của task và chuỗi attempt để không che mất sự cố lặp lại.

Chi phí xử lý, số hàng thay đổi và freshness là các trục khác với runtime. Nếu thiếu dữ liệu tương ứng, hãy ghi “không có số đo” thay vì suy ra từ thời gian thực thi.

## 8. Thiết kế một cổng kiểm tra chất lượng

Một cổng kiểm tra cần chính sách rõ ràng và kết quả máy đọc được. Trong bài, chính sách **Q17** áp dụng cho đúng một bundle build đã hoàn tất:

- Mỗi tài nguyên của P17 phải có một kết quả hiểu được và nối được về manifest tương ứng.
- Model thuộc P17 phải có `status = success`.
- Data test thuộc P17 phải có `status = pass`; warn chặn phát hành trong chính sách cụ thể này.
- Process phải được ghi nhận kết thúc với exit code được chính sách cho phép; B17 yêu cầu 0 để phát hành.
- Artifact phải hợp lệ, đúng ngữ cảnh và còn trong giới hạn tuổi do job quy định.

Đây là lựa chọn của ví dụ. Một nhóm khác có thể chấp nhận một số warn theo danh sách và thời hạn cụ thể. Cần lưu phiên bản chính sách, không đổi cách diễn giải một artifact cũ mà vẫn trình bày như quyết định ban đầu.

### 8.1 Ba nhóm kết luận giúp tránh “xanh giả”

| Kết luận do cổng kiểm tra phát ra | Khi dùng | Hành động điển hình |
|---|---|---|
| `READY` | Bằng chứng đủ và mọi điều kiện Q17 đạt | Cho bước công bố dữ liệu tiếp tục theo điều phối |
| `BLOCKED` | Có kết quả đã xác minh vi phạm Q17 | Giữ bước công bố, đính kèm phát hiện cần xử lý |
| `INDETERMINATE` | Thiếu hoặc không thể tin cậy/diễn giải bằng chứng cần thiết | Giữ bước công bố, sửa khâu thu thập hoặc làm rõ ngữ cảnh |

Cả BLOCKED và INDETERMINATE đều không mở cổng, nhưng lý do vận hành khác nhau. Trường hợp vừa có test fail đã xác minh vừa thiếu một kết quả có thể xuất ra BLOCKED kèm `evidence_complete = false`; không được làm mất phát hiện fail chỉ vì còn lỗi thu thập. Nếu bộ artifact sai cặp đến mức không thể tin các kết quả thuộc đúng phạm vi, ưu tiên INDETERMINATE và giữ thông tin thô để điều tra.

### 8.2 Mã giả có ranh giới trách nhiệm rõ

```text
function evaluate_build(bundle, expected_plan, policy):
    findings = []

    if not trusted_collection(bundle):
        return INDETERMINATE("UNTRUSTED_OR_INCOMPLETE_COLLECTION")

    manifest = parse_json(bundle.manifest)
    results  = parse_json(bundle.run_results)
    validate_supported_schemas(manifest, results)
    validate_bundle_context(bundle, manifest, results, expected_plan)
    validate_result_uniqueness(results)

    for result in results.results:
        node = manifest.nodes[result.unique_id]
        if node is missing:
            findings.add("RESULT_WITHOUT_NODE", result.unique_id)
        else:
            findings.add_all(classify(node, result, policy))

    missing = expected_plan.ids - ids(results.results)
    unexpected = ids(results.results) - expected_plan.ids
    findings.add_all(review_missing_and_unexpected(missing, unexpected))
    findings.add_all(check_process_exit(bundle.process_exit_code, policy))

    return decide_without_defaulting_unknown_to_success(findings, policy)
```

Các hàm validate trong mã giả phải chuyển lỗi thành kết luận có cấu trúc, không khiến công cụ mất kết quả mà pipeline lại tiếp tục theo nhánh mặc định. Hàm `classify` sử dụng cả command, resource type và status. Cổng kiểm tra không có trách nhiệm suy test từ tên model, đọc file bất kỳ ngoài bundle hoặc tự chạy lại dbt để “làm xanh” kết quả.

### 8.3 Kết luận của B17

B17 có đủ sáu kết quả của P17 và các định danh nối được về manifest theo dữ kiện bài. Theo Q17, quyết định là **BLOCKED** vì:

1. Test unique có kết quả fail, failure value bằng 2.
2. Test accepted values có kết quả warn, là trạng thái chặn theo Q17.
3. Mart thuộc kế hoạch có kết quả skipped.
4. Envelope ghi exit code 1, chưa đáp ứng yêu cầu phát hành của Q17.

Có thể xuất bản chiếu quyết định như sau:

```json
{
  "bundle_id": "B17",
  "policy_version": "Q17",
  "decision": "BLOCKED",
  "evidence_complete": true,
  "planned_resources": 6,
  "reported_resources": 6,
  "test_status_counts": {"pass": 1, "fail": 1, "warn": 1},
  "model_status_counts": {"success": 2, "skipped": 1}
}
```

Không có trường “6/6 success” vì đủ mục kết quả chỉ nói về độ đầy đủ của bằng chứng. Một hệ thống có thể xuất cả báo cáo thông tin và quyết định gate, nhưng không nên trộn hai ý nghĩa vào một nhãn màu không giải thích được.
## 9. Những artifact bổ sung và cách ghép đúng vai trò

### 9.1 `catalog.json`: metadata vật lý, không phải kết quả test

Manifest mô tả tài nguyên dự án; catalog bổ sung thông tin lấy từ hệ quản trị dữ liệu, chẳng hạn tên đối tượng, kiểu cột và một số thống kê tùy adapter. Khi so mô tả với thực tế, cần nối đúng định danh và giữ môi trường cùng thời điểm thu thập.

Ví dụ công cụ có thể phát hiện rằng cột được mô tả trong manifest chưa thấy trong metadata vật lý vừa thu thập. Đó là tín hiệu điều tra: model có thể chưa được triển khai, catalog có thể cũ, hoặc tài khoản thu thập không nhìn thấy đầy đủ đối tượng. Không vội kết luận cột đã bị xóa chỉ từ một lần thu thập thiếu.

Trong quy trình dbt Core 1.x mà ví dụ B17 giả định, `dbt docs generate` là lệnh quen thuộc để tạo catalog. Tài liệu hiện tại còn phân biệt hành vi v2 và cờ `--write-catalog`; vì vậy phải chọn cách sản xuất theo engine thực tế, không sao chép lệnh giữa các phiên bản. Xem [Catalog JSON file](https://docs.getdbt.com/reference/artifacts/catalog-json) và [About dbt docs commands](https://docs.getdbt.com/reference/commands/cmd-docs).

Bước tạo docs có thể thực hiện thêm công việc và ghi lại artifact ở thư mục đầu ra. Cần lưu kết quả build trước khi chạy bước đó; không lấy `run_results.json` sau docs làm bằng chứng thay thế kết quả test của build chỉ vì tên tệp giống nhau.

### 9.2 `sources.json` và artifact freshness

Với quy trình 1.x được giả định trong bài, lệnh source freshness có thể tạo `sources.json` để ghi kết quả kiểm tra độ mới của nguồn. Khi đọc, định danh source nối về `manifest.sources`, không phải ép mọi kết quả vào `manifest.nodes`. Cấu trúc thường giúp điều tra mốc tải dữ liệu mới nhất, thời điểm lấy số đo, tuổi dữ liệu và trạng thái theo ngưỡng đã cấu hình.

Một freshness pass chỉ hỗ trợ kết luận về tiêu chí độ mới đã kiểm tra. Nó không chứng minh đơn hàng đầy đủ, khóa duy nhất hay số tiền khớp nguồn. Nếu một nguồn chưa cấu hình freshness hoặc không thuộc phạm vi lệnh, việc nó thiếu kết quả không được biến thành pass.

Tài liệu dbt v2 giới thiệu `freshness.json` cho nguồn và model có freshness được cấu hình; `sources.json` được giữ cho kết quả nguồn theo cơ chế tương thích. Đặc biệt, một lần freshness chỉ kiểm tra model có thể không ghi đè tệp sources cũ. Công cụ phải đọc metadata và ngữ cảnh của tệp, không coi sự tồn tại của `sources.json` là bằng chứng lần freshness vừa xong đã kiểm tra nguồn. Xem [Sources JSON file](https://docs.getdbt.com/reference/artifacts/sources-json) và [Freshness JSON file](https://docs.getdbt.com/reference/artifacts/freshness-json).

Lệnh build và lệnh freshness thường có invocation khác nhau. Nếu chính sách công bố cần cả hai, hãy lưu hai bundle có vai trò riêng và một bản ghi liên hệ ở cấp pipeline: revision nào, môi trường nào, thứ tự thực hiện và cửa sổ thời gian chấp nhận. Không sửa invocation của artifact freshness cho giống build để ép phép kiểm tra cùng invocation đi qua.

### 9.3 `semantic_manifest.json` và các tệp trung gian

`semantic_manifest.json` phục vụ cấu trúc của Semantic Layer/MetricFlow theo tính năng và phiên bản đang dùng. Nó không thay thế run results để chứng minh model hoặc test đã hoàn tất. Tài liệu [Semantic manifest](https://docs.getdbt.com/reference/artifacts/sl-manifest) giải thích vai trò của artifact này.

Các thư mục SQL compiled, SQL run, log và tệp cache có ích khi điều tra, nhưng không nên mặc định mọi tệp trong target là giao diện tích hợp ổn định. Ví dụ một cache phục vụ tăng tốc parsing có vòng đời và mục tiêu khác với artifact JSON công khai. Hệ thống ngoài dbt nên dùng giao diện được tài liệu hóa và schema phù hợp; không phụ thuộc vào cách bố trí cache nội bộ chỉ vì hiện tại đọc được.

## 10. Artifact làm đầu vào cho lựa chọn theo trạng thái

Đọc artifact không chỉ để lập báo cáo. Một manifest đã lưu có thể làm baseline cho lựa chọn theo state; run results của lần trước có thể làm đầu vào cho lựa chọn theo result. Hai cơ chế giải quyết hai câu hỏi khác nhau.

### 10.1 `state:modified` hỏi về thay đổi dự án

Ví dụ lệnh minh họa, chưa thực thi:

```sh
dbt ls --select "state:modified" --state state/approved-baseline
```

Baseline trong `state/approved-baseline` phải chứa manifest đã lưu và có nguồn gốc rõ ràng. Kết quả chọn phản ánh logic so sánh của dbt cho phiên bản và cấu hình tương ứng. Nó không có nghĩa là dữ liệu nguồn của các model còn lại không thay đổi, cũng không chứng minh model không được chọn đã đạt chất lượng.

Khi dùng để giảm phạm vi CI, cần xem xét phụ thuộc và test gián tiếp phù hợp với thay đổi. Một sửa đổi macro có thể ảnh hưởng nhiều model; một thay đổi khai báo có thể được engine xử lý khác với cách tự diff chuỗi SQL. Không tự tái hiện toàn bộ state comparison bằng cách so đúng một trường trong manifest rồi coi đó là kết quả tương đương.

Baseline phải được giữ riêng với nơi lệnh hiện tại ghi artifact. Nếu dùng cùng thư mục cho `--state` và output hiện tại, manifest mới có thể làm mất điểm so sánh cũ. Tham khảo [Caveats to state comparison](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats). Việc lưu một baseline bất biến có chủ đích cũng giúp giải thích vì sao hai lần CI chọn tài nguyên khác nhau.

### 10.2 `result:fail` hỏi về kết quả lần trước

Ví dụ này chọn lại các test có trạng thái fail trong bộ kết quả đã lưu, chưa thực thi:

```sh
dbt test --select "result:fail" --state artifacts/B17
```

Theo tập B17, tài nguyên có trạng thái fail là test unique. Test accepted values đang warn nên không thuộc riêng tập `result:fail`. Lệnh minh họa không có nghĩa là fact hoặc mart chắc chắn sẽ được xây lại. Khi cần chạy lại model liên quan và phần phía sau, phải lập phạm vi bằng các toán tử đồ thị phù hợp rồi kiểm tra tập chọn trước khi thực thi. Tài liệu [Node selector methods](https://docs.getdbt.com/reference/node-selection/methods) mô tả riêng `result` và `state`.

Một lần retry cần artifact mới, invocation mới và quan hệ với attempt trước. Nếu lần chạy sau chỉ kiểm tra lại một test, không gộp kết quả đó với các model success của lần trước rồi tuyên bố có một invocation build đầy đủ đã đạt P17. Có thể thiết kế quyết định ở cấp pipeline dựa trên nhiều bundle, nhưng phải công bố quy tắc về dữ liệu, revision, thứ tự và phạm vi mà phép tổng hợp đó chấp nhận.

Đặc biệt, sau khi sửa và xây lại fact, test pass cũ của một snapshot dữ liệu khác không đủ để xác nhận fact mới. Tính hợp lệ của bằng chứng còn phụ thuộc đối tượng dữ liệu được kiểm tra, không chỉ tên test.

## 11. Lưu trữ artifact trong pipeline vận hành

### 11.1 Thu thập cả khi tác vụ thất bại

Nếu bước lưu artifact chỉ chạy khi dbt có exit code 0, những lần cần điều tra nhất lại mất bằng chứng. Orchestrator nên có nhánh thu thập sau khi process kết thúc, dù kết quả thành công hay lỗi; đồng thời vẫn giữ nguyên exit code ban đầu để quyết định job.

Một trình tự ở mức thiết kế:

```text
1. Cấp một thư mục làm việc riêng cho task và attempt.
2. Ghi nhận revision, target, command, cấu hình chọn và plan được chấp nhận.
3. Chạy đúng một invocation thuộc bước công việc đó.
4. Giữ exit code và trạng thái kết thúc process.
5. Thu thập các artifact mà invocation thực sự tạo được, cùng log cần thiết.
6. Kiểm tra cấu trúc và metadata; đánh dấu thiếu nếu không có tệp bắt buộc.
7. Lưu bộ bất biến và envelope; công bố bundle đã hoàn tất sau khi lưu đủ.
8. Chạy công cụ phân tích trên đúng bundle vừa công bố.
9. Áp chính sách gate cho bước tiếp theo của pipeline.
```

Đây là trình tự thiết kế, không phải script đã chạy. Nếu process bị kết thúc đột ngột trước lúc tạo run results, hãy lưu trạng thái thu thập không đầy đủ và log còn lại. Không lấy run results của lần trước để lấp vào thư mục mới.

### 11.2 Tách thư mục làm việc theo attempt

Hai task chạy đồng thời không nên dùng cùng target directory. Tệp có thể bị ghi đè trong lúc task kia đang thu thập, khiến một bundle chứa nhiều nguồn gốc. Một worker riêng hoặc thư mục đầu ra riêng cho mỗi invocation giúp giảm nguy cơ đó; cơ chế cụ thể còn phụ thuộc orchestrator và engine.

Ví dụ cấu trúc lưu do tổ chức tự đặt:

```text
artifact-store/
  quality_shop/
    qa/
      qa-orders-20260602-attempt-1/
        build/
          manifest.json
          run_results.json
          envelope.json
        freshness/
          ... các artifact thực tế của bước freshness ...
```

Tên thư mục là công cụ tổ chức, không phải bằng chứng xác thực. Envelope cần chỉ ra rõ tệp nào đã kiểm tra, tệp nào không tồn tại và bộ nào là đầu vào của quyết định.

Để tránh consumer đọc một bundle mới tải được một nửa, producer có thể dùng cơ chế công bố cuối sau khi mọi tệp và checksum đã được lưu. Cách triển khai có thể là một bản ghi trạng thái hoàn tất hoặc một con trỏ sang bundle đã đóng; điều quan trọng là consumer không suy “thấy một tệp” thành “cả bundle đã hoàn tất”.

### 11.3 Giữ lịch sử cùng chính sách lưu

Kho lưu cần giữ đủ lâu cho mục tiêu điều tra và phân tích. Những thuộc tính hữu ích gồm môi trường, revision, invocation, task attempt, command và phiên bản parser. Nếu chỉ giữ manifest gần nhất, không thể giải thích đáng tin cậy vì sao kết quả test từ tháng trước được gắn với một tệp hiện đã đổi tên.

Mỗi lần cập nhật parser, có thể đọc lại artifact gốc để tạo bảng phân tích phiên bản mới. Cần lưu phân biệt “kết quả do dbt phát ra”, “diễn giải bằng parser phiên bản nào” và “quyết định bằng chính sách nào”. Không sửa artifact gốc để khiến nó khớp cấu trúc parser mới.

### 11.4 Quyền truy cập và nội dung cần kiểm soát

Artifact có thể chứa SQL đã biên dịch, tên database/schema, mô tả nghiệp vụ, meta, message lỗi hoặc biến môi trường được đưa vào metadata theo cấu hình. Không mặc định chúng an toàn để công khai. Chỉ chuyển những trường cần thiết sang cảnh báo; giữ artifact đầy đủ trong nơi có quyền phù hợp.

Không đưa credential vào meta hoặc biến môi trường dùng để gắn ngữ cảnh artifact. Khi tạo dashboard, dùng dữ liệu đã escape theo bộ render; khi tải tệp, giới hạn dung lượng và thời gian xử lý hợp lý. Các biện pháp này phục vụ một đường xử lý metadata tin cậy, không thay thế kiểm soát truy cập vào dữ liệu nguồn.

### 11.5 Gate không tự hoàn tác dữ liệu đã ghi

B17 có fact success trước khi test báo fail. Cổng kiểm tra có thể chặn bước công bố hoặc bước downstream, nhưng không tự bảo đảm fact vừa tạo được hoàn tác. Hành vi giao dịch và atomicity phụ thuộc adapter, materialization và cách triển khai.

Nếu yêu cầu sản phẩm là “người dùng chỉ thấy dữ liệu đã kiểm tra”, kiến trúc cần một cơ chế phù hợp như xây dựng trong vùng riêng, kiểm tra rồi mới chuyển tham chiếu hoặc công bố theo cách adapter hỗ trợ. Artifact là bằng chứng để ra quyết định trong cơ chế đó. Chỉ đặt một task đọc JSON sau lệnh build không tự tạo ra khả năng rollback hay cách ly dữ liệu.

## 12. Các sai lầm thường gặp khi tự động hóa

| Cách làm | Hậu quả | Cách sửa ở mức nguyên tắc |
|---|---|---|
| Inner join rồi bỏ kết quả không có node | Làm mất tín hiệu sai cặp hoặc parser thiếu hỗ trợ | Giữ unmatched và phát hiện trước khi tính chỉ số |
| Manifest có model nên gán đã chạy | Báo thành công cho tài nguyên ngoài phạm vi | Dựa trên run results cùng kế hoạch dự kiến |
| Thay null failure bằng 0 | Trộn không có số đo với không vi phạm | Giữ null và giải thích theo loại tài nguyên |
| Chỉ kiểm tra status khác error | Bỏ lọt test fail, warn chặn và skipped | Dùng ma trận chính sách cho từng loại tài nguyên |
| Chỉ nhìn artifact mới nhất trong target | Ghép nhầm command, attempt hoặc môi trường | Lưu bundle bất biến theo bước ngay khi kết thúc |
| Dùng tên node thay `unique_id` | Nối sai giữa package hoặc tài nguyên cùng tên | Nối định danh artifact và giữ tên để hiển thị |
| Tính runtime job bằng tổng giây node | Diễn giải sai do chạy đồng thời và overhead | Dùng elapsed time cho invocation, thời gian node cho từng tài nguyên |
| Mọi lỗi đọc artifact đều trả exit code thành công | Pipeline mở cổng khi thiếu bằng chứng | Có kết luận không xác định và giữ bước công bố |
| Gộp retry pass để xóa fail cũ | Che mất lịch sử và thay đổi dữ liệu giữa các attempt | Lưu đầy đủ chuỗi attempt và quy tắc tổng hợp |
| Xem freshness pass là toàn bộ chất lượng đạt | Bỏ qua tính đầy đủ, duy nhất và đối soát | Kết hợp từng nhóm bằng chứng với đúng mục tiêu |

Một trình đọc artifact tốt có thể giải thích: đã đọc bộ nào, hỗ trợ schema nào, ghép bằng khóa nào, thiếu gì và vì sao ra quyết định. Một nhãn xanh không có các thông tin đó rất khó dùng để điều tra khi pipeline gặp sự cố.

## 13. Bài tập tự thực hành

Các bài tập dưới đây dùng đúng bộ B17 và chính sách Q17. Không cần kết nối warehouse hoặc thực thi dbt để trả lời. Mục tiêu là luyện đọc bằng chứng và quyết định; không giả định có dữ liệu vi phạm ngoài failure value đã cho.

### Bài 1: Phân biệt chưa chọn, bỏ qua và thiếu kết quả

Xét ba tình huống độc lập:

1. `dim_customers` có trong manifest nhưng không thuộc P17 và không có mục run result.
2. `mart_daily_orders` thuộc P17 và có mục run result `skipped`.
3. `mart_daily_orders` thuộc P17 nhưng một bản sao lỗi của run results mất mục mart.

Hãy ghi cách diễn giải từng tình huống. Có được gán success cho tình huống nào chỉ dựa trên các dữ kiện này không?

### Bài 2: Lập báo cáo B17

Từ bảng B17, hãy cho biết:

- Số kết quả của model theo status.
- Số kết quả của test theo status.
- Tỷ lệ pass nghiêm ngặt trong ba test có kết quả.
- Tổng thời gian node và thời gian toàn invocation.
- Quyết định theo Q17 cùng ít nhất hai lý do.

### Bài 3: Ghép nhầm manifest

Một manifest khác có cùng tên dự án và vẫn chứa `fct_orders`, nhưng `metadata.invocation_id` khác B17. Run results vẫn là tệp B17 và envelope yêu cầu bộ cùng invocation.

Có nên nối và phát hành quyết định READY chỉ vì mọi unique_id vẫn tìm thấy không? Cần kiểm tra hoặc thu thập lại điều gì?

### Bài 4: Diễn giải failure và adapter response

Một người kết luận: “Test unique có failures bằng 2 nên đúng hai dòng đơn hàng sai. Model có rows_affected bằng -1 nên bảng rỗng.”

Hãy chỉ ra hai bước suy luận chưa đủ bằng chứng. Cần thêm thông tin gì để nói chính xác về dữ liệu?

### Bài 5: Hai lần chạy nối tiếp

Sau B17, một invocation chỉ chạy lại test unique và nhận pass. Không có dữ kiện rằng mart được xây lại; cũng chưa biết fact có thay đổi giữa hai lần.

Có thể gọi lần chạy sau là “P17 đã build hoàn chỉnh và mọi kiểm tra đều đạt Q17” không? Hãy mô tả phần bằng chứng còn thiếu.

### Bài 6: Kết quả freshness khác invocation

Một job có bundle build B20 và bundle freshness F20. Hai bundle cùng môi trường và revision được xác minh nhưng có invocation khác nhau. Cả hai là đầu vào mà chính sách cấp pipeline yêu cầu.

Việc khác invocation có tự chứng minh job sai không? Cần quản lý mối liên hệ giữa hai bundle ở đâu và theo quy tắc nào?

## 14. Gợi ý tự đối chiếu

### Đáp án 1

1. Dimension ngoài phạm vi không có kết quả là phù hợp với P17; không kết luận nó đã được cập nhật trong B17.
2. Mart có kết quả skipped là bằng chứng tài nguyên thuộc kế hoạch chưa hoàn tất như một model success; Q17 chặn.
3. Mart thiếu hẳn mục kết quả tạo `missing_result`, cần xử lý bằng chứng không đầy đủ. Nếu các phần khác của bundle vẫn xác minh được và đã có fail, hệ thống có thể báo BLOCKED kèm độ đầy đủ false theo quy tắc ở bài; không được gọi READY.

Không tình huống nào cho phép tự gán success. Chỉ tình huống đầu không yêu cầu một kết quả trong P17, còn trạng thái cập nhật thực tế của dimension nằm ngoài kết luận B17.

### Đáp án 2

- Model: hai success, một skipped.
- Test: một pass, một fail, một warn.
- Tỷ lệ test pass nghiêm ngặt: 1/3, khoảng 33.3%.
- Tổng execution time: 1.2 + 0.3 + 2.8 + 0.4 + 0.5 + 0.0 = 5.2 giây. Elapsed time: 5.0 giây. Chạy đồng thời và overhead khiến hai đại lượng không bắt buộc bằng nhau.
- Q17 cho BLOCKED: test unique fail; accepted values warn bị Q17 chặn; mart skipped; exit code giả định 1 không đạt điều kiện 0. Tệp đủ sáu kết quả chỉ chứng minh đủ mục của P17, chưa phải chất lượng đạt.

### Đáp án 3

Không. Phép nối tìm thấy định danh không xác nhận đúng nguồn gốc bộ runtime. Với hợp đồng cùng invocation của B17, mismatch cần được xử lý trước quyết định. Hãy lấy manifest đã lưu cùng invocation B17 hoặc điều tra lại cơ chế thu thập, envelope và đường dẫn artifact. Nếu tệp kia là baseline có chủ đích, giữ nó ở vai trò baseline và vẫn cần manifest hiện tại phù hợp cho phần đánh giá runtime.

### Đáp án 4

Failure value cần được đọc cùng định nghĩa test, phép tính failure, ngưỡng và dữ liệu điều tra; không mặc định là số dòng nguồn vi phạm. Giá trị rows affected bằng -1 có thể là không xác định/không áp dụng theo phản hồi adapter, không chứng minh bảng rỗng. Muốn biết số dòng và mức ảnh hưởng cần số đo hoặc truy vấn được định nghĩa phù hợp, cùng thời điểm và đối tượng dữ liệu tương ứng.

### Đáp án 5

Không. Invocation mới chỉ cung cấp bằng chứng cho test được chạy lại trong ngữ cảnh của nó. Còn thiếu bằng chứng về mart, trạng thái toàn bộ P17, các test khác theo quy tắc Q17 và tính tương thích của dữ liệu giữa hai lần. Nếu tổ chức muốn tổng hợp bằng chứng qua nhiều invocation, phải có chính sách cấp pipeline riêng với revision, dữ liệu, thứ tự, phạm vi và thời hạn rõ ràng; không trình bày tổng hợp như một build invocation đơn lẻ.

### Đáp án 6

Khác invocation là bình thường khi hai lệnh khác nhau tạo hai bộ artifact. Hệ thống điều phối cần liên kết B20 và F20 trong một bản ghi pipeline, giữ đúng vai trò từng bundle và kiểm tra revision, môi trường, phạm vi tài nguyên, thời gian và thứ tự mà chính sách chấp nhận. Chỉ cặp manifest/run results được hợp đồng runtime yêu cầu cùng invocation mới áp phép kiểm tra đó. Không áp bừa cùng một điều kiện cho mọi artifact của cả pipeline.

## 15. Quy tắc dùng khi xây công cụ tích hợp

Khi nhận một yêu cầu như “báo cáo chất lượng lần chạy hôm nay”, trước hết xác định đúng bundle và phạm vi mà yêu cầu nói đến. Sau đó kiểm tra schema, nguồn gốc và độ đầy đủ; nối `unique_id`; diễn giải kết quả theo command và resource type; cuối cùng mới tính chỉ số hoặc áp chính sách công bố.

Manifest cung cấp ngữ cảnh của tài nguyên. Run results cung cấp bằng chứng runtime của invocation. Catalog và freshness bổ sung những góc nhìn khác. Giá trị vận hành đến từ cách liên kết và giới hạn các bằng chứng đó: giữ được điều đã biết, chỉ rõ điều còn thiếu và đưa ra quyết định có thể giải thích lại từ artifact gốc.