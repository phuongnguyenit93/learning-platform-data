# Default pipeline, final pipeline và gọi pipeline khi ghi trong Elasticsearch

Khi ứng dụng gửi một document vào Elasticsearch, dữ liệu thường cần được chuẩn hóa, bổ sung metadata hoặc kiểm tra trước khi lưu. Ingest pipeline cho phép thực hiện các bước đó ngay trên đường ghi dữ liệu. Một index có thể khai báo **default pipeline** để tự động xử lý document khi request không chỉ định pipeline, và **final pipeline** để áp dụng một bước xử lý cuối cùng cho mọi lần index document.

Ứng dụng cũng có thể chỉ định pipeline cụ thể trong Index API hoặc Bulk API. Khi làm vậy, pipeline được chỉ định sẽ thay thế default pipeline cho request đó; final pipeline của index vẫn được chạy sau cùng. Nếu muốn pipeline riêng vẫn dùng chung bước chuẩn hóa, hãy gọi pipeline dùng chung bằng processor loại pipeline.

Bài học thuộc chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào vòng đời pipeline khi ghi, cách chọn pipeline theo request, vai trò của default/final pipeline và cách kiểm thử chuỗi xử lý.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ingest pipeline và processor.
2. Phân biệt request pipeline, default pipeline và final pipeline.
3. Mô tả thứ tự xử lý khi index document.
4. Cấu hình default_pipeline và final_pipeline cho index.
5. Gọi pipeline cụ thể trong Index API và Bulk API.
6. Dùng pipeline processor để tái sử dụng pipeline dùng chung.
7. Hiểu ý nghĩa của pipeline=_none.
8. Mô phỏng pipeline bằng Ingest Simulate API.
9. Xử lý lỗi processor bằng on_failure và hiểu lỗi từng item trong bulk.
10. Tích hợp pipeline vào ứng dụng Java và vận hành pipeline an toàn.

## 2. Ingest pipeline là gì?

Ingest pipeline là chuỗi processor chạy trên document trước khi document được index. Mỗi processor thực hiện một thao tác, ví dụ:

- set: thêm hoặc thay đổi field.
- remove: xóa field.
- rename: đổi tên field.
- lowercase/uppercase: chuẩn hóa chuỗi.
- convert: chuyển kiểu dữ liệu.
- date: phân tích chuỗi ngày giờ.
- script: chạy logic Painless trên document ingest.
- pipeline: gọi một pipeline khác.
- fail: dừng xử lý với lỗi có chủ đích.

Pipeline nhận document, chạy các processor theo thứ tự khai báo, sau đó chuyển document đã xử lý tới bước index. Một pipeline có thể có điều kiện if, tag để nhận diện processor, on_failure để xử lý lỗi và metadata ingest để đọc thông tin của lần xử lý.

Ingest pipeline thường được dùng để chuẩn hóa dữ liệu từ nhiều nguồn, bổ sung thời điểm ingest, chuyển kiểu dữ liệu, tạo field dẫn xuất và áp dụng quy tắc chung trước khi lưu.

## 3. Ba loại pipeline cần phân biệt

| Loại | Được chọn như thế nào? | Khi nào chạy? | Có thể bị thay thế/bỏ qua? |
|---|---|---|---|
| Request pipeline | Tham số pipeline của request ghi | Khi request chỉ định ID pipeline | Thay thế default pipeline cho request đó |
| Default pipeline | Setting index.default_pipeline | Khi request không chỉ định pipeline khác | Có thể bị bỏ qua bằng pipeline=_none |
| Final pipeline | Setting index.final_pipeline | Sau pipeline request hoặc default khi stage trước tiếp tục thành công | Không thể bị request ghi đè hoặc tắt bằng pipeline=_none |

Default và final pipeline là cấu hình của index. Request pipeline là lựa chọn của từng thao tác ghi. Cả ba đều là ingest pipeline bình thường; khác biệt nằm ở cách Elasticsearch chọn và gọi chúng. Nếu request/default pipeline thất bại và lỗi không được xử lý, document bị từ chối ở bước đó và final pipeline không tiếp tục xử lý document.

### 3.1. Default pipeline

Default pipeline chạy khi Index API/Bulk API không chỉ định pipeline cụ thể và index có cấu hình index.default_pipeline.

