# Xác định thứ tự bản ghi và cách tìm dữ liệu

Khi lưu dữ liệu bằng tệp, ứng dụng cần quyết định hai việc có liên quan nhưng khác nhau: **bản ghi được sắp xếp theo quy tắc nào** và **làm thế nào để tìm nhanh bản ghi cần đọc**. Một tệp có thể chứa bản ghi theo thứ tự ghi vào, theo mã định danh, theo thời gian hoặc theo một khóa nghiệp vụ. Cách sắp xếp đó quyết định những phép tìm kiếm nào có thể thực hiện hiệu quả.

Nếu chỉ có vài bản ghi và mỗi lần đọc đều tải toàn bộ tệp, quét tuần tự thường đơn giản và đủ nhanh. Khi dữ liệu tăng lên, ứng dụng có thể cần sắp xếp tệp, chia dữ liệu thành các vùng, hoặc duy trì một chỉ mục phụ để tìm vị trí bản ghi mà không phải đọc mọi byte. Mỗi lựa chọn đều có chi phí lưu trữ, cập nhật, khôi phục và kiểm tra tính nhất quán riêng.

## Phân biệt thứ tự lưu trữ và thứ tự nghiệp vụ

Một hệ thống tệp lưu các mục trong thư mục và các byte trong tệp, nhưng thứ tự mà chương trình nhìn thấy không tự động là thứ tự nghiệp vụ mong muốn.

- **Thứ tự ghi (insertion order):** bản ghi xuất hiện theo trình tự ứng dụng ghi chúng. Đây là thứ tự tự nhiên của một tệp nhật ký chỉ ghi nối tiếp.
- **Thứ tự vật lý:** vị trí byte thực tế của bản ghi trong tệp. Việc thay thế, nén hoặc sắp xếp lại có thể làm thay đổi vị trí này.
- **Thứ tự logic:** thứ tự do một khóa và quy tắc so sánh xác định, chẳng hạn mã khách hàng tăng dần hoặc thời điểm tạo mới nhất trước.
- **Thứ tự duyệt thư mục:** thứ tự các mục được API hệ thống tệp trả về. Không nên giả định nó luôn theo tên, thời gian tạo hoặc thứ tự tạo.
- **Thứ tự kết quả:** thứ tự ứng dụng cần trả về cho một yêu cầu cụ thể. Nó có thể khác thứ tự lưu trữ, ví dụ lưu theo mã nhưng hiển thị theo thời gian cập nhật.

Ví dụ, một ứng dụng ghi đơn hàng nối tiếp vào `orders.log`. Bản ghi cuối tệp thường là bản ghi được ghi gần đây nhất, nhưng điều đó không có nghĩa các đơn hàng trong tệp đang được sắp xếp theo mã đơn. Nếu cần liệt kê theo mã hoặc theo trạng thái, ứng dụng phải sắp xếp kết quả hoặc chọn một mô hình lưu trữ khác.

Khi liệt kê thư mục, hãy sắp xếp rõ ràng nếu kết quả cần ổn định:

```java
try (var paths = Files.list(dataDirectory)) {
    paths.filter(path -> Files.isRegularFile(
             path, LinkOption.NOFOLLOW_LINKS))
         .sorted(Comparator.comparing(
             path -> path.getFileName().toString()
         ))
         .forEach(System.out::println);
}
```

Đoạn mã này chỉ giữ các mục là tệp thông thường, không đi theo symbolic link, rồi sắp xếp tên theo thứ tự từ điển của chuỗi Java. Nó không tự tạo thứ tự số học hoặc thứ tự thời gian. Ví dụ, chuỗi `item-10` có thể đứng trước `item-2`. Nếu cần thứ tự số, ngày giờ hoặc quy tắc ngôn ngữ cụ thể, hãy phân tích khóa rồi dùng comparator tương ứng.

## Thiết kế khóa sắp xếp ổn định

Để có thứ tự xác định, ứng dụng cần mô tả rõ khóa sắp xếp. Một khóa tốt phải phản ánh đúng nghiệp vụ và có quy tắc so sánh nhất quán.

