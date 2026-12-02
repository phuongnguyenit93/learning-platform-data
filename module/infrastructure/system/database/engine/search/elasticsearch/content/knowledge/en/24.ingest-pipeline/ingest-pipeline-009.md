# Phiên bản pipeline, cập nhật an toàn và theo dõi hiệu năng

## 1. Vì sao cần quản lý vòng đời ingest pipeline?

Ingest pipeline là chuỗi processor được Elasticsearch chạy trước khi ghi document vào index. Pipeline có thể chuẩn hóa dữ liệu, đổi tên field, parse log, enrich metadata, tính field dẫn xuất, định tuyến document hoặc loại bỏ document không hợp lệ.

Khi pipeline đã phục vụ production, thay đổi một processor có thể ảnh hưởng đến toàn bộ luồng ghi dữ liệu:

- Field có thể đổi kiểu hoặc đổi cấu trúc.
- Một processor có thể bắt đầu từ chối document trước đây hợp lệ.
- Pipeline mới có thể tăng CPU và làm giảm ingest throughput.
- Thay đổi logic có thể làm dữ liệu mới khác cách biểu diễn với dữ liệu cũ.
- Nhiều index hoặc ứng dụng có thể đang dùng chung một pipeline ID.
- Một lần cập nhật không được kiểm soát có thể khiến mọi bulk request chuyển sang logic mới cùng lúc.

Vì vậy, pipeline cần được quản lý như một thành phần phần mềm có phiên bản, kiểm thử, phát hành, quan sát và rollback.

Elasticsearch cung cấp các cơ chế để quản lý điều này:

- Trường version và _meta trong định nghĩa pipeline để lưu phiên bản nghiệp vụ và metadata.
- Tham số if_version của Put Ingest Pipeline API để cập nhật có điều kiện, tránh ghi đè thay đổi đồng thời.
- Pipeline ID có phiên bản riêng, ví dụ orders-enrich-v1 và orders-enrich-v2, để triển khai song song.
- Ingest simulate API để kiểm thử pipeline với document mẫu.
- index.default_pipeline và index.final_pipeline để điều khiển pipeline gắn với index.
- on_failure và ignore_failure để xử lý lỗi processor.
- Node Stats API để theo dõi số document, thời gian, lỗi và trạng thái thực thi processor.

Bài thuộc chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối processor lifecycle, pipeline versioning, optimistic concurrency, rollout, rollback, failure handling, reindex/backfill, ingest node capacity và monitoring.

Sau bài học, bạn có thể:

1. Giải thích pipeline ID, version, _meta và if_version.
2. Phân biệt version metadata với concurrency control.
3. Tạo pipeline version mới mà không ghi đè pipeline đang chạy.
4. Kiểm thử processor và toàn pipeline bằng simulate API.
5. Chuyển traffic bằng request pipeline hoặc index settings.
6. Phân biệt request pipeline, default pipeline và final pipeline.
7. Xử lý lỗi bằng ignore_failure, on_failure và failure metadata.
8. Rollback cấu hình pipeline an toàn.
9. Đánh giá tác động của pipeline change lên document đã index.
10. Backfill dữ liệu bằng Reindex API có kiểm soát.
11. Theo dõi processor count, time, failures và ingest node capacity.
12. Tối ưu grok, script, enrich, foreach, bulk và concurrency.

**Nguyên tắc phát hành:** tạo phiên bản mới, kiểm thử với dữ liệu đại diện, chuyển một phần traffic, quan sát số liệu, rồi mới mở rộng. Nếu có sự cố, chuyển traffic về pipeline đã biết hoạt động tốt.

## 2. Pipeline chạy ở đâu trong luồng indexing?

### 2.1. Vị trí của ingest pipeline

Ingest pipeline chạy trước khi document được ghi vào shard. Node có ingest role tiếp nhận request và thực thi processor; sau đó document đã được xử lý mới tiếp tục tới bước indexing.

~~~mermaid
flowchart TD
    A["Ứng dụng gửi Index / Bulk request"] --> B["Ingest node nhận document"]
    B --> C["Request pipeline nếu có"]
    C --> D["Default pipeline nếu không có request pipeline"]
    D --> E["Final pipeline nếu được cấu hình"]
    E --> F["Indexing và routing tới shard"]
    F --> G["Document được lưu trong index"]
~~~

Sơ đồ thể hiện luồng logic phổ biến. Khi request chỉ định pipeline cụ thể, pipeline đó thay thế default pipeline. Nếu không chỉ định request pipeline, Elasticsearch dùng index.default_pipeline nếu có. Sau đó index.final_pipeline luôn được thực thi nếu được cấu hình.

### 2.2. Ba cách gắn pipeline

| Cách gắn | Cấu hình | Hành vi |
|---|---|---|
| Request pipeline | Tham số pipeline trong Index/Bulk request | Pipeline được request chỉ định |
| Default pipeline | index.default_pipeline | Tự chạy khi request không chỉ định pipeline |
| Final pipeline | index.final_pipeline | Luôn chạy sau request/default pipeline |

Request có thể dùng pipeline=_none để bỏ qua default pipeline. Cách này không bỏ qua final pipeline.

Final pipeline hữu ích cho các bước bắt buộc như chuẩn hóa trường kiểm toán hoặc gắn metadata do platform quản lý. Quyền cập nhật index settings và quyền thay pipeline cần được kiểm soát chặt để tránh vô tình vô hiệu hóa logic bắt buộc.

### 2.3. Pipeline processor và pipeline lồng nhau

Một pipeline có thể gọi pipeline khác thông qua pipeline processor. Cách này giúp tái sử dụng các bước chuẩn hóa chung:

~~~json
{
  "processors": [
    {
      "pipeline": {
        "name": "common-normalization-v1"
      }
    },
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 2
      }
    }
  ]
}
~~~

Không tạo vòng lặp pipeline A gọi B rồi B gọi lại A. Pipeline lồng nhau cũng làm tăng số processor thực thi và cần được tính trong performance budget.

## 3. Định nghĩa pipeline có version và metadata

### 3.1. Pipeline ID và version là hai khái niệm khác nhau

Pipeline ID là tên định danh mà request hoặc index settings tham chiếu, ví dụ orders-enrich-v2.

Trường version trong body là số phiên bản để hệ thống triển khai bên ngoài theo dõi revision pipeline. Elasticsearch không diễn giải ý nghĩa nghiệp vụ của con số này. Khi cập nhật có dùng if_version, Elasticsearch kiểm tra version hiện tại và tự tăng version sau lần cập nhật thành công. Nếu cập nhật không dùng if_version, hệ thống triển khai có thể đặt version theo quy ước release của mình.

Ví dụ:

~~~http
PUT _ingest/pipeline/orders-enrich-v1
Content-Type: application/json

{
  "description": "Chuẩn hóa đơn hàng và tính field dẫn xuất",
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-104",
    "released_at": "2026-11-29",
    "schema_version": 1
  },
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 1
      }
    }
  ]
}
~~~

Các trường có ý nghĩa:

- description: mô tả mục đích pipeline.
- version: số phiên bản để hệ thống triển khai theo dõi revision.
- _meta: metadata tùy ý phục vụ quản trị, owner, change ID, schema version hoặc release note.
- processors: danh sách processor chạy theo thứ tự.

