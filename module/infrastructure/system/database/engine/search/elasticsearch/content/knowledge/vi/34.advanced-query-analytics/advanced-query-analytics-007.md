# Continuous transform, checkpoint và độ trễ cập nhật

## 1. Continuous transform giải quyết vấn đề gì?

Một hệ thống có thể ghi hàng triệu event vào các index theo thời gian, nhưng dashboard hoặc ứng dụng phân tích thường cần dữ liệu ở dạng tổng hợp theo khách hàng, thiết bị, tài khoản hoặc khoảng thời gian. Nếu mỗi request dashboard đều chạy aggregation trên toàn bộ dữ liệu lịch sử, chi phí tìm kiếm sẽ lặp lại và tăng theo quy mô dữ liệu.

**Transform** tạo một index đích chứa dữ liệu đã được chuyển đổi từ index nguồn. Với pivot transform, dữ liệu được nhóm theo các field và tính các aggregation để tạo bản ghi theo thực thể. Với latest transform, transform giữ document mới nhất cho mỗi khóa định danh.

Transform có thể chạy một lần (batch) hoặc liên tục (continuous). Continuous transform định kỳ phát hiện dữ liệu mới/thay đổi trong source rồi cập nhật destination. Nó phù hợp với summary index cần được làm mới gần thời gian thực mà không phải chạy lại toàn bộ aggregation cho mỗi lần đọc.

Bài học thuộc chương **Truy vấn và phân tích mở rộng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Continuous transform giúp biến dữ liệu sự kiện thành dạng phân tích dễ truy vấn hơn, đồng thời cần được vận hành với mục tiêu độ trễ và tính đầy đủ dữ liệu rõ ràng.

Sau bài học, bạn có thể cấu hình transform liên tục, chọn sync time field, đặt frequency và delay, hiểu vòng đời checkpoint, đo độ trễ bằng Stats API, xử lý dữ liệu đến muộn, nhận diện giới hạn cập nhật/xóa và điều chỉnh workload để bảo vệ cluster.

## 2. Transform hoạt động như thế nào?

Transform đọc dữ liệu từ source index hoặc index pattern, thực hiện search/aggregation, sau đó ghi kết quả vào destination index. Source index không bị thay đổi.

Với pivot transform, cấu hình có hai phần quan trọng:

- `group_by`: xác định khóa hoặc bucket dùng để gom dữ liệu, ví dụ `customer_id`, `host.name` hoặc ngày.
- `aggregations`: xác định chỉ số cần tính cho mỗi nhóm, ví dụ `sum`, `avg`, `value_count`, `max` hoặc `cardinality`.

Ví dụ, hàng triệu order events có thể được chuyển thành một document cho mỗi khách hàng và ngày, gồm số đơn, doanh thu và thời điểm ingest gần nhất. Destination index sau đó hỗ trợ truy vấn và dashboard nhanh hơn vì dữ liệu đã được tổng hợp trước.

Với latest transform, thay vì tính aggregation, bạn xác định unique key và field thời gian để giữ document mới nhất cho mỗi key. Cả pivot và latest đều có thể chạy continuous.

## 3. Batch transform và continuous transform

| Tiêu chí | Batch transform | Continuous transform |
|---|---|---|
| Cách chạy | Xử lý dữ liệu hiện có một lần | Chạy nền và định kỳ kiểm tra thay đổi |
| Checkpoint | Một checkpoint logic cho lần chạy | Tăng checkpoint khi phát hiện thay đổi |
| Nguồn dữ liệu mới | Không tự cập nhật sau khi hoàn tất | Có thể được phát hiện ở checkpoint sau |
| Tính phù hợp | Tạo snapshot tổng hợp hoặc migration một lần | Summary index cần cập nhật thường xuyên |
| Cấu hình sync | Không cần | Cần `sync.time.field` |
| Độ trễ | Phụ thuộc thời gian chạy batch | Phụ thuộc frequency, delay, thời gian checkpoint và khả năng xử lý |

Continuous transform không chạy lại toàn bộ source cho mỗi lần scheduler kích hoạt. Nó tìm các entity hoặc time bucket đã thay đổi kể từ checkpoint trước, sau đó chỉ tính lại phần liên quan. Cách làm này giảm công việc so với full re-run, nhưng vẫn sử dụng search, composite aggregation và indexing trên cluster.

## 4. Checkpoint là gì?

**Checkpoint** là mốc xử lý của transform. Mỗi lần transform kiểm tra source và áp dụng dữ liệu mới hoặc thay đổi vào destination, nó tạo một checkpoint. Khi toàn bộ phần thay đổi của checkpoint được xử lý xong, checkpoint đó được đánh dấu hoàn tất.

Với continuous transform:

1. Scheduler kiểm tra source theo chu kỳ `frequency`.
2. Transform xác định có thay đổi trong cửa sổ thời gian kể từ checkpoint trước hay không.
3. Nó tìm các entity hoặc time bucket thay đổi.
4. Nó dùng composite aggregation để đọc các nhóm theo từng trang.
5. Nó ghi hoặc cập nhật kết quả tương ứng trong destination.
6. Khi xử lý hết các trang, checkpoint hoàn tất.

