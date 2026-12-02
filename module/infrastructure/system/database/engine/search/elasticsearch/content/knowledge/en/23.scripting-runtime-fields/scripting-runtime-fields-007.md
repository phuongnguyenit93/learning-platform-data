# Script compilation cache, giới hạn thực thi và bảo mật

## 1. Vì sao phải quản lý script?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Script bổ sung khả năng tính toán linh hoạt khi biểu thức nghiệp vụ không thể mô tả gọn bằng query hoặc aggregation có sẵn.

Ví dụ:

- Tính giá sau giảm giá từ hai field.
- Tạo điểm xếp hạng dựa trên giá, tồn kho và mức ưu tiên.
- Chuẩn hóa dữ liệu khi ingest.
- Tạo runtime field để thử một công thức trước khi quyết định có index field đó hay không.
- Cập nhật document theo điều kiện.

Elasticsearch thường dùng **Painless**, một ngôn ngữ script kiểu Java được thiết kế riêng cho Elastic Stack. Script được biên dịch thành bytecode JVM rồi chạy trong context cụ thể. Việc biên dịch có chi phí; việc thực thi cũng có chi phí riêng trên mỗi document hoặc mỗi lần xử lý.

Một ứng dụng có thể gây tải lớn nếu tạo ra hàng nghìn source script khác nhau, khiến cache liên tục eviction và script phải biên dịch lại. Script cũng có thể tốn CPU nếu chạy trên quá nhiều document, duyệt cấu trúc lớn hoặc dùng regular expression phức tạp. Vì vậy cần quản lý đồng thời:

1. **Compilation cache** — tái sử dụng kết quả biên dịch.
2. **Compilation rate limit** — giới hạn tốc độ tạo script mới.
3. **Execution cost** — giới hạn phạm vi document và độ phức tạp của logic.
4. **Security** — giới hạn loại script, context, API và người có quyền gửi script.

Sau bài học, người học có thể:

- Phân biệt compile-time và runtime cost.
- Giải thích script cache, cache eviction và compilation circuit breaker.
- Dùng params để giữ source ổn định.
- Chọn inline script hoặc stored script.
- Theo dõi script compilation bằng Node Stats API.
- Nhận biết giới hạn script size, compilation rate và regex complexity.
- Hiểu Painless context, sandbox và allowlist.
- Giới hạn script type/context và scripted metric aggregation.
- Chọn giữa script query, runtime field và field được tính trước lúc ingest.

## 2. Vòng đời của một Painless script

### 2.1. Compile và execute là hai giai đoạn khác nhau

Khi Elasticsearch nhận một source script chưa có trong cache:

1. Xác định ngôn ngữ, source, options và context.
2. Kiểm tra cú pháp, kiểu dữ liệu và các API được phép.
3. Biên dịch source thành dạng thực thi trên JVM.
4. Đưa compiled script vào script cache.
5. Chạy script khi request cần tính toán.

Các request sau có thể lấy compiled script từ cache và bỏ qua bước biên dịch, miễn là chúng tham chiếu cùng một script tương thích và entry chưa bị eviction hoặc expire.

Sơ đồ:

```mermaid
flowchart TD
    A["Request chứa script"] --> B{"Compiled script có trong cache?"}
    B -->|"Có"| E["Lấy compiled script"]
    B -->|"Không"| C["Kiểm tra source, context và allowlist"]
    C --> D["Compile"]
    D --> F["Lưu vào cache"]
    F --> E
    E --> G["Execute trong context"]
    G --> H["Trả kết quả"]
```

**Compilation rate limit không phải execution timeout.** Rate limit kiểm soát số script mới được biên dịch trong một khoảng thời gian. Nó không giới hạn trực tiếp số document mà một script được chạy trên, số vòng lặp hay tổng CPU mà một query sử dụng.

### 2.2. Script cache hoạt động thế nào?

Elasticsearch cache các compiled scripts theo mặc định. Cache giúp request không phải trả chi phí compile lặp lại. Mỗi node có thể phải compile script khi lần đầu node đó cần chạy script; không nên giả định một node compile là tất cả node khác đã có compiled entry.

Hai setting chính:

| Setting | Vai trò |
| --- | --- |
| **script.cache.max_size** | Số lượng compiled script tối đa được giữ trong cache. |
| **script.cache.expire** | Thời gian một entry được giữ trước khi hết hạn. Mặc định không có time-based expiration. |