_meta không thay thế version và không được dùng như cơ chế concurrency control.

### 3.2. Xem pipeline hiện tại

~~~http
GET _ingest/pipeline/orders-enrich-v1
~~~

Response trả về định nghĩa pipeline, bao gồm description, version, _meta và processors. Dùng API này để xác nhận nội dung thực tế đang lưu trên cluster trước khi phát hành thay đổi.

Có thể lấy nhiều pipeline cùng lúc:

~~~http
GET _ingest/pipeline/orders-enrich-v1,orders-enrich-v2
~~~

Không dựa vào file cấu hình trong repository để kết luận cluster đã nhận phiên bản mới. Luôn đọc lại từ Elasticsearch sau khi deploy.

### 3.3. Version metadata không phải optimistic locking

Có hai nhu cầu khác nhau:

- **version:** giúp người vận hành biết pipeline logic đang ở revision nào.
- **if_version:** yêu cầu Elasticsearch chỉ cập nhật nếu version hiện tại của pipeline khớp giá trị mong đợi.

Nếu hai người cùng đọc version 3, người thứ nhất cập nhật thành version 4. Người thứ hai gửi request với if_version=3 thì cập nhật bị từ chối thay vì âm thầm ghi đè revision mới.

Ví dụ cập nhật có điều kiện. Giả sử GET pipeline cho biết version hiện tại là 3:

~~~http
PUT _ingest/pipeline/orders-enrich?if_version=3
Content-Type: application/json

{
  "description": "Chuẩn hóa đơn hàng revision 4",
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-108"
  },
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 4
      }
    }
  ]
}
~~~

if_version là điều kiện dựa trên version pipeline đang lưu. Nếu version không khớp, request không được áp dụng. Khi cập nhật thành công, Elasticsearch tăng version; hãy GET pipeline để xác nhận version mới. Hãy đọc lại pipeline và giải quyết thay đổi đồng thời trước khi thử lại.

Tránh gửi update không cần thiết vì một lần cập nhật có điều kiện thành công sẽ tăng version. Gắn version với revision đã review và phát hành.

### 3.4. Khi nào dùng cùng ID, khi nào dùng ID mới?

| Chiến lược | Ưu điểm | Rủi ro / giới hạn |
|---|---|---|
| Cập nhật cùng pipeline ID với if_version | Giữ nguyên tham chiếu từ index/app | Tất cả traffic dùng ID đó nhận nội dung mới sau update |
| Tạo pipeline ID mới theo version | Có thể test và chạy song song; rollback bằng đổi tham chiếu | Cần cập nhật request hoặc index setting |
| Pipeline chung được gọi lồng nhau | Tái sử dụng logic chuẩn hóa | Thay pipeline chung có thể ảnh hưởng nhiều pipeline cha |

Với thay đổi có ảnh hưởng lớn, versioned ID như orders-enrich-v1 và orders-enrich-v2 giúp triển khai an toàn hơn. Với thay đổi nhỏ, đã kiểm thử và có một điểm quản lý duy nhất, cập nhật cùng ID bằng if_version có thể phù hợp.

## 4. Thiết kế pipeline có thể phát hành an toàn

### 4.1. Tách pipeline theo trách nhiệm

Không nên đặt toàn bộ logic ingest vào một pipeline khổng lồ. Có thể chia theo trách nhiệm:

- common-normalization-v1: trim, lowercase, chuẩn hóa chuỗi.
- orders-validate-v1: kiểm tra field bắt buộc.
- orders-enrich-v2: enrich dữ liệu và tính field dẫn xuất.
- orders-route-v1: định tuyến theo điều kiện nghiệp vụ.
- orders-final-v1: các bước bắt buộc ở cuối luồng.

Pipeline cha gọi các pipeline con qua pipeline processor. Chỉ tách khi ranh giới trách nhiệm rõ và có lợi ích tái sử dụng; quá nhiều tầng lồng nhau làm việc debug và đo latency khó hơn.

### 4.2. Ưu tiên processor khai báo

Dùng processor có sẵn khi đủ đáp ứng:

| Nhu cầu | Processor thường dùng |
|---|---|
| Gán giá trị | set |
| Đổi tên field | rename |
| Xóa field | remove |
| Chuẩn hóa kiểu hoặc cấu trúc | convert, trim, lowercase |
| Parse timestamp | date |
| Parse chuỗi theo pattern | grok |
| Parse chuỗi theo delimiter cố định | dissect |
| Duyệt phần tử array | foreach |
| Biến đổi tùy chỉnh | script |
| Gọi pipeline dùng chung | pipeline |
| Bỏ document theo điều kiện | drop |
| Đổi index đích | reroute |
| Bổ sung dữ liệu tham chiếu | enrich |

Processor chuyên biệt thường dễ đọc và đo lường hơn script tổng quát. Chỉ dùng Painless khi logic không được processor có sẵn đáp ứng hợp lý.

### 4.3. Thiết kế idempotent

Pipeline idempotent tạo kết quả ổn định khi cùng một document đi qua pipeline nhiều lần. Điều này quan trọng khi retry, reindex hoặc backfill.

Ví dụ:

- Gán field chuẩn hóa từ field nguồn, không nối chuỗi lặp lại mỗi lần chạy.
- Kiểm tra field trước khi rename.
- Không cộng thêm giá trị vào field đã được tính nếu lần chạy sau sẽ cộng lần nữa.
- Dùng marker schema version để biết document đã qua logic nào.
- Thiết kế script xử lý được field null/missing.

Ví dụ không idempotent:

~~~painless
ctx.title = ctx.title + " processed";
~~~

Chạy hai lần sẽ tạo "processed processed".

Ví dụ ổn định hơn:

~~~painless
if (ctx.title != null) {
  ctx.normalized_title = ctx.title.toLowerCase().trim();
}
~~~

normalized_title được tính lại từ title gốc nên không tích lũy thay đổi qua mỗi lần chạy.

### 4.4. Giữ hợp đồng mapping ổn định

Pipeline có thể tạo field mới hoặc thay đổi kiểu dữ liệu. Trước khi rollout, kiểm tra:

- Field đích có mapping đúng kiểu.
- Không ghi string vào field long/date.
- Không tạo object ở nơi mapping là scalar.
- Không đổi scalar thành array ngoài dự kiến.
- Field bắt buộc có giá trị hợp lệ.
- Dynamic mapping không tạo hàng loạt field không kiểm soát.
- Field dẫn xuất có ý nghĩa nhất quán giữa document cũ và mới.

Pipeline không thay thế mapping. Processor có thể biến đổi dữ liệu nhưng mapping vẫn quyết định cách Elasticsearch index giá trị cuối cùng.

## 5. Kiểm thử pipeline bằng simulate API

### 5.1. Simulate pipeline đã lưu

API:

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-101",
        "title": "  Tai Nghe Bluetooth  ",
        "gross_minor": 1200000,
        "cost_minor": 800000,
        "status": "paid"
      }
    }
  ]
}
~~~

Simulate chạy pipeline với document giả lập và trả kết quả sau xử lý. Nó không ghi document vào index.

