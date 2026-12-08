# Ánh xạ trường dữ liệu (mapping), template và các xung đột kiểu thuộc tính

Jaeger v2 có thể lưu trace vào Elasticsearch hoặc OpenSearch. Hai hệ thống này là cơ sở dữ liệu tìm kiếm có schema mapping: mỗi field được gán một kiểu dữ liệu như `keyword`, `text`, `long`, `double`, `boolean`, `date`, `object` hoặc `nested`. Mapping quyết định cách dữ liệu được lưu, lập chỉ mục, lọc, sắp xếp và tổng hợp. Nếu cùng một field nhận các kiểu dữ liệu không tương thích, thao tác ghi có thể thất bại hoặc truy vấn trên nhiều index có thể cho kết quả không nhất quán.

Jaeger tạo các index cho span và metadata liên quan, đồng thời dựa vào mapping/template tương ứng để truy vấn trace. Các thuộc tính OpenTelemetry có thể mang kiểu string, boolean, integer, floating-point, bytes, array hoặc map. Vì vậy, cần hiểu cách Jaeger biểu diễn tag, cách Elasticsearch/OpenSearch suy luận kiểu khi dynamic mapping hoạt động, và cách index template được áp dụng khi index mới được tạo.

## 1. Mapping là gì và ảnh hưởng đến Jaeger ra sao?

Mapping là định nghĩa schema của một index. Nó cho Elasticsearch/OpenSearch biết field nào là chuỗi cần so khớp chính xác, field nào là số để so sánh, field nào là thời gian, và field nào là cấu trúc lồng nhau.

| Kiểu mapping | Mục đích thường dùng | Ví dụ |
|---|---|---|
| `keyword` | Chuỗi cần lọc chính xác, nhóm hoặc aggregation | `serviceName`, `operationName`, `traceID` |
| `text` | Văn bản cần phân tích token để tìm kiếm toàn văn | Mô tả hoặc nội dung log dài |
| `long` / `integer` | Số nguyên | Timestamp dạng epoch, status code, số lượng |
| `double` / `float` | Số thực | Giá trị đo hoặc duration đã chuyển đổi sang đơn vị số |
| `boolean` | Giá trị đúng/sai | Cờ bật/tắt hoặc thuộc tính boolean |
| `date` | Thời điểm | Timestamp được lưu theo định dạng date/epoch đã khai báo |
| `object` | Đối tượng JSON lồng nhau | Resource hoặc metadata dạng object |
| `nested` | Mảng object cần giữ quan hệ giữa các field trong cùng một phần tử | Danh sách tag hoặc event có key/type/value |

Mapping ảnh hưởng trực tiếp đến Search. Ví dụ, service name cần lọc chính xác thường phù hợp với `keyword`; nếu chỉ có `text`, truy vấn có thể bị phân tích token và không hoạt động như mong đợi. Timestamp cần mapping nhất quán để truy vấn theo thời gian; duration cần kiểu số để lọc theo ngưỡng hoặc tổng hợp. Một mapping sai có thể khiến trace đã được ghi nhưng không thể tìm kiếm hoặc phân tích đúng.

## 2. Các trường cốt lõi trong document span của Jaeger

Schema cụ thể phụ thuộc Jaeger release và storage plugin, nhưng document span của Jaeger Elasticsearch/OpenSearch thường có các trường cốt lõi tương tự sau:

| Field | Vai trò | Kiểu mapping thường dùng |
|---|---|---|
| `traceID` | Định danh trace | `keyword` |
| `spanID` | Định danh span | `keyword` |
| `operationName` | Tên operation của span | `keyword` |
| `startTime` | Thời điểm bắt đầu theo epoch microseconds | `long` |
| `startTimeMillis` | Thời điểm bắt đầu theo epoch milliseconds, phục vụ truy vấn thời gian | `date` với format phù hợp |
| `duration` | Thời lượng span, thường theo microseconds | `long` |
| `process.serviceName` | Tên service tạo span | `keyword` |
| `references` | Quan hệ với span/trace khác | Thường là `nested` hoặc cấu trúc được plugin định nghĩa |
| `tags` | Thuộc tính gắn với span | `nested` trong schema Jaeger truyền thống |
| `logs` | Các event/log gắn với span | Cấu trúc lồng nhau, thường dùng `nested` cho fields |

