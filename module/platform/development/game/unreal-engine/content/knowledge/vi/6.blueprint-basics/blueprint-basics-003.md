# Xử lý điều kiện, vòng lặp và điều kiện dừng rõ ràng

> **Trọng tâm bài học:** Biến một yêu cầu xử lý nhiều phần tử thành các nhánh có điều kiện vào, điều kiện tiếp tục và lý do kết thúc nhìn thấy được. **Nguyên tắc cốt lõi:** Chốt hợp đồng trước, giới hạn công việc rồi ghi kết quả ở đúng đường hoàn tất; một pin `Completed` không tự xác nhận yêu cầu nghiệp vụ đã thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặt một kiểm tra vào đúng nhánh thực thi thay vì chỉ nối biểu thức Boolean vào graph.
2. Chọn giữa xử lý một quyết định, duyệt một tập hữu hạn và công việc phải tiếp tục ở thời điểm khác.
3. Xây một vòng `For Each Loop with Break` có thứ tự kiểm tra và lý do dừng rõ ràng.
4. Phân biệt phần tử đã duyệt, phần tử bỏ qua, kết quả ứng viên và đầu ra được phép công bố.
5. Dự đoán rồi đối chiếu các ca rỗng, một phần tử, đạt giới hạn, dữ liệu sai và dừng sớm.
6. Dùng dữ kiện của đúng instance để phát hiện lỗi lệch chỉ số, nhánh không thể tới và trạng thái sót từ lượt trước.

## 1. Bối cảnh và phạm vi: quyết định hữu hạn trong một lần gọi

Blueprint có thể diễn đạt luật bằng các node trực quan, nhưng số dây ít không bảo đảm luật rõ. Một graph có thể kết thúc mà không tạo đầu ra, hoặc tạo được ba phần tử trước khi phát hiện một phần tử sai. Hai trường hợp ấy cần hai kết luận khác nhau.

Bài dùng một bàn thử thuần dữ liệu tên **ExhibitBatch**. Nhân viên của một khu trưng bày ảo cần lập danh sách tối đa vài nhãn để xem trước. Mỗi dòng dữ liệu có mã, cờ cho phép và điểm minh họa. Việc chọn nhãn không ghi tiền, không trao vật phẩm thật, không tải tài nguyên và không làm thay đổi thế giới ngoài bàn thử.

Mốc hướng dẫn là Unreal Engine 5.6, Blueprint Actor và các node điều khiển chuẩn. Một số trang node Array chính thức được xuất bản ở phiên bản mới hơn; hãy đối chiếu tooltip và pin trong engine đang dùng. Không thay một node chuẩn bằng macro cùng tên lấy từ dự án khác mà không đọc hợp đồng của nó.

Các giới hạn cố ý của fixture:

- Một lời gọi phân tích là đồng bộ và không chứa `Delay`, chờ tải hay callback.
- Mảng có tối đa **8 dòng**; giới hạn nhận là số nguyên từ **1 đến 4**.
- Dòng dữ liệu chỉ chứa `Name`, `Boolean` và `Integer`, không có Actor reference.
- Không sửa mảng nguồn, không thêm hoặc xóa phần tử trong lúc duyệt.
- Không dùng Tick để gọi lại phép phân tích.
- Mỗi ca độc lập bắt đầu từ dữ liệu và bộ đếm được khởi tạo mới.

Đây là một thiết kế học tập, không phải ngân sách hiệu năng chung của Unreal. Các bảng dưới là **kết quả suy ra từ hợp đồng**, chưa phải số đo hay bằng chứng đã chạy Editor. Khi thực hành, lưu kết quả quan sát riêng; chưa chạy thì ghi `NOT RUN`.

## 2. Điều kiện chỉ có tác dụng ở nơi luồng thực thi đi qua

Một điều kiện phải trả lời một câu hỏi cụ thể: “Có được đọc phần tử này không?”, “Có nhận dòng này không?” hay “Đã đủ số nhãn chưa?”. Không gộp các câu hỏi khác phạm vi vào một biểu thức dài rồi hy vọng thứ tự đánh giá sẽ bảo vệ thao tác phía sau.

`Branch` chọn đường thực thi theo Boolean tại thời điểm nhận exec. Dây dữ liệu cung cấp giá trị; nó không thay dây exec để sắp xếp lệnh ghi. Trong graph kiểm tra nhãn, hãy đọc từ điểm vào tới từng đường ra và gọi tên điều kiện của mỗi lần rẽ.

Ví dụ cần đọc phần tử theo chỉ số:

```text
Yêu cầu đọc Rows[Index]
  → kiểm Index hợp lệ đối với Rows
      False → trả lỗi chỉ số; không đọc Rows[Index]
      True  → Get Rows[Index] → xử lý dữ liệu
```

Không đặt một `Get` có thể sai chỉ số phía trước rồi ghép “Index hợp lệ AND giá trị vừa đọc đạt luật”. Kiểm tra thứ hai không hoàn tác được việc đọc sai đã xảy ra. Tương tự, với object reference ở bài khác, phải có cổng thực thi hợp lệ trước khi gọi hành vi trên đối tượng; không dùng một biểu thức Boolean phức tạp làm lời hứa về short-circuit.

### 2.1. Bỏ qua khác với từ chối toàn bộ lượt

Trong ExhibitBatch:

- Dòng bị tắt là một dữ kiện hợp lệ để **bỏ qua**.
- Dòng đang bật nhưng thiếu mã là lỗi làm **dừng**.
- Đã nhận đủ số nhãn là **dừng theo giới hạn**, không phải lỗi.
- Không có dòng nào là đầu vào hợp lệ nhưng **không có sản phẩm để công bố**.

Bốn đường này đều có thể đi tới phần tạo báo cáo, nhưng không được tô cùng một màu “thành công”.

### 2.2. Kiểm tra theo thứ tự là một phần của luật

Giả sử một dòng có `bEnabled=false`, `RowID=None`, `Score=-7`. Hợp đồng của bài quy định dòng bị tắt không cần mã hoặc điểm hợp lệ. Vì vậy, kiểm tra `bEnabled` phải đứng trước kiểm tra mã và điểm.

Nếu kiểm `Score` trước, graph sẽ từ chối một dòng mà hợp đồng cho phép bỏ qua. Đổi vị trí node trong trường hợp này là đổi nghiệp vụ, không chỉ làm đẹp bố cục.

## 3. Chọn cơ chế lặp theo câu hỏi và điểm dừng

Không phải mọi việc “làm nhiều lần” đều nên biểu diễn bằng cùng một loop.

| Câu hỏi của tính năng | Cách tiếp cận phù hợp | Phần phải viết rõ |
|---|---|---|
| Một yêu cầu có được chấp nhận không? | Các nhánh kiểm tra hữu hạn | Mỗi nhánh từ chối trả lý do nào |
| Cần thao tác theo một khoảng số đã chốt | `ForLoop` hoặc biến thể có Break | Mốc đầu, mốc cuối và chỉ số thực sự cần dùng |
| Cần thăm từng dòng trong mảng | `For Each Loop` hoặc biến thể có Break | Có bỏ qua, dừng sớm hoặc sửa nguồn không |
| Cần chờ một sự kiện xuất hiện trong tương lai | Sự kiện hoặc giao thức công việc nhiều bước | Ai sở hữu trạng thái chờ và cách hủy |
| Cần chia việc lớn thành các lượt nhỏ | Bộ xử lý có con trỏ tiến độ và ngân sách riêng | Mỗi lượt xử lý bao nhiêu, tiếp tục và kết thúc thế nào |

Fixture chọn `For Each Loop with Break` vì dữ liệu là một mảng và có ba cách dừng: hết tập, đủ chỉ tiêu hoặc gặp lỗi. Mỗi body chỉ làm vài phép đọc, so sánh và cập nhật dữ liệu cục bộ.

`WhileLoop` chỉ hợp lý khi điều kiện tiếp tục và bước tiến đã được chứng minh. Không dùng một vòng “trong khi chưa sẵn sàng” để chờ asset tải hoặc đợi người chơi nhấn nút. Đổi biến ở một sự kiện tương lai không phải bằng chứng rằng vòng đang chạy sẽ nhường cho sự kiện ấy. Không thử gây treo Editor để học giới hạn của engine.

