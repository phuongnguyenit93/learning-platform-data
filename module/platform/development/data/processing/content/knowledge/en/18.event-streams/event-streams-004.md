# Phân biệt thứ tự toàn cục với thứ tự theo khóa

> **Chương:** Luồng sự kiện  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Hiểu các phạm vi bảo đảm thứ tự trong event stream, chọn khóa phân vùng và quy tắc xử lý phù hợp; không nhầm thứ tự đến, thứ tự trên partition, thứ tự theo entity và thứ tự toàn cục.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **global/total order**, **per-key order**, **per-partition order**, **per-source order**, **event-time order** và **processing/arrival order**.
2. Giải thích vì sao thứ tự theo khóa thường đủ để cập nhật state của các thực thể độc lập, nhưng **không đủ** cho các bất biến xuyên nhiều khóa.
3. Nêu điều kiện để thứ tự trong một partition bảo toàn thứ tự của cùng khóa, cùng với những trường hợp routing/retry/multi-producer làm giả định đó không còn đúng.
4. Đọc đúng **partition offset**, **source log position**, **sequence theo entity** và **timestamp**, không lấy các giá trị khác phạm vi so trực tiếp.
5. Phân loại sự kiện **đến sớm, đến muộn, replay, stale, conflict, gap**, thiết kế pending buffer và điều kiện được phép tiến trạng thái.
6. Dùng **Java 17, Collections và Stream API** để mô phỏng hai khóa có các lệnh `SET`/`ADD` đến lệch thứ tự nhưng áp dụng đúng trình tự của từng khóa.
7. Liên hệ ordering với **batch, streaming và xử lý phân tán**, bao gồm cửa sổ, watermark, checkpoint, retry, backpressure và kiểm chứng kết quả.

## 1. Bài toán: hai luồng cùng đúng nhưng kết quả vẫn có thể sai

Giả sử một hệ thống lưu giá trị hiện hành của hai thiết bị `A` và `B`. Mỗi thiết bị có thể nhận hai lệnh:

- `SET(x)`: đặt giá trị hiện hành bằng `x`.
- `ADD(x)`: cộng `x` vào giá trị hiện hành; phải kiểm tra overflow và điều kiện nghiệp vụ.

Với khóa `A`, nguồn tạo:

~~~text
A v1: SET(100)
A v2: ADD(20)
A v3: SET(80)
A v4: ADD(10)
~~~

Kết quả **đúng theo thứ tự A**:

~~~text
v1 → 100
v2 → 120
v3 → 80
v4 → 90
~~~

Nếu áp dụng `A v3` **trước** `A v2`, kết quả có thể thành `100 → 80 → 100` thay vì `100 → 120 → 80`. Với lệnh `SET`, thay đổi thứ tự là thay đổi ngữ nghĩa.

Trong khi đó `B` có chuỗi độc lập:

~~~text
B v1: SET(50)
B v2: ADD(15)
B v3: SET(70)
~~~

Không có yêu cầu nghiệp vụ nào buộc `A v2` phải xảy ra trước hoặc sau `B v2`, **nếu hai thiết bị thực sự độc lập**. Ta chỉ cần bảo đảm từng khóa được xử lý theo chuỗi riêng.

**Vấn đề chính:** Hệ thống phải xác định **thứ tự của cái gì** và **trong phạm vi nào** trước khi quyết định cần một hàng đợi toàn cục, một partition theo khóa hay bộ đệm chờ phiên bản.

### 1.1. Vì sao vấn đề thuộc DATA_PROCESSING?

Một luồng sự kiện thường đi qua:

~~~mermaid
flowchart LR
    A["Nguồn sự kiện"] --> B["Decode / normalize"]
    B --> C["Validate + dedup"]
    C --> D["Route theo key"]
    D --> E["Kiểm soát thứ tự / gap"]
    E --> F["Keyed state"]
    F --> G["Join / group / aggregate"]
    G --> H["Sink + checkpoint"]
    C -->|Invalid| Q["Quarantine"]
~~~

Các phép xử lý **không trạng thái** như chuẩn hóa chuỗi có thể chạy song song độc lập hơn. Ngược lại, cập nhật trạng thái theo sự kiện hoặc tính tổng theo cửa sổ dễ sai khi **đếm trùng, áp dụng sai thứ tự hoặc thiếu bản ghi**.

## 2. Sáu khái niệm thứ tự dễ bị đồng nhất

| Khái niệm | Phạm vi | Điều được bảo đảm nếu thiết kế nguồn/engine đúng | Không suy ra được |
| --- | --- | --- | --- |
| **Thứ tự toàn cục (global total order)** | Mọi sự kiện trong một miền xác định | Có một trình tự chung được tất cả bên liên quan đồng thuận/nhìn thấy | Không có sẵn chỉ vì sự kiện đều có timestamp |
| **Thứ tự theo khóa (per-key order)** | Các sự kiện của một `entityId` | Cập nhật cùng thực thể theo trình tự đã định | Thứ tự giữa hai khóa khác nhau |
| **Thứ tự theo partition** | Một partition của log/broker | Message có vị trí được sắp trong partition đó | Có thể so offset của hai partition khác nhau |
| **Thứ tự theo nguồn/transaction** | Log/transaction context của một nguồn | Thứ tự nguồn bảo đảm theo phạm vi của nó | Một thứ tự toàn cầu giữa các DB độc lập |
| **Thứ tự event time** | Theo thời điểm nghiệp vụ của các sự kiện | Có thể sắp sự kiện theo timestamp đã chuẩn hóa | Timestamp phản ánh thứ tự commit hoặc không có sự kiện đến muộn |
| **Thứ tự đến/xử lý (arrival/processing)** | Một consumer/worker cụ thể | Trình tự worker thấy/tiêu thụ sự kiện | Thứ tự sinh ra hoặc thứ tự phải áp dụng cho entity |

**Chú ý:** “Có thể sắp” theo một trường không có nghĩa trường ấy **mang bảo đảm thứ tự**. Hai sự kiện có thể có cùng timestamp; đồng hồ các nguồn có thể lệch; một message có thể bị replay sau restart.

### 2.1. Thứ tự toàn cục là gì?

Nếu miền sự kiện là \(E=\{e_1,e_2,\ldots\}\), một **total order** cho phép so hai sự kiện bất kỳ \(a,b\) trong miền: hoặc \(a\prec b\), hoặc \(b\prec a\), nếu khác nhau.

Một hệ thống muốn **mọi consumer nhìn cùng một thứ tự** có thể dùng:

- Một sequencer/leader cấp chỉ số đơn điệu cho toàn miền.
- Một log có **một partition** hoặc một cơ chế sắp thứ tự tương đương.
- Giao thức distributed ordering/consensus khi có nhiều bên ghi, nếu thuộc yêu cầu.

Mỗi lựa chọn có **giá phải trả** về coordination, độ trễ, thông lượng hoặc khả năng chịu lỗi. Không có thứ tự toàn cục “miễn phí” chỉ từ việc tăng số worker.

### 2.2. Thứ tự theo khóa là gì?

Gọi \(k(e)\) là khóa của sự kiện. Một hệ thống có **per-key order** khi, với mỗi khóa \(k\), các sự kiện thuộc khóa ấy được áp dụng theo trình tự xác định:

\[
e_{k,1}\prec_k e_{k,2}\prec_k \dots
\]

Không nhất thiết có quan hệ giữa \(e_{A,2}\) và \(e_{B,2}\). Các chuỗi của từng khóa có thể **xen kẽ theo nhiều cách** mà state cuối của các khóa độc lập vẫn đúng.

Điều này giống hai hàng đợi riêng có thứ tự: từng hàng đợi được bảo toàn, còn việc xen kẽ giữa các hàng đợi không được chuẩn hóa thành một lịch toàn cục.

### 2.3. Thứ tự một phần (partial order)

Thực tế, nhiều hệ thống chỉ cần một **partial order**: một số cặp sự kiện có quan hệ trước/sau, còn một số cặp độc lập có thể xử lý đồng thời.

~~~text
A1 → A2 → A3
B1 → B2 → B3
~~~

Không có mũi tên nối A với B nếu nghiệp vụ không đặt phụ thuộc. Đó là **hai chuỗi có thứ tự riêng**, không phải một chuỗi tổng duy nhất.

Nếu thêm điều kiện `A2` phải xảy ra trước `B3`, cần biểu diễn cạnh phụ thuộc đó trong giao thức (ví dụ transaction, causal metadata, barrier hoặc một event có thể xác nhận). **Chỉ hash key thành hai partition sẽ không tạo cạnh phụ thuộc.**

## 3. Ví dụ về hai cách xen kẽ hợp lệ

Giả sử mỗi khóa có ba sự kiện:

~~~text
A1 → A2 → A3
B1 → B2 → B3
~~~

Hai lịch sau cùng giữ nguyên per-key order:

~~~text
Lịch X: A1, B1, A2, B2, A3, B3
Lịch Y: B1, B2, A1, A2, B3, A3
~~~

Trong cả hai lịch:

- Đối với A: `A1` đứng trước `A2`, `A2` đứng trước `A3`.
- Đối với B: `B1` đứng trước `B2`, `B2` đứng trước `B3`.
- Vị trí tương đối của sự kiện thuộc **hai khóa khác nhau** có thể thay đổi.