Nếu cache đầy, entry cũ có thể bị eviction để nhường chỗ cho script mới. Nếu một workload liên tục thay source, cache có thể churn: script vừa bị loại lại được yêu cầu và phải compile lại.

Không nên tăng cache size ngay khi thấy compilation cao. Trước hết hãy kiểm tra source có thay đổi vì giá trị động được ghép vào chuỗi hay không. Nếu source đã ổn định mà eviction vẫn cao, mới đánh giá tăng **script.cache.max_size**.

Ví dụ cấu hình ở elasticsearch.yml:

```yaml
script.cache.max_size: 300
script.cache.expire: 30m
```

Các giá trị trên chỉ minh họa cách cấu hình. Chọn kích thước cache và thời gian expire theo số lượng script được sử dụng đồng thời, bộ nhớ, tần suất truy cập và số context thực tế. Expire quá ngắn có thể làm script thường dùng phải compile lại.

### 2.3. Source script ổn định là điều quan trọng

Hai request sau có cùng mục tiêu nhưng tạo ra hai source khác nhau:

```json
{
  "script": {
    "source": "doc['price'].value * 0.9"
  }
}

{
  "script": {
    "source": "doc['price'].value * 0.8"
  }
}
```

Khi thay đổi con số trong source, Elasticsearch có thể xem đây là script khác và phải compile thêm.

Hãy chuyển giá trị thay đổi thường xuyên sang params:

```json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 0.9
    }
  }
}

{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 0.8
    }
  }
}
```

Source giống nhau; chỉ parameter khác nhau. Elasticsearch có thể tái sử dụng compiled script. Đây là cách tối ưu quan trọng nhất khi ứng dụng gửi nhiều request với giá trị nghiệp vụ khác nhau.

### 2.4. Không ghép input người dùng vào source

Không xây dựng script bằng cách nối chuỗi từ dữ liệu request:

```text
source = "doc['price'].value > " + userSuppliedThreshold
```

Cách này vừa tạo nhiều source khác nhau, vừa mở đường cho script injection nếu input không được kiểm soát. Dùng source cố định và truyền dữ liệu qua params:

```json
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].value > params.threshold",
    "params": {
      "threshold": 250
    }
  }
}
```

Parameter hóa không làm cho mọi giá trị đều an toàn về nghiệp vụ. Ứng dụng vẫn cần kiểm tra kiểu, range và quyền truy cập của dữ liệu đầu vào.

## 3. Inline script và stored script

### 3.1. Inline script

Inline script gửi source trong từng request:

```http
GET /products/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 250
        }
      }
    }
  }
}
```

Ưu điểm:

- Dễ thử nghiệm và phát triển.
- Không cần tạo stored script trước.
- Source có thể được version cùng ứng dụng.

Nhược điểm:

- Source được gửi trong request.
- Client có thể tạo nhiều source khác nhau nếu không chuẩn hóa.
- Cần quản lý quyền và giới hạn inline script phù hợp.

### 3.2. Stored script

Stored script lưu source trong cluster state và được tham chiếu bằng ID:

```http
PUT _scripts/price-floor-check-007
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price"
  }
}
```

Gọi stored script:

```http
GET /products/_search
{
  "query": {
    "script": {
      "script": {
        "id": "price-floor-check-007",
        "params": {
          "min_price": 250
        }
      }
    }
  }
}
```

Lấy và xóa stored script:

```http
GET _scripts/price-floor-check-007

DELETE _scripts/price-floor-check-007
```

Stored script hữu ích khi nhiều ứng dụng cần dùng chung logic hoặc muốn kiểm soát source tập trung. Nó cũng giảm kích thước request. Tuy nhiên, stored script **vẫn phải compile khi node cần chạy và chưa có compiled entry trong cache**; nó không loại bỏ runtime cost.

### 3.3. Stored script không thay thế parameter hóa

Stored script vẫn nên nhận các giá trị biến động qua params. Không tạo một stored script riêng cho mỗi ngưỡng giá hoặc mỗi tenant nếu một source có thể phục vụ bằng parameter.

Khi cập nhật stored script cùng ID, source mới sẽ cần được compile lại khi được sử dụng. Nên:

- Đặt ID có version hoặc quy trình rollout rõ ràng.
- Review thay đổi source như thay đổi code ứng dụng.
- Kiểm thử trước khi cập nhật script đang được nhiều dịch vụ dùng.
- Ghi nhận owner và mục đích của từng stored script.
- Xóa script cũ sau khi xác nhận không còn consumer.

