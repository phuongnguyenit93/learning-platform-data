# Đường dẫn JSONPath và lựa chọn phần tử trong Redis

Một đối tượng JSON có thể chứa nhiều lớp dữ liệu: thông tin khóa học, tên giảng viên, danh sách bài học, trạng thái xuất bản và các mảng nhãn. Nếu lưu toàn bộ nội dung bằng Redis String thông thường, ứng dụng thường phải `GET`, giải mã JSON, chọn phần cần dùng rồi tự cập nhật cả chuỗi. Khi Redis có khả năng **RedisJSON**, các lệnh `JSON.GET`, `JSON.TYPE`, `JSON.SET` và những lệnh liên quan có thể truy cập **theo đường dẫn bên trong tài liệu**.

Chủ đề quan trọng nhất là **JSONPath**: cách diễn đạt “lấy thuộc tính `title` của bài đầu tiên”, “lấy tên tất cả bài học”, “chọn mọi thuộc tính cùng tên ở nhiều độ sâu” hay “lấy những phần tử thỏa điều kiện”. Nắm đúng JSONPath giúp viết truy vấn rõ ràng, tránh nhầm giữa **một giá trị**, **một mảng kết quả** và **không tìm thấy giá trị**.

Bài học thuộc chương **JSON** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Kiến thức kết nối với thiết kế key, String/Hash/Set/Sorted Set/Streams, TTL, Java client, cache, bảo đảm cập nhật đồng thời và theo dõi hiệu năng. Bài tập sử dụng dữ liệu khóa học giả lập; không đòi dữ liệu nghiệp vụ thật.

## 1. Phân biệt RedisJSON với String chứa văn bản JSON

**JSON không phải lúc nào cũng là kiểu dữ liệu có sẵn trong mọi Redis server.** Một Redis Open Source phiên bản cũ chỉ cài thành phần lõi có thể nhận `SET key '{"id":42}'` nhưng **không nhận** `JSON.GET`. Để dùng các lệnh `JSON.*`, server phải có khả năng RedisJSON, chẳng hạn qua Redis Stack hoặc một bản Redis/dịch vụ được phân phối kèm tính năng JSON.

| Cách lưu | Ví dụ | Cách đọc thuộc tính con |
| --- | --- | --- |
| Redis String chứa JSON | `SET course:42 '{"id":42,"title":"Redis"}'` | `GET` cả chuỗi rồi parse ở client |
| RedisJSON document | `JSON.SET course:42 $ '{"id":42,"title":"Redis"}'` | `JSON.GET course:42 $.title` |
| Redis Hash | `HSET course:42 id 42 title Redis` | `HGET course:42 title` |

Ba cách có điểm mạnh khác nhau. RedisJSON thuận tiện với đối tượng lồng nhau, mảng và nhiều loại giá trị JSON; Hash phù hợp khi chủ yếu đọc/ghi field phẳng; String đơn giản khi ứng dụng chỉ cần lưu/lấy nguyên một DTO.

Kiểm tra **server thực tế** trước khi chạy ví dụ:

```redis
PING
INFO server
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
```

Nếu `JSON.GET` không tồn tại, `COMMAND INFO` có thể trả nil/null và lệnh `JSON.GET` sẽ báo unknown command. `INFO server` cho biết phiên bản Redis **server**, nhưng chỉ nhìn số phiên bản không đủ để chắc chắn mọi bản phân phối đều bật JSON. RedisJSON/Redis Stack, cách đóng gói và các API có thể thay đổi theo phiên bản; kiểm tra đúng instance, ACL và tài liệu dành cho bản đang dùng.

Trong ví dụ Docker ở cuối bài, ta dùng image **Redis Stack Server**, thay vì mặc định dùng image Redis lõi cũ và kỳ vọng các lệnh JSON tự xuất hiện.

## 2. Tạo một tài liệu mẫu để truy vấn

Hãy thống nhất một tài liệu JSON có nhiều cấp và một mảng bài học. Chạy trên **Redis dành riêng cho thực hành**:

```redis
DEL lab:json:course:42
JSON.SET lab:json:course:42 $ '{"id":42,"title":"Redis nhập môn","display name":"Redis Course","status":"published","metadata":{"level":"beginner","language":"vi","owner":{"id":7,"name":"An"}},"lessons":[{"id":101,"title":"String","duration":15,"published":true,"tags":["redis","basic"]},{"id":102,"title":"Hash","duration":25,"published":false,"tags":["redis","data"]},{"id":103,"title":"Streams","duration":35,"published":true,"tags":["redis","events"]}],"rating":{"average":4.7,"count":12}}'
JSON.GET lab:json:course:42 $
JSON.TYPE lab:json:course:42 $
```

Nội dung được viết lại cho dễ quan sát:

```json
{
  "id": 42,
  "title": "Redis nhập môn",
  "display name": "Redis Course",
  "status": "published",
  "metadata": {
    "level": "beginner",
    "language": "vi",
    "owner": {"id": 7, "name": "An"}
  },
  "lessons": [
    {"id": 101, "title": "String",  "duration": 15, "published": true,  "tags": ["redis", "basic"]},
    {"id": 102, "title": "Hash",    "duration": 25, "published": false, "tags": ["redis", "data"]},
    {"id": 103, "title": "Streams", "duration": 35, "published": true,  "tags": ["redis", "events"]}
  ],
  "rating": {"average": 4.7, "count": 12}
}
```