Với phép cập nhật **chỉ đọc/ghi state của chính khóa**, hai lịch cho cùng kết quả cuối theo khóa. Tuy nhiên, một dashboard công bố **tổng tạm tại thời điểm đã xử lý ba message** có thể cho số khác nhau giữa hai lịch, vì thành phần sự kiện đã áp dụng lúc đó khác nhau.

**Phân biệt tính đúng của final keyed state với tính tái lập của intermediate snapshots.** Nếu người dùng yêu cầu số tổng phản ánh **cùng một mốc nhất quán** của tất cả khóa, chỉ bảo toàn thứ tự theo khóa là chưa đủ: cần xác định ranh giới snapshot/checkpoint/barrier.

### 3.1. Trường hợp thứ tự không ảnh hưởng kết quả cuối

Nếu một state chỉ giữ tổng:

\[
S'=S+x
\]

và mọi đóng góp hợp lệ, cùng đơn vị, không bị mất/đếm trùng, phép cộng toán học có tính giao hoán:

\[
a+b=b+a
\]

Do đó thứ tự của hai sự kiện `ADD` **có thể không ảnh hưởng** tổng cuối. Nhưng điều đó **không cho phép** bỏ:

- Dedup/replay: cộng cùng sự kiện hai lần vẫn sai.
- Kiểm tra overflow: cộng `long` có giới hạn miền.
- Quy tắc nghiệp vụ: điều chỉnh số dư có ràng buộc không âm có thể phụ thuộc trạng thái từng bước.
- Các thao tác khác như `SET`, `DELETE`, `REPLACE`, trạng thái đơn hàng hoặc last-write-wins.

Một phép tổng đơn giản không chứng minh **toàn bộ pipeline** là bất biến theo thứ tự.

### 3.2. Trường hợp thứ tự quyết định kết quả

Với \(S_0=0\):

~~~text
SET(100) → ADD(20) = 120
ADD(20) → SET(100) = 100
~~~

Vì kết quả khác nhau, các thao tác không giao hoán. Với cùng entity, phải xử lý thứ tự do nguồn/contract định nghĩa.

Tương tự:

- `ORDER_CREATED → PAID → CANCELLED` có chuyển trạng thái hợp lệ phụ thuộc thứ tự.
- `INSERT → UPDATE → DELETE` của CDC cần biết row trước đó.
- `UPDATE inventory` có thể cần kiểm tra tồn kho trước khi trừ.
- `last-write-wins` cần định nghĩa “last” theo version/commit order, không tự dùng thời điểm worker nhận được.

## 4. Partition order và keyed order liên quan nhưng không đồng nhất

Trong nhiều hệ thống log phân vùng, mỗi message ở một partition có một **offset tăng theo vị trí ghi vào partition**. Một consumer đọc tuần tự partition đó có thể quan sát message theo thứ tự offset khi không tự chuyển giao sai thứ tự ở tầng sau.

Ví dụ:

~~~text
Partition P0: offset 100 -> A1
              offset 101 -> A2
              offset 102 -> A3

Partition P1: offset 210 -> B1
              offset 211 -> B2
              offset 212 -> B3
~~~

Đây là hai chuỗi thứ tự hợp lệ. **Không có ý nghĩa** khi hỏi `offset 102 của P0` đứng trước hay sau `offset 210 của P1` chỉ dựa vào hai số đó.

### 4.1. Điều kiện để partition order cung cấp per-key order

Một chiến lược thường dùng:

~~~text
partition = hash(canonicalKey) mod numberOfPartitions
~~~

Nếu:

1. Mọi sự kiện của cùng khóa được route **ổn định** tới cùng partition trong giai đoạn áp dụng;
2. Nguồn/producers ghi các sự kiện cùng khóa theo **trình tự mong muốn**;
3. Broker bảo toàn thứ tự trong partition theo hợp đồng;
4. Consumer xử lý/commit state cùng khóa theo đúng thứ tự đó, không đảo thứ tự khi chạy async hoặc đa luồng;

thì partition order có thể **bảo toàn per-key order**.

**Nhưng hash theo khóa một mình không bảo đảm trật tự nếu các producer ghi cùng khóa đồng thời và bản thân nguồn không có sequence/ordering contract.** Broker bảo đảm thứ tự message được ghi, không tự biết thao tác nào “đúng” theo ngữ nghĩa nghiệp vụ.

### 4.2. Các tình huống làm hỏng giả định

| Tình huống | Rủi ro |
| --- | --- |
| Producer A và B đồng thời ghi cùng `orderId` | Thứ tự enqueue có thể khác mong muốn |
| Producer retry hoặc batching không có cấu hình bảo toàn thứ tự | Message mới/cũ có thể bị ghi/nhận theo thứ tự khác dự kiến |
| Consumer đưa message cùng khóa vào nhiều tác vụ async không kiểm soát completion | Bản xử lý sau có thể commit trước bản xử lý trước |
| Thay đổi thuật toán routing hoặc số partition | Cùng khóa có thể di chuyển, cần migration/barrier phù hợp |
| Chuyển khóa từ `orderId` sang `sku` giữa pipeline | Các sự kiện cùng order có thể đi nhiều nhánh |
| Retry từ dead-letter queue | Bản cũ quay lại sau khi state đã tiến |
| Restore state từ checkpoint cũ | Replay có thể trùng hoặc lệch với sink |
| Snapshot CDC và log không có handoff nhất quán | UPDATE có thể đi trước trạng thái ban đầu |

Không nên gán nhãn `ORDERED=true` cho toàn pipeline chỉ vì một tầng broker có per-partition ordering. Bảo đảm **end-to-end** còn phụ thuộc cách task xử lý và commit kết quả.

### 4.3. Bảo đảm thứ tự theo partition không đồng nghĩa global order

Nếu có 8 partition, thông thường có **8 dãy offset độc lập**. Một dashboard muốn tổng đồng bộ ở “cùng một thời điểm đã commit” phải dùng:

- **Vector vị trí**: mỗi partition một offset đã xử lý.
- **Epoch/barrier/checkpoint** được hệ xử lý phối hợp.
- **Nguồn có snapshot/transaction boundary** nếu yêu cầu nhất quán giao dịch.
- Hoặc một log total order với chi phí và giới hạn riêng.

Một offset đơn lẻ của một partition **không đại diện cho tiến độ toàn bộ luồng**.

## 5. Global order: khi nào thực sự cần?

Đòi hỏi tất cả sự kiện trên nhiều khóa cùng chia sẻ một thứ tự duy nhất có thể đơn giản hóa một số bất biến, nhưng làm tăng phối hợp và có thể giảm khả năng scale ngang.

### 5.1. Những yêu cầu thường không cần total order

| Bài toán | Ordering thường đủ | Điều kiện |
| --- | --- | --- |
| Cập nhật hồ sơ một khách hàng | Per-customer | Không có tác động xuyên customer chưa được kiểm soát |
| Tính tổng lần nhấp chuột theo user | Per-key hoặc gộp cộng giao hoán, có dedup | Chỉ cần tổng cuối, định nghĩa window và retry rõ |
| Materialized state của một order | Per-order | UPDATE/DELETE có thứ tự/version đúng |
| Đếm event theo SKU | Có thể partial aggregation | Phép gộp đúng, không tính trùng, cùng kỳ |
| Theo dõi trạng thái thiết bị | Per-device | Lệnh `SET`/`ADD` của device phải áp dụng tuần tự |

### 5.2. Những yêu cầu cần phối hợp xuyên khóa

Ví dụ chuyển tiền từ tài khoản `A` sang `B`:

~~~text
Debit(A, 100)
Credit(B, 100)
~~~

Nếu downstream công bố số dư ngay sau debit nhưng trước credit, một báo cáo tổng tài sản có thể **tạm giảm 100** dù giao dịch nguồn đang phải được xem như một đơn vị nguyên tử.

Giải pháp không nhất thiết là **global total order của mọi sự kiện**. Có thể:

- Dùng **transaction** bao trùm hai khóa.
- Dùng **transaction boundary/commit marker** và chỉ công bố snapshot sau khi đủ các thao tác đã commit.
- Dùng giao thức phối hợp và invariant riêng cho transfer.
- Nếu nghiệp vụ đòi replay tuyệt đối theo một timeline chung, dùng sequencer/log tổng phù hợp.

**Global order một mình không tự tạo atomicity của transaction.** Nếu thao tác debit và credit được phát thành hai message riêng không có commit protocol, việc chúng có vị trí liên tiếp vẫn chưa đủ bảo đảm downstream không nhìn thấy trạng thái giữa chừng.

### 5.3. Đánh đổi thông lượng và độ trễ

Một sequencer chung có thể là điểm điều phối hoặc nút nghẽn. Nhiều partition theo khóa tăng cơ hội xử lý song song nhưng đòi hỏi:

- Chọn partition key và xử lý hot keys.
- Theo dõi offset của nhiều partition.
- Checkpoint/barrier nhất quán khi cần kết quả toàn job/window.
- Quy tắc gộp state và xử lý kết quả đến lệch tiến độ.

Hãy chọn **phạm vi ordering nhỏ nhất đủ thỏa bất biến nghiệp vụ**, thay vì luôn chọn total order cho đơn giản hoặc luôn chia nhiều partition để tăng tốc.