Nó phù hợp với các bước xử lý mặc định mà phần lớn document của index cần dùng, chẳng hạn chuẩn hóa category, chuyển kiểu amount hoặc thêm ingested_at.

### 3.2. Final pipeline

Final pipeline chạy sau pipeline được chọn ở request hoặc default pipeline. Nó phù hợp với các quy tắc cuối cùng mà mọi document phải đi qua, ví dụ:

- Gắn schema_version.
- Kiểm tra field bắt buộc.
- Chuẩn hóa metadata kiểm toán.
- Áp dụng quy tắc nhất quán trước khi index.

Final pipeline được cấu hình bằng index.final_pipeline. Request không thể thay final pipeline bằng một pipeline khác, và pipeline=_none cũng không vô hiệu hóa final pipeline.

### 3.3. Request pipeline

Request pipeline được truyền trong query parameter của thao tác ghi:

- pipeline=orders-partner-v1 chọn pipeline đó.
- Khi request chỉ định pipeline, default pipeline không tự chạy.
- Final pipeline vẫn chạy sau request pipeline nếu index có cấu hình final pipeline.

Nếu pipeline riêng cần dùng các bước chuẩn hóa chung, hãy gọi pipeline chung từ pipeline riêng bằng processor pipeline. Không dựa vào default pipeline để tự động chạy trước request pipeline.

## 4. Thứ tự thực thi

Quy tắc chọn pipeline có thể biểu diễn như sau. Final pipeline chạy sau stage trước nếu stage đó hoàn tất thành công hoặc lỗi đã được xử lý để pipeline tiếp tục:

```mermaid
flowchart TD
    A["Index hoặc Bulk request"] --> B{"Request có chỉ định pipeline?"}
    B -- "Có" --> C["Chạy request pipeline"]
    B -- "Không" --> D{"Index có default_pipeline?"}
    D -- "Có" --> E["Chạy default pipeline"]
    D -- "Không" --> F["Bỏ qua default stage"]
    C --> G{"Index có final_pipeline?"}
    E --> G
    F --> G
    G -- "Có" --> H["Chạy final pipeline"]
    G -- "Không" --> I["Index document"]
    H --> I
```

Ví dụ:

| Request | Pipeline chạy trước final | Final pipeline |
|---|---|---|
| Không có tham số pipeline, index có default | Default pipeline | Có, nếu được cấu hình |
| pipeline=orders-partner-v1 | Request pipeline orders-partner-v1 | Có, nếu được cấu hình |
| pipeline=_none | Không chạy default pipeline | Có, nếu được cấu hình |
| Index không có default và request không chỉ định | Không có pipeline ở stage này | Có, nếu được cấu hình |

Nếu request pipeline được chỉ định, Elasticsearch không chạy thêm default pipeline của index. Đây là điểm quan trọng khi thiết kế các pipeline riêng cho từng nguồn dữ liệu.

## 5. Chuẩn bị index và dữ liệu mẫu

Ta xây dựng index orders với các field đơn hàng:

- order_id: mã đơn hàng.
- category: danh mục.
- amount: giá trị đơn hàng.
- ingest_source: nguồn ghi dữ liệu.
- ingested_at: thời điểm ingest.
- priority: mức ưu tiên.
- schema_version: phiên bản schema sau xử lý.

### 5.1. Tạo pipeline chuẩn hóa dùng chung

Pipeline orders-common-v1 chuẩn hóa category, chuyển amount sang số và thêm thời điểm ingest. Nó cũng đặt ingest_source mặc định nếu document chưa có giá trị này.

```http
PUT /_ingest/pipeline/orders-common-v1
{
  "description": "Normalize common order fields before indexing",
  "processors": [
    {
      "lowercase": {
        "field": "category",
        "ignore_missing": true,
        "tag": "normalize-category"
      }
    },
    {
      "convert": {
        "field": "amount",
        "type": "double",
        "ignore_missing": true,
        "tag": "convert-amount"
      }
    },
    {
      "set": {
        "field": "ingested_at",
        "value": "{{_ingest.timestamp}}",
        "override": false,
        "tag": "set-ingested-at"
      }
    },
    {
      "set": {
        "field": "ingest_source",
        "value": "default",
        "override": false,
        "tag": "set-default-source"
      }
    }
  ]
}
```

### 5.2. Tạo pipeline riêng cho đối tác