Nếu source không có thay đổi, transform chờ chu kỳ tiếp theo và không nhất thiết tạo checkpoint mới. Nếu checkpoint trước vẫn đang chạy, lần kiểm tra đến hạn sẽ bỏ qua và thử lại ở chu kỳ sau.

## 5. Checkpoint đầu tiên và các checkpoint tiếp theo

Checkpoint đầu tiên thường phải xử lý toàn bộ dữ liệu phù hợp với source query. Vì vậy, đây thường là checkpoint tốn tài nguyên và thời gian nhất, nhất là khi source chứa nhiều năm dữ liệu hoặc cardinality cao.

Các checkpoint tiếp theo sử dụng change detection để tìm nhóm có thay đổi. Ví dụ, nếu transform nhóm theo customer, khi chỉ customer A và C có event mới, transform tập trung cập nhật kết quả của A và C thay vì tính lại mọi customer.

Khi `date_histogram` được dùng trong `group_by`, transform cũng có thể nhận diện các time bucket thay đổi và chỉ cập nhật các bucket đó.

Không đánh giá hiệu năng continuous transform chỉ bằng checkpoint đầu tiên. Hãy đo riêng thời gian bootstrap ban đầu và thời gian xử lý ổn định sau đó.

## 6. Mốc thời gian trong checkpoint

Stats API cung cấp thông tin về checkpoint đã hoàn tất và checkpoint tiếp theo. Một số field quan trọng:

- `checkpointing.last.checkpoint`: số thứ tự checkpoint gần nhất đã hoàn tất.
- `checkpointing.last.timestamp_millis`: thời điểm checkpoint gần nhất được ghi nhận.
- `checkpointing.last.time_upper_bound_millis`: giới hạn trên của cửa sổ thời gian checkpoint đã xử lý.
- `checkpointing.changes_last_detected_at`: thời điểm transform gần nhất phát hiện thay đổi.
- `checkpointing.next`: thông tin checkpoint tiếp theo nếu đang được chuẩn bị hoặc chạy.

`timestamp_millis` và `time_upper_bound_millis` có ý nghĩa khác nhau. Timestamp cho biết thời điểm của checkpoint; time upper bound thể hiện giới hạn dữ liệu thời gian mà checkpoint đã xử lý. Với transform dùng date histogram, giới hạn này có thể được làm tròn theo ranh giới bucket.

Đừng dùng thời điểm checkpoint hoàn tất như thể nó chính là thời điểm mới nhất của event nghiệp vụ. Một event có thể được ingest sau event khác nhưng mang event timestamp cũ.

## 7. Chọn sync time field

Continuous transform cần khai báo `sync.time.field`, là field kiểu date dùng để nhận diện dữ liệu mới hoặc thay đổi.

Ví dụ:

```json
{
  "sync": {
    "time": {
      "field": "event.ingested"
    }
  }
}
```

Elastic khuyến nghị dùng **ingest timestamp** trong phần lớn trường hợp. Nếu dữ liệu theo ECS, có thể dùng `event.ingested`. Nếu chưa có field này, có thể thêm qua ingest pipeline bằng `_ingest.timestamp`.

Không nên mặc định dùng event time như `order_date` hoặc thời gian thiết bị gửi lên làm sync field. Event có thể đến trễ, đến sai thứ tự hoặc mang timestamp lịch sử. Nếu timestamp của document nằm ngoài cửa sổ checkpoint hiện tại, transform có thể không nhận ra thay đổi đó.

Nên tách hai mục đích:

- `event.ingested`: dùng cho checkpoint/change detection.
- `event.created`, `order_date` hoặc timestamp nghiệp vụ: dùng để group, filter hoặc tính toán trong aggregation.

Sync field nên là field đã được index trong source. Dùng runtime field làm time field có thể làm transform chậm vì Elasticsearch phải tính giá trị ở thời điểm search.

## 8. Thêm ingest timestamp bằng ingest pipeline

Nếu source chưa có ingest timestamp, có thể tạo pipeline:

```http
PUT /_ingest/pipeline/set_event_ingested
{
  "description": "Ghi thời điểm document được ingest vào Elasticsearch",
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}"
      }
    }
  ]
}
```

Sau đó áp dụng pipeline vào indexing request hoặc cấu hình pipeline mặc định cho source index phù hợp. Mapping của field nên là `date`.

Ví dụ mapping:

```http
PUT /orders-events-v1
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "ingested": {
            "type": "date"
          }
        }
      },
      "order_date": {
        "type": "date"
      },
      "customer_id": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "double"
      }
    }
  }
}
```

Khi dùng pipeline, hãy xác minh document thực tế có `event.ingested` và field được parse đúng múi giờ/định dạng. Nếu một phần document không có sync field, transform có thể bỏ qua dữ liệu đó trong change detection.

## 9. Frequency: chu kỳ kiểm tra source

`frequency` xác định khoảng thời gian giữa các lần scheduler kiểm tra thay đổi trong source index. Giá trị mặc định là `1m`; phạm vi được hỗ trợ từ `1s` đến `1h`.

