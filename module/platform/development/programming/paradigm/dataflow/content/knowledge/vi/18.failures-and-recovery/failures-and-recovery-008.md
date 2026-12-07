# Phối hợp checkpoint giữa các nhánh và kênh đang truyền

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao một pipeline phân tán cần snapshot nhất quán trên nhiều toán tử, nhánh và kênh dữ liệu.
- Mô tả checkpoint barrier, checkpoint ID, source position và cách barrier đi qua dataflow graph.
- Phân tích **consistent cut** và lý do các toán tử nhiều input phải phối hợp barrier alignment.
- Trình bày aligned checkpoint: chặn input đã nhận barrier, đợi các input còn lại và snapshot state tại cùng một ranh giới logic.
- Phân biệt alignment delay, backpressure, channel state và unaligned checkpoint.
- Giải thích cách checkpoint xử lý broadcast, join, split, nhiều source và feedback edge.
- Phân biệt aligned/unaligned với synchronous/asynchronous snapshot.
- Khôi phục đồng bộ state, source offsets và in-flight records từ checkpoint hoàn tất.
- Thiết kế checkpoint và sink commit để đạt at-least-once hoặc exactly-once theo hợp đồng.
- Đọc các metric checkpoint và chẩn đoán alignment kéo dài, timeout, checkpoint size tăng hoặc recovery sai.

Trong **Dataflow Programming**, một luồng dữ liệu thường được chia thành nhiều nhánh chạy đồng thời. Một nhánh có thể chuẩn hóa dữ liệu, nhánh khác kiểm tra gian lận; sau đó một toán tử join hoặc aggregate kết hợp kết quả. Khi hệ thống cần chụp checkpoint, nó phải ghi lại một trạng thái tương thích của tất cả các nhánh và dữ liệu đang truyền giữa chúng.

Nếu mỗi nhánh tự chụp state ở một thời điểm tùy ý, kết quả khôi phục có thể bỏ sót hoặc xử lý trùng một số record. Ví dụ, nhánh A đã ghi nhận một giao dịch vào state, nhánh B chưa ghi nhận giao dịch tương ứng, nhưng snapshot của hai nhánh lại được ghép thành một checkpoint. Khi khôi phục, phép join hoặc aggregate có thể nhìn thấy trạng thái không thể xuất hiện trong một lần chạy hợp lệ.

Checkpoint barrier cung cấp một ranh giới logic để phối hợp snapshot. Với các toán tử có nhiều input, runtime phải xử lý barrier đến từ từng channel. Nếu các barrier đến lệch thời gian, runtime cần chờ và căn chỉnh chúng, hoặc chụp thêm trạng thái của dữ liệu đang nằm trong channel.

## 1. Bài toán checkpoint trên dataflow có nhiều nhánh

Xét pipeline xử lý đơn hàng:

```mermaid
flowchart TD
    SRC["Order source"] --> SPLIT["Route events"]
    SPLIT --> A["Branch A: enrich customer"]
    SPLIT --> B["Branch B: fraud checks"]
    A --> JOIN["Join by orderId"]
    B --> JOIN
    JOIN --> AGG["Update order state"]
    AGG --> SINK["Transactional sink"]
```

Hai nhánh A và B nhận các record liên quan đến cùng đơn hàng nhưng xử lý bằng logic và tốc độ khác nhau. Join cần kết hợp kết quả của cả hai nhánh.

Giả sử source phát:

1. Order O-17.
2. Order O-18.
3. Checkpoint barrier C-42.
4. Order O-19.

Barrier C-42 đánh dấu ranh giới giữa phần dữ liệu thuộc checkpoint và phần dữ liệu sau checkpoint. Mỗi nhánh phải xử lý các record trước barrier theo đúng thứ tự channel, snapshot state của mình tại ranh giới đó và chuyển barrier đến downstream.

Nếu nhánh A nhận barrier sớm trong khi nhánh B còn xử lý dữ liệu trước barrier, join không thể snapshot ngay. Nó phải chờ nhánh B đến cùng checkpoint ID, hoặc dùng cơ chế snapshot cả dữ liệu đang nằm trong channel.

### 1.1. Thành phần của một checkpoint

Một checkpoint phân tán thường liên quan đến:

- **Checkpoint ID:** định danh duy nhất cho một lần snapshot.
- **Source position:** offset, sequence, split position hoặc cursor đã được tiêu thụ.
- **Operator state:** state nội bộ của từng subtask tại ranh giới checkpoint.
- **Channel state:** dữ liệu đang in-flight giữa các operator nếu cơ chế checkpoint yêu cầu snapshot chúng.
- **Sink state/transaction:** thông tin cần để commit hoặc abort output tương ứng.
- **Checkpoint metadata:** mapping operator/subtask, state handle và thông tin điều phối để restore.

Checkpoint chỉ được xem là hoàn tất khi coordinator nhận đủ acknowledgement và lưu metadata cần thiết theo semantics của runtime. Một subtask snapshot thành công không có nghĩa toàn graph đã có checkpoint hoàn chỉnh.

## 2. Consistent cut và ranh giới logic

Một snapshot phân tán cần tạo ra một **consistent cut**: trạng thái của các process và channel phải tương ứng với một lịch sử thực thi hợp lệ.

Trong dataflow, có thể hình dung cut là ranh giới chia record thành hai nhóm:

- Record trước ranh giới đã được tính vào state của checkpoint.
- Record sau ranh giới chưa được tính vào state đó, hoặc được ghi lại trong channel state để có thể tiếp tục sau khi restore.

### 2.1. Vì sao snapshot tùy ý gây sai?