`JSON.SET key $ document` tạo hoặc thay một JSON document tại **đường dẫn gốc `$`**. Cần truyền văn bản JSON hợp lệ: String được bao bằng dấu ngoặc kép, boolean viết `true`/`false`, còn số có thể viết trực tiếp. Một dấu nháy đơn bao quanh toàn bộ JSON trong ví dụ là **cách quote đối số của `redis-cli`**, không phải một phần của dữ liệu JSON.

**Quan trọng:** khi ghi lại root với `JSON.SET`, toàn bộ tài liệu có thể bị thay thế. Với ứng dụng production, hãy xác định nguồn dữ liệu chính và chính sách đồng bộ trước khi coi một document Redis là kho hồ sơ có thẩm quyền.

## 3. Cú pháp nền tảng của JSONPath

Một **JSONPath** bắt đầu từ root rồi chỉ rõ các bước điều hướng vào object, array hoặc nhiều phần tử. RedisJSON hỗ trợ cú pháp JSONPath mở rộng (đường dẫn bắt đầu bằng `$`), đồng thời duy trì một kiểu **legacy path** bắt đầu bằng `.` để tương thích với API cũ.

| Biểu thức | Mục đích | Ví dụ trên tài liệu mẫu |
| --- | --- | --- |
| `$` | Toàn bộ document, tức root | Root object |
| `$.title` | Thuộc tính trực tiếp của root | `"Redis nhập môn"` |
| `$.metadata.level` | Thuộc tính lồng nhau | `"beginner"` |
| `$.metadata.owner.name` | Đường dẫn nhiều cấp | `"An"` |
| `$.lessons` | Toàn bộ mảng bài học | Mảng 3 object |
| `$.lessons[0]` | Phần tử đầu của mảng | Bài `String` |
| `$.lessons[0].title` | Thuộc tính của phần tử đầu | `"String"` |
| `$.lessons[*].title` | Thuộc tính của mọi phần tử mảng | `"String"`, `"Hash"`, `"Streams"` |
| `$..title` | Thuộc tính `title` ở nhiều độ sâu | Tên khóa học và các bài học |
| `$['display name']` | Thuộc tính có dấu cách trong tên | `"Redis Course"` |

**Phân biệt các ký hiệu:**

- Dấu chấm `.` đi theo tên thuộc tính thông thường: `$.metadata.level`.
- Ngoặc vuông `[index]` chọn phần tử mảng: `$.lessons[1]`.
- `[*]` chọn nhiều phần tử; số kết quả phụ thuộc dữ liệu.
- `..` tìm đệ quy ở những cấp con, không chỉ một lớp trực tiếp.
- Dấu `$` ở đầu JSONPath **không phải** ký hiệu thay thế Redis key: key vẫn là đối số riêng của lệnh.

Một câu truy vấn có hai phần khác nhau:

```text
JSON.GET lab:json:course:42 $.lessons[1].title
         └── Redis key ───┘ └── JSONPath ──┘
```

JSONPath không phải truy vấn SQL và không tự join dữ liệu từ nhiều Redis key. `JSON.GET` trên một document chỉ tìm kiếm trong document của **key được chỉ định**.

## 4. Root, field và khác biệt giữa JSONPath với legacy path

Đọc một thuộc tính theo JSONPath:

```redis
JSON.GET lab:json:course:42 $.title
JSON.GET lab:json:course:42 $.metadata.owner.name
JSON.GET lab:json:course:42 $.rating.average
```

Với RedisJSON, đường dẫn bắt đầu bằng `$` thường trả **mảng các giá trị match** dưới dạng JSON được serialize. Kết quả minh họa lần lượt là:

```json
["Redis nhập môn"]
```

```json
["An"]
```

```json
[4.7]
```

Dù chỉ match **một** thuộc tính, kết quả vẫn được bọc trong mảng vì một JSONPath có thể chọn nhiều node.

So sánh với kiểu đường dẫn cũ:

```redis
JSON.GET lab:json:course:42 .title
JSON.GET lab:json:course:42 .metadata.owner.name
JSON.GET lab:json:course:42 .
```

Legacy path `.title` có xu hướng trả **chính giá trị JSON** tại đường dẫn đó, chẳng hạn `"Redis nhập môn"`, chứ không bọc thành mảng `["Redis nhập môn"]`. Legacy `.` trả toàn bộ root theo dạng một giá trị object. Đây là sự khác biệt ảnh hưởng trực tiếp đến cách Java deserialize.

| Truy vấn | Hình dạng kết quả cần mong đợi |
| --- | --- |
| `JSON.GET key $.title` | `["Redis nhập môn"]` |
| `JSON.GET key .title` | `"Redis nhập môn"` |
| `JSON.GET key $` | Mảng chứa **một object root** |
| `JSON.GET key .` | **Object root** |

Trong mã mới, nên nhất quán dùng `$` và xử lý kết quả nhiều match rõ ràng. Không trộn cả hai kiểu path mà không có kiểm thử, đặc biệt khi dự án đang nâng cấp client RedisJSON hoặc thay đổi định dạng phản hồi.

## 5. Đọc mảng: chỉ số, phần tử cuối và slice

Mảng `lessons` chứa ba object. Chỉ số mảng bắt đầu từ **0**:

```redis
JSON.GET lab:json:course:42 $.lessons[0].title
JSON.GET lab:json:course:42 $.lessons[1].title
JSON.GET lab:json:course:42 $.lessons[2].title
JSON.GET lab:json:course:42 $.lessons[-1].title
JSON.ARRLEN lab:json:course:42 $.lessons
```