## 6. Bốn loại dấu mốc không thể dùng thay nhau

Một sự kiện thực tế có thể có nhiều trường:

~~~json
{
  "eventId": "evt-A-002",
  "entityKey": "A",
  "entityVersion": 2,
  "source": "device-command-db",
  "sourceLogPosition": "LSN-000120",
  "brokerPartition": 0,
  "brokerOffset": 3482,
  "eventTime": "2026-11-01T10:04:00Z",
  "receivedAt": "2026-11-01T10:04:05Z",
  "kind": "ADD",
  "argument": 20
}
~~~

**Đây là envelope minh họa**, không phải schema mặc định của một broker hay CDC connector.

| Trường | Phạm vi phù hợp | Dùng cho |
| --- | --- | --- |
| `entityVersion` | Một entity trong namespace cụ thể | Xác định phiên bản trước/sau của cùng khóa |
| `sourceLogPosition` | Một nguồn/nhánh log xác định | Phục hồi tiến độ nguồn, xét commit context |
| `brokerPartition` + `brokerOffset` | Một partition của broker | Ack/checkpoint và phát hiện đã tiêu thụ tới đâu |
| `eventTime` | Thời điểm nghiệp vụ | Group theo event-time window, xử lý late events |
| `receivedAt` | Hệ thống thu nhận | Đo ingestion lag, quan sát vận hành |
| `eventId` | Namespace định danh sự kiện | Dedup/retry nếu uniqueness được cam kết |

### 6.1. Không so entity version của hai khóa

`A v10` và `B v3` **không nói** rằng A xảy ra sau B. Hai số version được cấp trong **hai miền khóa** khác nhau. So chúng như timestamp toàn hệ thống là một lỗi thiết kế.

### 6.2. Không so offset của hai partition

`P0 offset 500` không tự có trước/sau `P1 offset 1000`. Nếu cần chụp trạng thái toàn cụm, lưu **vector `{P0:500,P1:1000}`** cùng cơ chế snapshot/checkpoint phù hợp, không rút gọn thành `maxOffset=1000`.

### 6.3. Timestamp không thay thế version

Nếu đồng hồ producer A chạy nhanh 3 giây, một event phát sớm có thể mang timestamp lớn hơn event phát sau. Event time còn có thể được chọn theo thời điểm **khách hàng thao tác**, không phải thứ tự commit vào DB.

Timestamp thích hợp cho **cửa sổ thời gian**, nhưng khi nghiệp vụ đòi áp dụng UPDATE theo sequence của entity, cần một **sequence/transaction ordering contract** phù hợp.

### 6.4. “Tăng đơn điệu” không đồng nghĩa “liên tiếp”

Một row version của ứng dụng có thể tăng **1 đơn vị mỗi lần thay đổi**, nhưng log position/offset không nhất thiết:

- Các event của một khóa có thể nằm ở offset 10, 18, 25 vì xen event của khóa khác.
- Version có thể nhảy do nguồn cấp số theo block.
- Một số vị trí log đại diện nhiều thao tác.

Chỉ dùng quy tắc **`version == lastVersion + 1`** nếu **nguồn cam kết version liên tiếp cho từng entity**. Nếu chỉ cam kết tăng đơn điệu, việc thấy v8 sau v5 không tự chứng minh thiếu v6/v7.

## 7. Replay, stale, gap, conflict và out-of-order

Một bộ xử lý state theo khóa cần phân biệt những tình huống khác nhau:

| Tình huống | Ví dụ đang giữ A v2 | Quyết định theo hợp đồng version liên tiếp |
| --- | --- | --- |
| **Next in order** | A v3 với payload hợp lệ | Áp dụng nếu trạng thái cho phép |
| **Out-of-order future** | A v5, chưa có v3/v4 | Đệm chờ; chưa áp dụng |
| **Duplicate exact** | A v2 giống hệt sự kiện đã áp dụng | Không áp dụng lần nữa |
| **Same-version conflict** | A v2 khác nội dung đã áp dụng | Báo xung đột; không tự chọn |
| **Stale** | A v1 đến lại | Không được ghi đè state v2 |
| **Missing history** | A v1 đến sau TTL, không còn dấu vết replay | Cần khả năng xác minh nguồn/retention khác |
| **Invalid** | Key rỗng, amount không hợp lệ, overflow | Quarantine hoặc dừng theo hợp đồng |

### 7.1. Buffer out-of-order cần ràng buộc

Đệm chờ `A v5` có thể giúp xử lý khi `A v3` và `A v4` đến sau. Nhưng với luồng vô hạn, nếu v3 **bị mất vĩnh viễn**, đệm có thể giữ mãi.

Hợp đồng cần:

1. Giới hạn số event pending theo key và toàn worker.
2. Thời hạn chờ/gap timeout phù hợp.
3. Cơ chế replay từ nguồn hoặc truy vấn snapshot/resync.
4. Cảnh báo và trạng thái **INCOMPLETE/GAP** khi không khôi phục được.
5. Chính sách source offset/ack: không đánh dấu đã hoàn tất một gap khi event đang bị giữ chờ chưa có khả năng phục hồi bền vững.
6. Không tạo **state đã công bố** chỉ vì muốn xả buffer cho nhẹ.

### 7.2. Duplicate khác stale

Khi giữ đầy đủ lịch sử phiên bản, ta có thể so nội dung v2 gửi lại với nội dung v2 đã áp dụng và xác định **exact duplicate**.

Khi chỉ giữ `lastVersion=10` mà đã xóa chữ ký v2, một event v2 đến lại chỉ được biết là **cũ hơn**. Có thể gọi `STALE`, nhưng **không khẳng định đó là một bản sao nguyên vẹn** của message từng xử lý.

Điều này quan trọng trong audit: stale event có thể chứa payload mâu thuẫn với lịch sử; nếu không giữ history thì không đủ dữ liệu để chứng minh điều gì đã xảy ra.

### 7.3. Cùng version, hai payload khác nhau

~~~text
A v4: ADD(10)
A v4: ADD(100)
~~~

Không tự lấy event “đến sau” làm đúng. Nếu nguồn cam kết một version duy nhất cho một thay đổi, đây là **CONFLICT** và phải xử lý theo policy của nguồn: quarantine, đối soát, source snapshot hoặc dừng pipeline.

## 8. Một lịch nhận lệch thứ tự nhưng state theo khóa vẫn đúng

Giả sử nguồn có **version liên tiếp theo từng khóa A và B**. Mã Java ở phần tiếp theo chủ ý nhận event theo thứ tự bị xáo; đây là **mô phỏng tầng nhận/khôi phục khi không có bảo đảm thứ tự**, **không phải** mô tả rằng một consumer đọc tuần tự từ cùng broker partition tự nhiên sẽ thấy offset bị đảo.

### 8.1. Tập sự kiện logic

Đối với A:

| Version | Lệnh | Kết quả sau khi áp dụng đúng thứ tự |
| ---: | --- | ---: |
| 1 | `SET(100)` | 100 |
| 2 | `ADD(20)` | 120 |
| 3 | `SET(80)` | 80 |
| 4 | `ADD(10)` | 90 |
| 5 | `ADD(-5)` | 85 |
| 6 | `ADD(5)` | 90 |
| 7 | `SET(200)` | **200** |

Đối với B:

| Version | Lệnh | Kết quả sau khi áp dụng đúng thứ tự |
| ---: | --- | ---: |
| 1 | `SET(50)` | 50 |
| 2 | `ADD(15)` | 65 |
| 3 | `SET(70)` | 70 |
| 4 | `ADD(5)` | **75** |

Vậy tổng trạng thái cuối của hai khóa tại ranh giới khi **A đã áp dụng qua v7 và B qua v4**:

\[
A_{\mathrm{final}}=200,\quad
B_{\mathrm{final}}=75,\quad
\text{SUM}=275
\]

**Lưu ý:** Tổng này là phép cộng các giá trị state cuối tại hai mốc đã nêu, không phải một transaction snapshot của hai nguồn độc lập nếu không có cơ chế xác định mốc nhất quán.

### 8.2. Lịch nhận gồm 14 delivery

| Delivery | Sự kiện | Quyết định khi nhận | Ý nghĩa |
| --- | --- | --- | --- |
| D-01 | A v2 `ADD(20)` | `BUFFERED` | Chưa có A v1 |
| D-02 | B v1 `SET(50)` | `APPLIED` | Khởi tạo B |
| D-03 | A v1 `SET(100)` | `APPLIED` | Áp dụng v1 rồi xả A v2 |
| D-04 | B v3 `SET(70)` | `BUFFERED` | Chưa có B v2 |
| D-05 | A v4 `ADD(10)` | `BUFFERED` | Chưa có A v3 |
| D-06 | B v2 `ADD(15)` | `APPLIED` | Áp dụng v2 rồi xả B v3 |
| D-07 | A v3 `SET(80)` | `APPLIED` | Áp dụng v3 rồi xả A v4 |
| D-08 | A v2 `ADD(20)` | `DUPLICATE` | Phiên bản và payload đã áp dụng |
| D-09 | B v2 `ADD(99)` | `CONFLICT` | Cùng version nhưng payload khác |
| D-10 | B v1 `SET(50)` | `DUPLICATE` | Gửi lại sự kiện cũ nguyên vẹn |
| D-11 | A v5 `ADD(-5)` | `APPLIED` | A từ 90 thành 85 |
| D-12 | B v4 `ADD(5)` | `APPLIED` | B từ 70 thành 75 |
| D-13 | A v7 `SET(200)` | `BUFFERED` | Chưa có A v6 |
| D-14 | A v6 `ADD(5)` | `APPLIED` | Áp dụng v6 rồi xả A v7 |

