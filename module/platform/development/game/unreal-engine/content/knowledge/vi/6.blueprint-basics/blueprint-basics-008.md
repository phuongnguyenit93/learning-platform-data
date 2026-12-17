# Quản lý timer, Delay và các thao tác bất đồng bộ theo vòng đời đối tượng

> **Trọng tâm bài học:** Quản lý lịch chờ và kết quả bất đồng bộ theo đúng owner, instance và đời lựa chọn của đối tượng nhận. **Nguyên tắc cốt lõi:** Chụp token trước khi khởi động, đóng quyền nhận trước cleanup và chỉ cập nhật từ kết quả còn hợp lệ; thời gian chờ đã hết, nguồn hoàn tất và quyền áp dụng là ba điều phải kiểm riêng.

## Mục tiêu học tập

- Chọn timer có handle, Delay hoặc Retriggerable Delay theo cách sử dụng, không coi chúng là ba tên của cùng một cơ chế.
- Phân biệt một đoạn Blueprint tạm hoãn với một nguồn thực sự tải tài nguyên bất đồng bộ.
- Gắn timer, yêu cầu tải và phần nhận kết quả với đúng instance và đúng lần lựa chọn.
- Đóng cổng nhận kết quả trước khi cleanup, rồi từ chối kết quả cũ dù tham chiếu đến bảng còn hợp lệ.
- Dựng bàn thử có ca kết quả đến muộn, đến lặp, thất bại và timeout mà không cần ép máy tải theo một thứ tự cố định.
- Ghi riêng kết quả suy luận, dữ liệu tiêm thử và kết quả chạy nguồn thật; không gọi ca chưa chạy là PASS.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Một bảng giới thiệu trong bảo tàng ảo có thể phải đợi một khoảng ngắn, tải vật liệu của hiện vật rồi mới hiển thị. Trong lúc chờ, người dùng có thể chuyển sang hiện vật khác, đóng bảng hoặc rời màn chơi. Phần khó không chỉ là “chạy việc này sau vài giây”, mà là quyết định kết quả nào còn được phép thay đổi đúng bảng đang mở.

Bài dùng Blueprint trong một dự án thử Unreal Engine, hướng dẫn khái niệm theo tài liệu Epic UE 5.6. Hai trang node tải và xóa timer không ghim được bản 5.6 khi tra cứu; liên kết trực tiếp đang hiển thị UE 5.9. Khi làm trên bản khác, đối chiếu pin, kiểu dữ liệu và tên node trong Editor của mình. Không coi một ảnh node của bản khác là hợp đồng đầy đủ cho dự án.

Phạm vi là một người chơi, một World thử, dữ liệu tự tạo, không có máy chủ hay giao dịch bên ngoài. Kết quả tải là Material asset của dự án. Không tải mã lạ, không dùng mạng và không thêm plugin để hoàn thành ca.

Graph là recipe/mã giả để dựng lại, không phải Blueprint đã biên dịch. Bảng số là dự đoán; bài không khẳng định đã chạy Unreal hoặc đo thời gian.

## 2. Ba cách “chờ” và một nguồn công việc thực

### 2.1. Timer: một lịch gọi có danh tính quản lý

Timer thích hợp khi một đối tượng cần giữ quyền dừng hoặc điều khiển lịch gọi. Trong Blueprint, Set Timer by Event trả về một Timer Handle. Giữ handle trong đúng đối tượng tạo lịch để khi đóng tính năng có thể tìm lại lịch đó.

Một timer có thể gọi một lần hoặc lặp. Khoảng thời gian là đầu vào của bộ lập lịch, không phải chứng nhận rằng callback đã thực thi đúng một thời điểm lý tưởng. Khi cần đọc trạng thái, phân biệt timer đang tồn tại, đang chạy và đang tạm dừng; handle có giá trị không tự trả lời cả ba câu hỏi.

Trong bàn thử chính, mỗi phiếu tải chỉ có một timer deadline không lặp. Không dùng nó để “giả vờ tải tài nguyên”. Nó chỉ tạo một kết quả timeout nếu công việc chưa hoàn tất theo hợp đồng của phiếu.

### 2.2. Delay: tạm dừng một đường thực thi latent

Delay hoãn phần nối sau chân Completed của một đường EventGraph. Một lần gọi lại cùng hành động đang đếm không tự tạo một hàng đợi riêng cho từng lần nhấn. Với node Delay của Epic, lời gọi lại khi đang đếm bị bỏ qua.

Điều này không có nghĩa mọi Delay trong dự án dùng chung một đồng hồ. Cần đọc đúng instance, đúng node và đúng ngữ cảnh latent. Hai instance của một Blueprint và hai node khác nhau không được suy thành một lần chờ chung chỉ vì cùng đặt Duration bằng 0,5.

Delay không phải cách đưa một phép tính nặng sang luồng nền. Nếu phần nối sau Delay chứa một vòng xử lý lớn đồng bộ, nó vẫn có thể làm khựng lượt chạy khi được tiếp tục.

### 2.3. Retriggerable Delay: lần gọi mới lùi hạn hoàn tất

Retriggerable Delay đặt lại đếm ngược khi chính hành động đang chờ được kích hoạt lại. Nó phù hợp để minh họa thao tác kiểu đợi một khoảng yên lặng sau lần nhập gần nhất.

Ví dụ nhấn ở các mốc danh nghĩa 0; 0,2; 0,4 giây với Duration 0,5 giây:

- Delay thường hướng đến một lần tiếp tục sau lượt bắt đầu đầu tiên.
- Retriggerable Delay hướng đến một lần tiếp tục sau lượt kích hoạt cuối.
- Không cơ chế nào trong hai dòng trên tự trả ba kết quả riêng cho ba lần nhấn.

Đây là dự đoán theo cách sử dụng node, không phải số đo chính xác ở 0,500 hoặc 0,900 giây. Hãy ghi các thời điểm thật từ cùng một đồng hồ khi chạy.

### 2.4. Async Load Asset: chờ kết quả của nguồn tải

Async Load Asset nhận Soft Object Reference và có chân Completed cùng object kết quả. Đây là công việc tải thật, khác với việc đặt một Delay đủ dài rồi cho rằng asset đã có.

Ngay khi gửi yêu cầu, việc được nhận để khởi động chưa đồng nghĩa tải thành công. Khi Completed xảy ra, kiểm tra object, loại và danh tính asset trước khi dùng. Không dự đoán thứ tự hoàn tất A rồi B chỉ từ thứ tự bắt đầu; asset có thể đã ở bộ nhớ hoặc có chi phí khác nhau.

Ở đây “bất đồng bộ” mô tả hợp đồng hoàn tất của nguồn. Không suy rằng mọi node nối theo Completed chạy trên một worker thread, hoặc rằng có thể thao tác UObject tùy ý từ luồng nền.

| Nhu cầu của tính năng | Cơ chế phù hợp để bắt đầu xem xét | Phần vẫn phải thiết kế |
|---|---|---|
| Một deadline cần dừng khi đóng phiếu | Timer giữ handle riêng | Owner, kết quả terminal, cleanup |
| Một đường EventGraph cần hoãn ngắn | Delay | Ngữ cảnh latent, điều kiện khi tiếp tục |
| Chỉ xử lý sau khoảng yên lặng | Retriggerable Delay | Dữ liệu của lần nhập cuối và cách đóng |
| Tải tài nguyên theo Soft Reference | Async Load Asset | Thành công/thất bại, kết quả cũ, vòng đời |
| Xử lý phép tính nặng | Giải pháp thực thi phù hợp cho tác vụ | Không thay bằng Delay rồi gọi là chạy nền |

## 3. Quyền sở hữu, danh tính và ba loại hủy

### 3.1. Đừng chỉ hỏi “Actor này còn tồn tại không?”

Giả sử bảng vẫn là cùng một Actor, nhưng đã chuyển từ thẻ A sang thẻ B. Tham chiếu đến bảng vẫn hợp lệ. Kết quả tải A không vì thế được phép tô vật liệu lên bảng B.

Dùng một token giá trị, không dùng địa chỉ Actor làm toàn bộ danh tính:

```text
Token = (DeskID, Generation, RequestID, CardID)

DeskID      : định danh bàn thử, cố định theo instance
Generation  : đời lựa chọn của bàn này
RequestID   : số yêu cầu tăng trong cùng bàn
CardID      : A hoặc B theo hợp đồng nội dung
```

