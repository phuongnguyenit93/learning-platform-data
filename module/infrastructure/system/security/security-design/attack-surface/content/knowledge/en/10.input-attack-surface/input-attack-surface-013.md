# Untrusted deserialization

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích serialization và deserialization, đồng thời xác định vì sao dữ liệu nhận từ bên ngoài phải được xem là không đáng tin.
- Nhận diện các điểm deserialization trong API, hàng đợi, cache, upload, session, import/export và giao tiếp giữa các dịch vụ.
- Phân biệt rủi ro của định dạng dữ liệu thuần với định dạng có khả năng khôi phục object, kiểu động hoặc gọi constructor.
- Nhận diện nguy cơ remote code execution (RCE), gadget chain, type confusion, bypass kiểm soát và denial of service.
- Chọn parser và thư viện an toàn, giới hạn kiểu dữ liệu, xác thực schema và kiểm soát kích thước/độ sâu.
- Thiết kế trust boundary, kiểm tra tính toàn vẹn, quản lý phiên bản và xử lý lỗi cho dữ liệu được deserialize.
- Kiểm thử và giám sát các điểm deserialization trong phạm vi được phê duyệt.

## 1. Serialization và deserialization là gì?

**Serialization** là quá trình chuyển dữ liệu hoặc trạng thái trong bộ nhớ thành một biểu diễn có thể lưu trữ hoặc truyền đi, chẳng hạn JSON, XML, YAML, Protocol Buffers hoặc định dạng nhị phân riêng.

**Deserialization** là quá trình đọc biểu diễn đó và chuyển nó trở lại thành dữ liệu, cấu trúc hoặc object mà ứng dụng có thể sử dụng.

Ví dụ, một dịch vụ có thể serialize thông tin đơn hàng thành JSON trước khi đưa vào message queue. Worker nhận message sẽ deserialize JSON thành cấu trúc dữ liệu để tiếp tục xử lý. Một ứng dụng khác có thể serialize session vào cache rồi đọc lại ở request tiếp theo.

Deserialization là thao tác phổ biến và cần thiết. Rủi ro xuất hiện khi ứng dụng xử lý dữ liệu do bên không đáng tin kiểm soát bằng parser có khả năng tạo object phức tạp, khôi phục kiểu tùy ý, gọi constructor hoặc kích hoạt hành vi phụ trong quá trình đọc.

Một số định dạng chủ yếu biểu diễn dữ liệu đơn giản. Một số định dạng hoặc thư viện có thể khôi phục object theo tên lớp, kiểu động, tham chiếu và trạng thái nội bộ. Sự khác biệt này ảnh hưởng lớn tới mức độ rủi ro.

### 1.1. Vì sao dữ liệu không đáng tin có thể nguy hiểm?

Khi deserialize, ứng dụng không chỉ đọc byte. Nó có thể:

- Cấp phát object và cấu trúc lồng nhau.
- Chọn kiểu dữ liệu hoặc lớp theo thông tin trong payload.
- Gọi constructor, setter, hook hoặc callback theo hành vi của thư viện.
- Khôi phục tham chiếu giữa các object.
- Phân tích cấu trúc phức tạp, archive hoặc biểu thức.
- Kích hoạt logic ở các bước tiếp theo khi object được sử dụng.

Nếu người gửi kiểm soát cấu trúc hoặc kiểu được khôi phục, dữ liệu có thể làm ứng dụng thực hiện hành vi ngoài dự kiến. Trong một số hệ sinh thái, các lớp có sẵn trong ứng dụng hoặc dependency tạo thành gadget chain: chuỗi hành vi được kích hoạt khi object được khôi phục hoặc sử dụng, có thể dẫn tới thực thi mã, truy cập tệp hoặc hành động trái phép.

Ngay cả khi parser không thực thi mã, dữ liệu quá lớn, lồng quá sâu hoặc có cấu trúc gây tốn tài nguyên vẫn có thể làm cạn CPU, memory, stack hoặc disk.

### 1.2. Deserialization là một phần của attack surface

Các điểm thường gặp gồm:

- API nhận JSON, XML, YAML hoặc payload nhị phân.
- Message queue, event bus, stream và webhook.
- Cache, session store và dữ liệu lưu giữa các request.
- Upload/import tệp cấu hình, tài liệu, backup hoặc dữ liệu nghiệp vụ.
- RPC và giao tiếp service-to-service.
- Cookie hoặc token mang trạng thái được serialize.
- Job scheduler, worker và tác vụ batch.
- Công cụ quản trị, plugin, extension và hệ thống tích hợp.
- Cơ chế đọc object từ database hoặc kho lưu trữ.

Không chỉ endpoint Internet mới cần kiểm tra. Một message nội bộ có thể bắt nguồn từ input công khai; cache có thể bị ghi bởi một service khác; queue có thể chứa message cũ từ phiên bản ứng dụng trước.

## 2. Trust boundary và nguồn dữ liệu