Kết quả phân loại **lần nhận (receipt)**:

~~~text
received           = 14
appliedOnArrival   = 7
bufferedInitially  = 4
duplicates         = 2
conflicts          = 1
~~~

`appliedOnArrival` đếm **7 lần nhận kích hoạt ít nhất một phép áp dụng**; `bufferedInitially` là **4 lần nhận ban đầu phải chờ**, nhưng sau đó được áp dụng qua quá trình xả buffer. Vì vậy số **sự kiện logic đã áp dụng** là **11**, không phải 7, và:

\[
14_{\mathrm{delivery}}=
11_{\mathrm{unique\ valid}}+
2_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}
\]

Trong 11 sự kiện duy nhất, có 4 sự kiện ban đầu bị buffer nhưng tất cả đều được áp dụng khi gap được lấp. **Không cộng `bufferedInitially` vào số đã áp dụng như một nhóm tách biệt ở thời điểm cuối.**

## 9. Java 17: áp dụng đúng thứ tự theo khóa dù nhận sai thứ tự

Chương trình mô phỏng xử lý theo khóa với `HashMap`/`TreeMap`, `record` và `Stream API` cho đối soát.

Các quy ước cụ thể:

1. Hai khóa được phép là `A`, `B`; phiên bản của **từng khóa** bắt đầu từ 1 và tăng **chính xác 1**. Đây là hợp đồng của **ví dụ**, không áp dụng nguyên xi cho broker offset hay LSN.
2. Sự kiện version 1 phải là `SET` để khởi tạo state; `SET` luôn đặt giá trị **không âm**.
3. `ADD` có thể âm nhưng state sau cập nhật không được âm, và phép cộng phải dùng `Math.addExact`.
4. Chỉ **một luồng** thao tác với engine trong ví dụ; nếu thực thi concurrent/distributed cần điều phối và state store phù hợp.
5. Bản ghi đến trước version cần thiết sẽ **buffer**; một khi đủ chuỗi liên tiếp, engine tính trạng thái mới **trong vùng tạm** trước khi commit local.
6. `applied` ghi chữ ký của mọi version đã áp dụng **trong batch minh họa** để phân biệt exact replay và conflict. Với streaming vô hạn, không thể giữ lịch sử không giới hạn mà không có chính sách retention/backend.
7. Kết thúc batch chỉ được xem là đủ khi **mọi pending buffer rỗng** và đã đạt **target version** của từng khóa trong manifest.

### 9.1. Chương trình đầy đủ

Lưu thành **PerKeyOrderingDemo.java**, chạy với **Java 17 trở lên**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class PerKeyOrderingDemo {
    enum Kind { SET, ADD }
    enum Receipt { APPLIED, BUFFERED, DUPLICATE, CONFLICT }

    record Event(
        String deliveryId, String key, long version,
        Kind kind, long argument
    ) {}

    // Chu ky nghiep vu KHONG gom deliveryId.
    record Command(Kind kind, long argument) {}

    record Versioned(long version, Command command) {}

    record Decision(
        String deliveryId, String key,
        Receipt receipt, int appliedNow
    ) {}

    static final class KeyState {
        long lastVersion = 0L;
        long current = 0L;

        // Day du lich su chi de minh hoa dedup trong batch huu han.
        final Map<Long, Command> applied = new HashMap<>();
        final NavigableMap<Long, Command> pending = new TreeMap<>();
    }

    static final class Engine {
        private static final int MAX_PENDING_PER_KEY = 100;
        private final Map<String, KeyState> byKey = new TreeMap<>();
        private long totalAppliedEvents = 0L;

        Decision ingest(Event event) {
            if (event == null
                || event.deliveryId() == null
                || event.deliveryId().isBlank()
                || event.key() == null
                || !Set.of("A", "B").contains(event.key())
                || event.version() <= 0L
                || event.kind() == null) {
                throw new IllegalArgumentException("INVALID_EVENT");
            }

            KeyState state = byKey.computeIfAbsent(
                event.key(), ignored -> new KeyState());
            Command cmd = new Command(
                event.kind(), event.argument());

            // Da ap dung version nay: so chu ky, khong ap dung lai.
            Command old = state.applied.get(event.version());
            if (old != null) {
                Receipt receipt = old.equals(cmd)
                    ? Receipt.DUPLICATE : Receipt.CONFLICT;
                return new Decision(
                    event.deliveryId(), event.key(), receipt, 0);
            }

            // Da buffer version nay: khong them mot ban nua.
            Command buffered = state.pending.get(event.version());
            if (buffered != null) {
                Receipt receipt = buffered.equals(cmd)
                    ? Receipt.DUPLICATE : Receipt.CONFLICT;
                return new Decision(
                    event.deliveryId(), event.key(), receipt, 0);
            }

            // Neu state chi giu mot phan history, day la STALE
            // UNKNOWN, khong phai bang chung duplicate chinh xac.
            if (event.version() <= state.lastVersion) {
                throw new IllegalStateException(
                    "OLD_VERSION_WITHOUT_HISTORY");
            }

            if (state.lastVersion == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "VERSION_EXHAUSTED");
            }
            long expected = state.lastVersion + 1L;
            if (event.version() > expected) {
                if (state.pending.size() >= MAX_PENDING_PER_KEY) {
                    throw new IllegalStateException(
                        "PENDING_CAPACITY_EXCEEDED");
                }
                state.pending.put(event.version(), cmd);
                return new Decision(
                    event.deliveryId(), event.key(),
                    Receipt.BUFFERED, 0);
            }

            // Version == expected. Gom cac version lien tiep
            // co san trong pending, nhung chua mutate state.
            List<Versioned> ready = new ArrayList<>();
            ready.add(new Versioned(event.version(), cmd));
            long cursor = event.version();
            while (cursor < Long.MAX_VALUE) {
                Command next = state.pending.get(cursor + 1L);
                if (next == null) break;
                cursor++;
                ready.add(new Versioned(cursor, next));
            }

            // Tinh state moi theo dung thu tu version.
            long nextValue = state.current;
            for (Versioned entry : ready) {
                Command operation = entry.command();
                if (entry.version() == 1L
                    && operation.kind() != Kind.SET) {
                    throw new IllegalStateException(
                        "FIRST_VERSION_MUST_SET");
                }
                if (operation.kind() == Kind.SET) {
                    nextValue = operation.argument();
                } else {
                    nextValue = Math.addExact(
                        nextValue, operation.argument());
                }
                if (nextValue < 0L) {
                    throw new IllegalStateException(
                        "NEGATIVE_STATE_NOT_ALLOWED");
                }
            }

            // Hoan tat tat ca check truoc khi thay state.
            long nextTotal = Math.addExact(
                totalAppliedEvents, ready.size());
            state.current = nextValue;
            state.lastVersion = cursor;
            for (Versioned entry : ready) {
                state.applied.put(
                    entry.version(), entry.command());
                state.pending.remove(entry.version());
            }
            totalAppliedEvents = nextTotal;
            return new Decision(
                event.deliveryId(), event.key(),
                Receipt.APPLIED, ready.size());
        }

        long valueOf(String key) {
            KeyState state = byKey.get(key);
            if (state == null) {
                throw new IllegalStateException("MISSING_KEY");
            }
            return state.current;
        }

        long lastVersionOf(String key) {
            KeyState state = byKey.get(key);
            return state == null ? 0L : state.lastVersion;
        }

        int pendingOf(String key) {
            KeyState state = byKey.get(key);
            return state == null ? 0 : state.pending.size();
        }

        long totalAppliedEvents() { return totalAppliedEvents; }
    }

    static Event e(
        String id, String key, long version,
        Kind kind, long argument
    ) {
        return new Event(id, key, version, kind, argument);
    }

    public static void main(String[] args) {
        List<Event> deliveries = List.of(
            e("D-01", "A", 2, Kind.ADD, 20),
            e("D-02", "B", 1, Kind.SET, 50),
            e("D-03", "A", 1, Kind.SET, 100),
            e("D-04", "B", 3, Kind.SET, 70),
            e("D-05", "A", 4, Kind.ADD, 10),
            e("D-06", "B", 2, Kind.ADD, 15),
            e("D-07", "A", 3, Kind.SET, 80),
            e("D-08", "A", 2, Kind.ADD, 20),
            e("D-09", "B", 2, Kind.ADD, 99),
            e("D-10", "B", 1, Kind.SET, 50),
            e("D-11", "A", 5, Kind.ADD, -5),
            e("D-12", "B", 4, Kind.ADD, 5),
            e("D-13", "A", 7, Kind.SET, 200),
            e("D-14", "A", 6, Kind.ADD, 5)
        );

        Engine engine = new Engine();
        List<Decision> decisions = new ArrayList<>();
        for (Event event : deliveries) {
            Decision decision = engine.ingest(event);
            decisions.add(decision);
            System.out.printf(Locale.ROOT,
                "%s %s v%d %s appliedNow=%d%n",
                event.deliveryId(), event.key(),
                event.version(), decision.receipt(),
                decision.appliedNow());
        }

        Map<Receipt, Long> receiptCounts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::receipt,
                () -> new EnumMap<>(Receipt.class),
                Collectors.counting()
            ));

        long arrivedAndApplied = receiptCounts.getOrDefault(
            Receipt.APPLIED, 0L);
        long initiallyBuffered = receiptCounts.getOrDefault(
            Receipt.BUFFERED, 0L);
        long duplicates = receiptCounts.getOrDefault(
            Receipt.DUPLICATE, 0L);
        long conflicts = receiptCounts.getOrDefault(
            Receipt.CONFLICT, 0L);
        long appliedEvents = engine.totalAppliedEvents();
        long total = Math.addExact(
            engine.valueOf("A"), engine.valueOf("B"));

        // Tinh du pham vi cua batch theo target version.
        boolean completed =
            engine.lastVersionOf("A") == 7L
            && engine.lastVersionOf("B") == 4L
            && engine.pendingOf("A") == 0
            && engine.pendingOf("B") == 0;

        if (!completed
            || deliveries.size() != 14
            || arrivedAndApplied != 7L
            || initiallyBuffered != 4L
            || duplicates != 2L
            || conflicts != 1L
            || appliedEvents != 11L
            || engine.valueOf("A") != 200L
            || engine.valueOf("B") != 75L
            || total != 275L
            || deliveries.size()
                != appliedEvents + duplicates + conflicts) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d appliedEvents=%d"
                + " appliedOnArrival=%d bufferedInitially=%d"
                + " duplicates=%d conflicts=%d%n",
            deliveries.size(), appliedEvents,
            arrivedAndApplied, initiallyBuffered,
            duplicates, conflicts);
        System.out.printf(Locale.ROOT,
            "A lastVersion=%d value=%d pending=%d%n",
            engine.lastVersionOf("A"),
            engine.valueOf("A"), engine.pendingOf("A"));
        System.out.printf(Locale.ROOT,
            "B lastVersion=%d value=%d pending=%d%n",
            engine.lastVersionOf("B"),
            engine.valueOf("B"), engine.pendingOf("B"));
        System.out.println("sum=" + total);
        System.out.println("completion=PASS");
    }
}
~~~