### 3.1. Ba câu trước khi cho phép một vòng chạy

1. **Tập công việc hữu hạn ở đâu?** Trong bài, `RowsSnapshot` có tối đa 8 dòng.
2. **Mỗi lượt tiến như thế nào?** Node loop chuyển sang dòng tiếp theo; body không đổi cấu trúc mảng.
3. **Điểm nào ra khỏi vòng?** Đạt chỉ tiêu hoặc lỗi gọi Break; hết mảng đi qua Completed.

Nếu chưa trả lời được một câu, đừng thêm watchdog rồi coi là đã sửa. Ngưỡng phát hiện script chạy quá lâu là một hàng bảo vệ của engine, không thay ngân sách và luật dừng của tính năng.

### 3.2. Không suy ra kết quả từ tên pin

`Completed` là nơi tiếp tục sau vòng trong graph này, kể cả đường kết thúc sớm của macro loop chuẩn. Đó không phải biến `FoundAll`, `ValidBatch` hay `Published`. Mẫu Epic dùng vòng có Break cũng giữ một cờ điều kiện riêng thay vì coi việc tới cuối graph là đạt mục tiêu.

Khi engine hoặc macro trong dự án khác với mốc bài, kiểm tra graph/tooltip của node và chạy ca Break nhỏ trước. Nếu đường Completed không khớp bàn thử, giữ kết quả `BLOCKED`; không nối thêm một lần “hoàn tất” thủ công dễ gây công bố hai lần.

## 4. Sản phẩm mẫu: hợp đồng dữ liệu ExhibitBatch

Tạo thư mục nội dung thử riêng `/Game/ExhibitBatch`. Không cần asset ngoài. Dùng các giá trị dưới làm một bộ đề có thể đối chiếu, không đặt trực tiếp lên dữ liệu của tính năng đang dùng.

### 4.1. Struct dòng vào

Tạo Blueprint Structure `ST_ExhibitBatchRow`:

| Field | Kiểu | Nghĩa trong fixture |
|---|---|---|
| `RowID` | Name | Mã dòng để đọc trace; dòng đang bật không được là `None` |
| `bEnabled` | Boolean | Dòng có được xét để nhận hay không |
| `Score` | Integer | Điểm minh họa, hợp lệ trong đoạn 0 đến 9 khi dòng đang bật |

Tạo User Defined Enum `E_ExhibitBatchReason` gồm:

```text
NotStarted
Scanning
InvalidRequest
EmptyInput
Exhausted
QuotaReached
InvalidEntry
```

Đây là tên do bài đặt, không phải enum hệ thống. `Scanning` là trạng thái tạm trong phép phân tích; nó không được rò ra như kết quả cuối.

Các dòng trùng `RowID` không bị loại trong phiên bản này. Danh tính của một vị trí trong batch là **chỉ số trong snapshot**. Nếu tính năng thật yêu cầu mã duy nhất, đó là một luật mới cần cổng kiểm tra và ca thử riêng; không ngầm thêm luật vào giữa vòng.

### 4.2. Luật yêu cầu và thứ tự ưu tiên

Đầu vào `AnalyzeBatch` gồm `Rows` và `MaxAccepted`.

1. Nếu `MaxAccepted < 1` hoặc `MaxAccepted > 4`, trả `InvalidRequest/BadLimit`.
2. Nếu số dòng lớn hơn 8, trả `InvalidRequest/TooManyRows`.
3. Nếu số dòng bằng 0, trả `EmptyInput`.
4. Các trường hợp còn lại mới bắt đầu duyệt.

Nếu một yêu cầu vừa sai limit vừa quá dài, `BadLimit` thắng vì được kiểm trước. Nếu mảng rỗng nhưng limit bằng 0, kết quả vẫn là `InvalidRequest`, không phải `EmptyInput`.

### 4.3. Luật mỗi dòng trong vòng

Ở đầu body, tăng `VisitedCount` và ghi `LastVisitedIndex`.

- Nếu dòng bị tắt: tăng `DisabledCount`, không kiểm mã/điểm, không nhận, đi tới lượt kế tiếp.
- Nếu đang bật và `RowID=None`: ghi `InvalidEntry/MissingID`, ghi `StopIndex`, gọi Break.
- Nếu đang bật và `Score` ngoài 0–9: ghi `InvalidEntry/BadScore`, ghi `StopIndex`, gọi Break.
- Nếu đang bật và hợp lệ: thêm chỉ số vào tập ứng viên, cộng điểm, tăng số nhận.
- Ngay sau khi nhận, nếu đã đủ `MaxAccepted`: ghi `QuotaReached`, ghi `StopIndex`, gọi Break.
- Nếu không gặp nhánh dừng và hết mảng: đổi `Scanning` thành `Exhausted` tại Completed.

**Ưu tiên ở biên cuối:** Khi nhận dòng cuối đồng thời đạt chỉ tiêu, lý do vẫn là `QuotaReached`. Không đổi nó thành `Exhausted` chỉ vì `LastVisitedIndex` trùng Last Index.

### 4.4. Đầu ra được công bố là một quyết định riêng

Tạo `ST_ExhibitBatchReport`:

| Field | Kiểu | Giá trị khởi tạo mỗi lời gọi |
|---|---|---|
| `Reason` | E_ExhibitBatchReason | NotStarted |
| `ErrorCode` | Name | None |
| `VisitedCount` | Integer | 0 |
| `DisabledCount` | Integer | 0 |
| `AcceptedCount` | Integer | 0 |
| `LastVisitedIndex` | Integer | -1 |
| `StopIndex` | Integer | -1 |
| `CandidateIndices` | Integer Array | Rỗng |
| `CandidateScore` | Integer | 0 |
| `bVisitedInputValid` | Boolean | false, được tính ở cuối |
| `bPublishable` | Boolean | false, được tính ở cuối |
| `PublishedIndices` | Integer Array | Rỗng |
| `PublishedScore` | Integer | 0 |
| `LoopCompletedHits` | Integer | 0 |
| `FinalizeHits` | Integer | 0 |

Quy tắc cuối:

- `bVisitedInputValid=true` cho `EmptyInput`, `Exhausted`, `QuotaReached`.
- `bPublishable=true` chỉ khi lý do là `Exhausted` hoặc `QuotaReached` **và** `AcceptedCount > 0`.
- Chỉ khi publishable, sao chép `CandidateIndices` và `CandidateScore` sang hai field Published.
- Nếu gặp `InvalidEntry` sau khi đã nhận vài dòng, giữ số ứng viên để chẩn đoán nhưng Published vẫn rỗng và bằng 0.

Tên `bVisitedInputValid` cố ý nhấn mạnh **phần thực sự được xét**. Vòng dừng theo chỉ tiêu không kiểm các dòng ở phía sau. Kết quả hợp lệ của prefix không chứng nhận toàn mảng đều sạch.

Điểm bằng 0 vẫn có thể tạo một nhãn hợp lệ. Không dùng `CandidateScore > 0` thay cho `AcceptedCount > 0`.

## 5. Sơ đồ quyết định trước khi dựng node

Sơ đồ mô tả hợp đồng của bài, không phải ảnh chụp một graph đã thực thi:

```mermaid
flowchart TD
    A["AnalyzeBatch: chụp Rows và khởi tạo locals"] --> B{"Limit trong 1..4?"}
    B -- Không --> C["InvalidRequest: BadLimit"]
    B -- Có --> D{"Số dòng ≤ 8?"}
    D -- Không --> E["InvalidRequest: TooManyRows"]
    D -- Có --> F{"Mảng rỗng?"}
    F -- Có --> G["EmptyInput"]
    F -- Không --> H["Reason = Scanning; vào loop"]
    H --> I["Body: tăng Visited; ghi index"]
    I --> J{"Dòng bật?"}
    J -- Không --> K["Tăng Disabled; lượt kế"]
    K --> H
    J -- Có --> L{"ID và Score hợp lệ?"}
    L -- Không --> M["InvalidEntry + code + StopIndex; Break"]
    L -- Có --> N["Thêm ứng viên; cộng Score"]
    N --> O{"Đã đủ chỉ tiêu?"}
    O -- Có --> P["QuotaReached + StopIndex; Break"]
    O -- Không --> H
    H -- Hết mảng --> Q["Completed"]
    M --> Q
    P --> Q
    Q --> R{"Reason còn Scanning?"}
    R -- Có --> S["Exhausted"]
    R -- Không --> T["Giữ nguyên lý do dừng"]
    S --> U["Finalize: tính cờ và Published"]
    T --> U
    C --> U
    E --> U
    G --> U
    U --> V["Trả một report hoàn chỉnh"]
```

Mũi tên trở lại loop là diễn giải lượt tiếp theo, không phải yêu cầu tự nối exec từ cuối body vào đầu vào khởi chạy loop. Trong Blueprint, loop chuẩn quản lý lượt kế tiếp. Tự gọi lại đầu vào loop có thể biến một vòng hữu hạn thành việc khởi động lại nhiều vòng.

## 6. Dựng Blueprint và hàm phân tích

### 6.1. Asset và phạm vi state

Tạo Actor Blueprint `BP_ExhibitBatchDesk` trong `/Game/ExhibitBatch/Blueprints`. Không cần mesh hay collision; Actor có DefaultSceneRoot là đủ cho bàn thử dữ liệu.

Thêm các biến instance:

| Biến | Kiểu | Cách dùng |
|---|---|---|
| `CaseID` | Name | Instance Editable, chọn một ca EB-R1 đến EB-R10 |
| `AutoRun` | Boolean | Mặc định true cho bàn thử một lần khi BeginPlay |
| `LastReport` | ST_ExhibitBatchReport | Chỉ được thay bằng report đã trả về |
| `RunCalls` | Integer | Bắt đầu 0, tăng một lần cho mỗi RunSelectedCase |

Không bật Tick. Không nối `AnalyzeBatch` vào Construction Script. Mục tiêu ở đây là kiểm một lời gọi gameplay, không phát sinh log mỗi lần kéo Actor trong Editor.

Các phép đếm bên trong phân tích là **local variables của function**, không phải các biến class được cộng dồn. `LastReport` là bản gần nhất để đọc; nó không phải kho chứa kết quả của mọi lượt.

### 6.2. Chữ ký hàm và local variables

Tạo function `AnalyzeBatch`, bỏ chọn Pure:

- Input `Rows`: Array của `ST_ExhibitBatchRow`, không yêu cầu caller truyền by-reference để thay đổi.
- Input `MaxAccepted`: Integer.
- Output `Report`: `ST_ExhibitBatchReport`.

Local variables:

```text
RowsSnapshot : ST_ExhibitBatchRow Array
WorkReport   : ST_ExhibitBatchReport
SnapshotLen  : Integer
CurrentRow   : ST_ExhibitBatchRow
CandidateWork : Integer Array
```

Dùng `Set RowsSnapshot` để nhận giá trị Rows ở đầu hàm. Với struct chỉ có các giá trị đơn giản của bài, đây là mốc dữ liệu ổn định cho lượt. Bài không suy rộng rằng copy một mảng Object reference sẽ sao chép sâu trạng thái các object.

Tạo một `Make ST_ExhibitBatchReport` với **đủ giá trị khởi tạo của mục 4.4**, rồi Set WorkReport. Đừng dựa vào giá trị còn lại của lần gọi trước hoặc cấu hình default vô tình đã bị sửa.

### 6.3. Dựng cổng yêu cầu bằng Branch riêng

Từ entry:

```text
Set RowsSnapshot
  → Set SnapshotLen = Length(RowsSnapshot)
  → Set WorkReport = report ban đầu
  → Branch(MaxAccepted >= 1 AND MaxAccepted <= 4)
      False → Set Reason=InvalidRequest, ErrorCode=BadLimit
              → FinalizeReport → Return
      True  → Branch(SnapshotLen <= 8)
                 False → Reason=InvalidRequest, ErrorCode=TooManyRows
                         → FinalizeReport → Return
                 True  → Branch(SnapshotLen == 0)
                            True  → Reason=EmptyInput
                                    → FinalizeReport → Return
                            False → Reason=Scanning
                                    → For Each Loop with Break
```

Biểu thức AND đầu tiên chỉ kết hợp hai phép so sánh số nguyên an toàn. Nó không chứa một thao tác chỉ được phép chạy sau khi kiểm tra trước thành công.

Dùng `Set Members in ST_ExhibitBatchReport` trên WorkReport hoặc Get–modify–Set struct đầy đủ. Nếu phiên bản node làm việc trên bản copy, phải Set lại WorkReport. Kiểm bằng giá trị sau node, không chỉ nhìn dây có màu phù hợp.

### 6.4. Dựng body mà không có “continue giả”

Kết nối `RowsSnapshot` vào Array của loop. Từ `Loop Body`:

1. Set `CurrentRow = Array Element`.
2. Tăng `WorkReport.VisitedCount` thêm 1.
3. Set `LastVisitedIndex = Array Index`.
4. Break struct CurrentRow, kiểm `bEnabled`.
5. Nhánh false tăng DisabledCount rồi kết thúc đường exec của body tại đó.
6. Nhánh true mới đi tới kiểm RowID và Score.
7. Chỉ nhánh đã hợp lệ mới thêm index và cộng điểm.

Không nối nhánh false của `bEnabled` vào Break. Dòng bị tắt không làm dừng batch. Cũng không nối nó trở lại entry của loop. “Đi tới lượt tiếp theo” ở đây là body kết thúc và macro tiếp tục cơ chế lặp của nó.

Với dòng đang bật, chia kiểm tra thành hai Branch:

```text
Branch(RowID != None)
  False:
    Reason = InvalidEntry
    ErrorCode = MissingID
    StopIndex = Array Index
    → Break pin
  True:
    Branch(Score >= 0 AND Score <= 9)
      False:
        Reason = InvalidEntry
        ErrorCode = BadScore
        StopIndex = Array Index
        → Break pin
      True:
        Add Array Index to CandidateIndices
        CandidateScore = CandidateScore + Score
        AcceptedCount = AcceptedCount + 1
        Branch(AcceptedCount >= MaxAccepted)
          True:
            Reason = QuotaReached
            StopIndex = Array Index
            → Break pin
          False:
            kết thúc body
```

Khi cập nhật field mảng trong struct, làm rõ đường ghi thay vì dựa vào việc kéo một pin copy: Set CandidateWork bằng WorkReport.CandidateIndices, gọi Add với Target Array là biến local CandidateWork, rồi Set Members trên WorkReport để ghi CandidateIndices=CandidateWork. Các field số cũng phải được ghi lại lên WorkReport trước khi đọc ở nhánh quota. CandidateWork không phải output công bố và không được giữ giữa các lần gọi. Sau lần nhận đầu, kiểm WorkReport.CandidateIndices=[0]; nếu chỉ CandidateWork đổi thì phần ghi struct còn thiếu.

Nếu ID và điểm cùng sai, `MissingID` thắng. Đó là thứ tự được chỉ định, không phải lỗi của enum. Khi gọi Break, ghi nguyên nhân **trước**. Không dùng Sequence với nhánh 0 gọi Break rồi nhánh 1 mới đặt reason.

### 6.5. Đường Completed chỉ phân loại và kết sổ một lần

Từ pin `Completed` của loop:

1. Tăng `LoopCompletedHits` thêm 1.
2. Branch `Reason == Scanning`.
3. Nếu true, set `Reason=Exhausted`; nếu false, giữ nguyên reason đã được ghi trước Break.
4. Gọi phần kết sổ.
5. Trả output Report, không khởi chạy lại loop.

Không tăng LoopCompletedHits trên các nhánh bị từ chối trước loop hoặc mảng rỗng. Không tăng nó mỗi lượt body.

