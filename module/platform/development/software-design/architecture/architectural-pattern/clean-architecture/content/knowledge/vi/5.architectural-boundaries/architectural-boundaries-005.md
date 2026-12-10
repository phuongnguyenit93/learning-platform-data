# Định nghĩa điều kiện đầu vào, kết quả, lỗi và bảo đảm của một boundary

Một **boundary (ranh giới kiến trúc)** không chỉ là interface hoặc một lời gọi hàm. Nó là **hợp đồng** giữa thành phần sử dụng và thành phần cung cấp: lời gọi nào hợp lệ, kết quả có ý nghĩa gì, những tình huống thất bại nào có thể xảy ra và điều gì chắc chắn đúng sau khi thao tác kết thúc.

Trong **Clean Architecture**, xác định hợp đồng rõ ràng giúp entity, use case và chính sách nghiệp vụ không phụ thuộc vào controller HTTP, cơ sở dữ liệu hoặc framework. Adapter có thể thay đổi công nghệ, nhưng vẫn phải giữ những điều khoản mà vòng trong đã công bố. Đây là một cách áp dụng **Dependency Rule** vào thiết kế giao tiếp giữa các tầng.

Bài học thuộc chương **Ranh giới kiến trúc**. Sau khi học, bạn có thể:

- Mô tả một boundary theo bốn phần: **điều kiện đầu vào, kết quả, lỗi và bảo đảm**.
- Phân biệt điều kiện định dạng, điều kiện nghiệp vụ, điều kiện phân quyền và trách nhiệm kiểm tra của từng tầng.
- Thiết kế input/output DTO, mã lỗi ổn định và port phản ánh nhu cầu của use case.
- Phát biểu các bảo đảm về bất biến, tác động phụ, transaction, cạnh tranh và khả năng thử lại mà không hứa vượt khả năng của hệ thống.
- Viết kiểm thử hợp đồng và phát hiện các boundary làm rò rỉ kiểu của framework, ORM hoặc nhà cung cấp dịch vụ.

## 1. Boundary là nơi hai thành phần thỏa thuận hành vi

Giả sử hệ thống cho phép khách hàng đổi địa chỉ giao hàng trước khi đơn được vận chuyển. Một interface chỉ có chữ ký sau:

~~~ts
interface OrderService {
  updateAddress(orderId: string, address: string): Promise<boolean>;
}
~~~

Chữ ký này chưa trả lời được nhiều câu hỏi quan trọng:

- Ai được quyền sửa địa chỉ? `orderId` rỗng thì xử lý thế nào?
- Có thể đổi địa chỉ sau khi đơn đã giao cho đơn vị vận chuyển không?
- `true` nghĩa là địa chỉ đã lưu bền vững hay chỉ mới đưa vào hàng đợi?
- `false` nghĩa là không tìm thấy đơn, không đủ quyền, địa chỉ sai hay xảy ra xung đột?
- Hai yêu cầu gửi gần như đồng thời có thể ghi đè nhau không?
- Nếu request timeout, gọi lại có làm thay đổi dữ liệu lần thứ hai không?

Một boundary hữu ích cần làm rõ những điều đó. Khái niệm **hợp đồng** gần với *design by contract*: nêu điều kiện trước (*precondition*), điều kiện sau (*postcondition*) và bất biến (*invariant*). Tuy nhiên, trong hệ thống có I/O và lỗi, hợp đồng còn cần mô tả **kiểu kết quả, cách biểu diễn lỗi và phạm vi bảo đảm khi xảy ra sự cố**.

### 1.1. Bốn câu hỏi bắt buộc

| Thành phần hợp đồng | Câu hỏi trả lời | Ví dụ đổi địa chỉ |
| --- | --- | --- |
| **Điều kiện đầu vào** | Ai được gọi, dữ liệu dạng nào, điều kiện hợp lệ cần thỏa mãn? | Có đơn, người gọi được xác thực, địa chỉ đủ trường, có phiên bản đơn dự kiến. |
| **Kết quả** | Thành công trả về gì và mỗi trường có nghĩa gì? | Mã đơn và phiên bản mới sau khi thay đổi được lưu. |
| **Lỗi** | Có những kết quả thất bại nào, client phân biệt và xử lý ra sao? | `INVALID_INPUT`, `NOT_FOUND`, `ADDRESS_LOCKED`, `VERSION_CONFLICT`. |
| **Bảo đảm** | Khi trả về hoặc thất bại, trạng thái nào được phép xảy ra? | Không cập nhật đơn sai chủ sở hữu; không ghi đè phiên bản đã thay đổi; một lần lưu thành công tăng phiên bản đúng một đơn vị. |

**Không phải mọi bảo đảm đều có thể thực hiện bằng một interface.** Có những bảo đảm cần domain policy, transaction/locking trong adapter, chính sách retry và cả kiểm thử tích hợp với hệ thống thật.

### 1.2. Phân biệt boundary với adapter

- **Input boundary** là hợp đồng mà controller, giao diện hoặc message consumer sử dụng để gọi một use case. Application định nghĩa hợp đồng; interactor hiện thực nó.
- **Output port/boundary** là hợp đồng mà application sử dụng để yêu cầu lưu dữ liệu, lấy thời gian, gửi thông báo hoặc làm việc với dịch vụ ngoài. Adapter phía ngoài hiện thực hợp đồng.
- **DTO** mô tả dữ liệu đi qua biên, không phải entity ORM hay request của framework.
- **Adapter** ánh xạ HTTP/CLI/SQL/SDK sang các hợp đồng đó và ngược lại.
- **Composition root** khởi tạo thành phần và gắn adapter cụ thể vào các port.

