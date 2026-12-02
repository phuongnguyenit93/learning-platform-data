# Xây dữ liệu mẫu đại diện cho văn bản, thời gian và trường thiếu

Kiểm thử Elasticsearch chỉ đáng tin cậy khi tập dữ liệu phản ánh được những trường hợp ứng dụng sẽ gặp trong thực tế. Một vài document giống hệt nhau, có đủ mọi field và chỉ chứa chuỗi đơn giản thường không phát hiện được lỗi analyzer, sai lệch múi giờ, truy vấn ở ranh giới thời gian hoặc cách Elasticsearch xử lý giá trị bị thiếu.

Bài học này thuộc chương **Kiểm thử** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Ta sẽ xây dựng một bộ fixture nhỏ nhưng có chủ đích, gồm văn bản tiếng Việt và tiếng Anh, thời điểm có offset khác nhau, các mốc biên và những trạng thái field khác nhau: có giá trị, không có field, null, chuỗi rỗng và mảng rỗng. Sau đó, ta dùng chính bộ dữ liệu đó để kiểm tra mapping, full-text search, range query và exists.

## 1. Thiết kế fixture theo hành vi cần kiểm tra

Fixture là dữ liệu được chuẩn bị có kiểm soát để test có thể chạy lặp lại và cho kết quả dự đoán được. Trước khi tạo document, hãy liệt kê hành vi mà test cần chứng minh.

| Nhóm dữ liệu | Trường hợp cần có | Lỗi có thể phát hiện |
|---|---|---|
| Văn bản | Chữ hoa/thường, dấu tiếng Việt, dấu câu, từ lặp, cụm từ | Analyzer hoặc truy vấn full-text không đúng |
| Thời gian | UTC, offset khác UTC, đầu khoảng, cuối khoảng, thiếu ngày | Sai múi giờ, sai format hoặc sai điều kiện biên |
| Field tùy chọn | Có giá trị, không khai báo, null, chuỗi rỗng | Nhầm lẫn giữa field thiếu và field có giá trị rỗng |
| Mảng | Có phần tử và mảng rỗng | Hiểu sai hành vi index của mảng |
| Giá trị số | Có giá trị và không khai báo | Mapping sai kiểu hoặc bộ lọc exists sai |

Một fixture tốt có số lượng document vừa đủ để mỗi document đại diện cho một hoặc nhiều tình huống có chủ đích. Không nên tạo hàng trăm bản ghi ngẫu nhiên nếu mục tiêu chỉ là kiểm tra một ranh giới thời gian hoặc một trường hợp null. Dữ liệu quá lớn làm test khó đọc và khiến nguyên nhân thất bại khó xác định.

Hãy dùng ID cố định, nội dung có ý nghĩa và thời điểm tuyệt đối. Tránh sinh ngày bằng thời gian hiện tại, chuỗi ngẫu nhiên hoặc số tăng theo lần chạy nếu test không cần những yếu tố đó.

## 2. Khai báo mapping rõ ràng

Ví dụ dùng một index tên `testing-fixtures`. Mapping khai báo kiểu cho từng field để kết quả test không phụ thuộc vào dynamic mapping của document đầu tiên được gửi lên.

```json
PUT /testing-fixtures
{
  "mappings": {
    "dynamic": "strict",
    "_meta": {
      "purpose": "integration-test-fixtures",
      "fixture_version": 1
    },
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "rating": {
        "type": "integer"
      },
      "tags": {
        "type": "keyword"
      },
      "optional_note": {
        "type": "keyword"
      },
      "note_state": {
        "type": "keyword"
      }
    }
  }
}
```

Các field được chọn theo mục tiêu kiểm thử:

- `title` là `text` để kiểm tra full-text search. Multi-field `title.raw` là `keyword`, cho phép kiểm tra so khớp chính xác trên toàn bộ tiêu đề.
- `body` là `text`, dùng cho tìm kiếm nội dung và cụm từ.
- `category` và `tags` là `keyword`, phù hợp với `term`, filter và aggregation.
- `published_at` là `date`, nhận chuỗi ngày giờ chuẩn ISO hoặc epoch milliseconds.
- `rating` là số nguyên để kiểm tra mapping số và trường hợp thiếu giá trị.
- `optional_note` là `keyword` để có thể phân biệt chuỗi rỗng với field không được index.
- `note_state` là field phụ dành cho fixture, ghi rõ trạng thái mong muốn của `optional_note`.

`dynamic: strict` khiến Elasticsearch từ chối document có field ngoài mapping. Cách này hữu ích cho fixture có cấu trúc cố định vì lỗi đánh máy tên field được phát hiện ngay khi nạp dữ liệu. Với ứng dụng cần dynamic mapping, hãy kiểm thử chính sách đó ở một bộ test riêng.

Mapping không khai báo `null_value` cho `optional_note`. Vì vậy, giá trị null không được thay bằng một term giả khi index. Phần sau sẽ dùng cấu hình này để quan sát hành vi mặc định của `exists`.

## 3. Tạo tập dữ liệu mẫu

Bộ dữ liệu dưới đây có sáu document. Mỗi document được đặt ID cố định và đại diện cho một hoặc nhiều trường hợp có chủ đích.

```json
POST /testing-fixtures/_bulk?refresh=wait_for
{"index":{"_id":"doc-001"}}
{"title":"Kiểm thử dữ liệu Elasticsearch","body":"Tập dữ liệu mẫu giúp kiểm thử tìm kiếm toàn văn và truy vấn ngày tháng.","category":"testing","published_at":"2025-01-10T09:30:00Z","rating":5,"tags":["fixture","text","date"],"optional_note":"Đã kiểm duyệt","note_state":"value"}
{"index":{"_id":"doc-002"}}
{"title":"Spring Data và Elasticsearch","body":"Spring Data Elasticsearch hỗ trợ repository và mapping document.","category":"integration","published_at":"2025-01-10T16:30:00+07:00","rating":4,"tags":["spring","integration"],"note_state":"absent"}
{"index":{"_id":"doc-003"}}
{"title":"Tìm kiếm văn bản tiếng Việt","body":"Dữ liệu có dấu, chữ hoa, dấu câu và từ lặp lại.","category":"testing","published_at":"2025-01-11T00:00:00Z","rating":3,"tags":[],"optional_note":null,"note_state":"null"}
{"index":{"_id":"doc-004"}}
{"title":"Kiểm thử biên thời gian","body":"Document nằm ngay trước thời điểm bắt đầu năm mới.","category":"boundary","published_at":"2024-12-31T23:59:59Z","rating":1,"tags":["boundary"],"optional_note":"","note_state":"empty"}
{"index":{"_id":"doc-005"}}
{"title":"Document thiếu ngày phát hành","body":"Fixture này cố ý bỏ qua published_at và rating.","category":"incomplete","tags":["missing"],"optional_note":"Chờ duyệt","note_state":"value"}
{"index":{"_id":"doc-006"}}
{"title":"Lặp từ khóa search","body":"Search search search; punctuation: search, SEARCH!","category":"text","published_at":"2025-01-10T00:00:00Z","rating":2,"tags":["text"],"optional_note":"Nội dung mẫu","note_state":"value"}
```

Lệnh Bulk API dùng hai dòng cho mỗi document: dòng đầu mô tả action và ID, dòng sau là nội dung document. Mỗi dòng phải là một JSON object riêng và request phải kết thúc bằng newline. Tham số `refresh=wait_for` yêu cầu đợi refresh để dữ liệu có thể được tìm kiếm ngay sau khi bulk hoàn tất.

Hai document đầu tiên có thời điểm biểu diễn cùng một instant:

- `doc-001`: `2025-01-10T09:30:00Z`.
- `doc-002`: `2025-01-10T16:30:00+07:00`.