Giả sử source gửi event X đến hai nhánh:

- Nhánh A đã xử lý X và tăng counter lên 1.
- Nhánh B chưa xử lý X vì record còn trong channel.

Nếu snapshot A sau khi xử lý X nhưng snapshot B trước khi xử lý X, trạng thái kết hợp có thể không phản ánh một điểm nhất quán của pipeline. Sau restore, join có thể chỉ có một phía của event X hoặc xử lý lại một phía mà không xử lý phía còn lại.

Checkpoint cần bảo đảm ranh giới ở hai phía của channel nhất quán. Aligned checkpoint làm điều này bằng barrier và chờ các input cùng đến ranh giới. Unaligned checkpoint giữ thêm dữ liệu in-flight trong channel state.

### 2.2. Mối liên hệ với distributed snapshot

Ý tưởng consistent cut tương tự nguyên tắc snapshot phân tán: ghi nhận state cục bộ của các thành phần và thông tin message đang truyền sao cho việc khôi phục không làm mất quan hệ nhân quả.

Trong stream processor, checkpoint barrier là cơ chế runtime đưa ranh giới này đi qua topology. Người phát triển thường không tự chèn barrier vào từng record nghiệp vụ; source, operator runtime và checkpoint coordinator phối hợp việc đó.

## 3. Checkpoint barrier hoạt động thế nào?

Khi coordinator kích hoạt checkpoint C:

1. Coordinator cấp checkpoint ID và yêu cầu các source tham gia.
2. Source chụp vị trí đầu vào cần thiết, chẳng hạn offset hoặc split position.
3. Source phát barrier C vào các output channel theo đúng thứ tự với record.
4. Operator nhận barrier, căn chỉnh các input nếu cần, snapshot state và chuyển barrier xuống downstream.
5. Sink tham gia snapshot/commit theo giao thức được hỗ trợ.
6. Các task gửi acknowledgement về coordinator.
7. Khi đủ acknowledgement và metadata được lưu bền, checkpoint C được đánh dấu hoàn tất.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source
    participant A as Branch A
    participant B as Branch B
    participant J as Join
    participant K as Sink
    C->>S: Trigger checkpoint C
    S->>S: Snapshot source position
    S->>A: Records before C, then barrier C
    S->>B: Records before C, then barrier C
    A->>J: Process records, then barrier C
    B->>J: Process records, then barrier C
    J->>J: Align barriers and snapshot state
    J->>K: Forward barrier C
    K->>C: Acknowledge snapshot
    A->>C: Acknowledge snapshot
    B->>C: Acknowledge snapshot
    J->>C: Acknowledge snapshot
    C->>C: Mark checkpoint C complete
```

Đây là luồng khái niệm; thứ tự acknowledgement thực tế có thể khác. Điều quan trọng là coordinator chỉ công bố checkpoint hoàn tất khi mọi thành phần bắt buộc đã tham gia và metadata có thể khôi phục được.

### 3.1. Barrier đi theo thứ tự record

Trên một channel FIFO, barrier được đặt sau các record thuộc phần trước checkpoint. Operator không được xử lý record sau barrier như thể chúng thuộc state trước checkpoint.

Khi barrier đã đi qua một output channel, downstream biết rằng các record trước barrier trên channel đó đã được gửi trước ranh giới C. Với toán tử nhiều input, phải đợi barrier tương ứng từ tất cả input channel để tạo snapshot aligned.

### 3.2. Cùng checkpoint ID trên mọi nhánh

Các nhánh của cùng một checkpoint phải phối hợp theo cùng ID. Nếu một nhánh xử lý barrier C-42 còn nhánh khác snapshot C-43, runtime không thể ghép tùy ý hai state đó thành một checkpoint.

Một checkpoint có thể bị hủy hoặc bị thay thế bởi checkpoint mới hơn tùy coordinator policy. State handle của checkpoint chưa hoàn tất không được dùng như một snapshot toàn cục đã commit.

## 4. Aligned checkpoint và barrier alignment

**Aligned checkpoint** căn chỉnh barrier của các input channel trước khi snapshot operator state.

Giả sử một join subtask có hai input:

- Input 0 nhận barrier C-42 sớm.
- Input 1 vẫn còn record trước C-42 đang được xử lý.

Khi barrier đến input 0, runtime tạm ngừng đọc input 0. Input 1 tiếp tục chạy để xử lý record trước barrier. Khi barrier C-42 đến input 1, cả hai input đã ở cùng ranh giới. Runtime snapshot state của join rồi chuyển barrier xuống downstream.

```mermaid
flowchart TD
    A["Barrier C arrives on input 0"] --> BLOCK["Block input 0"]
    BLOCK --> WAIT["Continue consuming input 1"]
    WAIT --> B["Barrier C arrives on input 1"]
    B --> ALIGN["All inputs aligned"]
    ALIGN --> SNAP["Snapshot operator state"]
    SNAP --> FORWARD["Forward barrier downstream"]
    FORWARD --> RELEASE["Unblock inputs"]
