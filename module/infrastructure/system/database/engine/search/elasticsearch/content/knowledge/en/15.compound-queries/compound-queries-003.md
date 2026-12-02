# Dis Max và tie_breaker khi kết hợp nhiều nguồn điểm

## 1. Vì sao cần kết hợp nhiều nguồn điểm?

Trong chương **Truy vấn kết hợp** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta xây dựng Query DSL từ nhiều điều kiện và tín hiệu relevance. Elasticsearch phục vụ tìm kiếm toàn văn, lập chỉ mục document, phân tích dữ liệu, aggregation và vector search; khi một document có nhiều trường văn bản, hệ thống thường cần đánh giá độ phù hợp từ nhiều nơi cùng lúc.

Một sản phẩm có thể chứa:

- `name`: tên sản phẩm.
- `short_description`: mô tả ngắn.
- `description`: mô tả chi tiết.
- `brand`: thương hiệu.
- `tags`: nhãn và từ khóa.
- `name.exact`: biểu diễn keyword của tên để tìm nguyên cụm.

Khi người dùng tìm `"tai nghe chống ồn"`, một sản phẩm có thể khớp cụm từ trong tên, sản phẩm khác khớp trong mô tả, và một sản phẩm nữa khớp ở cả hai nơi. Ta cần quyết định **một trường khớp rất tốt có nên đủ để xếp hạng cao hay nhiều trường cùng khớp nên được cộng thêm điểm**.

Elasticsearch cung cấp query `dis_max` (Disjunction Max) và tham số `tie_breaker` để giải quyết tình huống này.

`dis_max` chọn điểm cao nhất trong các query con khớp, sau đó cộng một phần điểm của các query con còn lại. Vì vậy, nó giữ một nguồn điểm chính làm trọng tâm, nhưng vẫn có thể thưởng cho những bằng chứng bổ sung.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích semantics của `dis_max` và công thức tính score.
2. Hiểu vai trò của `tie_breaker` khi một document khớp nhiều query con.
3. Phân biệt `dis_max` với `bool.should` và các cách kết hợp điểm khác.
4. Dùng `dis_max` cho nhiều field, phrase match, từ đồng nghĩa hoặc nhiều nguồn tín hiệu văn bản.
5. Điều chỉnh `tie_breaker` và boost dựa trên mục tiêu xếp hạng.
6. Hiểu mối quan hệ giữa `dis_max`, `multi_match` kiểu `best_fields` và `most_fields`.
7. Kiểm tra score bằng `explain`, Profile API và bộ truy vấn đánh giá.
8. Tránh cộng điểm lặp lại từ các field chứa nội dung trùng nhau.

## 2. Disjunction Max là gì?

`dis_max` là một compound query nhận một danh sách query con trong mảng `queries`. Một document chỉ cần khớp **ít nhất một query con** để được trả về.

Mỗi query con tự tính điểm theo logic của nó. `dis_max` sau đó lấy query có score cao nhất làm điểm chính. Nếu `tie_breaker` lớn hơn 0, các query con khác cũng đóng góp một phần điểm.

Cấu trúc cơ bản:

```json
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe chống ồn"
          }
        },
        {
          "match": {
            "description": "tai nghe chống ồn"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Trong ví dụ này:

- Query thứ nhất tìm trong `name`.
- Query thứ hai tìm trong `description`.
- Document khớp một trong hai field đều có thể xuất hiện.
- Nếu document khớp cả hai, score của query tốt nhất được giữ nguyên và query còn lại đóng góp 20% score của nó.

`dis_max` không gộp hai field thành một trường văn bản duy nhất. Mỗi query con vẫn chạy theo mapping, analyzer, boost và semantics riêng của field tương ứng.

## 3. Công thức tính score của dis_max

Giả sử một document khớp với các query con có điểm:

- `s_1`
- `s_2`
- `s_3`

Gọi `s_max` là điểm lớn nhất và `t` là `tie_breaker`. Điểm kết hợp được tính theo ý tưởng:

\[
score = s_{max} + t \times \sum_{i \ne max} s_i
\]

Trong đó chỉ các query con **thực sự khớp document** mới có score tham gia.

Ví dụ document có điểm từ ba nguồn:

| Query con | Score |
| --- | ---: |
| `name` | 8.0 |
| `short_description` | 3.0 |
| `description` | 2.0 |

Nếu `tie_breaker = 0`:

\[
score = 8.0
\]

Nếu `tie_breaker = 0.2`:

\[
score = 8.0 + 0.2 \times (3.0 + 2.0) = 9.0
\]

Nếu `tie_breaker = 0.5`:

\[
score = 8.0 + 0.5 \times (3.0 + 2.0) = 10.5
\]

Nếu `tie_breaker = 1`:

\[
score = 8.0 + 3.0 + 2.0 = 13.0
\]

Các con số chỉ minh họa công thức. Score thực tế do query con tính, phụ thuộc analyzer, BM25, độ dài field, thống kê term, boost và dữ liệu trong shard.

### 3.1. Khi nào query con không khớp?

Giả sử document chỉ khớp `name` và `description`, còn `short_description` không khớp. Query không khớp không đóng góp điểm:

\[
score = \max(s_{name}, s_{description}) + t \times s_{other}
\]

Không cộng điểm bằng 0 cho một query con không khớp theo cách làm thay đổi kết quả. Document vẫn có thể được trả về vì ít nhất một nhánh đã khớp.

### 3.2. tie_breaker có khoảng giá trị nào?

`tie_breaker` là một hệ số số thực trong khoảng từ 0 đến 1:

| Giá trị | Hành vi |
| ---: | --- |
| `0` | Chỉ dùng điểm cao nhất; các query khớp còn lại không đóng góp |
| `0.1` | Mỗi query phụ khớp đóng góp 10% điểm của nó |
| `0.2` | Mỗi query phụ khớp đóng góp 20% điểm của nó |
| `0.5` | Mỗi query phụ khớp đóng góp 50% điểm của nó |
| `1` | Cộng toàn bộ điểm của các query con khớp |

Mặc định `tie_breaker` là `0`. Khi không chỉ định, `dis_max` chỉ dùng score tốt nhất.

Không có giá trị nào tốt nhất cho mọi hệ thống. Chọn hệ số dựa trên việc **một bằng chứng phụ có đáng được thưởng thêm bao nhiêu** trong nghiệp vụ.

## 4. tie_breaker giải quyết vấn đề gì?

Giả sử hệ thống tìm sản phẩm trên hai field:

- Tên sản phẩm là tín hiệu chính.
- Mô tả là tín hiệu bổ trợ.

Nếu dùng `dis_max` với `tie_breaker = 0`, sản phẩm khớp rất tốt ở tên sẽ được xếp hạng theo điểm tên. Việc mô tả cũng khớp không làm tăng điểm. Đây là lựa chọn hợp lý khi hai field có nội dung tương tự và ta không muốn một sản phẩm được cộng điểm hai lần cho cùng bằng chứng.

Nếu đặt `tie_breaker = 0.2`, sản phẩm khớp ở cả tên và mô tả có thể được ưu tiên hơn sản phẩm chỉ khớp tên, nhưng phần thưởng bổ sung nhỏ hơn điểm chính.

Nếu đặt `tie_breaker = 1`, điểm của mọi field khớp được cộng lại. Khi đó một sản phẩm có nhiều field khớp có thể vượt sản phẩm có một field khớp rất tốt. Đây có thể là hành vi mong muốn khi nhiều nguồn khớp thực sự là bằng chứng độc lập, nhưng cũng có thể làm lệch xếp hạng nếu field chứa nội dung lặp.

### 4.1. Ví dụ về hai sản phẩm

Giả sử người dùng tìm `"tai nghe bluetooth"`:

| Sản phẩm | Điểm tên | Điểm mô tả | Ý nghĩa |
| --- | ---: | ---: | --- |
| A | 9.0 | Không khớp | Tên sản phẩm khớp rất mạnh |
| B | 7.0 | 4.0 | Tên khớp tốt, mô tả cũng hỗ trợ |
| C | 5.0 | 5.0 | Hai field cùng khớp ở mức vừa |

Với `tie_breaker = 0`, thứ tự theo điểm chính là A, B, C (nếu không có yếu tố khác).

Với `tie_breaker = 0.2`:

- A: `9.0`
- B: `7.0 + 0.2 × 4.0 = 7.8`
- C: `5.0 + 0.2 × 5.0 = 6.0`

Thứ tự vẫn là A, B, C, nhưng B được thưởng vì có thêm bằng chứng.

Với `tie_breaker = 1`:

- A: `9.0`
- B: `11.0`
- C: `10.0`

B có thể vượt A vì tổng điểm nhiều field cao hơn. Đây là lý do phải chọn hệ số theo ý nghĩa của từng field và kiểm thử trên truy vấn thực.

## 5. Chuẩn bị index thực hành

Tạo index `products-dismax-lab` với các trường text riêng biệt. Ta sẽ dùng `name` làm tín hiệu chính và `short_description`, `description` làm tín hiệu bổ trợ.

```http
PUT /products-dismax-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "short_description": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      }
    }
  }
}
```

Nạp dữ liệu mẫu:

```http
PUT /products-dismax-lab/_doc/a?refresh=wait_for
{
  "sku": "HP-1001",
  "name": "Tai nghe Bluetooth chống ồn",
  "short_description": "Tai nghe không dây cao cấp",
  "description": "Thiết kế chụp tai, thời lượng pin dài và chống ồn chủ động",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 2490000
}

PUT /products-dismax-lab/_doc/b?refresh=wait_for
{
  "sku": "HP-1002",
  "name": "Tai nghe Bluetooth",
  "short_description": "Chống ồn chủ động cho văn phòng",
  "description": "Kết nối không dây ổn định, pin dùng cả ngày",
  "brand": "Sound Lab",
  "category": "audio",
  "price": 1890000
}

PUT /products-dismax-lab/_doc/c?refresh=wait_for
{
  "sku": "HP-1003",
  "name": "Tai nghe chụp tai",
  "short_description": "Âm thanh Bluetooth rõ nét",
  "description": "Tai nghe không dây có chống ồn khi di chuyển",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 1590000
}