Kết quả minh họa:

| Path | Kết quả JSON.GET | Giải thích |
| --- | --- | --- |
| `$.lessons[0].title` | `["String"]` | Phần tử đầu |
| `$.lessons[1].title` | `["Hash"]` | Phần tử thứ hai |
| `$.lessons[2].title` | `["Streams"]` | Phần tử thứ ba |
| `$.lessons[-1].title` | `["Streams"]` | Phần tử cuối với chỉ số âm |
| `JSON.ARRLEN ... $.lessons` | `[3]` | Một mảng kết quả độ dài cho mảng match được |

### Slice: chọn một khoảng vị trí

Nhiều bản RedisJSON hỗ trợ cú pháp slice theo dạng `[start:end]`, trong đó **end không được bao gồm** (*exclusive*):

```redis
JSON.GET lab:json:course:42 $.lessons[0:2].title
JSON.GET lab:json:course:42 $.lessons[1:3].id
```

Trên tài liệu mẫu, truy vấn đầu chọn **String, Hash**; truy vấn thứ hai chọn ID **102, 103**. Đây là cú pháp **khác Redis `ZRANGE`**, nơi đối số stop theo rank được bao gồm. Khi suy nghĩ về slice, hãy ghi chú rõ ngữ nghĩa của lệnh đang dùng thay vì áp một quy tắc chung cho mọi cấu trúc Redis.

Trong một hệ thống có phiên bản RedisJSON cũ hoặc SDK tự giới hạn cú pháp đường dẫn, cần kiểm tra trực tiếp JSONPath được hỗ trợ; đừng giả định mọi tiện ích slice/filter trong thư viện JSONPath của Java đều được Redis server hiểu.

### Chọn hết phần tử của mảng

```redis
JSON.GET lab:json:course:42 $.lessons[*].title
JSON.GET lab:json:course:42 $.lessons[*].duration
JSON.GET lab:json:course:42 $.lessons[*].tags[*]
```

Kết quả lần lượt là ba tên bài học, ba thời lượng và tất cả phần tử của các mảng tags. Ví dụ `$.lessons[*].tags[*]` có thể trả các nhãn trùng lặp như `"redis"` **ba lần**: JSONPath chọn node, **không tự loại trùng** như Redis Set.

## 6. Wildcard, truy vấn đệ quy và field tên đặc biệt

### Wildcard trên object và array

`*` có thể chọn nhiều thành phần tại cấp đang xét:

```redis
JSON.GET lab:json:course:42 $.metadata.*
JSON.GET lab:json:course:42 $.lessons[*].published
```

`$.metadata.*` chọn giá trị của các thuộc tính trực tiếp trong object metadata, bao gồm object `owner`. `$.lessons[*].published` chọn ba boolean **true, false, true**. Đừng mặc định thứ tự duyệt các **thuộc tính object** là contract nghiệp vụ lâu dài: khi cần ánh xạ sang field cụ thể, truy vấn bằng tên field hoặc sử dụng object có tên khóa.

### Tìm tên thuộc tính ở nhiều cấp

`$..title` dùng **recursive descent**:

```redis
JSON.GET lab:json:course:42 $..title
```

Document mẫu có `title` ở root và trong mỗi object thuộc `lessons`. Vì thế có **bốn giá trị match**: tên khóa học cùng ba tên bài học. Hạn chế của `..` là một schema phát triển thêm các thuộc tính `title` ở những cấp khác sẽ làm **tập kết quả thay đổi**, dù API chỉ định đọc tên bài học không đổi. Nếu nhu cầu đã rõ, `$.lessons[*].title` chính xác và dễ kiểm soát hơn.

### Thuộc tính có dấu cách, dấu gạch nối hoặc ký tự đặc biệt

Tên `"display name"` không phù hợp với cách viết dấu chấm thông thường. Dùng bracket notation:

```redis
JSON.GET lab:json:course:42 '$["display name"]'
```

Kết quả là `["Redis Course"]`. Trong `redis-cli`, dấu nháy đơn bao quanh path chỉ giúp truyền nguyên đối số chứa dấu nháy kép và dấu cách. Cùng nguyên tắc này áp dụng cho những tên field không tiện viết sau dấu chấm. Khi path được tạo ở Java, cần escape đúng theo JSONPath và **không nối trực tiếp input tùy ý của người dùng vào path**.

## 7. Filter: chọn phần tử theo điều kiện

Trong các phiên bản RedisJSON hỗ trợ **filter expression**, JSONPath có thể chọn phần tử mảng theo giá trị field mà không phải trả toàn bộ mảng cho client. Một dạng cú pháp phổ biến:

```text
$.lessons[?(@.duration>=25)]
```

Trong đó `@` là phần tử hiện đang được xét; `?()` chứa điều kiện:

```redis
JSON.GET lab:json:course:42 '$.lessons[?(@.duration>=25)].title'
JSON.GET lab:json:course:42 '$.lessons[?(@.published==true)].id'
```

Với dữ liệu mẫu, mục đích của hai truy vấn lần lượt là:

- Chọn tên những bài học có thời lượng **ít nhất 25 phút**: `Hash` và `Streams`.
- Chọn ID những bài học đã xuất bản: **101** và **103**.