Pipeline orders-partner-v1 gọi pipeline chung trước, sau đó ghi đè nguồn và gắn priority dựa trên amount. Đây là cách composition rõ ràng: pipeline riêng chủ động gọi bước dùng chung.

```http
PUT /_ingest/pipeline/orders-partner-v1
{
  "description": "Partner-specific order processing with common normalization",
  "processors": [
    {
      "pipeline": {
        "name": "orders-common-v1",
        "tag": "run-common-normalization"
      }
    },
    {
      "set": {
        "field": "ingest_source",
        "value": "partner-api"
      }
    },
    {
      "set": {
        "if": "ctx.amount != null && ctx.amount >= 1000000",
        "field": "priority",
        "value": "high",
        "tag": "mark-high-value-order"
      }
    },
    {
      "set": {
        "if": "ctx.amount == null || ctx.amount < 1000000",
        "field": "priority",
        "value": "normal",
        "tag": "mark-normal-order"
      }
    }
  ]
}
```

Processor pipeline gọi một pipeline khác theo tên. Các processor trong pipeline được gọi chạy tại vị trí processor pipeline trong chuỗi cha; sau khi pipeline con hoàn tất, chuỗi cha tiếp tục với processor tiếp theo. Thiết kế dependency theo một chiều và tránh để các pipeline gọi vòng lặp lẫn nhau.

### 5.3. Tạo final pipeline

Final pipeline đặt schema_version và kiểm tra field bắt buộc. Nếu thiếu order_id hoặc amount, processor fail làm lần index document thất bại.

```http
PUT /_ingest/pipeline/orders-final-v1
{
  "description": "Enforce final order document requirements",
  "processors": [
    {
      "set": {
        "field": "schema_version",
        "value": 1,
        "tag": "set-schema-version"
      }
    },
    {
      "fail": {
        "if": "ctx.order_id == null",
        "message": "order_id is required",
        "tag": "require-order-id"
      }
    },
    {
      "fail": {
        "if": "ctx.amount == null",
        "message": "amount is required",
        "tag": "require-amount"
      }
    }
  ]
}
```

Không đặt on_failure để nuốt lỗi validation nếu mục tiêu của final pipeline là từ chối document sai. Nếu pipeline bắt lỗi và tiếp tục index, quy tắc bắt buộc có thể bị vô hiệu hóa.

### 5.4. Tạo index và gắn default/final pipeline

Tạo các pipeline trước, sau đó tạo index có mapping và settings:

```http
PUT /orders
{
  "settings": {
    "index": {
      "default_pipeline": "orders-common-v1",
      "final_pipeline": "orders-final-v1"
    }
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "ingest_source": {
        "type": "keyword"
      },
      "ingested_at": {
        "type": "date"
      },
      "priority": {
        "type": "keyword"
      },
      "schema_version": {
        "type": "integer"
      }
    }
  }
}
```

Index chỉ tham chiếu tới pipeline ID; mapping xác định kiểu dữ liệu của các field sau khi xử lý.

## 6. Ghi document không chỉ định pipeline

Vì index orders có default_pipeline, request không có tham số pipeline sẽ chạy orders-common-v1. Sau đó orders-final-v1 chạy để áp dụng quy tắc cuối.

```http
PUT /orders/_doc/o-100
{
  "order_id": "o-100",
  "category": "HEADPHONES",
  "amount": "1250000"
}
```

Luồng xử lý:

1. Request không chọn pipeline cụ thể.
2. Elasticsearch chọn default pipeline orders-common-v1.
3. category được chuyển thành lowercase.
4. amount được convert từ chuỗi thành double.
5. ingested_at được gán timestamp ingest nếu chưa có.
6. ingest_source được đặt thành default nếu chưa có.
7. Final pipeline orders-final-v1 đặt schema_version và kiểm tra order_id/amount.
8. Document đã xử lý được index.

Đọc document:

```http
GET /orders/_doc/o-100
```

Kết quả cần kiểm tra gồm category là headphones, amount là số, ingest_source là default, ingested_at có giá trị và schema_version bằng 1.

## 7. Gọi pipeline cụ thể khi ghi

Khi một nguồn cần xử lý riêng, request có thể chỉ định pipeline bằng query parameter.

