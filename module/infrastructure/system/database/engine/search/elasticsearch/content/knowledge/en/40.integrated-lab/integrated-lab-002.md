# Xây tìm kiếm bài viết với highlight, gợi ý và phân trang ổn định

Trong bài thực hành này, bạn sẽ xây một luồng tìm kiếm bài viết có đủ ba trải nghiệm thường gặp: tìm nội dung theo từ khóa, làm nổi bật đoạn văn bản khớp và gợi ý tiêu đề khi người dùng nhập. Kết quả được sắp xếp nhất quán và phân trang bằng Point in Time (PIT) kết hợp search_after, giúp người dùng chuyển trang trên cùng một ảnh chụp dữ liệu ngay cả khi bài viết tiếp tục được cập nhật.

Bài lab dùng một index bài viết với mapping rõ ràng, dữ liệu mẫu, Query DSL, completion suggester, highlight và API phân trang. Bạn sẽ kiểm tra cả kết quả đúng lẫn các trường hợp dễ gây lỗi như sort không duy nhất, PIT hết hạn, gợi ý trùng lặp và nội dung highlight không có fragment.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Bài thực hành tổng hợp**, lab này kết hợp mapping, analyzer, Query DSL, completion suggester, highlight và phân trang ổn định thành một luồng tìm kiếm bài viết hoàn chỉnh.

## 1. Kết quả cần đạt và kiến trúc

Sau khi hoàn thành, API tìm kiếm cần:

- Tìm bài viết theo tiêu đề, tóm tắt và nội dung.
- Ưu tiên kết quả khớp tiêu đề hơn nội dung.
- Lọc theo trạng thái xuất bản và chuyên mục.
- Trả highlight cho các field được tìm thấy.
- Gợi ý tiêu đề khi người dùng nhập prefix.
- Sắp xếp theo ngày xuất bản giảm dần, sau đó theo ID ổn định.
- Phân trang sâu bằng PIT và search_after.
- Giữ cùng một tập kết quả trong suốt phiên phân trang.
- Đóng PIT khi người dùng kết thúc hoặc khi hết phiên.

Kiến trúc đơn giản:

~~~mermaid
flowchart LR
    UI[Search UI] --> API[Application Search API]
    API -->|query + filters| ES[(Elasticsearch)]
    API -->|completion prefix| ES
    ES -->|hits + highlight + sort| API
    ES -->|suggest options| API
    API --> UI
    API -->|PIT lifecycle| ES
~~~

Ứng dụng chịu trách nhiệm xác thực người dùng, kiểm tra filter được phép, chuẩn hóa input, quản lý PIT và chuyển response Elasticsearch thành response ổn định cho giao diện. Elasticsearch thực hiện tìm kiếm, tính điểm, highlight, completion và giữ snapshot dữ liệu trong thời gian PIT còn hiệu lực.

## 2. Thiết kế document và mapping

Mỗi bài viết có các trường:

| Field | Kiểu Elasticsearch | Mục đích |
|---|---|---|
| post_id | keyword | ID nghiệp vụ duy nhất, dùng làm tie-breaker khi sort |
| title | text | Tìm kiếm toàn văn tiêu đề |
| summary | text | Tìm kiếm và highlight phần tóm tắt |
| content | text | Tìm kiếm và highlight nội dung |
| status | keyword | Lọc trạng thái PUBLISHED |
| category | keyword | Lọc chuyên mục |
| tags | keyword | Lọc hoặc phân loại theo tag |
| author | keyword | Lọc hoặc hiển thị tác giả |
| published_at | date | Sort theo thời điểm xuất bản |
| suggest | completion | Gợi ý tiêu đề và cụm từ |

post_id phải duy nhất trong tập index được tìm kiếm. Nếu dùng alias trỏ tới nhiều index, cần bảo đảm ID không bị trùng giữa các index hoặc chọn một trường khóa duy nhất trên toàn bộ alias.

Tạo index:

