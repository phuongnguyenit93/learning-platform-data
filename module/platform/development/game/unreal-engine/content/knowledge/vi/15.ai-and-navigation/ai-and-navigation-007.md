# Dùng AI Perception để nhận tín hiệu và cập nhật hiểu biết về môi trường

> **Trọng tâm:** Một chuông trưng bày được kích hoạt trong màn chơi, một thông báo tới AI Perception và một dòng chú thích trên giao diện là ba sự kiện khác nhau. Bài này dựng một nhân vật đứng tại quầy bảo tàng ảo, nhận các tín hiệu Hearing do ba điểm trưng bày cố định phát ra, rồi duy trì bộ nhớ ngắn hạn có thời hạn rõ ràng.
>
> **Nguyên tắc cốt lõi:** Tín hiệu là đầu vào để cập nhật hiểu biết, không phải sự thật đầy đủ về môi trường. Chỉ công bố dữ liệu sau khi kiểm đúng giác quan, nguồn, nhãn và trạng thái phiên; khi hết hiệu lực phải hạ mức khẳng định, không giữ câu chữ như thể tín hiệu vẫn đang tồn tại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt nguồn phát sự kiện, Perception Component, bản cập nhật stimulus, bộ nhớ của ứng dụng và phần trình bày.
- Cấu hình riêng AI Hearing, chỉ rõ khoảng nghe, bộ lọc affiliation và điều kiện bật sense thay vì chỉ thêm component rồi chờ kết quả.
- Phát sự kiện mô phỏng bằng Report Noise Event với Instigator và Tag rõ ràng, không nhầm nó với việc phát âm thanh cho người dùng.
- Lọc On Target Perception Updated theo sense và danh tính nguồn, đọc cả nhánh Successfully Sensed đúng lẫn sai.
- Xây một bảng nhớ có giới hạn, thời hạn và chính sách chọn chú thích nhất quán, không suy số lần phát từ số callback.
- Dựng sản phẩm Blueprint đầu-cuối, quản lý timer và vòng đời, phân biệt dữ kiện đã quan sát với tiêu chí chưa chạy.

**Giới hạn xác nhận:** bài cung cấp thiết kế asset, graph và oracle, không kèm project đã biên dịch hoặc bằng chứng chạy Unreal. Mọi hàng thực nghiệm bắt đầu bằng **NOT RUN**. Các giá trị trong fixture là dữ kiện bài học, không phải mặc định hoặc cam kết hiệu năng của Epic. Tài liệu Editor đối chiếu UE 5.6, API chính đối chiếu 5.5; phải ghi phiên bản thực đang dùng trước khi triển khai.

## 1. Bối cảnh: nghe được một sự kiện không đồng nghĩa hiểu toàn bộ căn phòng

Một quầy thông tin đứng yên cần hiện chú thích “Vừa nhận tín hiệu của Kệ Gốm” khi chuông tương ứng báo sự kiện. Sau một khoảng ngắn không có thông báo hợp lệ mới, quầy phải đổi thành “Chưa có tín hiệu mới”. Một chuông nằm ngoài phạm vi không được làm quầy tự đoán nội dung từ nút vừa bấm.

Sản phẩm cần tách được năm câu hỏi:

| Câu hỏi | Nguồn bằng chứng | Không thể suy thêm |
|---|---|---|
| Có yêu cầu phát không? | Log ở BP_ExhibitChime | Chưa chứng minh receiver đã nhận |
| Hệ thống có gửi bản cập nhật không? | Callback trên Perception Component | Chưa chứng minh ứng dụng chấp nhận |
| Bản cập nhật có thuộc bài không? | Sense, Actor và Tag qua registry | Không đồng nghĩa nguồn còn phát liên tục |
| Thông tin còn đủ mới để hiển thị không? | Thời gian nhận và TTL của ứng dụng | Không phải tuổi chính xác của âm thanh ngoài đời |
| Người xem đọc thấy gì? | Snapshot do controller công bố và UI | Không thay được log của các cổng trước |

### 1.1. Phạm vi sản phẩm

1. Một Pawn tại quầy, do một AIController điều khiển.
2. Một AIPerception Component chỉ cấu hình Hearing.
3. Ba BP_ExhibitChime ở vị trí cố định, mỗi Actor có ID và một nội dung chú thích bất biến trong phiên.
4. Một BP_ChimeDesk nắm các reference khai báo sẵn, nhận phím và chuyển yêu cầu phát tới đúng nguồn.
5. Một Widget chỉ nhận bản sao văn bản, không giữ Actor làm “nguồn sự thật”.
6. Một timer hữu hạn về công việc mỗi lượt, rà bộ nhớ với chu kỳ 0,1 giây, dừng hoàn toàn khi kết thúc phiên.

### 1.2. Đầu ra bàn giao

Người khác nhận bài thực hành phải dựng được level, cấu hình sense, registry, các struct và graph, rồi lặp lại ma trận ca. Hồ sơ gồm engine/build/map, revision asset, thông số listener, vị trí nguồn, log Request/Receipt/Decision và ảnh UI có cùng SessionId. Không điền cột Observed bằng câu Expected viết sẵn.

## 2. Mô hình tư duy: source, sense, stimulus, memory và presentation

**Source** là Actor gắn với một sự kiện. Trong fixture, Instigator của Report Noise Event chính là BP_ExhibitChime nhận lệnh. Không dùng Desk làm Instigator cho mọi chuông, vì khi đó callback không còn cho danh tính ba nguồn riêng như hợp đồng ứng dụng cần.

**Sense** định nghĩa con đường xử lý. Chỉ Hearing được cấu hình, nhưng graph vẫn kiểm loại sense trước khi đọc dữ liệu như tín hiệu chuông. Việc lọc rõ giúp bài không âm thầm đổi ý nghĩa nếu một người thêm sense khác sau này.

**Stimulus** là bản cập nhật engine chuyển cho listener. Nó chứa những trường phục vụ giải thích nguồn sự kiện và trạng thái được nhận biết, không chứa mọi trường tự tạo của BP_ExhibitChime. Cần đọc thành một snapshot ngay trong callback rồi mới xử lý.

**Memory** trong bài là mảng ba hàng của controller. Một bản cập nhật dương hợp lệ làm mới hàng tương ứng. Thời hạn ứng dụng tính từ đồng hồ game tại lúc nhận; khi thời hạn qua đi, hàng không còn Fresh. Hàng vẫn có thể giữ số liệu chẩn đoán nhưng không được dùng làm chú thích “gần đây”.

**Presentation** chỉ là kết quả đã chọn từ memory. Widget không gọi Report Noise Event, không hỏi lại nguồn xem vừa phát cái gì, không quyết định phạm vi nghe và không duy trì timer thứ hai để tự sửa trạng thái.

### 2.1. Hai loại thời gian không được trộn

FAIStimulus có Age, trong khi controller cũng có ReceiptTime. Không gán Age vào biến TimeSeconds và không tính tuổi ứng dụng bằng cách lấy giờ máy tính trừ Age. Tuổi tính theo nhận là:

```text
ApplicationAge = NowGameSeconds - LastPositiveReceiptTime
Fresh khi:
  bHasPositive = true
  và 0 <= ApplicationAge < KnowledgeTTL
```

Đây là **tuổi từ lúc nhận**, không phải thời gian kể từ tác động bên ngoài hay thời gian âm thanh truyền trong không khí. Nếu cần một hệ thống đồng hồ khác, phải thiết kế lại hợp đồng và dữ liệu, không đổi tên một biến rồi giữ phép tính cũ.

Trong fixture, KnowledgeTTL=3,0 giây game. Timer kiểm mỗi 0,1 giây game nên việc đổi UI xảy ra ở lần quét đầu thấy tuổi đã chạm ngưỡng, có thể muộn hơn thời điểm lý thuyết một nhịp. Khi game bị pause, đồng hồ game và timer không tiếp tục như đồng hồ tường. Không hứa đúng ba giây ngoài đời.

### 2.2. Trạng thái engine và độ mới của ứng dụng

Ta lưu riêng:

- LastUpdateWasSuccessful: nhánh của bản cập nhật engine mới nhận.
- bHasPositive: đã từng có bản cập nhật dương được ứng dụng chấp nhận trong phiên.
- LastPositiveReceiptTime: thời gian nhận bản dương cuối.
- bFresh: kết quả áp TTL ở lần đánh giá hiện tại.

Bản cập nhật âm không xóa ngay hiểu biết “đã nhận gần đây”. Nó ghi nhận trạng thái engine thay đổi nhưng không làm mới mốc dương. Quyết định này phù hợp chú thích lịch sử ngắn hạn, không phù hợp một tính năng cần khẳng định nguồn đang được sense nhận biết ngay lúc này. Hai chính sách đều có thể tồn tại, nhưng phải đặt tên và hiển thị khác nhau.

