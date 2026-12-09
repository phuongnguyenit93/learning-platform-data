# Xác định đơn vị dữ liệu và khóa nhận diện cần lưu

## 1. Vì sao phải quyết định trước khi tạo tệp?

Khi dùng Java `Path` và `Files` để lưu dữ liệu, câu hỏi đầu tiên không phải là “ghi chuỗi JSON vào đâu?” mà là “một lần lưu sẽ đại diện cho phần dữ liệu nào, và làm sao nhận ra đúng phần dữ liệu đó ở những lần đọc sau?”. Hai quyết định này tạo thành nền tảng của mô hình lưu trữ.

**Đơn vị dữ liệu cần lưu** (persistence unit) là phần dữ liệu được ứng dụng đọc, ghi, thay thế, sao lưu hoặc phục hồi như một đơn vị. Nó có thể là một giá trị cấu hình, một bản ghi, một nhóm bản ghi có quan hệ chặt chẽ, một snapshot hoặc một sự kiện trong nhật ký.

**Khóa nhận diện** (identity key) là giá trị dùng để phân biệt một đơn vị dữ liệu với các đơn vị khác và tìm lại nó ổn định theo thời gian. Khóa có thể là UUID, số thứ tự, mã nghiệp vụ hoặc tổ hợp nhiều thành phần.

Nếu chọn đơn vị quá nhỏ, một thay đổi nghiệp vụ có thể phải ghi nhiều tệp và để lại trạng thái không đồng bộ khi gặp lỗi. Nếu chọn đơn vị quá lớn, một cập nhật nhỏ có thể phải đọc và ghi lại khối dữ liệu lớn, làm tăng xung đột và chi phí I/O. Nếu chọn khóa không ổn định, ứng dụng có thể không tìm lại được dữ liệu hoặc vô tình ghi đè một đơn vị khác.

Trong module `DATA_PERSISTENCE_FILE_PERSISTENCE`, các quyết định này cần gắn với mục tiêu lưu trữ bền vững bằng tệp: tổ chức dữ liệu, kiểm soát toàn vẹn, phối hợp truy cập, phục hồi sự cố và backup. Vì vậy, mô hình dữ liệu phải được xác định trước khi thiết kế tên tệp và thư mục.

## 2. Phân biệt đối tượng trong chương trình và đơn vị lưu trữ

Một lớp Java không nhất thiết tương ứng với một tệp. Đối tượng trong bộ nhớ có thể tồn tại ngắn hạn, chứa cache, logger, kết nối hoặc dữ liệu tính toán tạm thời. Những thành phần đó thường không nên được tuần tự hóa trực tiếp.

Ví dụ, một màn hình quản lý công việc có thể dùng các lớp sau:

- `Task`: thông tin nghiệp vụ của một công việc.
- `TaskService`: xử lý tạo, sửa, hoàn thành và xóa công việc.
- `TaskRepository`: tìm và lưu công việc.
- `TaskCache`: giữ các công việc thường dùng trong bộ nhớ.

Đơn vị lưu trữ nên chứa trạng thái nghiệp vụ cần tồn tại qua lần khởi động ứng dụng, chẳng hạn mã công việc, mã dự án, tiêu đề, trạng thái và thời điểm cập nhật. Nó không nên chứa `TaskService`, `TaskRepository` hay cache đang chạy.

Một mô hình lưu trữ rõ ràng thường có ba lớp khái niệm:

1. **Định danh:** khóa dùng để tìm đúng dữ liệu.
2. **Nội dung:** các trường nghiệp vụ được lưu.
3. **Metadata lưu trữ:** phiên bản định dạng, thời điểm tạo/cập nhật, số thế hệ hoặc checksum khi cần.

Ví dụ JSON:

```json
{
  "schemaVersion": 1,
  "id": "8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1",
  "projectId": "e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13",
  "title": "Hoàn thiện màn hình đăng nhập",
  "state": "IN_PROGRESS",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-03T10:30:00Z"
}
```