DeskID tránh gửi nhầm sang bảng khác. Generation loại dữ liệu từ một đời lựa chọn đã kết thúc. RequestID phân biệt hai lần yêu cầu cùng thẻ. CardID giúp phát hiện dữ liệu không khớp nội dung mà người dùng đang chọn.

Những số này không phải cơ chế xác thực bảo mật. Chúng là hợp đồng chống kết quả cũ trong bàn thử một tiến trình. Mã phải còn kiểm tra loại object và trạng thái hiện tại.

### 3.2. Một token phải được chụp theo từng yêu cầu

Lỗi thường gặp là giữ biến CurrentGeneration trên bảng, rồi sau Delay mới đọc biến đó để gắn vào kết quả cũ. Kết quả cũ khi ấy được “đổi nhãn” thành thế hệ mới.

Cách của bài là mỗi yêu cầu tạo một Actor phiếu riêng. Phiếu giữ bản sao Token và Soft Reference đã nhận, không sửa chúng sau StartWork. Callback của phiếu chỉ gửi lại chính dữ liệu bất biến đó.

Không dùng một biến CurrentRequestID chung ở phía nguồn để đại diện cho tất cả công việc đang chờ. Cũng không cho callback tự tìm bảng mới nhất rồi gửi dữ liệu sang đó.

### 3.3. Thu hồi nguồn, ngừng quan sát và từ chối áp dụng

Ba hành động sau không thay thế nhau:

1. **Thu hồi nguồn do mình sở hữu:** clear timer deadline qua đúng handle, gỡ đúng binding nếu có, giải phóng helper theo hợp đồng.
2. **Ngừng quan sát:** bảng không còn đăng ký nhận hoặc không còn giữ đích nhận kết quả.
3. **Từ chối áp dụng:** callback đã đến vẫn phải qua kiểm tra open, phase và token; không được cập nhật dữ liệu chỉ vì tới được hàm nhận.

Bàn thử không tuyên bố CancelLocal dừng được mọi thao tác I/O nằm dưới Async Load Asset. Node Blueprint được dùng không cho bài một handle hủy tải tương đương Timer Handle. Vì vậy, hủy phiếu có nghĩa thu hồi phần lịch/đối tượng mà bài quản lý và vô hiệu quyền nhận kết quả.

Nếu phiên bản hoặc API khác hỗ trợ hủy nguồn thật, vẫn giữ cổng token. Nguồn có thể đã hoàn tất hoặc một kết quả có thể đã được xếp chờ trước thời điểm hủy.

### 3.4. Vòng đời không chỉ có nút đóng

Đóng bảng là quy tắc của ứng dụng. EndPlay là ranh giới vòng đời World/Actor rộng hơn. Thiết kế phải xử lý cả hai, không chờ đến lúc thu hồi bộ nhớ mới dọn timer.

Object Pointers của Epic mô tả TWeakObjectPtr là tham chiếu không giữ sống UObject và cần kiểm tra trước khi dùng. Trong C++, weak reference giúp tránh giữ sống hoặc dereference đối tượng đã mất; nó không tự clear timer hay hủy công việc ở một dịch vụ khác. Trong Blueprint của bàn thử, dùng Is Valid trước lời gọi tới Actor và thêm cổng đời nghiệp vụ riêng.

Không đặt logic gameplay cleanup vào giả định “GC sẽ chạy ngay sau Destroy”. Thời điểm thu hồi bộ nhớ không phải đồng hồ kết thúc tính năng.

## 4. Sản phẩm mẫu: đặc tả AfterCard

### 4.1. Câu hỏi mà sản phẩm phải trả lời

Sau khi người dùng chọn A, chọn B rồi đóng/mở bảng, kết quả cũ có thể đến nhưng không được thắng lựa chọn mới. Một yêu cầu hiện hành chỉ được kết thúc một lần bởi Success, Failed hoặc TimedOut.

Đầu ra của bài gồm:

- Một bảng có trạng thái rõ bằng chữ, không chỉ bằng màu.
- Một Actor phiếu cho mỗi lần yêu cầu hợp lệ.
- Timer deadline có handle do phiếu giữ.
- Nhánh tải asset thật và nhánh tiêm biên nhận để thử quyết định.
- Một probe độc lập so sánh Delay với Retriggerable Delay.
- Bảng snapshot và dấu vết đọc được để bàn giao.

### 4.2. Danh mục nội dung tự tạo

Tạo trong dự án thử:

```text
/Game/AfterCard/
  Maps/L_AfterCard
  Types/E_CardPhase
  Types/E_ReceiptKind
  Types/E_WorkMode
  Types/ST_CardToken
  Types/ST_CardReceipt
  Types/ST_DeskSnapshot
  Materials/M_CardBlue
  Materials/M_CardAmber
  Materials/M_CardNeutral
  Blueprints/BP_AfterCardDesk
  Blueprints/BP_CardTicket
  Blueprints/BP_LatentProbe
  Blueprints/BP_AfterCardDriver
```

Ba Material đều do người học tạo. Dùng Constant3Vector nối Base Color; có thể chọn Unlit và nối vào Emissive nếu muốn giữ màu không phụ thuộc ánh sáng. Chốt cùng một loại shading cho cả ba và ghi cấu hình đó. Màu xanh/cam là dấu hiệu bổ sung; chữ CardID và Phase mới là bằng chứng danh tính.

Trong BP_AfterCardDesk, thêm SceneRoot, một StaticMesh Cube đặt Scale phù hợp để làm mặt bảng và TextRender để đọc trạng thái. Dùng mesh Engine chỉ làm hình thử; không sửa asset nguồn Engine.

Hai instance ADesk và BDesk đặt cách nhau. Chúng là hai bảng độc lập, không attach vào nhau. DeskID lần lượt là Desk_A và Desk_B. BDesk là đối chứng.

### 4.3. Cấu trúc và enum

```text
E_CardPhase:
  Idle, Loading, Ready, Failed, TimedOut, Closed

E_ReceiptKind:
  Success, Failed, TimedOut

E_WorkMode:
  RealLoad, ManualReceipts

ST_CardToken:
  DeskID       Name
  Generation   Integer
  RequestID    Integer
  CardID       Name

ST_CardReceipt:
  Token         ST_CardToken
  Kind          E_ReceiptKind
  LoadedObject  Object Reference
  Note          String

ST_DeskSnapshot:
  DeskID, Generation, ActiveRequestID, CurrentCardID
  Open, ReadyForCommands, Phase
  ReceiptCount, AppliedCount, FailedCount, TimeoutCount, RejectedCount
  DisplayedAssetPath
```

Không thêm reference đến BP_CardTicket vào ST_CardToken. Token cần còn dùng được để kiểm tra dữ liệu đến muộn sau khi phiếu đã bị hủy.

LoadedObject là object trong bộ nhớ, không phải đường dẫn giả được xem như tài nguyên đã tải. Trong bản ghi JSON bàn giao, chỉ chép đường dẫn hoặc null, không giả vờ serialize toàn bộ UObject.

### 4.4. Danh mục thẻ và giới hạn

Danh mục cố định của bàn thử:

| CardID | Soft Material Reference | Object path mong muốn trong fixture |
|---|---|---|
| A | M_CardBlue | /Game/AfterCard/Materials/M_CardBlue.M_CardBlue |
| B | M_CardAmber | /Game/AfterCard/Materials/M_CardAmber.M_CardAmber |

Material trung tính có object path /Game/AfterCard/Materials/M_CardNeutral.M_CardNeutral.

Chọn asset bằng picker. Không nhập đường dẫn hệ thống Windows vào Soft Reference. Hai asset của lượt chuẩn không có redirector hoặc đổi tên trong lúc chạy. Nếu đổi cấu trúc dự án, ghi lại object path mới bằng Editor và cập nhật fixture trước khi so.

Deadline của nhánh thật là 5,0 giây, một lần, không lặp. Đây là giới hạn sư phạm của bàn thử, không phải ngân sách phổ quát cho thiết bị. ManualReceipts không tạo timer thật và không gọi Async Load Asset, để các ca quyết định không bị thời gian thật xen vào.

## 5. Quy tắc trạng thái và trình tự nhận

### 5.1. Biến của Desk

| Biến | Giá trị đầu lượt mới | Ai ghi |
|---|---|---|
| ReadyForCommands | false, sau BeginPlay thành true | Desk |
| Open | true | TryOpen, TryClose |
| Generation | 0 | Lựa chọn hợp lệ mới, đóng bảng |
| NextRequestID | 0 | TrySelect |
| ActiveRequestID | 0 | TrySelect và kết quả terminal/đóng |
| CurrentCardID | None | TrySelect và đóng |
| Phase | Idle | Desk |
| ActiveTicket | None | TrySelect, kết quả terminal, đóng |
| ExpectedAssetPath | rỗng | TrySelect |
| Năm bộ đếm kết quả | 0 | ReceiveReceipt |

