# Thiết kế khóa, nhóm tiêu thụ và phân vùng thông điệp

Redis Streams lưu thông điệp trong một cấu trúc dữ liệu gắn với khóa Redis. Consumer group bổ sung cơ chế phân phối thông điệp và theo dõi những bản ghi đã giao nhưng chưa được xác nhận. Khi tải tăng, ứng dụng thường chia một luồng nghiệp vụ thành nhiều Stream, gọi là các phân vùng logic.

Ba quyết định phải đi cùng nhau là: thông điệp thuộc khóa Stream nào, các bên tiêu thụ dùng nhóm nào, và quy tắc nào đưa một thông điệp vào một phân vùng. Chúng quyết định khả năng mở rộng, phạm vi thứ tự, cách phục hồi sau lỗi và chi phí vận hành. Bài học dùng hệ thống xử lý sự kiện đơn hàng để nối các quyết định này thành một thiết kế cụ thể.

## 1. Mô hình xử lý và các đơn vị cần phân biệt

Giả sử dịch vụ đơn hàng phát ra `OrderCreated`, `OrderPaid` và `OrderCancelled`. Dịch vụ thanh toán và dịch vụ phân tích đều cần đọc các sự kiện đó.

| Khái niệm | Ý nghĩa trong thiết kế | Ví dụ |
|---|---|---|
| Luồng nghiệp vụ | Tập sự kiện có cùng mục đích và hợp đồng dữ liệu | Các sự kiện vòng đời đơn hàng |
| Phân vùng logic | Một phần của luồng, được ứng dụng ánh xạ vào một Stream | Phân vùng `p07` |
| Khóa Stream | Địa chỉ vật lý của một Redis Stream | `msg:{prod|commerce|orders|v1|p07}:stream` |
| Consumer group | Tiến độ đọc và sổ theo dõi giao việc của một bên tiêu thụ trên một Stream | `billing-v1` |
| Consumer | Danh tính worker bên trong một group | `billing-pod-a-worker-1` |
| Message ID của Stream | Vị trí bản ghi trong một Stream | `1795900000000-0` |
| Event ID nghiệp vụ | Danh tính ổn định của sự kiện qua các lần gửi lại | `evt-order-815-paid-1` |

Trong một group, các consumer cạnh tranh nhận thông điệp mới. Nếu có hai group `billing-v1` và `analytics-v1`, mỗi group có thể đọc toàn bộ các bản ghi còn được giữ lại, theo tiến độ riêng của mình. Một thông điệp được xác nhận trong `billing-v1` không làm nó được xác nhận trong `analytics-v1`.

Nhóm có cùng tên trên hai Stream vẫn là hai đối tượng độc lập. Redis không tự hợp nhất chúng thành một group toàn cục, không tự cân bằng phân vùng và không có cơ chế phân công phân vùng giống một số hệ thống broker chuyên dụng.

```mermaid
flowchart LR
    P[Producer đơn hàng] --> R[Chọn phân vùng theo orderId]
    R --> S0[Stream p00]
    R --> S1[Stream p01]
    S0 --> B0[Group billing-v1 trên p00]
    S1 --> B1[Group billing-v1 trên p01]
    S0 --> A0[Group analytics-v1 trên p00]
    S1 --> A1[Group analytics-v1 trên p01]
    B0 --> W0[Billing workers]
    B1 --> W0
    A0 --> W1[Analytics workers]
    A1 --> W1
```

Redis Pub/Sub phù hợp với thông báo tức thời khi không cần giữ lịch sử hoặc sổ giao nhận. Streams phù hợp hơn khi cần đọc lại, theo dõi việc chưa hoàn tất và phục hồi consumer. Tuy nhiên, dùng Streams không tự tạo ra cam kết không mất dữ liệu: mức bảo vệ còn phụ thuộc vào lưu bền, replication, thời điểm xác nhận của producer và cách xử lý của ứng dụng.

## 2. Thiết kế tên khóa từ nhu cầu vận hành

Một quy ước có thể dùng cho hệ thống ví dụ là:

```text
msg:{<environment>|<domain>|<topic>|<routing-version>|<partition>}:stream
```

Ví dụ:

```text
msg:{prod|commerce|orders|v1|p07}:stream
msg:{prod|commerce|orders|v1|p07}:dlq:billing-v1
msg:{prod|commerce|orders|v1|p07}:dedup:billing-v1:evt-order-815-paid-1
```