### Chọn khóa chính và khóa phụ

Nếu hai bản ghi có cùng giá trị khóa chính, thứ tự giữa chúng có thể không xác định. Hãy thêm một khóa phụ duy nhất, thường là mã định danh:

```java
Comparator<Record> order = Comparator
    .comparing(Record::createdAt)
    .thenComparing(Record::id);
```

Comparator trên sắp xếp theo `createdAt` tăng dần; nếu hai thời điểm bằng nhau, mã `id` quyết định thứ tự. Khi muốn mới nhất trước nhưng mã vẫn tăng dần trong cùng thời điểm, có thể đảo riêng thành phần thời gian:

```java
Comparator<Record> newestFirst = Comparator
    .comparing(Record::createdAt, Comparator.reverseOrder())
    .thenComparing(Record::id);
```

Không nên đảo toàn bộ comparator nếu quy tắc nghiệp vụ chỉ yêu cầu đảo một trường, vì việc đó cũng đảo thứ tự của các khóa phụ.

### Chuẩn hóa giá trị trước khi so sánh

Các giá trị nhìn giống nhau có thể có biểu diễn khác nhau. Ví dụ, mã `ab-12` và `AB-12` có thể được coi là cùng mã hoặc khác mã tùy nghiệp vụ. Tên tiếng Việt có dấu, chuỗi Unicode ở dạng tổ hợp, số có phần đệm số 0 và thời gian có múi giờ cũng cần quy tắc rõ ràng.

- Với mã định danh không phân biệt hoa thường, chuẩn hóa theo một quy tắc cố định khi ghi và khi tìm. Đừng dùng locale mặc định của máy cho một khóa cần ổn định giữa các máy.
- Với chuỗi hiển thị theo ngôn ngữ, thứ tự từ điển có thể cần `Collator`; kết quả phụ thuộc locale và cấu hình so sánh. Nếu cần tái tạo thứ tự qua nhiều phiên bản môi trường, hãy lưu hoặc phiên bản hóa quy tắc chuẩn hóa.
- Với thời gian, lưu một biểu diễn thống nhất như epoch hoặc `Instant`; chỉ chuyển sang múi giờ địa phương khi hiển thị.
- Với số, so sánh theo giá trị số thay vì so sánh chuỗi. Chuỗi `"100"` và `"20"` không có thứ tự số học như hai số nguyên tương ứng.
- Không thay đổi khóa sắp xếp của bản ghi mà không cập nhật chỉ mục hoặc di chuyển bản ghi đến đúng vị trí mới.

Khóa phụ duy nhất giúp tạo **thứ tự toàn phần**: với hai bản ghi khác nhau, quy tắc có thể xác định bản ghi nào đứng trước. Điều này quan trọng khi phân trang, tạo snapshot, so sánh kết quả kiểm thử và tiếp tục xử lý sau khi ứng dụng khởi động lại.

## Các mô hình tổ chức bản ghi trong tệp

Không có một cách lưu duy nhất phù hợp cho mọi loại dữ liệu. Hãy chọn cấu trúc dựa trên kiểu cập nhật và truy vấn chủ yếu.

### Một tệp nối tiếp (append-only)

Mỗi bản ghi mới được thêm vào cuối tệp. Mô hình này phù hợp với nhật ký sự kiện, lịch sử thay đổi và dữ liệu cần giữ thứ tự phát sinh.

```text
events.log
  record 1 -> record 2 -> record 3 -> record 4 -> ...
```

Ưu điểm là ghi nối tiếp tương đối đơn giản, không phải di chuyển các bản ghi cũ và có thể phát lại sự kiện theo thứ tự. Nhược điểm là tìm một mã bất kỳ thường cần quét từ đầu, tệp ngày càng lớn và cập nhật bản ghi cũ thường phải ghi sự kiện hiệu chỉnh hoặc tạo tệp snapshot mới.

