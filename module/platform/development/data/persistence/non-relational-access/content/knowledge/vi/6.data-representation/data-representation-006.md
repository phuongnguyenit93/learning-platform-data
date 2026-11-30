# Enum, mã danh mục và xử lý giá trị chưa nhận diện

## 1. Vấn đề của enum trong hệ thống lưu trữ nhiều phiên bản

Trong Java, `enum` giúp mô tả một tập giá trị đã biết tại thời điểm biên dịch. Ví dụ đơn vận chuyển có các trạng thái `CREATED`, `IN_TRANSIT`, `DELIVERED` và `CANCELLED`. Nhưng dữ liệu trong MongoDB, Redis, Cassandra, Neo4j hoặc sự kiện giữa các dịch vụ có thể tồn tại lâu hơn một phiên bản Java đang đọc nó. Dịch vụ mới có thể ghi thêm trạng thái `RETURNING` trong khi một instance cũ vẫn chưa được nâng cấp.

Đoạn mã dưới đây sẽ ném `IllegalArgumentException` nếu dữ liệu chứa một tên hằng Java chưa được khai báo:

```java
enum ShipmentStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

ShipmentStatus status = ShipmentStatus.valueOf(rawStatus);
```

Vấn đề không phải `enum` luôn sai. Vấn đề là giả định **mọi giá trị từng được ghi đều đã có trong mã Java hiện tại**. Điều này dễ sai khi các dịch vụ phát hành độc lập, nhiều phiên bản cùng chạy, sự kiện được replay, cache giữ dữ liệu từ phiên bản mới hoặc bản ghi lịch sử dùng mã cũ.

Bài thuộc chương **Biểu diễn dữ liệu** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Ta tìm cách thiết kế mã danh mục và ánh xạ qua Java driver khi truy cập document, key-value, wide-column và graph; bảo toàn dữ liệu khi có phiên bản chưa biết, đồng thời không làm sai logic đọc/ghi, giao dịch, nhất quán hoặc kiểm soát lỗi.

Sau bài này, bạn sẽ có thể thiết kế mã lưu trữ ổn định, xác định khi nào nên dùng enum hoặc bảng danh mục, phân biệt mã lạ với trường thiếu và dữ liệu sai kiểu, giữ nguyên mã không nhận diện khi round-trip, lên kế hoạch rollout phiên bản và kiểm thử các đường dữ liệu thực tế.

## 2. Phân biệt mã lưu trữ, enum trong Java và nhãn hiển thị

Ba giá trị sau phục vụ ba mục đích:

| Lớp | Ví dụ | Mục đích |
| --- | --- | --- |
| Mã dữ liệu (*wire/storage code*) | `in_transit` | Giá trị ổn định trên API, DB và sự kiện |
| Hằng Java | `ShipmentStatus.IN_TRANSIT` | Kiểm soát kiểu và rẽ nhánh logic đã biết |
| Nhãn hiển thị | “Đang vận chuyển” | Trình bày theo ngôn ngữ, có thể thay đổi |

Tên hiển thị không nên là giá trị lưu trong DB: chỉ đổi cách dịch “Đang giao” sang “Đang vận chuyển” sẽ không cần migration dữ liệu. Tên hằng Java cũng không nên mặc định là hợp đồng dữ liệu. Nếu refactor `IN_TRANSIT` thành `ON_THE_WAY`, `Enum.name()` sẽ đổi theo; dữ liệu cũ và consumer khác có thể không hiểu.

Hãy quy định mã ổn định tường minh:

```java
enum ShipmentStatus {
    CREATED("created"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered"),
    CANCELLED("cancelled");

    private final String code;

    ShipmentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Khi đổi tên hằng Java mà ý nghĩa không đổi, mã `in_transit` có thể giữ nguyên. Ngược lại, **đổi ý nghĩa một mã đã phát hành** là thay đổi hợp đồng dữ liệu, cần đánh giá ảnh hưởng đến các consumer đã lưu hoặc hiểu mã ấy.

Một hợp đồng mã danh mục nên công bố: tên loại danh mục, kiểu dữ liệu trên wire, tập ký tự và quy tắc đặt tên, phạm vi duy nhất, người có quyền bổ sung mã, thời điểm có hiệu lực, chính sách ngừng dùng mã và cách xử lý khi chưa hiểu một giá trị.

Không lưu `Enum.ordinal()`: vị trí hằng có thể thay đổi khi thêm, xóa hoặc sắp xếp code. Mã số vẫn có thể phù hợp khi **giá trị số được quy định độc lập và cố định trong giao thức**, nhưng không dùng vị trí trong Java enum thay cho quy ước đó. Với mã chuỗi, lưu ý `"01"` khác `"1"` và khác số nguyên `1`.

### 2.1. Không chuẩn hóa ngầm dữ liệu đã lưu

Ở biên nhập liệu, bạn có thể quy định mã mới chỉ gồm chữ thường ASCII và dấu gạch dưới. Nhưng ở biên đọc dữ liệu lịch sử, việc tự ý `trim()`, đổi chữ hoa thành thường hoặc bỏ dấu có thể che một lỗi dữ liệu hoặc làm mất chuỗi cần đối soát.

Nếu cần hỗ trợ một mã cũ, hãy dùng **alias có khai báo** theo hợp đồng. Chẳng hạn, `on_route` chỉ được ánh xạ sang `in_transit` nếu đội nghiệp vụ xác nhận hai mã thực sự cùng nghĩa. Đừng tự đoán ý nghĩa từ cách viết giống nhau.

## 3. Enum đóng hay danh mục quản lý bằng dữ liệu?

Không phải mọi danh mục đều nên đưa vào Java enum.

| Tiêu chí | Enum đóng | Danh mục dữ liệu |
| --- | --- | --- |
| Người bổ sung giá trị | Nhóm phát triển qua phiên bản phần mềm | Quản trị viên, hệ thống cấu hình hoặc bên cung cấp danh mục |
| Tần suất thay đổi | Thấp, thường gắn logic nghiệp vụ | Có thể thường xuyên theo thị trường, tenant hoặc sản phẩm |
| Quy tắc áp dụng | Nhiều quy tắc rẽ nhánh có thể biết lúc biên dịch | Thường cần metadata/quy tắc riêng để không hardcode |
| Triển khai | Thêm mã có thể yêu cầu cập nhật consumer | Dữ liệu thay đổi không nhất thiết cần triển khai code |
| Rủi ro chủ yếu | Service cũ không hiểu enum mới | Cache/danh mục tham chiếu trễ, phiên bản danh mục lệch nhau |

Trạng thái quy trình với các chuyển trạng thái được định nghĩa rõ thường phù hợp enum. Ngược lại, ngành hàng, mã khu vực do doanh nghiệp quản lý, loại gói vận chuyển do đối tác thêm liên tục thường phù hợp danh mục dữ liệu có nguồn có thẩm quyền.

Có thể kết hợp: `ShipmentStatus` là enum đóng, còn `CarrierServiceCode` là chuỗi được xác thực bằng catalogue quản trị. Việc chọn MongoDB, Redis, Cassandra hay Neo4j không quyết định enum đóng hay mở; **quyền thay đổi giá trị và nhu cầu nghiệp vụ** mới là yếu tố chính.

## 4. Phân biệt không biết, không có và sai định dạng

Khi lấy một mã từ JSON, BSON, CQL hoặc Redis Hash, cần nhận diện các trường hợp khác nhau:

| Dữ liệu đầu vào | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| `"status_code": "in_transit"` | Đã biết | Phiên bản Java có hỗ trợ mã và ý nghĩa |
| `"status_code": "returning"` | Chưa nhận diện | Chuỗi hợp lệ theo hợp đồng nhưng phiên bản này chưa biết |
| Không có trường `status_code` | Thiếu | Schema cũ, projection không đầy đủ hoặc lỗi ghi |
| `"status_code": null` | Null tường minh | Trường có mặt nhưng không mang giá trị |
| `"status_code": 42` | Sai kiểu | Dữ liệu vi phạm hợp đồng kiểu |
| `"status_code": ""` | Sai định dạng | Chuỗi rỗng, thường không hợp lệ theo quy ước mã |

Giá trị **chưa nhận diện** vẫn có thể là dữ liệu hợp lệ từ phiên bản mới. Dữ liệu **sai kiểu** có thể là lỗi schema cần cảnh báo. Trường thiếu có thể là bản ghi trước migration, còn null có thể mang ý nghĩa riêng nếu hợp đồng cho phép.

Nếu dùng `Optional<ShipmentStatus>` để chứa mọi trường hợp, bạn sẽ khó phân biệt “mã mới”, “không có dữ liệu” và “không hợp lệ”. Hãy kiểm tra presence/null/type **trước** khi ánh xạ sang kiểu domain. Trường bắt buộc bị thiếu có thể được giải quyết bằng migration hoặc thông báo lỗi, nhưng không nên âm thầm trở thành trạng thái `CANCELLED` hay `DELIVERED`.

### 4.1. Chính sách ứng dụng khác nhau cho cùng mã lạ

| Use case | Khi gặp `returning` mà phiên bản chưa biết | Chính sách phù hợp |
| --- | --- | --- |
| Trang hiển thị lịch sử | Chưa có nhãn UI tương ứng | Hiển thị “Trạng thái mới” hoặc nhãn trung tính; giữ raw code |
| Chỉnh sửa ghi chú | Không cần hiểu trạng thái | Chỉ cập nhật ghi chú, bảo tồn trạng thái gốc |
| Xác định quyền hoàn tiền | Không biết ý nghĩa của trạng thái | Không tự cho phép; yêu cầu xử lý bởi phiên bản đủ thông tin |
| Chuyển trạng thái | Không biết đường chuyển hợp lệ | Từ chối hoặc chuyển cho service hỗ trợ mã mới |
| Báo cáo thống kê | Chưa thể phân nhóm chính xác | Có nhóm mã khác và khả năng đối soát; không tự tính là đã giao |
| API tạo dữ liệu mới | Client yêu cầu mã chưa hỗ trợ | Từ chối có kiểm soát, trừ khi hợp đồng API cho phép mã mở |

**Có thể đọc và bảo tồn** không đồng nghĩa với **được phép tạo quyết định nghiệp vụ trên dữ liệu chưa hiểu**. Với thanh toán, phân quyền, lưu trữ nhạy cảm hoặc khóa tài khoản, một trạng thái mới chưa được hiểu cần dẫn tới quyết định an toàn.

## 5. Mô hình Java bảo toàn giá trị chưa nhận diện

Có thể dùng interface đóng theo kiểu dữ liệu Java 17 để tách enum đã biết khỏi giá trị hợp lệ chưa nhận diện:

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

sealed interface ObservedShipmentStatus
    permits ShipmentStatus, UnrecognizedShipmentStatus {
    String code();
}

enum ShipmentStatus implements ObservedShipmentStatus {
    CREATED("created"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered"),
    CANCELLED("cancelled");

    private final String code;

    ShipmentStatus(String code) {
        this.code = code;
    }

    @Override public String code() {
        return code;
    }
}

record UnrecognizedShipmentStatus(String code)
    implements ObservedShipmentStatus {

    UnrecognizedShipmentStatus {
        Objects.requireNonNull(code, "status code");
        if (code.isBlank()) {
            throw new IllegalArgumentException("blank status code");
        }
    }
}

final class ShipmentStatusCodec {
    private ShipmentStatusCodec() {}

    private static final Map<String, ShipmentStatus> KNOWN =
        Arrays.stream(ShipmentStatus.values()).collect(
            Collectors.toUnmodifiableMap(
                ShipmentStatus::code, Function.identity()));

    static ObservedShipmentStatus readRequired(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("missing or blank status code");
        }

        ShipmentStatus known = KNOWN.get(raw);
        return known != null ? known : new UnrecognizedShipmentStatus(raw);
    }

    // Bảo tồn mã đã quan sát được; không dùng để tự tạo trạng thái mới.
    static String writeObserved(ObservedShipmentStatus status) {
        return Objects.requireNonNull(status, "status").code();
    }

    // Khi hệ thống chủ động quyết định trạng thái mới,
    // chỉ chấp nhận enum mà phiên bản này thật sự hiểu.
    static String writeNewDecision(ShipmentStatus status) {
        return Objects.requireNonNull(status, "status").code();
    }

    static boolean mayRefund(ObservedShipmentStatus status) {
        return status == ShipmentStatus.CANCELLED;
    }
}
```

