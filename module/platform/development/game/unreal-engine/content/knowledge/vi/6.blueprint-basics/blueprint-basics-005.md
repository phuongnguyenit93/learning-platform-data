# Tách hàm với tham số, kết quả và phạm vi biến phù hợp

> **Trọng tâm bài học:** Tách phép tính, lệnh cập nhật và dữ liệu tạm bằng chữ ký hàm có kiểu, đơn vị và kết quả rõ ràng. **Nguyên tắc cốt lõi:** Phép tính chỉ trả phương án, đúng instance mới sở hữu quyền công nhận thay đổi; giữ snapshot tại thời điểm cần đối chiếu thay vì dùng local reference hoặc một pin trả về như bằng chứng thành công.

## Mục tiêu học tập

- Viết chữ ký nêu rõ kiểu, đơn vị, miền hợp lệ và ý nghĩa từng output.
- Tách phép tính thuần từ input khỏi command có quyền ghi state của đúng instance.
- Phân loại local trung gian, member cấu hình và member runtime trong từng function.
- Tính và phân biệt InvalidRequest, InvalidGeometry, NoFit, PartialFit, Applied và Unchanged.
- Kiểm chứng Target, snapshot giá trị và object alias bằng hai instance đối chứng.

## 1. Bối cảnh và điều kiện thực hành

Tách hàm không chỉ làm graph ngắn hơn: caller cần biết đầu vào, kết quả và quyền đổi trạng thái. Bài xây bàn bố trí thẻ hiện vật, tách phép tính xem trước khỏi lệnh áp dụng trên đúng instance. PlanDeskLab cùng số liệu là thiết kế tự chứa của bài; các bảng là kết quả suy luận, không phải log đã thực thi Unreal.

Cần biết tạo Blueprint Actor, biến, Branch, struct và enum. Dùng dự án học tập riêng, không cần C++ hay plugin. Đối chiếu nền UE 5.6; API khác phiên bản được ghi caveat, luôn kiểm kiểu pin/tooltip thay vì chỉ dựa màu dây.

Giới hạn: một người chơi, lời gọi đồng bộ; một hàng thẻ trên thanh cố định. Apply thay toàn bộ bố trí, không cộng thêm. Sản phẩm là dữ liệu và báo cáo, không spawn mesh theo số thẻ. Chưa có SaveGame, mạng, tác vụ chờ, bản đóng gói hay đo hiệu năng.

## 2. Hợp đồng hàm bắt đầu từ một câu hỏi

“Tính được phương án nào?” khác “Bàn này có chấp nhận phương án đó không?”. Câu đầu chỉ cần dữ kiện; câu sau cần trạng thái của đúng instance. Gộp chúng sẽ khiến UI xem trước có thể vô tình cập nhật gameplay.

Chữ ký nên đọc được ngay:

```text
EvaluateLayout(
    RequestedCount: Integer,
    StripWidthCm: Integer,
    CardWidthCm: Integer,
    GapCm: Integer
) -> Quote: ST_LayoutQuote
```

Tên pin có đơn vị tốt hơn `Calculate(Value)->Success`. Quote nhóm các số cùng mô tả một phương án; một output đơn có tên vẫn phù hợp khi bài toán chỉ trả một đại lượng.

Command của bài trả ba thông tin độc lập: `bAccepted` xác nhận yêu cầu được nhận, `bChanged` nói bố trí thực sự đổi, `Reason` giải thích. Áp lại đúng bố trí trả true/false/Unchanged; bị khóa trả false/false/Locked. Return chỉ nói lời gọi đồng bộ đã trả quyền điều khiển, không tự chứng minh nghiệp vụ thành công.



## 3. Chọn phạm vi và tác dụng phụ có chủ đích

Function Blueprint có chữ ký, quyền truy cập và lựa chọn Pure. Bài chọn EvaluateLayout là Pure vì chỉ tính từ bốn input; TryApplyLayout có exec vì được quyền đổi state. Nhãn Pure không phải mẹo giấu dây exec của một lệnh. [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6)

### 3.1. Local là giấy nháp, member là dữ liệu thuộc instance

| Dữ liệu | Phạm vi | Lý do |
|---|---|---|
| ConfiguredStripWidthCm | Member cấu hình | Designer đặt trước lượt chạy |
| EffectiveStripWidthCm | Member runtime | Cấu hình đã chốt cho bàn |
| CommittedCount, CommitSerial | Member runtime | Cần còn sau lời gọi |
| QuoteLocal, BeforeLocal, ResultLocal | Local của command | Chỉ phục vụ yêu cầu hiện tại |
| CapacityLocal, UsedLocal | Local của phép tính | Trung gian không có quyền ghi state |
| DeskARef | Member của driver | Địa chỉ bàn cần qua nhiều bước thử |

Local chỉ có phạm vi trong function; class variable dành cho dữ liệu cần tồn tại và được dùng qua nhiều nơi. [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6)

Đừng biến QuoteLocal thành “last result” member chỉ để xem trong Details. Caller sau đó có thể đọc kết quả của yêu cầu trước mà tưởng là yêu cầu hiện tại. Lịch sử cần record có CaseId/StepId riêng.

### 3.2. Pure và snapshot

EvaluateLayout không tăng counter, Print, đổi text hoặc phát thông báo. Không dùng lịch đánh giá data pin làm lịch gameplay. GetSnapshot tuy Pure nhưng đọc state tại lúc được dùng; muốn giữ mốc trước command phải gán vào BeforeLocal trước lệnh, không kéo lại getter sau lệnh rồi gọi nó là “trước”.

### 3.3. Hàm trả ngay không chứa việc chờ

Function không phải nơi đặt latent node. Nếu muốn animation sau áp dụng, command xác nhận state, trả snapshot, rồi phần trình bày mới chạy. Nếu việc xác nhận phải chờ, cần API request/result đến sau có định danh và lifetime rõ. Không thêm Delay vào giữa rồi vẫn gán Boolean trả ngay nghĩa “mọi việc đã hoàn tất”.



## 4. Dữ liệu giá trị, tham chiếu và quyền sửa

Struct nhóm dữ liệu liên quan; Make/Break/Set Members giúp làm việc với các field. [Struct Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6)

Snapshot của bài chỉ chứa scalar, không có Object Reference. Các tham số struct truyền bằng giá trị, không bật Pass-by-Reference: hàm đọc input và trả record mới. Kiểm khai báo tham số, không chỉ nhìn hình pin. Khi mở rộng sang container, xác định API trả phần tử thật hay bản lấy ra rồi sửa/ghi trả đúng nguồn nếu cần.

Sao chép DeskRef không clone bàn. LocalDeskRef vẫn có thể gọi command trên cùng object; phạm vi local của biến không hạn chế tác dụng phụ qua địa chỉ đó. Vì thế “không bật Pass-by-Reference” không đồng nghĩa “không thể đổi object”.

Public cho API driver cần gọi, state nội bộ không mở ghi từ Blueprint khác. Private/Pure/Is Valid hỗ trợ hợp đồng nhưng không tự xác nhận đúng Target, readiness hay quyền mạng. Bài không xây hệ thống authority hoặc phân quyền.



## 5. Sản phẩm mẫu: đặc tả PlanDesk

PlanDesk lập bố trí thẻ trên **một thanh trống**. Mỗi lần áp dụng là chọn lại toàn bộ số thẻ; không có phép “còn trống bao nhiêu sau lần trước rồi đặt thêm”.

### 5.1. Luật tính và đơn vị

Bốn input của `EvaluateLayout`:

| Input | Kiểu | Miền hợp lệ | Ý nghĩa |
|---|---|---|---|
| `RequestedCount` | Integer | 1–8 | Số thẻ muốn có trong bố trí mới |
| `StripWidthCm` | Integer | 0–1200 | Chiều dài thanh, cm nguyên |
| `CardWidthCm` | Integer | 10–200 | Chiều rộng một thẻ, cm nguyên |
| `GapCm` | Integer | 0–20 | Khoảng giữa hai thẻ kề nhau, cm nguyên |

Không có khoảng hở bắt buộc ở hai đầu. Nếu đặt `n>0` thẻ:

```text
UsedWidthCm(n) = n * CardWidthCm + (n - 1) * GapCm
UsedWidthCm(0) = 0
```

Số thẻ tối đa theo hình học:

```text
CapacityCount = floor((StripWidthCm + GapCm) / (CardWidthCm + GapCm))
FitCount = min(RequestedCount, CapacityCount)
```