Cần xác định ai có thể tạo, sửa, chuyển tiếp hoặc phát lại dữ liệu trước khi ứng dụng deserialize.

### 2.1. Nguồn dữ liệu

| Nguồn | Ví dụ | Điều cần xác minh |
|---|---|---|
| Client công khai | Browser, mobile app, API consumer | Người gửi có thể kiểm soát toàn bộ body và metadata |
| Đối tác | Webhook, file import, API integration | Danh tính, chữ ký, schema và quyền gửi |
| Message broker | Queue, topic, event stream | Producer, consumer, ACL, retention và message replay |
| Cache/session | Redis hoặc distributed cache | Thành phần nào có quyền ghi, key namespace và integrity |
| Storage/file | JSON, XML, YAML, backup, archive | Nguồn gốc, định dạng, parser và quyền sửa |
| Service nội bộ | RPC hoặc payload từ workload khác | Workload identity, quyền và khả năng bị xâm nhập |
| Configuration pipeline | Deployment manifest, plugin config | Người phê duyệt, provenance và tính toàn vẹn |

Một nguồn nằm trong mạng riêng không tự động đáng tin. Cần theo dấu nguồn gốc dữ liệu và các thành phần có quyền ghi vào nó.

### 2.2. Trust boundary trong luồng

Ví dụ, một API nhận JSON rồi đưa message vào queue. Worker đọc message và tạo object nghiệp vụ. Các ranh giới gồm:

1. Client sang API gateway.
2. Gateway sang service nhận request.
3. Service sang message broker.
4. Broker sang worker.
5. Worker sang database hoặc dịch vụ khác.

Mỗi ranh giới cần xác định authentication, authorization, schema, phiên bản, integrity và giới hạn tài nguyên. Không giả định dữ liệu đã được kiểm tra ở API thì mọi consumer về sau có thể bỏ qua xác minh. Message có thể được tạo bởi producer khác hoặc được phát lại từ nguồn cũ.

### 2.3. Phân loại dữ liệu

Nên phân biệt:

- **Trusted internal data:** dữ liệu được tạo và bảo vệ trong một miền có kiểm soát, với quyền ghi rõ ràng.
- **Untrusted external data:** dữ liệu từ người dùng, đối tác hoặc nguồn không kiểm soát.
- **Derived data:** dữ liệu đã được biến đổi từ nguồn khác nhưng vẫn có thể mang nội dung không đáng tin.
- **Authenticated data:** dữ liệu có nguồn gửi được xác minh.
- **Integrity-protected data:** dữ liệu có cơ chế phát hiện sửa đổi.

Dữ liệu có chữ ký hoặc MAC vẫn cần kiểm tra schema và giới hạn. Tính toàn vẹn không chứng minh nội dung an toàn hoặc phù hợp với nghiệp vụ.

## 3. Các nhóm rủi ro của untrusted deserialization

| Nhóm rủi ro | Mô tả | Tác động |
|---|---|---|
| Arbitrary object instantiation | Payload điều khiển kiểu hoặc lớp được khôi phục | Tạo object ngoài dự kiến, kích hoạt hành vi nguy hiểm |
| Gadget chain | Các hành vi có sẵn trong lớp/dependency kết hợp khi deserialize hoặc sử dụng object | Có thể dẫn tới RCE hoặc thao tác trái phép |
| Type confusion | Dữ liệu được diễn giải thành kiểu không đúng hợp đồng | Bypass kiểm tra, logic sai hoặc lỗi bảo mật |
| Unsafe callbacks/hooks | Parser gọi constructor, setter, hook hoặc callback có side effect | Ghi tệp, gọi mạng hoặc thay đổi trạng thái ngoài dự kiến |
| Validation bypass | Kiểm tra chỉ áp dụng cho một kiểu hoặc đường xử lý | Object nguy hiểm đi qua luồng khác |
| Denial of service | Payload lớn, lồng sâu, tham chiếu vòng hoặc cấu trúc phức tạp | Cạn CPU, memory, stack hoặc disk |
| Prototype pollution | Dữ liệu object làm thay đổi thuộc tính kế thừa trong runtime hỗ trợ prototype | Thay đổi hành vi hoặc điều kiện kiểm tra |
| Data tampering | Object được khôi phục với giá trị nội bộ do người gửi điều khiển | Thay đổi role, owner, giá, trạng thái hoặc quyền |
| Parser differential | Hai lớp phân tích cùng payload theo cách khác nhau | Kiểm tra ở lớp này không khớp cách dùng ở lớp khác |
| Information disclosure | Lỗi parser hoặc object hook tiết lộ đường dẫn, cấu hình hoặc dữ liệu | Lộ thông tin nội bộ |

RCE là một hậu quả nghiêm trọng nhưng không phải rủi ro duy nhất. Một payload có thể chỉ thay đổi role hoặc trạng thái nghiệp vụ mà không thực thi mã vẫn gây tác động lớn.

## 4. Object deserialization và gadget chain

### 4.1. Object graph