Ví dụ:

```java
ObservedShipmentStatus known =
    ShipmentStatusCodec.readRequired("in_transit");
ObservedShipmentStatus future =
    ShipmentStatusCodec.readRequired("returning");

System.out.println(known == ShipmentStatus.IN_TRANSIT); // true
System.out.println(future instanceof UnrecognizedShipmentStatus); // true
System.out.println(ShipmentStatusCodec.writeObserved(future)); // returning
System.out.println(ShipmentStatusCodec.mayRefund(future)); // false
```

Mẫu trên áp dụng cho **mã chưa biết có biểu diễn hợp lệ**. Trước khi gọi codec, tầng giải mã cần kiểm tra dữ liệu có phải string, độ dài tối đa, tập ký tự và sự hiện diện của trường; việc đọc `null` hoặc một document lồng vào trường trạng thái phải được xử lý riêng.

Có hai đường ghi với ý nghĩa khác nhau: `writeObserved` bảo tồn giá trị đến từ dữ liệu đã đọc, còn `writeNewDecision` chỉ cho phiên bản Java hiện tại tự phát sinh mã nó hiểu. Tránh biến khả năng giữ lại unknown thành quyền cho phép client tạo mã tùy ý.

### 5.1. Vì sao một hằng UNKNOWN thường chưa đủ?

Cách làm phổ biến:

```java
enum ShipmentStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED, UNKNOWN
}

static ShipmentStatus parse(String raw) {
    try {
        return ShipmentStatus.valueOf(raw);
    } catch (IllegalArgumentException ex) {
        return ShipmentStatus.UNKNOWN;
    }
}
```

Đoạn này vừa dựa vào tên hằng Java vừa làm mất chuỗi gốc. Nếu document chứa `returning`, service cũ có thể đọc thành `UNKNOWN` rồi lưu toàn bộ document với `status_code = "UNKNOWN"`. Khi dịch vụ mới có hỗ trợ `returning` được triển khai, dữ liệu thật đã biến mất.

Một nhãn “Không xác định” có thể dùng trong UI hoặc nhóm thống kê, **miễn là giá trị nguyên gốc vẫn được bảo tồn** ở model hoặc nguồn dữ liệu. Ngoài ra, đoạn ví dụ không phân biệt `null`, thiếu trường và sai kiểu.

### 5.2. Không cấp quyền dựa trên phủ định của một trạng thái

Ví dụ nguy hiểm:

```java
// Sai nếu có trạng thái mới "pending_review":
boolean canSignIn = !"suspended".equals(rawAccountStatus);
```

Nếu phiên bản mới sinh `pending_review`, đoạn mã cũ sẽ cho đăng nhập dù chính sách chưa quyết định như vậy. Với hành động nhạy cảm, nên **chỉ rõ các trạng thái cho phép**:

```java
boolean canSignIn = "active".equals(rawAccountStatus);
```

Đây chỉ là minh họa một điều kiện; chính sách thực tế còn cần nhiều yếu tố khác. Nguyên tắc là trạng thái chưa hiểu không tự động được phép vì nó khác mã bị cấm.