Các thành phần có vai trò khác nhau:

- `environment` ngăn lẫn dữ liệu giữa môi trường khi chúng có thể gặp nhau trong cùng hệ Redis.
- `domain` và `topic` thể hiện chủ sở hữu và nghiệp vụ, giúp tìm đúng khóa khi điều tra.
- `routing-version` xác định thế hệ quy tắc phân vùng; không nhất thiết trùng phiên bản schema của payload.
- `partition` xác định Stream cần đọc, số liệu cần theo dõi và phạm vi cần phục hồi.
- Hậu tố phân biệt Stream chính, Stream lỗi và dữ liệu phụ trợ.

Không đưa token, email, số điện thoại hoặc dữ liệu bí mật vào tên khóa. Tên khóa thường xuất hiện trong log, công cụ giám sát và phiên chẩn đoán. Nếu dùng ID do người dùng cung cấp, cần chuẩn hóa hoặc mã hóa để tránh dấu phân cách và dấu ngoặc nhọn làm thay đổi quy ước đặt khóa.

### 2.1. Hash tag và phạm vi thao tác nhiều khóa

Trong Redis Cluster, tên khóa được ánh xạ vào một hash slot. Với hash tag hợp lệ, Redis chỉ dùng phần nằm trong cặp `{...}` được nhận diện để tính slot. Vì thế ba khóa ví dụ ở trên cùng slot do có cùng tag `prod|commerce|orders|v1|p07`.

Việc đặt Stream chính và dữ liệu phụ trợ cùng slot có ích khi một thao tác cần tác động đến nhiều khóa, chẳng hạn ghi vào DLQ rồi xác nhận thông điệp gốc bằng transaction hoặc Lua. Các khóa cùng slot là điều kiện cần cho các thao tác nhiều khóa đó trong Cluster.

Ngược lại, nếu mọi phân vùng đều dùng tag `{orders}`, tất cả khóa sẽ cùng slot. Có nhiều tên Stream nhưng tải vẫn tập trung vào cùng một slot và node chủ tại thời điểm đó. Đây không phải cách phân tán tải ghi lên nhiều node.

Hai tag khác nhau cũng có thể cùng hash slot. Tag là đầu vào của hàm băm, không phải ID slot và không bảo đảm mỗi phân vùng nằm trên một node riêng. Phân bố tải thực tế phải được kiểm tra trong Cluster đang chạy.

### 2.2. TTL có thể xóa cả hệ thống theo dõi của một Stream

TTL áp dụng lên toàn bộ khóa Stream. Khi khóa hết hạn, các bản ghi, consumer group và pending entries gắn với Stream đó cũng mất. Vì vậy, không đặt TTL ngắn cho Stream đang hoạt động chỉ để giới hạn dung lượng.

Để giới hạn lịch sử, sử dụng chính sách trim phù hợp với nhu cầu đọc lại và thời gian phục hồi. TTL thường phù hợp hơn với dữ liệu phụ trợ có vòng đời rõ ràng, như một dấu chống lặp có thời hạn. Ngay cả khi đó, thời hạn phải bao phủ khoảng thời gian mà cùng sự kiện còn có thể được phát lại.

## 3. Thiết kế consumer group theo quyền sở hữu nghiệp vụ

Nguyên tắc thực dụng là một group cho một tiến trình nghiệp vụ độc lập cần nhận mọi sự kiện thuộc phạm vi của nó. Các instance triển khai của cùng tiến trình chia sẻ group để chia tải.

| Nhu cầu | Thiết kế phù hợp | Hệ quả |
|---|---|---|
| Nhiều worker thanh toán chia việc | Cùng `billing-v1`, consumer khác nhau | Một thông điệp mới được giao cho một consumer trong group |
| Thanh toán và phân tích cùng nhận sự kiện | Hai group độc lập | Tiến độ và xác nhận độc lập |
| Thay một pod thanh toán | Giữ nguyên group, đổi consumer identity | Lịch sử group tiếp tục tồn tại |
| Chạy một đợt replay độc lập | Group riêng, điểm bắt đầu được chọn rõ ràng | Không sửa tiến độ group đang phục vụ |
| Chuyển sang một pipeline có tác dụng phụ mới | Thiết kế group và cutover rõ ràng | Có thể phát sinh xử lý lại nếu cả hai pipeline cùng hoạt động |