PUT /products-dismax-lab/_doc/d?refresh=wait_for
{
  "sku": "KB-1004",
  "name": "Bàn phím cơ không dây",
  "short_description": "Bàn phím Bluetooth nhỏ gọn",
  "description": "Kết nối ổn định cho máy tính để bàn",
  "brand": "Key Works",
  "category": "accessories",
  "price": 890000
}
```

Bốn document này chỉ dùng để quan sát semantics. Score cụ thể có thể khác khi số document, shard, analyzer hoặc phiên bản thay đổi.

Kiểm tra:

```http
GET /products-dismax-lab/_count
GET /products-dismax-lab/_mapping
```

Nếu index chỉ có bốn document trên và tất cả request ghi thành công, count dự kiến là 4.

## 6. Truy vấn dis_max cơ bản

Tìm cụm `tai nghe bluetooth` ở tên hoặc mô tả:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth"
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe bluetooth"
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth"
            }
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Document có thể khớp qua bất kỳ field nào. Nếu nhiều field cùng khớp, các score phụ đóng góp 20% vào score tốt nhất.

### 6.1. Đọc kết quả

Trong response, chú ý:

- `hits.hits`: document được trả về.
- `_id`: ID document.
- `_score`: điểm kết hợp do `dis_max` tạo ra.
- `_source`: nội dung nguồn.
- `sort`: nếu request có sort riêng.

Không nên kết luận một sản phẩm phù hợp hơn chỉ vì score lớn hơn trong một lần chạy nhỏ. Cần xem query, mapping, analyzer và các field đóng góp vào score.

### 6.2. tie_breaker bằng 0

Chạy lại với:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0
    }
  }
}
```

Lúc này document chỉ dùng điểm cao nhất trong các field khớp. Nếu một sản phẩm khớp đồng thời tên và mô tả, điểm mô tả không được cộng thêm.

### 6.3. tie_breaker bằng 1

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 1
    }
  }
}
```

Với hệ số 1, điểm của tất cả query con khớp được cộng lại. So sánh top hits với hai lần chạy trước để nhận ra sản phẩm có nhiều field cùng khớp có thể được nâng thứ hạng.

## 7. Phân biệt dis_max và bool.should

Cả `dis_max` và `bool.should` đều có thể diễn đạt ý “khớp một trong nhiều điều kiện”. Tuy nhiên, cách tổng hợp score khác nhau.

### 7.1. bool.should cộng điểm các nhánh khớp

Ví dụ:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Với các clause scoring trong `should`, score của document thường là tổng đóng góp từ các clause khớp. `minimum_should_match: 1` đảm bảo ít nhất một nhánh phải khớp.

### 7.2. dis_max ưu tiên nhánh tốt nhất

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Với `tie_breaker = 0.1`, điểm tốt nhất chiếm vai trò chính; mỗi nhánh phụ khớp chỉ đóng góp 10%.

### 7.3. Bảng so sánh

| Tiêu chí | `dis_max` | `bool.should` |
| --- | --- | --- |
| Điều kiện xuất hiện | Khớp ít nhất một query con | Phụ thuộc `minimum_should_match` và các mệnh đề bool khác |
| Tổng hợp score | Điểm lớn nhất + phần hệ số của các điểm còn lại | Tổng đóng góp score của các clause khớp |
| Mục tiêu | Chọn nguồn khớp tốt nhất, thưởng nhẹ cho nguồn khác | Kết hợp nhiều tín hiệu, cho nhiều tín hiệu cùng đóng góp |
| Điều chỉnh | `tie_breaker` | Boost từng clause và `minimum_should_match` |
| Khi có field trùng nội dung | Có thể hạn chế cộng lặp bằng hệ số thấp | Các clause cùng khớp có thể cộng toàn bộ score |
| Điều kiện bắt buộc khác | Có thể đặt bên trong `bool.must/filter` | Dùng trực tiếp trong cùng bool |

**Lựa chọn theo ý nghĩa:**

- Dùng `dis_max` khi các field là những **nguồn thay thế** cho cùng một ý định tìm kiếm, và field khớp tốt nhất nên quyết định phần lớn thứ hạng.
- Dùng `bool.should` khi các clause là **những tín hiệu bổ sung độc lập** và muốn cộng điểm của từng tín hiệu.
- Dùng `bool.must` nếu tất cả điều kiện phải thỏa.
- Dùng `bool.filter` nếu điều kiện chỉ xác định tập document hợp lệ, không cần cộng điểm.

### 7.4. minimum_should_match không phải tie_breaker

`minimum_should_match` điều khiển **số clause cần khớp để document được nhận** trong bool query. `tie_breaker` điều khiển **mức đóng góp score của các query con khớp thêm** trong dis_max.

Hai tham số giải quyết hai vấn đề khác nhau:

- Một query có thể yêu cầu khớp ít nhất hai trong ba clause bằng `minimum_should_match: 2`.
- Một query có thể cho phép chỉ một clause khớp nhưng thưởng thêm nếu các clause khác cũng khớp bằng `tie_breaker`.

Không thể thay một tham số bằng tham số kia.

## 8. Kết hợp dis_max với điều kiện filter

Trong ứng dụng tìm kiếm sản phẩm, tên/mô tả là tín hiệu relevance, còn category và trạng thái còn hàng là điều kiện bắt buộc.

Ta có thể đặt `dis_max` bên trong `bool.must` và các filter bên cạnh:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "dis_max": {
            "queries": [
              {
                "match": {
                  "name": {
                    "query": "tai nghe bluetooth",
                    "boost": 3
                  }
                }
              },
              {
                "match": {
                  "short_description": {
                    "query": "tai nghe bluetooth",
                    "boost": 1.5
                  }
                }
              },
              {
                "match": {
                  "description": {
                    "query": "tai nghe bluetooth",
                    "boost": 1
                  }
                }
              }
            ],
            "tie_breaker": 0.15
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2500000
            }
          }
        }
      ]
    }
  }
}
```