## 6. Giải mã ở ranh giới JSON, BSON, driver và sự kiện

Dữ liệu có thể đến từ HTTP JSON, Kafka/event stream, MongoDB document, Redis Hash, Cassandra row hoặc Neo4j record:

```mermaid
flowchart LR
    J[JSON / HTTP] --> D[Validate presence, type, format]
    E[Events] --> D
    B[(NoSQL storage)] --> D
    D --> K[Known enum]
    D --> U[Unrecognized + raw code]
    D --> X[Missing / null / malformed]
    K --> P[Business policy]
    U --> P
    X --> V[Migration or validation error]
    P --> W[Display or safe operation]
```

Tầng giải mã nên kiểm tra theo thứ tự:

1. Trường có mặt hay không, với quy tắc cho dữ liệu cũ.
2. Null tường minh có được cho phép không.
3. Kiểu vật lý có đúng string (hoặc kiểu đã định) không.
4. Mã có vượt chiều dài tối đa hoặc vi phạm cú pháp không.
5. Nếu định dạng hợp lệ, mã đã được phiên bản hiện tại nhận diện chưa.
6. Chính sách cho use case xử lý kết quả known hoặc unknown.

Một số cấu hình deserialize enum của Jackson có thể chuyển giá trị lạ thành `null` hoặc một hằng mặc định, nhưng điều đó **không tự bảo đảm round-trip giữ nguyên mã gốc**. Nếu cần tính tương thích tiến, dùng DTO chứa raw string hoặc custom deserializer lưu chuỗi gốc rồi gọi codec của ứng dụng.

Ví dụ DTO tách dữ liệu truyền từ domain:

```java
record ShipmentWireDto(
    String shipmentId, String statusCode, long version) {}

record ShipmentView(
    String shipmentId,
    ObservedShipmentStatus status,
    long version) {}

final class ShipmentMapper {
    static ShipmentView toView(ShipmentWireDto dto) {
        return new ShipmentView(
            dto.shipmentId(),
            ShipmentStatusCodec.readRequired(dto.statusCode()),
            dto.version());
    }
}
```

Bản thân record có trường `String` không phân biệt một JSON không có field với JSON field có giá trị null nếu tầng deserialize đã hợp nhất chúng. Nếu hợp đồng cần phân biệt, hãy dùng cơ chế presence phù hợp ở biên JSON trước khi tạo record.

Trong consumer sự kiện, mã mới có thể được bỏ qua về mặt nghiệp vụ nếu sự kiện không cần trạng thái để thực hiện hành động, nhưng vẫn phải bảo tồn/ghi nhận theo hợp đồng. Nếu consumer dùng trạng thái để trừ tiền, cấp quyền hoặc xóa dữ liệu, nó phải từ chối có kiểm soát hoặc đưa vào luồng xử lý ngoại lệ khi chưa hiểu mã.

## 7. Biểu diễn mã trong các loại NoSQL

| Kho | Biểu diễn cơ bản | Điều cần kiểm chứng |
| --- | --- | --- |
| **MongoDB** | Field BSON string `status_code` | Index theo query, schema document cũ, full replacement làm mất mã lạ |
| **Redis** | String, Hash field hoặc JSON payload chứa mã ổn định | Cache nhiều phiên bản, TTL/eviction, độ mới so với nguồn gốc |
| **Cassandra** | Cột `text` với schema phù hợp partition/clustering | Truy vấn theo partition, mã mới không làm hỏng ánh xạ Java |
| **Neo4j** | Property string như `s.status_code` | Property index, điều kiện lọc, giữ property khi update không liên quan |

### 7.1. MongoDB và nguy cơ ghi đè document

Ví dụ document (JSON minh họa):

```json
{
  "_id": "shipment-101",
  "status_code": "returning",
  "version": 8,
  "note": "Khách yêu cầu giao buổi chiều"
}
```

Nếu phiên bản Java cũ không biết `returning` mà chỉ cần đổi `note`, nên cập nhật riêng trường này:

```javascript
db.shipments.updateOne(
  { _id: "shipment-101", version: 8 },
  {
    $set: { note: "Chuyển lịch giao" },
    $inc: { version: 1 }
  }
);
```

Kiểm tra `matchedCount` để nhận biết xung đột. Đây là ví dụ cập nhật có điều kiện theo phiên bản, **không tự động bảo đảm giao dịch nhiều document**.

Nếu nghiệp vụ cần lọc theo trạng thái, có thể xây dựng chỉ mục sau khi nghiên cứu truy vấn:

```javascript
db.shipments.createIndex({ status_code: 1, updated_at: -1 });

db.shipments.find({ status_code: "in_transit" })
  .sort({ updated_at: -1 })
  .limit(20);
```

Trường enum thường có ít giá trị, nên index trên trạng thái đơn lẻ có thể có độ chọn lọc thấp; kiểm tra kế hoạch bằng `explain` với dữ liệu đại diện. Không dùng nhãn dịch như “Đang vận chuyển” làm khóa lọc.

### 7.2. Redis: cache miss khác trạng thái UNKNOWN