```

### 4.1. Trình tự căn chỉnh

Với operator có N input channel:

1. Nhận barrier C trên channel đầu tiên.
2. Đánh dấu channel đó đã đến checkpoint C và tạm ngừng nhận record tiếp theo trên channel này.
3. Tiếp tục xử lý các channel chưa nhận barrier C.
4. Khi barrier C đến channel cuối cùng, tất cả input đã đạt cùng ranh giới.
5. Snapshot state của operator.
6. Chuyển barrier C đến các output channel.
7. Mở lại các input đã bị chặn và tiếp tục xử lý record đang chờ.

Nếu một input có nhiều physical channels, việc căn chỉnh thường được thực hiện theo các channel liên quan đến subtask đó, không chỉ theo tên logical input.

### 4.2. Ví dụ join hai nhánh

Giả sử nhánh A nhanh hơn nhánh B:

| Thời điểm | Input A | Input B | Hành động của join |
| --- | --- | --- | --- |
| T1 | Barrier C đến | Đang xử lý record trước C | Chặn A, tiếp tục B |
| T2 | A có record sau C đang chờ | Record trước C tiếp tục đến | Không xử lý record sau C trên A |
| T3 | A vẫn chờ | Barrier C đến B | Hai input đã aligned |
| T4 | — | — | Snapshot join state và forward barrier |
| T5 | A được mở | B được mở | Tiếp tục xử lý record sau C |

Nếu join snapshot trước T3, nó có thể ghi state không nhất quán giữa hai input. Nếu đợi T3, nó giữ được cut nhất quán nhưng phải chờ input chậm.

### 4.3. Barrier alignment time

Alignment time là thời gian operator phải chờ kể từ khi barrier đầu tiên đến cho đến khi barrier cuối cùng cần thiết đến.

Nó phụ thuộc vào:

- Chênh lệch tốc độ giữa các input.
- Backpressure ở upstream/downstream.
- Network congestion và buffer availability.
- Skew giữa các partition.
- Thời gian xử lý record còn lại trước barrier.
- Số input channel phải căn chỉnh.

Một channel rất chậm có thể làm cả operator chờ dù các channel khác đã đến barrier. Đây là lý do checkpoint duration có thể tăng khi pipeline có data skew hoặc downstream nghẽn.

## 5. Nhánh, fan-out, join và broadcast

Checkpoint phải đi qua mọi nhánh của topology có tham gia vào state kết quả.

### 5.1. Fan-out và split

Khi một operator phát record sang nhiều output, barrier của checkpoint cũng phải được chuyển qua các output channel theo quy tắc của runtime. Nhánh không nhận record nghiệp vụ trong một khoảng thời gian vẫn phải có cách thể hiện tiến độ checkpoint; nếu không, downstream có thể chờ barrier vô hạn.

Với split/select, mỗi record chỉ đi đến nhánh phù hợp nhưng checkpoint barrier phải được xử lý theo topology, không phụ thuộc việc nhánh có nhận record nghiệp vụ ở thời điểm đó hay không.

### 5.2. Join nhiều input

Join giữ state từ nhiều input để ghép record. Barrier alignment bảo đảm snapshot của join phản ánh một ranh giới tương thích giữa các input. Nếu join có state lớn, thời gian snapshot và alignment có thể đáng kể.

Khi restore, join cần khôi phục state cùng checkpoint ID và tiếp tục đọc từng input từ source position tương ứng. Không nên khôi phục input A từ checkpoint mới hơn input B nếu chúng cùng tạo nên một state join.

### 5.3. Broadcast state

Với broadcast, một record cấu hình có thể được gửi đến nhiều subtask. Mỗi subtask giữ bản state cục bộ của dữ liệu broadcast. Checkpoint cần bảo đảm state broadcast và state xử lý record thường được snapshot tại ranh giới tương thích.

Nếu một nhánh nhận policy update trước barrier còn nhánh khác nhận sau barrier, snapshot không phối hợp có thể khiến các subtask dùng policy khác nhau sau restore. Barrier ordering và checkpoint alignment giúp các bản state được phục hồi nhất quán theo cùng checkpoint.

### 5.4. Feedback edge và vòng lặp

Trong dataflow có feedback loop, record có thể quay lại operator đã chạy trước đó. Checkpoint phải xét cả dữ liệu đang nằm trên feedback channel. Nếu bỏ qua channel này, record đã được tạo nhưng chưa quay lại vòng xử lý có thể bị mất hoặc phát lại sai số lần.

Runtime có thể cần cơ chế barrier/epoch đặc biệt cho vòng lặp hoặc giới hạn topology được hỗ trợ. Không nên giả định mọi engine đều xử lý cyclic graph giống DAG thông thường; cần xác minh semantics checkpoint của framework cụ thể.

## 6. Backpressure và chi phí của aligned checkpoint

Trong aligned checkpoint, input đã nhận barrier bị tạm ngừng cho đến khi các input còn lại cũng nhận barrier. Các record đến trên input bị chặn phải được giữ trong buffer hoặc queue.

Nếu alignment kéo dài:

- Buffer của channel bị chặn có thể tăng.
- Upstream có thể bị backpressure.
- Barrier tiếp theo hoặc checkpoint mới có thể phải chờ.
- Latency của record tăng.
- Checkpoint có nguy cơ vượt timeout.

### 6.1. Một tình huống thường gặp

Nhánh A xử lý nhanh và nhận barrier C ngay. Nhánh B gọi dịch vụ ngoài nên chậm. Join đã chặn A nhưng phải tiếp tục chờ B. Trong lúc đó, dữ liệu mới từ A tích lũy trong network buffer hoặc bị backpressure truyền ngược lên source.

Đây không nhất thiết là deadlock. Có thể chỉ là alignment chậm do một input chậm. Cần xem barrier có tiếp tục tiến trên input còn lại hay không, queue có tăng không và operator có đang bị block bởi một tài nguyên khác không.

### 6.2. Tách alignment time khỏi snapshot write time

Checkpoint duration có thể gồm nhiều pha:

- Start delay: thời gian từ trigger đến lúc task bắt đầu xử lý checkpoint.
- Alignment: thời gian chờ barrier trên các input.
- Synchronous snapshot: thời gian tạo snapshot handle/copy state đồng bộ.
- Asynchronous persistence: thời gian ghi state ra storage bất đồng bộ.
- Acknowledgement/coordination: thời gian hoàn tất và lưu metadata.

Nếu chỉ nhìn tổng duration, khó xác định checkpoint chậm do input lệch, state lớn, storage chậm hay coordinator.

## 7. Unaligned checkpoint và channel state

Khi barrier alignment kéo dài do backpressure, một số runtime hỗ trợ **unaligned checkpoint**. Thay vì đợi mọi input channel đến barrier trước khi tiếp tục checkpoint, runtime ghi lại cả dữ liệu đang in-flight trong network channel.

Một unaligned checkpoint thường snapshot:

- Operator state tại ranh giới checkpoint.
- Source position.
- Channel state chứa record đang nằm trong buffer/channel và cần được xử lý sau restore.
- Metadata cần để liên kết channel state với input/output tương ứng.

```mermaid
flowchart TD
    TRIGGER["Checkpoint barrier arrives"] --> SNAP["Snapshot operator state"]
    TRIGGER --> CHANNEL["Capture in-flight channel data"]
    SNAP --> META["Store state handles + metadata"]
    CHANNEL --> META
    META --> COMPLETE["Complete consistent checkpoint"]