Elasticsearch chuẩn hóa hai giá trị này thành cùng một thời điểm khi lập chỉ mục kiểu date. Đây là cặp dữ liệu hữu ích để phát hiện lỗi chuyển đổi múi giờ trong ứng dụng.

Các document khác tạo những ranh giới dễ kiểm tra:

- `doc-004` nằm trước khoảng ngày 10/01/2025.
- `doc-006` nằm đúng đầu ngày 10/01/2025.
- `doc-003` nằm đúng đầu ngày 11/01/2025.
- `doc-005` không có `published_at` và cũng không có `rating`.

Nếu chạy lại fixture trên index đang tồn tại, action `index` sẽ ghi đè document có cùng ID nhưng không tự xóa document cũ đã bị loại khỏi bộ fixture. Trong test, nên xóa và tạo lại index trước khi nạp dữ liệu hoặc dùng một index riêng cho từng test run.

Sau khi nạp, hãy kiểm tra response Bulk API có `errors: false`. Nếu `errors` là `true`, duyệt từng phần tử trong `items` để tìm document thất bại; HTTP response thành công không có nghĩa mọi thao tác trong bulk đều thành công.

## 4. Kiểm thử nội dung văn bản

Field `text` được phân tích thành token bởi analyzer. Vì vậy, truy vấn `match` kiểm tra khả năng tìm theo token sau phân tích, còn `match_phrase` kiểm tra thứ tự các token trong cụm từ.

Tìm nội dung liên quan đến cụm từ tiếng Việt:

```json
POST /testing-fixtures/_search
{
  "query": {
    "match_phrase": {
      "body": "tìm kiếm toàn văn"
    }
  },
  "_source": ["title", "body"]
}
```

Với fixture hiện tại, `doc-001` chứa nguyên cụm từ trong body. Test có thể xác nhận ID này nằm trong tập kết quả. Khi cần kiểm tra analyzer cụ thể, hãy xem token được tạo ra bằng Analyze API:

```json
POST /testing-fixtures/_analyze
{
  "field": "body",
  "text": "Dữ liệu Elasticsearch, SEARCH và tìm kiếm!"
}
```

Kết quả Analyze API cho biết văn bản được tách token như thế nào theo analyzer gắn với field. Điều này giúp phân biệt lỗi do dữ liệu đầu vào, mapping hay truy vấn.

Để kiểm tra từ lặp, chữ hoa và dấu câu, dùng `doc-006`:

```json
POST /testing-fixtures/_search
{
  "query": {
    "match": {
      "body": "SEARCH"
    }
  },
  "_source": ["title", "body"]
}
```

Analyzer mặc định thường chuẩn hóa chữ hoa/thường và tách dấu câu. Tuy nhiên, không nên giả định analyzer mặc định sẽ bỏ dấu tiếng Việt, thực hiện stemming hoặc xử lý từ ghép theo ngôn ngữ. Nếu ứng dụng dùng custom analyzer, synonym hoặc bộ tách từ riêng, fixture phải có các ví dụ kiểm tra đúng quy tắc đó.

Để kiểm tra tìm kiếm chính xác toàn bộ tiêu đề, truy vấn multi-field keyword:

```json
POST /testing-fixtures/_search
{
  "query": {
    "term": {
      "title.raw": "Kiểm thử dữ liệu Elasticsearch"
    }
  }
}
```

Không dùng `term` trên field `text` cho tìm kiếm ngôn ngữ tự nhiên thông thường. `term` so khớp term đã index, còn `match` phân tích văn bản truy vấn theo analyzer của field.

Trong assertion, nên kiểm tra tập ID hoặc thứ tự theo một tiêu chí đã khai báo. Không nên khóa test vào một giá trị `_score` cụ thể: điểm BM25 phụ thuộc thống kê của tập document, cấu hình shard và corpus. Nếu đang kiểm tra relevance, hãy thiết kế tập dữ liệu cố định, xác nhận document cần thiết xuất hiện và chỉ kiểm tra thứ tự khi thứ tự đó là yêu cầu của bài test.