Một object có thể chứa object khác, tham chiếu, collection và metadata về kiểu. Khi khôi phục object graph, thư viện có thể phải tạo nhiều instance theo cấu trúc do payload mô tả.

Nếu ứng dụng cho phép payload chỉ định kiểu tùy ý, người gửi có thể chọn các lớp có sẵn trong runtime hoặc dependency. Một số lớp có hành vi tự động khi được tạo, khôi phục hoặc truy cập.

### 4.2. Gadget chain

Gadget là một đoạn hành vi có sẵn trong một lớp hoặc thư viện. Gadget chain là chuỗi các hành vi có thể được nối với nhau để tạo tác động không mong muốn khi object được deserialize hoặc sử dụng.

Rủi ro phụ thuộc vào:

- Những lớp nào có mặt trên classpath hoặc runtime.
- Cách thư viện serialization khôi phục kiểu và trạng thái.
- Constructor, callback, setter hoặc method có side effect.
- Quyền của process đang deserialize.
- Khả năng truy cập filesystem, network, secret và dịch vụ nội bộ.
- Phiên bản framework và dependency.

Không thể kết luận một hệ thống an toàn chỉ vì ứng dụng không tự viết lớp nguy hiểm. Dependency có thể mang theo lớp có hành vi nhạy cảm.

### 4.3. Giảm rủi ro

- Không deserialize object graph tùy ý từ nguồn không đáng tin.
- Dùng cấu trúc dữ liệu thuần hoặc DTO được định nghĩa rõ.
- Giới hạn kiểu được phép theo allowlist khi không thể loại bỏ cơ chế object serialization.
- Tránh constructor, setter hoặc callback có side effect trong quá trình khôi phục dữ liệu.
- Cập nhật framework và dependency; loại bỏ lớp không cần thiết.
- Chạy parser trong process hoặc sandbox có quyền tối thiểu khi phải xử lý định dạng phức tạp.
- Không để worker deserialize có quyền quản trị hệ thống hoặc truy cập secret rộng.

## 5. JSON: định dạng dữ liệu không có nghĩa là tự động an toàn

JSON thường phù hợp cho API vì biểu diễn object, array, string, number, boolean và null. Parser JSON chuẩn thường tạo cấu trúc dữ liệu cơ bản, không tự khôi phục lớp tùy ý như một số cơ chế native object serialization.

Tuy nhiên, JSON vẫn có thể gây rủi ro:

- Payload quá lớn hoặc lồng quá sâu gây cạn tài nguyên.
- Duplicate key có thể được parser xử lý khác nhau.
- Schema không chặt làm xuất hiện thuộc tính ngoài dự kiến.
- Giá trị kiểu sai được ép kiểu hoặc diễn giải khác nhau.
- Object được merge vào cấu trúc runtime có thể gây prototype pollution.
- Dữ liệu hợp lệ về JSON vẫn có thể gây SQL injection, XSS hoặc mass assignment ở bước sử dụng.

### 5.1. Schema validation

Xác định schema cho mỗi endpoint hoặc message type:

- Các trường bắt buộc và tùy chọn.
- Kiểu dữ liệu, min/max, precision và độ dài.
- Enum và pattern được hỗ trợ.
- Giới hạn số phần tử, độ sâu và kích thước.
- Chính sách trường không nhận diện.
- Quy tắc phiên bản và tương thích.

Với dữ liệu nhạy cảm, từ chối trường ngoài hợp đồng hoặc bỏ qua chúng theo policy được định nghĩa rõ. Không tự động bind JSON vào domain model có thuộc tính nội bộ.

### 5.2. Duplicate keys và parser consistency

Một JSON object có thể chứa cùng key nhiều lần. Parser khác nhau có thể chọn giá trị đầu, giá trị cuối hoặc báo lỗi. Nếu gateway kiểm tra một giá trị còn backend sử dụng giá trị khác, validation có thể bị bypass.

Với trường quan trọng, dùng parser có hành vi xác định và từ chối duplicate key nếu có thể. Đảm bảo mọi lớp sử dụng cùng quy tắc.

### 5.3. Prototype pollution

Trong JavaScript, cần thận trọng khi merge object không tin cậy vào object cấu hình hoặc object có prototype. Chỉ nhận các thuộc tính đã cho phép, dùng cấu trúc dữ liệu an toàn và tránh các thao tác merge đệ quy không kiểm soát. Không dùng dữ liệu request làm cấu hình runtime hoặc quyền truy cập.

## 6. YAML và cấu hình loader

YAML hỗ trợ kiểu dữ liệu phong phú, anchor, alias và tag. Một số loader có thể tạo object đặc biệt hoặc khôi phục kiểu theo tag. Hành vi phụ thuộc thư viện và chế độ loader.

### 6.1. Safe loading

Khi đọc YAML từ nguồn không đáng tin, dùng safe loader của thư viện và cấu hình phiên bản được duy trì. Safe loader thường giới hạn kiểu được tạo ở tập dữ liệu cơ bản thay vì cho phép khôi phục object tùy ý.