Ví dụ:

```json
{
  "frequency": "2m"
}
```

Frequency ngắn giúp transform phát hiện thay đổi thường xuyên hơn, nhưng làm tăng số lần kiểm tra và có thể tăng search/index workload. Frequency dài giảm áp lực lên cluster nhưng destination sẽ chậm cập nhật hơn.

Frequency không phải SLA latency và cũng không có nghĩa mỗi lần scheduler chạy là một checkpoint hoàn tất. Nếu checkpoint trước chưa xong, lần trigger tiếp theo có thể bị bỏ qua để thử lại ở chu kỳ kế tiếp.

Chọn frequency dựa trên ingest rate, yêu cầu freshness, thời gian checkpoint trung bình và tài nguyên còn lại của cluster. Không đặt `1s` chỉ vì muốn dashboard cập nhật nhanh.

## 10. Delay: dành chỗ cho dữ liệu đến muộn

`sync.time.delay` lùi giới hạn trên của cửa sổ tìm kiếm so với thời gian hiện tại. Giá trị mặc định là `60s`.

Ví dụ:

```json
{
  "sync": {
    "time": {
      "field": "event.ingested",
      "delay": "90s"
    }
  }
}
```

Nếu thời điểm hiện tại là 10:00 và delay là 90 giây, transform chỉ xử lý dữ liệu đến giới hạn khoảng 09:58:30 thay vì cố xử lý phần dữ liệu mới nhất ngay lập tức. Điều này cho phép các document vừa được ingest có thời gian trở nên searchable trước khi checkpoint quét chúng.

Delay cần phản ánh độ trễ thực tế của hệ thống ingest: hàng đợi, batch producer, network, ingest pipeline và refresh visibility. Delay quá nhỏ làm tăng nguy cơ bỏ lỡ dữ liệu chưa searchable; delay quá lớn làm destination cũ hơn.

Delay không phải cơ chế tự động tìm lại mọi document có timestamp lịch sử. Nếu event đến rất muộn với timestamp cũ hơn time upper bound, dùng ingest timestamp làm sync field hoặc thiết kế backfill riêng.
## 11. Frequency, delay và độ trễ cập nhật

Độ trễ quan sát được ở destination chịu ảnh hưởng bởi nhiều thành phần:

```text
Observed freshness lag
  ≈ ingest visibility delay
  + sync delay
  + scheduler wait
  + checkpoint processing time
  + destination refresh visibility
```

Đây là mô hình ước lượng để lập kế hoạch, không phải công thức SLA chính xác. Một checkpoint có thể chạy lâu hơn frequency; khi đó scheduler không thể tạo checkpoint hoàn tất theo đúng chu kỳ danh nghĩa.

Ví dụ cấu hình:

| Frequency | Delay | Đặc điểm |
|---|---|---|
| 30s | 30s | Cập nhật thường xuyên, cần ingest ổn định và cluster đủ capacity. |
| 1m | 60s | Giá trị mặc định phổ biến, phù hợp workload có ingest delay ngắn. |
| 5m | 2m | Giảm tần suất kiểm tra, phù hợp dashboard không cần cập nhật từng phút. |
| 15m | 5m | Giảm overhead cho transform lớn, chấp nhận destination trễ hơn. |

Không cộng các con số trên thành cam kết latency. Hãy đo p50/p95 thời gian checkpoint và freshness thực tế trên dữ liệu đại diện.

## 12. Ví dụ nghiệp vụ: tổng hợp đơn hàng theo khách hàng và ngày

Giả sử source index `orders-events-*` lưu event đơn hàng với các field:

| Field | Kiểu dữ liệu | Mục đích |
|---|---|---|
| `customer_id` | keyword | Nhóm theo khách hàng |
| `order_id` | keyword | Đếm số đơn |
| `order_date` | date | Nhóm theo ngày nghiệp vụ |
| `total_amount` | double | Tính tổng doanh thu |
| `event.ingested` | date | Đồng bộ checkpoint |

Mục tiêu là tạo destination `orders-customer-daily`, mỗi document biểu diễn một khách hàng trong một ngày, gồm số đơn, doanh thu và thời điểm ingest mới nhất.

Dùng `event.ingested` làm sync field vì event có thể đến trễ; dùng `order_date` làm date histogram để phân tích theo ngày nghiệp vụ.

## 13. Tạo continuous pivot transform

Ví dụ cấu hình:

```http
PUT /_transform/orders-customer-daily
{
  "description": "Tổng hợp số đơn và doanh thu theo khách hàng và ngày",
  "source": {
    "index": "orders-events-*",
    "query": {
      "term": {
        "event_type": "order_completed"
      }
    }
  },
  "dest": {
    "index": "orders-customer-daily"
  },
  "frequency": "1m",
  "sync": {
    "time": {
      "field": "event.ingested",
      "delay": "90s"
    }
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id",
          "missing_bucket": false
        }
      },
      "order_day": {
        "date_histogram": {
          "field": "order_date",
          "calendar_interval": "day"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "gross_sales": {
        "sum": {
          "field": "total_amount"
        }
      },
      "latest_ingest": {
        "max": {
          "field": "event.ingested"
        }
      }
    }
  }
}
```