~~~json
PUT posts-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "post_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "article_text"
      },
      "content": {
        "type": "text",
        "analyzer": "article_text"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "author": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "max_input_length": 100,
        "contexts": [
          {
            "name": "status",
            "type": "category"
          }
        ]
      }
    }
  }
}
~~~

Analyzer mẫu dùng standard tokenizer và lowercase để giữ dấu của ngôn ngữ. Với dữ liệu tiếng Việt, không tự động thêm asciifolding cho mọi field vì bỏ dấu có thể gộp những từ khác nghĩa. Nếu sản phẩm cần tìm không dấu, hãy thiết kế subfield riêng và kiểm tra false positive trên corpus thực tế.

Trường title.raw phục vụ exact match hoặc sort theo tiêu đề nếu cần. Lab dùng published_at và post_id cho thứ tự kết quả nên không sort trực tiếp trên field text.

### Vì sao dùng completion field riêng?

Completion suggester dùng cấu trúc dữ liệu được tối ưu cho prefix suggestion. Nó không thay thế full-text search:

- Search query tìm document dựa trên nội dung đã index.
- Completion suggester trả các lựa chọn gợi ý dựa trên input prefix.
- Gợi ý có thể dùng weight để ưu tiên tiêu đề quan trọng.
- Có thể dùng context để giới hạn gợi ý theo category hoặc tenant khi cần.

Không đưa dữ liệu riêng tư hoặc tiêu đề không được phép hiển thị vào completion field. Nếu hệ thống đa tenant, phải thiết kế context filtering hoặc tách index phù hợp để không gợi ý dữ liệu của tenant khác.

## 3. Nạp dữ liệu mẫu

Dùng Bulk API để tạo bốn bài viết. Mỗi dòng JSON trong bulk request là một action hoặc một document; không bọc toàn bộ payload thành một JSON array.

