# Định danh sự kiện, khóa phân vùng và vị trí đọc

Trong **DATA_PROCESSING**, một pipeline không chỉ xử lý các dòng dữ liệu mà còn phải hiểu **sự kiện nào đang được xử lý**, **sự kiện được đưa tới phân vùng nào** và **consumer đã xử lý an toàn tới vị trí nào**. Ba thông tin này thường đi cùng nhau trong một bản ghi từ event stream, nhưng chúng giải quyết ba bài toán khác nhau và **không được thay thế cho nhau**.

Ví dụ, một giao dịch thanh toán có thể được gửi lại sau lỗi mạng. Lần gửi lại vẫn đại diện cho **cùng một sự kiện nghiệp vụ** nhưng có thể chiếm **một vị trí log mới**. Hai sự kiện cập nhật khác nhau của cùng đơn hàng phải được coi là **hai sự kiện riêng** nhưng thường cần đi cùng phân vùng để giữ thứ tự xử lý theo đơn. Khi consumer ghi kết quả xuống database rồi gặp lỗi trước checkpoint, sự kiện có thể được đọc lại; việc nhận diện đúng sự kiện giúp ngăn double count, còn vị trí đọc giúp biết phải tiếp tục lấy dữ liệu từ đâu.

Bài trong chương **Luồng sự kiện** này tập trung vào ba trụ cột:

1. **Định danh sự kiện** (*event identity*): xác định một sự kiện có phải bản phát lại của sự kiện đã biết hay không.
2. **Khóa phân vùng** (*partition key*): quyết định tuyến dữ liệu, phạm vi thứ tự cục bộ và nơi đặt trạng thái xử lý theo khóa.
3. **Vị trí đọc** (*read position/offset/cursor*): xác định tiến độ đọc, phục hồi và cơ chế checkpoint của consumer.

Các quy tắc này liên hệ trực tiếp tới chuẩn hóa, lọc, biến đổi, dedup, gom nhóm, join và tổng hợp bằng **Java Collections và Stream API**; đồng thời quyết định tính đúng của batch, streaming, micro-batch và hệ xử lý phân tán khi có trạng thái, cửa sổ thời gian, backpressure, lỗi và retry.

## 1. Một bản ghi luồng sự kiện thường chứa những gì?

Một ví dụ về **message envelope** (lớp thông tin bao quanh payload):

~~~json
{
  "topic": "order-events",
  "partition": 2,
  "offset": 84015,
  "key": "tenant-a|order-1001",
  "headers": {
    "schemaVersion": "order-event-v3",
    "producer": "checkout-service"
  },
  "value": {
    "source": "checkout-service",
    "eventId": "evt-7a91",
    "tenantId": "tenant-a",
    "orderId": "order-1001",
    "eventType": "OrderPaid",
    "occurredAt": "2026-11-29T03:12:40Z",
    "amount": "250000.00",
    "currency": "VND"
  }
}
~~~

Đây là **mẫu mô tả**; cách đặt tên field và cách broker biểu diễn metadata phụ thuộc sản phẩm/protocol cụ thể. Phân biệt:

| Thông tin | Vai trò | Có phải định danh cùng một thứ không? |
|---|---|---|
| `eventId` | ID logic của **một sự kiện** | Không phải offset |
| `source` hoặc namespace | Xác định miền duy nhất của `eventId` | Có thể cần ghép vào event key |
| `orderId` | ID **thực thể nghiệp vụ** được sự kiện đề cập | Một order có nhiều event |
| `tenantId` | Không gian định danh/quyền truy cập | Thường là thành phần của khóa |
| `key` | Khóa để routing/partition, đôi khi dùng cho compacted state | Không mặc nhiên bằng eventId |
| `topic,partition,offset` | Vị trí message trong một log partition cụ thể | Không phải ID nghiệp vụ |
| `occurredAt` | Thời điểm sự kiện phát sinh theo nguồn | Không phải offset hay commit position |
| `schemaVersion` | Cách diễn giải payload | Không phải định danh event |
| `correlationId` hoặc trace ID | Liên kết các bước trong một luồng xử lý | Không luôn xác định duy nhất một event |

Có thể có ba bản ghi cùng `orderId` nhưng khác `eventId` và `eventType`: tạo đơn, thanh toán, hoàn tiền. Tất cả đều hợp lệ. Ngược lại, có thể có hai message ở offset khác nhau cùng `eventId` vì retry; khi đó nghiệp vụ thường chỉ muốn **một lần áp dụng** sự kiện.

**Đầu tiên hãy tách dữ liệu nghiệp vụ khỏi metadata vận chuyển.** Cùng một event có thể được sao chép sang topic khác, được replay vào môi trường thử nghiệm hoặc được ghi lại bởi một pipeline mới. Offset/partition của bản sao thay đổi, nhưng ý nghĩa định danh sự kiện không nên đổi chỉ vì chuyển môi trường.

## 2. Ba câu hỏi khác nhau cần ba loại định danh

Một hệ thống xử lý đơn hàng có thể nhận:

| Message | eventId | orderId | partition key | Vị trí log |
|---|---|---|---|---|
| Tạo đơn | E-100 | O-10 | `tenant-a|O-10` | `topic/P0/50` |
| Thanh toán | E-101 | O-10 | `tenant-a|O-10` | `topic/P0/51` |
| Phát lại thanh toán | E-101 | O-10 | `tenant-a|O-10` | `topic/P0/55` |
| Tạo đơn khác | E-102 | O-11 | `tenant-a|O-11` | `topic/P1/20` |

Giả định cả hai message cùng `E-101` chứa **cùng một sự kiện và cùng nội dung nghiệp vụ**.

- `E-100` và `E-101` **không trùng sự kiện** dù cùng `orderId`.
- Hai message `E-101` có thể là **phát lại** dù khác offset `51` và `55`.
- `O-10` dùng làm partition key để các sự kiện cùng đơn **có khả năng được routing về cùng partition** theo chính sách phân vùng đang có hiệu lực.
- `P0/51` và `P1/20` không so sánh được như hai vị trí trên **một** dòng thời gian toàn cục.

### Bảng lựa chọn theo nhu cầu

| Bài toán | Khóa/phạm vi phù hợp | Sai lầm dễ gặp |
|---|---|---|
| Chống xử lý lại cùng một event | `(source,eventId)` hoặc ID toàn cục theo hợp đồng | Dùng offset làm event ID |
| Gom lịch sử nhiều event của một đơn | `(tenantId,orderId)` | Khử trùng lặp mọi event theo orderId |
| Join thanh toán với đơn | Khóa nghiệp vụ `(tenantId,orderId)` và điều kiện thời gian/phiên bản | Join theo ID message/offset |
| Bảo toàn thứ tự trong một thực thể | Partition key theo thực thể/tenant được định nghĩa | Partition theo eventId ngẫu nhiên |
| Khôi phục consumer | Topic/partition và next offset/checkpoint | Chỉ lưu last eventId |
| Tổng hợp theo event time | `occurredAt`, window và group key | Sử dụng offset như timestamp |
| Truy vết yêu cầu xuyên service | `correlationId/traceId` | Dùng trace ID để suy rằng chỉ có một event |

## 3. Event ID: những tính chất tối thiểu

Một `eventId` tốt phải có **hợp đồng nhận diện sự kiện**:

1. **Ổn định khi retry:** cùng một sự kiện gửi lại phải giữ ID đã cấp; không tạo UUID mới sau mỗi lần publish.
2. **Duy nhất trong namespace:** nếu chỉ duy nhất trong từng producer/source, khóa dedup phải bao gồm source; nếu toàn cục duy nhất, phải có bảo đảm từ hệ thống.
3. **Bất biến theo sự kiện:** khi payload được phát lại, ID không đổi. Một bản cập nhật nghiệp vụ mới phải có ID mới hoặc một giao thức revision rõ ràng.
4. **Có thể được chuyển xuyên hệ thống:** sink, audit và downstream có thể ghi lại ID để đối chiếu.
5. **Không phụ thuộc offset:** retry hoặc chuyển topic không làm đổi định danh logic.
6. **Được validate:** ID thiếu, rỗng hoặc sai kiểu không được âm thầm coi là một khóa null chung.

### UUID, ULID, sequence và ID từ nguồn

Một UUID là lựa chọn thường gặp, nhưng **định dạng ID tự nó không tạo bảo đảm exactly-once**. Nếu mỗi lần retry sinh một UUID khác, không thể nhận diện cùng event bằng ID. Một sequence tăng dần **trong một producer** chưa chắc duy nhất khi nhiều producer cùng phát hoặc khi service khởi tạo lại.