Không tạo group mới cho mỗi lần khởi động ứng dụng nếu các instance cần chia việc. Mỗi group mới có thể đọc lại lịch sử và tạo thêm tác dụng phụ. Cũng không đặt hai dịch vụ có trách nhiệm khác nhau vào cùng group nếu cả hai đều cần thấy từng sự kiện: khi đó chúng sẽ chia thông điệp cho nhau.

Consumer name nên phân biệt được instance và worker thực sự đang chạy. Hai tiến trình dùng chung tên làm thông tin pending và quan sát vận hành bị gộp, gây khó xác định ai đang xử lý. Tên gắn với lần chạy giúp chẩn đoán sự cố, nhưng cần dọn consumer cũ một cách có kiểm soát để tránh danh sách phình to.

Không dùng `XGROUP DELCONSUMER` như lệnh dọn rác vô điều kiện. Nếu consumer còn pending, việc xóa consumer có thể làm các pending entry đó không còn đường claim theo cách thông thường. Hãy xử lý hoặc chuyển quyền sở hữu pending trước, xác minh lại rồi mới xóa consumer không còn cần thiết.

## 4. Chọn điểm bắt đầu của group có chủ đích

Tạo group trước khi triển khai consumer. Ví dụ với một phân vùng:

```redis
XGROUP CREATE msg:{prod|commerce|orders|v1|p07}:stream billing-v1 0 MKSTREAM
XGROUP CREATE msg:{prod|commerce|orders|v1|p07}:stream analytics-v1 $ MKSTREAM
```

- `0` cho phép group đọc từ đầu phần lịch sử hiện còn trong Stream.
- `$` đặt điểm bắt đầu ở cuối Stream tại lúc tạo group; group sẽ nhận các bản ghi được thêm sau đó.
- `MKSTREAM` tạo Stream rỗng nếu khóa chưa tồn tại.

Đọc từ đầu không khôi phục được những bản ghi đã bị trim hoặc mất trước đó. Đọc từ cuối cũng không phải lựa chọn an toàn mặc định: nếu producer đã phát sự kiện trước khi group được tạo, group bắt đầu ở `$` sẽ bỏ qua phần lịch sử đó.

Tên group phải được tạo trên từng Stream phân vùng. Với 16 phân vùng và hai pipeline, cần quản lý 32 đối tượng group. Quá trình khởi tạo nên có tính lặp lại an toàn: phân biệt lỗi group đã tồn tại với lỗi kết nối, sai kiểu dữ liệu hoặc lỗi quyền. Không bắt mọi lỗi rồi coi như khởi tạo thành công.

Không dùng việc xóa và tạo lại group như cơ chế khôi phục thường xuyên. Hành động đó loại bỏ trạng thái đọc và pending hiện tại, có thể tạo xử lý lại hoặc bỏ qua thông điệp tùy điểm bắt đầu mới.

## 5. Luồng giao nhận bình thường và Pending Entries List

Producer thêm một sự kiện:

```redis
XADD msg:{prod|commerce|orders|v1|p07}:stream * eventId evt-order-815-paid-1 eventType OrderPaid schemaVersion 1 orderId order-815 occurredAt 2026-11-29T10:15:00Z payload "{\"amount\":420000,\"currency\":\"VND\"}"
```

`*` yêu cầu Redis sinh message ID. Các field như `eventId`, `eventType`, `schemaVersion`, `orderId` là hợp đồng dữ liệu do ứng dụng định nghĩa; Redis không tự kiểm tra chúng. Ví dụ trên dùng cú pháp chuỗi của `redis-cli`. Java client nên truyền field và value qua API của client, không tự ghép chuỗi lệnh.

Một worker nhận các thông điệp mới chưa giao trong group:

```redis
XREADGROUP GROUP billing-v1 billing-pod-a-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|v1|p07}:stream >
```

Ký hiệu `>` ở đây yêu cầu thông điệp mới của group. Khi được giao theo chế độ thông thường, bản ghi được thêm vào Pending Entries List, viết tắt là PEL, của group và được gắn với consumer nhận nó.

Sau khi hoàn thành xử lý nghiệp vụ:

```redis
XACK msg:{prod|commerce|orders|v1|p07}:stream billing-v1 1795900000000-0
```

ID trong lệnh xác nhận phải lấy từ kết quả đọc thực tế; ID trên chỉ minh họa hình dạng. `XACK` loại mục pending của group, không xóa bản ghi khỏi Stream và không tác động tới pending của group khác.

Quy trình cần có ba bước rõ ràng:

1. Nhận message ID cùng envelope và payload.
2. Thực hiện hoặc xác định đã hoàn tất tác dụng phụ nghiệp vụ.
3. Xác nhận đúng message ID trong đúng Stream và đúng group.

Nếu xác nhận trước bước 2 rồi tiến trình chết, group có thể mất cơ hội xử lý lại tác dụng phụ chưa hoàn tất. Nếu bước 2 thành công nhưng tiến trình chết trước bước 3, thông điệp có thể được giao lại. Thiết kế thông thường cần chấp nhận việc giao ít nhất một lần và làm tác dụng phụ có tính idempotent.

Tránh `NOACK` với các công việc cần phục hồi: khi bỏ theo dõi pending, ứng dụng từ bỏ phần quan trọng của cơ chế giao lại sau lỗi.

## 6. Event ID, idempotency và ranh giới transaction

Message ID của Stream phù hợp để xác định một bản ghi trong một Stream. Nó không thay thế event ID nghiệp vụ trong mọi tình huống. Một producer bị timeout có thể gửi lại cùng sự kiện bằng một `XADD *` khác, tạo hai message ID cho cùng một hành động nghiệp vụ.

Vì vậy, producer nên giữ nguyên `eventId` qua các lần thử gửi cùng sự kiện. Consumer dùng khóa idempotency gắn với bên xử lý, chẳng hạn cặp `(billing-v1, eventId)`.

Nếu tác dụng phụ nằm trong cơ sở dữ liệu quan hệ, một mẫu xử lý là:

```text
BEGIN DATABASE TRANSACTION
    thử ghi (handler, eventId) vào bảng processed_event có unique constraint
    nếu đã tồn tại: không thực hiện lại thay đổi nghiệp vụ
    nếu chưa tồn tại: cập nhật nghiệp vụ trong cùng transaction
COMMIT
XACK đúng Stream, group và message ID
```

Unique constraint và transaction của cơ sở dữ liệu giúp tránh hai consumer cùng áp dụng một sự kiện. Nếu xác nhận Redis thất bại sau commit, lần xử lý lại nhận ra event ID đã hoàn tất rồi xác nhận lại.

Một khóa Redis được tạo bằng `SET ... NX EX ...` không tự giải quyết tính nguyên tử giữa Redis và một cơ sở dữ liệu bên ngoài. Nếu đánh dấu đã xử lý rồi chết trước khi cập nhật cơ sở dữ liệu, công việc có thể bị bỏ sót. Nếu cập nhật trước rồi mới tạo dấu mà chết ở giữa, tác dụng phụ có thể lặp lại.

Tương tự, Lua hoặc transaction Redis chỉ bao trùm trạng thái trong Redis và phải tuân theo giới hạn slot của Cluster. Chúng không biến một lệnh gọi API thanh toán bên ngoài thành một phần của transaction Redis. Với API hỗ trợ idempotency key, nên truyền event ID hoặc ID thao tác ổn định cho API đó.

Cửa sổ giữ dấu idempotency phải bao phủ retry, thời gian ngừng dịch vụ và replay được cho phép. Nếu có thể replay lịch sử sáu tháng nhưng dấu chống lặp chỉ tồn tại một ngày, cần một cơ chế nghiệp vụ khác để ngăn áp dụng lại thay đổi đã hoàn tất.

## 7. Phân vùng bằng một khóa nghiệp vụ ổn định

Giả sử yêu cầu là các sự kiện của cùng một đơn hàng phải vào cùng một Stream. Chọn `orderId` làm routing key, rồi tính:

```text
partition = stableHash(orderId) mod partitionCount
```

Hàm băm, encoding, số phân vùng và cách định dạng partition phải được quy định chung cho mọi producer. Nếu mỗi dịch vụ tự chọn một cách, cùng `orderId` có thể đi vào nhiều Stream.

Ví dụ Java dưới đây dùng SHA-256 để thể hiện một hợp đồng xác định, không phụ thuộc seed ngẫu nhiên của tiến trình:

```java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

public final class OrderPartitioner {
    private OrderPartitioner() {}

    public static int partitionOf(String orderId, int partitionCount) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be positive");
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            return new BigInteger(1, digest)
                    .mod(BigInteger.valueOf(partitionCount))
                    .intValueExact();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }

    public static String streamKey(String orderId, int partitionCount) {
        int partition = partitionOf(orderId, partitionCount);
        String partitionName = String.format(Locale.ROOT, "p%02d", partition);
        return "msg:{prod|commerce|orders|v1|" + partitionName + "}:stream";
    }
}
```