Trường `id` là định danh của công việc; `projectId` là tham chiếu đến dự án; `schemaVersion` mô tả phiên bản cấu trúc dữ liệu. Không nên dùng tiêu đề làm định danh vì người dùng có thể đổi tiêu đề và hai công việc có thể có cùng tiêu đề.

## 3. Chọn đơn vị dữ liệu theo ranh giới nghiệp vụ

Đơn vị lưu trữ tốt thường phản ánh phần dữ liệu mà ứng dụng cần đọc và cập nhật cùng nhau. Hãy bắt đầu bằng cách xác định các thao tác nghiệp vụ chính, sau đó hỏi phần dữ liệu nào phải nhất quán sau mỗi thao tác.

### 3.1. Một giá trị hoặc một tài liệu cấu hình

Ví dụ: cấu hình giao diện, tùy chọn ứng dụng hoặc thông tin phiên bản hiện tại.

Mô hình này phù hợp khi dữ liệu nhỏ, được đọc cùng nhau và thường được cập nhật như một khối. Có thể lưu một tệp `settings.json` hoặc `application.json`.

Ưu điểm là đơn giản, dễ backup và dễ thay thế bằng snapshot. Nhược điểm là nếu nhiều phần độc lập cùng sửa một tài liệu, chúng có thể tranh chấp và mỗi lần cập nhật phải xử lý toàn bộ tài liệu.

### 3.2. Một tệp cho mỗi thực thể hoặc aggregate

Ví dụ: mỗi công việc, khách hàng hoặc đơn hàng có một tệp riêng:

```text
data/
  tasks/
    8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1.json
    1b8d4c61-9d8e-4e44-9c8a-0d47c7d4a0a2.json
  projects/
    e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13.json
```

Mô hình này thuận tiện khi cần tìm, cập nhật hoặc backup từng đơn vị riêng. Một tệp có thể chứa một thực thể độc lập hoặc một **aggregate**: nhóm đối tượng phải được thay đổi cùng nhau để bảo đảm quy tắc nghiệp vụ.

Ví dụ, một đơn hàng có thể chứa các dòng hàng, địa chỉ giao hàng và trạng thái thanh toán. Nếu các dòng hàng chỉ có ý nghĩa trong phạm vi đơn hàng, lưu chúng cùng tài liệu đơn hàng có thể giúp cập nhật đơn hàng như một đơn vị. Nếu dòng hàng có vòng đời độc lập và được truy vấn riêng, có thể cần mô hình tách riêng.

Không nên mặc định “một class = một file”. Hãy xem xét ranh giới cập nhật và quy tắc nghiệp vụ trước.

### 3.3. Một tệp chứa một tập hợp bản ghi

Ví dụ: `tasks.json` chứa danh sách toàn bộ công việc.

Cách này dễ triển khai với dữ liệu nhỏ, số lượng bản ghi ít và các thao tác thường đọc cả danh sách. Tuy nhiên, mỗi lần thay đổi một công việc có thể phải đọc, tuần tự hóa và ghi lại toàn bộ tập hợp. Hai tiến trình sửa hai công việc khác nhau vẫn có thể xung đột vì cùng thay thế một tệp.

Nếu tập hợp tăng lớn, thao tác tìm kiếm có thể phải quét toàn bộ dữ liệu. Khi đó cần chỉ mục hoặc chuyển sang cách tổ chức theo từng bản ghi.

### 3.4. Nhật ký chỉ ghi nối tiếp (append-only log)

Một nhật ký phù hợp khi dữ liệu là chuỗi sự kiện theo thời gian: lịch sử thao tác, sự kiện đồng bộ hoặc các thay đổi cần phát lại.

Ví dụ:

```text
events/
  task-events.log
```

Mỗi dòng hoặc bản ghi có thể mang mã sự kiện, mã thực thể, số thứ tự, thời điểm và nội dung sự kiện. Nhật ký giúp giữ lịch sử và dựng lại trạng thái, nhưng cần định nghĩa ranh giới bản ghi, cách phát hiện phần cuối bị ghi dở, xử lý sự kiện trùng và quy tắc nén/compact thành snapshot.

Không nên dùng log làm kho dữ liệu duy nhất nếu ứng dụng không có quy trình phát lại, kiểm tra và phục hồi rõ ràng.

