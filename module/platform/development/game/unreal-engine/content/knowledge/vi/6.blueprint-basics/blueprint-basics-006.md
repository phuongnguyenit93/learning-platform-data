# Phân biệt function, macro và custom event theo cách sử dụng

> **Trọng tâm bài học:** Chọn function, macro hoặc custom event bằng kết quả và thời điểm caller cần nó, không bằng màu node hay độ dài dây. **Nguyên tắc cốt lõi:** Phân biệt phép tính, đường áp dụng và tác vụ chờ; đọc đúng Target, snapshot và dấu hoàn tất trước khi công nhận một yêu cầu đã thành công.

## Mục tiêu học tập

- Chọn function cho phép tính hoặc thao tác đồng bộ cần input, output và ranh giới trách nhiệm rõ.
- Dùng macro không trạng thái để biểu diễn hai nhánh exec, đồng thời phân biệt “đã qua điều kiện đầu vào” với “nghiệp vụ đã áp dụng”.
- Gọi custom event có bước chờ mà không nhầm pin exec tiếp theo của caller với thông báo hoàn thành.
- Đọc được phạm vi local variable, trạng thái của instance và dữ liệu đang được một tác vụ chờ sở hữu.
- Dựng một bàn thử hai instance, ghi bằng chứng cho từng cơ chế và nhận ra giới hạn về tái nhập, vòng đời, graph context và mạng.
- Đổi một lựa chọn thiết kế khi yêu cầu thay đổi, thay vì biến mọi graph thành cùng một loại.

## 1. Bối cảnh: bắt đầu từ hợp đồng, không từ nút Collapse

Giả sử một bảng trưng bày trong trò chơi cần ba việc:

1. Tính xem thêm một lượng điểm có làm vượt sức chứa không.
2. Điều hướng hai lối nhập qua nhánh “lượng hợp lệ” hoặc “lượng không hợp lệ”.
3. Nhận yêu cầu hiện thông báo, chờ một khoảng ngắn rồi mới áp dụng kết quả.

Cả ba có thể nằm trong cùng một Blueprint. Chúng không có cùng hợp đồng.

Câu hỏi quyết định là: **người gọi cần điều gì sau node đang gọi?**

- Nếu cần ngay một giá trị đã được tính hoặc một kết quả đã áp dụng, dùng function có output rõ.
- Nếu cần một mẫu điều hướng exec ngắn, đặt ngay vào graph của caller và không cần một API gọi độc lập, macro có thể phù hợp.
- Nếu cần một điểm vào theo tín hiệu, đặc biệt có đường tiếp tục sau bước chờ trong EventGraph, custom event có thể là phần điều phối. Kết quả muộn phải có cách quan sát riêng.

“Dùng function” không đồng nghĩa không có side effect. “Dùng event” không đồng nghĩa bất đồng bộ. “Dùng macro” cũng không tự làm hệ thống dễ dùng lại hơn.

Bài lấy Unreal Engine 5.6 làm mốc cho các trang khái niệm. Tên menu có thể thay đổi ở phiên bản khác. Khi node không xuất hiện, kiểm tra loại graph, class chủ và tài liệu của đúng phiên bản, không tắt Context Sensitive rồi ép đưa một node không tương thích vào graph.

Các sơ đồ dưới đây là **recipe để dựng Blueprint**, không phải văn bản có thể dán thẳng thành graph. Bảng kết quả là dự đoán từ hợp đồng. Chưa có bước nào trong tài liệu này được chạy hoặc build trong Unreal.

## 2. Ba cơ chế nhìn từ phía người gọi

Theo [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6), một function graph có điểm vào riêng, tham số và kết quả. Function không pure được gọi qua exec; function pure cung cấp dữ liệu khi graph cần nó. Đừng dùng một getter pure để bí mật tăng bộ đếm hoặc gửi thông báo.

