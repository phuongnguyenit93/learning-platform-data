# Sử dụng Timeline để điều khiển chuyển động và giá trị theo thời gian

> **Trọng tâm bài học:** Biến một đường cong theo thời gian thành chuyển động có thể đối chiếu bằng số, rồi điều khiển tiếp tục, đảo chiều và giữ giữa chừng mà không tích lũy sai lệch. **Nguyên tắc cốt lõi:** Timeline cung cấp giá trị theo vị trí phát; hàm áp dụng phải luôn tính từ hai mốc đã khóa, còn yêu cầu được nhận, hình đang ở đâu và lượt phát đã kết thúc là ba loại bằng chứng khác nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo một Timeline trong Actor Blueprint, đặt đúng tên track, chiều dài và các key có đơn vị rõ ràng.
2. Tính trước giá trị trung gian của một đường cong Linear từng đoạn, rồi dùng một alpha chung cho vị trí và cường độ sáng.
3. Dựng chuyển động từ mốc A và B cố định, không lấy vị trí hiện tại làm mốc mới trong mỗi Update.
4. Phân biệt tiếp tục từ vị trí hiện tại với khởi động lại từ đầu; giải thích vì sao Stop khác Finished.
5. Kiểm tra độc lập các ca giữ, đảo chiều, đổi tốc độ, seek và kết thúc vòng đời bằng đúng instance cùng dữ liệu thời gian.
6. Bàn giao graph, bảng dự đoán và trạng thái kiểm thử trung thực, không coi bản vẽ công thức là kết quả đã chạy Unreal.

## 1. Bối cảnh và phạm vi: điều khiển một giá trị, không giao cả gameplay cho đồng hồ

Khay trưng bày trượt ra và đèn tăng sáng; người xem có thể giữ, tiếp tục hoặc đảo chiều. Phải phân biệt một đường cong sai với Target sai, lệnh restart nhầm hay một lớp cập nhật tích lũy theo frame.

Timeline phù hợp cho biến đổi nhỏ theo key do Actor kiểm soát, không thay bộ lập lịch nghiệp vụ hoặc đồng hồ mạng. [Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-in-unreal-engine?application_version=5.6)

Phạm vi bàn thử:

| Thuộc phạm vi | Ngoài phạm vi |
|---|---|
| Một Actor Blueprint có Timeline riêng | Nhiều máy khách và authority mạng |
| Khay trang trí không collision | Cửa chặn người chơi hoặc khay vật lý có tải trọng |
| Vị trí tương đối trong một cây Component ổn định | Root di chuyển có physics hoặc parent scale không đều |
| Float track với key cụ thể | Sequencer nhiều đối tượng, dựng phim và âm thanh cần đồng bộ |
| Yêu cầu đồng bộ nhận hoặc từ chối | Hứa rằng một lệnh gọi đã hoàn tất animation |
| Truy vết vị trí phát và kết quả áp dụng | Bảo đảm tần suất frame, FPS hoặc độ trễ thiết bị |

Các bảng và trace dưới đây là **dự đoán từ đặc tả**, chưa phải dữ liệu từ một lần chạy Editor. Người học phải thay trạng thái NOT RUN bằng kết quả thật sau khi thực hiện trên phiên bản của mình. Nội dung không tuyên bố đã mở, build hoặc chạy Unreal.

## 2. Tách thời gian, đường cong và đầu ra

### 2.1. Ba lớp của một chuyển động

Đừng nối track vào mesh ngay rồi chỉ nhìn nó chạy. Hãy đặt ba câu hỏi:

1. **Vị trí phát đang là bao nhiêu giây?** Gọi giá trị này là t.
2. **Đường cong trả về số gì tại t?** Gọi đầu ra của float track là Alpha.
3. **Alpha được biến thành trạng thái nhìn thấy ra sao?** Đó là hàm ánh xạ do bài thiết kế.

Khi biết cả ba, bạn có thể phát hiện sai ở đúng lớp. Ví dụ, Timeline ở t = 1 nhưng khay mới đi 20 cm không nhất thiết do Timeline chậm; có thể endpoint B chỉ cách A 40 cm thay vì 160 cm.

Mô hình của bàn thử:

```text
Vị trí phát t, đơn vị giây Timeline
    -> đường cong Progress(t)
    -> Alpha không có đơn vị
    -> ApplyProgress(Alpha)
         -> vị trí tương đối khay, đơn vị cm
         -> cường độ đèn, cùng đơn vị cài trong Point Light
```

Giây Timeline là tọa độ của track. Thời gian thật trôi qua để đi một đoạn còn phụ thuộc play rate và ngữ cảnh clock của phiên. Không đổi cách gọi đơn vị giữa chừng chỉ vì hai con số bằng nhau khi rate = 1.

### 2.2. Giá trị không tự chọn Target

Graph ngoài quyết định Target, hệ tọa độ và thời điểm khóa endpoint. Timeline phát đúng không bảo đảm sản phẩm đúng: nếu Set Relative Location trỏ vào Root thay vì TrayPivot, cả bệ có thể đi cùng khay.

Alpha cũng không luôn bằng t/length. Tại key (0.5,0.125) của bài, một phần tư thời gian chỉ cho alpha 0.125; thay bằng 0.25 sẽ bỏ curve đã thiết kế.

## 3. Đọc key, interpolation và chiều dài trước khi nối graph

### 3.1. Bộ key của SliderGallery

Tạo một float track tên Progress với năm key:

| Key | Time, giây Timeline | Value |
|---|---:|---:|
| K0 | 0.0 | 0.000 |
| K1 | 0.5 | 0.125 |
| K2 | 1.0 | 0.500 |
| K3 | 1.5 | 0.875 |
| K4 | 2.0 | 1.000 |

Chọn **Linear** cho các đoạn liên quan. Đường này có tốc độ thấp ở đoạn đầu và cuối, cao hơn ở giữa, nhưng vẫn là đường thẳng từng đoạn. Gọi nó là “nhịp chậm–nhanh–chậm theo các key” chính xác hơn gọi nó là cubic easing.

Tài liệu Keys and Curves cho phép chỉnh thời gian, giá trị và kiểu interpolation của key; kiểu của một key ảnh hưởng đoạn nối tới key tiếp theo. Với bàn thử này, hãy đọc lại từng key và đường nối thay vì chỉ chọn tất cả rồi tin rằng menu đã đặt đúng. [Keys and Curves, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/keys-and-curves-in-unreal-engine?application_version=5.6)

Không cần tái tạo ví dụ cửa trong tài liệu Epic. SliderGallery dùng dữ kiện riêng để người học tính được từng đoạn và so với snapshot.

### 3.2. Nội suy từng đoạn bằng số

Giữa K1 và K2:

```text
t0 = 0.5, a0 = 0.125
t1 = 1.0, a1 = 0.500

u = (t - t0) / (t1 - t0)
Alpha = a0 + u * (a1 - a0)
```

Tại t = 0.75:

```text
u = (0.75 - 0.5) / 0.5 = 0.5
Alpha = 0.125 + 0.5 * 0.375 = 0.3125
```

Tại t = 1.25, dùng đoạn K2–K3:

```text
u = (1.25 - 1.0) / 0.5 = 0.5
Alpha = 0.5 + 0.5 * 0.375 = 0.6875
```

Hai phép tính này đủ phát hiện trường hợp track đang dùng Linear từ hai key đầu-cuối duy nhất. Nếu t = 0.75 mà alpha = 0.375, bạn đang chạy một đường khác với đặc tả.

### 3.3. Khóa chiều dài và tùy chọn phát

Trong baseline:

- Timeline tên TL_Slide.
- Length = 2.0.
- Length Mode được xác nhận là dùng chiều dài 2.0 đã đặt, không để một key lạc ở thời gian xa hơn quyết định.
- AutoPlay tắt.
- Looping tắt.
- Play Rate khởi tạo bằng 1.0.
- Không có Event Track.
- Không bật cơ chế replication của Timeline cho bài một người chơi này.

Timeline Editor có các tùy chọn track, chiều dài, AutoPlay và Looping. Các tên biểu tượng có thể thay đổi giữa bản Editor; hãy đọc tooltip rồi ghi lại giá trị, không tìm theo vị trí ảnh chụp. [Editing Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/editing-timelines-in-unreal-engine?application_version=5.6)

Việc bỏ Event Track là một quyết định có chủ đích: lượt đầu cần chứng minh ánh xạ giá trị và điều khiển phát, chưa trộn tác dụng phụ của event bị vượt qua khi seek.

### 3.4. Chiều dài phải khớp đường cong