### 2.3. Số lần phát không bằng số callback

SendSerial ở nguồn đếm yêu cầu đã qua guard, ReceiptSerial ở controller đếm callback. Không có ACK hay ánh xạ một-một được thiết kế giữa chúng. Số đếm khác nhau cần hồ sơ trạng thái/thời gian, không được gọi ngay là mất gói.

## 3. Cấu hình Hearing có chủ đích

Trong AIC_MuseumListener, thêm component AIPerception và đổi tên thành Perception. Trong Senses Config, thêm **AI Hearing config**. Fixture dùng bảng sau:

| Thuộc tính | Giá trị bài học | Vì sao chọn |
|---|---|---|
| Implementation | AISense_Hearing | Không dùng sense tự viết |
| Hearing Range | 800 uu | Hai nguồn gần, một nguồn xa, tránh thử đúng biên |
| Detection by Affiliation | Bật đủ ba mục trong lab | Không để phân loại team chưa thiết kế làm nhiễu bài |
| Starts Enabled | Bật | Sau đó controller có thể tắt khi dừng |
| Max Age | 2,0 giây | Tách khỏi TTL ứng dụng 3,0 giây |
| Dominant Sense | Hearing hoặc None, ghi rõ lựa chọn | Bài đọc stimulus cụ thể, không dùng vị trí tổng hợp đa sense |
| Các sense khác | Không có | Giảm nhập nhằng nguồn cập nhật |

Theo [AI Perception, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ai-perception-in-unreal-engine?application_version=5.6), có thể cấu hình sense trên component của AIController và dùng các sự kiện cập nhật để nhận dữ liệu. Tài liệu cũng phân biệt dữ liệu đang được nhận biết và dữ liệu từng biết chưa bị quên. Bài không dùng hai danh sách đó thay cho TTL riêng.

### 3.1. Max Age không phải timer xóa UI

Max Age thuộc cấu hình sense. KnowledgeTTL thuộc chính sách chú thích. Không có quan hệ “đặt Max Age=2 nên TextBlock chắc chắn rỗng đúng hai giây”. Việc quên dữ liệu còn liên quan cấu hình Forget Stale Actors, trong khi UI chỉ thay khi graph ứng dụng công bố trạng thái mới.

Ta ghi giá trị Forget Stale Actors của project vào hồ sơ, nhưng **không dựa vào On Target Perception Forgotten** để xóa chú thích. Hàng hết hạn được timer ứng dụng xử lý ngay cả khi không có delegate âm hoặc delegate quên tương ứng. Nhờ vậy một ca âm không có callback vẫn không để lời chú thích tồn tại mãi.

### 3.2. Report Noise Event không phát tệp âm thanh

[UAISense_Hearing::ReportNoiseEvent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Perception/UAISense_Hearing/ReportNoiseEvent?application_version=5.5) là API báo một noise event, với vị trí, Loudness, Instigator, MaxRange và Tag. Fixture gọi trực tiếp node tương ứng.

### 3.3. Giới hạn callback theo vòng đời Actor

[OnTargetPerceptionUpdated, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Perception/UAIPerceptionComponent/OnTargetPerceptionUpdated?application_version=5.5) nêu rằng source không còn hợp lệ khi stimulus được xử lý có thể khiến delegate này không được gọi. Vì vậy sự im lặng của delegate không đủ chứng minh không có yêu cầu phát.

## 4. Sản phẩm mẫu: Museum Chime Knowledge Lab

### 4.1. Asset và trách nhiệm

| Asset | Loại | Vai trò duy nhất |
|---|---|---|
| L_MuseumChimeLab | Level | Cảnh cố định, không stream |
| BP_ListenerGuide | Pawn | Hình đại diện tại quầy, không movement |
| AIC_MuseumListener | AIController | Perception, memory, TTL và snapshot |
| BP_ExhibitChime | Actor | Nhận một yêu cầu hợp lệ rồi báo noise event |
| BP_ChimeDesk | Actor | Registry khai báo, input và vòng đời giao diện |
| WBP_ChimeKnowledge | User Widget | Vẽ snapshot chữ, không giữ source |
| ST_ChimeRow | Blueprint Struct | Dữ liệu một nguồn trong memory |
| ST_ChimeView | Blueprint Struct | Bản sao chỉ phục vụ giao diện |
| EN_KnowledgeState | Enum | Setup, Ready, Stopped, Error, Ended |

Có một Desk, một Guide, một Controller và một Widget. Không tự Find All Actors mỗi lần nhận thông báo. Mọi reference source được gán từ Details, kiểm duy nhất khi mở phiên rồi kiểm còn sống ở các cổng sử dụng.

### 4.2. Hình học và danh mục cố định

Dùng uu theo mặc định cảnh. Pawn ở (0,0,100), không di chuyển; vị trí nghe hiệu lực có thể là vị trí engine lấy từ Pawn/controller, nên log ReceiverLocation thực thay vì khẳng định luôn trùng pivot. Giữ cùng mức Z cho ba nguồn để tránh thêm biến chiều cao.

| Index | SourceId/Tag | Vị trí Actor | Tên hiển thị | Chú thích |
|---:|---|---|---|---|
| 0 | Chime_A | (300,0,100) | Kệ Gốm | Mẫu gốm mô tả kỹ thuật tạo hình. |
| 1 | Chime_B | (0,600,100) | Kệ Dệt | Hoa văn được sắp theo nhóm màu. |
| 2 | Chime_C | (1400,0,100) | Kệ Ánh Sáng | Mô hình màu minh họa phép trộn sáng. |

Khoảng cách danh nghĩa từ pivot Guide lần lượt 300, 600 và 1400 uu. Các giá trị tránh sát Hearing Range=800. Không dùng chênh vài uu ở đường biên để kiểm luận điểm chính. Khi chạy phải đối chiếu ReceiverLocation và StimulusLocation thật, không suy từ bảng tọa độ editor nếu Actor đã bị dời.

### 4.3. Thông số ứng dụng

```text
RegistryCount       = 3
KnowledgeTTL        = 3.0 game seconds
SweepPeriod         = 0.1 game seconds
MaxSweepGap         = 0.5 game seconds
MaxAcceptedAge      = 1.0 second in incoming positive stimulus
MaxRawReceipts      = 64 per session
MaxSourceRequests   = 8 per source instance
SourceCooldown      = 0.75 game seconds
Loudness            = 1.0
MaxRange            = 0.0
PositionTolerance   = 2.0 uu
SessionId           = incremented only when OpenSession succeeds
```

### 4.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A[Desk kiểm registry và Guide] --> B{Đủ và duy nhất?}
    B -->|Không| C[Setup Error và UI trung tính]
    B -->|Có| D[OpenSession tạo ba hàng]
    D --> E[Chime nhận yêu cầu]
    E --> F{Cooldown và giới hạn đúng?}
    F -->|Không| G[Request Rejected không phát]
    F -->|Có| H[Report Noise Event]
    H --> I[Perception xử lý]
    I --> J[Callback Actor và Stimulus]
    J --> K{Phiên sense nguồn tag hợp lệ?}
    K -->|Không| L[Ghi Reject không sửa knowledge]
    K -->|Có| M{Successfully Sensed?}
    M -->|Có| N[Kiểm Age và lưu positive receipt]
    M -->|Không| O[Ghi trạng thái âm không làm mới TTL]
    N --> P[Rà tuổi và chọn row mới nhất]
    O --> P
    Q[Timer quét giới hạn] --> P
    P --> R{Có hàng Fresh?}
    R -->|Có| S[Công bố chú thích gần đây]
    R -->|Không| T[Công bố NoRecentSignal]
    S --> U[Widget vẽ bản sao]
    T --> U