“Năm bộ đếm” ở đây là ReceiptCount, AppliedCount, FailedCount, TimeoutCount và RejectedCount. Chúng chỉ được đặt lại khi bắt đầu một ca độc lập bằng instance/phiên mới; không tự reset mỗi khi chọn thẻ khác.

Không dùng ActiveRequestID bằng 0 làm định danh yêu cầu thật. Generation và NextRequestID dùng Integer trong fixture hữu hạn; không chạy tới tràn số. Hệ thống lâu dài cần chính sách sinh ID phù hợp, không âm thầm cho phép quay vòng và trùng với dữ liệu cũ.

### 5.2. TrySelect chỉ xác nhận bắt đầu

TrySelect(CardID, Mode) là function impure, có output Accepted và Reason. Nó không chờ tải xong để trả kết quả.

Thứ tự cần dựng:

```text
TrySelect(CardID, Mode)
  Nếu chưa ReadyForCommands hoặc Open=false:
    return Accepted=false, Reason=NotOpen
  Nếu CardID không phải A/B hoặc Soft Reference tương ứng rỗng:
    return false, InvalidRequest

  Lưu OldTicket = ActiveTicket vào local
  Generation = Generation + 1
  NextRequestID = NextRequestID + 1
  ActiveRequestID = NextRequestID
  CurrentCardID = CardID
  ExpectedAssetPath = path tương ứng trong bảng
  Phase = Loading
  ActiveTicket = None
  Hiện material trung tính và text Loading cho token mới

  Nếu IsValid(OldTicket): OldTicket.CancelLocal()

  Spawn BP_CardTicket với DeskRef=Self, Token chụp ở trên,
    SoftMaterial đã chọn, Mode, DeadlineSeconds=5.0
  Nếu spawn không trả instance hợp lệ:
    Phase=Failed; FailedCount+=1; ActiveRequestID=0
    Hiện Failed/SpawnFailed
    return false, StartFailed

  ActiveTicket = instance mới
  Gọi StartWork trên đúng instance đó
  return true, Started
```

Function chỉ chứa logic đồng bộ. StartWork là Custom Event của phiếu có đường latent/tải riêng. Việc gọi sự kiện không biến output Started thành “đã tải thành công”.

Đặt toàn bộ dữ liệu hiện hành và ActiveTicket trước StartWork. Đừng giả định Completed luôn đến sau một khoảng dài nên có thể cấu hình sau khi gọi nguồn.

Bàn thử xử lý lỗi spawn bằng một nhánh có quan sát; các ca số chuẩn bên dưới giả định spawn helper thành công. Khi không đúng, ghi BLOCKED/StartFailed, không ép khớp số đếm của ca chuẩn.

### 5.3. ReceiveReceipt là cổng duy nhất nhận kết quả

ReceiveReceipt(Receipt) trả ResultReason để driver ghi nhận. Không nối trực tiếp Async Completed đến Set Material của Desk.

Thứ tự kiểm tra:

1. Tăng ReceiptCount để biết có một lần nhận.
2. Nếu chưa sẵn sàng hoặc Open=false: tăng RejectedCount, trả Closed.
3. Nếu Phase không phải Loading hoặc ActiveRequestID=0: tăng RejectedCount, trả NoPendingRequest.
4. So DeskID, Generation, RequestID, CardID với bộ hiện hành. Khác một trường: tăng RejectedCount, trả StaleOrWrongIdentity.
5. Chỉ sau khi token khớp mới xét Kind và object.
6. Giữ OldTicket trong local, chốt terminal và xóa ActiveRequestID/ActiveTicket; gọi CancelLocal của OldTicket nếu hợp lệ rồi cập nhật phần nhìn. Với receipt tiêm, bước này hủy helper Manual còn sống; với FinishLocal đã đóng, CancelLocal không làm lại công việc.

Bước 3 làm callback lặp không được áp dụng hai lần sau Ready, Failed hoặc TimedOut. Bước 4 chặn callback cũ trong lúc một yêu cầu mới đang Loading.

Với Success, phải có object hợp lệ, cast được thành MaterialInterface và path khớp ExpectedAssetPath. Dùng Get Path Name của object và dạng object-path của Soft Reference để đối chiếu trong fixture đã chốt; không dùng Display Name. Nếu pin chuyển đổi hoặc định dạng không khớp phiên bản, ghi hai chuỗi và sửa ánh xạ có chủ ý trước lượt đo, không bỏ kiểm tra chỉ để nhận xanh.

Nhánh Success sai object hiện hành được chốt là Failed với reason InvalidLoadedAsset; FailedCount tăng một, không tăng RejectedCount. Đây là một lỗi kết quả của yêu cầu hiện hành, khác với kết quả cũ bị từ chối.

| Kind và điều kiện | Phase cuối | Bộ đếm thêm | Hình/text cuối |
|---|---|---|---|
| Success, đúng loại/path | Ready | AppliedCount +1 | Material của thẻ, chữ Ready và ID |
| Success nhưng null/sai loại/sai asset | Failed | FailedCount +1 | Trung tính, InvalidLoadedAsset |
| Failed của token hiện hành | Failed | FailedCount +1 | Trung tính, LoadFailed |
| TimedOut của token hiện hành | TimedOut | TimeoutCount +1 | Trung tính, TimedOut |
| Token cũ hoặc không còn Loading | Không đổi | RejectedCount +1 | Không đổi |

### 5.4. Sơ đồ một kết quả đi qua cổng

```mermaid
flowchart TD
    A["Yêu cầu chọn thẻ"] --> B{"Desk mở và đầu vào hợp lệ?"}
    B -- "Không" --> C["Từ chối lệnh, không tạo phiếu"]
    B -- "Có" --> D["Chốt token mới và Loading"]
    D --> E["Hủy phiếu cũ, tạo phiếu riêng"]
    E --> F{"Chế độ phiếu"}
    F -- "ManualReceipts" --> G["Chờ biên nhận được tiêm có nhãn"]
    F -- "RealLoad" --> H["Đặt deadline và gửi Async Load Asset"]
    H --> I["Nguồn hoàn tất hoặc deadline"]
    G --> J["ReceiveReceipt"]
    I --> J
    J --> K{"Desk còn mở và Loading?"}
    K -- "Không" --> L["Rejected, không đổi phần nhìn"]
    K -- "Có" --> M{"Toàn bộ token khớp?"}
    M -- "Không" --> L
    M -- "Có" --> N{"Kind và object có hợp lệ?"}
    N -- "Success hợp lệ" --> O["Ready và Applied tăng một"]
    N -- "Lỗi hoặc timeout" --> P["Failed hoặc TimedOut"]
    O --> Q["Xóa quyền yêu cầu hiện hành"]
    P --> Q
```

Đường đóng bảng không phải đường Success. TryClose vô hiệu quyền hiện hành trước khi hủy phiếu. Do đó, ngay cả dữ liệu đã lấy ra khỏi nguồn và được gửi trễ cũng gặp cổng từ chối.

## 6. Dựng phiếu sở hữu deadline và nguồn tải

### 6.1. Không khởi động công việc trong BeginPlay của phiếu

BP_CardTicket là Actor không cần mesh, collision hoặc Tick. Đặt các input DeskRef, Token, SoftMaterial, Mode và DeadlineSeconds là Instance Editable/Expose on Spawn theo kiểu tương ứng.

Biến nội bộ:

```text
Started          Boolean = false
LocalClosed      Boolean = false
DeadlineHandle   TimerHandle
DeskRef          BP_AfterCardDesk Object Reference
Token            ST_CardToken
SoftMaterial     MaterialInterface Soft Object Reference
Mode             E_WorkMode
DeadlineSeconds  Real = 5.0
```

BeginPlay của phiếu không tự load. Desk gán ActiveTicket xong mới gọi StartWork. Các field input không được sửa sau Started=true; gọi lại StartWork trên cùng phiếu phải không tạo timer hay load thứ hai.

Có thể giữ input là biến đọc được nhưng không cho người học coi mọi getter đều thuần snapshot: hàm đọc giá trị hiện tại sau một lần chờ không tự nhớ giá trị tại lúc vào.

### 6.2. StartWork

Dựng trong EventGraph:

```text
Custom Event StartWork
  Nếu Started hoặc LocalClosed: dừng đường
  Nếu DeskRef không hợp lệ: CancelLocal rồi dừng
  Nếu DeadlineSeconds <= 0: FinishLocal(Failed, None, BadDeadline) rồi dừng
  Started = true

  Nếu Mode = ManualReceipts:
    ghi TicketManualReady, không đặt timer và không load
    dừng đường

  Set Timer by Event:
    Event = OnDeadline trên Self
    Time = DeadlineSeconds
    Looping = false
    Initial Start Delay không thêm ngẫu nhiên
  Lưu Return Value vào DeadlineHandle

  Async Load Asset:
    Asset = SoftMaterial đã chụp của Self
    Completed -> FinishLocal(Success, Object, AsyncCompleted)
```

Nếu Completed trả object null hoặc không đúng loại, cổng Desk chuyển thành Failed. Trong một phiên bản có nhánh lỗi tường minh khác, adapter nguồn có thể phát Failed; vẫn không bỏ kiểm tra object.

Không dùng output Out ngay sau node để hiển thị Ready. Nó chỉ cho đường khởi động đi tiếp; Completed mới là đường xử lý kết quả của nguồn.

### 6.3. Một đường terminal cho timer và callback

OnDeadline là Custom Event không tham số gắn với đúng phiếu. Nó gọi FinishLocal(TimedOut, None, DeadlineElapsed).

FinishLocal là function impure đồng bộ:

```text
FinishLocal(Kind, LoadedObject, Note)
  Nếu LocalClosed: return SuppressedLocal
  LocalClosed = true
  Clear and Invalidate Timer by Handle(DeadlineHandle)

  Tạo Receipt từ Token bất biến của phiếu và dữ liệu đầu vào
  Nếu IsValid(DeskRef):
    gọi DeskRef.ReceiveReceipt(Receipt)
    ghi ResultReason trả về
  Nếu DeskRef không hợp lệ:
    chỉ ghi TicketSinkGone

  DeskRef = None
  DestroyActor(Self)
```

Đặt LocalClosed trước lời gọi ra ngoài để một lần hoàn tất thứ hai không đi qua cùng đường. Dọn timer trước khi gửi kết quả. Desk vẫn kiểm token, vì không phải mọi dữ liệu tới Desk đều nhất thiết còn đi qua phiếu này.

Nếu deadline và load cùng được xử lý gần nhau, kết quả đầu tiên đi qua cổng local có thể thắng. Bài không đưa ra ưu tiên toàn cục cho hai callback cùng thời gian danh nghĩa. Bất biến là một phiếu chỉ gửi một terminal qua FinishLocal, không phải luôn Ready hay luôn TimedOut khi sát biên.

### 6.4. CancelLocal và EndPlay

```text
CancelLocal
  Nếu LocalClosed: return
  LocalClosed = true
  Clear and Invalidate Timer by Handle(DeadlineHandle)
  DeskRef = None
  DestroyActor(Self)

Event EndPlay
  LocalClosed = true
  Clear and Invalidate Timer by Handle(DeadlineHandle)
  DeskRef = None
```

EndPlay không gọi lại DestroyActor. CancelLocal có thể dẫn đến EndPlay; việc clear handle và đặt cờ phải chịu được lặp.

Đừng gửi một success hay timeout mới từ EndPlay để “thông báo cho chắc”. Khi người dùng đã chọn thẻ khác hoặc đóng bảng, phát thêm kết quả terminal cũ chỉ làm nhiễu giao thức. Đường app đóng đã chốt trạng thái tại Desk trước.

Việc hủy phiếu có thể làm đường latent của instance không còn tiếp tục. Không dùng sự vắng callback này làm chứng minh đã hủy toàn bộ tải ở tầng tài nguyên. Kết quả có thể được chia sẻ hoặc đã ở bộ nhớ; đây không phải bài đo hệ thống streaming.

## 7. Đóng/mở bảng và cập nhật phần nhìn

### 7.1. TryClose phải thay quyền trước cleanup

TryClose của Desk là function đồng bộ:

```text
Nếu Open=false: return AlreadyClosed
Open = false
Generation = Generation + 1
OldTicket = ActiveTicket
ActiveRequestID = 0
ActiveTicket = None
CurrentCardID = None
ExpectedAssetPath = rỗng
Phase = Closed
Gán material trung tính, text Closed
Nếu IsValid(OldTicket): OldTicket.CancelLocal()
return ClosedNow
```

TryOpen nếu bảng đang đóng chỉ đặt Open=true, Phase=Idle và text Idle. Nó không khôi phục token cũ, không tự load lại thẻ cũ và không đặt Generation về 0. Nếu đã mở thì return AlreadyOpen, không thay gì.

Một yêu cầu mới sau khi mở tiếp tục tăng Generation và NextRequestID. Không reset số đời ở nút Open chỉ để số trong log trông nhỏ hơn.

### 7.2. EndPlay của Desk

Trước hết đặt ReadyForCommands=false và Open=false, vô hiệu ActiveRequestID, tăng đời nếu còn ở phiên đang hoạt động, rồi dọn ActiveTicket nếu hợp lệ. Không gọi RefreshPresentation lên Component đã chấm dứt sử dụng.

Không hứa toàn bộ timer trong World đều biến mất khi Desk EndPlay. Timer deadline nằm ở phiếu; phải dọn đúng phiếu mình tạo. Không clear timer của đối tượng khác chỉ vì cùng loại Blueprint.

Khi Stop PIE, theo dõi reason trong log đã thu được. Sau khi World kết thúc, không thể yêu cầu cùng Actor hiển thị một snapshot mới để chứng minh nó đã chết. Bằng chứng nên được ghi trước kết thúc hoặc giữ ở công cụ quan sát còn sống phù hợp, không bằng lời gọi lại object cũ.

### 7.3. RefreshPresentation không tạo công việc mới

Một function RefreshPresentation đọc Phase, CurrentCardID và asset đã chốt:

- Loading, Failed, TimedOut hoặc Closed: dùng material trung tính và text theo trạng thái.
- Ready: dùng MaterialInterface đã được xác nhận của yêu cầu hiện hành.
- Idle: trung tính và chữ Idle.
- Không gọi TrySelect, đặt timer hoặc phát lệnh tải từ function này.

Ở nhánh Ready, giữ reference hợp lệ đến material đã chấp nhận trong biến của Desk/component. Soft Reference không phải lời hứa giữ asset sống vô thời hạn. Bàn thử không triển khai tự unload asset, không lấy việc bỏ một biến làm bằng chứng bộ nhớ đã được giải phóng.

Gọi refresh hai lần khi dữ liệu không đổi phải không làm tăng AppliedCount hoặc tạo RequestID. Đây là kiểm tra “vẽ lại” không bị dùng nhầm làm “thực hiện lại”.

## 8. Probe độc lập cho Delay và Retriggerable Delay

### 8.1. Không trộn probe với tải thật

BP_LatentProbe có hai Custom Event độc lập: PulseDelay và PulseRetrigger. Mỗi event chỉ có một node chờ đúng loại và một đường ghi Completed riêng.

Biến dùng để quan sát:

```text
DelayInputs, DelayCompletions
RetriggerInputs, RetriggerCompletions
ProbeOpen = true
EventSerial = 0
```

Ở đầu mỗi Pulse, tăng bộ đếm input tương ứng rồi đi vào đúng node của event. Sau Completed, nếu ProbeOpen thì tăng completion tương ứng và ghi thời điểm; nếu đóng thì ghi SuppressedAfterProbeClose, không thực hiện hành động hiển thị.

Chạy từng loại trên instance/phiên mới. Không dùng chung một probe đã còn latent action từ lượt trước để bắt đầu ca mới rồi đặt bộ đếm về 0.

### 8.2. Lượt so sánh danh nghĩa

Đặt Duration=0,5 giây. Driver phát ba pulse tới cùng loại node trên cùng probe ở các mốc danh nghĩa 0; 0,2; 0,4 giây. Chốt khoảng cách thực từ log; nếu thao tác bằng tay quá chậm khiến lần đầu đã Completed trước lần hai, đó là dữ kiện ca khác.

| Node và giả định các pulse trước lần hoàn tất | Input count | Completion dự kiến sau khi yên | Mốc lý tưởng để giải thích, không phải số đo |
|---|---:|---:|---|
| Delay, cùng node/instance | 3 | 1 | Gần 0,5 giây tính từ pulse đầu |
| Retriggerable Delay, cùng node/instance | 3 | 1 | Gần 0,9 giây tính từ pulse đầu |
| Hai probe độc lập, mỗi probe một Delay | 1 cho mỗi probe | 1 cho mỗi probe | Hai đời chờ riêng |

