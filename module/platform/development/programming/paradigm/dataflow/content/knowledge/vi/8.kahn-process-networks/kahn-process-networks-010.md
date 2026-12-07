# Khi nào mô hình KPN phù hợp để suy luận chương trình

**Kahn Process Networks (KPN)** là một mô hình dataflow hữu ích khi muốn suy luận về chương trình như một mạng các tiến trình xác định trao đổi chuỗi dữ liệu qua kênh FIFO. Mô hình quy định thao tác đọc sẽ chờ nếu kênh chưa có token, còn ghi không phải chờ consumer vì kênh lý thuyết có sức chứa không giới hạn. Nhờ các giả định này, ta có thể phân tích luồng dữ liệu và tính xác định của kết quả mà không cần biết chính xác scheduler đã xen kẽ các tiến trình ra sao.

KPN đặc biệt phù hợp khi câu hỏi chính là **“với cùng dữ liệu đầu vào, mạng tạo ra chuỗi đầu ra nào?”** và khi mỗi tiến trình có thể được mô tả bằng một phép biến đổi xác định trên các chuỗi token. Mô hình kém phù hợp hơn nếu yêu cầu cốt lõi phụ thuộc vào thời gian thực, giới hạn bộ nhớ, chọn kênh đang sẵn sàng, arbitration không xác định hoặc backpressure do queue hữu hạn. Khi đó, KPN vẫn có thể giúp mô tả phần tính toán chức năng, nhưng cần một mô hình vận hành bổ sung.

Bài này thuộc chương **Mạng tiến trình Kahn** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là tiêu chí chọn KPN để thiết kế và suy luận, những điều KPN cho phép kết luận, những điều nó không bảo đảm, và cách đối chiếu với các cách hiện thực như `CompletableFuture` hoặc Reactive Streams.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu các giả định cốt lõi cần đúng trước khi dùng KPN để suy luận một mạng dataflow.
2. Giải thích vì sao lịch thực thi khác nhau có thể tạo cùng chuỗi đầu ra trong một mạng KPN xác định.
3. Phân biệt **tính xác định**, **khả năng tiến triển**, **kết thúc** và **hiệu năng**.
4. Chọn KPN cho các pipeline biến đổi dữ liệu phù hợp và nhận ra các yêu cầu nằm ngoài phạm vi mô hình.
5. Chuyển lựa chọn phụ thuộc thời gian thành dữ liệu điều khiển tường minh khi muốn giữ cách suy luận xác định.
6. Đánh giá khoảng cách giữa KPN lý thuyết với queue hữu hạn, `CompletableFuture` và Reactive Streams.

## 1. KPN mô tả điều gì?

Một mạng KPN gồm các **process** xác định và các **channel FIFO** một chiều. Mỗi process đọc token theo trình tự chương trình, thực hiện phép tính rồi ghi token lên các channel đầu ra. Trong mô hình cơ bản:

- `read(channel)` lấy token đầu tiên nếu có; nếu channel rỗng, process chờ.
- `write(channel, token)` nối token vào cuối channel và không chờ reader hay sức chứa.
- Channel giữ thứ tự FIFO và có dung lượng không giới hạn về mặt lý thuyết.
- Process là xác định: cùng các chuỗi đầu vào đã đọc thì hành vi tính toán và chuỗi đầu ra giống nhau.
- Process không chọn tùy ý một input chỉ vì channel đó đang có token; thứ tự đọc thuộc logic chương trình.

```mermaid
flowchart LR
    S["Source: chuỗi Reading"] --> A["Normalize"]
    A -->|"Reading chuẩn hóa"| B["Validate và lọc"]
    B -->|"Reading hợp lệ"| C["Tính thống kê"]
    C --> D["Sink: báo cáo"]
```