Ví dụ Python với PyYAML:

~~~python
import yaml

with open("settings.yml", "r", encoding="utf-8") as stream:
    data = yaml.safe_load(stream)
~~~

Ví dụ này chỉ minh họa việc chọn safe loader. Sau khi load vẫn phải kiểm tra schema, kiểu, kích thước, độ sâu và giá trị được phép. Không dùng loader không an toàn cho dữ liệu người dùng hoặc file import từ nguồn bên ngoài.

### 6.2. Anchor, alias và cấu trúc lồng

Alias hoặc cấu trúc lặp có thể làm tăng lượng dữ liệu sau khi mở rộng. Giới hạn kích thước đầu vào, số node, độ sâu và thời gian parse. Kiểm tra cấu hình thư viện để hiểu cách xử lý alias và giới hạn tài nguyên.

### 6.3. Cấu hình có đặc quyền

Nếu YAML điều khiển quyền, endpoint, plugin hoặc lệnh triển khai, cần xác minh nguồn, phê duyệt thay đổi và kiểm tra schema nghiêm ngặt. Một file cấu hình hợp lệ về cú pháp vẫn có thể mở quyền hoặc thay đổi trust boundary ngoài ý muốn.

## 7. XML và parser an toàn

XML có cấu trúc cây, namespace, entity và khả năng tham chiếu tài nguyên bên ngoài. Cấu hình parser không an toàn có thể dẫn tới XML External Entity (XXE), truy cập file local, SSRF hoặc tiêu thụ tài nguyên lớn.

### 7.1. External entities và DTD

Nếu ứng dụng không cần DTD hoặc external entity, tắt chúng trong parser. Không cho parser tự tải tài nguyên từ file hoặc URL do payload chỉ định. Nếu cần hỗ trợ tính năng XML đặc biệt, giới hạn nguồn và dùng thư viện có cấu hình bảo mật rõ.

### 7.2. Giới hạn parser

- Giới hạn kích thước document.
- Giới hạn độ sâu và số node.
- Giới hạn entity expansion hoặc tắt entity expansion không cần thiết.
- Giới hạn thời gian và memory.
- Không cho parser truy cập network hoặc filesystem ngoài yêu cầu.
- Kiểm tra namespace và schema theo hợp đồng.
- Tránh dùng schema hoặc DTD tải động từ nguồn không tin cậy.

### 7.3. XML không phải dữ liệu đáng tin chỉ vì có schema

Schema validation xác nhận cấu trúc và kiểu theo schema. Nó không chứng minh sender có quyền gửi dữ liệu, nội dung không gây hại hoặc giá trị phù hợp với nghiệp vụ. Cần xác thực nguồn, authorization và business validation riêng.

## 8. Định dạng nhị phân và serialization native

### 8.1. Java native serialization

Java native serialization có thể khôi phục object graph theo class metadata. Deserialize dữ liệu không tin cậy bằng cơ chế này có nguy cơ gadget chain và thực thi hành vi ngoài dự kiến.

Ưu tiên định dạng dữ liệu đơn giản và DTO rõ ràng thay cho native object serialization qua ranh giới tin cậy. Nếu legacy system bắt buộc dùng, giới hạn lớp được phép bằng cơ chế filtering phù hợp, kiểm tra stream size/depth/reference, loại bỏ class không cần và chạy với quyền tối thiểu. Bộ lọc lớp là lớp giảm thiểu, không thay thế thiết kế tránh deserialize dữ liệu không tin cậy.

### 8.2. Python pickle

Pickle có thể gọi hành vi khi khôi phục object. Không dùng `pickle.loads` hoặc `pickle.load` trên dữ liệu do người dùng, đối tác hoặc nguồn không xác thực cung cấp. Dùng JSON, định dạng dữ liệu thuần hoặc schema-based format khi cần trao đổi dữ liệu.

Nếu pickle chỉ được dùng trong một ranh giới nội bộ, cần bảo vệ quyền ghi vào nguồn, xác thực provenance, giới hạn process và xem xét rủi ro khi cache/storage bị xâm nhập. Không coi dữ liệu trong cache là đáng tin chỉ vì nó nằm trong mạng riêng.

### 8.3. PHP serialization

PHP `unserialize` có thể khôi phục object và kích hoạt magic method như `__wakeup` hoặc `__unserialize` tùy class. Tránh dùng với dữ liệu không tin cậy. Ưu tiên JSON hoặc định dạng dữ liệu thuần; nếu phải hỗ trợ legacy, giới hạn class được phép, xác thực nguồn và rà soát magic method cùng dependency.

### 8.4. .NET BinaryFormatter

BinaryFormatter không an toàn với dữ liệu không tin cậy và đã bị đánh dấu obsolete trong nền tảng .NET hiện đại. Không dùng nó cho dữ liệu từ client, file import, queue hoặc nguồn bên ngoài. Chuyển sang định dạng dữ liệu có schema như JSON hoặc Protocol Buffers, với DTO và validation rõ ràng.