Ví dụ dùng SHA-256 cho tính rõ ràng của hợp đồng. Có thể chọn hàm băm khác nếu các producer thống nhất thuật toán và có bộ dữ liệu kiểm chứng chung. Không dùng `Math.abs(hash) % n` một cách tùy tiện: giá trị nhỏ nhất của kiểu số nguyên có thể vẫn âm sau `abs`.

Cũng phải quy định `orderId` có phân biệt hoa thường hay không, có chuẩn hóa Unicode hay không và có chứa khoảng trắng hợp lệ hay không. Chỉ trim hoặc chuyển chữ thường nếu hợp đồng nghiệp vụ cho phép; thay đổi chuẩn hóa cũng có thể thay đổi phân vùng.

### 7.1. Lựa chọn routing key quyết định điểm nóng

| Routing key | Điều giữ được cùng nhau | Rủi ro chính |
|---|---|---|
| `orderId` | Mọi sự kiện một đơn hàng | Một đơn hàng cực nóng vẫn nằm ở một phân vùng |
| `customerId` | Sự kiện của một khách hàng | Khách hàng lớn có thể gây lệch tải |
| `tenantId` | Toàn bộ sự kiện của một tenant | Một tenant lớn có thể chiếm phần lớn lưu lượng |
| ID ngẫu nhiên mỗi sự kiện | Phân tán tương đối đều | Sự kiện của cùng thực thể bị tách, khó giữ thứ tự |

Nếu chỉ cần thứ tự theo đơn hàng, dùng `tenantId` có thể gom quá nhiều công việc không liên quan vào cùng một nơi. Với tenant lớn, có thể băm cặp `(tenantId, orderId)` để phân tán theo đơn hàng, rồi quản lý hạn mức tenant ở một tầng riêng.

Tạo một Stream cho từng tenant đem lại khả năng tách chính sách giữ dữ liệu và quyền sở hữu, nhưng số lượng khóa, group, vòng đọc và số liệu theo dõi có thể tăng rất nhanh. Đây là đánh đổi vận hành cần tính bằng số tenant thực tế và số pipeline, không phải quy ước nên áp dụng cho mọi hệ thống.

## 8. Cùng phân vùng chưa bảo đảm thứ tự hoàn tất

Stream có thứ tự bản ghi theo message ID. ID được sinh tại một Stream không tạo ra thứ tự toàn cục giữa các Stream. `occurredAt` trong payload cũng không buộc Redis sắp xếp lại bản ghi theo thời gian nghiệp vụ.

Ngay trong một Stream, consumer group có thể giao hai thông điệp liên tiếp cho hai consumer khác nhau. Consumer nhận bản ghi sau có thể hoàn thành trước. Retry và claim pending cũng có thể đưa sự kiện cũ quay lại sau khi một sự kiện mới đã được xử lý.

Ví dụ:

```text
Stream:      OrderCreated(1) -> OrderPaid(2)
Consumer A:  nhận (1), xử lý chậm
Consumer B:  nhận (2), hoàn tất trước A
```

Nếu ứng dụng cần thứ tự xử lý nghiêm ngặt theo phân vùng, phải có một cơ chế bảo đảm chỉ một worker có quyền xử lý tuần tự phân vùng đó tại một thời điểm. Khi chuyển quyền, cần giải quyết pending và công việc đang chạy trước khi tiếp tục phần mới. Redis consumer group tự nó không cung cấp độc quyền phân vùng này.

Nếu dùng lease để điều phối worker, thời hạn lease không tự dừng worker cũ đang treo rồi tỉnh lại. Với tác dụng phụ nhạy cảm, có thể cần fencing token được hệ thống đích kiểm tra, hoặc kiểm tra phiên bản nghiệp vụ để loại bỏ cập nhật cũ.

Một lựa chọn khác là cho phép đọc song song nhưng kiểm soát theo thực thể: event chứa `aggregateVersion`, consumer chỉ áp dụng phiên bản kế tiếp, giữ hoặc thử lại sự kiện đến sớm, và bỏ qua phiên bản đã áp dụng. Khi đó phải có chính sách cho khoảng trống phiên bản, thời gian chờ và sự kiện bị mất.

Ngay cả một consumer duy nhất cũng có thể phá thứ tự nếu nó đưa cả batch vào một thread pool rồi xác nhận theo thứ tự hoàn tất. Mô hình chạy trong Java phải phù hợp với yêu cầu thứ tự đã chọn.