Một ID kiểu ULID có thể có đặc điểm thuận tiện cho lưu trữ/sắp xếp trong một số hệ thống, nhưng không nên tự suy ra **thứ tự commit toàn cục** chỉ từ biểu diễn ID. Nếu sự kiện cần thứ tự nghiệp vụ, nên có field `entityVersion` hoặc sequence do nguồn bảo đảm với phạm vi xác định.

### Dữ liệu không có event ID

Có thể cân nhắc:

- Yêu cầu producer bổ sung event ID ở nguồn; đây thường là cách rõ nhất.
- Xác định khóa nghiệp vụ đủ mạnh, chẳng hạn `(source,transactionId,operationVersion)`.
- Tạo ID **một lần** tại điểm nhập được ghi bền vững trước khi retry, rồi giữ ID đó cho các bước downstream.
- Dùng fingerprint payload chỉ trong phạm vi được đánh giá kỹ: **hai giao dịch độc lập có thể có nội dung giống hệt nhau**, và hash có xác suất va chạm.

Nếu ID không thể kiểm chứng, không được âm thầm nói đã chống trùng tuyệt đối. Với dữ liệu tài chính, bản ghi thiếu định danh thường phải đi vào nhánh lỗi/quarantine hoặc quy trình cấp ID có đối soát.

## 4. Event ID, entity ID, correlation ID và idempotency key

Một luồng thanh toán có thể có:

~~~text
requestId       = R-900  (một yêu cầu HTTP)
correlationId   = C-800  (một luồng xử lý qua nhiều dịch vụ)
orderId         = O-10   (thực thể đơn hàng)
paymentId       = P-10   (thực thể thanh toán)
eventId         = E-101  (sự kiện PaymentCompleted)
idempotencyKey  = K-700  (nhận diện yêu cầu thao tác tránh làm hai lần)
~~~

Những giá trị trên có thể liên quan nhưng **không nên mặc định giống nhau**.

- Một `correlationId` có thể được giữ xuyên hàng chục event.
- Một `orderId` có thể có nhiều phiên bản trạng thái và nhiều event.
- Một `idempotencyKey` có thể dùng để bảo vệ **lệnh tạo thanh toán** trước khi sự kiện được phát ra; nếu lệnh được gửi lại, producer có thể trả cùng kết quả.
- Một `eventId` xác định **một sự kiện phát ra**. Nếu nghiệp vụ có một event đính chính hoặc đảo giao dịch, nó thường phải là **event mới** với ID riêng và liên kết tới sự kiện được sửa.

Ví dụ `PaymentCompleted` và `PaymentRefunded` cùng `paymentId` không phải hai bản sao. Nếu dùng paymentId làm khóa dedup event một cách sai, sự kiện hoàn tiền bị loại và số liệu dòng tiền bị sai.

## 5. Partition key quyết định tuyến dữ liệu, không quyết định event identity

Một event broker phân phối các bản ghi theo các partition để có thể đọc/ghi song song. Với topic gồm nhiều partition, producer có thể sử dụng **key** để chọn partition:

~~~text
Event E-100  key=O-10  ──┐
Event E-101  key=O-10  ──┼──> Partition 0
Event E-102  key=O-11  ─────> Partition 1
Event E-103  key=O-12  ─────> Partition 2
Event E-104  key=O-10  ──┘    Partition 0
~~~

Đây là sơ đồ minh họa; thuật toán và số partition thực tế tùy broker, producer và topic. Thông thường key được biến đổi thành bytes rồi đưa qua partitioner, có thể dùng một hàm hash và tổng số partition để chọn nơi ghi.

### Khóa được lựa chọn theo phép toán downstream

| Mục tiêu | Partition key tham khảo | Điều phải cân nhắc |
|---|---|---|
| Dựng trạng thái đơn | `(tenantId,orderId)` | Các event cùng đơn cần ordering/state |
| Tổng hợp thanh toán theo khách | `(tenantId,customerId)` | Hot customer, key skew |
| Tính trạng thái thiết bị | `(fleetId,deviceId)` | Clock/event time, thiết bị offline |
| Sessionization | `(tenantId,userId)` hoặc session key theo contract | Dữ liệu cần gom đúng phạm vi phiên |
| Chống duplicate event | Event key phù hợp hoặc state store dùng event ID | Partition theo orderId chưa đảm bảo tất cả bản sao cross-partition |
| Làm giàu bằng customer | `customerId` ở stage join | Có thể cần repartition từ orderId sang customerId |
| Phân tích theo vùng | `region` trong stage tổng hợp | Hot region và số nhóm ít |

Một pipeline có thể **repartition** giữa các stage: đầu tiên key theo `orderId` để xử lý đúng state của đơn, sau đó key theo `region` để tổng hợp doanh thu. Nhưng mỗi lần repartition có thể tạo **shuffle qua mạng**, thay đổi ranh giới thứ tự và phát sinh state/checkpoint mới.

**Không tồn tại một partition key duy nhất tối ưu cho tất cả bước.**

## 6. Khóa phân vùng thiếu, sai và không ổn định

Các tình huống cần quyết định rõ:

| Vấn đề | Hậu quả | Xử lý tham khảo |
|---|---|---|
| `orderId=null` | Không xác định phạm vi ordering/state | Validate/quarantine, không tự cho vào một hot key chung |
| Cùng key nhưng khác chữ hoa/dấu cách | Có thể phân vào partition khác | Chuẩn hóa theo schema rõ trước serialization |
| Khác cách biểu diễn composite key | `tenant|order` có thể va chạm nếu không escape | Dùng định dạng canonical có phân biệt thành phần |
| Producer dùng hai partitioner khác nhau | Cùng key có thể vào hai partition | Quản lý version/serializer/partitioner |
| Tăng số partition | Hàm `hash(key) mod P` có thể cho kết quả khác | Kế hoạch rekey/repartition và thứ tự |
| Key thay đổi trong vòng đời entity | Sự kiện cùng entity đi nơi khác | ID routing bất biến hoặc cơ chế chuyển state |
| Key quá thô | Một partition nhận phần lớn lưu lượng | Chọn đúng grain, xử lý hot key |
| Key quá mịn | Các sự kiện cần ordering bị tách | Repartition theo entity hoặc thiết kế state khác |

### Composite key phải được mã hóa không mơ hồ

`tenantId="a|b", orderId="c"` và `tenantId="a", orderId="b|c"` đều tạo chuỗi `a|b|c` nếu chỉ nối bằng `"|"`. Nếu dùng kết quả đó để partition, join hoặc dedup, các thực thể khác nhau có thể bị coi là một khóa.

Cách an toàn là mã hóa có schema rõ: tuple có type/length, serializer canonical ổn định, hoặc chuỗi phân tách có escaping và version. Trong Java, `record OrderKey(String tenantId, String orderId)` giúp logic ứng dụng giữ cấu trúc; còn **bytes gửi tới broker** vẫn phải được định nghĩa độc lập.

### Lưu ý bảo mật và multi-tenant

Nếu ID chỉ duy nhất **trong từng tenant**, mọi khóa dùng cho dedup/join/state cần bao gồm tenant đúng hợp đồng. Không để sự kiện của tenant A làm thay đổi state của tenant B chỉ vì có cùng `orderId`. Partition chung không tự bảo đảm phân cách truy cập; vẫn cần validation, authorization và isolation ở tầng dữ liệu.

## 7. Thứ tự được bảo đảm trong phạm vi nào?

Nhiều hệ log có thứ tự rõ trong **từng partition**, không có một thứ tự tuyệt đối cho cả topic gồm nhiều partition.

~~~text
Partition 0: (offset=50, E-100) → (51, E-101) → (52, E-104)
Partition 1: (offset=20, E-102) → (21, E-105)
Partition 2: (offset=70, E-103)
~~~

Ta có thể nói `P0/50` đứng trước `P0/51` **theo vị trí log trong P0**. Không thể nói `P0/51` đứng trước hay sau `P1/20` bằng cách so số 51 và 20.

Các lớp thứ tự cần phân biệt:

1. **Thứ tự phát sinh nghiệp vụ:** event nào xảy ra trước theo quy tắc nguồn?
2. **Thứ tự producer ghi vào broker:** event nào được broker chấp nhận/append trước theo từng partition?
3. **Thứ tự consumer xử lý:** event nào được worker hoàn tất tính toán trước?
4. **Thứ tự sink commit:** kết quả nào trở nên nhìn thấy trước ở database/warehouse?

Bốn thứ tự có thể khác nhau. Event phát sinh lúc 10:00 có thể được publish lúc 10:07 do nguồn offline; event lúc 10:04 có thể đã được xử lý trước đó. Nếu nghiệp vụ cần **trạng thái thực thể theo version**, offset không thay thế `entityVersion` khi dữ liệu từ nhiều producer có thể đến không đúng trình tự nghiệp vụ.

### Cùng key có luôn giữ cùng partition?