Ví dụ này mô tả một pipeline telemetry: nguồn tạo các mẫu đo, `Normalize` đổi đơn vị và chuẩn hóa timestamp, `Validate` loại mẫu sai, `Tính thống kê` cập nhật kết quả và `Sink` xuất báo cáo. Nếu mỗi process có quy tắc rõ ràng và không phụ thuộc vào thời điểm scheduler chạy, KPN giúp ta lần theo chuỗi token qua từng channel.

### Những điều KPN trừu tượng hóa

KPN không cố gắng mô tả mọi chi tiết của máy tính. Mô hình không đặt giới hạn RAM cho channel, không định nghĩa độ trễ mạng, không quy định số thread hay CPU, và không cam kết một process được scheduler cấp thời gian trong bao lâu. Nó cũng không tự định nghĩa timeout, retry, persistence hoặc cách xử lý lỗi của một dịch vụ bên ngoài.

Điều này có lợi khi muốn tách **ngữ nghĩa dữ liệu** khỏi chi tiết triển khai. Nhưng nếu câu hỏi thiết kế chính là “hệ thống có giữ được dưới 2 GB RAM không?” hoặc “mỗi request phải hoàn tất trong 50 ms không?”, chỉ dùng KPN là chưa đủ.

## 2. Vì sao KPN cho phép suy luận về tính xác định?

Giả sử một process `P` nhận chuỗi token `x1, x2, x3, ...` và áp dụng phép biến đổi xác định `f`. Nếu `f(x) = x * x`, process sẽ tạo chuỗi `1, 4, 9, ...` khi nhận `1, 2, 3, ...`. Thời điểm từng token xuất hiện có thể khác nhau, nhưng thứ tự và giá trị của chúng được quyết định bởi dữ liệu đầu vào cùng quy tắc process.

Với nhiều process nối qua channel FIFO, thứ tự thực thi xen kẽ có thể khác:

```text
Lịch A:
  Source: write(2), write(3)
  Square: read(2), write(4), read(3), write(9)
  Sink:   read(4), read(9)

Lịch B:
  Square: read() -> chờ
  Sink:   read() -> chờ
  Source: write(2), write(3)
  Square: read(2), write(4), read(3), write(9)
  Sink:   read(4), read(9)
```

Hai lịch có thời điểm chờ và chạy khác nhau nhưng cùng tạo chuỗi đầu ra `[4, 9]`. Điều kiện quan trọng là các process vẫn xác định, channel vẫn FIFO và lịch chạy cho các process cơ hội tiếp tục khi chúng có thể chạy (*fair scheduling*).

### Trực giác hình thức: thứ tự tiền tố

Có thể xem một channel là một chuỗi token. Khi chưa biết toàn bộ chuỗi, ta vẫn biết các **tiền tố hữu hạn** đã được ghi, ví dụ `[]`, `[2]`, `[2, 3]`. Một chuỗi chứa nhiều thông tin hơn chuỗi khác nếu nó mở rộng tiền tố đã biết.

Với thứ tự tiền tố này, một process xác định được mô hình hóa như một hàm từ các chuỗi đầu vào sang các chuỗi đầu ra. Hàm phù hợp với ngữ nghĩa Kahn có tính **đơn điệu**: biết thêm dữ liệu đầu vào không làm phủ nhận kết quả đã xác định từ tiền tố trước; và tính **liên tục**: mỗi phần hữu hạn của đầu ra có thể được xác định từ một lượng thông tin đầu vào hữu hạn.

Các process được nối lại thành hệ phương trình trên chuỗi. Theo điều kiện hình thức của mô hình, mạng có một nghiệm điểm bất động nhỏ nhất (*least fixed point*). Đây là cơ sở toán học của kết luận rằng **chuỗi dữ liệu đầu ra được xác định bởi mạng**, chứ không phải bởi lịch xen kẽ của scheduler.

Không cần tự chứng minh fixed point cho mỗi pipeline thông thường. Tuy nhiên, trực giác về tiền tố giúp review một process: nó có phát kết quả dựa trên dữ liệu đã biết hay dựa vào giả định rằng “sẽ không còn dữ liệu tốt hơn đến sau”? Một phép sort toàn cục là ví dụ cần biết EOS trước khi chốt thứ tự; một phép `map` từng token có thể phát kết quả ngay khi nhận token.