### 8.5. Node.js và object reconstruction

JSON parsing thường tạo object dữ liệu cơ bản, nhưng rủi ro xuất hiện khi ứng dụng merge input vào object có prototype, gọi constructor theo tên từ payload hoặc dùng thư viện khôi phục class tùy ý. Không dùng `eval` hoặc cơ chế tương đương để biến dữ liệu thành mã. Chỉ map các trường được phép vào object ứng dụng do server kiểm soát.

## 9. Protocol Buffers và schema-based formats

Protocol Buffers, Avro và các định dạng tương tự dùng schema để xác định kiểu trường và cách biểu diễn dữ liệu. Chúng có thể giảm sự mơ hồ so với object serialization tùy ý, nhưng vẫn cần validation và giới hạn.

Các điểm cần xem xét:

- Schema version và compatibility giữa producer/consumer.
- Unknown field và cách phiên bản cũ xử lý dữ liệu mới.
- Giới hạn kích thước message, số repeated field và độ sâu.
- Kiểu số, enum và giá trị mặc định.
- Authorization cho từng message và nguồn producer.
- Parser version, resource limits và error handling.

Schema không thay thế authorization. Một message có schema hợp lệ vẫn có thể yêu cầu thay đổi account, role hoặc trạng thái mà producer không được phép thực hiện.

### 9.1. Versioning

Gắn phiên bản schema hoặc message type rõ ràng. Consumer cần xác định phiên bản được hỗ trợ và hành vi với phiên bản không nhận diện. Không đoán phiên bản dựa trên cấu trúc ngẫu nhiên hoặc fallback sang parser khác.

### 9.2. Unknown fields

Xác định unknown field được bỏ qua hay từ chối. Với message điều khiển quyền hoặc giao dịch nhạy cảm, từ chối trường ngoài hợp đồng có thể giúp tránh hiểu sai. Với hệ thống cần forward compatibility, có thể giữ unknown field nhưng không được thực thi hoặc diễn giải chúng như quyền.

## 10. Integrity, authenticity và provenance

Tính toàn vẹn và nguồn gốc giúp xác định dữ liệu có bị sửa đổi hoặc đến từ producer được phép hay không. Tuy nhiên, chúng không thay thế parser an toàn.

### 10.1. Message authentication

Có thể dùng TLS, message authentication code (MAC), chữ ký số hoặc cơ chế broker authentication để bảo vệ message giữa producer và consumer.

Kiểm tra:

- Producer identity được xác minh.
- Chữ ký/MAC bao phủ đúng nội dung và metadata cần bảo vệ.
- Key được quản lý, rotation và revoke.
- Timestamp, nonce hoặc message ID hỗ trợ chống replay.
- Audience hoặc consumer được ràng buộc nếu cần.
- Key không được lấy từ chính payload chưa xác minh.

### 10.2. Không đồng nhất chữ ký với nội dung an toàn

Một message có chữ ký hợp lệ vẫn có thể chứa:

- Dữ liệu sai schema.
- Giá trị vượt giới hạn nghiệp vụ.
- Kiểu hoặc trường không được phép.
- Nội dung gây parser DoS.
- Lệnh hoặc URL không được phép.
- Yêu cầu vượt quyền của producer.

Do đó, sau khi xác minh nguồn và integrity, vẫn phải parse bằng parser an toàn, validate schema và kiểm tra authorization.

### 10.3. Provenance và chuỗi xử lý

Ghi lại nguồn tạo, service producer, phiên bản schema, thời gian, message ID và đường đi qua queue hoặc storage. Khi một payload được chuyển tiếp, bảo toàn metadata nguồn gốc nhưng không tin các trường provenance do client tự khai báo.

## 11. Deserialization trong queue, cache và session

### 11.1. Message queue

Queue có thể chứa message từ nhiều producer và consumer. Cần:

- ACL theo producer/consumer và topic.
- Schema registry hoặc hợp đồng message được quản lý.
- Xác minh identity và nguồn gốc message.
- Giới hạn message size, batch size, retry và retention.
- Chống replay hoặc xử lý lặp theo message ID/idempotency.
- Cách ly message lỗi vào dead-letter queue có kiểm soát.
- Không deserialize native object từ producer không đáng tin.

Một message từng hợp lệ có thể trở nên không hợp lệ khi schema hoặc business state thay đổi. Consumer cần xử lý version và trạng thái hiện tại.

### 11.2. Cache

Cache thường được xem là dữ liệu nội bộ, nhưng nhiều service có thể ghi cùng cache hoặc cache có thể bị truy cập qua network. Nếu cache chứa serialized object, quyền ghi cache tương đương khả năng đưa dữ liệu vào luồng deserialization.

Tách namespace, credential và quyền theo service; hạn chế ghi tùy ý; xác thực dữ liệu nếu có ranh giới tin cậy; đặt TTL; và không dùng cache làm nguồn có thẩm quyền cho role hoặc quyền nhạy cảm nếu chưa có kiểm tra.