Key cuối, Timeline Length và length mode là ba dữ kiện cần ghi. Kết thúc playback chưa tự chứng minh đầu ra đạt B. Nếu thêm một đoạn thời gian sau key cuối, hình có thể đứng ở cuối trước Finished; nếu kết thúc sớm, có thể chưa đạt alpha 1. Bàn thử chặn Looping thay vì chờ một tín hiệu hoàn tất hữu hạn từ cấu hình lặp.

## 4. Ánh xạ từ alpha tới vị trí và ánh sáng

### 4.1. Endpoint cố định của khay

SliderGallery dùng hai mốc tương đối với Root:

```text
StartRelative = (0, 0, 60) cm
EndRelative   = (160, 0, 60) cm

DesiredRelative = StartRelative
                + Alpha * (EndRelative - StartRelative)
```

Có thể dùng Lerp (Vector) với A = StartRelative, B = EndRelative. Tại alpha = 0 nó cho A, tại alpha = 1 nó cho B. Tài liệu node hiện truy cập được là API 5.9; đối chiếu pin và tooltip của bản đang dùng trước khi dựng. [Lerp (Vector), Epic Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Math/Vector/Lerp_Vector)

Mỗi Update tính lại toàn bộ DesiredRelative từ hai mốc trên. Không cộng DesiredRelative vào vị trí hiện tại, cũng không thay A bằng Get Relative Location ngay trong Update.

### 4.2. Vì sao “Lerp từ vị trí hiện tại” là một bài toán khác?

Giả sử A = 0, B = 160 và alpha đang là 0.5. Công thức đúng cho vị trí 80.

Nếu bạn dùng vị trí hiện tại làm A:

- Lần đầu từ 0 cho 80.
- Lần tiếp theo, cùng alpha 0.5, lại từ 80 cho 120.
- Lần tiếp nữa cho 140.

Cùng một vị trí phát lại tạo các trạng thái khác nhau. Sai lệch phụ thuộc số lần Update, nên người dùng có thể thấy tốc độ khác giữa hai cấu hình máy hoặc khi dừng để debug.

Đó không phải “Lerp bị lỗi”. Bạn đã chọn một phép cập nhật có nhớ trạng thái trước, khác với phép dựng vị trí từ mốc. Bài này yêu cầu phép dựng không phụ thuộc lịch sử.

### 4.3. Một alpha, hai kênh có ý nghĩa

Khay và đèn dùng cùng alpha:

```text
TrayRelativeX = 160 * Alpha
LightIntensity = 200 + 800 * Alpha
```

Đèn là Point Light chỉ dùng để thấy tương quan thay đổi; đơn vị cường độ phải được giữ nguyên trong Details của cả lượt thử. Bài không so độ sáng bằng ảnh vì exposure, khoảng cách và vật liệu có thể làm cảm giác sáng khác nhau.

Công thức đèn là quy ước của sản phẩm mẫu, không phải mức sáng Epic khuyến nghị cho một không gian thật.

| t | Alpha | Khay Relative X, cm | Intensity đặt vào đèn |
|---:|---:|---:|---:|
| 0.00 | 0.0000 | 0 | 200 |
| 0.25 | 0.0625 | 10 | 250 |
| 0.50 | 0.1250 | 20 | 300 |
| 0.75 | 0.3125 | 50 | 450 |
| 1.00 | 0.5000 | 80 | 600 |
| 1.25 | 0.6875 | 110 | 750 |
| 1.50 | 0.8750 | 140 | 900 |
| 1.75 | 0.9375 | 150 | 950 |
| 2.00 | 1.0000 | 160 | 1000 |

Bảng là phép tính tham chiếu. Khi chạy liên tục, không yêu cầu Editor phải tạo frame đúng ở mọi t trong bảng. Dùng lượt seek chẩn đoán riêng nếu muốn kiểm một mẫu cụ thể.

### 4.4. Clamp không được che lỗi curve

Fixture clamp về [0,1] nhưng ghi RawAlpha và AppliedAlpha riêng. RawAlpha = 1.2 mà khay dừng ở 160 chỉ chứng minh lớp bảo vệ hoạt động, không chứng minh curve đúng. Với baseline Linear, raw/applied phải khớp trong sai số đã ghi.

## 5. Thiết kế các lệnh phát thành một hợp đồng nhỏ

### 5.1. Lệnh được nhận không có nghĩa animation đã xong

Tạo enum ESliderCommand:

- ContinueForward
- RestartForward
- ContinueBackward
- RestartBackward
- Hold
- SetRate

Tạo enum ESliderResult:

- Accepted
- AlreadyAtRequestedEnd
- RejectedNotReady
- RejectedClosed
- RejectedRate

Hàm RequestCommand có đầu vào Command và RateInput; chỉ SetRate dùng RateInput. Kết quả trả về ngay là quyết định xử lý yêu cầu. Đừng đặt output tên Completed nếu nó chỉ báo lời gọi Play đã được thực hiện.

Node điều khiển Timeline phân biệt Play/Reverse từ vị trí hiện tại với các biến thể bắt đầu từ đầu hoặc từ cuối. Stop giữ việc phát, còn rate và getter giúp điều tra đồng hồ. Bài gom các thao tác này vào một API để không có nhiều nơi tự điều khiển Timeline. [Timeline Nodes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-nodes-in-unreal-engine?application_version=5.6)

### 5.2. Chính sách khi đang ở endpoint

Bàn thử chọn:

| Yêu cầu | Vị trí phát trước lệnh | Quyết định của fixture |
|---|---:|---|
| ContinueForward | Gần 2.0, đang dừng | AlreadyAtRequestedEnd; không tăng số lượt hoàn tất |
| ContinueBackward | Gần 0.0, đang dừng | AlreadyAtRequestedEnd; không tăng số lượt hoàn tất |
| RestartForward | Bất kỳ | Bắt đầu từ 0; có thể nhảy vị trí theo chủ ý |
| RestartBackward | Bất kỳ | Bắt đầu từ 2; có thể nhảy vị trí theo chủ ý |
| Hold | Đang chạy hoặc đang dừng | Dừng và giữ vị trí; không tự báo hoàn tất |
| SetRate | RateInput ngoài [0.25, 4] | Từ chối; không đổi rate cũ |

“Gần” trong phép so endpoint dùng tolerance thời gian 0.001 giây Timeline. Không so Float bằng bằng tuyệt đối trong nhánh chẩn đoán.

Giới hạn rate [0.25, 4] là hợp đồng của SliderGallery để giữ phạm vi ca thử. Nó không phải giới hạn của engine. Bài từ chối 0 và rate âm thay vì dùng chúng như một cách Hold hoặc Reverse khác.

### 5.3. Trạng thái mô tả phải phản ánh đúng sự kiện

Dùng enum ESliderPhase:

- NotReady
- AtStart
- Forward
- Backward
- Held
- AtEnd
- Closed

Phase là nhãn giải thích của fixture, không thay các getter để chứng minh Timeline đang phát.

- Sau Initialize thành công: AtStart.
- Sau ContinueForward hoặc RestartForward được nhận: Forward.
- Sau lệnh chạy ngược: Backward.
- Sau Hold: Held, kể cả đang ở một endpoint.
- Sau Finished: đọc vị trí phát, chỉ chốt AtStart hoặc AtEnd nếu đúng endpoint.
- Sau Close: Closed.

Nếu Finished xảy ra ở một vị trí không gần endpoint của baseline, ghi ConfigMismatch và dừng nghiệm thu. Không tự ép mesh về cuối để che cấu hình chiều dài hoặc curve sai.

### 5.4. Stop không phải Finished

Điều này cần kiểm riêng, không chỉ nhớ tên pin. Tài liệu pin Timeline cũ của Epic ghi Finished không do Stop kích hoạt. Trang hiện hành 5.6 tách thành nhiều trang nên bài dùng nguồn 4.27 để làm rõ hợp đồng pin, không dùng nó làm ảnh giao diện 5.6. Người học vẫn phải xác nhận trên bản thực hành. [Timeline pins, tài liệu Epic 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines?application_version=4.27)

Vì vậy, cleanup hoặc phản hồi “đã giữ” phải đi qua nhánh Hold/Close chủ động. Không đặt nó chỉ ở Finished rồi hy vọng mọi đường dừng đều đi qua.

### 5.5. Sơ đồ chọn đường điều khiển và loại bằng chứng

Sơ đồ mô tả hợp đồng của SliderGallery, không phải cam kết về thứ tự callback giữa các Actor. Seek dùng một đường chẩn đoán riêng; Hold và Finished cũng không được gom thành cùng một kết quả.