## 9. Đọc nhiều phân vùng trên Redis Cluster

Một lệnh `XREADGROUP` có thể mô tả nhiều Stream, nhưng trên Redis Cluster các khóa trong cùng lệnh phải cùng slot. Những Stream dùng hash tag phân vùng khác nhau thường không đáp ứng điều kiện này. Đặt tất cả về một tag để đọc chung lại làm mất mục tiêu phân tán tải.

Thiết kế phổ biến là:

- Duy trì danh sách phân vùng và Stream tương ứng trong cấu hình hoặc tầng điều phối.
- Đọc từng Stream bằng vòng đọc riêng hoặc phân công một worker quản lý một tập phân vùng.
- Dùng Redis client hỗ trợ Cluster và xử lý đúng thay đổi topology.
- Dành kết nối phù hợp cho lệnh blocking; không dùng một kết nối đang bị chặn để mong xử lý đồng thời mọi tác vụ khác.
- Giới hạn số message đang xử lý và số batch được nhận thêm theo năng lực downstream.

Số vòng đọc không nhất thiết bằng số thread hệ điều hành nếu client dùng I/O bất đồng bộ, nhưng vẫn phải tính số kết nối bị chiếm bởi lệnh blocking. Trong ứng dụng Java, cần kiểm tra cách client đang dùng quản lý connection, reconnect, timeout và command retry.

`COUNT` là giới hạn số bản ghi lấy về trong một lần đọc, không phải số tác vụ được phép chạy đồng thời. Batch lớn giúp giảm chi phí gọi Redis nhưng làm tăng số pending và thời gian chờ trong bộ nhớ của worker. Khi downstream chậm, ứng dụng nên ngừng nhận thêm hoặc giảm tốc độ nhận, thay vì tiếp tục tích lũy công việc đang bay.

## 10. Phục hồi pending và xử lý thông điệp lỗi

Worker chết sau khi nhận thông điệp sẽ để lại pending. Các lần `XREADGROUP ... >` tiếp theo không tự lấy lại toàn bộ pending cũ. Cần có đường phục hồi riêng.

Quan sát tổng quan pending:

```redis
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1
```

Xem một số mục cụ thể:

```redis
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1 - + 20
```