### 11.3. Session

Session được lưu trong cookie, database hoặc distributed store. Nếu session payload được serialize, cần bảo vệ tính toàn vẹn và nguồn phát hành. Không deserialize object tùy ý từ cookie do client kiểm soát. Với cookie stateless, dùng cơ chế ký hoặc mã hóa đã được thư viện hỗ trợ, kiểm tra version, expiry và audience/context.

Không đưa quyền đặc biệt vào session mà không có cơ chế thu hồi hoặc kiểm tra trạng thái khi cần.

## 12. Giới hạn tài nguyên và parser hardening

Ngay cả parser không tạo object tùy ý vẫn có thể bị lạm dụng để gây denial of service.

### 12.1. Giới hạn cần áp dụng

- Kích thước tối đa của raw input.
- Độ sâu nesting và số node/object.
- Số phần tử array/repeated field.
- Độ dài string và key.
- Số tham chiếu và kích thước object graph nếu định dạng hỗ trợ.
- Kích thước sau giải nén.
- Thời gian parse và CPU budget.
- Memory, stack và disk quota.
- Số message đồng thời và concurrency của worker.

Giới hạn cần được áp dụng trước và trong quá trình parse nếu thư viện hỗ trợ. Chỉ kiểm tra sau khi đã tạo toàn bộ object graph có thể quá muộn.

### 12.2. Compression và archive

Nếu dữ liệu được nén, giới hạn cả compressed size lẫn decompressed size. Archive có thể chứa nhiều entry, đường dẫn bất thường hoặc cấu trúc lồng nhau. Không giải nén vào đường dẫn do payload quyết định; dùng vùng làm việc riêng và kiểm tra path containment.

### 12.3. Timeout và cancellation

Đặt deadline cho parser và worker. Khi vượt thời hạn, dừng xử lý và giải phóng tài nguyên. Retry có giới hạn; không để message độc hại tạo vòng lặp retry vô hạn.

### 12.4. Isolation

Với định dạng phức tạp hoặc parser có lịch sử lỗi, xử lý trong process/container riêng với quyền tối thiểu, filesystem hạn chế và egress network bị chặn nếu không cần. Isolation giảm tác động khi parser bị khai thác nhưng không thay thế cập nhật thư viện và validation.

## 13. Lỗi parser và xử lý an toàn

Parser có thể thất bại do dữ liệu sai định dạng, phiên bản không tương thích, thiếu trường hoặc cấu trúc vượt giới hạn.

Quy tắc:

- Fail closed: dữ liệu không parse hoặc không validate được thì không đưa vào xử lý nghiệp vụ.
- Không tự động fallback sang parser yếu hơn hoặc chế độ unsafe.
- Không bỏ qua lỗi signature hoặc integrity để tiếp tục.
- Không trả stack trace, classpath, đường dẫn tệp hoặc secret cho client.
- Phân biệt malformed, unsupported, integrity failure và resource limit.
- Giữ correlation ID để truy vết.
- Đưa message lỗi vào quarantine/dead-letter queue theo policy.
- Có giới hạn retry và cơ chế ngăn message lỗi gây vòng lặp.

Không ghi toàn bộ payload vào log khi có thể chứa token, PII hoặc dữ liệu nhạy cảm. Nếu cần giữ bằng chứng, dùng kho lưu trữ kiểm soát truy cập, mã hóa và retention rõ ràng.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện nên ghi

- Parser, format và phiên bản thư viện.
- Source identity, producer/client và consumer/service.
- Message ID, request ID hoặc correlation ID.
- Schema version và loại message.
- Kết quả parse, validation và integrity check.
- Lý do từ chối theo mã lỗi an toàn.
- Kích thước, độ sâu hoặc số phần tử ở mức cần thiết.
- Thời gian parse và tài nguyên tiêu thụ.
- Dead-letter, retry, quarantine và thay đổi policy.

Không ghi secret, raw credential hoặc toàn bộ payload nhạy cảm.

### 14.2. Dấu hiệu cần cảnh báo

- Tăng đột biến parse error hoặc message bị đưa vào dead-letter.
- Thời gian parse hoặc memory usage vượt baseline.
- Message có kích thước, độ sâu hoặc số tham chiếu bất thường.
- Producer không được phép gửi tới topic.
- Schema version hoặc message type ngoài danh sách.
- Class/type không được phép xuất hiện trong legacy serialization.
- Parser hoặc dependency có advisory bảo mật chưa được xử lý.
- Cache/session có thay đổi bất thường hoặc nguồn ghi không xác định.
- Nhiều worker bị restart hoặc queue backlog tăng đột biến.

### 14.3. Ứng phó sự cố