Nếu nhiều tiến trình cùng ghi, ứng dụng còn phải điều phối việc nối tiếp để tránh các bản ghi đan xen hoặc bị ghi một phần. Một dòng log kết thúc bằng ký tự xuống dòng có thể giúp phát hiện bản ghi cuối chưa hoàn chỉnh, nhưng không tự giải quyết mọi trường hợp ghi đồng thời hoặc mất điện.

### Một tệp cho mỗi đối tượng

Mỗi đối tượng được lưu trong một tệp riêng, thường đặt tên theo mã định danh:

```text
records/
  0001.json
  0002.json
  0003.json
```

Khi đã biết ID, ứng dụng có thể tạo đường dẫn và đọc trực tiếp. Cách này phù hợp với dữ liệu độc lập, ít quan hệ và cần thay thế từng đối tượng. Tuy nhiên, tìm theo một thuộc tính khác ID vẫn có thể phải duyệt mọi tệp. Một thư mục chứa quá nhiều mục cũng có thể gây khó khăn cho thao tác liệt kê, sao lưu hoặc quản lý.

Không đưa trực tiếp chuỗi do người dùng cung cấp vào tên đường dẫn. Hãy xác thực ID theo định dạng cho phép hoặc ánh xạ ID sang tên tệp an toàn. Nếu không, các thành phần như `..`, dấu phân cách hoặc ký tự đặc biệt có thể làm đường dẫn thoát khỏi thư mục dữ liệu dự kiến.

### Tệp đã sắp xếp theo khóa

Ứng dụng có thể tạo một tệp snapshot chứa các bản ghi theo thứ tự khóa tăng dần. Khi đó có thể dùng tìm kiếm nhị phân nếu có cách xác định vị trí bản ghi giữa tệp.

Ưu điểm là tìm kiếm theo khóa và đọc một khoảng khóa liên tiếp có thể hiệu quả. Nhược điểm là chèn hoặc sửa khóa thường phải ghi lại một phần lớn hoặc toàn bộ tệp. Mô hình này phù hợp hơn với dữ liệu đọc nhiều, cập nhật theo lô hoặc snapshot định kỳ.

### Tệp phân vùng (partitioned files)

Thay vì để tất cả bản ghi trong một tệp hoặc một thư mục, ứng dụng chia chúng theo một phần của khóa:

```text
records/
  00/
  01/
  02/
  ...
  ff/
```

Ví dụ, thư mục con được chọn từ hai ký tự đầu của mã băm ID. Khi tìm theo ID, ứng dụng tính phân vùng rồi chỉ tìm trong tệp hoặc thư mục tương ứng. Phân vùng giảm phạm vi quét, nhưng không tự tạo thứ tự sắp xếp trong mỗi phân vùng. Nếu cần truy vấn theo thời gian, có thể chia theo ngày hoặc tháng; cần lưu ý phân vùng theo thời gian có thể làm một số phân vùng nóng hơn các phân vùng khác.

Khi thay đổi thuật toán phân vùng hoặc số lượng phân vùng, cần có phiên bản cấu trúc và kế hoạch di chuyển. Nếu ứng dụng tự suy ra vị trí chỉ từ cấu hình hiện tại, thay đổi cấu hình có thể khiến dữ liệu cũ không còn được tìm thấy.

## Chọn cách tìm kiếm phù hợp

Chiến lược tìm kiếm phụ thuộc vào quy mô dữ liệu, thứ tự của tệp và tần suất cập nhật.

| Cách tìm | Điều kiện | Chi phí điển hình | Phù hợp khi |
|---|---|---|---|
| Quét tuần tự | Không cần thứ tự đặc biệt | O(n) lần kiểm tra bản ghi | Tập dữ liệu nhỏ, truy vấn ít hoặc cần đọc toàn bộ |
| Bản đồ trong bộ nhớ | Có thể nạp và giữ khóa trong RAM | Tra cứu trung bình gần O(1), nhưng cần xây dựng O(n) | Ứng dụng chạy lâu và dữ liệu vừa với bộ nhớ |
| Tìm kiếm nhị phân | Dữ liệu được sắp xếp theo cùng khóa tìm | O(log n) lần so sánh, nếu truy cập phần tử hiệu quả | Snapshot tĩnh hoặc dữ liệu ít thay đổi |
| Chỉ mục offset | Chỉ mục ánh xạ khóa đến vị trí byte | Tra cứu chỉ mục rồi đọc vùng dữ liệu | Tệp lớn, truy cập ngẫu nhiên thường xuyên |
| Phân vùng | Có thể tính vùng từ khóa truy vấn | Chỉ quét một phần dữ liệu | Dữ liệu lớn và khóa phân vùng phù hợp truy vấn |

