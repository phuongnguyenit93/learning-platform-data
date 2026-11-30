# Tuần tự hóa: phân định bản ghi, kiểu dữ liệu và khả năng tương thích

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học xây dựng kiến thức nền tảng về hệ thống máy tính từ biểu diễn nhị phân, logic số, CPU, bộ nhớ và biên dịch đến tiến trình, luồng và hệ điều hành; đồng thời kết nối cơ chế lưu trữ, mạng, ảo hóa, container và hệ phân tán để giải thích hiệu năng, đồng bộ và độ tin cậy. Tuần tự hóa là một mắt xích quan trọng trong bức tranh đó: nó cho phép dữ liệu rời khỏi vùng nhớ của một chương trình để đi qua tệp, socket, hàng đợi thông điệp hoặc ranh giới giữa các dịch vụ mà vẫn có thể được khôi phục và diễn giải đúng.

## 1. Tuần tự hóa giải quyết vấn đề gì?

Một chương trình thường làm việc với các giá trị có cấu trúc trong bộ nhớ: số nguyên, chuỗi, danh sách, bản ghi, đối tượng và các cấu trúc lồng nhau. Cách một ngôn ngữ tổ chức những giá trị này trong RAM phụ thuộc vào runtime, kiến trúc máy và cách biên dịch. Địa chỉ con trỏ của tiến trình này không có ý nghĩa trực tiếp trong tiến trình khác; bố cục của một đối tượng trong bộ nhớ cũng không phải hợp đồng ổn định để lưu lâu dài.

**Tuần tự hóa (serialization)** chuyển một giá trị hoặc cấu trúc dữ liệu thành một chuỗi byte theo một định dạng và quy tắc đã thống nhất. **Giải tuần tự hóa (deserialization)** đọc chuỗi byte đó và tái tạo giá trị tương ứng. Chuỗi byte có thể được ghi xuống đĩa, gửi qua mạng, đưa vào hàng đợi, lưu trong cache hoặc chuyển giữa các tiến trình.

Ví dụ, một chương trình có thể biểu diễn thông tin thiết bị dưới dạng:

~~~text
Device {
    id: 17
    name: "sensor-a"
    active: true
}
~~~

Khi tuần tự hóa thành JSON, dữ liệu có thể có dạng:

~~~json
{
  "id": 17,
  "name": "sensor-a",
  "active": true
}
~~~

Một chương trình khác đọc các byte JSON, phân tích cú pháp rồi tạo lại cấu trúc tương ứng. Hai chương trình không cần dùng cùng ngôn ngữ lập trình hoặc cùng cách bố trí bộ nhớ; chúng chỉ cần tuân theo cùng hợp đồng dữ liệu.

Cần phân biệt ba khái niệm:

- **Biểu diễn dữ liệu** mô tả cách mã hóa giá trị thành bit hoặc byte, chẳng hạn số nguyên không dấu 16 bit hay ký tự UTF-8.
- **Tuần tự hóa** mô tả cách đóng gói một cấu trúc gồm nhiều giá trị thành dữ liệu có thể lưu hoặc truyền, bao gồm tên trường, thứ tự, kiểu và cấu trúc lồng nhau.
- **Đóng khung bản ghi (framing)** xác định điểm bắt đầu và kết thúc của từng thông điệp trong một luồng byte. Đây là vấn đề về ranh giới thông điệp, không chỉ là cú pháp của nội dung.

Một định dạng tuần tự hóa có thể quy định cấu trúc và kiểu dữ liệu nhưng vẫn cần một giao thức bên ngoài để phân định nhiều bản ghi liên tiếp. Vì vậy, khi thiết kế hệ thống, cần xác định rõ định dạng nội dung, lược đồ dữ liệu, quy tắc đóng khung và chính sách phiên bản.

## 2. Bản ghi, trường và cấu trúc dữ liệu