```http
PUT /orders/_doc/o-200?pipeline=orders-partner-v1
{
  "order_id": "o-200",
  "category": "SPEAKERS",
  "amount": "2500000"
}
```

Luồng xử lý:

1. Request chỉ định orders-partner-v1.
2. Default pipeline orders-common-v1 không được tự động chạy.
3. orders-partner-v1 chủ động gọi orders-common-v1 qua pipeline processor.
4. Pipeline chung chuẩn hóa category, amount và ingested_at.
5. Pipeline đối tác đặt ingest_source thành partner-api và priority thành high.
6. Final pipeline orders-final-v1 vẫn chạy.
7. Document được index nếu vượt qua các kiểm tra cuối.

Đọc document:

```http
GET /orders/_doc/o-200
```

Kết quả cần có category là speakers, amount là số, ingest_source là partner-api, priority là high và schema_version bằng 1.

### 7.1. Request pipeline không tự động kế thừa default pipeline

Đây là điểm dễ gây lỗi thiết kế. Khi gọi:

```http
PUT /orders/_doc/o-201?pipeline=orders-partner-v1
{
  "order_id": "o-201",
  "category": "EARBUDS",
  "amount": "450000"
}
```

Elasticsearch chạy pipeline được chỉ định thay cho default pipeline. Vì orders-partner-v1 gọi orders-common-v1, document vẫn được chuẩn hóa. Nếu pipeline riêng không gọi pipeline chung, các bước lowercase, convert và set ingested_at trong default pipeline sẽ không chạy.

Vì vậy nên tách pipeline dùng chung thành một pipeline có tên ổn định, sau đó gọi nó từ các pipeline chuyên biệt cần dùng chung logic.

## 8. Gọi pipeline bằng Bulk API

Bulk API có thể chọn một pipeline cho toàn bộ request bằng query parameter pipeline. Mọi thao tác index/create trong bulk request sẽ dùng pipeline được chỉ định, sau đó final pipeline của index đích vẫn được áp dụng nếu có.

```http
POST /_bulk?pipeline=orders-partner-v1
{"index":{"_index":"orders","_id":"o-301"}}
{"order_id":"o-301","category":"HEADPHONES","amount":"1800000"}
{"index":{"_index":"orders","_id":"o-302"}}
{"order_id":"o-302","category":"EARBUDS","amount":"350000"}
```

Bulk request trên dùng orders-partner-v1 cho các thao tác index trong request. Pipeline này gọi pipeline chung, sau đó áp dụng logic riêng; final pipeline vẫn chạy ở cuối cho từng document.

### 8.1. Bulk API và default pipeline

Nếu Bulk API không chỉ định pipeline, từng index đích có thể dùng default pipeline của index đó. Nếu Bulk API chỉ định pipeline, pipeline request được dùng thay default pipeline của các index tương ứng.

Trong một bulk request ghi vào nhiều index, hãy cẩn thận khi chọn một pipeline chung: pipeline có thể giả định field hoặc mapping không tồn tại ở tất cả index đích. Tốt nhất giữ các thao tác trong request tương thích với pipeline được chọn.

### 8.2. Đọc kết quả bulk

Bulk API có thể trả HTTP thành công cho toàn request nhưng một số item thất bại. Luôn kiểm tra:

- errors: cho biết có item lỗi hay không.
- items: trạng thái từng thao tác.
- error.type và error.reason: loại lỗi và thông tin processor/pipeline.
- status của từng item.

Không coi HTTP 200 là bằng chứng mọi document đã được index thành công.

## 9. Bỏ qua default pipeline bằng _none

Tham số pipeline=_none yêu cầu Elasticsearch bỏ qua default pipeline của index cho request đó:

```http
PUT /orders/_doc/o-400?pipeline=_none
{
  "order_id": "o-400",
  "category": "HEADPHONES",
  "amount": 900000,
  "ingest_source": "manual"
}
```

Trong request này:

- orders-common-v1 bị bỏ qua.
- category không được lowercase bởi default pipeline.
- amount không được convert bởi default pipeline.
- ingested_at không được set bởi default pipeline.
- orders-final-v1 vẫn chạy và đặt schema_version, đồng thời kiểm tra field bắt buộc.

Vì final pipeline vẫn chạy, pipeline=_none không phải cách tắt mọi ingest processing. Nó chỉ bỏ qua default pipeline.