## 3. Tính xác định không đồng nghĩa với tiến triển hay kết thúc

Đây là phân biệt quan trọng nhất khi dùng KPN để suy luận.

| Thuộc tính | Câu hỏi | KPN có tự bảo đảm không? |
| --- | --- | --- |
| **Determinism** (tính xác định) | Cùng chuỗi đầu vào có tạo cùng chuỗi đầu ra không? | Có, dưới các giả định KPN và process xác định. |
| **Liveness/progress** (khả năng tiến triển) | Process có tiếp tục thực hiện bước hữu ích không? | Không phải mọi mạng đều tiến triển; chu trình có thể deadlock. Cần xét cấu trúc mạng và điều kiện khởi tạo. |
| **Termination** (kết thúc) | Mọi process có dừng sau hữu hạn bước không? | Không. KPN có thể xử lý chuỗi vô hạn hoặc chờ thêm input. |
| **Performance** (hiệu năng) | Đạt throughput/latency mục tiêu không? | Không. Mô hình không quy định CPU, thread, mạng hay giới hạn buffer. |
| **Bounded memory** (bộ nhớ hữu hạn) | Số token chờ có luôn bị chặn không? | Không. Channel lý thuyết không giới hạn. |

Một mạng có thể **xác định nhưng deadlock**. Ví dụ hai process đều bắt đầu bằng `read()` trên channel do process kia ghi, trong khi cả hai channel ban đầu rỗng. Kết quả “không có token đầu ra nào” vẫn có thể được xác định, dù chương trình không tiến triển.

Một mạng cũng có thể xác định và chạy mãi vì nguồn là vô hạn. Đó không phải lỗi nếu yêu cầu là xử lý telemetry liên tục. Ngược lại, nếu yêu cầu là tạo báo cáo cuối cùng cho một file hữu hạn, cần có điều kiện kết thúc và cách truyền EOS phù hợp trong hiện thực.

### Fairness của scheduler

Tính xác định nói về chuỗi dữ liệu mà mạng quy định. Để một hiện thực thực sự tạo ra các token đó, scheduler cần không bỏ đói vô hạn một process có thể chạy. Nếu `Source` liên tục được chạy còn `Transform` không bao giờ được cấp CPU, output có thể không xuất hiện dù mạng không có deadlock theo logic dữ liệu.

Vì vậy, khi suy luận:

- Dùng KPN để hỏi **output đúng là gì** và **các phụ thuộc dữ liệu ra sao**.
- Phân tích deadlock và fairness để hỏi **có thể tiến triển không**.
- Dùng mô hình tài nguyên/lập lịch bổ sung để hỏi **tiến triển nhanh đến đâu**.

## 4. Khi nào KPN là mô hình phù hợp?

KPN phù hợp nhất khi dữ liệu đi qua các process theo một trình tự xác định, mỗi process có thể mô tả như một phép biến đổi trên chuỗi đầu vào và việc đọc chờ dữ liệu là cách chờ mong muốn.