Chỉ tính sau khi input hợp lệ. Với số không âm và mẫu số dương trong miền này, phép chia Integer bỏ phần lẻ cho kết quả cần dùng. Không làm tròn gần nhất vì một phần thẻ không được tính là chỗ đặt đủ một thẻ.

Ví dụ W=350, C=100, G=10:

- Mẫu số 110, tử số 360.
- Capacity là 3, không phải 3,27 thẻ và không phải 4.
- Ba thẻ dùng 300+20=320 cm.
- Còn 30 cm.
- Yêu cầu 4 thẻ chỉ cho phương án xem trước 3 thẻ; bàn không tự áp dụng một phần.

Các giới hạn giữ phép tính nhỏ và có thể đối chiếu. Không suy rằng mọi phép nhân Integer trong một tính năng khác đều không thể tràn. Nếu đổi miền đầu vào, cần xem lại phép cộng, nhân, chia và lý do từ chối trước khi dùng lại graph.

### 5.2. Phân loại phương án

Tạo enum `E_LayoutFit` gồm:

```text
NotEvaluated
InvalidRequest
InvalidGeometry
NoFit
PartialFit
FitsAll
```

Thứ tự đánh giá cố định:

1. Số lượng không trong 1–8 → `InvalidRequest`.
2. Bất kỳ số đo ngoài miền → `InvalidGeometry`.
3. FitCount bằng 0 → `NoFit`.
4. FitCount nhỏ hơn RequestedCount → `PartialFit`.
5. Còn lại → `FitsAll`.

`NotEvaluated` chỉ dành cho kết quả lệnh bị chặn trước khi gọi phép tính. `EvaluateLayout` không trả trạng thái này.

Nếu input lỗi, Quote trả FitCount=0, UsedWidthCm=0, SpareWidthCm=0. Số 0 ở đây không mô tả thanh đã đo; Status lỗi mới là phần quyết định. Nếu geometry hợp lệ nhưng không vừa thẻ nào, SpareWidthCm bằng nguyên chiều rộng thanh.

### 5.3. Kiểu dữ liệu cần tạo

`ST_LayoutQuote`:

| Field | Kiểu | Giá trị mặc định |
|---|---|---|
| Status | E_LayoutFit | NotEvaluated |
| RequestedCount | Integer | 0 |
| FitCount | Integer | 0 |
| UsedWidthCm | Integer | 0 |
| SpareWidthCm | Integer | 0 |

`ST_DeskSnapshot`:

| Field | Kiểu | Mặc định |
|---|---|---|
| bReady | Boolean | false |
| bLocked | Boolean | false |
| Count | Integer | 0 |
| UsedWidthCm | Integer | 0 |
| Serial | Integer | 0 |

`ST_ApplyResult`:

| Field | Kiểu | Mặc định |
|---|---|---|
| bAccepted | Boolean | false |
| bChanged | Boolean | false |
| Reason | Name | NotReady |
| Quote | ST_LayoutQuote | Giá trị mặc định của struct |
| Before | ST_DeskSnapshot | Giá trị mặc định của struct |
| After | ST_DeskSnapshot | Giá trị mặc định của struct |

`Reason` là Name với tập mã khép kín của bàn thử: `NotReady`, `Locked`, `InvalidRequest`, `InvalidGeometry`, `NoFit`, `PartialFit`, `Applied`, `Unchanged`, `SerialLimit`, `InternalContractError`. Không nhận Reason từ người gọi và không dùng Text đã dịch làm điều kiện Branch.

### 5.4. Cấu hình và state của mỗi bàn

Tạo `BP_PlanDesk` kế thừa Actor, với Scene Root mặc định. Không cần Mesh để chứng minh logic.

Cấu hình được phép sửa ở instance trước lượt chạy:

- `ConfiguredStripWidthCm`: Integer, mặc định 350.
- `ConfiguredCardWidthCm`: Integer, mặc định 100.
- `ConfiguredGapCm`: Integer, mặc định 10.
- `bStartLocked`: Boolean, mặc định false.

Các member nội bộ không cho caller ghi:

- `EffectiveStripWidthCm`, `EffectiveCardWidthCm`, `EffectiveGapCm`.
- `bReady=false`, `bLocked=false`.
- `CommittedCount=0`, `CommittedUsedWidthCm=0`, `CommitSerial=0`.

Bài không tự khởi tạo từ Event BeginPlay của bàn. Driver sẽ gọi `InitializeDesk` rõ ràng, tránh suy thứ tự BeginPlay giữa các Actor. Không có Tick, timer, dispatcher hoặc animation trong BP này.

Một giới hạn riêng cho serial: không chấp nhận lần đổi bố trí mới khi Serial đã đạt 1.000.000. Yêu cầu `Unchanged` không tăng serial nên được xét trước cổng giới hạn này. Giới hạn là luật của fixture, không phải giới hạn engine.

## 6. Tạo các hàm và chốt đường dữ liệu

Trong My Blueprint, tạo từng function rồi khai báo input/output bằng đúng kiểu. Tạo local variable khi đang mở graph của function, không kéo một member cũ vào rồi đổi tên thành “Local”. Compile sau khi đổi chữ ký và kiểm lại mọi call site.

Đây là bước thao tác chung; phần quan trọng hơn là các hợp đồng dưới đây. Những tên viết dạng mã trong các block là sơ đồ nối node, không phải mã có thể dán trực tiếp vào Editor.

### 6.1. Bảng hàm của BP_PlanDesk

| Hàm | Quyền | Pure | Input | Output | Được ghi gì? |
|---|---|---|---|---|---|
| EvaluateLayout | Public | Có | Bốn Integer theo đặc tả | Quote | Chỉ local của lần tính |
| GetSnapshot | Public | Có | Không | Snapshot | Không ghi |
| InitializeDesk | Public | Không | Không | bReadyAfter | Latch cấu hình và state lần đầu |
| SetLocked | Public | Không | bNewLocked: Boolean | bAccepted: Boolean | Chỉ bLocked khi đã ready |
| TryApplyLayout | Public | Không | RequestedCount: Integer | Result: ST_ApplyResult | Ba field bố trí khi đủ điều kiện |

Lý do để phép tính là Public trong fixture: driver có thể kiểm các input biên mà không sửa cấu hình bàn. Điều này không làm phép tính trở thành lệnh có quyền ghi state.

Không thêm các tham số mặc định âm thầm cho bốn số của EvaluateLayout. Khi tạo call site, nối đủ bốn pin. Nếu pin chưa nối vẫn có literal trên node, literal đó là input thực tế, không phải yêu cầu tự đọc cấu hình của Target.

### 6.2. EvaluateLayout: phép tính không có trí nhớ

Local của function:

- `QuoteLocal: ST_LayoutQuote`.
- `CapacityLocal: Integer`.
- `FitLocal: Integer`.
- `UsedLocal: Integer`.

Đầu mỗi lần gọi, Make một ST_LayoutQuote đầy đủ với Status=NotEvaluated, RequestedCount=input, ba số kết quả bằng 0. Gán vào QuoteLocal. Mọi nhánh Return đều lấy QuoteLocal của lần gọi này.

Sơ đồ:

```text
EvaluateLayout Entry
  Make default quote, giữ RequestedCount của input
  Set QuoteLocal

  Branch RequestedCount < 1 OR RequestedCount > 8
    True:
      QuoteLocal.Status = InvalidRequest
      Return QuoteLocal

  Branch StripWidthCm < 0 OR StripWidthCm > 1200
      OR CardWidthCm < 10 OR CardWidthCm > 200
      OR GapCm < 0 OR GapCm > 20
    True:
      QuoteLocal.Status = InvalidGeometry
      Return QuoteLocal

  CapacityLocal = (StripWidthCm + GapCm) / (CardWidthCm + GapCm)
  FitLocal = Min(RequestedCount, CapacityLocal)

  Branch FitLocal == 0
    True:
      QuoteLocal.Status = NoFit
      QuoteLocal.FitCount = 0
      QuoteLocal.UsedWidthCm = 0
      QuoteLocal.SpareWidthCm = StripWidthCm
      Return QuoteLocal

  UsedLocal = FitLocal * CardWidthCm + (FitLocal - 1) * GapCm
  QuoteLocal.FitCount = FitLocal
  QuoteLocal.UsedWidthCm = UsedLocal
  QuoteLocal.SpareWidthCm = StripWidthCm - UsedLocal

  Branch FitLocal == RequestedCount
    True:  QuoteLocal.Status = FitsAll
    False: QuoteLocal.Status = PartialFit

  Return QuoteLocal
```