## 4. Compilation rate limit và circuit breaker

### 4.1. Giới hạn số script mới được compile

Elasticsearch có script compilation circuit breaker để hạn chế số lượng dynamic scripts mới được compile trong một khoảng thời gian.

Theo tài liệu hiện hành, setting chung:

| Setting | Giá trị mặc định | Ý nghĩa |
| --- | --- | --- |
| **script.max_compilations_rate** | **150/5m** | Tối đa 150 dynamic script compilations trong 5 phút. |

Setting này là dynamic và có thể cập nhật qua Cluster Update Settings API. Một số script context có thể có rate setting riêng; ingest context mặc định không bị giới hạn theo cùng cách với search contexts. Luôn kiểm tra setting và tài liệu theo version đang chạy.

Ví dụ nâng giới hạn:

```http
PUT /_cluster/settings
{
  "persistent": {
    "script.max_compilations_rate": "200/5m"
  }
}
```

Không nên tăng rate limit để che giấu source churn. Nếu client tạo source mới cho từng request, tăng giới hạn có thể chỉ khiến node dành nhiều CPU hơn cho compile và gây spike.

### 4.2. Lỗi compilation limit

Khi vượt giới hạn, Elasticsearch có thể trả lỗi dạng:

```json
{
  "error": {
    "type": "circuit_breaking_exception",
    "reason": "Too many dynamic script compilations within the configured interval"
  },
  "status": 429
}
```

Thông báo thực tế phụ thuộc version và context. Hướng xử lý:

1. Tìm script source có thay đổi theo giá trị request.
2. Chuyển giá trị biến động sang params.
3. Dùng stored script cho logic dùng chung nếu phù hợp.
4. Kiểm tra cache eviction và compilation history.
5. Tăng cache size nếu cache thực sự thiếu chỗ.
6. Chỉ điều chỉnh compilation rate sau khi đã đo và xử lý nguyên nhân.

### 4.3. Theo dõi compilation và cache eviction

Dùng Nodes Stats API:

```http
GET /_nodes/stats/script
```

Các metric đáng chú ý:

| Metric | Ý nghĩa |
| --- | --- |
| **script.compilations** | Tổng số inline script compilations trên node. |
| **script.compilations_history** | Số compilation trong các khoảng lịch sử gần đây như 5m, 15m, 24h. |
| **script.cache_evictions** | Tổng số entry bị đẩy khỏi script cache. |
| **script.cache_evictions_history** | Số cache eviction trong các khoảng lịch sử gần đây. |
| **script.compilation_limit_triggered** | Số lần compilation limit được kích hoạt. |
| **script.contexts** | Thống kê compilation, eviction và limit theo từng context. |

Đọc xu hướng theo thời gian, không chỉ nhìn một giá trị tổng:

- Compilation tăng nhanh nhưng eviction thấp: có thể workload tạo nhiều script mới, hoặc cache đủ lớn nhưng source thay đổi liên tục.
- Eviction và compilation cùng tăng: cache có thể quá nhỏ so với tập script được dùng đồng thời.
- compilation_limit_triggered tăng: request đang chạm compilation rate limit.
- Một context có số liệu bất thường: tìm workload thuộc context đó thay vì tăng giới hạn cho toàn cluster ngay lập tức.

### 4.4. Giới hạn kích thước source

Tài liệu hiện hành nêu kích thước script mặc định bị giới hạn ở 65.535 bytes. Có thể tăng soft limit bằng **script.max_size_in_bytes**, nhưng script quá lớn thường khó kiểm thử, review và bảo trì.

Trước khi tăng giới hạn:

- Tách logic thành những phần nhỏ hơn nếu có thể.
- Loại bỏ code trùng lặp.
- Đưa dữ liệu cấu hình sang params.
- Cân nhắc tính trước dữ liệu hoặc dùng native script engine cho trường hợp chuyên biệt.

Đừng nhầm **script.max_size_in_bytes** với **script.cache.max_size**: một setting giới hạn kích thước source, setting kia điều khiển số compiled entry được giữ trong cache.

## 5. Giới hạn chi phí thực thi

### 5.1. Compilation cache không làm script chạy miễn phí

Cache chỉ loại bỏ phần lớn chi phí compile lặp lại. Mỗi lần script được thực thi, Elasticsearch vẫn phải chạy logic trên dữ liệu của request.