```

### 7.1. Aligned và unaligned khác nhau ở đâu?

| Tiêu chí | Aligned checkpoint | Unaligned checkpoint |
| --- | --- | --- |
| Cách xử lý input | Chặn input đã nhận barrier, chờ các input còn lại | Có thể tiến hành checkpoint mà không chờ alignment hoàn tất |
| In-flight records | Thường được xử lý trước snapshot hoặc vẫn nằm sau barrier trong buffer runtime | Được ghi vào channel state để khôi phục |
| Alignment delay | Có thể cao khi một input chậm | Giảm thời gian chờ alignment |
| Kích thước checkpoint | Thường không phải lưu toàn bộ dữ liệu channel đang chờ alignment | Có thể lớn hơn do chứa channel state |
| Restore | Khôi phục operator/source state theo checkpoint | Khôi phục thêm channel state và phát lại in-flight records |
| Phù hợp | Tải cân bằng, alignment nhanh | Backpressure kéo dài hoặc input lệch mạnh |

Unaligned checkpoint vẫn phải tạo consistent cut. Nó không có nghĩa “mỗi nhánh chụp bất cứ lúc nào” hoặc chấp nhận state không nhất quán. Runtime bảo toàn các record in-flight bằng channel state.

### 7.2. Đánh đổi của unaligned checkpoint

Ưu điểm:

- Giảm thời gian chờ barrier alignment khi một channel bị nghẽn.
- Có thể giúp checkpoint tiến triển trong lúc backpressure kéo dài.
- Giảm nguy cơ checkpoint timeout chỉ vì barrier phải đợi một lượng lớn dữ liệu đang xếp hàng.

Đánh đổi:

- Checkpoint có thể lớn hơn vì phải lưu channel state.
- Ghi checkpoint tiêu tốn thêm network, disk và storage.
- Restore phải đọc và phục hồi các record in-flight.
- Nếu backlog rất lớn, channel state có thể làm checkpoint nặng và recovery lâu.
- Không phải operator, connector hoặc runtime nào cũng hỗ trợ mọi chế độ unaligned.

Unaligned checkpoint không chữa được bottleneck xử lý lâu dài. Nếu tốc độ input liên tục cao hơn năng lực downstream, backlog vẫn tăng; cần giải quyết capacity, partitioning hoặc backpressure.

### 7.3. Channel state khi restore

Khi khôi phục từ unaligned checkpoint, runtime phải đưa channel state về đúng input channel và đúng thứ tự tương đối theo semantics đã snapshot. Các record này tiếp tục được xử lý cùng operator state và source position tương ứng.

Nếu chỉ restore operator state mà bỏ channel state, một số record đã rời source nhưng chưa được áp dụng vào operator state có thể biến mất. Nếu replay chúng từ source đồng thời cũng restore channel copy, record có thể bị xử lý trùng. Vì vậy channel state, source offsets và operator state phải được restore như một checkpoint thống nhất.

## 8. Aligned/unaligned và synchronous/asynchronous là hai trục khác nhau

Hai cặp thuật ngữ thường bị nhầm:

- **Aligned vs unaligned** mô tả cách runtime xử lý barrier và dữ liệu đang nằm trên channel.
- **Synchronous vs asynchronous snapshot** mô tả cách tạo snapshot và ghi state.

Sau khi operator đạt ranh giới snapshot, runtime có thể tạo snapshot handle hoặc copy-on-write đồng bộ, rồi ghi state ra storage bất đồng bộ. Cách ghi bất đồng bộ không tự động biến aligned checkpoint thành unaligned checkpoint.

Ví dụ:

1. Aligned checkpoint đợi tất cả input barrier.
2. Operator chụp state nhất quán.
3. Runtime trả task về xử lý trong khi phần state đã chụp được ghi xuống storage ở background.

Đây vẫn là aligned checkpoint dù persistence diễn ra asynchronous.

Một số state backend còn hỗ trợ incremental checkpoint: chỉ ghi các segment/state file mới hoặc thay đổi. Incremental snapshot là tối ưu hóa lưu trữ, độc lập với câu hỏi barrier có aligned hay không.

## 9. Checkpoint coordinator và vòng đời checkpoint

Coordinator điều phối checkpoint ID, trigger, timeout, acknowledgement và trạng thái hoàn tất.

### 9.1. Các trạng thái khái niệm

| Trạng thái | Ý nghĩa |
| --- | --- |
| Triggered | Coordinator đã bắt đầu checkpoint |
| In progress | Barrier đang đi qua graph và các task đang snapshot |
| Acknowledged | Một task đã báo snapshot thành công |
| Completed | Đủ acknowledgement và metadata cần thiết đã được lưu |
| Failed | Một task lỗi, timeout hoặc snapshot thất bại |
| Cancelled/subsumed | Checkpoint bị hủy hoặc được checkpoint mới thay thế theo policy |

Tên trạng thái cụ thể tùy engine. Điểm quan trọng là chỉ checkpoint hoàn tất mới là điểm khôi phục đáng tin cậy theo hợp đồng của runtime.

### 9.2. Vì sao phải đợi tất cả nhánh?

Một DAG có thể có nhiều sink hoặc nhiều nhánh stateful. Nếu checkpoint chỉ hoàn tất khi nhánh A ack nhưng nhánh B chưa snapshot, coordinator không thể khẳng định toàn graph có một điểm khôi phục thống nhất.

Checkpoint coordinator thường theo dõi acknowledgement từ các task thuộc checkpoint. Khi task fail hoặc timeout, checkpoint có thể thất bại và runtime thử lại ở checkpoint sau.

### 9.3. Storage và metadata

State file có thể đã được ghi nhưng checkpoint vẫn chưa hoàn tất nếu metadata chưa commit. Ngược lại, metadata trỏ tới state handle không còn tồn tại cũng làm checkpoint không thể restore.

Do đó cần bảo đảm:

- State storage có độ bền và quyền truy cập phù hợp.
- Metadata được lưu bền trước khi công bố completed.
- Cleanup không xóa state còn được checkpoint completed tham chiếu.
- Retention giữ đủ số checkpoint để phục hồi theo yêu cầu.

## 10. Khôi phục sau lỗi từ checkpoint

Khi một task hoặc worker lỗi, runtime thường phục hồi từ checkpoint completed gần nhất theo policy:

1. Chọn checkpoint completed có thể restore.
2. Khôi phục state của tất cả operator/subtask từ cùng checkpoint ID.
3. Khôi phục source offsets/splits/cursors.
4. Với unaligned checkpoint, khôi phục channel state và các record in-flight.
5. Khởi chạy lại topology và tiếp tục xử lý record sau ranh giới checkpoint.
6. Hoàn tất sink transaction hoặc replay output theo semantics đã cấu hình.

```mermaid
flowchart TD
    FAIL["Task / worker failure"] --> SELECT["Select latest completed checkpoint"]
    SELECT --> RESTORE["Restore operator state"]
    SELECT --> SOURCE["Restore source positions"]
    SELECT --> CHANNEL["Restore channel state if present"]
    RESTORE --> RESTART["Restart tasks"]
    SOURCE --> RESTART
    CHANNEL --> RESTART
    RESTART --> REPLAY["Replay / continue records"]
    REPLAY --> SINK["Commit output according to sink protocol"]