Chạy:

~~~bash
javac PerKeyOrderingDemo.java
java PerKeyOrderingDemo
~~~

Đầu ra dự kiến:

~~~text
D-01 A v2 BUFFERED appliedNow=0
D-02 B v1 APPLIED appliedNow=1
D-03 A v1 APPLIED appliedNow=2
D-04 B v3 BUFFERED appliedNow=0
D-05 A v4 BUFFERED appliedNow=0
D-06 B v2 APPLIED appliedNow=2
D-07 A v3 APPLIED appliedNow=2
D-08 A v2 DUPLICATE appliedNow=0
D-09 B v2 CONFLICT appliedNow=0
D-10 B v1 DUPLICATE appliedNow=0
D-11 A v5 APPLIED appliedNow=1
D-12 B v4 APPLIED appliedNow=1
D-13 A v7 BUFFERED appliedNow=0
D-14 A v6 APPLIED appliedNow=2
received=14 appliedEvents=11 appliedOnArrival=7 bufferedInitially=4 duplicates=2 conflicts=1
A lastVersion=7 value=200 pending=0
B lastVersion=4 value=75 pending=0
sum=275
completion=PASS
~~~

### 9.2. Các điểm cần hiểu từ ví dụ

| Thành phần | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `KeyState` | Một trạng thái riêng cho từng khóa | Trong RAM, chưa checkpoint |
| `lastVersion` | Phiên bản cuối đã áp dụng liên tiếp | Chỉ dùng vì nguồn mô phỏng cam kết version liên tiếp |
| `pending` | Các lệnh đến trước version cần thiết | Phải giới hạn size và có gap recovery |
| `applied` | Nội dung lịch sử đã áp dụng để nhận replay chính xác | Tốn bộ nhớ tăng theo số event |
| `Command` | Payload nghiệp vụ không chứa delivery ID | Replay có ID lần nhận khác vẫn so được |
| `ingest()` | Bỏ replay/conflict, buffer future, áp dụng ready chain | Một luồng, không durable atomic commit |
| Staging `nextValue` | Kiểm tra phép tính trước khi thay state | Không thay thế transaction với sink ngoài |
| `Engine.totalAppliedEvents()` | Đếm số version logic thực sự được áp dụng | Khác số lần nhận nhận `APPLIED` |
| `completion` | Kiểm tra target version và pending rỗng | Cần manifest/coverage nguồn trong production |

### 9.3. Vì sao không áp dụng theo arrival order?

Ngay ở delivery đầu `D-01`, `A v2` đến trước `A v1`. Áp dụng `ADD(20)` trực tiếp vào state mặc định 0 sẽ cho kết quả tạm 20 không hợp đồng. Về sau, `SET(100)` có thể ghi đè mà không tái lập đúng lịch sử.

Thứ tự nhận còn chứa một `A v7 SET(200)` tới trước `A v6 ADD(5)`. Nếu lấy arrival order, `ADD(5)` có thể trở thành **205** thay vì **200**. Đó là bằng chứng rõ rằng **“đến trước” không phải “phải áp dụng trước”**.

### 9.4. Nếu chưa có A v6 khi job kết thúc?

Nếu bỏ D-14, `A v7` vẫn nằm pending. Khi ấy:

~~~text
A lastVersion=5
A value=85
A pending={7:SET(200)}
completion=FAIL
~~~

Không được coi `value=85` là state cuối tới v7. Phải tiếp tục chờ/replay/khôi phục version 6 hoặc đánh dấu job **INCOMPLETE/GAP**. Một worker chỉ xử lý “hết các message đã nhận” chưa đủ để chứng minh đã xử lý **đủ các phiên bản mong đợi**.

### 9.5. Giới hạn an toàn của code mô phỏng

- `HashMap`/`TreeMap` không an toàn để nhiều thread cùng ghi vào một `KeyState` mà không điều phối.
- Mỗi lần `ingest()` staging bằng danh sách `ready` trong RAM, rồi cập nhật các cấu trúc; **không có atomic transaction qua process crash**.
- Mọi sự kiện đã áp dụng đều được giữ trong `applied` để so replay; streaming vô hạn cần chiến lược retention và idempotency khác.
- Không có **broker thật, offset, source commit log, watermark, CDC snapshot hoặc sink bền vững** trong demo.
- Mô phỏng chỉ có hai khóa và biết target version của batch; thực tế có thể có khóa động, source chưa có mốc kết thúc hoặc version không liên tiếp.
- `MAX_PENDING_PER_KEY` chỉ minh họa giới hạn **mỗi khóa**; production còn cần giới hạn tổng bộ nhớ/queue, quy trình overflow buffer và cảnh báo.
- Sự kiện `CONFLICT` được đếm và không làm thay đổi state; một chính sách production có thể yêu cầu **dừng công bố toàn job** thay vì chỉ bỏ conflict.

**Đọc ví dụ như một bài học về ordering**, không xem đây là implementation production hoàn chỉnh của CDC, stream processor hoặc transactional state store.

## 10. Khi cùng khóa có nhiều producer và consumer

### 10.1. Có một khóa chưa chắc có một nơi cấp thứ tự

Ví dụ hai API service cùng nhận lệnh sửa `orderId=O-01`:

~~~text
Producer 1: SET status=PAID
Producer 2: SET status=CANCELLED
~~~

Nếu không có **nguồn thẩm quyền cấp version** hoặc hợp đồng chuyển trạng thái, thứ tự network tới broker có thể quyết định kết quả ngẫu nhiên. Hash cả hai vào cùng partition chỉ cho thứ tự **message đã được append**, không tự biết `PAID` hay `CANCELLED` có thẩm quyền nghiệp vụ.

Hướng giải quyết có thể là:

- CAS/optimistic concurrency ở nguồn gốc cập nhật.
- Version do một aggregate/entity owner cấp.
- Giao dịch DB rồi CDC đọc những thay đổi đã commit.
- Một event log theo entity có writer/sequence contract rõ.

### 10.2. Ordering khi xử lý bất đồng bộ

Giả sử consumer tuần tự đọc:

~~~text
offset 10: A v1 SET(100)
offset 11: A v2 ADD(20)
~~~

Sau đó đẩy cả hai vào thread pool. Nếu xử lý v2 hoàn tất trước v1 và **commit state trực tiếp**, per-partition delivery order đã bị phá vỡ ở tầng application.

Muốn giữ keyed order:

- Mỗi khóa được **serialize các cập nhật có side effect**.
- Hoặc xử lý song song phần stateless (parse, validate) rồi **sắp/chốt kết quả theo sequence** trước khi mutate state.
- Hoặc dùng keyed operator/state backend hỗ trợ ordering tương ứng.
- Offset acknowledgment không được vượt qua kết quả chưa được bảo toàn theo phạm vi checkpoint/ack.

### 10.3. Repartition và thay đổi số partition