Ví dụ script query kiểm tra điều kiện trên mỗi document ứng viên:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "electronics"
          }
        },
        {
          "script": {
            "script": {
              "lang": "painless",
              "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
              "params": {
                "min_price": 250
              }
            }
          }
        }
      ]
    }
  }
}
```

Điều kiện category giúp thu hẹp tập document trước khi đánh giá script. Script query vẫn là truy vấn tốn kém vì logic tùy chỉnh phải được đánh giá trên các document ứng viên.

### 5.2. search.allow_expensive_queries

Nếu **search.allow_expensive_queries** được đặt thành false, script query không được thực thi. Điều này giúp quản trị viên ngăn các loại truy vấn tốn kém trong cluster, nhưng có thể ảnh hưởng ứng dụng đang dựa vào script query.

Trước khi thay đổi setting:

- Kiểm kê các query và dashboard đang dùng script.
- Kiểm tra cả runtime fields, script sort, script score và các query tốn kém khác.
- Thử trong môi trường staging.
- Cung cấp đường thay thế bằng field được index hoặc query có cấu trúc khi cần.

Setting này không phải giới hạn CPU cho từng script. Nó là một chính sách cho phép/chặn một số loại truy vấn.

### 5.3. Dùng doc values thay vì đọc _source khi phù hợp

Trong search, aggregation và sort contexts, doc thường đọc field qua doc values. Đây là cách truy cập hiệu quả cho field đã được mapping phù hợp:

```text
doc['price'].value
```

Một số context cho phép truy cập _source, nhưng đọc toàn bộ JSON source có thể tốn chi phí hơn việc lấy một field từ doc values. Hãy chọn API dữ liệu đúng với context và chỉ đọc field cần thiết.

Kiểm tra field có giá trị trước khi truy cập:

```text
if (doc['price'].size() == 0) {
  return false;
}
return doc['price'].value >= params.min_price;
```

Trong runtime field context, phải dùng emit(...) để phát giá trị; không dùng return theo kiểu script query.

### 5.4. Runtime field và materialized field

Runtime field tính giá trị khi query cần đến field. Nó hữu ích để thử schema, bổ sung logic tạm thời hoặc tránh reindex trong giai đoạn khám phá.

Nhưng nếu một công thức được dùng thường xuyên trong filter, sort hoặc aggregation trên tập dữ liệu lớn, tính trước giá trị lúc ingest và index thành field thật có thể nhanh hơn. Đổi lại, ingest sẽ tốn thêm CPU và dung lượng.

| Cách làm | Chi phí chính | Khi phù hợp |
| --- | --- | --- |
| Runtime field | Tính lại khi query cần field | Thử nghiệm, logic thay đổi, tần suất query thấp |
| Script query | Chạy logic trên document ứng viên | Điều kiện đặc thù, tập ứng viên nhỏ |
| Ingest script + indexed field | Tính lúc ghi, lưu kết quả | Công thức ổn định và được query thường xuyên |

Ví dụ tính total_score từ hai field ở ingest giúp search sort trực tiếp trên field đã index, thay vì chạy script sort trên mỗi query. Nếu nguồn dữ liệu thay đổi, phải cập nhật lại giá trị dẫn xuất để tránh stale data.

### 5.5. Regular expression trong Painless

Regular expression có thể tiêu tốn nhiều CPU và stack depth, đặc biệt với pattern phức tạp hoặc input dài. Elasticsearch có regex circuit breaker riêng.

Setting **script.painless.regex.enabled**:

| Giá trị | Hành vi |
| --- | --- |
| **limited** (mặc định) | Cho phép regex nhưng giới hạn độ phức tạp bằng **script.painless.regex.limit-factor**. |
| **true** | Cho phép regex không giới hạn độ phức tạp; vô hiệu regex circuit breaker. |
| **false** | Tắt regex trong Painless. |

**script.painless.regex.limit-factor** giới hạn số ký tự mà regex được phép xem xét, dựa trên độ dài input nhân với factor cấu hình. Chỉ có tác dụng khi regex setting là limited.

Ví dụ cấu hình an toàn:

```yaml
script.painless.regex.enabled: limited
```

Không bật true chỉ để một pattern phức tạp chạy qua. Ưu tiên pattern đơn giản, giới hạn độ dài input và xử lý chuỗi bằng thao tác thông thường nếu regex không thực sự cần thiết.

## 6. Painless context và sandbox

### 6.1. Context quyết định script được làm gì

Painless không có một bộ biến và API giống nhau ở mọi nơi. Mỗi context xác định:

- Biến đầu vào như doc, ctx, _source, params.
- Các class/method được phép gọi.
- Kiểu dữ liệu mà script phải trả về hoặc phát ra.
- Quyền đọc hoặc sửa document.

Một số context thường gặp:

| Context | Mục đích | Biến/đầu ra thường gặp |
| --- | --- | --- |
| Score | Tính điểm tìm kiếm | doc, params, trả score dạng số |
| Filter | Điều kiện match tùy chỉnh | doc, params, trả boolean |
| Sort | Giá trị sort động | doc, params, trả giá trị phù hợp |
| Field/runtime field | Tạo giá trị field lúc query | doc, params, gọi emit(...) |
| Ingest | Biến đổi document trước index | ctx, params, sửa ctx |
| Update | Cập nhật document | ctx, params, sửa ctx |
| Reindex | Chuyển đổi document khi reindex | ctx, params |
| Aggregation | Tính toán trong aggregation | Biến phụ thuộc aggregation context |

Không copy script từ ingest sang runtime field mà chỉ thay tên field. Ingest thường thao tác trên ctx; search context thường đọc doc values; runtime field cần emit.

### 6.2. Painless sandbox và allowlist

Painless được thiết kế để chạy trong sandbox với fine-grained allowlists. Chỉ các class, method và thao tác được phê duyệt mới có thể dùng. Script không được truy cập tùy ý file system, network hoặc tài nguyên hệ điều hành để chạy lệnh bên ngoài.

Đây là lớp bảo vệ ở runtime, nhưng không thay thế phân quyền Elasticsearch. Người dùng vẫn phải được kiểm soát quyền tạo stored script, gửi inline script, truy vấn index và sử dụng context tương ứng.

### 6.3. Giới hạn script type

Elasticsearch hỗ trợ hai loại script:

- **inline**: source được gửi trực tiếp trong request.
- **stored**: source được lưu trong cluster và gọi bằng ID.

Setting **script.allowed_types** có thể giới hạn loại được phép:

| Giá trị | Ý nghĩa |
| --- | --- |
| **inline** | Chỉ cho phép inline scripts. |
| **stored** | Chỉ cho phép stored scripts. |
| **none** | Không cho phép script type nào. |

Mặc định Elasticsearch cho phép cả inline và stored. Một số tính năng Kibana cần inline scripts; không đặt stored hoặc none nếu chưa kiểm tra tác động đến Kibana và các ứng dụng hiện có.

Ví dụ cấu hình chỉ cho phép stored scripts:

```yaml
script.allowed_types: stored
```

Đây là chính sách mẫu cho deployment đã chuẩn hóa toàn bộ script thành stored scripts. Hãy xác nhận mọi client cần thiết trước khi áp dụng.

### 6.4. Giới hạn context

**script.allowed_contexts** cho phép chỉ định những context được chạy. Mặc định mọi context đều được phép. Ví dụ chỉ cho phép score và update:

```yaml
script.allowed_contexts: score, update
```

Có thể đặt none để chặn tất cả context, nhưng khi đó các tính năng cần script sẽ không hoạt động. Danh sách context hợp lệ và tên context cần được kiểm tra theo version Elasticsearch đang chạy.

### 6.5. Giới hạn scripted metric aggregation

Scripted metric aggregation có thể chạy logic nặng và xử lý nhiều trạng thái trung gian. Elasticsearch hỗ trợ allowlist riêng:

```yaml
search.aggs.only_allowed_metric_scripts: true
search.aggs.allowed_inline_metric_scripts: []
search.aggs.allowed_stored_metric_scripts:
  - approved-metric-v1
  - approved-metric-v2