```mermaid
flowchart TD
    A["Chọn đúng instance và đọc baseline"] --> B{"Ready và chưa Closing?"}
    B -->|Không| C["Ghi từ chối hoặc BLOCKED; không phát"]
    B -->|Có| D{"Ý định của lượt này?"}
    D -->|Giữ| E["Stop; đặt Held; không giả Finished"]
    D -->|Lấy mẫu| F["Stop; seek với event tắt và update bật"]
    D -->|Tiếp tục hoặc bắt đầu lại| G["Chọn Play hoặc Reverse đúng mốc"]
    G --> H["Vị trí phát đi qua track Progress"]
    H --> I["Update nhận alpha"]
    F --> I
    I --> J["Dựng khay và đèn từ endpoint đã khóa"]
    J --> K["Đọc lại position, alpha và hai kênh"]
    H -->|Kết thúc tự nhiên| L["Finished đọc endpoint và kiểm cấu hình"]
    L --> M{"Đúng endpoint của baseline?"}
    M -->|Có| N["Chốt AtStart hoặc AtEnd"]
    M -->|Không| O["Ghi ConfigMismatch; chưa nghiệm thu"]
    E --> P["Đối chiếu mốc trước và sau; kiểm B"]
    K --> P
    N --> P
    O --> P
    P --> Q["Lưu observed thật hoặc giữ NOT RUN"]
```

## 6. Sản phẩm mẫu SliderGallery

### 6.1. Tập nội dung cần tạo

Dùng một dự án thử riêng hoặc folder thử được kiểm soát. Tạo:

| Nội dung | Đường dẫn mẫu |
|---|---|
| Actor Blueprint | /Game/TimelineLab/BP_SliderExhibit |
| Bộ điều khiển thử | /Game/TimelineLab/BP_SliderLabDriver |
| Map riêng | /Game/TimelineLab/L_SliderGallery |
| Các enum lệnh, kết quả, phase | /Game/TimelineLab/Types/ |
| Bản ghi bằng chứng | Hồ sơ thử do người học lưu ngoài asset đang sửa |

Không cần tải một gói ngoài hoặc sửa tài nguyên Engine. Dùng Cube sẵn có làm hình minh họa, chỉ thay scale ở Component của Blueprint. Nhãn và đường dẫn ở đây thuộc bài tập tự tạo, không phải nội dung được yêu cầu chỉnh trên repository học liệu hiện có.

### 6.2. Cây Component của BP_SliderExhibit

```text
SceneRoot
├── BaseMesh
├── TrayPivot
│   └── TrayMesh
└── DisplayLight
```

Thiết lập:

| Component | Loại | Relative Location | Rotation | Scale | Ghi chú |
|---|---|---|---|---|---|
| SceneRoot | Scene | (0,0,0) | 0 | 1 | Mốc cố định |
| BaseMesh | Static Mesh Cube | (80,0,10) | 0 | (2.2,0.8,0.2) | Bệ |
| TrayPivot | Scene | (0,0,60) | 0 | 1 | Target duy nhất của chuyển động |
| TrayMesh | Static Mesh Cube | (0,0,0) | 0 | (0.8,0.6,0.2) | Khay |
| DisplayLight | Point Light | (80,0,180) | Theo hướng cần nhìn | 1 | Movable, Intensity ban đầu 200 |

Tắt collision và Simulate Physics của các mesh trong fixture. Đặt các Component cần đổi runtime là Movable. Ánh sáng và khay không có nhiệm vụ chặn người chơi.

Lựa chọn tắt collision giúp bài kiểm ánh xạ và thời gian mà không có một phép di chuyển bị vật cản làm ngắn lại. Không suy từ đây rằng Timeline tự cung cấp tránh va chạm. Khi dùng trong sản phẩm có collision, phải thêm thiết kế kiểm tra di chuyển và kết quả thực tế riêng.

### 6.3. Biến của Actor

Tạo các biến sau, ghi rõ category Config hoặc Runtime:

| Nhóm | Tên và kiểu | Mặc định |
|---|---|---|
| Config | ExhibitId: Name | A hoặc B, Instance Editable |
| Mốc đã khóa | StartRelative, EndRelative: Vector | (0,0,60), (160,0,60) |
| Mốc đèn | StartIntensity, EndIntensity: Float | 200, 1000 |
| Chẩn đoán | RawAlpha, AppliedAlpha: Float | 0 |
| Chẩn đoán | LastAppliedRelative: Vector | StartRelative |
| Chẩn đoán | LastAppliedIntensity: Float | 200 |
| Cổng | Ready, Closing: Boolean | false |
| Trạng thái | Phase: ESliderPhase | NotReady |
| Bộ đếm | AcceptedCommands, FinishedSignals, UpdateSignals: Integer | 0 |

Chỉ ExhibitId cần chỉnh từng instance. Runtime không Instance Editable và caller không tự ghi Ready/Phase/counter. Mở endpoint cho designer là một mở rộng cần validate/latch riêng, không đọc cấu hình đang thay đổi mỗi Update. [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6)

### 6.4. Hai instance là điều kiện phát hiện sửa nhầm

Đặt hai BP_SliderExhibit:

| Nhãn Actor | ExhibitId | Actor World Location | Rotation | Scale |
|---|---|---|---|---|
| Slider_A | A | (0,0,0) | 0 | 1 |
| Slider_B | B | (0,300,0) | 0 | 1 |

A là đối tượng được thử. B đứng yên ở baseline, trừ lượt ghi rõ kiểm độc lập.

Vì chuyển động dùng Relative Location của TrayPivot:

- Khay A khi alpha 0.5 có world (80,0,60).
- Khay B khi alpha 0.5, nếu được điều khiển riêng, có world (80,300,60).

Nếu A chuyển động làm khay B đổi theo, hãy điều tra reference/Target trước khi đổi key.

### 6.5. Vì sao chọn cấu trúc này?

1. **SceneRoot và BaseMesh không đổi khi khay trượt.** Người học có mốc đứng yên để phân biệt “di chuyển cả Actor” với “di chuyển một nhánh”.
2. **TrayPivot có scale bằng 1, mesh nhận scale ở lá.** Các con số cm không bị một scale không đều ở parent làm khó đọc.
3. **Hai endpoint được lưu một lần và áp dụng như hàm thuần theo alpha.** Khi giữ hoặc đảo chiều, cùng alpha vẫn cho cùng vị trí, không tích lũy khoảng lệch.
4. **Một alpha điều khiển hai kênh.** Có thể kiểm quan hệ vị trí–đèn bằng cùng bảng, không cần hai đồng hồ dễ lệch nhau.
5. **Lệnh điều khiển đi qua một cổng.** Counter và từ chối có nghĩa rõ; không có Level Blueprint khác bí mật gọi Play From Start.
6. **Đối tượng đối chứng B và hồ sơ NOT RUN.** B giúp phát hiện phạm vi tham chiếu, còn trạng thái bằng chứng tránh trộn phép tính với lần chạy thật.

## 7. Dựng Timeline và graph áp dụng

### 7.1. Tạo node tại nơi phù hợp

Mở Event Graph của BP_SliderExhibit, tạo Timeline bằng hành động Add Timeline, đặt tên TL_Slide rồi mở editor của nó. Không đặt quá trình chờ animation bên trong một Function và mong Function trả về sau hai giây.

Tạo Progress và các key đúng bảng mục 3. Compile rồi kiểm rằng node Timeline có đầu ra float Progress và các pin điều khiển cần dùng. Timeline cũng có biến Component để các Function đồng bộ gọi phương thức điều khiển. Nếu bản Editor hiển thị khác, chọn biến Timeline rồi kéo node cần dùng từ reference, không tạo một Timeline thứ hai cùng tên gần giống. [Creating Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-timelines-in-unreal-engine?application_version=5.6)

### 7.2. Hàm ApplyProgress

Tạo Function không pure, input AlphaIn kiểu Float:

```text
ApplyProgress(AlphaIn)
    if Closing:
        return
    RawAlpha = AlphaIn
    AppliedAlpha = Clamp(AlphaIn, 0, 1)
    LastAppliedRelative = Lerp(StartRelative, EndRelative, AppliedAlpha)
    LastAppliedIntensity =
        StartIntensity + AppliedAlpha * (EndIntensity - StartIntensity)
    SetRelativeLocation(Target = TrayPivot,
                        NewLocation = LastAppliedRelative,
                        Sweep = false)
    SetIntensity(Target = DisplayLight,
                 NewIntensity = LastAppliedIntensity)
```

Đây là recipe dựng graph, không phải mã có thể dán vào C++ hoặc một định dạng import node.

Thứ tự exec là ghi dữ liệu chẩn đoán, đặt vị trí đúng Component, rồi đặt cường độ. Các dây dữ liệu cung cấp giá trị cho lệnh; chúng không tự gọi ApplyProgress.