Một bẫy thường gặp là viết `Reason=Exhausted` vô điều kiện ở Completed. Nó xóa bằng chứng của lỗi đầu vào và khiến một lượt dừng vì `MissingID` trông giống duyệt hết thành công.

### 6.6. Kết sổ từ một nơi rõ ràng

Có thể tạo function riêng `FinalizeReport` nhận một WorkReport và trả report mới. Nó không gọi AnalyzeBatch, không có latent node và không phát event ra bên ngoài.

Thứ tự trong helper:

```text
R = bản report đầu vào
R.FinalizeHits = R.FinalizeHits + 1
R.bVisitedInputValid =
    Reason == EmptyInput OR Reason == Exhausted OR Reason == QuotaReached
R.bPublishable =
    (Reason == Exhausted OR Reason == QuotaReached) AND AcceptedCount > 0

R.PublishedIndices = mảng rỗng
R.PublishedScore = 0
Branch(R.bPublishable)
  True:
    R.PublishedIndices = R.CandidateIndices
    R.PublishedScore = R.CandidateScore
  False:
    giữ rỗng và 0
Return R
```

Dùng helper impure với exec nếu muốn thấy rõ điểm kết sổ trong trace. Các phép tính Boolean ở đây chỉ đọc giá trị struct, không gọi hành vi có side effect.

Mỗi nhánh Return của AnalyzeBatch gọi helper đúng một lần. Trước khi trả, có thể kiểm trong bàn thử rằng `FinalizeHits==1`, reason không còn `NotStarted/Scanning`, và `AcceptedCount==Length(CandidateIndices)`.

## 7. Tạo nguồn ca thử và hai instance đối chứng

Tạo function `BuildCase` trong BP_ExhibitBatchDesk:

- Input `RequestedCaseID`: Name.
- Output `RowsForCase`: ST_ExhibitBatchRow Array.
- Output `LimitForCase`: Integer.
- Output `bKnownCase`: Boolean.

Dùng `Switch on Name` để chọn ca. Mỗi case tạo array mới bằng `Make Array` và `Make ST_ExhibitBatchRow`. Pin Default trả `bKnownCase=false`; không chạy “mặc định R1” khi gõ sai mã.

Bộ baseline năm dòng:

| Index | RowID | bEnabled | Score |
|---:|---|---|---:|
| 0 | A01 | true | 3 |
| 1 | A02 | false | 99 |
| 2 | A03 | true | 5 |
| 3 | A04 | true | 2 |
| 4 | A05 | true | 8 |

Giá trị 99 của dòng 1 là có chủ ý. Dòng bị tắt không cần đạt luật điểm, nên nó kiểm được thứ tự cổng bEnabled.

Tạo function `RunSelectedCase`:

1. Tăng RunCalls.
2. Gọi BuildCase bằng CaseID hiện tại.
3. Nếu bKnownCase=false, log thông báo cấu hình ca không tồn tại rồi dừng; không gán một report hợp lệ cũ làm kết quả mới.
4. Nếu true, ghi bản dữ liệu nguồn trước gọi.
5. Gọi AnalyzeBatch.
6. Set LastReport bằng output.
7. Ghi trace sau gọi, gồm CaseID, nhãn instance, dữ liệu nguồn và các field report.
8. Không tự thêm điểm hoặc nhãn ngoài AnalyzeBatch.

BeginPlay chỉ Branch AutoRun rồi gọi RunSelectedCase. Bảng thử không cần player input; một lời gọi rõ ràng khi bắt đầu giúp tránh bấm hai lần hoặc input focus làm nhiễu kết quả.

Trong Level thử `L_ExhibitBatch`, đặt hai instance:

- `Batch_A`: CaseID=EB-R1, AutoRun=true.
- `Batch_B`: CaseID=EB-R5, AutoRun=true.

Mỗi instance phải có LastReport và RunCalls riêng. Kết quả A không được thêm index vào B. Không dùng thứ tự log giữa A và B làm bằng chứng về thứ tự BeginPlay toàn World; chỉ đối chiếu dữ kiện bên trong từng lời gọi.

## 8. Các lượt độc lập và kết quả cần dự đoán

Mỗi lượt dưới phải được dựng lại từ dữ liệu ghi trong chính dòng ca. Không lấy ứng viên từ ca trước để tiếp tục ca sau.

### 8.1. Bảng ca

| CaseID | Mảng vào | MaxAccepted | Mục đích |
|---|---|---:|---|
| EB-R1 | Baseline 5 dòng | 3 | Dừng sau khi nhận đủ 3 |
| EB-R2 | Baseline 5 dòng | 4 | Đạt giới hạn ngay ở dòng cuối |
| EB-R3 | Chỉ 3 dòng đầu baseline | 4 | Hết mảng trước khi đủ |
| EB-R4 | Mảng rỗng | 3 | Không body, không có sản phẩm |
| EB-R5 | Một dòng Z01, true, 0 | 3 | Điểm 0 vẫn là dòng hợp lệ |
| EB-R6 | Một dòng None, false, -7 | 3 | Bỏ qua trước khi kiểm mã/điểm |
| EB-R7 | Baseline nhưng index 2 có RowID=None | 3 | Sai ở prefix, hủy công bố ứng viên |
| EB-R8 | Baseline nhưng index 4 có Score=12 | 3 | Dừng trước dòng sai chưa được xét |
| EB-R9 | Baseline 5 dòng | 0 | Từ chối limit trước loop |
| EB-R10 | 9 dòng N01 đến N09, tất cả true, Score=1 | 3 | Từ chối kích thước đầu vào |

### 8.2. Kết quả tổng hợp dự kiến

`Last` trong bảng là LastVisitedIndex; `Stop` là StopIndex. `Loop` là LoopCompletedHits. FinalizeHits phải bằng 1 ở mọi ca được BuildCase nhận diện và đưa vào AnalyzeBatch.

| Ca | Reason / ErrorCode | Visited | Disabled | Accepted | CandidateIndices / Score | Last / Stop | PublishedIndices / Score | Valid / Publishable / Loop |
|---|---|---:|---:|---:|---|---|---|---|
| R1 | QuotaReached / None | 4 | 1 | 3 | [0,2,3] / 10 | 3 / 3 | [0,2,3] / 10 | true / true / 1 |
| R2 | QuotaReached / None | 5 | 1 | 4 | [0,2,3,4] / 18 | 4 / 4 | [0,2,3,4] / 18 | true / true / 1 |
| R3 | Exhausted / None | 3 | 1 | 2 | [0,2] / 8 | 2 / -1 | [0,2] / 8 | true / true / 1 |
| R4 | EmptyInput / None | 0 | 0 | 0 | [] / 0 | -1 / -1 | [] / 0 | true / false / 0 |
| R5 | Exhausted / None | 1 | 0 | 1 | [0] / 0 | 0 / -1 | [0] / 0 | true / true / 1 |
| R6 | Exhausted / None | 1 | 1 | 0 | [] / 0 | 0 / -1 | [] / 0 | true / false / 1 |
| R7 | InvalidEntry / MissingID | 3 | 1 | 1 | [0] / 3 | 2 / 2 | [] / 0 | false / false / 1 |
| R8 | QuotaReached / None | 4 | 1 | 3 | [0,2,3] / 10 | 3 / 3 | [0,2,3] / 10 | true / true / 1 |
| R9 | InvalidRequest / BadLimit | 0 | 0 | 0 | [] / 0 | -1 / -1 | [] / 0 | false / false / 0 |
| R10 | InvalidRequest / TooManyRows | 0 | 0 | 0 | [] / 0 | -1 / -1 | [] / 0 | false / false / 0 |

Bảng trên dùng **Valid** làm cách viết ngắn của bVisitedInputValid, không phải chứng nhận toàn mảng.

### 8.3. Theo dấu R1 từng body

| Body index | Việc xảy ra | Visited | Disabled | Accepted | CandidateScore | Kết luận tại body |
|---:|---|---:|---:|---:|---:|---|
| 0 | A01 bật, điểm 3 hợp lệ | 1 | 0 | 1 | 3 | Chưa đủ 3 |
| 1 | A02 bị tắt, bỏ qua Score=99 | 2 | 1 | 1 | 3 | Tiếp tục |
| 2 | A03 bật, điểm 5 hợp lệ | 3 | 1 | 2 | 8 | Chưa đủ 3 |
| 3 | A04 bật, điểm 2 hợp lệ | 4 | 1 | 3 | 10 | Ghi QuotaReached rồi Break |