Cấu hình này tạo một summary document cho mỗi cặp `customer_id` và `order_day`. `frequency` yêu cầu kiểm tra source mỗi phút; `delay` giữ lại 90 giây dữ liệu gần nhất để tránh xử lý quá sớm.

Các field dùng cho `terms`, date histogram và aggregation cần có mapping phù hợp. Nếu dữ liệu thiếu `customer_id`, ví dụ này bỏ qua nhóm đó vì `missing_bucket` là false.

## 14. Preview trước khi start

Dùng Preview API để kiểm tra kết quả dự kiến và mapping destination được suy luận:

```http
POST /_transform/_preview
{
  "source": {
    "index": "orders-events-*",
    "query": {
      "term": {
        "event_type": "order_completed"
      }
    }
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      },
      "order_day": {
        "date_histogram": {
          "field": "order_date",
          "calendar_interval": "day"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "gross_sales": {
        "sum": {
          "field": "total_amount"
        }
      }
    }
  }
}
```

Kiểm tra document mẫu, tên field đầu ra, kiểu dữ liệu và số nhóm. Preview giúp phát hiện mapping suy luận không phù hợp trước khi transform bắt đầu.

Nếu cần custom mapping hoặc settings như shard count, hãy tạo destination index trước khi start transform. Transform tự suy luận mapping khi có thể, nhưng không thể dựa vào index template để ghi đè mọi mapping đã suy luận. Đối với field sinh từ script, cần đặc biệt kiểm tra kiểu dữ liệu và có thể phải tạo mapping destination thủ công.

## 15. Start và theo dõi trạng thái transform

Sau khi tạo transform, start nó:

```http
POST /_transform/orders-customer-daily/_start
```

Lấy cấu hình:

```http
GET /_transform/orders-customer-daily
```

Các trạng thái thường gặp:

| State | Ý nghĩa |
|---|---|
| `started` | Transform đang chạy nhưng hiện không tích cực indexing. |
| `indexing` | Transform đang xử lý và ghi document. |
| `stopping` | Đang dừng. |
| `stopped` | Đã dừng. |
| `failed` | Transform gặp lỗi không thể tự phục hồi theo chính sách retry hiện tại. |
| `aborting` | Đang hủy xử lý. |

Một transform ở trạng thái `started` không đồng nghĩa nó không hoạt động. Nếu source không có thay đổi trong chu kỳ hiện tại, transform có thể ở trạng thái started và chờ lần kiểm tra kế tiếp.

## 16. Get Transform Stats API

Stats API là công cụ chính để theo dõi checkpoint, tiến độ, thời gian search/index và health:

```http
GET /_transform/orders-customer-daily/_stats
```

Có thể lấy thông tin cơ bản với:

```http
GET /_transform/orders-customer-daily/_stats?basic=true
```

Từ Elasticsearch 8.13, `basic=true` bỏ qua một số thống kê cần tính toán nặng như `operations_behind`, `changes_last_detected_at`, `last_search_time` và timestamp checkpoint. Dùng basic mode khi cần kiểm tra nhẹ, và dùng đầy đủ khi điều tra độ trễ.

Stats API yêu cầu quyền cluster `monitor_transform` cùng quyền đọc và xem metadata của source index. Tài khoản quản lý transform cần quyền quản trị transform và quyền trên source/destination tương ứng.

Để quản lý transform qua Elasticsearch API, user cần `manage_transform` hoặc built-in role `transform_admin`, cùng quyền `read` và `view_index_metadata` trên source. Destination thường cần `create_index`, `index`, `manage` và `read`; nếu dùng retention policy, cần thêm `delete`. Nếu transform dùng ingest pipeline, cần `read_pipeline`. Cluster cũng cần ít nhất một node có transform role.

## 17. Đọc checkpointing và checkpoint progress

Một phần response có thể trông như sau:

```json
{
  "count": 1,
  "transforms": [
    {
      "id": "orders-customer-daily",
      "state": "indexing",
      "stats": {
        "documents_processed": 12500,
        "documents_indexed": 420,
        "search_failures": 0,
        "index_failures": 0,
        "exponential_avg_checkpoint_duration_ms": 18500
      },
      "checkpointing": {
        "last": {
          "checkpoint": 12,
          "timestamp_millis": 1790000000000,
          "time_upper_bound_millis": 1789999910000
        },
        "next": {
          "checkpoint": 13,
          "checkpoint_progress": {
            "total_docs": 3000,
            "docs_processed": 1200,
            "docs_indexed": 95,
            "docs_remaining": 1800,
            "percent_complete": 40
          }
        }
      },
      "health": {
        "status": "green"
      }
    }
  ]
}
```

Các giá trị trên chỉ minh họa cấu trúc. Trong response thực tế, một số field chỉ xuất hiện khi checkpoint đang chạy hoặc khi dùng Stats API đầy đủ.

Cách đọc:

- `last.checkpoint`: checkpoint hoàn tất gần nhất.
- `next.checkpoint`: checkpoint đang được xử lý hoặc kế tiếp.
- `checkpoint_progress.percent_complete`: tiến độ của checkpoint hiện tại nếu được cung cấp.
- `docs_remaining`: số document còn phải xử lý trong checkpoint.
- `exponential_avg_checkpoint_duration_ms`: thời gian checkpoint trung bình theo exponential moving average.
- `health.status`: trạng thái sức khỏe của transform.

Không suy luận rằng `documents_processed` phải bằng `documents_indexed`. Transform có thể xử lý nhiều source documents nhưng chỉ tạo hoặc cập nhật ít summary documents vì nhiều source events được gom thành một nhóm.

## 18. Đo độ trễ và mức độ tụt sau source

Một số field giúp đánh giá transform có theo kịp source không:

| Field | Cách dùng |
|---|---|
| `operations_behind` | Chỉ báo lượng công việc transform còn trễ theo phép đo của transform. |
| `changes_last_detected_at` | Thời điểm gần nhất phát hiện thay đổi trong source. |
| `last_search_time` | Thời điểm search source gần nhất của transform. |
| `checkpointing.last.time_upper_bound_millis` | Giới hạn trên của dữ liệu thời gian đã được checkpoint xử lý. |
| `checkpoint_duration_time_exp_avg` | Xu hướng thời gian hoàn tất checkpoint. |
| `checkpoint_progress.percent_complete` | Tiến độ checkpoint đang chạy. |

Nếu `operations_behind` tăng liên tục, checkpoint duration dài hơn frequency và `last_search_time` ít cập nhật, transform có thể đang không theo kịp lượng thay đổi. Cần xem cả source ingest rate và thời gian search/index, không kết luận từ một field đơn lẻ.

Có thể xem danh sách transform nhanh bằng CAT API:

```http
GET /_cat/transforms?v=true&h=id,state,checkpoint,checkpoint_progress,frequency,last_search_time,checkpoint_duration_time_exp_avg,documents_processed,documents_indexed
```

CAT API thuận tiện để con người quan sát nhiều transform cùng lúc; Stats API phù hợp khi cần JSON chi tiết để giám sát tự động.

## 19. Vì sao delay quá nhỏ có thể làm thiếu dữ liệu?

Sau khi document được index, nó chưa chắc đã searchable ngay. Refresh interval và độ trễ ingest có thể khiến transform chạy trước khi document xuất hiện trong kết quả search.

Continuous transform dịch chuyển cửa sổ kiểm tra theo thời gian và không chồng lấn. Nếu document mang sync timestamp nằm trong cửa sổ đã quét nhưng chưa searchable lúc transform thực hiện search, document có thể không được đưa vào destination ở checkpoint đó.

Delay nhỏ hoặc bằng 0 làm rủi ro này cao hơn. Hãy đo thời gian từ lúc event được tạo, đến lúc được index và searchable; sau đó chọn delay đủ lớn để bao phủ độ trễ thực tế và biến động.

Đừng đặt delay tùy ý quá lớn vì destination sẽ chậm cập nhật. Mục tiêu là cân bằng tính đầy đủ và freshness.

## 20. Event đến muộn và timestamp nằm ngoài cửa sổ

Ví dụ một thiết bị phát event có `event.created=08:00`, nhưng do offline nên event chỉ được ingest vào Elasticsearch lúc 11:00.

Nếu transform sync bằng `event.created`, checkpoint đã tiến đến 10:55 thì event 08:00 có thể nằm ngoài cửa sổ mới và không được phát hiện. Tăng delay chỉ giúp trong phạm vi độ trễ mà bạn dự kiến; một event đến muộn nhiều giờ hoặc nhiều ngày vẫn có thể bị bỏ lỡ.

Thiết kế tốt hơn là:

- Ghi `event.ingested` khi document thực sự vào Elasticsearch.
- Dùng `event.ingested` làm `sync.time.field`.
- Dùng `event.created` làm field nghiệp vụ để group hoặc tính khoảng thời gian.
- Nếu source document được cập nhật, cập nhật lại ingest timestamp để transform nhận diện thay đổi.
- Với dữ liệu backfill lịch sử, chạy batch transform riêng hoặc thiết kế quy trình backfill có kiểm soát.

## 21. Cập nhật và xóa document trong source

Continuous transform phù hợp nhất với mô hình dữ liệu mới được ingest có timestamp tăng theo thời gian. Nó có các giới hạn quan trọng:

- Entity chỉ được nhận diện là thay đổi nếu sync time field của document cũng được cập nhật và nằm trong cửa sổ checkpoint đang kiểm tra.
- Nếu sửa document nhưng giữ nguyên sync timestamp cũ, transform có thể không nhận ra thay đổi.
- Khi document bị xóa khỏi source, transform không tự động suy ra rằng summary document tương ứng phải bị xóa khỏi destination.
- Khi xóa các source indices khỏi index pattern, những entity chỉ tồn tại trong index bị xóa có thể vẫn còn trong destination.

Nếu nghiệp vụ cần phản ánh update/delete chính xác, hãy thiết kế tombstone hoặc event thay đổi có ingest timestamp, hoặc tái tạo transform/destination theo quy trình phù hợp. Không coi continuous transform như CDC tổng quát bảo đảm mọi thao tác delete source đều được đồng bộ.