Khi tạo node Set Relative Location, xác nhận tên Target ở đầu node. Không nối nhầm Self Actor hoặc TrayMesh chỉ vì cùng có chữ Location. Setter tương đối đặt vị trí trong hệ của parent; bài giữ parent tĩnh để công thức đối chiếu đủ đơn giản.

### 7.3. Khởi tạo có điều kiện

Event BeginPlay:

```text
Closing = false
Ready = false
Phase = NotReady
TL_Slide -> Stop
TL_Slide -> Set Play Rate(1.0)

Validate:
    TrayPivot và DisplayLight hợp lệ
    StartRelative = (0,0,60)
    EndRelative = (160,0,60)
    Timeline Length gần 2.0
    Looping = false
    AutoPlay đã tắt trong editor

if thiếu điều kiện:
    giữ Ready=false
    ghi lỗi cấu hình
    không chạy bài

else:
    đưa playback position về 0 với FireEvents=false, FireUpdate=false
    ApplyProgress(0)
    reset AcceptedCommands, FinishedSignals, UpdateSignals
    Phase = AtStart
    Ready = true
```

Đặt vị trí phát và áp dụng phần nhìn là hai thao tác rõ ràng. Không dựa vào một lần Update ngầm để khay có hình ban đầu.

Node Set Playback Position có cờ Fire Events và cờ nâng cao Fire Update; API Epic 5.5 mô tả riêng hai tác dụng này. Ở bản Editor dùng trong bài, mở pin nâng cao và kiểm tooltip trước khi áp dụng. Khi cờ Update tắt, không được kết luận mesh đã thay chỉ vì getter thời gian đã đổi. [SetPlaybackPosition, Epic API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UTimelineComponent/SetPlaybackPosition?application_version=5.5)

Các cấu hình không có getter thuận tiện, như AutoPlay đã chỉnh trong Timeline Editor, phải có ảnh hoặc bảng thiết lập trong baseline. Không bịa một node kiểm tra tồn tại chỉ để làm pseudo-code trông tự động.

### 7.4. Update và Finished

Từ Timeline Update:

```text
if Ready AND NOT Closing:
    UpdateSignals += 1
    ApplyProgress(Progress)
```

Không tăng AcceptedCommands ở Update. Một lệnh Play có thể sinh nhiều Update; tần suất này không phải số yêu cầu của người dùng.

Từ Timeline Finished:

```text
if Ready AND NOT Closing:
    FinishedSignals += 1
    read playback position một lần vào PositionAtFinish

    if gần 2.0:
        ApplyProgress(1)
        Phase = AtEnd
    else if gần 0.0:
        ApplyProgress(0)
        Phase = AtStart
    else:
        Phase = Held
        ghi ConfigMismatch
```

Nhánh cuối bảo vệ việc diễn giải. Nó không sửa curve hoặc chiều dài để nghiệm thu tự động.

Nếu cần biết kết thúc ở đầu hay cuối, hãy đọc endpoint hoặc Direction đúng thời điểm. Không dùng một Boolean “đã từng yêu cầu mở” có thể đã đổi trong khi Timeline đang chạy.

### 7.5. RequestCommand

Dựng RequestCommand bằng Switch on ESliderCommand sau cổng:

```text
if Closing:
    Result = RejectedClosed
    return

if NOT Ready:
    Result = RejectedNotReady
    return
```

Các nhánh:

| Nhánh | Đường exec chính | Nhãn sau lệnh |
|---|---|---|
| ContinueForward | Nếu đã ở cuối và dừng: AlreadyAtRequestedEnd; còn lại Play | Forward |
| RestartForward | Play From Start | Forward |
| ContinueBackward | Nếu đã ở đầu và dừng: AlreadyAtRequestedEnd; còn lại Reverse | Backward |
| RestartBackward | Reverse From End | Backward |
| Hold | Stop; đọc vị trí đang giữ | Held |
| SetRate | Validate RateInput thuộc [0.25,4]; Set Play Rate | Giữ Phase hiện tại |

Nhánh AlreadyAtRequestedEnd trả kết quả ngay và giữ Phase endpoint, không chạy đoạn đặt Phase của nhánh Accepted.

Với các nhánh Accepted, tăng AcceptedCommands đúng một lần sau khi cổng đã kiểm tra. Với AlreadyAtRequestedEnd hoặc từ chối, không tăng counter này. Hold được nhận vẫn tăng một lần vì đó là một lệnh hợp lệ theo hợp đồng fixture.

Với RestartForward/RestartBackward, áp lại phần nhìn ở endpoint tương ứng ngay trong nhánh để không dựa vào thời điểm Update kế tiếp:

- RestartForward gọi ApplyProgress(0) cùng đường lệnh khởi động lại.
- RestartBackward gọi ApplyProgress(1) cùng đường lệnh khởi động ngược từ cuối.

Đặt Phase trước lệnh phát nếu logic quan sát Update cần biết hướng yêu cầu. Không gọi lại RequestCommand từ ApplyProgress, tránh tạo vòng phản hồi.

### 7.6. Đóng Actor và hết phiên

Tạo CloseForLab có thể gọi lại:

```text
if Closing:
    return

Closing = true
Ready = false
TL_Slide -> Stop
Phase = Closed
```

Gọi đường đóng này từ EndPlay của fixture. Không cố ghi “animation hoàn tất” trong EndPlay. Đối tượng bị hủy hoặc map kết thúc là lý do dừng khác với đã đi hết track.

Không truy cập mesh đã không còn hợp lệ trong một callback bên ngoài. Bàn thử dùng reference trực tiếp chỉ trong phiên đang hoạt động; thiết kế delayed callback hoặc tải bất đồng bộ cần cơ chế quyền sở hữu và token phiên riêng.

## 8. Bộ điều khiển thử và công cụ lấy mẫu

### 8.1. Driver giữ danh tính, không tự áp hình

BP_SliderLabDriver có SliderA/SliderB kiểu reference BP_SliderExhibit, được gán từ hai instance đã đặt, và CaseId chọn một ca mỗi phiên. Các sự kiện điều khiển chỉ gọi RequestCommand hoặc DiagnosticSeek của đúng đối tượng. WriteSnapshot ghi ExhibitId cùng clock, alpha, hình và counters.

Không lấy phần tử đầu của Get All Actors làm A. Input bàn phím, nếu dùng, phải được dự án thử route một lần tới driver; bài không phụ thuộc phím hay template mặc định.

### 8.2. Tách lấy mẫu công thức và chạy liên tục

Có hai kiểu kiểm:

1. **Sample math:** dừng Timeline, seek tới t cụ thể, áp Update có chủ đích rồi so với bảng.
2. **Playback behavior:** cho Timeline chạy thật, đưa lệnh bằng driver, ghi snapshot ngay trước/sau lệnh và ở Finished.

Không trộn kết quả. Sample math chứng minh giá trị tại một tọa độ track; nó chưa chứng minh play rate hoặc thời gian trôi thực tế đúng. Playback behavior cần ghi cả thời gian quan sát và vị trí phát, không chỉ ảnh khay.

### 8.3. DiagnosticSeek chỉ tồn tại trong bàn thử

Tạo Custom Event DiagnosticSeek với input TimeInput. Nó không là một lệnh gameplay công khai.

```text
if Ready AND NOT Closing:
    Stop TL_Slide
    Clamp TimeInput vào [0,2]
    Set Playback Position:
        NewPosition = thời gian đã clamp
        FireEvents = false
        FireUpdate = true
    Phase = Held
    WriteSnapshot
```

Không tăng AcceptedCommands trong đường chẩn đoán. Dùng count riêng nếu cần đếm thao tác của người kiểm thử.

Trong lượt seek, **không yêu cầu FinishedSignals tăng**. Đây là phép nhảy tới mẫu với Update được yêu cầu, không phải một lượt chạy tự nhiên đến endpoint. Nếu người học đổi cờ FireEvents hoặc thêm Event Track, bộ bằng chứng hiện tại không còn đủ và phải bổ sung ca kiểm riêng.

### 8.4. Trường nào là giá trị đặt, trường nào cần đọc lại?

LastAppliedRelative và LastAppliedIntensity là dữ liệu graph đã tính để gửi đi. Khi bàn giao, thêm dữ liệu đọc lại:

- Get Relative Location của TrayPivot.
- Intensity thực trên DisplayLight trong đúng phiên.
- Get Playback Position và Get Play Rate của TL_Slide.
- Is Playing và Is Reversing.
- Phase của fixture.

Sự khớp giữa “đã định đặt” và “đang đọc thấy” mới có ý nghĩa. Bài tắt collision và không có writer thứ hai, nên chênh lệch lớn cần được điều tra, không bỏ qua vì ảnh đẹp.

### 8.5. Không dùng frame count làm đồng hồ