```

Graph có hai đường gặp nhau ở bước rà: callback cập nhật dữ liệu, timer xử lý thời hạn. Không dùng Tick của Widget để bổ sung đường thứ ba. Mỗi lần Publish phải dựa trên cùng mảng hàng đã đánh giá tại cùng Now, không gọi Now nhiều lần trong một vòng rồi gán những tuổi khác mốc.

### 4.5. Vì sao chọn thiết kế này?

- **Ba hàng cố định thay Map tăng vô hạn:** nguồn của bài hữu hạn, có thể thấy ngay hàng nào được phép thay. Chi phí mỗi lượt rà dễ kiểm kê; thêm source phải là revision mới.
- **Instigator là source thật:** callback có thể đối chiếu Actor với registry, không chỉ tin một chuỗi Tag mà bất kỳ Actor nào cũng có thể dùng.
- **Sự kiện dương và âm tách trường:** không làm mới TTL bằng một bản cập nhật mất nhận biết, cũng không gọi ký ức vừa nhận là nhận biết hiện tại.
- **UI chỉ nhận snapshot:** việc Actor bị hủy không khiến Widget tự dereference, đồng thời controller giữ quyền quyết định trạng thái.
- **TTL của ứng dụng độc lập:** dù cơ chế quên engine khác giữa cấu hình, quầy vẫn có quy tắc rõ cho chữ “gần đây”.

### 4.6. Hợp đồng bàn giao đầu-cuối và nhánh ngoại lệ

Đầu vào của sản phẩm là bộ ba chuông cố định trong bảng 4.2, một cặp Guide–Controller đúng quan hệ và cấu hình Hearing đã audit. Đầu ra không chỉ là dòng chú thích: đó là level cùng các Blueprint ở bảng 4.1, hồ sơ registry/configuration, và chuỗi bằng chứng nối REQUEST → RECEIPT → quyết định → memory → snapshot → view. Các recipe mục 5–10 là phần triển khai của cùng sản phẩm; mục 11 cung cấp quy trình lắp và từng ca nghiệm thu.

| Cổng bàn giao | Bằng chứng tối thiểu cần đối chiếu | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn và cấu hình | Revision, ba instance/ID, vị trí, sense/config và quan hệ Guide–Controller–Desk | Dừng trước phát; sửa nguồn rồi tạo phiên mới, không dùng nội dung UI để xác nhận setup |
| Mở và arm | OpenSession được nhận một lần, ba hàng tạo xong, từng source Arm thành công trước input | Một source arm lỗi phải rollback cả ba và Stop; không công bố một phiên sẵn sàng một phần |
| Yêu cầu | Log REQUEST ngay sát Report Noise Event với Instigator/Tag và SendSerial thực | Submitted chỉ xác nhận đường yêu cầu; chưa có callback thì chưa điền ACCEPT hoặc caption dự kiến |
| Nhận và quyết định | Cùng controller, phiên mở, sense/Actor hợp lệ; bản dương qua Tag và field guards | Callback bị loại giữ reason và counter riêng; bản âm chỉ sửa chẩn đoán, không làm mới mốc dương |
| Bộ nhớ và view | Ba hàng cố định, mốc dương riêng, cùng Now cho TTL và snapshot; UI nhận đủ field | Không thay số thiếu bằng zero, không giữ chữ cũ khi snapshot đã trung tính; lần theo row/serial thực |
| Hết hạn và kết thúc | H05 có bằng chứng tuổi/TTL; H10 có terminal state/view, handle và input đã dọn | Chưa chạy giữ NOT RUN; không lấy ảnh hết hạn thay ca Stop hoặc nói hàng đợi engine đã được xóa |

Năm lựa chọn thiết kế ở mục 4.5 có thể được rà ngay bằng sản phẩm: đếm ba hàng; lần dây Instigator tới self source; so hai mốc update/positive; kiểm Widget không có Actor ref; và xác định timer TTL do controller sở hữu. Việc đọc được graph chỉ chứng minh cách nối theo đặc tả. Muốn kết luận từng cổng runtime đã đạt phải có log hoặc quan sát của chính ca, cùng revision và instance; một cổng đúng không bù cho cổng khác chưa có bằng chứng.

**Ngoại lệ điển hình:** A phát REQUEST và một callback tới, nhưng Tag dương là Other trong revision H08. Giữ log phát/nhận, ghi TAG_MISMATCH và không sửa hàng dương; không “sửa” bằng cách lấy Caption từ nút vừa bấm. Ngược lại, callback âm hợp lệ của A không phải tín hiệu A mới và không cần biến thành lỗi Tag dương. Sau Stop, mọi callback muộn dừng ở cổng phiên trước khi chạm memory/view; giới hạn một lần mở trên mỗi controller tránh gán nhầm dữ kiện đang chờ cho lần mở lại.

## 5. Khai báo struct, biến và hợp đồng hàm

### 5.1. ST_ChimeRow: hàng nhớ không giữ cả stimulus như dữ liệu tùy ý

Tạo struct với các field sau. Giá trị Initial cho cả ba hàng giống nhau, trừ metadata được sao từ registry đã audit.

| Field | Kiểu Blueprint | Giá trị đầu / ý nghĩa |
|---|---|---|
| SourceRef | BP_ExhibitChime Object Reference | Actor đúng index, chỉ controller sử dụng |
| SourceId | Name | Chime_A/B/C, cố định trong phiên |
| DisplayName | Text | Tên đã audit |
| Caption | Text | Nội dung đã audit, không đọc lại từ source mỗi frame |
| bHasPositive | Boolean | false |
| LastPositiveReceiptTime | Float/Real | 0, không dùng nếu bHasPositive=false |
| LastPositiveReceiptSerial | Integer | 0 |
| LastPositiveLocation | Vector | Zero, có cờ đi kèm |
| LastPositiveStrength | Float/Real | 0, không coi là decibel |
| LastPositiveStimulusAge | Float/Real | 0, chỉ chẩn đoán |
| LastUpdateWasSuccessful | Boolean | false |
| LastUpdateReceiptTime | Float/Real | 0 |
| bHasAnyUpdate | Boolean | false |
| bFresh | Boolean | false, tính lại tại EvaluateKnowledge |
| ApplicationAge | Float/Real | 0, chỉ có nghĩa nếu bHasPositive=true |

### 5.2. ST_ChimeView: snapshot không có Actor

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| SessionId | Integer | Phiên sở hữu snapshot |
| PublishSerial | Integer | Thứ tự công bố tăng dần trong phiên |
| StateLabel | Text | Ready / Stopped / Error và lý do có tên |
| bHasRecentSignal | Boolean | Có hàng Fresh được chọn hay không |
| SourceId | Name | None khi không có |
| SourceName | Text | Chuỗi trung tính khi không có |
| CaptionText | Text | Nội dung hoặc placeholder |
| ReceiptAgeSeconds | Float/Real | Tuổi từ nhận; không dùng khi bHasRecentSignal=false |
| LastReceiptSerial | Integer | Serial dương của hàng được chọn, 0 nếu không có |
| StatusText | Text | Giải thích giới hạn, ví dụ “ghi nhớ từ lần nhận gần đây” |

### 5.3. Biến AIC_MuseumListener

```text
Perception              AIPerception Component
ExpectedGuide           BP_ListenerGuide ref
OwnerDesk               BP_ChimeDesk ref
Registry                BP_ExhibitChime array, size exactly 3
Rows                    ST_ChimeRow array, size exactly 3 after setup
State                   EN_KnowledgeState = Setup
bSessionOpen            false
bEverOpened             false
SessionId               0
ReceiptSerial           0
PublishSerial           0
RawReceiptCount         0
AcceptedPositiveCount   0
NegativeUpdateCount     0
RejectedReceiptCount    0
SweepHandle             TimerHandle
LastSweepTime           0
LastPublishedView       ST_ChimeView
OnKnowledgePublished    Dispatcher carrying ST_ChimeView
```

### 5.4. Biến BP_ExhibitChime

Tạo SourceId Name, DisplayName Text, Caption Text và ExpectedLocation Vector Instance Editable. Ngoài ra có AuthorizedDesk reference, bArmed=false, bEverArmed=false, ArmedSessionId=0, SendSerial=0, LastAcceptedSendTime=-100 và MaxSourceRequests=8.

### 5.5. Bảng hợp đồng hàm

| Hàm tự tạo | Đầu vào | Kết quả và bất biến |
|---|---|---|
| ValidateRegistry | Guide, Desk, Sources | Valid hoặc Reason; không phát sự kiện |
| OpenSession | CallerDesk, Guide, Sources | Mở đúng một lần; tạo hàng/handle và view trung tính |
| ReceiveObservation | Actor, Stimulus | Chỉ từ delegate; không gọi source phát thêm |
| EvaluateKnowledge | Now | Rà đúng ba hàng, chọn tối đa một hàng |
| PublishCurrent | Now, Reason | Tạo view đầy đủ, không cập nhật source |
| SweepKnowledge | Không | Kiểm vòng đời/gap, rồi đánh giá và công bố |
| StopSession | Reason | Đóng cổng trước, dọn handle và clear memory |
| EnterError | Reason | Như Stop nhưng giữ mã lỗi cho hồ sơ |
| Arm | CallerDesk, SessionId | Nguồn chỉ arm một lần, chưa phát |
| EmitOnce | CallerDesk | Submitted hoặc Rejected; không trả Heard=true |
| Disarm | CallerDesk | Chặn lệnh mới, không xóa log đã có |

## 6. Dựng source và chỉ phát sự kiện mô phỏng

### 6.1. Arm: thống nhất registry trước khi cho phép input

Trong BP_ExhibitChime, tạo hàm Arm có CallerDesk và InSessionId, trả bAccepted cùng Reason. Graph theo thứ tự:

```text
Arm(CallerDesk, InSessionId):
  bAccepted = false
  if bEverArmed: Reason = ALREADY_ARMED_ONCE; return
  if CallerDesk invalid or CallerDesk != AuthorizedDesk:
      Reason = WRONG_CALLER; return
  if InSessionId <= 0: Reason = INVALID_SESSION; return
  if SourceId == None or DisplayName empty or Caption empty:
      Reason = INVALID_SOURCE_METADATA; return
  if Distance(GetActorLocation, ExpectedLocation) > 2:
      Reason = SOURCE_MOVED; return
  bEverArmed = true
  bArmed = true
  ArmedSessionId = InSessionId
  LastAcceptedSendTime = -100
  SendSerial = 0
  bAccepted = true
  Reason = ARMED