## 22. Xử lý dữ liệu lịch sử và backfill

Có hai trường hợp khác nhau:

**Backfill ban đầu:** tạo transform mới để tổng hợp toàn bộ dữ liệu lịch sử. Checkpoint đầu tiên xử lý phần source query phù hợp. Hãy dự trù thời gian, CPU, heap, disk I/O và write load.

**Backfill bổ sung:** dữ liệu cũ được ingest sau khi transform đã chạy qua time range tương ứng. Nếu sync field là event time, các document cũ có thể nằm ngoài cửa sổ. Dùng ingest timestamp cho change detection hoặc chạy một batch/backfill riêng.

Không chỉ tăng frequency để xử lý backfill. Nếu lượng dữ liệu lớn, checkpoint có thể kéo dài hơn chu kỳ scheduler và gây áp lực cho cluster. Có thể giới hạn source query, chia giai đoạn backfill hoặc throttle transform.

## 23. Xử lý lỗi checkpoint

Lỗi transform thường liên quan đến search hoặc indexing. Có ba nhóm hành vi:

| Nhóm lỗi | Hành vi |
|---|---|
| Temporary failure | Transform thử lại. Sau 10 lần thất bại liên tiếp, transform chuyển sang failed. |
| Irrecoverable failure | Transform thất bại ngay, ví dụ source index không tồn tại. |
| Adjustment failure | Transform điều chỉnh cấu hình xử lý rồi thử lại, ví dụ giảm số bucket khi gặp parent circuit breaker. |

Khi gặp circuit breaker trong composite aggregation, transform có thể giảm page size để thử lại. Nếu giảm đến mức tối thiểu mà vẫn thất bại, transform chuyển sang failed.

Nếu node đang chạy transform bị lỗi, transform có thể khởi động lại từ cursor position được persist gần nhất. Một phần công việc đã làm có thể được lặp lại, nhưng cơ chế này hỗ trợ giữ tính nhất quán.

## 24. Chẩn đoán transform bị failed hoặc không tiến triển

Bắt đầu bằng Stats API:

```http
GET /_transform/orders-customer-daily/_stats
```

Kiểm tra:

- `state` và `reason`.
- `health.status` và `health.issues`.
- `search_failures` và `index_failures`.
- `checkpoint_progress`, `docs_remaining` và `percent_complete`.
- Node đang chạy transform.
- Checkpoint duration và operations behind.

Có thể kiểm tra persistent task:

```http
GET /_tasks?actions=data_frame/transforms*&detailed
```

Transform notifications được lưu trong index `.transform-notifications-read`; có thể tìm theo transform ID:

```http
GET /.transform-notifications-read/_search
{
  "query": {
    "term": {
      "transform_id": "orders-customer-daily"
    }
  },
  "sort": [
    {
      "@timestamp": "desc"
    }
  ]
}
```

Kiểm tra Elasticsearch logs trên node đang chạy transform. Nếu source shard lỗi hoặc search trả partial results, hãy xử lý cluster/shard trước khi start lại transform.

## 25. Tuning frequency, page size và workload

Transform sử dụng search aggregation và indexing. Nó không thể dùng ít tài nguyên hơn các thao tác search/aggregation/indexing mà nó thực hiện.

Một số cách điều chỉnh:

- **Tăng frequency interval**: giảm tần suất kiểm tra, chấp nhận destination cũ hơn.
- **Giới hạn source query**: chỉ xử lý index, event type hoặc time range cần thiết.
- **Dùng indexed fields**: tránh runtime/script field cho sync field và group-by nếu có thể.
- **Điều chỉnh `max_page_search_size`**: mặc định 500 bucket mỗi trang; có thể tăng throughput nhưng tăng memory và latency.
- **Dùng `docs_per_second`**: throttle tốc độ xử lý để giảm tác động lên workload khác.
- **Tạo destination index trước**: chọn shard count và mapping phù hợp với kích thước summary index.
- **Theo dõi checkpoint duration**: không để checkpoint thường xuyên vượt quá frequency.

`max_page_search_size` có phạm vi từ 10 đến 65.536 và mặc định 500; nếu circuit breaker xảy ra, transform có thể tự giảm page size. Giá trị này cũng cần tương thích với `index.max_terms_count` vì danh sách entity thay đổi được dùng trong terms query.

## 26. Retention policy và vòng đời destination

Transform có thể dùng retention policy để xóa summary document cũ khỏi destination dựa trên field date.

Ví dụ:

```json
{
  "retention_policy": {
    "time": {
      "field": "order_day",
      "max_age": "90d"
    }
  }
}
```

Retention policy tác động lên destination index, không xóa document trong source. Nó cần quyền delete trên destination index.

Không nên dùng ILM rollover theo cách thông thường cho destination transform nếu transform cần cập nhật các summary document cũ. Transform cập nhật destination hiện tại và không thể xóa document ở các backing indices đã rollover trước đó; điều này có thể tạo document trùng. Data stream cũng không được hỗ trợ làm destination vì transform cần update/delete document.