Trong một cấu hình partitioning ổn định và producer tuân thủ quy tắc đó, các message dùng cùng key thường được routing về cùng partition. Nhưng cần xem xét:

- số partition đã thay đổi;
- producer đang dùng partitioner/serializer khác nhau;
- một số message không có key;
- producer cố tình chỉ định partition cụ thể;
- sự kiện đi qua topic khác và được repartition;
- thứ tự gửi từ nhiều producer khác nhau không được điều phối bằng một sequence nghiệp vụ.

Do đó, điều kiện “cùng key” **không tự bảo đảm thứ tự nghiệp vụ toàn phần xuyên thời gian, xuyên cấu hình hoặc xuyên topic**.

## 8. Java 17: một partitioner đơn giản để thấy tính chất và giới hạn

Mẫu Java dưới đây chỉ minh họa việc ánh xạ một khóa thành số partition. Nó **không phải thuật toán partition mặc định của Kafka hoặc broker cụ thể**.

~~~java
import java.util.List;
import java.util.Objects;

public final class PartitionKeyDemo {

    record OrderKey(String tenantId, String orderId) {
        OrderKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(orderId, "orderId");
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing key field");
            }
        }
    }

    static int choosePartition(OrderKey key, int partitionCount) {
        Objects.requireNonNull(key, "key");
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("Invalid partition count");
        }
        // Hash đơn giản, chỉ phù hợp minh họa trong Java.
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    public static void main(String[] args) {
        List<OrderKey> keys = List.of(
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-11"),
                new OrderKey("tenant-b", "O-10"));

        for (OrderKey key : keys) {
            System.out.println(
                    key + " -> P" + choosePartition(key, 3));
        }

        // Cùng key, cùng partitionCount, cùng implementation:
        System.out.println(
                choosePartition(keys.get(0), 3)
                == choosePartition(keys.get(1), 3)); // true
    }
}
~~~

Điểm cần hiểu:

- `Math.floorMod` xử lý giá trị hash âm để trả số partition trong `[0,P)`.
- `OrderKey` là record bất biến với `equals/hashCode` theo thành phần.
- Khi đổi `partitionCount=3` sang `4`, cùng key **có thể** được ánh xạ đến partition khác.
- `hashCode` của record/kiểu dữ liệu Java **không phải một wire protocol/partitioner chuẩn liên ngôn ngữ**. Production phải dùng chính sách hash, serialization và partitioner được xác định bởi broker/producer.
- Hash không đảm bảo phân bố đều với mọi workload; một vài key nóng vẫn có thể chiếm phần lớn traffic.

Nếu một hệ thống có state theo `orderId`, thay số partition không chỉ là thao tác tăng throughput; phải đánh giá cách **di chuyển/khôi phục trạng thái**, replay và giữ ordering.

## 9. Offset là vị trí trong log, không phải khóa sự kiện

Trong log có partition, một **offset** thường biểu diễn vị trí bản ghi trong partition. Có thể dùng nó để:

- đọc theo trình tự trong partition;
- tiếp tục đọc sau khi worker khởi động lại;
- xác nhận tiến độ đã được commit;
- tính backlog/lag theo nguồn và partition;
- tạo phạm vi batch hoặc micro-batch kiểu `[startOffset,endOffset)`.

Ví dụ consumer đã xử lý thành công các message ở offset `0,1,2` của P0 và commit **next offset = 3**. Khi restart, nó bắt đầu từ vị trí tiếp theo phù hợp với giao thức nguồn.

~~~text
Partition P0:
offset    0        1         2           3
          |        |         |           |
message  E100     E101      E101       E102
                            replay
                                     ^
                        checkpoint nextOffset=3
                        lần đọc sau bắt đầu từ 3
~~~

**Cần ghi rõ checkpoint là gì.** Một số API/broker biểu diễn vị trí commit là **next offset to consume**; một số hệ thống khác lưu **last processed offset** hoặc cursor token. Không trộn chúng: nếu lưu `lastProcessed=2` mà restore như `next=2` sẽ đọc lại một vị trí; nếu lưu `next=3` mà restore như `last=3` rồi cộng tiếp có thể bỏ sót.

### Offset không phải một bộ đếm sự kiện nghiệp vụ

Một event ID có thể xuất hiện ở **nhiều offset** vì producer retry, relay gửi lại, replay qua topic mới. Ngược lại, hai sự kiện khác nhau có thể dùng cùng `orderId` nhưng luôn có hai offset khi cùng tồn tại trong log.

Một số log có **lỗ trong dãy offset quan sát được** sau compaction, retention hoặc do chính sách isolation/record filtering. Không viết thuật toán production phụ thuộc giả định mọi offset consumer nhìn thấy đều liên tiếp `0,1,2,...`. Một bước nhảy offset không đương nhiên là mất một event nghiệp vụ; phải hiểu định dạng log và hành vi nguồn.

## 10. Read position là vector theo partition

Với một topic có ba partition, checkpoint có thể giống:

~~~json
{
  "consumerGroup": "sales-aggregator",
  "positions": [
    { "topic": "order-events", "partition": 0, "nextOffset": 103 },
    { "topic": "order-events", "partition": 1, "nextOffset": 211 },
    { "topic": "order-events", "partition": 2, "nextOffset": 75 }
  ],
  "stateVersion": "aggregation-state-v5",
  "checkpointId": "checkpoint-0088"
}
~~~

Đây là mẫu minh họa. Checkpoint có thể chứa thêm state theo key/window, thông tin transaction, schema/policy version, dữ liệu watermark, assignment epoch hoặc metadata cần cho engine.

Không thể thay toàn bộ mảng vị trí bằng **một số offset lớn nhất**:

~~~text
P0: nextOffset = 103
P1: nextOffset = 211
P2: nextOffset = 75

max = 211  // KHÔNG đại diện cho vị trí của P0 và P2
~~~

Nếu lưu 211 cho cả ba partition, consumer có nguy cơ bỏ qua nhiều bản ghi chưa xử lý của P0/P2.

**Consumer group cũng là một phạm vi trạng thái riêng.** Hai consumer group khác nhau có thể đọc cùng topic tại các vị trí độc lập; một nhóm phục vụ dashboard thời gian thực, nhóm khác làm audit. Đừng dùng chung checkpoint của hai nhóm nếu chúng có nhiệm vụ, sink hoặc quyền truy cập khác nhau.

## 11. Các trạng thái vị trí: fetch, processed và committed

Một consumer có thể đã **nhận dữ liệu từ broker** nhưng chưa **xử lý an toàn**. Nên phân biệt:

| Vị trí | Ý nghĩa | Có được dùng làm checkpoint phục hồi không? |
|---|---|---|
| **Fetched/read position** | Broker đã trả record tới client hoặc đã đưa vào buffer | Chưa chắc, vì record có thể chưa xử lý |
| **Processed position** | Đã qua validate/transform/aggregate trong worker | Chưa chắc, vì sink/state có thể chưa commit |
| **Committed/acknowledged position** | Tiến độ đã được lưu theo giao thức chịu lỗi | Chỉ an toàn nếu phù hợp với sink/state commit |
| **Watermark event time** | Đánh giá tiến độ thời gian sự kiện | Không phải offset và không thay cho checkpoint |

Ví dụ một consumer đã fetch đến offset 120, nhưng output chỉ commit an toàn đến vị trí 100. Nếu crash, phải dùng **checkpoint an toàn** chứ không nhảy thẳng tới 121.

Với xử lý song song **trong cùng partition**, có thể record offset 12 hoàn tất trước offset 11. Không được commit offset 13 khi offset 11 chưa an toàn nếu điều đó khiến restore bỏ qua 11. Cần theo dõi **contiguous committed frontier** hoặc giao thức xử lý/commit bảo đảm không có lỗ trong các phần việc còn phải hoàn tất.

**Không nhầm concurrency với ordering:** muốn tăng tốc có thể xử lý async nhiều event, nhưng checkpoint phải tôn trọng ranh giới của phần dữ liệu đã hoàn tất; kết quả cuối theo entity có thể cần version/tie-breaker.

## 12. Lỗi crash: event ID và offset giải quyết các phần khác nhau

Xét một sự kiện `E-101`:

~~~text
offset 51: đọc E-101
          |
          v
xử lý và ghi sink thành công
          |
          X  CRASH trước khi commit nextOffset=52
          |
restart ở offset 51
          |
          v
đọc lại E-101
~~~

Nếu sink dùng phép `total = total + amount` mỗi lần đọc, tổng có thể bị cộng hai lần. Nếu sink có **idempotency theo event key** và một giao thức ghi phù hợp, lần đọc lại có thể trở thành no-op.

Tình huống ngược lại:

~~~text
đọc E-101
   |
commit nextOffset=52
   |
   X  CRASH trước khi ghi sink
   |
