# Kiểm thử aggregation gần đúng và sai số cho phép

Elasticsearch có nhiều aggregation trả về kết quả gần đúng để giữ chi phí CPU, bộ nhớ và network ở mức phù hợp khi dữ liệu lớn hoặc được phân tán trên nhiều shard. Ví dụ, `terms` có thể bỏ sót một số bucket ít phổ biến ở từng shard trước khi coordinator hợp nhất kết quả; `cardinality` ước lượng số giá trị phân biệt; `percentiles` ước lượng các phân vị bằng cấu trúc dữ liệu thống kê; `sampler` chỉ phân tích một mẫu document.

Vì vậy, kiểm thử aggregation không phải lúc nào cũng nên so sánh kết quả với một con số tuyệt đối. Cần xác định nguồn sai số, tạo dữ liệu kiểm thử có phân phối phù hợp, xây dựng giá trị tham chiếu đủ tin cậy và đặt **error budget** theo ý nghĩa nghiệp vụ. Một dashboard chấp nhận cardinality lệch 1% có thể không chấp nhận percentile p99 lệch 100 ms trong hệ thống thanh toán.

## 1. Phân biệt aggregation chính xác và gần đúng

Trước khi viết test, cần biết aggregation đang kiểm tra có đảm bảo kết quả chính xác hay chỉ ước lượng:

| Aggregation | Cách hoạt động khái quát | Nguồn sai số thường gặp | Cách kiểm tra |
|---|---|---|---|
| `terms` | Mỗi shard gửi các bucket ứng viên; coordinator hợp nhất top bucket | Candidate bị bỏ ở shard, `size`/`shard_size`, phân phối dữ liệu lệch | Đọc `doc_count_error_upper_bound`, so sánh với baseline chính xác |
| `cardinality` | Dùng HyperLogLog++ để ước lượng số giá trị phân biệt | Độ chính xác của cấu trúc sketch và `precision_threshold` | So sánh với distinct count chính xác, đo absolute/relative error |
| `percentiles` | Dùng cấu trúc tóm tắt phân phối như t-digest hoặc HDR histogram | Nén dữ liệu, phân phối lệch, đuôi dài và mật độ quanh percentile | So sánh với quantile tham chiếu theo cùng định nghĩa và tolerance |
| `sampler` | Chỉ lấy một số document tốt nhất theo score trên mỗi shard | Mẫu không đại diện, score bias, shard distribution | Đánh giá xu hướng/kết quả thống kê với error budget, không đòi khớp từng bucket |
| `composite` | Duyệt bucket theo trang bằng `after_key` | Không phải phép ước lượng top bucket; có thể thiếu nếu không duyệt hết trang | Duyệt đến hết và đối chiếu toàn bộ bucket với baseline |

`track_total_hits` là tùy chọn đếm số hit của search request, độc lập với độ chính xác của aggregation. Bật exact total hits không làm `terms`, `cardinality` hoặc `percentiles` trở thành phép tính chính xác.

## 2. Xác định error budget trước khi kiểm thử

Một test hữu ích bắt đầu từ yêu cầu nghiệp vụ. Hãy ghi rõ đại lượng tham chiếu, mức sai số cho phép, cách tính sai số và hành vi khi kết quả nằm sát ngưỡng.

Hai cách đo cơ bản:

**Sai số tuyệt đối:**

\[
E_{abs} = |estimate - reference|
\]

**Sai số tương đối:**

\[
E_{rel} = \frac{|estimate-reference|}{\max(|reference|,\epsilon)}
\]

Trong đó `epsilon` là giá trị nhỏ dương để tránh chia cho 0. Với số đếm nhỏ hoặc reference gần 0, nên dùng ngưỡng sai số tuyệt đối; với cardinality lớn, sai số tương đối thường dễ diễn giải hơn.

Ví dụ error budget minh họa:

| Chỉ số | Reference | Ngưỡng test ví dụ | Lý do |
|---|---:|---:|---|
| Top category count | 100.000 document | Sai số tối đa 100 document | Tương đương 0,1% |
| Cardinality user | 500.000 user | Sai số tương đối tối đa 1% | Dashboard cần xu hướng quy mô lớn |
| p95 latency | 250 ms | Sai số tuyệt đối tối đa 5 ms | Phục vụ so sánh hiệu năng |
| p99 latency | 1.500 ms | Sai số tương đối tối đa 3% | Nhạy với đuôi phân phối |
| Sampled category share | 20% | Sai số tuyệt đối tối đa 2 điểm phần trăm | Phù hợp phân tích xu hướng |

Các con số trên chỉ là ví dụ. Ngưỡng thật phải xuất phát từ SLA/SLO, tác động nghiệp vụ, kích thước dữ liệu và khả năng chi trả tài nguyên. Không chọn tolerance sau khi đã nhìn kết quả test chỉ để làm test pass.

## 3. Tạo fixture kiểm thử có khả năng bộc lộ sai số

Fixture chỉ có vài document hoặc chỉ có một shard thường không bộc lộ được vấn đề phân phối top bucket. Nên tạo dataset có đặc điểm gần với production:

- Có nhiều primary shard để kiểm tra bước hợp nhất bucket phân tán.
- Có category phổ biến, category trung bình và long tail gồm nhiều category hiếm.
- Có phân phối không đều giữa các shard hoặc tenant.
- Có cardinality thấp, trung bình và rất cao.
- Có numeric distribution lệch, nhiều giá trị trùng, outlier và đuôi dài.
- Có document thiếu field hoặc giá trị null nếu dữ liệu thật có trường hợp đó.
- Dùng seed và dữ liệu xác định để test có thể lặp lại.

Ví dụ tạo index test:

```http
PUT aggregation-test
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "category": { "type": "keyword" },
      "user_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "latency_ms": { "type": "double" },
      "amount": { "type": "scaled_float", "scaling_factor": 100 },
      "@timestamp": { "type": "date" }
    }
  }
}
```

Tạo dữ liệu với ID ổn định và phân phối đã biết. Ví dụ 100.000 document có 5 category lớn và hàng nghìn category hiếm; `user_id` có 40.000 giá trị phân biệt; `latency_ms` có phần lớn giá trị thấp nhưng một đuôi dài chứa các outlier. Có thể dùng bulk fixture generator với seed cố định để tạo cùng dataset ở mỗi lần chạy.

Sau khi nạp fixture, yêu cầu refresh trước khi chạy test:

```http
POST aggregation-test/_refresh
```

Hoặc dùng `refresh=wait_for` trong thao tác ghi cuối cùng. Không để test chạy trước khi document đã searchable, nếu không kết quả sai do refresh timing sẽ bị nhầm với sai số aggregation.

## 4. Kiểm thử `terms` aggregation trên nhiều shard

`terms` thường dùng để lấy top category, status hoặc brand. Trong cluster nhiều shard, mỗi shard chỉ gửi một số bucket ứng viên đến coordinator. Nếu một category có lượng document đáng kể nhưng phân bố không đồng đều, bucket đó có thể không lọt vào danh sách ứng viên của một số shard; số đếm hợp nhất vì vậy có thể thấp hơn thực tế.

Ví dụ request:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Các trường quan trọng trong response:

| Trường | Ý nghĩa |
|---|---|
| `buckets[].key` | Giá trị category của bucket |
| `buckets[].doc_count` | Số document được đếm cho bucket đã trả về |
| `doc_count_error_upper_bound` | Cận trên sai số đếm bucket trong những chế độ ordering mà Elasticsearch có thể tính được |
| `sum_other_doc_count` | Tổng số document thuộc các bucket không được trả về trong danh sách bucket hiện tại |
| `buckets[].doc_count_error_upper_bound` | Cận sai số riêng từng bucket khi bật `show_term_doc_count_error` và chế độ hỗ trợ |

Ví dụ response rút gọn:

```json
{
  "aggregations": {
    "top_categories": {
      "doc_count_error_upper_bound": 12,
      "sum_other_doc_count": 840,
      "buckets": [
        {
          "key": "electronics",
          "doc_count": 42000,
          "doc_count_error_upper_bound": 4
        },
        {
          "key": "books",
          "doc_count": 18000,
          "doc_count_error_upper_bound": 2
        }
      ]
    }
  }
}
```

