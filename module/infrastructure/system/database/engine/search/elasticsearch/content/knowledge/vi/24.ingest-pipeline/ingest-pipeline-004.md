# Foreach, Script và điều kiện if trong processor

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch có thể biến đổi document trước khi ghi vào index thông qua ingest pipeline. Mỗi pipeline gồm các processor chạy tuần tự; processor có thể chuẩn hóa field, loại bỏ dữ liệu dư, trích xuất thuộc tính hoặc làm giàu document trước khi nó được index.

Document thực tế thường chứa array object như items, products, events hoặc addresses; đôi khi dữ liệu được tổ chức thành object map. Ta cần áp dụng cùng một phép biến đổi cho từng phần tử, chỉ chạy một processor khi điều kiện thỏa mãn, hoặc dùng logic nhiều field mà processor dựng sẵn không biểu diễn được.

Ba cơ chế trong bài giải quyết các nhu cầu này:

- **foreach processor** lặp qua từng phần tử của array hoặc object và chạy một processor trên phần tử hiện tại.
- **script processor** chạy Painless trong ingest context, cho phép đọc và sửa document qua biến ctx.
- **Điều kiện if** quyết định một processor có được chạy trên document hiện tại hay không.

Sau bài học, bạn có thể:

1. Giải thích cách processor chạy tuần tự trong ingest pipeline.
2. Dùng foreach cho mảng giá trị, mảng object và object map.
3. Truy cập phần tử hiện tại qua _ingest._value và khóa object qua _ingest._key.
4. Dùng ignore_missing, ignore_failure và on_failure đúng mục đích.
5. Viết Painless script trong ingest context để thêm, sửa hoặc xóa field.
6. Truyền params, kiểm tra null, kiểu dữ liệu và giá trị biên.
7. Dùng if để chạy processor có điều kiện và hiểu rằng ctx trong điều kiện là read-only.
8. Kết hợp foreach, script và if trong pipeline xử lý đơn hàng.
9. Kiểm thử pipeline bằng _simulate trước khi index dữ liệu thật.
10. Đánh giá hiệu năng, tính lặp an toàn, bảo mật và tích hợp Java/Spring Boot.

> **Nguyên tắc:** Dùng processor dựng sẵn cho thao tác đơn giản; dùng foreach để áp dụng thao tác đó cho từng phần tử; chỉ dùng Painless khi cần logic nhiều field hoặc nhánh nghiệp vụ. Đặt điều kiện rõ ràng, kiểm thử dữ liệu thiếu/sai kiểu và đo chi phí trên workload thật.

## 2. Ingest pipeline xử lý document như thế nào?

Ingest pipeline chạy trước khi Elasticsearch ghi document vào index hoặc data stream. Các processor trong mảng processors chạy theo thứ tự khai báo. Processor phía sau nhìn thấy thay đổi do processor phía trước tạo ra.

~~~mermaid
flowchart TD
    INPUT["Document đầu vào"] --> P1["Processor 1"]
    P1 --> P2["Processor 2"]
    P2 --> IF{"if condition"}
    IF -->|true| P3["Processor có điều kiện"]
    IF -->|false| NEXT["Bỏ qua processor"]
    P3 --> NEXT
    NEXT --> INDEX["Index document đã biến đổi"]
~~~

Ví dụ pipeline:

~~~http
PUT _ingest/pipeline/normalize-catalog
{
  "description": "Normalize catalog documents before indexing",
  "processors": [
    {
      "trim": {
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "brand",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "if": "ctx.status == null",
        "field": "status",
        "value": "active"
      }
    }
  ]
}
~~~

Ở ví dụ này, trim loại khoảng trắng thừa ở title, lowercase chuẩn hóa brand và set chỉ gán status=active nếu document chưa có status.

Pipeline không chạy ngầm khi người dùng tìm kiếm. Nó chạy trong luồng ingest, khi document được index hoặc khi một thao tác như reindex/update by query được cấu hình dùng pipeline.

### 2.1. Ingest node và quyền

Các node có role ingest đảm nhận xử lý pipeline. Cluster cần ít nhất một ingest node để thực thi ingest pipeline. Với tải ingest lớn, có thể cân nhắc dedicated ingest nodes để tách CPU xử lý pipeline khỏi workload data/search.

Pipeline được lưu trong cluster state. Quyền quản lý pipeline cần cluster privilege manage_pipeline; quyền mô phỏng pipeline cần quyền đọc pipeline phù hợp.

### 2.2. Pipeline xử lý từng document

Ingest pipeline làm việc với một document tại một thời điểm. Foreach chỉ biến đổi các phần tử bên trong document hiện tại; nó không tách một document thành nhiều document độc lập.

Nếu cần tách một event thành nhiều document, phải dùng một thiết kế khác như split event thành nhiều thao tác index ở tầng ứng dụng hoặc pipeline phù hợp. Không nhầm việc lặp qua array với việc tạo nhiều document.

## 3. Foreach processor hoạt động ra sao?

Foreach nhận tên field chứa array hoặc object và một processor cần chạy cho mỗi phần tử:

~~~json
{
  "foreach": {
    "field": "field_name",
    "processor": {
      "processor_name": {
        "field": "_ingest._value"
      }
    }
  }
}
~~~

Hai thuộc tính bắt buộc:

- **field**: field chứa array hoặc object cần lặp.
- **processor**: một processor được thực thi cho từng phần tử.

Các thuộc tính thường dùng:

| Thuộc tính | Ý nghĩa |
|---|---|
| ignore_missing | Nếu true, bỏ qua khi field bị thiếu hoặc null |
| if | Điều kiện để chạy toàn bộ foreach |
| ignore_failure | Bỏ qua lỗi theo cấu hình processor |
| on_failure | Các processor xử lý khi foreach thất bại |
| tag | Nhãn nhận diện processor trong log/debug |
| description | Mô tả mục đích của processor |

ignore_missing mặc định là false. Nó xử lý field thiếu hoặc null; không phải cơ chế ép một giá trị sai kiểu thành array.

### 3.1. Phần tử hiện tại: _ingest._value

Trong mỗi vòng lặp, Elasticsearch đặt giá trị phần tử hiện tại vào ingest metadata _ingest._value.

- Với array string, _ingest._value là chuỗi hiện tại.
- Với array object, _ingest._value là toàn bộ object hiện tại, gồm các field con.
- Với object map, _ingest._value là value của entry hiện tại.

