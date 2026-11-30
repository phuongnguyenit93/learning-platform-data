# Giám sát, giải thích lỗi và phục hồi chính sách vòng đời

## 1. Vì sao cần giám sát Index Lifecycle Management?

Index Lifecycle Management (ILM) tự động thực hiện các thao tác trên index theo policy, ví dụ rollover, chuyển index sang data tier khác, shrink, force merge, tạo searchable snapshot và xóa index hết hạn. ILM giúp vận hành dữ liệu theo tuổi, kích thước và yêu cầu lưu trữ mà không cần người vận hành chạy từng thao tác thủ công.

Tự động hóa không có nghĩa mọi index luôn tiến triển đúng lịch. Một policy có thể:

- Không được gắn vào index hoặc data stream như dự kiến.
- Chờ điều kiện rollover hoặc `min_age` chưa thỏa mãn.
- Dừng ở một bước vì alias, shard allocation, disk watermark hoặc quyền.
- Chạy policy version cũ do phase definition đã được cache.
- Đã hoàn thành bước ingest/lifecycle nhưng kết quả chưa giống kỳ vọng do cấu hình index template hoặc policy không đúng.

Khi index có vẻ bị kẹt, không nên bắt đầu bằng việc sửa policy hoặc gọi retry ngay. Cần xác định index có được ILM quản lý không, nó đang ở phase/action/step nào, step đó đang chờ điều kiện hay đã rơi vào `ERROR`, và policy definition nào đang thực sự được áp dụng.

Bài này tập trung vào giám sát, đọc trạng thái, giải thích lỗi, khôi phục và xác nhận ILM tiếp tục tiến triển.

Bài thuộc chương **Vòng đời dữ liệu** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Kiểm tra trạng thái hoạt động tổng thể của ILM.
2. Dùng Explain API để xác định policy, phase, action và step của index.
3. Phân biệt một step đang chờ điều kiện với step lỗi `ERROR`.
4. Đọc `step_info`, `failed_step` và `phase_execution`.
5. Xác định lỗi rollover, allocation, disk, permission và policy reference.
6. Hiểu vì sao thay policy không phải lúc nào cũng thay đổi ngay index đang chạy.
7. Tính đúng `min_age` sau rollover và trước rollover.
8. Khắc phục nguyên nhân rồi retry lifecycle step an toàn.
9. Theo dõi tiến trình phục hồi và xác nhận index đã về trạng thái bình thường.
10. Xây dựng monitoring, alert và runbook cho ILM.

## 2. ILM thực thi policy như thế nào?

ILM chạy bất đồng bộ. Cluster định kỳ kiểm tra các index được quản lý, đánh giá điều kiện của policy và thực hiện các action theo thứ tự trong phase.

Các phase thường gặp:

| Phase | Vai trò điển hình |
|---|---|
| `hot` | Index nhận ghi và được truy vấn thường xuyên; có thể rollover |
| `warm` | Dữ liệu ít thay đổi; có thể migrate, readonly, shrink hoặc force merge |
| `cold` | Dữ liệu ít truy cập hơn; tối ưu chi phí lưu trữ |
| `frozen` | Dữ liệu rất ít truy cập; có thể dùng searchable snapshots tùy cấu hình |
| `delete` | Xóa index khi hết thời hạn lưu giữ |

Không phải policy nào cũng phải bật tất cả phase. Mỗi phase có thể chứa nhiều action và mỗi action được thực hiện qua một chuỗi step nội bộ.

```text
Policy
  |
  v
Phase hot
  |
  +--> rollover action
  |
  v
Phase warm
  |
  +--> migrate / readonly / shrink ...
  |
  v
Phase cold
  |
  +--> migrate / searchable snapshot ...
  |
  v
Phase delete
  |
  +--> delete
```

### 2.1. ILM không chạy mọi bước trong một lần polling

ILM polling theo chu kỳ. Một số step chờ điều kiện logic hoặc thời gian, ví dụ:

- `hot/rollover/check-rollover-ready` chờ điều kiện rollover thỏa mãn.
- `*/complete/complete` có thể chờ tuổi index đạt `min_age` của phase tiếp theo.

Một số step khác gọi thao tác bất đồng bộ và chờ thao tác đó hoàn thành, ví dụ migrate shard hoặc force merge. Do đó một index vẫn ở cùng step trong một khoảng thời gian không nhất thiết là lỗi.

Mặc định ILM kiểm tra công việc theo chu kỳ khoảng 10 phút. Một thao tác có thể cần nhiều chu kỳ để đi qua hết các bước. Không nên đánh giá lỗi chỉ dựa trên việc trạng thái không thay đổi trong vài giây.

### 2.2. Các step chạy tuần tự

ILM không bỏ qua action trước chỉ vì một phase sau đã đến thời điểm `min_age`. Nếu index bị kẹt ở migration, nó có thể vượt qua mốc thời gian dự kiến của delete phase nhưng vẫn chưa được xóa. Vì vậy cần theo dõi cả tuổi index và step hiện tại.

## 3. Kiểm tra sức khỏe ILM ở cấp cluster

Bắt đầu bằng trạng thái plugin ILM:

```http
GET _ilm/status
```

Response có trường `operation_mode`, thường là:

| Giá trị | Ý nghĩa |
|---|---|
| `RUNNING` | ILM đang hoạt động |
| `STOPPING` | ILM đang dừng |
| `STOPPED` | ILM đã dừng |

Nếu ILM đang `STOPPED`, policy không tiếp tục tiến triển. Tìm hiểu vì sao ILM bị dừng và ai đã thực hiện thao tác đó trước khi quyết định start lại.

### 3.1. Health report cho ILM

Trên các phiên bản hỗ trợ Health API:

```http
GET _health_report/ilm
```

Health report có thể chỉ ra các index bị stagnate, tức đã ở một action/step lâu hơn ngưỡng được cấu hình. Các setting liên quan gồm:

- `health.ilm.max_retries_per_step`
- `health.ilm.max_time_on_action`
- `health.ilm.max_time_on_step`

Ngưỡng mặc định phụ thuộc phiên bản và cấu hình cluster. Health report hỗ trợ tìm vùng cần can thiệp; Explain API vẫn là nơi xem chi tiết từng index.