Các giá trị chỉ minh họa cách đọc response. `sum_other_doc_count` không phải sai số của từng bucket; nó cho biết số document thuộc các bucket bị bỏ khỏi danh sách trả về. `doc_count_error_upper_bound` là cận trên, không phải số document chắc chắn bị đếm thiếu. Với một số cách sắp xếp bucket, Elasticsearch không thể tính cận này và có thể trả `-1`; khi đó cần đối chiếu với baseline chính xác.

### Tác động của `size` và `shard_size`

- `size` quyết định số bucket cuối cùng coordinator trả về.
- `shard_size` quyết định số bucket ứng viên mỗi shard gửi lên coordinator.
- Tăng `shard_size` thường cải thiện độ chính xác của top bucket nhưng tăng memory, network và công việc hợp nhất.
- `min_doc_count` lọc bucket theo tổng số document sau khi hợp nhất.
- `shard_min_doc_count` có thể loại bucket ngay tại shard; đặt quá cao có thể làm mất bucket đáng lẽ xuất hiện ở kết quả cuối.

Test nên so sánh nhiều cấu hình `shard_size`, ví dụ mặc định, 2 lần và 5 lần `size`, rồi ghi nhận sai số cùng chi phí. Không mặc định tăng `shard_size` vô hạn là tốt; hãy tìm điểm đạt error budget với chi phí phù hợp.

### Ordering ảnh hưởng error bound

`terms` theo `_count` giảm dần là trường hợp phổ biến và Elasticsearch có thể cung cấp cận sai số. Sắp xếp theo `_key` tăng dần có semantics khác; một số cách sắp xếp theo `_count` tăng dần hoặc sub-aggregation có thể không cung cấp cận sai số hữu ích hoặc không đảm bảo top bucket toàn cục theo cách người dùng mong đợi.

Nếu yêu cầu là liệt kê mọi category theo key và đếm chính xác, dùng `composite` aggregation để duyệt hết bucket thay vì ép `terms` thành một phép liệt kê đầy đủ.

## 5. Tạo baseline chính xác cho `terms`

Không nên lấy kết quả của chính aggregation gần đúng làm ground truth. Có thể tạo baseline từ nguồn dữ liệu chuẩn hoặc dùng `composite` aggregation để duyệt tất cả key trong Elasticsearch.

Ví dụ composite aggregation:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "category": {
              "terms": { "field": "category" }
            }
          }
        ]
      }
    }
  }
}
```

Response trả `buckets` và có thể trả `after_key`. Tiếp tục request với `after` bằng `after_key` cho đến khi không còn bucket. Khi đã duyệt hết, có thể tạo map `category -> doc_count` để đối chiếu với kết quả `terms`.

Composite aggregation không phải cách rẻ nhất cho dashboard top category vì phải duyệt nhiều trang. Nó phù hợp làm baseline kiểm thử hoặc tác vụ cần liệt kê đầy đủ. Một lựa chọn khác là tính `GROUP BY category` trên database nguồn với cùng điều kiện filter và cùng snapshot.

### Assertions cho terms

Một test tốt có thể kiểm tra:

1. Các bucket phổ biến nhất có đúng key và thứ tự theo yêu cầu.
2. Sai số từng bucket không vượt error budget.
3. `doc_count_error_upper_bound` không vượt ngưỡng khi response cung cấp cận có ý nghĩa.
4. Nếu error bound là `-1`, so sánh trực tiếp với baseline.
5. `sum_other_doc_count` phù hợp với số document thuộc các bucket bị loại theo `size`.
6. Kết quả không bị timeout hoặc shard failure.

Không assert `sum_other_doc_count == 0` nếu `size` được thiết kế để chỉ lấy top N bucket. Cũng không assert mọi `doc_count` phải bằng baseline nếu test đang kiểm tra một aggregation gần đúng trên dataset phân tán.

## 6. Kiểm thử `cardinality` và HyperLogLog++

`cardinality` ước lượng số giá trị phân biệt của một field. Nó phù hợp với dashboard cần biết quy mô unique user, session, product hoặc IP ở tập dữ liệu lớn.

Ví dụ:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 3000
      }
    }
  }
}
```