Nếu cần ba công việc riêng, đừng đổi node thường thành Retriggerable rồi mong có ba completion. Hãy tạo ba đơn vị công việc có danh tính hoặc dùng hàng đợi được thiết kế rõ.

Không nối Delay vào function đồng bộ rồi bỏ qua lỗi biên dịch bằng cách chuyển bừa mọi thứ thành Custom Event. Function tính/kiểm tra vẫn nên có output rõ; chỉ phần chờ nằm trong EventGraph của đúng owner.

### 8.3. Đóng probe không phải hủy nguồn tải

Đặt ProbeOpen=false trước khi Completed. Nếu đường latent tiếp tục trên instance còn sống, guard chặn tăng completion dùng cho tính năng. Đó là hủy quyền áp dụng của probe, không chứng minh hành động latent được gỡ khỏi manager.

Không dùng node “cancel all latent actions” như một cây chổi chung cho Actor có nhiều tính năng. Nếu một API hủy có phạm vi toàn object, phải hiểu những đường nào cùng sở hữu object đó trước. Bàn thử này không cần gọi API đó để chứng minh cổng từ chối.

## 9. Các lượt thử có thể đối chiếu

### 9.1. Hai loại bằng chứng phải có nhãn

**ManualReceipts** dùng driver gọi trực tiếp ReceiveReceipt bằng token đã chụp và Material Reference tự tạo. Nó kiểm quyết định của cổng, không kiểm Async Load Asset.

**RealLoad** gọi StartWork thật của phiếu, đặt deadline và chạy node tải. Nó kiểm đường nối nguồn/owner, nhưng thứ tự hoàn tất không được ép bằng một bảng số giả.

Mỗi ca R1 đến R6 dưới đây bắt đầu từ Desk_A mới: Generation=0, NextRequestID=0, Phase=Idle, Open=true, tất cả bộ đếm bằng 0. Desk_B không nhận lệnh và giữ nguyên snapshot. Không cộng dồn các ca độc lập.

Driver phải đợi ReadyForCommands của Desk trước lệnh đầu hoặc báo BLOCKED, không suy từ thứ tự BeginPlay giữa các Actor. Có thể chạy các bước manual bằng Custom Event của driver, giữ token trả về/đọc từ snapshot ngay sau TrySelect; không chờ rồi mới chụp token.

### 9.2. R1: B hoàn tất trước, A đến muộn và B gửi lại

Dùng ManualReceipts:

1. TrySelect(A): token Desk_A/1/1/A; lưu thành TA.
2. TrySelect(B): token Desk_A/2/2/B; lưu thành TB; phiếu A bị cancel.
3. Tiêm Success(TB, M_CardAmber): bảng thành Ready của B.
4. Tiêm Success(TA, M_CardBlue): không đổi B.
5. Tiêm lại Success(TB, M_CardAmber): không áp dụng lần hai.

| Bước | G | ActiveID | Phase | Receipt | Applied | Failed | Timeout | Rejected |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| Đầu ca | 0 | 0 | Idle | 0 | 0 | 0 | 0 | 0 |
| Chọn A | 1 | 1 | Loading | 0 | 0 | 0 | 0 | 0 |
| Chọn B | 2 | 2 | Loading | 0 | 0 | 0 | 0 | 0 |
| B success | 2 | 0 | Ready | 1 | 1 | 0 | 0 | 0 |
| A muộn | 2 | 0 | Ready | 2 | 1 | 0 | 0 | 1 |
| B lặp | 2 | 0 | Ready | 3 | 1 | 0 | 0 | 2 |

Ở hai dòng cuối, reason có thể là NoPendingRequest theo thứ tự kiểm đã chốt, không cần là StaleOrWrongIdentity. Đừng sửa thứ tự kiểm chỉ để log dùng đúng một từ mong muốn.

Nếu muốn kiểm riêng token sai trong lúc Loading, thêm nhánh mới từ baseline: chọn A rồi B, gửi TA trước TB. TA phải gặp StaleOrWrongIdentity khi B vẫn Loading; sau đó TB vẫn được nhận.

### 9.3. R2: đóng, mở và chọn lại đúng cùng CardID

Từ baseline mới:

```text
Select A         -> TA = Desk_A/1/1/A
Close            -> G=2, Closed, ActiveID=0
Inject TA success-> Rejected=1, vẫn Closed
Open             -> Idle, G vẫn 2
Select A         -> TC = Desk_A/3/2/A
Inject TA success-> Rejected=2, TC vẫn Loading
Inject TC success-> Applied=1, Ready A
```

Kết quả cuối: ReceiptCount=3, AppliedCount=1, FailedCount=0, TimeoutCount=0, RejectedCount=2. ActiveRequestID=0, CurrentCardID=A, Generation=3.

Lặp TryClose hai lần khi đã đóng không được tăng đời thêm lần thứ hai. Vì vậy nếu bạn chèn một Close lặp trước Open, TC vẫn là Generation=3 theo hợp đồng của bàn thử.

### 9.4. R3: timeout thắng rồi success đến sau

Dùng ManualReceipts và token TA từ một lần chọn A:

1. Tiêm TimedOut(TA, None, TestDeadline).
2. Tiêm Success(TA, M_CardBlue, TestLateLoad).

Cuối ca: Generation=1, Phase=TimedOut, ReceiptCount=2, TimeoutCount=1, RejectedCount=1, AppliedCount=0, FailedCount=0. Material trung tính.

Đây là kiểm logic terminal, không chứng minh timer thật đã hết đúng 5 giây. Lượt RealLoad riêng mới kiểm OnDeadline có nối tới cùng gateway hay không.

Ở nhánh ngược lại, từ baseline mới tiêm Success trước rồi TimedOut: cuối Phase=Ready, Applied=1, Timeout=0, Rejected=1. Nguồn nào về trước không được tự tạo lần terminal thứ hai.

### 9.5. R4: lỗi của yêu cầu hiện hành, rồi thử lại

Từ baseline mới, chọn A rồi tiêm Success(TA, M_CardAmber). Token hiện hành đúng nhưng object path sai thẻ A.

- Phase=Failed, Receipt=1, Failed=1, Applied=0, Rejected=0.
- Chọn A lần nữa tạo TD=Desk_A/2/2/A.
- Tiêm Success(TD, M_CardBlue) thì Phase=Ready, Receipt=2, Failed=1, Applied=1.

Một kết quả Success với object null hoặc cast MaterialInterface thất bại cũng đi nhánh InvalidLoadedAsset. Không coi nó là callback “chưa tới” rồi giữ Loading mãi.

Nhánh nguồn báo Failed tường minh dùng ca độc lập khác, không cộng thêm vào bảng R4. Kết quả của một Failed(TA) hiện hành là Phase=Failed, Receipt=1, Failed=1.

### 9.6. R5: gửi nhầm bảng

Chuẩn bị Desk_A chọn A và Desk_B chọn B, cả hai mới từ baseline. Token của mỗi bàn đều có G=1, RequestID=1 nhưng khác DeskID/CardID.

Gửi token của Desk_A tới ReceiveReceipt của Desk_B:

- Desk_B tăng Receipt=1, Rejected=1, vẫn Loading B.
- Desk_A không nhận receipt nên các bộ đếm vẫn 0 và vẫn Loading A.
- Gửi đúng token B cùng M_CardAmber tới Desk_B: Receipt=2, Applied=1, Rejected=1, Ready B.
- Không có material nào bị áp lên Desk_A.

### 9.7. R6: đường nguồn thật và vòng đời

Dùng instance mới, Mode=RealLoad, DeadlineSeconds=5.0:

1. Chọn A, ghi token, timestamp StartWork và path đầu vào.
2. Ghi callback nào vào FinishLocal đầu tiên: Completed hoặc OnDeadline.
3. Ghi object path nếu có, kết quả ReceiveReceipt và thời điểm local cleanup.
4. Xác nhận timer không còn tồn tại cho phiếu sau đường terminal đã dọn; không gọi method trên phiếu đã Destroy chỉ để hỏi lại.
5. Chạy lượt mới đóng ngay sau StartWork. Quan sát bảng Closed và không có Applied tăng do kết quả cũ.
6. Chạy lượt khác Stop PIE hoặc đổi map. Đọc log EndPlay đã thu được, không ép thu một callback sau khi World chấm dứt.