restart từ offset 52 -> có thể mất output của E-101
~~~

Vì vậy thứ tự API **không thay thế giao thức atomicity**. Cần thiết kế checkpoint/state/sink theo mức bảo đảm:

- **At-most-once:** có thể mất event khi lỗi, thường không replay phần đã xác nhận.
- **At-least-once:** replay khi chưa chắc commit, có thể xử lý/ghi lặp.
- **Exactly-once effect trong phạm vi xác định:** kết quả cuối tại sink được áp dụng đúng một lần về mặt logic nhờ transaction hoặc idempotency/định danh/phiên bản và checkpoint phối hợp.

Không nên nói “broker bảo đảm exactly once” rồi suy ra database, hệ thống email hay API bên ngoài tự có exactly-once effect. Phải xác định **ranh giới bảo đảm**: bên trong log, giữa log và một sink transactional, hay tới hành động bên ngoài không thể rollback.

## 13. Java 17: mô phỏng Event ID, partition và checkpoint độc lập

Ví dụ dưới đây có thể đặt trong tệp `EventStreamIdentityDemo.java`, chạy với Java 17 mà **không cần thư viện broker**. Mục tiêu là minh họa:

- Event key dùng `(source,eventId)` để chống lặp.
- Hai event khác nhau có thể cùng `orderId`.
- Vị trí đọc lưu `nextOffset` **riêng theo topic/partition**.
- Cùng event ID được gửi ở một offset mới sẽ bị coi là bản sao khi payload logic giống nhau.
- Nếu giả lập mất checkpoint và đọc lại từ đầu, sink idempotent có thể giữ cùng trạng thái cuối.

**Giới hạn cố ý của mô phỏng:** sink chỉ là Map **trong bộ nhớ**, không chứng minh tính bền vững hay transaction. Nguồn giả lập phát record **theo thứ tự tăng offset trong từng partition**. Khi đưa vào production phải sử dụng connector/broker-native checkpoint, state store và idempotent/transactional sink phù hợp.

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventStreamIdentityDemo {

    record EventKey(String source, String eventId) {
        EventKey {
            Objects.requireNonNull(source);
            Objects.requireNonNull(eventId);
            if (source.isBlank() || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing event key");
            }
        }
    }

    record Event(
            EventKey key,
            String tenantId,
            String orderId,
            Instant occurredAt,
            long amountCents) {
        Event {
            Objects.requireNonNull(key);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(occurredAt);
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing business key");
            }
        }
    }

    record TopicPartition(String topic, int partition) {
        TopicPartition {
            Objects.requireNonNull(topic);
            if (topic.isBlank() || partition < 0) {
                throw new IllegalArgumentException(
                        "Invalid topic or partition");
            }
        }
    }

    record Envelope(TopicPartition location, long offset, Event event) {
        Envelope {
            Objects.requireNonNull(location);
            Objects.requireNonNull(event);
            if (offset < 0) {
                throw new IllegalArgumentException("Negative offset");
            }
        }
    }

    // Ví dụ minh họa sink có khóa event ổn định.
    // Không phải kho bền vững hoặc cấu trúc thread-safe.
    static final class IdempotentSink {
        private final Map<EventKey, Event> events = new HashMap<>();

        boolean apply(Event event) {
            Event old = events.putIfAbsent(event.key(), event);
            if (old == null) {
                return true; // Event logic mới.
            }
            if (!old.equals(event)) {
                throw new IllegalStateException(
                        "Same event key, conflicting payload: "
                        + event.key());
            }
            return false; // Bản phát lại giống hệt.
        }

        int uniqueEvents() {
            return events.size();
        }
    }

    static final class Consumer {
        private final IdempotentSink sink;
        private final Map<TopicPartition, Long> nextOffsets;

        Consumer(IdempotentSink sink,
                 Map<TopicPartition, Long> restoredCheckpoint) {
            this.sink = Objects.requireNonNull(sink);
            this.nextOffsets = new HashMap<>(
                    Objects.requireNonNull(restoredCheckpoint));
        }

        // false: record ở offset đã qua hoặc event logic trùng.
        boolean process(Envelope record) {
            TopicPartition tp = record.location();
            // Demo giả định nguồn bắt đầu từ offset 0.
            long next = nextOffsets.getOrDefault(tp, 0L);

            if (record.offset() < next) {
                return false; // Đã checkpoint vị trí này.
            }

            // Giả định nguồn đưa các offset mỗi partition theo thứ tự.
            // Offset vẫn có thể có lỗ theo log; không đòi +1 mỗi lần.
            boolean firstLogicalEvent = sink.apply(record.event());

            // Trong ví dụ sink.apply hoàn tất trước khi tiến cursor.
            // Production cần commit an toàn giữa sink và checkpoint.
            nextOffsets.put(tp, Math.addExact(record.offset(), 1L));
            return firstLogicalEvent;
        }

        Map<TopicPartition, Long> checkpointSnapshot() {
            return Map.copyOf(nextOffsets);
        }
    }

    static Event event(String id, String orderId, long amount) {
        return new Event(
                new EventKey("checkout-service", id),
                "tenant-a",
                orderId,
                Instant.parse("2026-11-29T03:00:00Z"),
                amount);
    }

    public static void main(String[] args) {
        TopicPartition p0 = new TopicPartition("orders", 0);
        TopicPartition p1 = new TopicPartition("orders", 1);

        Event e100 = event("E-100", "O-10", 100);
        Event e101 = event("E-101", "O-11", 50);
        Event e102 = event("E-102", "O-10", 120);
        Event e103 = event("E-103", "O-12", 20);

        List<Envelope> log = List.of(
                new Envelope(p0, 0, e100),
                new Envelope(p1, 0, e101),
                new Envelope(p0, 1, e100), // Phát lại cùng event ID
                new Envelope(p1, 1, e103),
                new Envelope(p0, 2, e102)  // Cập nhật O-10, event mới
        );

        IdempotentSink sink = new IdempotentSink();
        Consumer firstRun = new Consumer(sink, Map.of());

        int newEvents = 0;
        int logicalDuplicates = 0;
        for (Envelope row : log) {
            if (firstRun.process(row)) {
                newEvents++;
            } else {
                logicalDuplicates++;
            }
        }

        System.out.printf("new=%d duplicate=%d uniqueInSink=%d%n",
                newEvents, logicalDuplicates, sink.uniqueEvents());
        System.out.println(
                "P0 next=" + firstRun.checkpointSnapshot().get(p0));
        System.out.println(
                "P1 next=" + firstRun.checkpointSnapshot().get(p1));

        // Giả lập checkpoint bị mất nhưng cùng sink còn dữ liệu.
        Consumer restarted = new Consumer(sink, Map.of());
        for (Envelope row : log) {
            restarted.process(row);  // Phát lại không nhân unique events.
        }
        System.out.println(
                "afterReplay uniqueInSink=" + sink.uniqueEvents());
    }
}
~~~

Kết quả:

~~~text
new=4 duplicate=1 uniqueInSink=4
P0 next=3
P1 next=2
afterReplay uniqueInSink=4
~~~

**Đọc kỹ ý nghĩa của kết quả:**

- `E-100` xuất hiện hai lần tại `P0/0` và `P0/1`, được tính là **một event logic**.
- `E-100` và `E-102` cùng `orderId=O-10` nhưng khác event ID, nên được giữ thành **hai event**.
- `P0 next=3` và `P1 next=2` là **hai tiến độ độc lập**, không lấy max rồi dùng chung.
- Mô phỏng sử dụng Map giữ toàn bộ event, vì thế không giới hạn memory. Production cần dedup horizon, TTL hoặc store bền vững theo yêu cầu.
- Với dòng replay tại offset mới, consumer vẫn phải ghi nhận rằng **offset đó đã được xử lý an toàn** sau khi xác định nó là duplicate, nếu không sẽ cứ đọc lại mãi.
- Nếu `E-100` cùng event ID nhưng `amountCents` khác, `apply` phát hiện conflict thay vì bỏ qua im lặng.
- Không được thay `Map` này bằng một Set chỉ dựa trên `orderId`: nó sẽ loại bỏ cập nhật E-102 hợp lệ.

### Vì sao không có `synchronized` trong ví dụ?

Mã chạy **tuần tự** trong một tiến trình. `HashMap` không an toàn cho cập nhật đồng thời; nếu nhiều worker cùng ghi sink, cần kho chia sẻ với unique constraint/transaction/conditional upsert và cơ chế xử lý conflict. Khóa dedup và checkpoint cũng phải bền vững qua restart nếu cần bảo đảm thực tế.

### Khi source đã bỏ qua một số offset?