**Lưu ý tương thích:** không phải mọi phiên bản RedisJSON hay mọi thư viện client hỗ trợ chính xác cùng tập toán tử filter/JSONPath. Hãy kiểm tra capability của **server đang kết nối** và thử truy vấn trên dữ liệu lab. Nếu server báo đường dẫn không hợp lệ, dùng selector được hỗ trợ rồi lọc ở Java, hoặc thay mô hình dữ liệu/chỉ mục nếu đây là truy vấn production quan trọng.

Filter không làm RedisJSON trở thành bộ máy SQL cho mọi điều kiện. Nếu ứng dụng cần tìm nhanh trên **nhiều Redis key** theo hàng loạt field, tìm kiếm văn bản, sort/paginate nhiều document hoặc query phức tạp, cân nhắc **Redis Query Engine/Search** khi có sẵn, hoặc database/search engine phù hợp thay vì quét/đọc tất cả document và lọc tại client.

## 8. Hình dạng kết quả: một match, nhiều match và không tìm thấy

Phần dễ gây lỗi nhất khi tích hợp Java là **không biết kiểu dữ liệu trả về**. Cần phân biệt ba tình huống:

```redis
JSON.GET lab:json:course:42 $.metadata.owner.name
JSON.GET lab:json:course:42 $.lessons[*].title
JSON.GET lab:json:course:42 $.not_found
JSON.GET lab:json:no-such-key $.title
```

| Trạng thái | Kết quả thường thấy |
| --- | --- |
| Key tồn tại, JSONPath match một giá trị | Mảng JSON chứa một giá trị, ví dụ `["An"]` |
| Key tồn tại, JSONPath match nhiều giá trị | Mảng JSON chứa nhiều giá trị |
| Key tồn tại, JSONPath không match phần tử nào | Mảng JSON rỗng `[]` trong chế độ JSONPath |
| **Key Redis không tồn tại** | Trả lời Redis **nil/null**, không phải chuỗi JSON `[]` |
| Path match một field có giá trị JSON null | Mảng chứa `null`, ví dụ `[null]` nếu document thật có field null |

**Ba khái niệm cần tách:** *key vắng mặt*, *đường dẫn không match* và *giá trị JSON null thực sự*. Việc gom tất cả thành một `Optional.empty()` có thể che khuất lỗi dữ liệu hoặc thay đổi schema.

Lệnh `EXISTS` kiểm tra **Redis key**; `JSON.TYPE` kiểm tra kiểu giá trị tại path:

```redis
EXISTS lab:json:course:42
JSON.TYPE lab:json:course:42 $
JSON.TYPE lab:json:course:42 $.lessons
JSON.TYPE lab:json:course:42 $.lessons[0].duration
JSON.TYPE lab:json:course:42 $.metadata.owner
```

Các kiểu tương ứng là **object**, **array**, **integer** và **object** trong mảng kết quả của JSONPath. Những giá trị JSON như String, boolean, null và số thực có kiểu tương ứng; không thể coi mọi kết quả `JSON.GET` đều là String ở cấp dữ liệu.

## 9. JSON.GET, JSON.TYPE và JSON.ARRLEN: chọn đúng lệnh

`JSON.GET` trả **giá trị** được chọn, còn các lệnh khác có thể trả thông tin cụ thể hơn:

| Câu hỏi | Lệnh thích hợp | Ghi chú |
| --- | --- | --- |
| Lấy tên khóa học | `JSON.GET key $.title` | Một mảng match có một String |
| Lấy tên mọi bài | `JSON.GET key $.lessons[*].title` | Một mảng match nhiều String |
| Xem kiểu của path | `JSON.TYPE key $.lessons` | Kết quả thể hiện `array` |
| Đếm số phần tử mảng `lessons` | `JSON.ARRLEN key $.lessons` | Trả `[3]` nếu có một mảng match |
| Xem số field của object metadata | `JSON.OBJLEN key $.metadata` | Đếm thuộc tính ở object được match |
| Liệt kê các tên field trong metadata | `JSON.OBJKEYS key $.metadata` | Trả các key theo cấu trúc phản hồi RedisJSON |

Ví dụ:

```redis
JSON.ARRLEN lab:json:course:42 $.lessons
JSON.OBJLEN lab:json:course:42 $.metadata
JSON.OBJKEYS lab:json:course:42 $.metadata
```

Tài liệu mẫu có **3** bài học và metadata có **3** thuộc tính cấp trực tiếp: `level`, `language`, `owner`. `JSON.OBJLEN` chỉ đếm field cấp object đã chọn, không cộng số thuộc tính con trong `owner`.

Đừng nhầm `JSON.ARRLEN` với `XLEN` của Stream hoặc `SCARD` của Set. Mảng JSON giữ thứ tự và có thể chứa phần tử trùng; Set không có thứ tự bảo đảm và không giữ member trùng. Khi chỉ cần tra cứu sự thuộc nhóm của hàng triệu ID, một Redis Set có thể hợp lý hơn việc duy trì mảng JSON rất lớn.

## 10. JSONPath khi ghi dữ liệu: chọn đúng node để cập nhật

JSONPath không chỉ dùng để đọc. Một số lệnh RedisJSON nhận path để **thay đổi một phần của document**:

```redis
JSON.SET lab:json:course:42 $.metadata.level '"intermediate"'
JSON.GET lab:json:course:42 $.metadata.level

JSON.NUMINCRBY lab:json:course:42 $.rating.count 1
JSON.GET lab:json:course:42 $.rating.count

JSON.SET lab:json:course:42 $.lessons[1].published true
JSON.GET lab:json:course:42 $.lessons[*].published
```