Redis có thể giữ payload do phiên bản Java mới ghi, trong khi reader cũ vẫn đang chạy. Reader phải bảo tồn raw code và có chính sách hiển thị an toàn. Nhưng **cache miss, TTL hết hạn hoặc key bị eviction** là vấn đề tồn tại của bản sao, khác hoàn toàn với việc đọc được một mã mới.

Nếu cache key được đặt theo giá trị trạng thái, ví dụ `shipments:in_transit`, mã mới có thể yêu cầu thay đổi cách tổ chức tập key và invalidation. Nếu cache chứa schema mới khó đọc đối với phiên bản cũ, cân nhắc versioned payload/key và thời hạn sống phù hợp.

Không dùng kết quả cache chậm cập nhật làm căn cứ duy nhất cho những thao tác thanh toán/tồn kho yêu cầu trạng thái mới nhất từ nguồn có thẩm quyền.

### 7.3. Cassandra: mã text không thay thế partition key

Ví dụ bảng lịch sử sự kiện:

```sql
CREATE TABLE shipment_events_by_id (
    shipment_id text,
    occurred_at timestamp,
    event_id uuid,
    status_code text,
    PRIMARY KEY ((shipment_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Ở đây truy vấn được thiết kế theo `shipment_id` và thời gian. `status_code` chỉ là cột thường. Không kỳ vọng truy vấn `WHERE status_code = 'returning'` trên toàn bộ dữ liệu hoạt động tốt nếu chưa có mô hình đọc thích hợp. Đưa trạng thái vào partition key chỉ vì nó là enum có thể tạo partition nóng/lớn và khiến thay đổi danh mục tác động mạnh đến phân bố dữ liệu.

Java driver có thể đọc cột `text` chứa mã mới bình thường; việc ném exception thường xuất hiện tại tầng mapping như `Enum.valueOf`, cần xử lý ở đó.

### 7.4. Neo4j: enum là property khi đó là thuộc tính

Ví dụ:

```cypher
CREATE (s:Shipment {
  id: 'shipment-101',
  status_code: 'returning'
});
```

Nếu dùng `status_code` để lọc nhiều lần, có thể đánh giá property index:

```cypher
CREATE INDEX shipment_status IF NOT EXISTS
FOR (s:Shipment) ON (s.status_code);
```



## 8. Bảo toàn mã lạ khi cập nhật dữ liệu

Sự cố thường gặp khi triển khai nhiều phiên bản:

1. Service B mới ghi `status_code = 'returning'` vào bản ghi.
2. Service A cũ chưa biết mã đó, ánh xạ thành `UNKNOWN`.
3. A chỉ muốn sửa ghi chú nhưng lại serialize và replace toàn bộ document.
4. A ghi `status_code = 'unknown'`, làm mất chuỗi gốc.
5. Khi B đọc lại, mã thật `returning` đã biến mất.

Có thể kết hợp các biện pháp:

- Giữ raw code tại kiểu dữ liệu đọc, ví dụ `UnrecognizedShipmentStatus("returning")`.
- Chỉ cập nhật đúng field mà nghiệp vụ cần thay đổi thay vì replace toàn bộ entity.
- Dùng optimistic concurrency với version hoặc điều kiện so khớp để giảm lost update.
- Phân quyền ghi rõ: service cũ không được tự quyết định trạng thái mà nó chưa hiểu.
- Kiểm tra round-trip và cập nhật thực sự qua adapter của từng kho.

Ví dụ kiểm tra codec:

```java
ObservedShipmentStatus state =
    ShipmentStatusCodec.readRequired("returning");