Điều kiện trong mã chỉ đòi offset nhận được **không thấp hơn next offset** cho mỗi partition; không đòi bản kế tiếp phải bằng next. Điều đó minh họa khả năng có lỗ offset quan sát được trong nguồn log. Nhưng nó cũng **giả định nguồn trả record có thứ tự và không lặng lẽ bỏ bản ghi cần xử lý**. Nếu một adapter tự ý chuyển từ offset 5 sang 10 khi 6–9 còn chưa được xử lý, việc ghi checkpoint 11 sẽ gây mất dữ liệu. Production phải dựa vào quy tắc fetch/isolation và acknowledgment của connector thay vì suy đoán từ số offset.

## 14. Dedup theo event ID không đồng nghĩa latest-state selection

Một chuỗi sự kiện có thể là:

~~~text
E-100: OrderCreated  order=O-10 version=1
E-102: OrderPaid     order=O-10 version=2
E-180: OrderRefunded order=O-10 version=3
~~~

Khử trùng lặp theo `(source,eventId)` giữ cả ba event. Dựng **trạng thái hiện tại** của đơn là một phép xử lý khác: chọn hoặc áp dụng các sự kiện theo `orderId` và `entityVersion`, với quy tắc đối với xung đột/đến muộn.

Nếu event là **snapshot đầy đủ**, version lớn hơn có thể thay thế phiên bản cũ trong một Map theo order. Nếu event là **delta** kiểu “cộng tiền 100”, không thể chỉ giữ delta version cuối; có thể phải áp dụng đầy đủ chuỗi thay đổi hợp lệ hoặc dùng nguồn sự thật khác.

**Offset không luôn thay thế entityVersion.** Một event version 3 có thể được nhận trước version 2 do mạng, replay, đổi partition hoặc nhiều producer. Một phép `Map.put(orderId,event)` theo arrival order có thể khiến bản cũ ghi đè bản mới.

## 15. Producer retry, broker duplicate và consumer replay

Có ít nhất ba nguyên nhân message xuất hiện hơn một lần:

| Nguồn trùng lặp | Tình huống | Giải pháp/giới hạn |
|---|---|---|
| **Producer retry** | Gửi thành công nhưng không nhận ACK, gửi lại | Producer idempotence/transaction nếu broker hỗ trợ, event ID ổn định |
| **Relay/outbox retry** | Event đã publish nhưng relay crash trước khi đánh dấu gửi | Outbox event ID + consumer dedup, không mặc định exactly-once |
| **Consumer replay** | Sink ghi xong nhưng checkpoint chưa commit | Sink idempotent/transaction, phục hồi offset đúng |
| **Fanout/merge nhiều nguồn** | Một event đi qua hai đường tích hợp | Namespace event ID và chính sách dedup xuyên nguồn |
| **Reprocessing/backfill** | Đọc lại lịch sử bằng một job mới | Phạm vi kết quả, run ID và chính sách upsert/rebuild rõ |
| **Sai dữ liệu nguồn** | Hai event độc lập dùng nhầm cùng ID | Phát hiện conflict và xử lý audit/quarantine |

Một broker có cơ chế **idempotent producer** có thể giảm bản ghi bị nhân đôi do retry ở mức log, nhưng nó không đảm bảo rằng **hai lần gọi nghiệp vụ** với hai message/ID khác nhau bị coi là một giao dịch, cũng không tự làm cho sink downstream idempotent.

### Same ID, different payload

Không được mặc định mọi bản ghi trùng event ID là bản sao hợp lệ. Hai payload khác nhau cùng `(source,eventId)` có thể phản ánh lỗi producer, corruption, ghi đè ID hoặc việc dùng ID như entity ID sai cách.

Chính sách nên chọn một trong các hướng được công bố:

1. Quarantine và điều tra xung đột; không ghi đè im lặng.
2. Fail stage nếu yêu cầu toàn vẹn nghiêm ngặt.
3. Xử lý theo version/revision **nếu nguồn thực sự định nghĩa ID như phiên bản thực thể**, không phải event ID bất biến.
4. Ghi event đính chính với **ID mới** và tham chiếu ID cũ.

Giữ fingerprint/payload để đối chiếu tốn storage, nhưng chỉ giữ Set của ID sẽ không biết hai bản cùng khóa có nội dung khác nhau.

## 16. Định nghĩa dedup horizon và state TTL

Một consumer streaming chạy vô hạn không thể mặc định giữ tất cả event ID đã từng thấy trong RAM. Nếu mỗi ngày nhận hàng triệu ID duy nhất, `HashSet` tăng theo số sự kiện.

Các lựa chọn:

- **Within-run dedup:** chỉ loại trùng trong một batch run; replay ở run sau có thể được nhận lại.
- **Window-scoped dedup:** giữ khóa trong một cửa sổ event time hoặc processing time có xác định.
- **Time-bounded dedup:** nhớ ID trong 24 giờ, 7 ngày... tùy hợp đồng nguồn/retry.
- **Durable unique index:** kiểm soát duy nhất bền vững theo event key ở sink/DB.
- **Compacted event-state store:** giữ latest ID/state theo key, có retention và quy tắc cập nhật phù hợp.
- **Bloom filter/sketch:** chỉ dùng khi mức false positive được chấp nhận hoặc dùng làm bước gợi ý tra cứu; **không** dùng làm bằng chứng chắc chắn để loại giao dịch quan trọng.

Nếu TTL đã hết, một bản phát lại cùng ID có thể được coi là mới. Vì vậy “dedup 24 giờ” **không đồng nghĩa** “chống trùng mãi mãi”. Cần đo retry delay/replay horizon thật, thời gian offline, log retention và yêu cầu kiểm toán.

### State của dedup và state của aggregate khác nhau

State dedup giữ `eventId` để tránh tính lại. State aggregate giữ `sum/count` theo `region/window`. Nếu consumer khôi phục aggregate từ checkpoint nhưng dedup state bị mất hoặc cũ hơn, replay có thể cộng lại sự kiện. Các state liên quan phải có quy tắc checkpoint/khôi phục nhất quán, hoặc đầu ra phải được xây dựng lại idempotent.

## 17. Event time, ingestion time, processing time và read position

Với một sự kiện:

~~~text
occurredAt:        10:00:00  (sự kiện phát sinh tại nguồn)
broker append:     10:03:00  (nguồn offline 3 phút)
consumer receive:  10:04:00  (broker có backlog)
processing end:    10:04:01  (worker xử lý)
offset:            P2/84015 (vị trí, không phải timestamp)
~~~

Đây là **bốn loại thông tin**:

- **Event time:** dùng để gán cửa sổ, tính toán quan hệ thời gian nghiệp vụ và xử lý dữ liệu đến muộn.
- **Ingestion/broker append time:** mô tả thời điểm broker nhận hoặc ghi message theo cấu hình.
- **Processing time:** dùng để quan sát độ trễ, TTL theo giờ xử lý hoặc điều tiết hệ thống.
- **Offset:** chỉ định vị trí trong log/partition, phục vụ tiếp tục đọc và checkpoint.

Không dùng `offset=84015` để suy rằng event xảy ra sau `offset=80000` của một partition khác. Ngay trong một partition, thứ tự append không nhất thiết là thứ tự event time của các thiết bị gửi trễ.

### Watermark không phải offset checkpoint

Watermark là nhận định về **tiến độ event time** của một hoặc nhiều input. Nó giúp biết khi nào một cửa sổ có thể công bố hoặc dọn state. Checkpoint offset là tiến độ **đọc/xử lý nguồn**.

Ví dụ consumer đã đọc hết đến offset mới nhất nhưng toàn bộ message có `occurredAt` từ 30 phút trước; offset lag có thể bằng 0 trong khi event-time lag vẫn cao. Ngược lại, watermark có thể tiến nhanh nhưng sink chưa commit an toàn; không thể dùng watermark làm bằng chứng “đã xử lý hết offset”.

Cần giám sát độc lập **source lag, end-to-end latency, watermark lag, checkpoint age** và tỷ lệ late events.

## 18. Thứ tự theo key và xử lý sự kiện đến muộn

Giả sử một thiết bị gửi:

~~~text
E1: deviceId=D1, seq=10, occurredAt=10:00
E2: deviceId=D1, seq=12, occurredAt=10:02
E3: deviceId=D1, seq=11, occurredAt=10:01  (đến sau)
~~~

Ngay cả khi cả ba cùng partition, thứ tự log có thể là `E1,E2,E3`. Nếu nghiệp vụ yêu cầu áp dụng phiên bản liên tục:

- `seq` theo device giúp biết thứ tự nghiệp vụ.
- Có thể cần giữ/buffer `seq=12` chờ `seq=11` hoặc phát hiện khoảng thiếu rồi xử lý theo timeout/hợp đồng.
- Nếu event mang snapshot trạng thái đầy đủ, có thể dùng `max(seq)` để giữ trạng thái mới nhất và phân loại bản cũ.
- Nếu event mang delta không giao hoán, không được áp dụng sai thứ tự rồi chỉ lấy kết quả cuối.