Nếu asset nhỏ đã ở bộ nhớ, Ready có thể xuất hiện rất nhanh. Nếu callback chậm hơn deadline, TimedOut có thể thắng. Bài không cho một con số bắt buộc về số millisecond hoặc thứ tự A/B của lượt thật.

Dùng công cụ quan sát của Desk/driver lưu “TicketClosed, DeadlineCleared” trước Destroy, hoặc breakpoint trên đường clear. Không dereference một helper đã mất chỉ để lấy IsTimerActive. Có thể bổ sung bản instrumentation giữ snapshot giá trị cuối ở Desk mà không giữ lại object sống.

## 10. Bàn giao có đầu vào, đầu ra và giới hạn

### 10.1. Mẫu biên bản đã điền phần dự đoán

Ví dụ dưới đây không phải bản ghi chạy thành công. observed để null cho tới khi người học thu dữ liệu thật.

```json
{
  "fixture": "AfterCard",
  "map": "/Game/AfterCard/Maps/L_AfterCard",
  "blueprints": ["/Game/AfterCard/Blueprints/BP_AfterCardDesk", "/Game/AfterCard/Blueprints/BP_CardTicket", "/Game/AfterCard/Blueprints/BP_LatentProbe", "/Game/AfterCard/Blueprints/BP_AfterCardDriver"],
  "desk": {"actorLabel": "ADesk", "deskId": "Desk_A"},
  "control": {"actorLabel": "BDesk", "deskId": "Desk_B"},
  "sourceMode": "ManualReceipts",
  "independentRun": "R1",
  "inputs": [
    "Select A",
    "Select B",
    "Success TB Amber",
    "Success TA Blue",
    "Success TB Amber again"
  ],
  "expectedFinal": {
    "generation": 2,
    "activeRequestId": 0,
    "cardId": "B",
    "phase": "Ready",
    "receipts": 3,
    "applied": 1,
    "failed": 0,
    "timeouts": 0,
    "rejected": 2,
    "assetPath": "/Game/AfterCard/Materials/M_CardAmber.M_CardAmber"
  },
  "counterOrder": ["ReceiptCount", "AppliedCount", "FailedCount", "TimeoutCount", "RejectedCount"],
  "expectedIndependentRuns": {
    "R2": {"generation": 3, "phase": "Ready", "cardId": "A", "counters": [3, 1, 0, 0, 2]},
    "R3TimeoutFirst": {"phase": "TimedOut", "counters": [2, 0, 0, 1, 1]},
    "R3SuccessFirst": {"phase": "Ready", "counters": [2, 1, 0, 0, 1]},
    "R4WrongAssetThenRetry": {"generation": 2, "phase": "Ready", "cardId": "A", "counters": [2, 1, 1, 0, 0]},
    "R5DeskA": {"phase": "Loading", "counters": [0, 0, 0, 0, 0]},
    "R5DeskB": {"phase": "Ready", "cardId": "B", "counters": [2, 1, 0, 0, 1]}
  },
  "observedFinal": null,
  "observedIndependentRuns": null,
  "runStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3TimeoutFirst": "NOT RUN", "R3SuccessFirst": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN"},
  "runtimeStatus": "NOT RUN",
  "realLoadStatus": "NOT RUN",
  "delayProbeStatus": "NOT RUN",
  "endPlayStatus": "NOT RUN"
}
```

Bổ sung phiên bản engine, loại build, input mode, time dilation/pause state nếu đã thay, instance path và file log đã cắt vùng cần thiết. Không gửi cả thư mục Saved hoặc đường dẫn tài khoản cá nhân nếu chỉ cần một đoạn log đã lọc.

### 10.2. Điều kiện chấp nhận

| Mã | Given–When–Then của lượt kiểm | Bằng chứng và phạm vi kết luận |
|---|---|---|
| AC-01 | Given Desk mở, sẵn sàng và A hợp lệ; When TrySelect bắt đầu; Then token và ActiveTicket đã chốt trước StartWork | Snapshot Desk và input đúng phiếu; chưa có dữ liệu thì không suy từ màu Loading |
| AC-02 | Given phiếu đã Started; When gọi lại StartWork; Then không tạo timer hoặc yêu cầu tải thứ hai | Trace cùng instance và guard; số callback chưa đủ nếu không biết nguồn nào tạo nó |
| AC-03 | Given baseline R1 mới; When B success, A muộn rồi B lặp; Then Ready B, bộ đếm 3/1/0/0/2 và path Amber | Log từng input/receipt/reason theo đúng thứ tự R1, không ghép kết quả từ nhánh gửi TA lúc còn Loading |
| AC-04 | Given baseline R2 mới; When Close, Open và chọn lại A; Then G=3, RequestID=2, chỉ token mới áp dụng | Hai TA cũ bị từ chối; Close lặp không tăng đời thêm; tách khỏi R1 |
| AC-05 | Given hai baseline R3 riêng; When đổi thứ tự timeout và success; Then mỗi ca chỉ có một terminal được nhận | So hai bảng cuối TimedOut/Ready và counters tương ứng; không kết luận timer thật đã đạt 5 giây |
| AC-06 | Given A Loading ở R4; When success trả Amber rồi tạo yêu cầu A mới với Blue; Then một Failed và một Applied | Path/type đã kiểm, token mới G=2/ID=2; không tái dùng token terminal để thử lại |
| AC-07 | Given R5 có ADesk và BDesk cùng Loading; When gửi token A tới B rồi gửi đúng token B; Then A giữ nguyên, B chỉ áp Amber một lần | Snapshot cả hai desk, DeskID và counters; tên CardID trùng không được thay kiểm identity |
| AC-08 | Given đang chờ; When TryClose hoặc Desk EndPlay; Then quyền nhận bị vô hiệu trước CancelLocal/cleanup | Trace thứ tự cờ/token và cleanup; không gọi lại Actor sau World kết thúc để lấy bằng chứng |
| AC-09 | Given phiếu RealLoad giữ DeadlineHandle; When FinishLocal, CancelLocal hoặc EndPlay; Then đúng lịch sở hữu được dọn và LocalClosed chặn gửi terminal lặp | Snapshot/breakpoint trước Destroy; không coi clear deadline là hủy I/O |
| AC-10 | Given probe mới và ba pulse tới cùng node/instance trước completion; When so Delay/Retriggerable; Then đối chiếu input/completion cùng timestamp thật | Mốc lý tưởng chỉ để giải thích; thao tác tới muộn hoặc pause khác phải ghi thành điều kiện khác |
| AC-11 | Given R6 RealLoad; When nguồn thật hoặc deadline hoàn tất; Then object/type/path và gateway được quan sát trên đúng token | Giữ Completed/OnDeadline, owner và cleanup; không ép Ready hoặc thứ tự callback, không thay node bằng Delay |
| AC-12 | Given hồ sơ R1–R6, probe và vòng đời; When bàn giao; Then mỗi nhánh có expected, observed và trạng thái riêng | Chưa chạy giữ NOT RUN; thiếu pin/phiên bản/baseline giữ BLOCKED; sai bất biến giữ FAIL |

Mỗi gate chỉ đạt khi có bằng chứng của chính lượt và đúng phạm vi; PASS các receipt tiêm không tự nâng R6, probe hoặc EndPlay lên PASS. Nếu bất kỳ nhánh bắt buộc còn NOT RUN/BLOCKED hoặc có FAIL, ghi rõ phần chưa chốt, dừng kết luận hoàn tất kiểm thử và giữ đầu vào để tái hiện. Một ca fail không được sửa bằng cách xóa log, đổi expected sau khi thấy observed hoặc tăng Deadline cho tới lúc đèn xanh; quay về bước nhỏ gây sai. Nếu không có node/pin đúng phiên bản, ghi BLOCKED cùng phiên bản và nhánh chưa xác minh.

### 10.3. Vì sao chọn thiết kế này?