Bảng này mô tả các field thường gặp trong schema Jaeger, không phải cam kết rằng mọi release hoặc backend plugin đều dùng chính xác cùng tên và kiểu. Trước khi viết template tùy chỉnh, lấy mapping thực tế từ index được Jaeger tạo và đối chiếu sample mapping của đúng phiên bản. Không tự thay mapping cốt lõi bằng một schema tự thiết kế rồi kỳ vọng Jaeger Query vẫn tương thích.

Ví dụ đọc mapping hiện tại:

```http
GET /jaeger-span-*/_mapping
```

Nếu tên index đã được đổi bằng `index_prefix`, thay `jaeger-span-*` bằng pattern thực tế. Trong cluster có nhiều index cũ/mới, đọc mapping trên wildcard giúp phát hiện cùng field nhưng khác kiểu giữa các index.

## 3. Vì sao tag của Jaeger cần kiểu dữ liệu rõ ràng?

OpenTelemetry attribute có thể là string, boolean, integer hoặc double. Nếu tất cả giá trị bị ép thành một chuỗi chung, truy vấn số và boolean sẽ khó chính xác. Schema Jaeger truyền thống biểu diễn tag theo cấu trúc có key, type và các trường value tương ứng với kiểu dữ liệu.

Một phần mapping minh họa cho tag dạng nested:

```json
{
  "tags": {
    "type": "nested",
    "properties": {
      "key": { "type": "keyword" },
      "type": { "type": "keyword" },
      "value": { "type": "keyword", "ignore_above": 256 },
      "value_bool": { "type": "boolean" },
      "value_long": { "type": "long" },
      "value_double": { "type": "double" },
      "value_binary": { "type": "binary" }
    }
  }
}
```

Đây là ví dụ giải thích cách tách giá trị theo kiểu, không thay thế mapping template chính thức của Jaeger release đang chạy. Khi `tags` là `nested`, điều kiện tìm kiếm có thể ràng buộc `key` và `value` trong cùng một phần tử tag. Nếu đổi `nested` thành `object`, truy vấn trên các mảng tag có thể ghép nhầm key của phần tử này với value của phần tử khác.

Ví dụ một span có hai tag:

```json
{
  "tags": [
    { "key": "http.status_code", "type": "int64", "value_long": 503 },
    { "key": "http.route", "type": "string", "value": "/orders/{id}" }
  ]
}
```

Tag status code là số nguyên; route là chuỗi. Cấu trúc typed value cho phép lưu hai loại dữ liệu mà không yêu cầu một field value duy nhất đổi kiểu giữa các document. Cách biểu diễn thực tế có thể khác theo Jaeger version và storage implementation; luôn ưu tiên mapping đi kèm Jaeger.

## 4. Dynamic mapping và xung đột kiểu thuộc tính

Khi index nhận một field chưa có mapping, Elasticsearch/OpenSearch có thể tự suy luận kiểu từ giá trị đầu tiên. Cơ chế này gọi là dynamic mapping. Nó tiện cho dữ liệu linh hoạt nhưng nguy hiểm nếu cùng một field được gửi với nhiều kiểu.

Ví dụ, document đầu tiên gửi:

```json
{ "http.status_code": 503 }
```

Engine có thể tạo mapping `long`. Một document sau gửi:

```json
{ "http.status_code": "503" }
```

Field đã được định nghĩa là số nên chuỗi có thể không parse được, dẫn đến lỗi kiểu `mapper_parsing_exception`. Nếu giá trị đầu tiên là chuỗi, mapping có thể thành `keyword`, rồi document số sau đó không còn được xử lý như field số đúng nghĩa.

Các tình huống xung đột phổ biến:

| Giá trị đầu tiên | Giá trị đến sau | Rủi ro |
|---|---|---|
| `42` | `"42"` | `long` và `keyword` không tương thích |
| `true` | `"true"` | `boolean` và `keyword` |
| `2026-12-08T10:00:00Z` | `"unknown"` | `date` không parse được chuỗi tùy ý |
| `{ "region": "ap-southeast-1" }` | `"ap-southeast-1"` | `object` và scalar string |
| Mảng object | Object đơn hoặc scalar | Cấu trúc object/nested không còn đồng nhất |
| `nested` | `object` | Mapping không thể đổi trực tiếp giữa hai kiểu |

Mapping được tạo từ document đầu tiên có thể ảnh hưởng tất cả document tiếp theo trong cùng index. Thứ tự ingest vì vậy có thể khiến lỗi chỉ xuất hiện sau khi một service hoặc phiên bản ứng dụng mới bắt đầu gửi dữ liệu.

## 5. Xung đột do cùng tên attribute mang nhiều ý nghĩa

Một nguyên nhân sâu xa là nhiều nhóm phát triển tái sử dụng cùng tên attribute nhưng không thống nhất kiểu và ngữ nghĩa. Ví dụ:

- Service A gửi `tenant.id` là số nguyên `123`.
- Service B gửi `tenant.id` là chuỗi `"acme-123"`.
- Service C gửi `tenant.id` là object chứa `id` và `region`.

Tên giống nhau nhưng ý nghĩa và kiểu khác nhau khiến schema không thể ổn định. Cần quy ước attribute ở cấp tổ chức:

1. Xác định tên field, ý nghĩa, kiểu dữ liệu và đơn vị đo.
2. Dùng cùng kiểu ở tất cả service và ngôn ngữ lập trình.
3. Nếu ý nghĩa khác nhau, dùng tên riêng thay vì tái sử dụng một key.
4. Chuẩn hóa dữ liệu tại instrumentation hoặc Collector trước khi export nếu cần.
5. Đặt mapping tường minh cho field quan trọng trước khi index đầu tiên được tạo.

Ví dụ quy ước:

| Attribute | Kiểu chuẩn | Ví dụ hợp lệ |
|---|---|---|
| `tenant.id` | `string` | `"acme-123"` |
| `http.response.status_code` | integer | `503` |
| `deployment.environment.name` | `string` | `"production"` |
| `retry.count` | integer | `2` |
| `feature.enabled` | boolean | `true` |
| `queue.wait_ms` | number | `17.5` |

Không nên gửi số dưới dạng chuỗi chỉ vì một service cũ đang làm như vậy. Hãy sửa nguồn phát hoặc chuẩn hóa có chủ đích, vì truy vấn số, range filter và aggregation cần kiểu số thực sự.

## 6. Index template kiểm soát mapping trước khi index được tạo

Index template là mẫu cấu hình được áp dụng khi Elasticsearch/OpenSearch tạo index mới khớp với pattern. Template có thể định nghĩa settings, mappings và aliases. Với Jaeger, template đảm bảo các index span/service/dependency được tạo với mapping mà Jaeger Query mong đợi.

Jaeger storage thường sử dụng các index theo loại dữ liệu và thời gian, ví dụ `jaeger-span-*`, `jaeger-service-*` và `jaeger-dependencies-*`. Prefix và pattern thực tế có thể thay đổi theo cấu hình storage. Template cần khớp với pattern do Jaeger tạo.

Kiểm tra template trên cluster:

```http
GET /_index_template
GET /_template
```

Elasticsearch/OpenSearch phiên bản mới có composable index templates qua API `/_index_template`; API `/_template` là dạng legacy và vẫn có thể cần cho các phiên bản/cấu hình cũ. Không giả định mọi phiên bản OpenSearch và Elasticsearch có cùng khả năng hoặc cùng thứ tự ưu tiên template. Xác minh API mà cluster đang hỗ trợ.

Template phải được cài trước khi index đầu tiên được tạo. Khi index đã tồn tại, thay template không tự sửa mapping của index cũ. Đây là nguyên nhân phổ biến khiến người vận hành đã sửa template nhưng lỗi type conflict vẫn tiếp tục xảy ra trên index hiện hữu.

## 7. Cấu trúc composable template và component template

Trong composable templates, một index template có thể kết hợp nhiều component template. Cách này cho phép tách phần mapping chung, settings và mapping riêng cho Jaeger. Ví dụ minh họa một component template cho custom attributes:

```json
PUT /_component_template/jaeger-custom-attributes
{
  "template": {
    "mappings": {
      "properties": {
        "deployment.environment.name": { "type": "keyword" },
        "http.response.status_code": { "type": "long" },
        "retry.count": { "type": "long" }
      }
    }
  }
}
```

Một index template có thể tham chiếu component template qua `composed_of`:

```json
PUT /_index_template/jaeger-span-custom
{
  "index_patterns": ["jaeger-span-*"],
  "priority": 300,
  "composed_of": [
    "jaeger-base-mappings",
    "jaeger-custom-attributes"
  ],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1
    }
  }
}
```

Đây là ví dụ về cơ chế composable template, không phải template hoàn chỉnh có thể thay trực tiếp template Jaeger. Tên `jaeger-base-mappings` chỉ là placeholder cho component template chứa mapping gốc của đúng Jaeger release. Phải giữ toàn bộ field và cấu trúc mà Jaeger storage/query cần.

Đặc biệt, nếu có nhiều composable index template cùng khớp `jaeger-span-*`, template có priority cao nhất được chọn. Tạo template mới với priority cao hơn nhưng thiếu Jaeger base mappings có thể làm mất mapping cốt lõi. Trước khi áp dụng, kiểm tra template nào sẽ thắng và cấu hình `composed_of` có đầy đủ mapping cần thiết.

Với legacy templates, nhiều template có thể cùng áp dụng và mapping được hợp nhất theo quy tắc của engine. Tránh tạo template legacy xung đột hoặc dựa vào thứ tự ngầm định mà chưa kiểm tra kết quả thực tế.

## 8. Mapping tường minh cho custom attributes

Nếu muốn truy vấn các attribute nghiệp vụ thường xuyên, cần chọn một schema nhất quán. Ví dụ, một hệ thống có `deployment.environment.name`, `http.response.status_code` và `retry.count` có thể cần các kiểu `keyword`, `long`, `long`.

Một mapping tường minh có thể khai báo:

```json
{
  "properties": {
    "deployment": {
      "properties": {
        "environment": {
          "properties": {
            "name": { "type": "keyword" }
          }
        }
      }
    },
    "http": {
      "properties": {
        "response": {
          "properties": {
            "status_code": { "type": "long" }
          }
        }
      }
    },
    "retry": {
      "properties": {
        "count": { "type": "long" }
      }
    }
  }
}
```

Đoạn mapping này chỉ phù hợp nếu các attribute được lưu thành field top-level theo cấu trúc object như ví dụ. Trong schema Jaeger truyền thống, span attributes thường nằm bên trong mảng `tags` dạng nested với key/type/value. Nếu storage plugin không flatten attribute thành field riêng, mapping top-level trên không tự tạo ra cách Search tag mới. Hãy xác nhận chế độ lưu tag của Jaeger release và storage plugin trước khi thêm custom mapping.

Không nên bật dynamic mapping không giới hạn cho mọi attribute có cardinality cao. User ID, request ID, session ID hoặc URL chứa ID động có thể tạo rất nhiều term và làm tăng kích thước index. Chỉ đưa field vào mapping riêng khi có nhu cầu truy vấn rõ ràng, đồng thời đánh giá cardinality và chính sách dữ liệu.

## 9. Dynamic templates và giới hạn của việc tự suy luận

Dynamic templates cho phép áp dụng quy tắc mapping cho field mới dựa trên tên, path hoặc kiểu dữ liệu được phát hiện. Ví dụ, có thể yêu cầu các field mới dưới một namespace custom được ánh xạ thành `keyword`:

```json
{
  "dynamic_templates": [
    {
      "custom_labels_as_keyword": {
        "path_match": "custom_labels.*",
        "mapping": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  ]
}
```

Quy tắc trên phù hợp với label chuỗi có cardinality được kiểm soát. Không áp dụng nó cho mọi field tùy ý: field vốn là số hoặc boolean sẽ bị biến thành chuỗi và mất khả năng truy vấn số học. Dynamic template cũng không thể đổi kiểu một field đã được mapping trong index hiện có.

Một chiến lược an toàn là:

- Mapping tường minh cho các field cốt lõi và attribute nghiệp vụ quan trọng.
- Dynamic template giới hạn theo namespace có quy ước rõ ràng.
- `dynamic: false` cho object chứa dữ liệu tùy biến không cần lập chỉ mục, nếu schema và plugin cho phép.
- Hạn chế dynamic mapping tự do ở những nơi user/service có thể gửi key tùy ý.

Không đặt `dynamic: strict` một cách tùy tiện lên toàn bộ document Jaeger. Jaeger có thể bổ sung field trong release mới hoặc plugin có metadata riêng; strict mapping quá rộng có thể khiến document hợp lệ bị từ chối. Nếu dùng strict, giới hạn nó vào object custom do nhóm kiểm soát và đã kiểm thử.

## 10. Truy vấn kiểm tra mapping và phát hiện type conflict

Một số API hữu ích:

```http
# Xem mapping của các index span
GET /jaeger-span-*/_mapping

# Xem index và dung lượng
GET /_cat/indices/jaeger-*?v

# Xem template composable
GET /_index_template

# Xem legacy templates
GET /_template

# Kiểm tra field capabilities trên nhiều index
GET /jaeger-span-*/_field_caps?fields=tags.*,process.*,startTime*,duration
```

`_field_caps` giúp so sánh kiểu field trên nhiều index và cho biết field có searchable/aggregatable hay không. Nếu một field cùng tên có nhiều kiểu ở các index, kết quả có thể liệt kê nhiều type. Đây là dấu hiệu cần điều tra trước khi chạy query trên wildcard.

Khi gặp lỗi ghi, đọc response bulk item và log Jaeger exporter. Một bulk request có thể chứa nhiều document; một số item thành công trong khi item khác thất bại. Tìm các lỗi như `mapper_parsing_exception`, `failed to parse field`, `object mapping for [...] tried to parse field as object, but found a concrete value` hoặc lỗi xung đột kiểu tương tự. Không kết luận toàn bộ batch bị mất chỉ từ một item error; kiểm tra số item thành công/thất bại và retry behavior của exporter.

## 11. Sửa mapping đã sai trong index hiện hữu

Elasticsearch/OpenSearch không cho phép đổi trực tiếp kiểu một field đã được tạo mapping từ `long` sang `keyword`, từ `object` sang `nested`, hoặc ngược lại trong cùng index. Thêm template mới chỉ ảnh hưởng index tạo sau đó; nó không sửa mapping cũ.

Quy trình xử lý an toàn:

1. Xác định index nào có mapping sai bằng `_mapping` và `_field_caps`.
2. Xác định dữ liệu nào cần giữ, thời gian retention và ảnh hưởng đến Jaeger Search.
3. Thiết kế mapping đúng cho index mới, bao gồm toàn bộ field Jaeger yêu cầu.
4. Cập nhật template theo cách được Jaeger release hỗ trợ và kiểm tra template hiệu lực.
5. Tạo index mới hoặc chờ Jaeger tạo index theo rollover/time-based naming với template mới.
6. Nếu cần giữ dữ liệu cũ, dùng `_reindex` hoặc quy trình chuyển đổi phù hợp; chuyển kiểu dữ liệu cần script/transform rõ ràng và phải xử lý document không parse được.
7. Kiểm tra document count, mapping, Search, trace detail và các truy vấn Jaeger Query trên index mới.
8. Chuyển alias/prefix hoặc cấu hình đọc/ghi theo quy trình của backend và Jaeger version.
9. Chỉ xóa index cũ sau khi xác nhận dữ liệu đã được chuyển, backup có thể phục hồi và thời hạn lưu trữ cho phép.

Không xóa index Jaeger để “làm mới mapping” nếu chưa có backup và chưa chấp nhận mất trace. Jaeger có thể tạo index mới nhưng dữ liệu lịch sử sẽ mất nếu index cũ bị xóa. Cũng không reindex trực tiếp vào index đang được Jaeger ghi mà chưa có kế hoạch xử lý write alias, ingestion và consistency.

### Chuyển đổi giá trị sai kiểu