## 5. Kiểm thử khoảng thời gian và múi giờ

Với field `date`, Elasticsearch lưu thời gian theo giá trị số nội bộ và diễn giải chuỗi đầu vào theo format của mapping. Chuỗi ISO 8601 có `Z` biểu thị UTC; chuỗi có offset như `+07:00` biểu thị thời gian địa phương kèm độ lệch so với UTC.

Để lấy các document thuộc ngày 10/01/2025 theo UTC, dùng khoảng nửa mở: lấy từ đầu ngày và loại trừ đầu ngày tiếp theo.

```json
POST /testing-fixtures/_search
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2025-01-10T00:00:00Z",
        "lt": "2025-01-11T00:00:00Z"
      }
    }
  },
  "_source": ["title", "published_at"]
}
```

Kết quả dự kiến gồm `doc-001`, `doc-002` và `doc-006`. Cách viết `gte` kết hợp `lt` biểu diễn khoảng `[start, end)`, tránh việc một document đúng đầu ngày tiếp theo xuất hiện trong cả hai khoảng ngày liền nhau.

Để kiểm tra hai chuỗi có offset khác nhau nhưng cùng instant, truy vấn một phút quanh thời điểm 09:30 UTC:

```json
POST /testing-fixtures/_search
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2025-01-10T09:30:00Z",
        "lt": "2025-01-10T09:31:00Z"
      }
    }
  }
}
```

Kết quả dự kiến gồm `doc-001` và `doc-002`. Nếu ứng dụng tự chuyển đổi giờ trước khi gửi query, test này giúp phát hiện trường hợp cộng hoặc trừ offset hai lần.

Một số nguyên tắc khi xây fixture thời gian:

- Dùng ISO 8601 có `Z` hoặc offset rõ ràng thay cho chuỗi ngày giờ không có múi giờ.
- Cố định instant trong test; không tạo dữ liệu dựa trên `now` nếu không kiểm thử hành vi thời gian thực.
- Kiểm tra cả giá trị đúng tại `gte` và đúng tại `lt` để phát hiện lỗi bao gồm nhầm ranh giới.
- Dùng cùng một quy ước múi giờ cho dữ liệu và query, thường là UTC.
- Nếu cần độ chính xác nano giây, khai báo và kiểm tra field `date_nanos`; field `date` thông thường có độ chính xác milliseconds.

Các query sử dụng date math như `now-7d` có thể thay đổi kết quả theo thời điểm chạy. Với test cần lặp lại, hãy tính khoảng thời gian từ một `Clock` cố định trong ứng dụng rồi truyền các mốc tuyệt đối vào query. Nếu mục tiêu là kiểm thử chính date math của Elasticsearch, hãy giới hạn assertion quanh một mốc thời gian có thể kiểm soát và tránh phụ thuộc vào thời điểm chạy tùy ý.

## 6. Phân biệt field có giá trị, thiếu, null và rỗng

Bốn trạng thái thường bị nhầm lẫn trong dữ liệu JSON:

| Document | optional_note trong _source | note_state | Ý nghĩa |
|---|---|---|---|
| doc-001 | "Đã kiểm duyệt" | value | Có giá trị |
| doc-002 | Không có field | absent | Field bị bỏ qua |
| doc-003 | null | null | Field được khai báo với giá trị null |
| doc-004 | Chuỗi rỗng | empty | Chuỗi rỗng |
| doc-005 | "Chờ duyệt" | value | Có giá trị, nhưng thiếu ngày và rating |
| doc-006 | "Nội dung mẫu" | value | Có giá trị |

Với mapping `keyword` hiện tại và không khai báo `null_value`, `exists` tìm những document có giá trị được index cho field:

```json
POST /testing-fixtures/_search
{
  "query": {
    "exists": {
      "field": "optional_note"
    }
  },
  "_source": ["optional_note", "note_state"]
}
```