```

### 6.2. EmitOnce: một yêu cầu được nhận, một lời gọi API

Tạo EmitOnce với CallerDesk, trả bSubmitted và Reason. Không thêm vòng lặp, Delay hoặc Timeline. Đặt log ngay sát lời gọi Report Noise Event.

```text
EmitOnce(CallerDesk):
  bSubmitted = false
  if !bArmed: Reason = SOURCE_NOT_ARMED; return
  if CallerDesk invalid or CallerDesk != AuthorizedDesk:
      Reason = WRONG_CALLER; return
  if Distance(GetActorLocation, ExpectedLocation) > 2:
      Reason = SOURCE_MOVED; return
  Now = Get Game Time in Seconds
  if Now < LastAcceptedSendTime:
      Reason = NON_MONOTONIC_GAME_TIME; return
  if Now - LastAcceptedSendTime < 0.75:
      Reason = SOURCE_COOLDOWN; return
  if SendSerial >= 8:
      Reason = SOURCE_REQUEST_LIMIT; return

  SendSerial = SendSerial + 1
  LastAcceptedSendTime = Now
  Log REQUEST with ArmedSessionId, SourceId, SendSerial, Now, location
  Report Noise Event:
      NoiseLocation = GetActorLocation
      Loudness = 1.0
      Instigator = self
      MaxRange = 0.0
      Tag = SourceId
  bSubmitted = true
  Reason = SUBMITTED_NOT_ACKNOWLEDGED
```

### 6.3. Disarm và EndPlay của source

Disarm chỉ nhận đúng AuthorizedDesk, đặt bArmed=false; không reset bEverArmed. EndPlay cũng tắt bArmed và không phát sự kiện cuối. Disarm không hứa xóa stimulus đang chờ; receiver dùng cổng phiên để bỏ callback muộn.

## 7. Khởi tạo listener và mở phiên có thể kiểm toán

### 7.1. Pawn và quan hệ điều khiển

BP_ListenerGuide dùng Pawn đơn giản với một Scene root và mesh tĩnh trang trí, không Movement Component. Đặt AI Controller Class=AIC_MuseumListener và Auto Possess AI=Placed in World cho instance đặt sẵn. Không có player possession hay controller thứ hai trong ca nền.

Trong AIC, On Possess lưu ExpectedGuide sau khi cast đúng lớp, xác nhận GetPawn=self guide và Guide.GetController=self controller. Nếu không khớp, State=Error; không bắt đầu timer. Khi chưa OpenSession, bSessionOpen=false nên callback đến sớm chỉ bị bỏ qua, không có knowledge ngầm.

### 7.2. ValidateRegistry không chỉ kiểm Array Length

Controller nhận mảng ba ref do Desk truyền, rồi kiểm từng điều kiện trước khi copy:

1. CallerDesk hợp lệ và trùng OwnerDesk do instance được gán/thiết lập ban đầu có chủ đích.
2. Guide chính là GetPawn, Guide.GetController chính là self và cả hai còn hợp lệ.
3. Mảng đúng ba phần tử, không ref None và không trùng instance.
4. ID theo đúng thứ tự Chime_A, Chime_B, Chime_C; không trùng ID.
5. DisplayName, Caption không rỗng; AuthorizedDesk của từng source trùng CallerDesk.
6. Tọa độ thực cách ExpectedLocation của từng nguồn không quá 2 uu; ExpectedLocation cũng khớp bảng fixture.
7. Guide ở vị trí và rotation đã audit, không source nào tự Tick/autoplay.
8. Perception có config Hearing đúng bảng và không có sense khác theo hồ sơ cấu hình; Desk có bConfigurationAudited=true cùng AuditRevision không rỗng do người dựng xác nhận, không tự bật từ BeginPlay.

### 7.3. OpenSession theo thứ tự

```text
OpenSession(CallerDesk, Guide, Sources):
  result = REJECTED
  if bEverOpened: return ALREADY_OPENED_ONCE
  if State == Error or State == Ended: return INVALID_STATE
  if !ValidateRegistry(...): EnterError(Reason); return

  bSessionOpen = false
  Clear and Invalidate Timer by Handle(SweepHandle)
  Perception.SetSenseEnabled(AISense_Hearing, false)
  Rows.Empty
  for index 0..2:
      make row from validated source metadata
      all observation flags false, serials/times zero
      Rows.Add(row)
  ReceiptSerial = 0
  RawReceiptCount = 0
  AcceptedPositiveCount = 0
  NegativeUpdateCount = 0
  RejectedReceiptCount = 0
  PublishSerial = 0
  SessionId = SessionId + 1
  bEverOpened = true
  LastSweepTime = Get Game Time in Seconds
  State = Ready
  bSessionOpen = true
  Perception.SetSenseEnabled(AISense_Hearing, true)
  Set Timer by Event(SweepKnowledge, 0.1, Looping=true) -> SweepHandle
  PublishCurrent(LastSweepTime, SESSION_OPENED)
  result = OPENED
```

[SetSenseEnabled, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Perception/UAIPerceptionComponent/SetSenseEnabled?application_version=5.5) chỉ bật/tắt sense đã có cấu hình. Nó không tự thêm Hearing vào một component thiếu config. Nếu pin sense chọn sai hoặc config bị xóa, không thể chữa bằng gọi node nhiều lần.

### 7.4. Bind một lần, không thêm handler mỗi lần bấm

Thêm event On Target Perception Updated trực tiếp từ Perception component của Blueprint, cho nó gọi ReceiveObservation. Không Bind Event lặp trong OpenSession hoặc input. Nếu dùng binding bằng graph thay cho event sẵn, phải lưu/chỉ thực hiện một lần và Unbind đúng delegate khi kết thúc.

## 8. ReceiveObservation: đọc stimulus nhưng chỉ công bố hiểu biết hợp lệ

### 8.1. Thêm quyền sở hữu vào graph khởi tạo

Trên BP_ListenerGuide, thêm ExpectedDesk ref Instance Editable và gán Desk trong level. On Possess của controller kiểm Guide.ExpectedDesk hợp lệ rồi lưu OwnerDesk đúng ref đó. Desk cũng kiểm GuideRef.ExpectedDesk=self trước thủ tục chờ controller. Đây là đường gán OwnerDesk cụ thể; không lấy “Actor đầu tiên tìm thấy” hoặc tự nhận bất kỳ CallerDesk nào.

### 8.2. Guard chung trước khi tách nhánh dương/âm

Trong On Target Perception Updated, đưa Actor và Stimulus vào ReceiveObservation, không gọi lại GetActorsPerception để thay stimulus vừa nhận bằng trạng thái có thể khác. Dùng Get Sense Class for Stimulus để đối chiếu AISense_Hearing, rồi Break AIStimulus lấy các field cần dùng.

```text
ReceiveObservation(Actor, Stimulus):
  if !bSessionOpen or State != Ready: return
  Now = Get Game Time in Seconds
  if !ValidateLiveReferences(): EnterError(Reason); return
  if Now < LastSweepTime or Now - LastSweepTime > 0.5:
      EnterError(EVIDENCE_GAP); return
  RawReceiptCount += 1
  ReceiptSerial += 1
  if RawReceiptCount > 64:
      EnterError(RECEIPT_LIMIT); return
  if GetSenseClassForStimulus(Stimulus) != AISense_Hearing:
      Reject(WRONG_SENSE); return
  if Actor invalid:
      Reject(INVALID_SOURCE); return
  Index = exact reference search in Registry
  if Index not in 0..2:
      Reject(UNREGISTERED_SOURCE); return
  Row = Rows[Index]
  Break AIStimulus
  if SuccessfullySensed == false:
      ApplyNegativeUpdate(Index, Row, Now)
      return
  ApplyPositiveUpdate(Index, Row, Now, Stimulus)