Một **bản ghi (record)** là một đơn vị dữ liệu có ý nghĩa trong ứng dụng, thường gồm nhiều trường. Mỗi trường có tên hoặc mã định danh, giá trị và quy tắc kiểu dữ liệu. Bản ghi có thể chứa các giá trị đơn, danh sách, bản ghi con hoặc tập hợp ánh xạ khóa–giá trị.

Ví dụ, một bản ghi đo đạc có thể gồm mã thiết bị, thời điểm đo và giá trị nhiệt độ:

~~~json
{
  "deviceId": "sensor-a",
  "measuredAt": "2026-11-30T01:45:00Z",
  "temperatureC": 28.5
}
~~~

Ở đây, tên trường giúp người đọc nhận biết ý nghĩa của từng giá trị. Trường `temperatureC` là một số, còn `deviceId` và `measuredAt` được biểu diễn bằng chuỗi. Tuy nhiên, chỉ nhìn cú pháp JSON chưa đủ để biết `measuredAt` phải là thời điểm UTC, chuỗi theo định dạng nào, hay có được phép bỏ trường đó hay không. Những quy tắc này cần được mô tả trong lược đồ hoặc tài liệu giao thức.

Bản ghi cũng có thể được biểu diễn theo vị trí thay vì tên trường, chẳng hạn một dòng CSV:

~~~csv
sensor-a,2026-11-30T01:45:00Z,28.5
~~~

Biểu diễn theo vị trí gọn hơn nhưng phụ thuộc chặt vào thứ tự cột. Nếu một bên đổi thứ tự cột mà bên kia không cập nhật, giá trị có thể bị hiểu sai dù dữ liệu vẫn phân tích cú pháp thành công. Với mọi định dạng, các bên cần thống nhất cách xác định trường và ý nghĩa của trường.

## 3. Phân định ranh giới bản ghi

Khi lưu một bản ghi trong tệp riêng, điểm kết thúc tệp thường cho biết điểm kết thúc dữ liệu. Khi truyền nhiều bản ghi qua cùng một kết nối hoặc ghi nối tiếp vào một tệp, bên nhận phải biết byte nào thuộc bản ghi hiện tại và byte nào bắt đầu bản ghi kế tiếp. Có một số cách phổ biến.

### 3.1. Độ dài cố định

Mỗi bản ghi chiếm đúng một số byte đã biết trước. Nếu mỗi bản ghi dài 32 byte, bên nhận đọc lần lượt từng khối 32 byte.

Cách này đơn giản và dễ tính vị trí bản ghi, nhưng thường chỉ phù hợp khi kích thước dữ liệu cố định. Nếu một trường có độ dài thay đổi, giao thức phải quy định vùng đệm, giới hạn hoặc cách biểu diễn độ dài của trường đó.

### 3.2. Dấu phân cách

Mỗi bản ghi kết thúc bằng một ký hiệu hoặc chuỗi byte được dành riêng làm dấu phân cách, chẳng hạn ký tự xuống dòng. Định dạng JSON Lines (JSONL) dùng một đối tượng JSON trên mỗi dòng:

~~~text
{"id":1,"state":"ready"}
{"id":2,"state":"busy"}
{"id":3,"state":"idle"}
~~~

Cách này thuận tiện cho xử lý luồng, ghi log và đọc từng dòng. Để hoạt động chính xác, giao thức phải quy định cách xử lý khi dữ liệu bên trong chứa dấu phân cách. JSONL dựa trên cú pháp JSON nên ký tự xuống dòng nằm trong giá trị chuỗi được biểu diễn bằng escape, không trở thành dấu kết thúc dòng vật lý. CSV cần quy tắc trích dẫn và escape riêng để dấu phẩy hoặc xuống dòng bên trong một ô không bị nhầm là ranh giới.

Nếu dùng dấu phân cách tùy chỉnh mà không có quy tắc escape rõ ràng, nội dung có thể vô tình chứa chính dấu phân cách và làm lệch toàn bộ phần dữ liệu phía sau.

### 3.3. Tiền tố độ dài