### 5.2. Verbose mode

Bật verbose để xem kết quả sau từng processor:

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate?verbose=true
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-101",
        "title": "  Tai Nghe Bluetooth  ",
        "gross_minor": 1200000,
        "cost_minor": 800000
      }
    }
  ]
}
~~~

Verbose response giúp xác định processor nào tạo field sai hoặc làm mất dữ liệu. Nó tạo response lớn hơn, vì vậy chỉ nên dùng với tập document nhỏ trong kiểm thử/debug.

### 5.3. Simulate pipeline chưa lưu

Có thể truyền định nghĩa pipeline trực tiếp vào simulate API:

~~~http
POST _ingest/pipeline/_simulate
Content-Type: application/json

{
  "pipeline": {
    "description": "Pipeline thử nghiệm chưa phát hành",
    "processors": [
      {
        "trim": {
          "field": "title"
        }
      },
      {
        "lowercase": {
          "field": "title"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "title": "  Wireless Headphones  "
      }
    }
  ]
}
~~~

Cách này phù hợp để thử logic trước khi tạo pipeline ID chính thức.

### 5.4. Bộ test case tối thiểu

Không chỉ test một document chuẩn. Hãy có các trường hợp:

| Trường hợp | Dữ liệu | Điều cần xác minh |
|---|---|---|
| Happy path | Đủ mọi field hợp lệ | Giá trị chuẩn hóa đúng |
| Missing optional | Thiếu field không bắt buộc | Pipeline tiếp tục đúng |
| Missing required | Thiếu ID hoặc timestamp bắt buộc | on_failure/validation đúng |
| Null | Field có giá trị null | Không phát sinh lỗi ngoài ý muốn |
| Wrong type | Số được gửi thành chuỗi | Convert hoặc xử lý lỗi đúng |
| Empty string | Chuỗi rỗng/space | Chuẩn hóa đúng |
| Large payload | Array/object lớn | Không tạo chi phí bất thường |
| Duplicate input | Document đã có field dẫn xuất | Không nhân đôi dữ liệu |
| Malformed timestamp | Date không parse được | Failure path và error metadata đúng |
| Unknown category | Giá trị ngoài danh sách | Fallback hoặc reject đúng |

### 5.5. Simulate không thay thế kiểm thử tích hợp

Simulate xác minh processor logic và output. Nó không kiểm tra toàn bộ hành vi của index mapping, shard routing, bulk concurrency, dynamic mapping, ingest node pressure hoặc quyền của ứng dụng.

Sau simulate, cần test trên index canary có mapping tương đương production, rồi mới rollout.

## 6. Xử lý lỗi processor

### 6.1. Failure có thể làm request indexing thất bại

Nếu processor gặp lỗi và không có cấu hình xử lý lỗi, ingest request có thể thất bại cho document đó. Trong Bulk API, cần đọc kết quả từng item; một request bulk có thể có item thành công và item lỗi.

Không chỉ kiểm tra HTTP status của toàn bulk response. Hãy kiểm tra trường errors và từng item status/error.

### 6.2. ignore_failure

ignore_failure=true cho phép pipeline tiếp tục khi processor đó lỗi:

~~~json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{TIMESTAMP_ISO8601:timestamp} %{LOGLEVEL:level} %{GREEDYDATA:body}"
    ],
    "ignore_failure": true
  }
}
~~~

Dùng khi processor mang tính best-effort và document vẫn hợp lệ nếu bước đó không thành công. Không dùng ignore_failure để che lỗi dữ liệu bắt buộc hoặc làm mất dấu lỗi parse.

### 6.3. on_failure ở cấp processor

Processor có thể khai báo on_failure để xử lý lỗi cục bộ:

~~~json
{
  "date": {
    "field": "event_time",
    "formats": [
      "ISO8601"
    ],
    "target_field": "@timestamp",
    "on_failure": [
      {
        "set": {
          "field": "ingest_error",
          "value": "invalid event_time"
        }
      },
      {
        "set": {
          "field": "ingest_status",
          "value": "quarantined"
        }
      }
    ]
  }
}
~~~

Sau khi xử lý on_failure của processor, pipeline có thể tiếp tục với processor kế tiếp. Hãy xác định rõ document được giữ lại với trạng thái lỗi, chuyển sang index quarantine hay bị loại bỏ.

### 6.4. on_failure ở cấp pipeline

Pipeline có thể có on_failure chung để xử lý lỗi không được processor xử lý cục bộ:

~~~http
PUT _ingest/pipeline/orders-safe-v1
Content-Type: application/json

{
  "description": "Pipeline có xử lý lỗi chung",
  "processors": [
    {
      "convert": {
        "field": "gross_minor",
        "type": "long"
      }
    },
    {
      "date": {
        "field": "event_time",
        "formats": [
          "ISO8601"
        ],
        "target_field": "@timestamp"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest_status",
        "value": "failed"
      }
    },
    {
      "set": {
        "field": "ingest_error_message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest_error_processor",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    }
  ]
}
~~~

Failure metadata hữu ích gồm:

- _ingest.on_failure_message
- _ingest.on_failure_processor_type
- _ingest.on_failure_processor_tag
- _ingest.on_failure_pipeline

Dùng metadata để ghi nhận lỗi hoặc định tuyến document tới nơi cách ly. Không đưa toàn bộ thông báo lỗi nội bộ ra API public nếu có thể chứa thông tin nhạy cảm.

### 6.5. tag processor để quan sát

Gắn tag giúp nhận diện processor trong verbose simulation và processor stats:

~~~json
{
  "date": {
    "tag": "parse-event-time",
    "field": "event_time",
    "formats": [
      "ISO8601"
    ],
    "target_field": "@timestamp"
  }
}
~~~

Dùng tag ổn định, có ý nghĩa và không trùng lặp trong cùng pipeline nếu có thể. Tag tốt giúp dashboard xác định processor chậm hoặc thường xuyên lỗi.

### 6.6. Phân biệt bỏ qua lỗi, cách ly và drop

| Cách xử lý | Kết quả | Khi phù hợp |
|---|---|---|
| ignore_failure | Bỏ qua lỗi processor và tiếp tục | Bước tùy chọn, dữ liệu vẫn dùng được |
| processor on_failure | Xử lý lỗi tại processor đó | Lỗi có fallback cục bộ |
| pipeline on_failure | Xử lý lỗi chưa được xử lý trong pipeline | Chính sách lỗi chung |
| quarantine index | Lưu document lỗi để điều tra | Không được mất dữ liệu đầu vào |
| drop processor | Không index document | Document không được phép lưu hoặc không cần thiết |

Không dùng drop để che dữ liệu sai. Nếu cần audit, hãy lưu thông tin lỗi theo chính sách retention trước khi loại document.

## 7. Cập nhật an toàn với versioned pipeline IDs

### 7.1. Tạo v2 song song với v1

Giả sử v1 chuẩn hóa title và gán ingest schema version 1. Phiên bản v2 bổ sung margin và trạng thái mặc định:

~~~http
PUT _ingest/pipeline/orders-enrich-v2
Content-Type: application/json

{
  "description": "Order enrichment revision 2",
  "version": 2,
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-112",
    "schema_version": 2,
    "supersedes": "orders-enrich-v1"
  },
  "processors": [
    {
      "trim": {
        "tag": "trim-title",
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "tag": "normalize-title",
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "script": {
        "tag": "calculate-margin",
        "lang": "painless",
        "source": """
          if (ctx.gross_minor != null && ctx.cost_minor != null) {
            ctx.margin_minor = ctx.gross_minor - ctx.cost_minor;
          }

          if (ctx.status == null) {
            ctx.status = 'pending';
          }

          ctx.ingest_schema_version = 2;
        """
      }
    }
  ]
}
~~~

Giữ v1 tồn tại trong suốt thời gian canary và rollout. Đừng xóa pipeline cũ ngay sau khi tạo v2.

### 7.2. Test v2 với nhiều document

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate?verbose=true
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-201",
        "title": "  TAI NGHE BLUETOOTH  ",
        "gross_minor": 1200000,
        "cost_minor": 800000,
        "status": "paid"
      }
    },
    {
      "_source": {
        "order_id": "o-202",
        "title": "Chuột không dây",
        "gross_minor": 450000,
        "cost_minor": 260000
      }
    },
    {
      "_source": {
        "order_id": "o-203",
        "title": "Bàn phím cơ"
      }
    }
  ]
}
~~~