| Loại bài toán | Mức phù hợp | Lý do |
| --- | --- | --- |
| ETL: parse, normalize, validate, enrich, write | **Rất phù hợp** | Mỗi stage biến đổi chuỗi record; có thể suy luận schema và output từng bước. |
| Xử lý tín hiệu theo thứ tự mẫu | **Rất phù hợp** | Process đọc mẫu FIFO, cập nhật trạng thái xác định và phát kết quả. |
| Pipeline compiler: lexer → parser → optimizer → codegen | **Phù hợp** | Các giai đoạn truyền token/IR theo hợp đồng xác định. |
| Xử lý log/event có thứ tự đầu vào xác định | **Phù hợp** | Có thể mô tả các bước lọc, biến đổi và tổng hợp; cần quy ước EOS nếu cần kết quả cuối. |
| Tạo nhiều nhánh kết quả từ cùng một nguồn | **Phù hợp nếu fan-out được mô hình hóa rõ** | Có thể nhân bản dữ liệu sang các channel riêng và giữ mỗi process xác định. |
| Tác vụ cần chọn bất kỳ input nào đang sẵn sàng | **Không phù hợp trực tiếp** | Quyết định dựa trên thời điểm sẵn sàng đưa nondeterminism vào logic. |
| Request-response có deadline nghiêm ngặt | **Chỉ phù hợp cho phần dữ liệu** | KPN không mô tả deadline, timeout hay ngân sách độ trễ. |
| Pipeline có giới hạn RAM/queue là yêu cầu chính | **Chưa đủ** | KPN giả định channel không giới hạn; phải thêm mô hình capacity/backpressure. |
| Điều phối dựa vào trạng thái bên ngoài thay đổi bất kỳ lúc nào | **Không phù hợp nếu không mô hình hóa trạng thái thành input** | Process không còn là hàm xác định chỉ từ chuỗi token đã đọc. |

### Ví dụ phù hợp: pipeline chuẩn hóa telemetry

Giả sử nguồn cung cấp các mẫu cảm biến theo thứ tự:

```text
RawReading(sensor="S1", value=250, unit="cm")
RawReading(sensor="S1", value=2.7, unit="m")
RawReading(sensor="S2", value=-1, unit="m")
```

Các process có thể được định nghĩa:

1. `Normalize`: chuyển tất cả giá trị về mét, giữ `sensorId` và timestamp.
2. `Validate`: chỉ phát mẫu có giá trị trong miền cho phép.
3. `Aggregate`: cập nhật tổng, số mẫu và trung bình theo sensor.
4. `Sink`: xuất các bản ghi tổng hợp.

Với cùng chuỗi `RawReading`, các process xác định tạo cùng chuỗi mẫu chuẩn hóa, mẫu bị loại và kết quả tổng hợp. Ta có thể review từng stage bằng hợp đồng đầu vào/đầu ra mà không cần biết `Normalize` và `Validate` chạy trên hai thread hay hai máy.

```mermaid
flowchart LR
    R["RawReading stream"] --> N["Normalize: cm/m → m"]
    N --> V["Validate range"]
    V -->|"valid readings"| A["Aggregate by sensor"]
    V -->|"invalid readings"| Q["Rejected stream"]
    A --> O["Metrics/report sink"]
    Q --> D["Quarantine sink"]
```

Trong thiết kế này, việc chia nhánh `valid` và `invalid` dựa trên chính giá trị của token. Nếu mỗi record được đánh giá bằng cùng một quy tắc và không dựa vào thời điểm thread chạy, nhánh dữ liệu vẫn có thể được suy luận theo KPN.

## 5. Khi nào KPN không phù hợp trực tiếp?

### Cần chọn “kênh nào có dữ liệu trước”

Giả sử một process có hai channel `urgent` và `normal`, và yêu cầu là đọc token từ channel nào đến trước. Nếu process dùng một lệnh `select` chọn channel đang sẵn sàng, kết quả phụ thuộc lịch đến và trạng thái runtime. Cùng các chuỗi token đầu vào nhưng thời điểm đến khác nhau có thể làm thứ tự xử lý thay đổi.

KPN cơ bản không có phép chọn tùy ý này. Process phải đọc theo trình tự xác định, ví dụ đọc `urgent` rồi `normal`; khi `urgent` rỗng, nó chờ ở đó dù `normal` có dữ liệu. Nếu nghiệp vụ thực sự cần ưu tiên theo thời gian đến, cần một mô hình có arbitration/selection rõ ràng.

### Cần deadline hoặc hành vi theo đồng hồ

Process quyết định “nếu không có token trong 100 ms thì phát cảnh báo” đang phụ thuộc vào thời gian. KPN thuần không tự cung cấp timer hoặc deadline. Có thể đưa tick/timer event thành **một input stream tường minh**, khi đó process xử lý token thời gian như dữ liệu. Nhưng cam kết “100 ms theo đồng hồ thực” vẫn cần mô hình thời gian thực và scheduler bên ngoài.