Dùng các node so sánh Integer, Boolean OR, Branch, cộng/trừ/nhân/chia Integer và Min Integer. Đọc kiểu của phép chia sau khi nối pin; một node chia Real rồi chuyển kiểu ở cuối là một thiết kế khác cần được kiểm riêng.

Nếu UI kiểu số của phiên bản khác hiển thị operator có khả năng type promotion, kéo phép chia từ một pin Integer, nối mẫu số Integer và đọc tooltip. Tài liệu API toán được dẫn ở cuối mô tả phép chia Integer; không cần chạy Python hoặc dùng API Python để dựng graph.

Ở nhánh FitLocal=0, không tính `(FitLocal-1)*GapCm` để rồi dùng nó làm width. Công thức n>0 phải đi kèm điều kiện n>0. Một khoảng trống âm không phải “tối ưu hóa” hợp lệ cho thanh không có thẻ.

### 6.3. GetSnapshot: trả bản ghi, không mở quyền ghi

Nối trực tiếp các member vào một Make ST_DeskSnapshot:

```text
bReady         <- bReady
bLocked        <- bLocked
Count          <- CommittedCount
UsedWidthCm    <- CommittedUsedWidthCm
Serial         <- CommitSerial
```

Return struct đó. Không có tham số Object Reference trỏ ngược lại bàn và không có setter trong Snapshot.

Với caller, cách giữ mốc đúng là:

```text
BeforeLocal = DeskARef.GetSnapshot()
ResultLocal = DeskARef.TryApplyLayout(2)
AfterLocal  = DeskARef.GetSnapshot()
```

Không kéo một GetSnapshot node duy nhất sang cả phần log “trước” và “sau” rồi cho rằng nó đã giữ giá trị cũ. Ý nghĩa trước/sau đến từ thời điểm **gán vào local**, không đến từ vị trí node ở bên trái hoặc bên phải màn hình.

### 6.4. InitializeDesk: chốt cấu hình một lần

Hàm có exec, output `bReadyAfter`; khai báo `CheckLocal: ST_LayoutQuote` là local của riêng InitializeDesk.

```text
InitializeDesk Entry
  Branch bReady
    True:
      Return true

  CheckLocal = EvaluateLayout(
      1,
      ConfiguredStripWidthCm,
      ConfiguredCardWidthCm,
      ConfiguredGapCm
  )

  Branch CheckLocal.Status == InvalidGeometry
    True:
      Return false

  EffectiveStripWidthCm = ConfiguredStripWidthCm
  EffectiveCardWidthCm  = ConfiguredCardWidthCm
  EffectiveGapCm        = ConfiguredGapCm

  CommittedCount = 0
  CommittedUsedWidthCm = 0
  CommitSerial = 0
  bLocked = bStartLocked
  bReady = true
  Return true
```

Request cố định là 1 nên nhánh InvalidRequest không phát sinh với graph đúng. Các trạng thái NoFit hoặc FitsAll của lần kiểm với q=1 chỉ nói về sức chứa; chúng không làm số đo ngoài miền thành hợp lệ hay ngược lại. Với W=0, C=100, G=10, geometry vẫn hợp lệ, InitializeDesk trả true nhưng yêu cầu đặt một thẻ sau đó sẽ NoFit.

Trong fixture không có đường public đặt bReady=false trở lại. Vì thế gọi InitializeDesk lần hai không được coi là Reset. Muốn chạy lại từ baseline, dừng và mở phiên PIE mới. Không gắn “nút reset” vào graph thật bằng cách tùy tiện ghi ba state member từ driver.

Nếu sau này cần đổi cấu hình khi chơi, bổ sung một lệnh đổi cấu hình có điều kiện và tiêu chí riêng. Không sửa EffectiveWidth giữa chừng rồi giữ Count cũ mà không kiểm lại hình học.

### 6.5. SetLocked: lệnh nhỏ với phạm vi rõ ràng

```text
SetLocked(bNewLocked)
  If not bReady:
    Return false

  bLocked = bNewLocked
  Return true
```

SetLocked không đổi Count, UsedWidth hoặc Serial. Output true chỉ nói yêu cầu khóa/mở khóa được bàn đã ready nhận; nó không nói bố trí đã đổi. Không tái sử dụng bChanged của TryApplyLayout cho hàm này nếu ý nghĩa chưa được định nghĩa.

### 6.6. TryApplyLayout: một nơi công nhận bố trí mới

Local gồm BeforeLocal, QuoteLocal và ResultLocal.

Ngay đầu hàm:

1. Gán BeforeLocal bằng GetSnapshot.
2. Make ResultLocal với bAccepted=false, bChanged=false, Reason=NotReady, Quote mặc định NotEvaluated, Before=BeforeLocal, After=BeforeLocal.
3. Chỉ thay các field cần thiết ở những nhánh bên dưới.

Sơ đồ lệnh:

```text
TryApplyLayout(RequestedCount)
  Capture BeforeLocal
  Build default ResultLocal

  If not bReady:
    Return ResultLocal

  If bLocked:
    ResultLocal.Reason = Locked
    Return ResultLocal

  QuoteLocal = EvaluateLayout(
      RequestedCount,
      EffectiveStripWidthCm,
      EffectiveCardWidthCm,
      EffectiveGapCm
  )
  ResultLocal.Quote = QuoteLocal

  Switch QuoteLocal.Status
    InvalidRequest:
      Reason = InvalidRequest; Return
    InvalidGeometry:
      Reason = InvalidGeometry; Return
    NoFit:
      Reason = NoFit; Return
    PartialFit:
      Reason = PartialFit; Return
    FitsAll:
      continue
    NotEvaluated:
      Reason = InternalContractError; Return; ghi nhánh bất khả thi ở caller

  If CommittedCount == RequestedCount
      AND CommittedUsedWidthCm == QuoteLocal.UsedWidthCm:
    bAccepted = true
    bChanged = false
    Reason = Unchanged
    Return ResultLocal

  If CommitSerial >= 1000000:
    Reason = SerialLimit
    Return ResultLocal

  CommittedCount = RequestedCount
  CommittedUsedWidthCm = QuoteLocal.UsedWidthCm
  CommitSerial = CommitSerial + 1

  ResultLocal.bAccepted = true
  ResultLocal.bChanged = true
  ResultLocal.Reason = Applied
  ResultLocal.After = GetSnapshot()
  Return ResultLocal
```

Các dòng Reason/bAccepted/bChanged trong sơ đồ đều là sửa field của ResultLocal, không phải các member ẩn. Khi dựng Blueprint, dùng các node Make hoặc Set Members in ST_ApplyResult trên local rồi nối về Return Result; không tạo một member trùng tên để tiện kéo node.

Với nhánh NotEvaluated bất khả thi, vẫn phải có output xác định trong graph thực. Giữ kết quả từ chối với Reason=`InternalContractError`, rồi ghi lỗi kiểm graph ở caller nếu gặp nó. Không được đi tiếp vào nhánh ghi state. Đây là phòng vệ cho một graph bị sửa sai, không đổi hợp đồng rằng EvaluateLayout đúng không trả NotEvaluated.

Lệnh không có lời gọi ra object khác, không phát dispatcher và không chờ. Vì vậy các kiểm tra rồi ghi state diễn ra trong chuỗi đồng bộ của chính fixture. Đây không phải cam kết transaction hoặc rollback cho một tính năng có callback, RPC hoặc animation bên ngoài.

### 6.7. Đường dữ liệu và đường quyền ghi

```mermaid
flowchart TD
    A[Caller giữ reference đúng bàn] --> B[Chụp snapshot trước]
    B --> C[TryApplyLayout]
    C --> D{Bàn ready?}
    D -- Không --> E[NotReady và giữ state]
    D -- Có --> F{Đang khóa?}
    F -- Có --> G[Locked và giữ state]
    F -- Không --> H[EvaluateLayout từ input và effective config]
    H --> I{Quote FitsAll?}
    I -- Không --> J[Trả quote cùng lý do từ chối]
    I -- Có --> K{Bố trí bằng state hiện tại?}
    K -- Có --> L[Unchanged không tăng Serial]
    K -- Không --> M{Serial còn trong giới hạn?}
    M -- Không --> N[SerialLimit không ghi]
    M -- Có --> O[Ghi Count Used và tăng Serial]
    O --> P[Chụp After và trả Applied]
    E --> Q[Caller đọc kết quả và snapshot]
    G --> Q
    J --> Q
    L --> Q
    N --> Q
    P --> Q
```