Kết quả dự kiến gồm `doc-001`, `doc-004`, `doc-005` và `doc-006`. Chuỗi rỗng `""` vẫn là một giá trị của field `keyword`, vì vậy `doc-004` được tính là tồn tại. `null` và field bị bỏ qua không tạo giá trị được index nên không xuất hiện trong kết quả.

Truy vấn các document không có giá trị được index cho `optional_note`:

```json
POST /testing-fixtures/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "optional_note"
          }
        }
      ]
    }
  },
  "_source": ["optional_note", "note_state"]
}
```

Kết quả dự kiến gồm `doc-002` và `doc-003`. Hai document này có trạng thái khác nhau trong `_source`, nhưng `exists` không phân biệt được field không khai báo với field có giá trị `null`. Muốn phân biệt hai trạng thái đó, hãy đọc `_source` hoặc lưu thêm field trạng thái như `note_state` trong fixture.

Có thể kiểm tra các trạng thái fixture bằng truy vấn `term` trên field phụ:

```json
POST /testing-fixtures/_search
{
  "query": {
    "term": {
      "note_state": "null"
    }
  }
}
```

`note_state` chỉ là metadata giúp test diễn đạt tình huống. Trong dữ liệu nghiệp vụ thật, chỉ thêm field tương tự nếu ứng dụng có nhu cầu lưu trạng thái này.

### Một số trường hợp đặc biệt của exists

Hành vi của `exists` phụ thuộc vào mapping và việc giá trị có được index hay không:

- Field không xuất hiện trong document: không có giá trị để `exists` tìm.
- Giá trị `null`: mặc định không tạo term để tìm.
- Mảng rỗng `[]`: không có phần tử để index nên được xem như không có giá trị.
- Chuỗi rỗng trên field `keyword`: là một giá trị được index và được xem là tồn tại.
- Field có `null_value`: giá trị null được thay bằng giá trị cấu hình khi index, vì vậy `exists` có thể trả về true.
- Giá trị bị bỏ qua do `ignore_above` hoặc `ignore_malformed`: có thể không được index và không được `exists` tìm thấy.

Đối với field `text`, analyzer quyết định token nào được tạo ra; nội dung không sinh token có thể không được tìm bằng `match` như kỳ vọng. Tuy nhiên, việc giá trị có token hay không và việc `exists` xem field có hiện diện là hai câu hỏi khác nhau. Hãy kiểm tra cả Analyze API và `exists` trên đúng mapping của ứng dụng, thay vì suy ra một kết quả từ kết quả kia.

Nếu cần kiểm tra `null_value`, có thể tạo một index riêng với mapping:

```json
{
  "properties": {
    "optional_note": {
      "type": "keyword",
      "null_value": "__NULL__"
    }
  }
}
```

Với mapping này, document có `optional_note: null` được index bằng sentinel `__NULL__`, trong khi `_source` vẫn giữ giá trị null. Hãy dành index riêng cho test này để không thay đổi ngữ nghĩa của fixture cơ sở. Sentinel phải là giá trị được quy ước rõ và không được trùng với dữ liệu nghiệp vụ hợp lệ.

## 7. Kiểm tra field ngày và số bị thiếu

`doc-005` cố ý không có `published_at` và `rating`. Có thể dùng `exists` để xác nhận hai field này không được index:

```json
POST /testing-fixtures/_search
{
  "query": {
    "bool": {
      "must_not": [
        { "exists": { "field": "published_at" } }
      ]
    }
  },
  "_source": ["title", "published_at", "rating"]
}
```

Kết quả dự kiến là `doc-005`. Có thể tạo một test tương tự cho `rating`. Trường hợp này hữu ích khi ứng dụng dùng field tùy chọn và cần phân biệt document chưa có dữ liệu với document có giá trị mặc định như `0`.

Không nên tự động thay field thiếu bằng `0`, chuỗi rỗng hoặc một ngày mặc định trong bước chuẩn bị fixture. Việc thay thế như vậy làm mất tình huống cần kiểm tra và có thể khiến test bỏ qua lỗi serialization của ứng dụng.