1. **Một phiếu cho một yêu cầu:** dữ liệu callback được giữ tại instance nguồn, tránh ghép kết quả cũ với biến “current” mới.
2. **Desk là nơi quyết định cuối:** timer và tải chỉ cung cấp kết quả; không được tự ghi vật liệu lên bảng mà bỏ qua trạng thái mở và token.
3. **Timer deadline có handle riêng:** dọn đúng lịch của phiếu, không quét lịch của cả bảng hoặc cả World.
4. **ManualReceipts tách khỏi nguồn thật:** kiểm thứ tự xấu một cách lặp lại mà không giả thời gian tải hoặc cố làm máy chậm.
5. **Trung tính và text terminal rõ:** thất bại/timeout không bị trông như đã áp thẻ trước; người đọc biết “chưa có kết quả” khác “đã nhận A”.
6. **Bước đóng không phụ thuộc GC:** tính năng ngừng nhận ngay khi quy tắc app thay đổi, không cần đoán lúc bộ nhớ được giải phóng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân/hệ quả | Cách sửa và điểm kiểm chứng |
|---|---|---|
| Tắt Tick mà callback vẫn đến | Tick của Actor không phải toàn bộ lịch timer/latent/tải; giao diện vẫn có thể nhận kết quả sau khi người dùng tưởng đã dừng | Dọn handle đã tạo và kiểm cổng nhận; R3/Close phải không áp muộn |
| Thêm Delay trước khi Set Material | Đoán thời gian thay cho dữ liệu hoàn tất; máy chậm vẫn nhận object chưa có | Đi từ Async Completed và xác nhận object/type/path |
| Đọc CurrentGeneration sau chờ để điền receipt | Kết quả cũ bị gắn nhãn đời mới | Phiếu giữ Token bất biến; R1 gửi TA trước TB vẫn bị từ chối |
| Chỉ kiểm Is Valid Desk | Actor còn sống nhưng bảng đã đóng hoặc đổi thẻ; kết quả hợp lệ về bộ nhớ vẫn có thể ghi đè lựa chọn mới | Thêm Open, Loading và token; R2 dùng cùng Actor còn sống |
| Mất Timer Handle | Không còn nhắm đúng lịch để dọn; dễ clear nhầm theo tên | Lưu Return Value tại phiếu; inspect đúng handle trước terminal |
| Clear một handle khác | Công việc thực vẫn chạy, trong khi log “đã clear” không nói đúng lịch | Ghi owner+RequestID tại set/clear và so cùng instance |
| Timer Time bằng 0 dùng để “chạy ngay” | Không phải cam kết callback lập tức, API dùng nó để clear lịch đang set | Chọn thời gian dương theo fixture; công việc đồng bộ gọi function trực tiếp |
| Delay nhận ba input nhưng chỉ một completion | Hiểu node là hàng đợi khiến các ý định riêng bị gộp; caller đợi những kết quả không bao giờ được tạo | Thử probe cùng node/instance; muốn ba việc dùng ba danh tính |
| Retriggerable Delay không bao giờ hoàn tất khi input liên tục | Mỗi input tiếp tục lùi hạn, không phải tải bị treo | Ghi mốc input cuối và định nghĩa khoảng yên lặng |
| Success/Timeout đều đổi UI | Hai đường không đi qua cùng cổng terminal | FinishLocal đóng trước gọi ra ngoài và Desk xóa quyền sau nhận |
| Callback lặp làm Applied tăng hai | Không xét Phase/ActiveRequestID sau terminal | R1 gửi TB lần hai; Applied phải giữ 1 |
| Hủy phiếu được báo là “đã hủy I/O” | Vượt quá khả năng API và bằng chứng | Báo đã thu hồi owner/quyền áp dụng; chỉ nói hủy nguồn nếu API xác nhận |
| Dùng weak pointer rồi không dọn lịch | Không giữ sống object bị nhầm thành hủy công việc | Thu hồi tài nguyên theo owner, vẫn kiểm validity tại lúc dùng |
| Completed trả null nhưng giữ Loading | Không có đường lỗi terminal; UI đợi mãi và người dùng không có trạng thái để quyết định thử lại | Token hiện hành +object sai thành Failed, cho phép yêu cầu mới |
| Nhận vật liệu khác thẻ nhưng vẫn Ready | Chỉ cast loại mà không kiểm danh tính | So ExpectedAssetPath trong fixture và chạy R4 |
| Đóng rồi Open reset G về 0 | Token của một đời cũ có thể trùng lại | Giữ G tăng trong cùng đời Desk, R2 phải tới G=3 |
| Hỏi trạng thái timer qua phiếu đã Destroy | Quan sát tự tạo truy cập đối tượng không hợp lệ | Lưu snapshot cleanup trước Destroy hoặc breakpoint trên đường clear |
| Đổi map xong chỉ trông chờ nút Close | Bỏ qua EndPlay, lịch ở owner khác còn bị quên | Dùng cleanup chung theo đúng tài nguyên đã tạo, ghi reason vòng đời |
| ManualReceipts PASS bị ghi là tải bất đồng bộ đã PASS | Thay bằng chứng logic cho subsystem thật | Giữ hai cột riêng; RealLoad còn NOT RUN thì chưa chốt nguồn tải |
| Chụp ảnh đèn xanh nhưng không có token | Không biết ảnh thuộc instance/lần gọi nào | Bàn giao path, ID, phase, bộ đếm và thứ tự input cùng ảnh |

## 12. Bài thực hành

Các bài dưới dùng baseline riêng.

### Bài 1: ghép thời điểm và quyền nhận

Desk_A mới, ManualReceipts. Chọn A tạo TA=1/1/A. Chọn B tạo TB=2/2/B. Khi B còn Loading, lần lượt tiêm Success(TA, Blue), Success(TB, Amber), Success(TB, Amber).

Hãy ghi Phase, ReceiptCount, AppliedCount và RejectedCount sau từng biên nhận. Nêu vì sao lần từ chối đầu khác lý do từ chối cuối dù đều không đổi UI.

### Bài 2: đóng/mở và cùng một CardID

Desk_A mới. Chọn A, Close, Close lần nữa, Open, chọn A lần nữa. Chụp token của hai lần chọn trước khi gửi kết quả.

Gửi Success của lần A cũ, rồi Success của lần A mới. Tính Generation, RequestID mới, số áp dụng và số từ chối. Giải thích vì sao không được đặt Generation về 0 ở Open.

### Bài 3: xác định trách nhiệm của timer

Một phiếu T giữ HDeadline. Khi đóng bảng, lập trình viên chỉ đặt Tick Enabled của Desk=false và xóa biến ActiveTicket; không gọi CancelLocal.

Chỉ ra tối thiểu ba thiếu sót. Viết thứ tự đóng ngắn bảo đảm callback đã được xếp chờ không thể áp lên bảng. Phân biệt điều bảo đảm về UI với điều chưa thể khẳng định về I/O.

### Bài 4: chọn cơ chế và đọc số đếm

Một probe mới nhận ba pulse cùng node ở 0; 0,15; 0,30 giây danh nghĩa, Duration=0,40 giây. Giả định tất cả pulse đến trước lần tiếp tục đầu tiên.

Dự đoán số completion và mốc lý tưởng của Delay, Retriggerable Delay. Sau đó nêu vì sao các con số đó không phải deadline thời gian thực bảo đảm, và vì sao ba yêu cầu cần kết quả riêng không nên dùng một node như vậy.

### Bài 5: phân loại kết quả

Desk_A mới chọn A. Đánh giá riêng ba ca từ baseline:

- Success hiện hành với M_CardAmber.
- Success hiện hành với object null.
- Failed hiện hành với Note=MissingPackage.

Với mỗi ca, nêu phase/bộ đếm cuối và việc nên làm tiếp. Có nên gọi lại ReceiveReceipt với cùng token để “thử lại” mà không tạo yêu cầu mới không?

### Bài 6: thiết kế một kiểm chứng không phụ thuộc tốc độ máy

Nhóm muốn kiểm “A về muộn không thắng B” nhưng asset A và B đã ở bộ nhớ nên luôn hoàn tất nhanh. Một người đề nghị chèn Delay ngẫu nhiên trước Set Material và sau đó xóa cổng token.

Đề xuất kế hoạch thay thế gồm hai tập kiểm tra, đầu vào của từng tập, bằng chứng cần giữ và điều kiện không được ghi PASS. Không cần thêm plugin hay cố làm nghẽn ổ đĩa.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Mở sau khi tự làm Bài 1–6</summary>

**Bài 1.** Sau TA cũ: Loading B, Receipt=1, Applied=0, Rejected=1; token khác hiện hành nên reason StaleOrWrongIdentity. Sau TB: Ready B, Receipt=2, Applied=1, Rejected=1. Sau TB lặp: Ready B, Receipt=3, Applied=1, Rejected=2; lúc này không còn pending nên NoPendingRequest. Phân biệt reason giúp biết guard nào đang được kiểm chứ không chỉ thấy “không đổi màu”.

**Bài 2.** Lần chọn đầu G=1, ID=1. Close đầu tăng G=2, Close lặp không đổi. Open giữ G=2. Lần chọn mới G=3, ID=2. Gửi cũ khi mới đang Loading làm Rejected=1; gửi mới thành Ready, Applied=1, Receipt=2. Nếu reset G, tên CardID và số đời có thể trở nên không phân biệt được dữ liệu đã hết hạn; ngay cả RequestID còn khác trong ca nhỏ, reset các bộ sinh ID một cách tùy tiện làm mất hợp đồng lâu dài.