```

### 10.1. Không ghép state từ checkpoint khác nhau

Giả sử nhánh A có checkpoint C-10 hoàn tất và nhánh B mới chỉ có C-11 đang ghi dở. Không được khôi phục A từ C-10 và B từ state tạm của C-11 rồi coi đó là một graph nhất quán.

Restore phải dùng một checkpoint completed thống nhất, bao gồm các state handle, source position và channel state thuộc cùng checkpoint ID.

### 10.2. Incomplete checkpoint

Checkpoint chưa hoàn tất có thể có một số state file hoặc acknowledgement nhưng chưa tạo được global recovery point. Runtime thường bỏ qua hoặc cleanup phần checkpoint đó theo policy và quay lại checkpoint completed trước.

Không nên tự chọn state file mới nhất của từng operator để restore độc lập. Làm vậy có thể ghép các thời điểm không tương thích.

## 11. Checkpoint và delivery semantics

Checkpoint là nền tảng cho recovery, nhưng không tự động bảo đảm mọi side effect bên ngoài chỉ xảy ra một lần.

### 11.1. At-least-once

Nếu checkpoint C lưu source offset trước khi một record được xác nhận ở sink, sau recovery record đó có thể được replay. Sink có thể nhìn thấy duplicate nếu không có deduplication.

At-least-once phù hợp khi downstream chịu được duplicate hoặc ứng dụng có idempotency key.

### 11.2. Exactly-once

Exactly-once observable result thường cần phối hợp:

- Source có thể replay từ checkpointed position.
- Operator state và source position được snapshot nhất quán.
- Sink có transaction/commit protocol hoặc thao tác idempotent phù hợp.
- Commit output chỉ được công bố theo checkpoint đã hoàn tất.

Một cách triển khai phổ biến là two-phase commit:

1. Pre-commit: sink chuẩn bị output gắn với checkpoint C.
2. Coordinator đánh dấu checkpoint C completed.
3. Commit: sink công bố transaction của C.
4. Khi recovery, transaction thuộc checkpoint chưa hoàn tất được abort hoặc xử lý theo protocol; transaction của checkpoint completed được commit/khôi phục đúng cách.

Chi tiết giao thức phụ thuộc connector và sink. Một database sink không có transaction coordination hoặc idempotency có thể vẫn tạo duplicate dù operator có checkpoint.

### 11.3. Exactly-once không có nghĩa operator chỉ chạy một lần

Sau failure, một record có thể được thực thi lại trong runtime. Exactly-once nói về kết quả quan sát được và trạng thái commit theo hợp đồng, không phải số lần hàm Java được gọi. Code operator vẫn nên thuần hoặc có side effect idempotent.

## 12. Java 17: mô phỏng barrier alignment trên toán tử hai input

Ví dụ sau mô phỏng một operator có hai input channel. Khi barrier C-7 đến input 0, operator chặn input đó. Record đến tiếp theo trên input 0 được giữ trong buffer; input 1 vẫn tiếp tục xử lý. Khi barrier C-7 đến input 1, operator snapshot state, mở lại các input và xử lý các record đã buffer.

```java
import java.util.ArrayDeque;
import java.util.List;