Chỉ cho phép ứng dụng dùng _none khi thực sự cần và đã hiểu các bước chuẩn hóa bị bỏ qua. Nếu dữ liệu cần tuân theo schema chung, hạn chế bỏ qua default pipeline.

## 10. Cấu hình và cập nhật pipeline trên index

Có thể xem settings:

```http
GET /orders/_settings?include_defaults=true
```

Để thay đổi pipeline mặc định hoặc cuối cùng của index đang tồn tại, cập nhật index settings theo API và trạng thái hỗ trợ của phiên bản Elasticsearch:

```http
PUT /orders/_settings
{
  "index": {
    "default_pipeline": "orders-common-v1",
    "final_pipeline": "orders-final-v1"
  }
}
```

Việc đổi cấu hình chỉ ảnh hưởng các lần ghi tiếp theo. Document đã index không tự chạy lại pipeline. Muốn xử lý lại dữ liệu cũ, cần một thao tác reindex/update phù hợp và đánh giá tác động trước khi thực hiện.

### 10.1. Xóa default pipeline

Có thể đặt default_pipeline thành _none để không có default pipeline:

```http
PUT /orders/_settings
{
  "index": {
    "default_pipeline": "_none"
  }
}
```

Final pipeline nếu vẫn cấu hình sẽ tiếp tục chạy. Chỉ khôi phục default pipeline khi các document mới cần lại quy trình chuẩn hóa chung.

## 11. Mô phỏng pipeline trước khi ghi

Ingest Simulate API cho phép gửi document thử nghiệm qua một pipeline mà không index document vào index đích.

### 11.1. Simulate pipeline dùng chung

```http
POST /_ingest/pipeline/orders-common-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-1",
      "_source": {
        "order_id": "test-1",
        "category": "HEADPHONES",
        "amount": "1250000"
      }
    }
  ]
}
```

Với verbose=true, response cho biết kết quả sau từng processor. Hãy kiểm tra category, amount, ingested_at và ingest_source.

### 11.2. Simulate pipeline riêng

```http
POST /_ingest/pipeline/orders-partner-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-2",
      "_source": {
        "order_id": "test-2",
        "category": "SPEAKERS",
        "amount": "2500000"
      }
    }
  ]
}
```

Simulation chạy pipeline được gọi, bao gồm pipeline con orders-common-v1. Kết quả cuối của pipeline riêng cần có ingest_source partner-api và priority high.

### 11.3. Simulate không tự chạy final pipeline của index

Khi gọi endpoint simulate một pipeline cụ thể, API mô phỏng pipeline được chỉ định. Nó không tự suy ra và chạy cả index.default_pipeline hoặc index.final_pipeline từ setting của index đích.

Do đó:

- Simulate orders-common-v1 để kiểm tra bước chung.
- Simulate orders-partner-v1 để kiểm tra composition.
- Simulate orders-final-v1 để kiểm tra validation cuối.
- Dùng một index thử nghiệm có default/final settings để kiểm thử toàn bộ đường ghi end-to-end trước khi rollout.

Ví dụ simulate final pipeline:

```http
POST /_ingest/pipeline/orders-final-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-3",
      "_source": {
        "order_id": "test-3",
        "amount": 250000
      }
    }
  ]
}
```

### 11.4. Kiểm thử lỗi validation

Thử document thiếu order_id:

```http
POST /_ingest/pipeline/orders-final-v1/_simulate
{
  "docs": [
    {
      "_source": {
        "amount": 250000
      }
    }
  ]
}
```

Pipeline sẽ báo lỗi từ fail processor. Đây là kết quả mong đợi vì final pipeline đang enforce field bắt buộc.

## 12. Xử lý lỗi trong pipeline

Một processor có thể thất bại do dữ liệu sai kiểu, field thiếu, script lỗi hoặc điều kiện nghiệp vụ không đạt. Mặc định lỗi có thể làm lần ingest document thất bại. Có hai cơ chế thường gặp:

- ignore_failure: bỏ qua lỗi của processor đó và tiếp tục pipeline.
- on_failure: chạy các processor xử lý lỗi khi processor hiện tại thất bại.

Pipeline cũng có thể khai báo on_failure ở cấp pipeline để xử lý lỗi chưa được xử lý ở processor.

### 12.1. Dùng on_failure để gắn metadata lỗi