String savedCode = ShipmentStatusCodec.writeObserved(state);
if (!"returning".equals(savedCode)) {
    throw new AssertionError("Lost the original code");
}
```

Bài test này chỉ chứng minh codec giữ được mã; chưa kiểm chứng driver Java và logic update ở MongoDB, Redis, Cassandra hay Neo4j. Cần integration test thực hiện đúng đường đọc–sửa–ghi.

**Bảo tồn mã lạ khác với cho phép thay đổi trạng thái.** Nếu user yêu cầu chuyển từ `returning` sang `delivered` mà service cũ không hiểu đường chuyển ấy, ứng dụng nên từ chối có kiểm soát hoặc chuyển xử lý cho phiên bản phù hợp.

### 8.1. Ghi có điều kiện, giao dịch và timeout

Một use case “đánh dấu giao thành công và hoàn tất thanh toán” có thể phụ thuộc trạng thái hiện tại. Phải bảo vệ cả **quy tắc nghiệp vụ** lẫn **tính đúng đắn khi ghi đồng thời**. Một update nguyên tử vẫn có thể gây sai nghiệp vụ nếu điều kiện trạng thái ban đầu bị diễn giải sai.

- Mô hình nghiệp vụ xác định các chuyển trạng thái được phép.
- Adapter sử dụng update có điều kiện hoặc giao dịch phù hợp với phạm vi bất biến.
- Nếu cập nhật liên quan nhiều kho/dịch vụ, cần nguồn có thẩm quyền và cơ chế phối hợp phù hợp.
- Nếu timeout sau khi gửi ghi, kết quả có thể chưa rõ; retry phải được thiết kế với idempotency key và cơ chế đối soát.

Không xử lý trạng thái lạ bằng cách tự gán giá trị mặc định rồi thực hiện một giao dịch có tác dụng phụ.

## 9. Thay mã, alias và ngừng hỗ trợ

Đổi tên hằng Java từ `IN_TRANSIT` sang `ON_THE_WAY` không nhất thiết là đổi mã lưu trữ. Nếu ý nghĩa không đổi, giữ `code = "in_transit"` là phương án ít rủi ro.

Nếu thực sự cần đổi wire code từ `in_transit` sang `on_route`, cần có kế hoạch tương thích:

1. Xác nhận hai mã có cùng ý nghĩa hay không.
2. Cập nhật consumer để đọc cả mã cũ và mới.
3. Công bố mã mà producer mới sẽ phát và thời điểm bắt đầu.
4. Theo dõi dữ liệu lịch sử, cache, sự kiện replay và client chưa nâng cấp.
5. Backfill có kiểm đếm nếu cần; ngừng mã cũ khi không còn consumer phụ thuộc.

Alias phải được khai báo **tường minh**:

```java
static ObservedShipmentStatus readLegacyAware(String raw) {
    if ("on_route".equals(raw)) {
        return ShipmentStatus.IN_TRANSIT;
    }
    return ShipmentStatusCodec.readRequired(raw);
}
```

Ví dụ chỉ đúng nếu hai mã đã được xác nhận cùng nghĩa. Hơn nữa, ánh xạ như trên có thể không bảo tồn nguyên văn mã `on_route`: nếu round-trip phải giữ mã gốc, dùng model chứa **cả mã thô lẫn ý nghĩa đã giải mã**, hoặc tránh viết lại field trạng thái.

Không bao giờ tái sử dụng một mã cũ cho nghĩa khác. Khi producer và consumer triển khai độc lập, cùng một chuỗi nhưng mang hai ý nghĩa là lỗi giao thức khó truy vết hơn một mã mới chưa được hiểu.

### 9.1. Reader-first rollout

Một lộ trình thường an toàn:

1. Kiểm kê các reader: Java service, mobile app, batch job, dashboard, Redis cache, consumer sự kiện, báo cáo.
2. Triển khai khả năng **đọc mã lạ và giữ nguyên raw code** ở các reader cần tương thích.
3. Bổ sung quy tắc nghiệp vụ chính thức cho mã mới; consumer nào có hành động liên quan phải được nâng cấp.
4. Bật producer phát mã mới bằng rollout có kiểm soát.
5. Giám sát unknown, lỗi mapping, blocked operation và phiên bản consumer.
6. Sau khi tương thích được kiểm chứng, mới migration/backfill và loại mã cũ nếu có yêu cầu.

Không giả định tất cả reader nâng cấp đồng thời. Event có thể được replay sau nhiều tháng; cache còn sống trong thời gian triển khai; ứng dụng khách có thể dùng phiên bản cũ.

## 10. Mã danh mục xuất hiện ở nhiều kho: ai là nguồn có thẩm quyền?

Giả sử trạng thái chính của kiện hàng được lưu tại MongoDB, Redis giữ cache, Cassandra ghi lịch sử sự kiện, Neo4j có projection quan hệ phục vụ phân tích.

```mermaid
flowchart LR
    A[Java command] --> S[(Authoritative store)]
    S --> O[Outbox / change event]
    O --> R[(Redis cache)]
    O --> H[(Cassandra history)]
    O --> G[(Neo4j projection)]
    R --> Q[Read application]
    H --> Q
    G --> Q
```

Đây là **một phương án kiến trúc**, không có nghĩa hệ thống nào cũng cần bốn kho. Nếu dùng bản sao và projection, phải xác định:

- Khi Redis và nguồn chính có giá trị khác nhau, nguồn nào quyết định trạng thái?
- Event mang mã mới đến reader cũ thì reader có bỏ qua, lưu raw code, hay cần chặn xử lý?
- Nếu consumer tạm bỏ qua sự kiện chưa hiểu, có hỗ trợ replay/rebuild sau khi nâng cấp không?
- Làm sao xử lý sự kiện lặp, trễ hoặc sai thứ tự để trạng thái cũ không đè trạng thái mới?
- Có version/sequence/điều kiện ghi nào được dùng để bảo vệ tính nhất quán?

**Mã lạ** và **dữ liệu chậm cập nhật** là hai vấn đề khác nhau. Một bản cache có thể chứa mã đã biết nhưng cũ; một bản ghi mới có thể chứa mã không biết nhưng vẫn là trạng thái hợp lệ mới nhất. Không nên dùng cache bất đồng bộ làm nguồn quyết định hoàn tiền hoặc phân quyền khi nghiệp vụ yêu cầu đọc trạng thái có thẩm quyền.

Với danh mục động, cần cơ chế phân phối và refresh danh mục, phiên bản, TTL và invalidation. Việc không tìm được mã trong một cache danh mục chưa chứng minh rằng mã đó không tồn tại ở nguồn chính.

## 11. Mã lạ trong logic bảo mật và nghiệp vụ nhạy cảm

Một phương án sai phổ biến là dùng phủ định: “Nếu trạng thái không phải suspended thì cho đăng nhập”. Khi xuất hiện mã mới `pending_review`, user có thể được cấp quyền ngoài ý định.

Nên viết chính sách cho phép tường minh và có trường hợp chưa quyết định:

```java
enum AccessDecision {
    ALLOW, DENY, INDETERMINATE
}