Phép tính không có đường quay ngược tới state của bàn. Caller có thể gọi EvaluateLayout riêng, nhưng không dùng output của lần xem trước làm quyền bỏ qua các cổng của TryApplyLayout.

## 7. Dựng bàn thử và driver có phạm vi rõ ràng

### 7.1. Danh mục đầu ra tối thiểu

Trong một vùng nội dung riêng của dự án học tập, tạo:

```text
/Game/PlanDeskLab/Types/E_LayoutFit
/Game/PlanDeskLab/Types/E_PDCase
/Game/PlanDeskLab/Types/ST_LayoutQuote
/Game/PlanDeskLab/Types/ST_DeskSnapshot
/Game/PlanDeskLab/Types/ST_ApplyResult
/Game/PlanDeskLab/BP_PlanDesk
/Game/PlanDeskLab/BP_PlanDeskDriver
/Game/PlanDeskLab/L_PlanDeskLab
```

E_PDCase có R1, R2, R3, R4, R5 và R6. Các thư mục và prefix là quy ước của bài, không phải yêu cầu engine.

Đặt hai BP_PlanDesk trong L_PlanDeskLab:

| Instance label | Strip/Card/Gap, cm | bStartLocked | Mục đích |
|---|---|---|---|
| Desk_A | 350 / 100 / 10 | false | Bàn chính |
| Desk_B | 250 / 80 / 10 | false | Đối chứng khác cấu hình |

Có thể đặt chúng tại X=-200 và X=200 để chọn dễ hơn. Transform không tham gia công thức bố trí; không gọi GetActorScale để nhân vào Width. Các input là số đo của mô hình dữ liệu, không được suy từ mesh chưa tồn tại.

### 7.2. Khai báo BP_PlanDeskDriver

Member:

- DeskARef, DeskBRef: BP_PlanDesk **Object Reference**, Instance Editable.
- CaseToRun: E_PDCase, Instance Editable, mặc định R1.

Local của RunCase:

- QuoteLocal: ST_LayoutQuote.
- ResultLocal: ST_ApplyResult.
- SnapshotLocal, OldSnapshotLocal, CopyLocal: ST_DeskSnapshot.
- bInitA, bInitB: Boolean.

Tạo function `RunCase` không Pure. Đặt Event BeginPlay của driver gọi RunCase. Driver không có Tick.

Preflight của RunCase:

1. Kiểm Is Valid cho cả hai ref, rồi kiểm A khác B.
2. Nếu thiếu hoặc hai ref trùng nhau, Print một bản ghi `PD_PRECHECK_BLOCKED` và Return; không chạy ca với Target mặc định.
3. Print trạng thái ban đầu của cả hai bàn; Count/Used/Serial phải bằng 0 và Ready=false trong phiên mới.
4. Switch CaseToRun.
5. Khởi tạo rõ ràng theo ca; không dựa vào BeginPlay của bàn.