1. Xác định parser, service, queue/topic, cache hoặc endpoint bị ảnh hưởng.
2. Giữ log, message ID, schema version, checksum và nguồn producer.
3. Cách ly message hoặc nguồn ghi nghi vấn.
4. Xác định payload đã được deserialize ở đâu và có side effect nào xảy ra.
5. Kiểm tra quyền process, filesystem, network, secret và service account.
6. Thu hồi credential hoặc producer identity bị lộ.
7. Vá parser/dependency, tắt unsafe deserialization hoặc áp dụng allowlist.
8. Rà soát message replay, cache và dữ liệu đã lưu.
9. Xác minh các consumer khác không còn chấp nhận định dạng hoặc class nguy hiểm.
10. Cập nhật inventory, threat model và quy trình kiểm thử.

Nếu có dấu hiệu RCE, xử lý như sự cố xâm nhập host/workload: đánh giá phạm vi thực thi, credential có thể bị truy cập và đường di chuyển ngang.

## 15. Kiểm thử untrusted deserialization có phạm vi

Kiểm thử phải xác định rõ ứng dụng, endpoint, queue/topic, cache, định dạng, parser, phiên bản, môi trường và giới hạn tài nguyên. Chỉ dùng dữ liệu thử nghiệm vô hại trong môi trường được phê duyệt. Không gửi payload khai thác tới hệ thống hoặc dependency của bên thứ ba ngoài phạm vi.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Format allowlist | Định dạng ngoài hợp đồng | Bị từ chối |
| Schema | Thiếu trường, sai kiểu, trường dư | Xử lý theo policy; không bind trường nhạy cảm |
| Type handling | Type/class không được phép | Bị từ chối hoặc không được khôi phục |
| Parser safety | YAML/XML parser dùng chế độ an toàn | Không khởi tạo object tùy ý hoặc truy cập tài nguyên ngoài |
| XML entities | External entity/DTD không cần thiết | Bị tắt hoặc giới hạn |
| Object graph | Tham chiếu, nesting hoặc node vượt giới hạn | Bị từ chối có kiểm soát |
| Size | Payload hoặc decompressed size vượt ngưỡng | Bị từ chối trước khi cạn tài nguyên |
| Duplicate fields | JSON/XML có field trùng hoặc mơ hồ | Parser có hành vi xác định; từ chối nếu cần |
| Integrity | Chữ ký/MAC sai hoặc producer không tin cậy | Bị từ chối |
| Replay | Message ID hoặc session payload bị phát lại | Phát hiện hoặc xử lý idempotent |
| Legacy serialization | Java/PHP/.NET/Python native format từ nguồn không tin cậy | Không deserialize hoặc bị giới hạn chặt theo policy |
| Error handling | Parser lỗi hoặc timeout | Fail closed, không lộ chi tiết nội bộ |
| Queue | Producer ngoài allowlist hoặc message lỗi lặp | Bị chặn/cách ly, retry có giới hạn |
| Logging | Payload có secret hoặc PII | Không ghi raw payload/credential |
| Dependency | Parser version có lỗ hổng đã biết | Có owner và kế hoạch nâng cấp |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thay parser, serializer hoặc framework.
- Thêm định dạng, plugin hoặc schema version.
- Thay đổi queue, cache, session store hoặc import pipeline.
- Cho phép type metadata hoặc polymorphic deserialization.
- Thay đổi giới hạn kích thước, độ sâu hoặc timeout.
- Thay đổi quyền ghi vào storage hoặc message broker.
- Thay đổi cách xác minh signature, MAC hoặc provenance.
- Nâng cấp dependency có ảnh hưởng tới hành vi deserialize.

Mỗi phát hiện cần gắn với nguồn dữ liệu, parser, phiên bản, consumer, bằng chứng, owner và kết quả xác minh lại.

## 16. Ví dụ: worker xử lý message đơn hàng

Giả sử API nhận đơn hàng dạng JSON rồi đưa message vào queue. Worker deserialize message, kiểm tra và ghi đơn hàng vào database.

### 16.1. Hợp đồng message

Message chỉ gồm các trường nghiệp vụ được hỗ trợ:

- message_id: định danh duy nhất.
- schema_version: phiên bản schema.
- customer_reference: tham chiếu khách hàng.
- items: danh sách product ID và quantity.
- requested_at: thời điểm yêu cầu.

Các trường như `is_admin`, `approved`, `unit_price`, `tenant_id` hoặc quyền xử lý không được lấy trực tiếp từ message nếu chúng phải do server xác định.

### 16.2. Luồng xử lý

1. API xác thực caller và authorization trên customer/order context.
2. API kiểm tra schema, kiểu, giới hạn kích thước và giá trị.
3. Producer gửi message với identity được broker xác minh.
4. Worker xác minh nguồn message và schema version.
5. Worker parse JSON bằng parser chuẩn, giới hạn depth và size.
6. Worker kiểm tra message ID, duplicate và idempotency.
7. Worker lấy giá và trạng thái khách hàng từ nguồn có thẩm quyền.
8. Worker áp dụng business rule trong transaction.
9. Worker ghi kết quả và audit event.
10. Message không hợp lệ được đưa vào dead-letter queue theo policy, không retry vô hạn.