```

ValidateLiveReferences kiểm Guide/controller hai chiều, OwnerDesk và ba source còn sống, vị trí Guide/source còn trong dung sai fixture. Nó không phụ thuộc nội dung UI. Kiểm reference trước khi đọc vị trí hay metadata; một lỗi này làm phiên Error thay vì chỉ bỏ một hàng, vì fixture ba nguồn không còn đúng hợp đồng.

Reject chỉ tăng RejectedReceiptCount, log SessionId/ReceiptSerial/Reason và trở về. Nó không ghi hàng, không Refresh UI bằng dữ liệu của Actor bị loại và không tăng AcceptedPositiveCount. Counter raw vẫn tăng để giới hạn cả dữ liệu ngoài bài.

### 8.3. Bản cập nhật dương

Guard dương kiểm Tag chính xác bằng Row.SourceId. Kiểm Age >=0 và <=1,0; Strength nằm trong [0,1000000]; mỗi thành phần StimulusLocation và ReceiverLocation nằm trong [-1000000,1000000]. Các miền hữu hạn này là hợp đồng lab để loại số không dùng được; không coi vector zero mặc nhiên sai.

Kiểm StimulusLocation cách ExpectedLocation của source không quá 2 uu. Với source đứng yên và NoiseLocation=self location, một sai lệch lớn cần điều tra đường phát hoặc dữ liệu khác phiên. Không sửa bằng cách thay vị trí stimulus bằng GetActorLocation mới rồi gọi là đã xác nhận.

```text
ApplyPositiveUpdate(Index, Row, Now, Stimulus):
  if Tag != Row.SourceId: Reject(TAG_MISMATCH); return
  if !PositiveFieldsWithinContract: Reject(INVALID_POSITIVE_FIELDS); return
  if Distance(StimulusLocation, Registry[Index].ExpectedLocation) > 2:
      Reject(SOURCE_LOCATION_MISMATCH); return
  Row.bHasAnyUpdate = true
  Row.LastUpdateWasSuccessful = true
  Row.LastUpdateReceiptTime = Now
  Row.bHasPositive = true
  Row.LastPositiveReceiptTime = Now
  Row.LastPositiveReceiptSerial = ReceiptSerial
  Row.LastPositiveLocation = StimulusLocation
  Row.LastPositiveStrength = Strength
  Row.LastPositiveStimulusAge = Age
  Set Array Elem(Rows, Index, Row, SizeToFit=false)
  AcceptedPositiveCount += 1
  Log ACCEPT_POSITIVE with source and actual stimulus fields
  PublishCurrent(Now, POSITIVE_UPDATED)
```

### 8.4. Bản cập nhật âm

Một bản âm đã qua đúng sense và Actor registry chỉ cập nhật trạng thái chẩn đoán:

```text
ApplyNegativeUpdate(Index, Row, Now):
  Row.bHasAnyUpdate = true
  Row.LastUpdateWasSuccessful = false
  Row.LastUpdateReceiptTime = Now
  Set Array Elem(Rows, Index, Row, SizeToFit=false)
  NegativeUpdateCount += 1
  Log NEGATIVE_UPDATE with source, ReceiptSerial, Now
  PublishCurrent(Now, NEGATIVE_RECORDED)
```

## 9. Rà memory, chọn hàng và tạo snapshot

### 9.1. EvaluateKnowledge không đọc lại ý định ở source

Hàm nhận Now một lần từ caller. Duyệt ba hàng, kiểm SourceRef còn sống qua ValidateLiveReferences, rồi tính ApplicationAge chỉ khi bHasPositive=true. Tuổi âm dẫn tới Error vì đồng hồ phiên không còn đơn điệu theo hợp đồng. Không Clamp tuổi âm thành zero để giấu vấn đề.

```text
EvaluateKnowledge(Now):
  SelectedIndex = -1
  BestReceiptSerial = -1
  for Index = 0..2:
      Row = Rows[Index]
      Row.bFresh = false
      Row.ApplicationAge = 0
      if Row.bHasPositive:
          AgeNow = Now - Row.LastPositiveReceiptTime
          if AgeNow < 0: EnterError(NON_MONOTONIC_GAME_TIME); return invalid
          Row.ApplicationAge = AgeNow
          Row.bFresh = AgeNow < 3.0
      Set Array Elem(Rows, Index, Row, SizeToFit=false)
      if Row.bFresh and Row.LastPositiveReceiptSerial > BestReceiptSerial:
          BestReceiptSerial = Row.LastPositiveReceiptSerial
          SelectedIndex = Index
  return valid, SelectedIndex
```

Chọn serial dương lớn nhất trong các hàng Fresh nghĩa là **bản dương được nhận sau cùng**, không phải nguồn phát sau cùng hoặc gần nhất. B ở xa hơn nhưng callback tới sau A thì B có thể được chọn. Đó là policy có tên, không phải lỗi của distance.

### 9.2. PublishCurrent gán đầy đủ mọi field

Khi Ready/Open, gọi EvaluateKnowledge(Now). Kết quả invalid thì return vì EnterError đã lo view cuối; SelectedIndex=-1 thì tạo view trung tính dưới đây:

- bHasRecentSignal=false.
- SourceId=None, SourceName=“Chưa có nguồn gần đây”.
- CaptionText=“Chưa nhận tín hiệu hợp lệ mới trong khoảng ghi nhớ.”
- LastReceiptSerial=0; tuổi không hiển thị.
- StateLabel=“Sẵn sàng”, StatusText giải thích đây là knowledge ứng dụng.

Nếu có index, sao SourceId/DisplayName/Caption từ Row đã audit; ReceiptAgeSeconds=ApplicationAge; StatusText=“Ghi nhớ từ lần nhận gần đây, không khẳng định nguồn đang phát”. Không lấy Caption mới trên source mỗi lần Publish. Mọi Publish tăng PublishSerial, gán SessionId và đầy đủ view, lưu LastPublishedView rồi broadcast OnKnowledgePublished; không để field cũ sót lại.

### 9.3. Timer quét chỉ có một handle

SweepKnowledge chỉ làm việc khi Ready/Open. Lấy Now, kiểm Now-LastSweepTime trong [0,0,5], sau đó LastSweepTime=Now. ValidateLiveReferences trước khi gọi PublishCurrent. Nếu callback đã khiến phiên Error, timer return mà không sửa state.

### 9.4. Ví dụ dữ liệu dựng để kiểm logic

Bảng dưới là đầu vào giả lập cho người học tính tay, **không phải log engine**:

| Thời gian nhận | Thao tác trên knowledge | Kết quả logic |
|---:|---|---|
| 10,00 | Positive A được chấp nhận, serial=1 | A Fresh, chọn A |
| 10,80 | Positive B được chấp nhận, serial=2 | A/B Fresh, chọn B |
| 11,50 | Negative B qua guard chung | Không làm mới mốc B; vẫn có thể chọn B |
| 13,00 | Rà bằng Now=13,00 | A hết hạn; B còn Fresh 2,20 giây |
| 13,80 | Rà bằng Now=13,80 | B chạm TTL, không còn hàng Fresh |

## 10. Desk, Widget và dọn vòng đời

### 10.1. Input không đi tắt tới giao diện

Desk có GuideRef, SourceRefs[3], WidgetClass và bInputReady=false. Sau thành công của startup, Enable Input với PlayerController của người dùng trong level một người chơi; chỉ Desk nhận phím 1/2/3/X của lab, không nhân binding ở từng source.

Phím 1 gọi RequestSource(0), phím 2 gọi index1 và phím3 gọi index2. RequestSource kiểm bInputReady, controller State=Ready/Open, index0..2 và source còn sống, rồi EmitOnce(self). Nó chỉ hiển thị một dòng phụ “yêu cầu Submitted/Rejected”; tuyệt đối không ghi SourceName/CaptionText của view knowledge.

Phím X đóng phiên. Input lặp khi chưa Ready hoặc sau Stop phải bị từ chối, không mở phiên mới. Muốn các ca nền độc lập, khởi động lại level để có controller/source mới. Đây là reset được chọn cho bài này, không có nút Resume bí mật.

### 10.2. WBP_ChimeKnowledge

Tạo các TextBlock StateText, SourceText, CaptionText, AgeText và StatusText. Tạo hàm ApplyView nhận ST_ChimeView:

1. Gán StateText từ StateLabel.
2. Gán SourceText và CaptionText trong mọi nhánh.
3. Nếu bHasRecentSignal=true, format ReceiptAgeSeconds thành “nhận cách đây … giây game”; nếu false, AgeText=“—”.
4. Gán StatusText nguyên ý nghĩa của snapshot.
5. Không giữ SourceRef, không tạo timer và không tự tìm Actor.

Desk bind dispatcher tới HandleKnowledgePublished. Handler kiểm Widget hợp lệ rồi ApplyView. Nếu widget bị mất ngoài hợp đồng trong lúc chạy, Desk StopSession với ViewLost thay vì tiếp tục coi hiển thị đã được bàn giao. Có thể thêm guard này trong timer kiểm ở Desk, nhưng để tránh timer thứ ba, Desk kiểm ở handler mỗi Publish và tại input; lần Publish định kỳ kế tiếp sẽ phát hiện.

### 10.3. StopSession đóng cổng trước

```text
StopSession(Reason):
  if State == Ended: return
  bSessionOpen = false
  Clear and Invalidate Timer by Handle(SweepHandle)
  Perception.SetSenseEnabled(AISense_Hearing, false)
  for each Row:
      clear bHasPositive, bFresh and positive serial
      write row back
  State = Stopped unless caller is EnterError
  PublishTerminalView(Reason, no source/caption from history)