Direct function call cần reference tới đúng object; một function có cùng tên trên class không tự chọn instance người dùng đang nhìn. [Function Calls](https://dev.epicgames.com/documentation/en-us/unreal-engine/function-calls-in-unreal-engine?application_version=5.6), [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6)

### 7.3. Log là trách nhiệm của caller

Tạo hai helper Private, không Pure trong driver:

```text
PrintDeskSnapshot(
    StepId: Name,
    DeskId: Name,
    Snapshot: ST_DeskSnapshot
) -> không output

PrintApplyResult(
    StepId: Name,
    DeskId: Name,
    Result: ST_ApplyResult
) -> không output
```

Dùng Format Text hoặc ghép chuỗi rõ tên field rồi Print String. Helper chỉ đọc input đã nhận. Không gọi GetSnapshot bên trong helper vì caller cần in đúng bản đã chụp, không phải dữ liệu mới hơn.

Mẫu dòng do bài tự định nghĩa:

```text
PD|R1-S2|A|accepted=true|changed=true|reason=Applied
PD|R1-S2|A|before=0,0,0|after=2,210,1|quote=FitsAll,2,210,140
```

Quy ước bộ ba snapshot là Count, UsedWidthCm, Serial. Bản log đầy đủ vẫn phải có Ready và Locked khi kiểm cổng. Dòng trên là **mẫu mong đợi**, không phải output đã thu.

Để quan sát output của một node impure, lưu Result vào local ngay sau lời gọi rồi đưa local vào helper. Không nối nhầm output của node TryApplyLayout từ một nhánh chưa chạy. Với các ca có nhiều lần gọi, đặt StepId khác nhau.

### 7.4. Lỗi dựng graph phải được giữ nguyên làm bằng chứng

Nếu Compile báo sai kiểu hoặc mất pin sau sửa chữ ký, sửa chữ ký và call site trước khi Play. Không thêm auto-conversion tùy tiện để màu dây biến mất. Nếu input Width đang thành Float, xem lại node toán và struct.

Nếu driver không hợp lệ, ghi BLOCKED và nguyên nhân. Không điền các số mong đợi vào cột quan sát để báo ca đã đạt. Toàn bộ các ca dưới đây dùng phiên PIE mới, trừ những bước được ghi rõ liên tiếp trong cùng một ca.

## 8. Sáu ca thử với đầu vào và kết quả đối chiếu

Mỗi ca bắt đầu từ phiên mới. R1–R5 dùng cấu hình mặc định của A và B; R6 có ba lượt cấu hình riêng được ghi rõ. Trong R1–R4, driver gọi InitializeDesk cho cả hai bàn và chỉ chạy tiếp khi cả hai trả true.

Các bảng này là chuẩn dự đoán của fixture. Người thực hành phải giữ cột quan sát riêng, ghi đúng kết quả thực tế hoặc NOT RUN.

### 8.1. PD-R1: xem trước, áp dụng và áp lại cùng bố trí

Trong một phiên:

1. Khởi tạo A và B.
2. Lưu snapshot A ban đầu.
3. Gọi EvaluateLayout trên A với q=4, W=350, C=100, G=10; lưu QuoteLocal và in nó.
4. Chụp lại A: việc xem trước không đổi state.
5. Gọi A.TryApplyLayout(2); lưu và in Result.
6. Gọi EvaluateLayout với q=3, W=350, C=100, G=10, rồi đọc A lần nữa.
7. Gọi A.TryApplyLayout(3).
8. Gọi A.TryApplyLayout(3) lần nữa.
9. Chụp B đối chứng.

| Bước | Phân loại / Reason mong đợi | bAccepted / bChanged | A: Count / Used / Serial sau bước |
|---|---|---|---|
| Khởi tạo | Ready | Không phải ApplyResult | 0 / 0 / 0 |
| Xem trước q=4 | Quote PartialFit, Fit=3, Used=320, Spare=30 | Không phải lệnh | 0 / 0 / 0 |
| Apply q=2 | Applied | true / true | 2 / 210 / 1 |
| Xem trước q=3 | Quote FitsAll, Fit=3, Used=320, Spare=30 | Không phải lệnh | 2 / 210 / 1 |
| Apply q=3 | Applied | true / true | 3 / 320 / 2 |
| Apply q=3 lần nữa | Unchanged | true / false | 3 / 320 / 2 |

B phải kết thúc 0/0/0. Nếu B cũng có ba thẻ, kiểm ref ở từng call site trước khi sửa phép tính.

Nếu lần xem trước đầu tiên làm A có ba thẻ, lỗi là quyền ghi hoặc Target nằm trong graph tính; đổi số trong bảng không chữa được thiết kế đó. Nếu Apply q=3 lần hai tăng Serial thành 3, cổng Unchanged không có tác dụng hoặc đang so với mốc sai.

### 8.2. PD-R2: phép tính thuần và quy tắc làm tròn

Ca này không gọi TryApplyLayout. Sau khởi tạo A/B, driver gọi EvaluateLayout bằng các literal dưới đây, mỗi lần lưu Quote vào local mới hoặc ghi nhận trước khi tái sử dụng local.

| Mã | q / W / C / G | Status mong đợi | Fit / Used / Spare |
|---|---|---|---|
| P01 | 0 / 350 / 100 / 10 | InvalidRequest | 0 / 0 / 0 |
| P02 | 2 / 350 / 0 / 10 | InvalidGeometry | 0 / 0 / 0 |
| P03 | 1 / 89 / 90 / 0 | NoFit | 0 / 0 / 89 |
| P04 | 1 / 90 / 90 / 0 | FitsAll | 1 / 90 / 0 |
| P05 | 2 / 189 / 90 / 10 | PartialFit | 1 / 90 / 99 |
| P06 | 2 / 190 / 90 / 10 | FitsAll | 2 / 190 / 0 |
| P07 | 8 / 1200 / 10 / 0 | FitsAll | 8 / 80 / 1120 |
| P08 | 9 / 350 / 100 / 10 | InvalidRequest | 0 / 0 / 0 |
| P09 | 0 / -1 / 0 / -1 | InvalidRequest | 0 / 0 / 0 |
| P10 | 1 / 0 / 100 / 10 | NoFit | 0 / 0 / 0 |

P05 và P06 khác nhau đúng 1 cm chiều thanh:

- Hai thẻ 90 cm cần 90+10+90=190 cm.
- 189 cm không đủ toàn bộ.
- Không được làm tròn phép chia thành 2 ở P05.
- Spare=99 của P05 là phần thanh chưa dùng khi phương án chỉ đặt một thẻ; nó không đủ cho “thẻ thứ hai cộng khoảng hở” là 100 cm.

P09 chứng minh thứ tự validation: yêu cầu sai được báo trước geometry sai. P10 và P01 đều có ba số kết quả bằng 0 nhưng Status khác nhau. Do đó UI không được kiểm `UsedWidthCm==0` để đoán lý do.

Sau cả mười lời gọi, A và B vẫn Count=0, Used=0, Serial=0. Không yêu cầu số lần nội bộ engine đánh giá một Pure node phải bằng số dòng log; chỉ đối chiếu dữ liệu caller đã lưu và việc state không đổi.

### 8.3. PD-R3: thứ tự cổng và chính sách không nhận một phần

Khởi tạo hai bàn mặc định. Tất cả bước sau là chuỗi trong một phiên:

| Bước | Thao tác trên A | Kết quả mong đợi | State bố trí sau bước |
|---|---|---|---|
| 1 | SetLocked(true) | true; snapshot Locked=true | 0 / 0 / 0 |
| 2 | TryApplyLayout(0) | Locked; Quote NotEvaluated | 0 / 0 / 0 |
| 3 | SetLocked(false) | true; Locked=false | 0 / 0 / 0 |
| 4 | TryApplyLayout(0) | InvalidRequest; Quote InvalidRequest | 0 / 0 / 0 |
| 5 | TryApplyLayout(4) | PartialFit; Quote Fit=3 | 0 / 0 / 0 |
| 6 | TryApplyLayout(2) | Applied | 2 / 210 / 1 |
| 7 | SetLocked(true) | true | 2 / 210 / 1 |
| 8 | TryApplyLayout(2) | Locked, không phải Unchanged | 2 / 210 / 1 |

Các kết quả từ chối có bAccepted=false, bChanged=false, Before và After bằng nhau. Ở bước 8, Before/After bao gồm Locked=true; đừng so với snapshot trước bước 7 rồi kết luận lệnh Apply đã thay khóa.

Thứ tự “Ready → Locked → Quote → Unchanged” là lựa chọn công khai của fixture. Một sản phẩm khác có thể trả lý do theo thứ tự khác, nhưng cần quy định và kiểm đúng thứ tự đã chọn. Không viết test mong InvalidRequest cho bước 2 trong khi graph chủ ý kiểm Locked trước.

Không có partial commit: q=4 không tự đổi A sang ba thẻ. Nếu muốn người dùng chấp nhận phương án ba thẻ, UI gửi **yêu cầu mới q=3**, và bàn kiểm lại qua cùng lệnh.

### 8.4. PD-R4: local snapshot không phải live state, ref alias không phải clone

Khởi tạo hai bàn mặc định. Thêm `AliasLocal` kiểu BP_PlanDesk Object Reference vào local của RunCase.

Chuỗi thao tác:

1. A.TryApplyLayout(2) → A=2/210/1.
2. OldSnapshotLocal = A.GetSnapshot().
3. B.TryApplyLayout(3) → PartialFit, B vẫn 0/0/0.
4. B.TryApplyLayout(2) → B=2/170/1.
5. CopyLocal = OldSnapshotLocal.
6. Dùng Set Members in ST_DeskSnapshot để đổi **chỉ CopyLocal.Count=8**.
7. Đọc A.GetSnapshot() → vẫn 2/210/1.
8. AliasLocal = DeskARef.
9. AliasLocal.TryApplyLayout(3) → A=3/320/2.
10. In OldSnapshotLocal, CopyLocal, A hiện tại và B hiện tại.

| Bản dữ liệu ở cuối | Count / Used / Serial | Diễn giải |
|---|---|---|
| OldSnapshotLocal | 2 / 210 / 1 | Mốc đã chụp trước lần đổi cuối |
| CopyLocal | 8 / 210 / 1 | Bản cố ý làm lệch để kiểm phạm vi |
| A.GetSnapshot() | 3 / 320 / 2 | State thật của A |
| B.GetSnapshot() | 2 / 170 / 1 | State thật của B, không đổi theo A |

CopyLocal không còn là một snapshot hợp lệ theo luật hình học; Count=8 nhưng Used vẫn 210. Bài cố ý tạo bản giả này để chứng minh rằng sửa struct local không ghi vào bàn, **không** để sử dụng nó làm yêu cầu áp dụng hoặc chứng cứ state. Đánh dấu nó là `ARTIFICIAL_COPY` trong log.

Ngược lại, AliasLocal trỏ đúng A nên lệnh qua Alias thay A. Local scope giới hạn nơi biến AliasLocal được nhìn thấy, không tạo một Actor khác.

Một phép đối chiếu bổ sung: gọi EvaluateLayout trên A nhưng truyền q=2, W=250, C=80, G=10. Kết quả phải Used=170 vì hàm chỉ dùng input, không lén đọc effective geometry của A. Việc gọi trên Target A không cho hàm thuần quyền thay dữ liệu input thành member mà caller không biết.

### 8.5. PD-R5: khởi tạo rõ ràng và không reset nhầm

Khởi đầu phiên mới với cấu hình mặc định. Driver **không Initialize A** ở đầu ca; chỉ khởi tạo B.

| Bước | Thao tác trên A | Mong đợi |
|---|---|---|
| 1 | TryApplyLayout(2) trước init | NotReady; Quote NotEvaluated; Ready=false; 0/0/0 |
| 2 | InitializeDesk() | true; Ready=true; 0/0/0 |
| 3 | InitializeDesk() lần nữa | true; không thay state |
| 4 | TryApplyLayout(2) | Applied; 2/210/1 |
| 5 | InitializeDesk() lần ba | true; vẫn 2/210/1 |

B kết thúc 0/0/0. Nếu bước 5 làm A trở lại 0/0/0, InitializeDesk đang chứa một reset không đúng hợp đồng.

Đừng sửa bằng cách xóa lời gọi InitializeDesk thứ ba khỏi test. Test chính là bằng chứng về tính gọi lại của API. Nếu sản phẩm cần Reset, đặt một hàm Reset có tên riêng, quyền và tiêu chí riêng, thay vì thay nghĩa Initialize mà không cập nhật caller.

### 8.6. PD-R6: geometry lỗi khác geometry không đủ chỗ

Chạy ba phiên riêng. Chỉ thay cấu hình A trước Play trong chính dự án học tập, giữ B mặc định.

| Lượt | A: W / C / G | Initialize A | Apply q=1 | A cuối |
|---|---|---|---|---|
| R6a | 350 / 0 / 10 | false | NotReady; chưa tính Quote trong Apply | Ready=false; 0/0/0 |
| R6b | 89 / 90 / 0 | true | NoFit | Ready=true; 0/0/0 |
| R6c | 90 / 90 / 0 | true | Applied | Ready=true; 1/90/1 |

Ở R6a có thể gọi EvaluateLayout(1,350,0,10) riêng để nhận InvalidGeometry, nhưng điều đó không đổi Reason của TryApplyLayout khi bàn chưa ready: cổng NotReady vẫn đi trước.

Sau các lượt, trả cấu hình A về 350/100/10 trước khi lưu Level dành cho các ca mặc định. Không thực hiện thí nghiệm trên map công việc đang dùng và không coi việc Stop PIE là một cơ chế lưu state runtime.

### 8.7. Nhánh SerialLimit chưa phải số đo hiệu năng

Cổng SerialLimit tồn tại để từ chối lần tăng tiếp theo khi Serial=1.000.000, không nhằm đánh giá tốc độ của Blueprint. Không chạy một triệu lệnh chỉ để chụp ảnh minh họa.

Đối với bài học này, ghi trạng thái kiểm nhánh đó là NOT RUN nếu chưa tạo test harness có quyền và dữ liệu kiểm soát phù hợp. Không mở setter public cho Serial trong class sản phẩm để “test nhanh”. Nếu xây test chuyên biệt, tách nó khỏi API của đối tượng được sử dụng thật và công khai cách chuẩn bị state.

## 9. Đọc bằng chứng theo đúng lần gọi

Đối chiếu ba mốc: input caller đã truyền, output của chính lời gọi và state do đúng instance sở hữu. Quote FitsAll chưa chứng minh Apply; Count mới chưa chứng minh đúng yêu cầu đã gây ra nó.

Trong PIE/SIE chọn đúng Debug Object, đặt breakpoint sau Capture BeforeLocal, sau gán QuoteLocal và trước Return Applied. Watch phản ánh lần node đã đánh giá, không phải dữ liệu mới của một nhánh chưa chạy. [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6)

Helper log chỉ đọc record được truyền vào. Nếu in Reason của B cùng snapshot tự query từ A, sửa helper/Target, không biến state thành global để che log sai. Dùng lại ResultLocal giữa các bước hợp lệ khi bước trước đã được ghi nhận với StepId.



## 10. Nghiệm thu và bàn giao sản phẩm nhỏ

### 10.1. Mười điều kiện chấp nhận

| Mã | Given — mốc và đầu vào | When — thao tác cần kiểm | Then — điều kiện đạt và bằng chứng |
|---|---|---|---|
| PD-01 | Có đủ class, struct, enum và hai ref khác nhau | Compile, đọc chữ ký và call site | Kiểu/đơn vị/access đúng bảng 6.1; lưu ảnh pin và Target, không dùng auto-conversion để che sai schema |
| PD-02 | A/B khởi tạo mới và giữ 0/0/0 | Chạy đủ P01–P10 của PD-R2, lưu Quote từng lần | Cả hai bàn không đổi; graph EvaluateLayout không ghi member, Print hay world; lưu input, output và snapshot trước/sau |
| PD-03 | q=2, C=90, G=10; W lần lượt 189/190 | So P05 và P06 độc lập | 189 trả PartialFit/1/90/99; 190 trả FitsAll/2/190/0, không làm tròn thiếu chỗ lên |
| PD-04 | A đã ready/mở khóa, đang 0/0/0 | PD-R3 bước 5 yêu cầu q=4 | false/false/PartialFit, Before=After=0/0/0; Quote Fit=3 không trở thành một partial commit |
| PD-05 | Hai bàn khác ref, đúng baseline PD-R1 | Apply q=2 rồi q=3 trên A | A lần lượt 2/210/1 rồi 3/320/2, B vẫn 0/0/0; log có DeskId và StepId của từng lời gọi |
| PD-06 | A đang 3/320/2 sau PD-R1 | Apply q=3 lần nữa | true/false/Unchanged và Serial vẫn 2; Before/After khớp, không đếm số lần gọi thành số lần commit |
| PD-07 | PD-R3 đã khóa hoặc PD-R5 chưa init | Gửi các yêu cầu đã chỉ định của mỗi ca | Locked/NotReady đi trước Quote; NotEvaluated được giữ và state không đổi; lưu cả Ready/Locked chứ không chỉ ba số |
| PD-08 | PD-R4 đã chụp OldSnapshotLocal | Sửa CopyLocal rồi gọi qua AliasLocal | Old=2/210/1, Copy=8/210/1 gắn ARTIFICIAL_COPY, A=3/320/2 và B=2/170/1; chứng minh value copy khác object alias |
| PD-09 | A đã Applied trong PD-R5 | Gọi InitializeDesk lần ba | true nhưng giữ 2/210/1; không nhận một reset ngầm làm kết quả đúng |
| PD-10 | Ba phiên R6a/R6b/R6c có cấu hình riêng | Init rồi Apply q=1 theo từng phiên | Lần lượt NotReady, NoFit, Applied với snapshot đúng bảng 8.6; lưu cấu hình thực và không cộng dồn các phiên |

**Cổng chốt bàn giao:** Chỉ ghi PASS cho từng hàng khi có quan sát cùng instance, input và mốc tương ứng. Compile/ref precheck không đạt thì ghi BLOCKED, dừng ca phụ thuộc và giữ lỗi. Có output khác kỳ vọng thì ghi FAIL, lưu cả hai phía rồi khoanh đường sai; chưa chạy vẫn NOT RUN, không thay observed bằng bảng suy luận. Nhánh SerialLimit chưa có harness phù hợp vẫn NOT RUN theo 8.7; không suy nó đã đạt từ PD-01–10.

### 10.2. Một phiếu bàn giao trung thực

Mẫu dưới đây đã điền **dữ kiện thiết kế** và kết quả mong đợi. Các trường observed để null vì tài liệu không thực thi Unreal.

```json
{
  "fixture": "PlanDeskLab",
  "contract": "single-row-replacement-v1",
  "units": "integer-centimeters",
  "baseline": {"A":{"strip":350,"card":100,"gap":10},"B":{"strip":250,"card":80,"gap":10}},
  "assets": ["/Game/PlanDeskLab/BP_PlanDesk","/Game/PlanDeskLab/BP_PlanDeskDriver","/Game/PlanDeskLab/L_PlanDeskLab"],
  "expected": {
    "R1": {"A":[3,320,2],"B":[0,0,0]},
    "R3": {"A":[2,210,1],"A_locked":true,"B":[0,0,0]},
    "R4": {"A":[3,320,2],"B":[2,170,1],"oldA":[2,210,1],"artificialCopy":[8,210,1]},
    "R5": {"A":[2,210,1],"B":[0,0,0],"A_ready":true},
    "R6a": {"A_ready":false,"A":[0,0,0],"B":[0,0,0]},
    "R6b": {"A_ready":true,"A":[0,0,0],"B":[0,0,0]},
    "R6c": {"A_ready":true,"A":[1,90,1],"B":[0,0,0]},
    "R2": {
      "A": [0,0,0],
      "B": [0,0,0],
      "P05": ["PartialFit",1,90,99],
      "P06": ["FitsAll",2,190,0],
      "allTenQuotes": "compare-with-table-8.2"
    }
  },
  "observed": null,
  "compileStatus": "NOT RUN",
  "caseStatus": {
    "R1": "NOT RUN",
    "R2": "NOT RUN",
    "R3": "NOT RUN",
    "R4": "NOT RUN",
    "R5": "NOT RUN",
    "R6a": "NOT RUN",
    "R6b": "NOT RUN",
    "R6c": "NOT RUN"
  },
  "serialLimitTest": "NOT RUN",
  "packagedBuildTest": "NOT RUN",
  "types": [
    "/Game/PlanDeskLab/Types/E_LayoutFit",
    "/Game/PlanDeskLab/Types/E_PDCase",
    "/Game/PlanDeskLab/Types/ST_LayoutQuote",
    "/Game/PlanDeskLab/Types/ST_DeskSnapshot",
    "/Game/PlanDeskLab/Types/ST_ApplyResult"
  ],
  "instances": {
    "Desk_A": {"class":"BP_PlanDesk","role":"primary"},
    "Desk_B": {"class":"BP_PlanDesk","role":"control"},
    "driver": {"class":"BP_PlanDeskDriver","DeskARef":"Desk_A","DeskBRef":"Desk_B"}
  },
  "engineVersionObserved": null,
  "observedArtifacts": null,
  "handoffStatus": "NOT RUN"
}
```

Bổ sung phiên bản engine, đường dẫn Level thực tế, instance đã gán, ảnh call site và log sau khi chạy. Không ghi “PASS toàn bộ” nếu chỉ đọc graph. Bài bàn giao được về mặt thiết kế khi dữ kiện và cách kiểm đủ rõ, nhưng xác nhận runtime là việc khác.

### 10.3. Vì sao chọn các ranh giới này?

1. **Pure tính từ số liệu, command đọc state của đúng instance.** Caller dễ kiểm phép tính bằng một bảng số mà không dựng UI hoặc gọi lệnh ghi.
2. **Count và Used được bàn giữ, QuoteLocal không giữ xuyên lời gọi.** Mốc hiện tại và giấy nháp không tranh quyền làm nguồn sự thật.
3. **Chính sách cả yêu cầu hoặc không đổi.** UI không được tự suy rằng PartialFit nghĩa là bàn đã chấp nhận một phần.
4. **Snapshot chỉ có giá trị scalar.** Caller có thể giữ dữ liệu trước lệnh mà không nhận một đường gọi ngầm tới object.
5. **Khởi tạo tường minh, cấu hình được latch một lần.** Bảng thử không phụ thuộc thứ tự BeginPlay của hai Actor và không đổi geometry giữa hai bước mà không công khai.

Các lựa chọn này tối ưu cho việc học hợp đồng hàm, không khẳng định mọi dự án phải có năm hàm hoặc ba struct như vậy. Nếu nhu cầu chỉ cần một phép tính một output, đừng mang nguyên bộ fixture sang.

## 11. Chọn nơi đặt hàm khi thiết kế lớn lên

Giữ EvaluateLayout trong bàn giúp thấy caller và owner ở bài đầu. Khi nhiều class cần cùng utility không phụ thuộc object, có thể chuyển phép tính sang Function Library. Không vì vậy mà chuyển state của mọi bàn thành global. [Blueprint Function Libraries](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-function-libraries-in-unreal-engine?application_version=5.6)

Tách theo trách nhiệm, không theo số node. Một hàm nhiều cờ bOnlyPreview/bIgnoreLock/bResetBefore che quá nhiều tổ hợp; query và command riêng dễ kiểm hơn.

Công việc hẹn sau cần owner, request identity và cleanup, không dùng local đã trả về làm trạng thái dài hạn. [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6) là cơ chế riêng khi mở rộng; bài hiện tại không có timer, callback hay cam kết rollback.



## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả cần kiểm | Cách sửa và bằng chứng |
|---|---|---|
| Chỉ xem trước mà Count đổi | Phép tính đang ghi state hoặc caller gọi nhầm command; UI có thể thay gameplay khi chỉ đọc | Loại đường ghi khỏi EvaluateLayout; chạy R2 và so snapshot cả hai bàn |
| Quote q=4 làm bàn có ba thẻ | Caller coi PartialFit là lệnh đã nhận; bỏ qua chính sách cả yêu cầu | Chỉ TryApply được ghi; R3 bước 5 phải giữ 0/0/0 |
| Log “trước” giống “sau” dù lệnh có đổi | Cùng getter được đọc lại sau lệnh; không có mốc trước thật | Gán BeforeLocal trước command, in chính local đó |
| Hai bàn đổi cùng nhau | ARef/BRef trùng hoặc call site dùng Target sai; thay một bàn lại làm mất đối chứng và kết luận nhầm cả hai độc lập | Chặn A==B, in DeskId và chọn đúng Debug Object |
| Kết quả geometry B lại ra số của A | EvaluateLayout đang đọc member ngầm thay vì pin input | Kiểm đủ bốn pin, thử q=2/W250/C80/G10 trên Target A phải Used=170 |
| Ca lỗi trả Used của lần thành công trước | Result/Quote được giữ như member hoặc chưa gán đủ output nhánh lỗi | Khởi tạo local đầy đủ ở entry, trả explicit zero cùng Status lỗi |
| P05 cho Fit=2 | Làm tròn gần nhất hoặc đổi loại toán mà không đối chiếu; caller có thể công nhận hai thẻ trên thanh thiếu 1 cm | Giữ phép tính Integer dương, đối chiếu 189 và 190 cm |
| Thanh không có thẻ lại có Used âm | Áp công thức n>0 cho n=0 | Nhánh Fit=0 trả Used=0 trước phép nhân khoảng hở |
| Serial tăng khi bị Locked | Cập nhật được đặt trước cổng hoặc tăng để đếm lời gọi | Serial chỉ tăng sau FitsAll và khác state; R3 bước 8 giữ Serial=1 |
| Initialize gọi lại xóa bố trí | Init bị dùng như Reset mà caller không được báo | Guard bReady trước đường ghi; R5 bước 5 giữ 2/210/1 |
| Sửa local ref làm bàn thật đổi | Nhầm sao chép địa chỉ với clone object | Phân biệt value snapshot và Object Reference; đối chiếu R4 |
| Sửa struct local không đổi bàn | Đây là hành vi chủ ý, nhưng caller tưởng output là setter | Gửi ý định qua TryApply; không mở writable state để che nhầm lẫn |
| Lệnh bị Locked nhưng UI báo “không cần đổi” | Caller chỉ đọc bChanged=false, bỏ Reason/bAccepted | Phân biệt false/false với true/false theo hợp đồng |
| Có pin kết quả nhưng nhánh chưa chạy | Dùng output của một node impure khác hoặc giá trị debug cũ | Lưu output ngay sau exec của đúng lời gọi; gắn StepId |
| Thêm Delay vào function không hợp lệ | Đang cố biến contract đồng bộ thành chờ mà không đổi API | Giữ command tức thời; thiết kế request/result riêng nếu cần chờ |
| Hàm dài bị tách thành nhiều hàm đọc global scratch | Chỉ giảm diện tích graph, không giảm phụ thuộc; caller khác có thể ghi đè giấy nháp và làm kết quả phụ thuộc thứ tự gọi | Truyền dữ liệu cần thiết bằng input, dùng local tại nơi làm việc |
| Biến input đổi tên nhưng caller còn lỗi pin | Chữ ký và call site chưa đồng bộ; caller có thể truyền sai miền dữ liệu hoặc Blueprint chưa Compile được | Compile, đọc warning, nối lại pin đúng kiểu rồi mới chạy ca |
| CopyLocal với Count=8 được dùng như state thật | Một bản ghi scalar vẫn có thể bị caller làm mất bất biến | Gắn nhãn artificial, không nhận snapshot tùy ý như lệnh ghi |

Không biến bảng này thành thao tác sửa tự động trên dự án thật. Khoanh lỗi bằng một ca nhỏ, giữ baseline và chỉ sửa đường gây ra sai lệch đã xác nhận.

## 13. Bài thực hành

Mỗi bài có dữ kiện riêng, không dùng state cuối của PlanDeskLab. Dự đoán trước rồi mới mở đáp án.

### Bài 1: chữ ký và quyền ghi

Một bảng có chiều ngang W, thẻ ngang C, khoảng giữa thẻ G. Designer muốn xem trước q thẻ mà chưa đổi bố trí.

Đề xuất chữ ký tính và chữ ký áp dụng, nêu kiểu/đơn vị/output, ba dữ liệu local và hai member. Chỉ ra một thao tác không được đặt trong Pure function. Không chỉ trả lời “tách hai hàm”: caller truyền và đọc gì?

### Bài 2: làm tròn và không nhận một phần

Bàn ready, không khóa, W=275, C=80, G=10 cm; state hiện tại Count=2, Used=170, Serial=7. Miền đầu vào và chính sách giống PlanDesk.

Thực hiện liên tiếp: xem trước q=4; TryApplyLayout(4); TryApplyLayout(3). Tính Capacity, Quote, bAccepted/bChanged và state sau từng bước. Không tự nhận ba thẻ ở bước áp dụng q=4.

### Bài 3: local value và object alias

A có geometry 350/100/10, ready/mở khóa, state 1/100/4. B có geometry 250/80/10, ready/mở khóa, state 2/170/2.

```text
Saved = A.GetSnapshot()
Edited = Saved
Edited.Count = 99
Alias = A
Result = Alias.TryApplyLayout(2)
```

Saved, Edited, A và B cuối cùng là gì? Vì sao Alias local vẫn đổi A? Edited có phải snapshot hợp lệ để bàn nhận làm state không?

### Bài 4: trả đủ output trên nhánh lỗi

EvaluateLayout viết sai, giữ Quote như member, khi lỗi chỉ sửa Status.

Lần 1: q=2, W=350, C=100, G=10. Lần 2: q=2, W=350, C=0, G=10.

Nêu kết quả đúng, kết quả sai có thể quan sát và cách sửa mà không bắt caller xóa output trước mỗi lần gọi.

### Bài 5: hai cờ và lý do

Bàn ready, geometry 350/100/10, Count=2, Used=210, Serial=1, Locked=true. Thực hiện: Apply(2); SetLocked(false); Apply(2); Apply(3).

Ghi ba bộ bAccepted/bChanged/Reason của lệnh Apply và state cuối. Hai bước cùng không đổi bố trí khác nhau thế nào?

### Bài 6: sửa một hàm nhiều trách nhiệm

Một người đề xuất Pure function QuoteAndPaint: nhận q và DeskRef, đọc cấu hình bàn, tăng PreviewCount, đổi text, tự áp dụng nếu vừa, Delay chờ đèn tắt rồi trả true.

Tách thiết kế thành phép tính, command và trình bày/công việc hẹn. Nêu input/output và nơi giữ dữ liệu tạm/dài hạn. Vì sao truyền DeskRef không bật Pass-by-Reference vẫn có thể đổi object?

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** EvaluateLayout(q:Integer,W:Integer cm,C:Integer cm,G:Integer cm) trả Quote có Status/Fit/Used/Spare. TryApplyLayout(q:Integer) gọi trên đúng bàn, trả Accepted/Changed/Reason/Before/After. QuoteLocal, BeforeLocal, CapacityLocal là giấy nháp; CommittedCount và CommitSerial cần còn qua lời gọi. Tăng Count hoặc đổi text là tác dụng phụ, không thuộc hàm tính Pure. Kết quả nhiều field phải có ý nghĩa nhất quán, không chỉ một Success.

**Bài 2.** Capacity=floor(285/90)=3. q=4 cho PartialFit, Fit=3, Used=260, Spare=15. Xem trước giữ 2/170/7; Apply(4) trả false/false/PartialFit và giữ nguyên. Apply(3) trả true/true/Applied, state 3/260/8. Đây là thay toàn bộ bố trí, không cộng ba vào hai thẻ cũ. Khoảng 15 cm không đủ cho thẻ thứ tư cùng khoảng hở.

**Bài 3.** Saved=1/100/4; Edited=99/100/4 là bản cố ý làm hỏng bất biến. A đổi thành 2/210/5, B vẫn 2/170/2. Alias trỏ đúng A; local scope không clone Actor. Edited không phải lệnh hay state được bàn công nhận. API nhận ý định q rồi kiểm bằng cấu hình/state của owner, không nhận snapshot tùy ý làm nguồn ghi.

**Bài 4.** Lần 1 FitsAll, Requested=2, Fit=2, Used=210, Spare=140. Lần 2 InvalidGeometry, Requested=2 và ba số kết quả bằng 0. Graph sai có thể còn 2/210/140 với Status lỗi. Khởi tạo QuoteLocal đầy đủ ở entry và Return dữ liệu xác định trên mọi nhánh; không dùng “last result” member ngầm. Return không tự bảo đảm mọi field đã được gán đúng.

**Bài 5.** Apply đầu trả false/false/Locked, Quote NotEvaluated, giữ 2/210/1. Sau mở khóa, Apply(2) trả true/false/Unchanged, vẫn 2/210/1. Apply(3) trả true/true/Applied, cuối 3/320/2. Locked là từ chối, Unchanged là chấp nhận ý định đã được đáp ứng; bChanged=false không thay bAccepted hoặc Reason.

**Bài 6.** EvaluateLayout nhận dữ kiện và trả Quote, không ghi qua DeskRef. TryApplyLayout trên bàn kiểm cổng và sở hữu state. Phần trình bày nhận snapshot đã chấp nhận để đổi text/đèn. Công việc hẹn cần owner/identity/lifetime riêng; không dùng Delay trong function trả ngay. Trung gian là local, bố trí và tác vụ dài hạn cần state có trách nhiệm. Sao chép Object Reference không tạo object mới, nên gọi setter qua ref vẫn đổi cùng bàn.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao truyền W/C/G rõ ràng dễ kiểm hơn đọc “bảng đang được chọn”?
2. Khi nào chọn local, khi nào member? Local ref có bảo đảm không đổi object không?
3. GetSnapshot Pure có tự giữ mốc trước command không?
4. Struct scalar trả về khác Object Reference về quyền tác động thế nào?
5. Vì sao Quote PartialFit=3 không cho Apply(q=4) quyền ghi Count=3?
6. Public/Private/Is Valid có tự chứng minh đúng Target và quyền mạng không?
7. Khi nào dùng Function Library, và vì sao state của bàn không nên thành global?
8. Vì sao Boolean trả ngay không chứng minh công việc có Delay đã hoàn tất?

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

1. Caller kiểm từng input mà không đổi selection/state ngoài; phép tính không có dependency ngầm.
2. Local phục vụ lần gọi; member giữ dữ liệu qua các lần gọi của đúng instance. Local ref vẫn có thể trỏ và thay object thật.
3. Không. Gán kết quả vào BeforeLocal trước command rồi dùng bản đã gán, không đọc getter lại ở phần log sau.
4. Snapshot của fixture là dữ liệu giá trị; sửa bản riêng không ghi bàn. Ref giữ địa chỉ object để caller tiếp tục gọi API của cùng object.
5. Quote chỉ mô tả sức chứa. Chính sách command là đủ toàn bộ hoặc không đổi; muốn ba thẻ phải gửi yêu cầu mới q=3 qua cổng.
6. Không. Chúng hỗ trợ giới hạn đường gọi/ghi và kiểm tính dùng được của ref; không thay readiness, identity hoặc authority của thiết kế mạng.
7. Utility không cần state instance và dùng ở nhiều class phù hợp thư viện. State vẫn cần owner; global làm hai bàn mất độc lập.
8. Phần tương lai chưa xong ở thời điểm trả. Cần request/result đến sau có định danh và lifetime; không kéo dài nghĩa của true đồng bộ.

</details>

## 15. Checklist nghiệm thu và hướng dùng lại

- [ ] Chữ ký nêu rõ kiểu, đơn vị, miền hợp lệ và ý nghĩa output.
- [ ] Quote xem trước khác ApplyResult của command.
- [ ] EvaluateLayout không đọc member ngầm hoặc cập nhật thế giới.
- [ ] Mọi nhánh lỗi gán output xác định, không giữ số của lần trước.
- [ ] Validation đi trước phép toán; mẫu số dương và Fit=0 xử lý riêng.
- [ ] BeforeLocal được chụp trước command; helper chỉ in input đã nhận.
- [ ] State bố trí chỉ có đường ghi theo hợp đồng.
- [ ] R1 chứng minh Applied/Unchanged và B đối chứng không đổi.
- [ ] P05/P06 phân biệt sát ngưỡng 189/190 cm.
- [ ] R3 không commit PartialFit; Locked/NotReady trả đúng thứ tự.
- [ ] R4 phân biệt snapshot value với object alias và đánh dấu bản giả.
- [ ] R5 chứng minh Initialize gọi lại không reset.
- [ ] Từng ca có input, StepId, Target, kỳ vọng và quan sát riêng.
- [ ] Chưa chạy vẫn ghi NOT RUN, không suy đã đóng gói hoặc đo hiệu năng.
- [ ] Mở rộng bất đồng bộ/callback/mạng phải xem lại hợp đồng và lifetime.

Một hàm đáng dùng lại không chỉ là cụm node được đặt tên. Nó cho caller biết điều gì được tính, điều gì có thể đổi và nên tin dữ liệu nào ở thời điểm nào. Với PlanDesk: phép tính trả một phương án; đúng bàn mới có quyền công nhận bố trí.

## Tài liệu tham khảo

PlanDeskLab, Reason, các luật và ca kiểm là thiết kế của bài, không phải API mặc định. Các trang UE 5.6 là nền; hai API khác phiên bản có caveat, cần đọc tooltip trong Editor đang dùng.

- [Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): chữ ký, access và tham số.
- [Blueprint Best Practices — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): local/class, latent boundary.
- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu, default và thuộc tính.
- [Struct Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): Make, Break, Set Members.
- [Nodes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6): exec/data pin và node.
- [Function Calls — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/function-calls-in-unreal-engine?application_version=5.6): Self và Target khác.
- [Blueprint Debugging Example — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): Debug Object, breakpoint, Watch.
- [Is Valid — API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): trang đối chiếu phục vụ ở UE 5.9, không thay readiness/identity.
- [UKismetMathLibrary — API 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UKismetMathLibrary?application_version=5.8): Divide_IntInt; phần mô tả xác minh qua kết quả tìm kiếm primary khi trang API mở trực tiếp chỉ trả vỏ. API 5.6 không mở được trong lần tra cứu, cần kiểm tooltip phiên bản dự án.