Nếu cần lưu summary theo thời gian, cân nhắc `date_histogram` group-by, retention policy hoặc chiến lược destination được thiết kế riêng.

## 27. Cập nhật, dừng và xóa transform

Cập nhật một số thuộc tính:

```http
POST /_transform/orders-customer-daily/_update
{
  "frequency": "3m",
  "docs_per_second": 800
}
```

Các thuộc tính được cập nhật (ngoại trừ description) có hiệu lực từ checkpoint tiếp theo theo quy tắc API. Vì vậy, sau khi update hãy theo dõi checkpoint kế tiếp để xác nhận cấu hình mới đã được áp dụng.

Dừng transform:

```http
POST /_transform/orders-customer-daily/_stop
```

Start lại:

```http
POST /_transform/orders-customer-daily/_start
```

Khi xóa transform:

```http
DELETE /_transform/orders-customer-daily
```

Xóa transform không tự xóa destination index hoặc Kibana index pattern. Nếu cần dọn các tài nguyên đó, hãy thực hiện riêng sau khi xác minh không còn workload phụ thuộc.

Với transform failed cần xóa, trước tiên dừng bằng `_stop?force=true`, sau đó mới gọi Delete Transform API.

## 28. Best practices

- **Chọn ingest timestamp làm sync field**: giúp nhận diện event mới đến Elasticsearch kể cả khi event time cũ.
- **Dùng field đã index**: sync field và group-by thường xuyên truy cập nên tránh runtime field nếu có thể.
- **Đặt delay theo dữ liệu đo được**: bao phủ ingest/refresh delay và out-of-order arrival.
- **Chọn frequency theo SLO freshness**: tính đến thời gian checkpoint thực tế và tải cluster.
- **Kiểm tra checkpoint đầu tiên riêng**: bootstrap lớn thường khác xa workload ổn định.
- **Đo Stats API**: theo dõi checkpoint duration, progress, operations behind, search/index failures và health.
- **Không bỏ qua delete semantics**: source deletion không tự động xóa summary tương ứng.
- **Dùng source query có chọn lọc**: tránh quét dữ liệu không liên quan.
- **Giữ destination index ổn định**: tránh data stream và ILM rollover gây cập nhật trùng.
- **Tạo mapping destination có chủ đích**: đặc biệt với script, numeric precision và field type không thể suy luận tốt.
- **Throttle khi cần**: bảo vệ search/index workload của ứng dụng khác.
- **Có quy trình backfill riêng**: không kỳ vọng continuous checkpoint tự tìm lại mọi timestamp lịch sử.
- **Lưu log và notification**: giúp điều tra transform failed và checkpoint không tiến triển.

## 29. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Destination trễ hơn frequency | Checkpoint mất nhiều thời gian hoặc scheduler bỏ qua tick khi checkpoint trước còn chạy. | Xem checkpoint duration, operations behind và giảm workload hoặc tăng interval. |
| Document đến muộn không xuất hiện | Sync field dùng event time cũ hoặc delay quá nhỏ. | Dùng ingest timestamp, tăng delay theo số đo hoặc backfill riêng. |
| Update source không cập nhật summary | Sync field không được thay đổi cùng document. | Cập nhật sync timestamp khi sửa source hoặc phát event mới. |
| Xóa source nhưng summary vẫn còn | Continuous transform không tự đồng bộ source deletes. | Dùng tombstone, cleanup, retention hoặc tạo lại destination theo quy trình. |
| Transform failed do circuit breaker | Composite aggregation/page size vượt khả năng memory hiện tại. | Giảm page size, giới hạn source query, giảm concurrency hoặc tăng capacity. |
| Checkpoint đầu tiên rất lâu | Phải xử lý toàn bộ dữ liệu lịch sử. | Chạy trong cửa sổ ít tải, chia backfill hoặc giới hạn source query. |
| `search_failures` tăng | Source shard lỗi, timeout hoặc partial search results. | Kiểm tra source cluster health, shard failures và logs. |
| `index_failures` tăng | Mapping mismatch, ingest pipeline lỗi hoặc destination write rejection. | Kiểm tra destination mapping, pipeline và indexing errors. |
| Destination có mapping sai | Mapping suy luận không phù hợp hoặc script tạo field động. | Preview transform và tạo destination mapping thủ công trước khi start. |
| Transform dùng nhiều tài nguyên | Frequency quá ngắn, query rộng, page size lớn hoặc nhiều transform chạy đồng thời. | Tăng frequency, giới hạn source, throttle và đo từng transform. |
| Document trùng sau ILM rollover | Transform không xóa document ở destination index cũ. | Không dùng ILM rollover thông thường cho destination; thiết kế theo date histogram/retention. |
| Xóa transform nhưng destination vẫn còn | Delete Transform không xóa destination index. | Xóa index riêng sau khi xác minh không còn consumer. |

## 30. Bài tập thực hành

**Bài 1 — Checkpoint.** Continuous transform tạo checkpoint khi nào?