Các độ phức tạp trên mô tả số thao tác logic, không phải thời gian đĩa thực tế. Đọc ngẫu nhiên có thể tốn nhiều lần truy cập thiết bị hơn đọc tuần tự; cache hệ điều hành, kích thước bản ghi và kiểu lưu trữ đều ảnh hưởng hiệu năng.

### Quét tuần tự

Quét tuần tự là cách dễ triển khai nhất: đọc từng bản ghi, kiểm tra điều kiện và giữ lại kết quả phù hợp. Với một tệp JSON Lines nhỏ, có thể dùng `Files.lines`:

```java
try (Stream<String> lines = Files.lines(
        path, StandardCharsets.UTF_8)) {
    Optional<String> found = lines
        .filter(line -> hasId(line, requestedId))
        .findFirst();
}
```

Ví dụ giả định `hasId` có thể kiểm tra một dòng đã được phân tích đúng định dạng. Không nên tìm ID bằng cách dò chuỗi con tùy tiện, vì giá trị có thể xuất hiện trong trường khác hoặc trong nội dung đã escape. Với JSON, hãy dùng parser để đọc trường có cấu trúc.

Quét tuần tự có thể là lựa chọn tốt ngay cả khi số bản ghi tương đối lớn nếu truy vấn hiếm, dữ liệu đọc một lần hoặc thiết bị có thông lượng tuần tự cao. Đừng thêm chỉ mục trước khi đo được chi phí quét thực tế.

### Bản đồ trong bộ nhớ

Nếu dữ liệu đủ nhỏ để nạp vào RAM, ứng dụng có thể tạo `Map<String, Record>` khi khởi động. Việc tra cứu theo ID sau đó thường nhanh, nhưng thời gian khởi động và bộ nhớ tăng theo số bản ghi. Nếu ứng dụng cập nhật tệp mà quên cập nhật map, dữ liệu trả về sẽ cũ; nếu nhiều tiến trình dùng các bản map riêng, chúng có thể nhìn thấy các trạng thái khác nhau.

```java
Map<String, Record> byId = new HashMap<>();
for (Record record : loadAllRecords(dataFile)) {
    byId.put(record.id(), record);
}

Record result = byId.get(requestedId);
```

Hãy xác định lúc nào map được nạp lại, cách cập nhật sau mỗi lần ghi và cách xử lý khi đọc dữ liệu bị lỗi. Map trong bộ nhớ là cấu trúc tăng tốc; tệp vẫn là nguồn dữ liệu bền vững nếu ứng dụng đã chọn mô hình đó.

### Tìm kiếm nhị phân trên dữ liệu đã sắp xếp

Tìm kiếm nhị phân liên tục chia đôi khoảng tìm kiếm. Nó chỉ đúng khi các bản ghi được sắp xếp theo đúng comparator dùng để tìm. Nếu tệp không được sắp xếp, hoặc thứ tự bị phá vỡ sau một lần cập nhật, kết quả tìm kiếm có thể sai dù thuật toán được cài đặt đúng.

Với danh sách trong bộ nhớ, Java có thể dùng `Collections.binarySearch`:

```java
int index = Collections.binarySearch(sortedRecords, probe, order);
if (index >= 0) {
    Record record = sortedRecords.get(index);
}
```

`sortedRecords` phải được sắp xếp theo cùng `order`. Nếu có nhiều bản ghi bằng khóa tìm, binary search có thể trả về một vị trí bất kỳ trong nhóm bằng nhau; muốn lấy tất cả bản ghi cùng khóa, cần tìm biên trái và biên phải hoặc quét tiếp hai phía.