Cùng key không bảo vệ khỏi **clock skew**, data loss trước producer, transaction ordering khác nhau hoặc ID/version thiếu.

### Tie-breaker và trùng version

Nếu có hai event `D1/seq=11` với payload khác nhau, sequence bị xung đột. Không tự chọn bản đến sau. Nếu business rule dùng `occurredAt` để phân xử, hai thời điểm bằng nhau phải có khóa phụ ổn định; vẫn cần đảm bảo lựa chọn phù hợp semantics.

## 19. Consumer group, assignment và rebalance

Một **consumer group** có thể phân chia các partition giữa nhiều consumer để đọc song song. Khi số consumer thay đổi hoặc một worker chết, partition có thể được gán lại.

~~~text
Trước rebalance:
  Worker A -> P0, P1
  Worker B -> P2

Sau Worker A lỗi:
  Worker B -> P0, P1, P2
~~~

Khi một partition chuyển owner, worker mới cần:

1. Biết **vị trí đọc đã commit** cho partition đó.
2. Khôi phục **state theo key/window** tương ứng, nếu phép xử lý cần state.
3. Không áp dụng output của worker cũ nếu worker đó đã mất quyền sở hữu mà vẫn tiếp tục ghi.
4. Tiếp tục đọc với chính sách retry/idempotency phù hợp.
5. Đồng bộ watermark/timer/late-event state nếu engine cần.

### Zombie worker và fencing

Một worker cũ có thể tạm mất kết nối broker, bị coi là chết, nhưng vẫn tiếp tục chạy và ghi sink. Đồng thời worker mới đã nhận partition đó. Nếu hai worker cùng ghi, có nguy cơ double count hoặc đảo trạng thái.

Cần cơ chế **generation/epoch, fencing, lease hoặc transaction/conditional write** theo kiến trúc để chỉ một owner hợp lệ được commit kết quả. Một consumer group assignment không tự làm cho mọi sink bên ngoài biết worker nào còn quyền.

### Read position sau rebalance không phải read position của worker

Vị trí logic thuộc **topic/partition và consumer group/checkpoint**, không nên gắn cố định với một hostname. Khi P0 chuyển từ A sang B, `P0 nextOffset` vẫn phải được phục hồi từ checkpoint hợp lệ, không reset theo tiến độ riêng của B.

## 20. Xử lý batch và micro-batch từ một log có partition

Không phải xử lý log chỉ có dạng đọc từng event. Một batch hữu hạn có thể chốt phạm vi:

~~~text
P0: offsets [100, 200)
P1: offsets [500, 650)
P2: offsets [20, 80)
~~~

Mỗi khoảng `[start,end)` có biên phải mở. Chốt cả **topic + partition + offset range + source/log version** giúp task biết chính xác phạm vi dữ liệu phải xử lý.

### Batch manifest ví dụ

~~~json
{
  "runId": "orders-rebuild-2026-11-29-v1",
  "source": "order-events",
  "ranges": [
    {"partition": 0, "startOffset": 100, "endOffsetExclusive": 200},
    {"partition": 1, "startOffset": 500, "endOffsetExclusive": 650},
    {"partition": 2, "startOffset": 20, "endOffsetExclusive": 80}
  ],
  "policyVersion": "order-aggregation-v3",
  "status": "INPUT_RANGE_FINALIZED"
}
~~~

Đây là manifest minh họa, không phải một file được tạo trong nhiệm vụ. Nếu log đã retention/compaction một phần, khoảng offset không chứng minh rằng số **record thực tế còn đọc được** bằng `end-start`. Cần đối soát record thực đọc và chính sách lỗi khi vị trí không còn tồn tại.

### Chunk/micro-batch không phải event-time window

Một micro-batch gồm offset `[100,200)` có thể chứa event time thuộc nhiều cửa sổ; một cửa sổ `[10:00,10:05)` có thể nhận dữ liệu từ nhiều micro-batch. Vì vậy:

- **Offset range** xác định công việc đọc hữu hạn.
- **Event-time window** xác định nhóm nghiệp vụ.
- **Checkpoint** xác định tiến độ xử lý an toàn.
- **Watermark** xác định chính sách công bố/tính kết thúc theo thời gian sự kiện.

Không ghép bốn khái niệm thành một timestamp duy nhất.

## 21. Tác động đến lọc, biến đổi, join và tổng hợp

### Filter và skip

Giả sử một event không thỏa `status=PAID` và bị lọc khỏi báo cáo. Consumer vẫn cần ghi nhận **offset đã xử lý xong theo chính sách**; nếu không, restart sẽ lặp lại event đó mãi. “Bị filter” không đồng nghĩa “chưa xử lý”.

Nếu record không thể parse, phải lựa chọn:

- gửi tới dead-letter/quarantine có reason rồi commit theo chính sách;
- retry nếu lỗi tạm thời;
- hoặc fail/pause partition để không mất dữ liệu.

Không tự skip record sai rồi commit offset mà **không** giữ dấu vết nếu hợp đồng yêu cầu audit.

### FlatMap và cardinality

Một sự kiện `OrderCreated` có thể chứa 3 line items. Sau `flatMap`, 1 event nguồn tạo 3 bản ghi con. Nếu dedup theo `eventId` **sau khi tách** mà không giữ `lineId`, có thể xóa 2 dòng hàng hợp lệ. Có thể:

- dedup sự kiện cha trước khi tách;
- hoặc dùng khóa con `(source,eventId,lineId)` khi dòng con cần chống replay riêng.

Số output có thể lớn hơn input; offset không phải ID của từng dòng sau biến đổi.

### Join

Hai stream có thể được repartition theo `orderId` hoặc correlation key để join. Offset của stream A và stream B là hai không gian tiến độ độc lập. Một message của A đã đến không chứng minh message tương ứng của B đã đến, vì vậy temporal join cần state hai phía, event time, watermark/lateness và chính sách unmatched.

### Aggregation

Nếu mỗi `PaymentCompleted` được tính một lần, tổng tiền theo vùng có thể được cập nhật từ event duy nhất. Nếu consumer đọc lại cùng event ID và cộng lần nữa, doanh thu bị nhân. Cần event dedup hoặc sink có khả năng ghi partial result idempotent. Nếu bản ghi là **UPSERT cập nhật amount 100 → 150**, không được cộng thêm 150 vào tổng đang có 100 mà không retract/điều chỉnh phần đóng góp cũ.

## 22. Partition ordering, key skew và giới hạn tài nguyên

Dùng `orderId` làm key có thể phân phối tương đối đều nếu có rất nhiều order khác nhau. Nhưng nếu một vài order hoặc customer nhận hàng trăm nghìn event mỗi giây, partition chứa chúng có thể thành **hot partition**:

~~~text
P0:  1.000 events/s
P1:  1.200 events/s
P2: 70.000 events/s  <-- hot key/partition
P3:  1.100 events/s
~~~

Đây là dữ liệu minh họa. Tăng số consumer lên gấp đôi **không nhất thiết** giúp P2 nếu một partition tại một thời điểm chỉ có một owner trong group và các event cùng key cần xử lý tuần tự.

Các hướng thiết kế:

| Giải pháp | Lợi ích | Điều kiện/đánh đổi |
|---|---|---|
| Chọn key đúng grain hơn | Bớt tập trung tải nếu business scope cho phép | Không làm hỏng ordering của thực thể |
| Tăng số partition có kế hoạch | Nhiều đơn vị song song hơn | Repartition/state migration, key mapping thay đổi |
| Local pre-aggregation | Giảm network/downstream load | Chỉ đúng với phép tổng hợp kết hợp được |
| Tách hot key thành subkey | Tăng song song hóa | Phải merge lại và giữ semantics nếu cần ordering |
| State store/index hiệu quả | Giảm I/O mỗi event | Tốn storage và chi phí checkpoint |
| Backpressure và bounded queue | Giữ RAM không tăng vô hạn | Tăng latency, cần theo dõi lag |
| Tăng sink throughput | Giảm bottleneck ghi | Không giải quyết trực tiếp hot key nếu logic xử lý tuần tự |

**Không dùng event ID ngẫu nhiên làm partition key chỉ để tăng phân phối** nếu pipeline cần state/ordering theo orderId. Làm như vậy có thể khiến sự kiện cùng đơn phân tán ngẫu nhiên, phải shuffle lại hoặc phát sinh lỗi trạng thái.

### Retention và consumer lag