```

Ví dụ trên chỉ cho phép hai stored scripts được duyệt trong scripted metric aggregation và không cho inline metric scripts. Đây là chính sách cấu hình, không phải REST API body. Hãy xác minh tên script và danh sách được phép trước khi triển khai.

## 7. Bảo mật script trong ứng dụng

### 7.1. Nguyên tắc least privilege

- Chỉ cấp quyền tạo/cập nhật/xóa stored scripts cho service account hoặc nhóm quản trị cần thiết.
- Giới hạn user/API key chạy script trong index và context cần dùng.
- Không cấp quyền ghi script cho tài khoản chỉ cần search.
- Kiểm soát ai có thể cập nhật script ID đang được production sử dụng.
- Theo dõi thay đổi script như thay đổi mã nguồn: review, version, audit và rollback.

### 7.2. Không đưa dữ liệu người dùng vào source

Source script phải là logic được kiểm soát. Dữ liệu thay đổi theo request phải nằm trong params.

Không dùng chuỗi input để ghép thành biểu thức Painless. Cách đó tạo source mới, tăng compilation và có nguy cơ injection. Parameter hóa cũng giúp tách rõ logic ứng dụng khỏi dữ liệu.

### 7.3. Validate parameters

Ngay cả khi source an toàn, parameter vẫn có thể làm query quá rộng hoặc tốn tài nguyên:

- Giới hạn threshold, multiplier và số lượng phần tử đầu vào.
- Kiểm tra kiểu số, tránh NaN/Infinity và giá trị ngoài range.
- Giới hạn chuỗi đầu vào nếu script dùng regex hoặc xử lý text.
- Không cho client tùy ý chọn field name, context hoặc stored script ID nếu chưa kiểm tra quyền.
- Không để client cung cấp script source trong API công khai.

### 7.4. Không xem stored script là mã đáng tin tuyệt đối

Stored script giúp quản lý source tập trung, nhưng nội dung của nó vẫn là mã sẽ chạy trong cluster. Chỉ người có quyền phù hợp mới được cập nhật. Cần review source, test hiệu năng, kiểm tra context và theo dõi version.

Painless sandbox giới hạn những thao tác mà script có thể thực hiện; nó không ngăn một script hợp lệ nhưng viết kém làm tiêu tốn CPU trên hàng triệu document.

## 8. Thực hành REST API: cache, parameters, stored scripts và runtime field

Bài lab dùng index riêng **lab_scripting_runtime_007**. Chạy request HEAD trước; chỉ tạo index nếu tên chưa tồn tại. Nếu tên đã được dùng, chọn tên khác và thay nhất quán trong mọi request. Các thao tác tạo/xóa chỉ dành cho môi trường học tập.

### Bước 1 — Kiểm tra cluster và index

```http
GET /
GET /_nodes/stats/script
HEAD /lab_scripting_runtime_007
```

Ghi lại version Elasticsearch, số compilation, cache eviction và compilation limit trước khi chạy lab. Nếu index đã tồn tại, không ghi đè; chọn tên lab mới.

### Bước 2 — Tạo index và dữ liệu mẫu

Nếu index chưa tồn tại:

```http
PUT /lab_scripting_runtime_007
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "discount_rate": {
        "type": "double"
      },
      "active": {
        "type": "boolean"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
```

Index ba sản phẩm:

```http
PUT /lab_scripting_runtime_007/_doc/p-001?refresh=wait_for
{
  "name": "Keyboard",
  "category": "accessories",
  "price": 120,
  "discount_rate": 0.10,
  "active": true,
  "description": "Mechanical keyboard with compact layout."
}

PUT /lab_scripting_runtime_007/_doc/p-002?refresh=wait_for
{
  "name": "Monitor",
  "category": "display",
  "price": 320,
  "discount_rate": 0.15,
  "active": true,
  "description": "High resolution display for office work."
}

PUT /lab_scripting_runtime_007/_doc/p-003?refresh=wait_for
{
  "name": "Mouse",
  "category": "accessories",
  "price": 60,
  "discount_rate": 0.05,
  "active": false,
  "description": "Wireless mouse with ergonomic design."
}
```

### Bước 3 — Chạy cùng source với các params khác nhau

Request thứ nhất:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 100
        }
      }
    }
  }
}
```

Request thứ hai giữ nguyên source, chỉ đổi parameter:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 300
        }
      }
    }
  }
}
```

Hai request dùng cùng source nên có thể tái sử dụng compiled script. Kết quả khác nhau vì threshold khác nhau. So sánh với cách nối min_price trực tiếp vào source để hiểu vì sao source churn làm tăng compilation.

### Bước 4 — Tạo stored script

```http
PUT _scripts/lab-price-floor-007
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price"
  }
}
```

Dùng stored script:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "id": "lab-price-floor-007",
        "params": {
          "min_price": 200
        }
      }
    }
  }
}
```