Tìm kiếm nhị phân trên tệp không đơn giản như trên `List`. Nếu mỗi bản ghi có độ dài thay đổi, chương trình không thể tính vị trí byte ở giữa chỉ bằng số thứ tự bản ghi. Một giải pháp là tạo bảng offset, hoặc tạo chỉ mục thưa chứa khóa và vị trí byte của một số bản ghi mốc.

## Định dạng bản ghi quyết định khả năng truy cập

Muốn tìm một bản ghi trong tệp, trước hết ứng dụng phải xác định được ranh giới bản ghi. Một số định dạng phổ biến:

- **JSON Lines hoặc CSV:** mỗi bản ghi chiếm một dòng. Dễ đọc và trao đổi, nhưng cần quy tắc escape dấu xuống dòng, dấu phân cách và encoding. Không nên giả định một bản ghi CSV luôn tương ứng với đúng một dòng vật lý nếu trường có thể chứa newline được quote.
- **Độ dài cố định:** mỗi bản ghi chiếm đúng N byte. Có thể tính vị trí bản ghi thứ k bằng `k * N`, thuận lợi cho truy cập ngẫu nhiên. Cần xử lý encoding và padding ở mức byte, không tính độ dài bằng số ký tự Java.
- **Độ dài tiền tố (length-prefixed):** mỗi bản ghi bắt đầu bằng trường độ dài, theo sau là payload. Cho phép bản ghi có kích thước thay đổi và đọc tuần tự từng bản ghi. Độ dài phải có giới hạn để tránh cấp phát bộ nhớ quá lớn khi dữ liệu hỏng.
- **Container có header và directory:** tệp có header mô tả phiên bản, bảng vị trí hoặc chỉ mục. Cách này cho phép truy cập ngẫu nhiên nhưng đòi hỏi quy trình cập nhật header và nội dung nhất quán.

Với UTF-8, số byte của một chuỗi có thể khác số ký tự hoặc số đơn vị `char` trong Java. Nếu chỉ mục lưu offset byte, hãy tính offset từ byte thực sự được ghi, chẳng hạn sau khi encode bằng `StandardCharsets.UTF_8`; không dùng `String.length()` làm độ dài byte.

Ví dụ minh họa ghi một bản ghi có độ dài tiền tố 4 byte:

```java
byte[] payload = json.getBytes(StandardCharsets.UTF_8);
ByteBuffer record = ByteBuffer.allocate(Integer.BYTES + payload.length);
record.putInt(payload.length);
record.put(payload);
record.flip();

while (record.hasRemaining()) {
    channel.write(record);
}
```

Ví dụ giả định `channel` đã được mở với chế độ ghi và ứng dụng đã kiểm tra kích thước payload trước khi cấp phát. Khi đọc, cần đọc đủ 4 byte độ dài, kiểm tra độ dài không âm và không vượt giới hạn cấu hình, rồi đọc đủ số byte payload. Một lần gọi `FileChannel.read` có thể đọc ít hơn số byte yêu cầu; cần lặp đến khi đủ hoặc phát hiện EOF bất thường.

## Chỉ mục phụ ánh xạ khóa đến vị trí byte

Khi tệp dữ liệu lớn và truy vấn theo ID diễn ra thường xuyên, ứng dụng có thể duy trì một chỉ mục phụ:

```text
records.dat                 records.idx
----------------------      -----------------------------
header                      key       offset      length
record A                    A-102     128         84
record B                    B-015     212         97
record C                    C-221     309         76
...
```

Chỉ mục cho biết bản ghi bắt đầu ở byte nào và có độ dài bao nhiêu. Khi tìm một ID, ứng dụng tra chỉ mục rồi đọc đúng vùng byte trong tệp dữ liệu. Chỉ mục có thể được lưu dưới dạng map trong RAM, tệp đã sắp xếp theo khóa, bảng băm hoặc cấu trúc cây. Mỗi cấu trúc có đặc tính riêng về tốc độ tìm, phạm vi truy vấn và chi phí cập nhật.