### 3.2. Phân biệt ILM với cluster health

Cluster `green` không bảo đảm mọi index đã hoàn thành lifecycle đúng lịch. Cluster `yellow` cũng không tự động có nghĩa ILM dừng. Cần xem:

- Cluster health và trạng thái shard.
- ILM operation mode.
- Health report ILM.
- Explain lifecycle state của index cụ thể.

## 4. Dùng Explain API để xem trạng thái index

API chính để điều tra một index:

```http
GET orders-000042/_ilm/explain
```

Có thể thêm `human` để nhận thời gian dễ đọc:

```http
GET orders-000042/_ilm/explain?human
```

Để tìm index đang lỗi trên toàn cluster, kể cả hidden index:

```http
GET _all/_ilm/explain?human=true&expand_wildcards=all&only_errors=true
```

Để lọc các index đang được ILM quản lý:

```http
GET _all/_ilm/explain?human=true&expand_wildcards=all&only_managed=true
```

Tham số `only_errors` lọc các index được quản lý nhưng đang ở trạng thái lỗi hoặc đang retry step lỗi. `only_managed` chỉ trả các index có `managed: true`. Kiểm tra hỗ trợ tham số theo phiên bản Elasticsearch đang dùng.

### 4.1. Các trường quan trọng

| Field | Ý nghĩa |
|---|---|
| `managed` | Index có đang được ILM quản lý không |
| `unmanaged_reason` | Lý do index không được quản lý, nếu `managed` là false |
| `policy` | Tên policy đang gắn với index |
| `lifecycle_date` | Mốc thời gian dùng để tính tuổi lifecycle |
| `age` | Tuổi lifecycle hiện tại |
| `phase` | Phase đang chạy |
| `action` | Action hiện tại |
| `step` | Step hiện tại |
| `failed_step` | Step gây lỗi gần nhất khi đang ở trạng thái lỗi |
| `step_info` | Chi tiết bổ sung về step hoặc lỗi |
| `is_auto_retryable_error` | Cho biết lỗi thuộc loại có thể tự retry |
| `failed_step_retry_count` | Số lần retry step thất bại |
| `phase_execution` | Policy phase definition đã được cache cho index |

### 4.2. Ví dụ index đang chạy bình thường

Response rút gọn:

```json
{
  "indices": {
    "orders-000042": {
      "index": "orders-000042",
      "managed": true,
      "policy": "orders-retention",
      "age": "8.2d",
      "phase": "warm",
      "action": "migrate",
      "step": "check-migration",
      "phase_execution": {
        "policy": "orders-retention",
        "phase_definition": {
          "min_age": "7d",
          "actions": {
            "migrate": {},
            "readonly": {}
          }
        },
        "version": 4
      }
    }
  }
}
```

Index đang ở warm/migrate/check-migration. Step này có thể đang chờ shard chuyển tới tier phù hợp. Cần xem allocation và thời gian chờ trước khi kết luận là lỗi.

### 4.3. Index không được ILM quản lý

Nếu `managed` là `false`, response có `unmanaged_reason`. Một nguyên nhân phổ biến là index không có `index.lifecycle.name`.

Kiểm tra settings:

```http
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
```

Nếu index được kỳ vọng phải do ILM quản lý, kiểm tra policy name, template áp dụng lúc tạo index và việc cấu hình lifecycle setting có thực sự được ghi vào index không.

## 5. Đọc trạng thái ERROR và step_info

Khi ILM gặp lỗi không thể xử lý trong step hiện tại, Explain API có thể trả:

```json
{
  "indices": {
    "orders-000042": {
      "index": "orders-000042",
      "managed": true,
      "policy": "orders-retention",
      "phase": "warm",
      "action": "shrink",
      "step": "ERROR",
      "failed_step": "shrink",
      "step_info": {
        "type": "illegal_argument_exception",
        "reason": "target shard count is incompatible with source shard count"
      },
      "is_auto_retryable_error": false,
      "failed_step_retry_count": 2,
      "phase_execution": {
        "policy": "orders-retention",
        "phase_definition": {
          "min_age": "7d",
          "actions": {
            "shrink": {
              "number_of_shards": 4
            }
          }
        },
        "version": 4
      }
    }
  }
}
```

Đọc response theo thứ tự:

1. `phase`, `action` cho biết nhóm thao tác đang chạy.
2. `step: ERROR` xác nhận ILM đã ghi nhận lỗi.
3. `failed_step` xác định step cần điều tra.
4. `step_info.type` và `step_info.reason` mô tả nguyên nhân gần nhất.
5. `phase_execution.phase_definition` cho biết cấu hình thực sự đang được index dùng.
6. `failed_step_retry_count` cho biết lỗi đã được retry bao nhiêu lần.

Không nên chỉ đọc policy mới nhất rồi kết luận đó là policy đang chạy. So sánh policy hiện tại với `phase_execution` trong Explain API.

### 5.1. Khi nào step_info không xuất hiện?

`step_info` chỉ xuất hiện khi Elasticsearch có thêm ngữ cảnh để cung cấp. Với step đang chờ điều kiện, response có thể không chứa error reason. Hãy đọc `phase/action/step` và thời điểm `step_time` để phân biệt chờ bình thường với lỗi.

### 5.2. Lỗi tự retry và lỗi cần can thiệp

Một số lỗi được đánh dấu `is_auto_retryable_error` và ILM tự thử lại theo polling interval. Lỗi cấu hình hoặc điều kiện cố định có thể tiếp tục thất bại cho đến khi người vận hành sửa nguyên nhân.

`failed_step_retry_count` có thể tồn tại trong lúc retry và tăng lại nếu step tiếp tục lỗi. Khi index phục hồi, các trường trạng thái lỗi tạm thời được loại khỏi response.

## 6. Quy trình điều tra một index bị kẹt

Thực hiện theo thứ tự để tránh thay đổi lifecycle state khi chưa hiểu nguyên nhân.

### Bước 1 — Xác nhận ILM đang chạy

```http
GET _ilm/status
GET _health_report/ilm
```

Nếu ILM đang dừng, tìm nguyên nhân và lịch sử thay đổi. Nếu ILM đang chạy, tiếp tục kiểm tra index cụ thể.