Index 4 không có body. Vì thế, `VisitedCount=4` không phải `Length(Rows)=5`. Completed phải giữ QuotaReached, sau đó Publishable=true công bố ba chỉ số.

### 8.4. R7 chứng minh ứng viên khác sản phẩm

Ở index 0, ứng viên đã có [0] và điểm 3. Index 1 bị tắt. Tới index 2 thiếu mã, lý do chuyển thành InvalidEntry; không cộng điểm 5, không tăng AcceptedCount.

Cuối cùng vẫn có ứng viên để giải thích vì sao vòng đã đi tới đâu. Nhưng Published rỗng. Nếu giao diện lấy CandidateIndices để hiển thị như kết quả được duyệt, nó đã bỏ qua hợp đồng commit của bài.

Đây là một quyết định **all-or-nothing đối với prefix đã xét**, không phải rollback side effect trong World. Body chỉ tính dữ liệu cục bộ, nên chưa có Actor nào cần bị xóa để “hoàn tác”.

### 8.5. R8 nói rõ giới hạn của kiểm tra dừng sớm

R8 và R1 có report giống nhau vì dòng sai ở index 4 chưa được duyệt. Điều đó đúng với hợp đồng “lấy đủ chỉ tiêu rồi dừng”. Nó không có nghĩa Score=12 đã thành hợp lệ.

Nếu sản phẩm yêu cầu **mọi dòng bật trong cả mảng phải hợp lệ**, cần hai lượt: một lượt validate toàn snapshot, rồi một lượt chọn. Không sửa riêng bVisitedInputValid thành tên “AllValid” mà giữ nguyên graph.

### 8.6. Lượt đối chứng không cộng dồn

Chạy hai lần liên tiếp cùng EB-R1 trên Batch_A qua một bộ điều khiển thử đồng bộ. Mỗi report vẫn là R1; chỉ RunCalls bên ngoài là 2. Không được có CandidateIndices [0,2,3,0,2,3].

Trong cùng Level, Batch_B chạy R5 phải có [0], điểm 0. Đối chiếu cả nguồn trước/sau và LastReport của B. Nếu B thay đổi khi A chạy, kiểm Target của lời gọi và biến class dùng chung vô tình qua một đối tượng khác.

## 9. Kiểm chứng graph bằng bằng chứng đúng phạm vi

Trước khi chạy, viết dự đoán vào bảng. Sau đó chọn đúng Debug Object của instance cần xem trong Blueprint Debugger. Tạm đặt breakpoint ở:

1. Entry của AnalyzeBatch.
2. Sau khi tăng VisitedCount.
3. Nhánh ghi InvalidEntry hoặc QuotaReached.
4. Completed của loop.
5. Ngay trước Return Report.

Watch các giá trị `Array Index`, `CurrentRow`, `Reason`, `CandidateIndices` và `bPublishable`. Watch chưa có dữ liệu có thể chỉ vì node chưa chạy; nó không phải bằng chứng rằng biến đang bằng 0.

Với R7, lấy tối thiểu ba mốc:

- Sau index 0: ứng viên [0], điểm 3.
- Trước Break ở index 2: InvalidEntry/MissingID, AcceptedCount vẫn 1.
- Trước Return: LoopCompletedHits=1, PublishedIndices rỗng, FinalizeHits=1.

Với R2, mốc quan trọng là Completed: reason phải còn QuotaReached, không bị ghi đè bởi nhánh “đã đi tới index cuối”.

Không dùng breakpoint để đo hiệu năng. Pausing thay đổi thời gian quan sát. Trong bài này, breakpoint dùng chứng minh đường đi và dữ liệu; chuyện thời gian khung hình cần một phép đo khác.

## 10. Sản phẩm bàn giao và điều kiện chấp nhận

Bộ bàn giao tối thiểu:

```text
/Game/ExhibitBatch/Types/ST_ExhibitBatchRow
/Game/ExhibitBatch/Types/ST_ExhibitBatchReport
/Game/ExhibitBatch/Types/E_ExhibitBatchReason
/Game/ExhibitBatch/Blueprints/BP_ExhibitBatchDesk
/Game/ExhibitBatch/Maps/L_ExhibitBatch
```

Kèm một bản ghi do người thực hành hoàn thiện. Mẫu dưới là cấu trúc dữ liệu bàn giao, không phải tệp mà engine tự tạo:

```json
{
  "fixture": "ExhibitBatch",
  "contract": "EB-01",
  "engineBaseline": "UE 5.6 Blueprint",
  "scope": "synchronous value-only analysis; at most 8 rows",
  "sourceMutationAllowed": false,
  "requiredAssetPaths": [
    "/Game/ExhibitBatch/Types/ST_ExhibitBatchRow",
    "/Game/ExhibitBatch/Types/ST_ExhibitBatchReport",
    "/Game/ExhibitBatch/Types/E_ExhibitBatchReason",
    "/Game/ExhibitBatch/Blueprints/BP_ExhibitBatchDesk",
    "/Game/ExhibitBatch/Maps/L_ExhibitBatch"
  ],
  "initialInstances": {
    "Batch_A": {"caseID": "EB-R1", "autoRun": true, "runCalls": 0},
    "Batch_B": {"caseID": "EB-R5", "autoRun": true, "runCalls": 0}
  },
  "reasonPriority": ["BadLimit", "TooManyRows", "EmptyInput", "per-row rules"],
  "expectedR1": {
    "reason": "QuotaReached",
    "errorCode": "None",
    "visited": 4,
    "disabled": 1,
    "accepted": 3,
    "candidateIndices": [0, 2, 3],
    "candidateScore": 10,
    "lastVisitedIndex": 3,
    "stopIndex": 3,
    "bVisitedInputValid": true,
    "bPublishable": true,
    "publishedIndices": [0, 2, 3],
    "publishedScore": 10,
    "loopCompletedHits": 1,
    "finalizeHits": 1
  },
  "expectedR7": {
    "reason": "InvalidEntry",
    "errorCode": "MissingID",
    "visited": 3,
    "disabled": 1,
    "accepted": 1,
    "lastVisitedIndex": 2,
    "stopIndex": 2,
    "bVisitedInputValid": false,
    "bPublishable": false,
    "candidateIndices": [0],
    "candidateScore": 3,
    "publishedIndices": [],
    "publishedScore": 0,
    "loopCompletedHits": 1,
    "finalizeHits": 1
  },
  "independentRunStatus": {
    "EB-R1": "NOT RUN", "EB-R2": "NOT RUN", "EB-R3": "NOT RUN",
    "EB-R4": "NOT RUN", "EB-R5": "NOT RUN", "EB-R6": "NOT RUN",
    "EB-R7": "NOT RUN", "EB-R8": "NOT RUN", "EB-R9": "NOT RUN",
    "EB-R10": "NOT RUN", "repeatR1": "NOT RUN", "instanceIsolation": "NOT RUN"
  },
  "observedArtifacts": null,
  "observed": null,
  "executionStatus": "NOT RUN",
  "handoffStatus": "NOT RUN",
  "evidenceFiles": []
}
```

Không đổi observed từ null thành expected chỉ để có báo cáo đủ cột. Sau khi chạy thật, điền giá trị đọc được cùng ảnh hoặc trace của đúng instance. Nếu node/macro khác mốc khiến đường hoàn tất không đạt, lưu sự khác biệt thay vì che bằng một nhánh gán số “đúng”.

Bảng sau là cổng nghiệm thu **Given–When–Then** liên kết với các lượt ở mục 8, không phải kết quả chạy sẵn. Mỗi dòng cần thêm trạng thái và đường dẫn bằng chứng thực tế; kiểm được một dòng không tự chuyển các dòng còn lại sang PASS.