Bản ghi bắt đầu bằng một trường độ dài, sau đó là đúng số byte nội dung được khai báo. Ví dụ, giao thức có thể dùng 4 byte đầu theo thứ tự byte lớn (big-endian) để biểu diễn độ dài payload:

~~~text
[length: 4 bytes][payload: length bytes]
~~~

Nếu trường độ dài có giá trị 25, bên nhận đọc tiếp đúng 25 byte để lấy payload. Sau đó, nó tiếp tục đọc tiền tố của bản ghi kế tiếp. Cách này phù hợp với thông điệp có kích thước thay đổi và không cần dành riêng một ký tự làm dấu kết thúc.

Hai phía phải thống nhất ít nhất các điểm sau: độ rộng của trường độ dài, thứ tự byte, độ dài tính theo byte hay ký tự, độ dài có bao gồm phần header hay chỉ payload, và giới hạn kích thước tối đa. Bên nhận cần kiểm tra độ dài trước khi cấp phát bộ nhớ hoặc chờ đọc payload.

### 3.4. So sánh các cách đóng khung

| Cách đóng khung | Ưu điểm | Điểm cần chú ý | Trường hợp phù hợp |
| --- | --- | --- | --- |
| Độ dài cố định | Đơn giản, dễ tính vị trí | Kích thước bản ghi khó thay đổi | Bản ghi có cấu trúc và kích thước ổn định |
| Dấu phân cách | Dễ đọc, dễ xử lý theo dòng | Cần quy tắc escape hoặc trích dẫn | Log, JSONL, CSV và luồng văn bản |
| Tiền tố độ dài | Hỗ trợ payload có độ dài thay đổi | Phải kiểm tra header và giới hạn độ dài | Giao thức nhị phân, socket và thông điệp lớn |
| Cấu trúc tự mô tả | Có thể xác định ranh giới nhờ mã hóa nội dung | Cần bộ phân tích cú pháp đúng định dạng; vẫn có thể cần framing bên ngoài | Định dạng nhị phân có mã hóa độ dài cho mảng, chuỗi và cấu trúc lồng nhau |

Một định dạng có cấu trúc tự mô tả như CBOR có thể mã hóa độ dài của chuỗi, mảng và bản đồ ngay trong nội dung. Điều đó giúp phân tích cấu trúc, nhưng không tự động giải quyết mọi vấn đề của giao thức truyền tải. Hệ thống vẫn cần biết một thông điệp kết thúc ở đâu, đặc biệt khi nhiều thông điệp được ghép liên tiếp trong cùng một luồng.

### 3.5. Vì sao TCP không tự phân định thông điệp?

TCP cung cấp một **luồng byte có thứ tự**, không cung cấp ranh giới bản ghi ở tầng ứng dụng. Một lần gửi dữ liệu có thể được bên nhận đọc thành nhiều lần; ngược lại, dữ liệu từ nhiều lần gửi có thể xuất hiện trong cùng một lần đọc. Vì thế, chương trình không được giả định rằng một lần gọi `send` tương ứng với một lần gọi `recv`.

Với giao thức dùng tiền tố độ dài, bên nhận thường thực hiện các bước:

1. Đọc đủ số byte của header, kể cả khi phải đọc nhiều lần.
2. Giải mã độ dài và kiểm tra giá trị có hợp lệ, có vượt giới hạn hay không.
3. Đọc đủ số byte payload theo độ dài đã xác định.
4. Chuyển payload cho bộ giải tuần tự hóa.
5. Tiếp tục xử lý phần byte còn lại như bản ghi tiếp theo.

Nếu kết nối đóng trước khi nhận đủ payload, bản ghi bị thiếu và phải được xem là không hoàn chỉnh. Nếu bên nhận chỉ đọc một phần rồi bỏ qua trạng thái còn dang dở, dữ liệu của các bản ghi sau có thể bị diễn giải sai.

## 4. Kiểu dữ liệu được biểu diễn như thế nào?