### Cần giới hạn bộ nhớ và điều tiết tốc độ

Nếu producer có thể tạo 1 triệu token/giây trong khi consumer chỉ xử lý 100 nghìn token/giây, kênh không giới hạn trong mô hình sẽ tích lũy backlog. KPN giúp nhận diện quan hệ producer-consumer nhưng không chứng minh RAM hữu hạn. Khi capacity, `request(n)`, drop hoặc backpressure là yêu cầu trọng tâm, cần mô hình bounded buffer/streaming bổ sung.

### Cần trạng thái dùng chung hoặc lựa chọn ngẫu nhiên

Process đọc trực tiếp một biến global có thể bị process khác sửa, đọc đồng hồ, sinh số ngẫu nhiên hoặc truy vấn một dịch vụ có kết quả biến đổi theo thời điểm sẽ không còn xác định chỉ từ các token đã đọc. Nếu các giá trị ấy là đầu vào nghiệp vụ hợp lệ, hãy đưa chúng thành token có phiên bản/định danh rõ ràng; nếu cần mô hình hóa race hoặc arbitration, KPN không phải mô hình duy nhất cần dùng.

## 6. Giữ tính xác định bằng cách đưa quyết định thành dữ liệu

Không phải mọi quyết định điều khiển đều làm KPN mất phù hợp. Một kỹ thuật hữu ích là **biến lựa chọn thành token điều khiển tường minh**, rồi để process xác định xử lý token đó.

Ví dụ, thay vì để process tự đọc channel nào sẵn sàng, một `Router` nhận sự kiện đã được phân loại từ upstream:

```text
RouteDecision(eventId="E-101", route="URGENT")
RouteDecision(eventId="E-102", route="NORMAL")
```

Process định tuyến dựa trên `route`:

```text
route(event, decision):
    if decision.route == "URGENT":
        write(urgentOutput, event)
    else:
        write(normalOutput, event)
```

Nếu `RouteDecision` là một phần của input stream và được ghép đúng với event bằng `eventId`, hành vi của process vẫn xác định theo dữ liệu. Nguồn của quyết định có thể là một dịch vụ phân loại hoặc người dùng; điều quan trọng là quyết định đã trở thành **đầu vào được ghi nhận**, thay vì ngầm lấy từ thời điểm channel sẵn sàng.

```mermaid
flowchart LR
    E["Event stream"] --> J["Join theo eventId"]
    D["RouteDecision stream"] --> J
    J --> R{"Router xác định"}
    R -->|"URGENT"| U["Urgent channel"]
    R -->|"NORMAL"| N["Normal channel"]
```

Kỹ thuật này không giải quyết mọi bài toán thời gian. Nếu yêu cầu là “chọn event đến trước theo wall-clock”, upstream tạo `RouteDecision` vẫn phải dùng một cơ chế arbitration bên ngoài. KPN chỉ giúp suy luận phần downstream sau khi quyết định đã được cung cấp như dữ liệu.

## 7. Tính hợp thành: suy luận từng process rồi ghép lại

Một ưu điểm lớn của KPN là có thể phân tích theo từng process và channel. Với mỗi process, xác định:

- **Input streams:** process đọc những channel nào, theo thứ tự nào?
- **Output streams:** process ghi những channel nào và token có ý nghĩa gì?
- **Transformation:** cùng input token thì output token được tạo ra như thế nào?
- **State:** process có trạng thái nội bộ nào và trạng thái được cập nhật xác định ra sao?
- **Blocking points:** process có thể chờ ở lệnh đọc nào?

Ví dụ hợp đồng process `Normalize`:

