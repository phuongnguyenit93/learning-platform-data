# Dự đoán phía máy khách và hiệu chỉnh theo máy chủ

> **Trọng tâm bài học:** dự đoán input để điều khiển phản hồi ngay, rồi hiệu chỉnh bằng state chính thức và chạy lại phần input chưa được xác nhận xử lý. **Nguyên tắc cốt lõi:** authority quyết định kết quả được công nhận; predictor chỉ giữ dự đoán có thể thay thế và lịch sử đủ để dựng lại nó. Làm mượt chỉ thay vị trí được vẽ, không trì hoãn correction của mô phỏng hoặc thay đổi luật tương tác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trạng thái chính thức, trạng thái dự đoán và vị trí được vẽ.
2. Giải thích vì sao ghi đè bằng snapshot rồi bỏ qua input chưa xác nhận làm điều khiển giật lùi.
3. Đặt hợp đồng rõ ràng cho số thứ tự input, ACK và phiên mô phỏng.
4. Hiệu chỉnh bằng cách nhận trạng thái chính thức, loại input đã xử lý rồi áp dụng lại input còn hợp lệ.
5. Xử lý snapshot cũ, snapshot trùng, cập nhật thế giới với ACK không đổi và giới hạn lịch sử.
6. Thiết kế hàm mô phỏng có thể chạy lại mà không cộng điểm hoặc phát hiệu ứng nhiều lần.
7. Đọc kết quả kiểm thử logic mà không nhầm nó với bằng chứng chất lượng mạng, engine hay thiết bị thật.

## 1. Bối cảnh và phạm vi

Khi bạn nhấn sang phải để đưa người làm vườn tới chậu hoa, nhân vật nên phản hồi ngay. Nhưng nếu một cổng trong nhà kính vừa đóng theo luật chơi chung, vị trí được giữ lại phải là vị trí do máy chủ quyết định. Làm thế nào để vừa có cảm giác điều khiển nhanh, vừa không biến dự đoán của máy khách thành sự thật chính thức?

Bài này giải quyết câu hỏi đó trong chương **Đồng bộ nhiều người** của nền tảng kiến thức phát triển trò chơi. Ta thiết kế một nguyên mẫu nhà kính thân thiện, tách vòng lặp mô phỏng, điều khiển, phản hồi hình ảnh và trạng thái chung. Mục tiêu là hiểu cơ chế để thử nghiệm trải nghiệm nhiều người và cân nhắc chi phí mô phỏng trên các nền tảng, không phải triển khai một hệ thống mạng thật.

Toàn bộ chương trình là mô hình riêng trong bộ nhớ. Hai đối tượng JavaScript đóng vai authority và predictor, trao cho nhau các bản sao dữ liệu qua lời gọi hàm. Không có kết nối mạng, tài khoản, dịch vụ bên ngoài hay thao tác trên trò chơi đang vận hành.

**Kiến thức nên có:** trạng thái trò chơi, input, bước cập nhật cố định, hàng đợi, hàm thuần và assertion. Chỉ cần tọa độ một chiều. Không cần engine hoặc thư viện mạng.

**Lộ trình đọc:** nắm hợp đồng mục 3–5, tự tính ví dụ mục 6, chạy chương trình mục 8, sau đó giải bài tập trước khi mở đáp án.

## 2. Ba lớp trạng thái, ba trách nhiệm khác nhau

### 2.1. Trạng thái chính thức

Authority là nơi quyết định kết quả chung của luật chơi. Trong nhà kính, authority quyết định người làm vườn ở đâu, lối đi mở tới đâu và input nào đã được xử lý.

Trong chương trình, authority chỉ là đối tượng `GreenhouseAuthority`. “Máy chủ” diễn tả vai trò kiến trúc, không có nghĩa đoạn mã khởi chạy một máy chủ. Một ứng dụng thật cần nhiều lớp thiết kế khác ngoài phạm vi bài.

Máy khách không gửi kết luận “tôi đang ở x = 15” rồi yêu cầu authority công nhận. Nó tạo ý định “trong bước này tôi đi sang phải”. Authority tính kết quả bằng luật của mình. Predictor được phép đoán trước để phản hồi nhanh, nhưng không quyết định trạng thái được công nhận.

### 2.2. Dự đoán không phải tiên tri

Client-side prediction là chạy trước phần mô phỏng có đủ dữ kiện ở máy khách. Khi người chơi nhấn phím, nhân vật cục bộ phản hồi trước khi có xác nhận tương ứng. Khi dữ kiện mới khác dự đoán, máy khách phải sửa.

Dự đoán thường hữu ích với nhân vật đang được điều khiển trực tiếp. Không phải mọi thay đổi đều nên được dự đoán: phần thưởng vĩnh viễn hoặc quyết định phụ thuộc nhiều người cần được hiển thị theo mức chắc chắn phù hợp.

| Lớp | Ví dụ | Ai thay đổi? | Có thể bị thay thế không? |
|---|---|---|---|
| Chính thức | `base = {x: 9, right: 10}` | Authority, rồi snapshot cập nhật bản sao client | Có, bằng snapshot chính thức mới hơn |
| Dự đoán | `predicted = {x: 10, right: 10}` | Predictor chạy luật từ base và input còn chờ | Có, khi reconciliation |
| Hiển thị | `drawX = 12.5` | Lớp trình bày | Có, mỗi khung hình |

`drawX` có thể nằm giữa hai vị trí để nhìn mượt hơn. Nó không được dùng làm vị trí kiểm tra va chạm, tưới cây hay xác nhận tương tác.

### 2.3. Reconciliation bổ sung phần còn thiếu