Elasticsearch dùng HyperLogLog++ để ước lượng. `precision_threshold` điều chỉnh trade-off giữa độ chính xác và bộ nhớ. Giá trị mặc định thường là 3.000; ngưỡng tối đa được hỗ trợ là 40.000. Giá trị lớn hơn giới hạn được giới hạn theo mức tối đa. Với cardinality nhỏ hơn threshold, kết quả thường rất gần chính xác, nhưng không nên diễn giải threshold như một cam kết rằng mọi giá trị dưới ngưỡng luôn chính xác tuyệt đối.

### Kiểm tra nhiều mức precision

Chạy cùng một fixture với nhiều cấu hình:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 100
      }
    }
  }
}
```

Sau đó lặp lại với `precision_threshold` là 1.000, 3.000, 10.000 và 40.000. Ghi lại estimate, absolute error, relative error và latency. Kỳ vọng chung là precision cao hơn cải thiện độ chính xác, nhưng memory và CPU có thể tăng; không yêu cầu kết quả phải tăng/giảm đơn điệu ở từng fixture vì thuật toán ước lượng không đảm bảo điều đó.

### Ground truth cho cardinality

Có thể lấy distinct count chính xác từ database nguồn hoặc dùng composite aggregation để duyệt hết các giá trị phân biệt:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "all_users": {
      "composite": {
        "size": 1000,
        "sources": [
          { "user": { "terms": { "field": "user_id" } } }
        ]
      }
    }
  }
}
```

Đếm số bucket qua tất cả trang `after_key` để có số unique chính xác trên tập document được truy vấn. Phải xử lý missing/null nhất quán: cardinality mặc định bỏ qua document thiếu field; nếu baseline tính cả null hoặc giá trị sentinel, kết quả sẽ không thể so sánh trực tiếp.

### Đặt tolerance

Ví dụ nếu ground truth là 250.000 user và error budget 1%:

\[
E_{rel} \leq 0.01
\]

Nếu cardinality chỉ là 8 user, relative error có thể biến động mạnh; nên đặt thêm absolute error, chẳng hạn tối đa 1 user. Test nên có cả cardinality nhỏ hơn precision threshold và cardinality lớn hơn threshold để xác nhận hai miền hành vi.

## 7. Kiểm thử `percentiles`

Percentile aggregation ước lượng các phân vị của field số. Nó thường được dùng cho latency p50/p95/p99, thời gian xử lý, kích thước request hoặc giá trị giao dịch.