Nếu thuật toán routing thay đổi từ `hash(key) mod 4` sang `hash(key) mod 8`, nhiều khóa sẽ chuyển partition.

Không thể bỏ qua:

1. Mốc dừng/đóng cửa sổ ghi cũ hoặc cơ chế chuyển giao có kiểm soát.
2. Chuyển `KeyState`, dedup history và pending buffer sang owner mới.
3. Bảo đảm message cũ còn ở partition trước không tới **sau** message mới đã xử lý ở partition mới.
4. Cập nhật version/epoch của partition ownership và fencing token nếu cần.
5. Kiểm tra state sau migration với nguồn/checkpoint.

Không có giao thức đó, một khóa có thể bị cập nhật **đồng thời ở hai worker**, dù mỗi worker riêng lẻ đều xử lý message “theo thứ tự” của partition nó.

## 11. State, checkpoint và retry: ordering phải đúng sau restart

Thứ tự theo khóa cần bảo vệ cả khi tiến trình chết hoặc message bị phát lại.

~~~mermaid
sequenceDiagram
    participant Src as Source / Broker
    participant W as Keyed Worker
    participant S as Sink
    Src->>W: A v2 ADD(20)
    W->>W: State A=120, lastVersion=2
    W->>S: Công bố snapshot A=120
    S-->>W: Commit thành công
    Note over W: Crash trước checkpoint/ack
    Src->>W: Replay A v2
    Note over W: State hồi phục có thể còn ở v1
    W->>S: Nguy cơ ghi lại hoặc cộng delta lần hai
~~~

### 11.1. Bộ trạng thái cần khôi phục

| Thành phần | Tại sao cần |
| --- | --- |
| Giá trị hiện hành của từng khóa | Tránh tính lại từ 0 sai hợp đồng |
| `lastAppliedVersion` hoặc cursor tương ứng | Nhận diện bản cũ và version tiếp theo |
| Dedup signatures trong horizon cần bảo đảm | Tránh replay hoặc xác định conflict |
| Pending out-of-order buffer | Không bỏ mất sự kiện future đã nhận nhưng chưa áp dụng |
| Source/broker offsets | Biết phải đọc lại từ vị trí nào |
| Window/watermark metadata nếu có | Khôi phục tiến độ event time |
| Sink output version/idempotency keys | Retry không gây tác động trùng |

**Khôi phục một nửa trạng thái** có thể gây sai: lastVersion=5 nhưng value ở v3, hoặc value v5 nhưng pending/version thuộc một checkpoint cũ.

### 11.2. Source offset và application state phải nhất quán

Nếu đã ack một message `A v7` vì “đã nhận” nhưng mới **buffer** và pending buffer chỉ nằm trong RAM, một crash làm mất buffer có thể khiến nguồn không phát lại v7.

Cần một trong những thiết kế:

- Pending buffer và offset được checkpoint **cùng nhau**.
- Chưa ack qua vị trí message chờ, hoặc có cơ chế rewind/replay đủ tin cậy.
- Lưu sự kiện pending vào kho bền vững trước khi ack.
- Dùng framework có bảo đảm rõ về quan hệ giữa state/checkpoint và nguồn.

**Đọc xong message không đồng nghĩa đã áp dụng xong sự kiện.** Hai mốc tiến độ này cần được phân biệt.

### 11.3. Exactly-once có phạm vi

Một framework có thể quảng bá “exactly-once state updates” nhưng sink bên ngoài chỉ hỗ trợ **at-least-once append**. Khi ấy replay vẫn có thể nhân đôi tác động bên ngoài.

Hệ thống cần hợp đồng:

- Đầu ra là **snapshot/upsert** theo `(key,version)` hay **delta**.
- Sink có transaction/unique constraint/idempotency token nào?
- State, offset và sink cùng checkpoint/commit theo phạm vi nào?
- Nếu ACK mất sau khi sink commit, readback giúp quyết định retry ra sao?

Không tuyên bố exactly-once end-to-end chỉ vì code có `Map<key,lastVersion>` trong RAM.

## 12. Event time, watermark và kết quả theo cửa sổ

Trong streaming, sự kiện có thể đến **lệch event time** dù các UPDATE của một entity vẫn có version order đúng. Hai vấn đề **khác nhau**:

- **Ordering cho state:** phiên bản nào của entity được áp dụng trước?
- **Windowing:** sự kiện thuộc cửa sổ nghiệp vụ nào, và cửa sổ có đủ dữ liệu để phát kết quả chưa?

### 12.1. Ví dụ về event time và arrival

| Sự kiện | Event time | Arrival time | Window event time |
| --- | --- | --- | --- |
| A v10 | 10:04:50 | 10:04:51 | `[10:00,10:05)` |
| B v8 | 10:02:20 | 10:06:00 | `[10:00,10:05)` |
| A v11 | 10:05:10 | 10:05:11 | `[10:05,10:10)` |

Theo **thứ tự nhận**, B v8 đến sau A v11. Nhưng B v8 vẫn thuộc **cửa sổ 10:00–10:05** nếu hợp đồng dùng event time.

Không dùng `arrivalIndex` làm thay thế cho event time hoặc entity version.

### 12.2. Watermark không phải global total order

**Watermark** là thông tin tiến độ event time: hệ thống ước tính rằng những sự kiện có timestamp nhỏ hơn một mốc **thường đã tới**, theo chính sách và khả năng nguồn/engine. Nó được dùng để quyết định khi nào phát hoặc chốt cửa sổ.

Watermark **không sắp xếp** toàn bộ message thành một dãy duy nhất, cũng không có nghĩa mọi partition đã tiến đến **cùng offset**. Trong luồng nhiều partition, watermark chung thường bị ảnh hưởng bởi partition chậm hoặc idle, theo quy tắc cụ thể của framework.

### 12.3. Late events và version updates

Nếu có UPDATE thay đổi dữ liệu thuộc cửa sổ đã công bố:

- Cần rút đóng góp cũ ở **window cũ** nếu dữ liệu cũ từng được cộng.
- Cộng đóng góp mới vào window đúng của giá trị mới.
- Phát **revision/upsert** theo `(key,window,version)` hoặc giao thức retraction khác.
- Nếu window đã đóng ngoài `allowed lateness`, chọn xử lý late-event riêng, backfill hoặc từ chối theo hợp đồng.

Một thuật toán có **per-key version order đúng** vẫn có thể làm sai **aggregate cửa sổ** nếu không quản lý event time và correction.

### 12.4. Thứ tự thời gian và thứ tự nhân quả

Hai event cùng timestamp không chứng minh chúng đồng thời theo nghiệp vụ, cũng không chứng minh cái nào causally precedes cái nào.

Nếu B phụ thuộc kết quả từ A, có thể cần **causal metadata, transaction ID hoặc dependency token**. Không suy thứ tự nhân quả chỉ từ timestamp được tạo bởi các đồng hồ không đồng bộ.

## 13. Per-key order trong batch, streaming và phân tán

| Vấn đề | Batch hữu hạn | Streaming liên tục | Xử lý phân tán |
| --- | --- | --- | --- |
| **Phạm vi đầu vào** | Snapshot, files/ranges cố định | Dòng sự kiện liên tục, offset tăng | Nhiều partition/nguồn |
| **Ordering** | Có thể sort theo `(key,sequence)` nếu đủ dữ liệu | Áp dụng theo keyed state/sequence, buffer gap | Cùng key cần owner/routing hoặc giao thức |
| **Bộ nhớ** | Sort có thể giữ toàn bộ batch | State và pending cần TTL/capacity | State phân mảnh, cần migration |
| **Completion** | Đủ tất cả range và phiên bản mục tiêu | Theo offset/checkpoint/window; luồng không có kết thúc | Barrier/checkpoint fan-in |
| **Replay** | Rerun lô; dedup theo ID | Restart từ checkpoint | Worker failover, rebalance |
| **Cross-key** | Có thể sort/hợp nhất theo transaction nếu nguồn có metadata | Cần barrier/transaction boundary | Coordination giữa worker |
| **Backpressure** | Spill/limit chunk/sort memory | Bounded queue, pause source | Điều tiết hot partitions/network |
| **Verification** | Oracle sort/reduce từ input gốc | Đối soát state theo checkpoint | So snapshot/partial theo partition |

### 13.1. Batch: sắp xếp theo khóa có điều kiện

Nếu toàn bộ batch có **per-key version đáng tin cậy**, có thể:

~~~java
List<Event> ordered = new ArrayList<>(events);
ordered.sort(
    Comparator.comparing(Event::key)
        .thenComparingLong(Event::version)
);
~~~

Sau đó có thể fold từng nhóm theo sequence. Đây là **đoạn minh họa** với `Event` của ví dụ, không xử lý duplicate/conflict và gap.

**Quan trọng:** Sort không tự biến dữ liệu thiếu thành dữ liệu đầy đủ:

- `A v1,A v3` sau sort vẫn thiếu `A v2` nếu nguồn cam kết version liên tiếp.
- Hai payload khác nhau cùng `(A,v2)` vẫn là conflict.
- Nếu các event mang `SET` và `ADD` trong nhiều transaction, cần hợp đồng trạng thái đầu.
- Nếu version không liên tiếp theo thiết kế, không được tự coi mọi chỗ nhảy là lỗi.