Kiểm tra:

- Title được trim và lowercase.
- Margin chỉ được tạo khi đủ gross_minor và cost_minor.
- Status mặc định là pending khi thiếu.
- Schema version là 2.
- Document thiếu giá trị tùy chọn vẫn đi qua pipeline.
- Không có field bị đổi kiểu hoặc xóa ngoài ý muốn.

### 7.3. Dùng canary index

Tạo một index canary với mapping tương đương index production và gắn v2 làm default pipeline:

~~~http
PUT orders-canary
Content-Type: application/json

{
  "settings": {
    "index.default_pipeline": "orders-enrich-v2"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "gross_minor": {
        "type": "long"
      },
      "cost_minor": {
        "type": "long"
      },
      "margin_minor": {
        "type": "long"
      },
      "status": {
        "type": "keyword"
      },
      "ingest_schema_version": {
        "type": "integer"
      }
    }
  }
}
~~~

Index thử một số document đại diện vào canary. Xác nhận document đã được xử lý và mapping nhận đúng kiểu. Không gửi dữ liệu nhạy cảm production vào canary nếu môi trường đó không có cùng quyền và chính sách bảo vệ.

### 7.4. Chuyển traffic qua request pipeline

Ứng dụng có thể chỉ định pipeline cụ thể trên request:

~~~http
POST orders-write/_bulk?pipeline=orders-enrich-v2
Content-Type: application/x-ndjson

{"index":{"_id":"o-301"}}
{"order_id":"o-301","title":"  Tai nghe Bluetooth  ","gross_minor":1200000,"cost_minor":800000}
{"index":{"_id":"o-302"}}
{"order_id":"o-302","title":"Loa mini","gross_minor":780000,"cost_minor":500000}
~~~

Cách này phù hợp khi muốn rollout theo service, tenant hoặc tỷ lệ traffic do ứng dụng kiểm soát. Hãy bảo đảm mọi writer đã dùng pipeline mới trước khi coi rollout hoàn tất.

### 7.5. Chuyển default pipeline ở index

Nếu muốn index tự áp dụng pipeline mới cho mọi writer không chỉ định pipeline:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "default_pipeline": "orders-enrich-v2"
  }
}
~~~

Default pipeline được cấu hình ở index cụ thể. Nếu alias write trỏ tới index vật lý, settings cần được cập nhật trên write index thực tế. Khi rollover sang backing index mới, phải bảo đảm template hoặc quy trình tạo index đặt đúng default/final pipeline.

### 7.6. Final pipeline cho bước bắt buộc

Ví dụ cấu hình final pipeline:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "final_pipeline": "orders-audit-final-v1"
  }
}
~~~

Final pipeline luôn chạy sau request/default pipeline. Request parameter pipeline=_none không bỏ qua final pipeline.

Hãy dùng final pipeline cho bước thật sự bắt buộc. Nếu final pipeline chứa logic nặng, mọi write path vào index đều chịu chi phí đó.

## 8. Rollback và quản lý thay đổi đồng thời

### 8.1. Rollback khi dùng versioned IDs

Nếu đang dùng v1 và v2 song song, rollback chỉ cần đổi tham chiếu về v1.

Rollback request-based:

~~~http
POST orders-write/_bulk?pipeline=orders-enrich-v1
Content-Type: application/x-ndjson

{"index":{"_id":"o-401"}}
{"order_id":"o-401","title":"Tai nghe"}
~~~

Rollback default pipeline:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "default_pipeline": "orders-enrich-v1"
  }
}
~~~

Không xóa v2 ngay. Giữ lại để điều tra, so sánh và hỗ trợ các request đang chạy. Chỉ dọn sau khi hết thời gian rollback và đã xác nhận không còn index/app tham chiếu.

### 8.2. Rollback không đảo ngược document đã index

Đổi default pipeline về v1 chỉ ảnh hưởng document ghi mới. Document đã được v2 biến đổi vẫn giữ dữ liệu theo v2.

Nếu cần sửa dữ liệu đã ghi:

- Xác định phạm vi document có schema version 2.
- Viết pipeline sửa dữ liệu hoặc reindex sang index mới.
- Test trên bản sao hoặc tập nhỏ.
- Kiểm tra mapping và duplicate behavior.
- Có kế hoạch rollback dữ liệu/alias.

Không giả định rollback pipeline ID sẽ tự khôi phục nội dung document cũ.

### 8.3. Cập nhật cùng ID với if_version

Nếu tổ chức cập nhật một ID tại chỗ, luôn đọc version hiện tại trước khi chỉnh sửa:

~~~http
GET _ingest/pipeline/orders-enrich
~~~

Sau đó dùng version đã đọc làm điều kiện:

~~~http
PUT _ingest/pipeline/orders-enrich?if_version=7
Content-Type: application/json

{
  "description": "Revision 8",
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 8
      }
    }
  ]
}
~~~

Nếu request bị từ chối do version đã đổi, không bỏ if_version rồi gửi lại một cách mù quáng. Đọc pipeline mới nhất, so sánh diff và hợp nhất thay đổi cần thiết.

### 8.4. Quy trình rollback

1. Dừng mở rộng traffic sang phiên bản mới.
2. Chuyển request pipeline hoặc default_pipeline về phiên bản ổn định trước đó.
3. Xác nhận GET pipeline và index settings.
4. Gửi một batch nhỏ để xác nhận write path.
5. Theo dõi ingest failures và processor latency.
6. Xác định document đã bị biến đổi bởi phiên bản lỗi.
7. Lập kế hoạch backfill/reindex riêng nếu cần sửa dữ liệu cũ.
8. Giữ pipeline lỗi ở trạng thái không được tham chiếu cho tới khi điều tra xong.

## 9. default_pipeline, final_pipeline và Bulk API

### 9.1. Ưu tiên rõ ràng