| Mã | Given — mốc độc lập | When — thao tác | Then — điều kiện và bằng chứng cần đối chiếu |
|---|---|---|---|
| EB-01 | R9 có limit 0; R10 có 9 dòng với limit 3 | AnalyzeBatch riêng từng ca | Cùng Visited=0, LoopCompletedHits=0; R9 là BadLimit, R10 là TooManyRows; breakpoint đầu body không hit |
| EB-02 | R1 có index 1 bị tắt, Score=99 | Theo dấu body index 1 | Disabled tăng 1 trước khi kiểm điểm; không tạo BadScore và report cuối khớp R1 |
| EB-03 | R1 đã nhận index 0,2,3 | Đọc trace từ quota tới Return | Không có body index 4; Last=Stop=3, Published=[0,2,3], score 10 |
| EB-04 | R2 có chỉ tiêu 4 và đúng bốn dòng bật hợp lệ | Theo dấu lần nhận index 4 và Completed | Giữ QuotaReached, Stop=4, PublishedScore=18; Completed không gán Exhausted |
| EB-05 | R3 chỉ có ba dòng đầu baseline, limit 4 | Chạy hết snapshot | Exhausted, Accepted=2, Stop=-1, Published=[0,2], score 8 |
| EB-06 | R4 rỗng; R6 chỉ có một dòng bị tắt | AnalyzeBatch riêng từng ca | R4 EmptyInput/Loop=0, R6 Exhausted/Loop=1; cả hai không publish và FinalizeHits=1 |
| EB-07 | R5 có một dòng bật Z01 với Score=0 | AnalyzeBatch rồi đọc Published | Published=[0], PublishedScore=0, bPublishable=true; không dùng tổng điểm để bác kết quả |
| EB-08 | R7 có một ứng viên trước dòng thiếu ID ở index 2 | Quan sát trước Break và trước Return | Candidates=[0], score 3 nhưng Published=[], score 0; giữ InvalidEntry/MissingID |
| EB-09 | R8 có Score=12 ở index 4, chỉ tiêu 3 | Chạy từ snapshot R8 mới | Report khớp R1 và không có body index 4; ghi rõ dòng này chưa được validate, không chứng nhận toàn mảng |
| EB-10 | Batch_A dùng R1, Batch_B dùng R5, mỗi nơi có state riêng | Chụp nguồn và report trước/sau một lượt của A | Rows nguồn không đổi; report B không bị A sửa; trace gắn đúng instance, không dựa thứ tự BeginPlay giữa A và B |
| EB-11 | Một ca đã biết bất kỳ, kể cả bị chặn trước loop | Theo dấu đường Return của AnalyzeBatch | FinalizeHits=1; LoopCompletedHits đúng bảng 8.2; không có event công bố từ body |
| EB-12 | Một instance có report R1 đã trả về | Gọi lại R1 với snapshot và luật tương đương | Report mới vẫn [0,2,3]/10, RunCalls tăng một; không gấp đôi CandidateIndices hoặc dùng WorkReport cũ |

**Cổng chốt bàn giao:** Chỉ kết luận fixture đạt khi có đủ EB-01–12 cùng dữ liệu quan sát của từng ca, lượt lặp và đối chứng. Nếu R7 công bố ứng viên hoặc R2 mất QuotaReached, ghi FAIL và dừng nghiệm thu ở mốc sai; không đổi report để vừa bảng. Nếu đường Completed của node/macro khác hợp đồng chưa được giải thích, ghi BLOCKED, giữ snapshot/trace và không thêm một lần Finalize thủ công. Nếu chưa chạy, giữ toàn bộ observed là null và các trạng thái liên quan là NOT RUN.

## 11. Vì sao chọn thiết kế này và khi nào cần thay đổi

### 11.1. Snapshot giá trị thay cho sửa nguồn trong vòng

Bài cần phân tích một danh sách, không dọn danh sách nguồn. Việc giữ nguồn cố định làm index có nghĩa suốt lời gọi và cho phép so trước/sau. Nếu xóa một dòng trong mảng đang duyệt, các vị trí có thể dịch; lỗi “bỏ sót dòng kế” sẽ trộn lẫn lỗi điều kiện với lỗi cấu trúc dữ liệu.

Nếu cần lọc mảng, hãy tạo mảng đầu ra mới. Nếu cần cập nhật nguồn, chỉ thực hiện sau khi có một danh sách thay đổi được kiểm chứng và định nghĩa lại chỉ số nào còn có hiệu lực.

### 11.2. Reason tường minh thay cho một Boolean duy nhất

Một `bDone` không phân biệt được EmptyInput, đạt quota hay lỗi ở dòng thứ ba. Enum cộng ErrorCode giữ được lý do để người gọi ra quyết định, trong khi hai cờ cuối hỗ trợ hiển thị thuận tiện.

Không sửa Reason để chiều theo một widget chỉ muốn true/false. Thay adapter hiển thị để đọc đúng báo cáo.

### 11.3. Ứng viên trước, công bố sau

Tính score cục bộ trước khi công bố giúp R7 không tạo sản phẩm nửa vời. Nếu body gọi ngay Spawn Actor hoặc thêm vào kho, việc gặp lỗi sau đó sẽ cần một chính sách side effect/rollback khác mà bài chưa có.

Khi thêm hành vi thật, tách “lập kế hoạch” khỏi “áp dụng kế hoạch” và xử lý việc áp dụng thất bại. Không nói có tính nguyên tử chỉ vì vòng Blueprint chạy đồng bộ.

### 11.4. Giới hạn nhỏ thay cho lời hứa tự nhường frame

Tám dòng đủ nhìn rõ mọi đường đi. Nếu nhận mảng hàng chục nghìn dòng, không tăng max lên rồi kỳ vọng loop tự chia workload để giữ FPS. Thiết kế một bộ xử lý nhiều lượt với state, cursor, hủy và ngân sách riêng; kiểm chứng lại kết quả cuối và khả năng nhận yêu cầu mới.

### 11.5. Thay đổi yêu cầu phải mở lại hợp đồng

Những yêu cầu sau không phải “thêm một node nhỏ”:

- Validate toàn mảng dù đã đủ quota.
- Loại mã trùng thay vì xem mỗi index là một dòng.
- Nhận đầu vào thay đổi trong khi đang xử lý.
- Chờ từng nhãn tải xong rồi mới tiếp tục.
- Cho phép người dùng hủy một lượt đang chạy nhiều frame.
- Giữ ứng viên hợp lệ dù dòng sau lỗi.