### Bước 2 — Lấy Explain state

```http
GET orders-000042/_ilm/explain?human
```

Ghi lại policy, managed, age, phase, action, step, step_time và phase_execution. Nếu index không được quản lý, điều tra setting hoặc template thay vì retry.

### Bước 3 — Phân loại trạng thái

| Trạng thái | Cách hiểu | Hành động |
|---|---|---|
| `managed: false` | Index không do ILM quản lý | Đọc `unmanaged_reason`, kiểm tra policy setting/template |
| `step: ERROR` | Step đã thất bại | Đọc `failed_step` và `step_info` |
| `check-rollover-ready` | Có thể đang chờ điều kiện rollover | Kiểm tra size/age/doc count và write alias |
| `complete/complete` | Có thể đang chờ `min_age` của phase sau | Kiểm tra `age`, `lifecycle_date` và policy |
| `check-migration` | Có thể đang chờ shard allocation/recovery | Kiểm tra data tier, allocation và cluster capacity |
| Step khác không đổi lâu | Có thể đang chờ tác vụ bất đồng bộ | Kiểm tra task, shard recovery, logs và thời gian thực thi |

### Bước 4 — Kiểm tra policy thực sự đang chạy

```http
GET _ilm/policy/orders-retention
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
GET orders-000042/_ilm/explain
```

So sánh policy hiện tại, index settings và `phase_execution.phase_definition`. Policy hiện tại có thể đã được cập nhật trong khi index vẫn dùng snapshot của phase hiện tại.

### Bước 5 — Tìm nguyên nhân bên dưới

Tùy step, kiểm tra:

- Rollover: alias, write index, index name, điều kiện rollover.
- Migrate: tier node, allocation rules, shard recovery, dung lượng.
- Shrink: số primary shard, shard allocation, index read-only/closed state theo yêu cầu action.
- Force merge: task đang chạy, disk và IO.
- Delete: điều kiện phase, snapshot wait và quyền xóa.
- Mọi action: policy tồn tại, quyền của policy editor, cluster resource và logs.

### Bước 6 — Sửa nguyên nhân

Sửa policy, alias, template, node capacity, permission hoặc cluster issue tùy theo bằng chứng. Không gọi retry nhiều lần khi nguyên nhân chưa thay đổi.

### Bước 7 — Retry hoặc chờ ILM tự retry

Sau khi khắc phục, chờ polling interval hoặc gọi Retry API cho index đang ở `ERROR`. Sau đó chạy Explain API để xác nhận step đã rời lỗi.

## 7. Retry lifecycle step sau khi sửa lỗi

Retry API chạy lại step đã thất bại của index ở trạng thái `ERROR`:

```http
POST /orders-000042/_ilm/retry
```

API trả `acknowledged` khi yêu cầu retry được chấp nhận. Điều đó không đồng nghĩa toàn bộ lifecycle đã hoàn thành. Dùng Explain API để theo dõi step tiếp theo.

### 7.1. Retry tự động

ILM tự thử lại các index đang ở trạng thái lỗi theo polling interval. Sau mỗi lần retry:

- `step` được đặt lại về mô tả step đang chạy.
- `failed_step` được bỏ trong lúc retry.
- `is_auto_retryable_error` có thể vẫn xuất hiện.
- `failed_step_retry_count` được giữ lại và tăng nếu lỗi lại xảy ra.

Khi index phục hồi, các trường lỗi tạm thời được loại bỏ.

### 7.2. Khi nào nên gọi Retry API?

- Đã sửa nguyên nhân lỗi.
- Explain API xác nhận index đang ở `step: ERROR`.
- Policy definition và index state đã được kiểm tra.
- Các điều kiện phụ thuộc như alias, allocation hoặc permission đã sẵn sàng.

Không gọi Retry API để ép index đi qua một step đang chờ điều kiện bình thường. API retry dành cho failed step.

### 7.3. Xác nhận sau retry

Chạy:

```http
GET orders-000042/_ilm/explain?human
```

Kiểm tra:

- `step` không còn là `ERROR`.
- `failed_step` không còn xuất hiện sau khi phục hồi hoàn tất.
- `step_time` được cập nhật.
- Index tiến tới step/action kế tiếp hoặc hoàn tất phase.
- Không có lỗi mới trong `step_info`.

Nếu index lập tức quay lại `ERROR`, đọc `step_info` mới. Có thể nguyên nhân chưa được xử lý đầy đủ hoặc xuất hiện lỗi tiếp theo.

## 8. Cập nhật policy và phase definition đã cache

ILM cache phase definition vào metadata của index khi index bước vào phase. Cơ chế này bảo vệ index khỏi thay đổi policy khiến nó không thể hoàn thành phase hiện tại.

Khi policy được cập nhật:

- Policy version tăng.
- Các thay đổi an toàn có thể được cập nhật vào cached phase definition.
- Thay đổi không an toàn sẽ được áp dụng khi index đi vào phase tiếp theo.
- Thay đổi `min_age` không được truyền ngược vào phase definition đã cache của index đang ở phase đó.

Ví dụ: policy ban đầu cho phép index vào warm ngay khi rollover. Sau đó bạn sửa `warm.min_age` thành `7d`. Index đã ở warm không tự động quay lại chờ thêm 7 ngày; các index đi vào warm sau khi cập nhật mới áp dụng định nghĩa mới.

### 8.1. Cập nhật policy

Ví dụ thay điều kiện rollover và retention:

```http
PUT _ilm/policy/orders-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "25gb",
            "max_age": "7d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "migrate": {},
          "readonly": {}
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

API này thay thế định nghĩa policy hiện tại và tăng version. Trước khi PUT, lưu lại policy đang dùng và đánh giá ảnh hưởng đến mọi index/template liên kết.

### 8.2. Không sửa policy hệ thống tùy tiện

Elasticsearch có thể cung cấp các policy quản lý cho tích hợp logs/metrics. Tránh sửa trực tiếp các policy được quản lý như `logs@lifecycle` hoặc `metrics@lifecycle`. Nếu cần hành vi riêng, tạo policy tùy chỉnh và gắn vào template/index phù hợp.

### 8.3. Khi nào đổi policy của một index?

Nếu một index cần lifecycle khác, có thể chuyển sang policy khác. Index hoàn tất phase hiện tại bằng cached definition của policy cũ rồi dùng policy mới khi bước sang phase kế tiếp. Trước khi chuyển, xác định phase/action đang chạy và kiểm tra các side effect có thể xảy ra.

Không xóa policy đang được index tham chiếu trước khi chuyển index hoặc bảo đảm policy đó vẫn tồn tại.

## 9. Hiểu đúng age và min_age

`min_age` là thời gian chờ trước khi index đủ điều kiện vào phase/action tương ứng. Mốc tính age phụ thuộc cách index được tạo và rollover.

| Trường hợp | Mốc age thường dùng |
|---|---|
| Index chưa rollover | Thời điểm tạo index |
| Index đã rollover bằng ILM | Thời điểm rollover |
| Có `index.lifecycle.origination_date` | Ngày gốc được cấu hình |
| Dùng `index.lifecycle.parse_origination_date` | Ngày được phân tích từ tên index theo format cấu hình |

Ví dụ policy có warm `min_age: 7d`:

- Nếu index vừa rollover, warm bắt đầu đủ điều kiện sau 7 ngày tính từ rollover time.
- Nếu index chưa từng rollover, age có thể được tính từ creation date.
- Nếu dùng origination date, mốc tính tuổi có thể khác creation date và rollover time.

### 9.1. Đọc lifecycle_date và age

Explain API trả `lifecycle_date` và `age`. Dùng hai field này để kiểm tra mốc ILM đang tính. Đừng tự tính từ ngày tạo index trong Kibana rồi kết luận ILM sai nếu index đã rollover hoặc có origination date.

### 9.2. Index đứng ở complete/complete

`phase: complete`, `action: complete`, `step: complete` có thể là trạng thái chờ phase tiếp theo. Nếu `age` chưa đạt `min_age` của phase tiếp theo, đây có thể là hành vi bình thường.

### 9.3. Tác động của rollover

Rollover tạo backing index mới và cập nhật lifecycle age của index cũ theo mốc rollover. Điều này ảnh hưởng thời điểm warm/cold/delete đủ điều kiện. Khi điều tra retention bị trễ, kiểm tra rollover history và `lifecycle_date`, không chỉ `index_creation_date`.

### 9.4. Gắn policy vào index đã tồn tại

Khi áp dụng policy vào index cũ chưa được ILM quản lý, `min_age` của các phase có thể được so với ngày tạo ban đầu. Một index đã tồn tại lâu có thể đủ tuổi cho nhiều phase ngay khi policy được gắn, dẫn đến nhiều action chạy gần nhau.

Trước khi áp dụng policy cho hàng loạt index cũ:

- Kiểm tra creation date và `lifecycle_date`.
- Dùng policy riêng cho nhóm index cũ nếu cần bỏ rollover action.
- Điều chỉnh `min_age` hoặc `index.lifecycle.origination_date` theo retention requirement.
- Tránh kích hoạt đồng thời nhiều force merge/shrink nếu cluster không đủ capacity.

## 10. Điều tra lỗi rollover

Rollover là một nguồn lỗi cấu hình phổ biến khi dùng alias. Kiểm tra:

```http
GET _cat/aliases/orders-write?v
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
GET orders-000042/_ilm/explain
```

Với alias-based rollover, index cần `index.lifecycle.rollover_alias`, alias phải trỏ đúng index và chỉ có một write index.

### 10.1. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Rollover alias không tồn tại | Setting sai hoặc alias chưa bootstrap | Tạo alias và kiểm tra setting |
| Alias không trỏ tới index hiện tại | Alias gắn nhầm index | Kiểm tra `_cat/aliases` và sửa membership |
| Nhiều write index | Hơn một index có `is_write_index: true` | Chỉ định đúng một write index |
| Alias bị khai báo trùng trong template | Cấu hình alias vừa ở setting vừa ở template alias section | Khai báo alias bootstrap đúng một lần |
| Index name không có hậu tố số | Tên không phù hợp pattern rollover | Dùng tên dạng `orders-000001` |
| Điều kiện rollover chưa đạt | Chưa đủ `max_age`, `max_primary_shard_size`, `max_docs` hoặc `min_docs` | Kiểm tra điều kiện; chờ hoặc điều chỉnh policy theo nhu cầu |

### 10.2. Kiểm tra alias bootstrap

Ví dụ index ban đầu:

```http
PUT orders-000001
{
  "aliases": {
    "orders-write": {
      "is_write_index": true
    }
  },
  "settings": {
    "index.lifecycle.name": "orders-retention",
    "index.lifecycle.rollover_alias": "orders-write"
  }
}
```

Nếu alias đã được khai báo trong template, tránh khai báo trùng cùng alias trong template alias section và bootstrap theo cách không nhất quán. Đảm bảo các index tiếp theo được rollover action quản lý.

### 10.3. Data stream và alias

Data stream tự quản lý backing index và write target, giúp tránh một số lỗi bootstrap alias. Nếu workload phù hợp với append-only time-series data, cân nhắc data stream. Explain API khi gọi trên data stream trả trạng thái của các backing index.

## 11. Điều tra lỗi migrate và data tier allocation

Khi ILM chuyển index sang warm/cold/frozen, Elasticsearch phải phân bổ shard vào node phù hợp với tier hoặc allocation rule. Step `check-migration` có thể chờ quá trình allocation và recovery.

Kiểm tra node và role:

```http
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.attributes
GET orders-000042/_ilm/explain
GET _cluster/health/orders-000042?level=shards
```

Nếu shard không thể phân bổ, dùng Allocation Explain API:

```http
POST _cluster/allocation/explain
{
  "index": "orders-000042",
  "shard": 0,
  "primary": true
}
```

API giải thích vì sao shard được hoặc không được phân bổ vào node cụ thể. Đọc `deciders`, tier preference, disk threshold, node role và các constraint của cluster.

### 11.1. Nguyên nhân thường gặp

- Cluster chưa có node thuộc tier mà index yêu cầu.
- Node tier có tồn tại nhưng không đủ disk hoặc shard capacity.
- Allocation filter hoặc awareness rule loại các node có thể nhận shard.
- Shard recovery hoặc relocation đang diễn ra.
- Cluster đang chịu tải cao khiến recovery kéo dài.

### 11.2. Cách phục hồi

1. Xác định tier index đang yêu cầu.
2. Xem node roles và allocation decisions.
3. Bổ sung node/capacity phù hợp hoặc điều chỉnh allocation rule theo kiến trúc đã chọn.
4. Giải quyết disk watermark và shard recovery.
5. Theo dõi Explain API đến khi migration step hoàn tất.

Không sửa allocation setting chỉ để ILM tiến tiếp nếu việc đó làm dữ liệu nằm trên tier sai yêu cầu về hiệu năng, độ bền hoặc chi phí.

## 12. Lỗi quyền khi ILM chạy action

Một điểm dễ bỏ sót: ILM thực hiện các action bằng quyền của user đã sửa policy lần gần nhất. Người dùng gọi Explain API có quyền đọc trạng thái không nhất thiết là user có quyền thực hiện action.

Nếu policy được cập nhật bởi một user thiếu quyền, ILM có thể báo `security_exception` khi chạy shrink, migrate, delete hoặc action cần privilege khác.

Kiểm tra:

- Ai đã tạo hoặc cập nhật policy lần gần nhất?
- User đó có index privileges cần cho tất cả action trong policy không?
- Có policy nào bị chỉnh sửa bởi tài khoản tạm thời hoặc tài khoản đã bị thu hồi role không?
- Action đang tác động lên system index hay index nghiệp vụ?

Khắc phục bằng cách cập nhật policy bằng một tài khoản có quyền phù hợp với các action, theo mô hình security của cluster. Không cấp quyền `all` rộng hơn nhu cầu chỉ để làm hết lỗi; xác định privilege tối thiểu cần thiết.

## 13. Lỗi policy không tồn tại và index không được quản lý

Một index có thể tham chiếu policy đã bị xóa hoặc policy name bị gõ sai. Explain API thường cho biết policy reference không tồn tại hoặc index không được quản lý.

Kiểm tra policy:

```http
GET _ilm/policy/orders-retention
```

Kiểm tra index setting:

```http
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
```

Các trường hợp cần phân biệt:

| Trường hợp | Cách xử lý |
|---|---|
| Index chưa có `index.lifecycle.name` | Gắn policy theo quy trình áp dụng cho index hiện có |
| Setting trỏ tới policy sai tên | Sửa reference hoặc tạo policy đúng tên |
| Policy đã bị xóa nhưng index vẫn tham chiếu | Khôi phục policy tương thích hoặc chuyển index sang policy đã được kiểm tra |
| Template không gắn policy cho index mới | Sửa index template và kiểm tra thứ tự template |
| Index đã có policy khác | Xác định rõ có cần chuyển policy hay giữ policy hiện tại |

Không xóa và tạo lại index chỉ để khắc phục policy reference khi index chứa dữ liệu cần giữ. Trước khi chuyển policy, kiểm tra phase hiện tại và cached definition.

## 14. Disk watermark, circuit breaker và tài nguyên cluster

ILM actions có thể thất bại vì cluster thiếu tài nguyên:

| Lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| High disk watermark | Node gần hết dung lượng | Tăng dung lượng, giải phóng dữ liệu theo kế hoạch hoặc xử lý rollover/tier capacity |
| Circuit breaker | Cluster từ chối thao tác vì vượt giới hạn tài nguyên | Giảm áp lực heap/request, điều tra workload |
| Rejected execution | Thread pool hoặc hàng đợi quá tải | Giảm concurrency, chờ backlog giảm, kiểm tra thread pool |
| Shard unavailable | Shard cần cho action chưa sẵn sàng | Điều tra cluster health, allocation và recovery |
| Snapshot wait | Delete action chờ snapshot policy hoàn tất | Kiểm tra SLM policy, snapshot repository và snapshot status |

ILM không thay thế quản lý dung lượng. Một policy retention hợp lý vẫn có thể không xóa được dữ liệu đúng hạn nếu index bị kẹt ở action trước đó hoặc delete action đang chờ snapshot.

### 14.1. Kiểm tra cluster và snapshot

```http
GET _cluster/health?pretty
GET _cat/allocation?v
GET _cat/shards/orders-000042?v
GET _slm/status
GET _slm/policy
```

Chọn API phù hợp với action đang lỗi. Không cần chạy toàn bộ lệnh nếu Explain API đã chỉ ra nguyên nhân cụ thể.

## 15. Các thao tác can thiệp cần thận trọng

### 15.1. Không dùng move API như nút bỏ qua step

Elasticsearch có API move index tới lifecycle step khác. Đây là API nâng cao vì có thể bỏ qua action, phá vỡ giả định của policy hoặc đưa index vào trạng thái không an toàn.

Chỉ cân nhắc sau khi đã đọc Explain API, policy và index metadata, hiểu chính xác current step/next step, có kế hoạch phục hồi và đã đánh giá side effect. Với trường hợp hiếm mà policy change làm index stagnate, ưu tiên quy trình chẩn đoán chính thức trước khi dùng move API.

### 15.2. Không remove policy chỉ để xóa trạng thái ERROR

Remove policy API xóa ILM metadata khỏi index mà không xét index đang ở phase/action nào. Nếu action tạm đóng index để force merge hoặc đang thực hiện thao tác khác, remove policy có thể để index ở trạng thái không mong muốn.

Chỉ remove policy khi mục tiêu thực sự là ngừng quản lý index bằng policy đó và đã xác định trạng thái index sau khi gỡ. Không dùng nó thay cho retry hoặc sửa lỗi.

### 15.3. Không stop/start ILM để xử lý lỗi step

Dừng ILM ảnh hưởng tất cả index được quản lý trong cluster. Việc start lại không tự sửa alias, policy, allocation hay permission bị sai. Dùng Explain API và sửa nguyên nhân cụ thể trước; chỉ stop/start khi có lý do vận hành rõ ràng và được kiểm soát.

## 16. Phân biệt Index Lifecycle Management và Data Stream Lifecycle

Elasticsearch có hai cơ chế lifecycle khác nhau:

| Cơ chế | Phạm vi | API giải thích trạng thái |
|---|---|---|
| Index Lifecycle Management (ILM) | Index, backing index của data stream được ILM quản lý | `GET /<index>/_ilm/explain` |
| Data Stream Lifecycle (DLM) | Retention và lifecycle cấu hình trực tiếp cho data stream | `GET /<data-stream>/_lifecycle/explain` |

Không gọi nhầm API. Nếu data stream dùng Data Stream Lifecycle, `/_ilm/explain` không phải API chính để đọc lifecycle policy của stream. Nếu stream dùng ILM, Explain API trả trạng thái backing indices.

Ví dụ:

```http
GET metrics-system.process-default/_ilm/explain
GET metrics-system.process-default/_lifecycle/explain
```

Chọn endpoint theo cơ chế lifecycle thực tế được cấu hình. API Data Stream Lifecycle được hỗ trợ từ Elasticsearch 8.11; khả năng và trường response thay đổi theo phiên bản. Với DLM, kiểm tra thêm `include_defaults` nếu cần xem giá trị mặc định.

## 17. Runbook phục hồi ILM theo incident

Khi nhận alert một index không tiến triển, dùng runbook sau:

```text
1. Kiểm tra _ilm/status.
2. Kiểm tra _health_report/ilm.
3. Gọi <index>/_ilm/explain.
4. Xác định managed, policy, age, phase/action/step.
5. Nếu step là ERROR: đọc failed_step và step_info.
6. Đọc phase_execution để biết policy snapshot.
7. Kiểm tra nguyên nhân theo action:
   - rollover: alias và điều kiện
   - migrate: tier và allocation
   - shrink/forcemerge: shard state và tài nguyên
   - delete: min_age, snapshot và quyền