~~~mermaid
flowchart TD
  subgraph EXT["Ngoài: giao thức, hạ tầng, framework"]
    H["HTTP controller"]
    DB["SQL adapter"]
    BOOT["Composition root"]
  end
  subgraph APP["Application"]
    IN["UpdateAddressInputBoundary"]
    USE["UpdateAddressInteractor"]
    OUT["OrderStore output port"]
  end
  subgraph DOM["Domain"]
    ORD["Order / Address policy"]
  end
  H --> IN
  USE -. "implements" .-> IN
  USE --> ORD
  USE --> OUT
  DB -. "implements" .-> OUT
  BOOT --> H
  BOOT --> USE
  BOOT --> DB
~~~

Các mũi tên diễn đạt **phụ thuộc trong mã nguồn**, không nhất thiết là chiều gọi hàm lúc chạy. Use case gọi `OrderStore` khi chạy, nhưng interface `OrderStore` do phía ứng dụng sở hữu; SQL adapter import/implement hợp đồng đó. Domain và use case không import thư viện SQL hoặc kiểu `HttpRequest`.

## 2. Định nghĩa điều kiện đầu vào chính xác

Điều kiện đầu vào phải đủ rõ để người gọi biết cần cung cấp gì và người hiện thực biết cần bảo vệ điều kiện nào. Đừng ghi chung “dữ liệu phải hợp lệ”, bởi đó là một lời hứa không thể kiểm chứng.

### 2.1. Chia điều kiện đầu vào thành bốn nhóm

| Nhóm | Nội dung | Nơi chịu trách nhiệm chính |
| --- | --- | --- |
| **Hình dạng / cú pháp** | Trường bắt buộc, kiểu số/string, chiều dài, định dạng ngày, kích thước payload. | Input adapter kiểm tra trước, application có thể bảo vệ hợp đồng đầu vào quan trọng. |
| **Danh tính và tin cậy** | Người gọi đã được xác thực; danh tính được lấy từ nguồn đáng tin cậy. | Authentication adapter tạo trusted actor; use case không tin ID do body tự khai. |
| **Điều kiện nghiệp vụ** | Đơn thuộc chủ sở hữu, trạng thái còn cho phép sửa, hạn mức và bất biến. | Domain hoặc use case tùy phạm vi chính sách. |
| **Điều kiện nhất quán / phiên bản** | Người gọi dựa trên phiên bản hiện tại, dữ liệu không bị thay đổi đồng thời. | Use case quy định; output port và adapter bảo đảm kiểm tra nguyên tử. |

Ví dụ, một request có thể chứa:

~~~json
{
  "expectedVersion": 5,
  "address": {
    "line1": "12 Nguyen Van A",
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

`orderId` có thể lấy từ đường dẫn; `actor.userId` **phải lấy từ ngữ cảnh xác thực đã được kiểm chứng**, không được nhận theo một trường tùy ý trong JSON. Payload trên chỉ là ví dụ minh họa; cấu trúc địa chỉ thực tế phụ thuộc quốc gia, nhà vận chuyển và quy tắc nghiệp vụ.

### 2.2. “Precondition” không có nghĩa được phép tin dữ liệu từ ngoài

Trong design by contract, precondition thường được hiểu là yêu cầu mà caller phải đáp ứng. Với **trust boundary** như HTTP hoặc event consumer, dữ liệu ngoài hệ thống vẫn có thể sai hoặc độc hại. Vì vậy:

1. Adapter kiểm tra và chuẩn hóa dữ liệu theo giao thức.
2. Use case kiểm tra các điều kiện ứng dụng cần thiết để không bị bỏ qua qua kênh khác.
3. Entity/value object duy trì các bất biến có ý nghĩa miền nghiệp vụ.
4. Nếu cần, database áp dụng constraint để bảo vệ toàn vẹn dữ liệu khi mã lỗi hoặc có đường ghi khác.

Đây không nhất thiết là logic bị nhân bản sai: các lớp có **mục đích bảo vệ khác nhau**, nhưng phải dựa trên cùng ngữ nghĩa quy tắc. Không được để adapter tuyên bố “hợp lệ” rồi làm cho domain không còn bảo vệ bất biến.

### 2.3. Ghi rõ thứ tự kiểm tra khi nó ảnh hưởng kết quả

Nếu đơn thuộc người khác, API không nên tiết lộ trạng thái thực của đơn đó. Hợp đồng có thể quy định:

- Khi không tìm thấy đơn **hoặc** người gọi không sở hữu đơn, trả cùng lỗi `NOT_FOUND`.
- Chỉ sau khi quyền được xác nhận mới trả `ADDRESS_LOCKED` hoặc `VERSION_CONFLICT`.
- Thiếu xác thực được adapter trả thành `401` trước khi gọi use case.

Đây là quyết định bảo vệ thông tin có ý nghĩa; nó cần được viết trong hợp đồng và kiểm thử, thay vì để mỗi controller tự chọn thứ tự xử lý.

## 3. Định nghĩa kết quả thay vì trả một giá trị mơ hồ

Một kết quả tốt có **kiểu dữ liệu độc lập với framework**, có thể giải thích mà không biết HTTP status hoặc cấu trúc bảng SQL.

| Cách biểu diễn | Hạn chế | Cách tốt hơn |
| --- | --- | --- |
| `boolean` | Không phân biệt nguyên nhân thất bại; `true` chưa nói lưu thành công ở mức nào. | Kết quả thành công có dữ liệu và trạng thái rõ. |
| `null` | Có thể là không tìm thấy, chưa tính toán hoặc lỗi nguồn dữ liệu. | Lỗi có mã phân biệt theo nhu cầu client. |
| Trả thẳng model của ORM | Làm lộ schema, kỹ thuật truy vấn và trường nhạy cảm. | Output DTO chỉ chứa dữ liệu client cần. |
| Trả thẳng `HttpResponse` từ use case | Application phụ thuộc giao thức cụ thể. | Use case trả kết quả trung lập; HTTP adapter ánh xạ ra giao thức. |

Ví dụ kết quả thành công:

~~~ts
export type UpdateAddressSuccess = Readonly<{
  ok: true;
  orderId: string;
  version: number; // Phiên bản sau khi cập nhật đã được ghi nhận
}>;
~~~

Hợp đồng cần nói rõ: `version` là số phiên bản mới **sau khi lưu thành công**, không phải phiên bản client đã gửi. Một output DTO không nhất thiết phải chứa toàn bộ entity; giảm dữ liệu lộ ra giúp kết quả ổn định khi persistence model thay đổi.

### 3.1. Kết quả đồng bộ, bất đồng bộ và trạng thái chờ

Không phải thao tác nào cũng hoàn tất ngay. Với background job, kết quả `ACCEPTED` chỉ nên có nghĩa “đã nhận trách nhiệm xử lý” khi có cơ chế lưu yêu cầu bền vững tương ứng, chứ không có nghĩa hành động nghiệp vụ đã hoàn thành.

Ví dụ:

| Mô hình xử lý | Kết quả được phép hứa |
| --- | --- |
| Cập nhật đồng bộ, transaction đã commit | “Đã cập nhật thành công và lưu dữ liệu theo bảo đảm của kho lưu trữ.” |
| Ghi lệnh vào hàng đợi bền vững | “Đã tiếp nhận yêu cầu; trạng thái cuối cùng cần tra cứu theo mã tác vụ.” |
| Chỉ gửi lệnh vào bộ nhớ tạm | Không thể hứa yêu cầu chắc chắn sống sót sau khi tiến trình dừng. |

Thành công trong application phải phản ánh **một mốc hoàn tất cụ thể**, không nên đánh đồng “đã gọi API” với “đã đạt hiệu ứng nghiệp vụ”.

## 4. Xây dựng taxonomy lỗi có thể dùng được

Boundary nên công bố lỗi mà **client có hành động hợp lý để xử lý**. Không cần lộ từng mã lỗi SQL, HTTP client hoặc SDK vào ứng dụng.

| Mã lỗi của use case | Ý nghĩa | Hành động client có thể làm | HTTP mapping ví dụ |
| --- | --- | --- | --- |
| `INVALID_INPUT` | Dữ liệu vi phạm hợp đồng đầu vào, chẳng hạn thiếu địa chỉ hoặc version không hợp lệ. | Sửa dữ liệu; không retry y nguyên. | `400 Bad Request` |
| `NOT_FOUND` | Không tìm thấy đơn hoặc người gọi không được thấy đơn đó. | Dừng thao tác; hiển thị thông báo chung. | `404 Not Found` |
| `ADDRESS_LOCKED` | Trạng thái nghiệp vụ không cho đổi địa chỉ. | Hiển thị quy tắc; chọn quy trình hỗ trợ khác. | `409 Conflict` |
| `VERSION_CONFLICT` | Phiên bản của client đã cũ hoặc bị thay đổi cạnh tranh. | Tải trạng thái mới, xác nhận lại ý định, rồi thử lại có điều kiện. | `409 Conflict` |
| `DEPENDENCY_UNAVAILABLE` | Kho dữ liệu hoặc dịch vụ phụ thuộc tạm thời không dùng được. | Retry có kiểm soát / báo tạm thời gián đoạn. | `503 Service Unavailable` |

Các mã HTTP chỉ là **mapping tại HTTP adapter**, không thuộc hợp đồng domain. CLI có thể in thông điệp khác, message consumer có thể retry hoặc đưa vào dead-letter queue theo chính sách riêng.

### 4.1. Lỗi có thể dự kiến và lỗi lập trình

Hai kiểu lỗi cần được xử lý khác nhau:

- **Lỗi dự kiến** là một phần bình thường của nghiệp vụ hoặc phụ thuộc I/O: không tìm thấy đơn, trạng thái bị khóa, version cũ, kho lưu trữ tạm lỗi. Có thể biểu diễn bằng kết quả kiểu `Result`, mã lỗi hoặc exception có tên rõ ràng.
- **Lỗi lập trình / bất thường không dự kiến** như truy cập biến chưa khởi tạo, ánh xạ dữ liệu hỏng hoặc vi phạm invariant nội bộ cần được ghi nhận và xử lý ở biên vận hành. Không nên bắt mọi exception rồi trả `INVALID_INPUT`, vì như vậy che giấu lỗi hệ thống.

Một boundary có thể dùng kết quả phân biệt (*discriminated union*) cho lỗi nghiệp vụ, đồng thời dùng exception được định nghĩa rõ cho hỏng phụ thuộc. Điều quan trọng là hợp đồng **nhất quán, có tài liệu và có kiểm thử**.

### 4.2. Thông tin lỗi phải có mức tiết lộ phù hợp

Không trả SQL query, connection string, stack trace, token hoặc thông tin riêng của đơn hàng trong payload lỗi. Nếu cần quan sát kỹ thuật, giữ mã tương quan (*correlation ID*) để đối chiếu log nội bộ.

Một API nên ưu tiên mã máy đọc được như `VERSION_CONFLICT`, còn thông điệp hiển thị do presenter hoặc giao diện lựa chọn. Ngôn ngữ thông báo có thể thay đổi mà không bắt buộc cập nhật use case.

## 5. Bảo đảm của boundary phải cụ thể và có phạm vi

**Bảo đảm (*guarantee*)** là phát biểu có thể kiểm thử về điều gì vẫn đúng sau lời gọi. Đừng viết “dữ liệu luôn an toàn” hoặc “không bao giờ lỗi” vì những câu này không nêu được điều kiện và phạm vi.

### 5.1. Các loại bảo đảm thường gặp

| Loại | Câu hỏi thiết kế | Ví dụ kiểm chứng |
| --- | --- | --- |
| **Safety / invariant** | Điều gì tuyệt đối không được xảy ra? | Không sửa đơn của người khác; đơn `SHIPPED` không đổi địa chỉ. |
| **Postcondition thành công** | Khi trả thành công, điều gì đã được thực hiện? | Địa chỉ đã lưu; phiên bản tăng từ `v` thành `v + 1`. |
| **Failure atomicity** | Nếu thao tác thất bại, có bị thay đổi một phần không? | Không cập nhật nửa địa chỉ; bản ghi đơn cập nhật nguyên tử. |
| **Concurrency / isolation** | Nếu có hai yêu cầu cùng lúc, kết quả có thể thế nào? | Chỉ một yêu cầu dùng cùng `expectedVersion` được chấp nhận. |
| **Durability** | Khi báo thành công, dữ liệu tồn tại bền vững đến đâu? | Lệnh cập nhật được commit theo chính sách durability của database. |
| **Retry / idempotency** | Gọi lại cùng yêu cầu có tạo tác động ngoài ý muốn không? | Với version cũ, request lặp trả conflict; nếu yêu cầu idempotent cần hợp đồng bổ sung. |
| **Timing / availability** | Có deadline hoặc SLA nào được cam kết? | Chỉ ghi ngưỡng latency nếu có mục tiêu và cơ chế đo/giới hạn cụ thể. |

Các bảo đảm không mặc định có được chỉ bằng cách thêm interface. Chẳng hạn, dùng port `saveIfVersion` mà adapter thực hiện hai lệnh `SELECT` và `UPDATE` không đồng bộ vẫn có thể gây lost update.

### 5.2. Đừng tuyên bố atomicity vượt một giao dịch

Với cập nhật một hàng trong database hỗ trợ transaction, bảo đảm nguyên tử tương đối dễ phát biểu. Nhưng nếu use case đồng thời cập nhật SQL, gửi email và gọi dịch vụ vận chuyển, một transaction SQL **không bao trùm** các thao tác mạng này.

Muốn hứa “cập nhật đơn thành công thì sự kiện thông báo không bị thất lạc”, có thể cần transactional outbox, hàng đợi bền vững, retry và xử lý trùng. Việc có output port `Notifier` chưa đủ để bảo đảm điều đó.

### 5.3. Bảo đảm khi timeout có thể không rõ kết quả

Nếu database đã commit nhưng kết nối mất trước khi trả kết quả, caller có thể nhận timeout dù cập nhật đã xảy ra. Boundary cần mô tả trường hợp **kết quả không chắc chắn**: client phải đọc lại trạng thái hoặc sử dụng idempotency key nếu quy trình yêu cầu thử lại an toàn.

**At-most-once**, **at-least-once** và **exactly-once** là các lựa chọn ngữ nghĩa xử lý khác nhau; không nên hứa “exactly once” chỉ vì có retry. Khi cần bảo đảm hiệu ứng chỉ xảy ra một lần, phải thiết kế cơ chế idempotency/transaction phù hợp tại nơi lưu trạng thái.

## 6. Ví dụ xuyên suốt: hợp đồng đổi địa chỉ giao hàng

Giả định một hệ thống bán hàng có các quy tắc sau; đây là giả định bài học, không phải quy định chung:

1. Khách hàng chỉ được đổi địa chỉ của **đơn do họ sở hữu**.
2. Đơn `CREATED` hoặc `CONFIRMED` có thể đổi địa chỉ; `SHIPPED` hoặc `CANCELED` thì không.
3. Địa chỉ cần có `line1`, `city` và `postalCode` không rỗng; các quy tắc địa chỉ thực tế có thể phức tạp hơn.
4. Mỗi thay đổi thành công tăng `version` của đơn đúng một đơn vị.
5. **Mọi thao tác ghi** trạng thái hoặc địa chỉ phải kiểm tra và tăng cùng phiên bản; hai lệnh với cùng phiên bản cũ không được cùng thành công.
6. Không gửi email hoặc gọi dịch vụ ngoài trong thao tác này; phạm vi atomicity chỉ gồm thay đổi dữ liệu đơn.

### 6.1. Đặc tả hợp đồng đầu vào

| Trường | Kiểu | Điều kiện | Nguồn |
| --- | --- | --- | --- |
| `orderId` | `string` | Không rỗng; định danh của đơn cần sửa. | Route/controller hoặc kênh khác. |
| `actor.userId` | `string` | Không rỗng; danh tính được xác thực. | Adapter xác thực đáng tin cậy, không lấy từ body. |
| `expectedVersion` | `number` | Số nguyên an toàn, không âm; thể hiện phiên bản client đọc trước đó. | Client gửi trên yêu cầu; application kiểm tra. |
| `address` | `ShippingAddress` | Các trường `line1`, `city` và `postalCode` có chuỗi không rỗng sau khi trim. | Input DTO được kiểm tra. |

**Tiền điều kiện nghiệp vụ:** đơn tồn tại, thuộc quyền người gọi, phiên bản còn phù hợp và trạng thái cho phép thay đổi. Không thỏa mãn các điều kiện này là **kết quả lỗi được định nghĩa**, không phải lý do để ứng dụng rơi vào trạng thái không xác định.

### 6.2. Đặc tả kết quả, lỗi và bảo đảm

| Tình huống | Kết quả | Tác động được bảo đảm |
| --- | --- | --- |
| Dữ liệu thiếu hoặc sai định dạng. | `INVALID_INPUT` | Không gọi lưu thay đổi. |
| Không có đơn hoặc không có quyền nhìn thấy. | `NOT_FOUND` | Không thay đổi đơn. |
| Phiên bản đầu vào đã cũ. | `VERSION_CONFLICT` | Không ghi đè thay đổi mới hơn. |
| Trạng thái đơn không cho sửa. | `ADDRESS_LOCKED` | Không thay đổi địa chỉ. |
| Cập nhật cạnh tranh sau lần đọc. | `VERSION_CONFLICT` | Adapter không ghi đè phiên bản khác. |
| Ghi thành công. | `ok: true` với `orderId` và `version` mới. | Địa chỉ mới được commit nguyên tử, phiên bản tăng một. |
| Dependency bị lỗi trước hoặc trong cập nhật. | Lỗi phụ thuộc có tên rõ, không lộ exception thô. | Không tuyên bố thành công; với timeout kết quả có thể cần đọc lại để xác nhận. |

Hợp đồng **không hứa** request gọi lại bằng phiên bản cũ sẽ trả thành công. Sau một lần cập nhật, retry y nguyên có thể nhận `VERSION_CONFLICT`; đây là hành vi phù hợp với optimistic concurrency, nhưng **khác** với idempotency theo nghĩa tái hiện nguyên kết quả thành công.

### 6.3. Domain giữ quy tắc trạng thái

~~~ts
// domain/order.ts
export type OrderStatus = "CREATED" | "CONFIRMED" | "SHIPPED" | "CANCELED";

export type ShippingAddress = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
}>;

export class AddressLocked extends Error {}

export class Order {
  constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly status: OrderStatus,
    public readonly address: ShippingAddress,
    public readonly version: number,
  ) {}

  withAddress(next: ShippingAddress): Order {
    if (this.status !== "CREATED" && this.status !== "CONFIRMED") {
      throw new AddressLocked("Không thể sửa địa chỉ ở trạng thái hiện tại");
    }

    return new Order(
      this.id,
      this.customerId,
      this.status,
      next,
      this.version, // Version chỉ được tăng sau khi persistence commit
    );
  }
}
~~~