Offset là vị trí byte, không phải số thứ tự bản ghi hay vị trí ký tự. Nếu ứng dụng nén lại, sắp xếp lại hoặc thay thế tệp dữ liệu, offset cũ có thể không còn đúng. Vì vậy, chỉ mục cần gắn với phiên bản hoặc định danh của snapshot dữ liệu mà nó mô tả.

### Chỉ mục thưa

Nếu chỉ mục đầy đủ quá lớn, có thể lưu một mốc sau mỗi K bản ghi:

```text
key A-000 -> offset 0
key A-500 -> offset 42000
key B-000 -> offset 87000
...
```

Khi tìm `A-327`, ứng dụng tìm mốc gần nhất không lớn hơn khóa đó, nhảy đến offset tương ứng rồi quét tuần tự đến khi tìm thấy hoặc vượt qua khóa cần tìm. Cách này tiết kiệm dung lượng chỉ mục, đổi lại mỗi lần tìm cần quét một đoạn nhỏ. K càng lớn thì chỉ mục càng nhỏ nhưng đoạn quét trung bình càng dài.

### Tìm kiếm theo khoảng

Nếu tệp được sắp xếp theo thời gian hoặc khóa số, chỉ mục có thể hỗ trợ tìm bản ghi trong một khoảng. Ứng dụng tìm vị trí bắt đầu của khóa thấp nhất, sau đó đọc tuần tự đến khi vượt quá khóa trên. Cách này hiệu quả hơn việc thực hiện nhiều truy vấn độc lập khi các bản ghi nằm gần nhau trên đĩa.

## Giữ dữ liệu và chỉ mục nhất quán

Chỉ mục tăng tốc tìm kiếm nhưng tạo thêm một bản sao thông tin về dữ liệu. Nếu tệp đã thay đổi mà chỉ mục chưa thay đổi, ứng dụng có thể đọc sai offset, trả về bản ghi cũ hoặc bỏ sót bản ghi mới. Đây là một trong những rủi ro chính khi tự xây dựng mô hình lưu trữ dựa trên tệp.

Một số cách giảm rủi ro:

1. **Xây lại chỉ mục từ nguồn dữ liệu.** Lưu chỉ mục như dữ liệu có thể tái tạo. Khi khởi động, kiểm tra chỉ mục; nếu thiếu hoặc không hợp lệ thì quét tệp và tạo lại.
2. **Gắn chỉ mục với phiên bản dữ liệu.** Header của dữ liệu và chỉ mục có thể chứa generation ID, phiên bản định dạng, kích thước hoặc checksum. Chỉ sử dụng chỉ mục khi metadata khớp với snapshot tương ứng.
3. **Tạo snapshot mới rồi công bố.** Ghi tệp dữ liệu và chỉ mục mới vào tên tạm, kiểm tra chúng, sau đó công bố một manifest nhỏ trỏ đến cặp phiên bản đã hoàn tất. Việc thay thế manifest cần được thiết kế nguyên tử trên hệ thống tệp đích.
4. **Dùng log hoặc journal cho cập nhật tăng dần.** Ghi thay đổi theo thứ tự vào log có thể phục hồi, sau đó áp dụng vào snapshot và chỉ mục. Cần xác định điểm commit, cách xử lý bản ghi cuối chưa hoàn chỉnh và quy trình phát lại log.
5. **Khóa các thao tác ghi.** Nếu nhiều tiến trình cùng sửa dữ liệu và chỉ mục, cần khóa liên tiến trình hoặc một tiến trình ghi duy nhất. `synchronized` chỉ điều phối luồng trong cùng JVM.

Không nên giả định hai lần `Files.move` riêng biệt cho tệp dữ liệu và tệp chỉ mục tạo thành một giao dịch chung. Nếu ứng dụng dừng giữa hai lần thay thế, một tệp có thể thuộc phiên bản mới trong khi tệp kia vẫn thuộc phiên bản cũ. Manifest trỏ đến các tên phiên bản bất biến hoặc một journal có quy tắc phục hồi rõ ràng giúp xử lý trạng thái dở dang tốt hơn.