| Request/index setting | Pipeline chạy |
|---|---|
| Request có pipeline=p-v2 | p-v2, sau đó final pipeline nếu có |
| Request không có pipeline, index có default=p-v1 | p-v1, sau đó final pipeline |
| Request có pipeline=_none | Bỏ qua default, vẫn chạy final nếu có |
| Index không có default/final và request không chỉ định | Không chạy ingest pipeline |

### 9.2. Bulk item và pipeline

Tham số pipeline ở URL Bulk API áp dụng cho các thao tác phù hợp trong request. Nếu các item cần pipeline khác nhau, thiết kế request hoặc tách batch theo pipeline để tránh nhầm lẫn.

Một bulk response có thể có errors=true dù một số item thành công. Ứng dụng phải kiểm tra từng item và quyết định retry riêng cho document lỗi.

### 9.3. Reindex có pipeline đích

Reindex có thể dùng pipeline ở destination:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "orders-v1"
  },
  "dest": {
    "index": "orders-v2",
    "pipeline": "orders-enrich-v2"
  }
}
~~~

Pipeline áp dụng trong lúc document được ghi sang index đích. Nếu index đích còn có default/final pipeline, cần kiểm tra thứ tự và cấu hình thực tế để tránh xử lý trùng lặp.

Reindex là một workload lớn. Dùng slices, requests_per_second và batch sizing theo năng lực cluster; theo dõi task API và ingest stats trong suốt quá trình.

## 10. Theo dõi hiệu năng pipeline

### 10.1. Node Stats API

Dùng:

~~~http
GET _nodes/stats/ingest
~~~

API trả ingest stats theo node. Các trường tổng quan thường gồm:

- count: số document đã đi qua ingest pipeline.
- time_in_millis: tổng thời gian thực thi ingest được ghi nhận.
- current: số document đang được xử lý tại thời điểm lấy snapshot.
- failed: số lần xử lý ingest thất bại.

Stats theo pipeline và processor có thể bao gồm:

- Pipeline count/time/current/failed.
- Processor type và tag.
- Processor count/time_in_millis/current/failed.

Cấu trúc chi tiết phụ thuộc phiên bản Elasticsearch. Đọc toàn bộ response hoặc dùng filter_path phù hợp với phiên bản đang chạy.

### 10.2. Lấy số liệu gọn

~~~http
GET _nodes/stats/ingest?filter_path=nodes.*.name,nodes.*.ingest
~~~

Có thể lấy số liệu định kỳ để tính delta giữa hai lần đọc:

- Delta count: số document mới được xử lý.
- Delta time_in_millis: tổng thời gian tăng thêm.
- Delta failed: số lỗi mới.
- current: số document đang chạy tại thời điểm snapshot.

Nếu count tăng 10.000 và time tăng 20.000 ms trong cùng khoảng đo, trung bình tích lũy là khoảng 2 ms/document trong cửa sổ đó. Đây chỉ là average, không phải p95/p99 latency.

### 10.3. Processor-level stats

Gắn tag cho processor quan trọng, sau đó xem pipeline stats:

~~~http
GET _nodes/stats/ingest
~~~

So sánh time_in_millis/count theo processor để tìm bước tiêu tốn nhiều thời gian trung bình. Một processor có thời gian trung bình thấp nhưng chạy rất nhiều lần vẫn có thể chiếm phần lớn tổng CPU.

Không so sánh count giữa hai processor nếu chúng chạy trong các nhánh điều kiện khác nhau hoặc một processor có thể được gọi qua pipeline lồng nhau.

### 10.4. Theo dõi failures

Theo dõi:

- ingest.failed tăng đột biến.
- Processor failed theo tag.
- Bulk item errors.
- Số document vào quarantine.
- Tỷ lệ document thiếu field sau pipeline.
- Tỷ lệ document bị drop.
- Mapping conflicts hoặc indexing failures sau ingest.

Một pipeline có thể không báo ingest failure nếu ignore_failure hoặc on_failure đã xử lý. Vì vậy, metrics failure cần đi kèm business validation và kiểm tra output.

### 10.5. Monitoring theo thời gian

Node Stats API cung cấp snapshot counters. Để xem xu hướng, thu thập định kỳ vào hệ thống monitoring hoặc dùng Stack Monitoring/metrics pipeline phù hợp.

Theo dõi theo node vì ingest workload có thể không phân bố đều. Một node ingest chuyên dụng có thể quá tải dù các data nodes còn rảnh.

## 11. Tối ưu processor và ingest throughput

### 11.1. Chọn processor theo cấu trúc dữ liệu

- Dữ liệu có delimiter cố định: ưu tiên dissect thay vì grok regex phức tạp.
- Dữ liệu log có format biến động: grok phù hợp nhưng cần giới hạn pattern.
- Chuẩn hóa đơn giản: trim, lowercase, set, rename, remove.
- Logic tính toán nhỏ: script processor.
- Enrich dữ liệu tham chiếu: enrich processor hoặc enrichment service phù hợp.
- Array nhỏ: foreach; array lớn cần cân nhắc chi phí từng phần tử.

### 11.2. Grok và regex

Grok hữu ích nhưng pattern phức tạp có thể tốn CPU. Tránh regex có backtracking khó kiểm soát hoặc pattern quá rộng.

Thực hành:

- Dùng pattern cụ thể.
- Kiểm thử cả input đúng và input lỗi.
- Không parse lại cùng một field nhiều lần.
- Nếu cấu trúc cố định, xem xét dissect.
- Đặt tag để theo dõi thời gian processor.
- Giới hạn độ dài input nếu ứng dụng có thể kiểm soát.

### 11.3. Script processor

Script processor linh hoạt nhưng chạy Painless cho từng document. Hãy:

- Truyền biến bằng params.
- Tránh vòng lặp lồng nhau.
- Tránh tạo Map/List lớn không cần thiết.
- Kiểm tra null/missing.
- Không đọc/ghi field lặp lại nhiều lần.
- Đặt script source ổn định để tái sử dụng compiled script.
- Dùng processor built-in nếu có thể.

### 11.4. Enrich processor

Enrich processor có thể tra cứu dữ liệu từ enrich index. Enrich policy cần được execute để tạo enrich index trước khi pipeline sử dụng dữ liệu mới.

Khi cập nhật dữ liệu enrich:

1. Cập nhật source index.
2. Execute lại enrich policy.
3. Xác nhận enrich index được tạo thành công.
4. Kiểm tra pipeline bằng simulate.
5. Theo dõi latency và kích thước dữ liệu enrich.

Enrich có thể tăng chi phí CPU/memory và cần quản lý lifecycle riêng. Không chạy execute policy liên tục sau mỗi document.

### 11.5. Giới hạn foreach và pipeline nesting

foreach thực thi processor con trên từng phần tử array/object. Chi phí tăng theo số phần tử và số processor con.

Pipeline lồng nhau làm tăng tổng số processor. Hãy giới hạn:

- Độ sâu pipeline.
- Số phần tử array.
- Số processor mỗi pipeline.
- Số bước script/grok/enrich.
- Số lần lặp cùng một biến đổi.

### 11.6. Bulk và concurrency

Để tăng throughput:

- Dùng Bulk API thay vì một request cho mỗi document.
- Điều chỉnh batch size theo kích thước payload và latency.
- Tăng concurrency từ từ, theo dõi CPU và queue.
- Không gửi quá nhiều batch song song khiến ingest node bị quá tải.
- Dùng backpressure khi failures, rejections hoặc latency tăng.
- Cân nhắc refresh interval khi ingest lượng lớn.
- Theo dõi merge pressure trên data nodes sau indexing.

Batch quá nhỏ làm tăng overhead network/request; batch quá lớn có thể gây memory pressure và latency cao. Đo theo kích thước document thực tế.

### 11.7. Dedicated ingest nodes

Cluster có thể dùng dedicated ingest nodes với node role ingest để tách CPU cho pipeline khỏi data nodes. Cân nhắc khi:

- Grok/script/enrich tiêu tốn CPU đáng kể.
- Ingest throughput ảnh hưởng search latency.
- Cần scale pipeline workload độc lập.
- Muốn giới hạn tài nguyên cho ingestion.

Dedicated ingest nodes không tự động làm pipeline nhanh hơn nếu bottleneck nằm ở data node indexing, disk hoặc merge. Theo dõi toàn luồng trước khi thay topology.

## 12. Pipeline update không tự sửa document cũ

### 12.1. Pipeline chỉ chạy khi document đi qua ingest

Khi thay pipeline definition, các document đã được index không tự động chạy lại. Chỉ document được gửi qua pipeline sau thay đổi mới nhận logic mới.

Nếu muốn dữ liệu cũ có field mới hoặc định dạng mới, cần:

- Reindex sang index mới với pipeline mới.
- Update By Query nếu logic có thể sửa trực tiếp document.
- Một batch job đọc/ghi lại document qua pipeline.
- Giữ dữ liệu cũ nếu schema mới chỉ áp dụng cho document mới.

### 12.2. Reindex blue-green

Một quy trình an toàn:

1. Tạo index đích với mapping mới.
2. Tạo pipeline version mới.
3. Reindex dữ liệu nguồn sang đích qua pipeline mới.
4. Kiểm tra số document, mapping, lỗi và kết quả mẫu.
5. Đồng bộ phần dữ liệu phát sinh trong lúc backfill theo chiến lược phù hợp.
6. Chuyển write/read alias khi đã xác nhận.
7. Giữ index cũ để rollback theo thời hạn đã định.

Không chuyển alias chỉ vì task reindex báo completed. Cần kiểm tra document count, dữ liệu lỗi, mapping và consistency.

### 12.3. Update By Query có pipeline

Update By Query có thể chạy một ingest pipeline trên các document được chọn bằng query. Truyền pipeline ID qua query parameter:

~~~http
POST orders-write/_update_by_query?pipeline=orders-enrich-v2&requests_per_second=200
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "ingest_schema_version": 1 } }
      ]
    }
  }
}
~~~

Request này chọn các document schema version 1 và đưa chúng qua pipeline v2. Tham số pipeline chỉ định pipeline được dùng cho lần cập nhật; index final pipeline vẫn chạy nếu được cấu hình. Có thể giới hạn tốc độ bằng requests_per_second và theo dõi task khi chạy dài.

Update By Query phù hợp khi muốn cập nhật tại chỗ các document khớp query. Reindex sang index đích phù hợp hơn khi cần đổi mapping, tạo index mới để kiểm tra, giữ index nguồn cho rollback hoặc chuyển alias sau khi backfill. Cả hai đều phải được kiểm thử với dữ liệu đại diện và giới hạn tải.

## 13. Quản trị pipeline như code

### 13.1. Lưu định nghĩa trong version control

Mỗi pipeline nên có file cấu hình riêng trong repository triển khai, ví dụ:

~~~text
ingest/
  common-normalization-v1.json
  orders-enrich-v1.json
  orders-enrich-v2.json
  orders-final-v1.json
~~~

Quy trình CI/CD có thể:

1. Validate JSON.
2. Kiểm tra ID, version và _meta.
3. Kiểm thử pipeline bằng simulate trên môi trường test.
4. Review diff giữa revision.
5. Deploy pipeline ID mới.
6. Verify GET pipeline.
7. Canary traffic.
8. Promote default/request pipeline.
9. Theo dõi ingest stats.
10. Giữ phiên bản cũ cho rollback.

Không để nhiều pipeline có cùng ID được deploy từ các nhánh release khác nhau mà không có concurrency guard.

### 13.2. Metadata hữu ích

Có thể lưu:

- owner/team.
- change_id/ticket.
- version.
- schema_version.
- created_by hoặc source revision.
- release date.
- supersedes.
- compatibility notes.

Không lưu secret hoặc thông tin cá nhân trong _meta. Metadata pipeline không phải nơi quản lý credential.

### 13.3. Kiểm tra drift

Định kỳ GET pipeline từ cluster và so sánh với định nghĩa trong version control. Drift có thể xuất hiện khi người vận hành sửa trực tiếp qua Dev Tools hoặc một deployment khác.

Nếu phát hiện drift:

- Không tự động ghi đè.
- So sánh nội dung.
- Xác định thay đổi có chủ đích hay ngoài quy trình.
- Tạo revision mới từ trạng thái đã thống nhất.
- Dùng if_version nếu cập nhật cùng ID.

## 14. REST lab: phát hành v1, rollout v2, theo dõi và rollback

Lab dùng index đơn hàng giả. Cần Elasticsearch endpoint HTTPS và API key có quyền quản lý ingest pipelines, tạo index, ghi bulk, đọc node stats và update index settings.

### 14.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_orders_pipeline_009"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác; không xóa dữ liệu không rõ quyền sở hữu.

### 14.2. Tạo pipeline v1

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize order title - revision 1",
    "version": 1,
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-1",
      "schema_version": 1
    },
    "processors": [
      {
        "trim": {
          "tag": "trim-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "lowercase-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "set": {
          "tag": "set-schema-version",
          "field": "ingest_schema_version",
          "value": 1
        }
      }
    ]
  }'
~~~

### 14.3. Kiểm tra pipeline v1

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Xác nhận version=1, tags và processors đúng như định nghĩa.

### 14.4. Simulate v1

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab-orders-v1/_simulate?verbose=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-001",
          "title": "  TAI NGHE BLUETOOTH  "
        }
      },
      {
        "_source": {
          "order_id": "o-002"
        }
      }
    ]
  }'
~~~

Kết quả document đầu có title đã trim/lowercase và schema version 1. Document thứ hai thiếu title nhưng pipeline dùng ignore_missing nên vẫn được xử lý.

### 14.5. Tạo pipeline v2

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v2" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize and enrich orders - revision 2",
    "version": 2,
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-2",
      "schema_version": 2,
      "supersedes": "lab-orders-v1"
    },
    "processors": [
      {
        "trim": {
          "tag": "trim-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "lowercase-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "script": {
          "tag": "calculate-margin",
          "lang": "painless",
          "source": "if (ctx.gross_minor != null && ctx.cost_minor != null) { ctx.margin_minor = ctx.gross_minor - ctx.cost_minor; } if (ctx.status == null) { ctx.status = 'pending'; } ctx.ingest_schema_version = 2;"
        }
      }
    ]
  }'
~~~