## 8. Nạp fixture trong test Spring

Nếu mục tiêu là kiểm tra mapping và cách Spring Data serialize object, có thể dùng `ElasticsearchOperations` để tạo index, lưu fixture và refresh index:

```java
@BeforeEach
void loadFixtures() {
    IndexOperations index = operations.indexOps(FixtureDocument.class);

    if (index.exists()) {
        index.delete();
    }

    index.createWithMapping();
    operations.saveAll(fixtureDocuments);
    index.refresh();
}
```

Cách này phù hợp để kiểm tra đường đi của dữ liệu qua Spring Data. Tuy nhiên, nếu test cần so sánh chính xác field không khai báo với field được khai báo là `null`, hãy kiểm tra `_source` thực tế sau khi ghi. Cách serializer xử lý thuộc tính null có thể phụ thuộc vào cấu hình mapping converter và model của ứng dụng.

Đối với test cần kiểm soát chính xác cấu trúc JSON nguồn, có thể nạp các dòng NDJSON đã định nghĩa bằng Bulk API như phần trước. Khi đó, test đang kiểm tra hành vi của Elasticsearch trên document được gửi trực tiếp. Hai cách có mục tiêu khác nhau và có thể cùng tồn tại trong bộ integration test.

Sau khi nạp dữ liệu, refresh index trước truy vấn tìm kiếm nếu test không dùng `refresh=wait_for`. Elasticsearch là hệ thống near-real-time; thao tác ghi thành công chưa đảm bảo document lập tức xuất hiện trong kết quả search.

## 9. Viết assertion có ý nghĩa

Một fixture chỉ hữu ích khi test có kỳ vọng rõ ràng. Với bộ dữ liệu ở trên, có thể lập ma trận kết quả như sau:

| Điều kiện kiểm thử | ID dự kiến |
|---|---|
| category = testing | doc-001, doc-003 |
| Ngày UTC thuộc [2025-01-10, 2025-01-11) | doc-001, doc-002, doc-006 |
| Instant thuộc [09:30Z, 09:31Z) ngày 10/01/2025 | doc-001, doc-002 |
| optional_note tồn tại | doc-001, doc-004, doc-005, doc-006 |
| optional_note không tồn tại theo exists | doc-002, doc-003 |
| published_at không tồn tại | doc-005 |
| note_state = empty | doc-004 |
| note_state = null | doc-003 |
| note_state = absent | doc-002 |

Khi viết assertion trong Java, nên chuyển kết quả thành tập ID nếu thứ tự không phải yêu cầu của test. Nếu đang kiểm tra sorting, hãy khai báo sort rõ ràng và thêm tiêu chí phụ để xử lý các giá trị bằng nhau. Đừng để test phụ thuộc vào thứ tự mặc định của Elasticsearch.

Với date range, luôn có ít nhất một document nằm đúng đầu khoảng và một document nằm đúng cuối khoảng. Với field thiếu, luôn có document chứa giá trị, document không khai báo field và document khai báo null. Với full-text search, tạo dữ liệu đủ phân biệt để test chứng minh analyzer và query đang hoạt động đúng.

## 10. Giữ fixture ổn định qua các lần chạy

Một bộ fixture đáng tin cậy cần có quy trình khởi tạo và dọn dẹp nhất quán:

1. Tạo index với mapping cố định trước khi nạp document.
2. Dùng ID và giá trị thời gian cố định để kết quả có thể dự đoán.
3. Xóa index cũ hoặc tạo index có tên riêng cho test run.
4. Kiểm tra `errors` trong phản hồi Bulk API.
5. Refresh index trước các truy vấn cần thấy dữ liệu vừa ghi.
6. Không để test phụ thuộc vào thứ tự chạy hoặc dữ liệu của test khác.
7. Khi thay đổi fixture, cập nhật cả ma trận ID và kỳ vọng tương ứng.