Với batch lớn, sort toàn bộ có chi phí nhớ/CPU/I/O; có thể dùng external sort hoặc partition/sort theo khóa khi cần.

### 13.2. Streaming: không thể đợi toàn bộ luồng để sort

Luồng không có điểm kết thúc tự nhiên. Muốn xử lý đúng:

1. Chọn/chuẩn hóa key.
2. Dùng source ordering hoặc version contract.
3. Giữ state theo khóa và biết phần việc nào đang pending.
4. Đặt giới hạn bộ đệm và chính sách gap timeout.
5. Checkpoint state cùng tiến độ nguồn.
6. Phát output có version/idempotency.
7. Theo dõi lateness/window độc lập với entity ordering.

**Không nên biến mọi out-of-order thành một danh sách chờ vô hạn**; đó là đổi một lỗi thứ tự thành rủi ro hết bộ nhớ.

### 13.3. Phân tán: scale theo khóa và xử lý hot key

Một chiến lược xử lý nhiều khóa là:

~~~mermaid
flowchart LR
    A["Events"] --> B["Normalize key"]
    B --> C["Partition by key"]
    C --> W0["Worker P0: state keys A,C,..."]
    C --> W1["Worker P1: state keys B,D,..."]
    W0 --> F["Merge / join / window result"]
    W1 --> F
    F --> S["Versioned sink"]
~~~

Khóa nóng (hot key) có thể làm một worker nghẽn. Nếu phải bảo toàn các lệnh `SET`/`ADD` của cùng khóa, không thể chỉ bẻ khóa đó ra nhiều worker rồi cộng state cục bộ theo ý thích.

Có thể song song các công đoạn **stateless** trước keyed state, hoặc chia theo subtask rồi **commit theo sequence**. Nếu nghiệp vụ chỉ yêu cầu tổng cộng các delta có tính kết hợp/giao hoán và có dedup, có thể partial aggregate; nhưng sự đúng đắn phụ thuộc loại toán tử và điều kiện.

## 14. Kiểm thử ordering và đối soát kết quả

### 14.1. Bất biến per-key

Với nguồn cam kết version liên tiếp bắt đầu 1, sau khi xử lý thành công tới version \(v\):

1. Tất cả các version `1..v` của khóa đã được áp dụng đúng **một lần**.
2. `lastVersion` chỉ tiến theo các version liên tiếp.
3. Không có pending version nhỏ hơn hoặc bằng `lastVersion`.
4. Replay cùng version/payload không đổi state.
5. Same-version conflict không tự ghi đè state.
6. Các phép tính không overflow và thỏa invariant (ví dụ `balance>=0`).
7. State sau replay khôi phục khớp state tính lại từ lịch sử hợp lệ.

### 14.2. Bất biến phân loại delivery

Với bộ ví dụ 14 lần nhận, sau khi mọi pending đã được áp dụng:

\[
N_{\mathrm{received}}=
N_{\mathrm{unique\ applied}}+
N_{\mathrm{duplicates}}+
N_{\mathrm{conflicts}}
\]

\[
14=11+2+1
\]

**Điều kiện:** mỗi lần nhận là một message được phân loại đúng ngữ nghĩa, không có invalid ngoài các nhóm trên và mọi unique event đã áp dụng. Nếu còn `PENDING`, phải đưa nó vào trạng thái chưa hoàn tất và **không đánh đồng** `bufferedInitially` với một loại terminal outcome riêng.

### 14.3. Bộ kiểm thử cần có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| A v1 rồi A v2 | Áp dụng đúng thứ tự |
| A v2 đến trước A v1 | Buffer, rồi drain v1/v2 theo thứ tự |
| B xen giữa các version của A | Không làm lệch state A |
| Hai lịch interleaving khác nhau nhưng per-key order giống | Final keyed state giống nhau |
| A v2 replay nguyên vẹn | Không cộng lại |
| A v2 trùng version nhưng payload khác | CONFLICT, không chọn theo arrival time |
| Sự kiện version thấp hơn, history đã hết hạn | STALE/UNKNOWN, không tuyên bố exact duplicate |
| V5 đến khi thiếu v3/v4 | PENDING/GAP, không nhảy state |
| Gap không thể khôi phục | INCOMPLETE/NEEDS_RESYNC, không publish final |
| ADD khiến state âm | Dừng theo contract, không mutate state sai |
| ADD vượt `long` | ArithmeticException/failed apply, không wraparound |
| Hai khóa có cùng version số | Không suy thứ tự giữa hai khóa |
| Hai broker partition có cùng offset số | Không suy global order |
| Source có multi-producer cạnh tranh | Kiểm tra producer/version authority |
| Parallel async cùng khóa | Không commit state sai thứ tự |
| Tăng số partition/rebalance | Migrate state và khóa ownership an toàn |
| Crash trước checkpoint | Replay không nhân đôi sink |
| Late event thuộc window cũ | Xử lý theo watermark/lateness và revision |
| Cross-key transfer | Chỉ final khi transaction/barrier đáp ứng invariant |
| Idle partition | Watermark/lag không kẹt vô hạn theo cấu hình engine |

### 14.4. Property-based và differential testing

Một bộ kiểm chứng mạnh có thể:

1. Tạo các chuỗi lệnh **đúng thứ tự cho từng khóa** và tính oracle tuần tự.
2. Trộn các chuỗi thành nhiều lịch đến khác nhau, có thể bổ sung replay.
3. Cho engine áp dụng theo per-key version.
4. So **state cuối** từng khóa với oracle, không chỉ so một tổng chung.
5. Cố ý tạo gap chưa lấp, same-version conflict, invalid và overflow; xác minh **không có trạng thái hoàn thành sai**.
6. Kiểm thử retry sau checkpoint và rebalance nếu chạy framework phân tán.

Không thể chỉ so `A+B=275` mà kết luận cả hai state đúng: `A=190,B=85` cũng cho tổng 275. Phải đối soát **đúng theo khóa và version**.

## 15. Giám sát ordering, độ trễ và tài nguyên

| Chỉ số | Ý nghĩa |
| --- | --- |
| `last_applied_version_by_key` hoặc thống kê gap | Tiến độ xử lý đúng thứ tự trong phạm vi khóa |
| `pending_keys`, `pending_events`, `pending_bytes` | Áp lực bộ đệm out-of-order |
| `gap_age_seconds`, `gap_recovery_count` | Mất event hay nguồn phát chậm |
| `duplicate_count`, `conflict_count`, `stale_count` | Chất lượng thứ tự, replay và version |
| `source_partition_lag`, `consumer_offset_lag` | Worker có theo kịp nguồn không |
| `event_time_lag`, `watermark_lag` | Tiến độ event-time và cửa sổ |
| `state_bytes`, `dedup_history_bytes` | Chi phí keyed state và retention |
| `hot_key_update_rate`, `partition_skew` | Dấu hiệu một khóa/worker quá nóng |
| `checkpoint_duration`, `recovery_time` | Khả năng phục hồi |
| `out_of_order_delivery_rate` | Tần suất nhận future version trước expected |
| `sink_version_conflict_count` | Downstream thấy snapshot/version bất nhất |
| `reconciliation_mismatch_count` | Kết quả khác oracle/snapshot nguồn |
| `backpressure_events`, `queue_depth` | Tốc độ downstream không theo kịp |

Không đưa raw `accountId`/`userId` vào nhãn metric cardinality cao hoặc log công khai. Có thể lưu tham chiếu/truy vấn kiểm toán tại nơi có phân quyền, và xuất chỉ số tổng hợp theo partition/service.

### 15.1. Backpressure và ordering có quan hệ thế nào?

Khi một khóa bị gap và hàng nghìn future events tiếp tục đến, buffer có thể tăng mạnh. Để không làm OOM:

- Giới hạn pending per key và tổng toàn worker.
- Gửi tín hiệu tạm dừng/điều tiết nguồn nếu được hỗ trợ.
- Lưu tạm bền vững với quota khi cần.
- Cảnh báo khi `gap_age` vượt ngưỡng.
- Không xóa tùy ý pending đã ack nhưng chưa áp dụng.

**Backpressure là vấn đề tài nguyên, còn gap là vấn đề đầy đủ/thứ tự dữ liệu.** Tăng heap có thể giúp đệm lâu hơn nhưng không chứng minh một version đang mất sẽ tự xuất hiện.

### 15.2. Hiệu năng của global order

Đo đồng thời:

- Throughput theo số partition và số khóa hoạt động.
- Latency end-to-end `eventTime → sink`, p95/p99.
- Thời gian chờ sequencer/barrier/transaction.
- Độ dài pending buffer và bộ nhớ state.
- Chi phí cross-partition fan-in/checkpoint.