8. Sửa nguyên nhân.
9. Chờ auto retry hoặc gọi <index>/_ilm/retry.
10. Gọi Explain API lại và xác nhận step tiến triển.
11. Theo dõi index đến phase/action mong muốn.
12. Ghi lại nguyên nhân, thay đổi và thời điểm phục hồi.
```

### 17.1. Thông tin cần lưu trong incident

- Index/data stream và policy name.
- Elasticsearch version.
- `phase`, `action`, `step`, `failed_step`.
- `step_info.type` và `step_info.reason`.
- `phase_execution.version` và phase definition.
- `failed_step_retry_count`.
- Cluster health, allocation và disk tại thời điểm xảy ra lỗi.
- Người cập nhật policy gần nhất và thay đổi liên quan.
- Cách khắc phục, thời điểm retry và kết quả sau retry.

Không đưa toàn bộ cluster state hoặc payload nhạy cảm vào incident log nếu không cần thiết. Lưu những trường đủ để tái hiện quyết định.

## 18. Theo dõi lịch sử lifecycle và thiết lập cảnh báo

Explain API là ảnh chụp trạng thái hiện tại. Khi cần biết index đã đi qua những step nào, từng gặp lỗi gì và lỗi xuất hiện trong khoảng thời gian nào, dùng ILM history index.

### 18.1. ILM history index

ILM ghi lịch sử action vào các index có pattern `ilm-history-*` khi setting `indices.lifecycle.history_index_enabled` được bật. Setting này mặc định bật trên các cấu hình hỗ trợ.

Kiểm tra setting:

```http
GET _cluster/settings?include_defaults=true&filter_path=*.indices.lifecycle.history_index_enabled,defaults.indices.lifecycle.history_index_enabled
```

Trong Kibana, tạo data view theo pattern `ilm-history-*`. Ví dụ trên một số phiên bản có thể thấy pattern `ilm-history-7`. Các field hữu ích để điều tra:

- `index`
- `policy`
- `state.phase`
- `state.action`
- `state.step`
- `success`
- `error_details`

Tên index lịch sử cụ thể và mapping có thể thay đổi theo phiên bản. Không hard-code suffix của history index vào ứng dụng nếu có thể dùng pattern.

### 18.2. Dùng history để tìm lỗi đã tự phục hồi

Một index có thể hiện không còn `ERROR` vì ILM đã retry thành công. Explain API hiện tại khi đó không còn các field lỗi tạm thời. History index giúp tìm lại lần thực thi trước và xác định:

- Step nào đã thất bại.
- Lỗi có lặp lại nhiều lần không.
- Thời gian thực hiện action có tăng bất thường không.
- Index có thường xuyên chờ migrate hoặc snapshot không.

History index hữu ích cho điều tra sau sự cố và audit. Nếu cần giữ lịch sử lâu hơn, cấu hình retention cho history data phù hợp yêu cầu vận hành và tuân thủ.

### 18.3. Kết hợp history và cluster logs

ILM history ghi summary có cấu trúc. Elasticsearch cluster logs cung cấp log vận hành chi tiết hơn. Có thể lọc logger `org.elasticsearch.xpack.ilm.IndexLifecycleRunner` để tìm hoạt động ILM theo chu kỳ.

Kết hợp:

1. Health report để phát hiện vấn đề.
2. Explain API để xem trạng thái hiện tại.
3. ILM history để xem diễn biến theo thời gian.
4. Cluster logs để tìm chi tiết thao tác và nguyên nhân.

## 19. Monitoring và alert cho production

Nên có dashboard hoặc alert riêng cho ILM thay vì chỉ theo dõi cluster health chung.

### 19.1. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Số index `managed: false` ngoài dự kiến | Policy/template chưa được áp dụng |
| Số index có `step: ERROR` | Lỗi lifecycle cần điều tra |
| `failed_step_retry_count` | Lỗi lặp lại và retry |
| `stagnating_indices` | Index ở step lâu hơn ngưỡng |
| Thời gian ở từng phase/action/step | Phát hiện action chậm |
| Số rollover thất bại | Lỗi alias/condition/template |
| Số migration chờ lâu | Vấn đề tier/allocation/capacity |
| Tuổi index cũ nhất chưa delete | Rủi ro retention không đúng lịch |
| Số event thất bại trong ILM history | Lỗi đã xảy ra kể cả khi đã phục hồi |

### 19.2. Alert nên có

- Có index mới chuyển sang `ERROR`.
- Số `stagnating_indices` tăng hoặc vượt ngưỡng.
- ILM operation mode không còn `RUNNING` ngoài cửa sổ bảo trì.
- Rollover không xảy ra trong thời gian dự kiến.
- Index vượt retention deadline nhưng chưa tới delete phase.
- ILM history ghi nhận lỗi lặp lại cho cùng policy/action.
- Migration hoặc snapshot wait kéo dài bất thường.

Alert cần dẫn tới thông tin có thể hành động: index, policy, phase/action/step, failed step, error reason và link tới dashboard/Explain API.

### 19.3. Đừng cảnh báo chỉ vì một step đang chờ

`check-rollover-ready` và `complete/complete` có thể là trạng thái chờ bình thường. Cần kết hợp thời gian ở step, tuổi index, điều kiện policy và health report trước khi phát cảnh báo. Cảnh báo quá nhạy sẽ tạo nhiều false positive và khiến người trực bỏ qua lỗi thật.

## 20. Tích hợp Java API Client

Java API Client cung cấp các method tương ứng với Explain Lifecycle và Retry API. Ví dụ sau đọc state trước, chỉ gửi retry khi index đang ở `ERROR` và người gọi xác nhận nguyên nhân đã được xử lý:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.io.IOException;

public class IlmRecoveryService {
    private final ElasticsearchClient client;

    public IlmRecoveryService(ElasticsearchClient client) {
        this.client = client;
    }

    public boolean retryAfterRemediation(
            String index,
            boolean remediationConfirmed) throws IOException {

        if (!remediationConfirmed) {
            throw new IllegalStateException(
                "Resolve the ILM failure before retrying"
            );
        }

        var explain = client.ilm().explainLifecycle(e -> e.index(index));
        var state = explain.indices().get(index);

        if (state == null || !"ERROR".equals(state.step())) {
            return false;
        }

        var retry = client.ilm().retry(r -> r.index(index));
        return retry.acknowledged();
    }
}
```

