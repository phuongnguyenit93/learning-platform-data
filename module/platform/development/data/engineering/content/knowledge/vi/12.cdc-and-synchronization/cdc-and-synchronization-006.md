# Xử lý schema nguồn thay đổi trong quá trình đồng bộ

Một pipeline CDC có thể chạy ổn định nhiều tháng rồi dừng khi ứng dụng thêm cột, đổi tên trường hoặc thay cách biểu diễn số tiền. Nguy hiểm hơn, pipeline có thể vẫn chạy nhưng hiểu sai dữ liệu: giá trị bị đưa vào nhầm cột, đơn vị tiền đổi mà kiểu số không đổi, hoặc một trường vắng bị biến thành null rồi ghi đè trạng thái đúng.

Xử lý schema nguồn thay đổi không chỉ là tự động thêm cột ở đích. Cần xác định schema nào có hiệu lực với từng sự kiện, consumer nào còn hỗ trợ phiên bản đó và cách chuyển trạng thái mà không mất thay đổi. Bài học trình bày thiết kế này trong luồng đồng bộ từ cơ sở dữ liệu tới kho dữ liệu hoặc lakehouse.

Sau bài học, bạn có thể:

- Tách các lớp schema trên đường đi của CDC.
- Đánh giá thay đổi theo chiều producer–consumer và khả năng replay.
- Lưu phiên bản, lịch sử và vị trí hiệu lực của schema.
- Triển khai thay đổi bằng mở rộng, chuyển dữ liệu và thu hẹp có kiểm soát.
- Xử lý schema chưa biết mà không che giấu khoảng trống bằng checkpoint.
- Kiểm thử insert, update, delete, snapshot và phục hồi qua nhiều phiên bản.

## 1. Schema thay đổi ở nhiều lớp

Một cột trong cơ sở dữ liệu không đi thẳng tới báo cáo dưới một biểu diễn duy nhất.

```text
Schema bảng nguồn
    ↓ connector và bộ giải mã log
Schema/envelope sự kiện CDC
    ↓ serializer, registry và transport
Hợp đồng dữ liệu chuẩn hóa
    ↓ sink adapter và giao thức ghi
Schema bảng/file đích
    ↓ Spark, dbt, SQL và ứng dụng đọc
Schema sản phẩm dữ liệu
```

Ví dụ một cột nguồn `BIGINT` có thể được serializer đưa thành chuỗi trong JSON, adapter chuyển thành integer, rồi ghi vào bảng đích có kiểu khác. Thay đổi ở một lớp không mặc nhiên được những lớp khác chấp nhận.

| Lớp | Điều cần biết |
|---|---|
| Nguồn | Tên cột, kiểu, nullability, default, khóa và ý nghĩa |
| CDC | Khóa, before/after, operation, transaction, vị trí nguồn, phần dữ liệu được gửi |
| Mã hóa | Schema ID, logical type, cách biểu diễn decimal/bytes/timestamp |
| Chuẩn hóa | Mapping, đơn vị, quy tắc mặc định và trạng thái thiếu dữ liệu |
| Sink | Kiểu đích, ràng buộc, field identity, quyền thay schema, cách commit |
| Downstream | Cột được đọc, mô hình join, kiểm tra chất lượng và định nghĩa chỉ số |

Một schema registry thường giúp kiểm tra schema của thông điệp theo chính sách cấu hình. Nó không tự biết rằng `amount=12345` đã đổi từ đơn vị nhỏ sang đơn vị chính, cũng không tự sửa mô hình dbt đang đọc tên cột cũ.

Trước khi cho phép thay đổi, cần hỏi cụ thể: **ai ghi phiên bản mới, ai đọc nó, ai còn phải đọc phiên bản cũ và trong thời gian bao lâu?**

## 2. Phân loại thay đổi theo tác động thực tế

Không nên chỉ có hai nhãn “compatible” và “incompatible” cho toàn pipeline. Một thay đổi có thể an toàn với parser nhưng chưa an toàn với sink hoặc nghiệp vụ.

| Thay đổi nguồn | Nguy cơ cần kiểm tra | Hướng xử lý thường phù hợp |
|---|---|---|
| Thêm cột nullable | Consumer nghiêm ngặt từ chối; hàng cũ chưa có giá trị | Mở rộng đích/adapter, định nghĩa giá trị lịch sử |
| Thêm cột bắt buộc có default | Không có bảo đảm mọi hàng cũ phát CDC đầy đủ | Kiểm tra hành vi nguồn và kế hoạch backfill |
| Đổi tên cột | Bị coi thành xóa cột cũ + thêm cột mới | Mapping đổi tên tường minh hoặc chuyển tiếp hai tên |
| Xóa cột | Consumer mất input; replay còn cần schema cũ | Ngừng sử dụng trước, giữ khả năng giải mã lịch sử |
| Mở rộng kiểu số | Sink/serializer cũ tràn số hoặc giới hạn precision | Chuẩn bị toàn bộ đường đi và thử giá trị biên |
| Thu hẹp kiểu/precision | Mất dữ liệu, làm tròn, cắt chuỗi | Kiểm tra dữ liệu, chuyển đổi rõ hoặc tạo cột mới |
| Đổi nullability | Hàng cũ/null chưa đáp ứng ràng buộc mới | Backfill, kiểm tra rồi siết ràng buộc |
| Đổi đơn vị hoặc ngữ nghĩa | Dữ liệu vẫn đúng kiểu nhưng sai ý nghĩa | Phiên bản hợp đồng mới, chuyển đổi được xác định |
| Đổi khóa/replica identity | Update/delete không tìm đúng hàng | Kế hoạch nhận diện và chuyển trạng thái riêng |
| Đổi thứ tự cột | Mapping theo vị trí ghi nhầm cột | Dùng danh tính/tên cột theo hợp đồng của định dạng |

“Thêm cột nullable” thường dễ triển khai hơn xóa cột, nhưng không luôn tự động an toàn. Consumer cũ có thể từ chối trường lạ, sink có thể cố định số cột, hoặc một thao tác ghi theo vị trí có thể sai.

“INT sang BIGINT” có thể là mở rộng tại nguồn nhưng consumer dùng integer 32 bit vẫn không đọc được giá trị mới. Một phép nâng kiểu được table format hỗ trợ cũng không chứng minh mọi engine, driver và ứng dụng đã hỗ trợ cùng phiên bản.

## 3. Lịch sử schema phải đi cùng lịch sử thay đổi

Khi đọc sự kiện cũ, cần schema của sự kiện đó hoặc metadata đủ để giải mã nó, thay vì schema hiện tại của bảng.