### 16.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Producer | Authentication, authorization và schema |
| Broker | ACL, topic isolation, retention và message size |
| Integrity | TLS, producer identity hoặc chữ ký/MAC khi cần |
| Parser | JSON parser chuẩn, giới hạn depth/size và duplicate key policy |
| Domain | DTO allowlist, business validation và object authorization |
| Processing | Idempotency, transaction và retry limit |
| Operations | Dead-letter, logging, alert và incident response |

Ví dụ này cho thấy JSON không có khả năng tự khôi phục class tùy ý trong parser chuẩn, nhưng message vẫn có thể chứa dữ liệu giả, trường dư, giá trị vượt giới hạn hoặc được phát lại. Kiểm soát cần áp dụng từ producer tới consumer.

## 17. Sai lầm thường gặp

- **Deserialize object tùy ý từ nguồn ngoài:** mở đường cho gadget chain và hành vi không mong muốn.
- **Coi mạng nội bộ là nguồn đáng tin:** bỏ qua producer bị xâm nhập hoặc cache/queue có nhiều writer.
- **Chỉ xác minh chữ ký:** message được ký vẫn có thể sai schema hoặc chứa yêu cầu vượt quyền.
- **Dùng safe loader nhưng bỏ qua schema:** dữ liệu có thể vẫn làm thay đổi quyền hoặc trạng thái nghiệp vụ.
- **Tin JSON luôn an toàn:** bỏ qua DoS, duplicate key, prototype pollution và mass assignment.
- **Cho phép type metadata rộng:** payload có thể chọn class ngoài hợp đồng.
- **Không giới hạn parser:** payload sâu, lớn hoặc có cấu trúc phức tạp gây cạn tài nguyên.
- **Fallback sang unsafe mode:** lỗi parser làm hệ thống chuyển sang đường xử lý yếu hơn.
- **Chỉ validate ở producer:** consumer có thể nhận message từ producer khác hoặc message cũ.
- **Không chống replay:** message hoặc serialized session có thể được sử dụng lặp.
- **Không cập nhật dependency:** parser có lỗ hổng đã biết tiếp tục được dùng.
- **Chạy parser với quyền cao:** lỗi parser có thể tác động filesystem, network hoặc secret rộng.
- **Log toàn bộ payload:** tạo thêm nơi lưu dữ liệu nhạy cảm và credential.
- **Retry vô hạn message lỗi:** một payload gây lỗi có thể làm queue backlog và tăng chi phí.

## 18. Checklist rà soát Untrusted deserialization

- [ ] Mọi điểm deserialize được kiểm kê cùng owner, nguồn dữ liệu và consumer.
- [ ] Dữ liệu từ client, đối tác, queue, cache và storage được phân loại theo trust boundary.
- [ ] Không deserialize native object hoặc object graph tùy ý từ nguồn không tin cậy.
- [ ] Định dạng và parser được allowlist theo từng endpoint/message type.
- [ ] Schema, version, kiểu, field và business rule được kiểm tra.
- [ ] Type metadata và polymorphic deserialization bị tắt hoặc giới hạn bằng allowlist chặt.
- [ ] JSON duplicate key, unknown field và prototype-sensitive merge có policy rõ.
- [ ] YAML dùng safe loader; XML tắt external entity/DTD không cần thiết.
- [ ] Java/Python/PHP/.NET native serialization được loại bỏ hoặc giới hạn theo policy legacy.
- [ ] Parser và dependency được duy trì, có quy trình cập nhật security advisory.
- [ ] Kích thước, độ sâu, số node, tham chiếu, thời gian và memory được giới hạn.
- [ ] Compressed/decompressed size và archive path được kiểm soát.
- [ ] Producer identity, integrity, provenance và replay được xác minh khi cần.
- [ ] Consumer tự xác minh dữ liệu trước khi xử lý nghiệp vụ.
- [ ] Object được khôi phục không tự cấp role, owner hoặc quyền đặc biệt.
- [ ] Parser chạy với quyền tối thiểu và isolation phù hợp.
- [ ] Lỗi parse fail closed; retry và dead-letter có giới hạn.
- [ ] Log không chứa raw payload, token, secret hoặc PII không cần thiết.
- [ ] Có cảnh báo cho parse error, resource spike, producer bất thường và dependency risk.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Untrusted deserialization xảy ra khi ứng dụng chuyển dữ liệu không đáng tin thành cấu trúc hoặc object có thể ảnh hưởng tới hành vi của hệ thống. Rủi ro tăng cao khi parser khôi phục kiểu tùy ý, gọi hook hoặc xử lý object graph phức tạp; nhưng JSON và định dạng schema-based vẫn cần giới hạn, validation và authorization. Thiết kế an toàn ưu tiên dữ liệu thuần, parser an toàn, schema rõ, type allowlist, giới hạn tài nguyên, xác minh nguồn gốc và consumer-side validation. Khi mọi điểm deserialize được kiểm kê, giám sát và kiểm thử trong phạm vi, tổ chức có thể giảm nguy cơ RCE, type confusion, data tampering và denial of service.

