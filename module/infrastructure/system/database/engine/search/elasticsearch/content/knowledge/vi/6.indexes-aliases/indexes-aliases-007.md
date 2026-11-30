# Kiểm tra cấu hình template bằng API mô phỏng

## 1. Vì sao phải mô phỏng index template trước khi tạo index?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, người học sử dụng Elasticsearch để lập chỉ mục document, thực hiện tìm kiếm toàn văn bằng mapping và analyzer, xây dựng Query DSL, đánh giá relevance scoring, chạy aggregation và vector search, sau đó kết nối Java hoặc Spring Data Elasticsearch. Các thao tác này đều phụ thuộc vào cấu hình index: số primary shard và replica, kiểu dữ liệu field, analyzer, lifecycle và alias.

Một lỗi cấu hình template có thể chỉ lộ ra khi ứng dụng bắt đầu tạo index mới. Ví dụ, field `amount` bị mapping thành `text` thay vì `scaled_float`, index có nhiều shard hơn dự kiến, hoặc alias đọc không được tạo. Sau khi dữ liệu đã được ghi, nhiều thay đổi mapping không thể sửa trực tiếp mà phải tạo index mới rồi reindex.

**API mô phỏng index template** giúp xem trước cấu hình Elasticsearch sẽ kết hợp từ các component template và index template **mà chưa cần tạo index thật**. Đây là một bước kiểm tra hữu ích trước rollout, trước rollover và khi thay đổi template dùng trong môi trường nhiều nhóm phát triển.

Sau bài học, người học có thể:

1. Phân biệt **component template**, **composable index template**, **index alias** và index vật lý.
2. Giải thích thứ tự ưu tiên khi các component và index template cùng khai báo setting hoặc mapping.
3. Dùng `POST /_index_template/_simulate` để thử định nghĩa dự thảo và `POST /_index_template/_simulate/{name}` để kiểm tra template đã lưu.
4. Dùng `POST /_index_template/_simulate_index/{name}` để xác định cấu hình áp dụng cho một **tên index cụ thể**.
5. Phát hiện va chạm `index_patterns`/`priority` và kiểm tra giá trị cuối cùng của `settings`, `mappings`, `aliases`.
6. Đối chiếu kết quả mô phỏng với index tạo thật, rồi dọn đúng tài nguyên lab.

> Phạm vi bài học: **composable index template** của Elasticsearch hiện đại. Cú pháp request sử dụng Kibana Dev Tools Console. Các ví dụ tạo tài nguyên chỉ dùng namespace `lab-simtpl-007-*`; không áp dụng trực tiếp lên `logs-*`, `metrics-*` hoặc template của ứng dụng production.

## 2. Các khái niệm và quy tắc hợp nhất

### 2.1. Template được áp dụng khi tạo index mới

Một **component template** là khối cấu hình có thể tái sử dụng, chứa `settings`, `mappings` và `aliases`. Bản thân component template **không tự áp dụng** vào index. **Composable index template** tham chiếu các component bằng `composed_of`, có `index_patterns` để chọn tên index, `priority` để giải quyết trường hợp nhiều index template trùng mẫu, và có thể có cấu hình `template` riêng.

```mermaid
flowchart TD
    C1["Component template: lab_simtpl_007_base"] --> M["Composable index template: lab_simtpl_007"]
    C2["Component template: lab_simtpl_007_fields"] --> M
    M --> P{"Index name khớp index_patterns?"}
    P -->|"Có; template thắng theo priority"| I["Index mới: lab-simtpl-007-000001"]
    P -->|"Không"| X["Index dùng template khác hoặc cấu hình mặc định"]
    M --> S["API _simulate / _simulate_index<br/>xem trước kết quả"]
    I --> A["Alias lab-simtpl-007-read"]
```

Một index đã tồn tại **không tự thay đổi mapping/settings/alias chỉ vì template được sửa**. Template thường ảnh hưởng đến các index hoặc backing index được tạo **sau** khi thay đổi. Những thay đổi trên index đang có cần API phù hợp và phải tuân theo giới hạn của từng loại setting/mapping.