### 3.5. Snapshot và chỉ mục

Snapshot là ảnh chụp trạng thái tại một thời điểm. Nó có thể giúp ứng dụng khởi động nhanh thay vì phát lại toàn bộ nhật ký. Chỉ mục là cấu trúc hỗ trợ tìm kiếm nhanh, ví dụ ánh xạ mã khách hàng sang tên tệp.

Cần phân biệt dữ liệu gốc và dữ liệu có thể tái tạo. Nếu chỉ mục có thể dựng lại từ các bản ghi chính, hãy coi nó là dữ liệu dẫn xuất và có quy trình tái tạo khi chỉ mục hỏng. Tránh để một chỉ mục dẫn xuất trở thành nguồn chân lý thứ hai mà không có giao thức đồng bộ.

### Bảng so sánh các mô hình

| Mô hình | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| Một tệp cấu hình/tài liệu | Dữ liệu nhỏ, thường đọc và cập nhật cùng nhau | Nhiều phần độc lập có thể tranh chấp trên cùng tệp |
| Một tệp cho mỗi thực thể/aggregate | Cần truy cập và cập nhật từng đơn vị | Cần quy ước khóa, tên tệp và chỉ mục khi số lượng lớn |
| Một tệp chứa tập hợp | Dữ liệu nhỏ, thường đọc toàn bộ | Ghi lại toàn bộ tập hợp và dễ xung đột |
| Append-only log | Cần lịch sử hoặc phát lại sự kiện | Cần xử lý bản ghi dở, trùng lặp, thứ tự và compact |
| Snapshot + chỉ mục | Cần khởi động nhanh và tra cứu hiệu quả | Phải xác định nguồn dữ liệu chuẩn và cách dựng lại dữ liệu dẫn xuất |

## 4. Xác định ranh giới đơn vị bằng thao tác nghiệp vụ

Để tìm đúng ranh giới, hãy liệt kê các thao tác mà ứng dụng cần hỗ trợ. Với mỗi thao tác, ghi dữ liệu đầu vào, phần dữ liệu bị thay đổi và điều kiện phải đúng sau khi hoàn tất.

Ví dụ với quản lý đơn hàng:

| Thao tác | Dữ liệu thay đổi | Ranh giới nên xem xét |
| --- | --- | --- |
| Tạo đơn hàng | Đơn hàng, dòng hàng ban đầu, tổng tiền | Đơn hàng cùng các dòng hàng thuộc đơn |
| Đổi địa chỉ giao hàng | Địa chỉ của một đơn hàng | Tài liệu đơn hàng |
| Thêm một dòng hàng | Danh sách dòng hàng và tổng tiền | Aggregate đơn hàng |
| Ghi nhận thanh toán | Trạng thái thanh toán, mã giao dịch | Đơn hàng hoặc aggregate thanh toán theo quy tắc nghiệp vụ |
| Tạo báo cáo doanh thu | Dữ liệu tổng hợp từ nhiều đơn | Báo cáo dẫn xuất hoặc snapshot |

Nếu một thao tác phải cập nhật nhiều tệp độc lập, hãy đánh giá xem các dữ liệu đó có thực sự thuộc cùng một đơn vị nghiệp vụ hay cần một giao thức nhiều bước. Gom dữ liệu có quan hệ chặt chẽ vào cùng một tài liệu có thể đơn giản hóa lưu trữ. Nhưng gom tất cả vào một tệp lớn sẽ khiến các cập nhật không liên quan cùng tranh chấp.

Một nguyên tắc thực tế: **những trường phải được đọc và thay đổi cùng nhau để giữ một bất biến nghiệp vụ là ứng viên tốt cho cùng một đơn vị lưu trữ**. Những dữ liệu có vòng đời, tần suất cập nhật hoặc cách truy vấn khác nhau có thể được tách ra, miễn là quan hệ giữa chúng được biểu diễn và kiểm tra rõ ràng.

## 5. Chọn khóa nhận diện ổn định