Mỗi thay đổi cần lý do dừng, thời điểm công bố và ca biên mới. Không giữ bảng EB-R1–R10 rồi tuyên bố nó đã chứng minh một hợp đồng khác.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa và phép kiểm |
|---|---|---|
| R1 lỗi BadScore ở dòng tắt | Kiểm điểm trước bEnabled; từ chối dữ liệu đáng lẽ được bỏ qua | Đưa Branch bEnabled lên trước, chỉ nhánh true kiểm mã/điểm; chạy R1 và R6 |
| R1 chỉ nhận A01 rồi dừng | Dùng Break cho nhánh “bỏ qua”, làm các dòng hợp lệ phía sau không được xét | Nhánh disabled chỉ tăng bộ đếm rồi kết thúc body; R1 phải tới index 3 |
| R7 cuối cùng thành Exhausted | Gán reason vô điều kiện tại Completed, che lỗi MissingID | Chỉ đổi Scanning thành Exhausted; watch reason trước Break và trước Return |
| R2 báo Exhausted dù đạt quota | Suy lý do từ chỉ số cuối thay vì đường dừng thực tế, khiến caller không phân biệt đạt chỉ tiêu với hết dữ liệu | Giữ QuotaReached đã ghi trước Break; đối chiếu R2 |
| Report có Visited lớn hơn số dòng | Tự nối body trở lại đầu vào loop, khởi chạy thêm vòng và đếm một dòng nhiều lần | Bỏ dây tái nhập; dùng cơ chế loop chuẩn và report local |
| Chạy R1 lần hai được sáu ứng viên | Dùng class array tích lũy hoặc quên khởi tạo báo cáo; dữ liệu lượt trước lọt vào quyết định mới | Tạo WorkReport mới mỗi AnalyzeBatch; chạy lặp cùng ca và so toàn report |
| R5 bị từ chối công bố | Dùng tổng điểm làm điều kiện có kết quả, đánh mất nhãn có điểm 0 vẫn hợp lệ | Dựa vào AcceptedCount; R5 có [0] với điểm 0 |
| R7 hiển thị một nhãn “đã duyệt” | View đọc CandidateIndices thay PublishedIndices | Chỉ render sản phẩm từ Published; ứng viên chỉ dành cho chẩn đoán |
| Dòng sau bị bỏ mất khi xóa phần tử | Thay cấu trúc mảng đang duyệt làm index không còn cùng mốc | Không sửa snapshot; tạo output array mới và kiểm nguồn trước/sau |
| Chọn ca gõ sai nhưng vẫn thấy R1 thành công | Pin Default của Switch trỏ vào R1 hoặc LastReport cũ không được đánh dấu | Trả bKnownCase=false và ghi lỗi cấu hình, không chạy AnalyzeBatch |
| Mảng rỗng bị đọc index 0 | Cổng empty thiếu hoặc Get được đặt trước kiểm index | Chặn empty trước loop; không dùng Last Index như độ dài |
| Một invalid field vẫn được đọc dù có biểu thức AND | Cổng dữ liệu bị nhầm với thứ tự exec bảo vệ | Tách Branch theo thứ tự; chỉ nhánh đã an toàn mới thực hiện thao tác |
| Completed chạy nhưng “mọi asset đã tải” chưa đúng | Đã đưa tác vụ bất đồng bộ vào body rồi nhầm vòng với tổng công việc | Giữ bài đồng bộ; việc chờ cần state machine riêng, không thêm Delay để vá |
| Watch cho thấy không có dữ liệu | Debug sai instance hoặc pin chưa được đánh giá, dễ quy sai nguyên nhân cho biến bị reset | Chọn đúng Debug Object, dừng sau mốc node thực thi, kiểm Target |
| Một ảnh kết quả đẹp được coi là đủ | Không có nguồn, reason và bộ đếm để giải thích đường đi | Bàn giao report, dữ liệu ca và mốc sai đầu tiên; kiểm cả R7 và R9 |
| Tăng giới hạn script để hết cảnh báo | Triệu chứng được che nhưng không có bước tiến hoặc ngân sách hữu hạn | Dừng thử an toàn; đọc điều kiện vào/ra và thiết kế lại workload trước khi chạy |

## 13. Bài thực hành

Làm trên bản thử riêng. Với mỗi bài, viết dự đoán trước khi dựng graph, ghi dữ liệu quan sát sau khi chạy và giữ hai cột tách biệt. Các bài dưới đều dùng đúng luật EB-01, trừ chỗ ghi rõ yêu cầu thiết kế mới.

### Bài 1: phân biệt skip, reject và quota

Đầu vào gồm:

| Index | RowID | bEnabled | Score |
|---:|---|---|---:|
| 0 | P01 | false | -10 |
| 1 | P02 | true | 4 |
| 2 | P03 | true | 6 |
| 3 | P04 | true | 8 |

MaxAccepted=2. Hãy tính Reason, VisitedCount, DisabledCount, AcceptedCount, CandidateIndices, CandidateScore, StopIndex và Published. Chỉ rõ dòng nào không có body.

### Bài 2: ứng viên không được công bố

Mảng ba dòng:

| Index | RowID | bEnabled | Score |
|---:|---|---|---:|
| 0 | Q01 | true | 7 |
| 1 | Q02 | true | 10 |
| 2 | Q03 | true | 2 |

MaxAccepted=3. Viết report cần có và giải thích tại sao không được render dòng Q01 từ Published. Sau đó đề xuất một ca kiểm để phát hiện graph vô tình cộng điểm của dòng lỗi.

### Bài 3: xác định ưu tiên lỗi

Một yêu cầu có 9 dòng, mỗi dòng true và Score=1; MaxAccepted=0. Yêu cầu khác có mảng rỗng và MaxAccepted=0. Không đổi thứ tự cổng của hợp đồng. Với mỗi yêu cầu, ghi Reason, ErrorCode, LoopCompletedHits và FinalizeHits. Nêu phép quan sát chứng minh body không chạy.

### Bài 4: thay hợp đồng validate toàn tập

Mảng:

| Index | RowID | bEnabled | Score |
|---:|---|---|---:|
| 0 | S01 | true | 2 |
| 1 | S02 | true | 3 |
| 2 | S03 | true | 12 |

MaxAccepted=2. Trước hết tính kết quả theo EB-01. Sau đó, thiết kế phiên bản mới yêu cầu mọi dòng đang bật phải hợp lệ trước khi công bố bất cứ dòng nào. Viết hai giai đoạn, lý do dừng và kết quả công bố; không chỉ đổi tên một Boolean.

### Bài 5: chẩn đoán từ trace sai

Một graph ghi trace sau với EB-R7:

```text
body 0: candidates=[0], score=3
body 1: disabled=1
body 2: reason=InvalidEntry, error=MissingID
completed: reason=Exhausted
return: published=[0], score=3
```

Hãy chỉ ra mốc đầu tiên làm sai hợp đồng, sửa logic ở đúng chỗ và liệt kê hai ca hồi quy bắt buộc. Không xóa ErrorCode để làm báo cáo trông nhất quán.

### Bài 6: phân biệt vòng lặp với công việc qua thời gian

Một người đề xuất: “Trong ForEach, gọi tải bất đồng bộ từng ảnh nhãn, thêm Delay 0,1 rồi lấy Completed để bật nút Xem trước”. Không thực hiện đề xuất đó trong bài.

Hãy viết một sơ đồ trạng thái tối thiểu cho giải pháp nhiều bước, có snapshot công việc, số hoàn tất hoặc cursor, thất bại, hủy và điều kiện công bố. Giải thích vì sao một counter bằng số dòng chỉ có ý nghĩa khi mỗi tác vụ kết thúc được ghi đúng một lần.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6</summary>

**Bài 1.** Index 0 bị tắt nên được bỏ qua mà không kiểm Score=-10. Index 1 và 2 được nhận, tổng 4+6=10. Kết quả là QuotaReached, Visited=3, Disabled=1, Accepted=2, CandidateIndices=[1,2], StopIndex=2; Published=[1,2], PublishedScore=10, LoopCompletedHits=1, FinalizeHits=1. Index 3 không có body. Nếu nó xuất hiện trong trace, Break hoặc điểm kiểm quota đã sai.

**Bài 2.** Index 0 tạo ứng viên [0], score 7. Index 1 có điểm 10 ngoài 0–9 nên dừng InvalidEntry/BadScore. Visited=2, Disabled=0, Accepted=1, LastVisitedIndex=1, StopIndex=1; CandidateIndices=[0], CandidateScore=7 nhưng Published=[], PublishedScore=0, bPublishable=false. Body không được cộng 10 trước khi kiểm hợp lệ. Một phép kiểm hữu ích là đặt breakpoint ngay trước Break và xác nhận score vẫn 7, sau đó kiểm Published rỗng ở Return; nếu score là 17 thì thứ tự validation/commit trong body sai.

**Bài 3.** Cả hai đều InvalidRequest/BadLimit vì kiểm limit đứng đầu. LoopCompletedHits=0 và FinalizeHits=1. Visited=0, LastVisitedIndex=-1, StopIndex=-1. Breakpoint đầu body không được hit; report và đường exec ở nhánh BadLimit là bằng chứng, không chỉ dựa việc không thấy log body bị filter.

**Bài 4.** EB-01 nhận index 0 và 1 rồi QuotaReached, score 5, Published=[0,1]. Dòng sai ở index 2 chưa được xét. Phiên bản mới cần giai đoạn validate toàn snapshot trước: skip disabled, reject enabled có mã/điểm sai, chỉ sau khi validation thành công mới chạy chọn tối đa hai dòng. Với mảng đã cho, validation phát hiện BadScore ở index 2 và không có Published. Hai giai đoạn phải dùng cùng snapshot hoặc một cơ chế phiên bản dữ liệu; nếu nguồn bị đổi giữa chúng, chứng minh cũ không còn đủ.