static AccessDecision decideLogin(String rawStatus) {
    if ("active".equals(rawStatus)) {
        return AccessDecision.ALLOW;
    }
    if ("suspended".equals(rawStatus)
            || "closed".equals(rawStatus)) {
        return AccessDecision.DENY;
    }
    return AccessDecision.INDETERMINATE;
}
```

Đây là ví dụ về một điều kiện trạng thái, không phải chính sách đăng nhập hoàn chỉnh. Trong hệ thống có yêu cầu fail-closed, `INDETERMINATE` không được biến thành `ALLOW`, nhưng có thể được log/giám sát riêng để biết reader chưa hiểu mã mới.

Áp dụng tương tự cho thanh toán, hoàn tiền, phân loại dữ liệu nhạy cảm, loại phương thức xác thực, retention và quy tắc xóa dữ liệu. **Có thể tiếp tục hiển thị dữ liệu lạ** đồng thời **không cho phép hành động nếu chưa hiểu đúng trạng thái**.

## 12. Lỗi biểu diễn dữ liệu thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Lưu `Enum.ordinal()` | Sắp xếp hoặc thêm hằng làm sai nghĩa mã số | Lưu mã ổn định độc lập thứ tự enum |
| Dùng `Enum.name()` mà không quản lý | Refactor tên Java khiến dữ liệu không tương thích | Khai báo `code()` tường minh |
| Gọi `valueOf` trực tiếp trên dữ liệu ngoài | Mã mới khiến reader lỗi | Decoder có nhánh known/unrecognized/malformed |
| Đổi mã lạ thành `UNKNOWN` rồi ghi lại | Mất thông tin gốc | Bảo tồn raw code, partial update |
| Coi missing/null/malformed giống unknown | Che lỗi schema và migration | Tách presence, null, type và unknown |
| Tự chọn trạng thái mặc định để tránh lỗi | Có thể kích hoạt nghiệp vụ sai | Áp dụng chính sách theo use case, fail-closed khi cần |
| Lưu nhãn tiếng Việt thành khóa | Thay đổi bản dịch làm thay đổi dữ liệu | Mã ổn định, nhãn hiển thị riêng |
| Coi mọi danh mục là enum | Cần deploy code cho từng mã do quản trị viên thêm | Danh mục động có nguồn thẩm quyền |
| Coi mọi mã là string tự do | Không xác thực được ý nghĩa, dữ liệu phân mảnh | Contract và quy trình quản trị mã |
| Gắn raw code vào nhãn metric | Cardinality cao và có thể lộ dữ liệu | Metric nhóm unknown; log có kiểm soát |

Không dùng `ordinal()` làm thứ tự nghiệp vụ, ví dụ “DELIVERED đứng sau IN_TRANSIT nên mọi trạng thái đứng sau đều hoàn tất”. Trạng thái thường là một **state machine có nhánh**, không phải danh sách tăng dần. Khi gặp mã chưa biết, không thể đoán đường chuyển từ vị trí trong enum.

## 13. Quan sát mã chưa nhận diện trong sản xuất

Một bộ đọc tolerant không nên khiến mã lạ bị bỏ qua hoàn toàn. Cần thu thập:

- Số và tỷ lệ giá trị `known`, `unrecognized`, `missing`, `null`, `malformed` theo **loại danh mục**.
- Số hành động nghiệp vụ bị chặn vì không hiểu trạng thái.
- Phiên bản writer và reader liên quan tới thời điểm mã mới xuất hiện.
- Số trường hợp cập nhật bị xung đột hoặc cố viết lại trạng thái chưa biết.
- Số lỗi deserialize và kết quả đối soát từ nguồn có thẩm quyền.

Tránh gắn mọi mã lạ, `shipmentId` hoặc `customerId` lên nhãn metric vì số chiều có thể tăng vô hạn. Khi điều tra, có thể log raw code với giới hạn độ dài, phân quyền, sampling và tránh lộ dữ liệu nhạy cảm. Dashboard chính nên tổng hợp theo các nhóm kết quả hữu hạn.

Nếu unknown tăng ngay sau khi bật mã mới, kiểm tra kế hoạch rollout. Nếu xuất hiện mã không thuộc danh sách thay đổi, cần điều tra nguồn nhập, lệch schema, lỗi serializer hoặc dữ liệu bị sửa ngoài luồng.

## 14. Kiểm thử codec và nhiều phiên bản dịch vụ

Unit test kiểm tra codec nhưng chưa đủ chứng minh adapter NoSQL không làm mất mã. Cần thêm kiểm thử tích hợp và kiểm thử khi consumer cũ đọc dữ liệu của producer mới:

| Kịch bản | Đầu vào | Điều cần xác nhận |
| --- | --- | --- |
| Known | `in_transit` | Trả đúng `ShipmentStatus.IN_TRANSIT` |
| Unknown hợp lệ | `returning` | Giữ nguyên raw code |
| Round-trip | Đọc, serialize `returning` | Chuỗi gốc không đổi |
| Missing | Không có field | Xử lý theo hợp đồng, không tự chọn một trạng thái |
| Null | Field có null | Xử lý null riêng |
| Malformed | Số hoặc object thay cho string | Báo lỗi validation/schema |
| Chuỗi rỗng | `""` | Bị từ chối theo quy ước mã |
| Partial update | Sửa ghi chú của bản ghi `returning` | Raw code không đổi |
| Ghi cạnh tranh | Reader cũ và writer mới cùng cập nhật | Không lost update ngoài ý muốn |
| Hành động nhạy cảm | Hoàn tiền với unknown | Không tự thực hiện |
| Replay và projection | Event mã mới đến consumer cũ | Không phá dữ liệu, có cách khôi phục |

Ví dụ Java:

```java
final class StatusCodecChecks {
    public static void main(String[] args) {
        assert ShipmentStatusCodec.readRequired("created")
            == ShipmentStatus.CREATED;

        ObservedShipmentStatus future =
            ShipmentStatusCodec.readRequired("returning");

        assert future instanceof UnrecognizedShipmentStatus;
        assert "returning".equals(
            ShipmentStatusCodec.writeObserved(future));

        assert !ShipmentStatusCodec.mayRefund(future);

        boolean failed = false;
        try {
            ShipmentStatusCodec.readRequired("");
        } catch (IllegalArgumentException ex) {
            failed = true;
        }
        assert failed;
    }
}
```

Lệnh Java `assert` cần bật assertions bằng `-ea`. Trong dự án thật, dùng JUnit hoặc framework test tương đương để kết quả kiểm tra không phụ thuộc cấu hình JVM.

### 14.1. Thử luồng reader cũ gặp dữ liệu mới

1. Phiên bản B mới ghi mã `returning` vào kho thử.
2. Phiên bản A cũ đọc và hiển thị nhãn trung tính, không lỗi.
3. A được yêu cầu sửa ghi chú, lưu thay đổi.
4. B đọc lại và xác nhận trạng thái vẫn là `returning`.
5. A nhận yêu cầu hoàn tiền/chuyển trạng thái, phải từ chối an toàn.
6. Thử thêm dữ liệu đi qua Redis cache, sự kiện Cassandra và projection Neo4j; xác nhận mã gốc không bị mất hoặc có phương án khôi phục rõ ràng.

Đây là kiểm thử quan trọng vì hai bộ unit test riêng của A và B có thể đều đạt trong khi lỗi chỉ phát sinh lúc phiên bản cũ cập nhật dữ liệu mới.

## 15. Bài thực hành: thêm trạng thái hoàn trả

Hệ thống Java đã có các mã:

```text
created
in_transit
delivered
cancelled
```

Sau đó thêm `return_requested` và `returning`. Một số service cũ vẫn hoạt động, MongoDB giữ trạng thái chính, Redis là cache, Cassandra lưu sự kiện và Neo4j có projection quan hệ.

Hãy thực hiện:

1. Viết enum với mã tường minh và bộ đọc có nhánh unknown giữ raw code.
2. Quy định phản ứng cho mã đã biết, mã chưa biết, trường thiếu, null và sai kiểu.
3. Nêu chính sách của UI, sửa ghi chú, hoàn tiền và thay đổi trạng thái khi gặp `returning`.
4. Đề xuất thứ tự rollout reader/writer, cách theo dõi unknown và phương án rollback.
5. Tạo integration test cho BSON có mã mới, update độc lập và consumer cũ xử lý event mới.
6. Phân tích nguy cơ khi cùng lúc đổi mã `in_transit` sang `on_route`.

**Tiêu chí tự đánh giá:** lời giải phải xác định được mã nào ổn định, nơi nào có thẩm quyền, cách bảo tồn dữ liệu và nơi nào cần chặn hành động vì phiên bản chưa hiểu trạng thái.

## 16. Checklist trước khi phát hành

Trước khi đưa mã danh mục vào thiết kế lưu trữ, xác nhận:

1. Mã ổn định, độc lập tên enum, `ordinal` và nhãn hiển thị.
2. Đã xác định danh mục là enum đóng hay dữ liệu có thẩm quyền.
3. Reader phân biệt known, unknown, missing, null và malformed theo hợp đồng.
4. Mã lạ hợp lệ được bảo tồn, kể cả qua đọc–sửa–ghi.
5. Quy tắc nghiệp vụ nhạy cảm không tự cho phép hành động từ mã chưa biết.
6. Index và partition được thiết kế theo mẫu truy vấn thực tế.
7. Có kế hoạch cập nhật reader trước khi producer phát mã mới; alias và migration có kiểm soát.
8. Có test round-trip, partial update, concurrency và nhiều phiên bản đồng thời.
9. Có metric unknown, log có giới hạn và cơ chế cảnh báo.
10. Nếu dùng nhiều kho, xác định nguồn có thẩm quyền, độ mới cache/projection và cách đồng bộ lại.

**Nguyên tắc kết thúc:** enum là cách Java diễn đạt những giá trị **phiên bản hiện tại hiểu**, còn dữ liệu lâu dài có thể mang những giá trị **phiên bản hiện tại chưa hiểu**. Thiết kế đúng sẽ bảo tồn thông tin, phát hiện khác biệt và ngăn quyết định nghiệp vụ sai trong khi các hệ thống liên tục tiến hóa.