Với Redis hỗ trợ `XAUTOCLAIM` từ phiên bản 6.2, có thể chuyển những mục đã idle đủ lâu cho consumer đang phục hồi:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|v1|p07}:stream billing-v1 billing-pod-b-worker-1 60000 0-0 COUNT 20
```

`60000` là ngưỡng idle 60 giây trong ví dụ, không phải timeout đúng cho mọi hệ thống. Chọn ngưỡng theo thời gian xử lý hợp lệ, khoảng dừng của JVM, sự cố mạng và thời gian chờ downstream. Ngưỡng quá thấp có thể khiến một thông điệp bị claim trong khi worker cũ vẫn đang xử lý.

Kết quả có cursor để tiếp tục quét. Vòng phục hồi cần dùng cursor trả về và xử lý hết lượt quét theo giao thức của lệnh; không giả định một lần gọi sẽ tìm thấy mọi pending cần phục hồi. Cấu trúc kết quả có khác biệt giữa các phiên bản Redis, vì vậy cần dùng API client tương thích với máy chủ.

Claim chỉ đổi quyền sở hữu pending trong Redis. Nó không hủy tác vụ đang chạy ở consumer trước đó. Vì thế idempotency vẫn cần thiết dù đã có một chiến lược claim.

Với sự kiện lỗi lặp lại, cần quy định:

1. Lỗi tạm thời nào được retry và khoảng cách retry.
2. Khi nào coi là lỗi cần điều tra, dựa trên số lần giao, tuổi sự kiện và loại lỗi.
3. Dữ liệu nào được ghi vào dead-letter stream: event ID, Stream và ID nguồn, group, lỗi, số lần thử, thời điểm và payload đã kiểm soát dữ liệu nhạy cảm.
4. Ai có quyền sửa nguyên nhân, phát lại và theo dõi kết quả.

Khi chuyển sang DLQ rồi xác nhận bản gốc, hai thao tác cần tránh tình huống xác nhận xong nhưng chưa lưu được bản lỗi. Có thể dùng transaction hoặc script trên các khóa cùng slot để nhóm thao tác Redis. Tuy nhiên, transaction Redis không rollback các lệnh khác khi một lệnh gặp lỗi lúc thực thi; cần bảo đảm kiểu khóa, quyền và xử lý kết quả phù hợp trước khi coi việc chuyển đã thành công.

DLQ cũng cần chống ghi trùng theo event ID hoặc ID nguồn, chính sách giữ dữ liệu và đường replay. Đặt DLQ dưới cùng hash tag của phân vùng giúp phối hợp thao tác, nhưng đồng thời đặt tải ghi DLQ lên cùng slot; cần tính cả tải lỗi trong năng lực của phân vùng.

## 11. Số phân vùng và chiến lược thay đổi

Không có số phân vùng đúng cho mọi hệ thống. Cần xem tốc độ phát sự kiện, thời gian xử lý, yêu cầu thứ tự, độ lệch theo routing key, số nhóm độc lập và giới hạn kết nối.

Ví dụ một pipeline nhận 8.000 sự kiện mỗi giây, mỗi tác vụ chiếm trung bình 2 ms trong một worker xử lý tuần tự. Năng lực lý thuyết của một worker là 500 sự kiện mỗi giây; 16 worker chỉ vừa chạm mức trung bình, chưa có dư địa cho biến động, retry hoặc downstream chậm. Nếu mỗi phân vùng chỉ được xử lý tuần tự bởi một worker, số phân vùng còn giới hạn mức song song đạt được.

Các phép tính trên chỉ là ước lượng sơ bộ. Phải đo với phân bố kích thước payload, độ trễ đuôi, tác dụng phụ thực và cấu hình persistence/replication dự kiến. Một phân vùng lớn hơn số còn lại có thể trở thành nút thắt dù tổng năng lực trông vẫn đủ.

Thay `partitionCount` trong công thức modulo làm nhiều routing key đổi phân vùng. Ví dụ sự kiện cũ của một đơn hàng còn ở `v1/p03`, trong khi sự kiện mới đã vào `v2/p11`; hai worker có thể xử lý đồng thời và phá thứ tự.

Một phương án chuyển đổi có kiểm soát là:

1. Tạo thế hệ khóa `v2`, các group và consumer cần thiết.
2. Xác định ranh giới chuyển producer; nếu cần thứ tự nghiêm ngặt, tạm dừng hoặc điều phối việc chuyển theo thực thể.
3. Hoàn tất dữ liệu `v1` trước ranh giới, bao gồm pending và retry theo chính sách đã định.
4. Cho phép xử lý phần mới khi điều kiện chuyển đã được đáp ứng.
5. Theo dõi hai thế hệ và chỉ thu hồi `v1` sau cửa sổ phục hồi đã cam kết.

Consistent hashing hoặc bảng ánh xạ virtual bucket có thể giảm số routing key phải chuyển, nhưng vẫn cần quy trình chuyển dữ liệu và quyền xử lý. Chúng không tự giải quyết các thông điệp còn đang xử lý ở phân vùng cũ.

## 12. Giữ dữ liệu theo tốc độ của các group

Giới hạn Stream phải dựa vào nhu cầu của group chậm nhất cần được bảo vệ, thời gian ngừng tối đa và khoảng replay. Một ví dụ giới hạn độ dài gần đúng:

```redis
XADD msg:{prod|commerce|orders|v1|p07}:stream MAXLEN ~ 1000000 * eventId evt-order-816-created-1 eventType OrderCreated orderId order-816
```

`MAXLEN ~` cho phép trim gần đúng để thuận lợi hơn về chi phí, không phải giới hạn byte chính xác. Một triệu bản ghi nhỏ và một triệu bản ghi chứa payload lớn có mức dùng bộ nhớ rất khác nhau.

Trim có thể xóa payload của các bản ghi vẫn còn pending hoặc chưa được một group đọc tới. PEL và lịch sử Stream là hai phần trạng thái khác nhau; còn mục pending không bảo đảm payload gốc vẫn còn. Consumer và vòng phục hồi phải xử lý được trường hợp payload đã biến mất, đồng thời phát tín hiệu vận hành vì khả năng phục hồi đã bị ảnh hưởng.

Chính sách nên trả lời được: nếu một pipeline dừng 12 giờ, dữ liệu có còn đủ để bắt kịp không; nếu backlog kéo dài hơn cửa sổ giữ dữ liệu, hệ thống sẽ lấy lại sự kiện từ đâu. Trong những hệ thống cần lưu lịch sử lâu dài, có thể cần kho sự kiện hoặc nguồn sự thật bên ngoài Redis.

Không dùng `XDEL` sau mỗi `XACK` nếu group khác vẫn cần bản ghi. Một group xử lý xong không có quyền suy ra mọi group đều đã hoàn tất. Dọn dữ liệu là trách nhiệm của chính sách giữ dữ liệu đã thống nhất.

## 13. Quan sát theo phân vùng và theo group

Các lệnh sau cung cấp những góc nhìn khác nhau:

```redis
XINFO STREAM msg:{prod|commerce|orders|v1|p07}:stream
XINFO GROUPS msg:{prod|commerce|orders|v1|p07}:stream
XINFO CONSUMERS msg:{prod|commerce|orders|v1|p07}:stream billing-v1
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1
```

Các chỉ số cần nối với nhau:

| Chỉ số | Điều cần hiểu | Hướng điều tra |
|---|---|---|
| Tốc độ ghi theo phân vùng | Phân bố đầu vào có đều không | Routing key nóng hoặc sai thuật toán |
| Backlog chưa giao của group | Consumer có theo kịp đầu vào không | Năng lực worker, lỗi đọc, downtime |
| Pending count | Bao nhiêu bản ghi đã giao nhưng chưa xác nhận | Công việc đang chạy, worker chết, lỗi xác nhận |
| Tuổi pending lớn nhất | Công việc nào bị giữ quá lâu | Treo downstream, thiếu vòng claim, thông điệp lỗi |
| Tốc độ xác nhận và retry | Có tạo ra tiến triển hữu ích không | Retry storm hoặc idempotency bị bỏ sót |
| Độ trễ nghiệp vụ | Sự kiện mất bao lâu để tạo tác dụng phụ | Hàng đợi trước xử lý và thời gian xử lý |
| Bộ nhớ và chi phí lệnh | Redis có chịu được tải dự kiến không | Payload lớn, retention dài, số group/consumer lớn |

Group lag trong `XINFO GROUPS` có thể không tính được trong một số trạng thái hoặc cách đặt vị trí đọc. Không coi mọi giá trị thiếu là backlog bằng không. `XLEN` cũng không phải số việc còn lại của một group: nó đếm bản ghi đang giữ trong Stream, bao gồm những bản ghi đã xử lý.

Message ID sinh tự động phản ánh thời điểm ghi vào Redis theo cơ chế của Stream, còn `occurredAt` phản ánh thời điểm nghiệp vụ do producer khai báo. Chọn mốc đo rõ ràng và tính đến sai lệch đồng hồ khi đo độ trễ xuyên dịch vụ.

## 14. Kịch bản tự kiểm tra thiết kế

Trước khi đưa pipeline vào phục vụ, có thể dùng các tình huống sau để kiểm tra tính nhất quán của thiết kế:

- Hai worker cùng group nhận một tập thông điệp: tổng các bản ghi mới được chia giữa chúng, không phải mỗi worker đều nhận toàn bộ.
- Hai group độc lập cùng hoạt động: xác nhận ở group này không làm mất công việc ở group kia.
- Worker bị dừng sau khi cập nhật nghiệp vụ nhưng trước `XACK`: worker khác phục hồi và không áp dụng tác dụng phụ lần hai.
- Một tác vụ hợp lệ chạy lâu hơn ngưỡng claim: hệ thống vẫn an toàn khi có xử lý chồng lấn.
- Một tenant hoặc order chiếm phần lớn lưu lượng: chỉ số theo phân vùng làm lộ điểm nóng.
- Redis Cluster chuyển slot: client nối lại đúng nơi, không tự đổi routing key hay tạo một thế hệ Stream ngoài ý muốn.
- Group dừng lâu và Stream tiếp tục bị trim: hệ thống phát hiện thiếu dữ liệu và đi theo quy trình phục hồi đã định.
- Đổi số phân vùng: sự kiện cùng thực thể không được áp dụng sai thứ tự trong thời gian chuyển.

Một thiết kế hoàn chỉnh phải mô tả được quy ước khóa, routing key, hợp đồng băm, số phân vùng, tên group, điểm bắt đầu, giới hạn song song, idempotency, claim, DLQ và retention. Khi những quyết định đó nhất quán, Redis Streams có thể cung cấp một nền tảng xử lý thông điệp rõ ràng, có khả năng phục hồi và mở rộng trong phạm vi đã xác định.