Ví dụ pipeline cố chuyển amount thành double. Nếu chuyển đổi thất bại, gắn thông tin lỗi vào document:

```http
PUT /_ingest/pipeline/orders-convert-safe-v1
{
  "processors": [
    {
      "convert": {
        "field": "amount",
        "type": "double",
        "tag": "convert-amount",
        "on_failure": [
          {
            "set": {
              "field": "ingest_error",
              "value": "{{ _ingest.on_failure_message }}"
            }
          },
          {
            "set": {
              "field": "ingest_status",
              "value": "needs_review"
            }
          }
        ]
      }
    }
  ]
}
```

Khi on_failure xử lý lỗi, pipeline có thể tiếp tục với các processor sau. Đây là lựa chọn phù hợp nếu nghiệp vụ cho phép lưu document vào trạng thái cần kiểm tra. Nếu dữ liệu bắt buộc phải hợp lệ để index, hãy để lỗi tiếp tục truyền ra ngoài hoặc dùng fail processor ở final pipeline.

### 12.2. Metadata lỗi ingest

Trong on_failure có thể tham chiếu các giá trị metadata như:

- _ingest.on_failure_message.
- _ingest.on_failure_processor_type.
- _ingest.on_failure_processor_tag.
- _ingest.on_failure_pipeline.

Không lưu toàn bộ thông tin nội bộ hoặc dữ liệu nhạy cảm vào document nếu không cần thiết. Chọn các trường lỗi đủ để vận hành và truy vết.

### 12.3. Pipeline lỗi trong Bulk API

Nếu một document trong bulk gặp lỗi ingest:

- Item tương ứng trả lỗi.
- Các item khác vẫn có thể được xử lý.
- Response bulk có thể có errors=true.
- Ứng dụng cần đọc từng item và quyết định retry, dead-letter hoặc báo lỗi.

Chỉ retry lỗi tạm thời. Lỗi mapping, dữ liệu không hợp lệ hoặc validation fail thường cần sửa dữ liệu trước khi gửi lại.

## 13. Quản lý pipeline và phiên bản

Pipeline là tài nguyên cluster có ID. API PUT tạo mới hoặc cập nhật pipeline cùng ID. Vì vậy, tránh sửa pipeline đang được nhiều ứng dụng sử dụng mà không kiểm thử và quản lý thay đổi.

### 13.1. Đọc pipeline

```http
GET /_ingest/pipeline/orders-common-v1

GET /_ingest/pipeline/orders-partner-v1

GET /_ingest/pipeline/orders-final-v1
```

### 13.2. Liệt kê pipeline

```http
GET /_ingest/pipeline
```

### 13.3. Version hóa ID

Đặt ID có version như orders-common-v1, orders-common-v2 để:

- Biết ứng dụng đang dùng logic nào.
- Thử pipeline mới song song.
- Rollback bằng cách đổi setting hoặc request về ID cũ.
- Tránh thay đổi hành vi bất ngờ cho producer chưa được cập nhật.

Khi tạo version mới:

1. Tạo pipeline mới.
2. Simulate với dữ liệu hợp lệ và không hợp lệ.
3. Kiểm thử pipeline con và final pipeline.
4. Thử trên index staging.
5. Chuyển request hoặc setting sang version mới.
6. Theo dõi lỗi ingest và kết quả document.
7. Chỉ xóa version cũ khi không còn index/ứng dụng phụ thuộc.

### 13.4. Xóa pipeline

```http
DELETE /_ingest/pipeline/orders-common-v1
```

Không xóa pipeline đang được default_pipeline, final_pipeline hoặc pipeline processor khác tham chiếu. Hãy kiểm tra dependency trước khi xóa.

## 14. Quyền và bảo mật

Người tạo/quản lý ingest pipeline cần quyền quản trị tương ứng với pipeline và index settings. Ứng dụng ghi document cần quyền ghi vào index và quyền sử dụng pipeline theo cấu hình bảo mật của cluster.

Một số nguyên tắc:

- Không cho client không tin cậy tự chọn pipeline tùy ý nếu pipeline có thể sửa dữ liệu ngoài phạm vi.
- Không nhận Painless source tùy ý từ request người dùng.
- Giới hạn quyền quản lý pipeline cho nhóm vận hành phù hợp.
- Kiểm tra tenant và field nhạy cảm trước khi index.
- Không coi ingest pipeline là cơ chế authorization duy nhất.
- Tránh ghi token, thông tin cá nhân hoặc bí mật vào ingest_error.