~~~json
POST posts-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-101"}}
{"post_id":"p-101","title":"Elasticsearch Query DSL căn bản","summary":"Làm quen với query, filter và relevance score.","content":"Query DSL cho phép kết hợp match query, bool query, filter và nhiều loại truy vấn khác để tìm bài viết.","status":"PUBLISHED","category":"engineering","tags":["elasticsearch","query-dsl"],"author":"minh","published_at":"2026-11-29T08:00:00Z","suggest":{"input":["Elasticsearch","Elasticsearch Query DSL","Query DSL căn bản"],"weight":10,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-102"}}
{"post_id":"p-102","title":"Tối ưu tìm kiếm toàn văn","summary":"Cải thiện analyzer, ranking và tốc độ truy vấn.","content":"Elasticsearch search sử dụng analyzer để chuyển văn bản thành token. Có thể kết hợp filter, highlight và pagination để xây dựng trải nghiệm tìm kiếm.","status":"PUBLISHED","category":"engineering","tags":["search","analyzer"],"author":"lan","published_at":"2026-11-28T09:30:00Z","suggest":{"input":["Tìm kiếm toàn văn","Full text search","Tối ưu search"],"weight":8,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-103"}}
{"post_id":"p-103","title":"Hướng dẫn Kibana cho người mới","summary":"Khám phá dashboard, Discover và visualization.","content":"Kibana giúp quan sát dữ liệu trong Elasticsearch thông qua dashboard, Discover, alerting và các công cụ phân tích.","status":"PUBLISHED","category":"operations","tags":["kibana","dashboard"],"author":"an","published_at":"2026-11-27T10:00:00Z","suggest":{"input":["Kibana","Kibana cho người mới","Dashboard Kibana"],"weight":7,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-104"}}
{"post_id":"p-104","title":"Bản nháp về Elasticsearch","summary":"Nội dung chưa xuất bản.","content":"Bài viết này chỉ dùng để kiểm tra filter trạng thái.","status":"DRAFT","category":"engineering","tags":["draft"],"author":"minh","published_at":"2026-11-26T07:00:00Z","suggest":{"input":["Bản nháp Elasticsearch"],"weight":2,"contexts":{"status":["DRAFT"]}}}
~~~

refresh=wait_for giúp test có thể tìm thấy document sau khi bulk hoàn tất và chờ refresh tiếp theo. Đây là lựa chọn thuận tiện cho lab; không bật refresh sau từng document trong luồng indexing có throughput cao.

Kiểm tra mapping và dữ liệu:

~~~http
GET posts-lab/_mapping
~~~

~~~http
GET posts-lab/_count
~~~

Kết quả count mong đợi là 4 document. Khi chạy lab nhiều lần, có thể xóa index test và tạo lại để số lượng không tăng ngoài dự kiến.

## 4. Xây dựng truy vấn tìm kiếm và highlight

Người dùng nhập Elasticsearch search. Hệ thống tìm trên ba field:

- title^3: tiêu đề có trọng số cao nhất.
- summary^2: tóm tắt có trọng số trung bình.
- content: nội dung có trọng số cơ bản.

Dùng bool để tách điều kiện tính relevance và điều kiện lọc:

- must chứa multi_match để tính score.
- filter giới hạn bài đã xuất bản và chuyên mục được chọn.
- highlight trả các đoạn văn bản chứa phần khớp.

Request:

~~~json
POST posts-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch search",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        },
        {
          "term": {
            "category": "engineering"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "highlight": {
    "pre_tags": [
      "<mark>"
    ],
    "post_tags": [
      "</mark>"
    ],
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      },
      "content": {
        "fragment_size": 180,
        "number_of_fragments": 3
      }
    }
  }
}
~~~

Với dữ liệu mẫu, bài p-101 và p-102 có thể match theo nội dung/tiêu đề; kết quả chính xác phụ thuộc analyzer và cách multi_match kết hợp các field. Filter bảo đảm bài DRAFT và bài ngoài category engineering không xuất hiện.

### Đọc highlight trong response

Response hit có các phần:

- _source: document gốc.
- _score: điểm relevance.
- highlight.title: tiêu đề đã chèn tag highlight nếu field có fragment phù hợp.
- highlight.summary: các fragment của tóm tắt.
- highlight.content: các fragment của nội dung.

Không giả định mọi field đều luôn có highlight. Nếu field không chứa token match hoặc highlighter không tạo được fragment, key có thể vắng mặt.

number_of_fragments: 0 trả toàn bộ field thay vì cắt fragment. Cách này phù hợp với tiêu đề ngắn; không nên dùng cho nội dung dài vì response có thể rất lớn.

Các tag <mark> chỉ là marker trong response. Khi render trên web, phải escape nội dung gốc và chỉ cho phép marker do ứng dụng kiểm soát; không đưa HTML tùy ý từ document hoặc user query vào DOM mà không sanitize.

### Vì sao sort cần tie-breaker?

Sort chỉ theo published_at không xác định thứ tự giữa các bài có cùng thời điểm. Nếu hai document có cùng sort value, chúng có thể đổi vị trí giữa các request hoặc shard.

Lab thêm post_id là keyword duy nhất để tạo thứ tự xác định:

1. published_at desc
2. post_id asc

Khi dùng PIT, Elasticsearch còn tự thêm _shard_doc làm tie-breaker nội bộ cho phân trang. Dù vậy, sort theo ID nghiệp vụ duy nhất giúp thứ tự dễ hiểu và ổn định hơn giữa các lần chạy ngoài PIT.

## 5. Thêm completion suggester cho tiêu đề

Completion suggester phù hợp với hộp gợi ý khi người dùng đang gõ. Nó trả về các option có prefix khớp với input.

~~~json
POST posts-lab/_search
{
  "size": 0,
  "suggest": {
    "title-suggest": {
      "prefix": "elastic",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

Response gợi ý nằm trong suggest.title-suggest. Mỗi option có thể chứa:

- text: chuỗi gợi ý.
- _index, _id: document nguồn.
- _score: điểm của gợi ý.
- _source nếu request/configuration cho phép trả source.

skip_duplicates: true giúp loại các option trùng văn bản trong danh sách gợi ý. Nếu cần fuzzy suggestion để chịu lỗi gõ, có thể bật fuzzy:

~~~json
POST posts-lab/_search
{
  "size": 0,
  "suggest": {
    "title-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "fuzzy": {
          "fuzziness": "AUTO"
        },
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

Fuzzy suggestion tốn tài nguyên hơn prefix thông thường. Chỉ bật khi trải nghiệm cần sửa lỗi chính tả; giới hạn độ dài prefix, số option và tần suất gọi từ giao diện.

### Kết hợp suggest và search trong một request

Elasticsearch Search API có thể trả cả hits và suggest trong cùng response. Điều này giúp UI nhận danh sách kết quả cùng danh sách gợi ý qua một round trip:

~~~json
POST posts-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "elastic",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  },
  "suggest": {
    "title-suggest": {
      "prefix": "elastic",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

Trong ứng dụng, có thể debounce input khoảng vài trăm mili giây và hủy request cũ khi người dùng tiếp tục gõ. Không gửi request suggest cho từng phím ngay lập tức nếu lượng người dùng lớn.

## 6. Vì sao phân trang from/size không ổn định ở độ sâu lớn?

from và size phù hợp với trang đầu và một số trang nông. Elasticsearch phải giữ và sắp xếp các kết quả trước offset, nên chi phí tăng khi from lớn. Mỗi shard cần trả về nhiều hit hơn số kết quả cuối cùng mà client nhận.

Ngoài chi phí, dữ liệu có thể thay đổi giữa các request:

- Trang đầu được lấy lúc 10:00.
- Một bài mới được xuất bản lúc 10:01 và có ngày xuất bản mới nhất.
- Người dùng lấy trang tiếp theo lúc 10:02.
- Vị trí các bài đã dịch chuyển; có thể xuất hiện lặp hoặc bỏ sót nếu phân trang dựa trên offset.

search_after dùng sort values của hit cuối trang trước làm điểm bắt đầu cho trang tiếp theo. PIT giữ một ảnh chụp dữ liệu nhất quán trong thời gian phân trang.

## 7. Mở Point in Time (PIT)

Mở PIT trên index hoặc alias:

~~~http
POST posts-lab/_pit?keep_alive=1m
~~~

Response trả về một PIT ID. PIT giữ trạng thái tìm kiếm của các shard tại thời điểm mở. Những thay đổi mới sau đó không làm thay đổi tập document mà PIT đang nhìn thấy.

keep_alive là thời gian PIT cần được giữ thêm cho request tiếp theo. Mỗi lần search có thể gia hạn bằng cách gửi keep_alive mới. Chọn thời gian ngắn đủ cho thao tác của người dùng; không giữ PIT hàng giờ nếu không cần.

Trong ứng dụng thực tế, mở PIT khi người dùng bắt đầu một phiên tìm kiếm cần phân trang ổn định. Lưu PIT ID ở server-side session hoặc cursor được bảo vệ, gắn với user, query và filter để tránh người dùng sửa cursor truy cập phạm vi dữ liệu khác.

## 8. Lấy trang đầu với PIT và search_after

Sau khi mở PIT, gửi Search API mà không chỉ định index trong path; request dùng PIT ID:

~~~json
POST /_search
{
  "size": 2,
  "track_total_hits": true,
  "pit": {
    "id": "PIT_ID_FROM_OPEN_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  }
}
~~~

Với size: 2, response trả tối đa hai hit. Mỗi hit có sort chứa giá trị sort của chính hit đó. Khi PIT được dùng, Elasticsearch thêm _shard_doc làm tie-breaker vào sort values; giá trị này cũng xuất hiện trong mảng sort của hit.

Ứng dụng cần lưu:

- PIT ID mới nhất trong response nếu server trả PIT ID mới.
- Mảng sort đầy đủ của hit cuối cùng.
- Query và filter đã dùng.
- Sort definition và kích thước trang.
- Thời điểm hết hạn cursor.

Không tự tạo lại search_after từ published_at và post_id nếu response còn chứa _shard_doc. Hãy copy toàn bộ mảng sort từ hit cuối cùng của trang trước.

## 9. Lấy trang tiếp theo

Giả sử hit cuối cùng của trang trước trả về mảng sort minh họa gồm ba giá trị: thời điểm xuất bản, post ID và _shard_doc. Request tiếp theo gửi chính xác mảng đó trong search_after:

~~~json
POST /_search
{
  "size": 2,
  "pit": {
    "id": "LATEST_PIT_ID_FROM_PREVIOUS_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "COPY_FIRST_SORT_VALUE_FROM_LAST_HIT",
    "COPY_SECOND_SORT_VALUE_FROM_LAST_HIT",
    "COPY_SHARD_DOC_VALUE_FROM_LAST_HIT"
  ],
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  }
}
~~~

Các chuỗi COPY_... chỉ là placeholder giải thích vị trí. Khi chạy thật, thay toàn bộ mảng bằng giá trị nguyên gốc từ hits.hits[last].sort, giữ đúng kiểu JSON của từng phần tử (số vẫn là số, chuỗi vẫn là chuỗi).

Các request trang tiếp theo phải giữ nguyên:

- Query và filter.
- Sort fields, thứ tự và chiều sort.
- PIT snapshot.
- Các tham số ảnh hưởng thứ tự hoặc tập kết quả.

Có thể thay size nếu ứng dụng cho phép thay kích thước trang, nhưng thường nên giữ cố định để trải nghiệm dễ dự đoán.

Nếu response trả PIT ID mới, sử dụng ID mới nhất ở request tiếp theo. Không tiếp tục dùng PIT ID cũ theo thói quen.

### Điều gì làm phân trang ổn định?

PIT bảo đảm các trang đọc cùng một view dữ liệu. search_after tiếp tục từ sort values của hit cuối cùng. Sort phải xác định; lab dùng post_id duy nhất làm tie-breaker nghiệp vụ và PIT thêm _shard_doc cho thứ tự nội bộ.

Nếu chỉ dùng search_after mà không có PIT, các lần search có thể nhìn thấy dữ liệu mới hoặc thay đổi giữa trang. Ngay cả khi sort có tie-breaker duy nhất, kết quả vẫn có thể dịch chuyển do insert/update/delete.

## 10. Đóng PIT đúng vòng đời

Khi người dùng kết thúc tìm kiếm, không còn trang tiếp theo hoặc ứng dụng hủy phiên, đóng PIT:

~~~json
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
~~~

PIT cũng tự hết hạn sau keep_alive, nhưng ứng dụng nên chủ động đóng khi hoàn tất để giải phóng tài nguyên sớm.

Quản lý vòng đời:

1. Mở PIT khi bắt đầu phiên phân trang.
2. Lưu PIT ID và sort cursor ở server-side.
3. Gia hạn keep_alive trong mỗi request tiếp theo.
4. Cập nhật PIT ID nếu response trả ID mới.
5. Đóng PIT khi hết trang hoặc người dùng rời phiên.
6. Dùng TTL để dọn phiên bị bỏ quên.

PIT giữ tham chiếu tới các segment cũ. Giữ quá nhiều PIT lâu có thể làm tăng disk usage và chi phí tài nguyên. Giới hạn số phiên PIT theo user, thời gian sống và tải hệ thống.

### PIT hết hạn hoặc bị mất

Nếu PIT hết hạn, request có thể trả lỗi vì ID không còn hợp lệ. Không thể mở PIT mới rồi tiếp tục dùng search_after cũ như thể vẫn là cùng snapshot; snapshot mới có thể chứa dữ liệu khác.

Cách xử lý:

- Báo cho client phiên tìm kiếm đã hết hạn.
- Mở PIT mới và bắt đầu lại từ trang đầu, hoặc dùng một chính sách sản phẩm khác đã được định nghĩa.
- Không tự động trộn các trang từ hai PIT khác nhau.
- Ghi metric PIT expiration và số phiên bị bỏ dở.

## 11. Tích hợp với Java API Client

Java API Client cho phép xây request bằng builder và đọc typed document, highlight, sort values.

Ví dụ tìm kiếm với highlight:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<PostDocument> response = client.search(s -> s
        .index("posts-lab")
        .size(10)
        .query(q -> q
            .bool(b -> b
                .must(m -> m
                    .multiMatch(mm -> mm
                        .query("Elasticsearch search")
                        .fields(
                            "title^3",
                            "summary^2",
                            "content"
                        )
                    )
                )
                .filter(f -> f
                    .term(t -> t
                        .field("status")
                        .value(FieldValue.of("PUBLISHED"))
                    )
                )
            )
        )
        .sort(sort -> sort
            .field(f -> f
                .field("published_at")
                .order(SortOrder.Desc)
            )
        )
        .sort(sort -> sort
            .field(f -> f
                .field("post_id")
                .order(SortOrder.Asc)
            )
        )
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("title", f -> f.numberOfFragments(0))
            .fields("summary", f -> f
                .fragmentSize(160)
                .numberOfFragments(2)
            )
        ),
    PostDocument.class
);

for (Hit<PostDocument> hit : response.hits().hits()) {
    PostDocument post = hit.source();
    if (post != null) {
        System.out.println(post.title);
    }

    System.out.println(hit.highlight());
    System.out.println(hit.sort());
}
~~~

hit.highlight() trả map fragment theo field. hit.sort() trả các sort values để dùng cho search_after. Với PIT, giữ toàn bộ giá trị mà server trả, bao gồm _shard_doc nếu xuất hiện.

Completion suggester có thể được thêm vào cùng SearchRequest hoặc gọi qua request suggest riêng. Khi dùng Java API Client, đọc options của completion suggestion để lấy text, score và metadata document.

### Thiết kế cursor ở tầng ứng dụng

Không trả raw cursor không kiểm soát cho client. Có thể tạo một cursor token chứa hoặc tham chiếu tới:

- PIT ID.
- Search-after values.
- Hash của query/filter/sort.
- User hoặc tenant ID.
- Expiration time.
- Phiên bản định dạng cursor.

Ký hoặc mã hóa token, hoặc lưu state ở server và trả một ID ngẫu nhiên. Khi nhận cursor, xác thực user và bảo đảm query/filter không bị thay đổi ngoài phạm vi cho phép. Không để người dùng sửa PIT ID hoặc sort values để truy cập dữ liệu khác.

## 12. Thiết kế API cho giao diện tìm kiếm

Có thể xây các endpoint ứng dụng:

| Endpoint | Mục đích |
|---|---|
| POST /api/posts/search | Mở PIT và trả trang đầu |
| POST /api/posts/search/next | Nhận cursor và trả trang tiếp theo |
| GET /api/posts/suggest?q=... | Trả completion suggestions |
| DELETE /api/posts/search/{sessionId} | Đóng PIT và kết thúc phiên |

Response trang đầu nên chứa:

~~~json
{
  "items": [
    {
      "postId": "p-101",
      "title": "Elasticsearch Query DSL căn bản",
      "titleHighlights": [
        "<mark>Elasticsearch</mark> Query DSL căn bản"
      ],
      "summaryHighlights": [
        "Làm quen với query, filter và relevance score."
      ],
      "publishedAt": "2026-11-29T08:00:00Z"
    }
  ],
  "suggestions": [
    {
      "text": "Elasticsearch",
      "score": 10
    }
  ],
  "nextCursor": "SIGNED_OR_SERVER_SIDE_CURSOR",
  "hasMore": true
}
~~~

Đây là response DTO của ứng dụng, không phải response nguyên bản Elasticsearch. Ứng dụng nên chỉ trả những field giao diện cần và không để lộ thông tin nội bộ như PIT ID, raw query hoặc metadata không cần thiết.

Khi không còn hit tiếp theo, đặt hasMore thành false và đóng PIT. Nếu UI cho phép người dùng đổi query hoặc filter, mở một PIT mới cho tìm kiếm mới và đóng phiên cũ.

## 13. Kiểm thử kết quả tích hợp

Kiểm thử từng tính năng riêng và cả luồng end-to-end.

### Test tìm kiếm và filter

- Query Elasticsearch trả các bài có nội dung liên quan.
- Query rỗng được xử lý theo chính sách API (không gửi match query rỗng ngoài ý muốn).
- status=PUBLISHED loại bài draft.
- Filter category chỉ trả bài thuộc chuyên mục được chọn.
- Tiêu đề có boost cao hơn summary/content theo thiết kế.
- Không có query match thì trả danh sách rỗng với response hợp lệ.

### Test highlight

- Field có match trả fragment đúng.
- Title ngắn trả toàn bộ field khi dùng number_of_fragments: 0.
- Summary/content dài trả số fragment không vượt giới hạn.
- Field không match có thể không có key highlight.
- Marker được escape/sanitize đúng ở frontend.
- Không render HTML tùy ý từ document.

### Test completion suggestion

- Prefix elastic trả gợi ý Elasticsearch.
- Prefix kib trả gợi ý Kibana.
- skip_duplicates loại các option trùng.
- Fuzzy suggestion chỉ bật khi endpoint cho phép.
- Giới hạn số option và độ dài prefix.
- Không gợi ý document draft hoặc dữ liệu của tenant khác nếu nghiệp vụ yêu cầu giới hạn.

Lưu ý: Completion suggester không tự động áp dụng filter status=PUBLISHED trong query phần hits. Lab khai báo category context tên status cho completion field và gắn context tương ứng vào từng document; request suggest phải truyền status=PUBLISHED để loại gợi ý từ bài draft. Nếu cần giới hạn theo tenant hoặc category, thêm context phù hợp và luôn gắn context từ dữ liệu đã được server xác thực. Không giả định filter trong query hits tự động lọc completion options.

### Test phân trang ổn định

1. Mở PIT.
2. Lấy trang đầu với size nhỏ.
3. Lưu sort của hit cuối và PIT ID mới nhất.
4. Thêm hoặc cập nhật một document mới ngoài snapshot.
5. Lấy trang tiếp theo bằng cùng PIT và search_after.
6. Xác minh không có ID lặp và không bỏ sót hit thuộc snapshot.
7. Đóng PIT.
8. Mở PIT mới và xác nhận snapshot mới có thể nhìn thấy dữ liệu mới.

Test thêm các document có cùng published_at để chứng minh post_id tie-breaker tạo thứ tự xác định.

## 14. Những lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Highlight không có | Field không match hoặc highlighter không tạo fragment | Kiểm tra query, field và analyzer |
| Highlight sai đoạn | Offset/tokenization hoặc mapping không phù hợp | Kiểm tra analyzer bằng Analyze API |
| Gợi ý không xuất hiện | Field không phải completion hoặc prefix không match | Kiểm tra mapping và completion input |
| Gợi ý trùng | Nhiều document có cùng input | Bật skip_duplicates hoặc xử lý ở ứng dụng |
| Draft xuất hiện trong suggest | Completion không được lọc theo query hits | Dùng context hoặc index gợi ý riêng |
| Kết quả lặp giữa trang | Sort không duy nhất hoặc không giữ cùng PIT | Dùng PIT, sort xác định và search_after |
| Kết quả bị bỏ sót | Thay query/sort hoặc trộn PIT | Giữ nguyên query/sort và snapshot |
| search_after lỗi kiểu | Giá trị không lấy nguyên từ hit.sort | Sao chép đầy đủ sort array và đúng kiểu JSON |
| PIT expired | keep_alive quá ngắn hoặc phiên bị bỏ quên | Mở lại PIT và bắt đầu phiên mới |
| PIT tăng tài nguyên | Giữ PIT quá lâu hoặc quá nhiều phiên | TTL, giới hạn session và đóng chủ động |
| Trang đầu chậm | track_total_hits chính xác hoặc query quá rộng | Đo lại, giới hạn total hits và tối ưu filter/query |
| Sort không đúng | Sort trên field text hoặc mapping sai | Dùng date/keyword có doc values |

## 15. Tối ưu và vận hành

Một số quyết định giúp luồng tìm kiếm hoạt động ổn định khi tải tăng:

- Giới hạn size của search và completion options.
- Debounce request suggest ở frontend.
- Không gọi refresh theo từng document trong production.
- Chỉ dùng track_total_hits: true khi giao diện thực sự cần tổng chính xác; có thể dùng ngưỡng hoặc false để giảm chi phí.
- Dùng filter cho điều kiện trạng thái, tenant và category.
- Chọn field có doc values cho sort.
- Giữ PIT keep_alive ngắn và giới hạn số phiên mỗi người dùng.
- Đóng PIT khi kết thúc hoặc hủy tìm kiếm.
- Theo dõi latency p50/p95/p99, timeout, số PIT mở, PIT expiration và số hit/fragment trả về.
- Đo kích thước response vì highlight fragment và suggest có thể làm response lớn.
- Nếu dùng alias nhiều index, đồng bộ mapping và analyzer giữa các index.
- Nếu dữ liệu có tenant, bắt buộc đưa tenant filter vào server-side query và giới hạn suggest theo cùng phạm vi.

Không log raw PIT ID, dữ liệu cá nhân hoặc toàn bộ nội dung document. Log correlation ID, query duration, filter class, page size, số hit và trạng thái cursor là đủ cho phần lớn chẩn đoán.

## 16. Checklist hoàn thành lab

- [ ] Tạo được index với mapping cho title, summary, content và completion field.
- [ ] Nạp được dữ liệu mẫu bằng Bulk API.
- [ ] Search query dùng multi_match và field boost.
- [ ] Filter chỉ trả bài đã xuất bản và đúng category.
- [ ] Highlight trả fragment cho title, summary hoặc content.
- [ ] Completion suggester trả đúng prefix suggestions.
- [ ] Kiểm tra được trường hợp suggestion trùng và fuzzy.
- [ ] Hiểu rằng completion suggester cần cơ chế riêng để giới hạn status/tenant.
- [ ] Sort có tie-breaker nghiệp vụ duy nhất.
- [ ] Mở PIT và lấy được trang đầu.
- [ ] Dùng nguyên mảng hit.sort làm search_after.
- [ ] Giữ cùng query, filter, sort và PIT trong mọi trang.
- [ ] Dùng PIT ID mới nhất nếu response cập nhật ID.
- [ ] Đóng PIT khi kết thúc.
- [ ] Kiểm thử thay đổi dữ liệu trong khi đang phân trang.
- [ ] Xử lý PIT hết hạn bằng cách bắt đầu phiên snapshot mới.
- [ ] Không để raw PIT ID hoặc cursor không bảo vệ cho người dùng.
- [ ] Có metric và giới hạn tài nguyên cho suggest, highlight và PIT.

Lab này kết hợp tìm kiếm toàn văn, highlight, completion suggester và phân trang ổn định thành một luồng có thể đưa vào ứng dụng. Highlight giúp người dùng hiểu vì sao document được tìm thấy; completion suggester hỗ trợ nhập truy vấn; PIT và search_after giữ các trang nhất quán trên cùng snapshot. Khi quản lý đúng filter, tie-breaker, cursor và vòng đời PIT, trải nghiệm tìm kiếm vẫn dự đoán được trong lúc dữ liệu tiếp tục thay đổi.