Một khóa tốt cần có phạm vi duy nhất được xác định rõ, tồn tại ổn định trong suốt vòng đời dữ liệu và có biểu diễn phù hợp với cách tìm kiếm/lưu trữ.

### 5.1. Khóa thay thế (surrogate key)

Khóa thay thế là mã do hệ thống tạo ra, không mang ý nghĩa nghiệp vụ trực tiếp. Ví dụ:

- `UUID`: phù hợp khi cần tạo mã duy nhất mà không phải hỏi một bộ cấp mã trung tâm.
- Số tăng dần: ngắn, dễ đọc, nhưng thường cần một bộ cấp số thứ tự nhất quán.
- Mã ngẫu nhiên có độ dài đủ lớn: có thể dùng nếu quy tắc sinh mã và xác suất va chạm được đánh giá phù hợp.

Trong ứng dụng Java, UUID là lựa chọn thường gặp:

```java
import java.util.UUID;

UUID taskId = UUID.randomUUID();
String fileKey = taskId.toString();
```

Tạo khóa một lần khi tạo đơn vị dữ liệu và giữ nguyên khóa đó trong các lần cập nhật. Không tạo UUID mới mỗi lần lưu, vì như vậy ứng dụng sẽ tạo một danh tính mới thay vì cập nhật dữ liệu cũ.

### 5.2. Khóa tự nhiên (natural key)

Khóa tự nhiên lấy từ dữ liệu nghiệp vụ, ví dụ mã quốc gia, mã sản phẩm do tổ chức quy định hoặc số hợp đồng. Nó có ý nghĩa với người dùng và có thể thuận tiện khi tra cứu.

Tuy nhiên, khóa tự nhiên chỉ phù hợp nếu quy tắc nghiệp vụ bảo đảm nó duy nhất và không thay đổi trong suốt vòng đời dữ liệu. Email, tên hiển thị, số điện thoại hoặc tên tệp người dùng nhập thường có thể đổi, có thể được chuẩn hóa theo nhiều cách hoặc có thể được tái sử dụng. Vì vậy, chúng thường không phải định danh nội bộ tốt.

Nếu cần tra cứu bằng một thuộc tính có thể thay đổi, hãy lưu thuộc tính đó như dữ liệu và tạo chỉ mục có thể cập nhật, trong khi giữ khóa nội bộ ổn định.

### 5.3. Khóa ghép (composite key)

Một số định danh chỉ duy nhất trong một phạm vi. Ví dụ, `orderNumber` chỉ duy nhất trong từng tenant, hoặc `lineNumber` chỉ duy nhất trong từng đơn hàng. Khi đó khóa phải chứa đủ thành phần:

```java
import java.util.UUID;

record TenantOrderKey(UUID tenantId, String orderNumber) {}
```

Khóa đầy đủ là cặp `(tenantId, orderNumber)`, không phải riêng `orderNumber`. Khi tổ chức thư mục, có thể ánh xạ mỗi thành phần thành một cấp thư mục/tên tệp:

```text
data/
  tenants/
    <tenant-id>/
      orders/
        <order-number-key>.json
```

Không nên nối các thành phần bằng dấu phân cách tùy tiện nếu giá trị thành phần có thể chứa chính dấu phân cách đó. Ví dụ `tenant + ":" + orderNumber` có thể mơ hồ nếu hai phần đều cho phép dấu hai chấm. Hãy dùng các thành phần đường dẫn riêng, một quy tắc mã hóa có thể đảo ngược, hoặc biểu diễn có độ dài/định dạng rõ ràng.

### 5.4. Khóa có phạm vi và quy tắc chuẩn hóa

Khi thiết kế khóa, hãy ghi rõ:

- Duy nhất toàn hệ thống, trong một tenant, trong một thư mục hay chỉ trong một loại bản ghi?
- Có phân biệt chữ hoa/chữ thường không?
- Khoảng trắng đầu/cuối có ý nghĩa không?
- Chuỗi Unicode được chuẩn hóa theo quy tắc nào?
- Khóa có được phép đổi hoặc tái sử dụng sau khi xóa không?
- Hai phiên bản ứng dụng có tạo cùng một biểu diễn khóa không?