**Bài 5.** Dòng completed gán Exhausted là mốc đầu tiên sai: trước đó InvalidEntry đã được ghi đúng. Sửa thành “chỉ gán Exhausted khi Reason còn Scanning”, giữ ErrorCode=MissingID và không cho Publishable=true trên InvalidEntry. Kiểm hồi quy R7 để Published rỗng và R3 để kết thúc tự nhiên vẫn thành Exhausted. Nên thêm R2 để chắc quota ở phần tử cuối không bị đổi reason.

**Bài 6.** Một thiết kế tối thiểu có Idle → Preparing → Waiting/Processing → Ready hoặc Failed/Cancelled. Preparing giữ snapshot và mã phiên; từng completion phải đối chiếu phiên cùng mã tác vụ, đánh dấu hoàn tất một lần và ghi lỗi rõ. Chỉ vào Ready khi mọi tác vụ bắt buộc đã thành công theo hợp đồng và không còn công việc chưa quyết toán; thất bại không được tính như một kết quả sẵn sàng. Cancel đóng cổng nhận kết quả cho phiên cũ, dọn công việc có thể hủy và ngăn callback cũ ghi lên phiên mới. Một số đếm đơn lẻ không chứng minh uniqueness: cùng một tác vụ callback hai lần có thể làm counter đủ sớm trong khi tác vụ khác chưa xong. Đây là yêu cầu mới, không phải bản vá Delay trong loop đồng bộ của EB-01.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao nối một biểu thức “Index hợp lệ AND dữ liệu đạt luật” không thay được cổng exec trước thao tác đọc theo index?
2. Trong EB-R2, vì sao reason là QuotaReached dù đã xử lý đúng index cuối?
3. EB-R4 và EB-R6 cùng không có sản phẩm; field nào cho thấy đường thực thi khác nhau?
4. Một report có bVisitedInputValid=true có bảo đảm mọi dòng đầu vào đã được kiểm mã và điểm không?
5. Tại sao FinalizeHits và LoopCompletedHits là hai số đếm khác nhau?
6. Vì sao không dùng CandidateScore>0 để quyết định có đầu ra hợp lệ?
7. Nếu chỉ thêm Delay vào body, Completed có trở thành bằng chứng mọi việc bất đồng bộ đã hoàn tất không?
8. Điều gì phải giữ nguyên để chạy lại cùng một ca cho report tương đương, và điều gì ở bên ngoài có thể tăng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Biểu thức dữ liệu không phải cam kết về thứ tự thực thi bảo vệ. Một giá trị đầu vào có thể đã cần được đánh giá trước; hãy để Branch kiểm hợp lệ quyết định đường exec nào mới được phép đọc phần tử.
2. Hợp đồng ghi QuotaReached ngay sau khi nhận đủ chỉ tiêu và trước Break. Việc nó trùng index cuối không xóa lý do đã được chọn; Completed chỉ đổi Scanning thành Exhausted.
3. R4 không vào loop nên Visited=0, LoopCompletedHits=0, Reason=EmptyInput. R6 có một body bỏ qua nên Visited=1, Disabled=1, LoopCompletedHits=1, Reason=Exhausted. Cả hai FinalizeHits=1 và bPublishable=false.
4. Không. Dòng bị tắt không kiểm mã/điểm và dòng sau quota chưa được duyệt. Field chỉ nói các cổng yêu cầu cùng prefix được xét không gặp lỗi theo EB-01.
5. FinalizeHits đếm bước tạo report cuối cho mọi nhánh hợp lệ của lời gọi; LoopCompletedHits chỉ đếm đường Completed khi đã vào loop. Nhánh BadLimit và EmptyInput vẫn phải trả report nhưng không có Completed của loop.
6. Một dòng có điểm 0 vẫn hợp lệ và cần có nhãn trong output. AcceptedCount mới biểu diễn số dòng được nhận; điểm là dữ liệu cộng thêm, không phải sự tồn tại của kết quả.
7. Không. Công việc nhiều thời điểm cần giao thức chờ, nhận kết quả, thất bại và hủy riêng. Pin Completed của một vòng không thay cho trạng thái mọi tác vụ đã kết thúc đúng một lần.
8. Snapshot nguồn, limit, luật kiểm tra và locals mới phải tương đương; không dùng mảng ứng viên của lượt trước. RunCalls của instance có thể tăng để ghi số yêu cầu, còn report của cùng ca không được cộng dồn.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi rõ mốc engine và xác nhận đang dùng node loop chuẩn, không phải macro cùng tên có hợp đồng khác.
- [ ] Viết được thứ tự BadLimit → TooManyRows → EmptyInput → kiểm từng dòng.
- [ ] Khởi tạo toàn bộ WorkReport mỗi lời gọi; không mang CandidateIndices từ lần trước.
- [ ] Giữ RowsSnapshot bất biến trong vòng và đối chiếu nguồn trước/sau.
- [ ] Tách nhánh disabled khỏi nhánh lỗi; không dùng Break để thay “skip”.
- [ ] Chỉ kiểm ID/Score của dòng đang bật và chỉ nhận sau khi các kiểm tra ấy đạt.
- [ ] Ghi Reason, ErrorCode và StopIndex trước khi gọi Break.
- [ ] Chỉ đổi Scanning thành Exhausted ở Completed, không ghi đè lý do dừng khác.
- [ ] Không công bố CandidateIndices trực tiếp; Published chỉ được tạo ở điểm kết sổ.
- [ ] Kiểm R5 để bảo vệ dòng hợp lệ có điểm bằng 0.
- [ ] Kiểm R7 để giữ ứng viên chẩn đoán nhưng không tạo sản phẩm nửa vời.
- [ ] Ghi rõ R8 chỉ xác nhận prefix, không đổi tên thành chứng nhận toàn mảng.
- [ ] Đối chiếu FinalizeHits=1 và LoopCompletedHits đúng đường vào/không vào vòng.
- [ ] Chạy một ca hai lần và hai instance đối chứng để phát hiện state tích lũy hoặc Target sai.
- [ ] Không thêm Delay, chờ tải hoặc side effect trong body đồng bộ của bài.
- [ ] Bàn giao bảng dự đoán và bằng chứng thực tế riêng; mục chưa chạy giữ NOT RUN.

Điều kiện và vòng lặp rõ ràng không chỉ giúp graph chạy tới cuối. Chúng giúp người đọc giải thích **đã xét gì, vì sao dừng, còn gì chưa xét và đầu ra nào thật sự được chấp nhận**. Đó là nền tảng để một Blueprint nhỏ có thể được kiểm chứng trước khi nối vào tính năng lớn.

## Tài liệu tham khảo

- [Flow Control, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): các node điều khiển, Branch, vòng có Break và câu hỏi cần trả lời trước khi dùng WhileLoop.
- [Nodes, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6): phân biệt exec pins, data pins và hướng đọc dây.
- [Functions, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): chữ ký hàm, pure/impure và dữ liệu đầu vào/đầu ra.
- [Blueprint Best Practices, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): local variables, ranh giới function/macro và phạm vi của latent node.
- [Blueprint Variables, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): tạo biến có kiểu, getter/setter và giá trị dùng trong graph.
- [Blueprint Debugging Example, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): chọn đúng instance, breakpoint, watch và dữ liệu chưa được node đánh giá.
- [Complete the Level, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-10-complete-the-level-in-unreal-engine?application_version=5.6): ví dụ chính thức dùng For Each Loop with Break cùng trạng thái điều kiện riêng.
- [Length, Blueprint Array API](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Utilities/Array/Length): số phần tử trong mảng; trang node hiện hành có thể chọn phiên bản khác mốc 5.6.
- [Last Index, Blueprint Array API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/LastIndex): chỉ số cuối hợp lệ, không phải số lượng phần tử.
- [Get (a copy), Blueprint Array API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/Get_acopy): khác biệt giữa giá trị bản sao và việc sửa phần tử mảng nguồn.