Lượt có breakpoint/pause chỉ là debug, không là phép đo duration. Ghi engine version, PIE mode, clock và rate; dùng vị trí phát tại snapshot để tính alpha. Số Update khác nhau vẫn có thể đạt cùng endpoint, còn cùng số Update chưa chứng minh các mẫu trung gian đúng.

## 9. Các lượt kiểm tra độc lập

Trừ nơi ghi rõ là chuỗi lệnh trong cùng ca, mỗi lượt bắt đầu bằng một phiên thử mới, AutoPlay/Looping tắt, rate 1, counters 0, A/B ở baseline. Không chạy R2 sau R1 mà giữ lại FinishedSignals rồi so với con số của R2.

### 9.1. SG-R1: kiểm đủ mẫu trên đường cong

Dùng DiagnosticSeek lần lượt tại chín thời điểm trong bảng mục 4.3. Mỗi mẫu là trạng thái chẩn đoán đã dừng, không là một lần phát tự nhiên.

Điều kiện:

- Playback position khớp thời gian đã yêu cầu trong sai số đã ghi.
- RawAlpha khớp đoạn Linear tương ứng.
- AppliedAlpha khớp RawAlpha.
- Relative Y = 0, Z = 60.
- X và Intensity khớp bảng.
- B vẫn ở StartRelative và 200.
- FinishedSignals không được dùng để đánh dấu thành công của seek.

Sai số mẫu cho fixture:

| Đại lượng | Ngưỡng đối chiếu đề xuất |
|---|---:|
| Vị trí phát seek | 0.001 giây Timeline |
| Alpha | 0.001 |
| Relative Location | 0.2 cm |
| Intensity | 1 đơn vị |

Ngưỡng là tiêu chí bài tập, không là bảo đảm độ chính xác engine trên mọi dữ liệu. Nếu đổi kích thước hành trình hoặc điều kiện mô phỏng, xem lại ngưỡng.

### 9.2. SG-R2: đi hết và quay về

Từ baseline:

1. Gọi ContinueForward trên A.
2. Chờ Finished tự nhiên và chụp snapshot.
3. Gọi ContinueBackward trên A.
4. Chờ Finished tự nhiên lần nữa và chụp snapshot.

Dự đoán:

| Mốc | Position | X | Intensity | AcceptedCommands | FinishedSignals | Phase |
|---|---:|---:|---:|---:|---:|---|
| Khởi tạo | 0 | 0 | 200 | 0 | 0 | AtStart |
| Sau lượt tiến hoàn tất | 2 | 160 | 1000 | 1 | 1 | AtEnd |
| Sau lượt lùi hoàn tất | 0 | 0 | 200 | 2 | 2 | AtStart |

Không yêu cầu UpdateSignals bằng một số cố định. B vẫn không đổi qua cả chuỗi.

Nếu gọi ContinueForward lần nữa ngay khi đã AtEnd và dừng, Result phải là AlreadyAtRequestedEnd theo cổng của fixture; counters giữ nguyên. Đừng dựa vào một hành vi ở biên chưa được kiểm của node Play để làm luật idempotent cho API.

### 9.3. SG-R3: giữ giữa chừng và tiếp tục

Từ baseline:

1. ContinueForward.
2. Khi snapshot Position khoảng 0.75, gọi Hold.
3. Chụp ngay PositionHeld và RelativeHeld.
4. Đợi một khoảng quan sát rồi chụp lại, không gửi lệnh nào khác.
5. ContinueForward và chờ endpoint.

Vì người dùng không nhất thiết bấm đúng frame t = 0.75, tính expected từ **PositionHeld thực tế**, không ép bảng 0.75 cho mọi lần chạy.

Đối với một mẫu chủ động đúng t = 0.75, tham chiếu là Alpha 0.3125, X = 50, Intensity = 450. Nếu Hold thực tế ở 0.78, dùng đoạn K1–K2:

```text
u = (0.78 - 0.5) / 0.5 = 0.56
Alpha = 0.125 + 0.56 * 0.375 = 0.335
X = 53.6
Intensity = 468
```

Dừng phải giữ được vị trí, không làm FinishedSignals tăng do chính Hold. Sau ContinueForward được nhận, khay đi từ thời gian đã giữ, không nhảy về 0 như RestartForward.

Chuỗi lệnh hợp lệ ở ca này là ba lệnh Accepted: tiến, giữ, tiếp tục. Tín hiệu Finished tự nhiên cuối cùng dự kiến là một. Hai loại counter không được nhập làm một.

### 9.4. SG-R4: đảo chiều không nhảy mốc

Từ baseline, ContinueForward rồi gửi ContinueBackward khi Position thực tế nằm giữa 0 và 2, chẳng hạn gần 1.25.

Ghi snapshot liền trước và sau lệnh đảo:

- Position không bị ép thành 2.
- Hình không tự nhảy về X = 160 chỉ vì muốn chạy lùi.
- Sau đó vị trí phát giảm về 0.
- Tại endpoint đầu, Phase = AtStart.
- AcceptedCommands = 2, FinishedSignals = 1 nếu trước đó chưa lượt nào hoàn tất.

Nếu chủ động dùng mẫu 1.25, vị trí tham chiếu tại đổi chiều là X = 110 và đèn 750. Reverse tiếp tục từ mốc đó. RestartBackward là một ca khác và được phép nhảy lên cuối.

Không so đạo hàm hay “độ giật bằng 0” chỉ bằng bảng vị trí. Curve Linear từng đoạn có thay đổi độ dốc tại key; bài chỉ kiểm không nhảy vị trí khi ContinueBackward, chưa chứng minh chuyển động có gia tốc mượt.

### 9.5. SG-R5: khởi động lại có nhảy là đúng hợp đồng

Từ baseline:

1. Dùng DiagnosticSeek(1.25) để giữ A ở X = 110.
2. Gọi RestartForward.
3. Snapshot tức thời sau nhánh áp alpha 0.
4. Chờ lượt phát kết thúc.

Dự đoán:

- Ngay khi restart: X = 0 và Intensity = 200.
- Sau khi kết thúc: X = 160 và Intensity = 1000.
- Một lệnh gameplay Accepted cho RestartForward; DiagnosticSeek không tính vào nó.
- FinishedSignals của lượt tự nhiên = 1.

Đây là cú nhảy theo yêu cầu bắt đầu lại. Nếu người dùng muốn quay về êm, họ cần một thiết kế yêu cầu khác; không đổi nghĩa RestartForward để lén nội suy từ vị trí hiện tại.

Làm riêng một lượt RestartBackward từ mẫu 0.75: snapshot khởi đầu được áp alpha 1, sau đó chạy về 0. Ghi đó là ca R5B, không cộng kết quả vào R5A.

### 9.6. SG-R6: tốc độ và thời gian còn lại

Dùng DiagnosticSeek(0.5), giữ rate = 1, rồi SetRate(2) và ContinueForward.

Độ dài Timeline còn lại là:

```text
RemainingTimeline = 2.0 - 0.5 = 1.5 giây Timeline
Rate = 2
NominalDuration = 1.5 / 2 = 0.75 giây trong điều kiện clock baseline
```

Đây là duration danh nghĩa từ đặc tả, không là lời hứa scheduler sẽ phát callback đúng một thời điểm tường tuyệt đối. Khi chạy thật, ghi độ lệch và điều kiện đo; đừng sửa công thức alpha để bù một lượt có pause.

Làm các ca độc lập:

| Input rate | Kết quả yêu cầu | Rate sau lệnh |
|---:|---|---:|
| 2 | Accepted | 2 |
| 0 | RejectedRate | 1 từ baseline |
| -1 | RejectedRate | 1 từ baseline |
| 4.5 | RejectedRate | 1 từ baseline |
| 0.25 | Accepted | 0.25 |

Nếu muốn đổi rate trong lúc chạy, chụp vị trí ngay trước và sau thay đổi. Curve không đổi; chỉ tốc độ đi qua thời gian track đổi. Không cộng 0.75 giây của ca trên vào một ca khác đã có position/rate riêng.

### 9.7. SG-R7: kiểm khả năng bắt cấu hình sai

Trên bản sao Blueprint thử, đổi duy nhất K1 thành alpha 0.25. Tại t = 0.5, X phải thành 40 và đèn 400, khác baseline 20/300; R1 phải bắt được thay đổi. Thử Looping riêng: preflight phải chặn bài kiểm hữu hạn. Nếu đổi interpolation sang Auto hoặc đổi length/mode, phải lập lại expected, không chấm theo bảng Linear cũ. Phục hồi toàn bộ baseline và đọc lại trước ca tiếp.

### 9.8. SG-R8: vòng đời và đối chứng instance