**Bài 3.** Tắt Tick không clear timer ở phiếu; xóa reference không phải dọn owner; chưa đóng cổng token/phase. Thứ tự nên là Open=false, vô hiệu ActiveRequestID và tăng G, chốt Closed, sau đó CancelLocal ở OldTicket để clear handle và kết thúc helper. Callback đã được sao chép vẫn qua ReceiveReceipt và bị từ chối. Điều này chứng minh không áp UI cũ; không chứng minh engine ngừng mọi I/O dưới node tải.

**Bài 4.** Delay một completion với mốc lý tưởng 0,40; Retriggerable một completion với mốc lý tưởng 0,70 kể từ pulse đầu. Cả hai có input count=3 nhưng không hứa trả ba completion. Cần ghi timestamp thật của hệ thống cùng trạng thái pause/dilation và điều kiện thực thi; không suy độ chính xác từ thời gian danh nghĩa. Ba yêu cầu độc lập nên có token/đơn vị công việc riêng hoặc hàng đợi với hợp đồng tường minh.

**Bài 5.** Cả ba ca là Failed hiện hành: Receipt=1, Failed=1, Applied=0, Timeout=0, Rejected=0; hai ca đầu reason InvalidLoadedAsset, ca cuối LoadFailed. Muốn thử lại, tạo yêu cầu mới để có token mới và kiểm nguồn/path; phát lại cùng token sau terminal chỉ bị từ chối. Không “chữa” sai loại bằng cách bỏ cast hoặc gán material ngẫu nhiên.

**Bài 6.** Tập logic dùng ManualReceipts: chọn A/B, chụp TA/TB, tiêm TA trước hoặc sau TB theo các ca riêng, giữ snapshot token/phase/counters và path cuối. Tập tích hợp dùng RealLoad: giữ node thật, token input, path object trả, deadline owner/cleanup và kết quả thực. Không bắt nguồn hoàn tất theo thứ tự mong muốn; chỉ kiểm những điều quan sát được. Chưa chạy RealLoad thì trạng thái nguồn vẫn NOT RUN. Bỏ token sẽ làm một kết quả cũ hợp lệ về loại vẫn thắng lựa chọn mới, nên không phải một tối ưu chấp nhận được.

</details>

## 14. Câu hỏi tự kiểm tra

1. Timer Handle, RequestID và Generation có cùng vai trò không?
2. Vì sao một Desk còn Is Valid vẫn phải từ chối receipt?
3. Callback của một phiếu nên đọc CurrentCardID của Desk rồi điền receipt hay dùng CardID đã chụp?
4. Clear deadline timer có chứng minh Async Load Asset đã ngừng tải không?
5. Vì sao đồng thời dùng LocalClosed tại phiếu và Phase/token tại Desk không phải thừa hoàn toàn?
6. Một Delay có làm phép tính sau nó chạy trên luồng nền không?
7. Tại sao kiểm logic bằng dữ liệu tiêm và kiểm nguồn thật phải báo hai trạng thái riêng?
8. Khi đổi từ Actor helper sang Subsystem sống lâu hơn, bất biến nào vẫn phải giữ?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. **Không.** Handle nhắm vào một lịch timer để thao tác với lịch đó; RequestID nhắm vào một yêu cầu nghiệp vụ; Generation phân biệt các đời quyền nhận. Clear một handle không tự làm token cũ hết hạn ở mọi nơi.
2. **Vì vòng đời UObject không bằng vòng đời lựa chọn.** Desk có thể đang Closed hoặc Loading thẻ mới trên cùng Actor; cần kiểm app state và identity.
3. **Dùng CardID/Token đã chụp.** Đọc current sau chờ có thể gắn kết quả A vào tên B; dữ liệu callback phải mô tả công việc đã tạo ra nó, không mượn nhãn hiện tại.
4. **Không.** Nó chỉ dọn lịch deadline được giữ. Hủy công việc tải cần API và phạm vi riêng; quyền áp dụng phải bị vô hiệu ngay cả khi không hủy nguồn được.
5. **Chúng bảo vệ hai biên khác nhau.** LocalClosed hạn chế một phiếu gửi nhiều terminal; Desk chặn dữ liệu cũ, nhầm bảng hoặc lặp được gửi bằng đường khác/đã sao chép.
6. **Không.** Delay tạo một lần tiếp tục latent trong graph, không tự biến công việc đồng bộ sau đó thành task CPU nền. Phần việc nặng cần thiết kế thực thi phù hợp.
7. **Vì bằng chứng khác phạm vi.** ManualReceipts chứng minh quyết định với thứ tự chủ động; RealLoad chứng minh nối source/owner và dữ liệu thực. PASS một tập không tự chứng minh tập còn lại.
8. **Danh tính và quyền nhận vẫn phải rõ.** Token từng yêu cầu, kiểm đời/lựa chọn trước apply, cleanup đúng owner và không giữ tham chiếu vô hạn; sống lâu hơn có thể làm kết quả cũ dễ quay lại hơn chứ không tự giải quyết vấn đề.

</details>

## 15. Checklist nghiệm thu

- [ ] Xác định rõ công việc nào là lịch thời gian và công việc nào là nguồn tải thật.
- [ ] Ghi owner tạo mỗi timer và nơi giữ đúng handle của nó.
- [ ] Chụp token theo từng phiếu trước StartWork; không ghép token từ biến current sau chờ.
- [ ] Đặt trạng thái hiện hành và ActiveTicket trước khi gọi nguồn.
- [ ] Kiểm Open, Loading, ActiveRequestID và toàn bộ token trước đọc object để apply.
- [ ] Phân biệt current failure với stale rejection trong bộ đếm và reason.
- [ ] Success phải kiểm object/type/path theo fixture; null không được giữ Loading vô hạn.
- [ ] LocalClosed được đặt trước clear/lời gọi ra ngoài; terminal không được áp hai lần.
- [ ] Close vô hiệu quyền trước cleanup và Close lặp không đổi đời thêm lần nữa.
- [ ] EndPlay dọn đúng tài nguyên sở hữu, không chờ GC hay chỉ tắt Tick.
- [ ] Không gọi method trên phiếu đã Destroy để thu bằng chứng cleanup.
- [ ] Probe Delay/Retriggerable dùng đúng cùng node/instance và đo timestamp thật.
- [ ] ManualReceipts và RealLoad được báo tách biệt; phần chưa chạy giữ NOT RUN.
- [ ] R1–R5 dùng baseline riêng và có Desk_B đối chứng không bị thay ngoài ý muốn.
- [ ] Nhánh timeout/success sát biên giữ bất biến một terminal, không giả một thứ tự phổ quát.
- [ ] Bàn giao path, token, phase, counters và giới hạn, không chỉ ảnh vật liệu đã đổi.

## Tài liệu tham khảo

- [Gameplay Timers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): quản lý lịch, handle, pause và cleanup; không dùng timer làm bằng chứng tải xong.
- [Set Timer by Event, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/SetTimerbyEvent?application_version=5.6): các pin thời gian, looping và handle trả về của node.
- [Delay, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/Delay?application_version=5.6): hành vi gọi lại khi hành động đang đếm.
- [Retriggerable Delay, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/RetriggerableDelay?application_version=5.6): đặt lại đếm ngược khi cùng hành động được kích hoạt lại.
- [Async Load Asset, trang node hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/AsyncLoadAsset): input Soft Reference, Completed và object; trang đã kiểm tra hiển thị UE 5.9, cần đối chiếu bản dự án.
- [Clear and Invalidate Timer by Handle, trang node hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle): thao tác clear theo handle; trang đã kiểm tra hiển thị UE 5.9.
- [Asynchronous Asset Loading, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asynchronous-asset-loading-in-unreal-engine?application_version=5.6): Soft Reference và đường hoàn tất của nguồn tải theo yêu cầu.
- [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): EndPlay ở các tình huống kết thúc và phân biệt với thu hồi bộ nhớ.
- [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): tham chiếu mạnh, mềm và yếu; validity không thay hợp đồng hủy.
- [Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): function, input/output và phân biệt truy vấn với thao tác cập nhật.
- [UKismetSystemLibrary, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5): tham chiếu API cho chuyển Soft Reference thành path và GetPathName; dùng làm điểm đối chiếu, không mặc định mọi chữ ký giống bản dự án.