Sau `JSON.SET ... $.metadata.level`, field `level` đổi từ `"beginner"` sang `"intermediate"`. `JSON.NUMINCRBY` tăng `rating.count` từ 12 lên 13 theo thao tác phía server. `JSON.SET ... $.lessons[1].published true` cập nhật bài học thứ hai, không thay toàn bộ danh sách.

**JSON value và path phải tách biệt:** đối số sau path của `JSON.SET` là một **giá trị JSON hợp lệ**:

| Mục đích | Đối số value cho JSON.SET |
| --- | --- |
| Chuỗi `new` | `'"new"'` trong `redis-cli` để truyền nội dung `"new"` |
| Số nguyên `10` | `10` |
| Boolean đúng | `true` |
| Giá trị JSON null | `null` |
| Mảng hai số | `'[1,2]'` |
| Object | `'{"a":1}'` |

Nếu viết `JSON.SET key $.metadata.level intermediate` mà không có dấu nháy kép của JSON, đó **không** phải JSON String hợp lệ và server có thể trả lỗi parse.

### Node không tồn tại và cha không tồn tại

RedisJSON không tự tạo mọi cấp lồng nhau khi bạn đặt một path bất kỳ. Một thao tác tạo field mới có thể thành công khi **object cha đã tồn tại**, nhưng lỗi hoặc không thay đổi dữ liệu nếu cần tạo nguyên một chuỗi cấp cha chưa có. Ví dụ document có `metadata` nhưng chưa có `metadata.remark`:

```redis
JSON.SET lab:json:course:42 $.metadata.remark '"Đã rà soát"'
JSON.GET lab:json:course:42 $.metadata.remark
```

Khi thiết kế schema, hãy quyết định rõ field tùy chọn có nên vắng mặt, có giá trị `null` hay được khởi tạo sẵn. Ba trạng thái này có ý nghĩa khác nhau khi API Java đọc dữ liệu.

### Path match nhiều node: cập nhật hàng loạt có rủi ro

Một số thao tác RedisJSON có thể áp dụng cho **nhiều vị trí match** khi path chứa `[*]` hoặc truy vấn đệ quy, tùy lệnh và phiên bản. Không nên dùng đường dẫn rộng như `$..status` để thay đổi một field quan trọng nếu không chắc chắn **tất cả node match** đều phải đổi.

Với cập nhật nghiệp vụ cụ thể, thích hợp hơn là path đầy đủ `$.lessons[1].published` hoặc một cơ chế tìm đúng ID bài học trước khi ghi. **Vị trí mảng** không phải ID bất biến: khi thêm, xóa hoặc sắp xếp mảng, `[1]` có thể chỉ sang một bài khác.

## 11. Mảng JSON: thêm/xóa và nguy cơ lệch chỉ số

`JSON.ARRAPPEND` có thể thêm phần tử mới vào một mảng JSON:

```redis
JSON.ARRAPPEND lab:json:course:42 $.lessons '{"id":104,"title":"TTL","duration":20,"published":false,"tags":["redis","expiry"]}'
JSON.ARRLEN lab:json:course:42 $.lessons
JSON.GET lab:json:course:42 $.lessons[-1].title
```

Sau khi append thành công, mảng `lessons` có **4** object, phần tử cuối là bài `TTL`. Nếu xóa một phần tử bằng `JSON.DEL` tại path của nó, các chỉ số của phần tử còn lại có thể thay đổi:

```redis
JSON.DEL lab:json:course:42 $.lessons[1]
JSON.GET lab:json:course:42 $.lessons[1].title
JSON.ARRLEN lab:json:course:42 $.lessons
```

Ở thời điểm này, bài `Hash` (trước đó tại index 1) đã bị xóa; bài `Streams` chuyển thành index 1, và mảng còn **3** phần tử. Vì vậy, không nên lưu dài hạn quan hệ “bài học 102 = index 1”. Khi cần cập nhật theo ID bất biến, cân nhắc:

- Document một key cho từng bài học (`course:42:lesson:102`) nếu mẫu truy cập chủ yếu theo ID.
- Chuyển từ mảng sang object có khóa ID nếu phù hợp schema và quyền cập nhật.
- Duy trì chỉ mục ngoài document nếu cần truy vấn theo nhiều tiêu chí.

**Cẩn thận với concurrency:** một luồng Java có thể đọc mảng tại index 1, trong khi luồng khác xóa phần tử đầu rồi làm lệch index; cập nhật tiếp theo có nguy cơ tác động sai bản ghi. Cần ràng buộc ID, version, giao dịch/logic kiểm tra điều kiện hoặc thay đổi cách mô hình hóa khi cập nhật đồng thời là yêu cầu chính.

## 12. Tác động tới TTL, cache và tính nguyên tử

JSON document là một **Redis key**, vì vậy **TTL thông thường vẫn đặt ở cấp key**:

```redis
EXPIRE lab:json:course:42 300
TTL lab:json:course:42
JSON.GET lab:json:course:42 $.title
JSON.SET lab:json:course:42 $.rating.average 4.8
TTL lab:json:course:42
```

Các lệnh đọc JSONPath không tự gia hạn TTL. Các thao tác chỉnh sửa node trong document hiện có như `JSON.SET` ở path con thông thường **giữ thời hạn cấp key đang có**; chúng không tự đặt lại TTL về 300 giây. Nếu cả key hết hạn, **toàn bộ JSON document** biến mất, không chỉ field vừa được đọc.