Từ baseline, cho A chạy rồi gọi CloseForLab ở giữa:

- Closing = true và Ready = false.
- Lệnh tiếp theo bị RejectedClosed.
- Không tự tăng FinishedSignals để giả lập hoàn tất.
- Không có writer ngoài nào tiếp tục đổi phần nhìn của A sau đóng.
- B không đổi.

Chạy riêng B bằng ContinueForward, giữ A ở baseline trong phiên mới. Khay B đi theo world Y = 300 của nó, nhưng relative Y vẫn 0. Nếu cả hai cùng cập nhật dù driver chỉ gửi một lệnh cho B, chưa được nghiệm thu.

## 10. Hồ sơ bằng chứng và điều kiện chấp nhận

### 10.1. Dữ liệu tối thiểu của một snapshot

Một snapshot có ích phải trả lời được instance nào, ca nào và mốc nào:

```text
RunId
EngineVersion
World/PIE session
ExhibitId
Command vừa gửi và Result
PlaybackPosition
PlayRate
IsPlaying / IsReversing
RawAlpha / AppliedAlpha
DesiredRelative / ReadbackRelative
DesiredIntensity / ReadbackIntensity
Phase
AcceptedCommands / FinishedSignals / UpdateSignals
Ghi chú pause, breakpoint hoặc điều kiện ngoài baseline
```

Không chụp một ảnh X = 80 mà thiếu Position và curve. Cùng X có thể đến từ một track khác hoặc một writer thủ công.

### 10.2. Bản bàn giao tham chiếu

JSON sau định dạng một hồ sơ **chưa chạy**, không phải output engine:

```json
{
  "fixture": "SliderGallery",
  "artifacts": {
    "actor": "/Game/TimelineLab/BP_SliderExhibit",
    "driver": "/Game/TimelineLab/BP_SliderLabDriver",
    "map": "/Game/TimelineLab/L_SliderGallery",
    "timeline": "TL_Slide",
    "track": "Progress",
    "types": [
      "/Game/TimelineLab/Types/ESliderCommand",
      "/Game/TimelineLab/Types/ESliderResult",
      "/Game/TimelineLab/Types/ESliderPhase"
    ],
    "movingComponent": "TrayPivot",
    "lightComponent": "DisplayLight"
  },
  "instances": {
    "subject": {"actorLabel": "Slider_A", "exhibitId": "A", "worldLocation": [0, 0, 0]},
    "control": {"actorLabel": "Slider_B", "exhibitId": "B", "worldLocation": [0, 300, 0]}
  },
  "baseline": {
    "length": 2.0,
    "rate": 1.0,
    "autoPlay": false,
    "looping": false,
    "interpolation": "Linear per segment",
    "startRelative": [0, 0, 60],
    "endRelative": [160, 0, 60],
    "intensityRange": [200, 1000]
  },
  "expectedSamples": [
    {"position": 0.0, "alpha": 0.0, "x": 0, "intensity": 200},
    {"position": 0.25, "alpha": 0.0625, "x": 10, "intensity": 250},
    {"position": 0.5, "alpha": 0.125, "x": 20, "intensity": 300},
    {"position": 0.75, "alpha": 0.3125, "x": 50, "intensity": 450},
    {"position": 1.0, "alpha": 0.5, "x": 80, "intensity": 600},
    {"position": 1.25, "alpha": 0.6875, "x": 110, "intensity": 750},
    {"position": 1.5, "alpha": 0.875, "x": 140, "intensity": 900},
    {"position": 1.75, "alpha": 0.9375, "x": 150, "intensity": 950},
    {"position": 2.0, "alpha": 1.0, "x": 160, "intensity": 1000}
  ],
  "expectedR2": {
    "acceptedCommands": 2,
    "finishedSignals": 2,
    "finalPosition": 0.0,
    "finalX": 0,
    "finalIntensity": 200
  },
  "expectedIndependentPlaybackCases": {
    "R3": {"acceptedCommands": 3, "finishedSignals": 1, "finalPosition": 2.0},
    "R4": {"acceptedCommands": 2, "finishedSignals": 1, "finalPosition": 0.0},
    "R5A": {"acceptedCommands": 1, "finishedSignals": 1, "finalPosition": 2.0},
    "R5B": {"acceptedCommands": 1, "finishedSignals": 1, "finalPosition": 0.0}
  },
  "observed": null,
  "caseStatus": {
    "R1": "NOT RUN",
    "R2": "NOT RUN",
    "R3": "NOT RUN",
    "R4": "NOT RUN",
    "R5A": "NOT RUN",
    "R5B": "NOT RUN",
    "R6": "NOT RUN",
    "R7": "NOT RUN",
    "R8": "NOT RUN"
  },
  "handoffStatus": "NOT RUN"
}
```

Người học bổ sung thời gian chạy, engine version, snapshot thật và liên kết tới evidence. Không thay observed null bằng các giá trị expected chỉ để làm bảng đủ.

### 10.3. Tiêu chí nghiệm thu

| Mã | Given — When: điều kiện và thao tác | Then: bằng chứng cần đọc |
|---|---|---|
| SG-01 | Trước mỗi ca độc lập, chọn đúng A/B và kiểm cấu hình | Năm key/time/value, Linear, length/mode, rate, AutoPlay/Looping cùng danh tính Target khớp baseline; thiếu điều kiện thì BLOCKED trước phát |
| SG-02 | R1: từ baseline, Stop và seek chín mẫu của mục 4.3 | Position, raw/applied alpha, vị trí đọc lại và intensity đạt tolerance mục 9.1; B giữ baseline; không lấy Finished làm chứng cứ cho seek |
| SG-03 | R2: ContinueForward rồi ContinueBackward sau từng Finished tự nhiên | Hai lần kết thúc đúng endpoint; cuối lượt AcceptedCommands = 2, FinishedSignals = 2, X = 0, intensity = 200; yêu cầu tiến thêm tại AtEnd không tăng counter |
| SG-04 | R3: Hold ở mốc giữa thực tế, quan sát không lệnh rồi ContinueForward | Position/hình giữ trong khoảng Hold và không tăng Finished do Hold; tiếp tục không reset; cuối ca có 3 lệnh được nhận và 1 Finished tự nhiên |
| SG-05 | R4: từ baseline, đảo bằng ContinueBackward tại position giữa | Snapshot trước/sau không bị ép lên 2; cuối về 0 với 2 lệnh được nhận, 1 Finished; expected giữa tính từ position thật, không ép frame |
| SG-06 | R5A và R5B chạy ở hai baseline độc lập, seek rồi gửi lệnh restart tương ứng | R5A áp đầu ngay rồi kết thúc ở cuối; R5B áp cuối ngay rồi kết thúc ở đầu; mỗi ca có 1 lệnh gameplay và 1 Finished tự nhiên, không cộng seek hoặc ca kia |
| SG-07 | R6: mỗi rate input dùng mốc độc lập theo bảng mục 9.6 | Rate hợp lệ được đọc lại; input bị từ chối giữ rate cũ; đoạn 0.5→2 ở rate 2 có duration danh nghĩa 0.75 giây với clock đã ghi, không dùng số Update làm đồng hồ |
| SG-08 | R7: bản sao đổi đúng một key hoặc một option rồi phục hồi | Mẫu phản chứng phát hiện sai 20/300 tại t = 0.5 hoặc preflight chặn Looping; chỉ mở ca tiếp sau khi đọc lại baseline đã phục hồi |
| SG-09 | R8: đóng A giữa lượt; thử riêng B trong phiên mới | A từ chối lệnh sau đóng, không giả Finished và không có writer lạc; đối chứng không đổi; B khi chạy riêng giữ relative Y = 0 dù world Y = 300 |
| SG-10 | Bàn giao graph, snapshot và trạng thái từng ca | Phân biệt tính toán/seek/playback; observed gắn đúng instance và phiên, hoặc vẫn null/NOT RUN; bất kỳ sai khác hay đầu vào thiếu được ghi FAIL/BLOCKED, không tự công nhận từ expected |

Quy tắc quyết định:

- **PASS:** có bằng chứng thật đáp ứng tiêu chí trong đúng baseline.
- **FAIL:** đã chạy và có sai khác cần sửa; ghi cặp expected/observed.
- **BLOCKED:** thiếu điều kiện như reference, Timeline option hoặc quyền mở nội dung; không chạy một biến thể rồi đánh dấu đạt.
- **NOT RUN:** chưa thực hiện. Không suy từ một ca tương tự rằng ca còn lại đã đạt.