Nếu chạy song song, không dùng chung một index cố định cho các test có thao tác xóa và nạp lại dữ liệu. Mỗi test class hoặc test run nên có index riêng, hoặc nhóm test dùng chung fixture phải có cơ chế quản lý vòng đời và tránh ghi đè lẫn nhau.

Không dùng thời gian thực, dữ liệu ngẫu nhiên hoặc thứ tự kết quả mặc định trong assertion nếu mục tiêu không phải kiểm thử các yếu tố đó. Khi cần dữ liệu sinh tự động, hãy cố định seed của bộ sinh và ghi lại quy tắc tạo dữ liệu để có thể tái tạo khi test thất bại.

## 11. Những lỗi thường gặp khi xây dữ liệu mẫu

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Truy vấn term không tìm thấy văn bản | Dùng term trên field text hoặc giá trị keyword khác chữ hoa/thường | Dùng match cho full-text hoặc keyword cho so khớp chính xác |
| Document lệch ngày một khoảng giờ | Chuỗi ngày không có offset hoặc ứng dụng chuyển đổi timezone sai | Dùng ISO 8601 có Z/offset và query theo UTC |
| Test range bỏ sót document tại ranh giới | Dùng lte cho hai khoảng liền kề hoặc chọn sai mốc cuối | Ưu tiên khoảng nửa mở gte/lt |
| exists trả về kết quả khác dự kiến | null_value, ignore_above, ignore_malformed hoặc kiểu field làm thay đổi khả năng index | Kiểm tra mapping và document _source |
| Không phân biệt được null với field thiếu | Cả hai đều không tạo giá trị index theo mapping mặc định | Kiểm tra _source hoặc dùng field trạng thái riêng |
| Bulk response có lỗi dù HTTP thành công | Một hoặc nhiều item bị mapping hoặc validation từ chối | Kiểm tra errors và chi tiết từng item |
| Test chạy lần đầu qua, lần sau sai kết quả | Index còn document cũ hoặc fixture không được dọn | Xóa/tạo lại index và dùng ID cố định |
| Test full-text phụ thuộc điểm _score | Corpus, shard hoặc cấu hình relevance thay đổi | Assertion theo ID và hành vi; chỉ kiểm tra thứ tự khi cần |

Khi test thất bại, hãy kiểm tra theo thứ tự: mapping thực tế, document trong _source, token từ Analyze API, phản hồi Bulk API và query DSL được gửi đi. Các bước này giúp xác định lỗi nằm ở dữ liệu, quá trình index hay cách truy vấn.

## 12. Quy trình thực hành

Có thể tự xây một bộ fixture kiểm thử theo trình tự sau:

1. Viết danh sách tình huống cần kiểm tra cho văn bản, thời gian và field tùy chọn.
2. Khai báo mapping tường minh, đặc biệt là text, keyword, date và kiểu số.
3. Tạo document có ID cố định, gồm dữ liệu bình thường và các trường hợp biên.
4. Nạp fixture bằng Bulk API hoặc ElasticsearchOperations tùy đường đi dữ liệu cần kiểm tra.
5. Xác nhận số document và phản hồi nạp dữ liệu.
6. Viết query cho full-text, term, range và exists.
7. So sánh tập ID trả về với ma trận kỳ vọng.
8. Chạy lại test sau khi xóa/tạo index để xác nhận kết quả không phụ thuộc trạng thái cũ.

Bộ dữ liệu mẫu cần làm rõ những khác biệt mà ứng dụng phải xử lý: token văn bản được phân tích ra sao, hai timestamp có offset khác nhau có cùng instant hay không, khoảng thời gian có bao gồm đúng các mốc biên không, và field null có khác field bị bỏ qua trong _source hay không. Khi mỗi tình huống có document đại diện và assertion cụ thể, integration test sẽ dễ đọc, ổn định và có khả năng phát hiện lỗi thực tế hơn.