Muốn một trường tạm có thời hạn riêng, chỉ dùng `EXPIRE` cho document không đủ. Có thể tách trường tạm sang key riêng có TTL, lưu deadline trong JSON rồi tự kiểm tra, hoặc chọn cấu trúc Redis khác phù hợp. Đừng gán ý nghĩa “field nào cũng có TTL riêng” chỉ vì JSONPath cho phép chọn field.

### Nguyên tử từng lệnh không đồng nghĩa giao dịch toàn nghiệp vụ

Một lệnh `JSON.SET key $.rating.average 4.8` được Redis xử lý nguyên tử ở mức lệnh. Nhưng chuỗi:

```text
JSON.GET key $.rating.average
Tính average mới trong Java
JSON.SET key $.rating.average <giá trị mới>
```

là **nhiều bước riêng**: hai instance Java có thể cùng đọc giá trị cũ rồi ghi đè kết quả của nhau. Nếu mục tiêu là tăng một số đang lưu, `JSON.NUMINCRBY` tránh vòng đọc–sửa–ghi cho chính thao tác tăng. Nếu cần cập nhật có điều kiện hoặc nhiều field đồng thời, cân nhắc `WATCH`/`MULTI`/`EXEC`, script/Redis Function khi lệnh hỗ trợ và yêu cầu Redis Cluster, hoặc nguồn dữ liệu giao dịch phù hợp.

Redis persistence/replication bảo vệ dữ liệu theo cấu hình và mô hình vận hành, **không thay thế** idempotency, kiểm soát tính nhất quán với database và kế hoạch khôi phục. Một cache JSON có thể bị eviction trước TTL nếu chính sách bộ nhớ cho phép.

## 13. Chi phí truy vấn JSONPath và lựa chọn cấu trúc dữ liệu

JSONPath giúp giảm lượng dữ liệu cần chuyển về client khi chỉ cần một phần document, nhưng không có nghĩa mọi truy vấn trở thành phép tra cứu chỉ mục O(1). Redis có thể phải **đi qua cấu trúc tài liệu** để tìm những path match; một truy vấn wildcard/recursive/filter có thể xem xét nhiều node.

| Mẫu truy vấn | Cân nhắc hiệu năng |
| --- | --- |
| `$.metadata.owner.name` | Path rõ ràng, ít node, dễ đo |
| `$.lessons[0].title` | Chọn một vị trí cụ thể; chú ý chỉ số thay đổi |
| `$.lessons[*].title` | Kết quả tăng theo số phần tử của mảng |
| `$..title` | Có thể duyệt nhiều lớp, tập match tăng khi schema phát triển |
| `$.lessons[?(@.duration>=25)]` | Có thể cần đánh giá nhiều object mảng |
| `JSON.GET key $` | Trả cả document; response lớn nếu JSON lớn |
| Cùng điều kiện trên **nhiều key** | JSONPath một key không tự tạo chỉ mục tìm kiếm toàn database |

Trong Redis Cluster, một JSON document thuộc **một Redis key và một hash slot**. Tạo nhiều Java instance không khiến một document khổng lồ tự được chia sang nhiều shard. Với document cập nhật thường xuyên hoặc có nhiều nhánh độc lập, tách key theo thực thể có thể giúp phân tán tải, nhưng làm phức tạp việc tổng hợp dữ liệu và giao dịch nhiều key.

Khi cần chọn cấu trúc:

| Nhu cầu | Gợi ý |
| --- | --- |
| Đọc/ghi một DTO lồng nhau theo key | RedisJSON |
| Đọc vài thuộc tính phẳng bằng tên field | Redis Hash |
| Lưu một JSON opaque chỉ để cache toàn bộ | Redis String với `SET ... EX` |
| Kiểm tra thành viên có/không | Redis Set hoặc Bitmap tùy ánh xạ |
| Xếp hạng hoặc thời gian bằng score | Redis Sorted Set |
| Lưu chuỗi sự kiện có ID và consumer | Redis Streams |
| Lọc/phân trang nhiều document theo nhiều tiêu chí | Công cụ search/query có index hoặc database nguồn |

Theo dõi độ trễ p95/p99 ở client Java, kích thước document, số match và RAM. `MEMORY USAGE key` ước lượng bộ nhớ của key, còn `INFO memory` phản ánh toàn server. Không gọi `KEYS *` trên Redis lớn để tìm mọi JSON document; dùng quy ước key và `SCAN`/công cụ indexing phù hợp.

## 14. Tích hợp Java: parse đúng kiểu dữ liệu và bảo vệ path

Một ứng dụng Java có thể dùng Jedis, Lettuce hoặc Spring Data Redis với API RedisJSON tương thích, hoặc sử dụng giao diện gửi lệnh tùy phiên bản. Vì chữ ký các thư viện thay đổi, ví dụ sau mô tả **pseudocode** về đường xử lý, không phải một chương trình có thể biên dịch nguyên xi:

```java
String key = "edu:v1:tenant:acme:course:42";
String path = "$.lessons[*].title";

// Client phải có RedisJSON support và gửi JSON.GET với path "$".
String rawJsonReply = redisJsonClient.jsonGet(key, path);

// Với JSONPath, phản hồi có dạng JSON array của các match.
List<String> titles = objectMapper.readValue(
    rawJsonReply,
    new com.fasterxml.jackson.core.type.TypeReference<List<String>>() {}
);

// Không nhầm key không tồn tại (nil) với kết quả match rỗng ("[]").
// Cần kiểm tra nil/null và điều kiện thiếu key trước khi parse.
```