| Thành phần | Hợp đồng |
| --- | --- |
| Input | `RawReading(sensorId, value, unit, eventTime)` trên `raw` |
| Output | `NormalizedReading(sensorId, meters, eventTime)` trên `normalized` |
| Quy tắc | `cm → m` bằng chia `100`; `m → m` giữ nguyên |
| Lỗi dữ liệu | Đơn vị không hỗ trợ đi ra `rejected` với mã `UNKNOWN_UNIT` |
| Tính xác định | Không đọc đồng hồ hiện tại; giữ `eventTime` từ token đầu vào |
| Thứ tự | Mỗi output tương ứng input đã đọc; thứ tự theo channel được giữ trong từng output stream |

Khi thay implementation `Normalize`, nếu nó vẫn tạo cùng chuỗi `normalized` và `rejected` cho cùng input streams, các process downstream có thể tiếp tục được suy luận theo cùng hợp đồng. Đây là ý tưởng thay thế một process bằng một subnetwork tương đương về ngữ nghĩa.

### Hợp thành không có nghĩa mọi lỗi đều bị cô lập

Nếu một process upstream không bao giờ phát token mà downstream cần, downstream có thể chờ vô hạn. Nếu một process có side effect bên ngoài, cùng chuỗi output chưa chắc đồng nghĩa side effect chỉ xảy ra một lần khi có retry. Hợp đồng stream cần nêu cả lỗi, kết thúc và tác dụng phụ nếu chúng ảnh hưởng quan sát của hệ thống.

## 8. KPN và các cách hiện thực phổ biến

KPN là **mô hình lý thuyết**, còn `CompletableFuture`, Reactive Streams và queue Java là các API/cơ chế triển khai có ngữ nghĩa riêng. Có thể dùng chúng để hiện thực một phần mạng, nhưng cần ghi rõ giả định nào được giữ và giả định nào thay đổi.

| Công cụ/cơ chế | Có thể dùng cho | Khác biệt cần lưu ý |
| --- | --- | --- |
| `CompletableFuture<T>` | Một phép tính bất đồng bộ với một kết quả; ghép các dependency | Không phải channel FIFO chứa nhiều token; completion là một giá trị/lỗi, không phải stream vô hạn. |
| Java `Flow` / Reactive Streams | Pipeline nhiều item, subscriber và publisher, truyền demand | `request(n)` và backpressure khác ghi không chặn lên channel vô hạn của KPN. |
| `BlockingQueue` | Trao đổi token giữa thread | Nếu bounded, `put()` có thể chặn khi đầy; cần phân tích lại deadlock và liveness. |
| `LinkedBlockingQueue` mặc định | Queue có capacity rất lớn cho demo producer-consumer | Vẫn có capacity hữu hạn theo API/kiểu số; không phải channel vô hạn toán học. |
| Actor framework | Process/actor độc lập gửi nhận message | Mailbox, thứ tự, retry, delivery guarantee và scheduling phụ thuộc framework. |

### Ví dụ `CompletableFuture`: một dependency, một kết quả

Với một mẫu đo đơn lẻ, có thể biểu diễn hai stage xác định bằng `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;

record RawReading(String sensorId, double valueCm) {}
record NormalizedReading(String sensorId, double valueMeters) {}

class FuturePipeline {
    static NormalizedReading normalize(RawReading raw) {
        return new NormalizedReading(raw.sensorId(), raw.valueCm() / 100.0);
    }

    static boolean valid(NormalizedReading reading) {
        return reading.valueMeters() >= 0.0;
    }

    public static void main(String[] args) {
        CompletableFuture<RawReading> source =
                CompletableFuture.completedFuture(new RawReading("S1", 250.0));

        CompletableFuture<NormalizedReading> normalized =
                source.thenApply(FuturePipeline::normalize);

        CompletableFuture<Boolean> accepted =
                normalized.thenApply(FuturePipeline::valid);

        System.out.println(accepted.join()); // true
    }
}
```