Final pipeline hữu ích để thực thi quy tắc chung ở tầng index, nhưng vẫn cần mapping, role và chính sách truy cập phù hợp.

## 15. Hiệu năng và vận hành

Mỗi processor làm tăng công việc trên đường ingest. Pipeline dài hoặc script nặng có thể giảm throughput và tăng latency ghi.

### 15.1. Giữ processor đơn giản

- Ưu tiên processor có sẵn cho thao tác chuẩn hóa phổ biến.
- Chỉ dùng script khi processor có sẵn không đáp ứng được.
- Tránh vòng lặp lớn hoặc truy cập cấu trúc lồng sâu không cần thiết.
- Không gọi external service đồng bộ từ mỗi document.
- Chỉ thêm field thực sự cần cho search/reporting.

### 15.2. Tái sử dụng pipeline

Dùng pipeline processor để gọi pipeline chung thay vì sao chép cùng logic vào nhiều pipeline. Khi thay đổi logic chung, kiểm thử tất cả pipeline phụ thuộc trước khi chuyển version.

### 15.3. Theo dõi lỗi và throughput

Theo dõi:

- Tỷ lệ item bulk thất bại.
- Processor/pipeline gây lỗi.
- Ingest throughput và latency.
- Thời gian xử lý script.
- Kích thước document sau enrich.
- Tỷ lệ document bị đưa vào trạng thái needs_review.

### 15.4. Pipeline không chạy lại trên document cũ

Đổi default/final pipeline chỉ tác động lần ghi tiếp theo. Nếu cần áp dụng logic mới cho document đã có, dùng reindex hoặc update-by-query với thiết kế pipeline phù hợp và kiểm thử trên tập nhỏ trước.

## 16. Java API Client và Spring Data Elasticsearch

Với Java API Client, request Index có thể chỉ định pipeline bằng builder pipeline(...). Ví dụ:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;
import java.util.Map;

public class OrderIngestService {
    private final ElasticsearchClient client;