Để chọn một bài theo index:

```java
int index = 1;
if (index < 0 || index > 1000) {
    throw new IllegalArgumentException("index ngoài phạm vi cho phép");
}
String path = "$.lessons[" + index + "].title";
```

Đây chỉ là ví dụ kiểm tra **giới hạn đầu vào**, không chứng minh index đó hiện tồn tại. Nếu index do client gửi, luôn kiểm tra độ lớn, ý nghĩa nghiệp vụ và quyền truy cập; tốt hơn nên thiết kế API nhận **lesson ID bất biến** khi nghiệp vụ cần tham chiếu ổn định.

**Bảo vệ path động:** không nhận một JSONPath tùy ý rồi nối trực tiếp vào lệnh Redis với quyền truy cập rộng. Một người dùng có thể dùng `$..*` hoặc wildcard khác để đọc nhiều field, trong đó có dữ liệu không nên trả ra API. Dù RedisJSON có JSONPath mạnh, phân quyền theo field/tenant là **trách nhiệm của ứng dụng và hệ thống truy cập Redis**, không tự phát sinh từ cú pháp path. Với API công khai, nên có whitelist các field và mẫu truy vấn được phép.

Tùy phiên bản client, kết quả `JSON.GET` có thể được deserialize thành `Object`/`List` thay vì trả String JSON thô; không ép kiểu mù quáng. Hãy kiểm thử cả bốn trường hợp: key thiếu, path không match, field null và path match nhiều phần tử.

## 15. Bài thực hành với Redis Stack Server