```

EnterError gọi cùng phần dọn nhưng đặt State=Error và giữ ErrorReason. PublishTerminalView không gọi EvaluateKnowledge của nhánh Ready, tránh vòng lặp Error→Publish→Evaluate→Error. Nó gán đủ field trung tính và tăng PublishSerial nếu vẫn còn Desk nhận view.

Desk nhận terminal view thì tắt bInputReady và Disarm cả ba nguồn còn sống; callback muộn return ở cổng bSessionOpen. Desk.EndPlay clear StartupHandle, StopSession nếu controller còn sống, Disarm nguồn, unbind đúng handler và RemoveFromParent widget. Không hủy source đặt sẵn trong level.

### 10.4. EndPlay và mất quyền điều khiển

On UnPossess gọi phần dọn trước khi bỏ ExpectedGuide; không dùng GetPawn sau khi đã mất quyền như thể ref vẫn tồn tại. EndPlay của controller đặt bSessionOpen=false, clear timer, disable sense khi component còn hợp lệ, clear memory và kết thúc dispatcher theo phạm vi sở hữu; State=Ended. Không phụ thuộc thứ tự EndPlay giữa các Actor để gửi một UI cuối.

## 11. Lắp level và nghiệm thu đầu-cuối

### 11.1. Thủ tục startup của Desk

Đặt Guide.ExpectedDesk=self Desk, gán GuideRef và ba SourceRefs trên Desk; mỗi source gán AuthorizedDesk=Desk. Desk.BeginPlay tạo Widget, đặt view Setup, rồi dùng StartupHandle kiểm Guide.GetController mỗi 0,1 giây, tối đa 20 lần. Chưa có controller đúng lớp thì chờ; hết giới hạn thì SetupTimeout, clear handle và giữ input tắt.

Khi có AIC: kiểm quan hệ Pawn/controller hai chiều và Guide.ExpectedDesk, bind đúng một handler OnKnowledgePublished, gọi OpenSession, rồi Arm cả ba source. Chỉ khi cả ba bAccepted=true mới bInputReady=true và EnableInput. Nếu một source arm thất bại, Disarm tất cả, StopSession(SourceArmFailed), không mở lại trên cùng instance.

### 11.2. Checklist dựng trước khi Play

1. Tạo đúng struct/enum, compile từng Blueprint từ dữ liệu nền tới source/controller/Desk/Widget.
2. Kiểm Hearing config theo bảng, không thêm Sight và không trộn PawnSensing.
3. Đặt ba nguồn theo tọa độ, kiểm ID, nội dung, ExpectedLocation và reference hai chiều.
4. Kiểm các graph ghi lại Array of Struct bằng Set Array Elem, không chỉ sửa bản sao.
5. Kiểm event Perception gọi đúng ReceiveObservation và không bind lặp.
6. Kiểm cả hai handle Startup/Sweep có đường dọn, không có timer trong Widget.
7. Tạo hồ sơ engine/build/map và audit revision trước khi chạy.

Compile thành công chỉ qua cổng graph; ca runtime vẫn NOT RUN. Khi compile lỗi, ghi node/pin/thông báo cụ thể rồi sửa trước, không tiếp tục điền bảng dự kiến như đã thử.

### 11.3. Ma trận ca hữu hạn

Các ca dưới đây không cộng dồn trừ khi cột thao tác nói rõ. Mỗi ca dùng trạng thái nền mới. Không chỉnh Hearing Range để ép nguồn C thành ca dương rồi tiếp tục gọi đó là baseline.

| ID | Thao tác và đầu vào | Điều cần quan sát | Chưa chứng minh |
|---|---|---|---|
| H01 | Mở level, không bấm chuông | Setup→Ready, ba hàng không positive, UI trung tính, một SweepHandle | Chưa thử đường noise event |
| H02 | Từ Ready, bấm 1 một lần | Source A có REQUEST; khi callback hợp lệ tới thì A Fresh và caption A | REQUEST một mình chưa đủ |
| H03 | Phiên mới, bấm 2 một lần | B được xử lý cùng bộ guard, caption B sau receipt hợp lệ | Không suy B “to” hơn A từ Strength |
| H04 | Phiên mới, bấm 3 | C có REQUEST; trong cửa sổ quan sát hai giây game không có positive được chấp nhận của C với baseline này | Không có callback không chứng minh source chưa gọi API |
| H05 | Sau positive A của H02, không phát thêm | Khi tuổi nhận chạm TTL, lần rà tiếp theo xóa bHasRecentSignal; có thể giữ hàng lịch sử | Không phụ thuộc delegate quên |
| H06 | A rồi B, mỗi lần cách ≥0,75 giây và chờ receipt | Chọn serial dương nhận sau cùng; memory vẫn đúng ba hàng | Không suy thứ tự phát từ serial nhận |
| H07 | Bấm A hai lần trong <0,75 giây | Lần hai SOURCE_COOLDOWN, không tăng SendSerial | Không khẳng định số callback theo số phím |
| H08 | Revision NEG_TAG: pin Tag của ReportNoiseEvent nguồn A đổi thành Other | Actor đúng nhưng TAG_MISMATCH; không sửa positive row | Đây là fixture âm có graph khác, không baseline |
| H09 | Revision NEG_ACTOR: chuông D ngoài registry báo event với Tag Chime_A | UNREGISTERED_SOURCE nếu callback tới, không đổi caption | Tag không xác thực danh tính |
| H10 | Đang có A Fresh, nhấn X | State Stopped, UI terminal trung tính, handle dọn; callback muộn không tái mở | Không nói hàng đợi engine đã rỗng |
| H11 | Ready rồi hủy nguồn B bằng ca chẩn đoán | Phiên Error ở cổng kiểm reference tiếp theo, không dùng lịch sử như fixture còn đủ | Không đòi source đã hủy phải phát delegate |
| H12 | Giữ scene nền, thử đủ tám yêu cầu A hợp lệ rồi yêu cầu thứ chín | Nguồn chặn SOURCE_REQUEST_LIMIT, không gọi API lần chín | Receipt count không phải ACK count |
| H13 | Cố tình làm lần rà trễ quá 0,5 giây game trong revision thử | EVIDENCE_GAP, clear knowledge và không xuất Ready view tiếp | Không phải phép đo solver/hiệu năng |
| H14 | Thiếu SourceRefs[1] trước khi mở | Setup bị từ chối, input không sẵn, không có phiên hợp lệ một phần | Widget tồn tại không nghĩa setup qua |

H04 dùng khoảng cách 1400 uu, cách xa biên 800. Nếu có positive C, trước tiên đối chiếu receiver location, Hearing Range hiệu lực, Loudness/MaxRange, instance/controller và revision cảnh. Không đổi oracle theo log đầu tiên mà chưa kiểm đầu vào. H13 là ca có chủ đích phá hợp đồng lịch, không cần chèn chờ bận làm nóng CPU; có thể tạm thay chu kỳ timer trong bản ca thử được ghi rõ, rồi kiểm mã gap.

NEG_ACTOR chỉ cần một Actor chuông chẩn đoán đứng gần, Custom Event gọi Report Noise Event với Instigator=self, Tag=Chime_A và cùng các pin còn lại. Không thêm D vào Registry. Gọi nó một lần từ graph ca thử có tên, ghi đây là đường chẩn đoán không qua EmitOnce của baseline. Sau đó phục hồi revision gốc và khởi động phiên mới.

### 11.4. Hồ sơ chứng cứ của một ca

Ghi chung một bộ trường:

```text
CaseId / AssetRevision / EngineVersion / Build / Map
GuideRef + ControllerRef / HearingRange / MaxAge / ForgetStaleActors
Source Actor instance / SourceId / expected and actual position
Source REQUEST: source SendSerial / game time / exact API input
Receiver RECEIPT: ReceiptSerial / Actor / Sense / Success / Tag / Age
Decision: ACCEPT_POSITIVE / NEGATIVE_UPDATE / Reject reason
Memory: positive serial / receipt time / Fresh / ApplicationAge
View: SessionId / PublishSerial / selected id / state
Expected / Observed / PASS-FAIL-INCONCLUSIVE-NOT RUN / evidence
```

PASS nghĩa tiêu chí của hàng có bằng chứng phù hợp. FAIL nghĩa đã có điều kiện/quan sát trái hợp đồng. INCONCLUSIVE nghĩa dữ liệu thu được chưa phân biệt được kết luận; ví dụ không biết listener có Ready trước yêu cầu thì việc không nhận không xác nhận đúng phạm vi. NOT RUN là chưa thực hiện, không phải dạng PASS yếu.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bấm A là caption A hiện dù receiver chưa Ready | Desk đi tắt tới TextBlock, khiến yêu cầu bị trình bày như bằng chứng đã nghe và che lỗi Perception | Chỉ PublishCurrent thay knowledge view; giữ Submitted ở vùng riêng và đối chiếu H01/H02 cùng log Ready/RECEIPT |
| Không có callback gần quầy | Config sense, affiliation, possession hoặc thời điểm mở có thể sai; đổi range tùy tiện sẽ che lỗi setup thay vì giải thích sự im lặng | Audit Hearing, kiểm hai chiều Pawn/controller và log Ready trước REQUEST; giữ nguồn gần chuẩn rồi xét từng biến |
| Mọi callback mang Actor Desk | Instigator trỏ tới nơi giữ input làm mất danh tính ba nguồn; registry sẽ từ chối hoặc người sửa sai có thể gán nhầm nội dung | Nối self trong BP_ExhibitChime vào Instigator; đối chiếu exact Actor callback với từng source instance, không chữa bằng đổi registry thành Desk |
| Tag đúng là được hiển thị | Bỏ guard registry cho phép Actor ngoài bài dùng cùng Name để làm thay đổi chú thích, nên nhãn không còn chứng minh nguồn | Kiểm exact ref trước Tag; chạy H09 độc lập và xác nhận Rejected tăng nhưng positive row/AcceptedPositiveCount không đổi |
| Có log ACCEPT nhưng UI cứ NoRecentSignal | Chỉnh bản sao struct mà chưa ghi mảng, hoặc publish trước ghi, khiến log và snapshot đọc hai trạng thái khác nhau | Set Array Elem đúng index trước Evaluate/Publish; đối chiếu LastPositiveReceiptSerial trong hàng với serial của snapshot thay vì chỉ nhìn log ACCEPT |
| Caption tồn tại vô hạn | Chờ delegate quên hoặc reset Sweep timer theo mỗi event làm đường hết hạn ứng dụng không chạy như thiết kế | Dùng một lịch quét độc lập và TTL từ positive receipt; thử H05 không phát thêm, ghi tuổi và lần công bố trung tính đầu tiên |
| Bản âm làm tuổi về zero | Ghi chung time cho mọi bản cập nhật kéo dài chữ “gần đây” dù không có bản dương mới, làm sai nghĩa memory | Tách LastUpdateReceiptTime và LastPositiveReceiptTime; chỉ nhánh dương làm mới mốc, đối chiếu bảng tính tay 9.4 và bài 1 |
| Nguồn hết hạn mà UI vẫn nói đang nghe | Dùng câu chữ nhận biết liên tục cho ký ức rời rạc khiến người xem hiểu quá mức bằng chứng dù dữ liệu TTL có thể đúng | Ghi “đã nhận gần đây”, nêu tuổi từ receipt và thay đủ field bằng placeholder sau TTL; không chỉ ẩn AgeText |
| Sau Stop, view quay về Ready | Cổng phiên đặt sau xử lý callback hoặc timer chưa clear cho phép công việc muộn công bố dữ liệu sau terminal state | Đóng bSessionOpen trước dọn, clear handle và giữ PublishTerminalView ngoài nhánh Ready; thử H10 với callback muộn mà không mở lại controller |
| Bấm nhiều lần làm mảng tăng | Add row theo callback tạo duplicate, làm một nguồn có nhiều tuổi/serial và phá giới hạn công việc của lần rà | Tạo đúng ba hàng lúc mở; callback chỉ Set Array Elem, kiểm H06 và Array Length sau từng bản cập nhật |
| Source bị hủy gây truy cập lỗi | Dereference trước IsValid hoặc Widget giữ Actor làm vòng đời hiển thị phụ thuộc instance đã mất và có thể dùng lịch sử như fixture còn đủ | Kiểm ref ở controller trước metadata/vị trí; Widget chỉ nhận snapshot, H11 phải tới Error ở cổng kiểm tiếp theo thay vì tự sinh source thay thế |
| Đếm REQUEST khác RECEIPT rồi gọi là mất gói | Áp quan hệ ACK không có trong API biến hai counter khác nghĩa thành tỷ lệ lỗi giả, dẫn tới sửa sai subsystem | Tách log phát, nhận, dương/âm và bị loại; ghi cửa sổ cùng trạng thái listener, không tạo tỷ lệ giao nhận từ SendSerial/ReceiptSerial |

## 13. Bài thực hành

Các bài không cộng dồn và có thể giải trên bảng hoặc pseudocode. Đầu vào giả lập kiểm logic ứng dụng, không thay kết quả Perception runtime. Trình tự đi từ tính TTL, qua guard và đánh giá bằng chứng, tới đổi policy và thiết kế bàn giao. Mỗi lời giải phải có đầu vào → quyết định → lý do; bài 1 nộp bảng, bài 2 nộp thứ tự guard/counter, bài 3 nộp kết luận có giới hạn, bài 4–5 nộp hợp đồng hoặc pseudocode cùng cách kiểm.

### Bài 1 — Hai nguồn và một cập nhật âm

KnowledgeTTL=3,0. A có positive receipt lúc 20,00 serial1; B có positive receipt lúc 21,20 serial2; B có negative update lúc 22,00. Tại Now=22,50 và Now=24,20, hãy ghi Fresh từng hàng, lựa chọn và câu UI phù hợp. Nêu trường thời gian nào không được làm mới bởi bản âm.

### Bài 2 — Đúng tên nhưng sai Actor

Một callback Hearing thành công có Tag=Chime_A, Age=0,1 và vị trí gần A, nhưng Actor là D ngoài registry. Nhánh nào kết thúc xử lý? AcceptedPositiveCount, ReceiptSerial và mảng Rows đổi thế nào? Viết thứ tự guard đủ để không đọc metadata D như của A.

### Bài 3 — Chỉ có bằng chứng ở nguồn

Người học đưa log REQUEST của C ở vị trí 1400 uu và ảnh UI NoRecentSignal sau hai giây. Không có hồ sơ Ready/HearingRange/ReceiverLocation. Họ kết luận hệ thống đã kiểm đúng phạm vi 800. Hãy đánh giá mức kết luận, chỉ ra ít nhất ba dữ kiện cần bổ sung và phân biệt “chưa ghi nhận callback” với “không có yêu cầu phát”.

### Bài 4 — Đổi policy tuổi

Đội UI muốn “chú thích còn ba giây sau mọi bản cập nhật, kể cả bản âm”. Hãy mô tả điều gì thay đổi về ngữ nghĩa so với bài, cho một ví dụ làm thời hạn kéo dài, rồi đề xuất câu chữ UI hoặc policy để không gọi bản âm là tín hiệu mới. Không chỉ sửa tên biến.

### Bài 5 — Bàn giao ca Stop có thể kiểm lại

Một phiên Ready đang chọn B và chỉ được mở một lần trên controller hiện tại. Sau X, có callback đến muộn và Widget vẫn còn sống. Viết thứ tự thao tác của Stop và guard callback để UI không tái mở. Nộp pseudocode hoặc thứ tự graph, một bảng “trước Stop / sau terminal view / sau callback muộn” cho state, cổng phiên, memory và view, cùng hai loại bằng chứng xác nhận đường ứng dụng đã dừng. Phân biệt kết quả ấy với điều chưa biết về hàng đợi engine; không thêm nút Resume vào lời giải.

## 14. Câu hỏi tự kiểm tra

1. Report Noise Event có bắt buộc phải phát một tệp âm thanh ra loa không? Vì sao?
2. MaxRange=0 có làm mọi listener nghe được dù Hearing Range của nó nhỏ không?
3. Tại sao cần cả Actor registry và Tag, dù fixture chỉ có ba chuông?
4. Max Age, tuổi stimulus và ApplicationAge có thay nhau dùng được không?
5. Tại sao một bản âm không làm mới LastPositiveReceiptTime trong policy này?
6. Vì sao không dùng SessionId tự tạo để khẳng định callback đang chờ thuộc lần mở mới?

### Đáp án thực hành

<details>
<summary>Mở sau khi đã tự giải năm bài</summary>

**Bài 1.** Tại 22,50, A tuổi 2,50 và B tuổi 1,30: cả hai Fresh, chọn B vì serial dương 2 lớn hơn 1. UI nói đã nhận B gần đây, không nói đang nghe B. Bản âm lúc 22,00 chỉ sửa LastUpdate, không sửa LastPositiveReceiptTime=21,20. Tại 24,20, A tuổi 4,20 và B tuổi 3,00: không hàng nào Fresh do hợp đồng dùng dấu nhỏ hơn 3,0, không gồm đúng biên. View trung tính và tuổi không hiển thị. Đây là phép tính logic với đầu vào đề, không xác nhận thời điểm delegate của engine.

**Bài 2.** RawReceiptCount/ReceiptSerial tăng sau cổng phiên và live references, nhưng guard tìm exact Actor ref thất bại với UNREGISTERED_SOURCE. RejectedReceiptCount tăng; AcceptedPositiveCount và Rows không đổi. Kiểm phiên/vòng đời → giới hạn raw → đúng sense → Actor hợp lệ → registry index → rồi mới Tag và các field dương. Vị trí và tên giống không biến D thành instance A.

**Bài 3.** Chưa đủ kết luận về phạm vi: có bằng chứng yêu cầu ở nguồn, còn receiver có thể chưa mở hoặc cấu hình khác. Cần log Ready trước request, config range/Loudness/MaxRange hiệu lực, controller/Pawn đúng và vị trí receiver thực; thêm cửa sổ quan sát và revision. Ghi INCONCLUSIVE cho kiểm phạm vi, không tự viết FAIL hoặc PASS. “Không quan sát callback trong cửa sổ” không phủ nhận một REQUEST đã có log.

**Bài 4.** Đó là policy gần đây theo mọi cập nhật chứ không theo tín hiệu dương. Positive lúc 10, âm lúc 12 sẽ kéo hạn tới 15 thay vì 13 nếu cùng TTL 3. Không được gọi âm là chuông mới. Có thể giữ policy gốc cho caption tín hiệu và hiển thị thời gian bản cập nhật cuối ở vùng chẩn đoán riêng; hoặc đổi nhãn thành “trạng thái được cập nhật gần đây”, có field phân biệt dương/âm và không dùng nó để khẳng định một chuông mới. Nếu chọn policy mới, sửa cả điều kiện, tên field, lời UI và oracle/đáp án liên quan; giữ revision mới riêng để không so nó như baseline cũ.

**Bài 5.** Đóng bSessionOpen trước, clear timer, disable Hearing, clear positive/Fresh, gán State=Stopped và công bố view trung tính đầy đủ; Desk tắt input và disarm nguồn. Callback đầu tiên kiểm phiên/state nên return trước counter, Rows hay view. Bảng logic cần thể hiện: trước X là Ready/Open với B Fresh; sau terminal là Stopped/Closed, không positive/Fresh được dùng và không caption lịch sử; sau callback muộn giữ nguyên kết quả terminal. Không kiểm bHasAnyUpdate=false nếu graph chỉ clear các cờ dương, vì metadata chẩn đoán có thể còn. Bằng chứng phù hợp là terminal snapshot/state gắn đúng controller cùng handle/input đã dọn, và trace đường callback dừng ở guard mà không có ACCEPT hay Ready publish mới. Không có log ACCEPT đứng riêng chưa chứng minh mọi cleanup đúng. Những dữ kiện ấy xác nhận đường ứng dụng trong phạm vi quan sát, không chứng minh hàng đợi engine rỗng hoặc sense chưa từng xử lý gì.

</details>

### Đáp án tự kiểm tra

<details>
<summary>Mở phần giải thích sáu câu</summary>

1. Không. Đây là sự kiện phần mềm cho AI Hearing; đường phát Audio Component cho người dùng nghe là hệ thống khác. Bài không dùng loa/microphone làm điều kiện.
2. Không. Giá trị ấy không thêm giới hạn từ nguồn, nhưng listener vẫn có phạm vi riêng. Phải giữ Loudness và config thực khi so ca.
3. Actor xác định instance đã khai báo, Tag xác định nhãn của bản dương. Chỉ một điều kiện có thể gắn nhầm dữ kiện hoặc nhận source ngoài phạm vi ứng dụng; đây vẫn không phải cơ chế bảo mật.
4. Không. Chúng thuộc cấu hình/lịch xử lý engine và policy ứng dụng khác nhau. ApplicationAge của bài đo từ receipt bằng đồng hồ game, không tự đổi thành tuổi xảy ra sự kiện.
5. Vì bản âm không chứng minh có sự kiện dương mới. Làm mới mốc sẽ kéo dài chữ “đã nhận tín hiệu gần đây” bằng thông báo đổi trạng thái, trái hợp đồng.
6. Vì API của bài không gắn SessionId ấy vào stimulus. Một callback muộn không tự mang bằng chứng thuộc lần mở nào; fixture tránh mở lại cùng instance và đóng cổng trước cleanup.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1 và scope chỉ mô tả AI Perception trong bảo tàng ảo, không có thu âm hoặc theo dõi bên ngoài.
- [ ] Hearing config, affiliation, Max Age và engine version được ghi rõ.
- [ ] Source Instigator chính là Actor nguồn, Tag kiểu Name đúng ID.
- [ ] Source không autoplay, có cooldown và giới hạn request.
- [ ] Listener chỉ mở một lần trên mỗi controller instance.
- [ ] Callback kiểm phiên, sense, Actor, registry và field dương theo đúng thứ tự.
- [ ] Mảng có đúng ba hàng; sửa struct rồi ghi lại bằng Set Array Elem.
- [ ] Positive và negative giữ mốc thời gian riêng, không làm mới TTL bằng bản âm.
- [ ] UI nói ký ức gần đây, không khẳng định nguồn đang phát.
- [ ] Timer và terminal view có đường dọn không tái mở phiên.
- [ ] REQUEST, RECEIPT và ACCEPT không bị coi là một sự kiện có ACK.
- [ ] Ca chưa chạy giữ NOT RUN; dữ liệu dựng không gọi là log engine.
- [ ] Mỗi ca có revision, thông số, Expected/Observed và bằng chứng phù hợp.
- [ ] Bài tập được giải trước khi mở đáp án và nêu được giới hạn kết luận.
- [ ] H08 giữ REQUEST/RECEIPT riêng với TAG_MISMATCH, không công bố caption từ nút nguồn.
- [ ] H10 đối chiếu terminal view, state và handle/input; callback muộn không được công bố Ready mới.

## 16. Tài liệu tham khảo

- [AI Perception — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ai-perception-in-unreal-engine?application_version=5.6): cấu hình component/sense, sự kiện, Max Age và cơ chế quên; đối chiếu đúng nhánh Hearing.
- [UAISenseConfig_Hearing — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Perception/UAISenseConfig_Hearing?application_version=5.5): kiểm tên lớp, HearingRange và DetectionByAffiliation.
- [UAISense_Hearing::ReportNoiseEvent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Perception/UAISense_Hearing/ReportNoiseEvent?application_version=5.5): đối chiếu pin Instigator, NoiseLocation, Loudness, MaxRange và Tag.
- [FAINoiseEvent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Perception/FAINoiseEvent?application_version=5.5): tra dữ liệu event và phân biệt FName Tag với các kiểu tag khác.
- [OnTargetPerceptionUpdated — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Perception/UAIPerceptionComponent/OnTargetPerceptionUpdated?application_version=5.5): chú ý điều kiện source còn hợp lệ khi xử lý.
- [SetSenseEnabled — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Perception/UAIPerceptionComponent/SetSenseEnabled?application_version=5.5): bật/tắt sense đã được cấu hình, không tự tạo config.
- [Get Sense Class for Stimulus — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/Perception/GetSenseClassforStimulus): đối chiếu node phân loại stimulus; trang hiện đọc ở nhánh 5.9, cần kiểm bản cài.

Các nguồn đã được đối chiếu khi soạn, nhưng engine của project chưa được biết. Không dùng nhánh mặc định website để suy bản engine đang cài. Khác biệt pin/delegate phải ghi version rồi đối chiếu tài liệu/header tương ứng. Bài này chưa biên dịch, chạy thử hoặc đo hiệu năng; mọi kết quả thực nghiệm vẫn cần người dựng xác nhận.