public class BarrierAlignmentDemo {
    enum Type { DATA, BARRIER }

    record Event(Type type, int checkpointId, long value) {
        static Event data(long value) {
            return new Event(Type.DATA, -1, value);
        }

        static Event barrier(int checkpointId) {
            return new Event(Type.BARRIER, checkpointId, 0);
        }
    }

    private final boolean[] blocked;
    private final boolean[] barrierSeen;
    private final List<ArrayDeque<Event>> pending;

    private int activeCheckpoint = -1;
    private long processedCount;
    private long sum;

    public BarrierAlignmentDemo(int inputCount) {
        if (inputCount < 2) {
            throw new IllegalArgumentException("Use at least two inputs");
        }
        blocked = new boolean[inputCount];
        barrierSeen = new boolean[inputCount];

        var queues = new java.util.ArrayList<ArrayDeque<Event>>();
        for (int i = 0; i < inputCount; i++) {
            queues.add(new ArrayDeque<>());
        }
        pending = List.copyOf(queues);
    }

    public void accept(int input, Event event) {
        if (input < 0 || input >= blocked.length) {
            throw new IllegalArgumentException("Invalid input index");
        }

        if (blocked[input]) {
            pending.get(input).addLast(event);
            System.out.printf("buffer input %d: %s%n", input, event);
            return;
        }
        handle(input, event);
    }

    private void handle(int input, Event event) {
        if (event.type() == Type.DATA) {
            processedCount++;
            sum += event.value();
            System.out.printf(
                "process input %d value=%d count=%d sum=%d%n",
                input, event.value(), processedCount, sum
            );
            return;
        }

        if (activeCheckpoint == -1) {
            activeCheckpoint = event.checkpointId();
        }
        if (event.checkpointId() != activeCheckpoint) {
            throw new IllegalStateException("Unexpected checkpoint barrier");
        }

        blocked[input] = true;
        barrierSeen[input] = true;
        System.out.printf(
            "barrier %d arrived on input %d%n",
            event.checkpointId(), input
        );

        if (allBarriersSeen()) {
            completeCheckpoint();
        }
    }

    private boolean allBarriersSeen() {
        for (boolean seen : barrierSeen) {
            if (!seen) {
                return false;
            }
        }
        return true;
    }

    private void completeCheckpoint() {
        int completedId = activeCheckpoint;
        System.out.printf(
            "SNAPSHOT checkpoint=%d count=%d sum=%d%n",
            completedId, processedCount, sum
        );

        activeCheckpoint = -1;
        for (int i = 0; i < blocked.length; i++) {
            blocked[i] = false;
            barrierSeen[i] = false;
        }

        // Records buffered after a barrier belong after this snapshot.
        for (int i = 0; i < blocked.length; i++) {
            var queue = pending.get(i);
            while (!blocked[i] && !queue.isEmpty()) {
                handle(i, queue.removeFirst());
            }
        }
    }