Có thể truy cập field con bằng dot notation, ví dụ _ingest._value.sku hoặc _ingest._value.name.

### 3.2. Khóa object: _ingest._key

Khi lặp qua object, Elasticsearch đặt tên key hiện tại vào _ingest._key dưới dạng string. Metadata này không có ý nghĩa tương tự đối với phần tử array.

Có thể đọc hoặc thay đổi _ingest._key. Nếu thay đổi key, ta đang đổi tên entry trong object map; hãy bảo đảm key mới không gây ghi đè hoặc xung đột với entry khác.

### 3.3. Vòng lặp không tạo bản sao document

Processor được bọc trong foreach thao tác trực tiếp lên phần tử hiện tại của field. Sau khi hoàn tất, array/object trong document chứa các giá trị đã được biến đổi.

Nếu processor thất bại, cách xử lý phụ thuộc on_failure và ignore_failure; không giả định toàn bộ vòng lặp tự rollback giống transaction cơ sở dữ liệu.

## 4. Foreach với array giá trị đơn giản

Giả sử document chứa tags:

~~~json
{
  "product_id": "P-100",
  "tags": [
    "  AUDIO ",
    "Wireless",
    "Bluetooth"
  ]
}
~~~

Ta muốn chuẩn hóa từng tag thành chữ thường và bỏ khoảng trắng.

~~~http
PUT _ingest/pipeline/normalize-tags
{
  "description": "Normalize each tag",
  "processors": [
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "lowercase": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
~~~

Kết quả:

~~~json
{
  "product_id": "P-100",
  "tags": [
    "audio",
    "wireless",
    "bluetooth"
  ]
}
~~~

Hai foreach chạy lần lượt. Mỗi foreach chỉ bọc một processor. Nếu muốn thực hiện nhiều thao tác phức tạp trong một vòng lặp, có thể dùng một script processor làm processor được bọc, hoặc thiết kế pipeline rõ ràng với các bước riêng.

### 4.1. Field thiếu và array rỗng

- Nếu tags không tồn tại hoặc là null, ignore_missing: true khiến foreach bỏ qua field.
- Nếu tags là array rỗng, không có phần tử nào để xử lý.
- Nếu tags có giá trị không phải array/object, request có thể lỗi do kiểu dữ liệu không phù hợp.
- Nếu phần tử có kiểu không phù hợp với processor, cần xử lý lỗi theo cấu hình và dữ liệu thực tế.

Không dùng ignore_missing để che lỗi schema. Nếu field phải luôn là array, nên kiểm tra và đánh dấu document không hợp lệ thay vì âm thầm bỏ qua.

## 5. Foreach với array object

Đây là trường hợp phổ biến trong đơn hàng, giỏ hàng, sản phẩm và sự kiện.

Document đầu vào:

~~~json
{
  "order_id": "ORD-2001",
  "items": [
    {
      "sku": " SKU-A01 ",
      "name": "Wireless Headphone",
      "legacy_code": "OLD-01"
    },
    {
      "sku": " SKU-B02 ",
      "name": "USB Microphone",
      "legacy_code": "OLD-02"
    }
  ]
}
~~~

Chuẩn hóa SKU và xóa field cũ trong từng phần tử:

~~~http
PUT _ingest/pipeline/normalize-order-items
{
  "processors": [
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "uppercase": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "remove": {
            "field": "_ingest._value.legacy_code",
            "ignore_missing": true
          }
        }
      }
    }
  ]
}
~~~

Sau xử lý, items chứa SKU đã trim/uppercase và không còn legacy_code.

### 5.1. Vì sao dùng _ingest._value.sku?

Nếu dùng field items.sku ở cấp document, ta đang thao tác với đường dẫn field của document và có thể gặp semantics khác khi field là array object. Trong processor được bọc bởi foreach, _ingest._value.sku chỉ rõ field con của object hiện tại.

### 5.2. Field con thiếu

ignore_missing: true ở processor con giúp bỏ qua phần tử không có SKU hoặc legacy_code. Tuy nhiên, nếu thiếu SKU là vi phạm nghiệp vụ, hãy ghi nhận lỗi hoặc đưa document vào luồng xử lý riêng. Bỏ qua lỗi không đồng nghĩa dữ liệu hợp lệ.

### 5.3. Thứ tự biến đổi

trim chạy trước uppercase, nên kết quả không còn khoảng trắng đầu/cuối và được chuẩn hóa chữ hoa. Nếu đảo thứ tự, kết quả cuối có thể vẫn đúng trong ví dụ này, nhưng với các phép biến đổi khác thứ tự có thể làm thay đổi kết quả. Hãy mô tả rõ thứ tự pipeline như một phần của hợp đồng dữ liệu.

## 6. Foreach với object map

Foreach cũng có thể lặp qua object map, không chỉ array.

Ví dụ:

~~~json
{
  "products": {
    "widget-01": {
      "display_name": "  Smart Widget ",
      "enabled": true
    },
    "widget-02": {
      "display_name": "USB Widget",
      "enabled": true
    }
  }
}
~~~

Chuẩn hóa tên hiển thị của từng entry:

~~~http
PUT _ingest/pipeline/normalize-product-map
{
  "processors": [
    {
      "foreach": {
        "field": "products",
        "processor": {
          "trim": {
            "field": "_ingest._value.display_name",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "products",
        "processor": {
          "uppercase": {
            "field": "_ingest._value.display_name",
            "ignore_missing": true
          }
        }
      }
    }
  ]
}
~~~

_ingest._value đại diện value object của entry hiện tại; _ingest._key là key như widget-01.

### 6.1. Đổi key của object

Có thể dùng processor set để đặt _ingest._key theo một field con:

~~~json
{
  "foreach": {
    "field": "products",
    "processor": {
      "set": {
        "field": "_ingest._key",
        "value": "{{_ingest._value.display_name}}"
      }
    }
  }
}
~~~

Thao tác này đổi key của entry thành display_name. Đây là biến đổi cấu trúc, không chỉ đổi giá trị. Nếu hai entry có cùng display_name, key mới có thể xung đột; cần bảo đảm uniqueness trước khi áp dụng.

Nếu display_name rỗng và processor đặt key thành chuỗi rỗng, hành vi có thể khiến entry bị loại khỏi object theo semantics của foreach. Kiểm thử trường hợp này bằng _simulate trước khi dùng production.

## 7. Lồng foreach và xử lý cấu trúc nhiều cấp

Document có thể chứa array lồng nhau, ví dụ đơn hàng có items, mỗi item lại có discounts:

~~~json
{
  "order_id": "ORD-3001",
  "items": [
    {
      "sku": "SKU-A",
      "discounts": [
        {
          "code": "SUMMER",
          "amount_minor": 10000
        },
        {
          "code": "VIP",
          "amount_minor": 5000
        }
      ]
    }
  ]
}
~~~

Có thể lặp items, sau đó dùng một foreach lồng ở field con của phần tử hiện tại:

~~~json
{
  "foreach": {
    "field": "items",
    "processor": {
      "foreach": {
        "field": "_ingest._value.discounts",
        "ignore_missing": true,
        "processor": {
          "uppercase": {
            "field": "_ingest._value.code",
            "ignore_missing": true
          }
        }
      }
    }
  }
}
~~~

Ở vòng ngoài, _ingest._value đại diện item hiện tại. Vòng trong trỏ đến discounts của item đó; trong processor của vòng trong, _ingest._value đại diện discount hiện tại.

Cấu trúc lồng nhiều tầng làm pipeline khó đọc và khó xử lý lỗi. Nếu logic quá phức tạp, cân nhắc một script processor duy nhất với kiểm tra kiểu/null rõ ràng hoặc chuẩn hóa dữ liệu ở tầng ứng dụng trước khi gửi Elasticsearch.

## 8. Script processor và Painless ingest context

Script processor chạy inline script hoặc stored script trên document đầu vào. Ngôn ngữ mặc định là Painless và script chạy trong ingest processor context.

Các thuộc tính thường dùng:

| Thuộc tính | Vai trò |
|---|---|
| source | Nội dung script inline |
| id | ID của stored script |
| lang | Ngôn ngữ script; mặc định Painless |
| params | Tham số đầu vào cho script |
| if | Điều kiện chạy script |
| tag | Nhãn để debug |
| description | Mô tả mục đích |
| ignore_failure | Bỏ qua lỗi theo cấu hình |
| on_failure | Xử lý lỗi của processor |

Ví dụ tạo field full_name từ thông tin customer:

~~~http
PUT _ingest/pipeline/build-customer-name
{
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": """
          if (ctx.customer != null) {
            def firstName = ctx.customer.first_name;
            def lastName = ctx.customer.last_name;

            if (firstName != null && lastName != null) {
              ctx.customer.full_name =
                firstName.toString().trim() + ' ' +
                lastName.toString().trim();
            }
          }
        """
      }
    }
  ]
}
~~~

Script đọc các field qua ctx và gán kết quả vào ctx.customer.full_name. Field mới trở thành một phần của document được index.

Các ví dụ script.source trong Kibana Console dùng triple-quoted string để dễ đọc. Khi gửi request qua HTTP client hoặc serialize JSON trong ứng dụng, phải chuyển nội dung script thành một JSON string hợp lệ và escape newline đúng cách.

### 8.1. ctx là document map

Trong ingest script context, ctx chứa document JSON dưới dạng cấu trúc Map/List và các kiểu primitive. Có thể truy cập bằng map notation:

~~~painless
ctx['customer']
ctx['status']
ctx['customer']['first_name']
~~~

Hoặc dot notation:

~~~painless
ctx.customer
ctx.status
ctx.customer.first_name
~~~

Script processor không dùng cú pháp ctx['_source']['field'] hoặc ctx._source.field. Trong ingest context, ctx đã là cấu trúc document cần đọc/sửa.

### 8.2. params chỉ đọc

Có thể truyền tham số từ cấu hình processor:

~~~http
PUT _ingest/pipeline/normalize-message
{
  "processors": [
    {
      "script": {
        "params": {
          "max_length": 160,
          "fallback_language": "vi"
        },
        "source": """
          if (ctx.message != null &&
              ctx.message.length() > params.max_length) {
            ctx.message =
              ctx.message.substring(0, params.max_length);
          }

          if (ctx.language == null) {
            ctx.language = params.fallback_language;
          }
        """
      }
    }
  ]
}
~~~

params là Map read-only. Script có thể đọc params.max_length, nhưng không nên sửa params. Giữ script source ổn định và truyền giá trị thay đổi qua params thay vì tạo nhiều source string khác nhau.

### 8.3. Script trong ingest không dùng doc hay emit

Các context Painless khác nhau có biến và side effect khác nhau:

- Ingest processor context dùng ctx để đọc/sửa document.
- Runtime field context dùng doc hoặc _source và emit để tạo giá trị lúc query.
- Script query/score có API riêng.

Trong ingest script, không dùng emit() để trả field. Hãy gán trực tiếp vào ctx. Script processor không yêu cầu return value; context có kiểu return void.

### 8.4. Kiểm tra null và kiểu dữ liệu

Dữ liệu JSON có thể thiếu field, chứa null hoặc chứa kiểu khác với dự kiến. Kiểm tra trước khi gọi method hoặc cast:

~~~painless
if (ctx.price != null && ctx.quantity != null) {
    if (ctx.price instanceof Number &&
        ctx.quantity instanceof Number) {
        ctx.line_total =
          ((Number) ctx.price).doubleValue() *
          ((Number) ctx.quantity).doubleValue();
    }
}
~~~

Không giả định mapping đã chuyển kiểu dữ liệu trong ctx. Ví dụ giá trị "250000" từ JSON vẫn có thể là string ở ingest stage nếu đầu vào gửi chuỗi. Mapping được áp dụng khi index, sau pipeline; script phải xử lý kiểu dữ liệu thực tế của source.

## 9. Kết hợp foreach, script và if trong một pipeline đơn hàng

Ta xây pipeline minh họa cho document đơn hàng. Mục tiêu:

1. Gán currency mặc định nếu thiếu.
2. Chuẩn hóa SKU của từng item.
3. Tính line total và subtotal từ quantity cùng unit price.
4. Đếm số dòng không hợp lệ để hệ thống downstream có thể kiểm tra.

Document mẫu:

~~~json
{
  "order_id": "ORD-4001",
  "status": "paid",
  "items": [
    {
      "sku": " SKU-A01 ",
      "quantity": 2,
      "unit_price_minor": 250000
    },
    {
      "sku": " SKU-B02 ",
      "quantity": 1,
      "unit_price_minor": 790000
    },
    {
      "sku": "SKU-C03",
      "quantity": "unknown",
      "unit_price_minor": 100000
    }
  ]
}
~~~

Pipeline:

~~~http
PUT _ingest/pipeline/normalize-order
{
  "description": "Normalize order items and calculate totals",
  "processors": [
    {
      "set": {
        "if": "ctx.currency == null",
        "field": "currency",
        "value": "VND",
        "tag": "default-currency"
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "if": "ctx.items != null && ctx.status != 'cancelled'",
        "processor": {
          "trim": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        },
        "tag": "trim-item-skus"
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "if": "ctx.items != null && ctx.status != 'cancelled'",
        "processor": {
          "uppercase": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        },
        "tag": "uppercase-item-skus"
      }
    },
    {
      "script": {
        "if": "ctx.items != null && ctx.items.size() > 0 && ctx.status != 'cancelled'",
        "params": {
          "currency_default": "VND"
        },
        "source": """
          long subtotal = 0;
          int invalidLineCount = 0;

          for (def item : ctx.items) {
            if (item == null ||
                !(item.quantity instanceof Number) ||
                !(item.unit_price_minor instanceof Number)) {
              invalidLineCount++;
              continue;
            }

            long quantity = ((Number) item.quantity).longValue();
            long unitPrice =
              ((Number) item.unit_price_minor).longValue();

            if (quantity < 0 || unitPrice < 0) {
              invalidLineCount++;
              continue;
            }

            long lineTotal = quantity * unitPrice;
            item.line_total_minor = lineTotal;
            subtotal += lineTotal;
          }

          ctx.subtotal_minor = subtotal;
          ctx.invalid_line_count = invalidLineCount;

          if (ctx.currency == null) {
            ctx.currency = params.currency_default;
          }
        """,
        "tag": "calculate-order-totals"
      }
    }
  ]
}
~~~

Kết quả chính:

~~~json
{
  "order_id": "ORD-4001",
  "status": "paid",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-A01",
      "quantity": 2,
      "unit_price_minor": 250000,
      "line_total_minor": 500000
    },
    {
      "sku": "SKU-B02",
      "quantity": 1,
      "unit_price_minor": 790000,
      "line_total_minor": 790000
    },
    {
      "sku": "SKU-C03",
      "quantity": "unknown",
      "unit_price_minor": 100000
    }
  ],
  "subtotal_minor": 1290000,
  "invalid_line_count": 1
}
~~~

Dòng có quantity sai kiểu được đếm là không hợp lệ và không được tính vào subtotal. Pipeline vẫn xử lý các dòng hợp lệ. Trong hệ thống thực, cần quyết định rõ có chấp nhận index đơn hàng với dòng không hợp lệ, chuyển document sang failure flow hay từ chối request.

### 9.1. Vai trò của từng cơ chế

- foreach chuẩn hóa từng sku độc lập.
- script thực hiện phép tính cần đọc nhiều field trong từng item và cập nhật tổng đơn hàng.
- if ở processor set, foreach và script quyết định bước có chạy hay không.
- params chứa giá trị cấu hình không cần hard-code trong logic.

### 9.2. Điều kiện ở foreach và điều kiện ở processor con

if của foreach quyết định có bắt đầu vòng lặp trên document hay không. if đặt trong processor được bọc quyết định processor con có chạy cho lần xử lý hiện tại hay không.

Khi cần điều kiện dựa trên từng phần tử, hãy đặt nó ở processor con và kiểm tra đúng ingest context của processor đó. Không dùng điều kiện của foreach để giả định nó được đánh giá riêng cho từng item.

### 9.3. Vì sao dùng đơn vị tiền nhỏ nhất?

Ví dụ dùng unit_price_minor và line_total_minor kiểu integer/long để tránh sai số floating point trong phép tính tiền. Đơn vị phải được quy định thống nhất (ví dụ VND đồng hoặc đơn vị nhỏ nhất của currency tương ứng) và lưu cùng mã currency.

Nếu cần thuế, chiết khấu hoặc tỷ giá, hãy định nghĩa rõ thứ tự làm tròn và precision theo nghiệp vụ trước khi viết script.

## 10. Điều kiện if trong processor

Mỗi processor hỗ trợ thuộc tính if tùy chọn. Đây là một Painless script trả về boolean. Processor chỉ chạy khi điều kiện là true.

Ví dụ chỉ chuẩn hóa field network nếu document có network.name:

~~~http
PUT _ingest/pipeline/normalize-network
{
  "processors": [
    {
      "lowercase": {
        "if": "ctx.network?.name != null",
        "field": "network.name"
      }
    },
    {
      "set": {
        "if": "ctx.network?.name == 'guest'",
        "field": "network.access",
        "value": "restricted"
      }
    }
  ]
}
~~~

Điều kiện đầu tiên tránh gọi lowercase khi network.name không tồn tại. Điều kiện thứ hai chỉ gán access cho network có tên guest.

### 10.1. ctx trong if là read-only

Script điều kiện chạy trong Painless ingest processor context nhưng ctx chỉ được đọc. Không sửa document trong if condition. Nếu cần biến đổi document, dùng processor như set, remove, foreach hoặc script.

Sai về mục đích:

~~~json
{
  "script": {
    "if": "ctx.status = 'active'",
    "source": "ctx.processed = true"
  }
}
~~~

Đúng:

~~~json
{
  "script": {
    "if": "ctx.status == 'active'",
    "source": "ctx.processed = true"
  }
}
~~~

Dùng toán tử so sánh == trong điều kiện. Thay đổi field phải nằm trong processor thực thi sau khi điều kiện trả về true.

### 10.2. Null-safe operator

Document có thể thiếu object cha. Truy cập ctx.network.name khi ctx.network là null có thể gây lỗi.

Dùng safe navigation:

~~~painless
ctx.network?.name == 'guest'
~~~

Hoặc kiểm tra null rõ ràng:

~~~painless
ctx.network != null && ctx.network.name != null
~~~

Không gọi method trên kết quả có thể null mà không kiểm tra. Ví dụ 'guest'.equalsIgnoreCase(ctx.network?.name) an toàn hơn ctx.network?.name.equalsIgnoreCase('guest') vì vế trái luôn là string không null.

### 10.3. Điều kiện phải là một dòng JSON hợp lệ

Trong JSON request thông thường, giá trị if phải là một string hợp lệ, thường viết trên một dòng:

~~~json
{
  "set": {
    "if": "ctx.status == 'paid' && ctx.total_minor != null",
    "field": "payment.review_required",
    "value": false
  }
}
~~~

Kibana Dev Tools Console hỗ trợ cú pháp triple-quoted string để soạn và debug điều kiện dài. Khi gửi qua HTTP client thuần, hãy serialize thành JSON hợp lệ và escape newline đúng cách.

### 10.4. Tránh regex và điều kiện quá phức tạp

Regex trong điều kiện chỉ dùng được khi cluster setting script.painless.regex.enabled cho phép. Regex đắt hoặc biểu thức điều kiện phức tạp có thể làm chậm ingest. Ưu tiên so sánh field, kiểm tra null và phép logic đơn giản.

## 11. Dùng if để phân nhánh pipeline

Có thể đặt if trên nhiều processor để tạo nhánh theo loại document.

Ví dụ chọn pipeline con theo service:

~~~http
PUT _ingest/pipeline/route-events
{
  "processors": [
    {
      "pipeline": {
        "if": "ctx.service?.name == 'apache_httpd'",
        "name": "apache-httpd-pipeline"
      }
    },
    {
      "pipeline": {
        "if": "ctx.service?.name == 'syslog'",
        "name": "syslog-pipeline"
      }
    },
    {
      "fail": {
        "if": "ctx.service?.name != 'apache_httpd' && ctx.service?.name != 'syslog'",
        "message": "Unsupported service.name"
      }
    }
  ]
}
~~~

Các điều kiện cho pipeline con được đánh giá độc lập theo thứ tự. Nếu service không thuộc hai loại được hỗ trợ, processor fail tạo lỗi ingest rõ ràng.

### 11.1. Chọn drop hay fail?

- drop loại document khỏi luồng ingest mà không tạo lỗi index thông thường.
- fail chủ động làm pipeline thất bại với thông báo.
- terminate dừng pipeline hiện tại, không chạy processor phía sau.
- if chỉ quyết định processor có chạy hay không; nó không tự thay đổi document.

Chọn hành vi dựa trên nghiệp vụ. Ví dụ loại heartbeat không cần lưu có thể dùng drop; dữ liệu bắt buộc thiếu định danh nên fail hoặc đưa vào luồng lỗi để xử lý.

### 11.2. if không thay thế validation

Một điều kiện chỉ quyết định processor có chạy. Nó không tự chứng minh document hợp lệ. Nếu field bắt buộc thiếu, cần dùng fail, on_failure hoặc cơ chế validation riêng để ghi nhận rõ lý do.

## 12. Script processor: tổ chức logic và tính ổn định

### 12.1. Dùng built-in processor trước

Các thao tác như lowercase, uppercase, trim, set, remove, rename, append, convert, date, dissect, grok, json và uri_parts thường có processor chuyên dụng.

Processor dựng sẵn dễ đọc, dễ cấu hình và thường tối ưu hơn script tùy chỉnh cho thao tác phổ biến. Chỉ chuyển sang script khi cần:

- Đọc nhiều field và kết hợp logic.
- Duyệt collection với điều kiện riêng.
- Tính toán nhiều bước.
- Chuẩn hóa cấu trúc không thể biểu diễn gọn bằng processor có sẵn.
- Tạo field dẫn xuất dựa trên nhiều thuộc tính.

### 12.2. Giữ script source ổn định

Script processor dùng script cache để tránh biên dịch lại cùng script cho mỗi document. Giữ source ổn định và truyền biến qua params. Không nối dữ liệu document hoặc giá trị request vào chuỗi source.

Ví dụ:

~~~json
{
  "script": {
    "params": {
      "default_status": "pending"
    },
    "source": """
      if (ctx.status == null) {
        ctx.status = params.default_status;
      }
    """
  }
}
~~~

### 12.3. Không lạm dụng script

Một script dài có thể gom nhiều thao tác vào một processor, nhưng làm khó quan sát bước nào gây lỗi. Chia logic theo trách nhiệm:

- Processor dựng sẵn cho chuẩn hóa field đơn giản.
- Foreach cho thao tác lặp.
- Script cho tính toán nhiều field.
- if cho điều kiện chạy.
- on_failure cho lỗi có thể xử lý.

Gắn tag và description cho processor quan trọng để đọc log, simulate và thống kê dễ hơn.

## 13. Xử lý lỗi: ignore_failure, on_failure và lỗi foreach

Ingest pipeline mặc định dừng khi processor lỗi. Có ba cách xử lý thường gặp.

### 13.1. ignore_failure

Nếu ignore_failure: true, Elasticsearch bỏ qua lỗi của processor và tiếp tục với processor tiếp theo. Không có handler cụ thể để ghi nguyên nhân nếu ta không tự bổ sung.

Dùng khi lỗi thực sự có thể bỏ qua và document vẫn hợp lệ. Không bật đại trà vì có thể che lỗi dữ liệu hoặc lỗi cấu hình.

### 13.2. on_failure ở processor

Có thể khai báo các processor chạy ngay sau khi một processor thất bại:

~~~http
PUT _ingest/pipeline/parse-optional-date
{
  "processors": [
    {
      "date": {
        "field": "event_time",
        "formats": [
          "ISO8601"
        ],
        "on_failure": [
          {
            "set": {
              "field": "ingest.status",
              "value": "invalid_event_time"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{_ingest.on_failure_message}}"
            }
          }
        ],
        "tag": "parse-event-time"
      }
    },
    {
      "set": {
        "field": "event.processed",
        "value": true
      }
    }
  ]
}
~~~

Khi processor có on_failure, Elasticsearch chạy handler rồi tiếp tục các processor còn lại của pipeline. Các metadata như _ingest.on_failure_message, _ingest.on_failure_processor_type, _ingest.on_failure_processor_tag và _ingest.on_failure_pipeline có thể dùng trong block xử lý lỗi.

### 13.3. on_failure ở cấp pipeline

Có thể khai báo on_failure ở cấp pipeline làm handler dự phòng cho processor không có handler riêng. Khi pipeline-level handler được kích hoạt, các processor còn lại của pipeline không được chạy.

Ví dụ:

~~~json
{
  "processors": [
    {
      "convert": {
        "field": "quantity",
        "type": "integer",
        "tag": "convert-quantity"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.status",
        "value": "pipeline_error"
      }
    },
    {
      "set": {
        "field": "error.message",
        "value": "{{_ingest.on_failure_message}}"
      }
    }
  ]
}
~~~

### 13.4. Lưu ý riêng với foreach

Nếu processor được bọc trong foreach thất bại và không có on_failure phù hợp, foreach có thể dừng lặp âm thầm và giữ nguyên toàn bộ giá trị array/object theo semantics của processor.

Nếu handler được gắn vào processor bên trong foreach, các phần tử đã xử lý trước thời điểm lỗi có thể vẫn giữ thay đổi. Không coi foreach là transaction có rollback tự động.

Với mảng dữ liệu quan trọng:

- Dùng ignore_missing cho field con thực sự tùy chọn.
- Dùng điều kiện hoặc validation để phát hiện dữ liệu sai kiểu.
- Gắn on_failure ở đúng cấp cần xử lý.
- Ghi lại tag và thông tin lỗi để có thể sửa dữ liệu nguồn.
- Test trường hợp lỗi ở phần tử đầu, giữa và cuối mảng.

### 13.5. Pipeline error và mapping error khác nhau

on_failure của ingest pipeline xử lý lỗi trong quá trình processor biến đổi document. Lỗi xảy ra sau đó trong bước index, ví dụ mapping conflict, là một loại lỗi khác và cần cơ chế xử lý phù hợp như failure store hoặc quy trình ingest error của hệ thống.

Không giả định mọi lỗi mapping đều đi qua on_failure của pipeline.

## 14. Kiểm thử pipeline bằng simulate API

Không nên triển khai pipeline mới lên production rồi mới phát hiện lỗi script. Elasticsearch cung cấp _simulate để chạy pipeline trên document mẫu mà không index dữ liệu.

### 14.1. Mô phỏng pipeline đã tạo

~~~http
POST _ingest/pipeline/normalize-order/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "ORD-5001",
        "status": "paid",
        "items": [
          {
            "sku": " sku-a01 ",
            "quantity": 2,
            "unit_price_minor": 250000
          },
          {
            "sku": "sku-b02",
            "quantity": 1,
            "unit_price_minor": 790000
          }
        ]
      }
    }
  ]
}
~~~

verbose=true trả thêm kết quả sau từng processor, giúp xác định bước nào đã chạy, bị bỏ qua hoặc gây lỗi.

### 14.2. Mô phỏng pipeline inline

Có thể gửi định nghĩa pipeline ngay trong request mà không cần tạo pipeline có tên:

~~~http
POST _ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "processors": [
      {
        "foreach": {
          "field": "tags",
          "ignore_missing": true,
          "processor": {
            "lowercase": {
              "field": "_ingest._value"
            }
          }
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "tags": [
          "ELASTIC",
          "SEARCH"
        ]
      }
    }
  ]
}
~~~

### 14.3. Bộ test tối thiểu

Với pipeline có foreach và script, hãy thử:

| Case | Dữ liệu | Kết quả cần xác minh |
|---|---|---|
| Đủ field | Array object hợp lệ | Tất cả phần tử được xử lý |
| Field thiếu | Không có items | ignore_missing hoạt động đúng |
| Null | items: null | Hành vi theo ignore_missing |
| Array rỗng | items: [] | Không phát sinh lỗi |
| Field sai kiểu | items là string | Pipeline báo lỗi hoặc handler xử lý đúng |
| Phần tử thiếu field | Item không có sku | Processor bỏ qua hay đánh dấu đúng policy |
| Sai kiểu số | quantity là string | Script không cast sai |
| Giá trị âm | quantity hoặc price âm | Validation ghi nhận |
| Document bị hủy | status cancelled | Các processor có if bị skip |
| Lỗi giữa mảng | Một item lỗi | Xác minh semantics on_failure/partial update |

Không chỉ kiểm tra response cuối. Hãy kiểm tra processor_results, tag, error reason và document sau từng processor khi bật verbose.

## 15. Gắn pipeline vào thao tác index và bulk

Sau khi kiểm thử, có thể gọi pipeline trong indexing request.

### 15.1. Index một document

~~~http
POST orders-ingest-lab/_doc/ORD-6001?pipeline=normalize-order
{
  "order_id": "ORD-6001",
  "status": "paid",
  "items": [
    {
      "sku": " sku-x01 ",
      "quantity": 2,
      "unit_price_minor": 100000
    }
  ]
}
~~~

### 15.2. Bulk indexing

~~~http
POST orders-ingest-lab/_bulk?pipeline=normalize-order
{"index":{"_id":"ORD-6002"}}
{"order_id":"ORD-6002","status":"paid","items":[{"sku":" sku-y01 ","quantity":3,"unit_price_minor":120000}]}
{"index":{"_id":"ORD-6003"}}
{"order_id":"ORD-6003","status":"pending","items":[{"sku":" sku-z01 ","quantity":1,"unit_price_minor":50000}]}
~~~

Giữ đúng định dạng NDJSON: action line và source line tách riêng, mỗi dòng kết thúc bằng newline.

### 15.3. Default pipeline và final pipeline

Index có thể cấu hình **index.default_pipeline** để tự động áp dụng pipeline khi request không chỉ định pipeline. **index.final_pipeline** chạy sau pipeline request/default và được áp dụng như bước cuối theo cấu hình index.

Nếu endpoint truyền query parameter pipeline, hãy hiểu rõ tương tác với default pipeline. Final pipeline vẫn có vai trò riêng. Kiểm tra index settings và template trước khi debug trường hợp document được biến đổi nhiều lần.

### 15.4. Reindex và document đã tồn tại

Thay đổi định nghĩa pipeline không tự sửa document đã index. Muốn áp dụng logic mới cho dữ liệu cũ, cần reindex hoặc update by query với pipeline phù hợp và có kế hoạch kiểm tra mapping, alias, dung lượng đích cùng khả năng rollback.

## 16. Tính lặp an toàn và thứ tự processor

Ingest có thể được gọi lại khi ứng dụng retry, reindex hoặc replay dữ liệu. Pipeline nên được thiết kế để chạy lặp mà không tạo dữ liệu sai.

### 16.1. Idempotence

Một phép biến đổi idempotent cho cùng đầu vào sẽ tạo cùng kết quả khi chạy một hay nhiều lần.

Ví dụ thường idempotent:
- lowercase/uppercase một chuỗi.
- trim khoảng trắng.
- set một field về giá trị xác định.
- tính lại line_total từ quantity và unit price.

Ví dụ dễ không idempotent:
- append cùng một tag vào array mỗi lần chạy.
- cộng dồn subtotal vào giá trị subtotal cũ.
- nối thêm hậu tố vào string mỗi lần chạy.
- tạo timestamp mới nếu nghiệp vụ cần thời điểm nguồn cố định.

Hãy tính lại field dẫn xuất từ field nguồn thay vì cộng dồn trên kết quả cũ.

### 16.2. Không append lặp vô điều kiện

Nếu dùng append processor, kiểm tra xem phần tử đã tồn tại chưa hoặc thiết kế bước chuẩn hóa/khử trùng lặp. Retry cùng document không nên tạo hàng loạt bản sao trong array.

### 16.3. Thứ tự pipeline là hợp đồng dữ liệu

Ví dụ:
1. Parse JSON.
2. Chuẩn hóa string.
3. Convert kiểu dữ liệu.
4. Foreach xử lý item.
5. Script tính field dẫn xuất.
6. Validate/route document.

Nếu đổi thứ tự, processor có thể nhận kiểu hoặc cấu trúc khác. Ghi lại dependency giữa các bước và kiểm thử toàn pipeline sau mỗi lần thay đổi.

## 17. Hiệu năng và vận hành

### 17.1. Built-in processor và Painless

Processor dựng sẵn thường là lựa chọn đầu tiên cho thao tác phổ biến. Script có thể linh hoạt hơn nhưng phải thực thi logic tùy chỉnh và làm tăng chi phí ingest.

Một foreach chạy trên array rất lớn cũng có chi phí tỷ lệ theo số phần tử. Nếu script lồng nhiều vòng lặp, xử lý regex hoặc parse cấu trúc lớn, thời gian ingest có thể tăng đáng kể.

### 17.2. Giữ script cache hiệu quả

Script processor dùng script cache để tránh biên dịch lại script cho mỗi document. Giữ source ổn định, sử dụng params cho biến cấu hình và theo dõi script cache/compilation metrics. Không sinh source khác nhau cho mỗi document.

### 17.3. Tránh regex đắt

Regex trong script hoặc if có thể làm giảm tốc độ ingest, nhất là khi chạy trên mọi document. Dùng processor chuyên dụng như grok/dissect khi phù hợp, hoặc phép so sánh đơn giản trước regex.

### 17.4. Theo dõi ingest stats

Dùng Node Stats API:

~~~http
GET _nodes/stats/ingest?filter_path=nodes.*.ingest
~~~

Theo dõi:

- Số document đã ingest.
- Số document thất bại.
- Tổng thời gian và thời gian hiện tại của processor.
- Processor nào có thời gian xử lý cao.
- Tỷ lệ lỗi theo pipeline/tag.
- CPU và queue trên ingest nodes.

Nếu pipeline trở thành bottleneck, xem lại số processor, script, kích thước array, regex và khả năng tách dedicated ingest nodes.

### 17.5. Không dùng simulate làm benchmark tải

_simulate phù hợp để kiểm tra logic và debug trên mẫu nhỏ. Nó không đại diện cho benchmark throughput production. Đo trên indexing workload thực tế với kích thước document, concurrency, refresh và topology gần môi trường triển khai.

## 18. Bảo mật và chất lượng dữ liệu

Painless chạy trong sandbox, nhưng script tùy chỉnh vẫn có thể tiêu tốn CPU hoặc làm sai dữ liệu. Quyền cấu hình pipeline cần được kiểm soát.

- Chỉ người/role có quyền quản lý pipeline mới được thay đổi processor.
- Không nhận Painless source từ client hoặc dữ liệu bên ngoài.
- Truyền cấu hình qua params đã được allowlist và validate.
- Không ghi secret hoặc token vào field lỗi/log.
- Giới hạn kích thước array và độ dài string trước khi chạy logic nặng.
- Kiểm tra kiểu dữ liệu và giá trị biên.
- Dùng tag để truy vết processor lỗi.
- Không dùng ignore_failure để che các lỗi bắt buộc phải xử lý.
- Có failure flow hoặc dead-letter strategy cho document không hợp lệ.
- Kiểm thử quyền và pipeline trên môi trường staging trước khi triển khai.

Pipeline không thể đọc hoặc aggregate tùy ý qua các document khác. Nếu cần tra cứu dữ liệu bổ sung từ index, xem xét enrich processor và quy trình enrich policy; không giả định script processor có thể thực hiện search tùy ý.

## 19. Tích hợp Java và Spring Boot

### 19.1. Index request với pipeline bằng Java API Client

Java API Client hỗ trợ chỉ định pipeline trong IndexRequest. Ví dụ:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexRequest;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public class OrderIngestionService {
    private final ElasticsearchClient client;

    public OrderIngestionService(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse index(OrderDocument order) throws Exception {
        IndexRequest<OrderDocument> request =
            new IndexRequest.Builder<OrderDocument>()
                .index("orders-ingest-lab")
                .id(order.orderId())
                .pipeline("normalize-order")
                .document(order)
                .build();

        return client.index(request);
    }
}
~~~

pipeline("normalize-order") yêu cầu Elasticsearch chạy pipeline có tên đó trước khi index document. Tên builder cụ thể cần tương thích với version elasticsearch-java trong dự án.

### 19.2. Spring Boot dependency injection

Đăng ký ElasticsearchClient dùng chung trong application context và inject vào service. Không tạo client mới cho mỗi document. Cấu hình endpoint, TLS và credentials trong cấu hình môi trường/secret manager.

Nếu dùng Spring Data Elasticsearch, có thể dùng ElasticsearchOperations cho các thao tác repository thông thường. Khi cần chỉ định ingest pipeline cho một lần index cụ thể, kiểm tra API của phiên bản Spring Data đang dùng; nếu abstraction không expose pipeline parameter, dùng Java API Client đã cấu hình để gửi IndexRequest có .pipeline(...).

### 19.3. Bulk indexing

Khi bulk ingest, chỉ định pipeline ở request hoặc operation theo API/version phù hợp. Ưu tiên bulk thay vì gửi từng document khi nạp lượng lớn dữ liệu; đo batch size và ingest latency.

Dù bulk request trả HTTP thành công, vẫn phải kiểm tra errors và từng item response. Một số document có thể thất bại trong khi các document khác được index.

### 19.4. Quan sát và retry

Ứng dụng nên phân loại lỗi:
- Lỗi dữ liệu/validation: không retry vô hạn; đưa vào error topic hoặc dead-letter flow.
- Lỗi tạm thời như node unavailable: retry có backoff và giới hạn.
- Lỗi pipeline/script: ghi pipeline name, processor tag và reason; sửa pipeline hoặc dữ liệu trước khi replay.

Retry cần kết hợp idempotent pipeline để không append hoặc cộng dồn dữ liệu lặp.

## 20. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Foreach field missing | Field không tồn tại hoặc null | Dùng ignore_missing nếu field thực sự tùy chọn |
| Foreach field sai kiểu | Field không phải array/object | Validate schema hoặc convert trước |
| Processor không thấy field con | Dùng đường dẫn của document thay vì _ingest._value | Truy cập _ingest._value.child |
| Không có _ingest._key | Đang lặp array thay vì object map | Chỉ dùng key với object |
| Đổi object key bị ghi đè | Key mới không duy nhất | Kiểm tra uniqueness trước khi đổi |
| Script báo null pointer | Truy cập object cha/field thiếu | Dùng null check hoặc safe navigation |
| Script không sửa document | Dùng sai context hoặc chỉ return giá trị | Gán field qua ctx trong ingest context |
| Script dùng _source sai | Ingest context không dùng ctx._source | Truy cập trực tiếp qua ctx |
| if condition gây lỗi | Object cha có thể null | Dùng ?. và kiểm tra null |
| if condition sửa document | ctx trong if là read-only | Chuyển phép gán vào processor/script |
| Script compile nhiều lần | Source thay đổi theo dữ liệu | Giữ source ổn định, truyền params |
| Foreach dừng giữa chừng | Processor con thất bại | Kiểm tra on_failure, tag và phần tử lỗi |
| Pipeline bỏ qua lỗi không rõ lý do | ignore_failure bật | Ghi nhận lỗi và chỉ ignore khi có chủ đích |
| Document cũ không thay đổi | Pipeline chỉ chạy lúc ingest | Reindex/update by query để backfill |
| Index mapping conflict | Lỗi xảy ra sau ingest processor | Xem mapping và failure store |
| Bulk có lỗi một phần | Một số item không index được | Kiểm tra errors và từng item response |
| Ingest chậm | Script/regex/array lớn hoặc node thiếu tài nguyên | Dùng processor dựng sẵn, profile và scale ingest node |

## 21. Bài tập thực hành

### Bài 1 — Chuẩn hóa array string

Tạo document có tags gồm chữ hoa và khoảng trắng. Dùng foreach kết hợp trim/lowercase. Mô phỏng field thiếu, null và array rỗng.

### Bài 2 — Chuẩn hóa array object

Tạo orders có items. Dùng foreach chuẩn hóa sku, xóa legacy_code và kiểm tra phần tử thiếu sku.

### Bài 3 — Lặp object map

Tạo products map với key là mã nội bộ. Dùng _ingest._value để chuẩn hóa display_name và _ingest._key để đổi key. Kiểm tra key trùng.

### Bài 4 — Script tính tổng đơn hàng

Viết Painless script đọc quantity và unit_price_minor, tạo line_total_minor và subtotal_minor. Kiểm tra thiếu field, sai kiểu, zero và giá trị âm.

### Bài 5 — if theo trạng thái

Chỉ tính subtotal khi status là paid hoặc processing. Bỏ qua cancelled. Kiểm tra điều kiện null-safe khi status không tồn tại.

### Bài 6 — Lỗi trong foreach

Tạo một phần tử làm processor thất bại. Thử không có on_failure, processor-level on_failure và ignore_failure. Quan sát các phần tử đã xử lý trước đó.

### Bài 7 — Pipeline phân nhánh

Dựa trên service.name, gọi hai pipeline con khác nhau. Với service không hỗ trợ, dùng fail và kiểm tra error metadata.

### Bài 8 — Simulate và bulk

Dùng _simulate?verbose=true với ít nhất 10 document gồm dữ liệu hợp lệ và không hợp lệ. Sau đó bulk index và kiểm tra từng item response.

### Bài 9 — Benchmark

So sánh pipeline dùng built-in processors với pipeline dùng một script processor cho cùng phép biến đổi. Đo ingest throughput, CPU, thời gian processor và tỷ lệ lỗi trên cùng workload.

## 22. Kiến thức cần ghi nhớ

- Ingest processors chạy tuần tự trước khi document được index.
- foreach lặp qua array hoặc object và bọc một processor cho mỗi phần tử.
- _ingest._value là phần tử hiện tại; _ingest._key là khóa hiện tại khi lặp object map.
- ignore_missing xử lý field thiếu/null; nó không sửa field sai kiểu.
- script processor chạy Painless trong ingest context; dùng ctx để đọc và sửa document.
- params là read-only; giữ source ổn định để tận dụng script cache.
- Script ingest không dùng emit; gán kết quả trực tiếp vào ctx.
- Mỗi processor có thể có if; điều kiện dùng Painless và ctx trong if là read-only.
- Dùng null-safe operator và kiểm tra kiểu dữ liệu trước khi gọi method/cast.
- ignore_failure bỏ qua lỗi; on_failure chạy handler. Processor-level và pipeline-level handler có semantics tiếp tục pipeline khác nhau.
- Foreach có quy tắc failure riêng; kiểm thử phần tử lỗi ở nhiều vị trí.
- Ưu tiên built-in processors cho thao tác đơn giản; chỉ dùng script cho logic thực sự cần thiết.
- _simulate?verbose=true giúp xem kết quả sau từng processor mà không index document.
- Pipeline không tự cập nhật document cũ; dùng reindex/update by query khi cần backfill.
- Thiết kế pipeline idempotent để retry/replay không tạo duplicate hoặc cộng dồn sai.
- Theo dõi ingest stats, script cache, processor time, CPU và error rate.
- Bảo vệ quyền sửa pipeline và không nhận script source tùy ý từ client.

foreach, script và if tạo thành bộ công cụ linh hoạt để xử lý document có cấu trúc lặp và logic điều kiện ngay trước khi index. Chất lượng pipeline phụ thuộc vào việc chọn đúng processor, xử lý dữ liệu thiếu/sai kiểu, mô phỏng đầy đủ và giữ cho biến đổi có thể lặp lại an toàn.

## 23. Tài liệu tham khảo

- [Foreach processor](https://www.elastic.co/docs/reference/ingest-processor/foreach-processor)
- [Script processor](https://www.elastic.co/docs/reference/ingest-processor/script-processor)
- [Painless ingest processor context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-ingest-processor-context)
- [Conditionally run a processor](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#conditionally-run-a-processor)
- [Ingest pipeline error handling](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling)
- [Simulate a pipeline API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ingest-simulate)
- [Ingest processor reference](https://www.elastic.co/docs/reference/ingest-processor)
- [Ingest node statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