Cùng một chuỗi byte có thể mang nhiều ý nghĩa tùy theo kiểu dữ liệu và lược đồ. Chẳng hạn, giá trị `42` có thể là số nguyên, mã định danh, số lượng hoặc một chuỗi gồm hai ký tự. Định dạng và lược đồ phải giúp bên nhận biết cách diễn giải giá trị.

### 4.1. Kiểu tường minh và kiểu suy ra từ lược đồ

Một số định dạng mang thông tin kiểu ngay trong dữ liệu. Định dạng nhị phân có thể phân biệt số nguyên, chuỗi, mảng và bản đồ bằng các mã kiểu (type tags). Một số định dạng khác dựa vào lược đồ được hai bên chia sẻ. Ví dụ, Protocol Buffers mô tả trường và kiểu trong tệp schema; dữ liệu nhị phân mang mã trường cùng thông tin cần thiết để giải mã.

JSON có cú pháp cho object, array, string, number, boolean và null. Nó không có kiểu ngày giờ, byte, số nguyên 32 bit, số nguyên 64 bit hay số thập phân chính xác riêng biệt. Những ý nghĩa này thường được quy ước ở tầng ứng dụng. Ví dụ, một timestamp có thể được truyền dưới dạng chuỗi ISO 8601 hoặc số giây kể từ một mốc thời gian; hai bên phải thống nhất đơn vị, múi giờ và độ chính xác.

CSV thường chỉ lưu các trường dưới dạng văn bản phân tách bằng dấu phẩy. Bên đọc phải suy ra kiểu từ schema, cấu hình hoặc dữ liệu mẫu. Việc suy luận tự động có thể gây lỗi, ví dụ mã bưu chính `01234` bị đọc thành số `1234`, làm mất số 0 ở đầu.

### 4.2. Các khác biệt kiểu dễ gây lỗi

| Trường hợp | Các biểu diễn có thể gặp | Hợp đồng cần quy định |
| --- | --- | --- |
| Số và chuỗi | `42` và `"42"` | Trường là số hay văn bản; có cho phép chuyển đổi hay không |
| Số nguyên | Số có dấu, không dấu, 32 bit, 64 bit | Miền giá trị, dấu và cách xử lý khi vượt miền |
| Số thực | Giá trị dấu phẩy động | Độ chính xác, sai số chấp nhận được và cách xử lý NaN/vô cực |
| Thời gian | Chuỗi, số giây hoặc mili giây | Mốc thời gian, múi giờ, đơn vị và độ chính xác |
| Dữ liệu vắng mặt | Không có trường, `null`, chuỗi rỗng, số 0 | Ý nghĩa riêng của từng trạng thái |
| Dữ liệu nhị phân | Mảng byte, Base64 hoặc kiểu byte riêng | Cách mã hóa, giới hạn kích thước và cách giải mã |

Đặc biệt, **trường không xuất hiện** và **trường có giá trị null** không nhất thiết giống nhau. Trường không xuất hiện có thể có nghĩa là bên gửi không biết giá trị, không muốn cập nhật giá trị hoặc đang dùng phiên bản schema cũ. `null` có thể có nghĩa là giá trị được xác định rõ là không có. Chuỗi rỗng và số 0 lại là những giá trị cụ thể. Nếu hệ thống nhập tất cả các trạng thái này thành một, dữ liệu nghiệp vụ có thể thay đổi ý nghĩa.

Số nguyên lớn cũng cần được chú ý khi dữ liệu đi qua nhiều ngôn ngữ. Một runtime có thể biểu diễn chính xác số nguyên 64 bit, trong khi môi trường khác chỉ giữ chính xác số nguyên đến một giới hạn nhỏ hơn nếu dùng kiểu số dấu phẩy động. Khi truyền mã định danh hoặc bộ đếm lớn, hãy chọn kiểu có miền giá trị tương thích và kiểm tra cách thư viện JSON của từng môi trường xử lý chúng.

### 4.3. Lược đồ dữ liệu là hợp đồng