Thử đổi parameter một lần nữa mà không cập nhật stored script. Source vẫn ổn định, còn logic có thể tái sử dụng từ nhiều client.

### Bước 5 — Tạo runtime field

Tính giá sau giảm giá mà không thay đổi mapping/index data:

```http
GET /lab_scripting_runtime_007/_search
{
  "runtime_mappings": {
    "effective_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['discount_rate'].size() != 0) { emit(doc['price'].value * (1.0 - doc['discount_rate'].value)); }"
      }
    }
  },
  "fields": [
    "effective_price"
  ],
  "query": {
    "range": {
      "effective_price": {
        "lte": 300
      }
    }
  }
}
```

Runtime field được tính khi query cần đến nó. Dùng cách này để thử logic và kiểm tra kết quả. Nếu công thức trở thành điều kiện filter/sort thường xuyên trên index lớn, cân nhắc tính trước effective_price trong ingest pipeline và index thành field thật.

### Bước 6 — Thử script processor với params

Tạo pipeline tính giá đã giảm:

```http
PUT _ingest/pipeline/lab-effective-price-007
{
  "description": "Calculate effective price during ingest",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.containsKey('price') && ctx.containsKey('discount_rate')) { ctx.effective_price = ctx.price * (1.0 - ctx.discount_rate); }",
        "params": {}
      }
    }
  ]
}
```