`Order.withAddress` không import HTTP/ORM. Nó biểu diễn một bất biến miền nghiệp vụ về trạng thái. Để ví dụ tập trung vào hợp đồng boundary, `ShippingAddress` được trình bày như kiểu dữ liệu bất biến; ở hệ thống thật có thể tạo value object có constructor kiểm tra định dạng và quy tắc quốc gia.

### 6.4. Input boundary và output port thuộc application

~~~ts
// application/update-address.ts
import { AddressLocked, Order, ShippingAddress } from "../domain/order";

export type AuthenticatedActor = Readonly<{ userId: string }>;

export type UpdateAddressInput = Readonly<{
  orderId: string;
  actor: AuthenticatedActor;
  expectedVersion: number;
  address: ShippingAddress;
}>;

export type UpdateAddressResult =
  | Readonly<{ ok: true; orderId: string; version: number }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND" | "ADDRESS_LOCKED" | "VERSION_CONFLICT";
    }>;

export interface UpdateAddressInputBoundary {
  execute(input: UpdateAddressInput): Promise<UpdateAddressResult>;
}

export type SaveOutcome = "SAVED" | "VERSION_CONFLICT";

export interface OrderStore {
  findById(id: string): Promise<Order | null>;
  // Atomically compares the current version before updating.
  // Every order write must increment version for this guarantee to hold.
  saveIfVersion(next: Order, expectedVersion: number): Promise<SaveOutcome>;
}