Ý nghĩa:

- Sản phẩm phải thuộc category audio.
- Giá phải không quá 2.500.000.
- Trong các field văn bản, tên được boost cao nhất.
- Mô tả ngắn và mô tả chi tiết đóng góp ít hơn.
- Khi nhiều field cùng khớp, tie breaker 0.15 thưởng nhẹ cho các tín hiệu phụ.

Filter không đóng góp vào score, còn `dis_max` nằm trong query context nên score được dùng để xếp hạng.

### 8.1. Đừng đặt dis_max trong filter nếu muốn tie_breaker ảnh hưởng xếp hạng

Nếu đặt `dis_max` trong `bool.filter`, Elasticsearch chỉ dùng kết quả có/không của query đó. Score của các query con không được dùng để xếp hạng từ filter context.

Ví dụ dưới đây vẫn lọc document theo một trong các field, nhưng `tie_breaker` không còn tác động tới score kết quả:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "dis_max": {
            "queries": [
              {
                "match": {
                  "name": "tai nghe bluetooth"
                }
              },
              {
                "match": {
                  "description": "tai nghe bluetooth"
                }
              }
            ],
            "tie_breaker": 0.5
          }
        }
      ]
    }
  }
}
```

Nếu mục tiêu là ranking theo mức độ khớp, hãy đặt query scoring trong `must` hoặc ở vị trí query context phù hợp.

## 9. Boost từng nguồn điểm

`boost` và `tie_breaker` là hai cơ chế khác nhau:

- `boost` thay đổi trọng số của một query hoặc field.
- `tie_breaker` xác định phần score của các nhánh khớp bổ sung được cộng vào score tốt nhất.

Ví dụ:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe chống ồn",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe chống ồn",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe chống ồn",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Tên sản phẩm được xem là nguồn bằng chứng mạnh hơn. Tuy nhiên, boost 4 không có nghĩa score cuối cùng luôn gấp bốn lần mọi query khác trong mọi trường hợp. Boost tương tác với scoring của query con và các thành phần score khác.

### 9.1. Boost ở query ngoài

Có thể đặt `boost` cho toàn bộ `dis_max`:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2,
      "boost": 1.5
    }
  }
}
```

Boost ngoài tác động lên điểm kết hợp của query `dis_max`. Nếu vừa boost query con vừa boost query cha, cần ghi lại mục đích từng hệ số để tránh nhân trọng số quá mạnh.

### 9.2. Không dùng boost thay cho filter

Nếu sản phẩm hết hàng không được phép xuất hiện, không nên chỉ giảm boost của sản phẩm đó. Boost chỉ ảnh hưởng thứ hạng; document vẫn có thể xuất hiện.

Hãy dùng filter hoặc điều kiện nghiệp vụ để loại document không hợp lệ:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "dis_max": {
            "queries": [
              { "match": { "name": "tai nghe bluetooth" } },
              { "match": { "description": "tai nghe bluetooth" } }
            ],
            "tie_breaker": 0.2
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

Lab mapping trước đó chưa khai báo field `available`. Ví dụ này minh họa cấu trúc cho một mapping có field boolean `available`; nếu chạy trên index hiện tại, hãy thêm field vào index mới hoặc bỏ filter đó.

## 10. Dis_max trong tìm kiếm nhiều field

Một ứng dụng thường tìm cùng một cụm từ trên nhiều field. Có thể viết rõ từng query con bằng `dis_max`:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.25
    }
  }
}
```

Ưu điểm là nhìn thấy rõ từng field, query type và cách kết hợp score. Nhược điểm là request dài nếu có nhiều field hoặc nhiều biến thể truy vấn.

### 10.1. multi_match kiểu best_fields

`multi_match` có type `best_fields` được thiết kế cho trường hợp tìm cùng nội dung trên nhiều field và ưu tiên field có điểm tốt nhất. Kiểu này kết hợp các match query theo semantics gần với `dis_max`, đồng thời hỗ trợ `tie_breaker`.

```http
POST /products-dismax-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "best_fields",
      "fields": [
        "name^3",
        "short_description^1.5",
        "description"
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Ở đây:

- `name^3` boost field name.
- `short_description^1.5` boost mô tả ngắn.
- `description` có boost mặc định.
- `tie_breaker` cho phép field khớp phụ đóng góp một phần score.

`best_fields` phù hợp khi một field riêng lẻ chứa phần lớn bằng chứng liên quan. Nếu query nhiều từ và muốn mọi từ có thể được tìm thấy ở các field khác nhau, cần cân nhắc semantics của `cross_fields` thay vì mặc định dùng `best_fields`.

### 10.2. multi_match kiểu most_fields

`most_fields` phù hợp khi cùng nội dung được index theo nhiều cách, ví dụ một field text chuẩn, một field không dấu hoặc một field dùng analyzer khác. Các field match có thể cùng đóng góp score.

Ví dụ:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "most_fields",
      "fields": [
        "name",
        "name.folded",
        "name.shingles"
      ]
    }
  }
}
```

Ví dụ giả định mapping có các subfield `name.folded` và `name.shingles`. `most_fields` dùng cách kết hợp thiên về cộng điểm các field khớp, khác mục tiêu ưu tiên một field tốt nhất của `best_fields`.

Không tạo subfield analyzer khác nhau chỉ để tăng score; mỗi field phải phục vụ một mục tiêu tìm kiếm có thể giải thích và kiểm thử.

### 10.3. best_fields, most_fields và cross_fields

| Kiểu | Cách kết hợp khái quát | Trường hợp phù hợp |
| --- | --- | --- |
| `best_fields` | Ưu tiên field có điểm tốt nhất; có `tie_breaker` cho field khác | Một field thường chứa phần lớn thông tin liên quan |
| `most_fields` | Cộng đóng góp từ các field khớp | Nhiều biểu diễn của cùng nội dung bổ sung cho nhau |
| `cross_fields` | Tìm theo từng term xuyên qua các field có analyzer tương thích | Tên người hoặc dữ liệu chia thành nhiều field mà từ có thể nằm ở field khác nhau |

`cross_fields` có semantics term-centric và không đơn giản là một `dis_max` thông thường. Cần xem xét analyzer, field grouping và boost. Đừng chọn chỉ theo tên kiểu query; hãy dựa vào cách dữ liệu được chia field và mục tiêu tìm kiếm.

## 11. Kết hợp phrase match và match thông thường

Một chiến lược phổ biến là ưu tiên cụm từ khớp chính xác trong tên, nhưng vẫn cho phép kết quả khớp các từ riêng lẻ trong mô tả.

Ví dụ:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match_phrase": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.15
    }
  }
}
```