### 14.6. Simulate v2 với dữ liệu biên

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab-orders-v2/_simulate?verbose=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-101",
          "title": "  TAI NGHE BLUETOOTH  ",
          "gross_minor": 1200000,
          "cost_minor": 800000,
          "status": "paid"
        }
      },
      {
        "_source": {
          "order_id": "o-102",
          "title": "Loa mini"
        }
      }
    ]
  }'
~~~

Document o-101 dự kiến có margin_minor=400000 và schema version 2. Document o-102 không có margin vì thiếu gross/cost, status được đặt thành pending.

### 14.7. Tạo canary index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_orders_canary_009" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "index.default_pipeline": "lab-orders-v2"
    },
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "title": { "type": "text" },
        "gross_minor": { "type": "long" },
        "cost_minor": { "type": "long" },
        "margin_minor": { "type": "long" },
        "status": { "type": "keyword" },
        "ingest_schema_version": { "type": "integer" }
      }
    }
  }'
~~~

### 14.8. Ghi document qua default pipeline

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_orders_canary_009/_doc/o-201?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "order_id": "o-201",
    "title": "  Tai Nghe Bluetooth  ",
    "gross_minor": 1200000,
    "cost_minor": 800000
  }'
~~~

Đọc lại document:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/lab_orders_canary_009/_doc/o-201" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Kiểm tra title, margin_minor, status và ingest_schema_version.

### 14.9. Thử request pipeline override

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_orders_canary_009/_doc/o-202?pipeline=lab-orders-v1&refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "order_id": "o-202",
    "title": "  LOA MINI  ",
    "gross_minor": 780000,
    "cost_minor": 500000
  }'
~~~

Request chỉ định v1 nên default v2 không chạy cho document này. Nếu index có final pipeline, final pipeline vẫn chạy sau request pipeline.

### 14.10. Xem ingest stats

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/ingest?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Tìm pipeline lab-orders-v1 và lab-orders-v2, sau đó quan sát count, time_in_millis, current, failed và processor-level stats.

### 14.11. Cập nhật pipeline cùng ID có if_version

Tạo pipeline thứ ba hoặc dùng pipeline lab riêng để thử optimistic concurrency. Ví dụ nếu pipeline hiện có version 2:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v2?if_version=2" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize and enrich orders - revision 3",
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-3"
    },
    "processors": [
      {
        "set": {
          "field": "ingest_schema_version",
          "value": 3
        }
      }
    ]
  }'
~~~

Thử gửi lại request với if_version=2. Nếu version hiện tại đã được tăng sau lần cập nhật thành công, Elasticsearch phải từ chối update có điều kiện. Đọc GET pipeline để xác nhận trạng thái hiện tại.

### 14.12. Rollback default pipeline

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_orders_canary_009/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "default_pipeline": "lab-orders-v1"
    }
  }'
~~~

Ghi document mới và xác nhận schema version 1. Document cũ đã index bằng v2 vẫn giữ margin và schema version 2.

### 14.13. Reindex sang index mới bằng pipeline v2

Tạo index đích có mapping phù hợp, sau đó:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "lab_orders_canary_009"
  },
  "dest": {
    "index": "lab_orders_rebuilt_009",
    "pipeline": "lab-orders-v2"
  }
}
~~~

Kiểm tra task response, failures và document count. Đây là thao tác backfill tạo index mới; không chạy trên dữ liệu nghiệp vụ nếu chưa có kế hoạch và quyền phù hợp.

### 14.14. Dọn tài nguyên lab

Chỉ xóa khi xác nhận tài nguyên do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_orders_canary_009" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_orders_rebuilt_009" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab-orders-v2" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Các lệnh xóa chỉ dành cho tài nguyên lab. Không chạy trên index hoặc pipeline nghiệp vụ.

## 15. Tích hợp Java và Spring Data Elasticsearch

### 15.1. Chọn nơi khai báo pipeline

Ứng dụng có thể chỉ định pipeline theo request hoặc dựa vào index default pipeline.

- Request pipeline: phù hợp rollout theo phiên bản service hoặc tenant.
- Default pipeline: phù hợp khi mọi writer vào index cần dùng cùng logic.
- Final pipeline: phù hợp cho các bước bắt buộc do platform quản lý.

Nếu nhiều service ghi vào cùng index, default pipeline giúp giảm nguy cơ một service quên gửi pipeline param. Nhưng nó cũng làm thay đổi hành vi của mọi writer khi index setting được cập nhật.

### 15.2. Elasticsearch Java API Client

Ví dụ bulk request gắn pipeline:

~~~java
BulkRequest request = new BulkRequest.Builder()
    .index("orders-write")
    .pipeline("orders-enrich-v2")
    .operations(operations)
    .build();

BulkResponse response = client.bulk(request);
~~~

Builder syntax và cách tạo operations phụ thuộc version Elasticsearch Java API Client. Sau khi gửi, luôn kiểm tra response.errors() và từng item response thay vì chỉ kiểm tra request đã hoàn tất.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch có thể ghi document qua repository hoặc ElasticsearchOperations. Việc chỉ định pipeline phụ thuộc API/version và cách tạo IndexRequest.

Nếu repository abstraction không bộc lộ pipeline param, dùng Elasticsearch Java API Client ở adapter chuyên trách hoặc cấu hình index.default_pipeline. Tránh tạo hai đường ghi có semantics khác nhau mà không có integration test.

### 15.4. Version pipeline trong cấu hình ứng dụng

Không hard-code pipeline ID ở nhiều service. Quản lý nó trong cấu hình tập trung:

~~~yaml
search:
  ingest:
    orders-pipeline: orders-enrich-v2
~~~

Ứng dụng có thể đổi sang v1 khi rollback. Nếu dùng default pipeline ở index, cấu hình ứng dụng không cần gửi pipeline mỗi request nhưng vẫn cần biết schema/version mà index đang nhận.

### 15.5. Error handling cho bulk

Ứng dụng nên:

1. Kiểm tra errors flag của BulkResponse.
2. Duyệt từng item lỗi.
3. Phân loại ingest processor failure, mapping error, version conflict và transient resource error.
4. Ghi nhận pipeline ID/version và processor tag nếu có.
5. Không retry document lỗi dữ liệu với cùng payload vô hạn.
6. Chỉ retry lỗi transient với backoff và giới hạn.
7. Đưa document lỗi nghiệp vụ vào dead-letter/quarantine flow nếu cần.