### 2.2. Thứ tự thắng khi có khai báo trùng nhau

| Trường hợp | Quy tắc |
| --- | --- |
| Nhiều **index template** có `index_patterns` khớp cùng tên index | Chọn **một** composable index template có `priority` cao nhất; không gộp tất cả index template trùng mẫu. |
| Hai index template có mẫu chồng lấp và `priority` bằng nhau | Elasticsearch từ chối cấu hình gây va chạm khi tạo/cập nhật template; cần đổi pattern hoặc priority. |
| Nhiều component trong `composed_of` | Hợp nhất theo **thứ tự khai báo**; component phía sau có thể ghi đè cấu hình trùng của component trước. |
| Index template khai báo thêm `template.settings`, `template.mappings`, `template.aliases` | Cấu hình ngay trên index template được hợp nhất **sau** các component, có quyền ưu tiên cao hơn ở vị trí trùng. |
| Request `PUT /{index}` khai báo settings/mappings/aliases riêng | Những cấu hình hợp lệ khai báo rõ khi tạo index được hợp nhất ở bước cuối, có thể ghi đè giá trị từ template. |
| Composable và legacy index template cùng khớp | Composable index template được ưu tiên; legacy template chỉ được xét khi không có composable template phù hợp. |

Việc hợp nhất mapping theo các quy tắc của Elasticsearch, không phải phép thay thế nguyên cả cây JSON trong mọi trường hợp. Ví dụ hai component khai báo hai field khác nhau trong `properties` có thể cùng xuất hiện; nếu cùng định nghĩa **một field**, định nghĩa ở lớp ưu tiên cao hơn có thể ghi đè định nghĩa trước ở giai đoạn hợp nhất. Những kết hợp field không tương thích còn có thể gây lỗi khi template hoặc index được kiểm tra/tạo.

**Ví dụ dễ nhầm:** một index khớp template `lab-general-*` có priority 10 và `lab-general-prod-*` có priority 20. Khi tạo `lab-general-prod-001`, template priority 20 thắng. Các field chỉ có trong template priority 10 **không mặc nhiên** được kế thừa; nếu muốn tái sử dụng, cần đưa chúng vào component template được tham chiếu.

## 3. Hai API mô phỏng và cách chọn

| API | Câu hỏi trả lời | Có thể truyền body dự thảo? |
| --- | --- | --- |
| `POST /_index_template/_simulate/{template_name}` | Nếu hợp nhất cấu hình của **index template theo tên** này thì settings, mappings, aliases ra sao? | Có thể dùng theo đặc tả của phiên bản, nhưng thực hành cơ bản chỉ cần template đã lưu. |
| `POST /_index_template/_simulate` | Nếu thử một **định nghĩa index template mới/đang sửa** thì kết quả ra sao? | **Có.** Body gồm `index_patterns`, `composed_of`, `priority`, `template`... |
| `POST /_index_template/_simulate_index/{index_name}` | Với **tên index cụ thể**, template nào thắng và cấu hình cuối từ template là gì? | Hỗ trợ body tùy phiên bản để dry-run một template dự thảo, nhưng ví dụ cốt lõi dùng template hiện có. |

Các API mô phỏng cần quyền cluster `manage_index_templates`. Tài khoản chỉ có quyền ghi document vào một index thường **không** có quyền này. Mô phỏng không tạo index và không tự lưu index template được gửi trong body. Tuy nhiên **API `PUT /_component_template` và `PUT /_index_template` trong bài thực hành có ghi cấu hình lên cluster**; chúng được dùng để dựng môi trường lab.

Phản hồi thường có:

```json
{
  "template": {
    "settings": {},
    "mappings": {},
    "aliases": {}
  },
  "overlapping": []
}
```

Ý nghĩa:

- `template.settings`: các index setting được tính sau khi hợp nhất template; có thể xuất hiện thêm setting mặc định hoặc cách biểu diễn dạng lồng nhau.
- `template.mappings`: field mapping, analyzer và các định nghĩa mapping được kế thừa.
- `template.aliases`: alias dự kiến được gắn khi index được tạo.
- `overlapping`: thông tin template có pattern trùng nhưng bị lấn át trong kịch bản mô phỏng; dùng để phát hiện va chạm, **không** phải danh sách mọi template đã được gộp.

Không giả định mọi phản hồi đều có đúng cấu trúc mẫu tối giản trên; đọc JSON trả về bởi **phiên bản Elasticsearch đang sử dụng**, nhất là các tùy chọn `include_defaults` và template liên quan data stream.

## 4. Chuẩn bị namespace lab

Bài thực hành dùng một Elasticsearch node có REST API khả dụng, Kibana Dev Tools hoặc REST client tương đương, và tài khoản có quyền quản lý template/index cho **môi trường thử nghiệm**.

Các tên cố định của bài:

| Loại | Tên | Vai trò |
| --- | --- | --- |
| Component 1 | `lab_simtpl_007_base` | Shard, replica và mapping dùng chung |
| Component 2 | `lab_simtpl_007_fields` | Mapping bổ sung và một setting ghi đè để minh họa |
| Index template | `lab_simtpl_007` | Ghép hai component, tự khai báo một số setting, mapping và alias |
| Pattern | `lab-simtpl-007-*` | Chỉ khớp index thử nghiệm của bài |
| Index thử nghiệm | `lab-simtpl-007-000001` | Dùng để kiểm chứng kết quả mô phỏng |
| Read alias | `lab-simtpl-007-read` | Tên logic để truy vấn index |

Chọn tiền tố riêng giúp tránh va chạm với built-in template/Fleet thường liên quan `logs-*`, `metrics-*` và các pattern hệ thống. Không dùng những mẫu rộng như `*`, `logs-*` hoặc priority rất cao trên template đang phục vụ dữ liệu thật.

Trước khi bắt đầu, người học có thể kiểm tra tài nguyên đã tồn tại hay chưa:

```http
GET /_component_template/lab_simtpl_007_base
GET /_component_template/lab_simtpl_007_fields
GET /_index_template/lab_simtpl_007
HEAD /lab-simtpl-007-000001
```

`404 Not Found` ở đây là bình thường nếu lab chưa từng được tạo. **Nếu các tên đó đã có và chứa dữ liệu/cấu hình của người khác, không ghi đè; chọn namespace lab riêng và thay nhất quán toàn bộ ví dụ.**

## 5. Tạo hai component template mẫu

### 5.1. Component cơ sở

Trong Dev Tools Console:

```http
PUT /_component_template/lab_simtpl_007_base
{
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "text" }
      }
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

Ở đây số replica bằng 1 để lát nữa quan sát sự thay đổi thứ tự ưu tiên. `message` dùng kiểu `text` phù hợp tìm kiếm toàn văn; `@timestamp` dùng kiểu `date` để lọc thời gian.

### 5.2. Component bổ sung

```http
PUT /_component_template/lab_simtpl_007_fields
{
  "template": {
    "settings": {
      "number_of_replicas": 2
    },
    "mappings": {
      "properties": {
        "service": { "type": "keyword" },
        "latency_ms": { "type": "long" }
      }
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

Hai component không được áp dụng độc lập cho một index chỉ vì chúng tồn tại trong cluster. Chúng phải được một **index template** tham chiếu. Component thứ hai ghi đè `number_of_replicas` thành 2 khi được ghép **sau** component cơ sở.

Có thể xem cấu hình từng component đã lưu:

```http
GET /_component_template/lab_simtpl_007_base
GET /_component_template/lab_simtpl_007_fields
```

## 6. Mô phỏng một index template chưa lưu

Đây là bước quan trọng nhất của bài. Gửi trực tiếp định nghĩa dự kiến vào `_simulate`; request này **không tạo hoặc sửa** index template `lab_simtpl_007`.

```http
POST /_index_template/_simulate
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 220,
  "template": {
    "settings": {
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

**Dự kiến sau hợp nhất:**

- `number_of_shards = 1` từ `lab_simtpl_007_base`.
- `number_of_replicas = 0` từ `template.settings` trực tiếp của index template: nó ghi đè giá trị 2 ở component thứ hai, vốn đã ghi đè giá trị 1 ở component đầu.
- `refresh_interval = 5s` từ index template.
- Mapping có **năm field**: `@timestamp` (date), `message` (text), `service` (keyword), `latency_ms` (long), `event_id` (keyword).
- Alias `lab-simtpl-007-read` có mặt trong `template.aliases`.

Phản hồi thực tế có thể hiển thị setting dưới dạng lồng nhau:

```json
{
  "template": {
    "settings": {
      "index": {
        "number_of_shards": "1",
        "number_of_replicas": "0",
        "refresh_interval": "5s"
      }
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "text" },
        "service": { "type": "keyword" },
        "latency_ms": { "type": "long" },
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "overlapping": []
}
```

Đây là **ví dụ rút gọn** nhằm nêu các giá trị cần kiểm tra. Phản hồi có thể chứa thêm setting mặc định/metadata; thứ tự field trong JSON không có ý nghĩa. Nếu cluster có template khác trùng pattern, `overlapping` có thể không rỗng và giá trị dự kiến có thể khác.

### Vì sao mô phỏng có thể trả kết quả khác dự kiến?

Nếu một template hiện có có priority cao hơn mẫu dự thảo (220) và pattern trùng nhau, template đó có thể thắng theo luật lựa chọn template. Lúc này phải kiểm tra `overlapping` và các template đang tồn tại, thay vì chỉ nhìn số replica và kết luận hai component được gộp sai.

Nếu một component chưa được tạo, tên trong `composed_of` bị sai hoặc mapping chứa cấu hình không hợp lệ, request có thể trả lỗi. Việc mô phỏng giúp phát hiện vấn đề trước khi sinh index chứa dữ liệu; nó **không** thay thế kiểm thử tải và xác minh analyzer thực tế.

## 7. Lưu index template và mô phỏng theo tên index

### 7.1. Lưu cấu hình đã kiểm tra

Sau khi kiểm tra mô phỏng đạt kỳ vọng, tạo index template:

```http
PUT /_index_template/lab_simtpl_007
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 220,
  "template": {
    "settings": {
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

Response thành công thường xác nhận `acknowledged: true`. Đây là **thao tác ghi cấu hình cluster**, khác với mô phỏng.

### 7.2. Kiểm tra template đã lưu

```http
GET /_index_template/lab_simtpl_007

POST /_index_template/_simulate/lab_simtpl_007

POST /_index_template/_simulate_index/lab-simtpl-007-000001
```

Hai API mô phỏng sau giúp trả lời hai câu hỏi khác nhau:

1. `_simulate/lab_simtpl_007`: cấu hình tổng hợp của **template được chỉ định** là gì?
2. `_simulate_index/lab-simtpl-007-000001`: với **tên index sẽ tạo**, template nào thực sự có hiệu lực và kết quả từ template ra sao?

Nếu chỉ cần biết index tương lai `lab-simtpl-007-000001` nhận mapping/alias gì, **`_simulate_index` là kiểm tra trực tiếp nhất**. Nó xét template theo tên index nên giúp nhận biết xung đột priority.

Đọc `template.settings`, `template.mappings.properties`, `template.aliases` và `overlapping`. Không chỉ dựa vào `acknowledged` của lệnh PUT: lệnh PUT xác nhận template đã được lưu, chưa chứng minh tên index mục tiêu sẽ chọn template đó.

### 7.3. Khẳng định máy đọc được bằng curl và jq

Với lab cục bộ dùng HTTP và basic auth, có thể chạy lệnh sau trong Bash; `curl -u elastic` sẽ hỏi mật khẩu thay vì ghi mật khẩu vào dòng lệnh:

```bash
curl --silent --show-error --fail-with-body \
  -u elastic \
  -X POST "http://127.0.0.1:9200/_index_template/_simulate_index/lab-simtpl-007-000001" |
  jq -e '
    (.template.settings.index.number_of_shards | tostring) == "1" and
    (.template.settings.index.number_of_replicas | tostring) == "0" and
    .template.settings.index.refresh_interval == "5s" and
    .template.mappings.properties["@timestamp"].type == "date" and
    .template.mappings.properties.message.type == "text" and
    .template.mappings.properties.service.type == "keyword" and
    .template.mappings.properties.latency_ms.type == "long" and
    .template.mappings.properties.event_id.type == "keyword" and
    (.template.aliases | has("lab-simtpl-007-read"))
  '
```

`jq -e` trả exit code 0 nếu toàn bộ điều kiện đúng và khác 0 nếu điều kiện sai. Với `set -o pipefail` trong một script kiểm thử, lỗi của `curl` cũng làm pipeline thất bại. Nếu node bật TLS (thường gặp trong cấu hình Elasticsearch mặc định), sử dụng `https://`, CA phù hợp và phương thức xác thực đã cấu hình; không dùng `-k` để bỏ qua kiểm tra chứng chỉ trong môi trường dùng chung.

Để kiểm tra thêm việc có template khác cạnh tranh:

```http
GET /_index_template
```

Đọc `index_patterns` và `priority` của các template liên quan. Trên cluster lớn, nên lọc và phân tích các template liên quan thay vì diễn giải toàn bộ phản hồi như một tập template sẽ được hợp nhất.

## 8. Mô phỏng thay đổi ưu tiên mà không sửa template thật

Giả sử nhóm dự định thay replica từ 0 thành 1 cho các index mới. Trước khi cập nhật template, thử một **bản dự thảo có priority 230** trên cùng pattern:

```http
POST /_index_template/_simulate
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 230,
  "template": {
    "settings": {
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  }
}
```

Vì `230 > 220` và cùng pattern, ở **kịch bản giả lập** template dự thảo sẽ được ưu tiên. Kỳ vọng `template.settings.index.number_of_replicas` là `1` và `overlapping` có thể nêu template `lab_simtpl_007` đã bị bản dự thảo lấn át.

**Kiểm tra tính không lưu thay đổi:**

```http
POST /_index_template/_simulate_index/lab-simtpl-007-000002
```

Request mô phỏng **theo index** này không mang body dự thảo; nó chỉ dựa trên cấu hình đã lưu trong cluster. Giá trị replica phải vẫn là `0`, bởi lệnh `_simulate` ở trên **không cập nhật** `lab_simtpl_007`. Nếu giá trị khác, hãy kiểm tra template khác, thay đổi đồng thời hoặc quyền/cluster đích trước khi kết luận.

Lưu ý: không nên tạo **hai template thật** có cùng pattern và priority bằng nhau để kiểm tra xung đột; Elasticsearch từ chối tình huống chồng lấp cùng mức ưu tiên. Việc thay priority phải là quyết định có chủ đích, đặc biệt với template liên quan Fleet hoặc data stream.

## 9. Đối chiếu với index được tạo thật

Mô phỏng kiểm tra **cấu hình dự kiến từ các template**. Để nghiệm thu cuối cùng, trong cluster lab có thể tạo một index rỗng theo đúng tên đã mô phỏng:

```http
PUT /lab-simtpl-007-000001

GET /lab-simtpl-007-000001/_settings?flat_settings=true

GET /lab-simtpl-007-000001/_mapping

GET /lab-simtpl-007-000001/_alias/lab-simtpl-007-read
```

Kỳ vọng index có một primary shard, không có replica, refresh interval `5s`, mapping chứa năm field và alias `lab-simtpl-007-read` trỏ về index đó. Trong phản hồi `_settings?flat_settings=true`, nhiều setting hiển thị dạng `index.number_of_shards`/`index.number_of_replicas` và giá trị chuỗi.

**Không đặt thêm settings/mappings vào body tạo index ở lần đối chiếu này.** Nếu viết:

```http
PUT /lab-simtpl-007-000003
{
  "settings": {
    "number_of_replicas": 1
  }
}
```

thì replica `1` được khai báo tường minh trong request tạo index, có thể **ghi đè** replica `0` của template. Kết quả lúc đó không còn là kiểm thử thuần túy cho template. Index `000003` chỉ là ví dụ bổ sung; nếu thực hiện, phải nhớ dọn riêng index đó.

Một index đã tạo trước khi thay template không tự động nhận mapping/setting mới chỉ vì lần mô phỏng sau khác đi. Cần kiểm tra index mới, đồng thời dùng API cập nhật mapping/settings/alias hoặc kế hoạch reindex khi có thay đổi cần thiết cho dữ liệu đang tồn tại.

## 10. Những bẫy thường gặp khi kiểm tra template

| Hiện tượng | Giải thích/cách xử lý |
| --- | --- |
| `_simulate_index` trả field hoặc setting khác ý định | Có thể template khác với `priority` cao hơn thắng; rà soát `index_patterns`, `priority` và `overlapping`. |
| Mô phỏng theo template đúng, mô phỏng theo index lại khác | Hai API kiểm tra hai ngữ cảnh: template được chỉ định so với template có hiệu lực trên một tên index cụ thể. |
| Tạo component template thành công nhưng index không nhận mapping | Component không được tham chiếu trong `composed_of` của index template đang thắng. |
| Số replica cuối bằng 0 thay vì 2 | Cấu hình trong `template.settings` của index template ghi đè component phía sau. |
| `404` khi mô phỏng template có tên | Tên template chưa tồn tại, sai cluster hoặc sai endpoint; dùng `_simulate` kèm body nếu chỉ muốn thử bản dự thảo. |
| `400` khi tạo index template | Có thể sai JSON, thiếu component không được bỏ qua, mapping/setting không hợp lệ hoặc template khác trùng pattern và priority. Đọc `error.reason` và `root_cause`. |
| `403` ở API mô phỏng | Tài khoản thiếu quyền cluster `manage_index_templates`; không tự cấp quyền quản trị rộng cho tài khoản ứng dụng. |
| Tạo index thật nhưng alias không tồn tại | Có thể index không khớp pattern, template khác thắng hoặc alias không được khai báo ở template áp dụng. |
| Template thay đổi nhưng index cũ không đổi | Template áp dụng tại **thời điểm tạo index/backing index mới**, không phải một phép cập nhật hàng loạt các index hiện hữu. |
| Mô phỏng thành công nhưng tạo index hoặc ingest vẫn lỗi | Mô phỏng không kiểm chứng mọi hành vi runtime: ingest pipeline, analyzer, quyền ghi, chính sách lifecycle, điều kiện tài nguyên hay dữ liệu không tương thích có thể làm thao tác sau thất bại. |

### Tình huống data stream và built-in template

Nếu template có `data_stream`, index pattern có thể áp dụng khi tạo **data stream/backing index**; alias trong template có thể là **data stream alias**, với quy tắc khác index alias. Đừng lấy ví dụ alias index thông thường trong bài này để suy ra cách rollover hoặc routing của data stream. Với Fleet/Elastic Agent, template built-in và template do integration quản lý có các pattern/priority riêng. Dùng namespace lab tránh đè lẫn sẽ an toàn hơn cố nâng priority lên mức cực cao.

## 11. Thu dọn các tài nguyên được tạo trong lab

Lệnh `_simulate` thuần túy **không tạo index và không thêm template**, nên một lần chỉ mô phỏng bản dự thảo không cần cleanup. Tuy nhiên các lệnh `PUT` trong bài đã tạo **component templates**, **index template** và có thể tạo **index thử nghiệm**.

Chỉ chạy những request xóa sau khi xác nhận đây là các tài nguyên **do chính bài lab tạo** và không đang được ứng dụng khác sử dụng. Thực hiện **theo thứ tự**:

```http
# Chỉ khi đã tạo index 000001 ở bước 9:
DELETE /lab-simtpl-007-000001

# Chỉ khi đã tạo index ví dụ 000003:
DELETE /lab-simtpl-007-000003

# Bỏ tham chiếu đến component trước khi xóa các component:
DELETE /_index_template/lab_simtpl_007

DELETE /_component_template/lab_simtpl_007_fields

DELETE /_component_template/lab_simtpl_007_base
```

Trong **Kibana Dev Tools Console**, các dòng bắt đầu bằng `#` là comment. Nếu không tạo index `000003`, bỏ qua lệnh xóa index này; 404 ở một tài nguyên chưa được tạo không có nghĩa các tài nguyên khác đã mất.

Thứ tự trên tránh việc xóa component template đang được index template tham chiếu. Alias `lab-simtpl-007-read` gắn với index sẽ biến mất khi index duy nhất mang alias đó được xóa. Không xóa alias hoặc template có cùng tên nếu đó là tài nguyên chung của người khác.

Xác nhận dọn dẹp:

```http
GET /_index_template/lab_simtpl_007
GET /_component_template/lab_simtpl_007_fields
GET /_component_template/lab_simtpl_007_base
HEAD /lab-simtpl-007-000001
```

Các request trên dự kiến trả `404` cho các tài nguyên đã được xóa, nếu không có tác vụ khác tạo lại chúng. Việc xóa index là **thao tác có khả năng mất dữ liệu**; không dùng wildcard rộng hoặc gọi `DELETE` trên cluster production để "kiểm tra kết quả mô phỏng".

## 12. Bài tập củng cố

1. **Xác định thứ tự hợp nhất:** thay `number_of_replicas` trong component thứ hai từ 2 thành 3, gọi lại `_simulate/lab_simtpl_007`. Vì sao giá trị cuối cùng vẫn là 0?
2. **Đảo thứ tự component:** trong một **bản nháp** gửi tới `_simulate`, đảo hai tên trong `composed_of`, đồng thời bỏ setting `number_of_replicas` ở index template. Dự đoán replica là 1 hay 2 và đối chiếu phản hồi.
3. **Kiểm chứng mapping:** bổ sung field `host.ip` kiểu `ip` vào bản nháp. Dùng mô phỏng để kiểm tra đường dẫn `template.mappings.properties`, giải thích vì sao không nên để dynamic mapping suy đoán địa chỉ IP là text.
4. **Kiểm tra tên index:** mô phỏng `lab-simtpl-007-000002` và `other-simtpl-007-000001`. Giải thích sự khác nhau khi index thứ hai không khớp `index_patterns` của bài.
5. **Tình huống rollout:** một ứng dụng cần đổi mapping field trên index đã có dữ liệu. Phác thảo cách mô phỏng template mới, tạo index mới, reindex và chuyển read/write alias phù hợp mà không phá dữ liệu đang chạy.
6. **Kiểm thử tự động:** dùng `curl`/`jq` tạo một assertion thất bại có chủ đích (ví dụ kỳ vọng 2 replicas) rồi sửa assertion đúng; xác định exit code mà CI nên dùng để dừng rollout.

**Tiêu chí đạt:** người học phân biệt được kết quả mô phỏng template và mô phỏng theo tên index, xác định chính xác số shard/replica và mapping sau hợp nhất, đọc được `overlapping`, chứng minh việc gửi body tới `_simulate` không lưu template, và dọn sạch các tài nguyên lab do mình tạo.

## 13. Tài liệu tham khảo chính thức

- [Elastic — Index templates](https://www.elastic.co/docs/manage-data/data-store/templates)
- [Elastic — Simulate multi-component templates](https://www.elastic.co/docs/manage-data/data-store/templates/simulate-multi-component-templates)
- [Elasticsearch API — Simulate an index template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-simulate-template)
- [Elasticsearch API — Simulate an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-simulate-index-template)
- [Elasticsearch API — Create or update an index template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-index-template)
- [Elasticsearch API — Create or update a component template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-put-component-template)

Khi áp dụng trong hệ thống thật, đối chiếu thêm tài liệu API của **phiên bản Elasticsearch đang chạy** và kiểm tra template của cluster trước khi thay đổi `priority` hoặc `index_patterns`.