Các stage có dependency rõ ràng và cùng dữ liệu đầu vào sẽ cho cùng kết quả. Đây là một cách hiện thực **đồ thị phụ thuộc hữu hạn cho một mẫu**. Nếu nguồn phát liên tục nhiều mẫu, cần quản lý một future cho từng mẫu hoặc dùng abstraction stream. Không nên gọi một `CompletableFuture<T>` là KPN channel: nó hoàn tất một lần với một giá trị hoặc lỗi, không phải một FIFO channel chứa chuỗi token.

### Khi nào dùng `CompletableFuture`?

Nếu graph là một DAG hữu hạn, mỗi nút tạo một kết quả tương lai từ các dependency, `CompletableFuture` thường là cách biểu diễn tự nhiên. Ví dụ `parse.thenApply(normalize).thenCombine(metadata, enrich)` mô tả phụ thuộc một lần. Nhưng nếu cần truyền nhiều token liên tục giữa hai process, cần một abstraction stream/channel thay vì tạo một future cho mỗi quan hệ rồi gọi đó là KPN.

### Khi nào dùng Reactive Streams?

Khi dữ liệu là luồng nhiều phần tử và cần consumer kiểm soát demand, Reactive Streams phù hợp hơn về mặt API. Tuy nhiên, backpressure là một phần giao thức bổ sung: producer không đơn giản ghi vào channel vô hạn mà phải tôn trọng số lượng `request(n)`, các operator có thể buffer/prefetch, và cancellation có semantics riêng. Hãy mô tả rõ đây là hiện thực streaming có demand, không phải KPN lý thuyết nguyên bản.

## 9. Quy trình quyết định có nên dùng KPN

Có thể dùng checklist sau khi thiết kế một mạng dataflow:

| Câu hỏi | Nếu câu trả lời là “có” | Nếu câu trả lời là “không” |
| --- | --- | --- |
| Mỗi process có hành vi xác định từ input streams không? | Tiếp tục kiểm tra KPN. | Đưa nguồn không xác định thành input tường minh hoặc chọn mô hình khác. |
| Channel có thể được xem như FIFO không? | KPN mô tả thứ tự dữ liệu phù hợp. | Cần mô hình hóa reorder/arbitration riêng. |
| Process có thể đọc theo thứ tự cố định thay vì chọn input đang sẵn sàng không? | Phù hợp với blocking read của KPN. | Xem xét CSP, actor/select hoặc mô hình concurrency khác. |
| Queue vô hạn có thể chấp nhận ở mức suy luận chức năng không? | Có thể dùng KPN để suy luận chuỗi dữ liệu. | Bổ sung bounded-buffer/backpressure analysis. |
| Deadline/latency là thuộc tính phải chứng minh không? | Cần mô hình thời gian thực và scheduler. | KPN có thể đủ cho phần ngữ nghĩa dữ liệu. |
| Cần chứng minh mạng kết thúc/không deadlock không? | Phân tích chu trình, token khởi tạo, nguồn và thứ tự đọc. | Nếu xử lý stream vô hạn có chủ đích, xác định tiêu chí tiến triển thay cho kết thúc. |

### Bốn kết quả cần ghi trong thiết kế

1. **Ngữ nghĩa dữ liệu:** với input streams đã định nghĩa, output streams phải là gì?
2. **Điều kiện tiến triển:** process nào có thể chờ, và điều gì khiến nó tiếp tục?
3. **Giới hạn tài nguyên:** buffer có thể tăng tới đâu, queue hữu hạn có làm thay đổi tiến triển không?
4. **Yêu cầu vận hành:** cần throughput, latency, ordering, retry và cancellation ở mức nào?

Nếu chỉ trả lời câu hỏi thứ nhất, KPN có thể đủ. Nếu yêu cầu bao gồm cả bốn, KPN nên là **một lớp mô hình chức năng** trong phân tích lớn hơn.

## 10. Bài tập tự kiểm tra

**Câu 1.** Hai process xác định nối bằng FIFO channel. Scheduler chạy process A trước trong lần thứ nhất và process B trước trong lần thứ hai. Có thể kết luận chuỗi output thay đổi không?