Đây là ví dụ typed client; kiểm tra tên method, response model và package theo phiên bản Elasticsearch Java API Client của dự án. `acknowledged` chỉ xác nhận yêu cầu retry được chấp nhận, không xác nhận lifecycle hoàn tất. Sau đó vẫn phải gọi Explain API để theo dõi.

### 20.1. Quyền API

Tài khoản ứng dụng cần privilege phù hợp:

- Explain lifecycle cần quyền xem metadata index và quyền quản lý ILM theo API/version.
- Retry lifecycle cần `manage_ilm` trên index được chỉ định.
- Đọc policy cần quyền quản lý/đọc ILM tương ứng.

Không cấp quyền retry cho dashboard chỉ đọc. Tách role giám sát và role vận hành phục hồi để tránh retry ngoài quy trình.

## 21. Tổ chức Spring service

Trong Spring Boot, tách phần đọc trạng thái, đánh giá nguyên nhân và hành động retry:

- `IlmStatusMonitor`: đọc ILM status, health report và Explain API.
- `IlmIncidentClassifier`: phân loại transient step, ERROR và unmanaged index.
- `IlmPolicyInspector`: đọc policy cùng `phase_execution`.
- `IlmRecoveryService`: gọi retry sau khi có xác nhận đã sửa nguyên nhân.
- `IlmHistoryMonitor`: truy vấn lịch sử và tạo alert.