Chỉ chốt sản phẩm mẫu sau khi giải thích được ca ngắt và quay về, không chỉ quay một video đi từ đầu tới cuối.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Điều cần kiểm / hệ quả | Cách sửa và điểm kiểm chứng |
|---|---|---|
| Khay càng chạy càng trôi xa | Update đang cộng vị trí hoặc đọc A từ vị trí hiện tại; đầu ra phụ thuộc số frame | Lưu A/B một lần, Set kết quả Lerp; seek cùng t hai lần phải cùng readback |
| Khay đi đều dù muốn chậm–nhanh–chậm | Chỉ còn hai key hoặc dùng t/length thay Progress; đặc tả curve bị bỏ qua | Kiểm năm key và mẫu t = 0.5/0.75/1.25, không sửa duration để che |
| Dừng giữa chừng mà nhãn báo xong | Hold dùng cùng nhánh hoàn tất; người dùng nhận trạng thái sai | Hold chỉ Stop + Held, Finished riêng; kiểm R3 counter |
| Nhấn tiếp tục làm vật quay về đầu | Caller dùng Play From Start thay Play; ý định resume bị đổi | Chỉ một cổng lệnh, log Command và Position trước/sau |
| Đổi hướng làm vật nhảy lên cuối | Dùng Reverse From End cho yêu cầu tiếp tục ngược | ContinueBackward dùng Reverse; giữ biến thể restart riêng và kiểm R4 |
| Getter thời gian đúng nhưng hình cũ | Seek không phát Update, hoặc ApplyProgress không được gọi | Chọn cờ Update rõ ràng; đọc lại Target và Desired/Readback, không gọi thêm Play để che |
| Seek làm phát một hiệu ứng ngoài ý muốn | Đã thêm Event Track hoặc bật FireEvents; phép chẩn đoán tạo tác dụng phụ | Tách ca event, baseline không event; kiểm cờ trước khi seek |
| Finished xuất hiện nhưng khay chưa tới B | Length/key cuối/track value không khớp; kết thúc playback không bằng hoàn tất sản phẩm | Đọc Position/Alpha tại Finished, chặn ConfigMismatch thay vì ép đạt |
| Timeline không tự bắt đầu | AutoPlay tắt đúng theo thiết kế hoặc lệnh chưa tới đúng instance | Kiểm Result, Ready và reference driver; không bật AutoPlay để bỏ qua lỗi route |
| Khay đứng ở cuối rồi mới Finished | Timeline còn đoạn thời gian sau key cuối hoặc length mode sai | Đối chiếu tổng length và key cuối, lập lại trace Position thay vì chỉ nhìn mesh |
| A chạy nhưng đèn B đổi | Target bị lấy từ reference khác; hai kênh không còn cùng owner | Lấy TrayPivot/DisplayLight thuộc Self của Actor, kiểm B đối chứng |
| Mesh không di chuyển runtime | Mobility/collision/physics hoặc writer khác không thuộc baseline | Khóa fixture không physics/no collision, Movable; nếu mở rộng thì thêm test riêng |
| Tốc độ khác dự tính sau lượt trước | Rate cũ hoặc position giữ lại; các ca bị cộng dồn | Phiên mới cho mỗi ca, ghi rate/position trước lệnh |
| So hai giây bằng số Update | Lấy tần suất callback làm clock; kết luận sai về tốc độ | So vị trí phát và duration trong điều kiện đã ghi, bỏ yêu cầu số frame cố định |
| Curve bị overshoot nhưng vị trí trông đúng | Clamp đang giấu raw alpha ngoài [0,1] | Lưu raw/applied riêng, nghiệm thu cả curve lẫn readback |
| Sau Close vẫn có một đường điều khiển | Writer ngoài gọi thẳng Timeline hoặc áp mesh; quyền đóng không bao phủ mọi caller | Route qua API, kiểm Closing trước áp dụng và rà reference driver |

Không đổi đồng thời curve, rate, endpoint và Target để “thử xem hết lỗi chưa”. Mỗi lần đổi nhiều trục sẽ làm mất khả năng suy nguyên nhân từ snapshot.

## 12. Bài thực hành

Các bài dưới đây tự chứa dữ kiện, không yêu cầu dùng kết quả của bài khác. Làm trước khi mở phần đáp án.

### Bài 1: tính mẫu từ key, không từ cảm giác

Một track có key Linear (0,0), (0.5,0.125), (1,0.5), (1.5,0.875), (2,1). Khay đi từ X = 20 tới X = 220, đèn từ 100 tới 900. Tính alpha, X và intensity tại t = 0.75 và 1.75. Nêu vì sao t/2 không thay thế được alpha ở cả hai điểm.

### Bài 2: tiếp tục hay khởi động lại?

Timeline dài 2, đang dừng ở t = 1.25. Alpha tại đó là 0.6875. Khay đi từ X = 0 tới 160. Có hai yêu cầu:

- Người xem muốn quay về vị trí ban đầu mà không nhảy.
- Người hướng dẫn muốn trình diễn lại lượt đóng từ trạng thái mở hết.

Chọn lệnh cho từng yêu cầu, nêu vị trí ngay tại lúc gửi và đích sau khi phát xong. Không dùng một tên lệnh chung cho cả hai ý định.

### Bài 3: tìm lỗi trong phép áp dụng

Một graph trên mỗi Update làm:

```text
Current = GetRelativeLocation(TrayPivot)
Next = Lerp(Current, EndRelative, Progress)
SetRelativeLocation(TrayPivot, Next)
```

Giả sử bắt đầu X = 0, End X = 160 và Progress luôn là 0.5 trong hai lần chẩn đoán liên tiếp. Tính hai kết quả, chỉ ra bất biến bị vi phạm và viết recipe thay thế. Không sửa bằng cách giảm Play Rate.

### Bài 4: rate và thời gian còn lại

Một lượt bắt đầu ở position 0.4 trên Timeline dài 2.0, rate = 2.0, không pause/time dilation trong điều kiện bài. Tính duration danh nghĩa tới cuối. Sau đó một lệnh SetRate(0) bị từ chối theo hợp đồng [0.25,4]; rate phải là bao nhiêu? Nêu hai bằng chứng cần ghi ngoài số Update để kiểm thời gian.

### Bài 5: seek và dấu hiệu hoàn tất

Một người kiểm thử Stop, rồi Set Playback Position tới 1.0 với FireEvents = false, FireUpdate = false. Getter Position trả 1.0 nhưng khay còn ở X = 20 của mẫu cũ. Người đó báo “Timeline sai công thức” và gọi Finished thủ công để ép UI báo xong.

Hãy sửa quy trình chẩn đoán. Phân biệt việc đưa clock tới mẫu, áp lại phần nhìn và kết thúc tự nhiên. Không dùng bấm Play rồi dừng ngẫu nhiên làm phép kiểm chính xác t = 1.

### Bài 6: thiết kế một ca phản chứng

Bạn được bàn giao một Blueprint nói rằng A/B độc lập và Hold không làm hoàn tất. Dữ liệu cho trước:

- A và B dùng cùng class, khác instance.
- Baseline length 2, rate 1, looping tắt.
- Caller chỉ định A.
- Có thể đọc ExhibitId, Position, Relative Location, Intensity, AcceptedCommands và FinishedSignals.

Viết ca kiểm tối thiểu có điểm trước/sau, một mẫu giữa và một đối chứng để kiểm cả hai phát biểu. Nêu điều kiện FAIL và điều kiện chỉ được ghi NOT RUN. Không cần hứa đúng một số frame.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6</summary>

**Bài 1.** Tại 0.75, alpha = 0.3125 nên X = 20 + 200 × 0.3125 = 82.5 và intensity = 100 + 800 × 0.3125 = 350. Tại 1.75, alpha = 0.9375 nên X = 207.5 và intensity = 850. Trong khi đó t/2 lần lượt là 0.375 và 0.875; chúng mô tả một đường thẳng khác, không khớp key chậm ở đầu/cuối của đề.

**Bài 2.** Yêu cầu đầu dùng Reverse từ vị trí hiện tại: X ngay tại lệnh khoảng 110 và tiếp tục về 0. Yêu cầu thứ hai dùng Reverse From End: nhảy có chủ ý về X = 160 rồi phát lùi tới 0. Chúng cùng kết thúc ở đầu nhưng có điều kiện bắt đầu khác, nên không thể đánh giá cả hai bằng tiêu chí “không nhảy”.

**Bài 3.** Hai lần ra 80 rồi 120. Cùng Progress 0.5 không còn cho cùng vị trí, vì A thay theo kết quả lần trước. Recipe thay bằng Next = Lerp(StartRelative đã khóa, EndRelative đã khóa, Progress), sau đó Set. Khi Start X = 0, mỗi lần chẩn đoán alpha 0.5 đều phải ra 80. Play Rate không sửa phụ thuộc lịch sử này.