Lược đồ (schema) mô tả tên hoặc mã trường, kiểu, tính bắt buộc, giá trị mặc định, ràng buộc và ý nghĩa. Nó giúp các nhóm phát triển độc lập tạo dữ liệu và đọc dữ liệu theo cùng một quy ước.

Một schema tốt cần trả lời được những câu hỏi cụ thể:

- Trường nào bắt buộc, trường nào có thể vắng mặt?
- Giá trị null có hợp lệ không?
- Số đo dùng đơn vị nào?
- Chuỗi được mã hóa bằng UTF-8 hay một quy tắc khác?
- Timestamp dùng UTC hay có thể mang múi giờ địa phương?
- Bên nhận phải làm gì khi gặp trường hoặc giá trị enum chưa biết?
- Độ dài tối đa của chuỗi, mảng và toàn bộ bản ghi là bao nhiêu?

Có thể lưu schema cùng mã nguồn, phát hành qua một schema registry hoặc mô tả trong đặc tả giao thức. Dù chọn cách nào, phiên bản schema mà producer và consumer sử dụng phải được quản lý rõ ràng.

## 5. Khả năng tương thích khi schema thay đổi

Dữ liệu thường tồn tại lâu hơn một lần chạy chương trình. Một tệp log có thể được đọc sau nhiều tháng; một thông điệp có thể nằm trong hàng đợi trong lúc dịch vụ được nâng cấp; hai dịch vụ có thể triển khai phiên bản mới ở các thời điểm khác nhau. Vì vậy, schema cần được thiết kế để thay đổi có kiểm soát.

Trong bài này, dùng các định nghĩa sau:

- **Tương thích ngược (backward compatibility):** consumer dùng schema mới có thể đọc dữ liệu được tạo theo schema cũ.
- **Tương thích xuôi (forward compatibility):** consumer dùng schema cũ có thể đọc dữ liệu được tạo theo schema mới.
- **Tương thích đầy đủ (full compatibility):** đáp ứng cả hai hướng trên.

Tên gọi trong một số công cụ hoặc hệ sinh thái có thể được quy ước khác. Khi cấu hình schema registry hoặc viết chính sách phát hành, nhóm cần xác nhận rõ công cụ đang dùng định nghĩa hướng tương thích như thế nào.

### 5.1. Thêm trường tùy chọn

Giả sử phiên bản đầu có các trường `id` và `name`. Phiên bản sau thêm `region`:

~~~json
{
  "id": 17,
  "name": "sensor-a",
  "region": "south"
}
~~~

Thay đổi này thường dễ tương thích nếu consumer cũ bỏ qua trường chưa biết và consumer mới có cách xử lý khi dữ liệu cũ không chứa `region`. Nếu consumer cũ từ chối mọi trường lạ, việc thêm trường vẫn có thể làm hỏng tích hợp. Do đó, hành vi khi gặp trường chưa biết phải là một phần của hợp đồng.

### 5.2. Thêm trường bắt buộc hoặc thay đổi kiểu

Nếu consumer mới yêu cầu `region` luôn hiện diện nhưng producer cũ chưa gửi trường này, consumer mới có thể không đọc được bản ghi cũ. Có thể giảm rủi ro bằng cách cung cấp giá trị mặc định có ý nghĩa, cho phép trường vắng mặt trong giai đoạn chuyển tiếp hoặc triển khai producer trước khi bật yêu cầu mới ở consumer.

Đổi kiểu của trường hiện có cũng có thể phá vỡ tương thích. Ví dụ, trường `id` từng là số nguyên nhưng sau đó chuyển thành chuỗi để chứa mã có ký tự chữ. Consumer cũ có thể cố phân tích chuỗi thành số và thất bại; ngay cả khi chuyển đổi thành công, các giá trị có số 0 ở đầu có thể bị thay đổi. Khi cần thay đổi ý nghĩa hoặc kiểu, thường an toàn hơn nếu thêm trường mới, chuyển đổi theo giai đoạn và ngừng dùng trường cũ sau khi các consumer đã cập nhật.