*Đáp án:* Khi scheduler kiểm tra source và phát hiện dữ liệu mới hoặc thay đổi cần áp dụng vào destination. Nếu không có thay đổi, nó chờ chu kỳ tiếp theo.

**Bài 2 — Frequency.** Frequency mặc định là bao nhiêu và có nghĩa là gì?

*Đáp án:* `1m`; đó là khoảng giữa các lần kiểm tra source, không phải cam kết checkpoint hoàn tất mỗi phút.

**Bài 3 — Delay.** Vì sao `sync.time.delay` được đặt thành 90 giây?

*Đáp án:* Để lùi time upper bound, dành thời gian cho dữ liệu vừa ingest trở nên searchable và giảm nguy cơ bỏ lỡ event đến muộn.

**Bài 4 — Sync field.** Vì sao nên dùng `event.ingested` thay cho `event.created`?

*Đáp án:* Ingest timestamp phản ánh lúc Elasticsearch nhận dữ liệu; event timestamp có thể cũ hoặc đến sai thứ tự nên có thể nằm ngoài cửa sổ checkpoint.

**Bài 5 — Checkpoint đầu tiên.** Vì sao checkpoint đầu tiên thường lâu hơn các checkpoint tiếp theo?

*Đáp án:* Nó phải tổng hợp toàn bộ source data phù hợp, trong khi checkpoint sau thường chỉ xử lý các entity hoặc time bucket đã thay đổi.

**Bài 6 — Change detection.** Transform nhóm theo customer. Nếu chỉ customer A và C có event mới, transform có phải tính lại mọi customer không?

*Đáp án:* Không. Change detection có thể giới hạn việc cập nhật vào các entity thay đổi.

**Bài 7 — Độ trễ.** Vì sao destination có thể trễ hơn `frequency + delay`?

*Đáp án:* Vì checkpoint processing time, scheduler wait, ingest visibility và destination refresh cũng ảnh hưởng freshness.

**Bài 8 — Event đến muộn.** Event time cũ hơn time upper bound nhưng event vừa được ingest. Nên xử lý thế nào?

*Đáp án:* Dùng ingest timestamp làm sync field; giữ event time riêng cho phân tích hoặc chạy backfill.

**Bài 9 — Source delete.** Continuous transform có tự xóa summary document khi source document bị xóa không?

*Đáp án:* Không. Cần thiết kế tombstone, cleanup, retention hoặc tái tạo destination phù hợp.

**Bài 10 — Stats.** API nào cung cấp checkpoint progress, search/index failures và operations behind?

*Đáp án:* `GET /_transform/{transform_id}/_stats`.

**Bài 11 — Circuit breaker.** Transform có thể làm gì khi composite aggregation gặp circuit breaker?

*Đáp án:* Giảm page size và retry; nếu vẫn lỗi ở mức tối thiểu thì transform có thể chuyển sang failed.

**Bài 12 — Destination.** Vì sao data stream không phù hợp làm transform destination?

*Đáp án:* Transform cần update/delete summary documents, trong khi data stream được thiết kế cho ghi nối tiếp và không hỗ trợ update/delete trực tiếp như index thông thường.

## 31. Tài liệu tham khảo

- [Elastic — Transforms overview](https://www.elastic.co/docs/explore-analyze/transforms/transform-overview): pivot/latest, batch/continuous và performance considerations.
- [Elastic — How checkpoints work](https://www.elastic.co/docs/explore-analyze/transforms/transform-checkpoints): checkpoint lifecycle, sync timestamp, change detection và error handling.
- [Elastic — Transform limitations](https://www.elastic.co/docs/explore-analyze/transforms/transform-limitations): late-arriving data, update/delete semantics, page size, destination và ILM limitations.
- [Elastic — Create a transform API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-transform-put-transform): source, pivot, sync, frequency, delay và retention policy.
- [Elastic — Get transform stats API](https://www.elastic.co/docs/api/elasticsearch/v9/operation/operation-transform-get-transform-stats): checkpointing, progress, operations behind, health và usage statistics.
- [Elastic — CAT transforms API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-transforms): theo dõi nhiều transform và các cột checkpoint.
- [Elastic — Update a transform API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-transform-update-transform): cập nhật frequency, delay, page size và các thuộc tính transform.
- [Elastic — Transform troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/transform-troubleshooting): notifications, Stats API, task API và Elasticsearch logs.
- [Elastic — Transforms at scale](https://www.elastic.co/docs/explore-analyze/transforms/transform-scale): tối ưu frequency, source query, destination shards, page size và throughput.
- [Elastic — Transform setup and privileges](https://www.elastic.co/docs/explore-analyze/transforms/transform-setup): transform node và quyền quản lý source/destination.

**Ghi nhớ:** Continuous transform dùng sync time field để phát hiện thay đổi, frequency để định kỳ kiểm tra và delay để tránh xử lý quá sớm dữ liệu vừa ingest. Checkpoint chỉ hoàn tất sau khi các entity/time bucket thay đổi đã được cập nhật vào destination. Hãy theo dõi Stats API, chọn ingest timestamp làm sync field, đo độ trễ thực tế và thiết kế riêng cho late-arriving data, update và delete.