Một lời khẳng định “global order chậm hơn 10 lần” không có cơ sở nếu chưa đo workload, công nghệ, độ phân tán và yêu cầu consistency cụ thể.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “Mọi sự kiện có timestamp là đã có global order.” | Timestamp có thể trùng, lệch đồng hồ hoặc phản ánh event time khác commit time. |
| “Có broker partition order nghĩa là mọi khóa đều đúng thứ tự nghiệp vụ.” | Cần producer/version/routing và xử lý downstream phù hợp. |
| “Offset P0=100 trước offset P1=200.” | Offset chỉ so được trong cùng phạm vi partition/stream. |
| “A v5 lớn hơn B v3 nên A xảy ra sau B.” | Entity version không so xuyên khóa. |
| “Hash theo key tự sửa thứ tự multi-producer.” | Hash đưa về một nơi; không xác định ai có quyền cấp sequence. |
| “Event nhận trước luôn phải áp dụng trước.” | Out-of-order và replay đòi version policy. |
| “ADD giao hoán nên không cần dedup.” | Replay vẫn làm tăng tổng; SET/DELETE lại phụ thuộc thứ tự. |
| “Per-key order tự bảo đảm transaction xuyên hai tài khoản.” | Cần thêm atomic commit/barrier/transaction semantics. |
| “Global order tự bảo đảm mọi reader chỉ thấy trạng thái giao dịch đầy đủ.” | Ordering không đồng nghĩa atomic visibility. |
| “Watermark là một global offset cho cả luồng.” | Watermark theo tiến độ event time, không phải log offset. |
| “Có gap thì cứ áp dụng version mới nhất.” | Có thể bỏ qua các lệnh `ADD`, correction hoặc transition bắt buộc. |
| “Version nhảy số chắc chắn đã mất event.” | Chỉ kết luận vậy khi hợp đồng cam kết version liên tiếp. |
| “Replay giống stale 100%.” | Stale có thể không có chữ ký lịch sử để chứng minh trùng nguyên vẹn. |
| “Chạy async sau khi đọc có thứ tự vẫn giữ thứ tự.” | Side effect có thể hoàn tất/commit sai thứ tự. |
| “Checkpoint offset tự bảo đảm state/sink exactly-once.” | Cần khôi phục nhất quán, idempotency hoặc transaction ở sink. |
| “Xóa state dedup sau TTL không ảnh hưởng ordering.” | Replay cũ có thể bị nhận là mới hoặc không thể xác minh. |
| “Một tổng cuối đúng chứng minh mọi khóa đúng.” | Hai khóa có thể sai bù trừ; cần đối soát theo từng khóa/version. |

## 17. Tự kiểm tra

### Câu hỏi

1. Phân biệt global total order, per-key order và per-partition order. Có thể so `P0 offset 90` với `P1 offset 140` không?
2. Vì sao `A v3` và `B v3` không cho biết sự kiện nào xảy ra trước?
3. Với `A: SET(100), ADD(20), SET(80)`, kết quả đúng là gì? Nếu đổi vị trí ADD và SET cuối, kết quả nào xuất hiện?
4. Hai lịch `A1,B1,A2,B2` và `B1,B2,A1,A2` có giữ per-key order không? Có nhất thiết có cùng running aggregate sau hai lần nhận không?
5. Thêm những điều kiện nào để partitioning theo `hash(key)` thực sự bảo đảm thứ tự xử lý theo khóa end-to-end?
6. Tại sao hai producer ghi cùng order có thể làm state sai dù broker giữ partition order?
7. Khi có `A v2` mà chưa có `A v1`, tại sao không được áp dụng ngay `ADD(20)`?
8. Nếu `A v7` đến trước `A v6`, engine ví dụ làm gì? Khi nào nó được phép áp dụng v7?
9. Sự kiện A v2 gửi lại với payload giống hệt khác gì A v2 có payload khác?
10. Nếu chỉ giữ `lastVersion=10` mà không có lịch sử A v2, có được khẳng định A v2 đến lại là exact duplicate không?
11. Nếu producer chỉ hứa `version` tăng đơn điệu, có được bắt buộc `nextVersion == lastVersion+1` không?
12. Một consumer nhận tuần tự nhưng xử lý cùng key bằng thread pool. Rủi ro ordering nào xảy ra?
13. Khi snapshot toàn hệ thống trải nhiều partition, vì sao chỉ lưu offset lớn nhất không đủ?
14. Tại sao một transaction chuyển tiền giữa A và B cần nhiều hơn per-key order? Global order có tự giải quyết atomicity không?
15. Với 14 delivery của ví dụ, có bao nhiêu sự kiện logic đã áp dụng, bao nhiêu duplicate và conflict? A và B cuối bằng bao nhiêu?
16. Nếu chỉ nhận 13 delivery, thiếu D-14, trạng thái completion của A có thể là gì và vì sao?
17. Event time 10:04 nhưng đến lúc 10:08 phải vào window nào nếu dùng event time? Watermark có khôi phục per-key ordering không?
18. Một event đã được nhận và buffer nhưng chưa áp dụng; có thể ack source rồi để buffer chỉ trong RAM không?
19. Khi tăng partition từ 4 lên 8, vì sao state migration/fencing quan trọng?
20. Nêu các kiểm thử và metric giúp chứng minh hệ thống không áp dụng event mất thứ tự hoặc nhân đôi.

### Gợi ý trả lời

1. Global order so được mọi event trong miền; per-key order chỉ cho từng entity; per-partition order theo dãy log partition. **Không** so offset khác partition trực tiếp.
2. Version được đánh số riêng cho mỗi entity; không có quan hệ toàn cục từ hai số ấy.
3. **80** theo thứ tự gốc; nếu đổi thành `SET(100), SET(80), ADD(20)` thì kết quả **100**.
4. Cả hai giữ thứ tự A và B; **running aggregate** ở mốc hai lần nhận có thể khác nếu sự kiện/giá trị đã áp dụng khác.
5. Routing cùng key ổn định, producer có ordering contract, broker giữ thứ tự partition và consumer không reorder side effects sau khi đọc.
6. Broker chỉ biết append order, không tự xác định thứ tự nghiệp vụ khi nhiều người ghi đồng thời; cần source/version authority hoặc concurrency control.
7. Vì chưa có trạng thái khởi tạo; ADD trên 0 không đại diện chuỗi lệnh thực tế của A.
8. **Buffer v7**; chỉ áp dụng sau khi **v6** được áp dụng và mọi phiên bản trước đó liên tiếp.
9. Payload giống là **DUPLICATE**, payload khác là **CONFLICT** theo cùng version/key, không tự ghi đè.
10. **Không.** Chỉ biết stale nếu version cũ hơn mà thiếu chữ ký để so nguyên vẹn.
11. **Không**, vì tăng đơn điệu không đồng nghĩa liên tiếp.
12. Tác vụ xử lý lệnh sau có thể commit trước lệnh trước, phá per-key state.
13. Vì cần vị trí đã xử lý **riêng cho mỗi partition** hoặc checkpoint/barrier nhất quán; max offset không mô tả tiến độ còn lại.
14. Cần transactional atomicity/barrier/cross-key coordination để tránh công bố một nửa chuyển tiền. **Global order không tự tạo atomicity.**
15. **11 sự kiện duy nhất đã áp dụng, 2 duplicate, 1 conflict**; A=**200**, B=**75**, tổng=**275**.
16. A ở **version 5**, value **85**, còn v7 pending. Không đủ v6 nên không được báo hoàn tất tới v7.
17. Thuộc `[10:00,10:05)` theo event time; watermark hỗ trợ tiến độ cửa sổ, **không sắp xếp lại** các phiên bản cùng khóa.
18. **Không an toàn** nếu pending chỉ trong RAM và ack làm nguồn không thể replay. Cần durable pending/checkpoint hoặc giữ khả năng phát lại.
19. Khóa có thể đổi owner trong khi message cũ/mới vẫn còn chạy; cần chuyển state, chặn writer cũ và bảo toàn trình tự.
20. Thử interleavings, duplicates, conflicts, gap, crash/rebalance, cross-key transaction; theo dõi pending, gap age, duplicate/conflict, lastAppliedVersion, checkpoint và đối soát theo từng khóa.

## Ghi nhớ

- **Global total order** đặt một thứ tự chung trên các sự kiện trong miền; **per-key order** chỉ bảo toàn các thao tác của từng entity. Hai yêu cầu có chi phí và phạm vi khác nhau.
- **Per-partition order có thể hỗ trợ per-key order** khi routing, producer sequencing, consumer processing và state commit cùng tôn trọng bảo đảm. Nó không tạo global order giữa các partition.
- **Event time, arrival time, entity version, source position và broker offset** có các miền ý nghĩa khác nhau, không thể dùng thay nhau.
- Với cập nhật phụ thuộc thứ tự như `SET`/`ADD`, phải xử lý **out-of-order/gap**, không dùng thời điểm nhận để quyết định ghi đè state.
- **Replay, stale và conflict** là các tình huống khác nhau; dedup cần đúng phạm vi và retention.
- **Per-key ordering không đủ** để bảo đảm giao dịch xuyên khóa hoặc snapshot đồng bộ; cần transaction/barrier/version phù hợp.
- Trong **batch, streaming và phân tán**, checkpoint, state, pending buffer, watermark, backpressure, retry và sink idempotency quyết định tính đúng đắn end-to-end.

Trong **DATA_PROCESSING**, thứ tự là một phần của hợp đồng dữ liệu và thuật toán, không phải chỉ là cách sắp xếp message để dễ đọc log. Khi thiết kế pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**, hãy luôn trả lời: **“Thứ tự được bảo đảm ở phạm vi nào?”, “Những sự kiện nào thực sự phụ thuộc nhau?”, “Nếu một bản ghi đến muộn, trùng hoặc thiếu thì state và kết quả cuối còn đúng không?”**