### 5.3. Giữ ổn định định danh trường

Một số định dạng nhị phân nhận diện trường bằng số thay vì tên. Trong Protocol Buffers, số trường là một phần của wire format. Khi đã phát hành schema, không nên dùng lại số trường đã xóa cho một ý nghĩa khác. Nếu trường không còn dùng, hãy đánh dấu số đó là đã dành riêng theo quy tắc của định dạng. Nếu tái sử dụng, dữ liệu cũ có thể bị giải mã thành trường mới và tạo ra lỗi khó phát hiện.

Tương tự, với enum, consumer nên có cách xử lý giá trị chưa biết. Nếu phiên bản mới thêm trạng thái `PAUSED`, consumer cũ cần giữ được khả năng hoạt động an toàn khi gặp giá trị đó, chẳng hạn ghi nhận giá trị chưa hỗ trợ hoặc chuyển sang nhánh xử lý mặc định đã định nghĩa.

### 5.4. Thứ tự triển khai và phiên bản dữ liệu

Trong hệ thống có nhiều dịch vụ, producer và consumer thường không được cập nhật đồng thời. Một trình tự triển khai an toàn thường là:

1. Phát hành consumer có thể đọc cả dữ liệu cũ và dữ liệu mới, đồng thời xử lý trường mới khi có mặt.
2. Cập nhật producer để bắt đầu ghi trường mới.
3. Theo dõi các consumer và dữ liệu cũ còn tồn tại.
4. Chỉ loại bỏ trường cũ sau khi xác nhận không còn thành phần phụ thuộc.

Phiên bản schema có thể được quản lý bằng registry, metadata bên ngoài, hoặc trường phiên bản trong envelope của thông điệp. Không phải mọi bản ghi đều cần mang một số phiên bản riêng nếu hệ thống đã có cách xác định schema đáng tin cậy. Điều quan trọng là bên nhận phải biết dùng quy tắc nào để giải mã dữ liệu.

## 6. Ví dụ xuyên suốt: gửi số liệu giám sát

Một dịch vụ giám sát thu thập phần trăm sử dụng CPU của các máy và gửi số liệu đến dịch vụ lưu trữ. Bản ghi JSON có thể như sau:

~~~json
{
  "schemaVersion": 1,
  "host": "node-3",
  "capturedAt": "2026-11-30T01:45:00Z",
  "cpuPercent": 72.5
}
~~~

Để trao đổi tin cậy, hai dịch vụ cần thống nhất nhiều hơn cú pháp JSON:

- `schemaVersion` xác định schema hoặc quy tắc diễn giải của bản ghi.
- `host` là định danh máy, được xử lý như chuỗi.
- `capturedAt` dùng thời điểm UTC theo định dạng đã thống nhất.
- `cpuPercent` là số thực trong miền 0 đến 100, với chính sách làm tròn rõ ràng.
- Bản ghi được đóng khung bằng JSONL hoặc một header độ dài nếu truyền qua socket.
- Consumer kiểm tra trường bắt buộc, kiểu và miền giá trị trước khi ghi vào kho dữ liệu.

Ở phiên bản tiếp theo, dịch vụ có thể thêm trường `region`. Consumer mới cần chấp nhận bản ghi phiên bản 1 không có trường này; consumer cũ cần có chính sách rõ ràng khi gặp trường mới. Nếu hai dịch vụ giao tiếp qua TCP, chúng vẫn cần cơ chế framing để biết mỗi payload JSON kết thúc ở đâu. Việc JSON có dấu ngoặc đóng không thay thế cho hợp đồng framing của luồng truyền tải khi nhiều payload được ghép nối.

Ví dụ này cho thấy ba lớp cần phối hợp: framing xác định ranh giới thông điệp, schema xác định cấu trúc và kiểu, còn chính sách tương thích giúp dữ liệu tiếp tục được đọc khi phần mềm thay đổi.

## 7. Lựa chọn định dạng tuần tự hóa