Mô phỏng pipeline:

```http
POST _ingest/pipeline/lab-effective-price-007/_simulate
{
  "docs": [
    {
      "_source": {
        "name": "Headset",
        "price": 200,
        "discount_rate": 0.20
      }
    }
  ]
}
```

Kết quả dự kiến có effective_price bằng 160. Script processor chạy trong ingest context và dùng ctx để đọc/sửa document.

### Bước 7 — Theo dõi cache sau khi chạy

```http
GET /_nodes/stats/script
```

So sánh compilations, cache_evictions, compilation_limit_triggered và các số liệu theo context với kết quả ở bước 1. Lab nhỏ có thể không tạo đủ tải để nhìn thấy thay đổi lớn; mục tiêu là biết vị trí metric và cách đọc.

### Bước 8 — Kiểm tra policy security

Đọc cấu hình trên các node hoặc kiểm tra deployment settings để xác nhận:

- script.allowed_types
- script.allowed_contexts
- script.painless.regex.enabled
- search.aggs.only_allowed_metric_scripts

Không thay đổi cấu hình production trong lab. Nếu thử policy, dùng cluster thử nghiệm và kiểm tra ảnh hưởng đến Kibana, ingest pipeline và ứng dụng.

### Bước 9 — Dọn lab

Chỉ xóa sau khi xác nhận đúng tài nguyên thực hành:

```http
DELETE /lab_scripting_runtime_007
DELETE _ingest/pipeline/lab-effective-price-007
DELETE _scripts/lab-price-floor-007
```

Không xóa stored scripts, pipeline hoặc index dùng chung của ứng dụng khác; không dùng wildcard và không xóa data directory/Docker volume.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Too many dynamic script compilations | Nhiều source khác nhau được compile trong thời gian ngắn | Parameter hóa, chuẩn hóa source và kiểm tra cache eviction trước khi tăng rate. |
| Compilation tăng liên tục | Source chứa giá trị động hoặc nhiều script variant | Chuyển giá trị sang params; gom logic dùng chung. |
| Cache eviction cao | Cache không đủ giữ các script được dùng đồng thời hoặc source churn | Đo số script hoạt động, tăng script.cache.max_size có kiểm soát. |
| Script thường xuyên compile lại | script.cache.expire quá ngắn hoặc node eviction | Kiểm tra expire, cache size và Nodes Stats. |
| Stored script vẫn có compilation | Node chưa có compiled entry hoặc source vừa cập nhật | Stored script không bỏ qua compile; theo dõi cache trên từng node. |
| Script query chậm | Script chạy trên nhiều document ứng viên | Thêm filter có thể tận dụng index, thu hẹp query và cân nhắc field tính trước. |
| Script query bị từ chối | search.allow_expensive_queries đang false | Xác nhận policy; thay bằng indexed field hoặc query phù hợp. |
| Không truy cập được doc/ctx | Dùng sai Painless context | Kiểm tra biến và kiểu trả về được context cung cấp. |
| Runtime field không trả kết quả | Quên gọi emit hoặc field không có giá trị | Kiểm tra doc[field].size() và gọi emit trong runtime field context. |
| Dynamic method/field hoặc allowlist error | Dùng class/method không được Painless cho phép | Chọn API trong allowlist và dùng biến/context được hỗ trợ. |
| Regex bị circuit breaker | Pattern hoặc input vượt complexity limit | Đơn giản hóa regex, giới hạn input, giữ setting limited. |
| Script source quá lớn | Source vượt soft size limit | Refactor, chia logic hoặc cân nhắc native script engine. |
| Kibana lỗi sau khi giới hạn script type | Inline scripts bị chặn | Kiểm tra tính năng Kibana; chỉ giới hạn loại script sau khi kiểm thử. |
| Scripted metric bị từ chối | Script không nằm trong allowlist metric | Cập nhật allowlist sau review hoặc dùng aggregation có sẵn. |