Chỉ chạy trên **môi trường thực hành riêng**; không xóa document thật. Một cách khởi tạo server có hỗ trợ JSON là dùng Docker Redis Stack Server:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-jsonpath-lab --rm -d redis/redis-stack-server:latest
docker exec redis-jsonpath-lab redis-cli PING
docker exec -it redis-jsonpath-lab redis-cli
```

Image `latest` thuận tiện cho lab nhưng có thể thay đổi theo thời gian; khi cần tái hiện hoặc triển khai production, hãy **pin phiên bản/image digest** đã được kiểm chứng. Ví dụ không publish Redis port ra host và không mount volume dùng chung. Sau lệnh cuối, nhập các khối `redis` trong phiên `redis-cli` tương tác.

### Bài A — Kiểm tra capability và tạo fixture

```redis
COMMAND INFO JSON.GET
DEL lab:json:exercise:42
JSON.SET lab:json:exercise:42 $ '{"id":42,"title":"Redis Course","meta":{"level":"beginner","owner":{"name":"An"}},"lessons":[{"id":101,"title":"String","minutes":15,"published":true},{"id":102,"title":"Hash","minutes":25,"published":false},{"id":103,"title":"Streams","minutes":35,"published":true}]}'
JSON.TYPE lab:json:exercise:42 $
JSON.ARRLEN lab:json:exercise:42 $.lessons
```

**Dự kiến:** lệnh JSON.GET được hỗ trợ; root có kiểu object, mảng lessons có 3 phần tử.

### Bài B — Root, field lồng và array index

```redis
JSON.GET lab:json:exercise:42 $
JSON.GET lab:json:exercise:42 $.title
JSON.GET lab:json:exercise:42 $.meta.owner.name
JSON.GET lab:json:exercise:42 $.lessons[0].title
JSON.GET lab:json:exercise:42 $.lessons[-1].title
JSON.GET lab:json:exercise:42 .title
```

**Dự kiến:** JSONPath `$.title` trả `["Redis Course"]`; path lồng trả `["An"]`; index đầu là `String`, index cuối là `Streams`. Legacy `.title` trả giá trị String JSON không nằm trong mảng match. Hãy so sánh kiểu kết quả trước khi viết Java deserialize.

### Bài C — Wildcard, slice và path không match

```redis
JSON.GET lab:json:exercise:42 $.lessons[*].title
JSON.GET lab:json:exercise:42 $.lessons[0:2].id
JSON.GET lab:json:exercise:42 $..title
JSON.GET lab:json:exercise:42 $.missing
JSON.GET lab:json:does-not-exist $.title
```

**Dự kiến:** wildcard trả ba tên bài; slice trả `[101,102]`; đệ quy trả root title cùng ba lesson title; path không match trả `[]`; **Redis key thiếu** trả nil. Nếu phiên bản server khác nhau về cú pháp slice, kiểm tra path capability trước khi dùng trong production.

### Bài D — Thử filter nếu server hỗ trợ

```redis
JSON.GET lab:json:exercise:42 '$.lessons[?(@.minutes>=25)].title'
JSON.GET lab:json:exercise:42 '$.lessons[?(@.published==true)].id'
```

Nếu phiên bản RedisJSON hỗ trợ bộ lọc ở cú pháp này, kết quả dự kiến lần lượt là tên **Hash, Streams** và ID **101, 103**. Nếu server báo lỗi path không hỗ trợ, ghi nhận hạn chế phiên bản, không coi đó là lỗi của dữ liệu nguồn.

### Bài E — Cập nhật một thuộc tính và thêm phần tử mảng

```redis
JSON.SET lab:json:exercise:42 $.meta.level '"intermediate"'
JSON.ARRAPPEND lab:json:exercise:42 $.lessons '{"id":104,"title":"TTL","minutes":20,"published":false}'
JSON.GET lab:json:exercise:42 $.meta.level
JSON.GET lab:json:exercise:42 $.lessons[-1].title
JSON.ARRLEN lab:json:exercise:42 $.lessons
```

**Dự kiến:** level là `["intermediate"]`, tên bài cuối là `["TTL"]`, mảng có **4** phần tử.

### Bài F — TTL cấp key và dọn dữ liệu của bài

```redis
EXPIRE lab:json:exercise:42 120
TTL lab:json:exercise:42
JSON.GET lab:json:exercise:42 $.lessons[0].title
TTL lab:json:exercise:42
```

TTL giảm dần, không tự gia hạn vì `JSON.GET`. Cuối cùng, chỉ dọn các key do bài sử dụng:

```redis
UNLINK lab:json:course:42 lab:json:exercise:42 lab:json:does-not-exist
```

`UNLINK` trả số key thực sự được gỡ. Không chạy `FLUSHDB`/`FLUSHALL` trên Redis dùng chung. Gõ `exit` để rời CLI; nếu đã tự tạo container, dùng `docker stop redis-jsonpath-lab` từ terminal host.

## 16. Xử lý sự cố và kiểm tra kiến thức

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `ERR unknown command 'JSON.GET'` | Server không có RedisJSON/JSON capability | Kiểm tra `COMMAND INFO`; dùng bản Redis phù hợp |
| `JSON.GET key $.title` trả mảng nhưng Java mong String | JSONPath `$` có semantics nhiều match | Deserialize thành danh sách hoặc điều chỉnh API một cách nhất quán |
| `JSON.GET key .title` khác `$.title` | Legacy path và JSONPath có dạng kết quả khác | Chuẩn hóa cách dùng path; kiểm thử client |
| `JSON.GET` trả nil | Redis key không tồn tại | `EXISTS`, kiểm tra key/tenant/TTL |
| `JSON.GET` trả `[]` | Không có node nào match path | Kiểm tra schema, tên field, index và dữ liệu |
| `JSON.SET` báo JSON invalid | Value String không được quote như JSON | Truyền `'"new"'`, `true`, `10` hoặc JSON object hợp lệ |
| Truy vấn `$.lessons[1]` trỏ sai bài | Phần tử mảng đã được thêm/xóa/sắp xếp | Dùng ID bất biến, kiểm tra version hoặc đổi mô hình |
| `$..title` trả quá nhiều | Recursive descent match thêm field ở nhiều cấp | Dùng path cụ thể thay vì tìm đệ quy không giới hạn |
| Filter báo syntax error | RedisJSON phiên bản khác hoặc bộ lọc chưa được hỗ trợ | Thử trên lab; fallback an toàn |
| JSON key mất dữ liệu sau TTL | TTL gắn với toàn document | `TTL`, chính sách cache và nguồn tái tạo |
| RAM hoặc latency tăng | Document lớn, wildcard nhiều match, tải toàn root | `MEMORY USAGE`, metric p95/p99, giảm payload hoặc tách key |
| RedisJSON không tự tìm trên nhiều document | JSONPath là đường dẫn **bên trong** một key | Dùng index/query engine hoặc database nguồn |

Tự trả lời:

1. Redis String chứa JSON và RedisJSON document khác nhau như thế nào khi cần lấy một thuộc tính lồng nhau?
2. Vì sao `JSON.GET key $.title` trả một mảng dù chỉ có đúng một thuộc tính `title`?
3. `$.lessons[0]`, `$.lessons[-1]` và `$.lessons[*]` khác nhau ở điểm nào?
4. Trong JSONPath slice `[0:2]`, phần tử ở index 2 có được chọn không? Quy tắc này có giống `ZRANGE 0 2` không?
5. `$..title` có thể trả thêm những giá trị nào nếu schema phát triển? Vì sao một path cụ thể có thể an toàn hơn?
6. Làm thế nào truy cập thuộc tính có tên `"display name"`? Vì sao không thể tùy ý nối input không tin cậy vào path?
7. Phân biệt **Redis key không tồn tại**, **path không match** và **field chứa JSON null**.
8. Khi xóa `lessons[1]`, những index còn lại có thay đổi không? Nếu nghiệp vụ cập nhật theo lesson ID, bạn nên thiết kế lại ra sao?
9. Khi nào `JSON.NUMINCRBY` an toàn hơn `JSON.GET` rồi cộng trong Java và `JSON.SET`?
10. Một document JSON lớn chứa một triệu bài học. Có nên luôn dùng `$.lessons[*].title` cho mọi request không? Cân nhắc hiệu năng và cách chia dữ liệu.
11. TTL của RedisJSON document khác TTL riêng từng field như thế nào? Các lệnh đọc JSONPath có gia hạn TTL không?
12. Trên Redis server chỉ có lệnh `GET`/`SET`, cần kiểm tra điều gì trước khi dùng `JSON.GET` trong code Java?

**Ghi nhớ:** JSONPath là **đường dẫn chọn node bên trong một JSON document** ở một Redis key. Dùng `$` cho root, `.` cho thuộc tính, `[index]` và `[start:end]` cho mảng, `[*]` cho nhiều phần tử, `..` cho tìm kiếm đệ quy và bracket notation cho tên field đặc biệt. Đường dẫn `$` có semantics **nhiều match** nên `JSON.GET` thường trả một mảng; phải phân biệt `[]` với Redis nil và JSON null. RedisJSON yêu cầu server hỗ trợ `JSON.*`, còn mô hình dữ liệu, TTL, hiệu năng, cập nhật đồng thời và quyền truy cập vẫn cần thiết kế rõ ràng trước khi dùng trong production.