Nếu consumer tụt lại quá lâu, broker có thể xóa dữ liệu cũ theo retention trước khi worker đọc tới. Một offset checkpoint còn tồn tại trong metadata **không chứng minh** record tại vị trí đó vẫn có thể đọc được. Cần phát hiện out-of-range/expired position, dừng hoặc resnapshot/backfill theo quy trình, **không tự reset sang latest và báo thành công**.

## 23. Checkpoint an toàn trong hệ phân tán

Một sơ đồ xử lý có trạng thái:

~~~mermaid
flowchart TD
    A[Broker: topic + partition + offset] --> B[Consumer đọc và validate]
    B -->|Sai schema| Q[Quarantine/retry theo policy]
    B -->|Hợp lệ| C[Dedup theo event ID]
    C -->|Trùng giống hệt| D[Acknowledge no-op]
    C -->|Conflict| X[Quarantine conflict]
    C -->|Sự kiện mới| E[Transform / join / aggregate]
    E --> F[Prepare và commit sink]
    D --> G[Checkpoint source position và state]
    F --> G
    Q --> G
    X --> G
    G --> H[Tiếp tục đọc offset tiếp theo]
~~~

Sơ đồ thể hiện logic, **không** biểu diễn một transaction tự động. Nếu quarantine hoặc conflict output bắt buộc bền vững, việc xác nhận offset cũng phải đợi nhánh đó commit an toàn. Với sink/state độc lập, cần transaction/conditional write/idempotency và phương án recovery.

### Thứ tự ưu tiên khi thiết kế

1. Xác định event identity và handling trùng/xung đột.
2. Chọn partition key đúng với state/ordering nghiệp vụ.
3. Xác định nguồn và phạm vi vị trí đọc: topic/partition/offset, LSN, sequence hoặc cursor token.
4. Thiết kế commit an toàn cho **state + sink + checkpoint**.
5. Thiết kế timeout, retry, backoff, dead-letter và lỗi nguồn.
6. Kiểm tra rebalance/zombie worker, data retention và replay.
7. Đối soát trạng thái cuối, không chỉ quan sát “consumer lag = 0”.

## 24. Offset của log và cursor của CDC/DB không hoàn toàn giống nhau

Không phải mọi event stream đều dùng thuật ngữ offset như log broker. Một nguồn CDC có thể dùng **log sequence number**, transaction position, binlog coordinate hoặc resume token. Một API có thể dùng cursor phân trang hoặc watermark theo source.

| Nguồn | Khái niệm tiến độ | Phạm vi thứ tự |
|---|---|---|
| Partitioned append log | `(topic,partition,offset)` | Trong partition |
| Database transaction log/CDC | Log position, transaction ID, LSN... | Theo cơ chế DB và connector |
| Outbox table | Record/event ID, change position, relay checkpoint | Phải hiểu transaction/commit order |
| API có pagination | Cursor token hoặc cặp khóa `(updatedAt,id)` | Theo hợp đồng API/snapshot |
| File batch | File version + byte/record range | Theo snapshot bất biến |

Một trường `updated_at` của bản ghi đang tồn tại **không phải** một change-log position đáng tin mặc định. Nhiều bản ghi có thể trùng timestamp, transaction commit muộn với timestamp cũ và DELETE làm hàng biến mất. Nếu cần mọi INSERT/UPDATE/DELETE, có thể phải dùng CDC hoặc outbox có thiết kế commit phù hợp.

Ngược lại, đọc CDC đúng vị trí không tự quyết định **event time** của giao dịch. Vị trí commit được dùng cho tiếp tục đọc; event time vẫn được dùng cho cửa sổ và luật nghiệp vụ.

### Đọc từ replica hoặc nguồn đã compaction

Nếu consumer đọc từ replica, nó phải biết replica đã phát được tới vị trí an toàn nào và xử lý lag; không checkpoint “vượt” dữ liệu mà nguồn đọc chưa hiện có. Với compacted log, một số offset cũ có thể không còn record; để dựng state hiện tại cần hiểu snapshot, tombstone, compaction horizon và cơ chế khởi tạo trạng thái.

## 25. Schema evolution và thay đổi partition key

Một schema mới có thể thêm `tenantId` vào khóa hoặc đổi kiểu `orderId` từ số sang chuỗi. Nếu producer cũ key theo `orderId` còn producer mới key theo `(tenantId,orderId)`:

- sự kiện cùng thực thể có thể vào partition khác;
- state của owner cũ có thể không được chuyển;
- dedup có thể dùng hai dạng khóa, bỏ lọt duplicate hoặc ghép nhầm;
- downstream join có thể xử lý thiếu tenant;
- các checkpoint cũ có thể không tương thích với format state mới.

Một kế hoạch migration cần định nghĩa:

1. Phiên bản envelope/schema và serialization của partition key.
2. Quy tắc chuyển dữ liệu và namespace cũ → mới.
3. Cách build lại hoặc chuyển state, kể cả dedup và window state.
4. Cách tránh hai version producer cùng phát dữ liệu không nhất quán.
5. Phạm vi backfill/replay và idempotent result key.
6. Kiểm thử cả **ordering theo entity** và **state consistency**, không chỉ parse schema thành công.

Thay partition key là một thay đổi kiến trúc trong hệ streaming có state, không phải chỉ là đổi tên field.

## 26. Kiểm thử từng loại định danh và vị trí

| Tình huống | Đầu vào/thao tác | Kỳ vọng |
|---|---|---|
| Hai message cùng event ID, cùng payload | E-100 ở offset 0 và 1 | Áp dụng một lần, offset sau vẫn tiến |
| Hai message cùng event ID, khác payload | E-100 amount 100 rồi 999 | Conflict, không bỏ im lặng |
| Hai event khác ID, cùng entity | E-100 và E-102 cùng O-10 | Giữ cả hai event |
| Hai source dùng cùng event ID thô | A/E-1 và B/E-1 | Tách namespace nếu ID chỉ duy nhất trong source |
| Thiếu event ID | `eventId=null` | Quarantine/validate; không dedup mọi null thành một |
| Sai partition key | Thiếu tenant/order | Validation hoặc routing policy rõ |
| Composite key va chạm | `a|b` + `c` và `a` + `b|c` | Encoding canonical không va chạm |
| Cùng key, cùng partition config | Nhiều event cùng order | Cùng partition theo partitioner đã chốt |
| Tăng số partition | P=3 thành P=4 | Phát hiện mapping thay đổi, state migration |
| Hai partition có cùng offset | P0/10 và P1/10 | Hai vị trí khác nhau |
| Checkpoint vector | P0 next=10, P1 next=30 | Khôi phục độc lập, không lấy max |
| Checkpoint next vs last | Commit last=9 hay next=10 | Restore đúng protocol, không lệch 1 |
| Broker có offset gaps | Sau offset 3 nhận offset 7 | Không tự coi offset 4–6 là record bị mất |
| Cùng event ID qua hai topic | Replay/backfill | Dedup scope rõ, không phụ thuộc offset |
| Producer retry | ACK thất lạc | Event ID ổn định, idempotence theo cấu hình |
| Consumer crash sau sink | Sink ghi xong, offset chưa commit | Replay không nhân kết quả |
| Consumer crash trước sink | Offset bị commit sớm | Test phát hiện mất output |
| Filtered event | Bản ghi không phù hợp nghiệp vụ | Vẫn acknowledge sau handling đúng |
| Quarantine lỗi | Sai schema và DLQ lỗi | Không commit an toàn trước side output cần thiết |
| Rebalance giữa hai worker | P0 chuyển owner | Restore offset/state, fencing |
| Worker zombie | Worker cũ ghi sau mất quyền | Không có hai owner commit cùng state |
| Offset vượt retention | Resume tại offset đã hết hạn | Báo lỗi, resnapshot/backfill theo policy |
| Event time out-of-order | 10:05 tới trước 10:02 | Window theo event time, late handling đúng |
| Cập nhật entity theo version | v3 tới trước v2 | Không ghi đè latest state bằng v2 |
| Delta event có gaps | Nhận v3, thiếu v2 | Không chỉ lấy max version rồi cho hoàn tất |
| Một event tách nhiều child | 1 event có 3 line items | Không dedup mất hai child cùng parent |
| Hot key | Một order/customer nhiều event | Giữ correctness và đo bottleneck |
| Sink aggregation | Replay PaymentCompleted | Không cộng tiền hai lần |
| CDC DELETE | Event xóa có tombstone | State/sink thu hồi dữ liệu phù hợp |

### Kiểm tra bất biến đầu-cuối

Với nguồn có phạm vi đã chốt, mỗi record hợp lệ được phân loại đúng một nhánh:

~~~text
inputRecords
  = newlyAcceptedEvents
  + identicalReplays
  + conflictingReplays
  + invalidRecords

newlyAcceptedEvents = số event key lần đầu trong dedup horizon
~~~