Ví dụ service định kỳ phát hiện index lỗi:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import java.io.IOException;

@Service
public class IlmStatusMonitor {
    private final ElasticsearchClient client;

    public IlmStatusMonitor(ElasticsearchClient client) {
        this.client = client;
    }

    @Scheduled(fixedDelay = 60000)
    public void inspectFailedIndices() throws IOException {
        var response = client.ilm().explainLifecycle(e -> e
            .index("orders-*")
            .onlyErrors(true)
        );

        response.indices().forEach((index, state) -> {
            // Publish an alert with index, policy, phase, action,
            // step, failedStep, and stepInfo.
            // Do not retry automatically from this monitoring job.
        });
    }
}
```

Ví dụ cần cấu hình quyền, scheduler và response model theo phiên bản Java API Client. Trong production, cân nhắc phân trang/giới hạn phạm vi index nếu cluster có số lượng index lớn.

Không gộp monitor với auto-retry. Monitoring phát hiện và cung cấp bằng chứng; recovery service chỉ thực hiện retry sau khi nguyên nhân đã được sửa và có quyết định vận hành rõ ràng.

## 22. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Index không có trong Explain result | Wildcard không bao gồm hidden index hoặc sai tên | Dùng index cụ thể hoặc `expand_wildcards=all` |
| `managed` là `false` | Chưa có policy hoặc policy setting không được áp dụng | Đọc `unmanaged_reason`, kiểm tra index settings/template |
| `step` là `check-rollover-ready` lâu | Điều kiện chưa đạt hoặc alias sai | Kiểm tra rollover condition, alias và write index |
| `step` là `complete/complete` | Chưa đủ `min_age` của phase tiếp theo | Kiểm tra `age`, `lifecycle_date` và cached phase definition |
| `step` là `ERROR` | Action thất bại | Đọc `failed_step` và `step_info`, sửa nguyên nhân rồi retry |
| `phase_execution` khác policy mới | Index đang dùng cached phase definition | Xác định thay đổi nào chỉ áp dụng ở phase tiếp theo |
| `check-migration` kéo dài | Tier node thiếu hoặc shard không allocate được | Dùng Allocation Explain API và kiểm tra capacity |
| Rollover báo alias không hợp lệ | Alias sai, duplicate hoặc nhiều write index | Sửa bootstrap/template và alias membership |
| `security_exception` | User sửa policy thiếu privilege cần thiết | Cập nhật policy bằng user có quyền phù hợp |
| `policy does not exist` | Index tham chiếu policy đã xóa/sai tên | Khôi phục policy hoặc chuyển sang policy hợp lệ |
| Disk watermark/circuit breaker | Cluster thiếu tài nguyên | Xử lý disk/heap/workload trước retry |
| Index không bị xóa dù đã quá tuổi | Step trước chưa hoàn thành hoặc delete chờ snapshot | Điều tra step tuần tự, SLM và `min_age` |
| Retry được acknowledge nhưng index vẫn lỗi | Step thất bại lại hoặc lỗi mới xuất hiện | Gọi Explain API và đọc `step_info` mới |
| Không thấy lịch sử lỗi cũ | History index bị tắt, bị xóa hoặc retention quá ngắn | Kiểm tra `indices.lifecycle.history_index_enabled` và history retention |

## 23. Checklist vận hành ILM

**Trạng thái và chẩn đoán**

- ILM operation mode đang `RUNNING`?
- Health report ILM có stagnating index?
- Đã kiểm tra `managed`, `unmanaged_reason`, `policy`?
- Đã đọc phase/action/step và các mốc thời gian?
- Đã kiểm tra `failed_step`, `step_info` và retry count?
- Đã đọc `phase_execution` thay vì chỉ nhìn policy mới?

**Policy và lifecycle age**

- Policy có tồn tại và gắn đúng index/template?
- Thay đổi policy có áp dụng ngay hay chỉ ở phase sau?
- `min_age` được tính từ rollover, creation hay origination date?
- Rollover alias và write index có đúng?
- Các action trong phase trước đã hoàn thành?

**Cluster và quyền**

- Tier node và shard allocation có đáp ứng?
- Disk watermark, heap và thread pool có ổn?
- Snapshot repository/SLM có khỏe nếu delete chờ snapshot?
- User sửa policy lần cuối có đủ quyền cho mọi action?

**Recovery và monitoring**

- Nguyên nhân đã được khắc phục trước khi retry?
- Retry chỉ được gọi khi index ở `ERROR`?
- Đã xác nhận step tiến triển sau retry?
- Có alert cho error, stagnation và retention delay?
- ILM history và cluster logs được giữ đủ lâu để điều tra?
- Move/remove/stop API có được kiểm soát như thao tác nâng cao?

## 24. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Đọc Explain API

1. Tạo một policy có hot rollover, warm migrate và delete.
2. Gắn policy vào index lab.
3. Gọi Explain API và ghi lại managed, policy, phase, action, step, age.
4. Chờ index đạt điều kiện rollover.
5. Giải thích vì sao step có thể đứng ở `check-rollover-ready` trước khi điều kiện đạt.

### Bài tập 2 — Tạo và khắc phục một lỗi ILM

Tạo một policy shrink có target shard count không hợp lệ cho index lab. Quan sát `step: ERROR`, `failed_step`, `step_info` và `phase_execution`. Sửa policy cho hợp lệ, sau đó chờ auto retry hoặc gọi Retry API. Xác nhận index rời `ERROR`.

### Bài tập 3 — Kiểm tra policy cache

1. Cho index đi vào warm phase.
2. Cập nhật warm `min_age`.
3. Đọc policy và `phase_execution`.
4. So sánh index đang ở warm với index mới đi vào warm sau thay đổi.
5. Giải thích thay đổi nào được áp dụng ngay và thay đổi nào được áp dụng về sau.

### Bài tập 4 — Điều tra rollover alias

Tạo index thiếu `index.lifecycle.rollover_alias`, quan sát lỗi. Bổ sung alias đúng, bảo đảm chỉ một write index và retry. Thử lại với data stream để so sánh quy trình bootstrap.

### Bài tập 5 — Điều tra migrate

Tạo allocation rule khiến shard không thể vào tier mong muốn. Dùng Allocation Explain API để tìm decider chặn allocation. Khôi phục node/tier hoặc rule phù hợp và quan sát ILM tiếp tục.

### Bài tập 6 — Monitoring history

Tạo data view `ilm-history-*`, hiển thị index, policy, phase, action, step, success và error details. Tạo alert khi xuất hiện event lỗi. So sánh history với Explain API sau khi index đã phục hồi.

### Câu hỏi

1. Vì sao `check-rollover-ready` không nhất thiết là lỗi?
2. Explain API cho biết những gì mà Get Policy API không cho biết?
3. `step_info` có luôn xuất hiện không?
4. `failed_step` và `step` khác nhau thế nào khi index ở ERROR?
5. Khi nào ILM tự retry?
6. Khi nào cần gọi `POST /<index>/_ilm/retry`?
7. Vì sao policy update không phải lúc nào cũng áp dụng cho phase hiện tại?
8. `min_age` được tính từ mốc nào khi index đã rollover?
9. Làm sao phân biệt ILM với Data Stream Lifecycle?
10. Vì sao ILM có thể báo security exception dù API caller có quyền retry?
11. Vì sao không nên dùng move/remove policy như cách chữa lỗi thông thường?
12. Cần theo dõi những metric nào để phát hiện retention bị trễ?

## 25. Tài liệu tham khảo chính thức

- [Index Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management): tổng quan ILM và các policy.
- [Explain lifecycle API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/explain-lifecycle): đọc lifecycle state và phase execution.
- [Retry lifecycle policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-retry): retry failed step.
- [Fix ILM errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/index-lifecycle-management-errors): lỗi rollover, migrate, permission, disk và policy.
- [Update or switch ILM policy](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/policy-updates): policy version và cached phase definition.
- [ILM phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle): phase transitions và action sequence.
- [ILM settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-lifecycle-management-settings): poll interval và history index.
- [Data Stream Lifecycle explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-explain-data-lifecycle): trạng thái Data Stream Lifecycle.
- [Monitor ILM with the history index](https://www.elastic.co/blog/elasticsearch-index-lifecycle-management-history-index): lịch sử step và alerting.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): tích hợp ILM API trong Java.

**Ghi nhớ:** Khi index không tiến triển, hãy đọc Explain API để biết policy, age, phase/action/step và phase definition thực sự đang chạy. Phân biệt step chờ điều kiện với `ERROR`; đọc `step_info` và sửa nguyên nhân trước khi retry. Policy phase được cache, nên thay đổi `min_age` hoặc action không phải lúc nào cũng áp dụng ngược cho index đang ở phase đó. Theo dõi health report và ILM history để phát hiện lỗi, xác nhận phục hồi và bảo đảm retention thực hiện đúng kế hoạch.