Ví dụ dùng t-digest:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99, 99.9],
        "tdigest": {
          "compression": 200
        }
      }
    }
  }
}
```

T-digest nén phân phối thành cấu trúc nhỏ để tính percentile gần đúng. `compression` ảnh hưởng trade-off giữa độ chính xác và bộ nhớ/CPU; tăng compression thường cải thiện độ chính xác nhưng tăng chi phí. Percentile ở phần đuôi như p99.9 thường nhạy với số lượng mẫu và phân phối hơn p50.

Elasticsearch cũng hỗ trợ HDR histogram trong các phiên bản có API tương ứng:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95, 99, 99.9],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

HDR phù hợp khi cần kiểm soát độ chính xác theo số chữ số có nghĩa và biết trước miền giá trị hợp lý. Việc chọn t-digest hay HDR phải dựa trên phân phối, range, yêu cầu percentile và phiên bản Elasticsearch.

### Xây dựng percentile reference

Từ fixture nhỏ có thể lấy toàn bộ `latency_ms`, sắp xếp trong test runner rồi tính percentile theo một định nghĩa đã chọn. Ví dụ nearest-rank:

\[
rank = \lceil p \times N \rceil
\]

với `p` nằm trong `[0,1]` và `N` là số giá trị. Tuy nhiên, các thư viện thống kê có thể dùng cách nội suy khác nhau. Phải chọn một định nghĩa percentile tham chiếu và dùng nhất quán; nếu định nghĩa khác Elasticsearch, chênh lệch do phương pháp tính có thể bị hiểu nhầm là lỗi thuật toán.

Với dữ liệu lớn, có thể tính reference bằng một hệ thống thống kê độc lập hoặc dùng fixture được thiết kế sao cho quantile đã biết. Không dùng chính percentile aggregation đang test làm expected value.

### Đặt tolerance cho percentile

Với latency p99 có reference 1.000 ms, có thể đặt sai số tuyệt đối tối đa 20 ms hoặc sai số tương đối 2%, tùy SLO. Với p50 20 ms, tolerance tương đối có thể quá nhạy; dùng sai số tuyệt đối 1 ms có thể hợp lý hơn.

Kiểm thử nhiều phân phối:

- Uniform: kiểm tra hành vi cơ bản.
- Normal-like: tập trung quanh một vùng giá trị.
- Skewed/log-normal: nhiều giá trị nhỏ và ít giá trị rất lớn.
- Heavy-tail: có outlier và đuôi dài.
- Repeated values: nhiều document có cùng latency.
- Sparse/missing: có document thiếu field hoặc giá trị null.

Không chỉ kiểm tra p50; cần kiểm tra các percentile quan trọng của nghiệp vụ và xác nhận kết quả không giảm bất thường khi dữ liệu có outlier.

## 8. Kiểm thử `sampler` và `diversified_sampler`

`sampler` giới hạn số document được đưa vào các sub-aggregation, thường dựa trên score và lấy mẫu theo từng shard. Nó giúp phân tích nhanh một tập đại diện khi dữ liệu rất lớn, nhưng kết quả không phải thống kê chính xác trên toàn bộ index.

Ví dụ:

```http
POST aggregation-test/_search
{
  "size": 0,
  "query": {
    "match": {
      "category": "electronics"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "top_users": {
          "terms": {
            "field": "user_id",
            "size": 10
          }
        }
      }
    }
  }
}
```

Vì sampler chọn document theo score, sample có thể thiên về document khớp mạnh hơn. Nếu query là `match_all`, score có thể không tạo sự phân biệt hữu ích. Phải xác định sampler đang đại diện cho tập nào và có phù hợp câu hỏi phân tích hay không.

`diversified_sampler` giới hạn số document được lấy cho mỗi giá trị của một field, giúp tránh một user/host/session xuất hiện quá nhiều trong mẫu:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "user_id",
        "shard_size": 200,
        "max_docs_per_value": 1
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category",
            "size": 10
          }
        }
      }
    }
  }
}
```

Field dùng để diversify cần có kiểu và doc values phù hợp; thường chọn keyword hoặc numeric field. Do giới hạn theo từng shard và cấu trúc dữ liệu, số lượng sample toàn cục không nhất thiết bằng `shard_size`.

### Cách test sampler

- So sánh xu hướng tổng thể với aggregation trên toàn bộ tập dữ liệu.
- Đo sai số tỷ lệ hoặc thứ hạng của nhóm chính thay vì đòi hỏi count chính xác.
- Kiểm tra ảnh hưởng của shard distribution và score bias.
- Thử nhiều `shard_size` để xác định điểm cân bằng.
- Với diversified sampler, xác nhận một giá trị field không vượt `max_docs_per_value` theo semantics của từng shard.

Nếu nghiệp vụ yêu cầu count chính xác cho mọi user/category, không dùng sampler làm nguồn kết quả chính.

## 9. Kiểm thử bằng Java API Client

Java API Client trả aggregation dưới dạng union type `Aggregate`. Khi đọc kết quả, cần truy cập đúng biến thể tương ứng với aggregation đã khai báo.

Ví dụ đọc cardinality:

```java
SearchResponse<Void> response = client.search(s -> s
        .index("aggregation-test")
        .size(0)
        .aggregations("unique_users", a -> a
            .cardinality(c -> c
                .field("user_id")
                .precisionThreshold(3000)
            )
        ),
    Void.class
);

double estimate = response.aggregations()
    .get("unique_users")
    .cardinality()
    .value();
```