Không log nguyên document có PII hoặc dữ liệu nhạy cảm khi báo lỗi pipeline.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pipeline không chạy | Request không chỉ định pipeline và index không có default | Kiểm tra request params và index settings |
| Default pipeline không chạy | Request truyền pipeline khác hoặc pipeline=_none | Kiểm tra request builder |
| Final pipeline vẫn chạy khi pipeline=_none | Final pipeline không bị request override | Kiểm tra index.final_pipeline |
| Update pipeline bị từ chối | if_version không khớp version hiện tại | GET pipeline, review diff rồi cập nhật lại |
| Version không tăng sau conditional update | Request không dùng if_version hoặc update không thành công | Kiểm tra response, version hiện tại và điều kiện if_version |
| Pipeline v2 lỗi trên document cũ | Dữ liệu thiếu field hoặc schema khác | Test fixture legacy và xử lý missing/null |
| Mapping conflict sau rollout | Pipeline đổi kiểu field | Kiểm tra mapping đích và simulate output |
| Document bị xử lý hai lần | Request pipeline và logic lồng nhau trùng trách nhiệm | Kiểm tra chain và thiết kế idempotent |
| Reindex không dùng pipeline mới | Thiếu dest.pipeline hoặc index settings khác | Kiểm tra reindex request và default/final pipeline |
| Bulk trả errors=true | Một hoặc nhiều item lỗi | Đọc từng item, không chỉ HTTP status |
| Ingest failures tăng | Processor parse/convert/script thất bại | Dùng processor tag và on_failure metadata |
| Processor chậm | Grok/script/enrich hoặc foreach tốn CPU | Đọc processor stats, simplify và benchmark |
| Ingest node quá tải | Batch/concurrency quá lớn hoặc thiếu capacity | Backpressure, scale ingest nodes và điều chỉnh batch |
| Pipeline simulate đúng nhưng indexing lỗi | Mapping/shard/indexing phase khác simulate | Test trên canary index có mapping tương đương |
| Stats không phản ánh latency p95 | Node stats là counters/tổng thời gian | Thu thập latency histogram từ monitoring/application |
| Rollback nhưng dữ liệu vẫn có schema mới | Rollback chỉ đổi pipeline cho write mới | Backfill/reindex nếu cần sửa document cũ |

### 16.1. Trình tự chẩn đoán

1. Xác định request pipeline, default pipeline và final pipeline.
2. GET pipeline để đọc định nghĩa và version thực tế.
3. Kiểm tra index settings của write index.
4. Chạy simulate với document lỗi và document đại diện.
5. Bật verbose để tìm processor gây sai output.
6. Kiểm tra on_failure, ignore_failure và failure metadata.
7. Đọc Bulk API item errors.
8. Đọc _nodes/stats/ingest theo node và processor tag.
9. So sánh count/time/failed theo cửa sổ thời gian.
10. Kiểm tra mapping, shard, ingest node CPU và bulk concurrency.
11. Rollback pipeline reference nếu SLO hoặc data quality vượt ngưỡng.
12. Backfill riêng nếu document cũ cần chuyển đổi.

## 17. Checklist phát hành pipeline

- [ ] Pipeline ID và version có quy ước rõ ràng.
- [ ] _meta có owner, change ID và schema version phù hợp.
- [ ] Định nghĩa pipeline được lưu trong version control.
- [ ] Thay đổi cùng ID dùng if_version để tránh ghi đè đồng thời.
- [ ] Thay đổi lớn tạo pipeline ID mới theo version.
- [ ] Không có pipeline nesting cycle.
- [ ] Processor có tag ổn định.
- [ ] Logic idempotent hoặc có kiểm soát xử lý lặp.
- [ ] Mapping đích tương thích với output.
- [ ] Đã simulate happy path và dữ liệu biên.
- [ ] Đã dùng verbose simulate để kiểm tra từng processor.
- [ ] Đã test trên canary index có mapping tương đương.
- [ ] Đã xác định request/default/final pipeline precedence.
- [ ] Có kế hoạch chuyển traffic theo batch hoặc service.
- [ ] Có rollback reference về pipeline ổn định.
- [ ] Đã hiểu rollback không sửa document đã index.
- [ ] Có kế hoạch reindex/backfill nếu schema cũ cần cập nhật.
- [ ] Bulk client kiểm tra từng item error.
- [ ] Có on_failure/quarantine cho dữ liệu không hợp lệ.
- [ ] Không dùng ignore_failure để che lỗi dữ liệu bắt buộc.
- [ ] Theo dõi ingest count, time, current và failed.
- [ ] Theo dõi processor-level stats bằng tag.
- [ ] Theo dõi CPU, queue, bulk concurrency và merge pressure.
- [ ] Đã xác định ngưỡng dừng rollout và người chịu trách nhiệm.
- [ ] Giữ pipeline cũ cho tới khi hết thời hạn rollback.

## 18. Bài tập tự kiểm tra

1. Pipeline ID khác version metadata như thế nào?
2. _meta dùng để lưu loại thông tin nào?
3. if_version giải quyết vấn đề gì khi hai người cập nhật pipeline đồng thời?
4. Khi nào nên tạo pipeline ID mới thay vì cập nhật cùng ID?
5. Request pipeline, default pipeline và final pipeline khác nhau ra sao?
6. Vì sao pipeline=_none không bỏ qua final pipeline?
7. Simulate API và verbose mode giúp kiểm tra điều gì?
8. Vì sao simulate không thay thế canary index test?
9. ignore_failure khác processor-level on_failure thế nào?
10. Pipeline-level on_failure xử lý lỗi nào?
11. Failure metadata có những field nào?
12. Processor tag giúp ích gì khi đọc stats?
13. Thiết kế pipeline idempotent để reindex không nhân đôi dữ liệu.
14. Vì sao pipeline update không tự thay đổi document đã index?
15. Khi nào nên dùng Reindex API để backfill?
16. Đọc count, time_in_millis, current và failed như thế nào?
17. Vì sao average processor time không đại diện p95 latency?
18. Khi nào dissect phù hợp hơn grok?
19. Tác động của foreach và pipeline nesting tới throughput là gì?
20. Khi nào nên dùng dedicated ingest nodes?
21. Thiết kế rollout v1 sang v2 với canary và rollback.
22. Thiết kế dead-letter/quarantine flow cho document parse lỗi.
23. Ứng dụng Java cần xử lý BulkResponse.errors như thế nào?
24. Đề xuất dashboard theo dõi pipeline health và processor performance.

## 19. Tài liệu tham khảo chính thức

- [Elasticsearch — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): khái niệm, cấu trúc và cách sử dụng pipeline.
- [Elasticsearch — Put ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline): tạo/cập nhật pipeline, version và if_version.
- [Elasticsearch — Get ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-get-pipeline): đọc pipeline definition.
- [Elasticsearch — Simulate ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate): kiểm thử pipeline và verbose output.
- [Elasticsearch — Ingest node stats](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): node ingest metrics và processor statistics.
- [Elasticsearch — Default and final pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#default-pipeline): cấu hình pipeline mặc định và pipeline cuối.
- [Elasticsearch — Handle pipeline failures](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#handling-pipeline-failures): ignore_failure, on_failure và failure metadata.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): backfill document qua pipeline đích.
- [Elasticsearch — Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): cập nhật document khớp query và áp dụng ingest pipeline.
- [Elasticsearch — Ingest processors](https://www.elastic.co/docs/reference/enrich-processor): processor reference và cách cấu hình.

**Ghi nhớ:** version mô tả revision nghiệp vụ; if_version bảo vệ cập nhật đồng thời. Tạo pipeline ID mới cho rollout lớn, simulate và canary trước khi chuyển traffic, hiểu đúng request/default/final pipeline, dùng on_failure để quan sát lỗi, rồi theo dõi ingest stats ở cấp node và processor. Rollback pipeline chỉ ảnh hưởng document ghi mới; dữ liệu đã index cần backfill hoặc reindex riêng nếu phải thay đổi.