// Adapter translates temporary storage failures into this error.
export class OrderStoreUnavailable extends Error {}
~~~

Ở đây application định nghĩa hai loại boundary khác nhau: `UpdateAddressInputBoundary` để kênh vào gọi use case, và `OrderStore` để use case giao tiếp với hệ lưu trữ. Adapter SQL phải đáp ứng **ngữ nghĩa nguyên tử** của `saveIfVersion`, chứ không chỉ triển khai chữ ký phương thức.

### 6.5. Use case kiểm tra đầu vào và trả kết quả có cấu trúc

~~~ts
// application/update-address-interactor.ts
import { AddressLocked } from "../domain/order";
import type {
  OrderStore, UpdateAddressInput, UpdateAddressInputBoundary,
  UpdateAddressResult,
} from "./update-address";

function validAddress(value: unknown): boolean {
  if (value === null || typeof value !== "object") return false;
  const address = value as Record<string, unknown>;
  return ["line1", "city", "postalCode"].every((key) =>
    typeof address[key] === "string" &&
    (address[key] as string).trim().length > 0,
  );
}

export class UpdateAddressInteractor implements UpdateAddressInputBoundary {
  constructor(private readonly store: OrderStore) {}

  async execute(input: UpdateAddressInput): Promise<UpdateAddressResult> {
    if (
      !input.orderId?.trim() ||
      !input.actor?.userId?.trim() ||
      !Number.isSafeInteger(input.expectedVersion) ||
      input.expectedVersion < 0 ||
      !validAddress(input.address)
    ) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const current = await this.store.findById(input.orderId);
    // Trả cùng mã để không tiết lộ sự tồn tại của đơn người khác.
    if (current === null || current.customerId !== input.actor.userId) {
      return { ok: false, code: "NOT_FOUND" };
    }

    if (current.version !== input.expectedVersion) {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    let next;
    try {
      next = current.withAddress(input.address);
    } catch (error) {
      if (error instanceof AddressLocked) {
        return { ok: false, code: "ADDRESS_LOCKED" };
      }
      throw error;
    }

    const outcome = await this.store.saveIfVersion(next, current.version);
    if (outcome === "VERSION_CONFLICT") {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    return { ok: true, orderId: current.id, version: current.version + 1 };
  }
}
~~~

Use case sở hữu thứ tự kiểm tra **định dạng → danh tính/khả năng nhìn thấy → phiên bản → bất biến domain → ghi dữ liệu**. Chỉ khi adapter báo `SAVED` mới trả thành công. Nếu adapter ném `OrderStoreUnavailable`, lời gọi không được trả thành công giả; HTTP adapter ở vòng ngoài có thể ánh xạ lỗi đó sang `503`.

Đoạn mã phục vụ minh họa: giới hạn độ dài/chuẩn hóa địa chỉ, lưu lịch sử thay đổi, phân quyền nhân viên hỗ trợ và chính sách nhập địa chỉ theo từng nước cần bổ sung theo bài toán thực tế.

### 6.6. Adapter SQL đáp ứng bảo đảm nguyên tử

Giả sử bảng `orders` lưu các cột địa chỉ và một `version`. Phần ghi của adapter có thể dùng cập nhật có điều kiện trong **một câu lệnh nguyên tử**:

~~~sql
UPDATE orders
SET address_line1 = :line1,
    address_city = :city,
    address_postal_code = :postalCode,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion;
~~~

Với database bảo đảm cập nhật một hàng là nguyên tử, adapter kiểm tra **số hàng đã thay đổi**:

- **1 hàng**: commit thành công rồi mới trả `SAVED`.
- **0 hàng**: trả `VERSION_CONFLICT`, bao gồm trường hợp bản ghi bị xóa hoặc không còn khớp phiên bản sau khi đọc.
- **Lỗi kết nối hoặc kho lưu trữ**: chuyển thành lỗi phụ thuộc có ý nghĩa, tránh để chuỗi SQL/ORM thô đi vào application hoặc response.

Điều kiện tiên quyết đặc biệt quan trọng: **mọi thao tác ghi làm thay đổi đơn cũng phải tăng version**. Nếu một luồng giao vận cập nhật trạng thái sang `SHIPPED` mà không tăng version, use case có thể vẫn ghi địa chỉ sau khi đơn đã được vận chuyển. Khi hệ thống không thể duy trì quy ước này, adapter phải áp dụng cơ chế kiểm tra/khóa mạnh hơn (ví dụ cập nhật có điều kiện cả trạng thái, hoặc transaction có isolation phù hợp).

Vì một câu lệnh SQL tự nó không mô tả được chính sách đầy đủ, quy tắc trạng thái vẫn thuộc domain. Các điều kiện bảo vệ bổ sung tại database có thể củng cố bất biến nhưng không thay thế quy tắc trong model.

### 6.7. HTTP adapter ánh xạ kết quả theo hợp đồng

~~~ts
// infrastructure/http/update-address-route.ts (mã minh họa)
router.patch("/orders/:id/address", async (req, res, next) => {
  try {
    // req.auth được middleware xác thực tạo ra, không đọc userId từ body.
    const result = await updateAddress.execute({
      orderId: req.params.id,
      actor: { userId: req.auth.userId },
      expectedVersion: req.body.expectedVersion,
      address: req.body.address,
    });

    if (result.ok) {
      res.status(200).json({
        orderId: result.orderId,
        version: result.version,
      });
      return;
    }

    const statuses = {
      INVALID_INPUT: 400,
      NOT_FOUND: 404,
      ADDRESS_LOCKED: 409,
      VERSION_CONFLICT: 409,
    } as const;
    res.status(statuses[result.code]).json({ code: result.code });
  } catch (error) {
    if (error instanceof OrderStoreUnavailable) {
      res.status(503).json({ code: "DEPENDENCY_UNAVAILABLE" });
      return;
    }
    next(error);
  }
});
~~~

Ví dụ giả định middleware đã xác thực và kiểm tra độ lớn request, `OrderStoreUnavailable` đã được import và adapter lưu trữ ánh xạ lỗi kỹ thuật phù hợp. Thông tin lỗi nội bộ được ghi qua hệ thống logging/tracing ở vòng ngoài. Controller chịu trách nhiệm giao thức; nó không tự quyết định đơn ở trạng thái nào được phép sửa.

Composition root chỉ cần lắp ghép `OrderStore` adapter vào `UpdateAddressInteractor`, rồi gắn interactor vào router. Nếu đổi từ HTTP sang CLI hoặc đổi SQL sang một kho lưu trữ khác, input boundary và output port vẫn giữ ý nghĩa nếu yêu cầu nghiệp vụ không thay đổi.

## 7. Viết kiểm thử từ các dòng hợp đồng

Một hợp đồng tốt có thể chuyển thành bảng kiểm thử mà không cần đoán thêm hành vi.

| Điều khoản | Kiểm thử | Tầng |
| --- | --- | --- |
| Input rỗng hoặc version âm trả `INVALID_INPUT`. | Không gọi `findById` hoặc `saveIfVersion`. | Unit test use case. |
| Đơn không tồn tại và đơn của người khác cùng trả `NOT_FOUND`. | Hai tình huống có cùng mã, không ghi dữ liệu. | Unit test use case. |
| `SHIPPED` không được đổi địa chỉ. | Domain ném `AddressLocked`; use case trả `ADDRESS_LOCKED`. | Domain + use case test. |
| Version client cũ bị từ chối. | Dù địa chỉ hợp lệ cũng không lưu. | Unit test use case. |
| Version thay đổi sau khi đọc. | Fake store trả `VERSION_CONFLICT`; use case không tuyên bố thành công. | Unit test use case. |
| Ghi thành công tăng version đúng 1. | Output là phiên bản mới. | Unit + integration test. |
| Hai bản ghi cạnh tranh không cùng được ghi. | Chạy hai cập nhật với cùng expected version trên database thật; chỉ một thành công. | Integration test SQL adapter. |
| Exception kho lưu trữ không lộ SQL. | API trả mã tạm lỗi công khai; log có thông tin nội bộ an toàn. | Adapter/controller test. |
| Vòng trong độc lập HTTP và ORM. | Kiểm tra quy tắc import/dependency của module. | Architecture test. |

Ví dụ kiểm thử TypeScript rút gọn:

~~~ts
// Giả định đã import assert, Order, UpdateAddressInteractor và các kiểu.
const oldAddress = {
  line1: "1 Old St", city: "Da Nang", postalCode: "550000",
};
const nextAddress = {
  line1: "2 New St", city: "Da Nang", postalCode: "550000",
};
const current = new Order(
  "order-42", "user-1", "CONFIRMED", oldAddress, 5,
);

const saves: Array<{ version: number }> = [];
const fakeStore: OrderStore = {
  async findById() {
    return current;
  },
  async saveIfVersion(_next, expectedVersion) {
    saves.push({ version: expectedVersion });
    return "SAVED";
  },
};

const interactor = new UpdateAddressInteractor(fakeStore);
const base = {
  orderId: "order-42",
  actor: { userId: "user-1" },
  address: nextAddress,
};

const success = await interactor.execute({
  ...base, expectedVersion: 5,
});
assert.deepEqual(success, {
  ok: true, orderId: "order-42", version: 6,
});
assert.deepEqual(saves, [{ version: 5 }]);

const stale = await interactor.execute({
  ...base, expectedVersion: 4,
});
assert.deepEqual(stale, { ok: false, code: "VERSION_CONFLICT" });
assert.equal(saves.length, 1); // Không có lần lưu thứ hai

const foreign = await interactor.execute({
  ...base, actor: { userId: "another-user" }, expectedVersion: 5,
});
assert.deepEqual(foreign, { ok: false, code: "NOT_FOUND" });
assert.equal(saves.length, 1);
~~~

**Giới hạn của fake:** fake trả `SAVED` mà không thực hiện transaction nên chỉ xác nhận use case xử lý hợp đồng đúng. Kiểm thử tích hợp với database thật mới chứng minh cập nhật có điều kiện, commit, mapping và concurrency hoạt động. Một fake không thể là bằng chứng rằng adapter thực tế thực hiện bảo đảm nguyên tử.

## 8. Checklist thiết kế một boundary mới

Khi review một input boundary hoặc output port, hãy kiểm tra:

- [ ] Có mô tả rõ **caller**, **callee** và chủ sở hữu hợp đồng (phía trong) không?
- [ ] Mỗi input có kiểu, tính bắt buộc, giới hạn và nguồn tin cậy không?
- [ ] Đã phân biệt điều kiện cú pháp, quyền truy cập và bất biến nghiệp vụ chưa?
- [ ] Thứ tự kiểm tra đã rõ trong những trường hợp ảnh hưởng bảo mật hoặc mã lỗi chưa?
- [ ] Kết quả thành công biểu diễn đúng thời điểm hoàn tất hay chỉ mới tiếp nhận?
- [ ] Mã lỗi có ổn định, đủ phân biệt cho client, và không lộ chi tiết hạ tầng không?
- [ ] Lỗi dự kiến và lỗi lập trình được xử lý bằng cơ chế khác nhau chưa?
- [ ] Có phát biểu rõ hậu điều kiện, trạng thái khi thất bại và tác động phụ không?
- [ ] Bảo đảm transaction, version, idempotency, retry, timeout có đúng khả năng adapter không?
- [ ] Các kiểu dữ liệu qua biên có độc lập `HttpRequest`, entity ORM và SDK không?
- [ ] Adapter implement **ngữ nghĩa** của port, không chỉ đủ phương thức theo interface chứ?
- [ ] Mỗi bảo đảm quan trọng đã có unit test/contract test/integration test thích hợp chưa?

Nếu chưa trả lời được câu hỏi “khi phương thức trả thành công, điều gì chắc chắn đã xảy ra?”, boundary vẫn thiếu một điều khoản quan trọng.

## 9. Những lỗi thường gặp khi viết hợp đồng boundary

### 9.1. Ghi “validate input” nhưng không định nghĩa hợp lệ là gì

Không thể kiểm thử một yêu cầu chung chung. Cần nêu rõ trường, miền giá trị, điều kiện nghiệp vụ và tầng nào bảo vệ từng điều kiện.

### 9.2. Trả mọi lỗi bằng exception không phân loại

Client không biết nên sửa input, tải dữ liệu mới hay retry. Đồng thời controller có thể vô tình gửi lỗi database trực tiếp ra ngoài. Hãy phân loại theo **hành động xử lý của client**, giữ thông tin nội bộ ở vòng ngoài.

### 9.3. Trả thành công ngay khi gọi một dependency

`await notifier.send()` có thể chỉ nghĩa là nhà cung cấp đã nhận request; `queue.publish()` có thể chưa bền vững; `db.execute()` có thể chưa commit nếu đang trong transaction. Hợp đồng phải xác định rõ mốc được coi là thành công.

### 9.4. Phụ thuộc trực tiếp vào HTTP/ORM trong port

Ví dụ `save(order: PrismaOrder): Promise<PrismaOrder>` làm application gắn với persistence model. Output port nên diễn đạt dữ liệu và khả năng ứng dụng cần, adapter mới ánh xạ sang ORM.

### 9.5. Viết bảo đảm mà không có cơ chế đáp ứng

“Không ghi đè dữ liệu đồng thời” không thể chỉ kiểm tra version trước khi gọi `save()` thông thường. Cần một phép lưu nguyên tử có điều kiện, transaction/locking phù hợp và integration test xác nhận.

### 9.6. Không mô tả kết quả khi timeout và retry

Khi kết nối mất sau commit, caller có thể không biết thao tác đã thực hiện hay chưa. Với hệ thống có nguy cơ lặp tác động (thu tiền, gửi thông báo), cần mô tả idempotency key, deduplication hoặc quy trình xác minh trạng thái.

### 9.7. Gộp nhiều trách nhiệm không liên quan vào một boundary

Một port vừa lưu đơn, vừa xuất PDF, vừa gửi email thường buộc use case phụ thuộc vào những thao tác không sử dụng. Hãy áp dụng **Interface Segregation** và chia theo nhu cầu của client, nhưng không tạo interface vụn nếu các khả năng thực sự thuộc cùng một hợp đồng gắn kết.

## 10. Bài tập áp dụng

### Bài tập A — Thiết kế boundary cho đặt phòng họp

Yêu cầu: nhân viên đặt phòng họp trong một khung giờ; cùng một phòng không được có hai lịch đặt chồng lấn. Hãy điền điều kiện đầu vào, kết quả, lỗi và bảo đảm.

**Gợi ý đáp án:**

| Mục | Ví dụ |
| --- | --- |
| Input | `roomId`, `requesterId` đã xác thực, `startAt`, `endAt`; `startAt < endAt`. |
| Kết quả | Mã lịch đặt và trạng thái đã xác nhận. |
| Lỗi | `INVALID_INTERVAL`, `ROOM_NOT_FOUND`, `ROOM_BUSY`, `DEPENDENCY_UNAVAILABLE`. |
| Bảo đảm | Không có hai đặt chỗ đã xác nhận chồng lấn trên cùng phòng; việc kiểm tra và tạo lịch phải nguyên tử. |

Chỉ kiểm tra “phòng trống” rồi lưu ở hai lời gọi riêng biệt có thể tạo race condition. Adapter persistence cần một cơ chế atomicity phù hợp như exclusion constraint, khóa giao dịch hoặc kiểm soát cạnh tranh tương đương.

### Bài tập B — Phân biệt lỗi nghiệp vụ và lỗi hạ tầng

Một cổng thanh toán trả timeout khi tạo giao dịch. Có được trả `PAYMENT_FAILED` ngay cho khách không?

**Gợi ý:** Không thể kết luận thanh toán thất bại chỉ từ timeout. Giao dịch có thể đã được bên cung cấp xử lý nhưng chưa trả phản hồi. Boundary cần trạng thái **không chắc chắn**, truy vấn trạng thái hoặc idempotency key, cùng chính sách đối soát. Nếu cần “một khoản thu không trùng”, port và adapter phải có cơ chế bảo đảm tương ứng.

### Bài tập C — Kiểm tra Dependency Rule

Một use case định nghĩa:

~~~ts
interface CancelOrder {
  execute(request: Express.Request): Promise<Express.Response>;
}
~~~

**Gợi ý:** Hợp đồng input boundary làm lộ kiểu của framework. Hãy đổi sang `CancelOrderInput` chứa dữ liệu nghiệp vụ đã chuẩn hóa và `CancelOrderResult` trung lập; để Express controller chuyển đổi từ request và ánh xạ kết quả ra response.

### Bài tập D — Bảo đảm không có khi chưa kiểm chứng

Một repository có `saveIfVersion(order, version)` nhưng hiện thực là: đọc phiên bản từ database, so sánh trong ứng dụng, rồi gọi `UPDATE orders SET ... WHERE id = ...`. Có thể khẳng định ngăn được ghi đè không?

**Gợi ý:** Chưa. Hai tiến trình có thể cùng đọc version giống nhau rồi cùng ghi. Cần kiểm tra version **ngay trong phép cập nhật nguyên tử**, hoặc transaction có isolation/locking thích hợp; test với các yêu cầu cạnh tranh thực tế.

## Kết luận

Định nghĩa boundary là thiết kế một **lời hứa có thể kiểm chứng** giữa các thành phần: dữ liệu nào được chấp nhận, kết quả có ý nghĩa gì, lỗi nào client có thể xử lý và những bất biến/tác động phụ nào được bảo đảm. Hợp đồng tốt mô tả cả trường hợp thành công lẫn thất bại, đặc biệt khi có database, gọi mạng, cạnh tranh hoặc retry.

Trong Clean Architecture, **phía trong sở hữu nhu cầu và chính sách**, **phía ngoài hiện thực cơ chế**. Việc đặt input/output boundary, DTO và port theo hướng phụ thuộc đó giúp thay đổi giao diện, cơ sở dữ liệu hoặc framework mà vẫn giữ được ý nghĩa nghiệp vụ và các kiểm thử hợp đồng.