    public static void main(String[] args) {
        var operator = new BarrierAlignmentDemo(2);

        operator.accept(0, Event.data(10));
        operator.accept(0, Event.barrier(7));
        operator.accept(0, Event.data(100));

        operator.accept(1, Event.data(20));
        operator.accept(1, Event.barrier(7));

        operator.accept(1, Event.data(200));
        System.out.printf(
            "FINAL count=%d sum=%d%n",
            operator.processedCount, operator.sum
        );
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac BarrierAlignmentDemo.java
java BarrierAlignmentDemo
```

Điểm cần quan sát:

- Sau barrier trên input 0, record 100 được buffer chứ chưa cộng vào state.
- Input 1 vẫn xử lý record 20 vì barrier của input 1 chưa đến.
- Khi barrier C-7 đến input 1, snapshot ghi nhận count = 2 và sum = 30.
- Sau snapshot, record 100 được drain từ buffer; record 200 tiếp tục được xử lý sau đó.

**Giới hạn:** đây là mô phỏng state machine trong một JVM, không phải implementation checkpoint production. Nó không có network channel, coordinator, durable state backend, timeout, cancellation, checkpoint acknowledgement hoặc channel-state persistence. Runtime thật còn phải phối hợp nhiều subtask và nhiều output channel, quản lý checkpoint ID liên tiếp và xử lý failure trong lúc snapshot.

## 13. Quan sát checkpoint và chẩn đoán

Nên theo dõi checkpoint theo ID và theo operator/subtask:

| Metric | Ý nghĩa |
| --- | --- |
| `checkpoint_start_delay` | Thời gian từ trigger đến khi task bắt đầu checkpoint |
| `checkpoint_alignment_duration` | Thời gian đợi các input barrier căn chỉnh |
| `checkpoint_sync_duration` | Thời gian tạo snapshot đồng bộ |
| `checkpoint_async_duration` | Thời gian ghi snapshot bất đồng bộ |
| `checkpoint_bytes` | Dung lượng state được lưu |
| `checkpoint_channel_bytes` | Dung lượng channel state của unaligned checkpoint |
| `checkpoint_ack_duration` | Thời gian task hoàn tất và gửi acknowledgement |
| `checkpoint_duration` | Tổng thời gian từ trigger đến completed/failed |
| `checkpoint_failures_total` | Số checkpoint thất bại |
| `checkpoint_timeout_total` | Số checkpoint timeout |
| `last_completed_checkpoint_age` | Tuổi của checkpoint completed gần nhất |
| `source_lag` | Độ trễ đọc source/partition |
| `backpressured_time_ratio` | Tỷ lệ thời gian task bị downstream backpressure |

Tên metric tùy runtime. Cần xem đồng thời checkpoint ID, operator, subtask và input channel; metric tổng toàn job có thể che khuất một partition chậm.

### 13.1. Cách đọc dấu hiệu

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Alignment duration cao | Input channel lệch tốc độ, backpressure hoặc hot partition | So sánh barrier arrival và queue từng input |
| Sync snapshot cao | State lớn hoặc copy/snapshot tốn thời gian | Kiểm tra state size, backend và operator |
| Async duration cao | Storage chậm, network/storage throttling | Kiểm tra throughput và latency của checkpoint storage |
| Channel bytes tăng mạnh | Unaligned checkpoint đang chụp nhiều in-flight data | Kiểm tra backlog và backpressure dài hạn |
| Checkpoint timeout lặp lại | Task chậm, barrier không tiến, storage hoặc coordinator nghẽn | Xác định pha chậm trước khi tăng timeout |
| Checkpoint completed nhưng restore lâu | State/channel snapshot lớn hoặc nhiều file | Kiểm tra restore throughput và state layout |
| Một subtask luôn ack cuối | Data skew, hot key hoặc I/O chậm | So sánh busy time, lag và input partition |

### 13.2. Không chỉ tăng timeout

Tăng checkpoint timeout có thể giúp một job có state lớn hoàn tất, nhưng không giải quyết alignment bị chặn bởi downstream lâu dài hoặc storage không đủ throughput. Trước khi tăng timeout, hãy xác định checkpoint chậm ở start delay, alignment, snapshot hay acknowledgement.

Nếu alignment cao do backpressure, cân nhắc xử lý bottleneck, rebalance partition, tăng năng lực operator chậm hoặc dùng unaligned checkpoint nếu runtime hỗ trợ và channel state có thể được lưu/restore an toàn.

## 14. Quy trình thiết kế checkpoint cho graph nhiều nhánh

1. **Vẽ topology:** liệt kê source, branch, fan-out, join, broadcast, feedback edge và sink.
2. **Xác định stateful operator:** state nào phải snapshot và state nào có thể tái tạo từ source?
3. **Xác định source position:** offset/split/cursor nào phải gắn với checkpoint ID?
4. **Chọn checkpoint mode:** aligned hay unaligned dựa trên alignment delay, backpressure, checkpoint size và hỗ trợ runtime.
5. **Kiểm tra multi-input:** join/operator nào phải chờ barrier từ nhiều channel?
6. **Kiểm tra channel state:** unaligned checkpoint có lưu/restore đầy đủ in-flight records không?
7. **Xác định sink protocol:** at-least-once, idempotent write hay transactional exactly-once?
8. **Đặt interval/timeout/retention:** cân bằng overhead checkpoint, RPO, storage và recovery time.
9. **Thử failure:** kill worker giữa alignment, giữa snapshot, sau ack nhưng trước complete và trong sink commit.
10. **Xác minh restore:** tất cả nhánh dùng cùng checkpoint ID, source replay đúng và không mất/nhân đôi output theo hợp đồng.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Snapshot mỗi nhánh ở thời điểm tùy ý | State các nhánh không tạo thành consistent cut | Dùng barrier cùng checkpoint ID |
| Chỉ chụp operator state, bỏ source offsets | Restore không biết tiếp tục đọc từ đâu | Snapshot source position cùng checkpoint |
| Coi barrier đầu tiên là đủ cho multi-input | Một input vẫn còn record trước checkpoint | Đợi barrier trên mọi input channel hoặc snapshot channel state |
| Chặn input nhưng không quản lý buffer | Buffer tăng, có thể cạn memory | Theo dõi alignment và giới hạn buffer |
| Dùng unaligned nhưng bỏ channel state khi restore | Mất in-flight records | Restore channel state cùng operator/source state |
| Ghép state từ hai checkpoint ID khác nhau | Trạng thái graph không nhất quán | Restore từ một completed checkpoint thống nhất |
| Coi async snapshot là unaligned checkpoint | Chọn sai cơ chế xử lý barrier | Phân biệt alignment với cách persistence |
| Cho rằng checkpoint tự bảo đảm exactly-once ở sink | Side effect có thể bị lặp | Dùng transaction hoặc idempotency phù hợp |
| Chỉ tăng timeout khi alignment cao | Che triệu chứng, backlog vẫn tăng | Tìm input chậm và bottleneck thực tế |
| Không thử failure trong checkpoint | Lỗi restore chỉ xuất hiện ở production | Kiểm thử failure ở nhiều pha checkpoint |

## 16. Bài tập thực hành

### Bài 1: consistent cut

Một source phát record X vào hai nhánh A và B. Nhánh A đã xử lý X; nhánh B chưa xử lý X và record còn trong channel.

1. Vì sao snapshot A sau X và snapshot B trước X có thể không nhất quán?
2. Barrier giúp xác định ranh giới như thế nào?
3. Nếu checkpoint không chặn alignment, cần lưu thêm thông tin gì?

### Bài 2: aligned checkpoint

Một join có ba input channel. Barrier C đến input 0 trước, input 1 đến sau 200 ms, input 2 đến sau 900 ms.

1. Input nào bị chặn sau khi barrier đầu tiên đến?
2. Operator có thể snapshot aligned ở thời điểm nào?
3. Alignment duration xấp xỉ bao lâu nếu bỏ qua chi phí xử lý khác?

### Bài 3: backpressure

Input A nhận barrier ngay nhưng input B bị chậm vì downstream sink nghẽn.

1. Điều gì xảy ra với A trong aligned checkpoint?
2. Backpressure có thể lan ngược về source ra sao?
3. Nêu hai cách giảm checkpoint delay và trade-off.

### Bài 4: unaligned checkpoint

Một operator có 500 MB dữ liệu đang nằm trong network buffers khi checkpoint được trigger.

1. Unaligned checkpoint cần lưu phần dữ liệu nào?
2. Vì sao checkpoint size và restore time có thể tăng?
3. Vì sao bỏ channel state khi restore có thể làm mất record?

### Bài 5: aligned/unaligned và async

Một runtime đợi đủ barrier trên mọi input, snapshot state handle rồi ghi state ra object storage ở background.

1. Đây là aligned hay unaligned checkpoint?
2. Phần ghi background có làm checkpoint thành unaligned không?
3. Incremental checkpoint là một trục tối ưu nào khác?

### Bài 6: recovery và exactly-once

Checkpoint C-12 đã hoàn tất. Checkpoint C-13 đã ghi state ở một số operator nhưng timeout trước khi coordinator đánh dấu completed. Worker sau đó lỗi.

1. Runtime nên restore từ checkpoint nào?
2. Vì sao không được ghép state C-13 của một nhánh với state C-12 của nhánh khác?
3. Sink cần cơ chế gì để output không bị duplicate sau replay?

### Bài 7: chẩn đoán metric

Một job có checkpoint duration tăng từ 8 giây lên 90 giây. Trong đó alignment duration tăng lên 75 giây, async snapshot duration vẫn khoảng 5 giây và channel backlog tăng.

1. Pha nào là bottleneck chính?
2. Cần kiểm tra metric nào theo input channel/subtask?
3. Khi nào unaligned checkpoint có thể hữu ích?

### Đáp án tham khảo

- **Bài 1:** A đã đưa X vào state nhưng B chưa ghi nhận X, nên snapshot kết hợp có thể không tương ứng với một điểm nhất quán của luồng. Barrier C đi sau các record thuộc checkpoint trên từng channel và tạo ranh giới chung. Nếu không đợi alignment, runtime phải snapshot in-flight channel data cùng operator/source state.
- **Bài 2:** Input 0 bị chặn sau khi nhận barrier. Operator chỉ aligned khi barrier C đến cả ba input, tức sau khoảng 900 ms kể từ barrier đầu tiên nếu các mốc đã cho là thời gian tương đối. Alignment duration xấp xỉ 900 ms.
- **Bài 3:** A tạm ngừng đọc record sau barrier và các record đến tiếp có thể bị buffer/backpressure. Sink nghẽn làm B chậm, barrier B đến muộn, alignment kéo dài và backpressure lan upstream. Có thể xử lý bottleneck/tăng capacity hoặc dùng unaligned checkpoint; cách thứ hai giảm chờ nhưng phải lưu channel state và tốn storage/restore hơn.
- **Bài 4:** Ghi lại các record in-flight thuộc channel state tại ranh giới checkpoint. Checkpoint lớn hơn vì thêm 500 MB channel data và restore phải đọc/đưa các record đó trở lại đúng channel. Bỏ channel state có thể làm mất record đã rời source nhưng chưa được phản ánh trong operator state.
- **Bài 5:** Đây là aligned checkpoint vì runtime đợi đủ barrier. Ghi state ở background chỉ là asynchronous persistence, không làm checkpoint thành unaligned. Incremental checkpoint giảm lượng state phải ghi bằng cách lưu phần state mới/thay đổi, độc lập với barrier alignment.
- **Bài 6:** Restore từ C-12 vì đó là checkpoint completed gần nhất. Ghép C-13 và C-12 có thể tạo inconsistent cut. Sink cần transaction/commit protocol gắn checkpoint hoặc idempotency/deduplication phù hợp với delivery semantics.
- **Bài 7:** Alignment là bottleneck chính vì chiếm 75/90 giây. Kiểm tra barrier arrival time, channel queue, backpressured time, busy time, partition lag và subtask ack cuối. Unaligned có thể hữu ích khi barrier bị chậm do backpressure kéo dài và runtime hỗ trợ lưu/restore channel state; vẫn cần giải quyết backlog/capacity dài hạn.

## Tổng kết

Checkpoint trên dataflow nhiều nhánh phải tạo một consistent cut cho source position, operator state và dữ liệu đang truyền giữa các channel. Checkpoint barrier mang cùng ID đi qua graph; operator nhiều input cần căn chỉnh barrier từ mọi input trước khi snapshot theo chế độ aligned. Alignment giúp giữ channel state gọn nhưng có thể chờ lâu và tạo backpressure. Unaligned checkpoint ghi thêm channel state để tránh chờ alignment kéo dài, đổi lại checkpoint và restore có thể nặng hơn. Aligned/unaligned mô tả cách xử lý barrier; synchronous/asynchronous mô tả cách snapshot được ghi ra storage. Khi recovery, mọi nhánh phải khôi phục từ cùng checkpoint completed, bao gồm source offsets và channel state nếu có. Exactly-once ở đầu ra còn cần sink transaction hoặc idempotency theo hợp đồng, vì checkpoint không ngăn operator được thực thi lại sau failure.