[Macros](https://dev.epicgames.com/documentation/en-us/unreal-engine/macros-in-unreal-engine?application_version=5.6) mô tả các tunnel cho exec và data. Một macro có thể có nhiều nhánh exec output; ý nghĩa từng nhánh do graph bên trong quyết định. Nhãn “Valid” không có quyền chứng nhận toàn bộ tính năng đã xong.

[Custom Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/custom-events-in-unreal-engine?application_version=5.6) là các điểm vào do người làm Blueprint đặt tên và cấp tham số. Cần một nguồn thực sự gọi chúng. Chỉ tạo node định nghĩa không làm nó tự chạy.

| Câu hỏi khi thiết kế | Function | Macro | Custom event |
|---|---|---|---|
| Caller cần output dữ liệu ngay sau lời gọi? | Phù hợp khi phần việc đồng bộ | Có data output nhưng phải đọc trong đúng đường thực thi | Không dùng làm return value cho một tác vụ đã chờ |
| Cần nhiều đường exec để diễn đạt luồng? | Có thể trả dữ liệu rồi caller Branch | Có tunnel exec cho mẫu luồng tại nơi dùng | Là điểm vào, không phải node trả nhiều nhánh hoàn tất |
| Cần biến tạm riêng của một lần tính? | Dùng local variable | Đừng giả định có cùng hợp đồng local của function | Dữ liệu cần giữ qua chờ phải có quyền sở hữu rõ |
| Cần thay cách triển khai qua kế thừa? | Có thể là một phần API của class khi thiết kế phù hợp | Không xem macro như phương thức override tương đương | Tùy thiết kế event/class, không tự suy từ tên |
| Cần bước latent như Delay? | Không đặt latent node vào function graph thông thường | Phụ thuộc loại macro, class và nơi mở rộng | EventGraph là nơi dùng trong bàn thử này |
| Cần nhiều caller ở các vị trí graph? | Gọi function trên đúng Target | Đặt instance của macro vào các vị trí hợp lệ | Gọi event trên đúng instance |
| Tự truyền qua mạng? | Không tự có chỉ vì là function | Không | Không; phải thiết kế replication/RPC riêng |

### 2.1. Không dùng “event” như từ đồng nghĩa với “đợi”

Một custom event chỉ chứa Set và Print String có thể làm hết phần đồng bộ trước khi caller đi tiếp. Khi gặp Delay, graph của event có một phần tiếp tục sau đó. Caller không vì thế có một pin return dữ liệu đại diện cho phần tiếp tục ấy.

Trong bàn thử, ta cố ý ghi hai mốc:

```text
Driver gọi RequestNotice
Driver ghi AFTER_NOTICE_CALL
[sau continuation]
Board ghi NOTICE_END
```

Dòng trong ngoặc vuông không phải node. Nó biểu diễn khoảng giữa hai lần quan sát. Ta không lấy thời gian đồng hồ chính xác giữa chúng làm tiêu chí đúng.

### 2.2. Macro không phải một đối tượng giữ trạng thái chung

[Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6) giải thích macro được mở rộng vào nơi gọi khi biên dịch. Vì vậy, cần đọc các node bên trong và nơi sử dụng, không suy ra có một “dịch vụ macro” duy nhất đang được mọi caller gọi.

Bài dùng macro chỉ để so sánh số nguyên và định tuyến exec. Nó không có Delay, DoOnce, biến ẩn hoặc phép tăng điểm. Hai nơi sử dụng cùng nhận một hợp đồng nhỏ, nên kết quả có thể được giải thích bằng input của từng lần.

## 3. Phạm vi dữ liệu và thời gian tồn tại

Có ba nhóm dữ liệu khác nhau trong sản phẩm mẫu:

| Nhóm | Ví dụ | Ai sở hữu? | Khi nào được thay? |
|---|---|---|---|
| Input của một phép tính | CurrentTotal, Amount | Lời gọi function | Caller cung cấp cho lần đó |
| Local của phép áp dụng | BeforeLocal, DecisionLocal | Function đang chạy | Chỉ trong lời gọi ấy |
| Trạng thái runtime | Total, bNoticeBusy, ActiveAmount | Một instance Board | Qua các đường ghi đã nêu trong hợp đồng |

Một local variable của function không phải chỗ lưu công việc để dùng lại sau Delay. Ngược lại, biến instance không nên bị dùng như biến nháp cho mọi caller: lời gọi khác có thể thay nó trước khi phần việc đang chờ quay lại.

Trong thiết kế của bài, chỉ cho phép **một thông báo đang chờ trên mỗi Board**. ActiveId và ActiveAmount bị khóa bởi bNoticeBusy. Yêu cầu trùng bị từ chối trước khi ghi đè chúng. Không có lệnh “mở lại ngay” khi đã đóng Board.

Đó là giới hạn có chủ ý để một pending record có một chủ sở hữu. Nếu sản phẩm cần hàng đợi, nhiều job đồng thời, cancel rồi khởi động job mới hoặc timeout theo request, phải dùng ID/generation và cơ chế quản lý tác vụ phù hợp hơn. Không kéo dài thiết kế một-slot bằng cách chỉ đặt Busy về false.

### 3.1. Pure không có nghĩa tự chụp quá khứ

Function pure đọc input khi phần dữ liệu của graph được cần tới. Đừng dùng một dây đọc Total sống để vừa tính “trước”, vừa tính “sau” rồi gọi đó là snapshot.

Recipe áp dụng của bài:

1. Chép Total vào BeforeLocal.
2. Đưa BeforeLocal và Amount vào phép tính.
3. Lưu cả decision trả về vào DecisionLocal.
4. Chỉ sau đó mới sửa Total.
5. Output lấy từ DecisionLocal hoặc trạng thái đã xác nhận, không nối lại phép tính từ Total mới.

Ngay cả nếu engine đánh giá lại một pure node theo nhu cầu dữ liệu, input cục bộ đã chốt vẫn không đổi trong phần tính này. Ta không đặt tiêu chí nghiệm thu dựa trên số lần một pure node được đánh giá.

### 3.2. Gọi trên A không phải gọi trên class

Board_A và Board_B cùng class nhưng có Total và pending record riêng. Function hay custom event được gọi trên Target nào thì dùng instance đó trong fixture.

Một macro đặt trong graph của class cũng không cho phép bỏ qua Target ở lời gọi function nằm bên trong. Nếu graph của A gọi TryAddCredits trên B, B mới là đối tượng đổi. Tên macro không làm thay đổi điều ấy.

## 4. Sơ đồ chọn cơ chế và ranh giới của bài

```mermaid
flowchart TD
    A["Mô tả phần việc"] --> B{"Cần kết quả dữ liệu ngay?"}
    B -- "Có" --> C{"Chỉ tính từ input?"}
    C -- "Có" --> D["Function pure, không side effect"]
    C -- "Không" --> E["Function impure, trả kết quả áp dụng"]
    B -- "Không" --> F{"Cần mẫu rẽ exec tại caller?"}
    F -- "Có" --> G["Macro nhỏ, hợp đồng từng output"]
    F -- "Không" --> H["Custom event làm điểm vào"]
    H --> I{"Có đường chờ?"}
    I -- "Không" --> J["Phần đồng bộ vẫn phải đọc đúng Target"]
    I -- "Có" --> K["Chốt pending record và Busy"]
    K --> L["Tiếp tục sau latent node"]
    L --> M["Kiểm lại Closed và điều kiện hiện tại"]
    M --> N["Công bố Done, Failed hoặc Aborted riêng"]
    D --> O["Ghi input và output của cùng lần"]
    E --> O
    G --> O
    J --> O
    N --> O
```

Bài chỉ làm việc trong một phiên chơi cục bộ, một người chơi, không RPC, không lưu game, không tải tài nguyên ngoài, không xử lý đa luồng. Chỉ dùng một Delay với thời lượng dương trong custom event của Board. Độ trễ thật theo frame không được giả định bằng đúng một con số tuyệt đối.

Một custom event có thiết lập replication là một chủ đề khác. Bài để sự kiện **không replicated**, không bật thiết lập mạng để “chắc ăn”. Lựa chọn này không chứng minh dữ liệu sẽ được xác thực ở server trong một trò chơi nhiều người.

## 5. Sản phẩm mẫu ChoiceBoard: ba đường, một trạng thái

Sản phẩm là một bàn thử trong map riêng, gồm hai Board và một Driver. Không cần UI, mesh hay input của nhân vật để kiểm tra hợp đồng. Trace trạng thái chính là đầu ra bắt buộc; có thể gắn phần nhìn sau khi các bảng dữ liệu đúng.

### 5.1. Asset và đối tượng cần tạo

Trong một project thử hoặc bản sao dành cho bài:

```text
/Game/ChoiceBoardLab/
    ST_AddDecision
    BP_ChoiceBoard
    BP_ChoiceDriver
    L_ChoiceBoardLab
```

- ST_AddDecision là Blueprint Structure.
- BP_ChoiceBoard kế thừa Actor, giữ DefaultSceneRoot là đủ.
- BP_ChoiceDriver kế thừa Actor, chỉ điều phối ca thử.
- Trong Level đặt hai BP_ChoiceBoard: nhãn Board_A và Board_B; đặt BoardId lần lượt A và B.
- Đặt một BP_ChoiceDriver. Gán A và B bằng eyedropper trong Details.
- Các phép thử không thay transform, collision hay physics.
- Tắt Tick cho hai class nếu dự án tạo sẵn Tick mà bài không dùng.
- Không gắn bất kỳ graph nào từ Construction Script vào đường cộng điểm hoặc yêu cầu thông báo.

Theo [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6), biến có kiểu và có thể mang giá trị hoặc reference. Khi tạo A/B trên Driver, phải dùng BP_ChoiceBoard Object Reference, không chọn Class Reference.

### 5.2. Schema của decision

ST_AddDecision có bốn field:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| Allowed | Boolean | Phép cộng đáp ứng hợp đồng |
| Before | Integer | Tổng nhận vào để đánh giá |
| Next | Integer | Tổng đề xuất nếu được phép, hoặc Before nếu từ chối |
| Reason | Name | OK, BAD_TOTAL, BAD_AMOUNT hoặc CAP |

Sức chứa cố định của bàn thử là 12. Lượng mỗi yêu cầu chỉ được từ 1 đến 4. Đây là luật của ví dụ, không phải giới hạn của Unreal.

### 5.3. Biến trên mỗi BP_ChoiceBoard

Tất cả biến đếm là Integer, mặc định 0. Các biến state không Instance Editable; muốn chạy ca mới phải bắt đầu phiên PIE mới, không sửa giữa phiên để ép qua kiểm tra.

| Biến | Kiểu / mặc định | Vai trò |
|---|---|---|
| BoardId | Name / None, Instance Editable | A hoặc B, chỉ dùng nhận diện bằng chứng |
| Total | Integer / 0 | Tổng điểm đã áp dụng |
| AddCalls | Integer / 0 | Lần vào TryAddCredits |
| AddApplied | Integer / 0 | Số phép cộng đã thành công |
| AddRejected | Integer / 0 | Số lời gọi function bị từ chối |
| RouteAllowed | Integer / 0 | Lần macro đi nhánh Allowed |
| RouteRejected | Integer / 0 | Lần macro đi nhánh Rejected |
| bClosed | Boolean / false | Board không nhận thêm công việc |
| bNoticeBusy | Boolean / false | Một notice đang giữ pending record |
| ActiveId | Name / None | ID notice đang chờ |
| ActiveAmount | Integer / 0 | Lượng đã chốt cho notice |
| NoticeAccepted | Integer / 0 | Job đã vào slot chờ |
| NoticeRejected | Integer / 0 | Yêu cầu event bị từ chối trước chờ |
| NoticeDone | Integer / 0 | Notice đã áp dụng phép cộng |
| NoticeFailed | Integer / 0 | Đã được nhận nhưng phép cộng cuối thất bại |
| NoticeAborted | Integer / 0 | Slot bị kết thúc do Closed trước áp dụng |
| LastNoticeId | Name / None | Notice cuối đã xử lý |
| LastNoticeStatus | Name / None | Done, Failed hoặc Aborted |
| LastNoticeReason | Name / None | OK, CAP hoặc CLOSED của kết quả cuối |
| Trace | Array of String / empty | Bản ghi học tập của đúng instance |

Không để biến Total public rồi cho Driver Set trực tiếp. Driver đi qua API bên dưới; nếu không, số AddApplied không còn chứng minh được đường áp dụng.

### 5.4. Hợp đồng API

| Tên | Loại | Input | Kết quả / trách nhiệm |
|---|---|---|---|
| EvaluateAdd | Function pure | CurrentTotal, Amount: Integer | ST_AddDecision; không sửa biến instance |
| TryAddCredits | Function impure, Public | Amount: Integer | Applied: Bool, NewTotal: Int, Reason: Name |
| RouteAmount | Macro local | Exec In, Amount: Int | Exec Allowed hoặc Rejected; không đổi state |
| SubmitLeft | Function impure, Public | Amount: Int | Macro rồi TryAddCredits; trả kết quả |
| SubmitRight | Function impure, Public | Amount: Int | Nơi dùng macro thứ hai, cùng hợp đồng |
| RequestNotice | Custom event, không replicated | RequestId: Name, Amount: Int | Nhận hoặc từ chối slot; không có return hoàn tất |
| FinishNotice | Function impure, Private | Không | Kiểm và kết thúc slot sau Delay |
| CloseBoard | Function impure, Public | Không | Đóng một chiều trong phiên; không reset pending sớm |
| LogSnapshot | Function impure, Public | Marker: Name | Chụp/append/in trạng thái, không sửa luật |

## 6. Đường function: tính một lần gọi, áp dụng một kết quả

### 6.1. EvaluateAdd không đọc state ẩn

Tạo function EvaluateAdd, bật Pure, thêm hai input Integer và một output ST_AddDecision. Không đặt Set biến instance, Print String, gọi event, timer hoặc node latent trong nó.

Recipe:

```text
EvaluateAdd(CurrentTotal, Amount)
    nếu CurrentTotal < 0 hoặc CurrentTotal > 12:
        return {Allowed=false, Before=CurrentTotal,
                Next=CurrentTotal, Reason=BAD_TOTAL}

    nếu Amount < 1 hoặc Amount > 4:
        return {Allowed=false, Before=CurrentTotal,
                Next=CurrentTotal, Reason=BAD_AMOUNT}

    nếu CurrentTotal + Amount > 12:
        return {Allowed=false, Before=CurrentTotal,
                Next=CurrentTotal, Reason=CAP}

    return {Allowed=true, Before=CurrentTotal,
            Next=CurrentTotal + Amount, Reason=OK}
```

Thứ tự kiểm tra được nêu rõ. Nếu cả tổng và lượng đều sai, Reason là BAD_TOTAL. Nhờ chặn CurrentTotal và Amount trước khi cộng, phép tính trong ca này nằm trong khoảng nhỏ, không dùng ví dụ có nguy cơ tràn Integer rồi hy vọng điều kiện sau sẽ sửa được.

Dựng bằng Branch nối tiếp và Return Node cho từng nhánh. Dùng Make ST_AddDecision với đủ bốn field. Các hằng Name phải đúng chính tả. Không chừa output mặc định chưa nối vì “nhánh đó chắc không tới”.

### 6.2. TryAddCredits là chủ sở hữu mutation

Tạo function impure với Amount và ba output đã nêu. Thêm local BeforeLocal: Integer, DecisionLocal: ST_AddDecision.

```text
TryAddCredits(Amount)
    AddCalls = AddCalls + 1

    nếu bClosed:
        AddRejected = AddRejected + 1
        return {Applied=false, NewTotal=Total, Reason=CLOSED}

    BeforeLocal = Total
    DecisionLocal = EvaluateAdd(BeforeLocal, Amount)

    nếu DecisionLocal.Allowed == false:
        AddRejected = AddRejected + 1
        return {Applied=false, NewTotal=BeforeLocal,
                Reason=DecisionLocal.Reason}

    Total = DecisionLocal.Next
    AddApplied = AddApplied + 1
    return {Applied=true, NewTotal=Total, Reason=OK}
```

Set DecisionLocal là điểm lưu snapshot của kết quả. Sau đó Break ST_AddDecision từ local, không lấy lại EvaluateAdd với Total đang thay đổi.

TryAddCredits không kiểm bNoticeBusy. Đây là lựa chọn có chủ ý: trong lúc một notice chờ, một lời gọi đồng bộ khác vẫn có thể đổi Total. Vì thế, FinishNotice phải dùng TryAddCredits tại thời điểm hoàn tất, không tin quyết định cũ. Ta sẽ thử đúng nhánh này.

Nếu sản phẩm không cho phép đổi Total khi có notice, cần thêm một hợp đồng khóa khác. Không tự thêm khóa ấy vào fixture vì sẽ làm ca thử “nhận trước, hết chỗ sau” không còn đúng đề.

### 6.3. Kết quả function là gì?

Sau pin exec của TryAddCredits, caller được đọc kết quả của lời gọi đồng bộ ấy:

- Applied true nghĩa Total đã tăng theo Amount được chấp nhận.
- Applied false nghĩa lời gọi không đổi Total, Reason giải thích vì sao.
- Nó không nói mọi thông báo hình ảnh, hoạt ảnh hay âm thanh bên ngoài đã xong.
- Output dữ liệu không thay cho một kế hoạch kiểm tra phần việc khác chưa được gọi.

Với Total 10, gọi Amount 3 phải trả false, NewTotal 10, Reason CAP. Không tự giảm Amount xuống 2; hợp đồng của bài là nhận toàn bộ hoặc từ chối, khác kiểu “nhận một phần”.

## 7. Đường macro: rẽ exec không đồng nghĩa áp dụng

### 7.1. Dựng RouteAmount

Trong My Blueprint tạo macro local RouteAmount. Inputs tunnel gồm In: Exec và Amount: Integer. Outputs tunnel gồm Allowed: Exec và Rejected: Exec.

Chỉ dùng phép so sánh và Branch:

```text
Inputs.In
    → Branch(Amount >= 1 AND Amount <= 4)
        True  → Outputs.Allowed
        False → Outputs.Rejected
```

Không thêm Total, Set, Print, Delay, DoOnce hoặc gọi TryAddCredits bên trong. Macro này có một câu hỏi duy nhất: lượng có trong miền 1..4 không?

Lý do để dùng macro ở đây là luyện một node có hai nhánh exec được đặt ngay tại hai nơi dùng. Nếu nhóm ưu tiên API tính toán hơn, hoàn toàn có thể đổi nó thành function pure IsAmountInRange trả Bool rồi Branch ở caller. Đừng dùng macro chỉ để tránh tạo một Boolean.

### 7.2. Hai nơi dùng, hai đường trả về đầy đủ

Trong SubmitLeft và SubmitRight, dùng cùng body sau. Đây là hai function impure, không có latent, nên macro không latent của bài nằm trong context phù hợp.

```text
Function SubmitLeft hoặc SubmitRight(Amount)
    → RouteAmount(Amount)

    Allowed:
        RouteAllowed = RouteAllowed + 1
        → TryAddCredits(Amount)
        → Return đúng Applied, NewTotal, Reason của lời gọi đó

    Rejected:
        RouteRejected = RouteRejected + 1
        → Return Applied=false, NewTotal=Total, Reason=BAD_AMOUNT
```

Nối mỗi output exec đến Return Node tương ứng. Không lấy đường Rejected rồi nối vào một Return mặc định cho thành công.

Hai wrapper khác nhau về vị trí sử dụng macro, không khác luật. Một phiên có thể gọi Left, Right, Left nhưng vẫn đang thao tác cùng Total của một instance. RouteAllowed là số lần qua kiểm tra lượng, không phải tổng điểm, không phải số phép cộng thành công.

### 7.3. Chứng minh giới hạn của nhánh Allowed

Từ baseline mới, gọi TryAddCredits ba lần với 4, 4, 3. Total thành 11. Sau đó gọi SubmitLeft với Amount 2.

Dự đoán:

```text
RouteAmount: Allowed
TryAddCredits: Applied=false, Reason=CAP
Total: vẫn 11
RouteAllowed: 1
RouteRejected: 0
AddCalls: 4
AddApplied: 3
AddRejected: 1
```

Không sửa tên Allowed thành Success để graph “đẹp” hơn. Nếu muốn một nhánh Success, macro phải thật sự thực hiện và trả kết quả nghiệp vụ, kéo theo hợp đồng khác. Trong bài, giữ hai trách nhiệm tách biệt giúp tìm lỗi dễ hơn.

### 7.4. Macro library và latent: hiểu giới hạn trước khi mở rộng

[Using Macro Libraries](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-macro-libraries-in-unreal-engine?application_version=5.6) trình bày cách dùng lại mẫu graph qua thư viện và lưu ý biên dịch lại Blueprint dùng macro sau thay đổi. Bài chưa tạo thư viện, vì đang so sánh local macro trong hai function.

Đừng suy ra mọi macro đều đặt được mọi node ở mọi nơi. Các node bên trong phải hợp với class scope và graph nơi chúng được mở rộng. Macro chứa latent không biến function graph thành một function có thể chờ.

Một phép thử phụ an toàn là **đọc khả năng biên dịch trên bản sao graph thử**, không sửa RouteAmount chính: nếu cần Delay, đưa phần điều phối vào EventGraph hoặc chọn thiết kế phù hợp. Không dùng lỗi compile làm trạng thái cuối của sản phẩm bàn giao.

## 8. Đường custom event: nhận trước, hoàn tất sau

### 8.1. RequestNotice giữ một pending record

Trong EventGraph thêm Custom Event RequestNotice, input RequestId: Name và Amount: Integer. Để không replicated. Khai báo một Delay Duration 0.25 giây; dùng hằng này, không dùng thời lượng âm hoặc không rõ đơn vị.

Recipe đầy đủ:

```text
RequestNotice(RequestId, Amount)
    nếu bClosed:
        NoticeRejected += 1
        LogSnapshot(NOTICE_REJECT_CLOSED)
        kết thúc nhánh

    nếu bNoticeBusy:
        NoticeRejected += 1
        LogSnapshot(NOTICE_REJECT_BUSY)
        kết thúc nhánh

    nếu RequestId == None hoặc Amount < 1 hoặc Amount > 4:
        NoticeRejected += 1
        LogSnapshot(NOTICE_REJECT_INPUT)
        kết thúc nhánh

    bNoticeBusy = true
    ActiveId = RequestId
    ActiveAmount = Amount
    NoticeAccepted += 1
    LogSnapshot(NOTICE_ACCEPT)
    → Delay(0.25)
    → FinishNotice()
```

Ở mỗi nhánh từ chối, dừng exec thực sự: không nối lại vào Delay. Khi nhận, đặt Busy trước khi log. LogSnapshot không gọi lại API, không phát dispatcher, nên trong fixture nó không gây callback tái nhập.

Delay là node latent. [Delay](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/Delay?application_version=5.6) có Duration và Completed; không dùng nó như một hàng đợi nhận mọi yêu cầu trùng. Guard của bàn thử chặn yêu cầu thứ hai trước khi tới cùng Delay đang chờ.

### 8.2. FinishNotice kiểm điều kiện hiện tại

FinishNotice là function impure Private, không chứa Delay. Thêm local FinishId: Name, FinishAmount: Int và local kết quả của TryAddCredits.

```text
FinishNotice()
    nếu bNoticeBusy == false:
        LogSnapshot(FINISH_WITHOUT_SLOT)
        kết thúc, không tăng Done/Failed/Aborted

    FinishId = ActiveId
    FinishAmount = ActiveAmount

    nếu bClosed:
        NoticeAborted += 1
        LastNoticeId = FinishId
        LastNoticeStatus = Aborted
        LastNoticeReason = CLOSED
        ActiveId = None
        ActiveAmount = 0
        bNoticeBusy = false
        LogSnapshot(NOTICE_ABORT)
        kết thúc

    → TryAddCredits(FinishAmount)
    nếu Applied:
        NoticeDone += 1
        LastNoticeStatus = Done
    nếu không:
        NoticeFailed += 1
        LastNoticeStatus = Failed

    LastNoticeId = FinishId
    LastNoticeReason = Reason của TryAddCredits vừa gọi
    ActiveId = None
    ActiveAmount = 0
    bNoticeBusy = false
    LogSnapshot(NOTICE_END)
```

Ghi LastNoticeReason của lời gọi TryAddCredits vào bản log kết quả để phân biệt CAP với các lỗi khác; nhánh abort ghi CLOSED. Trong ca đã nhận và chưa đóng của bài, Amount chốt hợp lệ nhưng Total có thể hết chỗ trước khi Delay tiếp tục. “NoticeAccepted 1” không có nghĩa “NoticeDone 1”.

Không gọi FinishNotice từ Driver để ép có kết quả sớm. Access Private và đường duy nhất sau Delay giúp giữ ranh giới này. Nếu debugger hiện FINISH_WITHOUT_SLOT, điều tra graph gọi sai hoặc guard bị phá, không cộng bù số liệu.

### 8.3. CloseBoard là đóng một chiều, không phải reset

```text
CloseBoard()
    bClosed = true
    LogSnapshot(CLOSE)
```

Không xóa ActiveId hay đặt bNoticeBusy false ở đây. Nếu latent continuation còn chạy trong cùng phiên, FinishNotice thấy Closed và abort đúng pending record. Không có lệnh OpenBoard trong bài; sau khi đóng, muốn ca khác phải dừng PIE và bắt đầu baseline mới.

Ở Event EndPlay, chỉ đặt bClosed true nếu cần chặn thêm đường gọi trong logic dọn của chính Actor. Không trông đợi Delay sẽ gọi Completed sau khi World hoặc Actor đã kết thúc. Ca thử đóng logic giữ Actor sống; nó **khác** ca dừng PIE hoặc destroy Actor.

Cơ chế này không phải giải pháp tổng quát cho hủy tác vụ. Một hệ thống cần cancel chủ động và dùng lại slot ngay thường cần timer handle hoặc task/generation được quản lý theo vòng đời. Đó là điều kiện phải đổi thiết kế, không phải thêm một Set Busy false vào ca đang có.

### 8.4. Làm sao caller biết đã xong?

Bàn thử ghi snapshot ở NOTICE_END hoặc NOTICE_ABORT và trạng thái LastNoticeStatus. Không dùng output của RequestNotice để báo hoàn tất.

Nếu phần khác cần nhận thông báo, có thể thiết kế một Event Dispatcher riêng với payload ID và kết quả. Khi đó phải bind đúng instance, tránh bind lặp, cấp snapshot ban đầu nếu cần và unbind đúng handler theo vòng đời. Một custom event được đặt tên OnNoticeDone nhưng chưa được nối/bind/gọi không tự là hệ thống quan sát.

[Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) là điểm đọc tiếp cho nhánh mở rộng ấy. Fixture chính cố ý không có callback bên ngoài để các số đếm và thứ tự dễ kiểm chứng.

## 9. Dựng Driver và bằng chứng của từng lượt

### 9.1. LogSnapshot ghi những gì?

Tạo function impure LogSnapshot(Marker: Name). Dùng Format Text hoặc ghép String rồi Add vào Trace, sau đó Print String với Print to Log bật. Nội dung một dòng tối thiểu:

```text
Board=<nhãn đã gán> Marker=<Marker>
Total=<Total> AddCalls=<AddCalls>
AddApplied=<AddApplied> AddRejected=<AddRejected>
RouteAllowed=<RouteAllowed> RouteRejected=<RouteRejected>
Closed=<bClosed> Busy=<bNoticeBusy>
Active=<ActiveId>/<ActiveAmount>
Accepted=<NoticeAccepted> Rejected=<NoticeRejected>
Done=<NoticeDone> Failed=<NoticeFailed> Aborted=<NoticeAborted>
Last=<LastNoticeId>/<LastNoticeStatus>/<LastNoticeReason>
```

Dùng BoardId đã gán A và B trong dòng bằng chứng, thay vì phụ thuộc tên object runtime. Chỉ cho ID ấy phục vụ đối chiếu; không dùng nó thay cho object reference. LastNoticeReason còn None trước lần kết thúc đầu, thành OK khi Done, CAP khi Failed do hết chỗ và CLOSED khi Aborted.

Trace là dữ liệu quan sát. Không đọc lại số dòng để quyết định có được cộng điểm hay không. Việc bật/tắt Print String không được đổi luật.

### 9.2. BP_ChoiceDriver

Thêm:

- A, B: BP_ChoiceBoard Object Reference, Instance Editable.
- CaseId: Integer, Instance Editable.
- Một Custom Event RunChosenCase được gọi từ Event BeginPlay.
- Một function kiểm ref hoặc Branch IsValid cho cả A/B trước mọi đường gọi.

Không đặt chạy đồng thời hai Driver trong cùng Level. Không có ResetRuntime giữa các ca. Dừng PIE, đổi CaseId và bắt đầu lại để mặc định của từng instance trở về baseline.

Với mỗi lượt:

1. Driver xác nhận A/B hợp lệ và không cùng một reference.
2. Gọi A.LogSnapshot(BASE_A) và B.LogSnapshot(BASE_B).
3. Chạy đúng một nhánh Switch on Int theo CaseId.
4. Chụp kết quả ngay của caller khi đề yêu cầu.
5. Đợi dấu kết thúc riêng của Board cho ca latent.
6. Đối chiếu B luôn không đổi trừ ca cố ý dùng B.
7. Lưu trace thực tế riêng với bảng dự đoán.

Trong các đoạn recipe, “ghi output” nghĩa nối output function vào biến local của một helper function Driver hoặc Print String của đúng lời gọi. Không nối dữ liệu cũ của node trước sang lời gọi mới rồi gọi nó là kết quả hiện tại.

### 9.3. Bảng tổng các ca

Mọi hàng bắt đầu từ Total 0, counters 0, Closed false, Busy false, trừ các bước chuẩn bị nằm **bên trong chính ca đó**.

| CaseId | Mục đích | Chuỗi thao tác trên A | Điểm quan sát chính |
|---|---|---|---|
| 1 | Function immediate | TryAdd 2, 4, 0, 4, 3 | Kết quả từng lời gọi và Total cuối |
| 2 | Hai nơi dùng macro | SubmitLeft 2; SubmitRight 0; SubmitRight 4 | RouteRejected khác AddRejected |
| 3 | Macro Allowed chưa phải thành công | TryAdd 4, 4, 3; SubmitLeft 2 | CAP sau Allowed |
| 4 | Custom event có continuation | RequestNotice N1/3; LogSnapshot AFTER_NOTICE_CALL | Busy true trước, Done sau |
| 5 | Yêu cầu trùng khi đang chờ | RequestNotice N1/3; RequestNotice N2/2 | Một slot, không ghi đè N1 |
| 6 | Điều kiện đổi trong lúc chờ | RequestNotice N1/3; TryAdd 4, 4, 2 | Được nhận nhưng cuối cùng Failed |
| 7 | Đóng logic trước continuation | RequestNotice N1/3; CloseBoard | Abort, không TryAdd |
| 8 | Hai instance độc lập | A.RequestNotice NA/2; B.TryAdd 4 | State/counters riêng |
| 9 | Pure decision không mutation | EvaluateAdd 2/3, 10/3, -1/2 | Chỉ output decision; Total vẫn 0 |
| 10 | Event input bị từ chối | RequestNotice None/3; RequestNotice N0/0 | Không tạo slot, không Delay |

## 10. Đọc từng ca và tránh kết luận quá mức

### 10.1. Case 1: function trả kết quả theo từng bước

| Bước | Amount | Applied | NewTotal | Reason | Total sau bước |
|---|---:|---|---:|---|---:|
| 1 | 2 | true | 2 | OK | 2 |
| 2 | 4 | true | 6 | OK | 6 |
| 3 | 0 | false | 6 | BAD_AMOUNT | 6 |
| 4 | 4 | true | 10 | OK | 10 |
| 5 | 3 | false | 10 | CAP | 10 |

Cuối ca: AddCalls 5, AddApplied 3, AddRejected 2. Mọi notice counter và route counter vẫn 0. B vẫn baseline.

Phép kiểm có ích là Applied 3 lần nhưng Total 10, nên số lần thành công không đồng nghĩa tổng lượng. Giữ cả hai thông tin, đừng đổi tên AddApplied thành Points.

### 10.2. Case 2 và 3: macro điều hướng tại nơi sử dụng

Case 2:

- Left 2 đi Allowed, TryAdd thành công, Total 2.
- Right 0 đi Rejected, không gọi TryAdd, Total 2.
- Right 4 đi Allowed, TryAdd thành công, Total 6.

Cuối ca: RouteAllowed 2, RouteRejected 1; AddCalls 2, AddApplied 2, AddRejected 0.

Case 3:

- Ba function trực tiếp đưa Total tới 11.
- Macro cho Amount 2 qua Allowed.
- TryAdd từ chối CAP; Total giữ 11.

Nếu case 3 cho thấy RouteAllowed 1 và AddApplied tăng thêm 1, lỗi nằm ở luật commit hoặc cách nối return, không phải vì macro “không đúng loại”.

### 10.3. Case 4: thứ tự caller và completion

Ngay sau gọi RequestNotice N1/3, Driver chụp AFTER_NOTICE_CALL. Dự đoán:

```text
Total=0 AddCalls=0
Busy=true Active=N1/3
Accepted=1 Rejected=0
Done=0 Failed=0 Aborted=0
```

Khi continuation đã đi qua FinishNotice:

```text
Total=3 AddCalls=1 AddApplied=1 AddRejected=0
Busy=false Active=None/0
Accepted=1 Rejected=0
Done=1 Failed=0 Aborted=0
Last=N1/Done/OK
```

Delay 0.25 không có nghĩa frame hoàn tất chính xác ở thời điểm đồng hồ 0.250000. Tiêu chí là mốc sự kiện, dữ liệu và quan hệ thứ tự. Nếu game bị pause hoặc session dừng, ghi rõ điều kiện chứ không tự tăng Done để khớp bảng.

### 10.4. Case 5: Busy giữ pending record không bị ghi đè

Hai lời gọi event được nối liên tiếp, không chèn Delay giữa chúng.

Sau hai lời gọi: Active vẫn N1/3, Accepted 1, Rejected 1. N2 không có quyền thay ActiveAmount. Khi kết thúc, Total 3, Done 1, Last N1/Done.

Đừng cho phép lời gọi N2 ghi ActiveId trước khi kiểm Busy. Nếu làm vậy, Delay của N1 có thể áp dụng dữ liệu N2, trong khi log gọi đó là một job khác.

### 10.5. Case 6: Accepted khác Applied

RequestNotice nhận lượng 3 khi Total 0. Ngay sau lời gọi, Driver thực hiện TryAdd 4, 4, 2, nên Total thành 10 trước continuation.

Sau FinishNotice:

- NoticeAccepted 1.
- NoticeDone 0.
- NoticeFailed 1.
- NoticeAborted 0.
- AddCalls 4, AddApplied 3, AddRejected 1.
- Total 10, Last N1/Failed, Busy false.
- Lời gọi TryAdd cuối trả CAP, không làm tổng thành 13.

Đây không phải race đa luồng. Nó là thay đổi hợp lệ giữa thời điểm nhận và thời điểm áp dụng. Custom event không tự giải quyết vấn đề ấy, nhưng ranh giới nhận/hoàn tất rõ làm nó quan sát được.

### 10.6. Case 7: đóng logic, không ép completion sau EndPlay

Ngay sau nhận N1/3, CloseBoard đặt Closed true. Không có lệnh mở lại. Khi continuation chạy trong phiên còn sống:

- Total 0.
- AddCalls, AddApplied, AddRejected đều 0.
- NoticeAccepted 1, NoticeRejected 0.
- NoticeDone 0, NoticeFailed 0, NoticeAborted 1.
- Active None/0, Busy false, Last N1/Aborted.

Nếu người thử bấm Stop PIE trước continuation, kết quả của ca này không còn đủ. Ghi NOT RUN hoặc BLOCKED cho phần cuối, chạy lại đúng nhánh giữ World sống. Đừng ghi Aborted 1 chỉ vì Actor đã biến mất.

### 10.7. Case 8: state của hai instance không trộn nhau

A nhận NA/2, B gọi function với 4.

- B trả ngay Total 4; AddCalls 1, AddApplied 1, mọi notice counter 0.
- A ở mốc ngay sau gọi có Total 0, Busy true.
- Sau continuation, A Total 2, Done 1; B vẫn 4.

Nếu A Total thành 6, tìm Target bị nối sai hoặc một biến dùng chung ngoài fixture. Không kết luận macro hay event mặc nhiên tạo “global state”.

### 10.8. Case 9 và 10: đọc kết quả không tạo công việc

Case 9 gọi EvaluateAdd với input tường minh, không nối tới TryAdd:

| Input CurrentTotal / Amount | Allowed | Before | Next | Reason |
|---|---|---:|---:|---|
| 2 / 3 | true | 2 | 5 | OK |
| 10 / 3 | false | 10 | 10 | CAP |
| -1 / 2 | false | -1 | -1 | BAD_TOTAL |

A.Total vẫn 0; AddCalls vẫn 0. Giá trị Before -1 trong decision là dữ liệu input của phép tính, không có nghĩa state thật của Board đã thành -1.

Case 10 có hai yêu cầu sai. NoticeRejected 2, NoticeAccepted 0, Busy false, Active None/0. Không có continuation để chờ. Nếu log xuất hiện NOTICE_END, có đường exec từ nhánh sai đang nối nhầm vào Delay.

## 11. Nghiệm thu, bàn giao và lý do chọn thiết kế

### 11.1. Bộ đầu ra đủ để người khác đối chiếu

Bàn giao gồm:

1. Asset BP_ChoiceBoard với ba cơ chế được đặt tên đúng.
2. ST_AddDecision và BP_ChoiceDriver có A/B rõ.
3. Map riêng có hai Board và một Driver.
4. Ảnh graph của EvaluateAdd/TryAdd, RouteAmount ở hai wrapper và RequestNotice/FinishNotice.
5. Trace của từng CaseId, mỗi ca chạy từ PIE mới.
6. Bảng expected/observed có trạng thái thật.
7. Ghi phiên bản engine, ngày thử, World/session và điều kiện pause/dừng nếu có.

Mẫu phiếu dưới đây **chưa phải báo cáo đã chạy**:

```json
{
  "fixture": "ChoiceBoardLab",
  "engineVersion": "record-from-test-machine",
  "scope": "local single-player PIE, one Driver, A and B distinct",
  "assets": {
    "map": "/Game/ChoiceBoardLab/L_ChoiceBoardLab",
    "board": "/Game/ChoiceBoardLab/BP_ChoiceBoard",
    "driver": "/Game/ChoiceBoardLab/BP_ChoiceDriver",
    "decision": "/Game/ChoiceBoardLab/ST_AddDecision"
  },
  "instances": {
    "A": {"actorLabel": "Board_A", "BoardId": "A", "class": "/Game/ChoiceBoardLab/BP_ChoiceBoard"},
    "B": {"actorLabel": "Board_B", "BoardId": "B", "class": "/Game/ChoiceBoardLab/BP_ChoiceBoard"}
  },
  "executionStatus": "NOT RUN",
  "caseStatus": {
    "CB-R1": "NOT RUN", "CB-R2": "NOT RUN", "CB-R3": "NOT RUN",
    "CB-R4": "NOT RUN", "CB-R5": "NOT RUN", "CB-R6": "NOT RUN",
    "CB-R7": "NOT RUN", "CB-R8": "NOT RUN", "CB-R9": "NOT RUN",
    "CB-R10": "NOT RUN"
  },
  "expectedIndependentRuns": {
    "CB-R1": {"A": {"Total": 10, "AddCalls": 5, "AddApplied": 3, "AddRejected": 2}},
    "CB-R2": {"A": {"Total": 6, "RouteAllowed": 2, "RouteRejected": 1, "AddCalls": 2, "AddApplied": 2, "AddRejected": 0}},
    "CB-R3": {"A": {"Total": 11, "RouteAllowed": 1, "RouteRejected": 0, "AddCalls": 4, "AddApplied": 3, "AddRejected": 1}},
    "CB-R4": {
      "afterCallA": {"Total": 0, "bNoticeBusy": true, "ActiveId": "N1", "ActiveAmount": 3, "NoticeAccepted": 1, "NoticeDone": 0},
      "finalA": {"Total": 3, "AddCalls": 1, "NoticeDone": 1, "NoticeFailed": 0, "bNoticeBusy": false, "LastNoticeId": "N1", "LastNoticeReason": "OK"}
    },
    "CB-R5": {"finalA": {"Total": 3, "NoticeAccepted": 1, "NoticeRejected": 1, "NoticeDone": 1, "LastNoticeId": "N1"}},
    "CB-R6": {"finalA": {"Total": 10, "AddCalls": 4, "AddApplied": 3, "AddRejected": 1, "NoticeDone": 0, "NoticeFailed": 1, "LastNoticeReason": "CAP"}},
    "CB-R7": {"finalA": {"Total": 0, "AddCalls": 0, "NoticeAccepted": 1, "NoticeAborted": 1, "LastNoticeReason": "CLOSED", "bNoticeBusy": false}},
    "CB-R8": {
      "finalA": {"Total": 2, "NoticeDone": 1, "LastNoticeId": "NA"},
      "finalB": {"Total": 4, "AddCalls": 1, "AddApplied": 1, "NoticeAccepted": 0}
    },
    "CB-R9": {
      "decisions": [
        {"Allowed": true, "Before": 2, "Next": 5, "Reason": "OK"},
        {"Allowed": false, "Before": 10, "Next": 10, "Reason": "CAP"},
        {"Allowed": false, "Before": -1, "Next": -1, "Reason": "BAD_TOTAL"}
      ],
      "A": {"Total": 0, "AddCalls": 0}
    },
    "CB-R10": {"A": {"Total": 0, "NoticeRejected": 2, "NoticeAccepted": 0, "bNoticeBusy": false, "ActiveId": "None", "ActiveAmount": 0}}
  },
  "observed": null,
  "evidence": []
}
```

Mã CB-R1 tới CB-R10 ánh xạ trực tiếp CaseId 1 tới 10; mỗi mã là **một phiên PIE mới**, không nối các expected trong JSON thành một chuỗi. Các field không liệt kê vẫn phải được đối chiếu theo bảng và snapshot đầy đủ ở mục 9–10. Trước mỗi lượt, A/B phải hợp lệ, khác reference và ở baseline; nhãn trong phiếu không thay cho kiểm danh tính thực tế. B giữ baseline ở mọi ca trừ CB-R8.

Khi có kết quả, lưu observed của lần chạy ấy cùng trace, output function và marker caller/completion tương ứng. Không thay expected để biến một lỗi thành PASS. Một lần thiếu dấu cuối do Stop PIE không chứng minh Aborted; giữ phần đó NOT RUN và chạy lại đúng điều kiện. Nếu node/class/graph không tương thích hoặc ref không hợp lệ, ghi BLOCKED kèm phiên bản và vị trí chặn. Nếu bằng chứng trái hợp đồng, ghi FAIL và dừng nghiệm thu phần liên quan; chỉ công nhận PASS khi trace, danh tính, output và counters cùng khớp. Các trạng thái trong mẫu chưa được chạy nên vẫn NOT RUN, observed vẫn null.

### 11.2. Tiêu chí chấp nhận

| Mã | Given — đầu vào đã chốt | When — bước hoặc nguồn kiểm | Then — bằng chứng đạt |
|---|---|---|---|
| CB-01 | CB-R9, A còn baseline | Đánh giá ba cặp input tường minh | Ba decision khớp mục 10.8; A.Total và AddCalls vẫn 0 |
| CB-02 | CB-R1, Total và counters 0 | Gọi chuỗi 2, 4, 0, 4, 3 | Từng Applied/NewTotal/Reason khớp bảng; cuối Total 10, Calls 5, Applied 3, Rejected 2 |
| CB-03 | CB-R2, hai wrapper dùng RouteAmount | Left 2, Right 0, Right 4 | Route 2/1; AddCalls 2, Total 6; nhánh Rejected không vào TryAdd |
| CB-04 | CB-R3 đã chuẩn bị Total 11 trong cùng ca | SubmitLeft(2) đi Allowed | TryAdd trả CAP; Total 11 và AddRejected 1, không coi route là thành công |
| CB-05 | CB-R4 nhận N1/3 khi A.Total 0 | Driver ghi AFTER_NOTICE_CALL trong đường đồng bộ | Busy true, Active N1/3, Accepted 1, Total và Done đều 0 |
| CB-06 | CB-R4 giữ Actor/World sống | Delay tiếp tục tới NOTICE_END | Total 3, Done 1, Last N1/Done/OK, Busy false và pending được xóa |
| CB-07 | CB-R5 có N1/3 đang giữ slot | Gửi N2/2 ngay sau đó rồi chờ N1 | Rejected 1; pending không bị ghi đè; cuối Total 3, Last vẫn N1 |
| CB-08 | CB-R6 nhận N1/3 rồi TryAdd 4, 4, 2 | FinishNotice kiểm lại sau chờ | Failed 1, Done 0, Total 10, AddCalls 4, Reason CAP; không nhận một phần |
| CB-09 | CB-R7 giữ phiên còn sống sau CloseBoard | Continuation chạy qua nhánh Closed | Aborted 1, Reason CLOSED, Total và AddCalls 0; Stop PIE sớm không thay được bằng chứng này |
| CB-10 | CB-R8, A và B khác reference | A chờ NA/2, B cộng 4 | Cuối A.Total 2/Done 1; B.Total 4 và notice counters 0 |
| CB-11 | CB-R10, chưa có pending | Gửi None/3 và N0/0 | Rejected 2, Accepted 0, Busy false, không có NOTICE_END |
| CB-12 | Các graph và caller được bàn giao | Đọc context và Compile Blueprint liên quan | Function không chứa latent; macro local chỉ dùng trong context hợp lệ, Driver gọi wrapper trên đúng Target |
| CB-13 | Fixture một phiên local, không lưu game | Đọc scope và cấu hình event | Event không replicated; báo cáo không suy RPC, đồng bộ mạng hoặc persistence từ kết quả local |
| CB-14 | Mười ca chạy độc lập, mẫu observed còn null | Đối chiếu từng trace với phiếu | Mỗi PASS có bằng chứng cùng ca/instance; sai thì FAIL, thiếu điều kiện thì BLOCKED, chưa thử thì NOT RUN |

### 11.3. Vì sao không chọn một cơ chế cho cả ba?

- **Decision tách khỏi mutation:** có thể tự giải case 9 từ input. Nếu gọi pure function mà state đổi, lỗi bị phát hiện ngay thay vì ẩn trong giao diện.
- **Macro chỉ định tuyến:** hai nơi dùng có cùng câu hỏi nhỏ, còn luật sức chứa nằm ở TryAdd. Case 3 chứng minh rõ nhánh local không đại diện toàn bộ nghiệp vụ.
- **Function áp dụng trả kết quả:** caller có Applied và Reason trong cùng lời gọi, không phải đoán từ màu bảng hoặc số dòng log.
- **Custom event điều phối chờ:** nó giữ ranh giới Accepted/Done/Failed/Aborted, thay vì gán Done ngay khi gọi.
- **Một pending slot mỗi instance:** tránh phải giả vờ một biến ActiveAmount có thể giữ nhiều yêu cầu. Đổi yêu cầu sản phẩm thì đổi thiết kế quản lý job.
- **Đóng một chiều:** ngăn lỗi completion cũ áp dụng sang slot mới trong ví dụ đơn giản. Muốn mở lại/cancel nhanh cần token và cơ chế khác.
- **Log không gọi callback bên ngoài:** giữ bàn thử tránh tái nhập do người quan sát. Khi thêm dispatcher thật, phải xét lại thứ tự công bố và Busy.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Điều cần kiểm / hệ quả | Cách sửa và bằng chứng cần có |
|---|---|---|
| Caller ghi Done ngay sau RequestNotice | Nhầm điểm gọi với completion; UI báo xong khi Total còn 0 | Đọc LastNoticeStatus hoặc nhận completion riêng; case 4 phải còn Done 0 ở AFTER_NOTICE_CALL |
| Pure EvaluateAdd tăng AddCalls | Query có side effect; số lần graph cần dữ liệu làm đổi counters | Chuyển mutation về TryAdd; case 9 phải giữ AddCalls 0 |
| Output Next dùng Total sống sau Set | Pure đọc state mới; output có thể tính thêm lần nữa nên caller nhận số không thuộc quyết định vừa commit | Chốt BeforeLocal/DecisionLocal trước mutation; đối chiếu case 1 |
| RouteAmount.Allowed nối trực tiếp vào “Success” | Bỏ qua CAP; caller tưởng mọi lượng hợp lệ đều được nhận | Gọi TryAdd và đọc Applied; case 3 phải bị CAP |
| Nhánh Rejected vẫn đi vào Delay | Yêu cầu sai tạo job; counters từ chối và hoàn tất cùng tăng | Dừng exec tại nhánh; case 10 không có NOTICE_END |
| N2 thay ActiveId trước kiểm Busy | Continuation N1 dùng payload N2, mất danh tính yêu cầu | Guard trước mọi Set pending; case 5 Last phải là N1 |
| Close đặt Busy false rồi cho nhận job mới | Completion cũ có thể xử lý pending record mới | Giữ đóng một chiều trong bài; hệ thống mở lại cần token/handle riêng |
| Thêm Delay vào macro rồi đặt nó trong function | Đóng gói không loại bỏ hạn chế của graph gọi | Tách điều phối sang EventGraph, giữ RouteAmount chính không latent; compile lại các nơi dùng |
| Driver gọi macro trên A như gọi function | Macro không phải phương thức runtime Public; caller không có một API từ xa đúng Target để nhận kết quả | Driver gọi SubmitLeft/SubmitRight, macro nằm trong graph class |
| Dùng biến class làm local nháp cho mọi thao tác | Input của công việc đang chờ có thể bị ghi đè | Dùng local trong function và slot riêng có Busy cho phần chờ |
| Dùng Delay như hàng đợi | Lời gọi trùng có thể không tạo continuation mong muốn | Từ chối trước Delay hoặc thiết kế queue thật; không tăng Accepted khi chưa giữ được job |
| Dừng PIE rồi vẫn ghi Aborted 1 | Không có bằng chứng continuation; một phiên đã kết thúc bị báo nhầm thành ca CloseBoard đạt | Chạy lại case 7 giữ World sống, Stop PIE là tình huống riêng |
| A và B cùng tăng | Ref Target hoặc Driver bị nối sai, không phải class tự chia sẻ counter | Kiểm A != B, dùng snapshot cả hai ở case 8 |
| Event tự “replicate” theo tên | Không có hợp đồng mạng; client/server state có thể lệch | Để không replicated trong bài; mạng là thiết kế và kiểm thử riêng |
| Macro library đã sửa nhưng caller vẫn như cũ | Client Blueprint chưa được compile theo thay đổi | Compile thư viện và các nơi dùng, kiểm compile log và chạy lại ca liên quan |
| Chọn macro vì nghĩ chắc nhanh hơn | Không có phép đo; code mở rộng ở nhiều nơi làm chi phí bảo trì tăng mà chưa chứng minh giảm thời gian chạy | Chọn theo hợp đồng trước; chỉ kết luận hiệu năng sau đo đúng workload |

## 13. Bài thực hành

Các bài sau có đủ dữ kiện riêng, không yêu cầu người học nhớ số liệu từ một ca khác.

### Bài 1. Chọn cơ chế từ yêu cầu

Một bảng hướng dẫn có ba yêu cầu:

- Tính phần trăm đã xem từ Viewed và Required, không sửa dữ liệu.
- Rẽ luồng sang HasContent hoặc Empty theo Boolean trong hai graph của cùng class.
- Bật đèn gợi ý sau một bước chờ, rồi thông báo kết thúc với ID.

Chọn cơ chế cho từng yêu cầu. Nêu dữ liệu đi vào, kết quả đi ra và điều kiện nào khiến bạn đổi lựa chọn. Đừng chỉ trả lời tên node.

### Bài 2. Function có kết quả ngay nhưng không nhận một phần

Tạo một Board có Total 7, sức chứa 12, lượng hợp lệ 1..4. Gọi TryAddCredits lần lượt với 4, 2, -1, 1. Không có notice và Closed false.

Tính Applied, NewTotal, Reason từng lần, Total cuối, số phép áp dụng và số lần từ chối. Tất cả counters bắt đầu 0 ở đầu bài.

### Bài 3. Tách macro route khỏi kết quả áp dụng

Một Board đang Total 12. Chỉ gọi SubmitLeft(1), rồi SubmitRight(0). Các route/add counters ban đầu 0; Closed false.

Tính RouteAllowed, RouteRejected, AddCalls, AddApplied, AddRejected và Total cuối. Giải thích tại sao một lời gọi không tới TryAdd.

### Bài 4. Event đã nhận nhưng không hoàn tất thành công

Một Board Total 0 nhận RequestNotice J7/4. Ngay sau lời gọi, caller gọi TryAddCredits(4), rồi TryAddCredits(4), rồi TryAddCredits(1). Không đóng Board; không có lời gọi khác.

Tính trạng thái ngay sau nhận, ngay trước continuation và sau FinishNotice. Phân biệt NoticeAccepted với NoticeDone/Failed, tính tổng AddCalls và Total cuối.

### Bài 5. Đọc một thiết kế đóng sai

Một thiết kế giữ ActiveAmount trong biến instance. Khi Request A/3 đang chờ, Close đặt Busy false và xóa ActiveId nhưng cho phép nhận B/2 ngay. Continuation cũ của A vẫn gọi FinishNotice đọc các biến instance hiện tại.

Nêu ít nhất ba điều chưa có bằng chứng đúng, mô tả một lỗi có thể xảy ra và đưa hai hướng sửa khác nhau: một hướng giữ giới hạn đơn giản của bài, một hướng đáp ứng thật nhu cầu cancel/rerun.

### Bài 6. Macro chứa Delay được chuyển chỗ dùng

Một macro M_Notice ở Actor EventGraph có Delay rồi Print. Đồng đội muốn đặt M_Notice vào function ComputeLabel để trả Text ngay. Người đó cũng định dùng tên event “ServerShow” để gọi trên mọi máy.

Viết phản hồi kỹ thuật ngắn: hai suy luận nào không đúng, nên tách phần tính Text và phần điều phối thế nào, và cần kiểm điều gì trước khi nói mạng hoạt động.

## 14. Câu hỏi tự kiểm tra

### 14.1. Tự kiểm tra khái niệm

1. Function pure trả về 5 có chứng minh biến Total trong Actor đã thành 5 không? Cần biết thêm gì?
2. Macro có hai exec output có bắt buộc cả hai chạy mỗi lần không? Ai quyết định nhánh được đi?
3. Custom event không có Delay có bắt buộc phải hoàn tất ở một frame sau không?
4. Tại sao local variable của TryAdd phù hợp cho BeforeLocal nhưng không phù hợp làm kho job chờ?
5. RequestNotice có thể được nhận rồi Failed mà không có bug đa luồng không? Cho một nguyên nhân trong bàn thử.
6. Vì sao đổi Busy về false khi đóng không phải luôn là cleanup an toàn?
7. Custom event và Event Dispatcher khác nhau ở trách nhiệm nào khi một caller cần biết đã hoàn tất?
8. Kết quả case 8 đúng có đủ chứng minh các node đã replicate qua mạng chưa?

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Phần trăm phù hợp function pure có input và output số; phải định nghĩa Required bằng 0 trước khi chia. Mẫu hai nhánh có thể là macro không trạng thái, hoặc function Bool + Branch nếu muốn API dữ liệu. Việc chờ thuộc điều phối EventGraph/custom event, còn kết thúc phải có ID/kết quả qua trạng thái hoặc thông báo riêng. Nếu rẽ nhánh cần caller khác class, macro local không phải API runtime; nếu cần nhiều job chờ, một slot không còn đủ.

**Bài 2.** Lần 4: true, NewTotal 11, OK. Lần 2: false, 11, CAP. Lần -1: false, 11, BAD_AMOUNT. Lần 1: true, 12, OK. Cuối Total 12, AddCalls 4, AddApplied 2, AddRejected 2. Không nhận một phần của lượng 2; chỉ lời gọi cuối nhận đúng 1.

**Bài 3.** SubmitLeft(1) đi Allowed, tăng RouteAllowed 1 rồi TryAdd bị CAP. SubmitRight(0) đi Rejected, RouteRejected 1, không gọi TryAdd. Cuối AddCalls 1, AddApplied 0, AddRejected 1, Total 12. Macro chỉ xác nhận miền lượng, nên Allowed không phải thành công nghiệp vụ.

**Bài 4.** Ngay sau nhận: Busy true, Active J7/4, Accepted 1, Total 0, AddCalls 0. Ba function tiếp theo đưa Total 4, 8, 9; AddCalls 3, AddApplied 3. Continuation thử thêm 4 vào 9, bị CAP. Cuối Total 9, AddCalls 4, AddApplied 3, AddRejected 1, NoticeAccepted 1, Done 0, Failed 1, Aborted 0, Busy false và Last J7/Failed. Được giữ slot không đặt trước sức chứa.

**Bài 5.** Chưa có bằng chứng danh tính job cũ, quyền ghi pending mới và completion đúng job. A có thể đọc ActiveAmount 2 của B, áp dụng nhầm và công bố sai ID, hoặc clear slot khi B vẫn còn chờ. Hướng đơn giản: Close một chiều, không cho slot mới trong cùng phiên, giữ Busy/pending tới nhánh abort. Hướng đáp ứng cancel/rerun: tạo token/generation theo job, cơ chế hủy phù hợp, continuation đối chiếu token và owner còn hợp lệ; pending của B không bị A xóa. Cần kiểm cả callback cũ và request mới, không chỉ đổi tên biến.

**Bài 6.** Macro không bỏ được giới hạn latent của function graph; tên ServerShow không tạo RPC. ComputeLabel chỉ tính và trả Text đồng bộ. Custom event ở context phù hợp giữ phần chờ và phát kết quả riêng khi hoàn tất. Mạng cần loại RPC, actor ownership/replication và thử nhiều vai trò/máy đúng điều kiện; bài cục bộ này chưa chứng minh điều đó.

</details>

<details>
<summary>Đáp án cho tám câu tự kiểm tra</summary>

1. **Không.** Phải biết đó là output phép tính hay state được ghi qua TryAdd. Case 9 trả Next 5 nhưng Total vẫn 0 vì không có đường mutation.
2. **Không.** Dây exec và điều kiện bên trong macro quyết định. RouteAmount của bài chỉ đi một nhánh cho mỗi input; số tunnel không tự tạo hai lần thực thi.
3. **Không.** Một event chỉ có phần đồng bộ có thể thực hiện ngay trong đường gọi. Bước latent mới tạo phần tiếp tục về sau; tên event không xác định lịch.
4. **Vì BeforeLocal chỉ thuộc một lời gọi đồng bộ.** Job đang chờ cần dữ liệu tồn tại cùng owner và danh tính qua khoảng chờ. Đưa tất cả vào biến instance lại cần guard tránh caller khác ghi đè.
5. **Có.** Total có thể được function khác tăng từ 0 lên 10 trong khi lượng 3 đang chờ. FinishNotice kiểm lại và bị CAP, dù Accepted đã tăng trước đó.
6. **Vì continuation cũ có thể còn tồn tại.** Nếu slot được tái sử dụng, nó có thể đọc hoặc clear dữ liệu job mới. Cleanup phải thu hồi quyền hành động của việc cũ, không chỉ đổi cờ.
7. **Custom event là một điểm vào được gọi.** Dispatcher cho phép thông báo tới các handler đã bind. Muốn báo xong cần payload và lifecycle binding rõ; đặt tên OnDone cho một custom event chưa được gọi/bind không tạo thông báo.
8. **Không.** Case 8 chỉ có hai instance trong một phiên local. Đúng Target và state độc lập không phải bằng chứng truyền dữ liệu hay thực thi RPC qua mạng.

</details>

## 15. Checklist nghiệm thu lựa chọn thiết kế

- [ ] Viết được câu hỏi mà mỗi function, macro và event trả lời.
- [ ] EvaluateAdd chỉ tính từ input và không sửa state, log hoặc tạo công việc.
- [ ] TryAddCredits là đường duy nhất ghi Total, trả Applied/NewTotal/Reason rõ.
- [ ] BeforeLocal và DecisionLocal được chốt trước khi ghi Total.
- [ ] RouteAmount không có state/latent ẩn; Allowed chỉ mang nghĩa đã quy định.
- [ ] Cả SubmitLeft và SubmitRight nối đầy đủ nhánh Allowed/Rejected tới Return.
- [ ] Custom event có nguồn gọi và Target cụ thể, không dựa vào tên để tự kích hoạt.
- [ ] Caller không coi pin exec sau RequestNotice là completion.
- [ ] Busy được kiểm trước mọi Set pending, yêu cầu bị từ chối không tới Delay.
- [ ] FinishNotice kiểm Closed và sức chứa hiện tại, ghi Done/Failed/Aborted đúng nhánh.
- [ ] Close không mở lại slot trong phiên của fixture; Stop PIE không bị ghi thành abort đã quan sát.
- [ ] A/B là hai reference khác nhau và case 8 chứng minh state riêng.
- [ ] Không đưa macro latent vào function hoặc bỏ qua graph/class context.
- [ ] Không bật replication hoặc tuyên bố có RPC chỉ vì tên event.
- [ ] Compile mọi Blueprint liên quan sau sửa signature/macro và xử lý lỗi thực sự.
- [ ] Bảng expected không bị sửa để hợp lỗi; observed và NOT RUN/BLOCKED được ghi trung thực.

## Tài liệu tham khảo

- [Functions, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output, access và pure/impure.
- [Macros, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/macros-in-unreal-engine?application_version=5.6): tunnel exec/data và graph macro.
- [Custom Events, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/custom-events-in-unreal-engine?application_version=5.6): điểm vào, tham số và cách gọi.
- [Blueprint Best Practices, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): local/class variables, function/macro và giới hạn latent.
- [Using Macro Libraries, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-macro-libraries-in-unreal-engine?application_version=5.6): dùng lại macro, class scope và biên dịch nơi sử dụng.
- [Flow Control, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): Branch và Sequence để đọc quyết định và luồng caller.
- [Delay, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/Delay?application_version=5.6): Duration và continuation Completed; không thay hàng đợi job.
- [Blueprint Variables, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu dữ liệu và reference của fixture.
- [Event Dispatchers, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): nhánh mở rộng cho thông báo hoàn tất với handler đã bind.