Không có một định dạng phù hợp cho mọi trường hợp. Một số lựa chọn thường gặp:

| Định dạng | Đặc điểm | Thường phù hợp khi |
| --- | --- | --- |
| JSON | Văn bản, dễ đọc, hỗ trợ rộng; kiểu dữ liệu cơ bản tương đối ít | API, cấu hình và tích hợp giữa nhiều ngôn ngữ |
| CSV | Văn bản dạng bảng, đơn giản; kiểu và tên cột phụ thuộc quy ước | Trao đổi dữ liệu bảng và nhập/xuất với công cụ phân tích |
| Protocol Buffers | Nhị phân, dựa trên schema, mã hóa gọn; trường có số định danh | Giao tiếp dịch vụ và hệ thống cần schema có quản lý |
| CBOR hoặc MessagePack | Nhị phân, hỗ trợ nhiều kiểu cấu trúc và thường gọn hơn JSON | Thiết bị, thông điệp nhị phân hoặc môi trường cần giảm kích thước |

Khi lựa chọn, hãy cân nhắc khả năng đọc và gỡ lỗi, kích thước dữ liệu, tốc độ mã hóa/giải mã, hỗ trợ của các ngôn ngữ, yêu cầu schema, khả năng tiến hóa và chi phí vận hành. Định dạng nhị phân không mặc nhiên nhanh hơn trong mọi tình huống; hiệu năng còn phụ thuộc thư viện, kích thước payload, cấp phát bộ nhớ và cách sử dụng. Định dạng dễ đọc cũng không mặc nhiên an toàn: mọi dữ liệu đầu vào vẫn cần được kiểm tra.

## 8. Kiểm tra dữ liệu và an toàn khi giải tuần tự hóa

Dữ liệu đến từ tệp, mạng hoặc dịch vụ khác phải được xem là đầu vào có thể sai hoặc không đáng tin cậy. Một payload phân tích cú pháp thành công chưa chắc hợp lệ về nghiệp vụ. Ví dụ, `cpuPercent` có thể là một số nhưng mang giá trị 900; `host` có thể dài hàng trăm megabyte; hoặc trường bắt buộc có thể bị thiếu.

Bộ giải tuần tự hóa và tầng xác thực nên kiểm tra:

- **Kích thước:** giới hạn độ dài bản ghi, chuỗi, mảng và độ sâu lồng nhau trước khi cấp phát tài nguyên lớn.
- **Kiểu và miền giá trị:** từ chối hoặc xử lý có chủ đích khi gặp kiểu sai, số vượt miền, timestamp không hợp lệ hay enum chưa hỗ trợ.
- **Cấu trúc:** kiểm tra trường bắt buộc, trường trùng lặp, cấu trúc lồng nhau và dữ liệu thừa theo chính sách của định dạng.
- **Tính nhất quán:** kiểm tra quan hệ giữa các trường, chẳng hạn thời điểm kết thúc không được sớm hơn thời điểm bắt đầu.
- **Lỗi truyền tải:** phát hiện header thiếu, payload bị cắt, độ dài không hợp lệ và kết nối đóng giữa chừng.

Tránh giải tuần tự hóa dữ liệu không tin cậy thành đối tượng native có khả năng thực thi hành vi hoặc gọi cơ chế khởi tạo tùy ý. Một số cơ chế tuần tự hóa đối tượng gắn với runtime có thể khôi phục lớp, trạng thái hoặc hành vi phức tạp; nếu xử lý dữ liệu do bên ngoài kiểm soát, điều này có thể mở ra lỗ hổng thực thi mã hoặc truy cập tài nguyên. Với dữ liệu liên dịch vụ, nên ưu tiên định dạng dữ liệu có cấu trúc rõ ràng, schema kiểm soát được và bước xác thực trước khi sử dụng.