Nếu nguồn có retry qua nhiều run, các con số trên chỉ đúng **trong phạm vi state dedup và snapshot/retention đã định nghĩa**. Cần thống kê riêng số message được đọc và số event nghiệp vụ duy nhất.

Với một consumer group và các partition đã gán, checkpoint phải mô tả **tiến độ an toàn của từng partition**, không chứa vị trí chưa commit. Sau restore/replay, kiểm chứng **trạng thái sink/aggregate cuối** tương đương kết quả tham chiếu từ một bản dữ liệu dedup đúng và cùng policy.

## 27. Metric, tracing và đối soát thực tế

| Metric | Câu hỏi vận hành |
|---|---|
| `stream_records_received_total` | Đã nhận bao nhiêu message vật lý? |
| `stream_events_accepted_total` | Có bao nhiêu event logic mới được chấp nhận? |
| `stream_duplicate_events_total` | Có bao nhiêu bản phát lại giống hệt? |
| `stream_event_id_conflicts_total` | Có bao nhiêu khóa event chứa payload mâu thuẫn? |
| `stream_invalid_event_ids_total` | ID thiếu/sai định dạng tăng hay không? |
| `stream_invalid_partition_keys_total` | Bao nhiêu event không có routing key hợp lệ? |
| `consumer_lag_records` | Consumer chậm bao nhiêu so với nguồn, theo partition? |
| `consumer_commit_lag_records` | Fetch đã vượt commit an toàn bao xa? |
| `checkpoint_age_seconds` | Lần checkpoint an toàn cuối cách đây bao lâu? |
| `checkpoint_failures_total` | Có lỗi commit tiến độ không? |
| `partition_records_per_second` | Partition nào nóng? |
| `partition_state_bytes` | State theo partition lớn tới đâu? |
| `rebalances_total` | Ownership thay đổi nhiều không? |
| `replay_records_total` | Mức độ đọc lại sau restart/failover |
| `watermark_lag_seconds` | Event time tiến độ có chậm không? |
| `late_events_total` | Bao nhiêu event vượt mức trễ cho phép? |
| `sink_idempotency_conflicts_total` | Sink phát hiện write trùng/xung đột? |
| `source_position_expired_total` | Có checkpoint ngoài retention? |

Cần hiểu số đo **lag** của broker có thể tính theo offset và không luôn bằng số record thực còn đọc được khi có lỗ do compaction hoặc các lớp record bị lọc. Đo lag cùng throughput và thời gian thực tế để đánh giá backlog.

Không đặt `eventId`, `orderId`, `tenantId` giá trị cụ thể vào metric labels vì số tổ hợp quá lớn. Khi cần truy vết, log/trace có kiểm soát có thể mang `eventId`, partition, offset, source, chunk/run ID, version và reason code, đồng thời tuân thủ quy tắc bảo mật/PII.

### Dữ liệu nhạy cảm và ID

Một event ID hoặc order ID có thể được dùng để tra cứu dữ liệu khách hàng. Việc log công khai ID cũng có rủi ro; chỉ ghi thông tin tối thiểu, giới hạn quyền truy cập và retention, cân nhắc tokenization khi cần. Partition key không nên chứa trực tiếp dữ liệu bí mật chỉ để dễ phân nhóm.

## 28. Những sai lầm phổ biến

1. **Dùng offset làm event ID.** Retry/publish lại có offset mới nhưng vẫn là cùng sự kiện.
2. **Dùng orderId làm event ID.** Xóa mất các cập nhật hợp lệ của cùng đơn.
3. **Tạo UUID mới mỗi lần producer retry.** Phá khả năng nhận diện bản gửi lại.
4. **Dùng correlationId như event key duy nhất.** Một yêu cầu có nhiều event.
5. **Không đặt namespace cho ID chỉ duy nhất cục bộ.** Gộp sai dữ liệu từ nhiều nguồn/tenant.
6. **Partition theo eventId khi cần state theo entity.** Sự kiện cùng đơn bị tách sang nhiều worker.
7. **Coi partition key giống idempotency key.** Hai mục tiêu khác nhau.
8. **Cho rằng cùng key tự bảo đảm thứ tự nghiệp vụ tuyệt đối.** Multi-producer, replay và đổi partition có thể phá giả định.
9. **So offset giữa hai partition.** Hai số không chung một hệ tọa độ.
10. **Lưu một offset lớn nhất cho cả topic.** Mất tiến độ riêng của partition khác.
11. **Nhầm next offset với last processed offset.** Dễ bỏ hoặc đọc lặp một record ở biên.
12. **Checkpoint fetched offset trước khi sink an toàn.** Gây mất dữ liệu khi crash.
13. **Không idempotent khi đọc lại sau sink commit.** Gây double count.
14. **Không ghi offset của message đã lọc/quarantine hợp lệ.** Consumer đọc lặp vô hạn.
15. **Không phát hiện cùng event ID nhưng payload xung đột.** Lỗi nguồn bị che giấu.
16. **Dùng Set trong RAM và tuyên bố exactly-once.** Crash/rebalance làm mất state.
17. **Cho rằng offset liên tục sau log compaction.** Có thể hiểu nhầm lỗ offset là mất event.
18. **Dùng offset làm event time.** Sai window và temporal join.
19. **Dùng watermark thay checkpoint.** Không biết sink đã commit an toàn tới đâu.
20. **Tăng partition không có kế hoạch chuyển state/ordering.** Key có thể chuyển owner.
21. **Không fencing zombie worker khi rebalance.** Hai owner cùng ghi.
22. **Đặt TTL dedup ngắn hơn replay horizon mà không công bố.** Replay cũ lọt qua như sự kiện mới.
23. **Dùng broker idempotence để suy ra sink ngoài cũng exactly-once.** Sai phạm vi bảo đảm.
24. **Chỉ quan sát consumer lag=0 rồi tuyên bố số liệu đúng.** Vẫn có thể sai join, dedup, checkpoint hoặc aggregate.

## 29. Checklist thiết kế luồng sự kiện

- [ ] Đã phân biệt event ID, entity ID, correlation ID, idempotency key và partition key theo ý nghĩa nghiệp vụ.
- [ ] Event ID ổn định qua retry, có namespace/độ duy nhất được mô tả và xử lý trường hợp ID thiếu/xung đột.
- [ ] Khóa phân vùng chọn theo state, ordering và grain; composite key có encoding canonical, chứa tenant khi cần.
- [ ] Đã kiểm tra producer/serializer/partitioner và kế hoạch khi số partition hoặc schema đổi.
- [ ] Không suy từ cùng key rằng mọi event nằm đúng thứ tự nghiệp vụ; có version/sequence/tie-breaker khi cần.
- [ ] Read position lưu theo topic/partition/group hoặc cursor scope đúng nguồn, phân biệt next offset và last processed.
- [ ] Không so offset xuyên partition hoặc dùng offset làm timestamp.
- [ ] Có quy trình xử lý offset gap, retention/compaction, lag và position không còn hợp lệ.
- [ ] Phân biệt fetched, processed và committed progress; checkpoint không vượt output/state đã xử lý an toàn.
- [ ] Khi retry, sink có khóa idempotent, transaction/commit protocol hoặc cơ chế khác phù hợp mức bảo đảm.
- [ ] Dedup state có retention/horizon phù hợp với source replay, checkpoint và yêu cầu kiểm toán.
- [ ] Với processing stateful, có khôi phục state/watermark/timer khi rebalance và fencing worker mất ownership.
- [ ] Với event time, có watermark, allowed lateness, TTL, version và sửa/retraction output đúng hợp đồng.
- [ ] Với batch/micro-batch, phạm vi offset nửa mở, snapshot/log version và checkpoint độc lập theo partition.
- [ ] Với join/aggregate/flatMap, hiểu cardinality và không loại hoặc nhân dữ liệu vì dùng sai loại ID.
- [ ] Có bài thử duplicate, conflict, gap, crash hai thời điểm, cross-partition, rebalance, late event và expired position.
- [ ] Có đối soát count vật lý với số event logic, metric lag/state/sink và audit có kiểm soát.

**Ghi nhớ:** **Event ID** trả lời *“đây có phải cùng một sự kiện không?”*; **partition key** trả lời *“sự kiện này thuộc luồng xử lý/state/ordering nào?”*; **read position** trả lời *“consumer đã đọc và commit an toàn tới đâu trong log?”*. Ba khái niệm liên quan nhưng **không thể thay thế nhau**. Trong **DATA_PROCESSING**, một pipeline event stream đáng tin cậy phải giữ nguyên danh tính nghiệp vụ, tuyến phân vùng nhất quán, tiến độ đọc theo từng partition, trạng thái checkpoint và cơ chế ghi idempotent để việc lọc, biến đổi, join và tổng hợp vẫn đúng qua retry, batch, streaming và xử lý phân tán.