**Đáp án:** **Không.** Với giả định KPN được giữ và lịch chạy công bằng, thay đổi interleaving ảnh hưởng thời điểm, không thay đổi chuỗi output do các process xác định và FIFO channels quy định.

**Câu 2.** Một mạng KPN có thể deadlock nhưng vẫn xác định không?

**Đáp án:** **Có.** Ví dụ hai process đều đọc channel rỗng trước khi ghi. Không có output tiếp theo, nhưng điều đó không làm kết quả trở nên phụ thuộc lịch chạy. Determinism không bảo đảm liveness.

**Câu 3.** Một process cần đọc từ channel nào có token trước để ưu tiên sự kiện khẩn. KPN cơ bản có mô tả trực tiếp yêu cầu này không?

**Đáp án:** **Không trực tiếp.** Chọn theo thời điểm sẵn sàng là một dạng arbitration/select. Có thể đưa quyết định ưu tiên thành token điều khiển đầu vào hoặc dùng mô hình có chọn kênh rõ ràng.

**Câu 4.** Producer nhanh hơn consumer. KPN có chứng minh queue sẽ luôn vừa RAM không?

**Đáp án:** **Không.** Kênh KPN lý thuyết không giới hạn, nên backlog có thể tăng không giới hạn nếu tốc độ producer lớn hơn consumer trong thời gian dài. Cần phân tích bounded buffer và backpressure riêng.

**Câu 5.** Một pipeline nhận luồng sensor vô hạn và tính trung bình cập nhật liên tục. Không có EOS dự kiến. Điều đó có khiến KPN không phù hợp không?

**Đáp án:** **Không nhất thiết.** KPN có thể mô tả luồng vô hạn và process cập nhật trạng thái xác định. Nhưng không được yêu cầu kết quả cuối cùng sau EOS nếu nguồn không có điểm kết thúc; cần định nghĩa output theo từng prefix/window hoặc checkpoint.

**Câu 6.** Có thể thay một process bằng subnetwork mà không phải sửa reasoning downstream trong trường hợp nào?

**Đáp án:** Khi subnetwork tạo cùng các output streams cho cùng input streams theo hợp đồng quan sát được, đồng thời giữ các giả định liên quan về thứ tự, kết thúc và lỗi. Đây là thay thế tương đương về ngữ nghĩa, không chỉ cùng kiểu dữ liệu.

## Ghi nhớ

- **KPN phù hợp để suy luận ngữ nghĩa luồng dữ liệu** khi process xác định, channel FIFO, đọc chặn và ghi không chặn theo giả định channel không giới hạn.
- **Tính xác định nói về chuỗi kết quả**, không nói rằng mọi process chắc chắn tiến triển, kết thúc hoặc đạt hiệu năng mục tiêu.
- **Blocking read theo thứ tự chương trình** khác với việc chọn channel đang sẵn sàng; lựa chọn theo thời điểm có thể đưa nondeterminism vào mạng.
- **KPN không chứng minh bộ nhớ hữu hạn hoặc backpressure.** Queue hữu hạn làm write có thể chặn và cần phân tích lại deadlock/liveness.
- **Quyết định bên ngoài có thể thành token điều khiển**, giúp giữ process downstream xác định theo dữ liệu đã ghi nhận.
- `CompletableFuture` phù hợp với dependency một kết quả; Reactive Streams phù hợp với stream có demand. Cả hai đều có ngữ nghĩa riêng so với KPN lý thuyết.

Khi cân nhắc KPN, hãy bắt đầu từ câu hỏi **mình muốn chứng minh điều gì**. Nếu cần chứng minh chuỗi output của một mạng process xác định, KPN là mô hình rất hữu ích. Nếu cần chứng minh deadline, giới hạn bộ nhớ, fairness hoặc phản ứng với kênh đến trước, hãy bổ sung mô hình tương ứng để kết luận không vượt quá những gì KPN thực sự bảo đảm.