Ví dụ helper kiểm tra relative error:

```java
static double relativeError(double estimate, double reference) {
    double denominator = Math.max(Math.abs(reference), 1.0);
    return Math.abs(estimate - reference) / denominator;
}

assertThat(relativeError(estimate, exactUserCount))
    .isLessThanOrEqualTo(0.01);
```

`exactUserCount` phải đến từ fixture hoặc baseline độc lập. Với expected bằng 0 hoặc số đếm rất nhỏ, nên dùng thêm assertion sai số tuyệt đối thay vì chỉ relative error.

Ví dụ kiểm tra search response không bị thiếu shard:

```java
assertThat(response.timedOut()).isFalse();
assertThat(response.shards().failed()).isZero();
```

Không để test pass khi response bị timeout hoặc có shard failure, trừ khi mục tiêu test chính là kiểm tra hành vi partial result.

## 10. Tổ chức test suite

Nên tách test theo mục tiêu để lỗi dễ định vị:

| Loại test | Dữ liệu/cấu hình | Điều cần xác nhận |
|---|---|---|
| Unit test tính error budget | Không cần Elasticsearch | Công thức absolute/relative error và boundary đúng |
| Integration test terms | Nhiều shard, phân phối category lệch | Bucket, count error bound và shard_size |
| Integration test cardinality | Unique count nhỏ/lớn và nhiều precision threshold | Relative/absolute error trong budget |
| Integration test percentiles | Uniform, skewed, heavy-tail và outlier | Sai số p50/p95/p99 theo tolerance |
| Integration test sampler | Score và shard distribution khác nhau | Kết quả mẫu có bias được hiểu và chấp nhận |
| Regression test | Fixture cố định và query đã version hóa | Thay đổi mapping/cluster/client không làm sai số vượt budget |
| Performance test | Dataset gần production, tải đồng thời | Latency, memory, CPU và error budget cùng đạt |

Integration test nên chạy trên Elasticsearch thật với phiên bản tương ứng production. Mock response chỉ phù hợp kiểm tra code đọc response; nó không kiểm tra thuật toán phân tán, shard candidate selection hoặc sai số sketch thực tế.

## 11. Quy trình kiểm thử aggregation gần đúng

Một quy trình có thể áp dụng cho mỗi aggregation:

1. **Xác định mục tiêu:** aggregation phục vụ dashboard, alert hay quyết định nghiệp vụ nào?
2. **Phân loại thuật toán:** exact, distributed top buckets, sketch, percentile digest hay sample.
3. **Đặt error budget:** chọn absolute/relative tolerance và ngưỡng theo nghiệp vụ.
4. **Tạo fixture:** dữ liệu xác định, đa shard, skew, long tail và missing values.
5. **Tạo reference:** SQL distinct/group-by, composite pagination hoặc tính thống kê offline.
6. **Chạy aggregation:** ghi lại request, Elasticsearch version, settings và tham số accuracy.
7. **Đọc metadata:** error bound, `sum_other_doc_count`, timed out, shard failures và bucket count.
8. **Tính sai số:** so sánh estimate với reference theo cùng filter và cùng định nghĩa.
9. **Điều chỉnh:** thử `shard_size`, `precision_threshold`, `compression`, HDR precision hoặc sampler `shard_size`.
10. **Đo chi phí:** latency, CPU, heap, response size và tác động lên workload khác.
11. **Chốt cấu hình:** chọn tham số đạt error budget với chi phí hợp lý.
12. **Đưa vào regression:** lưu fixture, query và tolerance để phát hiện thay đổi ở các lần nâng cấp.

## 12. Những yếu tố dễ làm test sai