## 10. Checklist vận hành

### Cache và compilation

1. Source có ổn định giữa các request không?
2. Giá trị thay đổi đã được đưa vào params chưa?
3. Có thể dùng stored script để chia sẻ logic không?
4. script.cache.max_size có phù hợp với tập script hoạt động không?
5. script.cache.expire có đang làm entry hết hạn quá sớm không?
6. Compilation rate có bị chạm thường xuyên không?
7. Cache eviction và compilation history có được theo dõi theo node/context không?

### Runtime cost

1. Script có chạy trên tập document nhỏ nhất có thể không?
2. Có thể dùng doc values thay vì đọc toàn _source không?
3. Logic có thể tính trước lúc ingest và index thành field không?
4. Runtime field có được dùng ở workload query thường xuyên không?
5. Có vòng lặp lồng nhau, regex phức tạp hoặc thao tác chuỗi lớn không?
6. Query có bị chặn bởi search.allow_expensive_queries không?

### Security

1. Ai được tạo, cập nhật và xóa stored scripts?
2. Ai được gửi inline scripts?
3. script.allowed_types có phù hợp với Kibana và ứng dụng không?
4. script.allowed_contexts có giới hạn theo nhu cầu không?
5. Scripted metric aggregation có allowlist khi cần không?
6. Input có được truyền qua params và validate không?
7. Regex có giữ giới hạn limited không?
8. Thay đổi script có review, version và rollback không?

## 11. Bài tập củng cố

1. **Cache:** chạy nhiều request với source chứa threshold khác nhau, sau đó chuyển threshold sang params. So sánh compilation count.
2. **Stored script:** tạo stored script có parameter, gọi từ hai query khác nhau và giải thích vì sao source vẫn được tái sử dụng.
3. **Eviction:** thiết kế một workload có nhiều script source. Theo dõi cache eviction và compilation history; đề xuất cache size phù hợp.
4. **Compilation limit:** giải thích sự khác nhau giữa script.max_compilations_rate và chi phí execute script.
5. **Context:** viết cùng một logic trong filter context và runtime field context. Giải thích vì sao một script dùng return còn script kia dùng emit.
6. **Runtime vs indexed field:** tính effective_price bằng runtime field, sau đó chuyển sang ingest field. So sánh search cost và ingest cost.
7. **Regex:** tạo pattern đơn giản và pattern có thể gây backtracking lớn. Giữ regex ở limited và giải thích tác động của limit factor.
8. **Security:** cấu hình allowlist chỉ cho stored scripts và hai context cần thiết. Kiểm tra ứng dụng nào bị ảnh hưởng.
9. **Scripted metric:** tạo allowlist chỉ cho stored metric scripts đã duyệt và giải thích cách quản lý version.
10. **Incident review:** khi cluster báo Too many dynamic script compilations, lập quy trình điều tra từ Nodes Stats đến source code và thay đổi cấu hình.

**Tiêu chí hoàn thành:** người học giải thích được cache lifecycle, giữ source ổn định bằng params, xử lý compilation limit dựa trên metric, phân biệt compile cost với runtime cost, chọn đúng Painless context và thiết kế allowlist/security policy không làm hỏng các ứng dụng cần thiết.

## 12. Tài liệu tham khảo chính thức

- [Elastic — Scripts, caching, and search speed](https://www.elastic.co/docs/explore-analyze/scripting/scripts-search-speed)
- [Elastic — Use parameters in your script](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-use-parameters)
- [Elastic — Scripting and security in Painless](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-security)
- [Elastic — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts)
- [Elastic — Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Elastic — Nodes Stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic — Script processor](https://www.elastic.co/docs/reference/ingest-processor/script-processor)
- [Elastic — Store and retrieve scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-store-and-retrieve)
- [Elastic — Regular expressions in Painless](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-walkthrough-regular-expressions)
- [Elastic — Script query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-query)

Setting, default và tên context có thể thay đổi theo phiên bản Elasticsearch. Hãy xác nhận tài liệu đúng version, theo dõi metric trên từng node, benchmark workload thực tế và review chính sách script trước khi triển khai production.