Giả sử field custom `retry.count` đã bị tạo thành `keyword` nhưng cần là `long`. Có thể tạo index mới với mapping số, sau đó dùng reindex script để chuyển chuỗi số hợp lệ thành số. Các giá trị như `"unknown"` không chuyển được phải được xử lý riêng: bỏ field, chuyển sang field khác hoặc đưa vào dead-letter/biên bản lỗi theo chính sách dữ liệu. Không ép mọi giá trị thành 0 vì sẽ làm sai ý nghĩa telemetry.

## 12. Tránh xung đột giữa Elasticsearch và OpenSearch

Elasticsearch và OpenSearch chia sẻ nhiều khái niệm mapping/template nhưng không nên mặc định mọi API và tính năng tương thích hoàn toàn. Khác biệt phụ thuộc phiên bản, fork, API legacy/composable template và plugin storage.

Khi hỗ trợ cả hai backend:

- Dùng mapping và template do đúng Jaeger release cung cấp cho backend tương ứng.
- Kiểm tra API `/_index_template`, `/_component_template` và `/_template` trên phiên bản cluster thực tế.
- Không dùng một template Elasticsearch mới trên OpenSearch cũ mà chưa thử nghiệm.
- Xác minh analyzer, date format, nested query, dynamic template và field capabilities.
- Chạy smoke test ingest/search trên từng backend, không suy ra kết quả từ backend còn lại.
- Giữ cùng quy ước kiểu attribute ở instrumentation để giảm khác biệt mapping giữa các cluster.

Nếu dùng index template tự quản lý, ghi lại phiên bản Jaeger, backend, template version và ngày áp dụng. Khi nâng cấp Jaeger hoặc backend, so sánh template mới với template hiện hành trước khi rollout.

## 13. Những lỗi mapping thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `mapper_parsing_exception` khi ghi span | Field nhận giá trị khác kiểu đã mapping | Xem field và giá trị gây lỗi; chuẩn hóa nguồn hoặc tạo index mới với mapping đúng |
| Search theo tag không trả kết quả | Tag nằm trong nested structure hoặc kiểu/value không khớp query | Kiểm tra mapping tag và cách Jaeger Query tạo nested query |
| Một số index query được, index khác lỗi | Cùng field có mapping khác nhau giữa index theo ngày | Dùng `_field_caps`, đồng bộ template và xử lý index cũ |
| Template mới không thay đổi mapping | Index đã tồn tại trước khi template được cập nhật | Tạo index mới/reindex; template không sửa index cũ |
| Document bị từ chối sau khi bật `dynamic: strict` | Jaeger hoặc plugin gửi field chưa được khai báo | Thu hẹp strict mapping, bổ sung field tương thích hoặc dùng template Jaeger gốc |
| Field có type `text` và không aggregation được | Dynamic mapping đã chọn text thay vì keyword | Dùng subfield keyword hoặc mapping mới; kiểm tra query Jaeger có dùng field đó không |
| Query wildcard báo type conflict | Các index cùng wildcard có field cùng tên nhưng kiểu khác nhau | Chuẩn hóa mapping qua index template và chuyển đổi index cũ |
| Dữ liệu mới bị drop nhưng log chỉ báo một phần bulk error | Một số item trong bulk thất bại | Đếm item success/failure, xem retry và kiểm tra exporter/backend logs |
| Index phình to do custom attributes | Dynamic field cardinality cao hoặc quá nhiều key tùy ý | Chuẩn hóa attributes, giới hạn field được lập chỉ mục và dùng namespace kiểm soát |

## 14. Quy trình thiết kế mapping/template cho Jaeger

Một quy trình có thể lặp lại:

1. Chốt Jaeger version và backend Elasticsearch/OpenSearch version.
2. Lấy mapping/template gốc do Jaeger release cung cấp.
3. Kiểm kê các attribute thực tế được ứng dụng gửi, bao gồm tên và kiểu dữ liệu.
4. Xác định field cốt lõi, field cần query/aggregation và field không cần lập chỉ mục.
5. Chuẩn hóa schema attribute giữa các service và ngôn ngữ.
6. Thêm custom mapping bằng cơ chế template tương thích, giữ nguyên Jaeger base mapping.
7. Cài template trước khi tạo index mới và xác minh template có priority/compose đúng.
8. Gửi test span có đủ kiểu string, integer, double và boolean; kiểm tra document cùng Search.
9. Dùng `_field_caps` kiểm tra tính nhất quán giữa các index sau rollover.
10. Theo dõi bulk item errors và mapping exceptions sau khi rollout.