| Vấn đề | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ test trên một shard | Không phát hiện sai số do hợp nhất top bucket | Dùng index nhiều primary shard |
| Dataset quá đều | Không bộc lộ long tail và shard skew | Tạo phân phối lệch, category hiếm và tenant lớn |
| Dùng kết quả gần đúng làm expected | Test chỉ xác nhận lại chính thuật toán đang test | Tạo baseline độc lập |
| Không refresh sau bulk indexing | Aggregation thấy thiếu document do visibility timing | Dùng refresh hoặc `refresh=wait_for` |
| So sánh percentile khác định nghĩa | Chênh lệch do interpolation bị hiểu là lỗi | Chốt quantile convention |
| Chỉ kiểm tra average | Che giấu sai số ở p99/p99.9 | Kiểm tra các percentile theo SLO |
| Bỏ qua `doc_count_error_upper_bound` | Không nhận ra top bucket có thể thiếu count | Đọc error metadata và so sánh baseline |
| Nhầm `sum_other_doc_count` là count error | Đánh giá sai chất lượng bucket | Hiểu đây là document thuộc bucket không được trả về |
| Bỏ qua shard failure/timeout | Test pass với kết quả không đầy đủ | Assert `timed_out=false` và failed shards bằng 0 |
| Tăng precision không đo chi phí | Accuracy tốt hơn nhưng memory/latency tăng quá mức | Benchmark nhiều mức cấu hình |
| Dùng sampler cho số liệu cần chính xác | Dashboard hoặc alert đưa ra kết luận sai | Dùng exact aggregation hoặc baseline đầy đủ |

## 13. Ổn định test trong CI

Aggregation gần đúng có thể thay đổi nhẹ theo phiên bản Elasticsearch, shard layout, số lượng document và cách phân phối dữ liệu. Để test có ý nghĩa:

- Pin Elasticsearch version trong integration test và ghi version vào report.
- Dùng fixture deterministic, ID cố định và seed cố định.
- Tạo lại index sạch trước mỗi suite hoặc dùng namespace index riêng.
- Cố định mapping, shard count và analyzer.
- Chờ refresh trước khi chạy aggregation.
- Không chạy test song song trên cùng index nếu test thay đổi dữ liệu.
- Dùng tolerance rõ ràng thay vì so sánh floating-point tuyệt đối.
- Tách correctness threshold khỏi performance threshold.
- Khi nâng cấp Elasticsearch, chạy lại baseline và review thay đổi sai số trước khi cập nhật tolerance.

Không nới error budget tự động chỉ để làm CI xanh. Nếu sai số tăng, cần xác định nguyên nhân là dữ liệu, mapping, shard distribution, thuật toán, cấu hình hay thay đổi phiên bản.

## 14. Checklist production và regression

- [ ] Đã xác định aggregation là exact hay approximate.
- [ ] Đã ghi rõ mục tiêu nghiệp vụ và error budget.
- [ ] Fixture có nhiều shard, phân phối lệch, long tail và outlier phù hợp.
- [ ] Ground truth được tạo độc lập với aggregation đang test.
- [ ] Terms test kiểm tra bucket, error bound và `sum_other_doc_count`.
- [ ] Cardinality test bao phủ nhiều precision threshold và quy mô unique count.
- [ ] Percentile test bao phủ p50/p95/p99 và phân phối lệch/heavy-tail.
- [ ] Sampler test đánh giá bias và tính đại diện của mẫu.
- [ ] Test kiểm tra timeout và shard failures.
- [ ] Có đo latency, CPU, heap và response size khi thay tham số.
- [ ] CI pin Elasticsearch version và fixture deterministic.
- [ ] Regression test được chạy lại khi thay mapping, query hoặc nâng cấp cluster.
- [ ] Error budget chỉ thay đổi khi có quyết định nghiệp vụ/kỹ thuật được review.

Kiểm thử aggregation gần đúng cần đo cả chất lượng kết quả lẫn chi phí tạo ra kết quả đó. `terms` cần chú ý sai số bucket phân tán; `cardinality` cần cân bằng precision threshold với bộ nhớ; `percentiles` cần tolerance phù hợp với phân phối và quantile; `sampler` cần đánh giá tính đại diện. Khi có fixture đa shard, ground truth độc lập và error budget được định nghĩa trước, test sẽ phát hiện được cả sai số vượt ngưỡng lẫn cấu hình quá tốn tài nguyên.