Khi ghi dữ liệu ra đĩa, cần quan tâm thêm đến tính toàn vẹn. Một lần ghi có thể bị gián đoạn, khiến bản ghi cuối cùng không hoàn chỉnh. Hệ thống có thể dùng checksum, ghi theo cơ chế tạm rồi đổi tên, hoặc nhật ký có quy tắc phục hồi để phát hiện và xử lý dữ liệu bị hỏng. Với truyền tải, checksum ở tầng phù hợp và cơ chế xác nhận của giao thức giúp phát hiện lỗi theo yêu cầu của hệ thống.

## 9. Quy trình thiết kế một giao thức dữ liệu

Khi xây dựng một định dạng trao đổi dữ liệu, có thể đi theo trình tự sau:

1. **Xác định đơn vị nghiệp vụ:** mỗi bản ghi đại diện cho sự kiện, ảnh chụp trạng thái hay một phần dữ liệu liên tục?
2. **Định nghĩa schema:** liệt kê trường, kiểu, đơn vị, tính bắt buộc, giá trị mặc định và miền hợp lệ.
3. **Chọn định dạng:** cân bằng giữa khả năng đọc, kích thước, hiệu năng, hỗ trợ thư viện và nhu cầu tiến hóa.
4. **Chọn framing:** quy định độ dài cố định, dấu phân cách hay tiền tố độ dài; mô tả cách xử lý bản ghi chưa hoàn chỉnh.
5. **Đặt giới hạn và xác thực:** giới hạn kích thước, độ sâu, số phần tử và kiểm tra dữ liệu trước khi dùng.
6. **Đặt chính sách tương thích:** xác định cách xử lý trường lạ, trường vắng mặt, giá trị enum mới và thay đổi kiểu.
7. **Kiểm thử nhiều phiên bản:** dùng dữ liệu mẫu từ phiên bản cũ và mới để xác nhận producer và consumer có thể phối hợp trong giai đoạn nâng cấp.

Một bộ kiểm thử hữu ích nên bao gồm bản ghi hợp lệ, bản ghi thiếu trường, trường sai kiểu, giá trị ngoài miền, payload bị cắt, độ dài khai báo quá lớn, trường chưa biết và dữ liệu được tạo bởi schema phiên bản trước. Kiểm thử chéo giữa các ngôn ngữ cũng giúp phát hiện khác biệt về số nguyên, số thực, Unicode và thời gian.

## 10. Những điểm cần ghi nhớ

Tuần tự hóa tạo ra hợp đồng để dữ liệu có thể đi qua ranh giới tiến trình, tệp và mạng. Để hợp đồng đó hoạt động lâu dài, cần giải quyết đồng thời ba câu hỏi: bản ghi bắt đầu và kết thúc ở đâu, mỗi trường được diễn giải theo kiểu và quy tắc nào, và phần mềm cũ cùng phần mềm mới có thể trao đổi dữ liệu ra sao.

Framing bảo vệ ranh giới thông điệp trong luồng byte; schema bảo vệ ý nghĩa của trường và kiểu dữ liệu; chính sách tương thích bảo vệ khả năng đọc dữ liệu qua các lần nâng cấp. Khi thiết kế cả ba lớp rõ ràng, hệ thống giảm được lỗi mất đồng bộ, sai kiểu, đọc nhầm bản ghi và gián đoạn tích hợp giữa các thành phần.

### Câu hỏi tự kiểm tra

1. Vì sao một lần gửi dữ liệu qua TCP không nhất thiết tương ứng với một lần đọc dữ liệu ở phía nhận?
2. Khi nào nên dùng dấu phân cách, và vì sao cần quy tắc escape?
3. Trường không xuất hiện khác `null` như thế nào? Vì sao cần quy định rõ?
4. Thêm một trường tùy chọn có thể gây lỗi với consumer cũ trong trường hợp nào?
5. Vì sao không nên tái sử dụng số định danh của trường đã xóa trong một schema nhị phân?
6. Ngoài kiểm tra cú pháp, bộ giải tuần tự hóa cần kiểm tra những giới hạn nào để tránh tiêu thụ tài nguyên quá mức?