**Bài 4.** Còn 1.6 giây Timeline, duration danh nghĩa là 1.6/2 = 0.8 giây trong điều kiện đề. SetRate(0) bị từ chối nên rate vẫn 2.0, không phải 0 hoặc 1. Cần ghi vị trí phát ở hai mốc, rate thực tế và thời gian quan sát kèm điều kiện pause/clock; số Update chỉ là dữ liệu phụ, không xác nhận duration.

**Bài 5.** Clock đã đổi nhưng cờ Update tắt nên chưa có bằng chứng rằng ApplyProgress chạy tại mẫu mới. Dừng, seek có cờ rõ ràng FireEvents=false/FireUpdate=true trong fixture hoặc chủ động đánh giá và áp mẫu theo một đường chẩn đoán duy nhất, rồi đọc lại alpha/position/readback. Không gọi Finished thủ công: seek không là lượt phát tự nhiên hoàn tất, và UI phải giữ nhãn Held/chẩn đoán. Tại t=1 của baseline, alpha 0.5 và X=80; chỉ kết luận sau khi đọc lại đúng Target.

**Bài 6.** Phiên mới: ghi A/B cùng mốc, counters 0. Chỉ gửi ContinueForward cho A, chọn một mốc giữa dựa vào Position thực, chụp trước Hold, gọi Hold rồi chụp sau và sau một khoảng không lệnh. A giữ position/hình; FinishedSignals không tăng do Hold; B giữ baseline. Gửi ContinueForward cho A và xác nhận về cuối nếu muốn kiểm resume. FAIL nếu B thay theo, A tiếp tục trôi hoặc Hold làm tăng hoàn tất. Nếu chưa thực sự chạy/chụp, chỉ ghi kế hoạch và NOT RUN; không lấy bảng dự đoán làm observed. Không ép mẫu giữa đúng thời gian bất khả lấy bằng frame.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao Timeline ở t = 0.5 không nhất thiết trả alpha = 0.25 trên một track dài 2?
2. UpdateSignals có thể khác giữa hai lần chạy mà cả hai vẫn đúng không? Điều kiện đối chiếu nào quan trọng hơn?
3. Dùng relative endpoint trong fixture giúp phát hiện điều gì khi Actor B được đặt ở Y = 300?
4. Nếu Stop không làm Finished phát tín hiệu, cleanup hoặc UI “đã giữ” nên được đặt ở đâu?
5. Tại sao không nên dùng một Boolean “đã yêu cầu mở” để thay việc đọc endpoint tại Finished?
6. Một ảnh khay ở X = 160 đủ để khẳng định rate và curve đúng chưa?
7. Tại sao raw alpha và applied alpha nên được ghi riêng nếu có clamp?
8. Nếu bổ sung Event Track vào một Timeline đang dùng DiagnosticSeek, phạm vi kiểm thử phải thay đổi ra sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Vì value do key và interpolation quyết định. Baseline có key (0.5,0.125), nên phần tư thời gian chỉ đi tới alpha 0.125; t/length là một đường khác.
2. Có. Số lần Update phụ thuộc lịch gọi và môi trường; cần kiểm cùng t cho cùng kết quả, endpoint đúng, quy tắc ngắt/đảo đúng và duration trong ngữ cảnh clock đã ghi. Không dùng count để hứa FPS.
3. Relative X/Y/Z thuộc parent trong từng Actor. B có thể world Y = 300 nhưng relative Y của khay vẫn 0. Nếu lệnh cho A làm B đổi, lỗi nằm ở phạm vi instance/Target, không ở việc tọa độ world khác nhau.
4. Ở nhánh lệnh Hold/Close chủ động hoặc một hàm dừng dùng lại có ngữ nghĩa riêng. Finished chỉ xử lý kết thúc lượt phát được xác nhận, không thay mọi lý do dừng.
5. Yêu cầu có thể bị đảo, giữ hoặc khởi động lại trước lúc kết thúc. Nhãn ý định cũ không chứng minh endpoint hiện tại; đọc position/phase/direction có điều kiện mới giải thích đúng sự kiện.
6. Chưa. X=160 có thể bị ép thủ công, clamp che overshoot, Target đi tới cuối bằng curve khác hoặc rate khác. Cần key/options và các mẫu trung gian, time/rate cùng dữ liệu lệnh.
7. Clamp có thể giữ khay trong giới hạn dù curve sai. Ghi riêng giúp phân biệt một lớp bảo vệ đầu ra với bằng chứng curve đáp ứng thiết kế.
8. Cần thêm ca kiểm đường seek vượt qua các key event, lựa chọn FireEvents và tác dụng phụ/idempotence. Không tái sử dụng nguyên bộ kết quả không-event để tuyên bố phiên bản có event đã an toàn.

</details>

## 14. Checklist nghiệm thu Timeline

- [ ] Ghi rõ một đầu vào thời gian, một curve và các kênh đầu ra; không dùng tên chung mơ hồ.
- [ ] Kiểm tra đầy đủ key/time/value/interpolation, length/mode, AutoPlay và Looping.
- [ ] Đặt tên Timeline/track/Component rõ để chọn đúng reference.
- [ ] Khóa StartRelative/EndRelative và các đầu ra chuẩn trước lượt thử.
- [ ] Mỗi Update dựng kết quả từ baseline, không tích lũy vị trí từ frame trước.
- [ ] Phân biệt Target Actor với Component, relative với world và có đối chứng instance.
- [ ] Tách Play/Reverse hiện tại khỏi các lệnh restart ở endpoint.
- [ ] Phân biệt Accepted, AlreadyAtRequestedEnd, từ chối và Finished.
- [ ] Hold/Close có đường xử lý riêng, không giả phát sự kiện hoàn tất.
- [ ] Rate có hợp đồng hợp lệ; phép tính duration ghi đúng đơn vị và điều kiện clock.
- [ ] Seek chẩn đoán có cờ event/update rõ, không được báo là playback tự nhiên.
- [ ] Đọc lại vị trí và intensity thực, không chỉ lưu giá trị định đặt.
- [ ] Không nghiệm thu bằng số Update, một ảnh cuối hoặc một lượt đã bị pause để debug.
- [ ] Ca curve sai/looping/length sai có thể bị phát hiện và baseline được phục hồi sau thử.
- [ ] Hồ sơ có observed thật hoặc trạng thái NOT RUN/BLOCKED trung thực cho từng ca.
- [ ] Không tuyên bố đã kiểm collision, network, packaging hoặc hiệu năng từ fixture trang trí này.

## 15. Kết luận và hướng mở rộng

Một Timeline có thể kiểm chứng nối vị trí phát, curve và đầu ra bằng các mốc cố định. Tách Continue khỏi Restart và Stop khỏi Finished để ngắt hoặc đảo chiều không làm sai cách báo trạng thái.

Khi thêm curve cubic, cấu hình instance, Event Track, collision, save/load hoặc network, chỉ thay một trục và lập lại bằng chứng cần thiết. Không suy các khả năng đó từ fixture trang trí một người chơi này.

## Tài liệu tham khảo

Các khái niệm chính đối chiếu tài liệu UE 5.6. Một số trang API hiện mở ở phiên bản khác; bài đã nêu giới hạn đó ở chỗ sử dụng, không coi ảnh hoặc pin của mọi bản đều giống nhau.

1. [Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-in-unreal-engine?application_version=5.6): phạm vi dùng Timeline Component cho biến đổi theo key.
2. [Creating Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-timelines-in-unreal-engine?application_version=5.6): tạo và tham chiếu Timeline trong Actor.
3. [Editing Timelines, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/editing-timelines-in-unreal-engine?application_version=5.6): cấu hình track, length, AutoPlay và Looping.
4. [Keys and Curves, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/keys-and-curves-in-unreal-engine?application_version=5.6): key time/value và interpolation theo đoạn.
5. [Timeline Nodes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-nodes-in-unreal-engine?application_version=5.6): điều khiển tiếp tục/restart/hướng/rate và getter.
6. [Opening Doors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/opening-doors-in-unreal-engine?application_version=5.6): ví dụ Epic về curve điều khiển transform; không phải nguồn số liệu của SliderGallery.
7. [SetPlaybackPosition, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UTimelineComponent/SetPlaybackPosition?application_version=5.5): phân biệt cờ event với cờ update khi seek.
8. [Lerp (Vector), API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Math/Vector/Lerp_Vector): đầu vào A/B/Alpha của phép nội suy vector.
9. [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): cấu hình và kiểu biến dùng trong Actor.
10. [Timeline pins, Epic 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines?application_version=4.27): nguồn pin cũ ghi rõ Stop không phát Finished; dùng với caveat phiên bản và kiểm lại trên bản thực hành.