    public OrderIngestService(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse indexPartnerOrder(
            String orderId,
            Map<String, Object> order) throws IOException {
        return client.index(request -> request
                .index("orders")
                .id(orderId)
                .pipeline("orders-partner-v1")
                .document(order));
    }
}
```

Request này chỉ định orders-partner-v1. Pipeline đó gọi orders-common-v1; final pipeline được cấu hình ở index orders vẫn chạy sau cùng.

Nếu bỏ .pipeline(...), index.default_pipeline sẽ được dùng. Nếu cần bỏ qua default pipeline, có thể chỉ định .pipeline("_none"), nhưng final pipeline vẫn chạy.

Với Spring Data Elasticsearch, có thể dùng IndexQuery/ElasticsearchOperations hoặc API phù hợp phiên bản để ghi document. Nếu abstraction không expose tham số pipeline cần thiết, dùng Elasticsearch Java API Client trực tiếp cho thao tác ghi này. Hãy xác nhận request thực tế có pipeline ID mong muốn.

### 16.1. Bulk trong ứng dụng

Khi gửi bulk, chọn pipeline ở cấp Bulk request nếu mọi item dùng chung pipeline. Nếu các nhóm document cần logic khác nhau, chia thành các bulk request theo pipeline hoặc thiết kế một pipeline điều phối có điều kiện rõ ràng.

Sau bulk, luôn đọc item errors thay vì chỉ kiểm tra exception của request. Với lỗi ingest, cần lưu lại ID và lý do của item thất bại để xử lý lại an toàn.

## 17. Quy trình kiểm thử end-to-end

Trước khi đưa pipeline vào production:

1. Đọc mapping và xác nhận kiểu field đầu ra.
2. Tạo pipeline chung và simulate với document hợp lệ.
3. Simulate pipeline riêng có gọi pipeline chung.
4. Simulate final pipeline với document đủ field.
5. Simulate final pipeline với document thiếu field bắt buộc.
6. Tạo index staging có default_pipeline và final_pipeline.
7. Ghi document không chỉ định pipeline.
8. Ghi document có request pipeline.
9. Ghi document với pipeline=_none và xác nhận final pipeline vẫn chạy.
10. Gửi bulk có nhiều item, trong đó một item cố ý lỗi.
11. Kiểm tra GET document và bulk item response.
12. Đo ingest throughput trước/sau khi bật pipeline.

Tách các trường hợp thử nghiệm để xác định rõ pipeline nào đã chạy. Dùng field như ingest_source, priority và schema_version trong lab để quan sát kết quả.

## 18. Bài tập thực hành

### Bài 1 — Default pipeline

Tạo pipeline chuẩn hóa category, convert amount và set ingested_at. Gắn nó làm default pipeline rồi index document không có tham số pipeline.

**Kết quả mong đợi:** document được chuẩn hóa tự động.

### Bài 2 — Final pipeline

Tạo final pipeline đặt schema_version và fail nếu thiếu order_id. Index document hợp lệ và document thiếu order_id.

**Kết quả mong đợi:** document hợp lệ được index; document sai bị từ chối.

### Bài 3 — Request pipeline

Tạo pipeline riêng cho partner, chỉ định nó trong Index API. Xác nhận default pipeline không tự chạy.

**Kết quả mong đợi:** hiểu request pipeline thay thế default pipeline.

### Bài 4 — Pipeline processor

Sửa pipeline partner để gọi pipeline common bằng processor pipeline.

**Kết quả mong đợi:** tái sử dụng logic chung mà vẫn có xử lý riêng.

### Bài 5 — pipeline=_none

Index document với pipeline=_none. Kiểm tra default bị bỏ qua và final vẫn chạy.

**Kết quả mong đợi:** phân biệt bỏ qua default với vô hiệu hóa final.

### Bài 6 — Bulk API

Gửi hai document bằng Bulk API có pipeline query parameter. Một document thiếu field bắt buộc để final pipeline từ chối.

**Kết quả mong đợi:** đọc errors và trạng thái từng item.

### Bài 7 — Simulate

Chạy simulate cho pipeline common, partner và final với dữ liệu hợp lệ/không hợp lệ.

**Kết quả mong đợi:** kiểm tra từng processor mà không ghi dữ liệu vào index.

### Bài 8 — Java integration

Viết service index partner order bằng Java API Client với pipeline ID. Thử bỏ pipeline parameter để quan sát default pipeline.

**Kết quả mong đợi:** hiểu cách request từ ứng dụng chọn pipeline.

## 19. Câu hỏi tự kiểm tra

1. Ingest pipeline là gì?
2. Processor thực hiện vai trò gì?
3. Default pipeline được chọn trong trường hợp nào?
4. Final pipeline chạy ở thời điểm nào?
5. Request pipeline có thay thế default pipeline không?
6. Request pipeline có bỏ qua final pipeline không?
7. pipeline=_none có tác dụng gì?
8. Làm sao gọi pipeline chung từ pipeline riêng?
9. Thứ tự processor trong một pipeline có quan trọng không?
10. index.default_pipeline và index.final_pipeline được cấu hình ở đâu?
11. Đổi setting pipeline có xử lý lại document cũ không?
12. Simulate API có ghi document vào index không?
13. Simulate một pipeline cụ thể có tự chạy final pipeline của index không?
14. on_failure và ignore_failure khác nhau thế nào?
15. Vì sao final validation không nên nuốt lỗi?
16. Bulk API báo lỗi ingest ở đâu?
17. Vì sao HTTP 200 không đảm bảo mọi bulk item thành công?
18. Pipeline processor giúp giảm trùng lặp thế nào?
19. Nên version hóa pipeline ID ra sao?
20. Cần kiểm thử những trường hợp nào trước production?

## 20. Ghi nhớ

Default pipeline chạy khi request không chỉ định pipeline khác. Request pipeline thay thế default pipeline cho request đó. Final pipeline chạy sau pipeline đã chọn và không thể bị request ghi đè hoặc bỏ qua bằng pipeline=_none. Nếu pipeline riêng cần dùng bước chuẩn hóa chung, hãy gọi pipeline chung bằng processor pipeline.

Hãy mô phỏng từng pipeline trước khi ghi, kiểm tra lỗi từng item trong Bulk API, version hóa pipeline ID và đo chi phí ingest. Thay đổi pipeline chỉ tác động document được ghi sau đó; muốn áp dụng cho dữ liệu cũ cần quy trình reindex/update có kiểm soát.