Server reconciliation là đối chiếu với trạng thái máy chủ rồi dựng lại dự đoán hiện tại từ lịch sử input chưa được xử lý. Trong mô hình kinh điển, máy chủ cho biết input cuối đã xử lý; client bỏ phần đó và chạy lại phần còn lại. Đây là ý chính trong [bài của Gabriel Gambetta về prediction và reconciliation](https://gabrielgambetta.com/client-side-prediction-server-reconciliation.html).

Không diễn đạt thành “client được giữ vị trí của mình nếu trông có vẻ hợp lý”. Client chấp nhận trạng thái chính thức làm điểm xuất phát mới; nó chỉ áp dụng lại những ý định còn chờ theo luật hiện có.

## 3. Hợp đồng tối giản của nhà kính

### 3.1. Đơn vị và luật di chuyển

Ta dùng lối đi một chiều, đo bằng **đơn vị nguyên của mô hình**, không phải mét:

- Biên trái luôn là `0`.
- Biên phải `right` trong `[0, 120]`.
- Vị trí `x` là số nguyên, thỏa `0 <= x <= right`.
- Một bước logic tương ứng `50 ms` trong thiết kế, tức `20 bước/giây`.
- Mỗi bước có một input với `dx` bằng `-1`, `0` hoặc `1`.
- Đi trái/phải thay đổi tối đa `3 đơn vị/bước`.
- Vị trí được chặn vào đoạn `[0, right]`.
- Input `dx = 0` vẫn là một bước logic hợp lệ.

```text
x_sau = clamp(x_trước + 3 × dx, 0, right)
```

Sự kiện đổi `right` do authority quyết định. Nếu biên mới nhỏ hơn vị trí hiện tại, authority đưa `x` về biên mới. Khi dựng lại dự đoán, client sử dụng `right` từ snapshot vừa nhận, không giữ biên cũ chỉ vì thuận tiện hơn.

**Giới hạn có chủ ý:** chương trình không chạy đồng hồ, không đợi `50 ms`, không tính RTT. Một lần xử lý input tương ứng một bước logic được người điều phối thí nghiệm lựa chọn. `50 ms` giúp hiểu đơn vị, không phải thông số đo từ hạ tầng thật.

### 3.2. Input chứa ý định, không chứa kết quả

```js
{ epoch: "vuon-A", seq: 3, dx: 1 }
```

| Trường | Ý nghĩa |
|---|---|
| `epoch` | Danh tính phiên mô phỏng, khác khi khởi tạo phiên mới |
| `seq` | Số thứ tự input của một người chơi trong phiên |
| `dx` | Ý định đi trái, đứng yên hoặc đi phải trong một bước |

Input được chụp thành dữ liệu một lần rồi lưu. Khi chạy lại, không đọc bàn phím hiện tại để đoán người chơi từng nhấn gì. Tài liệu [Command stream của Unity Netcode for Entities 1.9](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/command-stream.html) cũng tách thu thập khỏi xử lý input và lưu input gắn với bước mô phỏng.

Mô hình không nhận delta time, tốc độ hoặc vị trí do predictor đề xuất. Điều này làm hợp đồng dễ đọc; nó chưa tạo ra triển khai đồng bộ hoàn chỉnh.

### 3.3. Snapshot chứa trạng thái và mốc đã xử lý

```js
{
  epoch: "vuon-A",
  revision: 2,
  ackSeq: 1,
  state: { x: 9, right: 10 }
}
```

- `state` là toàn bộ trạng thái ảnh hưởng tới reducer nhỏ của bài.
- `ackSeq = 1` nghĩa là authority đã xử lý liên tục input `1`, không phải chỉ đưa nó vào hộp thư.
- `revision` là thứ tự state mới trong cùng phiên. Sự kiện đổi lối đi cũng làm revision tăng dù không xử lý input.
- `epoch` ngăn state của phiên cũ bị áp vào nhân vật vừa được khởi tạo lại.

**Quan trọng:** seq, revision và bước thời gian thế giới khác nhau. Ví dụ không có tick toàn thế giới vì thế giới không tự tiến khi không xử lý input. Không suy luận rằng mọi engine đều có `ackSeq = serverTick`.

### 3.4. Các giả định phải được giữ

1. Chỉ có một người điều khiển được dự đoán trong ví dụ.
2. Authority xử lý input **liên tục theo seq**, không âm thầm bỏ số.
3. Input hợp lệ nhưng bị biên chặn vẫn được xử lý và xác nhận.
4. Input sai cấu trúc gây lỗi trước khi sửa trạng thái hoặc ACK.
5. Input trùng đã xử lý không được mô phỏng lần nữa.
6. Client giữ toàn bộ input sau ACK tới input mới nhất.
7. Cùng state đầy đủ, cùng input và cùng phiên luật cho cùng kết quả.
8. Snapshot được người điều phối mô hình cung cấp từ đúng authority. Kiểm tra hình dạng không chứng minh nguồn gốc hoặc quyền phát hành.
9. Số thứ tự không quay vòng. Trước khi hết miền số an toàn phải chuyển phiên bằng quy trình ngoài ví dụ.
10. Hai phía dùng cùng `STRIDE = 3` và cùng cách chặn biên.

Nếu cho phép bỏ qua một bước hoặc thay bằng input trung tính, cần định nghĩa lại mốc đã xử lý và lịch sử. Không thể cứ tăng ACK rồi hy vọng client hiểu.

## 4. Predictor cần giữ những gì?

Một predictor không thể chỉ có biến `x`.

| Dữ liệu | Vai trò | Sai lầm cần tránh |
|---|---|---|
| `base` | State chính thức mới nhất đã chấp nhận | Ghi prediction trở lại đây |
| `predicted` | Kết quả áp pending trên base | Dùng làm authority |
| `pending[]` | Input chưa được xác nhận xử lý | Xóa khi chỉ mới tạo/giao input |
| `ackSeq` | Mốc xử lý đã chấp nhận | Đếm snapshot hoặc frame |
| `revision` | Loại cập nhật cũ/trùng | Chỉ so ACK và bỏ cập nhật thế giới |
| `next` | Seq dành cho input tiếp theo | Tăng khi chưa giữ được input |
| `epoch` | Phiên sở hữu lịch sử | Trộn lịch sử hai phiên |
| `cap` | Giới hạn công việc dự đoán/replay | Cắt lịch sử âm thầm để tiết kiệm RAM |

Bất biến:

```text
pending liên tục từ ackSeq + 1 tới next - 1
predicted = replay(base, pending)
mọi pending thuộc cùng epoch
pending.length <= cap
```

Ảnh trạng thái để gỡ lỗi nên là bản sao. Nếu `view()` trả trực tiếp mảng pending hoặc state nội bộ, một đoạn giao diện vô tình sửa chúng sẽ phá bất biến mà reducer không được gọi.

Private fields trong ví dụ giúp tổ chức mã và tránh sửa nhầm tham chiếu. Chúng không chứng minh sự phân tách quyền hạn của hệ thống triển khai thật.

## 5. Thuật toán reconciliation

### 5.1. Khi tạo input cục bộ

1. Chụp input của **bước logic**, không phải mỗi lần vẽ.
2. Kiểm tra miền giá trị.
3. Kiểm tra còn chỗ lưu lịch sử.
4. Gắn epoch, seq; giữ bản input không thay đổi.
5. Chạy reducer trên prediction hiện tại.
6. Giao bản sao input cho người điều phối mô hình.

Bước 4 và 5 đi cùng nhau. Dự đoán input rồi không lưu nó sẽ khiến lần reconciliation sau không dựng lại được quá trình.

### 5.2. Khi có snapshot mới

```text
đọc và kiểm tra snapshot
nếu khác epoch: bỏ qua
nếu revision không mới hơn: bỏ qua
nếu ACK lùi hoặc vượt input đã tạo: không commit, báo lỗi đối chiếu
remaining = pending có seq > snapshot.ackSeq
candidate = bản sao snapshot.state
với từng input trong remaining theo đúng thứ tự:
    kiểm tra chuỗi seq còn liên tục
    candidate = step(candidate, input.dx)
commit base, candidate, remaining, ACK và revision cùng lúc
```

Reducer trong replay phải giống reducer khi dự đoán lần đầu. Dùng chung reducer giảm một nguồn sai lệch nhưng không xóa mọi nguồn: dữ kiện thế giới, cấu hình hoặc state chưa chụp vẫn có thể khác.

Tài liệu [Prediction của Unity Netcode for Entities 1.9](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/intro-to-prediction.html) mô tả rollback và replay dựa trên snapshot và lịch sử bước. Cách tổ chức đối tượng của bài là thiết kế học tập riêng, không thay thế API Unity.

### 5.3. Vì sao tính vào biến tạm?

Giả sử snapshot có x hợp lệ nhưng ACK vượt mọi input đã tạo. Nếu gán base trước rồi mới phát hiện ACK sai, client đã ở trạng thái nửa cũ nửa mới.

Cách dễ kiểm tra hơn:

- Phân tích và kiểm tra dữ liệu.
- Tính remaining và candidate.
- Kiểm tra toàn bộ chuỗi.
- Chỉ sau đó sửa các trường predictor.

Nếu lỗi, ảnh `view()` trước và sau phải giống nhau. Đó là điều kiểm thử có thể chứng minh cho lớp này, không phải lời hứa ứng dụng tự phục hồi mọi lỗi.

### 5.4. Replay ý định hợp lệ, không ép kết quả cũ

Input “đi phải” còn chờ vẫn được áp dụng lại. Nhưng kết quả cũ `x = 15` không được giữ nếu snapshot mới cho biết biên phải là `10`.

“Hợp lệ” có hai lớp:

1. **Về hình dạng:** đúng phiên, seq liên tục, dx thuộc miền.
2. **Theo luật hiện tại:** reducer dùng state thế giới mới để quyết định kết quả.

Đi phải ở `x = right` là input được xử lý nhưng không đổi vị trí. Không xóa input chỉ vì nó không tạo chuyển động: nó vẫn chiếm một bước và cần ACK.

### 5.5. Sơ đồ kiểm soát trước commit

Sơ đồ sau bổ sung góc nhìn quyết định cho thuật toán. Mọi đường lỗi dừng trước commit; đường bỏ qua chỉ áp dụng sau khi dữ liệu qua bước đọc/kiểm tra cấu trúc.

```mermaid
flowchart TD
    A["Snapshot được trao trong bộ nhớ"] --> B["Đọc và kiểm tra hình dạng, miền số"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -->|"Không"| X["Báo lỗi; giữ nguyên predictor"]
    C -->|"Có"| D{"Đúng epoch và revision mới?"}
    D -->|"Không"| Y["Bỏ qua; giữ nguyên predictor"]
    D -->|"Có"| E{"ACK nằm trong lịch sử đã giữ?"}
    E -->|"Không"| X
    E -->|"Có"| F["Lấy pending có seq lớn hơn ACK"]
    F --> G["Từ snapshot.state, replay đúng thứ tự vào biến tạm"]
    G --> H{"Lịch sử liên tục tới input mới nhất?"}
    H -->|"Không"| X
    H -->|"Có"| I["Commit base, prediction, pending, ACK và revision"]
    I --> J["Tính offset chỉ cho lớp hiển thị"]
```

ACK bằng mốc cũ vẫn đi tiếp khi revision tăng và còn hợp lệ. Snapshot có ACK vượt lịch sử không được biến thành một lần đặt lại ngầm.

## 6. Ví dụ tính tay: cửa nhà kính vừa khép

Ban đầu: `x = 6`, `right = 30`, ACK `0`, revision `0`.

| Seq | dx | Prediction sau bước | Pending |
|---:|---:|---:|---|
| 1 | 1 | 9 | [1] |
| 2 | 1 | 12 | [1,2] |
| 3 | 1 | 15 | [1,2,3] |

Authority xử lý seq 1, được x = 9. Sự kiện nhà kính đặt right = 10. Snapshot có ACK 1, revision 2, state {x: 9, right: 10}.

### 6.1. Ba phương án

**A: chỉ thay vị trí bằng snapshot.** Client đặt x = 9, quên seq 2 và 3. Người chơi đã điều khiển thêm hai bước nhưng mất phần phản hồi đó. Cách này không dựng lại hiện tại theo hiểu biết của client.

**B: giữ prediction cũ rồi áp thêm pending.** Client giữ 15, áp seq 2 và 3 lần nữa. Nó dùng sai điểm xuất phát và mô phỏng lặp. Nếu còn giữ biên cũ, nó tiếp tục đi xa dù cổng đã khép.

**C: base mới rồi replay pending.**

```text
base mới:                  x = 9, right = 10
bỏ seq 1 đã được xử lý:     pending = [2, 3]
replay seq 2, dx = +1:      clamp(9 + 3, 0, 10) = 10
replay seq 3, dx = +1:      clamp(10 + 3, 0, 10) = 10
prediction mới:            x = 10
```

Prediction được sửa ngay thành 10. Hình ảnh có thể chuyển mềm từ vị trí đang vẽ 15 về 10; luật mô phỏng không đợi hình ảnh chạy theo.

### 6.2. Khi authority bắt kịp

Client tạo seq 4 đi trái, prediction thành 7. Authority xử lý seq 2, 3, 4:

```text
9 -> 10 -> 10 -> 7
```

Snapshot mới ACK 4, state x = 7, không còn pending. Prediction và state authority trùng nhau.

```mermaid
sequenceDiagram
    participant C as Predictor trong bộ nhớ
    participant A as Authority trong bộ nhớ
    C->>C: Tạo seq 1,2,3; prediction x=15
    C->>A: Trao bản sao input 1
    A->>A: Xử lý 1; x=9
    A->>A: Đổi right=10; tăng revision
    A-->>C: Snapshot ACK=1; x=9; right=10
    C->>C: Bỏ 1; replay 2,3; x=10
    C->>C: Tạo 4 đi trái; x=7
    C->>A: Trao bản sao input 2,3,4 đúng thứ tự
    A-->>C: Snapshot ACK=4; x=7
    C->>C: Pending rỗng; hội tụ x=7
```

Mũi tên là thứ tự lời gọi thí nghiệm, không phải kết quả đo độ trễ hay một cơ chế truyền dữ liệu.

## 7. Các tình huống dễ hiểu nhầm

### 7.1. ACK không đổi nhưng state mới

Authority đang ở x = 6, ACK 0. Cổng đổi biên từ 30 thành 4, nên state mới x = 4, right = 4, ACK vẫn 0, revision tăng.

Nếu client chỉ kiểm tra `snapshot.ackSeq > lastAck`, nó bỏ nhầm thay đổi hợp lệ. Độ mới dựa vào revision; ACK được kiểm tra riêng để bảo vệ ý nghĩa lịch sử.

### 7.2. Bản cũ không được làm state lùi lại

Trong cùng epoch:

- Revision thấp hơn hoặc bằng: bỏ qua.
- Revision cao hơn, ACK bằng: có thể là sự kiện thế giới mới.
- Revision cao hơn, ACK thấp hơn: mâu thuẫn hợp đồng, báo lỗi không commit.
- Revision cao hơn, ACK vượt input đã tạo: không tự đoán.
- Khác epoch: không áp vào phiên hiện tại.

“Báo lỗi” trong mã chỉ là `throw`. Nguyên mẫu có giao diện cần bắt lỗi, ngừng prediction có giải thích rồi xin baseline phù hợp qua lớp quản lý phiên. Bài không cung cấp lớp phiên hoặc thao tác kết nối.

### 7.3. Không thể dự đoán mãi khi thiếu xác nhận

Nếu mỗi input chiếm b byte và còn chờ n input, lịch sử tăng theo n × b, chưa kể overhead. Replay phải xử lý số bước tương ứng. Cap của bài mặc định 8, tối đa 64.

Khi đầy:

- Không tạo seq mới.
- Không dự đoán thêm.
- Không xóa input cũ để lách giới hạn.
- Đợi snapshot làm ACK tiến và giải phóng lịch sử.
- Nếu không thể khôi phục dữ kiện, cần khởi tạo phiên/baseline rõ ràng, không tái dùng pending cũ.

Đây là lựa chọn giữ tính đúng thay vì giữ mọi phản hồi tức thời. Với 50 ms/bước, 8 input tương ứng 400 ms ý định đã lưu theo thiết kế, **không phải** cam kết hỗ trợ RTT 400 ms. Thời điểm lấy mẫu, xử lý và phát snapshot cũng ảnh hưởng pending.

### 7.4. Epoch không phải phép xóa lỗi

Phiên mới phải có identity và baseline do lớp điều phối có quyền xác lập. Trong thí nghiệm có thể tạo authority và predictor mới cho nhà kính khác, không mang pending cũ sang.

Không sửa epoch trong snapshot lỗi để buộc `accept()` chạy. Điều đó chỉ che việc chưa hiểu state và lịch sử thuộc về đâu.

## 8. Ví dụ hoàn chỉnh: chương trình JavaScript nhà kính

Chạy nguyên khối bằng Node.js có private class fields và `node:assert/strict`; không cài gói ngoài. Assertion tự đối chiếu logic trong bộ nhớ.

Chương trình không có vòng render thật, bộ lấy phím, engine vật lý hay bộ điều phối thời gian. Mỗi `issue()` do thí nghiệm gọi được xem là input của một bước logic. `consume()` không được hiểu thành “mỗi gói dữ liệu tới là thế giới được tiến”.

```js
"use strict";

const assert = require("node:assert/strict");
const STRIDE = 3;
const HARD_RIGHT = 120;

function integer(value, min, max, name) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new Error(name + " khong hop le");
  }
}

function readState(state) {
  if (!state || typeof state !== "object") throw new Error("thieu state");
  integer(state.right, 0, HARD_RIGHT, "right");
  integer(state.x, 0, state.right, "x");
  return { x: state.x, right: state.right };
}

function readInput(input) {
  if (!input || typeof input !== "object") throw new Error("thieu input");
  if (typeof input.epoch !== "string" || input.epoch.length === 0) {
    throw new Error("epoch khong hop le");
  }
  integer(input.seq, 1, Number.MAX_SAFE_INTEGER, "seq");
  integer(input.dx, -1, 1, "dx");
  return { epoch: input.epoch, seq: input.seq, dx: input.dx };
}

function readSnapshot(snapshot) {
  if (!snapshot || typeof snapshot !== "object") throw new Error("thieu snapshot");
  if (typeof snapshot.epoch !== "string" || snapshot.epoch.length === 0) {
    throw new Error("epoch khong hop le");
  }
  integer(snapshot.revision, 0, Number.MAX_SAFE_INTEGER, "revision");
  integer(snapshot.ackSeq, 0, Number.MAX_SAFE_INTEGER, "ackSeq");
  return {
    epoch: snapshot.epoch,
    revision: snapshot.revision,
    ackSeq: snapshot.ackSeq,
    state: readState(snapshot.state)
  };
}

// Ham thuan: khong doc dong ho, khong phat am thanh, khong sua state cu.
function step(state, dx) {
  const s = readState(state);
  integer(dx, -1, 1, "dx");
  return { x: Math.max(0, Math.min(s.right, s.x + STRIDE * dx)), right: s.right };
}

class GreenhouseAuthority {
  #epoch;
  #state;
  #ack = 0;
  #revision = 0;

  constructor(epoch, state) {
    if (typeof epoch !== "string" || epoch.length === 0) throw new Error("epoch");
    this.#epoch = epoch;
    this.#state = readState(state);
  }

  consume(rawInput) {
    const input = readInput(rawInput);
    if (input.epoch !== this.#epoch) return "other-epoch";
    if (input.seq <= this.#ack) return "duplicate";
    if (input.seq !== this.#ack + 1) throw new Error("gap");
    const next = step(this.#state, input.dx);
    this.#state = next;
    this.#ack = input.seq;
    this.#revision += 1;
    return "applied";
  }

  // Su kien mo/cong loi di cua vuon, do authority quyet dinh.
  setRight(right) {
    integer(right, 0, HARD_RIGHT, "right");
    this.#state = { x: Math.min(this.#state.x, right), right };
    this.#revision += 1; // ackSeq KHONG doi.
  }

  snapshot() {
    return {
      epoch: this.#epoch,
      revision: this.#revision,
      ackSeq: this.#ack,
      state: { ...this.#state }
    };
  }
}

class LocalPredictor {
  #epoch;
  #revision;
  #ack;
  #next;
  #base;
  #predicted;
  #pending = [];
  #cap;
  #waiting = false;

  constructor(rawBaseline, cap = 8) {
    const baseline = readSnapshot(rawBaseline);
    integer(cap, 1, 64, "cap");
    // Constructor chi nhan baseline da duoc authority cua phien cap.
    this.#epoch = baseline.epoch;
    this.#revision = baseline.revision;
    this.#ack = baseline.ackSeq;
    this.#next = baseline.ackSeq + 1;
    integer(this.#next, 1, Number.MAX_SAFE_INTEGER, "next");
    this.#base = { ...baseline.state };
    this.#predicted = { ...baseline.state };
    this.#cap = cap;
  }

  issue(dx) {
    integer(dx, -1, 1, "dx");
    if (this.#waiting || this.#pending.length >= this.#cap) {
      this.#waiting = true;
      return null; // Khong tao seq moi, khong xoa lich su cu.
    }
    // Danh tru cho +1; neu can xoay epoch thi lam ngoai mo hinh nay.
    if (this.#next >= Number.MAX_SAFE_INTEGER) throw new Error("new epoch required");
    const input = Object.freeze({ epoch: this.#epoch, seq: this.#next, dx });
    const predicted = step(this.#predicted, dx);
    this.#pending.push(input);
    this.#next += 1;
    this.#predicted = predicted;
    return { ...input }; // Ban sao chi dung de trao tay trong bo nho.
  }

  accept(rawSnapshot) {
    const snapshot = readSnapshot(rawSnapshot);
    if (snapshot.epoch !== this.#epoch) return false;
    if (snapshot.revision <= this.#revision) return false;
    if (snapshot.ackSeq < this.#ack || snapshot.ackSeq >= this.#next) {
      throw new Error("ACK outside retained history");
    }

    // Tinh vao bien tam. Chi commit sau khi tat ca kiem tra/replay thanh cong.
    const pending = this.#pending.filter(input => input.seq > snapshot.ackSeq);
    let predicted = { ...snapshot.state };
    let expected = snapshot.ackSeq + 1;
    for (const input of pending) {
      if (input.epoch !== this.#epoch || input.seq !== expected) {
        throw new Error("history gap");
      }
      predicted = step(predicted, input.dx);
      expected += 1;
    }
    if (expected !== this.#next) throw new Error("missing history");

    this.#base = { ...snapshot.state };
    this.#predicted = predicted;
    this.#pending = pending;
    this.#ack = snapshot.ackSeq;
    this.#revision = snapshot.revision;
    this.#waiting = pending.length >= this.#cap;
    return true;
  }

  view() {
    return {
      epoch: this.#epoch, revision: this.#revision, ackSeq: this.#ack,
      base: { ...this.#base }, predicted: { ...this.#predicted },
      pending: this.#pending.map(input => ({ ...input })),
      waiting: this.#waiting
    };
  }
}

// Sau correction: drawX = predictedX + offset.
// Mot discontinuity nhu chuyen phong can snap va dat offset = 0.
function decayOffset(offset, elapsedMs, halfLifeMs = 80) {
  if (!Number.isFinite(offset) || !Number.isFinite(elapsedMs) || elapsedMs < 0 ||
      !Number.isFinite(halfLifeMs) || halfLifeMs <= 0) throw new Error("render");
  return offset * 2 ** (-elapsedMs / halfLifeMs);
}

const server = new GreenhouseAuthority("vuon-A", { x: 6, right: 30 });
const client = new LocalPredictor(server.snapshot());
const a = client.issue(1), b = client.issue(1), c = client.issue(1);
console.log("Truoc ACK:", client.view().predicted.x); // 15
server.consume(a);
server.setRight(10);
client.accept(server.snapshot());
console.log("Sau ACK1:", client.view().predicted.x,
            "pending:", client.view().pending.map(input => input.seq).join(","));
const d = client.issue(-1);
server.consume(b); server.consume(c); server.consume(d);
client.accept(server.snapshot());
console.log("Hoi tu:", client.view().predicted.x,
            "pending:", client.view().pending.length);

// Kiem thu logic trong bo nho. Khong mo cong hay su dung du lieu ben ngoai.
let checks = 0;
function ok(condition) { assert.ok(condition); checks += 1; }
function eq(actual, expected) { assert.deepEqual(actual, expected); checks += 1; }
function throws(fn) { assert.throws(fn); checks += 1; }

eq(client.view().predicted, { x: 7, right: 10 });
eq(client.view().pending.length, 0);
eq(server.consume(d), "duplicate");
eq(server.snapshot().ackSeq, 4);

// Doc ban sao khong the sua mo hinh goc.
const exposed = client.view(); exposed.predicted.x = 999;
eq(client.view().predicted.x, 7);
const exposedServer = server.snapshot(); exposedServer.state.x = 999;
eq(server.snapshot().state.x, 7);

// Snapshot cu/lap khong giat lui; snapshot sai cau truc khong commit mot phan.
const before = client.view();
eq(client.accept(server.snapshot()), false);
eq(client.view(), before);
throws(() => client.accept({ ...server.snapshot(), revision: 100, ackSeq: 99 }));
eq(client.view(), before);
throws(() => client.accept({ ...server.snapshot(), revision: 100, state: { x: 2, right: -1 } }));
eq(client.view(), before);
eq(client.accept({ ...server.snapshot(), epoch: "vuon-khac", revision: 100 }), false);
eq(client.view(), before);
throws(() => server.consume({ epoch: "vuon-A", seq: 6, dx: 1 }));
eq(server.snapshot().ackSeq, 4);
throws(() => client.issue(2));

// ACK khong tang nhung world revision moi van phai duoc ap dung.
{
  const s = new GreenhouseAuthority("B", { x: 6, right: 30 });
  const p = new LocalPredictor(s.snapshot());
  s.setRight(4);
  eq(p.accept(s.snapshot()), true);
  eq(p.view().predicted, { x: 4, right: 4 });
  eq(p.view().ackSeq, 0);
  const old = s.snapshot();
  s.setRight(20);
  eq(p.accept(s.snapshot()), true);
  eq(p.view().predicted, { x: 4, right: 20 });
  eq(p.accept(old), false);
}

// Tran hang doi: khong tao input khuyet, khong cat lich su.
{
  const s = new GreenhouseAuthority("C", { x: 6, right: 30 });
  const p = new LocalPredictor(s.snapshot(), 2);
  const first = p.issue(1);
  const second = p.issue(0);
  eq(p.issue(-1), null);
  eq(p.view().pending.map(input => input.seq), [1, 2]);
  eq(p.view().waiting, true);
  s.consume(first);
  p.accept(s.snapshot());
  eq(p.view().waiting, false);
  const third = p.issue(-1);
  eq(third.seq, 3);
  s.consume(second); s.consume(third); p.accept(s.snapshot());
  eq(p.view().predicted, s.snapshot().state);
}

// Dieu kien dau vao co ban va ham thuan.
const original = Object.freeze({ x: 1, right: 9 });
eq(step(original, -1), { x: 0, right: 9 });
eq(original, { x: 1, right: 9 });
eq(step({ x: 8, right: 9 }, 1), { x: 9, right: 9 });
throws(() => new LocalPredictor({ epoch: "bad", revision: 0, ackSeq: 0, state: { x: 12, right: 9 } }));
throws(() => decayOffset(1, -1));
ok(Math.abs(decayOffset(5, 80) - 2.5) < 1e-12);
ok(Math.abs(decayOffset(5, 40 + 40) - decayOffset(decayOffset(5, 40), 40)) < 1e-12);

// Oracle doc lap: khong goi step() de tinh dap an.
function oracle(start, dxList, right) {
  let x = Math.min(start, right);
  for (const dx of dxList) {
    x += dx * 3;
    if (x < 0) x = 0;
    if (x > right) x = right;
  }
  return x;
}
let scenarios = 0;
for (let mask = 0; mask < 81; mask += 1) {
  let n = mask;
  const dxList = [];
  for (let i = 0; i < 4; i += 1) { dxList.push(n % 3 - 1); n = Math.floor(n / 3); }
  for (const cut of [0, 1, 2, 3, 4]) {
    const s = new GreenhouseAuthority("D", { x: 6, right: 30 });
    const p = new LocalPredictor(s.snapshot(), 8);
    const commands = dxList.map(dx => p.issue(dx));
    for (let i = 0; i < cut; i += 1) s.consume(commands[i]);
    // Su kien authoritative tang revision, co the thay doi ca x.
    s.setRight(8);
    const snap = s.snapshot();
    p.accept(snap);
    eq(p.view().predicted.x, oracle(snap.state.x, dxList.slice(cut), 8));
    eq(p.view().pending.map(input => input.seq),
       commands.slice(cut).map(input => input.seq));
    for (let i = cut; i < commands.length; i += 1) s.consume(commands[i]);
    p.accept(s.snapshot());
    eq(p.view().predicted, s.snapshot().state);
    eq(p.view().pending.length, 0);
    scenarios += 1;
  }
}
console.log("Kiem thu:", checks, "checks;", scenarios, "kich ban doi chieu.");

```

### 8.1. Kết quả chuẩn

```text
Truoc ACK: 15
Sau ACK1: 10 pending: 2,3
Hoi tu: 7 pending: 0
Kiem thu: 1656 checks; 405 kich ban doi chieu.
```

Dòng cuối được tính từ đúng chương trình phía trên, không phải mục tiêu hiệu năng. Bài không đặt số đo mili giây cho tốc độ thực thi.

### 8.2. Đọc mã theo trách nhiệm

**`step(state, dx)`:** nhận state và input, trả state mới. Không sửa đối tượng đầu vào, không đọc đồng hồ hoặc bàn phím, không phát sự kiện bên ngoài. Cùng dữ kiện cho cùng kết quả trong miền số nguyên nhỏ của bài.

**`GreenhouseAuthority.consume()`:** kiểm tra input rồi yêu cầu seq kế tiếp. Bản trùng bị bỏ qua; khoảng trống gây lỗi. ACK tăng sau khi reducer hoàn thành. Input đi vào biên vẫn được xác nhận vì đã được xử lý đúng luật.

**`setRight()`:** nguồn thay đổi chính thức độc lập với input. Nó sửa right, chặn x nếu cần, tăng revision nhưng không tăng ACK. Vì vậy thứ tự state không đồng nhất số input.

**`LocalPredictor.issue()`:** chỉ tạo input khi còn chỗ lịch sử. Hàm trả bản sao cho người điều phối; bản gốc được giữ trong pending. Không có API nhận “tọa độ đúng do predictor công bố”.

**`accept()`:** kiểm tra dữ liệu, độ mới, mốc ACK rồi replay vào biến tạm. Khi thành công mới sửa các trường nội bộ. Pending sau cùng chỉ có seq lớn hơn ACK.

**`view()` và `snapshot()`:** trả bản sao. Thử sửa `exposed.predicted.x` và `exposedServer.state.x` xác nhận sửa dữ liệu trả ra không sửa state gốc.

### 8.3. Vì sao oracle viết riêng?

Nếu dùng chính `step()` để vừa chạy hệ thống vừa tính đáp án, một lỗi công thức có thể lặp ở hai bên và vẫn “đúng”.

Oracle dùng vòng cộng rồi chặn biên riêng để đối chiếu vị trí sau replay. Nó không tạo mô hình vật lý độc lập hoàn chỉnh, nhưng tránh phụ thuộc trực tiếp vào implementation của step cho vị trí mong đợi.

Có `3^4 = 81` chuỗi input dài 4, mỗi phần tử có ba giá trị. Mỗi chuỗi xét 5 mốc cắt ACK từ 0 tới 4, được `81 × 5 = 405` kịch bản. Mỗi kịch bản có 4 phép kiểm tra, tổng 1620. Các ca chuyên biệt thêm 36, nên kết quả là 1656.

### 8.4. Bằng chứng có giới hạn

| Có kiểm tra | Không được suy ra |
|---|---|
| Prediction sau replay đúng với oracle luật một chiều | Vật lý 3D engine sẽ có cùng tính chất |
| Bỏ snapshot cũ/trùng trong cùng epoch | Có hệ thống truyền dữ liệu tin cậy |
| Áp state mới khi ACK không đổi | Mọi cập nhật thế giới đều đã được rollback |
| Không commit ở ca snapshot sai đã thử | Mọi dữ liệu của ứng dụng đều đã được xác minh |
| Pending đầy không tăng seq hoặc cắt lịch sử | Người chơi không bao giờ thấy ngừng phản hồi |
| Hai mô hình hội tụ sau xử lý hết input | Trải nghiệm trên thiết bị thật đã đạt |
| Offset giảm theo thời gian | Camera và hình ảnh đã được xem trực tiếp |

Chương trình đã được chạy để đối chiếu đầu ra được ghi. Chưa thử mạng trực tiếp, thiết bị điều khiển, engine, render Mermaid hay màn hình trò chơi.

### 8.5. Phân tích lựa chọn thiết kế và tiêu chí đầu-cuối

Sản phẩm của case là chương trình chạy nguyên khối ở trên, đầu ra chuẩn ở mục 8.1 và các bất biến được assertion kiểm tra. Dữ kiện khởi tạo, ba input đi phải, sự kiện đóng biên và input đi trái đều nằm trong kịch bản; không cần tự cung cấp dịch vụ hoặc state bên ngoài.

| Lựa chọn | Vì sao chọn trong nguyên mẫu? | Điều phải giữ khi thay đổi |
|---|---|---|
| Một reducer thuần cho dự đoán, authority và replay | Cùng luật dịch chuyển/chặn biên, dễ tái hiện từ dữ liệu; không phát cue lặp khi replay | State phải đủ dữ kiện; dùng chung hàm không thay thế oracle độc lập |
| ACK đã xử lý tách khỏi revision thế giới | Loại đúng input đã có trong snapshot mà vẫn nhận sự kiện đóng biên không tăng ACK | Không dùng ACK thay cho độ mới, không đồng nhất seq với tick engine |
| Tính candidate trước khi commit | Một snapshot mâu thuẫn không thể để base mới đi với pending/ACK cũ | Lỗi kiểm tra hoặc replay phải giữ nguyên toàn bộ view |
| Chặn tạo input khi đầy cap thay vì cắt pending | Giới hạn công việc mà không phá chuỗi cần để dựng lại prediction | Chấp nhận phản hồi dự đoán tạm dừng; không lách cap bằng bỏ dữ kiện |
| Tách offset hình ảnh khỏi state mô phỏng | Có thể thử chuyển mềm mà tương tác vẫn theo logic đã sửa | Correction mới tính từ vị trí thực sự đang vẽ; đổi không gian có thể snap |

**Tiêu chí nghiệm thu có thể tái hiện:**

- **Cho trước** baseline x = 6, right = 30 và ba input đi phải; **khi** chưa nhận ACK; **thì** prediction là 15 và pending là [1,2,3].
- **Cho trước** authority đã xử lý input 1 rồi đóng biên còn 10; **khi** nhận snapshot revision 2, ACK 1; **thì** base là 9, prediction là 10 và pending là [2,3].
- **Cho trước** thêm input 4 đi trái; **khi** authority xử lý 2,3,4 rồi predictor nhận snapshot; **thì** hai state cùng x = 7, right = 10 và pending rỗng.
- **Nhánh biên:** khi revision mới nhưng ACK không đổi do đổi biên, vẫn cập nhật state và replay. Khi ACK vượt input đã tạo, accept báo lỗi và view không đổi; khi lịch sử đầy, issue trả null mà không tạo seq hoặc xóa input.

Giới hạn số an toàn áp dụng cho cả seq lẫn revision. Lớp điều phối phải chuyển sang epoch/baseline mới trước khi bất kỳ bộ đếm nào hết miền an toàn; chương trình không cung cấp vòng đời phiên dài vô hạn. Baseline gần giới hạn có thể bị từ chối vì predictor cần giữ chỗ cho số thứ tự tiếp theo.

## 9. Làm mượt hình ảnh mà không sửa luật

### 9.1. Logic sửa ngay, hình ảnh sửa có kiểm soát

Trong ví dụ mục 6:

```text
prediction trước correction: 15
prediction sau correction:   10
vị trí đang vẽ:               15
offset ban đầu:               15 - 10 = 5
```

Chọn:

```text
drawX = predictedX + offset
offset_sau = offset_trước × 2^(-elapsedMs / halfLifeMs)
```

Với half-life 80 ms, sau 80 ms offset từ 5 còn 2.5, nên drawX = 12.5 nếu prediction chưa đổi. Sau 160 ms, offset còn 1.25, drawX = 11.25.

Đây là công thức trình bày đề xuất cho nguyên mẫu, không phải mặc định engine. Tham số 80 ms cần thử về cảm giác chơi; nó không làm kết quả chính thức chậm có hiệu lực.

### 9.2. Hiểu hệ số theo frame và theo thời gian

Nếu mỗi frame nhân offset với 0.5, màn hình vẽ nhiều frame hơn sẽ hết correction nhanh hơn trong một giây. Dùng elapsed time với cùng half-life giúp kết quả ít phụ thuộc số lần gọi.

Kiểm thử so sánh giảm một lần qua 80 ms với hai lần qua 40 ms. Nó kiểm tra tính tương đương số học ở sai số nhỏ, không kiểm tra camera hoặc tốc độ render.

Tài liệu [Physics interpolation introduction của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/physics_interpolation_introduction.html) phân biệt bước vật lý cố định với khung hình render. Đó là một lý do tách mô phỏng và trình bày; nội suy giữa hai bước vật lý và offset correction trong bài vẫn là hai kỹ thuật khác nhau.

### 9.3. Khi nào nên snap?

Không kéo mềm qua mọi tình huống. Khi đổi phòng, đặt lại nhân vật hoặc thay đổi được thiết kế tức thời, có thể đặt offset = 0 và vẽ thẳng state mới. Khi lối đi đóng, vẽ nhân vật trượt qua vật thể có thể gây hiểu nhầm dù logic đúng.

Quy tắc nguyên mẫu:

- Correction nhỏ trong cùng không gian: cân nhắc giảm offset.
- Thay đổi không liên tục hoặc khác epoch: xóa offset.
- Va chạm và tương tác luôn dùng state mô phỏng.
- Camera có quy tắc riêng, không tự sao chép mọi độ lệch nhân vật.
- Nếu correction tiếp theo đến trước khi offset hết, lấy vị trí thực sự đang vẽ để tính offset mới, không cộng dồn mù quáng.

Muốn tránh hình ảnh đi xuyên vật cản cần thiết kế trình bày tương ứng. Không sửa collider về drawX để “hợp với hình”.

## 10. Replay và tác dụng phụ lặp

### 10.1. Một bước có thể được chạy nhiều lần

Seq 3 có thể được dự đoán lần đầu, replay sau snapshot ACK 1, rồi replay tiếp sau snapshot ACK 2. Đây là bình thường. Nếu reducer vừa tính di chuyển vừa phát âm thanh hoặc tặng hạt giống, tác dụng phụ có thể lặp.

Sai:

```text
step:
    cập nhật vị trí
    phát tiếng bước chân ra thiết bị
    tăng số hạt giống trong kho bên ngoài mô phỏng
```

Tốt hơn:

```text
reducer:
    tính state mới
    nếu cần, mô tả event có identity ổn định

presentation:
    phát cue tạm nếu event chưa được thể hiện
    không phát lại chỉ vì replay cùng identity

state chính thức:
    authority quyết định kết quả cần được công nhận
```

Trong bài, reducer chỉ trả state nên không có tác dụng phụ âm thanh. Console nằm ở kịch bản minh họa, không ở step.

### 10.2. Event cần identity

Nếu sau này có tưới cây, cue có thể được định danh bằng `(epoch, seq, loại-cue)`. Cờ toàn cục “đã phát” không đủ vì có thể chặn cả hành động khác. Bộ nhớ cue cũng cần được giới hạn.

Phản hồi dự đoán cần cách bị hủy hoặc thay thế khi authority trả kết quả khác. Ví dụ hiển thị động tác nhấc bình ngay nhưng chỉ đánh dấu cây được tưới theo state đã xác nhận. Không biến cue tạm thành phần thưởng vĩnh viễn.

Tài liệu [Unity Netcode for Entities command stream](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/command-stream.html) có cơ chế riêng cho input event. Không suy ra mọi âm thanh, giao diện hoặc lưu dữ liệu ứng dụng sẽ tự khử lặp chỉ vì dùng kiểu input event đó.

## 11. Mở rộng có điều kiện

### 11.1. Snapshot phải đủ để tiếp tục mô phỏng

State chỉ có x và right vì reducer chỉ đọc hai trường này cùng dx. Nếu mở rộng reducer, phải xem lại snapshot.

| Thêm cơ chế | Dữ kiện có thể cần để chạy lại |
|---|---|
| Gia tốc, phanh | Vận tốc, trạng thái tiếp xúc hoặc chế độ chuyển động |
| Tưới theo nhịp | Lượng nước, bộ đếm hồi, tình trạng cây |
| Sàn chuyển động | State hoặc lịch sử chuyển động liên quan |
| Lối đi đổi theo giai đoạn | Pha luật hoặc phiên bản cấu hình |
| Chọn ngẫu nhiên | Nguồn có thể tái hiện hoặc kết quả chính thức cần thiết |
| Tương tác nhiều người | State đối tượng ảnh hưởng, phạm vi rollback được thiết kế |

Không phải thêm mọi thứ vào snapshot là tự đúng. Phải biết dữ liệu thuộc thời điểm nào và thay đổi ra sao qua từng bước replay. Trong bài, right của snapshot được giữ cố định trong replay; đây là giả định mô hình, không phải quy tắc cho thế giới liên tục biến đổi.

Ví dụ: nếu một sàn chuyển động đã ở vị trí P tại snapshot, giữ nguyên P cho mọi bước quá khứ và tương lai có thể sai. Cần thiết kế lịch sử hoặc hàm chuyển động có thể tái hiện trong hệ thống đó. Không tự lấy tọa độ hiện tại của mọi đối tượng rồi gọi đó là rollback đầy đủ.

### 11.2. Không mặc định physics engine là reducer thuần

Số nguyên giới hạn nhỏ và hàm chặn biên giúp thí nghiệm dễ tái hiện. Khi dùng rigid body, va chạm nhiều đối tượng, thứ tự cập nhật hoặc state engine, phải đọc đúng cam kết công cụ và kiểm tra cách khôi phục.

[Physics introduction của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html) mô tả các loại đối tượng va chạm và cơ chế chuyển động khác nhau. Những API đó không xuất hiện trong bài; mô hình JavaScript chạy đúng không chứng minh việc gắn tùy ý rigid body vào replay là đúng.

Bước cố định giúp thống nhất cách chia mô phỏng, nhưng **không tự chứng minh tính xác định**. Muốn đối chiếu phải biết đủ state, input, phiên luật và phụ thuộc của từng bước.

### 11.3. Prediction, interpolation và anticipation

| Cơ chế | Câu hỏi | Bài này làm gì? |
|---|---|---|
| Prediction cục bộ | Phản hồi input của tôi ngay thế nào? | Có |
| Reconciliation | Sửa dự đoán theo authority thế nào? | Có |
| Nội suy đối tượng khác | Vẽ giữa state đã biết thế nào? | Không triển khai |
| Ngoại suy đối tượng khác | Ước lượng khi thiếu dữ kiện thế nào? | Không triển khai |
| Làm mượt correction | Chuyển hình cũ về logic mới thế nào? | Có hàm số, không render |
| Anticipation giao diện | Phản hồi sớm không nhất thiết có đầy đủ replay? | Phân biệt thuật ngữ |

Trang [Client anticipation của Unity Netcode for GameObjects 2.2.0](https://mp-docs.dl.it.unity3d.com/netcode/2.2.0/advanced-topics/client-anticipation/) phân biệt anticipation với đầy đủ prediction/reconciliation. Đây là tài liệu phiên bản lưu trữ, không phải khẳng định về mọi phiên bản hiện tại của mọi gói Unity.

Không lấy khả năng của Netcode for Entities rồi mặc định Netcode for GameObjects có cùng API. Khi tích hợp cần tài liệu đúng gói, đúng phiên bản.

### 11.4. Tối ưu sau khi bất biến đúng

Replay tuyến tính theo số input còn chờ: n input cần n lần gọi reducer cho một snapshot chấp nhận. Trong bài mỗi lần gọi là công việc hằng số nhỏ. Với trò chơi thật, mỗi bước có thể tốn hơn nhiều.

Các hướng cân nhắc:

- Chỉ dự đoán phần thực sự ảnh hưởng cảm giác điều khiển.
- Đặt ngân sách bước được chạy lại.
- Giữ state nhỏ nhưng đầy đủ, không bỏ dữ kiện chỉ để giảm kích thước.
- Theo dõi pending, số replay, độ lớn correction và số lần chờ.
- Lưu kịch bản thuần dữ liệu để tìm nguyên nhân trước khi chỉnh làm mượt.
- Không báo “tối ưu mạng” dựa trên số assertion hoặc tốc độ lớp trong bộ nhớ.

Sao chép state giúp ví dụ dễ đọc. Nếu thay bằng buffer/tái sử dụng đối tượng để giảm cấp phát, vẫn phải giữ snapshot cũ và lịch sử không bị sửa ngầm.

## 12. Quan sát bằng dữ kiện

Bản ghi tối thiểu cho **mô hình học tập riêng**:

```text
epoch | revision trước/sau | ACK trước/sau
seq đầu/cuối pending | số pending | số bước replay
x base | x predicted trước/sau | right | waiting
```

Không cần thông tin cá nhân để hiểu các bất biến. Giữ dữ liệu bài thử tách khỏi dữ liệu người chơi thật.

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng |
|---|---|---|
| Snapshot nào cũng giật lùi | Chỉ thay snapshot, quên replay | Pending còn nhưng prediction bằng base |
| Đi thêm sau correction | Replay trên prediction cũ | Điểm xuất phát không phải snapshot.state |
| Cổng đổi mà client không biết | Chỉ so ACK | ACK bằng, revision tăng, right khác |
| Tiếng bước chân lặp | Tác dụng phụ trong reducer | Cùng seq tạo nhiều cue |
| Prediction đứng sau một lúc | Chạm cap | Pending bằng cap, issue trả null |
| Phiên mới bị kéo về state cũ | Thiếu epoch hoặc giữ pending cũ | Snapshot/pending thuộc phiên khác |
| Correction tăng không dứt | Luật/config/state khác nhau | Cùng input nhưng điều kiện reducer khác |
| State hỏng sau lỗi | Commit trước validate xong | View đổi dù accept ném lỗi |

Số correction lớn không tự giải thích nguyên nhân. Lưu state và input tối thiểu để tái tính một kịch bản trong bộ nhớ, thay vì chỉ nhìn hình ảnh cuối.

## 13. Lỗi thường gặp và cách sửa

### Lỗi 1. Gửi kết quả thay ý định

**Biểu hiện:** client đặt tọa độ dự đoán rồi dùng nó như state chung.

**Nguyên nhân/hệ quả:** trộn quyền tạo input với quyền quyết định kết quả; thay đổi cổng từ authority không còn được áp nhất quán, nên các bản mô phỏng có thể công nhận vị trí khác nhau.

**Sửa:** input và state tách biệt. Authority áp luật; prediction chỉ là tính tạm. Snapshot mới có quyền thay prediction.

### Lỗi 2. ACK ngay khi nhận input

**Biểu hiện:** client loại input chưa được authority mô phỏng, rồi mất chuyển động.

**Nguyên nhân/hệ quả:** nhầm biên nhận với mốc xử lý; snapshot chưa chứa kết quả của input nhưng client đã bỏ dữ kiện cần replay.

**Sửa:** ACK là mốc đã xử lý liên tục. Nếu cần biên nhận ở tầng khác, dùng tên và hợp đồng khác.

### Lỗi 3. Replay mọi input từ đầu phiên

**Biểu hiện:** hành động đã nằm trong snapshot bị thực hiện lại.

**Nguyên nhân/hệ quả:** không dùng ACK để cắt đúng tiền tố đã xử lý; cùng input góp vào snapshot rồi lại được cộng thêm, gây đi quá hoặc phát cue lặp.

**Sửa:** chỉ replay seq lớn hơn ACK của snapshot. State và ACK phải đi thành gói logic.

### Lỗi 4. Xóa hết pending khi có snapshot

**Biểu hiện:** mất phản hồi chưa được authority xử lý.

**Nguyên nhân/hệ quả:** coi việc nhận snapshot là đã xác nhận mọi input; phần sau ACK biến mất, khiến client nhảy về quá khứ rồi đợi authority bắt kịp.

**Sửa:** lọc theo ACK, không theo sự kiện “vừa có snapshot”. Snapshot mới có thể giữ nguyên ACK.

### Lỗi 5. Đọc phím hiện tại cho lịch sử

**Biểu hiện:** vừa thả phím thì replay coi cả những bước trước là đã thả.

**Nguyên nhân/hệ quả:** đọc thiết bị thay vì dữ liệu input đã chụp; cùng lịch sử logic cho kết quả khác tùy thời điểm chạy lại.

**Sửa:** chụp và giữ dữ liệu từng bước. Không đọc bàn phím trong reducer.

### Lỗi 6. Dùng thời gian frame khi replay

**Biểu hiện:** cùng lịch sử cho khoảng đi khác trên máy vẽ nhanh/chậm.

**Nguyên nhân/hệ quả:** lấy delta time hiện tại của render để tính lại bước cũ; thay đổi số frame làm đổi quãng đường và correction lặp lại.

**Sửa:** giữ hợp đồng bước cố định. Bài dùng lượng dịch chuyển cố định, không nhận delta time từ render.

### Lỗi 7. Commit một phần

**Biểu hiện:** base mới nhưng pending/ACK cũ sau lỗi.

**Nguyên nhân/hệ quả:** sửa trường nội bộ trước khi kiểm tra hết snapshot/lịch sử; một lần accept thất bại vẫn phá bất biến của lần tiếp theo.

**Sửa:** tính vào biến tạm rồi commit cùng lúc. So view trước/sau ca bị lỗi.

### Lỗi 8. Cắt lịch sử khi đầy

**Biểu hiện:** bộ nhớ giới hạn nhưng không đủ dữ kiện ở ACK tiếp theo.

**Nguyên nhân/hệ quả:** dùng việc bỏ input chưa ACK để giữ cap; client không thể dựng lại prediction từ baseline mà không đoán mất phần lịch sử.

**Sửa:** giới hạn prediction. Nếu mất lịch sử, dùng cơ chế baseline mới rõ ràng, không bịa input.

### Lỗi 9. Làm mượt collider

**Biểu hiện:** tương tác phụ thuộc đường trượt hình ảnh.

**Nguyên nhân/hệ quả:** đưa drawX trở lại state hoặc collider; tốc độ chuyển mềm của giao diện làm thay đổi luật tương tác dù authority không đổi.

**Sửa:** sửa logic ngay; offset chỉ để vẽ. Thay đổi không liên tục có thể snap.

### Lỗi 10. Xem 405 ca là kiểm định toàn hệ thống

**Biểu hiện:** tuyên bố engine/hạ tầng sẵn sàng dù chỉ chạy JavaScript.

**Nguyên nhân/hệ quả:** đánh đồng bằng chứng reducer với kiểm định tích hợp; lỗi thiết bị, khôi phục state engine hoặc trình bày chưa hề được thử vẫn bị bỏ sót.

**Sửa:** ghi ranh giới bằng chứng. Không mượn kết quả mô hình để bảo đảm những gì chưa thử.

**Đối chiếu Sai → Đúng cho từng lỗi:**

| Lỗi | Sai | Đúng trong hợp đồng của bài |
|---:|---|---|
| 1 | Dùng clientX = 15 làm vị trí chung khi right chính thức = 10 | Authority tính state theo luật; replay từ snapshot chỉ cho prediction tối đa 10 |
| 2 | Nhận input 2 là ACK 2 dù state mới chứa input 1 | Giữ ACK 1 tới khi input 2 đã chạy xong reducer |
| 3 | Snapshot ACK 2 rồi replay seq 1,2,3 | Replay riêng seq 3 vì tác động của 1,2 đã nằm trong snapshot |
| 4 | Có snapshot ACK 1 thì đặt pending rỗng dù đã tạo tới 3 | Lọc giữ seq 2,3 và replay từ state của snapshot |
| 5 | Khi replay seq 2, đọc phím hiện tại đã thả thành dx = 0 | Dùng dx = 1 đã chụp cho seq 2, bất kể phím hiện tại |
| 6 | Dùng delta render 8 ms cho một lần replay, 16 ms cho lần khác | Cùng dx = 1 của một bước luôn dịch tối đa 3 đơn vị trong bài |
| 7 | Gán base trước rồi mới thấy ACK 7 vượt seq đã tạo 5 | Kiểm tra ACK, tính candidate; nếu lỗi thì view không đổi |
| 8 | Cap 2: có [1,2], thêm 3 rồi xóa 1 khi chưa ACK | Lần tạo thêm trả null; giữ [1,2], sau ACK 1 mới tạo seq 3 |
| 9 | Correction logic x = 10 nhưng collider vẫn theo drawX = 12.5 | Collider/tương tác đọc x = 10; chỉ hình ảnh được offset |
| 10 | Ghi “đã kiểm chứng mạng/engine” vì 405 kịch bản trong bộ nhớ qua | Ghi đúng phạm vi reducer và các ca đã chạy; tách kiểm định tích hợp chưa làm |

## 14. Bài thực hành

Mỗi bài có dữ kiện riêng. Không lấy kết quả bài trước làm đầu vào bài sau. Stride luôn 3, biên trái luôn 0. Không cần kết nối hoặc mở ứng dụng đang vận hành.

### Bài 1. Snapshot không phải hiện tại của client

**Đề:** baseline x = 6, right = 30, ACK 0. Client đã tạo seq 1,2,3 với dx = +1,+1,-1. Snapshot mới ACK 1, state x = 9, right = 30. Tính prediction trước snapshot, pending sau snapshot và prediction sau reconciliation. Nếu chỉ thay snapshot thì mất bao nhiêu đơn vị so với prediction đúng?

<details>
<summary>Đáp án và cách tính bài 1</summary>

Trước snapshot: 6 -> 9 -> 12 -> 9, prediction 9.

ACK 1 loại seq 1, pending còn 2,3. Từ base 9, replay +1 được 12, rồi -1 được 9.

Chỉ gán snapshot cũng cho 9 trong tình huống đặc biệt này, nên sai lệch vị trí cuối bằng 0, nhưng không chứng minh thuật toán đó đúng. Pending vẫn phải giữ vì authority chưa xử lý hai input còn lại. Hai cách có thể cho cùng số ngẫu nhiên dù ý nghĩa lịch sử khác nhau.

</details>

### Bài 2. Biên mới thay đổi kết quả

**Đề:** client tạo seq 1,2,3,4 đều dx = +1 từ x = 6, right = 30. Snapshot ACK 2, state x = 8, right = 8, revision mới hơn. Tính prediction trước/sau snapshot và pending. Có được giữ kết quả cũ của seq 3,4 không?

<details>
<summary>Đáp án và cách tính bài 2</summary>

Trước snapshot: 6 -> 9 -> 12 -> 15 -> 18.

ACK 2 loại 1,2, giữ 3,4. Base mới 8, right 8. Replay đi phải hai lần đều bị chặn ở 8. Prediction mới 8.

Không giữ 15 hoặc 18. Giữ input, rồi tính lại theo state mới. Snapshot có thể khác do sự kiện đổi biên, không cần giả định input sai hình dạng.

</details>

### Bài 3. Cùng ACK, revision mới

**Đề:** client đã chấp nhận epoch E, revision 7, ACK 3; pending seq 4 đi phải, seq 5 đứng yên. Ba snapshot đúng cấu trúc tới lần lượt:

1. Epoch E, revision 8, ACK 3, state {x: 4, right: 5}.
2. Epoch E, revision 7, ACK 3, state {x: 9, right: 30}.
3. Epoch F, revision 100, ACK 3, state {x: 2, right: 30}.

Snapshot nào được chấp nhận, prediction cuối bao nhiêu?

<details>
<summary>Đáp án và cách tính bài 3</summary>

Snapshot 1 được chấp nhận: revision tăng trong cùng epoch, dù ACK bằng. Replay seq 4: clamp(4 + 3, 0, 5) = 5; seq 5 đứng yên, vẫn 5.

Snapshot 2 bị bỏ vì revision 7 không mới hơn 8.

Snapshot 3 bị bỏ vì khác epoch; không so revision xuyên phiên.

Prediction cuối {x: 5, right: 5}; pending vẫn 4,5.

</details>

### Bài 4. Giới hạn lịch sử

**Đề:** predictor mới ACK 0, cap 2. Gọi issue(+1), issue(0), issue(-1). Authority xử lý input đầu, gửi snapshot ACK 1. Gọi tiếp issue(-1). Liệt kê seq được tạo, lời gọi trả null, pending sau mỗi mốc. Có input nào bị xóa do đầy không?

<details>
<summary>Đáp án và cách tính bài 4</summary>

Hai lần đầu tạo seq 1,2; pending [1,2].

Lần ba đầy nên trả null, không tạo seq 3, không mô phỏng thêm và không xóa input cũ. Predictor chờ.

Snapshot ACK 1 loại seq 1, pending [2], giải phóng một chỗ.

Lần gọi sau tạo seq 3 với dx = -1, pending [2,3]. Không có khoảng trống seq hoặc input mất vì cắt hàng đợi.

</details>

### Bài 5. Hiển thị không phải mô phỏng

**Đề:** hình đang ở x = 20, sau reconciliation prediction 12. Offset ban đầu bằng vị trí đang vẽ trừ prediction mới; half-life 100 ms. Prediction không đổi trong 200 ms. Tính offset/drawX ở 0,100,200 ms. Vị trí nào dùng cho tương tác chậu cây?

<details>
<summary>Đáp án và cách tính bài 5</summary>

Offset đầu 20 - 12 = 8.

| Mốc | Offset | drawX |
|---|---:|---:|
| 0 ms | 8 | 20 |
| 100 ms | 4 | 16 |
| 200 ms | 2 | 14 |

Tương tác dùng state mô phỏng x = 12 của nguyên mẫu, không dùng vị trí đang vẽ. Kết quả được công nhận vẫn do authority quyết định theo thiết kế trò chơi.

Nếu đây là đổi phòng tức thời có thể chọn snap thay cho chuyển mềm.

</details>

### Bài 6. Snapshot mâu thuẫn

**Đề:** predictor epoch G, revision 4, ACK 2, đã tạo tới seq 5, pending [3,4,5]. Snapshot revision 6, ACK 7 có state đúng hình dạng. Lập trình viên nói “gán base mới trước, xóa pending rồi tính tiếp”. Lỗi ở đâu? accept phải làm gì? Viết assertion về tính nguyên vẹn.

<details>
<summary>Đáp án và cách tính bài 6</summary>

ACK 7 vượt seq lớn nhất đã tạo là 5, không đối chiếu được lịch sử. Gán base trước làm state đổi một phần dù snapshot không thể chấp nhận.

accept phải ném lỗi trước commit. View sau phải giống trước, gồm base, prediction, pending, ACK, revision và waiting.

```js
const before = predictor.view();
assert.throws(() => predictor.accept(inconsistentSnapshot));
assert.deepEqual(predictor.view(), before);
```

Đây là đoạn minh họa khi predictor và inconsistentSnapshot đã có sẵn, không phải khối độc lập thay chương trình mục 8. Giao diện thật cần thêm quy tắc báo lỗi/khôi phục, không xóa lịch sử rồi tiếp tục như bình thường.

</details>

## 15. Câu hỏi tự kiểm tra

Trả lời trước khi mở đối chiếu:

1. Tại sao gửi dx thay vì yêu cầu công nhận predicted.x?
2. ACK nghĩa là đã nhận hay đã xử lý?
3. Sau snapshot ACK k, replay input nào, từ state nào?
4. Snapshot cùng ACK có thể quan trọng không?
5. Vì sao không đọc phím trong replay?
6. Vì sao input bị biên chặn vẫn giữ tới ACK?
7. Tại sao không xóa đầu pending khi đầy?
8. Qua mọi assertion có chứng minh engine chạy xác định không?
9. Correction logic và hình ảnh có bắt buộc cùng tốc độ không?
10. Vì sao cần epoch dù revision tăng trong một phiên?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. Input là ý định; authority áp luật chung để quyết định kết quả. Gửi predicted.x như sự thật sẽ bỏ qua khác biệt state thế giới, chẳng hạn cổng vừa khép.
2. ACK là mốc đã xử lý liên tục theo seq của bài, không chỉ là đã nhận. Chỉ mốc xử lý bảo đảm snapshot đã chứa tác động của tiền tố mà client sắp bỏ.
3. Replay các input có seq lớn hơn k theo thứ tự, bắt đầu từ bản sao snapshot.state. Bắt đầu từ prediction cũ sẽ tính lặp phần kết quả chưa được loại đúng.
4. Có. Sự kiện đổi biên có thể tăng revision mà giữ nguyên ACK; chỉ so ACK sẽ bỏ mất state thế giới mới ảnh hưởng tới replay.
5. Phím hiện tại không mô tả input của bước quá khứ. Giữ input đã chụp giúp cùng lịch sử được áp lại đúng ý định dù người chơi vừa thả hoặc đổi phím.
6. Input bị chặn vẫn là một bước hợp lệ đã tạo. Nó phải nằm trong chuỗi tới khi ACK xác nhận xử lý để không tạo khoảng trống hoặc đổi ý nghĩa của các seq sau.
7. Xóa đầu pending chưa ACK làm mất dữ kiện dựng lại prediction từ snapshot. Ngừng tạo input khi đầy giữ tính đúng và chỉ tiếp tục khi ACK giải phóng chỗ.
8. Không. Assertion chỉ kiểm tra reducer số nguyên và các hợp đồng/kịch bản đã nêu; state nội bộ, thứ tự cập nhật và cam kết của engine chưa được tích hợp hoặc thử.
9. Không. Logic phải sửa ngay để luật đúng; hình ảnh có thể dùng offset giảm dần hoặc snap. Dùng tốc độ chuyển mềm cho collider sẽ làm trình bày thay đổi mô phỏng.
10. Phiên khác có baseline và lịch sử khác nên revision không so xuyên phiên. Epoch giúp nhận ra snapshot cũ không thuộc predictor hiện tại; bản thân nó không chứng minh nguồn gốc snapshot.

</details>

## 16. Checklist nghiệm thu

### Hợp đồng và mô phỏng

- [ ] Ghi rõ x/right là đơn vị nguyên, stride = 3, bước logic 50 ms và không coi một lần nhận snapshot là một bước thời gian.
- [ ] Xác nhận payload input chỉ mô tả epoch/seq/dx; không có nhánh công nhận trực tiếp predicted.x của client.
- [ ] Đối chiếu seq, revision và tick thế giới; chạy ca đổi right làm revision tăng khi ACK không đổi.
- [ ] Chứng minh ACK đi kèm state của tiền tố đã xử lý liên tục; input bị biên chặn vẫn được ACK.
- [ ] Liệt kê đủ mọi trường reducer đọc; khi thêm cơ chế mới, bổ sung state hoặc lịch sử phù hợp thay vì chỉ sao chụp vị trí.
- [ ] Kiểm tra reducer không đọc phím/đồng hồ hoặc phát tác dụng phụ; cùng dữ kiện và cấu hình cho cùng kết quả trong miền thử.
- [ ] Đối chiếu cấu hình hai phía và quy tắc epoch; có đường chuyển baseline trước khi seq/revision hết miền số an toàn.

### Lịch sử và hiệu chỉnh

- [ ] Với mỗi issue thành công, giữ một input bất biến; pending liên tục từ ACK + 1 tới input mới nhất.
- [ ] Khi ACK tăng, chỉ loại seq đã xử lý; kiểm tra snapshot ACK không đổi vẫn giữ đầy đủ pending.
- [ ] Từ snapshot.state mới, replay đúng thứ tự; dùng oracle hoặc tính tay để chứng minh không replay trên prediction cũ.
- [ ] Cho input bị thiếu seq vào authority: báo lỗi, ACK/state không tiến; không tự lấp khoảng trống.
- [ ] Thử snapshot cũ, trùng và khác epoch đúng cấu trúc: không kéo lùi state hoặc trộn phiên.
- [ ] Thử revision mới/ACK bằng với biên mới: predictor nhận state mới và chạy lại phần còn chờ.
- [ ] Thử ACK lùi, vượt input đã tạo hoặc state sai: accept báo lỗi và toàn bộ view không đổi.
- [ ] Lấp cap, gọi issue thêm: nhận null, seq không nhảy, pending không bị cắt; ACK tiến thì giải phóng chỗ.

### Trình bày và bằng chứng

- [ ] Tách state mô phỏng khỏi drawX; truy vết tương tác không đọc render offset.
- [ ] Sửa logic ngay sau snapshot; thay half-life không làm đổi vị trí mô phỏng hoặc kết quả tương tác.
- [ ] Nêu được điều kiện correction mềm, snap và cách tính offset mới từ vị trí đang vẽ khi có correction kế tiếp.
- [ ] Với cue tạm, định danh theo epoch/seq/loại; replay không phát trùng và kết quả chính thức không được thay bằng cue.
- [ ] Chạy ca biên trái/phải, ACK, độ mới, bản sao và cap; đối chiếu đủ bốn dòng đầu ra chuẩn mục 8.1.
- [ ] Dùng oracle/tính tay độc lập cho vị trí, không gọi cùng implementation để tạo đáp án mong đợi.
- [ ] Ghi rõ mô hình chỉ trong bộ nhớ; không báo kiểm chứng mạng, engine, render Mermaid hoặc thiết bị khi chưa chạy.

## 17. Thuật ngữ

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| Authority | Nơi quyết định kết quả được công nhận |
| Baseline/base | State chính thức mới nhất client chấp nhận |
| Prediction | State tạm sau input chưa xác nhận |
| Reconciliation | Dựng lại prediction từ state chính thức và pending |
| Replay | Chạy lại reducer với input đã lưu |
| Pending | Input đã tạo chưa được ACK xử lý |
| ACK | Mốc input xử lý liên tục theo hợp đồng |
| Revision | Thứ tự cập nhật state trong phiên |
| Epoch | Identity phiên của state và lịch sử |
| Correction | Sửa khác biệt giữa dự đoán và dữ kiện mới |
| Render offset | Độ lệch chỉ dùng để vẽ chuyển mềm |
| Hàm thuần | Không sửa đầu vào hoặc gây tác dụng phụ ngoài; kết quả theo dữ kiện truyền vào |

**Điều cần nhớ:** predictor giúp phản hồi ngay, không giúp predictor trở thành authority. Khi có dữ kiện chính thức mới, lấy nó làm base, bỏ input đã xử lý rồi chạy lại phần input còn hợp lệ đúng thứ tự. Làm mượt chỉ thay cách nhìn thấy correction, không thay sự thật mà mô phỏng sử dụng.

## 18. Tài liệu tham khảo

Các nguồn là tài liệu gốc của tác giả hoặc tài liệu chính thức, đối chiếu ngày **17/12/2026**. Mã nhà kính, số liệu, hợp đồng ACK/revision và bài tập là mô hình tự xây dựng, không chép triển khai thư viện.

1. [Gabriel Gambetta: Client-Side Prediction and Server Reconciliation](https://gabrielgambetta.com/client-side-prediction-server-reconciliation.html). Đối chiếu đánh số input, xác nhận phần đã xử lý và áp lại phần còn chờ.
2. [Unity Netcode for Entities 1.9: Introduction to prediction](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/intro-to-prediction.html). Đối chiếu rollback/replay; không phải API ví dụ JavaScript.
3. [Unity Netcode for Entities 1.9: Command stream](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/command-stream.html). Đối chiếu thu thập, lưu và xử lý input theo bước.
4. [Unity Netcode for GameObjects 2.2.0: Client anticipation](https://mp-docs.dl.it.unity3d.com/netcode/2.2.0/advanced-topics/client-anticipation/). Tài liệu phiên bản lưu trữ, phân biệt anticipation và prediction/reconciliation; không tuyên bố là mới nhất.
5. [Godot 4.5: Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html). Đối chiếu đối tượng vật lý/va chạm, không chứng minh tính xác định của mô hình.
6. [Godot 4.5: Physics interpolation introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/physics_interpolation_introduction.html). Đối chiếu bước vật lý và khung hình render.