## 15. Bài thực hành: tái hiện và sửa xung đột kiểu

Thực hiện trong cluster Elasticsearch/OpenSearch thử nghiệm, không dùng index production:

1. Tạo một index test với mapping field `retry.count` là `long`.
2. Index document có `retry.count: 3` và xác nhận thành công.
3. Thử index document có `retry.count: "three"`; quan sát lỗi parse/mapping.
4. Gọi `_mapping` và `_field_caps` để xác nhận field hiện là `long`.
5. Tạo template cho index mới với kiểu dữ liệu đã thống nhất.
6. Tạo index mới, gửi document hợp lệ và kiểm tra mapping.
7. Nếu cần chuyển dữ liệu cũ, dùng `_reindex` trên index thử nghiệm và xử lý giá trị không chuyển đổi được.
8. Kiểm tra query range trên `retry.count` và aggregation để xác nhận kiểu số hoạt động.
9. Lặp lại với một trường hợp object/scalar hoặc date/string để hiểu các dạng xung đột khác.

Kết quả đạt yêu cầu khi giải thích được dynamic mapping đã chọn kiểu từ dữ liệu đầu tiên, tại sao field type không đổi trực tiếp trong index hiện hữu, và cách template áp dụng cho index mới. Người học cũng cần xác định được cách phát hiện mapping khác nhau giữa nhiều index bằng `_field_caps`.

## 16. Checklist trước khi áp dụng mapping/template

- [ ] Đã xác định Jaeger release và phiên bản Elasticsearch/OpenSearch.
- [ ] Đã lưu mapping/template gốc của Jaeger.
- [ ] Field cốt lõi của trace, service, operation, timestamp và duration được giữ nguyên.
- [ ] `tags`/`logs.fields` giữ đúng nested semantics mà storage/query yêu cầu.
- [ ] Custom attribute có tên, kiểu và ý nghĩa thống nhất giữa service.
- [ ] Không dựa vào dynamic mapping cho field quan trọng hoặc field có kiểu không ổn định.
- [ ] Dynamic templates chỉ áp dụng cho namespace có quy ước rõ ràng.
- [ ] Composable template có priority và `composed_of` đúng; không vô tình thay template Jaeger.
- [ ] Template được áp dụng trước khi index mới được tạo.
- [ ] Đã kiểm tra mapping và field capabilities trên tất cả index liên quan.
- [ ] Đã có kế hoạch reindex/rollover và backup nếu index cũ có mapping sai.
- [ ] Đã kiểm tra bulk item errors và Jaeger Query sau khi thay đổi.
- [ ] Không xóa index lịch sử trước khi xác nhận backup và migration.

Mapping và index template là nền tảng để Jaeger Search hoạt động ổn định trên Elasticsearch/OpenSearch. Hãy giữ mapping gốc do Jaeger release cung cấp, chuẩn hóa kiểu custom attributes, cài template trước khi index mới được tạo và theo dõi type conflict ở từng bulk item. Khi mapping đã sai trong index hiện hữu, cần tạo index mới và chuyển dữ liệu theo quy trình có kiểm chứng; sửa template đơn thuần không thể thay đổi kiểu field cũ.

## Tài liệu tham khảo

- [Jaeger - Elasticsearch storage](https://www.jaegertracing.io/docs/latest/storage/elasticsearch/)
- [Jaeger - OpenSearch storage](https://www.jaegertracing.io/docs/latest/storage/opensearch/)
- [Elasticsearch - Mapping](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html)
- [Elasticsearch - Index templates](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-templates.html)
- [Elasticsearch - Field capabilities API](https://www.elastic.co/guide/en/elasticsearch/reference/current/search-field-caps.html)
- [OpenSearch - Index templates](https://docs.opensearch.org/latest/im-plugin/index-templates/)