Ví dụ, nếu mã người dùng được quy định không phân biệt chữ hoa/chữ thường, hệ thống phải chuẩn hóa theo một quy tắc cố định trước khi tra cứu và tạo chỉ mục. Không nên tùy tiện chuyển mọi chuỗi sang chữ thường nếu quy tắc nghiệp vụ thực tế có phân biệt hoa/thường.

### 5.5. Không dùng thuộc tính thay đổi làm định danh

Các trường như tên, tiêu đề, trạng thái, thời gian cập nhật hoặc vị trí hiển thị có thể thay đổi. Dùng chúng làm tên tệp sẽ buộc ứng dụng đổi tên và cập nhật mọi tham chiếu khi nội dung thay đổi.

Thời điểm tạo cũng không tự động là khóa tốt: hai bản ghi có thể được tạo trong cùng một đơn vị thời gian, độ chính xác đồng hồ khác nhau giữa hệ thống và đồng hồ có thể bị điều chỉnh. Nếu cần sắp xếp theo thời gian, hãy lưu timestamp riêng; nếu cần định danh, hãy dùng khóa được thiết kế cho mục đích đó.

## 6. Ánh xạ khóa thành đường dẫn tệp an toàn

Khi một khóa được dùng để tạo tên tệp, dữ liệu khóa trở thành một phần của đường dẫn trên hệ thống tệp. Vì vậy, không thể đưa nguyên văn mọi chuỗi do người dùng cung cấp vào `Path.resolve(...)`.

Một khóa có thể chứa `..`, dấu phân cách thư mục, ký tự đặc biệt hoặc tên dành riêng của hệ điều hành. Nếu không kiểm soát, đường dẫn được tạo có thể trỏ ra ngoài thư mục dữ liệu dự kiến. Đây là lỗi path traversal.

### 6.1. Dùng biểu diễn khóa có miền ký tự được kiểm soát

Với UUID, biểu diễn chuẩn từ `UUID.toString()` chỉ gồm ký tự hex và dấu gạch nối, thuận tiện để làm một thành phần tên tệp:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.UUID;

static Path taskFile(Path dataRoot, UUID taskId) throws IOException {
    Path root = dataRoot.toAbsolutePath().normalize();
    Path file = root.resolve("tasks")
            .resolve(taskId.toString() + ".json")
            .normalize();

    if (!file.startsWith(root)) {
        throw new IOException("Đường dẫn dữ liệu nằm ngoài thư mục gốc");
    }
    return file;
}
```

Kiểm tra `startsWith(root)` trên các đối tượng `Path` đã chuẩn hóa giúp phát hiện đường dẫn thoát khỏi thư mục gốc do các thành phần như `..`. Kiểm tra này là một lớp bảo vệ cho đường dẫn được tạo; nó không thay thế quyền truy cập hệ điều hành và không tự giải quyết mọi rủi ro liên quan đến symbolic link. Thư mục dữ liệu nên do ứng dụng kiểm soát quyền ghi, và nếu môi trường cho phép người khác tạo symbolic link bên trong đó thì cần thêm biện pháp bảo vệ phù hợp nền tảng.

### 6.2. Không ghép đường dẫn từ chuỗi người dùng

Không làm theo cách:

```java
Path file = dataRoot.resolve(userSuppliedName + ".json");
```

Thay vào đó, xác thực giá trị theo quy tắc nghiệp vụ rồi chuyển nó thành một khóa nội bộ có biểu diễn an toàn. Có thể lưu khóa nghiệp vụ gốc trong nội dung tệp để đối chiếu.

Nếu khóa tự nhiên là chuỗi tùy ý và không thể dùng trực tiếp làm tên tệp, một lựa chọn là ánh xạ khóa chuẩn hóa sang digest SHA-256 ở dạng hex chữ thường. Khi đọc, ứng dụng vẫn phải kiểm tra khóa gốc trong nội dung tệp để phát hiện va chạm hoặc ánh xạ sai. Digest giúp tạo tên tệp có tập ký tự ổn định; nó không thay thế việc kiểm tra tính duy nhất của khóa nghiệp vụ.

### 6.3. Phân vùng thư mục khi số lượng tệp lớn

Nếu một thư mục chứa quá nhiều tệp, thao tác liệt kê và quản lý có thể trở nên chậm hoặc khó vận hành tùy hệ thống tệp. Có thể phân vùng theo một phần tiền tố của khóa đã chuẩn hóa:

```text
data/
  tasks/
    8f/
      8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1.json
    1b/
      1b8d4c61-9d8e-4e44-9c8a-0d47c7d4a0a2.json