Mục tiêu:

- Cụm từ khớp trong tên có điểm ưu tiên.
- Tên có các từ liên quan nhưng không đúng thứ tự vẫn có cơ hội được tìm thấy.
- Mô tả có thể hỗ trợ thêm.
- Các nhánh phụ chỉ đóng góp 15% khi document khớp nhiều nhánh.

### 11.1. Tránh cộng hai lần cùng một bằng chứng

Nếu `match_phrase` và `match` trên cùng field đều khớp cùng nội dung, chúng không phải hai nguồn dữ liệu độc lập. `tie_breaker` nhỏ giúp hạn chế tác động của nhánh phụ, nhưng không tự giải quyết mọi trường hợp scoring lặp.

Hãy thử:

- Chỉ dùng phrase query.
- Chỉ dùng match query.
- Kết hợp bằng dis_max với hệ số 0.
- Tăng hệ số từng bước và so sánh top-k.

Nếu phrase match đã đủ ưu tiên, có thể dùng bool query với phrase là tín hiệu boost riêng thay vì tạo nhiều nhánh trùng lặp. Chọn cấu trúc rõ nhất cho mục tiêu ranking.

## 12. Dis_max với synonym và nhiều analyzer

Một sản phẩm có thể được tìm bằng tên chính thức hoặc từ đồng nghĩa:

- `"tai nghe"`.
- `"headphone"`.
- `"headset"`.

Có thể dùng query con cho các biểu diễn khác nhau:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 3
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "headphones bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Đây là minh họa nhiều nguồn điểm. Trong hệ thống thực, nên cân nhắc synonym graph/token filter và analyzer phù hợp trước khi nhân số query con. Synonym có thể làm query phức tạp hơn và thay đổi cách phrase match hoạt động.

### 12.1. Nhiều analyzer có thể tạo score không tương đương

Nếu hai field dùng analyzer khác nhau, cùng một câu truy vấn có thể tạo số token, vị trí và thống kê term khác nhau. Score giữa hai query con không phải lúc nào cũng so sánh công bằng theo trực giác.

Ví dụ field tiếng Việt có analyzer tùy chỉnh và field tiếng Anh dùng analyzer khác. Query con có thể khớp với độ mạnh khác nhau do cách token hóa, stopword, stemming và độ dài field.

Trước khi điều chỉnh `tie_breaker`, hãy xác minh:

1. Analyzer thực tế bằng `_analyze`.
2. Các term được index trong field.
3. Boost của từng query con.
4. Độ dài và tần suất nội dung trên từng field.
5. Những query mẫu có relevance judgment.

## 13. tie_breaker và độ trùng lặp nội dung giữa các field

Đây là một trong những lý do quan trọng để chọn hệ số phù hợp.

Giả sử `name` được sao chép nguyên văn vào `short_description` và `description`. Khi người dùng tìm một cụm, cả ba field cùng match gần như cùng một bằng chứng. Nếu cộng toàn bộ score, document có thể được thưởng ba lần chỉ vì cùng nội dung xuất hiện ở ba nơi.

Ngược lại, nếu `description` có thông tin bổ sung thực sự khác tên, việc match cả hai có thể là tín hiệu liên quan mạnh hơn.