Với dữ liệu quan trọng, cần kết hợp ghi tệp tạm, kiểm tra nội dung, `FileChannel.force(true)` khi yêu cầu độ bền đòi hỏi, thay thế an toàn và kiểm tra phục hồi sau sự cố. Khả năng bền vững cuối cùng vẫn phụ thuộc hệ điều hành, hệ thống tệp và thiết bị lưu trữ.

## Ví dụ: đọc một bản ghi theo offset

Giả sử chỉ mục đã cung cấp offset byte và độ dài payload của một bản ghi. Có thể dùng `FileChannel` để đọc đúng vùng dữ liệu:

```java
static byte[] readRecord(
        FileChannel channel,
        long offset,
        int length) throws IOException {

    if (offset < 0 || length < 0 || length > 1_000_000) {
        throw new IllegalArgumentException("Offset hoặc length không hợp lệ");
    }

    long fileSize = channel.size();
    if (offset > fileSize || length > fileSize - offset) {
        throw new EOFException("Vùng bản ghi vượt quá kích thước tệp");
    }

    ByteBuffer buffer = ByteBuffer.allocate(length);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Bản ghi bị cắt cụt");
        }
        if (count == 0) {
            continue;
        }
        position += count;
    }
    return buffer.array();
}
```

Đây là ví dụ đọc payload đã biết độ dài; nó chưa đọc header độ dài, chưa xác thực checksum và chưa khóa snapshot trong lúc đọc. Trong ứng dụng thực tế, chỉ mục phải được kiểm tra thuộc cùng phiên bản tệp; nếu tiến trình khác có thể thay thế tệp giữa lúc mở và lúc tra chỉ mục, cần cơ chế giữ snapshot hoặc khóa phù hợp. Với bản ghi dài, có thể dùng buffer theo khối thay vì cấp phát toàn bộ payload trong RAM.

## Cập nhật dữ liệu đã sắp xếp

Tệp đã sắp xếp giúp tìm nhanh, nhưng cập nhật có thể đắt. Giả sử tệp chứa 1 triệu bản ghi theo ID. Chèn một bản ghi vào giữa tệp có thể yêu cầu di chuyển phần dữ liệu phía sau hoặc tạo snapshot mới. Có ba chiến lược phổ biến:

- **Đọc nhiều, ghi theo lô:** gom các thay đổi, sắp xếp chúng rồi tạo lại snapshot định kỳ. Phù hợp với báo cáo hoặc dữ liệu tham chiếu ít thay đổi.
- **Tệp nền cộng log thay đổi:** giữ snapshot đã sắp xếp và ghi cập nhật mới vào log nối tiếp. Khi đọc, kết hợp snapshot với các thay đổi chưa compact. Định kỳ hợp nhất log vào snapshot.
- **Chọn cấu trúc hỗ trợ cập nhật:** dùng nhiều segment đã sắp xếp, chỉ mục cây hoặc một cơ sở dữ liệu nhúng nếu chi phí tự duy trì chỉ mục và khôi phục đã vượt lợi ích của lưu tệp thuần túy.

Khi compact hoặc tạo snapshot, hãy giữ lại một bản phiên bản cũ cho đến khi snapshot mới và chỉ mục mới đã được xác minh và công bố. Sau đó mới dọn dữ liệu cũ theo chính sách an toàn. Quy trình phải chịu được việc tiến trình dừng ở bất kỳ bước nào.

## Kiểm thử thứ tự và khả năng tìm kiếm

Một mô hình lưu trữ có thể trả về đúng dữ liệu trong trường hợp bình thường nhưng sai khi khóa trùng, dữ liệu bị hỏng hoặc chỉ mục cũ. Hãy kiểm thử các trường hợp sau:

- Nhiều bản ghi có cùng khóa chính nhưng khác khóa phụ.
- Khóa có chữ hoa, chữ thường, dấu tiếng Việt, ký tự Unicode tổ hợp và giá trị rỗng.
- Số có độ dài chuỗi khác nhau, ngày giờ ở các múi giờ và thời điểm trùng nhau.
- Tệp rỗng, bản ghi cuối bị cắt cụt, delimiter hoặc length prefix không hợp lệ.
- Offset nằm ngoài kích thước tệp, độ dài quá lớn và checksum không khớp.
- Chỉ mục bị thiếu, bị cũ hoặc thuộc snapshot khác.
- Tiến trình dừng giữa lúc ghi dữ liệu, cập nhật chỉ mục hoặc công bố manifest.
- Hai tiến trình đồng thời thêm, sửa hoặc compact dữ liệu.
- Kết quả quét tuần tự, kết quả tra chỉ mục và kết quả tìm kiếm nhị phân phải giống nhau trên cùng một snapshot.

Một cách kiểm tra hữu ích là tạo dữ liệu thử ngẫu nhiên, chạy cùng một truy vấn qua hai đường: quét toàn bộ để làm kết quả tham chiếu và tìm qua chỉ mục để so sánh. Khi có sai khác, cần giữ lại seed và tệp đầu vào để tái hiện lỗi.

## Quy trình chọn mô hình

Trước khi thiết kế tệp dữ liệu, hãy trả lời lần lượt:

1. **Truy vấn chủ yếu theo khóa nào?** ID, thời gian, trạng thái, tên hay nhiều điều kiện kết hợp?
2. **Kết quả cần thứ tự gì?** Thứ tự ghi, theo khóa tăng dần, mới nhất trước hay thứ tự nhiều trường? Xác định cả khóa phụ để kết quả ổn định.
3. **Dữ liệu thay đổi thường xuyên đến đâu?** Dữ liệu gần như bất biến phù hợp với tệp sắp xếp và chỉ mục tĩnh; dữ liệu cập nhật liên tục cần chiến lược log, segment hoặc cấu trúc hỗ trợ cập nhật.
4. **Quy mô và kiểu truy cập ra sao?** Quét tuần tự, map trong RAM, tìm nhị phân hay chỉ mục offset sẽ phù hợp tùy số lượng bản ghi và tỷ lệ truy vấn.
5. **Bản ghi có thể xác định vị trí bằng cách nào?** Độ dài cố định, length prefix, delimiter có escape hay bảng offset?
6. **Chỉ mục được xây lại hoặc khôi phục thế nào?** Xác định nguồn dữ liệu chuẩn, phiên bản, checksum, khóa ghi và điểm commit.
7. **Có cần nhiều tiến trình cùng truy cập không?** Nếu có, thiết kế khóa và snapshot phải tính đến cập nhật đồng thời và thay thế tệp.

Với tập dữ liệu nhỏ, ít truy vấn, hãy bắt đầu bằng định dạng dễ đọc và quét tuần tự. Khi cần tra cứu thường xuyên theo ID, cân nhắc map trong RAM hoặc chỉ mục phụ có thể xây lại. Khi cần truy vấn theo khoảng, hãy cân nhắc sắp xếp theo khóa và lưu offset. Nếu dữ liệu thay đổi liên tục, nhiều khóa truy vấn hoặc cần giao dịch phức tạp, hãy đánh giá lại liệu cơ sở dữ liệu có giảm tổng độ phức tạp tốt hơn hay không.

## Kết luận

Thứ tự bản ghi phải xuất phát từ quy tắc nghiệp vụ rõ ràng, có khóa phụ để tạo kết quả ổn định và được giữ nhất quán sau mỗi lần cập nhật. Cách tìm dữ liệu có thể bắt đầu bằng quét tuần tự, sau đó mở rộng sang map trong bộ nhớ, tìm kiếm nhị phân, phân vùng hoặc chỉ mục offset khi phép đo cho thấy cần thiết. Với mọi chỉ mục phụ, hãy coi tính nhất quán và khả năng xây lại là một phần của thiết kế lưu trữ: offset chỉ có ý nghĩa với đúng phiên bản tệp, và việc cập nhật dữ liệu cùng chỉ mục phải có quy trình phục hồi khi ứng dụng dừng giữa chừng.