```

Phân vùng chỉ là cách tổ chức vật lý. Nó không được làm thay đổi danh tính logic của bản ghi. Cùng một khóa phải luôn ánh xạ đến cùng một đường dẫn theo một phiên bản quy tắc đã xác định.

## 7. Giữ định danh nhất quán giữa đường dẫn và nội dung

Với mô hình một tệp cho mỗi bản ghi, nên lưu khóa trong cả tên tệp và nội dung tài liệu. Khi đọc `tasks/<id>.json`, ứng dụng giải mã tài liệu rồi kiểm tra `document.id` có bằng `<id>` hay không.

Ví dụ mô hình Java:

```java
import java.time.Instant;
import java.util.UUID;

enum TaskState {
    TODO,
    IN_PROGRESS,
    DONE
}

record TaskDocument(
        int schemaVersion,
        UUID id,
        UUID projectId,
        String title,
        TaskState state,
        Instant createdAt,
        Instant updatedAt
) {}
```

Khi lưu, repository nhận `TaskDocument` đã có `id`, tuần tự hóa nội dung và ghi vào đường dẫn được tính từ đúng `id`. Khi đọc, repository cần kiểm tra:

1. Tệp có tồn tại và đọc được không?
2. Nội dung có giải mã đúng phiên bản schema không?
3. Trường `id` có hợp lệ và trùng với khóa trong đường dẫn không?
4. Các trường bắt buộc và bất biến nghiệp vụ có được thỏa mãn không?

Nếu tên tệp mang khóa A nhưng nội dung mang khóa B, ứng dụng không nên âm thầm coi đó là bản ghi A hoặc ghi đè dữ liệu khác. Đây có thể là dấu hiệu dữ liệu bị đặt nhầm, lỗi khi di chuyển hoặc lỗi lập chỉ mục. Hãy báo lỗi toàn vẹn và xử lý theo quy trình phục hồi.

## 8. Quy tắc tạo mới, cập nhật, xóa và tái sử dụng khóa

Mô hình nhận diện cần mô tả vòng đời khóa, không chỉ cách tạo ra nó.

- **Tạo mới:** sinh hoặc nhận khóa, kiểm tra phạm vi duy nhất, sau đó tạo đơn vị lưu trữ.
- **Cập nhật:** dùng lại đúng khóa cũ; không tạo khóa mới cho cùng một thực thể.
- **Xóa:** xác định có xóa vật lý ngay hay ghi tombstone (dấu xóa) để đồng bộ hoặc phục hồi.
- **Khôi phục:** quyết định bản phục hồi giữ khóa cũ hay tạo danh tính mới; thông thường khôi phục cùng thực thể phải giữ nguyên khóa.
- **Tái sử dụng:** tránh tái sử dụng khóa đã xóa nếu còn backup, tham chiếu, log hoặc tiến trình đồng bộ có thể nhắc đến khóa cũ.

Nếu một thao tác tạo mới được gửi lại do mất phản hồi, ứng dụng có thể tạo hai bản ghi giống nhau nếu mỗi lần thử lại sinh một UUID mới. Với nghiệp vụ cần chống tạo trùng, có thể nhận một idempotency key từ yêu cầu hoặc tạo một khóa nghiệp vụ duy nhất theo quy tắc rõ ràng, rồi lưu kết quả xử lý gắn với khóa đó. Idempotency key của yêu cầu và ID của thực thể có thể là hai khái niệm khác nhau; không nên gộp chúng nếu vòng đời khác nhau.

Đối với số thứ tự tăng dần, bộ cấp số phải tránh cấp trùng khi nhiều tiến trình cùng tạo bản ghi. Nếu không có cơ chế đồng bộ đáng tin cậy cho bộ đếm, UUID hoặc một bộ cấp ID tập trung có thể phù hợp hơn.

## 9. Chỉ mục và quan hệ giữa các đơn vị lưu trữ

Khi có nhiều tệp, ứng dụng thường cần tìm bản ghi theo một trường khác khóa chính. Ví dụ tìm tất cả công việc theo `projectId`, hoặc tìm khách hàng theo email.

Có thể duy trì một chỉ mục như:

```json
{
  "schemaVersion": 1,
  "byProject": {
    "e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13": [
      "8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1"
    ]
  }
}
```

Chỉ mục giúp giảm số tệp phải quét, nhưng tạo ra một câu hỏi nhất quán: nếu bản ghi đã được cập nhật mà chỉ mục chưa được cập nhật thì lần đọc tiếp theo sẽ làm gì? Cần xác định chỉ mục là dữ liệu dẫn xuất có thể dựng lại, hay là dữ liệu bắt buộc phải cập nhật cùng giao dịch với bản ghi.

Với hệ thống nhỏ, quét thư mục có thể đơn giản và đủ nhanh. Khi số lượng bản ghi tăng, có thể bổ sung chỉ mục theo nhu cầu truy vấn. Không nên xây dựng nhiều chỉ mục trước khi biết các truy vấn thực tế, vì mỗi chỉ mục làm tăng chi phí cập nhật, backup và phục hồi.

Quan hệ giữa các đơn vị nên dùng khóa rõ ràng, chẳng hạn `projectId` trong tài liệu công việc. Khi đọc, ứng dụng có thể xác minh dự án được tham chiếu còn tồn tại theo quy tắc nghiệp vụ. Tránh lưu một bản sao của cùng một dữ liệu có thể thay đổi ở nhiều tệp nếu chưa có quy tắc xác định bản nào là nguồn chuẩn.

## 10. Phiên bản schema và thay đổi mô hình theo thời gian

Mô hình lưu trữ thường phát triển: một trường mới được thêm, một trường đổi kiểu, hoặc một quan hệ được tách thành tài liệu riêng. Vì vậy, mỗi định dạng dữ liệu bền vững nên có phiên bản rõ ràng.

Ví dụ `schemaVersion: 1` giúp ứng dụng nhận biết cấu trúc tài liệu. Khi đọc phiên bản cũ, ứng dụng có thể chuyển đổi sang mô hình trong bộ nhớ hiện tại. Việc ghi lại theo schema mới cần có kế hoạch: chuyển đổi ngay khi đọc, chạy migration riêng hoặc duy trì khả năng đọc nhiều phiên bản trong một thời gian.

Khi đổi quy tắc khóa hoặc đường dẫn, hãy lập kế hoạch di chuyển:

1. Xác định cách đọc cả đường dẫn cũ và mới trong giai đoạn chuyển tiếp.
2. Kiểm tra khóa và nội dung của từng tài liệu trước khi di chuyển.
3. Ghi bản mới và xác minh nội dung.
4. Cập nhật chỉ mục hoặc manifest theo quy trình có thể phục hồi.
5. Chỉ dọn dữ liệu cũ sau khi đã xác minh và backup theo chính sách.

Không đổi cách chuẩn hóa khóa tùy tiện giữa các phiên bản ứng dụng. Nếu hai phiên bản tạo ra đường dẫn khác nhau cho cùng một khóa, chúng có thể tạo hai bản ghi hoặc không tìm thấy dữ liệu cũ. Quy tắc ánh xạ khóa vì vậy là một phần của định dạng lưu trữ và cần được quản lý như schema.

## 11. Quy trình thực tế để chọn đơn vị dữ liệu và khóa

Có thể dùng trình tự sau khi thiết kế một loại dữ liệu mới:

1. **Mô tả nghiệp vụ:** dữ liệu đại diện cho điều gì, ai sở hữu nó và vòng đời bắt đầu/kết thúc khi nào?
2. **Liệt kê thao tác:** ứng dụng cần tạo, đọc, cập nhật, xóa, tìm kiếm và phục hồi dữ liệu theo cách nào?
3. **Xác định bất biến:** những trường hoặc bản ghi nào phải thay đổi cùng nhau?
4. **Chọn đơn vị lưu trữ:** một tài liệu, một aggregate, một tập hợp hay một nhật ký?
5. **Chọn khóa:** duy nhất trong phạm vi nào, có ổn định không, ai tạo và có được tái sử dụng không?
6. **Định nghĩa biểu diễn:** cách tuần tự hóa khóa, tên tệp, thư mục, phiên bản schema và tham chiếu.
7. **Xác định dữ liệu dẫn xuất:** chỉ mục nào có thể dựng lại, nguồn dữ liệu chuẩn nằm ở đâu?
8. **Xem xét vận hành:** số lượng tệp dự kiến, kích thước, tần suất ghi, số tiến trình và cách backup/restore.
9. **Kiểm tra trường hợp lỗi:** khóa trùng, tệp sai tên, nội dung mang ID khác, bản ghi thiếu tham chiếu hoặc schema không hỗ trợ.

### Ví dụ quyết định: lưu công việc theo dự án

Một ứng dụng quản lý công việc có các yêu cầu: xem một công việc theo mã, liệt kê công việc theo dự án, cập nhật trạng thái từng công việc và backup theo dự án.

Một mô hình khởi đầu hợp lý có thể là:

- Mỗi công việc là một đơn vị lưu trữ vì trạng thái của nó thường được cập nhật độc lập.
- Mỗi công việc có UUID ổn định; `projectId` là khóa tham chiếu, không phải khóa chính của công việc.
- Tệp công việc được lưu theo UUID; tài liệu chứa cả `id` và `projectId`.
- Truy vấn theo dự án ban đầu có thể quét các bản ghi hoặc dùng chỉ mục có thể dựng lại.
- Nếu sau này cần thao tác cập nhật nhiều công việc cùng lúc như một nghiệp vụ, cần xem xét lại ranh giới aggregate hoặc thiết kế một giao thức cập nhật nhiều đơn vị.

Quyết định này là điểm khởi đầu dựa trên cách ứng dụng sử dụng dữ liệu. Khi tải thực tế, kích thước dữ liệu hoặc yêu cầu giao dịch thay đổi, mô hình có thể cần điều chỉnh.

## 12. Checklist rà soát mô hình trước khi triển khai

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Một đơn vị lưu trữ đại diện cho điều gì? | Mô tả nghiệp vụ ngắn, không phụ thuộc tên class |
| Những trường nào phải thay đổi cùng nhau? | Ranh giới đơn vị/aggregate rõ ràng |
| Khóa duy nhất trong phạm vi nào? | Quy tắc uniqueness được ghi rõ |
| Khóa có thay đổi theo nghiệp vụ không? | Khóa ổn định hoặc có kế hoạch migration |
| Khóa được ánh xạ thành tên tệp thế nào? | Quy tắc ký tự, chuẩn hóa và phân vùng |
| Nội dung tệp có chứa khóa không? | Có thể đối chiếu khóa đường dẫn với khóa tài liệu |
| Có chỉ mục không? | Nêu nguồn chuẩn và cách dựng lại |
| Schema có phiên bản không? | Có chiến lược đọc và chuyển đổi dữ liệu cũ |
| Xóa và khôi phục xử lý khóa ra sao? | Có quy tắc tombstone, backup và tái sử dụng |
| Mô hình có phù hợp tải dự kiến không? | Ước lượng số tệp, kích thước, truy vấn và mức đồng thời |

Một mô hình lưu trữ tốt giúp ứng dụng biết chính xác dữ liệu nào được quản lý như một đơn vị, dùng khóa nào để tìm lại nó và cách biểu diễn đơn vị đó trên hệ thống tệp. Khi ranh giới dữ liệu và định danh đã rõ, các bước tiếp theo như tuần tự hóa, ghi nguyên tử, khóa, kiểm soát toàn vẹn và phục hồi sẽ có cơ sở nhất quán để triển khai.