| Mối quan hệ giữa field | Hướng thiết kế |
| --- | --- |
| Nội dung gần như trùng lặp | `tie_breaker` thấp hoặc bằng 0 |
| Một field chính, field khác bổ trợ | Hệ số nhỏ đến vừa, đo trên dữ liệu |
| Nhiều nguồn bằng chứng độc lập | Có thể dùng hệ số cao hơn |
| Các field là điều kiện bắt buộc | Dùng `bool.must`, không dùng dis_max |
| Field chỉ để lọc | Đưa vào `bool.filter` |

Không thể chỉ nhìn schema để biết hai field độc lập đến đâu. Hãy kiểm tra dữ liệu thật và cách pipeline ingest tạo các field.

## 14. Score là tín hiệu xếp hạng, không phải xác suất

`_score` là điểm relevance do query tính toán. Nó không mặc định nằm trong khoảng 0 đến 1 và không phải xác suất document đúng.

Với `dis_max`, score chịu ảnh hưởng của:

- Score từ mỗi query con.
- Boost bên trong từng query.
- `tie_breaker`.
- Analyzer và tokenization.
- BM25 và thống kê term.
- Độ dài field, tần suất term và dữ liệu trong shard.
- Các query wrapper khác như `function_score` hoặc `constant_score`.

Vì thế, không nên đưa ra quy tắc kiểu “score lớn hơn 10 nghĩa là chắc chắn liên quan”. Nếu cần ngưỡng nghiệp vụ, phải hiệu chuẩn dựa trên tập đánh giá và phiên bản dữ liệu thực tế.

### 14.1. So sánh score giữa các truy vấn khác nhau

Score từ hai query khác nhau không nhất thiết so sánh trực tiếp được. Ví dụ query A có một field và query B có ba field với tie breaker. Thang điểm có thể khác do số nhánh và cách boost.

Nếu ứng dụng cần hợp nhất kết quả từ nhiều truy vấn độc lập hoặc nhiều nguồn retrieval, cần chiến lược ranking rõ ràng hơn; không chỉ cộng score tùy tiện.

## 15. Kiểm tra score bằng Explain API

Để hiểu vì sao một document có score cụ thể, dùng Explain API:

```http
GET /products-dismax-lab/_explain/a
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Explain response có thể cho thấy:

- Document có match query con nào.
- Score của từng nhánh.
- Nhánh nào có score lớn nhất.
- Phần đóng góp từ các nhánh phụ.
- Các yếu tố scoring bên trong query con.

Cấu trúc response Explain khá dài. Hãy tập trung vào phần mô tả score và cây con, thay vì chỉ lấy con số tổng.

### 15.1. explain trong Search API

Có thể bật explain cho các hit trong một search request:

```http
POST /products-dismax-lab/_search
{
  "explain": true,
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

`explain` tăng kích thước response và chi phí xử lý. Chỉ bật khi debug một tập kết quả nhỏ, không bật mặc định cho mọi truy vấn production.

## 16. Profile API và chi phí thực thi dis_max

`dis_max` không làm biến mất công việc của query con. Nếu có nhiều query con, mỗi nhánh có thể cần phân tích, tra term, tính score và kết hợp kết quả.

Dùng Profile API trong lab:

```http
POST /products-dismax-lab/_search
{
  "profile": true,
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Profile giúp quan sát query tree và thời gian thực thi trên shard. Nó có overhead và không đại diện đầy đủ cho latency end-to-end như network, queue, fetch và serialization.

### 16.1. Số lượng query con ảnh hưởng thế nào?

Nếu có hàng chục field, mỗi field lại có nhiều query con như match, phrase, fuzzy hoặc synonym expansion, query tree có thể lớn và tốn CPU. Đừng mở rộng danh sách field chỉ để “tăng recall” mà không kiểm tra:

- Field nào thật sự có dữ liệu hữu ích?
- Có nhiều field sao chép cùng nội dung không?
- Analyzer có tương thích không?
- Có thể dùng `multi_match` thay cho viết tay nhiều query không?
- Có thể chuyển điều kiện không cần score sang filter không?

### 16.2. Giám sát search latency

Một số API quan sát:

```http
GET /_nodes/stats/indices/search,thread_pool,jvm?pretty
GET /_cat/thread_pool/search?v
GET /_cat/nodes?v&h=name,cpu,heap.percent,ram.percent
```

Kết hợp với latency p50/p95/p99 ở client, `took` của Elasticsearch, số shard, GC, queue và tỷ lệ timeout. Một query có profile time thấp vẫn có thể chậm ở phía client do network hoặc tải hệ thống.

## 17. Các lỗi thường gặp khi thiết kế dis_max

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng `tie_breaker = 1` mặc định | Field trùng nội dung có thể cộng điểm lặp | Bắt đầu từ 0 và tăng theo bằng chứng |
| Nghĩ tie_breaker quyết định document cần match bao nhiêu nhánh | Nhầm scoring với điều kiện lọc | Dùng minimum_should_match trong bool khi cần |
| Đặt dis_max trong filter nhưng mong score thay đổi | Filter context bỏ qua scoring | Đặt dis_max trong query context |
| Dùng dis_max khi mọi điều kiện đều bắt buộc | Document chỉ match một nhánh vẫn có thể xuất hiện | Dùng bool.must |
| Dùng bool.should khi muốn chỉ giữ score cao nhất | Các nhánh khớp có thể cộng toàn bộ điểm | Dùng dis_max |
| Tăng tie_breaker để sửa field boost sai | Ranking khó kiểm soát | Điều chỉnh boost và chất lượng query con |
| Nhân quá nhiều field giống nhau | Score bị cộng từ nội dung trùng | Kiểm tra dữ liệu ingest và giảm nhánh |
| So sánh score tuyệt đối giữa query khác nhau | Kết luận relevance sai | Dùng tập đánh giá và so sánh thứ hạng |
| Không kiểm tra analyzer | Các nhánh match khác nhau ngoài dự kiến | Dùng _analyze và mapping |
| Bật explain/profile trên mọi request | Response lớn và overhead | Chỉ bật khi chẩn đoán |
| Dùng tie_breaker như xác suất | Diễn giải sai điểm | Xem đây là hệ số cộng score |
| Chỉ test một truy vấn | Không phát hiện ranking lệch trên nhóm query khác | Tạo bộ truy vấn đánh giá đại diện |

## 18. Quy trình chọn tie_breaker

Có thể thực hiện theo quy trình:

1. **Xác định nguồn điểm:** liệt kê field/query con và vai trò của từng nguồn.
2. **Phân loại nội dung:** field nào là nguồn chính, field nào bổ sung, field nào trùng dữ liệu.
3. **Thiết lập baseline:** chạy `dis_max` với `tie_breaker = 0`.
4. **Tạo tập truy vấn đánh giá:** bao gồm truy vấn khớp tên, mô tả, nhiều field, phrase và trường hợp không khớp.
5. **Đặt relevance judgment:** xác định document nào phù hợp hơn theo nghiệp vụ.
6. **Thử các hệ số nhỏ:** ví dụ 0.1, 0.2, 0.3; đây là điểm bắt đầu thử nghiệm, không phải giá trị khuyến nghị phổ quát.
7. **So sánh top-k:** xem thứ tự, precision@k, recall@k hoặc nDCG nếu có nhãn đánh giá.
8. **Kiểm tra explain:** xác minh score đến từ nhánh nào và vì sao.
9. **Đo hiệu năng:** latency, CPU, heap, shard và số query con.
10. **Triển khai có quan sát:** theo dõi tỷ lệ click/chuyển đổi hoặc tín hiệu đánh giá phù hợp và rollback khi ranking xấu đi.

### 18.1. Không tune chỉ dựa trên một query

Một hệ số tốt cho truy vấn tên sản phẩm có thể không tốt cho truy vấn mô tả dài. Query có từ phổ biến, từ hiếm, nhiều từ hoặc synonym sẽ tạo score khác nhau.

Bộ đánh giá nên bao gồm các tình huống thực tế và nhóm truy vấn khác nhau. Nếu hệ thống đa ngôn ngữ, cần có mẫu theo từng ngôn ngữ/analyzer.

### 18.2. Thay đổi score có thể đổi thứ hạng dù hits không đổi

`tie_breaker` thường không thay đổi điều kiện một document có match ít nhất một query con hay không. Nhưng nó có thể thay đổi thứ tự các hit.

Vì vậy, kiểm tra hai khía cạnh riêng:

- **Recall/tập document:** document nào được trả về?
- **Ranking:** document nào đứng trước và vì sao?

Một thay đổi ranking có thể không làm số hit thay đổi nhưng vẫn ảnh hưởng lớn tới trải nghiệm người dùng.

## 19. Tích hợp Java và Spring Data Elasticsearch

Trong Java, có thể xây compound query bằng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Cú pháp builder phụ thuộc phiên bản thư viện; ý tưởng là tạo danh sách query con rồi đặt trong `dis_max` cùng hệ số `tie_breaker`.

Mã giả:

```java
// Pseudocode: builder/API cụ thể phụ thuộc phiên bản client.
Query nameQuery = matchQuery("name", userText, 3.0);
Query shortDescriptionQuery =
    matchQuery("short_description", userText, 1.5);
Query descriptionQuery =
    matchQuery("description", userText, 1.0);

Query relevanceQuery = disMaxQuery(
    List.of(
        nameQuery,
        shortDescriptionQuery,
        descriptionQuery
    ),
    0.2
);

// Kết hợp query scoring với filter nghiệp vụ.
Query finalQuery = boolQuery()
    .must(relevanceQuery)
    .filter(termQuery("category", "audio"));
```

Đây là mã giả để mô tả cấu trúc, không phải API có sẵn dùng nguyên trạng. Khi triển khai:

- Dùng đúng query builder của phiên bản Elasticsearch Java API Client hoặc Spring Data.
- Xác minh field mapping và analyzer trước khi tạo query.
- Đặt boost ở field/query đúng nơi.
- Chỉ truyền `tie_breaker` trong query hỗ trợ nó.
- Không nối JSON/query string thủ công từ input.
- Kiểm tra response score và lỗi shard.
- Đo latency và ranking trên dữ liệu đại diện.

### 19.1. Đưa tie_breaker thành cấu hình có kiểm soát

Không nên để frontend tự gửi một hệ số bất kỳ. Có thể quản lý hệ số ở cấu hình backend theo use case, ví dụ:

- Tìm sản phẩm: hệ số thấp nếu tên và mô tả có thể lặp.
- Tìm tài liệu: hệ số vừa nếu title và body là nguồn bằng chứng bổ trợ.
- Tìm mã: thường dùng exact/prefix thay vì nhiều nguồn score văn bản.

Các giá trị cụ thể phải được đánh giá trên tập truy vấn thật. Nếu thay đổi hệ số, ghi lại phiên bản cấu hình để có thể so sánh và rollback.

## 20. Bài lab tổng hợp

Lab dùng index `products-dismax-lab` đã tạo ở mục 5.

### Bài A — Baseline với tie_breaker bằng 0

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        { "match": { "name": "tai nghe bluetooth" } },
        { "match": { "short_description": "tai nghe bluetooth" } },
        { "match": { "description": "tai nghe bluetooth" } }
      ],
      "tie_breaker": 0
    }
  }
}
```

Ghi lại top hits và score. Xác định field nào là nguồn khớp tốt nhất của từng document.

### Bài B — Thử hệ số 0.2 và 0.5

Chạy lại cùng query với `tie_breaker = 0.2` và `tie_breaker = 0.5`. Ghi lại:

- Tập document có thay đổi không?
- Thứ hạng top 3 thay đổi thế nào?
- Document khớp nhiều field có được nâng hạng không?
- Có document nào được nâng hạng chỉ vì nội dung trùng lặp?

Không tự điền score dự đoán; ghi response thật từ cluster.

### Bài C — So sánh bool.should

Viết cùng ba query con trong `bool.should` và đặt `minimum_should_match: 1`. So sánh ranking với `dis_max` ở các hệ số 0, 0.2 và 1.

Giải thích vì sao `bool.should` không có tham số `tie_breaker` và vì sao score có thể khác.

### Bài D — Thay đổi boost field

Đặt boost tên là 3, mô tả ngắn là 1.5 và mô tả chi tiết là 1. Thử hệ số 0.1 và 0.3. Ghi lại tác động của boost riêng so với tie breaker.

### Bài E — Kết hợp filter

Đặt `dis_max` trong `bool.must`, thêm filter category audio và range price. Xác minh document ngoài category hoặc vượt giá bị loại dù score văn bản cao.

### Bài F — Explain một document

Dùng `_explain` cho document khớp nhiều field. Tìm score của từng nhánh và xác minh công thức kết hợp. Sau đó thử document chỉ khớp một nhánh.

### Bài G — So sánh multi_match

Chạy `multi_match` kiểu `best_fields` với `tie_breaker` và kiểu `most_fields` trên các field tương ứng. Ghi nhận khác biệt top hits, score và ý nghĩa của từng kiểu.

### Bài H — Ghi kết quả đánh giá

| Cấu hình | Top 1 | Top 2 | Top 3 | Tập hit | Ghi chú relevance |
| --- | --- | --- | --- | --- | --- |
| dis_max, tie = 0 | … | … | … | … | … |
| dis_max, tie = 0.2 | … | … | … | … | … |
| dis_max, tie = 0.5 | … | … | … | … | … |
| dis_max, tie = 1 | … | … | … | … | … |
| bool.should | … | … | … | … | … |
| best_fields | … | … | … | … | … |
| most_fields | … | … | … | … | … |

Ghi rõ phiên bản Elasticsearch, mapping, analyzer, số document và query text để kết quả có thể lặp lại.

## 21. Câu hỏi tự kiểm tra

1. `dis_max` yêu cầu tất cả query con khớp hay chỉ cần một query con?
2. Công thức score của `dis_max` gồm những thành phần nào?
3. `tie_breaker = 0` có ý nghĩa gì?
4. `tie_breaker = 1` khác `tie_breaker = 0` thế nào?
5. Vì sao tie breaker không thay đổi điều kiện một document có match hay không?
6. `dis_max` khác `bool.should` ở cách cộng điểm nào?
7. `minimum_should_match` giải quyết vấn đề gì?
8. Khi nào nên dùng `dis_max` thay vì bool should?
9. Vì sao field trùng nội dung có thể làm score bị cộng lặp?
10. `boost` và `tie_breaker` khác nhau thế nào?
11. Vì sao không nên đặt dis_max trong filter nếu cần score ảnh hưởng thứ hạng?
12. `multi_match` kiểu `best_fields` liên quan tới dis_max ra sao?
13. `most_fields` phù hợp với dữ liệu nào?
14. `cross_fields` khác best_fields ở cách xử lý từ khóa trên nhiều field thế nào?
15. Explain API giúp điều tra score ra sao?
16. Vì sao không nên xem `_score` là xác suất?
17. Cần những loại query nào trong tập đánh giá để tune tie_breaker?
18. Làm thế nào phân biệt thay đổi tập hit với thay đổi thứ hạng?

**Ghi nhớ:** `dis_max` chọn score tốt nhất trong các query con khớp và cộng thêm `tie_breaker` nhân với tổng điểm của những nhánh còn lại. Hệ số bằng 0 chỉ ưu tiên nhánh tốt nhất; hệ số lớn hơn thưởng cho bằng chứng bổ sung. Dùng `dis_max` khi nhiều field là các nguồn thay thế hoặc bổ trợ cho cùng ý định tìm kiếm, dùng `bool.should` khi muốn cộng các tín hiệu độc lập, và dùng filter cho điều kiện bắt buộc không cần scoring. Hãy tune bằng tập truy vấn đánh giá, kiểm tra Explain API và đo hiệu năng thay vì chọn hệ số theo cảm tính.