Giả sử trường thứ ba của một record nhị phân trước đây là `price_minor`, sau đó trở thành một cột khác. Đọc record cũ theo bố cục mới có thể lỗi hoặc tạo giá trị hợp lệ nhưng gán sai nghĩa.

Một bản ghi quản lý schema nên liên kết được:

- Nguồn, database/schema/table và định danh đối tượng nếu nguồn cung cấp.
- Source epoch hoặc lịch sử nguồn mà vị trí có ý nghĩa.
- Source schema version/fingerprint.
- Vị trí hoặc sự kiện hiệu lực theo cơ chế nguồn.
- Schema định nghĩa đầy đủ và tham chiếu DDL khi có.
- Key schema và value schema.
- Mapping version sang hợp đồng chuẩn hóa.
- Trạng thái triển khai ở sink và consumer.
- Thời gian ghi nhận phục vụ vận hành, tách khỏi vị trí hiệu lực.

Thời gian hệ thống nhận DDL không thay thế vị trí hiệu lực tại nguồn. Sự kiện dữ liệu cũ có thể tới muộn sau khi DDL mới đã được quan sát.

Ví dụ Debezium MySQL lưu DDL cùng vị trí binlog trong lịch sử schema nội bộ để phục dựng cấu trúc phù hợp khi khởi động lại. Topic lịch sử nội bộ đó khác topic schema change dành cho consumer; không biến kho trạng thái nội bộ của connector thành API ứng dụng tùy ý. [Debezium MySQL: Schema history topic](https://debezium.io/documentation/reference/stable/connectors/mysql.html#mysql-schema-history-topic)

Không mặc định mọi connector đều có cùng khả năng theo dõi DDL. Tài liệu Debezium PostgreSQL nêu giới hạn không phát DDL change event từ logical decoding. Vì vậy, kế hoạch phát hiện và phối hợp thay đổi phải dựa vào nguồn, connector và phiên bản thực tế. [Debezium PostgreSQL: Limitations](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)

### Ba loại phiên bản không nên dùng thay nhau

```text
source_schema_version: cấu trúc dữ liệu tại nguồn
wire_schema_id:        schema dùng để giải mã thông điệp
mapping_version:       quy tắc chuẩn hóa và ý nghĩa ở pipeline
```

Một lần nâng serializer có thể đổi schema ID mà không đổi cột nguồn. Ngược lại, đổi đơn vị nghiệp vụ có thể cần mapping mới dù kiểu dữ liệu không đổi. Lưu rõ các định danh này giúp replay và điều tra đúng nguyên nhân.

Nếu schema ID không thể phân giải, chỉ có số ID trong log là chưa đủ để khôi phục. Cần giữ định nghĩa schema, lịch sử và quyền truy cập trong toàn cửa sổ phát lại được cam kết.

## 4. Tình huống xuyên suốt: bảng sản phẩm đổi cấu trúc

Đây là ví dụ học tập độc lập. Nguồn có một miền thứ tự committed, khóa `product_id` ổn định và connector đã giải mã dữ liệu thành kiểu ứng dụng theo schema đúng. Số mốc 500, 501… chỉ là thứ tự minh họa, không phải LSN thật.

### Hợp đồng nguồn

| Phiên bản | Các trường trong after-image đầy đủ |
|---|---|
| `s1` | `product_id`, `price_minor`, `description` |
| `s2` | Ba trường s1 và `currency` |
| `s3` | `product_id`, `amount_minor`, `description`, `currency` |

Quy tắc minh họa:

- `product_id` là integer dương.
- Giá trị tiền dạng `*_minor` là integer không âm, dùng đơn vị bằng 1/100 đơn vị chính.
- `description` là string hoặc null, luôn có mặt trong after-image đầy đủ.
- Với `s1`, hợp đồng lịch sử xác nhận toàn bộ dữ liệu dùng USD.
- Với `s2` và `s3`, `currency` luôn có mặt, có thể bằng null để chỉ chưa biết; giá trị đã biết được hỗ trợ là `USD` hoặc `EUR`.
- `s3` đổi tên `price_minor` thành `amount_minor`, giữ nguyên ý nghĩa và đơn vị. Quan hệ đổi tên đã được xác nhận trong kế hoạch migration, không suy từ hình dạng dữ liệu.

Hợp đồng chuẩn hóa đích giữ cấu trúc ổn định:

```text
product_id     BIGINT
amount         DECIMAL(18,2)
currency       STRING NULLABLE
description    STRING NULLABLE
```

Metadata riêng giữ source schema, mapping version và nguồn gốc giá trị tiền tệ. Đây là lựa chọn của ví dụ, không phải đề xuất dùng chung cho mọi hệ thống giá.

### Dòng thời gian

| Mốc | Schema/sự kiện | Nội dung chính |
|---:|---|---|
| 500 | Dữ liệu s1 | Sản phẩm 101, price_minor=12345, description=\"Cà phê\" |
| 501 | Thay đổi sang s2 | Thêm currency nullable |
| 502 | Dữ liệu s2 | Sản phẩm 101, price_minor=12345, currency=\"USD\" |
| 503 | Dữ liệu s2 | Sản phẩm 102, price_minor=2500, currency=\"EUR\" |
| 504 | Thay đổi sang s3 | Đổi tên price_minor thành amount_minor |
| 505 | Dữ liệu s3 | Sản phẩm 101, amount_minor=12900, currency=\"USD\" |
| 506 | Delete | Xóa sản phẩm 102 theo key schema tương ứng |

Kết quả chuẩn hóa của sự kiện 500 là amount 123,45 USD; của 505 là amount 129,00 USD. Sau áp dụng đến 506, trạng thái hiện tại còn sản phẩm 101 với 129,00 USD, không còn sản phẩm 102.

Nếu sự kiện 500 được replay sau khi s3 đã xuất hiện, nó vẫn phải giải mã/mapping bằng s1. Tuy nhiên, sink không được ghi đè trạng thái mới tại 505 bằng giá trị cũ. **Chọn đúng schema** và **áp dụng đúng thứ tự/phiên bản** là hai trách nhiệm riêng.

Đừng cộng 123,45 USD và 25,00 EUR thành một tổng tiền cùng đơn vị. Schema chuẩn hóa giữ currency để mô hình phân tích có thể nhóm/kiểm tra đúng; nó không tự thực hiện quy đổi tiền tệ.

## 5. Null, trường vắng và trường không đổi khác nhau

Một thay đổi schema thường làm lộ lỗi ở cách cập nhật hàng.

| Trạng thái | Ý nghĩa có thể có | Hành vi cần xác định |
|---|---|---|
| Trường có giá trị | Giá trị được gửi rõ | Gán/chuyển đổi theo schema |
| Trường có null | Nguồn chủ động biểu diễn null | Giữ null nếu hợp đồng cho phép |
| Trường không có trong schema cũ | Phiên bản đó chưa định nghĩa trường | Mapping lịch sử hoặc trạng thái chưa biết |
| Trường vắng trong after-image đầy đủ | Payload không đáp ứng hợp đồng | Báo lỗi, không tự lấp |
| Trường vắng trong patch | Có thể là không thay đổi | Giữ state cũ theo protocol patch |
| Giá trị không được connector gửi | Có thể có sentinel/cơ chế riêng | Giải thích theo connector, không coi là null |

Trong s1, đặt currency chuẩn hóa thành USD chỉ hợp lệ vì hợp đồng lịch sử của ví dụ xác nhận điều đó. Không áp dụng suy luận này cho một nguồn thực tế chưa có bằng chứng.

Trong s2, `currency=null` phải giữ trạng thái chưa biết. Không dùng `currency or "USD"` để lấp cả null và chuỗi rỗng. Trường `currency` vắng trong một after-image s2 đầy đủ là lỗi; không coi nó giống bản ghi s1.

Đối với update dạng patch, cách viết `row["description"] = event.get("description")` có thể xóa mô tả đang có khi patch không gửi trường đó. Mẫu xử lý trạng thái phải phân biệt sự có mặt:

```python
UNSET = object()


def description_change(patch):
    value = patch.get("description", UNSET)
    if value is UNSET:
        return ("KEEP", None)
    if value is None:
        return ("SET_NULL", None)
    if type(value) is not str:
        raise ValueError("DESCRIPTION_MUST_BE_STRING_OR_NULL")
    return ("SET_VALUE", value)
```

Đây chỉ là minh họa cho một patch protocol đã quy định “vắng nghĩa là không đổi”. Không áp dụng cho mọi loại event. Bộ chuẩn hóa ở phần sau chỉ nhận after-image đầy đủ và từ chối patch để giữ phạm vi rõ ràng.

## 6. Mặc định ở nguồn không đồng nghĩa backfill ở đích

Thêm một cột với default có thể làm các truy vấn nguồn trả giá trị cho hàng cũ theo semantics của cơ sở dữ liệu. Điều đó không bảo đảm mọi hàng ấy tạo ra một CDC row event đầy đủ để đích tự cập nhật.

Cần xác định riêng:

1. Ứng dụng mới ghi giá trị nào cho hàng mới.
2. Hàng hiện có ở nguồn được hiểu hoặc được cập nhật ra sao.
3. Connector phát ra sự kiện gì cho DDL và các hàng cũ.
4. Đích hiện có phải backfill hay có thể tính giá trị qua mapping/view.
5. Dữ liệu lịch sử/as-of cần giữ ý nghĩa nào.

Ví dụ, nguồn thêm `currency` nhưng không cập nhật từng hàng. Bảng trạng thái ở đích có thể vẫn mang currency null cho hàng cũ nếu không có kế hoạch chuyển dữ liệu. Việc schema đích đã thêm cột không đồng nghĩa giá trị cột đã đầy đủ.

Nếu dùng default của sink để điền dữ liệu, ghi rõ đây là giá trị suy ra từ hợp đồng nào. Một default tiện lợi có thể tạo ra dữ liệu có vẻ hợp lệ nhưng không phản ánh trạng thái nguồn.

## 7. Bộ chuẩn hóa theo phiên bản, không theo schema mới nhất

Đoạn mã dưới đây minh họa mapping từ ba phiên bản nguồn sang hợp đồng đích ổn định. Đây là envelope đã được adapter nguồn giải mã, không phải cấu trúc Debezium nguyên bản và không phải parser DDL.

Phạm vi của ví dụ:

- Chỉ nguồn `catalog-prod.public.products`.
- Khóa sản phẩm không đổi, key schema `product-key/v1`.
- Insert/update/snapshot dùng after-image đầy đủ; không nhận patch.
- Schema đã được nhận diện đúng ở tầng giải mã.
- Mọi tiền nguồn dùng scale 2 đã khai báo, với currency được hỗ trợ như phần 4.
- Chưa thực hiện ghi sink, sắp thứ tự hay cập nhật checkpoint.

```python
from decimal import Decimal


SOURCE_ID = "catalog-prod.public.products"
INT64_MAX = (1 << 63) - 1
MAX_MINOR_FOR_DECIMAL_18_2 = 10**18 - 1

SOURCE_SCHEMAS = {
    "s1": {
        "fields": {"product_id", "price_minor", "description"},
        "money_field": "price_minor",
        "mapping_version": "products-s1-to-canonical-v1",
    },
    "s2": {
        "fields": {
            "product_id", "price_minor", "description", "currency"
        },
        "money_field": "price_minor",
        "mapping_version": "products-s2-to-canonical-v1",
    },
    "s3": {
        "fields": {
            "product_id", "amount_minor", "description", "currency"
        },
        "money_field": "amount_minor",
        "mapping_version": "products-s3-to-canonical-v1",
    },
}


class SchemaBlocked(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise SchemaBlocked(code)


def positive_id(value):
    require(type(value) is int, "PRODUCT_ID_MUST_BE_INTEGER")
    require(0 < value <= INT64_MAX, "PRODUCT_ID_OUT_OF_RANGE")
    return value


def normalize(event):
    require(type(event) is dict, "EVENT_MUST_BE_OBJECT")
    required = {
        "source_id", "source_epoch", "position",
        "transaction_id", "event_id",
        "key_schema_id", "op", "key",
    }
    require(required <= event.keys(), "MISSING_EVENT_METADATA")
    require(event["source_id"] == SOURCE_ID, "UNKNOWN_SOURCE")

    for name in (
        "source_epoch", "position", "transaction_id", "event_id"
    ):
        require(
            type(event[name]) is str and bool(event[name]),
            f"INVALID_METADATA_{name}",
        )

    require(
        event["key_schema_id"] == "product-key/v1",
        "UNKNOWN_KEY_SCHEMA",
    )
    key = event["key"]
    require(type(key) is dict, "KEY_MUST_BE_OBJECT")
    require(set(key) == {"product_id"}, "KEY_FIELDS_MISMATCH")
    product_id = positive_id(key["product_id"])

    op = event["op"]
    require(op in ("r", "c", "u", "d"), "UNKNOWN_OPERATION")
    metadata = {
        name: event[name]
        for name in (
            "source_id", "source_epoch", "position",
            "transaction_id", "event_id", "key_schema_id",
        )
    }

    if op == "d":
        # Delete dùng khóa; không buộc phải có after-image.
        return {
            "op": "DELETE",
            "key": {"product_id": product_id},
            "data": None,
            "metadata": {
                **metadata,
                "mapping_version": "product-delete-v1",
            },
        }

    require(
        event.get("after_kind") == "FULL",
        "FULL_AFTER_IMAGE_REQUIRED",
    )
    schema_id = event.get("value_schema_id")
    require(
        type(schema_id) is str and schema_id in SOURCE_SCHEMAS,
        "UNKNOWN_VALUE_SCHEMA",
    )
    spec = SOURCE_SCHEMAS[schema_id]

    after = event.get("after")
    require(type(after) is dict, "AFTER_MUST_BE_OBJECT")
    require(set(after) == spec["fields"], "AFTER_FIELDS_MISMATCH")
    require(
        positive_id(after["product_id"]) == product_id,
        "KEY_AFTER_ID_MISMATCH",
    )

    minor = after[spec["money_field"]]
    require(type(minor) is int, "MONEY_MUST_BE_INTEGER")
    require(
        0 <= minor <= MAX_MINOR_FOR_DECIMAL_18_2,
        "MONEY_OUT_OF_TARGET_PRECISION",
    )
    amount = Decimal(minor).scaleb(-2)

    description = after["description"]
    require(
        description is None or type(description) is str,
        "INVALID_DESCRIPTION",
    )

    if schema_id == "s1":
        # Quy tắc lịch sử đã xác nhận của tình huống, không phải đoán.
        currency = "USD"
        currency_origin = "SOURCE_S1_CONTRACT"
    else:
        currency = after["currency"]
        require(
            currency is None
            or (
                type(currency) is str
                and currency in ("USD", "EUR")
            ),
            "UNSUPPORTED_CURRENCY",
        )
        currency_origin = (
            "SOURCE_NULL" if currency is None else "SOURCE_VALUE"
        )

    return {
        "op": "UPSERT",
        "key": {"product_id": product_id},
        "data": {
            "product_id": product_id,
            "amount": amount,
            "currency": currency,
            "description": description,
        },
        "metadata": {
            **metadata,
            "source_schema_id": schema_id,
            "mapping_version": spec["mapping_version"],
            "currency_origin": currency_origin,
        },
    }
```

Bộ chuẩn hóa kiểm tra kiểu integer chặt để không coi boolean là số nguyên. Tiền chuyển trực tiếp từ integer sang `Decimal`, không đi qua float. Giới hạn `10^18 - 1` đơn vị nhỏ tương ứng miền không âm của `DECIMAL(18,2)` theo scale đã chọn; giá trị nguồn lớn hơn phải được chặn hoặc chuyển sang một hợp đồng đích rộng hơn.

Ví dụ input s1:

```python
event_s1 = {
    "source_id": "catalog-prod.public.products",
    "source_epoch": "epoch-e1",
    "position": "p500",
    "transaction_id": "t500",
    "event_id": "t500:1",
    "key_schema_id": "product-key/v1",
    "op": "u",
    "key": {"product_id": 101},
    "after_kind": "FULL",
    "value_schema_id": "s1",
    "after": {
        "product_id": 101,
        "price_minor": 12345,
        "description": "Cà phê",
    },
}
```

Kết quả có amount bằng `Decimal("123.45")`, currency USD và nguồn gốc `SOURCE_S1_CONTRACT`. Nếu cùng after-image này bị gán s3, nó phải bị chặn vì trường không khớp; không tự đổi tên khi không có căn cứ phiên bản.

Giá trị `p500` được giữ như token opaque. Mã không so sánh token bằng chuỗi, không chứng minh event mới hơn state và không xác nhận epoch còn liên tục. Sink phải xử lý các việc đó bằng semantics nguồn và giao thức checkpoint.

Delete được chuẩn hóa theo key schema riêng. Không ép delete phải có đầy đủ cột giá chỉ vì insert/update cần chúng. Nếu khóa nguồn thay đổi, adapter và sink phải có thiết kế riêng trước khi chấp nhận; bộ chuẩn hóa này chủ động chỉ hỗ trợ khóa ổn định.

## 8. Tương thích phải xét theo chiều và thời hạn replay

Thay vì nói chung “schema mới tương thích”, hãy lập ma trận:

| Dữ liệu được ghi | Consumer đọc | Điều cần chứng minh |
|---|---|---|
| s1 cũ | Adapter mới | Replay vẫn tạo đúng giá trị và ý nghĩa lịch sử |
| s2 mới | Adapter mới | Trường currency, null và dữ liệu biên được xử lý |
| s2 mới | Adapter cũ | Chấp nhận theo chính sách hoặc bị định tuyến/chặn có chủ đích |
| Dữ liệu chuẩn hóa mới | Sink đang triển khai | Schema/ràng buộc ở đích đã sẵn sàng |
| File đích cũ | Reader mới | Không gán nhầm cột, không bịa giá trị lịch sử |
| Dữ liệu đích mới | dbt/ứng dụng cũ | Mô hình vẫn đọc đúng hoặc đã được chuyển phiên bản |

Các thuật ngữ backward/forward compatibility chỉ hữu ích khi chỉ rõ ai là writer, ai là reader và áp dụng cho format/registry nào. Không suy từ một kiểm tra registry sang toàn bộ ma trận trên.

Trong ví dụ, adapter mới hỗ trợ s1–s3. Không loại s1 khỏi mã ngay sau khi nguồn chuyển s3 nếu còn event cũ trong journal, checkpoint phục hồi, snapshot hoặc yêu cầu dựng lại lịch sử.

Việc replay có thể dùng cùng mapping cũ để tái hiện đúng output trước đây, hoặc mapping mới có chủ đích để sửa sản phẩm dữ liệu. Hai mục đích khác nhau phải gắn mapping version và generation/output riêng để có thể đối chiếu.

## 9. Triển khai theo mở rộng, chuyển tiếp và thu hẹp

Một kế hoạch thường an toàn hơn khi chia thành các pha có thể kiểm tra.

### Pha 1 — Mở rộng đường đọc và đích

Chuẩn bị schema đích, adapter và consumer để hiểu cả dữ liệu cũ lẫn dữ liệu mới dự kiến. Đăng ký mapping/schema và kiểm thử bằng fixture trước khi nguồn phát phiên bản mới.

Thứ tự cụ thể phụ thuộc hệ thống, nhưng mục tiêu là không tạo khoảng mà nguồn đã phát dữ liệu mới còn đích chưa có khả năng tiếp nhận. Với logical replication tích hợp của PostgreSQL, DDL không được tự sao chép; tài liệu nêu việc chuẩn bị thay đổi cộng thêm ở subscriber trước có thể tránh lỗi áp dụng khi dữ liệu mới đến. Đây là hành vi của cơ chế đó, không phải cam kết cho mọi connector. [PostgreSQL: Logical replication restrictions](https://www.postgresql.org/docs/current/logical-replication-restrictions.html)

### Pha 2 — Phát thay đổi nguồn và quan sát ranh giới

Triển khai DDL/ứng dụng theo kế hoạch, ghi nhận version và vị trí hiệu lực do nguồn/connector cung cấp. Không tự coi timestamp triển khai là ranh giới chính xác của mọi event.

Kiểm tra cả insert mới, update hàng cũ, delete và snapshot. Trong khoảng chuyển tiếp, ứng dụng cũ/mới có thể cùng hoạt động, nên cần biết chúng ghi trường nào và có thể tạo trạng thái kết hợp nào.

### Pha 3 — Backfill và kiểm tra đầy đủ

Chuyển giá trị cho hàng chưa được cập nhật, nếu sản phẩm dữ liệu yêu cầu. Ghi phạm vi, cut/watermark và phiên bản mapping của backfill.

Đối soát số hàng, số null, khóa và các bất biến nghiệp vụ. Với đổi đơn vị hoặc kiểu, kiểm tra từng giá trị và tổng theo nhóm có cùng đơn vị. Không chỉ kiểm tra job backfill đã kết thúc.

### Pha 4 — Chuyển consumer và ràng buộc

Khi dữ liệu mới đầy đủ, chuyển các mô hình và ứng dụng sang hợp đồng đã thống nhất. Có thể dùng view hoặc bảng chuẩn hóa để giảm ảnh hưởng của thay đổi vật lý ở nguồn.

Chỉ siết `NOT NULL` hoặc ràng buộc tương tự khi mọi đường ghi và dữ liệu hiện có đáp ứng điều kiện. Một số nguồn có thể cho null hợp lệ; không siết chỉ để dashboard ít giá trị trống hơn.

### Pha 5 — Thu hẹp sau khi hết phụ thuộc

Ngừng sử dụng trường cũ trước khi xóa nó ở nguồn/đích. Xác nhận ứng dụng cũ đã dừng, backfill đã đạt, consumer đã chuyển và cửa sổ replay còn được hỗ trợ bằng mapping phù hợp.

Xóa cột nguồn không đồng nghĩa phải xóa ngay định nghĩa schema/mapping lịch sử. Giữ metadata đủ lâu để giải mã dữ liệu cũ theo chính sách lưu giữ.

### Đổi tên có chủ đích khác xóa rồi thêm

Nếu nguồn hỗ trợ rename và cả đường đi hiểu đúng danh tính trường, mapping có thể giữ hợp đồng chuẩn hóa ổn định như s3 của ví dụ.

Nếu cần hai cột trong giai đoạn chuyển tiếp, nên thêm cột mới, đồng bộ/dual-write theo quy tắc được kiểm tra, backfill, chuyển consumer rồi bỏ cột cũ. Khi cả hai có mặt mà khác giá trị, báo xung đột thay vì tùy chọn một cột.

Đổi từ `price_minor=12345` sang `price_amount="123.45"` là thay đổi biểu diễn và đơn vị, không chỉ rename. Nếu sau chuyển đổi một trường mang giá trị `12345` nhưng đã có nghĩa đơn vị chính, mapping cũ chia 100 sẽ làm sai gấp 100 lần dù parser không lỗi.

## 10. Backfill trong lúc CDC vẫn tiếp tục

Backfill là một luồng ghi cạnh tranh với cập nhật mới. Nếu nó đọc hàng cũ rồi ghi sau CDC, có thể khôi phục giá hoặc mô tả lỗi thời.

Ví dụ:

```text
p520: backfill đọc product 101 có giá 12900 minor
p521: CDC cập nhật product 101 thành 13100 minor
sau đó: backfill ghi bản đã đọc → nếu ghi đè toàn hàng, giá lùi lại
```

Các cách kiểm soát tùy kiến trúc:

- Dựng generation mới từ snapshot nhất quán rồi áp dụng CDC đến cùng frontier.
- Dùng protocol incremental snapshot có watermark/collision handling của connector.
- Cập nhật có điều kiện theo phiên bản nguồn đã đọc; nếu state đã đổi thì không ghi đè bằng bản cũ.
- Chỉ cập nhật trường thuộc phạm vi backfill theo quy tắc patch rõ ràng, đồng thời kiểm tra xung đột và bảo toàn phần khác.

“Chỉ điền null” cũng chưa luôn đủ. CDC có thể chủ động đặt null sau lần đọc, hoặc giá trị backfill chỉ hợp lệ tại một phiên bản nguồn. Điều kiện phải dựa trên ý nghĩa nghiệp vụ và version, không chỉ hình thức null.

Khi schema đổi giữa snapshot ban đầu, cần biết connector giữ read view/schema thế nào và có hỗ trợ DDL đồng thời không. Nếu cơ chế không hỗ trợ, dừng/khởi tạo lại theo quy trình có kiểm soát; không ghép các chunk mang ngữ nghĩa khác nhau dưới cùng một schema label.

Thêm một bảng mới vào capture cũng cần nền dữ liệu và schema phù hợp. Chỉ đăng ký schema hoặc bật streaming không tự đưa những hàng cũ chưa từng thay đổi tới đích.

## 11. Khi gặp schema chưa biết, chặn đúng tầng

Một lỗi schema có thể xuất hiện ở những vị trí khác nhau:

| Tầng lỗi | Ví dụ | Điều có thể tiếp tục |
|---|---|---|
| Connector giải mã log nguồn | Không phục dựng được bố cục bảng | Có thể phải dừng capture; không giả định đã lấy được row event |
| Consumer giải mã thông điệp | Schema ID chưa phân giải được | Có thể lưu raw bytes bền vững nếu transport/protocol cho phép |
| Chuẩn hóa | Schema đã đọc được nhưng chưa có mapping | Giữ raw event và dừng áp dụng phần phụ thuộc |
| Sink | Thiếu cột hoặc kiểu đích không nhận giá trị | Giữ trạng thái chưa công bố, chuẩn bị migration và replay |
| Downstream | Mô hình còn đọc cột bị bỏ | Chặn phát hành sản phẩm bị ảnh hưởng hoặc giữ hợp đồng chuyển tiếp |

Không dùng chung một hành vi “bỏ qua lỗi rồi tiếp tục” cho mọi tầng.

Giả sử sự kiện 502 mang s2 chưa được adapter hỗ trợ. Hệ thống đã lưu bền các raw event tới 505, nhưng trạng thái đích mới được công nhận tới 500:

```json
{
  "source_id": "catalog-prod.public.products",
  "source_epoch": "epoch-e1",
  "captured_through": "p505",
  "applied_through": "p500",
  "published_through": "p500",
  "blocked_event": "t502:1",
  "reason": "UNKNOWN_VALUE_SCHEMA"
}
```

Đây là trạng thái hợp lệ của pipeline đang bị chặn, nếu phần raw đã lưu thực sự đủ và bền. Nó không phải bằng chứng đích đã đồng bộ tới 505.

### Quarantine không phải xác nhận đã áp dụng

Nơi cách ly nên giữ đủ thông tin để khôi phục:

- Raw payload/key hoặc tham chiếu artifact bất biến.
- Wire schema ID/definition có thể phân giải.
- Source schema nếu đã biết, vị trí và source epoch.
- Operation, transaction/event ID và partition/offset cần thiết.
- Mã lỗi, phiên bản connector/decoder/mapping.
- Trạng thái replay và liên kết kết quả sửa lỗi.

Nếu chỉ giữ một thông báo “không có cột currency”, có thể không còn dữ liệu để replay sau khi nguồn/journal hết thời hạn giữ.

Ghi event vào quarantine không làm state đích phản ánh event đó. Không nâng applied frontier qua một event chưa xử lý mà vẫn tuyên bố bản sao đầy đủ. Nếu pipeline tiếp tục xử lý các phạm vi độc lập, phải quản lý frontier theo đúng phạm vi và không công bố một mốc toàn cục giả.

Transaction có nhiều sự kiện cũng cần được xét nguyên vẹn theo hợp đồng. Nếu một event trong transaction lỗi schema, không công bố những phần khác như một trạng thái transaction hoàn chỉnh khi người đọc được hứa tính nguyên tử.

### Trình tự xử lý sự cố

1. Xác định lớp lỗi và mốc cuối còn đáng tin.
2. Bảo toàn raw data, schema/history, journal và trạng thái đích.
3. Xác minh nguồn đã đổi gì, ở phiên bản/vị trí nào và có nằm trong migration đã lên kế hoạch không.
4. Chuẩn bị schema đích, mapping và fixture cho thay đổi.
5. Chạy replay trên output thử hoặc phần staging theo cùng ranh giới.
6. Đối soát khóa, giá trị, delete và các bất biến.
7. Tiếp tục từ checkpoint đã xác nhận, theo dõi backlog và công bố đúng frontier.

Không reset offset hoặc xóa lịch sử schema như một cách sửa chung. Nếu metadata lịch sử không còn, schema hiện tại có thể không đủ để giải mã đoạn log cũ. Quy trình khôi phục phải dựa trên khả năng thực tế của nguồn/connector và bằng chứng còn giữ được.

## 12. Thay đổi khóa và delete cần kế hoạch riêng

Khóa không chỉ là một cột dữ liệu; nó xác định hàng đích nào được update/delete và có thể quyết định routing của event.

Các thay đổi cần kiểm tra gồm:

- Đổi kiểu khóa từ integer sang string.
- Chuyển khóa một cột sang khóa ghép.
- Đổi cách chuẩn hóa chữ hoa/thường hoặc số 0 đầu.
- Đổi giá trị khóa của một hàng.
- Đổi replica identity hoặc cấu hình before-image.
- Đổi tên bảng dẫn tới thay đổi identity/topic/dataset của connector.

Một update khóa có thể cần được chuyển thành xóa khóa cũ và tạo khóa mới, tùy event semantics. Chỉ upsert khóa mới có thể để lại hàng cũ. Cũng cần bảo đảm việc phát lại không khôi phục khóa đã bị loại.

Giữ key schema và value schema riêng. Delete thường không có after-image đầy đủ nhưng vẫn cần khóa có thể giải mã đúng. Nếu schema cũ còn cần để đọc delete đang nằm trong journal, chưa được loại bỏ nó khỏi khả năng replay.

Với nguồn không có khóa ổn định hoặc thiếu before-image cần thiết, không hứa cập nhật/xóa chính xác chỉ bằng cách thêm một ID ngẫu nhiên ở sink. Cần chọn lại đơn vị đồng bộ, cơ chế nhận diện hoặc cách thay thế snapshot theo phạm vi.

Sự kiện null/tombstone ở broker cũng cần được diễn giải theo connector. Không bỏ mất key hoặc xử lý mọi null payload như một hàng dữ liệu có các cột null.

## 13. Schema đích tiến hóa không tự giải quyết mọi mapping

Table format có thể cung cấp cơ chế tiến hóa schema tốt hơn một thư mục file rời, nhưng adapter vẫn cần truyền đúng danh tính và ý nghĩa trường.

Ví dụ Apache Iceberg theo dõi cột bằng ID riêng để tránh nhầm dữ liệu khi đổi tên, xóa hoặc thêm lại cột. Điều đó giúp bảo toàn danh tính cột trong table format; nó không tự suy ra rằng hai cột nguồn tên khác nhau là cùng một trường nghiệp vụ. [Apache Iceberg: Schema evolution and correctness](https://iceberg.apache.org/docs/latest/evolution/#schema-evolution)

Nếu pipeline đọc trực tiếp các file vật lý và bỏ qua metadata của bảng, hoặc tự suy schema từ một file, cần kiểm tra lại những bảo đảm còn hiệu lực. Không coi tên bảng trong catalog và glob toàn thư mục là hai cách đọc luôn tương đương.

Với file Parquet nhiều phiên bản:

- Giữ schema/version và manifest/snapshot xác định tập file.
- Quy định cách đọc cột chưa tồn tại trong file cũ.
- Kiểm tra kiểu có thể hợp nhất và các chuyển đổi có mất mát.
- Không dùng vị trí cột để nối các schema không cùng bố cục.
- Đối chiếu cả dữ liệu cũ và dữ liệu mới qua đường reader thực tế.

Tự động merge schema có thể giúp thêm cột nhưng không xác định được rename, đơn vị hoặc default lịch sử. Nó cũng không làm mọi consumer đang chạy cập nhật schema cache ngay lập tức.

Một stream/job đang chạy có thể giữ schema, query plan hoặc serializer đã biên dịch. Cần kiểm tra cơ chế refresh/restart và checkpoint của engine/connector đang dùng. Đừng suy từ việc một truy vấn ad hoc đọc được cột mới rằng job dài hạn đã xử lý đúng.

### Downstream cần hợp đồng rõ

Trong dbt hoặc SQL, dùng danh sách cột và chuyển đổi có chủ đích cho sản phẩm dữ liệu. `SELECT *` có thể làm cột mới lan tới downstream hoặc thay cấu trúc ngoài dự kiến.

Một model contract ở đích bảo vệ output đã khai báo, nhưng không tự nâng cấp connector, đăng ký wire schema hoặc backfill hàng lịch sử. Phân công rõ nơi chịu trách nhiệm cho từng lớp.

Nếu giữ một view tương thích cho tên cột cũ, ghi thời hạn hỗ trợ và phép chuyển đổi. Đừng dùng một alias để che một thay đổi ngữ nghĩa chưa được thống nhất.

## 14. Kiểm thử qua ranh giới schema

Bộ fixture cần chứng minh cả phiên bản cũ và mới, gồm ca bắt buộc từ chối.

| Ca | Kỳ vọng của ví dụ |
|---|---|
| s1, price_minor=12345 | amount=123.45, currency=USD theo hợp đồng lịch sử |
| s2, cùng giá và currency=USD | Cùng giá trị chuẩn hóa, nguồn gốc currency từ dữ liệu |
| s2, currency=null | Giữ null, không tự thay USD |
| s2 full image thiếu currency | Chặn AFTER_FIELDS_MISMATCH |
| s3, amount_minor=12900 | amount=129.00 |
| Payload s1 bị gán s3 | Chặn, không đoán rename |
| value_schema_id chưa biết | Chặn UNKNOWN_VALUE_SCHEMA |
| s3 chứa cả hai tên cột tiền | Chặn theo schema s3 của ví dụ |
| amount_minor vượt precision đích | Chặn, không làm tròn hoặc đổi sang float |
| Delete với key schema đúng | Chuẩn hóa DELETE mà không cần after-image |
| Key schema chưa biết | Chặn, không đoán khóa |
| Update dạng patch | Chặn FULL_AFTER_IMAGE_REQUIRED trong bộ chuẩn hóa này |
| Replay s1 sau khi s3 đã triển khai | Mapping vẫn đúng s1; sink không cho event cũ làm lùi state |

Nên thử giá trị null, 0, biên precision và trường lạ. Với decimal/timestamp, kiểm tra cả biểu diễn trên dây và kiểu ở đích; không chỉ so chuỗi in ra.

### Kiểm thử cả giao thức, không chỉ hàm mapping

Các bài kiểm tra tích hợp cần đặt lỗi ở những điểm quan trọng:

- Consumer mới triển khai trước khi nguồn đổi schema.
- Nguồn đổi schema nhưng một consumer cũ còn chạy.
- Dữ liệu mới tới trước thông báo DDL ở một kênh khác.
- Crash sau migration sink nhưng trước ghi metadata điều khiển.
- Crash sau ghi hàng nhưng trước checkpoint.
- Snapshot hoặc backfill đang chạy khi schema đổi.
- Event cũ phát lại cùng delete sau nhiều lần đổi schema.
- Registry/schema history tạm thời không truy cập được.
- Backlog tích lũy trong lúc apply bị chặn.

Đối chiếu state tại cùng một source frontier hoặc dựng lại từ cùng input range. So với nguồn hiện tại đang tiếp tục thay đổi có thể tạo chênh lệch giả.

### Thay đổi thứ tự nhận không được thay schema gắn với event

Nếu event s1 đến sau event s3, cả hai phải được giải mã bằng schema riêng. Sink vẫn cần version/order guard để tránh ghi đè sai.

Nếu DDL và row event đi ở các topic/kênh khác nhau, thứ tự đến theo đồng hồ không đủ đảm bảo row đã có schema cần thiết. Có thể cần resolver theo schema ID, barrier theo nguồn hoặc tạm giữ event cho tới khi metadata phù hợp có mặt.

## 15. Quan sát thay đổi và khả năng phục hồi

Những chỉ số hữu ích gồm:

| Nhóm | Số đo hoặc bằng chứng |
|---|---|
| Thay đổi schema | Version/fingerprint mới, loại diff, migration ID |
| Giải mã | Schema ID chưa biết, lỗi decoder, thời gian resolver |
| Chuẩn hóa | Mapping chưa hỗ trợ, overflow, giá trị enum/currency lạ |
| Trạng thái đích | Migration đã áp dụng, commit reference, schema đang hoạt động |
| Backfill | Phạm vi đã xong, hàng còn thiếu, xung đột phiên bản |
| Tiến độ | Captured/applied/published frontier và tuổi backlog |
| Quarantine | Số event theo lỗi, event đầu bị chặn, khả năng replay |
| Downstream | Model/app bị ảnh hưởng, hợp đồng đang hỗ trợ |

Một fingerprint mới cho biết cấu trúc thay đổi, không tự cho biết thay đổi có an toàn về ý nghĩa. Cần phân loại bằng quy tắc và sự xác nhận của chủ sở hữu nguồn.

Schema metadata cũng có thể tiết lộ thông tin nhạy cảm qua tên cột, default hoặc nội dung DDL. Lưu và phân quyền theo nhu cầu vận hành; không đổ dữ liệu thật hoặc bí mật kết nối vào mọi log lỗi.

Thời gian giữ schema, mapping, raw event và checkpoint phải phối hợp. Giữ raw event ba tháng nhưng xóa schema sau một tuần làm khả năng replay không đầy đủ. Giữ schema mà đã mất raw event cũng không phục hồi được các thay đổi đã mất.

### Rollback sau khi dữ liệu mới đã tồn tại

Rollback code không nhất thiết đảo ngược schema hoặc dữ liệu đã ghi. Consumer cũ có thể không đọc được giá trị mới, kiểu mới hoặc các file được tạo sau migration.

Một kế hoạch khôi phục cần nói rõ:

- Phiên bản reader nào có thể đọc dữ liệu hiện đang tồn tại.
- Có giữ cột/view chuyển tiếp hay generation trước không.
- Cột mới có dữ liệu không thể chuyển ngược không mất mát không.
- Checkpoint nào khớp với từng generation.
- Dữ liệu mới tiếp tục được giữ ở đâu trong lúc phục hồi.

Với nhiều thay đổi, sửa tiến theo hợp đồng đã mở rộng có thể phù hợp hơn đảo DDL. Lựa chọn phải dựa vào dữ liệu thực tế và bằng chứng, không chỉ khả năng chạy lại file migration.

## 16. Bài tập thực hành

### Bài 1 — Đánh giá thay đổi theo lớp

Nguồn thêm `currency TEXT NULL`. Adapter đọc JSON có thể chấp nhận trường lạ, nhưng sink cố định schema và model downstream dùng `SELECT *`.

Hãy nêu rủi ro ở từng lớp và thứ tự chuẩn bị trước khi nguồn phát event mới. Vì sao chỉ kiểm tra parser đọc được JSON chưa đủ?

### Bài 2 — Replay qua ba phiên bản

Dùng s1–s3 của tình huống. Nêu kết quả chuẩn hóa của:

1. s1: product 101, price_minor=12345, description=\"Cà phê\".
2. s2: cùng giá trị nhưng currency=null.
3. s3: product 101, amount_minor=12900, currency=\"USD\".
4. Payload s1 nhưng bị gán value_schema_id=s3.

Nếu input 1 được nhận sau input 3, cần điều kiện gì ngoài mapping để state không quay về giá cũ?

### Bài 3 — Default và hàng cũ

Nguồn thêm cột bắt buộc có default, nhưng không tạo row event cho mọi hàng cũ. Đội vận hành đã thêm cột ở đích và cho rằng đồng bộ sẽ tự hoàn tất.

Hãy chỉ ra điều còn thiếu, các chỉ số cần đối soát và cách giữ CDC trong lúc backfill để không làm lùi trạng thái mới.

### Bài 4 — Schema chưa biết và checkpoint

Raw journal đã lưu đủ tới p505. Apply bị chặn ở event s2 tại p502; mốc công nhận cuối là p500. Một kỹ sư đề nghị gửi p505 làm applied checkpoint vì dữ liệu đã nằm trong quarantine.

Hãy phân biệt capture, apply, publication và đề xuất quy trình phục hồi. Nếu connector chưa giải mã được log nguồn thì có được khẳng định raw journal đã có đủ row event đến p505 không?

### Bài 5 — Rename hay đổi đơn vị?

Nguồn muốn chuyển `price_minor BIGINT` sang `price_amount DECIMAL(...,2)`. Giá 12345 đơn vị nhỏ tương ứng 123,45 đơn vị chính. Trong giai đoạn chuyển tiếp, có thể có cả hai cột.

Thiết kế các pha triển khai, quy tắc kiểm tra khi cả hai có mặt và cách giữ replay dữ liệu cũ. Nêu một lỗi mà kiểm tra kiểu đơn thuần có thể bỏ sót.

### Bài 6 — Khóa và delete

Nguồn đổi khóa từ `product_id` sang `(tenant_id, product_id)`. Journal vẫn có delete theo key schema cũ và state đích đang dùng product_id.

Nêu thông tin cần xác định trước khi tiếp tục apply. Vì sao chỉ thêm tenant_id nullable vào sink chưa giải quyết toàn bộ việc đồng bộ?

## 17. Gợi ý tự đối chiếu

### Bài 1

Parser chấp nhận trường mới chỉ giải quyết một lớp. Sink cần kiểu/nullability và đường ghi tương thích; downstream cần xác định có đưa currency vào output không và các query cũ còn đáp ứng hợp đồng không.

Chuẩn bị schema đích và adapter/consumer hỗ trợ dữ liệu cũ–mới, kiểm thử fixture, triển khai nguồn theo ranh giới được theo dõi, quan sát/backfill nếu cần rồi chuyển consumer. Không để việc `SELECT *` tự quyết định thay đổi sản phẩm dữ liệu.

### Bài 2

Input 1 cho amount 123.45, currency USD với nguồn gốc hợp đồng s1. Input 2 cho cùng amount nhưng currency null. Input 3 cho amount 129.00 và USD. Input 4 bị chặn vì cấu trúc after-image không khớp s3.

Mapping đúng không ngăn event cũ ghi đè event mới. Sink cần áp dụng theo thứ tự/phiên bản nguồn, xử lý replay an toàn và gắn checkpoint với state đã commit. Không dùng thời gian nhận làm thứ tự nghiệp vụ.

### Bài 3

Cần xác định dữ liệu lịch sử ở đích sẽ nhận giá trị qua backfill, mapping hay view nào; thêm cột chưa điền giá trị cho hàng đang tồn tại.

Đối soát phạm vi khóa, số hàng, số null, miền giá trị và sự thống nhất với nguồn tại cut phù hợp. Backfill cần snapshot/watermark hoặc cập nhật có điều kiện theo version, giữ raw CDC và không cho bản đọc cũ ghi đè cập nhật mới.

Không giả định default của nguồn tự tạo một event tương ứng cho mọi hàng cũ.

### Bài 4

p505 là captured frontier nếu raw journal thật sự có tiền tố đủ và bền. Applied/published frontier vẫn chỉ ở mốc đã công nhận, không được nâng qua event chưa xử lý chỉ vì có bản sao trong quarantine.

Khôi phục schema/mapping và schema đích, replay đoạn bị chặn trong môi trường hoặc staging phù hợp, đối soát rồi tiến checkpoint theo commit thực tế. Theo dõi backlog và giữ dữ liệu còn cần trong quá trình này.

Nếu lỗi nằm ở connector giải mã log, có thể capture chưa tạo được row event. Phải kiểm tra bằng chứng ở từng tầng; không suy khả năng giữ raw ở consumer thành khả năng capture chưa từng thành công.

### Bài 5

Đây là thay đổi biểu diễn và đơn vị. Mở rộng sink/adapter trước, thêm cột mới hoặc đường ghi chuyển tiếp, dual-write theo quy tắc, backfill có version guard, chuyển consumer rồi mới bỏ đường cũ sau khi hết phụ thuộc.

Khi cả hai có mặt, kiểm tra tương đương chính xác `price_amount = price_minor / 100` bằng integer/decimal, không qua float và không tự chọn một giá trị khi khác nhau. Sự kiện cũ vẫn được đọc bằng schema và mapping cũ hoặc chuyển sang canonical bằng adapter đã phiên bản hóa.

Một trường integer cùng tên có thể giữ kiểu nhưng đổi ý nghĩa đơn vị. Kiểm tra kiểu sẽ không phát hiện phép chia/nhân 100 bị áp dụng sai.

### Bài 6

Cần biết tenant của hàng cũ lấy từ đâu, product_id có còn duy nhất toàn cục không, event đổi khóa được phát thế nào, key schema nào gắn với từng delete và cách loại state dưới khóa cũ.

Thêm cột nullable không xác định được danh tính mới, routing, backfill tenant hoặc việc xóa đúng hàng. Có thể cần generation/migration khóa riêng và mapping lịch sử. Nếu không đủ thông tin để phân giải delete cũ, phải chặn phần áp dụng liên quan thay vì đoán tenant.
